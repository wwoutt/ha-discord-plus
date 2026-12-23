"""Sensors.

- Per linked HA person: when they last did something from Discord (and, with presence on,
  their Discord status).
- Latency of the bot (diagnostic).
- Per Discord server: how many people are in a voice channel, and who.

State: time of the last allowed click, form or control action (``discord_plus_klik`` with
``person``). Attributes: what it was and which Discord account did it. Sensors for people
linked later are added right away; a person whose link is removed keeps their sensor with the
last value (delete it under Settings → Entities if you no longer want it).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import RestoreSensor, SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import EVENT_BUTTON
from .devices import bot_device, guild_device, signal_guilds, signal_update

ATTRS = ("entity_id", "action", "label", "user_name", "channel_id")
PARALLEL_UPDATES = 0
STATUSES = ["online", "idle", "dnd", "offline"]  # best first
MAX_VOICE_NAMES = 50


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    from . import signal_people  # the package imports this platform; avoid a cycle at load

    client = entry.runtime_data
    added: set[str] = set()
    guilds: set[int] = set()

    @callback
    def _add_new() -> None:
        new = sorted({link["person"] for link in client.people.values()} - added)
        added.update(new)
        if new:
            async_add_entities(LastActionSensor(entry.entry_id, person) for person in new)
            if client.presence_enabled:
                async_add_entities(PresenceSensor(entry, person) for person in new)

    @callback
    def _add_guilds() -> None:
        new = [g for g in client.guilds if g.id not in guilds]
        guilds.update(g.id for g in new)
        if new:
            async_add_entities(VoiceSensor(entry, g) for g in new)

    async_add_entities([LatencySensor(entry)])
    _add_new()
    if client.is_ready():
        _add_guilds()
    entry.async_on_unload(async_dispatcher_connect(hass, signal_people(entry.entry_id), _add_new))
    entry.async_on_unload(async_dispatcher_connect(hass, signal_guilds(entry.entry_id), _add_guilds))


class _Pushed(SensorEntity):
    """Updates on the dispatcher signal of the client."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, signal_update(self._entry.entry_id), self._update)
        )

    @callback
    def _update(self) -> None:
        self.async_write_ha_state()


class LatencySensor(SensorEntity):
    """Round trip to Discord's gateway (heartbeat), in milliseconds. Polled every 30 s."""

    _attr_has_entity_name = True
    _attr_translation_key = "latency"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MILLISECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_latency"
        self._attr_device_info = bot_device(entry.entry_id)

    @property
    def native_value(self) -> float | None:
        client = self._entry.runtime_data
        latency = client.latency if client.is_ready() and not client.is_closed() else None
        if latency is None or latency != latency or latency == float("inf"):  # nan / inf
            return None
        return round(latency * 1000, 1)


def voice_people(client: Any, guild: Any) -> dict[str, list[str]]:
    """Voice channel name -> names of the people in it (IDs when the name is unknown)."""
    out: dict[str, list[str]] = {}
    for channel in getattr(guild, "voice_channels", []) + getattr(guild, "stage_channels", []):
        names = []
        for user_id in list(channel.voice_states)[:MAX_VOICE_NAMES]:
            member = guild.get_member(user_id)
            names.append(
                member.display_name if member else client.voice_names.get(user_id, str(user_id))
            )
        if names:
            out[channel.name] = sorted(names, key=str.casefold)
    return out


class VoiceSensor(_Pushed):
    """Number of people in a voice channel of one server; attribute ``channels`` says who."""

    _attr_translation_key = "voice"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: ConfigEntry, guild: Any) -> None:
        super().__init__(entry)
        self._guild_id = guild.id
        self._attr_unique_id = f"{entry.entry_id}_voice_{guild.id}"
        self._attr_device_info = guild_device(entry.entry_id, guild)

    def _people(self) -> dict[str, list[str]]:
        client = self._entry.runtime_data
        guild = client.get_guild(self._guild_id) if client.is_ready() else None
        return voice_people(client, guild) if guild else {}

    @property
    def native_value(self) -> int:
        return sum(len(n) for n in self._people().values())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"channels": self._people()}


def person_status(client: Any, person: str) -> str | None:
    """Best Discord status of the linked accounts of this person; None while unknown."""
    ids = [int(uid) for uid, link in client.people.items() if link["person"] == person]
    found = []
    for guild in client.guilds if client.is_ready() else []:
        for uid in ids:
            if (member := guild.get_member(uid)) is not None:
                found.append(str(member.status))
    found = [s for s in found if s in STATUSES]
    return min(found, key=STATUSES.index) if found else None


class PresenceSensor(_Pushed):
    """Discord status (online, idle, dnd, offline) of a linked HA person. Needs presence on."""

    _attr_translation_key = "presence"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUSES

    def __init__(self, entry: ConfigEntry, person: str) -> None:
        super().__init__(entry)
        self._person = person
        self._attr_unique_id = f"{entry.entry_id}_presence_{person}"
        self._attr_device_info = bot_device(entry.entry_id)
        self._attr_extra_state_attributes = {"person": person}

    async def async_added_to_hass(self) -> None:
        state = self.hass.states.get(self._person)
        self._attr_translation_placeholders = {"person": state.name if state else self._person}
        await super().async_added_to_hass()

    @property
    def native_value(self) -> str | None:
        return person_status(self._entry.runtime_data, self._person)


class LastActionSensor(RestoreSensor):
    """Last Discord action of one HA person."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_has_entity_name = True
    _attr_translation_key = "last_action"
    _attr_should_poll = False

    def __init__(self, entry_id: str, person: str) -> None:
        self._person = person
        self._attr_unique_id = f"{entry_id}_last_action_{person}"
        self._attr_device_info = bot_device(entry_id)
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
