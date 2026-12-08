"""Onthoudt welke knoppen (custom_id + label) Discord Plus verstuurd heeft, voor het rechtenpaneel."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import STORE_KNOWN_BUTTONS
from .entity_rights import PREFIX

SAVE_DELAY = 10
MAX_KNOWN = 100  # newest buttons kept for the panel; older ones drop off


class KnownButtons:
    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_KNOWN_BUTTONS)
        self.data: dict[str, dict[str, str]] = {}

    async def async_load(self) -> None:
        self.data = await self._store.async_load() or {}
        self._trim()

    def _trim(self) -> None:
        """Keep only the MAX_KNOWN most recently sent buttons (dicts keep insertion order)."""
        for custom_id in list(self.data)[: max(len(self.data) - MAX_KNOWN, 0)]:
            del self.data[custom_id]

    @callback
    def add(self, buttons: list[dict[str, Any]]) -> None:
        """Remember sent buttons; a resent button moves to the end (most recent)."""
        before = list(self.data.items())
        for btn in buttons:
            if btn["custom_id"].startswith(PREFIX):
                continue  # bedieningsknoppen: rechten via entiteiten, niet per knop
            self.data.pop(btn["custom_id"], None)
            self.data[btn["custom_id"]] = {"label": str(btn.get("label", ""))}
        self._trim()
        if list(self.data.items()) != before:
            self._store.async_delay_save(lambda: self.data, SAVE_DELAY)

    def as_list(self) -> list[dict[str, str]]:
        return [{"custom_id": cid, **v} for cid, v in sorted(self.data.items())]
