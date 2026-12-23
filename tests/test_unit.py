"""Unit-tests zonder draaiende Home Assistant (alleen het homeassistant-pakket nodig)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import nextcord
import pytest
import voluptuous as vol

from custom_components.discord_plus import DiscordPlusClient, parse_user_ids
from custom_components.discord_plus.const import EVENT_BUTTON
from custom_components.discord_plus.i18n import I18n, load_translations

I18N = I18n(load_translations())
from custom_components.discord_plus.sender import BUTTONS_SCHEMA, build_embed, build_view


def test_parse_user_ids():
    assert parse_user_ids("123, 456;abc") == {123, 456}
    assert parse_user_ids(None) == set()
    assert parse_user_ids(["1", " 2 "]) == {1, 2}


def test_buttons_schema_defaults_and_limits():
    out = BUTTONS_SCHEMA([{"label": "Pauzeer", "custom_id": "pb_pauzeer"}])
    assert out[0]["style"] == "secondary"
    with pytest.raises(vol.Invalid):
        BUTTONS_SCHEMA([{"label": "x", "custom_id": "y", "style": "paars"}])
    with pytest.raises(vol.Invalid):
        BUTTONS_SCHEMA([{"label": "x", "custom_id": f"c{i}"} for i in range(26)])


@pytest.mark.asyncio
async def test_build_view_rows_and_not_stored():
    btns = [{"label": f"b{i}", "custom_id": f"c{i}", "style": "danger"} for i in range(6)]
    view = build_view(btns)
    rows = view.to_components()
    assert len(rows) == 2 and len(rows[0]["components"]) == 5
    # prevent_update=False => nextcord slaat de view niet op (geen auto-defer)
    assert view.prevent_update is False
    assert build_view([]) is None


def test_build_embed():
    assert build_embed(None) == []
    [embed] = build_embed(
        {"title": "T", "description": "D", "fields": [{"name": "a", "value": "b"}]}
    )
    assert embed.title == "T" and embed.fields[0].name == "a"


def _interaction(user_id: int, custom_id: str = "pb_negeer"):
    btn = SimpleNamespace(custom_id=custom_id, label="Negeer")
    return SimpleNamespace(
        type=nextcord.InteractionType.component,
        data={"custom_id": custom_id},
        user=SimpleNamespace(id=user_id, __str__=lambda s: "gebruiker"),
        channel_id=42,
        message=SimpleNamespace(id=7, components=[SimpleNamespace(children=[btn])]),
        response=SimpleNamespace(send_message=AsyncMock()),
    )


@pytest.mark.asyncio
async def test_interaction_allowed_fires_event():
    hass = MagicMock()
    client = DiscordPlusClient.__new__(DiscordPlusClient)  # geen netwerk
    client.hass, client.allowed = hass, {111}
    client.i18n = I18N
    hass.config.language = "en"
    inter = _interaction(111)
    await DiscordPlusClient.on_interaction(client, inter)
    hass.bus.async_fire.assert_called_once()
    event, data = hass.bus.async_fire.call_args.args
    assert event == EVENT_BUTTON
    assert data["custom_id"] == "pb_negeer" and data["label"] == "Negeer"
    assert inter.response.send_message.await_args.kwargs["ephemeral"] is True


@pytest.mark.asyncio
async def test_interaction_denied_no_event():
    hass = MagicMock()
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass, client.allowed = hass, {111}
    client.i18n = I18N
    hass.config.language = "en"
    inter = _interaction(999)
    await DiscordPlusClient.on_interaction(client, inter)
    assert [c.args[0] for c in hass.bus.async_fire.call_args_list] == ["discord_plus_denied"]
    assert "999" in inter.response.send_message.await_args.args[0]
