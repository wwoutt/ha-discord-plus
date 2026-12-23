# 7. Troubleshooting, replacing the token, removing

## First: check the log

Settings → System → **Logs**, search for `discord_plus`. For more detail:

```yaml
# configuration.yaml
logger:
  logs:
    custom_components.discord_plus: debug
```

Restart HA afterwards. Turn it back off later: debug logging is noisy.

## When adding the integration

| Message | Solution |
|---|---|
| **Invalid bot token** | Token copied wrongly or reset in the meantime. Create a new token (Developer Portal → Bot → Reset Token). |
| **Discord bot … is public** (Settings → Repairs) | Turn off Public Bot in the Developer Portal; see [Security → Public bot](../SECURITY.md#public-bot). |
| **Cannot reach Discord** | HA has no internet, or Discord has an outage. Try again later. |
| **No token found** | You left the token empty, but there is no official Discord integration to take it from. Enter the token. |
| **Enter at least one numeric Discord user ID** | Admins needs an ID (digits only), not a name. See [Copying Discord IDs](01-installation.md#copying-discord-ids). |
| **Already configured** | There can only be one Discord Plus. |

## Messages

| Problem | Cause and solution |
|---|---|
| Notification **"Discord Plus: old Discord integration still active"** | The official Discord integration still exists. Remove it and reload Discord Plus ([Migrate, step 4](02-migration.md#step-4-remove-the-old-integration)). |
| `notify.<name>` does not exist | Same cause as above, or Discord Plus is not loaded. Check Devices & services. |
| "Sending to Discord failed: 403 … Missing Access / Missing Permissions" | The bot may not post in that channel (or no attachments/embeds). Give the bot the [needed permissions](06-reference.md#what-the-bot-needs-from-discord) in that channel. |
| Log: "Channel/user not found" | Wrong ID, or the bot is not in that server. Copy the ID again. |
| Image missing, log: "Path not allowed" | Add the folder to `allowlist_external_dirs` ([explanation](03-messages-and-buttons.md#images-and-attachments)). |
| Attachment missing, log: "URL not allowed" or "Attachment too large" | Add the URL to `allowlist_external_urls`; max. 8 MB. |
| DM does not arrive | The recipient must share a server with the bot and allow DMs from server members. |
| "Invalid buttons" | See the button fields in the [reference](06-reference.md#button). Often: `custom_id` and `entity_id` together, or an action that does not fit the domain. |

## Clicks and control

| Problem | Cause and solution |
|---|---|
| "⛔ No access …" | That person is not an admin and has no role with permission for that button or entity. Set it up in the [panel](04-permissions.md). The ID is in the message. |
| Discord says **"This interaction failed"** | Discord Plus is not running (HA restarting, integration disabled or removed) or did not answer within 3 seconds. Check that Discord Plus is loaded. |
| The click works, but my automation does not start | Check the `custom_id` in your trigger (case sensitive). Listen to `discord_plus_klik` in Developer tools → Events to see what comes in. |
| "⚠️ Failed: …" after a control action | HA could not run the action, for example because the device is unreachable. The rest of the message says why. |
| The control panel is out of date | Click 🔄 Refresh. The panel only updates after a click. |
| A role does not see an entity in `/ha` | Check that role's card in the panel (Control entities). Locks and covers only count through domain, area or label with "Also sensitive domains". |

## `/ha`

| Problem | Solution |
|---|---|
| `/ha` does not show up | 1. Is it enabled (panel → Slash command /ha)? 2. Refresh Discord (Ctrl+R). 3. Log: "Cannot set up /ha on server …" means the bot must be re-invited with the `applications.commands` scope ([how](01-installation.md#step-2-add-the-bot-to-your-server)); reload Discord Plus afterwards. |
| `/ha` is missing on a new server | Reload Discord Plus. |
| "⛔ /ha is disabled in Home Assistant." | Enable it in the panel, or remove the command by enabling and disabling it once more. |
| `/ha` is still there after removing Discord Plus | See [Removing Discord Plus](#removing-discord-plus). |
| `/link` does not show up | It comes and goes together with `/ha`: turn on `/ha` in the panel. |
| A `/link` request is gone | Requests are kept until Home Assistant restarts. Ask the person to type `/link` again. |

## Polls, layouts, threads and boards

| Problem | Solution |
|---|---|
| A vote gives no event | Only people with permission for the poll's `custom_id` count. Check the log for "poll vote ignored", and check the `custom_id` in the panel (the poll's question shows as its label). |
| "Could not add the thread/reaction/pin" in the log | The bot lacks that permission in the channel (see [What the bot needs](06-reference.md#what-the-bot-needs-from-discord)). The message itself was sent. |
| "Invalid layout: No attachment named …" | An `images` or `thumbnail` name must be the file name of an attachment of the same message, or a web address. |
| "Invalid layout: … at most 40 parts" | Every block, button, row and text counts. Split it over two messages. |
| "Could not make the chart" | The recorder must run and the entities must have number states in that period. |
| "Could not make the spoken text" | Check the `engine` (a `tts.*` entity) and `language`. |
| A control panel does not follow changes | Only the 50 newest panels follow; others update on 🔄. `live: false` turns it off on purpose. |
| A status board does not change | It renders at most every 10 seconds and only when its entities change. A template error is in the log. |

## DMs, reactions, commands and ask

| Problem | Solution |
|---|---|
| A DM to the bot does nothing | The sender needs the right `dm` (panel → Buttons in messages → "Direct messages to the bot"). Admins always have it. DMs from people without rights are ignored without a reply. |
| Assist does not answer in a DM | Switch on **Assist in direct messages**, link the Discord user to a person **with an HA user**, and give the right `assist`. |
| A reaction gives no event | Only messages sent with `reaction_id` count (the 500 newest), and only for people with rights for that `reaction_id`. |
| An own command does not show up | Same as `/ha`: the bot needs the `applications.commands` scope. New server? Reload Discord Plus. Check the log for "Cannot set up /ha". |
| An own command says "No access" | Give the right `cmd:<name>` (it shows as `/name` in the panel). |
| `ask` returns `answered: false` | Nobody with rights clicked before the timeout. Clicks of people without rights do not count. |
| "The PIN is locked" | After 3 wrong PINs, wait 5 minutes. An admin can set a new PIN in the panel. |
| "No other admin could be asked" | A second admin is needed: someone else in the admin list who allows DMs from the bot. |

## Limits, entities and the panel tools

| Problem | Solution |
|---|---|
| A role with limits can do nothing | Check the time zone of HA, the days and the end date. A rule limited to channels never works in a DM or in another channel. The badge **Expired** shows when the end date passed. |
| "Too many actions at once" | One person did more than 20 things in 30 seconds. Wait half a minute. |
| Repair "cannot set up slash commands" | Add the bot again with an invite link with `bot` and `applications.commands`, then reload. |
| Repair "Discord status of people needs intents" | Switch on Presence Intent and Server Members Intent in the Developer Portal, then switch the option on again. |
| The voice sensor shows IDs instead of names | The names come in when people join or leave a voice channel. |
| The calendar is empty | Only scheduled events of servers the bot is in count; it reads them every 15 minutes. |
| Import says "not a settings file" | Only files exported from this panel can be imported. |

## Links and phones

| Problem | Solution |
|---|---|
| "⛔ The Home Assistant account of Sam is disabled …" | The HA user of the linked person is disabled or deleted (Settings → People). Turn it back on, or remove the link. |
| No notification on the phone | The phone must have the Home Assistant app and show up as `notify.mobile_app_…`. Test it with a normal notification first. Notifications with buttons need the app to be allowed to show them. |
| "⌛ No answer on the phone in time." | Tap **Allow** within a minute. Silent or blocked notifications count as no answer. |
| A link rule blocks while the person is home | Check the person's state in Home Assistant: it must be `home`. A person in zone "Home" is `home`; other zones use their name. |

## The sidebar panel

| Problem | Solution |
|---|---|
| I do not see **Discord Plus** in the sidebar | Only HA administrators see it. Refresh the page after installing. Hidden? Profile → Change sidebar. |
| The panel still looks like the old version after an update | Your browser still has the old panel in memory. The panel normally reloads itself once (from 1.12.0); otherwise press **Ctrl+Shift+R** (Mac: Cmd+Shift+R) on the panel. In the Home Assistant app: Settings → Companion app → Debugging → **Reset frontend cache**, then reopen the app. |
| "Could not load the roles from Discord" | Discord temporarily unreachable. Refresh after a minute. Existing rules keep working. |
| "not found in Discord (anymore)" next to a role | The role was deleted in Discord. Remove the rule. |
| My button is not in the list | Buttons only show up after Discord Plus has sent them once. Use **All buttons** or a pattern until then. |

## Replacing the bot token

After **Reset Token** in the Developer Portal (for example because it leaked) the old token stops
working.

1. Devices & services → **Discord Plus** → ⋮ → **Reload**.
2. HA sees that the token no longer works and shows **Reauthenticate** (under Devices & services
   or as a notification). Click it.
3. Paste the new token and confirm.

Admins, permissions, `/ha` and the notify action stay as they were.

## Updating

With HACS: a new version shows up as an update (Settings → Updates, or in HACS). Install it and
restart HA. Manually: replace the folder `custom_components/discord_plus` and restart.
From version 1.12.0 on, the Discord Plus panel notices the new version by itself and reloads the
page once. Only if it still shows **New version installed: press Ctrl+Shift+R** in the status bar,
press **Ctrl+Shift+R** (Mac: Cmd+Shift+R). Coming from an older version? Then press it once
yourself after this update.

## Removing Discord Plus

1. **Using `/ha`?** Turn it off first: panel → Slash command /ha → untick → Save. Otherwise `/ha` stays
   in Discord without anything answering it.
2. Devices & services → **Discord Plus** → ⋮ → **Delete**.
3. HACS → Discord Plus → ⋮ → **Remove**, and restart HA. (Manually: delete the folder
   `custom_components/discord_plus` and restart.)
4. Optionally in Discord: remove the bot from your server, and in the Developer Portal reset the
   token or delete the application.

Forgot to turn off `/ha`? Temporarily install Discord Plus again (with the same bot token) and
turn `/ha` on and off.
