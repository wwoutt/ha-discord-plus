# 6. Reference

## Actions

### `notify.<name>`

| Field | Type | Explanation |
|---|---|---|
| `message` | text | Max. 2000 characters; longer text is cut off |
| `target` | list | Channel or user IDs, or `person.x` (required) |
| `data.images` | list | File paths, must be allowed (`allowlist_external_dirs`) |
| `data.urls` | list | Attachments to download, max. 8 MB each, must be allowed (`allowlist_external_urls`) |
| `data.verify_ssl` | yes/no | Verify SSL when downloading (default yes) |
| `data.embed` | object | `title`, `description`, `color`, `url`, `fields`, `footer`, `author`, `thumbnail`, `image` |
| `data.buttons` | list | See [Button](#button) |
| `data.select` | object | See [Select menu](#select-menu) |
| `data.delete_after` | number | Delete the message after this many seconds (1 to 604800) |

### `notify.send_message` with a notify target

Add a target under Devices & services → Discord Plus → **Add notify target** (a name and a channel
ID, user ID or `person.x`). Each target is a `notify.*` entity:

```yaml
action: notify.send_message
target:
  entity_id: notify.family
data:
  title: Dinner          # optional, shown in bold above the text
  message: Food is ready
```

Only text and title; use `discord_plus.send_message` for buttons, images and embeds.

### `discord_plus.send_message`

| Field | Required | Type | Explanation |
|---|---|---|---|
| `channel_id` | yes | text or list | Channel or user ID(s), or `person.x` for the linked Discord users |
| `message` | yes | text | Max. 2000 characters |
| `buttons` | no | list | See [Button](#button) |
| `images` | no | list | As above |
| `urls` | no | list | As above |
| `verify_ssl` | no | yes/no | Default yes |
| `embed` | no | object | As above |
| `select` | no | object | See [Select menu](#select-menu) |
| `delete_after` | no | number | Delete the message after this many seconds (1 to 604800). Forgotten when Home Assistant restarts. |
| `embeds` | no | list | Up to 10 embeds (together with `embed`) |
| `camera` | no | list | Camera entities: a snapshot of each is attached |
| `chart` | no | object | `entities` (1 to 5), `hours` (default 24), `title`: a line chart is attached |
| `tts` | no | object | `message`, `engine`, `language`, `options`, `filename`: spoken text is attached |
| `poll` | no | object | See [Polls](10-polls-layouts-boards.md#polls) |
| `layout` | no | list | See [Layouts](10-polls-layouts-boards.md#layouts) |
| `silent` | no | yes/no | No push notification |
| `reply_to` | no | text | Message ID to reply to |
| `thread_name` | no | text | Start a thread on the message (max. 100 characters) |
| `mentions` | no | list | User IDs, `person.x`, `role:<ID>`, `everyone`, `here`: only these are pinged |
| `reactions` | no | list | Up to 20 emoji the bot adds |
| `pin` | no | yes/no | Pin the message |

`message` may stay empty when there is an embed, layout, poll or attachment. All options above
also work in `data:` of `notify.<name>`.

Response (with `response_variable`): `message_id` (first message) and `message_ids` (all).

### `discord_plus.edit_message`

Changes a message the bot sent. A field you leave out stays as it is; give it empty (`null`, `[]`)
to remove it.

| Field | Required | Type | Explanation |
|---|---|---|---|
| `channel_id` | yes | text | Channel of the message (`trigger.event.data.channel_id`) |
| `message_id` | yes | text | The message (`trigger.event.data.message_id` or the response of `send_message`) |
| `message` | no | text | New text |
| `embed` | no | object | New embed; `null` removes it |
| `buttons` | no | list | New buttons; `[]` removes all buttons **and** the select menu |
| `select` | no | object | New select menu; `null` removes it |
| `disable_buttons` | no | yes/no | Grey out the buttons and menu that are there now (they stay visible; link buttons stay usable) |
| `append` | no | text | Add this under the current text (or under `message`) |
| `layout` | no | list | New layout, for a message sent with a layout |
| `pin` | no | yes/no | `true` pins, `false` unpins |
| `reactions` | no | list | Emoji to add |
| `end_poll` | no | yes/no | Close the poll of this message now |

`buttons` and `select` are replaced together: give both if you change one and want to keep the other.

### `discord_plus.delete_message`

| Field | Required | Type | Explanation |
|---|---|---|---|
| `channel_id` | yes | text | Channel of the message |
| `message_id` | yes | text | The message; already deleted is fine |

### `discord_plus.send_control_panel`

| Field | Required | Type | Explanation |
|---|---|---|---|
| `channel_id` | yes | text or list | Channel ID(s), or `person.x` for the linked Discord users |
| `entities` | yes | list | 1 to 24 entities from the [supported domains](05-control.md#what-can-be-controlled) |
| `title` | no | text | Heading of the panel (default "Controls" in the Home Assistant language, max. 200 characters) |
| `live` | no | yes/no | Update the panel when its entities change (default yes; the 50 newest panels) |

Response: `message_id` and `message_ids`.

### `discord_plus.set_status_board`

| Field | Required | Type | Explanation |
|---|---|---|---|
| `board_id` | yes | text | Your own name for the board; the same name again changes it |
| `channel_id` | yes | text | Channel ID, or a user ID for a DM |
| `message` | yes | template | Rendered when its entities change (at most every 10 s); max. 2000 characters after rendering |

### `discord_plus.remove_status_board`

| Field | Required | Type | Explanation |
|---|---|---|---|
| `board_id` | yes | text | The board |
| `delete_message` | no | yes/no | Also delete the message in Discord (default yes) |

### Button

| Field | Explanation |
|---|---|
| `label` | Required, 1 to 80 characters |
| `custom_id` | 1 to 100 characters, must not start with `dp:` |
| `entity_id` + `action` | Instead of `custom_id`: control button. The action must fit the domain. |
| `style` | `primary`, `secondary` (default), `success`, `danger` |
| `emoji` | Optional |
| `row` | Optional: row 0 to 4 |
| `url` | Instead of `custom_id`: a link button that opens this website (no event, no rights) |
| `form` | Optional: the button opens a [pop-up form](#form). Not for control buttons. |

Max. 25 buttons per message, 5 per row. With a select menu: max. 20 buttons.

### Select menu

| Field | Explanation |
|---|---|
| `custom_id` | Required, 1 to 100 characters, must not start with `dp:`. Rights work like for buttons. |
| `options` | Required, 1 to 25. Plain text (`Film`), or `label` (required), `value` (default: the label), `description`, `emoji`, `default` (pre-selected) |
| `placeholder` | Grey text when nothing is chosen, max. 150 characters |
| `min_values` / `max_values` | How many options may be chosen (default 1 and 1) |

### Form

| Field | Explanation |
|---|---|
| `title` | Required, max. 45 characters |
| `fields` | Required, 1 to 5 fields |
| `fields[].label` | Required, max. 45 characters |
| `fields[].id` | Name of the answer in the event (default: the label in lower case, `Minutes` → `minutes`) |
| `fields[].style` | `short` (one line, default) or `paragraph` (several lines) |
| `fields[].placeholder` | Grey example text, max. 100 characters |
| `fields[].value` | Pre-filled text |
| `fields[].required` | Default yes |
| `fields[].min_length` / `max_length` | 0 to 4000 |

Discord Plus remembers the form with the button's `custom_id` (the newest 100 buttons). Using the
same `custom_id` with another form replaces it.

## Event `discord_plus_klik`

| Field | Always | Explanation |
|---|---|---|
| `custom_id` | yes | For control actions: `dp:<action>:<entity_id>` |
| `label` | yes | Button text (for control actions: the name of the action) |
| `user_id` | yes | Discord ID of the person who clicked (text) |
| `user_name` | yes | Discord user name |
| `person` | yes | [Linked HA person](04-permissions.md#link-discord-users-to-ha-people) (`person.x`), or `null` |
| `roles` | yes | List of role IDs (text), empty in a DM |
| `channel_id` | yes | Channel where the click happened |
| `message_id` | yes | Message that was clicked under; `null` for `/ha` |
| `value` | not for control | Chosen menu value or first form answer; `null` for a button |
| `values` | not for control | All chosen menu values or all form answers; `[]` for a button |
| `fields` | not for control | Form answers by field `id`; `{}` otherwise |
| `entity_id` | control only | Entity that was controlled |
| `action` | control only | Action that was run |

Only allowed clicks fire an event. A button with a form fires its event when the form is sent,
not when the button is clicked. A `status` request through `/ha` and the 🔄 refresh button do
not fire an event.

## Event `discord_plus_poll_vote`

| Field | Explanation |
|---|---|
| `custom_id` | `custom_id` of the poll |
| `question` | The question |
| `answer` / `answer_id` | Text and number (from 1) of the answer |
| `vote` | `add` or `remove` |
| `user_id`, `user_name`, `person`, `roles` | Who voted |
| `channel_id`, `message_id` | Where the poll is |

Only votes of people with permission for the `custom_id` fire this event.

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
| Panel → Slash command /ha | `/ha` and `/link` | On/off |
| Panel → Discord users and HA people | Links | Discord user → person, with rules for unlocking and covers |
| Integration → Add notify target | Notify target | One `notify.*` entity per channel, user or person |

Only one Discord Plus (one bot) can be set up at a time.

## Sensors

| Entity | State | Attributes |
|---|---|---|
| `sensor.last_discord_action_<person>` | Time of the last allowed click or action from Discord by a Discord account linked to that person | `person`, `entity_id`, `action`, `label`, `user_name`, `channel_id` |

## Diagnostics

Devices & services → Discord Plus → ⋮ → **Download diagnostics** gives a file you can attach to an
issue. It holds counts and settings only: no bot token, no Discord IDs, no names and no people.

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
| Attach Files | `images`, `urls`, `camera`, `chart`, `tts` |
| Read Message History | Recommended; needed for `reply_to` and `reactions` |
| Add Reactions | `reactions` |
| Pin Messages (or Manage Messages) | `pin` |
| Create Public Threads, Send Messages in Threads | `thread_name` and posting in threads |
| Mention @everyone, @here and All Roles | `mentions` with `everyone`, `here` or a role that is not mentionable |
| Privileged Gateway Intents | **None** (poll votes use a normal intent) |
