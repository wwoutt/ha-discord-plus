"""Zijbalkpaneel "Discord Plus" (alleen admins): beheerders, rechten per Discord-rol
op knoppen en op entiteiten, en het slash-commando /ha.

- Statische map ``frontend/`` op ``/discord_plus_static`` (één keer per HA-run).
- Websocket-commando's ``discord_plus/get_permissions`` en ``discord_plus/save_permissions``.
- ``discord_plus/test_user``: wat een Discord-gebruiker mag ("Test als"), met dezelfde
  controles als bij een klik (``is_allowed``/``may_control``), ook met niet-opgeslagen regels.
- Opslaan schrijft de entry-opties; de update-listener past ze meteen toe.
"""

from __future__ import annotations

from pathlib import Path
from collections.abc import Callable
from typing import Any

import nextcord
import voluptuous as vol

from homeassistant.components import frontend, panel_custom, persistent_notification, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_HOME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, label_registry as lr
from homeassistant.loader import async_get_integration

from .commands import CMD_PREFIX, CONTEXT_ID
from .const import CONF_ASSIST, CONF_ENTITY_RULES, CONF_LIMITS, CONF_PEOPLE, CONF_ROLE_RULES, CONF_SLASH, DOMAIN, PANEL_COMPONENT, PANEL_URL, STATIC_URL
from .inputs import ASSIST_ID, DM_ID
from .entity_rights import (
    ACTIONS,
    ANY_CHANNEL,
    CURRENT_CHANNELS,
    SENSITIVE_DOMAINS,
    controllable_entities,
    entity_facts,
    normalize_entity_rules,
    normalize_limits,
    with_limits,
)
from .people import PERSON_DOMAIN, People, apply_pins, async_link_block, normalize_people, person_of, public_people
from .slash import link_notification_id
from .permissions import build_options, is_allowed, normalize_rules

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
        websocket_api.async_register_command(hass, ws_test_user)
        websocket_api.async_register_command(hass, ws_dismiss_link_request)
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


def status_payload(client: Any) -> dict[str, Any]:
    """Statusbalk bovenaan het paneel: verbonden, botnaam, Public Bot."""
    connected = bool(client.is_ready() and not client.is_closed())
    user = client.user if connected else None
    return {
        "connected": connected,
        "bot_name": (user.global_name or user.name) if user else None,
        "bot_public": client.bot_public,
    }


def _user_rule_ids(client: Any) -> list[str]:
    rules = {**client.rules, **client.entity_rules}
    return sorted(i for i, rule in rules.items() if rule.get("user"))


def _bare(rules: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Rules without their limits (those are sent and saved apart)."""
    return {k: {kk: vv for kk, vv in v.items() if kk != "limits"} for k, v in rules.items()}


def channels_payload(client: Any) -> list[dict[str, str]]:
    """Text channels of the servers of the bot, for rules limited to channels."""
    out = []
    for guild in getattr(client, "guilds", None) or []:
        for channel in guild.channels:
            if isinstance(channel, (nextcord.TextChannel, nextcord.ForumChannel, nextcord.VoiceChannel)):
                out.append({"id": str(channel.id), "name": channel.name, "guild": guild.name})
    return out[:500]


def security_payload(client: Any) -> dict[str, Any]:
    """Facts for the security checklist; the panel turns them into ok / check this."""
    everyone = {str(g.id) for g in getattr(client, "guilds", None) or []}  # @everyone role ID = server ID
    sensitive = sorted(
        rule.get("name") or key for key, rule in client.entity_rules.items()
        if rule.get("sensitive") or any(e.split(".")[0] in SENSITIVE_DOMAINS for e in rule.get("entities", []))
    )
    all_buttons = sorted(
        rule.get("name") or key for key, rule in client.rules.items()
        if any(p in ("*", "**") for p in rule.get("allow", []))
    )
    return {
        "bot_public": client.bot_public,
        "admins": len(client.allowed),
        "guilds": [
            {
                "name": g.name,
                "mfa": int(getattr(g.mfa_level, "value", g.mfa_level) or 0),
                "verification": int(getattr(g.verification_level, "value", g.verification_level) or 0),
            }
            for g in getattr(client, "guilds", None) or []
        ],
        "sensitive_rules": sensitive,
        "all_buttons_rules": all_buttons,
        "everyone_rules": sorted(k for k in {**client.rules, **client.entity_rules} if k in everyone),
        "assist": client.assist_enabled,
        "pins": sum(1 for link in client.people.values() if link.get("pin_hash")),
        "approval": sum(1 for link in client.people.values() if link.get("approval")),
    }


def activity_payload(client: Any) -> list[dict[str, Any]]:
    """The newest 100 actions and refusals, newest first."""
    items = list(client.activity.items)[-100:] if getattr(client, "activity", None) else []
    return items[::-1]


def permissions_payload(client: Any, roles: list, roles_error: str | None) -> dict[str, Any]:
    return {
        "status": status_payload(client),
        "admins": sorted(str(i) for i in client.allowed),
        "rules": _bare(client.rules),
        "entity_rules": _bare(client.entity_rules),
        "limits": getattr(client, "limits", {}),
        "channels": channels_payload(client),
        "security": security_payload(client),
        "activity": activity_payload(client),
        "slash_command": client.slash_enabled,
        "assist": client.assist_enabled,
        "buttons": client.known.as_list() if client.known else [],
        "inputs": input_ids(client),
        "roles": roles,
        "roles_error": roles_error,
        "people": public_people(client.people),
    }


def input_ids(client: Any) -> list[str]:
    """Rights that are no button: DMs, Assist, the message menu and the own commands."""
    own = [f"{CMD_PREFIX}{c['name']}" for c in client.commands.commands] if client.commands else []
    return [DM_ID, ASSIST_ID, CONTEXT_ID, *own]


def _named(states: list) -> list[dict[str, str]]:
    return sorted(
        ({"entity_id": s.entity_id, "name": s.name} for s in states), key=lambda p: p["name"].casefold()
    )


def link_options_payload(hass: HomeAssistant, client: Any) -> dict[str, Any]:
    """What the links card can choose from, plus the open /link requests."""
    return {
        # HA people (``person.*``) that a Discord user can be linked to.
        "persons": _named(hass.states.async_all(PERSON_DOMAIN)),
        "zones": _named(hass.states.async_all("zone")),
        # Phones of the HA companion app: they can show yes/no buttons in a notification.
        "phones": sorted(s for s in hass.services.async_services_for_domain("notify") if s.startswith("mobile_app_")),
        "link_requests": [{"id": i, "name": n} for i, n in client.link_requests.items()],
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
            # The panel compares this with the version it was loaded as and reloads once if they
            # differ (an open tab keeps the old panel code after an update).
            "version": (await async_get_integration(hass, DOMAIN)).version,
            # Names of admins and of users with their own rules, so the panel shows who they are.
            "admin_names": await client.async_user_names(
                payload["admins"] + _user_rule_ids(client) + list(client.people)
            ),
            **link_options_payload(hass, client),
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
        vol.Optional("assist"): bool,
        vol.Optional("people"): dict,
        vol.Optional("limits"): dict,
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
            apply_pins(msg["people"], getattr(entry.runtime_data, "people", {})) if "people" in msg else None,
            msg.get("assist"),
            msg.get("limits"),
        )
    except ValueError as err:
        connection.send_error(msg["id"], "invalid", str(err))
        return
    hass.config_entries.async_update_entry(entry, options=options)
    for user_id in options.get(CONF_PEOPLE, {}):  # linked now: the /link request is done
        if entry.runtime_data.link_requests.pop(user_id, None) is not None:
            persistent_notification.async_dismiss(hass, link_notification_id(user_id))
    connection.send_result(
        msg["id"],
        {
            "rules": options[CONF_ROLE_RULES],
            "entity_rules": options.get(CONF_ENTITY_RULES, {}),
            "slash_command": options.get(CONF_SLASH, False),
            "assist": options.get(CONF_ASSIST, False),
            "people": public_people(options.get(CONF_PEOPLE, {})),
            "limits": options.get(CONF_LIMITS, {}),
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


def rights_preview(
    hass: HomeAssistant,
    user_id: int,
    role_ids: list[int],
    admins: set[int],
    rules: Any,
    entity_rules: Any,
    buttons: list[str],
    person: str | None = None,
    limits: Any = None,
) -> dict[str, Any]:
    """Welke bekende knoppen en welke entiteiten deze gebruiker met deze rollen mag.

    Time windows and end dates count (as they are now); channel limits do not.
    """
    limits = normalize_limits(limits)
    rules = with_limits(normalize_rules(rules), limits)
    entity_rules = with_limits(normalize_entity_rules(entity_rules), limits)
    CURRENT_CHANNELS.set(ANY_CHANNEL)
    return {
        "admin": user_id in admins,
        "buttons": [b for b in buttons if is_allowed(user_id, role_ids, b, admins, rules, person)],
        "entities": controllable_entities(hass, user_id, role_ids, admins, entity_rules, person),
    }


async def person_preview(
    hass: HomeAssistant,
    people: People,
    user_id: str,
    render: Callable[[str, dict[str, str]], str] = lambda key, values: key,
) -> dict[str, Any] | None:
    """Linked person for "Test as": name, home or not, and what would block unlocking now."""
    link = people.get(user_id)
    if not link:
        return None
    state = hass.states.get(link["person"])
    # Same check as a real unlock; the entity only has to look like a lock.
    block = await async_link_block(hass, people, int(user_id), "lock.test_as", "unlock")
    return {
        "entity_id": link["person"],
        "name": state.name if state else link["person"],
        "home": state is not None and state.state == STATE_HOME,
        "home_only": link["home_only"],
        "phone": link.get("phone"),
        "block": render(*block) if block else None,
    }


@websocket_api.websocket_command(
    {
        vol.Required("type"): "discord_plus/test_user",
        vol.Required("user_id"): vol.Match(r"^\d{17,20}$"),
        vol.Required("admins"): [str],
        vol.Required("rules"): dict,
        vol.Required("entity_rules"): dict,
        vol.Optional("people"): dict,
        vol.Optional("limits"): dict,
        vol.Optional("language"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_test_user(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Test als: rollen van de gebruiker uit Discord, rechten met de regels uit het paneel."""
    if (entry := _loaded_entry(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Discord Plus is not loaded")
        return
    client = entry.runtime_data
    user_id = int(msg["user_id"])
    try:
        guilds = await client.async_member_roles(user_id)
    except (nextcord.HTTPException, OSError) as err:
        connection.send_error(msg["id"], "discord", str(err))
        return
    role_ids = sorted({r for ids in guilds.values() for r in ids})
    admins = {int(a) for a in msg["admins"] if a.isdigit()}
    buttons = ([b["custom_id"] for b in client.known.as_list()] if client.known else []) + input_ids(client)
    names = await client.async_user_names([msg["user_id"]])
    people = normalize_people(msg.get("people", client.people))
    connection.send_result(
        msg["id"],
        {
            "name": names.get(msg["user_id"]),
            "person": await person_preview(
                hass, people, msg["user_id"],
                lambda key, values: client.i18n.text(
                    client.i18n.lang(msg.get("language"), hass.config.language), key, **values
                ),
            ),
            "guilds": sorted(guilds),
            "roles": [str(r) for r in role_ids],
            **rights_preview(
                hass, user_id, role_ids, admins, msg["rules"], msg["entity_rules"], buttons,
                person_of(people, msg["user_id"]), msg.get("limits", getattr(client, "limits", {})),
            ),
        },
    )


@websocket_api.websocket_command(
    {vol.Required("type"): "discord_plus/dismiss_link_request", vol.Required("user_id"): str}
)
@websocket_api.require_admin
@callback
def ws_dismiss_link_request(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Reject a /link request: it disappears from the panel and from the notifications."""
    if (entry := _loaded_entry(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "Discord Plus is not loaded")
        return
    entry.runtime_data.link_requests.pop(msg["user_id"], None)
    persistent_notification.async_dismiss(hass, link_notification_id(msg["user_id"]))
    connection.send_result(msg["id"], {})
