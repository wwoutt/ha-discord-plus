"""Onthoudt welke knoppen (custom_id + label) Discord Plus verstuurd heeft, voor het rechtenpaneel."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import STORE_KNOWN_BUTTONS
from .entity_rights import PREFIX

SAVE_DELAY = 10


class KnownButtons:
    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_KNOWN_BUTTONS)
        self.data: dict[str, dict[str, str]] = {}

    async def async_load(self) -> None:
        self.data = await self._store.async_load() or {}

    @callback
    def add(self, buttons: list[dict[str, Any]]) -> None:
        changed = False
        for btn in buttons:
            if btn["custom_id"].startswith(PREFIX):
                continue  # bedieningsknoppen: rechten via entiteiten, niet per knop
            entry = {"label": str(btn.get("label", ""))}
            if self.data.get(btn["custom_id"]) != entry:
                self.data[btn["custom_id"]] = entry
                changed = True
        if changed:
            self._store.async_delay_save(lambda: self.data, SAVE_DELAY)

    def as_list(self) -> list[dict[str, str]]:
        return [{"custom_id": cid, **v} for cid, v in sorted(self.data.items())]
