# 4. Rechten: beheerders en rollen

Standaard mogen alleen **beheerders** iets doen. Anderen geef je rechten via hun **Discord-rol**.
Alles behalve de beheerders stel je in in het zijbalkpaneel **Discord Plus**.

## Het zijbalkpaneel

Klik in HA links op **Discord Plus** (schild-icoon). Alleen HA-beheerders zien dit paneel.
Het heeft drie tabbladen:

| Tabblad | Wat |
|---|---|
| **Knoppen** | Welke rol op welke knop (`custom_id`) mag drukken |
| **Entiteiten** | Welke rol welke HA-entiteiten mag bedienen (zie [5. Bedienen](05-bedienen.md)) |
| **Instellingen** | Beheerders en het slash-commando `/ha` |

Klik na wijzigen op **Opslaan**. Het werkt meteen, zonder herstart. Wijzigingen in alle drie de
tabbladen gaan in één keer mee.

## Beheerders

Beheerders zijn Discord-**gebruikers** (op ID) die:
- op **alle** knoppen mogen drukken, ook in privéberichten;
- **alle** ondersteunde entiteiten mogen bedienen, ook sloten en gordijnen.

Je stelt ze in op het tabblad **Instellingen**, of bij de integratie (Apparaten & diensten →
Discord Plus → **Configureren**). Minstens één beheerder is verplicht. Meerdere ID's scheid je
met komma's.

Discord-beheerders van je server zijn niet automatisch beheerders in Discord Plus, en
HA-beheerders ook niet. Het gaat alleen om de ID's in deze lijst.

## Rechten per rol op knoppen

Tabblad **Knoppen**:

1. Kies onder de tabel een rol bij **Kies een rol…** en klik op **Rol toevoegen**. De lijst
   toont de rollen van alle servers waar de bot in zit. Rollen van bots en integraties staan er
   niet bij.
2. Vink per knop aan of die rol hem mag gebruiken. De kolommen zijn alle knoppen die Discord Plus
   ooit verstuurd heeft. Een nieuwe knop verschijnt hier pas nadat hij één keer verstuurd is.
3. Of gebruik **Extra patronen** om een hele groep in één keer vrij te geven:
   - `was_*` = alle knoppen die met `was_` beginnen (ook toekomstige);
   - `?` = precies één willekeurig teken;
   - meerdere patronen: komma-gescheiden.
   Knoppen die via een patroon al mogen, zijn grijs aangevinkt.
4. **Opslaan.**

Iemand mag een knop gebruiken als die persoon beheerder is, **of** minstens één rol heeft die
de knop mag. Rol weg in Discord? Dan staat er "niet (meer) gevonden in Discord" en kun je de
regel verwijderen.

**Rollen in Discord** zelf maak en verdeel je in Discord: Serverinstellingen → Rollen.
Bijvoorbeeld een rol "Huisgenoten" die je aan je huisgenoten geeft.

## Rechten per rol op entiteiten

Zie [5. Bedienen, Rechten instellen](05-bedienen.md#rechten-instellen).

## Wat gebeurt er als iemand geen recht heeft?

- Bij een knop: alleen die persoon ziet "⛔ Geen toegang tot deze knop. Jouw Discord-ID is …".
  Er komt geen event in HA. In het HA-logboek (Instellingen → Systeem → Logboeken) staat een
  waarschuwing met naam, ID en rollen.
- Bij `/ha`: "⛔ Geen toegang" en de entiteit staat niet in de keuzelijst.

Handig: laat iemand op een knop drukken, dan kan die persoon je zijn ID sturen.

## Veiligheid in het kort

- Knoppen zijn niet na te maken: Discord stuurt alleen klikken op knoppen die de bot zelf heeft
  verstuurd.
- Rollen komen rechtstreeks van Discord bij elke klik; iemand kan zichzelf geen rol geven zonder
  de rechten daarvoor op je server.
- Wie een rol mag uitdelen in je Discord-server, bepaalt dus indirect wie in HA iets mag. Geef
  het recht "Rollen beheren" alleen aan mensen die je vertrouwt.
