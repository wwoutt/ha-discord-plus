# Discord Plus: documentatie

Discord Plus is een custom integratie voor Home Assistant (HA). Ze vervangt de officiële
Discord-integratie en voegt daar drie dingen aan toe:

1. **Echte Discord-knoppen** onder je berichten. Een klik wordt een event in HA, waar je
   automatiseringen op laat reageren.
2. **Rechten**: jij bepaalt wie op welke knop mag drukken, per Discord-gebruiker of per Discord-rol.
3. **Home Assistant bedienen vanuit Discord**: lampen, scènes, sloten en meer, met knoppen, een
   zelf-bijwerkend bedieningspaneel en het slash-commando `/ha`. Ook hier bepaal je per rol wat mag.

> Onofficieel project, niet verbonden aan Discord of Home Assistant.

## Inhoud

| Hoofdstuk | Voor wie |
|---|---|
| [1. Installeren vanaf nul](01-installatie.md) | Je hebt nog geen Discord-integratie in HA |
| [2. Overstappen van de officiële integratie](02-overstappen.md) | Je gebruikt nu de standaard Discord-integratie |
| [3. Berichten, knoppen en events](03-berichten-en-knoppen.md) | Berichten sturen en reageren op klikken |
| [4. Rechten: beheerders en rollen](04-rechten.md) | Bepalen wie wat mag |
| [5. Home Assistant bedienen vanuit Discord](05-bedienen.md) | Bedieningsknoppen, bedieningspaneel en `/ha` |
| [6. Naslag](06-naslag.md) | Alle velden, limieten, event-gegevens en opties |
| [7. Problemen oplossen, token vervangen, verwijderen](07-problemen.md) | Als iets niet werkt |

## Hoe het werkt

```mermaid
flowchart LR
    HA[Home Assistant] -- "notify / send_message<br/>send_control_panel" --> DP[Discord Plus]
    DP -- "bericht met knoppen" --> D[Discord]
    D -- "klik of /ha" --> DP
    DP -- "rechten-check" --> R{mag dit?}
    R -- ja --> E["event discord_plus_klik<br/>of service-call"]
    R -- nee --> X["⛔ alleen zichtbaar<br/>voor de klikker"]
    E --> HA
```

- Discord Plus houdt **één blijvende verbinding** met Discord open, met de bot die jij in de
  Discord Developer Portal maakt. Daarover gaan berichten naar Discord en komen klikken en `/ha`
  binnen. Je hoeft geen poort open te zetten of webhook in te stellen: de verbinding gaat van HA
  naar Discord.
- De bot vraagt **geen** speciale rechten (privileged intents) en leest geen berichten mee. Hij
  ziet alleen klikken op zijn eigen knoppen en zijn eigen `/ha`-commando.
- **Versturen** gaat via `notify.<naam>` (werkt zoals bij de officiële integratie) of via de actie
  `discord_plus.send_message`. Die tweede geeft het ID van het bericht terug.
- **Klikken**: elke klik wordt eerst gecontroleerd. Mag de persoon het niet, dan krijgt alleen die
  persoon een melding "⛔ Geen toegang" en gebeurt er in HA niets. Mag het wel, dan vuurt HA het
  event `discord_plus_klik` af en krijgt de klikker een bevestiging die alleen hij of zij ziet.
- **Bedienen**: bij een bedieningsknop, een klik op het bedieningspaneel of `/ha` voert Discord
  Plus zelf een vaste actie uit (bijvoorbeeld een lamp schakelen), als de rol van de persoon die
  entiteit mag bedienen. Elke actie komt in het HA-logboek met de Discord-naam erbij.
- **Instellen** doe je op twee plekken:
  - bij de integratie (Instellingen → Apparaten & diensten): bot-token, notify-naam en beheerders;
  - in het zijbalkpaneel **Discord Plus** (alleen voor HA-beheerders): rechten per rol, entiteiten
    en `/ha`. Wijzigingen werken meteen, zonder herstart.

## Begrippen

| Begrip | Betekenis |
|---|---|
| **Bot** | Het Discord-account van je HA. Je maakt het in de Discord Developer Portal. |
| **Bot-token** | Het wachtwoord van de bot. Geheim houden; wie het heeft, kan je bot besturen. |
| **Beheerder** | Een Discord-gebruiker (op ID) die alle knoppen mag gebruiken en alles mag bedienen. Ingesteld bij de integratie. Heeft niets te maken met HA-beheerders. |
| **Rol** | Een Discord-rol op je server (bijvoorbeeld "Huisgenoten"). Rollen krijgen rechten in het zijbalkpaneel. |
| **custom_id** | De interne naam van een knop, die je zelf kiest (bijvoorbeeld `wasmachine_herinner`). Zit in het event, zodat je automatisering weet welke knop het was. |
| **Discord-ID** | Een lang getal (bijvoorbeeld `123456789012345678`) dat een gebruiker, kanaal, rol of server aanduidt. Zie [ID's kopiëren](01-installatie.md#discord-ids-kopiëren). |
