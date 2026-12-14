# Kinderboek

Productiesysteem voor hoogwaardige, volledig gepersonaliseerde kinderboeken.

**Stand van zaken:** de centrale opslag met versiebeheer en het interne *Production Lab* werken.
Je kunt er een boek mee **voorbereiden, vastleggen en beoordelen**. Het systeem **genereert zelf nog
niets**: er zijn geen AI-koppelingen, er is geen opmaak en geen PDF. Teksten schrijf je zelf; beelden
maak je buiten het systeem en importeer je met de hand. Zie [Voortgang](#voortgang).

Alle gegevens in dit project zijn fictief.

## Snel starten

Nodig: Python 3.11 of nieuwer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m kinderboek.demo          # optioneel: maakt een fictief voorbeeldproject aan
streamlit run app.py               # opent het Production Lab op http://localhost:8501
```

Tests draaien: `python -m pytest`

## Wat kun je er nu mee

| Menu | Scherm | Wat je er doet |
|------|--------|----------------|
| | Projecten | Boekprojecten aanmaken, openen, archiveren |
| Project | Overzicht | Voortgang per scène, wat ontbreekt er nog |
| Story Bible | Personalisatie | Gegevens van het (fictieve) kind, opdracht voorin het boek |
| | Verhaal en scènes | Verhaallijn; per scène de tekst en de gewenste illustratie |
| | Personages en wereld | Personages, locaties, objecten en de illustratiestijl |
| | Referentiebeelden | Voorbeeldbeelden importeren en aan onderdelen koppelen |
| Productie | Prompts | Prompts met versies; experimenteel of goedgekeurd voor productie |
| | Gegenereerde beelden | Beelden handmatig importeren met herkomst; één beeld per scène kiezen |
| Kwaliteit | Vergelijken | Beelden naast elkaar zetten (per onderdeel, per scène, hele boek) |
| | Beoordelen | Oordeel en scores per beeld; afwijkingen vastleggen |
| | Fouten | Alle geconstateerde fouten met afhandeling |
| Beheer | Versies en logboek | Momentopnamen van de hele Story Bible; wie deed wat wanneer |
| | Systeem | Waar staat de data, reservekopie maken, gegevens controleren |

## Hoe zit het in elkaar

```
Production Lab (Streamlit)        later: webshop, orchestrator, production engine
            \                          /
             v                        v
        kinderboek.core.Backend    <- de enige toegang tot de data
             |             |
     SQLite-database    afbeeldingen op schijf
```

De belangrijkste keuzes, met de reden erbij:

- **Eén backend voor alles.** Het Lab bevat alleen schermen. Alle regels en alle opslag zitten in
  `kinderboek.core`, dat niets van Streamlit weet. De latere webshop gebruikt dus exact dezelfde code
  en dezelfde data; het Lab kan geen apart productiesysteem worden.
- **SQLite plus bestanden.** Eén databasebestand en een map met afbeeldingen: niets te installeren,
  makkelijk te kopiëren. Overstappen naar een databaseserver kan later zonder de schermen te raken.
- **Opslaan maakt een nieuwe versie.** Oude versies blijven staan en zijn terug te zetten. Zo kun je
  altijd zien met welke beschrijving een beeld is gemaakt.
- **Niets wordt verwijderd.** Archiveren verbergt iets; afgekeurde beelden en mislukte generaties
  blijven bewaard, want daar leer je later het meest van.
- **Experimenteel en goedgekeurd zijn gescheiden.** Een prompt heeft hooguit één goedgekeurde
  productieversie; alle andere versies zijn experimenten.
- **Elk beeld heeft een herkomst:** bij welke scèneversie, met welke promptversie en instellingen.
- **Alles komt in een logboek.** Elke wijziging is één regel met tijd en naam.

De mappenstructuur en de werkafspraken staan in [CLAUDE.md](CLAUDE.md).

## Waar staat je data

In de map `data/` van dit project (database `kinderboek.db` en de map `files/`). Die map staat niet
in git. Een andere plek kies je met de omgevingsvariabele `KINDERBOEK_DATA_DIR`. Een reservekopie van
de database maak je in het scherm *Systeem*; neem voor een volledige kopie de hele datamap mee.

API-sleutels komen later uitsluitend via omgevingsvariabelen of een `.env`-bestand (staat in
`.gitignore`), nooit in de broncode.

## Voortgang

### Gebouwd en getest

- **Centrale backend** (`src/kinderboek/core/`): projecten, Story Bible met versies, scènes,
  prompts met statussen, beelden met herkomst, beoordelingen, fouten, momentopnamen, logboek.
- **Production Lab** (`src/kinderboek/lab/`): de dertien schermen uit de tabel hierboven.
- **Voorbeeldproject** (`python -m kinderboek.demo`): fictief, met getekende placeholders die
  duidelijk als "geen AI" zijn gemarkeerd.
- **Automatische tests** (`python -m pytest`): 131 tests, alle geslaagd. 104 voor opslag, versiebeheer
  en de regels van het datamodel (waaronder een test die het programma echt afsluit en opnieuw start)
  en 27 rooktests voor de schermen.
- **Eenmalige controle in een echte browser** (14 december 2026): een klikroute van 40 stappen door
  alle schermen, van project aanmaken tot reservekopie, is geslaagd. Na het stoppen en opnieuw starten
  van de applicatie stonden alle gegevens er nog. Het klikscript zit niet in deze repository.

### Nog niet gebouwd

- Koppelingen met taal- en beeldmodellen (er wordt niets gegenereerd).
- Opmaak en PDF: er komt nog geen boek uit het systeem.
- Orchestrator, production engine en automatische kwaliteitscontrole.
- Webshop, betalingen en drukwerk.

### Bekende beperkingen

- Bedoeld voor één gebruiker op één computer; er is geen login.
- Alleen getest op Linux met Python 3.13; nog niet op Windows of macOS.
- De schermen zijn alleen met rooktests afgedekt. Klikgedrag is één keer met de hand in een browser
  gecontroleerd; die controle zit niet in de automatische tests.
- In `tests/adversarial/` staan automatisch geschreven stresstests die niet zijn nagekeken. Ze wijzen
  op ongeveer 38 mogelijke zwakke plekken bij uitzonderlijke invoer. Geen daarvan is bevestigd en
  geen daarvan staat het maken van een boek in de weg. `python -m pytest` slaat deze map over.

### Voorgestelde volgende stap (nog niet akkoord)

De kortste weg naar een eerste compleet boek is **PDF-export**: het boek samenstellen uit de
scèneteksten en de gekozen beelden in één vaste opmaak. Tekst en beelden komen dan nog met de hand
in het systeem; daarna volgt als eerste automatisering het genereren van beelden via één beeldmodel.
