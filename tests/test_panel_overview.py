"""Panel status bar and "Test as": status payload, member roles and the rights preview."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import nextcord

from custom_components.discord_plus import DiscordPlusClient
from custom_components.discord_plus.entity_rights import EntityFacts
from custom_components.discord_plus.panel import rights_preview, status_payload, ws_test_user

FACTS = {
    "light.hall": EntityFacts("light.hall", "light", "hall", frozenset()),
    "lock.front": EntityFacts("lock.front", "lock", "hall", frozenset()),
    "switch.tv": EntityFacts("switch.tv", "switch", "living", frozenset()),
}
PATCH_FACTS = patch(
    "custom_components.discord_plus.entity_rights.entity_facts", side_effect=lambda h, e: FACTS[e]
)


def _hass():
    hass = MagicMock()
    hass.states.async_all.return_value = [SimpleNamespace(entity_id=e) for e in FACTS]
    return hass


def _client(ready=True, closed=False):
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.is_ready = lambda: ready
    client.is_closed = lambda: closed
    client._connection = SimpleNamespace(user=SimpleNamespace(global_name="Home bot", name="homebot"))
    return client


def test_status_connected_with_name_and_public_flag():
    client = _client()
    client.bot_public = False
    assert status_payload(client) == {"connected": True, "bot_name": "Home bot", "bot_public": False}


def test_status_offline_and_unknown_public():
    assert status_payload(_client(ready=False)) == {"connected": False, "bot_name": None, "bot_public": None}
    assert status_payload(_client(closed=True))["connected"] is False


async def test_public_check_remembers_result():
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass = MagicMock()
    client.application_info = AsyncMock(return_value=SimpleNamespace(bot_public=True, name="Home"))
    with patch("custom_components.discord_plus.ir"):
        await client.async_check_public()
    assert client.bot_public is True


def _guild(name, roles=None, missing=False):
    guild = SimpleNamespace(name=name)
    if missing:
        guild.fetch_member = AsyncMock(side_effect=nextcord.NotFound(MagicMock(status=404), "unknown member"))
    else:
        guild.fetch_member = AsyncMock(return_value=SimpleNamespace(_roles=roles or []))
    return guild


async def test_member_roles_per_guild_and_cached():
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    guilds = [_guild("Home", [10, 11]), _guild("Other", missing=True)]

    async def fetch_guilds(limit=None):
        for g in guilds:
            yield g

    client.fetch_guilds = MagicMock(side_effect=fetch_guilds)
    assert await client.async_member_roles(5) == {"Home": [10, 11]}
    assert await client.async_member_roles(5) == {"Home": [10, 11]}
    assert client.fetch_guilds.call_count == 1  # second answer from the cache


def test_preview_uses_role_rules_and_keeps_sensitive_out():
    rules = {"10": {"name": "Family", "allow": ["pb_*"]}}
    entity_rules = {"10": {"name": "Family", "areas": ["hall"]}}
    with PATCH_FACTS:
        out = rights_preview(_hass(), 5, [10], {1}, rules, entity_rules, ["pb_pause", "other"])
    assert out == {"admin": False, "buttons": ["pb_pause"], "entities": ["light.hall"]}


def test_preview_admin_gets_everything_and_stranger_nothing():
    with PATCH_FACTS:
        admin = rights_preview(_hass(), 1, [], {1}, {}, {}, ["x"])
        stranger = rights_preview(_hass(), 7, [99], {1}, {}, {}, ["x"])
    assert admin == {"admin": True, "buttons": ["x"], "entities": sorted(FACTS)}
    assert stranger == {"admin": False, "buttons": [], "entities": []}


def test_preview_ignores_bad_rules_from_the_page():
    rules = {"abc": {"allow": ["*"]}, "10": {"allow": [""]}}
    entity_rules = {"10": {"domains": ["lock", "nope"], "sensitive": "yes please"}}
    with PATCH_FACTS:
        out = rights_preview(_hass(), 5, [10], set(), rules, entity_rules, ["x"])
    assert out["buttons"] == []


async def test_ws_test_user_combines_discord_roles_and_page_rules():
    hass = _hass()
    client = MagicMock()
    client.async_member_roles = AsyncMock(return_value={"Home": [10], "Other": [12]})
    client.async_user_names = AsyncMock(return_value={"123456789012345678": "Sam"})
    client.known.as_list.return_value = [{"custom_id": "pb_pause", "label": "Pause"}]
    hass.config_entries.async_loaded_entries.return_value = [MagicMock(runtime_data=client)]
    conn = MagicMock()
    msg = {
        "id": 3, "type": "discord_plus/test_user", "user_id": "123456789012345678",
        "admins": ["1"], "rules": {"12": {"allow": ["pb_*"]}}, "entity_rules": {"10": {"domains": ["light"]}},
    }
    conn.user.is_admin = True
    ws_test_user(hass, conn, msg)  # async_response hands the work to a background task
    with PATCH_FACTS:
        await hass.async_create_background_task.call_args.args[0]
    conn.send_error.assert_not_called()
    result = conn.send_result.call_args.args[1]
    assert result == {
        "name": "Sam", "guilds": ["Home", "Other"], "roles": ["10", "12"],
        "admin": False, "buttons": ["pb_pause"], "entities": ["light.hall"], "person": None,
    }



async def test_get_permissions_sends_version_for_reload_check():
    from custom_components.discord_plus.panel import ws_get_permissions

    hass = _hass()
    hass.config.language = "en"
    client = _client()
    client.bot_public = False
    client.allowed, client.rules, client.entity_rules, client.slash_enabled, client.known = {1}, {}, {}, False, None
    client.link_requests = {}
    client.async_guild_roles = AsyncMock(return_value=[])
    client.async_user_names = AsyncMock(return_value={})
    client.i18n = MagicMock()
    client.i18n.panel.return_value = {}
    hass.config_entries.async_loaded_entries.return_value = [MagicMock(runtime_data=client)]
    hass.states.async_all.return_value = []
    conn = MagicMock()
    conn.user.is_admin = True
    with patch("custom_components.discord_plus.panel.async_get_integration", AsyncMock(return_value=SimpleNamespace(version="9.9.9"))), \
         patch("custom_components.discord_plus.panel.ar"), patch("custom_components.discord_plus.panel.lr"):
        ws_get_permissions(hass, conn, {"id": 1, "type": "discord_plus/get_permissions"})
        await hass.async_create_background_task.call_args.args[0]
    conn.send_error.assert_not_called()
    assert conn.send_result.call_args.args[1]["version"] == "9.9.9"


def test_preview_includes_the_users_own_rule():
    rules = {"5": {"name": "Sam", "allow": ["pb_*"], "user": True}}
    entity_rules = {"5": {"name": "Sam", "entities": ["lock.front"], "user": True}}
    with PATCH_FACTS:
        out = rights_preview(_hass(), 5, [], set(), rules, entity_rules, ["pb_pause"])
    assert out == {"admin": False, "buttons": ["pb_pause"], "entities": ["lock.front"]}


def test_user_rule_ids_for_names():
    from custom_components.discord_plus.panel import _user_rule_ids

    client = SimpleNamespace(
        rules={"7": {"allow": ["x"], "user": True}, "8": {"allow": ["x"]}},
        entity_rules={"9": {"domains": ["light"], "user": True}},
    )
    assert _user_rule_ids(client) == ["7", "9"]
