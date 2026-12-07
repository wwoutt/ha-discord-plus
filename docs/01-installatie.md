# 1. Installeren vanaf nul

Dit hoofdstuk is voor wie nog geen Discord-integratie in Home Assistant heeft. Gebruik je de
officiële Discord-integratie al? Ga dan naar [2. Overstappen](02-overstappen.md).

**Je hebt nodig:**
- Home Assistant **2026.11 of nieuwer**;
- [HACS](https://hacs.xyz) (aanrader) of toegang tot de map `/config` van HA;
- een Discord-server waar jij de rechten "Server beheren" hebt.

Duur: ongeveer 15 minuten.

---

## Stap 1. Een Discord-bot maken

1. Ga naar de [Discord Developer Portal](https://discord.com/developers/applications) en log in.
2. Klik op **New Application**, geef een naam (bijvoorbeeld "Thuis") en bevestig.
   Deze naam en het icoon zie je later in Discord terug.
3. Open links het tabblad **Bot**.
   - Klik op **Reset Token**, bevestig, en **kopieer het token**. Je ziet het maar één keer. Bewaar
     het tijdelijk op een veilige plek; je hebt het in stap 4 nodig.
   - Bij **Privileged Gateway Intents** hoef je **niets** aan te zetten. Discord Plus heeft ze niet nodig.
   - Zet **Public Bot** gerust uit, dan kan alleen jij de bot aan een server toevoegen.

> **Het bot-token is een wachtwoord.** Zet het nooit in een chat, schermafbeelding, forum of
> Git-repository. Uitgelekt? Klik opnieuw op **Reset Token** en volg
> [Token vervangen](07-problemen.md#bot-token-vervangen).

## Stap 2. De bot aan je server toevoegen

1. Open in de Developer Portal het tabblad **OAuth2** → **URL Generator**.
2. Vink bij **Scopes** aan:
   - `bot`
   - `applications.commands` (nodig voor `/ha`)
3. Vink bij **Bot Permissions** aan:
   - View Channels
   - Send Messages
   - Embed Links
   - Attach Files
   - Read Message History
4. Kopieer de URL onderaan, open hem in je browser, kies je server en klik op **Autoriseren**.

De bot staat nu (offline) in de ledenlijst van je server. Hij komt online zodra Discord Plus draait.

Wil je dat de bot maar in één kanaal mag schrijven? Geef hem dan geen rechten op serverniveau,
maar alleen in dat kanaal (kanaalinstellingen → Machtigingen → de rol van de bot toevoegen).

## Discord-ID's kopiëren

Discord Plus werkt met ID's: lange getallen zoals `123456789012345678`. Zo kopieer je ze:

1. Discord → **Gebruikersinstellingen** (tandwiel) → **Geavanceerd** → zet **Ontwikkelaarsmodus** aan.
2. Daarna:
   - **jouw eigen ID**: rechtsklik op je naam (of profielfoto) → **Gebruikers-ID kopiëren**;
   - **kanaal-ID**: rechtsklik op het kanaal → **Kanaal-ID kopiëren**;
   - **rol-ID** heb je niet nodig; rollen kies je in het zijbalkpaneel op naam.

Op de telefoon: lang drukken in plaats van rechtsklikken.

## Stap 3. Discord Plus installeren

**Via HACS (aanrader):**
1. HACS → ⋮ (rechtsboven) → **Custom repositories**.
2. Repository: `https://github.com/wwoutt/ha-discord-plus`, type **Integration** → **Add**.
3. Zoek **Discord Plus** in HACS, klik **Download**.
4. Herstart Home Assistant (Instellingen → Systeem → ⏻ → Herstarten).

**Handmatig:**
1. Download de repository (Code → Download ZIP) en pak hem uit.
2. Kopieer de map `custom_components/discord_plus` naar `/config/custom_components/discord_plus`
   (maak `custom_components` aan als die nog niet bestaat).
3. Herstart Home Assistant.

## Stap 4. De integratie toevoegen

1. Instellingen → **Apparaten & diensten** → **Integratie toevoegen** → zoek **Discord Plus**.
2. Vul in:

   | Veld | Wat |
   |---|---|
   | **Beheerders** | Jouw Discord-gebruikers-ID. Meerdere? Komma-gescheiden: `111..., 222...`. Beheerders mogen alle knoppen gebruiken en alles bedienen. |
   | **Naam notify-service** | Bijvoorbeeld `Discord`. Wordt de actie `notify.discord` (kleine letters, spaties worden `_`). |
   | **Bot-token** | Het token uit stap 1. |

3. **Verzenden.** Discord Plus test het token. Gaat het mis, zie
   [Problemen oplossen](07-problemen.md).

De bot komt nu online in Discord en in de zijbalk van HA verschijnt **Discord Plus**
(alleen voor HA-beheerders).

## Stap 5. Testen

1. Ontwikkelhulpmiddelen → **Acties**, kies **Discord Plus: Bericht met knoppen versturen**, ga
   naar YAML-modus en plak (met jouw kanaal-ID):

   ```yaml
   action: discord_plus.send_message
   data:
     channel_id: "123456789012345678"
     message: "Test vanuit Home Assistant"
     buttons:
       - label: "Druk mij"
         custom_id: test_knop
         style: success
   ```

2. Open in een tweede tabblad Ontwikkelhulpmiddelen → **Events**, vul bij "Luisteren naar events"
   `discord_plus_klik` in en klik **Begin met luisteren**.
3. Klik in Discord op **Druk mij**. Je ziet "✅ Ontvangen: Druk mij" (alleen voor jou), en in HA
   verschijnt het event met onder meer `custom_id: test_knop` en jouw `user_id`.

Werkt dat? Dan is alles klaar. Verder met:
- [3. Berichten, knoppen en events](03-berichten-en-knoppen.md): automatiseringen bouwen;
- [4. Rechten](04-rechten.md): anderen laten klikken;
- [5. Bedienen](05-bedienen.md): lampen en meer bedienen vanuit Discord.
