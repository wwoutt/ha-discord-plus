# 4. Permissions: admins and roles

By default only **admins** can do anything. Others get permissions through their **Discord role**,
or as a single **Discord user** with rights of their own.
Everything except the admins is configured in the sidebar panel **Discord Plus**.

> 🔒 Rights follow the **role**: anyone who can hand out roles on your Discord server can give
> themselves rights. Read [Security](../SECURITY.md#who-may-hand-out-roles-may-control-your-home)
> before you give a role access to locks or covers.

## The sidebar panel

In HA, click **Discord Plus** (shield icon) on the left. Only HA administrators see this panel.
It is one page with these parts:

| Part | What |
|---|---|
| **Status bar** (top) | Whether the bot is connected and under which name, whether **Public Bot** is off, whether `/ha` is on, and how many roles may control locks or covers |
| **Counters** | Admins, roles, known buttons, and how many entities your roles may control together |
| **Admins** | Discord users who may do everything |
| **Roles and users** | Which buttons each Discord role or single user may press and which HA entities they may control (see [5. Control](05-control.md)), in two views: **Per role** and **Table**. One that reaches locks or covers gets an orange **Locks/covers** label |
| **Test as** | What one Discord user may do, with the settings on the page |
| **Slash command /ha** | Turn `/ha` on or off |

The status bar and counters follow your changes right away, also before you save.

As soon as you change something, a bar appears at the bottom with **Save** and **Undo**. Saving
applies right away, without a restart.

## Admins

Admins are Discord **users** (by ID) who:
- may press **every** button, also in direct messages;
- may control **every** supported entity, including locks and covers.

You set them at the top of the panel: type a Discord user ID and click **Add**. The panel then
shows the Discord name next to the ID, so you can see right away whether the ID is right ("Unknown
Discord user" means it is not). **Remove** takes someone off the list. At least one admin is
required. You can also edit the list on the integration (Devices & services → Discord Plus →
**Configure**).

Finding an ID: in Discord open Settings → Advanced and turn on **Developer Mode**. Then right-click
a name and choose **Copy User ID**.

Administrators of your Discord server are not automatically admins in Discord Plus, and neither
are HA administrators. Only the IDs in this list count.

## Role permissions for buttons

1. Under **Roles**, pick a role in **+ Add a Discord role…**. The list shows the roles of all
   servers the bot is in; roles of bots and integrations are not listed. In the **Per role** view
   your roles are listed on the left; click one to see and change its rights on the right (on a
   phone the details appear below the list). Each role shows what it may do, for example
   "Buttons: 2" and "Entities: 5".

   **Quick start** at the top of an open card adds a common set in one click: **Lights and
   scenes**, **Media players**, **Everything except locks and covers** (all supported types
   except the sensitive ones) or **All buttons**. It only adds; untick what you don't want.
2. Under **Buttons in messages**, tick the buttons that role may press. These are all buttons
   Discord Plus has ever sent; a new button only shows up after it has been sent once. Select
   menus, buttons in a layout and polls show up here too (a poll with its question as label).
3. Or tick **All buttons, including future ones**.
4. Or open **Advanced: allow by pattern** to allow a group at once:
   - `laundry_*` = all buttons starting with `laundry_` (also future ones);
   - `?` = exactly one character;
   - several patterns: comma separated.
   Buttons already allowed through a pattern are shown ticked and greyed out.

   Select menus and buttons with a form work the same way: they appear in this list by their
   `custom_id` (a menu with its placeholder text) and are allowed like any other button.
5. **Save** in the bar at the bottom.

A role that may do nothing is removed when the page is reloaded; it has no effect anyway.

Someone may use a button if they are an admin **or** have at least one role that may use it.
Role deleted in Discord? Then its card says "not found in Discord (anymore)" and you can remove it
with **Remove this role** at the bottom of the card.

You create and hand out **roles** in Discord itself: Server Settings → Roles. For example a role
"Housemates" that you give to your housemates.

### Rights that are no button

The same list has a few entries that are not buttons. Tick them like a button:

| Entry | `custom_id` | Allows |
|---|---|---|
| Direct messages to the bot | `dm` | A DM to the bot fires `discord_plus_message` |
| Talk to Assist (in a DM) | `assist` | Talking to Assist by DM, when that is switched on (see [Assist](11-input-and-more-control.md#talk-to-assist)) |
| Message menu: Send to Home Assistant | `send_to_ha` | The message menu entry |
| `/name` | `cmd:name` | One of [your own slash commands](11-input-and-more-control.md#your-own-slash-commands) |

A message with `reaction_id` shows up with that ID too. Careful with **All buttons** and the
pattern `*`: they include these entries, `assist` as well.

### Limits

A role, user or person can get limits: a time window, days, an end date and channels. Outside them
it has no rights at all. See [12. Limits](12-safety-ha-and-panel.md#limits-time-days-end-date-and-channels).

## Rights for one Discord user

Want to give one person something, without a role? Under **Roles and users**, type their Discord
user ID next to **Add user** and click it. They appear in the list below the roles, with their
first letter instead of a colour and "Discord user" under their name. Give them buttons and
entities exactly like a role; the **Table** view shows them as a column too.

- Rights of a user and of their roles add up: they may do what any of them allows.
- A user's rights work only for that one Discord account. Nobody can hand them out to someone
  else, unlike a role. That makes them the safer choice for locks and covers.
- An admin may already do everything; adding an admin here changes nothing.

## Link Discord users to HA people

Under **Discord users and HA people**, type a Discord user ID, choose a person from Home Assistant
(Settings → People) and click **Link**. A link says *who* someone is. It never gives rights: those
still come from admins, roles and users above.

What a link does:

- **Logbook and history** show the person instead of the Discord name ("Sam (Discord) chose
  'Unlock'"). If the person has a Home Assistant user, the action runs as that user, so the
  logbook entry of the entity itself shows them too.
- The event `discord_plus_klik` gets `person: person.sam`, so automations can react to the person.
- **Send to a person:** use `person.sam` as `channel_id` or notify target. Discord Plus sends a DM
  to every Discord user linked to that person (see
  [3. Messages](03-messages-and-buttons.md#to-a-channel-or-a-person)).
- **Rules for unlocking and covers** per link: only at home, only while someone is home, not in
  certain zones, quiet hours, and confirmation on the phone. See
  [5. Control](05-control.md#rules-per-link).
- **HA account off = Discord off.** When the Home Assistant user of the linked person is disabled
  or deleted, every button, `/ha` and control action of that Discord account is refused. One switch
  in Home Assistant (Settings → People → the person → *Allow login* off) takes away both.
- **Rights for a person:** see [below](#rights-for-a-home-assistant-person).
- **Test as** shows the linked person, whether they are home and whether unlocking is blocked
  right now (and why).

One person can have more than one Discord account linked; a Discord account links to one person.

### Asking for a link with `/link`

With `/ha` turned on, Discord users can type `/link`. Home Assistant shows a notification, and the
request appears at the top of **Discord users and HA people**, with the person whose name matches
best already chosen. Click **Link** (and save) or **Reject**. `/link` only asks; nothing is linked
until an admin does it. Open requests are kept until Home Assistant restarts (at most 20).

The card also suggests links for Discord users the panel already knows (admins and users with
rights) whose name matches a person, for example "Link sam to Sam?".

## Rights for a Home Assistant person

Under **Roles and users**, choose a person and click **Add HA person**. Give them buttons and
entities like a role. These rights count for every Discord account
[linked](#link-discord-users-to-ha-people) to that person, so a second account (or a new one) needs
no extra work. Without a link they do nothing.

## Role permissions for entities

See [5. Control, Setting permissions](05-control.md#setting-permissions).

## Table: everything at a glance

Click **Table** at the top of **Roles** to see all roles side by side: one column per role, one
row per button and per entity (grouped by area). Tick a box to allow that one button or entity
for that role. A greyed-out tick shows where a right comes from ("via area", "via type", a
pattern such as `pb_*`, or "all"); change that in the role itself. Locks and covers are shown in
orange. Search by name or narrow the table to one area; click a role name to open that role.
The panel remembers which view you used last.

## Test as: check what someone may do

Not sure what a person may do? Under **Test as**, type their Discord user ID and click **Test**.
Discord Plus looks up their roles on the servers the bot is in and shows:

- their roles (the ones with rights are highlighted);
- the buttons they may press and the entities they may control;
- "Admin: may press every button…" for an admin, or "This person may do nothing.";
- the linked HA person, whether they are home, and whether **Only at home** blocks unlocking now.

It uses the same check as a real click or `/ha`, with the settings on the page, **including
changes you have not saved yet**. Change a role and the answer updates by itself, so you can try a
setting before you save it. Role changes in Discord show up within a minute.

## What happens when someone is not allowed?

- On a button: only that person sees "⛔ No access to this button. Your Discord ID is …". No event reaches HA. The HA log
  (Settings → System → Logs) shows a warning with name, ID and roles.
- On `/ha`: "⛔ No access to …", and the entity is not in the suggestions.

Handy: let someone press a button, then they can send you their ID.

## Security in short

- Buttons cannot be forged: Discord only sends clicks on buttons the bot itself sent.
- Roles come straight from Discord with every click; nobody can give themselves a role without
  having the permission to do so on your server.
- Whoever may hand out roles on your Discord server therefore indirectly decides who may do
  things in HA. Only give the "Manage Roles" permission to people you trust.
