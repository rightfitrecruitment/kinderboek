# Verder bouwen op de pc van de eigenaar (VS Code)

Stand: 25-12-2026. Tot nu toe is het systeem gebouwd in een cloudsessie van Claude Code. Op verzoek van de eigenaar
gaat de bouw nu verder met Claude Code in VS Code op de eigen pc. Deze map is de overdracht. Er zit geen
productcode in: de software gebruikt niets uit `bouw/`.

**Bijgewerkt op 26-12-2026.** De eigenaar keurde `docs/STANDAARD-V2.md` goed. Daarom komt er eerst een **ronde 5a**: die
standaard verwerken. De startopdracht hieronder is vernieuwd; gebruik de oude niet meer.

**Tussenstand van 26-12-2026, 's avonds (cloudsessie).** Ronde 5a wordt nu gebouwd, in de cloud. Is deze sessie gestopt?
Dan staat alles hier:

- `wt/r5a-std`: pakket V2-STD, onafhankelijk goedgekeurd, nog niet samengevoegd.
- `wt/r5a-kern-tussenstand`, `wt/r5a-beeld-tussenstand` en `wt/r5a-opm-tussenstand`: reservekopieën van V2-KERN, V2-BEELD en
  V2-OPM. **Niet gecontroleerd**: eerst laten controleren (`bouw/rondes/r5a/attacks-<ID>.txt`), dan pas samenvoegen. Staat er
  op `wt/r5a-kern` (enzovoort) een nieuwere commit, dan gaat die voor: die is goedgekeurd.
- `bouw/rondes/r5a/integratie.txt`: hoe de vier worden samengevoegd, met de wijzigingen van de hoofdsessie.
- `wt/hoofdsessie-tussenstand`, map `bouw/tijdelijk/`: scripts en teksten van de hoofdsessie, onder andere voor de documentatie na
  ronde 5a (`docs-5a/`).
- De opdrachten voor ronde 5 tot en met 8 staan klaar in `bouw/rondes/r5` tot en met `r8`.

- **Deel A** is voor de eigenaar: de pc klaarzetten, in gewone taal.
- **Deel B** is voor Claude Code op de pc: waar de bouw staat, de vaste werkwijze, en hoe ronde 5 tot en met 8 verder
  gaan.

---

## Deel A — Voor de eigenaar: de pc klaarzetten

Installeer eerst deze vier dingen (eenmalig):

1. **VS Code**, versie 1.94 of nieuwer (code.visualstudio.com).
2. **Git for Windows** (git-scm.com). VS Code heeft het nodig om het project op te halen. Claude Code gebruikt dan
   ook "Git Bash" voor zijn opdrachten.
3. **Python 3.13** (python.org). Kies een versie die met 3.13 begint, ook als de site een nieuwere aanbiedt: daarmee
   is alles getest. Zet bij het installeren het vinkje **"Add python.exe to PATH"** aan.
4. De extensie **Claude Code** van Anthropic.
   - Klik in VS Code links op *Extensions* (de vier blokjes), zoek "Claude Code" en klik op *Install*.
   - Open het Claude-paneel: klik onderaan in de statusbalk op **Claude Code**. Log in met **Claude.ai
     subscription**. Dat is je eigen abonnement.

Haal daarna het project op:

5. Druk in VS Code op `Ctrl+Shift+P`, typ **Git: Clone** en kies **Clone from GitHub**. Log in bij GitHub.
   - Kies `rightfitrecruitment/kinderboek`.
   - Kies als map een kort pad, bijvoorbeeld `C:\kb` (maak die map zo nodig eerst aan). Lange paden geven op Windows
     soms problemen.
   - Klik op **Open**.
   - Vraagt VS Code of je de makers van de bestanden vertrouwt, kies dan **Yes, I trust the authors**: het is je
     eigen project.

Laat Claude daarna bouwen:

6. Kies in het Claude-paneel, onderaan bij het invoerveld, de modus **Auto**. Dan vraagt Claude niet bij elke stap om
   toestemming.
   - Anthropic zegt hierover: "Auto mode reduces permission prompts but does not guarantee safety".
   - De vaste regels van dit project verbieden echte betalingen, bestellingen en drukorders, en betaalde aanroepen
     zonder een budget dat jij vooraf hebt goedgekeurd.
7. Zet in de modelkiezer **Ultracode** aan. Zie je die schakelaar niet? Typ dan `/config` en zet *Dynamic workflows*
   aan.
   - Met Ultracode plant Claude voor elke grote taak een workflow met veel agents. Dat gaat sneller door je
     gebruikslimiet heen (zie hieronder).
8. Plak de startopdracht hieronder in het invoerveld en verstuur.
9. Laat de pc aan staan en zet de slaapstand uit zolang Claude bouwt. Het werk gebeurt nu op je pc, niet meer in de
   cloud.

**Startopdracht** (kopieer letterlijk):

```text
Haal eerst de nieuwste versie van deze branch op. Lees daarna CLAUDE.md, docs/START-HIER.md, docs/STANDAARD-V2.md en bouw/LEESMIJ.md helemaal. Standaard V2 gaat vóór op oudere documenten waar ze verschillen.

Werk volgens deel B van bouw/LEESMIJ.md, in deze volgorde:
1. B2: zet deze pc klaar en draai alle tests.
2. Ronde 5a: verwerk Standaard V2 (deel 12 van dat document).
3. Ronde 5 en ronde 6.
4. Haal daarna de echte koppelingen (SV2) naar voren en maak één echt testboek: Noah. Doe dat pas als ik een budget heb goedgekeurd.
5. De rest van ronde 7, en ronde 8.

Houd de vaste werkwijze aan: bouwen, onafhankelijk laten controleren, pas dan samenvoegen. Commit en push zoals deel B dat voorschrijft. Vraag mij alleen iets als je sleutels, bestanden, geld of een productbeslissing van mij nodig hebt, of als het werk anders niet verder kan.
```

Goed om te weten:

- **Op de pc heb je dezelfde limiet.** De cloud, de desktop-app, VS Code en de gewone chat delen dezelfde
  gebruikslimieten (bronnen: code.claude.com/docs/en/claude-code-on-the-web en
  support.claude.com/en/articles/11145838). Met Ultracode en workflows ben je er sneller doorheen
  (code.claude.com/docs/en/workflows).
  - Is de limiet op, dan stopt Claude of wacht hij tot de reset. Gaat hij daarna niet vanzelf verder, typ dan
    "ga door".
- **Hetzelfde account, een eigen gesprek.** Het nieuwe gesprek in VS Code kent het oude cloudgesprek niet, en dat
  hoeft ook niet: alles wat nodig is, staat in de repository.
  - Wil je het oude gesprek toch nalezen, dan vind je het in de sessielijst van de extensie onder het tabblad
    *Cloud*. Je krijgt dan een kopie; wijzigingen gaan niet terug.
- **Je hoeft niets te weten van Python of Git.** Claude zet de rest zelf klaar (deel B2).

---

## Deel B — Voor Claude Code op de pc

### B1. Waar de bouw staat (25-12-2026, aangevuld op 26-12-2026)

- **Standaard V2 (26-12-2026): goedgekeurd, nog niet gebouwd.** `docs/STANDAARD-V2.md` gaat vóór op CLAUDE.md, de opdracht,
  het ontwerp, de specificaties en `docs/notion/`. Er is alleen documentatie toegevoegd; `src/` en `tests/` zijn niet
  veranderd.

- **Branch en commits.** De branch is `claude/relaxed-bohr-f9c2vn` in `rightfitrecruitment/kinderboek`.
  - De laatste stand van de code is `588988c` (de documentatie na ronde 4).
  - Daarna kwamen alleen documenten:
    - `698c504`, uit een andere sessie (25-12-2026): alle Notion-pagina's letterlijk in `docs/notion/`, met het
      beginpunt `docs/START-HIER.md`;
    - deze overdracht: de map `bouw/`, twee regels in `.gitattributes` (de patches ongewijzigd, shellscripts altijd met
      LF) en verwijzingen in CLAUDE.md, README.md, `docs/START-HIER.md` en het logboek.
  - `src/` en `tests/` zijn gelijk aan `588988c`.
- **Ronde 1 tot en met 4: klaar.** Gebouwd, onafhankelijk gecontroleerd en samengevoegd (README "Voortgang",
  `docs/IMPLEMENTATIELOGBOEK.md`). Gemeten op Linux bij de integratie van ronde 4:
  - 1435 tests geslaagd;
  - de geparkeerde stresstests (`tests/adversarial`): 284 geslaagd, 80 verwacht-falend, 0 mislukt.
- **Ronde 5: begonnen, niet af.** Het gaat om EF, E-IN, E-STORY1, E-VQA, E-VIS1 en O1.
  - Er is niets gecontroleerd en niets samengevoegd.
  - Het halve werk staat als patch per pakket in `bouw/rondes/r5/half-werk/`, met een lijst in `STATUS.md`. Het is
    ongecontroleerd en geldt als eerste ruwe versie, niet als goedgekeurd werk.
- **Ronde 6 tot en met 8: niet begonnen.** De pakketkaarten staan in `bouw/rondes/r6`, `r7` en `r8`.

### B2. Eerst: deze pc klaarzetten en nameten

1. Controleer de branch met `git branch --show-current`. Wissel zo nodig met
   `git checkout claude/relaxed-bohr-f9c2vn`.
2. Maak de omgeving en installeer:
   - `python -m venv .venv` (op Windows eventueel `py -3.13 -m venv .venv`);
   - activeer de omgeving: Git Bash `source .venv/Scripts/activate`, PowerShell `.venv\Scripts\Activate.ps1`,
     Mac/Linux `source .venv/bin/activate`. Weigert PowerShell dat ("running scripts is disabled"), zet dan eenmalig
     `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, of roep `.venv\Scripts\python.exe` direct aan zonder te
     activeren;
   - installeer met `pip install -e ".[dev]"`.
3. Draai `python -m pytest` (verwacht: 1435 geslaagd) en `python -m pytest tests/adversarial` (verwacht: 284
   geslaagd, 80 verwacht-falend).
   - Dit is de **eerste meting op Windows**. `.gitattributes` houdt de standaarden, testprofielen en migraties byte
     voor byte gelijk (altijd LF), maar op Windows is dat nog nooit nagemeten.
   - Falen er tests die op Linux slaagden? Zoek dan eerst uit of het aan het platform ligt (regeleinden,
     bestandsrechten, paden, tijdzone). Los dat op als klein eigen pakket, met onafhankelijke controle, voordat je
     verder bouwt.
   - Leg de meting vast in het logboek.
4. Kijk of `python -m kinderboek.demo_book` en het Lab (`streamlit run app.py`) werken. De gegevens komen in
   `data/`, dat niet in git staat.
5. Kies een **werkmap buiten de repository** voor werkkopieën en kladbestanden.
   - Neem een kort pad met schuine strepen naar rechts, bijvoorbeeld `C:/kb/werk`. In de scripts heet die
     `<WERKMAP>`.
   - De hoofdmap van de repository heet `<REPO>`, bijvoorbeeld `C:/kb/kinderboek`.

### B3. De vaste werkwijze (bindend)

**Bronnen:**
- CLAUDE.md;
- `docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md`, met onderaan de aanvullende randvoorwaarden van de eigenaar;
- `docs/ONTWERP-PRODUCTIE-ENGINE.md` §9: werkwijze, rondes, merge-volgorde, eigenaars van gedeelde bestanden en de
  controle aan het einde van een ronde.

**Per ronde:**

1. **Aanwijzingen schrijven.** Dit doet de lead, de hoofdsessie. Per ronde zijn er drie soorten bestanden:
   - `stand.txt`: waar de bouw staat;
   - per pakket `extra-<ID>.txt`, met punten voor alle pakketten en punten voor dit pakket: overdrachten uit de
     vorige ronde, de kleine punten uit `bouw/kleine-punten.json` die erbij horen, en open twijfels;
   - per pakket `attacks-<ID>.txt`: wat de controleur in het bijzonder moet aanvallen.
   - Voor ronde 5 bestaan deze bestanden al.
2. **Werkkopie per pakket.** `bash bouw/hulp/maak_werkkopie.sh <WERKMAP> <naam> wt/<naam> <BASIS> [patch]` maakt een
   git-worktree met een eigen `.venv`.
3. **Bouwen en controleren**, per pakket met `bouw/workflows/pakket.js`. Voor een groot pakket in twee
   controledelen is er `pakket-tweedelig.js`.
   - Een bouwer schrijft de code en commit nooit.
   - Een andere agent controleert onafhankelijk: tegen de kaart, de signaturen van §4 en de aanwijzingen, met de
     volledige suite in de werkkopie. Alleen die controleur commit op de pakkettak.
   - Bij een blokkerende of grote bevinding volgen hoogstens twee herstelrondes, elk met een nieuwe controle.
4. **Integreren.** Merge de pakketten één voor één in de volgorde van §9.2 (`bouw/workflows/integratie.js`) en draai
   na elke merge de volledige suite. Rood betekent stoppen en eerst op de tak herstellen.
5. **Samenhang.** Een onafhankelijke controleur toetst de contracten tussen de modules met echte
   producer→consumer-proeven. Daarna speelt hij de mockproductie van §9.5 voor die ronde na.
6. **Documentatie.**
   - De lead werkt bij: README "Voortgang", de stand in CLAUDE.md, het logboek en de noot bij §15 van het ontwerp.
   - Een onafhankelijke controleur legt elke bewering na en commit. Voorbeeld:
     `bouw/workflows/voorbeelden/docs-controle-ronde-4.js`.
   - Daarna pushen naar `claude/relaxed-bohr-f9c2vn`.

**Altijd:**

- **Geen geld, geen echte acties.** Geen betaalde aanroepen, bestellingen, betalingen, deployments of drukorders.
  Gebruik alleen nagebootste diensten, totdat de eigenaar sleutels en een budget geeft.
- **Bewijslabels.** Gebruik steeds *aantoonbaar werkend*, *gesimuleerd* en *nog onbewezen productkwaliteit*.
  Presenteer een mock nooit als echte AI.
- **Ander model.** Val alleen terug op een ander model bij technische onbeschikbaarheid. Een weigering om
  veiligheids- of privacyredenen gaat naar een mens.
  - Zet elke modelwissel in het logboek, in de tabel "Modelwissels tijdens het bouwen".
  - Noem daar de bouwmodellen "model A/B/C"; de echte namen horen niet in de repository.
- **Commits.** Geen modelnamen van de bouwsessie in commits, code of documenten. Schrijf commitberichten in het
  Nederlands, met de attributieregels die je eigen sessie voorschrijft.
- **Gegevens.** Gebruik alleen fictieve gegevens en geen echte namen. De eigenaar heet "de eigenaar".
- **Vragen.** Vraag de eigenaar pas iets als al het zelfstandige werk af is (B7).

### B4. Ronde 5 hervatten

**Eerst ronde 5a: Standaard V2 verwerken.** Lees `docs/STANDAARD-V2.md` helemaal en volg deel 12:

1. Maak zelf de pakketten en aanwijzingen voor ronde 5a: standaarden en testgezinnen, opmaak, vaste kamers. De
   werkwijze van B3 geldt ook hier.
2. Werk het ontwerp bij waar Standaard V2 afwijkt (ook de signaturen van §4, want `tests/test_interfaces.py` leest die).
3. Zet de V2-punten in `extra-<ID>.txt` van elk pakket van ronde 5, en later in de aanwijzingen van ronde 6 en 7. Regels
   die daar nog 1.1, EB Garamond, één lettergrootte, VIS-S01 of VIS-L01 noemen, vervallen of worden aangepast.
4. Het halve werk van ronde 5 is gemaakt voor de oude standaard. De bouwer toetst het opnieuw.
5. De commit waarmee ronde 5a eindigt, is daarna de `<BASIS>` voor de werkkopieën van ronde 5.

Ga daarna verder met ronde 5:

De pakketten zijn EF, E-IN, E-STORY1, E-VQA, E-VIS1 en O1, en ze worden in die volgorde samengevoegd. Alles staat
klaar in `bouw/rondes/r5/`:

| Bestand | Inhoud |
|---|---|
| `<ID>.json` | pakketkaart: bestanden, te lezen paragrafen, wat het oplevert, acceptatietests |
| `extra-<ID>.txt` | bindende aanwijzingen van de lead; punt P gaat over het halve werk |
| `attacks-<ID>.txt` | extra aanvallen voor de controleur |
| `stand.txt` | waar de bouw staat na ronde 4 |
| `launch-<ID>.json` | de argumenten voor de workflow |
| `half-werk/<ID>.patch`, `half-werk/STATUS.md` | het ongecontroleerde halve werk |

In `launch-<ID>.json` vul je `<WERKMAP>`, `<REPO>` en `<BASIS>` in. `venv_python` is `.venv/Scripts/python.exe` op
Windows en `.venv/bin/python` op Mac of Linux.

Wat is `<BASIS>`? Dat is de commit waarmee ronde 5a eindigt: dan de HEAD van de branch. De patches zijn gemaakt ten
opzichte van `588988c` en raken alleen `src/` en `tests/`. Ronde 5a verandert daar ook bestanden. Past een patch daarna
niet meer schoon, dan neemt de bouwer het bruikbare deel met de hand over.

1. **Werkkopieën maken.** Maak per pakket een werkkopie met het halve werk erin, bijvoorbeeld
   `bash bouw/hulp/maak_werkkopie.sh C:/kb/werk r5-ef wt/r5-ef HEAD bouw/rondes/r5/half-werk/EF.patch`. Het
   halve werk blijft ongecommit; de bouwer leest het eerst (punt P).
2. **Proefdraaien (optioneel, alleen met Node).** `node bouw/workflows/droogloop.js bouw/workflows/pakket.js
   <args.json>` draait het script met nep-agents en meldt verdachte prompts. De prompts komen in de tijdelijke map
   van het systeem.
3. **Workflows starten.** Start per pakket de workflow met het Workflow-gereedschap: `scriptPath`
   `<REPO>/bouw/workflows/pakket.js` en de argumenten uit `launch-<ID>.json`. Voor O1 gebruik je
   `pakket-tweedelig.js`, met de `parts` uit zijn `launch-O1.json`.
   - In de cloud (4 processors) liepen er zes tegelijk. Begin op de pc gerust met twee.
   - Stopt een workflow op de gebruikslimiet, start hem na de reset in dezelfde sessie opnieuw met hetzelfde script
     en dezelfde argumenten. Afgemaakte agents geven dan meestal hun opgeslagen resultaat terug (bron:
     code.claude.com/docs/en/workflows, "Resume a run").
   - Zonder workflows kan hetzelfde met subagents: bouwer, dan een onafhankelijke controleur, dan hoogstens twee
     herstelrondes. De controleur commit.
4. **Integreren** met `bouw/workflows/integratie.js`. De argumenten:
   - `round: "5"`;
   - `branches` in de volgorde hierboven, met per tak een korte noot;
   - `reports`: wat bouwers en controleurs meldden;
   - `stand`.

   Vervang daarbij de nepdelen met "INTEGRATIE (ronde 5, …)" in `tests/test_production.py`,
   `tests/test_production_recovery.py` en `tests/test_backend_files.py` door de echte modules (punt 6 in
   `extra-EF.txt` en in `extra-O1.txt`).
5. **Samenhang en mockproductie** volgens §9.5 voor ronde 5:
   - `submit_questionnaire` (Sophie `confirmed`, mock) plus `run_job`: `intake_validate` en `personalization` slagen,
     daarna `blocked` met `internal_error` "stap nog niet gebouwd" bij `story_brief`;
   - de zes `original`-profielen geven `needs_input` met de vragen van §7.5;
   - `compile_for_scene` werkt op het voorbeeldboek.
6. **Documentatie en push.** Zet in het logboek ook de verhuizing naar de pc en de eerste meting op Windows. Laat de
   documentatie onafhankelijk controleren en push daarna.

### B5. Ronde 6, 7 en 8

**Pakketkaarten:**
- ronde 6 in `bouw/rondes/r6`: E-BRIEF, E-STORY2, E-REF, E-ART, E-BOOK, E-FB;
- ronde 7 in `r7`: SV2, LAB, T14;
- ronde 8 in `r8`: DOC.

**Zo begin je een ronde:**
- Schrijf eerst de aanwijzingen (B3 stap 1). Gebruik daarvoor wat de vorige ronde opleverde,
  `bouw/kleine-punten.json` en de open twijfels (B6).
- Maak de werkkopieën vanaf de documentatiecommit van de vorige ronde.

**De controle aan het einde** is de mockproductie van §9.5 (*gesimuleerd*: die toont dat de delen samenwerken, niet
dat het boek goed is):
- **ronde 6:** Sophie komt tot `awaiting_human_review`. Daarna feedback en een nieuwe ronde; goedkeuring levert
  `completed` op, met `released`.
- **ronde 7:** `python -m kinderboek.demo_production`, alle scenario's van §9.6, en het Lab in een browser.
- **ronde 8:** `test_docs.py`, en elk commando uit de README.

Na ronde 8 volgt het eindrapport volgens §16 van de opdracht.

**Nog in te plannen.** Dit wordt een eigen pakket, zonder overlap met een ronde, uiterlijk vóór ronde 8: de
kernachterstand met de volgende migratie (0007).
- Daarin komen de regel tegen een kopie van een afgekeurd beeld (`images.rejected_file_problem`) en EXP-F4, nu ook
  in de database.
- Daarnaast de punten in `kleine-punten.json` met als eigenaar "nieuwe migratie na S0" of "core-backlog".
- Een nieuwe migratie is altijd een besluit van de lead (§9.1).

### B6. Open punten die meegaan

- **`bouw/kleine-punten.json`.** De kleine bevindingen van de controles van ronde 1 tot en met 4: 104 punten.
  SR4-m2 van de samenhangcontrole van ronde 4 staat niet in dit bestand maar in `extra-O1.txt` (punt 9).
  - Bij 82 punten staat de eigenaar (`owner`), bij 73 de toestand na de controle (`state_after_gate`). Bij de andere
    punten (vooral uit de controles van ronde 1) staat dat er niet bij: ga in de code en het logboek na of ze al
    zijn opgelost.
  - Niet alles is nog open: ga per ronde na welke punten bij de pakketten van die ronde horen.
- **Twijfels uit de documentatiecontrole na ronde 4:**
  - De goedkeuringspoort verschilt per laag. De engine vraagt voor `final` altijd een geldige goedkeuring; de kern
    pas na de eerste beoordeling.
  - Het browserbewijs voor "Beoordeling vastleggen" en "Boek vrijgeven" komt alleen uit tijdstempels.
  - De prijzen van Anthropic zijn alleen met spec 04 vergeleken.
  - De tabel met beeldmaten in de README en oudere zinnen over "met de hand in een browser" zijn niet opnieuw
    nagelopen.
  - `Standard.data` is in het geheugen nog te wijzigen.
  - De tests van C1 duren ongeveer 15 seconden langer.
- **Beeldmodel.** Vanuit de cloud was `ai.google.dev` niet bereikbaar. Prijzen, limieten en voorwaarden van het
  beeldmodel zijn dus nog niet geverifieerd. De invoerprijs van het beeldmodel ontbreekt nog.

### B7. Pas aan het einde aan de eigenaar vragen

Zie ook "Nog nodig van de eigenaar" in het logboek:
- sleutels: alleen via omgevingsvariabelen of `.env`, nooit in de code en nooit in het gesprek;
- een goedgekeurd budget;
- de zes nieuwste Noah-platen zonder tekst (de nieuwe masters VIS-S02 en VIS-L02) en de goedgekeurde kamerplaten;
- de oude masterbestanden VIS-S01 en VIS-L01 zijn voor Standaard V2 niet meer nodig;
- bevestiging van de maten van de drukker;
- goedkeuring van de voorlopige standaarden en drempels;
- controle van prijzen en voorwaarden;
- de drie bewuste keuzes die nu met tests vastliggen.

### B8. Wat in deze map staat

| Pad | Wat |
|---|---|
| `LEESMIJ.md` | deze overdracht |
| `rondes/r5/` | alles voor ronde 5, ook het halve werk (`half-werk/`) |
| `rondes/r6/`, `r7/`, `r8/` | pakketkaarten van de latere rondes (uit de eindcontrole van het ontwerp) |
| `kleine-punten.json` | kleine bevindingen van de controles van ronde 1 tot en met 4, meestal met eigenaar |
| `workflows/pakket.js`, `pakket-tweedelig.js`, `integratie.js` | de workflows van ronde 3 tot en met 5. Paden komen uit de argumenten: `scratch` (= `<WERKMAP>`), `main_tree` (= `<REPO>`) en `venv_python`. Zonder `scratch` of `main_tree` stoppen ze meteen. |
| `workflows/voorbeelden/docs-controle-ronde-4.js` | voorbeeld van een onafhankelijke documentatiecontrole |
| `workflows/droogloop.js` | proefdraaien van een workflowscript met nep-agents (Node) |
| `hulp/maak_werkkopie.sh` | werkkopie met eigen `.venv`, eventueel met het halve werk erin |

In de tekstbestanden staan `<WERKMAP>` en `<REPO>` waar de cloudsessie eigen paden had. In `kleine-punten.json` staat
soms nog `.venv/bin/python`: op Windows is dat `.venv/Scripts/python.exe`. Daar verwijst `<WERKMAP>/impl/...` naar
hulpbestanden van de cloudsessie (niet meegekomen), en `<WERKMAP>/wt/<naam>/...` naar een oude werkkopie: lees dat
als hetzelfde pad in de repository. Een proef uit zo'n punt bouw je na uit de beschrijving. Op Windows scheidt
`PYTHONPATH` paden met `;`, niet met `:`. Zet de waarde in Git Bash tussen aanhalingstekens
(`PYTHONPATH='src;tests'`): anders leest bash de `;` als het einde van de opdracht.
