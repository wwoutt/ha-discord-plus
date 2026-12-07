"""Zijbalkpaneel "Discord Plus" (alleen admins): beheerders, rechten per Discord-rol
op knoppen en op entiteiten, en het slash-commando /ha.

- Statische map ``frontend/`` op ``/discord_plus_static`` (één keer per HA-run).
- Websocket-commando's ``discord_plus/get_permissions`` en ``discord_plus/save_permissions``.
- Opslaan schrijft de entry-opties; de update-listener past ze meteen toe.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import nextcord
import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, label_registry as lr
from homeassistant.loader import async_get_integration

from .const import CONF_ENTITY_RULES, CONF_ROLE_RULES, CONF_SLASH, DOMAIN, PANEL_COMPONENT, PANEL_URL, STATIC_URL
from .entity_rights import ACTIONS, SENSITIVE_DOMAINS, entity_facts
from .permissions import build_options

DATA_REGISTERED = f"{DOMAIN}_panel_static"
FRONTEND_DIR = Path(__file__).parent / "frontend"


async def async_register_panel(hass: HomeAssistant) -> None:
    if not hass.data.get(DATA_REGISTERED):
        # Statische paden en websocket-commando's kunnen niet worden afgemeld: één keer.
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(FRONTEND_DIR), cache_headers=False)]
        )
        websocket_api.async_register_command(hass, ws_get_permissions)
        websocket_api.async_register_command(hass, ws_save_permissions)
        websocket_api.async_register_command(hass, ws_user_names)
        hass.data[DATA_REGISTERED] = True
    if PANEL_URL in hass.data.get(frontend.DATA_PANELS, {}):
        return
    version = (await async_get_integration(hass, DOMAIN)).version
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name=PANEL_COMPONENT,
        sidebar_title="Discord Plus",
        sidebar_icon="mdi:shield-account",
        module_url=f"{STATIC_URL}/discord-plus-panel.js?v={version}",
        require_admin=True,
    )


@callback
def async_remove_panel(hass: HomeAssistant) -> None:
    frontend.async_remove_panel(hass, PANEL_URL, warn_if_unknown=False)


def _loaded_entry(hass: HomeAssistant) -> ConfigEntry | None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0] if entries else None


def entities_payload(hass: HomeAssistant) -> dict[str, Any]:
    """Bedienbare entiteiten met ruimte en labels, plus de lijsten ruimtes/labels."""
    entities = []
    for state in hass.states.async_all(list(ACTIONS)):
        facts = entity_facts(hass, state.entity_id)
        entities.append(
            {
                "entity_id": state.entity_id,
                "name": state.name,
                "domain": facts.domain,
                "area": facts.area_id,
                "labels": sorted(facts.labels),
            }
        )
    entities.sort(key=lambda e: e["entity_id"])
    return {
        "entities": entities,
        "areas": sorted(
            ({"id": a.id, "name": a.name} for a in ar.async_get(hass).async_list_areas()),
            key=lambda a: a["name"].lower(),
        ),
        "labels": sorted(
            ({"id": l.label_id, "name": l.name} for l in lr.async_get(hass).async_list_labels()),
            key=lambda l: l["name"].lower(),
        ),
        "domains": list(ACTIONS),
        "sensitive_domains": sorted(SENSITIVE_DOMAINS),
    }


def permissions_payload(client: Any, roles: list, roles_error: str | None) -> dict[str, Any]:
    return {
        "admins": sorted(str(i) for i in client.allowed),
        "rules": client.rules,
        "entity_rules": client.entity_rules,
        "slash_command": client.slash_enabled,
        "buttons": client.known.as_list() if client.known else [],
        "roles": roles,
        "roles_error": roles_error,
    }


@websocket_api.websocket_command(
    {vol.Required("type"): "discord_plus/get_permissions", vol.Optional("language"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_get_permissions(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    if (entry := _loaded_entry(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Discord Plus is not loaded")
        return
    client = entry.runtime_data
    roles: list[dict[str, Any]] = []
    roles_error = None
    try:
        roles = await client.async_guild_roles()
    except (nextcord.HTTPException, OSError) as err:
        roles_error = str(err)
    payload = permissions_payload(client, roles, roles_error)
    connection.send_result(
        msg["id"],
        {
            **payload,
            "admin_names": await client.async_user_names(payload["admins"]),
            **entities_payload(hass),
            "texts": client.i18n.panel(
                client.i18n.lang(msg.get("language"), hass.config.language)
            ),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "discord_plus/save_permissions",
        vol.Required("admins"): [str],
        vol.Required("rules"): dict,
        vol.Optional("entity_rules"): dict,
        vol.Optional("slash_command"): bool,
    }
)
@websocket_api.require_admin
@callback
def ws_save_permissions(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    if (entry := _loaded_entry(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Discord Plus is not loaded")
        return
    try:
        options = build_options(
            entry.options,
            msg["admins"],
            msg["rules"],
            msg.get("entity_rules"),
            msg.get("slash_command"),
        )
    except ValueError as err:
        connection.send_error(msg["id"], "invalid", str(err))
        return
    hass.config_entries.async_update_entry(entry, options=options)
    connection.send_result(
        msg["id"],
        {
            "rules": options[CONF_ROLE_RULES],
            "entity_rules": options.get(CONF_ENTITY_RULES, {}),
            "slash_command": options.get(CONF_SLASH, False),
        },
    )


@websocket_api.websocket_command(
    {vol.Required("type"): "discord_plus/user_names", vol.Required("ids"): [str]}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_user_names(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Namen bij Discord-gebruikers-ID's, om een nieuwe beheerder meteen te herkennen."""
    if (entry := _loaded_entry(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Discord Plus is not loaded")
        return
    connection.send_result(msg["id"], await entry.runtime_data.async_user_names(msg["ids"][:25]))
