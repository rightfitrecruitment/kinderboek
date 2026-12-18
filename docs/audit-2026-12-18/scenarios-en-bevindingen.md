# Audit productiegereedheid "Dear Chapter": job trace en scenario's

Dit rapport bevat alleen metingen. Er staat geen ontwerp en geen oplossing in.

| | |
|---|---|
| Datum van de meting | 18-12-2026 |
| Code | `/home/user/kinderboek`, branch `claude/relaxed-bohr-f9c2vn`, commit `410752454d82` (gelezen uit `.git/HEAD`, zonder git-commando) |
| Engine | `ENGINE_VERSION = 3` (`src/kinderboek/engine/book.py:37`) |
| Omgeving | Linux, Python 3.13 uit `/home/user/kinderboek/.venv`, pypdf 7.4.0, reportlab 5.1.3 |
| Gegevens | Alles is fictief: Mila uit het voorbeeldboek en de testprofielen Sophie, Noah, Emma, Lucas en Levi |

Paden in dit rapport zonder `/home/user/...` ervoor zijn relatief aan `/home/user/kinderboek/`. Een pad als
`src/kinderboek/engine/book.py` wordt meestal ingekort tot `engine/book.py`. Probe-bestanden en logbestanden
staan in `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/`.

---

## 0. Samenvatting

1. **Wat er gebouwd is, werkt aantoonbaar.** Uit gekozen beelden en scèneteksten maakt de engine twee
   nagemeten, drukklare PDF's: een binnenwerk van 24 pagina's van 216 × 216 mm en een omslag van 478 × 254 mm.
   Beide worden met hash en verantwoording vastgelegd. De opslag heeft versiebeheer. Via de API zijn
   projecten strikt van elkaar gescheiden. De tekst in de PDF is precies de opgeslagen scènetekst, na de
   vastgelegde opschoning voor druk.
2. **Een productiepijplijn ontbreekt.** Echte automatische verwerking begint pas bij de opmaak
   (`engine.build_plan`) en eindigt bij `engine.export_final`. Intake, personalisatie, verhaaltekst,
   storyboard, referenties, illustraties en visuele QA zijn handwerk in het Lab, of vaste voorbeelddata in
   `demo_book.py`. Een stap voor vrijgave of drukken bestaat niet.
3. **Personalisatie komt niet in het boek, behalve de opdracht.** Van de 19 personalisatievelden leest de
   engine er één: `dedication`. Een aantal situaties is zelfs niet gestructureerd vast te leggen: baby op komst
   of al geboren, geslacht van de baby, gezinsvorm, doel van de ouder en gevoelens van het kind.
4. **Er is geen menselijke vrijgave per boek.** De enige verplichte menselijke poort is de eenmalige
   bevestiging van de drukmaten, en die geldt voor het hele product. De export laat zonder waarschuwing door:
   een boek met een afgekeurde beoordeling en een open ernstige fout, en ook een boek zonder één woord tekst.
5. **Bugs:** één echte bug (opnieuw importeren herstelt een even groot beschadigd bestand niet) en één kleine
   bug (een booleaanse waarde in een getalveld verdwijnt zonder melding).

### Statustabel

| # | Scenario | Status | Kern van het bewijs | Probe |
|---|---|---|---|---|
| S1 | Minimale tegenover uitgebreide personalisatie | ONTBREEKT | 18 van de 19 velden worden nergens gelezen; de fingerprint blijft gelijk na het wijzigen van 7 velden | P02 |
| S2 | Kind van twee jaar (6-8 spreads, 150-250 woorden) | ONTBREEKT | Geen lengteprofiel. 600 woorden geven geen melding. 6 spreads geven 10 lege pagina's en alleen een waarschuwing | P03 |
| S3 | Baby op komst tegenover al geboren | ONTBREEKT | `baby_status` wordt geweigerd; dit kan alleen als vrije tekst in `companions` | P04 |
| S4 | Geslacht van de baby onbekend | ONTBREEKT | `baby_sex` en `gender` worden geweigerd; er is geen logica voor | P04 |
| S5 | Andere gezinsvormen | ONTBREEKT | `family_composition`, `parents` en `relation` worden geweigerd; de engine past niets aan | P04 |
| S6 | Tegenstrijdige of ontbrekende gegevens | DEELS | Ontbrekende scènes, beelden, omslag en drukmaten blokkeren. Tegenstrijdigheden, leeftijd -3 of 250 en een boek zonder tekst blokkeren niet | P05 |
| S7 | Gewijzigde intakeversie | ONTBREEKT | Oude versies worden bewaard, maar de export verwijst niet naar intake of Story Bible, en een export kan niet "verouderd" worden | P06 |
| S8 | Profielisolatie (Sophie en Noah) | WERKT_BEWEZEN | Alle 18 pogingen om over de projectgrens heen te werken zijn geweigerd; de boeken delen geen beelden | P07 |
| S9 | Afkeuren en gerichte revisie van één illustratie | DEELS | Afkeuren blokkeert en één beeld gericht vervangen werkt. Hergenereren bestaat niet, en beoordelingen en fouten blokkeren niet | P08 |
| S10 | Onderbreking en hervatting | DEELS | Geen halve export, de database blijft heel en handmatig opnieuw starten werkt. Jobstatus en hervatten ontbreken; wees- en tmp-bestanden worden niet gemeld | P09 |
| S11 | Integriteit van het definitieve manuscript | WERKT_BEWEZEN | Alle 12 scènes in de PDF zijn gelijk aan de opgeslagen tekst: 3 byte voor byte, 9 op regelval na | P10 |
| S12 | Eindstatus en menselijke vrijgave | ONTBREEKT | Geen vrijgavestatus en geen API ervoor. Export lukt bij elke status, zonder actor en zonder beoordeling | P11, P11b, P11c |

Betekenis van de statussen:
- **WERKT_BEWEZEN**: aangetoond met een probe via de publieke API.
- **DEELS**: een deel werkt aantoonbaar, maar een wezenlijk deel ontbreekt.
- **ONTBREEKT**: er is geen code die het scenario afhandelt.
- **NIET_TOETSBAAR**: in deze omgeving niet te meten. Geen van de 12 scenario's viel hieronder.

---

## 1. Werkwijze en isolatie

- **Plek.** Elke probe staat in `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/` en heeft een
  eigen, verse datamap `/tmp/claude-0/s/436703486373/scratchpad/audit2/data-<naam>/`.
- **Commando.** Elke probe is zo gedraaid. P09 start een kindproces met een relatief pad, en is daarom
  vanuit deze map gestart.
  ```
  cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios
  D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-<naam>; rm -rf "$D"
  PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python <script> > <log>
  ```
- **Alleen de publieke API.** De probes gebruiken `kinderboek.core.Backend` en `kinderboek.engine`, aangevuld
  met grep op de broncode. Rechtstreekse SQL komt alleen voor in P07, om de vangnetten in de database zelf te
  meten. Die SQL draaide alleen in de wegwerp-datamap en is telkens teruggedraaid.
- **Meetfixtures.** `probe_fixtures.py` maakt effen PNG-vlakken van precies de pixelmaat die de engine bij
  150 DPI vraagt (`printspec.pixels_for`). Het generatorlabel is "audit-probe effen vlak (geen AI)". Dit is
  geen pijplijn en geen feature.
- **SIMULATIE.** De menselijke bevestiging van de drukmaten is in elke wegwerp-datamap nagebootst, met
  `save_print_spec(..., confirmed=True, source_note="SIMULATIE audit-probe ...")`. De tests doen hetzelfde met
  `confirm_spec` (`tests/engine_helpers.py:165-175`). Dit is geen echte bevestiging en zegt niets over de
  juistheid van de maten.
- **Crashes (P09)** zijn alleen in het eigen proces nagebootst. Dat gebeurde op drie manieren:
  - monkeypatch van `b.files.put_pdf`;
  - monkeypatch van `kinderboek.core.books.record_event`;
  - `os._exit` in een kindproces.
- **De repo is niet aangeraakt.** Aan het eind gaf `find /home/user/kinderboek -newer <startmarker> -not -path '*/.git'`
  0 bestanden. Er bestaat geen `/home/user/kinderboek/data`.
  - Vroeg in de sessie is drie keer `git status` gedraaid. Dat leest alleen, maar verandert de tijdstempel
    van de map `.git` via een lock-bestand. Er is geen bestand veranderd. Daarna is er geen git-commando meer
    gebruikt.
- **Tests.** De volledige testsuite is niet gedraaid. Twee losse tests zijn gedraaid om een bewering te
  onderbouwen (zie S12 en B1):
  ```
  cd /home/user/kinderboek
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider --basetemp=/tmp/claude-0/s/436703486373/scratchpad/audit2/pytest-tmp/ui -q "tests/test_ui.py::test_book_is_made_in_the_lab_with_the_central_backend_and_engine"
  #   -> 1 passed (4,46 s)
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -o addopts="" --basetemp=/tmp/claude-0/s/436703486373/scratchpad/audit2/pytest-tmp/adv -q -rx "tests/adversarial/test_adv_storage.py::test_damaged_file_of_the_same_size_is_repaired_by_storing_the_same_bytes_again"
  #   -> 1 xfailed, reden "BUG: een beschadigd bestand van dezelfde grootte wordt bij opnieuw opslaan niet hersteld ..."
  ```
- **Niet gedaan.** Geen browser, geen schrijfacties in Notion, geen betaalde API-aanroepen, geen bestellingen
  en geen deployment.

---

## 2. Job trace: één productiejob van begin tot eind

### 2.1 Commando's

```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios
D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-jobtrace; rm -rf "$D"
PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python -m kinderboek.demo_book          # 6,5 s
PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p01_job_trace.py p01_out.json > p01_job_trace.log
```

Uitvoer: `p01_job_trace.log` (leesbaar) en `p01_out.json` (dezelfde metingen als JSON).

### 2.2 Stappen

Herkomst van de invoer:
- **FIXTURE**: handgeschreven voorbeelddata, met bestand:regel.
- **MENS**: een menselijke handeling in het Lab.
- **AUTO**: automatisch berekend door de code.
- **SIM**: een menselijke handeling die in deze audit is gesimuleerd.

Bij FIXTURE staat ook waar dezelfde invoer in productie vandaan zou komen.

| Stap | Wat | Code (bestand:functie) | Herkomst invoer | Gemeten |
|---|---|---|---|---|
| T0a | Project | `demo_book.py:157` → `core/projects.py:ProjectService.create` | FIXTURE `demo_book.py:157-162`, titel `:34`. In productie MENS: `lab/views/projects.py:90` | project #1, status `draft` |
| T0b | Personalisatie | `demo_book.py:165` → `core/bible.py:BibleService.save_singleton("personalization")` | FIXTURE `demo_book.py:165-178`: 6 velden (naam, leeftijd 6, knuffel, gelegenheid, gever, opdracht). MENS: `lab/views/personalization.py:19` → `lab/ui.py:557` | 6 velden, versie 1 |
| T0c | Verhaalgegevens | `demo_book.py:179` → `save_singleton("story")` | FIXTURE `demo_book.py:179-191`: titel, leeftijdsgroep "4–6 jaar", taal, thema, synopsis. MENS: `lab/views/story.py:24` | 5 velden |
| T0d | Verhaaltekst en storyboard | `demo_book.py:203` → `core/scenes.py:SceneService.create` | FIXTURE `_SCENES` in `demo_book.py:50-147`: 12 keer titel, verhaaltekst, illustratiebeschrijving, indeling en beeldvorm. MENS: `lab/views/story.py:98` (nieuw), `:137` (wijzigen) | 12 scènes v1; cast leeg, 0 personages |
| T0e | Illustraties | `demo_book.py:206` (Pillow-tekenfuncties `demo_book.py:429-575`, tabel `_PAINTERS` `:588`) → `demo_book.py:208` `core/images.py:ImageService.import_generated(..., status="selected")` (`:216`) | AUTO, maar alleen placeholders: generator "Voorbeeldtekening (Pillow-placeholder, geen AI)" (`demo.py:29`), `prompt_version_id` leeg, geen beeldmodel. In productie MENS: een elders gemaakt bestand importeren (`lab/views/images.py:101`) en kiezen (`lab/views/images.py:199` of `lab/views/review.py:177`) | 12 beelden `selected`, 2552×2552 of 5032×2552 (300 DPI) |
| T0f | Omslagbeeld | `demo_book.py:220-231` (`_paint_cover` `:575`) → `import_generated` | AUTO-placeholder. MENS kiest het omslag in `lab/views/book.py:279-291` | beeld #13, 2729×3000, `candidate` |
| T0g | Opmaak-instellingen | `demo_book.py:233` → `core/books.py:BookService.save_layout` (`:71-96`) | FIXTURE `demo_book.py:233-247`: 24 pagina's, lettergrootte 16, ondertitel "Een verhaal voor Mila", slottekst, achterkanttekst, omslag = beeld #13, indeling per scène. MENS: `lab/views/book.py:373` | opmaak v1 |
| T0h | Wat de demo niet vastlegt | — | Geen drukspecificatie. Geen prompts, referenties, beoordelingen of personages (telkens 0) | `load_spec` valt terug op `DEFAULT_SPEC` met `dimensions_confirmed=False` (`engine/printspec.py:129`, `:293-303`) |
| T1 | Opmaken en controleren | `engine/book.py:build_plan` (`:130-136`) → `_gather` (`:139-177`) → `engine/layout.py:build_interior` (`:272-314`) en `build_cover` → `engine/checks.py:check_book` (`:74-180`) → `_fingerprint` (`:256-272`). Wat `_gather` leest: zie onder de tabel | AUTO | 24 pagina's, 1 blokkerende fout `spec_unconfirmed` (`checks.py:82-99`), 0,05 s |
| T2 | Definitieve export zonder bevestigde maten | `engine/book.py:export_final` (`:342-374`) | AUTO | `ExportBlocked` met `['spec_unconfirmed']`. 0 exports, en de poging komt niet in het logboek (P11b) |
| T3 | Proef | `engine/book.py:render_interior` en `render_cover` (`:280-288`) met `quality="preview", proof=True`. In het Lab: `lab/views/book.py:530`, met `_proof_pdfs` `:509-516` | AUTO, gestart door een MENS (knop) | 0,77 MB + 0,09 MB in 5,24 s; niets vastgelegd |
| T4 | Bevestigen van de drukmaten | `core/books.py:BookService.save_print_spec` (`:119-178`). Een bron is verplicht (`:139-143`), net als alle maten van de drukker (`:144-149`) | SIM. In productie MENS: vinkje plus bron in `lab/views/book.py:471-487` | drukspecificatie v1, `is_confirmed=True`, `created_by=''` |
| T5 | Opnieuw opmaken | `build_plan` | AUTO | 0 fouten, 0 waarschuwingen |
| T6 | Definitieve export | `export_final`, in deze volgorde: `build_plan` → `_changed_sources` (`:230-253`, sha256 van elk beeld) → `render_interior` en `render_cover` in drukkwaliteit → `measure` (`:313-334`) → `engine/pdf.py:verify_pdf` (`:282`) → `core/books.py:record_export` (`:194-263`). Daarin eerst twee keer `FileStore.put_pdf` (`:217-219`), dan de databaserij en het event `book.exported`. In het Lab: knop "Drukklare PDF's maken", `lab/views/book.py:576-584` | AUTO, gestart door een MENS (knop) | export #1: 24 pagina's, binnenwerk 5,47 MB, omslag 0,48 MB, 4,32 s. Manifest per scène: `image_id`, `image_sha256`, `scene_version_no`, `dpi`, `pages`, `template` |
| T7 | Uitleveren en nameten | `core/books.py:read_export` (`:282-301`) + pypdf | AUTO | hash klopt; 24 pagina's van 216 × 216 mm; omslag 1 pagina van 478 × 254 mm |
| T8 | Toestand na de export | `projects.get`, `projects.events` | — | Projectstatus blijft `draft`. Logboek: 13× `image.imported`, 12× `scene.created`, 2× `entity.created`, 1× `project.created`, 1× `book.layout_saved`, 1× `book.exported` |
| T9 | Nog eens exporteren zonder wijziging | `export_final` | AUTO | Export #2, met dezelfde PDF-hashes en dezelfde fingerprint: niet ontdubbeld (P09-E bevestigt dit) |
| Einde | Volgende stap | — | — | **Er is geen volgende stap.** Geen vrijgavestatus, geen order, geen koppeling met de drukker. `src/kinderboek/services/` en `orchestrator/` bestaan niet. Er zijn geen HTTP- of SDK-imports; de enige `os.environ` staat in `config.py:24` |

Wat `_gather` in stap T1 leest:
- de gekozen beelden (`:120-122`);
- de Story Bible (`:146-149`);
- de titel (`:168`) en de opdracht (`:170`);
- of een beeld bruikbaar is (`_usable` `:207-227`);
- het omslag (`_cover_choice` `:180-204`).

**De naam "Mila" komt in de gedrukte tekst niet uit de personalisatie.** Hij staat met de hand in:
- de scèneteksten (`demo_book.py:50-147`);
- de ondertitel en de slottekst van de opmaak (`demo_book.py:238-239`).

Van de personalisatie haalt de engine alleen de opdracht op (`engine/book.py:149`, `:170`).

### 2.3 Waar de automatische verwerking stopt, per fase

| Fase | Wat de code heeft | In deze job | Automatisch? |
|---|---|---|---|
| Intake | Geen vragenlijst, geen intake-object en geen klantinvoer. Zes velden uit de vragenlijst worden geweigerd (P02) | FIXTURE `demo_book.py:165-178` | Nee |
| Personalisatie | Opslag van 19 vrije velden met versies (`core/taxonomy.py:54-99`). Geen logica: de engine leest alleen `dedication` (`engine/book.py:149`, `:170`) | FIXTURE; de naam staat met de hand in teksten | Nee |
| Verhaaltekst | Scènes met versies. Geen tekstgeneratie en geen taalmodel | FIXTURE `demo_book.py:50-147` | Nee |
| Storyboard | Volgorde, illustratiebeschrijving en indeling per scène zijn vrije invoer. De engine gebruikt de illustratiebeschrijving niet | FIXTURE `demo_book.py:50-147` en `:233-247` | Nee. Alleen de paginering is automatisch (zie Opmaak) |
| Referenties | Referentiebeelden importeren en aan personages koppelen (`lab/views/references.py:61`). De engine gebruikt ze niet | 0 referenties | Nee |
| Illustraties | Elders gemaakte bestanden importeren, met herkomst. Prompts zijn tekst met een status. Geen beeldmodel en geen generatie-API | Pillow-placeholders (`demo_book.py:206-218`) | Nee. De placeholder wordt wel automatisch getekend, maar is geen illustratie |
| Visuele QA | Menselijke beoordelingen en fouten (`core/reviews.py`, Lab `lab/views/review.py:301`). `detected_by="automatic"` wordt nergens gezet. De engine controleert alleen techniek: aanwezig, hash, resolutie, formaat, bijsnijden | 0 beoordelingen | Nee, alleen technische controles |
| **Opmaak** | `build_plan`: paginering, plaatsing, tekstzetten en 20 soorten blokkerende controles | AUTO, 24 pagina's in 0,05 s | **Ja. Hier begint de automatische verwerking** |
| Review van het boek | Een proef-PDF op verzoek. Er wordt niets vastgelegd; een beoordeling van het boek als geheel bestaat niet | proef in 5,24 s | Proef wel, beoordeling niet |
| Vrijgave | Geen status en geen methode voor vrijgave. De enige poort is de productbrede bevestiging van de drukmaten | SIM | Nee |
| **Export** | `export_final`: hashcontrole, PDF's maken, nameten, vastleggen | AUTO, 4,32 s | **Ja. Hier eindigt de automatische verwerking** |
| Drukken | Geen koppeling, geen order, geen betaling | — | Nee |

**Conclusie.** Echte automatische verwerking is er alleen van `engine/book.py:build_plan` tot en met
`engine/book.py:export_final` en `core/books.py:record_export`. Alles daarvóór is handwerk in het Lab of vaste
voorbeelddata, en daarna komt niets meer. De enige verplichte menselijke poort is de eenmalige, productbrede
bevestiging van de drukmaten (`spec_unconfirmed`).

---

## 3. Scenario's

### S1. Minimale tegenover uitgebreide personalisatie: ONTBREEKT

**Wat getest**
- Twee fictieve projecten met dezelfde 3 scèneteksten en beelden:
  - Noah, minimaal: `child_first_name` en `child_age` 2;
  - Sophie, uitgebreid: alle 19 velden.
- Zes velden uit de vragenlijst toegevoegd.
- Wat komt er in het plan terecht?
- Mutatietest: 7 velden gewijzigd (naam wordt Emma, leeftijd, voornaamwoord, haar, gezelschap, interesses,
  wensen) en de fingerprint vergeleken.
- Per veld gegrept waar het buiten `taxonomy.py`, `demo.py` en `demo_book.py` voorkomt.

**Commando**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p02 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p02_personalisatie_min_vs_uitgebreid.py > p02.log
```

**Resultaat**
- Alle 19 velden van Sophie zijn opgeslagen.
- Zes velden uit de vragenlijst worden geweigerd met "Onbekende velden voor personalisatie: ...":
  `baby_status`, `baby_sex`, `family_composition`, `child_knows_about_baby`, `parent_goal` en `emotions`.
- Na het wijzigen van 7 velden is de fingerprint **gelijk**. Na het wijzigen van `dedication` is hij anders.
  Voor de engine maakt de personalisatie dus alleen via de opdracht verschil.
- De verhaalpagina's 2 tot en met n zijn gelijk en alleen pagina 1 (de opdracht) verschilt. De scèneteksten
  waren opzettelijk gelijk. Dit laat zien dat de code op grond van het profiel niets toevoegt.
- De titel valt terug op de interne projecttitel: op het omslag van Noah staat "Noah (minimaal)".
- Gebruik per veld:
  - `dedication`: wordt gelezen in de engine (`engine/book.py:149`, `:170`).
  - `hair`: komt alleen voor in een docstring (`core/backend.py:7`).
  - De andere 17 velden: nergens.

**Bewijs:** `p02.log`; `src/kinderboek/engine/book.py:147-149`, `:168-170`; `src/kinderboek/core/taxonomy.py:54-99`.

### S2. Kind van twee jaar: ONTBREEKT

**Wat getest.** Het lengteprofiel voor 2 jaar uit de specificatie is 6-8 spreads en 150-250 woorden
(Notion-kopie `/tmp/claude-0/s/436703486373/scratchpad/notion/00_master_v1_1.txt:53`, alleen als referentie
gebruikt). Gemeten zijn fictieve Noah-boeken met spread-indeling:

| Boek | Spreads | Woorden | Pagina's ingesteld |
|---|---|---|---|
| A | 6 | 186 | 24 |
| B | 6 | 600 | 24 |
| C | 3 | 39 | 24 |
| D | 14 | 252 | 24 |
| E | 14 | 252 | 30 |

Daarnaast is `page_count` 14 geprobeerd.

**Commando**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p03 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p03_tweejarige.py > p03.log
```

**Resultaat**
- **A:** kan exporteren, met een waarschuwing `blank_pages`: pagina 14-23 zijn leeg (10 pagina's).
- **B:** kan exporteren. Er komt geen enkele melding over de lengte, terwijl 600 woorden 2,4 keer het maximum is.
- **C:** 16 lege pagina's (8-23), en alleen een waarschuwing.
- **D:** de blokkerende fout `content_exceeds_pages`: er zijn 30 pagina's nodig en er zijn er 24 ingesteld.
- **E:** in orde.
- **`page_count` 14:** wordt opgeslagen, maar het plan geeft `page_count_invalid`. Het minimum is 24
  (`engine/printspec.py:105`).
- De code kent geen woordtelling en geen lengteprofiel. `child_age` (`core/taxonomy.py:63`) en `target_age`
  (`:109`) leest de engine niet.
- Gevolg: een boek van 6-8 spreads past niet in het kleinste drukproduct. Dat heeft 24 pagina's: een
  titelpagina, 11 spreads en een slotpagina. Er blijven dus 6-10 lege pagina's over, en daarvoor geeft de code
  alleen een waarschuwing.
- Die waarschuwing adviseert "verlaag het aantal pagina's". Bij 24 pagina's kan dat niet.

**Bewijs:**
- `p03.log`
- `src/kinderboek/engine/checks.py:124-133`: `blank_pages` is een WARNING
- `src/kinderboek/engine/layout.py:298-304`: aanvullen met lege pagina's
- `src/kinderboek/engine/printspec.py:105-107`: minimum 24, maximum 200, stap 2

### S3, S4, S5. Baby op komst of al geboren, onbekend geslacht, andere gezinsvormen: alle drie ONTBREEKT

**Wat getest.** Vier fictieve gezinsprofielen in aparte projecten, met personalisatie en met personages als
cast van de scènes:

| Profiel | Leeftijd | Gezin | Baby |
|---|---|---|---|
| Sophie | 5 | mama en papa | zusje al geboren |
| Noah | 2 | mama en papa | baby op komst, geslacht onbekend |
| Lucas | 3 | mama en mami | baby op komst, geslacht onbekend |
| Variant | — | één ouder en oma; kind "hen / hun" | — |

Daarna is geprobeerd deze gegevens in gestructureerde velden vast te leggen.

**Commando**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p04 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p04_baby_en_gezinsvormen.py > p04.log
```

**Resultaat**
- Alle vier de profielen zijn op te slaan, maar **alleen als vrije tekst** in `companions`
  (`core/taxonomy.py:88`).
- Gestructureerde velden worden geweigerd:
  - bij personalisatie, met "Onbekende velden voor personalisatie: ...": `baby_status` (twee keer), `baby_sex`,
    `sibling_sex`, `parents` en `family_type`;
  - bij personages, met "Onbekende velden voor personage: ...": `relation` en `gender`.
  - Een personage kent alleen rol, leeftijd, bouw, gezicht, haar, ogen, huid, kleding, attributen,
    herkenningspunten, karakter en notities (`core/taxonomy.py:144-163`).
- De engine geeft geen fouten. Per profiel is het boek gelijk, op de opdracht na. Niets leest `companions`,
  dus de engine past op grond van het gezin niets aan.
- **Onbekend geslacht:** er is geen veld voor, en geen genderneutrale tekstlogica. `child_pronouns` is vrije
  tekst voor het kind zelf, en wordt niet gebruikt.

**Bewijs:** `p04.log`; `src/kinderboek/core/taxonomy.py:54-99`, `:144-163`, `:228-231` (onbekende velden worden
geweigerd in `normalize_entity_data`).

### S6. Tegenstrijdige of ontbrekende gegevens: DEELS

**Wat getest**
1. Een leeg project.
2. Scènes en beelden, maar geen personalisatie en geen verhaalgegevens.
3. Drie scènes zonder tekst, gevolgd door een definitieve export.
4. Tegenstrijdigheden:
   - 4a: de personalisatie zegt "Sophie, 2 jaar, zij / haar, zusje al geboren"; het verhaal heet "Sophie en de
     dieren" met leeftijdsgroep "6–8 jaar"; de scèneteksten gaan over "Noah ... zijn auto ... Zijn broertje".
   - 4b: in de opmaak een andere titel en opdracht ("Noah en de auto", "Voor Noah.").
5. `child_age` met de waarden -3, 0, 250, 2.5, "twee" en `True`.
6. Een voornaam die alleen uit spaties bestaat.

**Commando**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p05 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p05_tegenstrijdig_en_ontbrekend.py > p05.log
```

**Resultaat**
1. Blokkerende fouten `no_scenes` en `cover_image_missing`. De export is niet mogelijk; **dit werkt**.
2. Kan exporteren. De titel wordt de projecttitel "Zonder personalisatie", en er komt geen melding dat de
   personalisatie of het verhaal ontbreekt.
3. Alleen drie keer de waarschuwing `scene_without_text`. De **definitieve export lukte**: export 1, 24 pagina's
   zonder verhaaltekst.
4. Tegenstrijdigheden:
   - 4a: geen enkele bevinding, en de export kan door.
   - 4b: de titel en opdracht uit de opmaak overschrijven de Story Bible zonder melding (`engine/book.py:168`, `:170`).
5. Leeftijden:
   - -3, 0, 250 en 2.5 worden geaccepteerd.
   - "twee" wordt geweigerd met "'Leeftijd' moet een getal zijn.".
   - `True` wordt geaccepteerd en het veld verdwijnt: het wordt opgeslagen als None. Dat is bug B2.
6. De lege voornaam vervalt (`{}`), zoals bedoeld.

**Waarom DEELS:** wat ontbreekt en het drukken onmogelijk maakt, blokkeert wel: scènes, beelden, omslag,
drukmaten. Tegenstrijdige inhoud, onwaarschijnlijke waarden en een boek zonder woorden blokkeren niet.

**Bewijs:**
- `p05.log`
- `src/kinderboek/engine/checks.py`: `no_scenes` op `:123`, `scene_without_text` (WARNING) op `:160`,
  `title_missing` en `cover_image_missing` op `:169-175`
- `src/kinderboek/core/taxonomy.py:236-244`

### S7. Gewijzigde intakeversie: ONTBREEKT

**Wat getest**
- Export 1 gemaakt bij personalisatie v1.
- Daarna personalisatie v2, met "zusje inmiddels 3 maanden".
- De scènetekst gewijzigd nadat het beeld al gekozen was.
- Een snapshot gemaakt en daarna nog eens geëxporteerd.

**Commando**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p06 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p06_gewijzigde_intakeversie.py > p06.log
```

**Resultaat**
- **Manifest.** De sleutels zijn `cover`, `cover_pdf`, `engine_version`, `interior_pdf`, `layout`,
  `page_count`, `print_spec`, `scenes`, `title` en `warnings`. Er is geen verwijzing naar personalisatie,
  Story Bible-versie, snapshot of intakeversie.
- **Na v2:**
  - de fingerprint is gelijk aan die van export 1;
  - er komt geen bevinding;
  - export 1 kan niet de status "verouderd" krijgen. `book_exports` heeft daarvoor alleen `is_archived`.
- **Scènetekst gewijzigd na het beeld.**
  - Beeld #1 hoort bij scèneversie-id 1, en de huidige scèneversie heeft id 3 (v2). Toch komt er geen bevinding
    en lukt de export.
  - Het manifest van export 2 noemt `scene_version_no` 2, maar niet de scèneversie waarvoor het beeld gemaakt is.
- **Snapshot.** Snapshot 1 is gemaakt, maar export 3 verwijst er niet naar.
- **Wat wel werkt:** de historie wordt bewaard (v2 en v1). De versieregel werkt dus, maar alleen voor het
  gegeven zelf.

**Bewijs:** `p06.log`; `src/kinderboek/engine/book.py:377-413` (`_manifest`), `:256-272` (`_fingerprint`).

### S8. Profielisolatie (Sophie en Noah): WERKT_BEWEZEN

**Wat getest**
- Twee fictieve projecten, Sophie en Noah, met personages, scènes, prompts, beelden, opmaak en beoordelingen.
- 18 pogingen via de publieke API om iets van Sophie in Noah te gebruiken.
- De beelden in het boek van Noah, hetzelfde bestand in beide projecten, en de snapshot van Noah.
- Rechtstreekse SQL (teruggedraaid) om de vangnetten van de database te meten.

**Commando**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p07 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p07_profielisolatie.py > p07.log
```

**Resultaat**
- **Alle 18 pogingen zijn geweigerd**, telkens met een Nederlandse melding. De pogingen:
  - scène met cast van het andere project, maken en bijwerken;
  - beeld koppelen aan een scène van het andere project;
  - beeld met een promptversie van het andere project;
  - referentie voor een personage van het andere project;
  - `add_reference_from`;
  - `update_provenance`, zowel naar een scène als naar een promptversie;
  - prompt maken voor een scène van het andere project;
  - prompt verplaatsen naar een scène van het andere project;
  - promptversie op een versie van het andere project;
  - opmaak met een omslag of scène van het andere project;
  - export met een opmaakversie van het andere project;
  - fout met een Story Bible-onderdeel, vergelijkingsbeeld of beoordeling van het andere project;
  - `resolved_in` naar een beeld van het andere project.
- Het boek van Noah gebruikt de beelden 4, 5 en 6, dat van Sophie 1, 2 en 3. Er is geen overlap.
- Hetzelfde bestand in beide projecten geeft twee rijen (8 en 9) met dezelfde sha256 en hetzelfde pad op schijf.
  De opslag is gedeeld en inhoud-geadresseerd; er lekken geen metadata.
- De snapshot van Noah noemt Sophie niet: 2 scènes, 4 beelden.
- **Kanttekening.** Rechtstreekse SQL, buiten de services om:
  - toegestaan: `UPDATE scenes/prompts/bible_entities SET project_id`;
  - toegestaan: een beeld verhangen naar een scène van een ander project (`scene_id` + `scene_version_id`);
  - geweigerd: `images.project_id` wijzigen; daar staat een trigger op.

  Dit valt onder de afspraak "alleen via Backend". De database zelf vangt het niet af.

**Bewijs:**
- `p07.log`
- `src/kinderboek/core/scenes.py:288-297` (`_check_links`)
- `src/kinderboek/core/prompts.py:309-316`
- `src/kinderboek/core/images.py:451-461`
- `src/kinderboek/core/books.py:455-471`
- `src/kinderboek/core/reviews.py:308` en verder

### S9. Afkeuren en gerichte revisie van één illustratie: DEELS

**Wat getest.** Een fictief boek "Emma" met 4 scènes, waarvan export 1 is gemaakt. Daarna:
1. Het gekozen beeld van scène 2 afgekeurd.
2. Status `rejected` direct terug naar `selected` gezet.
3. Op het gekozen beeld van scène 3 een beoordeling `rejected` gegeven, met een open fout (categorie
   `character`, ernst `high`).
4. Gerichte revisie van scène 2: nieuw beeld importeren, goedkeuren, kiezen, en export 2 maken.
5. De fout afgehandeld met een verwijzing naar het beeld waarin hij is hersteld.
6. Het omslag afgekeurd.
7. Het gekozen beeld gearchiveerd.
8. Het bestand weggehaald, en daarna een even groot beschadigd bestand neergezet.

**Commando**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p08 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p08_afkeuren_en_gerichte_revisie.py > p08.log
```

**Resultaat**
1. Afkeuren gaf `image_missing` en de export werd tegengehouden. **Dit werkt.**
2. `rejected` → `selected` mag direct; er zijn geen overgangsregels. De twee Lab-schermen doen het verschillend:
   - "Beoordelen" biedt "Kiezen voor het boek" ook aan bij een afgekeurd beeld (`lab/views/review.py:168-178`);
   - "Gegenereerde beelden" biedt "Kiezen" alleen bij een kandidaat (`lab/views/images.py:190-199`).
3. Scène 3, met uitspraak `rejected` en een open fout met ernst `high`, **komt zonder enige waarschuwing in
   export 2**. De enige waarschuwing in export 2 is `blank_pages`.
4. Export 2 verschilt van export 1 alleen in scène 2 (beeld 2 wordt beeld 6). Gericht vervangen **werkt**.
5. De fout staat op `resolved`, opgelost in beeld 7. Dit is herleidbaar.
6. Omslag afgekeurd: `cover_image_missing`. **Werkt.**
7. Gearchiveerd: het beeld wordt `candidate` en het plan geeft `image_missing`. **Werkt.**
8. Bestandsproblemen:
   - bestand weg: `image_missing`. **Werkt.**
   - even groot beschadigd: het plan meldt niets, maar de export wordt bij de hashcontrole tegengehouden.
     **Werkt**, maar herstellen lukt niet; zie B1.
9. Er is geen API om opnieuw te genereren of gericht te corrigeren. De publieke methoden van ImageService zijn
   `add_reference_from`, `file_exists`, `file_problems`, `for_entity`, `get`, `import_generated`,
   `import_reference`, `list`, `path`, `preview`, `set_archived`, `set_entities`, `set_status`,
   `update_details` en `update_provenance`.

**Waarom DEELS:** handmatig afkeuren en één beeld vervangen werkt van begin tot eind. Hergenereren ontbreekt, en
het oordeel van een beoordelaar telt niet mee in de controle vóór het drukken.

**Bewijs:** `p08.log`; `src/kinderboek/core/images.py:242-273` (`set_status`, zonder overgangsregels);
`src/kinderboek/engine/book.py:230-253` (hashcontrole).

### S10. Onderbreking en hervatting (crash in het eigen proces): DEELS

**Wat getest.** Vijf situaties:

| | Situatie | Hoe nagebootst |
|---|---|---|
| A | Zachte crash nadat het binnenwerk is weggeschreven | monkeypatch van `b.files.put_pdf` |
| B | Crash binnen de databasetransactie | monkeypatch van `kinderboek.core.books.record_event` |
| C | Harde crash tijdens het fsync van een PDF | `os._exit` in kindproces `p09_child_crash.py file` |
| D | Harde crash binnen de transactie, na INSERT en vóór COMMIT | `p09_child_crash.py db` |
| E | Twee keer exporteren | — |

**Commando**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p09 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p09_onderbreking_en_hervatting.py > p09.log
```

**Resultaat**
- In de database is geen tabel voor jobs, een wachtrij of taken.
- **A:** 0 exports en 1 wees-PDF. Opnieuw starten werkt: alles wordt opnieuw gedaan en levert export 1. Het
  wees-bestand wordt daarbij hergebruikt, omdat de PDF deterministisch is.
- **B:** geen rij en geen event. Na een tekstwijziging levert opnieuw starten export 2, maar de wees-PDF van de
  mislukte poging **blijft voorgoed liggen**.
- **C:** het kindproces eindigt met code 9 en `files/37/.tmp-4qgnsdal.part` **blijft achter**. Het opruimen in
  `_write_atomically` werkt alleen bij een Python-uitzondering.
- **D:** naast de database staan `kinderboek.db-wal` en `-shm`. `PRAGMA integrity_check` geeft ok, en er staat
  geen halve rij in `book_exports` (2 rijen). Opnieuw starten levert export 3.
- `check_integrity()` gaf in alle gevallen `[]`. Wees-PDF's en tmp-bestanden worden niet gemeld.
- **E:** twee exports van hetzelfde boek leveren rij 4 en rij 5, met dezelfde bestanden en dezelfde fingerprint.
  Er is geen idempotentie.

**Waarom DEELS:** de onderbreking is veilig: er ontstaat geen halve export en de database blijft heel. Hervatten
bestaat niet als functie, alleen handmatig opnieuw starten, en dat werkt omdat de export deterministisch is.
Achtergebleven bestanden worden niet gemeld of opgeruimd.

**Bewijs:**
- `p09.log`
- `src/kinderboek/core/filestore.py:99-115` (`_write_atomically`)
- `src/kinderboek/core/books.py:217-219`: eerst de bestanden, dan de rij
- `src/kinderboek/core/backend.py:121-130`: `check_integrity` kijkt alleen naar bestanden die een rij hebben

### S11. Integriteit van het definitieve manuscript: WERKT_BEWEZEN

**Wat getest**
- Het voorbeeldboek (12 scènes) definitief geëxporteerd.
- Per pagina de tekst met pypdf uit de PDF gehaald en vergeleken met:
  - de opgeslagen scènetekst, exact en na het gelijktrekken van witruimte;
  - de regels zoals de engine ze heeft gezet.
- Pagina 1 en pagina 24 apart gecontroleerd.
- Een tweede, fictief miniboek (Sophie) met lastige tekens:
  - een zacht afbreekstreepje;
  - een zero-width space en een dubbele spatie;
  - een harde spatie;
  - tekst in NFD-vorm met CRLF;
  - een tab.

**Commando**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p10 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p10_manuscript_integriteit.py > p10.log
```
Looptijd: 12,2 s.

**Resultaat: het voorbeeldboek**
- 3 scènes zijn byte voor byte gelijk aan de opgeslagen tekst. 9 zijn gelijk op witruimte en regelval na.
  Er zijn **0 verschillen**.
- De regels uit de PDF zijn bij alle 12 scènes gelijk aan de gezette regels.
- Pagina 1 bevat de titel (over twee regels), de ondertitel en de opdracht. Pagina 24 bevat de slottekst.
- Er zijn geen onbedoeld lege pagina's.

**Resultaat: de lastige tekens.** Elk verschil is precies de opschoning die `print_text` hoort te doen:

| Opgeslagen | In de PDF |
|---|---|
| zacht afbreekstreepje | verwijderd |
| zero-width space | verwijderd |
| dubbele spatie | één spatie (woordscheiding `[ \t]+`, `typeset.py:28`, `:182`) |
| NFD | NFC (dezelfde letters) |
| tab | spatie |
| harde spatie | wordt gedrukt; pypdf leest hem als een gewone spatie |

**Kanttekening.** Het systeem controleert dit zelf niet.
- `verify_pdf` (`engine/pdf.py:282`) meet techniek: aantal pagina's, maten, kaders, lettertypen, kleur,
  transparantie, lagen, grootte en versleuteling. Tekst meet het niet.
- Het manifest bevat per scène geen tekst en geen teksthash. Wel ligt de hash van de PDF vast.

**Bewijs:** `p10.log`; `src/kinderboek/engine/typeset.py:51-64` (`print_text`), `:28`, `:182`.

### S12. Eindstatus en menselijke vrijgave: ONTBREEKT

**Wat getest**
- **P11:**
  - de projectstatussen, en vrij wisselen tussen statussen;
  - drukmaten bevestigen zonder bron, en met een lege actor;
  - exporteren bij `draft`, `in_review` en `completed`, zonder beoordeling;
  - een tweede project exporteren zonder menselijke stap;
  - welke publieke methoden er zijn, de kolommen van `book_exports`, en alle blokkerende codes.
- **P11b:**
  - wordt een tegengehouden poging gelogd?
  - kan een scène nog wijzigen na `completed`?
  - kan een gearchiveerd project nog exporteren?
  - blijft een oude export geldig?
- **P11c:** `backend.books.record_export` rechtstreeks aanroepen, zonder de engine.

**Commando's**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p11 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p11_eindstatus_en_vrijgave.py > p11.log
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p11b && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p11b_vergrendeling_na_afronden.py > p11b.log
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p11c && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p11c_record_export_zonder_engine.py > p11c.log
```

**Resultaat**
- **Statussen.** Er zijn er vier: `draft`, `in_production`, `in_review` en `completed`. Er is niets als
  `AWAITING_HUMAN_REVIEW` of "vrijgegeven".
- **Vrij wisselen.** Een leeg project kan in elke volgorde van status wisselen, ook direct naar `completed`
  (`core/projects.py:57-59`; Lab `lab/views/overview.py:142-153`).
- **Bevestigen.**
  - Zonder bron: geweigerd. **Werkt.**
  - Met een lege actor: geaccepteerd, `created_by=''`.
- **Exporteren.** Export lukt bij `draft`, `in_review` en `completed`. Daarbij:
  - is `created_by` telkens `''`;
  - zijn er 0 beoordelingen;
  - verandert de status niet door de export.
- **Na de eenmalige bevestiging is voor geen enkel boek nog een menselijke stap nodig.** Een ander project
  exporteerde direct (export 4).
- **Geen methode om goed te keuren of vrij te geven.**
  - BookService: `export_file_problems`, `export_path`, `get_export`, `get_layout`, `get_layout_version`,
    `get_print_spec`, `layout_history`, `list_exports`, `print_spec_history`, `read_export`, `record_export`,
    `save_layout`, `save_print_spec`.
  - ProjectService: `create`, `events`, `find`, `get`, `list`, `set_archived`, `stats`, `update`.
  - `book_exports` heeft geen kolom voor vrijgave, alleen `is_archived`.
- **20 blokkerende codes, allemaal technisch of structureel.** Geen enkele gaat over inhoud, beoordeling of
  goedkeuring:
  - `character_not_in_font`, `content_exceeds_pages`, `cover_image_missing`, `image_low_resolution`,
    `image_missing`, `no_scenes`, `page_count_invalid`;
  - `pdf_color_space`, `pdf_encrypted`, `pdf_font_not_embedded`, `pdf_layers`, `pdf_page_boxes`,
    `pdf_page_count`, `pdf_too_large`, `pdf_transparency`;
  - `spec_invalid`, `spec_unconfirmed`, `spread_misaligned`, `text_overflow`, `title_missing`.
- **P11b**
  - Een tegengehouden poging krijgt **geen** regel in het logboek.
  - In een project met status `completed` kan een scène nog gewijzigd worden; er komt dan versie 2.
  - Een gearchiveerd project met status `completed` kan opnieuw geëxporteerd worden (export 2).
  - Een oude export blijft geldig, zonder markering.
- **P11c**
  - `record_export` rechtstreeks aangeroepen voor een leeg project met onbevestigde maten. Het plan van de
    engine gaf daar 3 blokkerende fouten.
  - De "PDF" was 40 bytes zonder pagina's, met `page_count` 24. Toch is hij **vastgelegd als export 1**, met
    `created_by=''`. `read_export` levert hem uit met een kloppende hash.
  - De poort zit dus alleen in de engine: "Of een boek geëxporteerd *mag* worden ... beslist de engine"
    (`core/books.py:210-211`).
- **Lab.** De rooktest `tests/test_ui.py:136` slaagt (1 passed). Het Lab-scherm maakt het boek dus via de
  centrale backend en de engine, met dezelfde poort.

**Bewijs:**
- `p11.log`, `p11b.log`, `p11c.log`
- `src/kinderboek/core/taxonomy.py:260-265`
- `src/kinderboek/core/books.py:119-178`, `:210-211`
- `src/kinderboek/lab/ui.py:51-53`: de actor mag leeg zijn
- `src/kinderboek/lab/views/book.py:576-584`

---

## 4. Bugs (niet hersteld)

### B1 (echte bug). Opnieuw importeren herstelt een even groot beschadigd beeldbestand niet

**Waar.** `src/kinderboek/core/filestore.py:133-135`, in `put_image`:
```python
already_stored = target.is_file() and target.stat().st_size == len(data)
if not already_stored:
    _write_atomically(target, data)
```
- Is het bestand even groot, dan wordt het niet opnieuw geschreven.
- De docstring (`:128`) belooft juist: "Bestaat exact dit bestand al, dan gebeurt er niets."
- `put_pdf` (`:146-160`) rekent de hash wel na en herstelt het bestand.

**Gevolg.** De engine geeft dit advies: "Importeer het beeld opnieuw bij Gegenereerde beelden en kies het
daarna." Het staat in `engine/checks.py:28`, wordt gebruikt in `IMAGE_PROBLEMS["file_changed"]` (`:39-40`) en
in `_changed_sources` (`engine/book.py:249`). Het advies loopt dood:
1. Opnieuw importeren zonder te archiveren wordt geweigerd als dubbel: "Dit bestand staat al in dit project
   als afbeelding #1."
2. Na archiveren levert opnieuw importeren een nieuwe rij op (#4). Die wijst naar **hetzelfde kapotte
   bestand**, want de sha256 is gelijk.
3. De export blijft geblokkeerd, en `check_integrity` meldt nu #1 én #4.
4. Alleen een bestand met andere bytes helpt.

Omdat de opslag gedeeld is, raakt dit elk project dat hetzelfde bestand gebruikt.

**Reproductie**
```
cd /tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios && D=/tmp/claude-0/s/436703486373/scratchpad/audit2/data-p12 && rm -rf "$D" && PYTHONDONTWRITEBYTECODE=1 KINDERBOEK_DATA_DIR=$D /home/user/kinderboek/.venv/bin/python p12_bug_herimport_herstelt_niet.py > p12.log
```

Uitvoer (`p12.log`):
- stap 1: bestand beschadigd met dezelfde grootte; `check_integrity` meldt "#1 ... beschadigd";
- stap 2: export tegengehouden (`image_missing`);
- stap 3a: opnieuw importeren geweigerd;
- stap 3b: nieuw beeld 4, dezelfde sha256, "bestand op schijf nu heel: False";
- stap 3c: export nog steeds tegengehouden;
- stap 3d: `check_integrity` meldt #1 en #4;
- stap 4: met een ander bestand lukt export 1.

**Bevestiging.** De geparkeerde test `tests/adversarial/test_adv_storage.py:739-743` (xfail, strict) wordt
uitgevoerd als XFAIL, met de reden "BUG: een beschadigd bestand van dezelfde grootte wordt bij opnieuw opslaan
niet hersteld (alleen de grootte wordt vergeleken)".

**Ernst.** Er komt geen verkeerde druk uit, want de hashcontrole bij de export houdt hem tegen. Wel komt de mens
in een herstelroute die doodloopt. Bovendien meldt het plan in het Lab bij een even groot beschadigd bestand
niets (`_usable` vergelijkt alleen de grootte, `engine/book.py:220-221`). De knop staat dus aan, en pas bij de
export volgt de blokkade.

### B2 (klein). Een booleaanse waarde in een getalveld verdwijnt zonder melding

**Waar.** `src/kinderboek/core/taxonomy.py:239-240`:
```python
if isinstance(value, bool) or (isinstance(value, str) and not value.strip()):
    continue
```

**Gevolg.** `save_singleton(pid, "personalization", {"child_first_name": "Sophie", "child_age": True})` wordt
geaccepteerd. De nieuwe versie heeft dan geen `child_age` meer: de vorige waarde (2.5) is zonder melding uit de
huidige versie verdwenen. Dit gaat in tegen de codeafspraak "Invoerfouten melden met `ValidationError`".
Het overslaan van lege tekst op dezelfde regel is wel bedoeld.

**Reproductie.** Stap 5 van P05; het commando staat bij S6. Uitvoer: "5 child_age=True: GEACCEPTEERD, opgeslagen als None".

**Ernst.** Laag. Het Lab stuurt via een getalveld geen boolean, maar een toekomstige API van webshop of
orchestrator kan dat wel doen.

---

## 5. Andere bevindingen

Dit zijn geen bugs, maar ze zijn wel van belang voor productiegereedheid.

| # | Bevinding | Bewijs |
|---|---|---|
| O1 | De exportpoort zit alleen in de engine. De core legt elke aangeleverde "PDF" vast, ook voor een leeg project met onbevestigde maten | P11c; `core/books.py:210-211`; `core/filestore.py:153` controleert alleen `%PDF-` |
| O2 | De drukmaten bevestigen en exporteren kan met een lege actor (`created_by=''`). In het Lab komt de actor uit de zijbalk, en die mag leeg zijn | P01, P11; `lab/ui.py:51-53`; `lab/views/book.py:485-487`, `:584` |
| O3 | Beoordelingen en open fouten tellen niet mee in de controle vóór het drukken | P08 stap 3; `engine/checks.py:74-180` leest ze niet |
| O4 | De beeldstatus heeft geen overgangsregels, en de twee Lab-schermen doen het verschillend: "Beoordelen" laat ook een afgekeurd beeld kiezen | P08 stap 2; `core/images.py:242-273`; `lab/views/review.py:168-178` tegenover `lab/views/images.py:190-199` |
| O5 | Als de scènetekst wijzigt nadat het beeld gekozen is, komt er geen waarschuwing. Het manifest legt niet vast voor welke scèneversie het beeld gemaakt is | P06 |
| O6 | Het manifest verwijst niet naar de versie van de Story Bible of de personalisatie, en niet naar een snapshot. Een export kan niet "verouderd" worden | P06; `engine/book.py:377-413` |
| O7 | De titel valt zonder melding terug op de interne projecttitel (`engine/book.py:168`). Daardoor is `title_missing` (`engine/checks.py:169-172`) in de praktijk onbereikbaar, want een projecttitel mag nooit leeg zijn (`core/_shared.py:35-42`). Ook overschrijven titel en opdracht uit de opmaak de Story Bible zonder melding | P02, P05 |
| O8 | Een boek zonder één woord verhaaltekst kan definitief worden geëxporteerd (`scene_without_text` is alleen een waarschuwing) | P05 stap 3 |
| O9 | Er is geen lengteprofiel per leeftijd. Het drukminimum van 24 pagina's botst met de 6-8 spreads voor een kind van twee. `blank_pages` adviseert "verlaag het aantal pagina's", ook als dat niet kan | P03 |
| O10 | Er is geen jobstatus en geen wachtrij. `check_integrity` meldt wees-PDF's en `.tmp-*.part` niet. Een dubbele export levert een dubbele rij | P09 |
| O11 | De projectstatus is een vrij label zonder vergrendeling. Na `completed` blijft alles te wijzigen en te exporteren, ook als het project gearchiveerd is | P11, P11b |
| O12 | Tegengehouden exportpogingen komen niet in het logboek | P11b |
| O13 | Rechtstreekse SQL kan het `project_id` van scènes, prompts en Story Bible-onderdelen veranderen, en een beeld naar een scène van een ander project verhangen. Hier staat geen trigger op | P07 |
| O14 | Ongeloofwaardige leeftijden (-3, 0, 250) worden geaccepteerd | P05 stap 5 |
| O15 | Bij de export vangt het Lab alleen `ExportBlocked` en `KinderboekError` (`lab/views/book.py:585`, `:590`). Een `OSError`, bijvoorbeeld een volle schijf bij `put_pdf`, zou als onafgevangen fout op het scherm komen. **Alleen gelezen, niet getest** | code |
| O16 | Veel vastgelegde gegevens leest de engine niet: cast (`entity_ids`), `scene_version_id`, `prompt_version_id`, beoordelingen, fouten, snapshots, referenties, prompts, `illustration_brief` en `synopsis` | grep op `src/kinderboek/engine/` |
| O17 | De bestandsopslag is gedeeld: hetzelfde bestand in twee projecten is één bestand op schijf. Er lekken geen gegevens, maar een beschadiging treft alle projecten die het bestand delen, en door B1 ook het herstel | P07, P12 |

---

## 6. Grenzen van deze meting

- **Geen browser.** Het Lab is beoordeeld op de code en op één AppTest-rooktest (1 passed in 4,46 s). Wat een
  mens in de browser ziet, is niet gemeten.
- **Geen echte drukker.** De maten zijn in elke datamap bevestigd als SIMULATIE. Of de drukker de PDF's
  accepteert, is hier niet te toetsen.
- **Geen AI.** Er is geen AI-koppeling, dus er was niets van te testen.
- **Eén gebruiker en één proces**, op de kindprocessen van P09 na. Gelijktijdig gebruik is niet gemeten.
- **Alleen Linux en Python 3.13.** Windows is niet gemeten.
- **Effen beelden.** De beelden in de probes zijn effen vlakken van 150 DPI. Daardoor komen er waarschuwingen
  `image_below_target_resolution`; waar dat vermeld staat, zijn die uit de analyse gefilterd. Het voorbeeldboek
  zelf heeft beelden van 300 DPI en geeft 0 waarschuwingen.
- **"Verhaalpagina's identiek" in P02 en P04** gebruikt opzettelijk dezelfde scèneteksten. Het toont dat de
  code op grond van het profiel niets toevoegt. Het zegt niets over de kwaliteit van de teksten.

---

## 7. Bestanden

**Probes en uitvoer.** Alles staat in `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/`:
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/REPORT.md` (dit rapport)
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/probe_fixtures.py` (meetfixtures, geen feature)
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p01_job_trace.py`, met uitvoer `p01_job_trace.log` en `p01_out.json`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p02_personalisatie_min_vs_uitgebreid.py` → `p02.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p03_tweejarige.py` → `p03.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p04_baby_en_gezinsvormen.py` → `p04.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p05_tegenstrijdig_en_ontbrekend.py` → `p05.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p06_gewijzigde_intakeversie.py` → `p06.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p07_profielisolatie.py` → `p07.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p08_afkeuren_en_gerichte_revisie.py` → `p08.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p09_onderbreking_en_hervatting.py` en `p09_child_crash.py` → `p09.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p10_manuscript_integriteit.py` → `p10.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p11_eindstatus_en_vrijgave.py` → `p11.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p11b_vergrendeling_na_afronden.py` → `p11b.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p11c_record_export_zonder_engine.py` → `p11c.log`
- `/tmp/claude-0/s/436703486373/scratchpad/audit2/scenarios/p12_bug_herimport_herstelt_niet.py` → `p12.log`

**Wegwerp-datamappen:** `/tmp/claude-0/s/436703486373/scratchpad/audit2/data-{jobtrace,p02,p03,p04,p05,p06,p07,p08,p09,p10,p11,p11b,p11c,p12}/`
en `/tmp/claude-0/s/436703486373/scratchpad/audit2/pytest-tmp/`.

**Belangrijkste gelezen broncode:**
- `/home/user/kinderboek/src/kinderboek/demo_book.py`
- `/home/user/kinderboek/src/kinderboek/engine/book.py`
- `/home/user/kinderboek/src/kinderboek/engine/checks.py`
- `/home/user/kinderboek/src/kinderboek/engine/layout.py`
- `/home/user/kinderboek/src/kinderboek/engine/typeset.py`
- `/home/user/kinderboek/src/kinderboek/engine/pdf.py`
- `/home/user/kinderboek/src/kinderboek/engine/printspec.py`
- `/home/user/kinderboek/src/kinderboek/core/books.py`
- `/home/user/kinderboek/src/kinderboek/core/images.py`
- `/home/user/kinderboek/src/kinderboek/core/filestore.py`
- `/home/user/kinderboek/src/kinderboek/core/taxonomy.py`
- `/home/user/kinderboek/src/kinderboek/core/projects.py`
- `/home/user/kinderboek/src/kinderboek/core/backend.py`
- `/home/user/kinderboek/src/kinderboek/lab/views/book.py`
- `/home/user/kinderboek/src/kinderboek/lab/views/review.py`
- `/home/user/kinderboek/src/kinderboek/lab/views/images.py`
- `/home/user/kinderboek/src/kinderboek/lab/views/overview.py`
- `/home/user/kinderboek/src/kinderboek/lab/ui.py`
