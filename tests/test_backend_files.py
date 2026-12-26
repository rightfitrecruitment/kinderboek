"""Back-up, terugzetten en controle met de bestanden en verwijzingen van de productie-engine (ontwerp §4.2).

Een merkmaster, een kamerplaat (migratie 0007) en het beeld in het antwoord van een aanroep staan in dezelfde
bestandsopslag als de afbeeldingen. ``create_backup`` neemt ze mee, ``restore_backup`` zet ze terug en
``check_integrity`` meldt een ontbrekend, beschadigd of ongeldig bestand (bevinding S0-F7). Een back-up van vóór
de kamerplaten blijft te controleren en terug te zetten. Een verwijzing van een nieuwe tabel naar iets
van een ander project wordt gemeld, ook als hij buiten de bewaking om is geschreven. En ``Backend`` heeft de
productie en de luie eigenschappen ``artifacts``, ``ledger``, ``decisions``, ``improvements``, ``intake``,
``references``, ``rooms`` en ``qa``.

Sinds de integratie van ronde 4 komen merkmasters, inzendingen, documenten, uitkomsten van controles,
referenties, review-PDF's en beoordelingen van de echte services. Wat nog van een later pakket moet komen (een
aanroep afronden: EF; een verbeterkandidaat: E-FB), maakt hier een kleine nep met gewone SQL
(``tests/schema_rows.py``); bij elke nep staat wat hem vervangt. Alle gegevens en beelden zijn
fictief (effen gekleurde vlakken). Er gaat niets over het netwerk.
"""

from __future__ import annotations

import importlib.util
import io
import json
import re
import sqlite3
import sys
import types
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

import schema_rows as rows
from kinderboek.core import Backend
from kinderboek.core import db as db_module
from kinderboek.core.backend import _PRODUCTION_CROSS_PROJECT_CHECKS
from kinderboek.core.db import utc_now
from kinderboek.core.filestore import StoredFile
from kinderboek.core.production import ProductionService
from kinderboek.core.qa import QAFinding
from test_production import BOOK_V1, HUMAN, RUNNER, finish, new_job, new_project, review_pdf, start, submit, take

MASTER_COLOR = "#2f6f4f"
RESPONSE_COLOR = "#c9a227"
PLATE_COLOR = "#8a9a80"
#: Waarom een bestand niet in de back-up zit (``backend._NOT_SAVED_REASONS``).
NOT_THERE = "het ontbrak al in de gegevensmap toen de back-up werd gemaakt"
NOT_OF_THIS_JOB = "die niet bij de productie van dit document hoort"


def png(color: str, size: tuple[int, int] = (40, 30)) -> bytes:
    """Een klein, effen proefbeeld (fictief)."""
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, "PNG")
    return buffer.getvalue()


def add_master(backend: Backend, stored: StoredFile, key: str = "STYLE-FICTIEF") -> int:
    """Een merkmaster met een echt bestand in de opslag, via de echte ``ReferenceService.import_master`` (C2).

    Tot de integratie van ronde 4 was dit een SQL-insert (nep van C2). De import slaat dezelfde bytes op onder
    dezelfde hash als ``stored``.
    """
    data = backend.files.path(stored.sha256, stored.ext).read_bytes()
    master = backend.references.import_master(
        key, "style_master", data, "master.png", source_note="Fictief proefbeeld (test)", imported_by=HUMAN
    )
    assert (master.sha256, master.file_ext) == (stored.sha256, stored.ext)
    return master.id


def add_plate(backend: Backend, view: str = "whole", color: str = PLATE_COLOR) -> int:
    """Een vrijgegeven kamerplaat van 2 op 1, via de echte ``RoomPlateService`` (een effen vlak, geen echte kamer)."""
    plate = backend.rooms.import_plate(
        "living_room", view, "day", png(color, (80, 40)), "kamer.png",
        source_note="Fictief proefbeeld (test)", imported_by=HUMAN,
    )
    return backend.rooms.release_plate(plate.id, released_by=HUMAN).id


def add_image_call(backend: Backend, stored: StoredFile) -> int:
    """Een gelukte beeldaanroep (nep, in een proefproductie) met het beeld van het antwoord in de opslag.

    Er komt ook een tekstaanroep zonder bestand bij: die hoort niet in de back-up.
    INTEGRATIE (ronde 5, EF): vervang deze nep door core/ledger.py (LedgerService.start_call/finish_call).
    """
    job = take(backend, new_job(backend))
    run = start(backend, job, "scene_art", "cover")
    with backend.db.write() as conn:
        rows.call(conn, run.id, status="succeeded")
        call_id = rows.call(
            conn,
            run.id,
            role="illustrator",
            kind="image",
            idempotency_key=f"uitvoering-{run.id}:omslag",
            status="succeeded",
            response_sha256=stored.sha256,
            response_ext=stored.ext,
            response_bytes=stored.byte_size,
        )
    finish(backend, run)
    return call_id


def event_count(backend: Backend) -> int:
    with backend.db.read() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM events").fetchone()[0])


@contextmanager
def guards_off(backend: Backend) -> Iterator[sqlite3.Connection]:
    """Schrijf buiten alle bewaking om: alle triggers weg, en daarna precies zo terug.

    Zo zag een database eruit die buiten de services om werd beschreven (een verbinding met de triggers uit,
    zie de kop van migratie 0003). Vreemde sleutels blijven aan: elke verwijzing wijst naar iets dat bestaat.
    """
    with closing(sqlite3.connect(backend.db.path, isolation_level=None)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")
        triggers = conn.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger' ORDER BY rowid").fetchall()
        for trigger in triggers:
            conn.execute(f'DROP TRIGGER "{trigger["name"]}"')
        yield conn
        for trigger in triggers:
            conn.execute(trigger["sql"])
        conn.execute("COMMIT")


# ----------------------------------------------------------------------------
# Back-up en terugzetten
# ----------------------------------------------------------------------------


def test_backup_restore_includes_ledger_and_master_files(backend: Backend, tmp_path: Path) -> None:
    master_file = backend.files.put_image(png(MASTER_COLOR))
    response_file = backend.files.put_image(png(RESPONSE_COLOR))
    master_id = add_master(backend, master_file)
    call_id = add_image_call(backend, response_file)
    assert backend.check_integrity() == []

    # De back-up neemt beide bestanden mee (en verder niets: geen afbeeldingen, geen tekstaanroep).
    events_before = event_count(backend)
    report = backend.create_backup()
    assert report.ok, report.problems
    assert report.file_count == 2 and report.file_bytes == master_file.byte_size + response_file.byte_size
    manifest = json.loads((report.path / "manifest.json").read_text(encoding="utf-8"))
    assert sorted(entry["sha256"] for entry in manifest["files"]) == sorted([master_file.sha256, response_file.sha256])
    assert manifest["not_saved"] == [] and manifest["row_counts"]["brand_masters"] == 1
    assert Backend.verify_backup(report.path) == []
    # Een back-up schrijft bewust geen logregel (besluit van de eigenaar), ook niet met grootboek en masters.
    backend.backup_database()
    assert event_count(backend) == events_before

    # Terugzetten: de bestanden staan er weer, nagerekend, en de controle is schoon.
    restored = Backend.restore_backup(report.path, tmp_path / "teruggezet")
    assert restored.ok, (restored.backup_problems, restored.problems)
    assert (restored.file_count, restored.file_bytes) == (2, report.file_bytes)
    copy = Backend(restored.data_dir)
    assert copy.files.check(master_file.sha256, master_file.ext) == "ok"
    assert copy.files.check(response_file.sha256, response_file.ext) == "ok"
    assert copy.check_integrity() == []

    # Ontbreekt het bestand van de master, dan zegt de back-up dat, en de controle na het terugzetten ook.
    backend.files.path(master_file.sha256, master_file.ext).unlink()
    incomplete = backend.create_backup()
    assert incomplete.file_count == 1
    assert incomplete.problems == (f"Bestand van merkmaster #{master_id} zit niet in de back-up: {NOT_THERE}.",)
    partial = Backend.restore_backup(incomplete.path, tmp_path / "half")
    assert partial.backup_problems == incomplete.problems
    assert partial.problems == (f"Bestand van merkmaster #{master_id} ontbreekt.",)
    assert Backend(partial.data_dir).files.check(response_file.sha256, response_file.ext) == "ok"

    # Hersteld met precies dezelfde bytes: weer compleet.
    assert backend.files.put_image(png(MASTER_COLOR)).sha256 == master_file.sha256
    assert backend.check_integrity() == []
    assert backend.create_backup().ok
    assert call_id > 0


def test_backup_restore_includes_the_files_of_room_plates(backend: Backend, tmp_path: Path) -> None:
    """Een kamerplaat hoort bij geen project en staat in geen boek: juist daarom moet de back-up haar zelf noemen."""
    plate = backend.rooms.get_plate(add_plate(backend))
    other = backend.rooms.get_plate(add_plate(backend, "sofa_front", "#8b9b81"))
    events_before = event_count(backend)
    report = backend.create_backup()
    assert report.ok, report.problems
    assert (report.file_count, report.file_bytes) == (2, plate.byte_size + other.byte_size)
    manifest = json.loads((report.path / "manifest.json").read_text(encoding="utf-8"))
    assert sorted(entry["sha256"] for entry in manifest["files"]) == sorted([plate.sha256, other.sha256])
    assert manifest["not_saved"] == [] and manifest["row_counts"]["room_plates"] == 2
    assert Backend.verify_backup(report.path) == []
    assert event_count(backend) == events_before  # een back-up schrijft bewust geen logregel

    restored = Backend.restore_backup(report.path, tmp_path / "teruggezet")
    assert restored.ok, (restored.backup_problems, restored.problems)
    copy = Backend(restored.data_dir)
    assert copy.rooms.plates() == backend.rooms.plates()  # elke versie, met wie en wanneer
    assert copy.rooms.plate_bytes(copy.rooms.released_plate("LIVING-ROOM-WHOLE-DAY")) == png(PLATE_COLOR, (80, 40))
    assert copy.check_integrity() == []

    # Beschadigd in de back-up: het narekenen noemt de kamerplaat, en er wordt niets kapots teruggezet.
    (report.path / "files" / plate.sha256[:2] / f"{plate.sha256}.png").write_bytes(b"kapot")
    damaged = f"Bestand van kamerplaat #{plate.id} is beschadigd in de back-up (hash klopt niet)."
    assert Backend.verify_backup(report.path) == [damaged]
    partial = Backend.restore_backup(report.path, tmp_path / "half")
    assert partial.backup_problems == (damaged,) and partial.file_count == 1
    assert partial.problems == (f"Bestand van kamerplaat #{plate.id} ontbreekt.",)

    # Ontbreekt het bestand al in de gegevensmap, dan zegt een nieuwe back-up dat.
    backend.files.path(other.sha256, other.file_ext).unlink()
    incomplete = backend.create_backup()
    assert incomplete.file_count == 1
    assert incomplete.problems == (f"Bestand van kamerplaat #{other.id} zit niet in de back-up: {NOT_THERE}.",)


def test_database_and_backup_of_before_the_room_plates_keep_working(
    data_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Schema 6 (ronde 4) en een back-up daarvan: controleren, bijwerken naar 0007 en de oude back-up terugzetten.

    De back-up van vóór het bijwerken is het vangnet: hij moet daarna nog steeds in orde zijn, en na het terugzetten
    krijgt hij vanzelf ook de nieuwe tabel.
    """
    migrations = db_module.load_migrations()
    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations[:6])
    old = Backend(data_dir)
    project = old.projects.create("Mila en de verdwenen ster", "Fictief testproject")
    picture = old.images.import_reference(project.id, png("#aa3333"), "mila.png", title="Mila (fictief)")
    master_file = old.files.put_image(png(MASTER_COLOR))
    with old.db.write() as conn:
        # Met gewone SQL: de import van een master kijkt ook naar de kamerplaten, en die tabel is er hier nog niet.
        master_id = rows.brand_master(
            conn, "STYLE-FICTIEF", "style_master", status="released", sha256=master_file.sha256, file_ext="png",
            byte_size=master_file.byte_size, width=master_file.width, height=master_file.height,
        )
    assert old.db.schema_version() == 6
    # De controle en de back-up kennen de tabel, maar vragen er niet naar als ze er (nog) niet is.
    assert old.check_integrity() == []
    before = old.create_backup()
    assert before.ok and (before.schema_version, before.file_count) == (6, 2)
    assert "room_plates" not in before.row_counts

    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations)
    new = Backend(data_dir)
    assert new.db.schema_version() == len(migrations) >= 7
    assert new.check_integrity() == [] and new.rooms.plates() == []
    assert (new.images.get(picture.id), new.references.get_master(master_id).status) == (picture, "released")
    plate_id = add_plate(new)
    after = new.create_backup()
    assert after.ok and (after.schema_version, after.file_count) == (len(migrations), 3)

    # De oude back-up: nog steeds in orde, en terug te zetten. De teruggezette map krijgt 0007 erbij.
    assert Backend.verify_backup(before.path) == []
    restored = Backend.restore_backup(before.path, tmp_path / "van-voor-0007")
    assert restored.ok, (restored.backup_problems, restored.problems)
    copy = Backend(restored.data_dir)
    assert copy.db.schema_version() == len(migrations)
    assert copy.rooms.plates() == [] and copy.images.get(picture.id) == picture
    assert copy.references.get_master(master_id).sha256 == master_file.sha256
    assert add_plate(copy) == plate_id  # en er kan gewoon een kamerplaat bij
    assert copy.check_integrity() == []


# ----------------------------------------------------------------------------
# De controle: bestanden
# ----------------------------------------------------------------------------


def test_check_integrity_reports_missing_response_file(backend: Backend) -> None:
    response_file = backend.files.put_image(png(RESPONSE_COLOR))
    master_file = backend.files.put_image(png(MASTER_COLOR))
    call_id = add_image_call(backend, response_file)
    master_id = add_master(backend, master_file)
    assert backend.check_integrity() == []

    response_path = backend.files.path(response_file.sha256, response_file.ext)
    response_path.unlink()
    assert backend.check_integrity() == [f"Bestand van het antwoord van aanroep #{call_id} ontbreekt."]
    response_path.write_bytes(png("#000000"))  # andere bytes onder dezelfde naam
    assert backend.check_integrity() == [
        f"Bestand van het antwoord van aanroep #{call_id} is beschadigd (hash klopt niet)."
    ]
    response_path.unlink()
    backend.files.put_image(png(RESPONSE_COLOR))  # hersteld met precies dezelfde bytes
    assert backend.check_integrity() == []

    backend.files.path(master_file.sha256, master_file.ext).unlink()
    assert backend.check_integrity() == [f"Bestand van merkmaster #{master_id} ontbreekt."]
    backend.files.put_image(png(MASTER_COLOR))
    assert backend.check_integrity() == []

    # De proef van bevinding S0-F7: een master met een hash zonder bestand, en een extensie met een punt
    # (de opslag kent "png", nooit ".png"): een ongeldige verwijzing. En een master zonder bestand.
    with backend.db.write() as conn:
        probe_id = rows.brand_master(conn, "STYLE-PROEF", "style_master", sha256="ab" * 32, file_ext=".png")
        missing_id = rows.brand_master(conn, "LAYOUT-PROEF", "layout_master", sha256="cd" * 32, file_ext="png")
    assert backend.check_integrity() == [
        f"Bestand van merkmaster #{probe_id}: de database bevat een ongeldige bestandsverwijzing.",
        f"Bestand van merkmaster #{missing_id} ontbreekt.",
    ]
    report = backend.create_backup()
    assert report.problems == (
        f"Bestand van merkmaster #{probe_id}: de database bevat een ongeldige bestandsverwijzing.",
        f"Bestand van merkmaster #{missing_id} zit niet in de back-up: {NOT_THERE}.",
    )


def test_check_integrity_reports_the_file_of_a_room_plate(backend: Backend) -> None:
    """Ontbrekend, beschadigd, of een verwijzing die geen bestand kan zijn: de controle noemt de kamerplaat."""
    plate = backend.rooms.get_plate(add_plate(backend))
    assert backend.check_integrity() == []
    path = backend.files.path(plate.sha256, plate.file_ext)
    path.unlink()
    assert backend.check_integrity() == [f"Bestand van kamerplaat #{plate.id} ontbreekt."]
    path.write_bytes(png("#000000"))  # andere bytes onder dezelfde naam
    assert backend.check_integrity() == [f"Bestand van kamerplaat #{plate.id} is beschadigd (hash klopt niet)."]
    path.unlink()
    backend.files.put_image(png(PLATE_COLOR, (80, 40)))  # hersteld met precies dezelfde bytes
    assert backend.check_integrity() == []

    # Een rij die buiten de service om is geschreven: een extensie met een punt, en een hash zonder bestand.
    with backend.db.write() as conn:
        probe_id = rows.room_plate(conn, "kitchen", "table", sha256="ab" * 32, file_ext=".png")
        missing_id = rows.room_plate(conn, "bathroom", "mirror", sha256="cd" * 32)
    assert backend.check_integrity() == [
        f"Bestand van kamerplaat #{probe_id}: de database bevat een ongeldige bestandsverwijzing.",
        f"Bestand van kamerplaat #{missing_id} ontbreekt.",
    ]
    report = backend.create_backup()
    assert report.problems == (
        f"Bestand van kamerplaat #{probe_id}: de database bevat een ongeldige bestandsverwijzing.",
        f"Bestand van kamerplaat #{missing_id} zit niet in de back-up: {NOT_THERE}.",
    )


def test_check_integrity_reports_reference_to_image_of_other_project(backend: Backend) -> None:
    """De proef van bevinding S0-F7: een projectreferentie van A met een beeld van B, buiten de bewaking om."""
    mila = backend.projects.create("Fictief project A", "Fictief testproject")
    noor = backend.projects.create("Fictief project B", "Fictief testproject")
    backend.images.import_reference(mila.id, png("#aa3333"), "a.png", title="Proefbeeld A (fictief)")
    image_b = backend.images.import_reference(noor.id, png("#3333aa"), "b.png", title="Proefbeeld B (fictief)")
    assert backend.check_integrity() == []
    with guards_off(backend) as conn:
        reference_id = rows.project_reference(conn, mila.id, "HELD-MILA", "character", image_b.id)
    assert backend.check_integrity() == [
        f"Projectreferentie {reference_id} gebruikt afbeelding #{image_b.id} van een ander project."
    ]


# ----------------------------------------------------------------------------
# De controle: elke verwijzing naar een ander project
# ----------------------------------------------------------------------------


def side(backend: Backend, title: str, color: str) -> SimpleNamespace:
    """Een project met van alles wat de nieuwe tabellen aan elkaar koppelen, zoals het hoort.

    Sinds de integratie van ronde 4 via de echte services: de inzending (C2, ``new_project``), de review-PDF en
    de beoordeling van het boek (L2), de documenten (CTX ``artifacts.save``), de uitkomsten en het oordeel (C2
    ``qa``) en de referentie (C2 ``references``). INTEGRATIE (ronde 5, EF): de aanroepen zijn nog een nep met
    gewone SQL; vervang ze door core/ledger.py (``LedgerService.start_call``/``finish_call``). INTEGRATIE (ronde
    6, E-FB): de verbeterkandidaat ook; vervang hem door core/improvements.py (``ImprovementService``).
    """
    project = backend.projects.get(new_project(backend, title))
    entity = backend.bible.create_entity(project.id, "character", "Mila", {"hair": "bruine krullen"})
    scene = backend.scenes.create(project.id, "Scène 1 (fictief)", "Fictieve tekst.")
    image = backend.images.import_reference(project.id, png(color), "proef.png", title="Proefbeeld (fictief)")
    issue = backend.reviews.add_issue(image.id, "character", "low", "Fictieve fout.")
    job = take(backend, new_job(backend, project.id))
    run = start(backend, job)
    config_id = backend.production.latest_config(job.id).id
    review_pdf(backend, project.id)
    review_id = judge_with_job(backend, project.id, job.id)
    backend.production.ensure_steps(job.id, [("scene_art", f"scene:{scene.id}"), ("feedback", f"review:{review_id}")],
                                    actor=RUNNER)
    with backend.db.write() as conn:  # INTEGRATIE (ronde 5, EF): aanroepen via LedgerService
        call_id = rows.call(conn, run.id, status="succeeded")
        failed_id = rows.call(conn, run.id, role="checker", status="failed", failure_kind="temporary")
        rows.call(
            conn, run.id, role="checker", fallback_of_call_id=failed_id, requested_model="mock-tekst-2",
            status="succeeded",
        )

    def document(kind: str, scope: str = "") -> int:
        return backend.artifacts.save(
            project.id, kind, {"fictief": f"{kind} {scope}".strip()}, basis="simulated", is_mock=True, scope=scope,
            job_id=job.id, step_run_id=run.id, actor=RUNNER,
        ).id

    artifact_id = document("personalization_analysis")
    document("scene_brief", f"scene:{scene.id}")
    document("image_qa_report", f"image:{image.id}")
    document("feedback_analysis", f"review:{review_id}")
    recorded = backend.qa.record_results(
        project.id,
        run.id,
        [QAFinding(rule_id="VQA-FACE", rule_version="1", level="individual", target_type="image",
                   outcome="finding", basis="simulated", is_mock=True, severity="reject", category="character",
                   observed="Fictief: het gezicht wijkt af", image_id=image.id, scene_id=scene.id,
                   artifact_id=artifact_id, provider_call_id=call_id)],
        reviewer=RUNNER,
    )
    (qa_result,) = recorded.results
    backend.qa.add_label(project.id, "confirmed", reviewer=HUMAN, qa_result_id=qa_result.id)
    backend.references.add_reference(project.id, "HELD-MILA", "character", image.id, is_mock=False,
                                     entity_id=entity.id, actor=HUMAN)
    with backend.db.write() as conn:  # INTEGRATIE (ronde 6, E-FB): verbeterkandidaat via ImprovementService
        rows.improvement(conn, project.id, book_review_id=review_id)
    return SimpleNamespace(
        project=project.id, entity=entity.id, scene=scene.id, image=image.id, issue=issue.id, job=job.id,
        submission=job.submission_id, config=config_id, step=run.step_id, run=run.id, call=call_id,
        artifact=artifact_id, qa=qa_result.id, review=review_id,
    )


def judge_with_job(backend: Backend, project_id: int, job_id: int) -> int:
    """Een goedkeuring van de nieuwste review-PDF door een mens, bij deze productie (echte ``record_review``, L2)."""
    review = next(export for export in backend.books.list_exports(project_id) if export.kind == "review")
    return backend.books.record_review(project_id, "approved", review.fingerprint, HUMAN, job_id=job_id).id


def test_check_integrity_reports_every_production_link_between_projects(backend: Backend) -> None:
    a = side(backend, "Fictief project A", "#aa3333")
    b = side(backend, "Fictief project B", "#3333aa")
    c = backend.projects.create("Fictief project C", "Fictief testproject").id
    d = new_project(backend, "Fictief project D")  # via de intake (C2), dus met een inzending
    d_submission = submit(backend, d)
    # Alles hoort bij zijn eigen project: geen enkele melding (ook geen onterechte).
    assert backend.check_integrity() == []

    now = utc_now()
    expected: list[str] = []
    with guards_off(backend) as conn:

        def job_row(project_id: int, submission_id: int, **columns: object) -> int:
            values = {"project_id": project_id, "submission_id": submission_id, "mode": "mock", "created_by": HUMAN,
                      "created_at": now, "updated_at": now, **columns}
            return rows.insert(conn, "production_jobs", values)

        def step_row(job_id: int, step_key: str, scope: str = "") -> int:
            return rows.step(conn, job_id, step_key, direct=True, project_id=a.project, scope=scope)

        def run_row(step_id: int, run_no: int, config_id: int) -> int:
            return rows.run(conn, step_id, direct=True, job_id=a.job, project_id=a.project, run_no=run_no,
                            job_config_id=config_id, status="succeeded")

        def call_row(step_run_id: int, job_id: int, config_id: int, **columns: object) -> int:
            return rows.call(conn, step_run_id, direct=True, project_id=a.project, job_id=job_id,
                             job_config_id=config_id, **columns)

        def artifact_row(kind: str, **columns: object) -> int:
            return rows.artifact(conn, a.project, kind, **columns)

        # De productie, haar stappen en uitvoeringen.
        bad = job_row(c, b.submission)
        expected.append(f"Productie {bad} hoort bij inzending {b.submission} van een ander project.")
        bad = job_row(d, d_submission, supersedes_job_id=b.job)
        expected.append(f"Productie {bad} vervangt productie {b.job} van een ander project.")
        bad = step_row(b.job, "layout")
        expected.append(f"Stap {bad} hoort bij productie {b.job} van een ander project.")
        bad = step_row(a.job, "scene_art", f"scene:{b.scene}")
        expected.append(f"Stap {bad} gaat over scène {b.scene}, die niet bestaat of bij een ander project hoort.")
        bad = step_row(a.job, "prompt_compile", "scene:999999")
        expected.append(f"Stap {bad} gaat over scène 999999, die niet bestaat of bij een ander project hoort.")
        bad = step_row(a.job, "feedback", f"review:{b.review}")
        expected.append(
            f"Stap {bad} gaat over beoordeling {b.review}, die niet bestaat of bij een ander project hoort."
        )
        bad = run_row(b.step, 99, a.config)
        expected.append(f"Uitvoering {bad} hoort bij stap {b.step} van een andere productie of een ander project.")
        bad = run_row(a.step, 98, b.config)
        expected.append(f"Uitvoering {bad} gebruikt instellingenversie {b.config} van een andere productie.")

        # Aanroepen.
        bad = call_row(b.run, b.job, b.config)
        expected.append(f"Aanroep #{bad} hoort bij productie {b.job} van een ander project.")
        bad = call_row(b.run, a.job, a.config)
        expected.append(f"Aanroep #{bad} hoort bij uitvoering {b.run} van een andere productie.")
        bad = call_row(a.run, a.job, b.config)
        expected.append(f"Aanroep #{bad} gebruikt instellingenversie {b.config} van een andere productie.")
        reason = {"reason_kind": "temporary", "from_model": "mock-tekst-1", "to_model": "mock-tekst-2"}
        bad = call_row(a.run, a.job, a.config, fallback_of_call_id=b.call, fallback_reason=reason,
                       requested_model="mock-tekst-2")
        expected.append(
            f"Aanroep #{bad} is de reserve van aanroep #{b.call} van een andere productie of een ander project."
        )

        # Documenten (een tweede, afgeronde productie van A om naar te verwijzen).
        cancelled = job_row(a.project, a.submission, status="cancelled", status_reason="cancelled_by_human",
                            finished_at=now)
        bad = artifact_row("story_brief", step_run_id=b.run, job_id=a.job)
        expected.append(f"Document {bad} komt uit uitvoering {b.run} van een ander project.")
        bad = artifact_row("story_concept", job_id=b.job)
        expected.append(f"Document {bad} hoort bij productie {b.job} van een ander project.")
        bad = artifact_row("manuscript", step_run_id=a.run, job_id=cancelled)
        expected.append(f"Document {bad} komt uit uitvoering {a.run}, {NOT_OF_THIS_JOB}.")
        bad = artifact_row("editorial_review", step_run_id=a.run, job_id=None)
        expected.append(f"Document {bad} komt uit uitvoering {a.run}, {NOT_OF_THIS_JOB}.")
        bad = artifact_row("scene_brief", scope=f"scene:{b.scene}")
        expected.append(f"Document {bad} gaat over scène {b.scene}, die niet bestaat of bij een ander project hoort.")
        bad = artifact_row("image_qa_report", scope=f"image:{b.image}")
        expected.append(
            f"Document {bad} gaat over afbeelding #{b.image}, die niet bestaat of bij een ander project hoort."
        )
        bad = artifact_row("feedback_analysis", scope=f"review:{b.review}")
        expected.append(
            f"Document {bad} gaat over beoordeling {b.review}, die niet bestaat of bij een ander project hoort."
        )

        # Uitkomsten van controles en de oordelen van een mens erover.
        bad = rows.qa_result(conn, b.run, project_id=a.project)
        expected.append(f"QA-uitkomst {bad} komt uit uitvoering {b.run} van een ander project.")
        bad = rows.qa_result(conn, a.run, provider_call_id=b.call)
        expected.append(f"QA-uitkomst {bad} verwijst naar aanroep #{b.call} van een ander project.")
        bad = rows.qa_result(conn, a.run, image_id=b.image, target_type="image")
        expected.append(f"QA-uitkomst {bad} gaat over afbeelding #{b.image} van een ander project.")
        bad = rows.qa_result(conn, a.run, scene_id=b.scene, target_type="scene")
        expected.append(f"QA-uitkomst {bad} gaat over scène {b.scene} van een ander project.")
        bad = rows.qa_result(conn, a.run, artifact_id=b.artifact)
        expected.append(f"QA-uitkomst {bad} verwijst naar document {b.artifact} van een ander project.")
        bad = rows.qa_result(conn, a.run, image_id=a.image, issue_id=b.issue, outcome="finding", target_type="image")
        expected.append(f"QA-uitkomst {bad} verwijst naar fout {b.issue}, maar die gaat over een ander beeld.")
        bad = rows.qa_label(conn, a.project, "confirmed", qa_result_id=b.qa)
        expected.append(f"QA-oordeel {bad} gaat over QA-uitkomst {b.qa} van een ander project.")
        bad = rows.qa_label(conn, a.project, "missed", image_id=b.image)
        expected.append(f"QA-oordeel {bad} gaat over afbeelding #{b.image} van een ander project.")
        bad = rows.qa_label(conn, a.project, "missed", scene_id=b.scene)
        expected.append(f"QA-oordeel {bad} gaat over scène {b.scene} van een ander project.")
        bad = rows.qa_label(conn, a.project, "missed", issue_id=b.issue)
        expected.append(f"QA-oordeel {bad} gaat over fout {b.issue} van een ander project.")

        # Beoordeling, referenties en verbeterkandidaten.
        bad = rows.book_review(conn, a.project, "approved", BOOK_V1, job_id=b.job)
        expected.append(f"Beoordeling van het boek {bad} hoort bij productie {b.job} van een ander project.")
        bad = rows.project_reference(conn, a.project, "HELD-NOOR", "character", b.image)
        expected.append(f"Projectreferentie {bad} gebruikt afbeelding #{b.image} van een ander project.")
        bad = rows.project_reference(conn, a.project, "HELD-SEM", "character", a.image, entity_id=b.entity)
        expected.append(f"Projectreferentie {bad} hoort bij Story Bible-onderdeel {b.entity} van een ander project.")
        bad = rows.improvement(conn, a.project, book_review_id=b.review)
        expected.append(f"Verbeterkandidaat {bad} komt uit beoordeling van het boek {b.review} van een ander project.")

    found = backend.check_integrity()
    assert sorted(found) == sorted(expected)
    # Elke controle van de lijst heeft gemeld: elke soort melding komt voor.
    kinds = {re.sub(r"\d+", "N", problem) for problem in found}
    templates = {re.sub(r"\{\d\}", "N", message) for message, _query in _PRODUCTION_CROSS_PROJECT_CHECKS}
    assert kinds == templates and len(templates) == len(_PRODUCTION_CROSS_PROJECT_CHECKS) == 31


# ----------------------------------------------------------------------------
# De productie en de luie eigenschappen van Backend
# ----------------------------------------------------------------------------

#: eigenschap -> (module in kinderboek.core, klasse, wat de constructor krijgt, pakket dat hem levert)
LAZY_SERVICES = {
    "artifacts": ("artifacts", "ArtifactService", ("db",), "CTX"),
    "ledger": ("ledger", "LedgerService", ("db", "files"), "EF"),
    "decisions": ("decisions", "DecisionService", ("db",), "O1"),
    "improvements": ("improvements", "ImprovementService", ("db",), "E-FB"),
    "intake": ("intake", "IntakeService", ("db",), "C2"),
    "references": ("references", "ReferenceService", ("db", "files"), "C2"),
    "rooms": ("rooms", "RoomPlateService", ("db", "files"), "V2-KERN"),
    "qa": ("qa", "QAService", ("db",), "C2"),
}
#: De pakketten waarvan de module bestaat (na de integratie van ronde 4, en V2-KERN uit ronde 5a): de test gebruikt
#: hun echte klasse.
BUILT_LAZY = frozenset({"artifacts", "intake", "references", "rooms", "qa"})


def test_lazy_properties(data_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    backend = Backend(data_dir)
    # De productie is er meteen, op dezelfde database.
    assert isinstance(backend.production, ProductionService) and backend.production.list_jobs() == []

    # De modules van ronde 4 (CTX, C2) en ronde 5a (V2-KERN) bestaan; verdwijnt er een, dan faalt deze test.
    built = {name for name, (module, *_rest) in LAZY_SERVICES.items()
             if importlib.util.find_spec(f"kinderboek.core.{module}") is not None}
    assert built >= BUILT_LAZY
    # Zolang de module van een ander pakket er niet is, geeft gebruik een ImportError, en verder niets.
    for name, (module, _cls, _args, _package) in LAZY_SERVICES.items():
        if name not in built:
            with pytest.raises(ImportError):
                getattr(backend, name)

    # Een echte service: pas bij het eerste gebruik gemaakt, één keer per Backend, met de database
    # (en de bestandsopslag) van die Backend.
    fresh = Backend(tmp_path / "andere-datamap")
    for name in sorted(built):
        module, cls, args, _package = LAZY_SERVICES[name]
        assert name not in vars(fresh)  # een Backend maken laadt geen van deze services
        service = getattr(fresh, name)
        real = getattr(importlib.import_module(f"kinderboek.core.{module}"), cls)
        assert type(service) is real
        assert tuple(getattr(service, f"_{part}") for part in args) == tuple(getattr(fresh, part) for part in args)
        assert getattr(fresh, name) is service  # één keer gemaakt
        assert getattr(backend, name) is not service  # elke Backend zijn eigen

    # Met de module van een later pakket erbij (hier een nep): hetzelfde gedrag.
    made: list[tuple[str, tuple]] = []
    for name, (module, cls, _args, package) in LAZY_SERVICES.items():
        if name in built:
            continue
        fake = types.ModuleType(f"kinderboek.core.{module}")

        def __init__(self: object, *args: object, _name: str = name) -> None:
            self.args = args  # type: ignore[attr-defined]
            made.append((_name, args))

        # INTEGRATIE (ronde 5, EF en O1; ronde 6, E-FB): vervang deze nep door de echte module core/<module>.py
        # zodra het pakket uit LAZY_SERVICES er is (en zet de eigenschap in BUILT_LAZY).
        setattr(fake, cls, type(cls, (), {"__init__": __init__, "package": package}))
        monkeypatch.setitem(sys.modules, f"kinderboek.core.{module}", fake)
    later = Backend(tmp_path / "derde-datamap")
    assert made == []
    faked = [name for name in LAZY_SERVICES if name not in built]
    for name in faked:
        _module, cls, args, _package = LAZY_SERVICES[name]
        service = getattr(later, name)
        assert type(service).__name__ == cls
        assert service.args == tuple(getattr(later, part) for part in args)
        assert getattr(later, name) is service  # één keer gemaakt
        assert getattr(backend, name) is not service  # elke Backend zijn eigen
    assert len(made) == 2 * len(faked)
