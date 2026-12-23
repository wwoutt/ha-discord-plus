# Security

Discord Plus lets people control parts of your home from Discord. This page lists what that means
for your safety, what Discord Plus does to protect you, and what **you** should set up.

**Short version:**

1. Use a Discord server of your own, where nobody else may manage roles.
2. Turn on two-factor authentication for every Discord account that is an admin.
3. Turn off **Public Bot** in the Discord Developer Portal.
4. Treat the bot token as a password.
5. Send control panels only to a private channel.
6. Give locks and covers only to people you would also give a house key.

## Reporting a vulnerability

Found a security problem in Discord Plus? Do **not** open a public issue. Use
**Security → Report a vulnerability** on the
[GitHub page of this repository](https://github.com/wwoutt/ha-discord-plus/security). Your report
stays private until there is a fix.

## What Discord Plus does to protect you

- **Every click and every `/ha` is checked.** Before anything happens, Discord Plus checks whether
  this Discord user (admin) or one of their roles may press this button or control this entity.
  Without rights the person gets "no access" and nothing happens. Votes in a poll are checked the
  same way (per `custom_id` of the poll); a vote without rights fires no event. Link buttons only
  open a website and need no rights: never put a secret in their URL.
- **Only fixed actions.** From Discord people can only run a short list of actions per type
  (toggle a light, press a button, lock or unlock a lock, …). They can never call any other
  Home Assistant action.
- **A disabled Home Assistant user disables the linked Discord account too**, and per link you can
  add rules for unlocking and covers: only at home, quiet hours, zones, and confirmation on the
  phone (see [5. Control](docs/05-control.md#rules-per-link)).
- **Diagnostics hold no token, IDs or names**, so you can attach them to an issue.
- **PIN and a second admin** (per link, optional): risky actions can need a PIN (only a hash is
  stored; 3 wrong tries lock it for 5 minutes) and/or the approval of another admin by DM.
- **Limits per role, user or person**: a time window, days, an end date and channels; outside
  them there are no rights at all. A rule limited to channels never works in a DM.
- **Refused attempts fire `discord_plus_denied`** and a rate limit (20 inputs per 30 seconds per
  person) stops guessing and spamming. The panel shows an activity log and a safety checklist.
- **DMs, reactions, commands and the message menu are checked too**, with their own rights
  (`dm`, `assist`, `send_to_ha`, `cmd:<name>`, the `reaction_id`). Without rights nothing happens.
- **Unlocking and moving covers ask "are you sure?" first.** See
  [Locks and covers: one confirmation](#locks-and-covers-one-confirmation).
- **Locks, covers, valves, alarms and cameras need a deliberate choice.** A role that gets a whole
  area, type or label does not get those in it, unless you tick the setting for that. Entities you tick one by
  one are always allowed.
- **Only HA admins** can open the Discord Plus panel and change who may do what.
- **The bot token is never written to the log** and is not shown in the panel.
- **Attachments are limited:** files only from folders in `allowlist_external_dirs`, downloads
  only from URLs in `allowlist_external_urls`, at most 8 MB each. Discord Plus does not write the
  part of a URL after `?` to the log, because that part often holds a key. Files from "My media"
  cannot leave the media folders. Camera snapshots, charts and status boards are only made by
  your own automations; whoever sees the channel sees what they show, so pick the channel with care.
- **Warning for a public bot:** when **Public Bot** is on, Home Assistant shows a repair
  warning (see [Public bot](#public-bot)).

## Risks and what to do about them

### Who may hand out roles, may control your home

Rights per Discord role follow the role, not the person. Anyone who can give roles on your Discord
server (people or bots with **Manage Roles** or **Administrator**, and the server owner) can give
themselves a role with rights, and so control what that role may control.

- Use a Discord server of your own, where nobody else has **Manage Roles** or **Administrator**.
- Be careful with other bots on that server that have **Manage Roles**.
- Give locks and covers to single users (**Add user** in the panel) or to admins, not to a role,
  unless you trust everyone who can hand out that role. Rights of a user only work for that one
  Discord account.
- [Link](docs/04-permissions.md#link-discord-users-to-ha-people) people who may unlock to their
  HA person and tick **Only at home**: then a hijacked Discord account cannot open the door while
  that person is away. With **Confirm on phone** it cannot open the door without that person's
  phone either.

### A hijacked Discord account can open your door

Admins may do everything, including unlocking locks. If someone takes over the Discord account of
an admin, they can use `/ha` or a control button like that admin.

- Turn on two-factor authentication in Discord (User Settings → My Account) for every admin.
- Keep the list of admins short.
- Do you never want to unlock from Discord? Then do not offer unlock buttons, and keep locks out of
  the rights of every role.

### Locks and covers: one confirmation

Unlocking a lock and opening, closing or toggling a cover always ask "are you sure?" first, through
a control button, a control panel and `/ha` alike. Only the person who clicked sees the question;
it is valid for one minute, and rights are checked again on "yes". Locking a lock and stopping a
cover happen at once. Still, anyone with rights can confirm in two taps.

- Put locks and covers in a separate message or channel, away from everyday buttons.
- For other risky things (an alarm, a garage behind a `script`), ask for confirmation in your
  automation (see [example 28: "Are you sure?"](docs/09-examples.md#28-are-you-sure-before-something-risky)).

### Assist in direct messages

With **Assist in direct messages** switched on, a linked user with the right `assist` talks to
the Home Assistant voice assistant as their own HA user. Assist can control everything that is
exposed to voice assistants (Settings → Voice assistants → Expose), also locks and alarms, without
the "are you sure?", PIN or second admin of Discord Plus. Discord Plus entity rights do not limit
it.

- Leave it off unless you need it (it is off by default).
- Give `assist` only to people you would also give the Home Assistant app, and do not use
  **All buttons** or `*` for roles that should not have it.
- Check what is exposed to Assist.

### Alarms, valves and camera snapshots

Disarming an alarm and opening or closing a valve ask "are you sure?" like unlocking. Arming does
not. An alarm code is asked in a pop-up and passed on to Home Assistant; it is never stored or
logged. A camera snapshot from a control button or `/ha` only goes to the person who asked, but it
still leaves your home: keep cameras out of roles unless that is what you want.

### Discord status of people (privileged intents)

The option "Discord status of linked people" needs the privileged Presence and Server Members
intents. With them the bot receives the online status and member list of your servers. Discord
Plus only uses the status of linked people and keeps nothing; still, switch them on only if you use
the sensors.

### The export file

The export in the panel holds Discord user and role IDs and the links to HA people (no token, no
PINs). Keep it to yourself.

### Control panels show their states to the whole channel

A control panel message shows the state of each entity, such as "Front door: unlocked", to everyone
who can read that channel. Anyone who can see the message may also press **Refresh** (that only
updates the message, it controls nothing).

- Send control panels only to a private channel.

### Bot token

The bot token is the password of your bot. With it, someone can act as your bot: send messages,
see which servers and channels the bot is in, and delete the bot's messages. They **cannot** control your
home with it, because button clicks and `/ha` always come from Discord with the real user who did it.

- Never put the token in a chat, screenshot, forum post or Git repository.
- Home Assistant stores the token in its configuration (`/config/.storage`), so it is also in your
  **Home Assistant backups**. Keep backups somewhere safe, and encrypt them if you store them
  elsewhere.
- **Leaked?** Click **Reset Token** in the Discord Developer Portal at once. The old token stops
  working right away. Home Assistant then asks for the new one by itself; see
  [Replacing the bot token](docs/07-troubleshooting.md#replacing-the-bot-token).

### Public bot

With **Public Bot** on, anyone who knows your bot's ID can add it to their own Discord server.
They cannot control anything without rights, but `/ha` appears on their server and their roles show
up in the Discord Plus panel, where you could pick the wrong role by mistake (for example a role
called "Family" on a stranger's server).

Discord Plus checks this every time it connects. While Public Bot is on, Home Assistant shows a
warning under **Settings → Repairs**. To turn it off, open your application in the
[Discord Developer Portal](https://discord.com/developers/applications):

1. **Installation**: set **Install Link** to **None** and save. (Discord does not let you turn off
   Public Bot while an install link is set.)
2. **Bot**: turn off **Public Bot** and save.
3. In Home Assistant: Devices & services → **Discord Plus** → ⋮ → **Reload**. The warning
   disappears.

### Pinging everyone

When a message contains text from outside (an RSS title, a sensor text, a name someone typed),
that text can contain `@everyone` and ping the whole server.

- Do not give the bot the **Mention Everyone** permission. The permissions in
  [the installation guide](docs/01-installation.md#step-2-add-the-bot-to-your-server) do not include it.

### Form answers are free text

A [pop-up form](docs/03-messages-and-buttons.md#pop-up-form) lets people type anything. Only people
with rights to that button can send it, but treat the answers as text from outside:

- Use them as text in a message or notification, or as a number with a default
  (`fields.minutes | int(30)`).
- Never put them in a `shell_command`, `command_line`, a script that runs code, or use them as an
  entity ID or action name.

Choices from a select menu are safer: Discord Plus only passes on values that are options of that
menu.

### Home Assistant users without admin rights

Home Assistant has no rights per action: every Home Assistant user, also one without admin rights,
can call `discord_plus.send_message` and `discord_plus.send_control_panel`. That includes sending
files from the folders in `allowlist_external_dirs`. The official Discord integration works the
same way.

- Keep `allowlist_external_dirs` and `allowlist_external_urls` as small as possible.
- Give Home Assistant accounts only to people you trust.

### Updates come from this repository

HACS installs the code of this repository into Home Assistant, where it runs with full access.
Install Discord Plus only from `github.com/wwoutt/ha-discord-plus`, and read the
[changelog](CHANGELOG.md) before you update.
