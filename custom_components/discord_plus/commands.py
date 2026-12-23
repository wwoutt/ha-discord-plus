"""Own slash commands (``discord_plus.set_commands``) and the message menu "Send to Home Assistant".

- Own commands fire ``discord_plus_command`` with the option values. Rights: ``cmd:<name>``.
- "Send to Home Assistant" (right click on a message, Apps) fires ``discord_plus_message`` with
  ``source: context_menu``. Rights: ``send_to_ha``. It comes with ``/ha`` (same switch).
- Both are registered per server next to ``/ha``, by upsert; only commands Discord Plus made
  itself are ever removed, never other commands of the bot.
"""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Any

import nextcord
import voluptuous as vol

from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store

from .activity import fire_denied
from .const import EVENT_COMMAND, EVENT_MESSAGE
from .i18n import DEFAULT_LANGUAGE
from .inputs import message_event
from .people import async_link_block, person_of, who
from .permissions import is_allowed

if TYPE_CHECKING:
    from . import DiscordPlusClient

_LOGGER = logging.getLogger(__name__)

STORE_COMMANDS = "discord_plus.commands"
CONTEXT_ID = "send_to_ha"
CMD_PREFIX = "cmd:"
RESERVED = {"ha", "link"}
OPTION_TYPES = {"string": 3, "integer": 4, "boolean": 5, "user": 6, "channel": 7, "role": 8, "number": 10}
_NAME = re.compile(r"^[a-z0-9_-]{1,32}$")


def _name(value: Any) -> str:
    name = str(value).strip().lower()
    if not _NAME.match(name):
        raise vol.Invalid("A name has 1 to 32 lowercase letters, digits, - or _")
    return name


def _command_check(command: dict[str, Any]) -> dict[str, Any]:
    if command["name"] in RESERVED:
        raise vol.Invalid(f"/{command['name']} belongs to Discord Plus itself")
    names = [o["name"] for o in command["options"]]
    if len(set(names)) != len(names):
        raise vol.Invalid("Every option of a command needs its own name")
    for option in command["options"]:
        if option.get("choices") and option["type"] not in ("string", "integer", "number"):
            raise vol.Invalid("Only string, integer and number options can have choices")
    # Discord wants required options first.
    command["options"].sort(key=lambda o: not o["required"])
    return command


OPTION_SCHEMA = vol.Schema(
    {
        vol.Required("name"): _name,
        vol.Optional("description", default="-"): vol.All(cv.string, vol.Length(min=1, max=100)),
        vol.Optional("type", default="string"): vol.In(list(OPTION_TYPES)),
        vol.Optional("required", default=False): cv.boolean,
        vol.Optional("choices"): vol.All(
            cv.ensure_list, [vol.All(cv.string, vol.Length(min=1, max=100))], vol.Length(min=1, max=25)
        ),
    }
)
COMMAND_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required("name"): _name,
            vol.Required("description"): vol.All(cv.string, vol.Length(min=1, max=100)),
            vol.Optional("options", default=list): vol.All(cv.ensure_list, [OPTION_SCHEMA], vol.Length(max=10)),
        }
    ),
    _command_check,
)


def _unique(commands: list[dict[str, Any]]) -> list[dict[str, Any]]:
    names = [c["name"] for c in commands]
    if len(set(names)) != len(names):
        raise vol.Invalid("Every command needs its own name")
    return commands


SET_COMMANDS_SCHEMA = vol.Schema(
    {vol.Required("commands"): vol.All(cv.ensure_list, [COMMAND_SCHEMA], vol.Length(max=20), _unique)}
)


class OwnCommands:
    """Own commands, and the names Discord Plus has registered (to remove later)."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_COMMANDS)
        self.commands: list[dict[str, Any]] = []
        self.owned: list[str] = []

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.commands = list(data.get("commands") or [])
        self.owned = list(data.get("owned") or [])

    async def async_save(self) -> None:
        await self._store.async_save({"commands": self.commands, "owned": self.owned})

    def get(self, name: str) -> dict[str, Any] | None:
        return next((c for c in self.commands if c["name"] == name), None)


def own_payload(command: dict[str, Any]) -> dict[str, Any]:
    options = []
    for o in command["options"]:
        option: dict[str, Any] = {
            "type": OPTION_TYPES[o["type"]],
            "name": o["name"],
            "description": o["description"],
            "required": o["required"],
        }
        if o.get("choices"):
            convert = {"integer": int, "number": float}.get(o["type"], str)
            try:
                option["choices"] = [{"name": c, "value": convert(c)} for c in o["choices"]]
            except ValueError:
                option["choices"] = [{"name": c, "value": c} for c in o["choices"]]
        options.append(option)
    return {"name": command["name"], "type": 1, "description": command["description"], "options": options}


def context_payload(client: DiscordPlusClient) -> dict[str, Any]:
    """Message menu command: names may have spaces and capitals; no description."""
    return {
        "name": client.i18n.text(DEFAULT_LANGUAGE, "slash.context_menu"),
        "name_localizations": client.i18n.localizations("slash.context_menu"),
        "type": 3,
    }


def wanted_commands(
    client: DiscordPlusClient, ha_payloads: list[dict[str, Any]], enabled: bool
) -> list[dict[str, Any]]:
    wanted = list(ha_payloads)
    if enabled:
        wanted.append(context_payload(client))
    if (own := getattr(client, "commands", None)) is not None:
        wanted += [own_payload(c) for c in own.commands]
    return wanted


async def async_set_commands(client: DiscordPlusClient, commands: list[dict[str, Any]]) -> None:
    """Service ``discord_plus.set_commands``: replace the own commands and register them now."""
    client.commands.commands = commands
    await client.commands.async_save()
    await client.async_sync_slash()


async def handle_custom_command(client: DiscordPlusClient, interaction: nextcord.Interaction) -> None:
    """An own command or the message menu. Rights first; an answer only to the user."""
    data = interaction.data or {}
    name = str(data.get("name") or "")
    user = interaction.user
    user_id = user.id if user else 0
    role_ids = [int(r) for r in getattr(user, "_roles", None) or []]
    lang = client.lang_for(interaction)
    i18n = client.i18n
    is_menu = data.get("type") == 3
    command = None if is_menu else (client.commands.get(name) if client.commands else None)
    if not is_menu and command is None:
        return  # not ours
    rights_id = CONTEXT_ID if is_menu else f"{CMD_PREFIX}{name}"
    if is_menu and not client.slash_enabled:
        await interaction.response.send_message(i18n.text(lang, "slash_disabled"), ephemeral=True)
        return
    block = await async_link_block(client.hass, client.people, user_id)
    if block or not is_allowed(
        user_id, role_ids, rights_id, client.allowed, client.rules, person_of(client.people, user_id)
    ):
        _LOGGER.warning("Discord command '%s' denied for ID %s", rights_id, user_id)
        fire_denied(client.hass, "link_rule" if block else "no_access", user_id, str(interaction.user), rights_id, interaction.channel_id)
        text = i18n.text(lang, block[0], **block[1]) if block else i18n.text(lang, "no_access_button", user_id=user_id)
        await interaction.response.send_message(text, ephemeral=True)
        return
    if is_menu:
        target = _target_message(interaction, data)
        if target is None:
            await interaction.response.send_message(i18n.text(lang, "expired"), ephemeral=True)
            return
        event = message_event(client, target, role_ids, "context_menu")
        event.update(
            {
                "user_id": str(user_id),
                "user_name": str(user),
                "person": who(client.hass, client.people, user_id, str(user)).person,
                "author_id": str(target.author.id),
                "author_name": str(target.author),
            }
        )
        client.hass.bus.async_fire(EVENT_MESSAGE, event)
        await interaction.response.send_message(i18n.text(lang, "sent_to_ha"), ephemeral=True)
        return
    options = {str(o.get("name")): o.get("value") for o in data.get("options") or []}
    client.hass.bus.async_fire(
        EVENT_COMMAND,
        {
            "command": name,
            "options": options,
            "user_id": str(user_id),
            "user_name": str(user),
            "person": who(client.hass, client.people, user_id, str(user)).person,
            "roles": [str(r) for r in role_ids],
            "channel_id": str(interaction.channel_id),
        },
    )
    await interaction.response.send_message(i18n.text(lang, "received", label=f"/{name}"), ephemeral=True)


def _target_message(interaction: nextcord.Interaction, data: dict[str, Any]) -> Any:
    """The message a message-menu command was used on, from the interaction itself."""
    raw = ((data.get("resolved") or {}).get("messages") or {}).get(str(data.get("target_id")))
    if raw is None or interaction.channel is None:
        return None
    try:
        return interaction._state.create_message(channel=interaction.channel, data=raw)  # noqa: SLF001
    except (KeyError, TypeError, ValueError) as err:
        _LOGGER.debug("Target message not read: %s", err)
        return None
