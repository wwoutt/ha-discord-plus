# 0. Everything Discord Plus can do

This page lists **every feature** of Discord Plus in one place: what it does, how you use it and
where the details are. Read it to see what is built in. The other chapters explain each part step
by step.

Discord Plus is a custom integration for Home Assistant (HA). It connects HA to Discord with a bot
of your own. It replaces the official Discord integration (`notify.<name>` keeps working the same
way) and adds buttons, menus, forms, polls, control of your home from Discord, and a full rights
system that decides who may do what.

> Unofficial project, not affiliated with Discord or Home Assistant. Most features are tested with
> automatic tests only; real-world reports are welcome.

## Contents

- [The big picture](#the-big-picture)
- [1. Sending messages](#1-sending-messages)
- [2. Buttons, menus and forms](#2-buttons-menus-and-forms)
- [3. Changing and deleting messages](#3-changing-and-deleting-messages)
- [4. Polls, layouts, status boards and live panels](#4-polls-layouts-status-boards-and-live-panels)
- [5. Input from Discord into Home Assistant](#5-input-from-discord-into-home-assistant)
- [6. Controlling Home Assistant from Discord](#6-controlling-home-assistant-from-discord)
- [7. The rights system](#7-the-rights-system)
- [8. What happens on a click, step by step](#8-what-happens-on-a-click-step-by-step)
- [9. Linking Discord users to Home Assistant people](#9-linking-discord-users-to-home-assistant-people)
- [10. Entities, devices and device triggers](#10-entities-devices-and-device-triggers)
- [11. Tools for automations](#11-tools-for-automations)
- [12. The sidebar panel](#12-the-sidebar-panel)
- [13. Safety features](#13-safety-features)
- [14. Languages](#14-languages)
- [15. Where to set what](#15-where-to-set-what)
- [16. What is stored, and what leaves your Home Assistant](#16-what-is-stored-and-what-leaves-your-home-assistant)
- [17. Numbers and limits](#17-numbers-and-limits)
- [18. I want to …](#18-i-want-to-)
- [19. Not built in](#19-not-built-in)

## The big picture

```mermaid
flowchart LR
    subgraph HA[Home Assistant]
      A[Automations and scripts]
      P[Sidebar panel<br/>rights, links, activity]
      EN[Entities<br/>connected, voice, calendar …]
    end
    DP[Discord Plus]
    D[Discord<br/>your server, DMs]
    A -- "notify / discord_plus.*" --> DP
    DP -- "messages, buttons, menus,<br/>forms, polls, panels" --> D
    D -- "clicks, menus, forms, votes,<br/>DMs, reactions, commands, /ha" --> DP
    DP -- "rights check" --> C{allowed?}
    C -- yes --> EV["event in HA<br/>or a fixed action"]
    C -- no --> NO["⛔ private reply<br/>+ discord_plus_denied"]
    EV --> A
    P -. settings .-> DP
    DP -.-> EN
```

- **Out (HA → Discord):** your automations send messages through `notify.<name>`, a
  `notify.*` entity or the `discord_plus.*` actions.
- **In (Discord → HA):** clicks, menu choices, forms, poll votes, DMs to the bot, emoji reactions,
  your own slash commands and `/ha` come back over the same connection. **Every input is checked
  against the rights first.** Only allowed input reaches HA.
- **One connection, no open ports:** Discord Plus connects from HA to Discord. You need no
  webhook, no port forwarding and no cloud service in between.

## 1. Sending messages

| Feature | What it does | How | Details |
|---|---|---|---|
| `notify.<name>` | Same as the official integration: text, `target`, `images`, `urls`, `verify_ssl`, `embed` | `action: notify.discord` | [3](03-messages-and-buttons.md#two-ways-to-send) |
| `discord_plus.send_message` | Everything of notify, plus all options below; returns the `message_id` | `action: discord_plus.send_message` | [3](03-messages-and-buttons.md), [6](06-reference.md#discord_plussend_message) |
| Notify targets | A `notify.*` entity per channel, user or person, for `notify.send_message` | Devices & services → Discord Plus → **Add notify target** | [6](06-reference.md#notifysend_message-with-a-notify-target) |
| Targets | A channel ID, a user ID (DM) or `person.x` (DM to every linked Discord user, phone as fallback) | `channel_id` / `target` | [3](03-messages-and-buttons.md#to-a-channel-or-a-person) |
| Images and files | Local files (allowed folders), "My media" files, files from a URL (max 8 MB) | `images`, `urls` | [3](03-messages-and-buttons.md#images-and-attachments) |
| Camera snapshot | A picture of each camera, attached | `camera: [camera.door]` | [3](03-messages-and-buttons.md#more-options-for-a-message) |
| History chart | A line chart of 1 to 5 entities over the last hours, attached | `chart: {entities: […], hours: 24}` | [3](03-messages-and-buttons.md#more-options-for-a-message) |
| Spoken text | A TTS audio file, attached | `tts: {message: …}` | [3](03-messages-and-buttons.md#more-options-for-a-message) |
| Embeds | Coloured cards with title, fields, image, footer; up to 10 per message | `embed`, `embeds` | [3](03-messages-and-buttons.md#embed) |
| Mentions | Ping only who you name: users, `person.x`, roles, `everyone`, `here` | `mentions` | [6](06-reference.md#discord_plussend_message) |
| Silent | No push notification | `silent: true` | [3](03-messages-and-buttons.md#more-options-for-a-message) |
| Reply and thread | Reply to a message, or start a thread on the new message | `reply_to`, `thread_name` | [3](03-messages-and-buttons.md#more-options-for-a-message) |
| Reactions and pin | The bot adds emoji under the message, or pins it | `reactions`, `pin` | [3](03-messages-and-buttons.md#more-options-for-a-message) |
| Delete later | The message deletes itself after some seconds, also across a restart | `delete_after: 600` | [3](03-messages-and-buttons.md#changing-or-deleting-a-message-afterwards) |
| Bot status | Text under the bot's name ("Watching the house"), kept over a restart | `discord_plus.set_status` | [12](12-safety-ha-and-panel.md#bot-status) |
| Daily summary | DM to the admins with counts and the last refused attempts | `discord_plus.send_summary` | [12](12-safety-ha-and-panel.md#daily-summary) |

## 2. Buttons, menus and forms

| Feature | What it does | How | Details |
|---|---|---|---|
| Buttons | Real Discord buttons; a click fires `discord_plus_klik` with your `custom_id` | `buttons: [{label, custom_id}]` | [3](03-messages-and-buttons.md#buttons) |
| Styles, emoji, rows | Colours (`primary`, `secondary`, `success`, `danger`), emoji, up to 5 rows of 5 | `style`, `emoji`, `row` | [6](06-reference.md#button) |
| Link buttons | Open a website; no event, no rights | `url` | [6](06-reference.md#button) |
| Control buttons | Run a fixed action on an entity, checked against the rights | `entity_id` + `action` | [5](05-control.md#a-control-buttons) |
| Select menu | A drop-down with your own options; the choice is in the event | `select` | [3](03-messages-and-buttons.md#select-menu) |
| User / role / channel menu | Discord fills the list with people, roles or channels | `select: {type: user}` | [11](11-input-and-more-control.md#menus-for-users-roles-and-channels) |
| Pop-up forms | A button opens a form with text fields, a menu or a file upload | `form` on a button | [3](03-messages-and-buttons.md#pop-up-form), [11](11-input-and-more-control.md#forms-with-a-menu-or-a-file-upload) |
| Expire | Buttons stop working after some time | `expires: 3600` | [11](11-input-and-more-control.md#buttons-that-expire-work-once-or-have-a-cooldown) |
| Only once | The first allowed click counts; the buttons turn grey | `once: true` | [11](11-input-and-more-control.md#buttons-that-expire-work-once-or-have-a-cooldown) |
| Cooldown | One person can use a button at most once per so many seconds | `cooldown: 60` on a button | [11](11-input-and-more-control.md#buttons-that-expire-work-once-or-have-a-cooldown) |
| Show who chose | "✔ Sam chose Open" appears under the message | `show_choice: true` | [12](12-safety-ha-and-panel.md#show-who-chose-what) |

## 3. Changing and deleting messages

| Feature | What it does | How |
|---|---|---|
| Edit | New text, embed, buttons, menu or layout; leave a field out to keep it | `discord_plus.edit_message` |
| Append | Add a line under the current text ("✅ Sam is on the way") | `append` |
| Grey out | Disable the buttons and menu, keep them visible | `disable_buttons: true` |
| Pin / unpin, add reactions | | `pin`, `reactions` |
| Close a poll | End the poll now | `end_poll: true` |
| Delete | Delete a message of the bot | `discord_plus.delete_message` |

Details: [3. Changing or deleting a message](03-messages-and-buttons.md#changing-or-deleting-a-message-afterwards).

## 4. Polls, layouts, status boards and live panels

| Feature | What it does | How | Details |
|---|---|---|---|
| Polls | Discord polls; each allowed vote fires `discord_plus_poll_vote` | `poll` in `send_message` | [10](10-polls-layouts-boards.md#polls) |
| Layouts | Discord's newer message blocks: text, sections, pictures, galleries, files, separators, buttons | `layout` | [10](10-polls-layouts-boards.md#layouts) |
| Status boards | One message that rewrites itself from a template whenever its entities change | `discord_plus.set_status_board` | [10](10-polls-layouts-boards.md#status-boards) |
| Live control panels | A control panel that updates when its entities change (the newest 50) | `live: true` (default) | [5](05-control.md#b-control-panel) |

## 5. Input from Discord into Home Assistant

Every input below is checked against the rights first. Only allowed input fires an event. Refused
input fires `discord_plus_denied` instead.

| Input | Event | Rights ID to allow in the panel | Details |
|---|---|---|---|
| Button click, menu choice, form | `discord_plus_klik` | the `custom_id` (patterns like `pb_*` work) | [3](03-messages-and-buttons.md#the-event-discord_plus_klik) |
| Control action (button, panel, `/ha`) | `discord_plus_klik` with `entity_id` and `action` | entity rights of the role | [5](05-control.md) |
| Poll vote | `discord_plus_poll_vote` | the `custom_id` of the poll | [10](10-polls-layouts-boards.md#polls) |
| DM to the bot | `discord_plus_message` (`source: dm`) | `dm` | [11](11-input-and-more-control.md#direct-messages-to-the-bot) |
| Talk to Assist by DM | Answer from HA's voice assistant, as the linked HA user | `assist` (and Assist switched on in the panel) | [11](11-input-and-more-control.md#talk-to-assist) |
| Emoji reaction | `discord_plus_reaction` | the `reaction_id` of the message | [11](11-input-and-more-control.md#reactions-as-input) |
| Your own slash command | `discord_plus_command` | `cmd:<name>` | [11](11-input-and-more-control.md#your-own-slash-commands) |
| Message menu "Send to Home Assistant" | `discord_plus_message` (`source: context_menu`) | `send_to_ha` | [11](11-input-and-more-control.md#message-menu-send-to-home-assistant) |
| Answer to `discord_plus.ask` | Returned to the waiting script | the `custom_id` | [11](11-input-and-more-control.md#ask-and-wait-for-the-answer) |
| `/link` | A notification in HA for the admin | everyone (only a request) | [4](04-permissions.md#asking-for-a-link-with-link) |
| Anything refused | `discord_plus_denied` | | [12](12-safety-ha-and-panel.md#refused-attempts-and-the-rate-limit) |

The bot **cannot read normal messages in your channels**: that would need Discord's privileged
Message Content intent. It sees DMs to itself, reactions on its own messages, votes on its own
polls and the commands that belong to it.

## 6. Controlling Home Assistant from Discord

Three ways, all with the same rights:

1. **Control buttons** in any message: `entity_id` + `action` ([5a](05-control.md#a-control-buttons)).
2. **Control panel**: a message with the state of up to 24 entities and one button each; it updates
   itself ([5b](05-control.md#b-control-panel)).
3. **`/ha`**: a slash command with suggestions of only what you may control; with an area, your
   favourites or a private panel ([5c](05-control.md#c-the-slash-command-ha), [11](11-input-and-more-control.md#ha-areas-favourites-and-a-private-panel)).

What can be controlled (fixed actions only, never free service calls):

| Domain | Actions |
|---|---|
| light | toggle, on, off, brighter, dimmer, warm white, cool white |
| switch, input_boolean, fan, automation, humidifier, siren | toggle, on, off |
| scene, script | on (run) |
| button, input_button | press |
| media_player | play/pause, on, off, volume up/down, mute, next, previous, source |
| cover | open, close, stop, toggle, open more, close more, tilt open, tilt closed |
| lock | lock, unlock |
| climate | toggle, on, off, warmer, cooler, HVAC mode, preset |
| water_heater | on, off, warmer, cooler |
| vacuum | start, pause, stop, return to base |
| lawn_mower | start mowing, pause, dock |
| alarm_control_panel | arm home, arm away, arm night, disarm (alarm code in a pop-up) |
| valve | open, close, stop, toggle |
| select, input_select | next, previous, a chosen option |
| number, input_number | up, down (one step) |
| counter | up, down, reset |
| timer | start, pause, cancel |
| camera | snapshot (a private picture for the person who asked) |
| every domain | status (only look) |

A value (HVAC mode, preset, source, option) must be one the entity itself offers. Full list:
[6. Control actions](06-reference.md#control-actions).

**Extra protection for risky actions** (unlock, moving covers, opening valves, disarming):

- "Are you sure?" with a button only the clicker sees.
- **Sensitive domains** (cover, lock, valve, alarm, camera) only through an area, type or label if
  you tick "sensitive" for that role. A single entity you tick is always allowed.
- Per linked person: only at home, not in certain zones, only while someone is home, not in quiet
  hours, confirm on the phone, a PIN, or approval by a second admin ([9](#9-linking-discord-users-to-home-assistant-people)).
- The action runs **as the linked HA user**, so HA's own user rights apply and the logbook and
  history show who did it.

## 7. The rights system

Nobody can do anything until you allow it. Rights are set in the sidebar panel and apply right away.

| Who | What they may do | Where |
|---|---|---|
| **Admins** (Discord user IDs) | Everything: every button and every entity | Panel → Rights → Admins |
| **A Discord role** | The buttons (`custom_id`s, patterns) and entities (single, area, type, label) you tick | Panel → Rights → add a role |
| **One Discord user** | Same, for one person, without a role | Panel → Rights → add a user |
| **An HA person** (`person.x`) | Same, for every Discord account linked to that person | Panel → Rights → add a person |

Rights add up: someone may do what any of their roles, their own user rule or their person allows.

**Limits on a role, user or person** ([12](12-safety-ha-and-panel.md#limits-time-days-end-date-and-channels)):

| Limit | Example |
|---|---|
| Time window | 08:00–17:00, also over midnight (22:00–06:00) |
| Days | Monday to Friday |
| End date | Until 31 December 17:00, then the rights stop (temporary access) |
| Channels | Only in #home and its threads |

Outside its limits a rule gives **no rights at all**. Admins are never limited.

**Rights IDs** besides button `custom_id`s: `dm`, `assist`, `send_to_ha`, `cmd:<name>`, the
`reaction_id` of a message and the `custom_id` of a poll. They show up in the panel as choices.

**Test as**: type a Discord user ID in the panel and see exactly which buttons and entities that
person may use now, with their real roles from Discord ([4](04-permissions.md#test-as-check-what-someone-may-do)).

## 8. What happens on a click, step by step

```mermaid
flowchart TD
    C[Click in Discord] --> RL{More than 20 inputs<br/>in 30 s by this person?}
    RL -- yes --> D1["⛔ Too many actions<br/>(denied event once per 30 s)"]
    RL -- no --> CL{Message expired<br/>or already answered?}
    CL -- yes --> D2[Private reply: expired / answered]
    CL -- no --> K{Control button?}
    K -- no --> R{Rights for this custom_id?<br/>admin, role, user, person, limits,<br/>linked HA user active}
    R -- no --> D3["⛔ No access + discord_plus_denied"]
    R -- yes --> CD{Cooldown?}
    CD -- waiting --> D4[Private reply: wait N s]
    CD -- go --> F[Form? open it, event on send]
    F --> E["discord_plus_klik<br/>+ private ✅ confirmation"]
    K -- yes --> ER{May control this entity?}
    ER -- no --> D3
    ER -- yes --> LR{Link rules<br/>home, zones, quiet hours}
    LR -- blocked --> D5[Private reply why]
    LR -- ok --> S{Risky action?}
    S -- yes --> Q[Are you sure?<br/>then PIN / alarm code pop-up,<br/>phone, second admin]
    S -- no --> RUN
    Q --> RUN[Run as the linked HA user<br/>logbook + event + panel update]
```

Every refusal is private: only the person who clicked sees it. Nothing happens in HA except the
`discord_plus_denied` event and a line in the activity log.

## 9. Linking Discord users to Home Assistant people

Panel → **Links**: connect a Discord account to an HA person (`person.sam`). A link says *who*
someone is; it never gives rights by itself.

| What a link gives | Details |
|---|---|
| Actions run as Sam's HA user: logbook, history and HA's own user rights | [4](04-permissions.md#link-discord-users-to-ha-people) |
| `person` in every event, so automations know who it was | [6](06-reference.md#event-discord_plus_klik) |
| `person.sam` as a message target (DM, with the phone as fallback) and in `mentions` | [3](03-messages-and-buttons.md#to-a-channel-or-a-person) |
| Rights given to `person.sam` work for all of Sam's Discord accounts | [4](04-permissions.md#rights-for-a-home-assistant-person) |
| Sam's HA user disabled or deleted: every click of Sam's Discord accounts is blocked | [4](04-permissions.md#link-discord-users-to-ha-people) |
| A "last Discord action" sensor per person | [10](#10-entities-devices-and-device-triggers) |
| Optional: Sam's Discord status (online, idle, …) as a sensor | [12](12-safety-ha-and-panel.md#discord-status-of-people) |

**Rules per link for risky actions** ([5](05-control.md#rules-per-link), [11](11-input-and-more-control.md#pin-and-a-second-admin)):

| Rule | Effect |
|---|---|
| Only at home | Only while Sam's person is home |
| Not in zones | Not while Sam is in one of the chosen zones |
| Someone home | Only while at least one person is home |
| Quiet hours | Not between, for example, 23:00 and 07:00 |
| Confirm on phone | A yes/no notification on Sam's phone (HA companion app), 60 s to answer |
| PIN | 4 to 12 digits in a pop-up; 3 wrong tries lock it for 5 minutes; only a hash is stored |
| Second admin | Another admin must approve by DM within 5 minutes |

Discord users can ask for a link themselves with **`/link`**; you approve it in the panel.

## 10. Entities, devices and device triggers

Discord Plus creates a device **Discord Plus** (the bot) and one device per Discord server.

| Entity | Device | Shows |
|---|---|---|
| Connected (`binary_sensor`) | Discord Plus | On while the bot is connected |
| Latency (`sensor`) | Discord Plus | Round trip to Discord in ms (diagnostic) |
| Discord events (`calendar`) | Discord Plus | The scheduled events of your servers |
| Discord activity (`event`) | Discord Plus | Every allowed input, with its data |
| Last Discord action `<person>` (`sensor`) | Discord Plus | When a linked person last did something, and what |
| Discord status `<person>` (`sensor`) | Discord Plus | Online, idle, do not disturb, offline (option, needs privileged intents) |
| In voice (`sensor`) | each server | Number of people in voice; attribute `channels` lists who is where |
| `notify.*` per notify target | | Send with `notify.send_message` |

> **Entity IDs** depend on when you installed. Before 1.16 the activity entity was
> `event.discord_activity`; installed fresh with 1.16 it is `event.discord_plus_discord_activity`.
> Look them up under Settings → Devices & services → Discord Plus → **entities**.

**Device triggers** (automation editor → Device → Discord Plus): button/menu/form, poll vote, DM,
reaction, own command, refused attempt; optionally only for one `custom_id`
([12](12-safety-ha-and-panel.md#device-triggers)).

## 11. Tools for automations

| Tool | Use it for | Details |
|---|---|---|
| Bus events `discord_plus_*` | Full data of every input | [6](06-reference.md#event-discord_plus_klik) |
| Event entity | A State trigger in the editor without typing event names | [11](11-input-and-more-control.md#the-event-entity-discord-activity) |
| Device triggers | Click-together triggers in the editor | [12](12-safety-ha-and-panel.md#device-triggers) |
| `discord_plus.ask` | Send a question and wait in the same script for the answer | [11](11-input-and-more-control.md#ask-and-wait-for-the-answer) |
| `response_variable` | Get the `message_id` to edit or delete the message later | [3](03-messages-and-buttons.md#changing-or-deleting-a-message-afterwards) |
| Blueprints | Doorbell, appliance done, alarm triggered, daily summary | [12](12-safety-ha-and-panel.md#blueprints) |
| 64 examples | Copy-paste automations | [9](09-examples.md) |

## 12. The sidebar panel

**Discord Plus** in the HA sidebar, for HA administrators only. Changes apply when you press
**Save**, without a restart.

| Tab | What is in it |
|---|---|
| **Rights** | Admins (with their Discord names); roles, users and people with their buttons and entities; quick starts; limits; search; tick several and change them at once; copy rights from another role; a table view of everything; **Test as**; `/ha`, `/link` and the message menu on or off; Assist by DM on or off |
| **Links** | Discord users ↔ HA people, with the rules per link, PINs and phones; open `/link` requests |
| **Activity and safety** | Safety checklist (Public Bot, 2FA, verification level, `@everyone`, who has everything, sensitive rights, Assist, PINs); the newest 100 actions and refusals |
| **Tools** | Message builder (YAML and a test send); export and import of all settings |

The status bar at the top shows whether the bot is connected, its name and counters. After an
update the panel reloads itself once.

## 13. Safety features

| Feature | Protects against |
|---|---|
| Rights check before every event and every action | Anyone in your server pressing your buttons |
| Fixed actions per domain, values only from the entity itself | Free service calls from Discord |
| Sensitive domains need an explicit tick | Giving "all covers" by accident through an area |
| "Are you sure?", PIN, phone confirmation, second admin | A stolen or borrowed Discord account opening the door |
| Link rules (home, zones, quiet hours) | Unlocking while away or at night |
| Linked HA user disabled = blocked | A person who left keeps access through Discord |
| Limits and end dates | Rights that should only hold at certain times, or temporarily |
| Rate limit (20 clicks, commands, DMs and reactions per 30 s per person) | Guessing and spamming |
| `discord_plus_denied` + activity log + daily summary | Not noticing attempts |
| Repairs: Public Bot on, missing `applications.commands`, refused intents | Unsafe or broken bot settings |
| No token in logs or diagnostics; diagnostics without IDs or names | Leaks when you share a log or an issue |
| PINs stored as a salted hash; export holds no PINs | PIN leaks through backups or exports |
| Private input (DM texts, form answers, files) not kept in the HA history | Other HA users reading private messages |
| Panel only for HA administrators; page shows Discord names as plain text | Changes by non-admins; script injection through names |

Read [SECURITY.md](../SECURITY.md) before you give anyone rights.

## 14. Languages

31 languages. HA screens and the panel follow your HA language. Private replies in Discord and
`/ha` follow each person's Discord language. Public texts (control panels, status lines, the
summary) follow the HA language, or the language you choose under Configure.
See [8. Languages](08-languages.md).

## 15. Where to set what

| Where | What |
|---|---|
| Settings → Devices & services → **Add integration** → Discord Plus | Bot token, admins, notify name |
| Discord Plus → **Configure** | Admins, language for public texts, Discord status of linked people |
| Discord Plus → ⋮ → **Reconfigure** | Notify name |
| Discord Plus → **Add notify target** | `notify.*` entities per channel, user or person |
| Discord Plus → ⋮ → **Download diagnostics** | A file for an issue (no token, IDs or names) |
| Sidebar → **Discord Plus** | Rights, limits, links, `/ha`, Assist, activity, safety checklist, export/import, message builder |
| Settings → **Repairs** | Warnings of Discord Plus |
| Discord Developer Portal | Bot token, Public Bot off, privileged intents only for the status option |

## 16. What is stored, and what leaves your Home Assistant

**What leaves HA:** only what you send to Discord, over the bot's connection to Discord. Phone
confirmations go through HA's own notify (companion app). Files from `urls` are downloaded from the
addresses you give. Assist answers come from the conversation agent you set up in HA. Discord Plus
sends nothing to its developer and has no analytics.

**What is stored in HA** (in `/config/.storage/`, part of your backups):

| Where | What |
|---|---|
| Config entry | Bot token, notify name, admins, rights, limits, links (person, rules, phone, PIN **hash**), `/ha`, Assist, language, status option |
| `discord_plus.known_buttons` | The newest 100 buttons sent: `custom_id`, label, form, cooldown (for the panel) |
| `discord_plus.messages` | Per message (newest 500): `reaction_id`, end time, once, show_choice |
| `discord_plus.polls` | Polls until they end (newest 200): `custom_id`, question, answers |
| `discord_plus.live` | Live control panels (50) and status boards (20) with their templates |
| `discord_plus.commands` | Your own slash commands |
| `discord_plus.favorites` | `/ha` favourites per Discord user (max 24 each) |
| `discord_plus.activity` | The newest 200 actions and refusals: time, kind, what, Discord name, person, channel. Never message texts or form answers |
| `discord_plus.link_requests` | Open `/link` requests: Discord ID and name (max 20) |
| `discord_plus.deletes` | Messages waiting for `delete_after`: channel, message, time |
| `discord_plus.status` | The bot status text |
| HA history (recorder) | States of the Discord Plus entities. The activity entity keeps who and what, but not DM texts, form answers, files or command options |

## 17. Numbers and limits

| | |
|---|---|
| Message text | 2000 characters |
| Attachment from a URL | 8 MB |
| Embeds per message | 10 |
| Buttons per message | 25 (5 rows of 5); 20 with a select menu |
| Options in a menu | 25 |
| Fields in a form | 5; file fields up to 10 files |
| Reactions added by the bot | 20 |
| Entities in a control panel | 24 |
| Live control panels / status boards | 50 / 20 |
| Own slash commands | 20, each up to 10 options |
| `/ha` favourites per person | 24 |
| `/link` requests open at once | 20 |
| Channels in a limit | 25 |
| Rate limit | 20 clicks, commands, DMs and reactions per 30 s per person |
| PIN | 4 to 12 digits; 3 wrong tries = 5 minutes locked |
| "Are you sure?" / phone / second admin | 60 s / 60 s / 5 minutes to answer |
| HA action timeout | 15 s |
| Activity log | 200 kept, 100 shown |
| Known buttons in the panel | the newest 100 |

## 18. I want to …

| … | Go to |
|---|---|
| send a message with buttons and react to a click | [3](03-messages-and-buttons.md), [9](09-examples.md) |
| let only my family press a button | [4. Role permissions for buttons](04-permissions.md#role-permissions-for-buttons) |
| switch lights from Discord | [5. Control](05-control.md) |
| unlock the door from Discord, safely | [5. Rules per link](05-control.md#rules-per-link), [SECURITY.md](../SECURITY.md) |
| ask a question and wait for the answer | [11. Ask](11-input-and-more-control.md#ask-and-wait-for-the-answer) |
| get a form with typed answers | [3. Pop-up form](03-messages-and-buttons.md#pop-up-form) |
| hold a vote | [10. Polls](10-polls-layouts-boards.md#polls) |
| show a dashboard in a channel | [10. Status boards](10-polls-layouts-boards.md#status-boards), [5b](05-control.md#b-control-panel) |
| give a cleaner access on weekdays until the end of the month | [12. Limits](12-safety-ha-and-panel.md#limits-time-days-end-date-and-channels) |
| be warned when someone tries something they may not | [12. Refused attempts](12-safety-ha-and-panel.md#refused-attempts-and-the-rate-limit) |
| talk to Assist through Discord | [11. Assist](11-input-and-more-control.md#talk-to-assist) |
| dim the lights when I start gaming | [12. Entities](12-safety-ha-and-panel.md#entities-and-devices) |
| move from the official Discord integration | [2. Migrate](02-migration.md) |
| fix something that does not work | [7. Troubleshooting](07-troubleshooting.md) |

## 19. Not built in

| Not possible | Why |
|---|---|
| Reading normal messages in your channels | Needs Discord's privileged Message Content intent; not used on purpose |
| Free service calls from Discord | Only fixed actions per domain, for safety |
| More than one bot at a time | One bot can be on many servers; a second bot needs a large rework |
| Voice: the bot joining a voice channel or playing sound | Not supported |
| Sending as a webhook or as another user | Everything goes through your bot |
| Being in the HACS default list | Install through a custom repository (see [1](01-installation.md#step-3-install-discord-plus)) |
