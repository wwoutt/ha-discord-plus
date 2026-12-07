# 4. Permissions: admins and roles

By default only **admins** can do anything. Others get permissions through their **Discord role**.
Everything except the admins is configured in the sidebar panel **Discord Plus**.

## The sidebar panel

In HA, click **Discord Plus** (shield icon) on the left. Only HA administrators see this panel.
It has three tabs:

| Tab | What |
|---|---|
| **Buttons** | Which role may press which button (`custom_id`) |
| **Entities** | Which role may control which HA entities (see [5. Control](05-control.md)) |
| **Settings** | Admins and the slash command `/ha` |

After changing something click **Save**. It applies right away, without a restart. Changes in all
three tabs are saved together.

## Admins

Admins are Discord **users** (by ID) who:
- may press **every** button, also in direct messages;
- may control **every** supported entity, including locks and covers.

You set them on the **Settings** tab, or on the integration (Devices & services → Discord Plus →
**Configure**). At least one admin is required. Separate several IDs with commas.

Administrators of your Discord server are not automatically admins in Discord Plus, and neither
are HA administrators. Only the IDs in this list count.

## Role permissions for buttons

**Buttons** tab:

1. Below the table, pick a role under **Choose a role…** and click **Add role**. The list shows
   the roles of all servers the bot is in. Roles of bots and integrations are not listed.
2. Tick per button whether that role may use it. The columns are all buttons Discord Plus has
   ever sent. A new button only shows up here after it has been sent once.
3. Or use **Extra patterns** to allow a whole group at once:
   - `laundry_*` = all buttons starting with `laundry_` (also future ones);
   - `?` = exactly one character;
   - several patterns: comma separated.
   Buttons already allowed through a pattern are shown ticked in grey.
4. **Save.**

Someone may use a button if they are an admin **or** have at least one role that may use it.
Role deleted in Discord? Then you see "not found in Discord (anymore)" and you can remove the rule.

You create and hand out **roles** in Discord itself: Server Settings → Roles. For example a role
"Housemates" that you give to your housemates.

## Role permissions for entities

See [5. Control, Setting permissions](05-control.md#setting-permissions).

## What happens when someone is not allowed?

- On a button: only that person sees "⛔ Geen toegang tot deze knop. Jouw Discord-ID is …"
  ("No access to this button. Your Discord ID is …"). No event reaches HA. The HA log
  (Settings → System → Logs) shows a warning with name, ID and roles.
- On `/ha`: "⛔ Geen toegang" ("no access"), and the entity is not in the suggestions.

Handy: let someone press a button, then they can send you their ID.

## Security in short

- Buttons cannot be forged: Discord only sends clicks on buttons the bot itself sent.
- Roles come straight from Discord with every click; nobody can give themselves a role without
  having the permission to do so on your server.
- Whoever may hand out roles on your Discord server therefore indirectly decides who may do
  things in HA. Only give the "Manage Roles" permission to people you trust.
