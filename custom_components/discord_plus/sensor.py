"""One sensor per linked HA person: when they last did something from Discord.

State: time of the last allowed click, form or control action (``discord_plus_klik`` with
``person``). Attributes: what it was and which Discord account did it. Sensors for people
linked later are added right away; a person whose link is removed keeps their sensor with the
last value (delete it under Settings → Entities if you no longer want it).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import RestoreSensor, SensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import EVENT_BUTTON

ATTRS = ("entity_id", "action", "label", "user_name", "channel_id")


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    from . import signal_people  # the package imports this platform; avoid a cycle at load

    client = entry.runtime_data
    added: set[str] = set()

    @callback
    def _add_new() -> None:
        new = sorted({link["person"] for link in client.people.values()} - added)
        added.update(new)
        if new:
            async_add_entities(LastActionSensor(entry.entry_id, person) for person in new)

    _add_new()
    entry.async_on_unload(async_dispatcher_connect(hass, signal_people(entry.entry_id), _add_new))


class LastActionSensor(RestoreSensor):
    """Last Discord action of one HA person."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_has_entity_name = True
    _attr_translation_key = "last_action"
    _attr_should_poll = False

    def __init__(self, entry_id: str, person: str) -> None:
        self._person = person
        self._attr_unique_id = f"{entry_id}_last_action_{person}"
        self._attr_extra_state_attributes: dict[str, Any] = {"person": person}

    async def async_added_to_hass(self) -> None:
        state = self.hass.states.get(self._person)
        self._attr_translation_placeholders = {"person": state.name if state else self._person}
        await super().async_added_to_hass()
        if (last := await self.async_get_last_sensor_data()) is not None and isinstance(
            last.native_value, datetime
        ):
            self._attr_native_value = last.native_value
        if (old := await self.async_get_last_state()) is not None:
            self._attr_extra_state_attributes.update(
                {k: old.attributes[k] for k in ATTRS if k in old.attributes}
            )
        self.async_on_remove(self.hass.bus.async_listen(EVENT_BUTTON, self._on_event))

    @callback
    def _on_event(self, event: Event) -> None:
        if event.data.get("person") != self._person:
            return
        self._attr_native_value = dt_util.utcnow()
        self._attr_extra_state_attributes = {
            "person": self._person,
            **{k: event.data.get(k) for k in ATTRS},
        }
        self.async_write_ha_state()
