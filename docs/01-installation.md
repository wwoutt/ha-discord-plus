# 1. Install from scratch

This chapter is for people who do not have a Discord integration in Home Assistant yet. Already
using the official Discord integration? Go to [2. Migrate](02-migration.md).

**You need:**
- Home Assistant **2026.11 or newer**;
- [HACS](https://hacs.xyz) (recommended) or access to the `/config` folder of HA;
- a Discord server where you have the "Manage Server" permission.

Time: about 15 minutes.

---

## Step 1. Create a Discord bot

1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) and log in.
2. Click **New Application**, give it a name (for example "Home") and confirm.
   You will see this name and icon in Discord later.
3. Open the **Bot** tab on the left.
   - Click **Reset Token**, confirm, and **copy the token**. You only see it once. Keep it
     somewhere safe for a moment; you need it in step 4.
   - Under **Privileged Gateway Intents** you do **not** need to enable anything. Discord Plus
     does not need them. Only the optional "Discord status of linked people" needs **Presence
     Intent** and **Server Members Intent** ([12](12-safety-ha-and-panel.md#discord-status-of-people)).
   - Turn **Public Bot** off, so only you can add the bot to a server. Discord only allows that
     once **Installation → Install Link** is set to **None**. While Public Bot is on, Home Assistant
     shows a warning under **Settings → Repairs** ([why](../SECURITY.md#public-bot)).

> **The bot token is a password.** Never put it in a chat, screenshot, forum or Git repository.
> Leaked? Click **Reset Token** again and follow [Replacing the bot token](07-troubleshooting.md#replacing-the-bot-token).

## Step 2. Add the bot to your server

1. In the Developer Portal open the **OAuth2** tab → **URL Generator**.
2. Under **Scopes** tick:
   - `bot`
   - `applications.commands` (needed for `/ha`)
3. Under **Bot Permissions** tick:
   - View Channels
   - Send Messages
   - Embed Links
   - Attach Files
   - Read Message History
   Do **not** tick **Administrator**, **Manage Roles** or **Mention Everyone**; Discord Plus does not
   need them ([why](../SECURITY.md#who-may-hand-out-roles-may-control-your-home)).
4. Copy the URL at the bottom, open it in your browser, pick your server and click **Authorize**.

The bot is now in the member list of your server (offline). It comes online once Discord Plus runs.

Want the bot to write in one channel only? Do not give it permissions at server level, but only
in that channel (channel settings → Permissions → add the bot's role).

## Copying Discord IDs

Discord Plus works with IDs: long numbers like `123456789012345678`. To copy them:

1. Discord → **User Settings** (gear) → **Advanced** → turn on **Developer Mode**.
2. Then:
   - **your own ID**: right-click your name (or avatar) → **Copy User ID**;
   - **channel ID**: right-click the channel → **Copy Channel ID**;
   - a **role ID** is not needed; you pick roles by name in the sidebar panel.

On a phone: long-press instead of right-click.

## Step 3. Install Discord Plus

**With HACS (recommended):**
1. HACS → ⋮ (top right) → **Custom repositories**.
2. Repository: `https://github.com/wwoutt/ha-discord-plus`, type **Integration** → **Add**.
3. Search for **Discord Plus** in HACS and click **Download**.
4. Restart Home Assistant (Settings → System → ⏻ → Restart).

**Manually:**
1. Download the repository (Code → Download ZIP) and unpack it.
2. Copy the folder `custom_components/discord_plus` to `/config/custom_components/discord_plus`
   (create `custom_components` if it does not exist yet).
3. Restart Home Assistant.

## Step 4. Add the integration

1. Settings → **Devices & services** → **Add integration** → search for **Discord Plus**.
2. Fill in:

   | Field | What |
   |---|---|
   | **Admins** | Your Discord user ID. Several? Comma separated: `111..., 222...`. Admins may use every button and control everything. |
   | **Notify service name** | For example `Discord`. Becomes the action `notify.discord` (lower case, spaces become `_`). |
   | **Bot token** | The token from step 1. |

3. **Submit.** Discord Plus tests the token. If it fails, see [Troubleshooting](07-troubleshooting.md).

The bot now comes online in Discord, and **Discord Plus** appears in the HA sidebar
(HA administrators only).

## Step 5. Test

1. Developer tools → **Actions**, pick **Discord Plus: Send message with buttons**, switch to YAML
   mode and paste (with your channel ID):

   ```yaml
   action: discord_plus.send_message
   data:
     channel_id: "123456789012345678"
     message: "Test from Home Assistant"
     buttons:
       - label: "Press me"
         custom_id: test_button
         style: success
   ```

2. In a second tab open Developer tools → **Events**, enter `discord_plus_klik` under "Listen to
   events" and click **Start listening**.
3. Click **Press me** in Discord. You see "✅ Received: **Press me**" (only visible to
   you), and in HA the event appears with, among others, `custom_id: test_button` and your `user_id`.

Does that work? Then everything is ready. Continue with:
- [3. Messages, buttons and events](03-messages-and-buttons.md): building automations;
- [4. Permissions](04-permissions.md): letting others click;
- [5. Control](05-control.md): controlling lights and more from Discord.
