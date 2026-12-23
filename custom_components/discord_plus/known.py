"""Onthoudt welke knoppen (custom_id + label, en een eventueel formulier) Discord Plus verstuurd heeft."""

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
            entry: dict[str, Any] = {"label": str(btn.get("label", ""))}
            if btn.get("form"):
                entry["form"] = btn["form"]  # opened when someone clicks this button
            if btn.get("cooldown"):
                entry["cooldown"] = btn["cooldown"]
            self.data[btn["custom_id"]] = entry
        self._trim()
        if list(self.data.items()) != before:
            self._store.async_delay_save(lambda: self.data, SAVE_DELAY)

    def as_list(self) -> list[dict[str, str]]:
        return [{"custom_id": cid, "label": v.get("label", "")} for cid, v in sorted(self.data.items())]

    def label(self, custom_id: str) -> str | None:
        return (self.data.get(custom_id) or {}).get("label")

    def cooldown(self, custom_id: str) -> int | None:
        return (self.data.get(custom_id) or {}).get("cooldown")

    def form(self, custom_id: str) -> dict[str, Any] | None:
        """The pop-up form of a sent button, if it has one."""
        return (self.data.get(custom_id) or {}).get("form")
