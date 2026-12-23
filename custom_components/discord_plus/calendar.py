"""Calendar "Discord events": the scheduled events of the Discord servers of the bot.

Read with REST (no extra intent), at most every 5 minutes. Read only: events are made in Discord.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
import time
from typing import Any

import nextcord

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .devices import bot_device

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0
SCAN_INTERVAL = timedelta(minutes=15)
CACHE_SECONDS = 300
DEFAULT_LENGTH = timedelta(hours=1)  # Discord events without an end


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([DiscordEvents(entry)])


def to_calendar_event(event: Any) -> CalendarEvent:
    start = dt_util.as_utc(event.start_time)
    end = dt_util.as_utc(event.end_time) if event.end_time else start + DEFAULT_LENGTH
    location = getattr(getattr(event, "metadata", None), "location", None)
    if not location and event.channel is not None:
        location = f"#{event.channel.name}"
    return CalendarEvent(
        start=start,
        end=end,
        summary=event.name,
        description=event.description or None,
        location=location or (event.guild.name if event.guild else None),
        uid=str(event.id),
    )


class DiscordEvents(CalendarEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "events"

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_events"
        self._attr_device_info = bot_device(entry.entry_id)
        self._cache: tuple[float, list[CalendarEvent]] | None = None

    async def _events(self) -> list[CalendarEvent]:
        if self._cache and time.monotonic() - self._cache[0] < CACHE_SECONDS:
            return self._cache[1]
        client = self._entry.runtime_data
        if not client.is_ready():
            return self._cache[1] if self._cache else []
        events: list[CalendarEvent] = []
        try:
            for guild in client.guilds:
                async for event in guild.fetch_scheduled_events():
                    events.append(to_calendar_event(event))
        except (nextcord.HTTPException, OSError) as err:
            _LOGGER.debug("Cannot read Discord events: %s", err)
            return self._cache[1] if self._cache else []
        events.sort(key=lambda e: e.start)
        self._cache = (time.monotonic(), events)
        return events

    @property
    def event(self) -> CalendarEvent | None:
        now = dt_util.utcnow()
        for event in self._cache[1] if self._cache else []:
            if event.end > now:
                return event
        return None

    async def async_update(self) -> None:
        await self._events()

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        return [e for e in await self._events() if e.end > start_date and e.start < end_date]
