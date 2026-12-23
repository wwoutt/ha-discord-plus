"""Limits on rules (time, days, end date, channels), refused attempts and the rate limit, the
activity log and summary, saved /link requests and deletes, bot status, entities, device
triggers, the panel payloads, ``show_choice`` and the blueprints."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import nextcord
import pytest
import yaml

from custom_components.discord_plus import DiscordPlusClient, _intents
from custom_components.discord_plus.activity import Activity, fire_denied, summary_text
from custom_components.discord_plus.calendar import to_calendar_event
from custom_components.discord_plus.device_trigger import ID_FIELD, TRIGGERS, async_get_triggers
from custom_components.discord_plus.entity_rights import (
    ANY_CHANNEL,
    CURRENT_CHANNELS,
    normalize_limits,
    rule_active,
    set_channels,
    with_limits,
)
from custom_components.discord_plus.i18n import I18n, load_translations
from custom_components.discord_plus.inputs import MessageInputs
from custom_components.discord_plus.panel import channels_payload, rights_preview, security_payload
from custom_components.discord_plus.permissions import is_allowed, normalize_rules
from custom_components.discord_plus.persist import BotStatus, LinkRequests, PendingDeletes
from custom_components.discord_plus.sender import _entity_button
from custom_components.discord_plus.sensor import person_status, voice_people

I18N = I18n(load_translations())
ROOT = Path(__file__).resolve().parents[1]
ADMIN = 111111111111111111
USER = 222222222222222222
ROLE = "333333333333333333"
CHANNEL = "444444444444444444"
OTHER = "555555555555555555"


def _at(hour, minute=0, weekday=1):
    """A local time on a Monday (weekday 1) of a fixed week."""
    return datetime(2026, 1, 4 + weekday, hour, minute, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _reset_channels():
    token = CURRENT_CHANNELS.set(None)
    yield
    CURRENT_CHANNELS.reset(token)


def _active(limits, when=None, channels=None):
    if channels is not None:
        CURRENT_CHANNELS.set(channels)
    with patch("custom_components.discord_plus.entity_rights.dt_util.now", return_value=when or _at(12)):
        return rule_active({"limits": limits})


# ---------- limits ----------

def test_rule_without_limits_is_always_active():
    assert rule_active({}) and rule_active({"limits": {}})


def test_time_window_and_overnight_window():
    day = {"from": "08:00", "to": "17:00"}
    assert _active(day, _at(8)) and _active(day, _at(16, 59))
    assert not _active(day, _at(17)) and not _active(day, _at(7, 59))
    night = {"from": "22:00", "to": "06:00"}
    assert _active(night, _at(23)) and _active(night, _at(5))
    assert not _active(night, _at(12))


def test_days_and_end_date():
    assert _active({"days": [1, 2]}, _at(12, weekday=1))
    assert not _active({"days": [1, 2]}, _at(12, weekday=3))
    assert _active({"until": _at(13).isoformat()}, _at(12))
    assert not _active({"until": _at(12).isoformat()}, _at(12))


def test_channel_limit_fails_safe_and_allows_threads_and_test():
    limit = {"channels": [CHANNEL]}
    assert not _active(limit)  # no channel known: not allowed
    assert _active(limit, channels=frozenset({CHANNEL}))
    assert not _active(limit, channels=frozenset({OTHER}))
    set_channels(OTHER, CHANNEL)  # a thread (OTHER) in an allowed channel
    assert _active(limit)
    assert _active(limit, channels=ANY_CHANNEL)  # the panel's "Test as"


def test_normalize_limits_keeps_only_valid_parts():
    raw = {
        ROLE: {"from": "8:00", "to": "17:00", "days": [1, 7, 9, "x"], "until": "nonsense", "channels": [CHANNEL, "abc"]},
        "person.sam": {"from": "08:00", "to": "17:00", "days": [1, 2, 3, 4, 5, 6, 7]},
        "not a key": {"from": "08:00", "to": "09:00"},
        "666666666666666666": {"from": "08:00", "to": "08:00"},
    }
    out = normalize_limits(raw)
    assert out[ROLE] == {"days": [1, 7], "channels": [CHANNEL]}  # bad time and date dropped
    assert out["person.sam"] == {"from": "08:00", "to": "17:00"}  # all 7 days = no limit
    assert "not a key" not in out and "666666666666666666" not in out


def test_limits_apply_to_button_rights():
    rules = with_limits(normalize_rules({ROLE: {"allow": ["pb_*"]}}), {ROLE: {"channels": [CHANNEL]}})
    CURRENT_CHANNELS.set(frozenset({CHANNEL}))
    assert is_allowed(USER, [int(ROLE)], "pb_open", set(), rules)
    CURRENT_CHANNELS.set(frozenset({OTHER}))
    assert not is_allowed(USER, [int(ROLE)], "pb_open", set(), rules)
    assert is_allowed(ADMIN, [], "pb_open", {ADMIN}, rules)  # admins are never limited


# ---------- refused attempts, rate limit, activity ----------

def _activity():
    with patch("custom_components.discord_plus.activity.Store"):
        return Activity(MagicMock())


def test_fire_denied_event():
    hass = MagicMock()
    fire_denied(hass, "no_access", USER, "sam", "pb_open", 42)
    name, data = hass.bus.async_fire.call_args.args
    assert name == "discord_plus_denied"
    assert data == {"reason": "no_access", "what": "pb_open", "user_id": str(USER), "user_name": "sam", "channel_id": "42"}


def test_rate_limit_per_user():
    act = _activity()
    assert not any(act.limited(USER) for _ in range(20))
    assert act.limited(USER)
    assert not act.limited(ADMIN)  # per user


def test_activity_log_and_summary():
    act = _activity()
    for name, data in [
        ("discord_plus_klik", {"custom_id": "pb", "label": "Open", "user_name": "sam"}),
        ("discord_plus_klik", {"entity_id": "lock.door", "action": "unlock", "user_name": "sam"}),
        ("discord_plus_denied", {"reason": "no_access", "what": "pb_x", "user_name": "eve"}),
    ]:
        act._on_event(SimpleNamespace(event_type=name, data=data))
    assert [i["kind"] for i in act.items] == ["click", "click", "denied"]
    assert act.items[1]["what"] == "unlock lock.door"
    text = summary_text(I18N, "en", act.since(24), 24)
    assert "24 hours" in text and "2 clicks" in text and "1 refused" in text and "eve: no_access: pb_x" in text


@pytest.mark.asyncio
async def test_interaction_over_rate_limit_is_refused():
    hass = MagicMock()
    hass.config.language = "en"
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass, client.allowed, client.i18n = hass, {ADMIN}, I18N
    client.activity = MagicMock(limited=MagicMock(return_value=True))
    inter = SimpleNamespace(
        type=nextcord.InteractionType.component, data={"custom_id": "pb"}, channel_id=42, locale="en-US",
        user=SimpleNamespace(id=USER, __str__=lambda s: "sam"), response=SimpleNamespace(send_message=AsyncMock()),
    )
    await DiscordPlusClient.on_interaction(client, inter)
    assert hass.bus.async_fire.call_args.args[1]["reason"] == "rate_limit"
    assert "Too many" in inter.response.send_message.await_args.args[0]


# ---------- saved things ----------

def test_link_requests_save_on_change():
    with patch("custom_components.discord_plus.persist.Store") as store:
        req = LinkRequests(MagicMock())
    req[str(USER)] = "sam"
    req.pop("unknown", None)
    req.pop(str(USER), None)
    assert store.return_value.async_delay_save.call_count == 2 and not req


@pytest.mark.asyncio
async def test_pending_deletes_survive_and_delete():
    client = MagicMock()
    message = MagicMock(delete=AsyncMock())
    client.get_partial_messageable.return_value.get_partial_message.return_value = message
    with patch("custom_components.discord_plus.persist.Store"), patch(
        "custom_components.discord_plus.persist.async_call_later"
    ) as later:
        deletes = PendingDeletes(MagicMock(), client)
        deletes.add(1, 2, 60)
        assert deletes.items[0]["message_id"] == "2" and 59 < later.call_args.args[1] <= 60
        await deletes._delete(deletes.items[0])
    message.delete.assert_awaited_once()
    assert deletes.items == []


@pytest.mark.asyncio
async def test_bot_status_activity_types():
    client = MagicMock(change_presence=AsyncMock())
    client.is_ready.return_value = True
    with patch("custom_components.discord_plus.persist.Store") as store:
        store.return_value.async_save = AsyncMock()
        status = BotStatus(MagicMock())
    await status.async_set(client, {"text": "the house", "type": "watching", "status": "dnd"})
    kwargs = client.change_presence.await_args.kwargs
    assert kwargs["activity"].type == nextcord.ActivityType.watching and kwargs["status"] == nextcord.Status.dnd
    await status.async_set(client, {"text": "", "type": "custom", "status": "online"})
    assert client.change_presence.await_args.kwargs["activity"] is None


def test_intents_presence_only_when_asked():
    assert not _intents().presences and not _intents().members and _intents().voice_states
    assert _intents(True).presences and _intents(True).members


# ---------- entities and triggers ----------

def test_calendar_event_without_end_and_with_channel():
    start = datetime(2026, 2, 1, 20, tzinfo=timezone.utc)
    event = SimpleNamespace(
        id=9, name="Movie night", description="", start_time=start, end_time=None,
        metadata=SimpleNamespace(location=None), channel=SimpleNamespace(name="cinema"), guild=SimpleNamespace(name="Home"),
    )
    ce = to_calendar_event(event)
    assert ce.summary == "Movie night" and ce.end == start + timedelta(hours=1) and ce.location == "#cinema"


def test_voice_people_and_presence():
    member = SimpleNamespace(display_name="Sam", status=nextcord.Status.idle)
    guild = SimpleNamespace(
        voice_channels=[SimpleNamespace(name="Gaming", voice_states={USER: 1, ADMIN: 1}), SimpleNamespace(name="Empty", voice_states={})],
        stage_channels=[],
        get_member=lambda uid: member if uid == USER else None,
    )
    client = SimpleNamespace(voice_names={ADMIN: "Alex"}, guilds=[guild], is_ready=lambda: True,
                             people={str(USER): {"person": "person.sam"}})
    assert voice_people(client, guild) == {"Gaming": ["Alex", "Sam"]}
    assert person_status(client, "person.sam") == "idle"
    assert person_status(client, "person.nobody") is None


@pytest.mark.asyncio
async def test_device_triggers_only_for_the_bot_device():
    hass = MagicMock()
    registry = MagicMock()
    registry.async_get.side_effect = lambda device_id: {
        "bot": SimpleNamespace(identifiers={("discord_plus", "entry1")}),
        "guild": SimpleNamespace(identifiers={("discord_plus", "entry1_guild_5")}),
    }.get(device_id)
    with patch("custom_components.discord_plus.device_trigger.dr.async_get", return_value=registry):
        assert {t["type"] for t in await async_get_triggers(hass, "bot")} == set(TRIGGERS)
        assert await async_get_triggers(hass, "guild") == []
    assert set(ID_FIELD) <= set(TRIGGERS)


# ---------- panel ----------

def _guild(gid, name, mfa, verification):
    return SimpleNamespace(id=gid, name=name, mfa_level=mfa, verification_level=SimpleNamespace(value=verification),
                           channels=[nextcord.TextChannel.__new__(nextcord.TextChannel)])


def test_security_payload():
    client = SimpleNamespace(
        bot_public=False, allowed={ADMIN}, assist_enabled=True,
        guilds=[_guild(5, "Home", 1, 1)],
        rules={ROLE: {"name": "Family", "allow": ["*"]}, "5": {"name": "@everyone", "allow": ["pb"]}},
        entity_rules={ROLE: {"name": "Family", "entities": ["lock.door"], "sensitive": False}},
        people={str(USER): {"person": "person.sam", "pin_hash": "x"}},
    )
    sec = security_payload(client)
    assert sec["guilds"] == [{"name": "Home", "mfa": 1, "verification": 1}]
    assert sec["all_buttons_rules"] == ["Family"] and sec["sensitive_rules"] == ["Family"]
    assert sec["everyone_rules"] == ["5"] and sec["pins"] == 1 and sec["assist"] is True


def test_channels_payload_skips_unknown_types():
    channel = MagicMock(spec=nextcord.TextChannel)
    channel.id, channel.name = 7, "general"
    guild = SimpleNamespace(name="Home", channels=[channel, object()])
    assert channels_payload(SimpleNamespace(guilds=[guild])) == [{"id": "7", "name": "general", "guild": "Home"}]


def test_test_as_uses_time_limits_but_not_channel_limits():
    hass = MagicMock()
    hass.states.async_all.return_value = []
    rules = {ROLE: {"allow": ["pb_*"]}}
    with patch("custom_components.discord_plus.entity_rights.dt_util.now", return_value=_at(12)):
        assert rights_preview(hass, USER, [int(ROLE)], set(), rules, {}, ["pb_a"], None, {ROLE: {"channels": [CHANNEL]}})["buttons"] == ["pb_a"]
        assert rights_preview(hass, USER, [int(ROLE)], set(), rules, {}, ["pb_a"], None, {ROLE: {"until": _at(11).isoformat()}})["buttons"] == []


# ---------- show_choice ----------

@pytest.mark.asyncio
async def test_show_choice_writes_who_chose_what():
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    hass = MagicMock()
    hass.config.language = "en"
    client.hass, client.i18n, client.people, client.language = hass, I18N, {}, ""
    with patch("custom_components.discord_plus.inputs.Store"):
        client.inputs = MessageInputs(MagicMock())
    client.inputs.add("7", reaction_id=None, expires=None, once=False, show_choice=True)
    client._disable = MagicMock(return_value=None)
    inter = SimpleNamespace(
        user=SimpleNamespace(id=USER, display_name="Sam", __str__=lambda s: "sam"), channel_id=42, locale="en-US",
        message=SimpleNamespace(id=7), response=SimpleNamespace(send_message=AsyncMock()),
    )
    await DiscordPlusClient._fire_and_confirm(client, inter, "pb_open", "Open", USER, [], [], {})
    assert client._disable.call_args.args == ("42", "7", False, "✔ Sam chose Open")


# ---------- blueprints and manifest ----------

class _Loader(yaml.SafeLoader):
    pass


_Loader.add_constructor("!input", lambda loader, node: f"input:{loader.construct_scalar(node)}")


@pytest.mark.parametrize("path", sorted((ROOT / "blueprints/automation/discord_plus").glob("*.yaml")))
def test_blueprints_are_valid(path):
    data = yaml.load(path.read_text(), Loader=_Loader)
    inputs = data["blueprint"]["input"]
    text = path.read_text()
    for name in inputs:
        assert f"!input {name}" in text, f"{path.name}: input {name} is not used"
    for action in data["actions"]:
        for button in (action.get("data") or {}).get("buttons", []):
            entity = {"input:lock": "lock.door", "input:alarm": "alarm_control_panel.home"}[button["entity_id"]]
            _entity_button({**button, "entity_id": entity})  # raises when the action is not allowed


def test_manifest_keys_in_hassfest_order():
    keys = list(json.loads((ROOT / "custom_components/discord_plus/manifest.json").read_text()))
    assert keys[:2] == ["domain", "name"] and keys[2:] == sorted(keys[2:])


# ---------- audit fixes (1.16.1) ----------

def _modal_client(people):
    from custom_components.discord_plus.confirm import Confirmations

    hass = MagicMock()
    hass.config.language = "en"
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass, client.allowed, client.i18n, client.people, client.rules = hass, {ADMIN}, I18N, people, {}
    client.entity_rules, client.language, client.activity, client.inputs, client.known = {}, "", None, None, None
    client.confirmations, client.pin_tries = Confirmations(), {}
    return client


def _modal(token, pin):
    return SimpleNamespace(
        type=nextcord.InteractionType.modal_submit, channel_id=42, locale="en-US", message=None,
        data={"custom_id": f"dp:code:{token}", "components": [
            {"type": 1, "components": [{"type": 4, "custom_id": "pin", "value": pin}]},
            {"type": 1, "components": [{"type": 4, "custom_id": "code", "value": "9999"}]}]},
        user=SimpleNamespace(id=ADMIN, display_name="Adm", __str__=lambda s: "adm"),
        response=SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("pin, runs", [("4321", True), ("0000", False)])
async def test_pin_popup_runs_the_action_and_never_becomes_an_event(pin, runs):
    from custom_components.discord_plus.confirm import Pending
    from custom_components.discord_plus.entity_rights import EntityFacts
    from custom_components.discord_plus.people import hash_pin

    client = _modal_client({str(ADMIN): {"person": "person.sam", "home_only": False, "pin_hash": hash_pin("4321")}})
    token = client.confirmations.add(Pending(ADMIN, "lock.door", "unlock", "dp:unlock:lock.door", "Unlock", "42", None))
    facts = EntityFacts("lock.door", "lock", None, frozenset())
    with patch("custom_components.discord_plus.control.entity_facts", return_value=facts), patch(
        "custom_components.discord_plus.control.async_link_block", AsyncMock(return_value=None)
    ), patch("custom_components.discord_plus.control.execute_control", AsyncMock(return_value="done")) as run:
        await DiscordPlusClient.on_interaction(client, _modal(token, pin))
    fired = [c.args[0] for c in client.hass.bus.async_fire.call_args_list]
    assert "discord_plus_klik" not in fired  # the PIN and alarm code never reach the bus
    assert run.await_count == (1 if runs else 0)
    if runs:
        assert run.await_args.args[1].code == "9999"


def test_private_event_data_stays_out_of_the_history():
    from custom_components.discord_plus.event import DiscordActivity

    assert {"content", "fields", "files", "attachments", "options"} <= DiscordActivity._unrecorded_attributes


@pytest.mark.asyncio
async def test_rate_limit_is_reported_once_per_window():
    hass = MagicMock()
    hass.config.language = "en"
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass, client.allowed, client.i18n, client.language = hass, {ADMIN}, I18N, ""
    client.activity = _activity()
    client.activity.limited = MagicMock(return_value=True)
    for _ in range(5):
        inter = SimpleNamespace(
            type=nextcord.InteractionType.component, data={"custom_id": "pb"}, channel_id=42, locale="en-US",
            user=SimpleNamespace(id=USER, __str__=lambda s: "sam"), response=SimpleNamespace(send_message=AsyncMock()),
        )
        await DiscordPlusClient.on_interaction(client, inter)
        inter.response.send_message.assert_awaited_once()  # the user is still told every time
    assert hass.bus.async_fire.call_count == 1


@pytest.mark.asyncio
async def test_presence_repair_goes_away_once_discord_accepts():
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass, client.entry_id, client.presence_enabled = MagicMock(), "", True
    client._connection = MagicMock()  # for self.user in the log line
    client.deletes = client.status = None
    client.slash_enabled, client.commands = False, None
    client.async_check_public = AsyncMock()
    with patch("custom_components.discord_plus.ir.async_delete_issue") as delete:
        await DiscordPlusClient.on_ready(client)
    assert delete.call_args.args[2] == "privileged_intents"


@pytest.mark.asyncio
async def test_fired_delete_timers_are_dropped():
    timers = []

    def later(_hass, _delay, action):
        timers.append(action)
        return MagicMock()

    client = MagicMock()
    client.get_partial_messageable.return_value.get_partial_message.return_value = MagicMock(delete=AsyncMock())
    with patch("custom_components.discord_plus.persist.Store"), patch(
        "custom_components.discord_plus.persist.async_call_later", side_effect=later
    ):
        deletes = PendingDeletes(MagicMock(), client)
        deletes.add(1, 2, 60)
        assert len(deletes._timers) == 1
        await timers[0](None)
    assert deletes._timers == [] and deletes.items == []
