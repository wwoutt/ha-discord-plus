"""Rechten per Discord-rol op entiteiten: wie mag wat bedienen."""

import pytest

from custom_components.discord_plus.entity_rights import (
    EntityFacts,
    action_allowed,
    may_control,
    normalize_entity_rules,
    panel_action,
    parse_control_id,
    control_id,
)

RULES = {
    "555": {"name": "Woonkamer", "entities": [], "areas": ["woonkamer"], "domains": [], "labels": [], "sensitive": False},
    "666": {"name": "Lampen", "entities": ["lock.voordeur"], "areas": [], "domains": ["light"], "labels": [], "sensitive": False},
    "777": {"name": "Alles", "entities": [], "areas": [], "domains": [], "labels": ["discord"], "sensitive": True},
}

LAMP = EntityFacts("light.bank", "light", "woonkamer", frozenset())
LAMP_KEUKEN = EntityFacts("light.keuken", "light", "keuken", frozenset())
SLOT = EntityFacts("lock.voordeur", "lock", "woonkamer", frozenset({"discord"}))
GORDIJN = EntityFacts("cover.gordijn", "cover", "woonkamer", frozenset())
SENSOR = EntityFacts("sensor.temp", "sensor", "woonkamer", frozenset({"discord"}))
KLIMAAT = EntityFacts("climate.cv", "climate", "woonkamer", frozenset())


@pytest.mark.parametrize(
    ("user", "roles", "facts", "expected"),
    [
        (111, [], LAMP, True),  # beheerder
        (111, [], SLOT, True),  # beheerder ook gevoelig
        (111, [], SENSOR, False),  # niet-bedienbaar domein: niemand
        (111, [], KLIMAAT, False),  # klimaat bewust uitgesloten
        (222, [555], LAMP, True),  # ruimte
        (222, [555], LAMP_KEUKEN, False),  # andere ruimte
        (222, [555], GORDIJN, False),  # gevoelig via ruimte: nee zonder vinkje
        (222, [555], SLOT, False),
        (222, [666], LAMP_KEUKEN, True),  # domein
        (222, [666], SLOT, True),  # expliciet gekozen entiteit: ook gevoelig
        (222, [777], SLOT, True),  # label + gevoelig aan
        (222, [777], LAMP, False),  # geen label
        (222, [999], LAMP, False),  # rol zonder regel
        (222, [], LAMP, False),
    ],
)
def test_may_control(user, roles, facts, expected):
    assert may_control(user, roles, facts, {111}, RULES) is expected


def test_action_allowed():
    assert action_allowed("light", "toggle")
    assert action_allowed("light", "status")
    assert action_allowed("scene", "turn_on")
    assert not action_allowed("scene", "turn_off")
    assert not action_allowed("light", "unlock")
    assert not action_allowed("climate", "status")
    assert action_allowed("lock", "unlock")


def test_normalize_entity_rules():
    raw = {
        555: {
            "name": " Woon ",
            "entities": ["light.a", "light.a", "geen_punt", 3, "sensor.x"],
            "areas": ["woonkamer", ""],
            "domains": ["light", "climate"],
            "labels": ["x"],
            "sensitive": 1,
        },
        "abc": {"entities": ["light.a"]},
        "666": {"name": "leeg", "entities": [], "domains": ["climate"]},
        "777": "kapot",
    }
    assert normalize_entity_rules(raw) == {
        "555": {
            "name": "Woon",
            "entities": ["light.a"],
            "areas": ["woonkamer"],
            "domains": ["light"],
            "labels": ["x"],
            "sensitive": True,
        }
    }
    assert normalize_entity_rules(None) == {}


def test_control_id_roundtrip():
    cid = control_id("toggle", "light.bank")
    assert cid == "dp:toggle:light.bank"
    assert parse_control_id(cid) == ("toggle", "light.bank")
    assert parse_control_id("dp:refresh") == ("refresh", None)
    assert parse_control_id("pb_pauzeer") is None
    assert parse_control_id("dp:toggle:geen_punt") is None
    with pytest.raises(ValueError):
        control_id("unlock", "light.bank")  # actie past niet bij domein
    with pytest.raises(ValueError):
        control_id("toggle", "light." + "x" * 100)  # langer dan 100 tekens


@pytest.mark.parametrize(
    ("entity_id", "state", "expected"),
    [
        ("light.a", "on", "toggle"),
        ("scene.a", "scening", "turn_on"),
        ("button.a", "unknown", "press"),
        ("media_player.a", "playing", "media_play_pause"),
        ("cover.a", "open", "toggle"),
        ("lock.a", "locked", "unlock"),
        ("lock.a", "unlocked", "lock"),
    ],
)
def test_panel_action(entity_id, state, expected):
    assert panel_action(entity_id, state) == expected
