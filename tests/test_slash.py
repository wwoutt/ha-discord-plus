"""Slash-commando /ha: registratie, autocomplete en uitvoeren met rechten."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import nextcord

from custom_components.discord_plus import DiscordPlusClient
from custom_components.discord_plus.entity_rights import EntityFacts
from custom_components.discord_plus.i18n import I18n, load_translations
from custom_components.discord_plus.slash import async_sync_command, command_payload

I18N = I18n(load_translations())

STATES = {
    "light.bank": SimpleNamespace(entity_id="light.bank", state="on", name="Bank"),
    "light.keuken": SimpleNamespace(entity_id="light.keuken", state="off", name="Keuken"),
}
FACTS = {
    "light.bank": EntityFacts("light.bank", "light", "woonkamer", frozenset()),
    "light.keuken": EntityFacts("light.keuken", "light", "keuken", frozenset()),
}
ROLE = {"555": {"name": "W", "entities": [], "areas": ["woonkamer"], "domains": [], "labels": [], "sensitive": False}}
PATCH_FACTS = patch("custom_components.discord_plus.slash.entity_facts", side_effect=lambda h, e: FACTS[e])
PATCH_FACTS_ER = patch("custom_components.discord_plus.entity_rights.entity_facts", side_effect=lambda h, e: FACTS[e])


def _client(enabled=True):
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass = MagicMock()
    client.hass.states.get.side_effect = STATES.get
    client.hass.states.async_all.return_value = list(STATES.values())
    client.hass.services.async_call = AsyncMock()
    client.allowed, client.rules, client.entity_rules = {111}, {}, ROLE
    client.slash_enabled = enabled
    client.favorites = None
    client.hass.config.language = "en"
    client.i18n = I18N
    return client


def _inter(kind, user_id, roles, options, locale=None):
    return SimpleNamespace(
        type=kind,
        locale=locale,
        data={"name": "ha", "options": options},
        user=SimpleNamespace(id=user_id, _roles=roles, __str__=lambda s: "piet"),
        channel_id=42,
        message=None,
        response=SimpleNamespace(send_autocomplete=AsyncMock(), defer=AsyncMock(), send_message=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )


def test_payload_has_autocomplete_and_choices():
    payload = command_payload(I18N)
    assert payload["name"] == "ha" and payload["description"] == "Control Home Assistant"
    entity, action, area = payload["options"]
    assert entity["name"] == "entity" and entity["name_localizations"]["nl"] == "entiteit"
    assert entity["autocomplete"] is True and entity["required"] is False  # empty: panel
    assert action["autocomplete"] is True and "choices" not in action
    assert area["name"] == "area" and area["autocomplete"] is True


async def test_autocomplete_only_shows_allowed_entities():
    client = _client()
    inter = _inter(nextcord.InteractionType.application_command_autocomplete, 222, [555],
                   [{"name": "entity", "value": "", "focused": True}])
    with PATCH_FACTS_ER:
        await DiscordPlusClient.on_interaction(client, inter)
    assert inter.response.send_autocomplete.await_args.args[0] == {"Bank (light.bank)": "light.bank"}


async def test_autocomplete_filters_on_query_for_admin():
    client = _client()
    inter = _inter(nextcord.InteractionType.application_command_autocomplete, 111, [],
                   [{"name": "entity", "value": "keu", "focused": True}])
    with PATCH_FACTS_ER:
        await DiscordPlusClient.on_interaction(client, inter)
    assert inter.response.send_autocomplete.await_args.args[0] == {"Keuken (light.keuken)": "light.keuken"}


async def test_command_controls_allowed_entity():
    client = _client()
    inter = _inter(nextcord.InteractionType.application_command, 222, [555],
                   [{"name": "entity", "value": "light.bank"}, {"name": "action", "value": "turn_off"}])
    with PATCH_FACTS:
        await DiscordPlusClient.on_interaction(client, inter)
    assert client.hass.services.async_call.await_args.args[:2] == ("light", "turn_off")
    assert inter.followup.send.await_args.args[0].startswith("✅")


async def test_command_denied_for_other_entity():
    client = _client()
    inter = _inter(nextcord.InteractionType.application_command, 222, [555],
                   [{"name": "entity", "value": "light.keuken"}, {"name": "action", "value": "toggle"}])
    with PATCH_FACTS:
        await DiscordPlusClient.on_interaction(client, inter)
    client.hass.services.async_call.assert_not_called()
    assert inter.followup.send.await_args.args[0].startswith("⛔")


async def test_command_refused_when_disabled():
    client = _client(enabled=False)
    inter = _inter(nextcord.InteractionType.application_command, 111, [],
                   [{"name": "entity", "value": "light.bank"}])
    await DiscordPlusClient.on_interaction(client, inter)
    client.hass.services.async_call.assert_not_called()
    assert "disabled" in inter.followup.send.await_args.args[0]


async def test_status_is_default_and_does_not_call_service():
    client = _client()
    inter = _inter(nextcord.InteractionType.application_command, 111, [],
                   [{"name": "entity", "value": "light.bank"}])
    with PATCH_FACTS:
        await DiscordPlusClient.on_interaction(client, inter)
    client.hass.services.async_call.assert_not_called()
    assert inter.followup.send.await_args.args[0] == "💡 Bank: on"


async def test_reply_follows_discord_language():
    client = _client()
    inter = _inter(nextcord.InteractionType.application_command, 111, [],
                   [{"name": "entity", "value": "light.bank"}], locale="nl")
    with PATCH_FACTS:
        await DiscordPlusClient.on_interaction(client, inter)
    assert inter.followup.send.await_args.args[0] == "💡 Bank: aan"


def _sync_client(existing):
    client = MagicMock()
    client.application_id = 9
    client.commands = None
    client.i18n = I18N

    async def guilds(limit=None):
        yield SimpleNamespace(id=1, name="Server")

    client.fetch_guilds = guilds
    client.http.upsert_guild_command = AsyncMock()
    client.http.get_guild_commands = AsyncMock(return_value=existing)
    client.http.delete_guild_command = AsyncMock()
    return client


async def test_sync_enable_upserts_ha_and_link():
    client = _sync_client([])
    await async_sync_command(client, True)
    calls = client.http.upsert_guild_command.await_args_list
    assert [c.args[:2] for c in calls] == [(9, 1)] * 3
    assert [c.args[2]["name"] for c in calls] == ["ha", "link", "Send to Home Assistant"]
    assert calls[2].args[2]["type"] == 3  # message menu


async def test_sync_disable_only_deletes_ha():
    client = _sync_client([{"id": "50", "name": "ander"}, {"id": "51", "name": "ha"}, {"id": "52", "name": "link"}])
    await async_sync_command(client, False)
    assert [c.args for c in client.http.delete_guild_command.await_args_list] == [(9, 1, "51"), (9, 1, "52")]
    client.http.upsert_guild_command.assert_not_called()
