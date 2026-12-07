"""Discord-namen bij beheerder-ID's voor het paneel."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import nextcord

from custom_components.discord_plus import DiscordPlusClient


def _client():
    client = DiscordPlusClient.__new__(DiscordPlusClient)
    client._user_names = None
    client.get_user = MagicMock(return_value=None)
    return client


async def test_names_are_looked_up_and_cached():
    client = _client()
    client.fetch_user = AsyncMock(return_value=SimpleNamespace(global_name=None, name="kim"))
    assert await client.async_user_names(["123456789012345678", "abc"]) == {"123456789012345678": "kim"}
    assert await client.async_user_names(["123456789012345678"]) == {"123456789012345678": "kim"}
    client.fetch_user.assert_awaited_once()


async def test_unknown_user_is_none_and_remembered():
    client = _client()
    response = MagicMock(status=404, reason="Not Found")
    client.fetch_user = AsyncMock(side_effect=nextcord.NotFound(response, "Unknown User"))
    assert await client.async_user_names(["123456789012345678"]) == {"123456789012345678": None}
    await client.async_user_names(["123456789012345678"])
    client.fetch_user.assert_awaited_once()


async def test_temporary_error_is_not_remembered():
    client = _client()
    response = MagicMock(status=500, reason="Server Error")
    client.fetch_user = AsyncMock(side_effect=nextcord.HTTPException(response, "boom"))
    assert await client.async_user_names(["123456789012345678"]) == {"123456789012345678": None}
    await client.async_user_names(["123456789012345678"])
    assert client.fetch_user.await_count == 2
