"""Rechten: welke Discord-gebruiker of -rol mag welke knop (custom_id) gebruiken.

- Beheerders (gebruikers-ID's) mogen alle knoppen.
- Per rol een lijst toegestane custom_id's of patronen (fnmatch, bv. ``pb_*``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from fnmatch import fnmatchcase
from typing import Any

from .const import CONF_ALLOWED_USERS, CONF_ASSIST, CONF_ENTITY_RULES, CONF_LIMITS, CONF_PEOPLE, CONF_ROLE_RULES, CONF_SLASH
from .entity_rights import applicable_rules, normalize_entity_rules, normalize_limits, rule_key_ok
from .people import normalize_people

Rules = dict[str, dict[str, Any]]


def is_allowed(
    user_id: int,
    role_ids: Iterable[int],
    custom_id: str,
    admins: set[int],
    rules: Mapping[str, Mapping[str, Any]],
    person: str | None = None,
) -> bool:
    """True als de gebruiker beheerder is, of een rol, eigen regel of persoonsregel deze knop mag."""
    if user_id in admins:
        return True
    for rule in applicable_rules(rules, user_id, role_ids, person):
        if any(fnmatchcase(custom_id, p) for p in rule.get("allow", [])):
            return True
    return False


def normalize_rules(raw: Any) -> Rules:
    """Maak regels uit opties/websocket veilig: numerieke rol-ID's, unieke niet-lege patronen."""
    out: Rules = {}
    if not isinstance(raw, Mapping):
        return out
    for role_id, rule in raw.items():
        role_id = str(role_id).strip()
        if not rule_key_ok(role_id) or not isinstance(rule, Mapping):
            continue
        allow: list[str] = []
        for pattern in rule.get("allow") or []:
            if isinstance(pattern, str) and (p := pattern.strip()) and p not in allow:
                allow.append(p)
        if allow:
            out[role_id] = {"name": str(rule.get("name") or role_id).strip(), "allow": allow}
            if rule.get("user") or not role_id.isdigit():
                out[role_id]["user"] = True
    return out


def build_options(
    options: Mapping[str, Any],
    admins: Iterable[str],
    rules: Any,
    entity_rules: Any = None,
    slash: bool | None = None,
    people: Any = None,
    assist: bool | None = None,
    limits: Any = None,
) -> dict[str, Any]:
    """Nieuwe entry-opties; wat niet meegegeven is (None) en andere opties blijven staan."""
    ids = [a.strip() for a in admins if str(a).strip().isdigit()]
    if not ids:
        raise ValueError("At least one admin (numeric Discord user ID) is required")
    out = {
        **options,
        CONF_ALLOWED_USERS: ", ".join(ids),
        CONF_ROLE_RULES: normalize_rules(rules),
    }
    if entity_rules is not None:
        out[CONF_ENTITY_RULES] = normalize_entity_rules(entity_rules)
    if slash is not None:
        out[CONF_SLASH] = bool(slash)
    if people is not None:
        out[CONF_PEOPLE] = normalize_people(people)
    if assist is not None:
        out[CONF_ASSIST] = bool(assist)
    if limits is not None:
        out[CONF_LIMITS] = normalize_limits(limits)
    return out
