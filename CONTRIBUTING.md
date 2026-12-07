# Contributing to Discord Plus

Thanks for helping! The easiest and most welcome contribution is a **translation**.
Bug reports and ideas are welcome as [issues](https://github.com/wwoutt/ha-discord-plus/issues).

## Translating Discord Plus

Everything Discord Plus shows lives in **one file per language**:

```
custom_components/discord_plus/translations/<language>.json
```

That file contains:

| Section | Where you see it |
|---|---|
| `title`, `config`, `options`, `services`, `exceptions` | The Home Assistant screens: adding the integration, its options, the actions, error messages |
| `bot_messages` | What the bot says in Discord (private replies, the control panel message, `/ha`) and the logbook |
| `sidebar_panel` | The **Discord Plus** sidebar panel in Home Assistant |

English (`en.json`) is the source and the fallback: a text that is missing in your language is
shown in English.

**Improving an existing language** is just as welcome. Most bundled languages (all except
English and Dutch) were machine translated by AI and have not been checked by a native speaker
yet; see the list in [docs/08-languages.md](docs/08-languages.md). Edit the file the same way
as below and send it in.

**Which language is used where?**
- Home Assistant screens and the sidebar panel: the language of the Home Assistant user.
- Private replies in Discord (button confirmations, `/ha` answers): the Discord language of the
  person, if there is a translation for it; otherwise the Home Assistant language.
- Public texts (control panel message, logbook, notification): the Home Assistant language.
- `/ha`: the names and descriptions are shown in each person's Discord language.

### Option 1: on the GitHub website (no tools needed)

1. Open [`en.json`](custom_components/discord_plus/translations/en.json) and copy all of it
   (the "Copy raw file" button at the top right of the file).
2. Go to the folder
   [`custom_components/discord_plus/translations`](custom_components/discord_plus/translations)
   and click **Add file → Create new file**.
3. Name the file after your language code, e.g. `de.json`, `fr.json`, `pt-BR.json`,
   `zh-Hans.json` (use the code Home Assistant uses for the language).
4. Paste the English file and **translate only the texts on the right of each colon**.
5. Click **Commit changes…** → GitHub creates a copy (fork) for you → **Propose changes** →
   **Create pull request**.
6. An automatic check runs on your pull request. If it reports a problem, it tells you which
   key; fix it in the same pull request.

### Option 2: send the file in an issue

Not comfortable with pull requests? Translate a copy of `en.json` on your computer, save it as
`<language>.json` and open a [translation issue](https://github.com/wwoutt/ha-discord-plus/issues/new?template=translation.yml).
Drag the file into the form (or paste its contents). The maintainer adds it for you.

### Option 3: with git

```bash
git clone https://github.com/<you>/ha-discord-plus
cd ha-discord-plus
cp custom_components/discord_plus/translations/en.json custom_components/discord_plus/translations/de.json
# translate de.json
python3 scripts/check_translations.py
```

Then commit and open a pull request.

### Rules for translators

The check (`scripts/check_translations.py`, also run automatically on every pull request)
enforces these:

- **Translate the values, never the keys.** `"refresh": "Refresh"` becomes
  `"refresh": "Aktualisieren"`, not `"aktualisieren": ...`.
- Keep **every key** of `en.json`, and add none.
- Keep **placeholders** like `{label}`, `{user_id}`, `{entity_id}`, `{error}`, `{n}` exactly as
  they are (you may move them in the sentence).
- Keep emoji (✅ ⛔ ⚠️), `**bold**` and `` `code` `` markers.
- Do not use `<` or `>` in the Home Assistant sections (`config`, `options`, `services`,
  `exceptions`); Home Assistant cannot show them.
- `bot_messages.slash.option_entity` and `option_action` are **Discord option names**: lower case,
  no spaces, at most 32 characters (e.g. `entität` is fine, `Mein Gerät` is not).
- Discord limits: `/ha` descriptions and action names at most 100 characters, button texts at
  most 80.
- Keep technical names as they are: `entity_id`, `custom_id`, `notify`, `/ha`,
  `discord_plus.send_control_panel`, `applications.commands`.

By sending a translation you agree that it is published under the [MIT license](LICENSE) of
this project.

## For the maintainer: adding a translation

**From a pull request:** the "Translations" check must be green. Read the file briefly (no links,
no odd content), then merge. Credit is kept automatically in the git history.

**From an issue:**
1. Download the attached file (or copy the pasted contents) into
   `custom_components/discord_plus/translations/<language>.json`.
2. Run `python3 scripts/check_translations.py` and fix or ask about anything it reports.
3. Commit with credit to the translator, e.g.:
   ```
   Add German translation

   Co-authored-by: Name <id+username@users.noreply.github.com>
   ```
   (The `id+username@users.noreply.github.com` address is on the translator's GitHub profile
   API: `https://api.github.com/users/<username>` → `id`.)
4. Close the issue with a link to the commit.

**After merging:** a new language works after updating Discord Plus and restarting Home
Assistant. `/ha` picks up new languages the next time Discord Plus connects (restart or reload).

**English texts changed or added?** Update `en.json` and `strings.json` (they must stay identical),
then the check lists the keys every other language is missing. Add them there too (in English is
better than nothing, the check only requires the key).

## Code contributions

Run the tests before sending a pull request:

```bash
pip install -r requirements_test.txt
pytest
python3 scripts/check_translations.py
```

Keep user-facing texts in the translation files, not in the code.
