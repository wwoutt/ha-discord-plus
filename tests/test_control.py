"""Bediening vanuit Discord: service-call, logboek, bedieningspaneel en klik-afhandeling."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import nextcord
import pytest

from homeassistant.exceptions import HomeAssistantError

from custom_components.discord_plus import DiscordPlusClient
from custom_components.discord_plus.const import EVENT_BUTTON
from custom_components.discord_plus.control import (
    async_control,
    build_panel,
    panel_entities,
    state_line,
)
from custom_components.discord_plus.entity_rights import EntityFacts
from custom_components.discord_plus.i18n import I18n, load_translations

I18N = I18n(load_translations())

STATES = {
    "light.bank": SimpleNamespace(entity_id="light.bank", state="on", name="Bank"),
    "lock.voordeur": SimpleNamespace(entity_id="lock.voordeur", state="locked", name="Voordeur"),
    "scene.film": SimpleNamespace(entity_id="scene.film", state="2026-12-07T10:00:00", name="Film"),
}


def _hass():
    hass = MagicMock()
    hass.states.get.side_effect = STATES.get
    hass.services.async_call = AsyncMock()
    hass.config.language = "en"
    return hass


def test_state_line():
    hass = _hass()
    assert state_line(hass, "light.bank", I18N, "nl") == "💡 Bank: aan"
    assert state_line(hass, "light.bank", I18N, "en") == "💡 Bank: on"
    assert state_line(hass, "lock.voordeur", I18N, "nl") == "🔒 Voordeur: op slot"
    assert state_line(hass, "scene.film", I18N, "en") == "🎬 Film"  # tijdstempel tonen heeft geen zin
    assert state_line(hass, "light.weg", I18N, "en") == "💡 light.weg: does not exist"


async def test_async_control_calls_service_and_logs():
    hass = _hass()
    await async_control(hass, I18N, "light.bank", "toggle", "piet")
    call = hass.services.async_call.await_args
    assert call.args == ("light", "toggle", {"entity_id": "light.bank"})
    assert call.kwargs["blocking"] is True
    event = hass.bus.async_fire.call_args
    assert event.args[0] == "logbook_entry"
    assert event.args[1]["entity_id"] == "light.bank" and "piet" in event.args[1]["name"]
    assert event.kwargs["context"] is call.kwargs["context"]
    assert event.args[1]["message"] == "chose 'Toggle'"  # HA-taal: Engels


async def test_async_control_status_does_not_call_service():
    hass = _hass()
    await async_control(hass, I18N, "light.bank", "status", "piet")
    hass.services.async_call.assert_not_called()


@pytest.mark.parametrize(
    ("entity_id", "action"),
    [("light.bank", "unlock"), ("sensor.x", "status"), ("light.weg", "toggle")],
)
async def test_async_control_refuses(entity_id, action):
    with pytest.raises(HomeAssistantError):
        await async_control(_hass(), I18N, entity_id, action, "piet")


def test_build_panel_and_read_back():
    content, buttons = build_panel(_hass(), "🎛️ **Huis**", ["light.bank", "lock.voordeur", "scene.film"], I18N, "nl")
    assert content.splitlines() == ["🎛️ **Huis**", "💡 Bank: aan", "🔒 Voordeur: op slot", "🎬 Film"]
    ids = [b["custom_id"] for b in buttons]
    assert ids == ["dp:toggle:light.bank", "dp:unlock:lock.voordeur", "dp:turn_on:scene.film", "dp:refresh"]
    assert buttons[0]["style"] == "success" and buttons[0]["label"] == "Bank"
    rows = [SimpleNamespace(children=[SimpleNamespace(custom_id=cid) for cid in ids])]
    assert panel_entities(rows) == ["light.bank", "lock.voordeur", "scene.film"]


# --- klikken op bedieningsknoppen ----------------------------------------------


def _client(entity_rules=None):
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass = _hass()
    client.allowed, client.rules = {111}, {}
    client.entity_rules = entity_rules or {}
    client.i18n = I18N
    return client


def _click(user_id, roles, custom_id, ids=()):
    rows = [SimpleNamespace(children=[SimpleNamespace(custom_id=c, label=c) for c in ids])]
    return SimpleNamespace(
        type=nextcord.InteractionType.component,
        locale="nl",  # Discord van de klikker staat op Nederlands
        data={"custom_id": custom_id},
        user=SimpleNamespace(id=user_id, _roles=roles, __str__=lambda s: "piet"),
        channel_id=42,
        message=SimpleNamespace(id=7, components=rows, content="🎛️ **Huis**\noud", edit=AsyncMock()),
        response=SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock(), edit_message=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )


FACTS = EntityFacts("light.bank", "light", "woonkamer", frozenset())
ROLE = {"555": {"name": "W", "entities": [], "areas": ["woonkamer"], "domains": [], "labels": [], "sensitive": False}}


async def test_click_control_button_with_role():
    client = _client(ROLE)
    inter = _click(222, [555], "dp:toggle:light.bank")
    with patch("custom_components.discord_plus.control.entity_facts", return_value=FACTS):
        await DiscordPlusClient.on_interaction(client, inter)
    client.hass.services.async_call.assert_awaited_once()
    assert inter.followup.send.await_args.kwargs["ephemeral"] is True
    inter.message.edit.assert_not_called()  # geen paneel: bericht blijft
    fired = [c for c in client.hass.bus.async_fire.call_args_list if c.args[0] == EVENT_BUTTON]
    assert fired[0].args[1]["entity_id"] == "light.bank" and fired[0].args[1]["action"] == "toggle"


async def test_click_control_button_denied_without_rights():
    client = _client(ROLE)
    inter = _click(222, [999], "dp:toggle:light.bank")
    with patch("custom_components.discord_plus.control.entity_facts", return_value=FACTS):
        await DiscordPlusClient.on_interaction(client, inter)
    client.hass.services.async_call.assert_not_called()
    assert "Geen toegang" in inter.response.send_message.await_args.args[0]


async def test_click_on_panel_rebuilds_message():
    client = _client()
    ids = ["dp:toggle:light.bank", "dp:refresh"]
    inter = _click(111, [], "dp:toggle:light.bank", ids)
    with patch("custom_components.discord_plus.control.entity_facts", return_value=FACTS):
        await DiscordPlusClient.on_interaction(client, inter)
    kwargs = inter.message.edit.await_args.kwargs
    assert kwargs["content"].splitlines() == ["🎛️ **Huis**", "💡 Bank: on"]  # openbaar: HA-taal
    assert inter.followup.send.await_args.args[0] == "✅ 💡 Bank: aan"  # privé: Discord-taal
    assert kwargs["view"] is not None


async def test_refresh_only_rebuilds():
    client = _client()
    inter = _click(222, [], "dp:refresh", ["dp:toggle:light.bank", "dp:refresh"])
    await DiscordPlusClient.on_interaction(client, inter)
    client.hass.services.async_call.assert_not_called()
    inter.response.edit_message.assert_awaited_once()  # the click's answer, so private panels work too


# --- knoppen-schema ---------------------------------------------------------------


def test_button_schema_entity_button_gets_control_id():
    from custom_components.discord_plus.sender import BUTTONS_SCHEMA

    out = BUTTONS_SCHEMA([{"label": "Lamp", "entity_id": "light.bank", "action": "toggle"}])
    assert out[0]["custom_id"] == "dp:toggle:light.bank"
    assert "entity_id" not in out[0] and out[0]["style"] == "secondary"


@pytest.mark.parametrize(
    "button",
    [
        {"label": "x", "custom_id": "dp:toggle:light.bank"},  # gereserveerd voorvoegsel
        {"label": "x", "custom_id": "a", "entity_id": "light.bank", "action": "toggle"},
        {"label": "x", "entity_id": "light.bank"},  # action ontbreekt
        {"label": "x", "entity_id": "light.bank", "action": "unlock"},  # past niet
        {"label": "x", "entity_id": "sensor.temp", "action": "status"},  # niet bedienbaar
        {"label": "x"},
    ],
)
def test_button_schema_refuses(button):
    import voluptuous as vol

    from custom_components.discord_plus.sender import BUTTONS_SCHEMA

    with pytest.raises(vol.Invalid):
        BUTTONS_SCHEMA([button])


def test_known_buttons_skip_control_buttons():
    from custom_components.discord_plus.known import KnownButtons

    known = KnownButtons.__new__(KnownButtons)
    known._store, known.data = MagicMock(), {}
    known.add([{"label": "Lamp", "custom_id": "dp:toggle:light.bank"}])
    assert known.data == {}
