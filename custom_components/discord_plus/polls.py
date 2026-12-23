"""Votes in polls that Discord Plus sent: event ``discord_plus_poll_vote``, only when allowed.

nextcord 3.1 does not know poll events, so the client reads them from the raw gateway messages
(``on_socket_raw_receive``). Rights work like buttons: per ``custom_id`` of the poll. A vote of
someone without rights stays visible in Discord, but no event is fired.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .activity import fire_denied
from .const import EVENT_POLL
from .layout import poll_answers
from .people import async_link_block, person_of, who
from .permissions import is_allowed

_LOGGER = logging.getLogger(__name__)

# GUILD_MESSAGE_POLLS and DIRECT_MESSAGE_POLLS: not privileged, nothing to turn on.
POLL_INTENTS = (1 << 24) | (1 << 25)
VOTE_EVENTS = {"MESSAGE_POLL_VOTE_ADD": "add", "MESSAGE_POLL_VOTE_REMOVE": "remove"}
STORE_POLLS = "discord_plus.polls"
MAX_POLLS = 200
SAVE_DELAY = 10


class Polls:
    """Polls Discord Plus sent: message ID -> custom_id, answers and end time (kept on disk)."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_POLLS)
        self.data: dict[str, dict[str, Any]] = {}

    async def async_load(self) -> None:
        self.data = await self._store.async_load() or {}
        self._trim()

    def _trim(self) -> None:
        now = time.time()
        for message_id in [m for m, p in self.data.items() if p.get("ends", 0) < now]:
            del self.data[message_id]
        for message_id in list(self.data)[: max(len(self.data) - MAX_POLLS, 0)]:
            del self.data[message_id]

    @callback
    def add(self, message_id: str, poll: dict[str, Any]) -> None:
        self.data[message_id] = {
            "custom_id": poll["custom_id"],
            "question": poll["question"],
            "answers": poll_answers(poll),
            "ends": time.time() + poll["duration"] * 3600 + 60,
        }
        self._trim()
        self._store.async_delay_save(lambda: self.data, SAVE_DELAY)

    def get(self, message_id: str) -> dict[str, Any] | None:
        return self.data.get(message_id)


def parse_vote(raw: str | bytes) -> tuple[str, dict[str, Any]] | None:
    """``("add" | "remove", data)`` for a poll vote in a raw gateway message, else None."""
    if isinstance(raw, bytes):
        return None
    if "MESSAGE_POLL_VOTE_" not in raw:  # cheap check before parsing every gateway message
        return None
    try:
        message = json.loads(raw)
    except ValueError:
        return None
    if (kind := VOTE_EVENTS.get(message.get("t"))) is None or not isinstance(message.get("d"), dict):
        return None
    return kind, message["d"]


async def async_handle_vote(client: Any, kind: str, data: dict[str, Any]) -> None:
    """Check the rights of the voter and fire the event."""
    polls: Polls | None = getattr(client, "polls", None)
    poll = polls.get(str(data.get("message_id"))) if polls else None
    if poll is None:
        return  # not a poll of Discord Plus (or too old)
    try:
        user_id = int(data["user_id"])
    except (KeyError, TypeError, ValueError):
        return
    role_ids: list[int] = []
    if guild_id := data.get("guild_id"):
        role_ids = await client.async_roles_in_guild(int(guild_id), user_id)
    custom_id = poll["custom_id"]
    hass = client.hass
    person = person_of(client.people, user_id)
    block = await async_link_block(hass, client.people, user_id)
    if block is not None or not is_allowed(user_id, role_ids, custom_id, client.allowed, client.rules, person):
        _LOGGER.warning("Discord poll vote '%s' ignored for user ID %s (roles %s)", custom_id, user_id, role_ids)
        fire_denied(hass, "link_rule" if block else "no_access", user_id, str(user_id), custom_id, data.get("channel_id"))
        return
    names = await client.async_user_names([str(user_id)])
    user_name = names.get(str(user_id)) or str(user_id)
    answer_id = str(data.get("answer_id"))
    hass.bus.async_fire(
        EVENT_POLL,
        {
            "custom_id": custom_id,
            "question": poll["question"],
            "answer": poll["answers"].get(answer_id),
            "answer_id": answer_id,
            "vote": kind,
            "user_id": str(user_id),
            "user_name": user_name,
            "person": who(hass, client.people, user_id, user_name).person,
            "roles": [str(r) for r in role_ids],
            "channel_id": str(data.get("channel_id")),
            "message_id": str(data.get("message_id")),
        },
    )
