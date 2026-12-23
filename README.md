<img src="custom_components/discord_plus/brand/icon.png" width="96" alt="Discord Plus logo" align="right">

# Discord Plus

Home Assistant custom integration that replaces the official Discord integration and adds real
Discord buttons, menus, forms and polls, input from Discord, control of your home from Discord,
and a rights system that decides exactly who may do what.

- Drop-in: `notify.<name>` keeps working like the official integration.
- Every input from Discord is checked against your rights **before** anything happens in Home Assistant.
- One outgoing connection to Discord: no open ports, no webhooks, no cloud service in between.

> Unofficial project; not affiliated with Discord or Home Assistant. Mostly tested with automatic
> tests; real-world reports are welcome. Available in 31 languages;
> [translations and corrections are welcome](CONTRIBUTING.md#translating-discord-plus).

📖 **[Everything Discord Plus can do, on one page](docs/00-overview.md)** · [Full documentation](docs/README.md) · [64 examples](docs/09-examples.md) · [Security](SECURITY.md)

> 🔒 **Security:** Discord Plus can unlock doors and open covers from Discord. Read
> **[SECURITY.md](SECURITY.md)** before you give anyone rights: use a Discord server of your own,
> turn on two-factor authentication for admins, turn off **Public Bot**, and keep the bot token secret.

## What is built in

### Send to Discord

| | |
|---|---|
| **Messages** | `notify.<name>` (text, `images`, `urls`, `embed`, like core) and `discord_plus.send_message` (returns the `message_id`); a `notify.*` entity per channel, user or person |
| **Targets** | Channels, users (DM) and HA people (`person.sam`: DM to their linked Discord accounts, phone as fallback) |
| **Attachments** | Local and "My media" files, URLs, camera snapshots, history charts, spoken text (TTS) |
| **Formatting** | Up to 10 embeds, layouts (Discord's message blocks), mentions of only who you name, silent messages, replies, threads, reactions, pins |
| **Afterwards** | Edit, append a line, grey out buttons, close a poll, delete; `delete_after` (also across a restart) |
| **Live** | Status boards from a template and control panels that update themselves |
| **Bot** | Status text under the bot's name; daily summary for the admins |

### Get answers from Discord

| | Event in Home Assistant |
|---|---|
| **Buttons** with styles, emoji, rows; expire, only once, cooldown, "✔ Sam chose Open" | `discord_plus_klik` |
| **Select menus** (own options, or users, roles, channels) | `discord_plus_klik` |
| **Pop-up forms** with text, a menu or a file upload | `discord_plus_klik` |
| **Polls** | `discord_plus_poll_vote` |
| **DMs to the bot**, and talking to **Assist** by DM | `discord_plus_message` |
| **Emoji reactions** on a message | `discord_plus_reaction` |
| **Your own slash commands** with options | `discord_plus_command` |
| **Message menu** "Send to Home Assistant" | `discord_plus_message` |
| **`discord_plus.ask`**: send a question and wait for the answer in the same script | response |
| Anything **refused** | `discord_plus_denied` |

Also as an event entity, as device triggers in the automation editor, and in 4 blueprints.

### Control Home Assistant from Discord

- **Control buttons** in any message, a **control panel** message (up to 24 entities, updates
  itself) and the slash command **`/ha`** (suggestions, areas, favourites, a private panel).
- Lights, switches, fans, scenes, scripts, buttons, media players (volume, source), covers,
  locks, climate, water heaters, vacuums, mowers, alarms (code in a pop-up), valves, humidifiers,
  sirens, selects, numbers, timers, counters and camera snapshots.
- **Fixed actions only**, never free service calls. Values (modes, sources) must be offered by
  the entity itself.
- Risky actions (unlock, covers, valves, disarm) ask **"are you sure?"**, and per person can need a
  **PIN**, **confirmation on the phone**, **approval by a second admin**, or be allowed only at
  home, outside quiet hours, outside certain zones.
- Actions run **as the linked HA user**: logbook, history and HA's own user rights.

### Decide who may do what

- **Admins** may do everything. **Roles**, single **Discord users** and **HA people** get exactly
  the buttons and entities you tick (by entity, area, type or label; patterns like `pb_*`).
- **Limits**: time windows, days, an end date (temporary access) and channels.
- **Links** between Discord accounts and HA people; users can ask with `/link`.
- **Test as**: see what someone may do now, with their real Discord roles.
- Rate limit, an **activity log**, a **safety checklist**, repairs for unsafe bot settings, and
  private input kept out of the HA history.

### In Home Assistant

- Sidebar panel **Discord Plus** (HA administrators only) with tabs Rights, Links, Activity and
  safety, and Tools (message builder, export/import).
- Entities: connected, latency, who is in voice per server, Discord status of linked people
  (optional), a calendar of Discord events, the last Discord action per person, and an event
  entity for all input.
- Device triggers, blueprints (doorbell, appliance done, alarm, daily summary), diagnostics without
  personal data, 31 languages.

👉 The complete list, with where to set each feature and the limits, is in
**[0. Everything Discord Plus can do](docs/00-overview.md)**.

## Installation

1. With HACS: ⋮ → Custom repositories → `https://github.com/wwoutt/ha-discord-plus` (type Integration),
   install **Discord Plus** and restart HA. Or manually: copy `custom_components/discord_plus`
   to `/config/custom_components/` and restart HA.
2. Settings → Devices & services → Add integration → **Discord Plus**.
   Enter your Discord user ID (Discord: Developer Mode → right-click yourself → Copy User ID).
   Leave the token empty to take it over from the existing Discord integration.
3. Remove the official Discord integration and reload Discord Plus.

Step by step: [install from scratch](docs/01-installation.md) or
[migrate from the official integration](docs/02-migration.md).

## Example

Send a message with two buttons:

```yaml
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "Print paused"
  data:
    images: ["/config/www/snapshot.jpg"]
    buttons:
      - {label: "Resume", custom_id: "pb_resume", style: success, emoji: "▶️"}
      - {label: "Ignore", custom_id: "pb_ignore", style: secondary, emoji: "👁️"}
```

React to a click (only people you allowed in the panel can trigger it):

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data: {custom_id: pb_resume}
```

A control panel that updates itself:

```yaml
action: discord_plus.send_control_panel
data:
  channel_id: "123456789012345678"
  title: Living room
  entities: [light.living_room, switch.tv, scene.movie_night]
```

More: [messages and buttons](docs/03-messages-and-buttons.md), [control](docs/05-control.md),
[64 examples](docs/09-examples.md).

## Documentation

| Chapter | |
|---|---|
| [0. Everything Discord Plus can do](docs/00-overview.md) | Every feature at a glance |
| [1. Install from scratch](docs/01-installation.md) · [2. Migrate](docs/02-migration.md) | Getting started |
| [3. Messages, buttons and events](docs/03-messages-and-buttons.md) | Sending and reacting |
| [4. Permissions](docs/04-permissions.md) | Admins, roles, users, people, links |
| [5. Control Home Assistant](docs/05-control.md) | Control buttons, control panel, `/ha` |
| [6. Reference](docs/06-reference.md) | Every field, event, right, entity and limit |
| [7. Troubleshooting](docs/07-troubleshooting.md) · [8. Languages](docs/08-languages.md) | |
| [9. Examples](docs/09-examples.md) | 64 ready-to-use examples |
| [10. Polls, layouts, status boards](docs/10-polls-layouts-boards.md) | |
| [11. More input, more to control](docs/11-input-and-more-control.md) | DMs, Assist, reactions, ask, own commands, PIN, second admin |
| [12. Limits, safety, entities, panel tools](docs/12-safety-ha-and-panel.md) | Time and channel limits, activity, sensors, calendar, device triggers, blueprints |
| [SECURITY.md](SECURITY.md) | Risks and safe settings |

## Languages

Included: English (default), Dutch, German, Spanish (Spain and Latin America), French, Italian, Portuguese (Brazil), Polish, Russian, Ukrainian, Swedish, Danish, Norwegian, Finnish, Czech, Hungarian, Romanian, Bulgarian, Croatian, Lithuanian, Greek, Turkish, Chinese (Simplified and Traditional), Japanese, Korean, Vietnamese, Thai, Hindi and Indonesian.
Home Assistant screens and the sidebar panel follow your Home Assistant language; private replies
in Discord and `/ha` follow each person's Discord language; public texts (control panel message,
logbook, summary) follow the Home Assistant language, or the language you choose under Configure.
The languages other than English and Dutch were machine translated (AI); corrections from
native speakers are very welcome. Missing your language? One file per language, no programming needed: see
[CONTRIBUTING.md](CONTRIBUTING.md#translating-discord-plus).

## License

MIT, see [LICENSE](LICENSE).
