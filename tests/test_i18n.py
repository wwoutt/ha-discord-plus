"""Vertalingen: taalkeuze, terugval op Engels, placeholders, /ha-lokalisaties en het checkscript."""

import importlib.util
import json
from pathlib import Path

from custom_components.discord_plus.i18n import I18n, load_translations

ROOT = Path(__file__).resolve().parents[1]
TRANSLATIONS = ROOT / "custom_components" / "discord_plus" / "translations"


def _i18n():
    return I18n(load_translations(TRANSLATIONS))


def test_english_and_dutch_are_available():
    assert {"en", "nl"} <= set(_i18n().languages)


def test_bundled_languages():
    expected = {
        "en", "nl", "de", "es", "es-419", "fr", "it", "pt-BR", "pl", "ru", "zh-Hans", "zh-Hant", "ja", "ko",
        "uk", "sv", "da", "nb", "cs", "fi", "tr", "ro", "hu", "el", "bg", "hr", "lt", "vi", "th", "hi", "id",
    }
    assert expected <= set(_i18n().languages)


def test_language_choice():
    i18n = _i18n()
    assert i18n.lang("nl") == "nl"
    assert i18n.lang("en-US") == "en"
    assert i18n.lang("en-GB") == "en"
    assert i18n.lang("xx", "nl") == "nl"  # onbekende taal: volgende kandidaat
    assert i18n.lang("es-419") == "es-419"
    assert i18n.lang("es-MX") == "es"  # zelfde basistaal
    assert i18n.lang("sv-SE") == "sv"
    assert i18n.lang("no") == "nb"  # Discord-code naar bestandsnaam
    assert i18n.lang("zh-TW") == "zh-Hant"
    assert i18n.lang("pt") == "pt-BR"
    assert i18n.lang("zh-CN") == "zh-Hans"  # Discord-code naar bestandsnaam
    assert i18n.lang(None, "") == "en"  # standaard Engels
    assert i18n.lang("xx-YY") == "en"


def test_text_placeholders_and_fallback():
    i18n = I18n({
        "en": {"bot_messages": {"hello": "Hi {name}", "only_en": "English"}},
        "nl": {"bot_messages": {"hello": "Hoi {name}"}},
    })
    assert i18n.text("nl", "hello", name="Jan") == "Hoi Jan"
    assert i18n.text("nl", "only_en") == "English"  # ontbreekt: Engels
    assert i18n.text("nl", "missing") == "missing"  # nergens: de sleutel zelf
    assert i18n.text("en", "hello") == "Hi {name}"  # placeholder niet meegegeven: blijft staan


def test_real_texts():
    i18n = _i18n()
    assert i18n.text("en", "states.on") == "on"
    assert i18n.text("nl", "states.on") == "aan"
    assert i18n.text("en", "actions.toggle") == "Toggle"
    assert "1234" in i18n.text("nl", "no_access_button", user_id="1234")


def test_panel_texts_merge_with_english():
    i18n = I18n({
        "en": {"sidebar_panel": {"save": "Save", "title": "Discord Plus"}},
        "nl": {"sidebar_panel": {"save": "Opslaan"}},
    })
    assert i18n.panel("nl") == {"save": "Opslaan", "title": "Discord Plus"}


def test_slash_localizations():
    i18n = _i18n()
    names = i18n.localizations("slash.option_entity")
    assert names.get("nl") == "entiteit"
    assert names.get("de") == "entität"
    assert names.get("zh-CN") == "实体"  # uit zh-Hans
    assert names.get("zh-TW") == "實體"  # uit zh-Hant
    assert names.get("es-ES") == names.get("es-419") == "entidad"
    assert names.get("hi") == "एंटिटी"  # Devanagari mag van Discord
    assert names.get("no") == "enhet"  # uit nb
    assert "en-US" not in names  # Engels is de standaard, geen lokalisatie nodig
    assert i18n.text("en", "slash.option_entity") == "entity"


def _checker():
    spec = importlib.util.spec_from_file_location("check_translations", ROOT / "scripts" / "check_translations.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_repository_translations_pass_the_check():
    assert _checker().check(ROOT) == []


def test_checker_finds_problems(tmp_path):
    base = tmp_path / "custom_components" / "discord_plus" / "translations"
    base.mkdir(parents=True)
    en = json.loads((TRANSLATIONS / "en.json").read_text())
    (base / "en.json").write_text(json.dumps(en))
    (tmp_path / "custom_components" / "discord_plus" / "strings.json").write_text(json.dumps(en))
    bad = json.loads(json.dumps(en))
    bad["bot_messages"]["received"] = "Ontvangen"  # placeholder {label} weg
    del bad["bot_messages"]["refresh"]  # sleutel ontbreekt
    bad["bot_messages"]["extra"] = "x"  # onbekende sleutel
    bad["bot_messages"]["slash"]["option_entity"] = "Mijn Entiteit"  # hoofdletter + spatie
    (base / "xx.json").write_text(json.dumps(bad))
    errors = "\n".join(_checker().check(tmp_path))
    assert "received" in errors and "refresh" in errors and "extra" in errors and "option_entity" in errors
