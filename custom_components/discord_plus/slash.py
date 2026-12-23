"""Slash commands ``/ha`` (control, with autocomplete) and ``/link``, registered per server.

- ``/link``: a Discord user asks to be linked to their Home Assistant person. An admin
  approves it in the panel (Home Assistant shows a notification). Nothing else happens.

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

from homeassistant.components import persistent_notification
from homeassistant.core import split_entity_id
from homeassistant.helpers import area_registry as ar

from .activity import fire_denied
from .confirm import Pending
from .control import (
    PANEL_MARK,
    MAX_PANEL_ENTITIES,
    action_label,
    build_panel,
    code_form,
    confirm_question,
    execute_control,
    favorite_view,
    needs_code,
    reply_files,
)
from .entity_rights import (
    ACTIONS,
    PARAM_ACTIONS,
    STATUS,
    action_allowed,
    controllable_entities,
    entity_facts,
    may_control,
    needs_confirm,
)
from .i18n import DEFAULT_LANGUAGE, I18n
from .people import async_link_block, person_of

if TYPE_CHECKING:
    from . import DiscordPlusClient

_LOGGER = logging.getLogger(__name__)

COMMAND_NAME = "ha"
LINK_COMMAND = "link"
MAX_LINK_REQUESTS = 20
OPT_ENTITY = "entity"
OPT_ACTION = "action"
OPT_AREA = "area"
MAX_CHOICES = 25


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
                "required": False,
                "autocomplete": True,
            },
            {
                "type": 3,
                "name": OPT_ACTION,
                "name_localizations": localized("slash.option_action"),
                "description": text("slash.option_action_description"),
                "description_localizations": localized("slash.option_action_description"),
                "required": False,
                # Autocomplete, not fixed choices: only the actions of the chosen entity, and
                # Discord allows at most 25 fixed choices.
                "autocomplete": True,
            },
            {
                "type": 3,
                "name": OPT_AREA,
                "name_localizations": localized("slash.option_area"),
                "description": text("slash.option_area_description"),
                "description_localizations": localized("slash.option_area_description"),
                "required": False,
                "autocomplete": True,
            },
        ],
    }


def link_payload(i18n: I18n) -> dict[str, Any]:
    return {
        "name": LINK_COMMAND,
        "type": 1,
        "description": i18n.text(DEFAULT_LANGUAGE, "slash.link_description"),
        "description_localizations": i18n.localizations("slash.link_description"),
    }


def link_notification_id(user_id: str) -> str:
    return f"discord_plus_link_{user_id}"


async def async_sync_command(client: DiscordPlusClient, enabled: bool) -> None:
    """Register ``/ha``, ``/link`` and the message menu (when on) and the own commands on every
    server the bot is in; remove only commands Discord Plus made that are no longer wanted."""
    from .commands import context_payload, wanted_commands  # noqa: PLC0415 - commands imports slash

    app_id = client.application_id
    if app_id is None:
        return
    ha = [command_payload(client.i18n), link_payload(client.i18n)] if enabled else []
    wanted = wanted_commands(client, ha, enabled)
    own = getattr(client, "commands", None)
    owned = list(own.owned) if own is not None else []
    managed = {(COMMAND_NAME, 1), (LINK_COMMAND, 1), (context_payload(client)["name"], 3)}
    managed |= {(name, 1) for name in owned}
    keep = {(c["name"], c.get("type", 1)) for c in wanted}
    async for guild in client.fetch_guilds(limit=None):
        try:
            for payload in wanted:
                await client.http.upsert_guild_command(app_id, guild.id, payload)
            for cmd in await client.http.get_guild_commands(app_id, guild.id):
                key = (cmd.get("name"), cmd.get("type", 1))
                if key in managed and key not in keep:
                    await client.http.delete_guild_command(app_id, guild.id, cmd["id"])
        except nextcord.Forbidden:
            _LOGGER.warning(
                "Cannot set up /ha on server '%s': invite the bot again with the "
                "applications.commands scope",
                guild.name,
            )
        except nextcord.HTTPException as err:
            _LOGGER.warning("Cannot set up /ha on server '%s': %s", guild.name, err)
    if own is not None:
        own.owned = [c["name"] for c in own.commands]
        await own.async_save()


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


def entity_actions(hass: Any, entity_id: str) -> list[str]:
    """Actions for one entity; a value action once per value the entity offers."""
    domain = split_entity_id(entity_id)[0]
    state = hass.states.get(entity_id)
    attrs = (getattr(state, "attributes", None) or {}) if state else {}
    out = [STATUS]
    for action in ACTIONS.get(domain, []):
        if action in PARAM_ACTIONS:
            out += [
                f"{action}={v}" for v in attrs.get(PARAM_ACTIONS[action]) or []
                if action_allowed(domain, f"{action}={v}")
            ]
        else:
            out.append(action)
    return out


def area_entities(client: DiscordPlusClient, user_id: int, role_ids: list[int], area_id: str | None) -> list[str]:
    """Entities this user may control, in one area (or all)."""
    entities = controllable_entities(
        client.hass, user_id, role_ids, client.allowed, client.entity_rules, person_of(client.people, user_id)
    )
    if area_id is None:
        return entities
    return [e for e in entities if entity_facts(client.hass, e).area_id == area_id]


async def handle_autocomplete(client: DiscordPlusClient, interaction: nextcord.Interaction) -> None:
    values, focused = _options(interaction)
    choices: dict[str, str] = {}
    hass = client.hass
    user_id, role_ids = _user(interaction)
    query = str(values.get(focused) or "").lower()
    if not client.slash_enabled:
        pass
    elif focused == OPT_ENTITY:
        area = str(values.get(OPT_AREA) or "") or None
        for entity_id in area_entities(client, user_id, role_ids, area):
            state = hass.states.get(entity_id)
            name = getattr(state, "name", None) or entity_id
            if query and query not in entity_id.lower() and query not in name.lower():
                continue
            choices[f"{name} ({entity_id})"[:100]] = entity_id
            if len(choices) >= MAX_CHOICES:
                break
    elif focused == OPT_ACTION:
        entity_id = str(values.get(OPT_ENTITY) or "")
        if "." in entity_id and hass.states.get(entity_id) is not None and may_control(
            user_id, role_ids, entity_facts(hass, entity_id), client.allowed, client.entity_rules,
            person_of(client.people, user_id),
        ):
            lang = client.lang_for(interaction)
            for action in entity_actions(hass, entity_id):
                label = action_label(client.i18n, lang, action)
                if query and query not in label.lower() and query not in action.lower():
                    continue
                choices[label[:100]] = action
                if len(choices) >= MAX_CHOICES:
                    break
    elif focused == OPT_AREA:
        used = {entity_facts(hass, e).area_id for e in area_entities(client, user_id, role_ids, None)}
        for area in sorted(ar.async_get(hass).async_list_areas(), key=lambda a: a.name.lower()):
            if area.id in used and (not query or query in area.name.lower()):
                choices[area.name[:100]] = area.id
                if len(choices) >= MAX_CHOICES:
                    break
    await interaction.response.send_autocomplete(choices)


async def handle_link(client: DiscordPlusClient, interaction: nextcord.Interaction) -> None:
    """``/link``: ask an admin to link this Discord user to their HA person."""
    i18n = client.i18n
    lang = client.lang_for(interaction)
    user = interaction.user
    user_id = str(user.id) if user else ""
    if not client.slash_enabled or not user_id:
        await interaction.response.send_message(i18n.text(lang, "slash_disabled"), ephemeral=True)
        return
    if user_id in client.people:
        state = client.hass.states.get(client.people[user_id]["person"])
        name = state.name if state else client.people[user_id]["person"]
        await interaction.response.send_message(i18n.text(lang, "link_already", person=name), ephemeral=True)
        return
    if user_id not in client.link_requests and len(client.link_requests) >= MAX_LINK_REQUESTS:
        await interaction.response.send_message(i18n.text(lang, "link_full"), ephemeral=True)
        return
    discord_name = str(getattr(user, "global_name", None) or user.name)[:100]
    client.link_requests[user_id] = discord_name
    public = client.public_lang
    persistent_notification.async_create(
        client.hass,
        i18n.text(public, "link_request_message", user=discord_name, id=user_id),
        title=i18n.text(public, "link_request_title"),
        notification_id=link_notification_id(user_id),
    )
    _LOGGER.info("Discord user %s (ID %s) asks to be linked to an HA person", discord_name, user_id)
    await interaction.response.send_message(i18n.text(lang, "link_requested"), ephemeral=True)


async def handle_command(client: DiscordPlusClient, interaction: nextcord.Interaction) -> None:
    name = (interaction.data or {}).get("name")
    if name == LINK_COMMAND:
        await handle_link(client, interaction)
        return
    if name != COMMAND_NAME:
        from .commands import handle_custom_command  # noqa: PLC0415 - own commands, context menu

        await handle_custom_command(client, interaction)
        return
    values, _ = _options(interaction)
    entity_id = str(values.get(OPT_ENTITY) or "").strip()
    action = str(values.get(OPT_ACTION) or STATUS)
    area = str(values.get(OPT_AREA) or "").strip() or None
    user_id, role_ids = _user(interaction)
    hass = client.hass
    i18n = client.i18n
    lang = client.lang_for(interaction)
    # An alarm that wants a code answers with a pop-up, which is only possible before deferring.
    modal_first = bool(
        entity_id and "." in entity_id and needs_code(hass, entity_id, action)
        and not needs_confirm(split_entity_id(entity_id)[0], action)
    )
    if not modal_first:
        await interaction.response.defer(ephemeral=True)

    async def reply(text: str, **kwargs: Any) -> None:
        if modal_first:
            await interaction.response.send_message(text, ephemeral=True, **kwargs)
        else:
            await interaction.followup.send(text, ephemeral=True, **kwargs)

    if not client.slash_enabled:
        await reply(i18n.text(lang, "slash_disabled"))
        return
    if not entity_id:
        await _send_panel(client, interaction, user_id, role_ids, area, lang, reply)
        return
    if (
        "." not in entity_id
        or hass.states.get(entity_id) is None
        or not may_control(
            user_id, role_ids, entity_facts(hass, entity_id), client.allowed, client.entity_rules,
            person_of(client.people, user_id),
        )
    ):
        _LOGGER.warning("/ha %s denied for ID %s", entity_id, user_id)
        fire_denied(hass, "no_access", user_id, str(interaction.user), f"/ha {entity_id}", interaction.channel_id)
        await reply(i18n.text(lang, "no_access_entity", entity_id=entity_id))
        return
    if not action_allowed(split_entity_id(entity_id)[0], action):
        await reply(
            i18n.text(lang, "action_not_possible", action=action_label(i18n, lang, action), entity_id=entity_id)
        )
        return
    pending = Pending(
        user_id=user_id,
        entity_id=entity_id,
        action=action,
        custom_id=f"dp:{action}:{entity_id}",
        label=f"/ha {action_label(i18n, DEFAULT_LANGUAGE, action)}",
        channel_id=str(interaction.channel_id),
        message_id=None,
    )
    if block := await async_link_block(hass, client.people, user_id, entity_id, action):
        await reply(i18n.text(lang, block[0], **block[1]))
        return
    if needs_confirm(split_entity_id(entity_id)[0], action):
        text, view = confirm_question(client, pending, lang)
        await reply(text, view=view)
        return
    if modal_first:
        await interaction.response.send_modal(code_form(client, pending, lang, pin=False, code=True))
        return
    text = await execute_control(client, pending, interaction.user, role_ids, lang)
    kwargs: dict[str, Any] = {}
    if pending.file:
        kwargs["files"] = reply_files(pending)
    if action == STATUS and client.favorites is not None:
        kwargs["view"] = favorite_view(client, user_id, entity_id, lang)
    await reply(text, **kwargs)


async def _send_panel(
    client: DiscordPlusClient, interaction: Any, user_id: int, role_ids: list[int], area: str | None, lang: str, reply: Any
) -> None:
    """``/ha`` without an entity: a private control panel of an area, the favourites, or all."""
    i18n = client.i18n
    allowed = area_entities(client, user_id, role_ids, area)
    title_key, hint = "panel_title", ""
    if area is None:
        favorites = client.favorites.get(user_id) if client.favorites else []
        if mine := [e for e in favorites if e in allowed]:
            allowed, title_key = mine, "favorites_title"
        else:
            hint = "\n" + i18n.text(lang, "favorites_hint")
    if not allowed:
        await reply(i18n.text(lang, "nothing_to_control"))
        return
    title = i18n.text(lang, title_key)
    if area is not None and (entry := ar.async_get(client.hass).async_get_area(area)):
        title = entry.name
    content, buttons = build_panel(client.hass, f"{PANEL_MARK} **{title}**", allowed[:MAX_PANEL_ENTITIES], i18n, lang)
    from .sender import build_view  # noqa: PLC0415 - sender does not import slash

    await reply((content + hint)[:2000], view=build_view(buttons))
