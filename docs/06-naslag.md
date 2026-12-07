# 6. Naslag

## Acties

### `notify.<naam>`

| Veld | Type | Uitleg |
|---|---|---|
| `message` | tekst | Max. 2000 tekens; langer wordt afgekapt |
| `target` | lijst | Kanaal- of gebruikers-ID's (verplicht) |
| `data.images` | lijst | Bestandspaden, moeten toegestaan zijn (`allowlist_external_dirs`) |
| `data.urls` | lijst | Te downloaden bijlagen, max. 8 MB per stuk, moeten toegestaan zijn (`allowlist_external_urls`) |
| `data.verify_ssl` | ja/nee | SSL controleren bij downloaden (standaard ja) |
| `data.embed` | object | `title`, `description`, `color`, `url`, `fields`, `footer`, `author`, `thumbnail`, `image` |
| `data.buttons` | lijst | Zie [Knop](#knop) |

### `discord_plus.send_message`

| Veld | Verplicht | Type | Uitleg |
|---|---|---|---|
| `channel_id` | ja | tekst of lijst | Kanaal- of gebruikers-ID('s) |
| `message` | ja | tekst | Max. 2000 tekens |
| `buttons` | nee | lijst | Zie [Knop](#knop) |
| `images` | nee | lijst | Zoals hierboven |
| `urls` | nee | lijst | Zoals hierboven |
| `verify_ssl` | nee | ja/nee | Standaard ja |
| `embed` | nee | object | Zoals hierboven |

Antwoord (met `response_variable`): `message_id` (eerste bericht) en `message_ids` (allemaal).

### `discord_plus.send_control_panel`

| Veld | Verplicht | Type | Uitleg |
|---|---|---|---|
| `channel_id` | ja | tekst of lijst | Kanaal-ID('s) |
| `entities` | ja | lijst | 1 tot 24 entiteiten uit de [bedienbare domeinen](05-bedienen.md#wat-kan-bediend-worden) |
| `title` | nee | tekst | Kop van het paneel (standaard "Bediening", max. 200 tekens) |

Antwoord: `message_id` en `message_ids`.

### Knop

| Veld | Uitleg |
|---|---|
| `label` | Verplicht, 1 tot 80 tekens |
| `custom_id` | 1 tot 100 tekens, mag niet met `dp:` beginnen |
| `entity_id` + `action` | In plaats van `custom_id`: bedieningsknop. Actie moet bij het domein passen. |
| `style` | `primary`, `secondary` (standaard), `success`, `danger` |
| `emoji` | Optioneel |

Max. 25 knoppen per bericht, 5 per rij.

## Event `discord_plus_klik`

| Veld | Altijd | Uitleg |
|---|---|---|
| `custom_id` | ja | Bij bediening: `dp:<actie>:<entity_id>` |
| `label` | ja | Tekst van de knop (bij bediening de naam van de actie) |
| `user_id` | ja | Discord-ID van wie klikte (tekst) |
| `user_name` | ja | Discord-gebruikersnaam |
| `roles` | ja | Lijst rol-ID's (tekst), leeg in een DM |
| `channel_id` | ja | Kanaal waar geklikt werd |
| `message_id` | ja | Bericht waaronder geklikt werd; `null` bij `/ha` |
| `entity_id` | alleen bediening | Bediende entiteit |
| `action` | alleen bediening | Uitgevoerde actie |

Alleen toegestane klikken geven een event. Een `status`-vraag via `/ha` en de knop 🔄 Vernieuw
geven geen event.

## Bedieningsacties

| Actie | Naam in Discord | Domeinen |
|---|---|---|
| `status` | Status | alle bedienbare |
| `toggle` | Schakel | light, switch, input_boolean, fan, automation, cover |
| `turn_on` | Aan | light, switch, input_boolean, fan, automation, scene, script, media_player |
| `turn_off` | Uit | light, switch, input_boolean, fan, automation, media_player |
| `press` | Druk | button, input_button |
| `media_play_pause` | Afspelen/pauze | media_player |
| `open_cover` / `close_cover` / `stop_cover` | Open / Sluit / Stop | cover |
| `lock` / `unlock` | Vergrendel / Ontgrendel | lock |

Een actie wacht maximaal 15 seconden op HA; duurt het langer, dan krijg je "Home Assistant
reageerde niet op tijd" (de actie kan dan nog wel doorgaan).

## Instellingen

| Waar | Instelling | Uitleg |
|---|---|---|
| Integratie toevoegen | Beheerders | Discord-gebruikers-ID's, komma-gescheiden, minstens één |
| Integratie toevoegen | Naam notify-service | Wordt `notify.<naam>`; later wijzigen = integratie verwijderen en opnieuw toevoegen |
| Integratie toevoegen | Bot-token | Leeg = overnemen van de officiële Discord-integratie |
| Integratie → Configureren | Beheerders | Zelfde lijst als in het paneel |
| Paneel → Knoppen | Rechten per rol | Toegestane `custom_id`'s en patronen (`*`, `?`) |
| Paneel → Entiteiten | Rechten per rol | Domeinen, ruimtes, labels, losse entiteiten, gevoelig ja/nee |
| Paneel → Instellingen | Beheerders, `/ha` | `/ha` aan/uit |

Er kan maar één Discord Plus (één bot) tegelijk ingesteld zijn.

## Limieten

| | |
|---|---|
| Berichttekst | 2000 tekens |
| Bijlage via URL | 8 MB |
| Knoppen per bericht | 25 (5 rijen van 5) |
| Knop-label | 80 tekens |
| `custom_id` | 100 tekens (bij bedieningsknoppen telt `dp:<actie>:` mee) |
| Entiteiten per bedieningspaneel | 24 |
| Resultaten in de keuzelijst van `/ha` | 25 |

## Wat de bot van Discord nodig heeft

| | Nodig voor |
|---|---|
| Scope `bot` | Alles |
| Scope `applications.commands` | `/ha` |
| View Channels, Send Messages | Berichten |
| Embed Links | Embeds |
| Attach Files | `images` en `urls` |
| Read Message History | Aanbevolen |
| Privileged Gateway Intents | **Geen** |
