"""Gedeelde verzendlogica: tekst, bijlagen, embeds, knoppen, menu's, polls en layouts."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import io
import logging
import os
from typing import Any

import aiohttp
import nextcord
from nextcord.http import Route
from nextcord.ui.view import _component_to_item
import voluptuous as vol
from yarl import URL

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv
from homeassistant.util import dt as dt_util, slugify

from .const import DOMAIN, MAX_DOWNLOAD_BYTES, MAX_MESSAGE
from .entity_rights import PREFIX, control_id
from .layout import (
    FLAG_LAYOUT,
    FLAG_SILENT,
    POLL_SCHEMA,
    disable_components,
    layout_items,
    layout_payload,
    layout_schema,
    poll_payload,
)
from .media import CHART_SCHEMA, MEDIA_PREFIX, TTS_SCHEMA, camera_images, chart_image, media_path, tts_audio

_LOGGER = logging.getLogger(__name__)

STYLES = {
    "primary": nextcord.ButtonStyle.primary,
    "secondary": nextcord.ButtonStyle.secondary,
    "success": nextcord.ButtonStyle.success,
    "danger": nextcord.ButtonStyle.danger,
}
MAX_ROWS = 5
MAX_REACTIONS = 20
MAX_FORM_FILES = 10
SELECT_TYPES = {"string": 3, "user": 5, "role": 6, "mentionable": 7, "channel": 8}
MAX_MENTIONS = 25


def _url(value: Any) -> str:
    url = cv.string(value).strip()
    if not url.startswith(("https://", "http://", "discord://")):
        raise vol.Invalid("A link button needs a web address (https://...)")
    return url

def _entity_button(button: dict[str, Any]) -> dict[str, Any]:
    """Bedieningsknop: ``entity_id`` + ``action`` wordt custom_id ``dp:<actie>:<entity_id>``.

    A link button (``url``) opens a website: no custom_id, no event, no rights needed.
    """
    if "url" in button:
        if any(k in button for k in ("custom_id", "entity_id", "action", "form")):
            raise vol.Invalid("A link button (url) has no custom_id, entity_id, action or form")
        return button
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
        kind = field.get("type", "text")
        if (kind == "select") != bool(field.get("options")):
            raise vol.Invalid("A form field of type select needs options (and only that type has them)")
        if kind == "select" and field.get("max_values", 1) > len(field["options"]):
            raise vol.Invalid("max_values of a form field is more than its options")
        if kind == "file" and field.get("max_values", 1) > MAX_FORM_FILES:
            raise vol.Invalid(f"A file field takes at most {MAX_FORM_FILES} files")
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
                            # select: choose from options; file: upload (the event gets the URLs)
                            vol.Optional("type", default="text"): vol.In(["text", "select", "file"]),
                            vol.Optional("options"): vol.All(
                                cv.ensure_list, [vol.All(cv.string, vol.Length(min=1, max=100))],
                                vol.Length(min=1, max=25),
                            ),
                            vol.Optional("max_values", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=25)),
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
            vol.Optional("url"): _url,
            vol.Optional("row"): vol.All(vol.Coerce(int), vol.Range(min=0, max=MAX_ROWS - 1)),
            vol.Optional("entity_id"): cv.entity_id,
            vol.Optional("action"): cv.string,
            vol.Optional("style", default="secondary"): vol.In(list(STYLES)),
            vol.Optional("emoji"): cv.string,
            vol.Optional("form"): FORM_SCHEMA,
            # Seconds before the same user may use this button again.
            vol.Optional("cooldown"): vol.All(vol.Coerce(int), vol.Range(min=1, max=86400)),
        }
    ),
    _entity_button,
)
BUTTONS_SCHEMA = vol.All(cv.ensure_list, [BUTTON_SCHEMA], vol.Length(max=25))


def _select_check(select: dict[str, Any]) -> dict[str, Any]:
    if str(select["custom_id"]).startswith(PREFIX):
        raise vol.Invalid(f"custom_id may not start with '{PREFIX}' (reserved)")
    if select["type"] != "string":
        # Discord fills the list (users, roles or channels); no options of our own.
        if select["options"]:
            raise vol.Invalid(f"A select menu of type {select['type']} has no options")
        if select["min_values"] > select["max_values"]:
            raise vol.Invalid("Need min_values <= max_values")
        return select
    if not select["options"]:
        raise vol.Invalid("A select menu needs options")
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
            vol.Optional("type", default="string"): vol.In(list(SELECT_TYPES)),
            vol.Optional("placeholder"): vol.All(cv.string, vol.Length(max=150)),
            vol.Optional("options", default=list): vol.All(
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
                vol.Length(max=25),
            ),
            vol.Optional("min_values", default=1): vol.All(vol.Coerce(int), vol.Range(min=0, max=25)),
            vol.Optional("max_values", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=25)),
        }
    ),
    _select_check,
)
DELETE_AFTER = vol.All(vol.Coerce(float), vol.Range(min=1, max=7 * 24 * 3600))
LAYOUT_SCHEMA = layout_schema(BUTTON_SCHEMA, BUTTONS_SCHEMA, SELECT_SCHEMA)
MAX_BUTTONS_WITH_SELECT = 20  # a select menu takes one of the 5 rows


def button_rows(buttons: list[dict[str, Any]]) -> list[int]:
    """Row of every button: its own ``row``, else 5 per row in the order given."""
    return [btn["row"] if "row" in btn else i // 5 for i, btn in enumerate(buttons)]


def check_layout(buttons: list | None, select: dict | None) -> None:
    """Discord has 5 rows of at most 5 buttons; a select menu takes a row of its own."""
    buttons = buttons or []
    rows = button_rows(buttons)
    error = None
    if any(rows.count(r) > 5 for r in set(rows)):
        error = "at most 5 buttons per row"
    elif select and (len(buttons) > MAX_BUTTONS_WITH_SELECT or max(rows, default=-1) >= MAX_ROWS - 1):
        error = f"at most {MAX_BUTTONS_WITH_SELECT} buttons (rows 0 to 3) with a select menu"
    if error:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="invalid_select" if select else "invalid_buttons",
            translation_placeholders={"error": error},
        )


def _color(value: Any) -> int:
    """Embed colour: a number, or a hex colour such as ``#1ABC9C``."""
    if isinstance(value, str) and value.strip().startswith("#"):
        return int(value.strip()[1:], 16)
    return int(value)


def _timestamp(value: Any) -> str:
    """``true`` or ``now``: the moment of sending; else a date and time (HA time zone if none)."""
    if value is True or str(value).strip().lower() == "now":
        return "now"
    parsed = dt_util.parse_datetime(str(value))
    if parsed is None:
        raise vol.Invalid("timestamp is true, now, or a date and time such as 2026-12-24 18:00")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_util.get_default_time_zone())
    return dt_util.as_utc(parsed).isoformat()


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
        vol.Optional("timestamp"): _timestamp,
    },
    extra=vol.ALLOW_EXTRA,
)
EMBEDS_SCHEMA = vol.All(cv.ensure_list, [EMBED_SCHEMA], vol.Length(min=1, max=10))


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
    if stamp := embedding.get("timestamp"):
        embed.timestamp = dt_util.utcnow() if stamp == "now" else dt_util.parse_datetime(stamp)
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
    rows = button_rows(buttons)
    view = nextcord.ui.View(timeout=None, prevent_update=False)
    for btn, row in zip(buttons, rows):
        if btn.get("url"):
            item = nextcord.ui.Button(label=btn["label"], url=btn["url"], emoji=btn.get("emoji"), row=row)
        else:
            item = nextcord.ui.Button(
                label=btn["label"],
                custom_id=btn["custom_id"],
                style=STYLES[btn.get("style", "secondary")],
                emoji=btn.get("emoji"),
                row=row,
            )
        view.add_item(item)
    if select and select.get("type", "string") != "string":
        kind = {"user": nextcord.ui.UserSelect, "role": nextcord.ui.RoleSelect,
                "channel": nextcord.ui.ChannelSelect, "mentionable": nextcord.ui.MentionableSelect}
        view.add_item(
            kind[select["type"]](
                custom_id=select["custom_id"],
                placeholder=select.get("placeholder"),
                min_values=select["min_values"],
                max_values=select["max_values"],
                row=max(rows, default=-1) + 1,
            )
        )
    elif select:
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
                row=max(rows, default=-1) + 1,
            )
        )
    return view


def is_raw_form(form: dict[str, Any]) -> bool:
    """A form with a choice list or file upload: nextcord 3.1 cannot build those parts."""
    return any(f.get("type", "text") != "text" for f in form["fields"])


def form_payload(custom_id: str, form: dict[str, Any]) -> dict[str, Any]:
    """Modal with label parts (type 18) around a text input, select menu or file upload."""
    components = []
    for field in form["fields"]:
        kind = field.get("type", "text")
        required = field.get("required", True)
        if kind == "select":
            inner: dict[str, Any] = {
                "type": 3,
                "custom_id": field["id"],
                "options": [{"label": o, "value": o} for o in field["options"]],
                "min_values": 1 if required else 0,
                "max_values": field.get("max_values", 1),
                "required": required,
            }
        elif kind == "file":
            inner = {
                "type": 19,
                "custom_id": field["id"],
                "min_values": 1 if required else 0,
                "max_values": field.get("max_values", 1),
                "required": required,
            }
        else:
            inner = {
                "type": 4,
                "custom_id": field["id"],
                "style": 2 if field.get("style") == "paragraph" else 1,
                "required": required,
                "min_length": field.get("min_length", 0),
                "max_length": field.get("max_length", 4000),
            }
            if field.get("placeholder"):
                inner["placeholder"] = field["placeholder"]
            if field.get("value"):
                inner["value"] = field["value"]
        components.append({"type": 18, "label": field["label"], "component": inner})
    return {"custom_id": custom_id, "title": form["title"], "components": components}


async def send_raw_form(interaction: nextcord.Interaction, custom_id: str, form: dict[str, Any]) -> None:
    """Answer a click with a raw modal (not kept by nextcord: its submit comes via on_interaction)."""
    from nextcord.webhook.async_ import async_context  # noqa: PLC0415

    await async_context.get().create_interaction_response(
        interaction.id,
        interaction.token,
        session=interaction._session,  # noqa: SLF001
        type=nextcord.InteractionResponseType.modal.value,
        data=form_payload(custom_id, form),
    )
    interaction.response._responded = True  # noqa: SLF001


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
            if path.startswith(MEDIA_PREFIX):  # "My media" of Home Assistant itself
                if (full := media_path(hass, path)) is None or not os.path.isfile(full):
                    _LOGGER.warning("Not a file in My media: %s", path)
                    continue
                with open(full, "rb") as fh:
                    out.append((fh.read(), os.path.basename(full)))
                continue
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


# Extra options of send_message and notify (data:), each checked on its own.
SEND_OPTIONS: dict[str, Any] = {
    "embeds": EMBEDS_SCHEMA,
    "camera": cv.entities_domain("camera"),
    "chart": CHART_SCHEMA,
    "tts": TTS_SCHEMA,
    "poll": POLL_SCHEMA,
    "layout": LAYOUT_SCHEMA,
    "silent": cv.boolean,
    "reply_to": vol.All(cv.string, vol.Match(r"^\d{17,20}$")),
    "thread_name": vol.All(cv.string, vol.Length(min=1, max=100)),
    "mentions": vol.All(cv.ensure_list, [cv.string], vol.Length(max=MAX_MENTIONS)),
    "reactions": vol.All(cv.ensure_list, [cv.string], vol.Length(min=1, max=MAX_REACTIONS)),
    "pin": cv.boolean,
    # Reactions on this message fire discord_plus_reaction; this is their custom_id for the rights.
    "reaction_id": vol.All(cv.string, vol.Length(min=1, max=100), vol.Match(rf"^(?!{PREFIX})", msg="reserved prefix")),
    # Buttons and menus stop working after this many seconds, or after the first click.
    "expires": vol.All(vol.Coerce(int), vol.Range(min=10, max=30 * 86400)),
    "once": cv.boolean,
    "show_choice": cv.boolean,
}


def option_error(option: str, error: Any) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="invalid_option",
        translation_placeholders={"option": option, "error": str(error)},
    )


@dataclass(frozen=True)
class Sent:
    """Where a message landed (a DM has a channel of its own)."""

    channel_id: str
    message_id: str


# One lock per channel: messages to the same channel arrive in the order they were sent.
# nextcord itself waits when Discord says "slow down" (rate limits).
_LOCKS: dict[int, asyncio.Lock] = {}


def _lock(channel_id: int) -> asyncio.Lock:
    if (lock := _LOCKS.get(channel_id)) is None:
        lock = _LOCKS[channel_id] = asyncio.Lock()
    return lock


def mention_parts(mentions: list[str] | None) -> tuple[str, nextcord.AllowedMentions | None]:
    """Text in front of the message and who may be pinged: only those mentioned here.

    ``123…`` or ``<@123…>`` is a user, ``role:123…`` or ``<@&123…>`` a role, ``everyone`` and
    ``here`` ping the whole channel. Without ``mentions`` nothing changes (Discord's default).
    """
    if not mentions:
        return "", None
    users: list[int] = []
    roles: list[int] = []
    words: list[str] = []
    everyone = False
    for raw in mentions:
        item = str(raw).strip()
        bare = item.strip("<>@!")
        if item.lstrip("@") in ("everyone", "here"):
            everyone = True
            words.append("@" + item.lstrip("@"))
        elif item.startswith(("role:", "<@&")):
            role = item.removeprefix("role:").strip("<>@&")
            if not role.isdigit():
                raise option_error("mentions", f"not a role ID: {item}")
            roles.append(int(role))
            words.append(f"<@&{role}>")
        elif bare.isdigit():
            users.append(int(bare))
            words.append(f"<@{bare}>")
        else:
            raise option_error("mentions", f"not a user ID, role:ID, everyone or here: {item}")
    allowed = nextcord.AllowedMentions(
        everyone=everyone,
        users=[nextcord.Object(u) for u in users],
        roles=[nextcord.Object(r) for r in roles],
        replied_user=False,
    )
    return " ".join(dict.fromkeys(words)) + " ", allowed


async def _channel(client: nextcord.Client, target_id: int) -> Any:
    """Channel, thread or user (as their DM channel); None if Discord does not know it."""
    channel = client.get_channel(target_id)
    if channel is None:
        try:
            channel = await client.fetch_channel(target_id)
        except nextcord.NotFound:
            try:
                channel = await client.fetch_user(target_id)
            except nextcord.NotFound:
                return None
    if isinstance(channel, nextcord.User):
        channel = channel.dm_channel or await channel.create_dm()
    return channel


async def _raw_send(
    client: nextcord.Client, channel: Any, payload: dict[str, Any], files: list[nextcord.File]
) -> nextcord.Message:
    """Send JSON that nextcord cannot build itself (polls, layouts)."""
    route = Route("POST", "/channels/{channel_id}/messages", channel_id=channel.id)
    try:
        if files:
            payload["attachments"] = [{"id": i, "filename": f.filename} for i, f in enumerate(files)]
            form = [
                {"name": f"files[{i}]", "value": f.fp, "filename": f.filename,
                 "content_type": "application/octet-stream"}
                for i, f in enumerate(files)
            ]
            form.append({"name": "payload_json", "value": nextcord.utils.to_json(payload)})
            data = await client.http.request(route, form=form, files=files)
        else:
            data = await client.http.request(route, json=payload)
    finally:
        for f in files:
            f.close()
    return client._connection.create_message(channel=channel, data=data)


async def _extras(msg: nextcord.Message, thread_name: str | None, reactions: list[str], pin: bool) -> None:
    """Thread, reactions and pin after sending. A missing Discord permission is logged, not fatal."""
    for what, action in (
        ("thread", (lambda: msg.create_thread(name=thread_name)) if thread_name else None),
        *(("reaction", (lambda e=e: msg.add_reaction(e))) for e in reactions),
        ("pin", msg.pin if pin else None),
    ):
        if action is None:
            continue
        try:
            await asyncio.wait_for(action(), timeout=30)
        except (nextcord.HTTPException, asyncio.TimeoutError, OSError, AttributeError, TypeError) as err:
            _LOGGER.warning("Could not add the %s to message %s: %s", what, msg.id, err)


async def async_attachments(
    hass: HomeAssistant,
    *,
    images: list[str] | None = None,
    urls: list[str] | None = None,
    verify_ssl: bool = True,
    camera: list[str] | None = None,
    chart: dict[str, Any] | None = None,
    tts: dict[str, Any] | None = None,
) -> list[tuple[bytes, str]]:
    attachments = await _read_images(hass, images or [])
    for url in urls or []:
        if (item := await _download(hass, url, verify_ssl)) is not None:
            attachments.append(item)
    if camera:
        attachments += await camera_images(hass, camera)
    if chart:
        attachments.append(await chart_image(hass, chart))
    if tts:
        attachments.append(await tts_audio(hass, tts))
    seen: dict[str, int] = {}
    out = []
    for data, name in attachments:  # Discord needs a different name for every file
        stem, ext = os.path.splitext(name)
        seen[name] = seen.get(name, 0) + 1
        out.append((data, name if seen[name] == 1 else f"{stem}_{seen[name]}{ext}"))
    return out


async def async_send(hass: HomeAssistant, client: nextcord.Client, targets: list[str | int], message: str, **kwargs: Any) -> list[str]:
    """Verstuur naar kanalen (of gebruikers via DM). Geeft de bericht-ID's terug."""
    return [s.message_id for s in await async_send_detail(hass, client, targets, message, **kwargs)]


async def async_send_detail(
    hass: HomeAssistant,
    client: nextcord.Client,
    targets: list[str | int],
    message: str,
    *,
    images: list[str] | None = None,
    urls: list[str] | None = None,
    verify_ssl: bool = True,
    embed: dict[str, Any] | None = None,
    embeds: list[dict[str, Any]] | None = None,
    buttons: list[dict[str, Any]] | None = None,
    select: dict[str, Any] | None = None,
    delete_after: float | None = None,
    camera: list[str] | None = None,
    chart: dict[str, Any] | None = None,
    tts: dict[str, Any] | None = None,
    poll: dict[str, Any] | None = None,
    layout: list[dict[str, Any]] | None = None,
    silent: bool = False,
    reply_to: str | None = None,
    thread_name: str | None = None,
    mentions: list[str] | None = None,
    reactions: list[str] | None = None,
    pin: bool = False,
    reaction_id: str | None = None,
    expires: int | None = None,
    once: bool = False,
    show_choice: bool = False,
) -> list[Sent]:
    """Send to channels, threads or users (DM). Returns where every message landed."""
    if layout and (buttons or select or embed or embeds):
        raise option_error("layout", "put text, buttons and menus in the layout instead of message, embed, buttons or select")
    if layout and poll:
        raise option_error("poll", "a poll cannot be sent with a layout")
    if not layout:
        check_layout(buttons, select)
    all_embeds = build_embed(embed) + [e for one in embeds or [] for e in build_embed(one)]
    if len(all_embeds) > 10:
        raise option_error("embeds", "at most 10 embeds per message")
    prefix, allowed = mention_parts(mentions)
    text = (prefix + (message or "")).strip()
    attachments = await async_attachments(
        hass, images=images, urls=urls, verify_ssl=verify_ssl, camera=camera, chart=chart, tts=tts
    )
    components = None
    if layout:
        blocks = ([{"text": text[:4000]}] if text else []) + layout
        try:
            components = layout_payload(blocks, [name for _, name in attachments])
        except vol.Invalid as err:
            raise option_error("layout", err) from err
    flags = FLAG_SILENT if silent else 0
    deletes = getattr(client, "deletes", None)

    sent: list[Sent] = []
    for target in targets:
        try:
            target_id = int(str(target).strip())
        except ValueError:
            _LOGGER.warning("Invalid target ID: %s", target)
            continue
        files = [nextcord.File(io.BytesIO(data), filename=name) for data, name in attachments]
        try:
            channel = await _channel(client, target_id)
            if channel is None:
                _LOGGER.warning("Channel/user not found: %s", target_id)
                continue
            channel_id = getattr(channel, "id", target_id)
            reference = (
                nextcord.MessageReference(
                    message_id=int(reply_to), channel_id=channel_id, fail_if_not_exists=False
                )
                if reply_to
                else None
            )
            async with _lock(channel_id):
                if poll or layout:
                    payload: dict[str, Any] = {"flags": flags | (FLAG_LAYOUT if layout else 0)}
                    if layout:
                        payload["components"] = components
                    else:
                        payload["poll"] = poll_payload(poll)
                        if text:
                            payload["content"] = text[:MAX_MESSAGE]
                        if all_embeds:
                            payload["embeds"] = [e.to_dict() for e in all_embeds]
                        if view := build_view(buttons, select):
                            payload["components"] = view.to_components()
                    if allowed:
                        payload["allowed_mentions"] = allowed.to_dict()
                    if reference:
                        payload["message_reference"] = reference.to_message_reference_dict()
                    msg = await asyncio.wait_for(_raw_send(client, channel, payload, files), timeout=30)
                else:
                    kwargs: dict[str, Any] = {}
                    if allowed:
                        kwargs["allowed_mentions"] = allowed
                    if reference:
                        kwargs["reference"] = reference
                    if silent:
                        kwargs["flags"] = nextcord.MessageFlags(suppress_notifications=True)
                    msg = await asyncio.wait_for(
                        channel.send(
                            content=text[:MAX_MESSAGE] or None,
                            files=files or None,
                            embeds=all_embeds or None,
                            view=build_view(buttons, select),
                            delete_after=(delete_after or None) if deletes is None else None,
                            **kwargs,
                        ),
                        timeout=30,
                    )
                if delete_after and deletes is not None:
                    deletes.add(msg.channel.id, msg.id, delete_after)  # also after a restart
                elif delete_after and (poll or layout):
                    await msg.delete(delay=delete_after)
                await _extras(msg, thread_name, list(reactions or []), pin)
            sent.append(Sent(str(getattr(getattr(msg, "channel", None), "id", channel_id)), str(msg.id)))
        except (nextcord.HTTPException, asyncio.TimeoutError, OSError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="send_failed",
                translation_placeholders={"error": str(err)},
            ) from err
    _remember(client, [s.message_id for s in sent], buttons, select, poll=poll, layout=layout)
    if (inputs := getattr(client, "inputs", None)) is not None and (reaction_id or expires or once or show_choice):
        for s in sent:
            inputs.add(s.message_id, reaction_id=reaction_id, expires=expires, once=once, show_choice=show_choice)
        if reaction_id and (known := getattr(client, "known", None)) is not None:
            known.add([{"custom_id": reaction_id, "label": f"{text[:60]} (reactions)" if text else reaction_id}])
    return sent


def _remember(
    client: nextcord.Client,
    sent: Any,
    buttons: list | None,
    select: dict | None,
    *,
    poll: dict | None = None,
    layout: list | None = None,
) -> None:
    """Sent buttons and menus go to the rights panel (and forms are kept for their clicks)."""
    if not sent:
        return
    if poll and (polls := getattr(client, "polls", None)) is not None:
        for message_id in sent:
            polls.add(str(message_id), poll)
    if (known := getattr(client, "known", None)) is None:
        return
    items = [b for b in buttons or [] if b.get("custom_id")]
    if select:
        items.append({"custom_id": select["custom_id"], "label": select.get("placeholder") or select["custom_id"]})
    if poll:
        items.append({"custom_id": poll["custom_id"], "label": poll["question"]})
    if layout:
        items += layout_items(layout)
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


def is_layout(msg: nextcord.Message) -> bool:
    return bool(getattr(getattr(msg, "flags", None), "value", 0) & FLAG_LAYOUT)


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
    append: str | None = None,
    layout: list[dict[str, Any]] | None = None,
    pin: bool | None = None,
    reactions: list[str] | None = None,
    end_poll: bool = False,
) -> None:
    """Change a message of the bot. ``None`` keeps that part; an empty list or ``{}`` removes it."""
    msg = await _fetch_message(client, channel_id, message_id)
    if append:
        base = msg.content if message is None else message
        message = f"{base}\n{append}" if base else append
    kwargs: dict[str, Any] = {}
    raw: dict[str, Any] = {}
    if message is not None:
        kwargs["content"] = message[:MAX_MESSAGE] or None
    if embed is not None:
        kwargs["embeds"] = build_embed(embed)
    if layout:
        if kwargs:
            raise option_error("layout", "put the text in the layout instead of message or embed")
        files = [a.filename for a in getattr(msg, "attachments", None) or []]
        try:
            raw = {"components": layout_payload(layout, files), "flags": FLAG_LAYOUT}
        except vol.Invalid as err:
            raise option_error("layout", err) from err
    elif disable_buttons and is_layout(msg):
        current = await client.http.get_message(msg.channel.id, msg.id)
        raw = {"components": disable_components(current.get("components") or [])}
    elif disable_buttons:
        kwargs["view"] = disabled_view(msg)
    elif buttons is not None or select is not None:
        check_layout(buttons, select)
        kwargs["view"] = build_view(buttons, select)
    try:
        if raw:
            await asyncio.wait_for(client.http.edit_message(msg.channel.id, msg.id, **raw), timeout=30)
        elif kwargs:
            await asyncio.wait_for(msg.edit(**kwargs), timeout=30)
        if end_poll:
            route = Route(
                "POST", "/channels/{channel_id}/polls/{message_id}/expire",
                channel_id=msg.channel.id, message_id=msg.id,
            )
            await asyncio.wait_for(client.http.request(route), timeout=30)
        if pin is not None:
            await asyncio.wait_for(msg.pin() if pin else msg.unpin(), timeout=30)
        for emoji in reactions or []:
            await asyncio.wait_for(msg.add_reaction(emoji), timeout=30)
    except (nextcord.HTTPException, asyncio.TimeoutError, OSError) as err:
        raise _edit_error(err) from err
    if layout:
        _remember(client, [msg.id], None, None, layout=layout)
    elif not disable_buttons:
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
