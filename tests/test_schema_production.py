"""Proef van het schema van de productie-engine (migratie 0006 en 0007; ontwerp §16, bijlage A en §17.5).

Wat deze tests bewijzen, op een database met de echte migraties en fictieve gegevens:

1. **Elke trigger van 0006 en 0007 weigert met zijn eigen melding** (0006: 115 triggers, samen 206
   meldingen; 0007: 17 triggers, samen 23 meldingen). Per
   melding een proef: eerst een geldige uitgangssituatie, dan één opdracht die precies die regel
   overtreedt. Daarna gaat de trigger binnen de proef weg en volgt dezelfde opdracht nog eens: dan komt
   die melding niet meer. Zo is zeker dat juist deze trigger weigerde. Elke regel van deel 7 die het doel
   van een verwijzing opzoekt, weigert ook een verwijzing naar iets dat niet bestaat (op een kale
   verbinding, ``foreign_keys`` uit).
2. **De CHECK-regels** van de nieuwe tabellen weigeren wat ze moeten weigeren.
3. **De sleutels in de database zijn die van ``core/taxonomy.py``**: elke CHECK-lijst, elke tabel met
   statusovergangen en de begintoestand per tabel, gelezen uit het schema zoals SQLite het bewaart.
   Daarnaast lukt elke toegestane statusovergang en weigert elke andere, en begint een nieuwe rij altijd
   in de begintoestand: een latere status bereikt een rij alleen langs de overgangen.
4. **Geschiedenis** (geen DELETE, geen REPLACE, een id dat stijgt), **het budget van het project**
   (opgeteld over producties) en **schrijven alleen binnen een lopende uitvoering**.
   **Wat een trigger ziet, is wat er wordt geschreven**: NULL in een kolom met een standaardwaarde (die
   SQLite bij INSERT OR REPLACE en UPDATE OR REPLACE pas ná de triggers door die standaardwaarde vervangt)
   wordt in een nieuwe rij, in de status van een tabel met statusovergangen en bij drie regels van ronde 1
   (deel 10) geweigerd, zodat een rij zo niet alsnog wordt vervangen en geen regel wordt overgeslagen. Elke
   andere kolom met een standaardwaarde leest geen trigger vóór het schrijven, of NULL laat daar niets door
   wat de standaardwaarde zelf niet doorlaat (in alle tabellen, ook die van ronde 1).
5. **De database blijft heel**: ``integrity_check``, ``foreign_key_check`` en ``Backend.check_integrity``,
   op een nieuwe database, op een gevulde database en na de migratie van een database van ronde 1 en van ronde 4.

De rijen komen uit ``schema_rows`` (gewone SQL; de services van de productie-engine komen pas in ronde
4). Alle proeven draaien in één transactie die aan het eind wordt teruggedraaid, op een verbinding met de
instellingen van de applicatie (``foreign_keys`` en ``recursive_triggers`` aan); de geschiedenis wordt ook
op een kale verbinding beproefd. Alle gegevens zijn fictief.
"""

from __future__ import annotations

import doctest
import enum
import json
import re
import sqlite3
import sys
from collections import OrderedDict, namedtuple
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest
import schema_rows as rows
from engine_helpers import confirm_spec, core_export, make_book
from helpers import png_bytes

from kinderboek.core import Backend, ValidationError, canonical, taxonomy
from kinderboek.core import db as db_module
from kinderboek.core.canonical import canonical_json, sha256_bytes, sha256_json, sha256_text
from kinderboek.core.db import utc_now
from kinderboek.core.filestore import prepare_image


MIGRATION_NAME = "0006_production_engine.sql"
#: De kamerplaten, het gezinsportret en de projectgrens van een V2-opmaak (ontwerp §17.5).
ROOM_PLATES_MIGRATION = "0007_room_plates.sql"

#: De veertien tabellen van de productie-engine (0006) en de kamerplaten (0007); ze hebben allemaal geschiedenis.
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
    "room_plates",
)

#: De migraties van vóór de kamerplaten liggen vast: sha256 van de tekst (regeleinden als "\n"). 0001-0005 zijn
#: gelijk aan de basis van ronde 3 (0f080d3), 0006 aan de basis van ronde 5a (6acd0ba).
EARLIER_MIGRATIONS = {
    "0001_initial.sql": "253990dae3c67637d768148e8c7133ae4a0be27cd4013239d57df4d90dac53b4",
    "0002_book_layout.sql": "072fd5d68f06db564871577830e23bdfaf80e5442c3f5712a57d7a65e8645582",
    "0003_integrity_guards.sql": "2df188a2f53060e6a76c8ff5d94accb1c59297a3b9b22d8fa23b9fa3bd50e518",
    "0004_status_rules.sql": "c32c22b3a12f80e6de4d9f75463fe73dd1411de53a094d2793967090d47e21fc",
    "0005_export_attempts.sql": "d3c2eb4476e88d76a5a50ffe1a60034e80414498ae140b7b8efb4b862ba832d8",
    "0006_production_engine.sql": "59bdd9164f87752937b25bf172329f42118184f4585113a183b78a64105513a2",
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
    "room_plates": "een bestaande kamerplaat",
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
    "room_plates": "verwijderen is niet toegestaan, trek de kamerplaat in",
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
    "room_plates",
)

_RAISE_RE = re.compile(r"RAISE\(ABORT, '([^']*)'\)")

#: De melding (na "<tabel>: ") waarmee ``<tabel>_no_replace`` NULL weigert in een kolom met NOT NULL en een
#: standaardwaarde (migratie 0006, deel 3; bevinding N1 van de controle van de herstelronde van S0).
NULL_IN_A_DEFAULT = "een kolom met een standaardwaarde kan niet NULL zijn; laat de kolom weg of geef een waarde"
#: Hetzelfde voor de soort en de versie van een export, in ``book_exports_kind_rules`` (deel 8).
EXPORT_NULL = (
    "book_exports: de soort en de versie van het boek kunnen niet NULL zijn; laat de kolom weg of geef een waarde"
)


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


def build_world(backend: Backend, *, with_plates: bool = True) -> SimpleNamespace:
    """Project A (vol), project B (het andere project), project C (leeg), drie merkmasters en drie kamerplaten.

    Zonder ``with_plates``: dezelfde wereld in een database van vóór migratie 0007, zonder kamerplaten."""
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
        plates = _room_plates(backend, conn) if with_plates else None
    return SimpleNamespace(backend=backend, a=a, b=b, c=c, masters=masters, plates=plates)


def _room_plates(backend: Backend, conn: sqlite3.Connection) -> SimpleNamespace:
    """Twee versies van de hele kamer (de eerste vrijgegeven) en een ingetrokken kijkhoek bij avondlicht.

    Eén bestand is nooit twee kamerplaten en nooit ook een merkmaster (0007): elke kijkhoek een eigen bestand."""
    room_file, view_file = (_room_file(backend, color) for color in ("#88aa77", "#c8d8c0"))
    return SimpleNamespace(
        file=room_file,
        view_file=view_file,
        released=rows.room_plate(conn, "living_room", "whole", status="released", **room_file),
        imported=rows.room_plate(conn, "living_room", "whole", **room_file),
        retired=rows.room_plate(conn, "living_room", "sofa_front", "evening", status="retired", **view_file),
    )


def _room_file(backend: Backend, color: str) -> dict[str, object]:
    """Een proefkamer van 2 op 1 in de bestandsopslag: de kolommen die bij het bestand horen."""
    stored = backend.files.put_image(prepare_image(png_bytes(color, (96, 48))))
    return {
        "sha256": stored.sha256,
        "file_ext": stored.ext,
        "mime_type": stored.mime_type,
        "byte_size": stored.byte_size,
        "width": stored.width,
        "height": stored.height,
    }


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


def triggers_of(migration_name: str) -> list[str]:
    """De namen van de triggers die een migratie aanmaakt (ook een trigger die zij opnieuw aanmaakt)."""
    (migration,) = [migration for migration in db_module.load_migrations() if migration.name == migration_name]
    return re.findall(r"^CREATE TRIGGER (\w+)", migration.sql, flags=re.MULTILINE)


def triggers_under_test() -> list[str]:
    """De triggers van 0006 en 0007, elk één keer (beide maken ``id_watermarks_no_insert`` opnieuw aan)."""
    return list(dict.fromkeys([*triggers_of(MIGRATION_NAME), *triggers_of(ROOM_PLATES_MIGRATION)]))


def trigger_messages(conn: sqlite3.Connection) -> set[tuple[str, str]]:
    """Elke (trigger, melding) van migratie 0006 en 0007, gelezen uit de triggers zoals SQLite ze bewaart."""
    return {
        (name, message)
        for name in triggers_under_test()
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

def free_running_step(c: sqlite3.Connection, w: SimpleNamespace) -> int:
    """Een nieuwe lopende stap in de lopende productie van A, nog zonder uitvoering (een eigen referentie)."""
    scope = f"ref:VRIJ-{rows.next_number(c, 'production_steps', 'id')}"
    return rows.step(c, w.a.job, "references", scope=scope, status="running")


#: Een nieuwe rij die elke regel van 0006 en 0007 doorlaat. Extra kolommen (zoals ``id``) gaan mee.
#: Een nieuwe productie begint in de wachtrij (migratie 0006); A heeft al een lopende, dus komt hij in C.
#: Een nieuwe uitvoering begint als 'running' bij een stap zonder lopende uitvoering: een eigen, nieuwe stap.
FRESH: dict[str, Callable[..., int]] = {
    "intake_submissions": lambda c, w, **k: rows.submission(c, w.a.project, external_id=w.a.external_id, **k),
    "production_jobs": lambda c, w, **k: rows.job(
        c, w.c.project, _submission_of(c, w.c.project), status="cancelled", **k
    ),
    "production_job_configs": lambda c, w, **k: rows.job_config(c, w.a.job, **k),
    "project_budgets": lambda c, w, **k: rows.project_budget(c, w.a.project, **k),
    "production_steps": lambda c, w, **k: rows.step(
        c, w.a.job, "references", scope=f"ref:PROEF-{rows.next_number(c, 'production_steps', 'id')}", **k
    ),
    "step_runs": lambda c, w, **k: rows.run(c, free_running_step(c, w), status="interrupted", **k),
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
    "room_plates": lambda c, w, **k: rows.room_plate(c, "kitchen", "table", **k),
}

#: Per tabel een kolom met een standaardwaarde die de bouwer van ``FRESH`` in de eerste INSERT zet (bij een
#: stap: de stand van een nieuwe stap, die in één INSERT gaat). NULL daarin weigert ``<tabel>_no_replace``.
NULL_PROBE_COLUMN = {
    "intake_submissions": "received_by",
    "production_jobs": "created_by",
    "production_job_configs": "change_note",
    "project_budgets": "note",
    "production_steps": "outputs",
    "step_runs": "inputs",
    "provider_calls": "endpoint",
    "artifacts": "sources",
    "qa_results": "expected",
    "qa_labels": "rule_id",
    "book_reviews": "note",
    "brand_masters": "rights_note",
    "project_references": "created_by",
    "improvement_candidates": "target_ref",
    "room_plates": "rights_note",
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
    "room_plates": lambda w: w.plates.released,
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


def _null_in_a_column_with_a_default(table: str):
    # Een gewone INSERT: de trigger gaat vóór de NOT NULL-regel van SQLite. Zonder de trigger komt dus
    # "NOT NULL constraint failed", en bij INSERT OR REPLACE de standaardwaarde (zie
    # test_null_in_a_column_with_a_default_is_refused).
    return lambda c, w: lambda: FRESH[table](c, w, **{NULL_PROBE_COLUMN[table]: None})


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
        Probe(f"{_table}_no_replace", f"{_table}: {NULL_IN_A_DEFAULT}", _null_in_a_column_with_a_default(_table)),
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
    # Een kale INSERT van een vrijgegeven versie (de weg van deel 3). Langs de overgangen zou de
    # vrijgave een UPDATE zijn, en dan weigert brand_masters_one_released_on_update (zie hieronder).
    return lambda: rows.brand_master(c, "PROEF-STIJL", "style_master", status="released", direct=True, **w.masters.file)


@probe(
    "project_references_no_replace",
    "project_references: deze versie bestaat al; een bestaande referentie kan niet worden vervangen",
)
def same_reference_version_again(c, w):
    return lambda: rows.project_reference(c, w.a.project, "CHILD-MAIN", "character", w.a.ref_image, version_no=1)


# --- deel 3: de begintoestand (bevindingen F1 en F2 van de controle van S0) -------------------------
# Een kale INSERT in een latere toestand, die verder elke regel doorstaat. Vóór de herstelronde nam de
# database zo'n rij aan: een stap die al liep in een geannuleerde productie (F1), een productie die meteen
# was afgerond (F2). Zie ook test_every_new_row_starts_in_the_initial_state.


@probe(
    "production_jobs_initial_status",
    "production_jobs: een nieuwe productie begint altijd in de wachtrij; elke volgende status loopt via een"
    " toegestane overgang",
)
def production_that_is_finished_from_the_start(c, w):
    return lambda: rows.job(c, w.c.project, _submission_of(c, w.c.project), status="completed", direct=True)


@probe(
    "production_steps_initial_status",
    "production_steps: een nieuwe stap begint altijd als nog niet begonnen; starten kan alleen binnen een lopende"
    " productie",
)
def step_that_runs_in_a_cancelled_production(c, w):
    return lambda: rows.step(c, w.a.old_job, "story_brief", status="running", direct=True)


@probe(
    "step_runs_initial_status",
    "step_runs: een nieuwe uitvoering begint altijd als bezig; afronden is een aparte wijziging",
)
def run_that_is_finished_from_the_start(c, w):
    step = free_running_step(c, w)
    return lambda: rows.run(c, step, status="succeeded", direct=True)


@probe(
    "provider_calls_initial_status",
    "provider_calls: een aanroep wordt vastgelegd vóór het versturen, als verstuurd; afronden is een aparte"
    " wijziging",
)
def call_booked_after_the_fact(c, w):
    return lambda: rows.call(c, w.a.run, role="achteraf", status="succeeded", direct=True)


@probe(
    "brand_masters_initial_status",
    "brand_masters: een nieuwe master begint altijd als geïmporteerd; vrijgeven of intrekken is een aparte"
    " wijziging",
)
def master_released_on_import(c, w):
    return lambda: rows.brand_master(
        c, "PROEF-METEEN-VRIJ", "style_master", status="released", direct=True, **w.masters.file
    )


@probe(
    "project_references_initial_status",
    "project_references: een nieuwe referentie begint altijd als kandidaat; een besluit is een aparte wijziging",
)
def reference_approved_on_arrival(c, w):
    return lambda: rows.project_reference(
        c, w.a.project, "PROEF-METEEN", "character", w.a.ref_image, status="approved", direct=True
    )


@probe(
    "improvement_candidates_initial_status",
    "improvement_candidates: een nieuwe verbeterkandidaat begint altijd als voorgesteld; een besluit is een"
    " aparte wijziging",
)
def improvement_released_on_arrival(c, w):
    return lambda: rows.improvement(c, w.a.project, status="released", direct=True)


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
        (rows.TESTER, utc_now(), canonical_json(rows.TEST_EVIDENCE), w.a.improvement),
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


def awaiting_job(c: sqlite3.Connection, w: SimpleNamespace, *decisions: str) -> int:
    """Een productie in C die wacht op beoordeling, zoals de keten hem daar brengt (migratie 0006: een nieuwe
    productie begint in de wachtrij): lopend, dan een review-PDF van deze productie en de gegeven
    beoordelingen (in deze volgorde), dan de overgang naar "wacht op beoordeling"."""
    job = running_job(c, w.c.project)
    side = SimpleNamespace(**{**vars(w.a), "project": w.c.project})
    version = sha256_text("het boek van project C")
    export(c, side, "review", version)
    for decision in decisions:
        rows.book_review(c, w.c.project, decision, version)
    rows.advance(c, "production_jobs", job, "awaiting_human_review")
    return job


@probe(
    "production_jobs_status_requirements",
    "production_jobs: goedgekeurd kan alleen als de laatste beoordeling van het boek een goedkeuring is",
)
def approved_without_an_approval(c, w):
    job = awaiting_job(c, w)
    return lambda: set_job_status(c, job, "approved")


@probe(
    "production_jobs_status_requirements",
    "production_jobs: goedgekeurd kan alleen als de laatste beoordeling van het boek een goedkeuring is",
)
def approved_after_the_approval_was_overtaken(c, w):
    # Project C: eerst goedgekeurd, daarna vraagt een nieuwere beoordeling om wijzigingen. De laatste
    # beoordeling telt, niet of er ooit een goedkeuring was.
    job = awaiting_job(c, w, "approved", "changes_requested")
    return lambda: set_job_status(c, job, "approved")


@probe(
    "production_jobs_status_requirements",
    "production_jobs: herzien kan alleen als de laatste beoordeling van het boek om wijzigingen vraagt",
)
def revision_without_a_request(c, w):
    job = awaiting_job(c, w)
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


@probe("book_exports_kind_rules", EXPORT_NULL)
def review_pdf_with_a_version_of_null(c, w):
    return lambda: export(c, w.a, "review", None)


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


# --- deel 10: ronde 1, geen NULL waar een regel van 0004 of 0005 kijkt (bevinding N3) ----------------

PROJECT_STATUS_NULL = "projects: een status kan niet NULL zijn; deze statusovergang is niet toegestaan"
PROMPT_STATUS_NULL = "prompt_versions: een status kan niet NULL zijn; deze statusovergang is niet toegestaan"
SPEC_NULL = (
    "print_spec_versions: de bevestiging en de naam van wie bevestigde kunnen niet NULL zijn; laat de kolom weg"
    " of geef een waarde"
)


def prompt_version(conn: sqlite3.Connection, project_id: int, status: str) -> int:
    """Een nieuwe prompt met versie 1 in ``status``, langs de overgangen van migratie 0004."""
    now = utc_now()
    prompt = rows.insert(conn, "prompts", {"project_id": project_id, "name": "Fictieve prompt", "created_at": now})
    version = rows.insert(
        conn,
        "prompt_versions",
        {"prompt_id": prompt, "version_no": 1, "text": "Een fictieve prompttekst", "created_at": now},
    )
    path = {"experimental": [], "approved": ["approved"], "superseded": ["approved", "superseded"]}
    for step in path.get(status, [status]):
        conn.execute("UPDATE prompt_versions SET status = ? WHERE id = ?", (step, version))
    return version


def print_spec(**columns: object) -> dict[str, object]:
    """De waarden van versie 1 van fictieve, door een mens bevestigde maten van een fictief product."""
    values: dict[str, object] = {
        "product_id": "PROEF-PRODUCT",
        "version_no": 1,
        "data": "{}",
        "is_confirmed": 1,
        "source_note": "fictieve proef",
        "created_by": rows.TESTER,
        "created_at": utc_now(),
    }
    return {**values, **columns}


@probe("projects_status_not_null", PROJECT_STATUS_NULL)
def completed_project_back_to_draft_through_null(c, w):
    complete_project(c, w.c.project)
    return lambda: c.execute("UPDATE OR REPLACE projects SET status = NULL WHERE id = ?", (w.c.project,))


@probe("prompt_versions_status_not_null", PROMPT_STATUS_NULL)
def approved_prompt_back_to_experimental_through_null(c, w):
    version = prompt_version(c, w.c.project, "approved")
    return lambda: c.execute("UPDATE OR REPLACE prompt_versions SET status = NULL WHERE id = ?", (version,))


@probe("print_spec_versions_no_null", SPEC_NULL)
def confirmed_print_spec_without_a_name_through_null(c, w):
    return lambda: write_row(c, "INSERT OR REPLACE", "print_spec_versions", print_spec(created_by=None))


# --- migratie 0007: de kamerplaten -----------------------------------------------------------------


@probe(
    "room_plates_no_replace",
    "room_plates: deze versie bestaat al; een bestaande kamerplaat kan niet worden vervangen",
)
def same_plate_version_again(c, w):
    return lambda: rows.room_plate(c, "living_room", "whole", version_no=1, **w.plates.file)


@probe("room_plates_no_replace", "room_plates: deze kamerplaat heeft al een vrijgegeven versie")
def second_released_version_of_a_plate(c, w):
    # Een kale INSERT van een vrijgegeven versie, zoals second_released_version_of_a_master hierboven.
    return lambda: rows.room_plate(c, "living_room", "whole", status="released", direct=True, **w.plates.file)


@probe(
    "room_plates_initial_status",
    "room_plates: een nieuwe kamerplaat begint altijd als geïmporteerd; vrijgeven of intrekken is een aparte"
    " wijziging",
)
def plate_released_on_import(c, w):
    return lambda: rows.room_plate(c, "kitchen", "counter", status="released", direct=True)


@probe("room_plates_one_released_on_update", "room_plates: deze kamerplaat heeft al een vrijgegeven versie")
def release_a_second_plate_version_later(c, w):
    return lambda: c.execute(
        "UPDATE room_plates SET status = 'released', released_by = ?, released_at = ? WHERE id = ?",
        (rows.TESTER, utc_now(), w.plates.imported),
    )


@probe(
    "room_plates_file_immutable",
    "room_plates: het bestand, de kamer en de herkomst van een kamerplaat liggen vast",
)
def move_a_plate_to_another_view(c, w):
    return lambda: c.execute("UPDATE room_plates SET view = 'rug_close' WHERE id = ?", (w.plates.released,))


@probe("room_plates_status_transition", "room_plates: deze statusovergang is niet toegestaan")
def retired_plate_back_to_imported(c, w):
    return lambda: c.execute("UPDATE room_plates SET status = 'imported' WHERE id = ?", (w.plates.retired,))


@probe("room_plates_key_fixed", "room_plates: deze sleutel hoort al bij een andere kamer, kijkhoek of stand")
def another_view_under_the_same_key(c, w):
    # living + room_whole geeft dezelfde sleutel als living_room + whole: LIVING-ROOM-WHOLE-DAY.
    return lambda: rows.room_plate(c, "living", "room_whole", **w.plates.file)


@probe(
    "room_plates_one_key_per_file",
    "room_plates: dit bestand is al een andere kamerplaat; één beeld kan geen twee kamerplaten zijn",
)
def one_file_as_two_plates(c, w):
    return lambda: rows.room_plate(c, "living_room", "rug_close", **w.plates.file)


@probe(
    "room_plates_not_a_master",
    "room_plates: dit bestand is al een merkmaster; één beeld kan niet allebei zijn",
)
def brand_master_as_a_plate(c, w):
    return lambda: rows.room_plate(c, "living_room", "rug_close", **w.masters.file)


@probe(
    "brand_masters_not_a_room_plate",
    "brand_masters: dit bestand is al een kamerplaat; één beeld kan niet allebei zijn",
)
def plate_as_a_brand_master(c, w):
    return lambda: rows.brand_master(c, "PROEF-NIEUW", "style_master", **w.plates.file)


# --- migratie 0007: het gezinsportret en de opmaak van een V2-boek ---------------------------------


@probe(
    "project_references_family_portrait_role",
    "project_references: het gezinsportret heeft altijd de rol character (personage)",
)
def family_portrait_as_an_object(c, w):
    return lambda: rows.project_reference(c, w.a.project, "FAMILY-PORTRAIT", "object", w.a.ref_image)


@probe(
    "project_references_family_portrait_not_provisional",
    "project_references: het gezinsportret wordt nooit voorlopig; een mens keurt het goed of af",
)
def family_portrait_accepted_for_now(c, w):
    portrait = rows.project_reference(c, w.a.project, "FAMILY-PORTRAIT", "character", w.a.ref_image)
    return lambda: rows.advance(c, "project_references", portrait, "provisional")


@probe(
    "project_references_family_portrait_human_decides",
    "project_references: over het gezinsportret beslist alleen een mens, nooit de engine",
)
def family_portrait_rejected_by_the_engine(c, w):
    portrait = rows.project_reference(c, w.a.project, "FAMILY-PORTRAIT", "character", w.a.ref_image)
    return lambda: rows.advance(c, "project_references", portrait, "rejected", decided_by=rows.RUNNER)


def layout(c: sqlite3.Connection, project_id: int, data: object) -> int:
    """Een nieuwe opmaakversie met gewone SQL; ``data`` is een JSON-waarde of kant-en-klare tekst."""
    return rows.insert(
        c,
        "book_layout_versions",
        {
            "project_id": project_id,
            "version_no": rows.next_number(c, "book_layout_versions", "version_no", project_id=project_id),
            "data": data if isinstance(data, str) else canonical_json(data),
            "created_at": utc_now(),
        },
    )


PORTRAIT_ELSEWHERE = "book_layout_versions: het gezinsportret hoort niet bij het project van deze opmaak"
SEARCH_ELSEWHERE = "book_layout_versions: een scène van Zoek mee hoort niet bij het project van deze opmaak"


@probe("book_layout_versions_same_project_v2", PORTRAIT_ELSEWHERE)
def layout_with_the_family_portrait_of_another_project(c, w):
    return lambda: layout(c, w.a.project, {"portrait": {"image_id": w.b.ref_image, "names": ["Mila"]}})


@probe("book_layout_versions_same_project_v2", SEARCH_ELSEWHERE)
def layout_that_searches_in_a_scene_of_another_project(c, w):
    items = [{"text": "de bal", "scene_id": scene, "x": 0.5, "y": 0.5} for scene in (w.a.scene, w.b.scene)]
    return lambda: layout(c, w.a.project, {"search": {"items": items}})


def test_every_trigger_hit_with_own_message(world: SimpleNamespace) -> None:
    """Elke trigger van 0006 en 0007 weigert met zijn eigen melding, en zonder die trigger komt die melding niet."""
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
    # Bijlage A van het ontwerp telt 105 triggers met 181 meldingen. De herstelronde van S0 (bevindingen F1
    # en F2) voegde de 7 triggers <tabel>_initial_status toe, elk met één eigen melding: 112 en 188. De
    # tweede herstelronde (bevinding N1) gaf de 14 triggers <tabel>_no_replace en book_exports_kind_rules elk
    # één melding erbij, voor NULL in een kolom met een standaardwaarde, en (bevinding N3) deel 10 drie nieuwe
    # triggers met elk één melding, voor NULL bij een regel van ronde 1: 115 triggers en 206 meldingen. Dat het
    # er precies zoveel zijn als sqlite_master bevat, en dat elke melding hieronder is geraakt, blijft gelden.
    of_0006, of_0007 = triggers_of(MIGRATION_NAME), triggers_of(ROOM_PLATES_MIGRATION)
    assert len(of_0006) == len(set(of_0006)) == 115
    # Migratie 0007 (ronde 5a): 11 triggers op room_plates (dezelfde 9 als op brand_masters, met _key_fixed in plaats
    # van _role_fixed, en 2 voor "één beeld heeft één betekenis"), 1 op brand_masters, 3 voor het gezinsportret, 1 op
    # de opmaak van een boek, en id_watermarks_no_insert opnieuw.
    assert len(of_0007) == len(set(of_0007)) == 17
    assert set(of_0006) & set(of_0007) == {"id_watermarks_no_insert"}
    assert {trigger for trigger, _ in expected} == set(triggers_under_test())
    messages_of_0007 = {(trigger, message) for trigger, message in expected if trigger in of_0007}
    assert len(messages_of_0007) == 23
    assert len(expected) == 206 + 23 - 1  # id_watermarks_no_insert staat in allebei
    assert sorted(trigger for trigger, message in expected if "NULL" in message) == sorted(
        [f"{table}_no_replace" for table in PRODUCTION_TABLES]
        + ["book_exports_kind_rules"]
        + [trigger for trigger, _ in ROUND_1_NULL_GUARDS.values()]
    )
    assert sorted(name for name in triggers_under_test() if name.endswith("_initial_status")) == sorted(
        f"{table}_initial_status" for table in taxonomy.INITIAL_STATUSES
    )
    assert sorted(expected - hit) == []  # elke melding van elke trigger is geraakt
    assert sorted(hit - expected) == []  # en geen proef rekent op een melding die niet bestaat
    # Alleen deze melding is met alle triggers erbij niet te bereiken (zie de proef zelf).
    assert [(item.trigger, item.without) for item in PROBES if item.without] == [
        ("artifacts_no_replace", ("artifacts_version_sequence",))
    ]


# ----------------------------------------------------------------------------
# Deel 7: het doel van een verwijzing moet bestaan (bevinding F3 van de controle van S0)
# ----------------------------------------------------------------------------

#: Een id dat in geen van de tabellen van ``LINK_TARGETS`` bestaat.
NOTHING = 987_654

#: De tabellen waar een verwijzing van deel 7 naar wijst.
LINK_TARGETS = (
    "intake_submissions",
    "production_jobs",
    "production_job_configs",
    "production_steps",
    "step_runs",
    "provider_calls",
    "artifacts",
    "qa_results",
    "book_reviews",
    "images",
    "scenes",
    "issues",
    "bible_entities",
)

#: Twee meldingen van deel 7 zoeken geen doel op dat kan ontbreken; zij hebben hun eigen proeven hierboven.
NOT_A_LOOKUP = {
    # Zoekt een nieuwere intakeversie (EXISTS); een inzending die niet bestaat, weigert de eerste melding al.
    ("production_jobs_same_project", "production_jobs: er is een nieuwere intakeversie van deze inzending"),
    # Vergelijkt twee verwijzingen van dezelfde rij: of de uitvoering en de productie bestaan, toetsen de
    # eerste twee meldingen al. Hier telt de COALESCE als de productie leeg is (zie de proef
    # document_of_a_run_without_a_production).
    ("artifacts_same_project", "artifacts: de uitvoering hoort niet bij de productie van dit document"),
}

DANGLING: list[Probe] = []


def dangling(trigger: str, message: str):
    """Een proef: een nieuwe rij die naar ``NOTHING`` wijst, precies waar deze melding het doel opzoekt."""

    def register(build):
        DANGLING.append(Probe(trigger, message, build))
        return build

    return register


@dangling("production_jobs_same_project", "production_jobs: de inzending hoort niet bij het project van deze productie")
def production_for_an_order_that_does_not_exist(c, w):
    return lambda: rows.job(c, w.c.project, NOTHING)


@dangling("production_jobs_same_project", "production_jobs: de vervangen productie hoort niet bij hetzelfde project")
def production_that_replaces_one_that_does_not_exist(c, w):
    submission = _submission_of(c, w.c.project)
    return lambda: rows.job(c, w.c.project, submission, supersedes_job_id=NOTHING)


@dangling("production_steps_same_project", "production_steps: de productie hoort niet bij het project van deze stap")
def step_of_a_production_that_does_not_exist(c, w):
    return lambda: rows.step(c, w.a.job, "story_brief", job_id=NOTHING)


@dangling("production_steps_same_project", "production_steps: de scène hoort niet bij het project van deze stap")
def step_for_a_scene_that_does_not_exist(c, w):
    return lambda: rows.step(c, w.a.job, "scene_art", scope=f"scene:{NOTHING}")


@dangling("production_steps_same_project", "production_steps: de beoordeling hoort niet bij het project van deze stap")
def step_for_a_review_that_does_not_exist(c, w):
    return lambda: rows.step(c, w.a.job, "feedback", scope=f"review:{NOTHING}")


@dangling(
    "step_runs_same_project", "step_runs: de stap hoort niet bij de productie en het project van deze uitvoering"
)
def run_of_a_step_that_does_not_exist(c, w):
    return lambda: rows.run(c, w.a.step, step_id=NOTHING)


@dangling("step_runs_same_project", "step_runs: de instellingen horen niet bij de productie van deze uitvoering")
def run_with_settings_that_do_not_exist(c, w):
    step = free_running_step(c, w)
    return lambda: rows.run(c, step, job_config_id=NOTHING)


@dangling("provider_calls_same_project", "provider_calls: de productie hoort niet bij het project van deze aanroep")
def call_booked_on_a_production_that_does_not_exist(c, w):
    return lambda: rows.call(c, w.a.run, role="verwijzing", job_id=NOTHING)


@dangling("provider_calls_same_project", "provider_calls: de uitvoering hoort niet bij de productie van deze aanroep")
def call_in_a_run_that_does_not_exist(c, w):
    return lambda: rows.call(c, w.a.run, role="verwijzing", step_run_id=NOTHING)


@dangling("provider_calls_same_project", "provider_calls: de instellingen horen niet bij de productie van deze aanroep")
def call_with_settings_that_do_not_exist(c, w):
    return lambda: rows.call(c, w.a.run, role="verwijzing", job_config_id=NOTHING)


@dangling("artifacts_same_project", "artifacts: de uitvoering hoort niet bij het project van dit document")
def document_from_a_run_that_does_not_exist(c, w):
    return lambda: rows.artifact(c, w.a.project, "story_brief", step_run_id=NOTHING, job_id=w.a.job)


@dangling("artifacts_same_project", "artifacts: de productie hoort niet bij het project van dit document")
def decision_about_a_production_that_does_not_exist(c, w):
    return lambda: rows.artifact(c, w.a.project, "human_decision", job_id=NOTHING)


@dangling("artifacts_same_project", "artifacts: de scène hoort niet bij het project van dit document")
def document_about_a_scene_that_does_not_exist(c, w):
    return lambda: rows.artifact(c, w.a.project, "scene_brief", scope=f"scene:{NOTHING}")


@dangling("artifacts_same_project", "artifacts: het beeld hoort niet bij het project van dit document")
def document_about_an_image_that_does_not_exist(c, w):
    return lambda: rows.artifact(c, w.a.project, "image_qa_report", scope=f"image:{NOTHING}")


@dangling("artifacts_same_project", "artifacts: de beoordeling hoort niet bij het project van dit document")
def document_about_a_review_that_does_not_exist(c, w):
    return lambda: rows.artifact(c, w.a.project, "feedback_analysis", scope=f"review:{NOTHING}")


@dangling("qa_results_same_project", "qa_results: de uitvoering hoort niet bij het project van deze uitkomst")
def outcome_from_a_run_that_does_not_exist(c, w):
    return lambda: rows.qa_result(c, w.a.run, step_run_id=NOTHING)


@dangling("qa_results_same_project", "qa_results: de aanroep hoort niet bij het project van deze uitkomst")
def outcome_of_a_call_that_does_not_exist(c, w):
    return lambda: rows.qa_result(c, w.a.run, provider_call_id=NOTHING)


@dangling("qa_results_same_project", "qa_results: het beeld hoort niet bij het project van deze uitkomst")
def outcome_about_an_image_that_does_not_exist(c, w):
    return lambda: rows.qa_result(c, w.a.run, target_type="image", image_id=NOTHING)


@dangling("qa_results_same_project", "qa_results: de scène hoort niet bij het project van deze uitkomst")
def outcome_about_a_scene_that_does_not_exist(c, w):
    return lambda: rows.qa_result(c, w.a.run, target_type="scene", scene_id=NOTHING)


@dangling("qa_results_same_project", "qa_results: het document hoort niet bij het project van deze uitkomst")
def outcome_about_a_document_that_does_not_exist(c, w):
    return lambda: rows.qa_result(c, w.a.run, artifact_id=NOTHING)


@dangling("qa_results_same_project", "qa_results: de fout hoort niet bij het beeld van deze uitkomst")
def outcome_with_an_issue_that_does_not_exist(c, w):
    return lambda: rows.qa_result(
        c, w.a.run, target_type="image", image_id=w.a.image, outcome="finding", issue_id=NOTHING
    )


@dangling("qa_labels_same_project", "qa_labels: de uitkomst hoort niet bij het project van dit oordeel")
def label_for_an_outcome_that_does_not_exist(c, w):
    return lambda: rows.qa_label(c, w.a.project, "confirmed", qa_result_id=NOTHING)


@dangling("qa_labels_same_project", "qa_labels: het beeld hoort niet bij het project van dit oordeel")
def label_about_an_image_that_does_not_exist(c, w):
    return lambda: rows.qa_label(c, w.a.project, "missed", image_id=NOTHING)


@dangling("qa_labels_same_project", "qa_labels: de scène hoort niet bij het project van dit oordeel")
def label_about_a_scene_that_does_not_exist(c, w):
    return lambda: rows.qa_label(c, w.a.project, "missed", scene_id=NOTHING)


@dangling("qa_labels_same_project", "qa_labels: de fout hoort niet bij het project van dit oordeel")
def label_about_an_issue_that_does_not_exist(c, w):
    return lambda: rows.qa_label(c, w.a.project, "missed", issue_id=NOTHING)


@dangling("book_reviews_same_project", "book_reviews: de productie hoort niet bij het project van deze beoordeling")
def review_that_names_a_production_that_does_not_exist(c, w):
    return lambda: rows.book_review(c, w.a.project, "approved", w.a.fingerprint, job_id=NOTHING)


@dangling(
    "project_references_same_project",
    "project_references: het beeld hoort niet bij het project van deze referentie",
)
def reference_with_an_image_that_does_not_exist(c, w):
    return lambda: rows.project_reference(c, w.a.project, "PROEF-NIETS", "character", NOTHING)


@dangling(
    "project_references_same_project",
    "project_references: het onderdeel hoort niet bij het project van deze referentie",
)
def reference_for_a_character_that_does_not_exist(c, w):
    return lambda: rows.project_reference(
        c, w.a.project, "PROEF-NIETS", "character", w.a.ref_image, entity_id=NOTHING
    )


@dangling(
    "improvement_candidates_same_project",
    "improvement_candidates: de beoordeling hoort niet bij het project van deze kandidaat",
)
def improvement_from_a_review_that_does_not_exist(c, w):
    return lambda: rows.improvement(c, w.a.project, book_review_id=NOTHING)


def test_link_to_something_that_does_not_exist_is_refused(world: SimpleNamespace) -> None:
    """Deel 7: het doel van een verwijzing moet bestaan, ook op een kale verbinding (bevinding F3).

    Een kale verbinding (zoals een los script) controleert geen verwijzingen: ``foreign_keys`` staat uit.
    Zonder deze eis kon een nieuwe rij naar een id wijzen dat (nog) niet bestaat; krijgt later iets van
    een ander project dat id, dan is de koppeling tussen twee projecten er alsnog. Elke melding van deel 7
    die het doel van een verwijzing opzoekt, weigert een verwijzing naar niets met haar eigen tekst, en
    zonder die trigger komt die melding niet. De proeven over projecten heen (hierboven) gebruiken alleen
    bestaande rijen; een regel die een ontbrekend doel doorliet (``COALESCE(..., 1)``), viel daar niet op.
    """
    problems: list[str] = []
    with bare(world.backend) as conn:
        for table in LINK_TARGETS:
            assert conn.execute(f"SELECT 1 FROM {table} WHERE id = ?", (NOTHING,)).fetchone() is None, table
        for item in DANGLING:
            label = f"{item.trigger} / {item.build.__name__}"
            with undone(conn, "proef"):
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
        same_project = {(trigger, message) for trigger, message in trigger_messages(conn)
                        if trigger.endswith("_same_project")}
    assert problems == []
    assert NOT_A_LOOKUP <= same_project
    # Elke melding van elke trigger van deel 7 die een doel opzoekt, is met een verwijzing naar niets geraakt.
    assert sorted({(item.trigger, item.message) for item in DANGLING}) == sorted(same_project - NOT_A_LOOKUP)
    assert len(DANGLING) == len(same_project - NOT_A_LOOKUP) == 29
    assert {trigger for trigger, _ in same_project} == {
        f"{table}_same_project"
        for table in (
            "production_jobs", "production_steps", "step_runs", "provider_calls", "artifacts", "qa_results",
            "qa_labels", "book_reviews", "project_references", "improvement_candidates",
        )
    }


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
    # Een afgeronde uitvoering is een lopende die is afgerond (migratie 0006): een stap zonder lopende uitvoering.
    step = free_running_step(c, w)
    return lambda: rows.run(c, step, status="failed", error_kind="")


@check("status <> 'succeeded' OR error_kind = ''")
def run_succeeded_with_an_error(c, w):
    step = free_running_step(c, w)
    return lambda: rows.run(c, step, status="succeeded", error_kind="timeout")


@check("(status = 'running') = (finished_at IS NULL)")
def run_interrupted_without_an_end(c, w):
    step = free_running_step(c, w)
    return lambda: rows.run(c, step, status="interrupted", finished_at=None)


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


@check("plate_key NOT LIKE 'MOCK%'")
def room_plate_that_is_a_stand_in(c, w):
    return lambda: rows.room_plate(c, "mock", "table")


@check("plate_key = upper(plate_key)")
def room_plate_with_a_key_in_small_letters(c, w):
    return lambda: rows.room_plate(c, "kitchen", "table", plate_key="Kitchen-Table-Day")


@check("light IN ('day', 'evening')")
def room_plate_at_an_unknown_moment(c, w):
    return lambda: rows.room_plate(c, "kitchen", "table", "noon")


@check("length(trim(room)) > 0")
def room_plate_without_a_room(c, w):
    return lambda: rows.room_plate(c, " ", "table", plate_key="KITCHEN-TABLE-DAY")


@check("length(trim(view)) > 0")
def room_plate_without_a_view(c, w):
    return lambda: rows.room_plate(c, "kitchen", " ", plate_key="KITCHEN-TABLE-DAY")


@check("length(trim(source_note)) > 0")
def room_plate_without_a_source(c, w):
    return lambda: rows.room_plate(c, "kitchen", "table", source_note=" ")


@check("imported_by NOT LIKE 'engine:%'")
def room_plate_imported_by_the_engine(c, w):
    return lambda: rows.room_plate(c, "kitchen", "table", imported_by=rows.RUNNER)


@check("released_by NOT LIKE 'engine:%'")
def room_plate_released_by_the_engine(c, w):
    return lambda: rows.room_plate(c, "kitchen", "table", status="released", released_by=rows.RUNNER)


@check("status <> 'released' OR (length(trim(released_by)) > 0 AND released_at IS NOT NULL)")
def room_plate_released_without_a_name(c, w):
    return lambda: rows.room_plate(c, "kitchen", "table", status="released", released_by=" ")


@check("status <> 'released' OR (length(trim(released_by)) > 0 AND released_at IS NOT NULL)")
def room_plate_released_without_a_moment(c, w):
    return lambda: rows.room_plate(c, "kitchen", "table", status="released", released_at=None)


@check("retired_by NOT LIKE 'engine:%'")
def room_plate_retired_by_the_engine(c, w):
    return lambda: rows.room_plate(c, "kitchen", "table", status="retired", retired_by=rows.RUNNER)


@check("status <> 'retired' OR (length(trim(retired_by)) > 0 AND retired_at IS NOT NULL)")
def room_plate_retired_without_a_name(c, w):
    return lambda: rows.room_plate(c, "kitchen", "table", status="retired", retired_by=" ")


@check("status <> 'retired' OR (length(trim(retired_by)) > 0 AND retired_at IS NOT NULL)")
def room_plate_retired_without_a_moment(c, w):
    return lambda: rows.room_plate(c, "kitchen", "table", status="retired", retired_at=None)


def _plate_with(column: str, value: object):
    def build(c, w):
        return lambda: rows.room_plate(c, "kitchen", "table", **{column: value})

    build.__name__ = f"room_plate_with_{column}_{value}"
    return build


for _fragment, _column, _value in (
    ("length(trim(plate_key)) > 0", "plate_key", " "),
    ("version_no >= 1", "version_no", 0),
    ("length(sha256) = 64", "sha256", "abc"),
    ("byte_size > 0", "byte_size", 0),
    ("width > 0", "width", 0),
    ("height > 0", "height", -1),
    ("json_valid(properties)", "properties", "{half"),
    ("length(trim(imported_by)) > 0", "imported_by", " "),
):
    check(_fragment)(_plate_with(_column, _value))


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


def test_every_table_is_strict_and_never_reuses_an_id(world: SimpleNamespace) -> None:
    """STRICT: in een kolom voor een getal past geen woord. Zonder STRICT neemt SQLite de breedte 'breed' gewoon aan,
    want elke tekst telt als "groter dan 0". AUTOINCREMENT: een nummer dat ooit is uitgegeven, komt nooit terug."""
    with probing(world.backend) as conn:
        strict = {row["name"]: row["strict"] for row in conn.execute("PRAGMA table_list")}
        assert [table for table in PRODUCTION_TABLES if not strict[table]] == []
        definitions = dict(conn.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table'").fetchall())
        reused = [
            table for table in PRODUCTION_TABLES
            if not re.search(r"\bid\s+INTEGER PRIMARY KEY AUTOINCREMENT\b", definitions[table])
        ]
        assert reused == []
        assert refusal(lambda: rows.room_plate(conn, "kitchen", "table", width="breed")) == (
            "cannot store TEXT value in INTEGER column room_plates.width"
        )


@pytest.mark.parametrize("key", ["FAMILY-PORTRAIT", "Family-Portrait", "family-portrait"])
def test_family_portrait_rules_hold_for_every_spelling_of_the_key(world: SimpleNamespace, key: str) -> None:
    """De service schrijft de sleutel altijd in hoofdletters. Doet een los script dat anders, dan gelden in de
    database dezelfde regels. En ze gaan alleen over een besluit: opbergen kan altijd."""
    always_a_character = "project_references: het gezinsportret heeft altijd de rol character (personage)"
    never_provisional = "project_references: het gezinsportret wordt nooit voorlopig; een mens keurt het goed of af"
    a_human_decides = "project_references: over het gezinsportret beslist alleen een mens, nooit de engine"
    with probing(world.backend) as conn:

        def add(role: str) -> int:
            return rows.project_reference(conn, world.a.project, key, role, world.a.ref_image)

        def decide(status: str, name: str) -> str | None:
            return refusal(lambda: rows.advance(conn, "project_references", portrait, status, decided_by=name))

        assert refusal(lambda: add("object")) == always_a_character
        portrait = add("character")
        assert decide("provisional", rows.TESTER) == never_provisional  # ook een mens zet haar niet op voorlopig
        assert decide("rejected", rows.RUNNER) == a_human_decides
        name_only = "UPDATE project_references SET decided_by = ? WHERE id = ?"
        assert refusal(lambda: conn.execute(name_only, (rows.RUNNER, portrait))) == a_human_decides
        assert decide("rejected", rows.TESTER) is None
        assert refusal(lambda: conn.execute(name_only, (rows.RUNNER, portrait))) == a_human_decides
        conn.execute("UPDATE project_references SET is_archived = 1 WHERE id = ?", (portrait,))
        # Stond de naam van de engine er bij het toevoegen al, dan telt die net zo goed.
        signed = {"decided_by": rows.RUNNER, "decided_at": utc_now()}
        early = rows.project_reference(conn, world.a.project, key, "character", world.a.ref_image, **signed)
        status_only = "UPDATE project_references SET status = 'rejected' WHERE id = ?"
        assert refusal(lambda: conn.execute(status_only, (early,))) == a_human_decides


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
        ("room_plates", "light"): t.ROOM_PLATE_LIGHTS,
        ("room_plates", "status"): t.MASTER_STATUSES,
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
            "room_plates_status_transition": (t.MASTER_STATUSES, t.MASTER_TRANSITIONS),
        }
        for trigger, (statuses, transitions) in machines.items():
            assert sorted(transitions) == sorted(statuses), trigger  # elke status staat erin, ook een eindtoestand
            in_database = transitions_in(conn, trigger)
            assert {old: set(new) for old, new in transitions.items() if new} == in_database, trigger
            assert all(set(new) <= set(statuses) for new in transitions.values()), trigger

        # De begintoestand per tabel (deel 3, herstel F1/F2): de trigger weigert elke andere status, de
        # standaardwaarde van de kolom is die toestand, en die toestand hoort bij de statussen van de tabel.
        statuses_of = {
            "production_jobs": t.JOB_STATUSES,
            "production_steps": t.STEP_STATUSES,
            "step_runs": t.STEP_RUN_STATUSES,
            "provider_calls": t.CALL_STATUSES,
            "brand_masters": t.MASTER_STATUSES,
            "project_references": t.REFERENCE_STATUSES,
            "improvement_candidates": t.IMPROVEMENT_STATUSES,
            "room_plates": t.MASTER_STATUSES,
        }
        assert list(t.INITIAL_STATUSES) == list(statuses_of)
        for table, initial in t.INITIAL_STATUSES.items():
            assert initial in statuses_of[table], table
            trigger = schema_sql(conn, "trigger", f"{table}_initial_status")
            assert re.findall(r"WHEN NEW\.status <> '(\w+)'", trigger) == [initial], table
            (default,) = [row[4] for row in conn.execute(f"PRAGMA table_info({table})") if row[1] == "status"]
            assert default == f"'{initial}'", table
        # Elke tabel met een statuskolom heeft een begintoestand, behalve de tabellen van 0001 tot en met 0005:
        # die blijven zoals ronde 1 ze maakte (de herstelronde van S0 gaat alleen over 0006; 0007 volgt haar).
        with_status = {
            name
            for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            if any(row[1] == "status" for row in conn.execute(f"PRAGMA table_info({name})"))
        }
        assert sorted(with_status - set(t.INITIAL_STATUSES)) == [
            "export_attempts", "images", "issues", "projects", "prompt_versions"
        ]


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
    # De stand van een kamerplaat (ontwerp §17.5); de sleutel van een plaat eindigt daarop.
    assert list(t.ROOM_PLATE_LIGHTS) == ["day", "evening"]
    # Standaard V2 (ontwerp §17.6): de kamerplaat als basis voorop, daarna het gezinsportret.
    assert list(t.PROMPT_REFERENCE_ROLES) == [
        "ROOM_PLATE",
        "FAMILY_PORTRAIT",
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
        # Standaard V2 (ontwerp §17.5): de kamerplaten.
        "room_plate.imported",
        "room_plate.released",
        "room_plate.retired",
    }
    assert len(new_events) == 37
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
        "ROOM_PLATE_LIGHTS",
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
                    # Een nieuwe productie begint in de wachtrij (migratie 0006); "old" bereikt hij langs de
                    # overgangen, met wat die vragen (bijvoorbeeld een review-PDF die ná de productie kwam).
                    job = rows.job(conn, w.c.project, submission)
                    _prepare_job_target(conn, w, old)
                    rows.advance(conn, "production_jobs", job, old)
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
                    evidence = canonical_json(rows.TEST_EVIDENCE)
                    attempt(
                        "improvement_candidates",
                        old,
                        new,
                        new in t.IMPROVEMENT_TRANSITIONS[old],
                        lambda: conn.execute(sql, (new, rows.TESTER, utc_now(), evidence, candidate)),
                    )

        for old in t.MASTER_STATUSES:  # een kamerplaat heeft dezelfde statussen en overgangen als een merkmaster
            for new in t.MASTER_STATUSES:
                if new == old:
                    continue
                with undone(conn):
                    plate = rows.room_plate(conn, "kitchen", "table", status=old)
                    sql = (
                        "UPDATE room_plates SET status = ?, released_by = ?, released_at = ?, retired_by = ?,"
                        " retired_at = ? WHERE id = ?"
                    )
                    now = utc_now()
                    attempt(
                        "room_plates",
                        old,
                        new,
                        new in t.MASTER_TRANSITIONS[old],
                        lambda: conn.execute(sql, (new, rows.TESTER, now, rows.TESTER, now, plate)),
                    )

    assert problems == []
    machines = (
        (t.JOB_STATUSES, t.JOB_TRANSITIONS),
        (t.STEP_STATUSES, t.STEP_TRANSITIONS),
        (t.MASTER_STATUSES, t.MASTER_TRANSITIONS),
        (t.REFERENCE_STATUSES, t.REFERENCE_TRANSITIONS),
        (t.IMPROVEMENT_STATUSES, t.IMPROVEMENT_TRANSITIONS),
        (t.MASTER_STATUSES, t.MASTER_TRANSITIONS),
    )
    allowed = sum(len(targets) for _, transitions in machines for targets in transitions.values())
    pairs = sum(len(statuses) * (len(statuses) - 1) for statuses, _ in machines)
    # 20 + 21 + 3 + 6 + 5 + 3 toegestane overgangen (productie, stap, master, referentie, verbetering, kamerplaat).
    assert (len(outcome["lukte"]), len(outcome["geweigerd"])) == (allowed, pairs - allowed) == (58, 106)


# ----------------------------------------------------------------------------
# De begintoestand (bevindingen F1 en F2 van de onafhankelijke controle van S0, en de veegronde erna)
# ----------------------------------------------------------------------------

#: De statussen per tabel met een statusmachine.
STATUSES: dict[str, dict[str, str]] = {
    "production_jobs": taxonomy.JOB_STATUSES,
    "production_steps": taxonomy.STEP_STATUSES,
    "step_runs": taxonomy.STEP_RUN_STATUSES,
    "provider_calls": taxonomy.CALL_STATUSES,
    "brand_masters": taxonomy.MASTER_STATUSES,
    "project_references": taxonomy.REFERENCE_STATUSES,
    "improvement_candidates": taxonomy.IMPROVEMENT_STATUSES,
    "room_plates": taxonomy.MASTER_STATUSES,
}


def inserted_as(c: sqlite3.Connection, w: SimpleNamespace, table: str, status: str) -> int:
    """Een kale INSERT van een nieuwe rij in ``status`` die verder elke regel doorstaat (ook de CHECK's).

    Een productie in C (daar loopt niets), een stap in de geannuleerde productie van A (zoals in F1), een
    uitvoering bij een lopende stap zonder lopende uitvoering, een aanroep in de lopende uitvoering van A,
    en een master, referentie, verbeterkandidaat en kamerplaat met een eigen, nieuwe sleutel.
    """
    if table == "production_jobs":
        return rows.job(c, w.c.project, _submission_of(c, w.c.project), status=status, direct=True)
    if table == "production_steps":
        return rows.step(c, w.a.old_job, "story_brief", status=status, direct=True)
    if table == "step_runs":
        return rows.run(c, free_running_step(c, w), status=status, direct=True)
    if table == "provider_calls":
        return rows.call(c, w.a.run, role="achteraf", status=status, direct=True)
    if table == "brand_masters":
        return rows.brand_master(c, "PROEF-BEGIN", "style_master", status=status, direct=True, **w.masters.file)
    if table == "project_references":
        return rows.project_reference(
            c, w.a.project, "PROEF-BEGIN", "character", w.a.ref_image, status=status, direct=True
        )
    if table == "room_plates":
        return rows.room_plate(c, "kitchen", "table", status=status, direct=True)
    assert table == "improvement_candidates", table
    return rows.improvement(c, w.a.project, status=status, direct=True)


def test_every_new_row_starts_in_the_initial_state(world: SimpleNamespace) -> None:
    """Een nieuwe rij met een status begint altijd in de begintoestand van zijn statusmachine (ontwerp §3).

    Per tabel en per latere status een kale INSERT die verder elke regel doorstaat: de database weigert hem
    met de eigen melding van de begintoestand. Haal je die ene trigger binnen de proef weg, dan neemt de
    database precies dezelfde rij wél aan: alleen de begintoestand hield hem tegen. Zo lag het vóór de
    herstelronde (53a8b2b) bij alle zeven tabellen van 0006. In de begintoestand lukt dezelfde INSERT gewoon.
    """
    w = world
    problems: list[str] = []
    refused_count = 0
    with probing(w.backend) as conn:
        messages = trigger_messages(conn)
        assert set(STATUSES) == set(taxonomy.INITIAL_STATUSES)
        for table, statuses in STATUSES.items():
            initial = taxonomy.INITIAL_STATUSES[table]
            assert initial in statuses, table
            trigger = f"{table}_initial_status"
            (message,) = [text for name, text in messages if name == trigger]
            assert message.startswith(f"{table}: "), message
            with undone(conn):
                assert refusal(lambda table=table, initial=initial: inserted_as(conn, w, table, initial)) is None
            for status in statuses:
                if status == initial:
                    continue
                with undone(conn):
                    got = refusal(lambda table=table, status=status: inserted_as(conn, w, table, status))
                    if got != message:
                        problems.append(f"{table} als {status}: verwacht {message!r}, kreeg {got!r}")
                    refused_count += 1
                with undone(conn):
                    conn.execute(f"DROP TRIGGER {trigger}")
                    got = refusal(lambda table=table, status=status: inserted_as(conn, w, table, status))
                    if got is not None:
                        problems.append(f"{table} als {status}: ook zonder {trigger} geweigerd ({got})")
    assert problems == []
    assert refused_count == sum(len(statuses) - 1 for statuses in STATUSES.values()) == 34


def test_no_work_in_a_production_that_does_not_run(world: SimpleNamespace) -> None:
    """Bevinding F1: een stap die al loopt in een productie die niet loopt, en daarmee een uitvoering, een
    document en een betaalde aanroep. Vóór de herstelronde (53a8b2b) nam de database die hele keten aan.

    Nu weigert de eerste schakel: een stap begint als 'pending', en 'running' wordt hij alleen binnen een
    lopende productie. Zonder lopende stap geen uitvoering, en zonder lopende uitvoering geen document van
    een stap en geen aanroep.
    """
    a = world.a
    with probing(world.backend) as conn:
        stopped = a.old_job  # geannuleerd
        assert refusal(lambda: rows.step(conn, stopped, "layout", status="running", direct=True)) == (
            "production_steps: een nieuwe stap begint altijd als nog niet begonnen; starten kan alleen binnen een"
            " lopende productie"
        )
        with undone(conn):  # langs de overgangen: toegevoegd als 'pending', de overgang naar 'running' weigert
            assert refusal(lambda: rows.step(conn, stopped, "layout", status="running")) == (
                "production_steps: een stap kan alleen lopen binnen een lopende productie"
            )
        waiting = rows.step(conn, stopped, "layout")  # een stap die nooit begon, mag er wel zijn
        assert refusal(lambda: rows.run(conn, waiting, direct=True)) == (
            "step_runs: een uitvoering kan alleen beginnen bij een stap die loopt"
        )
        # Hetzelfde in een productie die nog in de wachtrij staat of wacht op een mens.
        for status in ("queued", "needs_input", "blocked"):
            with undone(conn):
                job = rows.job(conn, world.c.project, _submission_of(conn, world.c.project), status=status)
                rows.job_config(conn, job)
                assert refusal(lambda job=job: rows.step(conn, job, "layout", status="running", direct=True)) == (
                    "production_steps: een nieuwe stap begint altijd als nog niet begonnen; starten kan alleen"
                    " binnen een lopende productie"
                ), status
                step = rows.step(conn, job, "layout")
                assert refusal(lambda step=step: rows.advance(conn, "production_steps", step, "running")) == (
                    "production_steps: een stap kan alleen lopen binnen een lopende productie"
                ), status


def test_no_production_that_skips_its_requirements(world: SimpleNamespace) -> None:
    """Bevinding F2: een productie die meteen goedgekeurd, wachtend, in herziening of afgerond is, zonder
    review-PDF, beoordeling of vrijgegeven boek. Vóór de herstelronde (53a8b2b) nam de database die aan.

    Nu begint een productie in de wachtrij, en langs de overgangen vraagt de database wat de status belooft.
    """
    w = world
    begin = (
        "production_jobs: een nieuwe productie begint altijd in de wachtrij; elke volgende status loopt via een"
        " toegestane overgang"
    )
    requirement = {
        "awaiting_human_review": AWAIT_NEEDS_PDF,
        "approved": AWAIT_NEEDS_PDF,  # de weg naar 'goedgekeurd' loopt via 'wacht op beoordeling'
        "revision_requested": AWAIT_NEEDS_PDF,
        "completed": COMPLETE_NEEDS_RELEASE,
    }
    with probing(w.backend) as conn:
        submission = _submission_of(conn, w.c.project)
        for status, message in requirement.items():
            with undone(conn):
                new_job = partial(rows.job, conn, w.c.project, submission, status=status)
                assert refusal(partial(new_job, direct=True)) == begin, status  # één kale INSERT
                assert refusal(new_job) == message, status  # langs de overgangen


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
    "room_plates": [
        (
            lambda w: w.plates.imported,
            {},
            "room_plates: deze versie bestaat al; een bestaande kamerplaat kan niet worden vervangen",
        ),
        (
            lambda w: w.plates.released,
            {"version_no": NEXT},
            "room_plates: deze kamerplaat heeft al een vrijgegeven versie",
        ),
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
                (
                    "UPDATE OR REPLACE room_plates SET status = 'released', released_by = ?, released_at = ?"
                    " WHERE id = ?",
                    (rows.TESTER, now, w.plates.imported),
                    "room_plates: deze kamerplaat heeft al een vrijgegeven versie",
                ),
                (
                    "UPDATE OR REPLACE room_plates SET version_no = 1 WHERE id = ?",
                    (w.plates.imported,),
                    "room_plates: het bestand, de kamer en de herkomst van een kamerplaat liggen vast",
                ),
            ]
            for sql, params, message in updates:
                assert refusal(lambda: conn.execute(sql, params)) == message, (connect.__name__, sql)
            assert {table: table_rows(conn, table) for table in PRODUCTION_TABLES} == before


# ----------------------------------------------------------------------------
# NULL in een kolom met een standaardwaarde (bevindingen N1 en N2 van de controle van de herstelronde)
# ----------------------------------------------------------------------------
# Bij INSERT OR REPLACE en UPDATE OR REPLACE zet SQLite op een NULL in een kolom met NOT NULL en een
# standaardwaarde die standaardwaarde, maar pas NA de triggers vóór het schrijven. Een trigger die NEW.<kolom>
# leest, zag dan NULL, en elke vergelijking met NULL viel weg. Vóór deze herstelronde verving zo'n INSERT een
# bestaande rij alsnog (ook een afgeronde aanroep met kosten), glipte zo'n INSERT langs vier regels van de
# keten, en sloeg zo'n UPDATE de statusovergangen over. Nu weigert de database die NULL overal waar een trigger
# de kolom leest (in elke nieuwe rij, en in de status van een tabel met statusovergangen): wat een trigger ziet,
# is wat er wordt geschreven.


def defaulted_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    """De kolommen met NOT NULL en een standaardwaarde, volgens SQLite zelf (in de volgorde van de tabel)."""
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})") if row[3] and row[4] is not None]


def default_of(conn: sqlite3.Connection, table: str, column: str) -> object:
    """De standaardwaarde van een kolom, zoals SQLite haar invult."""
    (expression,) = [row[4] for row in conn.execute(f"PRAGMA table_info({table})") if row[1] == column]
    return conn.execute(f"SELECT {expression}").fetchone()[0]


def null_guard(table: str) -> tuple[str, str]:
    """De trigger met de NULL-bewaking van een tabel, en zijn melding."""
    if table == "book_exports":
        return "book_exports_kind_rules", EXPORT_NULL
    return f"{table}_no_replace", f"{table}: {NULL_IN_A_DEFAULT}"


def _guard_pattern(message: str) -> str:
    return r"\s*SELECT RAISE\(ABORT, '" + re.escape(message) + r"'\)\s*WHERE ([^;]*);"


def guarded_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    """De kolommen die de NULL-bewaking van een tabel noemt, in de volgorde van de trigger.

    De bewaking is de eerste opdracht van haar trigger en bestaat alleen uit ``NEW.<kolom> IS NULL OR ...``.
    """
    trigger, message = null_guard(table)
    body = schema_sql(conn, "trigger", trigger).split("BEGIN", 1)[1]
    found = re.match(_guard_pattern(message), body)
    assert found, f"{trigger}: de NULL-bewaking is niet de eerste opdracht"
    columns = []
    for term in re.split(r"\bOR\b", found.group(1)):
        named = re.fullmatch(r"NEW\.(\w+) IS NULL", term.strip())
        assert named, f"{trigger}: onverwacht deel van de NULL-bewaking: {term.strip()!r}"
        columns.append(named.group(1))
    return columns


@contextmanager
def without_null_guard(conn: sqlite3.Connection, table: str) -> Iterator[None]:
    """Binnen de proef: dezelfde trigger zonder de NULL-bewaking, zoals vóór deze herstelronde."""
    trigger, message = null_guard(table)
    older, count = re.subn(_guard_pattern(message), "", schema_sql(conn, "trigger", trigger), count=1)
    assert count == 1, trigger
    with undone(conn, "zonder_null_bewaking"):
        conn.execute(f"DROP TRIGGER {trigger}")
        conn.execute(older)
        yield


@contextmanager
def without_null_clause(conn: sqlite3.Connection, table: str) -> Iterator[None]:
    """Binnen de proef: de overgangen van ``table`` zonder "NEW.status IS NULL OR", zoals vóór deze herstelronde."""
    trigger = f"{table}_status_transition"
    sql = schema_sql(conn, "trigger", trigger)
    older = sql.replace("WHERE NEW.status IS NULL OR NOT (", "WHERE NOT (", 1)
    assert older != sql, trigger
    with undone(conn, "zonder_null_regel"):
        conn.execute(f"DROP TRIGGER {trigger}")
        conn.execute(older)
        yield


@contextmanager
def null_in_first_insert(table: str, column: str, verb: str, stored: list[object]) -> Iterator[None]:
    """De rijbouwers doen hun eerste INSERT in ``table`` met ``verb`` en NULL in ``column``.

    Lukt die INSERT, dan komt wat er daarna in de kolom staat in ``stored``. Andere INSERTs (zoals de stap
    voor een nieuwe uitvoering) gaan zoals altijd.
    """
    original = rows.insert
    chosen_verb = verb
    done: list[bool] = []

    def insert(conn: sqlite3.Connection, target: str, values, *, verb: str = "INSERT") -> int:
        if target != table or done:
            return original(conn, target, values, verb=verb)
        done.append(True)
        row_id = original(conn, target, {**values, column: None}, verb=chosen_verb)
        stored.append(conn.execute(f"SELECT {column} FROM {target} WHERE id = ?", (row_id,)).fetchone()[0])
        return row_id

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(rows, "insert", insert)
        yield
    assert done, f"de bouwer deed geen INSERT in {table}"


#: Een nieuwe, geldige rij per tabel, zoals ``FRESH``; een aanroep met een eigen vraag (een eigen sleutel), zodat
#: het standaard pogingnummer 1 niet botst met een bestaande aanroep (die botsing beproeft een volgende test).
NEW_ROW = {**FRESH, "provider_calls": lambda c, w, **k: rows.call(c, w.a.run, role="nul-proef", **k)}

#: Kolommen waarvan de standaardwaarde bij de nieuwe rij van ``NEW_ROW`` een CHECK breekt: zonder NULL-bewaking
#: weigert daar de CHECK (die na de triggers de standaardwaarde ziet), net als bij de standaardwaarde zelf. Een
#: oordeel 'gemist' vraagt een toelichting, en de standaardwaarde is leeg.
DEFAULT_BREAKS_A_CHECK = {("qa_labels", "description")}


def test_null_in_a_column_with_a_default_is_refused(world: SimpleNamespace) -> None:
    """Bevinding N1, voor elke kolom met een standaardwaarde van elke nieuwe tabel (94 kolommen; 0007 voegt er 7 toe).

    Per kolom een nieuwe, verder geldige rij met NULL in die kolom, met een gewone INSERT en met INSERT OR
    REPLACE, op een verbinding van de applicatie en op een kale verbinding: de database weigert met de melding
    van de NULL-bewaking en de tabel blijft gelijk. Zonder die bewaking (binnen de proef weggehaald, zoals vóór
    deze herstelronde) weigert alleen de gewone INSERT, met de Engelse melding van SQLite; INSERT OR REPLACE
    schrijft dan de standaardwaarde, die geen trigger heeft gezien (of een CHECK weigert die standaardwaarde:
    ``DEFAULT_BREAKS_A_CHECK``).
    """
    w = world
    checked = 0
    breaks_a_check: set[tuple[str, str]] = set()
    # Eerst INSERT OR REPLACE op een kale verbinding: zonder de bewaking faalt de test daar meteen, op een rij
    # die de database aannam.
    for connect in (bare, probing):
        with connect(w.backend) as conn:
            for table in PRODUCTION_TABLES:
                _, message = null_guard(table)
                new_row = partial(NEW_ROW[table], conn, w)
                for column in defaulted_columns(conn, table):
                    default = default_of(conn, table, column)
                    for verb in ("INSERT OR REPLACE", "INSERT"):
                        where = (connect.__name__, table, column, verb)
                        with undone(conn):
                            before = table_rows(conn, table)
                            stored: list[object] = []
                            with null_in_first_insert(table, column, verb, stored):
                                assert refusal(new_row) == message, where
                            assert table_rows(conn, table) == before, where
                            assert stored == [], where
                            with without_null_guard(conn, table), null_in_first_insert(table, column, verb, stored):
                                got = refusal(new_row)
                            if verb == "INSERT":
                                assert got == f"NOT NULL constraint failed: {table}.{column}", (where, got)
                            elif got is None:
                                assert stored == [default], (where, stored, default)
                            else:
                                assert got.startswith("CHECK constraint failed"), (where, got)
                                breaks_a_check.add((table, column))
                        checked += 1
    assert breaks_a_check == DEFAULT_BREAKS_A_CHECK
    assert checked == 2 * 2 * 94


def _null_attacks(conn: sqlite3.Connection, w: SimpleNamespace) -> list[tuple[str, int, dict[str, object]]]:
    """De vijf aanvallen van bevinding N1: (tabel, de rij die zou verdwijnen, de waarden van de nieuwe rij).

    Elke nieuwe rij is verder geldig en heeft NULL in een kolom van een unieke sleutel (of van "hooguit één");
    met de standaardwaarde botst hij op een bestaande rij, die REPLACE dan weggooit. De keten staat in project
    C, met een budget, en heeft een afgeronde aanroep met kosten en een document van de stap.
    """
    now = utc_now()
    chain = rows.running_chain(conn, w.c.project, budget_micros=1_000_000)
    paid = rows.call(conn, chain.run_id, role="betaald", status="succeeded", cost_micros=1_234)
    document = rows.artifact(conn, w.c.project, "story_brief", step_run_id=chain.run_id)

    def copy(table: str, row_id: int, **changes: object) -> dict[str, object]:
        """Een kopie van een bestaande rij als nieuwe rij (zonder id, in de begintoestand)."""
        values = rows.as_new(conn, table, row_values(conn, table, row_id))
        del values["id"]
        return {**values, **changes}

    production = {
        "project_id": w.c.project,
        "submission_id": chain.submission_id,
        "mode": "mock",
        "status": None,
        "created_by": rows.TESTER,
        "created_at": now,
        "updated_at": now,
    }
    run = {
        "step_id": chain.step_id,
        "job_id": chain.job_id,
        "project_id": w.c.project,
        "run_no": 99,
        "input_fingerprint": rows.FINGERPRINT,
        "job_config_id": chain.config_id,
        "runner": rows.RUNNER,
        "started_at": now,
        "status": None,
    }
    content = canonical_json({"kind": "story_brief", "note": "vervalst document"})
    return [
        # een tweede productie "in de wachtrij" naast de lopende: de lopende verdwijnt
        ("production_jobs", chain.job_id, production),
        # een tweede uitvoering "bezig" naast de lopende: de lopende verdwijnt
        ("step_runs", chain.run_id, run),
        # dezelfde stap met scope NULL (wordt ''): de lopende stap verdwijnt
        ("production_steps", chain.step_id, copy("production_steps", chain.step_id, scope=None, created_at=now)),
        # dezelfde vraag met pogingnummer NULL (wordt 1): de afgeronde aanroep met kosten verdwijnt
        ("provider_calls", paid, copy("provider_calls", paid, attempt_no=None, started_at=now)),
        # hetzelfde document met scope NULL (wordt ''): de vastgelegde versie verdwijnt
        (
            "artifacts",
            document,
            copy("artifacts", document, scope=None, content=content, content_sha256=sha256_text(content)),
        ),
    ]


def test_insert_or_replace_with_null_replaces_nothing(world: SimpleNamespace) -> None:
    """Bevinding N1: een INSERT OR REPLACE met NULL in een kolom van een unieke sleutel verving een bestaande rij.

    De vijf aanvallen van de controle (productie, uitvoering, stap, aanroep, document). Nu weigert de database
    elk met de melding van de NULL-bewaking, op beide verbindingen, en blijft alles gelijk, ook de kosten die
    het budget telt. Zonder die bewaking (zoals vóór deze herstelronde) verdween de rij op een kale verbinding
    zonder melding; de applicatie weigerde alleen omdat het weggooien een DELETE-trigger raakte, met een
    melding over verwijderen.
    """
    w = world
    counted = "SELECT COALESCE(SUM(counted_cost_micros), 0) FROM provider_call_costs WHERE project_id = ?"
    for connect in (bare, probing):  # eerst kaal: daar verdween de rij zonder melding
        with connect(w.backend) as conn:
            attacks = _null_attacks(conn, w)
            assert conn.execute(counted, (w.c.project,)).fetchone()[0] == 1_234
            before = {table: table_rows(conn, table) for table in PRODUCTION_TABLES}
            for table, victim, values in attacks:
                where = (connect.__name__, table)
                attack = partial(write_row, conn, "INSERT OR REPLACE", table, values)
                assert refusal(attack) == f"{table}: {NULL_IN_A_DEFAULT}", where
                assert {name: table_rows(conn, name) for name in PRODUCTION_TABLES} == before, where
                assert conn.execute(counted, (w.c.project,)).fetchone()[0] == 1_234, where
                with without_null_guard(conn, table):
                    got = refusal(attack)
                    if connect is bare:
                        assert got is None, (where, got)
                        left = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE id = ?", (victim,)).fetchone()[0]
                        assert left == 0, where  # de bestaande rij is weg, zonder melding
                        if table == "provider_calls":
                            assert conn.execute(counted, (w.c.project,)).fetchone()[0] == 0  # en zijn kosten ook
                    else:
                        assert got == f"{table}: {NO_DELETE[table]}", (where, got)
            assert {name: table_rows(conn, name) for name in PRODUCTION_TABLES} == before


def _new_export(conn: sqlite3.Connection, project_id: int, kind: str, fingerprint: str) -> dict[str, object]:
    """Een open exportpoging van ``kind`` (zoals de exportpoort die opent) en de waarden van de export erbij."""
    pdf = conn.execute("SELECT interior_sha256, interior_bytes FROM book_exports ORDER BY id LIMIT 1").fetchone()
    now = utc_now()
    attempt = {"project_id": project_id, "kind": kind, "status": "open", "created_by": rows.TESTER, "created_at": now}
    values: dict[str, object] = {
        "project_id": project_id,
        "kind": kind,
        "attempt_id": rows.insert(conn, "export_attempts", attempt),
        "page_count": 24,
        "interior_sha256": pdf[0],
        "interior_bytes": pdf[1],
        "cover_sha256": pdf[0],
        "cover_bytes": pdf[1],
        "fingerprint": fingerprint,
        "manifest": "{}",
        "created_by": rows.TESTER,
        "created_at": now,
    }
    if kind == "final":  # de nieuwste bevestigde maten van de drukker (migratie 0005)
        (values["print_spec_version_id"],) = conn.execute("SELECT MAX(id) FROM print_spec_versions").fetchone()
    return values


def test_null_cannot_slip_past_a_rule(world: SimpleNamespace) -> None:
    """Vier regels van 0006 lezen een kolom met een standaardwaarde; met NULL glipte een rij erlangs.

    Het budget van de productie (de schatting), "wie om wijzigingen vraagt, geeft minstens één opmerking" (de
    lijst opmerkingen), de versie van een review-PDF, en "na een beoordeling alleen een drukklaar boek van de
    goedgekeurde versie" (de soort export). Per regel, op beide verbindingen: met de standaardwaarde zelf weigert
    die regel; met NULL via INSERT OR REPLACE weigert nu de NULL-bewaking; zonder die bewaking (zoals vóór deze
    herstelronde) nam de database de rij aan, met precies de standaardwaarde die de regel had moeten weigeren.
    """
    w = world
    confirm_spec(w.backend)  # een drukklaar boek vraagt bevestigde maten van de drukker (migratie 0005)
    side = SimpleNamespace(**{**vars(w.a), "project": w.c.project})
    version = sha256_text("het boek van project C")
    for connect in (probing, bare):
        with connect(w.backend) as conn:
            # Het budget van de productie (1000) is op: een afgeronde aanroep kostte 1500.
            chain = rows.running_chain(conn, w.c.project, budget_micros=1_000)
            rows.call(conn, chain.run_id, status="succeeded", estimated_cost_micros=1_000, cost_micros=1_500)
            # De laatste beoordeling van het boek vraagt om wijzigingen.
            export(conn, side, "review", version)
            rows.book_review(conn, w.c.project, "changes_requested", version)

            def new_call(estimate: object) -> dict[str, object]:
                return {
                    "project_id": w.c.project,
                    "job_id": chain.job_id,
                    "step_run_id": chain.run_id,
                    "job_config_id": chain.config_id,
                    "role": "nog-een",
                    "kind": "text",
                    "provider": "mock",
                    "is_mock": 1,
                    "requested_model": "mock-tekst-1",
                    "idempotency_key": "nog-een-vraag",
                    "request": "{}",
                    "request_hash": sha256_text("{}"),
                    "started_at": utc_now(),
                    "estimated_cost_micros": estimate,
                }

            def new_review(feedback: object) -> dict[str, object]:
                return {
                    "project_id": w.c.project,
                    "decision": "changes_requested",
                    "fingerprint": version,
                    "feedback": feedback,
                    "reviewer": rows.TESTER,
                    "created_at": utc_now(),
                }

            def new_review_pdf(fingerprint: object) -> dict[str, object]:
                return _new_export(conn, w.c.project, "review", fingerprint)

            def new_print_files(kind: object) -> dict[str, object]:
                return {**_new_export(conn, w.c.project, "final", version), "kind": kind}

            cases = [
                (
                    "provider_calls",
                    "estimated_cost_micros",
                    new_call,
                    "provider_calls: het budget van deze productie is niet toereikend voor deze aanroep",
                ),
                (
                    "book_reviews",
                    "feedback",
                    new_review,
                    "book_reviews: wie om wijzigingen vraagt, geeft minstens één opmerking",
                ),
                ("book_exports", "fingerprint", new_review_pdf, VERSION_OF_THE_BOOK),
                ("book_exports", "kind", new_print_files, FINAL_NEEDS_APPROVAL),
            ]
            for table, column, values_with, rule in cases:
                where = (connect.__name__, table, column)
                default = default_of(conn, table, column)
                _, guard = null_guard(table)
                with undone(conn):
                    assert refusal(partial(write_row, conn, "INSERT", table, values_with(default))) == rule, where
                with undone(conn):
                    before = table_rows(conn, table)
                    attack = partial(write_row, conn, "INSERT OR REPLACE", table, values_with(None))
                    assert refusal(attack) == guard, where
                    assert table_rows(conn, table) == before, where
                    with without_null_guard(conn, table):
                        assert refusal(attack) is None, where
                        stored = conn.execute(f"SELECT {column} FROM {table} WHERE rowid = last_insert_rowid()")
                        assert stored.fetchone()[0] == default, where


def row_in_status(conn: sqlite3.Connection, w: SimpleNamespace, table: str, status: str) -> int:
    """Een rij in ``status``, gebouwd zoals een service dat doet: in de begintoestand, dan langs de overgangen.

    Een productie in project C (met wat de status vraagt), een stap in de lopende productie van A, een
    uitvoering bij een eigen lopende stap, een aanroep in de lopende uitvoering van A, en een master,
    referentie en verbeterkandidaat met een eigen sleutel.
    """
    if table == "production_jobs":
        job = rows.job(conn, w.c.project, _submission_of(conn, w.c.project))
        _prepare_job_target(conn, w, status)
        rows.advance(conn, "production_jobs", job, status)
        return job
    if table == "production_steps":
        return rows.step(conn, w.a.job, "story_brief", status=status, input_fingerprint=rows.FINGERPRINT)
    if table == "step_runs":
        return rows.run(conn, free_running_step(conn, w), status=status)
    if table == "provider_calls":
        return rows.call(conn, w.a.run, role=f"nul-{status}", status=status)
    if table == "brand_masters":
        return rows.brand_master(conn, "PROEF-NUL", "style_master", status=status, **w.masters.file)
    if table == "project_references":
        return rows.project_reference(conn, w.a.project, "PROEF-NUL", "character", w.a.ref_image, status=status)
    if table == "room_plates":
        return rows.room_plate(conn, "kitchen", "table", status=status)
    assert table == "improvement_candidates", table
    return rows.improvement(conn, w.a.project, status=status)


#: De tabellen met een trigger voor de statusovergangen (deel 5).
TRANSITIONS = {
    "production_jobs": taxonomy.JOB_TRANSITIONS,
    "production_steps": taxonomy.STEP_TRANSITIONS,
    "brand_masters": taxonomy.MASTER_TRANSITIONS,
    "project_references": taxonomy.REFERENCE_TRANSITIONS,
    "improvement_candidates": taxonomy.IMPROVEMENT_TRANSITIONS,
    "room_plates": taxonomy.MASTER_TRANSITIONS,
}


def test_a_status_cannot_become_null(world: SimpleNamespace) -> None:
    """Bevinding N2: UPDATE OR REPLACE ... SET status = NULL zette een rij terug in de begintoestand.

    Per tabel met overgangen en per status, op beide verbindingen: SET status = NULL (met en zonder OR
    REPLACE) weigert met de melding van de overgangen, en de rij blijft gelijk. Vóór deze herstelronde nam
    de database dat bij elke status waar een overgang uit vertrekt aan (met OR REPLACE kwam de rij dan in de
    begintoestand, ook vanuit 'goedgekeurd', 'gelukt' en 'vrijgegeven'); zonder OR REPLACE weigerde alleen
    SQLite zelf, met de Engelse melding over NOT NULL.
    """
    w = world
    problems: list[str] = []
    refused = 0
    for connect in (bare, probing):
        with connect(w.backend) as conn:
            for table in TRANSITIONS:
                message = f"{table}: deze statusovergang is niet toegestaan"
                for status in STATUSES[table]:
                    with undone(conn):
                        row = row_in_status(conn, w, table, status)
                        before = table_rows(conn, table)
                        for verb in ("UPDATE OR REPLACE", "UPDATE"):
                            with undone(conn, "naar_null"):
                                sql = f"{verb} {table} SET status = NULL WHERE id = ?"
                                got = refusal(partial(conn.execute, sql, (row,)))
                                (now,) = conn.execute(f"SELECT status FROM {table} WHERE id = ?", (row,)).fetchone()
                            if got == message:
                                refused += 1
                            else:
                                where = f"{connect.__name__}: {verb} {table} {status} -> NULL"
                                problems.append(f"{where}: {got!r}, nu {now!r}")
                        assert table_rows(conn, table) == before, (connect.__name__, table, status)
    assert problems == []
    # Twee verbindingen, twee opdrachten, 31 statussen (productie 9, stap 8, master 3, referentie 4, verbetering 4,
    # kamerplaat 3).
    assert refused == 2 * 2 * sum(len(STATUSES[table]) for table in TRANSITIONS) == 124


def test_without_the_null_rule_a_status_went_back_to_the_start(world: SimpleNamespace) -> None:
    """Waarom de overgangen "NEW.status IS NULL OR" nodig hebben (bevinding N2), en dat de test hierboven echt iets
    beproeft.

    Binnen de proef gaat die regel weg, zoals vóór deze herstelronde. Dan glipt UPDATE OR REPLACE ... SET status
    = NULL door bij elke status waar een overgang uit vertrekt (behalve waar de begintoestand een CHECK breekt),
    en staat de rij daarna in de begintoestand. Bij zeven daarvan is dat geen toegestane overgang: de zes die de
    controle vond, en een vrijgegeven kamerplaat (0007).
    """
    w = world
    slipped: set[tuple[str, str]] = set()
    for connect in (bare, probing):
        with connect(w.backend) as conn:
            for table in TRANSITIONS:
                initial = taxonomy.INITIAL_STATUSES[table]
                for status in STATUSES[table]:
                    with undone(conn):
                        row = row_in_status(conn, w, table, status)
                        with without_null_clause(conn, table):
                            update = f"UPDATE OR REPLACE {table} SET status = NULL WHERE id = ?"
                            if refusal(partial(conn.execute, update, (row,))) is None:
                                now = conn.execute(f"SELECT status FROM {table} WHERE id = ?", (row,)).fetchone()[0]
                                assert now == initial, (connect.__name__, table, status)
                                slipped.add((table, status))
    # Een lopende productie heeft een reservering en een wachtende een reden: in de wachtrij breekt dat een CHECK.
    # Uit een eindtoestand vertrekt geen overgang: daar weigerde de trigger NULL ook vóór deze herstelronde.
    assert slipped == {
        (table, status)
        for table, transitions in TRANSITIONS.items()
        for status, targets in transitions.items()
        if targets
        and (table, status)
        not in {
            ("production_jobs", "running"),
            ("production_jobs", "needs_input"),
            ("production_jobs", "blocked"),
        }
    }
    forbidden = {
        (table, status)
        for table, status in slipped
        if status != taxonomy.INITIAL_STATUSES[table]
        and taxonomy.INITIAL_STATUSES[table] not in TRANSITIONS[table][status]
    }
    assert forbidden == {
        ("production_jobs", "revision_requested"),
        ("production_jobs", "approved"),
        ("production_steps", "succeeded"),
        ("brand_masters", "released"),
        ("project_references", "provisional"),
        ("project_references", "approved"),
        ("room_plates", "released"),
    }


#: Per verbinding: elke status van elke tabel met een statusmachine, maal de kolommen met een standaardwaarde
#: van die tabel (productie 9 x 6, stap 8 x 5, uitvoering 6 x 6, aanroep 5 x 24, master 3 x 7,
#: referentie 4 x 7, verbeterkandidaat 4 x 8, kamerplaat 3 x 7).
COMBINATIONS_PER_CONNECTION = 352


def test_update_or_replace_with_null_writes_only_what_the_default_would(world: SimpleNamespace) -> None:
    """De algemene vorm van bevinding N2: elke kolom met een standaardwaarde, in elke tabel waarin iets mag wijzigen.

    UPDATE OR REPLACE ... SET <kolom> = NULL schrijft de standaardwaarde, maar de triggers zien NULL. Per tabel,
    per status en per kolom, op beide verbindingen: de database weigert NULL, of hij neemt precies hetzelfde aan
    als SET <kolom> = <standaardwaarde>, en die opdracht neemt hij dan ook aan. Zo omzeilt NULL geen enkele regel
    (de rest van de tabel blijft ook gelijk: REPLACE gooit niets weg).
    """
    w = world
    outcome = {"geweigerd": 0, "gelijk aan de standaardwaarde": 0}
    combinations = 0
    for connect in (probing, bare):
        with connect(w.backend) as conn:
            for table, statuses in STATUSES.items():
                columns = defaulted_columns(conn, table)
                combinations += len(statuses) * len(columns)
                for status in statuses:
                    with undone(conn):
                        row = row_in_status(conn, w, table, status)
                        others = [line for line in table_rows(conn, table) if line[0] != row]
                        for column in columns:
                            where = (connect.__name__, table, status, column)
                            default = default_of(conn, table, column)
                            sql = f"UPDATE OR REPLACE {table} SET {column} = ? WHERE id = ?"
                            with undone(conn, "met_null"):
                                by_null = refusal(partial(conn.execute, sql, (None, row)))
                                after_null = table_rows(conn, table)
                            if by_null is not None:
                                outcome["geweigerd"] += 1
                                continue
                            with undone(conn, "met_standaardwaarde"):
                                by_default = refusal(partial(conn.execute, sql, (default, row)))
                                after_default = table_rows(conn, table)
                            assert by_default is None, (where, by_default)
                            assert after_null == after_default, where
                            assert [line for line in after_null if line[0] != row] == others, where  # niets weggegooid
                            outcome["gelijk aan de standaardwaarde"] += 1
    assert sum(outcome.values()) == combinations == 2 * COMBINATIONS_PER_CONNECTION
    assert outcome["gelijk aan de standaardwaarde"] > 0  # de proef vergelijkt echt iets


#: Ronde 1 (deel 10 van 0006): per (gebeurtenis, tabel) de trigger die NULL weigert en de kolommen die hij noemt
#: (bevinding N3 van de controle van de herstelronde, en de sweep over alle tabellen die erop volgde).
ROUND_1_NULL_GUARDS = {
    ("UPDATE", "projects"): ("projects_status_not_null", ["status"]),
    ("UPDATE", "prompt_versions"): ("prompt_versions_status_not_null", ["status"]),
    ("INSERT", "print_spec_versions"): ("print_spec_versions_no_null", ["is_confirmed", "created_by"]),
}

#: Ronde 1: kolommen met een standaardwaarde die een trigger vóór het schrijven leest, maar waar NULL niets doorlaat
#: wat de standaardwaarde zelf niet doorlaat (deel 10 van 0006 zegt waarom; test_round_1_rules_see_what_is_written
#: beproeft het).
HARMLESS_NULL_READS = {
    ("INSERT", "prompt_versions"): {"status"},
    ("UPDATE", "projects"): {"is_archived"},
    ("UPDATE", "export_attempts"): {"status", "reasons"},
}


def round_1_guard(conn: sqlite3.Connection, trigger: str) -> tuple[str, str, list[str]]:
    """(gebeurtenis, tabel, kolommen) van een trigger van deel 10: vóór het schrijven, met alleen een melding, en
    een WHEN die uitsluitend uit ``NEW.<kolom> IS NULL OR ...`` bestaat."""
    sql = " ".join(schema_sql(conn, "trigger", trigger).split())
    found = re.fullmatch(
        rf"CREATE TRIGGER {trigger} BEFORE (INSERT|UPDATE)(?: OF \w+)? ON (\w+) WHEN (.*?) BEGIN"
        r" SELECT RAISE\(ABORT, '[^']*'\); END",
        sql,
    )
    assert found, f"{trigger}: onverwachte vorm"
    columns = []
    for term in re.split(r"\bOR\b", found.group(3)):
        named = re.fullmatch(r"NEW\.(\w+) IS NULL", term.strip())
        assert named, f"{trigger}: onverwacht deel van de WHEN: {term.strip()!r}"
        columns.append(named.group(1))
    return found.group(1), found.group(2), columns


def test_every_trigger_sees_what_is_written(backend: Backend) -> None:
    """Geen trigger leest vóór het schrijven een kolom die daarna nog een standaardwaarde krijgt, zonder dat NULL
    daar is uitgesloten of niets doorlaat wat de standaardwaarde zelf niet doorlaat.

    Alle tabellen, en de triggers van elke migratie. De NULL-bewaking van elke nieuwe tabel noemt precies de
    kolommen met NOT NULL en een standaardwaarde (bij book_exports, een tabel van ronde 1: de twee die deel 8
    leest). Elke andere trigger vóór een INSERT op zo'n tabel leest van zulke kolommen alleen wat die bewaking
    noemt; vóór een UPDATE alleen de status, en de overgangen van die tabel weigeren NULL. Bij de andere tabellen
    van ronde 1 weigert deel 10 NULL (``ROUND_1_NULL_GUARDS``) of laat NULL niets door
    (``HARMLESS_NULL_READS``). Komt er later een trigger of een kolom bij, dan houdt deze test dat bij.
    """
    guarded_tables = (*PRODUCTION_TABLES, "book_exports")
    round_1_guards = {trigger for trigger, _ in ROUND_1_NULL_GUARDS.values()}
    with closing(backend.db.connect()) as conn:
        for table in PRODUCTION_TABLES:
            assert guarded_columns(conn, table) == defaulted_columns(conn, table), table
        assert guarded_columns(conn, "book_exports") == ["kind", "fingerprint"]
        assert sorted(defaulted_columns(conn, "book_exports")) == [
            "created_by",
            "fingerprint",
            "is_archived",
            "kind",
            "note",
        ]
        for (event, table), (trigger, columns) in ROUND_1_NULL_GUARDS.items():
            assert round_1_guard(conn, trigger) == (event, table, columns), trigger
            assert set(columns) <= set(defaulted_columns(conn, table)), trigger
        read: dict[tuple[str, str], set[str]] = {}
        triggers = conn.execute("SELECT name, tbl_name, sql FROM sqlite_master WHERE type = 'trigger'").fetchall()
        # Alle triggers van de database, niet alleen die van 0006 en 0007: ook die van ronde 1 op haar eigen tabellen.
        assert {name for name, _, _ in triggers} > set(triggers_under_test())
        assert {"projects", "scenes", "images", "prompt_versions", "print_spec_versions", "export_attempts"} <= {
            table for _, table, _ in triggers
        }
        for name, table, sql in triggers:
            timing, event = re.match(r"CREATE TRIGGER \w+\s+(BEFORE|AFTER)\s+(INSERT|UPDATE|DELETE)\b", sql).groups()
            if timing != "BEFORE" or event == "DELETE" or name in round_1_guards:
                continue  # een trigger van deel 10 is zelf de bewaking
            if table in guarded_tables:
                guard, message = null_guard(table)
                if name == guard:
                    sql, count = re.subn(_guard_pattern(message), "", sql, count=1)  # de bewaking zelf telt niet
                    assert count == 1, name
            columns = set(re.findall(r"\bNEW\.(\w+)", sql)) & set(defaulted_columns(conn, table))
            if columns:
                read.setdefault((event, table), set()).update(columns)
        for (event, table), columns in read.items():
            if table not in guarded_tables:
                refused = set(ROUND_1_NULL_GUARDS.get((event, table), ("", []))[1])
                harmless = HARMLESS_NULL_READS.get((event, table), set())
                assert not refused & harmless, (event, table)
                assert columns == refused | harmless, (event, table, columns)
            elif event == "INSERT":
                assert columns <= set(guarded_columns(conn, table)), (table, columns)
            else:
                assert columns == {"status"}, (table, columns)
                transition = schema_sql(conn, "trigger", f"{table}_status_transition")
                assert "WHERE NEW.status IS NULL OR NOT (" in transition, table
    # Wat de triggers lezen (zo is zeker dat de zoektocht iets vindt), eerst bij de tabellen van ronde 1.
    assert read == {
        ("INSERT", "prompt_versions"): {"status"},
        ("INSERT", "print_spec_versions"): {"is_confirmed", "created_by"},
        ("UPDATE", "projects"): {"status", "is_archived"},
        ("UPDATE", "prompt_versions"): {"status"},
        ("UPDATE", "export_attempts"): {"status", "reasons"},
        ("INSERT", "production_jobs"): {"status"},
        ("INSERT", "production_steps"): {"scope", "status"},
        ("INSERT", "step_runs"): {"status"},
        ("INSERT", "provider_calls"): {
            "attempt_no",
            "status",
            "estimated_cost_micros",
            "is_fallback",
            "fallback_reason",
        },
        ("INSERT", "artifacts"): {"scope"},
        ("INSERT", "book_reviews"): {"feedback"},
        ("INSERT", "brand_masters"): {"status"},
        ("INSERT", "project_references"): {"status"},
        ("INSERT", "improvement_candidates"): {"status"},
        ("INSERT", "room_plates"): {"status"},
        ("INSERT", "book_exports"): {"kind", "fingerprint"},
        ("UPDATE", "production_jobs"): {"status"},
        ("UPDATE", "production_steps"): {"status"},
        ("UPDATE", "brand_masters"): {"status"},
        ("UPDATE", "project_references"): {"status"},
        ("UPDATE", "improvement_candidates"): {"status"},
        ("UPDATE", "room_plates"): {"status"},
    }


def project_in_status(conn: sqlite3.Connection, project_id: int, status: str) -> int:
    """Een project (nu 'draft') langs de toegestane stappen van migratie 0004 naar ``status``."""
    path = ("in_production", "in_review", "completed")
    for step in path[: path.index(status) + 1] if status in path else ():
        conn.execute("UPDATE projects SET status = ? WHERE id = ?", (step, project_id))
    return project_id


def outcome(conn: sqlite3.Connection, act: Callable[[], object], table: str) -> tuple[str | None, list[tuple]]:
    """Wat een opdracht oplevert (de melding of None, en daarna de rijen van ``table``); daarna teruggedraaid."""
    with undone(conn, "uitkomst"):
        message = refusal(act)
        after = table_rows(conn, table)
    return message, after


def test_round_1_rules_see_what_is_written(world: SimpleNamespace) -> None:
    """Bevinding N3 en de sweep over ronde 1: NULL slaat geen regel van 0004 of 0005 meer over (deel 10 van 0006).

    Op beide verbindingen:

    1. Elke status van een project en van een promptversie: SET status = NULL, met en zonder OR REPLACE, weigert met
       de melding van deel 10 en de rij blijft gelijk. Zonder die trigger (binnen de proef weg, zoals vóór deze
       herstelronde) nam UPDATE OR REPLACE het aan en stond de rij daarna in de begintoestand: een afgerond project
       was weer open (er kon weer een document bij) en een goedgekeurde promptversie weer experimenteel.
    2. Bevestigde maten van de drukker met de naam of de bevestiging NULL: geweigerd, en de tabel blijft gelijk.
       Zonder die trigger kwamen er bevestigde maten met een lege naam, die 0005 met een lege naam zelf weigert.
    3. De drie andere regels van ronde 1 die zo'n kolom lezen (``HARMLESS_NULL_READS``): met NULL komt er niets
       door wat met de standaardwaarde niet doorkomt. De database weigert NULL, of hij neemt met de standaardwaarde
       precies hetzelfde aan (dezelfde rijen).
    """
    w = world
    project = w.c.project
    assert list(taxonomy.PROJECT_STATUS_TRANSITIONS) == ["draft", "in_production", "in_review", "completed"]
    assert list(taxonomy.PROMPT_STATUS_TRANSITIONS) == ["experimental", "approved", "superseded", "rejected"]
    counted = dict.fromkeys(
        (
            "geweigerd",
            "zonder deel 10 naar de begintoestand",
            "zonder deel 10 al geweigerd door 0004",
            "NULL geweigerd",
            "gelijk aan de standaardwaarde",
        ),
        0,
    )
    for connect in (bare, probing):
        with connect(w.backend) as conn:
            # 1. De status van een project en van een promptversie.
            for table, statuses, message, initial in (
                ("projects", taxonomy.PROJECT_STATUS_TRANSITIONS, PROJECT_STATUS_NULL, "draft"),
                ("prompt_versions", taxonomy.PROMPT_STATUS_TRANSITIONS, PROMPT_STATUS_NULL, "experimental"),
            ):
                trigger, _ = ROUND_1_NULL_GUARDS[("UPDATE", table)]
                for status in statuses:
                    where = (connect.__name__, table, status)
                    with undone(conn):
                        if table == "projects":
                            row = project_in_status(conn, project, status)
                        else:
                            row = prompt_version(conn, project, status)
                        before = table_rows(conn, table)
                        for verb in ("UPDATE OR REPLACE", "UPDATE"):
                            act = partial(conn.execute, f"{verb} {table} SET status = NULL WHERE id = ?", (row,))
                            assert refusal(act) == message, (where, verb)
                            assert table_rows(conn, table) == before, (where, verb)
                            counted["geweigerd"] += 1
                        new_document = partial(rows.artifact, conn, project, "story_brief")
                        if status == "completed":
                            assert refusal(new_document) == LOCKED_DOCUMENT, where  # het slot zit er nog op
                        with undone(conn, "zonder"):
                            conn.execute(f"DROP TRIGGER {trigger}")
                            update = f"UPDATE OR REPLACE {table} SET status = NULL WHERE id = ?"
                            got = refusal(partial(conn.execute, update, (row,)))
                            if not statuses[status]:  # uit een eindtoestand vertrekt geen overgang: 0004 weigerde al
                                assert got == f"{table}: deze statusovergang is niet toegestaan", (where, got)
                                counted["zonder deel 10 al geweigerd door 0004"] += 1
                                continue
                            assert got is None, where
                            (now,) = conn.execute(f"SELECT status FROM {table} WHERE id = ?", (row,)).fetchone()
                            assert now == initial, where
                            if status != initial:
                                assert initial not in statuses[status], where  # geen toegestane overgang
                                counted["zonder deel 10 naar de begintoestand"] += 1
                            if status == "completed":
                                assert refusal(new_document) is None, where  # van het slot, zonder heropenen

            # 2. Bevestigde maten van de drukker: de naam en de bevestiging zijn nooit NULL.
            spec = "print_spec_versions"
            stored = "SELECT is_confirmed, created_by FROM print_spec_versions WHERE product_id = 'PROEF-PRODUCT'"
            for column, slipped in (("created_by", (1, "")), ("is_confirmed", (0, rows.TESTER))):
                for verb in ("INSERT OR REPLACE", "INSERT"):
                    where = (connect.__name__, column, verb)
                    with undone(conn):
                        before = table_rows(conn, spec)
                        act = partial(write_row, conn, verb, spec, print_spec(**{column: None}))
                        assert refusal(act) == SPEC_NULL, where
                        assert table_rows(conn, spec) == before, where
                        counted["geweigerd"] += 1
                        with undone(conn, "zonder"):
                            conn.execute("DROP TRIGGER print_spec_versions_no_null")
                            got = refusal(act)
                            if verb == "INSERT":
                                assert got == f"NOT NULL constraint failed: {spec}.{column}", (where, got)
                            else:
                                assert got is None, where
                                assert tuple(conn.execute(stored).fetchone()) == slipped, where
            with undone(conn):  # met een lege naam weigert 0005 zelf: precies wat NULL omzeilde
                empty_name = partial(write_row, conn, "INSERT", spec, print_spec(created_by=""))
                assert refusal(empty_name) == (
                    "print_spec_versions: bevestigde maten worden vastgelegd met de naam van wie ze bevestigde"
                )

            # 3. De andere regels van ronde 1 die zo'n kolom lezen: met NULL komt er niets door wat met de
            #    standaardwaarde niet doorkomt. Neemt de database NULL aan, dan neemt hij de standaardwaarde ook aan,
            #    met precies dezelfde rijen als resultaat.
            def no_more_than_the_default(act_null, act_default, table: str, where: tuple) -> None:
                by_null = outcome(conn, act_null, table)
                if by_null[0] is not None:
                    counted["NULL geweigerd"] += 1
                    return
                assert outcome(conn, act_default, table) == by_null, where
                counted["gelijk aan de standaardwaarde"] += 1

            # prompt_versions_no_replace leest de status van een nieuwe versie: NULL wordt 'experimental'.
            with undone(conn):
                approved = prompt_version(conn, project, "approved")
                (prompt,) = conn.execute("SELECT prompt_id FROM prompt_versions WHERE id = ?", (approved,)).fetchone()
                for version_no in (1, 2):  # 1 bestaat al (goedgekeurd), 2 is nieuw
                    values = {"prompt_id": prompt, "version_no": version_no, "text": "Nog een fictieve prompttekst"}
                    values["created_at"] = utc_now()
                    no_more_than_the_default(
                        partial(write_row, conn, "INSERT OR REPLACE", "prompt_versions", {**values, "status": None}),
                        partial(
                            write_row, conn, "INSERT OR REPLACE", "prompt_versions", {**values, "status": "experimental"}
                        ),
                        "prompt_versions",
                        (connect.__name__, "prompt_versions", version_no),
                    )
            # projects_status_fixed_while_archived leest is_archived: NULL wordt 0.
            for status, targets in taxonomy.PROJECT_STATUS_TRANSITIONS.items():
                for archived in (0, 1):
                    with undone(conn):
                        project_in_status(conn, project, status)
                        conn.execute("UPDATE projects SET is_archived = ? WHERE id = ?", (archived, project))
                        for change in ("", f", status = '{targets[0]}'"):
                            sql = f"UPDATE OR REPLACE projects SET is_archived = ?{change} WHERE id = ?"
                            no_more_than_the_default(
                                partial(conn.execute, sql, (None, project)),
                                partial(conn.execute, sql, (0, project)),
                                "projects",
                                (connect.__name__, "projects", status, archived, change),
                            )
            # export_attempts_closed_once leest status en reasons: NULL wordt 'open' en '[]'.
            with undone(conn):
                (completed,) = conn.execute("SELECT attempt_id FROM book_exports WHERE id = ?", (w.a.export,)).fetchone()
                attempts = {"completed": completed}
                for status in ("open", "blocked", "failed"):
                    attempt = {"project_id": project, "kind": "review", "status": "open", "created_by": rows.TESTER}
                    attempts[status] = rows.insert(conn, "export_attempts", {**attempt, "created_at": utc_now()})
                    if status != "open":
                        reasons = canonical_json([{"code": "proef", "where": "proef", "message": "fictieve reden"}])
                        conn.execute(
                            "UPDATE export_attempts SET status = ?, reasons = ?, closed_at = ? WHERE id = ?",
                            (status, reasons, utc_now(), attempts[status]),
                        )
                for status, attempt in attempts.items():
                    for column, default in (("status", "open"), ("reasons", "[]")):
                        sql = f"UPDATE OR REPLACE export_attempts SET {column} = ? WHERE id = ?"
                        no_more_than_the_default(
                            partial(conn.execute, sql, (None, attempt)),
                            partial(conn.execute, sql, (default, attempt)),
                            "export_attempts",
                            (connect.__name__, "export_attempts", status, column),
                        )
                close = "UPDATE OR REPLACE export_attempts SET status = 'blocked', reasons = ?, closed_at = ? WHERE id = ?"
                no_more_than_the_default(
                    partial(conn.execute, close, (None, utc_now(), attempts["open"])),
                    partial(conn.execute, close, ("[]", utc_now(), attempts["open"])),
                    "export_attempts",
                    (connect.__name__, "export_attempts", "afsluiten zonder reden"),
                )
    # Per verbinding: 8 + 8 statussen geweigerd met en zonder OR REPLACE en 4 maten. Zonder deel 10 gingen 3 + 1
    # statussen terug naar de begintoestand, langs een overgang die niet bestaat (in_production, in_review en
    # completed; approved), en weigerde 0004 NULL alleen in de eindtoestanden superseded en rejected; de
    # begintoestand zelf bleef gelijk. Van de 2 + 16 + 9 vergelijkingen weigert de database NULL 1 + 4 + 8 keer (een
    # bestaande versie; een gearchiveerd project dat van status wisselt; een afgesloten poging, een lege lijst
    # redenen bij een open poging, afsluiten zonder reden) en geeft NULL 1 + 12 + 1 keer precies wat de
    # standaardwaarde geeft.
    assert counted == {
        "geweigerd": 2 * 20,
        "zonder deel 10 naar de begintoestand": 2 * 4,
        "zonder deel 10 al geweigerd door 0004": 2 * 2,
        "NULL geweigerd": 2 * 13,
        "gelijk aan de standaardwaarde": 2 * 14,
    }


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
                # Een afgeronde uitvoering begon als lopende (migratie 0006); bij a.step loopt er al een.
                closed = rows.run(conn, free_running_step(conn, world), status=status)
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
        rows.room_plate(conn, "kitchen", "table", status="released")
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
    assert fresh.db.schema_version() == len(db_module.load_migrations()) >= 7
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


def test_applied_migrations_are_unchanged() -> None:
    """Een toegepaste migratie wordt nooit aangepast; de kamerplaten (0007) komen na de productie-engine (0006)."""
    migrations = db_module.load_migrations()
    texts = {migration.name: migration.sql.replace("\r\n", "\n") for migration in migrations[:6]}
    assert {name: sha256_text(text) for name, text in texts.items()} == EARLIER_MIGRATIONS
    assert migrations[5].name == MIGRATION_NAME
    assert (migrations[6].version, migrations[6].name) == (7, ROOM_PLATES_MIGRATION)
    # 105 uit bijlage A + 7 voor de begintoestand (herstel F1/F2) + 3 in deel 10 tegen NULL bij ronde 1 (herstel N3)
    assert len(triggers_of(MIGRATION_NAME)) == 115


def dump(conn: sqlite3.Connection) -> dict[str, list[tuple]]:
    names = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    return {name: [tuple(row) for row in conn.execute(f"SELECT rowid, * FROM {name} ORDER BY rowid")] for name in names}


def test_migration_0006_applies_to_a_database_of_round_1(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Een database van ronde 1 (schema 5) met een geëxporteerd boek: 0006 en 0007 voegen alleen iets toe."""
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
    # Nieuw: vijftien lege tabellen met elk een regel in de hulptabel van de bewaking.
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


def test_migration_0007_applies_to_a_database_of_round_4(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Een database van ronde 4 (schema 6) met een gevulde productie en een boek: 0007 voegt alleen een lege tabel toe.

    Ook een referentie die toevallig al FAMILY-PORTRAIT heette (vóór 0007 was dat een gewone sleutel, met elke rol en
    ook 'voorlopig') blijft precies zoals ze was. Pas haar volgende besluit volgt de nieuwe regel: alleen een mens.
    """
    migrations = db_module.load_migrations()
    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations[:6])
    old = Backend(data_dir)
    assert old.db.schema_version() == 6
    world = build_world(old, with_plates=False)
    book = old.projects.create("Lucas en de regenboog", "Fictief testproject")
    make_book(old, book, ("spread", "page"))
    first = core_export(old, book.id)
    with old.db.write() as conn:
        portrait = rows.project_reference(
            conn, world.a.project, "FAMILY-PORTRAIT", "object", world.a.ref_image, status="provisional"
        )
    assert old.check_integrity() == []
    with closing(sqlite3.connect(old.db.path)) as conn:
        before = dump(conn)

    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations)
    new = Backend(data_dir)
    assert new.db.schema_version() == len(migrations)
    assert (data_dir / "kinderboek.voor-migratie-0007.db").is_file()  # de kopie van vóór de migratie
    assert_whole(new)
    with closing(sqlite3.connect(new.db.path)) as conn:
        after = dump(conn)
    assert [row[1] for row in after.pop("schema_migrations")] == list(range(1, len(migrations) + 1))
    before.pop("schema_migrations")
    # Nieuw: één lege tabel, met haar regel in de hulptabel van de bewaking.
    assert after.pop("room_plates") == []
    watermarks_before, watermarks_after = before.pop("id_watermarks"), after.pop("id_watermarks")
    assert watermarks_after[: len(watermarks_before)] == watermarks_before
    assert [row[1:] for row in watermarks_after[len(watermarks_before) :]] == [("room_plates", 0)]
    assert after == before  # verder is geen rij gewijzigd of verdwenen
    assert all(before[table] for table in PRODUCTION_TABLES if table != "room_plates")  # en er stond echt iets in

    # Wat er al stond, werkt door: het boek, de productie en de merkmasters; en een kamerplaat kan er nu bij.
    exported = new.books.get_export(first.id)
    assert new.books.read_export(exported, "interior").startswith(b"%PDF-")
    second = core_export(new, book.id)
    assert (second.kind, second.id > first.id) == ("final", True)
    # Opbergen en terugzetten is geen besluit: dat kan nog gewoon, ook al staat er 'voorlopig, door de engine' bij.
    for archived in (True, False):
        assert new.references.set_reference_archived(portrait, archived, actor=rows.TESTER).is_archived is archived
    with probing(new) as conn:
        rows.call(conn, world.a.run, role="na-de-migratie")
        assert refusal(lambda: rows.room_plate(conn, "living_room", "whole", **world.masters.file)) == (
            "room_plates: dit bestand is al een merkmaster; één beeld kan niet allebei zijn"
        )
        assert rows.room_plate(conn, "living_room", "whole", status="released") == 1
        decide = "UPDATE project_references SET status = 'rejected', decided_by = ?, decided_at = ? WHERE id = ?"
        with undone(conn):
            assert refusal(lambda: conn.execute(decide, (rows.RUNNER, utc_now(), portrait))) == (
                "project_references: over het gezinsportret beslist alleen een mens, nooit de engine"
            )
        conn.execute(decide, (rows.TESTER, utc_now(), portrait))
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


def test_canonical_json_converts_only_what_its_docstring_names() -> None:
    """Bevinding F6: de docstring van ``canonical_json`` noemt elke stille omzetting, en haar voorbeelden kloppen.

    Het gedrag blijft dat van ontwerp §4.1; deze test legt het vast. Verandert het, dan klopt de docstring
    niet meer en faalt deze test.
    """
    # De voorbeelden in de docstring draaien als doctest (een docstring zonder voorbeelden telt niet mee).
    found = [test for test in doctest.DocTestFinder().find(canonical) if test.name.endswith(".canonical_json")]
    assert [len(test.examples) for test in found] == [5]
    outcome = doctest.DocTestRunner(optionflags=doctest.REPORT_NDIFF).run(found[0])
    assert (outcome.failed, outcome.attempted) == (0, 5)

    # De drie stille omzettingen. 1: een sleutel die geen tekst is, wordt tekst (gesorteerd zoals hij was).
    assert canonical_json({1: "x"}) == canonical_json({"1": "x"}) == '{"1":"x"}'
    assert sha256_json({1: "x"}) == sha256_json({"1": "x"})
    assert [canonical_json({key: 0}) for key in (2.5, True, False, None)] == [
        '{"2.5":0}', '{"true":0}', '{"false":0}', '{"null":0}'
    ]
    assert canonical_json({10: "a", 9: "b"}) == '{"9":"b","10":"a"}'
    assert canonical_json({"10": "a", "9": "b"}) == '{"10":"a","9":"b"}'
    assert canonical_json({"é": 1, "a": 2, "Z": 3}) == '{"Z":3,"a":2,"é":1}'  # tekst op de volgorde van Unicode
    # 2: een tuple wordt een lijst, ook een NamedTuple (de namen van de velden vallen weg).
    assert canonical_json((1, (2, 3))) == canonical_json([1, [2, 3]]) == "[1,[2,3]]"
    assert canonical_json(namedtuple("Point", "x y")(1, 2)) == "[1,2]"

    # 3: een subklasse van str, int of float wordt de gewone waarde (een eigen __str__ of __repr__ telt niet).
    class Size(enum.IntEnum):
        SMALL = 1

    class Kind(enum.StrEnum):
        BOOK = "boek"

    assert canonical_json({Kind.BOOK: [Size.SMALL]}) == '{"boek":[1]}'

    class Shouting(str):
        def __str__(self) -> str:
            return "ANDERS"

        def __repr__(self) -> str:
            return "ANDERS"

    class Counted(int):
        def __repr__(self) -> str:
            return "nul"

    class Rounded(float):
        def __repr__(self) -> str:
            return "3"

    assert canonical_json([Shouting("echt"), Counted(7), Rounded(2.5)]) == '["echt",7,2.5]'
    assert canonical_json({Counted(3): Shouting("x")}) == '{"3":"x"}'

    # Van een subklasse van dict, list of tuple schrijft json wat haar eigen items() of __iter__ oplevert (gevonden
    # bij de tweede herstelronde: de docstring zei eerst dat elke subklasse de gewone waarde wordt); zonder eigen
    # versie is dat de gewone waarde.
    doc = " ".join(canonical.canonical_json.__doc__.split())
    assert (
        "Van een subklasse van ``dict``, ``list`` of ``tuple`` schrijft ``json`` wat haar eigen ``items()`` of"
        " ``__iter__`` oplevert; zonder eigen versie daarvan is dat de gewone waarde."
    ) in doc

    class OwnItems(dict):
        def items(self):
            return [("x", 1)]

    class OwnList(list):
        def __iter__(self):
            return iter([9])

    class OwnTuple(tuple):
        def __iter__(self):
            return iter([8])

    assert (canonical_json(OwnItems(a=2)), canonical_json(OwnList([1, 2])), canonical_json(OwnTuple((1, 2)))) == (
        '{"x":1}',
        "[9]",
        "[8]",
    )
    assert canonical_json(OrderedDict(b=1, a=2)) == canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}'

    # Wat een fout geeft.
    loop: list[object] = []
    loop.append(loop)
    for value in (
        {1, 2}, b"x", date(2026, 1, 1), Decimal("1.5"), object(), {(1, 2): 3},
        {1: "a", "b": 2}, {None: 1, "a": 2}, {None: 1, 2: 3},
    ):
        with pytest.raises(TypeError):
            canonical_json(value)
    for value in (float("nan"), float("inf"), float("-inf"), {float("nan"): 1}, {"x": [float("inf")]}, loop):
        with pytest.raises(ValueError):
            canonical_json(value)


def test_canonical_json_names_every_error_it_gives() -> None:
    """Bevinding M1 van de controle van de herstelronde: de docstring noemde niet elke ``ValueError``.

    Een geheel getal met meer cijfers dan Python als tekst wil schrijven (standaard 4300) gaf een
    ``ValueError`` die de docstring niet noemde (``canonical_json(10 ** 5000)``). Nu noemt hij die, en ook de
    ``RecursionError`` van te diep geneste lijsten en de ``UnicodeEncodeError`` van een losse surrogaat bij
    het hashen. Deze test legt elk van die gevallen vast.
    """
    doc = " ".join(canonical.canonical_json.__doc__.split())
    for phrase in (
        "een geheel getal met meer cijfers dan Python als tekst wil schrijven (ook als sleutel; standaard meer"
        " dan 4300 cijfers, in te stellen met ``sys.set_int_max_str_digits``)",
        "Een ``RecursionError`` geeft: lijsten of dicts die dieper in elkaar zitten dan Python aankan.",
        "daarvan maken ``sha256_text`` en ``sha256_json`` geen hash, maar een ``UnicodeEncodeError`` (ook een"
        " ``ValueError``)",
    ):
        assert phrase in doc, phrase

    limit = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(4300)  # de standaard van Python; elders in het proces kan hij anders staan
    try:
        assert canonical_json(10**4299) == "1" + "0" * 4299  # 4300 cijfers: dat kan nog
        assert canonical_json(-(10**4299)) == "-1" + "0" * 4299  # het minteken telt niet mee
        assert canonical_json({10**4299: 1}) == '{"1' + "0" * 4299 + '":1}'
        for value in (10**4300, -(10**4300), 10**5000, {10**4300: 1}, {"x": [10**4300]}):
            with pytest.raises(ValueError, match=r"^Exceeds the limit \(4300 digits\) for integer string conversion"):
                canonical_json(value)
    finally:
        sys.set_int_max_str_digits(limit)

    deep: list[object] = []
    for _ in range(200_000):
        deep = [deep]
    with pytest.raises(RecursionError):
        canonical_json(deep)

    assert canonical_json("\ud800") == '"\ud800"'  # tekst gaat erin zoals hij is
    for hashing in (sha256_text, sha256_json):
        with pytest.raises(UnicodeEncodeError):
            hashing("\ud800")
    assert issubclass(UnicodeEncodeError, ValueError)


def test_helper_evidence_has_the_shape_of_the_design(world: SimpleNamespace) -> None:
    """Bevinding F5: het bewijs dat de rijbouwers vastleggen, heeft de vorm van ontwerp §2.2.

    ``[{"test": str, "result": "passed"|"failed", "commit": str?, "note": str?}]``. De database controleert
    alleen dat het JSON is en (bij 'released') niet leeg; tests die deze bouwers overnemen, leren zo de
    vorm van het ontwerp.
    """
    with probing(world.backend) as conn:
        released = rows.improvement(conn, world.a.project, status="released")
        (stored,) = conn.execute(
            "SELECT test_evidence FROM improvement_candidates WHERE id = ?", (released,)
        ).fetchone()
    evidence = json.loads(stored)
    assert isinstance(evidence, list) and evidence
    for item in evidence:
        assert {"test", "result"} <= set(item) <= {"test", "result", "commit", "note"}, item
        assert isinstance(item["test"], str) and item["test"].strip(), item
        assert item["result"] in ("passed", "failed"), item
        assert all(isinstance(item[key], str) for key in ("commit", "note") if key in item), item
