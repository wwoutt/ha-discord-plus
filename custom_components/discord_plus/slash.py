"""Slash command ``/ha`` with autocomplete, registered per Discord server.

- Registered per server with an upsert of this command only (never a bulk overwrite:
  the bot's other commands stay). Disabling removes only ``/ha``.
- Autocomplete only shows entities the user may control.
- English names and descriptions; every other language with a translation file is
  added as a Discord localization, so people see /ha in their own Discord language.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import nextcord

from homeassistant.core import split_entity_id
from homeassistant.exceptions import HomeAssistantError

from .const import EVENT_BUTTON
from .control import action_label, async_control, error_text, state_line
from .entity_rights import (
    ACTIONS,
    STATUS,
    action_allowed,
    controllable_entities,
    entity_facts,
    may_control,
)
from .i18n import DEFAULT_LANGUAGE, I18n

if TYPE_CHECKING:
    from . import DiscordPlusClient

_LOGGER = logging.getLogger(__name__)

COMMAND_NAME = "ha"
OPT_ENTITY = "entity"
OPT_ACTION = "action"
MAX_CHOICES = 25

ALL_ACTIONS = [STATUS] + list(dict.fromkeys(a for acts in ACTIONS.values() for a in acts))


def command_payload(i18n: I18n) -> dict[str, Any]:
    def text(key: str) -> str:
        return i18n.text(DEFAULT_LANGUAGE, key)

    def localized(key: str) -> dict[str, str]:
        return i18n.localizations(key)

    return {
        "name": COMMAND_NAME,
        "type": 1,
        "description": text("slash.description"),
        "description_localizations": localized("slash.description"),
        "options": [
            {
                "type": 3,
                "name": OPT_ENTITY,
                "name_localizations": localized("slash.option_entity"),
                "description": text("slash.option_entity_description"),
                "description_localizations": localized("slash.option_entity_description"),
                "required": True,
                "autocomplete": True,
            },
            {
                "type": 3,
                "name": OPT_ACTION,
                "name_localizations": localized("slash.option_action"),
                "description": text("slash.option_action_description"),
                "description_localizations": localized("slash.option_action_description"),
                "required": False,
                "choices": [
                    {
                        "name": text(f"actions.{a}"),
                        "name_localizations": localized(f"actions.{a}"),
                        "value": a,
                    }
                    for a in ALL_ACTIONS
                ],
            },
        ],
    }


async def async_sync_command(client: DiscordPlusClient, enabled: bool) -> None:
    """Turn ``/ha`` on or off on every server the bot is in."""
    app_id = client.application_id
    if app_id is None:
        return
    async for guild in client.fetch_guilds(limit=None):
        try:
            if enabled:
                await client.http.upsert_guild_command(app_id, guild.id, command_payload(client.i18n))
            else:
                for cmd in await client.http.get_guild_commands(app_id, guild.id):
                    if cmd.get("name") == COMMAND_NAME:
                        await client.http.delete_guild_command(app_id, guild.id, cmd["id"])
        except nextcord.Forbidden:
            _LOGGER.warning(
                "Cannot set up /ha on server '%s': invite the bot again with the "
                "applications.commands scope",
                guild.name,
            )
        except nextcord.HTTPException as err:
            _LOGGER.warning("Cannot set up /ha on server '%s': %s", guild.name, err)


def _options(interaction: nextcord.Interaction) -> tuple[dict[str, Any], str | None]:
    """Option values and the name of the option autocomplete runs for."""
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
    i18n = client.i18n
    lang = client.lang_for(interaction)
    await interaction.response.defer(ephemeral=True)

    async def reply(text: str) -> None:
        await interaction.followup.send(text, ephemeral=True)

    if not client.slash_enabled:
        await reply(i18n.text(lang, "slash_disabled"))
        return
    if (
        "." not in entity_id
        or hass.states.get(entity_id) is None
        or not may_control(user_id, role_ids, entity_facts(hass, entity_id), client.allowed, client.entity_rules)
    ):
        _LOGGER.warning("/ha %s denied for ID %s", entity_id, user_id)
        await reply(i18n.text(lang, "no_access_entity", entity_id=entity_id))
        return
    if not action_allowed(split_entity_id(entity_id)[0], action):
        await reply(
            i18n.text(lang, "action_not_possible", action=action_label(i18n, lang, action), entity_id=entity_id)
        )
        return
    try:
        await async_control(hass, i18n, entity_id, action, str(interaction.user))
    except HomeAssistantError as err:
        await reply(i18n.text(lang, "failed", error=error_text(i18n, lang, err)))
        return
    if action != STATUS:
        hass.bus.async_fire(
            EVENT_BUTTON,
            {
                "custom_id": f"dp:{action}:{entity_id}",
                "label": f"/ha {action_label(i18n, DEFAULT_LANGUAGE, action)}",
                "entity_id": entity_id,
                "action": action,
                "user_id": str(user_id),
                "user_name": str(interaction.user),
                "roles": [str(r) for r in role_ids],
                "channel_id": str(interaction.channel_id),
                "message_id": None,
            },
        )
    line = state_line(hass, entity_id, i18n, lang)
    await reply(line if action == STATUS else f"✅ {line}")
