# Changelog

All notable changes to Discord Plus. Versions follow [semantic versioning](https://semver.org/):
`MAJOR.MINOR.PATCH`, where a new feature raises MINOR and a fix raises PATCH. Every version here
is published as a GitHub release, which is what HACS shows as the version number.

## 1.16.1 - 2026-12-23

### Fixed
- **Security:** the pop-up that asks a PIN or an alarm code was handled as a normal form. The
  action never ran, and for admins the PIN and the alarm code ended up in the event
  `discord_plus_klik` and in the history of `event.discord_activity`. The pop-up now goes to the
  PIN and code check again (broken since 1.15.0). If you used it, change the PINs in the panel and
  the alarm codes that were typed in Discord.
- DM texts, form answers, files, attachments and command options of `event.discord_activity` are
  no longer saved in the history database (readable by every HA user).
- The rate limit fires `discord_plus_denied` once per 30 seconds per person, not for every extra
  try, so a spammer cannot push older entries out of the activity log.
- The repair message about the presence intents disappears once Discord accepts them.
- Timers of `delete_after` that already ran are not kept until the next reconnect.

### Removed
- Unused constant `ATTR_DISABLE_AFTER`.

## 1.16.0 - 2026-12-23

### Added
- **Limits on rights**: per role, user or person a time window, days, an end date (temporary
  access) and channels. Outside them there are no rights at all; admins are never limited.
- **Event `discord_plus_denied`** for every refused attempt, and a **rate limit** (20 inputs per
  30 seconds per person).
- **Panel**: tabs, an activity log (newest 100), a safety checklist (Public Bot, 2FA, verification
  level, @everyone, all buttons, sensitive rights, Assist, PIN), search in the role list, change
  several roles at once, copy rights from another role, export and import of all settings, and a
  message builder with YAML and "send test".
- **Entities on a Discord Plus device**: connected, latency, a calendar with the scheduled Discord
  events, and per Discord server (its own device) a sensor with who is in voice.
- **Discord status of linked people** as sensors (option, needs privileged intents; switches
  itself off with a repair message when Discord refuses them).
- **Device triggers**: button/menu/form, poll vote, DM, reaction, own command, refused attempt.
- **`discord_plus.set_status`** (bot status, kept over a restart) and **`discord_plus.send_summary`**
  (summary of the activity log by DM to the admins).
- **Blueprints**: doorbell with photo and Open button, appliance done, alarm triggered, daily summary.
- **Reconfigure** to change the notify name, and a **language** setting for public bot texts.
- **Repair message** when slash commands cannot be registered (missing `applications.commands`).
- **`show_choice`**: "✔ Sam chose Open" under the message.
- **GitHub checks**: hassfest, HACS validation and the tests with a coverage report.
- Chapter [12. Limits, safety, HA entities and panel tools](docs/12-safety-ha-and-panel.md).

### Changed
- `delete_after` survives a restart of Home Assistant.
- Open `/link` requests survive a restart.
- The bot also asks Discord for the voice-state intent (not privileged).

## 1.15.0 - 2026-12-23

### Added
- **Event entity "Discord activity"**: every allowed input from Discord (button, menu, form,
  control, poll vote, message, reaction, command) as an event entity.
- **Direct messages to the bot** fire `discord_plus_message` (right `dm`).
- **Assist by DM** (off by default): linked users with the right `assist` talk to the Home
  Assistant voice assistant as their own HA user.
- **Reactions as input**: `reaction_id` on a message; reactions fire `discord_plus_reaction`.
- **`discord_plus.ask`**: send a question with buttons or a menu and get the first allowed answer
  back as the response.
- **Buttons that expire or work once** (`expires`, `once`) and a **cooldown** per button and user.
- **Select menus of users, roles, channels** (`type`), and **forms with a menu or a file upload**.
- **Own slash commands** (`discord_plus.set_commands`, event `discord_plus_command`, right
  `cmd:<name>`) and the message menu **Send to Home Assistant** (right `send_to_ha`).
- **More to control**: climate, water_heater, vacuum, lawn_mower, alarm_control_panel (code in a
  pop-up), valve, humidifier, siren, timer, counter, input_select/select, input_number/number and
  camera snapshots; light brightness and colour temperature, media volume/next/previous/source,
  cover position and tilt. Value actions such as `hvac_mode=heat` only take values the entity offers.
- **Richer status**: temperatures, position, brightness, what is playing, timer end, battery and
  "changed … ago".
- **`/ha`**: `area` option, a private control panel without an entity, favourites (⭐), and
  action suggestions for the chosen entity.
- **PIN** and **a second admin approves**, per link, for risky actions.
- Chapter [11. More input, and more to control](docs/11-input-and-more-control.md).

### Changed
- The `action` option of `/ha` now uses suggestions instead of a fixed list (Discord allows at most
  25 fixed choices). The `entity` option is optional.
- Disarming an alarm and opening or closing a valve ask "are you sure?" first; alarms, valves and
  cameras count as sensitive.
- The bot asks Discord for the DM and reaction intents (not privileged: nothing to turn on).

## 1.14.0 - 2026-12-23

### Added
- **Link buttons** (`url`): a button that opens a website. **Rows**: `row` puts a button on row
  0 to 4.
- **Polls** (`poll`): a Discord poll whose votes fire `discord_plus_poll_vote`, only for people
  with permission for its `custom_id`. `edit_message` with `end_poll` closes it.
- **Layouts** (`layout`): Discord's newer message blocks: text, separators, image galleries,
  sections with a button or picture, and coloured containers. Buttons and menus in them work like
  any other.
- **Status boards** (`discord_plus.set_status_board`, `remove_status_board`): one message that
  Home Assistant keeps up to date with a template, also after a restart.
- **Live control panels**: a panel follows changes made outside Discord (`live`, on by default).
- **Attachments made by Home Assistant**: `camera` (snapshots), `chart` (a line chart of the
  history), `tts` (spoken text as audio) and files from "My media" (`media-source://`).
- `silent`, `reply_to`, `thread_name`, `mentions` (only those named are pinged; `person.x` works),
  `reactions`, `pin` and `embeds` (up to 10) for `send_message` and `notify`.
- Embed `timestamp`.
- `edit_message`: `append`, `pin`, `reactions`, `layout` and `end_poll`.
- Chapter [10. Polls, layouts and status boards](docs/10-polls-layouts-boards.md) and seven new
  examples (58 to 64).

### Changed
- `message` of `send_message` may stay empty when there is an embed, layout, poll or attachment.
- Messages to the same channel are sent in the order the actions ran.
- The bot asks Discord for the poll intents (not privileged: nothing to turn on).

## 1.13.0 - 2026-12-23

### Added
- **Rules per link for unlocking and covers** (panel: under each link): only while someone is
  home, not while the person is in certain zones, and quiet hours, next to "only at home".
- **Confirm on phone:** after "yes" in Discord, the phone of the linked person (Home Assistant
  app) asks Allow or Refuse. Without Allow within a minute nothing happens.
- **HA account off = Discord off:** when the Home Assistant user of a linked person is disabled or
  deleted, every click, `/ha` and control action of that Discord account is refused.
- **Rights for a Home Assistant person** (**Add HA person** under Roles and users): they count
  for every Discord account linked to that person.
- **`/link`:** Discord users ask to be linked; Home Assistant shows a notification and the panel
  lists the request with the best matching person. The panel also suggests links by name.
- **A private message that cannot be delivered** to `person.x` goes to the phone set for that
  link (`notify` and `send_message`).
- **Sensor per linked person:** "Last Discord action Sam", with what was done as attributes.
- **Notify targets:** Devices & services → Discord Plus → **Add notify target** gives a
  `notify.*` entity for one channel, user or person (works with `notify.send_message`).
- **Diagnostics** without token, IDs or names.
- Four examples with people (54 to 57).

### Changed
- `/ha` and `/link` are turned on and off together.
- Test as shows why unlocking is blocked right now, and whether the phone must confirm.

## 1.12.1 - 2026-12-23

### Fixed
- Home Assistant no longer logs `Guilds intent seems to be disabled. This may cause state related
  issues.` at every start. The bot now asks Discord for the Guilds intent, which is not a
  privileged intent: there is nothing to turn on in the Developer Portal. Channels are now cached,
  so sending a message no longer needs an extra lookup of the channel first.

## 1.12.0 - 2026-12-08

### Added
- **The panel reloads itself after an update.** An open browser tab or the Home Assistant app
  kept running the old panel until you pressed Ctrl+Shift+R. The panel now compares its own
  version with the installed one and reloads the page once when they differ. If it is still old
  after that (browser cache), the status bar says "New version installed: press Ctrl+Shift+R".
  Coming from an older version, press Ctrl+Shift+R once yourself after this update.
- **Rights for single Discord users.** Next to roles you can now add one Discord user (**Add
  user**, by user ID) and give them buttons and entities, just like a role. Rights of a user and
  their roles add up. A user's rights only work for that account and cannot be handed out like a
  role, so they are the safer way to give someone a lock or cover. Users show up in the list, the
  table, the counters and **Test as**.
- **Link Discord users to Home Assistant people** (panel: **Discord users and HA people**). A link
  gives no rights, but:
  - the logbook shows the person, and actions run as that person's HA user;
  - the event `discord_plus_klik` gets `person`;
  - `person.sam` works as a target of `notify`, `send_message` and `send_control_panel`: a DM to
    the Discord users linked to that person;
  - **Only at home** per link: unlocking and moving covers only while that person is home;
  - **Test as** shows the person and whether they are home.

### Changed
- The same channel or user given twice as a target gets the message once.

## 1.11.0 - 2026-12-08

### Added
- **Status bar and counters** at the top of the Discord Plus panel: connected or not (and as which
  bot), Public Bot on or off, `/ha` on or off, how many roles may control locks or covers, and
  counters for admins, roles, known buttons and entities your roles may control.
- **Locks/covers** label on a role that reaches locks or covers.
- **Per role** view: your roles in a list on the left, the rights of the chosen role on the
  right (below each other on a phone). Replaces the fold-out role cards.
- **Table** view: all roles side by side, one row per button and entity, grouped by area. Tick
  to allow; greyed-out ticks show where a right comes from (area, type, label, pattern). Search
  and area filter; the panel remembers the view.
- **Quick start** on a role: add lights and scenes, media players, everything except locks
  and covers, or all buttons in one click.
- **Test as**: type a Discord user ID and see their roles, the buttons they may press and the
  entities they may control, with the same check as a real click. Unsaved changes on the page
  are included, so you can try a setting before saving it.

## 1.10.0 - 2026-12-08

### Added
- **"Are you sure?" for locks and covers.** Unlocking a lock and opening, closing or toggling a
  cover first ask the person privately, with the buttons **Unlock** (or Open, …) and **Cancel**.
  Works for control buttons, the control panel and `/ha`. The question is valid for one minute and
  rights are checked again on "yes". Locking and stopping a cover still happen at once.
- **Select menus**: `select` in `send_message` and notify, a drop-down menu with up to 25 options.
  A choice fires `discord_plus_klik` with `value` and `values`; only real options of that menu are
  passed on.
- **Pop-up forms**: a button with `form` opens a window with up to 5 text fields. The event comes
  when the form is sent, with the answers in `fields`.
- **`discord_plus.edit_message`**: change the text, embed, buttons or menu of a sent message, or
  grey out its buttons with `disable_buttons` ("first click wins").
- **`discord_plus.delete_message`**, and **`delete_after`** in `send_message` and notify for
  messages that delete themselves.
- Nine new examples (45 to 53) in the cookbook.
- **19 more languages** (AI translated, review welcome): Spanish (Latin America), Swedish, Danish,
  Norwegian, Finnish, Czech, Hungarian, Romanian, Bulgarian, Croatian, Lithuanian, Greek, Turkish,
  Ukrainian, Chinese (Traditional), Vietnamese, Thai, Hindi and Indonesian. Every language that both
  Home Assistant and Discord offer is now included (31 in all).

### Changed
- The translation check accepts Devanagari and Thai in `/ha` option names, as Discord does.
- The event `discord_plus_klik` now always has `value`, `values` and `fields` (empty for a normal
  button).
- Every `custom_id` that starts with `dp:` is handled as a control click; an unknown one gets
  "no access" instead of being treated as a normal button.

## 1.9.0 - 2026-12-08

### Added
- **[SECURITY.md](SECURITY.md)**: the risks of controlling your home from Discord and the safe
  settings, linked from the README and the docs. Also explains how to report a vulnerability
  privately.
- Warning under **Settings → Repairs** while **Public Bot** is on in the Discord Developer Portal,
  because then anyone can add your bot to their own server. It disappears after you turn it off
  and reload Discord Plus.

### Security
- The log no longer shows the part of a URL after `?` (or a user name and password in it) when a
  download is refused or fails, because that part often holds a key or token.

### Docs
- Installation: turn off Public Bot (with the Install Link step Discord needs first), and do not
  give the bot Administrator, Manage Roles or Mention Everyone.
- Security notes in the permissions and control chapters and a troubleshooting row for the new
  warning.

## 1.8.1 - 2026-12-08

### Fixed
- When Discord rejects the bot token while Home Assistant is running (for example after
  **Reset Token**), Discord Plus now asks for a new token under **Settings → Devices & services**
  instead of silently staying offline until a restart.
- `notify` with one image or URL as plain text (not a list) sends that file instead of
  splitting it into letters.
- A wrong `embed` (a field without `value`, a footer as text, a colour as text) gives a clear
  error instead of a crash. A colour may now also be a hex colour such as `"#1ABC9C"`.
- A click on a **Status** control button no longer fires a `discord_plus_klik` event, same as
  `/ha` with action status.
- The list of known buttons in the panel keeps only the 100 most recently sent buttons, so it
  no longer grows forever.
- Downloaded attachments without a file name in the URL are called `attachment`.

### Docs
- The `script.discord_ask` example uses fixed button IDs `ask_0`, `ask_1`, … so it no longer
  fills the panel with a new button for every question.

## 1.8.0 - 2026-12-07

### Changed
- The Discord Plus sidebar panel is one simple page instead of three tabs: admins at the top,
  one card per Discord role with both its buttons and its entities, and the `/ha` switch.
- Admins are added one at a time and shown with their Discord name, so a wrong ID stands out.
- New option per role: **All buttons, including future ones**. Patterns moved under
  **Advanced**.
- Entity types show their Home Assistant name (Light, Switch, …) instead of the domain.
- Save and Undo appear in a bar at the bottom as soon as something changes.

## 1.7.0 - 2026-12-07

### Added
- Ten more languages: German, Spanish, French, Italian, Portuguese (Brazil), Polish, Russian,
  Chinese (Simplified), Japanese and Korean. They were machine translated (AI); corrections from
  native speakers are welcome, see
  [CONTRIBUTING.md](https://github.com/wwoutt/ha-discord-plus/blob/main/CONTRIBUTING.md#translating-discord-plus).
- `/ha` option names and descriptions in all these languages.

## 1.6.0 - 2026-12-07

### Added
- Discord Plus is translatable: English is the default, Dutch is included. One file per language
  in `custom_components/discord_plus/translations/`.
- Private replies in Discord follow each person's Discord language; public texts follow the Home
  Assistant language.
- Translation guide, issue form and an automatic check for translation files.

### Changed
- README and documentation are in English.

## 1.5.0 - 2026-12-07

### Added
- Control Home Assistant entities from Discord per Discord role: control buttons, a self-updating
  control panel message (`discord_plus.send_control_panel`) and the `/ha` slash command.
- Entities tab in the sidebar panel: allow entities per role by domain, area, label or one by one.
- Full documentation in `docs/`.

## 1.4.0 - 2026-12-07

### Added
- Button permissions per Discord role, set in the new **Discord Plus** sidebar panel.
- Discord Plus logo.

## 1.3.1 - 2026-12-07

### Fixed
- Translation error `UNCLOSED_TAG` in the config flow labels.

## 1.3.0 - 2026-12-07

### Added
- Ask for a new bot token when the saved one stops working (reauth).

## 1.2.0 - 2026-12-07

### Added
- First public version: replaces the official Discord integration (`notify` with images, URLs and
  embeds) and adds real Discord buttons that fire the `discord_plus_klik` event.
