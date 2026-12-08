"""Rights for single Discord users next to roles: a user rule only works for that user."""

from custom_components.discord_plus.entity_rights import (
    EntityFacts,
    applicable_rules,
    may_control,
    normalize_entity_rules,
)
from custom_components.discord_plus.permissions import is_allowed, normalize_rules

SAM = 222222222222222222
ROLE = 333333333333333333
LAMP = EntityFacts("light.hall", "light", "hall", frozenset())
LOCK = EntityFacts("lock.front", "lock", "hall", frozenset())

BUTTONS = {
    str(SAM): {"name": "Sam", "allow": ["pb_*"], "user": True},
    str(ROLE): {"name": "Family", "allow": ["wash_*"]},
}
ENTITIES = {
    str(SAM): {"name": "Sam", "entities": ["lock.front"], "areas": [], "domains": ["light"], "labels": [], "user": True},
}


def test_user_rule_works_for_that_user():
    assert is_allowed(SAM, [], "pb_pause", set(), BUTTONS)
    assert may_control(SAM, [], LAMP, set(), ENTITIES)
    assert may_control(SAM, [], LOCK, set(), ENTITIES)  # ticked one by one: also sensitive


def test_user_rule_and_role_rule_add_up():
    assert is_allowed(SAM, [ROLE], "wash_done", set(), BUTTONS)
    assert is_allowed(SAM, [ROLE], "pb_pause", set(), BUTTONS)


def test_user_rule_does_not_work_for_someone_else():
    assert not is_allowed(444, [], "pb_pause", set(), BUTTONS)
    assert not may_control(444, [], LAMP, set(), ENTITIES)


def test_user_rule_never_acts_as_a_role():
    # Even if the user's ID showed up among someone's role IDs, it is not a role rule.
    assert not is_allowed(444, [SAM], "pb_pause", set(), BUTTONS)
    assert not may_control(444, [SAM], LAMP, set(), ENTITIES)


def test_role_rule_never_acts_as_a_user():
    # A role rule only applies through the role, never through a user ID with the same digits.
    assert not is_allowed(ROLE, [], "wash_done", set(), BUTTONS)


def test_applicable_rules_order_and_kinds():
    rules = list(applicable_rules(BUTTONS, SAM, [ROLE, 999]))
    assert [r["name"] for r in rules] == ["Family", "Sam"]


def test_normalize_keeps_user_flag_only_when_set():
    raw = {
        str(SAM): {"name": "Sam", "allow": ["x"], "user": "yes"},
        str(ROLE): {"name": "Family", "allow": ["y"], "user": False},
    }
    out = normalize_rules(raw)
    assert out[str(SAM)] == {"name": "Sam", "allow": ["x"], "user": True}
    assert "user" not in out[str(ROLE)]
    ent = normalize_entity_rules({str(SAM): {"name": "Sam", "domains": ["light"], "user": 1}})
    assert ent[str(SAM)]["user"] is True


def test_user_without_rights_is_dropped():
    assert normalize_rules({str(SAM): {"name": "Sam", "allow": [], "user": True}}) == {}
    assert normalize_entity_rules({str(SAM): {"name": "Sam", "user": True}}) == {}
