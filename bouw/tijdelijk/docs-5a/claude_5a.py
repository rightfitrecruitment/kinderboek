"""CLAUDE.md bijwerken na ronde 5a: exacte vervangingen. Gebruik: python3 -I claude_5a.py <map> <waarden.json> [--schrijf]"""
import json
import re
import sys
from pathlib import Path

V: list[tuple[str, str]] = []


def v(oud: str, nieuw: str) -> None:
    V.append((oud.strip("\n"), nieuw.strip("\n")))


v(
    """
specificatie iets anders, dan geldt Standaard V2; deel 12 noemt de oude regels die vervallen. Er is nog niets van
gebouwd: de regels hieronder beschrijven de code zoals die nu is, en veranderen pas mee in ronde 5a. De vaste grenzen
(budget, verzonnen gegevens, sleutels, geen echte bestellingen) veranderen niet.
""",
    """
specificatie iets anders, dan geldt Standaard V2; deel 12 noemt de oude regels die vervallen. Ronde 5a bouwde er de
standaarden, de kamerplaten, het schildervlak en de boekvorm van; schrijven, schilderen en keuren volgen in ronde 5-7
(ontwerp hoofdstuk 17 en 18, die gaan vóór op de oudere hoofdstukken). De vaste grenzen (budget, verzonnen gegevens,
sleutels, geen echte bestellingen) veranderen niet.
""",
)
v(
    """
(`docs/ONTWERP-PRODUCTIE-ENGINE.md`) zijn ronde 3 (schema 0006) en ronde 4 gebouwd (kernservices, stapcontext,
nagebootste diensten, standaarden, opmaak deel 2); ronde 5-8 is gepland, niet gebouwd: beschrijf dat nooit als bestaand.
""",
    """
(`docs/ONTWERP-PRODUCTIE-ENGINE.md`) zijn ronde 3 (schema 0006), ronde 4 (kernservices, stapcontext, nagebootste
diensten, standaarden, opmaak deel 2) en ronde 5a (Standaard V2: vragenlijst 1.2, kamerplaten, schildervlak, boekvorm)
gebouwd; ronde 5-8 is gepland, niet gebouwd: beschrijf dat nooit als bestaand.
""",
)
v(
    """
**Verder bouwen:** sinds 25-12-2026 gaat de bouw (ronde 5-8) verder met Claude Code op de pc van de eigenaar (VS Code).
Lees voordat je verder bouwt `bouw/LEESMIJ.md`: waar de bouw staat, de vaste werkwijze, en het ongecontroleerde halve
werk van ronde 5. Eerst komt ronde 5a: Standaard V2 verwerken.
""",
    """
**Verder bouwen** (ronde 5-8, sinds 26-12-2026 in een cloudsessie): lees eerst `bouw/LEESMIJ.md`: waar de bouw staat, de
vaste werkwijze, en het ongecontroleerde halve werk van ronde 5 (van vóór Standaard V2).
""",
)
v(
    "| opmaak (ook Master), PDF, drie soorten uitvoer, stapcontext, standaarden; nog geen stappen | `src/kinderboek/engine/` |",
    "| opmaak (ook Master en de boekvorm Standaard V2), PDF, drie soorten uitvoer, stapcontext, standaarden, vaste kamers en schildervlak; nog geen stappen | `src/kinderboek/engine/` |",
)
v(
    "| bestaat (bewaking, exportpoort, back-up; services voor producties, intake, referenties, QA, documenten) | `src/kinderboek/core/` |",
    "| bestaat (bewaking, exportpoort, back-up; services voor producties, intake, referenties, kamerplaten, QA, documenten) | `src/kinderboek/core/` |",
)

# --- projectstructuur --------------------------------------------------------------------------------------------
v(
    "  test_schema_production.py    elke trigger van 0006 met zijn eigen melding geraakt; CHECK's, overgangen, begintoestand",
    "  test_schema_production.py    elke trigger van 0006 en 0007 met zijn eigen melding geraakt; CHECK's, overgangen, begintoestand",
)
v(
    """
  demo_book.py                 fictief voorbeeldboek dat compleet is: 12 scènes, 24 pagina's, omslag (oudere indelingen)
  profiles/                    zes fictieve testprofielen (data/*.json: origineel + bevestigde aanvullingen)
""",
    """
  demo_book.py                 fictief voorbeeldboek dat compleet is: 12 scènes, 24 pagina's, omslag (oudere indelingen)
  demo_v2.py                   fictief voorbeeldboek in Standaard V2: 8 proefplaten, 24 pagina's (testverhaal Lucas)
  profiles/                    zes fictieve testprofielen, origineel + bevestigd (data/1.2/*.json; data/*.json = 1.1, vast)
""",
)
v(
    """
                               0006 productie-engine (14 tabellen, begintoestand, NULL-bewaking; deel 10 op ronde 1)
""",
    """
                               0006 productie-engine (14 tabellen, begintoestand, NULL-bewaking; deel 10 op ronde 1),
                               0007 kamerplaten, het gezinsportret, verwijzingen in de opmaak van een V2-boek
""",
)
v(
    """
    intake.py references.py qa.py artifacts.py   inzendingen, merkmasters + referenties, QA-uitkomsten, documenten
""",
    """
    intake.py references.py qa.py artifacts.py   inzendingen, merkmasters + referenties, QA-uitkomsten, documenten
    rooms.py                   kamerplaten (room_plates): één huis voor alle boeken, alleen een mens geeft ze vrij
""",
)
v(
    """
    layout.py                  paginering en plaatsing in millimeters; typografie, master_layout, propose_font_size
""",
    """
    layout.py                  paginering en plaatsing in millimeters; typografie, master_layout, propose_font_size,
                               v2_layout en measure_story (Standaard V2)
""",
)
v(
    """
    context.py                 StepContext, JobConfig, de GatewayError-klassen (ontwerp §4.6)
""",
    """
    rooms.py plates.py         het vaste huis (kijkhoek per plaat kiezen); basis, masker, terugplakken en natellen
    context.py                 StepContext, JobConfig, de GatewayError-klassen (ontwerp §4.6)
""",
)
v(
    "    fonts.py + fonts/          Andika en EB Garamond, elk met licentie (SIL OFL 1.1), altijd ingesloten in de PDF",
    "    fonts.py + fonts/          Andika, EB Garamond en Liberation Serif, elk met licentie (SIL OFL 1.1), altijd ingesloten",
)
v(
    "  engine_helpers.py            make_book, make_master_book (met PROEFBEELD), NOT_SQUARE, TEST_ACTOR, confirm_spec",
    "  engine_helpers.py            make_book, make_master_book, make_v2_book (met PROEFBEELD), NOT_SQUARE, TEST_ACTOR, confirm_spec",
)
v(
    "docs/                          OPDRACHT-* (de opdracht, bindend), ONTWERP-* (ronde 3-4 gebouwd, 5-8 gepland), IMPLEMENTATIELOGBOEK.md,",
    "docs/                          OPDRACHT-* (de opdracht, bindend), ONTWERP-* (ronde 3-5a gebouwd, 5-8 gepland), IMPLEMENTATIELOGBOEK.md,",
)
v(
    """
bouw/                          overdracht naar de pc: LEESMIJ, pakketkaarten ronde 5-8, aanwijzingen, half werk ronde 5,
                               workflowscripts (geen productcode: de software gebruikt niets hieruit)
""",
    """
bouw/                          LEESMIJ (werkwijze), pakketkaarten en aanwijzingen per ronde, half werk ronde 5,
                               workflowscripts (geen productcode: de software gebruikt niets hieruit)
""",
)

# --- regels van het datamodel ------------------------------------------------------------------------------------
v(
    """
  zonder open poging van hetzelfde project, soort en persoon (0005). Ook blokkerend: geen scène met verhaaltekst, en (niet
  bij `review`) wat `core.books.review_findings` blokkerend noemt voor een gedrukt beeld (ook het omslag).
""",
    """
  zonder open poging van hetzelfde project, soort en persoon (0005). Ook blokkerend: geen scène met verhaaltekst, en (niet
  bij `review`) wat `core.books.review_findings` blokkerend noemt voor een gedrukt beeld (ook kaft en gezinsportret).
  **Geen oordeel is stop:** elk gedrukt beeld heeft als laatste beoordeling een goedkeuring nodig (die van de engine,
  `engine:…`, telt mee). Een V2-boek heeft ook alles nodig wat `core.books.v2_missing_parts` noemt.
""",
)
v(
    """
  hogere versie komt bij hetzelfde project; gelijke inhoud met een ander nummer = apart project. Merkmasters VIS-S01 en
  VIS-L01 (`core/references.py`) geeft alleen een mens vrij; geef nooit een vervanger uit als VIS-S01 of VIS-L01. Een
  goedkeuring van de engine (`core/qa.py`) gaat nooit over een besluit van een mens heen. Een document
""",
    """
  hogere versie komt bij hetzelfde project; gelijke inhoud met een ander nummer = apart project. Een
  goedkeuring van de engine (`core/qa.py`) gaat nooit over een besluit van een mens heen. Een document
""",
)
v(
    """
- **Back-up:** `backend.create_backup()` (database + elk bestand waar die naar verwijst, nagerekend, `manifest.json`;
""",
    """
- **Masters, kamerplaten, gezinsportret:** merkmasters (`core/references.py`: VIS-S02 en VIS-S03 stijl, VIS-L02 opmaak;
  VIS-S01 en VIS-L01 zijn geschiedenis) en kamerplaten (`core/rooms.py`, sleutel uit `room_plate_key`) gelden voor alle
  boeken. Alleen een mens importeert ze en geeft ze vrij; geef nooit een vervanger uit als master of kamerplaat. Eén
  bestand heeft één betekenis. Het gezinsportret (referentie `FAMILY-PORTRAIT`) krijgt alleen van een mens een status.
- **Back-up:** `backend.create_backup()` (database + elk bestand waar die naar verwijst, nagerekend, `manifest.json`;
""",
)

# --- codeafspraken -----------------------------------------------------------------------------------------------
v(
    """
- Typografie is opmaakgegeven met versies: `font_family` (`andika` | `eb_garamond`), `font_size`, `text_color`,
""",
    """
- **Boekvorm** (`format` in de opmaak): `free` (ook zonder `format`: alles van vóór Standaard V2) of `v2`: 24 pagina's, 8
  platen van 2:1 (`v2_spread`), gezinsportret, Zoek mee, Samen praten, colofon, met de vaste maten `taxonomy.V2_*`;
  `normalize_layout` weigert elke andere letter of maat. Wat ontbreekt, is een grijs vak in de review-PDF en blokkeert
  verder. De drie regels hieronder over typografie, Master en lettergrootte gelden voor `free`.
- **Een plaat** loopt altijd via `engine/plates.py`: `base_image` (of `paper_plate`), `build_mask`, `paste_back`; buiten
  het schildervlak zijn er 0 beeldpunten anders. Kamer en kijkhoek kiest `engine/rooms.py` (`choose_views`), nooit een model.
- Een gepubliceerde standaard (`engine/standards/data/<sleutel>@<versie>.json`, hash vastgepind) verandert nooit: een
  wijziging is een nieuwe versie, en `default_pins()` wijst aan welke een nieuwe productie krijgt.
- Typografie is opmaakgegeven met versies: `font_family` (`andika` | `eb_garamond`), `font_size`, `text_color`,
""",
)
v(
    "- Verandert een opmaakregel zo dat een bestaand boek er anders uit gaat zien: verhoog `engine.ENGINE_VERSION` (nu 5)",
    "- Verandert een opmaakregel zo dat een bestaand boek er anders uit gaat zien: verhoog `engine.ENGINE_VERSION` (nu {ENGINE_VERSION})",
)
v(
    """
- Wijzigingen aan de opmaak ook **bekijken**: maak het voorbeeldboek of een Master-boek (`engine_helpers.make_master_book`)
  en bekijk de pagina's (`engine.preview.rasterize`). Een geslaagde test zegt niet dat een pagina er goed uitziet.
""",
    """
- Wijzigingen aan de opmaak ook **bekijken**: maak een voorbeeldboek (`demo_book`, `demo_v2`) of een boek met
  `engine_helpers`, en bekijk de pagina's (`engine.preview.rasterize`). Een geslaagde test zegt niet dat het er goed uitziet.
""",
)
v(
    """
python -m kinderboek.demo_book                        # fictief voorbeeldboek aanmaken (compleet, 24 pagina's)
""",
    """
python -m kinderboek.demo_book                        # fictief voorbeeldboek aanmaken (compleet, 24 pagina's)
python -m kinderboek.demo_v2                          # fictief voorbeeldboek in Standaard V2 (8 platen, 24 pagina's)
""",
)


def main() -> int:
    boom, waarden = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    pad = boom / "CLAUDE.md"
    tekst, fouten = pad.read_text(encoding="utf-8"), 0
    voor = len(tekst)
    for nr, (oud, nieuw) in enumerate(V, 1):
        n = tekst.count(oud)
        if n != 1:
            fouten += 1
            print(f"{nr}: {n} keer gevonden: {oud[:100]!r}")
            continue
        for gat in set(re.findall(r"\{([A-Z_0-9]{3,})\}", nieuw)):
            nieuw = nieuw.replace("{" + gat + "}", str(waarden[gat]))
        tekst = tekst.replace(oud, nieuw)
    lang = [r for r in tekst.splitlines() if len(r) > 124 and not r.startswith("|")]
    print(f"{len(V)} vervangingen, {fouten} fout; {voor} -> {len(tekst)} tekens; {len(lang)} regels langer dan 124 tekens")
    for regel in lang[:8]:
        print("  lang:", len(regel), regel[:90])
    if fouten == 0 and "--schrijf" in sys.argv:
        pad.write_text(tekst, encoding="utf-8")
        print("geschreven")
    return 1 if fouten else 0


raise SystemExit(main())
