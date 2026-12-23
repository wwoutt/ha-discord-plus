"""Messages that keep themselves up to date: live control panels and status boards.

- A control panel follows its entities: a few seconds after a change, the message shows the new
  state (colour and text), without anyone pressing "Refresh".
- A status board is one message with a template that Home Assistant re-renders when the
  template's entities change (at most every 10 seconds).

Both are kept on disk, so they keep working after a restart. A message that was deleted in
Discord is forgotten (a status board then sends a new one).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import nextcord

from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import TemplateError
from homeassistant.helpers.event import (
    TrackTemplate,
    TrackTemplateResult,
    async_track_state_change_event,
    async_track_template_result,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.template import Template

from .const import MAX_MESSAGE
from .control import build_panel
from .sender import async_send_detail, build_view

_LOGGER = logging.getLogger(__name__)

STORE_LIVE = "discord_plus.live"
MAX_PANELS = 50
MAX_BOARDS = 20
PANEL_DELAY = 3  # seconds: several changes at once give one edit
BOARD_RATE = 10  # seconds between two renders of a status board
SAVE_DELAY = 5


class LiveMessages:
    def __init__(self, hass: HomeAssistant, client: Any) -> None:
        self.hass = hass
        self.client = client
        self._store: Store[dict[str, Any]] = Store(hass, 1, STORE_LIVE)
        self.panels: dict[str, dict[str, Any]] = {}  # "channel/message" -> panel
        self.boards: dict[str, dict[str, Any]] = {}  # board_id -> board
        self._unsubs: dict[str, CALLBACK_TYPE] = {}
        self._pending: set[str] = set()
        self._last: dict[str, str] = {}
        self._tasks: set[asyncio.Task] = set()

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.panels = data.get("panels") or {}
        self.boards = data.get("boards") or {}
        for key in self.panels:
            self._follow_panel(key)
        for board_id in self.boards:
            self._follow_board(board_id)

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs.values():
            unsub()
        self._unsubs.clear()
        for task in self._tasks:
            task.cancel()

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"panels": self.panels, "boards": self.boards}, SAVE_DELAY)

    def _task(self, coro: Any) -> None:
        task = self.hass.async_create_background_task(coro, "discord_plus_live")
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _unfollow(self, key: str) -> None:
        if unsub := self._unsubs.pop(key, None):
            unsub()

    # --- control panels ---------------------------------------------------------------------

    @callback
    def add_panel(self, channel_id: str, message_id: str, header: str, entities: list[str]) -> None:
        key = f"{channel_id}/{message_id}"
        self.panels[key] = {"channel_id": channel_id, "message_id": message_id, "header": header, "entities": entities}
        while len(self.panels) > MAX_PANELS:  # oldest panels stop following
            old = next(iter(self.panels))
            del self.panels[old]
            self._unfollow(f"panel:{old}")
        self._follow_panel(key)
        self._save()

    def _follow_panel(self, key: str) -> None:
        @callback
        def changed(event: Event[EventStateChangedData]) -> None:
            old, new = event.data["old_state"], event.data["new_state"]
            if old is not None and new is not None and old.state == new.state and old.name == new.name:
                return  # only attributes changed: the panel shows states
            if key not in self._pending:
                self._pending.add(key)
                self._task(self._update_panel(key))

        self._unfollow(f"panel:{key}")
        self._unsubs[f"panel:{key}"] = async_track_state_change_event(
            self.hass, self.panels[key]["entities"], changed
        )

    async def _update_panel(self, key: str) -> None:
        await asyncio.sleep(PANEL_DELAY)
        self._pending.discard(key)
        if (panel := self.panels.get(key)) is None:
            return
        client = self.client
        content, buttons = build_panel(
            self.hass, panel["header"], panel["entities"], client.i18n, client.public_lang
        )
        view = build_view(buttons)
        try:
            await client.wait_until_ready()
            await asyncio.wait_for(
                client.http.edit_message(
                    panel["channel_id"], panel["message_id"],
                    content=content, components=view.to_components() if view else [],
                ),
                timeout=30,
            )
        except nextcord.NotFound:
            self.remove_panel(key)
        except (nextcord.HTTPException, asyncio.TimeoutError, OSError) as err:
            _LOGGER.warning("Could not update the control panel %s: %s", key, err)

    @callback
    def remove_panel(self, key: str) -> None:
        self._unfollow(f"panel:{key}")
        if self.panels.pop(key, None) is not None:
            self._save()

    # --- status boards ----------------------------------------------------------------------

    @callback
    def set_board(self, board_id: str, channel_id: str, template: str) -> None:
        old = self.boards.get(board_id) or {}
        if old and old.get("target") != channel_id:  # moved: the old message goes
            if old.get("message_id"):
                self._task(self._delete(old["channel_id"], old["message_id"]))
            old = {}
        if board_id not in self.boards and len(self.boards) >= MAX_BOARDS:
            raise ValueError(f"at most {MAX_BOARDS} status boards")
        # target: what the user gave (a user ID for a DM); channel_id: where the message is.
        self.boards[board_id] = {
            "target": channel_id,
            "channel_id": old.get("channel_id", channel_id),
            "template": template,
            "message_id": old.get("message_id"),
        }
        self._last.pop(board_id, None)
        self._follow_board(board_id)
        self._save()

    @callback
    def remove_board(self, board_id: str, delete_message: bool = True) -> bool:
        self._unfollow(f"board:{board_id}")
        board = self.boards.pop(board_id, None)
        if board is None:
            return False
        self._save()
        if delete_message and board.get("message_id"):
            self._task(self._delete(board["channel_id"], board["message_id"]))
        return True

    def _follow_board(self, board_id: str) -> None:
        board = self.boards[board_id]

        @callback
        def rendered(_event: Event | None, updates: list[TrackTemplateResult]) -> None:
            result = updates[-1].result
            if isinstance(result, TemplateError):
                _LOGGER.warning("Status board %s: template error: %s", board_id, result)
                return
            self._task(self._update_board(board_id, str(result)))

        self._unfollow(f"board:{board_id}")
        info = async_track_template_result(
            self.hass,
            [TrackTemplate(Template(board["template"], self.hass), None, rate_limit=BOARD_RATE)],
            rendered,
        )
        info.async_refresh()
        self._unsubs[f"board:{board_id}"] = info.async_remove

    async def _update_board(self, board_id: str, text: str) -> None:
        text = text.strip()[:MAX_MESSAGE] or "…"
        if (board := self.boards.get(board_id)) is None or self._last.get(board_id) == text:
            return
        self._last[board_id] = text
        client = self.client
        try:
            await client.wait_until_ready()
            if board.get("message_id"):
                try:
                    await asyncio.wait_for(
                        client.http.edit_message(board["channel_id"], board["message_id"], content=text),
                        timeout=30,
                    )
                    return
                except nextcord.NotFound:
                    board["message_id"] = None  # deleted in Discord: send a new one
            sent = await async_send_detail(self.hass, client, [board.get("target") or board["channel_id"]], text)
            if sent and board_id in self.boards:
                board["message_id"] = sent[0].message_id
                board["channel_id"] = sent[0].channel_id
                self._save()
        except Exception as err:  # noqa: BLE001 - a board must never stop the integration
            self._last.pop(board_id, None)
            _LOGGER.warning("Could not update status board %s: %s", board_id, err)

    async def _delete(self, channel_id: str, message_id: str) -> None:
        try:
            await self.client.wait_until_ready()
            await self.client.http.delete_message(channel_id, message_id)
        except (nextcord.HTTPException, OSError) as err:
            _LOGGER.debug("Status board message not deleted: %s", err)
