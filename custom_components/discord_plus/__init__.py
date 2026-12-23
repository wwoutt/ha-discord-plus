"""Discord Plus: volledige vervanging van de Discord-integratie, met echte knoppen.

- notify.<naam> (zelfde gedrag als de officiële integratie: target, images, urls,
  embed, verify_ssl) + data.buttons.
- discord_plus.send_message (met message_id als antwoord).
- Klik op een knop -> event discord_plus_klik, alleen voor toegestane gebruikers.
- Entiteiten bedienen met rechten per rol: knoppen (``dp:``), bedieningspaneel-
  bericht (discord_plus.send_control_panel, live bijgewerkt) en slash-commando /ha.
- Polls (event discord_plus_poll_vote), layouts, statusborden (discord_plus.set_status_board).
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import nextcord
import voluptuous as vol

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME, Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
)
from homeassistant.helpers import discovery, issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import slugify

from .activity import Activity, fire_denied, summary_text
from .persist import BotStatus, LinkRequests, PendingDeletes
from .devices import signal_guilds, signal_update
from .const import (
    CONF_LANGUAGE,
    CONF_LIMITS,
    CONF_PRESENCE,
    ISSUE_PRIVILEGED,
    SERVICE_SET_STATUS,
    SERVICE_SUMMARY,
    ATTR_APPEND,
    ATTR_BOARD_ID,
    ATTR_BUTTONS,
    ATTR_CHANNEL_ID,
    ATTR_DELETE_AFTER,
    ATTR_DELETE_MESSAGE,
    ATTR_DISABLE_BUTTONS,
    ATTR_EMBED,
    ATTR_END_POLL,
    ATTR_ENTITIES,
    ATTR_IMAGES,
    ATTR_LAYOUT,
    ATTR_LIVE,
    ATTR_MESSAGE,
    ATTR_MESSAGE_ID,
    ATTR_PIN,
    ATTR_REACTIONS,
    ATTR_SELECT,
    ATTR_TIMEOUT,
    ATTR_TITLE,
    ATTR_URLS,
    ATTR_VERIFY_SSL,
    CONF_ALLOWED_USERS,
    CONF_API_TOKEN,
    CONF_ASSIST,
    CONF_ENTITY_RULES,
    CONF_ENTRY,
    CONF_NOTIFY_NAME,
    CONF_PEOPLE,
    CONF_ROLE_RULES,
    CONF_SLASH,
    DATA_HASS_CONFIG,
    DOMAIN,
    EVENT_BUTTON,
    ISSUE_COMMANDS_SCOPE,
    ISSUE_PUBLIC_BOT,
    DOCS_URL,
    SECURITY_URL,
    SERVICE_ASK,
    SERVICE_DELETE,
    SERVICE_EDIT,
    SERVICE_PANEL,
    SERVICE_REMOVE_BOARD,
    SERVICE_SEND,
    SERVICE_SET_BOARD,
    SERVICE_SET_COMMANDS,
)
from .confirm import Confirmations
from .control import CODE, MAX_PANEL_ENTITIES, PANEL_MARK, build_panel, handle_control_click, handle_control_modal
from .i18n import I18n, async_get_i18n
from .entity_rights import (
    ACTIONS,
    normalize_limits,
    set_channels,
    with_limits,
    EntityRules,
    PREFIX,
    normalize_entity_rules,
)
from .known import KnownButtons
from .commands import SET_COMMANDS_SCHEMA, OwnCommands, async_set_commands
from .favorites import Favorites
from .inputs import MessageInputs, answer_ask, async_ask, async_handle_dm, async_handle_reaction
from .live import LiveMessages
from .panel import async_register_panel, async_remove_panel
from .people import (
    People,
    async_link_block,
    async_send_people,
    normalize_people,
    person_of,
    resolve_mentions,
    resolve_targets,
    who,
)
from .permissions import Rules, is_allowed, normalize_rules
from .polls import POLL_INTENTS, Polls, async_handle_vote, parse_vote
from .sender import (
    BUTTONS_SCHEMA,
    DELETE_AFTER,
    EMBED_SCHEMA,
    LAYOUT_SCHEMA,
    SELECT_SCHEMA,
    SEND_OPTIONS,
    async_delete,
    async_edit,
    async_send_detail,
    build_form,
    is_raw_form,
    option_error,
    send_raw_form,
)
from .slash import async_sync_command, handle_autocomplete, handle_command

PLATFORMS = [Platform.BINARY_SENSOR, Platform.CALENDAR, Platform.EVENT, Platform.NOTIFY, Platform.SENSOR]
# Not privileged: DMs to the bot (their text comes along), reactions in servers and DMs.
INPUT_INTENTS = (1 << 12) | (1 << 10) | (1 << 13)
VOICE_INTENTS = 1 << 7  # voice states: who is in a voice channel (not privileged)
PRESENCE_INTENTS = (1 << 8) | (1 << 1)  # presences + members: PRIVILEGED, opt-in
STATUS_SCHEMA = vol.Schema(
    {
        vol.Optional("text", default=""): vol.All(cv.string, vol.Length(max=128)),
        vol.Optional("type", default="custom"): vol.In(["custom", "playing", "listening", "watching", "competing"]),
        vol.Optional("status", default="online"): vol.In(["online", "idle", "dnd", "invisible"]),
    }
)
SUMMARY_SCHEMA = vol.Schema(
    {
        vol.Optional("hours", default=24): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
        vol.Optional("send", default=True): cv.boolean,
    }
)
ASK_TIMEOUT = vol.All(vol.Coerce(int), vol.Range(min=10, max=3600))
_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

def _has_content(data: dict[str, Any]) -> dict[str, Any]:
    if not (
        data.get(ATTR_MESSAGE) or data.get(ATTR_EMBED) or data.get(ATTR_IMAGES) or data.get(ATTR_URLS)
        or any(data.get(k) for k in ("embeds", "camera", "chart", "tts", "poll", "layout"))
    ):
        raise vol.Invalid("Give a message, or an embed, layout, poll or attachment")
    return data


SEND_SCHEMA = vol.All(vol.Schema(
    {
        vol.Required(ATTR_CHANNEL_ID): vol.Any(cv.string, [cv.string]),
        vol.Optional(ATTR_MESSAGE, default=""): cv.string,
        vol.Optional(ATTR_BUTTONS, default=[]): BUTTONS_SCHEMA,
        vol.Optional(ATTR_IMAGES, default=[]): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_URLS, default=[]): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_VERIFY_SSL, default=True): cv.boolean,
        vol.Optional(ATTR_EMBED): EMBED_SCHEMA,
        vol.Optional(ATTR_SELECT): SELECT_SCHEMA,
        vol.Optional(ATTR_DELETE_AFTER): DELETE_AFTER,
        **{vol.Optional(key): schema for key, schema in SEND_OPTIONS.items()},
    }
), _has_content)

def _has_answer(data: dict[str, Any]) -> dict[str, Any]:
    if not data[ATTR_BUTTONS] and not data.get(ATTR_SELECT):
        raise vol.Invalid("ask needs buttons or a select menu to answer with")
    if any(b.get("url") or b.get("form") or b["custom_id"].startswith("dp:") for b in data[ATTR_BUTTONS]):
        raise vol.Invalid("ask buttons cannot be link buttons, control buttons or open a form")
    return data


ASK_SCHEMA = vol.All(vol.Schema(
    {
        vol.Required(ATTR_CHANNEL_ID): cv.string,
        vol.Required(ATTR_MESSAGE): vol.All(cv.string, vol.Length(min=1, max=2000)),
        vol.Optional(ATTR_BUTTONS, default=[]): BUTTONS_SCHEMA,
        vol.Optional(ATTR_SELECT): SELECT_SCHEMA,
        vol.Optional(ATTR_EMBED): EMBED_SCHEMA,
        vol.Optional(ATTR_TIMEOUT, default=300): ASK_TIMEOUT,
        vol.Optional(ATTR_DISABLE_BUTTONS, default=True): cv.boolean,
        vol.Optional("mentions"): SEND_OPTIONS["mentions"],
        vol.Optional("silent"): SEND_OPTIONS["silent"],
    }
), _has_answer)

EDIT_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CHANNEL_ID): cv.string,
        vol.Required(ATTR_MESSAGE_ID): cv.string,
        vol.Optional(ATTR_MESSAGE): cv.string,
        vol.Optional(ATTR_EMBED): vol.Any(EMBED_SCHEMA, None),
        vol.Optional(ATTR_BUTTONS): vol.Any(BUTTONS_SCHEMA, None),
        vol.Optional(ATTR_SELECT): vol.Any(SELECT_SCHEMA, None),
        vol.Optional(ATTR_DISABLE_BUTTONS, default=False): cv.boolean,
        vol.Optional(ATTR_APPEND): cv.string,
        vol.Optional(ATTR_LAYOUT): LAYOUT_SCHEMA,
        vol.Optional(ATTR_PIN): cv.boolean,
        vol.Optional(ATTR_REACTIONS): SEND_OPTIONS["reactions"],
        vol.Optional(ATTR_END_POLL, default=False): cv.boolean,
    }
)

DELETE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CHANNEL_ID): cv.string,
        vol.Required(ATTR_MESSAGE_ID): cv.string,
    }
)

PANEL_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CHANNEL_ID): vol.Any(cv.string, [cv.string]),
        vol.Required(ATTR_ENTITIES): vol.All(
            cv.entities_domain(list(ACTIONS)),
            vol.Length(min=1, max=MAX_PANEL_ENTITIES),
        ),
        vol.Optional(ATTR_TITLE): vol.All(
            cv.string, vol.Length(max=200)
        ),
        vol.Optional(ATTR_LIVE, default=True): cv.boolean,
    }
)

BOARD_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_BOARD_ID): vol.All(cv.string, vol.Length(min=1, max=100)),
        vol.Required(ATTR_CHANNEL_ID): vol.All(cv.string, vol.Match(r"^\d{17,20}$")),
        # Checked now, so a typo fails the action instead of the board.
        vol.Required(ATTR_MESSAGE): vol.All(cv.string, vol.Length(min=1, max=10000), lambda v: cv.template(v).template),
    }
)

REMOVE_BOARD_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_BOARD_ID): cv.string,
        vol.Optional(ATTR_DELETE_MESSAGE, default=True): cv.boolean,
    }
)


def _component_label(message: Any, custom_id: str, values: list[str]) -> tuple[str, list[str]]:
    """Label for the event (button text or chosen option labels) and the menu values.

    Only values that are options of this menu on this message count, so an automation can trust
    ``value`` even if someone sends a made-up choice.
    """
    for row in getattr(message, "components", None) or []:
        for child in getattr(row, "children", []):
            if getattr(child, "custom_id", None) != custom_id:
                continue
            if (options := getattr(child, "options", None)) is not None:
                chosen = [o for o in options if o.value in values]
                label = ", ".join(o.label for o in chosen)
                return label or getattr(child, "placeholder", None) or custom_id, [o.value for o in chosen]
            return getattr(child, "label", None) or custom_id, []
    return custom_id, []


def _resolved_names(data: dict[str, Any], ids: list[str]) -> list[str]:
    """Names of chosen users, roles or channels, from the interaction itself."""
    resolved = data.get("resolved") or {}
    names = []
    for item_id in ids:
        for kind in ("users", "roles", "channels"):
            if (item := (resolved.get(kind) or {}).get(item_id)) is not None:
                names.append(str(item.get("global_name") or item.get("username") or item.get("name") or item_id))
                break
    return names


def form_answers(data: dict[str, Any], form: dict[str, Any] | None) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Answers of a sent form: text, chosen options (only real ones) and uploaded files."""
    choices = {f["id"]: set(f.get("options") or []) for f in (form or {}).get("fields", [])}
    attachments = (data.get("resolved") or {}).get("attachments") or {}
    fields: dict[str, str] = {}
    files: list[dict[str, Any]] = []
    for row in data.get("components") or []:
        # Old forms: action rows with text inputs; new forms: label parts with one component.
        parts = row.get("components") or ([row["component"]] if row.get("component") else [])
        for comp in parts:
            field_id = str(comp.get("custom_id"))
            if comp.get("type") == 19:  # file upload
                urls = []
                for att_id in comp.get("values") or []:
                    if (att := attachments.get(str(att_id))) is not None:
                        files.append(
                            {"field": field_id, "name": att.get("filename"), "url": att.get("url"),
                             "content_type": att.get("content_type"), "size": att.get("size")}
                        )
                        urls.append(str(att.get("url")))
                fields[field_id] = ", ".join(urls)
            elif "values" in comp:  # select menu
                allowed = choices.get(field_id, set())
                fields[field_id] = ", ".join(str(v) for v in comp["values"] if str(v) in allowed)
            else:
                fields[field_id] = str(comp.get("value") or "")
    return fields, files


def parse_user_ids(raw: str | list | None) -> set[int]:
    """Zet '123, 456' om naar {123, 456}."""
    if raw is None:
        return set()
    parts = raw if isinstance(raw, list) else str(raw).replace(";", ",").split(",")
    return {int(p) for p in (str(x).strip() for x in parts) if p.isdigit()}


def core_discord_entries(hass: HomeAssistant) -> list[ConfigEntry]:
    return hass.config_entries.async_entries("discord")


def _intents(presence: bool = False) -> nextcord.Intents:
    """Guilds, poll votes, DMs, reactions and voice states: none of these is privileged.

    ``presence`` (option, off by default) adds the privileged presence and members intents.
    """
    intents = nextcord.Intents(guilds=True)
    intents.value |= POLL_INTENTS | INPUT_INTENTS | VOICE_INTENTS
    if presence:
        intents.value |= PRESENCE_INTENTS
    return intents


class DiscordPlusClient(nextcord.Client):
    """Discord gateway-client: verstuurt berichten en ontvangt knop-klikken."""

    rules: Rules = {}  # rol-ID -> {"name", "allow": [custom_id of patroon]}
    i18n: I18n = I18n({})  # vervangen in async_setup_entry
    known: KnownButtons | None = None
    entity_rules: EntityRules = {}  # rol-ID -> entiteiten/ruimtes/domeinen/labels
    slash_enabled: bool = False
    _roles_cache: tuple[float, list[dict[str, Any]]] | None = None
    _user_names: dict[str, str | None] | None = None  # gebruikers-ID -> naam (None: bestaat niet)
    bot_public: bool | None = None  # laatste uitkomst van async_check_public (None: onbekend)
    people: People = {}  # Discord-gebruikers-ID -> {"person": "person.x", "home_only": bool}
    _member_cache: dict[int, tuple[float, dict[str, list[int]]]] | None = None
    _guild_role_cache: dict[tuple[int, int], tuple[float, list[int]]] | None = None
    polls: Polls | None = None
    live: LiveMessages | None = None
    favorites: Favorites | None = None
    inputs: MessageInputs | None = None
    commands: OwnCommands | None = None
    assist_enabled: bool = False
    activity: Activity | None = None
    status: BotStatus | None = None
    language: str = ""  # option; empty: the Home Assistant language
    presence_enabled: bool = False
    deletes: PendingDeletes | None = None
    limits: dict[str, dict[str, Any]] = {}
    subentry_ids: set[str] = set()  # notify targets at setup; a change reloads the entry

    def __init__(self, hass: HomeAssistant, allowed: set[int], presence: bool = False) -> None:
        nextcord.VoiceClient.warn_nacl = False
        super().__init__(
            # Guilds is not a privileged intent (nothing to turn on in the Developer Portal).
            # Without it nextcord logs "Guilds intent seems to be disabled" and keeps no
            # channel cache, so every send needed an extra fetch_channel call.
            intents=_intents(presence),
            # Raw gateway messages for poll votes, which nextcord 3.1 does not parse itself.
            enable_debug_events=True,
            lazy_load_commands=False,
            rollout_associate_known=False,
            rollout_delete_unknown=False,
            rollout_register_new=False,
            rollout_update_known=False,
        )
        self.hass = hass
        self.allowed = allowed
        self.presence_enabled = presence
        self.entry_id = ""
        self.voice_names: dict[int, str] = {}  # user ID -> name, from voice updates
        self.confirmations = Confirmations()
        self.approvals: dict[str, tuple[asyncio.Future, int]] = {}  # four-eyes: token -> (answer, requester)
        self.pin_tries: dict[int, tuple[int, float]] = {}  # user ID -> (wrong PINs, last try)
        # /link requests: Discord user ID -> Discord name, until an admin links or rejects them
        # (replaced by the saved LinkRequests in async_setup_entry).
        self.link_requests: dict[str, str] = {}

    @property
    def public_lang(self) -> str:
        """Language for public texts: the Home Assistant language (English if not translated)."""
        return self.i18n.lang(self.ha_language)

    @property
    def ha_language(self) -> str:
        """Language set for Discord Plus, else the Home Assistant language."""
        return self.language or self.hass.config.language

    def lang_for(self, interaction: nextcord.Interaction | None) -> str:
        """Language for a private reply: Discord language of the user, else Home Assistant's."""
        return self.i18n.lang(getattr(interaction, "locale", None), self.ha_language)

    async def on_ready(self) -> None:
        _LOGGER.info("Discord Plus connected as %s", self.user)
        if self.deletes is not None:
            self.deletes.resume()
        if self.status is not None:
            await self.status.async_apply(self)
        self._signal(guilds=True)
        if self.presence_enabled:  # Discord accepted the presence intents now
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_PRIVILEGED)
        await self.async_check_public()
        # Alleen aanzetten: uit gebeurt in _options_updated (dan bestaat het nog).
        if self.slash_enabled or (self.commands and (self.commands.commands or self.commands.owned)):
            await self.async_sync_slash()

    def _signal(self, guilds: bool = False) -> None:
        """Let the entities refresh (connection, voice, presence, new servers)."""
        if not self.entry_id:
            return
        async_dispatcher_send(self.hass, signal_update(self.entry_id))  # same event loop as HA
        if guilds:
            async_dispatcher_send(self.hass, signal_guilds(self.entry_id))

    async def on_disconnect(self) -> None:
        self._signal()

    async def on_resumed(self) -> None:
        self._signal()

    async def on_guild_join(self, guild: nextcord.Guild) -> None:
        self._signal(guilds=True)

    async def on_voice_state_update(
        self, member: nextcord.Member, before: nextcord.VoiceState, after: nextcord.VoiceState
    ) -> None:
        if len(self.voice_names) > 2000:
            self.voice_names.clear()
        self.voice_names[member.id] = member.display_name
        self._signal()

    async def on_presence_update(self, before: nextcord.Member, after: nextcord.Member) -> None:
        if str(after.id) in self.people:
            self._signal()

    async def on_message(self, message: nextcord.Message) -> None:
        if self.inputs is not None and message.guild is None and not message.author.bot:
            set_channels(message.channel.id)
            if self.activity is not None and self.activity.limited(message.author.id):
                if self.activity.report(message.author.id):
                    fire_denied(self.hass, "rate_limit", message.author.id, str(message.author), "dm")
                return
            try:
                await async_handle_dm(self, message)
            except (nextcord.HTTPException, OSError) as err:
                _LOGGER.debug("DM not handled: %s", err)

    async def on_raw_reaction_add(self, payload: nextcord.RawReactionActionEvent) -> None:
        if self.inputs is not None and self.inputs.reaction_id(payload.message_id) is not None:
            set_channels(payload.channel_id, *self._parent_of(payload.channel_id))
            if self.activity is not None and self.activity.limited(payload.user_id):
                return
            await async_handle_reaction(self, payload)

    def _parent_of(self, channel_id: int | None) -> list[int]:
        """Parent channel of a thread (channel limits of a rule also allow its threads)."""
        if not channel_id or getattr(self, "_connection", None) is None:
            return []
        channel = self.get_channel(channel_id)
        parent = getattr(channel, "parent_id", None)
        return [parent] if parent else []

    async def async_check_public(self) -> None:
        """Repair warning while Public Bot is on: then anyone can add the bot to their own server."""
        try:
            info = await self.application_info()
        except (nextcord.HTTPException, OSError) as err:
            _LOGGER.debug("Cannot read the bot settings: %s", err)
            return
        self.bot_public = bool(info.bot_public)
        if not info.bot_public:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_PUBLIC_BOT)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            ISSUE_PUBLIC_BOT,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_PUBLIC_BOT,
            translation_placeholders={"bot": info.name},
            learn_more_url=f"{SECURITY_URL}#public-bot",
        )

    async def async_sync_slash(self) -> None:
        try:
            await async_sync_command(self, self.slash_enabled)
        except nextcord.Forbidden as err:
            _LOGGER.warning("Updating /ha failed: %s", err)
            # Mostly: the bot was added without the applications.commands scope.
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                ISSUE_COMMANDS_SCOPE,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_COMMANDS_SCOPE,
                learn_more_url=f"{DOCS_URL}/05-control.md",
            )
        except (nextcord.HTTPException, OSError) as err:
            _LOGGER.warning("Updating /ha failed: %s", err)
        else:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_COMMANDS_SCOPE)

    async def on_socket_raw_receive(self, raw: str | bytes) -> None:
        if (vote := parse_vote(raw)) is not None:
            channel_id = vote[1].get("channel_id")
            if channel_id and str(channel_id).isdigit():
                set_channels(channel_id, *self._parent_of(int(channel_id)))
            await async_handle_vote(self, *vote)

    async def async_roles_in_guild(self, guild_id: int, user_id: int) -> list[int]:
        """Role IDs of a member in one server (REST, 60 s cached); empty if not a member."""
        now = time.monotonic()
        if self._guild_role_cache is None or len(self._guild_role_cache) > 200:
            self._guild_role_cache = {}
        if (hit := self._guild_role_cache.get((guild_id, user_id))) and now - hit[0] < 60:
            return hit[1]
        roles: list[int] = []
        try:
            guild = self.get_guild(guild_id) or await self.fetch_guild(guild_id)
            member = await guild.fetch_member(user_id)
            roles = [int(r) for r in getattr(member, "_roles", None) or []]
        except nextcord.NotFound:
            pass
        except (nextcord.HTTPException, OSError) as err:
            _LOGGER.debug("Roles of %s not found: %s", user_id, err)
            return roles
        self._guild_role_cache[(guild_id, user_id)] = (now, roles)
        return roles

    async def on_interaction(self, interaction: nextcord.Interaction) -> None:
        set_channels(interaction.channel_id, *self._parent_of(interaction.channel_id))
        user = interaction.user
        if (
            user is not None
            and self.activity is not None
            and interaction.type != nextcord.InteractionType.application_command_autocomplete
            and self.activity.limited(user.id)
        ):
            if self.activity.report(user.id):
                fire_denied(self.hass, "rate_limit", user.id, str(user), "interaction", interaction.channel_id)
            try:
                await interaction.response.send_message(
                    self.i18n.text(self.lang_for(interaction), "rate_limited"), ephemeral=True
                )
            except nextcord.HTTPException:
                pass
            return
        try:
            if interaction.type == nextcord.InteractionType.application_command:
                await handle_command(self, interaction)
            elif interaction.type == nextcord.InteractionType.application_command_autocomplete:
                await handle_autocomplete(self, interaction)
            elif interaction.type == nextcord.InteractionType.component:
                await self._on_click(interaction)
            elif interaction.type == nextcord.InteractionType.modal_submit:
                await self._on_form(interaction)
        except nextcord.HTTPException as err:
            _LOGGER.debug("Discord interaction not answered: %s", err)

    async def _on_click(self, interaction: nextcord.Interaction) -> None:
        data = interaction.data or {}
        custom_id = str(data.get("custom_id", ""))
        user = interaction.user
        user_id = user.id if user else 0
        # Member._roles: rol-ID's uit de interactie zelf (geen guild-cache/intent nodig).
        role_ids = [int(r) for r in getattr(user, "_roles", None) or []]

        lang = self.lang_for(interaction)
        message_id = interaction.message.id if interaction.message else None
        if self.inputs is not None and (closed := self.inputs.closed(message_id)):
            # expires / once: also for control buttons in that message
            await interaction.response.send_message(self.i18n.text(lang, closed), ephemeral=True)
            return
        if custom_id.startswith(PREFIX):
            await handle_control_click(self, interaction, user_id, role_ids, custom_id)
            return
        if not await self._allowed(interaction, custom_id, user_id, role_ids):
            return

        wait = self.inputs.cooldown_left(
            custom_id, user_id, self.known.cooldown(custom_id) if self.known else None
        ) if self.inputs is not None else 0
        if wait:
            await interaction.response.send_message(self.i18n.text(lang, "cooldown", seconds=wait), ephemeral=True)
            return
        values = [str(v) for v in data.get("values") or []]  # choices in a select menu
        if not values and (form := self.known.form(custom_id) if self.known else None):
            # Button with a form: the event follows when the form is sent.
            if is_raw_form(form):
                await send_raw_form(interaction, custom_id, form)
            else:
                await interaction.response.send_modal(build_form(custom_id, form))
            return
        if data.get("component_type") in (5, 6, 7, 8):  # users, roles or channels: IDs from Discord
            values = [v for v in values if v.isdigit()]
            label = ", ".join(_resolved_names(data, values)) or custom_id
            await self._fire_and_confirm(interaction, custom_id, label, user_id, role_ids, values, {})
            return
        label, values = _component_label(interaction.message, custom_id, values)
        if label == custom_id and self.known and (known := self.known.label(custom_id)):
            label = known  # a button in a layout: nextcord cannot read those parts
        await self._fire_and_confirm(interaction, custom_id, label, user_id, role_ids, values, {})

    async def _on_form(self, interaction: nextcord.Interaction) -> None:
        """A pop-up form was sent: one event with the answers in ``fields``."""
        data = interaction.data or {}
        custom_id = str(data.get("custom_id", ""))
        user = interaction.user
        user_id = user.id if user else 0
        role_ids = [int(r) for r in getattr(user, "_roles", None) or []]
        if custom_id.startswith(f"{PREFIX}{CODE}:"):
            # PIN / alarm code of a control action: checked there, never an event.
            fields, _ = form_answers(data, None)
            await handle_control_modal(self, interaction, user_id, role_ids, custom_id, fields)
            return
        # Checked again: rights may have changed while the form was open.
        if not await self._allowed(interaction, custom_id, user_id, role_ids):
            return
        fields, files = form_answers(data, self.known.form(custom_id) if self.known else None)
        label = (self.known.label(custom_id) if self.known else None) or custom_id
        await self._fire_and_confirm(
            interaction, custom_id, label, user_id, role_ids, list(fields.values()), fields, files
        )

    async def _allowed(
        self, interaction: nextcord.Interaction, custom_id: str, user_id: int, role_ids: list[int]
    ) -> bool:
        block = await async_link_block(self.hass, self.people, user_id)
        if block is None and is_allowed(
            user_id, role_ids, custom_id, self.allowed, self.rules, person_of(self.people, user_id)
        ):
            return True
        _LOGGER.warning(
            "Discord button '%s' denied for %s (ID %s, roles %s)",
            custom_id, interaction.user, user_id, role_ids,
        )
        fire_denied(self.hass, "link_rule" if block else "no_access", user_id, str(interaction.user), custom_id, interaction.channel_id)
        lang = self.lang_for(interaction)
        try:
            await interaction.response.send_message(
                self.i18n.text(lang, block[0], **block[1])
                if block
                else self.i18n.text(lang, "no_access_button", user_id=user_id),
                ephemeral=True,
            )
        except nextcord.HTTPException:
            pass
        return False

    async def _fire_and_confirm(
        self,
        interaction: nextcord.Interaction,
        custom_id: str,
        label: str,
        user_id: int,
        role_ids: list[int],
        values: list[str],
        fields: dict[str, str],
        files: list[dict[str, Any]] | None = None,
    ) -> None:
        event = {
            "custom_id": custom_id,
            "label": label,
            "value": values[0] if values else None,
            "values": values,
            "fields": fields,
            "user_id": str(user_id),
            "user_name": str(interaction.user),
            "person": who(self.hass, self.people, user_id, str(interaction.user)).person,
            "roles": [str(r) for r in role_ids],
            "channel_id": str(interaction.channel_id),
            "message_id": str(interaction.message.id) if interaction.message else None,
        }
        if files:
            event["files"] = files
        self.hass.bus.async_fire(EVENT_BUTTON, event)
        if self.inputs is not None:
            answer_ask(self, event)
            once = self.inputs.clicked(event["message_id"]) and interaction.message is not None
            line = None
            if self.inputs.show_choice(event["message_id"]) and interaction.message is not None:
                # The label of the button or choice; for a form only its name (answers stay private).
                name = getattr(interaction.user, "display_name", None) or str(interaction.user)
                line = self.i18n.text(self.public_lang, "chose", user=name, choice=label)[:200]
            if once or line:
                # "once": grey out the buttons, so everyone sees it is answered.
                self.hass.async_create_task(self._disable(event["channel_id"], event["message_id"], once, line))
        try:
            await interaction.response.send_message(
                self.i18n.text(self.lang_for(interaction), "received", label=label),
                ephemeral=True,
            )
        except nextcord.HTTPException as err:
            _LOGGER.debug("Could not confirm the click: %s", err)

    async def _disable(
        self, channel_id: str, message_id: str, disable: bool = True, append: str | None = None
    ) -> None:
        try:
            await async_edit(
                self.hass, self, channel_id, message_id, disable_buttons=disable, append=append
            )
        except HomeAssistantError as err:
            _LOGGER.debug("Buttons not greyed out: %s", err)

    async def async_user_names(self, ids: list[str]) -> dict[str, str | None]:
        """Discord-namen bij gebruikers-ID's (REST, gecachet), zodat het paneel namen toont."""
        if self._user_names is None:
            self._user_names = {}
        out: dict[str, str | None] = {}
        for user_id in ids:
            if not user_id.isdigit():
                continue
            if user_id not in self._user_names:
                try:
                    user = self.get_user(int(user_id)) or await self.fetch_user(int(user_id))
                    self._user_names[user_id] = user.global_name or user.name
                except nextcord.NotFound:
                    self._user_names[user_id] = None
                except (nextcord.HTTPException, OSError):
                    out[user_id] = None  # tijdelijk probleem: niet onthouden
                    continue
            out[user_id] = self._user_names[user_id]
        return out

    async def async_member_roles(self, user_id: int) -> dict[str, list[int]]:
        """Per server waar deze gebruiker lid is: zijn rol-ID's (REST), voor "Test als".

        Zelfde rollen als bij een klik (``Member._roles``, zonder @everyone). 60 s gecachet,
        zodat opnieuw testen na elke wijziging in het paneel Discord niet belast.
        """
        now = time.monotonic()
        if self._member_cache is None or len(self._member_cache) > 50:
            self._member_cache = {}
        if (hit := self._member_cache.get(user_id)) and now - hit[0] < 60:
            return hit[1]
        out: dict[str, list[int]] = {}
        async for guild in self.fetch_guilds(limit=None):
            try:
                member = await guild.fetch_member(user_id)
            except nextcord.NotFound:
                continue
            out[guild.name] = [int(r) for r in getattr(member, "_roles", None) or []]
        self._member_cache[user_id] = (now, out)
        return out

    async def async_guild_roles(self) -> list[dict[str, Any]]:
        """Rollen van alle servers waar de bot in zit (REST, 60 s gecachet), voor het paneel."""
        now = time.monotonic()
        if self._roles_cache and now - self._roles_cache[0] < 60:
            return self._roles_cache[1]
        roles: list[dict[str, Any]] = []
        async for guild in self.fetch_guilds(limit=None):
            for role in await guild.fetch_roles():
                if role.managed:  # rollen van bots/integraties
                    continue
                roles.append(
                    {
                        "id": str(role.id),
                        "name": "@everyone" if role.is_default() else role.name,
                        "guild": guild.name,
                        "position": role.position,
                        "color": role.colour.value,
                    }
                )
        roles.sort(key=lambda r: (r["guild"], -r["position"]))
        self._roles_cache = (now, roles)
        return roles


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    hass.data[DATA_HASS_CONFIG] = config
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    token = entry.data.get(CONF_API_TOKEN)
    if not token:
        raise ConfigEntryAuthFailed("No bot token stored")
    allowed = parse_user_ids(
        entry.options.get(CONF_ALLOWED_USERS, entry.data.get(CONF_ALLOWED_USERS))
    )

    client = DiscordPlusClient(hass, allowed, bool(entry.options.get(CONF_PRESENCE, False)))
    client.entry_id = entry.entry_id
    client.i18n = await async_get_i18n(hass)
    _apply_options(client, entry)
    client.known = KnownButtons(hass)
    await client.known.async_load()
    client.polls = Polls(hass)
    await client.polls.async_load()
    try:
        await client.login(token)
    except nextcord.LoginFailure as err:
        await client.close()
        raise ConfigEntryAuthFailed(f"Invalid bot token: {err}") from err
    except (nextcord.HTTPException, OSError) as err:
        await client.close()
        raise ConfigEntryNotReady(f"Cannot reach Discord: {err}") from err

    task = entry.async_create_background_task(
        hass, _run_gateway(hass, entry, client), "discord_plus_gateway"
    )
    entry.runtime_data = client
    client.live = LiveMessages(hass, client)
    await client.live.async_load()
    client.favorites = Favorites(hass)
    await client.favorites.async_load()
    client.inputs = MessageInputs(hass)
    await client.inputs.async_load()
    client.commands = OwnCommands(hass)
    await client.commands.async_load()
    client.activity = Activity(hass)
    await client.activity.async_load()
    client.link_requests = LinkRequests(hass)
    await client.link_requests.async_load()
    client.deletes = PendingDeletes(hass, client)
    await client.deletes.async_load()
    client.status = BotStatus(hass)
    await client.status.async_load()

    async def _close(*_: Any) -> None:
        client.live.async_stop()
        client.activity.async_stop()
        client.deletes.stop()
        await client.close()
        task.cancel()

    entry.async_on_unload(_close)
    entry.async_on_unload(entry.add_update_listener(_options_updated))

    # notify.<naam>: pas registreren als de officiële Discord-integratie weg is,
    # anders botsen de twee notify-services met dezelfde naam.
    notify_name = entry.data.get(CONF_NOTIFY_NAME) or "Discord"
    if core_discord_entries(hass):
        lang = client.public_lang
        persistent_notification.async_create(
            hass,
            client.i18n.text(lang, "core_active_message", service=slugify(notify_name)),
            title=client.i18n.text(lang, "core_active_title"),
            notification_id="discord_plus_migratie",
        )
    else:
        persistent_notification.async_dismiss(hass, "discord_plus_migratie")
        hass.async_create_task(
            discovery.async_load_platform(
                hass,
                Platform.NOTIFY,
                DOMAIN,
                {CONF_NAME: notify_name, CONF_ENTRY: entry},
                hass.data.get(DATA_HASS_CONFIG, {}),
            )
        )

    if not hass.services.has_service(DOMAIN, SERVICE_SEND):
        _register_services(hass)
    await async_register_panel(hass)
    client.subentry_ids = set(entry.subentries)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _run_gateway(
    hass: HomeAssistant, entry: ConfigEntry, client: DiscordPlusClient
) -> None:
    """Gateway connection; ask for a new token when Discord rejects it while running."""
    try:
        await client.connect(reconnect=True)
    except nextcord.PrivilegedIntentsRequired:
        # Presence is on, but the intents are not switched on in the Developer Portal.
        _LOGGER.error("Discord refused the presence intents; presence is switched off again")
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_PRIVILEGED,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=ISSUE_PRIVILEGED,
            learn_more_url=f"{DOCS_URL}/12-safety-ha-and-panel.md#discord-status-of-people",
        )
        hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_PRESENCE: False})
        return
    except nextcord.LoginFailure:
        pass
    except nextcord.ConnectionClosed as err:
        if err.code != 4004:  # 4004 = authentication failed
            raise
    else:
        return
    _LOGGER.error("Discord rejected the bot token; enter a new one under Settings → Devices & services")
    entry.async_start_reauth(hass)


def _apply_options(client: DiscordPlusClient, entry: ConfigEntry) -> None:
    client.allowed = parse_user_ids(
        entry.options.get(CONF_ALLOWED_USERS, entry.data.get(CONF_ALLOWED_USERS))
    )
    limits = normalize_limits(entry.options.get(CONF_LIMITS))
    client.limits = limits
    client.rules = with_limits(normalize_rules(entry.options.get(CONF_ROLE_RULES)), limits)
    client.entity_rules = with_limits(normalize_entity_rules(entry.options.get(CONF_ENTITY_RULES)), limits)
    client.slash_enabled = bool(entry.options.get(CONF_SLASH, False))
    client.people = normalize_people(entry.options.get(CONF_PEOPLE))
    client.assist_enabled = bool(entry.options.get(CONF_ASSIST, False))
    client.language = str(entry.options.get(CONF_LANGUAGE) or "")


async def _options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    client: DiscordPlusClient = entry.runtime_data
    was_enabled = client.slash_enabled
    _apply_options(client, entry)
    if set(entry.subentries) != client.subentry_ids or bool(
        entry.options.get(CONF_PRESENCE, False)
    ) != client.presence_enabled:
        # Presence changes the intents: those only change with a new connection.
        # A notify target was added or removed: its entity comes with a reload.
        hass.config_entries.async_schedule_reload(entry.entry_id)
        return
    async_dispatcher_send(hass, signal_people(entry.entry_id))
    if client.slash_enabled != was_enabled and client.is_ready():
        entry.async_create_background_task(
            hass, client.async_sync_slash(), "discord_plus_slash_sync"
        )


def signal_people(entry_id: str) -> str:
    """Dispatcher signal: the links to HA people changed (the sensors follow)."""
    return f"{DOMAIN}_people_{entry_id}"


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    async_remove_panel(hass)
    ir.async_delete_issue(hass, DOMAIN, ISSUE_PUBLIC_BOT)
    ir.async_delete_issue(hass, DOMAIN, ISSUE_COMMANDS_SCOPE)
    if not [
        e
        for e in hass.config_entries.async_loaded_entries(DOMAIN)
        if e.entry_id != entry.entry_id
    ]:
        hass.services.async_remove(DOMAIN, SERVICE_SEND)
        hass.services.async_remove(DOMAIN, SERVICE_PANEL)
        hass.services.async_remove(DOMAIN, SERVICE_EDIT)
        hass.services.async_remove(DOMAIN, SERVICE_DELETE)
        hass.services.async_remove(DOMAIN, SERVICE_SET_BOARD)
        hass.services.async_remove(DOMAIN, SERVICE_REMOVE_BOARD)
        hass.services.async_remove(DOMAIN, SERVICE_ASK)
        hass.services.async_remove(DOMAIN, SERVICE_SET_COMMANDS)
        hass.services.async_remove(DOMAIN, SERVICE_SET_STATUS)
        hass.services.async_remove(DOMAIN, SERVICE_SUMMARY)
    return True


def _client(hass: HomeAssistant) -> DiscordPlusClient:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="not_loaded")
    return entries[0].runtime_data


def _register_services(hass: HomeAssistant) -> None:
    async def _send(call: ServiceCall) -> ServiceResponse:
        client = _client(hass)
        targets = call.data[ATTR_CHANNEL_ID]
        ids = await async_send_people(
            hass,
            client,
            targets if isinstance(targets, list) else [targets],
            call.data[ATTR_MESSAGE],
            images=call.data[ATTR_IMAGES],
            urls=call.data[ATTR_URLS],
            verify_ssl=call.data[ATTR_VERIFY_SSL],
            embed=call.data.get(ATTR_EMBED),
            buttons=call.data[ATTR_BUTTONS],
            select=call.data.get(ATTR_SELECT),
            delete_after=call.data.get(ATTR_DELETE_AFTER),
            **{key: call.data[key] for key in SEND_OPTIONS if key in call.data},
        )
        return {"message_ids": ids, "message_id": ids[0] if ids else None}

    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND,
        _send,
        schema=SEND_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )

    async def _send_panel(call: ServiceCall) -> ServiceResponse:
        client = _client(hass)
        targets = call.data[ATTR_CHANNEL_ID]
        lang = client.public_lang
        title = call.data.get(ATTR_TITLE) or client.i18n.text(lang, "panel_title")
        header = f"{PANEL_MARK} **{title}**"
        content, buttons = build_panel(hass, header, call.data[ATTR_ENTITIES], client.i18n, lang)
        sent = await async_send_detail(
            hass,
            client,
            resolve_targets(client.people, targets if isinstance(targets, list) else [targets]),
            content,
            buttons=buttons,
        )
        if call.data[ATTR_LIVE] and client.live:
            for s in sent:
                client.live.add_panel(s.channel_id, s.message_id, header, list(call.data[ATTR_ENTITIES]))
        ids = [s.message_id for s in sent]
        return {"message_ids": ids, "message_id": ids[0] if ids else None}

    hass.services.async_register(
        DOMAIN,
        SERVICE_PANEL,
        _send_panel,
        schema=PANEL_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )

    async def _edit(call: ServiceCall) -> None:
        data = call.data

        def part(key: str, empty: Any) -> Any:
            # Not given: keep that part. Given but empty (null, [] or {}): remove it.
            return (data[key] or empty) if key in data else None

        await async_edit(
            hass,
            _client(hass),
            data[ATTR_CHANNEL_ID],
            data[ATTR_MESSAGE_ID],
            message=data.get(ATTR_MESSAGE),
            embed=part(ATTR_EMBED, {}),
            buttons=part(ATTR_BUTTONS, []),
            select=part(ATTR_SELECT, {}),
            disable_buttons=data[ATTR_DISABLE_BUTTONS],
            append=data.get(ATTR_APPEND),
            layout=data.get(ATTR_LAYOUT),
            pin=data.get(ATTR_PIN),
            reactions=data.get(ATTR_REACTIONS),
            end_poll=data[ATTR_END_POLL],
        )

    hass.services.async_register(DOMAIN, SERVICE_EDIT, _edit, schema=EDIT_SCHEMA)

    async def _delete(call: ServiceCall) -> None:
        await async_delete(_client(hass), call.data[ATTR_CHANNEL_ID], call.data[ATTR_MESSAGE_ID])

    hass.services.async_register(DOMAIN, SERVICE_DELETE, _delete, schema=DELETE_SCHEMA)

    async def _set_board(call: ServiceCall) -> None:
        client = _client(hass)
        try:
            client.live.set_board(call.data[ATTR_BOARD_ID], call.data[ATTR_CHANNEL_ID], call.data[ATTR_MESSAGE])
        except ValueError as err:
            raise option_error(ATTR_BOARD_ID, err) from err

    hass.services.async_register(DOMAIN, SERVICE_SET_BOARD, _set_board, schema=BOARD_SCHEMA)

    async def _remove_board(call: ServiceCall) -> None:
        _client(hass).live.remove_board(call.data[ATTR_BOARD_ID], call.data[ATTR_DELETE_MESSAGE])

    hass.services.async_register(DOMAIN, SERVICE_REMOVE_BOARD, _remove_board, schema=REMOVE_BOARD_SCHEMA)

    async def _ask(call: ServiceCall) -> ServiceResponse:
        """Send a question with buttons or a menu and wait for the first allowed answer."""
        client = _client(hass)
        data = call.data
        sent = await async_send_detail(
            hass,
            client,
            resolve_targets(client.people, [data[ATTR_CHANNEL_ID]]),
            data[ATTR_MESSAGE],
            embed=data.get(ATTR_EMBED),
            buttons=data[ATTR_BUTTONS],
            select=data.get(ATTR_SELECT),
            mentions=resolve_mentions(people=client.people, mentions=data["mentions"]) if data.get("mentions") else None,
            silent=data.get("silent", False),
        )
        if not sent:
            raise option_error(ATTR_CHANNEL_ID, "not found")
        answer = await async_ask(client, sent[0].message_id, data[ATTR_TIMEOUT])
        if data[ATTR_DISABLE_BUTTONS]:
            await client._disable(sent[0].channel_id, sent[0].message_id)  # noqa: SLF001
        return {**answer, "message_id": sent[0].message_id, "channel_id": sent[0].channel_id}

    hass.services.async_register(
        DOMAIN, SERVICE_ASK, _ask, schema=ASK_SCHEMA, supports_response=SupportsResponse.ONLY
    )

    async def _set_commands(call: ServiceCall) -> None:
        await async_set_commands(_client(hass), call.data["commands"])

    hass.services.async_register(DOMAIN, SERVICE_SET_COMMANDS, _set_commands, schema=SET_COMMANDS_SCHEMA)

    async def _set_status(call: ServiceCall) -> None:
        client = _client(hass)
        await client.status.async_set(client, dict(call.data))

    hass.services.async_register(DOMAIN, SERVICE_SET_STATUS, _set_status, schema=STATUS_SCHEMA)

    async def _summary(call: ServiceCall) -> ServiceResponse:
        """Summary of the activity log, by DM to the admins (or only returned)."""
        client = _client(hass)
        hours = call.data["hours"]
        items = client.activity.since(hours) if client.activity else []
        text = summary_text(client.i18n, client.public_lang, items, hours)
        if call.data["send"]:
            await async_send_detail(hass, client, [str(a) for a in sorted(client.allowed)], text)
        return {"text": text, "count": len(items)}

    hass.services.async_register(
        DOMAIN, SERVICE_SUMMARY, _summary, schema=SUMMARY_SCHEMA, supports_response=SupportsResponse.OPTIONAL
    )
