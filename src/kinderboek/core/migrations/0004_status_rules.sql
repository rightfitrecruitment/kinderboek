-- ============================================================================
-- Kinderboek - statusovergangen en het slot op een afgerond of gearchiveerd project
--
-- Dit bestand voegt alleen triggers toe. Geen tabel verandert en geen bestaande rij wordt
-- aangeraakt: een rij die al in de database stond, blijft staan zoals hij is. De regels gelden
-- voor wat er vanaf nu verandert.
--
-- De services passen dezelfde regels toe en melden een weigering in gewone taal, vóórdat de
-- database er iets van merkt. Deze triggers zijn het tweede slot op de deur: ze weigeren ook een
-- losse SQL-opdracht die de services omzeilt.
--
-- Opbouw
--   deel 1  welke statusovergang mag, bij een project en bij een promptversie. Dezelfde tabellen
--           staan in core/taxonomy.py (PROJECT_STATUS_TRANSITIONS, PROMPT_STATUS_TRANSITIONS).
--           Een gearchiveerd project verandert niet van status.
--   deel 2  een afgekeurd beeld wordt pas weer kandidaat of gekozen na een nieuwe beoordeling
--           met het oordeel 'approved' (core/images.py, _review_problem). Zolang dat niet is
--           gebeurd, komt precies hetzelfde bestand ook niet via een ander beeld terug: geen ander
--           beeld met dat bestand wordt gekozen, en er komt geen nieuwe referentie met dat bestand
--           (core/images.py, rejected_file_problem)
--   deel 3  de inhoud van een afgerond of gearchiveerd project ligt vast: Story Bible, scènes,
--           prompts, beelden (ook welk beeld gekozen is) en de opmaak van het boek
--           (core/_shared.py, require_editable)
--
-- Goed om te weten
--   * Wie in taxonomy.py een overgang toevoegt of weghaalt, vervangt de trigger hier in een NIEUWE
--     migratie. Een toegepaste migratie wordt nooit aangepast.
--   * Bij beelden staat de tabel van deel 1 alles toe (kandidaat, gekozen en afgekeurd kunnen elk
--     naar de twee andere). Daar is alleen de voorwaarde van deel 2 een trigger.
--   * Wat een trigger niet kan zien, bewaakt alleen de service:
--     - dat heropenen (afgerond naar in productie) een reden heeft. De reden staat in de
--       logregel, en die wordt pas ná de wijziging geschreven.
--     - dat een goedgekeurde promptversie alleen "vervangen" wordt doordat een andere versie van
--       dezelfde prompt wordt goedgekeurd (de service doet die twee in één transactie).
--     - dat de koppeling tussen een referentiebeeld en een Story Bible-onderdeel (image_entities)
--       niet wordt weggehaald. Daar zou een DELETE-trigger voor nodig zijn, en in dit schema
--       betekent een DELETE-trigger: dit is geschiedenis, hier gaat nooit iets weg.
--   * Deel 2 leest het logboek (events): wanneer is het beeld afgekeurd (de laatste logregel
--     'image.status_changed' naar 'rejected', of de import als het als afgekeurd is
--     geïmporteerd) en wanneer is de laatste beoordeling vastgelegd ('review.added'). Het logboek
--     is alleen-toevoegen en de nummers lopen alleen op (migratie 0003), dus een hoger nummer is
--     later. De namen van die logregels liggen daarmee vast.
--   * Deel 3 geldt ook voor een latere migratie die rijen van een afgerond of gearchiveerd project
--     wil bijwerken: die vervangt eerst deze triggers of laat zulke projecten met rust.
--   * Bewust NIET op slot: beoordelingen, fouten en hun afhandeling, snapshots, exports, het
--     logboek, de maten van de drukker en de projectgegevens zelf (titel, omschrijving,
--     archiveren en terugzetten). De grenzen uit de kop van migratie 0003 (triggers uitzetten,
--     eigen tijdelijke triggers enzovoort) gelden hier net zo.
-- ============================================================================

-- ====================================================================== deel 1

CREATE TRIGGER projects_status_transition BEFORE UPDATE ON projects
WHEN NEW.status IS NOT OLD.status
 AND NOT ((OLD.status = 'draft' AND NEW.status = 'in_production')
       OR (OLD.status = 'in_production' AND NEW.status = 'in_review')
       OR (OLD.status = 'in_review' AND NEW.status IN ('completed', 'in_production'))
       OR (OLD.status = 'completed' AND NEW.status = 'in_production'))
BEGIN
    SELECT RAISE(ABORT, 'projects: deze statusovergang is niet toegestaan');
END;

CREATE TRIGGER projects_status_fixed_while_archived BEFORE UPDATE ON projects
WHEN NEW.status IS NOT OLD.status AND (OLD.is_archived = 1 OR NEW.is_archived = 1)
BEGIN
    SELECT RAISE(ABORT, 'projects: een gearchiveerd project verandert niet van status');
END;

CREATE TRIGGER prompt_versions_status_transition BEFORE UPDATE ON prompt_versions
WHEN NEW.status IS NOT OLD.status
 AND NOT ((OLD.status = 'experimental' AND NEW.status IN ('approved', 'rejected'))
       OR (OLD.status = 'approved' AND NEW.status = 'superseded'))
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: deze statusovergang is niet toegestaan');
END;

-- ====================================================================== deel 2
-- De laatste beoordeling van het beeld moet 'approved' zijn en zijn vastgelegd ná het afkeuren.
-- Een oudere goedkeuring telt niet, en ook niet als er daarna nog een andere beoordeling kwam.

CREATE TRIGGER images_rejected_needs_new_review BEFORE UPDATE ON images
WHEN OLD.status = 'rejected' AND NEW.status IN ('candidate', 'selected')
 AND NOT EXISTS (
     SELECT 1
     FROM reviews AS r
     JOIN events AS e
       ON e.project_id = OLD.project_id AND e.action = 'review.added'
      AND e.subject_type = 'review' AND e.subject_id = r.id
     WHERE r.id = (SELECT MAX(id) FROM reviews WHERE image_id = OLD.id)
       AND r.verdict = 'approved'
       AND e.id > (SELECT COALESCE(MAX(x.id), 0) FROM events AS x
                   WHERE x.project_id = OLD.project_id AND x.subject_type = 'image' AND x.subject_id = OLD.id
                     AND (x.action = 'image.imported'
                          OR (x.action = 'image.status_changed'
                              AND json_extract(x.details, '$.new') = 'rejected')))
 )
BEGIN
    SELECT RAISE(ABORT, 'images: een afgekeurd beeld komt pas terug na een nieuwe, positieve beoordeling');
END;

-- Hetzelfde bestand is hetzelfde plaatje. "Vastgezet" = in hetzelfde project staat een gegenereerd
-- beeld met precies dit bestand (sha256) dat is afgekeurd en waarvan de laatste beoordeling niet
-- 'approved' is of niet van ná het afkeuren (dezelfde voorwaarde als hierboven, nu voor beeld a).
-- Een beeld kiezen of een referentie toevoegen met een vastgezet bestand wordt geweigerd. Kandidaat
-- of afgekeurd importeren mag wel: zo kan het plaatje opnieuw worden bekeken.

CREATE TRIGGER images_rejected_file_not_selected BEFORE UPDATE ON images
WHEN NEW.status = 'selected' AND OLD.status IS NOT 'selected'
 AND EXISTS (
     SELECT 1
     FROM images AS a
     WHERE a.project_id = NEW.project_id AND a.sha256 = NEW.sha256 AND a.id <> NEW.id
       AND a.kind = 'generated' AND a.status = 'rejected'
       AND NOT EXISTS (
           SELECT 1
           FROM reviews AS r
           JOIN events AS e
             ON e.project_id = a.project_id AND e.action = 'review.added'
            AND e.subject_type = 'review' AND e.subject_id = r.id
           WHERE r.id = (SELECT MAX(id) FROM reviews WHERE image_id = a.id)
             AND r.verdict = 'approved'
             AND e.id > (SELECT COALESCE(MAX(x.id), 0) FROM events AS x
                         WHERE x.project_id = a.project_id AND x.subject_type = 'image' AND x.subject_id = a.id
                           AND (x.action = 'image.imported'
                                OR (x.action = 'image.status_changed'
                                    AND json_extract(x.details, '$.new') = 'rejected')))
       )
 )
BEGIN
    SELECT RAISE(ABORT, 'images: precies dit bestand is in dit project afgekeurd; het komt pas terug na een nieuwe, positieve beoordeling');
END;

CREATE TRIGGER images_rejected_file_not_reused BEFORE INSERT ON images
WHEN (NEW.status = 'selected' OR NEW.kind = 'reference')
 AND EXISTS (
     SELECT 1
     FROM images AS a
     WHERE a.project_id = NEW.project_id AND a.sha256 = NEW.sha256
       AND a.kind = 'generated' AND a.status = 'rejected'
       AND NOT EXISTS (
           SELECT 1
           FROM reviews AS r
           JOIN events AS e
             ON e.project_id = a.project_id AND e.action = 'review.added'
            AND e.subject_type = 'review' AND e.subject_id = r.id
           WHERE r.id = (SELECT MAX(id) FROM reviews WHERE image_id = a.id)
             AND r.verdict = 'approved'
             AND e.id > (SELECT COALESCE(MAX(x.id), 0) FROM events AS x
                         WHERE x.project_id = a.project_id AND x.subject_type = 'image' AND x.subject_id = a.id
                           AND (x.action = 'image.imported'
                                OR (x.action = 'image.status_changed'
                                    AND json_extract(x.details, '$.new') = 'rejected')))
       )
 )
BEGIN
    SELECT RAISE(ABORT, 'images: precies dit bestand is in dit project afgekeurd; het komt pas terug na een nieuwe, positieve beoordeling');
END;

-- ====================================================================== deel 3
-- "Op slot" = het project is afgerond (status 'completed', zie LOCKED_PROJECT_STATUSES in
-- taxonomy.py) of gearchiveerd. Een rij toevoegen of wijzigen die bij zo'n project hoort, wordt
-- geweigerd. Bij een rij zonder eigen project_id wordt het project via de ouderrij gevonden.

CREATE TRIGGER bible_entities_locked_insert BEFORE INSERT ON bible_entities
WHEN EXISTS (SELECT 1 FROM projects WHERE id = NEW.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'bible_entities: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER bible_entities_locked_update BEFORE UPDATE ON bible_entities
WHEN EXISTS (SELECT 1 FROM projects WHERE id = OLD.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'bible_entities: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER bible_entity_versions_locked_insert BEFORE INSERT ON bible_entity_versions
WHEN EXISTS (SELECT 1 FROM projects
             WHERE id = (SELECT project_id FROM bible_entities WHERE id = NEW.entity_id)
               AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'bible_entity_versions: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER scenes_locked_insert BEFORE INSERT ON scenes
WHEN EXISTS (SELECT 1 FROM projects WHERE id = NEW.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'scenes: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER scenes_locked_update BEFORE UPDATE ON scenes
WHEN EXISTS (SELECT 1 FROM projects WHERE id = OLD.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'scenes: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER scene_versions_locked_insert BEFORE INSERT ON scene_versions
WHEN EXISTS (SELECT 1 FROM projects
             WHERE id = (SELECT project_id FROM scenes WHERE id = NEW.scene_id)
               AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'scene_versions: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER scene_version_entities_locked_insert BEFORE INSERT ON scene_version_entities
WHEN EXISTS (SELECT 1 FROM projects
             WHERE id = (SELECT s.project_id FROM scene_versions AS v JOIN scenes AS s ON s.id = v.scene_id
                         WHERE v.id = NEW.scene_version_id)
               AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'scene_version_entities: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER prompts_locked_insert BEFORE INSERT ON prompts
WHEN EXISTS (SELECT 1 FROM projects WHERE id = NEW.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'prompts: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER prompts_locked_update BEFORE UPDATE ON prompts
WHEN EXISTS (SELECT 1 FROM projects WHERE id = OLD.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'prompts: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER prompt_versions_locked_insert BEFORE INSERT ON prompt_versions
WHEN EXISTS (SELECT 1 FROM projects
             WHERE id = (SELECT project_id FROM prompts WHERE id = NEW.prompt_id)
               AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER prompt_versions_locked_update BEFORE UPDATE ON prompt_versions
WHEN EXISTS (SELECT 1 FROM projects
             WHERE id = (SELECT project_id FROM prompts WHERE id = OLD.prompt_id)
               AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'prompt_versions: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER images_locked_insert BEFORE INSERT ON images
WHEN EXISTS (SELECT 1 FROM projects WHERE id = NEW.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'images: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER images_locked_update BEFORE UPDATE ON images
WHEN EXISTS (SELECT 1 FROM projects WHERE id = OLD.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'images: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER image_entities_locked_insert BEFORE INSERT ON image_entities
WHEN EXISTS (SELECT 1 FROM projects
             WHERE id = (SELECT project_id FROM images WHERE id = NEW.image_id)
               AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'image_entities: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER image_entities_locked_update BEFORE UPDATE ON image_entities
WHEN EXISTS (SELECT 1 FROM projects
             WHERE id IN ((SELECT project_id FROM images WHERE id = OLD.image_id),
                          (SELECT project_id FROM images WHERE id = NEW.image_id))
               AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'image_entities: het project is afgerond of gearchiveerd, de inhoud ligt vast');
END;

CREATE TRIGGER book_layout_versions_locked_insert BEFORE INSERT ON book_layout_versions
WHEN EXISTS (SELECT 1 FROM projects WHERE id = NEW.project_id AND (status = 'completed' OR is_archived = 1))
BEGIN
    SELECT RAISE(ABORT, 'book_layout_versions: het project is afgerond of gearchiveerd, de opmaak ligt vast');
END;
