"""Rights per HA person, /link requests, last-action sensor, notify targets and diagnostics."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.discord_plus.config_flow import valid_target
from custom_components.discord_plus.const import EVENT_BUTTON
from custom_components.discord_plus.diagnostics import async_get_config_entry_diagnostics
from custom_components.discord_plus.entity_rights import EntityFacts, may_control, normalize_entity_rules
from custom_components.discord_plus.i18n import I18n, load_translations
from custom_components.discord_plus.notify import DiscordPlusNotifyEntity
from custom_components.discord_plus.panel import ws_dismiss_link_request, ws_save_permissions
from custom_components.discord_plus.permissions import is_allowed, normalize_rules
from custom_components.discord_plus.sensor import LastActionSensor
from custom_components.discord_plus.slash import handle_command, link_notification_id

I18N = I18n(load_translations())
SAM = 111111111111111111
ROLE = 333333333333333333
LAMP = EntityFacts("light.hall", "light", "hall", frozenset())
PERSON_RULES = {"person.sam": {"name": "Sam", "allow": ["pb_*"], "user": True}}
PERSON_ENTITIES = {
    "person.sam": {"name": "Sam", "entities": [], "areas": [], "domains": ["light"], "labels": [], "user": True},
}


def test_person_rule_works_only_through_a_link():
    assert is_allowed(SAM, [], "pb_pause", set(), PERSON_RULES, "person.sam")
    assert may_control(SAM, [], LAMP, set(), PERSON_ENTITIES, "person.sam")
    assert not is_allowed(SAM, [], "pb_pause", set(), PERSON_RULES)  # not linked
    assert not is_allowed(SAM, [], "pb_pause", set(), PERSON_RULES, "person.kim")  # linked to someone else
    assert not may_control(SAM, [], LAMP, set(), PERSON_ENTITIES, None)


def test_person_rules_survive_normalizing_and_bad_keys_do_not():
    rules = normalize_rules({**PERSON_RULES, "person.bad id": {"allow": ["x"]}, "light.x": {"allow": ["x"]}})
    assert rules == {"person.sam": {"name": "Sam", "allow": ["pb_*"], "user": True}}
    # The user flag is set even when the panel forgets it, so a person key never acts as a role.
    assert normalize_rules({"person.sam": {"allow": ["a"]}})["person.sam"]["user"] is True
    assert list(normalize_entity_rules({**PERSON_ENTITIES, "zone.x": {"domains": ["light"]}})) == ["person.sam"]


def _link_client(people=None, requests=None, enabled=True):
    hass = MagicMock()
    hass.states.get.return_value = SimpleNamespace(name="Sam")
    return SimpleNamespace(
        hass=hass, i18n=I18N, slash_enabled=enabled, people=people or {}, link_requests=requests or {},
        lang_for=lambda interaction: "en", public_lang="en",
    )


def _link_interaction(user_id=SAM):
    interaction = MagicMock()
    interaction.data = {"name": "link"}
    interaction.user = SimpleNamespace(id=user_id, name="sam", global_name="Sam S")
    interaction.response.send_message = AsyncMock()
    return interaction


async def test_link_command_files_a_request_and_tells_the_admins():
    client = _link_client()
    interaction = _link_interaction()
    with patch("custom_components.discord_plus.slash.persistent_notification") as pn:
        await handle_command(client, interaction)
    assert client.link_requests == {str(SAM): "Sam S"}
    pn.async_create.assert_called_once()
    assert pn.async_create.call_args.kwargs["notification_id"] == link_notification_id(str(SAM))
    assert str(SAM) in pn.async_create.call_args.args[1]
    assert interaction.response.send_message.await_args.kwargs["ephemeral"] is True


async def test_link_command_when_linked_full_or_off():
    linked = _link_client(people={str(SAM): {"person": "person.sam", "home_only": False}})
    interaction = _link_interaction()
    await handle_command(linked, interaction)
    assert "Sam" in interaction.response.send_message.await_args.args[0]
    assert linked.link_requests == {}

    full = _link_client(requests={str(i): "x" for i in range(20)})
    with patch("custom_components.discord_plus.slash.persistent_notification") as pn:
        await handle_command(full, _link_interaction())
    pn.async_create.assert_not_called()
    assert str(SAM) not in full.link_requests

    off = _link_client(enabled=False)
    await handle_command(off, _link_interaction())
    assert off.link_requests == {}


def _ws_hass(client, options=None):
    hass = MagicMock()
    entry = MagicMock(runtime_data=client, options=options or {})
    hass.config_entries.async_loaded_entries.return_value = [entry]
    return hass


def test_saving_a_link_closes_the_request():
    client = SimpleNamespace(link_requests={str(SAM): "Sam", "999999999999999999": "Kim"})
    hass = _ws_hass(client)
    conn = MagicMock()
    conn.user.is_admin = True
    msg = {
        "id": 1, "type": "discord_plus/save_permissions", "admins": ["1"], "rules": {},
        "people": {str(SAM): {"person": "person.sam"}},
    }
    with patch("custom_components.discord_plus.panel.persistent_notification") as pn:
        ws_save_permissions(hass, conn, msg)
    assert client.link_requests == {"999999999999999999": "Kim"}
    pn.async_dismiss.assert_called_once_with(hass, link_notification_id(str(SAM)))


def test_rejecting_a_request():
    client = SimpleNamespace(link_requests={str(SAM): "Sam"})
    hass = _ws_hass(client)
    conn = MagicMock()
    conn.user.is_admin = True
    with patch("custom_components.discord_plus.panel.persistent_notification") as pn:
        ws_dismiss_link_request(hass, conn, {"id": 2, "type": "discord_plus/dismiss_link_request", "user_id": str(SAM)})
    assert client.link_requests == {}
    pn.async_dismiss.assert_called_once()
    conn.send_result.assert_called_once_with(2, {})


async def test_sensor_follows_events_of_its_person():
    sensor = LastActionSensor("entry", "person.sam")
    sensor.hass = MagicMock()
    sensor.async_write_ha_state = MagicMock()
    sensor._on_event(SimpleNamespace(data={"person": "person.kim", "entity_id": "lock.x"}))
    sensor.async_write_ha_state.assert_not_called()
    sensor._on_event(SimpleNamespace(data={"person": "person.sam", "entity_id": "lock.x", "action": "unlock", "user_name": "sam"}))
    assert sensor.native_value is not None
    assert sensor.extra_state_attributes["entity_id"] == "lock.x"
    assert sensor.extra_state_attributes["action"] == "unlock"
    assert sensor.unique_id == "entry_last_action_person.sam"
    assert EVENT_BUTTON == "discord_plus_klik"


async def test_notify_entity_sends_title_and_text_to_its_target():
    client = SimpleNamespace(people={})
    entity = DiscordPlusNotifyEntity(
        SimpleNamespace(runtime_data=client),
        SimpleNamespace(data={"target": "123456789012345678"}, subentry_id="sub1", title="Family"),
    )
    entity.hass = MagicMock()
    with patch("custom_components.discord_plus.people.async_send", AsyncMock(return_value=["1"])) as send:
        await entity.async_send_message("Dinner", title="Home")
    assert send.await_args.args[2:4] == (["123456789012345678"], "**Home**\nDinner")
    assert entity.unique_id == "sub1" and entity.name == "Family"


def test_valid_notify_target():
    assert valid_target("123456789012345678")
    assert valid_target("person.sam")
    assert not valid_target("123")
    assert not valid_target("light.hall")
    assert not valid_target("person.")


async def test_diagnostics_hold_no_ids_names_or_token():
    client = SimpleNamespace(
        rules={"10": {"allow": ["a"]}, str(SAM): {"allow": ["b"], "user": True}, **PERSON_RULES},
        entity_rules={}, allowed={SAM}, slash_enabled=True, known=None,
        people={str(SAM): {"person": "person.sam", "home_only": True, "phone": "mobile_app_sam"}},
        link_requests={"999999999999999999": "Kim"},
        confirmations=SimpleNamespace(count=lambda: 0),
        is_ready=lambda: True, is_closed=lambda: False, bot_public=False,
        user=SimpleNamespace(global_name="Huisbot", name="huisbot"),
    )
    entry = SimpleNamespace(
        runtime_data=client, data={"api_token": "secret-token", "notify_name": "x"}, subentries={"a": 1},
    )
    with patch(
        "custom_components.discord_plus.diagnostics.async_get_integration",
        AsyncMock(return_value=SimpleNamespace(version="1.13.0")),
    ):
        out = await async_get_config_entry_diagnostics(MagicMock(), entry)
    text = repr(out)
    for secret in ("secret-token", str(SAM), "999999999999999999", "person.sam", "mobile_app_sam", "Huisbot", "Kim"):
        assert secret not in text
    assert out["counts"]["person_rules"] == 1 and out["counts"]["user_rules"] == 1
    assert out["counts"]["links_with_phone"] == 1 and out["counts"]["notify_targets"] == 1
