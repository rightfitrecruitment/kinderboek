-- ============================================================================
-- Kinderboek - extra bewaking: geschiedenis en de grens tussen projecten
--
-- Dit bestand voegt triggers toe, plus één kleine hulptabel voor die triggers (id_watermarks).
-- Geen bestaande tabel verandert en geen bestaande rij wordt aangeraakt. Een rij die al in de
-- database stond en een nieuwe regel schendt, blijft dus staan zoals hij is. Een verwijzing
-- tussen twee projecten die er al stond, meldt "Gegevens controleren" (Backend.check_integrity).
--
-- Waarom dit nodig is
--   1. De triggers uit 0001 en 0002 weigeren UPDATE en DELETE op de geschiedenis. SQLite kent
--      daarnaast INSERT OR REPLACE, REPLACE INTO en UPDATE OR REPLACE. Botst zo'n opdracht op
--      een unieke sleutel, dan gooit SQLite zelf de oude rij weg ZONDER de DELETE-triggers af
--      te laten gaan (tenzij de verbinding "PRAGMA recursive_triggers = ON" heeft; core/db.py
--      zet dat aan, maar een verbinding van buiten de applicatie doet dat niet). Zo kon een
--      beoordeling of een scèneversie alsnog worden overschreven.
--   2. Een id kon via de schuilnamen rowid, oid en _rowid_ worden gewijzigd, ook waar een
--      trigger "UPDATE OF id" dat moest tegenhouden: die let alleen op de letterlijke naam.
--   3. Bij scènes, prompts en Story Bible-onderdelen kon het project worden gewijzigd, en een
--      rij kon verwijzen naar iets van een ander project (een beeld bij de scène van een ander
--      boek). Bij persoonlijke kinderboeken mag dat nooit.
--
-- Opbouw
--   deel 0  de hulptabel id_watermarks
--   deel 1  een bestaande rij kan niet worden vervangen bij het toevoegen (alle tabellen met
--           geschiedenis, elke unieke sleutel): een controle vóór en een controle ná het toevoegen
--   deel 2  een id ligt vast, ook via rowid / oid / _rowid_
--   deel 3  de regels "hooguit één" gelden ook bij UPDATE OR REPLACE
--   deel 4  het project van een rij ligt vast
--   deel 5  geen verwijzingen tussen projecten
--
-- Goed om te weten
--   * Waarom deel 1 het id twee keer controleert. Bij "INSERT ... VALUES (...)" rekent SQLite de
--     expressie voor het id TWEE keer uit: één keer voor NEW.id in de BEFORE INSERT-trigger en één
--     keer voor de rij die echt wordt geschreven. Met een expressie die elke keer iets anders
--     oplevert (random()) ziet de BEFORE-trigger dus een ander id dan de rij krijgt. De controle
--     vóór het toevoegen is daarom niet genoeg. In een AFTER INSERT-trigger is NEW.id wél het
--     echte id. Daar geldt: een nieuw id is hoger dan het hoogste id van vlak vóór de toevoeging.
--     Dat hoogste id zet de BEFORE-trigger klaar in id_watermarks. Mislukt de controle achteraf,
--     dan draait SQLite de hele opdracht terug, ook het weggooien van de oude rij door REPLACE.
--   * Gevolg: id's lopen alleen op. Een zelf opgegeven id dat niet hoger is dan het hoogste id van
--     de tabel wordt geweigerd, ook als dat nummer nog vrij is. De applicatie geeft nooit zelf een
--     id op; SQLite deelt ze uit.
--   * In een BEFORE INSERT-trigger is NEW.id -1 zolang SQLite het id nog moet uitdelen. Daarom
--     kijkt de controle vooraf alleen naar id's van 1 en hoger, en weigert de controle achteraf
--     elk id onder de 1: een rij met zo'n id zou anders buiten de bewaking vallen.
--   * Alle andere kolommen rekent SQLite één keer uit: wat een BEFORE-trigger ziet, is wat er
--     wordt geschreven (nagegaan met SQLite 3.45 en 3.53; tests/test_integrity_db.py bewaakt het).
--     De overige unieke sleutels en de regels van deel 5 worden daarom vooraf gecontroleerd.
--   * Omdat deel 1 vóór de botsing ingrijpt, werken INSERT OR IGNORE en
--     INSERT ... ON CONFLICT DO UPDATE/NOTHING op deze tabellen niet meer bij een botsing: ze
--     geven dan een fout. De applicatie gebruikt die alleen op app_settings (geen geschiedenis).
--   * Deel 5 is streng: het doel van een verwijzing moet bestaan EN bij hetzelfde project horen.
--     Bij een wijziging wordt alleen gekeken naar een verwijzing die echt verandert, zodat een
--     oude rij met een verkeerde verwijzing nog wel gearchiveerd of afgehandeld kan worden.
--   * De opmaak van een boek is een JSON-document. De trigger in deel 5 kent daarvan twee
--     plekken: cover.image_id (een beeld) en de sleutels van scenes (scène-id's). Hij bekijkt
--     ELKE keer dat zo'n sleutel voorkomt, ook als dezelfde sleutel twee keer in het document
--     staat of met een JSON-escape is geschreven: de ene lezer neemt bij een dubbele sleutel de
--     eerste, de andere (Python) de laatste. Wie de betekenis van die plekken wijzigt, vervangt
--     die trigger in een nieuwe migratie.
--
-- Wat triggers NIET kunnen tegenhouden
--   Triggers beschermen tegen fouten en tegen losse SQL-opdrachten, niet tegen iemand die de
--   bewaking zelf buiten werking stelt. Bekende wegen eromheen:
--   * Het schema wijzigen (DROP TRIGGER, PRAGMA writable_schema). Backend.check_integrity
--     vergelijkt het schema met de migraties en meldt een trigger die ontbreekt of is veranderd.
--   * Triggers uitzetten voor de eigen verbinding (sqlite3_db_config met
--     SQLITE_DBCONFIG_ENABLE_TRIGGER; in Python: Connection.setconfig). Dan geldt geen enkele
--     bewaking uit 0001, 0002 of dit bestand, en achteraf is dat niet te zien: de triggers
--     staan er nog.
--   * Eigen tijdelijke triggers (CREATE TEMP TRIGGER) op de eigen verbinding. Die gaan vóór de
--     triggers van de database af. Met RAISE(IGNORE) in zo'n tijdelijke AFTER INSERT-trigger
--     worden de latere AFTER-triggers overgeslagen terwijl de rij blijft staan. Samen met een
--     id-expressie die twee keer iets anders oplevert kan zo de controle achteraf uit deel 1
--     worden ontlopen. De controles vooraf (BEFORE) zijn hier niet gevoelig voor: RAISE(IGNORE)
--     in een tijdelijke BEFORE-trigger slaat ook de bewerking zelf over.
--   * Een eigen "authorizer" op de eigen verbinding (sqlite3_set_authorizer; in Python:
--     Connection.set_authorizer). Die kan elke kolom die een trigger leest als leeg (NULL) laten
--     lezen. Dan ziet de bewaking niets meer en kan een rij toch worden vervangen. Achteraf is
--     dat niet te zien.
--   * Schrijven binnen een bestaande waarde met "incremental BLOB I/O" (sqlite3_blob_write; in
--     Python: Connection.blobopen). Dat is geen SQL-opdracht: er gaat geen trigger en geen CHECK
--     af. De lengte van de waarde blijft gelijk, de inhoud kan veranderen. Achteraf niet te zien.
--   * PRAGMA ignore_check_constraints op de eigen verbinding zet de CHECK-regels uit 0001 en 0002
--     uit. Een opmaak die geen strikte JSON is (bijvoorbeeld met NaN) komt dan ook langs de
--     trigger voor de opmaak in deel 5: die bekijkt alleen geldige JSON. "Gegevens controleren"
--     meldt zo'n rij wel (integrity_check, en de verwijzing naar een ander project).
--   * Een verbinding van buiten de applicatie heeft standaard "PRAGMA foreign_keys = OFF". Een
--     verwijzing naar iets dat niet bestaat wordt dan niet geweigerd (behalve waar deel 5 het
--     doel controleert); "Gegevens controleren" meldt hem wel (foreign_key_check).
--   * Het databasebestand zelf bewerken of vervangen, met een ander programma of door een oude
--     kopie terug te zetten. Een beschadigd bestand meldt "Gegevens controleren"; een nette
--     wijziging van een waarde is achteraf niet te zien.
--   * Rijen TOEVOEGEN kan altijd (een logregel erbij, een versie met een hoger nummer). Dat kan
--     een tabel ook dichtzetten: na een rij met het hoogst mogelijke id (9223372036854775807,
--     alleen met losse SQL) is er geen hoger id meer. Bij de tabellen met AUTOINCREMENT deed
--     SQLite dat al zelf ("database or disk is full"; ook als iemand de teller in sqlite_sequence
--     zo hoog zet). Bij scene_version_entities komt het door deel 1: dicht bij twijfel.
--     "Gegevens controleren" meldt dit niet.
--   * schema_migrations, app_settings en image_entities zijn geen geschiedenis; daar mag een rij
--     wel worden vervangen. Bij image_entities blijft dat binnen één project.
--   De verbindingen van de applicatie hebben "PRAGMA recursive_triggers = ON": daar gaat bij
--   REPLACE ook de DELETE-trigger uit 0001/0002 af. Dat is het tweede slot op de deur.
-- ============================================================================

-- ====================================================================== deel 0
-- Hulptabel van de bewaking. Per tabel met geschiedenis één regel: het hoogste id van vlak
-- vóór de laatste toevoeging. De BEFORE INSERT-trigger van die tabel zet de waarde klaar, de
-- AFTER INSERT-trigger vergelijkt er het echte id van de nieuwe rij mee (zie deel 1).
--
-- Dit zijn geen productiegegevens. De waarde (max_id) wordt vóór elk gebruik opnieuw berekend;
-- wie hem met de hand wijzigt, bereikt daar niets mee. De regels zelf liggen vast: er kan er
-- geen bij, geen af, en een regel kan niet van naam of plek wisselen. Ontbreekt een regel toch
-- (dat kan alleen als iemand de triggers hieronder weghaalt), dan kan er in die tabel niets
-- meer worden toegevoegd: dicht bij twijfel. Backend.check_integrity meldt een regel die mist.
--
-- Komt er later een tabel met geschiedenis bij, dan haalt die migratie id_watermarks_no_insert
-- weg, voegt de regel toe en maakt de trigger opnieuw aan.

CREATE TABLE id_watermarks (
    table_name TEXT PRIMARY KEY,
    max_id     INTEGER NOT NULL
) STRICT;

INSERT INTO id_watermarks (table_name, max_id) VALUES
    ('projects', 0),
    ('bible_entities', 0),
    ('bible_entity_versions', 0),
    ('scenes', 0),
    ('scene_versions', 0),
    ('scene_version_entities', 0),
    ('prompts', 0),
    ('prompt_versions', 0),
    ('images', 0),
    ('reviews', 0),
    ('issues', 0),
    ('bible_snapshots', 0),
    ('events', 0),
    ('book_layout_versions', 0),
    ('print_spec_versions', 0),
    ('book_exports', 0);

-- Zonder voorwaarde: elke INSERT wordt geweigerd vóórdat SQLite naar botsingen kijkt. Ook een
-- INSERT OR REPLACE kan hier dus geen regel vervangen.
CREATE TRIGGER id_watermarks_no_insert BEFORE INSERT ON id_watermarks
BEGIN
    SELECT RAISE(ABORT, 'id_watermarks: deze hulptabel hoort bij de bewaking; er kan geen regel worden toegevoegd');
END;

CREATE TRIGGER id_watermarks_no_delete BEFORE DELETE ON id_watermarks
BEGIN
    SELECT RAISE(ABORT, 'id_watermarks: deze hulptabel hoort bij de bewaking; een regel kan niet worden verwijderd');
END;

CREATE TRIGGER id_watermarks_rows_fixed BEFORE UPDATE ON id_watermarks
WHEN NEW.table_name IS NOT OLD.table_name OR NEW.rowid IS NOT OLD.rowid
BEGIN
    SELECT RAISE(ABORT, 'id_watermarks: deze hulptabel hoort bij de bewaking; alleen de waarde van een regel kan wijzigen');
END;

-- ====================================================================== deel 1
-- Toevoegen mag; een bestaande rij vervangen niet. Per tabel twee triggers.
--
-- <tabel>_no_replace (vóór het toevoegen): weigert een id dat al bestaat en een botsing op elke
-- andere unieke index (ook de gedeeltelijke), en zet het hoogste id van dit moment klaar in
-- id_watermarks.
--
-- <tabel>_id_ascending (ná het toevoegen): kijkt naar het ECHTE id van de nieuwe rij. Dat moet
-- 1 of hoger zijn en hoger dan het klaargezette hoogste id. Zo kan ook een id-expressie die bij
-- elke berekening iets anders oplevert geen bestaande rij vervangen.

CREATE TRIGGER projects_no_replace BEFORE INSERT ON projects
BEGIN
    SELECT RAISE(ABORT, 'projects: dit id bestaat al; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM projects WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM projects), 0)
    WHERE table_name = 'projects';
END;

CREATE TRIGGER projects_id_ascending AFTER INSERT ON projects
BEGIN
    SELECT RAISE(ABORT, 'projects: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'projects');
    SELECT RAISE(ABORT, 'projects: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'projects: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'projects');
END;

CREATE TRIGGER bible_entities_no_replace BEFORE INSERT ON bible_entities
BEGIN
    SELECT RAISE(ABORT, 'bible_entities: dit id bestaat al; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM bible_entities WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'bible_entities: dit onderdeel bestaat al voor dit project; een bestaande rij kan niet worden vervangen')
    WHERE NEW.kind IN ('personalization', 'story', 'style')
      AND EXISTS (SELECT 1 FROM bible_entities WHERE project_id = NEW.project_id AND kind = NEW.kind);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM bible_entities), 0)
    WHERE table_name = 'bible_entities';
END;

CREATE TRIGGER bible_entities_id_ascending AFTER INSERT ON bible_entities
BEGIN
    SELECT RAISE(ABORT, 'bible_entities: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'bible_entities');
    SELECT RAISE(ABORT, 'bible_entities: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'bible_entities: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'bible_entities');
END;

CREATE TRIGGER bible_entity_versions_no_replace BEFORE INSERT ON bible_entity_versions
BEGIN
    SELECT RAISE(ABORT, 'bible_entity_versions: dit id bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM bible_entity_versions WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'bible_entity_versions: deze versie bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM bible_entity_versions
                  WHERE entity_id = NEW.entity_id AND version_no = NEW.version_no);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM bible_entity_versions), 0)
    WHERE table_name = 'bible_entity_versions';
END;

CREATE TRIGGER bible_entity_versions_id_ascending AFTER INSERT ON bible_entity_versions
BEGIN
    SELECT RAISE(ABORT, 'bible_entity_versions: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'bible_entity_versions');
    SELECT RAISE(ABORT, 'bible_entity_versions: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'bible_entity_versions: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'bible_entity_versions');
END;

CREATE TRIGGER scenes_no_replace BEFORE INSERT ON scenes
BEGIN
    SELECT RAISE(ABORT, 'scenes: dit id bestaat al; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM scenes WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM scenes), 0)
    WHERE table_name = 'scenes';
END;

CREATE TRIGGER scenes_id_ascending AFTER INSERT ON scenes
BEGIN
    SELECT RAISE(ABORT, 'scenes: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'scenes');
    SELECT RAISE(ABORT, 'scenes: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'scenes: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'scenes');
END;

CREATE TRIGGER scene_versions_no_replace BEFORE INSERT ON scene_versions
BEGIN
    SELECT RAISE(ABORT, 'scene_versions: dit id bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM scene_versions WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'scene_versions: deze versie bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM scene_versions
                  WHERE scene_id = NEW.scene_id AND version_no = NEW.version_no);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM scene_versions), 0)
    WHERE table_name = 'scene_versions';
END;

CREATE TRIGGER scene_versions_id_ascending AFTER INSERT ON scene_versions
BEGIN
    SELECT RAISE(ABORT, 'scene_versions: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'scene_versions');
    SELECT RAISE(ABORT, 'scene_versions: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'scene_versions: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'scene_versions');
END;

-- Deze tabel heeft geen eigen id-kolom, maar SQLite geeft elke rij wel een verborgen rowid,
-- en ook daarop kan REPLACE botsen.
CREATE TRIGGER scene_version_entities_no_replace BEFORE INSERT ON scene_version_entities
BEGIN
    SELECT RAISE(ABORT, 'scene_version_entities: deze rij bestaat al; een bestaande rij kan niet worden vervangen')
    WHERE NEW.rowid > 0 AND EXISTS (SELECT 1 FROM scene_version_entities WHERE rowid = NEW.rowid);
    SELECT RAISE(ABORT, 'scene_version_entities: deze koppeling bestaat al; een bestaande rij kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM scene_version_entities
                  WHERE scene_version_id = NEW.scene_version_id AND entity_id = NEW.entity_id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(rowid) FROM scene_version_entities), 0)
    WHERE table_name = 'scene_version_entities';
END;

CREATE TRIGGER scene_version_entities_id_ascending AFTER INSERT ON scene_version_entities
BEGIN
    SELECT RAISE(ABORT, 'scene_version_entities: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'scene_version_entities');
    SELECT RAISE(ABORT, 'scene_version_entities: een rowid moet 1 of hoger zijn')
    WHERE NEW.rowid < 1;
    SELECT RAISE(ABORT, 'scene_version_entities: een nieuw rowid moet hoger zijn dan elk bestaand rowid; een bestaande rij kan niet worden vervangen')
    WHERE NEW.rowid <= (SELECT max_id FROM id_watermarks WHERE table_name = 'scene_version_entities');
END;

CREATE TRIGGER prompts_no_replace BEFORE INSERT ON prompts
BEGIN
    SELECT RAISE(ABORT, 'prompts: dit id bestaat al; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM prompts WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM prompts), 0)
    WHERE table_name = 'prompts';
END;

CREATE TRIGGER prompts_id_ascending AFTER INSERT ON prompts
BEGIN
    SELECT RAISE(ABORT, 'prompts: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'prompts');
    SELECT RAISE(ABORT, 'prompts: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'prompts: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'prompts');
END;

CREATE TRIGGER prompt_versions_no_replace BEFORE INSERT ON prompt_versions
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: dit id bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM prompt_versions WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'prompt_versions: deze versie bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM prompt_versions
                  WHERE prompt_id = NEW.prompt_id AND version_no = NEW.version_no);
    SELECT RAISE(ABORT, 'prompt_versions: deze prompt heeft al een goedgekeurde versie; een bestaande versie kan niet worden vervangen')
    WHERE NEW.status = 'approved'
      AND EXISTS (SELECT 1 FROM prompt_versions WHERE prompt_id = NEW.prompt_id AND status = 'approved');
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM prompt_versions), 0)
    WHERE table_name = 'prompt_versions';
END;

CREATE TRIGGER prompt_versions_id_ascending AFTER INSERT ON prompt_versions
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'prompt_versions');
    SELECT RAISE(ABORT, 'prompt_versions: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'prompt_versions: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'prompt_versions');
END;

CREATE TRIGGER images_no_replace BEFORE INSERT ON images
BEGIN
    SELECT RAISE(ABORT, 'images: dit id bestaat al; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM images WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'images: deze scène heeft al een gekozen beeld; een bestaande rij kan niet worden vervangen')
    WHERE NEW.status = 'selected'
      AND EXISTS (SELECT 1 FROM images WHERE scene_id = NEW.scene_id AND status = 'selected');
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM images), 0)
    WHERE table_name = 'images';
END;

CREATE TRIGGER images_id_ascending AFTER INSERT ON images
BEGIN
    SELECT RAISE(ABORT, 'images: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'images');
    SELECT RAISE(ABORT, 'images: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'images: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande rij kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'images');
END;

CREATE TRIGGER reviews_no_replace BEFORE INSERT ON reviews
BEGIN
    SELECT RAISE(ABORT, 'reviews: dit id bestaat al; een bestaande beoordeling kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM reviews WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM reviews), 0)
    WHERE table_name = 'reviews';
END;

CREATE TRIGGER reviews_id_ascending AFTER INSERT ON reviews
BEGIN
    SELECT RAISE(ABORT, 'reviews: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'reviews');
    SELECT RAISE(ABORT, 'reviews: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'reviews: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande beoordeling kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'reviews');
END;

CREATE TRIGGER issues_no_replace BEFORE INSERT ON issues
BEGIN
    SELECT RAISE(ABORT, 'issues: dit id bestaat al; een bestaande fout kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM issues WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM issues), 0)
    WHERE table_name = 'issues';
END;

CREATE TRIGGER issues_id_ascending AFTER INSERT ON issues
BEGIN
    SELECT RAISE(ABORT, 'issues: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'issues');
    SELECT RAISE(ABORT, 'issues: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'issues: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande fout kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'issues');
END;

CREATE TRIGGER bible_snapshots_no_replace BEFORE INSERT ON bible_snapshots
BEGIN
    SELECT RAISE(ABORT, 'bible_snapshots: dit id bestaat al; een bestaande snapshot kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM bible_snapshots WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'bible_snapshots: deze versie bestaat al; een bestaande snapshot kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM bible_snapshots
                  WHERE project_id = NEW.project_id AND version_no = NEW.version_no);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM bible_snapshots), 0)
    WHERE table_name = 'bible_snapshots';
END;

CREATE TRIGGER bible_snapshots_id_ascending AFTER INSERT ON bible_snapshots
BEGIN
    SELECT RAISE(ABORT, 'bible_snapshots: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'bible_snapshots');
    SELECT RAISE(ABORT, 'bible_snapshots: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'bible_snapshots: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande snapshot kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'bible_snapshots');
END;

CREATE TRIGGER events_no_replace BEFORE INSERT ON events
BEGIN
    SELECT RAISE(ABORT, 'events: dit id bestaat al; een bestaande logregel kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM events WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM events), 0)
    WHERE table_name = 'events';
END;

CREATE TRIGGER events_id_ascending AFTER INSERT ON events
BEGIN
    SELECT RAISE(ABORT, 'events: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'events');
    SELECT RAISE(ABORT, 'events: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'events: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande logregel kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'events');
END;

CREATE TRIGGER book_layout_versions_no_replace BEFORE INSERT ON book_layout_versions
BEGIN
    SELECT RAISE(ABORT, 'book_layout_versions: dit id bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM book_layout_versions WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'book_layout_versions: deze versie bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM book_layout_versions
                  WHERE project_id = NEW.project_id AND version_no = NEW.version_no);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM book_layout_versions), 0)
    WHERE table_name = 'book_layout_versions';
END;

CREATE TRIGGER book_layout_versions_id_ascending AFTER INSERT ON book_layout_versions
BEGIN
    SELECT RAISE(ABORT, 'book_layout_versions: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'book_layout_versions');
    SELECT RAISE(ABORT, 'book_layout_versions: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'book_layout_versions: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'book_layout_versions');
END;

CREATE TRIGGER print_spec_versions_no_replace BEFORE INSERT ON print_spec_versions
BEGIN
    SELECT RAISE(ABORT, 'print_spec_versions: dit id bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM print_spec_versions WHERE id = NEW.id);
    SELECT RAISE(ABORT, 'print_spec_versions: deze versie bestaat al; een bestaande versie kan niet worden vervangen')
    WHERE EXISTS (SELECT 1 FROM print_spec_versions
                  WHERE product_id = NEW.product_id AND version_no = NEW.version_no);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM print_spec_versions), 0)
    WHERE table_name = 'print_spec_versions';
END;

CREATE TRIGGER print_spec_versions_id_ascending AFTER INSERT ON print_spec_versions
BEGIN
    SELECT RAISE(ABORT, 'print_spec_versions: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'print_spec_versions');
    SELECT RAISE(ABORT, 'print_spec_versions: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'print_spec_versions: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande versie kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'print_spec_versions');
END;

CREATE TRIGGER book_exports_no_replace BEFORE INSERT ON book_exports
BEGIN
    SELECT RAISE(ABORT, 'book_exports: dit id bestaat al; een bestaande export kan niet worden vervangen')
    WHERE NEW.id > 0 AND EXISTS (SELECT 1 FROM book_exports WHERE id = NEW.id);
    UPDATE id_watermarks SET max_id = COALESCE((SELECT MAX(id) FROM book_exports), 0)
    WHERE table_name = 'book_exports';
END;

CREATE TRIGGER book_exports_id_ascending AFTER INSERT ON book_exports
BEGIN
    SELECT RAISE(ABORT, 'book_exports: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd')
    WHERE NOT EXISTS (SELECT 1 FROM id_watermarks WHERE table_name = 'book_exports');
    SELECT RAISE(ABORT, 'book_exports: een id moet 1 of hoger zijn')
    WHERE NEW.id < 1;
    SELECT RAISE(ABORT, 'book_exports: een nieuw id moet hoger zijn dan elk bestaand id; een bestaande export kan niet worden vervangen')
    WHERE NEW.id <= (SELECT max_id FROM id_watermarks WHERE table_name = 'book_exports');
END;

-- ====================================================================== deel 2
-- Een id ligt vast, onder welke naam het ook wordt aangesproken. Alleen nodig bij de tabellen
-- waar sommige kolommen nog wél mogen wijzigen; bij de overige weigert een bestaande trigger
-- al elke UPDATE. Zonder kolomlijst gaat de trigger bij elke UPDATE af en vergelijkt de waarde.
-- (Bij UPDATE rekent SQLite een nieuwe waarde één keer uit, ook die van het id.)

CREATE TRIGGER projects_id_immutable BEFORE UPDATE ON projects
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'projects: het id van een rij ligt vast');
END;

CREATE TRIGGER bible_entities_id_immutable BEFORE UPDATE ON bible_entities
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'bible_entities: het id van een rij ligt vast');
END;

CREATE TRIGGER scenes_id_immutable BEFORE UPDATE ON scenes
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'scenes: het id van een rij ligt vast');
END;

CREATE TRIGGER prompts_id_immutable BEFORE UPDATE ON prompts
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'prompts: het id van een rij ligt vast');
END;

CREATE TRIGGER prompt_versions_id_immutable BEFORE UPDATE ON prompt_versions
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: het id van een rij ligt vast');
END;

CREATE TRIGGER images_id_immutable BEFORE UPDATE ON images
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'images: het id van een rij ligt vast');
END;

CREATE TRIGGER issues_id_immutable BEFORE UPDATE ON issues
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'issues: het id van een rij ligt vast');
END;

CREATE TRIGGER book_exports_id_immutable BEFORE UPDATE ON book_exports
WHEN NEW.id IS NOT OLD.id
BEGIN
    SELECT RAISE(ABORT, 'book_exports: het id van een rij ligt vast');
END;

-- ====================================================================== deel 3
-- "Hooguit één" (één gekozen beeld per scène, één goedgekeurde versie per prompt, één
-- verhaal/stijl/personalisatie per project) wordt bewaakt door een unieke index. Met
-- UPDATE OR REPLACE zou SQLite bij een botsing de ANDERE rij weggooien. Deze triggers weigeren
-- de wijziging voordat het zover komt. De services ruimen eerst op (het oude gekozen beeld
-- wordt weer kandidaat) en merken hier dus niets van.

CREATE TRIGGER bible_entities_singleton_on_update BEFORE UPDATE ON bible_entities
WHEN NEW.kind IN ('personalization', 'story', 'style')
 AND EXISTS (SELECT 1 FROM bible_entities
             WHERE project_id = NEW.project_id AND kind = NEW.kind AND id <> OLD.id)
BEGIN
    SELECT RAISE(ABORT, 'bible_entities: dit onderdeel bestaat al voor dit project');
END;

CREATE TRIGGER prompt_versions_one_approved_on_update BEFORE UPDATE ON prompt_versions
WHEN NEW.status = 'approved'
 AND EXISTS (SELECT 1 FROM prompt_versions
             WHERE prompt_id = NEW.prompt_id AND status = 'approved' AND id <> OLD.id)
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: deze prompt heeft al een goedgekeurde versie');
END;

CREATE TRIGGER images_one_selected_on_update BEFORE UPDATE ON images
WHEN NEW.status = 'selected'
 AND EXISTS (SELECT 1 FROM images
             WHERE scene_id = NEW.scene_id AND status = 'selected' AND id <> OLD.id)
BEGIN
    SELECT RAISE(ABORT, 'images: deze scène heeft al een gekozen beeld');
END;

-- ====================================================================== deel 4
-- Het project van een rij ligt vast. Bij images, bible_snapshots, events,
-- book_layout_versions en book_exports regelen de triggers uit 0001 en 0002 dat al.

CREATE TRIGGER bible_entities_project_immutable BEFORE UPDATE ON bible_entities
WHEN NEW.project_id IS NOT OLD.project_id
BEGIN
    SELECT RAISE(ABORT, 'bible_entities: een onderdeel kan niet naar een ander project worden verplaatst');
END;

CREATE TRIGGER scenes_project_immutable BEFORE UPDATE ON scenes
WHEN NEW.project_id IS NOT OLD.project_id
BEGIN
    SELECT RAISE(ABORT, 'scenes: een scène kan niet naar een ander project worden verplaatst');
END;

CREATE TRIGGER prompts_project_immutable BEFORE UPDATE ON prompts
WHEN NEW.project_id IS NOT OLD.project_id
BEGIN
    SELECT RAISE(ABORT, 'prompts: een prompt kan niet naar een ander project worden verplaatst');
END;

-- ====================================================================== deel 5
-- Geen verwijzingen tussen projecten. "NOT COALESCE(a = b, 0)" betekent: het is alleen goed
-- als beide projecten bekend zijn (het doel bestaat dus) en gelijk zijn.

-- Een scèneversie noemt alleen onderdelen uit de Story Bible van het eigen project.
CREATE TRIGGER scene_version_entities_same_project BEFORE INSERT ON scene_version_entities
WHEN NOT COALESCE(
        (SELECT s.project_id FROM scene_versions AS v JOIN scenes AS s ON s.id = v.scene_id
         WHERE v.id = NEW.scene_version_id)
        = (SELECT project_id FROM bible_entities WHERE id = NEW.entity_id), 0)
BEGIN
    SELECT RAISE(ABORT, 'scene_version_entities: de scène en het onderdeel horen niet bij hetzelfde project');
END;

-- Een prompt hoort bij een scène van het eigen project.
CREATE TRIGGER prompts_same_project_insert BEFORE INSERT ON prompts
WHEN NEW.scene_id IS NOT NULL
 AND NOT COALESCE((SELECT project_id FROM scenes WHERE id = NEW.scene_id) = NEW.project_id, 0)
BEGIN
    SELECT RAISE(ABORT, 'prompts: de scène hoort niet bij het project van deze prompt');
END;

CREATE TRIGGER prompts_same_project_update BEFORE UPDATE ON prompts
WHEN NEW.scene_id IS NOT NULL
 AND NEW.scene_id IS NOT OLD.scene_id
 AND NOT COALESCE((SELECT project_id FROM scenes WHERE id = NEW.scene_id) = NEW.project_id, 0)
BEGIN
    SELECT RAISE(ABORT, 'prompts: de scène hoort niet bij het project van deze prompt');
END;

-- Een promptversie bouwt alleen voort op een versie uit hetzelfde project (dat mag een andere
-- prompt zijn). Wijzigen van deze kolom weigert 0001 al.
CREATE TRIGGER prompt_versions_same_project BEFORE INSERT ON prompt_versions
WHEN NEW.based_on_version_id IS NOT NULL
 AND NOT COALESCE(
        (SELECT p.project_id FROM prompt_versions AS v JOIN prompts AS p ON p.id = v.prompt_id
         WHERE v.id = NEW.based_on_version_id)
        = (SELECT project_id FROM prompts WHERE id = NEW.prompt_id), 0)
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: de versie waarop wordt voortgebouwd hoort niet bij hetzelfde project');
END;

-- Een beeld hoort bij een scène van het eigen project, bij een versie van díe scène en bij een
-- promptversie van het eigen project.
CREATE TRIGGER images_same_project_insert BEFORE INSERT ON images
BEGIN
    SELECT RAISE(ABORT, 'images: de scène hoort niet bij het project van dit beeld')
    WHERE NEW.scene_id IS NOT NULL
      AND NOT COALESCE((SELECT project_id FROM scenes WHERE id = NEW.scene_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'images: de scèneversie hoort niet bij de scène van dit beeld')
    WHERE NEW.scene_version_id IS NOT NULL
      AND NOT COALESCE((SELECT scene_id FROM scene_versions WHERE id = NEW.scene_version_id) = NEW.scene_id, 0);
    SELECT RAISE(ABORT, 'images: de promptversie hoort niet bij het project van dit beeld')
    WHERE NEW.prompt_version_id IS NOT NULL
      AND NOT COALESCE(
            (SELECT p.project_id FROM prompt_versions AS v JOIN prompts AS p ON p.id = v.prompt_id
             WHERE v.id = NEW.prompt_version_id)
            = NEW.project_id, 0);
END;

CREATE TRIGGER images_same_project_update BEFORE UPDATE ON images
BEGIN
    SELECT RAISE(ABORT, 'images: de scène hoort niet bij het project van dit beeld')
    WHERE NEW.scene_id IS NOT NULL
      AND NEW.scene_id IS NOT OLD.scene_id
      AND NOT COALESCE((SELECT project_id FROM scenes WHERE id = NEW.scene_id) = NEW.project_id, 0);
    SELECT RAISE(ABORT, 'images: de scèneversie hoort niet bij de scène van dit beeld')
    WHERE NEW.scene_version_id IS NOT NULL
      AND (NEW.scene_version_id IS NOT OLD.scene_version_id OR NEW.scene_id IS NOT OLD.scene_id)
      AND NOT COALESCE((SELECT scene_id FROM scene_versions WHERE id = NEW.scene_version_id) = NEW.scene_id, 0);
    SELECT RAISE(ABORT, 'images: de promptversie hoort niet bij het project van dit beeld')
    WHERE NEW.prompt_version_id IS NOT NULL
      AND NEW.prompt_version_id IS NOT OLD.prompt_version_id
      AND NOT COALESCE(
            (SELECT p.project_id FROM prompt_versions AS v JOIN prompts AS p ON p.id = v.prompt_id
             WHERE v.id = NEW.prompt_version_id)
            = NEW.project_id, 0);
END;

-- Een referentiebeeld toont alleen onderdelen uit de Story Bible van het eigen project.
-- (image_entities is geen geschiedenis: rijen mogen hier wel worden vervangen en verwijderd.)
CREATE TRIGGER image_entities_same_project_insert BEFORE INSERT ON image_entities
WHEN NOT COALESCE(
        (SELECT project_id FROM images WHERE id = NEW.image_id)
        = (SELECT project_id FROM bible_entities WHERE id = NEW.entity_id), 0)
BEGIN
    SELECT RAISE(ABORT, 'image_entities: het beeld en het onderdeel horen niet bij hetzelfde project');
END;

CREATE TRIGGER image_entities_same_project_update BEFORE UPDATE ON image_entities
WHEN (NEW.image_id IS NOT OLD.image_id OR NEW.entity_id IS NOT OLD.entity_id)
 AND NOT COALESCE(
        (SELECT project_id FROM images WHERE id = NEW.image_id)
        = (SELECT project_id FROM bible_entities WHERE id = NEW.entity_id), 0)
BEGIN
    SELECT RAISE(ABORT, 'image_entities: het beeld en het onderdeel horen niet bij hetzelfde project');
END;

-- Een fout hoort bij een beeld. De beoordeling waaruit hij voortkomt gaat over datzelfde beeld;
-- het onderdeel, het vergelijkingsbeeld en het beeld waarin de fout is opgelost horen bij
-- hetzelfde project. Alleen "opgelost in" kan later nog wijzigen.
CREATE TRIGGER issues_same_project_insert BEFORE INSERT ON issues
BEGIN
    SELECT RAISE(ABORT, 'issues: de beoordeling hoort niet bij het beeld van deze fout')
    WHERE NEW.review_id IS NOT NULL
      AND NOT COALESCE((SELECT image_id FROM reviews WHERE id = NEW.review_id) = NEW.image_id, 0);
    SELECT RAISE(ABORT, 'issues: het onderdeel hoort niet bij het project van deze fout')
    WHERE NEW.entity_id IS NOT NULL
      AND NOT COALESCE(
            (SELECT project_id FROM bible_entities WHERE id = NEW.entity_id)
            = (SELECT project_id FROM images WHERE id = NEW.image_id), 0);
    SELECT RAISE(ABORT, 'issues: het vergelijkingsbeeld hoort niet bij het project van deze fout')
    WHERE NEW.compared_image_id IS NOT NULL
      AND NOT COALESCE(
            (SELECT project_id FROM images WHERE id = NEW.compared_image_id)
            = (SELECT project_id FROM images WHERE id = NEW.image_id), 0);
    SELECT RAISE(ABORT, 'issues: het beeld waarin de fout is opgelost hoort niet bij het project van deze fout')
    WHERE NEW.resolved_in_image_id IS NOT NULL
      AND NOT COALESCE(
            (SELECT project_id FROM images WHERE id = NEW.resolved_in_image_id)
            = (SELECT project_id FROM images WHERE id = NEW.image_id), 0);
END;

CREATE TRIGGER issues_same_project_update BEFORE UPDATE ON issues
WHEN NEW.resolved_in_image_id IS NOT NULL
 AND NEW.resolved_in_image_id IS NOT OLD.resolved_in_image_id
 AND NOT COALESCE(
        (SELECT project_id FROM images WHERE id = NEW.resolved_in_image_id)
        = (SELECT project_id FROM images WHERE id = NEW.image_id), 0)
BEGIN
    SELECT RAISE(ABORT, 'issues: het beeld waarin de fout is opgelost hoort niet bij het project van deze fout');
END;

-- Een export hoort bij een opmaakversie van het eigen project. Wijzigen weigert 0002 al.
CREATE TRIGGER book_exports_same_project BEFORE INSERT ON book_exports
WHEN NEW.layout_version_id IS NOT NULL
 AND NOT COALESCE(
        (SELECT project_id FROM book_layout_versions WHERE id = NEW.layout_version_id) = NEW.project_id, 0)
BEGIN
    SELECT RAISE(ABORT, 'book_exports: de opmaakversie hoort niet bij het project van deze export');
END;

-- De opmaak is een JSON-document: het omslagbeeld (cover.image_id) en de scènes waarvoor een
-- indeling is gekozen (de sleutels van scenes) horen bij het eigen project.
--
-- json_tree geeft ELK onderdeel van het document als een rij, dus ook beide keren dat een sleutel
-- dubbel voorkomt. De kolom "key" is de sleutel zonder JSON-escapes ("c\u006fver" is gewoon
-- cover); "path" is '$' voor alles wat direct in het document staat; "parent" wijst naar het
-- "id" van het omvattende onderdeel. Zo worden alle omslagbeelden en alle scènes gevonden die
-- welke lezer dan ook in het document kan zien.
--
-- Is het document geen geldige JSON, dan slaat de trigger over en weigert de CHECK van de tabel
-- de rij.
CREATE TRIGGER book_layout_versions_same_project BEFORE INSERT ON book_layout_versions
WHEN json_valid(NEW.data)
BEGIN
    SELECT RAISE(ABORT, 'book_layout_versions: het omslagbeeld hoort niet bij het project van deze opmaak')
    WHERE EXISTS (
        SELECT 1
        FROM json_tree(NEW.data) AS cover
        JOIN json_tree(NEW.data) AS choice ON choice.parent = cover.id
        WHERE cover.path = '$' AND cover.key = 'cover'
          AND choice.key = 'image_id' AND choice.type <> 'null'
          AND NOT COALESCE((SELECT project_id FROM images WHERE id = choice.value) = NEW.project_id, 0)
    );
    SELECT RAISE(ABORT, 'book_layout_versions: een scène in de opmaak hoort niet bij het project van deze opmaak')
    WHERE EXISTS (
        SELECT 1
        FROM json_tree(NEW.data) AS block
        JOIN json_tree(NEW.data) AS entry ON entry.parent = block.id
        WHERE block.path = '$' AND block.key = 'scenes'
          AND NOT COALESCE((SELECT project_id FROM scenes WHERE id = entry.key) = NEW.project_id, 0)
    );
END;
