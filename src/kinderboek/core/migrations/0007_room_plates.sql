-- ============================================================================
-- Kinderboek - kamerplaten, het gezinsportret en de opmaak van een V2-boek
--
-- Waarom deze migratie: in Standaard V2 (docs/STANDAARD-V2.md, deel 3) speelt elk boek in
-- hetzelfde huis. Van elke kamer is er per kijkhoek één vaste, lege plaat: de kamerplaat. Op die
-- plaat worden de mensen en hun spullen geschilderd; de kamer zelf blijft in elk boek precies
-- gelijk. Een kamerplaat is dus net zo belangrijk als een merkmaster, en krijgt hier een eigen
-- tabel met dezelfde bewaking. Ontwerp: docs/ONTWERP-PRODUCTIE-ENGINE.md §17.5.
--
-- Afspraken (gelijk aan 0003 en 0006)
--   * Geschiedenis is alleen-toevoegen. Een betere plaat is een nieuwe versie; de vorige wordt
--     ingetrokken en blijft bewaard. Verwijderen bestaat niet.
--   * Waar een mens moet beslissen (een kamerplaat importeren, vrijgeven of intrekken; het
--     gezinsportret goed- of afkeuren) weigert de database een naam die met 'engine:' begint.
--   * Sleutels en statussen zijn Engels en staan ook in core/taxonomy.py.
--     tests/test_schema_production.py vergelijkt beide.
--
-- Opbouw
--   deel 1  de tabel met de kamerplaten
--   deel 2  de bewaking: niets vervangen, niets verwijderen, vaste gegevens, statusovergangen
--   deel 3  één beeld is nooit twee kamerplaten, en nooit ook een merkmaster
--   deel 4  het gezinsportret: alleen een mens beslist erover
--   deel 5  de opmaak van een V2-boek verwijst nooit naar een ander project
-- ============================================================================

-- ====================================================================== deel 1

-- Eén rij is één versie van één kamerplaat. room = de kamer (living_room), view = de kijkhoek
-- (whole, sofa_front), light = de stand: dag of avond. plate_key is de naam die daaruit volgt
-- (LIVING-ROOM-WHOLE-DAY), altijd in hoofdletters: zo staat dezelfde kijkhoek nooit onder twee
-- schrijfwijzen in de tabel. Een sleutel die met MOCK begint, is een proefkamer en kan hier nooit
-- staan. Er is geen kolom voor een project: een kamerplaat geldt voor alle boeken.
CREATE TABLE room_plates (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    plate_key         TEXT    NOT NULL CHECK (length(trim(plate_key)) > 0 AND plate_key NOT LIKE 'MOCK%'
                                              AND plate_key = upper(plate_key)),
    room              TEXT    NOT NULL CHECK (length(trim(room)) > 0),
    view              TEXT    NOT NULL CHECK (length(trim(view)) > 0),
    light             TEXT    NOT NULL CHECK (light IN ('day', 'evening')),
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
    UNIQUE (plate_key, version_no),
    CHECK (status <> 'released' OR (length(trim(released_by)) > 0 AND released_at IS NOT NULL)),
    CHECK (status <> 'retired' OR (length(trim(retired_by)) > 0 AND retired_at IS NOT NULL))
) STRICT;

-- Hooguit één vrijgegeven versie per kamerplaat.
CREATE UNIQUE INDEX ux_room_plates_one_released ON room_plates(plate_key) WHERE status = 'released';

-- ====================================================================== deel 2
-- Dezelfde bewaking als brand_masters in 0006 (deel 3, 4, 5 en 6 daar leggen elk slot uit). De
-- hulptabel id_watermarks krijgt haar regel zoals 0003 dat voorschrijft: de trigger weghalen, de
-- regel toevoegen en de trigger letterlijk terugzetten.

DROP TRIGGER id_watermarks_no_insert;

INSERT INTO id_watermarks (table_name, max_id) VALUES
    ('room_plates', 0);

CREATE TRIGGER id_watermarks_no_insert BEFORE INSERT ON id_watermarks
BEGIN
    SELECT RAISE(ABORT, 'id_watermarks: deze hulptabel hoort bij de bewaking; er kan geen regel worden toegevoegd');
END;

CREATE TRIGGER room_plates_initial_status BEFORE INSERT ON room_plates
WHEN NEW.status <> 'imported'
BEGIN
    SELECT RAISE(ABORT, 'room_plates: een nieuwe kamerplaat begint altijd als geïmporteerd; vrijgeven of intrekken is een aparte wijziging');
END;

CREATE TRIGGER room_plates_no_replace BEFORE INSERT ON room_plates
BEGIN
    SELECT RAISE(ABORT, 'room_plates: een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde')
    WHERE NEW.original_filename IS NULL OR NEW.properties IS NULL OR NEW.rights_note IS NULL
       OR NEW.status IS NULL OR NEW.released_by IS NULL OR NEW.retired_by IS NULL OR NEW.note IS NULL;
    SELECT RAISE(ABORT, 'room_plates: dit id bestaat al; een bestaande kamerplaat kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM room_plates WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'room_plates: deze versie bestaat al; een bestaande kamerplaat kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM room_plates
                  WHERE plate_key = NEW.plate_key AND version_no = NEW.version_no);
    SELECT RAISE(ABORT, 'room_plates: deze kamerplaat heeft al een vrijgegeven versie')
    WHERE NEW.status = 'released'
      AND EXISTS (SELECT 1 FROM room_plates WHERE plate_key = NEW.plate_key AND status = 'released');
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM room_plates), 0)
    WHERE table_name = 'room_plates';
END;

CREATE TRIGGER room_plates_id_ascending AFTER INSERT ON room_plates
BEGIN
    SELECT RAISE(ABORT, 'room_plates: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'room_plates');
    SELECT RAISE(ABORT, 'room_plates: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'room_plates: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande kamerplaat kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'room_plates');
END;

CREATE TRIGGER room_plates_id_immutable BEFORE UPDATE ON room_plates
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'room_plates: het id van een rij ligt vast');
END;

CREATE TRIGGER room_plates_one_released_on_update BEFORE UPDATE ON room_plates
WHEN NEW.status = 'released'
 AND EXISTS (SELECT 1 FROM room_plates
             WHERE plate_key = NEW.plate_key AND status = 'released' AND id <> OLD.id)
BEGIN
    SELECT RAISE(ABORT, 'room_plates: deze kamerplaat heeft al een vrijgegeven versie');
END;

-- Alleen de status (met wie en wanneer) en de notitie mogen wijzigen.
CREATE TRIGGER room_plates_file_immutable
BEFORE UPDATE OF plate_key, room, view, light, version_no, sha256, file_ext, mime_type, byte_size,
                 width, height, original_filename, properties, source_note, rights_note, imported_by,
                 imported_at ON room_plates
BEGIN
    SELECT RAISE(ABORT, 'room_plates: het bestand, de kamer en de herkomst van een kamerplaat liggen vast');
END;

CREATE TRIGGER room_plates_no_delete BEFORE DELETE ON room_plates
BEGIN
    SELECT RAISE(ABORT, 'room_plates: verwijderen is niet toegestaan, trek de kamerplaat in');
END;

CREATE TRIGGER room_plates_status_transition BEFORE UPDATE OF status ON room_plates
WHEN NEW.status IS NOT OLD.status
BEGIN
    SELECT RAISE(ABORT, 'room_plates: deze statusovergang is niet toegestaan')
    WHERE NEW.status IS NULL OR NOT (
           (OLD.status = 'imported' AND NEW.status IN ('released', 'retired'))
        OR (OLD.status = 'released' AND NEW.status IN ('retired'))
    );
END;

-- Een sleutel houdt in elke versie dezelfde kamer, kijkhoek en stand. Dat is ook nodig omdat
-- verschillende namen dezelfde sleutel kunnen geven: living + room_whole en living_room + whole
-- worden allebei LIVING-ROOM-WHOLE-DAY. Wie het eerst komt, houdt de sleutel; de ander wordt
-- geweigerd en kan nooit stilletjes de plek van een andere kijkhoek innemen.
CREATE TRIGGER room_plates_key_fixed BEFORE INSERT ON room_plates
WHEN EXISTS (SELECT 1 FROM room_plates
             WHERE plate_key = NEW.plate_key
               AND (room <> NEW.room OR view <> NEW.view OR light <> NEW.light))
BEGIN
    SELECT RAISE(ABORT, 'room_plates: deze sleutel hoort al bij een andere kamer, kijkhoek of stand');
END;

-- ====================================================================== deel 3
-- Eén beeld heeft één betekenis. Staat precies hetzelfde bestand (dezelfde sha256; grote of kleine
-- letters maken niet uit) er al onder een andere sleutel, dan is er iets verwisseld. Een nieuwe
-- versie van dezelfde kamerplaat mag het bestand van een ingetrokken versie wel weer gebruiken.

CREATE TRIGGER room_plates_one_key_per_file BEFORE INSERT ON room_plates
WHEN EXISTS (SELECT 1 FROM room_plates
             WHERE lower(sha256) = lower(NEW.sha256) AND plate_key <> NEW.plate_key)
BEGIN
    SELECT RAISE(ABORT, 'room_plates: dit bestand is al een andere kamerplaat; één beeld kan geen twee kamerplaten zijn');
END;

CREATE TRIGGER room_plates_not_a_master BEFORE INSERT ON room_plates
WHEN EXISTS (SELECT 1 FROM brand_masters WHERE lower(sha256) = lower(NEW.sha256))
BEGIN
    SELECT RAISE(ABORT, 'room_plates: dit bestand is al een merkmaster; één beeld kan niet allebei zijn');
END;

CREATE TRIGGER brand_masters_not_a_room_plate BEFORE INSERT ON brand_masters
WHEN EXISTS (SELECT 1 FROM room_plates WHERE lower(sha256) = lower(NEW.sha256))
BEGIN
    SELECT RAISE(ABORT, 'brand_masters: dit bestand is al een kamerplaat; één beeld kan niet allebei zijn');
END;

-- ====================================================================== deel 4
-- Het gezinsportret is de referentie met de vaste sleutel FAMILY-PORTRAIT. Aan dat beeld hangt hoe
-- het gezin er in het hele boek uitziet. De ouder (in deze fase: de eigenaar) geeft daarom het
-- laatste ja. Zij blijft kandidaat tot een mens haar goed- of afkeurt; de engine zet haar nooit op
-- 'voorlopig' en keurt haar ook niet af (die maakt een nieuwe versie).

CREATE TRIGGER project_references_family_portrait_role BEFORE INSERT ON project_references
WHEN upper(NEW.ref_key) = 'FAMILY-PORTRAIT' AND NEW.role <> 'character'
BEGIN
    SELECT RAISE(ABORT, 'project_references: het gezinsportret heeft altijd de rol character (personage)');
END;

CREATE TRIGGER project_references_family_portrait_not_provisional
BEFORE UPDATE OF status ON project_references
WHEN NEW.status = 'provisional' AND upper(OLD.ref_key) = 'FAMILY-PORTRAIT'
BEGIN
    SELECT RAISE(ABORT, 'project_references: het gezinsportret wordt nooit voorlopig; een mens keurt het goed of af');
END;

-- Ná het wijzigen, want pas dan staat vast welke naam er echt is opgeslagen. Alleen een besluit telt:
-- opbergen (is_archived) en de gebruiksnotitie gaan hier niet over.
CREATE TRIGGER project_references_family_portrait_human_decides
AFTER UPDATE OF status, decided_by ON project_references
WHEN upper(NEW.ref_key) = 'FAMILY-PORTRAIT' AND NEW.decided_by LIKE 'engine:%'
BEGIN
    SELECT RAISE(ABORT, 'project_references: over het gezinsportret beslist alleen een mens, nooit de engine');
END;

-- ====================================================================== deel 5
-- De opmaak van een V2-boek noemt twee dingen die 0003 (deel 5) nog niet kende: het gezinsportret
-- op pagina 2 en 3 (portrait.image_id) en de scènes van 'Zoek mee' (search.items, elk met een
-- scene_id). Ook die moeten bestaan EN bij hetzelfde project horen. Net als daar komt elke sleutel
-- uit json_tree: die laat ook zien wat achter een dubbele sleutel zit.

CREATE TRIGGER book_layout_versions_same_project_v2 BEFORE INSERT ON book_layout_versions
WHEN json_valid(NEW.data)
BEGIN
    SELECT RAISE(ABORT, 'book_layout_versions: het gezinsportret hoort niet bij het project van deze opmaak')
    WHERE EXISTS (
        SELECT 1
        FROM json_tree(NEW.data) AS portrait
        JOIN json_tree(NEW.data) AS choice ON choice.parent = portrait.id
        WHERE portrait.path = '$' AND portrait.key = 'portrait'
          AND choice.key = 'image_id' AND choice.type <> 'null'
          AND NOT COALESCE((SELECT project_id FROM images WHERE id = choice.value) = NEW.project_id, 0)
    );
    -- Van binnen naar buiten: eerst de scene_id's die niet kloppen (meestal geen), dan pas waar ze staan.
    SELECT RAISE(ABORT, 'book_layout_versions: een scène van Zoek mee hoort niet bij het project van deze opmaak')
    WHERE EXISTS (
        SELECT 1
        FROM json_tree(NEW.data) AS choice
        CROSS JOIN json_tree(NEW.data) AS item
        CROSS JOIN json_tree(NEW.data) AS items
        CROSS JOIN json_tree(NEW.data) AS search
        WHERE choice.key = 'scene_id' AND choice.type <> 'null'
          AND NOT COALESCE((SELECT project_id FROM scenes WHERE id = choice.value) = NEW.project_id, 0)
          AND item.id = choice.parent
          AND items.id = item.parent AND items.key = 'items'
          AND search.id = items.parent AND search.key = 'search' AND search.path = '$'
    );
END;
