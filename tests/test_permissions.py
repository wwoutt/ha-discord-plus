"""Rechten per Discord-rol: wie mag welke knop (custom_id) gebruiken."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import nextcord
import pytest

from custom_components.discord_plus import DiscordPlusClient
from custom_components.discord_plus.const import CONF_ALLOWED_USERS, CONF_ROLE_RULES
from custom_components.discord_plus.known import KnownButtons
from custom_components.discord_plus.permissions import (
    build_options,
    is_allowed,
    normalize_rules,
)

RULES = {
    "555": {"name": "Printbeheer", "allow": ["pb_pauzeer", "pb_hervat"]},
    "777": {"name": "Alles print", "allow": ["pb_*"]},
}


@pytest.mark.parametrize(
    ("user", "roles", "custom_id", "expected"),
    [
        (111, [], "wat_dan_ook", True),  # beheerder mag alles
        (222, [555], "pb_pauzeer", True),  # rol, exacte knop
        (222, [555], "pb_negeer", False),  # rol, knop niet aangevinkt
        (222, [777], "pb_negeer_hervat", True),  # rol, patroon pb_*
        (222, [777], "licht_aan", False),  # patroon past niet
        (222, [999], "pb_pauzeer", False),  # rol zonder regel
        (222, [], "pb_pauzeer", False),  # geen rollen (bv. DM)
        (222, [999, 555], "pb_hervat", True),  # één passende rol is genoeg
    ],
)
def test_is_allowed(user, roles, custom_id, expected):
    assert is_allowed(user, roles, custom_id, {111}, RULES) is expected


def test_normalize_rules_cleans_input():
    raw = {
        555: {"name": " Print ", "allow": [" pb_pauzeer ", "pb_pauzeer", "", 3]},
        "abc": {"name": "geen id", "allow": ["x"]},  # geen numeriek rol-ID
        "666": {"name": "leeg", "allow": []},  # zonder rechten: weg
        "777": "kapot",
    }
    assert normalize_rules(raw) == {"555": {"name": "Print", "allow": ["pb_pauzeer"]}}
    assert normalize_rules(None) == {}


def test_build_options_keeps_other_options_and_requires_admin():
    out = build_options({"iets": 1}, ["111", " 222 "], RULES)
    assert out == {"iets": 1, CONF_ALLOWED_USERS: "111, 222", CONF_ROLE_RULES: RULES}
    with pytest.raises(ValueError):
        build_options({}, ["geen-getal"], RULES)


def _interaction(user_id, roles, custom_id):
    return SimpleNamespace(
        type=nextcord.InteractionType.component,
        data={"custom_id": custom_id},
        user=SimpleNamespace(id=user_id, _roles=roles, __str__=lambda s: "gebruiker"),
        channel_id=42,
        message=SimpleNamespace(id=7, components=[]),
        response=SimpleNamespace(send_message=AsyncMock()),
    )


def _client():
    client = DiscordPlusClient.__new__(DiscordPlusClient)  # geen netwerk
    client.hass, client.allowed, client.rules = MagicMock(), {111}, RULES
    return client


async def test_role_click_allowed_fires_event_with_roles():
    client = _client()
    await DiscordPlusClient.on_interaction(client, _interaction(222, [555], "pb_hervat"))
    client.hass.bus.async_fire.assert_called_once()
    data = client.hass.bus.async_fire.call_args.args[1]
    assert data["custom_id"] == "pb_hervat" and data["roles"] == ["555"]


async def test_role_click_on_other_button_denied():
    client = _client()
    inter = _interaction(222, [555], "pb_negeer")
    await DiscordPlusClient.on_interaction(client, inter)
    assert all(c.args[0] == "discord_plus_denied" for c in client.hass.bus.async_fire.call_args_list)
    assert inter.response.send_message.await_args.kwargs["ephemeral"] is True


def test_known_buttons_records_labels():
    store = MagicMock()
    known = KnownButtons.__new__(KnownButtons)
    known._store, known.data = store, {}
    known.add([{"label": "Pauzeer", "custom_id": "pb_pauzeer"}, {"label": "Hervat", "custom_id": "pb_hervat"}])
    known.add([{"label": "Pauzeer!", "custom_id": "pb_pauzeer"}])
    assert known.data == {"pb_pauzeer": {"label": "Pauzeer!"}, "pb_hervat": {"label": "Hervat"}}
    assert store.async_delay_save.call_count == 2
    known.add([{"label": "Pauzeer!", "custom_id": "pb_pauzeer"}])  # niets nieuw: niet opslaan
    assert store.async_delay_save.call_count == 2


def _ws(entry_options):
    entry = MagicMock(options=entry_options)
    hass = MagicMock()
    hass.config_entries.async_loaded_entries.return_value = [entry]
    connection = MagicMock()
    connection.user.is_admin = True
    return hass, connection, entry


def test_ws_save_updates_options():
    from custom_components.discord_plus.panel import ws_save_permissions

    hass, conn, entry = _ws({"iets": 1})
    ws_save_permissions(hass, conn, {"id": 5, "type": "discord_plus/save_permissions", "admins": ["111"], "rules": RULES})
    options = hass.config_entries.async_update_entry.call_args.kwargs["options"]
    assert options[CONF_ROLE_RULES] == RULES and options["iets"] == 1
    conn.send_result.assert_called_once()


def test_ws_save_refuses_without_admin():
    from custom_components.discord_plus.panel import ws_save_permissions

    hass, conn, _ = _ws({})
    ws_save_permissions(hass, conn, {"id": 5, "type": "discord_plus/save_permissions", "admins": [], "rules": {}})
    hass.config_entries.async_update_entry.assert_not_called()
    assert conn.send_error.call_args.args[1] == "invalid"


async def test_options_flow_keeps_role_rules():
    from custom_components.discord_plus.config_flow import DiscordPlusOptionsFlow

    flow = DiscordPlusOptionsFlow()
    flow.hass = MagicMock()
    flow.handler = "abc"
    flow.flow_id = "f1"
    entry = MagicMock(options={CONF_ROLE_RULES: RULES, CONF_ALLOWED_USERS: "111"}, data={})
    flow.hass.config_entries.async_get_known_entry.return_value = entry
    with patch.object(type(flow), "config_entry", entry):
        result = await flow.async_step_init({CONF_ALLOWED_USERS: "111, 222"})
    assert result["data"] == {CONF_ROLE_RULES: RULES, CONF_ALLOWED_USERS: "111, 222"}


def test_ws_save_entity_rules_and_slash():
    from custom_components.discord_plus.const import CONF_ENTITY_RULES, CONF_SLASH
    from custom_components.discord_plus.panel import ws_save_permissions

    hass, conn, _ = _ws({CONF_ENTITY_RULES: {"1": "oud"}})
    ent = {"555": {"name": "W", "areas": ["woonkamer"], "sensitive": False}}
    ws_save_permissions(hass, conn, {"id": 5, "type": "discord_plus/save_permissions", "admins": ["111"],
                                     "rules": {}, "entity_rules": ent, "slash_command": True})
    options = hass.config_entries.async_update_entry.call_args.kwargs["options"]
    assert options[CONF_ENTITY_RULES]["555"]["areas"] == ["woonkamer"]
    assert options[CONF_SLASH] is True


def test_build_options_keeps_entity_rules_when_not_given():
    from custom_components.discord_plus.const import CONF_ENTITY_RULES, CONF_SLASH

    out = build_options({CONF_ENTITY_RULES: {"x": 1}, CONF_SLASH: True}, ["111"], {})
    assert out[CONF_ENTITY_RULES] == {"x": 1} and out[CONF_SLASH] is True
