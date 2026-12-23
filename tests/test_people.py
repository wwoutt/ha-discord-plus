"""Links between Discord users and HA people: who did it, link rules, phone, send to a person."""

import asyncio
from datetime import datetime, time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.discord_plus.confirm import Pending
from custom_components.discord_plus.const import EVENT_BUTTON
from custom_components.discord_plus.control import execute_control
from custom_components.discord_plus.i18n import I18n, load_translations
from custom_components.discord_plus.panel import person_preview
from custom_components.discord_plus.people import (
    PHONE_EVENT,
    Who,
    async_link_block,
    async_phone_confirm,
    async_send_people,
    in_quiet_hours,
    normalize_people,
    resolve_targets,
    who,
)
from custom_components.discord_plus.permissions import build_options

I18N = I18n(load_translations())
SAM = "111111111111111111"
KIM = "222222222222222222"
STRANGER = 333333333333333333


def _state(entity_id, state, name, **attrs):
    return SimpleNamespace(entity_id=entity_id, state=state, name=name, attributes=attrs)


def _hass(sam_state="home", kim_state="home", user_active=True):
    states = {
        "person.sam": _state("person.sam", sam_state, "Sam", user_id="ha-user-sam"),
        "person.kim": _state("person.kim", kim_state, "Kim"),
        "zone.home": _state("zone.home", "0", "Home"),
        "zone.work": _state("zone.work", "1", "Work"),
        "lock.door": _state("lock.door", "locked", "Door"),
        "light.hall": _state("light.hall", "off", "Hall"),
    }
    hass = MagicMock()
    hass.states.get.side_effect = states.get
    hass.states.async_all.side_effect = lambda domain=None: [
        s for k, s in states.items() if domain is None or k.startswith(f"{domain}.")
    ]
    hass.services.async_call = AsyncMock()
    hass.services.has_service.return_value = False
    hass.auth.async_get_user = AsyncMock(
        return_value=SimpleNamespace(is_active=user_active) if user_active is not None else None
    )
    hass.config.language = "en"
    return hass


PEOPLE = {SAM: {"person": "person.sam", "home_only": True}, KIM: {"person": "person.kim", "home_only": False}}


def test_normalize_people_keeps_only_safe_links():
    raw = {
        SAM: {
            "person": "person.sam", "home_only": 1, "someone_home": True,
            "zones": ["zone.work", "zone.work", "light.x", ""],
            "quiet_from": "23:00", "quiet_to": "07:00", "phone": "mobile_app_sam",
        },
        KIM: {"person": "person.kim", "quiet_from": "25:00", "quiet_to": "07:00", "phone": "notify.x y"},
        "abc": {"person": "person.sam"},  # not a Discord ID
        "444444444444444444": {"person": "light.hall"},  # not a person
        "555555555555555555": "person.sam",  # not a mapping
    }
    assert normalize_people(raw) == {
        SAM: {
            "person": "person.sam", "home_only": True, "someone_home": True, "zones": ["zone.work"],
            "quiet_from": "23:00", "quiet_to": "07:00", "phone": "mobile_app_sam",
        },
        KIM: {"person": "person.kim", "home_only": False},
    }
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


async def test_home_only_blocks_risky_actions_only():
    away = _hass("not_home")
    assert await async_link_block(away, PEOPLE, int(SAM), "lock.door", "unlock") == ("not_home", {"person": "Sam"})
    assert (await async_link_block(away, PEOPLE, int(SAM), "cover.garage", "open_cover"))[0] == "not_home"
    assert await async_link_block(away, PEOPLE, int(SAM), "lock.door", "lock") is None  # locking is fine
    assert await async_link_block(away, PEOPLE, int(SAM), "light.hall", "toggle") is None
    assert await async_link_block(_hass("home"), PEOPLE, int(SAM), "lock.door", "unlock") is None
    assert await async_link_block(away, PEOPLE, int(KIM), "lock.door", "unlock") is None  # no home_only
    assert await async_link_block(away, PEOPLE, STRANGER, "lock.door", "unlock") is None  # not linked
    # A person that is gone from HA counts as not home.
    gone = {SAM: {"person": "person.gone", "home_only": True}}
    assert await async_link_block(away, gone, int(SAM), "lock.door", "unlock") == (
        "not_home", {"person": "person.gone"},
    )


@pytest.mark.parametrize("active", [False, None])
async def test_disabled_or_deleted_ha_user_blocks_every_click(active):
    hass = _hass(user_active=active)
    expected = ("account_disabled", {"person": "Sam"})
    assert await async_link_block(hass, PEOPLE, int(SAM)) == expected  # a plain button
    assert await async_link_block(hass, PEOPLE, int(SAM), "light.hall", "toggle") == expected
    # Kim's person has no HA user: nothing to check.
    assert await async_link_block(hass, PEOPLE, int(KIM)) is None


async def test_zone_someone_home_and_quiet_hours():
    work = {SAM: {"person": "person.sam", "home_only": False, "zones": ["zone.work"]}}
    assert await async_link_block(_hass("Work"), work, int(SAM), "lock.door", "unlock") == (
        "in_zone", {"person": "Sam", "zone": "Work"},
    )
    assert await async_link_block(_hass("home"), work, int(SAM), "lock.door", "unlock") is None
    home_zone = {SAM: {"person": "person.sam", "home_only": False, "zones": ["zone.home"]}}
    assert (await async_link_block(_hass("home"), home_zone, int(SAM), "lock.door", "unlock"))[0] == "in_zone"

    someone = {SAM: {"person": "person.sam", "home_only": False, "someone_home": True}}
    assert await async_link_block(_hass("Work", "not_home"), someone, int(SAM), "lock.door", "unlock") == (
        "nobody_home", {},
    )
    assert await async_link_block(_hass("Work", "home"), someone, int(SAM), "lock.door", "unlock") is None

    quiet = {SAM: {"person": "person.sam", "home_only": False, "quiet_from": "23:00", "quiet_to": "07:00"}}
    with patch("custom_components.discord_plus.people.dt_util.now", return_value=datetime(2026, 1, 1, 2, 30)):
        assert await async_link_block(_hass(), quiet, int(SAM), "lock.door", "unlock") == (
            "quiet_hours", {"start": "23:00", "end": "07:00"},
        )
    with patch("custom_components.discord_plus.people.dt_util.now", return_value=datetime(2026, 1, 1, 12, 0)):
        assert await async_link_block(_hass(), quiet, int(SAM), "lock.door", "unlock") is None


def test_quiet_hours_window():
    assert in_quiet_hours(time(23, 30), "23:00", "07:00")
    assert in_quiet_hours(time(6, 59), "23:00", "07:00")
    assert not in_quiet_hours(time(7, 0), "23:00", "07:00")
    assert in_quiet_hours(time(13, 0), "12:00", "14:00")
    assert not in_quiet_hours(time(14, 0), "12:00", "14:00")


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
    return SimpleNamespace(hass=hass, i18n=I18N, people=people, public_lang="en")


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


@pytest.mark.parametrize(("answer", "done"), [(True, True), (False, False), (None, False)])
async def test_execute_control_waits_for_the_phone(answer, done):
    hass = _hass()
    people = {SAM: {"person": "person.sam", "home_only": False, "phone": "mobile_app_sam"}}
    with patch("custom_components.discord_plus.control.async_phone_confirm", AsyncMock(return_value=answer)) as ask:
        reply = await execute_control(_client(hass, people), _pending(int(SAM)), "sam#0", [], "en")
    assert ask.await_args.args[1] == "mobile_app_sam"
    assert "Sam" in ask.await_args.args[3]  # the question names who asks
    assert reply.startswith("✅") is done
    assert (hass.services.async_call.await_count == 1) is done
    # Not for actions that do not ask "are you sure?".
    with patch("custom_components.discord_plus.control.async_phone_confirm", AsyncMock()) as ask:
        await execute_control(_client(_hass(), people), _pending(int(SAM), "light.hall", "toggle"), "s", [], "en")
    ask.assert_not_called()


async def test_phone_confirm_listens_for_the_notification_answer():
    hass = _hass()
    hass.loop = asyncio.get_running_loop()
    listeners = []
    hass.bus.async_listen.side_effect = lambda event, cb: listeners.append((event, cb)) or (lambda: None)

    async def press(domain, service, data, blocking=False):
        yes = data["data"]["actions"][0]["action"]
        assert listeners[0][0] == PHONE_EVENT
        listeners[0][1](SimpleNamespace(data={"action": "SOMETHING_ELSE"}))
        listeners[0][1](SimpleNamespace(data={"action": yes}))

    hass.services.async_call = AsyncMock(side_effect=press)
    assert await async_phone_confirm(hass, "mobile_app_sam", "t", "q", "yes", "no") is True
    call = hass.services.async_call.await_args
    assert call.args[:2] == ("notify", "mobile_app_sam") and call.args[2]["message"] == "q"


async def test_phone_confirm_times_out():
    hass = _hass()
    hass.loop = asyncio.get_running_loop()
    hass.bus.async_listen.return_value = lambda: None
    with patch("custom_components.discord_plus.people.PHONE_TIMEOUT", 0.01):
        assert await async_phone_confirm(hass, "mobile_app_sam", "t", "q", "yes", "no") is None


async def test_send_people_falls_back_to_the_phone():
    hass = _hass()
    people = {
        SAM: {"person": "person.sam", "home_only": False, "phone": "mobile_app_sam"},
        KIM: {"person": "person.kim", "home_only": False},
    }
    client = SimpleNamespace(people=people)

    async def send(hass_, client_, targets, message, **kw):
        if targets == [SAM]:
            raise HomeAssistantError("DMs closed")
        return [f"m{t}" for t in targets]

    with patch("custom_components.discord_plus.people.async_send", AsyncMock(side_effect=send)) as dm:
        ids = await async_send_people(hass, client, ["123", "person.sam", "person.kim", "123"], "hi")
    assert ids == ["m123", f"m{KIM}"]
    assert [c.args[2] for c in dm.await_args_list] == [["123"], [SAM], [KIM]]
    phone = hass.services.async_call.await_args
    assert phone.args[:2] == ("notify", "mobile_app_sam") and phone.args[2]["message"] == "hi"

    # Without a phone the error stands; a person without a link fails before anything is sent.
    with patch("custom_components.discord_plus.people.async_send", AsyncMock(side_effect=send)), pytest.raises(HomeAssistantError):
        await async_send_people(hass, SimpleNamespace(people=PEOPLE), ["person.sam"], "hi")
    with patch("custom_components.discord_plus.people.async_send", AsyncMock()) as dm, pytest.raises(ServiceValidationError):
        await async_send_people(hass, client, ["123", "person.nobody"], "hi")
    dm.assert_not_called()


async def test_notify_sends_person_target_to_linked_users():
    from custom_components.discord_plus.notify import DiscordPlusNotificationService

    client = SimpleNamespace(people=PEOPLE)
    service = DiscordPlusNotificationService(MagicMock(), SimpleNamespace(runtime_data=client))
    with patch("custom_components.discord_plus.people.async_send", AsyncMock(return_value=["1"])) as send:
        await service.async_send_message("hi", target=["person.sam"])
    assert send.await_args.args[2] == [SAM]


async def test_person_preview_for_test_as():
    hass = _hass("not_home")
    assert await person_preview(hass, PEOPLE, SAM) == {
        "entity_id": "person.sam", "name": "Sam", "home": False, "home_only": True, "phone": None,
        "block": "not_home",
    }
    assert (await person_preview(_hass(), PEOPLE, SAM))["block"] is None
    assert await person_preview(hass, PEOPLE, str(STRANGER)) is None
