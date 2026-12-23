# Discord Plus: documentation

Discord Plus is a custom integration for Home Assistant (HA). It replaces the official Discord
integration and adds three things:

1. **Real Discord buttons** under your messages. A click becomes an event in HA that your
   automations can react to.
2. **Permissions**: you decide who may press which button, per Discord user or per Discord role.
3. **Control Home Assistant from Discord**: lights, scenes, locks and more, with buttons, a
   self-updating control panel and the slash command `/ha`. Here too you decide per role what is allowed.

> Unofficial project, not affiliated with Discord or Home Assistant.

> **Languages:** English is the default; 30 more languages are included. Discord replies and `/ha` follow
> each person's Discord language, public texts follow the Home Assistant language. See
> [8. Languages and translating](08-languages.md).

## Contents

| Chapter | For whom |
|---|---|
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
    HA[Home Assistant] -- "notify / send_message<br/>send_control_panel" --> DP[Discord Plus]
    DP -- "message with buttons" --> D[Discord]
    D -- "click or /ha" --> DP
    DP -- "permission check" --> R{allowed?}
    R -- yes --> E["event discord_plus_klik<br/>or service call"]
    R -- no --> X["⛔ only visible<br/>to the person who clicked"]
    E --> HA
```

- Discord Plus keeps **one persistent connection** to Discord, using the bot you create in the
  Discord Developer Portal. Messages go to Discord over it, and clicks and `/ha` come in over it.
  You do not need to open a port or set up a webhook: the connection goes from HA to Discord.
- The bot asks for **no** special permissions (privileged intents) and does not read messages. It
  only sees clicks on its own buttons and its own `/ha` command.
- **Sending** works through `notify.<name>` (works like the official integration) or through the
  action `discord_plus.send_message`. The second one returns the ID of the message.
- **Clicks**: every click is checked first. If the person is not allowed, only that person sees
  "⛔ No access" and nothing happens in HA. If allowed, HA fires the event
  `discord_plus_klik` and the person who clicked gets a confirmation only they can see.
- **Control**: on a control button, a click on the control panel or `/ha`, Discord Plus itself
  runs a fixed action (for example toggling a light), if the person's role may control that
  entity. Every action is written to the HA logbook with the Discord name.
- **Configuration** happens in two places:
  - on the integration (Settings → Devices & services): bot token, notify name and admins;
  - in the sidebar panel **Discord Plus** (HA admins only): permissions per role, entities and
    `/ha`. Changes apply right away, without a restart.

## Terms

| Term | Meaning |
|---|---|
| **Bot** | The Discord account of your HA. You create it in the Discord Developer Portal. |
| **Bot token** | The bot's password. Keep it secret; whoever has it can control your bot. |
| **Admin** | A Discord user (by ID) who may use every button and control everything. Set on the integration. Not related to HA administrators. |
| **Role** | A Discord role on your server (for example "Housemates"). Roles get permissions in the sidebar panel. |
| **custom_id** | The internal name of a button that you choose yourself (for example `laundry_remind`). It is in the event, so your automation knows which button it was. |
| **Discord ID** | A long number (for example `123456789012345678`) that identifies a user, channel, role or server. See [Copying Discord IDs](01-installation.md#copying-discord-ids). |
