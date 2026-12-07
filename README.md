<img src="custom_components/discord_plus/brand/icon.png" width="96" alt="Discord Plus logo" align="right">

# Discord Plus

Home Assistant custom integration: vervangt de officiële Discord-integratie en voegt echte,
beveiligde Discord-knoppen toe.

- `notify.<naam>`: tekst, `images`, `urls`, `verify_ssl`, `embed` (zoals core) + **`buttons`**
- `discord_plus.send_message`: idem, geeft `message_id` terug
- Event `discord_plus_klik` bij een klik — alleen voor toegestane Discord-gebruikers
- Zijbalkpaneel **Discord Plus** (alleen HA-admins): beheerders en per Discord-rol welke knoppen mogen

> Onofficieel project; niet verbonden aan Discord of Home Assistant. Nog niet uitgebreid live getest.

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
- **Beheerders** (Discord-gebruikers-ID's) mogen alle knoppen gebruiken.
- **Rol toevoegen**: kies een rol uit je Discord-server en vink aan welke knoppen die rol mag gebruiken.
  Knoppen verschijnen in de tabel zodra Discord Plus ze een keer verstuurd heeft. Met
  **Extra patronen** (bv. `pb_*`) geef je een hele groep knoppen in één keer vrij.
- Opslaan werkt meteen, zonder herstart. Wie geen recht heeft, krijgt in Discord "⛔ Geen toegang"
  en er komt geen event. Het event bevat `roles` (rol-ID's van wie klikte).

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
