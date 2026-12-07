"""Translations for texts Home Assistant itself does not translate.

All texts of a language live in one file, ``translations/<language>.json``:
- the sections Home Assistant uses (config, options, services, exceptions);
- ``bot_messages``: what the bot says in Discord (and the logbook / notification);
- ``sidebar_panel``: the texts of the sidebar panel.

English (``en.json``) is the default and the fallback for missing texts.
Language choice: the Discord language of the user for private replies, the Home
Assistant language for public texts (control panel message, logbook).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

DEFAULT_LANGUAGE = "en"
TRANSLATIONS_DIR = Path(__file__).parent / "translations"
BOT = "bot_messages"
PANEL = "sidebar_panel"
DATA_I18N = f"{DOMAIN}_i18n"

# Discord client languages (https://discord.com/developers/docs/reference#locales).
DISCORD_LOCALES = (
    "id", "da", "de", "en-GB", "en-US", "es-ES", "es-419", "fr", "hr", "it", "lt", "hu",
    "nl", "no", "pl", "pt-BR", "ro", "fi", "sv-SE", "vi", "tr", "cs", "el", "bg", "ru",
    "uk", "hi", "th", "zh-CN", "ja", "zh-TW", "ko",
)
# Discord code -> Home Assistant language code, where they differ.
ALIASES = {"zh-CN": "zh-Hans", "zh-TW": "zh-Hant", "no": "nb"}


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def load_translations(directory: Path = TRANSLATIONS_DIR) -> dict[str, dict[str, Any]]:
    """Read all ``<language>.json`` files (blocking: call in the executor)."""
    data: dict[str, dict[str, Any]] = {}
    for path in sorted(directory.glob("*.json")):
        try:
            data[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            _LOGGER.error("Cannot read translation %s: %s", path.name, err)
    return data


def _lookup(section: Any, key: str) -> Any:
    for part in key.split("."):
        if not isinstance(section, dict):
            return None
        section = section.get(part)
    return section


class I18n:
    def __init__(self, data: dict[str, dict[str, Any]]) -> None:
        self.data = data

    @property
    def languages(self) -> list[str]:
        return sorted(self.data)

    def match(self, code: str | None) -> str | None:
        """Best available language for a Discord or Home Assistant language code."""
        if not code:
            return None
        base = code.split("-")[0]
        for candidate in (code, ALIASES.get(code), base):
            if candidate and candidate in self.data:
                return candidate
        for lang in self.data:
            if lang.split("-")[0] == base:
                return lang
        return None

    def lang(self, *candidates: str | None) -> str:
        """First candidate that has a translation, otherwise English."""
        for code in candidates:
            if lang := self.match(code):
                return lang
        return DEFAULT_LANGUAGE

    def text(self, lang: str, key: str, **values: Any) -> str:
        """Text from ``bot_messages`` (dotted key), English as fallback, placeholders filled in."""
        for language in (lang, DEFAULT_LANGUAGE):
            value = _lookup(self.data.get(language, {}).get(BOT), key)
            if isinstance(value, str):
                return value.format_map(_SafeDict({k: str(v) for k, v in values.items()}))
        return key

    def panel(self, lang: str) -> dict[str, str]:
        """Panel texts: English, overwritten by the chosen language."""
        texts = dict(self.data.get(DEFAULT_LANGUAGE, {}).get(PANEL, {}))
        if lang != DEFAULT_LANGUAGE:
            texts.update(self.data.get(lang, {}).get(PANEL, {}))
        return texts

    def localizations(self, key: str) -> dict[str, str]:
        """Discord ``*_localizations`` for a text: every Discord language we have a file for."""
        out: dict[str, str] = {}
        for locale in DISCORD_LOCALES:
            lang = self.match(locale)
            if lang is None or lang == DEFAULT_LANGUAGE:
                continue
            value = _lookup(self.data[lang].get(BOT), key)
            if isinstance(value, str) and value:
                out[locale] = value
        return out


async def async_get_i18n(hass: HomeAssistant) -> I18n:
    """Translations, read once per Home Assistant run."""
    if (i18n := hass.data.get(DATA_I18N)) is None:
        i18n = I18n(await hass.async_add_executor_job(load_translations, TRANSLATIONS_DIR))
        hass.data[DATA_I18N] = i18n
    return i18n
