"""Maak custom_components importeerbaar zonder HA-instance."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# HA >= 2026.x vervangt voluptuous door probatio (install_as_voluptuous in
# homeassistant/__init__). Dat moet gebeuren vóór een test `voluptuous` importeert,
# anders is `vol.Invalid` in de tests een andere klasse dan wat de schema's gooien.
import homeassistant  # noqa: E402,F401
