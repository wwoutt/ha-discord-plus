"""Legacy notify-service (notify.<naam>), compatibel met de officiële Discord-integratie.

Extra t.o.v. het origineel: data.buttons voor echte Discord-knoppen.
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.notify import BaseNotificationService
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from .const import (
    ATTR_BUTTONS,
    ATTR_EMBED,
    ATTR_IMAGES,
    ATTR_URLS,
    ATTR_VERIFY_SSL,
    CONF_ENTRY,
    DOMAIN,
)
from .sender import BUTTONS_SCHEMA, async_send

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
        buttons = None
        if data.get(ATTR_BUTTONS):
            try:
                buttons = BUTTONS_SCHEMA(data[ATTR_BUTTONS])
            except vol.Invalid as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_buttons",
                    translation_placeholders={"error": str(err)},
                ) from err

        client = getattr(self._entry, "runtime_data", None)
        if client is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="not_connected")

        await async_send(
            self.hass,
            client,
            targets if isinstance(targets, list) else [targets],
            message,
            images=data.get(ATTR_IMAGES),
            urls=data.get(ATTR_URLS),
            verify_ssl=data.get(ATTR_VERIFY_SSL, True),
            embed=data.get(ATTR_EMBED),
            buttons=buttons,
        )
