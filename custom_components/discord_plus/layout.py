"""Discord's newer message parts that nextcord 3.1 does not know: polls and layouts.

Both are sent as raw JSON (see ``sender._raw_send``). A layout uses Discord's "Components V2":
text blocks, separators, image galleries, sections with a button or picture, and coloured
containers. Buttons and menus in a layout are clicked like any other (``on_interaction``).
"""

from __future__ import annotations

import re
from typing import Any, Callable

import voluptuous as vol

import homeassistant.helpers.config_validation as cv

from .entity_rights import PREFIX

FLAG_SILENT = 1 << 12  # SUPPRESS_NOTIFICATIONS
FLAG_LAYOUT = 1 << 15  # IS_COMPONENTS_V2
MAX_LAYOUT_COMPONENTS = 40
MAX_LAYOUT_TEXT = 4000
BUTTON_STYLES = {"primary": 1, "secondary": 2, "success": 3, "danger": 4, "link": 5}

_CUSTOM_EMOJI = re.compile(r"^<(a?):([A-Za-z0-9_]+):(\d+)>$")


def emoji_payload(emoji: str | None) -> dict[str, Any] | None:
    """``🍕`` or a custom emoji ``<:name:123>`` as Discord's emoji object."""
    if not emoji:
        return None
    if match := _CUSTOM_EMOJI.match(emoji.strip()):
        return {"id": match[3], "name": match[2], "animated": bool(match[1])}
    return {"name": emoji.strip()}


def _not_reserved(custom_id: str) -> str:
    if str(custom_id).startswith(PREFIX):
        raise vol.Invalid(f"custom_id may not start with '{PREFIX}' (reserved)")
    return custom_id


def _answer(value: Any) -> dict[str, Any]:
    return {"text": value} if isinstance(value, (str, int, float)) else value


POLL_SCHEMA = vol.Schema(
    {
        vol.Required("question"): vol.All(cv.string, vol.Length(min=1, max=300)),
        vol.Required("answers"): vol.All(
            cv.ensure_list,
            [
                vol.All(
                    _answer,
                    vol.Schema(
                        {
                            vol.Required("text"): vol.All(cv.string, vol.Length(min=1, max=55)),
                            vol.Optional("emoji"): cv.string,
                        }
                    ),
                )
            ],
            vol.Length(min=1, max=10),
        ),
        # Without custom_id nobody's vote reaches Home Assistant: rights work per custom_id.
        vol.Required("custom_id"): vol.All(cv.string, vol.Length(min=1, max=100), _not_reserved),
        vol.Optional("duration", default=24): vol.All(vol.Coerce(int), vol.Range(min=1, max=768)),
        vol.Optional("multiple", default=False): cv.boolean,
    }
)


def poll_payload(poll: dict[str, Any]) -> dict[str, Any]:
    answers = []
    for answer in poll["answers"]:
        media: dict[str, Any] = {"text": answer["text"]}
        if emoji := emoji_payload(answer.get("emoji")):
            media["emoji"] = emoji
        answers.append({"poll_media": media})
    return {
        "question": {"text": poll["question"]},
        "answers": answers,
        "duration": poll["duration"],
        "allow_multiselect": poll["multiple"],
        "layout_type": 1,
    }


def poll_answers(poll: dict[str, Any]) -> dict[str, str]:
    """Discord numbers the answers from 1 in the order they were sent."""
    return {str(n): answer["text"] for n, answer in enumerate(poll["answers"], start=1)}


# --- layout ---------------------------------------------------------------------------------

BLOCK_KINDS = ("text", "separator", "images", "buttons", "select", "section", "container")


def _image(value: Any) -> dict[str, Any]:
    item = {"url": value} if isinstance(value, str) else value
    return vol.Schema(
        {
            vol.Required("url"): cv.string,
            vol.Optional("description"): vol.All(cv.string, vol.Length(max=1024)),
            vol.Optional("spoiler", default=False): cv.boolean,
        }
    )(item)


def layout_schema(button_schema: Any, buttons_schema: Any, select_schema: Any) -> Callable[[Any], list]:
    """Validator for ``layout``; the button and menu schemas come from ``sender``."""

    def color(value: Any) -> int:
        if isinstance(value, str) and value.strip().startswith("#"):
            value = int(value.strip()[1:], 16)
        value = int(value)
        if not 0 <= value <= 0xFFFFFF:
            raise vol.Invalid("color must be between 0 and 0xFFFFFF")
        return value

    def block(value: Any, nested: bool) -> dict[str, Any]:
        if isinstance(value, str):
            value = {"text": value}
        if not isinstance(value, dict):
            raise vol.Invalid("Every layout block is an object such as {text: ...}")
        kinds = [k for k in BLOCK_KINDS if k in value]
        if len(kinds) != 1:
            raise vol.Invalid(f"Every layout block needs exactly one of: {', '.join(BLOCK_KINDS)}")
        kind = kinds[0]
        if kind == "text":
            return {"text": vol.All(cv.string, vol.Length(min=1, max=MAX_LAYOUT_TEXT))(value["text"])}
        if kind == "separator":
            sep = value["separator"]
            if sep is True or sep in ("small", "large", "space"):
                return {"separator": "small" if sep is True else sep}
            raise vol.Invalid("separator is true, small, large or space")
        if kind == "images":
            return {"images": vol.All(cv.ensure_list, [_image], vol.Length(min=1, max=10))(value["images"])}
        if kind == "buttons":
            return {"buttons": vol.All(buttons_schema, vol.Length(min=1))(value["buttons"])}
        if kind == "select":
            return {"select": select_schema(value["select"])}
        if kind == "section":
            sec = value["section"]
            if not isinstance(sec, dict):
                raise vol.Invalid("section is an object with text and a button or thumbnail")
            texts = vol.All(cv.ensure_list, [vol.All(cv.string, vol.Length(min=1))], vol.Length(min=1, max=3))(
                sec.get("text")
            )
            if ("button" in sec) == ("thumbnail" in sec):
                raise vol.Invalid("A section needs either a button or a thumbnail")
            out: dict[str, Any] = {"text": texts}
            if "button" in sec:
                out["button"] = button_schema(sec["button"])
            else:
                out["thumbnail"] = _image(sec["thumbnail"])
            return {"section": out}
        if not nested:
            raise vol.Invalid("A container cannot hold another container")
        con = value["container"]
        if isinstance(con, list):
            con = {"blocks": con}
        blocks = vol.All(cv.ensure_list, vol.Length(min=1))(con.get("blocks"))
        out = {"container": [block(b, False) for b in blocks]}
        if "color" in con:
            out["color"] = color(con["color"])
        out["spoiler"] = cv.boolean(con.get("spoiler", False))
        return out

    def validate(value: Any) -> list[dict[str, Any]]:
        blocks = vol.All(cv.ensure_list, vol.Length(min=1))(value)
        return [block(b, True) for b in blocks]

    return validate


def button_payload(button: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"type": 2, "label": button["label"]}
    if button.get("url"):
        out.update(style=BUTTON_STYLES["link"], url=button["url"])
    else:
        out.update(style=BUTTON_STYLES[button.get("style", "secondary")], custom_id=button["custom_id"])
    if emoji := emoji_payload(button.get("emoji")):
        out["emoji"] = emoji
    return out


def select_payload(select: dict[str, Any]) -> dict[str, Any]:
    kind = select.get("type", "string")
    if kind != "string":
        out = {
            "type": {"user": 5, "role": 6, "mentionable": 7, "channel": 8}[kind],
            "custom_id": select["custom_id"],
            "min_values": select["min_values"],
            "max_values": select["max_values"],
        }
        if select.get("placeholder"):
            out["placeholder"] = select["placeholder"]
        return out
    options = []
    for o in select["options"]:
        option = {"label": o["label"], "value": o["value"], "default": o.get("default", False)}
        if o.get("description"):
            option["description"] = o["description"]
        if emoji := emoji_payload(o.get("emoji")):
            option["emoji"] = emoji
        options.append(option)
    out = {
        "type": 3,
        "custom_id": select["custom_id"],
        "options": options,
        "min_values": select["min_values"],
        "max_values": select["max_values"],
    }
    if select.get("placeholder"):
        out["placeholder"] = select["placeholder"]
    return out


def _media_url(url: str, files: set[str], used: set[str]) -> str:
    """A file name of an attachment becomes ``attachment://name``; a web address stays."""
    if "://" in url:
        name = url.removeprefix("attachment://") if url.startswith("attachment://") else None
    else:
        name = url
    if name is None:
        return url
    if name not in files:
        raise vol.Invalid(f"No attachment named '{name}' (add it with images, urls, camera, chart or tts)")
    used.add(name)
    return f"attachment://{name}"


def layout_payload(blocks: list[dict[str, Any]], files: list[str]) -> list[dict[str, Any]]:
    """Discord components for a layout. Attachments not shown in it come last as file blocks.

    Raises ``vol.Invalid`` when Discord's limits (40 parts, 4000 characters) are passed.
    """
    names, used = set(files), set()
    count = [0, 0]  # parts, characters

    def part(payload: dict[str, Any]) -> dict[str, Any]:
        count[0] += 1
        return payload

    def text(content: str) -> dict[str, Any]:
        count[1] += len(content)
        return part({"type": 10, "content": content})

    def build(b: dict[str, Any]) -> list[dict[str, Any]]:
        if "text" in b:
            return [text(b["text"])]
        if "separator" in b:
            kind = b["separator"]
            return [part({"type": 14, "divider": kind != "space", "spacing": 2 if kind == "large" else 1})]
        if "images" in b:
            items = []
            for image in b["images"]:
                item: dict[str, Any] = {"media": {"url": _media_url(image["url"], names, used)}}
                if image.get("description"):
                    item["description"] = image["description"]
                if image.get("spoiler"):
                    item["spoiler"] = True
                items.append(item)
            return [part({"type": 12, "items": items})]
        if "buttons" in b:
            rows = []
            for i in range(0, len(b["buttons"]), 5):
                row = [part(button_payload(btn)) for btn in b["buttons"][i : i + 5]]
                rows.append(part({"type": 1, "components": row}))
            return rows
        if "select" in b:
            return [part({"type": 1, "components": [part(select_payload(b["select"]))]})]
        if "section" in b:
            sec = b["section"]
            if "button" in sec:
                accessory = part(button_payload(sec["button"]))
            else:
                thumb = sec["thumbnail"]
                accessory = part({"type": 11, "media": {"url": _media_url(thumb["url"], names, used)}})
                if thumb.get("description"):
                    accessory["description"] = thumb["description"]
                if thumb.get("spoiler"):
                    accessory["spoiler"] = True
            return [part({"type": 9, "components": [text(t) for t in sec["text"]], "accessory": accessory})]
        children = [c for inner in b["container"] for c in build(inner)]
        con: dict[str, Any] = {"type": 17, "components": children}
        if "color" in b:
            con["accent_color"] = b["color"]
        if b.get("spoiler"):
            con["spoiler"] = True
        return [part(con)]

    out = [c for b in blocks for c in build(b)]
    out += [part({"type": 13, "file": {"url": f"attachment://{name}"}}) for name in files if name not in used]
    if count[0] > MAX_LAYOUT_COMPONENTS:
        raise vol.Invalid(f"A layout has at most {MAX_LAYOUT_COMPONENTS} parts (this one has {count[0]})")
    if count[1] > MAX_LAYOUT_TEXT:
        raise vol.Invalid(f"A layout has at most {MAX_LAYOUT_TEXT} characters of text (this one has {count[1]})")
    return out


def layout_items(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Buttons and menus in a layout, for the rights panel (and the forms of their buttons)."""
    items: list[dict[str, Any]] = []
    for b in blocks:
        if "buttons" in b:
            items += [btn for btn in b["buttons"] if btn.get("custom_id")]
        elif "select" in b:
            sel = b["select"]
            items.append({"custom_id": sel["custom_id"], "label": sel.get("placeholder") or sel["custom_id"]})
        elif "section" in b and b["section"].get("button", {}).get("custom_id"):
            items.append(b["section"]["button"])
        elif "container" in b:
            items += layout_items(b["container"])
    return items


def disable_components(components: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Raw components with every button and menu greyed out (link buttons stay usable)."""
    out = []
    for comp in components:
        comp = dict(comp)
        if comp.get("type") in (2, 3, 5, 6, 7, 8) and comp.get("style") != BUTTON_STYLES["link"]:
            comp["disabled"] = True
        for key in ("components",):
            if isinstance(comp.get(key), list):
                comp[key] = disable_components(comp[key])
        if isinstance(comp.get("accessory"), dict):
            comp["accessory"] = disable_components([comp["accessory"]])[0]
        out.append(comp)
    return out
