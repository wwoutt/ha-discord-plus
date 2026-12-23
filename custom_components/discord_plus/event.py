"""One event entity, "Discord activity": every allowed input from Discord as an event.

Event types: button, select, form, control, poll_vote, message, reaction, command. The data is
the same as in the matching ``discord_plus_*`` bus event, so automations can use either one.
Only inputs that passed the rights check reach the bus, so the same holds here.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import EVENT_BUTTON, EVENT_COMMAND, EVENT_MESSAGE, EVENT_POLL, EVENT_REACTION
from .devices import bot_device

PARALLEL_UPDATES = 0

EVENT_TYPES = ["button", "select", "form", "control", "poll_vote", "message", "reaction", "command"]
PRIVATE_ATTRIBUTES = frozenset({"content", "fields", "files", "attachments", "options"})
MAX_VALUE = 255  # longer texts are cut in the entity (the bus event keeps them whole)


def event_type(bus_event: str, data: dict[str, Any]) -> str:
    if bus_event == EVENT_POLL:
        return "poll_vote"
    if bus_event == EVENT_MESSAGE:
        return "message"
    if bus_event == EVENT_REACTION:
        return "reaction"
    if bus_event == EVENT_COMMAND:
        return "command"
    if data.get("entity_id"):
        return "control"
    if data.get("fields"):
        return "form"
    if data.get("values"):
        return "select"
    return "button"


def _short(data: dict[str, Any]) -> dict[str, Any]:
    return {k: (v[:MAX_VALUE] if isinstance(v, str) else v) for k, v in data.items()}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([DiscordActivity(entry.entry_id)])


class DiscordActivity(EventEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "activity"
    _attr_event_types = EVENT_TYPES
    _attr_should_poll = False
    # DM texts, form answers, files and command options stay out of the history database
    # (readable by every HA user there). Automations still get them from the event itself.
    _unrecorded_attributes = PRIVATE_ATTRIBUTES

    def __init__(self, entry_id: str) -> None:
        self._attr_unique_id = f"{entry_id}_activity"
        self._attr_device_info = bot_device(entry_id)

    async def async_added_to_hass(self) -> None:
        for bus_event in (EVENT_BUTTON, EVENT_POLL, EVENT_MESSAGE, EVENT_REACTION, EVENT_COMMAND):
            self.async_on_remove(self.hass.bus.async_listen(bus_event, self._on_event))

    @callback
    def _on_event(self, event: Event) -> None:
        self._trigger_event(event_type(event.event_type, event.data), _short(dict(event.data)))
        self.async_write_ha_state()
