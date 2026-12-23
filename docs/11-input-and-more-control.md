# 11. More input from Discord, and more to control

Version 1.15 adds two groups of features:

- **Input:** Discord users can do more than click buttons. They can send a DM to the bot, talk to
  Assist, react with an emoji, use your own slash commands, send a message to HA from the
  message menu and answer a question that an automation waits for.
- **Control:** thermostats, vacuums, alarms, valves, media volume and more. `/ha` gets areas,
  favourites and a private control panel. Risky actions can need a PIN or a second admin.

Every input checks permissions first, the same way buttons do: admins may do everything, and
roles, users and people may do only what you allow in the panel
([4. Permissions](04-permissions.md)).

## Contents

- [The event entity "Discord activity"](#the-event-entity-discord-activity)
- [Direct messages to the bot](#direct-messages-to-the-bot)
- [Talk to Assist](#talk-to-assist)
- [Reactions as input](#reactions-as-input)
- [Ask and wait for the answer](#ask-and-wait-for-the-answer)
- [Buttons that expire, work once or have a cooldown](#buttons-that-expire-work-once-or-have-a-cooldown)
- [Menus for users, roles and channels](#menus-for-users-roles-and-channels)
- [Forms with a menu or a file upload](#forms-with-a-menu-or-a-file-upload)
- [Your own slash commands](#your-own-slash-commands)
- [Message menu: Send to Home Assistant](#message-menu-send-to-home-assistant)
- [More to control](#more-to-control)
- [/ha: areas, favourites and a private panel](#ha-areas-favourites-and-a-private-panel)
- [PIN and a second admin](#pin-and-a-second-admin)

## The event entity "Discord activity"

Discord Plus adds one entity: `event.discord_activity`. It fires on every allowed input from
Discord. Its event type tells you what it was:

| Event type | What happened | Same data as the bus event |
|---|---|---|
| `button` | Button clicked | `discord_plus_klik` |
| `select` | Menu choice | `discord_plus_klik` |
| `form` | Form sent | `discord_plus_klik` |
| `control` | Entity controlled | `discord_plus_klik` |
| `poll_vote` | Vote in a poll | `discord_plus_poll_vote` |
| `message` | DM to the bot or "Send to Home Assistant" | `discord_plus_message` |
| `reaction` | Emoji reaction | `discord_plus_reaction` |
| `command` | One of your own slash commands | `discord_plus_command` |

DM texts (`content`), form answers (`fields`, `files`), attachments and command `options` are
not saved in the history database: every Home Assistant user can read that history. Automations
that trigger on the entity or the bus event still get them.

You can use it in the automation editor with a **State** trigger on the entity and a condition on
the `event_type` attribute. The bus events (Trigger → Event) carry the full data; the entity cuts
long texts to 255 characters.

## Direct messages to the bot

A DM to the bot fires `discord_plus_message`:

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_message
    event_data:
      source: dm
actions:
  - action: persistent_notification.create
    data:
      message: "{{ trigger.event.data.user_name }}: {{ trigger.event.data.content }}"
```

**Rights:** `dm` (panel → role or user → Buttons in messages → "Direct messages to the bot").
Admins always may. DMs from others are ignored without a reply.

Fields: `source` (`dm`), `content`, `attachments` (name, url, content_type, size), `user_id`,
`user_name`, `person`, `roles` (roles on all servers the bot shares with them), `channel_id`,
`message_id`.

Discord sends the text of a DM to bots without extra settings. Messages in server channels are
not read: that would need the privileged Message Content intent.

## Talk to Assist

With **Assist in direct messages** switched on (panel → Slash command /ha), a DM is also sent to
the Home Assistant voice assistant, and its answer comes back as a DM.

Three conditions, all needed:

1. The switch in the panel is on.
2. The Discord user is linked to an HA person **with an HA user** ([link people](04-permissions.md#link-discord-users-to-ha-people)).
3. They have the right `assist` ("Talk to Assist").

Assist then runs **as their own HA user**, so the logbook shows who it was. Assist can control
everything that is exposed to it under Settings → Voice assistants → Expose, regardless of the
entity rights in Discord Plus. Only give `assist` to people you would also give the HA app.
See [Security](../SECURITY.md#assist-in-direct-messages).

## Reactions as input

Send a message with `reaction_id`, and emoji reactions on it fire `discord_plus_reaction`:

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "Pizza tonight? 🍕 yes, 🥗 no"
  reactions: ["🍕", "🥗"]
  reaction_id: pizza_vote
```

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_reaction
    event_data:
      reaction_id: pizza_vote
      emoji: "🍕"
```

Rights: like a button with `custom_id` `pizza_vote` (it shows up in the panel). The bot's own
reactions and reactions on other messages are ignored. Removing a reaction fires nothing.

Fields: `reaction_id`, `emoji`, `user_id`, `user_name`, `person`, `roles`, `channel_id`,
`message_id`. The 500 newest messages with `reaction_id`, `expires` or `once` are remembered.

## Ask and wait for the answer

`discord_plus.ask` sends a question and waits for the first allowed click. The answer comes back
as the response, so one script does it all:

```yaml
- action: discord_plus.ask
  data:
    channel_id: person.sam
    message: "Someone is at the door. Open?"
    buttons:
      - label: Open
        custom_id: door_open
        style: success
      - label: No
        custom_id: door_no
    timeout: 120
  response_variable: answer
- if: "{{ answer.answered and answer.custom_id == 'door_open' }}"
  then:
    - action: lock.unlock
      target:
        entity_id: lock.front_door
```

Response: `answered` (true/false), and when answered the fields of the click event
(`custom_id`, `label`, `value`, `values`, `user_id`, `user_name`, `person`, …), plus
`message_id` and `channel_id`. After the answer or the timeout (10 to 3600 s, default 300) the
buttons turn grey (`disable_buttons: false` keeps them). A select menu works too. Link buttons,
control buttons and buttons with a form are not possible here.

The click also fires `discord_plus_klik` as usual. The person who clicks needs the right for the
`custom_id`.

## Buttons that expire, work once or have a cooldown

| Where | Field | Effect |
|---|---|---|
| Message | `expires` | After this many seconds (10 s to 30 days) clicks only get "expired" |
| Message | `once` | The first allowed click counts; then all buttons turn grey and later clicks get "already answered". Control buttons (`entity_id`) in that message keep working until `expires`. |
| Button | `cooldown` | The same user can use this button again only after this many seconds (1 to 86400) |

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "Who takes out the bins?"
  once: true
  expires: 3600
  buttons:
    - label: Me!
      custom_id: bins_me
      cooldown: 60
```

`expires` and `once` survive a restart. A cooldown is kept in memory only.

## Menus for users, roles and channels

A select menu with `type` `user`, `role`, `channel` or `mentionable` lets people pick from
Discord itself. It has no `options`:

```yaml
select:
  custom_id: pick_cook
  type: user
  placeholder: Who cooks tonight?
```

The event gets the IDs in `values` and the names in `label`.

## Forms with a menu or a file upload

A form field can have `type: select` (with `options`, and `max_values`) or `type: file` (an
upload, `max_values` = number of files, at most 10):

```yaml
buttons:
  - label: Report a fault
    custom_id: fault
    form:
      title: Report a fault
      fields:
        - label: Where
          type: select
          options: [Kitchen, Bathroom, Garden]
        - label: Photo
          type: file
          required: false
        - label: What is wrong
          style: paragraph
```

`fields` in the event: the chosen option (only real options count) and, for a file field, the
URL(s). The event also gets `files` (field, name, url, content_type, size). Discord keeps
uploaded files for a limited time: download them in your automation if you want to keep them.

## Your own slash commands

```yaml
action: discord_plus.set_commands
data:
  commands:
    - name: vacuum
      description: Start the vacuum
      options:
        - name: room
          required: true
          choices: [kitchen, hall, living]
    - name: doorbell
      description: Ring the doorbell chime
```

Using `/vacuum room:kitchen` fires `discord_plus_command` with `command: vacuum` and
`options: {room: kitchen}`. Option types: `string` (default), `integer`, `number`, `boolean`,
`user`, `channel`, `role`. Up to 20 commands with 10 options each.

**Rights:** `cmd:<name>`, for example `cmd:vacuum`. They appear in the panel as `/vacuum` among
the buttons. `cmd:*` allows all your own commands.

Calling `set_commands` again replaces the list; commands no longer in it are removed. Only
commands Discord Plus made are ever removed. `/ha` and `/link` are reserved.

## Message menu: Send to Home Assistant

With `/ha` switched on, a message also gets **Apps → Send to Home Assistant** (right click or
long press). It fires `discord_plus_message` with `source: context_menu`, the message text
(`content`), its attachments, who sent it (`author_id`, `author_name`) and who used the menu
(`user_id`, `user_name`, `person`). Rights: `send_to_ha`.

Use it to save a message as a to-do, add a shopping item, or forward a photo.

## More to control

New domains and actions. See [6. Reference](06-reference.md#control-actions) for the full list.

| Domain | Actions |
|---|---|
| `light` | also `brightness_up`, `brightness_down` (20 %), `color_warm`, `color_cold` |
| `media_player` | also `volume_up`, `volume_down`, `volume_mute`, `media_next_track`, `media_previous_track`, `source=<name>` |
| `cover` ⚠ | also `position_up`, `position_down` (25 %), `open_cover_tilt`, `close_cover_tilt` |
| `climate` | `toggle`, `turn_on`, `turn_off`, `temperature_up`, `temperature_down`, `hvac_mode=<mode>`, `preset_mode=<preset>` |
| `water_heater` | `turn_on`, `turn_off`, `temperature_up`, `temperature_down` |
| `vacuum` | `start`, `pause`, `stop`, `return_to_base` |
| `lawn_mower` | `start_mowing`, `pause`, `dock` |
| `alarm_control_panel` ⚠ | `alarm_arm_home`, `alarm_arm_away`, `alarm_arm_night`, `alarm_disarm` |
| `valve` ⚠ | `open_valve`, `close_valve`, `stop_valve`, `toggle` |
| `input_select`, `select` | `select_next`, `select_previous`, `option=<option>` |
| `input_number`, `number`, `counter` | `increment`, `decrement` (`counter` also `reset`) |
| `humidifier`, `siren` | `toggle`, `turn_on`, `turn_off` |
| `timer` | `start`, `pause`, `cancel` |
| `camera` ⚠ | `snapshot`: the picture comes back privately to whoever asked |

**Actions with a value** (`hvac_mode=heat`, `source=Netflix`, `option=Movie`) only accept a value
that the entity itself offers. `/ha` suggests them for the chosen entity.

**Sensitive** (⚠): only through domain, area or label when the role has "sensitive" ticked; an
entity ticked one by one is always allowed. Disarming an alarm and opening or closing a valve ask
"are you sure?" first, like unlocking. Arming does not. An alarm that wants a code asks for it in
a pop-up; the code is never stored. A camera snapshot only goes to the person who asked.

**Richer status:** status lines now show temperatures (current → target), position,
brightness, what is playing, when a timer ends, the battery level and, for `/ha` answers, when
the state last changed ("5 minutes ago", in everyone's own time zone).

## /ha: areas, favourites and a private panel

- `/ha` **without an entity** gives a **private control panel**: your favourites, or everything
  you may control (max. 24).
- `/ha area:Kitchen` gives a private panel of that area. The suggestions only show areas with
  something you may control.
- `/ha entity:… area:…`: the entity suggestions only show that area.
- `/ha entity:…` without an action shows the status with a **⭐ button**: add it to (or remove it
  from) your favourites. Up to 24 favourites per Discord user, kept across restarts.
- The **action** option now suggests only the actions of the chosen entity, including the values
  (`HVAC mode: heat`).

A private panel works like a channel panel, only you see it. 🔄 updates it.

## PIN and a second admin

Two extra rules per link (panel → Discord users and HA people → Rules):

| Rule | Effect |
|---|---|
| **PIN** | Before a risky action, a pop-up asks a PIN of 4 to 12 digits. Only a hash (PBKDF2) is stored; the panel never shows it. 3 wrong PINs: 5 minutes locked. |
| **A second admin approves** | Before a risky action, the other admins get a DM with Approve and Deny. Nothing happens until one approves; after 5 minutes it is cancelled. The person who asks can never approve themselves. |

"Risky" means the same as for confirmations: unlocking, moving covers, disarming an alarm,
opening or closing a valve. Order: "are you sure?" → PIN/code pop-up → phone confirmation →
second admin → action. Every step must pass.
