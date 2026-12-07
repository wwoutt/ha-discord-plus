# 8. Languages and translating

Discord Plus ships in **English** (default) and **Dutch**. Every language is one file:
`custom_components/discord_plus/translations/<language>.json`.

## Which language is shown where?

| What | Language |
|---|---|
| Home Assistant screens (adding the integration, options, actions, errors) | The language of the Home Assistant user |
| Sidebar panel **Discord Plus** | The language of the Home Assistant user |
| Private replies in Discord (button confirmation, "No access", `/ha` answers) | The Discord language of the person who clicked or typed, if Discord Plus has it; otherwise the Home Assistant language |
| `/ha` command, its options and actions | Each person's Discord language (Discord shows the right one) |
| Control panel message, logbook entries, the migration notification | The Home Assistant language (Settings → System → General) |

A language Discord Plus does not have falls back to English. A text missing in a translation is
also shown in English.

Things that never change with the language: the event name `discord_plus_klik`, its fields, the
`custom_id` of buttons, action names like `toggle`, and the `entity`/`action` option values of
`/ha`. Your automations keep working whatever the language.

Log messages are in English, as is usual in Home Assistant.

## Adding your language

One file, no programming. Short version:

1. Copy `en.json` to `<your language code>.json` (for example `de.json`, `pt-BR.json`).
2. Translate the texts on the right of each colon; keep keys and placeholders like `{label}`.
3. Send it as a pull request on GitHub, or attach it to a
   [translation issue](https://github.com/wwoutt/ha-discord-plus/issues/new?template=translation.yml).

The full guide, with the rules and a way to do it entirely on the GitHub website, is in
[CONTRIBUTING.md](../CONTRIBUTING.md#translating-discord-plus).

After a new language is added and you update Discord Plus, restart Home Assistant. `/ha` gets the
new language the next time Discord Plus connects.
