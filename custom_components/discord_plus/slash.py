"""Slash-commando ``/ha`` met autocomplete, per Discord-server geregistreerd.

- Registratie per server met een upsert van alleen dit commando (nooit een
  bulk-overschrijving: andere commando's van de bot blijven staan).
- Uitzetten verwijdert alleen ``/ha``.
- Autocomplete toont alleen entiteiten die de gebruiker mag bedienen.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import nextcord

from homeassistant.core import split_entity_id
from homeassistant.exceptions import HomeAssistantError

from .const import EVENT_BUTTON
from .control import ACTION_LABEL, async_control
from .entity_rights import (
    ACTIONS,
    STATUS,
    action_allowed,
    controllable_entities,
    entity_facts,
    may_control,
)

if TYPE_CHECKING:
    from . import DiscordPlusClient

_LOGGER = logging.getLogger(__name__)

COMMAND_NAME = "ha"
OPT_ENTITY = "entiteit"
OPT_ACTION = "actie"
MAX_CHOICES = 25

ALL_ACTIONS = [STATUS] + list(dict.fromkeys(a for acts in ACTIONS.values() for a in acts))


def command_payload() -> dict[str, Any]:
    return {
        "name": COMMAND_NAME,
        "type": 1,
        "description": "Bedien Home Assistant",
        "description_localizations": {"en-US": "Control Home Assistant", "en-GB": "Control Home Assistant"},
        "options": [
            {
                "type": 3,
                "name": OPT_ENTITY,
                "description": "Welke entiteit",
                "description_localizations": {"en-US": "Which entity", "en-GB": "Which entity"},
                "required": True,
                "autocomplete": True,
            },
            {
                "type": 3,
                "name": OPT_ACTION,
                "description": "Wat doen (standaard: status)",
                "description_localizations": {
                    "en-US": "What to do (default: status)",
                    "en-GB": "What to do (default: status)",
                },
                "required": False,
                "choices": [{"name": ACTION_LABEL[a], "value": a} for a in ALL_ACTIONS],
            },
        ],
    }


async def async_sync_command(client: DiscordPlusClient, enabled: bool) -> None:
    """Zet ``/ha`` aan of uit op alle servers waar de bot in zit."""
    app_id = client.application_id
    if app_id is None:
        return
    async for guild in client.fetch_guilds(limit=None):
        try:
            if enabled:
                await client.http.upsert_guild_command(app_id, guild.id, command_payload())
            else:
                for cmd in await client.http.get_guild_commands(app_id, guild.id):
                    if cmd.get("name") == COMMAND_NAME:
                        await client.http.delete_guild_command(app_id, guild.id, cmd["id"])
        except nextcord.Forbidden:
            _LOGGER.warning(
                "Kan /ha niet instellen op server '%s': nodig de bot opnieuw uit met de "
                "scope applications.commands",
                guild.name,
            )
        except nextcord.HTTPException as err:
            _LOGGER.warning("Kan /ha niet instellen op server '%s': %s", guild.name, err)


def _options(interaction: nextcord.Interaction) -> tuple[dict[str, Any], str | None]:
    """Optiewaarden en de naam van de optie waarop autocomplete draait."""
    values: dict[str, Any] = {}
    focused = None
    for opt in (interaction.data or {}).get("options", []) or []:
        values[opt.get("name")] = opt.get("value")
        if opt.get("focused"):
            focused = opt.get("name")
    return values, focused


def _user(interaction: nextcord.Interaction) -> tuple[int, list[int]]:
    user = interaction.user
    return (user.id if user else 0), [int(r) for r in getattr(user, "_roles", None) or []]


async def handle_autocomplete(client: DiscordPlusClient, interaction: nextcord.Interaction) -> None:
    values, focused = _options(interaction)
    choices: dict[str, str] = {}
    if client.slash_enabled and focused == OPT_ENTITY:
        query = str(values.get(OPT_ENTITY) or "").lower()
        user_id, role_ids = _user(interaction)
        hass = client.hass
        for entity_id in controllable_entities(
            hass, user_id, role_ids, client.allowed, client.entity_rules
        ):
            state = hass.states.get(entity_id)
            name = getattr(state, "name", None) or entity_id
            if query and query not in entity_id.lower() and query not in name.lower():
                continue
            choices[f"{name} ({entity_id})"[:100]] = entity_id
            if len(choices) >= MAX_CHOICES:
                break
    await interaction.response.send_autocomplete(choices)


async def handle_command(client: DiscordPlusClient, interaction: nextcord.Interaction) -> None:
    if (interaction.data or {}).get("name") != COMMAND_NAME:
        return
    values, _ = _options(interaction)
    entity_id = str(values.get(OPT_ENTITY) or "").strip()
    action = str(values.get(OPT_ACTION) or STATUS)
    user_id, role_ids = _user(interaction)
    hass = client.hass
    await interaction.response.defer(ephemeral=True)

    async def reply(text: str) -> None:
        await interaction.followup.send(text, ephemeral=True)

    if not client.slash_enabled:
        await reply("⛔ /ha staat uit in Home Assistant.")
        return
    if (
        "." not in entity_id
        or hass.states.get(entity_id) is None
        or not may_control(user_id, role_ids, entity_facts(hass, entity_id), client.allowed, client.entity_rules)
    ):
        _LOGGER.warning("/ha %s geweigerd voor ID %s", entity_id, user_id)
        await reply(f"⛔ Geen toegang tot `{entity_id}` (of het bestaat niet).")
        return
    if not action_allowed(split_entity_id(entity_id)[0], action):
        await reply(f"⚠️ '{ACTION_LABEL.get(action, action)}' kan niet op `{entity_id}`.")
        return
    try:
        line = await async_control(hass, entity_id, action, str(interaction.user))
    except HomeAssistantError as err:
        await reply(f"⚠️ Mislukt: {err}")
        return
    if action != STATUS:
        hass.bus.async_fire(
            EVENT_BUTTON,
            {
                "custom_id": f"dp:{action}:{entity_id}",
                "label": f"/ha {ACTION_LABEL.get(action, action)}",
                "entity_id": entity_id,
                "action": action,
                "user_id": str(user_id),
                "user_name": str(interaction.user),
                "roles": [str(r) for r in role_ids],
                "channel_id": str(interaction.channel_id),
                "message_id": None,
            },
        )
    await reply(line if action == STATUS else f"✅ {line}")
