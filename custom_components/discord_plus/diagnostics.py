"""Diagnostics (Settings → Devices & services → Discord Plus → ⋮ → Download diagnostics).

Meant to be attached to a public GitHub issue, so it holds no token, no Discord IDs, no names
and no people: only counts and settings that help to find a problem.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import CONF_NOTIFY_NAME, DOMAIN
from .panel import status_payload


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    client = entry.runtime_data
    rules = {**client.rules, **client.entity_rules}
    links = list(client.people.values())
    return {
        "version": (await async_get_integration(hass, DOMAIN)).version,
        "status": {**status_payload(client), "bot_name": "**REDACTED**"},
        "notify_name_set": bool(entry.data.get(CONF_NOTIFY_NAME)),
        "slash_command": client.slash_enabled,
        "counts": {
            "admins": len(client.allowed),
            "role_rules": sum(1 for k, r in rules.items() if k.isdigit() and not r.get("user")),
            "user_rules": sum(1 for k, r in rules.items() if k.isdigit() and r.get("user")),
            "person_rules": sum(1 for k in rules if not k.isdigit()),
            "known_buttons": len(client.known.as_list()) if client.known else 0,
            "links": len(links),
            "links_home_only": sum(1 for link in links if link.get("home_only")),
            "links_with_phone": sum(1 for link in links if link.get("phone")),
            "link_requests": len(client.link_requests),
            "notify_targets": len(entry.subentries),
            "open_confirmations": client.confirmations.count(),
        },
    }
