"""README.md bijwerken na ronde 5a: exacte vervangingen.

Gebruik: python3 -I readme_5a.py <map van de repository> <waarden.json> [--schrijf]

waarden.json bevat de gemeten getallen; een ontbrekend getal is een fout, zodat er nooit een gok in de README komt.
"""
import json
import re
import sys
from pathlib import Path

V: list[tuple[str, str]] = []


def v(oud: str, nieuw: str) -> None:
    V.append((oud.strip("\n"), nieuw.strip("\n")))


# --- inleiding ---------------------------------------------------------------------------------------------------
v(
    """
Teksten schrijf je zelf; beelden maak je buiten het systeem en importeer je met de hand. Van de automatische
productie zijn het databaseschema en de eerste services gebouwd (ronde 3 en 4), maar de keten draait nog
niet. Zie [Voortgang](#voortgang).
""",
    """
Teksten schrijf je zelf; beelden maak je buiten het systeem en importeer je met de hand. Sinds ronde 5a kent het
systeem ook de vaste boekvorm van [Standaard V2](docs/STANDAARD-V2.md): 24 pagina's met 8 platen. Van de
automatische productie zijn het databaseschema en de eerste services gebouwd (ronde 3 en 4), maar de keten
draait nog niet. Zie [Voortgang](#voortgang).
""",
)

v(
    """
python -m kinderboek.demo_book     # optioneel: fictief voorbeeldboek dat compleet is (12 scènes, 24 pagina's)
""",
    """
python -m kinderboek.demo_book     # optioneel: fictief voorbeeldboek dat compleet is (12 scènes, 24 pagina's)
python -m kinderboek.demo_v2       # optioneel: fictief voorbeeldboek in Standaard V2 (8 platen, 24 pagina's)
""",
)

# --- de schermen -------------------------------------------------------------------------------------------------
v(
    "| | Beoordelen | Oordeel en scores per beeld; afwijkingen vastleggen |",
    "| | Beoordelen | Oordeel en scores per beeld; afwijkingen vastleggen. Zonder goedkeuring wordt een beeld niet vrijgegeven en niet gedrukt |",
)
v(
    "| Boek | Opmaak en export | Het boek opmaken (ook de typografie), als preview bekijken,",
    "| Boek | Opmaak en export | De boekvorm kiezen (Standaard V2 of Vrij), het boek opmaken, als preview bekijken,",
)

# --- werkwijze ---------------------------------------------------------------------------------------------------
v(
    """
1. *Verhaal en scènes*: de tekst per scène. Het aantal scènes is vrij.
2. *Gegenereerde beelden*: importeer per scène een illustratie en **kies** er één. Importeer een apart
   omslagbeeld zonder scène.
3. *Opmaak en export → Opmaak*: titel, omslag en per scène een indeling. Opslaan maakt een nieuwe versie.
""",
    """
1. *Verhaal en scènes*: de tekst per scène. Een boek in Standaard V2 heeft er precies 8; in een vrij boek is het
   aantal vrij.
2. *Gegenereerde beelden*: importeer per scène een illustratie en **kies** er één. Importeer een apart
   omslagbeeld zonder scène, en voor Standaard V2 ook een gezinsportret. Geef daarna bij *Beoordelen* elk beeld
   dat in het boek komt een oordeel: alleen een goedgekeurd beeld wordt vrijgegeven of gedrukt.
3. *Opmaak en export → Opmaak*: kies eerst de boekvorm (zie hieronder) en vul dan de rest in. Opslaan maakt een
   nieuwe versie.
""",
)

v(
    """
### De indelingen per scène

| Indeling | Pagina's | Illustratie | Tekst |
""",
    """
### De boekvorm: Standaard V2 of Vrij

Een nieuw project begint als **Vrij**. Overzetten kan altijd: het scherm zegt vooraf wat er wel en niet meegaat, en
de oude opmaak blijft bewaard als eerdere versie.

**Standaard V2** is de vaste vorm van een Dear Chapter-boek (`docs/STANDAARD-V2.md`, deel 2), altijd 24 pagina's:

| Pagina | Wat er staat |
|--------|--------------|
| 1 | Titel |
| 2–3 | Gezinsportret, met links de opdracht en de namen |
| 4–19 | 8 platen over twee pagina's, met links de tekst |
| 20–21 | Zoek mee: 5 dingen uit het boek, elk met een ronde uitsnede uit een plaat |
| 22–23 | Samen praten, en een kader om in te tekenen |
| 24 | Colofon |

Letter, lettergroottes, kleuren en tekstvak liggen vast: Liberation Serif, 21,4 punten voor gewone tekst, 30 voor
harde woorden en 19 voor fluisterwoorden, op crème papier. Het scherm toont alle vaste maten; je kunt ze niet
wijzigen. Je vult alleen in wat per boek verschilt: titel, kaft, portret met namen, welke woorden hard of fluisterend
klinken, de 5 dingen van "Zoek mee", de vragen, de tekenopdracht en het colofon. Een plaat is twee keer zo breed als
hoog en is links, onder de tekst, leeg papier; dat meet de controle na. Past een tekst niet, dan moet de tekst
korter: de letter wordt nooit kleiner.

**Vrij** is alles wat er vóór Standaard V2 was: per scène een eigen indeling, en je kiest zelf de letter en de
maten.

### De indelingen per scène (boekvorm Vrij)

| Indeling | Pagina's | Illustratie | Tekst |
""",
)

v(
    "echte, doorzoekbare tekst overheen gezet (lettertype Andika of EB Garamond, altijd ingesloten). Je",
    "echte, doorzoekbare tekst overheen gezet (Andika, EB Garamond of Liberation Serif, altijd ingesloten). Je",
)

v(
    """
| Twee pagina's | 2516 × 1276 pixels | 5032 × 2552 pixels | ongeveer 2 : 1 |
""",
    """
| Twee pagina's | 2516 × 1276 pixels | 5032 × 2552 pixels | ongeveer 2 : 1 |
| Plaat of gezinsportret van Standaard V2 | 2552 × 1276 pixels | 5104 × 2552 pixels | 2 : 1 (1,99 tot 2,01) |
""",
)

# --- wat de controle doet ----------------------------------------------------------------------------------------
v(
    """
geen titel · geen omslagbeeld · een beeld in het boek (ook het omslag) dat gearchiveerd of afgekeurd is,
waarvan de laatste beoordeling "Afgekeurd" is, waarbij een fout met ernst "Ernstig" open staat, of dat
precies hetzelfde bestand is als een afgekeurd beeld in dit project (tot dat beeld opnieuw is
goedgekeurd). Er komt nooit stilletjes een ander beeld voor in de plaats.
""",
    """
geen titel · geen omslagbeeld · een beeld in het boek (ook het omslag) zonder goedkeuring: nog niet beoordeeld, of
met als laatste beoordeling "Aanpassen" of "Afgekeurd" · een beeld dat gearchiveerd of afgekeurd is, waarbij een
fout met ernst "Ernstig" open staat, of dat precies hetzelfde bestand is als een afgekeurd beeld in dit project (tot
dat beeld opnieuw is goedgekeurd). Er komt nooit stilletjes een ander beeld voor in de plaats.

**Geen oordeel is stop.** Dat een beeld een goedkeuring nodig heeft, geldt sinds ronde 5a voor elk boek, ook voor
boeken van daarvoor. Een review-PDF kan altijd: die is er juist om te kunnen oordelen.

**Bij Standaard V2** komt daar bij. Blokkerend: niet precies 8 platen · geen gezinsportret, of geen namen daarbij ·
"Zoek mee" niet compleet, of een plek in de lege linkerkant van een plaat · geen vragen bij "Samen praten", geen
tekenopdracht of geen colofon · een plaat die niet 2 op 1 is · een plaat die op de plek van de tekst niet leeg is
(meer dan 0,5 % van het tekstvak heeft een andere kleur dan het papier; die grens is *voorlopig*) · een hard of
fluisterwoord dat niet precies zo in de tekst staat · tekst die niet past. In de review-PDF staat op de plek van wat
ontbreekt een grijs vak. Waarschuwing: het midden van een ronde uitsnede is opgeschoven, omdat de gekozen plek te
dicht bij de rand ligt.
""",
)
v(
    """
is omgezet naar sRGB of een transparante achtergrond is wit gemaakt · scène zonder tekst · de laatste
beoordeling van een beeld is "Aanpassen" · een open fout met ernst "Klein" of "Middel" · het boek heeft
een ander aantal pagina's dan het werkdoel in de opmaak (er wordt nooit iets opgevuld of weggelaten om dat
doel te halen).
""",
    """
is omgezet naar sRGB of een transparante achtergrond is wit gemaakt · scène zonder tekst · een open fout met
ernst "Klein" of "Middel" · een vrij boek heeft een ander aantal pagina's dan het werkdoel in de opmaak (er
wordt nooit iets opgevuld of weggelaten om dat doel te halen).
""",
)
v(
    """
minstens één scène met verhaaltekst · precies de beelden die nu gekozen zijn, met een ongewijzigd bestand
en (behalve bij een review-PDF) zonder afkeuring of ernstige open fout · het aantal pagina's en de
paginamaten van beide PDF's, met een eigen PDF-lezer.
""",
    """
minstens één scène met verhaaltekst · precies de beelden die nu gekozen zijn, met een ongewijzigd bestand
en (behalve bij een review-PDF) met een goedkeuring en zonder ernstige open fout · bij Standaard V2: alle vaste
onderdelen zijn ingevuld · het aantal pagina's en de paginamaten van beide PDF's, met een eigen PDF-lezer.
""",
)

# --- voortgang ---------------------------------------------------------------------------------------------------
v(
    """
- **Production Lab** (`src/kinderboek/lab/`): de veertien schermen uit de tabel hierboven.
- **Voorbeelden**: `python -m kinderboek.demo` (onaf project) en `python -m kinderboek.demo_book`
  (compleet boek). Fictief, met getekende placeholders die duidelijk als "geen AI" zijn gemarkeerd
  (*gesimuleerd*).
""",
    """
- **Standaard V2 in de code** (ronde 5a, op {DATUM_LANG} in de hoofdtak), vier pakketten:
  - *Vragenlijst 1.2, stijl en prijzen* (`engine/standards/`, `profiles/`): het intakecontract 1.2, het
    stijlprofiel van de nieuwste Noah-platen in woorden, de zes testgezinnen in versie 1.2 en een prijslijst met
    OpenAI erbij. De bestanden van versie 1.1 zijn niet veranderd.
  - *Vaste kamers in de opslag* (migratie 0007, `core/rooms.py`): een kamerplaat geldt voor alle boeken. Alleen een
    mens importeert haar en geeft haar vrij. De merkmasters heten nu VIS-S02 en VIS-S03 (stijl) en VIS-L02 (opmaak).
    Over het gezinsportret beslist alleen een mens: de database weigert een status die de engine het geeft.
  - *Schilderen in een vaste kamer* (`engine/rooms.py`, `engine/plates.py`): de kamers en kijkhoeken van het huis,
    een vaste regel die per plaat de kijkhoek kiest, het vlak waarin een beeldmodel mag schilderen, en het
    terugleggen van de kamer daarbuiten. Daarna wordt geteld dat er buiten het vlak 0 beeldpunten anders zijn.
  - *De boekvorm Standaard V2*: zie [De boekvorm](#de-boekvorm-standaard-v2-of-vrij). Nieuw voor elk boek: geen
    oordeel is stop. De versie van de opmaak is nu {ENGINE_VERSION}.

  Elk pakket is door een andere agent gecontroleerd dan die het bouwde, en daarna is de samenhang van het geheel
  onafhankelijk gecontroleerd.
  *Aantoonbaar werkend*: {N_NIEUW} nieuwe tests. Oude boeken komen er pagina voor pagina hetzelfde uit. De controle
  van de samenhang liep de weg "testgezin → inzending → kijkhoek → schildervlak → plaat → boek → review-PDF →
  beoordeling → vrijgegeven boek" door met de echte onderdelen.
  *Gesimuleerd*: elke plaat, kamer en master. Er zijn alleen proefbeelden die de code zelf tekent; er is nog geen
  echte kamerplaat en geen echte master.
  *Nog onbewezen productkwaliteit*: of een echt beeldmodel netjes binnen het vlak schildert, of de letter en de maten
  op papier goed lezen, en of de voorlopige grenzen (zoals 0,5 % in het tekstvak) kloppen. De teksten van "Zoek
  mee", "Samen praten" en het colofon in het voorbeeldboek zijn een voorstel.
- **Production Lab** (`src/kinderboek/lab/`): de veertien schermen uit de tabel hierboven.
- **Voorbeelden**: `python -m kinderboek.demo` (onaf project), `python -m kinderboek.demo_book` (compleet boek in de
  oudere indelingen) en `python -m kinderboek.demo_v2` (compleet boek in Standaard V2, met het testverhaal van Lucas dat
  de eigenaar nog moet beoordelen). Fictief, met getekende placeholders die duidelijk als "geen AI" zijn gemarkeerd
  (*gesimuleerd*).
""",
)

v(
    """
- **Automatische tests** (`python -m pytest`): 1435 tests, alle geslaagd (zelf gemeten op 20 december
  2026, na ronde 4). 378 voor de beveiliging en het databaseschema (ronde 1, de reparaties uit de
  stresstestanalyse en het schema van ronde 3), 195 voor opslag, versiebeheer, de regels van het datamodel en
  de beoordeling van het boek, 291 voor opmaak (ook de Master), controle, PDF en de drie soorten uitvoer, 55
  voor de schermen (waaronder één die via het scherm een compleet boek exporteert), 245 voor de services van
  ronde 4 (producties, herstel, intake, referenties, kwaliteitscontrole, documenten, stapcontext en de keten),
  161 voor de standaarden en testprofielen, 26 voor de nagebootste diensten en 84 voor de bouwregels en de
  samenhang tussen de onderdelen.
""",
    """
- **Automatische tests** (`python -m pytest`): {N_TOTAAL} tests, alle geslaagd (zelf gemeten op {DATUM_LANG},
  na ronde 5a). {G_BEVEILIGING} voor de beveiliging en het databaseschema (ronde 1, de reparaties uit de
  stresstestanalyse en het schema van ronde 3 en 5a), {G_OPSLAG} voor opslag, versiebeheer, de regels van het
  datamodel en de beoordeling van het boek, {G_OPMAAK} voor opmaak (ook de Master), controle, PDF en de drie soorten
  uitvoer, {G_SCHERMEN} voor de schermen (waaronder één die via het scherm een compleet boek exporteert), {G_RONDE4}
  voor de services van ronde 4 (producties, herstel, intake, referenties, kwaliteitscontrole, documenten, stapcontext
  en de keten), {G_STANDAARDEN} voor de standaarden en testprofielen van versie 1.1, {G_V2} voor Standaard V2
  (vragenlijst 1.2, kamers, schildervlak, boekvorm), {G_DIENSTEN} voor de nagebootste diensten en {G_BOUWREGELS} voor de
  bouwregels en de samenhang tussen de onderdelen.
""",
)

v(
    """
- **Ontwerp van de productie-engine** (`docs/ONTWERP-PRODUCTIE-ENGINE.md`, 5.120 regels): hoe de
  automatische productie wordt gebouwd, in 23 pakketten verdeeld over ronde 3 t/m 8. Nagelezen door
  twee tegenlezers en goedgekeurd in een eindcontrole. Ronde 3 (het databaseschema) en ronde 4 (de eerste
  services, de nagebootste diensten, de standaarden en opmaak deel 2) zijn gebouwd en zitten in de hoofdtak.
  Ronde 5 (de uitvoerder van een productie en de eerste stappen) is begonnen maar niet af: het halve werk is
  ongecontroleerd bewaard in `bouw/rondes/r5/half-werk/` en zit niet in de code. De bouw gaat verder op de pc van de
  eigenaar, in VS Code; zie `bouw/LEESMIJ.md`.
""",
    """
- **Ontwerp van de productie-engine** (`docs/ONTWERP-PRODUCTIE-ENGINE.md`): hoe de automatische productie wordt
  gebouwd, in ronde 3 t/m 8. Hoofdstuk 17 en 18 vertalen Standaard V2 naar bouwregels en gaan vóór op de oudere
  hoofdstukken. Nagelezen door onafhankelijke tegenlezers. Ronde 3, ronde 4 en ronde 5a zijn gebouwd en zitten in de
  hoofdtak. Ronde 5 (de uitvoerder van een productie en de eerste stappen) was begonnen vóór Standaard V2: dat halve
  werk staat ongecontroleerd in `bouw/rondes/r5/half-werk/` en zit niet in de code. De bouw gaat verder in een
  cloudsessie; zie `bouw/LEESMIJ.md`.
""",
)

v(
    """
- Alles uit het ontwerp na ronde 4 (ronde 5 t/m 8), waaronder: echte koppelingen met taal- en beeldmodellen
""",
    """
- Alles uit het ontwerp na ronde 5a (ronde 5 t/m 8), waaronder: echte koppelingen met taal- en beeldmodellen
""",
)
v(
    """
- Een back-up terugzetten met een knop in het Lab.
""",
    """
- Een scherm in het Lab voor kamerplaten en merkmasters: importeren en vrijgeven kan nu alleen in code.
- Een back-up terugzetten met een knop in het Lab.
""",
)

# --- bekende beperkingen -----------------------------------------------------------------------------------------
v(
    """
- Twee lettertypen (Andika en EB Garamond, beide SIL Open Font License) en vaste lettergroottes (14, 16,
  18, 19, 20, 21 of 22 punten). Woorden worden niet afgebroken met een streepje,
""",
    """
- Drie lettertypen (Andika, EB Garamond en Liberation Serif, alle drie SIL Open Font License). In een vrij boek
  vaste lettergroottes (14, 16, 18, 19, 20, 21 of 22 punten); in Standaard V2 liggen letter en maten helemaal
  vast. Woorden worden niet afgebroken met een streepje,
""",
)
v(
    """
- Een productie (de automatische keten) kun je nog niet starten: de uitvoerder en de stappen komen in
  ronde 5 en 6, en het Lab toont producties nog niet.
""",
    """
- Een productie (de automatische keten) kun je nog niet starten: de uitvoerder en de stappen komen in
  ronde 5 en 6, en het Lab toont producties nog niet.
- **Een ouder boek kan nu op een oordeel wachten.** Een beeld dat nooit is beoordeeld, houdt het vrijgeven en de
  drukklare bestanden tegen. Beoordeel het alsnog bij *Beoordelen*.
- Of een plaat links echt leeg papier is, meet de controle; of de rest van de plaat klopt (dezelfde mensen, kleren en
  kamer), beoordeelt voorlopig alleen een mens.
""",
)
v(
    """
- Geen schutbladen, paginanummers of colofon.
""",
    """
- Geen schutbladen en geen paginanummers. Een colofon is er alleen in de boekvorm Standaard V2.
""",
)
v(
    "(19 december 2026). Stand, zelf gemeten: 284 geslaagd, 80 verwacht mislukt, 0 mislukt. Van de 80 zijn er",
    "(19 december 2026). Stand, zelf gemeten na ronde 5a: {PARK_OK} geslaagd, {PARK_X} verwacht mislukt, 0 mislukt. Van de {PARK_X} zijn er",
)

# --- kortste weg -------------------------------------------------------------------------------------------------
v(
    """
2. Verhaal en scèneteksten invoeren; illustraties (zonder tekst) laten maken op de maten uit de tabel
   hierboven, importeren en per scène kiezen.
3. Opmaken en de preview nalopen.
4. Een review-PDF maken, laten lezen en de beoordeling vastleggen (goedgekeurd).
5. De drukklare PDF's maken en één proefexemplaar bestellen.
""",
    """
2. Verhaal en scèneteksten invoeren (8 scènes voor Standaard V2); platen, gezinsportret en kaft (zonder tekst) laten
   maken op de maten uit de tabel hierboven, importeren, per scène kiezen en elk beeld beoordelen.
3. De boekvorm Standaard V2 kiezen, de onderdelen invullen en de preview nalopen.
4. Een review-PDF maken, laten lezen en de beoordeling vastleggen (goedgekeurd).
5. De drukklare PDF's maken en één proefexemplaar bestellen.
""",
)


def main() -> int:
    boom, waarden = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    pad = boom / "README.md"
    tekst, fouten = pad.read_text(encoding="utf-8"), 0
    for nr, (oud, nieuw) in enumerate(V, 1):
        n = tekst.count(oud)
        if n != 1:
            fouten += 1
            print(f"{nr}: {n} keer gevonden: {oud[:90]!r}")
            continue
        gaten = set(re.findall(r"\{([A-Z0-9_]+)\}", nieuw))
        mist = sorted(g for g in gaten if g not in waarden)
        if mist:
            fouten += 1
            print(f"{nr}: geen waarde voor {mist}")
            continue
        for gat in gaten:
            nieuw = nieuw.replace("{" + gat + "}", str(waarden[gat]))
        tekst = tekst.replace(oud, nieuw)
    lang = [r for r in tekst.splitlines() if len(r) > 122 and not r.startswith("|")]
    print(f"{len(V)} vervangingen, {fouten} fout; {len(lang)} regels langer dan 122 tekens")
    if fouten == 0 and "--schrijf" in sys.argv:
        pad.write_text(tekst, encoding="utf-8")
        print("geschreven")
    return 1 if fouten else 0


raise SystemExit(main())
