"""LEESMIJ, START-HIER, logboek en ontwerp bijwerken na ronde 5a.

Gebruik: python3 -I rest_5a.py <map> <waarden.json> [--schrijf]   (dagboek.md en ontwerpnoot.md in dezelfde map als dit script)
"""
import json
import re
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
boom, waarden = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
fouten = 0
nieuw_per_bestand: dict[str, str] = {}


def vul(tekst: str) -> str:
    global fouten
    for gat in set(re.findall(r"\{([A-Z_0-9]{3,})\}", tekst)):
        if gat not in waarden:
            fouten += 1
            print("geen waarde voor", gat)
            continue
        tekst = tekst.replace("{" + gat + "}", str(waarden[gat]))
    return tekst


def lees(naam: str) -> str:
    return nieuw_per_bestand.get(naam) or (boom / naam).read_text(encoding="utf-8")


def vervang(naam: str, oud: str, nieuw: str) -> None:
    global fouten
    tekst, oud, nieuw = lees(naam), oud.strip("\n"), vul(nieuw.strip("\n"))
    if tekst.count(oud) != 1:
        fouten += 1
        print(f"{naam}: {tekst.count(oud)} keer gevonden: {oud[:90]!r}")
        return
    nieuw_per_bestand[naam] = tekst.replace(oud, nieuw)


def tussen(naam: str, begin: str, eind: str | None, nieuw: str) -> None:
    """Alles vanaf de regel ``begin`` tot de regel ``eind`` (of het einde van het bestand) vervangen."""
    global fouten
    tekst = lees(naam)
    if tekst.count(begin) != 1 or (eind is not None and tekst.count(eind) != 1):
        fouten += 1
        print(f"{naam}: begin of eind niet precies één keer: {begin[:60]!r}")
        return
    a = tekst.index(begin)
    z = len(tekst) if eind is None else tekst.index(eind)
    nieuw_per_bestand[naam] = tekst[:a] + vul(nieuw).rstrip("\n") + ("\n" if eind is None else "\n\n") + tekst[z:]


# --- bouw/LEESMIJ.md ---------------------------------------------------------------------------------------------
L = "bouw/LEESMIJ.md"
tussen(L, "# Verder bouwen op de pc van de eigenaar (VS Code)", "Installeer eerst deze vier dingen (eenmalig):", (HIER / "leesmij/kop.md").read_text(encoding="utf-8"))
vervang(L, "## Deel B — Voor Claude Code op de pc", "## Deel B — Voor de sessie die bouwt")
tussen(L, "### B1. Waar de bouw staat (25-12-2026, aangevuld op 26-12-2026)", "### B3. De vaste werkwijze (bindend)", (HIER / "leesmij/b1b2.md").read_text(encoding="utf-8"))
vervang(L, "   - Voor ronde 5 bestaan deze bestanden al.", "   - Voor ronde 5, 6 en 7 bestaan `extra` en `attacks` al. `stand.txt` schrijft de lead aan het begin van de ronde.")
tussen(L, "### B4. Ronde 5 hervatten", None, (HIER / "leesmij/b4plus.md").read_text(encoding="utf-8"))
vervang(
    L,
    """
Werk volgens deel B van bouw/LEESMIJ.md, in deze volgorde:
1. B2: zet deze pc klaar en draai alle tests.
2. Ronde 5a: verwerk Standaard V2 (deel 12 van dat document).
3. Ronde 5 en ronde 6.
""",
    """
Werk volgens deel B van bouw/LEESMIJ.md, in deze volgorde:
1. B2: zet deze pc klaar en draai alle tests.
2. Kijk in B1 en het logboek waar de bouw staat, en ga daar verder.
3. Ronde 5 en ronde 6, voor zover ze nog niet klaar zijn.
""",
)

# --- docs/START-HIER.md ------------------------------------------------------------------------------------------
S = "docs/START-HIER.md"
vervang(
    S,
    """
werkwijze met de workflowscripts en pakketkaarten, en het ongecontroleerde halve werk van ronde 5. Sinds 25-12-2026
gaat de bouw verder met Claude Code in VS Code op de pc van de eigenaar.
""",
    """
werkwijze met de workflowscripts en pakketkaarten, en het ongecontroleerde halve werk van ronde 5. Sinds 26-12-2026
loopt de bouw in een cloudsessie van Claude Code.
""",
)
vervang(S, "| Vragenlijst V1.1 | `docs/notion/04`, uitgewerkt in `docs/specs/01` |", "| Vragenlijst 1.2 (V1.1 is geschiedenis) | `docs/STANDAARD-V2.md` deel 5, ontwerp §17.3; V1.1 in `docs/notion/04` en `docs/specs/01` |")
vervang(S, "## 4. Waar we staan (25-12-2026)", "## 4. Waar we staan ({DATUM_KORT})")
vervang(
    S,
    """
**Software.** Rondes 1 t/m 4 van het ontwerp zijn gebouwd, elk onafhankelijk gecontroleerd: beveiligde kern,
databaseschema voor de productie-engine, producties met lease en herstel, intake, merkmasters en referenties,
QA-opslag, stapcontext en de lijst van 17 stappen, nagebootste externe diensten met prijsberekening, standaarden en
zes testprofielen, opmaak volgens de Master, kaft, drie soorten uitvoer en PDF-export. Het Production Lab draait.
""",
    """
**Software.** Rondes 1 t/m 5a van het ontwerp zijn gebouwd, elk onafhankelijk gecontroleerd: beveiligde kern,
databaseschema voor de productie-engine, producties met lease en herstel, intake, merkmasters en referenties,
QA-opslag, stapcontext en de lijst van 17 stappen, nagebootste externe diensten met prijsberekening, standaarden en
zes testprofielen, opmaak, kaft, drie soorten uitvoer en PDF-export. Van Standaard V2 zijn er de vragenlijst 1.2, de
opslag voor vaste kamers, het schildervlak met terugleggen en de boekvorm van 24 pagina's. Het Production Lab draait.
""",
)
vervang(
    S,
    """
**Inhoud.** Vragenlijst V1.1, personalisatieregels, redactioneel kader en beeldstandaard liggen vast op
ontwerpniveau.
""",
    """
**Inhoud.** Standaard V2 (vragenlijst 1.2, verhaalsysteem, stijl, kamers en controles) is goedgekeurd door de eigenaar.
""",
)
vervang(
    S,
    "| 5a (eerst, niet begonnen) | Standaard V2 verwerken: nieuwe standaarden, opmaak, vaste kamers, bijgewerkte aanwijzingen (`docs/STANDAARD-V2.md`, deel 12) | Ronde 5 bouwt op de nieuwe stijl, vragenlijst en werkwijze |",
    "| 5a (klaar) | Standaard V2 verwerkt: nieuwe standaarden, opmaak, vaste kamers, bijgewerkte aanwijzingen (`docs/STANDAARD-V2.md`, deel 12) | Ronde 5 bouwt op de nieuwe stijl, vragenlijst en werkwijze |",
)
vervang(S, "| 5 (begonnen, niet af) | EF gateway,", "| 5 (nu) | EF gateway,")
vervang(
    S,
    """
Ronde 5 is op 20-12-2026 begonnen en twee keer onderbroken: door de weeklimiet van het account en door de verhuizing
naar de pc. Het halve werk staat ongecontroleerd in `bouw/rondes/r5/half-werk/` en zit niet in de code; hoe het verder
gaat, staat in `bouw/LEESMIJ.md` (B4).
""",
    """
Ronde 5 is op 20-12-2026 begonnen en daarna onderbroken. Het halve werk van toen (van vóór Standaard V2) staat
ongecontroleerd in `bouw/rondes/r5/half-werk/` en zit niet in de code; hoe het verder gaat, staat in `bouw/LEESMIJ.md`
(B4).
""",
)
vervang(
    S,
    """
- De zes nieuwste **Noah-platen zonder tekst**: dat worden de nieuwe masters VIS-S02 (stijl) en VIS-L02 (opmaak) van
  Standaard V2. En de geschilderde, goedgekeurde kamerplaten.
- De originele masterbeelden **VIS-S01** (Sophie keuken, `IMG_8953(3).jpeg`) en **VIS-L01** (Noah race-spread), en
  de overige referentiebeelden; de lijst staat in `docs/notion/README.md`. Zonder deze kan de beeldroute niet echt
  worden getest.
""",
    """
- De zes nieuwste **Noah-platen zonder tekst**: daaruit komen de masters van Standaard V2: VIS-S02 (stijl, hele kamer),
  VIS-S03 (stijl, dichterbij) en VIS-L02 (opmaak). En de geschilderde, goedgekeurde kamerplaten. Zonder deze kan de
  beeldroute niet echt worden getest. De oude masters VIS-S01 en VIS-L01 zijn niet meer nodig.
""",
)
vervang(S, "- Nooit een vervanger uitgeven als VIS-S01 of VIS-L01. Maten van de drukker bevestigt alleen een mens.", "- Nooit een vervanger uitgeven als master of kamerplaat. Maten van de drukker bevestigt alleen een mens.")

# --- docs/IMPLEMENTATIELOGBOEK.md --------------------------------------------------------------------------------
G = "docs/IMPLEMENTATIELOGBOEK.md"
vervang(
    G,
    "| 5a | Standaard V2 verwerken (`docs/STANDAARD-V2.md`, deel 12): nieuwe standaarden en vragenlijst 1.2, opmaak, vaste kamers, bijgewerkt ontwerp en aanwijzingen | nog niet begonnen; komt vóór ronde 5 |",
    "| 5a | Standaard V2 verwerken (`docs/STANDAARD-V2.md`, deel 12): V2-STD standaarden, vragenlijst 1.2 en testgezinnen; V2-KERN kamerplaten en masters (0007); V2-BEELD kamers, schildervlak en terugplakken; V2-OPM de boekvorm | {RONDE_5A_STAND} |",
)
vervang(
    G,
    "| begonnen vanaf `588988c`, niet af: onderbroken door de weeklimiet (20-12 t/m 25-12) en daarna overgedragen naar de pc van de eigenaar; het halve werk staat ongecontroleerd in `bouw/rondes/r5/half-werk/` (zie `bouw/LEESMIJ.md`) |",
    "| opdrachten herschreven voor Standaard V2 (ontwerp §18); de bouw begint na ronde 5a. Het halve werk van vóór Standaard V2 staat ongecontroleerd in `bouw/rondes/r5/half-werk/` |",
)
vervang(G, "- De originele masterbeelden (VIS-S01, VIS-L01) ontbreken nog. Er komt nooit een vervanger voor in de plaats.", "- De masterbeelden (sinds Standaard V2: VIS-S02, VIS-S03 en VIS-L02) en de kamerplaten ontbreken nog. Er komt nooit een\n  vervanger voor in de plaats.")
vervang(G, "gelden de keuzes daar; de lijst hieronder beschrijft wat de code nu nog doet.", "gelden de keuzes daar. De lijst hieronder is van daarvóór: in de code geldt ze nog voor boeken in de vrije vorm.") if "gelden de keuzes daar; de lijst hieronder beschrijft wat de code nu nog doet." in lees(G) else None
vervang(G, "- De originele masterbestanden VIS-S01 en VIS-L01.", "- De zes nieuwste Noah-platen zonder tekst (voor de masters VIS-S02, VIS-S03 en VIS-L02) en de goedgekeurde\n  kamerplaten. De oude masters VIS-S01 en VIS-L01 zijn niet meer nodig.\n- De code op GitHub op privé zetten (Standaard V2, deel 11): de repository is nu openbaar.")
vervang(G, "- Goedkeuring van de voorlopige standaarden (intakecontract 1.1, rollen van referenties, paginaplan, prijzen) en van", "- Goedkeuring van de voorlopige standaarden (intakecontract 1.2, stijlprofiel, kamers, rollen van referenties, paginaplan,\n  prijzen), van de keuzelijsten met plaatjes en de tekst van het colofon (voorstellen van de lead), en van")
tekst = lees(G)
nieuw_per_bestand[G] = tekst.rstrip("\n") + "\n\n" + vul((HIER / "dagboek.md").read_text(encoding="utf-8")).strip("\n") + "\n"

# --- docs/ONTWERP-PRODUCTIE-ENGINE.md ----------------------------------------------------------------------------
O = "docs/ONTWERP-PRODUCTIE-ENGINE.md"
vervang(
    O,
    """
> Bouwstand (20-12-2026): ronde 3 en 4 zijn gebouwd. Waar de code afwijkt of meer heeft, gaat de code voor; de bewuste
> afwijkingen staan aan het eind van §16 (ronde 3, over bijlage A) en aan het eind van §15 (ronde 4).
> **Standaard V2 (26-12-2026):** `docs/STANDAARD-V2.md` gaat vóór dit ontwerp. Wat daardoor verandert, staat in §17;
> zegt een ouder deel hieronder iets anders, dan geldt §17.
""",
    """
> Bouwstand ({DATUM_KORT}): ronde 3, 4 en 5a zijn gebouwd. Waar de code afwijkt of meer heeft, gaat de code voor; de bewuste
> afwijkingen staan aan het eind van §16 (ronde 3, over bijlage A), §15 (ronde 4) en §17 (ronde 5a).
> **Standaard V2 (26-12-2026):** `docs/STANDAARD-V2.md` gaat vóór dit ontwerp. Wat daardoor verandert, staat in §17 (gebouwd
> in ronde 5a) en §18 (ronde 5 tot en met 7); zegt een ouder deel hieronder iets anders, dan gelden die twee.
""",
)
tussen_kop = "## 18. Standaard V2 in ronde 5, 6 en 7"
tekst = lees(O)
if tekst.count(tussen_kop) != 1:
    fouten += 1
    print("ontwerp: kop van hoofdstuk 18 niet precies één keer")
else:
    nieuw_per_bestand[O] = tekst.replace(tussen_kop, vul((HIER / "ontwerpnoot.md").read_text(encoding="utf-8")).strip("\n") + "\n\n" + tussen_kop)

for naam, tekst in nieuw_per_bestand.items():
    print(f"{naam}: {len((boom / naam).read_text(encoding='utf-8'))} -> {len(tekst)} tekens")
print(fouten, "fout")
if not fouten and "--schrijf" in sys.argv:
    for naam, tekst in nieuw_per_bestand.items():
        (boom / naam).write_text(tekst, encoding="utf-8")
    print("geschreven")
raise SystemExit(1 if fouten else 0)
