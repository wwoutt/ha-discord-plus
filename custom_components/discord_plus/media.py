"""Attachments made by Home Assistant itself: camera snapshots, history charts, speech (TTS)
and files from "My media" (``media-source://media_source/...``).

Home Assistant components are imported inside the functions, so Discord Plus also loads on a
system without a camera, recorder or TTS.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import partial
import io
import logging
import os
from typing import Any

import voluptuous as vol

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import homeassistant.helpers.config_validation as cv
from homeassistant.util import dt as dt_util, slugify

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

MEDIA_PREFIX = "media-source://media_source/"
CHART_SIZE = (900, 420)
CHART_COLORS = ["#5865F2", "#57F287", "#FEE75C", "#EB459E", "#ED4245"]
CHART_BG, CHART_GRID, CHART_TEXT = "#2B2D31", "#3F4147", "#DBDEE1"

CHART_SCHEMA = vol.Schema(
    {
        vol.Required("entities"): vol.All(cv.entity_ids, vol.Length(min=1, max=len(CHART_COLORS))),
        vol.Optional("hours", default=24): vol.All(vol.Coerce(float), vol.Range(min=0.25, max=24 * 31)),
        vol.Optional("title"): vol.All(cv.string, vol.Length(max=100)),
    }
)
TTS_SCHEMA = vol.Schema(
    {
        vol.Required("message"): vol.All(cv.string, vol.Length(min=1, max=1000)),
        vol.Optional("engine"): cv.string,
        vol.Optional("language"): cv.string,
        vol.Optional("options"): dict,
        vol.Optional("filename", default="speech"): vol.All(cv.string, vol.Length(min=1, max=50)),
    }
)


def _error(key: str, err: Any) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN, translation_key=key, translation_placeholders={"error": str(err)}
    )


def media_path(hass: HomeAssistant, uri: str) -> str | None:
    """``media-source://media_source/local/x.jpg`` → the file under that media folder.

    Only "My media" folders (``media_dirs``); ``..`` cannot leave the folder.
    """
    rest = uri.removeprefix(MEDIA_PREFIX)
    folder, _, path = rest.partition("/")
    base = hass.config.media_dirs.get(folder)
    if not base or not path:
        return None
    base = os.path.realpath(base)
    full = os.path.realpath(os.path.join(base, path))
    return full if full.startswith(base + os.sep) else None


async def camera_images(hass: HomeAssistant, entity_ids: list[str]) -> list[tuple[bytes, str]]:
    """A snapshot per camera. A camera that does not answer is skipped (and logged)."""
    from homeassistant.components import camera  # noqa: PLC0415

    out = []
    for entity_id in entity_ids:
        try:
            image = await camera.async_get_image(hass, entity_id, timeout=10)
        except HomeAssistantError as err:
            _LOGGER.error("No snapshot from %s: %s", entity_id, err)
            continue
        ext = "png" if "png" in (image.content_type or "") else "jpg"
        out.append((image.content, f"{entity_id.split('.', 1)[1]}.{ext}"))
    return out


async def tts_audio(hass: HomeAssistant, spec: dict[str, Any]) -> tuple[bytes, str]:
    """Spoken text as an audio file, made by a TTS engine of Home Assistant."""
    try:
        from homeassistant.components import tts  # noqa: PLC0415
        from homeassistant.components.tts.media_source import generate_media_source_id  # noqa: PLC0415

        media_id = generate_media_source_id(
            hass, spec["message"], engine=spec.get("engine"), language=spec.get("language"),
            options=spec.get("options"),
        )
        ext, data = await tts.async_get_media_source_audio(hass, media_id)
    except (HomeAssistantError, ImportError, KeyError, ValueError) as err:
        raise _error("tts_failed", err) from err
    return data, f"{slugify(spec.get('filename') or 'speech') or 'speech'}.{ext}"


async def chart_image(hass: HomeAssistant, spec: dict[str, Any]) -> tuple[bytes, str]:
    """A line chart (PNG) of the history of up to 5 number sensors."""
    try:
        from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

        instance = get_instance(hass)
    except (ImportError, KeyError) as err:
        raise _error("chart_failed", "the recorder is not running") from err
    end = dt_util.utcnow()
    start = end - timedelta(hours=spec["hours"])
    entity_ids = spec["entities"]
    states = await instance.async_add_executor_job(
        partial(history.get_significant_states, hass, start, end, entity_ids, None, True, False, False, True)
    )
    series = []
    for entity_id in entity_ids:
        points = []
        for state in states.get(entity_id, []):
            try:
                points.append((max(state.last_changed, start), float(state.state)))
            except (TypeError, ValueError):
                continue
        current = hass.states.get(entity_id)
        name = current.name if current else entity_id
        unit = current.attributes.get("unit_of_measurement", "") if current else ""
        series.append((name, unit, points))
    if not any(points for _, _, points in series):
        raise _error("chart_failed", "no number history for these entities")
    data = await hass.async_add_executor_job(_draw_chart, series, start, end, spec.get("title"))
    return data, "chart.png"


def _font(size: int) -> Any:
    from PIL import ImageFont  # noqa: PLC0415

    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # old Pillow without sizes
        return ImageFont.load_default()


def _label(value: float) -> str:
    return f"{value:.0f}" if abs(value) >= 100 else f"{value:.1f}".rstrip("0").rstrip(".")


def _draw_chart(series: list, start: datetime, end: datetime, title: str | None) -> bytes:
    from PIL import Image, ImageDraw  # noqa: PLC0415

    width, height = CHART_SIZE
    img = Image.new("RGB", CHART_SIZE, CHART_BG)
    draw = ImageDraw.Draw(img)
    small, big = _font(14), _font(18)
    left, right, top, bottom = 70, width - 20, 60 if title else 40, height - 40
    if title:
        draw.text((left, 10), title, fill=CHART_TEXT, font=big)

    values = [v for _, _, pts in series for _, v in pts]
    low, high = min(values), max(values)
    if high == low:
        low, high = low - 1, high + 1
    pad = (high - low) * 0.05
    low, high = low - pad, high + pad
    span = (end - start).total_seconds()

    def xy(t: datetime, v: float) -> tuple[float, float]:
        x = left + (t - start).total_seconds() / span * (right - left)
        y = bottom - (v - low) / (high - low) * (bottom - top)
        return x, y

    for i in range(5):  # horizontal grid with values
        v = low + (high - low) * i / 4
        y = xy(start, v)[1]
        draw.line([(left, y), (right, y)], fill=CHART_GRID)
        draw.text((8, y - 8), _label(v), fill=CHART_TEXT, font=small)
    fmt = "%H:%M" if span <= 26 * 3600 else "%d-%m %H:%M"
    for i in range(5):  # times along the bottom (Home Assistant time zone)
        t = start + (end - start) * i / 4
        x = xy(t, low)[0]
        draw.line([(x, top), (x, bottom)], fill=CHART_GRID)
        text = dt_util.as_local(t).strftime(fmt)
        draw.text((min(max(x - 20, left - 30), right - 70), bottom + 10), text, fill=CHART_TEXT, font=small)

    legend_x = left
    for (name, unit, pts), color in zip(series, CHART_COLORS):
        if pts:
            line = []
            for n, (t, v) in enumerate(pts):  # steps: a value holds until the next one
                if n:
                    line.append(xy(t, pts[n - 1][1]))
                line.append(xy(t, v))
            line.append(xy(end, pts[-1][1]))
            draw.line(line, fill=color, width=3)
        last = f" {_label(pts[-1][1])}{unit}" if pts else " –"
        text = f"{name}{last}"
        draw.rectangle([legend_x, top - 22, legend_x + 12, top - 10], fill=color)
        draw.text((legend_x + 18, top - 25), text, fill=CHART_TEXT, font=small)
        legend_x += 30 + int(draw.textlength(text, font=small))

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
