"""Fixes from the code audit (1.8.1): reauth while running, notify data, embeds, downloads, known buttons."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import nextcord
import pytest
import voluptuous as vol

from homeassistant.exceptions import HomeAssistantError

from custom_components.discord_plus import DiscordPlusClient, _run_gateway
from custom_components.discord_plus.const import EVENT_BUTTON, MAX_DOWNLOAD_BYTES
from custom_components.discord_plus.known import MAX_KNOWN, KnownButtons
from custom_components.discord_plus.notify import DiscordPlusNotificationService
from custom_components.discord_plus.sender import EMBED_SCHEMA, _download, async_send

# --- reauth when Discord rejects the token while running ------------------------


def _closed(code):
    socket = SimpleNamespace(close_code=code)
    return nextcord.ConnectionClosed(socket, shard_id=None, code=code)


@pytest.mark.parametrize("err", [_closed(4004), nextcord.LoginFailure("bad")])
async def test_gateway_auth_failure_starts_reauth(err):
    hass, entry = MagicMock(), MagicMock()
    client = SimpleNamespace(connect=AsyncMock(side_effect=err))
    await _run_gateway(hass, entry, client)
    entry.async_start_reauth.assert_called_once_with(hass)


async def test_gateway_other_close_reraises():
    entry = MagicMock()
    client = SimpleNamespace(connect=AsyncMock(side_effect=_closed(4014)))
    with pytest.raises(nextcord.ConnectionClosed):
        await _run_gateway(MagicMock(), entry, client)
    entry.async_start_reauth.assert_not_called()


async def test_gateway_normal_end_no_reauth():
    entry = MagicMock()
    await _run_gateway(MagicMock(), entry, SimpleNamespace(connect=AsyncMock()))
    entry.async_start_reauth.assert_not_called()


# --- embed schema -----------------------------------------------------------------


@pytest.mark.parametrize(
    "embed",
    [
        {"fields": [{"name": "x"}]},  # value missing
        {"footer": "text"},  # footer must be an object
        {"color": "green"},
        {"color": 0x1000000},  # out of range
        {"image": "https://example.com/a.png"},
    ],
)
def test_embed_schema_refuses(embed):
    with pytest.raises(vol.Invalid):
        EMBED_SCHEMA(embed)


@pytest.mark.parametrize(("color", "out"), [("3066993", 3066993), ("#1ABC9C", 0x1ABC9C), (5793266, 5793266)])
def test_embed_color_becomes_int(color, out):
    assert EMBED_SCHEMA({"color": color})["color"] == out


def test_embed_schema_keeps_extra_and_defaults_inline():
    out = EMBED_SCHEMA({"title": "t", "fields": [{"name": "a", "value": 1}], "unknown": 1})
    assert out["fields"] == [{"name": "a", "value": "1", "inline": False}]
    assert out["unknown"] == 1


# --- notify data --------------------------------------------------------------------


def _service():
    entry = SimpleNamespace(runtime_data=SimpleNamespace(people={}))
    return DiscordPlusNotificationService(MagicMock(), entry)


async def test_notify_single_image_and_url_become_lists():
    with patch("custom_components.discord_plus.notify.async_send", AsyncMock()) as send:
        await _service().async_send_message(
            "hi", target="1", data={"images": "/config/www/a.png", "urls": "https://x/y.png"}
        )
    kwargs = send.await_args.kwargs
    assert kwargs["images"] == ["/config/www/a.png"]
    assert kwargs["urls"] == ["https://x/y.png"]


async def test_notify_invalid_embed_is_readable_error():
    with patch("custom_components.discord_plus.notify.async_send", AsyncMock()) as send:
        with pytest.raises(HomeAssistantError) as info:
            await _service().async_send_message("hi", target="1", data={"embed": {"footer": "x"}})
    assert info.value.translation_key == "invalid_embed"
    send.assert_not_called()


# --- attachments --------------------------------------------------------------------


async def test_image_path_not_allowed_is_skipped(tmp_path):
    img = tmp_path / "a.png"
    img.write_bytes(b"x")
    hass = MagicMock()
    hass.config.is_allowed_path.return_value = False
    hass.async_add_executor_job = AsyncMock(side_effect=lambda f: f())
    channel = SimpleNamespace(send=AsyncMock(return_value=SimpleNamespace(id=5)))
    client = SimpleNamespace(get_channel=lambda _id: channel)
    assert await async_send(hass, client, ["1"], "hi", images=[str(img)]) == ["5"]
    assert channel.send.await_args.kwargs["files"] is None


def _session(headers, chunks=()):
    async def iter_chunks():
        for chunk in chunks:
            yield chunk, True

    resp = SimpleNamespace(headers=headers, content=SimpleNamespace(iter_chunks=iter_chunks))
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=resp)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return SimpleNamespace(get=lambda *a, **k: ctx)


async def test_download_url_not_allowed():
    hass = MagicMock()
    hass.config.is_allowed_external_url.return_value = False
    assert await _download(hass, "https://evil/x.png", True) is None


@pytest.mark.parametrize(
    ("headers", "chunks"),
    [
        ({"Content-Length": str(MAX_DOWNLOAD_BYTES + 1)}, []),
        ({}, [b"x" * MAX_DOWNLOAD_BYTES, b"x"]),  # no Content-Length, stream too long
    ],
)
async def test_download_too_large(headers, chunks):
    hass = MagicMock()
    with patch("custom_components.discord_plus.sender.async_get_clientsession", return_value=_session(headers, chunks)):
        assert await _download(hass, "https://x/big.bin", True) is None


async def test_download_ok_name_from_url():
    hass = MagicMock()
    with patch("custom_components.discord_plus.sender.async_get_clientsession", return_value=_session({}, [b"ab"])):
        assert await _download(hass, "https://x/cam.jpg?t=1", True) == (b"ab", "cam.jpg")


# --- known buttons are capped ----------------------------------------------------


def test_known_buttons_capped_newest_kept():
    known = KnownButtons.__new__(KnownButtons)
    known._store, known.data = MagicMock(), {}
    known.add([{"label": str(i), "custom_id": f"b{i}"} for i in range(MAX_KNOWN)])
    known.add([{"label": "again", "custom_id": "b0"}, {"label": "new", "custom_id": "new"}])
    assert len(known.data) == MAX_KNOWN
    assert "b1" not in known.data  # oldest dropped
    assert list(known.data)[-2:] == ["b0", "new"]  # resent button counts as newest


# --- status click fires no event -------------------------------------------------


async def test_status_click_fires_no_event():
    hass = MagicMock()
    hass.states.get.return_value = SimpleNamespace(entity_id="light.bank", state="on", name="Bank")
    hass.services.async_call = AsyncMock()
    hass.config.language = "en"
    from custom_components.discord_plus.i18n import I18n, load_translations

    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass, client.allowed, client.rules, client.entity_rules = hass, {111}, {}, {}
    client.i18n = I18n(load_translations())
    inter = SimpleNamespace(
        type=nextcord.InteractionType.component,
        locale="en",
        data={"custom_id": "dp:status:light.bank"},
        user=SimpleNamespace(id=111, _roles=[], __str__=lambda s: "piet"),
        channel_id=42,
        message=SimpleNamespace(id=7, components=[], content="", edit=AsyncMock()),
        response=SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )
    await DiscordPlusClient.on_interaction(client, inter)
    hass.services.async_call.assert_not_called()
    assert not [c for c in hass.bus.async_fire.call_args_list if c.args[0] == EVENT_BUTTON]
    assert inter.followup.send.await_count + inter.response.send_message.await_count == 1
