<img src="custom_components/discord_plus/brand/icon.png" width="96" alt="Discord Plus logo" align="right">

# Discord Plus

Home Assistant custom integration: vervangt de officiële Discord-integratie en voegt echte,
beveiligde Discord-knoppen toe.

- `notify.<naam>`: tekst, `images`, `urls`, `verify_ssl`, `embed` (zoals core) + **`buttons`**
- `discord_plus.send_message`: idem, geeft `message_id` terug
- Event `discord_plus_klik` bij een klik — alleen voor toegestane Discord-gebruikers
- Zijbalkpaneel **Discord Plus** (alleen HA-admins): beheerders en per Discord-rol welke knoppen mogen
- Entiteiten bedienen vanuit Discord per rol: bedieningsknoppen, bedieningspaneel en `/ha`

> Onofficieel project; niet verbonden aan Discord of Home Assistant. Nog niet uitgebreid live getest.

📖 **Volledige handleiding: [docs/](docs/README.md)**: [installeren vanaf nul](docs/01-installatie.md),
[overstappen van de officiële integratie](docs/02-overstappen.md),
[berichten en knoppen](docs/03-berichten-en-knoppen.md), [rechten](docs/04-rechten.md),
[bedienen vanuit Discord](docs/05-bedienen.md), [naslag](docs/06-naslag.md) en
[problemen oplossen](docs/07-problemen.md).

## Installatie
1. Via HACS: ⋮ → Custom repositories → `https://github.com/wwoutt/ha-discord-plus` (type Integration),
   installeer **Discord Plus** en herstart HA. Of handmatig: kopieer `custom_components/discord_plus`
   naar `/config/custom_components/` en herstart HA.
2. Instellingen → Apparaten & diensten → Integratie toevoegen → **Discord Plus**.
   Vul je Discord-gebruikers-ID in (Discord: Ontwikkelaarsmodus → rechtsklik op jezelf → ID kopiëren).
   Token leeg laten = overnemen van de bestaande Discord-integratie.
3. Verwijder de officiële Discord-integratie en herlaad Discord Plus.

## Rechten per Discord-rol
Open **Discord Plus** in de zijbalk (alleen voor HA-beheerders).
- **Beheerders** (Discord-gebruikers-ID's, tabblad Instellingen) mogen alle knoppen gebruiken en alles bedienen.
- **Rol toevoegen** (tabblad Knoppen): kies een rol uit je Discord-server en vink aan welke knoppen die rol mag gebruiken.
  Knoppen verschijnen in de tabel zodra Discord Plus ze een keer verstuurd heeft. Met
  **Extra patronen** (bv. `pb_*`) geef je een hele groep knoppen in één keer vrij.
- Opslaan werkt meteen, zonder herstart. Wie geen recht heeft, krijgt in Discord "⛔ Geen toegang"
  en er komt geen event. Het event bevat `roles` (rol-ID's van wie klikte).

## Home Assistant bedienen vanuit Discord
Op het tabblad **Entiteiten** van het paneel geef je per Discord-rol entiteiten vrij: via
domeinen (bv. alle lampen), ruimtes, labels of losse entiteiten. Bedienbaar zijn lampen,
schakelaars, input_booleans, ventilatoren, automatiseringen, scènes, scripts, knoppen,
mediaspelers, gordijnen/rolluiken en sloten, met vaste acties (geen vrije service-calls).
Gordijnen en sloten tellen als gevoelig: via domein, ruimte of label alleen als je dat per rol
aanzet; een los aangevinkte entiteit mag altijd. Beheerders mogen alles. Elke actie komt in het
logboek met de naam van wie hem uitvoerde.

Drie manieren om te bedienen:
1. **Bedieningsknoppen** in een bericht: `entity_id` + `action` in plaats van `custom_id`.
   ```yaml
   buttons:
     - {label: "Woonkamer", entity_id: light.woonkamer, action: toggle, emoji: "💡"}
   ```
   Acties: `toggle`, `turn_on`, `turn_off`, `press`, `media_play_pause`, `open_cover`,
   `close_cover`, `stop_cover`, `lock`, `unlock` (alleen wat bij het domein past).
2. **Bedieningspaneel**: een bericht met de toestand van maximaal 24 entiteiten en per entiteit een
   knop; het bericht werkt zichzelf bij na elke klik (en met 🔄).
   ```yaml
   action: discord_plus.send_control_panel
   data:
     channel_id: "123456789012345678"
     title: Woonkamer
     entities: [light.woonkamer, switch.tv, scene.filmavond]
   ```
3. **`/ha`**: zet het aan op het tabblad **Instellingen**. `/ha entiteit:<kies> actie:<kies>`;
   de keuzelijst toont alleen wat jij mag bedienen, zonder actie krijg je de status. Alleen `/ha`
   wordt geregistreerd; andere commando's van de bot blijven staan. Werkt het niet, nodig de bot
   dan opnieuw uit met de scope `applications.commands`. Nieuwe Discord-server erbij? Herlaad
   Discord Plus.

Een geslaagde bediening geeft ook het event `discord_plus_klik`, met `entity_id` en `action`.

## Voorbeeld
```yaml
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "Print gepauzeerd"
  data:
    images: ["/config/www/snapshot.jpg"]
    buttons:
      - {label: "Hervat", custom_id: "pb_hervat", style: success, emoji: "▶️"}
      - {label: "Negeer", custom_id: "pb_negeer", style: secondary, emoji: "👁️"}
```
```yaml
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data: {custom_id: pb_hervat}
```

## Licentie
MIT, zie [LICENSE](LICENSE).
