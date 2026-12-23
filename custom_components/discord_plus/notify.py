"""Legacy notify-service (notify.<naam>), compatibel met de officiële Discord-integratie.

Extra t.o.v. het origineel: data.buttons voor echte Discord-knoppen.
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.notify import BaseNotificationService, NotifyEntity, NotifyEntityFeature
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from .const import (
    ATTR_BUTTONS,
    ATTR_DELETE_AFTER,
    ATTR_EMBED,
    ATTR_IMAGES,
    ATTR_SELECT,
    ATTR_URLS,
    ATTR_VERIFY_SSL,
    CONF_ENTRY,
    CONF_TARGET,
    DOMAIN,
    SUBENTRY_TARGET,
)
from .people import async_send_people
from .sender import (
    BUTTONS_SCHEMA,
    DELETE_AFTER,
    EMBED_SCHEMA,
    SELECT_SCHEMA,
    SEND_OPTIONS,
    option_error,
)

_LOGGER = logging.getLogger(__name__)

ATTR_TARGET = "target"
ATTR_DATA = "data"


async def async_get_service(
    hass: HomeAssistant,
    config: ConfigType,
    discovery_info: DiscoveryInfoType | None = None,
) -> DiscordPlusNotificationService | None:
    if discovery_info is None:
        return None
    entry = discovery_info[CONF_ENTRY]
    service = DiscordPlusNotificationService(hass, entry)
    entry.async_on_unload(service.async_unregister_services)
    return service


def _validate(schema: vol.Schema, value: Any, error_key: str) -> Any:
    """Check an optional part of ``data``; a mistake becomes a readable error."""
    if not value:
        return None
    try:
        return schema(value)
    except vol.Invalid as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=error_key,
            translation_placeholders={"error": str(err)},
        ) from err


PARALLEL_UPDATES = 0


class DiscordPlusNotificationService(BaseNotificationService):
    def __init__(self, hass: HomeAssistant, entry) -> None:
        self.hass = hass
        self._entry = entry

    async def async_send_message(self, message: str = "", **kwargs: Any) -> None:
        targets = kwargs.get(ATTR_TARGET)
        if not targets:
            _LOGGER.error("No target given")
            return
        data = kwargs.get(ATTR_DATA) or {}
        buttons = _validate(BUTTONS_SCHEMA, data.get(ATTR_BUTTONS), "invalid_buttons")
        embed = _validate(EMBED_SCHEMA, data.get(ATTR_EMBED), "invalid_embed")
        select = _validate(SELECT_SCHEMA, data.get(ATTR_SELECT), "invalid_select")
        delete_after = _validate(DELETE_AFTER, data.get(ATTR_DELETE_AFTER), "invalid_delete_after")
        options = {}
        for key, schema in SEND_OPTIONS.items():
            if key in data:
                try:
                    options[key] = schema(data[key])
                except vol.Invalid as err:
                    raise option_error(key, err) from err

        client = getattr(self._entry, "runtime_data", None)
        if client is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="not_connected")

        await async_send_people(
            self.hass,
            client,
            targets if isinstance(targets, list) else [targets],
            message,
            # One path or URL without a list is fine too (cv.ensure_list).
            images=[str(p) for p in cv.ensure_list(data.get(ATTR_IMAGES))],
            urls=[str(u) for u in cv.ensure_list(data.get(ATTR_URLS))],
            verify_ssl=data.get(ATTR_VERIFY_SSL, True),
            embed=embed,
            buttons=buttons,
            select=select,
            delete_after=delete_after,
            **options,
        )


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """``notify.*`` entities, one per notify target (subentry) of the entry."""
    for subentry in entry.subentries.values():
        if subentry.subentry_type == SUBENTRY_TARGET:
            async_add_entities(
                [DiscordPlusNotifyEntity(entry, subentry)], config_subentry_id=subentry.subentry_id
            )


class DiscordPlusNotifyEntity(NotifyEntity):
    """Sends text to one Discord channel, user or person (``notify.send_message``)."""

    _attr_supported_features = NotifyEntityFeature.TITLE

    def __init__(self, entry: ConfigEntry, subentry: ConfigSubentry) -> None:
        self._entry = entry
        self._target = subentry.data[CONF_TARGET]
        self._attr_unique_id = subentry.subentry_id
        self._attr_name = subentry.title

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        client = getattr(self._entry, "runtime_data", None)
        if client is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="not_connected")
        text = f"**{title}**\n{message}" if title else message
        await async_send_people(self.hass, client, [self._target], text)
