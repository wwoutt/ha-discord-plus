"""Security warnings: public bot repair issue and no secrets from URLs in the log."""

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import nextcord
import pytest

from custom_components.discord_plus import DiscordPlusClient
from custom_components.discord_plus.const import DOMAIN, ISSUE_PUBLIC_BOT
from custom_components.discord_plus.sender import _download, _download_error, safe_url

SECRET = "s3cr3t"


def _client(info=None, error=None):
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client.hass = MagicMock()
    client.application_info = AsyncMock(return_value=info, side_effect=error)
    return client


async def test_public_bot_creates_repair_issue():
    client = _client(SimpleNamespace(bot_public=True, name="Home"))
    with patch("custom_components.discord_plus.ir") as ir:
        await client.async_check_public()
    ir.async_create_issue.assert_called_once()
    args, kwargs = ir.async_create_issue.call_args
    assert args[1:] == (DOMAIN, ISSUE_PUBLIC_BOT)
    assert kwargs["translation_placeholders"] == {"bot": "Home"}
    assert kwargs["learn_more_url"].endswith("SECURITY.md#public-bot")


async def test_private_bot_removes_repair_issue():
    client = _client(SimpleNamespace(bot_public=False, name="Home"))
    with patch("custom_components.discord_plus.ir") as ir:
        await client.async_check_public()
    ir.async_delete_issue.assert_called_once_with(client.hass, DOMAIN, ISSUE_PUBLIC_BOT)
    ir.async_create_issue.assert_not_called()


async def test_public_check_survives_discord_error():
    response = SimpleNamespace(status=500, reason="x")
    client = _client(error=nextcord.HTTPException(response, "boom"))
    with patch("custom_components.discord_plus.ir") as ir:
        await client.async_check_public()  # no exception
    ir.async_create_issue.assert_not_called()
    ir.async_delete_issue.assert_not_called()


@pytest.mark.parametrize(
    ("url", "out"),
    [
        (f"https://cam.local/snap.jpg?apikey={SECRET}", "https://cam.local/snap.jpg"),
        (f"https://user:{SECRET}@cam.local:8443/a.jpg#{SECRET}", "https://cam.local:8443/a.jpg"),
        ("https://cam.local/a.jpg", "https://cam.local/a.jpg"),
    ],
)
def test_safe_url(url, out):
    assert safe_url(url) == out


def test_download_error_hides_url():
    info = aiohttp.RequestInfo(
        url=aiohttp.client.URL(f"https://x/a?apikey={SECRET}"), method="GET", headers={},
        real_url=aiohttp.client.URL(f"https://x/a?apikey={SECRET}"),
    )
    err = aiohttp.ClientResponseError(info, (), status=403)
    assert SECRET in str(err)  # what aiohttp itself would log
    assert _download_error(err) == "HTTP 403"
    assert _download_error(asyncio.TimeoutError()) == "TimeoutError"


async def test_not_allowed_url_logged_without_secret(caplog):
    hass = MagicMock()
    hass.config.is_allowed_external_url.return_value = False
    with caplog.at_level(logging.ERROR):
        assert await _download(hass, f"https://x/a.jpg?token={SECRET}", True) is None
    assert "https://x/a.jpg" in caplog.text and SECRET not in caplog.text


async def test_failed_download_logged_without_secret(caplog):
    info = aiohttp.RequestInfo(
        url=aiohttp.client.URL(f"https://x/a?apikey={SECRET}"), method="GET", headers={},
        real_url=aiohttp.client.URL(f"https://x/a?apikey={SECRET}"),
    )

    def get(*args, **kwargs):
        raise aiohttp.ClientResponseError(info, (), status=404)

    with patch(
        "custom_components.discord_plus.sender.async_get_clientsession",
        return_value=SimpleNamespace(get=get),
    ), caplog.at_level(logging.ERROR):
        assert await _download(MagicMock(), f"https://x/a?apikey={SECRET}", True) is None
    assert "HTTP 404" in caplog.text and SECRET not in caplog.text
