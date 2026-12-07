"""The changelog must describe the version in manifest.json (it becomes the release notes)."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _module():
    spec = importlib.util.spec_from_file_location("changelog_notes", ROOT / "scripts" / "changelog_notes.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_changelog_matches_manifest_version():
    module = _module()
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    version = json.loads((ROOT / "custom_components/discord_plus/manifest.json").read_text())["version"]
    assert module.latest(text) == version, "add a CHANGELOG.md section for the new version"
    assert module.sections(text)[version]


def test_sections_are_split_per_version():
    module = _module()
    text = "# Changelog\n\n## 2.0.0 - x\n\nnew\n\n## 1.0.0 - y\n\nold\n"
    assert module.sections(text) == {"2.0.0": "new", "1.0.0": "old"}
    assert module.latest(text) == "2.0.0"
