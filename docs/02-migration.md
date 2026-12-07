# 2. Migrate from the official Discord integration

Using the standard Discord integration of Home Assistant now? You can switch **without changing
your automations**: Discord Plus takes over your bot token and provides the same `notify.<name>`
action with the same fields. After that you can add buttons.

**What stays the same**
- the same bot, so the same name and icon in Discord;
- `notify.<name>` with `message`, `target` (channel or user IDs) and `data` with `images`,
  `urls`, `verify_ssl` and `embed`.

**What you get on top**
- `data.buttons` in the same notify action, the action `discord_plus.send_message`, permissions,
  control and `/ha`.

**Watch out**
- Do you use **notify entities** of the official integration (the action `notify.send_message`
  with an `entity_id`)? Discord Plus does not have those. Change such actions to `notify.<name>`
  with `target`, or to `discord_plus.send_message`.
- Discord Plus needs HA **2026.11 or newer**.

---

## Step 1. Check the name of your notify action

Settings → Devices & services → **Discord** → note the name of the entry.
In your automations the action looks like `notify.discord` or `notify.home_assistant`, for
example. You keep that name.

## Step 2. Install Discord Plus

As in [1. Install, step 3](01-installation.md#step-3-install-discord-plus): with HACS (custom
repository `https://github.com/wwoutt/ha-discord-plus`) or manually, then restart HA.

## Step 3. Add Discord Plus with the token of the old integration

Do this **before** you remove the old integration: only then can Discord Plus take over the token.

1. Settings → Devices & services → **Add integration** → **Discord Plus**.
2. Fill in:
   - **Admins**: your own Discord user ID (see [Copying Discord IDs](01-installation.md#copying-discord-ids));
   - **Notify service name**: already filled in with the name of your old integration. Keep it,
     so the action stays `notify.<same name>`;
   - **Bot token**: **leave empty**. Discord Plus takes over the token of the old integration and
     stores it itself.
3. Submit.

You now get a notification **"Discord Plus: oude Discord-integratie nog actief"** ("old Discord
integration still active"). That is expected: as long as the old integration exists, Discord
Plus leaves the notify action to it, so there are never two actions with the same name.

## Step 4. Remove the old integration

1. Settings → Devices & services → **Discord** → ⋮ → **Delete**.
2. Go to **Discord Plus** → ⋮ → **Reload**.

The notification disappears and `notify.<name>` now comes from Discord Plus. Your existing
automations keep working.

## Step 5. Check

Developer tools → Actions → your notify action, for example:

```yaml
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "Switched to Discord Plus"
```

Does the message arrive? Done.

## Step 6 (optional). Prepare for `/ha`

Want to use the slash command `/ha` later? Your bot was probably invited with only the `bot`
scope. Invite it again with `applications.commands` as well, as in
[1. Install, step 2](01-installation.md#step-2-add-the-bot-to-your-server). You can re-invite it
without removing it first; its roles and permissions stay.

## Adding buttons to existing notifications

An existing notification gets buttons by adding `buttons` under `data`:

```yaml
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "The washing machine is done"
  data:
    buttons:
      - {label: "Remind me in 30 min", custom_id: laundry_remind, style: primary, emoji: "⏰"}
      - {label: "Emptied it", custom_id: laundry_done, style: success, emoji: "✅"}
```

How to react to those buttons is explained in [3. Messages, buttons and events](03-messages-and-buttons.md).

## Going back to the official integration

1. Remove Discord Plus (Devices & services → Discord Plus → ⋮ → Delete).
2. Add the official **Discord** integration again with your bot token.
3. Remove `buttons` from your notify actions: the official integration does not know that field.

Did you enable `/ha`? Turn it off first (see [Removing Discord Plus](07-troubleshooting.md#removing-discord-plus)).
