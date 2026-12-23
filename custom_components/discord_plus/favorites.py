"""Favourite entities per Discord user, for ``/ha`` without an entity (kept on disk)."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

STORE_FAVORITES = "discord_plus.favorites"
MAX_FAVORITES = 24  # one control panel
MAX_USERS = 500
SAVE_DELAY = 5


class Favorites:
    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_FAVORITES)
        self.data: dict[str, list[str]] = {}

    async def async_load(self) -> None:
        self.data = await self._store.async_load() or {}

    def get(self, user_id: int) -> list[str]:
        return list(self.data.get(str(user_id), []))

    @callback
    def toggle(self, user_id: int, entity_id: str) -> bool | None:
        """Add or remove; True = added, False = removed, None = full."""
        items = self.data.setdefault(str(user_id), [])
        if entity_id in items:
            items.remove(entity_id)
            added: bool | None = False
        elif len(items) >= MAX_FAVORITES:
            return None
        else:
            items.append(entity_id)
            added = True
        if not items:
            del self.data[str(user_id)]
        while len(self.data) > MAX_USERS:
            del self.data[next(iter(self.data))]
        self._store.async_delay_save(lambda: self.data, SAVE_DELAY)
        return added
