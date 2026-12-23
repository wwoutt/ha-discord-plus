"""Input from Discord besides buttons: DMs to the bot, Assist, reactions, ``ask`` and limits.

- Direct messages to the bot fire ``discord_plus_message`` (rights: ``dm``). With Assist
  switched on in the panel, a linked user allowed ``assist`` talks to the HA voice assistant
  as their own HA user; nothing goes to Assist otherwise.
- Reactions on a message sent with ``reaction_id`` fire ``discord_plus_reaction`` (rights: that
  ``reaction_id``). Reactions on other messages are ignored.
- Messages sent with ``expires`` or ``once`` stop answering after that time or the first click.
- ``discord_plus.ask`` waits for the first allowed click on its message.
- Buttons with ``cooldown`` answer each user at most once per that many seconds.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING, Any

import nextcord

from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .activity import fire_denied
from .const import EVENT_MESSAGE, EVENT_REACTION
from .permissions import is_allowed
from .people import async_link_block, person_of, who

if TYPE_CHECKING:
    from . import DiscordPlusClient

_LOGGER = logging.getLogger(__name__)

STORE_MESSAGES = "discord_plus.messages"
MAX_MESSAGES = 500
SAVE_DELAY = 10
DM_ID = "dm"  # rights for direct messages to the bot
ASSIST_ID = "assist"  # rights for talking to Assist in a DM
MAX_TEXT = 2000
MAX_ATTACHMENTS = 10
MAX_COOLDOWNS = 2000


class MessageInputs:
    """Per sent message: reaction rights, expiry and "only once" (kept on disk)."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_MESSAGES)
        self.data: dict[str, dict[str, Any]] = {}
        self.asks: dict[str, asyncio.Future] = {}  # message ID -> answer of discord_plus.ask
        self._cooldowns: dict[tuple[str, int], float] = {}
        self.conversations: dict[int, str] = {}  # user ID -> Assist conversation ID

    async def async_load(self) -> None:
        self.data = await self._store.async_load() or {}
        now = time.time()
        self.data = {m: v for m, v in self.data.items() if not v.get("expires") or v["expires"] > now - 86400}

    def _save(self) -> None:
        while len(self.data) > MAX_MESSAGES:
            del self.data[next(iter(self.data))]
        self._store.async_delay_save(lambda: self.data, SAVE_DELAY)

    @callback
    def add(
        self, message_id: str, *, reaction_id: str | None, expires: float | None, once: bool, show_choice: bool = False
    ) -> None:
        entry: dict[str, Any] = {}
        if reaction_id:
            entry["reaction_id"] = reaction_id
        if expires:
            entry["expires"] = time.time() + expires
        if once:
            entry["once"] = True
        if show_choice:
            entry["show_choice"] = True
        if entry:
            self.data[message_id] = entry
            self._save()

    def reaction_id(self, message_id: int | str) -> str | None:
        return (self.data.get(str(message_id)) or {}).get("reaction_id")

    def closed(self, message_id: int | str | None) -> str | None:
        """Why a message takes no clicks any more: ``expired``, ``already_answered`` or None."""
        entry = self.data.get(str(message_id)) if message_id is not None else None
        if not entry:
            return None
        if entry.get("used"):
            return "already_answered"
        if entry.get("expires") and entry["expires"] < time.time():
            return "expired"
        return None

    def show_choice(self, message_id: int | str | None) -> bool:
        """``show_choice``: write who chose what under the message."""
        return bool((self.data.get(str(message_id)) or {}).get("show_choice")) if message_id is not None else False

    @callback
    def clicked(self, message_id: int | str | None) -> bool:
        """Mark a message with ``once`` as answered; True if it was one."""
        entry = self.data.get(str(message_id)) if message_id is not None else None
        if not entry or not entry.get("once"):
            return False
        entry["used"] = True
        self._save()
        return True

    def cooldown_left(self, custom_id: str, user_id: int, seconds: float | None) -> int:
        """Seconds this user still has to wait for this button (0: go); starts a new wait."""
        if not seconds:
            return 0
        now = time.monotonic()
        key = (custom_id, user_id)
        if (last := self._cooldowns.get(key)) is not None and now - last < seconds:
            return int(seconds - (now - last)) + 1
        if len(self._cooldowns) > MAX_COOLDOWNS:
            self._cooldowns = {k: v for k, v in self._cooldowns.items() if now - v < 86400}
        self._cooldowns[key] = now
        return 0


async def async_all_roles(client: DiscordPlusClient, user_id: int) -> list[int]:
    """Role IDs of a user in every server (a DM has no roles of its own)."""
    try:
        per_guild = await client.async_member_roles(user_id)
    except (nextcord.HTTPException, OSError) as err:
        _LOGGER.debug("Roles of %s not found: %s", user_id, err)
        return []
    return sorted({r for roles in per_guild.values() for r in roles})


def _attachments(message: Any) -> list[dict[str, Any]]:
    return [
        {"name": a.filename, "url": a.url, "content_type": a.content_type, "size": a.size}
        for a in list(getattr(message, "attachments", None) or [])[:MAX_ATTACHMENTS]
    ]


def message_event(client: DiscordPlusClient, message: Any, roles: list[int], source: str) -> dict[str, Any]:
    author = message.author
    return {
        "source": source,
        "content": str(message.content or "")[:MAX_TEXT],
        "attachments": _attachments(message),
        "user_id": str(author.id),
        "user_name": str(author),
        "person": who(client.hass, client.people, author.id, str(author)).person,
        "roles": [str(r) for r in roles],
        "channel_id": str(message.channel.id),
        "message_id": str(message.id),
    }


async def async_handle_dm(client: DiscordPlusClient, message: nextcord.Message) -> None:
    """A direct message to the bot: event, and Assist when that is switched on for this user."""
    author = message.author
    if author.bot or message.guild is not None:
        return
    hass = client.hass
    roles = await async_all_roles(client, author.id)
    person = person_of(client.people, author.id)
    if await async_link_block(hass, client.people, author.id) or not is_allowed(
        author.id, roles, DM_ID, client.allowed, client.rules, person
    ):
        _LOGGER.debug("DM from ID %s ignored: no rights for '%s'", author.id, DM_ID)
        fire_denied(hass, "no_access", author.id, str(author), DM_ID)
        return
    hass.bus.async_fire(EVENT_MESSAGE, message_event(client, message, roles, "dm"))
    if not client.assist_enabled or not message.content:
        return
    actor = who(hass, client.people, author.id, str(author))
    if actor.ha_user_id is None or not is_allowed(author.id, roles, ASSIST_ID, client.allowed, client.rules, person):
        return
    from homeassistant.components import conversation  # noqa: PLC0415 - only when Assist is used

    lang = client.i18n.lang(getattr(author, "locale", None), client.ha_language)
    try:
        async with message.channel.typing():
            result = await conversation.async_converse(
                hass,
                str(message.content)[:MAX_TEXT],
                client.inputs.conversations.get(author.id),
                Context(user_id=actor.ha_user_id),
                language=hass.config.language,
            )
    except HomeAssistantError as err:
        await message.channel.send(client.i18n.text(lang, "failed", error=str(err))[:MAX_TEXT])
        return
    if result.conversation_id:
        client.inputs.conversations[author.id] = result.conversation_id
    speech = (result.response.speech or {}).get("plain", {}).get("speech") or "…"
    await message.channel.send(str(speech)[:MAX_TEXT])


async def async_handle_reaction(client: DiscordPlusClient, payload: nextcord.RawReactionActionEvent) -> None:
    """A reaction on a message sent with ``reaction_id``: event if this user may."""
    if (reaction_id := client.inputs.reaction_id(payload.message_id)) is None:
        return
    if client.user is not None and payload.user_id == client.user.id:
        return  # the bot's own reactions (``reactions`` option)
    member = payload.member
    if member is not None and member.bot:
        return
    if member is not None:
        roles = [int(r) for r in getattr(member, "_roles", None) or []]
    else:
        roles = await async_all_roles(client, payload.user_id)
    user_name = str(member) if member is not None else str(client.get_user(payload.user_id) or payload.user_id)
    if client.inputs.closed(payload.message_id) or await async_link_block(
        client.hass, client.people, payload.user_id
    ) or not is_allowed(
        payload.user_id, roles, reaction_id, client.allowed, client.rules, person_of(client.people, payload.user_id)
    ):
        _LOGGER.debug("Reaction by ID %s on %s ignored (no rights)", payload.user_id, payload.message_id)
        fire_denied(client.hass, "no_access", payload.user_id, user_name, reaction_id, payload.channel_id)
        return
    client.hass.bus.async_fire(
        EVENT_REACTION,
        {
            "reaction_id": reaction_id,
            "emoji": str(payload.emoji),
            "user_id": str(payload.user_id),
            "user_name": user_name,
            "person": who(client.hass, client.people, payload.user_id, user_name).person,
            "roles": [str(r) for r in roles],
            "channel_id": str(payload.channel_id),
            "message_id": str(payload.message_id),
        },
    )


async def async_ask(client: DiscordPlusClient, message_id: str, timeout: float) -> dict[str, Any]:
    """Wait for the first allowed click (or menu choice) on a sent message."""
    future: asyncio.Future = asyncio.get_running_loop().create_future()
    client.inputs.asks[message_id] = future
    try:
        async with asyncio.timeout(timeout):
            answer = await future
    except TimeoutError:
        return {"answered": False, "message_id": message_id}
    finally:
        client.inputs.asks.pop(message_id, None)
    return {"answered": True, **answer, "answered_at": dt_util.utcnow().isoformat()}


def answer_ask(client: DiscordPlusClient, event: dict[str, Any]) -> bool:
    """Give a click to a waiting ``ask``; True if one was waiting."""
    future = client.inputs.asks.get(str(event.get("message_id")))
    if future is None or future.done():
        return False
    future.set_result(dict(event))
    return True
