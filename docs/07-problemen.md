# 7. Problemen oplossen, token vervangen, verwijderen

## Eerst: kijk in het logboek

Instellingen → Systeem → **Logboeken**, zoek op `discord_plus`. Meer details:

```yaml
# configuration.yaml
logger:
  logs:
    custom_components.discord_plus: debug
```

Herstart HA daarna. Zet het later weer terug: debug-logging is druk.

## Bij het toevoegen van de integratie

| Melding | Oplossing |
|---|---|
| **Ongeldig bot-token** | Token verkeerd gekopieerd of intussen gereset. Maak een nieuw token (Developer Portal → Bot → Reset Token). |
| **Kan Discord niet bereiken** | HA heeft geen internet of Discord heeft een storing. Probeer het later opnieuw. |
| **Geen token gevonden** | Je liet het token leeg, maar er is geen officiële Discord-integratie om het van over te nemen. Vul het token in. |
| **Vul minstens één numeriek Discord-gebruikers-ID in** | Bij Beheerders moet een ID staan (alleen cijfers), geen naam. Zie [ID's kopiëren](01-installatie.md#discord-ids-kopiëren). |
| **Is al ingesteld** | Er kan maar één Discord Plus zijn. |

## Berichten

| Probleem | Oorzaak en oplossing |
|---|---|
| Melding **"Discord Plus: oude Discord-integratie nog actief"** | De officiële Discord-integratie bestaat nog. Verwijder die en herlaad Discord Plus ([Overstappen, stap 4](02-overstappen.md#stap-4-de-oude-integratie-verwijderen)). |
| `notify.<naam>` bestaat niet | Zelfde oorzaak als hierboven, of Discord Plus is niet geladen. Kijk bij Apparaten & diensten. |
| "Versturen naar Discord mislukt: 403 … Missing Access / Missing Permissions" | De bot mag niet in dat kanaal (of geen bijlagen/embeds). Geef de bot de [nodige rechten](06-naslag.md#wat-de-bot-van-discord-nodig-heeft) in dat kanaal. |
| In het logboek: "Kanaal/gebruiker niet gevonden" | Verkeerd ID, of de bot zit niet in die server. Kopieer het ID opnieuw. |
| Afbeelding ontbreekt, logboek: "Pad niet toegestaan" | Voeg de map toe aan `allowlist_external_dirs` ([uitleg](03-berichten-en-knoppen.md#afbeeldingen-en-bijlagen)). |
| Bijlage ontbreekt, logboek: "URL niet toegestaan" of "Bijlage te groot" | Voeg de URL toe aan `allowlist_external_urls`; max. 8 MB. |
| DM komt niet aan | De ontvanger moet een server met de bot delen en DM's van serverleden toestaan. |
| "Ongeldige knoppen" | Zie de knopvelden in de [naslag](06-naslag.md#knop). Vaak: `custom_id` én `entity_id` tegelijk, of een actie die niet bij het domein past. |

## Klikken en bedienen

| Probleem | Oorzaak en oplossing |
|---|---|
| "⛔ Geen toegang …" | Die persoon is geen beheerder en heeft geen rol met recht op die knop of entiteit. Stel het in in het [paneel](04-rechten.md). Het ID staat in de melding. |
| Discord zegt **"Deze interactie is mislukt"** | Discord Plus draait niet (HA herstart, integratie uit of verwijderd) of reageerde niet binnen 3 seconden. Controleer of Discord Plus geladen is. |
| Klik werkt, maar mijn automatisering start niet | Controleer de `custom_id` in je trigger (hoofdlettergevoelig). Luister in Ontwikkelhulpmiddelen → Events naar `discord_plus_klik` om te zien wat er binnenkomt. |
| "⚠️ Mislukt: …" na een bediening | HA kon de actie niet uitvoeren, bijvoorbeeld omdat het apparaat niet bereikbaar is. De rest van de melding zegt waarom. |
| Bedieningspaneel loopt achter | Klik op 🔄 Vernieuw. Het paneel werkt alleen bij na een klik. |
| Een rol ziet een entiteit niet in `/ha` | Kijk op het tabblad Entiteiten bij die rol. Sloten en gordijnen tellen via domein, ruimte of label alleen mee met "Ook gevoelige domeinen". |

## `/ha`

| Probleem | Oplossing |
|---|---|
| `/ha` verschijnt niet | 1. Staat het aan (paneel → Instellingen)? 2. Ververs Discord (Ctrl+R). 3. Logboek: "Kan /ha niet instellen op server …" betekent dat de bot opnieuw uitgenodigd moet worden met de scope `applications.commands` ([zo](01-installatie.md#stap-2-de-bot-aan-je-server-toevoegen)); herlaad daarna Discord Plus. |
| `/ha` ontbreekt op een nieuwe server | Herlaad Discord Plus. |
| "⛔ /ha staat uit in Home Assistant." | Zet het aan in het paneel, of verwijder het commando door het nog eens aan en uit te zetten. |
| `/ha` staat er nog na het verwijderen van Discord Plus | Zie [Discord Plus verwijderen](#discord-plus-verwijderen). |

## Het zijbalkpaneel

| Probleem | Oplossing |
|---|---|
| Ik zie **Discord Plus** niet in de zijbalk | Alleen HA-beheerders zien het. Ververs de pagina na installeren. Staat het verborgen? Profiel → Zijbalk wijzigen. |
| "Kon de rollen niet ophalen uit Discord" | Discord tijdelijk onbereikbaar. Ververs na een minuut. Bestaande regels blijven werken. |
| "niet (meer) gevonden in Discord" bij een rol | De rol is in Discord verwijderd. Verwijder de regel. |
| Mijn knop staat niet in de tabel | Knoppen verschijnen pas nadat Discord Plus ze een keer verstuurd heeft. Gebruik tot dan een patroon. |

## Bot-token vervangen

Na **Reset Token** in de Developer Portal (bijvoorbeeld omdat het uitgelekt is) werkt het oude
token niet meer.

1. Apparaten & diensten → **Discord Plus** → ⋮ → **Opnieuw laden**.
2. HA ziet dat het token niet meer werkt en toont **Opnieuw authenticeren** (bij Apparaten &
   diensten of als melding). Klik erop.
3. Plak het nieuwe token en bevestig.

Beheerders, rechten, `/ha` en de notify-actie blijven zoals ze waren.

## Updaten

Via HACS: bij een nieuwe versie verschijnt een update (Instellingen → Updates of in HACS).
Installeer hem en herstart HA. Handmatig: vervang de map `custom_components/discord_plus` en herstart.

## Discord Plus verwijderen

1. **Gebruik je `/ha`?** Zet het eerst uit: paneel → Instellingen → vinkje uit → Opslaan. Anders
   blijft `/ha` in Discord staan zonder dat er iets op reageert.
2. Apparaten & diensten → **Discord Plus** → ⋮ → **Verwijderen**.
3. HACS → Discord Plus → ⋮ → **Verwijderen**, en herstart HA. (Handmatig: map
   `custom_components/discord_plus` weghalen en herstarten.)
4. Optioneel in Discord: de bot van je server verwijderen, en in de Developer Portal het token
   resetten of de applicatie verwijderen.

Toch `/ha` vergeten uit te zetten? Installeer Discord Plus tijdelijk opnieuw (met hetzelfde
bot-token) en zet `/ha` aan en weer uit.
