"""Gedeelde verzendlogica: tekst, afbeeldingen, URL-bijlagen, embeds en knoppen."""

from __future__ import annotations

import asyncio
import io
import logging
import os
from typing import Any

import aiohttp
import nextcord
import voluptuous as vol
from yarl import URL

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv

from .const import DOMAIN, MAX_DOWNLOAD_BYTES, MAX_MESSAGE
from .entity_rights import PREFIX, control_id

_LOGGER = logging.getLogger(__name__)

STYLES = {
    "primary": nextcord.ButtonStyle.primary,
    "secondary": nextcord.ButtonStyle.secondary,
    "success": nextcord.ButtonStyle.success,
    "danger": nextcord.ButtonStyle.danger,
}

def _entity_button(button: dict[str, Any]) -> dict[str, Any]:
    """Bedieningsknop: ``entity_id`` + ``action`` wordt custom_id ``dp:<actie>:<entity_id>``."""
    has_entity = "entity_id" in button or "action" in button
    if has_entity == ("custom_id" in button):
        raise vol.Invalid("Give either custom_id, or entity_id with action")
    if not has_entity:
        if str(button["custom_id"]).startswith(PREFIX):
            raise vol.Invalid(f"custom_id may not start with '{PREFIX}' (reserved)")
        return button
    if "entity_id" not in button or "action" not in button:
        raise vol.Invalid("A control button needs both entity_id and action")
    try:
        custom_id = control_id(button["action"], button["entity_id"])
    except ValueError as err:
        raise vol.Invalid(str(err)) from err
    out = {k: v for k, v in button.items() if k not in ("entity_id", "action")}
    return {**out, "custom_id": custom_id}


BUTTON_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required("label"): vol.All(cv.string, vol.Length(min=1, max=80)),
            vol.Optional("custom_id"): vol.All(cv.string, vol.Length(min=1, max=100)),
            vol.Optional("entity_id"): cv.entity_id,
            vol.Optional("action"): cv.string,
            vol.Optional("style", default="secondary"): vol.In(list(STYLES)),
            vol.Optional("emoji"): cv.string,
        }
    ),
    _entity_button,
)
BUTTONS_SCHEMA = vol.All(cv.ensure_list, [BUTTON_SCHEMA], vol.Length(max=25))


def _color(value: Any) -> int:
    """Embed colour: a number, or a hex colour such as ``#1ABC9C``."""
    if isinstance(value, str) and value.strip().startswith("#"):
        return int(value.strip()[1:], 16)
    return int(value)


_URL_PART = vol.Schema({vol.Required("url"): cv.string})
# Same fields as the official Discord integration; unknown top-level keys are ignored.
EMBED_SCHEMA = vol.Schema(
    {
        vol.Optional("title"): cv.string,
        vol.Optional("description"): cv.string,
        vol.Optional("url"): cv.string,
        vol.Optional("color"): vol.All(_color, vol.Range(min=0, max=0xFFFFFF)),
        vol.Optional("fields"): [
            vol.Schema(
                {
                    vol.Required("name"): cv.string,
                    vol.Required("value"): cv.string,
                    vol.Optional("inline", default=False): cv.boolean,
                }
            )
        ],
        vol.Optional("footer"): vol.Schema(
            {vol.Required("text"): cv.string, vol.Optional("icon_url"): cv.string}
        ),
        vol.Optional("author"): vol.Schema(
            {
                vol.Required("name"): cv.string,
                vol.Optional("url"): cv.string,
                vol.Optional("icon_url"): cv.string,
            }
        ),
        vol.Optional("thumbnail"): _URL_PART,
        vol.Optional("image"): _URL_PART,
    },
    extra=vol.ALLOW_EXTRA,
)


def build_embed(embedding: dict[str, Any] | None) -> list[nextcord.Embed]:
    """Bouw een embed zoals de officiële Discord-integratie dat doet (gecontroleerd met EMBED_SCHEMA)."""
    if not embedding:
        return []
    embed = nextcord.Embed(
        title=embedding.get("title"),
        description=embedding.get("description"),
        color=embedding.get("color"),
        url=embedding.get("url"),
    )
    for field in embedding.get("fields") or []:
        embed.add_field(**field)
    if "footer" in embedding:
        embed.set_footer(**embedding["footer"])
    if "author" in embedding:
        embed.set_author(**embedding["author"])
    if "thumbnail" in embedding:
        embed.set_thumbnail(**embedding["thumbnail"])
    if "image" in embedding:
        embed.set_image(**embedding["image"])
    return [embed]


def build_view(buttons: list[dict[str, Any]] | None) -> nextcord.ui.View | None:
    """Knoppen-view. Niet in de view-store: klikken gaan via on_interaction."""
    if not buttons:
        return None
    view = nextcord.ui.View(timeout=None, prevent_update=False)
    for i, btn in enumerate(buttons):
        view.add_item(
            nextcord.ui.Button(
                label=btn["label"],
                custom_id=btn["custom_id"],
                style=STYLES[btn.get("style", "secondary")],
                emoji=btn.get("emoji"),
                row=i // 5,
            )
        )
    return view


async def _read_images(hass: HomeAssistant, paths: list[str]) -> list[tuple[bytes, str]]:
    def _read() -> list[tuple[bytes, str]]:
        out = []
        for path in paths:
            if not hass.config.is_allowed_path(path):
                _LOGGER.warning("Path not allowed: %s", path)
                continue
            if not os.path.isfile(path):
                _LOGGER.warning("Not a file: %s", path)
                continue
            with open(path, "rb") as fh:
                out.append((fh.read(), os.path.basename(path)))
        return out

    return await hass.async_add_executor_job(_read)


def safe_url(url: str) -> str:
    """URL for the log: without user name, password, query or fragment (they may hold a key)."""
    try:
        return str(URL(url).with_user(None).with_query(None).with_fragment(None))
    except (TypeError, ValueError):
        return "(invalid URL)"


def _download_error(err: Exception) -> str:
    """Reason for the log; aiohttp puts the full URL (with its query) in some errors."""
    if isinstance(err, aiohttp.ClientResponseError):
        return f"HTTP {err.status}"
    if isinstance(err, (aiohttp.InvalidURL, asyncio.TimeoutError)):
        return type(err).__name__
    return str(err) or type(err).__name__


async def _download(
    hass: HomeAssistant, url: str, verify_ssl: bool
) -> tuple[bytes, str] | None:
    if not hass.config.is_allowed_external_url(url):
        _LOGGER.error("URL not allowed: %s", safe_url(url))
        return None
    session = async_get_clientsession(hass)
    try:
        async with session.get(
            url,
            ssl=verify_ssl,
            timeout=aiohttp.ClientTimeout(total=30),
            raise_for_status=True,
        ) as resp:
            length = resp.headers.get("Content-Length")
            if length is not None and int(length) > MAX_DOWNLOAD_BYTES:
                _LOGGER.error("Attachment too large: %s bytes", length)
                return None
            data = bytearray()
            async for chunk, _ in resp.content.iter_chunks():
                data.extend(chunk)
                if len(data) > MAX_DOWNLOAD_BYTES:
                    _LOGGER.error("Attachment too large (> %s bytes)", MAX_DOWNLOAD_BYTES)
                    return None
            return bytes(data), os.path.basename(url.split("?")[0]) or "attachment"
    except (aiohttp.ClientError, asyncio.TimeoutError) as err:
        _LOGGER.error("Download failed %s: %s", safe_url(url), _download_error(err))
        return None


async def async_send(
    hass: HomeAssistant,
    client: nextcord.Client,
    targets: list[str | int],
    message: str,
    *,
    images: list[str] | None = None,
    urls: list[str] | None = None,
    verify_ssl: bool = True,
    embed: dict[str, Any] | None = None,
    buttons: list[dict[str, Any]] | None = None,
) -> list[str]:
    """Verstuur naar kanalen (of gebruikers via DM). Geeft de bericht-ID's terug."""
    attachments = await _read_images(hass, images or [])
    for url in urls or []:
        if (item := await _download(hass, url, verify_ssl)) is not None:
            attachments.append(item)
    embeds = build_embed(embed)

    sent: list[str] = []
    for target in targets:
        try:
            target_id = int(str(target).strip())
        except ValueError:
            _LOGGER.warning("Invalid target ID: %s", target)
            continue
        files = [nextcord.File(io.BytesIO(data), filename=name) for data, name in attachments]
        try:
            channel = client.get_channel(target_id)
            if channel is None:
                try:
                    channel = await client.fetch_channel(target_id)
                except nextcord.NotFound:
                    try:
                        channel = await client.fetch_user(target_id)
                    except nextcord.NotFound:
                        _LOGGER.warning("Channel/user not found: %s", target_id)
                        continue
            msg = await asyncio.wait_for(
                channel.send(
                    content=(message or "")[:MAX_MESSAGE] or None,
                    files=files or None,
                    embeds=embeds or None,
                    view=build_view(buttons),
                ),
                timeout=30,
            )
            sent.append(str(msg.id))
        except (nextcord.HTTPException, asyncio.TimeoutError, OSError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="send_failed",
                translation_placeholders={"error": str(err)},
            ) from err
    if sent and buttons and (known := getattr(client, "known", None)) is not None:
        known.add(buttons)  # voor het rechtenpaneel
    return sent
