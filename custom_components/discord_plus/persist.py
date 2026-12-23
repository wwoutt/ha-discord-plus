"""Small things that survive a restart: open /link requests and messages to delete later."""

from __future__ import annotations

import logging
import time
from typing import Any

import nextcord

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store

_LOGGER = logging.getLogger(__name__)

STORE_LINK_REQUESTS = "discord_plus.link_requests"
STORE_DELETES = "discord_plus.deletes"
STORE_STATUS = "discord_plus.status"
ACTIVITY_TYPES = {
    "playing": nextcord.ActivityType.playing,
    "listening": nextcord.ActivityType.listening,
    "watching": nextcord.ActivityType.watching,
    "competing": nextcord.ActivityType.competing,
}
MAX_DELETES = 1000


class LinkRequests(dict[str, str]):
    """/link requests: Discord user ID -> Discord name, saved on every change."""

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__()
        self._store: Store[dict[str, str]] = Store(hass, 1, STORE_LINK_REQUESTS)

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        super().update({str(k): str(v) for k, v in data.items() if str(k).isdigit()})

    def _save(self) -> None:
        self._store.async_delay_save(lambda: dict(self), 1)

    def __setitem__(self, key: str, value: str) -> None:
        super().__setitem__(key, value)
        self._save()

    def pop(self, key: str, *default: Any) -> Any:  # type: ignore[override]
        had = key in self
        value = super().pop(key, *default)
        if had:
            self._save()
        return value


class PendingDeletes:
    """``delete_after``: messages to delete, also when Home Assistant restarts in between."""

    def __init__(self, hass: HomeAssistant, client: Any) -> None:
        self.hass = hass
        self.client = client
        self._store: Store[list[dict[str, Any]]] = Store(hass, 1, STORE_DELETES)
        self.items: list[dict[str, Any]] = []
        self._timers: list[CALLBACK_TYPE] = []

    async def async_load(self) -> None:
        self.items = [
            i for i in await self._store.async_load() or []
            if isinstance(i, dict) and {"channel_id", "message_id", "at"} <= set(i)
        ]

    def _save(self) -> None:
        self._store.async_delay_save(lambda: list(self.items), 1)

    @callback
    def add(self, channel_id: int, message_id: int, delay: float) -> None:
        item = {"channel_id": str(channel_id), "message_id": str(message_id), "at": time.time() + delay}
        self.items = [*self.items, item][-MAX_DELETES:]
        self._save()
        self._schedule(item)

    @callback
    def resume(self) -> None:
        """After (re)connecting: schedule every waiting delete again (overdue ones at once)."""
        self.stop()
        for item in self.items:
            self._schedule(item)

    @callback
    def stop(self) -> None:
        for cancel in self._timers:
            cancel()
        self._timers = []

    def _schedule(self, item: dict[str, Any]) -> None:
        async def _run(_now: Any) -> None:
            if cancel in self._timers:  # fired: no need to keep it for stop()
                self._timers.remove(cancel)
            await self._delete(item)

        cancel = async_call_later(self.hass, max(0.0, item["at"] - time.time()), _run)
        self._timers.append(cancel)

    async def _delete(self, item: dict[str, Any]) -> None:
        try:
            channel = self.client.get_partial_messageable(int(item["channel_id"]))
            await channel.get_partial_message(int(item["message_id"])).delete()
        except nextcord.NotFound:
            pass  # already gone
        except (nextcord.HTTPException, OSError) as err:
            _LOGGER.debug("Could not delete message %s: %s", item["message_id"], err)
            if time.time() - item["at"] < 86400:
                return  # try again at the next reconnect
        if item in self.items:
            self.items = [i for i in self.items if i is not item]
            self._save()


class BotStatus:
    """What the bot shows under its name (``discord_plus.set_status``), kept over restarts."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_STATUS)
        self.data: dict[str, Any] = {}

    async def async_load(self) -> None:
        self.data = await self._store.async_load() or {}

    async def async_set(self, client: Any, data: dict[str, Any]) -> None:
        self.data = data
        await self._store.async_save(data)
        await self.async_apply(client)

    async def async_apply(self, client: Any) -> None:
        if not client.is_ready():
            return  # applied in on_ready
        text = self.data.get("text") or ""
        kind = self.data.get("type", "custom")
        if not text:
            activity = None
        elif kind in ACTIVITY_TYPES:
            activity = nextcord.Activity(type=ACTIVITY_TYPES[kind], name=text[:128])
        else:
            activity = nextcord.CustomActivity(name=text[:128])
        status = nextcord.Status(self.data.get("status", "online"))
        await client.change_presence(activity=activity, status=status)
