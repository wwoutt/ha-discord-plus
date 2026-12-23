"""Device triggers for the Discord Plus device: "button pressed", "message", "reaction", …

They listen to the same bus events as an event trigger, so only inputs that passed the rights
check (or, for "denied", refused ones) trigger. ``custom_id`` narrows a button/select/form
trigger to one ``custom_id``.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.device_automation import DEVICE_TRIGGER_BASE_SCHEMA
from homeassistant.components.homeassistant.triggers import event as event_trigger
from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_PLATFORM, CONF_TYPE
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.trigger import TriggerActionType, TriggerInfo
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, EVENT_BUTTON, EVENT_COMMAND, EVENT_DENIED, EVENT_MESSAGE, EVENT_POLL, EVENT_REACTION

CONF_CUSTOM_ID = "custom_id"
TRIGGERS = {
    "button": EVENT_BUTTON,
    "poll_vote": EVENT_POLL,
    "message": EVENT_MESSAGE,
    "reaction": EVENT_REACTION,
    "command": EVENT_COMMAND,
    "denied": EVENT_DENIED,
}
# The event field that ``custom_id`` matches, per trigger type.
ID_FIELD = {"button": "custom_id", "poll_vote": "custom_id", "reaction": "reaction_id", "command": "command"}

TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend(
    {
        vol.Required(CONF_TYPE): vol.In(TRIGGERS),
        vol.Optional(CONF_CUSTOM_ID): cv.string,
    }
)


def _is_bot_device(hass: HomeAssistant, device_id: str) -> bool:
    device = dr.async_get(hass).async_get(device_id)
    return device is not None and any(
        domain == DOMAIN and "_guild_" not in ident for domain, ident in device.identifiers
    )


async def async_get_triggers(hass: HomeAssistant, device_id: str) -> list[dict[str, Any]]:
    if not _is_bot_device(hass, device_id):
        return []
    return [
        {CONF_PLATFORM: "device", CONF_DOMAIN: DOMAIN, CONF_DEVICE_ID: device_id, CONF_TYPE: kind}
        for kind in TRIGGERS
    ]


async def async_get_trigger_capabilities(hass: HomeAssistant, config: ConfigType) -> dict[str, vol.Schema]:
    if config[CONF_TYPE] not in ID_FIELD:
        return {}
    return {"extra_fields": vol.Schema({vol.Optional(CONF_CUSTOM_ID): cv.string})}


async def async_attach_trigger(
    hass: HomeAssistant, config: ConfigType, action: TriggerActionType, trigger_info: TriggerInfo
) -> CALLBACK_TYPE:
    kind = config[CONF_TYPE]
    event_data: dict[str, Any] = {}
    if (wanted := config.get(CONF_CUSTOM_ID)) and kind in ID_FIELD:
        event_data[ID_FIELD[kind]] = wanted
    event_config = event_trigger.TRIGGER_SCHEMA(
        {
            event_trigger.CONF_PLATFORM: "event",
            event_trigger.CONF_EVENT_TYPE: TRIGGERS[kind],
            event_trigger.CONF_EVENT_DATA: event_data,
        }
    )
    return await event_trigger.async_attach_trigger(
        hass, event_config, action, trigger_info, platform_type="device"
    )
