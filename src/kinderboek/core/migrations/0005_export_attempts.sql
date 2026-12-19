-- ============================================================================
-- Kinderboek - de exportpoort: een export bestaat alleen als afronding van een exportpoging
--
-- Waarom
--   Tot nu toe zat de controle vóór het drukken alleen in de engine. De kern legde elke
--   aangeleverde "PDF" vast, ook voor een leeg project met onbevestigde maten (audit van
--   18-12-2026, bevinding O1). Een tegengehouden poging liet geen spoor na (bevinding O12), en
--   bevestigen en exporteren kon zonder naam (bevinding O2). Vanaf nu:
--   * Elke export begint als exportpoging (export_attempts): van wie, wanneer en welke soort.
--   * Een poging wordt één keer afgesloten: 'completed' (er is een export), 'blocked'
--     (tegengehouden, met de redenen) of 'failed' (een technische fout, met de reden). Een poging
--     die nooit is afgesloten (bijvoorbeeld omdat de computer uitviel) blijft 'open' staan. Ook dat
--     is geschiedenis: er wordt niets weggehaald.
--   * Een nieuwe export (book_exports) hoort bij een open poging van hetzelfde project, van dezelfde
--     soort en van dezelfde persoon. Bij het toevoegen van de export sluit de database die poging
--     zelf af. Een poging levert hooguit één export op.
--   * Voor de soort 'final' (de definitieve drukbestanden) verwijst de export naar de nieuwste
--     versie van de maten van de drukker, en die versie is door iemand met naam bevestigd.
--   * Bevestigde maten van de drukker vastleggen kan alleen met een naam.
--
-- Opbouw
--   deel 1  de tabel export_attempts, en twee kolommen erbij in book_exports: kind (de soort
--           export) en attempt_id (de poging waaruit de export kwam)
--   deel 2  de bewaking uit migratie 0003 voor de nieuwe tabel: een rij kan niet worden vervangen,
--           id's lopen alleen op, het id en het project liggen vast, er wordt niets verwijderd
--   deel 3  een afgesloten poging ligt vast; van een open poging kan alleen de afloop worden vastgelegd
--   deel 4  de regels voor een nieuwe export
--   deel 5  bevestigde maten van de drukker alleen met een naam
--
-- Goed om te weten
--   * De triggers controleren de vorm en de verwijzingen: de poging bestaat, hoort bij hetzelfde
--     project, is nog open, de maten zijn bevestigd. Of de PDF-bestanden kloppen (aantal pagina's,
--     paginamaten) en of het boek klaar is om te drukken (scènes, gekozen illustraties, tekst,
--     beoordelingen en open fouten), toetst de kern vlak vóór het vastleggen
--     (core/books.py, BookService.complete_export). Wie de database met losse SQL-opdrachten vult,
--     kan ook zelf een poging openen. Wat triggers in het algemeen niet kunnen tegenhouden, staat in
--     de kop van migratie 0003.
--   * Exports van vóór deze migratie hebben geen poging (attempt_id is leeg) en de soort 'final'.
--     Ze blijven geldig en leesbaar: de regels gelden alleen voor nieuwe exports.
--   * Een nieuwe soort export (bijvoorbeeld een digitale proef-PDF voor de klant zonder bevestigde
--     maten, of een definitieve export die pas mag na goedkeuring van precies de beoordeelde versie)
--     komt er in een NIEUWE migratie. Die vervangt export_attempts_known_kind (welke soorten er zijn)
--     en book_exports_needs_attempt (welke regels per soort gelden). De soorten staan ook in
--     core/taxonomy.py (EXPORT_KINDS).
--   * Het logboek (events) krijgt bij elke poging regels: 'book.export_started', en daarna
--     'book.exported', 'book.export_blocked' of 'book.export_failed'.
--   * Exports blijven bewust NIET op slot bij een afgerond of gearchiveerd project (zie 0004).
-- ============================================================================

-- ====================================================================== deel 1

CREATE TABLE export_attempts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    kind       TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'completed', 'blocked', 'failed')),
    -- Waarom de poging is tegengehouden of mislukt: een JSON-lijst van {code, where, message}.
    reasons    TEXT NOT NULL DEFAULT '[]'
               CHECK (CASE WHEN json_valid(reasons) THEN json_type(reasons) = 'array' ELSE 0 END),
    export_id  INTEGER REFERENCES book_exports(id),
    created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
    created_at TEXT NOT NULL,
    closed_at  TEXT,
    CHECK ((status = 'open') = (closed_at IS NULL)),
    CHECK ((status = 'completed') = (export_id IS NOT NULL)),
    CHECK ((status IN ('blocked', 'failed'))
           = (CASE WHEN json_valid(reasons) THEN json_array_length(reasons) > 0 ELSE 0 END))
) STRICT;

CREATE INDEX ix_export_attempts_project ON export_attempts(project_id, id);

ALTER TABLE book_exports ADD COLUMN kind TEXT NOT NULL DEFAULT 'final';

ALTER TABLE book_exports ADD COLUMN attempt_id INTEGER REFERENCES export_attempts(id);

-- ====================================================================== deel 2
-- Hetzelfde patroon als in migratie 0003 (deel 0, 1, 2 en 4).

-- De hulptabel van de bewaking krijgt een regel voor de nieuwe tabel.
DROP TRIGGER id_watermarks_no_insert;

INSERT INTO id_watermarks (table_name, max_id) VALUES ('export_attempts', 0);

CREATE TRIGGER id_watermarks_no_insert BEFORE INSERT ON id_watermarks
BEGIN
    SELECT RAISE(ABORT, 'id_watermarks: deze hulptabel hoort bij de bewaking; er kan geen regel worden toegevoegd');
END;

CREATE TRIGGER export_attempts_no_replace BEFORE INSERT ON export_attempts
BEGIN
    SELECT RAISE(ABORT, 'export_attempts: dit id bestaat al; een bestaande poging kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM export_attempts WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM export_attempts), 0)
    WHERE table_name = 'export_attempts';
END;

CREATE TRIGGER export_attempts_id_ascending AFTER INSERT ON export_attempts
BEGIN
    SELECT RAISE(ABORT, 'export_attempts: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'export_attempts');
    SELECT RAISE(ABORT, 'export_attempts: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'export_attempts: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande poging kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'export_attempts');
END;

CREATE TRIGGER export_attempts_no_delete BEFORE DELETE ON export_attempts
BEGIN
    SELECT RAISE(ABORT, 'export_attempts: verwijderen is niet toegestaan; een exportpoging is geschiedenis');
END;

CREATE TRIGGER export_attempts_id_immutable BEFORE UPDATE ON export_attempts
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'export_attempts: het id van een rij ligt vast');
END;

CREATE TRIGGER export_attempts_project_immutable BEFORE UPDATE ON export_attempts
WHEN NEW.project_id IS NOT OLD.project_id
BEGIN
    SELECT RAISE(ABORT, 'export_attempts: een exportpoging kan niet naar een ander project worden verplaatst');
END;

-- Welke soorten export er zijn. Komt er een soort bij: deze trigger vervangen in een nieuwe migratie.
CREATE TRIGGER export_attempts_known_kind BEFORE INSERT ON export_attempts
WHEN NEW.kind NOT IN ('final')
BEGIN
    SELECT RAISE(ABORT, 'export_attempts: onbekende soort export');
END;

-- ====================================================================== deel 3
-- Een open poging wordt één keer afgesloten; daarna verandert er niets meer aan. Een poging
-- "gelukt" noemen kan alleen samen met de export die hij opleverde (dat doet deel 4 zelf).
-- Het id en het project bewaken de twee triggers van deel 2.

CREATE TRIGGER export_attempts_closed_once BEFORE UPDATE ON export_attempts
WHEN NEW.kind IS NOT OLD.kind OR NEW.status IS NOT OLD.status OR NEW.reasons IS NOT OLD.reasons
  OR NEW.export_id IS NOT OLD.export_id OR NEW.created_by IS NOT OLD.created_by
  OR NEW.created_at IS NOT OLD.created_at OR NEW.closed_at IS NOT OLD.closed_at
BEGIN
    SELECT RAISE(ABORT, 'export_attempts: een afgesloten exportpoging ligt vast')
    WHERE OLD.status <> 'open';
    SELECT RAISE(ABORT, 'export_attempts: van een open exportpoging kan alleen de afloop worden vastgelegd')
    WHERE NEW.status = 'open' OR NEW.kind IS NOT OLD.kind OR NEW.created_by IS NOT OLD.created_by
       OR NEW.created_at IS NOT OLD.created_at;
    SELECT RAISE(ABORT, 'export_attempts: een gelukte exportpoging hoort bij de export die hij opleverde')
    WHERE NEW.status = 'completed'
      AND NOT EXISTS (SELECT 1 FROM book_exports WHERE id = NEW.export_id AND attempt_id = NEW.id);
END;

-- Ook een nieuwe rij die meteen "gelukt" heet, hoort bij een export die naar die poging verwijst.
-- Alleen bij een id van 1 of hoger: een lager id weigert export_attempts_id_ascending al.
CREATE TRIGGER export_attempts_completed_has_export AFTER INSERT ON export_attempts
WHEN NEW.id >= 1 AND NEW.status = 'completed'
BEGIN
    SELECT RAISE(ABORT, 'export_attempts: een gelukte exportpoging hoort bij de export die hij opleverde')
    WHERE NOT EXISTS (SELECT 1 FROM book_exports WHERE id = NEW.export_id AND attempt_id = NEW.id);
END;

-- ====================================================================== deel 4

-- Net als de rest van een export (0002, book_exports_content_immutable) liggen ook deze twee vast.
CREATE TRIGGER book_exports_attempt_fixed BEFORE UPDATE OF kind, attempt_id ON book_exports
BEGIN
    SELECT RAISE(ABORT, 'book_exports: een export ligt vast');
END;

-- De regels voor een nieuwe export. Een controle ná het toevoegen: dan is NEW.id het echte id
-- (zie de kop van 0003). Bij een id onder de 1 weigert book_exports_id_ascending de rij al.
-- "Gelukt bij precies deze export" is ook goed: dat is dezelfde rij die opnieuw wordt geschreven,
-- wat alleen kan als de bewaking uit 0003 ontbreekt (die weigert het vervangen zelf).
-- De laatste opdracht sluit de poging af; dat gebeurt dus alleen als alle regels kloppen.
CREATE TRIGGER book_exports_needs_attempt AFTER INSERT ON book_exports
WHEN NEW.id >= 1
BEGIN
    SELECT RAISE(ABORT, 'book_exports: een export hoort bij een exportpoging; een export kan alleen via de kern worden vastgelegd')
    WHERE NEW.attempt_id IS NULL;
    SELECT RAISE(ABORT, 'book_exports: de exportpoging hoort niet bij het project van deze export')
    WHERE NOT COALESCE((SELECT project_id FROM export_attempts WHERE id = NEW.attempt_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'book_exports: de soort export is een andere dan die van de exportpoging')
    WHERE NEW.kind IS NOT (SELECT kind FROM export_attempts WHERE id = NEW.attempt_id);
    SELECT RAISE(ABORT, 'book_exports: de exportpoging is al afgesloten; een poging levert hooguit één export op')
    WHERE NOT EXISTS (SELECT 1 FROM export_attempts
                      WHERE id = NEW.attempt_id
                        AND (status = 'open' OR (status = 'completed' AND export_id = NEW.id)))
       OR EXISTS (SELECT 1 FROM book_exports WHERE attempt_id = NEW.attempt_id AND id <> NEW.id);
    SELECT RAISE(ABORT, 'book_exports: een export wordt vastgelegd door wie de exportpoging begon')
    WHERE NEW.created_by IS NOT (SELECT created_by FROM export_attempts WHERE id = NEW.attempt_id);
    SELECT RAISE(ABORT, 'book_exports: een definitieve export vraagt de nieuwste maten van de drukker, door iemand met naam bevestigd')
    WHERE NEW.kind = 'final'
      AND EXISTS (SELECT 1 FROM export_attempts WHERE id = NEW.attempt_id AND status = 'open')
      AND NOT EXISTS (
          SELECT 1 FROM print_spec_versions AS spec
          WHERE spec.id = NEW.print_spec_version_id
            AND spec.is_confirmed = 1
            AND length(trim(spec.created_by)) > 0
            AND NOT EXISTS (SELECT 1 FROM print_spec_versions AS newer
                            WHERE newer.product_id = spec.product_id AND newer.version_no > spec.version_no));
    UPDATE export_attempts SET status = 'completed', export_id = NEW.id, closed_at = NEW.created_at
    WHERE id = NEW.attempt_id AND status = 'open';
END;

-- ====================================================================== deel 5
-- Alleen een mens bevestigt de maten van de drukker, en dan staat erbij wie dat was.
-- Bestaande versies blijven staan; een bevestiging zonder naam telt bij een export niet mee (deel 4).

CREATE TRIGGER print_spec_versions_confirmed_by_name BEFORE INSERT ON print_spec_versions
WHEN NEW.is_confirmed = 1 AND length(trim(NEW.created_by)) = 0
BEGIN
    SELECT RAISE(ABORT, 'print_spec_versions: bevestigde maten worden vastgelegd met de naam van wie ze bevestigde');
END;
