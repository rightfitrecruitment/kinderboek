### B4. Ronde 5

Alles staat klaar in `bouw/rondes/r5/`:

| Bestand | Inhoud |
|---|---|
| `<ID>.json` | pakketkaart: bestanden, te lezen paragrafen, wat het oplevert, acceptatietests |
| `extra-<ID>.txt` | bindende aanwijzingen van de lead; punt R gaat over het halve werk |
| `attacks-<ID>.txt` | extra aanvallen voor de controleur |
| `launch-<ID>.json` | de argumenten voor de workflow |
| `basiscommit.py` | kleine wijzigingen van de lead die vóór de werkkopieën in de hoofdtak moeten |
| `start_werkkopieen.sh` | maakt de zes werkkopieën, met het halve werk erin voor zover het nog past |
| `stand-vroeg.txt`, `stand.txt` | waar de bouw stond toen een pakket begon |
| `half-werk/<ID>.patch`, `half-werk/STATUS.md` | het ongecontroleerde halve werk |

1. **Basiscommit van de lead.** Gemaakt met `bouw/rondes/r5/basiscommit.py`, door een onafhankelijke controleur nagekeken en
   vastgelegd op `wt/r5-basis`. Voeg die tak samen met de hoofdtak vóór het eerste pakket van ronde 5.
2. **`stand.txt`** (E-STORY1 en E-VQA) en **`stand-vroeg.txt`** (EF, E-IN, E-VIS1 en O1, die eerder begonnen).
3. **Werkkopieën:** `bash bouw/rondes/r5/start_werkkopieen.sh <BASIS> [pakketten]`. Het script zegt welke bestanden uit het halve
   werk niet meer passen. De paden bovenin horen bij de cloudsessie van 26-12-2026: pas ze zo nodig aan.
4. **Workflows starten**, per pakket met de argumenten uit `launch-<ID>.json` (vul `<WERKMAP>`, `<REPO>` en `<BASIS>` in):
   EF, E-IN, E-STORY1 en E-VQA met `pakket.js`; E-VIS1 en O1 met `pakket-tweedelig.js`.
   - Een pakket houdt één processor bezig, en soms meer. Op vier processors liepen er vier tegelijk goed.
   - Stopt een workflow op de gebruikslimiet, start hem na de reset opnieuw met hetzelfde script en dezelfde
     argumenten (`resumeFromRunId`). Afgemaakte agents geven dan hun opgeslagen resultaat terug.
   - `node bouw/workflows/droogloop.js bouw/workflows/pakket.js <args.json>` draait een script met nep-agents (optioneel).
5. **Integreren** met `bouw/workflows/integratie.js`, in de volgorde EF, E-IN, E-STORY1, E-VQA, E-VIS1, O1. Vervang
   daarbij de nepdelen met "INTEGRATIE (ronde 5, …)" in `tests/test_production.py`,
   `tests/test_production_recovery.py` en `tests/test_backend_files.py` door de echte modules.
6. **Samenhang en mockproductie** voor ronde 5 (ontwerp §9.5 en §18):
   - `submit_questionnaire` met een bevestigd testgezin (vragenlijst 1.2, mock) plus `run_job`: `intake_validate` en
     `personalization` slagen, daarna `blocked` met "stap nog niet gebouwd" bij `story_brief`;
   - de zes `original`-gezinnen geven `needs_input`, met de open vragen van ontwerp §18.3;
   - de beeldopdracht voor een plaat wordt gemaakt voor het voorbeeldboek in Standaard V2.
7. **Documentatie en push** (B3 punt 6).

### B5. Ronde 6, 7 en 8

De kaarten, aanwijzingen en aanvallen van ronde 6 en 7 staan klaar. Per ronde schrijft de lead nog `stand.txt` en maakt
hij een basiscommit als dat nodig is.

- **Ronde 6** (`bouw/rondes/r6`), samenvoegen in de volgorde E-BRIEF, E-STORY2, E-REF, E-ART, E-BOOK, E-FB. E-STORY2 gaat in
  twee controledelen. E-ART bouwt verder op de goedgekeurde tak van E-REF.
  - Basiscommit: `portrait` in `FEEDBACK_ROUTES` (`core/taxonomy.py`), met de tests die die lijst vastpinnen.
  - Controle aan het einde: Sophie komt in mock tot `awaiting_human_review`; daarna feedback en een nieuwe ronde;
    goedkeuring levert `completed` op, met `released`.
- **Ronde 7** (`bouw/rondes/r7`): SV2 (echte koppelingen, alleen getest met nagebootste antwoorden) en PROEF (proefplaat en
  proef van de controleur) eerst, dan LAB, T14 en KERN2. SV2 mag naast ronde 6 lopen zodra ronde 5 is samengevoegd.
  - KERN2 is de kernachterstand met migratie `0008`: regels die nu alleen in de code staan (zoals die over een kopie van
    een afgekeurd beeld), ook in de database. Het kan pas na heel ronde 6.
  - Controle: `python -m kinderboek.demo_production`, alle scenario's van §9.6, en het Lab in een browser.
- **Het echte testboek (Noah)** pas als de eigenaar sleutels én een budget heeft gegeven.
- **Ronde 8** (`bouw/rondes/r8`): DOC, met `test_docs.py` en elk commando uit de README. Daarna het eindrapport volgens §16
  van de opdracht.

Een nieuwe migratie is altijd een besluit van de lead (§9.1).

### B6. Open punten die meegaan

- **`bouw/kleine-punten.json`**: de kleine bevindingen van de controles tot en met ronde 5a, meestal met eigenaar
  (`owner`) en toestand (`state_after_gate`). Niet alles is nog open: ga per ronde na welke punten bij de pakketten horen.
- **Twijfels uit eerdere documentatiecontroles:**
  - De goedkeuringspoort verschilt per laag. De engine vraagt voor `final` altijd een geldige goedkeuring; de kern
    pas na de eerste beoordeling.
  - De tabel met beeldmaten in de README en oudere zinnen over "met de hand in een browser" zijn niet opnieuw
    nagelopen.
- **Beeldmodellen.** De prijspagina's van Google en OpenAI waren vanuit de cloud niet te openen. Hun prijzen staan als
  niet bevestigd in `pricing@0.2` (bij OpenAI ontbreekt de prijs per beeld). Zonder bevestigde prijs is een plafond van
  een mens nodig.
- **De repository op GitHub is openbaar**, met alle teksten uit Notion erin. Standaard V2 deel 11 noemt het al: de
  eigenaar zet hem op privé. Controleer daarna of Claude er nog bij kan.

### B7. Wat de eigenaar nog moet doen of geven

Zie ook "Nog nodig van de eigenaar" in het logboek:
- sleutels: alleen via omgevingsvariabelen of `.env`, nooit in de code en nooit in het gesprek;
- een goedgekeurd budget;
- de zes nieuwste Noah-platen zonder tekst (voor de masters VIS-S02, VIS-S03 en VIS-L02) en de goedgekeurde kamerplaten;
- een oordeel over de testverhalen: Lucas hardop lezen, en Noah 5 tot en met 8;
- bevestiging van de maten van de drukker;
- goedkeuring van de voorlopige standaarden en drempels, en van de keuzes van de lead in ontwerp §18.17;
- controle van prijzen en voorwaarden vóór de eerste betaalde aanroep.

### B8. Wat in deze map staat

| Pad | Wat |
|---|---|
| `LEESMIJ.md` | deze overdracht |
| `rondes/r5a/` | de opdrachten van ronde 5a (gebouwd), met de wijzigingen die de lead bij het samenvoegen deed |
| `rondes/r5/`, `r6/`, `r7/` | alles voor de komende rondes; in `r5/half-werk/` het ongecontroleerde halve werk |
| `rondes/r8/` | pakketkaart van de laatste ronde |
| `kleine-punten.json` | kleine bevindingen van de controles, meestal met eigenaar |
| `workflows/pakket.js`, `pakket-tweedelig.js`, `integratie.js` | de workflows. Paden komen uit de argumenten: `scratch` (= `<WERKMAP>`), `main_tree` (= `<REPO>`) en `venv_python`. Zonder `scratch` of `main_tree` stoppen ze meteen. |
| `workflows/voorbeelden/docs-controle-ronde-4.js` | voorbeeld van een onafhankelijke documentatiecontrole |
| `workflows/droogloop.js` | proefdraaien van een workflowscript met nep-agents (Node) |
| `hulp/maak_werkkopie.sh` | werkkopie met eigen `.venv`, eventueel met het halve werk erin |

In oudere tekstbestanden staan `<WERKMAP>/impl/...` (hulpbestanden van een eerdere sessie, niet bewaard) en
`<WERKMAP>/wt/<naam>/...` (een oude werkkopie: lees dat als hetzelfde pad in de repository). Een proef uit zo'n punt bouw
je na uit de beschrijving. Op Windows scheidt `PYTHONPATH` paden met `;`, niet met `:`; zet de waarde in Git Bash tussen
aanhalingstekens (`PYTHONPATH='src;tests'`).
