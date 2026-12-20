"""Back-up, terugzetten en controle met de bestanden en verwijzingen van de productie-engine (ontwerp §4.2).

Een merkmaster en het beeld in het antwoord van een aanroep staan in dezelfde bestandsopslag als de
afbeeldingen. ``create_backup`` neemt ze mee, ``restore_backup`` zet ze terug en ``check_integrity`` meldt een
ontbrekend, beschadigd of ongeldig bestand (bevinding S0-F7). Een verwijzing van een nieuwe tabel naar iets
van een ander project wordt gemeld, ook als hij buiten de bewaking om is geschreven. En ``Backend`` heeft de
productie en de luie eigenschappen ``artifacts``, ``ledger``, ``decisions``, ``improvements``, ``intake``,
``references`` en ``qa``.

Wat nog van een ander pakket moet komen (een merkmaster importeren, een aanroep afronden), maakt hier een kleine
nep met gewone SQL (``tests/schema_rows.py``); bij elke nep staat wat hem vervangt. Alle gegevens en beelden zijn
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
from kinderboek.core.backend import _PRODUCTION_CROSS_PROJECT_CHECKS
from kinderboek.core.db import utc_now
from kinderboek.core.filestore import StoredFile
from kinderboek.core.production import ProductionService
from test_production import BOOK_V1, HUMAN, RUNNER, finish, new_job, review_pdf, start, submit, take

MASTER_COLOR = "#2f6f4f"
RESPONSE_COLOR = "#c9a227"
#: Waarom een bestand niet in de back-up zit (``backend._NOT_SAVED_REASONS``).
NOT_THERE = "het ontbrak al in de gegevensmap toen de back-up werd gemaakt"
NOT_OF_THIS_JOB = "die niet bij de productie van dit document hoort"


def png(color: str, size: tuple[int, int] = (40, 30)) -> bytes:
    """Een klein, effen proefbeeld (fictief)."""
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, "PNG")
    return buffer.getvalue()


def add_master(backend: Backend, stored: StoredFile, key: str = "STYLE-FICTIEF") -> int:
    """Een merkmaster met een echt bestand in de opslag.

    INTEGRATIE: vervang deze nep door core/references.py (ReferenceService.import_master, pakket C2).
    """
    with backend.db.write() as conn:
        return rows.brand_master(
            conn,
            key,
            "style_master",
            sha256=stored.sha256,
            file_ext=stored.ext,
            mime_type=stored.mime_type,
            byte_size=stored.byte_size,
            width=stored.width,
            height=stored.height,
        )


def add_image_call(backend: Backend, stored: StoredFile) -> int:
    """Een gelukte beeldaanroep (nep, in een proefproductie) met het beeld van het antwoord in de opslag.

    Er komt ook een tekstaanroep zonder bestand bij: die hoort niet in de back-up.
    INTEGRATIE: vervang deze nep door core/ledger.py (LedgerService.start_call/finish_call, pakket EF).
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

    De inzending, de review-PDF, de beoordeling, de documenten, de aanroepen, de uitkomsten en oordelen, de
    referentie en de verbeterkandidaat zijn een nep met gewone SQL. INTEGRATIE: vervang ze door de services
    van C2 (intake, references, qa), CTX (artifacts), EF (ledger), O1 (decisions), E-FB (improvements) en
    L2 (export_output).
    """
    project = backend.projects.create(title, "Fictief testproject")
    entity = backend.bible.create_entity(project.id, "character", "Mila", {"hair": "bruine krullen"})
    scene = backend.scenes.create(project.id, "Scène 1 (fictief)", "Fictieve tekst.")
    image = backend.images.import_reference(project.id, png(color), "proef.png", title="Proefbeeld (fictief)")
    issue = backend.reviews.add_issue(image.id, "character", "low", "Fictieve fout.")
    job = take(backend, new_job(backend, project.id))
    run = start(backend, job)
    config_id = backend.production.latest_config(job.id).id
    review_pdf(backend, project.id)
    with backend.db.write() as conn:
        review_id = rows.book_review(conn, project.id, "approved", BOOK_V1, job_id=job.id)
    backend.production.ensure_steps(job.id, [("scene_art", f"scene:{scene.id}"), ("feedback", f"review:{review_id}")],
                                    actor=RUNNER)
    with backend.db.write() as conn:
        call_id = rows.call(conn, run.id, status="succeeded")
        failed_id = rows.call(conn, run.id, role="checker", status="failed", failure_kind="temporary")
        rows.call(
            conn, run.id, role="checker", fallback_of_call_id=failed_id, requested_model="mock-tekst-2",
            status="succeeded",
        )
        artifact_id = rows.artifact(conn, project.id, "personalization_analysis", step_run_id=run.id)
        rows.artifact(conn, project.id, "scene_brief", scope=f"scene:{scene.id}", step_run_id=run.id)
        rows.artifact(conn, project.id, "image_qa_report", scope=f"image:{image.id}", step_run_id=run.id)
        rows.artifact(conn, project.id, "feedback_analysis", scope=f"review:{review_id}", step_run_id=run.id)
        qa_id = rows.qa_result(
            conn,
            run.id,
            provider_call_id=call_id,
            image_id=image.id,
            scene_id=scene.id,
            artifact_id=artifact_id,
            issue_id=issue.id,
            outcome="finding",
            target_type="image",
        )
        rows.qa_label(conn, project.id, "confirmed", qa_result_id=qa_id, image_id=image.id, scene_id=scene.id,
                      issue_id=issue.id)
        rows.project_reference(conn, project.id, "HELD-MILA", "character", image.id, entity_id=entity.id)
        rows.improvement(conn, project.id, book_review_id=review_id)
    return SimpleNamespace(
        project=project.id, entity=entity.id, scene=scene.id, image=image.id, issue=issue.id, job=job.id,
        submission=job.submission_id, config=config_id, step=run.step_id, run=run.id, call=call_id,
        artifact=artifact_id, qa=qa_id, review=review_id,
    )


def test_check_integrity_reports_every_production_link_between_projects(backend: Backend) -> None:
    a = side(backend, "Fictief project A", "#aa3333")
    b = side(backend, "Fictief project B", "#3333aa")
    c = backend.projects.create("Fictief project C", "Fictief testproject").id
    d = backend.projects.create("Fictief project D", "Fictief testproject").id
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
    "qa": ("qa", "QAService", ("db",), "C2"),
}


def test_lazy_properties(data_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    backend = Backend(data_dir)
    # De productie is er meteen, op dezelfde database.
    assert isinstance(backend.production, ProductionService) and backend.production.list_jobs() == []

    # Zolang de module van een ander pakket er niet is, geeft gebruik een ImportError, en verder niets.
    for name, (module, _cls, _args, _package) in LAZY_SERVICES.items():
        if importlib.util.find_spec(f"kinderboek.core.{module}") is None:
            with pytest.raises(ImportError):
                getattr(backend, name)

    # Met de module erbij (hier een nep): pas bij het eerste gebruik gemaakt, één keer per Backend, met de
    # database (en de bestandsopslag) van die Backend.
    made: list[tuple[str, tuple]] = []
    for name, (module, cls, _args, package) in LAZY_SERVICES.items():
        fake = types.ModuleType(f"kinderboek.core.{module}")

        def __init__(self: object, *args: object, _name: str = name) -> None:
            self.args = args  # type: ignore[attr-defined]
            made.append((_name, args))

        # INTEGRATIE: vervang deze nep door de echte module core/<module>.py (pakket in LAZY_SERVICES).
        setattr(fake, cls, type(cls, (), {"__init__": __init__, "package": package}))
        monkeypatch.setitem(sys.modules, f"kinderboek.core.{module}", fake)
    fresh = Backend(tmp_path / "andere-datamap")
    assert made == []  # een Backend maken laadt geen van deze services
    for name, (_module, cls, args, _package) in LAZY_SERVICES.items():
        service = getattr(fresh, name)
        assert type(service).__name__ == cls
        assert service.args == tuple(getattr(fresh, part) for part in args)
        assert getattr(fresh, name) is service  # één keer gemaakt
        assert getattr(backend, name) is not service  # elke Backend zijn eigen
    assert [name for name, _args in made].count("ledger") == 2 and len(made) == 2 * len(LAZY_SERVICES)
