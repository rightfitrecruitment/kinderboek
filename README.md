# Kinderboek

Productiesysteem voor hoogwaardige, volledig gepersonaliseerde kinderboeken.

**Stand van zaken:** de centrale opslag met versiebeheer, het interne *Production Lab* en de
**opmaak met PDF-export** werken. Je kunt een boek voorbereiden, beoordelen, opmaken, als preview
bekijken en exporteren als twee drukklare PDF-bestanden (binnenwerk en omslag) voor een hardcover van
21 × 21 cm. Het systeem **genereert zelf nog niets**: er zijn geen AI-koppelingen. Teksten schrijf je
zelf; beelden maak je buiten het systeem en importeer je met de hand. Zie [Voortgang](#voortgang).

> **Eerst doen vóór het eerste echte boek:** de exacte PDF-maten van de drukker staan alleen in de
> besloten omgeving van Print API. Ze staan al ingevuld, maar tot jij ze daar hebt vergeleken en
> bevestigd, maakt het systeem wel previews en proeven, maar geen definitieve export. Zie
> [Maten van de drukker](#maten-van-de-drukker).

Alle gegevens in dit project zijn fictief.

## Snel starten

Nodig: Python 3.11 of nieuwer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m kinderboek.demo          # optioneel: fictief voorbeeldproject (onaf, om de schermen te leren kennen)
python -m kinderboek.demo_book     # optioneel: fictief voorbeeldboek dat compleet is (12 scènes, 24 pagina's)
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
| Boek | Opmaak en export | Het boek opmaken, als preview bekijken, controleren en exporteren als drukklare PDF |
| Beheer | Versies en logboek | Momentopnamen van de hele Story Bible; wie deed wat wanneer |
| | Systeem | Waar staat de data, reservekopie maken, gegevens controleren |

## Hoe zit het in elkaar

```
Production Lab (Streamlit)              later: webshop, orchestrator
        |            \                      /            |
        |             v                    v             |
        |     kinderboek.engine  (opmaak, controle, PDF) |
        |                      |                         |
        v                      v                         v
            kinderboek.core.Backend    <- de enige toegang tot de data
                  |             |
          SQLite-database    afbeeldingen en PDF-bestanden op schijf
```

De belangrijkste keuzes, met de reden erbij:

- **Eén backend voor alles.** Het Lab bevat alleen schermen. Alle regels en alle opslag zitten in
  `kinderboek.core`, dat niets van Streamlit weet. De latere webshop gebruikt dus exact dezelfde code
  en dezelfde data; het Lab kan geen apart productiesysteem worden.
- **Eén engine voor elk boek.** Opmaak, controle en PDF zitten in `kinderboek.engine`. Die heeft geen
  eigen opslag en geen eigen schermen: hij leest de scènes, teksten en gekozen illustraties uit de
  backend en legt een export daar ook weer vast. Het Lab roept dezelfde functies aan als later de
  webshop.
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

## Van scènes naar een drukklaar boek

Product: **Print API "Boek Hardcover 21 x 21 cm"** (productcode `boek_hc_21x21`), voorlopig 24 pagina's.

### Werkwijze

1. *Verhaal en scènes*: de tekst per scène. Het aantal scènes is vrij.
2. *Gegenereerde beelden*: importeer per scène een illustratie en **kies** er één. Importeer een apart
   omslagbeeld zonder scène.
3. *Opmaak en export → Opmaak*: titel, omslag en per scène een indeling. Opslaan maakt een nieuwe versie.
4. *Preview*: het hele boek als dubbele pagina's, of als drukbestand met hulplijnen (snijlijn, veilige
   zone, vouwen). Onder elke dubbele pagina staat wat de controle ervan vindt.
5. *Drukspecificatie*: eenmalig de maten van de drukker vergelijken met de portal en bevestigen (zie hieronder).
6. *Export*: een **proef** kan altijd (verkleinde beelden, gele balk "PROEF"). De **definitieve export**
   kan alleen zonder blokkerende fouten. Die maakt twee PDF-bestanden, meet ze na en legt ze vast.
   De bestanden lever je zelf aan bij de drukker; er is geen koppeling.

### De indelingen per scène

| Indeling | Pagina's | Illustratie | Tekst |
|----------|----------|-------------|-------|
| Twee pagina's, tekst in het beeld | 2 | één beeld over beide pagina's | in het beeld, links of rechts, boven of onder |
| Illustratie links, tekst rechts | 2 | linkerpagina | op de witte rechterpagina |
| Tekst links, illustratie rechts | 2 | rechterpagina | op de witte linkerpagina |
| Eén pagina, tekst in het beeld | 1 | één pagina | in het beeld, boven of onder |
| Master: één beeld over twee pagina's | 2 | één beeld van 2:1 over beide pagina's, met links een geschilderde ivoren zone | in het tekstvak op de linkerpagina, zonder vlak eronder |

De **Master-indeling** volgt de werkstandaard van de eigenaar (omkeerbaar, nog niet op papier getest):
EB Garamond 20 punten, donkerbruin (#503C2C), links uitgelijnd, regelafstand 1,4, en één lettergrootte
voor het hele boek. Het tekstvak ligt standaard op 6–32% van de breedte en 12–88% van de hoogte van de
dubbele pagina; een scène kan een eigen tekstvak krijgen. Een boek uit de productie begint met
`engine.master_layout`. In het Lab kun je per scène de Master-indeling kiezen; lettertype, kleur,
uitlijning, regelafstand en tekstvak hebben daar nog geen knoppen (opslaan in het Lab laat ze ongemoeid).

Pagina 1 is de titelpagina, de laatste pagina de slotpagina; de scènes staan ertussen. Een scène van
twee pagina's moet op een even (linker)pagina beginnen, anders liggen de helften niet naast elkaar. De
controle meldt dat.

**Tekst is altijd een aparte laag.** De illustratie komt ongewijzigd in de PDF; de tekst wordt er als
echte, doorzoekbare tekst overheen gezet (lettertype Andika of EB Garamond, altijd ingesloten). Je kunt de tekst dus blijven
wijzigen zonder een nieuw beeld te maken. Vraag het beeldmodel daarom om illustraties **zonder tekst**.

### Hoe groot moeten de illustraties zijn

De drukker adviseert 150–300 DPI. Onder 150 DPI houdt de controle de export tegen; tussen 150 en 300
krijg je een waarschuwing. De controle rekent met hele DPI, zoals ze in de melding staan: 149,5 telt
als 150. Beelden worden nooit kunstmatig vergroot.

| Gebruik | Minimaal (150 DPI) | Voor de scherpste druk (300 DPI) | Verhouding |
|---------|--------------------|-----------------------------------|------------|
| Eén pagina | 1276 × 1276 pixels | 2552 × 2552 pixels | vierkant |
| Twee pagina's | 2516 × 1276 pixels | 5032 × 2552 pixels | ongeveer 2 : 1 |
| Omslag, alleen voorkant | 1365 × 1500 pixels | 2729 × 3000 pixels | staand |

Deze getallen horen bij de maten van de drukker hieronder (inclusief afloop) en veranderen mee als je
andere maten vastlegt.
Een beeld met een andere verhouding wordt vanuit het midden bijgesneden; vanaf 15 % verlies meldt de
controle dat.

### Wat de controle doet

Blokkerend (geen definitieve export): maten van de drukker niet bevestigd of ongeldig · ongeldig aantal
pagina's · de inhoud past niet in het aantal pagina's · geen scènes · een scène van twee pagina's begint
op een rechterpagina · illustratie ontbreekt, of het bestand is weg, beschadigd of vervangen · een beeld
met grijswaarden van 16 bits (zou wit in de PDF komen) · resolutie onder 150 DPI · tekst past niet in
zijn vak · een teken dat niet goed gedrukt kan worden · geen titel · geen omslagbeeld, of het gekozen
omslagbeeld is gearchiveerd of afgekeurd (er komt nooit stilletjes een ander beeld voor in de plaats).

Bij de **definitieve export** gebeurt er nog meer. Vooraf wordt van elk beeld dat in het boek komt de
hash nagerekend: het moet nog precies het geïmporteerde bestand zijn. Ná het maken wordt de PDF zelf
nagemeten: aantal pagina's, paginamaten (tot op 0,05 mm), ingesloten lettertypen, kleurruimte (alleen
RGB), geen transparantie, geen lagen, geen beveiliging, bestandsgrootte. Wie een vastgelegde export
downloadt, krijgt het nagerekende bestand of een foutmelding, nooit een beschadigde PDF.

Waarschuwing (jij beslist): lege pagina's · resolutie tussen 150 en 300 DPI · veel bijgesneden · beeld
is omgezet naar sRGB of een transparante achtergrond is wit gemaakt · scène zonder tekst.

**Bij de Master-indeling** komt daar bij. Blokkerend: de tekst past niet in het tekstvak (de melding
noemt de dubbele pagina en hoeveel millimeter en regels te veel, en stelt waar het kan één kleinere letter
voor het hele boek voor; er wordt nooit vanzelf verkleind) · tekst in de onveilige rand bij de snijlijn
of de vouw. Waarschuwing: het tekstvak loopt tot in de onveilige rand of voorbij de rustige ivoren zone ·
een scène met een andere indeling in een Master-boek · typografie die afwijkt van de Master · een eigen
tekstvak bij een scène zonder Master-indeling (dat wordt dan niet gebruikt). Hoe licht en rustig de
illustratie onder de tekst is, meet de engine wel (`engine.measure_text_zones`), maar zonder oordeel: de
grens wordt pas afgesteld als de layoutmaster er is.

**Tekst wordt opgeschoond op weg naar de pagina.** Tekst die uit een tekstverwerker of van een webpagina
is geplakt, bevat vaak onzichtbare tekens. Die komen niet in druk: een zacht afbreekstreepje en andere
onzichtbare stuurtekens verdwijnen, elk soort regeleinde wordt een Enter, bijzondere spaties worden een
gewone spatie, en een letter met een los accent wordt één teken (é). De opgeslagen tekst zelf verandert
niet. Wat daarna nog niet gedrukt kan worden (emoji, symbolen die het lettertype mist, overige
stuurtekens) is een blokkerende fout, met het teken of zijn nummer (U+…) in de melding.

Dit zijn **technische** controles. Of een illustratie inhoudelijk klopt, beoordeel je bij *Beoordelen*.

### Maten van de drukker

Gecontroleerd op de openbare pagina's van Print API (gelezen op 14 december 2026):

| Onderdeel | Waarde | Bron |
|-----------|--------|------|
| Formaat van het boek | 210 × 210 mm, hardcover | printapi.nl/drukwerk/hardcover-boeken |
| Aantal pagina's | 24 t/m 200, in stappen van 2 | printapi.nl/drukwerk/hardcover-boeken |
| Aanleveren | twee losse PDF's: omslag en binnenwerk; binnenwerk als losse pagina's | printapi.nl/faq |
| Snijtekens | niet plaatsen | printapi.nl/faq |
| Kleur | sRGB | printapi.nl/faq |
| Resolutie | advies 150–300 DPI | printapi.nl/faq |
| Bestandsgrootte | richtlijn: hooguit 500 MB | printapi.nl/faq |
| Rugdikte | 6 mm bij 24–36 pagina's, oplopend tot 18 mm bij 192–200 | printapi.nl/rugdiktes |
| Kneep | 10 mm aan weerszijden van de rug | printapi.nl/faq |
| Omslagbreedte | basisbreedte + wat de rug dikker is dan de dunste rug; afwijking tot 1,5 mm toegestaan | printapi.nl/rugdiktes |

**Uit de portal van Print API** (portal.printapi.nl → Producten → "Boek Hardcover 21 x 21 cm"; alleen
na inloggen, dus niet openbaar na te lezen). Overgenomen op 17 december 2026:

| Onderdeel | In de portal | Wat het systeem ermee doet |
|-----------|--------------|----------------------------|
| Binnenwerk, één PDF-pagina | 216 × 216 mm, inclusief afloop | |
| Afloop binnenwerk | 3 mm | rondom: 3 + 210 + 3 = 216 mm |
| Omslag-PDF | 478 × 254 mm plus de extra rugdikte, inclusief afloop | 478 mm breed bij de dunste rug (24–36 pagina's) |
| Afloop omslag | 19 mm | de rand die om de kartonnen platen wordt gevouwen |
| Papierdikte | 0,1432 mm | niet gebruikt: de rugdikte komt uit de openbare tabel |
| Aantal pagina's | 24 t/m 400, deelbaar door 2 | 24 t/m 200, want de openbare rugdiktetabel stopt bij 200 |

Deze maten staan al ingevuld. Omdat ze niet openbaar zijn, bevestig jij ze: vergelijk ze in
*Opmaak en export → Drukspecificatie* met de productpagina in de portal, vermeld de bron en vink de
bevestiging aan. Tot dan houdt de controle de definitieve export tegen; een preview en een proef kunnen
wel. Bevestigen kan alleen met alle vijf de maten erbij. Leg je andere maten vast, dan past de opmaak
zich aan; controleer daarna de preview opnieuw.

Waarom die bevestiging? Eerder stonden hier voorlopige maten, afgeleid van een voorbeeldbestand van de
drukker (218 × 216 mm, omslag 478,5 × 255 mm, omvouw 20 mm). Die weken 0,5 tot 2 mm af van de portal.
Een definitieve export met die maten werd tegengehouden zolang niemand ze had bevestigd.

**Let op de afloop.** De opmaak gaat ervan uit dat het boek van 210 × 210 mm midden op de PDF-pagina
van het binnenwerk staat: de afloop is links en rechts gelijk, en boven en onder ook. Met de maten uit
de portal klopt dat (3 mm rondom). Schrijft de drukker ooit een andere verdeling voor (bijvoorbeeld
geen afloop aan de rugkant), bevestig dan niet: dat vraagt eerst een aanpassing van de opmaak.

De veilige zone voor tekst is een eigen keuze: 12 mm vanaf de snijlijn en 16 mm aan de rugkant
(binnenwerk), 10 mm vanaf rand, omvouw en kneep (omslag). Ook die pas je aan bij *Drukspecificatie*.

## Waar staat je data

In de map `data/` van dit project (database `kinderboek.db` en de map `files/` met afbeeldingen en
geëxporteerde PDF-bestanden). Die map staat niet in git. Een andere plek kies je met de omgevingsvariabele `KINDERBOEK_DATA_DIR`. Een reservekopie van
de database maak je in het scherm *Systeem*; neem voor een volledige kopie de hele datamap mee.

API-sleutels komen later uitsluitend via omgevingsvariabelen of een `.env`-bestand (staat in
`.gitignore`), nooit in de broncode.

## Voortgang

### Gebouwd en getest

- **Centrale backend** (`src/kinderboek/core/`): projecten, Story Bible met versies, scènes,
  prompts met statussen, beelden met herkomst, beoordelingen, fouten, momentopnamen, logboek, en
  sinds deze stap ook de opmaak per boek (met versies), de maten van de drukker en de exports.
- **Opmaak en PDF-export** (`src/kinderboek/engine/`): paginering voor een variabel aantal scènes,
  vier indelingen, tekst als aparte laag, omslag met rug en kneep, de controle vóór het drukken, twee
  drukklare PDF-bestanden, een proef en de preview.
- **Opmaak volgens de Master** (december 2026): EB Garamond (regular, cursief, halfvet) naast Andika, de
  typografie als versie in de opmaak, de Master-indeling met de tekst in de ivoren zone, één lettergrootte
  per boek met een voorstel als de tekst niet past, en de controles op tekstvak, vouw en snijrand.
  Bestaande boeken komen er byte voor byte hetzelfde uit; de versie van de opmaak is 4.
  *Aantoonbaar werkend*: tests (ook met een niet-vierkante pagina) en bekeken renders.
  *Gesimuleerd*: de illustraties in tests en renders zijn zelfgemaakte proefbeelden ("PROEFBEELD").
  *Nog onbewezen*: de kwaliteit als product. Er is geen proefdruk en geen echte Master-illustratie.
- **Production Lab** (`src/kinderboek/lab/`): de veertien schermen uit de tabel hierboven.
- **Voorbeelden**: `python -m kinderboek.demo` (onaf project) en `python -m kinderboek.demo_book`
  (compleet boek). Fictief, met getekende placeholders die duidelijk als "geen AI" zijn gemarkeerd.
- **Automatische tests** (`python -m pytest`): 335 tests, alle geslaagd. 155 voor opslag, versiebeheer
  en de regels van het datamodel, 141 voor opmaak, controle en PDF, en 39 voor de schermen (waaronder
  één die via het scherm een compleet boek exporteert).
- **Maten uit de portal** (17 december 2026): de standaardmaten zijn nu de waarden van de productpagina
  in de portal van Print API (binnenwerk 216 × 216 mm, omslag 478 × 254 mm, omvouw 19 mm). Ze moeten
  nog door een mens worden bevestigd. Omdat een bestaand boek er daardoor anders uitkomt, is de versie
  van de opmaak verhoogd naar 3. Daarna is het voorbeeldboek opnieuw gemaakt, als beeld bekeken (ook
  het omslag met hulplijnen voor rug, kneep en omvouw) en geëxporteerd. In een echte browser zijn de
  maten bevestigd, is het boek geëxporteerd en gedownload; de bestanden meten 24 pagina's van
  216 × 216 mm en een omslag van 478 × 254 mm. Een onafhankelijke controle rekende alles na tegen de
  portal (ook de groei van het omslag tot 200 pagina's) en vond drie echte punten, nu opgelost: een beeld
  van precies de geadviseerde maat werd een pixel kleiner gemaakt (2552 → 2551), tests merkten door de
  vierkante pagina een verwisseling van breedte en hoogte niet meer op (er zijn nu tests met een bewust
  niet-vierkante pagina), en een paar teksten zeiden nog "overnemen". Tien opzettelijk ingebouwde fouten
  rond deze punten worden nu alle tien door de tests gevangen.
- **Onafhankelijke nalezing** (14 december 2026): de opmaak en de export zijn daarna door een tweede,
  onafhankelijke controle nagelopen met eigen proefbestanden. Die vond negen gebreken bij ongewone
  invoer. Acht zijn opgelost en hebben elk een test: een gekozen omslagbeeld dat stilletjes werd
  vervangen, een beeld dat wit in de PDF kwam, beschadigde bestanden die niet werden opgemerkt,
  onzichtbare tekens die als blokje of streepje in druk kwamen, een kleurprofiel dat werd
  overgeslagen, maten die onvolledig bevestigd konden worden, een beschadigde export die toch werd
  uitgeleverd, en schermen die vastliepen op onmogelijke maten. De negende (`INSERT OR REPLACE`)
  staat bij de beperkingen. Een boek zonder deze uitzonderingen komt er byte voor byte hetzelfde uit
  als vóór de verbeteringen.
- **Controle van de tests zelf**: 60 fouten zijn met opzet in de code gezet (28 in de opmaak,
  bijvoorbeeld een verschoven beeldhelft of een overgeslagen controle, en 32 in de verbeteringen na de
  nalezing). De tests vingen ze alle 60, elk met een test die erbij hoort. Deze proef draait op een
  aparte kopie van de code en zonder de tussenbestanden van Python (`__pycache__`). Dat laatste is
  nodig: een eerdere ronde liet een oud tussenbestand achter, waardoor een test bleef falen en
  fouten onterecht als "gevangen" telden. Die ronde is daarom overgedaan.
- **Visuele controle** (14 december 2026): alle pagina's van het voorbeeldboek zijn als beeld
  bekeken, in boekweergave en als drukbestand met hulplijnen, plus uitvergrotingen van tekst en omslag.
  Het scherm *Opmaak en export* is in een echte browser doorlopen: proef maken, maten bevestigen,
  exporteren, downloaden, opmaak wijzigen en terugzetten. De gedownloade bestanden zijn nagemeten:
  24 pagina's van 218 × 216 mm en een omslag van 478,5 × 255 mm (de toenmalige voorlopige maten), alle
  lettertypen ingesloten.
  Na de nalezing zijn ook de foutsituaties in de browser doorlopen: een beschadigde export (geen
  downloadknop, wel een melding), een afgekeurd omslagbeeld, geplakte tekst met onzichtbare tekens
  naast een afgekapte illustratie, en onmogelijke maten. Het scherm bleef steeds werken en zei wat er
  aan de hand was.
- **Snelheid** (voorbeeldboek, 24 pagina's op 300 DPI): definitieve export ongeveer 3 seconden;
  binnenwerk 5,5 MB, omslag 0,5 MB.

### Nog niet gebouwd

- Koppelingen met taal- en beeldmodellen (er wordt niets gegenereerd).
- Automatische kwaliteitscontrole van de illustraties.
- Orchestrator en de rest van de production engine (personalisatie, verhaal, storyboard).
- Webshop, betalingen en automatisch bestellen bij de drukker.

### Bekende beperkingen

- **De definitieve export is geblokkeerd tot jij de maten van de drukker hebt bevestigd.** Ze staan al
  ingevuld met de waarden uit de portal; zie [Maten van de drukker](#maten-van-de-drukker).
- Er is nog **geen echt boek gedrukt**. De PDF's zijn nagemeten en bekeken, niet door Print API
  gecontroleerd. Bestel eerst één proefexemplaar.
- De rug is effen: er komt geen tekst op (bij 24 pagina's is de rug 6 mm).
- Twee lettertypen (Andika en EB Garamond, beide SIL Open Font License) en vaste lettergroottes (14, 16,
  18, 19, 20, 21 of 22 punten). Lettertype, tekstkleur, uitlijning, regelafstand en tekstvak staan in de
  opmaak, maar het Lab heeft er nog geen knoppen voor. Tekst wordt niet afgebroken met een streepje en
  nooit automatisch verkleind: past het niet, dan meldt de controle dat.
- De PDF bevat geen kleurprofiel; beelden worden wel naar sRGB omgezet, zoals de drukker vraagt.
- De afloop van het binnenwerk wordt gelijk over beide kanten verdeeld; een drukspecificatie met een
  ongelijke afloop kan nog niet worden ingevoerd. Bij de maten uit de portal (3 mm rondom) speelt dat
  niet (zie [Maten van de drukker](#maten-van-de-drukker)).
- Tijdens het opmaken wordt van elk beeld alleen gecontroleerd of het bestand er is, even groot is als
  bij het importeren en een leesbare kop heeft. De volledige controle (de hash narekenen) gebeurt bij de
  definitieve export en in het scherm *Systeem*, omdat die elk bestand helemaal moet lezen.
- De database weigert het verwijderen en wijzigen van vastgelegde geschiedenis, maar een rechtstreekse
  SQL-opdracht `INSERT OR REPLACE` omzeilt die bescherming. De applicatie gebruikt zo'n opdracht nergens;
  het speelt alleen als iemand buiten de applicatie om in de database schrijft.
- Geen schutbladen, paginanummers of colofon.
- Bedoeld voor één gebruiker op één computer; er is geen login.
- Alleen getest op Linux met Python 3.13; nog niet op Windows of macOS.
- Klikgedrag van de schermen is met de hand in een browser gecontroleerd; die controle zit niet in
  de automatische tests. Het klikscript zit niet in deze repository.
- In `tests/adversarial/` staan automatisch geschreven stresstests die niet zijn nagekeken. Ze wijzen
  op ongeveer 38 mogelijke zwakke plekken bij uitzonderlijke invoer. Geen daarvan is bevestigd en
  geen daarvan staat het maken van een boek in de weg. `python -m pytest` slaat deze map over; ze
  blijven bewaard voor latere beoordeling (stand: 268 geslaagd, 80 verwacht mislukt). Eén ervan
  (`test_timestamps_written_by_the_services_use_that_same_format`) faalt af en toe: hij gaat ervan uit
  dat het tijdstip van een geïmporteerd beeld nooit vóór de bijbehorende regel in het logboek ligt,
  maar beide worden apart opgevraagd en kunnen een milliseconde verschillen. Dat zit in de test zelf.

### Kortste weg naar het eerste gedrukte boek

1. De maten bij *Drukspecificatie* vergelijken met de productpagina in de portal van Print API en
   bevestigen (ze staan al ingevuld).
2. Verhaal en scèneteksten invoeren; illustraties (zonder tekst) laten maken op de maten uit de tabel
   hierboven, importeren en per scène kiezen.
3. Opmaken, preview nalopen, proef laten lezen.
4. Definitief exporteren en één proefexemplaar bestellen.
