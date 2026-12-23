# 3. Messages, buttons and events

## Two ways to send

| | `notify.<name>` | `discord_plus.send_message` |
|---|---|---|
| For | Existing automations, compatible with the official integration | New automations |
| Recipient | `target`: list of channel or user IDs | `channel_id`: one ID or a list |
| Extras | under `data:` (`images`, `urls`, `verify_ssl`, `embed`, `buttons`) | as fields directly |
| Returns | nothing | `message_id` (and `message_ids` with several recipients) |

Both send exactly the same. Choose `send_message` when you need the message ID, for example to
only wait for clicks under **that** message (see the example further down).

```yaml
# notify style
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "Someone is at the door"
  data:
    images: ["/config/www/doorbell.jpg"]
    buttons:
      - {label: "Open the door", custom_id: door_open, style: success}

# send_message style
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "Someone is at the door"
  images: ["/config/www/doorbell.jpg"]
  buttons:
    - {label: "Open the door", custom_id: door_open, style: success}
response_variable: msg   # msg.message_id
```

### To a channel or a person
- **Channel**: the channel ID. The bot must be allowed to write in that channel.
- **Direct message (DM)**: the user ID. This only works if that person shares a server with the
  bot and allows DMs from server members. Nobody has roles in a DM: there, buttons only work for
  [admins](04-permissions.md).
- **A person in Home Assistant**: `person.sam`. Discord Plus sends a DM to every Discord user
  [linked to that person](04-permissions.md#link-discord-users-to-ha-people). Nobody linked? Then
  the action fails with "No Discord user is linked to person.sam". Works for `notify`,
  `send_message` and `send_control_panel`. If a DM cannot be delivered and the link has a phone
  under **Confirm on phone**, the text goes to that phone instead (`notify` and `send_message`).
- **A notify entity per target**: Devices & services → Discord Plus → **Add notify target**. Give
  it a name and a channel ID, user ID or `person.sam`. You get `notify.<name>`, which works with
  the standard `notify.send_message` action (text and title only).

### Images and attachments
- `images`: paths on your HA system, for example `/config/www/photo.jpg`. By default HA only
  allows `/config/www` and your media folders. Add other folders in `configuration.yaml`:
  ```yaml
  homeassistant:
    allowlist_external_dirs:
      - /config/snapshots
  ```
- `urls`: files Discord Plus downloads first (max. 8 MB per file), for example a camera image.
  The URL must be allowed:
  ```yaml
  homeassistant:
    allowlist_external_urls:
      - http://192.168.1.20/snapshot.jpg
  ```
  Use `verify_ssl: false` if it uses a self-signed certificate.
- A path or URL that is not allowed is skipped with a message in the log; the rest of the
  message is still sent.
- **From "My media"**: `images: ["media-source://media_source/local/doorbell.jpg"]` takes a file
  from Home Assistant's media folders (Media → My media). No allowlist needed.
- `camera: [camera.front_door]`: a snapshot of each camera, taken at that moment. A camera that
  does not answer within 10 seconds is skipped.
- `chart`: a line chart (PNG) of the history of up to 5 number sensors:
  ```yaml
  chart:
    entities: [sensor.living_room_temperature, sensor.outside_temperature]
    hours: 24            # 0.25 to 744, default 24
    title: Temperature   # optional
  ```
  Needs the recorder (on by default). Entities without numbers in that period are left out.
- `tts`: spoken text as an audio file, made by one of your text-to-speech engines:
  ```yaml
  tts:
    message: "The washing machine is done"
    engine: tts.google_translate_en_com   # optional: your default engine
    language: en                          # optional
  ```
- A file name that occurs twice gets `_2`, `_3` added, so every attachment has its own name.

### Embed
A formatted block, as with the official integration:

```yaml
embed:
  title: "Printer"
  description: "Print finished after 3 hours and 12 minutes"
  color: 3066993          # decimal number or "#2ECC71", green here
  url: "https://example.com"
  fields:
    - {name: "Filament", value: "42 g", inline: true}
  footer: {text: "Home Assistant"}
  image: {url: "attachment://photo.jpg"}   # refers to an attachment from images
  timestamp: true      # the time of sending, shown in everyone's own time zone
```

`timestamp` can also be a date and time, such as `"2026-12-24 18:00"` (Home Assistant's time
zone) or `"{{ now() }}"`. Need more than one embed? `embeds` takes a list of up to 10 (together
with `embed`).

## Buttons

Every button has:

| Field | Required | Explanation |
|---|---|---|
| `label` | yes | Text on the button (max. 80 characters) |
| `custom_id` | yes* | Internal name (max. 100 characters), returned in the event. Use a fixed prefix per automation, for example `laundry_remind` and `laundry_done`; that makes [permissions](04-permissions.md) with patterns (`laundry_*`) easy. Must not start with `dp:`. |
| `style` | no | `primary` (blue), `secondary` (grey, default), `success` (green), `danger` (red) |
| `emoji` | no | For example `"✅"` |
| `row` | no | Row 0 to 4. Without `row`, buttons fill up 5 per row in the order you give them. |

\* Or instead `entity_id` + `action` for a **control button**, see
[5. Control](05-control.md#a-control-buttons). Or `url` for a **link button**.

Up to 25 buttons per message, at most 5 per row.

**Link button**: `{label: "Dashboard", url: "https://my.home/lovelace"}` opens a website. It has
no `custom_id`, fires no event and needs no permission (everyone who sees it can open it).

Buttons keep working as long as the message exists, also after an HA restart. So they can be
clicked more than once; every allowed click is a new event. Want only the first click to count?
Grey the buttons out after the click, see [Changing a message afterwards](#changing-or-deleting-a-message-afterwards).

## Select menu

A drop-down menu under the message, with up to 25 options. Handy when there are more choices than
fit on buttons, or when people may pick several.

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🎬 Which scene?"
  select:
    custom_id: scene_choice
    placeholder: "Choose a scene"
    options:
      - Film                          # plain text: label and value are both "Film"
      - label: Dinner
        value: scene.dinner
        description: Warm light at the table
        emoji: "🍽️"
```

A choice fires `discord_plus_klik` with the chosen `value` (and `values` for a menu where several
may be chosen: `min_values` / `max_values`). Rights work like for buttons: the menu's `custom_id`
must be allowed for the person. A message can have buttons **and** one menu (then at most 20 buttons).

## Pop-up form

A button with `form` opens a small window in Discord where people type an answer. The event comes
when they press **Submit**, with the answers in `fields`.

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "🧺 The laundry is done."
  buttons:
    - label: "Snooze…"
      custom_id: laundry_snooze
      form:
        title: Snooze the reminder
        fields:
          - label: Minutes
            value: "30"               # pre-filled
          - label: Note
            style: paragraph          # several lines
            required: false
```

```yaml
# in the automation
trigger:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      custom_id: laundry_snooze
action:
  - delay:
      minutes: "{{ trigger.event.data.fields.minutes | int(30) }}"
```

Each field gets an `id` (default: the label in lower case), so `Minutes` becomes
`trigger.event.data.fields.minutes`. Max. 5 fields.

## Changing or deleting a message afterwards

The event tells you which message was clicked (`channel_id` and `message_id`). Use them to update
that message, for example "first click wins":

```yaml
trigger:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      custom_id: laundry_take
mode: single                          # a second click at the same moment is ignored
action:
  - action: discord_plus.edit_message
    data:
      channel_id: "{{ trigger.event.data.channel_id }}"
      message_id: "{{ trigger.event.data.message_id }}"
      message: "🧺 {{ trigger.event.data.user_name }} takes the laundry"
      disable_buttons: true           # buttons stay visible, greyed out
```

- `edit_message` changes only what you give: `message`, `embed`, `buttons`, `select`.
  `buttons: []` removes all buttons, `disable_buttons: true` greys them out.
- `append: "✅ Sam is on the way"` adds a line under the current text instead of replacing it.
- `pin: true` pins the message (`false` unpins it), `reactions: ["✅"]` adds emoji under it and
  `end_poll: true` closes its [poll](10-polls-layouts-boards.md#polls).
- `delete_message` deletes the message.
- `delete_after: 600` in `send_message` (or in `data` of notify) deletes the message by itself after
  10 minutes. Good for "someone is at the door". It survives a restart of Home Assistant: a
  message that should have gone while HA was down is deleted right after it is back.

## More options for a message

These work in `discord_plus.send_message` and in `data:` of `notify`:

| Option | Example | What it does |
|---|---|---|
| `silent` | `true` | No push notification on phones (the message is still there) |
| `reply_to` | `"{{ trigger.event.data.message_id }}"` | The message becomes a reply to that message (same channel) |
| `thread_name` | `"Doorbell {{ now().strftime('%H:%M') }}"` | Starts a thread on the message. The thread has the same ID as the message, so use the `message_id` from the response as `channel_id` to post in it. |
| `mentions` | `["person.sam", "role:123…", "everyone"]` | Pings these, in front of the text: user IDs, `person.x` (all linked Discord users), `role:<ID>`, `everyone` or `here`. **Only** these are pinged; other mentions in the text show but do not ping. |
| `reactions` | `["👍", "👎"]` | Emoji the bot puts under the message (up to 20) |
| `pin` | `true` | Pins the message in the channel |
| `embeds` | list | Up to 10 embeds (see [Embed](#embed)) |
| `camera`, `chart`, `tts` | | Attachments made by Home Assistant (see [Images and attachments](#images-and-attachments)) |
| `poll`, `layout` | | See [10. Polls, layouts and status boards](10-polls-layouts-boards.md) |

Thread, reactions and pin need extra permissions for the bot (see
[What the bot needs](06-reference.md#what-the-bot-needs-from-discord)). Without them the message
is still sent and the log says what was missing.

Messages to the same channel are sent one after the other, in the order the actions ran.

## The event `discord_plus_klik`

On every allowed click:

```yaml
event_type: discord_plus_klik
data:
  custom_id: laundry_remind
  label: "Remind me in 30 min"
  user_id: "111111111111111111"
  user_name: "jan"
  person: person.jan                  # linked HA person, or null (see 4. Permissions)
  roles: ["222222222222222222"]      # role IDs of the person who clicked (empty in a DM)
  channel_id: "123456789012345678"
  message_id: "333333333333333333"
  value: null                         # select menu: the chosen value; form: the first answer
  values: []                          # select menu: all chosen values; form: all answers
  fields: {}                          # form: answers by field id
```

Someone who is not allowed gets "⛔ No access to this button" and there is **no** event. So your
automation does not need to check who clicked (it may, with `user_id` or `roles`).

## Examples

Many more, from text formatting to complete automations: [9. Examples](09-examples.md).

### Simple: react to a button

```yaml
alias: Laundry emptied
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

### Send, then wait for an answer to that message

Useful when the same buttons appear in several messages: you only react to the newest one.

```yaml
alias: Washing machine done
mode: restart
triggers:
  - trigger: state
    entity_id: sensor.washing_machine_status
    to: "done"
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "🧺 The washing machine is done"
      buttons:
        - {label: "Remind me in 30 min", custom_id: laundry_remind, style: primary, emoji: "⏰"}
        - {label: "Emptied it", custom_id: laundry_done, style: success, emoji: "✅"}
    response_variable: msg
  - wait_for_trigger:
      - trigger: event
        event_type: discord_plus_klik
        event_data:
          message_id: "{{ msg.message_id }}"
    timeout: "04:00:00"
    continue_on_timeout: false
  - choose:
      - conditions: "{{ wait.trigger.event.data.custom_id == 'laundry_remind' }}"
        sequence:
          - delay: "00:30:00"
          - action: notify.discord
            data:
              target: ["123456789012345678"]
              message: "⏰ Don't forget: the laundry is still in the machine"
      - conditions: "{{ wait.trigger.event.data.custom_id == 'laundry_done' }}"
        sequence:
          - action: notify.discord
            data:
              target: ["123456789012345678"]
              message: "👍 {{ wait.trigger.event.data.user_name }} emptied the washing machine"
```

### Only let certain people confirm

Normally you handle this with [permissions](04-permissions.md). To enforce it extra in one
automation, use a condition:

```yaml
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.user_id in ['111111111111111111'] }}"
```
