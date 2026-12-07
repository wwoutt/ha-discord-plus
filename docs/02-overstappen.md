# 2. Overstappen van de officiële Discord-integratie

Gebruik je nu de standaard Discord-integratie van Home Assistant? Dan kun je overstappen
**zonder je automatiseringen aan te passen**: Discord Plus neemt je bot-token over en levert
dezelfde `notify.<naam>`-actie met dezelfde velden. Daarna kun je er knoppen aan toevoegen.

**Wat blijft hetzelfde**
- dezelfde bot, dus dezelfde naam en hetzelfde icoon in Discord;
- `notify.<naam>` met `message`, `target` (kanaal- of gebruikers-ID's) en `data` met `images`,
  `urls`, `verify_ssl` en `embed`.

**Wat er bij komt**
- `data.buttons` in dezelfde notify-actie, de actie `discord_plus.send_message`, rechten,
  bediening en `/ha`.

**Let op**
- Gebruik je bij de officiële integratie **notify-entiteiten** (de actie `notify.send_message`
  met een `entity_id`)? Die heeft Discord Plus niet. Zet zulke acties om naar `notify.<naam>` met
  `target`, of naar `discord_plus.send_message`.
- Discord Plus heeft HA **2026.11 of nieuwer** nodig.

---

## Stap 1. Kijk hoe je notify-actie heet

Instellingen → Apparaten & diensten → **Discord** → noteer de naam van de vermelding.
In je automatiseringen zie je de actie terug als bijvoorbeeld `notify.discord` of
`notify.home_assistant`. Die naam houd je straks aan.

## Stap 2. Discord Plus installeren

Zoals in [1. Installeren, stap 3](01-installatie.md#stap-3-discord-plus-installeren): via HACS
(custom repository `https://github.com/wwoutt/ha-discord-plus`) of handmatig, en herstart HA.

## Stap 3. Discord Plus toevoegen, met het token van de oude integratie

Doe dit **voordat** je de oude integratie verwijdert: alleen dan kan Discord Plus het token overnemen.

1. Instellingen → Apparaten & diensten → **Integratie toevoegen** → **Discord Plus**.
2. Vul in:
   - **Beheerders**: je eigen Discord-gebruikers-ID (zie [ID's kopiëren](01-installatie.md#discord-ids-kopiëren));
   - **Naam notify-service**: staat al ingevuld met de naam van je oude integratie. Laat die staan,
     dan blijft de actie `notify.<dezelfde naam>`;
   - **Bot-token**: **leeg laten**. Discord Plus neemt het token van de oude integratie over en
     bewaart het zelf.
3. Verzenden.

Je krijgt nu een melding **"Discord Plus: oude Discord-integratie nog actief"**. Dat klopt:
zolang de oude integratie bestaat, laat Discord Plus de notify-actie aan de oude over, zodat er
geen twee acties met dezelfde naam zijn.

## Stap 4. De oude integratie verwijderen

1. Instellingen → Apparaten & diensten → **Discord** → ⋮ → **Verwijderen**.
2. Ga naar **Discord Plus** → ⋮ → **Opnieuw laden**.

De melding verdwijnt en `notify.<naam>` komt nu van Discord Plus. Je bestaande automatiseringen
werken gewoon door.

## Stap 5. Controleren

Ontwikkelhulpmiddelen → Acties → je notify-actie, bijvoorbeeld:

```yaml
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "Overgestapt op Discord Plus"
```

Komt het bericht aan? Klaar.

## Stap 6 (optioneel). `/ha` mogelijk maken

Wil je later het slash-commando `/ha` gebruiken? Je bot is waarschijnlijk ooit uitgenodigd met
alleen de scope `bot`. Nodig hem dan opnieuw uit met ook `applications.commands`, zoals in
[1. Installeren, stap 2](01-installatie.md#stap-2-de-bot-aan-je-server-toevoegen). Opnieuw
uitnodigen kan zonder hem eerst te verwijderen; zijn rollen en rechten blijven staan.

## Knoppen toevoegen aan bestaande meldingen

Een bestaande melding krijgt knoppen door `buttons` toe te voegen onder `data`:

```yaml
action: notify.discord
data:
  target: ["123456789012345678"]
  message: "De wasmachine is klaar"
  data:
    buttons:
      - {label: "Herinner me over 30 min", custom_id: was_herinner, style: primary, emoji: "⏰"}
      - {label: "Uitgehaald", custom_id: was_klaar, style: success, emoji: "✅"}
```

Hoe je op die knoppen reageert, staat in [3. Berichten, knoppen en events](03-berichten-en-knoppen.md).

## Terug naar de officiële integratie

1. Verwijder Discord Plus (Apparaten & diensten → Discord Plus → ⋮ → Verwijderen).
2. Voeg de officiële **Discord**-integratie weer toe met je bot-token.
3. Haal `buttons` weg uit je notify-acties: de officiële integratie kent dat veld niet.

Heb je `/ha` aangezet? Zet het eerst uit (zie [Verwijderen](07-problemen.md#discord-plus-verwijderen)).
