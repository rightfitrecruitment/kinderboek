# Kinderboek

Productiesysteem voor hoogwaardige, volledig gepersonaliseerde kinderboeken.

**Stand van zaken:** de centrale opslag met versiebeheer, het interne *Production Lab* en de
**opmaak met PDF-export** werken. Je kunt een boek voorbereiden, opmaken, als preview bekijken, als
review-PDF laten lezen en beoordelen, en na een goedkeuring vrijgeven en exporteren als twee drukklare
PDF-bestanden (binnenwerk en omslag) voor een hardcover van 21 × 21 cm. De database bewaakt zelf de
geschiedenis, elke export gaat door één controlepoort, en je kunt een volledige back-up maken. Het systeem
**genereert zelf nog niets**: er zijn geen echte AI-koppelingen, alleen nagebootste (mock) voor de tests.
Teksten schrijf je zelf; beelden maak je buiten het systeem en importeer je met de hand. Van de automatische
productie zijn het databaseschema en de eerste services gebouwd (ronde 3 en 4), maar de keten draait nog
niet. Zie [Voortgang](#voortgang).

> **Eerst doen vóór het eerste echte boek:** de exacte PDF-maten van de drukker staan alleen in de
> besloten omgeving van Print API. Ze staan al ingevuld, maar tot jij ze daar hebt vergeleken en met
> je naam hebt bevestigd, maakt het systeem wel previews, review-PDF's en een vrijgegeven boek, maar geen
> drukklare bestanden. Zie [Maten van de drukker](#maten-van-de-drukker).

Alle gegevens in dit project zijn fictief.

> **Nieuw hier, of een nieuwe sessie?** Begin bij [`docs/START-HIER.md`](docs/START-HIER.md).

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

Tests draaien: `python -m pytest`. De geparkeerde stresstests (elk nagelopen in `docs/ADVERSARIAL-ANALYSE.md`) draai je apart met
`python -m pytest tests/adversarial` (zie [Bekende beperkingen](#bekende-beperkingen)).

## Wat kun je er nu mee

| Menu | Scherm | Wat je er doet |
|------|--------|----------------|
| | Projecten | Boekprojecten aanmaken, openen, archiveren |
| Project | Overzicht | Voortgang per scène, wat ontbreekt er nog; de status van het project (een afgerond project heropen je met een reden) |
| Story Bible | Personalisatie | Gegevens van het (fictieve) kind, opdracht voorin het boek |
| | Verhaal en scènes | Verhaallijn; per scène de tekst en de gewenste illustratie |
| | Personages en wereld | Personages, locaties, objecten en de illustratiestijl |
| | Referentiebeelden | Voorbeeldbeelden importeren en aan onderdelen koppelen |
| Productie | Prompts | Prompts met versies; experimenteel of goedgekeurd voor productie |
| | Gegenereerde beelden | Beelden handmatig importeren met herkomst; één beeld per scène kiezen |
| Kwaliteit | Vergelijken | Beelden naast elkaar zetten (per onderdeel, per scène, hele boek) |
| | Beoordelen | Oordeel en scores per beeld; afwijkingen vastleggen |
| | Fouten | Alle geconstateerde fouten met afhandeling |
| Boek | Opmaak en export | Het boek opmaken (ook de typografie), als preview bekijken, controleren, als review-PDF laten beoordelen, vrijgeven en exporteren als drukklare PDF; eerdere exportpogingen |
| Beheer | Versies en logboek | Momentopnamen van de hele Story Bible; wie deed wat wanneer |
| | Systeem | Waar staat de data, volledige back-up maken, gegevens controleren |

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
- **De database bewaakt zichzelf.** Regels in de database zelf (triggers) weigeren verwijderen, het
  overschrijven van geschiedenis (ook met `INSERT OR REPLACE`), een statusovergang die niet mag en elke
  verwijzing naar iets van een ander project. Dat werkt ook bij gewone SQL buiten de applicatie om
  (zie [Bekende beperkingen](#bekende-beperkingen)).
- **Afgerond is alleen-lezen.** Van een afgerond of gearchiveerd project ligt de inhoud vast (Story
  Bible, scènes, prompts, beelden, opmaak); beoordelen, fouten vastleggen en exporteren kan nog wel.
  Een afgerond project heropen je in *Overzicht* met een reden; een gearchiveerd project zet je terug
  bij *Projecten*.
- **Eén poort voor elke export.** Een review-PDF, een vrijgegeven boek en de drukklare bestanden bestaan
  alleen als afgeronde, gecontroleerde poging, met de naam van wie exporteerde. Ook tegengehouden en
  mislukte pogingen blijven bewaard.
- **Een goedkeuring geldt voor precies één versie.** Vrijgeven en drukklare bestanden kunnen alleen met
  een goedkeuring door een mens van precies de versie die is beoordeeld. Verandert het boek daarna, dan is
  een nieuwe review-PDF en een nieuwe beoordeling nodig. Alleen de nieuwste beoordeling telt.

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
5. *Drukspecificatie*: eenmalig de maten van de drukker vergelijken met de portal en met je naam
   bevestigen (zie hieronder). Dat is pas nodig voor de drukklare bestanden.
6. *Beoordeling en export*: een boek doorloopt drie soorten uitvoer.
   - **Review-PDF**: het hele boek als één PDF om te lezen (eerst de kaft, dan de pagina's in leesvolgorde).
     Daarvoor hoeven de maten niet bevestigd te zijn en is geen goedkeuring nodig.
   - **Beoordeling**: een mens leest die review-PDF en legt vast: goedgekeurd, of wijzigingen gevraagd (met
     wat er anders moet).
   - **Boek vrijgeven** en **Drukklare PDF's maken**: alleen met een goedkeuring van precies deze versie.
     Drukklaar vraagt daarnaast bevestigde maten, een aantal pagina's dat de drukker maakt en geen enkele
     blokkerende fout, en komt nooit van een boek met mockinhoud.

   Elke export legt je naam vast (links bij "Je naam", anders gevraagd bij "Wie exporteert?"), wordt
   nagemeten en door de kern zelf nog een keer gecontroleerd voordat hij wordt vastgelegd. Elke poging, ook
   een tegengehouden of mislukte, staat met de redenen onder "Eerdere pogingen". De bestanden lever je zelf
   aan bij de drukker; er is geen koppeling.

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
dubbele pagina; een scène kan een eigen tekstvak krijgen. Een opmaak met precies deze instellingen
maakt `engine.master_layout`. In het Lab (*Opmaak en export → Opmaak*) vult de knop "Typografie van de
Master invullen" de typografie in (de Master-indeling kies je per scène); lettertype, lettergrootte,
tekstkleur, uitlijning, regelafstand en tekstvak kies je daar ook zelf, en een scène kan een eigen tekstvak
krijgen. Daarna nog "Opmaak opslaan".

Pagina 1 is de titelpagina, de laatste pagina de slotpagina; de scènes staan ertussen. Een scène van
twee pagina's moet op een even (linker)pagina beginnen, anders liggen de helften niet naast elkaar. De
controle meldt dat.

**Tekst is altijd een aparte laag.** De illustratie komt ongewijzigd in de PDF; de tekst wordt er als
echte, doorzoekbare tekst overheen gezet (lettertype Andika of EB Garamond, altijd ingesloten). Je
kunt de tekst dus blijven wijzigen zonder een nieuw beeld te maken. Vraag het beeldmodel daarom om
illustraties **zonder tekst**.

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

Wat de controle tegenhoudt, hangt af van de soort uitvoer. Een **review-PDF** wacht alleen op: geen
scènes, geen enkele scène met verhaaltekst, of maten die niet kloppen. Het **vrijgegeven boek** wacht op
elke blokkerende fout hieronder, behalve onbevestigde maten en een aantal pagina's dat de drukker niet
maakt, en op een goedkeuring van precies deze versie. De **drukklare bestanden** wachten op alles, ook op
die goedkeuring, en komen nooit van een boek met mockinhoud.

Blokkerend: maten van de drukker niet met naam bevestigd of ongeldig · een aantal pagina's dat de drukker
niet maakt · geen scènes · geen enkele scène met verhaaltekst · een scène van twee pagina's begint op een
rechterpagina · illustratie ontbreekt, of het bestand is weg, beschadigd of vervangen · een beeld met
grijswaarden van 16 bits (zou wit in de PDF komen) · resolutie onder 150 DPI · tekst past niet in zijn vak ·
tekst is slecht leesbaar op zijn ondergrond (zie hieronder) · een teken dat niet goed gedrukt kan worden ·
geen titel · geen omslagbeeld · een beeld in het boek (ook het omslag) dat gearchiveerd of afgekeurd is,
waarvan de laatste beoordeling "Afgekeurd" is, waarbij een fout met ernst "Ernstig" open staat, of dat
precies hetzelfde bestand is als een afgekeurd beeld in dit project (tot dat beeld opnieuw is
goedgekeurd). Er komt nooit stilletjes een ander beeld voor in de plaats.

**Leesbaarheid.** De controle vergelijkt de kleur van de letters met de gemiddelde kleur van wat eronder
ligt (de illustratie, een vlak of het papier). Onder 4,5 : 1 (gewone tekst) of 3 : 1 (grote tekst, vanaf
18 punten of 14 punten vet) is dat een blokkerende fout; een review-PDF kan dan nog wel. Die drempels komen
uit de WCAG-richtlijn voor schermen en zijn *voorlopig*: voor gedrukte prentenboeken is er geen vaste norm.
Een gemiddelde zegt niet alles: een drukke illustratie met een goed gemiddeld contrast komt er doorheen.
Kijk dus ook zelf in de preview.

Bij **elke export** gebeurt er nog meer. Vooraf wordt van elk beeld dat in het boek komt de
hash nagerekend: het moet nog precies het geïmporteerde bestand zijn. Ná het maken wordt de PDF zelf
nagemeten: aantal pagina's, paginamaten (tot op 0,05 mm), ingesloten lettertypen, kleurruimte (alleen
RGB), geen transparantie, geen lagen, geen beveiliging, bestandsgrootte. Daarna controleert de kern (de
centrale opslag) zelf nog een keer, zonder op de engine te vertrouwen: de nieuwste maten van de drukker
(voor de drukklare bestanden met naam bevestigd) · de huidige opmaakversie · een goedkeuring van precies
deze versie (bij vrijgeven altijd, bij de drukklare bestanden zodra het boek één keer is beoordeeld) ·
minstens één scène met verhaaltekst · precies de beelden die nu gekozen zijn, met een ongewijzigd bestand
en (behalve bij een review-PDF) zonder afkeuring of ernstige open fout · het aantal pagina's en de
paginamaten van beide PDF's, met een eigen PDF-lezer. De inhoud van de pagina's (tekst,
beelden, lettertypen, kleur) kan de kern niet lezen; die meet alleen de engine. Klopt er iets niet, dan
komt er geen export en blijft de poging bewaard met de redenen. Wie een vastgelegde export downloadt,
krijgt het nagerekende bestand of een foutmelding, nooit een beschadigde PDF.

Waarschuwing (jij beslist): lege pagina's · resolutie tussen 150 en 300 DPI · veel bijgesneden · beeld
is omgezet naar sRGB of een transparante achtergrond is wit gemaakt · scène zonder tekst · de laatste
beoordeling van een beeld is "Aanpassen" · een open fout met ernst "Klein" of "Middel" · het boek heeft
een ander aantal pagina's dan het werkdoel in de opmaak (er wordt nooit iets opgevuld of weggelaten om dat
doel te halen).

**Bij de Master-indeling** komt daar bij. Blokkerend: de tekst past niet in het tekstvak (de melding
noemt de dubbele pagina en hoeveel millimeter en regels te veel, en stelt waar het kan één kleinere letter
voor het hele boek voor; er wordt nooit vanzelf verkleind) · tekst in de onveilige rand bij de snijlijn
of de vouw. Waarschuwing: het tekstvak loopt tot in de onveilige rand of voorbij de rustige ivoren zone ·
een scène met een andere indeling in een Master-boek · typografie die afwijkt van de Master · een eigen
tekstvak bij een scène zonder Master-indeling (dat wordt dan niet gebruikt). Hoe licht en rustig de
illustratie onder de tekst is, kan de engine meten (`engine.measure_text_zones`), maar zonder oordeel, en
het Lab toont die meting nog niet: de grens wordt pas afgesteld als de layoutmaster er is (gepland in het
ontwerp, ronde 5: de visuele controles). Tot dan zijn er alleen de contrastcontrole hierboven en je eigen
blik in de preview.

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
*Opmaak en export → Drukspecificatie* met de productpagina in de portal, vermeld de bron, vul bij
"Wie bevestigt deze maten?" je naam in en vink de bevestiging aan. Tot dan houdt de controle de
drukklare bestanden tegen; een preview, een review-PDF en het vrijgegeven boek kunnen wel. Bevestigen kan
alleen met alle vijf de maten erbij en met een naam. Leg je andere maten vast, dan past de opmaak zich aan;
controleer daarna de preview opnieuw.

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
geëxporteerde PDF-bestanden). Die map staat niet in git. Een andere plek kies je met de
omgevingsvariabele `KINDERBOEK_DATA_DIR`.

**Back-up.** In het scherm *Systeem* maak je met één knop een volledige back-up: de database en elke
afbeelding en elk PDF-bestand waar die naar verwijst, in een nieuwe map onder `backups/` in de datamap
(standaard `data/backups/`). Elk bestand wordt bij het kopiëren nagerekend en daarna wordt de hele
back-up gecontroleerd; de inhoudsopgave staat erin als `manifest.json`. Ontbreekt een bestand of is het
beschadigd, dan zegt de back-up welk. De back-up staat op dezelfde schijf als de gegevens: kopieer de map
ook naar een andere schijf. Terugzetten heeft nog geen knop. Het kan met één opdracht in de code,
`Backend.restore_backup(map_van_de_backup, nieuwe_map)`, en alleen in een nieuwe, lege map buiten
bestaande gegevens: er wordt nooit iets overschreven, en het resultaat wordt meteen gecontroleerd.

API-sleutels komen later uitsluitend via omgevingsvariabelen of een `.env`-bestand (staat in
`.gitignore`), nooit in de broncode.

## Voortgang

### Gebouwd en getest

Alles hieronder is *aantoonbaar werkend* (gedraaid en gemeten), tenzij er iets anders bij staat:
*gesimuleerd* (proefbeelden of getekende placeholders in plaats van echte illustraties) of *nog onbewezen
productkwaliteit* (of het als echt boek goed genoeg is, weten we nog niet; er is nog niets gedrukt).

- **Centrale backend** (`src/kinderboek/core/`): projecten, Story Bible met versies, scènes,
  prompts met statussen, beelden met herkomst, beoordelingen, fouten, momentopnamen, logboek, de
  opmaak per boek (met versies), de maten van de drukker en de exports.
- **Opmaak en PDF-export** (`src/kinderboek/engine/`): paginering voor een variabel aantal scènes,
  de indelingen per scène, tekst als aparte laag, omslag met rug en kneep, de controle vóór het drukken,
  twee drukklare PDF-bestanden, een proef en de preview.
  *Nog onbewezen productkwaliteit*: de PDF's zijn nagemeten en bekeken, maar nog niet gedrukt en nog
  niet door Print API gecontroleerd.
- **Kern beveiligd** (ronde 1, december 2026). De database bewaakt nu zelf de geschiedenis (migraties
  0003 t/m 0005, 94 nieuwe triggers): overschrijven (ook met `INSERT OR REPLACE`), een id wijzigen en
  verwijzen naar iets van een ander project worden geweigerd. Een status gaat alleen naar een toegestane
  volgende stap. De inhoud van een afgerond of gearchiveerd project ligt vast; een afgerond project
  heropen je met een reden. Een afgekeurd beeld komt pas terug als de laatste beoordeling een nieuwe
  goedkeuring is, en tot dan ook niet via een kopie van hetzelfde bestand. Elk veld van de Story Bible
  heeft een vaste soort; de leeftijd van het kind is een heel getal van 1 tot en met 12, en wat niet past
  wordt geweigerd in plaats van omgezet. Een beschadigd bestand wordt alleen hersteld met precies
  dezelfde bytes, met een regel in het logboek. Verder de exportpoort (zie
  [Wat de controle doet](#wat-de-controle-doet)) en de volledige back-up
  (zie [Waar staat je data](#waar-staat-je-data)). Elk deel is eerst door een onafhankelijke controleur
  nagelopen, daarna de hele laag samen.
  *Aantoonbaar werkend*: 349 tests in `tests/test_integrity_*.py`, alle geslaagd.
  *Nog onbewezen productkwaliteit*: alleen beproefd met testgegevens, nog niet met een echt boek of na
  een echte storing.
- **Opmaak volgens de Master** (opmaak deel 1, op 19 december 2026 in de hoofdtak): EB Garamond (regular,
  cursief, halfvet) naast Andika, de typografie als versie in de opmaak, de Master-indeling met de tekst
  in de ivoren zone, één lettergrootte per boek met een voorstel als de tekst niet past (te lange tekst
  houdt de export tegen), en de controles op tekstvak, vouw en snijrand. Bestaande boeken komen er byte
  voor byte hetzelfde uit; de versie van de opmaak werd toen 4 (sinds opmaak deel 2 in ronde 4 is het 5).
  *Aantoonbaar werkend*: tests (ook met een niet-vierkante pagina) en bekeken renders.
  *Gesimuleerd*: de illustraties in tests en renders zijn zelfgemaakte proefbeelden ("PROEFBEELD").
  *Nog onbewezen productkwaliteit*: er is geen proefdruk en geen echte Master-illustratie, en het
  voorbeeldboek gebruikt de Master nog niet (het heeft de vier oudere indelingen, met Andika).
- **Databaseschema van de productie-engine** (ronde 3, op 20 december 2026 in de hoofdtak): migratie 0006
  met 14 nieuwe tabellen voor de automatische productie, van de ingevulde vragenlijst tot het vrijgegeven
  boek: inzendingen, producties met hun stappen en uitvoeringen, aanroepen van taal- en beeldmodellen met
  hun kosten en budget, documenten, kwaliteitscontroles, merkmasters, referenties, beoordelingen van het
  boek en verbeterkandidaten. De database bewaakt zelf de regels: een nieuwe productie begint altijd in de
  wachtrij en elke volgende status loopt via een toegestane overgang; een reservemodel mag alleen na een
  technische storing en wordt vastgelegd; een betaalde aanroep kan alleen als de geschatte kosten nog binnen
  het budget passen; een lege waarde kan geen regel omzeilen. Een database van ronde 1 gaat er zonder
  verlies naar over.
  *Aantoonbaar werkend*: de regels op databaseniveau, met tests en met een proef die de hele keten van het
  ontwerp met losse opdrachten doorloopt.
  *Gesimuleerd*: die keten zelf (losse opdrachten in plaats van services, nagebootste in plaats van echte
  modellen).
  Sindsdien zijn de eerste services gebouwd (ronde 4, hieronder). De runner en de stappen die deze tabellen
  gaan vullen, volgen in ronde 5 en 6. Er wordt dus nog niets automatisch gemaakt.
- **Eerste services van de productie-engine** (ronde 4, op 20 december 2026 in de hoofdtak), zes pakketten:
  - *Producties* (`core/production.py`): een productie per inzending, met versies van de instellingen
    (betaalde aanroepen alleen met de naam van een mens erbij), budget per project, stappen met hun
    uitvoeringen, een reservering zodat maar één uitvoerder tegelijk aan een productie werkt, herstel na een
    onderbreking, en een afscherming die werk weigert van een uitvoerder die zijn reservering kwijt is.
  - *Intake* (`core/intake.py`): een bevestigde inzending van de vragenlijst wordt precies één keer
    opgeslagen; dezelfde inzending nog eens geeft geen tweede project, een nieuwe versie van dezelfde
    bestelling komt bij hetzelfde project. Een controle van de vorm van vragenlijst V1.1 bestaat al
    (`check_intake_shape`); de ingang die haar vóór het opslaan aanroept, komt in ronde 5.
  - *Merkmasters, referenties en kwaliteitscontrole* (`core/references.py`, `core/qa.py`): de masters VIS-S01
    en VIS-L01 importeren en alleen door een mens laten vrijgeven; elke uitkomst van een controle vastleggen,
    met het oordeel van een mens erover. Een goedkeuring van de engine gaat nooit over een besluit van een
    mens heen.
  - *De keten* (`core/artifacts.py`, `engine/context.py`, `orchestrator/pipeline.py`): de documenten die de
    stappen maken, met versies; alles wat een stap nodig heeft om te lezen, te rekenen en vast te leggen (de
    stapcontext); de volgorde van de 17 stappen en wat elke stap eerst nodig heeft.
  - *Externe diensten* (`services/`): alleen nagebootst. Een nagebootst taal- en beeldmodel, een
    "mockschilder" die herkenbare proefbeelden maakt, storingen die tests met opzet kunnen inbouwen, prijzen
    per aanroep, en een slot op het netwerk dat een test kan aanzetten, zodat die nooit per ongeluk een echte
    dienst bereikt.
  - *Standaarden en testprofielen* (`engine/standards/`, `profiles/`): vier standaarden (intakecontract 1.1,
    rollen van referenties, paginaplan, prijzen), alle *voorlopig*; zes fictieve testprofielen (Sophie, Noah,
    Emma, Lucas, Levi, Mila), elk als origineel en met bevestigde aanvullingen.
  - *Opmaak deel 2*: een eigen kaft (zonder keuze een grijze plaatshouder "Nog geen kaft gekozen", nooit een
    illustratie uit het binnenwerk), de drie soorten uitvoer met de beoordeling van het boek (zie
    [Werkwijze](#werkwijze)), een paginaplan zonder opvulpagina's (24 pagina's is een werkdoel), de
    contrastcontrole, een gele balk "MOCK - geen echte productie" op elke pagina van een boek met
    mockinhoud, een controle dat de tekst in de PDF letter voor letter de tekst van het boek is, en knoppen
    voor de typografie in het Lab. De versie van de opmaak is nu 5.

  Elk pakket is gebouwd door één agent en daarna door een andere agent onafhankelijk gecontroleerd (drie
  pakketten na één herstelronde); daarna is de samenhang van het geheel onafhankelijk gecontroleerd.
  *Aantoonbaar werkend*: 592 nieuwe tests. De controle van de samenhang liep de keten door zo ver als die nu
  gaat, met de echte services: een fictieve inzending (Sophie) wordt een project met een productie en 13
  stappen. Herstarten na een onderbreking, dezelfde inzending twee keer, back-up en terugzetten werken. Het
  voorbeeldboek gaat van review-PDF via een goedkeuring naar een vrijgegeven boek; de drukklare bestanden
  wachten dan alleen nog op bevestigde maten.
  *Gesimuleerd*: elke aanroep van een taal- of beeldmodel, en de uitvoerder, die nog niet bestaat: de
  controleur deed zijn regel met de hand na, en de productie ging bij de eerste stap naar "geblokkeerd" met
  "stap nog niet gebouwd" (de stappen komen in ronde 5 en 6). Een productie met mockinhoud is met de hand tot
  "afgerond" gebracht om de regels te toetsen; drukklare bestanden werden daarbij geweigerd.
  *Nog onbewezen productkwaliteit*: er is nog geen enkel verhaal of beeld door een model gemaakt, de
  standaarden en drempels zijn voorlopig, en de prijzen van de diensten zijn niet aan een echte rekening
  getoetst (die van de beeldmodellen zijn nog onbevestigd).
- **Production Lab** (`src/kinderboek/lab/`): de veertien schermen uit de tabel hierboven.
- **Voorbeelden**: `python -m kinderboek.demo` (onaf project) en `python -m kinderboek.demo_book`
  (compleet boek). Fictief, met getekende placeholders die duidelijk als "geen AI" zijn gemarkeerd
  (*gesimuleerd*).
- **Automatische tests** (`python -m pytest`): 1435 tests, alle geslaagd (zelf gemeten op 20 december
  2026, na ronde 4). 378 voor de beveiliging en het databaseschema (ronde 1, de reparaties uit de
  stresstestanalyse en het schema van ronde 3), 195 voor opslag, versiebeheer, de regels van het datamodel en
  de beoordeling van het boek, 291 voor opmaak (ook de Master), controle, PDF en de drie soorten uitvoer, 55
  voor de schermen (waaronder één die via het scherm een compleet boek exporteert), 245 voor de services van
  ronde 4 (producties, herstel, intake, referenties, kwaliteitscontrole, documenten, stapcontext en de keten),
  161 voor de standaarden en testprofielen, 26 voor de nagebootste diensten en 84 voor de bouwregels en de
  samenhang tussen de onderdelen.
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
  is in ronde 1 opgelost: de database weigert het nu zelf. Een boek zonder deze uitzonderingen komt er
  byte voor byte hetzelfde uit als vóór de verbeteringen.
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

### Vastgelegd, nog niet gebouwd

Dit zijn documenten, geen code: niets hiervan is *aantoonbaar werkend*.

- **Vier specificaties** (`docs/specs/01` t/m `04`, samen ruim 10.000 regels): intake en
  personalisatie, verhaal en redactie, beeld met kwaliteitscontrole en opmaak, en externe diensten.
  01 t/m 03 komen uit Notion (de bron staat sinds 25-12-2026 letterlijk in `docs/notion/`); 04 is gebaseerd op de officiële documentatie van de
  diensten en proeven tegen een nagebootste server, zonder één model aan te roepen of iets te betalen.
  Elke specificatie is door een onafhankelijke controleur nagekeken.
- **Ontwerp van de productie-engine** (`docs/ONTWERP-PRODUCTIE-ENGINE.md`, 5.120 regels): hoe de
  automatische productie wordt gebouwd, in 23 pakketten verdeeld over ronde 3 t/m 8. Nagelezen door
  twee tegenlezers en goedgekeurd in een eindcontrole. Ronde 3 (het databaseschema) en ronde 4 (de eerste
  services, de nagebootste diensten, de standaarden en opmaak deel 2) zijn gebouwd en zitten in de hoofdtak.
  Ronde 5 (de uitvoerder van een productie en de eerste stappen) is begonnen maar niet af: het halve werk is
  ongecontroleerd bewaard in `bouw/rondes/r5/half-werk/` en zit niet in de code. De bouw gaat verder op de pc van de
  eigenaar, in VS Code; zie `bouw/LEESMIJ.md`.

### Nog niet gebouwd

- Alles uit het ontwerp na ronde 4 (ronde 5 t/m 8), waaronder: echte koppelingen met taal- en beeldmodellen
  (er wordt niets gegenereerd), de uitvoerder die een productie stap voor stap draait, de stappen zelf
  (validatie en personalisatie, verhaal, storyboard, referenties, illustraties, automatische
  kwaliteitscontrole van de illustraties, opmaak en de controle van het hele boek), feedback verwerken, een
  productieoverzicht in het Lab, en één opdracht die een hele productie start.
- Een back-up terugzetten met een knop in het Lab.
- Webshop, betalingen en automatisch bestellen bij de drukker.

### Bekende beperkingen

- **De definitieve export is geblokkeerd tot jij de maten van de drukker hebt bevestigd.** Ze staan al
  ingevuld met de waarden uit de portal; zie [Maten van de drukker](#maten-van-de-drukker).
- Er is nog **geen echt boek gedrukt**. De PDF's zijn nagemeten en bekeken, niet door Print API
  gecontroleerd. Bestel eerst één proefexemplaar.
- De rug is effen: er komt geen tekst op (bij 24 pagina's is de rug 6 mm).
- Twee lettertypen (Andika en EB Garamond, beide SIL Open Font License) en vaste lettergroottes (14, 16,
  18, 19, 20, 21 of 22 punten). Woorden worden niet afgebroken met een streepje,
  en verhaaltekst wordt nooit automatisch verkleind (alleen een titel krijgt vanzelf de grootste maat die
  past): past het niet, dan meldt de controle dat.
- De PDF bevat geen kleurprofiel; beelden worden wel naar sRGB omgezet, zoals de drukker vraagt.
- De afloop van het binnenwerk wordt gelijk over beide kanten verdeeld; een drukspecificatie met een
  ongelijke afloop kan nog niet worden ingevoerd. Bij de maten uit de portal (3 mm rondom) speelt dat
  niet (zie [Maten van de drukker](#maten-van-de-drukker)).
- Tijdens het opmaken wordt van elk beeld alleen gecontroleerd of het bestand er is, even groot is als
  bij het importeren en een leesbare kop heeft. De volledige controle (de hash narekenen) gebeurt bij elke
  export en in het scherm *Systeem*, omdat die elk bestand helemaal moet lezen.
- De bewaking in de database houdt fouten en losse SQL-opdrachten tegen (ook `INSERT OR REPLACE`), maar
  niet iemand die buiten de applicatie om de bewaking zelf omzeilt, bijvoorbeeld de triggers voor zijn
  eigen verbinding uitzet, op zijn verbinding een eigen SQL-functie zet of het databasebestand vervangt.
  Een verwijderde of gewijzigde bewakingsregel meldt *Systeem → Gegevens controleren*; wat op één
  verbinding is omzeild, is achteraf niet te zien. Bovenaan migratie `0003_integrity_guards.sql` staan de
  bekende wegen eromheen, maar die lijst is niet volledig: de eigen SQL-functie staat er niet in.
- Een back-up controleert of alles compleet en onbeschadigd is, niet of iemand hem heeft aangepast: wie
  de database én de inhoudsopgave in de back-up vervangt, valt niet op.
- Een productie (de automatische keten) kun je nog niet starten: de uitvoerder en de stappen komen in
  ronde 5 en 6, en het Lab toont producties nog niet.
- Leesbaarheid beoordeelt het systeem alleen met het gemiddelde contrast onder de tekst, met voorlopige
  drempels (zie [Wat de controle doet](#wat-de-controle-doet)). Kijk het zelf na in de preview.
- **Besluiten van de eigenaar nodig** over drie bewuste keuzes die nu met tests vastliggen:
  (1) een back-up schrijft geen regel in het logboek, zodat hij ook lukt terwijl er iets anders wordt
  opgeslagen; de inhoudsopgave in de back-up (`manifest.json`) is de vastlegging · (2) een gearchiveerd
  project kan nog worden geëxporteerd, wel via de hele controle · (3) een kopie die al gekozen was vóór
  het origineel werd afgekeurd, blijft gekozen; de export houdt zo'n bestand wel tegen.
- Geen schutbladen, paginanummers of colofon.
- Bedoeld voor één gebruiker op één computer; er is geen login. De naam bij exporteren en bevestigen
  typ je zelf in; niemand controleert of die klopt.
- Alleen getest op Linux met Python 3.13; nog niet op Windows of macOS.
- Klikgedrag van de schermen is met de hand in een browser gecontroleerd; die controle zit niet in
  de automatische tests. Het klikscript zit niet in deze repository. Na ronde 1 en de Master is het
  scherm *Opmaak en export* opnieuw in een echte browser doorlopen (vastgelegd in de commitberichten,
  zonder verslag per knop). Voor heropenen (*Overzicht*) en back-up maken (*Systeem*) is geen controle in
  een echte browser vastgelegd; daar zijn er alleen de automatische rooktests. Van de nieuwe volgorde
  (ronde 4) zijn bij de controle van L2 "Beoordeling vastleggen" en "Boek vrijgeven" in een browser
  geklikt (Chrome zonder venster; de review-PDF kwam daar uit een script). "Review-PDF maken" en
  "Drukklare PDF's maken" zijn in de nieuwe volgorde alleen met rooktests getest.
- In `tests/adversarial/` staan automatisch geschreven stresstests. `python -m pytest` slaat deze map over;
  ze blijven bewaard. Ze zijn elk nagelopen en onafhankelijk nagekeken in `docs/ADVERSARIAL-ANALYSE.md`
  (19 december 2026). Stand, zelf gemeten: 284 geslaagd, 80 verwacht mislukt, 0 mislukt. Van de 80 zijn er
  65 bekende kleine fouten (melding "BUG: ..."), bijvoorbeeld een technische foutmelding bij vreemde invoer
  of een nieuwe koppeling aan een gearchiveerd onderdeel; ze staan met een eigenaar onder "Nog open" in dat
  document. De andere 15 verwachten een oude, lossere regel ("VERWACHTING ACHTERHAALD"); naast elk staat
  een test die hetzelfde toetst langs een weg die de regels toestaan.

### Kortste weg naar het eerste gedrukte boek

1. De maten bij *Drukspecificatie* vergelijken met de productpagina in de portal van Print API en
   met je naam bevestigen (ze staan al ingevuld).
2. Verhaal en scèneteksten invoeren; illustraties (zonder tekst) laten maken op de maten uit de tabel
   hierboven, importeren en per scène kiezen.
3. Opmaken en de preview nalopen.
4. Een review-PDF maken, laten lezen en de beoordeling vastleggen (goedgekeurd).
5. De drukklare PDF's maken en één proefexemplaar bestellen.
