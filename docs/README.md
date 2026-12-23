# Discord Plus: documentation

Discord Plus is a custom integration for Home Assistant (HA). It replaces the official Discord
integration and adds:

1. **Real Discord buttons, menus, forms and polls** under your messages. Every answer becomes an
   event in HA that your automations can react to.
2. **Input from Discord**: DMs to the bot, Assist, emoji reactions, your own slash commands, and
   "ask a question and wait for the answer".
3. **Permissions**: you decide who may do what, per Discord role, user or HA person, with time
   windows, end dates and channel limits.
4. **Control Home Assistant from Discord**: lights, climate, locks, covers, alarms and more, with
   buttons, a self-updating control panel and `/ha`, protected by "are you sure?", PIN, phone
   confirmation or a second admin.
5. **Home Assistant entities**: connected, latency, who is in voice, Discord status, a calendar
   of Discord events, and device triggers.

👉 **New here? Start with [0. Everything Discord Plus can do](00-overview.md)**: one page with
every feature, where to set it and where the details are.

> Unofficial project, not affiliated with Discord or Home Assistant.

> **Languages:** English is the default; 30 more languages are included. Discord replies and `/ha` follow
> each person's Discord language, public texts follow the Home Assistant language. See
> [8. Languages and translating](08-languages.md).

## Contents

| Chapter | For whom |
|---|---|
| [0. Everything Discord Plus can do](00-overview.md) | **Start here**: every feature at a glance, what is stored, limits, "I want to …" |
| [1. Install from scratch](01-installation.md) | You do not have a Discord integration in HA yet |
| [2. Migrate from the official integration](02-migration.md) | You use the standard Discord integration now |
| [3. Messages, buttons and events](03-messages-and-buttons.md) | Sending messages and reacting to clicks |
| [4. Permissions: admins and roles](04-permissions.md) | Deciding who may do what |
| [5. Control Home Assistant from Discord](05-control.md) | Control buttons, control panel and `/ha` |
| [6. Reference](06-reference.md) | All fields, limits, event data and options |
| [7. Troubleshooting, replacing the token, removing](07-troubleshooting.md) | When something does not work |
| [8. Languages and translating](08-languages.md) | Which language is shown where, and adding your own |
| [Security](../SECURITY.md) | **Read this before you give anyone rights**: risks and safe settings |
| [9. Examples: messages and buttons](09-examples.md) | 64 ready-to-use examples: formatting, images, embeds, buttons, menus, forms, reacting to clicks, changing messages, people, polls, charts, complete automations |
| [10. Polls, layouts and status boards](10-polls-layouts-boards.md) | Polls with votes in HA, messages built from blocks, a message that keeps itself up to date |
| [11. More input, and more to control](11-input-and-more-control.md) | DMs, Assist, reactions, ask-and-wait, own slash commands, climate/vacuum/alarm and more, `/ha` favourites, PIN and a second admin |
| [12. Limits, safety, HA entities and panel tools](12-safety-ha-and-panel.md) | Time/channel limits and temporary access, refused attempts, activity log, connected/voice/status sensors, calendar, device triggers, blueprints, export/import, message builder |

## How it works

```mermaid
flowchart LR
    HA[Home Assistant] -- "notify / discord_plus.*" --> DP[Discord Plus]
    DP -- "messages, buttons, menus,<br/>forms, polls, panels" --> D[Discord]
    D -- "clicks, votes, DMs, reactions,<br/>commands, /ha" --> DP
    DP -- "permission check" --> R{allowed?}
    R -- yes --> E["event discord_plus_*<br/>or a fixed action"]
    R -- no --> X["⛔ only visible to that person<br/>+ event discord_plus_denied"]
    E --> HA
```

- Discord Plus keeps **one persistent connection** to Discord, using the bot you create in the
  Discord Developer Portal. Messages go to Discord over it, and clicks and `/ha` come in over it.
  You do not need to open a port or set up a webhook: the connection goes from HA to Discord.
- The bot asks for **no** special permissions (privileged intents) and **cannot read the messages
  in your channels**. It sees clicks, menu choices, forms and votes on its own messages, DMs sent to
  the bot, reactions on its own messages, who is in a voice channel, and its own commands. Only the
  optional "Discord status of linked people" needs privileged intents.
- **Sending** works through `notify.<name>` (works like the official integration) or through the
  action `discord_plus.send_message`. The second one returns the ID of the message.
- **Input**: every click, vote, DM, reaction and command is checked first. If the person is not
  allowed, only that person sees "⛔ No access", and HA only gets the event `discord_plus_denied`
  (so you can be warned). If allowed, HA fires `discord_plus_klik` (or the matching event) and the
  person gets a confirmation only they can see.
- **Control**: on a control button, a click on the control panel or `/ha`, Discord Plus itself
  runs a fixed action (for example toggling a light), if the person's role may control that
  entity. Every action is written to the HA logbook, as the linked HA person when there is one.
- **Configuration** happens in two places:
  - on the integration (Settings → Devices & services): bot token, notify name, admins, language,
    Discord status option and notify targets;
  - in the sidebar panel **Discord Plus** (HA admins only): rights per role, user and person,
    limits, links to HA people, `/ha`, Assist, the activity log, the safety checklist,
    export/import and the message builder. Changes apply when you save, without a restart.
  See [0. Where to set what](00-overview.md#15-where-to-set-what).

## Terms

| Term | Meaning |
|---|---|
| **Bot** | The Discord account of your HA. You create it in the Discord Developer Portal. |
| **Bot token** | The bot's password. Keep it secret; whoever has it can control your bot. |
| **Admin** | A Discord user (by ID) who may use every button and control everything. Set on the integration. Not related to HA administrators. |
| **Role** | A Discord role on your server (for example "Housemates"). Roles get permissions in the sidebar panel. |
| **Link** | A connection between a Discord account and an HA person (`person.sam`). It says who someone is; it gives no rights by itself. |
| **Limit** | A time window, days, an end date or channels on a role, user or person. Outside them that rule gives no rights. |
| **Rights ID** | What you allow in the panel: a `custom_id`, a pattern, or `dm`, `assist`, `send_to_ha`, `cmd:<name>`. See [6](06-reference.md#rights-ids). |
| **custom_id** | The internal name of a button that you choose yourself (for example `laundry_remind`). It is in the event, so your automation knows which button it was. |
| **Discord ID** | A long number (for example `123456789012345678`) that identifies a user, channel, role or server. See [Copying Discord IDs](01-installation.md#copying-discord-ids). |
