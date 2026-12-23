"""Config flow voor Discord Plus."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import nextcord
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import core_discord_entries, parse_user_ids
from .const import (
    CONF_ALLOWED_USERS,
    CONF_API_TOKEN,
    CONF_LANGUAGE,
    CONF_NOTIFY_NAME,
    CONF_PRESENCE,
    CONF_TARGET,
    DOMAIN,
    SUBENTRY_TARGET,
)
from .i18n import async_get_i18n

AUTO = "auto"
from .people import is_person_id


async def _check_token(token: str) -> str | None:
    client = nextcord.Client(intents=nextcord.Intents.none())
    try:
        await client.login(token)
    except nextcord.LoginFailure:
        return "invalid_auth"
    except (nextcord.HTTPException, OSError):
        return "cannot_connect"
    finally:
        await client.close()
    return None


class DiscordPlusConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors: dict[str, str] = {}
        core = core_discord_entries(self.hass)
        default_name = core[0].data.get("name") or core[0].title if core else "Discord"

        if user_input is not None:
            token = (user_input.get(CONF_API_TOKEN) or "").strip()
            if not token and core:
                # Token overnemen van de officiële integratie (migratie).
                token = core[0].data.get("api_token", "")
            if not parse_user_ids(user_input[CONF_ALLOWED_USERS]):
                errors[CONF_ALLOWED_USERS] = "no_users"
            elif not token:
                errors["base"] = "no_token"
            elif err := await _check_token(token):
                errors["base"] = err
            if not errors:
                return self.async_create_entry(
                    title="Discord Plus",
                    data={
                        CONF_API_TOKEN: token,
                        CONF_ALLOWED_USERS: user_input[CONF_ALLOWED_USERS],
                        CONF_NOTIFY_NAME: user_input[CONF_NOTIFY_NAME],
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_ALLOWED_USERS): str,
                vol.Required(CONF_NOTIFY_NAME, default=default_name): str,
                vol.Optional(CONF_API_TOKEN): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Gestart door ConfigEntryAuthFailed in async_setup_entry, of door _run_gateway."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Nieuw bot-token vragen; allowlist en notify-naam blijven ongewijzigd."""
        errors: dict[str, str] = {}
        if user_input is not None:
            token = (user_input.get(CONF_API_TOKEN) or "").strip()
            if not token:
                errors["base"] = "invalid_auth"
            elif err := await _check_token(token):
                errors["base"] = err
            else:
                # Reauth komt uit een mislukte setup of uit een geweigerd token tijdens
                # het draaien; in beide gevallen herlaadt deze helper de entry.
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(), data_updates={CONF_API_TOKEN: token}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_TOKEN): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the notify name without removing the integration."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            name = user_input[CONF_NOTIFY_NAME].strip() or "Discord"
            return self.async_update_reload_and_abort(entry, data_updates={CONF_NOTIFY_NAME: name})
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {vol.Required(CONF_NOTIFY_NAME, default=entry.data.get(CONF_NOTIFY_NAME) or "Discord"): str}
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return DiscordPlusOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_TARGET: TargetSubentryFlow}


def valid_target(target: str) -> bool:
    """A Discord channel or user ID, or an HA person (DM to the linked Discord users)."""
    return (target.isdigit() and 17 <= len(target) <= 20) or is_person_id(target)


class TargetSubentryFlow(ConfigSubentryFlow):
    """Notify target: one ``notify.*`` entity that sends to one channel, user or person."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            target = user_input[CONF_TARGET].strip()
            if not valid_target(target):
                errors[CONF_TARGET] = "invalid_target"
            else:
                return self.async_create_entry(
                    title=user_input[CONF_NAME].strip() or target, data={CONF_TARGET: target}
                )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_NAME): str, vol.Required(CONF_TARGET): str}),
            errors=errors,
        )


class DiscordPlusOptionsFlow(OptionsFlow):
    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        current = self.config_entry.options.get(
            CONF_ALLOWED_USERS, self.config_entry.data.get(CONF_ALLOWED_USERS, "")
        )
        if user_input is not None:
            if not parse_user_ids(user_input[CONF_ALLOWED_USERS]):
                errors[CONF_ALLOWED_USERS] = "no_users"
            else:
                if user_input.get(CONF_LANGUAGE) == AUTO:
                    user_input[CONF_LANGUAGE] = ""
                # Samenvoegen: rolregels uit het zijbalkpaneel blijven staan.
                return self.async_create_entry(
                    data={**self.config_entry.options, **user_input}
                )
        languages = (await async_get_i18n(self.hass)).languages
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ALLOWED_USERS, default=current): str,
                    vol.Required(CONF_LANGUAGE, default=options.get(CONF_LANGUAGE) or AUTO): SelectSelector(
                        SelectSelectorConfig(
                            options=[AUTO, *languages], mode=SelectSelectorMode.DROPDOWN, translation_key="language"
                        )
                    ),
                    vol.Required(CONF_PRESENCE, default=bool(options.get(CONF_PRESENCE, False))): BooleanSelector(),
                }
            ),
            errors=errors,
        )
