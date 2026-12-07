# Changelog

All notable changes to Discord Plus. Versions follow [semantic versioning](https://semver.org/):
`MAJOR.MINOR.PATCH`, where a new feature raises MINOR and a fix raises PATCH. Every version here
is published as a GitHub release, which is what HACS shows as the version number.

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
