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
--     verwijzing blijft binnen het eigen project. Daarbij: wat een trigger ziet, is wat er wordt
--     geschreven. Een NULL die SQLite pas na de triggers door een standaardwaarde vervangt
--     (INSERT OR REPLACE, UPDATE OR REPLACE), wordt geweigerd in elke nieuwe rij van een nieuwe
--     tabel (deel 3; bij book_exports de soort en de versie, deel 8), in de status van een tabel
--     met statusovergangen (deel 5) en bij drie regels van ronde 1 (deel 10). Leest een andere
--     trigger vóór het schrijven zo'n kolom, dan laat NULL daar niets door wat de standaardwaarde
--     zelf niet doorlaat (deel 10 noemt ze); elke andere kolom leest geen trigger vóór het
--     schrijven. Daar schrijft SQLite gewoon de standaardwaarde (de tests leggen dit vast).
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
--   deel 3  een bestaande rij kan niet worden vervangen; een id is 1 of hoger en ligt vast;
--           een nieuwe rij begint in de begintoestand van zijn statusmachine; geen NULL in een
--           kolom met een standaardwaarde
--   deel 4  wat vastligt en wat niet verwijderd kan worden
--   deel 5  statusovergangen
--   deel 6  regels van de keten (budget, betaalde aanroepen, reservemodel, alleen schrijven
--           binnen een lopende uitvoering, beoordeling)
--   deel 7  geen verwijzingen tussen projecten
--   deel 8  aansluiting op de exportpogingen van ronde 1 (soorten export, goedkeuring)
--   deel 9  het slot van migratie 0004 ook op documenten en projectreferenties
--   deel 10 ronde 1: geen NULL in de status van een project of promptversie, en niet in de
--           bevestiging van de maten van de drukker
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
-- Als eerste weigert <tabel>_no_replace NULL in elke kolom met NOT NULL en een standaardwaarde.
-- Bij INSERT OR REPLACE (en REPLACE INTO) zet SQLite op zo'n NULL de standaardwaarde, maar pas NA
-- de triggers vóór het toevoegen. Die zagen dan NULL, en elke vergelijking met NULL valt weg: een
-- kopie van een bestaande rij met NULL in scope, attempt_no of status verving die rij alsnog (een
-- afgeronde, betaalde aanroep verdween zo uit het kasboek), een schatting van NULL telde niet mee
-- voor het budget en een lijst opmerkingen van NULL telde niet als leeg (bevinding N1 van de
-- controle van de herstelronde van S0). Zonder NULL ziet elke trigger wat er wordt geschreven. Een
-- kolom die in de INSERT ontbreekt, krijgt zijn standaardwaarde al vóór de triggers; daarvoor
-- verandert er niets. De lijst kolommen per tabel is precies die van PRAGMA table_info (de tests
-- vergelijken beide).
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

-- De begintoestand (ontwerp §3). Een nieuwe rij met een status begint altijd in de eerste toestand
-- van zijn statusmachine: productie 'queued' (§3.1), stap 'pending' (§3.2), uitvoering 'running'
-- en aanroep 'started' (§3.3: de rij staat er vóór de aanroep), master 'imported' (§3.6),
-- referentie 'candidate' (§3.5) en verbeterkandidaat 'proposed' (§3.7). Elke volgende toestand
-- loopt via een UPDATE, en dus langs de overgangen van deel 5 en de voorwaarden van deel 6 en 8.
-- Zonder deze regel sloeg een INSERT die voorwaarden over: een stap die al loopt in een productie
-- die niet loopt, of een productie die meteen is afgerond zonder vrijgegeven boek (bevindingen F1
-- en F2 van de onafhankelijke controle van S0).
--
-- Deze triggers staan bewust vóór de <tabel>_no_replace-triggers. SQLite laat bij dezelfde
-- gebeurtenis de laatst aangemaakte trigger als eerste afgaan; deze gaan dus als laatste af. Een
-- kopie van een bestaande rij krijgt zo eerst de melding van deel 3 (dit id bestaat al, deze stap
-- wordt al uitgevoerd, ...), een rij die een andere regel breekt eerst de melding van die regel,
-- en alleen een rij die verder overal doorheen komt, stuit op de begintoestand. Een status van NULL
-- (bij INSERT OR REPLACE) weigert <tabel>_no_replace al voordat deze triggers afgaan.
CREATE TRIGGER production_jobs_initial_status BEFORE INSERT ON production_jobs
WHEN NEW.status <> 'queued'
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: een nieuwe productie begint altijd in de wachtrij; elke volgende status loopt via een toegestane overgang');
END;

CREATE TRIGGER production_steps_initial_status BEFORE INSERT ON production_steps
WHEN NEW.status <> 'pending'
BEGIN
    SELECT RAISE(ABORT, 'production_steps: een nieuwe stap begint altijd als nog niet begonnen; starten kan alleen binnen een lopende productie');
END;

CREATE TRIGGER step_runs_initial_status BEFORE INSERT ON step_runs
WHEN NEW.status <> 'running'
BEGIN
    SELECT RAISE(ABORT, 'step_runs: een nieuwe uitvoering begint altijd als bezig; afronden is een aparte wijziging');
END;

CREATE TRIGGER provider_calls_initial_status BEFORE INSERT ON provider_calls
WHEN NEW.status <> 'started'
BEGIN
    SELECT RAISE(ABORT, 'provider_calls: een aanroep wordt vastgelegd vóór het versturen, als verstuurd; afronden is een aparte wijziging');
END;

CREATE TRIGGER brand_masters_initial_status BEFORE INSERT ON brand_masters
WHEN NEW.status <> 'imported'
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: een nieuwe master begint altijd als geïmporteerd; vrijgeven of intrekken is een aparte wijziging');
END;

CREATE TRIGGER project_references_initial_status BEFORE INSERT ON project_references
WHEN NEW.status <> 'candidate'
BEGIN
    SELECT RAISE(ABORT, 'project_references: een nieuwe referentie begint altijd als kandidaat; een besluit is een aparte wijziging');
END;

CREATE TRIGGER improvement_candidates_initial_status BEFORE INSERT ON improvement_candidates
WHEN NEW.status <> 'proposed'
BEGIN
    SELECT RAISE(ABORT, 'improvement_candidates: een nieuwe verbeterkandidaat begint altijd als voorgesteld; een besluit is een aparte wijziging');
END;

CREATE TRIGGER intake_submissions_no_replace BEFORE INSERT ON intake_submissions
BEGIN
    SELECT RAISE(ABORT, 'intake_submissions: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.received_by IS NULL;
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
    SELECT RAISE(ABORT, 'production_jobs: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.status IS NULL OR NEW.status_reason IS NULL OR NEW.status_detail IS NULL
       OR NEW.lease_owner IS NULL OR NEW.is_archived IS NULL OR NEW.created_by IS NULL;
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
    SELECT RAISE(ABORT, 'production_job_configs: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.paid_calls_approved_by IS NULL OR NEW.change_note IS NULL OR NEW.created_by IS NULL;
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
    SELECT RAISE(ABORT, 'project_budgets: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.note IS NULL;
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
    SELECT RAISE(ABORT, 'production_steps: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.scope IS NULL OR NEW.status IS NULL OR NEW.status_reason IS NULL
       OR NEW.input_fingerprint IS NULL OR NEW.outputs IS NULL;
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
    SELECT RAISE(ABORT, 'step_runs: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.status IS NULL OR NEW.inputs IS NULL OR NEW.outputs IS NULL OR NEW.error_kind IS NULL
       OR NEW.error_message IS NULL OR NEW.error_detail IS NULL;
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
    SELECT RAISE(ABORT, 'provider_calls: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.endpoint IS NULL OR NEW.served_model IS NULL OR NEW.is_fallback IS NULL
       OR NEW.fallback_reason IS NULL OR NEW.attempt_no IS NULL OR NEW.settings IS NULL
       OR NEW.status IS NULL OR NEW.outcome IS NULL OR NEW.failure_kind IS NULL
       OR NEW.possibly_paid IS NULL OR NEW.response IS NULL OR NEW.stop_reason IS NULL
       OR NEW.stop_detail IS NULL OR NEW.provider_request_id IS NULL OR NEW.provider_response_id IS NULL
       OR NEW.error IS NULL OR NEW.sdk_retries IS NULL OR NEW.model_stage IS NULL
       OR NEW.retirement_time IS NULL OR NEW.sdk IS NULL OR NEW.usage IS NULL
       OR NEW.estimated_cost_micros IS NULL OR NEW.currency IS NULL OR NEW.price_ref IS NULL;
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
    SELECT RAISE(ABORT, 'artifacts: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.scope IS NULL OR NEW.is_mock IS NULL OR NEW.sources IS NULL OR NEW.created_by IS NULL;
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
    SELECT RAISE(ABORT, 'qa_results: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.severity IS NULL OR NEW.is_mock IS NULL OR NEW.certainty IS NULL OR NEW.expected IS NULL
       OR NEW.observed IS NULL OR NEW.region IS NULL OR NEW.evidence IS NULL
       OR NEW.intentional_change IS NULL OR NEW.revision_target IS NULL OR NEW.reason IS NULL
       OR NEW.reviewer IS NULL;
    SELECT RAISE(ABORT, 'qa_results: dit id bestaat al; een bestaande uitkomst kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM qa_results WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM qa_results), 0)
    WHERE table_name = 'qa_results';
END;

CREATE TRIGGER qa_labels_no_replace BEFORE INSERT ON qa_labels
BEGIN
    SELECT RAISE(ABORT, 'qa_labels: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.rule_id IS NULL OR NEW.description IS NULL;
    SELECT RAISE(ABORT, 'qa_labels: dit id bestaat al; een bestaand oordeel kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM qa_labels WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM qa_labels), 0)
    WHERE table_name = 'qa_labels';
END;

CREATE TRIGGER book_reviews_no_replace BEFORE INSERT ON book_reviews
BEGIN
    SELECT RAISE(ABORT, 'book_reviews: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.feedback IS NULL OR NEW.note IS NULL;
    SELECT RAISE(ABORT, 'book_reviews: dit id bestaat al; een bestaande beoordeling kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM book_reviews WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM book_reviews), 0)
    WHERE table_name = 'book_reviews';
END;

CREATE TRIGGER brand_masters_no_replace BEFORE INSERT ON brand_masters
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.original_filename IS NULL OR NEW.properties IS NULL OR NEW.rights_note IS NULL
       OR NEW.status IS NULL OR NEW.released_by IS NULL OR NEW.retired_by IS NULL OR NEW.note IS NULL;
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
    SELECT RAISE(ABORT, 'project_references: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.status IS NULL OR NEW.is_mock IS NULL OR NEW.usage_note IS NULL OR NEW.decided_by IS NULL
       OR NEW.decision_note IS NULL OR NEW.is_archived IS NULL OR NEW.created_by IS NULL;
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
    SELECT RAISE(ABORT, 'improvement_candidates: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.target_ref IS NULL OR NEW.description IS NULL OR NEW.status IS NULL
       OR NEW.test_evidence IS NULL OR NEW.decided_by IS NULL OR NEW.decision_note IS NULL
       OR NEW.is_archived IS NULL OR NEW.created_by IS NULL;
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
--
-- NULL is nooit een toegestane nieuwe status. Bij UPDATE OR REPLACE ... SET status = NULL zet
-- SQLite na deze triggers de standaardwaarde (de begintoestand) in de rij; zonder "NEW.status IS
-- NULL OR" liet de vergelijking met NULL dat door, en ging een goedgekeurde productie zo terug naar
-- de wachtrij, een geslaagde stap naar 'pending', een vrijgegeven master naar 'imported' en een
-- goedgekeurde referentie naar 'candidate' (bevinding N2 van de controle van de herstelronde van S0).

CREATE TRIGGER production_jobs_status_transition BEFORE UPDATE OF status ON production_jobs
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'production_jobs: deze statusovergang is niet toegestaan')
    WHERE NEW.status IS NULL OR NOT (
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
    WHERE NEW.status IS NULL OR NOT (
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
    WHERE NEW.status IS NULL OR NOT (
           (OLD.status = 'imported' AND NEW.status IN ('released', 'retired'))
        OR (OLD.status = 'released' AND NEW.status IN ('retired'))
    );
END;

CREATE TRIGGER project_references_status_transition BEFORE UPDATE OF status ON project_references
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'project_references: deze statusovergang is niet toegestaan')
    WHERE NEW.status IS NULL OR NOT (
           (OLD.status = 'candidate'   AND NEW.status IN ('provisional', 'approved', 'rejected'))
        OR (OLD.status = 'provisional' AND NEW.status IN ('approved', 'rejected'))
        OR (OLD.status = 'approved'    AND NEW.status IN ('rejected'))
    );
END;

CREATE TRIGGER improvement_candidates_status_transition BEFORE UPDATE OF status ON improvement_candidates
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'improvement_candidates: deze statusovergang is niet toegestaan')
    WHERE NEW.status IS NULL OR NOT (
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
-- Aansluiting op de exportpogingen van ronde 1 (migratie 0005).
--
-- Ronde 1 gaf book_exports een kolom kind (sleutel 'final' = het drukklare boek, twee bestanden)
-- en een kolom attempt_id naar de tabel export_attempts (met kind en status 'open' | 'completed' |
-- 'blocked' | 'failed'). De soorten staan daar niet in een CHECK, maar in de trigger
-- export_attempts_known_kind, die alleen 'final' toeliet. Deze migratie haalt die trigger weg en
-- maakt hem opnieuw, met de nieuwe lijst en dezelfde melding.
--
-- Wat 0005 verder bewaakt, blijft zoals het is: book_exports_needs_attempt (na het toevoegen) eist
-- bij elke soort een open poging van hetzelfde project, met dezelfde soort en dezelfde maker, en
-- bij 'final' de nieuwste maten van de drukker, door iemand met naam bevestigd. Daarom staan een
-- onbekende soort, een poging van een andere soort en onbevestigde maten hieronder niet nog eens:
-- de soort van een export is die van zijn poging, en die soort kent export_attempts_known_kind.
-- (Een tweede controle vóór het toevoegen zou de meldingen van 0005 verdringen.)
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
--
-- book_exports_kind_rules weigert eerst NULL in kind en fingerprint, de twee kolommen met een
-- standaardwaarde die deze regels lezen (zie deel 3): bij INSERT OR REPLACE werd een soort van NULL
-- na deze trigger 'final', en kwam zo een drukklaar boek langs de goedkeuring, en een versie van NULL
-- werd '' bij een review-PDF (bevinding N1 van de controle van de herstelronde van S0). De andere
-- kolommen met een standaardwaarde (note, is_archived, created_by) leest geen trigger vóór het
-- toevoegen; book_exports_needs_attempt van 0005 kijkt ná het toevoegen, naar wat er staat.

DROP TRIGGER export_attempts_known_kind;

CREATE TRIGGER export_attempts_known_kind BEFORE INSERT ON export_attempts
WHEN NEW.kind NOT IN ('final', 'review', 'released')
BEGIN
    SELECT RAISE(ABORT, 'export_attempts: onbekende soort export');
END;

CREATE TRIGGER book_exports_kind_rules BEFORE INSERT ON book_exports
BEGIN
    SELECT RAISE(ABORT, 'book_exports: de soort en de versie van het boek kunnen niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.kind IS NULL OR NEW.fingerprint IS NULL;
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

-- ====================================================================== deel 10
-- Wat een trigger ziet, is wat er wordt geschreven, ook bij drie regels van ronde 1 (zie deel 3 en
-- 5). Drie triggers van 0004 en 0005 lezen vóór het schrijven een kolom met een standaardwaarde, en
-- daar liet NULL (bij UPDATE OR REPLACE en INSERT OR REPLACE) de regel overslaan, waarna SQLite de
-- standaardwaarde schreef (bevinding N3 van de controle van de herstelronde van S0, en de sweep
-- over alle tabellen die erop volgde):
--   * projects_status_transition (0004): SET status = NULL zette een project in productie, in
--     beoordeling of afgerond terug op 'draft'; een afgerond project ging zo van het slot, zonder
--     heropenen;
--   * prompt_versions_status_transition (0004): SET status = NULL zette een goedgekeurde
--     promptversie terug op 'experimental' (in de eindtoestanden 'superseded' en 'rejected'
--     weigerde 0004 NULL al, want daaruit vertrekt geen overgang);
--   * print_spec_versions_confirmed_by_name (0005): bevestigde maten met created_by NULL werden
--     vastgelegd met een lege naam.
-- 0001-0005 blijven ongewijzigd. Deze triggers staan ernaast, weigeren alleen NULL en gaan als
-- eerste af (de laatst aangemaakte trigger eerst; zie deel 3), dus voordat de regel van ronde 1
-- NULL ziet. Een gewone opdracht met NULL krijgt nu ook deze melding in plaats van de Engelse
-- melding van SQLite over NOT NULL.
--
-- De andere triggers van ronde 1 die zo'n kolom lezen, laten met NULL niets door wat ze met de
-- standaardwaarde zelf niet doorlaten (tests/test_schema_production.py legt dat vast):
--   * prompt_versions_no_replace (0003) leest de status van een nieuwe versie: NULL wordt
--     'experimental', en de regel gaat alleen over 'approved';
--   * projects_status_fixed_while_archived (0004) leest is_archived: NULL wordt 0 (niet
--     gearchiveerd), en een project terugzetten mag; de status bewaakt projects_status_not_null;
--   * export_attempts_closed_once (0005) leest status en reasons: NULL wordt 'open' en '[]'. Een
--     afgesloten poging weigert hij op OLD.status, en de CHECK's van de tabel zien wat er staat.

CREATE TRIGGER projects_status_not_null BEFORE UPDATE OF status ON projects
WHEN NEW.status IS NULL
BEGIN
    SELECT RAISE(ABORT, 'projects: een status kan niet NULL zijn; deze statusovergang is niet toegestaan');
END;

CREATE TRIGGER prompt_versions_status_not_null BEFORE UPDATE OF status ON prompt_versions
WHEN NEW.status IS NULL
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: een status kan niet NULL zijn; deze statusovergang is niet toegestaan');
END;

CREATE TRIGGER print_spec_versions_no_null BEFORE INSERT ON print_spec_versions
WHEN NEW.is_confirmed IS NULL OR NEW.created_by IS NULL
BEGIN
    SELECT RAISE(ABORT, 'print_spec_versions: de bevestiging en de naam van wie bevestigde kunnen niet NULL zijn; laat de kolom weg of geef een waarde');
END;
