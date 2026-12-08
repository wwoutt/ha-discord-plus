#!/usr/bin/env python3
"""Check the translation files of Discord Plus.

Usage:  python3 scripts/check_translations.py

Compares every ``custom_components/discord_plus/translations/<language>.json``
with ``en.json`` (the source): same keys, same {placeholders}, no empty texts,
and the limits Discord and Home Assistant set. Only uses the Python standard
library, so it also runs without Home Assistant installed (e.g. in GitHub Actions).
Exit code 0 = all good, 1 = problems found (listed on screen).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
LANGUAGE_FILE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,4})?$")
# Discord: ^[-_\p{L}\p{N}\p{sc=Deva}\p{sc=Thai}]{1,32}$ (Devanagari and Thai include vowel signs \w misses)
SLASH_NAME = re.compile(r"^[-_\w\u0900-\u097F\u0E00-\u0E7F]{1,32}$")
# Sections Home Assistant shows in its own interface (parsed as ICU messages there).
HA_SECTIONS = ("title", "config", "options", "services", "exceptions", "issues")
LIMITS = {  # dotted key prefix -> max length (Discord limits)
    "bot_messages.slash.": 100,
    "bot_messages.actions.": 80,
    "bot_messages.refresh": 80,
    "bot_messages.panel_title": 200,
}


def _flatten(data: Any, prefix: str = "") -> dict[str, Any]:
    if not isinstance(data, dict):
        return {prefix: data}
    out: dict[str, Any] = {}
    for key, value in data.items():
        out.update(_flatten(value, f"{prefix}.{key}" if prefix else key))
    return out


def _check_language(name: str, source: dict[str, Any], data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    flat = _flatten(data)
    for key, en_value in source.items():
        if key not in flat:
            errors.append(f"{name}: missing key '{key}' (English: {en_value!r})")
            continue
        value = flat[key]
        if not isinstance(value, str):
            errors.append(f"{name}: '{key}' must be text")
            continue
        if not value.strip():
            errors.append(f"{name}: '{key}' is empty")
        want, got = set(PLACEHOLDER.findall(en_value)), set(PLACEHOLDER.findall(value))
        if want != got:
            errors.append(
                f"{name}: '{key}' must contain exactly the placeholders "
                f"{sorted('{' + p + '}' for p in want)}, found {sorted('{' + p + '}' for p in got)}"
            )
        if key.split(".")[0] in HA_SECTIONS and ("<" in value or ">" in value):
            errors.append(f"{name}: '{key}' may not contain < or > (Home Assistant cannot show it)")
        if key.startswith("bot_messages.slash.option_") and not key.endswith("_description"):
            if value != value.lower() or not SLASH_NAME.match(value):
                errors.append(
                    f"{name}: '{key}' is a Discord option name: lower case, no spaces, "
                    f"at most 32 characters (letters, digits, - or _), found {value!r}"
                )
        for prefix, limit in LIMITS.items():
            if key.startswith(prefix) and len(value) > limit:
                errors.append(f"{name}: '{key}' is longer than {limit} characters")
    for key in flat:
        if key not in source:
            errors.append(f"{name}: unknown key '{key}' (not in en.json; check the spelling)")
    return errors


def check(root: Path) -> list[str]:
    """All problems found in the repository at ``root`` (empty list = OK)."""
    component = root / "custom_components" / "discord_plus"
    folder = component / "translations"
    errors: list[str] = []
    try:
        en = json.loads((folder / "en.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        return [f"en.json: cannot read: {err}"]
    try:
        if json.loads((component / "strings.json").read_text(encoding="utf-8")) != en:
            errors.append("strings.json must be identical to translations/en.json")
    except (OSError, ValueError) as err:
        errors.append(f"strings.json: cannot read: {err}")
    source = _flatten(en)
    for path in sorted(folder.glob("*.json")):
        if path.stem == "en":
            continue
        if not LANGUAGE_FILE.match(path.stem):
            errors.append(f"{path.name}: file name must be a language code, e.g. de.json or pt-BR.json")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as err:
            errors.append(f"{path.name}: not valid JSON: {err}")
            continue
        errors.extend(_check_language(path.name, source, data))
    return errors


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    errors = check(root)
    for error in errors:
        print(f"✗ {error}")
    if errors:
        print(f"\n{len(errors)} problem(s) found.")
        return 1
    languages = sorted(p.stem for p in (root / "custom_components/discord_plus/translations").glob("*.json"))
    print(f"✓ All translations OK: {', '.join(languages)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
