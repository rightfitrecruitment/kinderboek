# Ontwerp: de autonome productie-engine

> Status: ONTWERP, versie 2 (19-12-2026), bijgewerkt na twee onafhankelijke tegenlezingen (inhoud INH-01..22,
> techniek T1..T17; wat is overgenomen en wat afgewezen: §15). Bouwtekening voor de rondes 3 tot en met 8.
> Basis: hoofdtak `514ce39` (19-12-2026 14:17 UTC, ronde 1 eenheid `integriteit-services`), migraties 0001 t/m
> 0004, de werkboom van L1 (`wt/opmaak-typografie`, commit `98e44e2`, nog niet gemerged) en de opdracht van de
> tweede eenheid van ronde 1 (`integriteit-export`, bezig: om 15:01 UTC stond haar migratie
> `0005_export_attempts.sql` nog niet gecommit in de werkboom). Wat over ronde 1 is aangenomen staat in §14; de
> eindcontrole van deze versie staat in §16 punt 4.
> Proza Nederlands; namen van tabellen, kolommen, functies en klassen Engels. Sleutels veranderen nooit.
> Bouwstand (20-12-2026): ronde 3 en 4 zijn gebouwd. Waar de code afwijkt of meer heeft, gaat de code voor; de bewuste
> afwijkingen staan aan het eind van §16 (ronde 3, over bijlage A) en aan het eind van §15 (ronde 4).
> **Standaard V2 (26-12-2026):** `docs/STANDAARD-V2.md` gaat vóór dit ontwerp. Wat daardoor verandert, staat in §17;
> zegt een ouder deel hieronder iets anders, dan geldt §17.

## 0. Leeswijzer, basis en bewijslabels

### 0.1 Wat dit document vastlegt

| Wat | Waar |
|---|---|
| Lagen, modules, importregels | §1 |
| Datamodel, JSON-vormen, wat de database afdwingt | §2 en bijlage A (de volledige migratie) |
| Statusmachines | §3 |
| Publieke klassen en functies per module, met signaturen | §4 |
| De 17 stappen van de opdracht → pijplijn, documenten, tabellen | §5 |
| Hervatten, idempotentie, budget, reservemodel, gelijktijdigheid | §6 |
| `engine/standards/` en de testprofielen | §7 |
| Mockgedrag en het scripten van fouten | §8 |
| Pakketten, rondes, merge-volgorde, eigenaars van gedeelde bestanden | §9 |
| Eisentabel §4-15 van de opdracht | §10 |
| Risico's, open beslissingen, wat niet te bewijzen is | §11-13 |
| Aannames over ronde 1 | §14 |
| Afwijkingen van het contract (en afgewezen bevindingen) | §15 |
| Proef van het schema | §16 |
| Standaard V2: wat er vervalt en wat nu geldt | §17 |

Een bouwer leest: §0, §1, §17, de regels van zijn pakket in §9.3, en de paragrafen die daar onder "Lezen" staan.
Signaturen in §4 zijn bindend (namen, volgorde, soorten parameters, standaardwaarden).
`tests/test_interfaces.py` (pakket CTX) vergelijkt ze met de code.

### 0.2 Basis die is nagelopen

| Feit | Stand |
|---|---|
| HEAD | `514ce39` "Statusregels, slot op afgeronde projecten, strenge velden en bestandsherstel" (19-12 14:17 UTC; daarvoor `3794989`) |
| Migraties | `0001_initial.sql`, `0002_book_layout.sql`, `0003_integrity_guards.sql` (sha256 `2df188a2f53060e6a76c8ff5d94accb1c59297a3b9b22d8fa23b9fa3bd50e518`), `0004_status_rules.sql` (sha256 `c32c22b3a12f80e6de4d9f75463fe73dd1411de53a094d2793967090d47e21fc`, 14865 bytes) |
| Back-up | `Backend.create_backup`, `verify_backup`, `restore_backup`; bestanden via `_referenced_files(conn)` in `core/backend.py` |
| Controle | `Backend.check_integrity()` = SQLite-controle + `schema_problems` + bestanden + verwijzingen tussen projecten + resten |
| Transacties | `Database.write()` = `BEGIN IMMEDIATE`, `timeout=30.0`, WAL; `foreign_keys` en `recursive_triggers` aan |
| Engine | `ENGINE_VERSION = 3` op de hoofdtak, `4` in de werkboom van L1 |
| Ronde 1 | `integriteit-services` (statusovergangen, veldtypen, alleen-lezen bij voltooid, bestandsherstel): gecommit in `514ce39`, 573 tests geslaagd; wat het commitbericht open laat: A23. `integriteit-export` (exportpogingen, soort `final`): bezig, nog niets gecommit (15:01 UTC: `0005_export_attempts.sql` in de werkboom, A10-A13) |
| Werkboom (19-12 14:47 UTC) | gelijk aan `514ce39` op dit document na. De proef en de suites van §16 draaiden op een kopie waarvan elk bestand gelijk is aan `514ce39`; de exportpogingen bestaan nog niet (stand-in, §16). Om 15:01 UTC kwam daar de nog niet gecommitte `0005_export_attempts.sql` van de export-eenheid bij |

### 0.3 Bewijslabels

Drie labels, overal dezelfde sleutels en teksten (`taxonomy.EVIDENCE_LABELS`, pakket S0):

| Sleutel | Label | Betekenis |
|---|---|---|
| `proven` | Aantoonbaar werkend | Gemeten op echte codepaden: tests, of een deterministische controle op echte uitvoer |
| `simulated` | Gesimuleerd | Uitkomst van een mockprovider of van een gesimuleerd antwoord van een provider |
| `unproven_quality` | Productkwaliteit onbewezen | Hangt af van echte modellen en menselijk oordeel: artistieke kwaliteit, trefzekerheid van de visuele QA op echte beelden, kosten, drukgeschiktheid |

Elk document (`artifacts`), elke QA-uitkomst (`qa_results`) en elke verbeterkandidaat draagt een `basis`
(`deterministic` | `model_judgement` | `simulated` | `human`) en een `is_mock`. Het label volgt uit de basis:

```python
def evidence_label(is_mock: bool, basis: str) -> str:   # core/taxonomy.py (S0)
    # 'simulated' -> 'simulated'; 'model_judgement' -> 'unproven_quality';
    # 'deterministic' en 'human' -> 'proven'
def evidence_note(basis: str) -> str:                    # core/taxonomy.py (S0)
    # 'human' -> "Menselijk besluit (zegt niets over kwaliteit)"; anders ''
```

Bij `human` betekent `proven` alleen: het besluit is aantoonbaar vastgelegd. Elk scherm en rapport dat het label
toont, toont ernaast `evidence_note(basis)` (rooktest LAB: een geaccepteerde bevinding toont die tekst).
`is_mock` staat er los naast: een deterministische controle op een mockbeeld is `proven` voor de controle, het beeld
zelf is MOCK. Schermen, manifesten en rapporten tonen beide. De database dwingt af: `simulated` ⇒ `is_mock = 1`,
`model_judgement` ⇒ `is_mock = 0`.

### 0.4 Woorden

| In dit document | In de code | Betekenis |
|---|---|---|
| productie | `production_jobs` | één productierun voor één intakeversie van één project |
| stap | `production_steps` | de huidige stand van (productie, `step_key`, `scope`) |
| uitvoering | `step_runs` | één poging om een stap uit te voeren (geschiedenis) |
| aanroep | `provider_calls` | één aanroep van een provider (mock of echt): het grootboek (ledger) |
| document | `artifacts` | een versie van een JSON-document van de keten |
| de engine als actor | `actor = "engine:<runner>"` | de database weigert die naam waar een mens moet beslissen |

## 1. Lagen, modules en importregels

### 1.1 Modules

| Laag | Map | Nieuw in dit ontwerp | Verantwoordelijkheid |
|---|---|---|---|
| core | `src/kinderboek/core/` | `canonical.py`, `production.py`, `ledger.py`, `artifacts.py`, `improvements.py`, `intake.py`, `references.py`, `qa.py`, `decisions.py`, `rooms.py` (§17); migratie `NNNN_production_engine.sql` | alle SQL, alle bestanden, alle regels die de opslag bewaakt |
| services | `src/kinderboek/services/` | `types.py`, `base.py`, `mock.py`, `painter.py`, `faults.py`, `pricing.py`, `settings.py`, `testing.py`, `classify.py`, `claude.py`, `google_image.py`, `openai_image.py` (§17) | interfaces van providers, mocks, echte adapters, prijzen, instellingen uit de omgeving |
| engine | `src/kinderboek/engine/` | `context.py`, `gateway.py`, `providers.py`, `standards/`, `intake.py`, `personalization.py`, `storybrief.py`, `storybible.py`, `story.py`, `manuscript.py`, `editorial.py`, `storyboard.py`, `promptcompiler.py`, `references.py`, `illustration.py`, `autorevise.py`, `visualqa.py`, `bookflow.py`, `bookreview.py`, `feedback.py`, `rooms.py` en `plates.py` (§17) | productielogica per stap; geen SQL, geen eigen opslag |
| orchestrator | `src/kinderboek/orchestrator/` | `__init__.py`, `pipeline.py`, `runner.py`, `api.py`, `__main__.py` | volgorde, status, reservering, hervatten, ingangen, CLI |
| lab | `src/kinderboek/lab/views/` | `production.py`, `new_production.py`, `masters.py`, `improvements.py`, `qa_labels.py` | alleen schermen |
| data | `src/kinderboek/profiles/` | `__init__.py`, `data/*.json` | de zes fictieve testprofielen, elk bevestigd en oorspronkelijk |
| demo | `src/kinderboek/demo_production.py` | | `python -m kinderboek.demo_production` |

### 1.2 Importregels (afgedwongen door `tests/test_layers.py`, AST)

| Module | Mag importeren | Mag niet importeren |
|---|---|---|
| `kinderboek.core` | stdlib, Pillow | engine, orchestrator, services, lab, streamlit |
| `kinderboek.services` | stdlib, Pillow; lazy `anthropic`, `google.genai`, `openai`, `httpx2` (alleen in `claude.py`, `google_image.py`, `openai_image.py`, `classify.py`) | core, engine, orchestrator, lab, streamlit |
| `kinderboek.engine` | core, services, engine, profiles, stdlib, Pillow, reportlab, pypdf | orchestrator, lab, streamlit; geen `sqlite3` |
| `kinderboek.orchestrator` | engine, core, services, profiles | lab, streamlit; geen `sqlite3` |
| `kinderboek.lab` | orchestrator, engine, core, profiles, streamlit | `sqlite3`, services (behalve `services.types` voor weergave) |
| `kinderboek.profiles` | stdlib | alles van kinderboek |

`engine/context.py` importeert core-typen alleen onder `TYPE_CHECKING`. Mock-responders staan in de engine; de
koppeling taak → responder maakt `engine/providers.py` (§4.8), zodat services nooit de engine importeert.

## 2. Datamodel

### 2.1 Nieuwe tabellen (DDL: bijlage A)

| Tabel | Doel | Uniek | Wat mag nog wijzigen |
|---|---|---|---|
| `intake_submissions` | bevestigde inzending: oorspronkelijke payload + sha256, contractversie, project | `(source, external_id, intake_version)` | niets |
| `production_jobs` | één productie | één niet-afgeronde per project | `status`, `status_reason`, `status_detail`, lease, `updated_at`, `finished_at`, `is_archived` |
| `production_job_configs` | versies van de instellingen van een productie, met budget en goedkeurder | `(job_id, version_no)` | niets |
| `project_budgets` | versies van het budget van een project voor al zijn echte producties samen; alleen een mens zet het | `(project_id, version_no)` | niets |
| `production_steps` | huidige stand per stap | `(job_id, step_key, scope)` | `status`, `status_reason`, `input_fingerprint`, `outputs`, `updated_at` |
| `step_runs` | elke uitvoering | `(step_id, run_no)`; één `running` per stap | alleen afronden (eenmalig) |
| `provider_calls` | grootboek van elke aanroep; ook de cache voor hervatten | `(idempotency_key, request_hash, attempt_no)`; één reserve per mislukte aanroep | alleen afronden (eenmalig) |
| `artifacts` | versies van documenten, met de productie waarin ze ontstonden (`job_id`) | `(project_id, kind, scope, version_no)`, doorlopend genummerd | niets |
| `qa_results` | elke uitkomst van een controle (ook zonder beeld) | — | niets |
| `qa_labels` | oordeel van een mens over een uitkomst, of een gemiste fout | — | niets |
| `book_reviews` | beoordeling van het boek door een mens (vaste interface) | — | niets |
| `brand_masters` | merkmasters (globaal), versies | `(master_key, version_no)`; één `released` per master | status en de velden van vrijgeven/intrekken |
| `room_plates` (migratie 0007, §17.5) | goedgekeurde kamerplaten voor alle boeken (globaal), versies | `(plate_key, version_no)`; één `released` per plaat | status en de velden van vrijgeven/intrekken |
| `project_references` | referenties van één project met rol en versie | `(project_id, ref_key, version_no)` | status, besluit, `is_archived` |
| `improvement_candidates` | kandidaatverbeteringen van het systeem | — | status, besluit, `test_evidence`, `is_archived` |

Bestaande tabellen: `issues` krijgt `check_id TEXT NOT NULL DEFAULT ''` (onveranderlijk). De exportsoorten komen
op de exportpogingen van ronde 1 (deel 8 van de migratie, aannames A10-A13). Alle bestaande tabellen en services
blijven; nieuwe rijen in bestaande tabellen gaan altijd via de bestaande services.

Elke nieuwe tabel heeft de bewaking van 0003: een regel in `id_watermarks`, `<t>_no_replace`, `<t>_id_ascending`,
`<t>_id_immutable` (waar de tabel UPDATE kent), geen DELETE, geen wijziging van vastgelegde velden, en geen
verwijzing naar een ander project (deel 7). De migratie volgt de kopregel van 0003 voor nieuwe geschiedenistabellen
(trigger `id_watermarks_no_insert` weghalen, regels toevoegen, trigger letterlijk opnieuw aanmaken). Deel 9 legt
het slot van 0004 (afgerond of gearchiveerd project: de inhoud ligt vast) ook op `artifacts` en
`project_references`; productie, stappen, grootboek, QA-uitkomsten, labels en beoordelingen blijven open, zoals in
0004 de beoordelingen en exports (A21).

### 2.2 JSON-vormen

Canoniek JSON en hashes komen uit één plek: `core/canonical.py` (S0).
`canonical_json(v) = json.dumps(v, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)`.

| Kolom | Vorm |
|---|---|
| `intake_submissions.payload` | de inzending zoals ontvangen (object; §7.4 voor de vorm) |
| `production_jobs.status_detail` | `{"step_key": str, "scope": str, "message": str, "cause": str?, "questions": [...]?, "call_id": int?, "traceback": str?}`; traceback is opgeschoond (§6.7). Bij `needs_human_decision` is `cause` verplicht (CHECK): `stop_human` (STOP-MENS uit de intake), `price_unknown`, `provisional_standards` of `theme_doubt`; `decide` kiest daarop (§6.8) |
| `production_job_configs.config` | `JobConfig.to_dict()` zonder budget (§4.6); het budget staat alleen in `budget_micros` |
| `production_steps.outputs`, `step_runs.outputs` | `{"artifacts": {kind: id}, "images": [id], "prompt_version_id": int?, "export_id": int?, "reused_from_run_id": int?, ...}` |
| `step_runs.inputs` | lijst van `[kind, ref, id, sha256]` (de `InputRef`s van de uitvoering). De vingerafdruk gebruikt alleen `kind`, `ref` en `sha256`; `id` is herkomst (§6.2) |
| `step_runs.error_detail` | tekst: opgeschoonde traceback of de melding van de provider (nooit een sleutel) |
| `provider_calls.request` | samenvatting zonder bytes: `{"task", "kind", "role", "system_sha256", "messages": [{"role", "text_sha256", "chars", "images": [sha256]}], "prompt_sha256"?, "references": [{"label", "sha256"}]?, "checks": [check_id]?, "json_schema_sha256"?, "max_tokens"?, "aspect_ratio"?, "image_size"?}`; de volledige tekst staat in het document of de promptversie waarnaar `sources` wijst |
| `provider_calls.settings` | wat de adapter werkelijk meestuurde (model, max_tokens, effort, imageConfig, sdk-retries) |
| `provider_calls.response` | tekst/JSON van het antwoord (`{"text": ...}` of `{"data": ...}`); beelden in de bestandsopslag (`response_sha256`, `response_ext`, `response_bytes`) |
| `provider_calls.fallback_reason` | `{"reason_kind", "reason_error", "reason_status", "from_model", "to_model"}` (spec 04 §5.7) |
| `provider_calls.error` | `{"type", "status", "message", "request_id"}`, opgeschoond; nooit het ruwe foutobject |
| `provider_calls.usage` | `{"input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens", "images_out", "raw": {...}}` |
| `artifacts.sources` | lijst van `[kind, ref, id, sha256]`, dezelfde vorm als `step_runs.inputs` |
| `qa_results.region` | `{}` of `{"x": %, "y": %, "w": %, "h": %}` (procenten van het beeld) |
| `qa_results.evidence` | `{"measure": number?, "threshold": number?, "unit": str?, "compared_image_ids": [int]?, "call_id": int?, ...}` |
| `book_reviews.feedback` | `[{"target_type": "text"\|"scene"\|"image"\|"cover"\|"layout"\|"general", "target_id": int\|null, "comment": str}]` (database controleert de vorm) |
| `brand_masters.properties` | `{"color_mode", "has_icc", "dpi"?, "notes"?}` |
| `improvement_candidates.test_evidence` | `[{"test": str, "result": "passed"\|"failed", "commit": str?, "note": str?}]` |

### 2.3 Documentsoorten (`artifacts.kind`)

| kind | scope | basis | Hoofdsleutels van `content` | Gemaakt door |
|---|---|---|---|---|
| `intake_normalized` | '' | deterministic; `simulated`/`model_judgement` als IV-11 of IV-14 een modeloordeel gebruikte (zwakste basis) | `contract_version, submission_id, intake_version, fields{key:{state, value, source_text, markers}}, findings[{rule, effect, question_key, message}], outcome` ('pass'\|'needs_input'\|'blocked') | E-IN |
| `clarification_request` | '' | deterministic | `submission_id, questions[{rule, question_key, text, options[]}]` (hooguit één per open punt) | E-IN |
| `personalization_analysis` | '' | deterministic | `submission_id, intake_version, facts[{fact_id, question_key, source_text, value, state, fact_class, markers, confirmed_by, derived_from}], decisions[{rule, decision, about[], reason}], flags[{rule, kind, about[], effect}], rules{PL-xx: 'applied'\|'off'\|'not_applicable'}, layers{identity, lifeworld, relational, situational}, usage_route{baby_phase, child_informed, usage_moment, reveal}, address{form, pronouns}, family[{fact_id, kind, role, called_by_child, name, depicted, appearance_state}], child{name, age, age_profile}` | E-IN |
| `story_brief` | '' | deterministic | tien velden `source, emotional_context, core_theme, narrative_anchor, parent_goal, creative_space, ending_goal, visual, uncertainties_and_conditions, rejection_criteria`, elk `{text, sources[fact_id], rules[]}`; plus `open_decisions[], age_profile, length_target{spreads[], words_per_spread[]\|null}` | E-BRIEF |
| `story_concept` | '' | simulated / model_judgement | `title, premise, theme, spreads[{spread_no, function, beat, uses[fact_id]}], ending` | E-STORY2 |
| `manuscript` | '' | simulated / model_judgement | `title, subtitle, spreads[{spread_no, text, no_text_reason, image_requirement}], word_counts[], total_words, uses{spread_no:[fact_id]}, fiction[], revision_of\|null, revision_scope[]`. `subtitle` mag leeg zijn; een spread zonder tekst alleen met `no_text_reason` en `image_requirement`, en alleen als `manuscript_form` dat toestaat (standaard uit, spec 02 VR-11) | E-STORY2 |
| `editorial_review` | '' | simulated / model_judgement (+ deterministic `code_checks`) | `manuscript_artifact_id, code_checks[], criteria[{criterion, verdict ('good'\|'sufficient'\|'insufficient'), passages[{spread_no, quote}]}], findings[{finding_id, subject, spread_no, passage, observation, severity ('blocker'\|'major'\|'polish'), kind ('error'\|'preference'), scope, suggestion, image_requirement, source, status}], theme_test{central_theme, replacement, what_changes, outcome ('functional'\|'doubt'\|'decorative'), passages[]}, previous_findings[{finding_id, outcome ('resolved'\|'partly'\|'not')}], change_kinds[{spread_no, kind ('wording'\|'action'\|'recurring'), element}], pl_checks[], outcome ('passed'\|'revise'\|'needs_human'), revision_scope[]` (spec 02 §3.12, §4.5, VR-01; `subject` = `H1`-`H5`, `1`-`6`, `theme` of `length`; `spread_no` 0 = titel en ondertitel, null = heel verhaal) | E-STORY2 (met E-STORY1-functies) |
| `manuscript_lock` | '' | deterministic | `manuscript_artifact_id, manuscript_version_no, manuscript_sha256, title, subtitle, spreads[{spread_no, text, sha256, scene_id, scene_version_id, image_requirement}], editorial_review_artifact_id, impact{changed[], added[], removed[], order_changed, title_changed, change_kinds{spread_no: kind}, recurring_elements[]}` | E-STORY1 |
| `storyboard` | '' | simulated / model_judgement + deterministic checks | `lock_artifact_id, scenes[{scene_id, spread_no, brief_artifact_id, brief_sha256}], cover_brief_artifact_id, invalidation{rule_by_spread{spread_no: rule}, asked[], copied[]}, checks[]` | E-VIS1 |
| `scene_brief` | `scene:N` | idem | §5.3 | E-VIS1 |
| `cover_brief` | `cover` | idem | velden van spec 03 §7.3; `title` en `subtitle` uit de vergrendeling (code-check: gelijk) | E-VIS1 |
| `reference_plan` | '' | deterministic | `references[{ref_key, role, entity_id, views[], reason}], masters{style_master, layout_master: {key, version_no, sha256, is_mock}}` | E-REF |
| `prompt_manifest` | `scene:N` \| `cover` \| `ref:KEY` | deterministic | §5.4 | E-VIS1 |
| `image_qa_report` | `image:N` | uit de uitkomsten | `image_id, target_scope, brief_sha256, attempt, result_ids[], blocking, verdict, correction{slot, text}\|null, regression\|null` | E-ART |
| `comparative_qa_report` | '' | uit de uitkomsten | `round, groups[[image_id]], result_ids[], send_back[{scope, brief_sha256, correction{slot, text}, result_ids[]}], summary` | E-ART |
| `page_plan` | '' | deterministic | `page_target, natural_page_count, pages[{page, kind, scene_id?}], empty_pages[], below_printer_minimum, layout_version_id` | E-BOOK |
| `book_qa_report` | '' | deterministic (+ integrale beoordeling) | `export_id, fingerprint, exact_text{ok, mismatches[]}, completeness{}, fonts{}, open_findings[], integral_result_ids[], blocking` | E-BOOK |
| `review_package` | '' | deterministic | `job_id, fingerprint, review_export_id, lock_artifact_id, storyboard_artifact_id, cover{image_id, chosen_by}, findings[], accepted_findings[{result_id, label, reviewer, reason}], standards{key: {version, status}}, provisional_standards_accepted_by, engine_version, costs{}, duration_seconds, model_switches[], evidence{is_mock, labels}` | E-BOOK |
| `feedback_analysis` | `review:N` | deterministic / simulated / model_judgement | `book_review_id, items[{index, target_type, target_id, comment, class ('book'\|'system'), route ('text'\|'brief_change'\|'image_only'\|'cover_choice'\|'cover_image'\|'layout'\|'system'), scopes[], replaces_previous}]`; elk item wordt ingedeeld, bij twijfel de zwaarste route (§5.9) | E-FB |
| `revision_plan` | `review:N` | deterministic | `book_review_id, stale[[step_key, scope]], corrections[{scope, slot, text, replaces_previous}], brief_changes[{scope, comment}], text_changes[{scene_id\|null, comment}], layout_changes[{comment, font_size\|null}], cover_choice\|null, improvement_candidate_ids[]` | E-FB |
| `human_decision` | '' | human | `kind, actor, reason, status_reason, cause, data{}` (kolom `job_id` = de productie; `status_reason` en `cause` = waarom de productie stilstond toen het besluit viel, leeg als zij niet stilstond; nooit samengevoegd met een gelijk besluit) | `core/decisions.py` (O1) |

**Zwakste basis.** De `basis` van een document is de zwakste van zijn eigen bepalingen (`simulated` <
`model_judgement` < `deterministic` = `human`): zit er één oordeel van een model in, dan is het geheel `simulated`
(mock) of `model_judgement` (live). De basis van de invoer erft niet door (die staat in `sources`); elke uitkomst in
`qa_results` houdt haar eigen basis.

Een document heeft geen status: een versie verandert nooit; "geldend" is de hoogste `version_no`, en of iets is
aanvaard zegt een volgende stap (bijv. `manuscript_lock`). `ArtifactService.save` maakt geen nieuwe versie als
inhoud (sha256), `basis`, `is_mock` en `job_id` gelijk zijn aan de nieuwste versie; bij `human_decision` altijd een
nieuwe versie (twee gelijke besluiten zijn twee besluiten). Een document van een stap draagt het `job_id` van zijn
uitvoering (trigger `artifacts_same_project`); zo vindt een stap wat in deze productie is vastgelegd
(`ArtifactService.list(..., job_id=...)`, §4.2).

### 2.4 Wat de database afdwingt en wat Python afdwingt

| Regel | Database (bijlage A) | Python (eerste lijn) |
|---|---|---|
| geschiedenis niet vervangen, niet wijzigen, niet verwijderen | deel 3-4 | — |
| geen verwijzing naar een ander project | deel 7 | services controleren vooraf met een Nederlandse melding |
| inhoud van een afgerond of gearchiveerd project ligt vast (documenten, projectreferenties) | deel 9 | `_shared.require_editable` in `ArtifactService.save`, `ReferenceService.add_reference`/`set_reference_*`, `IntakeService.receive` (A5) |
| statusovergangen | deel 5 | `taxonomy.*_TRANSITIONS` + services |
| één niet-afgeronde productie per project | `ux_production_jobs_one_active` | `ProductionService.create_job` |
| betaalde aanroep alleen met nieuwste instellingen + menselijke goedkeurder | `provider_calls_paid_needs_approval` | gateway: schakelaar, sleutel, goedkeuring |
| budget vóór de aanroep | `provider_calls_within_budget` (productie) en `provider_calls_within_project_budget` (alle echte producties van het project; zonder projectbudget geen betaalde aanroep), beide via `provider_call_costs` | `LedgerService.start_call` en gateway; ook `attempt_cap_micros` (per vraag, met herhalingen en reservemodel) en `step_caps_micros` (per `step_key`, cumulatief), alleen Python (§6.4) |
| schrijven alleen binnen een lopende uitvoering | `provider_calls_inside_running_run`, `artifacts_inside_running_run`, `qa_results_inside_running_run` | `Database.fenced(Fence(run_id, owner))` om `step.run(ctx)`: elke transactie in dat blok controleert eerst uitvoering en lease, ook bij beelden, opmaak en export via de bestaande services (§6.6) |
| een besluit van een mens hoort bij een productie | CHECK op `artifacts` (`human_decision`: `job_id`, basis `human`, geen `engine:`); CHECK `status_detail.cause` bij `needs_human_decision` | `DecisionService` (`core/decisions.py`, §4.2) |
| reservemodel alleen na technische storing, ander model | `provider_calls_fallback_only_technical` | gateway |
| geweigerde vraag nooit opnieuw | `provider_calls_never_resend_rejected` | `LedgerService.was_rejected` |
| mock en echt niet door elkaar | `provider_calls_mode_guard` | `JobConfig.from_dict`, `build_provider_set` |
| beoordeling door een mens, vorm van feedback | `book_reviews_rules` | `BookService.record_review` (L2) |
| beoordeling alleen bij een review-PDF van die versie | `book_reviews_needs_review_export` | L2 |
| vrijgeven alleen met geldige goedkeuring | `book_exports_kind_rules` | `engine.export_output` (L2), voor elk project |
| drukklaar alleen met bevestigde maten (+ goedkeuring na een beoordeling) | `book_exports_kind_rules` | L2: altijd goedkeuring, ook zonder eerdere beoordeling |
| wachten op beoordeling alleen met review-PDF van deze productie | `production_jobs_output_requirements` (zwak: op tijd) | O1/E-BOOK: de fingerprint van het reviewpakket |
| afronden alleen met vrijgegeven boek van de goedgekeurde versie | `production_jobs_output_requirements` | E-BOOK `RELEASE_STEP` |
| merkmaster alleen door een mens | CHECK op `imported_by/released_by/retired_by`, `master_key NOT LIKE 'MOCK%'` | `ReferenceService` |
| projectreferentie `approved` alleen door een mens | CHECK `decided_by NOT LIKE 'engine:%'` | `ReferenceService` |
| verbetering vrijgeven alleen door een mens met testbewijs | CHECK's op `improvement_candidates` | `ImprovementService` |
| lease: overnemen alleen als verlopen | — (geen klok in triggers) | `ProductionService.acquire_lease` (voorwaardelijke UPDATE) |

### 2.5 Taxonomie van S0 (`core/taxonomy.py`)

S0 voegt toe (sleutel → Nederlands label, of tuple; de waarden zijn precies de CHECK-lijsten van bijlage A;
`tests/test_schema_production.py` vergelijkt ze):

`JOB_MODES`, `JOB_STATUSES`, `JOB_STATUS_REASONS` (per status), `JOB_TRANSITIONS`, `STEP_KEYS`, `STEP_STATUSES`,
`STEP_TRANSITIONS`, `STEP_RUN_STATUSES`, `CALL_KINDS`, `CALL_STATUSES`, `CALL_OUTCOMES`, `CALL_FAILURE_KINDS`,
`FALLBACK_REASON_KINDS` (de drie `temporary*`), `ARTIFACT_KINDS`, `EVIDENCE_BASES`, `EVIDENCE_LABELS`,
`evidence_label()`, `QA_LEVELS`, `QA_TARGET_TYPES`, `QA_OUTCOMES`, `QA_SEVERITIES` (`critical`, `reject`, `signal`),
`QA_SEVERITY_TO_ISSUE` (`critical→high`, `reject→medium`, `signal→low`), `QA_CERTAINTIES`, `QA_LABELS`,
`BOOK_REVIEW_DECISIONS`, `FEEDBACK_TARGET_TYPES`, `MASTER_ROLES`, `MASTER_STATUSES`, `MASTER_TRANSITIONS`,
`REFERENCE_ROLES` (tabelrollen), `PROMPT_REFERENCE_ROLES` (`STYLE_MASTER`, `LAYOUT_MASTER`, `CHARACTER`,
`LOCATION`, `OBJECT`, `PREVIOUS_SPREAD`), `REFERENCE_STATUSES`, `REFERENCE_TRANSITIONS`, `IMPROVEMENT_TARGETS`,
`IMPROVEMENT_STATUSES`, `IMPROVEMENT_TRANSITIONS`, `EXPORT_KINDS` (`final` "Drukklaar bestand", `review`
"Review-PDF", `released` "Vrijgegeven boek"), `DECISION_KINDS` (`raise_budget`, `set_project_budget`,
`approve_paid_calls`, `set_price_cap`, `accept_provisional_standards`, `retry`, `accept_findings`,
`resolve_open_decision`, `choose_cover`; alleen Python, geen CHECK), `NEEDS_HUMAN_CAUSES` (`stop_human`,
`price_unknown`, `provisional_standards`, `theme_doubt`; = de CHECK op `status_detail`), de sleutels van de redactie
uit spec 02 VR-01 (`EDITORIAL_SEVERITIES` `blocker`/`major`/`polish` met `EDITORIAL_SEVERITY_TO_QA`
`blocker→critical`, `major→reject`, `polish→signal`; `FINDING_KINDS` `error`/`preference`; `EDITORIAL_OUTCOMES`
`passed`/`revise`/`needs_human`; `CRITERION_VERDICTS` `good`/`sufficient`/`insufficient`; `THEME_OUTCOMES`
`functional`/`doubt`/`decorative`), `CHANGE_KINDS` (`wording`, `action`, `recurring`), `FEEDBACK_ROUTES` (§5.9),
`evidence_note()`, `ENGINE_ACTOR_PREFIX = "engine:"`, `MOCK_GENERATOR_PREFIX = "mock:"` en alle nieuwe
`EVENT_LABELS`:

`job.created`, `job.status_changed`, `job.lease_taken`, `job.lease_renewed`, `job.config_added`, `job.archived`,
`job.recovered`, `project.budget_set`, `decision.recorded`, `qa.issues_resolved`, `step.created`,
`step.status_changed`, `run.started`, `run.finished`, `ledger.call_started`,
`ledger.call_finished`, `ledger.call_unknown_outcome`, `ledger.model_switched`, `artifact.saved`, `intake.received`,
`intake.refused`, `master.imported`, `master.released`, `master.retired`, `reference.added`,
`reference.status_changed`, `reference.archived`, `qa.results_recorded`, `qa.labelled`, `improvement.proposed`,
`improvement.status_changed`, `improvement.archived`, `book.reviewed`, `book.output_exported`.

Gaat een sleutel die L2 nodig heeft (exportsoorten, kaftinstellingen) al in S0, dan neemt L2 hem over en voegt hem
niet opnieuw toe. Bestaat een sleutel al na ronde 1, dan vult S0 hem aan in plaats van hem opnieuw te definiëren;
de sleutels en labels van ronde 1 blijven. Verwacht (werkboom van de export-eenheid, 15:10 UTC, nog niet gecommit):
`EXPORT_KINDS` met alleen `final`, `EXPORT_ATTEMPT_STATUSES`, `BLOCKING_ISSUE_SEVERITIES`,
`BLOCKING_REVIEW_VERDICTS` en de events `book.export_started`, `book.export_blocked`, `book.export_failed`; S0 voegt
dan aan `EXPORT_KINDS` alleen `review` en `released` toe.

## 3. Statusmachines

De overgangen staan als gegevens in `core/taxonomy.py` (S0) en als trigger in de database (deel 5). Services
weigeren eerst, met een Nederlandse `ValidationError`; de trigger is het vangnet.

### 3.1 Productie (`production_jobs.status`)

| Van | Naar | Wie / wanneer | `status_reason` |
|---|---|---|---|
| (nieuw) | `queued` | `create_job` (vanuit `submit_questionnaire`) of `supersede` | '' |
| `queued` | `running` | `acquire_lease` | '' |
| `queued` | `cancelled` | `cancel_job`; nieuwere intakeversie (`supersede`) | `cancelled_by_human` / `superseded` |
| `running` | `queued` | runner geeft de reservering terug (`max_steps`, stoppen) | '' |
| `running` | `needs_input` | een stap eindigt `waiting_input` | `clarification_needed` / `brief_open_decision` |
| `running` | `blocked` | een stap eindigt `blocked` of `failed` | zie hieronder |
| `running` | `awaiting_human_review` | `await_review` geslaagd; vereist review-PDF van deze productie | '' |
| `running` | `completed` | `release` geslaagd; vereist vrijgegeven boek van de goedgekeurde versie | '' |
| `running` | `cancelled` | runner ziet een nieuwere intakeversie (na de lopende stap; `supersede`) | `superseded` |
| `needs_input` | `queued` | `decide(resolve_open_decision)` | '' |
| `needs_input` | `cancelled` | antwoord = nieuwe intakeversie; of `cancel_job` | `superseded` / `cancelled_by_human` |
| `blocked` | `queued` | `decide(...)` | '' |
| `blocked` | `cancelled` | `cancel_job`; nieuwere intakeversie | idem |
| `awaiting_human_review` | `approved` | `submit_review(approved)`; vereist: laatste beoordeling = goedkeuring | '' |
| `awaiting_human_review` | `revision_requested` | `submit_review(changes_requested)`; vereist: laatste = wijzigingen gevraagd | '' |
| `awaiting_human_review` | `queued` | `resume_job` na een handmatige wijziging in het Lab (boek opnieuw samenstellen); `decide(choose_cover)` | '' |
| `awaiting_human_review` | `cancelled` | `cancel_job`; nieuwere intakeversie | idem |
| `revision_requested`, `approved` | `running` | `acquire_lease` | '' |
| `revision_requested`, `approved` | `cancelled` | idem | idem |
| `completed`, `cancelled` | — | eindtoestand; alleen `is_archived` kan nog | |

Redenen bij `blocked`: `paid_calls_disabled`, `credentials_missing`, `budget_exceeded`, `provider_unavailable` (na
herhalingen en reservemodel), `provider_rejected` (weigering of blokkade; nooit opnieuw verstuurd),
`provider_needs_human` (`stop_and_ask_human`, `permanent`, mislukte uitvoer na de grens), `editorial_not_passed`,
`visual_qa_not_passed`, `master_missing` (alleen live), `book_check_failed`, `sensitive_content` (IV-14),
`needs_human_decision` (met `status_detail.cause`: `stop_human` = STOP-MENS uit de intake, `price_unknown`,
`provisional_standards`, `theme_doubt` = de themavervangingstest blijft twijfel), `internal_error` (traceback in
`status_detail`; hervatbaar; ook een standaardbestand dat niet bij zijn sha256 past, R16). Verlaten van `running`
kan alleen zonder lopende stap. CHECK's: `running` ⇔ lease; `completed`/`cancelled` ⇔ `finished_at`; archiveren
alleen in een eindtoestand; `needs_human_decision` ⇒ een bekende `cause`. Een wijziging ná de goedkeuring
blokkeert niet: `release` stelt het boek opnieuw samen en de productie wacht weer op beoordeling (§5.7).

### 3.2 Stap (`production_steps.status`)

| Van | Naar | Wanneer |
|---|---|---|
| `pending` | `running` | `start_run` (alleen binnen een lopende productie) |
| `pending` | `skipped` | `skip_step` (scène vervalt, referentie niet meer nodig) |
| `running` | `succeeded` / `failed` / `blocked` / `waiting_input` | `complete_run` (eerst de uitvoering afronden, zelfde transactie) |
| `running` | `pending` | `recover_interrupted` |
| `succeeded` | `stale` | `mark_stale` (invoer kan veranderd zijn) |
| `stale` | `running` | opnieuw; is de vingerafdruk gelijk, dan eindigt de uitvoering direct `succeeded` met `reused_from_run_id` |
| `stale` | `pending` / `skipped` | `reset_step` / `skip_step` |
| `failed`, `blocked`, `waiting_input` | `pending` / `stale` / `skipped` | `reset_step` na een besluit; `mark_stale`; `skip_step` |
| `skipped` | `pending` | opnieuw nodig (`ensure_steps` voor een scène die terugkomt) |

`mark_stale` is een filter: het zet alleen `succeeded`, `failed`, `blocked` en `waiting_input` op `stale` en laat
`pending`, `running`, `stale` en `skipped` ongemoeid. Een overgeslagen stap wordt dus nooit vanzelf uitvoerbaar
(de database weigert `skipped → stale`).

`succeeded` vereist een vingerafdruk van 64 tekens. Pogingen, kosten en duur van een stap worden afgeleid uit
`step_runs` en `provider_calls` (`ProductionService.job_summary`), niet opgeslagen.

### 3.3 Uitvoering en aanroep

| Tabel | Van | Naar |
|---|---|---|
| `step_runs` | `running` | `succeeded`, `failed`, `blocked`, `waiting_input`, `interrupted` (eenmalig; daarna onveranderlijk) |
| `provider_calls` | `started` | `succeeded` (`ok`/`image`), `failed` (`no_image`/`truncated`/`malformed`/`unexpected`/`error`), `rejected` (`refusal`/`blocked`), `unknown_outcome` (`error`/`interrupted`, `possibly_paid = 1`) |

### 3.4 Exportsoorten (`book_exports.kind`, op de pogingen van ronde 1)

| Sleutel | Label | Voorwaarden | Nooit nodig |
|---|---|---|---|
| `review` | Review-PDF | een boek (minstens één scène met tekst); fingerprint (64 hex); kaft + binnenwerk in leesvolgorde in één PDF; zonder gekozen kaft een plaatshouder "Nog geen kaft gekozen"; bij mockinhoud (afgeleid uit de inhoud, N9) op elke pagina "MOCK - geen echte productie"; elke melding uit `notices` (bijv. "Gemaakt met voorlopige standaarden") op elke pagina | bevestigde maten, goedkeuring |
| `released` | Vrijgegeven boek | de laatste beoordeling is een goedkeuring van precies deze fingerprint; een gekozen kaft; geen blokkerende fout behalve onbevestigde maten en het paginaminimum; geen open ernstige fout van een beeld **dat in het boek staat** (de gekozen scènebeelden en `layout["cover"]["image_id"]`; fouten van mislukte pogingen tellen niet, A16); MOCK en `notices` zoals bij `review` | bevestigde maten |
| `final` | Drukklaar bestand | als `released` én bevestigde maten én aantal pagina's ≥ minimum van de drukker én alle controles voor het drukken; nooit van mockinhoud; niet als het laatste `released` boek `notices` heeft (O-25) | — |

Een poging wordt altijd vastgelegd (ook geblokkeerd, met redenen). Een export is onveranderlijk; een nieuwe
vervangt nooit een oude.

### 3.5 Projectreferenties (`project_references.status`)

| Van | Naar | Wie |
|---|---|---|
| `candidate` | `provisional` | engine, na geslaagde controle (voorlopige canon) |
| `candidate` | `approved` | mens |
| `candidate` | `rejected` | engine (controle mislukt) of mens |
| `provisional` | `approved` | mens |
| `provisional` | `rejected` | mens, of engine met reden (latere vergelijkende controle) |
| `approved` | `rejected` | mens |

### 3.6 Merkmasters (`brand_masters.status`)

| Van | Naar | Wie |
|---|---|---|
| (import) | `imported` | mens (`imported_by`, `source_note` verplicht) |
| `imported` | `released`, `retired` | mens |
| `released` | `retired` | mens |

Eén `released` per `master_key`. Een sleutel die met `MOCK` begint, kan niet in deze tabel. De engine schrijft
hier nooit.

### 3.7 Verbeterkandidaten (`improvement_candidates.status`)

| Van | Naar | Wie |
|---|---|---|
| (nieuw) | `proposed` | engine (E-FB) of mens |
| `proposed` | `testing`, `rejected` | mens |
| `testing` | `released` (met `test_evidence`), `rejected`, `proposed` | mens |

Een kandidaat verandert zelf niets aan prompts, regels, masters of standaarden. Vrijgeven registreert alleen het
besluit; de wijziging zelf is een nieuwe standaardversie of templateversie via een gewone commit met tests.

### 3.8 Project (volgt de productie)

De projectstatus wisselt in **dezelfde transactie** als de productie (C1, `core/projects.py:apply_job_status`,
met de overgangen van `taxonomy.PROJECT_STATUS_TRANSITIONS`, A6): `queued`/`running`/`needs_input`/`blocked`/
`revision_requested` ⇒ `in_production` (vanuit `draft` bij de eerste `acquire_lease`, vanuit `in_review` bij een
revisie of een vervangende productie); `awaiting_human_review`/`approved` ⇒ `in_review`; `completed` ⇒ `completed`
(eerst de productie, dan het project, zelfde transactie); `cancelled` laat het project staan. Wat ertussen een
stap overslaat (bijv. `draft` → `in_review`) loopt de toegestane overgangen af. `ProductionService.reconcile`
herstelt een verschil idempotent (bijv. na een handmatige wijziging in het Lab). Een afgerond project gaat nooit
vanzelf terug: heropenen blijft een handeling van een mens met reden (`PROJECT_REOPEN`). Een voltooid of
gearchiveerd project krijgt geen nieuwe inzending en geen schrijfbewerking op de inhoud (A5).

## 4. Modules en publieke signaturen

### 4.0 Afspraken die voor alle signaturen gelden

- Elke schrijvende methode van een core-service = één transactie (`with self._db.write() as conn:`) + één regel in
  `events` via `record_event`. Lezen via `self._db.read()`. Geen verbinding buiten de service.
- Een service geeft bevroren dataclasses terug, gedefinieerd in **haar eigen module** (afwijking D6): JSON-kolommen
  komen terug als `dict`/`list`, `0/1` als `bool`. `core/models.py` krijgt alleen wat L2 toevoegt.
- Invoerfouten: `ValidationError` met Nederlandse tekst. Niet gevonden: `NotFoundError`. Nieuw (C1):
  `class ConflictError(KinderboekError)` voor een reservering die een ander heeft of een stand die intussen veranderde.
- `actor`/`reviewer`/`imported_by`/`decided_by`: waar de database een mens eist, is de parameter verplicht en
  weigert Python eerst een naam die met `taxonomy.ENGINE_ACTOR_PREFIX` (`"engine:"`) begint.
- Een stap noemt een (stap, scope)-paar als `tuple[str, str]`; er is geen aparte klasse.
- Tijd: `core.db.utc_now()`; tests geven waar nodig `now: str` mee.

### 4.1 `core/canonical.py` (S0)

```python
def canonical_json(value: Any) -> str        # json.dumps(sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
def sha256_text(text: str) -> str            # sha256 over UTF-8, 64 kleine hexadecimale tekens
def sha256_bytes(data: bytes) -> str
def sha256_json(value: Any) -> str           # sha256_text(canonical_json(value))
```

### 4.2 Core: productie (C1), documenten (CTX), grootboek (EF), besluiten (O1), verbeterkandidaten (E-FB)

Vijf modules, vijf bouwers (zo blijven de pakketten binnen de omvang van §9): `core/production.py`, de
projectovergang in `core/projects.py`, de afscherming in `core/db.py` en de koppeling in `core/backend.py` bouwt C1
(ronde 4), `core/artifacts.py` bouwt CTX (ronde 4, naast `StepContext` dat erop leunt), `core/ledger.py` bouwt EF
(ronde 5, naast de gateway, de enige schrijver), `core/decisions.py` bouwt O1 (ronde 5, naast de ingangen die hem
aanroepen) en
`core/improvements.py` bouwt E-FB (ronde 6, de enige maker van kandidaten). `ModelSwitch` staat in
`core/production.py`, omdat `JobSummary` hem gebruikt; `core/ledger.py` importeert hem van daar.

**Bouwstenen op een open verbinding.** Wat `core/decisions.py` in één transactie combineert, bestaat in de module
van de eigenaar ook als functie `<methode>_in(conn, ...)`: dezelfde controles en events, zonder eigen transactie.
De methode zelf is `with self._db.write() as conn: return <methode>_in(conn, ...)`. Nodig zijn:
`production.add_config_version_in`, `set_project_budget_in`, `set_status_in`, `ensure_steps_in`,
`reset_step_in`, `mark_stale_in` (C1; `mark_stale_in` voor `decide(choose_cover)`); `artifacts.save_in` (CTX);
`qa.add_label_in` (C2); `reviews.insert_review`, `reviews.set_issue_status_in` (C2); `books.record_review_in`
(L2, N10).

`core/production.py` (C1)

```python
@dataclass(frozen=True)
class JobRecord:
    id: int; project_id: int; submission_id: int; mode: str; status: str; status_reason: str
    status_detail: dict; lease_owner: str; lease_expires_at: str | None; supersedes_job_id: int | None
    is_archived: bool; created_by: str; created_at: str; updated_at: str; finished_at: str | None

@dataclass(frozen=True)
class JobConfigVersion:
    id: int; job_id: int; version_no: int; config: dict; config_sha256: str; budget_micros: int
    paid_calls_approved_by: str; change_note: str; created_by: str; created_at: str

@dataclass(frozen=True)
class ProjectBudget:
    id: int; project_id: int; version_no: int; budget_micros: int; set_by: str; note: str; created_at: str

@dataclass(frozen=True)
class StepRecord:
    id: int; job_id: int; project_id: int; step_key: str; scope: str; status: str; status_reason: str
    input_fingerprint: str; outputs: dict; created_at: str; updated_at: str

@dataclass(frozen=True)
class StepRunRecord:
    id: int; step_id: int; job_id: int; project_id: int; run_no: int; status: str; input_fingerprint: str
    inputs: list; job_config_id: int; runner: str; outputs: dict; error_kind: str; error_message: str
    error_detail: str; started_at: str; finished_at: str | None

@dataclass(frozen=True)
class JobSummary:
    job: JobRecord; config: JobConfigVersion; steps: tuple[StepRecord, ...]
    runs_per_step: dict[int, int]            # step_id -> aantal uitvoeringen
    cost_micros: int                         # som van provider_call_costs.counted_cost_micros
    mock_calls: int; live_calls: int; reused_runs: int
    model_switches: tuple["ModelSwitch", ...]
    duration_seconds: float                  # som van (finished_at - started_at) van de uitvoeringen

@dataclass(frozen=True)
class RecoveryReport:
    calls_unknown: tuple[int, ...]; runs_interrupted: tuple[int, ...]; steps_reset: tuple[int, ...]
    jobs_requeued: tuple[int, ...]

@dataclass(frozen=True)
class ModelSwitch:                 # uit provider_calls en production_job_configs (SQL hier); ledger.py importeert hem
    call_id: int | None; previous_call_id: int | None; step_key: str; scope: str; role: str
    from_model: str; to_model: str; served_model: str
    reason_kind: str               # 'temporary' | 'temporary_not_sent' | 'temporary_outcome_unknown' | 'served_model_differs' | 'config_changed'
    reason_error: str; created_at: str
    config_version_id: int | None = None   # bij 'config_changed': de instellingenversie; reason_error = change_note

class ProductionService:
    def __init__(self, db: Database) -> None
    def create_job(self, project_id: int, submission_id: int, *, mode: str, config: dict, budget_micros: int,
                   paid_calls_approved_by: str = "", supersedes_job_id: int | None = None,
                   actor: str) -> JobRecord                      # status queued + config versie 1
    def supersede(self, job_id: int, submission_id: int, *, config: dict, budget_micros: int, actor: str,
                  owner: str = "") -> JobRecord                  # één transactie: oude 'cancelled' 'superseded' (lopend: alleen met owner = lease) + nieuwe 'queued', zonder goedkeurder
    def set_project_budget(self, project_id: int, budget_micros: int, *, actor: str,
                           note: str = "") -> ProjectBudget      # nieuwe versie; alleen een mens; event 'project.budget_set'
    def project_budget(self, project_id: int) -> ProjectBudget | None   # nieuwste versie
    def get_job(self, job_id: int) -> JobRecord
    def list_jobs(self, project_id: int | None = None, *, statuses: Iterable[str] = (),
                  include_archived: bool = False) -> list[JobRecord]
    def active_job(self, project_id: int) -> JobRecord | None      # niet completed/cancelled
    def latest_config(self, job_id: int) -> JobConfigVersion
    def config_versions(self, job_id: int) -> list[JobConfigVersion]
    def add_config_version(self, job_id: int, *, change_note: str, actor: str, config: dict | None = None,
                           budget_micros: int | None = None,
                           paid_calls_approved_by: str | None = None) -> JobConfigVersion   # None = ongewijzigd
    def set_status(self, job_id: int, status: str, *, actor: str, reason: str = "",
                   detail: dict | None = None) -> JobRecord        # niet van of naar 'running' (zie lease); projectstatus mee (§3.8)
    def acquire_lease(self, job_id: int, owner: str, *, seconds: int = 900,
                      now: str | None = None) -> JobRecord | None  # None = een ander heeft een geldige lease; projectstatus mee
    def renew_lease(self, job_id: int, owner: str, *, seconds: int = 900, now: str | None = None) -> JobRecord
    def release_lease(self, job_id: int, owner: str, *, status: str, reason: str = "",
                      detail: dict | None = None) -> JobRecord     # verlaat 'running'; ConflictError als owner niet klopt; projectstatus mee
    def ensure_steps(self, job_id: int, steps: Iterable[tuple[str, str]], *, actor: str) -> list[StepRecord]
    def get_step(self, job_id: int, step_key: str, scope: str = "") -> StepRecord | None
    def list_steps(self, job_id: int) -> list[StepRecord]
    def start_run(self, step_id: int, *, input_fingerprint: str, inputs: list, job_config_id: int,
                  runner: str) -> StepRunRecord                    # stap -> running + run_no + 1
    def complete_run(self, run_id: int, *, owner: str, status: str, outputs: dict | None = None,
                     error_kind: str = "", error_message: str = "", error_detail: str = "", step_reason: str = "",
                     new_steps: Iterable[tuple[str, str]] = (), stale: Iterable[tuple[str, str]] = (),
                     skipped: Iterable[tuple[str, str]] = (), job_status: str | None = None,
                     job_reason: str = "", job_detail: dict | None = None, actor: str) -> StepRunRecord
    def mark_stale(self, steps: Iterable[int], *, reason: str, actor: str) -> list[StepRecord]   # filter (§3.2); geeft de gewijzigde terug
    def reset_step(self, step_id: int, *, reason: str, actor: str) -> StepRecord   # -> pending
    def skip_step(self, step_id: int, *, reason: str, actor: str) -> StepRecord
    def runs(self, step_id: int) -> list[StepRunRecord]
    def find_run_by_fingerprint(self, step_id: int, input_fingerprint: str) -> StepRunRecord | None  # nieuwste succeeded
    def recover_interrupted(self, *, job_id: int | None = None, now: str | None = None,
                            actor: str) -> RecoveryReport          # per productie één transactie, alleen bij een verlopen lease
    def reconcile(self, job_id: int, *, actor: str) -> JobRecord  # projectstatus volgens de productie (§3.8); idempotent
    def job_summary(self, job_id: int) -> JobSummary
    def set_archived(self, job_id: int, archived: bool, *, actor: str) -> JobRecord
```

- `complete_run` doet in **één** `BEGIN IMMEDIATE`: de uitvoering afronden (eenmalig; `ConflictError` als ze niet
  meer `running` is of `owner` niet de lease heeft), de stap op dezelfde status (`succeeded` met de vingerafdruk),
  `ensure_steps(new_steps)`, `mark_stale(stale)` (filter), `skip_step(skipped)`, en bij `job_status` de lease
  vrijgeven met die status plus de projectovergang (§3.8). Een event per onderdeel. Een crash ervoor laat alles
  zoals het was (de uitvoering wordt `interrupted` en de stap loopt opnieuw); een crash erna laat niets half.
- `acquire_lease`: één voorwaardelijke `UPDATE ... WHERE id = ? AND (status IN ('queued','revision_requested',
  'approved') OR (status = 'running' AND lease_expires_at < :now))`. Bij overname van een verlopen lease roept de
  runner eerst `recover_interrupted(job_id=...)`. Event `job.lease_taken` (details: vorige eigenaar).
- `recover_interrupted`: per productie in één `BEGIN IMMEDIATE`, en alleen als die productie **op dat moment** nog
  `running` is met `lease_expires_at < now` (anders niets: een andere runner heeft net overgenomen):
  (1) `provider_calls` met `started` van die productie → `unknown_outcome`, `outcome = 'interrupted'`,
  `failure_kind = 'interrupted'`, `possibly_paid = 1` (event `ledger.call_unknown_outcome`); (2) `step_runs`
  `running` → `interrupted` (`error_kind = 'interrupted'`); (3) `production_steps` `running` → `pending`;
  (4) productie → `queued` en de lease leeg (event `job.recovered`). Zonder `job_id`: alle producties met een
  verlopen lease, elk in een eigen transactie.
- `supersede` en `create_job` weigeren een project dat op slot staat (A5).
- `job_summary.duration_seconds` = verwerkingstijd (som van de uitvoeringen), niet de wachttijd op een mens.

`core/projects.py` (C1): `apply_job_status(conn, project_id: int, job_status: str, *, actor: str) -> str | None`
(de regels van §3.8; geeft de nieuwe projectstatus, of `None` als er niets verandert). C1 roept hem aan in
`set_status_in`, `acquire_lease`, `release_lease`, `complete_run`, `supersede` en `reconcile`.

`core/db.py` (C1): afscherming van een runner die zijn reservering kwijt is (§6.6).

```python
@dataclass(frozen=True)
class Fence:
    run_id: int; owner: str
class Database:
    # bestaand ... plus:
    @contextmanager
    def fenced(self, fence: Fence) -> Iterator[None]   # contextvar; elke write() in dit blok (deze thread) controleert
                                                       # direct na BEGIN IMMEDIATE: uitvoering 'running' én lease_owner = owner,
                                                       # anders ConflictError ("de reservering van deze productie is overgenomen")
```

`core/decisions.py` (O1, ronde 5): wat een mens beslist, in één transactie per besluit.

```python
class DecisionService:
    def __init__(self, db: Database) -> None
    def decide(self, job_id: int, kind: str, *, actor: str, reason: str,
               data: Mapping[str, Any] | None = None) -> JobRecord          # de tabel van §6.8
    def submit_review(self, job_id: int, *, decision: str, fingerprint: str, actor: str,
                      feedback: Sequence[Mapping[str, Any]] = (), note: str = "") -> "BookReview"
```

`decide` controleert soort, status en `status_detail.cause`, en schrijft dan in één `BEGIN IMMEDIATE`: het
`human_decision`-document (`job_id`, nooit samengevoegd), de gevolgen (instellingenversie, projectbudget,
`qa_labels`, afhandeling van issues, een menselijke `reviews`-rij), `reset_step` van de betrokken stap (bij
`choose_cover`: `mark_stale` van `layout`, die `succeeded` is) en de productiestatus met de projectstatus; events
`decision.recorded` plus die van de bouwstenen. `submit_review` doet
in één transactie: de beoordeling (`books.record_review_in`), de productiestatus (`approved` of
`revision_requested`), `ensure_steps` (`release` of `feedback review:N`) en de projectstatus.

`core/ledger.py` (EF, ronde 5)

```python
@dataclass(frozen=True)
class CallStart:
    project_id: int; job_id: int; step_run_id: int; job_config_id: int
    role: str                      # writer | editor | storyboard | illustrator | vision
    kind: str                      # text | image | vision
    provider: str; endpoint: str; is_mock: bool; requested_model: str
    idempotency_key: str; request_hash: str; request: dict; settings: dict
    estimated_cost_micros: int; price_ref: str = ""; attempt_no: int = 1
    is_fallback: bool = False; fallback_of_call_id: int | None = None
    fallback_reason: dict = field(default_factory=dict)

@dataclass(frozen=True)
class CallFinish:
    status: str                    # succeeded | failed | rejected | unknown_outcome
    outcome: str                   # taxonomy.CALL_OUTCOMES
    served_model: str = ""; failure_kind: str = ""; possibly_paid: bool = False
    response: dict = field(default_factory=dict)
    image: bytes | None = None; image_ext: str = ""       # gaat naar de bestandsopslag (sha256)
    stop_reason: str = ""; stop_detail: str = ""; provider_request_id: str = ""; provider_response_id: str = ""
    error: dict = field(default_factory=dict); sdk_retries: int = 0; model_stage: str = ""
    retirement_time: str = ""; sdk: str = ""; usage: dict = field(default_factory=dict)
    cost_micros: int | None = None

@dataclass(frozen=True)
class CallRecord:                  # alle kolommen van provider_calls, JSON geparseerd
    id: int; project_id: int; job_id: int; step_run_id: int; job_config_id: int; role: str; kind: str
    provider: str; endpoint: str; is_mock: bool; requested_model: str; served_model: str; is_fallback: bool
    fallback_of_call_id: int | None; fallback_reason: dict; idempotency_key: str; attempt_no: int
    request_hash: str; request: dict; settings: dict; status: str; outcome: str; failure_kind: str
    possibly_paid: bool; response: dict; response_sha256: str | None; response_ext: str | None
    response_bytes: int | None; stop_reason: str; stop_detail: str; provider_request_id: str
    provider_response_id: str; error: dict; sdk_retries: int; model_stage: str; retirement_time: str; sdk: str
    usage: dict; estimated_cost_micros: int; cost_micros: int | None; currency: str; price_ref: str
    started_at: str; finished_at: str | None

@dataclass(frozen=True)
class CostSummary:
    counted_micros: int            # wat meetelt voor het budget (view provider_call_costs)
    open_estimate_micros: int      # deel daarvan uit 'started'/'unknown_outcome'
    calls: int; mock_calls: int; live_calls: int; unknown_outcome_calls: int

from .production import ModelSwitch   # zelfde klasse, één definitie

class LedgerRefused(ValidationError):
    reason: str                    # 'budget_exceeded' | 'project_budget_missing' | 'project_budget_exceeded' | 'step_cap_exceeded'
                                   # | 'attempt_cap_exceeded' | 'paid_calls_disabled' | 'rejected_before' | 'mode_mismatch' | 'not_running'

class LedgerService:
    def __init__(self, db: Database, files: FileStore) -> None
    def start_call(self, call: CallStart, *, step_cap_micros: int | None = None,
                   attempt_cap_micros: int | None = None, actor: str) -> CallRecord
    def finish_call(self, call_id: int, result: CallFinish, *, actor: str) -> CallRecord   # eenmalig
    def get_call(self, call_id: int) -> CallRecord
    def calls(self, *, job_id: int | None = None, step_run_id: int | None = None,
              project_id: int | None = None) -> list[CallRecord]
    def find_reusable(self, project_id: int, idempotency_key: str, request_hash: str, *, is_mock: bool,
                      models: Iterable[str]) -> CallRecord | None   # nieuwste succeeded met een van deze requested_models
    def was_rejected(self, project_id: int, request_hash: str) -> CallRecord | None
    def next_attempt_no(self, idempotency_key: str, request_hash: str) -> int
    def job_costs(self, job_id: int) -> CostSummary
    def step_costs(self, job_id: int, step_key: str, scope: str = "") -> CostSummary
    def project_costs(self, project_id: int) -> CostSummary
    def model_switches(self, job_id: int) -> list[ModelSwitch]
    def response_image(self, call: CallRecord) -> bytes            # rekent de hash na; ValidationError bij afwijking
```

- `start_call` controleert vóór het schrijven (Nederlandse melding, `LedgerRefused`): de uitvoering loopt; mock/echt
  past bij `production_jobs.mode`; `job_config_id` is de nieuwste versie (de gateway leest die vóór elke aanroep
  opnieuw: een verhoging tijdens een lopende uitvoering telt meteen) en heeft bij een echte aanroep een
  goedkeurder; nooit eerder geweigerd; `counted + estimated <= budget_micros` van die versie; bij een echte aanroep
  het projectbudget (nieuwste `project_budgets`-versie, som over alle producties van het project; ook de trigger
  `provider_calls_within_project_budget`); het plafond van de stap (`step_cap_micros`: som over alle scopes en
  uitvoeringen van die `step_key` in deze productie); en het plafond per vraag (`attempt_cap_micros`: som over alle
  rijen met dezelfde `idempotency_key` en `request_hash`, herhalingen en reservemodel inbegrepen). Events:
  `ledger.call_started`, `ledger.call_finished`; bij een reservemodel of een ander gediend model bovendien
  `ledger.model_switched` (details: van, naar, gediend, reden, vorige aanroep).
- `finish_call` met `failed`, een ontvangen antwoord en onbekende kosten (`cost_micros is None`, bijv. `malformed`
  zonder `usage`): `possibly_paid = True`, zodat de schatting meetelt. Niet verstuurd (`temporary_not_sent`) blijft
  `possibly_paid = False`.
- `model_switches` geeft ook de wissels door de instellingen: een instellingenversie met een ander
  `roles.<rol>.model` dan de vorige (`reason_kind = 'config_changed'`, `call_id = None`, `config_version_id`,
  `reason_error` = `change_note`), in volgorde van tijd tussen de wissels uit de aanroepen.
- "Ander gediend model": `served_model != requested_model` en `served_model` begint niet met `requested_model + "-"`
  (een gedateerde versie van hetzelfde model is geen wissel, maar staat wel in `served_model`).

`core/artifacts.py` (CTX, ronde 4)

```python
@dataclass(frozen=True)
class ArtifactRecord:
    id: int; project_id: int; kind: str; scope: str; version_no: int; content: dict; content_sha256: str
    is_mock: bool; basis: str; sources: tuple[tuple[str, str, int | None, str], ...]   # (kind, ref, id, sha256)
    job_id: int | None; step_run_id: int | None; created_by: str; created_at: str

class ArtifactService:
    def __init__(self, db: Database) -> None
    def save(self, project_id: int, kind: str, content: dict, *, basis: str, is_mock: bool, scope: str = "",
             sources: Iterable[Sequence] = (), job_id: int | None = None, step_run_id: int | None = None,
             actor: str = "") -> ArtifactRecord
    def get(self, artifact_id: int) -> ArtifactRecord
    def latest(self, project_id: int, kind: str, scope: str = "") -> ArtifactRecord | None
    def versions(self, project_id: int, kind: str, scope: str = "") -> list[ArtifactRecord]
    def list(self, project_id: int, *, kind: str | None = None, scope: str | None = None,
             job_id: int | None = None, step_run_id: int | None = None) -> list[ArtifactRecord]
```

`save` maakt geen versie (en geen event) als `content_sha256`, `basis`, `is_mock` en `job_id` gelijk zijn aan de
nieuwste versie van (project, kind, scope); dan komt die terug. Een `human_decision` wordt nooit samengevoegd. Een
document van een stap draagt de `job_id` van zijn uitvoering en ontstaat alleen binnen een lopende uitvoering (de
database controleert beide: deel 6 en 7). Anders event `artifact.saved`. Bij een afgerond of gearchiveerd project:
`ValidationError` via `_shared.require_editable` (de database weigert het ook, deel 9).

`core/improvements.py` (E-FB, ronde 6)

```python
@dataclass(frozen=True)
class ImprovementCandidate:
    id: int; project_id: int; book_review_id: int | None; target_kind: str; target_ref: str; title: str
    description: str; basis: str; status: str; test_evidence: tuple[dict, ...]; decided_by: str
    decided_at: str | None; decision_note: str; is_archived: bool; created_by: str; created_at: str

class ImprovementService:
    def __init__(self, db: Database) -> None
    def propose(self, project_id: int, *, target_kind: str, title: str, basis: str, description: str = "",
                target_ref: str = "", book_review_id: int | None = None,
                actor: str = "") -> ImprovementCandidate     # zelfde (project, review, target_kind, target_ref, title) = bestaande terug
    def set_status(self, candidate_id: int, status: str, *, decided_by: str, note: str = "",
                   test_evidence: Sequence[dict] | None = None) -> ImprovementCandidate
    def set_archived(self, candidate_id: int, archived: bool, *, actor: str = "") -> ImprovementCandidate
    def get(self, candidate_id: int) -> ImprovementCandidate
    def list(self, *, project_id: int | None = None, status: str | None = None,
             include_archived: bool = False) -> list[ImprovementCandidate]
```

`core/backend.py` (C1, de enige eigenaar in ronde 4)

```python
class Backend:
    # bestaand ... plus, direct in __init__:
    production: ProductionService
    # modules van andere pakketten, lui (import in de eigenschap), zodat C1 zonder hen te bouwen en te testen is;
    # zolang de module niet bestaat, geeft gebruik een ImportError:
    @functools.cached_property
    def artifacts(self) -> "ArtifactService":     # CTX, ronde 4: ArtifactService(self.db)
    @functools.cached_property
    def ledger(self) -> "LedgerService":          # EF, ronde 5: LedgerService(self.db, self.files)
    @functools.cached_property
    def decisions(self) -> "DecisionService":     # O1, ronde 5: DecisionService(self.db)
    @functools.cached_property
    def improvements(self) -> "ImprovementService":   # E-FB, ronde 6: ImprovementService(self.db)
    @functools.cached_property
    def intake(self) -> "IntakeService":          # C2, ronde 4: IntakeService(self.db)
    @functools.cached_property
    def references(self) -> "ReferenceService":   # C2: ReferenceService(self.db, self.files)
    @functools.cached_property
    def qa(self) -> "QAService":                  # C2: QAService(self.db)
```

C1 breidt `_referenced_files(conn)` en `_file_problems` uit met `provider_calls.response_sha256/response_ext` en
`brand_masters.sha256/file_ext`, zodat back-up, terugzetten en `check_integrity` die bestanden meenemen.

### 4.3 Core: intake, merkmasters en referenties, QA (C2)

`core/intake.py`

```python
@dataclass(frozen=True)
class IntakeSubmission:
    id: int; project_id: int; source: str; external_id: str; intake_version: int; contract_version: str
    payload: dict; payload_sha256: str; received_by: str; received_at: str

@dataclass(frozen=True)
class IntakeReceipt:
    submission: IntakeSubmission
    created: bool                   # False: precies deze inzending (zelfde identiteit en hash) bestond al
    project_created: bool

class IntakeService:
    def __init__(self, db: Database) -> None
    def receive(self, *, source: str, external_id: str, intake_version: int, contract_version: str,
                payload: dict, title: str, actor: str) -> IntakeReceipt
    def get(self, submission_id: int) -> IntakeSubmission
    def latest(self, project_id: int) -> IntakeSubmission | None
    def for_identity(self, source: str, external_id: str) -> list[IntakeSubmission]
    def for_project(self, project_id: int) -> list[IntakeSubmission]
```

`receive` in één transactie: zelfde (source, external_id, intake_version) en zelfde `payload_sha256` → bestaande
terug (`created=False`, geen event); zelfde identiteit met andere inhoud → `ValidationError` ("stuur een hogere
intakeversie"); een lagere versie dan de nieuwste → geweigerd met event `intake.refused` (project_id van de
bestaande inzending, details zonder persoonsgegevens: source, external_id-hash, versies). Nieuwe identiteit → nieuw
project (zelfde kolommen en event `project.created` als `ProjectService.create`, titel `title`) + inzending. Hogere
versie → zelfde project, tenzij dat afgerond of gearchiveerd is (`_shared.edit_lock`, A5: dan `ValidationError`).
Twee verschillende `external_id`'s met dezelfde inhoud worden nooit samengevoegd (`intake_submissions_one_identity`).

`core/references.py`

```python
@dataclass(frozen=True)
class BrandMaster:
    id: int; master_key: str; role: str; version_no: int; sha256: str; file_ext: str; mime_type: str
    byte_size: int; width: int; height: int; original_filename: str; properties: dict; source_note: str
    rights_note: str; status: str; imported_by: str; imported_at: str; released_by: str
    released_at: str | None; retired_by: str; retired_at: str | None; note: str

@dataclass(frozen=True)
class ProjectReference:
    id: int; project_id: int; ref_key: str; role: str; version_no: int; image_id: int; entity_id: int | None
    status: str; is_mock: bool; usage_note: str; decided_by: str; decided_at: str | None; decision_note: str
    is_archived: bool; created_by: str; created_at: str

class ReferenceService:
    def __init__(self, db: Database, files: FileStore) -> None
    # merkmasters: globaal, alleen een mens
    def import_master(self, master_key: str, role: str, data: bytes, filename: str = "", *, source_note: str,
                      imported_by: str, rights_note: str = "", note: str = "") -> BrandMaster
    def release_master(self, master_id: int, *, released_by: str, note: str = "") -> BrandMaster   # trekt een eerder vrijgegeven versie van dezelfde sleutel in, zelfde transactie
    def retire_master(self, master_id: int, *, retired_by: str, note: str = "") -> BrandMaster
    def get_master(self, master_id: int) -> BrandMaster
    def masters(self, *, master_key: str | None = None) -> list[BrandMaster]
    def released_master(self, master_key: str) -> BrandMaster | None
    def master_bytes(self, master: BrandMaster) -> bytes          # rekent de hash na
    # projectreferenties
    def add_reference(self, project_id: int, ref_key: str, role: str, image_id: int, *, is_mock: bool,
                      entity_id: int | None = None, usage_note: str = "", actor: str = "") -> ProjectReference
    def set_reference_status(self, reference_id: int, status: str, *, decided_by: str,
                             note: str = "") -> ProjectReference   # 'approved' weigert engine:
    def set_reference_archived(self, reference_id: int, archived: bool, *, actor: str = "") -> ProjectReference
    def get_reference(self, reference_id: int) -> ProjectReference
    def references(self, project_id: int, *, role: str | None = None, status: str | None = None,
                   include_archived: bool = False) -> list[ProjectReference]
    def current_references(self, project_id: int) -> dict[str, ProjectReference]   # ref_key -> hoogste versie, niet gearchiveerd, niet rejected
```

`import_master` meet met Pillow `width`, `height`, `properties = {"color_mode", "has_icc", "dpi"}` en bewaart het
bestand in de bestandsopslag; events `master.imported|released|retired`, `reference.added|status_changed|archived`.

`core/qa.py`

```python
@dataclass(frozen=True)
class QAFinding:                    # invoer: één uitgevoerde controle op één doel
    rule_id: str; rule_version: str; level: str; target_type: str; outcome: str; basis: str; is_mock: bool
    severity: str = ""              # critical | reject | signal (alleen bij outcome 'finding')
    image_id: int | None = None; scene_id: int | None = None; artifact_id: int | None = None
    provider_call_id: int | None = None; certainty: str = ""; expected: str = ""; observed: str = ""
    region: dict = field(default_factory=dict); evidence: dict = field(default_factory=dict)
    intentional_change: bool = False; revision_target: str = ""; reason: str = ""
    category: str = ""              # taxonomy.ISSUE_CATEGORIES; verplicht bij een bevinding met image_id
    entity_id: int | None = None; compared_image_id: int | None = None

@dataclass(frozen=True)
class QAResult:                     # alle kolommen van qa_results
    id: int; project_id: int; step_run_id: int; provider_call_id: int | None; rule_id: str; rule_version: str
    level: str; target_type: str; image_id: int | None; scene_id: int | None; artifact_id: int | None
    outcome: str; severity: str; basis: str; is_mock: bool; certainty: str; expected: str; observed: str
    region: dict; evidence: dict; intentional_change: bool; revision_target: str; reason: str
    issue_id: int | None; reviewer: str; created_at: str

@dataclass(frozen=True)
class QALabel:
    id: int; project_id: int; qa_result_id: int | None; label: str; rule_id: str; image_id: int | None
    scene_id: int | None; issue_id: int | None; description: str; reviewer: str; created_at: str

@dataclass(frozen=True)
class RecordedQA:
    results: tuple[QAResult, ...]; review_ids: tuple[int, ...]; issue_ids: tuple[int, ...]

class QAService:
    def __init__(self, db: Database) -> None
    def record_results(self, project_id: int, step_run_id: int, findings: Sequence[QAFinding], *,
                       reviewer: str) -> RecordedQA
    def results(self, project_id: int, *, image_id: int | None = None, step_run_id: int | None = None,
                rule_id: str | None = None, level: str | None = None) -> list[QAResult]
    def add_label(self, project_id: int, label: str, *, reviewer: str, qa_result_id: int | None = None,
                  description: str = "", rule_id: str = "", image_id: int | None = None,
                  scene_id: int | None = None, issue_id: int | None = None) -> QALabel
    def labels(self, project_id: int | None = None, *, rule_id: str | None = None,
               image_id: int | None = None) -> list[QALabel]
    def label_stats(self, *, rule_id: str | None = None) -> dict[str, dict[str, int]]   # rule_id -> {confirmed, false_positive, missed, accepted, unlabelled}
    def regression_examples(self, *, rule_id: str | None = None) -> list[dict]   # {rule_id, label, image_sha256, region, outcome, qa_result_id}
    def resolve_superseded_issues(self, project_id: int, *, image_ids: Sequence[int], resolved_in_image_id: int,
                                  note: str, actor: str) -> list[int]   # idempotent; geeft de gesloten issues
```

`resolve_superseded_issues` (E-ART roept hem aan nadat een nieuw beeld is gekozen; eigen transactie, bij een herhaling
verandert er niets meer): elke open issue met `detected_by = 'automatic'` van de opgegeven mislukte pogingen →
`resolved` met `resolved_in_image_id` (via `set_issue_status_in`), event `qa.issues_resolved`. Issues van een mens
blijven open; die sluit een mens. De controle vóór het drukken telt die issues sowieso niet mee (§3.4, A16).

`record_results` in één transactie: per bevinding een `qa_results`-rij; per beeld (`image_id` gezet) één `reviews`-rij
(`verdict = 'rejected'` als er een `critical`/`reject` bij is, anders `'approved'`; `reviewer` = de engine-actor;
`notes` noemt het bewijslabel) en per bevinding met `image_id` een `issues`-rij met `detected_by = 'automatic'`,
`check_id = rule_id`, `severity = QA_SEVERITY_TO_ISSUE[severity]`, `review_id` van die review. Staat er al een open
automatische issue voor (beeld, check_id), dan wijst de uitkomst daarnaar (`issue_id`) in plaats van een tweede.
Een beeld met status `rejected` krijgt van de engine nooit een `reviews`-rij met `approved` (dan alleen de
`qa_results`): een automatische goedkeuring zou volgens de regel van ronde 1 (A7) een afgekeurd beeld terug mogen
laten komen, en dat besluit is aan een mens.
Events `qa.results_recorded`, plus de bestaande `review.added` en `issue.added` (die gebruikt de trigger van A7).
`core/reviews.py` (C2) krijgt daarvoor drie bouwstenen op een open verbinding die `ReviewService` zelf ook gebruikt
(dezelfde controles en events als de methoden; `insert_review` schrijft dus ook `review.added` met subject
`review`, waar de triggers van 0004 op leunen):

```python
def insert_review(conn, image_id: int, verdict: str, *, scores: dict | None, notes: str, reviewer: str) -> int
def insert_issue(conn, image_id: int, category: str, severity: str, description: str, *, entity_id: int | None,
                 compared_image_id: int | None, review_id: int | None, reported_by: str, detected_by: str,
                 check_id: str) -> int
def set_issue_status_in(conn, issue_id: int, status: str, *, resolution_note: str = "",
                        resolved_in_image_id: int | None = None, actor: str = "") -> Issue
# en ReviewService.add_issue(..., detected_by: str = "human", check_id: str = "") -> Issue  (nieuw trefwoord achteraan)
```

### 4.4 Wat de rest nodig heeft van L1 en L2

L1 (werkboom, aanname A20) levert en de rest gebruikt ongewijzigd: `engine.layout.master_layout(scene_ids) -> dict`,
`spread_frames(spec) -> tuple[Box, Box]`, `text_zone_frame(spec, zone) -> tuple[int, Box]`,
`place_image(image: ImageRecord, frame: Box, page: Box) -> PlacedImage | None`, `artwork_region(placed, box)`,
`propose_font_size(book) -> FontSizeAdvice`, `story_fits(interior)`, `engine.typeset.print_text(text) -> str`,
`engine.printspec.pixels_for(length_mm, dpi) -> int`, `load_spec(backend) -> PrintSpec`,
`imaging.measure_text_zones(...)`, `taxonomy.MASTER_TEMPLATE`, `MASTER_TEXT_ZONE`, `MASTER_QUIET_ZONE_RIGHT`,
`MASTER_BOOK_LAYOUT`, `MASTER_SCENE_LAYOUT`. De opmaak van een boek staat in `book_layout_versions` met de
sleutels van `normalize_layout`; het gekozen kaftbeeld is `layout["cover"]["image_id"]`. `place_image` vult het
kader en snijdt het overschot gelijk over beide kanten af: een 16:9-beeld van 5440 × 3060 px in het spreadkader van
426 × 216 mm komt op 324 ppi en verliest 302 px (9,9 % van de hoogte), de helft boven en de helft onder (spec 03
§10.8; §5.3).

L2 (opdracht P_L2, zonder DDL) levert, met precies deze namen:

```python
# core/models.py (L2)
# Issue krijgt achteraan: check_id: str = ""     (N8; issue_from_row vult hem uit de kolom van S0)
@dataclass(frozen=True)
class FeedbackItem:
    target_type: str            # text | scene | image | cover | layout | general
    target_id: int | None
    comment: str

@dataclass(frozen=True)
class BookReview:
    id: int; project_id: int; decision: str; fingerprint: str; feedback: tuple[FeedbackItem, ...]
    note: str; reviewer: str; created_at: str; job_id: int | None

# core/books.py (L2) — BookService
def record_review(self, project_id: int, decision: str, fingerprint: str, reviewer: str,
                  feedback: Sequence[FeedbackItem | Mapping[str, Any]] = (), note: str = "", *,
                  job_id: int | None = None) -> BookReview        # event 'book.reviewed'
# en op module-niveau, dezelfde controles en events zonder eigen transactie (N10):
def record_review_in(conn, project_id: int, decision: str, fingerprint: str, reviewer: str,
                     feedback: Sequence[FeedbackItem | Mapping[str, Any]] = (), note: str = "", *,
                     job_id: int | None = None) -> BookReview
def list_reviews(self, project_id: int) -> list[BookReview]
def latest_review(self, project_id: int) -> BookReview | None
def valid_approval(self, project_id: int, fingerprint: str) -> BookReview | None   # alleen als de NIEUWSTE een goedkeuring van precies deze fingerprint is

# engine/book.py + engine/__init__.py (L2)
def export_output(backend: Backend, project_id: int, kind: str, *, is_mock: bool, actor: str = "",
                  note: str = "", job_id: int | None = None,
                  notices: Sequence[str] = ()) -> BookExport   # kind in taxonomy.EXPORT_KINDS; event 'book.output_exported'
def export_final(backend: Backend, project_id: int, *, note: str = "", actor: str = "") -> BookExport  # bestaand; = export_output(kind='final', is_mock=False)
def check_exact_text(plan: BookPlan, interior_pdf: bytes) -> list[Finding]   # per pagina, na print_text; regeleinden van de opmaak tellen niet
# engine/pdf.py (L2)
def page_texts(data: bytes) -> list[str]
```

Eisen aan L2 die de keten nodig heeft (N1-N12; L2 houdt verder zijn eigen opdracht):

| # | Eis | Waarom |
|---|---|---|
| N1 | `record_review(..., job_id=None)` als extra trefwoord; `latest_review` | O1 koppelt de beoordeling aan de productie |
| N2 | De fingerprint van het boek bevat `spec.to_dict()` **zonder** `dimensions_confirmed` en `source_note`; de geometrie blijft erin | maten bevestigen na een goedkeuring maakt die anders ongeldig zonder dat een pagina verandert |
| N3 | Geen terugval op een binnenillustratie als kaft; zonder `layout["cover"]["image_id"]` blokkeren `released` en `final`, de review-PDF krijgt de plaatshouder | §10 opdracht |
| N4 | Het paginaminimum van de drukker blokkeert alleen `final` | §10 opdracht |
| N5 | `final` met `is_mock=True` of met een beeld waarvan `generator` met `taxonomy.MOCK_GENERATOR_PREFIX` (`"mock:"`) begint → blokkeren | mock is nooit drukklaar |
| N6 | `export_output` legt elke poging vast via het mechanisme van ronde 1 (`begin_export`/`complete_export`/`block_export`, A13), ook geblokkeerd | §4 opdracht |
| N7 | `ENGINE_VERSION` omhoog (verwacht 5) | de opmaak verandert |
| N8 | `Issue.check_id: str = ""` (zie boven) | het Lab en de regressieset lezen welke controle een fout vond |
| N9 | MOCK volgt de inhoud: een beeld in het boek met `generator` `mock:` maakt het boek mock; `is_mock=False` met zulke inhoud → blokkerende fout bij **elke** soort (poging vastgelegd, N6); E-BOOK geeft `is_mock=True` als de productie mock is of een gebruikt document `basis = 'simulated'` heeft. Test `test_engine_outputs.py::test_mock_banner_from_content` | het opschrift hangt anders af van een vlag van de aanroeper |
| N10 | `record_review_in(conn, ...)` (zie boven); `record_review` = die functie in een eigen transactie | `DecisionService.submit_review` legt beoordeling en statuswissel in één transactie vast (§6.8) |
| N11 | `notices`: elke melding staat op elke pagina van `review` en `released` en in het manifest; `final` weigert zolang het nieuwste `released` boek meldingen heeft (O-25). Test `test_engine_outputs.py::test_notices_on_every_page_and_block_final` | "Gemaakt met voorlopige standaarden" (D25) mag niet ongemerkt drukklaar worden |
| N12 | Wat ronde 1 open liet (A23), tenzij ronde 1 het al deed: het opslaan van de opmaak roept `_shared.require_editable` aan (een Nederlandse melding in plaats van de technische van de database), en het kaftbeeld van een opmaak gaat door `images.rejected_file_problem(conn, project_id, sha256, image_id=..., use=...)`. Tests `test_books.py::test_layout_save_locked_project_dutch_message`, `::test_cover_follows_rejected_file_rule` | een afgekeurd plaatje mag ook niet als kaft terugkomen; de engine en het Lab gebruiken dezelfde regel |

`export_output` dwingt de goedkeuringsregel af voor **elk** project, ook een project zonder productie; de database
doet dat pas na de eerste beoordeling (deel 8). Hoe L2 de review-PDF over de twee bestanden van `book_exports`
verdeelt, beslist L2; de rest leest via `backend.books.read_export(export, part)`.

### 4.5 Services (SV1, SV2)

`services/types.py` (SV1). Geen import uit core of engine; canoniek JSON hier met dezelfde formule als §4.1.

```python
@dataclass(frozen=True)
class ImageInput:
    data: bytes; mime_type: str
    label: str                  # PROMPT_REFERENCE_ROLES + sleutel, bijv. "STYLE_MASTER", "CHARACTER:CHILD-MAIN"
    sha256: str

@dataclass(frozen=True)
class Message:
    role: str                   # "user" | "assistant"
    text: str
    images: tuple[ImageInput, ...] = ()

@dataclass(frozen=True)
class TextRequest:
    task: str                   # sleutel van MOCK_RESPONDERS (§4.8)
    system: str
    messages: tuple[Message, ...]
    json_schema: dict | None = None
    max_tokens: int = 4096
    effort: str = ""
    metadata: Mapping[str, str] = field(default_factory=dict)   # o.a. "target", "attempt"; niet in request_hash

@dataclass(frozen=True)
class ImageRequest:
    task: str                   # "scene_art" | "cover_art" | "reference_art" | "mock_master"
    prompt: str
    references: tuple[ImageInput, ...] = ()
    aspect_ratio: str = "16:9"
    image_size: str = "4K"
    metadata: Mapping[str, str] = field(default_factory=dict)
    base_image: ImageInput | None = None    # de vaste plaat die blijft staan (§17.6)
    mask: ImageInput | None = None          # grijstinten-PNG, even groot als base_image: wit = mag beschilderd worden

@dataclass(frozen=True)
class VisionCheck:
    check_id: str; version: str; question: str
    severity_on_fail: str       # critical | reject | signal

@dataclass(frozen=True)
class VisionRequest:
    task: str                   # "image_qa" | "comparative_qa" | "integral_qa" | "reference_qa"
    images: tuple[ImageInput, ...]
    checks: tuple[VisionCheck, ...]
    context: str = ""
    metadata: Mapping[str, str] = field(default_factory=dict)

@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0; output_tokens: int = 0; cache_read_tokens: int = 0; cache_write_tokens: int = 0
    images_out: int = 0; raw: Mapping[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class ProviderResponse:
    outcome: str                # ok | image | refusal | blocked | no_image | truncated | malformed | unexpected
    served_model: str
    text: str = ""
    data: Any = None            # geparseerde JSON (json_schema, vision: {"results": [...]})
    image: bytes | None = None; image_mime: str = ""
    stop_reason: str = ""; stop_detail: str = ""; provider_request_id: str = ""; provider_response_id: str = ""
    usage: Usage = field(default_factory=Usage); sdk_retries: int = 0; model_stage: str = ""
    retirement_time: str = ""; sdk: str = ""; cost_micros: int | None = None; possibly_paid: bool = False

@dataclass(frozen=True)
class CallContext:
    idempotency_key: str; purpose: str; attempt_no: int; role: str
    request_hash: str           # request_hash(request); de mock neemt hem op in de seed (§8.3)

@dataclass(frozen=True)
class GatewayResult:             # wat een gateway (engine) teruggeeft; hier zodat services/testing.py hem kan maken
    response: ProviderResponse; call_id: int; reused: bool; is_mock: bool
    requested_model: str; served_model: str; fallback_used: bool; attempt_no: int

class ProviderError(Exception):
    def __init__(self, kind: str, error: Mapping[str, Any], *, possibly_paid: bool, served_model: str = "") -> None
    kind: str                   # temporary | temporary_not_sent | temporary_outcome_unknown | stop_and_ask_human | permanent
    error: dict                 # {"type", "status", "message", "request_id"}, opgeschoond, nooit een sleutel
    possibly_paid: bool; served_model: str

INPUT_START = "<<<INVOER>>>"; INPUT_END = "<<<EINDE INVOER>>>"
def encode_input(data: Any) -> str          # INPUT_START + "\n" + canoniek JSON + "\n" + INPUT_END
def decode_input(text: str) -> Any          # het laatste blok; ValueError als het ontbreekt
def request_summary(request: TextRequest | ImageRequest | VisionRequest) -> dict   # §2.2, zonder bytes
def request_hash(request: TextRequest | ImageRequest | VisionRequest) -> str       # zonder model, provider, max_tokens,
                                                                                    # effort, metadata; over de originele beelden
```

`request_summary` en `request_hash` staan hier (niet in de gateway), zodat de mockproviders de hash kennen zonder
uit de engine te importeren.

Een vision-antwoord (`data`) heeft altijd de vorm `{"results": [{"check_id", "verdict": "pass"|"fail"|
"not_executable", "certainty": "low"|"medium"|"high", "observed": str, "region": {...}?, "reason": str?,
"image_index": int?}]}`; de gateway weigert een andere vorm als `malformed`. `region` is altijd `{"x", "y", "w",
"h"}` in procenten van het beeld met nummer `image_index` (§2.2). Geen enkele vraag noemt een eenheid: een model kan
geen procenten schatten, dus de echte adapter vraagt beeldpunten van het beeld zoals hij het verstuurt en rekent ze om
(spec 04 §11).

`services/base.py` (SV1)

```python
class TextProvider(Protocol):
    name: str; model: str; endpoint: str; is_mock: bool
    def estimate_cost_micros(self, request: TextRequest) -> int
    def complete(self, request: TextRequest, context: CallContext) -> ProviderResponse
class ImageProvider(Protocol):
    name: str; model: str; endpoint: str; is_mock: bool
    def estimate_cost_micros(self, request: ImageRequest) -> int
    def generate(self, request: ImageRequest, context: CallContext) -> ProviderResponse
class VisionProvider(Protocol):
    name: str; model: str; endpoint: str; is_mock: bool
    def estimate_cost_micros(self, request: VisionRequest) -> int
    def judge(self, request: VisionRequest, context: CallContext) -> ProviderResponse
```

Een provider mag `ProviderError` gooien (storing) of een `ProviderResponse` met een niet-`ok` uitkomst teruggeven
(weigering, blokkade, lege of afgekapte uitvoer). Andere uitzonderingen zijn een programmeerfout (`internal_error`).

`services/mock.py`, `painter.py`, `faults.py`, `pricing.py`, `settings.py`, `testing.py` (SV1)

```python
Responder = Callable[[TextRequest | VisionRequest, CallContext], str | dict]
class MockTextProvider:     # name "mock", is_mock True, endpoint "mock.complete"
    def __init__(self, *, model: str, responders: Mapping[str, Responder], faults: FaultScript | None = None,
                 simulated_cost_micros: int = 0) -> None
class MockImageProvider:    # endpoint "mock.generate"
    def __init__(self, *, model: str = "mock-painter-1", faults: FaultScript | None = None,
                 simulated_cost_micros: int = 0) -> None
class MockVisionProvider:   # endpoint "mock.judge"
    def __init__(self, *, model: str = "mock-vision-1", responders: Mapping[str, Responder],
                 faults: FaultScript | None = None, simulated_cost_micros: int = 0) -> None

@dataclass(frozen=True)
class PaintSpec:
    width: int; height: int; seed: str; label: str
    ivory_zone: tuple[float, float, float, float] | None = (0.0, 0.0, 0.38, 1.0)   # links, boven, rechts, onder (fractie)
    mark: str = "MOCK – geen echte illustratie"
    defect: str = ""            # "" | "busy_text_zone" | "low_contrast" | "letters" | "paint_outside_mask"
IMAGE_SIZES: Mapping[tuple[str, str], tuple[int, int]]   # spec 04 §2.3: ("16:9", "4K") -> (5440, 3060), ("16:9", "2K") -> (2720, 1530), ...
def paint(spec: PaintSpec) -> bytes                      # PNG, sRGB, deterministisch per seed

@dataclass(frozen=True)
class Fault:
    kind: str                   # FAULT_KINDS
    task: str                   # TextRequest/ImageRequest/VisionRequest.task, of "*"
    target: str = ""            # "" = elk; anders metadata["target"]: "spread:<n>" | "cover" | "ref:<KEY>"
    attempts: tuple[int, ...] = ()   # metadata["attempt"] (poging van de stap); leeg = elke
    calls: tuple[int, ...] = (1,)    # CallContext.attempt_no (herhaling van dezelfde vraag); leeg = elke
    detail: str = ""            # bijv. check_id bij vision_fail, criterium bij editorial_fail
FAULT_KINDS: Mapping[str, str]  # §8.5
class FaultScript:
    def __init__(self, faults: Iterable[Fault] = ()) -> None
    @classmethod
    def from_config(cls, items: Sequence[Mapping[str, Any]]) -> "FaultScript"
    def match(self, kind: str | None, request_task: str, metadata: Mapping[str, str], context: CallContext) -> Fault | None
class SimulatedCrash(BaseException): ...   # alleen voor tests: het "proces" valt weg

@dataclass(frozen=True)
class Price:
    provider: str; model: str; status: str       # verified | unverified
    input_micros_per_mtok: int | None; output_micros_per_mtok: int | None
    image_micros: Mapping[str, int]              # per image_size
    source: str; price_ref: str                  # bijv. "pricing@0.1:google:gemini-nano-banana-3"
@dataclass(frozen=True)
class PriceTable:
    version: str; prices: Mapping[tuple[str, str], Price]
    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PriceTable"
    def get(self, provider: str, model: str) -> Price | None
def estimate_text_micros(price: Price, request: TextRequest) -> int     # bovengrens: invoer (tekens / 3) + max_tokens
def estimate_image_micros(price: Price, request: ImageRequest) -> int
def estimate_vision_micros(price: Price, request: VisionRequest) -> int
def actual_micros(price: Price, usage: Usage, *, image_size: str = "") -> int

PAID_CALLS_ENV = "KINDERBOEK_PAID_CALLS"         # alleen exact "1" zet betaalde aanroepen aan
KEY_ENVS = {"anthropic": "ANTHROPIC_API_KEY", "google": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY"}
@dataclass(frozen=True)
class EnvironmentCheck:
    paid_calls_enabled: bool
    credentials: Mapping[str, bool]               # provider -> sleutel aanwezig en geldig van vorm
    refusals: tuple[str, ...]                     # NL: variabelen waardoor een echte adapter niet start (spec 04 §6.3)
    warnings: tuple[str, ...]
def read_environment(env: Mapping[str, str] | None = None, *, dotenv_path: Path | None = None) -> dict[str, str]  # echte omgeving gaat vóór .env
def check_environment(env: Mapping[str, str]) -> EnvironmentCheck
def api_key(provider: str, env: Mapping[str, str]) -> str   # ValueError (NL) als hij ontbreekt of ongeldig is; toont hem nooit

@contextmanager
def no_network() -> Iterator[None]                # socket-verbindingen geven NetworkBlocked
class NetworkBlocked(RuntimeError): ...
class ScriptedGateway:                            # nep-gateway voor stap-tests: geen grootboek, wel dezelfde vragen en antwoorden
    def __init__(self, responders: Mapping[str, Responder], *, model: str = "mock-test-1",
                 faults: FaultScript | None = None) -> None   # beelden: paint(); vision/tekst: de responder van request.task
    calls: list[tuple[str, str, int, Any]]        # (soort, purpose, sequence, request)
    def text(self, request: TextRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult
    def image(self, request: ImageRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult
    def vision(self, request: VisionRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult
```

`services/claude.py`, `google_image.py`, `openai_image.py`, `classify.py` (SV2): de echte adapters volgens spec 04 §5-§6, met de
signaturen van `base.py`.

```python
class ClaudeTextProvider:        # name "anthropic", endpoint "messages.create"; ook voor vision (ClaudeVisionProvider)
    def __init__(self, *, model: str, prices: PriceTable, env: Mapping[str, str], max_tokens: int = 4096,
                 effort: str = "", timeout_seconds: float = 600.0, client: Any | None = None) -> None
class ClaudeVisionProvider(ClaudeTextProvider): ...
class GoogleImageProvider:       # name "google", endpoint "models.generate_content"
    def __init__(self, *, model: str, prices: PriceTable, env: Mapping[str, str],
                 timeout_seconds: float = 300.0, client: Any | None = None) -> None
class OpenAIImageProvider:       # name "openai", endpoint "images.edit" (met basisbeeld) of "images.generate" (§17.6)
    def __init__(self, *, model: str, prices: PriceTable, env: Mapping[str, str],
                 timeout_seconds: float = 300.0, client: Any | None = None) -> None
# classify.py: de indeling van spec 04 §5.9
def classify_anthropic_error(exc: BaseException) -> ProviderError
def classify_google_error(exc: BaseException) -> ProviderError
def classify_openai_error(exc: BaseException) -> ProviderError
def anthropic_outcome(message: Any) -> tuple[str, str, str]      # (outcome, stop_reason, stop_detail)
def google_outcome(response: Any) -> tuple[str, str, str]
def openai_outcome(response: Any) -> tuple[str, str, str]
```

De adapters starten niet zonder `PAID_CALLS_ENV`, sleutel en geldige omgeving (`EnvironmentCheck.refusals` leeg),
geven `base_url`, `api_key=`, `vertexai=False`, `api_version="v1beta"` en `DebugConfig(...)` vast mee, sturen nooit
de parameter `fallbacks` en gebruiken geen terugval-middleware. `client` is alleen voor tests (nep-transport).
De Claude-adapters sturen van elk beeld een verkleinde kopie: lange zijde hooguit 2576 px en, base64-gecodeerd,
kleiner dan 10 MB (spec 04 §3.5, gevolg 1); het opgeslagen origineel blijft onaangeroerd en `request_hash` gaat over
het origineel. Details (gezicht, handen, randen) krijgt het model als aparte uitsneden op volle resolutie, die
E-VQA maakt (§4.9).

### 4.6 `engine/context.py` (CTX)

```python
ROLES = ("writer", "editor", "storyboard", "illustrator", "vision")

@dataclass(frozen=True)
class RoleConfig:
    provider: str                       # "mock" | "anthropic" | "google" | "openai"
    model: str
    fallback_provider: str = ""; fallback_model: str = ""     # standaard leeg (O-6)
    max_tokens: int = 4096; effort: str = ""
    image_size: str = ""; aspect_ratio: str = ""              # alleen illustrator: "4K", "2:1"
    max_price_micros: int | None = None # alleen live: bovengrens per aanroep als de prijs niet bevestigd is (O-12);
                                        # telt niet mee in config_part (een prijsplafond maakt geen stap verouderd)

@dataclass(frozen=True)
class JobConfig:
    mode: str                                            # mock | live
    roles: Mapping[str, RoleConfig]
    step_caps_micros: Mapping[str, int] = field(default_factory=dict)      # step_key -> plafond, over alle scopes en uitvoeringen
    attempt_caps_micros: Mapping[str, int] = field(default_factory=dict)   # rol -> plafond per vraag (pogingen, herhalingen, reserve samen)
    keep_image_on_slot_change: tuple[str, ...] = ("P01",)  # promptvakken waarvan een wijziging het gekozen beeld laat staan (§5.4, O-22)
    max_image_attempts: int = 3
    max_manuscript_versions: int = 3                      # eerste versie + 2 revisies
    failed_output_attempts: int = 3
    max_comparative_rounds: int = 2
    temporary_retries: Mapping[str, int] = field(default_factory=lambda: {"google": 2, "openai": 2, "anthropic": 0, "mock": 2})
    retry_wait_seconds: tuple[float, float] = (1.0, 60.0)
    book: Mapping[str, Any] = field(default_factory=lambda: {"page_target": 24, "product_id": "boek_hc_21x21", "language": "nl"})
    standards: Mapping[str, Mapping[str, str]] = field(default_factory=dict)   # key -> {"version", "sha256"}
    engine_version: int = 0                               # engine.ENGINE_VERSION bij het aanmaken
    masters: Mapping[str, str] = field(default_factory=lambda: {"style_master": "VIS-S02", "layout_master": "VIS-L02"})
    provisional_standards_accepted_by: str = ""           # alleen live: een mens aanvaardt voorlopige standaarden voor deze productie
    mock: Mapping[str, Any] = field(default_factory=lambda: {"faults": [], "seed": "dear-chapter", "simulated_cost_micros": 0})
    def to_dict(self) -> dict
    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "JobConfig"   # ValidationError: onbekende sleutel, rol ontbreekt, mock met echte provider of omgekeerd
    @classmethod
    def default(cls, mode: str, *, standards: Mapping[str, Mapping[str, str]], engine_version: int) -> "JobConfig"

@dataclass(frozen=True)
class InputRef:
    kind: str       # submission | artifact | scene_version | entity_version | image | reference | master | prompt_version | standard | config | book_review | human_decision | qa_label | layout_version | engine
    ref: str        # bijv. "manuscript_lock", "scene:12", "intake_contract", "roles.writer"
    id: int | None  # alleen herkomst (staat in step_runs.inputs); telt niet mee in de vingerafdruk
    sha256: str
    def as_list(self) -> list                            # [kind, ref, id, sha256]

def config_part(config: JobConfig, *paths: str) -> InputRef     # sha256 van alleen deze delen; budget, plafonds en max_price_micros nooit
def input_fingerprint(refs: Sequence[InputRef], *, step_key: str, scope: str, handler_version: str) -> str
    # sha256_json({"step", "scope", "handler", "inputs": gesorteerd [kind, ref, sha256]}): dezelfde inhoud onder een nieuw id = dezelfde vingerafdruk
def scope_kind(scope: str) -> str                    # '' | 'scene' | 'cover' | 'ref' | 'review'
def scene_scope(scene_id: int) -> str                # "scene:<id>"
def ref_scope(ref_key: str) -> str                   # "ref:<KEY>"; KEY: eerst een hoofdletter, dan hoofdletters, cijfers en '-', hooguit 64 tekens
                                                     # (CHECK op production_steps.scope en artifacts.scope); anders ValidationError
def review_scope(book_review_id: int) -> str         # "review:<id>"

class Gateway(Protocol):
    def text(self, request: TextRequest, *, role: str, purpose: str, sequence: int = 0) -> "GatewayResult"
    def image(self, request: ImageRequest, *, role: str, purpose: str, sequence: int = 0) -> "GatewayResult"
    def vision(self, request: VisionRequest, *, role: str, purpose: str, sequence: int = 0) -> "GatewayResult"

# GatewayResult staat in services/types.py (SV1), zodat een nep-gateway zonder engine te bouwen is

class GatewayError(KinderboekError):
    block_reason: str                                   # een JOB_STATUS_REASONS-sleutel bij 'blocked'
    cause: str = ""                                     # NEEDS_HUMAN_CAUSES bij 'needs_human_decision'; komt in status_detail.cause
    def __init__(self, message: str, *, call_id: int | None = None, detail: Mapping[str, Any] | None = None) -> None
class BudgetExceeded(GatewayError): block_reason = "budget_exceeded"     # ook bij het projectbudget en de plafonds (detail.limit)
class PaidCallsDisabled(GatewayError): block_reason = "paid_calls_disabled"
class CredentialsMissing(GatewayError): block_reason = "credentials_missing"
class PriceUnknown(GatewayError): block_reason = "needs_human_decision"; cause = "price_unknown"
class ProvisionalStandards(GatewayError): block_reason = "needs_human_decision"; cause = "provisional_standards"   # live, niet aanvaard
class ProviderUnavailable(GatewayError): block_reason = "provider_unavailable"
class ProviderRejected(GatewayError): block_reason = "provider_rejected"
class ProviderNeedsHuman(GatewayError): block_reason = "provider_needs_human"

@dataclass(frozen=True)
class StepContext:
    backend: "Backend"; job_id: int; project_id: int; step_key: str; scope: str
    run_id: int | None                                  # None tijdens inputs()
    config: JobConfig; job_config_id: int
    gateway: Gateway                                    # alleen bruikbaar in run()
    standards: "StandardSet"; actor: str; is_mock: bool; now: Callable[[], str]
    def artifact(self, kind: str, scope: str = "") -> "ArtifactRecord | None"       # nieuwste versie
    def save_artifact(self, kind: str, content: dict, *, basis: str, scope: str | None = None,
                      sources: Sequence[InputRef] = ()) -> "ArtifactRecord"        # scope None = de scope van de stap
    def find_image_for_call(self, call_id: int) -> "ImageRecord | None"            # generation_settings["call_id"] == str(call_id), niet gearchiveerd
    def target(self) -> str                             # "spread:<n>" | "cover" | "ref:<KEY>" | "" (voor metadata en fouten)

@dataclass(frozen=True)
class StepResult:
    status: str                                         # succeeded | waiting_input | blocked
    outputs: Mapping[str, Any] = field(default_factory=dict)
    reason: str = ""                                    # JOB_STATUS_REASONS bij waiting_input/blocked
    message: str = ""                                   # Nederlands, voor status_detail
    detail: Mapping[str, Any] = field(default_factory=dict)   # bij 'needs_human_decision' altijd met "cause" (stop_human | theme_doubt)
    new_steps: tuple[tuple[str, str], ...] = ()
    stale: tuple[tuple[str, str], ...] = ()
    skipped: tuple[tuple[str, str], ...] = ()
    job_transition: str = ""                            # "" | "awaiting_human_review" | "completed"

@dataclass(frozen=True)
class StepDefinition:
    step_key: str
    scope_kinds: tuple[str, ...]                        # welke scopes deze definitie afhandelt
    handler_version: str                                # verhogen = elke stap van deze soort opnieuw
    inputs: Callable[[StepContext], list[InputRef]]     # alleen lezen, geen bijwerkingen, geen aanroepen
    run: Callable[[StepContext], StepResult]
```

`tests/step_helpers.py` (CTX) maakt voor stap-tests een echte context:
`make_context(backend, *, step_key: str, scope: str = "", mode: str = "mock", config: JobConfig | None = None,
gateway: Gateway | None = None, standards: Any = None) -> StepContext` (project, inzending, productie `running`,
instellingen, stap en uitvoering via `tests/schema_rows.py` van S0). Samen met `services.testing.ScriptedGateway`
kan elk stappakket zonder EF, O1 of een ander pakket van zijn ronde testen.

Een `inputs`-functie bevat nooit iets wat de stap zelf schrijft (anders veroudert een stap door zijn eigen
uitvoer). Uitvoer van een latere stap mag er alleen in als een lijst die alleen groeit: de correcties voor een
scope (§6.2). Typen uit core, services en standards staan onder `TYPE_CHECKING`; de `GatewayError`-klassen
staan hier zodat engine-pakketten zonder EF te bouwen zijn; `GatewayResult` staat in `services/types.py`.

### 4.7 `engine/standards/` en `profiles/` (ST)

```python
@dataclass(frozen=True)
class Standard:
    key: str; version: str
    status: str                     # provisional | approved
    source: str                     # bron, bijv. "docs/specs/01-intake-en-personalisatie.md §3.2"
    data: Mapping[str, Any]
    sha256: str                     # sha256_json van het hele bestand

@dataclass(frozen=True)
class StandardSet:
    standards: Mapping[str, Standard]
    def get(self, key: str) -> Standard              # KeyError-vrij: ValidationError (NL) als hij niet in de set zit
    def pins(self) -> dict[str, dict[str, str]]      # key -> {"version", "sha256"}
    def not_approved(self) -> tuple[str, ...]

def available() -> dict[str, tuple[str, ...]]        # key -> versies, uit data/<key>@<version>.json
def load(key: str, version: str | None = None) -> Standard    # None = hoogste (MAJOR, MINOR)
def load_set(pins: Mapping[str, Mapping[str, str]]) -> StandardSet   # ValidationError als versie of sha256 niet klopt
def default_pins() -> dict[str, dict[str, str]]       # hoogste versie van elke sleutel
def check_intake_shape(payload: Mapping[str, Any], contract: Standard) -> list[str]
    # NL-problemen met de vorm van de inzending (§7.4); leeg = de vorm klopt. Gebruikt door submit_questionnaire (O1) en intake_validate (E-IN)
```

```python
# src/kinderboek/profiles/__init__.py
PROFILE_NAMES = ("sophie", "noah", "emma", "lucas", "levi", "mila")
VARIANTS = ("confirmed", "original")
@dataclass(frozen=True)
class Profile:
    name: str; variant: str
    submission: dict                # {"source", "external_id", "intake_version", "payload"} (§7.4)
    earlier_submissions: tuple[dict, ...]   # lagere intakeversies met dezelfde external_id (alleen Levi: de kortere eerste inzending)
    counterexamples: tuple[dict, ...]       # andere profielbronnen met een eigen external_id, alleen voor de test op
                                            # profielscheiding (alleen Lucas: de oudere Lucas met Playmobil, spec 01 §7.5, PL-14)
    expected: dict                  # 1.1: {"outcome", "reason", "rules", "questions", "notes"}; 1.2: {"outcome", "route", "reason", "open_fields", "notes"}
    source: str                     # "docs/specs/01-intake-en-personalisatie.md §7.x"
    contract_version: str = "1.1"
    provenance: Mapping[str, str] = field(default_factory=dict)      # 1.2: antwoord -> taken_over | converted | fictitious
    not_carried_over: tuple[dict, ...] = ()                          # 1.2: {"key", "reason"} per antwoord uit 1.1 dat niet meekomt
def load_profile(name: str, variant: str = "confirmed", *, contract_version: str = "1.2") -> Profile
def all_profiles(*, contract_version: str = "1.2") -> list[Profile]
```

### 4.8 `engine/gateway.py` en `engine/providers.py` (EF)

```python
class LedgerGateway:                                   # implementeert context.Gateway voor één uitvoering
    def __init__(self, backend: Backend, *, job: JobRecord, config_version: JobConfigVersion, config: JobConfig,
                 step: StepRecord, run: StepRunRecord, providers: Callable[[str], ProviderSet],
                 env_check: EnvironmentCheck, prices: PriceTable, actor: str, faults: FaultScript | None = None,
                 heartbeat: Callable[[], None] = lambda: None, sleep: Callable[[float], None] = time.sleep) -> None
    def text(self, request: TextRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult
    def image(self, request: ImageRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult
    def vision(self, request: VisionRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult
    # vóór elke aanroep: de nieuwste instellingenversie opnieuw lezen (budget, goedkeurder; die id komt in de rij);
    # tijdens de aanroep van de adapter roept een hulpthread heartbeat() elke lease/3 seconden aan (§6.6)

# request_summary en request_hash: services/types.py (SV1)
def idempotency_key(project_id: int, step_key: str, scope: str, purpose: str, sequence: int) -> str
    # f"p{project_id}/{step_key}/{scope or '-'}/{purpose}/{sequence}" (geen job: hergebruik over producties van één project)

@dataclass(frozen=True)
class ProviderSet:
    primary: TextProvider | ImageProvider | VisionProvider
    fallback: TextProvider | ImageProvider | VisionProvider | None

MOCK_RESPONDERS: Mapping[str, str] = {           # task -> "module:functie", lui geladen
    "intake_judgement": "kinderboek.engine.intake:mock_judgement",
    "story_concept": "kinderboek.engine.story:mock_concept",
    "story_choice": "kinderboek.engine.story:mock_choice",
    "manuscript_write": "kinderboek.engine.story:mock_write",
    "manuscript_revise": "kinderboek.engine.story:mock_write",
    "facts_reading": "kinderboek.engine.story:mock_review",
    "fresh_reading": "kinderboek.engine.story:mock_review",
    "theme_test": "kinderboek.engine.story:mock_review",
    "followup_reading": "kinderboek.engine.story:mock_review",
    "storyboard": "kinderboek.engine.storyboard:mock_storyboard",
    "image_note": "kinderboek.engine.promptcompiler:mock_image_note",
    "back_pages": "kinderboek.engine.bookflow:mock_back_pages",
    "feedback_classify": "kinderboek.engine.feedback:mock_classify",
    "image_qa": "kinderboek.engine.visualqa:mock_judge",
    "reference_qa": "kinderboek.engine.visualqa:mock_judge",
    "comparative_qa": "kinderboek.engine.visualqa:mock_judge",
    "integral_qa": "kinderboek.engine.visualqa:mock_judge",
    "search_places": "kinderboek.engine.bookflow:mock_places",
}
def resolve_responder(dotted: str) -> Responder       # LookupError (NL) als module of functie nog niet bestaat
def build_provider_set(config: JobConfig, role: str, *, standards: StandardSet, env: Mapping[str, str]) -> ProviderSet
def make_gateway(backend: Backend, job: JobRecord, config_version: JobConfigVersion, step: StepRecord,
                 run: StepRunRecord, *, env: Mapping[str, str], actor: str, heartbeat: Callable[[], None] = lambda: None,
                 sleep: Callable[[float], None] = time.sleep) -> LedgerGateway
    # de standaardfabriek van de runner (O1 bindt env/actor/heartbeat/sleep met functools.partial):
    # JobConfig.from_dict(config_version.config), load_set(config.standards), PriceTable uit 'pricing',
    # FaultScript.from_config(config.mock['faults']) in mockmodus, check_environment(env)
```

`build_provider_set` maakt in mock-modus `Mock*Provider`s (responders uit `MOCK_RESPONDERS`, fouten uit
`config.mock["faults"]`, `simulated_cost_micros`), in live-modus de adapters van SV2 (lui geïmporteerd; ontbreekt
de module, dan `internal_error` "adapter nog niet gebouwd") met prijzen uit de standaard `pricing`. Writer, editor,
storyboard en vision: `anthropic`; illustrator: `google` of `openai` (§17.6). Het algoritme van de gateway staat in §6.3.

### 4.9 Engine: de stappen (E-IN, E-BRIEF, E-STORY1/2, E-VQA, E-VIS1, E-REF, E-ART, E-BOOK, E-FB)

Elke module levert `StepDefinition`-constanten (§4.6) en losse, testbare functies. Bijgewerkt voor Standaard V2 op
26-12-2026; wat de functies doen staat in §18. Signaturen die een ander pakket gebruikt:

```python
# engine/intake.py (E-IN)
VALIDATE_STEP: StepDefinition                       # ('intake_validate', ('',))
# de vormcontrole van de inzending staat in engine/standards (ST): check_intake_shape (§4.7)
@dataclass(frozen=True)
class IntakeFinding:
    rule: str; effect: str; fields: tuple[str, ...]; question_key: str; message: str; basis: str
@dataclass(frozen=True)
class IntakeOutcome:
    outcome: str                                    # pass | needs_input | blocked
    normalized: dict                                # inhoud van intake_normalized (§2.3, met de route van §18.3)
    questions: tuple[dict, ...]                     # {"rule", "question_key", "text", "options"}
    findings: tuple[IntakeFinding, ...]
    block_reason: str                               # '' | 'needs_human_decision' | 'sensitive_content'
Judge = Callable[[str, Mapping[str, Any]], Mapping[str, Any]]   # (rule_id 'IV-11'|'IV-14', feiten) -> {"verdict", "basis", "call_id"?, "reason"}
def validate(payload: Mapping[str, Any], *, submission_id: int, intake_version: int, contract: Standard,
             rules: Standard, judge: Judge, identity: tuple[str, str],
             earlier: Sequence[Mapping[str, Any]] = ()) -> IntakeOutcome
    # earlier = lagere versies van dezelfde (source, external_id); een andere identiteit of een niet-lagere versie
    # -> ValidationError (IV-16, PL-14). Een veld dat nu leeg is en eerder een waarde had: state 'conflict' met
    # marker 'empty_in_later_version'; nooit stil overnemen of wissen (spec 01 §3.5)
def choose_route(fields: Mapping[str, Any], *, rules: Standard, proceed: bool = False) -> dict
    # {"key", "label", "reason", "questions", "parents_tell_first"}; key "" = nog niet te kiezen, met de reden;
    # proceed: een mens besliste door te gaan bij een baby ouder dan een jaar (§18.3)
def mock_judgement(request: TextRequest, context: CallContext) -> dict
# engine/personalization.py (E-IN)
PERSONALIZATION_STEP: StepDefinition                # ('personalization', ('',))
def build_figures(normalized: Mapping[str, Any], *, contract: Standard, rules: Standard,
                  identity: tuple[str, str]) -> list[dict]          # figures[] van §18.3, met vaste Engelse woorden
def analyse(normalized: Mapping[str, Any], *, contract: Standard, rules: Standard, length_profiles: Mapping[str, Any],
            identity: tuple[str, str]) -> dict                      # inhoud personalization_analysis

# engine/storybrief.py, engine/storybible.py (E-BRIEF)
BRIEF_STEP: StepDefinition                          # ('story_brief', ('',)); open beslissing -> waiting_input brief_open_decision
def build_brief(analysis: Mapping[str, Any], *, standard: Standard, editorial: Standard,
                decisions: Sequence[Mapping[str, Any]]) -> dict      # editorial: brand_words, de soortnaam naast een merk
BIBLE_STEP: StepDefinition                          # ('story_bible', ('',))
def personalization_fields(analysis: Mapping[str, Any]) -> dict[str, str | int]   # §5.8
def character_entities(analysis: Mapping[str, Any], brief: Mapping[str, Any]) -> list[dict]   # {"kind", "name", "data", "fact_ids"}

# engine/manuscript.py, engine/editorial.py (E-STORY1)
LOCK_STEP: StepDefinition                           # ('manuscript_lock', ('',))
def fixed_form_problems(text: str) -> list[str]     # spec 02 §6.7 punt 1 en 5; leeg = klopt
def spread_sha256(text: str) -> str                 # sha256_text van de vaste vorm
def build_lock(manuscript: ArtifactRecord, review: ArtifactRecord, *, previous: Mapping[str, Any] | None = None,
               waived: Sequence[Mapping[str, Any]] = ()) -> dict   # zonder scene_ids (die vult LOCK_STEP); impact t.o.v. previous
    # waived = de uitkomst van waived_findings; de vergrendeling bewaart haar (§18.5)
def waived_findings(review: Mapping[str, Any], *, results: Sequence[QAResult], labels: Sequence[QALabel],
                    decisions: Sequence[Mapping[str, Any]] = ()) -> list[dict]
    # wat een mens aanvaardde of onterecht noemde: [{finding_id, label, actor, reason}]; ook 'accept' bij twijfel over het
    # thema (decisions: de inhoud van de human_decision-documenten); voor passes, build_lock en MANUSCRIPT_STEP (E-STORY2)
def plate_problems(plate: Mapping[str, Any], *, figures: Sequence[Mapping[str, Any]], things: Sequence[Mapping[str, Any]],
                   rooms: Standard) -> list[dict]
    # wie en wat er op één plaat staat (§18.5): [{"check", "detail"}], leeg = goed; ook voor de kaart (E-STORY2) en een
    # brief_change (E-VIS1)
def verify_lock(backend: Backend, lock: ArtifactRecord) -> list[str]            # scèneversies == vergrendelde tekst
def count_words(text: str, rule: Standard) -> int   # de telregel (spec 02 §5.3)
def code_checks(manuscript: Mapping[str, Any], *, brief: Mapping[str, Any], analysis: Mapping[str, Any],
                standards: StandardSet) -> list[dict]   # {"check", "severity", "spread_no", "detail", "basis": "deterministic"}
def passes(review: Mapping[str, Any], *, waived: Collection[str] = ()) -> bool
    # geen blocker/major buiten waived (finding_ids met een menselijk label false_positive/accepted; een blocker
    # alleen als false_positive, VR-02); er is geen totaalscore
def review_shape_problems(review: Mapping[str, Any], *, manuscript: Mapping[str, Any],
                          previous: Mapping[str, Any] | None) -> list[str]
    # NL; leeg = bruikbaar. O.a.: een veld van §2.3 ontbreekt; spread_no buiten het manuscript; 'decorative' zonder
    # bevinding bij criterium 3; een vorige bevinding zonder uitkomst. Niet bruikbaar = mislukte poging (§6.3)
def changed_outside_scope(previous: Mapping[str, Any], revised: Mapping[str, Any], scope: Sequence[int]) -> list[int]
    # spreads buiten de herzieningsopdracht waarvan spread_sha256 veranderde; niet leeg = mislukte poging
def revision_scope(review: Mapping[str, Any]) -> list[int]   # spreads die herzien moeten
def fit_problems(spreads: Sequence[Mapping[str, Any]]) -> list[dict]
    # VR-27: past elke spreadtekst met haar nadruk in het tekstvak van V2 (layout.measure_story; spread 1 met opening=True);
    # {"check": "text_fits" | "emphasis", "severity": "critical", "spread_no", "detail", "basis": "deterministic"}; nooit
    # inkorten of verkleinen; de melding zegt hoeveel regels korter het moet
def tidy_quotes(text: str, *, editorial: Standard) -> str   # rechte aanhalingstekens en apostrofs gekruld: ‘Kijk!’, auto’s,
    # ’s avonds; welke afgekorte woorden met een apostrof beginnen, staat als lijst in editorial@1.1
def phrase_problems(text: str, *, editorial: Standard, keep: Collection[str] = ()) -> list[dict]
    # {"kind": "forbidden" | "brand", "found", "instead"}; ook voor de verhaalkaart (E-STORY2) en 'Samen praten' (E-BOOK);
    # keep: merkwoorden waarvoor een mens 'keep' koos (story_brief.brands, §18.4)
def reading_problems(task: str, answer: Mapping[str, Any], *, manuscript: Mapping[str, Any],
                     previous: Mapping[str, Any] | None = None) -> list[str]
    # is het antwoord van één lezer bruikbaar (§18.5)? NL; niet leeg = mislukte poging van die lezer, nooit van de schrijver
def assemble_review(*, manuscript: Mapping[str, Any], manuscript_artifact_id: int, version_no: int,
                    code_checks: Sequence[Mapping[str, Any]], facts: Mapping[str, Any], fresh: Mapping[str, Any],
                    theme: Mapping[str, Any], standards: StandardSet, followup: Mapping[str, Any] | None = None,
                    previous: Mapping[str, Any] | None = None, last_version: bool = False) -> dict
    # één editorial_review uit de losse lezingen, alleen met code; 'weet niet' wordt een bevinding (§18.5)

# engine/story.py (E-STORY2)
CONCEPT_STEP: StepDefinition                        # ('story_concept', ('',))
MANUSCRIPT_STEP: StepDefinition                     # ('manuscript', ('',)): schrijven -> beoordelen -> herzien, begrensd
def cards_request(*, brief: Mapping, analysis: Mapping, standards: StandardSet, available: Collection[str] | None = None,
                  problems: Sequence[Mapping] = ()) -> TextRequest       # drie verhaalkaarten in één vraag (§18.4)
def card_problems(card: Mapping, *, brief: Mapping, analysis: Mapping, standards: StandardSet,
                  available: Collection[str] | None = None) -> list[dict]   # {"check", "severity", "detail"}; alleen code
def choose_card_request(*, cards: Sequence[Mapping], brief: Mapping, standards: StandardSet) -> TextRequest
def writer_request(*, brief: Mapping, card: Mapping, plates: Sequence[Mapping], analysis: Mapping, standards: StandardSet,
                   revision: Mapping | None = None) -> TextRequest       # met de route letterlijk in de invoer (H3)
def facts_request(*, manuscript: Mapping, brief: Mapping, analysis: Mapping, code_checks: Sequence[Mapping],
                  standards: StandardSet) -> TextRequest                 # lezer 2: de tekst naast de antwoorden (§18.5)
def fresh_request(*, manuscript: Mapping, age: int, standards: StandardSet) -> TextRequest   # lezer 3: alleen titel, tekst, leeftijd
def theme_request(*, manuscript: Mapping, theme: str, standards: StandardSet) -> TextRequest  # lezer 4: themavervangingstest
def followup_request(*, manuscript: Mapping, previous: Mapping, findings: Sequence[Mapping], scope: Sequence[int],
                     standards: StandardSet) -> TextRequest              # alleen vanaf versie 2, ná de losse lezingen
def mock_concept(request: TextRequest, context: CallContext) -> dict
def mock_choice(request: TextRequest, context: CallContext) -> dict
def mock_write(request: TextRequest, context: CallContext) -> dict
def mock_review(request: TextRequest, context: CallContext) -> dict      # kiest de vorm op request.task

# engine/storyboard.py, engine/promptcompiler.py (E-VIS1)
STORYBOARD_STEP: StepDefinition                     # ('storyboard', ('',)); maakt de stappen per scène en kaft
def brief_checks(brief: Mapping[str, Any], *, plate: Mapping[str, Any], lock: Mapping, figures: Sequence[Mapping],
                 entities: Sequence[Entity], previous: Sequence[Mapping], rooms: Standard, template: Standard,
                 editorial: Standard) -> list[dict]
    # §5.3, §18.6 en de poort van §18.7; plate = het item van deze bladzijde uit storyboard.plates
def book_checks(briefs: Sequence[Mapping], *, rooms: Standard, available: Collection[str] | None = None) -> list[dict]
def used_zones(brief: Mapping[str, Any], view: RoomView) -> tuple[RoomZone, ...]     # waar op deze plaat geschilderd wordt
def invalidation_scope(old_lock: Mapping | None, new_lock: Mapping, *, old_storyboard: Mapping | None,
                       brief_changes: Sequence[Mapping] = ()) -> dict
    # spec 02 §2.6 (§5.9): {"rule_by_spread": {n: regel}, "asked": [n], "copied": [n], "cover": bool}
def corrections_for(ctx: StepContext, scope: str) -> list[InputRef]   # §6.2; ook gebruikt door de compiler
def mock_storyboard(request: TextRequest, context: CallContext) -> dict
PROMPT_STEP: StepDefinition                         # ('prompt_compile', ('scene', 'cover'))
@dataclass(frozen=True)
class ReferenceUse:
    role: str                                       # PROMPT_REFERENCE_ROLES
    key: str; image_id: int | None; master_id: int | None; sha256: str; is_mock: bool; label: str
@dataclass(frozen=True)
class CompiledPrompt:
    scope: str; text: str; negative_text: str
    references: tuple[ReferenceUse, ...]            # volgorde en grens van spec 03 punt 18
    settings: dict[str, str]                        # aspect_ratio, image_size, template, template_version, template_sha256
    manifest: dict                                  # inhoud prompt_manifest (§5.4)
class PromptCompileError(ValidationError): ...      # open plaatshouder, ontbrekende canon, onbekende referentie, vrije tekst
def never_in_prompt(*, lock: Mapping[str, Any], figures: Sequence[Mapping], entities: Sequence[Entity],
                    editorial: Standard) -> tuple[str, ...]
    # wat nooit in een beeldopdracht mag staan: titel, ondertitel, de acht teksten, elke naam uit het gezin en elk merkwoord
    # (§18.7)
def free_text_problems(text: str, *, template: Standard, never: Sequence[str]) -> list[str]
    # de ene poort voor vrije tekst van een model of een mens; NL, leeg = goed
def compile_scene_prompt(*, brief: Mapping, view: RoomView, plate: Mapping[str, Any], references: Sequence[ReferenceUse],
                         template: Standard, style: Standard, never: Sequence[str], image_size: str = "4K",
                         corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt
    # plate: het item uit reference_plan.plates {plate_key, sha256, is_mock}; corrections: [{slot, text, question}], ook als
    # dezelfde vaker is gevraagd: de compiler zet haar één keer in de opdracht en telt in het manifest `times` (§18.7);
    # geen verhaaltekst, titel of naam in de opdracht (§18.7): elke compile_* houdt de hele opdracht nog eens naast never
def compile_cover_prompt(*, cover_brief: Mapping, references: Sequence[ReferenceUse], template: Standard, style: Standard,
                         never: Sequence[str], image_size: str = "4K",
                         corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt
def compile_reference_prompt(*, plan_item: Mapping, references: Sequence[ReferenceUse], template: Standard, style: Standard,
                             never: Sequence[str], view: RoomView | None = None, plate: Mapping[str, Any] | None = None, image_size: str = "4K",
                             corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt   # view en plate: het portret
def image_note(ctx: StepContext, note: str, *, target: str, sequence: int = 0) -> list[dict]
    # een opmerking van een mens (Nederlands) -> [{slot, text}] in het Engels voor de beeldopdracht (§18.7); rol storyboard,
    # purpose en taak 'image_note'; target 'scene' | 'cover' | 'portrait' | 'object'; voor E-REF en E-FB
def mock_image_note(request: TextRequest, context: CallContext) -> dict
def compile_for_scene(backend: Backend, project_id: int, scene_id: int, *, standards: StandardSet | None = None) -> CompiledPrompt   # het Lab: dezelfde compiler
def save_prompt(backend: Backend, project_id: int, compiled: CompiledPrompt, *, scene_id: int | None, model: str,
                actor: str) -> PromptVersion        # één prompt per scope; identieke nieuwste versie = die versie

# engine/references.py (E-REF)
PLAN_STEP: StepDefinition                           # ('references', ('',)); maakt de stappen ref:<KEY>
REF_STEP: StepDefinition                            # ('references', ('ref',))
def plan_references(entities: Sequence[Entity], storyboard: Mapping, *, figures: Sequence[Mapping], toy: Mapping | None,
                    plates: Sequence[Mapping], standard: Standard) -> dict   # inhoud reference_plan (§18.8); elke ref_key in de
    # vorm van ref_scope (§4.6)
def portrait_order(figures: Sequence[Mapping], *, toy: Mapping | None = None) -> list[dict]
    # van links naar rechts: {"figure_id", "name"}; heeft de knuffel een naam, dan "Lucas met Beer"
def resolve_masters(backend: Backend, config: JobConfig, *, is_mock: bool) -> dict[str, ReferenceUse | None]   # None in live = master_missing
@dataclass(frozen=True)
class PlateUse:
    plate_key: str; sha256: str; is_mock: bool; plate_id: int | None; data: bytes    # plate_id: room_plates.id, alleen live
def resolve_plate(backend: Backend, project_id: int, plate_key: str, *, image_size: str, is_mock: bool) -> PlateUse | None
    # live de vrijgegeven versie, mock de proefkamer MOCK-<plate_key>, NONE-PAPER-DAY altijd paper_plate; None = master_missing
@dataclass(frozen=True)
class PaintedImage:
    data: bytes                                     # teruggeplakt; het ruwe antwoord als plakken niet kon of als er geen basis is
    usable: bool                                    # False: niet 2 op 1 of te klein; telt als poging, met een critical op vraag 1
    result: GatewayResult
    base: bytes | None; mask: bytes | None          # voor ImageCheckInput
    settings: dict[str, str]                        # voor generation_settings (§18.9)
def paint_image(ctx: StepContext, request: ImageRequest, *, plate: PlateUse | None = None, mask: bytes | None = None,
                sequence: int = 0) -> PaintedImage
    # §18.9 punt 2 en 3, voor het portret, de voorwerpen, elke plaat en de kaft; zet base_image en mask zelf in de aanvraag;
    # heeft het antwoord een content_box, dan snijdt hij precies dat deel uit (zonder verlies) vóór het terugplakken

# engine/illustration.py, engine/autorevise.py (E-ART)
ART_STEP: StepDefinition                            # ('scene_art', ('scene', 'cover'))
COMPARE_STEP: StepDefinition                        # ('comparative_qa', ('',))
def regression(previous: Sequence[QAResult], current: Sequence[QAResult]) -> list[QAFinding]   # VS10 / CV-12: eerder goed, nu fout
def choose(attempts: Sequence[Mapping[str, Any]], *, waived: Collection[int] = ()) -> int | None
    # image_id van de eerste poging zonder blokkerende bevinding buiten waived (qa_result-ids met een menselijk
    # label false_positive/accepted); geen totaalscore
def can_keep(kept_manifest: Mapping[str, Any], manifest: Mapping[str, Any], *, keep_slots: Sequence[str]) -> bool   # §5.4

# engine/visualqa.py (E-VQA)
@dataclass(frozen=True)
class ImageCheckInput:
    image: ImageRecord; data: bytes; target: str     # 'scene' | 'cover' | 'portrait' | 'object'
    brief: Mapping[str, Any]; spec: PrintSpec; requested_aspect: str    # brief: scènebrief, kaftbrief of plan-item
    base: bytes | None = None; mask: bytes | None = None                # vraag 2: niets veranderd buiten het vlak
    approved: Mapping[str, str] = field(default_factory=dict)           # vraag 6: goedgekeurde versies, sleutel -> sha256
    used: Mapping[str, str] = field(default_factory=dict)               # vraag 6: wat het manifest gebruikte
def printed_region(image: ImageRecord, spec: PrintSpec, *, target: str) -> tuple[float, float, float, float]   # met layout.place_image
def deterministic_checks(inp: ImageCheckInput, *, standard: Standard, cover_standard: Standard, is_mock: bool) -> list[QAFinding]
def paper_problems(data: bytes, *, standard: Standard) -> list[str]
    # vraag 3 en 5 op één bestand: links leeg en de kleur van het papier; NL, leeg = goed. E-REF meet hiermee elke kamerplaat
    # vóór het eerste betaalde beeld (§18.8)
def vision_checks(target: str, *, brief: Mapping[str, Any], standard: Standard, cover_standard: Standard,
                  previous: Mapping[str, Any] | None = None) -> tuple[VisionCheck, ...]
    # alleen de vragen die bij deze brief horen (applies_when, §18.10); previous = de brief van de vorige plaat
def skipped_questions(target: str, *, brief: Mapping[str, Any], standard: Standard, cover_standard: Standard,
                      previous: Mapping[str, Any] | None = None) -> list[dict]   # [{question, reason}], voor het rapport
def findings_from_readings(readings: Sequence[GatewayResult], checks: Sequence[VisionCheck], *, image_ids: Sequence[int],
                           scene_id: int | None, level: str, target_type: str) -> list[QAFinding]
    # één of twee lezingen van dezelfde vragen; alleen goed als elke lezing 'pass' geeft met zekerheid medium of high (§18.10)
def judge_image(ctx: StepContext, inp: ImageCheckInput, *, story_text: str = "", references: Sequence[ImageInput] = (),
                previous: Mapping[str, Any] | None = None, attempt: int = 1,
                excused: Mapping[str, str] | None = None) -> list[QAFinding]
    # excused: vraag -> Nederlandse reden, alleen voor de proef van de controleur (PROEF, §18.16). Zo'n vraag wordt niet
    # gemeten en niet gesteld, vraagt geen basis of voorbeeld, geeft geen bevinding en houdt de lezingen niet tegen
    # eerst code; na een critical van de code geen betaalde lezing, anders twee losse (sequence 1 en 2); bouwt de vraag zelf
    # (beeld, basis, voorbeelden, detailvakken, tekst en brief) en slaat niets op; voor E-REF en E-ART. attempt gaat alleen
    # in de metadata (niet in de vraag en niet in request_hash), zodat een gescripte fout per poging te richten is
def corrections_from(findings: Sequence[QAResult], *, brief: Mapping[str, Any], checks: Standard,
                     cover_checks: Standard) -> list[dict]
    # [{slot, text, question}] (Engels), ernstigste eerst: elke blokkerende vraag één opdracht, alleen uit bevindingen
def detail_tiles(data: bytes, *, max_side: int = 2576) -> tuple[ImageInput, ...]
    # het afgedrukte deel in vakken op volle resolutie (label "DETAIL:<rij>,<kolom>"), voor controles met
    # detail: true in visual_checks (gezichten, handen, randen; spec 04 §3.5); het overzicht verkleint de adapter
def perceptual_hash(data: bytes) -> int             # dHash 64 bit
def near_duplicates(hashes: Mapping[int, int], *, max_distance: int) -> list[tuple[int, int]]
    # alleen een signaal (severity 'signal', QA-NEW04); max_distance is een drempel met status HYPOTHESE
def mock_judge(request: VisionRequest, context: CallContext) -> dict

# engine/bookflow.py, engine/bookreview.py (E-BOOK)
LAYOUT_STEP: StepDefinition                         # ('layout', ('',))
ASSEMBLE_STEP: StepDefinition                       # ('book_assemble', ('',))
AWAIT_STEP: StepDefinition                          # ('await_review', ('',)); job_transition 'awaiting_human_review'
RELEASE_STEP: StepDefinition                        # ('release', ('',)); job_transition 'completed'
def build_layout(*, lock: Mapping[str, Any], cover_image_id: int | None, portrait: Mapping[str, Any] | None, dedication: str,
                 search: Sequence[Mapping[str, Any]], talk: Mapping[str, Any], colophon: str) -> dict
    # het V2-boek (v2_layout, §18.11); gaat naar BookService.save_layout
def back_pages_request(*, lock: Mapping, briefs: Sequence[Mapping], standards: StandardSet, comments: Sequence[str] = (),
                       problems: Sequence[str] = ()) -> TextRequest      # 'Zoek mee' en 'Samen praten'
def back_page_problems(answer: Mapping[str, Any], *, lock: Mapping, briefs: Sequence[Mapping],
                       standards: StandardSet) -> list[str]
def places_request(*, items: Sequence[Mapping], plates: Sequence[ImageInput], standard: Standard) -> VisionRequest   # taak search_places
def mock_back_pages(request: TextRequest, context: CallContext) -> dict
def mock_places(request: VisionRequest, context: CallContext) -> dict
def book_is_mock(backend: Backend, plan: BookPlan, *, job_is_mock: bool) -> bool
def integral_check(ctx: StepContext, plan: BookPlan, review_export: BookExport, lock: ArtifactRecord) -> dict   # inhoud book_qa_report
    # verify_lock, check_exact_text, volledigheid (elke spread een gekozen beeld met status 'selected', de kaft), lettertypen,
    # open blokkerende bevindingen, en de vraag 'book' over de bladzijden van de review-PDF (altijd een signaal, §18.10)
def review_package(ctx: StepContext, plan: BookPlan, review_export: BookExport, report: ArtifactRecord) -> dict
def notices_for(ctx: StepContext) -> tuple[str, ...]   # ("Gemaakt met voorlopige standaarden",) als standards.not_approved() niet leeg is
def notices_for_project(backend: Backend, project_id: int) -> tuple[str, ...]   # voor wie geen stap is (de knop in het Lab);
    # notices_for gebruikt haar

# engine/feedback.py (E-FB)
FEEDBACK_STEP: StepDefinition                       # ('feedback', ('review',))
def analyse_feedback(review: BookReview, *, lock: Mapping, storyboard: Mapping, package: Mapping,
                     classify: Callable[[Sequence[FeedbackItem]], list[dict]]) -> dict   # feedback_analysis; package: review_package
def revision_plan(analysis: Mapping[str, Any], *, lock: Mapping, storyboard: Mapping, steps: Sequence[StepRecord]) -> dict   # revision_plan
def mock_classify(request: TextRequest, context: CallContext) -> dict
```

### 4.10 Orchestrator (CTX: de pijplijn; O1: runner en api; T14: de CLI)

`orchestrator/__init__.py` en `orchestrator/pipeline.py` (CTX, ronde 4: de pijplijn is contract voor elk stappakket)

```python
@dataclass(frozen=True)
class PipelineNode:
    step_key: str; scope_kind: str
    after: tuple[str, ...]          # step_keys die eerst klaar moeten zijn (regel in §6.2)
    handler: str                    # "kinderboek.engine.story:CONCEPT_STEP", lui geladen
    label: str                      # Nederlands, voor schermen
PIPELINE: tuple[PipelineNode, ...]  # §5.1, in deze volgorde
def resolve(node: PipelineNode) -> StepDefinition | None     # None: module bestaat nog niet -> blocked internal_error "stap nog niet gebouwd"
def initial_steps() -> list[tuple[str, str]]                 # de stappen met scope '' t/m await_review
def dependencies(step: tuple[str, str], existing: Sequence[StepRecord]) -> list[StepRecord]
def dependents(step: tuple[str, str], existing: Sequence[StepRecord]) -> list[StepRecord]   # transitief
```

`orchestrator/runner.py` (O1)

```python
GatewayFactory = Callable[[Backend, JobRecord, JobConfigVersion, StepRecord, StepRunRecord], Gateway]
@dataclass(frozen=True)
class RunReport:
    job_id: int; status: str; status_reason: str; steps_run: int; steps_reused: int
    calls_made: int; calls_reused: int; message: str
class Runner:
    def __init__(self, backend: Backend, *, name: str | None = None, lease_seconds: int = 900,
                 env: Mapping[str, str] | None = None, gateway_factory: GatewayFactory | None = None,
                 sleep: Callable[[float], None] = time.sleep, now: Callable[[], str] | None = None) -> None   # name: "engine:<host>-<pid>"
    def run(self, job_id: int, *, max_steps: int | None = None) -> RunReport
def main(argv: Sequence[str] | None = None) -> int   # python -m kinderboek.orchestrator.runner JOB_ID: run_job tot een
                                                     # wachtstand; het achtergrondproces van het Lab (start_background_run)
```

`orchestrator/api.py` (O1) — de vaste ingang voor het Lab, de CLI en later de webshop

```python
@dataclass(frozen=True)
class SubmissionResult:
    job_id: int | None              # None: een lopende productie stopt eerst (nieuwere intakeversie)
    project_id: int; submission_id: int; created: bool; status: str; message: str
@dataclass(frozen=True)
class StepView:
    step_key: str; scope: str; label: str; status: str; status_reason: str; runs: int
    cost_micros: int; duration_seconds: float; evidence: str      # proven | simulated | unproven_quality | ''
@dataclass(frozen=True)
class JobStatus:
    job_id: int; project_id: int; mode: str; status: str; status_reason: str; status_label: str
    message: str; questions: tuple[dict, ...]; steps: tuple[StepView, ...]
    cost_micros: int; budget_micros: int; duration_seconds: float
    model_switches: tuple[ModelSwitch, ...]
    evidence: dict                  # {"is_mock": bool, "labels": {"proven": n, "simulated": n, "unproven_quality": n}}
    review_fingerprint: str; review_export_id: int | None; updated_at: str
@dataclass(frozen=True)
class ReviewResult:
    job_id: int; book_review_id: int; decision: str; status: str; message: str
@dataclass(frozen=True)
class JobOutputs:
    job_id: int; fingerprint: str; is_mock: bool
    manuscript_lock_id: int | None; review_export_id: int | None; released_export_id: int | None
    final_export_id: int | None; artifacts: dict[str, int]       # "kind" of "kind@scope" -> artifact_id

def submit_questionnaire(backend: Backend, payload: Mapping[str, Any], *, source: str, external_id: str,
                         intake_version: int = 1, actor: str, mode: str = "mock",
                         config_overrides: Mapping[str, Any] | None = None, budget_micros: int | None = None,
                         paid_calls_approved_by: str = "") -> SubmissionResult
    # een bestaande inzending zonder productie (crash tussen inzending en productie) krijgt er alsnog een
def run_job(backend: Backend, job_id: int, *, runner: str | None = None, max_steps: int | None = None,
            env: Mapping[str, str] | None = None, gateway_factory: GatewayFactory | None = None,
            sleep: Callable[[float], None] = time.sleep, now: Callable[[], str] | None = None) -> RunReport
def start_background_run(backend: Backend, job_id: int) -> int
    # start [sys.executable, "-m", "kinderboek.orchestrator.runner", str(job_id)] met KINDERBOEK_DATA_DIR van deze
    # backend en geeft het pid; het Lab leest daarna de status uit de database (geen run_job in de Streamlit-thread)
def job_status(backend: Backend, job_id: int) -> JobStatus
def latest_job(backend: Backend, project_id: int) -> JobStatus | None
def submit_review(backend: Backend, job_id: int, *, decision: str, fingerprint: str, reviewer: str,
                  feedback: Sequence[Mapping[str, Any]] = (), note: str = "") -> ReviewResult   # via backend.decisions
def job_outputs(backend: Backend, job_id: int) -> JobOutputs
def decide(backend: Backend, job_id: int, *, kind: str, actor: str, reason: str,
           data: Mapping[str, Any] | None = None) -> JobStatus      # kind in taxonomy.DECISION_KINDS; via backend.decisions
def cancel_job(backend: Backend, job_id: int, *, actor: str, reason: str) -> JobStatus
def resume_job(backend: Backend, job_id: int, *, actor: str, reason: str) -> JobStatus   # awaiting_human_review -> queued
@dataclass(frozen=True)
class LiveReadiness:
    paid_calls_enabled: bool; keys: Mapping[str, bool]; refusals: tuple[str, ...]    # keys: dienst -> is er een bruikbare sleutel
def live_readiness(*, env: Mapping[str, str] | None = None) -> LiveReadiness
    # leest alleen, via services.settings; geeft nooit (een deel van) een sleutel terug; voor het Lab, de CLI en trials
```

`python -m kinderboek.orchestrator` (`__main__.py`, T14):

| Opdracht | Doet |
|---|---|
| `submit (--profile NAAM [--variant confirmed\|original] \| --file PAD) [--mode mock\|live] [--external-id ID] [--intake-version N]` | `submit_questionnaire`; drukt job_id |
| `run JOB [--max-steps N]` | `run_job` |
| `status JOB` | `job_status` als tabel |
| `review JOB --approve\|--changes --reviewer NAAM [--comment TYPE:ID:TEKST ...] --fingerprint F` | `submit_review` |
| `outputs JOB` | `job_outputs` met paden van de PDF's |
| `resume JOB --actor NAAM --reason TEKST` | `resume_job` |
| `decide JOB --kind SOORT --actor NAAM --reason TEKST [--data JSON]` | `decide`; zonder `--kind` toont hij welke beslissing er wacht en met welke opdracht je die neemt (ook het gezinsportret) |
| `budget JOB --project USD\|--job USD --actor NAAM --reason TEKST` | het budget van het project of van de productie, in dollars (zoals alle bedragen), via `decide` en `backend.production` |
| `masters list\|import\|release\|retire …` | de merkmasters (`backend.references`) en de kamerplaten (`backend.rooms`); vrijgeven vraagt altijd een naam |
| algemeen: `--data-dir PAD` | zet `KINDERBOEK_DATA_DIR` voor deze aanroep |

### 4.11 Lab en demo (LAB, T14)

| Scherm (`lab/views/`) | Toont / doet | Roept aan |
|---|---|---|
| `production.py` | één productieoverzicht: intake en personalisatie, stappen (status, pogingen, kosten, duur), manuscript, het hele boek (review-PDF als plaatjes), illustraties en kaft, bevindingen (met bewijslabel en `evidence_note`), alle revisies, modelwissels, kosten en verwerkingstijd, het opschrift "Gemaakt met voorlopige standaarden" zolang dat geldt; goedkeuren of gericht afkeuren per tekst/scène/beeld/kaft/opmaak; besluiten (budget van productie en project, betaalde aanroepen, prijsplafond, opnieuw proberen, bevindingen aanvaarden, kaft kiezen) | `api.job_status`, `api.job_outputs`, `api.submit_review`, `api.decide`, `api.start_background_run`, `engine.preview.rasterize` |
| `new_production.py` | productie starten uit een fictief profiel of geplakte JSON | `profiles`, `api.submit_questionnaire`, `api.start_background_run` |
| `masters.py` | merkmasters importeren, vrijgeven, intrekken | `backend.references.*_master` |
| `improvements.py` | verbeterkandidaten bekijken en (met testbewijs) een status geven | `backend.improvements` |
| `qa_labels.py` | automatische uitkomsten labelen (terecht, onterecht, gemist, bewust aanvaard); de regressieset | `backend.qa` |

`kinderboek.demo_production` (T14): `main(argv: Sequence[str] | None = None) -> int`; `python -m
kinderboek.demo_production [--profile sophie] [--data-dir PAD]` maakt in een (nieuwe of opgegeven) datamap een
volledige mockproductie tot `awaiting_human_review` en drukt job_id, de paden van de review-PDF en het manifest, en
de waarschuwing dat alles MOCK is. Bij het gezinsportret stopt hij en zegt hij hoe je verder gaat; met
`--approve-as NAAM` gaat hij door onder die naam (de engine verzint nooit een naam).

`kinderboek.orchestrator.trials` (PROEF): `main(argv: Sequence[str] | None = None) -> int`; `python -m
kinderboek.orchestrator.trials plate|checker|series` (§18.16): de proefplaat bij twee diensten, de proef van de
controleur en de testreeks. Live weigert hij met één lijst van wat nog ontbreekt.

### 4.12 Standaard V2 (V2-STD, V2-KERN, V2-BEELD, V2-OPM; ronde 5a)

Nieuwe namen van ronde 5a. Wat ze doen staat in §17. Wijzigt een pakket een signatuur die hierboven al stond
(`ImageRequest`, `KEY_ENVS`, `JobConfig`, `load_profile`, `all_profiles`, `Profile`), dan past het die regel hierboven in
dezelfde commit aan.

`engine/standards/__init__.py` en `profiles/__init__.py` (V2-STD), naast §4.7

```python
def choice_label(contract: Standard, field_key: str, value: str) -> str    # het Nederlandse label van een keuze; ValidationError als hij niet bestaat
def image_words(contract: Standard, field_key: str, value: str) -> str     # de vaste Engelse woorden bij een keuze uit plaatjes (§17.3)

CONTRACT_VERSIONS = ("1.1", "1.2")
```

`core/rooms.py` (V2-KERN)

```python
def room_plate_key(room: str, view: str, light: str = "day") -> str        # "LIVING-ROOM-WHOLE-DAY"; ValidationError bij een andere vorm

@dataclass(frozen=True)
class RoomPlate:
    id: int; plate_key: str; room: str; view: str; light: str; version_no: int; sha256: str; file_ext: str
    mime_type: str; byte_size: int; width: int; height: int; original_filename: str
    properties: dict            # {"color_mode", "has_icc", "dpi"?, "ratio", "print_ppi"}
    source_note: str; rights_note: str; status: str        # imported | released | retired
    imported_by: str; imported_at: str; released_by: str; released_at: str | None
    retired_by: str; retired_at: str | None; note: str

class RoomPlateService:
    def __init__(self, db: Database, files: FileStore) -> None
    def import_plate(self, room: str, view: str, light: str, data: bytes, filename: str = "", *, source_note: str,
                     imported_by: str, rights_note: str = "", note: str = "") -> RoomPlate
    def release_plate(self, plate_id: int, *, released_by: str, note: str = "") -> RoomPlate   # alleen een mens; 2 op 1; het bestand is er nog
    def retire_plate(self, plate_id: int, *, retired_by: str, note: str = "") -> RoomPlate
    def get_plate(self, plate_id: int) -> RoomPlate
    def plates(self, *, plate_key: str | None = None) -> list[RoomPlate]
    def released_plate(self, plate_key: str) -> RoomPlate | None
    def released_plates(self) -> dict[str, RoomPlate]                      # plate_key -> de vrijgegeven versie
    def plate_bytes(self, plate: RoomPlate) -> bytes                       # nagerekend, zoals master_bytes

FAMILY_PORTRAIT_KEY = "FAMILY-PORTRAIT"                                    # core/references.py: alleen een mens keurt haar goed (§17.5)
def set_reference_status_in(conn, reference_id: int, status: str, *, decided_by: str, note: str = "") -> ProjectReference
    # core/references.py: ReferenceService.set_reference_status op een open verbinding (§4.2), voor decide (O1, ronde 5)

class Backend:
    @functools.cached_property
    def rooms(self) -> "RoomPlateService":       # RoomPlateService(self.db, self.files)
```

`services/painter.py`, `engine/rooms.py` en `engine/plates.py` (V2-BEELD)

```python
def paint_on_base(base: bytes, mask: bytes, spec: PaintSpec) -> bytes      # proefschilder: figuren in het vlak, en expres kleine veranderingen erbuiten

@dataclass(frozen=True)
class RoomZone:                 # een vlak of vaste plek, als deel van de plaat
    key: str; label: str        # Nederlands
    box: tuple[float, float, float, float]                                 # links, boven, rechts, onder (0..1)
    words: str = ""             # Engels, voor de beeldopdracht

@dataclass(frozen=True)
class RoomView:                 # één kijkhoek met één stand, uit rooms@0.1
    plate_key: str; room: str; view: str; light: str
    distance: str               # "far" | "close"
    label: str                  # Nederlands
    paint_zones: tuple[RoomZone, ...]; spots: tuple[RoomZone, ...]
    description: str            # Engels, voor de beeldopdracht
    fixed: tuple[str, ...]      # wat vastligt (Nederlands, voor de controles)
    measured: bool

@dataclass(frozen=True)
class ViewWish:                 # wat de verhaalkaart voor één plaat vraagt; "" = geen voorkeur
    spread: int; room: str = ""; view: str = ""; distance: str = ""; light: str = "day"

@dataclass(frozen=True)
class ViewChoice:
    spread: int; plate_key: str
    reason: str = ""            # Nederlands; alleen als de keuze afwijkt van de wens

@dataclass(frozen=True)
class ViewPlan:
    choices: tuple[ViewChoice, ...]
    problems: tuple[str, ...]   # Nederlands; niet leeg = zo kan het boek niet

def room_views(rooms: Standard) -> dict[str, RoomView]                     # plate_key -> kijkhoek, ook "NONE-PAPER-DAY" (zonder kamer)
def choose_views(wishes: Sequence[ViewWish], rooms: Standard, *, available: Collection[str] | None = None) -> ViewPlan
def view_problems(plate_keys: Sequence[str], rooms: Standard, *, available: Collection[str] | None = None) -> list[str]

def plate_size(image_size: str) -> tuple[int, int]                         # IMAGE_SIZES[("2:1", image_size)]
def base_image(plate: bytes, size: tuple[int, int]) -> bytes               # PNG op maat; verkleinen mag, vergroten nooit
def paper_plate(size: tuple[int, int]) -> bytes                            # effen papier: zonder kamer
def proof_plate(view: RoomView, size: tuple[int, int]) -> bytes            # herkenbare proefkamer, alleen voor mock
def build_mask(zones: Sequence[RoomZone], size: tuple[int, int]) -> bytes  # grijstinten-PNG: wit = mag, zachte rand binnen het vlak

@dataclass(frozen=True)
class PasteReport:
    png: bytes; sha256: str; width: int; height: int
    changed_outside: int        # geteld in png, na het terugplakken; hoort 0 te zijn
    model_changed_outside: float                                           # deel van de pixels buiten het vlak dat het model zelf veranderde (0..1)
    painted_size: tuple[int, int]                                          # de maat die het model gaf, vóór bijsnijden en verkleinen

def paste_back(base: bytes, painted: bytes, mask: bytes) -> PasteReport
def count_changed_outside(base: bytes, result: bytes, mask: bytes) -> int
```

`core/taxonomy.py` en `engine/layout.py` (V2-OPM)

```python
BOOK_FORMATS: Mapping[str, str]                                            # "free" | "v2" -> Nederlands label
EMPHASIS_KINDS: Mapping[str, str]                                          # "loud" | "whisper" -> Nederlands label
V2_TEMPLATE = "v2_spread"
V2_PAPER_COLOR = "#FDEBD4"
V2_TEXT_COLOR = "#452E1E"
V2_FONT_FAMILY = "liberation_serif"
V2_FONT_SIZES = {"normal": 21.4, "loud": 30.0, "whisper": 19.0}
V2_LINE_SPACING = 1.22
V2_PARAGRAPH_GAP_MM = 7.5
V2_TEXT_ZONE: Mapping[str, float]                                          # 28-120 mm bij 22,5-187,5 mm, in procenten van 420 x 210 mm
V2_QUIET_ZONE_RIGHT = 30.0
V2_FOLD_ZONE = (46.0, 54.0)
V2_EDGE_MARGIN_MM = 10.0
V2_PLATE_RATIO = (1.99, 2.01)
V2_SCENE_COUNT = 8
V2_PAGE_COUNT = 24
V2_SEARCH_COUNT = 5
V2_BOOK_LAYOUT: Mapping[str, Any]                                          # de opmaak van een V2-boek zonder scènes

@dataclass(frozen=True)
class StoryMeasure:
    fits: bool; line_count: int; height_mm: float; frame_height_mm: float
    excess_lines: int           # hoeveel regels het te lang is (0 als het past)
    too_wide: tuple[str, ...]   # woorden die breder zijn dan het tekstvak
    unmatched: tuple[str, ...]  # nadruk die niet in de tekst staat

def v2_layout(scene_ids: Iterable[int] = ()) -> dict                       # klaar voor books.save_layout, zoals master_layout
def first_sentence(text: str) -> str                                       # de eerste zin van het boek: die krijgt 30 pt
def measure_story(text: str, *, emphasis: Sequence[Mapping[str, str]] = (), opening: bool = False) -> StoryMeasure
    # precies dezelfde zetregels als het boek, bij 21 x 21 cm; zonder boek, bestand of database
```

## 5. De 17 stappen: pijplijn, documenten en tabellen

### 5.1 Overzicht

`orchestrator.pipeline.PIPELINE` in deze volgorde. "Na" = de afhankelijkheidsregel van §6.2.

| Opdracht | step_key | scope | Module (pakket) | Na | Rol(len) | Documenten (`artifacts`) | Bestaande tabellen die de stap schrijft |
|---|---|---|---|---|---|---|---|
| 1 Intake | — (`api.submit_questionnaire`) | — | O1 + C2 | — | — | — | `intake_submissions`, `projects`, `production_jobs`, `production_job_configs`, `production_steps` |
| 2 Inputvalidatie | `intake_validate` | '' | `engine/intake.py` (E-IN) | — | editor (alleen IV-11, IV-14) | `intake_normalized`, `clarification_request` | — |
| 3 Personalisatie | `personalization` | '' | `engine/personalization.py` (E-IN) | intake_validate | — | `personalization_analysis` | — |
| 4 Story Brief | `story_brief` | '' | `engine/storybrief.py` (E-BRIEF) | personalization | — | `story_brief` | — |
| 5 Story Bible | `story_bible` | '' | `engine/storybible.py` (E-BRIEF) | story_brief | — | — | `bible_entities`/`_versions` (personalization, story, character), `snapshots` |
| 6 Manuscript | `story_concept` | '' | `engine/story.py` (E-STORY2) | story_bible | writer | `story_concept` | — |
| 6-7 Schrijven, redactie, revisie | `manuscript` | '' | `engine/story.py` + `editorial.py` | story_concept | writer, editor | `manuscript` (versie per ronde), `editorial_review` (idem) | `qa_results` (target `manuscript`) |
| 7 Vastleggen | `manuscript_lock` | '' | `engine/manuscript.py` (E-STORY1) | manuscript | — | `manuscript_lock` | `scenes`/`scene_versions` (tekst), story-singleton (`book_title`, `full_text`) |
| 8 Storyboard | `storyboard` | '' | `engine/storyboard.py` (E-VIS1) | manuscript_lock | storyboard | `storyboard`, `scene_brief@scene:<id>`, `cover_brief@cover` | `scene_versions` (`illustration_brief`), location/object-entiteiten, `style`-singleton, `production_steps` (per scène + kaft) |
| 9 Referenties | `references` | '' en `ref:<KEY>` | `engine/references.py` (E-REF) | storyboard; `ref:*` na het plan | illustrator, vision | `reference_plan`, `prompt_manifest@ref:<KEY>`, `image_qa_report@image:<id>` | `images` (kind `reference`), `image_entities`, `project_references`, `prompts`, `qa_results`, `reviews`, `issues` |
| 10 Prompts | `prompt_compile` | `scene:<id>`, `cover` | `engine/promptcompiler.py` (E-VIS1) | alle `references`; volgorde: `scene_art` van de vorige scène | — | `prompt_manifest@<scope>` | `prompts`, `prompt_versions` |
| 11-13 Beeld, QA, correctie | `scene_art` | `scene:<id>`, `cover` | `engine/illustration.py` + `autorevise.py` (E-ART), `visualqa.py` (E-VQA) | `prompt_compile` van dezelfde scope | illustrator, vision | `image_qa_report@image:<id>` (met de correctie voor de volgende poging) | `images` (kind `generated`), `qa_results`, `reviews`, `issues` |
| 12-13 Vergelijkend | `comparative_qa` | '' | `engine/illustration.py` (E-ART) | alle `scene_art` | vision | `comparative_qa_report` | `qa_results`, `reviews`, `issues`; stuurt scènes terug (`stale`) |
| 14 Opmaak | `layout` | '' | `engine/bookflow.py` (E-BOOK) | comparative_qa | — | `page_plan` | `book_layout_versions` |
| 15 Integrale controle | `book_assemble` | '' | `engine/bookflow.py` + `bookreview.py` (E-BOOK) | layout | vision (integraal) | `book_qa_report` | exportpoging + `book_exports` (kind `review`), `qa_results` (target `book`) |
| 16 Wachten | `await_review` | '' | `engine/bookflow.py` (E-BOOK) | book_assemble | — | `review_package` | productie → `awaiting_human_review`, project → `in_review` |
| 17 Feedback | `feedback` | `review:<id>` | `engine/feedback.py` (E-FB) | een beoordeling `changes_requested` | editor (indeling) | `feedback_analysis`, `revision_plan` | `improvement_candidates`; stappen `stale` |
| 17 Vrijgave | `release` | '' | `engine/bookflow.py` (E-BOOK) | een geldige goedkeuring | — | — | exportpoging + `book_exports` (`released`; `final` alleen als toegestaan, O-14), productie → `completed`, project → `completed` |

`feedback` en `release` worden pas aangemaakt als de productie `revision_requested` of `approved` is. Een stap die
een singleton van de Story Bible bijwerkt, leest de huidige versie en zet alleen zijn eigen sleutels (geen
pingpong tussen stappen). Merkmasters: in live-modus leest `references` de vrijgegeven `brand_masters`; ontbreekt
er een, dan `blocked` `master_missing`. In mockmodus maakt `references` herkenbare stand-ins als
projectreferentie (`MOCK-VIS-S01`, `MOCK-VIS-L01`, rol `style_master`/`layout_master`, `is_mock = 1`), geschilderd
door de mockschilder met "MOCK – geen echte master" erop.

### 5.2 Waar het manuscript staat en het bewijs van exacte overname

- Elke schrijfronde is een versie van `artifacts(kind='manuscript')`, elk oordeel een versie van
  `editorial_review`. **De enige bron** daarna is `artifacts(kind='manuscript_lock')`: titel, per spread de tekst
  in de vaste vorm (spec 02 §6.7) met sha256, en per spread `scene_id` + `scene_version_id`.
- `LOCK_STEP` schrijft per spread één scène (`position = spread_no`): de bestaande scène krijgt alleen een nieuwe
  versie als de tekst veranderde; een nieuwe spread = `SceneService.create`; een vervallen spread = de scène
  archiveren en haar stappen `skipped`. De story-singleton krijgt `book_title` en `full_text` (spreads met een lege
  regel ertussen).

| Schakel | Bewijs (code) | Blokkeert | Test |
|---|---|---|---|
| manuscript past (VR-27) | `fit_problems(...)` in `MANUSCRIPT_STEP`, vóór het oordeel: een spread die niet past wordt een code-bevinding; de schrijver herziet alleen die spread (telt als poging) | ja, tot de grens van `max_manuscript_versions`, dan `editorial_not_passed` | `test_editorial.py::test_fit_problem_on_long_spread` |
| manuscript → vergrendeling | `fixed_form_problems(text) == []` en `typeset.print_text(text) == text` (een tekst die door de opschoning zou veranderen wordt niet vastgelegd); vergrendelde tekst == tekst van de beoordeelde versie | ja: code-bevinding `critical`, terug naar de schrijver | `test_manuscript.py::test_lock_refuses_text_that_print_text_changes`, `::test_lock_text_equals_reviewed_version` |
| vergrendeling → scènes | `verify_lock(backend, lock)`: sha256 van elke huidige scèneversie == sha256 in de vergrendeling; in `LOCK_STEP` en opnieuw in `book_assemble` | ja: `book_check_failed` | `test_manuscript.py::test_verify_lock_detects_scene_edit` |
| scènes → PDF | `engine.check_exact_text(plan, pdf)` (L2) op de review-PDF: per pagina na `print_text`; zichtbare tekens, leestekens en alinea-einden tellen, regeleinden van de opmaak niet | ja: `book_check_failed` | `test_engine_outputs.py::test_exact_text_detects_changed_character` (L2), `test_scenarios_full.py::test_exact_transcription_manuscript_to_pdf` (T14) |
| vergrendeling → prompt | de prompt bevat de vergrendelde tekst letterlijk en geen open plaatshouder | ja: `PromptCompileError` | `test_promptcompiler.py::test_prompt_contains_exact_locked_text` |

Een tekstwijziging in het Lab na het vergrendelen valt zo bij `book_assemble` op en blokkeert: tekst verandert
alleen via de redactie (feedback → `manuscript` → `manuscript_lock`).

### 5.3 Scènebriefs

`artifacts(kind='scene_brief', scope='scene:<scene_id>')`; een leesbare samenvatting gaat ook naar
`scene_versions.illustration_brief` (bestaande schermen). De velden volgen spec 03 §3.2. Wat per ronde verandert
zonder dat het beeld verandert, staat **niet** in de inhoud maar in `sources` en het manifest: het `scene_brief_id`
(= artifact-id), de versies van project, intake, Story Bible en manuscript, de spreadtekst (`exact_story_text`,
`word_count`, `spread_sha256`). Zo blijft de brief van een ongeraakte spread byte voor byte gelijk (§5.9).

```json
{"scene_id": 12, "spread_index": 3, "age_profile": "age_4_5",
 "story_context": {"brief": "…", "age": 5, "baby_status": "…", "timeline": "…"},
 "narrative_beat": "…",
 "time_and_location": {"entity_id": 7, "name": "…", "time_of_day": "…", "timeline": "…"},
 "characters_and_poses": [{"entity_id": 3, "name": "…", "action": "…", "emotion": "…", "body_language": "…", "gaze": "…"}],
 "out_of_frame": [{"entity_id": 4, "reason": "…"}],
 "framing": {"view": "…", "distance": "…", "angle": "…", "composition": "…"},
 "props": [{"entity_id": 9, "name": "…", "role": "…", "origin_spread": 2}],
 "locked_elements": ["…"], "intended_changes": ["…"], "negatives": ["…"],
 "layout_type": "TEXT_PLUS_ART", "render_mode": "ARTWORK_ONLY",
 "text_safe_zone": {"left": 6.0, "right": 32.0, "top": 12.0, "bottom": 88.0},
 "gutter_safe_zone": {"center": 50.0, "half_width": 3.8},
 "accent_brief": null, "differs_from": [{"scene_id": 11, "how": "…"}],
 "checks": [{"check": "…", "severity": "…", "detail": "…"}]}
```

- `layout_type` ∈ `TEXT_PLUS_ART`, `FULL_ART` (spec 03 §3.3); `FULL_ART` alleen als de vergrendelde spread geen
  tekst heeft (`no_text_reason` en `image_requirement` gevuld, wat `manuscript_form` standaard niet toestaat, VR-11).
- `text_safe_zone` komt uit `taxonomy.MASTER_TEXT_ZONE` (L1); `gutter_safe_zone` rekent code uit de drukspecificatie
  (`safe_margin_mm + gutter_extra_mm` aan elke kant van de vouw, in procenten van de spreadbreedte: 16 mm op
  426 mm = 3,8); geen van beide verzint een getal.
- `render_mode` is altijd `ARTWORK_ONLY` (de productieregel van spec 03 §3.4); `accent_brief: null` wordt in P09 `NONE`.
- `cover_brief@cover` heeft de velden van spec 03 §7.3 plus `title` en `subtitle`, letterlijk uit de vergrendeling
  (code-check: gelijk aan `manuscript_lock.title`/`subtitle`).

`brief_checks` (code, spec 03 punt 19): elk veld gevuld; elk personage, elke plek en elk voorwerp bestaat in de Story
Bible; geen gezinslid dat niet in de analyse staat; de babyfase klopt met de tijdlijn; camerastandpunten verschillen
genoeg; **geen uniek verhaalvoorwerp vóór de spread waarin het ontstaat** (`props[].origin_spread`, QA-NEW03,
template B08); **elke alinea van het manuscript is aan precies één spread toegewezen**. Een fout is een
`critical` code-bevinding: het storyboard vraagt de spread opnieuw (telt als poging), daarna `blocked`
`book_check_failed`. Een menselijke goedkeuring van het storyboard (voorstel van spec 03 punt 19 voor de pilot) is
een open beslissing, standaard uit (O-26).

### 5.4 Prompts: één compiler, de bestaande prompttabellen

- `promptcompiler` vult de template van de standaard `prompt_template@1.1` (Master V1.1, sectie D) met de
  scènebrief, de vergrendelde spreadtekst, de Story Bible en de referenties. Een open plaatshouder (`[…]`, `{…}`,
  `<<…>>`, een lege naam) of een referentie zonder bestand = `PromptCompileError`. Het Lab gebruikt dezelfde functie
  (`compile_for_scene`). De vaste tekst van de template verandert nooit; de compiler vult alleen de twaalf vakken:

| Vak | Gevuld uit | Als er niets is (vaste waarde, VOORSTEL spec 03 §5.4) |
|---|---|---|
| P01 `[TITLE]` | `manuscript_lock.title` | — (verplicht) |
| P02 `[INDEX]` | `spread_index` | — |
| P03 referenties | de geordende `ReferenceUse`s: rol, sleutel, versie (punt 18) | — |
| P04 verhaalcontext | `story_context` | — |
| P05 scène | `narrative_beat`, `time_and_location`, `characters_and_poses` + `out_of_frame`, `props`, `framing`; plus correcties voor P05 | — |
| P06 bedoelde wijzigingen | `intended_changes`; plus correcties voor P06 | eerste spread: `NONE (FIRST SPREAD)` |
| P07 vast | `locked_elements`; plus correcties voor P07 | — |
| P08 layout | `layout_type` | — |
| P09 accent | `accent_brief` | `NONE` |
| P10 tekstmodus | `render_mode` | — |
| P11 exacte tekst | de spreadtekst uit de vergrendeling, letterlijk | tekstloze spread: `NONE (WORDLESS SPREAD)` |
| P12 uitsluitingen | `negatives`; plus correcties voor P12; bij 16:9 met uitsnede (O-24) altijd ook de zin dat niets belangrijks in de bovenste en onderste 5 % van het beeld staat | `NONE` + die zin |

  `test_promptcompiler.py::test_every_slot_filled_from_named_field` (E-VIS1) vult elk vak uit precies dit veld.
- Een correctie is `{"slot": "P05"|"P06"|"P07"|"P12", "text"}`: `correction_for` (E-ART) neemt het vak uit
  `visual_checks` (elke controle noemt het vak van haar correctie); een opmerking van een mens gaat standaard naar
  P05. De compiler voegt de tekst achter de inhoud van dat vak toe, in de volgorde van `corrections_for` (§6.2).
- Opslag: per scope één `prompts`-rij (`name` = "Automatisch · scène <id>" / "Automatisch · kaft" /
  "Automatisch · referentie <KEY>", `purpose` = `illustration` of `character_sheet`, `scene_id` bij scènes) en een
  `prompt_versions`-rij met `text`, `negative_text`, `model` (het gevraagde beeldmodel) en `settings`
  (`CompiledPrompt.settings`). Een identieke nieuwste versie wordt hergebruikt (`PromptService.add_version` weigert
  een identieke versie, dus `save_prompt` kijkt eerst).
- Status: de engine zet nooit `approved`; zijn prompts blijven `experimental` (afwijking D20). Goedgekeurde
  productieconfiguratie is de template-standaard, niet een prompt per boek.
- `prompt_manifest@<scope>`: `{prompt_id, prompt_version_id, template{key, version, sha256}, spread{spread_index,
  spread_sha256, word_count}, scene_brief_sha256, slots{P01 … P12: sha256}, references[{role, key, version_no,
  sha256, is_mock}], model{provider, model, aspect_ratio, image_size}, crop{from_ratio, to_ratio, top_px,
  bottom_px}, corrections[{slot, text}]}`. Herkomst (ids van brief, vergrendeling, referenties en masters, de
  instellingenversie en de gepinde standaarden) staat in `sources`, niet in de inhoud: een nieuwe vergrendeling die
  deze spread niet raakt, geeft hetzelfde manifest en dus geen nieuw beeld (INH-02, D27). Elk beeld verwijst terug
  via `images.prompt_version_id` en `generation_settings["prompt_manifest_id"]`.
- **Beeld houden.** Heeft X al een gekozen beeld en verschilt het nieuwe manifest van het manifest van dat beeld
  alleen in vakken uit `config.keep_image_on_slot_change` (standaard `("P01",)`: een nieuwe titel), met gelijke
  referenties, model, template en uitsnede, dan houdt `scene_art X` dat beeld zonder aanroep (`outputs.kept_from_
  prompt_version_id`). Het manifest van dat beeld is dat van de gekozen poging (`generation_settings
  ["prompt_manifest_id"]`), niet dat van de laatste poging; omdat `corrections_for` de automatische correcties van
  een mislukte poging blijft meegeven zolang de brief gelijk is, verschilt het nieuwe manifest daarvan alleen in de
  titel (`test_illustration.py::test_kept_image_after_failed_first_attempt`, E-ART). Een andere spreadtekst (P11) geeft standaard een nieuw beeld: de exacte tekst staat in elke
  concrete prompt en de tekstzone past zich aan de tekstlengte aan (spec 03 §5.4, B07); dat botst met spec 02 §2.6
  rij 1 (D26, O-22). Zet de eigenaar `P11` in de lijst, dan meet de stap de tekstzone van het bestaande beeld
  opnieuw met de nieuwe tekst (code, VS05/VS06) en houdt het alleen als die slaagt.
- Volgorde en grens van de referenties (spec 03 punt 18, standaard `reference_roles@0.1`): `STYLE_MASTER`,
  `LAYOUT_MASTER`, `CHARACTER`, `LOCATION`, `OBJECT`, `PREVIOUS_SPREAD`; hooguit 14; inkorten eerst
  `PREVIOUS_SPREAD`, dan `OBJECT`. Eerdere spreads zijn de gekozen beelden van eerdere scènes; ze staan in het
  manifest en niet in `project_references` (D5). Ze tellen niet mee in de vingerafdruk van de stap (§6.2).
- **Beeldverhouding (O-24, spec 03 §10.8).** Standaard vraagt de engine 16:9 op 4K (5440 × 3060) en snijdt bij het
  plaatsen bij tot 2:1 (L1 `place_image`, §4.4: 302 px, de helft boven en de helft onder); het manifest legt de
  uitsnede vast. De tekstzonecontroles (VS05, VS06) meten op het beeld ná de uitsnede; VS08 blokkeert als de gemeten
  verhouding meer dan 2 % afwijkt van de gevraagde, of als de uitsnede groter moet zijn dan het profiel toestaat.
  `test_visualqa.py::test_text_zone_measured_after_crop` (E-VQA, niet-vierkant).

### 5.5 Kaft en referenties in de beeldtabellen

| Wat | Tabel en velden | Status |
|---|---|---|
| Spread | `images(kind='generated', scene_id, prompt_version_id, generator='<provider>:<served_model>')`, `generation_settings` = `{call_id, job_id, step_key, scope, attempt, purpose='scene', is_mock, requested_model, served_model, aspect_ratio, image_size, prompt_manifest_id}` | `candidate` → `selected` (de eerste poging zonder blokkerende bevinding) of `rejected` |
| Kaftbeeld | idem met `scene_id = NULL`, `purpose='cover'` | `candidate`/`rejected`; de keuze is `layout["cover"]["image_id"]`: de engine stelt de geslaagde kandidaat voor, een mens beslist (`decide(choose_cover)` of feedback `cover`) (D21) |
| Referentie | `images(kind='reference')` via `import_reference(..., entity_ids, prompt_version_id, generator, generation_settings)` + `project_references(ref_key, role, version_no, image_id, entity_id)` | `candidate` → `provisional` (geslaagde referentiecontrole: voorlopige canon) of `rejected`; `approved` alleen een mens; blijft `provisional` na vrijgave (D22, O-2) |
| Merkmaster | `brand_masters` (globaal, alleen een mens) | `imported` → `released` → `retired` |

`generation_settings` is een platte lijst tekst → tekst (`_shared.clean_settings`: waarden worden tekst, lege waarden
vallen weg): `call_id`, `job_id` en `attempt` als cijfers in tekst, `is_mock` als `"1"`/`"0"`; lees ze zo terug.
Herkomst = `prompt_version_id`, `generator`, `generation_settings` en de `provider_calls`-rij (`call_id`); versie =
`version_no` van de projectreferentie; hash = `images.sha256`; rol = `project_references.role` of het label in het
manifest. Een mockbeeld heeft `generator` `mock:mock-painter-1` (`MOCK_GENERATOR_PREFIX`).

### 5.6 Bevindingen: `qa_results`, `reviews` en `issues`

- **Elke** uitgevoerde controle wordt een `qa_results`-rij: ook `pass` en `not_executable` (met reden), met
  `basis`, `is_mock`, `rule_id` + `rule_version`, niveau (`individual`, `comparative`, `integral`).
- Met een beeld (`image_id`): daarnaast één `reviews`-rij per beeld per controle-uitvoering en een `issues`-rij per
  bevinding (`detected_by='automatic'`, `check_id`, ernst via `QA_SEVERITY_TO_ISSUE`). Zo werken de bestaande
  schermen (Beoordelen, Fouten) en de exportcontrole van ronde 1.
- **Zonder beeld** (manuscript, storyboard, prompt, opmaak, boek): alleen `qa_results` met `target_type` en
  `artifact_id`/`scene_id`, samengevat in het document (`editorial_review`, `storyboard.checks`, `book_qa_report`).
  Ook de redactie wordt zo vastgelegd, met de onderwerpen van spec 02 §3.12 als `rule_id` (spec 02 §3.13: er
  bestaan geen `ED-`nummers, en dit ontwerp maakt ze niet): `H1` … `H5`, `criterion:1` … `criterion:6`, `theme_test`,
  `length`, of de sleutel van de code-check; ernst `blocker` → `critical`, `major` → `reject`, `polish` →
  `signal`.
- Blokkerend = ernst `critical` of `reject` voor dat doel. Er is geen totaalscore: geen kolom, geen functie die
  scores optelt; `choose` kijkt alleen naar blokkerende bevindingen.
- Menselijke labels: `qa_labels` (`confirmed`, `false_positive`, `missed` zonder uitkomst, `accepted` met reden).
  `false_positive` en `accepted` bij een uitkomst van een stap zijn invoer van die stap: de stap telt die bevinding
  niet meer als blokkerend (`decide(accept_findings)`, §6.8).
  `QAService.regression_examples` levert de regressieset; `tests/test_visualqa_regression.py` (E-VQA) houdt een
  vaste set positieve en negatieve voorbeelden (geschilderd) voor de deterministische controles.

### 5.7 De vingerafdruk van het boek en de goedkeuring

1. `BookPlan.fingerprint` (L2): sha256 over ENGINE_VERSION, de geometrie van de drukspecificatie (zonder
   `dimensions_confirmed`, `source_note`, N2), de opmaakinstellingen (typografie, tekstvak, kaftbeeld), de teksten
   (titel, ondertitel, opdracht, slot, achterkant), per scène `[id, titel, story_text, opmaak, beeld-id, sha256,
   breedte, hoogte, probleem]` en het kaftbeeld.
2. `book_assemble` maakt de review-export met die fingerprint; `review_package.fingerprint` is dezelfde.
3. `submit_review` eist `fingerprint` == de fingerprint van de review-export van deze productie; de database eist een
   review-export met precies die fingerprint (`book_reviews_needs_review_export`).
4. Geldig = `BookService.valid_approval(project_id, fingerprint)`: de **nieuwste** beoordeling van het project is een
   goedkeuring van precies die fingerprint.
5. `release` rekent `build_plan(...).fingerprint` opnieuw uit. Anders dan de goedgekeurde (bijv. een tekst die in
   het Lab is gewijzigd terwijl het project `in_review` is) → de stap eindigt `succeeded` met `outputs =
   {"released_export_id": null, "changed_after_approval": true}` en `stale = (("book_assemble", ""),)`, zonder
   blokkade: de runner stelt het boek opnieuw samen en `await_review` zet de productie weer op
   `awaiting_human_review` met de nieuwe fingerprint. De oude goedkeuring geldt dan niet meer (alleen de nieuwste
   beoordeling van precies die fingerprint telt). De database weigert een `released`-export zonder geldige
   goedkeuring en een `completed` productie zonder `released`-export van die fingerprint.
   `test_bookflow.py::test_change_after_approval_needs_new_review` (E-BOOK).

### 5.8 Intake V1.1 en de personalisatievelden van de Story Bible

Het contract van spec 01 is de bron; de Story Bible is een afgeleide, leesbare weergave voor de bestaande schermen.
Alle feiten met herkomst staan in `personalization_analysis.facts` (`fact_id`, `question_key`, `source_text`,
`state`, `fact_class`, `markers`). `storybible.personalization_fields` vult alleen wat bevestigd is; onbekend blijft
leeg (nooit verzonnen). Typen volgen ronde 1 (A9: `child_age` geheel getal 1-12).

| Story Bible (`personalization`) | Uit de intake | Regel |
|---|---|---|
| `child_first_name` | `child_name` | letterlijk |
| `child_nickname` | — | leeg (V1.1 vraagt alleen de roepnaam) |
| `child_age` | `child_age` | alleen een geheel getal 1-12; `other` → leeg (IV-02 stopt eerder) |
| `child_pronouns` | `child_address_form` | `she` → "zij / haar", `he` → "hij / hem"; `die`, `by_name`, `other` → leeg: de schrijver gebruikt de naam en een code-check meldt een voornaamwoord bij die vormen (spec 01 GAP-31; O-23) |
| `child_birthday`, `hometown`, `giver`, `dedication` | — | leeg (niet gevraagd) |
| `hair` | `appearance.hair_color` + `appearance.hair_style` | "kleur, model"; `unknown`/`design_freely` → leeg, met markering in de analyse |
| `eyes`, `skin_tone`, `distinguishing_features` | `appearance.eye_color`, `.skin_tone`, `.distinguishing_features` | idem |
| `favourite_color` | `favourite_color` | letterlijk |
| `favourite_animal` | — | leeg (een huisdier is geen lievelingsdier) |
| `favourite_toy` | `favourite_toy.name` + `.description` | "naam – omschrijving" |
| `interests` | `interests[].normalized` (anders `source_text`) | één per regel |
| `companions` | `family_members[]` (+ `pet`) | per kaart "naam of aanspreeknaam – rol – uiterlijk"; elk afgebeeld lid wordt ook een `character`-entiteit |
| `occasion` | `baby_phase`, `sibling_kind` | vaste Nederlandse zin per waarde (bijv. "Er komt een broertje of zusje") |
| `wishes` | `must_include`, `must_avoid`, `wish_interpretations[]`, `must_have_details[]` | "Zeker meenemen: … / Niet noemen: …"; alleen bevestigde uitleg; de gekozen details staan bij "Zeker meenemen" |
| — | `favourite_food`, `special_moment`, `special_moment_with` | geen veld in de Story Bible (de velden van ronde 1 blijven); ze gaan als feit met herkomst naar de brief (leefwereld en relatie) en zo naar de schrijver |

Waar elk veld van `intake_contract@1.1` terechtkomt (Story Bible, brief, of alleen de analyse met een reden), staat
per sleutel in `story_brief@0.1` (`field_destinations`); `test_storybible.py::test_every_contract_field_mapped_or_explained`
(E-BRIEF) loopt alle sleutels van het contract af.

De hoofdpersoon wordt een `character` (rol "Hoofdpersoon", `age` "<n> jaar", uiterlijk zoals hierboven; kleding en
andere ontwerpkeuzes staan in `notes` als "ontwerpkeuze, geen feit"). De `story`-singleton krijgt `target_age`,
`language`, `theme`, `tone` (brief) en later `book_title`, `synopsis`, `full_text` (lock). De `style`-singleton
vult `storyboard` (E-VIS1) met de stijltekst uit `prompt_template`. Na `story_bible` maakt de stap een snapshot
("Story Bible na intake v<n>").

### 5.9 Feedback en ongeldig maken

`feedback` (scope `review:<id>`) deelt **elke** opmerking in (`feedback_analysis.items`: doel, klasse `book` of
`system`, route, scopes); bij twijfel geldt de zwaarste route (volgorde hieronder, van zwaar naar licht). Een
opmerking van klasse `system` wordt ook een verbeterkandidaat; die verandert niets aan prompts, regels, masters of
standaarden.

| Route | Wanneer | Wat `revision_plan` vastlegt | Eerste stap die opnieuw loopt (de rest volgt via §6.2) |
|---|---|---|---|
| `text` | de opmerking verandert tekst, of handeling of personen op meer dan één spread | `text_changes` als redactionele opdracht | `manuscript` → oordeel (met `change_kinds`) → vergrendeling → storyboard |
| `brief_change` | handeling, plek of personen van één spread ("mama houdt de baby vast, niet opa") | `brief_changes[{scope, comment}]` | `storyboard` (alleen X en zijn buren, regel `action`) |
| `cover_image` | de kaft zelf moet anders | correctie voor `cover` | `prompt_compile cover` |
| `image_only` | alleen hoe het beeld getekend is (kleur, detail, uitdrukking) | `corrections[{scope, slot, text, replaces_previous}]` | `prompt_compile <scope>` |
| `layout` | lettergrootte binnen `MASTER_FONT_SIZES`, paginaplan | `layout_changes` | `layout` |
| `cover_choice` | een andere kaftkandidaat | `cover_choice` | `layout` |
| `system` | over de werkwijze, niet over dit boek | verbeterkandidaat | — |

**Wat een gewijzigde vergrendeling raakt** (spec 02 §2.6, in `storyboard.invalidation_scope`, E-VIS1). De
beoordelaar markeert elke herziene spread in `editorial_review.change_kinds` (`wording`, `action`, `recurring` +
`element`); de vergrendeling neemt dat over in `impact`.

| Wijziging | Wordt opnieuw gevraagd aan het storyboardmodel | Beeld |
|---|---|---|
| alleen formulering (`wording`) | niets: de brief blijft byte voor byte gelijk | P11 verandert: standaard een nieuw beeld van die spread (D26, O-22) |
| handeling, plek of personen (`action`), of geen aantekening | die spread en haar directe buren | nieuw beeld als de brief verandert |
| terugkerend element (`recurring`) | elke spread waarvan de brief of de tekst dat element noemt | idem |
| titel of ondertitel | de kaftbrief; de titelpagina volgt in `layout` | spreads houden hun beeld (P01 staat in `keep_image_on_slot_change`) |
| volgorde, toegevoegde of vervallen spread | het hele storyboard | per spread als hierboven |

Twijfel = de zwaarste regel. Briefs die niet opnieuw zijn gevraagd, neemt de stap byte voor byte over (geen nieuwe
versie); `storyboard.invalidation` legt per spread de regel vast. De inputs van `manuscript`, `storyboard`,
`prompt_compile` en `layout` bevatten hun deel uit **alle** `revision_plan`s van deze productie (§6.2); `feedback`
zet die stappen bovendien expliciet `stale`. Daarna volgen QA, opnieuw samenstellen en `awaiting_human_review` met
een nieuwe fingerprint. Of selectief opnieuw tekenen met een echt storyboardmodel even zuiver werkt als met de
mock, is niet bewezen (§8.4).

## 6. Uitvoeren, hervatten, idempotentie, budget, reservemodel, gelijktijdigheid

### 6.1 De runner (`orchestrator/runner.py`, O1)

`Runner.run(job_id, max_steps=None)`:

1. `get_job`. Eindtoestand, `needs_input`, `blocked` of `awaiting_human_review` → niets doen; `RunReport` met de
   huidige status. `running` met een geldige lease van een ander → idem ("loopt al"). `running` met een verlopen
   lease → eerst `recover_interrupted(job_id=…)` (§6.5); de productie staat dan op `queued`.
2. `acquire_lease(job_id, name, seconds=lease_seconds)` (met de projectovergang, §3.8); `None` → zoals 1. De runner
   weigert te starten als `lease_seconds` kleiner is dan de grootste time-out van de providers in de instellingen
   plus 120 s (`ValidationError`); mock heeft geen time-out. Herhalingen van de SDK vangt de hulpthread van de
   gateway op (§6.6).
3. `ensure_steps(initial_steps())` (idempotent).
4. Hervalideren: voor elke `succeeded` stap `inputs()` en `input_fingerprint` opnieuw; anders dan
   `production_steps.input_fingerprint` → `mark_stale` ("invoer gewijzigd"). Zo valt een wijziging in het Lab op.
5. Lus, tot er geen uitvoerbare stap is of `max_steps` stappen zijn behandeld:
   1. Nieuwere intakeversie (`intake.latest(project_id).id != job.submission_id`) →
      `supersede(job.id, latest.id, config=…, budget_micros=…, owner=name)`: één transactie, oude productie
      `cancelled` `superseded`, nieuwe `queued` met dezelfde instellingen en hetzelfde budget, **zonder** goedkeurder
      van betaalde aanroepen; stop.
   2. Volgende uitvoerbare stap (§6.2); geen → 6.
   3. `renew_lease`.
   4. `pipeline.resolve(node)` is `None` → `release_lease(status='blocked', reason='internal_error',
      detail={"step_key", "scope", "message": "stap nog niet gebouwd: <handler>"})`; stop. De stap blijft
      `pending`: geen uitvoering zonder code.
   5. `refs = definition.inputs(ctx)` en `fp = input_fingerprint(refs, step_key=…, scope=…, handler_version=…)`.
   6. Hergebruik: is `fp` gelijk aan `production_steps.input_fingerprint` (de laatste geslaagde uitvoering van deze
      stap, dus ook de nieuwste documenten), dan `start_run` en meteen `complete_run('succeeded', outputs=<die van
      die uitvoering> + {"reused_from_run_id": id})`. Geen handler, geen aanroep, de afhankelijke stappen blijven zoals
      ze zijn. Twee stappen worden nooit hergebruikt: `await_review` en `release`. Hun werk is de overgang van de
      productie, niet hun uitvoer. Komt een oudere invoer terug (A → B → A), dan draait de stap gewoon; de gateway
      hergebruikt dan de antwoorden uit het grootboek (zelfde sleutel en vraag), dus zonder nieuwe betaalde aanroep.
      Alleen een beeld wordt dan wel opnieuw gemaakt: een nieuwe poging krijgt altijd een nieuw nummer (§6.3 punt 1).
   7. `run = start_run(step.id, input_fingerprint=fp, inputs=[r.as_list() for r in refs],
      job_config_id=latest_config(job_id).id, runner=name)`; `ctx.gateway = gateway_factory(backend, job,
      config_version, step, run)` (standaard `engine.gateway.make_gateway`, EF).
   8. `with backend.db.fenced(Fence(run.id, name)): result = definition.run(ctx)` en dan **één**
      `complete_run(run.id, owner=name, …)`:
      - `GatewayError e` → `status='blocked'`, `error_kind=e.block_reason`, `outputs={"call_id": e.call_id}`,
        `job_status='blocked'`, `job_reason=e.block_reason`, `job_detail` met `cause=e.cause`;
      - `ConflictError` (reservering kwijt, §6.6) → niets meer schrijven; stop (de nieuwe eigenaar herstelt);
      - `SimulatedCrash` → niet opvangen (in tests valt "het proces" daar weg);
      - een andere `Exception` → `status='failed'`, `error_kind='internal_error'`, `error_detail=clean_traceback(e)`,
        `job_status='blocked'`, `job_reason='internal_error'`;
      - anders `status=result.status`, `outputs`, `new_steps`, `stale` (bij een uitgevoerde geslaagde stap plus
        `dependents(step)`), `skipped`, en de productieovergang: `waiting_input` → `needs_input` (detail met
        `questions`), `blocked` → `blocked` (detail met `cause`), `result.job_transition` → die status. Na een
        overgang: stop.
6. Geen uitvoerbare stap en geen overgang. Zijn alle stappen `succeeded` of `skipped`, dan is er niets veranderd: de
   runner zet `await_review` één keer op `stale` ("Geen wijziging gevonden: het boek gaat opnieuw ter beoordeling.") en
   de productie wacht weer op een mens, met dezelfde fingerprint. Anders → `blocked` `internal_error` ("geen uitvoerbare
   stap"); dat kan alleen bij een fout in de pijplijn. `max_steps` bereikt → `release_lease(status='queued')`.

`run_job` = `production.reconcile(job_id, actor=<runner>)` en daarna `Runner(...).run(job_id, max_steps=...)`.

### 6.2 Afhankelijkheden, vingerafdruk, verouderen en hergebruik

Uitvoerbaar = status `pending` of `stale`, de productie is `running`, en elke afhankelijkheid is `succeeded` of
`skipped`. De runner neemt de eerste in `PIPELINE`; binnen één `step_key`: scènes op `position` (huidige
scèneversie), daarna `cover`; `ref:` in de volgorde van `PROMPT_REFERENCE_ROLES` en dan `ref_key`; `review:` op id.

| Stap | Hangt af van (alle bestaande stappen met die sleutel) |
|---|---|
| `personalization` … `manuscript_lock`, `storyboard` | de vorige in §5.1 |
| `references ''` | `storyboard` |
| `references ref:K` | `references ''` |
| `prompt_compile scene:N` | `storyboard`, alle `references`; **volgorde**: `scene_art` van de vorige niet-overgeslagen scène, `succeeded` met `outputs.selected_image_id` |
| `prompt_compile cover` | `storyboard`, alle `references` |
| `scene_art X` | `prompt_compile X` |
| `comparative_qa` | alle `scene_art` |
| `layout`, `book_assemble`, `await_review` | de vorige |
| `feedback review:N` | `await_review` |
| `release` | `await_review`; de stap controleert zelf de goedkeuring (§5.7) |

De volgorde-afhankelijkheid van `prompt_compile scene:N` is alleen volgorde: de gekozen beelden van eerdere scènes
gaan als `PREVIOUS_SPREAD` mee in de prompt (en staan in het manifest), maar **niet** in de vingerafdruk. Een nieuw
beeld van scène 2 maakt scène 3 dus niet ongeldig; de samenhang bewaakt `comparative_qa`, waarvan de invoer alle
gekozen beelden zijn (O-16).

**Vingerafdruk.** `input_fingerprint = sha256_json({"step": step_key, "scope": scope, "handler": handler_version,
"inputs": sorted([r.kind, r.ref, r.sha256] for r in refs)})`. Het `id` van een `InputRef` is alleen herkomst (het
staat in `step_runs.inputs`): een nieuwe versie met dezelfde inhoud geeft dezelfde vingerafdruk. Nooit in de
invoer: budget, plafonds, `max_price_micros`, goedkeurder, lease, uitvoerings- of aanroepnummers, `mock.faults`
(storingen zijn transport, geen inhoud). Wel: de gebruikte rollen (`config_part(config, "roles.<rol>")`), de gepinde standaarden (soort `standard`,
met sha256), `mock.seed` in mockmodus, en `ENGINE_VERSION` (soort `engine`) bij `layout`, `book_assemble` en
`release`.

**Invoer per stap** (elke `InputRef` met id en sha256; "deel" = sha256 van alleen dat deel):

| Stap | Invoer |
|---|---|
| `intake_validate` | inzending (`payload_sha256`) en de lagere versies met dezelfde identiteit; `intake_contract`, `intake_rules`; `roles.editor`; besluiten `resolve_open_decision` voor deze stap |
| `personalization` | `intake_normalized`; `personalization_rules`, `length_profiles` |
| `story_brief` | `personalization_analysis`; `story_brief`; besluiten `resolve_open_decision` voor deze stap |
| `story_bible` | `personalization_analysis`, `story_brief` |
| `story_concept` | `story_brief`, `personalization_analysis`; `story_concept`, `writer_instructions`, `length_profiles`; `roles.writer` |
| `manuscript` | idem + `story_concept`; `reviewer_instructions`, `editorial`, `counting_rule`, `manuscript_form`; `roles.editor`; `max_manuscript_versions`; de tekstopmerkingen uit alle `revision_plan`s van deze productie (deel); de labels `false_positive`/`accepted` bij uitkomsten van deze stap en het laatste besluit voor deze stap; drukspecificatie + typografie van de opmaak (voor `fit_problems`) |
| `manuscript_lock` | nieuwste `manuscript` en `editorial_review` |
| `storyboard` | `manuscript_lock`; huidige versies van de personage-entiteiten en de `story`-singleton (plekken en voorwerpen maakt het storyboard zelf); de briefopmerkingen uit alle `revision_plan`s van deze productie (deel); `storyboard`, `prompt_template`; `roles.storyboard`. Het vorige storyboard en zijn vergrendeling (eigen uitvoer) leest `run()` voor `invalidation_scope`; ze staan niet in de invoer |
| `references ''` | `storyboard`; entiteiten; `reference_roles`; `config.masters`; vrijgegeven `brand_masters` (live) |
| `references ref:K` | het item K van `reference_plan` (deel); `reference_prompt`, `prompt_template`; `roles.illustrator`, `roles.vision`; `max_image_attempts`, `failed_output_attempts` |
| `prompt_compile X` | `scene_brief`/`cover_brief` van X; de spread van X en de titel uit de vergrendeling (deel: `text`, `sha256`, `image_requirement` en `title`, bij `cover` ook `subtitle`; geen ids); de huidige projectreferenties en masters (sha256); `prompt_template` of `cover_prompt`; `roles.illustrator`; `corrections_for(ctx, X)` (zie onder) |
| `scene_art X` | `prompt_manifest` van X; `visual_checks`, `cover_checks`; `roles.illustrator`, `roles.vision`; `max_image_attempts`, `failed_output_attempts`, `keep_image_on_slot_change`; de labels `false_positive`/`accepted` bij uitkomsten van X en het laatste besluit voor X |
| `comparative_qa` | de gekozen beelden van alle scènes en het kaftvoorstel (id + sha256); `visual_checks`; `roles.vision`; `max_comparative_rounds` |
| `layout` | `manuscript_lock`; gekozen beelden; kaftkeuze (besluit `choose_cover`, anders het voorstel van `scene_art cover`); `config.book`; opmaakopmerkingen uit alle `revision_plan`s (deel); drukspecificatie; `page_plan`; engine |
| `book_assemble` | opmaakversie; huidige scèneversies; gebruikte beelden; drukspecificatie; `manuscript_lock`; engine; `roles.vision`; de fingerprint die `build_plan` nu uitrekent (zo kan `release` na een wijziging nooit een hergebruikte samenstelling krijgen) |
| `await_review` | nieuwste `book_qa_report` en de review-export (id, fingerprint) |
| `feedback review:N` | beoordeling N; het `review_package` waarop zij antwoordt, met de vergrendeling en het storyboard **zoals daarin vastgelegd** (vaste ids, niet "nieuwste"); `roles.editor` |
| `release` | de goedkeuring (id, fingerprint) en de review-export; engine |

**Correcties.** `corrections_for(ctx, X)` (E-VIS1) geeft de correcties voor X in deze productie
(`ArtifactService.list(..., job_id=...)`), in volgorde van artifact-id, als `InputRef`s met de sha256 van alleen
die correctie: (1) automatische correcties uit `image_qa_report.correction` (met `target_scope == X`) en uit
`comparative_qa_report.send_back` (met `scope == X`), alleen zolang hun `brief_sha256` gelijk is aan de huidige brief
van X (een nieuwe brief maakt oude automatische correcties vervallen); (2) correcties van een mens uit
`revision_plan.corrections` voor X; een correctie met `replaces_previous` vervangt de eerdere correcties van een mens
voor X. Dat is alleen zo als de nieuwe opmerking een eerdere terugneemt of tegenspreekt; bij twijfel niet, want elke
poging begint op de schone kamer en wat vervangen is, is weg. (3) Een correctie bij een bevinding die een mens aanvaardde
of vals alarm noemde (`qa_labels`; `question` van de correctie wijst de uitkomst van dat verslag aan), telt niet mee.
Aanvaardt een mens zo een poging, dan tellen ook de verslagen van latere pogingen van vóór dat besluit niet meer. De
beeldopdracht is dan weer precies die van het aanvaarde beeld, en een latere nieuwe formulering houdt dat beeld. Een
latere ronde zonder nieuwe correctie voor X verandert de invoer van `prompt_compile X` dus niet, en er
ontstaat geen lus. Stuurt `comparative_qa` scènes terug, dan geeft de stap `stale = tuple(("prompt_compile", s)
for s in send_back_scopes)` en nooit `scene_art` (die zou dezelfde vingerafdruk hebben en hergebruikt worden).

**Tellers en hun venster.** `failed_output_attempts`: per vraag van de gateway binnen één uitvoering. Rondes van
`comparative_qa`: de eigen rapporten van deze productie sinds de laatste uitgevoerde `await_review` of het laatste
besluit van een mens over deze stap, wat later is; na
`max_comparative_rounds` met nog een blokkerende bevinding: `visual_qa_not_passed`. Pogingen van `scene_art X`:
sinds het laatste gekozen beeld van X of het laatste menselijke besluit voor X, wat later is. Een `retry` begint
zo een nieuw venster; `accept_findings` laat de stap eerst de laatste poging opnieuw beoordelen met `choose(...,
waived=…)`, zonder aanroep en zonder nieuwe `qa_results`, `reviews` of issues (§6.8).

**Een beeldpoging loopt over twee stappen.** Alleen `prompt_compile` stelt prompts samen (één compiler, één plek).
Vindt `scene_art X` een blokkerende fout, dan legt de stap de gerichte correctie vast in het `image_qa_report`,
eindigt `succeeded` met `outputs = {"selected_image_id": null, "correction_requested": true, "attempt": k}` en
geeft `stale = (("prompt_compile", X),)`. De runner neemt dan eerst `prompt_compile X` (vroeger in `PIPELINE`),
daarna `scene_art X` opnieuw; poging k telt binnen het venster hierboven; bij k > `max_image_attempts`: `blocked`
`visual_qa_not_passed`. Vóór elke import zoekt de stap `find_image_for_call(call_id)`: een hergebruikt antwoord uit
het grootboek (na een onderbreking) geeft zo het bestaande beeld terug, met zijn status. Geeft de dienst bij een
andere aanroep een bestand dat al bij X hoort, dan weigert de beeldservice de import (A7); de stap eindigt `failed`
met die melding, nooit met het oude beeld. Na het kiezen sluit `scene_art X` de open automatische issues van de mislukte pogingen
(`QAService.resolve_superseded_issues`, eigen transactie, bij een herhaling opnieuw). `comparative_qa` en `layout`
weigeren te draaien zolang een scène geen gekozen beeld heeft (`blocked` `internal_error`; komt alleen voor bij een
fout in de keten). `references ref:K` doet zijn pogingen binnen één uitvoering, met `compile_reference_prompt` van
E-VIS1.

**Verouderen en hergebruik.** Na elke uitgevoerde geslaagde stap worden alle (transitief) afhankelijke stappen
`stale` (`mark_stale` is een filter: alleen `succeeded`, `failed`, `blocked`, `waiting_input`; `pending`, `running`
en `skipped` blijven zoals ze zijn). Een `stale` stap waarvan de vingerafdruk gelijk is aan die van zijn laatste
geslaagde uitvoering wordt hergebruikt (§6.1 punt 5.6): dat kost een `inputs()`-aanroep, geen provider. Zo wordt na feedback alleen opnieuw gedaan wat werkelijk andere invoer
heeft. `storyboard` zet de stappen van vervallen scènes op `skipped` en maakt ze voor nieuwe scènes aan.

### 6.3 De gateway (`engine/gateway.py`, EF)

Voor elke `text`/`image`/`vision(request, role=…, purpose=…, sequence=…)` binnen één uitvoering:

1. `key = idempotency_key(project_id, step_key, scope, purpose, sequence)`, `h = request_hash(request)`. Een stap
   die dezelfde vraag bewust opnieuw stelt, geeft een ander `sequence`:
   - **bij een beeld** 1 plus het aantal beelden van deze scope in dit project dat al een `image_qa_report` heeft. Een
     nieuwe poging geeft zo altijd een nieuw beeld, ook als een mens twee keer precies hetzelfde vraagt; na een
     onderbreking is het nummer nog hetzelfde en komt het betaalde antwoord terug;
   - **bij elke andere vraag** `ctx.sequence_base()` plus een eigen nummer onder de 100 (de versie, de ronde, de
     lezing). De basis is 100 keer het aantal besluiten `retry` van een mens over deze stap in dit project die vielen
     nadat de inhoud was afgekeurd (`status_reason` = `editorial_not_passed`, `visual_qa_not_passed` of
     `book_check_failed`). Zonder die basis kreeg de stap na zo'n besluit het afgekeurde antwoord weer uit het
     grootboek. Een `retry` na een storing telt niet mee: wat al betaald is, blijft bruikbaar. De twee lezingen van een
     beeld (1 en 2) hebben geen basis nodig: een ander beeld is een andere vraag.
   - **Een antwoord dat het schema volgt, maar door de eigen controle van de stap zakt** (een citaat dat niet in de tekst
     staat, een brief die een regel breekt), staat in het grootboek als `succeeded`. Dezelfde vraag met hetzelfde nummer
     geeft dus hetzelfde antwoord. Elke herhaling krijgt daarom een volgend eigen nummer, hooguit `failed_output_attempts`
     vragen in totaal. Lukt het dan nog niet, dan stopt de stap met een reden die als afgekeurde inhoud telt, nooit met
     `provider_needs_human` of `internal_error`: anders krijgt een mens die opnieuw laat proberen dezelfde antwoorden.
2. Eerder geweigerd: `ledger.was_rejected(project_id, h)` → `ProviderRejected`; geen rij, geen aanroep.
3. Hergebruik: `ledger.find_reusable(project_id, key, h, is_mock=<modus>, models=<primair en reserve>)` →
   `GatewayResult(reused=True)` met het antwoord uit het grootboek (een beeld via `response_image`, dat de hash
   narekent). Geen nieuwe rij.
4. De nieuwste instellingenversie opnieuw lezen (budget, goedkeurder). Alleen live, in deze volgorde, en zonder rij
   bij een weigering: `env_check.refusals` leeg (anders `CredentialsMissing` met de naam van de variabele, nooit de
   waarde); `env_check.paid_calls_enabled` (anders `PaidCallsDisabled`); `paid_calls_approved_by` van die versie
   gezet (anders `PaidCallsDisabled`: "betaalde aanroepen zijn voor deze productie niet goedgekeurd");
   `env_check.credentials[provider]` (anders `CredentialsMissing`); een prijs met status `verified`, of
   `role.max_price_micros` gezet (anders `PriceUnknown`, `cause = 'price_unknown'`; een mens zet het plafond met
   `decide(set_price_cap)`); `standards.not_approved()` leeg of `config.provisional_standards_accepted_by` gezet
   (anders `ProvisionalStandards`, `cause = 'provisional_standards'`).
5. Schatting: mock `simulated_cost_micros`; live `estimate_*_micros(price, request)`, of `max_price_micros` als de
   prijs niet bevestigd is. Budget van productie en project, stapplafond en plafond per vraag controleert
   `start_call` (en de triggers); `LedgerRefused(...)` → `BudgetExceeded` met `detail.limit` (welke grens).
6. Pogingen, beginnend met `attempt_no = ledger.next_attempt_no(key, h)` op het primaire model:
   `heartbeat()` (verlengt de lease; een `ConflictError` gaat door en de runner stopt zonder iets af te ronden) →
   `start_call(...)` → fout `crash_before_send` → aanroep met `CallContext(key, purpose, attempt_no, role, h)`, terwijl
   een hulpthread elke `lease_seconds / 3` `heartbeat()` aanroept (§6.6) → fout `crash_after_send` → afronden
   volgens de tabel. Elke poging is een eigen rij met een eigen schatting.

| Uitkomst | `finish_call` | Daarna |
|---|---|---|
| `ok` / `image` en de vorm klopt (JSON volgens `json_schema`; vision volgens §4.5; beeld te openen) | `succeeded`, kosten uit `usage` | `GatewayResult`; bij een reservemodel of een ander gediend model ook event `ledger.model_switched` |
| `ProviderError` `temporary` of `temporary_not_sent` | `failed`, uitkomst `error`, `failure_kind` = de soort | opnieuw op hetzelfde model, tot `temporary_retries[provider]` herhalingen; wachten `min(60, max(retry_after, 2^(n-1)))` s via `sleep`; daarna **één** aanroep op het reservemodel als dat is ingesteld (`is_fallback`, `fallback_of_call_id` = de laatste storing, `fallback_reason` van spec 04 §5.7); daarna `ProviderUnavailable` |
| `ProviderError` `temporary_outcome_unknown` | `unknown_outcome`, `possibly_paid = 1`; de schatting telt mee | zoals hierboven |
| `ProviderError` `stop_and_ask_human` of `permanent` | `failed`, uitkomst `error` | `ProviderNeedsHuman`; nooit een reservemodel |
| `refusal` / `blocked` | `rejected` | `ProviderRejected`; nooit opnieuw en nooit naar een ander model (database: `provider_calls_never_resend_rejected`, `provider_calls_fallback_only_technical`) |
| `no_image` / `truncated` / `malformed` / `unexpected`, ook: JSON niet volgens het schema, vision in een andere vorm, beeld niet te openen | `failed` met die uitkomst; kosten uit `usage` als die er zijn, anders `possibly_paid = 1` (de schatting telt) | opnieuw op **hetzelfde** model tot `failed_output_attempts` mislukte uitvoeringen voor deze vraag binnen deze uitvoering; dan `ProviderNeedsHuman` |

`temporary_retries` telt de herhalingen door de gateway: Google 2 (de SDK herhaalt daar niet,
`HttpRetryOptions(attempts=1)`), Anthropic 0 (de SDK herhaalt zelf, `max_retries=2`, spec 04 §5.6; het aantal staat
in `sdk_retries`), mock 2. Een gediend model dat afwijkt van het gevraagde (regel in §4.2) staat in `served_model`
en geeft event `ledger.model_switched` met `served_model_differs`; de stap gaat gewoon door.

### 6.4 Budget en kosten

- Vier grenzen (micro-USD), elk alleen door een mens te verhogen:

| Grens | Waar | Telt | Afgedwongen |
|---|---|---|---|
| productie | `production_job_configs.budget_micros` van de nieuwste versie; `decide(raise_budget)` | alle aanroepen van deze productie | gateway, `start_call`, trigger `provider_calls_within_budget` |
| project | `project_budgets` (versies; `decide(set_project_budget)`); zonder budget geen echte aanroep | alle echte aanroepen van alle producties van het project; een nieuwe productie na een gewijzigde intake begint dus niet met een vers budget | `start_call`, trigger `provider_calls_within_project_budget` |
| stap | `JobConfig.step_caps_micros[step_key]` | alle scopes en uitvoeringen van die stap in deze productie | `start_call` |
| vraag | `JobConfig.attempt_caps_micros[rol]` | alle rijen met dezelfde `idempotency_key` en `request_hash`: herhalingen en reservemodel samen | `start_call` |

  Mock: budget standaard 0, met `simulated_cost_micros = 0`; een projectbudget is daar niet nodig.
- Wat meetelt per aanroep: de view `provider_call_costs` (`started`/`unknown_outcome`: de hoogste van schatting en
  kosten; anders de werkelijke kosten; mogelijk betaald zonder kosten: de schatting; anders 0).
- Vóór elke aanroep: `counted + schatting <= grens` voor alle vier; de gateway leest daarvoor de nieuwste versies.
  Een weigering schrijft geen rij. `test_ledger.py::test_second_job_stops_at_project_budget`,
  `::test_attempt_cap_includes_retries_and_fallback`, `::test_step_cap_cumulative_over_scopes` (EF).
- Kosten per aanroep, stap, productie en project: `LedgerService.step_costs`, `job_costs`, `project_costs`;
  `JobSummary.cost_micros`; in het reviewpakket (`costs`) en in `JobStatus`. Gesimuleerde kosten zijn MOCK en
  heten zo. Google-prijzen zijn niet bevestigd (spec 04): live is `max_price_micros` dan de bovengrens per aanroep.

### 6.5 Hervatten na een onderbreking

`recover_interrupted` (bij overname van een verlopen lease) zet open aanroepen op `unknown_outcome`, lopende
uitvoeringen op `interrupted`, lopende stappen op `pending` en de productie op `queued`. Daarna:

| Waar het proces wegvalt | Wat er ligt | Wat hervatten doet | Test (pakket) |
|---|---|---|---|
| vóór `start_call` | geen rij | de stap loopt opnieuw | `test_scenarios_faults.py::test_crash_and_resume[between_steps]` (T14) |
| na `start_call`, vóór versturen | `started` | `unknown_outcome`, `possibly_paid = 1`, de schatting telt; nieuwe aanroep met `attempt_no + 1` | `test_gateway.py::test_crash_before_send_counts_estimate` (EF) |
| na versturen, vóór `finish_call` | `started`; de dienst kan hebben gerekend | idem; het antwoord is verloren (geen exactly-once) | `test_scenarios_faults.py::test_crash_after_send_no_double_book` (T14) |
| na `finish_call`, vóór de beeldimport | `succeeded` met `response_sha256` | `find_reusable`: het antwoord uit het grootboek, geen nieuwe aanroep | `test_gateway.py::test_resume_reuses_succeeded_call` (EF) |
| na de beeldimport, vóór QA | beeld met `generation_settings["call_id"]` | `find_image_for_call`: hetzelfde beeld, geen dubbele import | `test_illustration.py::test_resume_after_import_no_duplicate` (E-ART) |
| na `record_results`, vóór `complete_run` | uitkomsten, reviews, issues | QA opnieuw (vision hergebruikt); nieuwe uitkomsten zijn geschiedenis; een bevinding met hetzelfde `check_id` en beeld koppelt aan het open automatische issue | `test_qa.py::test_record_results_links_open_issue` (C2) |
| in `complete_run` (storyboard met nieuwe stappen, `await_review`, `release`) | niets half: alles of niets in één transactie | de stap loopt opnieuw (hergebruik van de aanroepen) | `test_production_recovery.py::test_crash_in_complete_run_storyboard`, `::test_crash_in_complete_run_await_review`, `::test_crash_in_complete_run_release` (C1) |
| in `submit_review` | niets half: beoordeling, status, stap en project in één transactie | opnieuw beoordelen kan | `test_decisions.py::test_submit_review_is_atomic` (O1) |
| tussen inzending en productie (`submit_questionnaire`) | inzending zonder productie | dezelfde inzending opnieuw: de productie wordt alsnog aangemaakt | `test_orchestrator_api.py::test_resubmit_creates_missing_job` (O1) |
| projectstatus loopt achter (oude gegevens, losse SQL) | productie en project verschillen | `reconcile` in `run_job` en `job_status` zet het project volgens §3.8 | `test_production_recovery.py::test_reconcile_project_status`, `::test_release_while_project_in_production` (C1) |
| tijdens `export_output` | een open exportpoging (ronde 1) | een nieuwe poging; de open poging blijft als geschiedenis (A12) | `test_bookflow.py::test_assemble_after_open_attempt` (E-BOOK) |

### 6.6 Gelijktijdigheid en reservering

- Eén niet-afgeronde productie per project (`ux_production_jobs_one_active`); per productie één runner tegelijk
  via de lease (`acquire_lease` = voorwaardelijke `UPDATE`). Lease standaard 900 s; verlengd vóór elke stap, vóór
  elke poging van een aanroep en, zolang een adapter bezig is, door een hulpthread van de gateway elke
  `lease_seconds / 3` (zo dekt de lease ook de eigen herhalingen van de Anthropic-SDK, tot 3 × 600 s). De grootste
  time-out is 600 s (Anthropic-SDK), Google 300 s. `test_gateway.py::test_slow_adapter_keeps_lease` (EF).
- **Afscherming.** Een runner die zijn lease kwijt is (de hulpthread of `renew_lease` krijgt `ConflictError`), schrijft
  niets meer: de runner voert `step.run(ctx)` uit binnen `Database.fenced(Fence(run_id, owner))`, en elke transactie
  in dat blok, ook via de bestaande services (beelden, prompts, opmaak, export), controleert direct na
  `BEGIN IMMEDIATE` dat de uitvoering `running` is en de lease van `owner`; anders `ConflictError`. De triggers
  `provider_calls_inside_running_run`, `artifacts_inside_running_run` en `qa_results_inside_running_run` doen het
  ook in de database. `recover_interrupted` is één transactie per productie en doet niets als de productie intussen
  een nieuwe eigenaar heeft. Het antwoord van een aanroep die tijdens het overnemen liep, is verloren en eventueel
  betaald: dit ontwerp belooft geen exactly-once, alleen dat elke mogelijk betaalde poging in het grootboek staat en
  meetelt. `test_production_recovery.py::test_zombie_writes_refused`,
  `::test_recover_twice_does_not_interrupt_new_owner`, `::test_fence_does_not_leak_to_other_threads` (C1).
- Geen transactie loopt tijdens een aanroep: `start_call` en `finish_call` zijn elk een eigen transactie
  (`BEGIN IMMEDIATE`). Het Lab schrijft via dezelfde services; hervalideren (§6.1 punt 4) vangt dat op.

### 6.7 Fouten, tracebacks en meldingen

- `clean_traceback(exc: BaseException, *, env: Mapping[str, str]) -> str` (O1, `orchestrator/runner.py`):
  `traceback.format_exception`; absolute paden → relatief aan de repository of `site-packages/`; elke waarde van
  een variabele uit `KEY_ENVS` en alles wat lijkt op `sk-ant-…` of `AIza…` → `[sleutel verwijderd]`; hooguit
  4000 tekens (het laatste deel blijft). Komt in `step_runs.error_detail` en `status_detail.traceback`.
- `ProviderError.error` is al opgeschoond door de adapter (spec 04 §5.7); de gateway slaat nooit het ruwe
  foutobject op.
- Meldingen aan mensen zijn Nederlands (`status_detail.message`, `RunReport.message`). Details van events bevatten
  ids, sleutels en hashes, nooit inhoud van de vragenlijst.

### 6.8 De ingangen (`orchestrator/api.py`, O1)

**`submit_questionnaire`**:
1. `check_intake_shape(payload, load("intake_contract", "1.1"))` (ST) → `ValidationError` met de problemen; event
   `intake.refused`.
2. `intake.receive(source, external_id, intake_version, contract_version="1.1", payload, title="Boek voor
   <child_name>", actor)`.
3. Bestond precies deze inzending al → de bestaande productie voor die inzending (`created=False`); is er geen
   (een crash tussen inzending en productie), dan wordt die alsnog aangemaakt.
4. Een nieuwere versie terwijl een productie van het project loopt (`running`) → `job_id=None` met de melding dat
   de lopende productie na de huidige stap stopt (§6.1 punt 5.1). Niet `running` maar niet afgerond →
   `supersede(...)`: in één transactie die productie `cancelled` `superseded` en een nieuwe met `supersedes_job_id`.
5. Nieuwe productie: `JobConfig.default(mode, standards=default_pins(), engine_version=ENGINE_VERSION)` +
   `config_overrides`; `budget_micros` (mock standaard 0); `paid_calls_approved_by` (alleen live, een mens). Het
   projectbudget zet een mens apart (`decide(set_project_budget)`).

**`submit_review`** = `backend.decisions.submit_review` (`DecisionService`), één transactie: productie
`awaiting_human_review`;
`fingerprint` moet die van de review-export in het nieuwste `review_package` van deze productie zijn (anders
`ValidationError` "dit is niet de versie die ter beoordeling ligt"); `books.record_review_in(conn, ...,
job_id=job_id)`; `approved` → status `approved` + `ensure_steps([("release", "")])`; `changes_requested` →
`revision_requested` + `ensure_steps([("feedback", review_scope(id))])`; de projectstatus volgt (§3.8). Een
`changes_requested` zonder opmerking weigert de database.

**`reconcile`** (`ProductionService.reconcile`, C1; in `run_job` en `job_status`): zet de projectstatus volgens de
productie (§3.8) als die verschilt. Idempotent; een `completed` project gaat nooit automatisch terug.

**`decide`** = `backend.decisions.decide`: altijd een mens (`actor` niet `engine:`, `reason` verplicht); controleert
soort, status en `status_detail.cause`; schrijft in één transactie het `human_decision`-document (`job_id`, nooit
samengevoegd), de gevolgen, `reset_step` van de betrokken stap (bij `choose_cover`: `mark_stale` van `layout`) en
de productie- en projectstatus. Elk besluit opent voor die stap een nieuw venster van de tellers (§6.2).

| `kind` | Mag bij | Effect |
|---|---|---|
| `raise_budget` | elke niet-afgeronde status, ook `running` | nieuwe instellingenversie met `data.budget_micros` (≥ huidig); de gateway leest hem bij de volgende aanroep; bij `blocked` `budget_exceeded` (grens: productie) `reset_step` + `queued` |
| `set_project_budget` | live, niet afgerond, ook `running` | nieuwe `project_budgets`-versie met `data.budget_micros` (event `project.budget_set`); bij `blocked` `budget_exceeded` (grens: project) `reset_step` + `queued` |
| `approve_paid_calls` | live, niet `running`, niet afgerond; er is een projectbudget | nieuwe versie met `paid_calls_approved_by = actor`; bij `paid_calls_disabled`: `reset_step` + `queued` |
| `set_price_cap` | `blocked` `needs_human_decision`, `cause = 'price_unknown'` | `data = {role, max_price_micros}`: nieuwe versie met `roles.<rol>.max_price_micros`; `reset_step` + `queued` (het plafond telt niet in de vingerafdruk). `test_decisions.py::test_set_price_cap_unblocks_price_unknown` (O1) |
| `accept_provisional_standards` | live, niet afgerond | nieuwe versie met `config.provisional_standards_accepted_by = actor`; bij `cause = 'provisional_standards'` `reset_step` + `queued`. Een uitzondering op spec 02 §8.7 (D25, O-25): reviewpakket, Lab en elke review- en released-PDF dragen "Gemaakt met voorlopige standaarden", en `final` kan dan niet (N11) |
| `retry` | `blocked` met `provider_unavailable`, `provider_needs_human`, `internal_error`, `book_check_failed`, `master_missing`, `credentials_missing`, `paid_calls_disabled`, `editorial_not_passed`, `visual_qa_not_passed` | `reset_step` van de geblokkeerde stap + `queued`, met een nieuw venster en, als de inhoud was afgekeurd, nieuwe vraagnummers (§6.3 punt 1); bij `provider_rejected` alleen samen met een wijziging door een mens: `data.brief_change` bij een plaat, `data.note` bij `story_concept`, `manuscript`, `storyboard` of `layout` ("een geweigerde vraag wordt nooit opnieuw gestuurd; pas de invoer aan of stop"). Precies dezelfde vraag blijft geweigerd, door de gateway en de database, en er komt nooit een ander model. `data.step_key` en `data.scope` mogen ontbreken: het besluit legt dan de stap uit `status_detail` vast. `data.note` (mag leeg) gaat als extra opdracht mee in de volgende vraag van `story_concept`, `manuscript`, `storyboard` of `layout`; bij `scene_art` is dat `data.brief_change` (§18.9) |
| `accept_findings` | `blocked` `editorial_not_passed` of `visual_qa_not_passed` | `data = {step_key, scope, image_id?, items: [{result_id, label}]}`, `label` = `accepted` of `false_positive`; alle blokkerende uitkomsten van die poging horen erbij, en zonder uitkomsten valt er niets te aanvaarden (dan wijst de melding naar `retry`); een `critical` (blocker) alleen als `false_positive` (VR-02). Per uitkomst een `qa_labels`-rij; het gekoppelde issue → `wont_fix` (accepted) of `withdrawn` (false_positive) met de reden; bij een beeld een menselijke `reviews`-rij `approved` (reviewer = actor), zodat het afgekeurde beeld gekozen mag worden (A7); gaan de uitkomsten over meer beelden (`comparative_qa`), dan voor elk van die beelden een; `reset_step` + `queued`. De stap beoordeelt dan de laatste poging opnieuw met `passes`/`choose(waived=…)`, zonder aanroep en zonder nieuwe controle: hij leest de bestaande uitkomsten en schrijft geen nieuwe `qa_results`, `reviews` of issues voor die poging (anders is de menselijke `approved` niet meer de laatste beoordeling, A7). `test_illustration.py::test_accept_findings_selects_rejected_attempt` (E-ART), `test_scenarios_review.py::test_visual_override_then_final_not_blocked_by_issue` (T14) |
| `resolve_open_decision` | `needs_input` `brief_open_decision`; `blocked` `needs_human_decision` met `cause` `stop_human` of `theme_doubt`; `blocked` `sensitive_content` | `data = {step_key, scope, answers}` (bij `theme_doubt`: `answers.choice` = `accept` of `revise`, plus `note`); de stap neemt het besluit als invoer; `reset_step` + `queued`. Een vraag aan de ouder (`clarification_needed`) wordt beantwoord met een nieuwe intakeversie, niet hier |
| `choose_cover` | `awaiting_human_review` | `data.image_id` = een kaftkandidaat van dit project zonder blokkerende bevinding en zonder bezwaar van `images.rejected_file_problem` (N12); `layout` `stale`; productie `queued` |

**`cancel_job`**: elke niet-afgeronde status behalve `running` (dan eerst wachten of de lease laten verlopen) →
`cancelled` `cancelled_by_human`. **`resume_job`**: `awaiting_human_review` → `queued` (na een wijziging in het
Lab); het hervalideren pakt de wijziging op. Een tekstwijziging buiten de redactie faalt dan bij `book_assemble`
(§5.2) en dwingt de route via het manuscript af.

## 7. `engine/standards/` en de testprofielen

### 7.1 Vorm, versie en status

Een standaard is een JSON-bestand `src/kinderboek/engine/standards/data/<key>@<MAJOR.MINOR>.json`:

```json
{"key": "length_profiles", "version": "0.1", "status": "provisional",
 "source": "docs/specs/02-verhaal-en-redactie.md §5.7", "data": {"...": "..."}}
```

- `status`: `provisional` | `approved`. **Alle standaarden beginnen `provisional`**; ook regels die in een spec
  VASTGESTELD heten, want het machineleesbare bestand zelf is nog door geen mens nagekeken. Goedkeuren = een
  nieuwe versie met dezelfde `data` en `status: approved`, door een mens via een gewone commit met tests. Een
  gepubliceerd bestand verandert nooit: de test van het eigenaarpakket pint de sha256 van elk eigen bestand.
- `Standard.sha256` = `sha256_json` van het hele bestand. `load(key)` = de hoogste versie; `default_pins()` = de
  hoogste van elke sleutel. Python-code van een stap leest regels uit de standaard, niet uit eigen constanten
  (een drempel staat in `data`, niet in de code).

### 7.2 De standaarden

| Bestand | Pakket | Inhoud (`data`) | Bron |
|---|---|---|---|
| `intake_contract@1.1` | ST | de velden van V1.1 per vraaggroep: sleutel, type (`text`, `long`, `integer`, `choice`, `multi_choice`, `list`, `object`), keuzes, of de toestand `value` vereist, geneste velden; de antwoordtoestanden, markeringen en feitklassen | spec 01 §2 |
| `intake_rules@1.1` | E-IN | IV-01 … IV-17: `{rule, fields, condition, effect (STOP-VRAAG/STOP-MENS/MARK/NO_PRODUCTION/REFUSE), basis (code/judgement), question}` | spec 01 §3 |
| `personalization_rules@0.2` | E-IN | PL-01 … PL-14: aan/uit/experimenteel, wat de regel vastlegt | spec 01 §4-5 |
| `story_brief@0.1` | E-BRIEF | de tien velden en welke feiten en regels ze vullen; open beslissingen; `field_destinations`: per sleutel van het contract waar het veld terechtkomt (§5.8) | spec 01 §6, spec 02 §2 |
| `length_profiles@0.1` | E-STORY1 | `age_2`, `age_3`, `age_4_5`: spreads, woorden, woorden per spread; `outside_range: "signal"` | spec 02 §5.7 (VOORLOPIG) |
| `counting_rule@1.0` | E-STORY1 | het patroon van spec 02 §5.3 / VR-12 en de versie `master-c-2026-12-16` | spec 02 §5.3 |
| `manuscript_form@1.0` | E-STORY1 | de vaste vorm (§6.7) en de hashregel | spec 02 §6.6-6.8 |
| `editorial@1.0` | E-STORY1 | H1-H5, criteria 1-6, themavervangingstest, ernst en de regel "in orde" (VR-02), `max_manuscript_versions` | spec 02 §3-4, VR-01-03 |
| `writer_instructions@1.0`, `reviewer_instructions@1.0`, `story_concept@1.0` | E-STORY2 | de systeemteksten en de JSON-schema's van schrijver en beoordelaar; het verhaalidee (VR-06) | spec 02 §7-8 |
| `storyboard@0.1` | E-VIS1 | de velden van de scènebrief, de controles van punt 19, de cameraverschillen | spec 03 §3 |
| `prompt_template@1.1` | E-VIS1 | de 12 regels van Master V1.1 als `fixed`/`slot`-stukken (sha256 van de template `54af9d5ed2a07a46c3edb8d3fb115e1994a8a896c61bba5310b2994464d1304b`), de stijltekst voor de Story Bible | `docs/specs/voorbeelden/prompttemplate-v1.1.md` §A, §D |
| `cover_prompt@0.1` | E-VIS1 | de kandidaatprompt voor het kaftbeeld (HYPOTHESE, sha256 `107af7df432e54d9fc3cfbc17f86b5840b5762464fb3c811309ee6c74308660f`) | idem §G |
| `reference_prompt@0.1` | E-VIS1 | de prompt voor een referentieblad per personage, plek of voorwerp | spec 03 §4 |
| `reference_roles@0.1` | ST | volgorde, hooguit 14, per rol de grens (4 personages, 10 voorwerpen), wat eerst afvalt | spec 03 punt 18 |
| `visual_checks@1.1` | E-VQA | VS01-VS10, QA-NEW01-06, LETTERS-01: niveau, code of model, ernst, `detail` (vakken op volle resolutie, §4.9), `correction_slot` (§5.4); elke numerieke drempel als `{value, status: "HYPOTHESE", source}`; bijna-dubbel (QA-NEW04) alleen `signal`. `test_visualqa.py::test_near_duplicate_is_signal_only` | spec 03 §8 (VASTGESTELD; drempels HYPOTHESE, §8.2 en punt 16) |
| `cover_checks@0.1` | E-VQA | CV-01 … CV-12 | spec 03 §7.5 (VOORLOPIG) |
| `page_plan@0.1` | ST | werkdoel 24 pagina's, wat de pagina's rond het verhaal vult (titelpagina, lege pagina's), het minimum van de drukker | spec 03 deel 11 punt 10, spec 02 VR-17 |
| `pricing@0.1` | ST | per provider en model: prijzen, `verified`/`unverified`, bron en datum | spec 04 (Google: niet bevestigd) |

De opmaak van het boek is geen standaard: die volgt `taxonomy.MASTER_*` van L1 en `ENGINE_VERSION`.

### 7.3 Hoe een productie vastlegt wat ze gebruikte

- Bij het inzenden: `JobConfig.standards = default_pins()` en `JobConfig.engine_version = ENGINE_VERSION`, in
  versie 1 van de instellingen (`production_job_configs.config`, met `config_sha256`).
- De runner laadt vóór de lus `load_set(config.standards)`. Klopt een versie of sha256 niet (bestand gewijzigd of
  weg): `blocked` `internal_error` met de sleutel in de melding (R16; een bestand hoort nooit te veranderen).
- Elke stap neemt de standaarden die hij leest op als `InputRef(kind="standard", ref=key, sha256=...)`; zo staan
  ze in `step_runs.inputs` en in de `sources` van zijn documenten (ook van het promptmanifest). Het reviewpakket
  noemt `standards {key: {version, status}}`, `provisional_standards_accepted_by` en `engine_version`;
  `test_bookflow.py::test_review_package_lists_provisional_standards` (E-BOOK).
- Een andere `ENGINE_VERSION` dan bij het aanmaken maakt `layout`, `book_assemble` en `release` opnieuw (de
  vingerafdruk bevat de engine), dus een nieuwe fingerprint en een nieuwe beoordeling.
- Live met een niet-goedgekeurde standaard: alleen na `decide(accept_provisional_standards)` (§6.3 punt 4), met
  het opschrift "Gemaakt met voorlopige standaarden" op reviewpakket, Lab en PDF's, en zonder `final` (D25, O-25).
  Mock mag altijd; het bewijslabel blijft `simulated`.

### 7.4 Het draadformaat van de intake

`submit_questionnaire(payload, source=…, external_id=…, intake_version=…)`; `payload`:

```json
{"contract_version": "1.1",
 "answers": {
   "child_name": {"state": "answered", "value": "Sophie", "source_text": "Sophie"},
   "child_age": {"state": "answered", "value": 5},
   "usage_moment": {"state": "not_decided"},
   "appearance.hair_color": {"state": "design_freely"},
   "family_members": {"state": "answered", "value": [
       {"kind": "person", "role": "mother", "called_by_child": "mama", "name": "",
        "appearance": {"hair_color": {"state": "unknown"}}}]},
   "must_avoid": {"state": "answered", "value": "…", "source_text": "…", "markers": ["vague"]}},
 "summary_confirmed": true, "summary_confirmed_at": "2026-12-18T10:00:00Z",
 "summary_content_hash": "<sha256_json(answers)>"}
```

- Sleutels = de veldsleutels van `intake_contract@1.1`; geneste velden met een punt (`appearance.hair_color`,
  `favourite_toy.name`); lijstvelden hebben een lijst van objecten. Een ontbrekende sleutel = `not_answered`.
- `state` uit de antwoordtoestanden; `value` alleen bij een toestand die een waarde heeft, van het type van het
  veld; `source_text` is de letterlijke tekst van de ouder (bewaard als herkomst); `markers` ⊆ {`vague`, `conflict`}.
- `check_intake_shape` weigert alleen de vorm (onbekende sleutel, verkeerd type, onbekende toestand, waarde bij een
  toestand zonder waarde): `ValidationError`, event `intake.refused`, geen project. Inhoudelijke regels (ook
  IV-15: bevestiging en hash van de samenvatting) zijn voor `intake_validate`.
- De envelop: `source` (`lab`, `webshop`, `test`), `external_id` (het nummer van de inzending of bestelling),
  `intake_version` (≥ 1). Identiteit = alle drie; twee `external_id`'s met dezelfde inhoud zijn twee projecten.
- `contract_version` heet in spec 01 §2.1 (voorstel) `questionnaire_version`; dit ontwerp houdt één naam voor
  payload, kolom en standaard (`intake_contract@<versie>`), D28.

### 7.5 De testprofielen (`src/kinderboek/profiles/`, ST)

Zes bestanden `data/<naam>.json`, elk `{name, source, original, confirmed_additions, earlier_submissions,
counterexamples, expected}`. `original` = de antwoorden van het profiel zoals in spec 01 §7.2-7.7 (Notion);
`confirmed_additions` = het blok "Bevestigde testvariant" (testaanname, niet uit Notion). `load_profile(naam,
"confirmed")` = `original` met `confirmed_additions` erover (sleutel voor sleutel), zodat aantoonbaar alleen de
aanvullingen verschillen. `external_id` = `profiel-<naam>-<variant>`, `source` = `test`; `expected` per variant.

| Profiel | `original`: verwachte uitkomst (spec 01 §7.9) | `confirmed` |
|---|---|---|
| Sophie (5) | `needs_input`: IV-07, IV-12, IV-11, IV-13, IV-15 | `pass` |
| Noah (2) | `needs_input`: IV-10, IV-07, IV-13, IV-15 | `pass` (onbekend geslacht) |
| Emma (4) | `needs_input`: IV-07, IV-13, IV-15 | `pass` |
| Lucas (3) | `needs_input`: IV-07, IV-13, IV-15 (onzeker plan gemarkeerd, niet gevraagd) | `pass` (twee moeders, geslacht onbekend) |
| Levi (4) | `needs_input`: IV-10, IV-07, IV-11, IV-13, IV-15; `earlier_submissions` = de kortere eerste inzending | `pass` |
| Mila (4) | `needs_input`: IV-03, IV-11, IV-13, IV-15 | `pass` |

Regels die bij geen profiel afgaan (IV-01, 02, 04, 05, 06, 08, 09, 14, 17) krijgen elk een eigen verzonnen
geval in `tests/test_scenarios_intake.py` (T14): een bevestigde variant met precies één antwoord leeggemaakt of
vervangen. IV-16 en PL-14 krijgen de drie gevallen van Notion (spec 01 §4, PL-14), in E-IN:
`test_intake_rules.py::test_pl14_wrong_profile_source_refused` (Playmobil uit de oudere Lucas, `counterexamples` van Lucas met
een eigen `external_id`: geweigerd, en "Playmobil" komt in geen document van de huidige Lucas),
`::test_pl14_current_profile_allowed` (voetbal uit de huidige Lucas), `::test_pl14_latest_levi_correction_used`
(LEGO en Het Klokhuis uit Levi versie 2; versie 1 in `earlier_submissions`), plus
`::test_empty_field_in_later_version_is_not_a_deletion` (een verzonnen veld dat in versie 2 leeg is en in versie 1
een waarde had: `conflict`, niet gewist en niet overgenomen) en `::test_reveal_yes_not_decided_asks_confirmation`
(spec 01 §3.3: "weet het" + "nog niet besloten" vraagt een bevestiging van de veilige route in de samenvatting).

## 8. Mockgedrag en het scripten van fouten

### 8.1 Uitgangspunten

- Een mock loopt door **dezelfde** keten als een echte provider: de stap bouwt dezelfde `TextRequest`/
  `ImageRequest`/`VisionRequest`, de gateway schrijft dezelfde grootboekrij (`is_mock = 1`, `provider = "mock"`),
  en het antwoord wordt op dezelfde manier gecontroleerd. Alleen het antwoord zelf is verzonnen.
- Een mock-responder krijgt de invoer via het blok `encode_input(...)` in het laatste bericht en leest het met
  `decode_input`; hij is deterministisch in (`mock.seed`, invoer, `metadata["attempt"]`).
- Herkenbaar: documenten `basis = simulated`, beelden met `generator = "mock:<model>"` en het opschrift "MOCK –
  geen echte illustratie", elke pagina van een review-PDF met mockinhoud "MOCK - geen echte productie" (L2), het
  label "Gesimuleerd" in elk scherm. Een mock is nooit `final` (N5) en wordt nooit als AI-kwaliteit getoond.
- Deterministische controles (vorm, telling, hashes, beeldmaat, tekstzone, exacte tekst, PDF) draaien op
  mockuitvoer **echt**; hun uitkomst is `proven` voor de controle, het beoordeelde ding blijft MOCK.

### 8.2 Tekst: schrijver, beoordelaar, storyboard, indeling

| Responder (taak) | Gedrag |
|---|---|
| `mock_concept` (`story_concept`) | titel "<naam> en <motief>" uit de brief; per spread een functie (begin, kennismaking, spanning, wending, slot) volgens het aantal spreads van het leeftijdsprofiel (ondergrens); `uses` = de `fact_id`'s die de brief toestaat |
| `mock_write` (`manuscript_write`, `manuscript_revise`) | Nederlandse tekst uit een vaste zinnenbank in de module, gevuld met alleen bevestigde feiten (naam, aanspreekvorm, gezinsleden zoals het kind ze noemt, interesses, knuffel, babyfase); woorden per spread rond het midden van het profiel; vaste vorm (§5.2); verzonnen elementen staan in `fiction[]` als `creative_fiction`. Bij een revisie verandert alleen de spread in `revision_scope` (een zin erbij of vervangen); de andere spreads blijven letter voor letter gelijk |
| `mock_review` (`editorial_review`) | de vorm van §2.3: per criterium 1-6 `good` met één passage die letterlijk in de tekst staat (de eerste zin van een spread); themavervangingstest `functional` met `central_theme`, `replacement`, `what_changes` en twee passages; de code-bevindingen uit de vraag ongewijzigd terug; in een tweede ronde per vorige bevinding `resolved`; per herziene spread `change_kinds` `wording`. Fouten: `editorial_fail` (een `blocker` op het criterium uit `detail`), `theme_decorative`, `theme_doubt`, `reveal_violation` (§8.5) |
| `mock_judgement` (`intake_judgement`) | IV-11: een wens is ambigu als hij een grens trekt (`niet`, `geen`, `zonder`, `vermijd`, `hoeft`) én een woord bevat buiten de toonwoordenlijst (`vrolijk`, `grappig`, `leuk`, `spannend`, `eng`, `rustig`, `luchtig`, `verhaal`, `houden`, `te`, `wel`, `gewoon`, `graag`, `een`, `en`); IV-14: gevoelig als de tekst een woord uit een vaste lijst bevat (`overleden`, `overlijden`, `dood`, `miskraam`, `scheiding`, `gescheiden`, `mishandeling`). Getoetst aan spec 01 §7.9: Sophie, Levi en Mila ("Niet te veel over het ziekenhuis.") ambigu; Emma, Lucas en Mila ("Graag een grappig verhaal.") niet |
| `mock_storyboard` (`storyboard`) | alleen voor de gevraagde spreads een brief met alle velden van §5.3: plek uit de Story Bible (anders één plek "Thuis"), personages = de hoofdpersoon en de gezinsleden die in de spreadtekst voorkomen, camerastandpunt roterend (`totaal`, `halftotaal`, `dichtbij`, `vogelvlucht`, `ooghoogte`) zodat buren verschillen, `locked_elements` uit de canon, `intended_changes` t.o.v. de vorige spread, `layout_type` `TEXT_PLUS_ART`. Deterministisch: dezelfde vraag geeft dezelfde brief. De tests van §5.9 gebruiken daarom ook een eigen responder die bij elke aanroep andere tekst geeft, zoals een echt model |
| `mock_classify` (`feedback_classify`) | `text` → `text`; `layout` → `layout`; `cover` met kandidaat-id → `cover_choice`, zonder → `cover_image`; `scene`/`image` → `brief_change` als de opmerking een personage of gezinslid uit de Story Bible noemt of `niet`, `in plaats van`, `zonder` bevat, anders `image_only`; `general` met `altijd`, `elk boek`, `standaard`, `systeem` → klasse `system`, anders `text` (bij twijfel de zwaarste route) |
| `mock_judge` (`image_qa`, `reference_qa`, `comparative_qa`, `integral_qa`) | elke gevraagde controle `pass`, zekerheid `medium`; `fail` als het PNG-tekstveld `mock-defect` van een beeld bij die controle hoort (`letters` → `LETTERS-01`), of bij de fout `vision_fail` voor `detail` (een `check_id`) |

### 8.3 Beelden: de mockschilder

`services.painter.paint(PaintSpec)`: PNG, sRGB, exact `IMAGE_SIZES[(aspect_ratio, image_size)]` (16:9 4K = 5440 ×
3060, 2K = 2720 × 1530). Seed = `idempotency_key + "#" + request_hash + "#" + attempt_no` (uit `CallContext`), zodat
elke poging en elke andere vraag onder dezelfde sleutel andere bytes geeft (de beeldservice weigert een dubbel
bestand voor dezelfde scène). `test_services_mock.py::test_bytes_differ_per_request_same_key_and_attempt` (SV1),
`test_illustration.py::test_revision_after_selected_image_imports_new_image` (E-ART). Inhoud: een ivoorkleurig vlak links tot 38 % (TEXT_PLUS_ART), rechts
vlakken en verlopen uit de seed, het opschrift "MOCK – geen echte illustratie" rechtsonder buiten het tekstvak
(hoogte ≤ 4 % van het beeld), het label van de scope (`spread 3`, `kaft`, `ref CHILD-MAIN`) klein eronder.
Defecten (`PaintSpec.defect`, gezet door de fout): `busy_text_zone` (ruis in het ivoorvlak; de deterministische
tekstzonecontrole vindt het), `low_contrast` (het ivoorvlak zo donker dat het contrast met de tekstkleur `#503C2C`
onder de drempel van VS06 zakt; de deterministische contrastmeting vindt het), `letters` (lettervormen in het beeld en PNG-tekstveld
`mock-defect: letters`; alleen de mock-vision "ziet" het, via dat veld). `wrong_aspect` en `low_resolution`
schilderen een ander formaat (4:3, of de helft van 2K), dat de maatcontroles (VS08, resolutie) echt meten.
Mockmasters in mockmodus: `MOCK-VIS-S01` en `MOCK-VIS-L01`, taak `mock_master`, met "MOCK – geen echte master".

### 8.4 Wat mock bewijst en wat niet

| Bewezen met mock (`proven`) | Gesimuleerd (`simulated`) | Onbewezen (`unproven_quality`) |
|---|---|---|
| volgorde, status, hervatten, hergebruik, idempotentie, budget, reservemodel-regels, grootboek, vingerafdrukken, ongeldig maken na feedback (welke spreads opnieuw gevraagd worden), exacte transcriptie, PDF-bouw, beeldmaten, uitsnede, tekstzonemeting, de beslisregels van QA en redactie, de goedkeuringsregel, menselijke besluiten | elke tekst, elk beeld, elk oordeel van schrijver, beoordelaar, storyboard en vision; kosten | literaire en artistieke kwaliteit, trefzekerheid van de visuele QA op echte beelden, of een echt storyboardmodel ongeraakte spreads echt gelijk laat en buren zinvol bijwerkt (selectief opnieuw tekenen in live), of de beoordelaar `change_kinds` goed invult, echte kosten, drukgeschiktheid, het gedrag van echte providers |

### 8.5 Gescripte fouten (`services/faults.py`)

Fouten staan in `config.mock["faults"]` als `Fault`-objecten (§4.5). `FaultScript.match` kiest op taak, doel
(`metadata["target"]`), poging van de stap (`metadata["attempt"]`) en herhaling (`CallContext.attempt_no`), zonder
tellers in het geheugen: dezelfde fout gaat ook na een herstart op hetzelfde moment af. Standaard `calls=(1,)`: alleen
de eerste herhaling faalt, zodat een herhaling slaagt.

| `kind` | Waar | Wat de mock doet | Grootboek | Gevolg in de keten |
|---|---|---|---|---|
| `temporary` | provider | `ProviderError("temporary", status 503)` | `failed`, `error`, `temporary` | herhalen; daarna reservemodel of `provider_unavailable` |
| `rate_limited` | provider | idem, status 429, `retry_after` 2 s | idem | wacht (nep-`sleep`) en herhaalt |
| `server_error` | provider | idem, status 500 | idem | idem |
| `timeout` | provider | `ProviderError("temporary_outcome_unknown", possibly_paid=True)` | `unknown_outcome`, schatting telt | herhalen; reservemodel mag |
| `temporary_not_sent` | provider | `ProviderError("temporary_not_sent")` | `failed`, `error` | herhalen; reservemodel mag |
| `permanent` | provider | `ProviderError("permanent", status 400)` | `failed`, `error`, `permanent` | `provider_needs_human`; geen reservemodel |
| `stop_and_ask_human` | provider | `ProviderError("stop_and_ask_human", status 401)` | idem | `provider_needs_human`; geen reservemodel |
| `refusal` | provider (tekst, vision) | uitkomst `refusal`, `stop_reason "refusal"` | `rejected` | `provider_rejected`; nooit opnieuw, nooit een ander model |
| `blocked` | provider (beeld) | uitkomst `blocked`, `stop_reason "IMAGE_SAFETY"` | `rejected` | idem |
| `truncated` / `malformed` / `no_image` | provider | die uitkomst (`malformed`: tekst die geen JSON is) | `failed` met die uitkomst | opnieuw, zelfde model, tot `failed_output_attempts`; dan `provider_needs_human` |
| `served_model_differs` | provider | `served_model = "<model>-mock-anders"` | `succeeded` | event `ledger.model_switched`, `served_model_differs` |
| `wrong_aspect` / `low_resolution` | schilder | ander formaat | `succeeded` | deterministische bevinding → gerichte correctie → nieuwe poging; na `max_image_attempts` `visual_qa_not_passed` |
| `busy_text_zone` / `low_contrast` / `letters` | schilder | defect in het beeld | `succeeded` | idem (`letters` via de mock-vision) |
| `vision_fail` | mock-vision | `fail` op `detail` | `succeeded` | bevinding → correctie; VS10/CV-12 controleren de regressie |
| `editorial_fail` | mock-beoordelaar | `blocker` op criterium `detail` | `succeeded` | gerichte revisie; na `max_manuscript_versions` `editorial_not_passed` |
| `theme_decorative` | mock-beoordelaar | themavervangingstest `decorative`; met `detail = "no_finding"` zonder bevinding bij criterium 3 | `succeeded` | met bevinding: revisie; zonder: het oordeel is onbruikbaar (`review_shape_problems`), mislukte poging |
| `theme_doubt` | mock-beoordelaar | themavervangingstest `doubt` | `succeeded` | niet vergrendeld; `blocked` `needs_human_decision`, `cause = 'theme_doubt'` |
| `reveal_violation` | mock-schrijver + mock-beoordelaar | de schrijver brengt de reactie van het kind als feit of onthult het nieuws; de beoordelaar geeft een H3-`blocker` | `succeeded` | revisie van die spread; `test_story.py::test_reveal_violation_is_h3_blocker` (E-STORY2) |
| `crash_before_send` | gateway | `SimulatedCrash` na `start_call` | blijft `started` → `unknown_outcome` | hervatten (§6.5) |
| `crash_after_send` | gateway | `SimulatedCrash` na het antwoord, vóór `finish_call` | idem | hervatten; het antwoord is weg |

## 9. Pakketten, rondes, merge-volgorde en eigenaars

### 9.1 Werkwijze

- Elk pakket bouwt één ontwikkelagent in een eigen worktree (tak `wt/<pakket>` vanaf de hoofdtak na de vorige
  ronde). Hij leest §0, §1, zijn kaart in §9.3 en de paragrafen onder "Lezen", en raakt **alleen** de bestanden
  onder "Bestanden". Ontbreekt er iets buiten zijn bestanden (een kolom, een signatuur, een sleutel), dan stopt hij
  en meldt het aan de lead; hij past niets van een ander aan. De bouwer commit niet zelf.
- Een onafhankelijke controleur (een andere agent) toetst het pakket aan zijn kaart en aan de signaturen van §4,
  draait de volledige suite in de worktree en commit pas daarna op die tak. Pas dan mag de lead mergen.
- De lead merget de pakketten van een ronde één voor één in de merge-volgorde van §9.2 en draait na elke merge de
  volledige suite (`python -m pytest`). Rood = niet verder mergen tot het op de tak is hersteld.
- Einde van elke ronde: (1) contractcontrole tussen de modules: `tests/test_interfaces.py` en
  `tests/test_layers.py`, plus een vergelijking door de lead van de nieuwe publieke signaturen met §4; (2) een
  volledige mockproductie van begin tot eind, zo ver als de gemergde stappen reiken (§9.5); (3) de lead werkt
  README "Voortgang" en `docs/IMPLEMENTATIELOGBOEK.md` bij.
- Alleen S0 voegt een migratie toe (en V2-KERN in ronde 5a: 0007). Latere pakketten voegen alleen Python en JSON toe. Een pakket dat een gat in
  het schema vindt, stopt en meldt het (een nieuwe migratie is een besluit van de lead, met een eigen pakket).
- Elk pakket schrijft tests in **eigen nieuwe** testbestanden, behalve de gedeelde bestanden die het volgens §9.2
  in die ronde bezit. Geen pakket raakt `tests/adversarial/**`, `tests/test_integrity_extra.py` of `docs/ADVERSARIAL-ANALYSE.md`;
  `tests/test_integrity_services.py` (ronde 1) alleen S0, en alleen de telling van de migraties (§9.3).
- Een test die een module van hetzelfde pakket of een eerdere ronde nodig heeft, importeert die gewoon. Een
  koppeling met een pakket van **dezelfde** ronde loopt alleen via de signaturen en vormen van dit document en
  via nepdelen (§9.4); nooit via `importorskip` of een overgeslagen test.
- Een pakket dat een Lab-scherm wijzigt, bekijkt het in een echte browser (CLAUDE.md); een pakket dat de opmaak
  raakt, bekijkt de gerenderde pagina's (`engine.preview.rasterize`).

### 9.2 Rondes, merge-volgorde en gedeelde bestanden

Per ronde naast elkaar gebouwd, daarna één voor één gemerged in deze volgorde (van links naar rechts):

- Ronde 3: S0
- Ronde 4: C1, C2, CTX, SV1, ST, L2
- Ronde 5a (Standaard V2, §17.2): V2-STD, V2-KERN, V2-BEELD, V2-OPM
- Ronde 5: EF, E-IN, E-STORY1, E-VQA, E-VIS1, O1
- Ronde 6: E-BRIEF, E-STORY2, E-REF, E-ART, E-BOOK, E-FB
- Ronde 7: SV2, LAB, T14
- Ronde 8: DOC

Vooraf (buiten dit ontwerp): ronde 1 (`integriteit-services`, `integriteit-export`), daarna de stresstestanalyse,
daarna L1. S0 begint pas als die drie gemerged zijn (A1). Binnen een ronde gaan eerst de pakketten die gedeelde
kernbestanden bezitten, dan CTX (waarna `test_interfaces.py` de eerder gemergde modules meteen toetst), en als
laatste het pakket dat het meest integreert (L2, O1, E-BOOK/E-FB, T14). DOC staat alleen in ronde 8: zijn matrix en
`test_docs.py` noemen tests van ronde 7, en die moeten in zijn worktree al bestaan.

Eén eigenaar per ronde per gedeeld bestand (— = niemand mag het die ronde wijzigen). Ronde 5a staat niet in deze
tabel: zie §17.2 en de kaarten in `bouw/rondes/r5a/`.

| Bestand | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|
| `src/kinderboek/core/backend.py` | — | C1 | — | — | — | — |
| `src/kinderboek/core/taxonomy.py` | S0 | L2 | — | — | — | — |
| `src/kinderboek/core/models.py` | — | L2 | — | — | — | — |
| `src/kinderboek/core/errors.py` | — | C1 | — | — | — | — |
| `pyproject.toml` | — | — | — | — | SV2 | — |
| `src/kinderboek/lab/app.py` | — | — | — | — | LAB | — |
| `src/kinderboek/lab/ui.py` | — | — | — | — | LAB | — |
| `tests/test_ui.py` | — | L2 | — | — | LAB | — |
| `tests/conftest.py` | — | — | — | — | — | — |
| `tests/helpers.py` | — | — | — | — | — | — |
| `README.md` | — | — | — | — | — | DOC |
| `CLAUDE.md` | — | — | — | — | — | DOC |
| `docs/IMPLEMENTATIELOGBOEK.md` | — | — | — | — | — | — |

De lead werkt README "Voortgang" en `docs/IMPLEMENTATIELOGBOEK.md` alleen **tussen** twee rondes bij (na de laatste
merge en de controle van §9.5), nooit tijdens een ronde. DOC begint pas nadat de lead ze na ronde 7 heeft
bijgewerkt; na ronde 8 werkt de lead ze pas bij nadat DOC is gemerged.

Andere bestaande bestanden met één eigenaar in dit ontwerp: `core/books.py`, `engine/__init__.py`, `engine/book.py`,
`layout.py`, `checks.py`, `pdf.py`, `preview.py`, `lab/views/book.py`, `demo_book.py`, `tests/engine_helpers.py`,
`tests/test_books.py`, `tests/test_engine_*.py`, `tests/test_ui_master_layout.py` (L2, R4); `core/reviews.py`
(C2, R4); `core/projects.py` (`apply_job_status`) en `core/db.py` (`Fence`, `Database.fenced`) (C1, R4); `tests/test_integrity_db.py` (S0, R3: de nieuwe tabellen in de verwachte sets en in de testgegevens,
§9.3); `tests/test_integrity_services.py` en zo nodig `tests/test_integrity_export.py` (S0, R3, alleen de telling
van de migraties); `lab/views/prompts.py`,
`lab/nav.py` (LAB, R7). Alle andere bestaande bestanden blijven ongewijzigd.

### 9.3 De pakketten

Omvang = geschatte regels nieuw of gewijzigd, tests en JSON meegeteld.

#### S0 — Schema van de productie-engine (ronde 3)
- **Hangt af van:** ronde 1, de stresstestanalyse en L1, gemerged.
- **Bestanden:** `src/kinderboek/core/migrations/NNNN_production_engine.sql` (nieuw; NNNN = het eerstvolgende vrije
  nummer, verwacht 0005 of 0006), `src/kinderboek/core/taxonomy.py` (aanvullen, §2.5), `src/kinderboek/core/canonical.py`
  (nieuw, §4.1), `tests/test_schema_production.py` (nieuw; de proef van §16 als pytest), `tests/schema_rows.py`
  (nieuw; rijbouwers per nieuwe tabel, ook voor `tests/step_helpers.py`), `tests/test_integrity_db.py` (de nieuwe
  geschiedenistabellen in de verwachte sets; de testgegevens van de generieke geschiedenistests krijgen met
  `schema_rows` rijen in elke nieuwe tabel; `test_migration_0003_…` kent de nieuwe, lege tabellen),
  `tests/test_integrity_services.py` (alleen `test_migration_0004_…`: `len(migrations) == 4` wordt
  `len(migrations) >= 4`, met de nummers 1-4 als begin van de lijst) en, alleen als die het aantal migraties
  net zo vastpint, `tests/test_integrity_export.py` van ronde 1 (dezelfde wijziging, verder niets).
- **Migratie:** bijlage A letterlijk; alleen deel 8 aanpassen aan de werkelijke namen van ronde 1 (A10-A13).
- **Lezen:** §0-§3, §14, §16, bijlage A.
- **Levert:** het volledige schema voor alle latere pakketten; `EVIDENCE_LABELS`, `evidence_label`, `evidence_note`,
  alle sleutels van §2.5 (ook `DECISION_KINDS`, `NEEDS_HUMAN_CAUSES`, de sleutels van de redactie en de
  feedbackroutes, `MOCK_GENERATOR_PREFIX = "mock:"`).
- **Acceptatie:** `test_schema_production.py::test_every_trigger_hit_with_own_message` (105 triggers; na de bouw 115, zie het slot van §16),
  `::test_checks` (de CHECK-proeven), `::test_integrity_and_foreign_keys`, `::test_taxonomy_mirrors_checks`
  (elke CHECK-lijst = de taxonomie), `::test_history_tables_guarded` (geen DELETE, geen REPLACE, id stijgt),
  `::test_project_budget_guard` (zonder budget geen echte aanroep; opgeteld over twee producties),
  `::test_writes_only_inside_running_run`; `test_integrity_db.py` groen; `Backend.check_integrity()` leeg op een
  nieuwe database; volledige suite groen; `python -m kinderboek.demo_book` werkt.
- **Omvang:** ≈ 1600 + de 1637 regels DDL van bijlage A.

#### C1 — Productie, lease, herstel, koppeling in Backend (ronde 4)
- **Hangt af van:** S0.
- **Bestanden:** `src/kinderboek/core/production.py`, `src/kinderboek/core/backend.py`, `src/kinderboek/core/errors.py`
  (`ConflictError`), `src/kinderboek/core/projects.py` (`apply_job_status`), `src/kinderboek/core/db.py` (`Fence`,
  `Database.fenced`); `tests/test_production.py`, `tests/test_production_recovery.py`, `tests/test_backend_files.py`.
- **Migratie:** geen. **Lezen:** §2, §3.1-3.3, §3.8, §4.0, §4.2, §6.1, §6.5, §6.6.
- **Levert:** `ProductionService` en de dataclasses van §4.2 (met `ModelSwitch`, `ProjectBudget`), met `supersede`,
  `complete_run`, `reconcile`, het projectbudget en de bouwstenen `*_in`; `apply_job_status`; `Fence` en
  `Database.fenced`; `Backend.production` en de luie eigenschappen `artifacts`, `ledger`, `decisions`,
  `improvements`, `intake`, `references`, `qa`; back-up en `check_integrity` met de bestanden van het grootboek en
  de masters.
- **Acceptatie:** `test_production.py::test_one_active_job_per_project`, `::test_job_transitions_table` (§3.1, elke
  toegestane en een reeks verboden), `::test_config_versions_budget_approver`, `::test_step_lifecycle` (§3.2),
  `::test_mark_stale_ignores_pending_running_skipped`, `::test_complete_run_is_atomic`,
  `::test_supersede_one_transaction`, `::test_project_budget_versions_human_only`, `::test_find_run_by_fingerprint`,
  `::test_job_summary_costs_duration_switches`, `::test_project_follows_job_in_same_transaction` (§3.8);
  `test_production_recovery.py::test_acquire_lease_one_winner`, `::test_expired_lease_recovery_order`,
  `::test_release_lease_wrong_owner_conflict`, `::test_engine_actor_cannot_approve_paid_calls`, de vensters van
  §6.5 (`::test_crash_in_complete_run_storyboard`, `::test_crash_in_complete_run_await_review`,
  `::test_crash_in_complete_run_release`, `::test_reconcile_project_status`,
  `::test_release_while_project_in_production`) en de afscherming van §6.6 (`::test_zombie_writes_refused`,
  `::test_recover_twice_does_not_interrupt_new_owner`, `::test_fence_does_not_leak_to_other_threads`);
  `test_backend_files.py::test_backup_restore_includes_ledger_and_master_files`,
  `::test_check_integrity_reports_missing_response_file`, `::test_lazy_properties`.
- **Omvang:** ≈ 1750.

#### C2 — Intake, merkmasters en referenties, QA-opslag (ronde 4)
- **Hangt af van:** S0.
- **Bestanden:** `src/kinderboek/core/intake.py`, `core/references.py`, `core/qa.py`, `core/reviews.py` (helpers en
  `check_id`); `tests/test_intake.py`, `tests/test_references.py`, `tests/test_qa.py`.
- **Migratie:** geen. **Lezen:** §2, §3.5, §3.6, §4.0, §4.3, §5.5, §5.6, §6.5.
- **Levert:** `IntakeService`, `ReferenceService`, `QAService` (met `resolve_superseded_issues` en `add_label_in`)
  met de dataclasses van §4.3; `reviews.insert_review`, `insert_issue`, `set_issue_status_in`; constructoren
  `IntakeService(db)`, `ReferenceService(db, files)`, `QAService(db)`.
- **Acceptatie:** `test_intake.py::test_new_identity_new_project`, `::test_duplicate_returns_existing`,
  `::test_same_identity_other_content_refused`, `::test_lower_version_refused_event`,
  `::test_higher_version_same_project`, `::test_two_external_ids_never_merged`,
  `::test_completed_project_refuses_new_version`; `test_references.py::test_master_lifecycle_human_only`,
  `::test_mock_master_key_refused`, `::test_one_released_per_key`, `::test_reference_status_rules` (§3.5; de
  engine kan niet goedkeuren), `::test_current_references_order`, `::test_locked_project_refuses_references`;
  `test_qa.py::test_review_per_image_and_issues`, `::test_findings_without_image_only_qa_results`,
  `::test_no_automatic_approval_of_rejected_image`,
  `::test_record_results_links_open_issue`, `::test_labels_and_regression_examples`,
  `::test_resolve_superseded_issues_idempotent`, `::test_insert_review_writes_review_added_event` (de trigger van
  0004 laat daarna het afgekeurde beeld kiezen), `::test_add_issue_check_id`, `::test_no_total_score_api`.
- **Omvang:** ≈ 1800.

#### CTX — Stapcontext, documenten, pijplijn, laag- en interfacetests (ronde 4)
- **Hangt af van:** S0.
- **Bestanden:** `src/kinderboek/engine/context.py`, `src/kinderboek/core/artifacts.py`,
  `src/kinderboek/orchestrator/__init__.py`, `src/kinderboek/orchestrator/pipeline.py`; `tests/test_context.py`,
  `tests/test_artifacts.py`, `tests/test_pipeline.py`, `tests/test_layers.py`, `tests/test_interfaces.py`,
  `tests/step_helpers.py`.
- **Migratie:** geen. **Lezen:** §1, §2.2-2.3, §4.0, §4.2 (artifacts), §4.6, §4.10 (pipeline), §5.1, §6.2.
- **Levert:** `RoleConfig`, `JobConfig`, `InputRef`, `config_part`, `input_fingerprint`, de scope-helpers, `Gateway`,
  `GatewayError` en subklassen, `StepContext`, `StepResult`, `StepDefinition`; `ArtifactService`; `PIPELINE`,
  `resolve`, `initial_steps`, `dependencies`, `dependents`; `make_context`.
- **Acceptatie:** `test_context.py::test_jobconfig_roundtrip_and_refusals`, `::test_fingerprint_independent_of_order`,
  `::test_fingerprint_ignores_ids`, `::test_config_part_never_budget_or_price_cap`, `::test_make_context_running_run`;
  `test_artifacts.py::test_dedup_same_content_and_job`, `::test_human_decision_never_deduplicated`,
  `::test_list_by_job_and_scope`, `::test_step_document_needs_running_run_of_same_job`,
  `::test_versions_numbered_per_scope`, `::test_simulated_requires_mock`, `::test_locked_project_refuses_save` (afgerond en gearchiveerd: eerst de
  service, dan de database); `test_pipeline.py::test_keys_match_taxonomy`,
  `::test_dependency_table` (§6.2, ook de volgorde met gekozen beeld), `::test_resolve_missing_module_none`;
  `test_layers.py::test_import_rules` (§1.2, AST, alle modules); `test_interfaces.py::test_signatures_match_design`
  (een tabel met elke signatuur van §4; een module die nog niet bestaat wordt overgeslagen en gemeld, een
  afwijking faalt).
- **Omvang:** ≈ 1800.

#### SV1 — Providerinterfaces, mocks, schilder, fouten, prijzen, omgeving (ronde 4)
- **Hangt af van:** geen (alleen de standaardbibliotheek en Pillow).
- **Bestanden:** `src/kinderboek/services/__init__.py`, `types.py`, `base.py`, `mock.py`, `painter.py`, `faults.py`,
  `pricing.py`, `settings.py`, `testing.py`; `tests/test_services_mock.py`, `tests/test_services_painter.py`,
  `tests/test_services_settings.py`.
- **Migratie:** geen. **Lezen:** §1.2, §4.5, §8, spec 04 §2.3, §5.1, §5.7, §6.3.
- **Levert:** alle typen van §4.5 (ook `GatewayResult`, `CallContext.request_hash`), `request_summary`,
  `request_hash`, de mockproviders, `paint`, `FaultScript`, prijzen en schattingen,
  `read_environment`/`check_environment`/`api_key`, `no_network`, `ScriptedGateway`.
- **Acceptatie:** `test_services_mock.py::test_responder_via_decode_input`, `::test_deterministic`,
  `::test_bytes_differ_per_request_same_key_and_attempt`, `::test_request_hash_ignores_model_and_metadata`,
  `::test_every_fault_kind` (elke sleutel van `FAULT_KINDS` doet wat §8.5 zegt), `::test_fault_match_target_attempt_call`,
  `::test_scripted_gateway`; `test_services_painter.py::test_sizes_4k_2k`, `::test_bytes_differ_per_seed`,
  `::test_mark_outside_text_zone`, `::test_defects`; `test_services_settings.py::test_paid_calls_only_exact_1`,
  `::test_key_format_checked_never_shown`, `::test_refusals`, `::test_dotenv_real_env_wins`,
  `::test_estimates_are_upper_bounds`, `::test_no_network_blocks_sockets`.
- **Omvang:** ≈ 1850.

#### ST — Standaarden, vormcontrole van de inzending, testprofielen (ronde 4)
- **Hangt af van:** S0 (`core.canonical`).
- **Bestanden:** `src/kinderboek/engine/standards/__init__.py`; `src/kinderboek/engine/standards/data/intake_contract@1.1.json`,
  `reference_roles@0.1.json`, `page_plan@0.1.json`, `pricing@0.1.json`; `src/kinderboek/profiles/__init__.py`;
  `src/kinderboek/profiles/data/sophie.json`, `noah.json`, `emma.json`, `lucas.json`, `levi.json`, `mila.json`;
  `tests/test_standards.py`, `tests/test_profiles.py`.
- **Migratie:** geen. **Lezen:** §4.7, §7, spec 01 §2, §7 en §8, spec 03 punt 18, spec 04 (prijzen).
- **Levert:** de lader, `check_intake_shape`, vier standaarden, zes profielen.
- **Acceptatie:** `test_standards.py::test_load_highest_version`, `::test_load_set_rejects_changed_sha`,
  `::test_file_shape_and_provisional`, `::test_own_files_pinned`, `::test_shape_accepts_all_profiles`,
  `::test_shape_refusals` (onbekende sleutel, verkeerd type, onbekende toestand, waarde bij een toestand zonder
  waarde); `test_profiles.py::test_six_profiles_two_variants`, `::test_confirmed_is_original_plus_additions`,
  `::test_quotes_verbatim_in_spec01` (elke `source_text` die spec 01 letterlijk citeert, staat daar letterlijk),
  `::test_expected_rules_match_spec01_7_9`, `::test_levi_earlier_submission`,
  `::test_lucas_counterexample_own_identity`, `::test_no_contact_data`.
- **Omvang:** ≈ 1750, waarvan ≈ 900 JSON.

#### L2 — Kaft, drie uitvoersoorten, paginaplan, beoordeling van het boek (ronde 4)
- **Hangt af van:** S0, L1.
- **Bestanden:** `src/kinderboek/engine/book.py`, `layout.py`, `checks.py`, `pdf.py`, `preview.py`, `engine/__init__.py`;
  `src/kinderboek/core/books.py`, `core/taxonomy.py`, `core/models.py`; `src/kinderboek/lab/views/book.py`;
  `src/kinderboek/demo_book.py`; `tests/test_engine_layout.py`, `tests/test_engine_pdf.py`,
  `tests/test_engine_master_layout.py`, `tests/test_ui_master_layout.py`, `tests/engine_helpers.py`,
  `tests/test_books.py`, `tests/test_ui.py`, `tests/test_engine_outputs.py` (nieuw), `tests/test_book_reviews.py` (nieuw).
- **Migratie:** geen (de DDL van `book_reviews` en de exportsoorten staat in S0). **Lezen:** de opdracht P_L2,
  §3.4, §4.4 (N1-N12), §5.7, §8.1, §14.
- **Levert:** P_L2 zonder de DDL, met N1-N12; `ENGINE_VERSION` één hoger dan na L1 (verwacht 5, N7).
- **Acceptatie:** wat P_L2 vraagt, plus `test_book_reviews.py::test_valid_approval_only_latest_exact`,
  `::test_record_review_job_id`, `::test_feedback_shape`; `test_engine_outputs.py::test_review_without_confirmed_dimensions`,
  `::test_released_needs_valid_approval`, `::test_final_needs_confirmation_and_approval`,
  `::test_final_refuses_mock_generator`, `::test_no_cover_fallback_placeholder`,
  `::test_fingerprint_ignores_confirmation` (N2), `::test_page_minimum_blocks_only_final`,
  `::test_exact_text_detects_changed_character`, `::test_blocked_attempt_recorded`, `::test_mock_banner_from_content`
  (N9), `::test_notices_on_every_page_and_block_final` (N11); `test_book_reviews.py::test_record_review_in_same_transaction`
  (N10); `test_books.py::test_issue_check_id_mapped` (N8), `::test_layout_save_locked_project_dutch_message`,
  `::test_cover_follows_rejected_file_rule` (N12); het voorbeeldboek gebouwd en de pagina's bekeken.
- **Omvang:** volgens P_L2.

#### EF — Gateway, providerregister, grootboek (ronde 5)
- **Hangt af van:** SV1, CTX, C1, ST.
- **Bestanden:** `src/kinderboek/engine/gateway.py`, `engine/providers.py`, `src/kinderboek/core/ledger.py`;
  `tests/test_gateway.py`, `tests/test_providers_registry.py`, `tests/test_ledger.py`.
- **Migratie:** geen. **Lezen:** §2.2, §2.4, §3.3, §4.2 (ledger), §4.5, §4.6, §4.8, §6.3-6.6, §8.5.
- **Levert:** `LedgerService` en zijn dataclasses, `LedgerGateway`, `idempotency_key`, `ProviderSet`,
  `MOCK_RESPONDERS`, `resolve_responder`, `build_provider_set`, `make_gateway` (`request_summary` en `request_hash`
  komen uit SV1).
- **Acceptatie:** `test_ledger.py::test_finish_once`, `::test_budget_refused_writes_no_row`,
  `::test_step_cap_cumulative_over_scopes`, `::test_attempt_cap_includes_retries_and_fallback`,
  `::test_second_job_stops_at_project_budget`, `::test_mode_mismatch`, `::test_paid_needs_latest_config_with_approver`,
  `::test_find_reusable_key_hash_mode`, `::test_rejected_never_resent_any_job`, `::test_cost_view_counts_unknown_outcome`,
  `::test_malformed_without_usage_counts_estimate`, `::test_model_switches_include_config_changes`;
  `test_gateway.py::test_reuse_without_new_row`, `::test_temporary_retries_then_one_fallback`,
  `::test_no_fallback_after_refusal_or_permanent`, `::test_rate_limit_waits_retry_after`,
  `::test_failed_output_same_model_until_limit`, `::test_failed_output_window_per_run`, `::test_live_refusal_order`,
  `::test_crash_before_send_counts_estimate`, `::test_resume_reuses_succeeded_call`, `::test_served_model_differs_event`,
  `::test_rereads_latest_config_per_call`, `::test_price_unknown_has_cause`, `::test_heartbeat_conflict_stops`,
  `::test_slow_adapter_keeps_lease`;
  `test_providers_registry.py::test_responders_resolve_or_dutch_lookup_error`, `::test_live_adapters_imported_lazily`.
- **Omvang:** ≈ 1900.

#### E-IN — Inputvalidatie en personalisatieanalyse (ronde 5)
- **Hangt af van:** CTX, ST, C2, SV1.
- **Bestanden:** `src/kinderboek/engine/intake.py`, `engine/personalization.py`;
  `engine/standards/data/intake_rules@1.1.json`, `personalization_rules@0.2.json`; `tests/test_intake_rules.py`,
  `tests/test_personalization.py`.
- **Migratie:** geen. **Lezen:** §2.3, §4.9 (E-IN), §5.1, §5.8, §7, §8.2, spec 01 §3-§7.
- **Levert:** `VALIDATE_STEP`, `IntakeFinding`, `IntakeOutcome`, `validate`, `mock_judgement`, `PERSONALIZATION_STEP`,
  `analyse`.
- **Acceptatie:** `test_intake_rules.py::test_rule[IV-01]` … `[IV-17]` (per regel een minimaal eigen geval),
  `::test_judgement_rules_record_basis` (IV-11, IV-14), `::test_one_question_per_open_point`,
  `::test_stop_mens_blocks`, `::test_original_profiles_expected_rules`, `::test_confirmed_profiles_pass`, de gevallen
  van §7.5 (`::test_pl14_wrong_profile_source_refused`, `::test_pl14_current_profile_allowed`,
  `::test_pl14_latest_levi_correction_used`, `::test_empty_field_in_later_version_is_not_a_deletion`,
  `::test_reveal_yes_not_decided_asks_confirmation`);
  `test_personalization.py::test_pl_rules_from_standard`, `::test_fact_provenance`, `::test_unknown_never_invented`,
  `::test_minimal_vs_rich`, `::test_unknown_sex_neutral`, `::test_reveal_route`.
- **Omvang:** ≈ 1850.

#### E-STORY1 — Vaste vorm, vergrendeling, telregel, code-controles (ronde 5)
- **Hangt af van:** CTX, ST, L2 (typeset, layout).
- **Bestanden:** `src/kinderboek/engine/manuscript.py`, `engine/editorial.py`; `engine/standards/data/length_profiles@0.1.json`,
  `counting_rule@1.0.json`, `manuscript_form@1.0.json`, `editorial@1.0.json`; `tests/test_manuscript.py`,
  `tests/test_editorial.py`.
- **Migratie:** geen. **Lezen:** §2.3, §4.9 (E-STORY1), §5.2, §5.6, spec 02 §3-§6, §9.
- **Levert:** `LOCK_STEP`, `fixed_form_problems`, `spread_sha256`, `build_lock`, `verify_lock`, `count_words`,
  `code_checks`, `review_shape_problems`, `passes`, `revision_scope`, `changed_outside_scope`, `fit_problems`.
- **Acceptatie:** `test_editorial.py::test_count_words_sophie_a_noah_c` (spec 02 §9.5), `::test_length_signal_never_blocks`,
  `::test_unknown_sex_check`, `::test_family_role_check`, `::test_excluded_topic_check`, `::test_fit_problem_on_long_spread`,
  `::test_passes_has_no_total_score`, `::test_subtitle_with_excluded_word_is_h4`, `::test_decorative_without_criterion3_unusable`,
  `::test_theme_doubt_blocks_not_locked`, `::test_waived_findings_pass`, `::test_changed_outside_scope_detected`;
  `test_manuscript.py::test_hashes_of_six_examples` (spec 02 §9.2), `::test_lock_impact_against_previous`,
  `::test_lock_refuses_text_that_print_text_changes`, `::test_lock_text_equals_reviewed_version`,
  `::test_lock_refuses_without_passing_review`, `::test_lock_writes_only_changed_scenes`,
  `::test_verify_lock_detects_scene_edit`, `::test_placeholder_not_locked`.
- **Omvang:** ≈ 1700.

#### E-VQA — Visuele controles (ronde 5)
- **Hangt af van:** CTX, ST, C2, SV1, L2.
- **Bestanden:** `src/kinderboek/engine/visualqa.py`; `engine/standards/data/visual_checks@1.1.json`,
  `cover_checks@0.1.json`; `tests/test_visualqa.py`, `tests/test_visualqa_regression.py`.
- **Migratie:** geen. **Lezen:** §4.9 (E-VQA), §5.6, §8.2-8.3, spec 03 §7-§8.
- **Levert:** `ImageCheckInput`, `printed_region`, `deterministic_checks`, `vision_checks`, `detail_tiles`,
  `findings_from_judgement`, `perceptual_hash`, `near_duplicates` (alleen een signaal), `mock_judge`.
- **Acceptatie:** `test_visualqa.py::test_every_rule_in_standard`, `::test_aspect_and_resolution_measured`,
  `::test_busy_text_zone_detected`, `::test_text_zone_measured_after_crop`, `::test_detail_checks_get_tiles`,
  `::test_thresholds_marked_hypothesis`, `::test_near_duplicate_is_signal_only`, `::test_not_executable_kept_with_reason`,
  `::test_blocking_never_compensated`, `::test_mock_judge_reads_defect`;
  `test_visualqa_regression.py::test_positive_examples_pass`, `::test_negative_examples_fail`,
  `::test_regression_set_from_labels`.
- **Omvang:** ≈ 1650.

#### E-VIS1 — Storyboard en promptcompiler (ronde 5)
- **Hangt af van:** CTX, ST, C2, SV1; de vorm van `manuscript_lock` (§2.3) van E-STORY1.
- **Bestanden:** `src/kinderboek/engine/storyboard.py`, `engine/promptcompiler.py`; `engine/standards/data/storyboard@0.1.json`,
  `reference_prompt@0.1.json`, `prompt_template@1.1.json`, `cover_prompt@0.1.json`; `tests/test_storyboard.py`,
  `tests/test_promptcompiler.py`.
- **Migratie:** geen. **Lezen:** §4.9 (E-VIS1), §5.3-5.5, §6.2, `docs/specs/voorbeelden/prompttemplate-v1.1.md`,
  spec 03 §3-§5.
- **Levert:** `STORYBOARD_STEP`, `brief_checks`, `invalidation_scope`, `mock_storyboard`, `PROMPT_STEP`, `ReferenceUse`,
  `CompiledPrompt`, `PromptCompileError`, `corrections_for`, `compile_scene_prompt`, `compile_cover_prompt`,
  `compile_reference_prompt`, `compile_for_scene`, `save_prompt`.
- **Acceptatie:** `test_promptcompiler.py::test_template_sha_matches_spec`, `::test_no_open_placeholder`,
  `::test_every_slot_filled_from_named_field`, `::test_prompt_contains_exact_locked_text`,
  `::test_reference_order_and_limit`, `::test_drop_order`, `::test_full_art_with_text_refused`,
  `::test_identical_version_reused`, `::test_lab_and_engine_same_compiler`, `::test_crop_sentence_in_p12`,
  `::test_corrections_for_three_sources`, `::test_automatic_corrections_lapse_with_new_brief`, `::test_replaces_previous`,
  `::test_manifest_contents` (alle velden van §5.4), `::test_manifest_has_no_ids_or_attempt`;
  `test_storyboard.py::test_brief_all_fields`, `::test_point19_checks`, `::test_camera_differs_from_neighbours`,
  `::test_no_story_object_before_origin`, `::test_each_paragraph_assigned_once`, `::test_steps_per_scene_and_cover`,
  `::test_removed_scene_skipped`, `::test_style_singleton_from_template`, de ongeldigheidsregels van §5.9
  (`::test_wording_change_copies_all_briefs`, `::test_action_change_asks_spread_and_neighbours`,
  `::test_recurring_element_change_invalidates_all_its_spreads`, `::test_title_change_invalidates_cover_and_title_page`,
  `::test_missing_annotation_counts_as_action`).
- **Omvang:** ≈ 1900.

#### O1 — Runner, ingangen en besluiten (ronde 5)
- **Hangt af van:** C1, C2, CTX, ST, SV1, L2.
- **Bestanden:** `src/kinderboek/orchestrator/runner.py`, `orchestrator/api.py`, `src/kinderboek/core/decisions.py`;
  `tests/test_orchestrator_runner.py`, `tests/test_orchestrator_api.py`, `tests/test_decisions.py`,
  `tests/orchestrator_fakes.py` (een nep-pijplijn van kleine stappen en een nep-gateway).
- **Migratie:** geen. **Lezen:** §2.3 (`human_decision`, `review_package`), §2.5, §3, §4.2 (decisions en de
  bouwstenen `*_in`), §4.10, §6, §7.3-7.4.
- **Levert:** `GatewayFactory`, `RunReport`, `Runner`, `main`, `clean_traceback`; `DecisionService` (`decide`,
  `submit_review`); de api van §4.10 met `start_background_run` (`submit_review` en `decide` via
  `backend.decisions`).
- **Acceptatie:** `test_orchestrator_runner.py::test_pipeline_order`, `::test_reuse_by_fingerprint_no_handler_call`,
  `::test_stale_propagation_transitive`, `::test_revalidation_catches_lab_edit`, `::test_missing_handler_blocks`,
  `::test_gateway_error_blocks_with_reason`, `::test_exception_blocks_with_clean_traceback`,
  `::test_simulated_crash_resume_no_rerun`, `::test_lease_too_short_refused`, `::test_superseded_by_newer_submission`,
  `::test_max_steps_requeues`; `test_orchestrator_api.py::test_submit_creates_project_and_job`,
  `::test_duplicate_submission_same_job`, `::test_changed_intake_cancels_old_job`,
  `::test_newer_version_while_running_returns_none`, `::test_shape_refused_with_event`,
  `::test_resubmit_creates_missing_job`, `::test_decide_and_review_go_through_decisions`,
  `::test_start_background_run_command`, `::test_cancel_and_resume`, `::test_job_status_evidence`;
  `test_decisions.py::test_submit_review_is_atomic`, `::test_review_wrong_fingerprint_refused`,
  `::test_each_kind_allowed_states` (de tabel van §6.8), `::test_engine_actor_or_empty_reason_refused`,
  `::test_human_decision_has_job_id_never_dedup`, `::test_accept_findings_labels_issues_review`,
  `::test_set_project_budget_unblocks`, `::test_set_price_cap_unblocks_price_unknown`,
  `::test_retry_refused_after_rejection`, `::test_choose_cover_refuses_rejected_file`.
- **Omvang:** ≈ 2150 (zie R4).

#### E-BRIEF — Story Brief en Story Bible (ronde 6)
- **Hangt af van:** CTX, ST, E-IN (de vorm van `personalization_analysis`).
- **Bestanden:** `src/kinderboek/engine/storybrief.py`, `engine/storybible.py`; `engine/standards/data/story_brief@0.1.json`;
  `tests/test_storybrief.py`, `tests/test_storybible.py`.
- **Migratie:** geen. **Lezen:** §2.3, §4.9 (E-BRIEF), §5.8, spec 01 §5-§6, spec 02 §2.
- **Levert:** `BRIEF_STEP`, `build_brief`, `BIBLE_STEP`, `personalization_fields`, `character_entities`.
- **Acceptatie:** `test_storybrief.py::test_ten_fields_with_sources`, `::test_open_decision_waits_input`,
  `::test_unknowns_become_uncertainties`, `::test_length_target_from_profile`;
  `test_storybible.py::test_mapping_table` (elke rij van §5.8), `::test_every_contract_field_mapped_or_explained`,
  `::test_pronouns_empty_for_die_by_name_other`, `::test_unasked_fields_stay_empty`,
  `::test_character_per_depicted_member`, `::test_snapshot_created`, `::test_only_own_keys_updated`.
- **Omvang:** ≈ 1300.

#### E-STORY2 — Verhaalidee, schrijven, beoordelen, herzien (ronde 6)
- **Hangt af van:** CTX, ST, SV1, E-STORY1.
- **Bestanden:** `src/kinderboek/engine/story.py`; `engine/standards/data/writer_instructions@1.0.json`,
  `reviewer_instructions@1.0.json`, `story_concept@1.0.json`; `tests/test_story.py`.
- **Migratie:** geen. **Lezen:** §2.3, §4.9 (E-STORY2), §5.2, §8.2, spec 02 §2, §7-§8.
- **Levert:** `CONCEPT_STEP`, `MANUSCRIPT_STEP`, `writer_request`, `reviewer_request`, `mock_concept`, `mock_write`,
  `mock_review`.
- **Acceptatie:** `test_story.py::test_reviewer_sees_no_writer_self_assessment_or_concept`,
  `::test_mock_write_fixed_form_confirmed_facts_only`, `::test_revision_changes_only_scoped_spreads`,
  `::test_editorial_fail_revision_then_pass`, `::test_max_versions_then_editorial_not_passed`,
  `::test_technical_failure_not_an_attempt`, `::test_quote_must_be_in_text`, `::test_text_feedback_from_revision_plan`,
  `::test_requests_carry_usage_route`, `::test_reveal_violation_is_h3_blocker`, `::test_previous_findings_second_round`,
  `::test_live_like_writer_revision_outside_scope_is_failed_attempt`.
- **Omvang:** ≈ 1450.

#### E-REF — Referenties (ronde 6)
- **Hangt af van:** C2, CTX, SV1, E-VIS1, E-VQA.
- **Bestanden:** `src/kinderboek/engine/references.py`; `tests/test_reference_engine.py`.
- **Migratie:** geen. **Lezen:** §3.5-3.6, §4.9 (E-REF), §5.5, §8.3, spec 03 §4.
- **Levert:** `PLAN_STEP`, `REF_STEP`, `plan_references`, `resolve_masters`.
- **Acceptatie:** `test_reference_engine.py::test_plan_roles_from_entities`, `::test_live_without_master_blocks`,
  `::test_mock_masters_never_vis_keys`, `::test_provisional_after_passing_qa`, `::test_rejected_after_attempts`,
  `::test_provenance_version_hash_role`, `::test_engine_never_approves_or_touches_masters`.
- **Omvang:** ≈ 950.

#### E-ART — Illustraties, kaft, vergelijkende QA, gerichte correctie (ronde 6)
- **Hangt af van:** CTX, C2, SV1, E-VQA, E-VIS1.
- **Bestanden:** `src/kinderboek/engine/illustration.py`, `engine/autorevise.py`; `tests/test_illustration.py`,
  `tests/test_autorevise.py`.
- **Migratie:** geen. **Lezen:** §4.9 (E-ART), §5.4-5.6, §6.2 (twee stappen per poging), §6.5, §8.3-8.5, spec 03 §6-§8.
- **Levert:** `ART_STEP` (scene-uitvoer `selected_image_id`; kaft `proposed_cover_image_id`), `COMPARE_STEP`,
  `correction_for`, `regression`, `choose`, `can_keep`.
- **Acceptatie:** `test_illustration.py::test_selects_first_without_blocking`, `::test_failed_attempt_requests_correction`,
  `::test_attempt_limit_blocks`, `::test_resume_after_import_no_duplicate`, `::test_cover_proposed_not_chosen`,
  `::test_comparative_groups_of_four_overlap_one`, `::test_comparative_send_back_bounded`,
  `::test_artwork_only_request`, `::test_accept_findings_selects_rejected_attempt`,
  `::test_keep_image_when_only_title_changed`, `::test_kept_image_after_failed_first_attempt`,
  `::test_retry_starts_new_window`, `::test_compare_send_back_stales_prompt_compile_only`,
  `::test_revision_after_selected_image_imports_new_image`, `::test_resolve_superseded_issues_after_select`;
  `test_autorevise.py::test_correction_only_from_findings`, `::test_regression_vs10`,
  `::test_choose_without_total_score`.
- **Omvang:** ≈ 1650.

#### E-BOOK — Opmaak, samenstellen, integrale controle, reviewpakket, vrijgave (ronde 6)
- **Hangt af van:** L2, E-STORY1, CTX, C2, C1.
- **Bestanden:** `src/kinderboek/engine/bookflow.py`, `engine/bookreview.py`; `tests/test_bookflow.py`,
  `tests/test_bookreview.py`.
- **Migratie:** geen. **Lezen:** §3.4, §4.4, §4.9 (E-BOOK), §5.2, §5.7, §6.5.
- **Levert:** `LAYOUT_STEP`, `ASSEMBLE_STEP`, `AWAIT_STEP`, `RELEASE_STEP`, `build_layout`, `book_is_mock`,
  `notices_for`, `integral_check`, `review_package`.
- **Acceptatie:** `test_bookflow.py::test_layout_master_and_cover_proposal`, `::test_page_plan_without_forced_text`,
  `::test_review_export_mock_marked`, `::test_exact_text_mismatch_blocks`, `::test_assemble_after_open_attempt`,
  `::test_assemble_blocks_when_used_image_not_selected` (een mens keurde in het Lab een gebruikt beeld af),
  `::test_await_review_transition`, `::test_release_requires_valid_approval`,
  `::test_change_after_approval_needs_new_review`, `::test_final_only_when_allowed`,
  `::test_final_not_blocked_by_issues_of_failed_attempts`, `::test_review_package_lists_provisional_standards`,
  `::test_notices_passed_to_export`;
  `test_bookreview.py::test_integral_check_contents`, `::test_review_package_contents`.
- **Omvang:** ≈ 1400.

#### E-FB — Feedback, herzieningsplan, verbeterkandidaten (ronde 6)
- **Hangt af van:** L2 (`BookReview`), CTX, C1.
- **Bestanden:** `src/kinderboek/engine/feedback.py`, `src/kinderboek/core/improvements.py`; `tests/test_feedback.py`,
  `tests/test_improvements.py`.
- **Migratie:** geen. **Lezen:** §2.3, §3.7, §4.2 (improvements), §4.9 (E-FB), §5.9, §6.2.
- **Levert:** `FEEDBACK_STEP`, `analyse_feedback`, `revision_plan`, `mock_classify`; `ImprovementService`.
- **Acceptatie:** `test_feedback.py::test_text_comment_goes_through_manuscript`, `::test_image_comment_only_that_scope`,
  `::test_cover_choice_routes_layout`, `::test_system_comment_is_candidate_not_change`, `::test_minimal_stale_set`,
  `::test_inputs_pinned_to_reviewed_versions`, `::test_every_item_classified`,
  `::test_scene_comment_swapping_character_changes_brief`, `::test_doubt_takes_heaviest_route`,
  `::test_replaces_previous_correction`; `test_improvements.py::test_propose_idempotent`,
  `::test_release_needs_human_and_evidence`, `::test_engine_cannot_decide`.
- **Omvang:** ≈ 1100.

#### SV2 — Echte adapters (ronde 7)
- **Hangt af van:** SV1, EF.
- **Bestanden:** `src/kinderboek/services/claude.py`, `services/google_image.py`, `services/classify.py`, `pyproject.toml`
  (de vier SDK's als gewone afhankelijkheden, marker `live`, `-m "not live"` in `addopts`);
  `tests/test_services_claude.py`, `tests/test_services_google.py`, `tests/test_services_classify.py`,
  `tests/test_services_live.py` (marker `live`; nooit standaard), `tests/fake_transport.py`.
- **Migratie:** geen. **Lezen:** §4.5, §6.3, spec 04 volledig.
- **Levert:** `ClaudeTextProvider`, `ClaudeVisionProvider`, `GoogleImageProvider`, de indeling van fouten en uitkomsten.
- **Acceptatie** (echte SDK met nep-transport, `no_network` aan): `test_services_claude.py::test_request_shape`,
  `::test_outcomes_refusal_truncated_unexpected`, `::test_sdk_retries_recorded`, `::test_never_fallbacks_param`,
  `::test_key_never_in_error`, `::test_vision_images_downscaled` (spec 04 §3.5);
  `test_services_google.py::test_image_config_and_inline_references`,
  `::test_blocked_finish_reasons`, `::test_no_image`, `::test_timeout_outcome_unknown`, `::test_refuses_to_start`;
  `test_services_classify.py::test_status_table` (elke status en uitzondering → soort).
- **Omvang:** ≈ 1850.

#### LAB — Productieoverzicht en beoordelen in het Lab (ronde 7)
- **Hangt af van:** O1 en alle engine-pakketten.
- **Bestanden:** `src/kinderboek/lab/views/production.py`, `new_production.py`, `masters.py`, `improvements.py`,
  `qa_labels.py`, `lab/views/prompts.py` (samenstellen met `compile_for_scene`), `lab/app.py`, `lab/ui.py`, `lab/nav.py`;
  `tests/test_ui.py`, `tests/test_ui_production.py`.
- **Migratie:** geen. **Lezen:** §4.10, §4.11, §0.3, CLAUDE.md (Streamlit-regels).
- **Levert:** de schermen van §4.11.
- **Acceptatie:** `test_ui_production.py::test_new_production_from_profile`, `::test_overview_sections` (intake,
  status, manuscript, boek, beelden en kaft, bevindingen met bewijslabel, revisies, kosten en tijd),
  `::test_approve_and_targeted_reject`, `::test_decisions`, `::test_mock_label_visible`, `::test_masters_human_only`,
  `::test_provisional_standards_banner`, `::test_evidence_note_shown_for_human`, `::test_background_run_started_not_inline`;
  rooktests in `test_ui.py`; een blik in een echte browser.
- **Omvang:** ≈ 1400.

#### T14 — De scenario's van §14, de CLI en de demo (ronde 7)
- **Hangt af van:** alle pakketten van ronde 3-6.
- **Bestanden:** `src/kinderboek/demo_production.py`, `src/kinderboek/orchestrator/__main__.py`;
  `tests/test_scenarios_full.py`, `tests/test_scenarios_intake.py`, `tests/test_scenarios_faults.py`,
  `tests/test_scenarios_review.py`, `tests/test_demo_production.py`, `tests/test_orchestrator_cli.py`,
  `tests/scenario_helpers.py`.
- **Migratie:** geen. **Lezen:** §4.10-4.11, §5, §6, §8, §9.6.
- **Levert:** `python -m kinderboek.demo_production`, `python -m kinderboek.orchestrator`, de scenario's van §9.6.
  Scenario's draaien met de illustrator op 2K (sneller); de demo op 4K.
- **Acceptatie:** elke test van §9.6.
- **Omvang:** ≈ 1850.

#### DOC — Documentatie en dekkingsmatrix (ronde 8)
- **Hangt af van:** alle pakketten van ronde 3-7; DOC staat alleen in ronde 8, zodat elke test die de matrix noemt
  in zijn worktree al bestaat.
- **Bestanden:** `README.md`, `CLAUDE.md`, `docs/DEKKINGSMATRIX.md`, `docs/ARCHITECTUUR-PRODUCTIE.md`, `tests/test_docs.py`.
- **Migratie:** geen. **Lezen:** dit hele document, §10, de opdracht §16.
- **Levert:** de architectuur zoals gebouwd, de matrix eis → mechanisme → test (uit §10), de commando's, de grens
  tussen bewezen, gesimuleerd en onbewezen.
- **Acceptatie:** `test_docs.py::test_matrix_tests_exist` (elke genoemde test bestaat, via AST),
  `::test_every_requirement_has_a_test`, `::test_readme_commands_importable`, `::test_no_secrets_or_contact_data`.
- **Omvang:** ≈ 1000.

### 9.4 Koppelingen binnen één ronde

| Ronde | Van → naar | Koppeling (vast in dit document) | Nepdeel in de tests van de afnemer |
|---|---|---|---|
| 4 | C1 → CTX, C2, EF, E-FB, O1 | constructoren `ArtifactService(db)`, `IntakeService(db)`, `ReferenceService(db, files)`, `QAService(db)`, `LedgerService(db, files)`, `ImprovementService(db)`, `DecisionService(db)` (luie eigenschappen) | C1 test de eigenschappen met een tijdelijke module in `sys.modules` |
| 4 | C1, C2, CTX, L2 (voor O1 in ronde 5) | de bouwstenen op een open verbinding van §4.2 (`*_in`, `artifacts.save_in`, `qa.add_label_in`, `reviews.insert_review`, `reviews.set_issue_status_in`, `books.record_review_in`): elk met dezelfde controles en events als de gewone methode, zonder eigen transactie | elk pakket test zijn eigen bouwsteen binnen een `db.write()` van de test |
| 4 | CTX → C1 | `pipeline.dependencies` leest alleen `step_key`, `scope`, `status`, `outputs` van `StepRecord` | een eigen dataclass met die velden |
| 4 | C2 ↔ L2 | de kolom `issues.check_id` (S0); `ReviewService.add_issue(..., detected_by: str = "human", check_id: str = "") -> Issue` en `insert_issue(..., check_id)` (C2, §4.3); `Issue.check_id: str = ""` via `issue_from_row` (L2, N8) | C2 leest in `test_qa.py` de kolom met SQL, niet via `Issue.check_id`; L2 maakt in `test_books.py::test_issue_check_id_mapped` de issue met een SQL-insert in de test, niet via `add_issue` |
| 4 | CTX → SV1, ST | typen onder `TYPE_CHECKING`; `StepContext.standards` met `.get`, `.pins`, `.not_approved` | een klein object met die methoden |
| 5 | O1 → EF | `make_gateway` (§4.8) via `GatewayFactory` | `orchestrator_fakes.FakeGateway` |
| 5 | O1 → stappakketten | `pipeline.resolve` laadt lui; ontbreekt een module: `internal_error` | `orchestrator_fakes` met een nep-pijplijn |
| 5 | E-IN, E-STORY1, E-VQA, E-VIS1 → EF | alleen het `Gateway`-protocol | `services.testing.ScriptedGateway` + `tests/step_helpers.make_context` |
| 5 | E-VIS1 → E-STORY1 | de inhoud van `manuscript_lock` (§2.3, met `impact`) | het document zelf aanmaken met `ArtifactService.save` |
| 5 | E-VIS1 → E-ART, E-FB | `corrections_for` leest `image_qa_report` (`target_scope`, `brief_sha256`, `correction{slot, text}`), `comparative_qa_report.send_back` en `revision_plan.corrections`/`brief_changes` (§2.3), die pas in ronde 6 geschreven worden | de documenten zelf aanmaken met `ArtifactService.save` |
| 6 | E-STORY2 → E-BRIEF | de inhoud van `story_brief` en `personalization_analysis` (§2.3) | documenten aanmaken |
| 6 | E-ART → E-REF | `project_references` en de statussen van §3.5 | referenties aanmaken met `ReferenceService` |
| 6 | E-BOOK → E-ART | `outputs.selected_image_id` van `scene_art scene:N`, `outputs.proposed_cover_image_id` van `scene_art cover`; na het kiezen zijn de issues van mislukte pogingen afgesloten (`resolve_superseded_issues`) | beelden importeren, stapuitvoer zetten met `make_context`, issues afsluiten met `QAService` |
| 6 | E-STORY2, E-BOOK → E-FB | de inhoud van `revision_plan` (§2.3: `text_changes`, `layout_changes`, `cover_choice`) | het document aanmaken |
| 6 | E-FB → E-BOOK | de inhoud van `review_package` (§2.3: `lock_artifact_id`, `storyboard_artifact_id`, `cover`) | het document aanmaken |
| 7 | SV2, LAB, T14 → elkaar | geen codekoppeling: LAB en T14 draaien op de mocks; SV2 levert alleen de protocollen van §4.5 (al in SV1) | — |
| 8 | — | DOC staat alleen in zijn ronde | — |

### 9.5 Controle aan het einde van een ronde

| Na ronde | Contract | Mockproductie van begin tot eind (in een tijdelijke `KINDERBOEK_DATA_DIR`) |
|---|---|---|
| 3 | volledige suite; `check_integrity()` leeg; schema tegen taxonomie: `test_schema_production.py::test_taxonomy_mirrors_checks`; de lead vergelijkt `core/canonical.py` met §4.1 en de sleutels met §2.5 (`test_interfaces.py` en `test_layers.py` bestaan pas na ronde 4) | `python -m kinderboek.demo_book`; het voorbeeldboek exporteert zoals vóór S0 |
| 4 | `test_interfaces.py`, `test_layers.py` | voorbeeldboek → review-PDF (`export_output(kind='review')`) → `record_review(approved)` → `released`; `final` geweigerd zonder bevestigde maten; een inzending van Sophie (`confirmed`) via `IntakeService.receive` + `create_job` + `ensure_steps(initial_steps())` |
| 5 | idem | `submit_questionnaire` (Sophie `confirmed`, mock) + `run_job` → `intake_validate` en `personalization` geslaagd, dan `blocked` `internal_error` "stap nog niet gebouwd" bij `story_brief`; de zes `original`-profielen → `needs_input` met de vragen van §7.5; `compile_for_scene` op het voorbeeldboek |
| 6 | idem | Sophie `confirmed` → `awaiting_human_review`; review-PDF bekeken (rasterize); `submit_review(changes_requested, text op spread 2)` → `run_job` → opnieuw `awaiting_human_review` met een nieuwe fingerprint, alleen de geraakte scènes nieuw getekend; `submit_review(approved)` → `run_job` → `completed` met `released` |
| 7 | idem | `python -m kinderboek.demo_production`; alle scenario's van §9.6; het Lab in een browser: productie starten, bekijken, afkeuren, goedkeuren |
| 8 | idem + `test_docs.py` | als na ronde 7, op de hoofdtak met DOC; elk commando uit de README uitgevoerd |

### 9.6 De situaties van §14 van de opdracht → tests (T14)

| Situatie | Test | Profiel |
|---|---|---|
| Volledig boek vanuit één inzending | `test_scenarios_full.py::test_full_book_from_one_submission` | Sophie `confirmed` |
| Minimale tegenover uitgebreide personalisatie | `test_scenarios_full.py::test_minimal_vs_rich_personalization` | Noah tegenover Sophie, Mila |
| Meerdere leeftijden en gezinssituaties | `test_scenarios_full.py::test_ages_and_families[<profiel>]` (alle zes `confirmed` tot `awaiting_human_review`) | 2-5 jaar; mama en papa, twee moeders, grootouders, huisdier |
| Onbekend babygeslacht | `test_scenarios_full.py::test_unknown_baby_sex_neutral` | Noah, Lucas |
| Ontbrekende of tegenstrijdige gegevens | `test_scenarios_intake.py::test_original_profiles_need_input`, `::test_contradiction_sophie_iv12`, `::test_rule_without_profile[IV-xx]` | de zes `original` |
| Gewijzigde intake | `test_scenarios_intake.py::test_changed_intake_levi` | Levi (twee versies) |
| Onbekend of onbevestigd moment van bekendmaking | `test_scenarios_intake.py::test_reveal_gate` | Noah, Levi |
| Redactionele afkeur en automatische revisie | `test_scenarios_faults.py::test_editorial_reject_then_revision` | Emma + `editorial_fail` |
| Visuele afkeur en automatische revisie | `test_scenarios_faults.py::test_visual_reject_then_correction`, `::test_corrected_image_kept_after_title_change` (daarna alleen een nieuwe titel: het gecorrigeerde beeld blijft) | Emma + `busy_text_zone` op spread 3 |
| Een mens aanvaardt een visuele bevinding | `test_scenarios_review.py::test_visual_override_then_final_not_blocked_by_issue` (`accept_findings` → beeld gekozen, issue `wont_fix`, menselijke beoordeling; `final` niet geblokkeerd door dat issue) | Emma + `busy_text_zone` |
| Herhaalde providerfouten | `test_scenarios_faults.py::test_repeated_provider_errors` (storing → herhalen → één reservemodel met reden; weigering → nooit opnieuw) | Emma |
| Budgetoverschrijding | `test_scenarios_faults.py::test_budget_exceeded_then_raised` | Emma, `simulated_cost_micros` > 0 |
| Procesonderbreking en hervatting | `test_scenarios_faults.py::test_crash_and_resume[before_send\|after_send\|between_steps]`, `::test_crash_after_send_no_double_book` | Mila |
| Dubbele inzending | `test_scenarios_intake.py::test_duplicate_submission` | Lucas |
| Projectisolatie | `test_scenarios_intake.py::test_project_isolation_two_lucases` | twee keer Lucas, andere `external_id` |
| Correcte afhankelijkheidsinvalidatie | `test_scenarios_review.py::test_invalidation_text_vs_image` (tekst op spread 2 → manuscript; beeldopmerking op spread 5 → alleen die scène; de rest hergebruikt, geen nieuwe aanroepen), `::test_text_change_on_spread_2_keeps_other_images` (met een storyboard-responder die bij elke vraag andere woorden kiest: nul beeldaanroepen voor de andere spreads) | Sophie |
| Exacte transcriptie manuscript → PDF | `test_scenarios_full.py::test_exact_transcription_manuscript_to_pdf` | Sophie |
| Menselijke review en hernieuwde revisie | `test_scenarios_review.py::test_review_cycle` | Sophie |
| Blokkering van definitieve export zonder geldige goedkeuring | `test_scenarios_review.py::test_export_blocked_without_valid_approval` (geen, oudere, na wijziging; pogingen vastgelegd) | Sophie |
| Reproduceerbare demonstratie | `test_demo_production.py::test_demo_runs_to_awaiting_review` | Sophie |
| CLI | `test_orchestrator_cli.py::test_submit_run_status_review_outputs` | Noah |

## 10. Eisentabel: §4-15 van de opdracht → mechanisme → pakket → test

"R1" = ronde 1 (buiten dit ontwerp; testnamen zoals in commit `514ce39`; de export-eenheid had bij de eindcontrole
nog niets gecommit).
Testnamen zonder pad staan in `tests/`. DOC (ronde 8; `docs/DEKKINGSMATRIX.md`, `test_docs.py`) controleert dat
elke genoemde test bestaat.

### 10.1 §4 Integriteit van de bestaande backend

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| beschadigd bestand herstellen bij correcte herimport | `filestore` + `_shared.record_file_repair` | R1 | `test_integrity_services.py::test_same_size_corrupted_image_is_repaired_on_a_correct_reimport` |
| ongeldige leeftijden en veldtypen weigeren | `taxonomy.FIELD_TYPES`; intake: `check_intake_shape` | R1, ST | `test_integrity_services.py::test_an_age_outside_the_rules_is_refused`, `test_standards.py::test_shape_refusals` |
| geldige statusovergangen (project, prompt, beeld; nieuw: productie, stap, aanroep, referentie, master, kandidaat) | 0004 deel 1; S0 deel 5 + `taxonomy.*_TRANSITIONS` | R1, S0, C1, C2 | `test_integrity_services.py::test_the_database_refuses_a_project_status_change_outside_the_steps`, `test_schema_production.py::test_every_trigger_hit_with_own_message`, `test_production.py::test_job_transitions_table`, `test_references.py::test_reference_status_rules` |
| afgekeurd beeld niet opnieuw zonder nieuwe beoordeling, ook niet via hetzelfde bestand of als kaft | `images_rejected_needs_new_review`, `images_rejected_file_not_selected`, `images_rejected_file_not_reused` (A7); kaft: N12 | R1, L2 | `test_integrity_services.py::test_the_database_also_keeps_a_rejected_image_out_until_a_new_positive_review`, `test_books.py::test_cover_follows_rejected_file_rule` |
| definitieve export blokkeren bij ernstige open fouten of afgekeurde beoordelingen | exportcontrole van R1; L2: altijd een geldige goedkeuring; issues van mislukte pogingen afgesloten (`resolve_superseded_issues`, A16) | R1, L2, E-ART, E-BOOK | R1 (`integriteit-export`); `test_engine_outputs.py::test_final_needs_confirmation_and_approval`, `test_bookflow.py::test_final_not_blocked_by_issues_of_failed_attempts` |
| geen ongevalideerde of vervalste exportrecords | R1: export alleen binnen een open poging; S0 deel 8 `book_exports_kind_rules` | R1, S0 | `test_schema_production.py::test_every_trigger_hit_with_own_message` |
| geschiedenis beschermen, ook tegen INSERT OR REPLACE | 0003; S0 deel 3-4 voor elke nieuwe tabel | S0 | `test_schema_production.py::test_history_tables_guarded`, de generieke tests van `test_integrity_db.py` |
| projectisolatie in de database | 0003; S0 deel 7 | S0, C2 | `test_schema_production.py::test_every_trigger_hit_with_own_message`, `test_scenarios_intake.py::test_project_isolation_two_lucases` |
| tegengehouden exportpogingen registreren | R1 (pogingen); L2 N6 voor alle soorten | R1, L2 | `test_engine_outputs.py::test_blocked_attempt_recorded` |
| back-up van database en bestanden, herstel controleren | `create_backup`/`verify_backup`/`restore_backup`; C1: ook antwoorden van het grootboek en masters | C1 | `test_backend_files.py::test_backup_restore_includes_ledger_and_master_files` |
| inhoud van een afgerond project ligt vast | 0004 deel 3; S0 deel 9; opmaak opslaan via `require_editable` (N12) | R1, S0, CTX, C2, L2 | `test_artifacts.py::test_locked_project_refuses_save`, `test_references.py::test_locked_project_refuses_references`, `test_books.py::test_layout_save_locked_project_dutch_message` |
| regressietests, geen verlaagde standaarden | volledige suite na elke merge (§9.1) | allen | `python -m pytest` |

### 10.2 §5 Orchestrator

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| jobs en stappen | `production_jobs`, `production_steps`, `step_runs`; `ProductionService`; `Runner` | S0, C1, O1 | `test_production.py::test_step_lifecycle`, `test_orchestrator_runner.py::test_pipeline_order` |
| invoer- en uitvoerversies | `step_runs.inputs`/`outputs`, `artifacts` (versies), `input_fingerprint` | CTX, O1 | `test_context.py::test_fingerprint_independent_of_order`, `test_artifacts.py::test_versions_numbered_per_scope` |
| afhankelijkheden | `pipeline.dependencies`/`dependents` (§6.2) | CTX | `test_pipeline.py::test_dependency_table` |
| statusovergangen | `JOB_TRANSITIONS`, `STEP_TRANSITIONS` + triggers | S0, C1 | `test_production.py::test_job_transitions_table` |
| pogingen en time-outs | gateway (herhalen, één reservemodel), SDK-time-outs, lease ≥ time-out + 120 s | EF, SV2, O1 | `test_gateway.py::test_temporary_retries_then_one_fallback`, `test_services_google.py::test_timeout_outcome_unknown`, `test_orchestrator_runner.py::test_lease_too_short_refused` |
| kosten en budgetten | grootboek, `provider_call_costs`; budget per productie en per project (`provider_calls_within_budget`, `provider_calls_within_project_budget`), plafonds per stap en per vraag (§6.4) | S0, C1, EF | `test_ledger.py::test_budget_refused_writes_no_row`, `::test_step_cap_cumulative_over_scopes`, `::test_attempt_cap_includes_retries_and_fallback`, `::test_second_job_stops_at_project_budget`, `test_scenarios_faults.py::test_budget_exceeded_then_raised` |
| foutregistratie | `step_runs.error_*`, `status_detail`, `provider_calls.error`, `clean_traceback` | O1, EF | `test_orchestrator_runner.py::test_exception_blocks_with_clean_traceback`, `::test_gateway_error_blocks_with_reason` |
| hervatten na een crash | lease, `recover_interrupted`, `complete_run` in één transactie, afscherming (`Database.fenced`), hergebruik per vingerafdruk en per aanroep | C1, O1, EF | `test_production_recovery.py::test_expired_lease_recovery_order`, `::test_crash_in_complete_run_release`, `::test_zombie_writes_refused`, `test_scenarios_faults.py::test_crash_and_resume` |
| verouderde artefacten | `stale` + hervalideren; `mark_stale` als filter | C1, O1 | `test_orchestrator_runner.py::test_revalidation_catches_lab_edit`, `::test_stale_propagation_transitive`, `test_production.py::test_mark_stale_ignores_pending_running_skipped` |
| review en vrijgave | `await_review`, `submit_review`, `release` | E-BOOK, O1, L2 | `test_bookflow.py::test_release_requires_valid_approval` |
| statussen QUEUED … COMPLETED (+ `cancelled`) | `JOB_STATUSES` | S0 | `test_schema_production.py::test_taxonomy_mirrors_checks` |
| duurzaam wachten zonder open AI-sessie | status in de database; de runner stopt; `submit_review` (één transactie) + `run_job` gaan verder | O1 | `test_decisions.py::test_submit_review_is_atomic`, `test_scenarios_review.py::test_review_cycle` |
| geslaagd werk niet opnieuw | `find_run_by_fingerprint` (alleen bij de vingerafdruk van de laatste geslaagde uitvoering), `find_reusable` | CTX, O1, EF | `test_context.py::test_fingerprint_ignores_ids`, `test_orchestrator_runner.py::test_simulated_crash_resume_no_rerun`, `test_gateway.py::test_resume_reuses_succeeded_call` |
| idempotent op inzending + intakeversie; nooit samenvoegen | uniek `(source, external_id, intake_version)` | S0, C2, O1 | `test_intake.py::test_two_external_ids_never_merged`, `test_orchestrator_api.py::test_duplicate_submission_same_job` |
| onzekere uitkomst; geen exactly-once | `unknown_outcome`, `possibly_paid`, de schatting telt | S0, EF | `test_ledger.py::test_cost_view_counts_unknown_outcome`, `test_scenarios_faults.py::test_crash_after_send_no_double_book` |

### 10.3 §6 Intake en personalisatie

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| alle vraaggroepen van V1.1 als versiegebonden contract | `intake_contract@1.1`, `check_intake_shape`, `contract_version` op de inzending | ST, C2 | `test_standards.py::test_shape_accepts_all_profiles` |
| gezin, leeftijd en naam, babyfase, broertje/zusje/onbekend, observaties, gevoelens, interesses, doelen, voorkeuren en uitsluitingen, uiterlijk, onbekend | velden van het contract; `personalization_analysis` (lagen, gezin, route); elk veld een bestemming of een reden (`field_destinations`, §5.8) | ST, E-IN, E-BRIEF | `test_personalization.py::test_pl_rules_from_standard`, `test_storybible.py::test_every_contract_field_mapped_or_explained`, `test_scenarios_full.py::test_ages_and_families` |
| oorspronkelijke input en herkomst per feit | `intake_submissions.payload` + sha256; `facts[].source_text`, `question_key` | S0, C2, E-IN | `test_intake.py::test_same_identity_other_content_refused`, `test_personalization.py::test_fact_provenance` |
| PL-01 … PL-14; experimenteel niet verplicht | `personalization_rules@0.2` (aan, uit, experimenteel); PL-14 met de drie gevallen van spec 01 (§7.5) | E-IN | `test_personalization.py::test_pl_rules_from_standard`, `test_intake_rules.py::test_pl14_wrong_profile_source_refused`, `::test_pl14_latest_levi_correction_used` |
| Story Brief en versiegebonden Story Bible | `story_brief`; Story Bible-versies + snapshot | E-BRIEF | `test_storybrief.py::test_ten_fields_with_sources`, `test_storybible.py::test_snapshot_created` |
| minimale en uitgebreide input | regels werken op wat er is | E-IN, T14 | `test_personalization.py::test_minimal_vs_rich`, `test_scenarios_full.py::test_minimal_vs_rich_personalization` |
| onbekend nooit als feit verzinnen | leeg laten; schrijver krijgt alleen bevestigde feiten | E-IN, E-BRIEF, E-STORY2 | `test_personalization.py::test_unknown_never_invented`, `test_storybible.py::test_unasked_fields_stay_empty`, `test_story.py::test_mock_write_fixed_form_confirmed_facts_only` |
| alleen wezenlijke onduidelijkheid blokkeert; neutrale oplossingen | effecten van IV-01 … IV-17; neutrale vorm bij onbekend geslacht; geen voornaamwoord bij `die`, `by_name` of `other` (O-23) | E-IN, E-BRIEF | `test_intake_rules.py::test_one_question_per_open_point`, `test_personalization.py::test_unknown_sex_neutral`, `test_storybible.py::test_pronouns_empty_for_die_by_name_other`, `test_scenarios_intake.py::test_original_profiles_need_input` |

### 10.4 §7 Story engine

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| concept → manuscript → oordeel → gerichte revisie → herbeoordeling → vastleggen | `CONCEPT_STEP`, `MANUSCRIPT_STEP`, `LOCK_STEP` | E-STORY2, E-STORY1 | `test_story.py::test_editorial_fail_revision_then_pass`, `::test_revision_changes_only_scoped_spreads`, `test_manuscript.py::test_lock_text_equals_reviewed_version` |
| zes criteria + themavervangingstest | `editorial@1.0`, het schema van de beoordelaar (`review_shape_problems`); twijfel over het thema = een vraag aan een mens | E-STORY1, E-STORY2 | `test_editorial.py::test_passes_has_no_total_score`, `::test_decorative_without_criterion3_unusable`, `::test_theme_doubt_blocks_not_locked`, `test_story.py::test_quote_must_be_in_text` |
| leeftijdsprofielen als streefwaarde | `length_profiles@0.1`: buiten bereik = signaal | E-STORY1 | `test_editorial.py::test_length_signal_never_blocks` |
| schrijver en beoordelaar gescheiden; beoordelaar niet op zelfinschatting | eigen instructies; de vraag aan de beoordelaar bevat geen zelfinschatting en geen concept | E-STORY2 | `test_story.py::test_reviewer_sees_no_writer_self_assessment_or_concept` |
| rondes begrensd; alles vastgelegd | `max_manuscript_versions`; elke versie en elk oordeel een document; `qa_results` | E-STORY2 | `test_story.py::test_max_versions_then_editorial_not_passed`, `::test_technical_failure_not_an_attempt` |
| illustratie pas na geslaagde redactie en een vastgelegde versie | `manuscript_lock` eist `passes`; `storyboard` hangt af van de vergrendeling | E-STORY1, CTX | `test_manuscript.py::test_lock_refuses_without_passing_review`, `test_pipeline.py::test_dependency_table` |

### 10.5 §8 Visuele productie

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| scènebriefs met alle velden | `scene_brief` (§5.3), `brief_checks` | E-VIS1 | `test_storyboard.py::test_brief_all_fields`, `::test_point19_checks` |
| consistent, en toch verschillende scènes | `locked_elements`, referenties, camerarotatie, bijna-dubbelen (signaal) | E-VIS1, E-VQA | `test_storyboard.py::test_camera_differs_from_neighbours`, `test_visualqa.py::test_near_duplicate_is_signal_only` |
| één referentiesysteem met rollen | `PROMPT_REFERENCE_ROLES`, `project_references.role`, `brand_masters.role` | S0, C2, E-REF | `test_references.py::test_current_references_order`, `test_reference_engine.py::test_plan_roles_from_entities` |
| herkomst, versie, hash, status, rol | `images` + `project_references` + grootboek | C2, E-REF | `test_reference_engine.py::test_provenance_version_hash_role` |
| automatisch karakter- en wereldreferenties | `references ref:<KEY>` | E-REF | `test_reference_engine.py::test_provisional_after_passing_qa`, `::test_rejected_after_attempts` |
| geslaagd = voorlopige canon; merkmasters nooit autonoom | `provisional`; CHECK's en services: alleen een mens bij masters en `approved` | S0, C2, E-REF | `test_references.py::test_master_lifecycle_human_only`, `test_reference_engine.py::test_engine_never_approves_or_touches_masters` |
| één versiegebonden promptcompiler volgens Master V1.1 | `promptcompiler` + `prompt_template@1.1` (sha256) | E-VIS1 | `test_promptcompiler.py::test_template_sha_matches_spec` |
| dezelfde compiler in Lab en engine | `compile_for_scene` in `lab/views/prompts.py` | E-VIS1, LAB | `test_promptcompiler.py::test_lab_and_engine_same_compiler` |
| geen open plaatshouders | `PromptCompileError` | E-VIS1 | `test_promptcompiler.py::test_no_open_placeholder` |
| manifest: referenties, modelinstellingen, configuratie- en manuscriptversie | `prompt_manifest` (§5.4: template, spread met sha256, vakken, referenties, model, uitsnede, correcties; herkomst in `sources`) | E-VIS1 | `test_promptcompiler.py::test_manifest_contents`, `::test_manifest_has_no_ids_or_attempt` |
| spreads en een eigen kaft | `scene_art scene:*` en `cover`, `cover_prompt@0.1` | E-ART, E-VIS1 | `test_illustration.py::test_cover_proposed_not_chosen` |
| artwork-only; het beeldmodel zet geen tekst | `ImageRequest` zonder verhaaltekst als beeldtekst; LETTERS-01; tekst altijd als eigen laag | E-VIS1, E-ART, E-VQA | `test_illustration.py::test_artwork_only_request`, `test_promptcompiler.py::test_full_art_with_text_refused` |
| configureerbare Nano Banana-adapter + voorspelbare mock | `GoogleImageProvider`, `MockImageProvider` + schilder | SV2, SV1 | `test_services_google.py::test_image_config_and_inline_references`, `test_services_painter.py::test_sizes_4k_2k` |
| interface, authenticatie, aanvraag, beeldverwerking, fouten, responsvalidatie zonder credentials | adapters met nep-transport; weigeren te starten zonder sleutel | SV2 | `test_services_google.py::test_refuses_to_start`, `test_services_classify.py::test_status_table` |
| werkelijke beeldverhouding, resolutie en tekstzone meten | `deterministic_checks` op de bytes, de tekstzone na de uitsnede (O-24) | E-VQA | `test_visualqa.py::test_aspect_and_resolution_measured`, `::test_busy_text_zone_detected`, `::test_text_zone_measured_after_crop` |

### 10.6 §9 Visuele QA op meerdere niveaus

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| VS01-10, CV01-12, QA-NEW01-06 | `visual_checks@1.1`, `cover_checks@0.1` | E-VQA | `test_visualqa.py::test_every_rule_in_standard` |
| deterministisch tegenover modeloordeel | `basis` per uitkomst; `deterministic_checks` en `vision_checks` gescheiden | E-VQA | `test_visualqa.py::test_every_rule_in_standard`, `::test_not_executable_kept_with_reason` |
| individuele illustratie (negen aspecten) | `image_qa` + deterministische controles in `scene_art`; details via uitsneden (`detail_tiles`, spec 04 §3.5) | E-VQA, E-ART, SV2 | `test_illustration.py::test_failed_attempt_requests_correction`, `test_visualqa.py::test_detail_checks_get_tiles`, `test_services_claude.py::test_vision_images_downscaled` |
| vergelijkend: stijlmaster, personages, eerdere en latere scènes, terugkerende plekken en voorwerpen; stijlverschuiving, bijna-identiek, bedoeld of fout | `comparative_qa` (groepen van vier, overlap één; `intended_changes` uit de briefs); terugsturen via `prompt_compile` | E-ART, E-VQA | `test_illustration.py::test_comparative_groups_of_four_overlap_one`, `::test_compare_send_back_stales_prompt_compile_only`, `test_visualqa.py::test_near_duplicate_is_signal_only` |
| integraal: beelden, kaft en manuscript samen; overlappende groepen + samenvatting | `integral_check` in `book_assemble` | E-BOOK | `test_bookreview.py::test_integral_check_contents` |
| automatische revisie in zes stappen | `correction_for` (met vak), `corrections_for`, twee stappen per poging, `regression`, grenzen | E-ART, E-VIS1 | `test_autorevise.py::test_correction_only_from_findings`, `::test_regression_vs10`, `test_illustration.py::test_attempt_limit_blocks`, `test_promptcompiler.py::test_corrections_for_three_sources` |
| geen compensatie door een totaalscore | geen kolom, geen functie; `choose` en `passes` kijken alleen naar blokkerend | S0, E-ART, E-STORY1, E-VQA, C2 | `test_autorevise.py::test_choose_without_total_score`, `test_qa.py::test_no_total_score_api`, `test_visualqa.py::test_blocking_never_compensated` |
| false positives en negatives registreren | `qa_labels`; `decide(accept_findings)` (een mens) | C2, O1, LAB | `test_qa.py::test_labels_and_regression_examples`, `test_decisions.py::test_accept_findings_labels_issues_review` |
| regressieset met positieve en negatieve voorbeelden | vaste set + `regression_examples` | E-VQA | `test_visualqa_regression.py::test_positive_examples_pass`, `::test_negative_examples_fail`, `::test_regression_set_from_labels` |
| bewezen QA tegenover onbewezen trefzekerheid | bewijslabels (§0.3) in status, rapporten en schermen; drempels als `HYPOTHESE` | S0, O1, LAB, E-VQA | `test_orchestrator_api.py::test_job_status_evidence`, `test_ui_production.py::test_mock_label_visible`, `test_visualqa.py::test_thresholds_marked_hypothesis` |

### 10.7 §10 Deterministische opmaak

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| klassieke serif, chocoladebruin, links, ivoorzone, marges en regelafstand, vaste lettergrootte, geïntegreerde illustratie, vouw en snijzone | Master-spread en typografie als opmaakgegevens | L1 | `test_engine_master_layout.py::test_master_layout_has_the_typography_of_the_master`, `::test_left_aligned_text_keeps_every_word_and_uses_no_extra_lines`, `::test_master_spread_is_one_artwork_across_both_pages`, `::test_master_text_stands_in_the_text_zone_without_a_panel` |
| afzonderlijk ontworpen kaft; geen terugval op een binnenillustratie | kaftbeeld uit de opmaak, anders blokkerend (N3); een afgekeurd bestand niet als kaft (N12) | L2 | `test_engine_outputs.py::test_no_cover_fallback_placeholder`, `test_books.py::test_cover_follows_rejected_file_rule` |
| exacte manuscripttekst | `check_exact_text` + de keten van §5.2 | L2, E-STORY1, E-BOOK | `test_engine_outputs.py::test_exact_text_detects_changed_character`, `test_scenarios_full.py::test_exact_transcription_manuscript_to_pdf` |
| review-PDF, vrijgegeven boek, drukklaar bestand | `EXPORT_KINDS` + `book_exports_kind_rules` + `export_output` | S0, L2, E-BOOK | `test_engine_outputs.py::test_review_without_confirmed_dimensions`, `::test_released_needs_valid_approval`, `::test_final_needs_confirmation_and_approval` |
| beoordelen zonder eerst drukmaten te bevestigen | `review` zonder bevestigde maten; de fingerprint negeert de bevestiging (N2) | L2 | `test_engine_outputs.py::test_review_without_confirmed_dimensions`, `::test_fingerprint_ignores_confirmation` |

### 10.8 §11 Human review in het Lab

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| bestaande schermen waar het kan | Beoordelen, Fouten, Boek blijven; nieuw alleen het overzicht en de beheerschermen | LAB | rooktests in `test_ui.py` |
| één productieoverzicht met intake, status, manuscript, boek, beelden en kaft, bevindingen, revisies, kosten en tijd | `lab/views/production.py` | LAB | `test_ui_production.py::test_overview_sections` |
| goedkeuren en gericht afkeuren | `submit_review` met `feedback[]` per doel | O1, LAB | `test_ui_production.py::test_approve_and_targeted_reject` |
| feedback structureren, opnieuw uitvoeren, ongeldig maken, gericht herzien, QA herhalen, opnieuw samenstellen, terug naar wachten | `feedback` → `revision_plan` → `stale` → de keten; `invalidation_scope` (§5.9) | E-FB, E-VIS1, O1 | `test_feedback.py::test_minimal_stale_set`, `::test_every_item_classified`, `test_storyboard.py::test_wording_change_copies_all_briefs`, `test_scenarios_review.py::test_review_cycle`, `::test_text_change_on_spread_2_keeps_other_images` |
| tekstwijziging niet als losse beeldcorrectie | route `text` → `manuscript`; een andere persoon of handeling → `brief_change` | E-FB | `test_feedback.py::test_text_comment_goes_through_manuscript`, `::test_scene_comment_swapping_character_changes_brief`, `test_scenarios_review.py::test_invalidation_text_vs_image` |
| goedkeuring alleen voor de exacte versie; wijziging vraagt herbeoordeling | fingerprint, `valid_approval`, controle in `release` (andere fingerprint → opnieuw samenstellen en beoordelen, §5.7), triggers | L2, E-BOOK, S0 | `test_book_reviews.py::test_valid_approval_only_latest_exact`, `test_bookflow.py::test_change_after_approval_needs_new_review` |

### 10.9 §12-13 Systeemverbetering en integratiecontract

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| boekfeedback tegenover systeemfeedback | klasse `book` of `system` in `feedback_analysis` | E-FB | `test_feedback.py::test_system_comment_is_candidate_not_change` |
| systeemfeedback → kandidaatverbetering | `ImprovementService.propose` | E-FB | `test_improvements.py::test_propose_idempotent` |
| niets wijzigt automatisch prompts, regels, masters of standaarden | kandidaat zonder effect; standaarden onveranderlijke bestanden; masters alleen een mens | E-FB, ST, C2 | `test_improvements.py::test_engine_cannot_decide`, `test_standards.py::test_own_files_pinned` |
| versies, regressietests, expliciete vrijgave | nieuwe standaardversie via commit met tests; vrijgeven met `test_evidence` door een mens | ST, E-FB, S0 | `test_improvements.py::test_release_needs_human_and_evidence` |
| stabiele ingang voor bevestigde inzendingen (Lab, later webshop) | `api.submit_questionnaire` (`source` `lab` \| `webshop` \| `test`) | O1 | `test_orchestrator_api.py::test_submit_creates_project_and_job`, `::test_resubmit_creates_missing_job` |
| interfaces voor intake, status, review, revisie, output | `api` (§4.10) en de CLI | O1, T14 | `test_orchestrator_api.py::test_decide_and_review_go_through_decisions`, `test_decisions.py::test_each_kind_allowed_states`, `test_orchestrator_cli.py::test_submit_run_status_review_outputs` |
| getest zonder live webshop | profielen, CLI en demo | T14 | `test_demo_production.py::test_demo_runs_to_awaiting_review` |
| geen bestellingen, deployments, betalingen, drukorders | zulke adapters bestaan niet; `no_network` in de tests; betaalde aanroepen alleen met `KINDERBOEK_PAID_CALLS=1` | SV1, SV2 | `test_services_settings.py::test_no_network_blocks_sockets`, `::test_paid_calls_only_exact_1` |

### 10.10 §14-15 Teststrategie en Definition of Done

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| eerst volledig werkend met mocks; mock altijd herkenbaar | `is_mock`, `basis`, opschriften, "Gesimuleerd" | SV1, L2, LAB | `test_engine_outputs.py::test_final_refuses_mock_generator`, `test_ui_production.py::test_mock_label_visible` |
| zes fictieve profielen | `profiles/` | ST | `test_profiles.py::test_six_profiles_two_variants` |
| de achttien situaties | §9.6 | T14 | elke test van §9.6 |
| bevestigde intakes voor de keten; oorspronkelijke als blokkadetests | twee varianten per profiel | ST, T14 | `test_scenarios_intake.py::test_original_profiles_need_input` |
| bestaande tests draaien; stresstests analyseren | suite na elke merge; analyse vóór S0 | lead | `python -m pytest` |
| reproduceerbare demo | `python -m kinderboek.demo_production` | T14 | `test_demo_production.py::test_demo_runs_to_awaiting_review` |
| een geldige vragenlijst start direct een productie | `submit_questionnaire` | O1 | `test_orchestrator_api.py::test_submit_creates_project_and_job` |
| alle stappen automatisch, via de bestaande backend | runner + pijplijn; engine zonder SQL | O1, CTX | `test_scenarios_full.py::test_full_book_from_one_submission`, `test_layers.py::test_import_rules` |
| manuscript, storyboard, referentiebibliotheek, kaft, illustraties, review-PDF | de documenten en tabellen van §5.1 | alle stappakketten | `test_scenarios_full.py::test_full_book_from_one_submission` |
| eindigt in AWAITING_HUMAN_REVIEW | `AWAIT_STEP` | E-BOOK | `test_demo_production.py::test_demo_runs_to_awaiting_review` |
| fouten gecontroleerd afgehandeld | `GatewayError` → `blocked` met reden | EF, O1 | `test_scenarios_faults.py::test_repeated_provider_errors` |
| feedback start automatische revisie | §5.9 | E-FB | `test_scenarios_review.py::test_review_cycle` |
| hervatbaar en versiegebonden | §6.5, `artifacts`, `step_runs` | C1, O1 | `test_scenarios_faults.py::test_crash_and_resume` |
| echte adapters getest met gesimuleerde externe antwoorden | echte SDK's met nep-transport | SV2 | `test_services_claude.py::test_request_shape`, `test_services_google.py::test_image_config_and_inline_references` |
| UI toont status en review | §4.11; de productie draait buiten Streamlit (`start_background_run`) | LAB | `test_ui_production.py::test_overview_sections`, `::test_background_run_started_not_inline` |
| alles gedocumenteerd | README, CLAUDE.md, architectuur, matrix | DOC | `test_docs.py::test_every_requirement_has_a_test` |
| geen betaalde aanroep zonder goedgekeurd budget | schakelaar + goedkeurder + budget van de productie en van het project (gateway en triggers) | S0, C1, EF | `test_ledger.py::test_paid_needs_latest_config_with_approver`, `::test_second_job_stops_at_project_budget`, `test_schema_production.py::test_project_budget_guard` |
| geen claim van kwaliteit, kosten of drukgeschiktheid | `unproven_quality`; §13; voorlopige standaarden alleen met opschrift en nooit drukklaar (N11, D25) | S0, L2, DOC | `test_engine_outputs.py::test_notices_on_every_page_and_block_final`, `test_docs.py::test_every_requirement_has_a_test` (de matrix noemt de grens) |

### 10.11 Randvoorwaarden van de eigenaar

| Eis | Mechanisme | Pakket | Test |
|---|---|---|---|
| reservemodel alleen bij technische storing, nooit na weigering, veiligheid of privacy | gateway + `provider_calls_fallback_only_technical`, `provider_calls_never_resend_rejected` | S0, EF | `test_gateway.py::test_no_fallback_after_refusal_or_permanent` |
| elke modelwissel met aanleiding en gebruikte versie | `fallback_reason`, `served_model`, event `ledger.model_switched`, `ModelSwitch` (ook een ander model in een nieuwe instellingenversie) | EF, C1 | `test_ledger.py::test_model_switches_include_config_changes`, `test_gateway.py::test_served_model_differs_event` |
| onafhankelijke controle vóór integratie | de bouwer commit niet zelf; een andere agent controleert en commit op de tak, pas daarna merget de lead (§9.1) | lead | — (werkwijze) |
| samenhang tussen modules en de hele keten | `test_interfaces.py`, `test_layers.py`, mockproductie aan het einde van elke ronde (§9.5) | CTX, lead | `test_interfaces.py::test_signatures_match_design` |
| werkend, gesimuleerd en onbewezen onderscheiden | bewijslabels; `evidence_note` bij een menselijk besluit | S0, O1, LAB, DOC | `test_orchestrator_api.py::test_job_status_evidence`, `test_ui_production.py::test_evidence_note_shown_for_human` |
| eerst al het zelfstandige werk afronden, dan pas de eigenaar om input vragen | elke open beslissing heeft een omkeerbare standaard die gebouwd wordt (§12); geen pakket wacht op de eigenaar | lead | — (werkwijze) |
| geen tussenliggende ontwerpvoorstellen ter goedkeuring | dit document is de bouwtekening; afwijkingen staan in §15, open punten in §12, zonder goedkeuringsstap tussen de rondes | lead | — (werkwijze) |

## 11. Risico's

| # | Risico | Gevolg | Maatregel | Wie |
|---|---|---|---|---|
| R1 | De export-eenheid van ronde 1 kiest andere namen of vormen dan A10-A13 | deel 8 van S0 past niet | S0 begint pas na ronde 1 (A1) en neemt de echte namen over; alleen deel 8 verandert; §16 herhalen | S0, lead |
| R2 | L1 (gebaseerd op `76cca7b`) botst bij de merge met ronde 1 in `taxonomy.py`, `models.py`, `books.py`, `lab/views/book.py` | vertraging vóór S0 | L1 merget vóór S0; de lead lost botsingen op en draait de suite en het voorbeeldboek | lead |
| R3 | De stresstestanalyse voegt een migratie of trigger toe | nummer en kopregel van S0 schuiven | `NNNN` pas bij het bouwen; S0 leest de laatste migratie die `id_watermarks_no_insert` aanmaakte (A4) | S0 |
| R4 | Een pakket groeit boven ≈ 1800 regels (O1 ≈ 2150; EF en E-VIS1 ≈ 1900; SV1, SV2, E-IN, T14 ≈ 1850) | de controle wordt oppervlakkig | O1 wordt in twee delen gecontroleerd (runner; ingangen en besluiten): een eigen pakket voor de besluiten zou ronde 5 boven de zes pakketten brengen (D1); de controleur toetst de omvang; wat niet past wordt een nieuw pakket in de volgende ronde, nooit werk in de bestanden van een ander | lead |
| R5 | Scenario's zijn traag: elke beeldpoging is een PNG van miljoenen pixels | suite van vele minuten | scenario's op 2K (2720 × 1530), de demo op 4K; de schilder gebruikt vlakken en verlopen (comprimeert goed) | T14, SV1 |
| R6 | Mockheuristieken (IV-11, IV-14, het oordeel van de redactie) worden voor kwaliteit aangezien | verkeerde zekerheid | label `simulated` overal; §8.4 en §13; DOC noemt de grens | allen, DOC |
| R7 | Geen exactly-once: een crash na het versturen kan dubbel kosten | onverwachte kosten | elke mogelijk betaalde poging staat in het grootboek en telt mee; budget vóór elke aanroep | EF |
| R8 | Google-prijzen zijn niet bevestigd (spec 04) | budget klopt niet | zonder `verified` prijs blokkeert live (`PriceUnknown`) tot een mens `max_price_micros` zet; het budget is dan een bovengrens | EF, ST |
| R9 | De SDK's (`anthropic`, `google-genai`, `httpx2`, `pydantic`) installeren niet of veranderen | SV2 kan niet bouwen | SV2 in de laatste bouwronde (7); adapters lui geladen; de rest werkt zonder; versies vastgelegd in `pyproject.toml` | SV2 |
| R10 | SQLite-sloten: Lab en runner schrijven tegelijk | "database is locked" | geen transactie over een aanroep; `BEGIN IMMEDIATE` met 30 s; korte transacties per service-methode; de runner draait als eigen proces (`start_background_run`), niet in Streamlit | C1, O1, LAB |
| R11 | Signaturen binnen één ronde lopen uiteen | integratiefouten | `test_interfaces.py` (CTX) vergelijkt met §4; controle aan het einde van elke ronde (§9.5) | CTX, lead |
| R12 | Een mens wijzigt in het Lab iets wat de engine gebruikt (tekst, gekozen beeld) | stille afwijking | hervalideren (§6.1 punt 4); tekst: `verify_lock` blokkeert; beeld: `book_assemble` blokkeert als een gebruikt beeld niet `selected` is; de route is een opmerking bij de beoordeling | O1, E-BOOK |
| R13 | De database dwingt bij `final` de goedkeuring pas af na de eerste beoordeling | omzeilen met losse SQL bij een nooit beoordeeld project | Python dwingt het voor elk project af (L2); bewuste keuze voor bestaande projecten (§15, D18) | L2 |
| R14 | `awaiting_human_review` controleert in de database alleen op tijd (een review-PDF na het begin van de productie) | een te oude review-PDF | O1 en E-BOOK eisen de fingerprint van het reviewpakket; `submit_review` weigert een andere | O1, E-BOOK |
| R15 | Het slot op een afgerond project (0004, deel 9) blokkeert late schrijfacties | een referentie goedkeuren na de vrijgave kan niet | eerst heropenen (mens, met reden); de engine rondt de productie af vóór het project | E-BOOK, O1 |
| R16 | Een standaardbestand verandert na publicatie | productie leest andere regels dan vastgelegd | sha256 per bestand in de test van het eigenaarpakket; `load_set` weigert een andere sha256 (`blocked` `internal_error`, §7.3) | ST, alle standaardeigenaren |
| R17 | `ENGINE_VERSION` omhoog maakt goedkeuringen ongeldig | herbeoordeling nodig | bedoeld: de fingerprint bevat de engine; de reden staat in het reviewpakket | L2, E-BOOK |
| R18 | Een runner met een verlopen lease leeft nog en schrijft door | dubbele of verouderde documenten | `Database.fenced` controleert in elke transactie uitvoering en eigenaar; de triggers `artifacts_inside_running_run` en `qa_results_inside_running_run`; de gateway verlengt de lease in een hulpthread (§6.6) | C1, S0, EF |
| R19 | Het storyboardmodel kiest bij dezelfde vraag andere woorden | elke brief anders, alle beelden opnieuw (kosten) | alleen de spreads die `invalidation_scope` aanwijst worden opnieuw gevraagd, de rest byte voor byte overgenomen; de vingerafdruk zonder ids; scenario met een niet-deterministische responder (§9.6) | E-VIS1, T14 |
| R20 | Kosten lopen op over meerdere producties van één project (nieuwe intakeversie, opnieuw insturen) | een budget per productie houdt het niet tegen | budget per project (`project_budgets`, trigger `provider_calls_within_project_budget`, §6.4) | S0, C1, EF |
| R21 | Voorlopige standaarden worden voor goedgekeurd aangezien | een boek met onbewezen regels gaat naar de drukker | opschrift op elke pagina en in het reviewpakket (N11); `final` geweigerd (O-25) | L2, E-BOOK, LAB |
| R22 | Ronde 1 laat in `core/books.py` de slotregel bij het opslaan van de opmaak en de regel voor afgekeurde bestanden bij de kaft open (A23) | een technische melding; een afgekeurd plaatje als kaft | N12 voor L2, tenzij ronde 1 het al deed | L2 |

## 12. Open beslissingen (met omkeerbare standaard)

Elke standaard hieronder is gebouwd zoals beschreven; omkeren kost geen migratie, tenzij vermeld.

| # | Beslissing | Standaard in dit ontwerp | Omkeren |
|---|---|---|---|
| O-1 | Budget van een live productie | 0, en geen projectbudget: live blokkeert vóór de eerste betaalde aanroep, tot `decide(set_project_budget)`, `decide(raise_budget)` en `decide(approve_paid_calls)`; plafonds per stap en per vraag leeg (alleen de budgetten gelden) | per productie een nieuwe instellingenversie; per project een nieuwe `project_budgets`-versie |
| O-2 | Projectreferenties na de vrijgave | blijven `provisional`; alleen een mens maakt ze `approved` (vóór het afronden, of na heropenen) | een latere stap die bij goedkeuring promoveert (Python) |
| O-3 | Grenzen | `max_image_attempts` 3, `max_manuscript_versions` 3, `failed_output_attempts` 3, `max_comparative_rounds` 2, `temporary_retries` google 2 / anthropic 0 (SDK 2) / mock 2 | `JobConfig` per productie |
| O-4 | Aantal pagina's | `config.book.page_target = 24`; onder het minimum van de drukker blokkeert alleen `final` | `JobConfig` |
| O-5 (zie §17.6) | Modellen per rol | writer, editor, storyboard, vision: `anthropic` `claude-opus-5-5`; illustrator: `google` `gemini-nano-banana-3` (spec 04; ingang `generate_content` UNVERIFIED) | `config.roles` |
| O-6 | Reservemodel | leeg voor elke rol: na herhalingen `provider_unavailable` | `roles.<rol>.fallback_*` |
| O-7 | Kaftkeuze | de engine stelt de eerste geslaagde kandidaat voor en gebruikt die in de review-PDF; een mens kiest (`choose_cover` of feedback `cover`); goedkeuren = die kaft aanvaarden | regel in E-BOOK |
| O-8 | Standaarden | alle `provisional`; live alleen met `decide(accept_provisional_standards)` per productie | een mens publiceert `approved`-versies (nieuwe bestanden) |
| O-9 | `.env` | eigen minimale lezer in `services/settings.py`; de echte omgeving gaat voor | later `python-dotenv` |
| O-10 | Automatische beoordeling in `reviews` | `approved`/`rejected` met `reviewer = engine:<runner>`; nooit `approved` op een `rejected` beeld | regel in `QAService` |
| O-11 | Zwakste basis voor documenten | §2.3 | alleen weergave |
| O-12 | Prijs niet bevestigd | `max_price_micros = None`: live blokkeert (`PriceUnknown`) tot een mens een bovengrens zet | `config.roles` |
| O-13 | SDK's in `pyproject.toml` | gewone afhankelijkheden (SV2), marker `live`, standaard `-m "not live"` | naar `optional-dependencies` |
| O-14 | Wat `release` maakt | altijd `released`; `final` alleen als het mag (live, bevestigde maten, geen mock, goedgekeurd) | regel in E-BOOK |
| O-15 | Beeldpogingen | twee stappen per poging (`prompt_compile` stelt elke poging samen, §6.2) | intern (E-ART, E-VIS1) |
| O-16 | Eerdere spreads | als `PREVIOUS_SPREAD` in de prompt, niet in de vingerafdruk: geen cascade; samenhang via `comparative_qa` | eerdere beelden als invoer opnemen |
| O-17 | Lease | 900 s, verlengd vóór elke stap en elke aanroep | `Runner(lease_seconds=…)` |
| O-18 | Prompts van de engine | blijven `experimental` (D20) | een mens keurt een versie goed in het Lab |
| O-19 | Slot op een afgerond project voor nieuwe tabellen | alleen `artifacts` en `project_references` (deel 9) | nieuwe migratie (trigger erbij of eraf) |
| O-20 | Scenario's | 2K; de demo 4K | `config.roles.illustrator.image_size` |
| O-21 | Profielen | zes bestanden met `original` + `confirmed_additions`; de aanvullingen zijn testaannames, niet uit Notion | bestanden aanpassen (eigen versie per wijziging) |
| O-22 | Beeld houden als alleen de tekst van een spread verandert | `keep_image_on_slot_change = ("P01",)`: alleen een nieuwe titel laat het beeld staan; een nieuwe spreadtekst (P11) geeft een nieuw beeld van die spread (spec 03 §5.4, B07; D26) | `P11` in de lijst: het beeld blijft als de tekstzone met de nieuwe tekst slaagt (spec 02 §2.6 rij 1) |
| O-23 | Voornaamwoorden bij `die`, `by_name`, `other` | leeg: de schrijver gebruikt de naam; een code-check meldt een voornaamwoord (spec 01 GAP-31) | een vaste vorm per keuze in een nieuwe versie van `story_brief` |
| O-24 (vervallen: 2:1, §17.6) | Beeldverhouding van de illustraties | 16:9 op 4K, bij het plaatsen tot 2:1 bijgesneden (302 px, gelijk boven en onder); tekstzone gemeten na de uitsnede; in P12 de zin over de randen (spec 03 §10.8) | `roles.illustrator.aspect_ratio` op 2:1 als het model dat aantoonbaar levert; de uitsnede vervalt dan |
| O-25 | Voorlopige standaarden in live | alleen per productie na `decide(accept_provisional_standards)`; opschrift op elke pagina; geen `final` zolang het nieuwste `released` boek meldingen heeft (N11, D25) | een mens publiceert `approved`-versies; dan geen opschrift en geen weigering |
| O-26 (het gezinsportret wacht wél op een mens, §17.5) | Menselijke goedkeuring van het storyboard (spec 03 punt 19, pilot) | uit: na de code-controles gaat het storyboard direct door | een stap na `storyboard` die `waiting_input` eindigt tot `decide(resolve_open_decision)`; geen migratie |

## 13. Wat zonder echte providers, sleutels of masters niet te bewijzen is

| Onderwerp | Waarom niet | Wat ervoor nodig is |
|---|---|---|
| literaire en artistieke kwaliteit (manuscript, illustraties, kaft) | mock schrijft uit een zinnenbank en schildert vlakken | echte aanroepen, acceptatieboeken, het oordeel van de eigenaar |
| trefzekerheid van de visuele QA en de redactie (fout-positief, fout-negatief) | het mockoordeel leest een veld uit het beeld | echte beelden met menselijke labels (`qa_labels`) |
| IV-11 en IV-14 met een model | mock gebruikt woordenlijsten | echte aanroepen op de profielen |
| echte kosten per boek | prijzen van Google niet bevestigd; aantallen pogingen onbekend | betaalde proefproductie met goedgekeurd budget |
| gedrag van de echte providers (weigeringen, gediend model, limieten, duur, 4K-formaat, JPEG of PNG) | alleen nep-transport | sleutels, `KINDERBOEK_PAID_CALLS=1`, budget |
| samenhang met de echte merkmasters VIS-S01 en VIS-L01 | de originele bestanden zijn er niet | de masters, geïmporteerd en vrijgegeven door een mens |
| drukgeschiktheid (kleur, ICC, maten) | geen proefdruk; maten uit de portal moeten worden bevestigd | bevestigde maten (mens) en een proefdruk |
| looptijd van een echte productie tegen de lease | time-outs alleen gesimuleerd | echte aanroepen |
| exactly-once | de providers bieden geen idempotentiesleutel of statusopvraag (spec 04) | niet te leveren; het ontwerp belooft het niet |
| selectief opnieuw tekenen met een echt storyboardmodel | bewezen is alleen het deel in code: welke spreads opnieuw gevraagd worden en dat de rest byte voor byte wordt overgenomen; of een echt model de gevraagde spreads in stijl en samenhang goed herschrijft, niet | echte aanroepen op de scenario's van §9.6 |
| details in het verkleinde beeld (≤ 2576 px, spec 04 §3.5) | de uitsneden (`detail_tiles`) zijn code; of het model daarmee kleine fouten (handen, letters) betrouwbaar ziet, niet | echte beelden met menselijke labels |

Nodig van de eigenaar, pas na alle werk zonder die middelen: sleutels in `.env`, een goedgekeurd budget, de
originele masters, bevestigde drukmaten, en de beoordeling van de acceptatieboeken.

## 14. Aannames over ronde 1

Elke aanname is na te lopen in de code; "gezien" = op 19-12 gelezen in commit `514ce39` (ronde 1, eenheid
`integriteit-services`, 14:17 UTC) of, bij L1, in de werkboom `wt/opmaak-typografie` (commit `98e44e2`).

| # | Aanname | Na te lopen in | Stand |
|---|---|---|---|
| A1 | S0 begint pas als ronde 1 (beide eenheden), de stresstestanalyse en L1 gemerged zijn | `git log` van de hoofdtak; `tests/test_integrity_export.py` en `tests/test_engine_master_layout.py` bestaan | werkwijze; stand 19-12 14:47 UTC: `integriteit-services` gemerged (`514ce39`); `integriteit-export`, de stresstestanalyse en L1 nog niet; 15:01 UTC: `integriteit-export` bezig (`0005_export_attempts.sql` ongecommit in de werkboom) |
| A2 | Het eerste vrije migratienummer is ≥ 0005 (verwacht 0006 na de export-eenheid) | `ls src/kinderboek/core/migrations/` | gezien: 0004 gecommit (`514ce39`, sha256 `c32c22b3…`); 15:01 UTC: de export-eenheid schrijft `0005_export_attempts.sql` (nog niet gecommit), dus naar verwachting 0006 |
| A3 | `Database.migrate` draait alle openstaande migraties samen in één `BEGIN IMMEDIATE`, statement voor statement via `split_sql`; had de database al toegepaste migraties, dan maakt hij eerst een kopie (`*.voor-migratie-NNNN.db`, NNNN = de eerste openstaande) | `core/db.py` (`migrate`) | gezien |
| A4 | De kopregel van 0003 voor nieuwe geschiedenistabellen geldt nog: `id_watermarks_no_insert` weghalen, rijen in `id_watermarks`, trigger letterlijk opnieuw | de laatste migratie die `id_watermarks_no_insert` aanmaakt | gezien in 0003; 0004 raakt hem niet; de ongecommitte 0005 van de export-eenheid volgt dezelfde regel (zelfde tekst) |
| A5 | `_shared.edit_lock(project) -> str` en `_shared.require_editable(conn, project_id)`; op slot = afgerond of gearchiveerd | `core/_shared.py` | gezien |
| A6 | `ProjectService.update(project_id, *, title, description, status, actor)` en `reopen(project_id, reason, *, actor)`; overgangen draft → in_production → in_review → completed of in_production; completed → in_production alleen via heropenen | `core/projects.py`, `taxonomy.PROJECT_STATUS_TRANSITIONS`, `PROJECT_REOPEN` | gezien |
| A7 | Triggers `images_rejected_needs_new_review` (een afgekeurd beeld komt pas terug na een nieuwere `approved`-beoordeling: een event `review.added` met `subject_type = 'review'` ná het event van de afkeuring), `images_rejected_file_not_selected` en `images_rejected_file_not_reused` (hetzelfde bestand niet via een ander beeld als `selected` of als referentie); in Python `images._review_problem` en `images.rejected_file_problem(conn, project_id, sha256, *, image_id, use)`. Gevolg: `reviews.insert_review` (C2) schrijft dat event; `accept_findings` (O1) gaat via die bouwsteen. `import_generated` weigert precies hetzelfde bestand voor dezelfde scène ("Dit bestand staat al in dit project als afbeelding #N"), behalve als herstel van een beschadigd bestand; E-ART: §6.2 | 0004; `core/images.py`, `core/reviews.py::add_review` | gezien |
| A8 | Promptversies: experimental → approved \| rejected, approved → superseded; `add_version` weigert een versie die gelijk is aan de nieuwste (`ValidationError`) | 0004 deel 1; `core/prompts.py::add_version` | gezien |
| A9 | `FIELD_TYPES` met expliciete typen; `CHILD_AGE_MIN = 1`, `CHILD_AGE_MAX = 12`, hele jaren | `core/taxonomy.py` | gezien |
| A10 | De export-eenheid maakt een alleen-toevoegen tabel met exportpogingen (soort, status open/completed/blocked, redenen) en geeft `book_exports` een `kind` (`'final'`) en een verwijzing naar de poging | migratie van `integriteit-export`; haar opdracht (P_EXPORT: `begin_export(project_id, actor, kind)`, soort `'final'`) | opdracht gelezen; stand-in: `book_export_attempts` (§16). Werkboom 15:01 UTC, nog niet gecommit (kan veranderen): tabel `export_attempts` (`kind`, `status` open/completed/blocked/failed, `reasons` als JSON-lijst, `export_id`, `created_by`, `closed_at`), `book_exports.kind` (standaard `'final'`) en `attempt_id` |
| A11 | De soort heeft geen CHECK die alleen `'final'` toelaat; een trigger die dat doet, haalt deel 8 eerst weg | idem | aanname. Werkboom 15:01 UTC: geen CHECK; trigger `export_attempts_known_kind` laat alleen `'final'` toe. Deel 8 haalt hem dan weg (`DROP TRIGGER`) en maakt hem opnieuw met `'final'`, `'review'`, `'released'`; zo aangepast laat bijlage A zich toepassen op 0001-0004 plus die 0005 (§16 punt 4) |
| A12 | Een open poging die nooit afloopt blijft als geschiedenis; een nieuwe poging kan altijd (is er een regel "één open poging per project", dan sluit E-BOOK de oude eerst met `block_export`) | idem; `core/books.py` | aanname; werkboom 15:01 UTC: zo (geen regel "één open poging") |
| A13 | `BookService.begin_export(project_id, actor, kind)`, `complete_export(attempt, interior_pdf, cover_pdf, manifest, check_report)`, `block_export(attempt, reasons)`; een trigger weigert een export zonder open poging van hetzelfde project | `core/books.py` na ronde 1 | opdracht gelezen. Werkboom 15:01 UTC: trigger `book_exports_needs_attempt` (na het invoegen): open poging van hetzelfde project, dezelfde soort en dezelfde maker (`created_by`), bij `'final'` de nieuwste bevestigde maten met naam; hij sluit de poging zelf af. De Python-kant nog niet gezien |
| A14 | `engine.export_final(backend, project_id, *, note="", actor="")` blijft zo heten | `engine/book.py` | opdracht: "keep its public signature stable if possible" |
| A15 | `ImageService.import_reference(project_id, data, filename="", *, title, notes, entity_ids, prompt_version_id, generator, generation_settings, actor)` en `import_generated(project_id, data, filename="", *, scene_id, prompt_version_id, generator, generation_settings, title, notes, status="candidate", actor)`; `generation_settings` plat tekst → tekst | `core/images.py`, `_shared.clean_settings` | gezien |
| A16 | De exportcontrole van ronde 1 blokkeert `final` bij een open ernstige fout (`issues.severity = 'high'`) en bij een afgekeurd gekozen beeld; automatische issues tellen gewoon mee. Welke issues meetellen (alleen van beelden in het boek of van het hele project) kiest ronde 1; het ontwerp werkt met beide, omdat E-ART de issues van mislukte pogingen afsluit (`resolve_superseded_issues`) en een mens via `accept_findings` een issue `wont_fix` of `withdrawn` maakt | `engine/checks.py` na ronde 1 | opdracht gelezen (welke ernst blokkeert, kiest ronde 1). Werkboom 15:10 UTC, nog niet gecommit: `taxonomy.BLOCKING_ISSUE_SEVERITIES = {"high"}` en `BLOCKING_REVIEW_VERDICTS = {"rejected"}` (de laatste beoordeling), beide alleen voor beelden die in het boek komen; `models.ImageReviewState` |
| A17 | `core/backend.py::_referenced_files(conn)` verzamelt elk bestand voor de back-up; C1 voegt `provider_calls.response_sha256` en `brand_masters.sha256` toe | `core/backend.py` | gezien |
| A18 | `Database.write()` = `BEGIN IMMEDIATE`, `timeout=30.0`, WAL, `foreign_keys` en `recursive_triggers` aan | `core/db.py` | gezien |
| A19 | Elke test krijgt een eigen lege datamap (`data_dir`, `backend`, `project` in `tests/conftest.py`) | `tests/conftest.py` | gezien |
| A20 | L1 levert de namen van §4.4 | werkboom `wt/opmaak-typografie`, commit `98e44e2`: `layout.py`, `typeset.py`, `printspec.py`, `imaging.py`, `taxonomy.py`, `books.py` | gezien (alle 18 namen) |
| A21 | Het slot van 0004 = `status = 'completed'` of `is_archived = 1` (`LOCKED_PROJECT_STATUSES = {"completed"}`); beoordelingen, fouten, exports en het logboek bewust niet | 0004 deel 3; `core/taxonomy.py` | gezien |
| A22 | `REVIEW_VERDICTS` = approved, needs_changes, rejected; `POSITIVE_REVIEW_VERDICTS = {"approved"}`; `ISSUE_SEVERITIES` = low, medium, high; `ISSUE_STATUSES` = open, resolved, wont_fix ("Geaccepteerd"), withdrawn ("Ingetrokken"); `issues.detected_by` ∈ human, automatic (0001) | `core/taxonomy.py`, 0001 | gezien |
| A23 | Ronde 1 laat open (commitbericht van `514ce39`): `core/books.py` roept bij het opslaan van de opmaak de gedeelde slotregel nog niet aan (alleen de database weigert); een hersteld PDF-bestand komt nog niet in het logboek; de kaftkeuze volgt de regel voor afgekeurde bestanden nog niet | `core/books.py`, `core/_shared.py::record_file_repair` | gezien; het eerste en het derde doet L2 (N12) als ronde 1 het niet doet, het tweede hoort bij `integriteit-export` |

## 15. Afwijkingen van het contract (en afgewezen bevindingen)

"Contract" = het architectuurcontract van de lead en de vaste interface van deze ontwerpopdracht; D25-D28 wijken
af van een specificatie (spec 01-03) en liggen als open beslissing bij de eigenaar.

| # | Contract | Dit ontwerp | Waarom |
|---|---|---|---|
| D1 | hooguit vier pakketten per ronde | hooguit zes (rondes 4-6: zes, ronde 7: drie, ronde 8: één) | de opdracht van deze ontwerpstap staat zes toe; minder rondes |
| D2 | `artifacts` met `status` | geen status: een versie verandert nooit; aanvaarding blijkt uit een volgende stap (`manuscript_lock`, beeldstatus, beoordeling) | geen veranderlijke geschiedenis |
| D3 | `production_steps` met pogingen, laatste fout, kosten, duur | die volgen uit `step_runs` en `provider_call_costs` | geen tellers die kunnen afwijken |
| D4 | instellingen als kolom van `production_jobs` | versies in `production_job_configs`, met budget en goedkeurder | budget verhogen en betaalde aanroepen goedkeuren met naam, zonder geschiedenis te wijzigen |
| D5 | rol `earlier_illustration` in `project_references` | eerdere spreads alleen in het manifest (`PREVIOUS_SPREAD`) | het zijn gekozen beelden van eerdere scènes; geen tweede bron |
| D6 | (geen plek genoemd) | dataclasses van een service in haar eigen module; `core/models.py` alleen wat L2 toevoegt | één eigenaar per gedeeld bestand per ronde |
| D7 | 16 stappen; feedback als handeling | stap `feedback` (scope `review:<id>`) in de pijplijn | hervatbaar en met eigen documenten |
| D8 | soort `print_ready` | sleutel `'final'` | vaste interface van deze opdracht |
| D9 | QA-uitkomsten als `reviews` + `issues` | daarnaast `qa_results` voor elke uitkomst, ook `pass` en zonder beeld | fout-positief en fout-negatief meten; bevindingen op manuscript, opmaak en boek |
| D10 | `record_review(project_id, decision, fingerprint, reviewer, feedback=(), note='')` | plus trefwoord `job_id=None` aan het eind; `latest_review`; `valid_approval` geeft `BookReview \| None` (waar/onwaar bruikbaar) | de kolom `job_id` van de vaste tabel moet te vullen zijn |
| D11 | `scene_art` doet genereren, QA en gerichte revisie in één stap | één poging per uitvoering; de correctie loopt via `prompt_compile` (§6.2) | één compiler op één plek; hervatbaar per poging |
| D12 | status van standaarden `experimental \| approved` | `provisional \| approved` | niet te verwarren met de status van prompts |
| D13 | `estimate_cost(request)` | `estimate_cost_micros(request)`, gehele micro-USD | geen afrondingsfouten |
| D14 | "max editorial rounds (default 2 revisions)" | `max_manuscript_versions = 3` (eerste versie + 2 revisies) | telt wat er wordt opgeslagen |
| D15 | rollen `character \| location \| object \| style \| earlier_illustration` | tabelrollen `character`, `location`, `object`, `style_master`, `layout_master` (de laatste twee alleen als herkenbare MOCK-stand-in); promptrollen in `PROMPT_REFERENCE_ROLES` | merkmasters staan in `brand_masters` |
| D16 | (vaste plek van de engine-gateway niet genoemd) | `GatewayResult` in `services/types.py`, `GatewayError`-klassen in `engine/context.py` | stappakketten testen zonder EF |
| D17 | redenen voor `blocked` (lijst van het contract) | uitgebreid met `provider_rejected`, `provider_needs_human`, `sensitive_content`, `needs_human_decision`; `needs_input`: `clarification_needed`, `brief_open_decision`; `cancelled`: `superseded`, `cancelled_by_human` | een weigering is geen storing; een mens moet weten wat er gevraagd wordt |
| D18 | drukklaar alleen met bevestigde maten én geldige goedkeuring | de database eist de goedkeuring pas na de eerste beoordeling van het project; Python (L2) altijd | bestaande projecten en tests zonder beoordeling blijven werken |
| D19 | QA-labels `confirmed \| false_positive` en missers | plus `accepted` (bewust aanvaard, met reden) | `decide(accept_findings)` moet herleidbaar zijn |
| D20 | (niet genoemd) | prompts van de engine blijven `experimental` | goedgekeurde productieconfiguratie = de template-standaard, niet een prompt per boek |
| D21 | `scene_art` kiest het geslaagde beeld, ook voor de kaft | kaft: de engine stelt voor, een mens kiest | de kaft is een productbeslissing |
| D22 | `provisional` = automatisch goedgekeurd | blijft `provisional`, ook na de vrijgave; `approved` alleen een mens | merkmasters en canon worden nooit autonoom gepromoveerd |
| D23 | (niet genoemd) | het slot van 0004 ook op `artifacts` en `project_references` (deel 9) | inhoud van een afgerond project ligt vast, ook buiten de services |
| D24 | een stap `references` met scope job / ref | idem, plus mockmasters als projectreferentie `MOCK-VIS-S01`/`MOCK-VIS-L01` | een ontbrekende master is in mock een vastgelegd feit, live een blokkade |
| D25 | spec 02 §8.7: productie alleen met goedgekeurde standaarden, na een hertest en een uitdrukkelijk besluit | live mag ook met voorlopige standaarden, per productie na `decide(accept_provisional_standards)`; opschrift "Gemaakt met voorlopige standaarden" in Lab, reviewpakket en op elke pagina van review- en released-PDF; geen `final` (N11, O-25) | alle standaarden zijn nu `provisional` (O-8): zonder deze uitzondering kan er geen enkele betaalde proefproductie; het opschrift en de weigering van `final` houden het verschil zichtbaar |
| D26 | spec 02 §2.6 rij 1: alleen andere formulering → het beeld blijft | een andere spreadtekst geeft standaard een nieuw beeld van die spread (P11 niet in `keep_image_on_slot_change`) | template V1.1 zet de exacte tekst in elke prompt en de tekstzone volgt de tekstlengte (spec 03 §5.4, B07); omkeerbaar zonder migratie (O-22) |
| D27 | het manifest legt "configuratie- en manuscriptversie" vast | ids en versies (vergrendeling, brief, referenties, masters, instellingen, standaarden) staan in `sources`; de inhoud heeft alleen sha256's | anders maakt elke nieuwe vergrendeling elk manifest anders en wordt elk beeld opnieuw getekend (INH-02); de herkomst blijft volledig |
| D28 | spec 01 §2.1 (voorstel): `questionnaire_version = "1.1"` | `contract_version` in payload, kolom en standaard (`intake_contract@<versie>`) | het is de versie van het hele contract (vragen en vorm); één naam op drie plekken |

Pakketindeling (geen contractafwijking, wel een keuze die latere bouwers moeten kennen): `core/ledger.py` bij EF,
`core/artifacts.py` en `orchestrator/pipeline.py` bij CTX, `core/decisions.py` bij O1, `core/projects.py`
(`apply_job_status`) en `core/db.py` (`Fence`) bij C1, `core/improvements.py` bij E-FB, `check_intake_shape` bij ST,
de CLI bij T14, E-VIS1 in ronde 5 en E-BRIEF in ronde 6 (E-REF heeft `compile_reference_prompt` nodig), zes
profielbestanden met `original` + `confirmed_additions`, lease 900 s.

**Bevindingen van de tegenlezingen (versie 2).** Alle 39 zijn verwerkt (INH-01..22: 10 major, 12 minor; T1..T17:
9 major, 8 minor); geen is afgewezen. Drie in de vorm die de bevinding zelf als keuze noemde: INH-10 als afwijking
D25 met opschrift en zonder `final`; INH-13 met de menselijke goedkeuring van het storyboard als open beslissing
O-26 (standaard uit); INH-21 met de naam `contract_version` als afwijking D28. INH-19: het label blijft, met
`evidence_note` ("Menselijk besluit (zegt niets over kwaliteit)") ernaast. T9: de vierde oorzaak van
`needs_human_decision` (boek gewijzigd na de goedkeuring) bestaat niet meer; `release` laat het boek opnieuw
samenstellen en beoordelen (§5.7, INH-09). T12: `job_id` als kolom van `artifacts` in plaats van een scope
`job:<id>`. Zelf gevonden en verwerkt: hergebruik alleen bij de vingerafdruk van de laatste geslaagde uitvoering
(A → B → A draait opnieuw, het grootboek levert de antwoorden); `book_assemble` heeft de fingerprint van
`build_plan` als invoer (anders kon `release` een hergebruikte samenstelling blijven zien); correcties hebben een
vak (de template heeft geen eigen correctievak); de kaftkeuze volgt de regel voor afgekeurde bestanden (N12, A23).

**Afgewezen bevindingen** (in de ontwerpronde overwogen en bewust niet gedaan):

| Bevinding | Waarom afgewezen |
|---|---|
| ook productie, stappen en grootboek op slot bij een afgerond project | procesgegevens; 0004 laat beoordelingen en exports ook open; een afgeronde productie verandert al niet (statusmachine) |
| eerdere spreads in de vingerafdruk | elk nieuw beeld zou alle latere scènes opnieuw laten tekenen (O-16) |
| de parameter `fallbacks` van de Claude-SDK | stuurt geweigerde vragen naar een ander model; in strijd met de regel van de eigenaar |
| één transactie per stap, over de aanroep heen | houdt de database minutenlang op slot |
| een totaalscore om tussen pogingen te kiezen | §9 van de opdracht |
| geslaagde prompts automatisch `approved` | D20 |
| exactly-once via de providers | spec 04: geen idempotentiesleutel of statusopvraag |
| S0 nu al nummeren (0005) | ronde 1 en de stresstestanalyse voegen mogelijk eerst migraties toe (A2) |
| in deel 8 de goedkeuring voor `final` bij elk project | breekt bestaande projecten en tests (D18) |

**Stand na de bouw, ronde 4 (20-12-2026).** Ronde 4 is gebouwd, samengevoegd en op samenhang gecontroleerd
(`f8f4a63`). Waar de code afwijkt van §4 of er meer heeft, gaat de code voor:

- §4.4 (L2): `final` houdt de logregel `book.exported`; `review` en `released` schrijven `book.output_exported`. Het
  label van `final` is "Definitieve drukbestanden" (niet "Drukklaar bestand"; besluit van de lead).
  `UNFINGERPRINTED_SPEC_KEYS` laat naast `dimensions_confirmed` en `source_note` ook `version_id` en `version_no`
  buiten de vingerafdruk (N2). Extra in `engine/book.py`: `output_blockers`, `latest_output`, `page_plan`,
  `reading_pages`, `output_banners`, `render_reading`, `measure_reading`, `mock_images` en `comparable_text`; in
  `engine/layout.py`: `BANNER_MAX_SHARE`.
- §4.5 (SV1): `ScriptedGateway` heeft ook `call_id_for` en `error_types` (per `block_reason`), en er is
  `ScriptedGatewayError`; het `error` van `ProviderError` kan ook `retry_after` hebben; `Fault` en `FaultScript` hebben
  ook `to_config`, `FaultScript` ook `matches`. `PriceTable.from_dict` neemt het hele standaardbestand
  (`{key, version, status, source, data}`) of `{version, prices}`; `{'version': ..., **data}` wordt geweigerd.
- §4.6 (CTX): `GatewayError.block_reason` is standaard `internal_error`. `tests/step_helpers.py`: `make_context` gebruikt
  standaard de echte standaarden (`load_set(default_pins())`) en zet fouten van de nep-gateway om naar de fouten van de
  engine (`ENGINE_GATEWAY_ERRORS`, `with_engine_errors`); verder `sibling_context`, `finish_run`, `make_book_review` en
  `NoGateway`.
- §4.10 (CTX): `orchestrator.pipeline` heeft ook `dependencies_met`. Zolang er geen `scene_art`-stappen bestaan, noemt
  die `comparative_qa` al uitvoerbaar; de regel van §6.2 ("De runner neemt de eerste in `PIPELINE`") voorkomt dat
  het misgaat, maar O1 moet het afvangen en testen (SR4-m2). `taxonomy.STEP_KEYS` volgt nu de volgorde van
  `PIPELINE` (`feedback` vóór `release`).
- §4.2 (C1): extra `ProductionService.project_follows`, `get_run` en `model_switches`, de functies `skip_step_in` en
  `model_switches_in`; `db.SQLITE_INTEGERS`, `is_sqlite_integer` en `FENCE_LOST_MESSAGE`;
  `projects.JOB_PROJECT_STATUS` en `project_status_for_job`.
- §4.3 (C2): extra `QAService.get_result`, de functies `*_from_row`, en de woordenlijsten `INTAKE_SOURCES`,
  `BLOCKING_QA_SEVERITIES`, `QA_RESULT_BASES`, `APPROVAL_WITHHELD`, `REFERENCE_DECIDERS`, `KNOWN_MASTER_ROLES` en
  `ISSUE_SEVERITY_RANK`.
- Nieuw bestand `.gitattributes`: de standaarden, de profielen en de migraties altijd met LF-regeleinden en
  lettertypen als binair, zodat een inhoudshash op elk systeem gelijk blijft.
- Nog open (zie `docs/IMPLEMENTATIELOGBOEK.md`, 20-12-2026, ochtend): de regel van
  `images.rejected_file_problem` en EXP-F4 ook in de database (een latere migratie), en `Standard.data` is na het
  laden nog in het geheugen te wijzigen.

## 16. Proef van het schema

Uitgevoerd op 19-12-2026 met `/home/user/kinderboek/.venv/bin/python` (SQLite van de projectomgeving), buiten de
repository (kladmap van deze ronde: `NNNN_production_engine.sql`, `test_s0.py`, `STANDIN_ronde1.sql`); opnieuw
gedraaid na het verschijnen van `514ce39`, met dezelfde uitkomst.

1. **Losse proef (`test_s0.py`).** Een lege database krijgt de echte migraties via `kinderboek.core.db.load_migrations`
   en `split_sql`: 0001 t/m 0004 van `514ce39`, met rijen in bestaande tabellen; daarna de stand-in voor de
   exportpogingen van ronde 1 (tabel `book_export_attempts`, kolommen `book_exports.kind` en `attempt_id`, trigger
   `book_exports_needs_open_attempt`); daarna bijlage A in één transactie, met `foreign_keys` en
   `recursive_triggers` aan. Elke trigger van S0 moet minstens één keer weigeren met zijn eigen melding; elke
   statusovergang wordt vergeleken met de tabellen van §3 (toegestaan lukt, al het andere weigert); 24 CHECK-proeven
   (nieuw: `needs_human_decision` zonder oorzaak, `{}`; een document van een stap zonder `job_id`; `human_decision`
   zonder `job_id` of van `engine:`); tot slot `PRAGMA integrity_check` en `foreign_key_check`.
   Uitkomst: "S0: 146 statements, 104 nieuwe triggers (id_watermarks_no_insert opnieuw aangemaakt)"; "controles:
   1776; triggers in S0: 105; geraakt met eigen melding: 105; CHECK-proeven: 24"; "integrity_check: ok;
   foreign_key_check: 0 problemen"; "ALLES IN ORDE".
2. **Volledige suite op een kopie van `514ce39`** (elk bestand vergeleken): zonder S0 573 geslaagd; met bijlage A
   zonder deel 8 (de exportpogingen bestaan nog niet) als `0005_production_engine.sql`: 564 geslaagd, 9 gefaald.
   Alle negen zijn vastgepinde verwachtingen die S0 aanpast (§9.3): acht in `tests/test_integrity_db.py` (de
   verwachte sets van geschiedenistabellen, de generieke tests die testrijen in elke geschiedenistabel eisen, en
   `test_migration_0003_…`) en in `tests/test_integrity_services.py` alleen `len(migrations) == 4`
   (`test_migration_0004_…`). Geen andere test merkt het nieuwe schema.
3. **Niet bewezen:** deel 8 tegen de echte tabellen van ronde 1 (alleen tegen de stand-in); de Python-kant (alle
   services) bestaat nog niet. S0 herhaalt stap 1 en 2 als `tests/test_schema_production.py` en met de echte suite.
4. **Eindcontrole (19-12, 15:00-15:15 UTC, een andere agent dan de ontwerper).** Bijlage A uit dit document gehaald:
   1637 regels, de sha256 hieronder, 105 triggers, 14 tabellen, 1 view, 23 indexen, 1 `ALTER TABLE`; elke kolom
   van de 14 tabellen = een veld van de dataclass van §4 (en omgekeerd), de 21 documentsoorten = §2.3. Stap 1
   opnieuw op de migraties van `514ce39`: zelfde uitkomst ("ALLES IN ORDE"). Stap 2 opnieuw op twee schone kopieën
   van `514ce39` (`git archive`): 573 geslaagd; met bijlage A zonder deel 8 als `0005_production_engine.sql`: 564
   geslaagd, dezelfde 9 gefaald. Daarnaast bijlage A met deel 8 aangepast aan de nog niet gecommitte
   `0005_export_attempts.sql` van de export-eenheid (`book_export_attempts` → `export_attempts`; eerst
   `DROP TRIGGER export_attempts_known_kind`, dan opnieuw met de drie soorten): laat zich toepassen (147 statements,
   `integrity_check` ok, geen fouten in verwijzingen); een review-PDF zonder bevestigde maten lukt, `released`
   zonder goedkeuring, `final` met onbevestigde maten en een onbekende soort weigeren met hun eigen melding. Dat is
   een proef tegen een werkversie, geen bewijs voor de definitieve migratie van ronde 1 (A10-A13 blijven open).

Wat versie 2 aan bijlage A veranderde: tabel `project_budgets` (met bewaking tegen DELETE, UPDATE en REPLACE en een
stijgend id), trigger `provider_calls_within_project_budget`, `artifacts.job_id` (met index, CHECK voor
`human_decision` en de projectgrens in deel 7), de afscherming `artifacts_inside_running_run` en
`qa_results_inside_running_run`, de CHECK op `status_detail.cause` bij `needs_human_decision`, en geen `skipped →
stale` meer in deel 5.

Bijlage A: 1637 regels, sha256 `0c04e8197c8456d9d14b0f900233f84b880b8847d6dae0d96f244656946554cb` (105 triggers,
14 tabellen, 1 view, 23 indexen, 1 `ALTER TABLE`).

**Stand na de bouw (20-12-2026).** De migratie in de code wijkt bewust af van bijlage A:
`src/kinderboek/core/migrations/0006_production_engine.sql` heeft 1821 regels, sha256
`59bdd9164f87752937b25bf172329f42118184f4585113a183b78a64105513a2` en 115 triggers met 206 meldingen (bijlage A: 184).
In deel 8 liet S0 zelf drie meldingen weg: die regels dwingt 0005 al af. Erbij gekomen na de controles van S0: een
begintoestand bij het toevoegen voor de zeven tabellen met statussen (`<tabel>_initial_status`,
`taxonomy.INITIAL_STATUSES`), NULL-bewaking in de `_no_replace`-triggers, in `book_exports_kind_rules` en in de vijf
overgangstriggers, en een deel 10 met drie triggers op tabellen van ronde 1. De redenen staan in
`docs/IMPLEMENTATIELOGBOEK.md` (20-12-2026). Wat de code doet, gaat voor bijlage A.

## 17. Standaard V2 in het ontwerp (ronde 5a)

> Geschreven op 26-12-2026 door de lead, vóór de bouw van ronde 5a. Bindend voor de pakketten V2-STD, V2-KERN,
> V2-BEELD en V2-OPM, en daarna voor ronde 5 tot en met 7. Bron: `docs/STANDAARD-V2.md`, goedgekeurd door de eigenaar.
> Zegt een ouder deel van dit ontwerp iets anders, dan geldt dit hoofdstuk. De signaturen staan in §4.12.

### 17.1 Wat er vervalt en waar het nu staat

| Plaats in dit ontwerp | Oud | Nu |
|---|---|---|
| §4.5 `ImageRequest`, §4.6 rol `illustrator` | geen basisbeeld, geen masker, 16:9 | `base_image` en `mask`, 2:1 (§17.6) |
| §4.6 `JobConfig.masters`, §4.3 merkmasters | VIS-S01, VIS-L01 | VIS-S02, VIS-L02; de oude sleutels blijven bestaan (§17.5) |
| §4.6, §4.8 beeldprovider | alleen `google` | `google` of `openai`; één keuze per productie, nooit wisselen binnen een boek |
| §5.3 scènebrief: vrije locatie en camera | tekst van het model | een kamer en kijkhoek uit `rooms@0.1`, gekozen door code (§17.6) |
| §5.3 tekstzone 6–32 / 12–88, rustig tot 38 | `MASTER_TEXT_ZONE` | 28–120 mm breed, 22,5–187,5 mm hoog, rustig tot 30% (§17.7) |
| §5.4 template V1.1, vakken P01–P12, ornament P09 | `prompt_template@1.1` | `prompt_template@2.0` met het stijlblok van `style_profile@0.1`; ornament altijd `NONE` |
| §5.5 locatiebeelden per project | `ref_art` maakt een locatie | vaste kamerplaten voor alle boeken; alleen een mens geeft ze vrij |
| §5.8, §7.2, §7.4 intakecontract 1.1 | `usage_moment`, `parent_goals` … | `intake_contract@1.2` (§17.3); 1.1 blijft leesbaar als geschiedenis |
| §7.2 `page_plan@0.1`: de engine schrijft geen tekst buiten het verhaal | | `page_plan@0.2`: 24 vaste pagina's, ‘Zoek mee’ en ‘Samen praten’ uit het vergrendelde verhaal (§17.7) |
| §7.2 lengteprofielen met 6–10 spreads | | altijd 8 verhaalplaten |
| §12 O-26: goedkeuring van het storyboard door een mens, standaard uit | | er is één vast wachtmoment bij: het gezinsportret (§17.5) |
| §5.9 `test_camera_differs_from_neighbours` | camera altijd anders | dezelfde kijkhoek hooguit 3 platen achter elkaar, als de handeling steeds duidelijk anders is |

Niet veranderd: hooguit 3 pogingen per plaat, hooguit 3 versies van een tekst, een gevonden fout gaat als extra opdracht
mee, een afgekeurde plaat gaat nooit mee als voorbeeld, en geen betaalde aanroep zonder goedgekeurd budget.

### 17.2 Pakketten van ronde 5a

Vier pakketten naast elkaar, daarna één voor één samengevoegd in deze volgorde:

| Pakket | Levert |
|---|---|
| V2-STD | `intake_contract@1.2`, `pricing@0.2`, `style_profile@0.1`; de zes testgezinnen met vragenlijst 1.2; de vormcontrole (ST-M1, M2, M5, M6) |
| V2-KERN | migratie 0007 en `core/rooms.py` (kamerplaten), VIS-S02/VIS-L02, het gezinsportret dat alleen een mens goedkeurt, back-up en controle, `split_sql` |
| V2-BEELD | `ImageRequest` met basisbeeld, masker en 2:1; de proefschilder; `engine/rooms.py`; `rooms@0.1`, `reference_roles@0.2`; provider `openai` in de instellingen |
| V2-OPM | Liberation Serif, de boekvorm `v2`, 24 pagina's, `page_plan@0.2`, `ENGINE_VERSION` 6, geen oordeel is stop, het Lab-scherm en een voorbeeldboek |

`core/taxonomy.py` heeft in deze ronde twee eigenaars, elk voor een eigen deel: V2-KERN (merkmasters, projectreferenties,
begintoestanden, namen van logregels) en V2-OPM (opmaak). De twee nieuwe rollen in `PROMPT_REFERENCE_ROLES` staan al in de
basis van deze ronde, zodat niemand daar tegelijk aan hoeft te werken. `core/backend.py`: V2-KERN, behalve
`_layout_references` en `_layout_problems` (V2-OPM). Elk ander bestand heeft één eigenaar; zie de kaarten in
`bouw/rondes/r5a/`.

### 17.3 Vragenlijst 1.2 (`intake_contract@1.2`, V2-STD)

Zelfde draadformaat als §7.4, met `contract_version: "1.2"`. Een sleutel uit 1.1 blijft alleen als hij hetzelfde betekent;
een nieuwe betekenis krijgt een nieuwe sleutel. ‘V’ = verplicht (een inhoudelijke regel voor E-IN; de vormcontrole eist
alleen de vorm). Alle keuzelijsten zijn een voorstel (`provisional`): de standaard zegt dát er uit plaatjes gekozen wordt,
niet welke plaatjes.

| Vraag | Scherm | Sleutels | Soort |
|---|---|---|---|
| 1 | 1 | `child_name` V | text |
| 2 | 1 | `child_age` V (2, 3, 4, 5, `other`); `child_address_form` V; `child_address_form_other` | choice, choice, text |
| 3 | 1 | `appearance.hair_color`, `.hair_style`, `.skin_tone`, `.eye_color`, `.glasses`, elk V | choice uit plaatjes; toestand `design_freely` = ‘Kies maar voor ons’ |
| 4 | 1 | `clothing` | text |
| 5 | 2 | `baby_phase` V (`expected`, `born`); bij `expected`: `baby_due_month` (1–12), `child_informed` (`yes`, `no_book_may_tell`, `no_parents_tell_first`), `book_moment` (`waiting`, `around_birth`); bij `born`: `baby_age_months` (0–12, `older_than_year`) | choice |
| 6 | 2 | `sibling_kind` V (`brother`, `sister`, `surprise`, `multiple_or_other`); `baby_name` (een naam die het kind al mag weten) | choice, text |
| 7 | 3 | `family_members` V: hooguit 3 kaarten `person_card`; `pet`: hooguit 1 `pet_card` | list, object |
| 8 | 3 | `birth_care_persons` (alleen bij `book_moment = around_birth`; ‘weten we nog niet’ = `unknown`) | object `care` |
| 9 | 4 | `special_moment` V (long), `special_moment_with` V (`with`) | long, object |
| 10 | 4 | `interests` V, 1 tot 3 (wat het kind het liefst doet) | list `interest` |
| 11 | 4 | `laughs_about` | long |
| 12 | 4 | `catchphrase` | text |
| 13 | 4 | `favourite_toy.name`, `.kind`, `.color`; `.kind_other` alleen bij `kind = other` | text, choice uit plaatjes (2), text |
| 14 | 5 | `feelings_observation` (long, letterlijk zoals het kind het zegt), `child_feelings` (de zeven knoppen), `parent_expected_reaction` (als het kind het nog niet weet) | long, multi_choice, long |
| 15 | 5 | `finds_difficult` (long; ‘niks gemerkt’ = nieuwe toestand `nothing_noticed`), `what_helps` (`on_lap`, `alone_for_a_while`, `a_joke`, `do_something_together`, `the_cuddly_toy`, `a_song`) | long, multi_choice |
| 16 | 5 | `parent_goal`: precies één (`talk_together`, `understand_changes`, `know_what_baby_can_do`, `feel_loved`, `get_used_to_daily_life`, `discover_news`, `enjoyment` = ‘gewoon plezier’, `other`) | choice |
| 17 | 6 | `must_include`, `must_avoid`, `wish_interpretations` (de uitleg van een dubbelzinnige wens, bevestigd in het overzicht) | long, long, list |
| 18 | 6 | `dedication.for`, `dedication.from` (‘Voor … van …’) | text |
| 19 | 6 | `summary_confirmed`, `summary_confirmed_at`, `summary_content_hash` (velden van de inzending) | zoals 1.1 |

- `person_card`: `id`, `kind` (`person`), `relation` V (`mother`, `father`, `grandmother`, `grandfather`, `brother`, `sister`,
  `aunt`, `uncle`, `other`), `role` (de woorden van de ouder bij `other`), `called_by_child` V, `pregnant` (bool), `appearance`
  met `hair_color`, `hair_style`, `skin_tone`, `glasses` en `facial_hair`. `pet_card`: `id`, `kind` (`pet`), `species`
  (`dog`, `cat`, `rabbit`, `guinea_pig`, `bird`, `other`), `role`, `name`, `appearance` met `coat` en `size`.
- De velden van een kaart (`person.*`, `pet.*`) staan als veld in het contract met `card_only: true`. De vormcontrole
  weigert ze los in de inzending.
- `picture_lists`: per lijst de keuzes met `key`, `label` (Nederlands) en `image_words` (Engels). Een beeldopdracht
  gebruikt altijd die Engelse woorden, nooit eigen woorden. Bij `design_freely` kiest code een vaste, vastgelegde
  keuze uit dezelfde lijst (E-IN, ronde 5), zodat het portret en elke plaat dezelfde woorden krijgen.
- Hulpknoppen van vraag 9 (`voorlezen`, `koken`, `stoeien`, `buiten spelen`, `in bad`, `naar bed`) staan als
  `help_buttons` bij het veld. Ze worden niet opgeslagen als antwoord.
- `not_in_contract` noemt met reden wat vervalt: `favourite_color`, `favourite_food`, `baby_knowledge`, `parent_goals`,
  `usage_moment`, `first_meeting_place`, `child_expectation` (hoort nu bij vraag 14), `child_concerns`, `concerns_basis`,
  `concerns_example`, `must_have_details`, `appearance.distinguishing_features`, `illustrative_design_consent`,
  `child_age_note`, `reference_photo`.
- `minimum_for_story` staat als gegeven in het contract: `special_moment`, `interests` en minstens één van
  `laughs_about`, `catchphrase`, `feelings_observation`. De regel zelf (één vriendelijke vraag terug) is van E-IN.
- Hoe de baby eruitziet, vraagt de lijst niet. Wij ontwerpen dat; het overzicht van vraag 19 zegt dat tegen de ouder.

**De zes testgezinnen in 1.2.** Eigen bestanden `profiles/data/1.2/<naam>.json`, naast de oude (die veranderen niet).
Vorm als §7.5, met één sleutel erbij: `provenance` zegt per antwoord `taken_over` (letterlijk uit 1.1), `converted` (omgezet
naar een keuze van 1.2) of `fictitious` (verzonnen voor deze test). `original` = wat uit 1.1 overkomt, `confirmed_additions` = de
verzonnen antwoorden en de bevestiging. `expected` per variant: `outcome`, `route`, `reason`, `open_fields`, `notes`.
`load_profile(naam, variant)` geeft voortaan 1.2; `contract_version="1.1"` geeft de oude. `external_id` van 1.2 =
`profiel-<naam>-<variant>-1.2`, zodat de twee nooit dezelfde inzending zijn.

| Gezin | Route | Vast uitgangspunt (verzonnen, passend bij de verhalen van Standaard V2) |
|---|---|---|
| Noah (2) | `waiting` | uiterlijk zoals op de Noah-platen: roodbruine korte krullen, lichte huid, bruine ogen, okergele trui; mama zwanger, bruin haar in een knot; papa donker kort krullend haar met stoppels; samen auto's op een rij zetten en racen; lacht als papa het verkeerd doet; zegt vaak ‘Broem!’ |
| Lucas (3) | `waiting` | mama zwanger, en mami; Beer; lacht als mami hem nadoet; zegt vaak ‘Ik ook!’; vraagt of hij nog bij mama mag zitten; op schoot helpt |
| Mila (4) | `around_birth` | mama zwanger, papa, oma; oma past op; samen bakken op zondag; Dikkie de dinosaurus; lacht om dieren met te veel poten; vraagt steeds wanneer de baby komt |
| Emma (4) | `waiting` | mama zwanger, papa; samen boekjes lezen; dansen en poppen; een konijntje als knuffel; praat er elke dag over |
| Levi (4) | `news` | het boek mag het vertellen; 3 van de 4 gezinsleden in het boek: mama (zwanger), papa en opa; oma komt niet in beeld (vastgelegd in `notes`); LEGO; 's avonds samen Het Klokhuis kijken |
| Sophie (5) | `newborn` | baby (zusje) van 1 maand; mama, papa en hond Bo; ronde bril; samen naar bed met mama lukt nu niet altijd; zegt vaak dat mama nooit meer tijd heeft |

Routesleutels (E-IN legt de regel vast): `news`, `waiting`, `around_birth`, `newborn` (jonger dan 4 maanden), `baby_joins_in`
(4 maanden tot en met 1 jaar). Geen testgezin heeft `baby_joins_in`: een test maakt dat geval uit Sophie met een
oudere baby.

### 17.4 Prijzen en stijl (V2-STD)

- `pricing@0.2` = 0.1 plus OpenAI. `gpt-image-2.6-sunburst` en `gpt-image-2.6-flare`, status `unverified`:
  `input_micros_per_mtok` 8.000.000 (de duurste invoersoort, beeld; tekst kost 5.000.000), `output_micros_per_mtok`
  30.000.000, `image_micros` leeg omdat het aantal tokens per beeld van 3840 × 1920 niet te vinden was. Een echte
  aanroep vraagt dus een prijsplafond van een mens (O-12). Google `gemini-nano-banana-3` en `-2.1`: invoerprijs 1.500.000,
  ook `unverified`. Gelezen op 26-12-2026 in zoekfragmenten van de officiële pagina's; de pagina's zelf waren vanuit
  deze omgeving niet te openen. Vóór de eerste betaalde aanroep (SV2) opnieuw nakijken bij de bron.
- `style_profile@0.1`: het Engelse stijlblok uit deel 2 (letterlijk, met zijn sha256; ook per zin, met voor welk soort
  beeld en welk licht de zin geldt: de lege linkerkant geldt niet voor de kaft, ‘Warm daylight’ niet voor de avond), papier `#FDEBD4`, wat nooit in beeld mag,
  de masters `VIS-S02` en `VIS-L02`, en waar elk voorbeeld voor dient: Noah pagina 1 voor een hele kamer, pagina 3 voor dichterbij.
  Sophie in de keuken is geen stijlmaatstaf meer.

### 17.5 Kern: kamerplaten, masters en het gezinsportret (V2-KERN)

- **Migratie 0007** (`0007_room_plates.sql`): één nieuwe tabel `room_plates`. Kolommen zoals `brand_masters`, met `plate_key`,
  `room`, `view` en `light` (`day`, `evening`) in plaats van `master_key` en `role`. Alle bewaking van een tabel met geschiedenis
  (CLAUDE.md): `id_watermarks`, `_no_replace`, `_id_ascending`, `_id_immutable`, `_file_immutable`, `_no_delete`, begintoestand
  `imported`, dezelfde overgangen als een master, hooguit één vrijgegeven versie per sleutel, en één sleutel houdt altijd
  dezelfde kamer, kijkhoek en stand. Geen project: een kamerplaat geldt voor alle boeken.
- **Alleen een mens** importeert, geeft vrij en trekt in (naam verplicht, nooit `engine:`). Een sleutel die met `MOCK` begint
  en een bestand dat als nepbeeld bekend is, worden geweigerd: een proefkamer kan nooit een kamerplaat worden. Eén
  bestand is nooit twee kamerplaten en nooit ook een merkmaster.
- **Vrijgeven** kan alleen als de plaat 2 op 1 is (verhouding 1,99 tot 2,01) en het bestand er nog precies is. Te weinig
  pixels voor druk houdt het vrijgeven niet tegen, maar staat wel in `properties` (`print_ppi`); de drukcontrole beslist.
- **De opmaak van een V2-boek** krijgt in 0007 dezelfde projectgrens als de rest (0003 kent alleen het omslag en de
  scènes): een gezinsportret (`portrait.image_id`) of een zoekscène (`search.items[].scene_id`) uit een ander project wordt
  door de database geweigerd.
- De sleutel volgt uit de drie delen: `room_plate_key("living_room", "whole", "day")` = `LIVING-ROOM-WHOLE-DAY`. De kern kent de
  lijst met kamers niet (die staat in `rooms@0.1`, engine); hij bewaakt alleen de vorm.
- Gebeurtenissen: `room_plate.imported`, `room_plate.released`, `room_plate.retired`, met Nederlands label. De back-up neemt
  de bestanden mee en `check_integrity` rekent ze na.
- **Masters:** `KNOWN_MASTER_ROLES` krijgt `VIS-S02` (stijl) en `VIS-L02` (opmaak) erbij. Er is één verschil met S01 en L01: het
  zijn de Noah-platen zonder tekst. Een bestand van S01 of L01 kan geen S02 of L02 zijn, en omgekeerd (dat regelt
  ‘één bestand is nooit twee merkmasters’ al).
- **Het gezinsportret** is een projectreferentie met de vaste sleutel `FAMILY-PORTRAIT` en rol `character`. De engine kan haar
  nooit `provisional` maken: zij blijft `candidate` tot een mens haar goedkeurt of afkeurt. De dienst weigert het en
  een trigger in 0007 ook. In mock heet ze ook `FAMILY-PORTRAIT`, met `is_mock = 1`.

### 17.6 Beeld: basisplaat, vlak en terugplakken (V2-BEELD)

- **`ImageRequest`** krijgt achteraan `base_image: ImageInput | None = None` en `mask: ImageInput | None = None`. Het masker is
  een PNG in grijstinten, even groot als de basisplaat: wit = mag beschilderd worden, zwart = blijft. Een masker zonder basis
  wordt geweigerd, en een basis zonder masker ook: een vergeten masker mag nooit de hele kamer laten overschilderen.
  `request_summary` en `request_hash` noemen ze alleen als ze er zijn, zodat bestaande hashes gelijk blijven. De adapter zet het masker om naar wat zijn provider wil (bij OpenAI: doorzichtig = beschilderen; SV2).
- **2:1** met de maten 1K = 1152 × 576, 2K = 2048 × 1024 en 4K = 3840 × 1920. Alle randen zijn een veelvoud van 16 (eis van
  OpenAI). Een provider die geen 2:1 kent, vraagt 16:9 en snijdt boven en onder bij (SV2).
- **`rooms@0.1`**: één huis (`house-1`) met de kamers `living_room`, `kitchen`, `child_room`, `hall_nursery`, `garden` en `none` (zonder
  kamer), de kijkhoeken uit deel 3, de stand (`day`, `evening`), per kijkhoek de vlakken waar mensen mogen staan of zitten
  (`paint_zones`), de vaste plekken voor eigen spullen (`spots`), een Engelse beschrijving voor de beeldopdracht en wat er
  vastligt (de woonkamerlijst van deel 3, letterlijk). Samen 11 platen en 2 avondversies. De grenzen: hooguit 2 kamers
  per boek, hooguit 3 platen zonder kamer, dezelfde kijkhoek hooguit 3 keer achter elkaar, hooguit 4 figuren per plaat,
  hooguit 4 verhaalspullen per boek. Alle vlakken en plekken hebben `measured: false`: er zijn nog geen echte kamerplaten om
  ze op te meten. Van welke kijkhoek de avondversie komt, zegt de standaard niet; aangenomen is de hele kamer.
- **De code kiest de kijkhoek** (`choose_views`). De verhaalkaart mag een wens geven (kamer, dichtbij of ver, dag of avond),
  geen eigen kamer. De keuze is deterministisch, houdt zich aan de grenzen en vervangt niets stilletjes: kan een wens
  niet, dan staat de reden erbij, en kan het hele boek niet, dan komt er een lijst met problemen terug.
- **De weg van één plaat:** `base_image(plaat, maat)` maakt van de kamerplaat een vaste basis (verkleinen mag, vergroten nooit);
  `build_mask` maakt het vlak uit de gekozen `paint_zones`, ruim genoeg voor schaduw, met een zachte rand **binnen** het vlak; het
  model schildert; `paste_back` legt overal buiten het vlak de basis terug; `count_changed_outside` telt daarna de
  afwijkende pixels buiten het vlak in het opgeslagen PNG-bestand. Niet 0 = stop. `PasteReport` bewaart ook hoeveel het
  model zelf buiten het vlak had veranderd: is dat veel, dan liep er waarschijnlijk iemand over de rand (vraag 16). Een
  geschilderd beeld dat niet 2 op 1 is of kleiner is dan de basis, wordt geweigerd: er wordt nooit vervormd of vergroot.
- **Zonder kamer** gaat dezelfde weg, met effen papier `#FDEBD4` als basis (`paper_plate`). Zo is de lege zone links altijd echt leeg.
  Het gezinsportret gaat ook zo: mensen op papier, 2 op 1, links leeg voor de opdracht en de namen.
- **Proefkamers:** `proof_plate(view, maat)` tekent een herkenbare proefkamer (‘PROEFKAMER’, met de naam van de kijkhoek). Alleen
  voor mock. In een project staat zij als referentie `MOCK-<plate_key>`, rol `location`, `is_mock = 1`. Live zonder vrijgegeven
  kamerplaat stopt de productie en vraagt een mens.
- **De proefschilder** houdt zich aan het masker zoals een echt model dat doet: niet precies. Hij verandert expres ook iets
  buiten het vlak, zodat elke mockproductie bewijst dat terugplakken werkt. Nieuwe fout in het script: `paint_outside_mask`
  (een figuur loopt over de rand).
- **`reference_roles@0.2`** en `PROMPT_REFERENCE_ROLES`, in deze volgorde: `ROOM_PLATE` (de basis, altijd eerst: bij OpenAI hoort het
  masker bij het eerste beeld), `FAMILY_PORTRAIT`, `STYLE_MASTER`, `LAYOUT_MASTER`, `CHARACTER`, `LOCATION`, `OBJECT`, `PREVIOUS_SPREAD`. De eerste
  vier vallen nooit af.
- **Instellingen:** provider `openai` naast `google` voor de rol `illustrator`; `KEY_ENVS["openai"] = "OPENAI_API_KEY"`; masters `VIS-S02` en
  `VIS-L02`; `aspect_ratio` 2:1. Welk model het wordt, kiest de eigenaar na de proefplaat; tot dan blijft de standaard
  `google` / `gemini-nano-banana-3`.

### 17.7 Opmaak: de boekvorm `v2` (V2-OPM)

- **Naast de oude opmaak, niet erin.** De opmaak van een boek krijgt een instelling `format`: `free` (alles van nu, ook de Master)
  of `v2`. Ontbreekt ze, dan is het `free`: oude boeken blijven tot op de vingerafdruk van hun pagina's gelijk. Bij `v2` ligt de
  typografie vast; een afwijkende letter, maat, kleur, regelafstand of tekstvak wordt geweigerd.
- **Maten** (`taxonomy.V2_*`): papier `#FDEBD4`, letter Liberation Serif, kleur `#452E1E`, gewoon 21,4 pt, hard 30 pt, fluister 19 pt,
  regelafstand 1,22, 7,5 mm extra tussen alinea's, tekstvak 28–120 mm × 22,5–187,5 mm bij 21 × 21 cm (als deel van de
  bladzijde, zodat een andere maat meeschaalt), rustige zone tot 30%, vouwzone 46–54%, buitenrand 10 mm.
- **De regelafstand** is nagemeten op de vier Noah-platen: een regel is 1,22 × de **grootste** letter op die regel hoog, met de
  ruimte gelijk verdeeld boven en onder de letters. Gewone regels staan zo 9,2 mm uit elkaar en een gewone regel boven een
  harde 12 mm, net als op de platen. Een openend aanhalingsteken steekt 0,6 mm naar links uit.
- **Harde en fluisterwoorden** staan bij de scène als `emphasis: [{"text", "kind": "loud" | "whisper"}]`. Elke keer dat die tekst
  letterlijk voorkomt, krijgt het hele woord die maat, met de aanhalingstekens en leestekens die eraan vastzitten. Staat de
  tekst niet in de scène, dan is dat een blokkerende fout. De eerste zin van het boek krijgt vanzelf 30 pt.
- **Te lang is te lang:** past een tekst niet in 165 mm, dan zegt de controle met hoeveel regels hij moet worden ingekort. De
  letters worden nooit kleiner. `measure_story` geeft E-STORY1 dezelfde meting, zonder boek of database.
- **24 pagina's**, altijd:

| Pagina | Inhoud | Uit de opmaak |
|---|---|---|
| 1 | titel en ondertitel | `title`, `subtitle` |
| 2–3 | het gezinsportret over twee pagina's; in het tekstvak links de opdracht en daaronder de namen (19 pt), van links naar rechts zoals ze staan | `portrait: {image_id, names[]}`, `dedication` |
| 4–19 | 8 verhaalplaten, tekst links | `scenes` |
| 20–21 | ‘Zoek mee’: links 5 dingen, rechts 5 ronde uitsneden uit de verhaalplaten, op ware grootte (dus nooit vergroot) | `search: {items: [{text, scene_id, x, y}]}` |
| 22–23 | ‘Samen praten’: links de vragen, rechts een kader om in te tekenen | `talk: {questions[], drawing_prompt}` |
| 24 | colofon | `colophon` |

- Ontbreekt iets, dan staat er in de review-PDF een zichtbaar vak met wat er nog moet komen, en houdt het `released` en `final`
  tegen. Ook tegenhouden: een ander aantal dan 8 platen, een plaat die niet 2 op 1 is, een tekstvak dat niet leeg is.
  De opdracht mag leeg blijven.
- Het gezinsportret telt overal mee als gedrukt beeld: vingerafdruk, mockherkenning, bestandscontrole, verantwoording,
  oordeel en kerngate.
- `engine.v2_layout(scene_ids, …)` geeft de opmaak voor E-BOOK. `python -m kinderboek.demo_v2` maakt een compleet V2-boek met de tekst
  van Lucas uit deel 9 (testgezin, nog niet goedgekeurd) en proefbeelden, zodat de eigenaar de vorm kan bekijken.
- `ENGINE_VERSION` wordt 6.

**Geen oordeel is stop.** `review_findings` geeft voor een gedrukt beeld zonder oordeel een blokkerende fout (`image_review_missing`) en maakt
van ‘Aanpassen’ (`image_review_needs_changes`) ook een blokkade. Dat geldt voor `released` en `final` van **elk** boek, ook van oude. Een
review-PDF blijft altijd mogelijk: die is er juist om te kunnen oordelen.

### 17.8 Wat de latere pakketten hiervan gebruiken

| Pakket | Gebruikt |
|---|---|
| E-IN | §17.3; maakt `intake_rules@1.2` met het minimum, de vriendelijke vraag en de route |
| E-STORY1 | `measure_story`, `emphasis`; maakt `length_profiles@0.2` en `editorial@1.1` (8 platen, woorden per leeftijd, 6 onderdelen, 3 lachplekken, themavervangingstest als poort) |
| E-VIS1 | `choose_views`, `view_problems`, `style_profile@0.1`, `picture_lists`; maakt `storyboard@0.2` en `prompt_template@2.0` |
| E-VQA | `base_image`, `build_mask`, `count_changed_outside`; maakt `visual_checks@1.2` met de 18 plaatvragen aan de bestaande codes |
| E-BRIEF, E-STORY2 | de verhaalkaart met negen regels en een bron per regel; drie kaarten, een aparte lezer kiest |
| E-REF | `FAMILY-PORTRAIT` met wachten op een mens; hooguit 4 voorwerpen als referentie; proefkamers in mock |
| E-ART | de weg van één plaat uit §17.6; elke poging een nieuwe plaat op dezelfde basis |
| E-BOOK | `v2_layout`; ‘Zoek mee’ en ‘Samen praten’ uit het vergrendelde verhaal; een mens keurt ze goed met het boek |
| SV2 | `ClaudeTextProvider`, `GoogleImageProvider` en `OpenAIImageProvider`; beide beeldmodellen dezelfde proefplaat |
| T14 | de afgekeurde Noah-platen en -teksten moeten afvallen, de goedgekeurde slagen |

### 17.9 Open bij de eigenaar

Geen van deze punten houdt de bouw op; waar nodig staat er een voorstel in de code met status `provisional`.

- De keuzelijsten bij uiterlijk, knuffel en huisdier (§17.3).
- De zes originele Noah-platen zonder tekst (voor VIS-S02 en VIS-L02) en de goedgekeurde kamerplaten.
- Van welke kijkhoek de avondversie komt (§17.6).
- De tekst van het colofon.
- Lucas en Noah 5–8 hardop lezen en goedkeuren (Standaard V2, deel 9 en 10).
- Welk beeldmodel het wordt, na dezelfde proefplaat met Google en OpenAI.

## 18. Standaard V2 in ronde 5, 6 en 7

> Geschreven op 26-12-2026 door de lead, tijdens de bouw van ronde 5a. Bindend voor E-IN, E-STORY1, E-VQA, E-VIS1, EF
> en O1 (ronde 5), voor E-BRIEF, E-STORY2, E-REF, E-ART, E-BOOK en E-FB (ronde 6) en voor SV2, LAB en T14 (ronde 7).
> Bron: `docs/STANDAARD-V2.md`, deel 3 tot en met 7 en deel 12. Zegt §2.3, §4.8, §5, §6, §7.2, §8 of §9.3 iets anders,
> dan geldt dit hoofdstuk. De signaturen staan in §4.9; die zijn al bijgewerkt. Wat de standaard openlaat en hier is
> ingevuld, is een voorstel: het staat in een standaard met status `provisional` en de eigenaar kan het later
> wijzigen.

### 18.1 Wat gelijk blijft en wat verandert

**Gelijk:** de 17 stappen, hun volgorde en hun afhankelijkheden (op één na: het portret wacht op de voorwerpen,
§18.8), de documentsoorten van §2.3 (geen nieuwe soort, geen migratie), de gateway, het grootboek, de begrenzingen (3
versies van een tekst, 3 pogingen per beeld, 2 vergelijkende rondes), hervatten en hergebruik, en de regels voor geld
en sleutels.

**Anders, per stap:**

| Stap | Pakket | Wat verandert |
|---|---|---|
| (inzenden) | O1 | alleen de contractversie van de gepinde standaard (1.2) mag een nieuw boek starten |
| `intake_validate` | E-IN | regels voor 1.2: het minimum voor een verhaal, één vriendelijke vraag, de route |
| `personalization` | E-IN | `route` in plaats van `usage_route`; de figuren met vaste Engelse woorden |
| `story_brief` | E-BRIEF | het raam van de verhaalkaart: negen regels met de bronnen die mogen |
| `story_bible` | E-BRIEF | de velden van 1.2; opdracht en gever zijn nu gevraagd |
| `story_concept` | E-STORY2 | drie verhaalkaarten, controle door code, een aparte lezer kiest |
| `manuscript` | E-STORY2 + E-STORY1 | altijd 8 platen; elke bladzijde heeft haar plaat en haar harde of fluisterwoorden; vijf controles |
| `manuscript_lock` | E-STORY1 | neemt plaat en nadruk mee; daarna leest alles alleen nog de vergrendeling |
| `storyboard` | E-VIS1 | kamer en kijkhoek liggen vast; het model kiest een vlak, een houding en een blik; kleren van het hele boek |
| `references` | E-REF | voorwerpen, dan het gezinsportret, dan wachten op een mens |
| `prompt_compile` | E-VIS1 | `prompt_template@2.0`: het vaste stijlblok, de kamerplaat als basis, geen verhaaltekst in de opdracht |
| `scene_art` | E-ART | basisplaat, vlak, schilderen, terugplakken, tellen; elke poging een nieuwe plaat |
| `comparative_qa` | E-ART | alle platen en het portret naast elkaar; gelijkenis alleen binnen het vlak |
| `layout` | E-BOOK | de boekvorm `v2`; ‘Zoek mee’ en ‘Samen praten’ uit het vergrendelde verhaal |
| `book_assemble`, `await_review`, `release` | E-BOOK | 24 pagina's; de mens krijgt ook de vraag om hardop te lezen |
| `feedback` | E-FB | één route erbij: het gezinsportret |

**Nieuwe standaarden** (allemaal `provisional`; een oude versie die alleen in het halve werk van ronde 5 staat, wordt
niet toegevoegd: maak meteen het hogere nummer):

| Bestand | Pakket |
|---|---|
| `intake_rules@1.2`, `personalization_rules@0.3` | E-IN |
| `length_profiles@0.2`, `editorial@1.1`, `counting_rule@1.0`, `manuscript_form@1.0` | E-STORY1 |
| `visual_checks@1.2`, `cover_checks@0.2` | E-VQA |
| `storyboard@0.2`, `prompt_template@2.0`, `cover_prompt@0.2`, `reference_prompt@0.2` | E-VIS1 |
| `story_brief@0.2` | E-BRIEF |
| `story_concept@1.1`, `writer_instructions@1.1`, `reviewer_instructions@1.1` | E-STORY2 |
| `back_pages@0.1` (‘Zoek mee’ en ‘Samen praten’) | E-BOOK |

**Taal.** Wat naar het beeldmodel gaat, is Engels. Wat een mens leest (kaart, manuscript, bevindingen,
samenvattingen), is Nederlands. Een document heeft voor elk van de twee een eigen veld; er wordt nooit een Nederlandse
zin in een beeldopdracht gezet.

**Woorden.** *Figuur*: een mens of dier in beeld; de baby en het huisdier tellen mee. *Ding*: een verhaalspul; de
knuffel is een ding, een set (de auto's van Noah) is één ding. *Plaat*: één dubbele bladzijde. Vaste sleutels in elk
document:

| Sleutel | Vorm |
|---|---|
| `figure_id` | `child`, `person:<id van de kaart>`, `pet`, `baby` |
| `thing_id` | `toy` (de knuffel van vraag 13) of `thing:1` … `thing:4` |
| `plate_key` | uit `rooms@0.1`, bijvoorbeeld `LIVING-ROOM-WHOLE-DAY`; `NONE-PAPER-DAY` = zonder kamer |
| bron | een `fact_id` van de analyse, of `fictitious` (‘verzonnen’). Het nummer van de vraag volgt uit het contract |

### 18.2 Alleen vragenlijst 1.2 (O1, E-IN)

`submit_questionnaire` leest de versie van `intake_contract` uit de gepinde standaarden (`default_pins()`, nu 1.2) en
vergelijkt haar met `payload["contract_version"]`. Een andere versie: `ValidationError` “Deze vragenlijst is versie
1.1. Nieuwe boeken gebruiken versie 1.2.” en de gebeurtenis `intake.refused`; er ontstaat geen project. Daarna pas
`check_intake_shape(payload, contract)` met precies die versie. Oude inzendingen, producties en profielen van 1.1
blijven leesbaar; er komt geen omzetting van 1.1 naar 1.2, want dan zou het systeem antwoorden verzinnen.

### 18.3 Intake en personalisatie (E-IN)

**De regels van `intake_rules@1.2`.** ‘Leeg’ = een toestand die in het contract `counts_as_answer: false` heeft
(`not_answered`, `unknown`, `not_applicable`), behalve `unknown` bij een veld met `unknown_counts`. Een veld waarvan de
voorwaarde (`ask_when`) niet geldt, is nooit leeg: het is niet gevraagd.

| Regel | In 1.2 | Gevolg |
|---|---|---|
| IV-01 | `child_name` leeg | STOP-VRAAG |
| IV-02 | `child_age` leeg; of `other` | STOP-VRAAG; of STOP-MENS zonder ‘toch doorgaan’ |
| IV-03 | `child_address_form` leeg, of `other` zonder `child_address_form_other` | STOP-VRAAG |
| IV-04 | `baby_phase` leeg | STOP-VRAAG |
| IV-05 | baby op komst en `child_informed` leeg | STOP-VRAAG |
| IV-06 | `sibling_kind` leeg; of `multiple_or_other` | STOP-VRAAG; of STOP-MENS zonder ‘toch doorgaan’ |
| IV-07 | vervalt: `usage_moment` bestaat niet meer; de regel staat er met `status: "retired"` en de reden | — |
| IV-08 | geen persoonskaart, of geen volwassene bij de kaarten; een kaart zonder `relation` of `called_by_child`; `relation = other` zonder `role`; een huisdier zonder `species`, of `other` zonder `role` | STOP-VRAAG |
| IV-09 | `parent_goal` leeg, of `other` zonder eigen woorden | geen vraag: het boek krijgt geen ouderdoel en het systeem vult er geen in (niet-verplicht, Standaard V2 deel 12) |
| IV-10 | de route (hieronder) | de route, of STOP-VRAAG, of STOP-MENS |
| IV-11 | een dubbelzinnige wens in `must_include` of `must_avoid` zonder bevestigde uitleg | STOP-VRAAG: leg de uitleg voor |
| IV-12 | ‘merkt er niks van’ naast een ander gevoel bij `child_feelings` | STOP-VRAAG: de antwoorden botsen (poort 1 van Standaard V2) |
| IV-13 | een veld met het uiterlijk van het kind, van een persoon of van het huisdier dat het contract verplicht noemt, is leeg | STOP-VRAAG: één vraag per figuur, met alle lege velden: kies uit de plaatjes (bij het kind mag ook ‘kies maar voor ons’). De haarkleur telt niet bij een kaal hoofd of een hoofddoek |
| IV-14 | gevoelige of onveilige vrije tekst | STOP-MENS (`sensitive_content`) |
| IV-15 | geen geldige bevestiging van het overzicht | geen productie |
| IV-16 | ander profiel of niet de nieuwste versie | weigeren |
| IV-17 | `no_book_may_tell` samen met `around_birth`; of de baby is geboren en iemand staat op zwanger | STOP-VRAAG |
| IV-18 | nieuw: het minimum voor een verhaal (`minimum_for_story` van het contract) | STOP-VRAAG |
| IV-19 | nieuw: een ander veld dat het contract verplicht noemt en waar geen regel hierboven over gaat, is leeg (bijvoorbeeld de maand van de geboorte, of met wie het bijzondere moment is) | STOP-VRAAG: één vraag met alles wat nog ontbreekt |

- IV-18: vraag 9 (`special_moment`), vraag 10 (`interests`) en minstens één van 11, 12 of 14. Weet het kind het nog
  niet, dan telt `parent_expected_reaction` als antwoord 14; alleen een knop bij gevoelens telt niet, want daar komt
  geen scène uit. Wat er ook ontbreekt, het blijft **één** vriendelijke vraag die alles noemt wat nog helpt, in gewone
  taal, met een voorbeeld.
- Antwoorden van de andere tak (een leeftijd van de baby bij een baby op komst, `birth_care_persons` buiten een boek
  over de geboorte) worden niet gebruikt en krijgen de markering `not_used`; er komt geen vraag over.
- Welke velden verplicht zijn, leest E-IN uit het contract (`required`, `ask_when`), nooit uit een eigen lijst met
  namen. Vult een ouder bij een kaart de bril of het gezichtshaar niet in en is dat veld niet verplicht, dan kiest
  code ‘geen’ (`chosen_by: engine`); de ouder ziet het op het gezinsportret.
- De stap zet bij elke persoonskaart `adult` (waar of niet waar). Volwassen zijn moeder, vader, oma, opa, tante, oom en
  ‘iemand anders’; broer en zus niet. De lijst staat in `intake_rules@1.2` (voorstel).
- ‘Zonder toch doorgaan’: voor een tweeling of een andere leeftijd maakt het systeem geen automatisch boek. Een
  besluit `resolve_open_decision` verandert daar niets aan; de melding zegt dat, en noemt de twee uitwegen (annuleren
  of een verbeterde vragenlijst). Doorgaan (`answers = {"<regel>": "proceed"}`) kan een mens alleen bij IV-10 en
  IV-14; de regels waarbij dat mag, staan in `intake_rules@1.2`.

**De route** (`choose_route`), een vaste sleutel met reden en de vragen waar zij op rust:

| Voorwaarde, van boven naar beneden | Route |
|---|---|
| geboren, `baby_age_months` 0 tot en met 3 | `newborn` |
| geboren, 4 tot en met 12 | `baby_joins_in` |
| geboren, `older_than_year` | STOP-MENS. Beslist een mens door te gaan (`resolve_open_decision`, `answers = {"IV-10": "proceed"}`), dan `baby_joins_in`, met de naam van die mens in de reden |
| op komst, `no_book_may_tell` | `news` (ook als `book_moment` leeg is) |
| op komst, `yes` of `no_parents_tell_first`, `book_moment = around_birth` | `around_birth` |
| op komst, `yes` of `no_parents_tell_first`, `book_moment = waiting` | `waiting` |
| anders (een leeg antwoord) | STOP-VRAAG |

Bij `no_parents_tell_first` staat in de route `parents_tell_first: true`: het boek gaat ervan uit dat het kind het
weet bij het voorlezen, en de brief zegt dat de ouders het eerst zelf vertellen.

**`personalization_analysis`** krijgt in plaats van `usage_route` en `family` (en `child` krijgt `length` erbij: de
richtwaarden van zijn leeftijd, letterlijk uit `length_profiles@0.2`, zodat de brief ze niet opzoekt):

```json
{"child": {"name": "Lucas", "age": 3, "age_profile": "age_3",
           "length": {"words_total": [200, 320], "longest_sentence": 12, "words_per_plate": [25, 40]}},
 "route": {"key": "waiting", "label": "Wachten", "reason": "…", "questions": [5], "parents_tell_first": false},
 "figures": [{"figure_id": "person:mama", "kind": "person", "called": "mama", "relation": "mother", "pregnant": true,
              "fact_ids": ["…"], "relation_label": "moeder", "adult": true,
              "appearance": [{"field": "hair_color", "key": "brown", "label": "bruin", "chosen_by": "parent", "reason": ""}],
              "image_words": "a woman with brown hair in a bun, light skin, no glasses, visibly pregnant"}],
 "toy": {"thing_id": "toy", "called": "Beer", "label": "bruine beer", "fact_ids": ["…"], "image_words": "a brown cuddly bear"},
 "minimum": {"special_moment": true, "interests": true, "one_of": ["laughs_about", "catchphrase"]},
 "exclusions": [{"fact_id": "F031", "kind": "hard", "text": "Niet over het ziekenhuis praten.", "words": ["ziekenhuis"]}]}
```

- `kind` = `child`, `person`, `pet` of `baby`. De baby staat er alleen in als hij geboren is. Wie niet op vraag 7
  staat, komt niet in beeld en krijgt geen figuur.
- De route staat al in `intake_normalized` (`route{}`), want daar zijn de besluiten van een mens bekend; de analyse
  neemt haar over. Elk onderdeel heeft een Nederlands `label` voor mensen en Engelse `image_words` voor
  beeldopdrachten, zodat een later pakket het contract niet nodig heeft.
- `image_words` bouwt code uit de vaste Engelse woorden van het contract (`image_words`), in een vaste volgorde. Vrije
  tekst van een ouder komt er nooit in. De woorden voor een relatie (`a man`, `an older woman`) en voor de baby staan
  in `personalization_rules@0.3`. Is ‘zwanger’ aangevinkt, dan eindigen ze met de vaste woorden voor een dikke buik uit
  dezelfde standaard (`visibly pregnant`). Dat is de enige plek waar een beeldopdracht iets over een zwangere buik zegt.
- **Wat niet mag** (`exclusions[]`, spec 02 §7.10): per wens uit `must_avoid` de soort en de woorden. `hard` = ‘noem X
  niet’, `measure` = ‘niet te veel X’, `tone` = ‘niet te spannend’. De vraag van IV-11 geeft per wens ook de soort en de
  woorden; `intake_validate` legt ze vast en de analyse neemt ze over. Code neemt alleen een woord over dat letterlijk in
  de tekst van de ouder staat, en een soort die niet klopt, telt als `hard`. Zonder woord toetst alleen de feitenlezer
  (H4). De brief geeft ze door aan de schrijver, de lezers, het storyboard en de kaft.
- **‘Kies maar voor ons’** kiest code, altijd op dezelfde manier: (1) hetzelfde veld van de eerste persoonskaart, als
  die keuze ook in de lijst van deze figuur staat; anders (2) `sha256(source + ":" + external_id + ":" + veld)` modulo
  de lengte van de lijst. `chosen_by` is dan `engine` en `reason` zegt waarom. Zo krijgen het portret en elke plaat
  dezelfde woorden. Het is een ontwerpkeuze en nooit een feit over het gezin.
- **De baby** ontwerpen wij: de huid van het kind, een klein beetje fijn haar, een effen crème pakje (voorstel). De
  ouder ziet de baby op het gezinsportret.
- PL-11 (neutrale route, geen verzonnen zorg) geldt als `child_feelings`, `feelings_observation`,
  `parent_expected_reaction` en `finds_difficult` geen van alle een inhoudelijk antwoord hebben. `special_moment` telt
  niet mee: dat is nu altijd gevuld en zegt niets over gevoel. PL-12 (voorleesvraag) staat uit in het verhaal; de
  vragen staan op ‘Samen praten’. PL-13 (losse verhaalfuncties) is vervangen door de zes vaste onderdelen van
  `editorial@1.1`. De andere regels houden hun betekenis.
- Het leeftijdsprofiel komt uit `length_profiles@0.2`: `age_2`, `age_3`, `age_4_5`.

### 18.4 De verhaalkaart (E-BRIEF en E-STORY2)

**E-BRIEF** maakt het raam. `story_brief` houdt zijn tien velden (de Story Bible en de afkeurcriteria gebruiken ze) en
krijgt `card_frame`:

```json
{"route": {"key": "waiting", "focus": "wat kan de baby nu al, en wat maak ik klaar?",
           "baby_in_book": "belly", "allowed": ["…"], "not_allowed": ["…"]},
 "lines": {"moment": {"required_from": ["F012"], "allowed": ["…"]}, "wants": {"allowed": ["…"]}},
 "personal_details": {"max": 3, "candidates": [{"fact_id": "F013", "label": "auto's", "question": 10}]},
 "figures": ["child", "person:mama", "person:papa"], "things_max": 4, "helps": ["F021"], "avoid": ["F030"]}
```

- `baby_in_book`: `belly` (op komst en ‘zwanger’ aangevinkt), `none` (op komst en niemand aangevinkt) of `baby`
  (geboren). Bij `news` mag de buik te zien zijn als stille aanwijzing, maar geen tekst en geen figuur benoemt hem
  voordat het kind het raadsel oplost (H3; voorstel).
- Per route staat in `story_brief@0.2` wat de baby kan en wat het boek niet mag. Voor een baby op komst: geen dag,
  geen naam die het kind nog niet kent, niet hoe de baby wordt, geen baby in beeld. `newborn`: slaapt, drinkt, huilt,
  kijkt; speelt niet mee. `baby_joins_in`: lacht en pakt iets vast (voorstel; een jeugdverpleegkundige kijkt het één
  keer na).
- **Merken.** De tekst en de kaart gebruiken de soortnaam: ‘bouwblokjes’, ‘een programma op tv’. De lijst met
  merkwoorden en hun soortnaam staat in `editorial@1.1` (`brand_words`, door mensen bijgehouden). Het feit bewaart wat
  de ouder schreef; `story_brief.brands[{fact_id, word, plain, use}]` zet de soortnaam ernaast. `use` is `plain`, tenzij
  een mens `keep` koos. Een merkwoord met `keep` is in de tekst geen bevinding. Staat een merkwoord letterlijk in
  `must_include`, dan wil de ouder het misschien echt terugzien: dat is een open beslissing voor een mens.
- **Een open beslissing** staat in `story_brief.open_decisions[{key, question, options[{key, label}], answer, decided_by,
  reason}]`, bijvoorbeeld `key = "brand:<woord>"` met de keuzes `keep` en `plain`. Is er een zonder antwoord, dan eindigt de
  stap `waiting_input` met reden `brief_open_decision` en dezelfde vragen in `status_detail`. Het antwoord is
  `resolve_open_decision` met `answers = {"brand:<woord>": "plain"}`; een antwoord op een vraag die er
  niet is, of een keuze die er niet bij staat, verandert niets: de stap noemt het in de melding en vraagt opnieuw. Per
  vraag telt het laatste geldige antwoord.

**De Story Bible uit 1.2** (`personalization_fields`; vervangt de tabel van §5.8):

| Story Bible (`personalization`) | Vraag | Regel |
|---|---|---|
| `child_first_name`, `child_age`, `child_pronouns` | 1, 2 | als §5.8 |
| `hair`, `eyes`, `skin_tone` | 3 | het Nederlandse label van het plaatje (“roodbruin, korte krullen”); ‘kies maar voor ons’ → leeg, en de keuze van de engine staat bij het personage als “ontwerpkeuze, geen feit” |
| `distinguishing_features` | 3 | alleen een bril (“ronde bril”); geen bril → leeg |
| `favourite_toy` | 13 | “Beer – bruine beer” |
| `interests` | 10 | één per regel |
| `companions` | 7 | per kaart “aanspreeknaam – relatie – uiterlijk”, met “zwanger” als dat is aangevinkt |
| `giver`, `dedication` | 18 | de woorden van de ouder: “van …” en “Voor …” |
| `occasion` | 5, 6 | een vaste Nederlandse zin per route |
| `wishes` | 17 | als §5.8, met alleen de bevestigde uitleg |
| `child_nickname`, `child_birthday`, `hometown`, `favourite_colour`, `favourite_animal` | — | leeg: niet gevraagd |

Wat geen veld heeft (kleding, bijzonder moment, humor, zinnetje, wat helpt, wat het kind lastig vindt), gaat als feit
met herkomst naar de brief. Elke figuur van `figures[]` wordt een `character` (de baby alleen als hij geboren is).
`field_destinations` in `story_brief@0.2` noemt elke sleutel van `intake_contract@1.2`.

**Wat een mens wijzigt, blijft.** De stap begint bij de huidige versie van een onderdeel en vult alleen zijn eigen
velden. Is een eigen veld het laatst door een mens veranderd (`created_by` van die versie begint niet met `engine:`), dan
blijft die waarde staan en noemt de stap het verschil met de vragenlijst (`outputs.kept_by_human`). Niets wordt
stilletjes teruggezet.

**De kaart**, één vorm voor de schrijver, de controles, de lezer en het Lab:

```json
{"card_no": 1, "title": "…", "subtitle": "…", "route": "waiting",
 "moment": {"text": "…", "sources": ["F012"]},
 "wants": {"text": "…", "sources": ["F012"]},
 "obstacle": {"text": "…", "baby_role": "…", "sources": ["F003"]},
 "invents": {"text": "…", "sources": ["fictitious"]},
 "adult_comes": {"who": "person:mama", "text": "…", "sources": ["F021"]},
 "joke": {"text": "…", "spreads": [1, 4, 8], "sources": ["F015"]},
 "ending": {"image": "…", "last_sentence": "…", "sources": ["fictitious"]},
 "things": [{"thing_id": "thing:1", "name": "auto's", "words": "a set of four small wooden toy cars", "count": 4, "small": true,
             "sources": ["F013"]}],
 "personal_details": ["F013", "F015"],
 "pages": [{"spread_no": 1, "room": "living_room", "view": "whole", "distance": "far", "light": "day",
            "who": ["child", "person:mama"], "things": ["thing:1"], "baby": "", "action": "…", "feeling": "…", "hook": "…"}]}
```

`small` = past in de mond van een baby; de schrijver zegt het, bij twijfel `true`. `baby` = `""` (geen baby op deze
plaat), `awake` of `asleep`.

`story_concept.content` = `{cards[], code_checks[{card_no, check, severity, detail}], reader{verdicts[{card_no, joke,
baby_role, fits_rooms, reason}], choice, reason}, chosen, plates[{spread_no, plate_key, reason}], available[],
similarity[{card_no, project_id, overlap}], compared_with, rounds}`. Elk oordeel van de lezer is `yes`, `no` of
`unknown`. Er is geen cijfer.

**De stap `story_concept`:**

1. Welke platen mogen: mock alle van `rooms@0.1`; live alleen de vrijgegeven kamerplaten
   (`backend.rooms.released_plates()`), en papier altijd. De lijst staat in het document (`available`), niet in de
   invoer van de stap: een nieuwe kamerplaat maakt een lopend verhaal niet verouderd, en een ingetrokken plaat merkt
   `references ''`. Kan er live geen boek mee (`choose_views` met acht vrije wensen geeft problemen), dan `blocked`
   `master_missing` met de namen van de ontbrekende platen, vóór de eerste betaalde vraag.
2. Eén vraag aan de rol `writer` (`story_concept`): drie kaarten die echt van elkaar verschillen.
3. `card_problems` per kaart (code): de vorm en acht bladzijden; de route van de brief; elke bron bestaat; `moment`
   rust op een antwoord van vraag 9, 10, 14 of 15; `adult_comes.who` is een volwassene van vraag 7; de grap op drie
   verschillende bladzijden; hooguit 3 persoonlijke details, 4 dingen (met de knuffel) en 4 figuren per bladzijde;
   de kamers kunnen (`choose_views` zonder problemen), en daarna per bladzijde `plate_problems` (§18.5) met de kijkhoek
   die code koos: zo valt een kaart af waarin de baby slaapt op een plaat zonder bedje; geen verboden zin; twee platen
   achter elkaar met dezelfde kijkhoek hebben niet dezelfde handeling.
4. **Lijkt het te veel op een eerder boek?** Alleen code: de woorden van de kaart (zonder namen en stopwoorden) naast
   de gekozen kaart van elk ander project van dezelfde soort (mock of live) waarvan een productie is goedgekeurd.
   Boven de drempel valt de kaart af. De drempel is een HYPOTHESE in `story_concept@1.1`. In mock is het alleen een
   signaal, want de proefkaarten komen uit een vaste bank. De eerdere kaarten gaan nooit naar een model.
5. Kaarten met een probleem: één keer opnieuw vragen, met de redenen, alleen voor die kaarten. Blijft er geen goede
   over: `blocked` `editorial_not_passed`.
6. Een aparte lezer (rol `editor`, taak `story_choice`) krijgt de goede kaarten zonder te weten wat code vond, en
   kiest op drie punten: de grap, de rol van de baby, passen de platen in de vaste kamers. `no` of `unknown` op één
   punt = die kaart valt af. Kiest hij er geen, dan één keer drie nieuwe kaarten met zijn redenen; daarna `blocked`
   `editorial_not_passed`.
7. `plates` = de keuze van `choose_views` voor de gekozen kaart, met de reden bij elke afwijking van de wens. Vanaf
   hier ligt per bladzijde de `plate_key` vast.

### 18.5 Het manuscript (E-STORY1 en E-STORY2)

- `manuscript.spreads[]` = `{spread_no, text, no_text_reason, image_requirement, emphasis[{text, kind}],
  plate{plate_key, room, view, distance, light, who[], things[], baby, action, hook}}`. De schrijver levert `text`,
  `emphasis`, `who`, `things`, `baby`, `action` en `hook`. `plate_key`, `room`, `view`, `distance` en `light` zet code
  erin, uit `story_concept.plates`; de schrijver kan ze niet wijzigen. `things[]` van de gekozen kaart gaat ongewijzigd
  mee op het hoogste niveau van het manuscript.
- **Wie en wat er op een plaat staat**, toetst één functie (`plate_problems`), voor de kaart, de tekst (`code_checks`,
  blokkerend) en een `brief_change`: elke figuur en elk ding bestaat en staat er één keer; hooguit 4 figuren; `baby` is
  gevuld als de baby in `who` staat en anders leeg; geen baby voor de geboorte; `asleep` alleen in een kijkhoek met een
  vlak `cot`.
- `manuscript_lock.spreads[]` neemt `emphasis` en `plate` over en `manuscript_lock.things` de dingen. Het storyboard
  en de opmaak lezen alleen de vergrendeling, nooit de kaart. Verschilt `plate{}` van dezelfde bladzijde in de vorige
  vergrendeling, dan telt die bladzijde in `impact.change_kinds` minstens als `action`, ook als de lezer `wording` zei:
  dat rekent `build_lock` uit. Het storyboard vraagt die brief dan opnieuw (§5.9).
- **Vergrendelen na een besluit van een mens.** Wat een mens aanvaardde of onterecht noemde, en `accept` bij twijfel over
  het thema, geeft `waived_findings` als lijst. De labels en dat besluit zijn invoer van `manuscript_lock`; `passes`
  telt die bevindingen niet meer mee en de vergrendeling bewaart de lijst in `waived[{finding_id, label, actor,
  reason}]`. Elke rij in `qa_results` over de tekst heeft daarom `evidence.finding_id` (bij een codecontrole
  `code:<check>:<bladzijde>`).
- **Vorm:** altijd precies 8 verhaalplaten met tekst (`manuscript_form@1.0`: platen zonder tekst staan uit); gekrulde
  tekens zoals in Standaard V2: ‘Kijk!’, auto’s, ’s avonds. Een taalmodel schrijft vaak rechte tekens. Daarom zet
  E-STORY2 ze met `tidy_quotes` om vóórdat een versie wordt vastgelegd, dus vóór elke controle; daarna verandert er
  niets meer. Een recht teken dat er dan nog staat, is een blokkerende code-bevinding.
- **Lengte** (`length_profiles@0.2`), richtwaarden; erbuiten is een signaal en nooit een reden om af te keuren:

| Profiel | Woorden in totaal | Langste zin | Woorden per plaat (afgeleid) |
|---|---|---|---|
| `age_2` | 150–250 | 10 | 19–31 |
| `age_3` | 200–320 | 12 | 25–40 |
| `age_4_5` | 280–380 | 15 | 35–48 |

  Ter controle, geteld met `counting_rule@1.0` op Standaard V2 deel 9 en 10: Lucas 28, 32, 33, 27, 26, 40, 24, 21 =
  231 woorden, langste zin 8; Noah 29, 34, 23, 37, 29, 32, 29, 35 = 248 woorden, langste zin 10. Een test pint deze
  getallen.
- **Past het?** `fit_problems(spreads)` gebruikt `measure_story` (plaat 1 met `opening=True`). Past een tekst niet,
  dan is dat blokkerend, en de melding zegt hoeveel regels korter hij moet. Nadruk die niet letterlijk in de tekst
  staat, is ook blokkerend.
- **Verboden zinnen** (`editorial@1.1`): ‘krijgt een idee’, ‘voor altijd’, ‘vol liefde’, ‘het mooiste avontuur’, ook
  in een andere verbuiging of met hoofdletters. Blokkerend. **Namen:** de naam van het kind, de aanspreeknamen, de
  knuffel en het huisdier precies zoals opgegeven. Een woord met een hoofdletter midden in een zin dat er bijna op
  lijkt en zelf geen naam uit het gezin is, is blokkerend; aan het begin van een zin is het een signaal, want daar kan
  het een gewoon woord zijn. Een onbekend woord met een hoofdletter midden in een zin is een signaal voor de
  feitenlezer. Een vraag aan het luisterende kind in het
  verhaal is een signaal.
- **Merken:** een woord uit `brand_words` in de tekst is een signaal van de code en een bevinding (`major`) van de
  feitenlezer.
- **De zes onderdelen**, de drie lachplekken en de themavervangingstest zijn poorten (`editorial@1.1`).
- **Altijd een blokkade:** beschamen (`N1`), liefde als beloning (`N2`) en een beloofde oplossing of een medische claim
  (`N3`). Een mens kan die, net als `H1` … `H5`, niet aanvaarden, alleen als onterecht aanmerken (deel 12, antwoord 8 bij
  specificatie 02).

**Vijf controles, in elke ronde allemaal.** Er zijn maar twee herschrijvingen; daarom gaan alle controles door, ook
als de code al iets vond. Alleen een tekst met een kapotte vorm gaat niet naar de lezers (dat is een mislukt antwoord,
geen versie).

| Controle | Wie | Krijgt | Taak | Geeft |
|---|---|---|---|---|
| 1 code | `code_checks`, `fit_problems` | alles | — | lengte, past het, verboden zinnen, namen, vorm |
| 2 feitenlezer | rol `editor` | de tekst **en** de antwoorden, route, brief, wat niet mag | `facts_reading` | H1–H5, de PL-toetsen, criterium 5, de uitsluitingen, de babyfase, geen belofte en geen medische claim, `image_requirement` per plaat |
| 3 verse lezer | rol `editor` | alleen titel, tekst en leeftijd | `fresh_reading` | waar gaat het over, wat wil het kind, drie lachplekken met een letterlijk stukje, haperende zinnen, de zes onderdelen, criteria 1, 2, 3, 4 en 6 |
| 4 themavervangingstest | rol `editor` | alleen de tekst en het thema | `theme_test` | vervang de baby door een nieuwe hond: `functional`, `doubt` of `decorative`, met wat er dan niet meer klopt |
| 5 hardop lezen | een mens, bij de eindcontrole | het hele boek | — | §18.11 |

- Een lezer weet nooit dat er een eerdere versie was en krijgt nooit het oordeel van een andere lezer. Vanaf de tweede
  versie volgt **na** die onafhankelijke lezingen één aparte vraag (`followup_reading`): per eerdere bevinding
  `resolved`, `partly` of `not`, en per herschreven bladzijde wat er veranderde (`change_kinds`).
- **Wat elke lezer teruggeeft** (vaste vorm; E-STORY1 controleert en stelt samen, E-STORY2 vraagt):

| Taak | Antwoord |
|---|---|
| `facts_reading` | `hard[{rule, verdict, spread_no, quote, why}]` met elke regel één keer: `H1` … `H5`, `N1` (beschamen), `N2` (liefde als beloning), `N3` (beloofde oplossing of medische claim); `criteria[{criterion: 5, verdict, passages[]}]`; `pl_checks[{rule, verdict, why}]`; `findings[]`; `image_requirements[{spread_no, text}]` |
| `fresh_reading` | `about`, `child_wants`, `laugh_places[{spread_no, quote}]`, `stumbles[{spread_no, quote, why, severity}]`, `explaining[{spread_no, quote}]` (elke zin die uitlegt in plaats van laat zien), `parts[{part, verdict, spread_no, quote}]` met elk onderdeel 1 … 6 één keer; `criteria[]` voor 1, 2, 3, 4 en 6; `findings[]` |
| `theme_test` | `what_changes`, `outcome`, `passages[]`, `why` (het thema en de vervanging, ‘een nieuwe hond’, zet code erbij) |
| `followup_reading` | `previous_findings[{finding_id, outcome, why}]`, `change_kinds[{spread_no, kind, element}]` |

  `verdict` is `yes` (het klopt), `no` of `unknown`; bij criteria `good`, `sufficient`, `insufficient` of `unknown`.
  `findings[]` = `{subject, spread_no, quote, observation, severity, suggestion}`. Een `quote` die niet letterlijk in
  de tekst staat of een onderdeel dat ontbreekt, maakt het antwoord onbruikbaar (`reading_problems`): dezelfde vraag
  nog eens met het volgende nummer, hooguit `failed_output_attempts` keer in totaal (§6.3 punt 1).
- **`assemble_review`** maakt daar één `editorial_review` van, zonder model: de vorm van §2.3 met `facts_reading{}` en
  `fresh_reading{}` (de antwoorden zoals gegeven) erbij. Elke bevinding krijgt een nummer `v<versie>-<nr>`. ‘Nee’ en
  ‘weet niet’ worden een bevinding (hieronder). Een vorige blokkerende bevinding die `partly` of `not` is, staat weer
  open met haar oude nummer. `outcome` en `revision_scope` rekent code uit.
- **‘Weet niet’ is nee.** Een harde regel (`H1` … `H5`, `N1` … `N3`) met `no` of `unknown` is een `blocker`. Een
  onderdeel met `no` of `unknown`, een criterium `insufficient` of `unknown`, een PL-toets met `no` of `unknown`, minder
  dan drie lachplekken op verschillende bladzijden, meer dan één zin uitleg op een bladzijde, geen antwoord op ‘wat wil
  het kind’, en `decorative` of `doubt` worden een bevinding van minstens `major`. Een haperende zin krijgt de ernst die
  de lezer geeft: `major` of `polish`. `passes` kijkt alleen naar bevindingen; er is geen totaalscore.
- **Terug naar de schrijver:** alleen de bladzijden met een blokkerende bevinding; een bevinding over het hele verhaal
  (te weinig lachplekken, thema) wijst de lezer aan op de bladzijden waar het moet gebeuren, anders gaan alle
  bladzijden terug. Na de derde versie sinds de laatste vergrendeling of het laatste besluit van een mens over deze stap
  (wat later is): is er alleen nog `doubt` over het thema, dan `blocked` `needs_human_decision`
  met `cause = 'theme_doubt'`; anders `editorial_not_passed`.
- `qa_results` en `findings[].subject`: de onderwerpen van §5.6, met erbij `N1` … `N3`, `laugh_places`, `child_wants`,
  `stumble`, `explaining`, `pl_check`, `part:1` … `part:6`, `forbidden_phrase`, `brand`, `names`, `plate`, `text_fits` en
  `emphasis`.

### 18.6 Het storyboard (E-VIS1)

- De stap leest de vergrendeling, `personalization_analysis.figures` en `rooms@0.1`. Kamer, kijkhoek en licht komen
  uit de vergrendeling. Het model krijgt per bladzijde de tekst, de plaat, de vlakken (`paint_zones`) en plekken
  (`spots`) van die kijkhoek met hun sleutels, en de vorige brief.
- `storyboard.content` krijgt erbij: `outfits[{figure_id, words, pyjama_words, sources[]}]` (Engels), `things[]` (uit
  de vergrendeling) en `plates[{scene_id, plate_key, zones[], who[], things[], baby}]`: de vergrendelde plaat plus wat een
  mens daarna vroeg. Een brief wordt altijd aan dit item getoetst. De kleren worden één keer bedacht en blijven daarna
  gelijk; bij het kind volgen ze vraag 4 (`clothing`). Een later storyboard vraagt ze alleen opnieuw voor een nieuwe
  figuur of na een opmerking over de kleren (`about = "clothes"`, §18.8 en §18.12).
- **Hoe iemand eruitziet en wat hij op deze plaat draagt, zet code in de brief**, nooit het model: `words` =
  `figures[].image_words`, letterlijk; `outfit` = de Engelse woorden bij `clothing`. `book` geeft `outfits[].words`,
  `pyjama` geeft `outfits[].pyjama_words`, en `sleeping_bag` geeft de vaste woorden uit `storyboard@0.2`; die laatste
  geldt alleen en altijd voor een slapende baby. De kaft (`cover_brief.figures[]`) en het portret (`reference_plan`)
  krijgen dezelfde velden. De beeldopdracht en de controle gebruiken alleen `words` en `outfit`, nooit `name`.
- **De scènebrief** (`scene_brief@scene:N`), waar hij afwijkt van §5.3:

```json
{"plate": {"plate_key": "LIVING-ROOM-WHOLE-DAY", "room": "living_room", "view": "whole", "distance": "far", "light": "day"},
 "time_and_location": {"entity_id": 7, "name": "Woonkamer", "time_of_day": "day"},
 "characters_and_poses": [{"figure_id": "child", "entity_id": 3, "name": "Noah", "adult": false, "words": "…", "zone": "rug",
    "clothing": "book", "outfit": "…", "action": "…", "emotion": "…", "body_language": "…", "gaze": "…", "asleep": false}],
 "out_of_frame": [{"figure_id": "person:papa", "reason": "…"}],
 "framing": {"distance": "far", "angle": "…", "composition": "…"},
 "props": [{"thing_id": "thing:1", "entity_id": 9, "name": "auto's", "words": "…", "count": 3, "zone": "rug", "role": "…", "origin_spread": 1}],
 "locked_elements": ["…"], "intended_changes": ["…"], "negatives": ["…"], "summary_nl": "…"}
```

  `text_safe_zone` = `taxonomy.V2_TEXT_ZONE`, met `quiet_zone_right` 30, `fold_zone` 46–54 en `edge_margin_mm` 10.
  `layout_type` is altijd `TEXT_PLUS_ART`, `render_mode` `ARTWORK_ONLY`, `accent_brief` `null`. `differs_from`
  vervalt. De vrije tekst (handeling, houding, blik, compositie) is Engels; `summary_nl` is Nederlands en gaat naar
  `scene_versions.illustration_brief`.
- **`brief_checks`** (code), naast wat uit §5.3 blijft gelden: elke `zone` bestaat in deze kijkhoek; elke figuur en
  elk ding van het plaat-item staat erop en niemand anders; hooguit 4 figuren; elk ding uit de lijst van het
  boek; één handeling per figuur; `clothing` is `book` of `pyjama`, en `sleeping_bag` alleen en altijd bij een slapende
  baby; `asleep` is gelijk aan het plaat-item; geen baby voor de geboorte; geen woord over een zwangere buik in de vrije
  tekst (die woorden zet code). Een ding van deze plaat onder de kleren, zoals de bal van Lucas, mag: dat is spelen.
  **Veilig slapen:** slaapt de baby, dan op de rug, in een slaapzak, alleen, in het eigen bedje (het vlak `cot`), met
  geen enkel ding in dat vlak; geen klein ding (`small`) in het vlak van de baby, wakker of slapend.
- **`book_checks`** (code, over alle acht): `view_problems` (hooguit 2 kamers, 3 zonder kamer, 3 keer dezelfde
  kijkhoek achter elkaar), en bij dezelfde kijkhoek achter elkaar een andere handeling; hooguit 4 dingen in het boek;
  de kleren gelijk. Dit vervangt de oude eis dat de camera altijd verschilt.
- **Een andere kamer na een opmerking van een mens** (`brief_change`): het model mag voor die bladzijde een wens geven
  (`view_wish`); code kiest met `choose_views`, met de zeven andere platen als vaste keuze, en weigert wat de grenzen
  breekt. Vraagt de mens om een ander gezinslid of een ander ding, dan mag het model voor die bladzijde ook `who` en
  `things` geven, uit het gezin en de dingen van het boek; `plate_problems` keurt ze. Het nieuwe plaat-item staat in
  `storyboard.plates`; de vergrendeling verandert niet.
- **Entiteiten:** per gebruikte kamer één `location` (Nederlands label, `room` in de notities) en per ding één
  `object`. Er komen geen locatiebeelden per project meer.
- **De kaft:** `cover_brief@cover` heeft de velden van spec 03 §7.3, met `figures[{figure_id, adult, words, clothing,
  outfit, …}]` en `things[]` zoals hierboven. Titel en ondertitel staan erin voor de opmaak en voor de controle, niet voor de beeldopdracht.
- `used_zones(brief, view)` geeft de vlakken en plekken die op deze plaat gebruikt worden. Daaruit maakt `build_mask`
  het masker; de compiler en `scene_art` gebruiken allebei deze ene functie.

### 18.7 De beeldopdracht (E-VIS1)

- **`prompt_template@2.0`** is Engels en kort. Vaste volgorde: (1) het stijlblok uit `style_profile@0.1`, letterlijk,
  alleen de zinnen die voor dit soort beeld en dit licht gelden; (2) de taak: beeld 1 is de goedgekeurde schildering
  van de kamer, schilder alleen de genoemde mensen en dingen, alleen in het witte deel van het masker, met zachte
  schaduw binnen dat deel, en laat de rest zoals het is; (3) de voorbeelden en waar elk voor dient; (4) de vakken
  hieronder; (5) het aantal: precies deze figuren, niemand anders.
- De vaknummers van V1.1 blijven, zodat correcties en controles ernaar kunnen verwijzen. Wat vervalt, vervalt
  helemaal:

| Vak | In 2.0 |
|---|---|
| P01 titel, P02 bladzijdenummer, P11 verhaaltekst | **vervallen.** Titels, nummers en Nederlandse zinnen in een beeldopdracht lokken letters in beeld uit. De tekst gaat wel naar de controleur (vraag 11) |
| P03 | de geordende voorbeelden (`reference_roles@0.2`), elk met één zin waar het voor dient |
| P04 | leeftijd, wat de baby kan of dat hij er nog niet is |
| P05 | wie (`words`), in welke kleren (`outfit`), waar (de Engelse woorden van het vlak), één handeling, houding, blik, dingen met hun aantal, afstand en compositie |
| P06 | wat er anders is dan op de vorige plaat; eerste plaat: `NONE (FIRST PLATE)` |
| P07 | wat gelijk blijft: gezichten, haar, bril en maten van het portret, de kleren die hierboven staan, de dingen van de vorige plaat op hun plek |
| P08 | de Engelse beschrijving van de kijkhoek uit `rooms@0.1` |
| P09 ornament, P10 tekstmodus | **vervallen:** altijd geen ornament en nooit letters; dat staat al in het stijlblok |
| P12 | wat niet mag, uit `negatives` en de vaste zinnen voor veilig slapen als de baby op de plaat staat |

- De regel ‘de prompt bevat de vergrendelde tekst letterlijk’ uit §5.2 vervalt. Ervoor in de plaats: geen enkele zin
  van het verhaal, de titel of een naam tussen aanhalingstekens staat in een beeldopdracht
  (`test_prompt_contains_no_story_text`). De exacte tekst controleert de opmaak (§5.2, de andere rijen).
- **Geen namen.** Een figuur heet in een beeldopdracht naar zijn vaste Engelse woorden (`the child`, `the woman with brown
  hair in a bun`), nooit naar zijn naam. Dat lokt geen letters uit, en de naam van een kind gaat zo niet naar een
  beelddienst.
- **Eén poort voor alle vrije tekst** die een model of een mens aan een opdracht toevoegt (handeling, houding, blik,
  compositie, kleren, de woorden voor een ding, een correctie, `evidence.fix` van de kijker): Engels, zonder
  aanhalingstekens, zonder een stuk van het verhaal of de titel, zonder merk en zonder naam uit het gezin. Een tekst van
  minder dan vier woorden (een korte titel, een naam, een merk) wordt als geheel gezocht, een langere per vier woorden
  achter elkaar. Een naam telt als heel woord met zijn hoofdletter: “Bunny” wordt geweigerd, “a cuddly bunny” niet. De
  woordenlijst waaraan code een Nederlandse zin herkent, staat in `prompt_template@2.0`.
  Wat er niet door komt, is bij een brief een bevinding van `brief_checks` en bij het samenstellen een
  `PromptCompileError`; er wordt nooit stilletjes iets weggelaten. De poort is één functie (`free_text_problems`), en
  elke `compile_*` houdt aan het eind de hele opdracht nog eens naast `never_in_prompt`. Titel, teksten en namen leest de
  stap alleen voor deze poort; ze staan niet in haar invoer, want ze veranderen geen opdracht (§18.14).
- **Een correctie die terugkomt.** Vraagt een latere poging om precies dezelfde correctie, dan staat zij één keer in de
  opdracht en telt `prompt_manifest.corrections[]` in `times` hoe vaak zij is gevraagd. Zo verschilt het manifest en komt
  er echt een nieuwe poging; zonder die telling zou de runner `scene_art` overslaan als ‘niets veranderd’.
- **Een opmerking van een mens** (een reden bij het portret, een opmerking bij een beeld) is Nederlands en gaat nooit
  letterlijk naar de schilder. `image_note` vraagt de rol `storyboard` om er één tot drie korte Engelse opdrachten van te
  maken, elk met een vak, en haalt het antwoord door dezelfde poort. De woorden van de mens blijven ernaast bewaard. In
  mock is het antwoord één vaste Engelse zin met de eerste acht tekens van de sha256 van de opmerking: een andere
  opmerking geeft zo een andere opdracht.
- **Gevolg:** een andere titel of een andere formulering verandert geen enkele beeldopdracht. Het beeld blijft dan
  staan (dit beantwoordt O-22 en D26). `prompt_manifest.spread.spread_sha256` verandert wel; `scene_art` stelt daarom
  de vragen van §18.10 opnieuw met de nieuwe tekst, zonder nieuw beeld. Alleen een ‘nee’ geeft een nieuwe poging.
  `keep_image_on_slot_change` blijft bestaan en doet voor V2 niets.
- `prompt_manifest` krijgt `plate{plate_key, sha256, is_mock, light, zones[], mask_sha256}` en `style{version, sha256,
  sentences[]}`; `slots` noemt alleen de vakken die er zijn. De plaat leest de compiler uit `reference_plan.plates`;
  het masker rekent hij uit de vlakken, daar zijn de bytes van de plaat niet voor nodig. Een open plaatshouder, een
  onbekend vlak, een voorbeeld zonder bestand of een portret dat geen mens heeft goedgekeurd = `PromptCompileError`.
- **Volgorde van de voorbeelden:** de basis is altijd beeld 1 en gaat als `base_image` mee, niet nog eens als los
  voorbeeld (ze staat in `manifest.plate`, niet in `manifest.references`). De losse voorbeelden tellen door vanaf
  beeld 2: portret, stijl, opmaak, dingen op deze plaat, vorige goede plaat. Zonder basis (kaft, voorwerp) telt het
  eerste voorbeeld als beeld 1. Er zijn twee stijlvoorbeelden, elk een eigen master: `VIS-S02` (Noah pagina 1) voor een
  hele kamer en `VIS-S03` (Noah pagina 3) voor dichterbij. Code kiest er één met `distance` van de kijkhoek; de kaft
  gebruikt dichterbij.
- **De kaft** (`cover_prompt@0.2`): 1:1, zonder basisplaat, met het portret en de dingen als voorbeeld, zonder
  letters, zonder de zin over de lege linkerkant, met rust bovenin voor de titel.
- **Portret en voorwerpen** (`reference_prompt@0.2`): zie §18.8.

### 18.8 Voorbeelden en het gezinsportret (E-REF, O1)

**`references ''`** (het plan):

1. Kiest per gebruikte `plate_key` de plaat: live de vrijgegeven versie (`resolve_plate`), in mock een proefkamer die
   als referentie `MOCK-<plate_key>` (rol `location`, `is_mock = 1`) wordt bewaard. Masters in mock: `MOCK-VIS-S02`,
   `MOCK-VIS-S03`, `MOCK-VIS-L02`. Elke plaat wordt hier gemeten met `paper_problems` (vraag 3 en 5: links leeg, de kleur
   van het papier). Die zone schildert niemand: zakt de kamerplaat daar zelf, dan zakt elke poging. Ontbreekt er live een
   master of een plaat, of zakt een plaat, dan `blocked` `master_missing` met precies welke en waarom, vóór het eerste
   betaalde beeld.
2. `reference_plan.references`: eerst per ding `OBJECT-TOY` en `OBJECT-1` … `OBJECT-4` (rol `object`, 1:1, 1K), dan
   `FAMILY-PORTRAIT` (rol `character`, 2:1, de maat van de platen). Losse bladen per personage vervallen: het portret
   toont iedereen van top tot teen.
3. `reference_plan.plates[{plate_key, sha256, is_mock, scene_ids[]}]`. Het item van het portret heeft ook `plate_key`
   (`NONE-PAPER-DAY`), `figures[{figure_id, adult, words, outfit}]` van links naar rechts en `names[]`. De nummers van de
   gebruikte platen en masters staan in `sources` van het document, niet in de inhoud.

**Volgorde.** De runner doet de voorwerpen eerst en het portret als laatste; `ref:FAMILY-PORTRAIT` hangt af van alle
andere `ref:`-stappen (`pipeline.dependencies`, O1). Zo staat de goede knuffel op het portret en ziet een mens alles
in één keer.

**Een voorwerp** (`ref:OBJECT-…`): één klein beeld op crème papier, gecontroleerd zoals §18.10 zegt, daarna
`provisional`. Deze voorbeelden komen niet in het boek. Ze zijn nodig omdat elk verhaalspul een goedgekeurd voorbeeld
moet hebben; het zijn er hooguit 4 per boek, naast de 10 beelden van Standaard V2.

**Het portret** (`ref:FAMILY-PORTRAIT`): op papier (`paper_plate`), met het vlak van `NONE-PAPER-DAY`, dezelfde weg
als een plaat (§18.9). Iedereen van top tot teen, in de kleren van `storyboard.outfits`, met de knuffel in de hand van
het kind en het huisdier erbij. De baby alleen als hij geboren is, in de armen van de eerste persoon. Volgorde van
links naar rechts, door code: eerste persoonskaart, de baby, het kind, tweede en derde persoonskaart, het huisdier.
`names[]` volgt die volgorde met de aanspreeknamen; heeft de knuffel een naam, dan staat er “Lucas met Beer”.
De engine geeft het portret nooit een status (§17.5): het blijft `candidate`, ook na een mislukte poging, want dan komt
er een nieuwe versie. Alleen een mens zet het op `approved` of `rejected`. Een voorwerp wordt `provisional` na
een geslaagde controle. Een mislukte poging blijft `candidate` (haar beoordeling en bevindingen zeggen dat zij zakte) en
wordt pas `rejected` als een latere versie is geslaagd: een afgekeurd voorbeeld en zijn bestand komen nooit terug, en dan
kon een mens die poging niet meer aanvaarden.

**Wachten op een mens.** Is het portret door de controle, dan eindigt de stap `waiting_input` en wordt de productie
`needs_input` met reden `brief_open_decision` (de sleutel blijft, want de database kent alleen deze; het label wordt
“Er is een beslissing nodig voordat we verder kunnen”). `status_detail`:

```json
{"step_key": "references", "scope": "ref:FAMILY-PORTRAIT", "waiting_for": "family_portrait", "reference_id": 41, "image_id": 118,
 "objects": [{"ref_key": "OBJECT-TOY", "reference_id": 39, "image_id": 116, "name": "Beer"}],
 "questions": [{"question_key": "family_portrait", "text": "…", "options": ["approve", "change"]}]}
```

Het antwoord is `decide(kind="resolve_open_decision", actor=<een mens>, reason=…, data={"step_key": "references",
"scope": "ref:FAMILY-PORTRAIT", "answers": {"choice": "approve" | "change", "reference_id": 41, "note": "…",
"about": "image" | "clothes" | "looks", "change_refs": ["OBJECT-TOY"]}})`, in één transactie (O1):

- `approve`: het portret **en** de genoemde voorwerpen worden `approved` door die mens (`set_reference_status_in`), de
  stap terug naar de start, de productie `queued`. De stap loopt nog één keer, ziet de goedkeuring en is klaar zonder
  aanroep. Dat geldt alleen zolang de opdracht dezelfde is: elke versie bewaart in `generation_settings["plan_sha256"]`
  de sha256 van haar plan-item en van de voorwerpen die zij toont. Is een van die twee veranderd (andere kleren, een
  andere knuffel), dan telt de oude goedkeuring niet en komt er een nieuw portret.
- `change`: een reden (`note`) is verplicht. Staan er `change_refs`, dan worden die voorwerpen `rejected` en hun
  stappen verouderd; anders wordt het portret `rejected`. `about` zegt waar het over gaat:
  - `image` (als er niets staat): hoe het beeld getekend is. De volgende poging krijgt de reden als extra opdracht, in
    het Engels (`image_note`, §18.7).
  - `clothes`: andere kleren. Dan veroudert ook `storyboard`: dat neemt het besluit als invoer, bedenkt de kleren
    opnieuw, en daarna volgen het plan en het portret. Zo dragen het portret en elke plaat hetzelfde.
  - `looks`: ander haar, een andere huid of een andere bril dan in de vragenlijst staat. Dat wordt geweigerd met de
    melding dat er een verbeterde vragenlijst nodig is; die antwoorden zijn de vaste woorden voor elke plaat.
  Er begint een nieuw venster van 3 pogingen.
- Geweigerd: een ander `reference_id` dan het portret dat nu ligt (iemand anders was eerder), een naam die met
  `engine:` begint, `change` zonder reden, `change_refs` bij `approve`, `about` bij `approve` of samen met `change_refs`.

De invoer van `ref:K` bevat daarom ook de besluiten die K raken: bij het portret alle besluiten voor deze scope, de
status van het geldende portret en de voorwerpen; bij een voorwerp alleen de besluiten waarin het bij `change_refs`
staat. Ook `reference_changes` voor K uit elk `revision_plan` van deze productie horen erbij (§18.12). Een versie geeft
antwoord op zo'n verzoek als haar `generation_settings["answers_change"]` het nummer van dat document heeft; een oudere
versie geldt dan niet meer, ook niet als een mens haar eerder goedkeurde. In mock geldt hetzelfde wachtmoment: een
proefproductie keurt zichzelf niet goed. De tests en de demo gebruiken een herkenbare voorbeeldnaam.

### 18.9 Eén plaat maken (E-ART)

1. `prompt_manifest` van X lezen; de plaat ophalen (`resolve_plate`) en het vlak nog eens opbouwen (`used_zones`,
   `build_mask`). Is de kamerplaat een andere dan in het manifest of is zij ingetrokken, dan is het plan oud: `stale` voor
   `references ''`, geen aanroep. Klopt alleen het masker niet, dan `stale` voor `prompt_compile X`, ook zonder aanroep.
   Daarna `base_image(plaat, maat)`.
2. `ImageRequest(task="scene_art", prompt, references, aspect_ratio="2:1", image_size, base_image, mask)` naar de rol
   `illustrator`.
3. `paste_back(basis, antwoord, masker)`. Alleen het **teruggeplakte** PNG-bestand wordt een beeld van het project;
   het ruwe antwoord van de dienst blijft in het grootboek, byte voor byte. Kent de dienst geen 2:1 (Google), dan zegt
   `content_box` in het antwoord welk deel gevraagd was; `paint_image` snijdt dat er eerst uit (nooit vergroten of uitrekken). `changed_outside` moet 0 zijn, anders stopt de stap
   (`blocked` `internal_error`: dat hoort nooit te gebeuren). Is het antwoord niet 2 op 1 of te klein, dan valt er
   niets terug te plakken: het ruwe bestand wordt wel bewaard, krijgt een `critical` op vraag 1 en telt als poging.
   Punt 2 en 3 doet `paint_image` (E-REF), ook voor het portret.
4. `generation_settings` krijgt erbij: `plate_key`, `base_sha256`, `mask_sha256`, `changed_outside`,
   `model_changed_outside`.
5. Controleren (§18.10): eerst code, dan twee losse lezingen; de lezing (`1` of `2`) gaat alleen mee in `sequence` en
   in `metadata["reading"]`, nooit in de vraag. Zakt de plaat al op een `critical` van de code (maat, vlak, versies),
   dan volgt er geen betaalde lezing. Bij een blokkerende bevinding wordt **elke** gevonden fout een extra opdracht
   (`corrections_from`, ernstigste eerst) en komt er een **nieuwe** plaat op dezelfde basis, via `prompt_compile X`
   zoals in §6.2. Nooit verder schilderen op een afgekeurde plaat en die ook nooit als voorbeeld meesturen. Geeft een
   mislukte poging geen enkele correctie (een onbruikbaar beeld, of alleen vragen zonder vak), dan verandert er niets aan
   de opdracht; dan doet `scene_art` de volgende poging zelf, in dezelfde uitvoering. Het nummer van een poging
   (`sequence`) volgt §6.3 punt 1. Eindigt het zo na drie keer, dan zegt de melding “de dienst gaf geen bruikbaar beeld”.
6. Na 3 pogingen: `blocked` `visual_qa_not_passed`. Een mens kan dan opnieuw laten proberen, de bevinding aanvaarden,
   of een eenvoudiger houding vragen: `decide(kind="retry", data={"step_key", "scope", "brief_change": "…"})` maakt
   ook `storyboard` verouderd, en de tekst van `brief_change` gaat als opmerking voor die ene plaat mee (O1 legt het
   vast, E-VIS1 leest het).
7. `PREVIOUS_SPREAD` is de gekozen plaat van de vorige bladzijde. Mock gebruikt `proof_plate` en het opschrift MOCK
   blijft staan.
8. **Na een onderbreking** kijkt de stap eerst naar de rapporten (`image_qa_report`) die er voor dit manifest al liggen
   sinds het laatste besluit van een mens. Slaagde er een, dan kiest hij dat beeld; vroeg de laatste om een correctie,
   dan geeft hij die uitkomst opnieuw. Pas anders volgt de volgende poging. Zo kost een onderbreking nooit een tweede
   beeld.

**`comparative_qa`** legt de acht platen, de kaft en het portret naast elkaar (VS09, §18.10): ziet iemand of iets er
ergens anders uit zonder reden? Alle tien de beelden gaan verkleind mee in één aanroep; geen groepen van vier zoals
in §10.6, want dan liggen plaat 1 en plaat 8 nooit naast elkaar. Eén lezing; ‘weet niet’ is nee. Een blokkerende
bevinding noemt de platen waar zij over gaat, en alleen die gaan terug. Noemt zij geen plaat, of alleen het portret, dan
valt er niets terug te sturen: de stap stopt meteen (`blocked` `visual_qa_not_passed`) en de melding noemt de uitwegen
(aanvaarden en zo nodig bij de beoordeling een ander portret vragen, of opnieuw laten kijken). Na `accept_findings`
beoordeelt de stap eerst zijn eigen laatste verslag opnieuw, zonder aanroep; na `retry` beginnen de rondes opnieuw.
Bijna-dubbel (QA-NEW04) vergelijkt twee platen met dezelfde `plate_key` alleen binnen het vlak, anders lijkt elke plaat
in dezelfde kamer dubbel; het blijft een signaal.

### 18.10 De 18 vragen (E-VQA)

`visual_checks@1.2` koppelt elke vraag aan een bestaande code. Er komt geen tweede lijst. In een vraag aan de kijker
is `check_id` = `<code>.<vraag>` (`VS04.7`); in `qa_results` is `rule_id` de code (`VS04`) en staat het nummer in
`evidence.question`.

| Vraag | Code | Wie | Ernst | Vak van de correctie |
|---|---|---|---|---|
| 1 twee op één, groot genoeg voor druk | VS08 | code | buiten 1,99–2,01 critical; onder 150 ppi critical (in een proefproductie een signaal); tot 300 ppi signaal | — |
| 2 niets veranderd buiten het vlak | VS03 | code | critical | — |
| 3 links echt leeg | VS05 | code | reject | P12 |
| 4 geen letters | LETTERS-01 | kijker (het project heeft geen tekstherkenning; dat staat erbij) | reject | P12 |
| 5 kleur van het papier | VS05 | code | reject | P12 |
| 6 tekst, kamer en voorbeelden zijn de goedgekeurde versies | QA-NEW06 | code | critical | — |
| 7 precies de juiste mensen | VS04 | kijker | critical | P05 |
| 8 gezicht, haar en bril als op het portret, de kleren zoals de brief ze voor deze plaat noemt (`outfit`) | VS02 | kijker | critical | P07 |
| 9 armen, benen, vingers | VS02 | kijker, op volle grootte | critical | P12 |
| 10 kind klein genoeg naast een volwassene | VS02 | kijker; alleen als ze er allebei op staan | reject | P07 |
| 11 het kind doet wat de tekst zegt | VS04 | kijker | reject | P05 |
| 12 iedereen kijkt naar het juiste | VS04 | kijker | reject | P05 |
| 13 juiste dingen, aantal en kleur | VS04 | kijker | reject | P05 |
| 14 buik of baby klopt met de route | VS04 | kijker | critical | P05 |
| 15 veilig (bedje, klein speelgoed) | VS04 | kijker | critical | P12 |
| 16 alles raakt de vloer, geen rand of naad | VS01 | kijker, op volle grootte | reject | P12 |
| 17 geen gezicht of hand in de vouw of bij de rand | VS06 | kijker | reject | P05 |
| 18 alles op zijn plek ten opzichte van de vorige plaat | VS03 | kijker; alleen als de vorige plaat in dezelfde kamer is | reject | P07 |
| zonder nummer: de stijl van de Noah-platen | VS01 | kijker | reject | P12 |
| zonder nummer: het licht past bij dag of avond | VS07 | kijker | reject | P12 |

**Drie vragen over meer beelden tegelijk** staan in dezelfde standaard, onder `book_questions`, alle drie met code VS09.
`vision_checks` gaat alleen over één beeld en houdt haar vier doelen.

- `people` en `things` horen bij het vergelijken (één aanroep, taak `comparative_qa`, door E-ART), met alle tien de
  beelden naast elkaar. `people`: is iedereen op elke plaat en op de kaft dezelfde persoon als op het portret?
  (`critical`). `things`: zien kleren, dingen, kleuren en tekenstijl er overal hetzelfde uit, behalve waar een brief een
  verschil noemt? (`reject`). Elk beeld dat anders moet, krijgt een eigen uitkomst met zijn nummer (`image_index`). Een
  uitkomst zonder nummer, of over het portret zelf, is altijd `reject`: er is dan geen plaat om terug te sturen, en een
  mens moet haar kunnen aanvaarden (§6.8).
- `book` hoort bij het samenstellen (taak `integral_qa`, door E-BOOK), met de dubbele bladzijden van de review-PDF:
  hoort elke tekst bij de plaat ernaast, en valt er iets op wat een ouder bij het voorlezen als fout ziet? Altijd
  `signal`.

VS10 (na een correctie is niets anders stukgegaan, code) en QA-NEW01, 02, 04 en 05 blijven zoals ze
zijn; QA-NEW03 (het paginaornament) wordt niet meer gevraagd, want er is geen ornament.

- **Twee keer, los van elkaar.** De dertien vragen voor de kijker (4 en 7 tot en met 18) en de twee zonder nummer gaan
  samen in één aanroep. Die aanroep wordt twee keer gedaan, met een eigen `sequence` (1 en 2). De kijker krijgt het
  beeld, de basis, het portret, de voorbeelden, de vorige plaat, de Nederlandse tekst en de scènebrief. Hij hoort nooit
  dat dit een nieuwe poging is, wat er gerepareerd is of wat de andere lezing vond (een test zoekt daarnaar in de
  vraag).
- **‘Weet niet’ is nee.** Een vraag is goed als **beide** lezingen `pass` geven met zekerheid `medium` of `high`. Is
  er één `fail`, dan is het een bevinding met de ernst van de tabel. Is er één `not_executable` of één `pass` met
  zekerheid `low`, dan ook, met `evidence.unknown = true` en de tekst “De controle weet het niet zeker”.
- **Geen `not_executable`.** Zo'n uitkomst houdt de goedkeuring van de engine tegen (`core/qa.py`), en zonder oordeel
  komt een beeld niet in een vrijgegeven boek. Een vraag die niet van toepassing is, wordt daarom niet gesteld en krijgt
  geen uitkomst; het rapport noemt haar in `skipped[{question, reason}]` (`skipped_questions`). Per vraag staat in de
  standaard wanneer zij hoort (`applies_when`), en code beslist dat uit de brief: `always`; `child_and_adult` (vraag 10);
  `same_room_as_previous` (vraag 18: dezelfde kamer als de vorige plaat, en niet op papier). De redenen zijn vaste
  sleutels: `first_plate`, `other_room`, `no_room`, `no_child_and_adult`. De andere vragen zijn zo gesteld dat er altijd
  een antwoord is, ook op papier en ook zonder dingen of baby: 13 vraagt ook of er geen ander verhaalspul op staat, 15 of
  er iets onveiligs te zien is, 16 of iedereen op de vloer of, op papier, op een eigen zachte schaduw staat. Vraag 18 gaat
  over wat op allebei de platen te zien is; wat er maar op één staat, telt niet. Kan een vraag die wél hoort niet gesteld
  worden (een voorbeeld ontbreekt), dan is dat een fout in de keten en stopt de stap.
- **Vraag 6** vergelijkt wat het manifest gebruikte met wat nu geldt: de vergrendelde tekst, de vrijgegeven kamerplaat en
  masters (in mock de proefversies die `reference_plan` noemt), het portret en de voorwerpen die een mens goedkeurde. Bij het portret zelf tellen de geldende voorwerpen met status `provisional`: een mens
  keurt ze pas samen met het portret goed. De vorige plaat (`PREVIOUS_SPREAD`) telt niet mee, want die mag later nog
  wisselen (§6.2).
- **Eén fout per vraag.** `core/qa.py` voegt bevindingen nu samen per code; dan zou vraag 13 in de fout van vraag 7
  verdwijnen. E-VQA maakt de sleutel van een fout daar `<code>.<vraag>` als `evidence.question` gevuld is (een oude
  bevinding zonder vraag houdt haar code). Verder verandert `core/qa.py` niet.
- **Wat de kijker teruggeeft:** `observed` is één Nederlandse zin (voor de mens) en bij `fail` is `reason` één Engelse
  zin: wat de volgende poging anders moet doen; die komt in `evidence.fix`. `corrections_from` maakt per vraag een
  correctie uit de vaste Engelse zin in de standaard plus `evidence.fix`; ontbreekt die, dan geldt alleen de vaste zin.
- **Eén functie voor iedereen.** `judge_image` doet de hele controle van één beeld: eerst code, en als daar niets
  `critical` is de twee losse lezingen. E-REF (portret, voorwerpen) en E-ART (platen, kaft) roepen haar aan; ze bouwt
  zelf de context uit de brief en de verhaaltekst en slaat niets op. `metadata` (doel, poging, lezing) dient alleen de
  mock en het logboek: een echte adapter stuurt haar nooit mee (SV2).
- **Per soort beeld** (`applies_to`): een plaat krijgt alles; het portret 1–7, 9, 10, 13–17, de stijl, en ‘ziet
  iedereen eruit zoals gekozen’ (code VS02, tegen `words` en `outfit`, met de volgorde van links naar rechts);
  een voorwerp 4, 5, 13 en de stijl; de kaft 4, 7–10, 13–15, de stijl en `cover_checks@0.2` (met een eigen vraag voor 1
  op 1 en groot genoeg voor druk).
- **Drempels** (allemaal `HYPOTHESE`, gelijk aan de keurmethode van de eigenaar): papier = middelste kleur van de
  linker 6%; tekstvak niet leeg = verschil met het papier groter dan 40; veranderd = verschil groter dan 24.
- De controleur is pas te vertrouwen als hij de bekende fouten vindt. Dat toetst PROEF (§18.16) met de afgekeurde
  Noah-platen, en met een echt model pas na een goedgekeurd budget. Tot dan is `visual_checks` voorlopig en zegt het
  reviewpakket dat (§18.11).

### 18.11 Het boek (E-BOOK)

**`layout`** maakt het V2-boek met `v2_layout`:

| Deel | Waar het vandaan komt |
|---|---|
| titel, ondertitel, 8 teksten, nadruk | de vergrendeling |
| opdracht | vraag 18, door code: “Voor …” en daaronder “van …”; is er één leeg, dan alleen de andere; allebei leeg = geen opdracht |
| portret en namen | het goedgekeurde `FAMILY-PORTRAIT` en `names[]` van dat item in `reference_plan` |
| 8 platen | de gekozen beelden |
| ‘Zoek mee’ en ‘Samen praten’ | uit het vergrendelde verhaal (hieronder) |
| colofon | de tekst uit `taxonomy.V2_BOOK_LAYOUT` (voorstel, tot de eigenaar er een geeft) |
| kaft | het laatste besluit van een mens (`choose_cover`, of `cover_choice` in een `revision_plan`), zolang een mens daarna geen nieuwe kaft vroeg (route `cover_image`); anders het voorstel van `scene_art cover` |

**‘Zoek mee’ en ‘Samen praten’** (`back_pages@0.1`):

1. Eén vraag aan de rol `writer` (`back_pages`) met de vergrendelde tekst, per plaat wat er volgens de scènebrief op
   staat, en de vaste dingen van de kamer. Antwoord: 7 zoekdingen (`{text, spread_no, what}`), 4 of 5 vragen en één
   tekenopdracht. `what` = `{kind, ref}`: `thing` (een `thing_id`), `figure` (een `figure_id`), `clothing` (iets wat die
   figuur draagt) of `room` (een vast ding van de kamer, de regel uit `rooms@0.1`).
2. `back_page_problems` (code): elk zoekding staat op die plaat; vragen eindigen op een vraagteken; geen verboden zin,
   geen belofte, geen nieuwe feiten of namen; de lengte past. Eén keer opnieuw met de redenen.
3. Eén vraag aan de rol `vision` (`search_places`): waar staat dit op de plaat? Het antwoord heeft `region` in de
   vaste vorm (§4.5); het midden daarvan, als deel van de plaat, wordt `x` en `y` van het zoekding. Alleen `pass` met
   zekerheid `medium` of `high`, en alleen een midden binnen de geschilderde vlakken of op een vaste plek van de
   kamer. De eerste vijf die kloppen en samen aan de regel voldoen (vijf verschillende `what`, van minstens drie
   platen), komen in het boek. Zijn die er niet, dan één keer nieuwe zoekdingen; daarna `blocked` `book_check_failed`.
4. Een opmerking van een mens over deze bladzijden (`layout_changes` met `part`) gaat als extra opdracht mee. De rest
   van het boek verandert niet.
5. Alles wat gevraagd, afgekeurd en gekozen is, staat in het document `page_plan` (`back_pages`), met de zwakste basis
   van zijn delen.

**`book_assemble`** controleert ook dat het portret en alle voorbeelden nog de goedgekeurde versies zijn, dat elke
plaat `changed_outside = 0` heeft, en de exacte tekst van alle pagina's met tekst. **`await_review`**:
`review_package` krijgt `human_checks[{key, text}]`: ‘hardop voorlezen’ (de eerste 50 boeken), ‘zoekpagina en
praatpagina kloppen’, ‘het hele boek is precies deze versie’, en bij een kind met de aanspreekvorm ‘die’, ‘alleen de
naam’ of anders: ‘let op hoe er over [naam] wordt gesproken’ (deel 12, antwoord 10 bij specificatie 02). Zolang
`visual_checks` voorlopig is, staat er ook: ‘de automatische beeldcontrole is nog niet getest met de bekende fouten; kijk
zelf naar elke plaat’ (`checker_unproven`). Een vraag met
‘weet niet’ die een mens heeft aanvaard, staat er met naam en reden bij. **`release`** verandert niet.

### 18.12 Feedback (E-FB)

- Eén route erbij, `portrait` (“Gezinsportret of voorbeeld opnieuw maken”): een opmerking bij het beeld van het
  portret of van een voorwerp, of een algemene opmerking die uitdrukkelijk zegt dat iemand in het **hele** boek
  verkeerd is. Eerste stap die opnieuw loopt: `references ref:<KEY>`; daarna het wachtmoment, en daarna alle platen,
  want die gebruiken het portret. Bij twijfel kiest het systeem deze route nooit: `image_only` of `brief_change` gaat
  voor, want dit is de duurste weg. De melding noemt hoeveel beelden er opnieuw gemaakt worden. De stap verandert zelf
  geen status van een voorbeeld: het verzoek staat in `reference_changes`, en `ref:<KEY>` maakt een nieuwe versie die weer
  op een mens wacht. Gaat de opmerking over de kleren van iemand in het hele boek (`about = "clothes"`), dan begint het bij
  `storyboard`. Gaat zij over haar, huid of bril zoals die in de vragenlijst staan (`about = "looks"`), dan eindigt de stap
  `waiting_input` met `brief_open_decision` en één vraag: klopt de vragenlijst echt niet? Zo ja, dan is er een verbeterde
  vragenlijst nodig; die vervangt deze productie, en de melding noemt de andere opmerkingen letterlijk, want een nieuwe
  productie leest ze niet. Klopt de vragenlijst wel, dan zegt een mens dat met `answers = {"looks": "not_meant"}`: de stap
  loopt opnieuw, voert alle opmerkingen uit en behandelt deze als `about = "image"`. Een model kiest de soort; een mens
  moet die keuze kunnen verbeteren.
- Bij de routes `image_only`, `cover_image` en `portrait` maakt `image_note` (§18.7) van de opmerking de Engelse opdracht;
  `revision_plan` bewaart beide: `text` (Engels, voor de schilder) en `comment` (de woorden van de mens).
- `brief_change` mag een andere kamer of kijkhoek vragen (§18.6). `layout_changes[]` krijgt `part`: `search`, `talk`,
  `colophon` of `dedication`. Bij de opdracht en het colofon hoort `text`: de nieuwe woorden, letterlijk zoals de mens ze
  tussen aanhalingstekens zet; zij gelden alleen voor dit boek en de vragenlijst verandert niet. Zonder zulke woorden
  wordt er niets opnieuw gemaakt en vraagt de melding om de letterlijke tekst. Een opmerking over de letter, de maten of de
  volgorde van de bladzijden is van klasse `system`: die liggen vast in Standaard V2.
- Een opmerking over de kamer zelf (“de bank hoort groen”) is van klasse `system`: de kamerplaat geldt voor alle
  boeken en alleen een mens geeft een andere vrij.
- **Elke gemiste fout wordt een voorstel voor een nieuwe vraag.** Zegt een mens dat de controle iets miste (label
  `missed`, of een opmerking bij een plaat die door de controle was gekomen), dan maakt de stap een verbeterkandidaat
  ‘nieuwe vraag voor `visual_checks`’ met de woorden van die mens. De lijst zelf verandert nooit vanzelf: een nieuwe
  versie van de standaard keurt de eigenaar goed.

### 18.13 Documenten waarvan de vorm verandert (ten opzichte van §2.3, §5.3 en §5.4)

| Document | Verandering |
|---|---|
| `intake_normalized` | erbij: `route{}`, `exclusions[]`, en `adult` bij elke persoonskaart |
| `personalization_analysis` | `route`, `figures[]`, `toy`, `minimum`, `exclusions[]` in plaats van `usage_route` en `family`; `child` met `length{}` |
| `story_brief` | erbij: `card_frame`, `brands[]`, `exclusions[]` (overgenomen); `open_decisions[]` met de vorm van §18.4 |
| `story_concept` | nieuwe vorm (§18.4) |
| `manuscript` | per spread erbij: `emphasis[]`, `plate{}`; op het hoogste niveau `things[]` |
| `manuscript_lock` | per spread erbij: `emphasis[]`, `plate{}`; op het hoogste niveau `things[]` en `waived[{finding_id, label, actor, reason}]` |
| `editorial_review` | erbij: `facts_reading{}`, `fresh_reading{}`; `previous_findings` en `change_kinds` komen uit `followup_reading` |
| `storyboard` | erbij: `outfits[]`, `things[]`, `plates[]` |
| `scene_brief`, `cover_brief` | §18.6; `differs_from` en `views` vervallen |
| `reference_plan` | `references[{ref_key, role, kind ('object' of 'portrait'), thing_id, entity_id, words, count, aspect_ratio, image_size, reason}]`, het portret ook met `plate_key`, `figures[]` en `names[]`; erbij: `plates[]`; `views` vervalt |
| `prompt_manifest` | erbij: `plate{}`, `style{}`; `corrections[{slot, text, question, times}]`; `slots` zonder P01, P02, P09, P10 en P11; `crop` is leeg bij 2:1 |
| `image_qa_report` | `corrections[{slot, text, question}]` in plaats van `correction`; erbij: `skipped[{question, reason}]`; ook voor het portret en de voorwerpen |
| `comparative_qa_report` | `send_back[].corrections[]` in plaats van `send_back[].correction` |
| `page_plan` | altijd 24 pagina's; erbij: `back_pages{search[], rejected[], talk{}, attempts}` |
| `review_package` | erbij: `human_checks[]`, `portrait{image_id, approved_by, approved_at}`, `objects[{ref_key, image_id}]`, `route` |
| `feedback_analysis` | `items[]` ook met `about`, `part`, `text` en `corrections[{slot, text}]` (de Engelse opdrachten van `image_note`) |
| `revision_plan` | de zwakste basis van zijn delen; `layout_changes[{part, comment, text}]`, `text` alleen bij de opdracht en het colofon; `font_size` vervalt (de maten liggen vast); `corrections[]` ook met `comment`; erbij: `reference_changes[{ref_key, about, comment, corrections[{slot, text}]}]` |
| `human_decision` | erbij: `status_reason` (§2.3); bij `retry` mag `data.note` of `data.brief_change`, bij het portret `answers.about` (§18.8) |

De regel van §5.4 blijft: een correctie hoort bij de brief waarop zij is gemaakt (`brief_sha256`); verandert de brief,
dan vervalt zij. Bij de kaft telt de brief daarvoor zonder `title` en `subtitle`: een nieuwe titel laat geen correctie
vervallen en geeft geen nieuwe kaft.

**Wanneer blijft een beeld staan?** Als in het nieuwe manifest de vakken, de plaat, de stijl, het sjabloon, het model, de
correcties en de voorbeelden gelijk zijn aan die van het gekozen beeld. Alleen `spread{}`, `scene_brief_sha256` en de
vorige plaat (`PREVIOUS_SPREAD`) mogen anders zijn.

### 18.14 Invoer per stap, waar die van §6.2 afwijkt

| Stap | Invoer in V2 |
|---|---|
| `intake_validate` | `intake_contract@1.2`, `intake_rules@1.2`; verder als §6.2 |
| `personalization` | ook `intake_contract` en de identiteit van de inzending (voor ‘kies maar voor ons’) |
| `story_brief` | ook `editorial` (merkwoorden) |
| `story_concept` | ook `rooms`, `editorial` (verboden zinnen, merkwoorden), `roles.editor`; besluiten `retry` over deze stap. De beschikbare kamerplaten en de kaarten van eerdere boeken staan er **niet** in, wel in het document: een nieuwe kamerplaat of een nieuw boek maakt een lopend verhaal niet verouderd |
| `manuscript` | geen drukspecificatie en geen opmaak meer: de maten van V2 liggen vast, dus de engineversie (soort `engine`) in plaats daarvan; ook `rooms` |
| `manuscript_lock` | ook de labels `false_positive`/`accepted` bij uitkomsten van `manuscript` en het besluit bij twijfel over het thema |
| `storyboard` | ook uit `personalization_analysis` (deel): `figures`, `route`, `toy`, `exclusions` en het antwoord op vraag 4; `rooms`, `style_profile`, `editorial` (merkwoorden) en `prompt_template` (de poort voor vrije tekst); besluiten `retry` over deze stap, `retry` met `brief_change`, en `change` over kleren; `reference_changes` over kleren |
| `references ''` | ook `rooms`, `style_profile`; live de vrijgegeven kamerplaten van de gebruikte sleutels |
| `references ref:K` | ook `roles.vision`, `roles.storyboard` (voor `image_note`), `visual_checks`, `style_profile`, `rooms` (portret); de besluiten en `reference_changes` die K raken (§18.8); bij het portret de geldende voorwerpen en hun status en de status van het portret zelf |
| `prompt_compile X` | ook `rooms`, `style_profile`, de plaat en het portret; geen titel en geen spreadtekst als inhoud, alleen `spread_sha256` voor het manifest. De stap leest titel, teksten, namen en merkwoorden wel voor de poort (`never_in_prompt`): die kan een opdracht weigeren, maar verandert haar nooit. Ook de sha256 van het masker (`build_mask(used_zones(…), maat)`): verandert de rand of de vorm van het vlak in de code, dan wordt de opdracht opnieuw gemaakt |
| `scene_art X` | ook `rooms`; de spreadtekst (deel) voor vraag 11 tot en met 13; het nieuwste oordeel van een mens bij elk beeld van X als dat afkeurt (`rejected` of `needs_changes`: id en oordeel; niet de status van het beeld, want die zet de stap zelf) |
| `comparative_qa` | ook het portret; de labels `false_positive`/`accepted` bij uitkomsten van deze stap en het laatste besluit van een mens over deze stap |
| `feedback review:N` | ook `roles.storyboard` (voor `image_note`) en `prompt_template`; besluiten `resolve_open_decision` over deze stap; de labels `missed` van deze productie |
| `layout` | ook `roles.writer`, `roles.vision`, `back_pages`, `rooms`, `page_plan@0.2`, het goedgekeurde portret, de scènebriefs, vraag 18; besluiten `retry` over deze stap |

### 18.15 Mock

- `mock_concept` geeft drie kaarten uit een vaste bank per route, gevuld met feiten van dit kind; `mock_choice` kiest
  de eerste die door code komt. `mock_write` schrijft 8 bladzijden binnen de richtwaarden en binnen het tekstvak, met
  drie lachplekken, nadruk die in de tekst staat en gekrulde tekens. `mock_review` beantwoordt `facts_reading`,
  `fresh_reading`, `theme_test` en `followup_reading`, elk in zijn eigen vorm. `mock_storyboard` kiest alleen vlakken
  uit de lijst die hij krijgt. `mock_back_pages` en `mock_places` geven dingen die in de scènebrief staan en een plek
  midden in hun vlak.
- **Scherpte.** Een proefproductie werkt meestal met kleine beelden; vraag 1 geeft onder 150 ppi dan een signaal. De
  controle voor het drukken houdt te kleine beelden bij `released` wel tegen: een proefproductie tot en met `released`
  gebruikt daarom 4K.
- `mock_judge` antwoordt beide lezingen gelijk. Nieuwe scriptbare fouten (`services/faults.py`): `vision_unsure`
  (zekerheid `low` op de controle in `detail`, E-VQA, ronde 5), `second_reading_differs` (alleen de tweede lezing
  faalt, E-VQA), `no_laughs`, `invented_fact`, `part_missing` (het onderdeel in `detail`), `weak_cards` (E-STORY2,
  ronde 6). `paint_outside_mask` komt uit ronde 5a.
- De taken van tekstvragen: `intake_judgement`, `story_concept`, `story_choice`, `manuscript_write`,
  `manuscript_revise`, `facts_reading`, `fresh_reading`, `theme_test`, `followup_reading`, `storyboard`, `image_note`,
  `back_pages`, `feedback_classify`. Van beeldvragen: `image_qa`, `reference_qa`, `comparative_qa`, `integral_qa` en nieuw
  `search_places`.
- **Bewezen met mock:** volgorde, wachten, grenzen, terugplakken, tellen, ‘weet niet is nee’, herschrijven,
  hergebruik, exacte tekst, 24 pagina's. **Niet bewezen:** of drie kaarten echt verschillen, of de lezers een zwak
  verhaal vinden, of een model binnen het vlak schildert, of de kijker de fouten ziet, en wat een boek kost.

### 18.16 Ronde 7

| Pakket | Wat Standaard V2 toevoegt |
|---|---|
| SV2 | de adapters van drie diensten; het masker omzetten naar wat de dienst wil; bij een dienst zonder 2:1 vraagt de adapter 16:9 en geeft hij in `content_box` aan welk deel gevraagd was; de losse voorbeelden houden hun nummer (een kaart van het vlak gaat als laatste mee). De prijzen kijkt de hoofdsessie opnieuw na (`pricing@0.3`) |
| LAB | het wachtmoment met portret en voorwerpen (goedkeuren of met reden terug), kamerplaten importeren en vrijgeven, de drie kaarten met het oordeel, de bevindingen per vraag met beide lezingen, de vragen voor de mens bij de eindcontrole, nieuwe productie met vragenlijst 1.2 |
| T14 | een volledige proefproductie voor alle zes gezinnen (met een gemaakt geval voor `baby_joins_in`); een generale repetitie: elke vraag van een volledige proefproductie gaat zonder netwerk langs de echte adapters |
| PROEF (nieuw) | `python -m kinderboek.orchestrator.trials`: `plate` (dezelfde proefplaat bij Google en OpenAI), `checker` (de afgekeurde Noah-platen en Noah A en B moeten afvallen, de goedgekeurde slagen, met precies dezelfde vragen als in een boek) en `series` (1, 6 of 18 boeken; elke fout, correctie, aanroep en kostenpost geteld naast de grens van deel 7). Alles buiten de boeken om, met een eigen budget; kiezen en vrijgeven doet een mens |
| KERN2 (nieuw) | de achterstand van de kern met migratie 0008 (§9.1): alleen extra bewaking, geen bestaande rij verandert |

De volgorde: SV2 en PROEF eerst, want zonder die twee kan het echte testboek Noah niet; daarna LAB, T14 en KERN2.

### 18.17 Keuzes van de lead die de eigenaar kan omdraaien

1. Hooguit 4 kleine voorbeelden van spullen per boek, naast de 10 beelden. Zonder voorbeeld per ding kan de regel ‘elk
   met een goedgekeurd voorbeeld’ niet.
2. De verhaaltekst staat niet meer in de beeldopdracht, en een nieuwe formulering houdt het beeld.
3. ‘Nee, dit boek mag het vertellen’ samen met ‘rond de geboorte’ geeft een vraag aan de ouder.
4. Een leeg ouderdoel (vraag 16) houdt niets tegen.
5. Het wachtmoment geldt ook voor proefproducties.
6. De volgorde van de namen onder het portret bepaalt code.
7. De vergelijking met eerdere boeken kijkt alleen naar goedgekeurde boeken en alleen naar woorden.
8. Vraag 4 (geen letters) beantwoordt de kijker, twee keer. De standaard zet hem bij de code, maar de software heeft
   geen tekstherkenning.
9. De volgorde van de voorbeelden, de woorden voor een relatie en hoe de baby eruitziet, zijn een voorstel van de
   lead.
10. ‘Wij vertellen het eerst zelf’ samen met ‘rond de geboorte’ blijft een boek over de geboorte. De standaard zegt bij
    de eerste keuze ‘route Wachten’ en bij de tweede ‘ouders kiezen dit’; de uitdrukkelijke keuze voor het boek gaat hier
    voor. Met alleen ‘wij vertellen het eerst zelf’ en ‘het wachten’ is het altijd de route Wachten.
11. De twee stijlvoorbeelden van de standaard (een hele kamer en dichterbij) zijn twee aparte masters, `VIS-S02` en
    `VIS-S03`. De eigenaar geeft ze allebei vrij.
12. Vraag 18 (alles op dezelfde plek als op de vorige plaat) wordt alleen gesteld als de vorige plaat in dezelfde kamer
    is. In een andere kamer valt er niets te vergelijken; de kamer zelf bewaakt vraag 2.
13. Hoe iemand eruitziet (haar, huid, vacht), is verplicht voor iedereen die in beeld komt, niet alleen voor het kind.
    Anders verzint het systeem hoe oma eruitziet. Een bril of gezichtshaar mag leeg blijven.
14. In een proefproductie houdt een te klein beeld de controle niet tegen; bij echte beelden wel.
15. ‘Iemand anders’ op vraag 7 telt als volwassene: een pleegouder of oppas hoort niet te worden geweigerd.

### 18.18 Elke eis van Standaard V2: wie hem maakt en wat hem bewaakt

De leidraad voor de samenhangscontroles van ronde 5 tot en met 7 en de bron voor `docs/DEKKINGSMATRIX.md` (ronde 8).
Staat er ‘mens’, dan kan software het niet bewijzen; staat er ‘budget’, dan kan het pas met echte modellen.

| Deel | Eis | Pakket | Bewaakt door |
|---|---|---|---|
| 2 | het vaste stijlblok staat letterlijk in elke beeldopdracht | V2-STD, E-VIS1 | `test_standards_v2.py::test_style_block_is_literal`, `test_promptcompiler.py::test_style_block_literal` |
| 2 | de stijl van de Noah-platen, zonder takje, glans of zware arcering | E-VQA, PROEF | de vraag ‘stijl’ (VS01, §18.10); of de kijker het ziet: budget, mens |
| 2 | Noah pagina 1 is het voorbeeld voor een hele kamer, pagina 3 voor dichterbij | V2-KERN, E-VIS1 | `test_promptcompiler.py::test_style_example_by_distance` |
| 2 | papier, letter, drie maten, marges, regels, hooguit 165 mm hoog | V2-OPM | `test_v2_layout.py::test_line_pitch_matches_the_noah_plates`, `::test_first_sentence_is_loud`, `::test_v2_refuses_other_typography` |
| 2 | past een tekst niet, dan wordt de tekst korter, nooit de letter kleiner | V2-OPM, E-STORY1 | `test_v2_layout.py::test_too_long_text_says_how_many_lines`, `test_editorial.py::test_fit_same_verdict_as_pdf` |
| 2 | 24 pagina's in de vaste volgorde | V2-OPM, E-BOOK | `test_v2_layout.py::test_twenty_four_pages_in_the_fixed_order`, `test_bookflow.py::test_v2_layout_from_lock_portrait_and_plates` |
| 2 | 10 beelden per boek: kaft, portret en 8 platen | E-REF, E-ART | `test_scenarios_full.py::test_book_rules` (T14) |
| 2 | scherp genoeg voor druk (150 ppi) | V2-OPM, E-VQA | `test_visualqa.py::test_ratio_and_resolution_measured` en de controle voor het drukken |
| 2 | dezelfde plaat met Google en OpenAI, daarna één vaste keuze | SV2, PROEF, EF | `test_trials.py::test_plate_same_question_for_both_services`, `test_providers_registry.py::test_illustrator_supplier_never_changes`; de keuze: mens, budget |
| 3 | elke kamerplaat één keer gemaakt; alleen een mens geeft hem vrij | V2-KERN, LAB | `test_rooms_core.py::test_only_a_human_imports_releases_and_retires`; de platen zelf: mens |
| 3 | code kiest kamer en kijkhoek uit de lijst | V2-BEELD, E-STORY2 | `test_rooms.py::test_choose_views_keeps_every_limit`, `test_story_cards.py::test_plates_fixed_by_choose_views` |
| 3 | schilderen binnen het vlak, de kamer terugplakken, 0 pixels ernaast of stop | V2-BEELD, E-REF, E-VQA | `test_plates.py::test_paste_back_changes_nothing_outside_the_zone`, `test_reference_engine.py::test_changed_outside_blocks`, `test_visualqa.py::test_one_changed_pixel_outside_is_critical` |
| 3 | hooguit 2 kamers en 3 platen zonder kamer | V2-BEELD, E-VIS1 | `test_rooms.py::test_view_problems`, `test_storyboard.py::test_book_checks_limits` |
| 3 | de eigen dingen van het kind op vaste plekken | V2-BEELD, E-VIS1 | de `spots` van `rooms@0.1`, `test_storyboard.py::test_brief_check` |
| 4 | eerst het portret, dan een ja van de ouder, dan pas de platen | E-REF, O1 | `test_reference_engine.py::test_portrait_waits_for_a_human_also_in_mock`, `test_decisions.py::test_nobody_approves_for_a_human` |
| 4 | dezelfde kleren in het hele boek, alleen een pyjama erbij | E-VIS1 | `test_storyboard.py::test_outfits_once_for_whole_book`, `::test_code_sets_words_and_outfit` |
| 4 | hooguit 4 figuren per plaat; hooguit 4 spullen per boek, elk met een voorbeeld | E-VIS1, E-REF | `test_storyboard.py::test_book_checks_limits`, `test_reference_engine.py::test_at_most_four_objects` |
| 4 | één simpele handeling per persoon | E-VIS1 | `test_storyboard.py::test_brief_check` |
| 4 | veilig slapen; geen klein speelgoed bij de baby | E-STORY1, E-VIS1, E-VQA | `test_editorial.py::test_plate_problem`, `test_storyboard.py::test_safe_sleep`; vraag 15 |
| 4 | mislukt is een nieuwe poging, nooit repareren; na 3 keer een mens of een eenvoudiger houding | E-ART, O1 | `test_illustration.py::test_new_attempt_starts_from_the_clean_plate`, `::test_rejected_picture_is_never_base_or_example`, `::test_attempt_limit_blocks`, `test_decisions.py::test_retry_with_brief_change_stales_storyboard` |
| 5 | de 19 vragen, verplicht of niet, uiterlijk uit plaatjes | V2-STD | `test_standards_v2.py::test_contract_questions_match_the_standard`, `::test_picture_lists_have_labels_and_image_words` |
| 5 | het minimum voor een verhaal, met één vriendelijke vraag | E-IN | `test_intake_rules.py::test_minimum_for_story_one_question` |
| 5, 7 | ontbreekt een verplicht antwoord of botsen antwoorden, dan komt er een vraag en geen boek | E-IN | `test_intake_rules.py::test_every_required_field_gives_a_question`, `::test_conflicting_answers_ask` |
| 5 | wat er van de ouder niet in mag, staat er niet in | E-IN, E-STORY1, E-STORY2 | `test_intake_rules.py::test_exclusions_only_literal_words`, `test_editorial.py::test_excluded_word_blocks`; de strekking: de feitenlezer (H4) |
| 5 | altijd dezelfde Engelse woorden voor hoe iemand eruitziet | V2-STD, E-IN | `test_personalization.py::test_image_words_never_contain_parent_text` |
| 5 | iets gevoeligs: een mens kijkt mee; tweeling of andere leeftijd: een mens, geen automatisch boek | E-IN | `test_intake_rules.py::test_stop_mens_blocks`, `::test_proceed_only_for_iv10_and_iv14` |
| 5 | invullen kost 5 minuten | — | mens: nog niet getest met ouders |
| 6 | code kiest een van de 5 routes | E-IN | `test_intake_rules.py::test_route_total_function` |
| 6 | een dikke buik alleen met het vinkje; geen belofte over de dag of hoe de baby wordt | E-BRIEF, E-VIS1 | `test_storybrief.py::test_baby_in_book_all_combinations`, `test_storyboard.py::test_no_baby_or_belly_before_birth` |
| 6 | de 6 onderdelen zitten er altijd in | E-STORY1, E-STORY2 | `test_editorial.py::test_unknown_is_no`; de verse lezer (§18.5) |
| 6 | de verhaalkaart van 9 regels met een bron per regel; hooguit 3 persoonlijke details | E-BRIEF, E-STORY2 | `test_storybrief.py::test_card_frame_shape`, `::test_personal_details_at_most_three_in_question_order`, `test_story_cards.py::test_card_problem` |
| 6 | drie ideeën, een aparte lezer kiest; te veel als een eerder boek valt af | E-STORY2 | `test_story_cards.py::test_three_cards_in_one_question`, `::test_reader_does_not_hear_what_code_found`, `::test_similarity_is_code_only_and_signal_in_mock` |
| 6, 8 | de schrijfregels, de grappen per leeftijd, geen pratende dieren, geen lesje | E-STORY2 | letterlijk in `writer_instructions@1.1`; of het lukt: budget, mens |
| 6 | woorden en zinnen per leeftijd als richtwaarde | E-STORY1 | `test_editorial.py::test_length_signal_never_blocks` |
| 6 | laten zien in plaats van uitleggen: hooguit één zin uitleg per bladzijde | E-STORY1, E-STORY2 | `test_editorial.py::test_two_explaining_sentences_block`; of de lezer ze vindt: budget |
| 6 | de controles op de tekst: code, feitenlezer, verse lezer met 3 lachplekken, themavervangingstest | E-STORY1, E-STORY2 | `test_story.py::test_all_checks_every_round`, `test_editorial.py::test_fewer_than_three_laughs_blocks`, `::test_theme_doubt_blocks_not_locked` |
| 6 | een mens leest de eerste 50 boeken hardop voor | E-BOOK, LAB | `test_bookreview.py::test_human_checks_complete`; het lezen: mens |
| 6 | alleen zwakke bladzijden herschrijven; na 2 keer kijkt een mens | E-STORY2 | `test_story.py::test_revision_changes_only_scoped_spreads`, `::test_three_versions_then_editorial_not_passed` |
| 7 | geen oordeel is stop, ‘Aanpassen’ ook | V2-OPM | `test_v2_review_rule.py::test_no_verdict_blocks_release_and_final`, `::test_needs_changes_blocks` |
| 7 | ‘weet niet’ is nee, bij tekst, plaat en het hele boek | E-STORY1, E-VQA, E-ART | `test_editorial.py::test_unknown_is_no`, `test_visualqa.py::test_unknown_is_no`, `test_illustration.py::test_comparative_unknown_is_no` |
| 7 | de 18 vragen, twee keer los van elkaar, zonder te horen wat er is gerepareerd | E-VQA | `test_visualqa.py::test_all_18_questions_have_one_owner`, `::test_two_readings_all_combinations`, `::test_viewer_never_hears_about_attempts` |
| 7 | alle platen naast elkaar | E-ART | `test_illustration.py::test_comparative_all_ten_pictures_in_one_question` |
| 7 | vraagt een mens iets opnieuw, dan komt er echt iets nieuws en niet het oude antwoord | lead, E-REF, E-ART, E-STORY2, E-FB | `test_context.py::test_sequence_base_counts_only_content_retries`, `test_reference_engine.py::test_same_note_twice_gives_new_portrait`, `test_illustration.py::test_same_correction_twice_gives_new_attempt`, `test_story.py::test_retry_asks_again`, `test_feedback.py::test_same_comment_twice_gives_new_picture` |
| 7 | een mens keurt precies deze versie goed | L2, E-BOOK | `test_bookflow.py::test_change_after_approval_needs_new_review` |
| 7 | eerst de controleur testen met de bekende fouten | PROEF | `test_trials.py::test_checker_found_missed_wrongly_refused`; de uitkomst: budget |
| 7 | een gemiste fout wordt een voorstel voor een nieuwe vraag; de eigenaar keurt de lijst goed | E-FB, LAB | `test_feedback.py::test_missed_error_becomes_candidate_question` |
| 7 | de testreeks: 1 boek, dan 6, dan 6 keer 3, en elke fout tellen | PROEF | `test_trials.py::test_series_counts_match_by_hand`; de uitkomst: budget, mens |
| 12 | een merk alleen als een mens dat kiest | E-BRIEF | `test_storybrief.py::test_brand_in_must_include_is_open_decision` |
| 12 | ‘die’ of alleen de naam: extra aandacht bij de eindcontrole | E-BOOK | `test_bookreview.py::test_human_checks_complete` |
| 12 | de nieuwe zin in Mila, bladzijde 4 | lead | `docs/specs/voorbeelden/manuscript-mila-v2.md`; versie 1 blijft bewaard |
| 5, 6 | privacy geregeld vóór de eerste echte bestelling; het lijstje ‘wat kan een baby’ één keer laten nakijken | — | de eigenaar |

## Bijlage A. De migratie `NNNN_production_engine.sql` (pakket S0)

S0 neemt dit letterlijk over als `src/kinderboek/core/migrations/NNNN_production_engine.sql` (NNNN = het eerste vrije
nummer) en past alleen deel 8 aan de namen van ronde 1 aan (A10-A13).

```sql
-- ============================================================================
-- Kinderboek - productie-engine: intake, productieopdrachten, budget per project, aanroepen
-- van externe diensten, documenten van de keten, uitkomsten van controles, beoordeling van het
-- boek, merkmasters, projectreferenties en verbeterkandidaten
--
-- Dit is het HELE schema van de autonome productie-engine in één migratie (pakket S0). Latere
-- pakketten voegen alleen Python toe. Ontwerp: docs/ONTWERP-PRODUCTIE-ENGINE.md, bijlage A.
--
-- Afspraken (gelijk aan 0001-0003)
--   * STRICT-tabellen; JSON als TEXT met json_valid(); tijdstippen als ISO-8601-tekst in UTC
--     (core/_shared.utc_now). Bedragen in miljoensten van een dollar (micros, gehele getallen).
--   * Geschiedenis is alleen-toevoegen. Verwijderen bestaat niet. Wat nog mag wijzigen, staat
--     per tabel bij de triggers (deel 4).
--   * Elke nieuwe tabel krijgt dezelfde bewaking als in 0003: een bestaande rij kan niet worden
--     vervangen (ook niet met INSERT OR REPLACE), een id is 1 of hoger en ligt vast, en een
--     verwijzing blijft binnen het eigen project.
--   * Sleutels (statussen, soorten, redenen) zijn Engels en staan ook in core/taxonomy.py.
--     tests/test_schema_production.py vergelijkt beide.
--   * Een naam die begint met 'engine:' is de engine zelf. Waar een mens moet beslissen (budget
--     van productie of project en betaalde aanroepen goedkeuren, boek beoordelen, besluit
--     vastleggen, master importeren of vrijgeven, referentie definitief goedkeuren, verbetering
--     vrijgeven) weigert de database zo'n naam.
--
-- Opbouw
--   deel 1  tabellen, indexen en het overzicht van de kosten
--   deel 2  bestaande tabel issues: het nummer van de controle
--   deel 3  een bestaande rij kan niet worden vervangen; een id is 1 of hoger en ligt vast
--   deel 4  wat vastligt en wat niet verwijderd kan worden
--   deel 5  statusovergangen
--   deel 6  regels van de keten (budget, betaalde aanroepen, reservemodel, alleen schrijven
--           binnen een lopende uitvoering, beoordeling)
--   deel 7  geen verwijzingen tussen projecten
--   deel 8  aansluiting op de exportpogingen van ronde 1 (soorten export, goedkeuring)
--   deel 9  het slot van migratie 0004 ook op documenten en projectreferenties
-- ============================================================================

-- ====================================================================== deel 1

-- ---------------------------------------------------------------- intake
-- Een inzending van de vragenlijst. De oorspronkelijke invoer ligt vast. Een wijziging is
-- een nieuwe intakeversie van dezelfde inzending (source + external_id).
CREATE TABLE intake_submissions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id       INTEGER NOT NULL REFERENCES projects(id),
    source           TEXT    NOT NULL CHECK (length(trim(source)) > 0),
    external_id      TEXT    NOT NULL CHECK (length(trim(external_id)) > 0),
    intake_version   INTEGER NOT NULL CHECK (intake_version >= 1),
    contract_version TEXT    NOT NULL CHECK (length(trim(contract_version)) > 0),
    payload          TEXT    NOT NULL CHECK (json_valid(payload) AND json_type(payload) = 'object'),
    payload_sha256   TEXT    NOT NULL CHECK (length(payload_sha256) = 64),
    received_by      TEXT    NOT NULL DEFAULT '',
    received_at      TEXT    NOT NULL,
    UNIQUE (source, external_id, intake_version)
) STRICT;

CREATE INDEX ix_intake_submissions_project ON intake_submissions(project_id, intake_version);

-- ---------------------------------------------------------------- productieopdrachten
-- Eén productie voor één intakeversie. mode ligt vast: 'mock' gebruikt alleen nepdiensten,
-- 'live' alleen echte. Wie eraan werkt, staat in lease_owner; dat kan alleen bij 'running'.
CREATE TABLE production_jobs (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id        INTEGER NOT NULL REFERENCES projects(id),
    submission_id     INTEGER NOT NULL REFERENCES intake_submissions(id),
    mode              TEXT    NOT NULL CHECK (mode IN ('mock', 'live')),
    status            TEXT    NOT NULL DEFAULT 'queued'
                      CHECK (status IN ('queued', 'running', 'needs_input', 'blocked',
                                        'awaiting_human_review', 'revision_requested', 'approved',
                                        'completed', 'cancelled')),
    status_reason     TEXT    NOT NULL DEFAULT '',
    status_detail     TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(status_detail)),
    lease_owner       TEXT    NOT NULL DEFAULT '',
    lease_expires_at  TEXT,
    supersedes_job_id INTEGER REFERENCES production_jobs(id),
    is_archived       INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_by        TEXT    NOT NULL DEFAULT '',
    created_at        TEXT    NOT NULL,
    updated_at        TEXT    NOT NULL,
    finished_at       TEXT,
    CHECK (CASE status
               WHEN 'needs_input' THEN status_reason IN ('clarification_needed', 'brief_open_decision')
               WHEN 'blocked' THEN status_reason IN ('paid_calls_disabled', 'credentials_missing',
                                                     'budget_exceeded', 'provider_unavailable',
                                                     'provider_rejected', 'provider_needs_human',
                                                     'editorial_not_passed', 'visual_qa_not_passed',
                                                     'master_missing', 'book_check_failed',
                                                     'sensitive_content', 'needs_human_decision',
                                                     'internal_error')
               WHEN 'cancelled' THEN status_reason IN ('superseded', 'cancelled_by_human')
               ELSE status_reason = ''
           END),
    CHECK (status_reason <> 'needs_human_decision'
           OR COALESCE(json_extract(status_detail, '$.cause'), '')
              IN ('stop_human', 'price_unknown', 'provisional_standards', 'theme_doubt')),
    CHECK ((status = 'running') = (lease_owner <> '')),
    CHECK ((lease_owner = '') = (lease_expires_at IS NULL)),
    CHECK ((status IN ('completed', 'cancelled')) = (finished_at IS NOT NULL)),
    CHECK (is_archived = 0 OR status IN ('completed', 'cancelled'))
) STRICT;

CREATE INDEX ix_production_jobs_project ON production_jobs(project_id, id);
CREATE INDEX ix_production_jobs_status ON production_jobs(status);
-- Hooguit één lopende productie per project.
CREATE UNIQUE INDEX ux_production_jobs_one_active ON production_jobs(project_id)
    WHERE status NOT IN ('completed', 'cancelled');

-- De instellingen van een productie, als versies. Een hoger budget of toestemming voor
-- betaalde aanroepen = een nieuwe versie, met de naam van wie het goedkeurde.
CREATE TABLE production_job_configs (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id                 INTEGER NOT NULL REFERENCES production_jobs(id),
    version_no             INTEGER NOT NULL CHECK (version_no >= 1),
    config                 TEXT    NOT NULL CHECK (json_valid(config)),
    config_sha256          TEXT    NOT NULL CHECK (length(config_sha256) = 64),
    budget_micros          INTEGER NOT NULL CHECK (budget_micros >= 0),
    paid_calls_approved_by TEXT    NOT NULL DEFAULT '' CHECK (paid_calls_approved_by NOT LIKE 'engine:%'),
    change_note            TEXT    NOT NULL DEFAULT '',
    created_by             TEXT    NOT NULL DEFAULT '',
    created_at             TEXT    NOT NULL,
    UNIQUE (job_id, version_no),
    CHECK (paid_calls_approved_by = '' OR budget_micros > 0)
) STRICT;

-- Het budget van een project voor alle producties samen, als versies. Alleen een mens zet het.
-- Zonder budget van het project kan er geen betaalde aanroep (deel 6). Proefproducties tellen
-- niet mee.
CREATE TABLE project_budgets (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id    INTEGER NOT NULL REFERENCES projects(id),
    version_no    INTEGER NOT NULL CHECK (version_no >= 1),
    budget_micros INTEGER NOT NULL CHECK (budget_micros >= 0),
    set_by        TEXT    NOT NULL CHECK (length(trim(set_by)) > 0 AND set_by NOT LIKE 'engine:%'),
    note          TEXT    NOT NULL DEFAULT '',
    created_at    TEXT    NOT NULL,
    UNIQUE (project_id, version_no)
) STRICT;

-- De stand per stap van de keten. scope is '' voor het hele boek, of 'scene:<id>', 'cover',
-- 'ref:<sleutel>', 'review:<id>'.
CREATE TABLE production_steps (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id            INTEGER NOT NULL REFERENCES production_jobs(id),
    project_id        INTEGER NOT NULL REFERENCES projects(id),
    step_key          TEXT    NOT NULL
                      CHECK (step_key IN ('intake_validate', 'personalization', 'story_brief',
                                          'story_bible', 'story_concept', 'manuscript',
                                          'manuscript_lock', 'storyboard', 'references',
                                          'prompt_compile', 'scene_art', 'comparative_qa', 'layout',
                                          'book_assemble', 'await_review', 'release', 'feedback')),
    scope             TEXT    NOT NULL DEFAULT ''
                      CHECK (scope = '' OR scope = 'cover'
                             OR (scope GLOB 'scene:[1-9]*' AND substr(scope, 7) NOT GLOB '*[^0-9]*')
                             OR (scope GLOB 'review:[1-9]*' AND substr(scope, 8) NOT GLOB '*[^0-9]*')
                             OR (scope GLOB 'ref:[A-Z]*' AND length(scope) <= 68
                                 AND substr(scope, 5) NOT GLOB '*[^A-Z0-9-]*')),
    status            TEXT    NOT NULL DEFAULT 'pending'
                      CHECK (status IN ('pending', 'running', 'succeeded', 'failed', 'blocked',
                                        'waiting_input', 'stale', 'skipped')),
    status_reason     TEXT    NOT NULL DEFAULT '',
    input_fingerprint TEXT    NOT NULL DEFAULT '' CHECK (length(input_fingerprint) IN (0, 64)),
    outputs           TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(outputs)),
    created_at        TEXT    NOT NULL,
    updated_at        TEXT    NOT NULL,
    UNIQUE (job_id, step_key, scope),
    CHECK (status <> 'succeeded' OR length(input_fingerprint) = 64),
    CHECK (CASE step_key
               WHEN 'references' THEN scope = '' OR scope GLOB 'ref:*'
               WHEN 'prompt_compile' THEN scope = 'cover' OR scope GLOB 'scene:*'
               WHEN 'scene_art' THEN scope = 'cover' OR scope GLOB 'scene:*'
               WHEN 'feedback' THEN scope GLOB 'review:*'
               ELSE scope = ''
           END)
) STRICT;

CREATE INDEX ix_production_steps_job ON production_steps(job_id, status);

-- Elke uitvoering van een stap, als geschiedenis. Een afgeronde uitvoering ligt vast.
CREATE TABLE step_runs (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    step_id            INTEGER NOT NULL REFERENCES production_steps(id),
    job_id             INTEGER NOT NULL REFERENCES production_jobs(id),
    project_id         INTEGER NOT NULL REFERENCES projects(id),
    run_no             INTEGER NOT NULL CHECK (run_no >= 1),
    status             TEXT    NOT NULL DEFAULT 'running'
                       CHECK (status IN ('running', 'succeeded', 'failed', 'blocked',
                                         'waiting_input', 'interrupted')),
    input_fingerprint  TEXT    NOT NULL CHECK (length(input_fingerprint) = 64),
    inputs             TEXT    NOT NULL DEFAULT '[]' CHECK (json_valid(inputs)),
    job_config_id      INTEGER NOT NULL REFERENCES production_job_configs(id),
    runner             TEXT    NOT NULL CHECK (length(trim(runner)) > 0),
    outputs            TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(outputs)),
    error_kind         TEXT    NOT NULL DEFAULT '',
    error_message      TEXT    NOT NULL DEFAULT '',
    error_detail       TEXT    NOT NULL DEFAULT '',
    started_at         TEXT    NOT NULL,
    finished_at        TEXT,
    UNIQUE (step_id, run_no),
    CHECK ((status = 'running') = (finished_at IS NULL)),
    CHECK (status NOT IN ('failed', 'blocked', 'interrupted') OR length(trim(error_kind)) > 0),
    CHECK (status <> 'succeeded' OR error_kind = '')
) STRICT;

CREATE INDEX ix_step_runs_job ON step_runs(job_id, id);
-- Hooguit één lopende uitvoering per stap.
CREATE UNIQUE INDEX ux_step_runs_one_running ON step_runs(step_id) WHERE status = 'running';

-- ---------------------------------------------------------------- aanroepen van externe diensten
-- Het kasboek: elke aanroep van een taal- of beeldmodel, nep of echt, altijd binnen een
-- lopende uitvoering van een stap. De rij wordt geschreven VOOR de aanroep (status 'started',
-- met de geschatte kosten) en daarna één keer afgerond. Het is ook het geheugen waarmee een
-- hervatte stap een geslaagd antwoord hergebruikt (zelfde idempotency_key en request_hash).
-- request_hash = sha256 van de vraag ZONDER model en transportinstellingen; attempt_no = de
-- poging voor dezelfde vraag (opnieuw na een storing, of bij een reservemodel).
CREATE TABLE provider_calls (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id            INTEGER NOT NULL REFERENCES projects(id),
    job_id                INTEGER NOT NULL REFERENCES production_jobs(id),
    step_run_id           INTEGER NOT NULL REFERENCES step_runs(id),
    job_config_id         INTEGER NOT NULL REFERENCES production_job_configs(id),
    role                  TEXT    NOT NULL CHECK (length(trim(role)) > 0),
    kind                  TEXT    NOT NULL CHECK (kind IN ('text', 'image', 'vision')),
    provider              TEXT    NOT NULL CHECK (length(trim(provider)) > 0),
    endpoint              TEXT    NOT NULL DEFAULT '',
    is_mock               INTEGER NOT NULL CHECK (is_mock IN (0, 1)),
    requested_model       TEXT    NOT NULL CHECK (length(trim(requested_model)) > 0),
    served_model          TEXT    NOT NULL DEFAULT '',
    is_fallback           INTEGER NOT NULL DEFAULT 0 CHECK (is_fallback IN (0, 1)),
    fallback_of_call_id   INTEGER REFERENCES provider_calls(id),
    fallback_reason       TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(fallback_reason)),
    idempotency_key       TEXT    NOT NULL CHECK (length(trim(idempotency_key)) > 0),
    attempt_no            INTEGER NOT NULL DEFAULT 1 CHECK (attempt_no >= 1),
    request_hash          TEXT    NOT NULL CHECK (length(request_hash) = 64),
    request               TEXT    NOT NULL CHECK (json_valid(request)),
    settings              TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(settings)),
    status                TEXT    NOT NULL DEFAULT 'started'
                          CHECK (status IN ('started', 'succeeded', 'failed', 'rejected', 'unknown_outcome')),
    outcome               TEXT    NOT NULL DEFAULT ''
                          CHECK (outcome IN ('', 'ok', 'image', 'refusal', 'blocked', 'no_image',
                                             'truncated', 'malformed', 'unexpected', 'error', 'interrupted')),
    failure_kind          TEXT    NOT NULL DEFAULT ''
                          CHECK (failure_kind IN ('', 'temporary', 'temporary_not_sent',
                                                  'temporary_outcome_unknown', 'stop_and_ask_human',
                                                  'permanent', 'interrupted')),
    possibly_paid         INTEGER NOT NULL DEFAULT 0 CHECK (possibly_paid IN (0, 1)),
    response              TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(response)),
    response_sha256       TEXT    CHECK (response_sha256 IS NULL OR length(response_sha256) = 64),
    response_ext          TEXT,
    response_bytes        INTEGER CHECK (response_bytes IS NULL OR response_bytes > 0),
    stop_reason           TEXT    NOT NULL DEFAULT '',
    stop_detail           TEXT    NOT NULL DEFAULT '',
    provider_request_id   TEXT    NOT NULL DEFAULT '',
    provider_response_id  TEXT    NOT NULL DEFAULT '',
    error                 TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(error)),
    sdk_retries           INTEGER NOT NULL DEFAULT 0 CHECK (sdk_retries >= 0),
    model_stage           TEXT    NOT NULL DEFAULT '',
    retirement_time       TEXT    NOT NULL DEFAULT '',
    sdk                   TEXT    NOT NULL DEFAULT '',
    usage                 TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(usage)),
    estimated_cost_micros INTEGER NOT NULL DEFAULT 0 CHECK (estimated_cost_micros >= 0),
    cost_micros           INTEGER CHECK (cost_micros IS NULL OR cost_micros >= 0),
    currency              TEXT    NOT NULL DEFAULT 'USD',
    price_ref             TEXT    NOT NULL DEFAULT '',
    started_at            TEXT    NOT NULL,
    finished_at           TEXT,
    UNIQUE (idempotency_key, request_hash, attempt_no),
    CHECK ((status = 'started') = (finished_at IS NULL)),
    CHECK ((status = 'started') = (outcome = '')),
    CHECK (status <> 'succeeded' OR outcome IN ('ok', 'image')),
    CHECK (status <> 'rejected' OR outcome IN ('refusal', 'blocked')),
    CHECK (status <> 'failed' OR outcome IN ('no_image', 'truncated', 'malformed', 'unexpected', 'error')),
    CHECK (status <> 'unknown_outcome' OR (outcome IN ('error', 'interrupted') AND possibly_paid = 1)),
    CHECK (failure_kind = '' OR outcome IN ('error', 'interrupted')),
    CHECK ((is_fallback = 1) = (fallback_of_call_id IS NOT NULL)),
    CHECK (is_fallback = 0
           OR (json_valid(fallback_reason) AND json_type(fallback_reason) = 'object'
               AND json_extract(fallback_reason, '$.reason_kind')
                   IN ('temporary', 'temporary_not_sent', 'temporary_outcome_unknown'))),
    CHECK (status <> 'succeeded' OR length(trim(served_model)) > 0),
    CHECK ((response_sha256 IS NULL) = (response_ext IS NULL)),
    CHECK ((response_sha256 IS NULL) = (response_bytes IS NULL))
) STRICT;

CREATE INDEX ix_provider_calls_job ON provider_calls(job_id, id);
CREATE INDEX ix_provider_calls_project ON provider_calls(project_id, request_hash);
CREATE INDEX ix_provider_calls_step_run ON provider_calls(step_run_id);
CREATE INDEX ix_provider_calls_key ON provider_calls(idempotency_key, request_hash, status);
-- Hooguit één reservemodel per uitgevallen aanroep.
CREATE UNIQUE INDEX ux_provider_calls_one_fallback ON provider_calls(fallback_of_call_id)
    WHERE fallback_of_call_id IS NOT NULL;

-- Wat een aanroep meetelt voor het budget. Zolang de uitkomst niet vaststaat (nog bezig, of
-- afgebroken na het versturen) telt de schatting mee: de aanroep is mogelijk betaald.
CREATE VIEW provider_call_costs AS
SELECT id,
       project_id,
       job_id,
       step_run_id,
       is_mock,
       status,
       currency,
       CASE
           WHEN status IN ('started', 'unknown_outcome')
               THEN MAX(estimated_cost_micros, COALESCE(cost_micros, 0))
           WHEN cost_micros IS NOT NULL THEN cost_micros
           WHEN possibly_paid = 1 THEN estimated_cost_micros
           ELSE 0
       END AS counted_cost_micros
FROM provider_calls;

-- ---------------------------------------------------------------- documenten van de keten
-- Versies van de JSON-documenten die de stappen maken (genormaliseerde intake, Story Brief,
-- manuscript, redactieoordeel, scènebrief, promptmanifest, QA-rapport, herzieningsplan ...).
-- Een versie is onveranderlijk. Een oordeel over een versie is zelf weer een document.
-- job_id = de productie waarin het document ontstond: bij een stap die van de uitvoering, bij een
-- besluit van een mens de productie waarover het gaat. Zo vindt een stap wat in DEZE productie
-- is vastgelegd (correcties, besluiten), ook na een vervangende productie.
CREATE TABLE artifacts (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id     INTEGER NOT NULL REFERENCES projects(id),
    kind           TEXT    NOT NULL
                   CHECK (kind IN ('intake_normalized', 'clarification_request',
                                   'personalization_analysis', 'story_brief', 'story_concept',
                                   'manuscript', 'editorial_review', 'manuscript_lock', 'storyboard',
                                   'scene_brief', 'cover_brief', 'reference_plan', 'prompt_manifest',
                                   'image_qa_report', 'comparative_qa_report', 'page_plan',
                                   'book_qa_report', 'review_package', 'feedback_analysis',
                                   'revision_plan', 'human_decision')),
    scope          TEXT    NOT NULL DEFAULT ''
                   CHECK (scope = '' OR scope = 'cover'
                          OR (scope GLOB 'scene:[1-9]*' AND substr(scope, 7) NOT GLOB '*[^0-9]*')
                          OR (scope GLOB 'image:[1-9]*' AND substr(scope, 7) NOT GLOB '*[^0-9]*')
                          OR (scope GLOB 'review:[1-9]*' AND substr(scope, 8) NOT GLOB '*[^0-9]*')
                          OR (scope GLOB 'ref:[A-Z]*' AND length(scope) <= 68
                              AND substr(scope, 5) NOT GLOB '*[^A-Z0-9-]*')),
    version_no     INTEGER NOT NULL CHECK (version_no >= 1),
    content        TEXT    NOT NULL CHECK (json_valid(content)),
    content_sha256 TEXT    NOT NULL CHECK (length(content_sha256) = 64),
    is_mock        INTEGER NOT NULL DEFAULT 0 CHECK (is_mock IN (0, 1)),
    basis          TEXT    NOT NULL
                   CHECK (basis IN ('deterministic', 'model_judgement', 'simulated', 'human')),
    sources        TEXT    NOT NULL DEFAULT '[]' CHECK (json_valid(sources)),
    step_run_id    INTEGER REFERENCES step_runs(id),
    job_id         INTEGER REFERENCES production_jobs(id),
    created_by     TEXT    NOT NULL DEFAULT '',
    created_at     TEXT    NOT NULL,
    UNIQUE (project_id, kind, scope, version_no),
    CHECK (basis <> 'simulated' OR is_mock = 1),
    CHECK (basis <> 'model_judgement' OR is_mock = 0),
    CHECK (kind <> 'human_decision'
           OR (job_id IS NOT NULL AND step_run_id IS NULL AND basis = 'human'
               AND length(trim(created_by)) > 0 AND created_by NOT LIKE 'engine:%'))
) STRICT;

CREATE INDEX ix_artifacts_step_run ON artifacts(step_run_id);
CREATE INDEX ix_artifacts_job ON artifacts(job_id, kind, scope);

-- ---------------------------------------------------------------- uitkomsten van controles
-- Eén rij per uitgevoerde controle op één doel: ook als de controle goed uitviel of niet
-- uitvoerbaar was. Zo is later te meten wat de controles misten en wat ze onterecht meldden.
CREATE TABLE qa_results (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id         INTEGER NOT NULL REFERENCES projects(id),
    step_run_id        INTEGER NOT NULL REFERENCES step_runs(id),
    provider_call_id   INTEGER REFERENCES provider_calls(id),
    rule_id            TEXT    NOT NULL CHECK (length(trim(rule_id)) > 0),
    rule_version       TEXT    NOT NULL CHECK (length(trim(rule_version)) > 0),
    level              TEXT    NOT NULL CHECK (level IN ('individual', 'comparative', 'integral')),
    target_type        TEXT    NOT NULL
                       CHECK (target_type IN ('manuscript', 'storyboard', 'scene', 'prompt', 'image',
                                              'cover', 'reference', 'layout', 'book')),
    image_id           INTEGER REFERENCES images(id),
    scene_id           INTEGER REFERENCES scenes(id),
    artifact_id        INTEGER REFERENCES artifacts(id),
    outcome            TEXT    NOT NULL CHECK (outcome IN ('pass', 'finding', 'not_executable')),
    severity           TEXT    NOT NULL DEFAULT '' CHECK (severity IN ('', 'critical', 'reject', 'signal')),
    basis              TEXT    NOT NULL
                       CHECK (basis IN ('deterministic', 'model_judgement', 'simulated')),
    is_mock            INTEGER NOT NULL DEFAULT 0 CHECK (is_mock IN (0, 1)),
    certainty          TEXT    NOT NULL DEFAULT '' CHECK (certainty IN ('', 'low', 'medium', 'high')),
    expected           TEXT    NOT NULL DEFAULT '',
    observed           TEXT    NOT NULL DEFAULT '',
    region             TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(region)),
    evidence           TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(evidence)),
    intentional_change INTEGER NOT NULL DEFAULT 0 CHECK (intentional_change IN (0, 1)),
    revision_target    TEXT    NOT NULL DEFAULT '',
    reason             TEXT    NOT NULL DEFAULT '',
    issue_id           INTEGER REFERENCES issues(id),
    reviewer           TEXT    NOT NULL DEFAULT '',
    created_at         TEXT    NOT NULL,
    CHECK ((outcome = 'finding') = (severity <> '')),
    CHECK (outcome <> 'not_executable' OR length(trim(reason)) > 0),
    CHECK (basis <> 'simulated' OR is_mock = 1),
    CHECK (basis <> 'model_judgement' OR is_mock = 0),
    CHECK (issue_id IS NULL OR (image_id IS NOT NULL AND outcome = 'finding'))
) STRICT;

CREATE INDEX ix_qa_results_project ON qa_results(project_id, rule_id);
CREATE INDEX ix_qa_results_image ON qa_results(image_id);
CREATE INDEX ix_qa_results_step_run ON qa_results(step_run_id);

-- Het oordeel van een mens over een automatische uitkomst: terecht, onterecht, gemist (de
-- controle had iets moeten melden en deed dat niet) of bewust zo gelaten ('accepted', altijd
-- met de reden erbij). De laatste rij per uitkomst geldt.
CREATE TABLE qa_labels (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id   INTEGER NOT NULL REFERENCES projects(id),
    qa_result_id INTEGER REFERENCES qa_results(id),
    label        TEXT    NOT NULL CHECK (label IN ('confirmed', 'false_positive', 'missed', 'accepted')),
    rule_id      TEXT    NOT NULL DEFAULT '',
    image_id     INTEGER REFERENCES images(id),
    scene_id     INTEGER REFERENCES scenes(id),
    issue_id     INTEGER REFERENCES issues(id),
    description  TEXT    NOT NULL DEFAULT '',
    reviewer     TEXT    NOT NULL CHECK (length(trim(reviewer)) > 0 AND reviewer NOT LIKE 'engine:%'),
    created_at   TEXT    NOT NULL,
    CHECK ((label = 'missed') = (qa_result_id IS NULL)),
    CHECK (label NOT IN ('missed', 'accepted') OR length(trim(description)) > 0)
) STRICT;

CREATE INDEX ix_qa_labels_result ON qa_labels(qa_result_id);
CREATE INDEX ix_qa_labels_project ON qa_labels(project_id, rule_id);

-- ---------------------------------------------------------------- beoordeling van het boek
-- De beoordeling van het hele boek door een mens. Een goedkeuring geldt voor precies één
-- versie van het boek (fingerprint) en alleen zolang zij de laatste beoordeling is.
CREATE TABLE book_reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id),
    decision    TEXT    NOT NULL CHECK (decision IN ('approved', 'changes_requested')),
    fingerprint TEXT    NOT NULL CHECK (length(fingerprint) = 64),
    feedback    TEXT    NOT NULL DEFAULT '[]' CHECK (json_valid(feedback)),
    note        TEXT    NOT NULL DEFAULT '',
    reviewer    TEXT    NOT NULL CHECK (length(trim(reviewer)) > 0),
    created_at  TEXT    NOT NULL,
    job_id      INTEGER REFERENCES production_jobs(id)
) STRICT;

CREATE INDEX ix_book_reviews_project ON book_reviews(project_id, id);

-- ---------------------------------------------------------------- merkmasters en referenties
-- De merkmasters (stijl en layout) gelden voor alle boeken. Alleen een mens importeert er een
-- en geeft hem vrij; de engine leest ze alleen.
CREATE TABLE brand_masters (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    master_key        TEXT    NOT NULL CHECK (length(trim(master_key)) > 0 AND master_key NOT LIKE 'MOCK%'),
    role              TEXT    NOT NULL CHECK (role IN ('style_master', 'layout_master')),
    version_no        INTEGER NOT NULL CHECK (version_no >= 1),
    sha256            TEXT    NOT NULL CHECK (length(sha256) = 64),
    file_ext          TEXT    NOT NULL,
    mime_type         TEXT    NOT NULL,
    byte_size         INTEGER NOT NULL CHECK (byte_size > 0),
    width             INTEGER NOT NULL CHECK (width > 0),
    height            INTEGER NOT NULL CHECK (height > 0),
    original_filename TEXT    NOT NULL DEFAULT '',
    properties        TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(properties)),
    source_note       TEXT    NOT NULL CHECK (length(trim(source_note)) > 0),
    rights_note       TEXT    NOT NULL DEFAULT '',
    status            TEXT    NOT NULL DEFAULT 'imported' CHECK (status IN ('imported', 'released', 'retired')),
    imported_by       TEXT    NOT NULL CHECK (length(trim(imported_by)) > 0 AND imported_by NOT LIKE 'engine:%'),
    imported_at       TEXT    NOT NULL,
    released_by       TEXT    NOT NULL DEFAULT '' CHECK (released_by NOT LIKE 'engine:%'),
    released_at       TEXT,
    retired_by        TEXT    NOT NULL DEFAULT '' CHECK (retired_by NOT LIKE 'engine:%'),
    retired_at        TEXT,
    note              TEXT    NOT NULL DEFAULT '',
    UNIQUE (master_key, version_no),
    CHECK (status <> 'released' OR (length(trim(released_by)) > 0 AND released_at IS NOT NULL)),
    CHECK (status <> 'retired' OR (length(trim(retired_by)) > 0 AND retired_at IS NOT NULL))
) STRICT;

-- Hooguit één vrijgegeven versie per master.
CREATE UNIQUE INDEX ux_brand_masters_one_released ON brand_masters(master_key) WHERE status = 'released';

-- Referentiebeelden van één project, elk met een rol, een versie en een status. 'provisional'
-- = door de engine voorlopig aangenomen; 'approved' kan alleen een mens. Een stijl- of
-- layoutreferentie in deze tabel is altijd een herkenbare proefstand-in (MOCK-...), nooit de
-- merkmaster zelf.
CREATE TABLE project_references (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id    INTEGER NOT NULL REFERENCES projects(id),
    ref_key       TEXT    NOT NULL CHECK (length(trim(ref_key)) > 0 AND ref_key NOT LIKE 'VIS-%'),
    role          TEXT    NOT NULL
                  CHECK (role IN ('character', 'location', 'object', 'style_master', 'layout_master')),
    version_no    INTEGER NOT NULL CHECK (version_no >= 1),
    image_id      INTEGER NOT NULL REFERENCES images(id),
    entity_id     INTEGER REFERENCES bible_entities(id),
    status        TEXT    NOT NULL DEFAULT 'candidate'
                  CHECK (status IN ('candidate', 'provisional', 'approved', 'rejected')),
    is_mock       INTEGER NOT NULL DEFAULT 0 CHECK (is_mock IN (0, 1)),
    usage_note    TEXT    NOT NULL DEFAULT '',
    decided_by    TEXT    NOT NULL DEFAULT '',
    decided_at    TEXT,
    decision_note TEXT    NOT NULL DEFAULT '',
    is_archived   INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_by    TEXT    NOT NULL DEFAULT '',
    created_at    TEXT    NOT NULL,
    UNIQUE (project_id, ref_key, version_no),
    CHECK (role NOT IN ('style_master', 'layout_master') OR (is_mock = 1 AND ref_key LIKE 'MOCK-%')),
    CHECK (status = 'candidate' OR (length(trim(decided_by)) > 0 AND decided_at IS NOT NULL)),
    CHECK (status <> 'approved' OR decided_by NOT LIKE 'engine:%')
) STRICT;

CREATE INDEX ix_project_references_image ON project_references(image_id);

-- ---------------------------------------------------------------- verbeterkandidaten
-- Een opmerking van een mens die op een algemene tekortkoming van het systeem wijst. Een
-- kandidaat verandert zelf niets. Vrijgeven kan alleen een mens, met bewijs van een
-- gecontroleerde proef erbij.
CREATE TABLE improvement_candidates (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id     INTEGER NOT NULL REFERENCES projects(id),
    book_review_id INTEGER REFERENCES book_reviews(id),
    target_kind    TEXT    NOT NULL
                   CHECK (target_kind IN ('standard', 'prompt_template', 'check', 'master', 'layout',
                                          'pipeline', 'other')),
    target_ref     TEXT    NOT NULL DEFAULT '',
    title          TEXT    NOT NULL CHECK (length(trim(title)) > 0),
    description    TEXT    NOT NULL DEFAULT '',
    basis          TEXT    NOT NULL
                   CHECK (basis IN ('deterministic', 'model_judgement', 'simulated', 'human')),
    status         TEXT    NOT NULL DEFAULT 'proposed'
                   CHECK (status IN ('proposed', 'testing', 'released', 'rejected')),
    test_evidence  TEXT    NOT NULL DEFAULT '[]' CHECK (json_valid(test_evidence)),
    decided_by     TEXT    NOT NULL DEFAULT '' CHECK (decided_by NOT LIKE 'engine:%'),
    decided_at     TEXT,
    decision_note  TEXT    NOT NULL DEFAULT '',
    is_archived    INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_by     TEXT    NOT NULL DEFAULT '',
    created_at     TEXT    NOT NULL,
    CHECK (status NOT IN ('released', 'rejected') OR (length(trim(decided_by)) > 0 AND decided_at IS NOT NULL)),
    CHECK (status <> 'released' OR json_array_length(test_evidence) > 0)
) STRICT;

CREATE INDEX ix_improvement_candidates_status ON improvement_candidates(status, id);

-- ====================================================================== deel 2
-- Een automatische bevinding bij een beeld staat (ook) in issues, met detected_by =
-- 'automatic'. check_id zegt welke controle haar vond (VS03, CV-07, QA-NEW02 ...).

ALTER TABLE issues ADD COLUMN check_id TEXT NOT NULL DEFAULT '';

CREATE TRIGGER issues_check_id_immutable BEFORE UPDATE OF check_id ON issues
BEGIN
    SELECT RAISE(ABORT, 'issues: een bevinding is onveranderlijk');
END;

-- ====================================================================== deel 3
-- Toevoegen mag; een bestaande rij vervangen niet. Zelfde patroon als 0003, deel 0 t/m 2:
-- <tabel>_no_replace (vóór het toevoegen) weigert een id dat al bestaat en een botsing op elke
-- andere unieke sleutel, en zet het hoogste id van dit moment klaar in id_watermarks;
-- <tabel>_id_ascending (ná het toevoegen) kijkt naar het ECHTE id van de nieuwe rij.
-- Elke nieuwe tabel met geschiedenis krijgt daarom een regel in de hulptabel.
--
-- 0003 weigert elke INSERT in id_watermarks (trigger id_watermarks_no_insert) en schrijft voor
-- hoe een latere migratie een regel toevoegt: de trigger weghalen, de regels toevoegen en de
-- trigger opnieuw aanmaken. De tekst van de trigger hieronder is letterlijk die uit 0003.

DROP TRIGGER id_watermarks_no_insert;

INSERT INTO id_watermarks (table_name, max_id) VALUES
    ('intake_submissions', 0),
    ('production_jobs', 0),
    ('production_job_configs', 0),
    ('project_budgets', 0),
    ('production_steps', 0),
    ('step_runs', 0),
    ('provider_calls', 0),
    ('artifacts', 0),
    ('qa_results', 0),
    ('qa_labels', 0),
    ('book_reviews', 0),
    ('brand_masters', 0),
    ('project_references', 0),
    ('improvement_candidates', 0);

-- Zonder voorwaarde: elke INSERT wordt geweigerd vóórdat SQLite naar botsingen kijkt. Ook een
-- INSERT OR REPLACE kan hier dus geen regel vervangen.
CREATE TRIGGER id_watermarks_no_insert BEFORE INSERT ON id_watermarks
BEGIN
    SELECT RAISE(ABORT, 'id_watermarks: deze hulptabel hoort bij de bewaking; er kan geen regel worden toegevoegd');
END;

CREATE TRIGGER intake_submissions_no_replace BEFORE INSERT ON intake_submissions
BEGIN
    SELECT RAISE(ABORT, 'intake_submissions: dit id bestaat al; een bestaande inzending kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM intake_submissions WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'intake_submissions: deze intakeversie bestaat al; een bestaande inzending kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM intake_submissions
                  WHERE source = NEW.source AND external_id = NEW.external_id
                    AND intake_version = NEW.intake_version);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM intake_submissions), 0)
    WHERE table_name = 'intake_submissions';
END;

CREATE TRIGGER production_jobs_no_replace BEFORE INSERT ON production_jobs
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: dit id bestaat al; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM production_jobs WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'production_jobs: dit project heeft al een lopende productie')
    WHERE NEW.status NOT IN ('completed', 'cancelled')
      AND EXISTS (SELECT 1 FROM production_jobs
                  WHERE project_id = NEW.project_id AND status NOT IN ('completed', 'cancelled'));
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM production_jobs), 0)
    WHERE table_name = 'production_jobs';
END;

CREATE TRIGGER production_job_configs_no_replace BEFORE INSERT ON production_job_configs
BEGIN
    SELECT RAISE(ABORT, 'production_job_configs: dit id bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM production_job_configs WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'production_job_configs: deze versie bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM production_job_configs
                  WHERE job_id = NEW.job_id AND version_no = NEW.version_no);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM production_job_configs), 0)
    WHERE table_name = 'production_job_configs';
END;

CREATE TRIGGER project_budgets_no_replace BEFORE INSERT ON project_budgets
BEGIN
    SELECT RAISE(ABORT, 'project_budgets: dit id bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM project_budgets WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'project_budgets: deze versie bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM project_budgets
                  WHERE project_id = NEW.project_id AND version_no = NEW.version_no);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM project_budgets), 0)
    WHERE table_name = 'project_budgets';
END;

CREATE TRIGGER production_steps_no_replace BEFORE INSERT ON production_steps
BEGIN
    SELECT RAISE(ABORT, 'production_steps: dit id bestaat al; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM production_steps WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'production_steps: deze stap bestaat al; een bestaande rij kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM production_steps
                  WHERE job_id = NEW.job_id AND step_key = NEW.step_key AND scope = NEW.scope);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM production_steps), 0)
    WHERE table_name = 'production_steps';
END;

CREATE TRIGGER step_runs_no_replace BEFORE INSERT ON step_runs
BEGIN
    SELECT RAISE(ABORT, 'step_runs: dit id bestaat al; een bestaande uitvoering kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM step_runs WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'step_runs: deze uitvoering bestaat al; een bestaande uitvoering kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM step_runs WHERE step_id = NEW.step_id AND run_no = NEW.run_no);
    SELECT RAISE(ABORT, 'step_runs: deze stap wordt al uitgevoerd')
    WHERE NEW.status = 'running'
      AND EXISTS (SELECT 1 FROM step_runs WHERE step_id = NEW.step_id AND status = 'running');
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM step_runs), 0)
    WHERE table_name = 'step_runs';
END;

CREATE TRIGGER provider_calls_no_replace BEFORE INSERT ON provider_calls
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: dit id bestaat al; een bestaande aanroep kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM provider_calls WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'provider_calls: deze poging bestaat al; een bestaande aanroep kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM provider_calls
                  WHERE idempotency_key = NEW.idempotency_key AND request_hash = NEW.request_hash
                    AND attempt_no = NEW.attempt_no);
    SELECT RAISE(ABORT, 'provider_calls: voor deze aanroep is al een reservemodel gebruikt')
    WHERE NEW.fallback_of_call_id IS NOT NULL
      AND EXISTS (SELECT 1 FROM provider_calls WHERE fallback_of_call_id = NEW.fallback_of_call_id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM provider_calls), 0)
    WHERE table_name = 'provider_calls';
END;

CREATE TRIGGER artifacts_no_replace BEFORE INSERT ON artifacts
BEGIN
    SELECT RAISE(ABORT, 'artifacts: dit id bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM artifacts WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'artifacts: deze versie bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM artifacts
                  WHERE project_id = NEW.project_id AND kind = NEW.kind AND scope = NEW.scope
                    AND version_no = NEW.version_no);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM artifacts), 0)
    WHERE table_name = 'artifacts';
END;

CREATE TRIGGER qa_results_no_replace BEFORE INSERT ON qa_results
BEGIN
    SELECT RAISE(ABORT, 'qa_results: dit id bestaat al; een bestaande uitkomst kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM qa_results WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM qa_results), 0)
    WHERE table_name = 'qa_results';
END;

CREATE TRIGGER qa_labels_no_replace BEFORE INSERT ON qa_labels
BEGIN
    SELECT RAISE(ABORT, 'qa_labels: dit id bestaat al; een bestaand oordeel kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM qa_labels WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM qa_labels), 0)
    WHERE table_name = 'qa_labels';
END;

CREATE TRIGGER book_reviews_no_replace BEFORE INSERT ON book_reviews
BEGIN
    SELECT RAISE(ABORT, 'book_reviews: dit id bestaat al; een bestaande beoordeling kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM book_reviews WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM book_reviews), 0)
    WHERE table_name = 'book_reviews';
END;

CREATE TRIGGER brand_masters_no_replace BEFORE INSERT ON brand_masters
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: dit id bestaat al; een bestaande master kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM brand_masters WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'brand_masters: deze versie bestaat al; een bestaande master kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM brand_masters
                  WHERE master_key = NEW.master_key AND version_no = NEW.version_no);
    SELECT RAISE(ABORT, 'brand_masters: deze master heeft al een vrijgegeven versie')
    WHERE NEW.status = 'released'
      AND EXISTS (SELECT 1 FROM brand_masters WHERE master_key = NEW.master_key AND status = 'released');
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM brand_masters), 0)
    WHERE table_name = 'brand_masters';
END;

CREATE TRIGGER project_references_no_replace BEFORE INSERT ON project_references
BEGIN
    SELECT RAISE(ABORT, 'project_references: dit id bestaat al; een bestaande referentie kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM project_references WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'project_references: deze versie bestaat al; een bestaande referentie kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM project_references
                  WHERE project_id = NEW.project_id AND ref_key = NEW.ref_key
                    AND version_no = NEW.version_no);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM project_references), 0)
    WHERE table_name = 'project_references';
END;

CREATE TRIGGER improvement_candidates_no_replace BEFORE INSERT ON improvement_candidates
BEGIN
    SELECT RAISE(ABORT, 'improvement_candidates: dit id bestaat al; een bestaande kandidaat kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM improvement_candidates WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM improvement_candidates), 0)
    WHERE table_name = 'improvement_candidates';
END;

-- Een nieuw id is 1 of hoger en hoger dan elk bestaand id (ook als de expressie voor het id
-- bij elke berekening iets anders oplevert; zie de toelichting in 0003).

CREATE TRIGGER intake_submissions_id_ascending AFTER INSERT ON intake_submissions
BEGIN
    SELECT RAISE(ABORT, 'intake_submissions: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'intake_submissions');
    SELECT RAISE(ABORT, 'intake_submissions: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'intake_submissions: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande inzending kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'intake_submissions');
END;

CREATE TRIGGER production_jobs_id_ascending AFTER INSERT ON production_jobs
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'production_jobs');
    SELECT RAISE(ABORT, 'production_jobs: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'production_jobs: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'production_jobs');
END;

CREATE TRIGGER production_job_configs_id_ascending AFTER INSERT ON production_job_configs
BEGIN
    SELECT RAISE(ABORT, 'production_job_configs: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'production_job_configs');
    SELECT RAISE(ABORT, 'production_job_configs: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'production_job_configs: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'production_job_configs');
END;

CREATE TRIGGER project_budgets_id_ascending AFTER INSERT ON project_budgets
BEGIN
    SELECT RAISE(ABORT, 'project_budgets: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'project_budgets');
    SELECT RAISE(ABORT, 'project_budgets: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'project_budgets: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'project_budgets');
END;

CREATE TRIGGER production_steps_id_ascending AFTER INSERT ON production_steps
BEGIN
    SELECT RAISE(ABORT, 'production_steps: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'production_steps');
    SELECT RAISE(ABORT, 'production_steps: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'production_steps: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'production_steps');
END;

CREATE TRIGGER step_runs_id_ascending AFTER INSERT ON step_runs
BEGIN
    SELECT RAISE(ABORT, 'step_runs: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'step_runs');
    SELECT RAISE(ABORT, 'step_runs: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'step_runs: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande uitvoering kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'step_runs');
END;

CREATE TRIGGER provider_calls_id_ascending AFTER INSERT ON provider_calls
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'provider_calls');
    SELECT RAISE(ABORT, 'provider_calls: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'provider_calls: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande aanroep kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'provider_calls');
END;

CREATE TRIGGER artifacts_id_ascending AFTER INSERT ON artifacts
BEGIN
    SELECT RAISE(ABORT, 'artifacts: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'artifacts');
    SELECT RAISE(ABORT, 'artifacts: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'artifacts: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'artifacts');
END;

CREATE TRIGGER qa_results_id_ascending AFTER INSERT ON qa_results
BEGIN
    SELECT RAISE(ABORT, 'qa_results: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'qa_results');
    SELECT RAISE(ABORT, 'qa_results: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'qa_results: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande uitkomst kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'qa_results');
END;

CREATE TRIGGER qa_labels_id_ascending AFTER INSERT ON qa_labels
BEGIN
    SELECT RAISE(ABORT, 'qa_labels: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'qa_labels');
    SELECT RAISE(ABORT, 'qa_labels: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'qa_labels: een nieuw id moet hoger zijn dan elk bestaand id; een bestaand oordeel kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'qa_labels');
END;

CREATE TRIGGER book_reviews_id_ascending AFTER INSERT ON book_reviews
BEGIN
    SELECT RAISE(ABORT, 'book_reviews: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'book_reviews');
    SELECT RAISE(ABORT, 'book_reviews: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'book_reviews: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande beoordeling kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'book_reviews');
END;

CREATE TRIGGER brand_masters_id_ascending AFTER INSERT ON brand_masters
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'brand_masters');
    SELECT RAISE(ABORT, 'brand_masters: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'brand_masters: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande master kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'brand_masters');
END;

CREATE TRIGGER project_references_id_ascending AFTER INSERT ON project_references
BEGIN
    SELECT RAISE(ABORT, 'project_references: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'project_references');
    SELECT RAISE(ABORT, 'project_references: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'project_references: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande referentie kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'project_references');
END;

CREATE TRIGGER improvement_candidates_id_ascending AFTER INSERT ON improvement_candidates
BEGIN
    SELECT RAISE(ABORT, 'improvement_candidates: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'improvement_candidates');
    SELECT RAISE(ABORT, 'improvement_candidates: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'improvement_candidates: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande kandidaat kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'improvement_candidates');
END;

-- Een id ligt vast, ook via rowid / oid / _rowid_ (alleen nodig waar nog iets mag wijzigen).

CREATE TRIGGER production_jobs_id_immutable BEFORE UPDATE ON production_jobs
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: het id van een rij ligt vast');
END;

CREATE TRIGGER production_steps_id_immutable BEFORE UPDATE ON production_steps
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'production_steps: het id van een rij ligt vast');
END;

CREATE TRIGGER step_runs_id_immutable BEFORE UPDATE ON step_runs
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'step_runs: het id van een rij ligt vast');
END;

CREATE TRIGGER provider_calls_id_immutable BEFORE UPDATE ON provider_calls
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: het id van een rij ligt vast');
END;

CREATE TRIGGER brand_masters_id_immutable BEFORE UPDATE ON brand_masters
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: het id van een rij ligt vast');
END;

CREATE TRIGGER project_references_id_immutable BEFORE UPDATE ON project_references
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'project_references: het id van een rij ligt vast');
END;

CREATE TRIGGER improvement_candidates_id_immutable BEFORE UPDATE ON improvement_candidates
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'improvement_candidates: het id van een rij ligt vast');
END;

-- "Hooguit één" geldt ook bij UPDATE OR REPLACE (zie 0003, deel 3). Bij production_jobs is dat
-- niet nodig: een afgeronde of geannuleerde productie kan niet meer van status wisselen en het
-- project van een productie ligt vast.

CREATE TRIGGER brand_masters_one_released_on_update BEFORE UPDATE ON brand_masters
WHEN NEW.status = 'released'
 AND EXISTS (SELECT 1 FROM brand_masters
             WHERE master_key = NEW.master_key AND status = 'released' AND id <> OLD.id)
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: deze master heeft al een vrijgegeven versie');
END;

-- ====================================================================== deel 4
-- Wat vastligt. Volledig onveranderlijk: intake_submissions, production_job_configs,
-- project_budgets, artifacts, qa_results, qa_labels, book_reviews. Bij de andere tabellen ligt
-- de inhoud vast en mag alleen de stand wijzigen.

CREATE TRIGGER intake_submissions_no_update BEFORE UPDATE ON intake_submissions
BEGIN
    SELECT RAISE(ABORT, 'intake_submissions: een inzending is onveranderlijk');
END;

CREATE TRIGGER production_job_configs_no_update BEFORE UPDATE ON production_job_configs
BEGIN
    SELECT RAISE(ABORT, 'production_job_configs: versies zijn onveranderlijk');
END;

CREATE TRIGGER project_budgets_no_update BEFORE UPDATE ON project_budgets
BEGIN
    SELECT RAISE(ABORT, 'project_budgets: versies zijn onveranderlijk');
END;

CREATE TRIGGER artifacts_no_update BEFORE UPDATE ON artifacts
BEGIN
    SELECT RAISE(ABORT, 'artifacts: versies zijn onveranderlijk');
END;

CREATE TRIGGER qa_results_no_update BEFORE UPDATE ON qa_results
BEGIN
    SELECT RAISE(ABORT, 'qa_results: een uitkomst van een controle is onveranderlijk');
END;

CREATE TRIGGER qa_labels_no_update BEFORE UPDATE ON qa_labels
BEGIN
    SELECT RAISE(ABORT, 'qa_labels: een oordeel is onveranderlijk');
END;

CREATE TRIGGER book_reviews_no_update BEFORE UPDATE ON book_reviews
BEGIN
    SELECT RAISE(ABORT, 'book_reviews: beoordelingen zijn onveranderlijk');
END;

-- production_jobs: status, reden, toelichting, wie eraan werkt, archiveren en tijdstippen
-- mogen wijzigen.
CREATE TRIGGER production_jobs_identity_immutable
BEFORE UPDATE OF project_id, submission_id, mode, supersedes_job_id, created_by, created_at
              ON production_jobs
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: project, inzending en soort van een productie liggen vast');
END;

-- production_steps: status, reden, invoerafdruk, uitkomst en updated_at mogen wijzigen.
CREATE TRIGGER production_steps_identity_immutable
BEFORE UPDATE OF job_id, project_id, step_key, scope, created_at ON production_steps
BEGIN
    SELECT RAISE(ABORT, 'production_steps: de stap zelf ligt vast');
END;

-- step_runs: alleen afronden mag, één keer.
CREATE TRIGGER step_runs_identity_immutable
BEFORE UPDATE OF step_id, job_id, project_id, run_no, input_fingerprint, inputs, job_config_id,
                 runner, started_at ON step_runs
BEGIN
    SELECT RAISE(ABORT, 'step_runs: het begin van een uitvoering ligt vast');
END;

CREATE TRIGGER step_runs_finished_is_final BEFORE UPDATE ON step_runs
WHEN OLD.status <> 'running'
BEGIN
    SELECT RAISE(ABORT, 'step_runs: een afgeronde uitvoering is onveranderlijk');
END;

-- provider_calls: alleen afronden mag, één keer.
CREATE TRIGGER provider_calls_identity_immutable
BEFORE UPDATE OF project_id, job_id, step_run_id, job_config_id, role, kind, provider, endpoint,
                 is_mock, requested_model, is_fallback, fallback_of_call_id, fallback_reason,
                 idempotency_key, attempt_no, request_hash, request, settings,
                 estimated_cost_micros, currency, started_at ON provider_calls
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: het verzoek van een aanroep ligt vast');
END;

CREATE TRIGGER provider_calls_finished_is_final BEFORE UPDATE ON provider_calls
WHEN OLD.status <> 'started'
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: een afgeronde aanroep is onveranderlijk');
END;

-- brand_masters: alleen de status (met wie en wanneer) en de notitie mogen wijzigen.
CREATE TRIGGER brand_masters_file_immutable
BEFORE UPDATE OF master_key, role, version_no, sha256, file_ext, mime_type, byte_size, width,
                 height, original_filename, properties, source_note, rights_note, imported_by,
                 imported_at ON brand_masters
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: het bestand en de herkomst van een master liggen vast');
END;

-- project_references: status (met wie en wanneer), gebruiksnotitie en archiveren mogen wijzigen.
CREATE TRIGGER project_references_identity_immutable
BEFORE UPDATE OF project_id, ref_key, role, version_no, image_id, entity_id, is_mock, created_by,
                 created_at ON project_references
BEGIN
    SELECT RAISE(ABORT, 'project_references: beeld, rol en versie van een referentie liggen vast');
END;

-- improvement_candidates: status, bewijs van de proef, besluit en archiveren mogen wijzigen.
CREATE TRIGGER improvement_candidates_identity_immutable
BEFORE UPDATE OF project_id, book_review_id, target_kind, target_ref, title, description, basis,
                 created_by, created_at ON improvement_candidates
BEGIN
    SELECT RAISE(ABORT, 'improvement_candidates: de melding zelf ligt vast');
END;

-- Verwijderen bestaat niet.

CREATE TRIGGER intake_submissions_no_delete BEFORE DELETE ON intake_submissions
BEGIN
    SELECT RAISE(ABORT, 'intake_submissions: inzendingen kunnen niet worden verwijderd');
END;

CREATE TRIGGER production_jobs_no_delete BEFORE DELETE ON production_jobs
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: verwijderen is niet toegestaan, annuleer of archiveer in plaats daarvan');
END;

CREATE TRIGGER production_job_configs_no_delete BEFORE DELETE ON production_job_configs
BEGIN
    SELECT RAISE(ABORT, 'production_job_configs: versies kunnen niet worden verwijderd');
END;

CREATE TRIGGER project_budgets_no_delete BEFORE DELETE ON project_budgets
BEGIN
    SELECT RAISE(ABORT, 'project_budgets: versies kunnen niet worden verwijderd');
END;

CREATE TRIGGER production_steps_no_delete BEFORE DELETE ON production_steps
BEGIN
    SELECT RAISE(ABORT, 'production_steps: stappen kunnen niet worden verwijderd');
END;

CREATE TRIGGER step_runs_no_delete BEFORE DELETE ON step_runs
BEGIN
    SELECT RAISE(ABORT, 'step_runs: uitvoeringen kunnen niet worden verwijderd');
END;

CREATE TRIGGER provider_calls_no_delete BEFORE DELETE ON provider_calls
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: aanroepen kunnen niet worden verwijderd');
END;

CREATE TRIGGER artifacts_no_delete BEFORE DELETE ON artifacts
BEGIN
    SELECT RAISE(ABORT, 'artifacts: versies kunnen niet worden verwijderd');
END;

CREATE TRIGGER qa_results_no_delete BEFORE DELETE ON qa_results
BEGIN
    SELECT RAISE(ABORT, 'qa_results: uitkomsten van controles kunnen niet worden verwijderd');
END;

CREATE TRIGGER qa_labels_no_delete BEFORE DELETE ON qa_labels
BEGIN
    SELECT RAISE(ABORT, 'qa_labels: oordelen kunnen niet worden verwijderd');
END;

CREATE TRIGGER book_reviews_no_delete BEFORE DELETE ON book_reviews
BEGIN
    SELECT RAISE(ABORT, 'book_reviews: beoordelingen kunnen niet worden verwijderd');
END;

CREATE TRIGGER brand_masters_no_delete BEFORE DELETE ON brand_masters
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: verwijderen is niet toegestaan, trek de master in');
END;

CREATE TRIGGER project_references_no_delete BEFORE DELETE ON project_references
BEGIN
    SELECT RAISE(ABORT, 'project_references: verwijderen is niet toegestaan, archiveer in plaats daarvan');
END;

CREATE TRIGGER improvement_candidates_no_delete BEFORE DELETE ON improvement_candidates
BEGIN
    SELECT RAISE(ABORT, 'improvement_candidates: verwijderen is niet toegestaan, archiveer in plaats daarvan');
END;

-- ====================================================================== deel 5
-- Statusovergangen. Dezelfde tabellen staan als gegevens in core/taxonomy.py.

CREATE TRIGGER production_jobs_status_transition BEFORE UPDATE OF status ON production_jobs
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: deze statusovergang is niet toegestaan')
    WHERE NOT (
           (OLD.status = 'queued'                AND NEW.status IN ('running', 'cancelled'))
        OR (OLD.status = 'running'               AND NEW.status IN ('queued', 'needs_input', 'blocked',
                                                                    'awaiting_human_review', 'completed',
                                                                    'cancelled'))
        OR (OLD.status = 'needs_input'           AND NEW.status IN ('queued', 'cancelled'))
        OR (OLD.status = 'blocked'               AND NEW.status IN ('queued', 'cancelled'))
        OR (OLD.status = 'awaiting_human_review' AND NEW.status IN ('revision_requested', 'approved',
                                                                    'queued', 'cancelled'))
        OR (OLD.status = 'revision_requested'    AND NEW.status IN ('running', 'cancelled'))
        OR (OLD.status = 'approved'              AND NEW.status IN ('running', 'cancelled'))
    );
END;

CREATE TRIGGER production_steps_status_transition BEFORE UPDATE OF status ON production_steps
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'production_steps: deze statusovergang is niet toegestaan')
    WHERE NOT (
           (OLD.status = 'pending'       AND NEW.status IN ('running', 'skipped'))
        OR (OLD.status = 'running'       AND NEW.status IN ('succeeded', 'failed', 'blocked',
                                                            'waiting_input', 'pending'))
        OR (OLD.status = 'succeeded'     AND NEW.status IN ('stale'))
        OR (OLD.status = 'stale'         AND NEW.status IN ('running', 'pending', 'skipped'))
        OR (OLD.status = 'failed'        AND NEW.status IN ('pending', 'stale', 'skipped'))
        OR (OLD.status = 'blocked'       AND NEW.status IN ('pending', 'stale', 'skipped'))
        OR (OLD.status = 'waiting_input' AND NEW.status IN ('pending', 'stale', 'skipped'))
        OR (OLD.status = 'skipped'       AND NEW.status IN ('pending'))
    );
    SELECT RAISE(ABORT, 'production_steps: een stap kan alleen lopen binnen een lopende productie')
    WHERE NEW.status = 'running'
      AND NOT COALESCE((SELECT status FROM production_jobs WHERE id = NEW.job_id) = 'running', 0);
    SELECT RAISE(ABORT, 'production_steps: rond eerst de lopende uitvoering van deze stap af')
    WHERE OLD.status = 'running'
      AND EXISTS (SELECT 1 FROM step_runs WHERE step_id = OLD.id AND status = 'running');
END;

CREATE TRIGGER brand_masters_status_transition BEFORE UPDATE OF status ON brand_masters
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: deze statusovergang is niet toegestaan')
    WHERE NOT (
           (OLD.status = 'imported' AND NEW.status IN ('released', 'retired'))
        OR (OLD.status = 'released' AND NEW.status IN ('retired'))
    );
END;

CREATE TRIGGER project_references_status_transition BEFORE UPDATE OF status ON project_references
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'project_references: deze statusovergang is niet toegestaan')
    WHERE NOT (
           (OLD.status = 'candidate'   AND NEW.status IN ('provisional', 'approved', 'rejected'))
        OR (OLD.status = 'provisional' AND NEW.status IN ('approved', 'rejected'))
        OR (OLD.status = 'approved'    AND NEW.status IN ('rejected'))
    );
END;

CREATE TRIGGER improvement_candidates_status_transition BEFORE UPDATE OF status ON improvement_candidates
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'improvement_candidates: deze statusovergang is niet toegestaan')
    WHERE NOT (
           (OLD.status = 'proposed' AND NEW.status IN ('testing', 'rejected'))
        OR (OLD.status = 'testing'  AND NEW.status IN ('released', 'rejected', 'proposed'))
    );
END;

-- ====================================================================== deel 6
-- Regels van de keten die de database zelf bewaakt.

-- Eén inzending hoort bij één project, een project heeft één inzending, en een nieuwe
-- intakeversie is altijd hoger dan de vorige. Zo worden twee bestellingen nooit samengevoegd.
CREATE TRIGGER intake_submissions_one_identity BEFORE INSERT ON intake_submissions
BEGIN
    SELECT RAISE(ABORT, 'intake_submissions: deze inzending hoort al bij een ander project')
    WHERE EXISTS (SELECT 1 FROM intake_submissions
                  WHERE source = NEW.source AND external_id = NEW.external_id
                    AND project_id <> NEW.project_id);
    SELECT RAISE(ABORT, 'intake_submissions: dit project hoort al bij een andere inzending')
    WHERE EXISTS (SELECT 1 FROM intake_submissions
                  WHERE project_id = NEW.project_id
                    AND (source <> NEW.source OR external_id <> NEW.external_id));
    SELECT RAISE(ABORT, 'intake_submissions: er bestaat al een nieuwere intakeversie van deze inzending')
    WHERE EXISTS (SELECT 1 FROM intake_submissions
                  WHERE source = NEW.source AND external_id = NEW.external_id
                    AND intake_version > NEW.intake_version);
END;

-- Wat een status belooft, moet er ook zijn. (De regels die een review-PDF of een vrijgegeven
-- boek vragen, staan in deel 8: zij hangen af van de exportpogingen van ronde 1.)
-- Wie een productie reserveert, staat in lease_owner; het overnemen van een verlopen
-- reservering gebeurt in Python met een voorwaardelijke UPDATE (geen klok in een trigger).
CREATE TRIGGER production_jobs_status_requirements BEFORE UPDATE OF status ON production_jobs
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: rond eerst de lopende stappen van deze productie af')
    WHERE OLD.status = 'running'
      AND EXISTS (SELECT 1 FROM production_steps WHERE job_id = OLD.id AND status = 'running');
    SELECT RAISE(ABORT, 'production_jobs: goedgekeurd kan alleen als de laatste beoordeling van het boek een goedkeuring is')
    WHERE NEW.status = 'approved'
      AND NOT COALESCE(
            (SELECT decision FROM book_reviews WHERE project_id = NEW.project_id
             ORDER BY id DESC LIMIT 1) = 'approved', 0);
    SELECT RAISE(ABORT, 'production_jobs: herzien kan alleen als de laatste beoordeling van het boek om wijzigingen vraagt')
    WHERE NEW.status = 'revision_requested'
      AND NOT COALESCE(
            (SELECT decision FROM book_reviews WHERE project_id = NEW.project_id
             ORDER BY id DESC LIMIT 1) = 'changes_requested', 0);
END;

-- Een uitvoering begint alleen bij een stap die loopt.
CREATE TRIGGER step_runs_step_running BEFORE INSERT ON step_runs
WHEN NOT COALESCE((SELECT status FROM production_steps WHERE id = NEW.step_id) = 'running', 0)
BEGIN
    SELECT RAISE(ABORT, 'step_runs: een uitvoering kan alleen beginnen bij een stap die loopt');
END;

-- Een aanroep hoort bij een lopende uitvoering van een stap.
CREATE TRIGGER provider_calls_inside_running_run BEFORE INSERT ON provider_calls
WHEN NOT COALESCE((SELECT status FROM step_runs WHERE id = NEW.step_run_id) = 'running', 0)
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: een aanroep kan alleen binnen een lopende uitvoering van een stap');
END;

-- Wat een stap vastlegt, legt hij vast zolang zijn uitvoering loopt. Een runner die zijn
-- reservering kwijt is, schrijft zo geen document en geen uitkomst meer bij: het herstel zet zijn
-- uitvoering eerst op 'interrupted' (zelfde transactie als het overnemen van de reservering).
CREATE TRIGGER artifacts_inside_running_run BEFORE INSERT ON artifacts
WHEN NEW.step_run_id IS NOT NULL
 AND NOT COALESCE((SELECT status FROM step_runs WHERE id = NEW.step_run_id) = 'running', 0)
BEGIN
    SELECT RAISE(ABORT, 'artifacts: een document van een stap kan alleen binnen een lopende uitvoering');
END;

CREATE TRIGGER qa_results_inside_running_run BEFORE INSERT ON qa_results
WHEN NOT COALESCE((SELECT status FROM step_runs WHERE id = NEW.step_run_id) = 'running', 0)
BEGIN
    SELECT RAISE(ABORT, 'qa_results: een uitkomst kan alleen binnen een lopende uitvoering van een stap');
END;

-- Nep en echt lopen nooit door elkaar: een proefproductie ('mock') gebruikt alleen
-- nepdiensten, een echte productie ('live') alleen echte.
CREATE TRIGGER provider_calls_mode_guard BEFORE INSERT ON provider_calls
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: een proefproductie gebruikt alleen nepdiensten en een echte productie alleen echte diensten')
    WHERE NOT COALESCE(
        (SELECT (mode = 'mock') = (NEW.is_mock = 1) FROM production_jobs WHERE id = NEW.job_id), 0);
END;

-- Een betaalde aanroep kan alleen met de nieuwste instellingen van de productie, en alleen
-- als een mens het budget daarvan heeft goedgekeurd.
CREATE TRIGGER provider_calls_paid_needs_approval BEFORE INSERT ON provider_calls
WHEN NEW.is_mock = 0
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: een betaalde aanroep kan alleen met de nieuwste instellingen van de productie en een budget dat een mens heeft goedgekeurd')
    WHERE NOT COALESCE(
        (SELECT c.id = (SELECT MAX(id) FROM production_job_configs WHERE job_id = NEW.job_id)
                AND length(trim(c.paid_calls_approved_by)) > 0
         FROM production_job_configs AS c
         WHERE c.id = NEW.job_config_id AND c.job_id = NEW.job_id), 0);
END;

-- Het budget wordt gecontroleerd VOOR de aanroep: de rij met de schatting moet er eerst staan.
CREATE TRIGGER provider_calls_within_budget BEFORE INSERT ON provider_calls
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: het budget van deze productie is niet toereikend voor deze aanroep')
    WHERE (SELECT COALESCE(SUM(counted_cost_micros), 0) FROM provider_call_costs WHERE job_id = NEW.job_id)
          + NEW.estimated_cost_micros
          > COALESCE((SELECT budget_micros FROM production_job_configs WHERE id = NEW.job_config_id), 0);
END;

-- Een betaalde aanroep past ook binnen het budget van het project: alle echte aanroepen van
-- alle producties van dit project samen, plus de schatting van deze aanroep.
CREATE TRIGGER provider_calls_within_project_budget BEFORE INSERT ON provider_calls
WHEN NEW.is_mock = 0
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: een betaalde aanroep kan alleen als een mens een budget voor dit project heeft vastgelegd')
    WHERE NOT EXISTS (SELECT 1 FROM project_budgets WHERE project_id = NEW.project_id);
    SELECT RAISE(ABORT, 'provider_calls: het budget van dit project is niet toereikend voor deze aanroep')
    WHERE (SELECT COALESCE(SUM(counted_cost_micros), 0) FROM provider_call_costs
           WHERE project_id = NEW.project_id AND is_mock = 0)
          + NEW.estimated_cost_micros
          > COALESCE((SELECT budget_micros FROM project_budgets WHERE project_id = NEW.project_id
                      ORDER BY version_no DESC LIMIT 1), 0);
END;

-- Een reservemodel mag alleen na een technische storing (tijdelijk onbereikbaar, time-out,
-- overbelast) van dezelfde vraag in dezelfde productie, en het is een ander model. Nooit na
-- een weigering of blokkade (status 'rejected'), nooit na 'stop_and_ask_human' of 'permanent'.
CREATE TRIGGER provider_calls_fallback_only_technical BEFORE INSERT ON provider_calls
WHEN NEW.is_fallback = 1
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: een reservemodel mag alleen na een technische storing van dezelfde vraag in hetzelfde project')
    WHERE NOT COALESCE(
        (SELECT c.project_id = NEW.project_id
                AND c.job_id = NEW.job_id
                AND c.idempotency_key = NEW.idempotency_key
                AND c.request_hash = NEW.request_hash
                AND c.status IN ('failed', 'unknown_outcome')
                AND c.failure_kind IN ('temporary', 'temporary_not_sent', 'temporary_outcome_unknown')
                AND c.failure_kind = json_extract(NEW.fallback_reason, '$.reason_kind')
         FROM provider_calls AS c WHERE c.id = NEW.fallback_of_call_id), 0);
    SELECT RAISE(ABORT, 'provider_calls: een reservemodel is een ander model dan het model dat uitviel')
    WHERE COALESCE(
        (SELECT c.provider = NEW.provider AND c.requested_model = NEW.requested_model
         FROM provider_calls AS c WHERE c.id = NEW.fallback_of_call_id), 0);
END;

-- Een geweigerde of geblokkeerde vraag wordt nooit opnieuw verstuurd, ook niet naar een ander
-- model. Een mens past eerst de invoer aan; dat geeft een andere request_hash.
CREATE TRIGGER provider_calls_never_resend_rejected BEFORE INSERT ON provider_calls
WHEN EXISTS (SELECT 1 FROM provider_calls
             WHERE project_id = NEW.project_id AND request_hash = NEW.request_hash
               AND status = 'rejected')
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: deze vraag is eerder geweigerd of geblokkeerd en wordt niet opnieuw verstuurd; een mens past eerst de invoer aan');
END;

-- De beoordeling van een boek komt van een mens. De opmerkingen zijn een lijst van
-- {target_type, target_id, comment}; wie om wijzigingen vraagt, zegt ook wat er anders moet.
-- (Dat een beoordeling alleen kan bij een review-PDF van precies deze versie, en dus bij een
-- fingerprint van 64 kleine hexadecimale tekens, staat in deel 8.)
CREATE TRIGGER book_reviews_rules BEFORE INSERT ON book_reviews
BEGIN
    SELECT RAISE(ABORT, 'book_reviews: de engine kan een boek niet zelf beoordelen')
    WHERE NEW.reviewer LIKE 'engine:%';
    SELECT RAISE(ABORT, 'book_reviews: de opmerkingen moeten een lijst zijn')
    WHERE json_type(NEW.feedback) <> 'array';
    SELECT RAISE(ABORT, 'book_reviews: elke opmerking heeft een soort (text, scene, image, cover, layout of general), een doel (een nummer of leeg) en een tekst')
    WHERE EXISTS (SELECT 1 FROM json_each(NEW.feedback) AS f
                  WHERE f.type <> 'object'
                     OR COALESCE(json_extract(f.value, '$.target_type'), '')
                        NOT IN ('text', 'scene', 'image', 'cover', 'layout', 'general')
                     OR COALESCE(json_type(f.value, '$.target_id'), 'missing') NOT IN ('integer', 'null')
                     OR COALESCE(json_type(f.value, '$.comment'), 'missing') <> 'text'
                     OR length(trim(json_extract(f.value, '$.comment'))) = 0);
    SELECT RAISE(ABORT, 'book_reviews: wie om wijzigingen vraagt, geeft minstens één opmerking')
    WHERE NEW.decision = 'changes_requested' AND json_array_length(NEW.feedback) = 0;
END;

-- Een master houdt bij elke versie dezelfde rol.
CREATE TRIGGER brand_masters_role_fixed BEFORE INSERT ON brand_masters
WHEN EXISTS (SELECT 1 FROM brand_masters WHERE master_key = NEW.master_key AND role <> NEW.role)
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: deze master heeft al een andere rol');
END;

-- ====================================================================== deel 7
-- Geen verwijzingen tussen projecten (zie 0003, deel 5): het doel moet bestaan EN bij
-- hetzelfde project horen.

CREATE TRIGGER production_jobs_same_project BEFORE INSERT ON production_jobs
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: de inzending hoort niet bij het project van deze productie')
    WHERE NOT COALESCE(
        (SELECT project_id FROM intake_submissions WHERE id = NEW.submission_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'production_jobs: er is een nieuwere intakeversie van deze inzending')
    WHERE EXISTS (SELECT 1 FROM intake_submissions AS s
                  JOIN intake_submissions AS n
                    ON n.source = s.source AND n.external_id = s.external_id
                   AND n.intake_version > s.intake_version
                  WHERE s.id = NEW.submission_id);
    SELECT RAISE(ABORT, 'production_jobs: de vervangen productie hoort niet bij hetzelfde project')
    WHERE NEW.supersedes_job_id IS NOT NULL
      AND NOT COALESCE(
        (SELECT project_id FROM production_jobs WHERE id = NEW.supersedes_job_id) = NEW.project_id, 0);
END;

CREATE TRIGGER production_steps_same_project BEFORE INSERT ON production_steps
BEGIN
    SELECT RAISE(ABORT, 'production_steps: de productie hoort niet bij het project van deze stap')
    WHERE NOT COALESCE((SELECT project_id FROM production_jobs WHERE id = NEW.job_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'production_steps: de scène hoort niet bij het project van deze stap')
    WHERE NEW.scope GLOB 'scene:*'
      AND NOT COALESCE(
            (SELECT project_id FROM scenes WHERE id = CAST(substr(NEW.scope, 7) AS INTEGER)) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'production_steps: de beoordeling hoort niet bij het project van deze stap')
    WHERE NEW.scope GLOB 'review:*'
      AND NOT COALESCE(
            (SELECT project_id FROM book_reviews WHERE id = CAST(substr(NEW.scope, 8) AS INTEGER)) = NEW.project_id, 0);
END;

CREATE TRIGGER step_runs_same_project BEFORE INSERT ON step_runs
BEGIN
    SELECT RAISE(ABORT, 'step_runs: de stap hoort niet bij de productie en het project van deze uitvoering')
    WHERE NOT COALESCE(
        (SELECT job_id = NEW.job_id AND project_id = NEW.project_id
         FROM production_steps WHERE id = NEW.step_id), 0);
    SELECT RAISE(ABORT, 'step_runs: de instellingen horen niet bij de productie van deze uitvoering')
    WHERE NOT COALESCE(
        (SELECT job_id FROM production_job_configs WHERE id = NEW.job_config_id) = NEW.job_id, 0);
END;

CREATE TRIGGER provider_calls_same_project BEFORE INSERT ON provider_calls
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: de productie hoort niet bij het project van deze aanroep')
    WHERE NOT COALESCE((SELECT project_id FROM production_jobs WHERE id = NEW.job_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'provider_calls: de uitvoering hoort niet bij de productie van deze aanroep')
    WHERE NOT COALESCE((SELECT job_id FROM step_runs WHERE id = NEW.step_run_id) = NEW.job_id, 0);
    SELECT RAISE(ABORT, 'provider_calls: de instellingen horen niet bij de productie van deze aanroep')
    WHERE NOT COALESCE((SELECT job_id FROM production_job_configs WHERE id = NEW.job_config_id) = NEW.job_id, 0);
END;

CREATE TRIGGER artifacts_same_project BEFORE INSERT ON artifacts
BEGIN
    SELECT RAISE(ABORT, 'artifacts: de uitvoering hoort niet bij het project van dit document')
    WHERE NEW.step_run_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM step_runs WHERE id = NEW.step_run_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'artifacts: de productie hoort niet bij het project van dit document')
    WHERE NEW.job_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM production_jobs WHERE id = NEW.job_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'artifacts: de uitvoering hoort niet bij de productie van dit document')
    WHERE NEW.step_run_id IS NOT NULL
      AND NOT COALESCE((SELECT job_id FROM step_runs WHERE id = NEW.step_run_id) = NEW.job_id, 0);
    SELECT RAISE(ABORT, 'artifacts: de scène hoort niet bij het project van dit document')
    WHERE NEW.scope GLOB 'scene:*'
      AND NOT COALESCE(
            (SELECT project_id FROM scenes WHERE id = CAST(substr(NEW.scope, 7) AS INTEGER)) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'artifacts: het beeld hoort niet bij het project van dit document')
    WHERE NEW.scope GLOB 'image:*'
      AND NOT COALESCE(
            (SELECT project_id FROM images WHERE id = CAST(substr(NEW.scope, 7) AS INTEGER)) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'artifacts: de beoordeling hoort niet bij het project van dit document')
    WHERE NEW.scope GLOB 'review:*'
      AND NOT COALESCE(
            (SELECT project_id FROM book_reviews WHERE id = CAST(substr(NEW.scope, 8) AS INTEGER)) = NEW.project_id, 0);
END;

-- Een nieuwe versie van een document heeft het volgende nummer.
CREATE TRIGGER artifacts_version_sequence BEFORE INSERT ON artifacts
WHEN NEW.version_no <> COALESCE((SELECT MAX(version_no) FROM artifacts
                                 WHERE project_id = NEW.project_id AND kind = NEW.kind
                                   AND scope = NEW.scope), 0) + 1
BEGIN
    SELECT RAISE(ABORT, 'artifacts: een nieuwe versie krijgt het volgende nummer');
END;

CREATE TRIGGER qa_results_same_project BEFORE INSERT ON qa_results
BEGIN
    SELECT RAISE(ABORT, 'qa_results: de uitvoering hoort niet bij het project van deze uitkomst')
    WHERE NOT COALESCE((SELECT project_id FROM step_runs WHERE id = NEW.step_run_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'qa_results: de aanroep hoort niet bij het project van deze uitkomst')
    WHERE NEW.provider_call_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM provider_calls WHERE id = NEW.provider_call_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'qa_results: het beeld hoort niet bij het project van deze uitkomst')
    WHERE NEW.image_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM images WHERE id = NEW.image_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'qa_results: de scène hoort niet bij het project van deze uitkomst')
    WHERE NEW.scene_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM scenes WHERE id = NEW.scene_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'qa_results: het document hoort niet bij het project van deze uitkomst')
    WHERE NEW.artifact_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM artifacts WHERE id = NEW.artifact_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'qa_results: de fout hoort niet bij het beeld van deze uitkomst')
    WHERE NEW.issue_id IS NOT NULL
      AND NOT COALESCE((SELECT image_id FROM issues WHERE id = NEW.issue_id) = NEW.image_id, 0);
END;

CREATE TRIGGER qa_labels_same_project BEFORE INSERT ON qa_labels
BEGIN
    SELECT RAISE(ABORT, 'qa_labels: de uitkomst hoort niet bij het project van dit oordeel')
    WHERE NEW.qa_result_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM qa_results WHERE id = NEW.qa_result_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'qa_labels: het beeld hoort niet bij het project van dit oordeel')
    WHERE NEW.image_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM images WHERE id = NEW.image_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'qa_labels: de scène hoort niet bij het project van dit oordeel')
    WHERE NEW.scene_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM scenes WHERE id = NEW.scene_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'qa_labels: de fout hoort niet bij het project van dit oordeel')
    WHERE NEW.issue_id IS NOT NULL
      AND NOT COALESCE(
            (SELECT i.project_id FROM issues AS f JOIN images AS i ON i.id = f.image_id
             WHERE f.id = NEW.issue_id) = NEW.project_id, 0);
END;

CREATE TRIGGER book_reviews_same_project BEFORE INSERT ON book_reviews
WHEN NEW.job_id IS NOT NULL
 AND NOT COALESCE((SELECT project_id FROM production_jobs WHERE id = NEW.job_id) = NEW.project_id, 0)
BEGIN
    SELECT RAISE(ABORT, 'book_reviews: de productie hoort niet bij het project van deze beoordeling');
END;

CREATE TRIGGER project_references_same_project BEFORE INSERT ON project_references
BEGIN
    SELECT RAISE(ABORT, 'project_references: het beeld hoort niet bij het project van deze referentie')
    WHERE NOT COALESCE((SELECT project_id FROM images WHERE id = NEW.image_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'project_references: het onderdeel hoort niet bij het project van deze referentie')
    WHERE NEW.entity_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM bible_entities WHERE id = NEW.entity_id) = NEW.project_id, 0);
END;

CREATE TRIGGER improvement_candidates_same_project BEFORE INSERT ON improvement_candidates
WHEN NEW.book_review_id IS NOT NULL
 AND NOT COALESCE((SELECT project_id FROM book_reviews WHERE id = NEW.book_review_id) = NEW.project_id, 0)
BEGIN
    SELECT RAISE(ABORT, 'improvement_candidates: de beoordeling hoort niet bij het project van deze kandidaat');
END;

-- ====================================================================== deel 8
-- Aansluiting op de exportpogingen van ronde 1.
--
-- AANNAME (ontwerp, "Aannames over ronde 1", A10-A12): ronde 1 gaf book_exports een kolom kind
-- (sleutel 'final' = het drukklare boek, twee bestanden) en een kolom attempt_id naar de tabel
-- met exportpogingen (hier book_export_attempts, met kind en status 'open' | 'completed' |
-- 'blocked'), en bewaakt de toegestane soorten NIET met een CHECK op de kolom. De bouwer van S0
-- neemt de echte namen over uit de migratie van ronde 1. Laat een trigger van ronde 1 alleen
-- 'final' toe, dan haalt deze migratie die eerst weg (DROP TRIGGER <naam>) en geven de triggers
-- hieronder de nieuwe lijst.
--
-- Soorten export:
--   'review'   digitale review-PDF: kaft + binnenwerk in leesvolgorde; zonder bevestigde maten
--              en zonder goedkeuring
--   'released' het vrijgegeven boek: alleen met een geldige goedkeuring
--   'final'    het drukklare boek: geldige goedkeuring EN bevestigde maten
-- Geldige goedkeuring = de LAATSTE beoordeling van het project is een goedkeuring van precies
-- deze versie van het boek (fingerprint).
--
-- Een drukklaar boek van een project dat nog nooit is beoordeeld, laat de database toe: zo
-- blijven bestaande projecten en tests werken tot pakket L2 de regel in Python voor ELK project
-- afdwingt (engine.export_output). Na de eerste beoordeling geldt de regel ook hier.

CREATE TRIGGER book_export_attempts_kind_known BEFORE INSERT ON book_export_attempts
WHEN NEW.kind NOT IN ('final', 'review', 'released')
BEGIN
    SELECT RAISE(ABORT, 'book_export_attempts: onbekende soort export');
END;

CREATE TRIGGER book_exports_kind_rules BEFORE INSERT ON book_exports
BEGIN
    SELECT RAISE(ABORT, 'book_exports: onbekende soort export')
    WHERE NEW.kind NOT IN ('final', 'review', 'released');
    SELECT RAISE(ABORT, 'book_exports: de poging hoort bij een andere soort export')
    WHERE NOT COALESCE((SELECT kind FROM book_export_attempts WHERE id = NEW.attempt_id) = NEW.kind, 0);
    SELECT RAISE(ABORT, 'book_exports: een review-PDF en een vrijgegeven boek dragen de versie van het boek (sha256 in kleine letters)')
    WHERE NEW.kind IN ('review', 'released')
      AND NOT (length(NEW.fingerprint) = 64 AND NEW.fingerprint NOT GLOB '*[^0-9a-f]*');
    SELECT RAISE(ABORT, 'book_exports: vrijgeven kan alleen met een geldige goedkeuring van precies deze versie van het boek')
    WHERE NEW.kind = 'released'
      AND NOT COALESCE((SELECT decision = 'approved' AND fingerprint = NEW.fingerprint
                        FROM book_reviews WHERE project_id = NEW.project_id
                        ORDER BY id DESC LIMIT 1), 0);
    SELECT RAISE(ABORT, 'book_exports: na een beoordeling kan een drukklaar boek alleen van precies de goedgekeurde versie')
    WHERE NEW.kind = 'final'
      AND EXISTS (SELECT 1 FROM book_reviews WHERE project_id = NEW.project_id)
      AND NOT COALESCE((SELECT decision = 'approved' AND fingerprint = NEW.fingerprint
                        FROM book_reviews WHERE project_id = NEW.project_id
                        ORDER BY id DESC LIMIT 1), 0);
    SELECT RAISE(ABORT, 'book_exports: een drukklaar boek kan alleen met bevestigde maten van de drukker')
    WHERE NEW.kind = 'final'
      AND NOT COALESCE((SELECT is_confirmed FROM print_spec_versions
                        WHERE id = NEW.print_spec_version_id) = 1, 0);
END;

-- Een beoordeling hoort bij een review-PDF van precies deze versie van het boek.
CREATE TRIGGER book_reviews_needs_review_export BEFORE INSERT ON book_reviews
WHEN NOT EXISTS (SELECT 1 FROM book_exports
                 WHERE project_id = NEW.project_id AND kind = 'review'
                   AND fingerprint = NEW.fingerprint)
BEGIN
    SELECT RAISE(ABORT, 'book_reviews: beoordelen kan alleen als er een review-PDF van precies deze versie van het boek is');
END;

-- Wat een status van de productie belooft, moet er ook zijn.
CREATE TRIGGER production_jobs_output_requirements BEFORE UPDATE OF status ON production_jobs
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: wachten op beoordeling kan alleen met een review-PDF die tijdens deze productie is gemaakt')
    WHERE NEW.status = 'awaiting_human_review'
      AND NOT EXISTS (SELECT 1 FROM book_exports
                      WHERE project_id = NEW.project_id AND kind = 'review'
                        AND created_at >= NEW.created_at);
    SELECT RAISE(ABORT, 'production_jobs: afronden kan alleen met een vrijgegeven boek van de goedgekeurde versie')
    WHERE NEW.status = 'completed'
      AND NOT COALESCE(
            (SELECT r.decision = 'approved'
                    AND EXISTS (SELECT 1 FROM book_exports AS e
                                WHERE e.project_id = NEW.project_id AND e.kind = 'released'
                                  AND e.fingerprint = r.fingerprint)
             FROM book_reviews AS r WHERE r.project_id = NEW.project_id
             ORDER BY r.id DESC LIMIT 1), 0);
END;

-- ====================================================================== deel 9
-- Het slot van migratie 0004 (deel 3) geldt ook voor de inhoud die de engine maakt: bij een
-- afgerond of gearchiveerd project liggen de documenten van de keten en de projectreferenties
-- vast, net als de Story Bible, de scènes, de prompts en de beelden. Bewust NIET op slot, zoals
-- in 0004 de beoordelingen en exports: de productie zelf, haar stappen en uitvoeringen, het
-- kasboek, de uitkomsten van controles en de labels van een mens, de beoordeling van het boek,
-- de merkmasters en de verbeterkandidaten. De engine rondt eerst de productie af en zet pas
-- daarna het project op 'completed'.
-- AANNAME (ontwerp, A21): "op slot" = status 'completed' of is_archived = 1, zoals in 0004.

CREATE TRIGGER artifacts_locked_insert BEFORE INSERT ON artifacts
WHEN EXISTS (SELECT 1 FROM projects WHERE id = NEW.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'artifacts: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER project_references_locked_insert BEFORE INSERT ON project_references
WHEN EXISTS (SELECT 1 FROM projects WHERE id = NEW.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'project_references: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER project_references_locked_update BEFORE UPDATE ON project_references
WHEN EXISTS (SELECT 1 FROM projects WHERE id = OLD.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'project_references: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;
```
