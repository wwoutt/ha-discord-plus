"""Reauth-flow: nieuw bot-token vragen als het opgeslagen token ongeldig is."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.data_entry_flow import FlowResultType

from custom_components.discord_plus.config_flow import DiscordPlusConfigFlow
from custom_components.discord_plus.const import (
    CONF_ALLOWED_USERS,
    CONF_API_TOKEN,
    CONF_NOTIFY_NAME,
)

OLD = {CONF_API_TOKEN: "oud", CONF_ALLOWED_USERS: "111", CONF_NOTIFY_NAME: "Discord"}


def _flow():
    entry = MagicMock(entry_id="abc", title="Discord Plus", data=dict(OLD))
    entry.update_listeners = []  # zoals na een mislukte setup
    hass = MagicMock()
    hass.config_entries.async_get_known_entry.return_value = entry
    flow = DiscordPlusConfigFlow()
    flow.hass = hass
    flow.handler = "discord_plus"
    flow.flow_id = "flow1"
    flow.context = {"source": SOURCE_REAUTH, "entry_id": "abc"}
    return flow, hass, entry


def _check(result=None):
    return patch(
        "custom_components.discord_plus.config_flow._check_token",
        AsyncMock(return_value=result),
    )


async def test_reauth_shows_token_form():
    flow, hass, _ = _flow()
    result = await flow.async_step_reauth(dict(OLD))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert CONF_API_TOKEN in result["data_schema"].schema
    hass.config_entries.async_update_entry.assert_not_called()


@pytest.mark.parametrize(("err", "token"), [("invalid_auth", "fout"), ("cannot_connect", "x")])
async def test_reauth_bad_token_keeps_form(err, token):
    flow, hass, _ = _flow()
    with _check(err):
        result = await flow.async_step_reauth_confirm({CONF_API_TOKEN: token})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": err}
    hass.config_entries.async_update_entry.assert_not_called()


async def test_reauth_empty_token_not_checked():
    flow, hass, _ = _flow()
    with _check() as check:
        result = await flow.async_step_reauth_confirm({CONF_API_TOKEN: "   "})
    assert result["errors"] == {"base": "invalid_auth"}
    check.assert_not_awaited()
    hass.config_entries.async_update_entry.assert_not_called()


async def test_reauth_ok_updates_token_and_reloads():
    flow, hass, entry = _flow()
    with _check() as check:
        result = await flow.async_step_reauth_confirm({CONF_API_TOKEN: "  nieuw  "})
    check.assert_awaited_once_with("nieuw")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    new_data = hass.config_entries.async_update_entry.call_args.kwargs["data"]
    # Alleen het token verandert; allowlist en notify-naam blijven staan.
    assert new_data == {**OLD, CONF_API_TOKEN: "nieuw"}
    hass.config_entries.async_schedule_reload.assert_called_once_with("abc")
