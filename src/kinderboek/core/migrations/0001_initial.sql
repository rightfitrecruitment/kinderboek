-- ============================================================================
-- Kinderboek - eerste schema
--
-- Leeswijzer
--   * Een "ding" dat kan veranderen (Story Bible-onderdeel, scene, prompt) bestaat uit
--     twee tabellen: een identiteitstabel (het ding zelf) en een versietabel (elke
--     opgeslagen toestand). Versies worden alleen TOEGEVOEGD, nooit gewijzigd.
--   * De hoogste version_no is de huidige versie. "Herstellen" voegt een kopie van een
--     oude versie toe als nieuwe versie. Er bestaat dus geen aanwijzer die scheef kan lopen.
--   * Er wordt niets echt verwijderd: "verwijderen" is archiveren (is_archived = 1).
--     Triggers onderaan dit bestand dwingen dat af, wat de applicatiecode ook doet.
--   * STRICT: SQLite controleert dan echt dat in een INTEGER-kolom een getal staat.
--   * Tijdstippen zijn ISO-8601-tekst in UTC. JSON staat als tekst en wordt gecontroleerd
--     met json_valid().
-- ============================================================================

-- ---------------------------------------------------------------- projecten

CREATE TABLE projects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'draft'
                CHECK (status IN ('draft', 'in_production', 'in_review', 'completed')),
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
) STRICT;

-- ------------------------------------------------- Story Bible: onderdelen
-- kind: personalization | story | style | character | location | object
-- De lijst met soorten en hun velden staat in core/taxonomy.py.

CREATE TABLE bible_entities (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id),
    kind        TEXT NOT NULL CHECK (length(kind) > 0),
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at  TEXT NOT NULL
) STRICT;

CREATE INDEX ix_bible_entities_project ON bible_entities(project_id, kind);

-- Van deze soorten bestaat er precies een per project.
CREATE UNIQUE INDEX ux_bible_entities_singleton ON bible_entities(project_id, kind)
    WHERE kind IN ('personalization', 'story', 'style');

CREATE TABLE bible_entity_versions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_id   INTEGER NOT NULL REFERENCES bible_entities(id),
    version_no  INTEGER NOT NULL CHECK (version_no >= 1),
    name        TEXT NOT NULL CHECK (length(trim(name)) > 0),
    data        TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(data)),
    change_note TEXT NOT NULL DEFAULT '',
    created_by  TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    UNIQUE (entity_id, version_no)
) STRICT;

-- ------------------------------------------------------------------ scenes

CREATE TABLE scenes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id),
    -- Volgorde in het boek: 1..n voor actieve scenes, 0 voor gearchiveerde.
    position    INTEGER NOT NULL CHECK (position >= 0),
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at  TEXT NOT NULL
) STRICT;

CREATE INDEX ix_scenes_project ON scenes(project_id, position);

CREATE TABLE scene_versions (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    scene_id           INTEGER NOT NULL REFERENCES scenes(id),
    version_no         INTEGER NOT NULL CHECK (version_no >= 1),
    title              TEXT NOT NULL CHECK (length(trim(title)) > 0),
    story_text         TEXT NOT NULL DEFAULT '',
    illustration_brief TEXT NOT NULL DEFAULT '',
    change_note        TEXT NOT NULL DEFAULT '',
    created_by         TEXT NOT NULL DEFAULT '',
    created_at         TEXT NOT NULL,
    UNIQUE (scene_id, version_no)
) STRICT;

-- Welke personages, locaties en objecten komen in deze versie van de scene voor?
-- Hiermee kunnen we later vragen: "geef alle beelden waarin personage X voorkomt".
CREATE TABLE scene_version_entities (
    scene_version_id INTEGER NOT NULL REFERENCES scene_versions(id),
    entity_id        INTEGER NOT NULL REFERENCES bible_entities(id),
    PRIMARY KEY (scene_version_id, entity_id)
) STRICT;

CREATE INDEX ix_scene_version_entities_entity ON scene_version_entities(entity_id);

-- ----------------------------------------------------------------- prompts
-- Bij prompts bestaan versies NAAST elkaar als experimenten. Daarom is hier niet
-- "de nieuwste" leidend maar de status: hooguit een versie per prompt is 'approved'.

CREATE TABLE prompts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id),
    scene_id    INTEGER REFERENCES scenes(id),
    name        TEXT NOT NULL CHECK (length(trim(name)) > 0),
    purpose     TEXT NOT NULL DEFAULT 'illustration',
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at  TEXT NOT NULL
) STRICT;

CREATE INDEX ix_prompts_project ON prompts(project_id);

CREATE TABLE prompt_versions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    prompt_id           INTEGER NOT NULL REFERENCES prompts(id),
    version_no          INTEGER NOT NULL CHECK (version_no >= 1),
    text                TEXT NOT NULL CHECK (length(trim(text)) > 0),
    negative_text       TEXT NOT NULL DEFAULT '',
    model               TEXT NOT NULL DEFAULT '',
    settings            TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(settings)),
    status              TEXT NOT NULL DEFAULT 'experimental'
                        CHECK (status IN ('experimental', 'approved', 'superseded', 'rejected')),
    based_on_version_id INTEGER REFERENCES prompt_versions(id),
    change_note         TEXT NOT NULL DEFAULT '',
    created_by          TEXT NOT NULL DEFAULT '',
    created_at          TEXT NOT NULL,
    UNIQUE (prompt_id, version_no)
) STRICT;

-- De scheiding experimenteel / goedgekeurd wordt door de database zelf bewaakt.
CREATE UNIQUE INDEX ux_prompt_versions_one_approved ON prompt_versions(prompt_id)
    WHERE status = 'approved';

-- ------------------------------------------------------------- afbeeldingen
-- Het bestand zelf staat op schijf onder zijn sha256 (zie core/filestore.py).
-- kind = 'reference' : voorbeeld voor een of meer Story Bible-onderdelen.
-- kind = 'generated' : resultaat van een generatie, meestal voor een scene.
-- Herkomst van een gegenereerd beeld: prompt_version_id + scene_version_id + generator.

CREATE TABLE images (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id          INTEGER NOT NULL REFERENCES projects(id),
    kind                TEXT NOT NULL CHECK (kind IN ('reference', 'generated')),
    sha256              TEXT NOT NULL CHECK (length(sha256) = 64),
    file_ext            TEXT NOT NULL CHECK (file_ext IN ('png', 'jpg', 'webp')),
    mime_type           TEXT NOT NULL,
    byte_size           INTEGER NOT NULL CHECK (byte_size > 0),
    width               INTEGER NOT NULL CHECK (width > 0),
    height              INTEGER NOT NULL CHECK (height > 0),
    original_filename   TEXT NOT NULL DEFAULT '',
    title               TEXT NOT NULL DEFAULT '',
    notes               TEXT NOT NULL DEFAULT '',
    scene_id            INTEGER REFERENCES scenes(id),
    scene_version_id    INTEGER REFERENCES scene_versions(id),
    prompt_version_id   INTEGER REFERENCES prompt_versions(id),
    generator           TEXT NOT NULL DEFAULT '',
    generation_settings TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(generation_settings)),
    -- candidate | selected | rejected; alleen voor gegenereerde beelden.
    status              TEXT CHECK (status IN ('candidate', 'selected', 'rejected')),
    is_archived         INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_by          TEXT NOT NULL DEFAULT '',
    created_at          TEXT NOT NULL,
    CHECK ((kind = 'generated') = (status IS NOT NULL)),
    CHECK (kind = 'generated' OR scene_id IS NULL),
    CHECK ((scene_id IS NULL) = (scene_version_id IS NULL))
) STRICT;

CREATE INDEX ix_images_project ON images(project_id, kind);
CREATE INDEX ix_images_scene ON images(scene_id);
CREATE INDEX ix_images_sha256 ON images(sha256);

-- Per scene is hooguit een beeld "gekozen voor het boek".
CREATE UNIQUE INDEX ux_images_one_selected ON images(scene_id)
    WHERE status = 'selected';

-- Welke Story Bible-onderdelen toont een referentiebeeld?
CREATE TABLE image_entities (
    image_id  INTEGER NOT NULL REFERENCES images(id),
    entity_id INTEGER NOT NULL REFERENCES bible_entities(id),
    PRIMARY KEY (image_id, entity_id)
) STRICT;

CREATE INDEX ix_image_entities_entity ON image_entities(entity_id);

-- ----------------------------------------------- beoordelingen en fouten
-- Een beoordeling is een momentopname van een menselijk oordeel en verandert nooit meer.
-- scores: JSON {categorie: 1..5}; de categorieen staan in core/taxonomy.py.

CREATE TABLE reviews (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id   INTEGER NOT NULL REFERENCES images(id),
    verdict    TEXT NOT NULL CHECK (verdict IN ('approved', 'needs_changes', 'rejected')),
    scores     TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(scores)),
    notes      TEXT NOT NULL DEFAULT '',
    reviewer   TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
) STRICT;

CREATE INDEX ix_reviews_image ON reviews(image_id);

-- Een geconstateerde fout. De bevinding zelf (wat, waar, hoe erg) ligt vast;
-- alleen de afhandeling (status, toelichting) kan nog veranderen.
-- detected_by is nu altijd 'human'. Zodra er een automatische controle bestaat, kunnen we
-- hiermee nagaan welke fouten die controle gemist heeft.
CREATE TABLE issues (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id             INTEGER NOT NULL REFERENCES images(id),
    review_id            INTEGER REFERENCES reviews(id),
    category             TEXT NOT NULL CHECK (length(category) > 0),
    severity             TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high')),
    description          TEXT NOT NULL CHECK (length(trim(description)) > 0),
    entity_id            INTEGER REFERENCES bible_entities(id),
    compared_image_id    INTEGER REFERENCES images(id),
    detected_by          TEXT NOT NULL DEFAULT 'human' CHECK (detected_by IN ('human', 'automatic')),
    reported_by          TEXT NOT NULL DEFAULT '',
    status               TEXT NOT NULL DEFAULT 'open'
                         CHECK (status IN ('open', 'resolved', 'wont_fix', 'withdrawn')),
    resolution_note      TEXT NOT NULL DEFAULT '',
    resolved_in_image_id INTEGER REFERENCES images(id),
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL
) STRICT;

CREATE INDEX ix_issues_image ON issues(image_id);

-- ---------------------------------------------- momentopnamen van de bible
-- Een snapshot is de complete Story Bible op een moment, als een op zichzelf staand
-- JSON-document. Zo blijft een oude snapshot leesbaar, ook als het schema later verandert.

CREATE TABLE bible_snapshots (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id   INTEGER NOT NULL REFERENCES projects(id),
    version_no   INTEGER NOT NULL CHECK (version_no >= 1),
    label        TEXT NOT NULL DEFAULT '',
    note         TEXT NOT NULL DEFAULT '',
    content      TEXT NOT NULL CHECK (json_valid(content)),
    content_hash TEXT NOT NULL,
    created_by   TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    UNIQUE (project_id, version_no)
) STRICT;

-- ---------------------------------------------------------------- logboek
-- Alles wat er gebeurt wordt hier bijgeschreven. Voor zaken zonder eigen versietabel
-- (statuswijzigingen, volgorde, archiveren) is dit de enige geschiedenis.

CREATE TABLE events (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id   INTEGER REFERENCES projects(id),
    action       TEXT NOT NULL CHECK (length(action) > 0),
    subject_type TEXT NOT NULL DEFAULT '',
    subject_id   INTEGER,
    details      TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(details)),
    actor        TEXT NOT NULL DEFAULT '',
    occurred_at  TEXT NOT NULL
) STRICT;

CREATE INDEX ix_events_project ON events(project_id, id);

-- Kleine voorkeuren van de applicatie zelf (bijvoorbeeld de laatst gebruikte naam).
CREATE TABLE app_settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
) STRICT;

-- =============================================================== weergaven
-- "Het onderdeel met zijn huidige versie" in een keer opvraagbaar.

CREATE VIEW bible_entities_current AS
SELECT e.id, e.project_id, e.kind, e.is_archived, e.created_at,
       v.id AS version_id, v.version_no, v.name, v.data, v.change_note,
       v.created_by AS updated_by, v.created_at AS updated_at
FROM bible_entities AS e
JOIN bible_entity_versions AS v ON v.entity_id = e.id
WHERE v.version_no = (SELECT MAX(version_no) FROM bible_entity_versions WHERE entity_id = e.id);

CREATE VIEW scenes_current AS
SELECT s.id, s.project_id, s.position, s.is_archived, s.created_at,
       v.id AS version_id, v.version_no, v.title, v.story_text, v.illustration_brief,
       v.change_note, v.created_by AS updated_by, v.created_at AS updated_at
FROM scenes AS s
JOIN scene_versions AS v ON v.scene_id = s.id
WHERE v.version_no = (SELECT MAX(version_no) FROM scene_versions WHERE scene_id = s.id);

-- ================================================================ triggers
-- De geschiedenis is alleen-toevoegen. Deze triggers weigeren elke poging om bestaande
-- versies, beoordelingen, snapshots of logregels te wijzigen of te verwijderen.

CREATE TRIGGER bible_entity_versions_no_update BEFORE UPDATE ON bible_entity_versions
BEGIN
    SELECT RAISE(ABORT, 'bible_entity_versions: versies zijn onveranderlijk');
END;

CREATE TRIGGER scene_versions_no_update BEFORE UPDATE ON scene_versions
BEGIN
    SELECT RAISE(ABORT, 'scene_versions: versies zijn onveranderlijk');
END;

CREATE TRIGGER scene_version_entities_no_update BEFORE UPDATE ON scene_version_entities
BEGIN
    SELECT RAISE(ABORT, 'scene_version_entities: versies zijn onveranderlijk');
END;

CREATE TRIGGER reviews_no_update BEFORE UPDATE ON reviews
BEGIN
    SELECT RAISE(ABORT, 'reviews: beoordelingen zijn onveranderlijk');
END;

CREATE TRIGGER bible_snapshots_no_update BEFORE UPDATE ON bible_snapshots
BEGIN
    SELECT RAISE(ABORT, 'bible_snapshots: snapshots zijn onveranderlijk');
END;

CREATE TRIGGER events_no_update BEFORE UPDATE ON events
BEGIN
    SELECT RAISE(ABORT, 'events: het logboek is onveranderlijk');
END;

-- Bij een promptversie mag alleen de status nog veranderen.
CREATE TRIGGER prompt_versions_content_immutable
BEFORE UPDATE OF id, prompt_id, version_no, text, negative_text, model, settings,
                 based_on_version_id, change_note, created_by, created_at ON prompt_versions
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: de inhoud van een versie is onveranderlijk');
END;

-- Bij een afbeelding ligt vast welk bestand het is en bij welk project het hoort.
CREATE TRIGGER images_file_immutable
BEFORE UPDATE OF id, project_id, kind, sha256, file_ext, mime_type, byte_size, width, height,
                 original_filename, created_by, created_at ON images
BEGIN
    SELECT RAISE(ABORT, 'images: het bestand van een afbeelding is onveranderlijk');
END;

-- Bij een fout ligt de bevinding vast; alleen de afhandeling kan veranderen.
CREATE TRIGGER issues_finding_immutable
BEFORE UPDATE OF id, image_id, review_id, category, severity, description, entity_id,
                 compared_image_id, detected_by, reported_by, created_at ON issues
BEGIN
    SELECT RAISE(ABORT, 'issues: een bevinding is onveranderlijk');
END;

-- Er wordt nergens iets verwijderd. Verwijderen is archiveren.
CREATE TRIGGER projects_no_delete BEFORE DELETE ON projects
BEGIN
    SELECT RAISE(ABORT, 'projects: verwijderen is niet toegestaan, archiveer in plaats daarvan');
END;

CREATE TRIGGER bible_entities_no_delete BEFORE DELETE ON bible_entities
BEGIN
    SELECT RAISE(ABORT, 'bible_entities: verwijderen is niet toegestaan, archiveer in plaats daarvan');
END;

CREATE TRIGGER bible_entity_versions_no_delete BEFORE DELETE ON bible_entity_versions
BEGIN
    SELECT RAISE(ABORT, 'bible_entity_versions: versies kunnen niet worden verwijderd');
END;

CREATE TRIGGER scenes_no_delete BEFORE DELETE ON scenes
BEGIN
    SELECT RAISE(ABORT, 'scenes: verwijderen is niet toegestaan, archiveer in plaats daarvan');
END;

CREATE TRIGGER scene_versions_no_delete BEFORE DELETE ON scene_versions
BEGIN
    SELECT RAISE(ABORT, 'scene_versions: versies kunnen niet worden verwijderd');
END;

CREATE TRIGGER scene_version_entities_no_delete BEFORE DELETE ON scene_version_entities
BEGIN
    SELECT RAISE(ABORT, 'scene_version_entities: versies kunnen niet worden verwijderd');
END;

CREATE TRIGGER prompts_no_delete BEFORE DELETE ON prompts
BEGIN
    SELECT RAISE(ABORT, 'prompts: verwijderen is niet toegestaan, archiveer in plaats daarvan');
END;

CREATE TRIGGER prompt_versions_no_delete BEFORE DELETE ON prompt_versions
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: versies kunnen niet worden verwijderd');
END;

CREATE TRIGGER images_no_delete BEFORE DELETE ON images
BEGIN
    SELECT RAISE(ABORT, 'images: verwijderen is niet toegestaan, archiveer in plaats daarvan');
END;

CREATE TRIGGER reviews_no_delete BEFORE DELETE ON reviews
BEGIN
    SELECT RAISE(ABORT, 'reviews: beoordelingen kunnen niet worden verwijderd');
END;

CREATE TRIGGER issues_no_delete BEFORE DELETE ON issues
BEGIN
    SELECT RAISE(ABORT, 'issues: fouten kunnen niet worden verwijderd');
END;

CREATE TRIGGER bible_snapshots_no_delete BEFORE DELETE ON bible_snapshots
BEGIN
    SELECT RAISE(ABORT, 'bible_snapshots: snapshots kunnen niet worden verwijderd');
END;

CREATE TRIGGER events_no_delete BEFORE DELETE ON events
BEGIN
    SELECT RAISE(ABORT, 'events: het logboek kan niet worden gewist');
END;
