# 6. Reference

Every action, field, event, entity, right, setting and limit of Discord Plus. For an overview of
what is built in, see [0. Everything Discord Plus can do](00-overview.md).

## Contents

- Actions: [`notify.<name>`](#notifyname), [notify targets](#notifysend_message-with-a-notify-target),
  [`send_message`](#discord_plussend_message), [`edit_message`](#discord_plusedit_message),
  [`delete_message`](#discord_plusdelete_message), [`send_control_panel`](#discord_plussend_control_panel),
  [`set_status_board`](#discord_plusset_status_board), [`remove_status_board`](#discord_plusremove_status_board),
  [`ask`](#discord_plusask), [`set_commands`](#discord_plusset_commands), [`set_status`](#discord_plusset_status),
  [`send_summary`](#discord_plussend_summary)
- Parts: [Button](#button), [Select menu](#select-menu), [Form](#form)
- Events: [`discord_plus_klik`](#event-discord_plus_klik), [`discord_plus_poll_vote`](#event-discord_plus_poll_vote),
  [`discord_plus_message`](#event-discord_plus_message), [`discord_plus_reaction`](#event-discord_plus_reaction),
  [`discord_plus_command`](#event-discord_plus_command), [`discord_plus_denied`](#event-discord_plus_denied)
- [Rights IDs](#rights-ids), [Control actions](#control-actions), [Settings](#settings),
  [Entities](#entities), [Device triggers](#device-triggers), [Repairs](#repairs),
  [Diagnostics](#diagnostics), [Limits](#limits), [What the bot needs from Discord](#what-the-bot-needs-from-discord)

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
| `message` | yes* | text | Max. 2000 characters. *May be empty with an embed, layout, poll or attachment |
| `buttons` | no | list | See [Button](#button) |
| `images` | no | list | As above; also `media-source://media_source/local/…` ("My media") |
| `urls` | no | list | As above |
| `verify_ssl` | no | yes/no | Default yes |
| `embed` | no | object | As above |
| `select` | no | object | See [Select menu](#select-menu) |
| `delete_after` | no | number | Delete the message after this many seconds (1 to 604800). Kept over a restart of Home Assistant. |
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
| `reaction_id` | no | text | Reactions on the message fire [`discord_plus_reaction`](#event-discord_plus_reaction); rights as for this `custom_id` |
| `expires` | no | number | Buttons and menus stop working after this many seconds (10 to 2592000) |
| `once` | no | yes/no | Only the first allowed click counts; then the buttons turn grey |
| `show_choice` | no | yes/no | Write "✔ name chose label" under the message after each allowed click |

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

### `discord_plus.ask`

Sends a question and waits for the first allowed answer. See [Ask](11-input-and-more-control.md#ask-and-wait-for-the-answer).

| Field | Required | Type | Explanation |
|---|---|---|---|
| `channel_id` | yes | text | One channel, user or `person.x` |
| `message` | yes | text | The question |
| `buttons` / `select` | one of them | list / object | No link buttons, control buttons or forms |
| `embed`, `mentions`, `silent` | no | | As for `send_message` |
| `timeout` | no | number | Seconds to wait, 10 to 3600 (default 300) |
| `disable_buttons` | no | yes/no | Grey out the buttons afterwards (default yes) |

Response: `answered`, and when answered the [click event](#event-discord_plus_klik) fields; always
`message_id` and `channel_id`.

### `discord_plus.set_commands`

| Field | Required | Type | Explanation |
|---|---|---|---|
| `commands` | yes | list | Up to 20: `name` (1 to 32 lower case letters, digits, `-`, `_`; not `ha` or `link`), `description`, `options` (up to 10: `name`, `description`, `type` = `string`/`integer`/`number`/`boolean`/`user`/`channel`/`role`, `required`, `choices`) |

Replaces the earlier list. See [Your own slash commands](11-input-and-more-control.md#your-own-slash-commands).

### `discord_plus.set_status`

What the bot shows under its name. Kept over a restart. See [Bot status](12-safety-ha-and-panel.md#bot-status).

| Field | Explanation |
|---|---|
| `text` | Status text (max. 128); empty removes it |
| `type` | `custom` (default), `playing`, `listening`, `watching`, `competing` |
| `status` | `online` (default), `idle`, `dnd`, `invisible` |

### `discord_plus.send_summary`

Summary of the activity log. See [Daily summary](12-safety-ha-and-panel.md#daily-summary).

| Field | Explanation |
|---|---|
| `hours` | Period, 1 to 168 (default 24) |
| `send` | DM to the admins (default yes); the text is also returned as response (`text`, `count`) |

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
| `cooldown` | Optional: seconds (1 to 86400) before the same user may use this button again |

Max. 25 buttons per message, 5 per row. With a select menu: max. 20 buttons.

### Select menu

| Field | Explanation |
|---|---|
| `custom_id` | Required, 1 to 100 characters, must not start with `dp:`. Rights work like for buttons. |
| `type` | `string` (default), or `user`, `role`, `channel`, `mentionable`: Discord fills the list, no `options` |
| `options` | Required for `string`, 1 to 25. Plain text (`Film`), or `label` (required), `value` (default: the label), `description`, `emoji`, `default` (pre-selected) |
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
| `fields[].type` | `text` (default), `select` (needs `options`, up to 25 texts) or `file` (upload) |
| `fields[].max_values` | For `select`: how many may be chosen; for `file`: how many files (max. 10) |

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
| `files` | forms with a file field | List of `field`, `name`, `url`, `content_type`, `size` |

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

## Event `discord_plus_message`

| Field | Explanation |
|---|---|
| `source` | `dm` (direct message to the bot) or `context_menu` (Apps → Send to Home Assistant) |
| `content` | Text of the message (max. 2000 characters) |
| `attachments` | List of `name`, `url`, `content_type`, `size` |
| `user_id`, `user_name`, `person`, `roles` | Who sent it (DM) or who used the menu |
| `author_id`, `author_name` | `context_menu` only: who wrote the message |
| `channel_id`, `message_id` | Where the message is |

Rights: `dm` for DMs, `send_to_ha` for the menu.

## Event `discord_plus_reaction`

| Field | Explanation |
|---|---|
| `reaction_id` | `reaction_id` of the message |
| `emoji` | The emoji (`👍`, or `<:name:id>` for a server emoji) |
| `user_id`, `user_name`, `person`, `roles` | Who reacted |
| `channel_id`, `message_id` | Where |

## Event `discord_plus_command`

| Field | Explanation |
|---|---|
| `command` | Name of your command |
| `options` | Option values by name |
| `user_id`, `user_name`, `person`, `roles`, `channel_id` | Who and where |

Rights: `cmd:<name>`.

## Event `discord_plus_denied`

| Field | Explanation |
|---|---|
| `reason` | `no_access`, `link_rule` or `rate_limit` |
| `what` | What was tried (`custom_id`, `action entity_id`, `/ha entity_id`, `dm`, `cmd:<name>`, `reaction_id`) |
| `user_id`, `user_name`, `channel_id` | Who and where |

## Rights IDs

What you can allow per role, user or person in the panel (Rights → a role → Buttons in messages).
Admins may always do everything.

| Rights ID | Allows |
|---|---|
| a `custom_id` (`pb_open`), or a pattern (`pb_*`, `*`) | Buttons, select menus and forms with that `custom_id`; answers to `discord_plus.ask` |
| the `custom_id` of a poll | Votes in that poll |
| the `reaction_id` of a message | Emoji reactions on that message |
| `dm` | Direct messages to the bot |
| `assist` | Talking to Assist in a DM (also needs `dm`, a linked person with an HA user and Assist switched on) |
| `send_to_ha` | The message menu Apps → Send to Home Assistant |
| `cmd:<name>` | Your own slash command `/<name>` |

Entities are allowed separately (Rights → a role → Control entities): single entities, areas,
types (domains) and labels, plus "sensitive" for covers, locks, valves, alarms and cameras.
`/link` needs no rights: it only asks an admin.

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
| `brightness_up` / `brightness_down` | Brighter / Dimmer (20 %) | light |
| `color_warm` / `color_cold` | Warm white / Cool white | light with colour temperature |
| `volume_up` / `volume_down` / `volume_mute` | Volume up / down / Mute (toggles) | media_player |
| `media_next_track` / `media_previous_track` | Next / Previous | media_player |
| `source=<name>` | Source: name | media_player (only names in its source list) |
| `position_up` / `position_down` | Open more / Close more (25 %) | cover with a position |
| `open_cover_tilt` / `close_cover_tilt` | Tilt open / Tilt closed | cover |
| `toggle`, `turn_on`, `turn_off` | | also climate, humidifier, siren; `turn_on`/`turn_off` water_heater |
| `temperature_up` / `temperature_down` | Warmer / Cooler (one step) | climate, water_heater |
| `hvac_mode=<mode>` / `preset_mode=<preset>` | HVAC mode / Preset: value | climate (only its own modes) |
| `start` / `pause` / `stop` / `return_to_base` | | vacuum (`start`, `pause` also timer) |
| `start_mowing` / `pause` / `dock` | | lawn_mower |
| `alarm_arm_home` / `alarm_arm_away` / `alarm_arm_night` / `alarm_disarm` | | alarm_control_panel |
| `open_valve` / `close_valve` / `stop_valve` / `toggle` | | valve |
| `select_next` / `select_previous` / `option=<option>` | | input_select, select |
| `increment` / `decrement` | Up / Down | input_number, number, counter |
| `reset` | Reset | counter |
| `cancel` | Cancel | timer |
| `snapshot` | Snapshot (private picture) | camera |

Sensitive domains (only through domain, area or label with "sensitive" ticked): cover, lock,
valve, alarm_control_panel, camera. "Are you sure?" for: unlock, all cover actions except stop,
disarm, valve actions except stop.

An action waits at most 15 seconds for HA; if it takes longer you get "Home Assistant did not respond
in time". The action may still complete.

## Settings

| Where | Setting | Explanation |
|---|---|---|
| Add integration | Admins | Discord user IDs, comma separated, at least one |
| Add integration | Notify service name | Becomes `notify.<name>`; change it later with Reconfigure |
| Add integration | Bot token | Empty = take over from the official Discord integration |
| Integration → Configure | Admins | Same list as in the panel |
| Integration → Configure | Language for public bot texts | Default: the HA language |
| Integration → Configure | Discord status of linked people | Off by default; needs privileged intents ([12](12-safety-ha-and-panel.md#discord-status-of-people)) |
| Integration → ⋮ → Reconfigure | Notify service name | Changes `notify.<name>` |
| Panel → Rights → a role → Limits | Limits | Time, days, until, channels |
| Panel → Roles → Buttons in messages | Permissions per role | Allowed `custom_id`s and patterns (`*`, `?`) |
| Panel → Roles → Control entities | Permissions per role | Areas, types, labels, single entities, sensitive yes/no |
| Panel → Admins | Admins | Discord user IDs, shown with their Discord name |
| Panel → Slash command /ha | `/ha`, `/link` and the message menu | On/off |
| Panel → Slash command /ha | Assist in direct messages | On/off (default off) |
| Panel → Discord users and HA people | Links | Discord user → person, with rules for risky actions: home, zones, quiet hours, phone, PIN, second admin |
| Integration → Add notify target | Notify target | One `notify.*` entity per channel, user or person |

Only one Discord Plus (one bot) can be set up at a time; one bot can be on many servers.

## Entities

Entity IDs depend on when you installed (see the note in [0](00-overview.md#10-entities-devices-and-device-triggers)); the IDs below are examples.

| Entity | State | Attributes |
|---|---|---|
| `binary_sensor.discord_plus_connected` | On while connected | |
| `sensor.discord_plus_latency` | Round trip in ms | |
| `sensor.<server>_in_voice` | People in a voice channel of that server | `channels`: channel → names |
| `sensor.discord_plus_discord_status_<person>` | online, idle, dnd, offline (only with the presence option) | `person` |
| `calendar.discord_plus_discord_events` | Scheduled events of the servers | |
| `event.discord_activity` | Last allowed input from Discord; `event_type`: button, select, form, control, poll_vote, message, reaction, command | The data of that event; `content`, `fields`, `files`, `attachments` and `options` are not kept in the history |
| `sensor.last_discord_action_<person>` | Time of the last allowed click or action from Discord by a Discord account linked to that person | `person`, `entity_id`, `action`, `label`, `user_name`, `channel_id` |

## Device triggers

Automation editor → **Device** → Discord Plus (the bot device):

| Trigger | Bus event | Optional filter (field `custom_id`) |
|---|---|---|
| Button, menu or form used | `discord_plus_klik` | `custom_id` |
| Poll vote | `discord_plus_poll_vote` | `custom_id` of the poll |
| Direct message to the bot | `discord_plus_message` | |
| Reaction | `discord_plus_reaction` | `reaction_id` |
| Own command used | `discord_plus_command` | command name |
| Attempt refused | `discord_plus_denied` | |

## Repairs

Settings → Repairs can show:

| Repair | Means | Fix |
|---|---|---|
| Public Bot is on | Anyone can add your bot to their server | Developer Portal → Installation → Install Link: None; Bot → Public Bot off |
| Cannot set up slash commands | The bot was invited without `applications.commands` | Invite it again with `bot` and `applications.commands`, then reload |
| Discord status of people needs intents | Discord refused the presence intents; the option was switched off | Developer Portal → Bot → Presence Intent and Server Members Intent on, then switch the option on again |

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
| Embeds per message | 10 |
| Select menu options | 25 |
| Form fields | 5 (file fields up to 10 files) |
| Reactions added by the bot | 20 |
| Mentions | 25 |
| Entities per control panel | 24 |
| Live control panels / status boards | 50 / 20 |
| Own slash commands | 20, each up to 10 options |
| Results in the `/ha` suggestions | 25 |
| `/ha` favourites per person | 24 |
| Open `/link` requests | 20 |
| Channels per limit | 25 |
| Known buttons in the panel | The newest 100 (forms and cooldowns of older buttons are forgotten) |
| Messages with `expires`, `once`, `show_choice` or `reaction_id` | The newest 500 |
| Rate limit | 20 clicks, commands, DMs and reactions per 30 s per person |
| PIN | 4 to 12 digits; 3 wrong tries lock it for 5 minutes |
| Time to answer | "Are you sure?" 60 s, phone 60 s, second admin 5 minutes, `ask` 10 s to 1 hour |
| HA action timeout | 15 s |

## What the bot needs from Discord

| | Needed for |
|---|---|
| Scope `bot` | Everything |
| Scope `applications.commands` | `/ha`, `/link`, the message menu and your own commands |
| View Channels, Send Messages | Messages |
| Embed Links | Embeds |
| Attach Files | `images`, `urls`, `camera`, `chart`, `tts` |
| Read Message History | Recommended; needed for `reply_to` and `reactions` |
| Add Reactions | `reactions` |
| Pin Messages (or Manage Messages) | `pin` |
| Create Public Threads, Send Messages in Threads | `thread_name` and posting in threads |
| Mention @everyone, @here and All Roles | `mentions` with `everyone`, `here` or a role that is not mentionable |
| Privileged Gateway Intents | **None** (poll votes, DMs, reactions and voice use normal intents). Only the option "Discord status of linked people" needs Presence Intent and Server Members Intent |
