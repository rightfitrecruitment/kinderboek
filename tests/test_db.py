"""Tests voor de onderste laag: migraties, transacties en de bewaking door de database zelf."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from helpers import png_bytes

from kinderboek.core import Backend, KinderboekError
from kinderboek.core import db as db_module
from kinderboek.core.db import Database, Migration, load_migrations, split_sql

# ------------------------------------------------------------------ migraties


def test_migrate_creates_schema_and_is_idempotent(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    assert database.schema_version() == 0

    applied = database.migrate()
    assert applied == [migration.name for migration in load_migrations()]
    assert database.schema_version() == len(load_migrations())

    assert database.migrate() == []  # tweede keer: niets meer te doen
    assert database.integrity_problems() == []


def test_failed_migration_leaves_no_trace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Een migratie is alles-of-niets: mislukt statement 2, dan is ook statement 1 teruggedraaid."""
    database = Database(tmp_path / "test.db")
    database.migrate()
    real = load_migrations()
    broken = Migration(
        version=len(real) + 1,
        name="9999_broken.sql",
        sql="CREATE TABLE half_done (id INTEGER PRIMARY KEY);\nINSERT INTO bestaat_niet VALUES (1);\n",
    )
    monkeypatch.setattr(db_module, "load_migrations", lambda: [*real, broken])

    with pytest.raises(sqlite3.OperationalError):
        database.migrate()

    assert database.schema_version() == len(real)
    with database.read() as conn:
        assert conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'half_done'").fetchone() is None


def test_backup_is_made_before_migrating_existing_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    backend = Backend(tmp_path)
    backend.projects.create("Bestaand project")
    real = load_migrations()
    extra = Migration(len(real) + 1, "9999_extra.sql", "CREATE TABLE extra (id INTEGER PRIMARY KEY);\n")
    monkeypatch.setattr(db_module, "load_migrations", lambda: [*real, extra])

    assert backend.db.migrate() == ["9999_extra.sql"]

    backups = list(tmp_path.glob("kinderboek.voor-migratie-*.db"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as conn:  # de kopie bevat de data van vóór de migratie
        assert conn.execute("SELECT title FROM projects").fetchone()[0] == "Bestaand project"
        assert conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'extra'").fetchone() is None


def test_database_from_newer_software_is_refused(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    database.migrate()
    with database.write() as conn:
        conn.execute("INSERT INTO schema_migrations (version, name, applied_at) VALUES (999, 'toekomst.sql', 'x')")
    with pytest.raises(KinderboekError, match="nieuwere versie"):
        database.migrate()


def test_split_sql_understands_triggers_and_rejects_incomplete_sql() -> None:
    script = """
    -- commentaar
    CREATE TABLE a (id INTEGER PRIMARY KEY);
    CREATE TRIGGER a_ro BEFORE UPDATE ON a
    BEGIN
        SELECT RAISE(ABORT, 'nee; echt niet');
    END;
    -- slotcommentaar
    """
    statements = split_sql(script)
    assert len(statements) == 2
    assert statements[1].startswith("CREATE TRIGGER") and statements[1].endswith("END;")

    with pytest.raises(KinderboekError):
        split_sql("CREATE TABLE onaf (id INTEGER")


def test_migration_files_are_numbered_consecutively() -> None:
    assert [migration.version for migration in load_migrations()] == list(range(1, len(load_migrations()) + 1))


# ----------------------------------------------------------------- transacties


def test_write_rolls_back_everything_on_error(backend: Backend) -> None:
    with pytest.raises(RuntimeError):
        with backend.db.write() as conn:
            conn.execute("INSERT INTO app_settings (key, value) VALUES ('a', '1')")
            raise RuntimeError("er gaat iets mis halverwege")
    assert backend.settings.get("a", "niet opgeslagen") == "niet opgeslagen"


def test_foreign_keys_are_enforced(backend: Backend) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        with backend.db.write() as conn:
            conn.execute(
                "INSERT INTO bible_entities (project_id, kind, created_at) VALUES (12345, 'character', 'x')"
            )


def test_strict_tables_reject_wrong_types(backend: Backend) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        with backend.db.write() as conn:
            conn.execute(
                "INSERT INTO projects (title, is_archived, created_at, updated_at) VALUES ('x', 'ja', 'a', 'b')"
            )


def test_invalid_json_is_rejected_by_the_database(backend: Backend, project) -> None:
    entity = backend.bible.create_entity(project.id, "character", "Mila")
    with pytest.raises(sqlite3.IntegrityError):
        with backend.db.write() as conn:
            conn.execute(
                "INSERT INTO bible_entity_versions (entity_id, version_no, name, data, created_at)"
                " VALUES (?, 99, 'x', '{geen json', 'x')",
                (entity.id,),
            )


# ------------------------------------- de database bewaakt zelf de geschiedenis


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE bible_entity_versions SET name = 'vervalst'",
        "DELETE FROM bible_entity_versions",
        "UPDATE scene_versions SET story_text = 'vervalst'",
        "DELETE FROM scene_versions",
        "DELETE FROM scene_version_entities",
        "UPDATE prompt_versions SET text = 'vervalst'",
        "DELETE FROM prompt_versions",
        "UPDATE images SET sha256 = '" + "0" * 64 + "'",
        "DELETE FROM images",
        "UPDATE reviews SET verdict = 'approved'",
        "DELETE FROM reviews",
        "UPDATE issues SET description = 'vervalst'",
        "DELETE FROM issues",
        "UPDATE bible_snapshots SET content = '{}'",
        "DELETE FROM bible_snapshots",
        "UPDATE events SET action = 'vervalst'",
        "DELETE FROM events",
        "DELETE FROM projects",
        "DELETE FROM bible_entities",
        "DELETE FROM scenes",
        "DELETE FROM prompts",
    ],
)
def test_history_cannot_be_rewritten_even_with_raw_sql(backend: Backend, project, statement: str) -> None:
    """Ook code die de services omzeilt kan de geschiedenis niet wijzigen of wissen."""
    character = backend.bible.create_entity(project.id, "character", "Mila")
    scene = backend.scenes.create(project.id, "Scène 1", entity_ids=[character.id])
    backend.prompts.create(project.id, "Prompt", "tekst", scene_id=scene.id)
    image = backend.images.import_generated(project.id, png_bytes(), "a.png", scene_id=scene.id)
    backend.reviews.add_review(image.id, "approved")
    backend.reviews.add_issue(image.id, "style", "low", "te donker")
    backend.snapshots.create(project.id, "v1")

    with pytest.raises(sqlite3.IntegrityError):
        with backend.db.write() as conn:
            conn.execute(statement)


def test_mutable_fields_can_still_change_with_raw_sql(backend: Backend, project) -> None:
    """De triggers blokkeren alleen wat vast moet liggen: status en afhandeling blijven wijzigbaar."""
    prompt = backend.prompts.create(project.id, "Prompt", "tekst")
    image = backend.images.import_generated(project.id, png_bytes(), "a.png")
    backend.reviews.add_issue(image.id, "style", "low", "te donker")
    with backend.db.write() as conn:
        conn.execute("UPDATE prompt_versions SET status = 'rejected' WHERE prompt_id = ?", (prompt.id,))
        conn.execute("UPDATE images SET status = 'rejected', title = 'nieuw' WHERE id = ?", (image.id,))
        conn.execute("UPDATE issues SET status = 'wont_fix'")
