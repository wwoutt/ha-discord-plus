"""Rechten per Discord-rol op Home Assistant-entiteiten.

- Alleen vaste acties per domein (geen vrije service-calls vanuit Discord).
- Een rol krijgt entiteiten via gekozen entiteiten, ruimtes, domeinen of labels.
- Gevoelige domeinen (cover, lock, valve, alarm, camera) via ruimte/domein/label alleen met
  ``sensitive``; een expliciet gekozen entiteit mag altijd.
- Een actie met een waarde (``hvac_mode=heat``, ``source=TV``, ``option=Film``) mag alleen een
  waarde die de entiteit zelf aanbiedt (gecontroleerd bij het uitvoeren).
- Beheerders mogen alle bedienbare entiteiten.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from contextvars import ContextVar
from dataclasses import dataclass
import re
from typing import Any

from homeassistant.core import HomeAssistant, split_entity_id, valid_entity_id
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

TOGGLE = ["toggle", "turn_on", "turn_off"]
SELECTS = ["select_next", "select_previous", "option"]
ACTIONS: dict[str, list[str]] = {
    "light": TOGGLE + ["brightness_up", "brightness_down", "color_warm", "color_cold"],
    "switch": TOGGLE,
    "input_boolean": TOGGLE,
    "fan": TOGGLE,
    "automation": TOGGLE,
    "scene": ["turn_on"],
    "script": ["turn_on"],
    "button": ["press"],
    "input_button": ["press"],
    "media_player": [
        "media_play_pause", "turn_on", "turn_off", "volume_up", "volume_down", "volume_mute",
        "media_next_track", "media_previous_track", "source",
    ],
    "cover": [
        "open_cover", "close_cover", "stop_cover", "toggle", "position_up", "position_down",
        "open_cover_tilt", "close_cover_tilt",
    ],
    "lock": ["lock", "unlock"],
    "climate": TOGGLE + ["temperature_up", "temperature_down", "hvac_mode", "preset_mode"],
    "water_heater": ["turn_on", "turn_off", "temperature_up", "temperature_down"],
    "vacuum": ["start", "pause", "stop", "return_to_base"],
    "lawn_mower": ["start_mowing", "pause", "dock"],
    "alarm_control_panel": ["alarm_arm_home", "alarm_arm_away", "alarm_arm_night", "alarm_disarm"],
    "input_select": SELECTS,
    "select": SELECTS,
    "input_number": ["increment", "decrement"],
    "number": ["increment", "decrement"],
    "valve": ["open_valve", "close_valve", "stop_valve", "toggle"],
    "humidifier": TOGGLE,
    "siren": TOGGLE,
    "timer": ["start", "pause", "cancel"],
    "counter": ["increment", "decrement", "reset"],
    "camera": ["snapshot"],
}
# Actions that take a value after "=": the attribute of the entity that lists the allowed values.
PARAM_ACTIONS = {
    "hvac_mode": "hvac_modes",
    "preset_mode": "preset_modes",
    "source": "source_list",
    "option": "options",
}
MAX_PARAM = 40
SENSITIVE_DOMAINS = frozenset({"cover", "lock", "valve", "alarm_control_panel", "camera"})
STATUS = "status"
PREFIX = "dp:"
REFRESH = "refresh"
CONFIRM = "ok"  # dp:ok:<token>: "yes" on a confirmation question
CANCEL = "no"  # dp:no:<token>
# Actions on sensitive domains that ask "are you sure?" first (locking and stopping do not).
NO_CONFIRM = frozenset(
    {STATUS, "lock", "stop_cover", "stop_valve", "alarm_arm_home", "alarm_arm_away", "alarm_arm_night", "snapshot"}
)
RULE_LISTS = ("entities", "areas", "domains", "labels")

EntityRules = dict[str, dict[str, Any]]


@dataclass(frozen=True)
class EntityFacts:
    entity_id: str
    domain: str
    area_id: str | None
    labels: frozenset[str]


def split_action(action: str) -> tuple[str, str | None]:
    """``hvac_mode=heat`` -> (hvac_mode, heat); ``toggle`` -> (toggle, None)."""
    base, sep, value = action.partition("=")
    return base, (value if sep else None)


def action_allowed(domain: str, action: str) -> bool:
    """Fixed actions per domain. A value action needs a short value without ``:``."""
    base, value = split_action(action)
    if domain not in ACTIONS or not (action == STATUS or base in ACTIONS[domain]):
        return False
    if base in PARAM_ACTIONS:
        return value is not None and 0 < len(value) <= MAX_PARAM and ":" not in value
    return value is None


def needs_confirm(domain: str, action: str) -> bool:
    """Unlocking, disarming, opening a valve or moving a cover asks for confirmation first."""
    return domain in SENSITIVE_DOMAINS and split_action(action)[0] not in NO_CONFIRM


def rule_key_ok(key: str) -> bool:
    """Rules live under a role ID, a Discord user ID (both digits) or an HA person."""
    return key.isdigit() or (
        valid_entity_id(key) and split_entity_id(key)[0] == "person"
    )


def applicable_rules(
    rules: Mapping[str, Mapping[str, Any]],
    user_id: int,
    role_ids: Iterable[int],
    person: str | None = None,
) -> Iterator[Mapping[str, Any]]:
    """Rules that apply to this person: their roles, their own user ID and their linked HA person.

    A rule with ``"user": True`` belongs to one Discord user or person; without it, to a role.
    Each kind only matches its own kind of ID, so a user rule never works as a role rule or the
    other way. A person rule (key ``person.x``) only applies through a link to that person.
    """
    for role_id in role_ids:
        rule = rules.get(str(role_id))
        if rule and not rule.get("user") and rule_active(rule):
            yield rule
    rule = rules.get(str(user_id))
    if rule and rule.get("user") and rule_active(rule):
        yield rule
    if person and (rule := rules.get(person)) and rule_active(rule):
        yield rule


# Channel (and its parent, for a thread) of the input being checked. Set per interaction, DM,
# reaction or vote. Unset (None): a rule limited to channels does not apply (fail safe).
# ANY_CHANNEL: the panel's "Test as", which ignores channel limits.
ANY_CHANNEL: frozenset[str] = frozenset({"*"})
CURRENT_CHANNELS: ContextVar[frozenset[str] | None] = ContextVar("discord_plus_channels", default=None)
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
MAX_LIMIT_CHANNELS = 25


def set_channels(*ids: Any) -> None:
    """The channel(s) the current input comes from, for rules limited to channels."""
    CURRENT_CHANNELS.set(frozenset(str(i) for i in ids if i))


def rule_active(rule: Mapping[str, Any]) -> bool:
    """Limits of a role, user or person: time window, end date and channels."""
    limits = rule.get("limits")
    if not limits:
        return True
    now = dt_util.now()
    if (until := limits.get("until")) and (end := dt_util.parse_datetime(until)) is not None:
        if now >= dt_util.as_local(end):
            return False
    if (start := limits.get("from")) and (stop := limits.get("to")):
        clock = now.strftime("%H:%M")
        inside = start <= clock < stop if start < stop else (clock >= start or clock < stop)
        if not inside:
            return False
    if days := limits.get("days"):
        if now.isoweekday() not in days:
            return False
    if channels := limits.get("channels"):
        current = CURRENT_CHANNELS.get()
        if current is not ANY_CHANNEL and not (current and current.intersection(channels)):
            return False
    return True


def normalize_limits(raw: Any) -> dict[str, dict[str, Any]]:
    """Safe limits per rule key: ``from``/``to`` (HH:MM), ``days`` (1 = Monday), ``until``
    (date and time) and ``channels`` (channel IDs)."""
    out: dict[str, dict[str, Any]] = {}
    if not isinstance(raw, Mapping):
        return out
    for key, limit in raw.items():
        key = str(key).strip()
        if not rule_key_ok(key) or not isinstance(limit, Mapping):
            continue
        clean: dict[str, Any] = {}
        start, stop = str(limit.get("from") or ""), str(limit.get("to") or "")
        if _TIME.match(start) and _TIME.match(stop) and start != stop:
            clean["from"], clean["to"] = start, stop
        days = sorted({int(d) for d in limit.get("days") or [] if str(d).isdigit() and 1 <= int(d) <= 7})
        if days and len(days) < 7:
            clean["days"] = days
        if (until := dt_util.parse_datetime(str(limit.get("until") or ""))) is not None:
            clean["until"] = until.isoformat()
        channels = [c for c in dict.fromkeys(str(c).strip() for c in limit.get("channels") or [])
                    if re.match(r"^\d{17,20}$", c)][:MAX_LIMIT_CHANNELS]
        if channels:
            clean["channels"] = channels
        if clean:
            out[key] = clean
    return out


def with_limits(rules: Mapping[str, Mapping[str, Any]], limits: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Rules with their limits attached (kept apart in the options, joined for the checks)."""
    return {k: ({**v, "limits": limits[k]} if k in limits else dict(v)) for k, v in rules.items()}


def may_control(
    user_id: int,
    role_ids: Iterable[int],
    facts: EntityFacts,
    admins: set[int],
    rules: Mapping[str, Mapping[str, Any]],
    person: str | None = None,
) -> bool:
    """True als deze gebruiker deze entiteit mag bedienen (en zien)."""
    if facts.domain not in ACTIONS:
        return False
    if user_id in admins:
        return True
    for rule in applicable_rules(rules, user_id, role_ids, person):
        if facts.entity_id in rule.get("entities", []):
            return True
        if facts.domain in SENSITIVE_DOMAINS and not rule.get("sensitive"):
            continue
        if (
            (facts.area_id and facts.area_id in rule.get("areas", []))
            or facts.domain in rule.get("domains", [])
            or facts.labels.intersection(rule.get("labels", []))
        ):
            return True
    return False


def _unique_strings(values: Any, check=lambda v: True) -> list[str]:
    out: list[str] = []
    for value in values if isinstance(values, list) else []:
        if isinstance(value, str) and (v := value.strip()) and check(v) and v not in out:
            out.append(v)
    return out


def _supported_entity(entity_id: str) -> bool:
    return valid_entity_id(entity_id) and split_entity_id(entity_id)[0] in ACTIONS


def normalize_entity_rules(raw: Any) -> EntityRules:
    """Maak regels uit opties/websocket veilig; rollen zonder rechten vallen weg."""
    out: EntityRules = {}
    if not isinstance(raw, Mapping):
        return out
    for role_id, rule in raw.items():
        role_id = str(role_id).strip()
        if not rule_key_ok(role_id) or not isinstance(rule, Mapping):
            continue
        clean = {
            "name": str(rule.get("name") or role_id).strip(),
            "entities": _unique_strings(rule.get("entities"), _supported_entity),
            "areas": _unique_strings(rule.get("areas")),
            "domains": _unique_strings(rule.get("domains"), lambda d: d in ACTIONS),
            "labels": _unique_strings(rule.get("labels")),
            "sensitive": bool(rule.get("sensitive")),
        }
        if rule.get("user") or not role_id.isdigit():
            clean["user"] = True
        if any(clean[key] for key in RULE_LISTS):
            out[role_id] = clean
    return out


def control_id(action: str, entity_id: str) -> str:
    """custom_id voor een bedieningsknop: ``dp:<actie>:<entity_id>``."""
    if not valid_entity_id(entity_id):
        raise ValueError(f"Invalid entity_id: {entity_id}")
    if not action_allowed(split_entity_id(entity_id)[0], action):
        raise ValueError(f"Action {action} is not allowed for {entity_id}")
    cid = f"{PREFIX}{action}:{entity_id}"
    if len(cid) > 100:
        raise ValueError(f"entity_id too long for a Discord button: {entity_id}")
    return cid


def parse_control_id(custom_id: str) -> tuple[str, str | None] | None:
    """``dp:toggle:light.x`` -> (toggle, light.x); ``dp:refresh`` -> (refresh, None)."""
    if not custom_id.startswith(PREFIX):
        return None
    rest = custom_id[len(PREFIX):]
    if rest == REFRESH:
        return REFRESH, None
    action, _, entity_id = rest.partition(":")
    if not valid_entity_id(entity_id):
        return None
    return action, entity_id


def panel_action(entity_id: str, state: str | None) -> str:
    """Hoofdactie van een entiteit op het bedieningspaneel (hangt af van de toestand)."""
    domain = split_entity_id(entity_id)[0]
    if domain == "lock":
        return "unlock" if state == "locked" else "lock"
    if domain == "media_player":
        return "media_play_pause"
    if domain == "alarm_control_panel":
        return "alarm_arm_away" if state == "disarmed" else "alarm_disarm"
    if domain == "vacuum":
        return "return_to_base" if state == "cleaning" else "start"
    if domain == "lawn_mower":
        return "dock" if state == "mowing" else "start_mowing"
    if domain == "timer":
        return "pause" if state == "active" else "start"
    if "toggle" in ACTIONS[domain]:
        return "toggle"
    if "turn_off" in ACTIONS[domain]:
        return "turn_on" if state == "off" else "turn_off"
    return ACTIONS[domain][0]


# --- met Home Assistant ---------------------------------------------------------


def entity_facts(hass: HomeAssistant, entity_id: str) -> EntityFacts:
    """Domein, ruimte (van entiteit of apparaat) en labels uit de registers."""
    domain = split_entity_id(entity_id)[0]
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return EntityFacts(entity_id, domain, None, frozenset())
    area = entry.area_id
    if area is None and entry.device_id:
        device = dr.async_get(hass).async_get(entry.device_id)
        area = device.area_id if device else None
    return EntityFacts(entity_id, domain, area, frozenset(entry.labels))


def controllable_entities(
    hass: HomeAssistant,
    user_id: int,
    role_ids: Iterable[int],
    admins: set[int],
    rules: Mapping[str, Mapping[str, Any]],
    person: str | None = None,
) -> list[str]:
    """Alle bestaande entiteiten die deze gebruiker mag bedienen (gesorteerd)."""
    role_ids = list(role_ids)
    return sorted(
        state.entity_id
        for state in hass.states.async_all(list(ACTIONS))
        if may_control(user_id, role_ids, entity_facts(hass, state.entity_id), admins, rules, person)
    )
