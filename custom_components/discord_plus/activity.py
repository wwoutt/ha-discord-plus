"""Activity log, refused attempts and a rate limit.

- ``discord_plus_denied`` fires for every refused attempt (no rights, link rules, rate limit,
  time window, channel), so an automation can warn the admins.
- The activity log keeps the newest 200 allowed actions and refusals for the panel and the daily
  summary. It holds who, what and where, never message texts or form answers.
- The rate limit stops one Discord user from trying many things quickly (guessing, spamming).
"""

from __future__ import annotations

from collections import deque
import time
from typing import Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import EVENT_BUTTON, EVENT_COMMAND, EVENT_DENIED, EVENT_MESSAGE, EVENT_POLL, EVENT_REACTION

STORE_ACTIVITY = "discord_plus.activity"
MAX_ITEMS = 200
SAVE_DELAY = 30
RATE_WINDOW = 30.0  # seconds
RATE_MAX = 20  # inputs per user per window
KINDS = {
    EVENT_BUTTON: "click",
    EVENT_POLL: "poll_vote",
    EVENT_MESSAGE: "message",
    EVENT_REACTION: "reaction",
    EVENT_COMMAND: "command",
    EVENT_DENIED: "denied",
}


def fire_denied(
    hass: HomeAssistant,
    reason: str,
    user_id: int | str,
    user_name: str,
    what: str,
    channel_id: int | str | None = None,
) -> None:
    """A refused attempt: ``reason`` is no_access, link_rule, rate_limit or closed."""
    hass.bus.async_fire(
        EVENT_DENIED,
        {
            "reason": reason,
            "what": what,
            "user_id": str(user_id),
            "user_name": user_name,
            "channel_id": str(channel_id) if channel_id is not None else None,
        },
    )


def _what(event_type: str, data: dict[str, Any]) -> str:
    if event_type == EVENT_BUTTON:
        if data.get("entity_id"):
            return f"{data.get('action')} {data['entity_id']}"
        return str(data.get("label") or data.get("custom_id"))
    if event_type == EVENT_POLL:
        return f"{data.get('question')}: {data.get('answer')}"
    if event_type == EVENT_MESSAGE:
        return str(data.get("source"))
    if event_type == EVENT_REACTION:
        return f"{data.get('emoji')} {data.get('reaction_id')}"
    if event_type == EVENT_COMMAND:
        return f"/{data.get('command')}"
    return f"{data.get('reason')}: {data.get('what')}"


class Activity:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[list[dict[str, Any]]] = Store(hass, 1, STORE_ACTIVITY)
        self.items: deque[dict[str, Any]] = deque(maxlen=MAX_ITEMS)
        self._hits: dict[int, deque[float]] = {}
        self._reported: dict[int, float] = {}  # user ID -> when their rate limit was last reported
        self._unsubs: list[Any] = []

    async def async_load(self) -> None:
        self.items.extend(await self._store.async_load() or [])
        self._unsubs = [self.hass.bus.async_listen(e, self._on_event) for e in KINDS]

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs = []

    @callback
    def _on_event(self, event: Event) -> None:
        data = event.data
        self.items.append(
            {
                "time": dt_util.utcnow().isoformat(),
                "kind": KINDS[event.event_type],
                "what": _what(event.event_type, data)[:120],
                "user": str(data.get("user_name") or data.get("user_id") or ""),
                "person": data.get("person"),
                "channel_id": data.get("channel_id"),
            }
        )
        self._store.async_delay_save(lambda: list(self.items), SAVE_DELAY)

    def since(self, hours: float) -> list[dict[str, Any]]:
        start = dt_util.utcnow().timestamp() - hours * 3600
        out = []
        for item in self.items:
            when = dt_util.parse_datetime(item["time"])
            if when is not None and when.timestamp() >= start:
                out.append(item)
        return out

    def limited(self, user_id: int) -> bool:
        """Count one input; True when this user did too many in the last 30 seconds."""
        now = time.monotonic()
        hits = self._hits.setdefault(user_id, deque())
        while hits and now - hits[0] > RATE_WINDOW:
            hits.popleft()
        if len(hits) >= RATE_MAX:
            return True
        hits.append(now)
        if len(self._hits) > 1000:
            self._hits = {u: h for u, h in self._hits.items() if h and now - h[-1] <= RATE_WINDOW}
        return False

    def report(self, user_id: int) -> bool:
        """True at most once per 30 seconds per limited user: one refusal event, not one per try
        (so a spammer cannot push older entries out of the log or flood automations)."""
        now = time.monotonic()
        if now - self._reported.get(user_id, -RATE_WINDOW) < RATE_WINDOW:
            return False
        if len(self._reported) > 1000:
            self._reported = {u: t for u, t in self._reported.items() if now - t < RATE_WINDOW}
        self._reported[user_id] = now
        return True


def summary_text(i18n: Any, lang: str, items: list[dict[str, Any]], hours: int) -> str:
    """Text for the summary DM: counts per kind and the last refused attempts."""
    counts = {kind: 0 for kind in KINDS.values()}
    for item in items:
        counts[item["kind"]] = counts.get(item["kind"], 0) + 1
    lines = [
        i18n.text(lang, "summary_title", hours=hours),
        i18n.text(
            lang,
            "summary_counts",
            clicks=counts["click"],
            messages=counts["message"],
            reactions=counts["reaction"],
            commands=counts["command"],
            votes=counts["poll_vote"],
            denied=counts["denied"],
        ),
    ]
    denied = [i for i in items if i["kind"] == "denied"][-10:]
    if denied:
        lines.append(i18n.text(lang, "summary_denied"))
        lines += [f"- {i['user']}: {i['what']}" for i in denied]
    return "\n".join(lines)[:2000]
