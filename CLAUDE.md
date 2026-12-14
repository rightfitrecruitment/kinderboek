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
| 3 | Production Engine: personalisatie, verhaal, storyboard, generatie, QC, opmaak, PDF | nog niet | later `src/kinderboek/engine/` |
| 4 | Centrale gegevensopslag: versieerbare Story Bible per project | bestaat | `src/kinderboek/core/` |
| 5 | Externe diensten: taalmodellen, beeldmodellen, betalingen, print-on-demand | nog niet | later `src/kinderboek/services/` |

**Harde regel:** elke interface gebruikt dezelfde backend (`kinderboek.core.Backend`).
Het Production Lab mag nooit een eigen opslag of eigen productielogica krijgen.

```
Production Lab (Streamlit)      latere webshop / orchestrator / engine
            \                         /
             v                       v
        kinderboek.core.Backend   <- enige toegang tot data
             |            |
        SQLite (data/kinderboek.db)   bestanden (data/files/<sha256>)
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
  demo.py                      fictief voorbeeldproject (gebruikt alleen de publieke core-API)
  core/                        DE BACKEND - importeert nooit streamlit
    backend.py                 Backend: bundelt alle services
    db.py                      verbindingen, transacties, migratie-runner
    migrations/NNNN_*.sql      het databaseschema (alleen toevoegen, nooit wijzigen)
    filestore.py               afbeeldingen op schijf, inhoud-geadresseerd (sha256)
    taxonomy.py                woordenlijsten: soorten onderdelen + velden, statussen, QC-categorieen
    models.py                  onveranderlijke dataclasses die de services teruggeven
    projects.py bible.py scenes.py prompts.py images.py reviews.py snapshots.py   de services
    diffing.py                 versies als tekst + verschillen
    errors.py                  KinderboekError, NotFoundError, ValidationError (NL-boodschappen)
  lab/                         HET PRODUCTION LAB - alleen schermen, roept core aan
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

## Codeafspraken

- Python >= 3.11. Identifiers Engels; commentaar, docstrings, foutmeldingen, UI en documentatie Nederlands.
- Sleutels in de database (`"character"`, `"approved"`) zijn Engels en veranderen nooit; labels staan in `taxonomy.py`.
- Alle SQL staat in `core/`. Schermen bevatten geen SQL en geen bedrijfsregels.
- Een service-methode = een transactie (`with self._db.write() as conn:`). Geen gedeelde verbindingen.
- Schemawijziging = nieuw migratiebestand. Een toegepaste migratie wordt nooit aangepast.
- Invoerfouten melden met `ValidationError` (Nederlandse tekst die de UI direct toont).
- Nieuwe core-functionaliteit krijgt tests. Schermen krijgen minimaal een rooktest in `tests/test_ui.py`.
- Streamlit 1.68: gebruik `width="stretch"` (niet `use_container_width`); schermen zijn functies (`st.Page(render)`).
- Keuzelijsten die hun keuze moeten onthouden: gebruik `ui.select`, `ui.switch` of `ui.keep_choice`.
  Streamlit onthoudt een keuze als labeltekst; verandert het label (bijv. "v1 (huidig)"), dan raakt
  de keuze anders zoek. Dit soort fouten zie je alleen in een echte browser, niet in de rooktests.

## Commando's

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
streamlit run app.py                                  # het Production Lab
python -m pytest                                      # alle tests
python -m kinderboek.demo                             # fictief voorbeeldproject aanmaken
```

## Actuele voortgang

Zie `README.md` -> "Voortgang". Werk die sectie bij na elke afgeronde stap.
