# Kinderboek – werkafspraken voor Claude

Commercieel productiesysteem voor hoogwaardige, volledig gepersonaliseerde kinderboeken.
Doel van deze fase: een werkend MVP waarmee boeken geproduceerd, beoordeeld en verbeterd kunnen worden.
De eigenaar leert tijdens het bouwen: leg belangrijke beslissingen kort en begrijpelijk uit.

**Begin elke sessie bij `docs/START-HIER.md`**: de leesvolgorde, de stand van zaken en wat er van A tot Z moet
gebeuren. Alle projectdocumentatie uit Notion staat letterlijk in `docs/notion/` (export van 25-12-2026); Notion is
niet meer nodig.

**Standaard V2 gaat vóór.** Sinds 26-12-2026 is `docs/STANDAARD-V2.md` de leidende standaard voor stijl, vaste kamers,
vragenlijst, verhaal en controles, goedgekeurd door de eigenaar. Zegt dit bestand, de opdracht, het ontwerp of een
specificatie iets anders, dan geldt Standaard V2; deel 12 noemt de oude regels die vervallen. Er is nog niets van
gebouwd: de regels hieronder beschrijven de code zoals die nu is, en veranderen pas mee in ronde 5a. De vaste grenzen
(budget, verzonnen gegevens, sleutels, geen echte bestellingen) veranderen niet.

## Centrale architectuur

Het systeem bestaat uit vijf samenhangende onderdelen. Alleen wat **nu** bestaat is gebouwd. Van het ontwerp
(`docs/ONTWERP-PRODUCTIE-ENGINE.md`) zijn ronde 3 (schema 0006) en ronde 4 gebouwd (kernservices, stapcontext,
nagebootste diensten, standaarden, opmaak deel 2); ronde 5-8 is gepland, niet gebouwd: beschrijf dat nooit als bestaand.
Er is nog geen uitvoerder (runner) en geen enkele stap: `pipeline.resolve` geeft voor elke stap `None`.

**Verder bouwen:** sinds 25-12-2026 gaat de bouw (ronde 5-8) verder met Claude Code op de pc van de eigenaar (VS Code).
Lees voordat je verder bouwt `bouw/LEESMIJ.md`: waar de bouw staat, de vaste werkwijze, en het ongecontroleerde halve
werk van ronde 5. Eerst komt ronde 5a: Standaard V2 verwerken.

| # | Onderdeel | Status | Plek in de code |
|---|-----------|--------|-----------------|
| 1 | Interface: intern Production Lab (later ook webshop) | Lab bestaat | `src/kinderboek/lab/` |
| 2 | Orchestrator: aansturing van productieprocessen | alleen de stappenlijst (`pipeline.py`); geen runner | `src/kinderboek/orchestrator/` |
| 3 | Production Engine: personalisatie, verhaal, storyboard, generatie, QC, opmaak, PDF | opmaak (ook Master), PDF, drie soorten uitvoer, stapcontext, standaarden; nog geen stappen | `src/kinderboek/engine/` |
| 4 | Centrale gegevensopslag: versieerbare Story Bible per project | bestaat (bewaking, exportpoort, back-up; services voor producties, intake, referenties, QA, documenten) | `src/kinderboek/core/` |
| 5 | Externe diensten: taalmodellen, beeldmodellen, betalingen, print-on-demand | alleen mocks (plus prijsberekening en netwerkslot); geen echte koppeling | `src/kinderboek/services/` |

**Harde regel:** elke interface gebruikt dezelfde backend (`kinderboek.core.Backend`) en dezelfde
engine (`kinderboek.engine`). Het Production Lab mag nooit een eigen opslag of eigen productielogica krijgen.
De engine heeft geen eigen opslag en geen eigen interface: lezen en vastleggen gaat via `Backend`.

```
Production Lab (Streamlit)            latere webshop / orchestrator
        |          \                       /          |
        |           v                     v           |
        |     kinderboek.engine  (opmaak, controle, PDF)
        |                    |                        |
        v                    v                        v
             kinderboek.core.Backend   <- enige toegang tot data
                  |            |
        SQLite (data/kinderboek.db)   bestanden (data/files/<sha256>[.pdf])
```

## Ontwikkelprincipes

- Modulariteit zonder onnodige complexiteit; modulaire monoliet.
- Gewone code waar voorspelbaarheid telt, AI waar interpretatie en creativiteit nodig zijn.
- Bewaar eerdere versies, mislukte generaties en menselijke feedback. Niets wordt echt verwijderd.
- Scheid experimentele configuraties van goedgekeurde productieconfiguraties.
- Ontwerp met oog op uitbreiding, maar bouw toekomstige functionaliteit nog niet.
- Uitsluitend fictieve klantgegevens.
- API-sleutels nooit in de broncode: alleen via omgevingsvariabelen / `.env` (staat in `.gitignore`).
- Betaalde aanroepen staan standaard uit: geen betaalde aanroep zonder vooraf goedgekeurd budget. Nooit echte
  bestellingen, betalingen, deployments of drukorders.
- Terugvallen op een ander model alleen bij technische onbeschikbaarheid of een tijdelijk API-probleem, nooit om een
  veiligheids- of privacyweigering te omzeilen (die gaat naar een mens). Leg elke modelwissel vast, met aanleiding en
  exacte modelversie. Beide regels zijn bindend (`docs/OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md`).
- Benoem steeds apart: *aantoonbaar werkend*, *gesimuleerd* (mock, proefbeeld) en *nog onbewezen productkwaliteit*.
  Presenteer mockfunctionaliteit nooit als werkende AI-integratie. Voorbeelddata is herkenbaar als voorbeeld.

## Projectstructuur

```
app.py                         startpunt: streamlit run app.py
src/kinderboek/
  config.py                    waar staat de datamap (KINDERBOEK_DATA_DIR)
  demo.py                      fictief voorbeeldproject, onaf (gebruikt alleen de publieke core-API)
  demo_book.py                 fictief voorbeeldboek dat compleet is: 12 scènes, 24 pagina's, omslag (oudere indelingen)
  profiles/                    zes fictieve testprofielen (data/*.json: origineel + bevestigde aanvullingen)
  core/                        DE BACKEND - importeert nooit streamlit, de engine, ReportLab of pypdf
    backend.py                 Backend: bundelt alle services; check_integrity, volledige back-up en terugzetten
    db.py                      verbindingen (foreign_keys en recursive_triggers aan), transacties, migratie-runner
    migrations/NNNN_*.sql      het databaseschema (alleen toevoegen, nooit wijzigen): 0001 basis, 0002 opmaak/drukmaten/
                               exports, 0003 bewaking + projectgrens, 0004 statusregels + slot, 0005 exportpogingen,
                               0006 productie-engine (14 tabellen, begintoestand, NULL-bewaking; deel 10 op ronde 1)
    _shared.py                 gedeelde regels: record_event, require_editable (het slot), record_file_repair
    canonical.py               canonical_json en sha256 van JSON: één vaste schrijfwijze voor hashes (ontwerp §4.1)
    filestore.py               afbeeldingen en PDF-exports op schijf, inhoud-geadresseerd (sha256)
    taxonomy.py                woordenlijsten: onderdelen + velden, statussen + overgangen, QC-categorieen, opmaak
    models.py                  onveranderlijke dataclasses die de services teruggeven
    projects.py bible.py scenes.py prompts.py images.py reviews.py snapshots.py   de services
    books.py                   opmaak per boek (versies), maten van de drukker (versies), exportpoort en exports,
                               beoordeling van het boek (record_review, valid_approval)
    production.py              producties: instellingen (versies), budget, stappen, uitvoeringen, lease, herstel
    intake.py references.py qa.py artifacts.py   inzendingen, merkmasters + referenties, QA-uitkomsten, documenten
    diffing.py                 versies als tekst + verschillen
    errors.py                  KinderboekError, NotFoundError, ValidationError (NL-boodschappen)
  engine/                      DE PRODUCTION ENGINE (nu: opmaak, PDF, stapcontext, standaarden) - importeert nooit streamlit
    book.py                    de ingang: build_plan, render_*, export_output, output_blockers, export_final; ENGINE_VERSION
    printspec.py               aanleverspecificatie van de drukker: geverifieerd / uit de portal (bevestigen) / eigen keuze
    layout.py                  paginering en plaatsing in millimeters; typografie, master_layout, propose_font_size
    typeset.py                 regels afbreken en tekstblokken plaatsen
    imaging.py                 bijsnijden, naar sRGB, verkleinen (nooit vergroten); measure_text_zones (meet alleen)
    context.py                 StepContext, JobConfig, de GatewayError-klassen (ontwerp §4.6)
    standards/                 standaarden met vaste inhoudshash (data/*.json, alle provisional); check_intake_shape
    checks.py                  de controle voor het drukken: blokkerende fouten en waarschuwingen
    pdf.py                     pagina's tekenen als PDF en het resultaat nameten
    preview.py                 PDF-pagina's als plaatjes naast elkaar leggen
    fonts.py + fonts/          Andika en EB Garamond, elk met licentie (SIL OFL 1.1), altijd ingesloten in de PDF
  services/                    EXTERNE DIENSTEN - alleen nagebootst (mock, painter, faults); base, types, pricing, settings, testing
  orchestrator/pipeline.py     PIPELINE (17 stappen; 20 knopen: per stap één per soort scope), dependencies_met, resolve (handler of None)
  lab/                         HET PRODUCTION LAB - alleen schermen, roept core en engine aan
    app.py                     menu, zijbalk, actief project
    nav.py                     wisselen van scherm; actief project in de URL
    ui.py                      gedeelde bouwstenen voor de schermen
    views/*.py                 een bestand per scherm, elk met render()
tests/                         pytest; elke test een eigen lege datamap; adversarial/ = geparkeerd, nagelopen
  engine_helpers.py            make_book, make_master_book (met PROEFBEELD), NOT_SQUARE, TEST_ACTOR, confirm_spec
  schema_rows.py               testrijen voor 0006 met gewone SQL, zonder logregel; statussen zoals de services dat gaan doen
  test_schema_production.py    elke trigger van 0006 met zijn eigen melding geraakt; CHECK's, overgangen, begintoestand
  step_helpers.py              make_context, finish_run, with_engine_errors: een stap testen zonder runner of gateway
  test_layers.py               wie mag wat importeren (ontwerp §1.2); test_interfaces.py: publieke signaturen (§4)
docs/                          OPDRACHT-* (de opdracht, bindend), ONTWERP-* (ronde 3-4 gebouwd, 5-8 gepland), IMPLEMENTATIELOGBOEK.md,
                               specs/ (01-03 afgeleid uit Notion; 04 externe diensten), audit-2026-12-18/,
                               START-HIER.md (begin hier), STANDAARD-V2.md (de leidende standaard, gaat vóór),
                               notion/ (letterlijke export van alle Notion-pagina's)
data/                          database + bestanden (niet in git); back-ups in data/backups/
bouw/                          overdracht naar de pc: LEESMIJ, pakketkaarten ronde 5-8, aanwijzingen, half werk ronde 5,
                               workflowscripts (geen productcode: de software gebruikt niets hieruit)
```

## Regels van het datamodel

- **Versies zijn onveranderlijk en alleen-toevoegen.** Opslaan = nieuwe versie; hoogste `version_no` is de huidige;
  herstellen = kopie van een oude versie toevoegen als nieuwe versie. Opslaan zonder wijziging maakt geen versie.
- **Statussen** volgen alleen `taxonomy.PROJECT_STATUS_TRANSITIONS`, `PROMPT_STATUS_TRANSITIONS` en
  `IMAGE_STATUS_TRANSITIONS`; service (`taxonomy.transition_problem`) en database (0004) weigeren de rest (wijzigen =
  nieuwe migratie). Afgerond -> in productie alleen via `projects.reopen(project_id, reason)`; gearchiveerd: status vast.
- **Prompts** zijn anders: versies bestaan naast elkaar; de `status` telt
  (`experimental` -> `approved` | `rejected`; een vervangen goedgekeurde versie wordt `superseded`).
  Hooguit een `approved` versie per prompt (unieke index in de database).
- **Beelden:** het bestand ligt vast (sha256). Gegenereerde beelden hebben herkomst
  (`scene_version_id`, `prompt_version_id`, `generator`, `generation_settings`) en een status
  (`candidate` | `selected` | `rejected`); hooguit een `selected` per scene. Afgekeurd komt pas terug als de laatste
  beoordeling `approved` is en van ná het afkeuren. Tot dan komt hetzelfde bestand (sha256) in dat project niet terug als
  gekozen beeld, omslag of nieuwe referentie (`images.rejected_file_problem`); een al gekozen kopie houdt de export tegen.
- **Beoordelingen** zijn onveranderlijk. Bij **fouten** ligt de bevinding vast; alleen de afhandeling wijzigt.
  Foutcategorieen = de categorieen van de toekomstige automatische vergelijkende analyse (`taxonomy.QC_CATEGORIES`).
- **Velden** van de Story Bible: vaste soort (`taxonomy.FIELD_TYPES`); `normalize_entity_data` weigert wat niet past,
  zonder om te zetten. `child_age`: heel getal 1-12 (`CHILD_AGE_MIN`, `CHILD_AGE_MAX`); getypt via `number_from_form`.
- **Slot:** afgerond (`taxonomy.LOCKED_PROJECT_STATUSES`) of gearchiveerd = de inhoud is alleen-lezen (Story Bible,
  scènes, prompts, beelden en de keuze daarvan, opmaak). Elke service die inhoud schrijft, roept in haar transactie
  `_shared.require_editable` aan; triggers `*_locked_*` (0004) weigeren het ook. Niet op slot: beoordelingen, fouten,
  snapshots, exports, logboek, drukmaten en de projectgegevens zelf.
- **Verwijderen bestaat niet:** alles heeft `is_archived`. Triggers in de database weigeren DELETE en het
  wijzigen van vastgelegde geschiedenis, ook als code de services omzeilt. Ook geweigerd (0003): `INSERT OR REPLACE`,
  `REPLACE INTO` en `UPDATE OR REPLACE` op geschiedenis, een id wijzigen (id's lopen alleen op), een rij naar een ander
  project verplaatsen en elke verwijzing naar iets van een ander project.
- **Nieuwe tabel met geschiedenis:** in haar migratie de bewaking als in 0005 deel 2: een regel in `id_watermarks`
  (eerst `id_watermarks_no_insert` weg, dan letterlijk terug), `<tabel>_no_replace`, `_id_ascending`, `_no_delete`; mag
  een rij veranderen: `_id_immutable` en `_project_immutable` (in 0006 zet `_identity_immutable` het project vast, met
  de andere vaste kolommen), anders `_no_update`; geen verwijzing buiten het project. `<tabel>_no_replace` weigert ook
  NULL in elke NOT NULL-kolom met een standaardwaarde (anders vult SQLite die pas ná de triggers in). Heeft ze
  statussen: een begintoestand bij het toevoegen (`<tabel>_initial_status`, `taxonomy.INITIAL_STATUSES`) en elke
  volgende status via een bewaakte wijziging; een overgangstrigger weigert ook NULL.
- **Elke schrijvende bewerking** = een transactie + een regel in `events` (logboek) via `record_event`. Namen van
  logregels veranderen nooit: triggers lezen `image.imported`, `image.status_changed` en `review.added`.
- **Een beschadigd of ontbrekend bestand** wordt alleen hersteld met precies dezelfde bytes (opnieuw importeren of
  exporteren), met een logregel `file.repaired` in elk project dat het gebruikt; een goed bestand wordt nooit overschreven.
- **Snapshots** leggen de hele Story Bible vast als een zelfstandig JSON-document met hash.
- **Opmaak van een boek** (`book_layout_versions`) volgt de versieregel: opslaan = nieuwe versie.
- **Maten van de drukker** (`print_spec_versions`) zijn versies per product. `is_confirmed` mag alleen
  een mens zetten, met naam (`actor`), met bronvermelding en met alle maten van de drukker erbij
  (`taxonomy.PRINT_SPEC_PRINTER_FIELDS`). Wat niet op een openbare pagina van de drukker staat (de maten
  uit de portal, `printspec.PORTAL_DIMENSIONS`) blokkeert de definitieve export tot een mens het heeft
  bevestigd. Verzin of "bevestig" zelf nooit maten.
- **Exports** (`book_exports`) zijn onveranderlijk: twee PDF-bestanden (sha256) plus een verantwoording
  (`manifest`) van waarmee het boek is gemaakt. Een nieuwe export vervangt nooit een oude. Een bestand
  uitleveren gaat via `backend.books.read_export`: die rekent de hash na.
- **Exportpoort:** alleen `books.begin_export(project_id, actor=naam, kind=...)`, dan `complete_export` (controleert zelf
  opnieuw; de inhoud van de pagina's meet alleen `engine/pdf.py`), `block_export` of `fail_export`, zoals
  `engine.export_output(backend, project_id, kind, is_mock=...)`; `record_export` weigert altijd. Soorten
  (`taxonomy.EXPORT_KINDS`): `review` (leesversie), `released`, `final` (= `engine.export_final`); wat elke soort
  tegenhoudt: `checks.blocks_output` (`REVIEW_BLOCKING`, `FINAL_ONLY`). `released` en `final` vragen
  `books.valid_approval(project_id, plan.fingerprint)`: alleen de nieuwste beoordeling telt, en `books.record_review`
  vraagt een review-PDF van precies die vingerafdruk. Mockinhoud: `is_mock=True` (MOCK-balk op elke pagina), nooit
  `final`. Elke poging blijft in `export_attempts` (ook `blocked`/`failed`, met redenen); de database weigert een export
  zonder open poging van hetzelfde project, soort en persoon (0005). Ook blokkerend: geen scène met verhaaltekst, en (niet
  bij `review`) wat `core.books.review_findings` blokkerend noemt voor een gedrukt beeld (ook het omslag).
- **Producties** (`core/production.py`): status alleen via `ProductionService` of de `*_in`-functies daar; de
  projectstatus volgt (`projects.apply_job_status`). Een runner schrijft binnen `db.fenced(Fence(run_id, owner))`;
  is zijn lease kwijt, dan `ConflictError` en is er niets opgeslagen. `acquire_lease` op een verlopen lease herstelt
  eerst, in dezelfde transactie (zoals `recover_interrupted`).
- **Intake, masters, QA, documenten:** `intake.receive`: identiteit = (`source`, `external_id`), `intake_version` telt de
  versies. Precies dezelfde inzending nog eens maakt niets nieuws; dezelfde versie met andere inhoud wordt geweigerd; een
  hogere versie komt bij hetzelfde project; gelijke inhoud met een ander nummer = apart project. Merkmasters VIS-S01 en
  VIS-L01 (`core/references.py`) geeft alleen een mens vrij; geef nooit een vervanger uit als VIS-S01 of VIS-L01. Een
  goedkeuring van de engine (`core/qa.py`) gaat nooit over een besluit van een mens heen. Een document
  (`core/artifacts.py`) met basis `simulated` of `model_judgement` (`taxonomy.EVIDENCE_BASES`) komt alleen uit een
  lopende uitvoering (`step_run_id`); `simulated` alleen met `is_mock`.
- **Back-up:** `backend.create_backup()` (database + elk bestand waar die naar verwijst, nagerekend, `manifest.json`;
  bewust geen logregel); `Backend.verify_backup(map)`; `Backend.restore_backup(map, nieuwe_map)` alleen naar een nieuwe,
  lege map, daarna `check_integrity()` (SQLite, schema = migraties, bestanden, projectgrenzen, resten van afgebroken werk).

## Codeafspraken

- Python >= 3.11. Identifiers Engels; commentaar, docstrings, foutmeldingen, UI en documentatie Nederlands.
- Sleutels in de database (`"character"`, `"approved"`) zijn Engels en veranderen nooit; labels staan in `taxonomy.py`.
- Alle SQL staat in `core/`. Schermen bevatten geen SQL en geen bedrijfsregels; de engine bevat geen SQL.
- De engine rekent in millimeters met de oorsprong linksboven (lettergroottes in punten); `engine/pdf.py` zet
  posities om naar het assenstelsel van de PDF (punten, oorsprong linksonder).
- Een nieuwe controle voor het drukken hoort in `engine/checks.py` (vooraf) of `engine/pdf.py` (nameten),
  niet in een scherm. Blokkerend = `ERROR`: de definitieve export gaat dan niet door.
- Tekst is in het boek altijd een aparte laag bovenop de illustratie; er wordt nooit tekst in een beeld gebakken.
- Typografie is opmaakgegeven met versies: `font_family` (`andika` | `eb_garamond`), `font_size`, `text_color`,
  `text_align`, `line_spacing`, `text_zone` (ook per scène). Ontbreekt er een, dan geldt `taxonomy.DEFAULT_BOOK_LAYOUT`
  (Andika, zwart, gecentreerd): oude boeken blijven gelijk. `save_layout` weigert een stille terugzetting daarvan.
- Master: `master_spread` = één beeld van 2:1 over twee pagina's (alleen bijsnijden, nooit vervormen of vergroten), tekst
  zonder vlak in het tekstvak (`taxonomy.MASTER_TEXT_ZONE`, procenten van de dubbele pagina). `engine.master_layout`:
  EB Garamond 20 pt, `#503C2C`, links uitgelijnd, regelafstand 1,4 (voorlopige werkstandaard van de eigenaar).
- Eén lettergrootte voor alle verhaaltekst van een boek; verhaaltekst wordt nooit automatisch verkleind. Te lange tekst
  = `ERROR` `text_overflow`; `engine.propose_font_size` stelt de grootste passende maat (18-22 pt) voor; een mens kiest.
- Nieuw lettertype alleen met een licentie die insluiten in drukwerk toestaat, ongewijzigd (zie `engine/fonts/README.md`).
- Alle tekst komt via `typeset.set_text` op de pagina. Die schoont eerst op (`print_text`: onzichtbare tekens,
  regeleinden, spaties, losse accenten); wat dan nog niet te drukken is, meldt `fonts.unprintable_characters`.
- Niets wordt stilletjes vervangen. Wat een mens kiest (een omslagbeeld, een illustratie) komt in het boek, of
  er komt een blokkerende fout met de reden. Hetzelfde geldt voor bestanden: bij de definitieve export moet
  elk beeld nog precies het geïmporteerde bestand zijn (hash), anders gaat de export niet door.
- Verandert een opmaakregel zo dat een bestaand boek er anders uit gaat zien: verhoog `engine.ENGINE_VERSION` (nu 5)
  en zet de nieuwe vingerafdruk in `test_existing_books_are_laid_out_exactly_as_before`.
- Hoeveel pixels een vlak nodig heeft, rekent altijd `printspec.pixels_for` (naar boven afgerond). Zo geven de
  controle, het voorbeeldboek en het verkleinen bij de export dezelfde maat.
- Test opmaakregels ook met een niet-vierkante pagina (`engine_helpers.NOT_SQUARE`): bij een vierkant boek valt
  een verwisseling van breedte en hoogte anders niet op.
- Een service-methode = een transactie (`with self._db.write() as conn:`). Geen gedeelde verbindingen.
- Schemawijziging = nieuw migratiebestand, doorlopend genummerd (`db.load_migrations` weigert een gat). Een
  toegepaste migratie wordt nooit aangepast.
- Invoerfouten melden met `ValidationError` (Nederlandse tekst die de UI direct toont).
- Een nieuwe naam van een logregel krijgt een label in `taxonomy.EVENT_LABELS` (`tests/test_coherence_round4.py` scant
  elke `record_event`). Een test die een dienst kan raken, gebruikt de mocks en `services.testing.no_network()`.
- Nieuwe core- en engine-functionaliteit krijgt tests. Schermen krijgen minimaal een rooktest in `tests/test_ui.py`.
- Wijzigingen aan de opmaak ook **bekijken**: maak het voorbeeldboek of een Master-boek (`engine_helpers.make_master_book`)
  en bekijk de pagina's (`engine.preview.rasterize`). Een geslaagde test zegt niet dat een pagina er goed uitziet.
- Streamlit 1.68: gebruik `width="stretch"` (niet `use_container_width`); schermen zijn functies (`st.Page(render)`).
- Keuzelijsten die hun keuze moeten onthouden: gebruik `ui.select`, `ui.switch` of `ui.keep_choice`.
  Streamlit onthoudt een keuze als labeltekst; verandert het label (bijv. "v1 (huidig)"), dan raakt
  de keuze anders zoek. Dit soort fouten zie je alleen in een echte browser, niet in de rooktests.
- Een keuzelijst waarin `None` een geldige keuze is (bijv. "Automatisch") krijgt een Nederlandse `placeholder`:
  bij `None` toont de browser die tekst, en zonder eigen tekst staat er het Engelse "Choose an option".

## Commando's

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
streamlit run app.py                                  # het Production Lab
python -m pytest                                      # alle tests
python -m kinderboek.demo                             # fictief voorbeeldproject aanmaken (onaf)
python -m kinderboek.demo_book                        # fictief voorbeeldboek aanmaken (compleet, 24 pagina's)
python -m pytest tests/adversarial                    # geparkeerde stresstests, nagelopen (bewaren)
```

## Actuele voortgang

Zie `README.md` -> "Voortgang". Werk die sectie bij na elke afgeronde stap.
