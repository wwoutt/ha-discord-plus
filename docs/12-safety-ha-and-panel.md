# 12. Limits, safety, Home Assistant entities and the panel tools

Version 1.16 adds four groups of features:

- **Rights and safety:** limits on a role, user or person (time, days, an end date, channels), an
  event for every refused attempt, a rate limit, a safety checklist and an activity log.
- **Home Assistant:** a device for the bot with entities (connected, latency, who is in voice,
  Discord status of people, Discord events as a calendar), device triggers, a bot status, a
  daily summary, blueprints, a language setting and a way to change the notify name.
- **Panel:** tabs, search, change several roles at once, copy rights, export and import, and a
  message builder.
- **Small things:** "✔ Sam chose Open" under a message, and `delete_after` that survives a restart.

## Contents

- [Limits: time, days, end date and channels](#limits-time-days-end-date-and-channels)
- [Refused attempts and the rate limit](#refused-attempts-and-the-rate-limit)
- [Activity log and safety checklist](#activity-log-and-safety-checklist)
- [Daily summary](#daily-summary)
- [Entities and devices](#entities-and-devices)
- [Discord status of people](#discord-status-of-people)
- [Device triggers](#device-triggers)
- [Bot status](#bot-status)
- [Blueprints](#blueprints)
- [Language and notify name](#language-and-notify-name)
- [Panel tools](#panel-tools)
- [Show who chose what](#show-who-chose-what)
- [What is not in this version](#what-is-not-in-this-version)

## Limits: time, days, end date and channels

Open a role, user or person in the panel (tab **Rights**) and unfold **Limits**:

| Limit | Example | Effect |
|---|---|---|
| Time | 08:00–17:00 | Only between these times. 22:00–06:00 works over midnight |
| Days | Mon–Fri | Only on these days |
| Until | 2026-12-31 17:00 | After this the rights stop by themselves (temporary access, for example a cleaner) |
| Channels | #home | Only in these channels and their threads |

Outside the limits that role, user or person has **no rights at all**: no buttons, no control, no
DMs, no commands. Other roles of the same person still count. Admins are never limited.

The limits use the time zone of Home Assistant. A rule limited to channels never works in a DM
(a DM is no channel of your server). "Test as" in the panel takes the time limits into account,
but ignores the channel limits (it does not know where you will click).

The badge **Limited** or **Expired** shows on the role in the list.

## Refused attempts and the rate limit

Every refused attempt fires the event `discord_plus_denied`:

| Field | Explanation |
|---|---|
| `reason` | `no_access` (no rights), `link_rule` (a rule of the link said no, for example not home) or `rate_limit` |
| `what` | The `custom_id`, `action entity_id`, `/ha entity_id`, `dm`, `cmd:<name>` or `reaction_id` |
| `user_id`, `user_name` | Who tried |
| `channel_id` | Where (empty for some DMs) |

Example: warn yourself when someone tries to unlock without rights.

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_denied
conditions:
  - "{{ 'lock.' in trigger.event.data.what }}"
actions:
  - action: notify.mobile_app_phone
    data:
      message: "{{ trigger.event.data.user_name }} tried {{ trigger.event.data.what }}"
```

**Rate limit:** one Discord user can do at most 20 things in 30 seconds (clicks, commands, DMs,
reactions). More gets "Too many actions at once", and once per 30 seconds a
`discord_plus_denied` with `rate_limit` (not one per try, so a spammer cannot push older entries
out of the activity log or flood your automations). This stops guessing and spamming. Suggestions while typing in `/ha` do not count.

## Activity log and safety checklist

Tab **Activity and safety** in the panel:

- **Safety checklist:** Public Bot, 2FA for moderators and the verification level of each server,
  whether `@everyone` has rights, who has all buttons, who may use locks, alarms, valves or
  cameras, whether Assist by DM is on, and how many links have a PIN or a second admin. Orange is
  not wrong; check that it is what you want.
- **Activity:** the newest 100 actions and refused attempts (the newest 200 are kept over a
  restart). It keeps who, what and where; never message texts or form answers.

## Daily summary

`discord_plus.send_summary` sends the admins a DM with the counts of the last hours and the last
10 refused attempts. Use the blueprint **daily summary** or an automation with a time trigger:

```yaml
actions:
  - action: discord_plus.send_summary
    data:
      hours: 24
```

With `send: false` it only returns the text (`response_variable`), for example to send it
somewhere else.

## Entities and devices

Discord Plus now has a device **Discord Plus** (the bot) and one device per Discord server.

| Entity | Device | State |
|---|---|---|
| `binary_sensor.discord_plus_connected` | Bot | On while the bot is connected to Discord |
| `sensor.discord_plus_latency` | Bot | Round trip to Discord in ms (diagnostic) |
| `calendar.discord_plus_discord_events` | Bot | The scheduled events of your servers (read every 15 minutes) |
| `sensor.<server>_in_voice` | Server | Number of people in a voice channel; attribute `channels` lists who is where |
| `sensor.discord_plus_discord_status_<person>` | Bot | Only with [Discord status of people](#discord-status-of-people) |
| `event.discord_activity`, `sensor.last_discord_action_<person>` | Bot | As in 1.15 |

The names follow your Home Assistant language. Who is in voice needs no extra setting: the voice
intent is not privileged. Names of people in voice come from Discord; before someone joins or
leaves after a restart, only their ID may show.

Example: dim the lights when you start gaming.

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.home_in_voice
    above: 0
actions:
  - action: light.turn_on
    target:
      entity_id: light.desk
    data:
      brightness_pct: 30
```

## Discord status of people

Off by default. It shows the Discord status (online, idle, do not disturb, offline) of every
linked HA person as a sensor. Discord counts this as private data, so it needs two
**privileged intents**:

1. Discord Developer Portal → your application → **Bot**.
2. Switch on **Presence Intent** and **Server Members Intent** and save.
3. Devices & services → Discord Plus → **Configure** → switch on **Discord status of linked people**.

Discord Plus reconnects. If the intents are not on in the portal, Discord refuses the connection;
Discord Plus then switches the option off again, reconnects without it and shows a repair message.

Only the status of linked people is used. The bot still cannot read messages in your channels.

## Device triggers

In the automation editor: **Device** → **Discord Plus** gives triggers without typing an event:

| Trigger | Fires on | Optional |
|---|---|---|
| Button, menu or form used | `discord_plus_klik` | `custom_id` |
| Poll vote | `discord_plus_poll_vote` | `custom_id` of the poll |
| Direct message to the bot | `discord_plus_message` | |
| Reaction | `discord_plus_reaction` | `reaction_id` (in the field `custom_id`) |
| Own command used | `discord_plus_command` | name of the command (in the field `custom_id`) |
| Attempt refused | `discord_plus_denied` | |

The trigger data is the same as for the event (`trigger.event.data`).

## Bot status

`discord_plus.set_status` sets what the bot shows under its name. It is kept over a restart.

```yaml
action: discord_plus.set_status
data:
  text: "{{ states('sensor.outside_temperature') }} °C outside"
  type: custom        # or playing, listening, watching, competing
  status: online      # or idle, dnd, invisible
```

An empty `text` removes it. Discord allows a status change a few times per minute; do not update
it every second.

## Blueprints

In the folder [`blueprints/automation/discord_plus`](../blueprints/automation/discord_plus). Import
one: Settings → Automations & scenes → Blueprints → **Import blueprint**, and paste the web address
of the file on GitHub.

| Blueprint | Does |
|---|---|
| [doorbell](../blueprints/automation/discord_plus/doorbell.yaml) | Photo of the camera with an **Open** button for the lock (asks "are you sure?", PIN and so on as set) |
| [appliance_done](../blueprints/automation/discord_plus/appliance_done.yaml) | Message when the power of a washing machine or dryer stays low after it ran |
| [alarm_triggered](../blueprints/automation/discord_plus/alarm_triggered.yaml) | Message with camera photos and a **Disarm** button (code in a pop-up) |
| [daily_summary](../blueprints/automation/discord_plus/daily_summary.yaml) | The daily summary for the admins |

## Language and notify name

Devices & services → Discord Plus → **Configure**: **Language for public bot texts**. Public texts
(control panels, status lines, the summary) use this language; private replies still use the
Discord language of the person. Default: the Home Assistant language.

To change the notify name: Devices & services → Discord Plus → ⋮ → **Reconfigure**. The notify
service becomes `notify.<new name>`; change automations that use the old name.

## Panel tools

- **Tabs:** Rights, Links, Activity and safety, Tools.
- **Search** above the list of roles, users and people.
- **Several at once:** tick roles in the list. A bar appears to apply a quick start, copy rights from
  another role, or remove limits, for all of them.
- **Copy rights from:** in a role, copies buttons, entities, areas, types, labels and limits of
  another role (added to what it has).
- **Export and import** (tab Tools): all rights, limits and links as a JSON file. PINs are never in
  it; links keep their PIN when you import. The file holds Discord IDs: keep it to yourself.
  Importing changes nothing until you press **Save**.
- **Message builder** (tab Tools): type a channel, a text and buttons (one per line,
  `Label | custom_id | style`, or `Label | lock.front_door | unlock` for a control button, or
  `Label | https://…` for a link). It shows the YAML for an automation and can send a test.

## Show who chose what

`show_choice: true` on a message writes a line under it after each allowed click:
"✔ Sam chose Open". For a form only its name shows, never the answers. With `once: true` the
buttons turn grey at the same time.

```yaml
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "Who takes out the bins?"
  show_choice: true
  once: true
  buttons:
    - label: "Me"
      custom_id: bins_me
```

`delete_after` now survives a restart: the message is still deleted on time (or right after Home
Assistant is back).

## What is not in this version

| Idea | Why not |
|---|---|
| More than one bot at a time | One bot can be on many servers already; a second bot needs a large rework of the services and the panel. Open an issue if you need it. |
| Integration tests with a real Home Assistant | The test package does not support Home Assistant 2026.11 yet. The tests now run on GitHub for every change, with a coverage report. |
| The HACS default list | Needs a pull request to the HACS repository by the owner of the repository. The checks it needs (hassfest and HACS validation) now run on GitHub. |
| Native speakers checking translations | There is an issue form for that (New issue → Translation). |
