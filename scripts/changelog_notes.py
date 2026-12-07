"""Print the CHANGELOG.md section of one version (used for the GitHub release notes).

Usage: python3 scripts/changelog_notes.py 1.7.0
Exits with an error if CHANGELOG.md has no section for that version.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADING = re.compile(r"^## (\d+\.\d+\.\d+)\b")


def sections(text: str) -> dict[str, str]:
    """Map every version in the changelog to the text of its section."""
    found: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in text.splitlines():
        match = HEADING.match(line)
        if match:
            current = found.setdefault(match.group(1), [])
        elif current is not None:
            current.append(line)
    return {version: "\n".join(lines).strip() for version, lines in found.items()}


def latest(text: str) -> str | None:
    """The first (newest) version in the changelog."""
    for line in text.splitlines():
        match = HEADING.match(line)
        if match:
            return match.group(1)
    return None


def main() -> int:
    version = sys.argv[1].removeprefix("v")
    notes = sections((ROOT / "CHANGELOG.md").read_text(encoding="utf-8")).get(version)
    if not notes:
        print(f"CHANGELOG.md has no section '## {version}'", file=sys.stderr)
        return 1
    print(notes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
