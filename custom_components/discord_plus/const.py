"""Constanten voor Discord Plus."""

DOMAIN = "discord_plus"

CONF_API_TOKEN = "api_token"
CONF_ALLOWED_USERS = "allowed_user_ids"
CONF_NOTIFY_NAME = "notify_name"
CONF_ENTRY = "entry"
CONF_ROLE_RULES = "role_rules"
CONF_ENTITY_RULES = "entity_rules"
CONF_SLASH = "slash_command"
CONF_PEOPLE = "people"
CONF_ASSIST = "assist"

PANEL_URL = "discord-plus"
PANEL_COMPONENT = "discord-plus-panel"
STATIC_URL = "/discord_plus_static"
STORE_KNOWN_BUTTONS = "discord_plus.known_buttons"

DATA_HASS_CONFIG = "discord_plus_hass_config"

EVENT_BUTTON = "discord_plus_klik"
EVENT_POLL = "discord_plus_poll_vote"
EVENT_MESSAGE = "discord_plus_message"
EVENT_REACTION = "discord_plus_reaction"
EVENT_COMMAND = "discord_plus_command"

SERVICE_SEND = "send_message"
SERVICE_PANEL = "send_control_panel"
SERVICE_EDIT = "edit_message"
SERVICE_DELETE = "delete_message"
SERVICE_SET_BOARD = "set_status_board"
SERVICE_REMOVE_BOARD = "remove_status_board"
SERVICE_ASK = "ask"
SERVICE_SET_COMMANDS = "set_commands"

ATTR_CHANNEL_ID = "channel_id"
ATTR_MESSAGE = "message"
ATTR_BUTTONS = "buttons"
ATTR_IMAGES = "images"
ATTR_URLS = "urls"
ATTR_VERIFY_SSL = "verify_ssl"
ATTR_EMBED = "embed"
ATTR_ENTITIES = "entities"
ATTR_TITLE = "title"
ATTR_SELECT = "select"
ATTR_DELETE_AFTER = "delete_after"
ATTR_MESSAGE_ID = "message_id"
ATTR_DISABLE_BUTTONS = "disable_buttons"
ATTR_APPEND = "append"
ATTR_LAYOUT = "layout"
ATTR_PIN = "pin"
ATTR_REACTIONS = "reactions"
ATTR_END_POLL = "end_poll"
ATTR_LIVE = "live"
ATTR_BOARD_ID = "board_id"
ATTR_DELETE_MESSAGE = "delete_message"
ATTR_TIMEOUT = "timeout"
ATTR_DISABLE_AFTER = "disable_after"

MAX_MESSAGE = 2000
MAX_DOWNLOAD_BYTES = 8_000_000

ISSUE_PUBLIC_BOT = "public_bot"
SECURITY_URL = "https://github.com/wwoutt/ha-discord-plus/blob/main/SECURITY.md"

SUBENTRY_TARGET = "target"  # notify entity per Discord channel, user or person
CONF_TARGET = "target"
