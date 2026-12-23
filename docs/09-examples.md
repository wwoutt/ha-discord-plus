# 9. Examples: messages and buttons

A cookbook of ready-to-use examples, from the simplest message to scripts that ask a question in
Discord and wait for the answer. Copy an example, replace the IDs and entities with your own, and
adjust it from there.

All IDs in the examples are made up:

| In the examples | Replace with |
|---|---|
| `123456789012345678` | The ID of your Discord channel |
| `111111111111111111` | The ID of a Discord user |
| `222222222222222222` | The ID of a Discord role |
| `notify.discord` | Your own notify service (`notify.<name>` you chose when adding Discord Plus) |

How to copy IDs: see [Copying Discord IDs](01-installation.md#copying-discord-ids). How everything
works in detail: [3. Messages, buttons and events](03-messages-and-buttons.md). All fields at a
glance: [6. Reference](06-reference.md).

Where do these examples go? Everything under `actions:` can be pasted into an automation or script
in YAML mode (⋮ → Edit in YAML). You can also try a single action in **Developer tools →
Actions** (switch to YAML mode).

**Contents**

- [Part 1: messages](#part-1-messages)
  1. [The simplest message](#1-the-simplest-message)
  2. [Several channels, or a direct message](#2-several-channels-or-a-direct-message)
  3. [Text formatting](#3-text-formatting)
  4. [Mentions: people, roles, channels, everyone](#4-mentions-people-roles-channels-everyone)
  5. [Times that show in everyone's own time zone](#5-times-that-show-in-everyones-own-time-zone)
  6. [Values from Home Assistant (templates)](#6-values-from-home-assistant-templates)
  7. [Lists: open windows, low batteries, lights that are on](#7-lists-open-windows-low-batteries-lights-that-are-on)
  8. [An image from your system](#8-an-image-from-your-system)
  9. [A camera snapshot](#9-a-camera-snapshot)
  10. [An attachment from a URL](#10-an-attachment-from-a-url)
  11. [A simple embed](#11-a-simple-embed)
  12. [An embed with everything](#12-an-embed-with-everything)
  13. [An embed with a photo inside it](#13-an-embed-with-a-photo-inside-it)
  14. [A status report as an embed](#14-a-status-report-as-an-embed)
- [Part 2: buttons](#part-2-buttons)
  15. [One button](#15-one-button)
  16. [All colours and emoji](#16-all-colours-and-emoji)
  17. [Emoji from your own server](#17-emoji-from-your-own-server)
  18. [Many buttons and how rows work](#18-many-buttons-and-how-rows-work)
  19. [Buttons that carry data in the custom_id](#19-buttons-that-carry-data-in-the-custom_id)
  20. [A button for every open window (generated buttons)](#20-a-button-for-every-open-window-generated-buttons)
  21. [Buttons in the notify style](#21-buttons-in-the-notify-style)
- [Part 3: reacting to clicks](#part-3-reacting-to-clicks)
  22. [One automation per button](#22-one-automation-per-button)
  23. [One automation for several buttons](#23-one-automation-for-several-buttons)
  24. [All buttons with the same prefix](#24-all-buttons-with-the-same-prefix)
  25. [Send, then wait for the answer to that message](#25-send-then-wait-for-the-answer-to-that-message)
  26. [Who clicked? Thank them by name](#26-who-clicked-thank-them-by-name)
  27. [Only a certain role or person may do this](#27-only-a-certain-role-or-person-may-do-this)
  28. ["Are you sure?" before something risky](#28-are-you-sure-before-something-risky)
  29. [A reusable "ask in Discord" script](#29-a-reusable-ask-in-discord-script)
- [Part 4: complete automations](#part-4-complete-automations)
  30. [Doorbell with a photo and buttons](#30-doorbell-with-a-photo-and-buttons)
  31. [Washing machine done, with snooze](#31-washing-machine-done-with-snooze)
  32. [Everybody left, but lights are still on](#32-everybody-left-but-lights-are-still-on)
  33. [Alarm: arm it from Discord when everyone is away](#33-alarm-arm-it-from-discord-when-everyone-is-away)
  34. [Garage door open for too long](#34-garage-door-open-for-too-long)
  35. [Low batteries with "Noted"](#35-low-batteries-with-noted)
  36. [Morning briefing](#36-morning-briefing)
  37. [3D printer finished](#37-3d-printer-finished)
  38. [A poll: what's for dinner?](#38-a-poll-whats-for-dinner)
- [Part 5: controlling entities](#part-5-controlling-entities)
  39. [Control buttons for lights](#39-control-buttons-for-lights)
  40. [Control buttons for every kind of entity](#40-control-buttons-for-every-kind-of-entity)
  41. [Control buttons and normal buttons together](#41-control-buttons-and-normal-buttons-together)
  42. [A control panel](#42-a-control-panel)
  43. [A control panel every evening](#43-a-control-panel-every-evening)
  44. [A control panel per room](#44-a-control-panel-per-room)
- [Part 6: menus, forms and changing messages](#part-6-menus-forms-and-changing-messages)
  45. [A menu to pick a scene](#45-a-menu-to-pick-a-scene)
  46. [Pick several things at once: the shopping list](#46-pick-several-things-at-once-the-shopping-list)
  47. [Snooze for as long as you type](#47-snooze-for-as-long-as-you-type)
  48. [Leave a note for the house](#48-leave-a-note-for-the-house)
  49. [First click wins](#49-first-click-wins)
  50. [Replace the buttons with the answer](#50-replace-the-buttons-with-the-answer)
  51. [A message that deletes itself](#51-a-message-that-deletes-itself)
  52. [Remove the question when nobody answered](#52-remove-the-question-when-nobody-answered)
  53. [Unlock the door from a notification](#53-unlock-the-door-from-a-notification)
- [Part 7: people](#part-7-people)
  54. [A private message to a person](#54-a-private-message-to-a-person)
  55. [Tell the others who opened the door](#55-tell-the-others-who-opened-the-door)
  56. [Warn when someone without a link opens the door](#56-warn-when-someone-without-a-link-opens-the-door)
  57. [A notify entity for the family channel](#57-a-notify-entity-for-the-family-channel)
- [Part 8: more message parts](#part-8-more-message-parts)
  58. [Doorbell with snapshot, in a thread](#58-doorbell-with-snapshot-in-a-thread)
  59. [Temperature chart every morning](#59-temperature-chart-every-morning)
  60. [A spoken message](#60-a-spoken-message)
  61. [A dinner poll](#61-a-dinner-poll)
  62. [A status board for the house](#62-a-status-board-for-the-house)
  63. [A layout with a coloured box](#63-a-layout-with-a-coloured-box)
  64. [Reply to the question and add a tick](#64-reply-to-the-question-and-add-a-tick)
- [Limits and what is not possible](#limits-and-what-is-not-possible)

---

## Part 1: messages

There are two ways to send, and they send exactly the same message:

- `discord_plus.send_message`: fields directly under `data:`, and it returns the message ID.
- `notify.discord`: the familiar notify style; extras go under a second `data:`.

Most examples below use `discord_plus.send_message`. [Example 21](#21-buttons-in-the-notify-style)
shows how to write the same thing in the notify style.

### 1. The simplest message

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "Hello from Home Assistant 👋"
```

The same with notify:

```yaml
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "Hello from Home Assistant 👋"
```

> Always put IDs in quotes. Without quotes YAML may turn a long number into a different number.

### 2. Several channels, or a direct message

A list of IDs sends the same message to each of them:

```yaml
action: discord_plus.send_message
data:
  channel_id:
    - "123456789012345678"   # #home channel
    - "123456789012345679"   # #alerts channel
  message: "The power is back on"
```

A **user ID** instead of a channel ID sends a direct message (DM). That works when the person
shares a server with the bot and allows DMs from server members:

```yaml
action: discord_plus.send_message
data:
  channel_id: "111111111111111111"
  message: "Your package has been delivered 📦"
```

> In a DM nobody has roles, so only [admins](04-permissions.md) can use buttons there.

### 3. Text formatting

Discord's own formatting (Markdown) works in every message. Use `|` for text over several lines:

````yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: |
    # Big heading
    ## Smaller heading
    ### Smallest heading
    **bold**, *italic*, __underlined__, ~~struck through~~, ||spoiler||
    `short code` and a [link with its own text](https://www.home-assistant.io)
    > A quote
    > over two lines
    - a list
    - with items
      - and a sub-item
    1. numbered
    2. list
    -# small grey text at the bottom
    ```yaml
    a: code block
    ```
````

> A message is at most 2000 characters. Longer text is cut off.

### 4. Mentions: people, roles, channels, everyone

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: |
    <@111111111111111111> the parcel is at the door.
    <@&222222222222222222> please take a look.
    Discussion continues in <#123456789012345679>.
```

| Write | Becomes |
|---|---|
| `<@USER_ID>` | A mention of a person (they get a notification) |
| `<@&ROLE_ID>` | A mention of everyone with that role (the role must be mentionable, or the bot needs the "Mention @everyone, @here and All Roles" permission) |
| `<#CHANNEL_ID>` | A clickable link to a channel |
| `@everyone` / `@here` | Everyone in the channel / everyone online (the bot needs the "Mention @everyone" permission) |

### 5. Times that show in everyone's own time zone

Discord turns `<t:UNIX_TIME:STYLE>` into a time in the reader's own time zone and language:

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: |
    Dishwasher started <t:{{ now().timestamp() | int }}:R>
    Ready at <t:{{ (now() + timedelta(minutes=95)).timestamp() | int }}:t>
    Next garbage collection: <t:{{ as_timestamp(states('sensor.next_garbage_date')) | int }}:D>
```

| Style | Shows for example |
|---|---|
| `:t` | 16:20 |
| `:T` | 16:20:30 |
| `:d` | 20/04/2027 |
| `:D` | 20 April 2027 |
| `:f` | 20 April 2027 16:20 |
| `:F` | Tuesday 20 April 2027 16:20 |
| `:R` | in 2 hours / 3 minutes ago (updates by itself) |

### 6. Values from Home Assistant (templates)

Everything in `message` may contain templates:

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: |
    🌡️ Inside: **{{ states('sensor.living_room_temperature') }} °C**
    💧 Humidity: {{ states('sensor.living_room_humidity') }} %
    ☀️ Solar today: {{ states('sensor.solar_energy_today') | float(0) | round(1) }} kWh
    {% if is_state('binary_sensor.front_door', 'on') %}🚪 The front door is **open**{% else %}🚪 The front door is closed{% endif %}
```

In an automation you can also use the trigger:

```yaml
message: "{{ trigger.to_state.name }} changed to {{ trigger.to_state.state }}"
```

### 7. Lists: open windows, low batteries, lights that are on

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: |
    {% set windows = states.binary_sensor
       | selectattr('attributes.device_class', 'eq', 'window')
       | selectattr('state', 'eq', 'on') | list %}
    {% if windows %}
    🪟 **{{ windows | count }} window(s) open:**
    {% for w in windows %}- {{ w.name }}
    {% endfor %}
    {% else %}
    ✅ All windows are closed
    {% endif %}
```

Lights that are on, as one line:

```yaml
message: >
  💡 On: {{ states.light | selectattr('state', 'eq', 'on') | map(attribute='name') | join(', ') or 'nothing' }}
```

### 8. An image from your system

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "This is today's energy graph"
  images:
    - /config/www/energy_today.png
```

Several images at once:

```yaml
  images:
    - /config/www/camera_front.jpg
    - /config/www/camera_back.jpg
```

> By default only `/config/www` and your media folders are allowed. Other folders must be in
> `allowlist_external_dirs`, see [Images and attachments](03-messages-and-buttons.md#images-and-attachments).

### 9. A camera snapshot

First save a snapshot, then send it:

```yaml
actions:
  - action: camera.snapshot
    target:
      entity_id: camera.front_door
    data:
      filename: /config/www/snapshots/front_door.jpg
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "📷 Front door, {{ now().strftime('%H:%M') }}"
      images:
        - /config/www/snapshots/front_door.jpg
```

> Anything in `/config/www` can be opened by anyone who knows the URL `/local/...` of your
> Home Assistant. For private photos use a folder outside `www` and add it to
> `allowlist_external_dirs`.

### 10. An attachment from a URL

Discord Plus downloads the file first (max. 8 MB) and sends it as an attachment:

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "Weather radar"
  urls:
    - https://example.com/radar.gif
```

A camera on your own network with a self-signed certificate:

```yaml
  urls:
    - https://camera.local/snapshot.jpg
  verify_ssl: false
```

> The URL must be in `allowlist_external_urls`, see
> [Images and attachments](03-messages-and-buttons.md#images-and-attachments).

### 11. A simple embed

An embed is a formatted block with a coloured bar on the left:

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: ""
  embed:
    title: "🧺 Washing machine"
    description: "The program has finished."
    color: 3447003
```

`message: ""` sends only the embed. You can also put text above it.

Colours are decimal numbers. Some useful ones:

| Colour | Number |
|---|---|
| Green | `3066993` |
| Blue | `3447003` |
| Purple | `10181046` |
| Yellow | `16776960` |
| Orange | `15105570` |
| Red | `15158332` |
| Grey | `9807270` |
| Discord blurple | `5793266` |

A hex colour also works: `color: "#1ABC9C"`.

### 12. An embed with everything

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "Daily report"
  embed:
    title: "🏠 Home status"
    url: "https://my-home-assistant.example.com"     # makes the title a link
    description: |
      Everything is quiet at home.
      **Bold** and other formatting also work here.
    color: 5793266
    author:
      name: "Home Assistant"
      url: "https://www.home-assistant.io"
      icon_url: "https://www.home-assistant.io/images/favicon-192x192-full.png"
    thumbnail:
      url: "https://www.home-assistant.io/images/favicon-192x192-full.png"
    fields:
      - {name: "🌡️ Inside", value: "21.4 °C", inline: true}
      - {name: "🌡️ Outside", value: "8.2 °C", inline: true}
      - {name: "💧 Humidity", value: "48 %", inline: true}
      - {name: "Notes", value: "Fields without inline take a full line.", inline: false}
    image:
      url: "https://example.com/large-image.png"
    footer:
      text: "Sent by Discord Plus"
      icon_url: "https://www.home-assistant.io/images/favicon-192x192-full.png"
```

| Part | Fields |
|---|---|
| top level | `title`, `description`, `color`, `url` |
| `author` | `name` (required), `url`, `icon_url` |
| `thumbnail` | `url` (small image top right) |
| `image` | `url` (large image at the bottom) |
| `fields` | list of `name`, `value`, `inline` (up to 3 per row when `inline: true`) |
| `footer` | `text` (required), `icon_url` |

### 13. An embed with a photo inside it

Send the photo as an attachment and refer to it with `attachment://` plus the **file name**:

```yaml
actions:
  - action: camera.snapshot
    target:
      entity_id: camera.driveway
    data:
      filename: /config/www/snapshots/driveway.jpg
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: ""
      images:
        - /config/www/snapshots/driveway.jpg
      embed:
        title: "🚗 Car on the driveway"
        color: 15105570
        image:
          url: "attachment://driveway.jpg"
```

### 14. A status report as an embed

Fields built from templates:

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: ""
  embed:
    title: "⚡ Energy today"
    color: "{{ 3066993 if states('sensor.solar_energy_today') | float(0) > 10 else 15105570 }}"
    fields:
      - name: "☀️ Solar"
        value: "{{ states('sensor.solar_energy_today') | float(0) | round(1) }} kWh"
        inline: true
      - name: "🔌 Used"
        value: "{{ states('sensor.energy_used_today') | float(0) | round(1) }} kWh"
        inline: true
      - name: "💶 Cost"
        value: "€ {{ (states('sensor.energy_cost_today') | float(0)) | round(2) }}"
        inline: true
    footer:
      text: "Updated {{ now().strftime('%H:%M') }}"
```

---

## Part 2: buttons

A button has these fields:

| Field | Required | Explanation |
|---|---|---|
| `label` | yes | Text on the button, max. 80 characters |
| `custom_id` | yes, or `entity_id` + `action` | Your own name for the button, max. 100 characters. Comes back in the event `discord_plus_klik`. Must not start with `dp:` |
| `style` | no | `primary` (blue), `secondary` (grey, default), `success` (green), `danger` (red) |
| `emoji` | no | An emoji in front of the text |

A click on a button fires the event **`discord_plus_klik`**. Reacting to it is in
[Part 3](#part-3-reacting-to-clicks).

> Tip: give the buttons of one automation the same prefix, such as `laundry_remind` and
> `laundry_done`. Then you can allow them all at once in the [panel](04-permissions.md) with the
> pattern `laundry_*`.

### 15. One button

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🧺 The washing machine is done"
  buttons:
    - label: "Emptied it"
      custom_id: laundry_done
```

The short way to write a button, on one line, does the same:

```yaml
  buttons:
    - {label: "Emptied it", custom_id: laundry_done}
```

### 16. All colours and emoji

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "All button styles"
  buttons:
    - {label: "Primary", custom_id: demo_primary, style: primary, emoji: "🔵"}
    - {label: "Secondary", custom_id: demo_secondary, style: secondary, emoji: "⚪"}
    - {label: "Success", custom_id: demo_success, style: success, emoji: "✅"}
    - {label: "Danger", custom_id: demo_danger, style: danger, emoji: "🛑"}
```

Common choices:

| Purpose | Style | Emoji |
|---|---|---|
| Confirm, done, yes | `success` | ✅ 👍 |
| Cancel, stop, no | `danger` | ❌ 🛑 |
| Main action | `primary` | ▶️ 🔓 |
| Later, snooze, info | `secondary` | ⏰ 💤 ℹ️ |

### 17. Emoji from your own server

Custom emoji from a Discord server the bot is in. Type `\:emoji_name:` in Discord and send it: you
get something like `<:homeassistant:987654321098765432>`. Use that as `emoji`:

```yaml
  buttons:
    - {label: "Home Assistant", custom_id: demo_custom_emoji, emoji: "<:homeassistant:987654321098765432>"}
    - {label: "Party", custom_id: demo_animated_emoji, emoji: "<a:party:987654321098765433>"}   # animated: <a:...>
```

### 18. Many buttons and how rows work

Up to **25 buttons** per message. They are placed **5 per row** automatically, in the order you
list them. Want a new row to start somewhere? Then make the rows full, or send two messages.

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🌡️ Set the thermostat"
  buttons:
    # row 1
    - {label: "17°", custom_id: thermostat_17}
    - {label: "18°", custom_id: thermostat_18}
    - {label: "19°", custom_id: thermostat_19}
    - {label: "20°", custom_id: thermostat_20, style: primary}
    - {label: "21°", custom_id: thermostat_21, style: primary}
    # row 2
    - {label: "Eco", custom_id: thermostat_eco, style: success, emoji: "🌱"}
    - {label: "Comfort", custom_id: thermostat_comfort, style: primary, emoji: "🛋️"}
    - {label: "Away", custom_id: thermostat_away, emoji: "🧳"}
    - {label: "Boost 30 min", custom_id: thermostat_boost, style: danger, emoji: "🔥"}
    - {label: "Off", custom_id: thermostat_off, emoji: "⏻"}
```

The automation that handles these buttons is in [example 24](#24-all-buttons-with-the-same-prefix).

### 19. Buttons that carry data in the custom_id

Put the information you need later into the `custom_id`, for example which light or how many
minutes:

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "⏲️ How long should the garden lights stay on?"
  buttons:
    - {label: "15 min", custom_id: garden_lights_15}
    - {label: "30 min", custom_id: garden_lights_30}
    - {label: "1 hour", custom_id: garden_lights_60}
    - {label: "2 hours", custom_id: garden_lights_120}
```

Read it back in the automation:

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_klik
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.custom_id.startswith('garden_lights_') }}"
actions:
  - variables:
      minutes: "{{ trigger.event.data.custom_id.split('_') | last | int }}"
  - action: light.turn_on
    target:
      entity_id: light.garden
  - delay:
      minutes: "{{ minutes }}"
  - action: light.turn_off
    target:
      entity_id: light.garden
```

### 20. A button for every open window (generated buttons)

`buttons` may also be a template that produces a list. Here every open window gets its own button:

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🌧️ It is going to rain. Which window have you closed?"
  buttons: >
    {%- set ns = namespace(list=[]) -%}
    {%- for w in states.binary_sensor
         | selectattr('attributes.device_class', 'eq', 'window')
         | selectattr('state', 'eq', 'on') -%}
      {%- set ns.list = ns.list + [{
           'label': w.name[:80],
           'custom_id': 'window_closed_' ~ w.object_id,
           'emoji': '🪟'}] -%}
    {%- endfor -%}
    {{ ns.list[:25] }}
```

> If no window is open, the list is empty and the message is sent without buttons. Use a
> condition beforehand if you do not want to send anything at all.

### 21. Buttons in the notify style

With `notify.discord`, everything extra goes under a second `data:`:

```yaml
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "🔔 Someone is at the door"
  data:
    images:
      - /config/www/snapshots/front_door.jpg
    buttons:
      - {label: "Open the door", custom_id: door_open, style: success, emoji: "🔓"}
      - {label: "Ignore", custom_id: door_ignore, style: secondary}
    embed:
      title: "Front door"
      color: 3447003
```

| `discord_plus.send_message` | `notify.discord` |
|---|---|
| `channel_id: "…"` | `target: ["…"]` |
| `buttons:`, `images:`, `urls:`, `embed:` directly under `data:` | under a second `data:` |
| returns `message_id` | returns nothing |

---

## Part 3: reacting to clicks

Every allowed click fires the event `discord_plus_klik` with this data:

| Field | Example | Explanation |
|---|---|---|
| `custom_id` | `laundry_done` | The `custom_id` of the button |
| `label` | `Emptied it` | The text on the button |
| `user_id` | `"111111111111111111"` | Discord ID of the person who clicked |
| `user_name` | `jan` | Their Discord user name |
| `roles` | `["222222222222222222"]` | Their role IDs (empty in a DM) |
| `channel_id` | `"123456789012345678"` | Where the message is |
| `message_id` | `"333333333333333333"` | Which message was clicked |

Someone who is not allowed to press the button gets "⛔ No access" and there is **no** event, so
your automation does not need to check that. Who may press what is set in the
[panel](04-permissions.md).

> Watch the events live: **Developer tools → Events**, listen to `discord_plus_klik`, then click a
> button in Discord.

### 22. One automation per button

```yaml
alias: Discord - laundry emptied
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      custom_id: laundry_done
actions:
  - action: input_boolean.turn_off
    target:
      entity_id: input_boolean.laundry_in_machine
```

### 23. One automation for several buttons

Give every trigger an `id` and choose per id:

```yaml
alias: Discord - front door buttons
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data: {custom_id: door_open}
    id: open
  - trigger: event
    event_type: discord_plus_klik
    event_data: {custom_id: door_ignore}
    id: ignore
actions:
  - choose:
      - conditions:
          - condition: trigger
            id: open
        sequence:
          - action: lock.unlock
            target:
              entity_id: lock.front_door
          - action: discord_plus.send_message
            data:
              channel_id: "{{ trigger.event.data.channel_id }}"
              message: "🔓 Door opened by {{ trigger.event.data.user_name }}"
      - conditions:
          - condition: trigger
            id: ignore
        sequence:
          - action: discord_plus.send_message
            data:
              channel_id: "{{ trigger.event.data.channel_id }}"
              message: "👌 {{ trigger.event.data.user_name }} is ignoring the doorbell"
```

### 24. All buttons with the same prefix

One automation for all thermostat buttons from [example 18](#18-many-buttons-and-how-rows-work):

```yaml
alias: Discord - thermostat
triggers:
  - trigger: event
    event_type: discord_plus_klik
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.custom_id.startswith('thermostat_') }}"
actions:
  - variables:
      choice: "{{ trigger.event.data.custom_id.removeprefix('thermostat_') }}"
  - choose:
      - conditions: "{{ choice | int(0) > 0 }}"
        sequence:
          - action: climate.set_temperature
            target:
              entity_id: climate.living_room
            data:
              temperature: "{{ choice | int }}"
      - conditions: "{{ choice in ['eco', 'comfort', 'away'] }}"
        sequence:
          - action: climate.set_preset_mode
            target:
              entity_id: climate.living_room
            data:
              preset_mode: "{{ choice }}"
      - conditions: "{{ choice == 'boost' }}"
        sequence:
          - action: climate.set_preset_mode
            target:
              entity_id: climate.living_room
            data:
              preset_mode: boost
      - conditions: "{{ choice == 'off' }}"
        sequence:
          - action: climate.turn_off
            target:
              entity_id: climate.living_room
```

### 25. Send, then wait for the answer to that message

`send_message` returns the ID of the new message. With that you wait only for clicks on **this**
message, not on older messages with the same buttons:

```yaml
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "🚪 The back door has been open for 10 minutes. Close it?"
      buttons:
        - {label: "Yes, close it", custom_id: backdoor_close, style: success}
        - {label: "Leave it open", custom_id: backdoor_leave}
    response_variable: sent
  - wait_for_trigger:
      - trigger: event
        event_type: discord_plus_klik
        event_data:
          message_id: "{{ sent.message_id }}"
    timeout: "00:30:00"
    continue_on_timeout: true
  - choose:
      - conditions: "{{ wait.trigger is none }}"
        sequence:
          - action: discord_plus.send_message
            data:
              channel_id: "123456789012345678"
              message: "⌛ Nobody answered, the back door stays as it is"
      - conditions: "{{ wait.trigger.event.data.custom_id == 'backdoor_close' }}"
        sequence:
          - action: cover.close_cover
            target:
              entity_id: cover.back_door
```

> After the timeout the buttons can still be clicked. The person gets "✅ Received", but this
> automation no longer listens. Say so in the timeout message if that may confuse people.

### 26. Who clicked? Thank them by name

```yaml
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "{{ trigger.event.data.channel_id }}"
      message: "Thanks <@{{ trigger.event.data.user_id }}>, you took out the bins 🗑️"
```

`<@…>` with the `user_id` mentions the person (with a notification). For just the name without a
notification, use `{{ trigger.event.data.user_name }}`.

Remember who did it in a helper:

```yaml
  - action: input_text.set_value
    target:
      entity_id: input_text.bins_last_done_by
    data:
      value: "{{ trigger.event.data.user_name }}"
```

### 27. Only a certain role or person may do this

Normally you arrange this in the [panel](04-permissions.md): someone without permission does not
even fire an event. To be extra strict in one automation:

```yaml
conditions:
  # only this person
  - condition: template
    value_template: "{{ trigger.event.data.user_id == '111111111111111111' }}"
```

```yaml
conditions:
  # only people with this role
  - condition: template
    value_template: "{{ '222222222222222222' in trigger.event.data.roles }}"
```

```yaml
conditions:
  # only clicks in this channel
  - condition: template
    value_template: "{{ trigger.event.data.channel_id == '123456789012345678' }}"
```

### 28. "Are you sure?" before something risky

First a button, then a second question that must be confirmed within a minute:

```yaml
alias: Discord - open the garage, with confirmation
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data: {custom_id: garage_open}
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "{{ trigger.event.data.channel_id }}"
      message: "⚠️ {{ trigger.event.data.user_name }}, are you sure you want to open the garage?"
      buttons:
        - {label: "Yes, open it", custom_id: garage_open_confirm, style: danger, emoji: "⚠️"}
        - {label: "No", custom_id: garage_open_cancel}
    response_variable: question
  - wait_for_trigger:
      - trigger: event
        event_type: discord_plus_klik
        event_data:
          message_id: "{{ question.message_id }}"
          user_id: "{{ trigger.event.data.user_id }}"   # only the same person can confirm
    timeout: "00:01:00"
    continue_on_timeout: false
  - if: "{{ wait.trigger.event.data.custom_id == 'garage_open_confirm' }}"
    then:
      - action: cover.open_cover
        target:
          entity_id: cover.garage
```

### 29. A reusable "ask in Discord" script

One script that asks any question with any answers and returns which button was pressed. Create
it under Settings → Automations & scenes → Scripts → ⋮ → Edit in YAML, with the entity ID
`script.discord_ask`:

```yaml
alias: Discord - ask a question
mode: parallel
fields:
  question:
    description: The question
    example: "Turn off the heating?"
    required: true
    selector:
      text:
  answers:
    description: "List of answers; each answer becomes a button"
    example: ["Yes", "No"]
    required: true
    selector:
      object:
  channel:
    description: Channel or user ID
    example: "123456789012345678"
    required: true
    selector:
      text:
  minutes:
    description: How long to wait for an answer
    default: 30
    selector:
      number:
        min: 1
        max: 1440
sequence:
  - action: discord_plus.send_message
    data:
      channel_id: "{{ channel }}"
      message: "❓ {{ question }}"
      buttons: >
        {%- set ns = namespace(list=[]) -%}
        {%- for a in answers[:25] -%}
          {%- set ns.list = ns.list + [{'label': a[:80], 'custom_id': 'ask_' ~ loop.index0,
             'style': 'primary' if loop.first else 'secondary'}] -%}
        {%- endfor -%}
        {{ ns.list }}
    response_variable: sent
  - wait_for_trigger:
      - trigger: event
        event_type: discord_plus_klik
        event_data:
          message_id: "{{ sent.message_id }}"
    timeout:
      minutes: "{{ minutes | int(30) }}"
    continue_on_timeout: true
  - variables:
      result: >
        {%- if wait.trigger is none -%}
          {{ {'answered': false, 'answer': none, 'by': none} }}
        {%- else -%}
          {%- set i = wait.trigger.event.data.custom_id.removeprefix('ask_') | int -%}
          {{ {'answered': true, 'answer': answers[i], 'by': wait.trigger.event.data.user_name} }}
        {%- endif -%}
  - stop: "Done"
    response_variable: result
```

Use it anywhere:

```yaml
actions:
  - action: script.discord_ask
    data:
      channel: "123456789012345678"
      question: "Nobody is home. Turn off the heating?"
      answers: ["Yes, turn it off", "No, leave it on"]
      minutes: 60
    response_variable: reply
  - if: "{{ reply.answered and reply.answer == 'Yes, turn it off' }}"
    then:
      - action: climate.turn_off
        target:
          entity_id: climate.living_room
      - action: discord_plus.send_message
        data:
          channel_id: "123456789012345678"
          message: "🔥 Heating turned off by {{ reply.by }}"
```

> The buttons always get the `custom_id`s `ask_0`, `ask_1`, … The `message_id` tells the
> answers of different questions apart, so the panel's list of known buttons stays short.
> Allow the pattern `ask_*` in the [panel](04-permissions.md) for the roles that may answer.

---

## Part 4: complete automations

### 30. Doorbell with a photo and buttons

```yaml
alias: Discord - doorbell
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.doorbell
    to: "on"
actions:
  - action: camera.snapshot
    target:
      entity_id: camera.front_door
    data:
      filename: /config/www/snapshots/doorbell.jpg
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "🔔 **Doorbell** <t:{{ now().timestamp() | int }}:R>"
      images:
        - /config/www/snapshots/doorbell.jpg
      buttons:
        - {label: "Open the door", custom_id: doorbell_open, style: success, emoji: "🔓"}
        - {label: "Say I'm coming", custom_id: doorbell_coming, style: primary, emoji: "🗣️"}
        - {label: "Ignore", custom_id: doorbell_ignore, emoji: "🙈"}
    response_variable: sent
  - wait_for_trigger:
      - trigger: event
        event_type: discord_plus_klik
        event_data:
          message_id: "{{ sent.message_id }}"
    timeout: "00:05:00"
    continue_on_timeout: false
  - choose:
      - conditions: "{{ wait.trigger.event.data.custom_id == 'doorbell_open' }}"
        sequence:
          - action: lock.unlock
            target:
              entity_id: lock.front_door
          - action: discord_plus.send_message
            data:
              channel_id: "123456789012345678"
              message: "🔓 Door opened by {{ wait.trigger.event.data.user_name }}"
      - conditions: "{{ wait.trigger.event.data.custom_id == 'doorbell_coming' }}"
        sequence:
          - action: tts.speak
            target:
              entity_id: tts.home_assistant_cloud
            data:
              media_player_entity_id: media_player.doorbell_speaker
              message: "Someone is coming to the door"
```

### 31. Washing machine done, with snooze

```yaml
alias: Discord - washing machine done
mode: restart
triggers:
  - trigger: state
    entity_id: sensor.washing_machine_status
    to: "done"
actions:
  - repeat:
      sequence:
        - action: discord_plus.send_message
          data:
            channel_id: "123456789012345678"
            message: >
              🧺 The washing machine is done{% if repeat.index > 1 %} (reminder {{ repeat.index - 1 }}){% endif %}
            buttons:
              - {label: "Emptied it", custom_id: laundry_done, style: success, emoji: "✅"}
              - {label: "Remind me in 30 min", custom_id: laundry_snooze, emoji: "⏰"}
          response_variable: sent
        - wait_for_trigger:
            - trigger: event
              event_type: discord_plus_klik
              event_data:
                message_id: "{{ sent.message_id }}"
          timeout: "02:00:00"
          continue_on_timeout: true
        - if: "{{ wait.trigger is not none and wait.trigger.event.data.custom_id == 'laundry_snooze' }}"
          then:
            - delay: "00:30:00"
      until:
        - "{{ wait.trigger is none or wait.trigger.event.data.custom_id == 'laundry_done' or repeat.index >= 4 }}"
  - if: "{{ wait.trigger is not none and wait.trigger.event.data.custom_id == 'laundry_done' }}"
    then:
      - action: discord_plus.send_message
        data:
          channel_id: "123456789012345678"
          message: "👍 Thanks {{ wait.trigger.event.data.user_name }}!"
```

### 32. Everybody left, but lights are still on

```yaml
alias: Discord - lights on while nobody is home
triggers:
  - trigger: state
    entity_id: zone.home
    to: "0"
    for: "00:10:00"
conditions:
  - "{{ states.light | selectattr('state', 'eq', 'on') | list | count > 0 }}"
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: |
        🏠 Nobody is home, but these lights are on:
        {% for l in states.light | selectattr('state', 'eq', 'on') %}- {{ l.name }}
        {% endfor %}
      buttons:
        - {label: "Turn all off", custom_id: away_lights_off, style: danger, emoji: "💡"}
        - {label: "Leave them", custom_id: away_lights_keep}
    response_variable: sent
  - wait_for_trigger:
      - trigger: event
        event_type: discord_plus_klik
        event_data:
          message_id: "{{ sent.message_id }}"
          custom_id: away_lights_off
    timeout: "01:00:00"
    continue_on_timeout: false
  - action: light.turn_off
    target:
      entity_id: all
```

### 33. Alarm: arm it from Discord when everyone is away

```yaml
alias: Discord - offer to arm the alarm
triggers:
  - trigger: state
    entity_id: zone.home
    to: "0"
    for: "00:15:00"
conditions:
  - condition: state
    entity_id: alarm_control_panel.home
    state: disarmed
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "🛡️ Everyone has left and the alarm is **off**."
      buttons:
        - {label: "Arm (away)", custom_id: alarm_arm_away, style: danger, emoji: "🔒"}
        - {label: "Not now", custom_id: alarm_not_now}
    response_variable: sent
  - wait_for_trigger:
      - trigger: event
        event_type: discord_plus_klik
        event_data:
          message_id: "{{ sent.message_id }}"
          custom_id: alarm_arm_away
    timeout: "01:00:00"
    continue_on_timeout: false
  - action: alarm_control_panel.alarm_arm_away
    target:
      entity_id: alarm_control_panel.home
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "🔒 Alarm armed by {{ wait.trigger.event.data.user_name }}"
```

### 34. Garage door open for too long

```yaml
alias: Discord - garage open too long
mode: single
triggers:
  - trigger: state
    entity_id: cover.garage
    to: "open"
    for: "00:20:00"
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "🚗 The garage door has been open since <t:{{ as_timestamp(states.cover.garage.last_changed) | int }}:t>"
      buttons:
        - {label: "Close it", custom_id: garage_close, style: danger, emoji: "⬇️"}
        - {label: "Keep open for 1 hour", custom_id: garage_keep, emoji: "⏰"}
    response_variable: sent
  - wait_for_trigger:
      - trigger: event
        event_type: discord_plus_klik
        event_data:
          message_id: "{{ sent.message_id }}"
      - trigger: state
        entity_id: cover.garage
        to: "closed"
    timeout: "00:30:00"
  - if: "{{ wait.trigger is not none and wait.trigger.platform == 'event' and wait.trigger.event.data.custom_id == 'garage_close' }}"
    then:
      - action: cover.close_cover
        target:
          entity_id: cover.garage
```

### 35. Low batteries with "Noted"

```yaml
alias: Discord - weekly battery check
triggers:
  - trigger: time
    at: "10:00:00"
conditions:
  - condition: time
    weekday: sun
  - >
    {{ states.sensor | selectattr('attributes.device_class', 'eq', 'battery')
       | selectattr('state', 'is_number') | map(attribute='state') | map('float')
       | select('lt', 20) | list | count > 0 }}
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: ""
      embed:
        title: "🔋 Batteries below 20 %"
        color: 15158332
        description: |
          {% for s in states.sensor | selectattr('attributes.device_class', 'eq', 'battery')
               | selectattr('state', 'is_number') | sort(attribute='state') %}{% if s.state | float < 20 %}- **{{ s.name }}**: {{ s.state }} %
          {% endif %}{% endfor %}
      buttons:
        - {label: "Noted, I'll replace them", custom_id: battery_noted, style: success, emoji: "👍"}
```

And the reaction:

```yaml
alias: Discord - battery noted
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data: {custom_id: battery_noted}
actions:
  - action: todo.add_item
    target:
      entity_id: todo.shopping_list
    data:
      item: "Batteries (noted by {{ trigger.event.data.user_name }})"
```

### 36. Morning briefing

```yaml
alias: Discord - morning briefing
triggers:
  - trigger: time
    at: "07:00:00"
actions:
  - action: weather.get_forecasts
    target:
      entity_id: weather.home
    data:
      type: daily
    response_variable: forecast
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: ""
      embed:
        title: "☀️ Good morning!"
        color: 16776960
        description: "{{ now().strftime('%A %d %B') }}"
        fields:
          - name: "🌡️ Today"
            value: >
              {% set d = forecast['weather.home'].forecast[0] %}
              {{ d.templow | round }}° – {{ d.temperature | round }}°, {{ d.condition }}
            inline: true
          - name: "🌧️ Rain"
            value: "{{ forecast['weather.home'].forecast[0].precipitation | default(0) }} mm"
            inline: true
          - name: "🗑️ Garbage"
            value: "{{ states('sensor.next_garbage_type') }}"
            inline: true
      buttons:
        - {label: "Coffee on", entity_id: switch.coffee_machine, action: turn_on, emoji: "☕"}
        - {label: "Living room lights", entity_id: light.living_room, action: toggle, emoji: "💡"}
```

The last two buttons are [control buttons](#part-5-controlling-entities): they switch something
directly, without an automation.

### 37. 3D printer finished

```yaml
alias: Discord - print finished
triggers:
  - trigger: state
    entity_id: sensor.printer_status
    to: "finished"
actions:
  - action: camera.snapshot
    target:
      entity_id: camera.printer
    data:
      filename: /config/www/snapshots/printer.jpg
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: ""
      images:
        - /config/www/snapshots/printer.jpg
      embed:
        title: "🖨️ Print finished"
        description: "**{{ states('sensor.printer_file_name') }}**"
        color: 3066993
        fields:
          - {name: "Duration", value: "{{ states('sensor.printer_print_duration') }}", inline: true}
          - {name: "Filament", value: "{{ states('sensor.printer_filament_used') }} g", inline: true}
        image:
          url: "attachment://printer.jpg"
      buttons:
        - {label: "Turn off printer", custom_id: printer_power_off, style: danger, emoji: "⏻"}
        - {label: "Light on", entity_id: light.printer_light, action: turn_on, emoji: "💡"}
```

### 38. A poll: what's for dinner?

Needs three counter helpers (Settings → Devices & services → Helpers → Counter):
`counter.dinner_pizza`, `counter.dinner_pasta` and `counter.dinner_salad`.

```yaml
alias: Discord - dinner poll
triggers:
  - trigger: time
    at: "15:00:00"
actions:
  - action: counter.reset
    target:
      entity_id: [counter.dinner_pizza, counter.dinner_pasta, counter.dinner_salad]
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "🍽️ What shall we eat tonight? Vote until 17:00."
      buttons:
        - {label: "Pizza", custom_id: dinner_pizza, emoji: "🍕"}
        - {label: "Pasta", custom_id: dinner_pasta, emoji: "🍝"}
        - {label: "Salad", custom_id: dinner_salad, emoji: "🥗"}
```

```yaml
alias: Discord - dinner vote
triggers:
  - trigger: event
    event_type: discord_plus_klik
conditions:
  - "{{ trigger.event.data.custom_id.startswith('dinner_') }}"
  - condition: time
    before: "17:00:00"
actions:
  - action: counter.increment
    target:
      entity_id: "counter.{{ trigger.event.data.custom_id }}"
```

```yaml
alias: Discord - dinner result
triggers:
  - trigger: time
    at: "17:00:00"
actions:
  - variables:
      votes:
        Pizza: "{{ states('counter.dinner_pizza') | int }}"
        Pasta: "{{ states('counter.dinner_pasta') | int }}"
        Salad: "{{ states('counter.dinner_salad') | int }}"
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: |
        🏆 **{{ votes | dictsort(by='value') | last | first }}** wins!
        {% for name, n in votes | dictsort(by='value', reverse=true) %}- {{ name }}: {{ n }}
        {% endfor %}
```

> Everyone can vote more than once. To allow one vote per person, keep the `user_id`s in an
> `input_text` and skip people who are already in it.

---

## Part 5: controlling entities

A **control button** has `entity_id` and `action` instead of `custom_id`. A click switches the
entity directly; you need no automation. Who may use it is set per role in the
[panel](04-permissions.md) (part **Control entities**). Every click is written to the logbook with
the name of the person. More background: [5. Control](05-control.md).

| Domain | Possible actions |
|---|---|
| `light`, `switch`, `input_boolean`, `fan`, `automation` | `toggle`, `turn_on`, `turn_off` |
| `scene`, `script` | `turn_on` |
| `button`, `input_button` | `press` |
| `media_player` | `media_play_pause`, `turn_on`, `turn_off` |
| `cover` | `open_cover`, `close_cover`, `stop_cover`, `toggle` |
| `lock` | `lock`, `unlock` |
| every domain above | `status` (only shows the state, privately) |

### 39. Control buttons for lights

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "💡 Lights"
  buttons:
    - {label: "Living room", entity_id: light.living_room, action: toggle, emoji: "🛋️"}
    - {label: "Kitchen", entity_id: light.kitchen, action: toggle, emoji: "🍳"}
    - {label: "Garden on", entity_id: light.garden, action: turn_on, style: success}
    - {label: "Garden off", entity_id: light.garden, action: turn_off, style: danger}
```

### 40. Control buttons for every kind of entity

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🏠 Quick controls"
  buttons:
    # row 1
    - {label: "TV", entity_id: switch.tv, action: toggle, emoji: "📺"}
    - {label: "Fan", entity_id: fan.bedroom, action: toggle, emoji: "🌀"}
    - {label: "Guest mode", entity_id: input_boolean.guest_mode, action: toggle, emoji: "🧳"}
    - {label: "Night routine", entity_id: automation.night_routine, action: turn_off, emoji: "🌙"}
    - {label: "Movie night", entity_id: scene.movie_night, action: turn_on, style: primary, emoji: "🎬"}
    # row 2
    - {label: "Good night", entity_id: script.good_night, action: turn_on, style: primary, emoji: "😴"}
    - {label: "Restart router", entity_id: button.router_restart, action: press, style: danger, emoji: "🔄"}
    - {label: "Feed the cat", entity_id: input_button.cat_fed, action: press, emoji: "🐈"}
    - {label: "Play/pause", entity_id: media_player.living_room, action: media_play_pause, emoji: "⏯️"}
    - {label: "Is the door locked?", entity_id: lock.front_door, action: status, emoji: "❔"}
    # row 3
    - {label: "Blinds up", entity_id: cover.living_room, action: open_cover, emoji: "⬆️"}
    - {label: "Blinds stop", entity_id: cover.living_room, action: stop_cover, emoji: "⏹️"}
    - {label: "Blinds down", entity_id: cover.living_room, action: close_cover, emoji: "⬇️"}
    - {label: "Lock", entity_id: lock.front_door, action: lock, style: success, emoji: "🔒"}
    - {label: "Unlock", entity_id: lock.front_door, action: unlock, style: danger, emoji: "🔓"}
```

> Covers and locks are **sensitive**: a role only gets them through an area, type or label when
> you tick "Also sensitive domains" in the panel. An entity you tick on its own is always allowed.

### 41. Control buttons and normal buttons together

Both kinds can be in one message. The control buttons switch directly; the normal button fires
`discord_plus_klik` for your automation:

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🌙 It is 23:00. Shall I get the house ready for the night?"
  buttons:
    - {label: "Good night (everything)", custom_id: night_all, style: primary, emoji: "😴"}
    - {label: "Only the lights", entity_id: script.all_lights_off, action: turn_on, emoji: "💡"}
    - {label: "Lock the door", entity_id: lock.front_door, action: lock, emoji: "🔒"}
```

### 42. A control panel

`discord_plus.send_control_panel` sends a message with the state of up to 24 entities and one
button each. The message updates itself after every click, and the 🔄 button refreshes it:

```yaml
action: discord_plus.send_control_panel
data:
  channel_id: "123456789012345678"
  title: "Living room"
  entities:
    - light.living_room
    - light.reading_lamp
    - switch.tv
    - media_player.living_room
    - cover.living_room
    - scene.movie_night
```

Without `title` the panel uses the default title in your Home Assistant language.

### 43. A control panel every evening

```yaml
alias: Discord - evening panel
triggers:
  - trigger: sun
    event: sunset
actions:
  - action: discord_plus.send_control_panel
    data:
      channel_id: "123456789012345678"
      title: "Evening 🌆"
      entities:
        - light.living_room
        - light.kitchen
        - light.garden
        - cover.living_room
        - lock.front_door
        - script.good_night
```

### 44. A control panel per room

All lights and switches of an area, worked out automatically:

```yaml
action: discord_plus.send_control_panel
data:
  channel_id: "123456789012345678"
  title: "Bedroom"
  entities: >
    {{ area_entities('bedroom')
       | select('match', '^(light|switch|fan|cover|media_player)\\.')
       | list }}
```

> At most 24 entities per panel. Add `| batch(24) | first` or split per type if an area has more.

---

## Part 6: menus, forms and changing messages

### 45. A menu to pick a scene

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🎬 Which scene?"
  select:
    custom_id: scene_choice
    placeholder: "Choose a scene"
    options:
      - label: Film
        value: scene.film
        emoji: "🎬"
      - label: Dinner
        value: scene.dinner
        emoji: "🍽️"
      - label: Night
        value: scene.night
        emoji: "🌙"
```

```yaml
alias: Discord - scene menu
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      custom_id: scene_choice
actions:
  - action: scene.turn_on
    target:
      entity_id: "{{ trigger.event.data.value }}"
```

> `value` is always one of the options of that menu: Discord Plus drops anything else. Allow
> `scene_choice` in the [panel](04-permissions.md) for the roles that may choose.

### 46. Pick several things at once: the shopping list

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🛒 What do we need?"
  select:
    custom_id: shopping_add
    placeholder: "Pick one or more"
    min_values: 1
    max_values: 5
    options: [Milk, Bread, Eggs, Coffee, Cheese]
```

```yaml
alias: Discord - shopping list
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      custom_id: shopping_add
actions:
  - repeat:
      for_each: "{{ trigger.event.data.values }}"
      sequence:
        - action: todo.add_item
          target:
            entity_id: todo.shopping_list
          data:
            item: "{{ repeat.item }}"
```

### 47. Snooze for as long as you type

```yaml
alias: Discord - laundry reminder with snooze
triggers:
  - trigger: state
    entity_id: binary_sensor.washing_machine_running
    to: "off"
actions:
  - repeat:
      sequence:
        - action: discord_plus.send_message
          data:
            channel_id: "123456789012345678"
            message: "🧺 The laundry is done."
            buttons:
              - label: "Emptied"
                custom_id: laundry_done
                style: success
              - label: "Snooze…"
                custom_id: laundry_snooze
                form:
                  title: Snooze the reminder
                  fields:
                    - label: Minutes
                      value: "30"
          response_variable: sent
        - wait_for_trigger:
            - trigger: event
              event_type: discord_plus_klik
              event_data:
                message_id: "{{ sent.message_id }}"
          timeout:
            hours: 2
        - if: "{{ wait.trigger is not none and wait.trigger.event.data.custom_id == 'laundry_snooze' }}"
          then:
            - delay:
                minutes: "{{ wait.trigger.event.data.fields.minutes | int(30) }}"
      until: "{{ wait.trigger is none or wait.trigger.event.data.custom_id == 'laundry_done' }}"
```

### 48. Leave a note for the house

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "📝 Want to leave a note on the dashboard?"
  buttons:
    - label: "Write a note"
      custom_id: house_note
      emoji: "📝"
      form:
        title: Note for the house
        fields:
          - label: Note
            style: paragraph
            placeholder: "Plants need water…"
            max_length: 500
```

```yaml
alias: Discord - note on the dashboard
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      custom_id: house_note
actions:
  - action: persistent_notification.create
    data:
      title: "Note from {{ trigger.event.data.user_name }}"
      message: "{{ trigger.event.data.fields.note }}"
```

> Form answers are free text that anyone with rights can type. Use them as text only; never in a
> `shell_command` or as an entity ID (see [Security](../SECURITY.md#form-answers-are-free-text)).

### 49. First click wins

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🗑️ The bins go out tonight. Who takes them?"
  buttons:
    - label: "I'll do it"
      custom_id: bins_take
      style: success
```

```yaml
alias: Discord - who takes the bins
mode: single                          # a second click at the same moment is ignored
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      custom_id: bins_take
actions:
  - action: discord_plus.edit_message
    data:
      channel_id: "{{ trigger.event.data.channel_id }}"
      message_id: "{{ trigger.event.data.message_id }}"
      message: "🗑️ **{{ trigger.event.data.user_name }}** takes the bins out tonight. Thanks!"
      disable_buttons: true
```

### 50. Replace the buttons with the answer

```yaml
alias: Discord - printer answer
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      custom_id: printer_pause
actions:
  - action: button.press
    target:
      entity_id: button.printer_pause
  - action: discord_plus.edit_message
    data:
      channel_id: "{{ trigger.event.data.channel_id }}"
      message_id: "{{ trigger.event.data.message_id }}"
      message: "⏸️ Print paused by {{ trigger.event.data.user_name }}"
      buttons: []                     # all buttons gone
```

### 51. A message that deletes itself

```yaml
alias: Discord - doorbell
triggers:
  - trigger: state
    entity_id: binary_sensor.doorbell
    to: "on"
actions:
  - action: camera.snapshot
    target:
      entity_id: camera.front_door
    data:
      filename: /config/www/doorbell.jpg
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "🔔 Someone is at the door ({{ now().strftime('%H:%M') }})"
      images: ["/config/www/doorbell.jpg"]
      delete_after: 600               # gone after 10 minutes
```

> The timer lives in Home Assistant: after a restart within those 10 minutes the message stays.

### 52. Remove the question when nobody answered

```yaml
alias: Discord - heating question that cleans up
triggers:
  - trigger: state
    entity_id: group.family
    to: not_home
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "🔥 Nobody is home. Turn the heating down?"
      buttons:
        - label: "Yes"
          custom_id: heating_down
          style: success
        - label: "No"
          custom_id: heating_keep
    response_variable: sent
  - wait_for_trigger:
      - trigger: event
        event_type: discord_plus_klik
        event_data:
          message_id: "{{ sent.message_id }}"
    timeout:
      minutes: 30
    continue_on_timeout: true
  - if: "{{ wait.trigger is none }}"
    then:
      - action: discord_plus.delete_message
        data:
          channel_id: "123456789012345678"
          message_id: "{{ sent.message_id }}"
    else:
      - if: "{{ wait.trigger.event.data.custom_id == 'heating_down' }}"
        then:
          - action: climate.set_temperature
            target:
              entity_id: climate.living_room
            data:
              temperature: 16
      - action: discord_plus.edit_message
        data:
          channel_id: "123456789012345678"
          message_id: "{{ sent.message_id }}"
          message: "🔥 {{ wait.trigger.event.data.label }} ({{ wait.trigger.event.data.user_name }})"
          disable_buttons: true
```

### 53. Unlock the door from a notification

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🔔 The courier is at the door."
  buttons:
    - label: "Unlock"
      entity_id: lock.front_door
      action: unlock
      emoji: "🔓"
```

A click does not unlock right away: Discord Plus first asks the person privately
"⚠️ **Unlock**: Front door. Are you sure?". The door opens only after **Unlock**, within a minute.

---

## Part 7: people

These need a [link between a Discord user and an HA person](04-permissions.md#link-discord-users-to-ha-people).

### 54. A private message to a person

```yaml
action: discord_plus.send_message
data:
  channel_id: person.sam
  message: "Your parcel was delivered 📦"
```

Every Discord account linked to Sam gets it. With a phone set for Sam's link, a DM that cannot be
delivered goes to that phone.

### 55. Tell the others who opened the door

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      entity_id: lock.front_door
      action: unlock
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.person is not none }}"
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: >
        🔓 {{ state_attr(trigger.event.data.person, 'friendly_name') }} opened the front door
        from Discord.
```

### 56. Warn when someone without a link opens the door

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      entity_id: lock.front_door
      action: unlock
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.person is none }}"
actions:
  - action: notify.mobile_app_phone
    data:
      message: "⚠️ {{ trigger.event.data.user_name }} opened the front door from Discord."
```

### 57. A notify entity for the family channel

Add a notify target "Family" (Devices & services → Discord Plus → **Add notify target**) with the
channel ID, then:

```yaml
action: notify.send_message
target:
  entity_id: notify.family
data:
  title: Dinner
  message: Food is ready 🍝
```

## Part 8: more message parts

### 58. Doorbell with snapshot, in a thread

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🔔 Someone is at the door"
  camera: [camera.front_door]
  thread_name: "Doorbell {{ now().strftime('%H:%M') }}"
  buttons:
    - {label: Open, entity_id: lock.front_door, action: unlock, style: danger}
    - {label: Camera, url: "https://my.home/lovelace/cameras"}
```

### 59. Temperature chart every morning

```yaml
triggers:
  - trigger: time
    at: "07:00:00"
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "Good morning ☀️"
      silent: true
      chart:
        entities: [sensor.living_room_temperature, sensor.outside_temperature]
        hours: 24
        title: Last 24 hours
```

### 60. A spoken message

```yaml
action: discord_plus.send_message
data:
  channel_id: person.sam
  message: "Voice message from the house"
  tts:
    message: "Sam, the washing machine is done."
```

### 61. A dinner poll

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  mentions: [everyone]
  poll:
    custom_id: dinner
    question: What is for dinner tonight?
    answers: [Pizza, Pasta, Soup]
    duration: 4
```

React to votes with the event `discord_plus_poll_vote` (see
[10. Polls](10-polls-layouts-boards.md#polls)).

### 62. A status board for the house

```yaml
action: discord_plus.set_status_board
data:
  board_id: house
  channel_id: "123456789012345678"
  message: |
    **🏠 House**
    🌡️ {{ states('sensor.living_room_temperature') }} °C inside
    🚪 Front door {{ 'locked 🔒' if is_state('lock.front_door', 'locked') else 'open 🔓' }}
```

### 63. A layout with a coloured box

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  layout:
    - container:
        color: "#57F287"
        blocks:
          - text: "## 🧺 Laundry is done"
          - section:
              text: "Who takes it out?"
              button: {label: "I do", custom_id: laundry_take, style: success}
```

### 64. Reply to the question and add a tick

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      custom_id: laundry_take
actions:
  - action: discord_plus.edit_message
    data:
      channel_id: "{{ trigger.event.data.channel_id }}"
      message_id: "{{ trigger.event.data.message_id }}"
      disable_buttons: true
      reactions: ["✅"]
  - action: discord_plus.send_message
    data:
      channel_id: "{{ trigger.event.data.channel_id }}"
      reply_to: "{{ trigger.event.data.message_id }}"
      message: "{{ trigger.event.data.user_name }} takes the laundry 👍"
```

## Limits and what is not possible

| Limit | Value |
|---|---|
| Text per message | 2000 characters (longer is cut off) |
| Buttons per message | 25, 5 per row (in order, or with `row`) |
| Button text (`label`) | 80 characters |
| `custom_id` | 100 characters, must not start with `dp:` |
| Download via `urls` | 8 MB per file |
| Attachments per message | 10 (Discord's limit) |
| Embeds per message | 10 |
| Poll answers | 10, of 55 characters; up to 32 days |
| Layout | 40 parts, 4000 characters of text |
| Entities per control panel | 24 |
| Select menus per message | 1, with up to 25 options (then at most 20 buttons) |
| Form fields | 5 per form; title and labels 45 characters |

Not possible (yet) with Discord Plus:

- **Reactions** (emoji under a message) as input. The bot can add reactions, but clicks on them
  do not reach Home Assistant; use buttons or a poll.

Have an idea or an example that should be here? Open an
[issue](https://github.com/wwoutt/ha-discord-plus/issues).
