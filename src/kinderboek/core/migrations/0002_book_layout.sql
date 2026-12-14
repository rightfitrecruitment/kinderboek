-- ============================================================================
-- Kinderboek - opmaak en export van het boek
--
-- Drie nieuwe tabellen; de bestaande tabellen blijven ongewijzigd.
--   * book_layout_versions   de opmaak van een boek: per opgeslagen toestand een
--                            JSON-document (welke indeling per scene, omslag, lettergrootte).
--   * print_spec_versions    de aanleverspecificatie van de drukker per product (maten in mm)
--                            en of die maten bevestigd zijn aan de hand van de officiele opgave.
--   * book_exports           elke definitieve export: twee PDF-bestanden (binnenwerk en omslag)
--                            en een verantwoording van wat erin zit.
--
-- Net als in de rest van het systeem: versies worden alleen TOEGEVOEGD (hoogste version_no is
-- de huidige), er wordt niets verwijderd, en triggers dwingen dat af.
-- De PDF-bestanden zelf staan in de bestandsopslag, onder hun SHA-256-hash.
-- ============================================================================

-- ------------------------------------------------------------------- opmaak
-- Een document per versie. De toegestane waarden staan in core/taxonomy.py.

CREATE TABLE book_layout_versions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id  INTEGER NOT NULL REFERENCES projects(id),
    version_no  INTEGER NOT NULL CHECK (version_no >= 1),
    data        TEXT NOT NULL CHECK (json_valid(data)),
    change_note TEXT NOT NULL DEFAULT '',
    created_by  TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    UNIQUE (project_id, version_no)
) STRICT;

-- -------------------------------------------------------- drukspecificatie
-- product_id: de productcode van de drukker, bijvoorbeeld 'boek_hc_21x21'.
-- is_confirmed = 1: iemand heeft de maten overgenomen uit de officiele aanleverspecificatie.
-- Zonder bevestigde maten is een definitieve export niet mogelijk.

CREATE TABLE print_spec_versions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id   TEXT NOT NULL CHECK (length(trim(product_id)) > 0),
    version_no   INTEGER NOT NULL CHECK (version_no >= 1),
    data         TEXT NOT NULL CHECK (json_valid(data)),
    is_confirmed INTEGER NOT NULL DEFAULT 0 CHECK (is_confirmed IN (0, 1)),
    source_note  TEXT NOT NULL DEFAULT '',
    created_by   TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    UNIQUE (product_id, version_no)
) STRICT;

-- ------------------------------------------------------------------ exports
-- manifest: JSON met de gebruikte specificatie, scene- en beeldversies, de gemeten paginamaten
-- en de waarschuwingen van de controle. Daarmee is later na te gaan wat er precies gedrukt is.

CREATE TABLE book_exports (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id            INTEGER NOT NULL REFERENCES projects(id),
    layout_version_id     INTEGER REFERENCES book_layout_versions(id),
    print_spec_version_id INTEGER REFERENCES print_spec_versions(id),
    page_count            INTEGER NOT NULL CHECK (page_count >= 1),
    interior_sha256       TEXT NOT NULL CHECK (length(interior_sha256) = 64),
    interior_bytes        INTEGER NOT NULL CHECK (interior_bytes > 0),
    cover_sha256          TEXT NOT NULL CHECK (length(cover_sha256) = 64),
    cover_bytes           INTEGER NOT NULL CHECK (cover_bytes > 0),
    fingerprint           TEXT NOT NULL DEFAULT '',
    manifest              TEXT NOT NULL CHECK (json_valid(manifest)),
    note                  TEXT NOT NULL DEFAULT '',
    is_archived           INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_by            TEXT NOT NULL DEFAULT '',
    created_at            TEXT NOT NULL
) STRICT;

CREATE INDEX ix_book_exports_project ON book_exports(project_id, id);

-- ------------------------------------------------------------------ bewaking

CREATE TRIGGER book_layout_versions_no_update BEFORE UPDATE ON book_layout_versions
BEGIN
    SELECT RAISE(ABORT, 'book_layout_versions: versies zijn onveranderlijk');
END;

CREATE TRIGGER book_layout_versions_no_delete BEFORE DELETE ON book_layout_versions
BEGIN
    SELECT RAISE(ABORT, 'book_layout_versions: versies kunnen niet worden verwijderd');
END;

CREATE TRIGGER print_spec_versions_no_update BEFORE UPDATE ON print_spec_versions
BEGIN
    SELECT RAISE(ABORT, 'print_spec_versions: versies zijn onveranderlijk');
END;

CREATE TRIGGER print_spec_versions_no_delete BEFORE DELETE ON print_spec_versions
BEGIN
    SELECT RAISE(ABORT, 'print_spec_versions: versies kunnen niet worden verwijderd');
END;

-- Bij een export mag alleen nog 'gearchiveerd' veranderen.
CREATE TRIGGER book_exports_content_immutable
BEFORE UPDATE OF id, project_id, layout_version_id, print_spec_version_id, page_count,
                 interior_sha256, interior_bytes, cover_sha256, cover_bytes, fingerprint,
                 manifest, note, created_by, created_at ON book_exports
BEGIN
    SELECT RAISE(ABORT, 'book_exports: een export ligt vast');
END;

CREATE TRIGGER book_exports_no_delete BEFORE DELETE ON book_exports
BEGIN
    SELECT RAISE(ABORT, 'book_exports: verwijderen is niet toegestaan, archiveer in plaats daarvan');
END;
