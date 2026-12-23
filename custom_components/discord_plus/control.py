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
import io
import logging
from collections.abc import Iterable
import secrets
import time
from typing import TYPE_CHECKING, Any

import nextcord

from homeassistant.core import Context, HomeAssistant, split_entity_id
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .activity import fire_denied
from .const import DOMAIN, EVENT_BUTTON, MAX_MESSAGE
from .confirm import Pending
from .entity_rights import (
    CANCEL,
    CONFIRM,
    PARAM_ACTIONS,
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
    split_action,
)
from .i18n import DEFAULT_LANGUAGE, I18n
from .people import async_link_block, async_phone_confirm, check_pin, person_of, phone_of, who

if TYPE_CHECKING:
    from . import DiscordPlusClient

_LOGGER = logging.getLogger(__name__)

PANEL_MARK = "🎛️"
MAX_PANEL_ENTITIES = 24  # 25 buttons minus the refresh button
SERVICE_TIMEOUT = 15
SNAPSHOT = "snapshot"
FAVORITE = "fav"  # dp:fav:<entity_id>: add or remove a favourite for /ha
CODE = "code"  # dp:code:<token>: pop-up with a PIN and/or alarm code
APPROVE, DENY = "approve", "deny"  # dp:approve:<token>: an admin approves an action
APPROVAL_SECONDS = 300
MAX_APPROVERS = 10
PIN_TRIES = 3
PIN_LOCK_SECONDS = 300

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
    "climate": "🌡️",
    "water_heater": "♨️",
    "vacuum": "🧹",
    "lawn_mower": "🌱",
    "alarm_control_panel": "🚨",
    "input_select": "📋",
    "select": "📋",
    "input_number": "🔢",
    "number": "🔢",
    "valve": "🚰",
    "humidifier": "💧",
    "siren": "📢",
    "timer": "⏲️",
    "counter": "🔢",
    "camera": "📷",
}
STATE_STYLE = {
    "on": "success",
    "open": "success",
    "playing": "success",
    "unlocked": "danger",
    "jammed": "danger",
    "heat": "success",
    "cool": "success",
    "heat_cool": "success",
    "auto": "success",
    "dry": "success",
    "fan_only": "success",
    "cleaning": "success",
    "mowing": "success",
    "active": "success",
    "armed_home": "success",
    "armed_away": "success",
    "armed_night": "success",
    "triggered": "danger",
    "error": "danger",
}
STATELESS = {"scene", "button", "input_button"}  # state is a timestamp
VALUE_STATES = {"input_select", "select", "input_number", "number", "counter"}  # state is the value
BRIGHTNESS_STEP = 20  # percent
POSITION_STEP = 25  # percent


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
    """``Toggle``; a value action shows its value: ``HVAC mode: heat``."""
    base, value = split_action(action)
    text = i18n.text(lang, f"actions.{base}")
    return f"{text}: {value}" if value is not None else text


def _name(state: Any, entity_id: str) -> str:
    return (getattr(state, "name", None) or entity_id) if state else entity_id


def _number(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{number:g}"


def _details(hass: HomeAssistant, domain: str, state: Any) -> list[str]:
    """Extra facts after the state: temperatures, position, brightness, title, battery."""
    attrs = getattr(state, "attributes", None) or {}
    out: list[str] = []
    unit = hass.config.units.temperature_unit
    if domain in ("climate", "water_heater"):
        current, target = attrs.get("current_temperature"), attrs.get("temperature")
        if current is not None and target is not None:
            out.append(f"{_number(current)} {unit} → {_number(target)} {unit}")
        elif target is not None:
            out.append(f"→ {_number(target)} {unit}")
        elif current is not None:
            out.append(f"{_number(current)} {unit}")
    elif domain in ("cover", "valve") and attrs.get("current_position") is not None:
        out.append(f"{attrs['current_position']}%")
    elif domain == "light" and state.state == "on" and attrs.get("brightness") is not None:
        out.append(f"{round(attrs['brightness'] / 255 * 100)}%")
    elif domain == "media_player" and attrs.get("media_title"):
        out.append(str(attrs["media_title"])[:60])
    elif domain == "timer" and state.state == "active" and (end := attrs.get("finishes_at")):
        if (when := dt_util.parse_datetime(str(end))) is not None:
            out.append(f"<t:{int(when.timestamp())}:R>")
    if attrs.get("battery_level") is not None:
        out.append(f"🔋 {attrs['battery_level']}%")
    return out


def state_line(hass: HomeAssistant, entity_id: str, i18n: I18n, lang: str, detail: bool = False) -> str:
    """``💡 Hall: on · 80%``. With ``detail``, also when it last changed (Discord shows "5 minutes ago")."""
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
    if domain in VALUE_STATES and (unit := (getattr(state, "attributes", None) or {}).get("unit_of_measurement")):
        text = f"{text} {unit}"
    parts = [f"{emoji} {name}: {text}", *_details(hass, domain, state)]
    if detail and getattr(state, "last_changed", None) is not None:
        parts.append(f"<t:{int(state.last_changed.timestamp())}:R>")
    return " · ".join(parts)


def _clamp(value: float, attrs: Any, low_key: str, high_key: str) -> float:
    low, high = attrs.get(low_key), attrs.get(high_key)
    if low is not None:
        value = max(value, float(low))
    if high is not None:
        value = min(value, float(high))
    return value


def service_call(hass: HomeAssistant, entity_id: str, action: str, code: str | None = None) -> tuple[str, str, dict[str, Any]]:
    """The service call behind an action: (domain, service, data). Raises ``ControlError``."""
    domain = split_entity_id(entity_id)[0]
    base, value = split_action(action)
    state = hass.states.get(entity_id)
    attrs = (getattr(state, "attributes", None) or {}) if state else {}
    data: dict[str, Any] = {"entity_id": entity_id}

    def impossible() -> ControlError:
        return ControlError("action_not_possible", action=action, entity_id=entity_id)

    if base in PARAM_ACTIONS:
        if value not in (attrs.get(PARAM_ACTIONS[base]) or []):
            raise impossible()
        service = {"hvac_mode": "set_hvac_mode", "preset_mode": "set_preset_mode",
                   "source": "select_source", "option": "select_option"}[base]
        return domain, service, {**data, base: value}
    if base in ("brightness_up", "brightness_down"):
        step = BRIGHTNESS_STEP if base == "brightness_up" else -BRIGHTNESS_STEP
        return "light", "turn_on", {**data, "brightness_step_pct": step}
    if base in ("color_warm", "color_cold"):
        if "color_temp" not in (attrs.get("supported_color_modes") or []):
            raise impossible()
        kelvin = attrs.get("min_color_temp_kelvin", 2700) if base == "color_warm" else attrs.get("max_color_temp_kelvin", 6500)
        return "light", "turn_on", {**data, "color_temp_kelvin": kelvin}
    if base == "volume_mute":
        return domain, "volume_mute", {**data, "is_volume_muted": not attrs.get("is_volume_muted", False)}
    if base in ("position_up", "position_down"):
        if attrs.get("current_position") is None:
            raise impossible()
        step = POSITION_STEP if base == "position_up" else -POSITION_STEP
        return domain, "set_cover_position", {**data, "position": max(0, min(100, int(attrs["current_position"]) + step))}
    if base in ("temperature_up", "temperature_down"):
        if attrs.get("temperature") is None:
            raise impossible()
        step = float(attrs.get("target_temp_step") or (0.5 if domain == "climate" else 1))
        target = float(attrs["temperature"]) + (step if base == "temperature_up" else -step)
        return domain, "set_temperature", {**data, "temperature": _clamp(target, attrs, "min_temp", "max_temp")}
    if domain == "number" and base in ("increment", "decrement"):
        try:
            current = float(state.state)
        except (AttributeError, TypeError, ValueError) as err:
            raise impossible() from err
        step = float(attrs.get("step") or 1)
        target = current + (step if base == "increment" else -step)
        return "number", "set_value", {**data, "value": _clamp(target, attrs, "min", "max")}
    if domain == "alarm_control_panel" and code:
        data["code"] = code
    return domain, base, data


def needs_code(hass: HomeAssistant, entity_id: str, action: str) -> bool:
    """An alarm that wants a code for this action (asked in a pop-up, never stored)."""
    if split_entity_id(entity_id)[0] != "alarm_control_panel":
        return False
    state = hass.states.get(entity_id)
    attrs = (getattr(state, "attributes", None) or {}) if state else {}
    if state is None or attrs.get("code_format") is None:
        return False
    return action == "alarm_disarm" or bool(attrs.get("code_arm_required", True))


async def async_control(
    hass: HomeAssistant,
    i18n: I18n,
    entity_id: str,
    action: str,
    who: str,
    ha_user_id: str | None = None,
    code: str | None = None,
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
    if action != SNAPSHOT:  # a snapshot only looks; it is logged below
        service_domain, service, data = service_call(hass, entity_id, action, code)
        try:
            async with asyncio.timeout(SERVICE_TIMEOUT):
                await hass.services.async_call(service_domain, service, data, blocking=True, context=context)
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


def _panel_update(client: DiscordPlusClient, message: Any) -> tuple[str, Any]:
    from .sender import build_view  # imported here: sender does not import control back

    header = (message.content or PANEL_MARK).split("\n", 1)[0]
    content, buttons = build_panel(
        client.hass, header, panel_entities(message.components), client.i18n, client.public_lang
    )
    return content, build_view(buttons)


async def _rebuild_panel(client: DiscordPlusClient, message: Any) -> None:
    content, view = _panel_update(client, message)
    await message.edit(content=content, view=view)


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
    if needs_approval(client, pending):
        approved = await async_admin_approval(client, pending, actor.name)
        if approved is None:
            return i18n.text(lang, "approval_none")
        if approved[0] is not True:
            return i18n.text(lang, "approval_denied" if approved[0] is False else "approval_timeout", admin=approved[1])
    try:
        await async_control(
            hass, i18n, pending.entity_id, pending.action, actor.name, actor.ha_user_id, pending.code
        )
    except HomeAssistantError as err:
        return i18n.text(lang, "failed", error=error_text(i18n, lang, err))
    line = state_line(hass, pending.entity_id, i18n, lang, detail=True)
    if pending.action == STATUS:  # only looking is not a click that changed something
        return line
    if pending.action == SNAPSHOT:
        from .media import camera_images  # noqa: PLC0415

        images = await camera_images(hass, [pending.entity_id])
        if not images:
            return i18n.text(lang, "failed", error=i18n.text(lang, "no_snapshot"))
        pending.file = images[0]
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


def _link(client: DiscordPlusClient, pending: Pending) -> dict[str, Any]:
    if not needs_confirm(split_entity_id(pending.entity_id)[0], pending.action):
        return {}
    return client.people.get(str(pending.user_id)) or {}


def needs_pin(client: DiscordPlusClient, pending: Pending) -> bool:
    return bool(_link(client, pending).get("pin_hash"))


def needs_approval(client: DiscordPlusClient, pending: Pending) -> bool:
    return bool(_link(client, pending).get("approval"))


def reply_files(pending: Pending) -> list[nextcord.File]:
    if not pending.file:
        return []
    data, name = pending.file
    return [nextcord.File(io.BytesIO(data), filename=name)]


def favorite_view(client: DiscordPlusClient, user_id: int, entity_id: str, lang: str) -> nextcord.ui.View | None:
    """⭐ button under a /ha status answer: add it to (or remove it from) the favourites."""
    from .sender import build_view  # noqa: PLC0415 - sender does not import control back

    cid = f"{PREFIX}{FAVORITE}:{entity_id}"
    if len(cid) > 100:
        return None
    key = "favorite_remove" if entity_id in client.favorites.get(user_id) else "favorite_add"
    return build_view([{"label": client.i18n.text(lang, key)[:80], "custom_id": cid, "emoji": "⭐"}])


def code_form(client: DiscordPlusClient, pending: Pending, lang: str, *, pin: bool, code: bool) -> nextcord.ui.Modal:
    """Pop-up asking the PIN of the link and/or the alarm code. Neither is stored."""
    i18n = client.i18n
    token = client.confirmations.add(pending)
    modal = nextcord.ui.Modal(i18n.text(lang, "code_title")[:45], custom_id=f"{PREFIX}{CODE}:{token}", timeout=60, auto_defer=False)
    if pin:
        modal.add_item(nextcord.ui.TextInput(label=i18n.text(lang, "pin_label")[:45], custom_id="pin", min_length=4, max_length=12))
    if code:
        modal.add_item(nextcord.ui.TextInput(label=i18n.text(lang, "code_label")[:45], custom_id="code", min_length=1, max_length=64))
    return modal


def _pin_locked(client: DiscordPlusClient, user_id: int) -> bool:
    tries = client.pin_tries.get(user_id)
    return bool(tries and tries[0] >= PIN_TRIES and time.monotonic() - tries[1] < PIN_LOCK_SECONDS)


def _pin_wrong(client: DiscordPlusClient, user_id: int) -> None:
    count, since = client.pin_tries.get(user_id, (0, 0.0))
    if time.monotonic() - since >= PIN_LOCK_SECONDS:
        count = 0
    client.pin_tries[user_id] = (count + 1, time.monotonic())


async def async_admin_approval(
    client: DiscordPlusClient, pending: Pending, actor: str
) -> tuple[bool | None, str] | None:
    """Ask the other admins by DM. ``(True/False, admin)`` or ``(None, "")`` after 5 minutes;
    ``None`` when no admin could be asked."""
    from .sender import build_view  # noqa: PLC0415

    i18n = client.i18n
    public = client.public_lang
    admins = sorted(a for a in client.allowed if a != pending.user_id)[:MAX_APPROVERS]
    state = client.hass.states.get(pending.entity_id)
    text = i18n.text(
        public, "approval_question", user=actor, action=action_label(i18n, public, pending.action),
        name=_name(state, pending.entity_id),
    )
    token = secrets.token_hex(8)
    future: asyncio.Future = asyncio.get_running_loop().create_future()
    client.approvals[token] = (future, pending.user_id)
    sent = []
    try:
        view = build_view([
            {"label": i18n.text(public, "approve")[:80], "custom_id": f"{PREFIX}{APPROVE}:{token}", "style": "success"},
            {"label": i18n.text(public, "deny")[:80], "custom_id": f"{PREFIX}{DENY}:{token}", "style": "danger"},
        ])
        for admin in admins:
            try:
                user = client.get_user(admin) or await client.fetch_user(admin)
                sent.append(await user.send(text, view=view))
            except (nextcord.HTTPException, OSError) as err:
                _LOGGER.debug("Approval question not sent to %s: %s", admin, err)
        if not sent:
            return None
        try:
            async with asyncio.timeout(APPROVAL_SECONDS):
                result = await future
        except TimeoutError:
            result = (None, "")
    finally:
        client.approvals.pop(token, None)
    for message in sent:  # the other admins see that it is answered
        try:
            await message.edit(content=f"{text}\n{_approval_outcome(i18n, public, result)}", view=None)
        except (nextcord.HTTPException, OSError):
            pass
    return result


def _approval_outcome(i18n: I18n, lang: str, result: tuple[bool | None, str]) -> str:
    if result[0] is True:
        return i18n.text(lang, "approved_by", admin=result[1])
    if result[0] is False:
        return i18n.text(lang, "denied_by", admin=result[1])
    return i18n.text(lang, "approval_timeout")


async def _answer_approval(client: DiscordPlusClient, interaction: nextcord.Interaction, user_id: int, custom_id: str) -> None:
    """An admin clicks Approve or Deny under an approval question."""
    i18n = client.i18n
    lang = client.lang_for(interaction)
    choice, _, token = custom_id[len(PREFIX):].partition(":")
    entry = client.approvals.get(token)
    if entry is None or entry[0].done():
        await interaction.response.edit_message(content=i18n.text(lang, "expired"), view=None)
        return
    future, requester = entry
    if user_id not in client.allowed or user_id == requester or await async_link_block(client.hass, client.people, user_id):
        fire_denied(client.hass, "no_access", user_id, str(interaction.user), "approval")
        await interaction.response.send_message(i18n.text(lang, "no_access_button", user_id=user_id), ephemeral=True)
        return
    result = (choice == APPROVE, str(interaction.user))
    future.set_result(result)
    _LOGGER.info("Discord action %s by admin ID %s", "approved" if result[0] else "denied", user_id)
    await interaction.response.edit_message(content=_approval_outcome(i18n, lang, result), view=None)


async def handle_control_modal(
    client: DiscordPlusClient, interaction: nextcord.Interaction, user_id: int, role_ids: list[int],
    custom_id: str, fields: dict[str, str],
) -> None:
    """The PIN / alarm code pop-up was sent: check it, then run the action."""
    i18n = client.i18n
    lang = client.lang_for(interaction)
    token = custom_id[len(f"{PREFIX}{CODE}:"):]
    pending = client.confirmations.pop(token, user_id)
    if pending is None:
        await interaction.response.send_message(i18n.text(lang, "expired"), ephemeral=True)
        return
    if not may_control(
        user_id, role_ids, entity_facts(client.hass, pending.entity_id), client.allowed, client.entity_rules,
        person_of(client.people, user_id),
    ):
        await interaction.response.send_message(i18n.text(lang, "no_access_control", user_id=user_id), ephemeral=True)
        return
    if needs_pin(client, pending):
        if _pin_locked(client, user_id):
            await interaction.response.send_message(i18n.text(lang, "pin_locked"), ephemeral=True)
            return
        stored = client.people[str(user_id)]["pin_hash"]
        if not check_pin(stored, fields.get("pin", "")):
            _pin_wrong(client, user_id)
            _LOGGER.warning("Wrong Discord Plus PIN for user ID %s", user_id)
            await interaction.response.send_message(i18n.text(lang, "pin_wrong"), ephemeral=True)
            return
        client.pin_tries.pop(user_id, None)
    pending.code = fields.get("code") or None
    waiting = "phone_waiting" if needs_phone(client, pending) else "approval_waiting" if needs_approval(client, pending) else None
    if waiting:
        await interaction.response.send_message(i18n.text(lang, waiting), ephemeral=True)
        text = await execute_control(client, pending, interaction.user, role_ids, lang)
        await interaction.followup.send(text, ephemeral=True, files=reply_files(pending))
        return
    await interaction.response.defer(ephemeral=True, with_message=True)
    text = await execute_control(client, pending, interaction.user, role_ids, lang)
    await interaction.followup.send(text, ephemeral=True, files=reply_files(pending))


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
    pin, code = needs_pin(client, pending), needs_code(client.hass, pending.entity_id, pending.action)
    if pin or code:
        await interaction.response.send_modal(code_form(client, pending, lang, pin=pin, code=code))
        return
    if needs_phone(client, pending):
        await interaction.response.edit_message(content=i18n.text(lang, "phone_waiting"), view=None)
    elif needs_approval(client, pending):
        await interaction.response.edit_message(content=i18n.text(lang, "approval_waiting"), view=None)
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
    if custom_id.startswith((f"{PREFIX}{APPROVE}:", f"{PREFIX}{DENY}:")):
        await _answer_approval(client, interaction, user_id, custom_id)
        return

    action, entity_id = parse_control_id(custom_id) or (None, None)
    if action == REFRESH:
        if message and _is_panel(components):
            # As the answer to the click, so a private (/ha) panel can be refreshed too.
            content, view = _panel_update(client, message)
            await interaction.response.edit_message(content=content, view=view)
        else:
            await interaction.response.defer()
        return

    if entity_id is None or not may_control(
        user_id, role_ids, entity_facts(hass, entity_id), client.allowed, client.entity_rules,
        person_of(client.people, user_id),
    ):
        _LOGGER.warning("Discord control '%s' denied for ID %s", custom_id, user_id)
        fire_denied(hass, "no_access", user_id, str(interaction.user), f"{action} {entity_id}", interaction.channel_id)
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
    if action == FAVORITE:
        added = client.favorites.toggle(user_id, entity_id) if client.favorites else None
        key = {True: "favorite_added", False: "favorite_removed", None: "favorites_full"}[added]
        await interaction.response.send_message(
            i18n.text(lang, key, name=_name(hass.states.get(entity_id), entity_id)), ephemeral=True
        )
        return
    if needs_confirm(split_entity_id(entity_id)[0], action):
        text, view = confirm_question(client, pending, lang)
        await interaction.response.send_message(text, view=view, ephemeral=True)
        return
    if needs_code(hass, entity_id, action):
        await interaction.response.send_modal(code_form(client, pending, lang, pin=False, code=True))
        return
    await interaction.response.defer(ephemeral=True, with_message=True)
    text = await execute_control(client, pending, interaction.user, role_ids, lang)
    await interaction.followup.send(text, ephemeral=True, files=reply_files(pending))
