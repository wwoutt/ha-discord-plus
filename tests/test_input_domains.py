"""More control domains, /ha panels and favourites, PIN and four-eyes, DMs, reactions, ask,
own commands, forms with menus and files, select menus of users/roles/channels, the event entity."""

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import voluptuous as vol

from custom_components.discord_plus import DiscordPlusClient, form_answers
from custom_components.discord_plus.commands import COMMAND_SCHEMA, handle_custom_command, own_payload
from custom_components.discord_plus.const import EVENT_COMMAND, EVENT_MESSAGE, EVENT_REACTION
from custom_components.discord_plus.control import ControlError, needs_code, service_call, state_line
from custom_components.discord_plus.entity_rights import action_allowed, needs_confirm, panel_action
from custom_components.discord_plus.event import event_type
from custom_components.discord_plus.i18n import I18n, load_translations
from custom_components.discord_plus.inputs import (
    MessageInputs,
    answer_ask,
    async_ask,
    async_handle_dm,
    async_handle_reaction,
)
from custom_components.discord_plus.layout import select_payload
from custom_components.discord_plus.people import apply_pins, check_pin, hash_pin, normalize_people, public_people
from custom_components.discord_plus.sender import FORM_SCHEMA, SELECT_SCHEMA, form_payload
from custom_components.discord_plus.slash import entity_actions

I18N = I18n(load_translations())
ADMIN = 111111111111111111
USER = 222222222222222222


def _state(entity_id, state, **attrs):
    return SimpleNamespace(entity_id=entity_id, state=state, name=entity_id.split(".")[1], attributes=attrs,
                           last_changed=datetime(2026, 1, 1, tzinfo=timezone.utc))


def _hass(*states):
    hass = MagicMock()
    by_id = {s.entity_id: s for s in states}
    hass.states.get.side_effect = by_id.get
    hass.config.units.temperature_unit = "°C"
    hass.config.language = "en"
    return hass


def _inputs():
    with patch("custom_components.discord_plus.inputs.Store"):
        return MessageInputs(MagicMock())


def _client():
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass = _hass()
    client.allowed, client.rules, client.entity_rules, client.people = {ADMIN}, {}, {}, {}
    client.i18n = I18N
    client.inputs = _inputs()
    client.assist_enabled = False
    client.commands = None
    return client


# --- actions with a value, new domains ---------------------------------------------


def test_value_actions_need_a_short_value():
    assert action_allowed("climate", "hvac_mode=heat")
    assert not action_allowed("climate", "hvac_mode")
    assert not action_allowed("climate", "hvac_mode=a:b")
    assert not action_allowed("light", "toggle=on")
    assert action_allowed("vacuum", "return_to_base") and not action_allowed("vacuum", "unlock")


def test_sensitive_new_domains():
    assert needs_confirm("valve", "open_valve") and not needs_confirm("valve", "stop_valve")
    assert needs_confirm("alarm_control_panel", "alarm_disarm")
    assert not needs_confirm("alarm_control_panel", "alarm_arm_away")
    assert not needs_confirm("camera", "snapshot")


def test_service_call_maps_and_checks_values():
    climate = _state("climate.living", "heat", temperature=21.5, min_temp=7, max_temp=22,
                     hvac_modes=["off", "heat"], target_temp_step=1)
    hass = _hass(climate, _state("light.hall", "on", supported_color_modes=["brightness"]),
                 _state("number.fan", "3", step=1, min=0, max=3), _state("cover.blind", "open", current_position=90))
    assert service_call(hass, "climate.living", "temperature_up") == (
        "climate", "set_temperature", {"entity_id": "climate.living", "temperature": 22})  # clamped to max
    assert service_call(hass, "climate.living", "hvac_mode=heat")[1:] == (
        "set_hvac_mode", {"entity_id": "climate.living", "hvac_mode": "heat"})
    with pytest.raises(ControlError):
        service_call(hass, "climate.living", "hvac_mode=cool")  # not offered by this entity
    assert service_call(hass, "light.hall", "brightness_up")[2]["brightness_step_pct"] == 20
    with pytest.raises(ControlError):
        service_call(hass, "light.hall", "color_warm")  # no colour temperature
    assert service_call(hass, "number.fan", "increment")[2]["value"] == 3
    assert service_call(hass, "cover.blind", "position_up")[2]["position"] == 100


def test_alarm_code_only_when_the_alarm_wants_one():
    hass = _hass(_state("alarm_control_panel.home", "disarmed", code_format="number", code_arm_required=False),
                 _state("alarm_control_panel.free", "disarmed"))
    assert needs_code(hass, "alarm_control_panel.home", "alarm_disarm")
    assert not needs_code(hass, "alarm_control_panel.home", "alarm_arm_away")
    assert not needs_code(hass, "alarm_control_panel.free", "alarm_disarm")
    assert service_call(hass, "alarm_control_panel.home", "alarm_disarm", "1234")[2]["code"] == "1234"


def test_state_line_details_and_last_changed():
    hass = _hass(_state("climate.living", "heat", current_temperature=19.5, temperature=21))
    line = state_line(hass, "climate.living", I18N, "en", detail=True)
    assert "19.5 °C → 21 °C" in line and "<t:1767225600:R>" in line


def test_entity_actions_lists_every_value():
    hass = _hass(_state("media_player.tv", "on", source_list=["HDMI 1", "Netflix"]))
    actions = entity_actions(hass, "media_player.tv")
    assert actions[0] == "status" and "source=Netflix" in actions and "source" not in actions


def test_panel_action_for_new_domains():
    assert panel_action("vacuum.robot", "cleaning") == "return_to_base"
    assert panel_action("water_heater.boiler", "off") == "turn_on"
    assert panel_action("camera.door", "idle") == "snapshot"


# --- PIN and four-eyes ------------------------------------------------------------------


def test_pin_is_only_stored_as_hash():
    stored = hash_pin("4321")
    assert "4321" not in stored and check_pin(stored, "4321") and not check_pin(stored, "1234")
    raw = {str(USER): {"person": "person.sam", "pin": "4321", "approval": True}}
    people = normalize_people(apply_pins(raw, {}))
    link = people[str(USER)]
    assert link["approval"] and check_pin(link["pin_hash"], "4321") and "pin" not in link
    shown = public_people(people)[str(USER)]
    assert shown["pin_set"] and "pin_hash" not in shown
    kept = normalize_people(apply_pins({str(USER): {**shown}}, people))  # unchanged in the panel
    assert kept[str(USER)]["pin_hash"] == link["pin_hash"]
    removed = normalize_people(apply_pins({str(USER): {"person": "person.sam"}}, people))
    assert "pin_hash" not in removed[str(USER)]


# --- message inputs: expiry, once, cooldown, ask ------------------------------------------


def test_expires_once_and_cooldown():
    inputs = _inputs()
    inputs.add("1", reaction_id=None, expires=10, once=True)
    assert inputs.closed("1") is None
    assert inputs.clicked("1") and inputs.closed("1") == "already_answered"
    inputs.data["2"] = {"expires": 1.0}
    assert inputs.closed("2") == "expired"
    assert inputs.cooldown_left("btn", USER, 30) == 0
    assert inputs.cooldown_left("btn", USER, 30) > 0
    assert inputs.cooldown_left("btn", ADMIN, 30) == 0  # per user


async def test_ask_returns_first_answer_or_timeout():
    client = _client()
    task = asyncio.ensure_future(async_ask(client, "55", 5))
    await asyncio.sleep(0)
    assert answer_ask(client, {"message_id": "55", "custom_id": "yes"})
    assert not answer_ask(client, {"message_id": "55", "custom_id": "no"})  # only the first
    result = await task
    assert result["answered"] and result["custom_id"] == "yes"
    assert (await async_ask(client, "56", 0.01))["answered"] is False


# --- forms with menus and files, select types ----------------------------------------------


def test_form_with_select_and_file():
    form = FORM_SCHEMA({"title": "Report", "fields": [
        {"label": "Room", "type": "select", "options": ["Hall", "Kitchen"]},
        {"label": "Photo", "type": "file", "required": False},
        {"label": "Note"}]})
    payload = form_payload("report", form)
    assert [c["type"] for c in payload["components"]] == [18, 18, 18]
    assert [c["component"]["type"] for c in payload["components"]] == [3, 19, 4]
    with pytest.raises(vol.Invalid):
        FORM_SCHEMA({"title": "x", "fields": [{"label": "Room", "type": "select"}]})
    data = {
        "components": [
            {"type": 18, "component": {"type": 3, "custom_id": "room", "values": ["Hall", "Attic"]}},
            {"type": 18, "component": {"type": 19, "custom_id": "photo", "values": ["9"]}},
            {"type": 18, "component": {"type": 4, "custom_id": "note", "value": "wet"}},
        ],
        "resolved": {"attachments": {"9": {"filename": "a.jpg", "url": "https://cdn/a.jpg", "size": 5}}},
    }
    fields, files = form_answers(data, form)
    assert fields == {"room": "Hall", "photo": "https://cdn/a.jpg", "note": "wet"}  # "Attic" is no option
    assert files[0]["name"] == "a.jpg" and files[0]["field"] == "photo"


def test_user_select_has_no_options():
    select = SELECT_SCHEMA({"custom_id": "who", "type": "user", "max_values": 2})
    assert select_payload(select) == {"type": 5, "custom_id": "who", "min_values": 1, "max_values": 2}
    with pytest.raises(vol.Invalid):
        SELECT_SCHEMA({"custom_id": "who", "type": "role", "options": ["a"]})
    with pytest.raises(vol.Invalid):
        SELECT_SCHEMA({"custom_id": "menu"})  # a normal menu still needs options


# --- own commands and the message menu -------------------------------------------------------


def test_command_schema():
    cmd = COMMAND_SCHEMA({"name": "Vacuum", "description": "Start", "options": [
        {"name": "speed", "type": "integer", "choices": ["1", "2"]}, {"name": "room", "required": True}]})
    assert cmd["name"] == "vacuum" and cmd["options"][0]["name"] == "room"  # required first
    assert own_payload(cmd)["options"][1]["choices"][0] == {"name": "1", "value": 1}
    with pytest.raises(vol.Invalid):
        COMMAND_SCHEMA({"name": "ha", "description": "x"})


def _command_inter(user_id, name, data_type=1, **extra):
    return SimpleNamespace(
        user=SimpleNamespace(id=user_id, _roles=[], __str__=lambda s: "sam"),
        locale="en", channel_id=42, channel=MagicMock(),
        data={"name": name, "type": data_type, **extra},
        response=SimpleNamespace(send_message=AsyncMock()),
    )


async def test_own_command_needs_rights():
    client = _client()
    client.commands = SimpleNamespace(get=lambda n: {"name": n} if n == "vacuum" else None)
    inter = _command_inter(USER, "vacuum", options=[{"name": "room", "value": "hall"}])
    await handle_custom_command(client, inter)
    assert all(c.args[0] == "discord_plus_denied" for c in client.hass.bus.async_fire.call_args_list)
    client.rules = {str(USER): {"user": True, "allow": ["cmd:vacuum"]}}
    with patch("custom_components.discord_plus.permissions.applicable_rules", return_value=[{"allow": ["cmd:vacuum"]}]):
        await handle_custom_command(client, inter)
    event, data = client.hass.bus.async_fire.call_args.args
    assert event == EVENT_COMMAND and data["options"] == {"room": "hall"}


# --- DMs, Assist, reactions -----------------------------------------------------------------


def _dm(user_id, text="hi"):
    return SimpleNamespace(
        author=SimpleNamespace(id=user_id, bot=False, __str__=lambda s: "sam"), guild=None, content=text,
        attachments=[], channel=SimpleNamespace(id=7, send=AsyncMock()), id=8,
    )


async def test_dm_fires_event_only_with_rights():
    client = _client()
    client.async_member_roles = AsyncMock(return_value={})
    await async_handle_dm(client, _dm(USER))
    assert all(c.args[0] == "discord_plus_denied" for c in client.hass.bus.async_fire.call_args_list)
    message = _dm(ADMIN, "lights off")
    await async_handle_dm(client, message)
    event, data = client.hass.bus.async_fire.call_args.args
    assert event == EVENT_MESSAGE and data["content"] == "lights off" and data["source"] == "dm"
    message.channel.send.assert_not_called()  # Assist is off


@patch.object(DiscordPlusClient, "user", SimpleNamespace(id=999))
async def test_reaction_only_on_known_messages():
    client = _client()
    client.inputs.add("8", reaction_id="vote", expires=None, once=False)
    member = SimpleNamespace(bot=False, _roles=[], __str__=lambda s: "sam")
    payload = SimpleNamespace(message_id=8, user_id=ADMIN, member=member, emoji="👍", channel_id=7)
    await async_handle_reaction(client, payload)
    event, data = client.hass.bus.async_fire.call_args.args
    assert event == EVENT_REACTION and data["reaction_id"] == "vote" and data["emoji"] == "👍"
    client.hass.bus.async_fire.reset_mock()
    await async_handle_reaction(client, SimpleNamespace(**{**vars(payload), "message_id": 9}))
    await async_handle_reaction(client, SimpleNamespace(**{**vars(payload), "user_id": 999}))  # the bot itself
    assert all(c.args[0] == "discord_plus_denied" for c in client.hass.bus.async_fire.call_args_list)


def test_event_types():
    assert event_type("discord_plus_klik", {"entity_id": "light.x"}) == "control"
    assert event_type("discord_plus_klik", {"fields": {"a": "b"}}) == "form"
    assert event_type("discord_plus_klik", {"values": ["a"]}) == "select"
    assert event_type("discord_plus_klik", {}) == "button"
    assert event_type(EVENT_REACTION, {}) == "reaction"
