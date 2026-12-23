"""Link buttons, rows, threads, replies, silent, embeds, polls, layouts, mentions, reactions,
pins, attachments from Home Assistant, live panels, status boards and edit extras."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import nextcord
import pytest
import voluptuous as vol

from homeassistant.exceptions import HomeAssistantError

from custom_components.discord_plus import SEND_SCHEMA
from custom_components.discord_plus.layout import FLAG_LAYOUT, FLAG_SILENT, layout_payload
from custom_components.discord_plus.live import LiveMessages
from custom_components.discord_plus.media import _draw_chart, media_path
from custom_components.discord_plus.people import resolve_mentions
from custom_components.discord_plus.polls import Polls, async_handle_vote, parse_vote
from custom_components.discord_plus.sender import (
    BUTTONS_SCHEMA,
    EMBED_SCHEMA,
    LAYOUT_SCHEMA,
    SEND_OPTIONS,
    async_edit,
    async_send,
    build_embed,
    build_view,
    check_layout,
    mention_parts,
)

SAM = 111111111111111111
ROLE = 333333333333333333


def _hass():
    hass = MagicMock()
    hass.async_add_executor_job = AsyncMock(return_value=[])
    return hass


def _msg(channel):
    return SimpleNamespace(
        id=5, channel=channel, content="Old", attachments=[], flags=nextcord.MessageFlags._from_value(0),
        create_thread=AsyncMock(), add_reaction=AsyncMock(), pin=AsyncMock(), unpin=AsyncMock(),
        delete=AsyncMock(), edit=AsyncMock(),
    )


def _bot():
    channel = SimpleNamespace(id=42)
    msg = _msg(channel)
    channel.send = AsyncMock(return_value=msg)
    channel.fetch_message = AsyncMock(return_value=msg)
    http = SimpleNamespace(
        request=AsyncMock(return_value={"id": "5"}), edit_message=AsyncMock(), get_message=AsyncMock(),
    )
    client = SimpleNamespace(
        get_channel=lambda _id: channel, known=MagicMock(), polls=MagicMock(), http=http,
        _connection=SimpleNamespace(create_message=lambda channel, data: msg),
    )
    return client, channel, msg


# --- buttons, rows, embeds -----------------------------------------------------------------


async def test_link_button_and_rows():
    buttons = BUTTONS_SCHEMA([
        {"label": "Dashboard", "url": "https://example.com"},
        {"label": "Pause", "custom_id": "pb_pause", "row": 2},
    ])
    view = build_view(buttons)
    link, pause = view.children
    assert link.url == "https://example.com" and link.custom_id is None and link.row == 0
    assert pause.row == 2
    with pytest.raises(vol.Invalid):
        BUTTONS_SCHEMA([{"label": "x", "url": "https://example.com", "custom_id": "a"}])
    with pytest.raises(vol.Invalid):
        BUTTONS_SCHEMA([{"label": "x", "url": "javascript:alert(1)"}])
    with pytest.raises(HomeAssistantError):
        check_layout(BUTTONS_SCHEMA([{"label": str(i), "custom_id": str(i), "row": 0} for i in range(6)]), None)


def test_embed_timestamp_and_many_embeds():
    embed = build_embed(EMBED_SCHEMA({"title": "x", "timestamp": "2026-12-24 18:00"}))[0]
    assert embed.timestamp is not None
    assert build_embed(EMBED_SCHEMA({"title": "x", "timestamp": True}))[0].timestamp is not None
    with pytest.raises(vol.Invalid):
        EMBED_SCHEMA({"timestamp": "tomorrow-ish"})
    assert len(SEND_OPTIONS["embeds"]([{"title": str(i)} for i in range(10)])) == 10
    with pytest.raises(vol.Invalid):
        SEND_OPTIONS["embeds"]([{"title": str(i)} for i in range(11)])


def test_send_schema_needs_some_content():
    assert SEND_SCHEMA({"channel_id": "1", "poll": {"custom_id": "p", "question": "Q?", "answers": ["A"]}})
    with pytest.raises(vol.Invalid):
        SEND_SCHEMA({"channel_id": "1"})


# --- mentions --------------------------------------------------------------------------------


def test_mentions_ping_only_those_named():
    prefix, allowed = mention_parts([str(SAM), f"role:{ROLE}", "everyone"])
    assert prefix == f"<@{SAM}> <@&{ROLE}> @everyone "
    data = allowed.to_dict()
    assert data["users"] == [SAM] and data["roles"] == [ROLE] and "everyone" in data["parse"]
    assert mention_parts(None) == ("", None)
    with pytest.raises(HomeAssistantError):
        mention_parts(["sam"])
    people = {str(SAM): {"person": "person.sam"}}
    assert resolve_mentions(people=people, mentions=["person.sam", f"role:{ROLE}"]) == [str(SAM), f"role:{ROLE}"]


# --- sending ---------------------------------------------------------------------------------


async def test_silent_reply_thread_reactions_pin_and_mentions():
    client, channel, msg = _bot()
    await async_send(
        _hass(), client, ["42"], "Doorbell", silent=True, reply_to="123456789012345678",
        thread_name="Door", reactions=["👍"], pin=True, mentions=[str(SAM)],
    )
    kwargs = channel.send.await_args.kwargs
    assert kwargs["content"] == f"<@{SAM}> Doorbell"
    assert kwargs["flags"].suppress_notifications is True
    assert kwargs["reference"].message_id == 123456789012345678
    assert kwargs["allowed_mentions"].to_dict()["users"] == [SAM]
    msg.create_thread.assert_awaited_once_with(name="Door")
    msg.add_reaction.assert_awaited_once_with("👍")
    msg.pin.assert_awaited_once()


async def test_extras_failing_does_not_fail_the_send():
    client, _, msg = _bot()
    msg.pin = AsyncMock(side_effect=nextcord.HTTPException(SimpleNamespace(status=403, reason="x"), "no"))
    assert await async_send(_hass(), client, ["42"], "Hi", pin=True) == ["5"]


async def test_poll_is_sent_raw_and_remembered():
    client, _, _ = _bot()
    poll = SEND_OPTIONS["poll"]({"custom_id": "dinner", "question": "Eat?", "answers": ["Pizza", {"text": "Pasta", "emoji": "🍝"}]})
    await async_send(_hass(), client, ["42"], "Vote!", poll=poll, silent=True)
    payload = client.http.request.await_args.kwargs["json"]
    assert payload["poll"]["answers"][1]["poll_media"] == {"text": "Pasta", "emoji": {"name": "🍝"}}
    assert payload["content"] == "Vote!" and payload["flags"] == FLAG_SILENT
    client.polls.add.assert_called_once_with("5", poll)
    assert {"custom_id": "dinner", "label": "Eat?"} in client.known.add.call_args.args[0]


async def test_layout_is_sent_raw_with_text_first():
    client, _, _ = _bot()
    layout = LAYOUT_SCHEMA([
        {"container": {"blocks": [{"text": "## Door"}, {"separator": True}], "color": "#FF0000"}},
        {"buttons": [{"label": "Open", "custom_id": "open_door"}]},
    ])
    await async_send(_hass(), client, ["42"], "Hello", layout=layout)
    payload = client.http.request.await_args.kwargs["json"]
    assert payload["flags"] == FLAG_LAYOUT and "content" not in payload
    types = [c["type"] for c in payload["components"]]
    assert types == [10, 17, 1]
    assert payload["components"][1]["accent_color"] == 0xFF0000
    assert {"label": "Open", "custom_id": "open_door", "style": "secondary"} in client.known.add.call_args.args[0]
    with pytest.raises(HomeAssistantError):
        await async_send(_hass(), client, ["42"], "x", layout=layout, buttons=[{"label": "a", "custom_id": "a"}])


def test_layout_rules():
    with pytest.raises(vol.Invalid):
        LAYOUT_SCHEMA([{"text": "a", "separator": True}])  # two kinds in one block
    with pytest.raises(vol.Invalid):
        LAYOUT_SCHEMA([{"container": [{"container": [{"text": "x"}]}]}])
    with pytest.raises(vol.Invalid):
        LAYOUT_SCHEMA([{"section": {"text": "x"}}])  # no button or thumbnail
    blocks = LAYOUT_SCHEMA([{"images": ["photo.jpg", "https://example.com/a.png"]}])
    out = layout_payload(blocks, ["photo.jpg", "extra.mp3"])
    assert out[0]["items"][0]["media"]["url"] == "attachment://photo.jpg"
    assert out[0]["items"][1]["media"]["url"] == "https://example.com/a.png"
    assert out[1] == {"type": 13, "file": {"url": "attachment://extra.mp3"}}  # not shown: added as file
    with pytest.raises(vol.Invalid):
        layout_payload(blocks, [])  # photo.jpg is not attached
    with pytest.raises(vol.Invalid):
        layout_payload(LAYOUT_SCHEMA([{"text": "x"}] * 41), [])


# --- poll votes ------------------------------------------------------------------------------


def _vote_client(allowed=True):
    hass = MagicMock()
    hass.states.get.return_value = None
    polls = SimpleNamespace(get=lambda m: {"custom_id": "dinner", "question": "Eat?", "answers": {"1": "Pizza"}} if m == "5" else None)
    return SimpleNamespace(
        hass=hass, polls=polls, people={}, allowed={SAM} if allowed else set(), rules={},
        async_roles_in_guild=AsyncMock(return_value=[]), async_user_names=AsyncMock(return_value={str(SAM): "sam"}),
    )


async def test_vote_fires_event_only_when_allowed():
    raw = '{"t": "MESSAGE_POLL_VOTE_ADD", "op": 0, "d": {"user_id": "%d", "message_id": "5", "channel_id": "42", "guild_id": "7", "answer_id": 1}}' % SAM
    kind, data = parse_vote(raw)
    assert kind == "add"
    client = _vote_client()
    await async_handle_vote(client, kind, data)
    event = client.hass.bus.async_fire.call_args.args
    assert event[0] == "discord_plus_poll_vote"
    assert event[1]["answer"] == "Pizza" and event[1]["custom_id"] == "dinner" and event[1]["user_name"] == "sam"
    denied = _vote_client(allowed=False)
    await async_handle_vote(denied, kind, data)
    assert all(c.args[0] == "discord_plus_denied" for c in denied.hass.bus.async_fire.call_args_list)
    other = _vote_client()
    await async_handle_vote(other, kind, {**data, "message_id": "6"})  # not our poll
    assert all(c.args[0] == "discord_plus_denied" for c in other.hass.bus.async_fire.call_args_list)
    assert parse_vote('{"t": "MESSAGE_CREATE", "d": {}}') is None


def test_poll_store_forgets_ended_polls():
    with patch("custom_components.discord_plus.polls.Store"):
        polls = Polls(MagicMock())
    polls.add("5", {"custom_id": "p", "question": "Q", "answers": [{"text": "A"}], "duration": 1})
    assert polls.get("5")["answers"] == {"1": "A"}
    polls.data["5"]["ends"] = 0
    polls._trim()
    assert polls.get("5") is None


# --- attachments made by Home Assistant ------------------------------------------------------


def test_media_path_stays_in_my_media(tmp_path):
    (tmp_path / "a.jpg").write_bytes(b"x")
    hass = SimpleNamespace(config=SimpleNamespace(media_dirs={"local": str(tmp_path)}))
    assert media_path(hass, "media-source://media_source/local/a.jpg") == str(tmp_path / "a.jpg")
    assert media_path(hass, "media-source://media_source/local/../etc/passwd") is None
    assert media_path(hass, "media-source://media_source/other/a.jpg") is None


def test_chart_is_a_png():
    from datetime import datetime, timedelta, timezone

    end = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
    start = end - timedelta(hours=24)
    series = [("Living room", "°C", [(start, 19.5), (start + timedelta(hours=6), 21.0)]), ("Empty", "", [])]
    data = _draw_chart(series, start, end, "Temperature")
    assert data[:8] == b"\x89PNG\r\n\x1a\n"


# --- edit extras -----------------------------------------------------------------------------


async def test_edit_append_pin_reactions_and_end_poll():
    client, _, msg = _bot()
    await async_edit(MagicMock(), client, "42", "5", append="✅ Sam", pin=True, reactions=["✅"], end_poll=True)
    assert msg.edit.await_args.kwargs["content"] == "Old\n✅ Sam"
    msg.pin.assert_awaited_once()
    msg.add_reaction.assert_awaited_once_with("✅")
    route = client.http.request.await_args.args[0]
    assert route.path == "/channels/{channel_id}/polls/{message_id}/expire"


async def test_edit_layout_and_disable_layout_buttons():
    client, _, msg = _bot()
    await async_edit(MagicMock(), client, "42", "5", layout=LAYOUT_SCHEMA(["New text"]))
    assert client.http.edit_message.await_args.kwargs == {"components": [{"type": 10, "content": "New text"}], "flags": FLAG_LAYOUT}
    msg.flags = nextcord.MessageFlags._from_value(FLAG_LAYOUT)
    client.http.get_message.return_value = {"components": [{"type": 17, "components": [
        {"type": 1, "components": [{"type": 2, "style": 1, "custom_id": "a"}, {"type": 2, "style": 5, "url": "https://x"}]}]}]}
    await async_edit(MagicMock(), client, "42", "5", disable_buttons=True)
    row = client.http.edit_message.await_args.kwargs["components"][0]["components"][0]["components"]
    assert row[0]["disabled"] is True and "disabled" not in row[1]  # links stay usable


# --- live panels and status boards -----------------------------------------------------------


def _live(client):
    hass = MagicMock()
    with patch("custom_components.discord_plus.live.Store"):
        return LiveMessages(hass, client), hass


async def test_live_panel_edits_and_forgets_deleted_messages():
    client = SimpleNamespace(
        i18n=MagicMock(), public_lang="en", wait_until_ready=AsyncMock(),
        http=SimpleNamespace(edit_message=AsyncMock()),
    )
    live, _ = _live(client)
    with patch("custom_components.discord_plus.live.async_track_state_change_event"):
        live.add_panel("42", "5", "🎛️ **Hall**", ["light.hall"])
    with patch("custom_components.discord_plus.live.PANEL_DELAY", 0), patch(
        "custom_components.discord_plus.live.build_panel", return_value=("🎛️ **Hall**\nOn", [{"label": "Hall", "custom_id": "dp:toggle:light.hall"}])
    ):
        await live._update_panel("42/5")
        assert client.http.edit_message.await_args.kwargs["content"] == "🎛️ **Hall**\nOn"
        client.http.edit_message.side_effect = nextcord.NotFound(SimpleNamespace(status=404, reason="x"), "gone")
        await live._update_panel("42/5")
    assert live.panels == {}


async def test_status_board_sends_once_then_edits():
    client = SimpleNamespace(wait_until_ready=AsyncMock(), http=SimpleNamespace(edit_message=AsyncMock()))
    live, _ = _live(client)
    with patch("custom_components.discord_plus.live.async_track_template_result"):
        live.set_board("house", "42", "{{ 1 }}")
    sent = [SimpleNamespace(channel_id="42", message_id="5")]
    with patch("custom_components.discord_plus.live.async_send_detail", AsyncMock(return_value=sent)) as send:
        await live._update_board("house", "21 °C")
        await live._update_board("house", "21 °C")  # same text: nothing to do
        await live._update_board("house", "22 °C")
    send.assert_awaited_once()
    assert live.boards["house"]["message_id"] == "5"
    assert client.http.edit_message.await_args.kwargs == {"content": "22 °C"}
    assert live.remove_board("house") is True and live.boards == {}
