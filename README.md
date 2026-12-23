<img src="custom_components/discord_plus/brand/icon.png" width="96" alt="Discord Plus logo" align="right">

# Discord Plus

Home Assistant custom integration that replaces the official Discord integration and adds real,
access-controlled Discord buttons.

- `notify.<name>`: text, `images`, `urls`, `verify_ssl`, `embed` (like core) + **`buttons`**
- `discord_plus.send_message`: the same, and returns the `message_id`
- **Select menus** and **pop-up forms** for choices and typed answers
- `discord_plus.edit_message` / `delete_message`, and `delete_after` for messages that clean up themselves
- Event `discord_plus_klik` on a click, only for allowed Discord users
- Sidebar panel **Discord Plus** (HA admins only): admins and, per Discord role, which buttons are allowed
- Control entities from Discord per role: control buttons, a control panel message and `/ha`;
  unlocking and moving covers ask "are you sure?" first
- Link Discord users to Home Assistant people: logbook, `person.x` as a message target, rights per
  person, `/link` requests, and per link "only at home", quiet hours, zones and confirmation on the phone
- A `notify.*` entity per channel, user or person, a "last Discord action" sensor per person, and diagnostics
- **Polls** with votes as events, **layouts** (Discord's newer message blocks), **status boards** that
  keep themselves up to date, and live control panels
- **More input**: DMs to the bot, Assist by DM, emoji reactions, your own slash commands, the
  message menu "Send to Home Assistant", `discord_plus.ask` (wait for the answer), buttons that
  expire or work once, cooldowns, menus of users/roles/channels, forms with menus and file uploads,
  and an event entity for all of it
- **More to control**: climate, water heaters, vacuums, mowers, alarms (code in a pop-up), valves,
  volume and sources, brightness, positions, selects, numbers, timers, counters and camera
  snapshots; `/ha` with areas, favourites and a private panel; a PIN or a second admin for risky actions
- **Limits and safety**: rights per time window, days, end date (temporary access) and channel;
  an event for refused attempts, a rate limit, an activity log and a safety checklist
- **Home Assistant entities**: connected, latency, who is in voice, the Discord status of linked
  people (optional), Discord events as a calendar, device triggers, a bot status, a daily summary
  and blueprints
- **Panel tools**: tabs, search, change several roles at once, copy rights, export/import and a
  message builder
- Camera snapshots, history charts, spoken text (TTS) and "My media" files as attachments; link
  buttons, rows, threads, replies, silent messages, mentions, reactions and pins

> Unofficial project; not affiliated with Discord or Home Assistant. Not yet extensively tested in real use.
> Available in 31 languages; [translations and corrections are welcome](CONTRIBUTING.md#translating-discord-plus).

📖 **Full documentation: [docs/](docs/README.md)**: [install from scratch](docs/01-installation.md),
[migrate from the official integration](docs/02-migration.md),
[messages and buttons](docs/03-messages-and-buttons.md), [permissions](docs/04-permissions.md),
[control from Discord](docs/05-control.md), [reference](docs/06-reference.md),
[troubleshooting](docs/07-troubleshooting.md), [languages](docs/08-languages.md) and
**[64 examples of messages, buttons, menus, forms, people and polls](docs/09-examples.md)**, [polls, layouts and status boards](docs/10-polls-layouts-boards.md), [more input and more to control](docs/11-input-and-more-control.md) and [limits, safety, HA entities and panel tools](docs/12-safety-ha-and-panel.md).

> 🔒 **Security:** Discord Plus can unlock doors and open covers from Discord. Read
> **[SECURITY.md](SECURITY.md)** before you give anyone rights: use a Discord server of your own,
> turn on two-factor authentication for admins, turn off **Public Bot**, and keep the bot token secret.

## Installation
1. With HACS: ⋮ → Custom repositories → `https://github.com/wwoutt/ha-discord-plus` (type Integration),
   install **Discord Plus** and restart HA. Or manually: copy `custom_components/discord_plus`
   to `/config/custom_components/` and restart HA.
2. Settings → Devices & services → Add integration → **Discord Plus**.
   Enter your Discord user ID (Discord: Developer Mode → right-click yourself → Copy User ID).
   Leave the token empty to take it over from the existing Discord integration.
3. Remove the official Discord integration and reload Discord Plus.

## Permissions per Discord role
Open **Discord Plus** in the sidebar (HA admins only).
- **Admins** (Discord user IDs; the panel shows their Discord name) may use every button and
  control everything.
- **Roles**: add a role from your Discord server and tick which buttons its members may press
  (or all buttons). Buttons show up once Discord Plus has sent them. Under **Advanced** you can
  allow a group of buttons with a pattern such as `pb_*`.
- Saving applies right away, without a restart. Someone without permission gets "⛔ No access"
  in Discord and no event is fired. The event contains `roles` (role IDs of the person who clicked).

## Control Home Assistant from Discord
In the same role card you give each Discord role access to entities: by type
(e.g. all lights), area, label or single entities. Supported are lights, switches,
input_booleans, fans, automations, scenes, scripts, buttons, media players, covers, locks,
climate, water heaters, vacuums, mowers, alarms, valves, humidifiers, sirens, selects, numbers,
timers, counters and cameras (snapshot), with fixed actions only (no free service calls). Covers,
locks, valves, alarms and cameras count as sensitive: through
domain, area or label only if you enable that per role; an entity ticked on its own is always
allowed. Admins may control everything. Every action is written to the logbook with the name of
the person who did it.

Three ways to control:
1. **Control buttons** in a message: `entity_id` + `action` instead of `custom_id`.
   ```yaml
   buttons:
     - {label: "Living room", entity_id: light.living_room, action: toggle, emoji: "💡"}
   ```
   Actions: `toggle`, `turn_on`, `turn_off`, `press`, `media_play_pause`, `open_cover`,
   `close_cover`, `stop_cover`, `lock`, `unlock` (only what fits the domain).
2. **Control panel**: a message with the state of up to 24 entities and a button per entity;
   the message updates itself after every click (and with 🔄).
   ```yaml
   action: discord_plus.send_control_panel
   data:
     channel_id: "123456789012345678"
     title: Living room
     entities: [light.living_room, switch.tv, scene.movie_night]
   ```
3. **`/ha`**: enable it at the bottom of the panel. `/ha entity:<pick> action:<pick>`;
   the suggestions only show what you may control, and without an action you get the state. Only
   `/ha` is registered; the bot's other commands stay. If it does not work, re-invite the bot
   with the `applications.commands` scope. Added the bot to a new Discord server? Reload
   Discord Plus.

A successful control action also fires the event `discord_plus_klik`, with `entity_id` and `action`.

## Example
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
```yaml
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data: {custom_id: pb_resume}
```

## Languages
Included: English (default), Dutch, German, Spanish (Spain and Latin America), French, Italian, Portuguese (Brazil), Polish, Russian, Ukrainian, Swedish, Danish, Norwegian, Finnish, Czech, Hungarian, Romanian, Bulgarian, Croatian, Lithuanian, Greek, Turkish, Chinese (Simplified and Traditional), Japanese, Korean, Vietnamese, Thai, Hindi and Indonesian.
Home Assistant screens and the sidebar panel follow your
Home Assistant language; private replies in Discord and `/ha` follow each person's Discord
language; public texts (control panel message, logbook) follow the Home Assistant language.
The languages other than English and Dutch were machine translated (AI); corrections from
native speakers are very welcome. Missing your language? One file per language, no programming needed: see
[CONTRIBUTING.md](CONTRIBUTING.md#translating-discord-plus).

## License
MIT, see [LICENSE](LICENSE).
