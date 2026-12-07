# Discord Plus — Home Assistant custom integration

Custom integration (domain `discord_plus`) die de officiële HA Discord-integratie
**volledig vervangt** en er **echte Discord-knoppen** aan toevoegt.
Eigenaar is Nederlandstalig: antwoord en UI-teksten in het Nederlands.
Persoonlijke setup (HA-adres, notify-naam, kanalen, automatiseringen) staat in
`CLAUDE.local.md` (niet in git).

## Doel
1. `notify.<naam>` (legacy notify) met exact hetzelfde gedrag als core `discord`:
   `target` (kanaal-ID's, of gebruikers-ID's → DM), `data.images` (paden),
   `data.urls` (download ≤ 8 MB), `data.verify_ssl`, `data.embed`.
   De notify-naam van de bestaande core entry blijft behouden (bestaande automatiseringen
   gebruiken die — NIET breken).
2. Extra: `data.buttons` in dezelfde notify-actie + actie `discord_plus.send_message`
   (geeft `message_id`/`message_ids` terug).
3. Klik op een knop → event **`discord_plus_klik`**
   (`custom_id`, `label`, `user_id`, `user_name`, `channel_id`, `message_id`),
   **alleen** voor Discord-gebruikers-ID's in de allowlist. Anderen krijgen een
   ephemeral "⛔ Geen toegang" met hun ID; er wordt gelogd, geen event.

## Doelomgeving
- Home Assistant **2026.11.2** op HAOS, taal nl.
- `nextcord==3.1.0` — gepind op dezelfde versie als core `discord` (zie core-manifest). Bij een HA-update die nextcord bumpt: meebumpen.
- Installatie: handmatig naar `/config/custom_components/discord_plus/`, daarna HA herstarten. Geen SSH/schrijftoegang vanuit Claude.

## Architectuur
- `__init__.py` — `DiscordPlusClient(nextcord.Client)`: één blijvende gateway-verbinding
  (`entry.async_create_background_task(client.connect(reconnect=True))`).
  - `Intents.none()` (knop-interacties komen toch binnen) en alle `rollout_*`/`lazy_load_commands` **uit**,
    zodat er nooit application commands van de bot gewist/geregistreerd worden.
  - `on_interaction`: allowlist-check → `hass.bus.async_fire` → ephemeral bevestiging (binnen 3 s).
  - Notify-platform wordt via `discovery.async_load_platform` geladen, **maar alleen als er geen
    core `discord` config entry meer is** (anders botsen beide `notify.<naam>`). Zolang die
    bestaat: persistent notification `discord_plus_migratie`.
- `sender.py` — gedeelde verzendlogica (afbeeldingen via executor, URL-download, embed, knoppen).
  Knoppen-`View(timeout=None, prevent_update=False)`: zo slaat nextcord de view **niet** op in z'n
  view-store → geen auto-defer die met onze eigen response botst, geen geheugengroei.
  Max 25 knoppen, 5 per rij.
- `notify.py` — legacy `BaseNotificationService`, dun laagje rond `sender.async_send`.
- `config_flow.py` — velden: allowlist-ID's, notify-naam (default = naam/titel core entry),
  token (optioneel: leeg = **overnemen uit core `discord` entry**, wordt dan in eigen entry opgeslagen).
  Options flow: allowlist wijzigen (live toegepast via update-listener).

## Status
- Unit-tests groen (`pytest`, zie onder). **Nog niet live getest in HA** (geen echte Discord-verbinding gemaakt).
- Migratieplan:
  1. Uitpakken + herstart, Discord Plus toevoegen (token leeg → overgenomen).
  2. Core Discord-integratie verwijderen, Discord Plus herladen → `notify.<naam>` komt van Discord Plus.
  3. Testbericht met knoppen.
  4. Eigen automatiseringen ombouwen: knoppen met eigen `custom_id`'s en triggers op event
     `discord_plus_klik` (details in `CLAUDE.local.md`).

## TODO / ideeën
- **Reauth-flow** ontbreekt: `async_setup_entry` gooit `ConfigEntryAuthFailed` bij ongeldig token,
  maar er is nog geen `async_step_reauth`/`reauth_confirm`.
- Notify-**entities** per doel (core heeft subentry-type `target`); nu alleen legacy notify.
- Optioneel: na een klik de knoppen van dat bericht uitschakelen of het bericht bewerken
  (service `discord_plus.edit_message`).
- Diagnostics (`diagnostics.py`) met token geredigeerd.
- Integratietests met `pytest-homeassistant-custom-component` (config flow, setup/unload, notify).
- HACS-klaar maken (`hacs.json` staat er al) + GitHub-repo.

## Ontwikkelen
```bash
pip install -r requirements_test.txt
pytest
python -m py_compile custom_components/discord_plus/*.py
```
Release: `cd custom_components && zip -r ../discord_plus.zip discord_plus -x '*__pycache__*'`
en `version` in `manifest.json` ophogen.

## Regels
- Nooit het bot-token loggen, committen of in diagnostics tonen.
- Gedrag van `notify.<naam>` compatibel houden met core `discord`.
- Allowlist-check blijft verplicht vóór elk event; geen publieke webhooks.
- UI-teksten: `translations/nl.json` + `en.json` + `strings.json` (= en) synchroon houden.
