"""Gedeelde verzendlogica: tekst, afbeeldingen, URL-bijlagen, embeds en knoppen."""

from __future__ import annotations

import asyncio
import io
import logging
import os
from typing import Any

import aiohttp
import nextcord
from nextcord.ui.view import _component_to_item
import voluptuous as vol
from yarl import URL

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv
from homeassistant.util import slugify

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
    if "form" in button:
        raise vol.Invalid("A control button cannot open a form")
    if "entity_id" not in button or "action" not in button:
        raise vol.Invalid("A control button needs both entity_id and action")
    try:
        custom_id = control_id(button["action"], button["entity_id"])
    except ValueError as err:
        raise vol.Invalid(str(err)) from err
    out = {k: v for k, v in button.items() if k not in ("entity_id", "action")}
    return {**out, "custom_id": custom_id}


def _field_ids(form: dict[str, Any]) -> dict[str, Any]:
    """Every form field gets a unique ``id`` (default: from its label); it names the answer."""
    seen: set[str] = set()
    for n, field in enumerate(form["fields"], start=1):
        field_id = field.get("id") or slugify(field["label"]) or f"field_{n}"
        if field_id in seen:
            raise vol.Invalid(f"Two form fields have the id '{field_id}'; give each an own id")
        seen.add(field_id)
        field["id"] = field_id
    return form


FORM_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required("title"): vol.All(cv.string, vol.Length(min=1, max=45)),
            vol.Required("fields"): vol.All(
                cv.ensure_list,
                [
                    vol.Schema(
                        {
                            vol.Required("label"): vol.All(cv.string, vol.Length(min=1, max=45)),
                            vol.Optional("id"): vol.All(cv.string, vol.Length(min=1, max=100)),
                            vol.Optional("style", default="short"): vol.In(["short", "paragraph"]),
                            vol.Optional("placeholder"): vol.All(cv.string, vol.Length(max=100)),
                            vol.Optional("value"): vol.All(cv.string, vol.Length(max=4000)),
                            vol.Optional("required", default=True): cv.boolean,
                            vol.Optional("min_length"): vol.All(vol.Coerce(int), vol.Range(min=0, max=4000)),
                            vol.Optional("max_length"): vol.All(vol.Coerce(int), vol.Range(min=1, max=4000)),
                        }
                    )
                ],
                vol.Length(min=1, max=5),
            ),
        }
    ),
    _field_ids,
)

BUTTON_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required("label"): vol.All(cv.string, vol.Length(min=1, max=80)),
            vol.Optional("custom_id"): vol.All(cv.string, vol.Length(min=1, max=100)),
            vol.Optional("entity_id"): cv.entity_id,
            vol.Optional("action"): cv.string,
            vol.Optional("style", default="secondary"): vol.In(list(STYLES)),
            vol.Optional("emoji"): cv.string,
            vol.Optional("form"): FORM_SCHEMA,
        }
    ),
    _entity_button,
)
BUTTONS_SCHEMA = vol.All(cv.ensure_list, [BUTTON_SCHEMA], vol.Length(max=25))


def _select_check(select: dict[str, Any]) -> dict[str, Any]:
    if str(select["custom_id"]).startswith(PREFIX):
        raise vol.Invalid(f"custom_id may not start with '{PREFIX}' (reserved)")
    values = [o["value"] for o in select["options"]]
    if len(set(values)) != len(values):
        raise vol.Invalid("Every option of a select menu needs its own value")
    if not select["min_values"] <= select["max_values"] <= len(values):
        raise vol.Invalid("Need min_values <= max_values <= number of options")
    return select


def _option_dict(option: Any) -> Any:
    """An option may be plain text: ``Film`` is short for ``{label: Film, value: Film}``."""
    return {"label": option} if isinstance(option, (str, int, float)) else option


def _option_value(option: dict[str, Any]) -> dict[str, Any]:
    return {"value": option["label"], **option}


SELECT_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required("custom_id"): vol.All(cv.string, vol.Length(min=1, max=100)),
            vol.Optional("placeholder"): vol.All(cv.string, vol.Length(max=150)),
            vol.Required("options"): vol.All(
                cv.ensure_list,
                [
                    vol.All(
                        _option_dict,
                        vol.Schema(
                            {
                                vol.Required("label"): vol.All(cv.string, vol.Length(min=1, max=100)),
                                vol.Optional("value"): vol.All(cv.string, vol.Length(min=1, max=100)),
                                vol.Optional("description"): vol.All(cv.string, vol.Length(max=100)),
                                vol.Optional("emoji"): cv.string,
                                vol.Optional("default", default=False): cv.boolean,
                            }
                        ),
                        _option_value,
                    )
                ],
                vol.Length(min=1, max=25),
            ),
            vol.Optional("min_values", default=1): vol.All(vol.Coerce(int), vol.Range(min=0, max=25)),
            vol.Optional("max_values", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=25)),
        }
    ),
    _select_check,
)
DELETE_AFTER = vol.All(vol.Coerce(float), vol.Range(min=1, max=7 * 24 * 3600))
MAX_BUTTONS_WITH_SELECT = 20  # a select menu takes one of the 5 rows


def check_layout(buttons: list | None, select: dict | None) -> None:
    """Discord has 5 rows: a select menu leaves room for 20 buttons."""
    if select and len(buttons or []) > MAX_BUTTONS_WITH_SELECT:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="invalid_select",
            translation_placeholders={"error": f"at most {MAX_BUTTONS_WITH_SELECT} buttons with a select menu"},
        )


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


def build_view(
    buttons: list[dict[str, Any]] | None, select: dict[str, Any] | None = None
) -> nextcord.ui.View | None:
    """Knoppen-view. Niet in de view-store: klikken gaan via on_interaction."""
    if not buttons and not select:
        return None
    buttons = buttons or []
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
    if select:
        view.add_item(
            nextcord.ui.StringSelect(
                custom_id=select["custom_id"],
                placeholder=select.get("placeholder"),
                min_values=select["min_values"],
                max_values=select["max_values"],
                options=[
                    nextcord.SelectOption(
                        label=o["label"],
                        value=o["value"],
                        description=o.get("description"),
                        emoji=o.get("emoji"),
                        default=o["default"],
                    )
                    for o in select["options"]
                ],
                row=(len(buttons) + 4) // 5,
            )
        )
    return view


def build_form(custom_id: str, form: dict[str, Any]) -> nextcord.ui.Modal:
    """Pop-up form for a button. Answered via on_interaction (modal_submit), not by nextcord."""
    modal = nextcord.ui.Modal(form["title"], custom_id=custom_id, timeout=900, auto_defer=False)
    for field in form["fields"]:
        modal.add_item(
            nextcord.ui.TextInput(
                label=field["label"],
                custom_id=field["id"],
                style=nextcord.TextInputStyle[field.get("style", "short")],
                placeholder=field.get("placeholder"),
                default_value=field.get("value"),
                required=field.get("required", True),
                min_length=field.get("min_length", 0),
                max_length=field.get("max_length", 4000),
            )
        )
    return modal


def disabled_view(message: nextcord.Message) -> nextcord.ui.View | None:
    """The buttons and menus of a message, greyed out (same rows)."""
    view = nextcord.ui.View(timeout=None, prevent_update=False)
    for row, component in enumerate(message.components):
        for child in getattr(component, "children", [component]):
            item = _component_to_item(child)
            item.row = row
            if hasattr(item, "disabled"):
                item.disabled = True
            view.add_item(item)
    return view if view.children else None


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
    select: dict[str, Any] | None = None,
    delete_after: float | None = None,
) -> list[str]:
    """Verstuur naar kanalen (of gebruikers via DM). Geeft de bericht-ID's terug."""
    check_layout(buttons, select)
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
                    view=build_view(buttons, select),
                    delete_after=delete_after or None,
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
    _remember(client, sent, buttons, select)
    return sent


def _remember(client: nextcord.Client, sent: Any, buttons: list | None, select: dict | None) -> None:
    """Sent buttons and menus go to the rights panel (and forms are kept for their clicks)."""
    if not sent or (known := getattr(client, "known", None)) is None:
        return
    items = list(buttons or [])
    if select:
        items.append({"custom_id": select["custom_id"], "label": select.get("placeholder") or select["custom_id"]})
    if items:
        known.add(items)


async def _fetch_message(client: nextcord.Client, channel_id: str, message_id: str) -> nextcord.Message:
    try:
        target = int(str(channel_id).strip())
        channel = client.get_channel(target) or await client.fetch_channel(target)
        return await channel.fetch_message(int(str(message_id).strip()))
    except (ValueError, nextcord.HTTPException, OSError) as err:
        raise _edit_error(err) from err


def _edit_error(err: Exception) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="edit_failed",
        translation_placeholders={"error": str(err)},
    )


async def async_edit(
    hass: HomeAssistant,
    client: nextcord.Client,
    channel_id: str,
    message_id: str,
    *,
    message: str | None = None,
    embed: dict[str, Any] | None = None,
    buttons: list[dict[str, Any]] | None = None,
    select: dict[str, Any] | None = None,
    disable_buttons: bool = False,
) -> None:
    """Change a message of the bot. ``None`` keeps that part; an empty list or ``{}`` removes it."""
    msg = await _fetch_message(client, channel_id, message_id)
    kwargs: dict[str, Any] = {}
    if message is not None:
        kwargs["content"] = message[:MAX_MESSAGE] or None
    if embed is not None:
        kwargs["embeds"] = build_embed(embed)
    if disable_buttons:
        kwargs["view"] = disabled_view(msg)
    elif buttons is not None or select is not None:
        check_layout(buttons, select)
        kwargs["view"] = build_view(buttons, select)
    if not kwargs:
        return
    try:
        await asyncio.wait_for(msg.edit(**kwargs), timeout=30)
    except (nextcord.HTTPException, asyncio.TimeoutError, OSError) as err:
        raise _edit_error(err) from err
    if not disable_buttons:
        _remember(client, [msg.id], buttons, select)


async def async_delete(client: nextcord.Client, channel_id: str, message_id: str) -> None:
    """Delete a message of the bot; an already deleted message is fine."""
    try:
        msg = await _fetch_message(client, channel_id, message_id)
    except HomeAssistantError as err:
        if isinstance(err.__cause__, nextcord.NotFound):
            return
        raise
    try:
        await asyncio.wait_for(msg.delete(), timeout=30)
    except nextcord.NotFound:
        return
    except (nextcord.HTTPException, asyncio.TimeoutError, OSError) as err:
        raise _edit_error(err) from err
