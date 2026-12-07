# 5. Home Assistant bedienen vanuit Discord

Naast knoppen voor je eigen automatiseringen kan Discord Plus zelf entiteiten bedienen.
Dat kan op drie manieren:

| | Wat | Voor |
|---|---|---|
| **a. Bedieningsknoppen** | Een knop onder een gewoon bericht die één actie doet | "Doe het licht uit" onder een melding |
| **b. Bedieningspaneel** | Een bericht met de toestand van een groep entiteiten en per entiteit een knop; werkt zichzelf bij | Een vast kanaal "#bediening" |
| **c. `/ha`** | Slash-commando met keuzelijst | Snel iets opvragen of schakelen, overal op de server |

Alle drie gebruiken dezelfde rechten.

## Wat kan bediend worden?

Alleen vaste acties per soort entiteit. Discord Plus doet nooit willekeurige service-calls.

| Domein | Acties |
|---|---|
| `light`, `switch`, `input_boolean`, `fan`, `automation` | `toggle`, `turn_on`, `turn_off` |
| `scene`, `script` | `turn_on` |
| `button`, `input_button` | `press` |
| `media_player` | `media_play_pause`, `turn_on`, `turn_off` |
| `cover` ⚠ (gordijnen, rolluiken, garagedeuren) | `open_cover`, `close_cover`, `stop_cover`, `toggle` |
| `lock` ⚠ (sloten) | `lock`, `unlock` |

Daarnaast kan altijd `status` (alleen de toestand opvragen).

⚠ = **gevoelig**, zie hieronder. Klimaat en alarmsystemen zitten er bewust niet in.

Wil je iets anders vanuit Discord starten? Maak er een **script** van; dat kan wel bediend worden.

## Rechten instellen

Zijbalkpaneel **Discord Plus** → tabblad **Entiteiten**.

1. Kies onderaan een rol en klik op **Rol toevoegen**.
2. Geef die rol entiteiten op één of meer manieren:
   - **Domeinen**: bijvoorbeeld `light` = alle lampen;
   - **Ruimtes**: alle bedienbare entiteiten in die ruimte (de ruimte van de entiteit, of anders
     die van het apparaat);
   - **Labels**: alle bedienbare entiteiten met dat label. Handig: maak in HA een label "Discord"
     en hang het aan precies wat gedeeld mag worden;
   - **Losse entiteiten**: zoek en vink aan. Entiteiten die al via domein, ruimte of label mogen,
     staan grijs aangevinkt met de reden erbij.
3. **Gevoelige domeinen**: sloten en gordijnen tellen via domein, ruimte of label pas mee als je
   **"Ook gevoelige domeinen …"** aanvinkt. Een slot dat je als **losse entiteit** aanvinkt, mag
   altijd. Zo geef je een rol "alles in de woonkamer" zonder dat de voordeur er per ongeluk bij zit.
4. Rechtsboven bij de rol zie je hoeveel entiteiten die rol kan bedienen.
5. **Opslaan.**

Beheerders mogen alle bedienbare entiteiten; voor hen hoef je niets in te stellen.

Wie een entiteit mag bedienen, mag ook de toestand ervan zien (via `status`, het paneel en de
keuzelijst van `/ha`).

## a. Bedieningsknoppen

Een gewone knop, maar met `entity_id` en `action` in plaats van `custom_id`:

```yaml
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "Iedereen is weg, maar de woonkamerlamp brandt nog"
  data:
    buttons:
      - {label: "Lamp uit", entity_id: light.woonkamer, action: turn_off, style: danger, emoji: "💡"}
      - {label: "Laat maar", custom_id: lamp_negeer}
```

- Je kunt bedieningsknoppen en gewone knoppen in één bericht mengen.
- Na een klik voert Discord Plus de actie uit en ziet de klikker de nieuwe toestand, bijvoorbeeld
  "✅ 💡 Woonkamer: uit".
- Mag de klikker die entiteit niet bedienen, dan "⛔ Geen toegang tot deze bediening".
- De actie moet bij het domein passen; anders weigert HA de actie al bij het versturen.

## b. Bedieningspaneel

Een bericht met de toestand van maximaal 24 entiteiten en per entiteit een knop.

```yaml
action: discord_plus.send_control_panel
data:
  channel_id: "123456789012345678"
  title: Woonkamer
  entities:
    - light.woonkamer
    - light.leeslamp
    - switch.tv
    - scene.filmavond
    - cover.rolluik_voor
```

In Discord ziet dat er zo uit:

```text
🎛️ Woonkamer
💡 Woonkamer: aan
💡 Leeslamp: uit
🔌 TV: aan
🎬 Filmavond
🪟 Rolluik voor: open
[💡 Woonkamer] [💡 Leeslamp] [🔌 TV] [🎬 Filmavond] [🪟 Rolluik voor]
[🔄 Vernieuw]
```

- Een knop doet de logische actie: schakelen (`toggle`) bij lampen, schakelaars, gordijnen;
  starten bij scènes en scripts; drukken bij knoppen; afspelen/pauzeren bij mediaspelers;
  vergrendelen of ontgrendelen bij sloten, afhankelijk van de huidige toestand.
- Groen = aan, open of speelt; grijs = uit; rood = slot niet op slot; blauw = scène, knop.
- Na elke klik werkt het bericht zichzelf bij. Is er buiten Discord iets veranderd? Klik op
  **🔄 Vernieuw**.
- Iedereen in het kanaal ziet de toestand. Bedienen kan alleen wie er rechten op heeft. Kies dus
  een kanaal waar alleen de juiste mensen in zitten.
- Het paneel blijft werken na een herstart. Wil je een ander paneel? Stuur een nieuw en verwijder
  het oude bericht in Discord.

Tip: zet het paneel in een eigen kanaal en maak het bericht vast (Bericht vastmaken).

## c. Het slash-commando `/ha`

### Aanzetten

1. Zijbalkpaneel → tabblad **Instellingen** → vink **/ha aanzetten op mijn Discord-servers** aan →
   **Opslaan**.
2. In Discord kan het tot een minuut duren voordat `/ha` verschijnt. Druk eventueel op Ctrl+R om
   Discord te verversen.

Alleen `/ha` wordt aangemaakt; andere commando's van je bot blijven staan. Uitzetten verwijdert
alleen `/ha`.

### Gebruiken

Typ `/ha` in een kanaal van je server:

- **entiteit**: begin te typen; de keuzelijst toont alleen wat jij mag bedienen (max. 25
  resultaten, zoek op naam of `entity_id`);
- **actie** (optioneel): bijvoorbeeld *Schakel*, *Aan*, *Uit*, *Druk*, *Vergrendel*. Laat je het
  leeg, dan krijg je de **status**.

Het antwoord ziet alleen jij, bijvoorbeeld "✅ 💡 Leeslamp: aan".

### Goed om te weten
- `/ha` werkt alleen op servers, niet in privéberichten.
- Verschijnt `/ha` niet? De bot moet uitgenodigd zijn met de scope `applications.commands`
  (zie [Installeren, stap 2](01-installatie.md#stap-2-de-bot-aan-je-server-toevoegen)). In het
  HA-logboek staat dan "Kan /ha niet instellen op server …".
- Bot aan een **nieuwe server** toegevoegd? Herlaad Discord Plus (Apparaten & diensten →
  Discord Plus → ⋮ → Opnieuw laden), dan komt `/ha` daar ook.
- Je kunt in Discord zelf beperken wie `/ha` ziet: Serverinstellingen → Integraties → je bot →
  `/ha`. Dat staat los van de rechten in HA; die gelden altijd.

## Logboek en automatiseringen

- Elke uitgevoerde actie staat in het **logboek** van HA bij die entiteit, bijvoorbeeld
  "jan (Discord) koos 'Schakel'".
- Elke geslaagde bediening geeft ook het event `discord_plus_klik`, met extra `entity_id` en
  `action`. Zo kun je er ook automatiseringen op laten reageren, bijvoorbeeld een melding als
  iemand via Discord de voordeur opent:

```yaml
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      entity_id: lock.voordeur
      action: unlock
actions:
  - action: notify.mobile_app_telefoon
    data:
      message: "Voordeur geopend via Discord door {{ trigger.event.data.user_name }}"
```
