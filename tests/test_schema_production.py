"""Proef van het schema van de productie-engine (migratie 0006; ontwerp §16 en bijlage A).

Wat deze tests bewijzen, op een database met de echte migraties en fictieve gegevens:

1. **Elke trigger van 0006 weigert met zijn eigen melding** (105 triggers, samen 181 meldingen). Per
   melding een proef: eerst een geldige uitgangssituatie, dan één opdracht die precies die regel
   overtreedt. Daarna gaat de trigger binnen de proef weg en volgt dezelfde opdracht nog eens: dan komt
   die melding niet meer. Zo is zeker dat juist deze trigger weigerde.
2. **De CHECK-regels** van de nieuwe tabellen weigeren wat ze moeten weigeren.
3. **De sleutels in de database zijn die van ``core/taxonomy.py``**: elke CHECK-lijst en elke tabel met
   statusovergangen, gelezen uit het schema zoals SQLite het bewaart. Daarnaast lukt elke toegestane
   statusovergang en weigert elke andere.
4. **Geschiedenis** (geen DELETE, geen REPLACE, een id dat stijgt), **het budget van het project**
   (opgeteld over producties) en **schrijven alleen binnen een lopende uitvoering**.
5. **De database blijft heel**: ``integrity_check``, ``foreign_key_check`` en ``Backend.check_integrity``,
   op een nieuwe database, op een gevulde database en na de migratie van een database van ronde 1.

De rijen komen uit ``schema_rows`` (gewone SQL; de services van de productie-engine komen pas in ronde
4). Alle proeven draaien in één transactie die aan het eind wordt teruggedraaid, op een verbinding met de
instellingen van de applicatie (``foreign_keys`` en ``recursive_triggers`` aan); de geschiedenis wordt ook
op een kale verbinding beproefd. Alle gegevens zijn fictief.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest
import schema_rows as rows
from engine_helpers import core_export, make_book
from helpers import png_bytes

from kinderboek.core import Backend, ValidationError, taxonomy
from kinderboek.core import db as db_module
from kinderboek.core.canonical import canonical_json, sha256_bytes, sha256_json, sha256_text
from kinderboek.core.db import utc_now


MIGRATION_NAME = "0006_production_engine.sql"

#: De veertien tabellen van de productie-engine; ze hebben allemaal geschiedenis.
PRODUCTION_TABLES = (
    "intake_submissions",
    "production_jobs",
    "production_job_configs",
    "project_budgets",
    "production_steps",
    "step_runs",
    "provider_calls",
    "artifacts",
    "qa_results",
    "qa_labels",
    "book_reviews",
    "brand_masters",
    "project_references",
    "improvement_candidates",
)

#: De migraties van vóór de productie-engine liggen vast: sha256 van de tekst (regeleinden als "\n"),
#: gelijk aan de basis van ronde 3 (0f080d3).
EARLIER_MIGRATIONS = {
    "0001_initial.sql": "253990dae3c67637d768148e8c7133ae4a0be27cd4013239d57df4d90dac53b4",
    "0002_book_layout.sql": "072fd5d68f06db564871577830e23bdfaf80e5442c3f5712a57d7a65e8645582",
    "0003_integrity_guards.sql": "2df188a2f53060e6a76c8ff5d94accb1c59297a3b9b22d8fa23b9fa3bd50e518",
    "0004_status_rules.sql": "c32c22b3a12f80e6de4d9f75463fe73dd1411de53a094d2793967090d47e21fc",
    "0005_export_attempts.sql": "d3c2eb4476e88d76a5a50ffe1a60034e80414498ae140b7b8efb4b862ba832d8",
}

#: Hoe een rij van elke tabel heet in "een bestaande ... kan niet worden vervangen".
EXISTING_NOUN = {
    "intake_submissions": "een bestaande inzending",
    "production_jobs": "een bestaande rij",
    "production_job_configs": "een bestaande versie",
    "project_budgets": "een bestaande versie",
    "production_steps": "een bestaande rij",
    "step_runs": "een bestaande uitvoering",
    "provider_calls": "een bestaande aanroep",
    "artifacts": "een bestaande versie",
    "qa_results": "een bestaande uitkomst",
    "qa_labels": "een bestaand oordeel",
    "book_reviews": "een bestaande beoordeling",
    "brand_masters": "een bestaande master",
    "project_references": "een bestaande referentie",
    "improvement_candidates": "een bestaande kandidaat",
}

#: De melding van ``<tabel>_no_delete``.
NO_DELETE = {
    "intake_submissions": "inzendingen kunnen niet worden verwijderd",
    "production_jobs": "verwijderen is niet toegestaan, annuleer of archiveer in plaats daarvan",
    "production_job_configs": "versies kunnen niet worden verwijderd",
    "project_budgets": "versies kunnen niet worden verwijderd",
    "production_steps": "stappen kunnen niet worden verwijderd",
    "step_runs": "uitvoeringen kunnen niet worden verwijderd",
    "provider_calls": "aanroepen kunnen niet worden verwijderd",
    "artifacts": "versies kunnen niet worden verwijderd",
    "qa_results": "uitkomsten van controles kunnen niet worden verwijderd",
    "qa_labels": "oordelen kunnen niet worden verwijderd",
    "book_reviews": "beoordelingen kunnen niet worden verwijderd",
    "brand_masters": "verwijderen is niet toegestaan, trek de master in",
    "project_references": "verwijderen is niet toegestaan, archiveer in plaats daarvan",
    "improvement_candidates": "verwijderen is niet toegestaan, archiveer in plaats daarvan",
}

#: De melding van ``<tabel>_no_update``: deze tabellen zijn helemaal onveranderlijk.
NO_UPDATE = {
    "intake_submissions": "een inzending is onveranderlijk",
    "production_job_configs": "versies zijn onveranderlijk",
    "project_budgets": "versies zijn onveranderlijk",
    "artifacts": "versies zijn onveranderlijk",
    "qa_results": "een uitkomst van een controle is onveranderlijk",
    "qa_labels": "een oordeel is onveranderlijk",
    "book_reviews": "beoordelingen zijn onveranderlijk",
}

#: Tabellen waarin nog iets mag wijzigen (de stand); daar ligt het id vast met ``<tabel>_id_immutable``.
ID_IMMUTABLE = (
    "production_jobs",
    "production_steps",
    "step_runs",
    "provider_calls",
    "brand_masters",
    "project_references",
    "improvement_candidates",
)

_RAISE_RE = re.compile(r"RAISE\(ABORT, '([^']*)'\)")


# ----------------------------------------------------------------------------
# De wereld: drie fictieve projecten met een productie
# ----------------------------------------------------------------------------


def _content(backend: Backend, title: str, child: str, color: str) -> SimpleNamespace:
    """Een project met wat de productietabellen aanwijzen: onderdeel, scène, beelden, een fout en een PDF."""
    project = backend.projects.create(title, "Fictief testproject")
    hero = backend.bible.create_entity(project.id, "character", child, {"hair": "bruine krullen"})
    scene = backend.scenes.create(project.id, "De tuin", f"{child} zoekt de ster.", "Tuin bij nacht", [hero.id])
    ref_image = backend.images.import_reference(
        project.id, png_bytes(color, (40, 30)), "referentie.png", title=child, entity_ids=[hero.id]
    )
    image = backend.images.import_generated(project.id, png_bytes(color, (64, 64)), "tuin-1.png", scene_id=scene.id)
    issue = backend.reviews.add_issue(image.id, "character", "medium", "Het haar is te lang.", entity_id=hero.id)
    pdf = backend.files.store_pdf(f"%PDF-1.4\n% review-PDF van {child} (testbestand)\n%%EOF\n".encode())
    return SimpleNamespace(
        project=project.id,
        child=child,
        entity=hero.id,
        scene=scene.id,
        ref_image=ref_image.id,
        image=image.id,
        issue=issue.id,
        pdf_sha256=pdf.sha256,
        pdf_bytes=pdf.byte_size,
        source="test",
        external_id=f"bestelling-{child.lower()}",
        fingerprint=sha256_text(f"fictief boek van {child}, versie 1"),
    )


def export(conn: sqlite3.Connection, side: SimpleNamespace, kind: str, fingerprint: str, **columns) -> int:
    """Een export van een project (met een eigen exportpoging), met de PDF van dat project."""
    return rows.book_export(
        conn,
        side.project,
        kind=kind,
        sha256=side.pdf_sha256,
        byte_size=side.pdf_bytes,
        fingerprint=fingerprint,
        **columns,
    )


def _production_a(conn: sqlite3.Connection, a: SimpleNamespace) -> None:
    """Project A: een geannuleerde en een lopende proefproductie, met in elke nieuwe tabel rijen."""
    a.submission = rows.submission(conn, a.project, source=a.source, external_id=a.external_id)
    a.old_job = rows.job(conn, a.project, a.submission, status="cancelled", status_reason="superseded")
    a.old_config = rows.job_config(conn, a.old_job)
    a.job = rows.job(conn, a.project, a.submission, status="running", supersedes_job_id=a.old_job)
    a.config = rows.job_config(conn, a.job)
    a.budget = rows.project_budget(conn, a.project)
    a.step = rows.step(conn, a.job, "personalization", status="running")
    a.closed_run = rows.run(conn, a.step, status="interrupted")
    a.run = rows.run(conn, a.step)
    a.call = rows.call(conn, a.run)
    a.failed_call = rows.call(conn, a.run, role="editor", status="failed", failure_kind="temporary")
    a.fallback_call = rows.call(
        conn, a.run, fallback_of_call_id=a.failed_call, requested_model="mock-tekst-2", status="succeeded"
    )
    a.rejected_call = rows.call(conn, a.run, role="critic", status="rejected", request={"prompt": "geweigerde vraag"})
    a.artifact = rows.artifact(conn, a.project, "personalization_analysis", step_run_id=a.run)
    a.decision = rows.artifact(conn, a.project, "human_decision", job_id=a.job, content={"decision_kind": "retry"})
    a.qa = rows.qa_result(
        conn,
        a.run,
        target_type="image",
        image_id=a.image,
        outcome="finding",
        severity="reject",
        issue_id=a.issue,
        provider_call_id=a.fallback_call,
    )
    a.label = rows.qa_label(conn, a.project, "confirmed", qa_result_id=a.qa, image_id=a.image)
    a.missed = rows.qa_label(conn, a.project, "missed", scene_id=a.scene)
    a.export = export(conn, a, "review", a.fingerprint)
    a.review = rows.book_review(conn, a.project, "approved", a.fingerprint, job_id=a.job)
    a.ref = rows.project_reference(
        conn, a.project, "CHILD-MAIN", "character", a.ref_image, entity_id=a.entity, status="approved"
    )
    a.style_ref = rows.project_reference(
        conn, a.project, "MOCK-STIJL", "style_master", a.ref_image, status="provisional"
    )
    a.improvement = rows.improvement(conn, a.project, book_review_id=a.review)


def _production_b(conn: sqlite3.Connection, b: SimpleNamespace) -> None:
    """Project B: het "andere" project, om verwijzingen tussen projecten te beproeven."""
    b.submission = rows.submission(conn, b.project, source=b.source, external_id=b.external_id)
    chain = rows.running_chain(conn, b.project)
    b.job, b.config, b.step, b.run = chain.job_id, chain.config_id, chain.step_id, chain.run_id
    b.call = rows.call(conn, b.run)
    b.artifact = rows.artifact(conn, b.project, "personalization_analysis", step_run_id=b.run)
    b.qa = rows.qa_result(conn, b.run)
    b.export = export(conn, b, "review", b.fingerprint)
    b.review = rows.book_review(conn, b.project, "changes_requested", b.fingerprint)


def build_world(backend: Backend) -> SimpleNamespace:
    """Project A (vol), project B (het andere project), project C (leeg) en drie merkmasters."""
    a = _content(backend, "Mila en de verdwenen ster", "Mila", "#336699")
    b = _content(backend, "Noor en de draak", "Noor", "#993366")
    c = SimpleNamespace(project=backend.projects.create("Lucas en de maan", "Fictief testproject").id)
    picture = backend.images.get(a.ref_image)
    master_file = {
        "sha256": picture.sha256,
        "file_ext": picture.file_ext,
        "mime_type": picture.mime_type,
        "byte_size": picture.byte_size,
        "width": picture.width,
        "height": picture.height,
    }
    with backend.db.write() as conn:
        _production_a(conn, a)
        _production_b(conn, b)
        masters = SimpleNamespace(
            file=master_file,
            released=rows.brand_master(conn, "PROEF-STIJL", "style_master", status="released", **master_file),
            imported=rows.brand_master(conn, "PROEF-STIJL", "style_master", **master_file),
            retired=rows.brand_master(conn, "PROEF-LAYOUT", "layout_master", status="retired", **master_file),
        )
    return SimpleNamespace(backend=backend, a=a, b=b, c=c, masters=masters)


@pytest.fixture
def world(backend: Backend) -> SimpleNamespace:
    return build_world(backend)


# ----------------------------------------------------------------------------
# Hulpmiddelen
# ----------------------------------------------------------------------------


@contextmanager
def probing(backend: Backend) -> Iterator[sqlite3.Connection]:
    """Een verbinding van de applicatie in een transactie die aan het eind wordt teruggedraaid."""
    conn = backend.db.connect()
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    finally:
        conn.execute("ROLLBACK")
        conn.close()


@contextmanager
def bare(backend: Backend) -> Iterator[sqlite3.Connection]:
    """Een kale verbinding (zoals een los script): ``foreign_keys`` en ``recursive_triggers`` uit."""
    conn = sqlite3.connect(backend.db.path, isolation_level=None)
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 0
    assert conn.execute("PRAGMA recursive_triggers").fetchone()[0] == 0
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    finally:
        conn.execute("ROLLBACK")
        conn.close()


@contextmanager
def undone(conn: sqlite3.Connection, name: str = "proef") -> Iterator[None]:
    """Voer iets uit en draai het daarna terug."""
    conn.execute(f"SAVEPOINT {name}")
    try:
        yield
    finally:
        conn.execute(f"ROLLBACK TO {name}")
        conn.execute(f"RELEASE {name}")


def refusal(act: Callable[[], object]) -> str | None:
    """De melding waarmee de database de opdracht weigert, of None als hij lukt."""
    try:
        act()
    except sqlite3.IntegrityError as exc:
        return str(exc)
    return None


def table_rows(conn: sqlite3.Connection, table: str) -> list[tuple]:
    return [tuple(row) for row in conn.execute(f"SELECT rowid, * FROM {table} ORDER BY rowid")]


def row_values(conn: sqlite3.Connection, table: str, row_id: int) -> dict[str, object]:
    cursor = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,))
    names = [column[0] for column in cursor.description]
    return dict(zip(names, cursor.fetchone(), strict=True))


def write_row(conn: sqlite3.Connection, verb: str, table: str, values: dict[str, object]) -> None:
    columns = list(values)
    sql = f"{verb} INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"
    conn.execute(sql, [values[column] for column in columns])


def schema_sql(conn: sqlite3.Connection, kind: str, name: str) -> str:
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type = ? AND name = ?", (kind, name)).fetchone()
    assert row is not None, f"{kind} {name} ontbreekt"
    return row[0]


def migration_0006() -> db_module.Migration:
    (migration,) = [migration for migration in db_module.load_migrations() if migration.name == MIGRATION_NAME]
    return migration


def triggers_of_0006() -> list[str]:
    """De namen van de triggers die migratie 0006 aanmaakt (ook de twee die zij opnieuw aanmaakt)."""
    return re.findall(r"^CREATE TRIGGER (\w+)", migration_0006().sql, flags=re.MULTILINE)


def trigger_messages(conn: sqlite3.Connection) -> set[tuple[str, str]]:
    """Elke (trigger, melding) van migratie 0006, gelezen uit de triggers zoals SQLite ze bewaart."""
    return {
        (name, message)
        for name in triggers_of_0006()
        for message in _RAISE_RE.findall(schema_sql(conn, "trigger", name))
    }


def complete_project(conn: sqlite3.Connection, project_id: int) -> None:
    """Een project langs de toegestane stappen naar 'completed' (migratie 0004)."""
    for status in ("in_production", "in_review", "completed"):
        conn.execute("UPDATE projects SET status = ? WHERE id = ?", (status, project_id))


def archive_project(conn: sqlite3.Connection, project_id: int) -> None:
    conn.execute("UPDATE projects SET is_archived = 1 WHERE id = ?", (project_id,))


def running_job(conn: sqlite3.Connection, project_id: int, **columns) -> int:
    """Een lopende productie zonder stappen, met instellingen (in een project zonder lopende productie)."""
    job = rows.job(conn, project_id, _submission_of(conn, project_id), status="running", **columns)
    rows.job_config(conn, job)
    return job


def _submission_of(conn: sqlite3.Connection, project_id: int) -> int:
    found = conn.execute(
        "SELECT id FROM intake_submissions WHERE project_id = ? ORDER BY intake_version DESC LIMIT 1", (project_id,)
    ).fetchone()
    return int(found[0]) if found else rows.submission(conn, project_id)


def job_status_columns(status: str) -> dict[str, object]:
    """Wat er bij een status van een productie hoort (reden, reservering, einde): zo blijven de CHECK's heel."""
    reason = {"needs_input": "clarification_needed", "blocked": "internal_error", "cancelled": "cancelled_by_human"}
    running = status == "running"
    return {
        "status": status,
        "status_reason": reason.get(status, ""),
        "status_detail": "{}",
        "lease_owner": rows.RUNNER if running else "",
        "lease_expires_at": rows.later(10) if running else None,
        "finished_at": utc_now() if status in ("completed", "cancelled") else None,
    }


def set_job_status(conn: sqlite3.Connection, job_id: int, status: str) -> None:
    columns = job_status_columns(status)
    assignments = ", ".join(f"{name} = ?" for name in columns)
    conn.execute(f"UPDATE production_jobs SET {assignments} WHERE id = ?", [*columns.values(), job_id])


# --- Een nieuwe, geldige rij per tabel, en een bestaande ------------------------------------------

#: Een nieuwe rij die elke regel van 0006 doorlaat. Extra kolommen (zoals ``id``) gaan mee.
FRESH: dict[str, Callable[..., int]] = {
    "intake_submissions": lambda c, w, **k: rows.submission(c, w.a.project, external_id=w.a.external_id, **k),
    "production_jobs": lambda c, w, **k: rows.job(c, w.a.project, w.a.submission, status="cancelled", **k),
    "production_job_configs": lambda c, w, **k: rows.job_config(c, w.a.job, **k),
    "project_budgets": lambda c, w, **k: rows.project_budget(c, w.a.project, **k),
    "production_steps": lambda c, w, **k: rows.step(
        c, w.a.job, "references", scope=f"ref:PROEF-{rows.next_number(c, 'production_steps', 'id')}", **k
    ),
    "step_runs": lambda c, w, **k: rows.run(c, w.a.step, status="interrupted", **k),
    "provider_calls": lambda c, w, **k: rows.call(c, w.a.run, **k),
    "artifacts": lambda c, w, **k: rows.artifact(c, w.a.project, "story_brief", **k),
    "qa_results": lambda c, w, **k: rows.qa_result(c, w.a.run, **k),
    "qa_labels": lambda c, w, **k: rows.qa_label(c, w.a.project, "missed", **k),
    "book_reviews": lambda c, w, **k: rows.book_review(c, w.a.project, "approved", w.a.fingerprint, **k),
    "brand_masters": lambda c, w, **k: rows.brand_master(c, "PROEF-NIEUW", "style_master", **w.masters.file, **k),
    "project_references": lambda c, w, **k: rows.project_reference(
        c, w.a.project, "PROEF-NIEUW", "character", w.a.ref_image, **k
    ),
    "improvement_candidates": lambda c, w, **k: rows.improvement(c, w.a.project, **k),
}

#: Een bestaande rij per tabel. Waar de stand nog mag wijzigen, is het een open rij (een lopende
#: productie, stap en uitvoering, een verstuurde aanroep), zodat alleen de beproefde regel weigert.
EXISTING: dict[str, Callable[[SimpleNamespace], int]] = {
    "intake_submissions": lambda w: w.a.submission,
    "production_jobs": lambda w: w.a.job,
    "production_job_configs": lambda w: w.a.config,
    "project_budgets": lambda w: w.a.budget,
    "production_steps": lambda w: w.a.step,
    "step_runs": lambda w: w.a.run,
    "provider_calls": lambda w: w.a.call,
    "artifacts": lambda w: w.a.artifact,
    "qa_results": lambda w: w.a.qa,
    "qa_labels": lambda w: w.a.label,
    "book_reviews": lambda w: w.a.review,
    "brand_masters": lambda w: w.masters.released,
    "project_references": lambda w: w.a.ref,
    "improvement_candidates": lambda w: w.a.improvement,
}


# ----------------------------------------------------------------------------
# De proeven per trigger
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Probe:
    """Eén proef: ``build`` maakt de uitgangssituatie en geeft de opdracht terug die moet worden geweigerd."""

    trigger: str
    message: str
    build: Callable[[sqlite3.Connection, SimpleNamespace], Callable[[], object]]
    #: Triggers die in deze proef eerst weggaan, omdat zij deze melding anders altijd voor zijn.
    without: tuple[str, ...] = ()


PROBES: list[Probe] = []


def probe(trigger: str, message: str, *, without: tuple[str, ...] = ()):
    def register(build):
        PROBES.append(Probe(trigger, message, build, without))
        return build

    return register


def _id_exists(table: str):
    return lambda c, w: lambda: FRESH[table](c, w, id=EXISTING[table](w))


def _helper_row_missing(table: str):
    def build(c, w):
        # Een beschadigde database nabootsen: de regel van deze tabel in de hulptabel is weg.
        c.execute("DROP TRIGGER id_watermarks_no_delete")
        c.execute("DELETE FROM id_watermarks WHERE table_name = ?", (table,))
        return lambda: FRESH[table](c, w)

    return build


def _id_below_one(table: str):
    return lambda c, w: lambda: FRESH[table](c, w, id=0)


def _id_below_the_highest(table: str):
    def build(c, w):
        top = c.execute(f"SELECT MAX(id) FROM {table}").fetchone()[0]
        FRESH[table](c, w, id=top + 2)
        return lambda: FRESH[table](c, w, id=top + 1)

    return build


def _delete(table: str):
    return lambda c, w: lambda: c.execute(f"DELETE FROM {table} WHERE id = ?", (EXISTING[table](w),))


def _touch(table: str):
    return lambda c, w: lambda: c.execute(f"UPDATE {table} SET id = id WHERE id = ?", (EXISTING[table](w),))


def _renumber(table: str):
    return lambda c, w: lambda: c.execute(f"UPDATE {table} SET id = id + 1000 WHERE id = ?", (EXISTING[table](w),))


for _table in PRODUCTION_TABLES:
    _noun = EXISTING_NOUN[_table]
    PROBES += [
        Probe(
            f"{_table}_no_replace",
            f"{_table}: dit id bestaat al; {_noun} kan niet worden vervangen",
            _id_exists(_table),
        ),
        Probe(
            f"{_table}_id_ascending",
            f"{_table}: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd",
            _helper_row_missing(_table),
        ),
        Probe(f"{_table}_id_ascending", f"{_table}: een id moet 1 of hoger zijn", _id_below_one(_table)),
        Probe(
            f"{_table}_id_ascending",
            f"{_table}: een nieuw id moet hoger zijn dan elk bestaand id; {_noun} kan niet worden vervangen",
            _id_below_the_highest(_table),
        ),
        Probe(f"{_table}_no_delete", f"{_table}: {NO_DELETE[_table]}", _delete(_table)),
    ]
for _table, _message in NO_UPDATE.items():
    PROBES.append(Probe(f"{_table}_no_update", f"{_table}: {_message}", _touch(_table)))
for _table in ID_IMMUTABLE:
    PROBES.append(Probe(f"{_table}_id_immutable", f"{_table}: het id van een rij ligt vast", _renumber(_table)))


# --- deel 2 en 3: issues, de hulptabel en de andere unieke sleutels -------------------------------


@probe("issues_check_id_immutable", "issues: een bevinding is onveranderlijk")
def change_the_check_that_found_an_issue(c, w):
    return lambda: c.execute("UPDATE issues SET check_id = 'VS03' WHERE id = ?", (w.a.issue,))


@probe(
    "id_watermarks_no_insert",
    "id_watermarks: deze hulptabel hoort bij de bewaking; er kan geen regel worden toegevoegd",
)
def add_a_row_to_the_helper_table(c, w):
    return lambda: c.execute("INSERT INTO id_watermarks (table_name, max_id) VALUES ('proef', 0)")


@probe(
    "intake_submissions_no_replace",
    "intake_submissions: deze intakeversie bestaat al; een bestaande inzending kan niet worden vervangen",
)
def same_intake_version_again(c, w):
    return lambda: rows.submission(c, w.a.project, external_id=w.a.external_id, intake_version=1)


@probe("production_jobs_no_replace", "production_jobs: dit project heeft al een lopende productie")
def second_unfinished_production(c, w):
    return lambda: rows.job(c, w.a.project, w.a.submission)


@probe(
    "production_job_configs_no_replace",
    "production_job_configs: deze versie bestaat al; een bestaande versie kan niet worden vervangen",
)
def same_config_version_again(c, w):
    return lambda: rows.job_config(c, w.a.job, version_no=1)


@probe(
    "project_budgets_no_replace",
    "project_budgets: deze versie bestaat al; een bestaande versie kan niet worden vervangen",
)
def same_budget_version_again(c, w):
    return lambda: rows.project_budget(c, w.a.project, version_no=1)


@probe(
    "production_steps_no_replace",
    "production_steps: deze stap bestaat al; een bestaande rij kan niet worden vervangen",
)
def same_step_twice_in_one_production(c, w):
    return lambda: rows.step(c, w.a.job, "personalization")


@probe(
    "step_runs_no_replace",
    "step_runs: deze uitvoering bestaat al; een bestaande uitvoering kan niet worden vervangen",
)
def same_run_number_again(c, w):
    return lambda: rows.run(c, w.a.step, run_no=1, status="interrupted")


@probe("step_runs_no_replace", "step_runs: deze stap wordt al uitgevoerd")
def second_running_run_of_one_step(c, w):
    return lambda: rows.run(c, w.a.step)


@probe(
    "provider_calls_no_replace",
    "provider_calls: deze poging bestaat al; een bestaande aanroep kan niet worden vervangen",
)
def same_attempt_again(c, w):
    return lambda: rows.call(c, w.a.run, attempt_no=1)


@probe("provider_calls_no_replace", "provider_calls: voor deze aanroep is al een reservemodel gebruikt")
def second_fallback_for_one_failure(c, w):
    return lambda: rows.call(c, w.a.run, fallback_of_call_id=w.a.failed_call, requested_model="mock-tekst-3")


@probe(
    "artifacts_no_replace",
    "artifacts: deze versie bestaat al; een bestaande versie kan niet worden vervangen",
    without=("artifacts_version_sequence",),
)
def same_document_version_again(c, w):
    # Met artifacts_version_sequence erbij komt deze melding nooit: een versie die al bestaat, is nooit
    # de volgende, en die trigger kijkt eerder (een nieuwere trigger gaat in SQLite voor). Zonder hem
    # houdt de bewaking uit deel 3 het net zo goed tegen; dat laat deze proef zien.
    return lambda: rows.artifact(c, w.a.project, "personalization_analysis", version_no=1)


@probe(
    "brand_masters_no_replace",
    "brand_masters: deze versie bestaat al; een bestaande master kan niet worden vervangen",
)
def same_master_version_again(c, w):
    return lambda: rows.brand_master(c, "PROEF-STIJL", "style_master", version_no=1, **w.masters.file)


@probe("brand_masters_no_replace", "brand_masters: deze master heeft al een vrijgegeven versie")
def second_released_version_of_a_master(c, w):
    return lambda: rows.brand_master(c, "PROEF-STIJL", "style_master", status="released", **w.masters.file)


@probe(
    "project_references_no_replace",
    "project_references: deze versie bestaat al; een bestaande referentie kan niet worden vervangen",
)
def same_reference_version_again(c, w):
    return lambda: rows.project_reference(c, w.a.project, "CHILD-MAIN", "character", w.a.ref_image, version_no=1)


# --- deel 3 en 4: wat vastligt ---------------------------------------------------------------------


@probe("brand_masters_one_released_on_update", "brand_masters: deze master heeft al een vrijgegeven versie")
def release_a_second_version_later(c, w):
    return lambda: c.execute(
        "UPDATE brand_masters SET status = 'released', released_by = ?, released_at = ? WHERE id = ?",
        (rows.TESTER, utc_now(), w.masters.imported),
    )


@probe(
    "production_jobs_identity_immutable",
    "production_jobs: project, inzending en soort van een productie liggen vast",
)
def turn_a_trial_production_into_a_real_one(c, w):
    return lambda: c.execute("UPDATE production_jobs SET mode = 'live' WHERE id = ?", (w.a.job,))


@probe("production_steps_identity_immutable", "production_steps: de stap zelf ligt vast")
def rename_a_step(c, w):
    return lambda: c.execute("UPDATE production_steps SET step_key = 'story_brief' WHERE id = ?", (w.a.step,))


@probe("step_runs_identity_immutable", "step_runs: het begin van een uitvoering ligt vast")
def change_the_input_of_a_running_run(c, w):
    return lambda: c.execute("UPDATE step_runs SET input_fingerprint = ? WHERE id = ?", ("f" * 64, w.a.run))


@probe("step_runs_finished_is_final", "step_runs: een afgeronde uitvoering is onveranderlijk")
def reopen_a_finished_run(c, w):
    return lambda: c.execute(
        "UPDATE step_runs SET status = 'running', finished_at = NULL, error_kind = '' WHERE id = ?", (w.a.closed_run,)
    )


@probe("provider_calls_identity_immutable", "provider_calls: het verzoek van een aanroep ligt vast")
def change_the_model_of_a_sent_call(c, w):
    return lambda: c.execute("UPDATE provider_calls SET requested_model = 'mock-tekst-9' WHERE id = ?", (w.a.call,))


@probe("provider_calls_finished_is_final", "provider_calls: een afgeronde aanroep is onveranderlijk")
def rewrite_the_costs_of_a_finished_call(c, w):
    return lambda: c.execute("UPDATE provider_calls SET cost_micros = 0 WHERE id = ?", (w.a.failed_call,))


@probe("brand_masters_file_immutable", "brand_masters: het bestand en de herkomst van een master liggen vast")
def swap_the_file_of_a_master(c, w):
    return lambda: c.execute("UPDATE brand_masters SET sha256 = ? WHERE id = ?", ("f" * 64, w.masters.released))


@probe(
    "project_references_identity_immutable",
    "project_references: beeld, rol en versie van een referentie liggen vast",
)
def swap_the_image_of_a_reference(c, w):
    return lambda: c.execute("UPDATE project_references SET image_id = ? WHERE id = ?", (w.a.image, w.a.ref))


@probe("improvement_candidates_identity_immutable", "improvement_candidates: de melding zelf ligt vast")
def rewrite_an_improvement_candidate(c, w):
    return lambda: c.execute(
        "UPDATE improvement_candidates SET title = 'Iets anders' WHERE id = ?", (w.a.improvement,)
    )


# --- deel 5: statusovergangen ----------------------------------------------------------------------


@probe("production_jobs_status_transition", "production_jobs: deze statusovergang is niet toegestaan")
def queued_production_straight_to_needs_input(c, w):
    job = rows.job(c, w.c.project, _submission_of(c, w.c.project))
    return lambda: set_job_status(c, job, "needs_input")


@probe("production_steps_status_transition", "production_steps: deze statusovergang is niet toegestaan")
def pending_step_straight_to_succeeded(c, w):
    step = rows.step(c, w.a.job, "story_brief", input_fingerprint=rows.FINGERPRINT)
    return lambda: c.execute("UPDATE production_steps SET status = 'succeeded' WHERE id = ?", (step,))


@probe(
    "production_steps_status_transition",
    "production_steps: een stap kan alleen lopen binnen een lopende productie",
)
def step_runs_while_its_production_waits(c, w):
    job = rows.job(c, w.c.project, _submission_of(c, w.c.project))  # in de wachtrij
    step = rows.step(c, job, "intake_validate")
    return lambda: c.execute("UPDATE production_steps SET status = 'running' WHERE id = ?", (step,))


@probe(
    "production_steps_status_transition",
    "production_steps: rond eerst de lopende uitvoering van deze stap af",
)
def step_done_while_its_run_still_runs(c, w):
    return lambda: c.execute(
        "UPDATE production_steps SET status = 'succeeded', input_fingerprint = ? WHERE id = ?",
        (rows.FINGERPRINT, w.a.step),
    )


@probe("brand_masters_status_transition", "brand_masters: deze statusovergang is niet toegestaan")
def retired_master_back_to_imported(c, w):
    return lambda: c.execute("UPDATE brand_masters SET status = 'imported' WHERE id = ?", (w.masters.retired,))


@probe("project_references_status_transition", "project_references: deze statusovergang is niet toegestaan")
def approved_reference_back_to_candidate(c, w):
    return lambda: c.execute("UPDATE project_references SET status = 'candidate' WHERE id = ?", (w.a.ref,))


@probe(
    "improvement_candidates_status_transition",
    "improvement_candidates: deze statusovergang is niet toegestaan",
)
def proposal_released_without_a_trial(c, w):
    return lambda: c.execute(
        "UPDATE improvement_candidates SET status = 'released', decided_by = ?, decided_at = ?, test_evidence = ?"
        " WHERE id = ?",
        (rows.TESTER, utc_now(), canonical_json([{"test": "fictieve proef"}]), w.a.improvement),
    )


# --- deel 6: regels van de keten -------------------------------------------------------------------


@probe("intake_submissions_one_identity", "intake_submissions: deze inzending hoort al bij een ander project")
def same_order_in_another_project(c, w):
    return lambda: rows.submission(c, w.b.project, external_id=w.a.external_id)


@probe("intake_submissions_one_identity", "intake_submissions: dit project hoort al bij een andere inzending")
def second_order_for_one_project(c, w):
    return lambda: rows.submission(c, w.a.project, external_id="een-andere-bestelling")


@probe(
    "intake_submissions_one_identity",
    "intake_submissions: er bestaat al een nieuwere intakeversie van deze inzending",
)
def older_intake_version_after_a_newer_one(c, w):
    rows.submission(c, w.a.project, external_id=w.a.external_id, intake_version=3)
    return lambda: rows.submission(c, w.a.project, external_id=w.a.external_id, intake_version=2)


@probe(
    "production_jobs_status_requirements",
    "production_jobs: rond eerst de lopende stappen van deze productie af",
)
def production_back_to_the_queue_while_a_step_runs(c, w):
    return lambda: set_job_status(c, w.a.job, "queued")


@probe(
    "production_jobs_status_requirements",
    "production_jobs: goedgekeurd kan alleen als de laatste beoordeling van het boek een goedkeuring is",
)
def approved_without_an_approval(c, w):
    job = rows.job(c, w.c.project, _submission_of(c, w.c.project), status="awaiting_human_review")
    return lambda: set_job_status(c, job, "approved")


@probe(
    "production_jobs_status_requirements",
    "production_jobs: goedgekeurd kan alleen als de laatste beoordeling van het boek een goedkeuring is",
)
def approved_after_the_approval_was_overtaken(c, w):
    # Project C: eerst goedgekeurd, daarna vraagt een nieuwere beoordeling om wijzigingen. De laatste
    # beoordeling telt, niet of er ooit een goedkeuring was.
    side = SimpleNamespace(**{**vars(w.a), "project": w.c.project})
    version = sha256_text("het boek van project C")
    export(c, side, "review", version)
    rows.book_review(c, w.c.project, "approved", version)
    rows.book_review(c, w.c.project, "changes_requested", version)
    job = rows.job(c, w.c.project, _submission_of(c, w.c.project), status="awaiting_human_review")
    return lambda: set_job_status(c, job, "approved")


@probe(
    "production_jobs_status_requirements",
    "production_jobs: herzien kan alleen als de laatste beoordeling van het boek om wijzigingen vraagt",
)
def revision_without_a_request(c, w):
    job = rows.job(c, w.c.project, _submission_of(c, w.c.project), status="awaiting_human_review")
    return lambda: set_job_status(c, job, "revision_requested")


@probe("step_runs_step_running", "step_runs: een uitvoering kan alleen beginnen bij een stap die loopt")
def run_for_a_step_that_has_not_started(c, w):
    step = rows.step(c, w.a.job, "story_brief")
    return lambda: rows.run(c, step)


@probe(
    "provider_calls_inside_running_run",
    "provider_calls: een aanroep kan alleen binnen een lopende uitvoering van een stap",
)
def call_in_a_finished_run(c, w):
    return lambda: rows.call(c, w.a.closed_run)


@probe("artifacts_inside_running_run", "artifacts: een document van een stap kan alleen binnen een lopende uitvoering")
def document_in_a_finished_run(c, w):
    return lambda: rows.artifact(c, w.a.project, "story_brief", step_run_id=w.a.closed_run)


@probe(
    "qa_results_inside_running_run",
    "qa_results: een uitkomst kan alleen binnen een lopende uitvoering van een stap",
)
def outcome_in_a_finished_run(c, w):
    return lambda: rows.qa_result(c, w.a.closed_run)


MODE_GUARD = (
    "provider_calls: een proefproductie gebruikt alleen nepdiensten en een echte productie alleen echte diensten"
)


@probe("provider_calls_mode_guard", MODE_GUARD)
def mock_service_in_a_real_production(c, w):
    chain = rows.running_chain(c, w.c.project, mode="live", budget_micros=1_000, paid_calls_approved_by=rows.TESTER)
    return lambda: rows.call(c, chain.run_id, is_mock=True)


@probe("provider_calls_mode_guard", MODE_GUARD)
def real_service_in_a_trial_production(c, w):
    # Ook met goedgekeurde instellingen en een budget van het project: een proefproductie betaalt nooit.
    approved = rows.job_config(c, w.a.job, budget_micros=1_000, paid_calls_approved_by=rows.TESTER)
    return lambda: rows.call(c, w.a.run, is_mock=False, job_config_id=approved)


PAID_NEEDS_APPROVAL = (
    "provider_calls: een betaalde aanroep kan alleen met de nieuwste instellingen van de productie en een budget"
    " dat een mens heeft goedgekeurd"
)


@probe("provider_calls_paid_needs_approval", PAID_NEEDS_APPROVAL)
def paid_call_without_approval(c, w):
    rows.project_budget(c, w.c.project)
    chain = rows.running_chain(c, w.c.project, mode="live", budget_micros=1_000)
    return lambda: rows.call(c, chain.run_id)


@probe("provider_calls_paid_needs_approval", PAID_NEEDS_APPROVAL)
def paid_call_with_an_older_approval(c, w):
    rows.project_budget(c, w.c.project)
    chain = rows.running_chain(c, w.c.project, mode="live", budget_micros=1_000, paid_calls_approved_by=rows.TESTER)
    rows.job_config(c, chain.job_id, budget_micros=2_000)  # nieuwere instellingen, nog niet goedgekeurd
    return lambda: rows.call(c, chain.run_id)  # met de oude, goedgekeurde instellingen van de uitvoering


@probe(
    "provider_calls_within_budget",
    "provider_calls: het budget van deze productie is niet toereikend voor deze aanroep",
)
def call_over_the_production_budget(c, w):
    return lambda: rows.call(c, w.a.run, estimated_cost_micros=1)  # budget van deze proefproductie: 0


@probe(
    "provider_calls_within_project_budget",
    "provider_calls: een betaalde aanroep kan alleen als een mens een budget voor dit project heeft vastgelegd",
)
def paid_call_without_a_project_budget(c, w):
    chain = rows.running_chain(c, w.c.project, mode="live", budget_micros=1_000, paid_calls_approved_by=rows.TESTER)
    return lambda: rows.call(c, chain.run_id)


@probe(
    "provider_calls_within_project_budget",
    "provider_calls: het budget van dit project is niet toereikend voor deze aanroep",
)
def paid_call_over_the_project_budget(c, w):
    rows.project_budget(c, w.c.project, budget_micros=100)
    chain = rows.running_chain(c, w.c.project, mode="live", budget_micros=1_000, paid_calls_approved_by=rows.TESTER)
    return lambda: rows.call(c, chain.run_id, estimated_cost_micros=101)


FALLBACK_ONLY_TECHNICAL = (
    "provider_calls: een reservemodel mag alleen na een technische storing van dezelfde vraag in hetzelfde project"
)


@probe("provider_calls_fallback_only_technical", FALLBACK_ONLY_TECHNICAL)
def fallback_after_a_permanent_error(c, w):
    failed = rows.call(c, w.a.run, role="vertaler", status="failed", failure_kind="permanent")
    reason = {"reason_kind": "temporary", "from_model": "mock-tekst-1", "to_model": "mock-tekst-2"}  # onjuist
    return lambda: rows.call(
        c, w.a.run, fallback_of_call_id=failed, requested_model="mock-tekst-2", fallback_reason=reason
    )


@probe("provider_calls_fallback_only_technical", FALLBACK_ONLY_TECHNICAL)
def fallback_after_a_stop_for_a_human(c, w):
    failed = rows.call(c, w.a.run, role="vertaler", status="failed", failure_kind="stop_and_ask_human")
    reason = {"reason_kind": "temporary", "from_model": "mock-tekst-1", "to_model": "mock-tekst-2"}  # onjuist
    return lambda: rows.call(
        c, w.a.run, fallback_of_call_id=failed, requested_model="mock-tekst-2", fallback_reason=reason
    )


@probe("provider_calls_fallback_only_technical", FALLBACK_ONLY_TECHNICAL)
def fallback_for_a_failure_of_another_project(c, w):
    failed = rows.call(c, w.b.run, status="failed", failure_kind="temporary")
    return lambda: rows.call(c, w.a.run, fallback_of_call_id=failed, requested_model="mock-tekst-2")


@probe(
    "provider_calls_fallback_only_technical",
    "provider_calls: een reservemodel is een ander model dan het model dat uitviel",
)
def fallback_to_the_same_model(c, w):
    failed = rows.call(c, w.a.run, role="vertaler", status="failed", failure_kind="temporary")
    return lambda: rows.call(c, w.a.run, fallback_of_call_id=failed)


@probe(
    "provider_calls_never_resend_rejected",
    "provider_calls: deze vraag is eerder geweigerd of geblokkeerd en wordt niet opnieuw verstuurd; een mens past"
    " eerst de invoer aan",
)
def resend_a_refused_question_to_another_model(c, w):
    return lambda: rows.call(
        c, w.a.run, role="critic", request={"prompt": "geweigerde vraag"}, requested_model="mock-tekst-2"
    )


@probe("book_reviews_rules", "book_reviews: de engine kan een boek niet zelf beoordelen")
def engine_approves_its_own_book(c, w):
    return lambda: rows.book_review(c, w.a.project, "approved", w.a.fingerprint, reviewer=rows.RUNNER)


@probe("book_reviews_rules", "book_reviews: de opmerkingen moeten een lijst zijn")
def feedback_that_is_not_a_list(c, w):
    return lambda: rows.book_review(
        c, w.a.project, "changes_requested", w.a.fingerprint, feedback={"comment": "Anders, graag."}
    )


FEEDBACK_ITEM = (
    "book_reviews: elke opmerking heeft een soort (text, scene, image, cover, layout of general), een doel (een"
    " nummer of leeg) en een tekst"
)


def _feedback_probe(item: object) -> None:
    def build(c, w):
        return lambda: rows.book_review(c, w.a.project, "changes_requested", w.a.fingerprint, feedback=[item])

    PROBES.append(Probe("book_reviews_rules", FEEDBACK_ITEM, build))


for _item in (
    {"target_type": "kleur", "target_id": None, "comment": "Warmer."},  # onbekende soort
    {"target_id": 3, "comment": "Warmer."},  # geen soort
    {"target_type": "scene", "target_id": "drie", "comment": "Warmer."},  # doel is geen nummer
    {"target_type": "scene", "comment": "Warmer."},  # geen doel
    {"target_type": "scene", "target_id": 3, "comment": "   "},  # lege tekst
    {"target_type": "scene", "target_id": 3, "comment": 7},  # tekst is geen tekst
    "Warmer.",  # geen object
):
    _feedback_probe(_item)


@probe("book_reviews_rules", "book_reviews: wie om wijzigingen vraagt, geeft minstens één opmerking")
def changes_requested_without_feedback(c, w):
    return lambda: rows.book_review(c, w.a.project, "changes_requested", w.a.fingerprint, feedback=[])


@probe("brand_masters_role_fixed", "brand_masters: deze master heeft al een andere rol")
def master_changes_role_in_a_new_version(c, w):
    return lambda: rows.brand_master(c, "PROEF-STIJL", "layout_master", **w.masters.file)


# --- deel 7: geen verwijzingen tussen projecten ----------------------------------------------------


@probe("production_jobs_same_project", "production_jobs: de inzending hoort niet bij het project van deze productie")
def production_for_the_order_of_another_project(c, w):
    return lambda: rows.job(c, w.a.project, w.b.submission, status="cancelled")


@probe("production_jobs_same_project", "production_jobs: er is een nieuwere intakeversie van deze inzending")
def production_for_an_outdated_intake_version(c, w):
    rows.submission(c, w.a.project, external_id=w.a.external_id)  # intakeversie 2
    return lambda: rows.job(c, w.a.project, w.a.submission, status="cancelled")


@probe("production_jobs_same_project", "production_jobs: de vervangen productie hoort niet bij hetzelfde project")
def production_that_replaces_one_of_another_project(c, w):
    return lambda: rows.job(c, w.a.project, w.a.submission, status="cancelled", supersedes_job_id=w.b.job)


@probe("production_steps_same_project", "production_steps: de productie hoort niet bij het project van deze stap")
def step_of_a_production_of_another_project(c, w):
    return lambda: rows.step(c, w.a.job, "story_brief", project_id=w.b.project)


@probe("production_steps_same_project", "production_steps: de scène hoort niet bij het project van deze stap")
def step_for_a_scene_of_another_project(c, w):
    return lambda: rows.step(c, w.a.job, "scene_art", scope=f"scene:{w.b.scene}")


@probe("production_steps_same_project", "production_steps: de beoordeling hoort niet bij het project van deze stap")
def step_for_a_review_of_another_project(c, w):
    return lambda: rows.step(c, w.a.job, "feedback", scope=f"review:{w.b.review}")


@probe(
    "step_runs_same_project",
    "step_runs: de stap hoort niet bij de productie en het project van deze uitvoering",
)
def run_that_claims_another_production(c, w):
    return lambda: rows.run(
        c, w.a.step, job_id=w.b.job, project_id=w.b.project, job_config_id=w.b.config, status="interrupted"
    )


@probe("step_runs_same_project", "step_runs: de instellingen horen niet bij de productie van deze uitvoering")
def run_with_the_settings_of_another_production(c, w):
    return lambda: rows.run(c, w.a.step, job_config_id=w.b.config, status="interrupted")


@probe("provider_calls_same_project", "provider_calls: de productie hoort niet bij het project van deze aanroep")
def call_booked_on_another_project(c, w):
    return lambda: rows.call(c, w.a.run, project_id=w.b.project)


@probe("provider_calls_same_project", "provider_calls: de uitvoering hoort niet bij de productie van deze aanroep")
def call_in_a_run_of_another_production(c, w):
    return lambda: rows.call(c, w.a.run, project_id=w.b.project, job_id=w.b.job, job_config_id=w.b.config)


@probe("provider_calls_same_project", "provider_calls: de instellingen horen niet bij de productie van deze aanroep")
def call_with_the_settings_of_another_production(c, w):
    return lambda: rows.call(c, w.a.run, job_config_id=w.b.config)


@probe("artifacts_same_project", "artifacts: de uitvoering hoort niet bij het project van dit document")
def document_from_a_run_of_another_project(c, w):
    return lambda: rows.artifact(c, w.a.project, "story_brief", step_run_id=w.b.run)


@probe("artifacts_same_project", "artifacts: de productie hoort niet bij het project van dit document")
def decision_about_a_production_of_another_project(c, w):
    return lambda: rows.artifact(c, w.a.project, "human_decision", job_id=w.b.job)


@probe("artifacts_same_project", "artifacts: de uitvoering hoort niet bij de productie van dit document")
def document_of_a_run_under_another_production(c, w):
    return lambda: rows.artifact(c, w.a.project, "story_brief", step_run_id=w.a.run, job_id=w.a.old_job)


@probe("artifacts_same_project", "artifacts: de uitvoering hoort niet bij de productie van dit document")
def document_of_a_run_without_a_production(c, w):
    return lambda: rows.artifact(c, w.a.project, "story_brief", step_run_id=w.a.run, job_id=None)


@probe("artifacts_same_project", "artifacts: de scène hoort niet bij het project van dit document")
def document_about_a_scene_of_another_project(c, w):
    return lambda: rows.artifact(c, w.a.project, "scene_brief", scope=f"scene:{w.b.scene}")


@probe("artifacts_same_project", "artifacts: het beeld hoort niet bij het project van dit document")
def document_about_an_image_of_another_project(c, w):
    return lambda: rows.artifact(c, w.a.project, "image_qa_report", scope=f"image:{w.b.image}")


@probe("artifacts_same_project", "artifacts: de beoordeling hoort niet bij het project van dit document")
def document_about_a_review_of_another_project(c, w):
    return lambda: rows.artifact(c, w.a.project, "feedback_analysis", scope=f"review:{w.b.review}")


@probe("artifacts_version_sequence", "artifacts: een nieuwe versie krijgt het volgende nummer")
def document_version_that_skips_a_number(c, w):
    return lambda: rows.artifact(c, w.a.project, "personalization_analysis", version_no=3)


@probe("qa_results_same_project", "qa_results: de uitvoering hoort niet bij het project van deze uitkomst")
def outcome_from_a_run_of_another_project(c, w):
    return lambda: rows.qa_result(c, w.b.run, project_id=w.a.project)


@probe("qa_results_same_project", "qa_results: de aanroep hoort niet bij het project van deze uitkomst")
def outcome_of_a_call_of_another_project(c, w):
    return lambda: rows.qa_result(c, w.a.run, provider_call_id=w.b.call)


@probe("qa_results_same_project", "qa_results: het beeld hoort niet bij het project van deze uitkomst")
def outcome_about_an_image_of_another_project(c, w):
    return lambda: rows.qa_result(c, w.a.run, target_type="image", image_id=w.b.image)


@probe("qa_results_same_project", "qa_results: de scène hoort niet bij het project van deze uitkomst")
def outcome_about_a_scene_of_another_project(c, w):
    return lambda: rows.qa_result(c, w.a.run, target_type="scene", scene_id=w.b.scene)


@probe("qa_results_same_project", "qa_results: het document hoort niet bij het project van deze uitkomst")
def outcome_about_a_document_of_another_project(c, w):
    return lambda: rows.qa_result(c, w.a.run, artifact_id=w.b.artifact)


@probe("qa_results_same_project", "qa_results: de fout hoort niet bij het beeld van deze uitkomst")
def outcome_with_the_issue_of_another_image(c, w):
    return lambda: rows.qa_result(
        c, w.a.run, target_type="image", image_id=w.a.image, outcome="finding", issue_id=w.b.issue
    )


@probe("qa_labels_same_project", "qa_labels: de uitkomst hoort niet bij het project van dit oordeel")
def label_for_an_outcome_of_another_project(c, w):
    return lambda: rows.qa_label(c, w.a.project, "confirmed", qa_result_id=w.b.qa)


@probe("qa_labels_same_project", "qa_labels: het beeld hoort niet bij het project van dit oordeel")
def label_about_an_image_of_another_project(c, w):
    return lambda: rows.qa_label(c, w.a.project, "missed", image_id=w.b.image)


@probe("qa_labels_same_project", "qa_labels: de scène hoort niet bij het project van dit oordeel")
def label_about_a_scene_of_another_project(c, w):
    return lambda: rows.qa_label(c, w.a.project, "missed", scene_id=w.b.scene)


@probe("qa_labels_same_project", "qa_labels: de fout hoort niet bij het project van dit oordeel")
def label_about_an_issue_of_another_project(c, w):
    return lambda: rows.qa_label(c, w.a.project, "missed", issue_id=w.b.issue)


@probe("book_reviews_same_project", "book_reviews: de productie hoort niet bij het project van deze beoordeling")
def review_that_names_a_production_of_another_project(c, w):
    return lambda: rows.book_review(c, w.a.project, "approved", w.a.fingerprint, job_id=w.b.job)


@probe(
    "project_references_same_project",
    "project_references: het beeld hoort niet bij het project van deze referentie",
)
def reference_with_an_image_of_another_project(c, w):
    return lambda: rows.project_reference(c, w.a.project, "CHILD-NOOR", "character", w.b.image)


@probe(
    "project_references_same_project",
    "project_references: het onderdeel hoort niet bij het project van deze referentie",
)
def reference_for_a_character_of_another_project(c, w):
    return lambda: rows.project_reference(
        c, w.a.project, "CHILD-NOOR", "character", w.a.ref_image, entity_id=w.b.entity
    )


@probe(
    "improvement_candidates_same_project",
    "improvement_candidates: de beoordeling hoort niet bij het project van deze kandidaat",
)
def improvement_from_a_review_of_another_project(c, w):
    return lambda: rows.improvement(c, w.a.project, book_review_id=w.b.review)


# --- deel 8: soorten export en de beoordeling van het boek -----------------------------------------


@probe("export_attempts_known_kind", "export_attempts: onbekende soort export")
def export_of_an_unknown_kind(c, w):
    attempt = {
        "project_id": w.a.project,
        "kind": "proefdruk",
        "status": "open",
        "created_by": rows.TESTER,
        "created_at": utc_now(),
    }
    return lambda: rows.insert(c, "export_attempts", attempt)


VERSION_OF_THE_BOOK = (
    "book_exports: een review-PDF en een vrijgegeven boek dragen de versie van het boek (sha256 in kleine letters)"
)


@probe("book_exports_kind_rules", VERSION_OF_THE_BOOK)
def review_pdf_without_a_version(c, w):
    return lambda: export(c, w.a, "review", "")


@probe("book_exports_kind_rules", VERSION_OF_THE_BOOK)
def released_book_with_a_version_in_capitals(c, w):
    return lambda: export(c, w.a, "released", w.a.fingerprint.upper())


RELEASE_NEEDS_APPROVAL = (
    "book_exports: vrijgeven kan alleen met een geldige goedkeuring van precies deze versie van het boek"
)


@probe("book_exports_kind_rules", RELEASE_NEEDS_APPROVAL)
def release_another_version_than_the_approved_one(c, w):
    return lambda: export(c, w.a, "released", sha256_text("een andere versie van het boek"))


@probe("book_exports_kind_rules", RELEASE_NEEDS_APPROVAL)
def release_after_changes_were_requested(c, w):
    return lambda: export(c, w.b, "released", w.b.fingerprint)


@probe("book_exports_kind_rules", RELEASE_NEEDS_APPROVAL)
def release_without_any_review(c, w):
    return lambda: export(c, SimpleNamespace(**{**vars(w.a), "project": w.c.project}), "released", w.a.fingerprint)


FINAL_NEEDS_APPROVAL = (
    "book_exports: na een beoordeling kan een drukklaar boek alleen van precies de goedgekeurde versie"
)


@probe("book_exports_kind_rules", FINAL_NEEDS_APPROVAL)
def print_files_of_another_version_than_the_approved_one(c, w):
    return lambda: export(c, w.a, "final", sha256_text("een andere versie van het boek"))


@probe("book_exports_kind_rules", FINAL_NEEDS_APPROVAL)
def print_files_after_changes_were_requested(c, w):
    return lambda: export(c, w.b, "final", w.b.fingerprint)


REVIEW_NEEDS_PDF = (
    "book_reviews: beoordelen kan alleen als er een review-PDF van precies deze versie van het boek is"
)


@probe("book_reviews_needs_review_export", REVIEW_NEEDS_PDF)
def review_of_a_version_without_a_review_pdf(c, w):
    return lambda: rows.book_review(c, w.a.project, "approved", sha256_text("een versie zonder review-PDF"))


@probe("book_reviews_needs_review_export", REVIEW_NEEDS_PDF)
def review_of_the_review_pdf_of_another_project(c, w):
    return lambda: rows.book_review(c, w.a.project, "approved", w.b.fingerprint)


AWAIT_NEEDS_PDF = (
    "production_jobs: wachten op beoordeling kan alleen met een review-PDF die tijdens deze productie is gemaakt"
)


@probe("production_jobs_output_requirements", AWAIT_NEEDS_PDF)
def await_review_without_a_review_pdf(c, w):
    job = running_job(c, w.c.project)
    return lambda: set_job_status(c, job, "awaiting_human_review")


@probe("production_jobs_output_requirements", AWAIT_NEEDS_PDF)
def await_review_with_a_review_pdf_of_an_earlier_production(c, w):
    side = SimpleNamespace(**{**vars(w.a), "project": w.c.project})
    export(c, side, "review", w.a.fingerprint, created_at="2026-01-01T00:00:00.000Z")
    job = running_job(c, w.c.project)
    return lambda: set_job_status(c, job, "awaiting_human_review")


COMPLETE_NEEDS_RELEASE = (
    "production_jobs: afronden kan alleen met een vrijgegeven boek van de goedgekeurde versie"
)


@probe("production_jobs_output_requirements", COMPLETE_NEEDS_RELEASE)
def complete_without_a_released_book(c, w):
    job = running_job(c, w.c.project)
    return lambda: set_job_status(c, job, "completed")


@probe("production_jobs_output_requirements", COMPLETE_NEEDS_RELEASE)
def complete_with_the_released_book_of_an_older_version(c, w):
    side = SimpleNamespace(**{**vars(w.a), "project": w.c.project})
    old, new = sha256_text("versie 1 van het boek"), sha256_text("versie 2 van het boek")
    export(c, side, "review", old)
    rows.book_review(c, w.c.project, "approved", old)
    export(c, side, "released", old)
    export(c, side, "review", new)
    rows.book_review(c, w.c.project, "approved", new)  # de goedkeuring van versie 2 is nog niet vrijgegeven
    job = running_job(c, w.c.project)
    return lambda: set_job_status(c, job, "completed")


# --- deel 9: het slot op een afgerond of gearchiveerd project ---------------------------------------

LOCKED_DOCUMENT = "artifacts: het project is afgerond of gearchiveerd, de inhoud ligt vast"
LOCKED_REFERENCE = "project_references: het project is afgerond of gearchiveerd, de inhoud ligt vast"


@probe("artifacts_locked_insert", LOCKED_DOCUMENT)
def document_in_an_archived_project(c, w):
    archive_project(c, w.a.project)
    return lambda: rows.artifact(c, w.a.project, "story_brief")


@probe("artifacts_locked_insert", LOCKED_DOCUMENT)
def document_in_a_completed_project(c, w):
    complete_project(c, w.a.project)
    return lambda: rows.artifact(c, w.a.project, "human_decision", job_id=w.a.job)


@probe("project_references_locked_insert", LOCKED_REFERENCE)
def reference_in_a_completed_project(c, w):
    complete_project(c, w.a.project)
    return lambda: rows.project_reference(c, w.a.project, "PROEF-NA-AFRONDEN", "character", w.a.ref_image)


@probe("project_references_locked_update", LOCKED_REFERENCE)
def approve_a_reference_in_an_archived_project(c, w):
    archive_project(c, w.a.project)
    return lambda: c.execute(
        "UPDATE project_references SET status = 'approved', decided_by = ?, decided_at = ? WHERE id = ?",
        (rows.TESTER, utc_now(), w.a.style_ref),
    )


@probe("project_references_locked_update", LOCKED_REFERENCE)
def archive_a_reference_in_a_completed_project(c, w):
    complete_project(c, w.a.project)
    return lambda: c.execute("UPDATE project_references SET is_archived = 1 WHERE id = ?", (w.a.ref,))


def test_every_trigger_hit_with_own_message(world: SimpleNamespace) -> None:
    """Elke trigger van 0006 weigert met zijn eigen melding, en zonder die trigger komt die melding niet."""
    problems: list[str] = []
    hit: set[tuple[str, str]] = set()
    with probing(world.backend) as conn:
        expected = trigger_messages(conn)
        for item in PROBES:
            label = f"{item.trigger} / {item.build.__name__}"
            with undone(conn, "proef"):
                for name in item.without:
                    conn.execute(f"DROP TRIGGER {name}")
                act = item.build(conn, world)
                message = refusal(act)
                if message != item.message:
                    problems.append(f"{label}: verwacht {item.message!r}, kreeg {message!r}")
                    continue
                # Zonder deze trigger komt de melding niet meer: hij weigerde zelf.
                with undone(conn, "zonder"):
                    conn.execute(f"DROP TRIGGER {item.trigger}")
                    if refusal(act) == item.message:
                        problems.append(f"{label}: dezelfde melding ook zonder deze trigger")
            hit.add((item.trigger, item.message))
    assert problems == []
    assert len(triggers_of_0006()) == len(set(triggers_of_0006())) == 105
    assert {trigger for trigger, _ in expected} == set(triggers_of_0006())
    assert len(expected) == 181
    assert sorted(expected - hit) == []  # elke melding van elke trigger is geraakt
    assert sorted(hit - expected) == []  # en geen proef rekent op een melding die niet bestaat
    # Alleen deze melding is met alle triggers erbij niet te bereiken (zie de proef zelf).
    assert [(item.trigger, item.without) for item in PROBES if item.without] == [
        ("artifacts_no_replace", ("artifacts_version_sequence",))
    ]


# ----------------------------------------------------------------------------
# De CHECK-regels
# ----------------------------------------------------------------------------

CHECKS: list[tuple[str, bool, Callable[[sqlite3.Connection, SimpleNamespace], Callable[[], object]]]] = []


def check(fragment: str, *, exact: bool = False):
    """Een CHECK-proef: de melding is "CHECK constraint failed: <regel>" en de regel bevat ``fragment``.

    Met ``exact`` is het een regel die in een trigger staat: dan is de melding precies ``fragment``.
    """

    def register(build):
        CHECKS.append((fragment, exact, build))
        return build

    return register


def _new_job(c, w, **columns):
    return lambda: rows.job(c, w.c.project, _submission_of(c, w.c.project), **columns)


@check("COALESCE(json_extract(status_detail, '$.cause'), '')")
def needs_human_decision_without_a_cause(c, w):
    return _new_job(c, w, status="blocked", status_reason="needs_human_decision", status_detail={})


@check("COALESCE(json_extract(status_detail, '$.cause'), '')")
def needs_human_decision_with_an_unknown_cause(c, w):
    return _new_job(c, w, status="blocked", status_reason="needs_human_decision", status_detail={"cause": "zomaar"})


@check("CASE status")
def blocked_for_an_unknown_reason(c, w):
    return _new_job(c, w, status="blocked", status_reason="kapot")


@check("CASE status")
def queued_with_a_reason(c, w):
    return _new_job(c, w, status_reason="clarification_needed")


@check("CASE status")
def cancelled_without_a_reason(c, w):
    return _new_job(c, w, status="cancelled", status_reason="")


@check("(status = 'running') = (lease_owner <> '')")
def running_without_a_runner(c, w):
    return _new_job(c, w, status="running", lease_owner="", lease_expires_at=None)


@check("(lease_owner = '') = (lease_expires_at IS NULL)")
def reservation_without_an_end(c, w):
    return _new_job(c, w, status="running", lease_expires_at=None)


@check("(status IN ('completed', 'cancelled')) = (finished_at IS NOT NULL)")
def cancelled_without_an_end(c, w):
    return _new_job(c, w, status="cancelled", finished_at=None)


@check("is_archived = 0 OR status IN ('completed', 'cancelled')")
def archived_while_still_queued(c, w):
    return _new_job(c, w, is_archived=1)


@check("mode IN ('mock', 'live')")
def unknown_mode(c, w):
    return _new_job(c, w, mode="echt")


@check("paid_calls_approved_by NOT LIKE 'engine:%'")
def engine_approves_paid_calls(c, w):
    return lambda: rows.job_config(c, w.a.job, budget_micros=10, paid_calls_approved_by=rows.RUNNER)


@check("paid_calls_approved_by = '' OR budget_micros > 0")
def paid_calls_approved_without_a_budget(c, w):
    return lambda: rows.job_config(c, w.a.job, budget_micros=0, paid_calls_approved_by=rows.TESTER)


@check("budget_micros >= 0")
def negative_production_budget(c, w):
    return lambda: rows.job_config(c, w.a.job, budget_micros=-1)


@check("set_by NOT LIKE 'engine:%'")
def engine_sets_the_project_budget(c, w):
    return lambda: rows.project_budget(c, w.a.project, set_by=rows.RUNNER)


@check("length(trim(set_by)) > 0")
def project_budget_without_a_name(c, w):
    return lambda: rows.project_budget(c, w.a.project, set_by="  ")


@check("CASE step_key")
def illustration_step_without_a_scene(c, w):
    return lambda: rows.step(c, w.a.job, "scene_art")


@check("CASE step_key")
def manuscript_step_for_one_scene(c, w):
    return lambda: rows.step(c, w.a.job, "manuscript", scope=f"scene:{w.a.scene}")


@check("scope = '' OR scope = 'cover'")
def reference_step_with_a_lowercase_key(c, w):
    return lambda: rows.step(c, w.a.job, "references", scope="ref:kind")


@check("status <> 'succeeded' OR length(input_fingerprint) = 64")
def step_succeeded_without_a_fingerprint(c, w):
    return lambda: rows.step(c, w.a.job, "story_brief", status="succeeded", input_fingerprint="")


@check("status NOT IN ('failed', 'blocked', 'interrupted') OR length(trim(error_kind)) > 0")
def run_failed_without_a_cause(c, w):
    return lambda: rows.run(c, w.a.step, status="failed", error_kind="")


@check("status <> 'succeeded' OR error_kind = ''")
def run_succeeded_with_an_error(c, w):
    return lambda: rows.run(c, w.a.step, status="succeeded", error_kind="timeout")


@check("(status = 'running') = (finished_at IS NULL)")
def run_interrupted_without_an_end(c, w):
    return lambda: rows.run(c, w.a.step, status="interrupted", finished_at=None)


@check("kind IN ('text', 'image', 'vision')")
def call_of_an_unknown_kind(c, w):
    return lambda: rows.call(c, w.a.run, kind="audio")


@check("status <> 'succeeded' OR outcome IN ('ok', 'image')")
def call_succeeded_with_a_refusal(c, w):
    return lambda: rows.call(c, w.a.run, status="succeeded", outcome="refusal")


@check("status <> 'unknown_outcome' OR (outcome IN ('error', 'interrupted') AND possibly_paid = 1)")
def call_with_unknown_outcome_that_cannot_have_cost(c, w):
    return lambda: rows.call(c, w.a.run, status="unknown_outcome", possibly_paid=False)


@check("failure_kind = '' OR outcome IN ('error', 'interrupted')")
def call_succeeded_with_a_failure(c, w):
    return lambda: rows.call(c, w.a.run, status="succeeded", failure_kind="temporary")


@check("(is_fallback = 1) = (fallback_of_call_id IS NOT NULL)")
def fallback_that_does_not_say_so(c, w):
    failed = rows.call(c, w.a.run, role="vertaler", status="failed", failure_kind="temporary")
    return lambda: rows.call(c, w.a.run, fallback_of_call_id=failed, is_fallback=False, requested_model="mock-tekst-2")


@check("status <> 'succeeded' OR length(trim(served_model)) > 0")
def call_succeeded_without_the_model_that_answered(c, w):
    return lambda: rows.call(c, w.a.run, status="succeeded", served_model="")


@check("(response_sha256 IS NULL) = (response_ext IS NULL)")
def stored_response_without_a_file_type(c, w):
    return lambda: rows.call(c, w.a.run, status="succeeded", response_sha256="0" * 64, response_bytes=10)


@check("kind IN ('intake_normalized'")
def document_of_an_unknown_kind(c, w):
    return lambda: rows.artifact(c, w.a.project, "dagboek")


@check("scope = '' OR scope = 'cover'")
def document_with_an_unknown_scope(c, w):
    return lambda: rows.artifact(c, w.a.project, "cover_brief", scope="Cover")


@check("basis <> 'simulated' OR is_mock = 1")
def simulated_document_that_is_not_mock(c, w):
    return lambda: rows.artifact(c, w.a.project, "story_brief", basis="simulated", is_mock=False)


@check("basis <> 'model_judgement' OR is_mock = 0")
def model_judgement_from_a_mock(c, w):
    return lambda: rows.artifact(c, w.a.project, "story_brief", basis="model_judgement", is_mock=True)


@check("kind <> 'human_decision'")
def decision_without_a_production(c, w):
    return lambda: rows.artifact(c, w.a.project, "human_decision")


@check("kind <> 'human_decision'")
def decision_by_the_engine(c, w):
    return lambda: rows.artifact(c, w.a.project, "human_decision", job_id=w.a.job, created_by=rows.RUNNER)


@check("kind <> 'human_decision'")
def decision_without_a_name(c, w):
    return lambda: rows.artifact(c, w.a.project, "human_decision", job_id=w.a.job, created_by=" ")


@check("kind <> 'human_decision'")
def decision_written_by_a_step(c, w):
    return lambda: rows.artifact(c, w.a.project, "human_decision", step_run_id=w.a.run)


@check("kind <> 'human_decision'")
def decision_that_is_not_human(c, w):
    return lambda: rows.artifact(c, w.a.project, "human_decision", job_id=w.a.job, basis="deterministic")


@check("artifacts: de uitvoering hoort niet bij de productie van dit document", exact=True)
def step_document_without_a_production(c, w):
    # Geen CHECK maar deel 7: een document van een stap draagt de productie van die uitvoering.
    return lambda: rows.artifact(c, w.a.project, "story_brief", step_run_id=w.a.run, job_id=None)


@check("(outcome = 'finding') = (severity <> '')")
def finding_without_a_severity(c, w):
    return lambda: rows.qa_result(c, w.a.run, outcome="finding", severity="")


@check("(outcome = 'finding') = (severity <> '')")
def pass_with_a_severity(c, w):
    return lambda: rows.qa_result(c, w.a.run, severity="signal")


@check("outcome <> 'not_executable' OR length(trim(reason)) > 0")
def not_executable_without_a_reason(c, w):
    return lambda: rows.qa_result(c, w.a.run, outcome="not_executable", reason=" ")


@check("issue_id IS NULL OR (image_id IS NOT NULL AND outcome = 'finding')")
def issue_for_an_outcome_without_a_finding(c, w):
    return lambda: rows.qa_result(c, w.a.run, target_type="image", image_id=w.a.image, issue_id=w.a.issue)


@check("basis IN ('deterministic', 'model_judgement', 'simulated')")
def check_outcome_decided_by_a_human(c, w):
    return lambda: rows.qa_result(c, w.a.run, basis="human")


@check("basis <> 'simulated' OR is_mock = 1")
def simulated_outcome_that_is_not_mock(c, w):
    return lambda: rows.qa_result(c, w.a.run, basis="simulated", is_mock=False)


@check("basis <> 'model_judgement' OR is_mock = 0")
def model_outcome_from_a_mock(c, w):
    return lambda: rows.qa_result(c, w.a.run, basis="model_judgement", is_mock=True)


@check("(label = 'missed') = (qa_result_id IS NULL)")
def missed_for_an_existing_outcome(c, w):
    return lambda: rows.qa_label(c, w.a.project, "missed", qa_result_id=w.a.qa)


@check("(label = 'missed') = (qa_result_id IS NULL)")
def confirmed_without_an_outcome(c, w):
    return lambda: rows.qa_label(c, w.a.project, "confirmed")


@check("label NOT IN ('missed', 'accepted') OR length(trim(description)) > 0")
def accepted_without_a_reason(c, w):
    return lambda: rows.qa_label(c, w.a.project, "accepted", qa_result_id=w.a.qa, description="")


@check("reviewer NOT LIKE 'engine:%'")
def label_by_the_engine(c, w):
    return lambda: rows.qa_label(c, w.a.project, "confirmed", qa_result_id=w.a.qa, reviewer=rows.RUNNER)


@check("decision IN ('approved', 'changes_requested')")
def review_with_an_unknown_decision(c, w):
    return lambda: rows.book_review(c, w.a.project, "misschien", w.a.fingerprint)


@check("master_key NOT LIKE 'MOCK%'")
def brand_master_that_is_a_stand_in(c, w):
    return lambda: rows.brand_master(c, "MOCK-STIJL", "style_master", **w.masters.file)


@check("imported_by NOT LIKE 'engine:%'")
def brand_master_imported_by_the_engine(c, w):
    return lambda: rows.brand_master(c, "PROEF-X", "style_master", imported_by=rows.RUNNER, **w.masters.file)


@check("released_by NOT LIKE 'engine:%'")
def brand_master_released_by_the_engine(c, w):
    return lambda: rows.brand_master(
        c, "PROEF-X", "style_master", status="released", released_by=rows.RUNNER, **w.masters.file
    )


@check("status <> 'released' OR (length(trim(released_by)) > 0 AND released_at IS NOT NULL)")
def brand_master_released_without_a_moment(c, w):
    return lambda: rows.brand_master(
        c, "PROEF-X", "style_master", status="released", released_at=None, **w.masters.file
    )


@check("ref_key NOT LIKE 'VIS-%'")
def project_reference_named_like_a_brand_master(c, w):
    return lambda: rows.project_reference(c, w.a.project, "VIS-S01", "character", w.a.ref_image)


@check("role NOT IN ('style_master', 'layout_master') OR (is_mock = 1 AND ref_key LIKE 'MOCK-%')")
def style_reference_that_is_not_a_stand_in(c, w):
    return lambda: rows.project_reference(c, w.a.project, "STIJL-1", "style_master", w.a.ref_image)


@check("role NOT IN ('style_master', 'layout_master') OR (is_mock = 1 AND ref_key LIKE 'MOCK-%')")
def layout_stand_in_that_is_not_mock(c, w):
    return lambda: rows.project_reference(c, w.a.project, "MOCK-LAYOUT", "layout_master", w.a.ref_image, is_mock=False)


@check("status <> 'approved' OR decided_by NOT LIKE 'engine:%'")
def reference_approved_by_the_engine(c, w):
    return lambda: rows.project_reference(
        c, w.a.project, "CHILD-2", "character", w.a.ref_image, status="approved", decided_by=rows.RUNNER
    )


@check("status = 'candidate' OR (length(trim(decided_by)) > 0 AND decided_at IS NOT NULL)")
def reference_provisional_without_a_decider(c, w):
    return lambda: rows.project_reference(
        c, w.a.project, "CHILD-2", "character", w.a.ref_image, status="provisional", decided_by=""
    )


@check("status <> 'released' OR json_array_length(test_evidence) > 0")
def improvement_released_without_a_trial(c, w):
    return lambda: rows.improvement(c, w.a.project, status="released", test_evidence=[])


@check("decided_by NOT LIKE 'engine:%'")
def improvement_released_by_the_engine(c, w):
    return lambda: rows.improvement(c, w.a.project, status="released", decided_by=rows.RUNNER)


@check("status NOT IN ('released', 'rejected') OR (length(trim(decided_by)) > 0 AND decided_at IS NOT NULL)")
def improvement_rejected_without_a_moment(c, w):
    return lambda: rows.improvement(c, w.a.project, status="rejected", decided_at=None)


@check("json_type(payload) = 'object'")
def intake_that_is_not_an_object(c, w):
    return lambda: rows.submission(c, w.a.project, external_id=w.a.external_id, payload=["Mila", 5])


@check("length(payload_sha256) = 64")
def intake_without_a_proper_hash(c, w):
    return lambda: rows.submission(c, w.a.project, external_id=w.a.external_id, payload_sha256="abc")


def test_checks(world: SimpleNamespace) -> None:
    """De CHECK-regels van de nieuwe tabellen: elke proef overtreedt precies één regel."""
    problems: list[str] = []
    with probing(world.backend) as conn:
        for fragment, exact, build in CHECKS:
            with undone(conn):
                message = refusal(build(conn, world))
            if exact:
                good = message == fragment
            else:
                good = message is not None and message.startswith("CHECK constraint failed: ") and fragment in message
            if not good:
                problems.append(f"{build.__name__}: verwacht {fragment!r}, kreeg {message!r}")
    assert problems == []
    assert len(CHECKS) >= 24  # de proef van het ontwerp (§16) had er 24; hier staan er meer


# ----------------------------------------------------------------------------
# Het schema tegen de taxonomie
# ----------------------------------------------------------------------------


def keys_in(sql: str, pattern: str) -> list[str]:
    """De sleutels in de lijst na ``pattern`` (een reguliere expressie die eindigt vóór "IN (")."""
    found = re.findall(pattern + r"\s+(?:NOT\s+)?IN\s*\(([^)]*)\)", sql)
    assert len(found) == 1, f"{pattern!r}: {len(found)} keer gevonden"
    return re.findall(r"'([^']*)'", found[0])


def column_keys(conn: sqlite3.Connection, table: str, column: str) -> set[str]:
    """De sleutels van de CHECK op een kolom; een lege waarde ('' = "nog niet") is geen sleutel.

    Alleen de lijst ``CHECK (<kolom> IN (...))``: een regel als ``CHECK (status NOT IN (...) OR ...)``
    is een voorwaarde tussen kolommen, geen lijst van toegestane sleutels.
    """
    return set(keys_in(schema_sql(conn, "table", table), rf"CHECK \({column}(?!\s+NOT\b)")) - {""}


def transitions_in(conn: sqlite3.Connection, trigger: str) -> dict[str, set[str]]:
    sql = schema_sql(conn, "trigger", trigger)
    pairs = re.findall(r"\(OLD\.status = '(\w+)'\s+AND NEW\.status IN \(([^)]*)\)\)", sql)
    assert pairs, trigger
    return {old: set(re.findall(r"'(\w+)'", targets)) for old, targets in pairs}


def test_taxonomy_mirrors_checks(backend: Backend) -> None:
    """Elke CHECK-lijst en elke tabel met statusovergangen in de database = de taxonomie."""
    t = taxonomy
    column_lists = {
        ("production_jobs", "mode"): t.JOB_MODES,
        ("production_jobs", "status"): t.JOB_STATUSES,
        ("production_steps", "step_key"): t.STEP_KEYS,
        ("production_steps", "status"): t.STEP_STATUSES,
        ("step_runs", "status"): t.STEP_RUN_STATUSES,
        ("provider_calls", "kind"): t.CALL_KINDS,
        ("provider_calls", "status"): t.CALL_STATUSES,
        ("provider_calls", "outcome"): t.CALL_OUTCOMES,
        ("provider_calls", "failure_kind"): t.CALL_FAILURE_KINDS,
        ("artifacts", "kind"): t.ARTIFACT_KINDS,
        ("artifacts", "basis"): t.EVIDENCE_BASES,
        ("qa_results", "level"): t.QA_LEVELS,
        ("qa_results", "target_type"): t.QA_TARGET_TYPES,
        ("qa_results", "outcome"): t.QA_OUTCOMES,
        ("qa_results", "severity"): t.QA_SEVERITIES,
        ("qa_results", "certainty"): t.QA_CERTAINTIES,
        ("qa_labels", "label"): t.QA_LABELS,
        ("book_reviews", "decision"): t.BOOK_REVIEW_DECISIONS,
        ("brand_masters", "role"): t.MASTER_ROLES,
        ("brand_masters", "status"): t.MASTER_STATUSES,
        ("project_references", "role"): t.REFERENCE_ROLES,
        ("project_references", "status"): t.REFERENCE_STATUSES,
        ("improvement_candidates", "target_kind"): t.IMPROVEMENT_TARGETS,
        ("improvement_candidates", "basis"): t.EVIDENCE_BASES,
        ("improvement_candidates", "status"): t.IMPROVEMENT_STATUSES,
    }
    with closing(backend.db.connect()) as conn:
        mismatches = {
            f"{table}.{column}": (sorted(column_keys(conn, table, column)), sorted(keys))
            for (table, column), keys in column_lists.items()
            if column_keys(conn, table, column) != set(keys)
        }
        assert mismatches == {}
        # Een uitkomst van een controle is nooit een besluit van een mens.
        assert column_keys(conn, "qa_results", "basis") == set(t.EVIDENCE_BASES) - {"human"}

        # De redenen per status (CASE in production_jobs) en de oorzaken bij "een mens moet beslissen".
        jobs = schema_sql(conn, "table", "production_jobs")
        reasons = {
            status: set(re.findall(r"'(\w+)'", listed))
            for status, listed in re.findall(r"WHEN '(\w+)' THEN status_reason IN \(([^)]*)\)", jobs)
        }
        assert "ELSE status_reason = ''" in jobs
        assert list(t.JOB_STATUS_REASONS) == list(t.JOB_STATUSES)
        assert {status: set(keys) for status, keys in t.JOB_STATUS_REASONS.items() if keys} == reasons
        assert set(keys_in(jobs, r"COALESCE\(json_extract\(status_detail, '\$\.cause'\), ''\)")) == set(
            t.NEEDS_HUMAN_CAUSES
        )
        assert "needs_human_decision" in t.JOB_STATUS_REASONS["blocked"]

        # Na welke fouten een reservemodel mag: CHECK op fallback_reason en de trigger.
        calls = schema_sql(conn, "table", "provider_calls")
        assert keys_in(calls, r"json_extract\(fallback_reason, '\$\.reason_kind'\)") == list(t.FALLBACK_REASON_KINDS)
        fallback = schema_sql(conn, "trigger", "provider_calls_fallback_only_technical")
        assert keys_in(fallback, r"c\.failure_kind") == list(t.FALLBACK_REASON_KINDS)
        assert set(t.FALLBACK_REASON_KINDS) <= set(t.CALL_FAILURE_KINDS)

        # De soorten opmerking bij een beoordeling en de soorten export (triggers, geen CHECK).
        rules = schema_sql(conn, "trigger", "book_reviews_rules")
        assert set(keys_in(rules, r"COALESCE\(json_extract\(f\.value, '\$\.target_type'\), ''\)")) == set(
            t.FEEDBACK_TARGET_TYPES
        )
        known_kind = schema_sql(conn, "trigger", "export_attempts_known_kind")
        assert set(keys_in(known_kind, r"NEW\.kind")) == set(t.EXPORT_KINDS)
        assert t.EXPORT_KINDS["final"] == "Definitieve drukbestanden"  # het label van ronde 1 blijft

        # Elke naam die "de engine" aanduidt, gebruikt hetzelfde voorvoegsel.
        everything = "\n".join(row[0] for row in conn.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL"))
        assert set(re.findall(r"LIKE '(engine[^%']*)%'", everything)) == {t.ENGINE_ACTOR_PREFIX}

        # De tabellen met statusovergangen (deel 5).
        machines = {
            "production_jobs_status_transition": (t.JOB_STATUSES, t.JOB_TRANSITIONS),
            "production_steps_status_transition": (t.STEP_STATUSES, t.STEP_TRANSITIONS),
            "brand_masters_status_transition": (t.MASTER_STATUSES, t.MASTER_TRANSITIONS),
            "project_references_status_transition": (t.REFERENCE_STATUSES, t.REFERENCE_TRANSITIONS),
            "improvement_candidates_status_transition": (t.IMPROVEMENT_STATUSES, t.IMPROVEMENT_TRANSITIONS),
        }
        for trigger, (statuses, transitions) in machines.items():
            assert sorted(transitions) == sorted(statuses), trigger  # elke status staat erin, ook een eindtoestand
            in_database = transitions_in(conn, trigger)
            assert {old: set(new) for old, new in transitions.items() if new} == in_database, trigger
            assert all(set(new) <= set(statuses) for new in transitions.values()), trigger


def test_taxonomy_has_the_keys_of_the_design() -> None:
    """De sleutels van ontwerp §2.5 die alleen in Python bestaan (de database kent ze niet)."""
    t = taxonomy
    assert t.ENGINE_ACTOR_PREFIX == "engine:"
    assert t.MOCK_GENERATOR_PREFIX == "mock:"
    assert list(t.DECISION_KINDS) == [
        "raise_budget",
        "set_project_budget",
        "approve_paid_calls",
        "set_price_cap",
        "accept_provisional_standards",
        "retry",
        "accept_findings",
        "resolve_open_decision",
        "choose_cover",
    ]
    assert list(t.NEEDS_HUMAN_CAUSES) == ["stop_human", "price_unknown", "provisional_standards", "theme_doubt"]
    assert t.QA_SEVERITY_TO_ISSUE == {"critical": "high", "reject": "medium", "signal": "low"}
    assert set(t.QA_SEVERITY_TO_ISSUE.values()) <= set(t.ISSUE_SEVERITIES)
    assert list(t.EDITORIAL_SEVERITIES) == ["blocker", "major", "polish"]
    assert t.EDITORIAL_SEVERITY_TO_QA == {"blocker": "critical", "major": "reject", "polish": "signal"}
    assert list(t.FINDING_KINDS) == ["error", "preference"]
    assert list(t.EDITORIAL_OUTCOMES) == ["passed", "revise", "needs_human"]
    assert list(t.CRITERION_VERDICTS) == ["good", "sufficient", "insufficient"]
    assert list(t.THEME_OUTCOMES) == ["functional", "doubt", "decorative"]
    assert list(t.CHANGE_KINDS) == ["wording", "action", "recurring"]
    # Van zwaar naar licht (ontwerp §5.9): bij twijfel geldt de eerste.
    assert list(t.FEEDBACK_ROUTES) == [
        "text",
        "brief_change",
        "cover_image",
        "image_only",
        "layout",
        "cover_choice",
        "system",
    ]
    assert list(t.PROMPT_REFERENCE_ROLES) == [
        "STYLE_MASTER",
        "LAYOUT_MASTER",
        "CHARACTER",
        "LOCATION",
        "OBJECT",
        "PREVIOUS_SPREAD",
    ]
    assert list(t.EXPORT_KINDS) == ["final", "review", "released"]
    new_events = {
        "job.created",
        "job.status_changed",
        "job.lease_taken",
        "job.lease_renewed",
        "job.config_added",
        "job.archived",
        "job.recovered",
        "project.budget_set",
        "decision.recorded",
        "qa.issues_resolved",
        "step.created",
        "step.status_changed",
        "run.started",
        "run.finished",
        "ledger.call_started",
        "ledger.call_finished",
        "ledger.call_unknown_outcome",
        "ledger.model_switched",
        "artifact.saved",
        "intake.received",
        "intake.refused",
        "master.imported",
        "master.released",
        "master.retired",
        "reference.added",
        "reference.status_changed",
        "reference.archived",
        "qa.results_recorded",
        "qa.labelled",
        "improvement.proposed",
        "improvement.status_changed",
        "improvement.archived",
        "book.reviewed",
        "book.output_exported",
    }
    assert len(new_events) == 34
    assert new_events <= set(t.EVENT_LABELS)
    # Elke sleutel heeft een Nederlands label, en geen label is leeg.
    for name in (
        "JOB_MODES",
        "JOB_STATUSES",
        "NEEDS_HUMAN_CAUSES",
        "DECISION_KINDS",
        "STEP_KEYS",
        "STEP_STATUSES",
        "STEP_RUN_STATUSES",
        "CALL_KINDS",
        "CALL_STATUSES",
        "CALL_OUTCOMES",
        "CALL_FAILURE_KINDS",
        "ARTIFACT_KINDS",
        "EVIDENCE_BASES",
        "EVIDENCE_LABELS",
        "QA_LEVELS",
        "QA_TARGET_TYPES",
        "QA_OUTCOMES",
        "QA_SEVERITIES",
        "QA_CERTAINTIES",
        "QA_LABELS",
        "BOOK_REVIEW_DECISIONS",
        "FEEDBACK_TARGET_TYPES",
        "FEEDBACK_ROUTES",
        "EDITORIAL_SEVERITIES",
        "FINDING_KINDS",
        "EDITORIAL_OUTCOMES",
        "CRITERION_VERDICTS",
        "THEME_OUTCOMES",
        "CHANGE_KINDS",
        "MASTER_ROLES",
        "MASTER_STATUSES",
        "REFERENCE_ROLES",
        "PROMPT_REFERENCE_ROLES",
        "REFERENCE_STATUSES",
        "IMPROVEMENT_TARGETS",
        "IMPROVEMENT_STATUSES",
        "EXPORT_KINDS",
    ):
        labels = getattr(t, name)
        assert labels and all(isinstance(label, str) and label.strip() for label in labels.values()), name
    assert all(label.strip() for label in t.EVENT_LABELS.values())
    for reasons in t.JOB_STATUS_REASONS.values():
        assert all(label.strip() for label in reasons.values())


# ----------------------------------------------------------------------------
# Elke statusovergang: toegestaan lukt, al het andere weigert
# ----------------------------------------------------------------------------


def _prepare_job_target(conn: sqlite3.Connection, w: SimpleNamespace, status: str) -> None:
    """Wat een doelstatus van een productie in project C vraagt (deel 6 en 8), zodat alleen de overgang telt."""
    side = SimpleNamespace(**{**vars(w.a), "project": w.c.project})
    version = sha256_text("het boek van project C")
    if status in ("awaiting_human_review", "approved", "revision_requested", "completed"):
        export(conn, side, "review", version)
    if status in ("approved", "completed"):
        rows.book_review(conn, w.c.project, "approved", version)
    if status == "revision_requested":
        rows.book_review(conn, w.c.project, "changes_requested", version)
    if status == "completed":
        export(conn, side, "released", version)


def test_status_transitions_follow_the_taxonomy(world: SimpleNamespace) -> None:
    """Elke overgang uit de tabellen van de taxonomie lukt; elke andere weigert met de melding van deel 5."""
    t = taxonomy
    w = world
    outcome: dict[str, list[tuple[str, str]]] = {"lukte": [], "geweigerd": []}
    problems: list[str] = []

    def attempt(table: str, old: str, new: str, allowed: bool, act: Callable[[], object]) -> None:
        message = refusal(act)
        if allowed and message is not None:
            problems.append(f"{table} {old} -> {new}: geweigerd ({message})")
        elif not allowed and message != f"{table}: deze statusovergang is niet toegestaan":
            problems.append(f"{table} {old} -> {new}: verwacht de melding van de overgang, kreeg {message!r}")
        outcome["lukte" if message is None else "geweigerd"].append((table, f"{old}->{new}"))

    with probing(w.backend) as conn:
        submission = _submission_of(conn, w.c.project)
        for old in t.JOB_STATUSES:
            for new in t.JOB_STATUSES:
                if new == old:
                    continue
                with undone(conn):
                    job = rows.job(conn, w.c.project, submission, status=old)
                    _prepare_job_target(conn, w, new)
                    attempt(
                        "production_jobs",
                        old,
                        new,
                        new in t.JOB_TRANSITIONS[old],
                        lambda: set_job_status(conn, job, new),
                    )

        for old in t.STEP_STATUSES:
            for new in t.STEP_STATUSES:
                if new == old:
                    continue
                with undone(conn):
                    step = rows.step(conn, w.a.job, "story_brief", status=old, input_fingerprint=rows.FINGERPRINT)
                    sql = "UPDATE production_steps SET status = ?, updated_at = ? WHERE id = ?"
                    attempt(
                        "production_steps",
                        old,
                        new,
                        new in t.STEP_TRANSITIONS[old],
                        lambda: conn.execute(sql, (new, utc_now(), step)),
                    )

        for old in t.MASTER_STATUSES:
            for new in t.MASTER_STATUSES:
                if new == old:
                    continue
                with undone(conn):
                    master = rows.brand_master(conn, "PROEF-OVERGANG", "style_master", status=old, **w.masters.file)
                    sql = (
                        "UPDATE brand_masters SET status = ?, released_by = ?, released_at = ?, retired_by = ?,"
                        " retired_at = ? WHERE id = ?"
                    )
                    now = utc_now()
                    attempt(
                        "brand_masters",
                        old,
                        new,
                        new in t.MASTER_TRANSITIONS[old],
                        lambda: conn.execute(sql, (new, rows.TESTER, now, rows.TESTER, now, master)),
                    )

        for old in t.REFERENCE_STATUSES:
            for new in t.REFERENCE_STATUSES:
                if new == old:
                    continue
                with undone(conn):
                    ref = rows.project_reference(
                        conn, w.a.project, "PROEF-OVERGANG", "character", w.a.ref_image, status=old
                    )
                    sql = "UPDATE project_references SET status = ?, decided_by = ?, decided_at = ? WHERE id = ?"
                    attempt(
                        "project_references",
                        old,
                        new,
                        new in t.REFERENCE_TRANSITIONS[old],
                        lambda: conn.execute(sql, (new, rows.TESTER, utc_now(), ref)),
                    )

        for old in t.IMPROVEMENT_STATUSES:
            for new in t.IMPROVEMENT_STATUSES:
                if new == old:
                    continue
                with undone(conn):
                    candidate = rows.improvement(conn, w.a.project, status=old)
                    sql = (
                        "UPDATE improvement_candidates SET status = ?, decided_by = ?, decided_at = ?,"
                        " test_evidence = ? WHERE id = ?"
                    )
                    evidence = canonical_json([{"test": "fictieve gecontroleerde proef", "passed": True}])
                    attempt(
                        "improvement_candidates",
                        old,
                        new,
                        new in t.IMPROVEMENT_TRANSITIONS[old],
                        lambda: conn.execute(sql, (new, rows.TESTER, utc_now(), evidence, candidate)),
                    )

    assert problems == []
    machines = (
        (t.JOB_STATUSES, t.JOB_TRANSITIONS),
        (t.STEP_STATUSES, t.STEP_TRANSITIONS),
        (t.MASTER_STATUSES, t.MASTER_TRANSITIONS),
        (t.REFERENCE_STATUSES, t.REFERENCE_TRANSITIONS),
        (t.IMPROVEMENT_STATUSES, t.IMPROVEMENT_TRANSITIONS),
    )
    allowed = sum(len(targets) for _, transitions in machines for targets in transitions.values())
    pairs = sum(len(statuses) * (len(statuses) - 1) for statuses, _ in machines)
    # 20 + 21 + 3 + 6 + 5 toegestane overgangen (productie, stap, master, referentie, verbetering).
    assert (len(outcome["lukte"]), len(outcome["geweigerd"])) == (allowed, pairs - allowed) == (55, 103)


# ----------------------------------------------------------------------------
# Geschiedenis: geen DELETE, geen REPLACE, een id dat stijgt
# ----------------------------------------------------------------------------

#: Bij een kopie met hetzelfde id weigert eerst de bewaking uit deel 3, behalve bij documenten: daar is
#: een bestaande versie nooit "de volgende" (artifacts_version_sequence kijkt eerder).
REPLACE_BY_ID = {"artifacts": "artifacts: een nieuwe versie krijgt het volgende nummer"}

#: Per tabel: een bestaande rij, wat er aan de kopie verandert (``NEXT`` = het volgende nummer) en de
#: melding als de kopie met een nieuw id een andere unieke sleutel (of "hooguit één") raakt.
NEXT = object()
OTHER_KEYS: dict[str, list[tuple[Callable[[SimpleNamespace], int], dict[str, object], str]]] = {
    "intake_submissions": [
        (
            lambda w: w.a.submission,
            {},
            "intake_submissions: deze intakeversie bestaat al; een bestaande inzending kan niet worden vervangen",
        )
    ],
    "production_jobs": [(lambda w: w.a.job, {}, "production_jobs: dit project heeft al een lopende productie")],
    "production_job_configs": [
        (
            lambda w: w.a.config,
            {},
            "production_job_configs: deze versie bestaat al; een bestaande versie kan niet worden vervangen",
        )
    ],
    "project_budgets": [
        (
            lambda w: w.a.budget,
            {},
            "project_budgets: deze versie bestaat al; een bestaande versie kan niet worden vervangen",
        )
    ],
    "production_steps": [
        (lambda w: w.a.step, {}, "production_steps: deze stap bestaat al; een bestaande rij kan niet worden vervangen")
    ],
    "step_runs": [
        (
            lambda w: w.a.closed_run,
            {},
            "step_runs: deze uitvoering bestaat al; een bestaande uitvoering kan niet worden vervangen",
        ),
        (lambda w: w.a.run, {"run_no": NEXT}, "step_runs: deze stap wordt al uitgevoerd"),
    ],
    "provider_calls": [
        (
            lambda w: w.a.call,
            {},
            "provider_calls: deze poging bestaat al; een bestaande aanroep kan niet worden vervangen",
        ),
        (
            lambda w: w.a.fallback_call,
            {"attempt_no": NEXT},
            "provider_calls: voor deze aanroep is al een reservemodel gebruikt",
        ),
    ],
    "artifacts": [(lambda w: w.a.artifact, {}, "artifacts: een nieuwe versie krijgt het volgende nummer")],
    "brand_masters": [
        (
            lambda w: w.masters.imported,
            {},
            "brand_masters: deze versie bestaat al; een bestaande master kan niet worden vervangen",
        ),
        (
            lambda w: w.masters.released,
            {"version_no": NEXT},
            "brand_masters: deze master heeft al een vrijgegeven versie",
        ),
    ],
    "project_references": [
        (
            lambda w: w.a.ref,
            {},
            "project_references: deze versie bestaat al; een bestaande referentie kan niet worden vervangen",
        )
    ],
}


def _copy_for_another_key(conn: sqlite3.Connection, table: str, row_id: int, changes: dict[str, object]) -> dict:
    """De waarden van een bestaande rij zonder id (dus een nieuw id), met de gevraagde volgende nummers."""
    values = row_values(conn, table, row_id)
    del values["id"]
    for column, change in changes.items():
        assert change is NEXT
        values[column] = conn.execute(f"SELECT MAX({column}) + 1 FROM {table}").fetchone()[0]
    return values


def test_history_tables_guarded(world: SimpleNamespace) -> None:
    """Geen DELETE, geen REPLACE (langs het id of een andere sleutel) en een id dat stijgt, in elke nieuwe tabel.

    Op een verbinding van de applicatie én op een kale verbinding, waar ``recursive_triggers`` uit staat:
    daar zou een REPLACE een rij weggooien zonder dat een DELETE-trigger het ziet.
    """
    w = world
    for connect in (probing, bare):
        with connect(w.backend) as conn:
            before = {table: table_rows(conn, table) for table in PRODUCTION_TABLES}
            for table in PRODUCTION_TABLES:
                noun = EXISTING_NOUN[table]
                existing = EXISTING[table](w)
                assert refusal(lambda: conn.execute(f"DELETE FROM {table} WHERE id = ?", (existing,))) == (
                    f"{table}: {NO_DELETE[table]}"
                ), (connect.__name__, table)
                same_id = REPLACE_BY_ID.get(table, f"{table}: dit id bestaat al; {noun} kan niet worden vervangen")
                for verb in ("INSERT OR REPLACE", "REPLACE"):
                    copy = f"{verb} INTO {table} SELECT * FROM {table} WHERE id = ?"
                    assert refusal(lambda: conn.execute(copy, (existing,))) == same_id, (connect.__name__, table, verb)
                for row, changes, message in OTHER_KEYS.get(table, []):
                    values = _copy_for_another_key(conn, table, row(w), changes)
                    for verb in ("INSERT OR REPLACE", "INSERT OR IGNORE"):
                        assert refusal(lambda: write_row(conn, verb, table, values)) == message, (
                            connect.__name__,
                            table,
                            verb,
                            message,
                        )

                # Een id is 1 of hoger, hoger dan elk bestaand id, en stijgt.
                with undone(conn):
                    top = conn.execute(f"SELECT MAX(id) FROM {table}").fetchone()[0]
                    for low in (0, -7):
                        assert refusal(lambda: FRESH[table](conn, w, id=low)) == f"{table}: een id moet 1 of hoger zijn"
                    FRESH[table](conn, w, id=top + 5)
                    assert refusal(lambda: FRESH[table](conn, w, id=top + 2)) == (
                        f"{table}: een nieuw id moet hoger zijn dan elk bestaand id; {noun} kan niet worden vervangen"
                    )
                    first, second = FRESH[table](conn, w), FRESH[table](conn, w)
                    assert top + 5 < first < second, table

            # "Hooguit één" en "een afgeronde rij ligt vast" gelden ook bij UPDATE OR REPLACE.
            now = utc_now()
            updates = [
                (
                    "UPDATE OR REPLACE brand_masters SET status = 'released', released_by = ?, released_at = ?"
                    " WHERE id = ?",
                    (rows.TESTER, now, w.masters.imported),
                    "brand_masters: deze master heeft al een vrijgegeven versie",
                ),
                (
                    "UPDATE OR REPLACE step_runs SET status = 'running', finished_at = NULL, error_kind = ''"
                    " WHERE id = ?",
                    (w.a.closed_run,),
                    "step_runs: een afgeronde uitvoering is onveranderlijk",
                ),
                (
                    "UPDATE OR REPLACE production_jobs SET status = 'running', status_reason = '', lease_owner = ?,"
                    " lease_expires_at = ?, finished_at = NULL WHERE id = ?",
                    (rows.RUNNER, rows.later(10), w.a.old_job),
                    "production_jobs: deze statusovergang is niet toegestaan",
                ),
                (
                    "UPDATE OR REPLACE provider_calls SET fallback_of_call_id = ?, is_fallback = 1 WHERE id = ?",
                    (w.a.failed_call, w.a.call),
                    "provider_calls: het verzoek van een aanroep ligt vast",
                ),
                (
                    "UPDATE OR REPLACE artifacts SET version_no = 1 WHERE id = ?",
                    (w.a.decision,),
                    "artifacts: versies zijn onveranderlijk",
                ),
            ]
            for sql, params, message in updates:
                assert refusal(lambda: conn.execute(sql, params)) == message, (connect.__name__, sql)
            assert {table: table_rows(conn, table) for table in PRODUCTION_TABLES} == before


# ----------------------------------------------------------------------------
# Het budget van het project en schrijven binnen een lopende uitvoering
# ----------------------------------------------------------------------------


def finish(conn: sqlite3.Connection, chain: rows.Chain) -> None:
    """Rond uitvoering en stap af en annuleer de productie (vervangen), zodat er een nieuwe kan komen."""
    now = utc_now()
    conn.execute("UPDATE step_runs SET status = 'succeeded', finished_at = ? WHERE id = ?", (now, chain.run_id))
    conn.execute(
        "UPDATE production_steps SET status = 'succeeded', input_fingerprint = ?, updated_at = ? WHERE id = ?",
        (rows.FINGERPRINT, now, chain.step_id),
    )
    set_job_status(conn, chain.job_id, "cancelled")


def project_costs(conn: sqlite3.Connection, project_id: int) -> int:
    """Wat de echte aanroepen van het project meetellen voor zijn budget (de weergave provider_call_costs)."""
    row = conn.execute(
        "SELECT COALESCE(SUM(counted_cost_micros), 0) FROM provider_call_costs WHERE project_id = ? AND is_mock = 0",
        (project_id,),
    ).fetchone()
    return int(row[0])


NO_PROJECT_BUDGET = (
    "provider_calls: een betaalde aanroep kan alleen als een mens een budget voor dit project heeft vastgelegd"
)
OVER_PROJECT_BUDGET = "provider_calls: het budget van dit project is niet toereikend voor deze aanroep"


def test_project_budget_guard(world: SimpleNamespace) -> None:
    """Zonder budget van het project geen echte aanroep; het budget geldt voor alle producties samen."""
    project = world.c.project
    with probing(world.backend) as conn:
        # Een proefproductie heeft geen budget van het project nodig, en telt er ook niet voor mee.
        trial = rows.running_chain(conn, project, mode="mock", budget_micros=5_000)
        rows.call(conn, trial.run_id, estimated_cost_micros=5_000)
        finish(conn, trial)

        # Een echte productie met goedgekeurde instellingen, maar zonder budget van het project.
        first = rows.running_chain(conn, project, mode="live", budget_micros=2_000, paid_calls_approved_by=rows.TESTER)
        assert refusal(lambda: rows.call(conn, first.run_id, estimated_cost_micros=100)) == NO_PROJECT_BUDGET
        assert refusal(lambda: rows.call(conn, first.run_id, estimated_cost_micros=0)) == NO_PROJECT_BUDGET

        # Een mens legt het budget van het project vast; dan kan het wel.
        rows.project_budget(conn, project, budget_micros=1_000, set_by=rows.TESTER)
        rows.call(conn, first.run_id, status="succeeded", estimated_cost_micros=700, cost_micros=600)
        rows.call(conn, first.run_id, role="editor", estimated_cost_micros=100)  # nog bezig: de schatting telt
        assert project_costs(conn, project) == 700
        finish(conn, first)

        # Een tweede echte productie van hetzelfde project: het budget van het project is samen.
        second = rows.running_chain(
            conn, project, mode="live", budget_micros=2_000, paid_calls_approved_by=rows.TESTER
        )
        assert refusal(lambda: rows.call(conn, second.run_id, estimated_cost_micros=301)) == OVER_PROJECT_BUDGET
        rows.call(conn, second.run_id, estimated_cost_micros=300)  # samen precies 1.000
        assert project_costs(conn, project) == 1_000
        assert refusal(lambda: rows.call(conn, second.run_id, role="editor", estimated_cost_micros=1)) == (
            OVER_PROJECT_BUDGET
        )
        # Het budget van deze productie zelf (2.000) zou het nog toelaten.
        job_costs = conn.execute(
            "SELECT SUM(counted_cost_micros) FROM provider_call_costs WHERE job_id = ?", (second.job_id,)
        ).fetchone()[0]
        assert job_costs == 300

        # De nieuwste versie van het budget telt, ook als die lager is.
        rows.project_budget(conn, project, budget_micros=2_000)
        rows.call(conn, second.run_id, role="editor", estimated_cost_micros=1)
        rows.project_budget(conn, project, budget_micros=500)
        assert refusal(lambda: rows.call(conn, second.run_id, role="critic", estimated_cost_micros=0)) == (
            OVER_PROJECT_BUDGET
        )
        assert project_costs(conn, project) == 1_001


INSIDE_RUN = {
    "provider_calls": "provider_calls: een aanroep kan alleen binnen een lopende uitvoering van een stap",
    "artifacts": "artifacts: een document van een stap kan alleen binnen een lopende uitvoering",
    "qa_results": "qa_results: een uitkomst kan alleen binnen een lopende uitvoering van een stap",
}


def _writes(conn: sqlite3.Connection, a: SimpleNamespace, run_id: int) -> dict[str, Callable[[], object]]:
    """Wat een stap binnen een uitvoering vastlegt: een aanroep, een document en een uitkomst van een controle."""
    return {
        "provider_calls": lambda: rows.call(conn, run_id, role="schrijver-2"),
        "artifacts": lambda: rows.artifact(conn, a.project, "story_brief", step_run_id=run_id),
        "qa_results": lambda: rows.qa_result(conn, run_id),
    }


def test_writes_only_inside_running_run(world: SimpleNamespace) -> None:
    """Aanroepen, documenten van een stap en uitkomsten van controles alleen binnen een lopende uitvoering."""
    a = world.a
    with probing(world.backend) as conn:
        # Binnen de lopende uitvoering lukt het.
        for act in _writes(conn, a, a.run).values():
            with undone(conn):
                act()
        # Bij een afgeronde uitvoering, welke afloop ook, niet.
        closed_statuses = sorted(set(taxonomy.STEP_RUN_STATUSES) - {"running"})
        assert closed_statuses == ["blocked", "failed", "interrupted", "succeeded", "waiting_input"]
        for status in closed_statuses:
            with undone(conn):
                closed = rows.run(conn, a.step, status=status)
                for table, act in _writes(conn, a, closed).items():
                    assert refusal(act) == INSIDE_RUN[table], (status, table)
        # Een runner die zijn reservering kwijt is: het herstel zet zijn uitvoering op 'interrupted' en
        # daarna legt hij niets meer vast.
        conn.execute(
            "UPDATE step_runs SET status = 'interrupted', finished_at = ?, error_kind = 'lease_lost' WHERE id = ?",
            (utc_now(), a.run),
        )
        for table, act in _writes(conn, a, a.run).items():
            assert refusal(act) == INSIDE_RUN[table], table
        # Een besluit van een mens hoort bij geen uitvoering en kan dus nog steeds.
        rows.artifact(conn, a.project, "human_decision", job_id=a.job, content={"decision_kind": "retry"})


def test_a_locked_project_keeps_only_the_production_history_open(world: SimpleNamespace) -> None:
    """Deel 9: bij een afgerond project liggen documenten en referenties vast; de rest van de productie niet."""
    a = world.a
    with probing(world.backend) as conn:
        complete_project(conn, a.project)
        assert refusal(lambda: rows.artifact(conn, a.project, "story_brief", step_run_id=a.run)) == LOCKED_DOCUMENT
        assert refusal(lambda: rows.project_reference(conn, a.project, "PROEF-2", "character", a.ref_image)) == (
            LOCKED_REFERENCE
        )
        # Wat bewust niet op slot gaat (zoals beoordelingen en exports in 0004): de productie zelf, het
        # kasboek, de uitkomsten van controles, de oordelen van een mens en de verbeterkandidaten.
        rows.call(conn, a.run, role="schrijver-2")
        rows.qa_result(conn, a.run)
        rows.qa_label(conn, a.project, "missed", scene_id=a.scene)
        rows.book_review(conn, a.project, "approved", a.fingerprint)
        rows.improvement(conn, a.project)
        rows.brand_master(conn, "PROEF-NA-AFRONDEN", "style_master", **world.masters.file)
        conn.execute("UPDATE step_runs SET status = 'succeeded', finished_at = ? WHERE id = ?", (utc_now(), a.run))


# ----------------------------------------------------------------------------
# De database blijft heel
# ----------------------------------------------------------------------------


def assert_whole(backend: Backend) -> None:
    assert backend.check_integrity() == []
    assert backend.db.schema_problems() == []
    with closing(backend.db.connect()) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_integrity_and_foreign_keys(tmp_path: Path, world: SimpleNamespace) -> None:
    """Een nieuwe database en een gevulde database: heel, verwijzingen kloppen, ``check_integrity`` is leeg."""
    fresh = Backend(tmp_path / "nieuw")
    assert fresh.db.schema_version() == len(db_module.load_migrations()) >= 6
    assert_whole(fresh)
    with closing(fresh.db.connect()) as conn:
        assert {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in PRODUCTION_TABLES} == (
            dict.fromkeys(PRODUCTION_TABLES, 0)
        )
        watermarks = dict(conn.execute("SELECT table_name, max_id FROM id_watermarks").fetchall())
        assert {table: watermarks[table] for table in PRODUCTION_TABLES} == dict.fromkeys(PRODUCTION_TABLES, 0)
        assert conn.execute("SELECT COUNT(*) FROM provider_call_costs").fetchone()[0] == 0

    assert_whole(world.backend)
    with closing(world.backend.db.connect()) as conn:
        counts = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in PRODUCTION_TABLES}
    assert all(counts.values()), counts  # de controles hierboven liepen ook over rijen in elke nieuwe tabel


def test_migrations_before_0006_are_unchanged() -> None:
    """Een toegepaste migratie wordt nooit aangepast; 0006 is de eerstvolgende in de rij."""
    migrations = db_module.load_migrations()
    texts = {migration.name: migration.sql.replace("\r\n", "\n") for migration in migrations[:5]}
    assert {name: sha256_text(text) for name, text in texts.items()} == EARLIER_MIGRATIONS
    assert migrations[5].name == MIGRATION_NAME
    assert len(triggers_of_0006()) == 105


def dump(conn: sqlite3.Connection) -> dict[str, list[tuple]]:
    names = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    return {name: [tuple(row) for row in conn.execute(f"SELECT rowid, * FROM {name} ORDER BY rowid")] for name in names}


def test_migration_0006_applies_to_a_database_of_round_1(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Een database van ronde 1 (schema 5) met een geëxporteerd boek: 0006 voegt alleen toe en het boek blijft."""
    migrations = db_module.load_migrations()
    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations[:5])
    old = Backend(data_dir)
    assert old.db.schema_version() == 5
    project = old.projects.create("Mila en de verdwenen ster", "Fictief testproject")
    make_book(old, project, ("spread", "page"))
    chosen = old.images.list(project.id, kind="generated", status="selected")[0]
    old.reviews.add_issue(chosen.id, "character", "low", "Het haar is iets te kort.")
    first = core_export(old, project.id)
    assert old.check_integrity() == []
    with closing(sqlite3.connect(old.db.path)) as conn:
        before = dump(conn)

    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations)
    new = Backend(data_dir)
    assert new.db.schema_version() == len(migrations)
    assert (data_dir / "kinderboek.voor-migratie-0006.db").is_file()  # de kopie van vóór de migratie
    assert_whole(new)
    with closing(sqlite3.connect(new.db.path)) as conn:
        after = dump(conn)
    assert [row[1] for row in after.pop("schema_migrations")] == list(range(1, len(migrations) + 1))
    before.pop("schema_migrations")
    # Nieuw: veertien lege tabellen met elk een regel in de hulptabel van de bewaking.
    assert {table: after.pop(table) for table in PRODUCTION_TABLES} == dict.fromkeys(PRODUCTION_TABLES, [])
    watermarks_before, watermarks_after = before.pop("id_watermarks"), after.pop("id_watermarks")
    assert watermarks_after[: len(watermarks_before)] == watermarks_before
    added = watermarks_after[len(watermarks_before) :]
    assert [row[1:] for row in added] == [(table, 0) for table in PRODUCTION_TABLES]
    # Elke fout krijgt achteraan het nummer van de controle die haar vond: leeg, want een mens vond haar.
    issues = after.pop("issues")
    assert [row[-1] for row in issues] == [""] and [row[:-1] for row in issues] == before.pop("issues")
    assert after == before  # verder is geen rij gewijzigd of verdwenen

    # Het oude boek blijft leesbaar, en een nieuw drukklaar boek gaat door de poort zoals vóór 0006.
    exported = new.books.get_export(first.id)
    assert new.books.read_export(exported, "interior").startswith(b"%PDF-")
    second = core_export(new, project.id)
    assert (second.kind, second.id > first.id) == ("final", True)
    assert new.check_integrity() == []


# ----------------------------------------------------------------------------
# Bewijslabels en canoniek JSON
# ----------------------------------------------------------------------------


def test_evidence_labels() -> None:
    """Het label volgt uit de basis (ontwerp §0.3); ``is_mock`` staat er los naast."""
    assert taxonomy.EVIDENCE_LABELS == {
        "proven": "Aantoonbaar werkend",
        "simulated": "Gesimuleerd",
        "unproven_quality": "Productkwaliteit onbewezen",
    }
    expected = {
        "deterministic": "proven",
        "human": "proven",
        "simulated": "simulated",
        "model_judgement": "unproven_quality",
    }
    assert set(expected) == set(taxonomy.EVIDENCE_BASES)
    for basis, label in expected.items():
        for is_mock in (False, True):
            assert taxonomy.evidence_label(is_mock, basis) == label
        assert label in taxonomy.EVIDENCE_LABELS
    assert taxonomy.evidence_note("human") == "Menselijk besluit (zegt niets over kwaliteit)"
    assert [taxonomy.evidence_note(basis) for basis in ("deterministic", "simulated", "model_judgement")] == [""] * 3
    with pytest.raises(ValidationError, match=r"^Onbekende basis van een uitkomst: 'gevoel'\.$"):
        taxonomy.evidence_label(False, "gevoel")


def test_canonical_json_and_hashes() -> None:
    """Ontwerp §4.1: gesorteerde sleutels, geen spaties, UTF-8 zoals het is, geen NaN."""
    value = {"b": [1, 2.5, None, True], "a": {"é": "één", "z": ""}}
    assert canonical_json(value) == '{"a":{"z":"","é":"één"},"b":[1,2.5,null,true]}'
    assert canonical_json({"x": 1, "y": 2}) == canonical_json({"y": 2, "x": 1})
    with pytest.raises(ValueError):
        canonical_json({"x": float("nan")})
    assert sha256_bytes(b"") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    assert sha256_text("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert sha256_text("één") == sha256_bytes("één".encode())
    assert sha256_json(value) == sha256_text(canonical_json(value))
    assert len(sha256_json([])) == 64 and sha256_json([]) == sha256_json([]).lower()
