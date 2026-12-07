"""Zijbalkpaneel "Discord Plus" (alleen admins): beheerders en rechten per Discord-rol.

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
from homeassistant.loader import async_get_integration

from .const import CONF_ROLE_RULES, DOMAIN, PANEL_COMPONENT, PANEL_URL, STATIC_URL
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


def permissions_payload(client: Any, roles: list, roles_error: str | None) -> dict[str, Any]:
    return {
        "admins": sorted(str(i) for i in client.allowed),
        "rules": client.rules,
        "buttons": client.known.as_list() if client.known else [],
        "roles": roles,
        "roles_error": roles_error,
    }


@websocket_api.websocket_command({vol.Required("type"): "discord_plus/get_permissions"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_get_permissions(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    if (entry := _loaded_entry(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Discord Plus is niet geladen")
        return
    client = entry.runtime_data
    roles: list[dict[str, Any]] = []
    roles_error = None
    try:
        roles = await client.async_guild_roles()
    except (nextcord.HTTPException, OSError) as err:
        roles_error = str(err)
    connection.send_result(msg["id"], permissions_payload(client, roles, roles_error))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "discord_plus/save_permissions",
        vol.Required("admins"): [str],
        vol.Required("rules"): dict,
    }
)
@websocket_api.require_admin
@callback
def ws_save_permissions(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    if (entry := _loaded_entry(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Discord Plus is niet geladen")
        return
    try:
        options = build_options(entry.options, msg["admins"], msg["rules"])
    except ValueError as err:
        connection.send_error(msg["id"], "invalid", str(err))
        return
    hass.config_entries.async_update_entry(entry, options=options)
    connection.send_result(msg["id"], {"rules": options[CONF_ROLE_RULES]})
