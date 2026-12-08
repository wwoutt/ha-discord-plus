"""Links between Discord users and HA people: who did it, home only, send to a person."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant.exceptions import ServiceValidationError

from custom_components.discord_plus.confirm import Pending
from custom_components.discord_plus.const import EVENT_BUTTON
from custom_components.discord_plus.control import execute_control
from custom_components.discord_plus.i18n import I18n, load_translations
from custom_components.discord_plus.panel import person_preview
from custom_components.discord_plus.people import Who, blocked_away, normalize_people, resolve_targets, who
from custom_components.discord_plus.permissions import build_options

I18N = I18n(load_translations())
SAM = "111111111111111111"
KIM = "222222222222222222"
STRANGER = 333333333333333333


def _state(entity_id, state, name, **attrs):
    return SimpleNamespace(entity_id=entity_id, state=state, name=name, attributes=attrs)


def _hass(sam_state="home"):
    states = {
        "person.sam": _state("person.sam", sam_state, "Sam", user_id="ha-user-sam"),
        "person.kim": _state("person.kim", "home", "Kim"),
        "lock.door": _state("lock.door", "locked", "Door"),
        "light.hall": _state("light.hall", "off", "Hall"),
    }
    hass = MagicMock()
    hass.states.get.side_effect = states.get
    hass.services.async_call = AsyncMock()
    hass.config.language = "en"
    return hass


PEOPLE = {SAM: {"person": "person.sam", "home_only": True}, KIM: {"person": "person.kim", "home_only": False}}


def test_normalize_people_keeps_only_safe_links():
    raw = {
        SAM: {"person": "person.sam", "home_only": 1},
        "abc": {"person": "person.sam"},  # not a Discord ID
        KIM: {"person": "light.hall"},  # not a person
        "444444444444444444": {"person": ""},
        "555555555555555555": "person.sam",  # not a mapping
    }
    assert normalize_people(raw) == {SAM: {"person": "person.sam", "home_only": True}}
    assert normalize_people(None) == {}
    assert normalize_people(["x"]) == {}


def test_build_options_stores_people():
    opts = build_options({}, ["1"], {}, None, None, {SAM: {"person": "person.sam"}})
    assert opts["people"] == {SAM: {"person": "person.sam", "home_only": False}}
    # Without people the existing links stay.
    assert build_options(opts, ["1"], {}, None, None)["people"] == opts["people"]


def test_who_uses_person_name_and_ha_user():
    hass = _hass()
    assert who(hass, PEOPLE, int(SAM), "sam#0") == Who("Sam", "person.sam", "ha-user-sam")
    assert who(hass, PEOPLE, int(KIM), "kim#0") == Who("Kim", "person.kim", None)  # person without HA user
    assert who(hass, PEOPLE, STRANGER, "x#0") == Who("x#0", None, None)
    gone = {SAM: {"person": "person.gone", "home_only": False}}
    assert who(hass, gone, int(SAM), "sam#0") == Who("sam#0", "person.gone", None)


def test_blocked_away_only_for_home_only_and_risky_actions():
    away = _hass("not_home")
    assert blocked_away(away, PEOPLE, int(SAM), "lock.door", "unlock") == "Sam"
    assert blocked_away(away, PEOPLE, int(SAM), "cover.garage", "open_cover") == "Sam"
    assert blocked_away(away, PEOPLE, int(SAM), "lock.door", "lock") is None  # locking is always fine
    assert blocked_away(away, PEOPLE, int(SAM), "light.hall", "toggle") is None
    assert blocked_away(_hass("home"), PEOPLE, int(SAM), "lock.door", "unlock") is None
    assert blocked_away(away, PEOPLE, int(KIM), "lock.door", "unlock") is None  # no home_only
    assert blocked_away(away, PEOPLE, STRANGER, "lock.door", "unlock") is None  # not linked
    # A person that is gone from HA counts as not home.
    gone = {SAM: {"person": "person.gone", "home_only": True}}
    assert blocked_away(away, gone, int(SAM), "lock.door", "unlock") == "person.gone"


def test_resolve_targets_replaces_person_by_linked_users():
    people = {**PEOPLE, "999999999999999999": {"person": "person.sam", "home_only": False}}
    assert resolve_targets(people, ["123", "person.sam", "person.kim", KIM]) == [
        "123", SAM, "999999999999999999", KIM,
    ]
    with pytest.raises(ServiceValidationError) as err:
        resolve_targets(people, ["person.nobody"])
    assert err.value.translation_key == "no_linked_user"
    assert err.value.translation_placeholders == {"person": "person.nobody"}


def _client(hass, people=PEOPLE):
    return SimpleNamespace(hass=hass, i18n=I18N, people=people)


def _pending(user_id, entity_id="lock.door", action="unlock"):
    return Pending(user_id, entity_id, action, f"dp:{action}:{entity_id}", "Unlock", "1", "2")


async def test_execute_control_runs_as_person_and_adds_person_to_event():
    hass = _hass()
    reply = await execute_control(_client(hass), _pending(int(SAM)), "sam#0", [5], "en")
    assert reply.startswith("✅")
    call = hass.services.async_call.await_args
    assert call.kwargs["context"].user_id == "ha-user-sam"
    fired = {c.args[0]: c for c in hass.bus.async_fire.call_args_list}
    assert "Sam" in fired["logbook_entry"].args[1]["name"]
    event = fired[EVENT_BUTTON].args[1]
    assert event["person"] == "person.sam" and event["user_name"] == "sam#0"


async def test_execute_control_unlinked_user_has_no_person():
    hass = _hass()
    await execute_control(_client(hass), _pending(STRANGER, "light.hall", "toggle"), "x#0", [], "en")
    assert hass.services.async_call.await_args.kwargs["context"].user_id is None
    fired = {c.args[0]: c for c in hass.bus.async_fire.call_args_list}
    assert fired[EVENT_BUTTON].args[1]["person"] is None
    assert "x#0" in fired["logbook_entry"].args[1]["name"]


async def test_execute_control_blocks_unlock_while_away():
    hass = _hass("not_home")
    reply = await execute_control(_client(hass), _pending(int(SAM)), "sam#0", [], "en")
    assert "Sam" in reply and "home" in reply
    hass.services.async_call.assert_not_called()
    hass.bus.async_fire.assert_not_called()


async def test_notify_sends_person_target_to_linked_users():
    from custom_components.discord_plus.notify import DiscordPlusNotificationService

    client = SimpleNamespace(people=PEOPLE)
    service = DiscordPlusNotificationService(MagicMock(), SimpleNamespace(runtime_data=client))
    with patch("custom_components.discord_plus.notify.async_send", AsyncMock()) as send:
        await service.async_send_message("hi", target=["person.sam"])
    assert send.await_args.args[2] == [SAM]


def test_person_preview_for_test_as():
    hass = _hass("not_home")
    assert person_preview(hass, PEOPLE, SAM) == {
        "entity_id": "person.sam", "name": "Sam", "home": False, "home_only": True,
    }
    assert person_preview(hass, PEOPLE, str(STRANGER)) is None
