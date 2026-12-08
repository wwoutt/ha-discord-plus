"""Confirmation for locks/covers, select menus, pop-up forms, editing and deleting messages."""

import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import nextcord
from nextcord.components import _component_factory
import pytest
import voluptuous as vol

from homeassistant.exceptions import HomeAssistantError

from custom_components.discord_plus import DiscordPlusClient
from custom_components.discord_plus.confirm import Confirmations, Pending
from custom_components.discord_plus.const import EVENT_BUTTON
from custom_components.discord_plus.entity_rights import EntityFacts, needs_confirm
from custom_components.discord_plus.i18n import I18n, load_translations
from custom_components.discord_plus.known import KnownButtons
from custom_components.discord_plus.sender import (
    BUTTONS_SCHEMA,
    SELECT_SCHEMA,
    async_delete,
    async_edit,
    async_send,
    build_view,
    disabled_view,
)

I18N = I18n(load_translations())
LOCK = SimpleNamespace(entity_id="lock.voordeur", state="locked", name="Voordeur")
LOCK_FACTS = EntityFacts("lock.voordeur", "lock", "hal", frozenset())
ROLE = {"555": {"name": "W", "entities": ["lock.voordeur"], "areas": [], "domains": [], "labels": [], "sensitive": False}}
PATCH_FACTS = patch("custom_components.discord_plus.control.entity_facts", return_value=LOCK_FACTS)


def _client(entity_rules=None, known=None):
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass = MagicMock()
    client.hass.states.get.side_effect = {"lock.voordeur": LOCK}.get
    client.hass.services.async_call = AsyncMock()
    client.hass.config.language = "en"
    client.allowed, client.rules = {111}, {"555": {"name": "W", "allow": ["was_*", "scene", "snooze"]}}
    client.entity_rules = entity_rules or {}
    client.slash_enabled = True
    client.i18n = I18N
    client.confirmations = Confirmations()
    client.known = known
    return client


def _inter(user_id, roles, data, kind=nextcord.InteractionType.component, components=()):
    return SimpleNamespace(
        type=kind,
        locale="en",
        data=data,
        user=SimpleNamespace(id=user_id, _roles=roles, __str__=lambda s: "piet"),
        channel_id=42,
        message=SimpleNamespace(id=7, components=list(components), content="", edit=AsyncMock()),
        response=SimpleNamespace(
            send_message=AsyncMock(), defer=AsyncMock(), edit_message=AsyncMock(), send_modal=AsyncMock()
        ),
        followup=SimpleNamespace(send=AsyncMock()),
        edit_original_message=AsyncMock(),
    )


def _fired(client):
    return [c.args[1] for c in client.hass.bus.async_fire.call_args_list if c.args[0] == EVENT_BUTTON]


def _token(inter):
    view = inter.response.send_message.await_args.kwargs["view"]
    return view.children[0].custom_id  # dp:ok:<token>


# --- confirmation -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("domain", "action", "expected"),
    [("lock", "unlock", True), ("lock", "lock", False), ("cover", "open_cover", True),
     ("cover", "toggle", True), ("cover", "stop_cover", False), ("light", "toggle", False),
     ("lock", "status", False)],
)
def test_needs_confirm(domain, action, expected):
    assert needs_confirm(domain, action) is expected


def test_confirmations_only_for_same_user_and_in_time():
    store = Confirmations()
    token = store.add(Pending(111, "lock.voordeur", "unlock", "dp:unlock:lock.voordeur", "Unlock", "42", "7"))
    assert store.pop(token, 222) is None  # someone else: not theirs
    assert store.pop(token, 111).action == "unlock"
    assert store.pop(token, 111) is None  # only once
    token = store.add(Pending(111, "lock.voordeur", "unlock", "x", "x", None, None))
    with patch("custom_components.discord_plus.confirm.time.monotonic", return_value=time.monotonic() + 61):
        assert store.pop(token, 111) is None  # expired


async def test_unlock_asks_first_then_runs_on_yes():
    client = _client()
    inter = _inter(111, [], {"custom_id": "dp:unlock:lock.voordeur"})
    with PATCH_FACTS:
        await DiscordPlusClient.on_interaction(client, inter)
    client.hass.services.async_call.assert_not_called()
    kwargs = inter.response.send_message.await_args.kwargs
    assert kwargs["ephemeral"] is True
    assert "Voordeur" in inter.response.send_message.await_args.args[0]
    assert not _fired(client)

    yes = _inter(111, [], {"custom_id": _token(inter)})
    with PATCH_FACTS:
        await DiscordPlusClient.on_interaction(client, yes)
    client.hass.services.async_call.assert_awaited_once()
    assert client.hass.services.async_call.await_args.args[:2] == ("lock", "unlock")
    event = _fired(client)[0]
    assert event["custom_id"] == "dp:unlock:lock.voordeur" and event["message_id"] == "7"
    assert yes.edit_original_message.await_args.kwargs["view"] is None


async def test_cancel_does_nothing():
    client = _client()
    inter = _inter(111, [], {"custom_id": "dp:unlock:lock.voordeur"})
    with PATCH_FACTS:
        await DiscordPlusClient.on_interaction(client, inter)
    no = _inter(111, [], {"custom_id": _token(inter).replace("dp:ok:", "dp:no:")})
    await DiscordPlusClient.on_interaction(client, no)
    client.hass.services.async_call.assert_not_called()
    assert "Cancelled" in no.response.edit_message.await_args.kwargs["content"]


async def test_unknown_token_is_expired():
    client = _client()
    inter = _inter(111, [], {"custom_id": "dp:ok:deadbeef"})
    await DiscordPlusClient.on_interaction(client, inter)
    client.hass.services.async_call.assert_not_called()
    assert "expired" in inter.response.edit_message.await_args.kwargs["content"]


async def test_rights_checked_again_on_yes():
    client = _client(ROLE)
    inter = _inter(222, [555], {"custom_id": "dp:unlock:lock.voordeur"})
    with PATCH_FACTS:
        await DiscordPlusClient.on_interaction(client, inter)
    client.entity_rules = {}  # role lost its rights meanwhile
    yes = _inter(222, [555], {"custom_id": _token(inter)})
    with PATCH_FACTS:
        await DiscordPlusClient.on_interaction(client, yes)
    client.hass.services.async_call.assert_not_called()
    assert "No access" in yes.response.edit_message.await_args.kwargs["content"]


async def test_lock_needs_no_confirmation():
    client = _client()
    inter = _inter(111, [], {"custom_id": "dp:lock:lock.voordeur"})
    with PATCH_FACTS:
        await DiscordPlusClient.on_interaction(client, inter)
    client.hass.services.async_call.assert_awaited_once()


async def test_slash_unlock_asks_first():
    client = _client()
    inter = _inter(
        111, [], {"name": "ha", "options": [{"name": "entity", "value": "lock.voordeur"}, {"name": "action", "value": "unlock"}]},
        kind=nextcord.InteractionType.application_command,
    )
    with patch("custom_components.discord_plus.slash.entity_facts", return_value=LOCK_FACTS):
        await DiscordPlusClient.on_interaction(client, inter)
    client.hass.services.async_call.assert_not_called()
    assert inter.followup.send.await_args.kwargs["view"] is not None


async def test_unknown_dp_id_is_refused():
    client = _client()
    inter = _inter(111, [], {"custom_id": "dp:whatever"})
    await DiscordPlusClient.on_interaction(client, inter)
    assert not _fired(client)
    assert "No access" in inter.response.send_message.await_args.args[0]


# --- select menus ----------------------------------------------------------------


def test_select_schema_text_options_and_checks():
    out = SELECT_SCHEMA({"custom_id": "scene", "options": ["Film", {"label": "Dinner", "value": "dinner"}]})
    assert [o["value"] for o in out["options"]] == ["Film", "dinner"]
    assert out["min_values"] == 1 and out["max_values"] == 1
    for bad in (
        {"custom_id": "s", "options": ["A", "A"]},  # same value twice
        {"custom_id": "s", "options": ["A"], "max_values": 2},
        {"custom_id": "dp:x", "options": ["A"]},
        {"custom_id": "s", "options": [str(i) for i in range(26)]},
    ):
        with pytest.raises(vol.Invalid):
            SELECT_SCHEMA(bad)


async def test_select_goes_below_buttons():
    buttons = BUTTONS_SCHEMA([{"label": str(i), "custom_id": f"b{i}"} for i in range(7)])
    view = build_view(buttons, SELECT_SCHEMA({"custom_id": "scene", "options": ["Film"]}))
    assert view.children[-1].row == 2


async def test_too_many_buttons_with_select():
    buttons = [{"label": "x", "custom_id": f"b{i}", "style": "secondary"} for i in range(21)]
    with pytest.raises(HomeAssistantError):
        await async_send(MagicMock(), MagicMock(), ["1"], "x", buttons=buttons, select={"custom_id": "s"})


async def test_select_choice_fires_event_with_values():
    menu = _component_factory(
        {"type": 1, "components": [{"type": 3, "custom_id": "scene", "options": [
            {"label": "Film", "value": "film"}, {"label": "Dinner", "value": "dinner"}]}]}
    )
    client = _client()
    inter = _inter(222, [555], {"custom_id": "scene", "values": ["dinner"]}, components=[menu])
    await DiscordPlusClient.on_interaction(client, inter)
    event = _fired(client)[0]
    assert event["value"] == "dinner" and event["values"] == ["dinner"] and event["label"] == "Dinner"


async def test_button_event_has_empty_value():
    client = _client()
    await DiscordPlusClient.on_interaction(client, _inter(222, [555], {"custom_id": "was_klaar"}))
    event = _fired(client)[0]
    assert event["value"] is None and event["values"] == [] and event["fields"] == {}


# --- forms -------------------------------------------------------------------------


FORM = {"title": "Snooze", "fields": [{"label": "Minutes", "value": "10"}, {"label": "Note", "required": False}]}


def test_form_fields_get_ids():
    out = BUTTONS_SCHEMA([{"label": "Snooze", "custom_id": "snooze", "form": FORM}])
    assert [f["id"] for f in out[0]["form"]["fields"]] == ["minutes", "note"]
    for bad in (
        {"label": "x", "custom_id": "x", "form": {"title": "t", "fields": [{"label": "A"}, {"label": "a"}]}},
        {"label": "x", "custom_id": "x", "form": {"title": "t", "fields": [{"label": str(i), "id": f"f{i}"} for i in range(6)]}},
        {"label": "x", "entity_id": "light.bank", "action": "toggle", "form": FORM},
    ):
        with pytest.raises(vol.Invalid):
            BUTTONS_SCHEMA([bad])


def _known(buttons):
    known = KnownButtons.__new__(KnownButtons)
    known._store, known.data = MagicMock(), {}
    known.add(buttons)
    return known


async def test_form_button_opens_form_without_event():
    known = _known(BUTTONS_SCHEMA([{"label": "Snooze", "custom_id": "snooze", "form": FORM}]))
    assert known.as_list() == [{"custom_id": "snooze", "label": "Snooze"}]
    client = _client(known=known)
    inter = _inter(222, [555], {"custom_id": "snooze"})
    await DiscordPlusClient.on_interaction(client, inter)
    modal = inter.response.send_modal.await_args.args[0]
    assert modal.custom_id == "snooze" and modal.auto_defer is False
    assert not _fired(client)


async def test_form_answer_fires_event_with_fields():
    known = _known(BUTTONS_SCHEMA([{"label": "Snooze", "custom_id": "snooze", "form": FORM}]))
    client = _client(known=known)
    data = {"custom_id": "snooze", "components": [
        {"type": 1, "components": [{"type": 4, "custom_id": "minutes", "value": "25"}]},
        {"type": 1, "components": [{"type": 4, "custom_id": "note", "value": ""}]}]}
    inter = _inter(222, [555], data, kind=nextcord.InteractionType.modal_submit)
    await DiscordPlusClient.on_interaction(client, inter)
    event = _fired(client)[0]
    assert event["fields"] == {"minutes": "25", "note": ""}
    assert event["value"] == "25" and event["label"] == "Snooze"


async def test_form_answer_denied_without_rights():
    client = _client(known=_known([]))
    data = {"custom_id": "geheim", "components": []}
    inter = _inter(222, [555], data, kind=nextcord.InteractionType.modal_submit)
    await DiscordPlusClient.on_interaction(client, inter)
    assert not _fired(client)


# --- edit, delete, delete_after ------------------------------------------------


def _message(components=()):
    return SimpleNamespace(id=9, components=list(components), edit=AsyncMock(), delete=AsyncMock())


def _bot(msg=None, error=None):
    channel = SimpleNamespace(
        fetch_message=AsyncMock(return_value=msg, side_effect=error),
        send=AsyncMock(return_value=SimpleNamespace(id=5)),
    )
    return SimpleNamespace(get_channel=lambda _id: channel, known=None), channel


def _not_found():
    return nextcord.NotFound(SimpleNamespace(status=404, reason="Not Found"), "Unknown Message")


async def test_edit_only_given_parts():
    msg = _message()
    client, _ = _bot(msg)
    await async_edit(MagicMock(), client, "1", "9", message="✅ Jan")
    assert msg.edit.await_args.kwargs == {"content": "✅ Jan"}
    await async_edit(MagicMock(), client, "1", "9", buttons=[])
    assert msg.edit.await_args.kwargs == {"view": None}  # empty list: buttons removed
    msg.edit.reset_mock()
    await async_edit(MagicMock(), client, "1", "9")
    msg.edit.assert_not_called()


async def test_disable_buttons_keeps_rows_greyed_out():
    rows = [
        _component_factory({"type": 1, "components": [
            {"type": 2, "style": 3, "label": "Ja", "custom_id": "ja"},
            {"type": 2, "style": 4, "label": "Nee", "custom_id": "nee"}]}),
        _component_factory({"type": 1, "components": [
            {"type": 3, "custom_id": "scene", "options": [{"label": "Film", "value": "film"}]}]}),
    ]
    view = disabled_view(_message(rows))
    assert [(i.row, i.disabled) for i in view.children] == [(0, True), (0, True), (1, True)]
    assert view.prevent_update is False  # not in nextcord's view store


async def test_edit_missing_message_is_error_but_delete_is_fine():
    client, _ = _bot(error=_not_found())
    with pytest.raises(HomeAssistantError):
        await async_edit(MagicMock(), client, "1", "9", message="x")
    await async_delete(client, "1", "9")  # already gone: nothing to do


async def test_delete_after_is_passed_on():
    client, channel = _bot()
    hass = MagicMock()
    hass.async_add_executor_job = AsyncMock(return_value=[])
    await async_send(hass, client, ["1"], "Doorbell", delete_after=600)
    assert channel.send.await_args.kwargs["delete_after"] == 600


async def test_edit_service_keeps_or_removes_parts():
    from custom_components.discord_plus import EDIT_SCHEMA, _register_services

    hass = MagicMock()
    _register_services(hass)
    handlers = {c.args[1]: c.args[2] for c in hass.services.async_register.call_args_list}
    assert {"send_message", "send_control_panel", "edit_message", "delete_message"} <= set(handlers)
    with patch("custom_components.discord_plus._client"), patch(
        "custom_components.discord_plus.async_edit", AsyncMock()
    ) as edit:
        data = EDIT_SCHEMA({"channel_id": "1", "message_id": "9", "buttons": None, "message": "ok"})
        await handlers["edit_message"](SimpleNamespace(data=data))
    kwargs = edit.await_args.kwargs
    assert kwargs["buttons"] == []  # null: remove
    assert kwargs["embed"] is None and kwargs["select"] is None  # not given: keep
    assert kwargs["message"] == "ok" and kwargs["disable_buttons"] is False


async def test_select_drops_values_not_in_the_menu():
    menu = _component_factory(
        {"type": 1, "components": [{"type": 3, "custom_id": "scene", "options": [{"label": "Film", "value": "film"}]}]}
    )
    client = _client()
    inter = _inter(222, [555], {"custom_id": "scene", "values": ["film", "lock.voordeur"]}, components=[menu])
    await DiscordPlusClient.on_interaction(client, inter)
    assert _fired(client)[0]["values"] == ["film"]
