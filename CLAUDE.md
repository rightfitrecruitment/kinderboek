# Kinderboek – werkafspraken voor Claude

Commercieel productiesysteem voor hoogwaardige, volledig gepersonaliseerde kinderboeken.
Doel van deze fase: een werkend MVP waarmee boeken geproduceerd, beoordeeld en verbeterd kunnen worden.
De eigenaar leert tijdens het bouwen: leg belangrijke beslissingen kort en begrijpelijk uit.

## Centrale architectuur

Het systeem bestaat uit vijf samenhangende onderdelen. Alleen wat **nu** bestaat is gebouwd.

| # | Onderdeel | Status | Plek in de code |
|---|-----------|--------|-----------------|
| 1 | Interface: intern Production Lab (later ook webshop) | Lab bestaat | `src/kinderboek/lab/` |
| 2 | Orchestrator: aansturing van productieprocessen | nog niet | later `src/kinderboek/orchestrator/` |
| 3 | Production Engine: personalisatie, verhaal, storyboard, generatie, QC, opmaak, PDF | alleen opmaak + PDF-export | `src/kinderboek/engine/` |
| 4 | Centrale gegevensopslag: versieerbare Story Bible per project | bestaat | `src/kinderboek/core/` |
| 5 | Externe diensten: taalmodellen, beeldmodellen, betalingen, print-on-demand | nog niet | later `src/kinderboek/services/` |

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
- Presenteer mockfunctionaliteit nooit als werkende AI-integratie. Voorbeelddata is herkenbaar als voorbeeld.

## Projectstructuur

```
app.py                         startpunt: streamlit run app.py
src/kinderboek/
  config.py                    waar staat de datamap (KINDERBOEK_DATA_DIR)
  demo.py                      fictief voorbeeldproject, onaf (gebruikt alleen de publieke core-API)
  demo_book.py                 fictief voorbeeldboek dat compleet is: 12 scènes, 24 pagina's, omslag
  core/                        DE BACKEND - importeert nooit streamlit
    backend.py                 Backend: bundelt alle services
    db.py                      verbindingen, transacties, migratie-runner
    migrations/NNNN_*.sql      het databaseschema (alleen toevoegen, nooit wijzigen)
    filestore.py               afbeeldingen en PDF-exports op schijf, inhoud-geadresseerd (sha256)
    taxonomy.py                woordenlijsten: soorten onderdelen + velden, statussen, QC-categorieen
    models.py                  onveranderlijke dataclasses die de services teruggeven
    projects.py bible.py scenes.py prompts.py images.py reviews.py snapshots.py   de services
    books.py                   opmaak per boek (versies), maten van de drukker (versies), exports
    diffing.py                 versies als tekst + verschillen
    errors.py                  KinderboekError, NotFoundError, ValidationError (NL-boodschappen)
  engine/                      DE PRODUCTION ENGINE (nu: opmaak + PDF) - importeert nooit streamlit
    book.py                    de ingang: build_plan, render_interior/cover, export_final
    printspec.py               aanleverspecificatie van de drukker: geverifieerd / uit de portal (bevestigen) / eigen keuze
    layout.py                  paginering en plaatsing van beeld en tekst, in millimeters
    typeset.py                 regels afbreken en tekstblokken plaatsen
    imaging.py                 beelden bijsnijden, naar sRGB, verkleinen (nooit vergroten)
    checks.py                  de controle voor het drukken: blokkerende fouten en waarschuwingen
    pdf.py                     pagina's tekenen als PDF en het resultaat nameten
    preview.py                 PDF-pagina's als plaatjes naast elkaar leggen
    fonts.py + fonts/          lettertype Andika (SIL OFL), altijd ingesloten in de PDF
  lab/                         HET PRODUCTION LAB - alleen schermen, roept core en engine aan
    app.py                     menu, zijbalk, actief project
    nav.py                     wisselen van scherm; actief project in de URL
    ui.py                      gedeelde bouwstenen voor de schermen
    views/*.py                 een bestand per scherm, elk met render()
tests/                         pytest; elke test krijgt een eigen lege datamap
data/                          database + bestanden (niet in git)
```

## Regels van het datamodel

- **Versies zijn onveranderlijk en alleen-toevoegen.** Opslaan = nieuwe versie; hoogste `version_no` is de huidige;
  herstellen = kopie van een oude versie toevoegen als nieuwe versie. Opslaan zonder wijziging maakt geen versie.
- **Prompts** zijn anders: versies bestaan naast elkaar; de `status` telt
  (`experimental` -> `approved` | `rejected`; een vervangen goedgekeurde versie wordt `superseded`).
  Hooguit een `approved` versie per prompt (unieke index in de database).
- **Beelden:** het bestand ligt vast (sha256). Gegenereerde beelden hebben herkomst
  (`scene_version_id`, `prompt_version_id`, `generator`, `generation_settings`) en een status
  (`candidate` | `selected` | `rejected`); hooguit een `selected` per scene.
- **Beoordelingen** zijn onveranderlijk. Bij **fouten** ligt de bevinding vast; alleen de afhandeling wijzigt.
  Foutcategorieen = de categorieen van de toekomstige automatische vergelijkende analyse (`taxonomy.QC_CATEGORIES`).
- **Verwijderen bestaat niet:** alles heeft `is_archived`. Triggers in de database weigeren DELETE en het
  wijzigen van vastgelegde geschiedenis, ook als code de services omzeilt.
- **Elke schrijvende bewerking** = een transactie + een regel in `events` (logboek) via `record_event`.
- **Snapshots** leggen de hele Story Bible vast als een zelfstandig JSON-document met hash.
- **Opmaak van een boek** (`book_layout_versions`) volgt de versieregel: opslaan = nieuwe versie.
- **Maten van de drukker** (`print_spec_versions`) zijn versies per product. `is_confirmed` mag alleen
  een mens zetten, met bronvermelding en met alle maten van de drukker erbij
  (`taxonomy.PRINT_SPEC_PRINTER_FIELDS`). Wat niet op een openbare pagina van de drukker staat (de maten
  uit de portal, `printspec.PORTAL_DIMENSIONS`) blokkeert de definitieve export tot een mens het heeft
  bevestigd. Verzin of "bevestig" zelf nooit maten.
- **Exports** (`book_exports`) zijn onveranderlijk: twee PDF-bestanden (sha256) plus een verantwoording
  (`manifest`) van waarmee het boek is gemaakt. Een nieuwe export vervangt nooit een oude. Een bestand
  uitleveren gaat via `backend.books.read_export`: die rekent de hash na.

## Codeafspraken

- Python >= 3.11. Identifiers Engels; commentaar, docstrings, foutmeldingen, UI en documentatie Nederlands.
- Sleutels in de database (`"character"`, `"approved"`) zijn Engels en veranderen nooit; labels staan in `taxonomy.py`.
- Alle SQL staat in `core/`. Schermen bevatten geen SQL en geen bedrijfsregels; de engine bevat geen SQL.
- De engine rekent in millimeters met de oorsprong linksboven (lettergroottes in punten); `engine/pdf.py` zet
  posities om naar het assenstelsel van de PDF (punten, oorsprong linksonder).
- Een nieuwe controle voor het drukken hoort in `engine/checks.py` (vooraf) of `engine/pdf.py` (nameten),
  niet in een scherm. Blokkerend = `ERROR`: de definitieve export gaat dan niet door.
- Tekst is in het boek altijd een aparte laag bovenop de illustratie; er wordt nooit tekst in een beeld gebakken.
- Alle tekst komt via `typeset.set_text` op de pagina. Die schoont eerst op (`print_text`: onzichtbare tekens,
  regeleinden, spaties, losse accenten); wat dan nog niet te drukken is, meldt `fonts.unprintable_characters`.
- Niets wordt stilletjes vervangen. Wat een mens kiest (een omslagbeeld, een illustratie) komt in het boek, of
  er komt een blokkerende fout met de reden. Hetzelfde geldt voor bestanden: bij de definitieve export moet
  elk beeld nog precies het geïmporteerde bestand zijn (hash), anders gaat de export niet door.
- Verandert een opmaakregel zo dat een bestaand boek er anders uit gaat zien: verhoog `engine.ENGINE_VERSION`.
- Hoeveel pixels een vlak nodig heeft, rekent altijd `printspec.pixels_for` (naar boven afgerond). Zo geven de
  controle, het voorbeeldboek en het verkleinen bij de export dezelfde maat.
- Test opmaakregels ook met een niet-vierkante pagina (`engine_helpers.NOT_SQUARE`): bij een vierkant boek valt
  een verwisseling van breedte en hoogte anders niet op.
- Een service-methode = een transactie (`with self._db.write() as conn:`). Geen gedeelde verbindingen.
- Schemawijziging = nieuw migratiebestand. Een toegepaste migratie wordt nooit aangepast.
- Invoerfouten melden met `ValidationError` (Nederlandse tekst die de UI direct toont).
- Nieuwe core- en engine-functionaliteit krijgt tests. Schermen krijgen minimaal een rooktest in `tests/test_ui.py`.
- Wijzigingen aan de opmaak ook **bekijken**: maak het voorbeeldboek en controleer de gerenderde pagina's
  (`engine.preview.rasterize`). Een geslaagde test zegt niet dat een pagina er goed uitziet.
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
python -m pytest tests/adversarial                    # geparkeerde, niet nagekeken stresstests (bewaren)
```

## Actuele voortgang

Zie `README.md` -> "Voortgang". Werk die sectie bij na elke afgeronde stap.
