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
    zodat nextcord zelf nooit application commands wist/registreert (alleen `slash.py` doet dat, en alleen `/ha`).
  - `on_interaction` verdeelt: application_command → `slash.handle_command`, autocomplete →
    `slash.handle_autocomplete`, component → `_on_click` (`dp:`-knoppen → `control.handle_control_click`,
    anders allowlist/rolregels → `hass.bus.async_fire` → ephemeral bevestiging, binnen 3 s).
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
  Reauth (`async_step_reauth` → `reauth_confirm`): bij `ConfigEntryAuthFailed` vraagt HA een nieuw
  token, test het met `_check_token` en zet alleen `api_token` bij via
  `async_update_reload_and_abort` (allowlist/notify-naam blijven). Reauth komt alleen uit een
  mislukte setup, dus er hangt dan geen update-listener aan de entry (anders logt HA
  "should use it for scheduling a reload", breekt in 2026.12). Reauth ook bij runtime-intrekking
  starten? Dan eerst die listener laten herladen bij tokenwijziging.
- Rechten (v1.4): `permissions.py` — beheerders (`allowed_user_ids`) mogen alles; per Discord-rol
  `options["role_rules"] = {rol_id: {"name", "allow": [custom_id of fnmatch-patroon]}}`.
  Rol-ID's van de klikker uit `Member._roles` (zit in de interactie zelf, geen intent/guild-cache nodig).
  Event `discord_plus_klik` heeft nu ook `roles`. Options flow voegt samen met bestaande opties
  (anders wist hij `role_rules`).
- `brand/` (in `custom_components/discord_plus/`) — icon/logo-PNG's die HA 2026.x zelf serveert voor custom integraties; bron `brand/logo.svg` in de repo-root (eigen ontwerp, geen Discord- of HA-logo). Opnieuw renderen: `magick -background none -density 384 brand/logo.svg -resize 256x256 icon.png` (en 768/512 voor @2x).
- Entiteiten bedienen (v1.5):
  - `entity_rights.py` — vaste acties per domein (`ACTIONS`; klimaat/alarm bewust niet), gevoelig = cover/lock.
    `options["entity_rules"] = {rol_id: {"name", "entities", "areas", "domains", "labels", "sensitive"}}`.
    `may_control`: beheerder → alles bedienbaars; expliciete entiteit → altijd; gevoelig via
    ruimte/domein/label alleen met `sensitive`. Ruimte = entiteit of anders apparaat. custom_id
    `dp:<actie>:<entity_id>` (≤ 100 tekens; `dp:` is gereserveerd, `send_message` weigert het als eigen custom_id).
  - `control.py` — `async_control` (service-call `blocking=True`, 15 s timeout, eigen `Context`,
    `logbook_entry`-event met wie). Bedieningspaneel: `build_panel` (kop + toestandsregels, knop per
    entiteit met stijl naar toestand, `dp:refresh`); na een klik wordt het bericht stateless opnieuw
    opgebouwd uit zijn eigen knoppen (`panel_entities`) + eerste regel van de content, via `message.edit`.
    Klik: ephemeral defer → actie → followup; geslaagde actie geeft ook `discord_plus_klik` (met `entity_id`, `action`).
  - `slash.py` — `/ha` (opties `entiteit` autocomplete, `actie` choices, standaard status). Per server
    `http.upsert_guild_command` van alleen dit commando (nooit bulk-overwrite); uit = alleen `/ha`
    verwijderen. Aan bij `on_ready`, aan/uit bij wijziging in de opties (`options["slash_command"]`).
    Bij unload blijft `/ha` op Discord staan (antwoordt dan niet). Nieuwe server: integratie herladen
    (zonder guilds-intent geen join-event).
  - Service `discord_plus.send_control_panel` (channel_id, entities ≤ 24, title).
- Vertalingen (v1.6): `i18n.py`. Eén bestand per taal: `translations/<taal>.json` met de HA-secties
  plus eigen secties `bot_messages` (Discord-teksten, logboek, melding) en `sidebar_panel` (paneel).
  HA laadt onbekende secties mee en valideert placeholders tegen Engels; geen probleem. Engels is
  standaard en terugval. Taal: privé-antwoorden `interaction.locale` → HA-taal → en; openbaar
  (paneelbericht, logboek, melding) HA-taal. `/ha`: Engelse namen (`entity`, `action`) + Discord
  `*_localizations` uit alle vertaalbestanden. Paneel krijgt teksten via `get_permissions` (`language`
  → `texts`). Service-fouten via HA `exceptions` (translation_key). Logs in het Engels.
  `scripts/check_translations.py` (alleen stdlib) controleert sleutels/placeholders/limieten; draait in
  pytest en in `.github/workflows/translations.yml`. Bijdragen: `CONTRIBUTING.md` + issue-formulier.
- `known.py` — (slaat `dp:`-knoppen over) `Store` `discord_plus.known_buttons`: elke verstuurde knop (custom_id → label), voor het paneel.
- `panel.py` + `frontend/discord-plus-panel.js` — zijbalkpaneel `/discord-plus` (alleen admins):
  tabbladen Knoppen (rollen × bekende knoppen + patronen), Entiteiten (per rol domeinen/ruimtes/labels/
  losse entiteiten, telling client-side gelijk aan `may_control`) en Instellingen (beheerders, `/ha`); websocket `discord_plus/get_permissions` (haalt rollen via
  REST `fetch_guilds`/`fetch_roles`, 60 s cache, `managed` rollen weggelaten) en
  `discord_plus/save_permissions` (schrijft opties → update-listener past live toe). Statisch pad en
  ws-commando's één keer per HA-run (kunnen niet afgemeld worden); paneel weg bij unload.
  JS zonder build/libraries; Discord-data alleen via `textContent` (rolnamen zijn door anderen te kiezen).
  Teksten paneel: NL/EN in `TEXT` in de JS zelf (houd ze gelijk, net als de translations).

## Status
- v1.6.0: vertaalbaar (en standaard, nl erbij), docs in het Engels.
- v1.7.0: 10 extra talen (de, es, fr, it, pt-BR, pl, ru, zh-Hans, ja, ko), door AI vertaald; review door moedertaalsprekers welkom.
- v1.8.0: paneel herschreven tot één pagina (beheerders met Discord-naam via ws `discord_plus/user_names`, kaart per rol met knoppen + entiteiten, "Alle knoppen" = patroon `*`, opslaanbalk onderaan). Rollen zonder rechten verdwijnen bij herladen (backend normaliseert ze weg).
- v1.8.1 (audit-fixes): `_run_gateway` start reauth bij ConnectionClosed 4004/LoginFailure tijdens draaien; notify gebruikt `cv.ensure_list` voor images/urls; `EMBED_SCHEMA` in sender.py (kleur ook `#RRGGBB`), fout = `invalid_embed`; status-klik vuurt geen event; KnownButtons max `MAX_KNOWN` = 100 (nieuwste blijven). Tests: tests/test_audit_fixes.py.
- v1.9.0 (security): SECURITY.md (risico's + advies, gelinkt vanuit README/docs); repair-issue `public_bot` via `async_check_public` in on_ready (`application_info().bot_public`), vertaald in sectie `issues` (check_translations kent `issues` nu als HA-sectie); `safe_url`/`_download_error` in sender.py houden query/wachtwoord uit het log. Tests: tests/test_security.py.
- v1.10.0: bevestiging voor slot/rolluik (`needs_confirm` in entity_rights, `Confirmations` in confirm.py: token in geheugen, 60 s, zelfde gebruiker; `execute_control` in control.py gedeeld door klik, ja-knop en /ha); select-menu (`SELECT_SCHEMA`, waarden gefilterd op opties van het bericht) en formulieren (`form` op een knop, opgeslagen in KnownButtons, `build_form` = nextcord Modal met auto_defer=False, antwoord via InteractionType.modal_submit → `_on_form`); `edit_message`/`delete_message`/`delete_after` in sender.py. Views altijd `prevent_update=False` (anders nextcord view-store die zelf defert). Tests: tests/test_interactions.py.
- v1.10.0 talen: +19 (es-419 sv da nb fi cs hu ro bg hr lt el tr uk zh-Hant vi th hi id) = alle talen die zowel HA als Discord kennen, 31 totaal, door AI vertaald. check_translations staat Devanagari/Thai toe in /ha-optienamen (Discord-regex `\p{sc=Deva}\p{sc=Thai}`; `\w` mist klinkertekens).
- v1.11.0 (paneel): statusbalk + tellers (`status_payload` in panel.py: verbonden/botnaam/`client.bot_public` uit async_check_public); badge Sloten/rolluiken; snelstart-sjablonen per rol (alleen toevoegen, in JS); "Test als" = ws `discord_plus/test_user` → `async_member_roles` (REST fetch_member per server, `Member._roles` zoals bij klik, 60 s cache) + `rights_preview` (is_allowed/controllable_entities met genormaliseerde niet-opgeslagen regels uit het paneel). Paneel test opnieuw na elke wijziging (400 ms debounce). Rollen: twee weergaven (`_view` in localStorage `discord_plus_view`): Per rol = lijst links/details rechts (`_roleItem`/`_roleDetail`, badges via `_badgeEls`+`_fillBadges`), Tabel = `_matrix` (rollen × knoppen/entiteiten, vinkje = losse entiteit/exacte custom_id, grijs = via ruimte/soort/label/patroon). Tests: tests/test_panel_overview.py.
- v1.12.0: paneel herlaadt zichzelf na een update: `get_permissions` stuurt `version` (manifest), JS leest eigen versie uit `import.meta.url` (`?v=`); verschil → één `location.reload()` (sessionStorage `discord_plus_reloaded` voorkomt lus), daarna pil `newVersion`. Bestand is dus een ES-module (node --check via .mjs; testpagina met `type=module`).
- v1.12.0: rechten per losse Discord-gebruiker: regel in dezelfde dicts (`role_rules`/`entity_rules`) op gebruikers-ID met `"user": True`; `applicable_rules` in entity_rights (gebruikt door is_allowed en may_control) laat gebruikersregels alleen via user_id en rolregels alleen via role_ids gelden. Paneel: `_isUser`, `_marker` (letter i.p.v. kleur), `_addUserRow`; namen via `admin_names` (+ `_user_rule_ids`). Tests: tests/test_user_rules.py.
- v1.12.0: koppelingen Discord-gebruiker → HA-persoon (`people.py`, optie `people`: `{uid: {person, home_only}}`, gezet via `save_permissions`). Geeft nooit rechten. `who()` → naam/person/HA-user voor logboek, `Context(user_id=…)` en event-veld `person`; `blocked_away()` in `execute_control` (+ vroeg in klik en /ha vóór de bevestigingsvraag) blokkeert alleen needs_confirm-acties; `resolve_targets()` maakt van `person.x` de gekoppelde Discord-ID's (notify, send_message, send_control_panel; dedupe). Paneel: `_peopleCard`, Test als toont `person`. Tests: tests/test_people.py.
- Releases: nieuwe versie = `version` in manifest.json ophogen + sectie `## X.Y.Z - datum` bovenaan CHANGELOG.md (test controleert dat ze gelijk zijn). Push naar main laat `.github/workflows/release.yml` automatisch release `vX.Y.Z` maken met die sectie als notes; HACS toont die als versienummer.
- v1.5.0: entiteiten bedienen (knoppen, bedieningspaneel, `/ha`);
  unit-tests + paneel met nepdata getest, nog niet live.
- Unit-tests groen (`pytest`, zie onder). Live getest 2026-12-07 op HA 2026.11.2 (v1.3.0): setup met
  token overgenomen uit core, `send_message` met knop, klik → ephemeral "✅ Ontvangen" + event. Reauth nog niet live getest.
- Migratieplan:
  1. Uitpakken + herstart, Discord Plus toevoegen (token leeg → overgenomen).
  2. Core Discord-integratie verwijderen, Discord Plus herladen → `notify.<naam>` komt van Discord Plus.
  3. Testbericht met knoppen.
  4. Eigen automatiseringen ombouwen: knoppen met eigen `custom_id`'s en triggers op event
     `discord_plus_klik` (details in `CLAUDE.local.md`).

- v1.13.0: uitbreiding koppelingen. `people.py`: `async_link_block()` (HA-user uit/weg blokkeert alles; voor needs_confirm-acties home_only, zones, someone_home, quiet_from/quiet_to), `async_phone_confirm()` (actionable notification via `notify.mobile_app_*`, event `mobile_app_notification_action`, 60 s, token), `async_send_people()` (DM naar person.x, bij fout naar `phone`). Persoonsregels: regelsleutel `person.x` (altijd `user: True`), `applicable_rules(..., person)`; alle rechtenchecks krijgen `person_of(client.people, user_id)`. `/link` in slash.py (samen met /ha aan/uit; verzoeken in `client.link_requests`, max 20, alleen in geheugen; persistent notification `discord_plus_link_<id>`; ws `dismiss_link_request`; opslaan sluit verzoek). Platforms: `sensor.py` (laatste actie per persoon, volgt `discord_plus_klik` met `person`; nieuwe personen via dispatcher `signal_people`), notify-entiteiten via config-subentries `target` (wijziging subentries = herladen entry). `diagnostics.py` zonder ID's/namen. Tests: tests/test_people.py, tests/test_people_extras.py.

- v1.14.0: berichtextra's. `layout.py` (leaf: POLL_SCHEMA, `layout_schema()` fabriek zodat sender geen kringimport krijgt, payloads voor Components V2 en polls, `disable_components`). nextcord 3.1 kent geen polls/V2: `sender._raw_send()` post ruwe JSON (multipart met `payload_json` bij bestanden) en maakt via `client._connection.create_message` een Message. `sender.async_send_detail()` geeft `Sent(channel_id, message_id)`; `async_send` = alleen ID's. Per-kanaal `asyncio.Lock` (`_LOCKS`). `SEND_OPTIONS` = extra velden voor send_message én notify. `media.py`: camera, grafiek (Pillow, HA-core-dependency), TTS (`tts.media_source.generate_media_source_id` + `async_get_media_source_audio`), `media_path()` voor media-source://media_source/<dir>/… (geen `..`). `polls.py`: poll-intents (1<<24|1<<25) + `enable_debug_events=True` → `on_socket_raw_receive` → `parse_vote` (snelle stringcheck) → `async_handle_vote` (rechten per poll-custom_id, rollen via `async_roles_in_guild`, 60 s cache). `live.py`: live panelen (max 50, state-change, 3 s debounce, `http.edit_message`) en statusborden (max 20, `async_track_template_result` rate_limit 10 s; `target` = opgegeven ID, `channel_id` = waar het bericht staat). Manifest `after_dependencies`: camera, media_source, recorder, tts. Tests: tests/test_messages_extras.py.
- v1.15.0: invoer en meer bediening. `entity_rights.ACTIONS` uitgebreid (climate, water_heater, vacuum, lawn_mower, alarm_control_panel, valve, input_select/select, input_number/number, humidifier, siren, timer, counter, camera); `PARAM_ACTIONS` = acties met waarde (`hvac_mode=heat`, `source=…`, `option=…`, `split_action()`), waarde moet in het attribuut van de entiteit staan (`control.service_call()` maps actie → service+data, `ControlError` anders). Gevoelig ook valve/alarm/camera; `NO_CONFIRM` o.a. arm/snapshot/stop_valve. Alarmcode via modal (`control.code_form`, `needs_code`), nooit opgeslagen. PIN (`people.hash_pin` PBKDF2, `apply_pins`/`public_people`: paneel ziet alleen `pin_set`) en vier-ogen (`approval`: DM aan andere admins, `dp:approve|deny:<token>`, 5 min) alleen voor `needs_confirm`-acties; volgorde: bevestig → PIN/code-modal → telefoon → tweede admin. `/ha`: entity optioneel, action en area via autocomplete, zonder entity privé paneel (favorieten `favorites.py` of area), ⭐ na status. `inputs.py`: DM's (`on_message`, recht `dm`), Assist (`CONF_ASSIST`, recht `assist`, alleen gekoppeld met HA-user, `conversation.async_converse` met Context van die user), reacties (`reaction_id`, store `discord_plus.messages` ook voor `expires`/`once`), `ask` (futures per message_id, `answer_ask` in `_fire_and_confirm`), cooldown in geheugen. `commands.py`: eigen slash-commando's (store `discord_plus.commands`, `owned` = wat wij registreerden; sync in `slash.async_sync_command`), contextmenu (type 3, recht `send_to_ha`). Formulieren met select/file: ruwe modal met label-componenten (type 18/19, `sender.send_raw_form`, niet in nextcords modal-store), `form_answers()` parset beide vormen. Select `type` user/role/channel/mentionable. `event.py`: één event-entiteit. Intents erbij: 1<<12, 1<<10, 1<<13 (niet bevoorrecht). Tests: tests/test_input_domains.py.
- v1.16.0: rest van de lijst (D–H). `entity_rights.rule_active()` + `normalize_limits`/`with_limits`: limieten per regel-sleutel (opgeslagen apart in `CONF_LIMITS`, voor de checks aan rules/entity_rules geplakt; paneel krijgt ze los via `_bare`). Kanaal-limiet via ContextVar `CURRENT_CHANNELS` (gezet in `on_interaction`/`on_message`/`on_raw_reaction_add`/votes met parent van thread; None = fail-safe nee, `ANY_CHANNEL` = "Test als"). `activity.py`: `fire_denied` (event `discord_plus_denied`, op elk weigerpad), `Activity` (log 200 in Store, rate limit 20/30 s per user in `on_interaction` e.a.), `summary_text`. `persist.py`: `LinkRequests` (dict die zichzelf opslaat), `PendingDeletes` (delete_after over herstart, `resume()` in on_ready), `BotStatus`. Entiteiten op apparaat `devices.bot_device` (+ `guild_device` per server): binary_sensor connected, sensor latency/voice/presence, calendar events; updates via `signal_update`/`signal_guilds`. Presence = optie `CONF_PRESENCE` (bevoorrechte intents); `PrivilegedIntentsRequired` in `_run_gateway` → issue + optie uit. `device_trigger.py` (alleen bot-apparaat). Services `set_status`, `send_summary`. Options: taal (`client.ha_language`), presence; reconfigure-stap voor notify-naam. Issue `commands_scope` bij Forbidden in sync. `show_choice` (inputs store) → `_disable(…, disable, append)`. Paneel: tabs, zoeken, bulk, kopiëren, limieten, activiteit, checklist (`security_payload`), export/import (geen pin-hashes), berichtenbouwer. Blueprints in `blueprints/automation/discord_plus/`. CI: `.github/workflows/validate.yml` (hassfest+HACS), `tests.yml` (coverage). Manifest-sleutels: domain, name, dan alfabetisch (hassfest). Niet gedaan: meerdere bots, integratietests, HACS-defaultlijst (externe PR door eigenaar).
- v1.16.1: audit-fixes. `dp:code:`-pop-ups (PIN/alarmcode) gaan in `_on_form` naar `control.handle_control_modal` (was sinds 1.15 nergens aangeroepen: geen actie, PIN/code in event). `event.DiscordActivity._unrecorded_attributes` = content/fields/files/attachments/options. `Activity.report()`: rate-limit-denied max 1× per 30 s per user. `on_ready` wist issue `privileged_intents` als presence aan staat. `PendingDeletes._schedule` haalt afgegane timers uit `_timers`. Regressietests onderaan `tests/test_rights_ha_panel.py` (via `on_interaction`, niet de handler direct).
- Docs: `docs/00-overview.md` is de complete functiecatalogus (alles wat ingebouwd is, waar in te stellen, wat opgeslagen wordt, limieten, "I want to …"). Elke nieuwe functie/service/entiteit/limiet ook daar én in `docs/06-reference.md` (rechten-ID's, device triggers, repairs, limieten) zetten. Linkcheck: alle relatieve links + ankers moeten kloppen.

## TODO / ideeën
- Optioneel: na een klik de knoppen van dat bericht uitschakelen of het bericht bewerken
  (service `discord_plus.edit_message`).
- Integratietests met `pytest-homeassistant-custom-component` (config flow, setup/unload, notify).
  Let op: begin december 2026 bestaat er geen versie voor HA 2026.11 (resolver valt terug op 0.2.1);
  config-flow-tests zijn daarom unit-tests met gemockte `hass` (`tests/test_reauth.py`).
- HACS-klaar maken (`hacs.json` staat er al) + GitHub-repo.

## Ontwikkelen
```bash
pip install -r requirements_test.txt
pytest
python -m py_compile custom_components/discord_plus/*.py
```
Zonder pip (bijv. Ubuntu-container): `uv` in `~/.local/bin`, venv `.venv` met Python 3.14:
`~/.local/bin/uv venv --python 3.14 .venv && ~/.local/bin/uv pip install --python .venv/bin/python -r requirements_test.txt "homeassistant==2026.11.2"`,
daarna `.venv/bin/python -m pytest`. `tests/conftest.py` importeert `homeassistant` eerst
(HA vervangt `voluptuous` door `probatio`; anders kloppen de `vol.Invalid`-klassen niet).
Release: `cd custom_components && zip -r ../discord_plus.zip discord_plus -x '*__pycache__*'`
en `version` in `manifest.json` ophogen.

## Regels
- Nooit het bot-token loggen, committen of in diagnostics tonen.
- Gedrag van `notify.<naam>` compatibel houden met core `discord`.
- Gebruikersteksten alleen in `translations/*.json` (en.json = strings.json); daarna `python3 scripts/check_translations.py`.
- Allowlist-check blijft verplicht vóór elk event; geen publieke webhooks.
- UI-teksten: `translations/nl.json` + `en.json` + `strings.json` (= en) synchroon houden.
