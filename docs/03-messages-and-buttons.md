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
```

## Buttons

Every button has:

| Field | Required | Explanation |
|---|---|---|
| `label` | yes | Text on the button (max. 80 characters) |
| `custom_id` | yes* | Internal name (max. 100 characters), returned in the event. Use a fixed prefix per automation, for example `laundry_remind` and `laundry_done`; that makes [permissions](04-permissions.md) with patterns (`laundry_*`) easy. Must not start with `dp:`. |
| `style` | no | `primary` (blue), `secondary` (grey, default), `success` (green), `danger` (red) |
| `emoji` | no | For example `"✅"` |

\* Or instead `entity_id` + `action` for a **control button**, see
[5. Control](05-control.md#a-control-buttons).

Up to 25 buttons per message, 5 per row; they are spread over rows automatically.

Buttons keep working as long as the message exists, also after an HA restart. So they can be
clicked more than once; every allowed click is a new event.

## The event `discord_plus_klik`

On every allowed click:

```yaml
event_type: discord_plus_klik
data:
  custom_id: laundry_remind
  label: "Remind me in 30 min"
  user_id: "111111111111111111"
  user_name: "jan"
  roles: ["222222222222222222"]      # role IDs of the person who clicked (empty in a DM)
  channel_id: "123456789012345678"
  message_id: "333333333333333333"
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
