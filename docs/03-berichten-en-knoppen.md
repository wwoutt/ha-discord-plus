# 3. Berichten, knoppen en events

## Twee manieren om te versturen

| | `notify.<naam>` | `discord_plus.send_message` |
|---|---|---|
| Waarvoor | Bestaande automatiseringen, compatibel met de officiële integratie | Nieuwe automatiseringen |
| Ontvanger | `target`: lijst met kanaal- of gebruikers-ID's | `channel_id`: één ID of een lijst |
| Extra's | onder `data:` (`images`, `urls`, `verify_ssl`, `embed`, `buttons`) | direct als velden |
| Geeft terug | niets | `message_id` (en `message_ids` bij meerdere ontvangers) |

Ze versturen precies hetzelfde. Kies `send_message` als je het bericht-ID nodig hebt, bijvoorbeeld
om alleen op klikken onder **dat** bericht te wachten (zie het voorbeeld verderop).

```yaml
# notify-stijl
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "Iemand staat voor de deur"
  data:
    images: ["/config/www/deurbel.jpg"]
    buttons:
      - {label: "Doe open", custom_id: deur_open, style: success}

# send_message-stijl
action: discord_plus.send_message
data:
  channel_id: "123456789012345678"
  message: "Iemand staat voor de deur"
  images: ["/config/www/deurbel.jpg"]
  buttons:
    - {label: "Doe open", custom_id: deur_open, style: success}
response_variable: bericht   # bericht.message_id
```

### Naar een kanaal of een persoon
- **Kanaal**: het kanaal-ID. De bot moet in dat kanaal mogen schrijven.
- **Privébericht (DM)**: het gebruikers-ID. Dat lukt alleen als die persoon in een server met de
  bot zit en DM's van serverleden toestaat. In een DM heeft niemand rollen: daar werken knoppen
  alleen voor [beheerders](04-rechten.md).

### Afbeeldingen en bijlagen
- `images`: paden op je HA-systeem, bijvoorbeeld `/config/www/foto.jpg`. HA staat standaard alleen
  `/config/www` en je mediamappen toe. Andere mappen voeg je toe in `configuration.yaml`:
  ```yaml
  homeassistant:
    allowlist_external_dirs:
      - /config/snapshots
  ```
- `urls`: bestanden die Discord Plus eerst downloadt (max. 8 MB per bestand), bijvoorbeeld een
  camerabeeld. De URL moet toegestaan zijn:
  ```yaml
  homeassistant:
    allowlist_external_urls:
      - http://192.168.1.20/snapshot.jpg
  ```
  `verify_ssl: false` als het een eigen certificaat heeft.
- Een pad of URL die niet mag, wordt overgeslagen met een melding in het logboek; de rest van het
  bericht gaat wel.

### Embed
Een opgemaakt blok, zoals bij de officiële integratie:

```yaml
embed:
  title: "Printer"
  description: "Print klaar na 3 uur en 12 minuten"
  color: 3066993          # decimaal getal, hier groen
  url: "https://example.com"
  fields:
    - {name: "Filament", value: "42 g", inline: true}
  footer: {text: "Home Assistant"}
  image: {url: "attachment://foto.jpg"}   # verwijst naar een bijlage uit images
```

## Knoppen

Elke knop heeft:

| Veld | Verplicht | Uitleg |
|---|---|---|
| `label` | ja | Tekst op de knop (max. 80 tekens) |
| `custom_id` | ja* | Interne naam (max. 100 tekens), komt terug in het event. Kies een vast voorvoegsel per automatisering, bijvoorbeeld `was_herinner` en `was_klaar`; dat maakt [rechten](04-rechten.md) met patronen (`was_*`) makkelijk. Mag niet met `dp:` beginnen. |
| `style` | nee | `primary` (blauw), `secondary` (grijs, standaard), `success` (groen), `danger` (rood) |
| `emoji` | nee | Bijvoorbeeld `"✅"` |

\* Of in plaats daarvan `entity_id` + `action` voor een **bedieningsknop**, zie
[5. Bedienen](05-bedienen.md#a-bedieningsknoppen).

Maximaal 25 knoppen per bericht, 5 per rij; ze worden automatisch verdeeld.

Knoppen blijven werken zolang het bericht bestaat, ook na een herstart van HA. Er kan dus vaker
op geklikt worden; elke toegestane klik is een nieuw event.

## Het event `discord_plus_klik`

Bij elke toegestane klik:

```yaml
event_type: discord_plus_klik
data:
  custom_id: was_herinner
  label: "Herinner me over 30 min"
  user_id: "111111111111111111"
  user_name: "jan"
  roles: ["222222222222222222"]      # rol-ID's van wie klikte (leeg in een DM)
  channel_id: "123456789012345678"
  message_id: "333333333333333333"
```

Wie niet mag klikken, krijgt "⛔ Geen toegang" en er komt **geen** event. Je automatisering hoeft
dus zelf niet te controleren wie klikte (het mag wel, met `user_id` of `roles`).

## Voorbeelden

### Eenvoudig: reageren op een knop

```yaml
alias: Wasmachine uitgehaald
triggers:
  - trigger: event
    event_type: discord_plus_klik
    event_data:
      custom_id: was_klaar
actions:
  - action: input_boolean.turn_off
    target:
      entity_id: input_boolean.was_in_machine
```

### Versturen en wachten op een antwoord op dát bericht

Handig als dezelfde knoppen in meerdere berichten staan: je reageert alleen op het nieuwste.

```yaml
alias: Wasmachine klaar
mode: restart
triggers:
  - trigger: state
    entity_id: sensor.wasmachine_status
    to: "klaar"
actions:
  - action: discord_plus.send_message
    data:
      channel_id: "123456789012345678"
      message: "🧺 De wasmachine is klaar"
      buttons:
        - {label: "Herinner me over 30 min", custom_id: was_herinner, style: primary, emoji: "⏰"}
        - {label: "Uitgehaald", custom_id: was_klaar, style: success, emoji: "✅"}
    response_variable: bericht
  - wait_for_trigger:
      - trigger: event
        event_type: discord_plus_klik
        event_data:
          message_id: "{{ bericht.message_id }}"
    timeout: "04:00:00"
    continue_on_timeout: false
  - choose:
      - conditions: "{{ wait.trigger.event.data.custom_id == 'was_herinner' }}"
        sequence:
          - delay: "00:30:00"
          - action: notify.discord
            data:
              target: ["123456789012345678"]
              message: "⏰ Niet vergeten: de was zit nog in de machine"
      - conditions: "{{ wait.trigger.event.data.custom_id == 'was_klaar' }}"
        sequence:
          - action: notify.discord
            data:
              target: ["123456789012345678"]
              message: "👍 {{ wait.trigger.event.data.user_name }} heeft de was eruit gehaald"
```

### Alleen bepaalde personen laten bevestigen

Normaal regel je dat met [rechten](04-rechten.md). Wil je het in één automatisering extra
afdwingen, dan kan dat met een conditie:

```yaml
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.user_id in ['111111111111111111'] }}"
```
