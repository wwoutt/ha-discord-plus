"""Pending "are you sure?" questions for unlocking locks and moving covers.

Kept in memory only: a question is valid for one minute, for the person who got it.
"""

from __future__ import annotations

from dataclasses import dataclass
import secrets
import time
from typing import Any

CONFIRM_SECONDS = 60


@dataclass
class Pending:
    """An allowed action that waits for "yes"."""

    user_id: int
    entity_id: str
    action: str
    custom_id: str  # of the original button (or dp:<action>:<entity> for /ha)
    label: str  # label in the event
    channel_id: str | None
    message_id: str | None  # message of the original button (None for /ha)
    panel: Any = None  # control panel message to rebuild afterwards
    expires: float = 0.0
    code: str | None = None  # alarm code from the pop-up (never stored)
    file: Any = None  # (bytes, name) to send with the answer, e.g. a camera snapshot


class Confirmations:
    def __init__(self) -> None:
        self._pending: dict[str, Pending] = {}

    def add(self, pending: Pending) -> str:
        """Store a question; returns the token for its buttons."""
        now = time.monotonic()
        self._pending = {t: p for t, p in self._pending.items() if p.expires > now}
        pending.expires = now + CONFIRM_SECONDS
        token = secrets.token_hex(8)
        self._pending[token] = pending
        return token

    def count(self) -> int:
        """Questions that are still open (for diagnostics)."""
        now = time.monotonic()
        return sum(1 for p in self._pending.values() if p.expires > now)

    def pop(self, token: str, user_id: int) -> Pending | None:
        """The question behind ``token`` if it belongs to this user and has not expired."""
        pending = self._pending.get(token)
        if pending is None or pending.user_id != user_id:
            return None
        del self._pending[token]
        return pending if pending.expires > time.monotonic() else None
