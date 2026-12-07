"""Home Assistant bedienen vanuit Discord: knoppen, bedieningspaneel-bericht.

- ``async_control``: vaste actie op één entiteit (service-call met Context + logboekregel).
- Bedieningspaneel: bericht met toestandsregels en per entiteit een knop, plus
  ``dp:refresh``. Na een klik wordt het bericht opnieuw opgebouwd uit zijn eigen
  knoppen (geen opslag nodig).
- ``handle_control_click``: klik op een ``dp:``-knop, met rechten per rol op entiteiten.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

import nextcord

from homeassistant.core import Context, HomeAssistant, split_entity_id
from homeassistant.exceptions import HomeAssistantError, ServiceNotFound

from .const import DOMAIN, EVENT_BUTTON, MAX_MESSAGE
from .entity_rights import (
    REFRESH,
    STATUS,
    action_allowed,
    control_id,
    entity_facts,
    may_control,
    panel_action,
    parse_control_id,
)

if TYPE_CHECKING:
    from . import DiscordPlusClient

_LOGGER = logging.getLogger(__name__)

PANEL_MARK = "🎛️"
MAX_PANEL_ENTITIES = 24  # 25 knoppen min de vernieuwknop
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
ACTION_LABEL = {
    STATUS: "Status",
    "toggle": "Schakel",
    "turn_on": "Aan",
    "turn_off": "Uit",
    "press": "Druk",
    "media_play_pause": "Afspelen/pauze",
    "open_cover": "Open",
    "close_cover": "Sluit",
    "stop_cover": "Stop",
    "lock": "Vergrendel",
    "unlock": "Ontgrendel",
}
STATE_TEXT = {
    "on": "aan",
    "off": "uit",
    "open": "open",
    "closed": "dicht",
    "opening": "gaat open",
    "closing": "gaat dicht",
    "locked": "op slot",
    "unlocked": "niet op slot",
    "locking": "gaat op slot",
    "unlocking": "gaat van slot",
    "jammed": "klemt",
    "playing": "speelt",
    "paused": "gepauzeerd",
    "idle": "inactief",
    "standby": "stand-by",
    "unavailable": "niet beschikbaar",
    "unknown": "onbekend",
}
STATE_STYLE = {
    "on": "success",
    "open": "success",
    "playing": "success",
    "unlocked": "danger",
    "jammed": "danger",
}
STATELESS = {"scene", "button", "input_button"}  # toestand is een tijdstempel


def _name(state: Any, entity_id: str) -> str:
    return (getattr(state, "name", None) or entity_id) if state else entity_id


def state_line(hass: HomeAssistant, entity_id: str) -> str:
    domain = split_entity_id(entity_id)[0]
    state = hass.states.get(entity_id)
    emoji = EMOJI.get(domain, "•")
    if state is None:
        return f"{emoji} {entity_id}: bestaat niet"
    name = _name(state, entity_id)
    if domain in STATELESS and state.state not in ("unavailable",):
        return f"{emoji} {name}"
    return f"{emoji} {name}: {STATE_TEXT.get(state.state, state.state)}"


async def async_control(hass: HomeAssistant, entity_id: str, action: str, who: str) -> str:
    """Voer een toegestane actie uit en geef de nieuwe toestandsregel terug."""
    domain = split_entity_id(entity_id)[0]
    if not action_allowed(domain, action):
        raise HomeAssistantError(f"Actie '{action}' kan niet op {entity_id}")
    if hass.states.get(entity_id) is None:
        raise HomeAssistantError(f"{entity_id} bestaat niet")
    if action != STATUS:
        context = Context()
        try:
            async with asyncio.timeout(SERVICE_TIMEOUT):
                await hass.services.async_call(
                    domain, action, {"entity_id": entity_id}, blocking=True, context=context
                )
        except TimeoutError as err:
            raise HomeAssistantError("Home Assistant reageerde niet op tijd") from err
        except ServiceNotFound as err:
            raise HomeAssistantError(str(err)) from err
        hass.bus.async_fire(
            "logbook_entry",
            {
                "name": f"{who} (Discord)",
                "message": f"koos '{ACTION_LABEL[action]}'",
                "domain": DOMAIN,
                "entity_id": entity_id,
            },
            context=context,
        )
    return state_line(hass, entity_id)


def build_panel(
    hass: HomeAssistant, header: str, entity_ids: Iterable[str]
) -> tuple[str, list[dict[str, Any]]]:
    """Tekst en knoppen van een bedieningspaneel-bericht."""
    lines = [header]
    buttons: list[dict[str, Any]] = []
    for entity_id in list(entity_ids)[:MAX_PANEL_ENTITIES]:
        lines.append(state_line(hass, entity_id))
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
        {"label": "Vernieuw", "custom_id": f"dp:{REFRESH}", "style": "secondary", "emoji": "🔄"}
    )
    return "\n".join(lines)[:MAX_MESSAGE], buttons


def panel_entities(components: Iterable[Any]) -> list[str]:
    """Entiteiten van een bedieningspaneel, in volgorde, uit de knoppen van het bericht."""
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


async def _rebuild_panel(hass: HomeAssistant, message: Any) -> None:
    from .sender import build_view  # import hier: sender importeert control niet terug

    header = (message.content or PANEL_MARK).split("\n", 1)[0]
    content, buttons = build_panel(hass, header, panel_entities(message.components))
    await message.edit(content=content, view=build_view(buttons))


async def handle_control_click(
    client: DiscordPlusClient,
    interaction: nextcord.Interaction,
    user_id: int,
    role_ids: list[int],
    custom_id: str,
) -> None:
    """Klik op een ``dp:``-knop (bedieningsknop of bedieningspaneel)."""
    hass = client.hass
    message = interaction.message
    components = message.components if message else []
    action, entity_id = parse_control_id(custom_id) or (None, None)

    if action == REFRESH:
        await interaction.response.defer()
        if message and _is_panel(components):
            await _rebuild_panel(hass, message)
        return

    if entity_id is None or not may_control(
        user_id, role_ids, entity_facts(hass, entity_id), client.allowed, client.entity_rules
    ):
        _LOGGER.warning("Discord-bediening '%s' geweigerd voor ID %s", custom_id, user_id)
        await interaction.response.send_message(
            f"⛔ Geen toegang tot deze bediening. Jouw Discord-ID is `{user_id}`.",
            ephemeral=True,
        )
        return

    await interaction.response.defer(ephemeral=True, with_message=True)
    user = interaction.user
    try:
        line = await async_control(hass, entity_id, action, str(user))
    except HomeAssistantError as err:
        await interaction.followup.send(f"⚠️ Mislukt: {err}", ephemeral=True)
        return
    hass.bus.async_fire(
        EVENT_BUTTON,
        {
            "custom_id": custom_id,
            "label": ACTION_LABEL.get(action, action),
            "entity_id": entity_id,
            "action": action,
            "user_id": str(user_id),
            "user_name": str(user),
            "roles": [str(r) for r in role_ids],
            "channel_id": str(interaction.channel_id),
            "message_id": str(message.id) if message else None,
        },
    )
    if message and _is_panel(components):
        try:
            await _rebuild_panel(hass, message)
        except nextcord.HTTPException as err:
            _LOGGER.debug("Paneel niet bijgewerkt: %s", err)
    await interaction.followup.send(f"✅ {line}", ephemeral=True)
