# 6. Reference

## Actions

### `notify.<name>`

| Field | Type | Explanation |
|---|---|---|
| `message` | text | Max. 2000 characters; longer text is cut off |
| `target` | list | Channel or user IDs (required) |
| `data.images` | list | File paths, must be allowed (`allowlist_external_dirs`) |
| `data.urls` | list | Attachments to download, max. 8 MB each, must be allowed (`allowlist_external_urls`) |
| `data.verify_ssl` | yes/no | Verify SSL when downloading (default yes) |
| `data.embed` | object | `title`, `description`, `color`, `url`, `fields`, `footer`, `author`, `thumbnail`, `image` |
| `data.buttons` | list | See [Button](#button) |

### `discord_plus.send_message`

| Field | Required | Type | Explanation |
|---|---|---|---|
| `channel_id` | yes | text or list | Channel or user ID(s) |
| `message` | yes | text | Max. 2000 characters |
| `buttons` | no | list | See [Button](#button) |
| `images` | no | list | As above |
| `urls` | no | list | As above |
| `verify_ssl` | no | yes/no | Default yes |
| `embed` | no | object | As above |

Response (with `response_variable`): `message_id` (first message) and `message_ids` (all).

### `discord_plus.send_control_panel`

| Field | Required | Type | Explanation |
|---|---|---|---|
| `channel_id` | yes | text or list | Channel ID(s) |
| `entities` | yes | list | 1 to 24 entities from the [supported domains](05-control.md#what-can-be-controlled) |
| `title` | no | text | Heading of the panel (default "Controls" in the Home Assistant language, max. 200 characters) |

Response: `message_id` and `message_ids`.

### Button

| Field | Explanation |
|---|---|
| `label` | Required, 1 to 80 characters |
| `custom_id` | 1 to 100 characters, must not start with `dp:` |
| `entity_id` + `action` | Instead of `custom_id`: control button. The action must fit the domain. |
| `style` | `primary`, `secondary` (default), `success`, `danger` |
| `emoji` | Optional |

Max. 25 buttons per message, 5 per row.

## Event `discord_plus_klik`

| Field | Always | Explanation |
|---|---|---|
| `custom_id` | yes | For control actions: `dp:<action>:<entity_id>` |
| `label` | yes | Button text (for control actions: the name of the action) |
| `user_id` | yes | Discord ID of the person who clicked (text) |
| `user_name` | yes | Discord user name |
| `roles` | yes | List of role IDs (text), empty in a DM |
| `channel_id` | yes | Channel where the click happened |
| `message_id` | yes | Message that was clicked under; `null` for `/ha` |
| `entity_id` | control only | Entity that was controlled |
| `action` | control only | Action that was run |

Only allowed clicks fire an event. A `status` request through `/ha` and the 🔄 refresh button do
not fire an event.

## Control actions

| Action | Name in Discord (English) | Domains |
|---|---|---|
| `status` | Status | all supported |
| `toggle` | Toggle | light, switch, input_boolean, fan, automation, cover |
| `turn_on` | On | light, switch, input_boolean, fan, automation, scene, script, media_player |
| `turn_off` | Off | light, switch, input_boolean, fan, automation, media_player |
| `press` | Press | button, input_button |
| `media_play_pause` | Play/pause | media_player |
| `open_cover` / `close_cover` / `stop_cover` | Open / Close / Stop | cover |
| `lock` / `unlock` | Lock / Unlock | lock |

An action waits at most 15 seconds for HA; if it takes longer you get "Home Assistant did not respond
in time". The action may still complete.

## Settings

| Where | Setting | Explanation |
|---|---|---|
| Add integration | Admins | Discord user IDs, comma separated, at least one |
| Add integration | Notify service name | Becomes `notify.<name>`; changing it later = remove and re-add the integration |
| Add integration | Bot token | Empty = take over from the official Discord integration |
| Integration → Configure | Admins | Same list as in the panel |
| Panel → Roles → Buttons in messages | Permissions per role | Allowed `custom_id`s and patterns (`*`, `?`) |
| Panel → Roles → Control entities | Permissions per role | Areas, types, labels, single entities, sensitive yes/no |
| Panel → Admins | Admins | Discord user IDs, shown with their Discord name |
| Panel → Slash command /ha | `/ha` | On/off |

Only one Discord Plus (one bot) can be set up at a time.

## Limits

| | |
|---|---|
| Message text | 2000 characters |
| Attachment from a URL | 8 MB |
| Buttons per message | 25 (5 rows of 5) |
| Button label | 80 characters |
| `custom_id` | 100 characters (for control buttons `dp:<action>:` counts too) |
| Entities per control panel | 24 |
| Results in the `/ha` suggestions | 25 |

## What the bot needs from Discord

| | Needed for |
|---|---|
| Scope `bot` | Everything |
| Scope `applications.commands` | `/ha` |
| View Channels, Send Messages | Messages |
| Embed Links | Embeds |
| Attach Files | `images` and `urls` |
| Read Message History | Recommended |
| Privileged Gateway Intents | **None** |
