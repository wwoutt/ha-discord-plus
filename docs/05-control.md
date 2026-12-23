# 5. Control Home Assistant from Discord

Besides buttons for your own automations, Discord Plus can control entities itself.
There are three ways:

| | What | For |
|---|---|---|
| **a. Control buttons** | A button under a normal message that does one action | "Turn the light off" under a notification |
| **b. Control panel** | A message with the state of a group of entities and a button per entity; updates itself | A dedicated "#control" channel |
| **c. `/ha`** | Slash command with suggestions | Quickly checking or switching something, anywhere on the server |

All three use the same permissions.

**Locks and covers ask first.** Unlocking a lock, or opening, closing or toggling a cover, first
shows a private question "⚠️ **Unlock**: Front door. Are you sure?" with the buttons **Unlock** and
**Cancel**. Only the person who clicked sees it, and it is valid for one minute. Rights are checked
again when they confirm. Locking and stopping a cover happen at once.

> 🔒 A control panel shows its states to everyone in the channel. Read [Security](../SECURITY.md)
> before you put locks or covers on Discord.

## What can be controlled?

Only fixed actions per kind of entity. Discord Plus never makes arbitrary service calls.

| Domain | Actions |
|---|---|
| `light`, `switch`, `input_boolean`, `fan`, `automation` | `toggle`, `turn_on`, `turn_off` |
| `scene`, `script` | `turn_on` |
| `button`, `input_button` | `press` |
| `media_player` | `media_play_pause`, `turn_on`, `turn_off`, volume, next/previous, source |
| `cover` ⚠ (curtains, shutters, garage doors) | `open_cover`, `close_cover`, `stop_cover`, `toggle`, position, tilt |
| `lock` ⚠ (locks) | `lock`, `unlock` |
| `climate`, `water_heater`, `humidifier`, `siren` | on/off, temperature up/down, HVAC mode, preset |
| `vacuum`, `lawn_mower`, `timer`, `counter` | start, pause, stop, back to base, … |
| `input_select`, `select`, `input_number`, `number` | next/previous/option, up/down |
| `alarm_control_panel` ⚠, `valve` ⚠ | arm/disarm (code in a pop-up), open/close/stop |
| `camera` ⚠ | `snapshot` (only you see the picture) |

`status` (only show the state) is always possible as well. All actions per domain:
[6. Reference](06-reference.md#control-actions) and
[11. More to control](11-input-and-more-control.md#more-to-control).

⚠ = **sensitive**, see below.

Want to start something else from Discord? Make it a **script**; scripts can be controlled.

## Setting permissions

Sidebar panel **Discord Plus** → **Roles** → open the card of a role (or add one with
**+ Add a Discord role…**) → part **Control entities**.

1. Give that role entities in one or more ways:
   - **Types**: for example Light = all lights;
   - **Areas**: all supported entities in that area (the area of the entity, or otherwise the
     area of its device);
   - **Labels**: all supported entities with that label. Tip: create a label "Discord" in HA and
     put it on exactly what may be shared;
   - **Single entities**: search and tick. Entities already allowed through domain, area or label
     are shown ticked in grey with the reason.
2. **Sensitive domains**: locks and covers only count through domain, area or label once you tick
   **"Also sensitive domains …"**. A lock you tick as a **single entity** is always allowed. That
   way you can give a role "everything in the living room" without the front door slipping in.
3. The card header shows how many entities that role can control.
4. **Save** in the bar at the bottom.

Admins may control every supported entity; you do not need to set anything for them.

Whoever may control an entity may also see its state (through `status`, the panel and the `/ha`
suggestions).

## a. Control buttons

A normal button, but with `entity_id` and `action` instead of `custom_id`:

```yaml
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "Everybody left, but the living room light is still on"
  data:
    buttons:
      - {label: "Light off", entity_id: light.living_room, action: turn_off, style: danger, emoji: "💡"}
      - {label: "Never mind", custom_id: light_ignore}
```

- You can mix control buttons and normal buttons in one message.
- After a click Discord Plus runs the action and the person who clicked sees the new state, for
  example "✅ 💡 Living room: off".
- If that person may not control the entity: "⛔ No access to this control".
- The action must fit the domain; otherwise HA already refuses the action when sending.

## b. Control panel

A message with the state of up to 24 entities and a button per entity.

```yaml
action: discord_plus.send_control_panel
data:
  channel_id: "123456789012345678"
  title: Living room
  entities:
    - light.living_room
    - light.reading_lamp
    - switch.tv
    - scene.movie_night
    - cover.front_shutter
```

In Discord it looks like this (in the Home Assistant language):

```text
🎛️ Living room
💡 Living room: on
💡 Reading lamp: off
🔌 TV: on
🎬 Movie night
🪟 Front shutter: open
[💡 Living room] [💡 Reading lamp] [🔌 TV] [🎬 Movie night] [🪟 Front shutter]
[🔄 Refresh]
```

- A button does the logical action: toggle for lights, switches and covers; start for scenes and
  scripts; press for buttons; play/pause for media players; lock or unlock for locks, depending
  on the current state.
- Green = on, open or playing; grey = off; red = lock not locked; blue = scene, button.
- After every click the message updates itself. It also follows changes made outside Discord:
  a few seconds after an entity changes, the panel shows the new state (`live: false` turns that
  off). Discord Plus follows the 50 newest panels; older ones update on **🔄 Refresh**.
- Everyone in the channel sees the states. Only people with permission can control. So pick a
  channel with only the right people in it.
- The panel keeps working after a restart. Want a different panel? Send a new one and delete the
  old message in Discord.

Tip: put the panel in its own channel and pin the message.

## c. The slash command `/ha`

### Enabling

1. Sidebar panel → part **Slash command /ha** → tick **Enable /ha on my Discord servers** → **Save**.
2. It can take up to a minute before `/ha` shows up in Discord. Press Ctrl+R to refresh Discord
   if needed.

Only `/ha`, `/link` and the message menu "Send to Home Assistant" are created; your bot's other
commands stay. Disabling removes only those.

### Using

Type `/ha` in a channel on your server:

- **entity**: start typing; the suggestions only show what you may control (max. 25
  results, search by name or `entity_id`);
- **action** (optional): the suggestions show only what the chosen entity can do, for example
  *Toggle*, *Warmer*, *HVAC mode: heat*. Leave it empty to get the **status** (with a ⭐ button
  for your favourites);
- **area** (optional): only entities of that area. Without an entity you get a private control
  panel of the area, or of your favourites. See [11. /ha](11-input-and-more-control.md#ha-areas-favourites-and-a-private-panel).

Only you see the answer, for example "✅ 💡 Reading lamp: on".

### Good to know
- `/ha` only works on servers, not in direct messages.
- `/ha` does not show up? The bot must be invited with the `applications.commands` scope
  (see [Install, step 2](01-installation.md#step-2-add-the-bot-to-your-server)). The HA log then
  shows "Cannot set up /ha on server …".
- Added the bot to a **new server**? Reload Discord Plus (Devices & services → Discord Plus →
  ⋮ → Reload), then `/ha` appears there too.
- In Discord itself you can limit who sees `/ha`: Server Settings → Integrations → your bot →
  `/ha`. That is separate from the permissions in HA; those always apply.

## Rules per link

For a Discord user [linked to an HA person](04-permissions.md#link-discord-users-to-ha-people),
open **Rules for unlocking and covers** under that link. These rules only apply to unlocking a
lock and opening, closing or toggling a cover; locking, stopping a cover and everything else keep
working. They are checked before the "are you sure?" question and again on "yes". Admins are not
exempt: set them for an admin too if you want them.

| Rule | Blocked when | Message in Discord |
|---|---|---|
| **Only at home** | the person is not home | 🏠 Only possible while Sam is home. |
| **Only while someone is home** | no person in Home Assistant is home | 🏠 Only possible while someone is home. |
| **Not while this person is in** (zones) | the person is in one of the ticked zones | 📍 Not possible while Sam is in Work. |
| **Quiet hours** (from, to) | the Home Assistant time is between the two (may cross midnight) | 🌙 Not possible between 23:00 and 07:00. |
| **Confirm on phone** | nobody taps **Allow** on the phone within a minute | ⌛ No answer on the phone in time. |

A person that no longer exists in Home Assistant counts as not home and as inside every ticked
zone.

### Confirm on phone

Choose a phone with the Home Assistant app (`notify.mobile_app_…`). After "yes" in Discord, that
phone gets a notification "Sam wants 'Unlock' for Front door via Discord. Allow?" with **Allow**
and **Refuse**. Only **Allow** within a minute runs the action. So someone who took over the
Discord account cannot open the door without the phone too. The notification disappears afterwards.

The same phone is used when a [private message to that person](03-messages-and-buttons.md#to-a-channel-or-a-person)
cannot be delivered (for example when they do not accept DMs): the text then goes to the phone.

## Logbook and automations

- Every action is shown in the HA **logbook** for that entity, for example
  "jan (Discord) chose 'Toggle'". For a linked user it shows the HA person, and the action runs as
  that person's HA user.
- Each linked person gets a sensor **Last Discord action Sam** (`sensor.last_discord_action_sam`):
  the time of their last click or action from Discord, with `entity_id`, `action`, `label`,
  `user_name` and `channel_id` as attributes.
- Every successful control action also fires the event `discord_plus_klik`, with extra
  `entity_id` and `action`. So automations can react to it, for example a notification when
  someone opens the front door from Discord:

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      entity_id: lock.front_door
      action: unlock
actions:
  - action: notify.mobile_app_phone
    data:
      message: "Front door opened from Discord by {{ trigger.event.data.user_name }}"
```
