"""Control Home Assistant from Discord: control buttons and the control panel message.

- ``async_control``: fixed action on one entity (service call with a Context + logbook entry).
- Control panel: message with state lines and a button per entity, plus ``dp:refresh``.
  After a click the message is rebuilt from its own buttons (nothing stored).
- ``handle_control_click``: click on a ``dp:`` button, with per-role entity permissions.
- Texts come from the translation files (see ``i18n.py``): private replies in the
  Discord language of the user, public texts in the Home Assistant language.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

import nextcord

from homeassistant.core import Context, HomeAssistant, split_entity_id
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, EVENT_BUTTON, MAX_MESSAGE
from .confirm import Pending
from .entity_rights import (
    CANCEL,
    CONFIRM,
    PREFIX,
    REFRESH,
    STATUS,
    action_allowed,
    control_id,
    entity_facts,
    may_control,
    needs_confirm,
    panel_action,
    parse_control_id,
)
from .i18n import DEFAULT_LANGUAGE, I18n
from .people import async_link_block, async_phone_confirm, person_of, phone_of, who

if TYPE_CHECKING:
    from . import DiscordPlusClient

_LOGGER = logging.getLogger(__name__)

PANEL_MARK = "🎛️"
MAX_PANEL_ENTITIES = 24  # 25 buttons minus the refresh button
SERVICE_TIMEOUT = 15

EMOJI = {
    "light": "💡",
    "switch": "🔌",
    "input_boolean": "🔘",
    "fan": "🌀",
    "automation": "🤖",
    "scene": "🎬",
    "script": "📜",
    "button": "🔘",
    "input_button": "🔘",
    "media_player": "🎵",
    "cover": "🪟",
    "lock": "🔒",
}
STATE_STYLE = {
    "on": "success",
    "open": "success",
    "playing": "success",
    "unlocked": "danger",
    "jammed": "danger",
}
STATELESS = {"scene", "button", "input_button"}  # state is a timestamp


class ControlError(HomeAssistantError):
    """Error with a translatable text (key in ``bot_messages``)."""

    def __init__(self, key: str, **values: Any) -> None:
        super().__init__(key)
        self.key = key
        self.values = values


def error_text(i18n: I18n, lang: str, err: HomeAssistantError) -> str:
    if isinstance(err, ControlError):
        return i18n.text(lang, err.key, **err.values)
    return str(err)


def action_label(i18n: I18n, lang: str, action: str) -> str:
    return i18n.text(lang, f"actions.{action}")


def _name(state: Any, entity_id: str) -> str:
    return (getattr(state, "name", None) or entity_id) if state else entity_id


def state_line(hass: HomeAssistant, entity_id: str, i18n: I18n, lang: str) -> str:
    domain = split_entity_id(entity_id)[0]
    state = hass.states.get(entity_id)
    emoji = EMOJI.get(domain, "•")
    if state is None:
        return f"{emoji} {entity_id}: {i18n.text(lang, 'does_not_exist')}"
    name = _name(state, entity_id)
    if domain in STATELESS and state.state != "unavailable":
        return f"{emoji} {name}"
    text = i18n.text(lang, f"states.{state.state}")
    if text == f"states.{state.state}":  # no translation for this state: show it as is
        text = state.state
    return f"{emoji} {name}: {text}"


async def async_control(
    hass: HomeAssistant, i18n: I18n, entity_id: str, action: str, who: str, ha_user_id: str | None = None
) -> None:
    """Run an allowed action. Raises ``HomeAssistantError`` when it cannot.

    ``ha_user_id``: HA user of the linked person. The action then runs as that user, so the
    logbook and history show them, and HA's own permissions for that user apply.
    """
    domain = split_entity_id(entity_id)[0]
    if hass.states.get(entity_id) is None:
        raise ControlError("no_access_entity", entity_id=entity_id)
    if not action_allowed(domain, action):
        raise ControlError("action_not_possible", action=action, entity_id=entity_id)
    if action == STATUS:
        return
    context = Context(user_id=ha_user_id)
    try:
        async with asyncio.timeout(SERVICE_TIMEOUT):
            await hass.services.async_call(
                domain, action, {"entity_id": entity_id}, blocking=True, context=context
            )
    except TimeoutError as err:
        raise ControlError("timeout") from err
    lang = i18n.lang(hass.config.language)
    hass.bus.async_fire(
        "logbook_entry",
        {
            "name": i18n.text(lang, "logbook_name", user=who),
            "message": i18n.text(lang, "logbook_message", action=action_label(i18n, lang, action)),
            "domain": DOMAIN,
            "entity_id": entity_id,
        },
        context=context,
    )


def build_panel(
    hass: HomeAssistant, header: str, entity_ids: Iterable[str], i18n: I18n, lang: str
) -> tuple[str, list[dict[str, Any]]]:
    """Text and buttons of a control panel message."""
    lines = [header]
    buttons: list[dict[str, Any]] = []
    for entity_id in list(entity_ids)[:MAX_PANEL_ENTITIES]:
        lines.append(state_line(hass, entity_id, i18n, lang))
        state = hass.states.get(entity_id)
        value = state.state if state else None
        domain = split_entity_id(entity_id)[0]
        buttons.append(
            {
                "label": _name(state, entity_id)[:80],
                "custom_id": control_id(panel_action(entity_id, value), entity_id),
                "style": "primary" if domain in STATELESS else STATE_STYLE.get(value, "secondary"),
                "emoji": EMOJI.get(domain),
            }
        )
    buttons.append(
        {
            "label": i18n.text(lang, "refresh")[:80],
            "custom_id": f"dp:{REFRESH}",
            "style": "secondary",
            "emoji": "🔄",
        }
    )
    return "\n".join(lines)[:MAX_MESSAGE], buttons


def panel_entities(components: Iterable[Any]) -> list[str]:
    """Entities of a control panel, in order, from the buttons of the message."""
    out: list[str] = []
    for row in components:
        for child in getattr(row, "children", []):
            parsed = parse_control_id(str(getattr(child, "custom_id", None) or ""))
            if parsed and parsed[1] and parsed[1] not in out:
                out.append(parsed[1])
    return out


def _is_panel(components: Iterable[Any]) -> bool:
    return any(
        getattr(child, "custom_id", None) == f"dp:{REFRESH}"
        for row in components
        for child in getattr(row, "children", [])
    )


async def _rebuild_panel(client: DiscordPlusClient, message: Any) -> None:
    from .sender import build_view  # imported here: sender does not import control back

    header = (message.content or PANEL_MARK).split("\n", 1)[0]
    content, buttons = build_panel(
        client.hass, header, panel_entities(message.components), client.i18n, client.public_lang
    )
    await message.edit(content=content, view=build_view(buttons))


async def execute_control(client: DiscordPlusClient, pending: Pending, user: Any, roles: list[int], lang: str) -> str:
    """Run an allowed action, fire the event, update the panel. Returns the reply for the user."""
    hass = client.hass
    i18n = client.i18n
    # Checked here, where every click, "yes" and /ha ends up, so it cannot be skipped.
    if block := await async_link_block(hass, client.people, pending.user_id, pending.entity_id, pending.action):
        return i18n.text(lang, block[0], **block[1])
    actor = who(hass, client.people, pending.user_id, str(user))
    if (phone := needs_phone(client, pending)) is not None:
        public = client.public_lang
        state = hass.states.get(pending.entity_id)
        try:
            answer = await async_phone_confirm(
                hass,
                phone,
                "Discord Plus",
                i18n.text(
                    public, "phone_question", user=actor.name,
                    action=action_label(i18n, public, pending.action), name=_name(state, pending.entity_id),
                ),
                i18n.text(public, "phone_yes"),
                i18n.text(public, "phone_no"),
            )
        except HomeAssistantError as err:
            return i18n.text(lang, "failed", error=error_text(i18n, lang, err))
        if answer is not True:
            return i18n.text(lang, "phone_denied" if answer is False else "phone_timeout")
    try:
        await async_control(hass, i18n, pending.entity_id, pending.action, actor.name, actor.ha_user_id)
    except HomeAssistantError as err:
        return i18n.text(lang, "failed", error=error_text(i18n, lang, err))
    line = state_line(hass, pending.entity_id, i18n, lang)
    if pending.action == STATUS:  # only looking is not a click that changed something
        return line
    hass.bus.async_fire(
        EVENT_BUTTON,
        {
            "custom_id": pending.custom_id,
            "label": pending.label,
            "entity_id": pending.entity_id,
            "action": pending.action,
            "user_id": str(pending.user_id),
            "user_name": str(user),
            "person": actor.person,
            "roles": [str(r) for r in roles],
            "channel_id": pending.channel_id,
            "message_id": pending.message_id,
        },
    )
    if pending.panel is not None:
        try:
            await _rebuild_panel(client, pending.panel)
        except nextcord.HTTPException as err:
            _LOGGER.debug("Control panel not updated: %s", err)
    return f"✅ {line}"


def needs_phone(client: DiscordPlusClient, pending: Pending) -> str | None:
    """Notify service of the phone that must confirm this action, or None."""
    if not needs_confirm(split_entity_id(pending.entity_id)[0], pending.action):
        return None
    return phone_of(client.people, pending.user_id)


def confirm_question(client: DiscordPlusClient, pending: Pending, lang: str) -> tuple[str, nextcord.ui.View]:
    """Private "are you sure?" text and its two buttons."""
    from .sender import build_view  # imported here: sender does not import control back

    i18n = client.i18n
    token = client.confirmations.add(pending)
    action = action_label(i18n, lang, pending.action)
    state = client.hass.states.get(pending.entity_id)
    text = i18n.text(lang, "confirm_question", action=action, name=_name(state, pending.entity_id))
    view = build_view(
        [
            {"label": action[:80], "custom_id": f"{PREFIX}{CONFIRM}:{token}", "style": "danger", "emoji": "⚠️"},
            {"label": i18n.text(lang, "cancel")[:80], "custom_id": f"{PREFIX}{CANCEL}:{token}", "style": "secondary"},
        ]
    )
    return text, view


async def _answer_confirm(
    client: DiscordPlusClient, interaction: nextcord.Interaction, user_id: int, role_ids: list[int], custom_id: str
) -> None:
    """Click on "yes" or "cancel" under a confirmation question."""
    i18n = client.i18n
    lang = client.lang_for(interaction)
    choice, _, token = custom_id[len(PREFIX):].partition(":")
    pending = client.confirmations.pop(token, user_id)
    if choice == CANCEL or pending is None:
        key = "cancelled" if choice == CANCEL else "expired"
        await interaction.response.edit_message(content=i18n.text(lang, key), view=None)
        return
    # Rights are checked again: they may have changed while the question was open.
    if not may_control(
        user_id, role_ids, entity_facts(client.hass, pending.entity_id), client.allowed, client.entity_rules,
        person_of(client.people, user_id),
    ):
        await interaction.response.edit_message(
            content=i18n.text(lang, "no_access_control", user_id=user_id), view=None
        )
        return
    if needs_phone(client, pending):
        await interaction.response.edit_message(content=i18n.text(lang, "phone_waiting"), view=None)
    else:
        await interaction.response.defer()
    text = await execute_control(client, pending, interaction.user, role_ids, lang)
    await interaction.edit_original_message(content=text, view=None)


async def handle_control_click(
    client: DiscordPlusClient,
    interaction: nextcord.Interaction,
    user_id: int,
    role_ids: list[int],
    custom_id: str,
) -> None:
    """Click on a ``dp:`` button (control button, control panel or confirmation)."""
    hass = client.hass
    i18n = client.i18n
    lang = client.lang_for(interaction)
    message = interaction.message
    components = message.components if message else []

    if custom_id.startswith((f"{PREFIX}{CONFIRM}:", f"{PREFIX}{CANCEL}:")):
        await _answer_confirm(client, interaction, user_id, role_ids, custom_id)
        return

    action, entity_id = parse_control_id(custom_id) or (None, None)
    if action == REFRESH:
        await interaction.response.defer()
        if message and _is_panel(components):
            await _rebuild_panel(client, message)
        return

    if entity_id is None or not may_control(
        user_id, role_ids, entity_facts(hass, entity_id), client.allowed, client.entity_rules,
        person_of(client.people, user_id),
    ):
        _LOGGER.warning("Discord control '%s' denied for ID %s", custom_id, user_id)
        await interaction.response.send_message(
            i18n.text(lang, "no_access_control", user_id=user_id), ephemeral=True
        )
        return

    pending = Pending(
        user_id=user_id,
        entity_id=entity_id,
        action=action,
        custom_id=custom_id,
        label=action_label(i18n, DEFAULT_LANGUAGE, action),
        channel_id=str(interaction.channel_id),
        message_id=str(message.id) if message else None,
        panel=message if message and _is_panel(components) else None,
    )
    if block := await async_link_block(hass, client.people, user_id, entity_id, action):
        await interaction.response.send_message(i18n.text(lang, block[0], **block[1]), ephemeral=True)
        return
    if needs_confirm(split_entity_id(entity_id)[0], action):
        text, view = confirm_question(client, pending, lang)
        await interaction.response.send_message(text, view=view, ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True, with_message=True)
    await interaction.followup.send(
        await execute_control(client, pending, interaction.user, role_ids, lang), ephemeral=True
    )
