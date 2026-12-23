"""Devices: one for the bot (all entities) and one per Discord server (its voice sensor)."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import DOMAIN


def bot_device(entry_id: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry_id)},
        name="Discord Plus",
        manufacturer="Discord",
        model="Bot",
        entry_type=DeviceEntryType.SERVICE,
    )


def guild_device(entry_id: str, guild: Any) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry_id}_guild_{guild.id}")},
        name=guild.name,
        manufacturer="Discord",
        model="Server",
        entry_type=DeviceEntryType.SERVICE,
        via_device=(DOMAIN, entry_id),
    )


def signal_update(entry_id: str) -> str:
    """Dispatcher signal: connection, voice or presence changed; entities refresh."""
    return f"{DOMAIN}_update_{entry_id}"


def signal_guilds(entry_id: str) -> str:
    """Dispatcher signal: the bot is ready; per-server entities can be added."""
    return f"{DOMAIN}_guilds_{entry_id}"
