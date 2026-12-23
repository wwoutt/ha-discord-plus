# 10. Polls, layouts and status boards

Three bigger message parts: a Discord **poll** whose votes reach Home Assistant, a **layout**
(Discord's newer way to build a message from blocks), and a **status board**: one message that
Home Assistant keeps up to date.

## Polls

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "Vote before 17:00"     # optional
  poll:
    custom_id: dinner              # rights and the event work with this, like a button
    question: What is for dinner?
    answers:
      - Pizza
      - text: Pasta
        emoji: 🍝
      - Soup
    duration: 6                    # hours, 1 to 768 (32 days), default 24
    multiple: false                # may people pick more than one answer?
```

Every vote of someone with [permission](04-permissions.md) for `dinner` fires the event
`discord_plus_poll_vote`:

| Field | Explanation |
|---|---|
| `custom_id` | The `custom_id` of the poll |
| `question` | The question |
| `answer` | Text of the answer, for example `Pasta` |
| `answer_id` | Number of the answer: 1 for the first, 2 for the second, … |
| `vote` | `add` (voted) or `remove` (vote taken back) |
| `user_id`, `user_name`, `person`, `roles` | Who voted, like in `discord_plus_klik` |
| `channel_id`, `message_id` | Where the poll is |

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_poll_vote
    event_data:
      custom_id: dinner
      vote: add
actions:
  - action: notify.mobile_app_phone
    data:
      message: "{{ trigger.event.data.user_name }} wants {{ trigger.event.data.answer }}"
```

Good to know:

- A vote of someone **without** permission is visible in Discord (Discord does not let a bot
  refuse it) but does **not** fire an event. The log says "poll vote ignored".
- Close a poll early with `discord_plus.edit_message` and `end_poll: true`.
- Votes count for polls up to 32 days old, also after a restart.
- A poll can come with text, an embed and buttons. It cannot come with a layout.

## Layouts

A layout builds the message from blocks. It looks more like a small web page than a chat
message: coloured boxes, images side by side, a button next to a line of text.

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  camera: [camera.front_door]
  layout:
    - container:
        color: "#5865F2"
        blocks:
          - text: "## 🔔 Someone is at the door"
          - images: [front_door.jpg]        # the camera snapshot
          - separator: true
          - section:
              text: "Open the door?"
              button: {label: Open, entity_id: lock.front_door, action: unlock, style: danger}
    - buttons:
        - {label: "Not now", custom_id: door_later}
        - {label: "Camera", url: "https://my.home/lovelace/cameras"}
```

Blocks:

| Block | Example | Shows |
|---|---|---|
| `text` | `text: "**Bold** and *italic*"` (or just a string) | Text with Discord formatting, headings (`#`, `##`, `###`) included |
| `separator` | `true`, `small`, `large` or `space` | A line (`space`: only room, no line) |
| `images` | `[photo.jpg, "https://…/a.png"]` or `{url, description, spoiler}` | 1 to 10 images as a gallery |
| `buttons` | list of buttons | Rows of up to 5 buttons (all button kinds, also control and link buttons) |
| `select` | a select menu | A drop-down menu |
| `section` | `{text: ..., button: {...}}` or `{text: ..., thumbnail: photo.jpg}` | 1 to 3 lines of text with a button or a small picture on the right |
| `container` | `{blocks: [...], color: "#hex", spoiler: false}` | A box with a coloured edge around other blocks (not another container) |

- An image name such as `front_door.jpg` refers to an attachment of the same message (from
  `images`, `urls`, `camera`, `chart` or `tts`). Attachments that are not shown in a block come
  at the end as files.
- `message` becomes the first text block. `embed`, `buttons` and `select` cannot be used
  together with `layout`: put them in the layout.
- Limits: 40 parts in all (every block, button and line counts) and 4000 characters of text.
- Clicks on buttons and menus in a layout work exactly like other clicks: the same rights, the
  same event `discord_plus_klik`.
- Change a layout later with `discord_plus.edit_message` and `layout:` (all blocks again).
  `disable_buttons: true` works too; link buttons stay usable.

## Status boards

One message that always shows the current situation. Home Assistant renders the template again
when one of its entities changes, at most every 10 seconds, and edits the message.

```yaml
action: discord_plus.set_status_board
data:
  board_id: house                    # your own name; call again with it to change the board
  channel_id: "123456789012345678"   # a channel, or a user ID for a DM
  message: |
    **🏠 House**
    🌡️ Inside: {{ states('sensor.living_room_temperature') }} °C
    🚪 Front door: {{ 'locked' if is_state('lock.front_door', 'locked') else '**open**' }}
    🧺 Washing machine: {{ states('sensor.washing_machine_status') }}
    Updated <t:{{ now().timestamp() | int }}:R>
```

- Boards keep working after a restart. Deleted the message in Discord? The next change sends a
  new one.
- Calling `set_status_board` again with the same `board_id` changes the template (and moves the
  board if `channel_id` changed).
- Stop a board with `discord_plus.remove_status_board` (`delete_message: false` keeps the last
  message).
- At most 20 boards; the text is cut off at 2000 characters.
- Tip: pin the board message, or give it a channel of its own.
