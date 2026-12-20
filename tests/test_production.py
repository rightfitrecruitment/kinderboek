"""Producties, instellingen, budget, stappen en uitvoeringen (``core/production.py``, ontwerp §3 en §4.2).

Alles gaat via de echte ``Backend`` op een echte database met schema 6. Sinds de integratie van ronde 4 komen
de inzending (``IntakeService``, C2), de review-PDF en het vrijgegeven boek (``engine.export_output``, L2) en de
beoordeling van het boek (``BookService.record_review``, L2) van de echte services. Wat nog van een later pakket
moet komen (een regel in het grootboek, EF), maakt hier een kleine nep met gewone SQL (``tests/schema_rows.py``);
bij elke nep staat wat hem gaat vervangen. Alle gegevens zijn fictief. Er gaat niets over het netwerk en er is
geen betaalde aanroep: een "echte" productie ('live') is hier alleen een rij in de database.
"""

from __future__ import annotations

import sqlite3

import pytest

import schema_rows as rows
from engine_helpers import make_book

from kinderboek import engine
from kinderboek.core import Backend, BookExport
from kinderboek.core import production as production_module
from kinderboek.core.canonical import canonical_json, sha256_text
from kinderboek.core.errors import ConflictError, NotFoundError, ValidationError
from kinderboek.core.production import JobRecord, ModelSwitch, StepRunRecord
from kinderboek.core.projects import JOB_PROJECT_STATUS, apply_job_status
from kinderboek.core.taxonomy import JOB_TRANSITIONS

#: Een mens (fictief) en twee runners van de engine.
HUMAN = "Tester"
#: Wie het boek beoordeelt (een mens, fictief).
REVIEWER = "Beoordelaar (fictief)"
RUNNER = "engine:runner-1"
OTHER_RUNNER = "engine:runner-2"
#: Vingerafdrukken van de invoer van een stap en een versie van het boek (fictief).
FP_A = sha256_text("fictieve invoer A")
FP_B = sha256_text("fictieve invoer B")
BOOK_V1 = sha256_text("fictieve versie 1 van het boek")
#: Instellingen van een proefproductie en van een echte productie. MOCK: er bestaat geen dienst achter.
MOCK_CONFIG = {
    "mode": "mock",
    "roles": {"writer": {"provider": "mock", "model": "mock-tekst-1"}},
    "note": "MOCK: fictieve instellingen voor een proefproductie",
}
LIVE_CONFIG = {
    "mode": "live",
    "roles": {"writer": {"provider": "test-dienst", "model": "test-model-1"}},
    "note": "fictieve instellingen; in deze tests gaat er niets naar buiten",
}
#: De reden die een status in deze tests krijgt (alleen deze drie statussen hebben er een).
REASONS = {"needs_input": "clarification_needed", "blocked": "provider_unavailable", "cancelled": "cancelled_by_human"}
INPUTS = [["document", "intake_normalized", 1, FP_B]]


# ----------------------------------------------------------------------------
# Hulpmiddelen (ook gebruikt door test_production_recovery.py)
# ----------------------------------------------------------------------------


def intake_payload(version: int) -> dict:
    """De inhoud van een fictieve inzending (geen echte klant)."""
    return {"child": {"first_name": "Fictief kind"}, "note": f"fictieve testinzending, versie {version}"}


def submit(backend: Backend, project_id: int) -> int:
    """Een nieuwe intakeversie van de inzending van een project, via de echte ``IntakeService.receive`` (C2).

    Het project komt uit ``new_project`` (dus uit de intake); elke aanroep stuurt de volgende versie van dezelfde
    inzending. Tot de integratie van ronde 4 was dit een SQL-insert (nep van C2).
    """
    latest = backend.intake.latest(project_id)
    assert latest is not None, "submit: dit project kwam niet uit de intake; maak het met new_project()."
    receipt = backend.intake.receive(
        source=latest.source,
        external_id=latest.external_id,
        intake_version=latest.intake_version + 1,
        contract_version=latest.contract_version,
        payload=intake_payload(latest.intake_version + 1),
        title=backend.projects.get(project_id).title,
        actor=HUMAN,
    )
    assert receipt.created and receipt.submission.project_id == project_id
    return receipt.submission.id


def new_project(backend: Backend, title: str = "Fictief project") -> int:
    """Een nieuw project zoals de intake het maakt: ``IntakeService.receive`` met versie 1 van een fictieve
    inzending met een nieuw nummer (pakket C2)."""
    number = len(backend.projects.list(include_archived=True)) + 1
    receipt = backend.intake.receive(
        source="test",
        external_id=f"fictief-{number}",
        intake_version=1,
        contract_version="1.1",
        payload=intake_payload(1),
        title=title,
        actor=HUMAN,
    )
    assert receipt.project_created, "new_project: dit nummer van een inzending bestond al."
    return receipt.submission.project_id


def new_job(
    backend: Backend,
    project_id: int | None = None,
    *,
    mode: str = "mock",
    budget: int = 0,
    approver: str = "",
    config: dict | None = None,
) -> JobRecord:
    """Een productie in de wachtrij (zonder project: in een nieuw project)."""
    project_id = new_project(backend) if project_id is None else project_id
    return backend.production.create_job(
        project_id,
        submit(backend, project_id),
        mode=mode,
        config=config if config is not None else (MOCK_CONFIG if mode == "mock" else LIVE_CONFIG),
        budget_micros=budget,
        paid_calls_approved_by=approver,
        actor=HUMAN,
    )


def take(backend: Backend, job: JobRecord, owner: str = RUNNER, **kwargs: object) -> JobRecord:
    """Reserveer de productie; dat moet lukken."""
    taken = backend.production.acquire_lease(job.id, owner, **kwargs)
    assert taken is not None and taken.status == "running" and taken.lease_owner == owner
    return taken


def start(
    backend: Backend,
    job: JobRecord,
    step_key: str = "personalization",
    scope: str = "",
    *,
    owner: str = RUNNER,
    fingerprint: str = FP_A,
) -> StepRunRecord:
    """Een lopende uitvoering van een stap van een gereserveerde productie."""
    (step,) = backend.production.ensure_steps(job.id, [(step_key, scope)], actor=owner)
    config = backend.production.latest_config(job.id)
    return backend.production.start_run(
        step.id, input_fingerprint=fingerprint, inputs=INPUTS, job_config_id=config.id, runner=owner
    )


def finish(
    backend: Backend, run: StepRunRecord, status: str = "succeeded", *, owner: str = RUNNER, **kwargs: object
) -> StepRunRecord:
    """Rond een uitvoering af (bij 'mislukt' en 'tegengehouden' met een soort fout)."""
    if status in ("failed", "blocked"):
        kwargs.setdefault("error_kind", "internal_error")
    return backend.production.complete_run(run.id, owner=owner, status=status, actor=owner, **kwargs)


def book_of(backend: Backend, project_id: int) -> None:
    """Een klein, compleet boek in het project (één scène met illustratie, een omslag en de opmaak), als het
    project nog geen scène heeft: de echte exports van pakket L2 hebben een boek nodig. Fictief: effen proefbeelden."""
    if not backend.scenes.list(project_id):
        make_book(backend, backend.projects.get(project_id), confirm=False)


def latest_export(backend: Backend, project_id: int, kind: str) -> BookExport:
    """De nieuwste export van deze soort (``review``, ``released`` of ``final``) van een project."""
    return next(export for export in backend.books.list_exports(project_id) if export.kind == kind)


def review_pdf(backend: Backend, project_id: int) -> int:
    """Een review-PDF van het boek van het project, via de echte ``engine.export_output(kind='review')`` (L2).

    Tot de integratie van ronde 4 was dit een SQL-insert met een vaste vingerafdruk (nep van L2); nu draagt de
    export de echte versie van het boek. Een proefproductie: ``is_mock=True`` (met de MOCK-balk).
    """
    book_of(backend, project_id)
    return engine.export_output(backend, project_id, "review", is_mock=True, actor=HUMAN).id


def judge(backend: Backend, project_id: int, decision: str) -> int:
    """De beoordeling van het hele boek door een mens, van de versie van de nieuwste review-PDF.

    De beoordeling zelf legt de echte ``BookService.record_review`` (L2) vast. INTEGRATIE (ronde 5, O1): vervang
    deze helper door core/decisions.py (``DecisionService.submit_review``: beoordeling en statuswissel van de
    productie in één transactie); de tests zetten de status nu zelf apart.
    """
    feedback = [] if decision == "approved" else [{"target_type": "general", "target_id": None,
                                                    "comment": "Fictieve opmerking: de tuin mag lichter."}]
    fingerprint = latest_export(backend, project_id, "review").fingerprint
    return backend.books.record_review(project_id, decision, fingerprint, REVIEWER, feedback).id


def release_pdf(backend: Backend, project_id: int) -> int:
    """Het vrijgegeven boek van de goedgekeurde versie, via de echte ``engine.export_output(kind='released')``.

    Tot de integratie van ronde 4 was dit een SQL-insert (nep van L2). Een proefproductie: ``is_mock=True``.
    """
    return engine.export_output(backend, project_id, "released", is_mock=True, actor=HUMAN).id


def reach(backend: Backend, status: str) -> JobRecord:
    """Een nieuwe productie (in een eigen project) in ``status``, langs de echte overgangen van de services."""
    production = backend.production
    job = new_job(backend)
    if status == "queued":
        return job
    if status == "cancelled":
        return production.set_status(job.id, "cancelled", actor=HUMAN, reason="cancelled_by_human")
    job = take(backend, job)
    if status == "running":
        return job
    if status in ("needs_input", "blocked"):
        return production.release_lease(job.id, RUNNER, status=status, reason=REASONS[status])
    review_pdf(backend, job.project_id)
    job = production.release_lease(job.id, RUNNER, status="awaiting_human_review")
    if status == "awaiting_human_review":
        return job
    if status == "revision_requested":
        judge(backend, job.project_id, "changes_requested")
        return production.set_status(job.id, "revision_requested", actor=HUMAN)
    judge(backend, job.project_id, "approved")
    job = production.set_status(job.id, "approved", actor=HUMAN)
    if status == "approved":
        return job
    assert status == "completed", status
    take(backend, job)
    release_pdf(backend, job.project_id)
    return production.release_lease(job.id, RUNNER, status="completed")


def prepare(backend: Backend, job: JobRecord, new: str) -> None:
    """Leg klaar wat de database voor de overgang naar ``new`` vraagt (ontwerp §3.1, deel 8 van 0006)."""
    if new == "awaiting_human_review":
        review_pdf(backend, job.project_id)
    elif new in ("approved", "revision_requested"):
        review_pdf(backend, job.project_id)  # een beoordeling hoort bij een review-PDF van die versie
        judge(backend, job.project_id, "approved" if new == "approved" else "changes_requested")
    elif new == "completed":
        review_pdf(backend, job.project_id)
        judge(backend, job.project_id, "approved")
        release_pdf(backend, job.project_id)


def move(backend: Backend, job: JobRecord, new: str) -> JobRecord:
    """De overgang zoals de engine of een mens haar maakt: reserveren, de reservering teruggeven of een status."""
    production = backend.production
    if new == "running":
        return take(backend, job)
    if job.status == "running":
        return production.release_lease(job.id, RUNNER, status=new, reason=REASONS.get(new, ""))
    return production.set_status(job.id, new, actor=HUMAN, reason=REASONS.get(new, ""))


def actions(backend: Backend, project_id: int, after_id: int = 0) -> list[str]:
    """De logregels van een project na ``after_id``, de oudste eerst."""
    events = reversed(backend.projects.events(project_id, limit=10_000))
    return [event.action for event in events if event.id > after_id]


def last_event_id(backend: Backend, project_id: int) -> int:
    events = backend.projects.events(project_id, limit=1)
    return events[0].id if events else 0


def project_status(backend: Backend, project_id: int) -> str:
    return backend.projects.get(project_id).status


# ----------------------------------------------------------------------------
# Eén productie per project
# ----------------------------------------------------------------------------


def test_one_active_job_per_project(backend: Backend) -> None:
    production = backend.production
    mila, noor = new_project(backend, "Mila (fictief)"), new_project(backend, "Noor (fictief)")
    first = new_job(backend, mila)
    assert (first.status, first.status_reason, first.lease_owner, first.lease_expires_at) == ("queued", "", "", None)
    assert (first.mode, first.created_by, first.finished_at, first.is_archived) == ("mock", HUMAN, None, False)
    assert production.active_job(mila) == first
    assert project_status(backend, mila) == "draft"  # een productie in de wachtrij verandert het project nog niet
    assert actions(backend, mila)[-1] == "job.created"

    # Een tweede productie voor hetzelfde project: geweigerd, met de reden, en er verandert niets.
    submission = submit(backend, mila)
    with pytest.raises(ValidationError, match=f"al een lopende productie \\(productie {first.id}"):
        production.create_job(mila, submission, mode="mock", config=MOCK_CONFIG, budget_micros=0, actor=HUMAN)
    assert production.list_jobs(mila) == [first]

    # Een ander project heeft zijn eigen productie, naast die van Mila.
    other = new_job(backend, noor)
    assert production.active_job(noor) == other and production.active_job(mila) == first
    assert {job.id for job in production.list_jobs()} == {first.id, other.id}

    # Ook de database weigert een tweede lopende productie, als iemand de service omzeilt.
    with backend.db.write() as conn, pytest.raises(sqlite3.IntegrityError, match="al een lopende productie"):
        rows.job(conn, mila, submission)

    # Is de eerste geannuleerd, dan kan er een nieuwe komen; de oude blijft als geschiedenis bestaan.
    cancelled = production.set_status(first.id, "cancelled", actor=HUMAN, reason="cancelled_by_human")
    assert (cancelled.status, cancelled.status_reason) == ("cancelled", "cancelled_by_human")
    assert cancelled.finished_at is not None and production.active_job(mila) is None
    second = production.create_job(mila, submission, mode="mock", config=MOCK_CONFIG, budget_micros=0, actor=HUMAN)
    assert production.active_job(mila) == second
    assert [job.id for job in production.list_jobs(mila)] == [second.id, first.id]  # de nieuwste eerst
    assert [job.id for job in production.list_jobs(mila, statuses=["cancelled"])] == [first.id]


def test_create_job_checks_project_and_submission(backend: Backend) -> None:
    production = backend.production
    mila, noor = new_project(backend, "Mila (fictief)"), new_project(backend, "Noor (fictief)")
    old = submit(backend, mila)
    newer = submit(backend, mila)  # versie 2 van dezelfde inzending
    noor_submission = submit(backend, noor)

    def create(project_id: int, submission_id: int, **kwargs: object) -> JobRecord:
        values: dict = {"mode": "mock", "config": MOCK_CONFIG, "budget_micros": 0, "actor": HUMAN, **kwargs}
        return production.create_job(project_id, submission_id, **values)

    with pytest.raises(ValidationError, match="hoort niet bij project"):
        create(mila, noor_submission)
    with pytest.raises(ValidationError, match="nieuwere intakeversie"):
        create(mila, old)
    with pytest.raises(NotFoundError, match="Inzending 999999 bestaat niet"):
        create(mila, 999_999)
    with pytest.raises(ValidationError, match="soort productie"):
        create(mila, newer, mode="demo")
    with pytest.raises(ValidationError, match="Nep en echt"):
        create(mila, newer, mode="live", config=MOCK_CONFIG)
    with pytest.raises(ValidationError, match="actor"):
        create(mila, newer, actor="")
    noor_job = create(noor, noor_submission)
    with pytest.raises(ValidationError, match="hoort niet bij project"):
        create(mila, newer, supersedes_job_id=noor_job.id)
    assert production.list_jobs(mila) == []

    # Een afgerond of gearchiveerd project krijgt geen nieuwe productie (A5).
    backend.projects.set_archived(mila, True)
    with pytest.raises(ValidationError, match="gearchiveerd"):
        create(mila, newer)
    backend.projects.set_archived(mila, False)
    job = create(mila, newer)
    assert (job.submission_id, job.project_id) == (newer, mila)
    done = reach(backend, "completed")
    assert project_status(backend, done.project_id) == "completed"
    # Integratie ronde 4: de echte intake (C2) neemt al geen nieuwere versie aan voor een afgerond project; de
    # productie weigert het afgeronde project zelf ook, ook met de nieuwste inzending die er al was.
    with pytest.raises(ValidationError, match="afgerond"):
        submit(backend, done.project_id)
    with pytest.raises(ValidationError, match="afgerond"):
        create(done.project_id, done.submission_id)
    assert production.list_jobs(done.project_id) == [done]


# ----------------------------------------------------------------------------
# De statussen van een productie (ontwerp §3.1)
# ----------------------------------------------------------------------------

#: Een reeks overgangen die niet mogen (de tabel in §3.1 noemt ze niet).
FORBIDDEN = [
    ("queued", "needs_input"),
    ("queued", "awaiting_human_review"),
    ("queued", "approved"),
    ("queued", "completed"),
    ("needs_input", "blocked"),
    ("needs_input", "completed"),
    ("blocked", "needs_input"),
    ("blocked", "awaiting_human_review"),
    ("awaiting_human_review", "blocked"),
    ("awaiting_human_review", "completed"),
    ("revision_requested", "queued"),
    ("revision_requested", "approved"),
    ("approved", "queued"),
    ("approved", "completed"),
    ("completed", "queued"),
    ("completed", "cancelled"),
    ("cancelled", "queued"),
    ("cancelled", "blocked"),
]
#: Naar 'bezig' kan alleen met een reservering; vanuit deze statussen lukt die niet.
NOT_LEASABLE = ["needs_input", "blocked", "awaiting_human_review", "completed", "cancelled"]


def test_job_transitions_table(backend: Backend) -> None:
    production = backend.production
    allowed = [(old, new) for old, targets in JOB_TRANSITIONS.items() for new in targets]
    assert len(allowed) == 20
    for old, new in allowed:
        job = reach(backend, old)
        assert job.status == old
        before = project_status(backend, job.project_id)
        prepare(backend, job, new)
        moved = move(backend, job, new)
        assert (moved.status, moved.status_reason) == (new, REASONS.get(new, "")), (old, new)
        assert (moved.lease_owner != "") == (new == "running"), (old, new)
        assert (moved.finished_at is not None) == (new in ("completed", "cancelled")), (old, new)
        expected = JOB_PROJECT_STATUS.get(new, before)  # geannuleerd laat het project staan
        assert project_status(backend, job.project_id) == expected, (old, new)
        assert production.get_job(job.id) == moved

    for old, new in FORBIDDEN:
        job = reach(backend, old)
        prepare(backend, job, new)
        with pytest.raises(ValidationError, match="kan niet van|verandert niet meer van status"):
            production.set_status(job.id, new, actor=HUMAN, reason=REASONS.get(new, ""))
        assert production.get_job(job.id) == job, (old, new)
    for old in NOT_LEASABLE:
        job = reach(backend, old)
        assert production.acquire_lease(job.id, RUNNER) is None, old
        assert production.get_job(job.id) == job

    # 'Bezig' gaat alleen via de reservering, nooit via set_status.
    queued, running = reach(backend, "queued"), reach(backend, "running")
    with pytest.raises(ValidationError, match="reservering"):
        production.set_status(queued.id, "running", actor=HUMAN)
    with pytest.raises(ValidationError, match="reservering"):
        production.set_status(running.id, "blocked", actor=HUMAN, reason="internal_error")

    # De reden hoort bij de status.
    with pytest.raises(ValidationError, match="hoort een van deze redenen"):
        production.release_lease(running.id, RUNNER, status="blocked")
    with pytest.raises(ValidationError, match="hoort geen reden"):
        production.release_lease(running.id, RUNNER, status="queued", reason="internal_error")
    with pytest.raises(ValidationError, match="cause"):
        production.release_lease(running.id, RUNNER, status="blocked", reason="needs_human_decision")
    blocked = production.release_lease(
        running.id, RUNNER, status="blocked", reason="needs_human_decision", detail={"cause": "price_unknown"}
    )
    assert (blocked.status_reason, blocked.status_detail) == ("needs_human_decision", {"cause": "price_unknown"})
    # Precies dezelfde stand nog eens: er verandert niets en er komt geen logregel bij. Dezelfde status met een
    # andere toelichting is geen overgang en wordt geweigerd (niets wordt stilletjes genegeerd).
    last = last_event_id(backend, blocked.project_id)
    same = {"reason": "needs_human_decision", "detail": {"cause": "price_unknown"}}
    assert production.set_status(blocked.id, "blocked", actor=HUMAN, **same) == blocked
    with pytest.raises(ValidationError, match="kan niet van"):
        production.set_status(blocked.id, "blocked", actor=HUMAN, reason="needs_human_decision",
                              detail={"cause": "theme_doubt"})
    assert last_event_id(backend, blocked.project_id) == last and production.get_job(blocked.id) == blocked

    # Ook de database weigert een overgang die niet mag, als iemand de service omzeilt.
    with backend.db.write() as conn, pytest.raises(sqlite3.IntegrityError, match="statusovergang is niet toegestaan"):
        conn.execute("UPDATE production_jobs SET status = 'needs_input', status_reason = 'clarification_needed'"
                     " WHERE id = ?", (queued.id,))


# ----------------------------------------------------------------------------
# Instellingen, budget en goedkeuring van betaalde aanroepen
# ----------------------------------------------------------------------------


def config_events(backend: Backend, project_id: int) -> int:
    return actions(backend, project_id).count("job.config_added")


def test_config_versions_budget_approver(backend: Backend) -> None:
    production = backend.production
    job = new_job(backend, mode="live")
    first = production.latest_config(job.id)
    assert (first.version_no, first.budget_micros, first.paid_calls_approved_by, first.created_by) == (1, 0, "", HUMAN)
    assert first.config == LIVE_CONFIG and first.config_sha256 == sha256_text(canonical_json(LIVE_CONFIG))

    # Betaalde aanroepen goedkeuren kan alleen een mens, en alleen met een budget groter dan 0.
    with pytest.raises(ValidationError, match="budget groter dan 0"):
        production.add_config_version(job.id, change_note="Goedkeuren.", actor=HUMAN, paid_calls_approved_by=HUMAN)
    approved = production.add_config_version(
        job.id, change_note="Budget en goedkeuring.", actor=HUMAN, budget_micros=2_500_000, paid_calls_approved_by=HUMAN
    )
    assert (approved.version_no, approved.budget_micros, approved.paid_calls_approved_by) == (2, 2_500_000, HUMAN)
    assert approved.config == first.config and approved.change_note == "Budget en goedkeuring."

    # Niets veranderd: geen nieuwe versie en geen logregel.
    added = config_events(backend, job.project_id)
    assert production.add_config_version(job.id, change_note="Niets.", actor=HUMAN, budget_micros=2_500_000) == approved
    assert config_events(backend, job.project_id) == added

    # Andere instellingen: een nieuwe versie; budget en goedkeurder blijven staan (None = ongewijzigd).
    changed_config = {**LIVE_CONFIG, "roles": {"writer": {"provider": "test-dienst", "model": "test-model-2"}}}
    third = production.add_config_version(job.id, change_note="Ander model.", actor=HUMAN, config=changed_config)
    assert (third.version_no, third.budget_micros, third.paid_calls_approved_by) == (3, 2_500_000, HUMAN)
    assert third.config == changed_config and third.config_sha256 != approved.config_sha256
    assert config_events(backend, job.project_id) == added + 1

    # Het budget naar 0 terwijl betaalde aanroepen zijn goedgekeurd: eerst de goedkeuring intrekken.
    with pytest.raises(ValidationError, match="Trek eerst de goedkeuring in"):
        production.add_config_version(job.id, change_note="Nul.", actor=HUMAN, budget_micros=0)
    fourth = production.add_config_version(
        job.id, change_note="Goedkeuring ingetrokken.", actor=HUMAN, budget_micros=0, paid_calls_approved_by=""
    )
    assert (fourth.version_no, fourth.budget_micros, fourth.paid_calls_approved_by) == (4, 0, "")
    assert [version.version_no for version in production.config_versions(job.id)] == [4, 3, 2, 1]
    assert production.latest_config(job.id) == fourth

    # Instellingen wijzigt alleen een mens, met een toelichting.
    for actor in (RUNNER, "Engine:runner-1", "", "   "):
        with pytest.raises(ValidationError, match="actor"):
            production.add_config_version(job.id, change_note="Meer.", actor=actor, budget_micros=1)
    with pytest.raises(ValidationError, match="toelichting"):
        production.add_config_version(job.id, change_note="  ", actor=HUMAN, budget_micros=1)
    for budget in (-1, 1.5, True, "100", 2**63):
        with pytest.raises(ValidationError, match="micro-dollars"):
            production.add_config_version(job.id, change_note="Meer.", actor=HUMAN, budget_micros=budget)
    for config in ([], "tekst", {"mode": "mock"}, {"waarde": float("nan")}, {"set": {1, 2}}, {"tekst": "\ud800"}):
        with pytest.raises(ValidationError):
            production.add_config_version(job.id, change_note="Meer.", actor=HUMAN, config=config)
    assert production.latest_config(job.id) == fourth

    # Een proefproductie maakt geen betaalde aanroepen: daar is geen goedkeurder.
    mock = new_job(backend, budget=1_000_000)
    with pytest.raises(ValidationError, match="proefproductie"):
        production.add_config_version(mock.id, change_note="Goedkeuren.", actor=HUMAN, paid_calls_approved_by=HUMAN)
    with pytest.raises(ValidationError, match="proefproductie"):
        new_job(backend, budget=1_000_000, approver=HUMAN)

    # Een echte productie met goedkeurder bij het begin; na het einde veranderen de instellingen niet meer.
    live = new_job(backend, mode="live", budget=1_000_000, approver=HUMAN)
    assert production.latest_config(live.id).paid_calls_approved_by == HUMAN
    production.set_status(live.id, "cancelled", actor=HUMAN, reason="cancelled_by_human")
    with pytest.raises(ValidationError, match="veranderen niet meer"):
        production.add_config_version(live.id, change_note="Later.", actor=HUMAN, budget_micros=5)

    # De database weigert een goedkeurder zonder budget en een engine als goedkeurder ook.
    with backend.db.write() as conn:
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            rows.job_config(conn, job.id, paid_calls_approved_by=HUMAN, budget_micros=0)
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            rows.job_config(conn, job.id, paid_calls_approved_by=RUNNER, budget_micros=1)


def test_project_budget_versions_human_only(backend: Backend) -> None:
    production = backend.production
    mila, noor = new_project(backend, "Mila (fictief)"), new_project(backend, "Noor (fictief)")
    assert production.project_budget(mila) is None

    first = production.set_project_budget(mila, 5_000_000, actor=HUMAN, note="Proefbudget, fictief.")
    assert (first.project_id, first.version_no, first.budget_micros, first.set_by) == (mila, 1, 5_000_000, HUMAN)
    assert first.note == "Proefbudget, fictief." and production.project_budget(mila) == first
    assert actions(backend, mila)[-1] == "project.budget_set"

    # Hetzelfde nog eens: geen nieuwe versie. Een andere toelichting of een ander bedrag: wel.
    last = last_event_id(backend, mila)
    assert production.set_project_budget(mila, 5_000_000, actor=HUMAN, note="Proefbudget, fictief.") == first
    assert last_event_id(backend, mila) == last
    second = production.set_project_budget(mila, 7_500_000, actor=HUMAN)
    assert (second.version_no, second.budget_micros, second.note) == (2, 7_500_000, "")
    assert production.project_budget(mila) == second

    # Alleen een mens, met naam; een geldig bedrag.
    for actor in (RUNNER, "ENGINE:x", "", " "):
        with pytest.raises(ValidationError, match="actor"):
            production.set_project_budget(mila, 1, actor=actor)
    for budget in (-5, 0.5, False, None, 2**64):
        with pytest.raises(ValidationError, match="micro-dollars"):
            production.set_project_budget(mila, budget, actor=HUMAN)
    with pytest.raises(NotFoundError, match="bestaat niet"):
        production.set_project_budget(999_999, 1, actor=HUMAN)
    assert production.project_budget(mila) == second

    # Elk project heeft zijn eigen budget.
    assert production.project_budget(noor) is None
    noor_budget = production.set_project_budget(noor, 1_000, actor=HUMAN)
    assert (noor_budget.version_no, production.project_budget(mila)) == (1, second)

    # De database weigert de engine als vastlegger ook.
    with backend.db.write() as conn, pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        rows.project_budget(conn, mila, set_by=RUNNER)


# ----------------------------------------------------------------------------
# Stappen en uitvoeringen (ontwerp §3.2 en §3.3)
# ----------------------------------------------------------------------------


def test_step_lifecycle(backend: Backend) -> None:
    production = backend.production
    job = take(backend, new_job(backend))
    scene = backend.scenes.create(job.project_id, "Scène een (fictief)", "Fictieve tekst.")
    pairs = [("personalization", ""), ("scene_art", f"scene:{scene.id}"), ("references", "ref:HELD-MILA")]
    steps = production.ensure_steps(job.id, pairs, actor=RUNNER)
    assert [(step.step_key, step.scope, step.status, step.job_id) for step in steps] == [
        (key, scope, "pending", job.id) for key, scope in pairs
    ]
    # Idempotent: dezelfde stappen, in de gevraagde volgorde, en geen logregel erbij.
    last = last_event_id(backend, job.project_id)
    again = production.ensure_steps(job.id, [pairs[2], pairs[0], pairs[0]], actor=RUNNER)
    assert [step.id for step in again] == [steps[2].id, steps[0].id]
    assert last_event_id(backend, job.project_id) == last
    assert production.list_steps(job.id) == steps
    assert production.get_step(job.id, "scene_art", f"scene:{scene.id}") == steps[1]
    assert production.get_step(job.id, "layout") is None

    other_scene = backend.scenes.create(new_project(backend, "Ander project"), "Andere scène", "Fictief.")
    for pair, message in [
        (("scene_art", ""), "kan niet met scope"),
        (("feedback", "scene:1"), "kan niet met scope"),
        (("personalization", "cover"), "kan niet met scope"),
        (("references", "ref:held"), "Ongeldige scope"),
        (("scene_art", "scene:0"), "Ongeldige scope"),
        (("references", "ref:" + "A" * 65), "Ongeldige scope"),
        (("onbekend", ""), "Onbekende stap"),
        (("scene_art", "scene:999999"), "bestaat niet"),
        (("scene_art", f"scene:{2**70}"), "bestaat niet"),
        (("feedback", "review:5"), "bestaat niet"),
        (("scene_art", f"scene:{other_scene.id}"), "hoort niet bij het project"),
        ("scene_art", "paar"),
        (("scene_art",), "paar"),
    ]:
        with pytest.raises(ValidationError, match=message):
            production.ensure_steps(job.id, [pair], actor=RUNNER)
    with pytest.raises(ValidationError, match="lijst van paren"):
        production.ensure_steps(job.id, "personalization", actor=RUNNER)
    assert production.list_steps(job.id) == steps

    # Een uitvoering: de stap loopt, met een volgend nummer.
    step = steps[0]
    config = production.latest_config(job.id)
    first = production.start_run(
        step.id, input_fingerprint=FP_A, inputs=INPUTS, job_config_id=config.id, runner=RUNNER
    )
    assert (first.run_no, first.status, first.inputs, first.job_config_id, first.runner) == (
        1, "running", INPUTS, config.id, RUNNER
    )
    assert (first.step_id, first.job_id, first.project_id, first.finished_at) == (step.id, job.id, job.project_id, None)
    assert production.get_step(job.id, "personalization").status == "running"
    with pytest.raises(ConflictError, match="wordt al uitgevoerd"):
        production.start_run(step.id, input_fingerprint=FP_A, inputs=INPUTS, job_config_id=config.id, runner=RUNNER)
    with pytest.raises(ValidationError, match="loopt"):
        production.reset_step(step.id, reason="Opnieuw.", actor=HUMAN)
    with pytest.raises(ValidationError, match="loopt"):
        production.skip_step(step.id, reason="Overslaan.", actor=HUMAN)

    done = finish(backend, first, outputs={"artifact_id": 7, "note": "fictief"})
    assert (done.status, done.outputs, done.error_kind) == ("succeeded", {"artifact_id": 7, "note": "fictief"}, "")
    assert done.finished_at is not None and production.get_run(first.id) == done
    step = production.get_step(job.id, "personalization")
    assert (step.status, step.input_fingerprint, step.outputs) == (
        "succeeded", FP_A, {"artifact_id": 7, "note": "fictief"}
    )
    with pytest.raises(ConflictError, match="al afgerond"):
        finish(backend, first)
    with pytest.raises(ValidationError, match="verouderd"):
        production.reset_step(step.id, reason="Opnieuw.", actor=HUMAN)

    # Verouderd -> opnieuw; een mislukte uitvoering laat de vingerafdruk van de stap staan.
    (stale,) = production.mark_stale([step.id], reason="Invoer gewijzigd.", actor=RUNNER)
    assert (stale.status, stale.status_reason) == ("stale", "Invoer gewijzigd.")
    second = start(backend, job, fingerprint=FP_B)
    assert second.run_no == 2
    failed = finish(backend, second, "failed", error_message="Fictieve fout.", error_detail="regel 1")
    assert (failed.status, failed.error_kind, failed.error_message) == ("failed", "internal_error", "Fictieve fout.")
    step = production.get_step(job.id, "personalization")
    assert (step.status, step.input_fingerprint) == ("failed", FP_A)

    # Een mens zet de stap terug; nog eens terugzetten verandert niets.
    reset = production.reset_step(step.id, reason="Een mens besloot het opnieuw te proberen.", actor=HUMAN)
    assert (reset.status, reset.status_reason) == ("pending", "Een mens besloot het opnieuw te proberen.")
    last = last_event_id(backend, job.project_id)
    assert production.reset_step(step.id, reason="Nog eens.", actor=HUMAN) == reset
    assert last_event_id(backend, job.project_id) == last

    # Overslaan, en ensure_steps maakt een overgeslagen stap weer nodig.
    skipped = production.skip_step(step.id, reason="Niet meer nodig.", actor=HUMAN)
    assert skipped.status == "skipped"
    assert production.skip_step(step.id, reason="Nog eens.", actor=HUMAN) == skipped
    assert last_event_id(backend, job.project_id) > last
    (revived,) = production.ensure_steps(job.id, [("personalization", "")], actor=RUNNER)
    assert revived.status == "pending"

    # Een geslaagde stap overslaan gaat via 'verouderd' (twee overgangen, twee logregels).
    third = start(backend, job)
    finish(backend, third)
    last = last_event_id(backend, job.project_id)
    assert production.skip_step(step.id, reason="Scène vervalt.", actor=HUMAN).status == "skipped"
    changes = [event for event in backend.projects.events(job.project_id, limit=10) if event.id > last]
    assert [(event.details["old"], event.details["new"]) for event in reversed(changes)] == [
        ("succeeded", "stale"), ("stale", "skipped")
    ]
    assert [run.run_no for run in production.runs(step.id)] == [1, 2, 3]

    # Wat een uitvoering bij het afronden niet mag.
    fourth = start(backend, job, "story_brief")
    for kwargs, message in [
        ({"status": "failed"}, "soort fout"),
        ({"status": "blocked"}, "soort fout"),
        ({"status": "succeeded", "error_kind": "internal_error"}, "geen soort fout"),
        ({"status": "interrupted", "error_kind": "interrupted"}, "afloop"),
        ({"status": "running"}, "afloop"),
        ({"status": "succeeded", "outputs": ["geen", "object"]}, "JSON-object"),
        ({"status": "succeeded", "outputs": {"waarde": float("inf")}}, "JSON"),
    ]:
        with pytest.raises(ValidationError, match=message):
            production.complete_run(fourth.id, owner=RUNNER, actor=RUNNER, **kwargs)
    assert production.get_run(fourth.id).status == "running"

    # Wat een uitvoering bij het begin niet mag.
    (brief_step,) = production.ensure_steps(job.id, [("story_bible", "")], actor=RUNNER)
    other_job = new_job(backend)
    other_config = production.latest_config(other_job.id)
    for kwargs, error, message in [
        ({"job_config_id": other_config.id}, ValidationError, "hoort niet bij productie"),
        ({"job_config_id": 2**70}, NotFoundError, "bestaat niet"),
        ({"runner": OTHER_RUNNER}, ConflictError, "niet van"),
        ({"input_fingerprint": "abc"}, ValidationError, "vingerafdruk"),
        ({"input_fingerprint": FP_A.upper()}, ValidationError, "vingerafdruk"),
        ({"inputs": "geen lijst"}, ValidationError, "lijst"),
        ({"inputs": [["document", "x", "1", FP_A]]}, ValidationError, "invoer"),
        ({"runner": " "}, ValidationError, "runner"),
    ]:
        values = {"input_fingerprint": FP_A, "inputs": INPUTS, "job_config_id": config.id, "runner": RUNNER, **kwargs}
        with pytest.raises(error, match=message):
            production.start_run(brief_step.id, **values)
    assert production.runs(brief_step.id) == []

    # Een stap van een productie die niet loopt, kan niet beginnen.
    (waiting,) = production.ensure_steps(other_job.id, [("personalization", "")], actor=RUNNER)
    with pytest.raises(ValidationError, match="lopende productie"):
        production.start_run(
            waiting.id, input_fingerprint=FP_A, inputs=INPUTS, job_config_id=other_config.id, runner=RUNNER
        )

    # De database weigert een overgang van een stap die niet mag ook.
    with backend.db.write() as conn, pytest.raises(sqlite3.IntegrityError, match="statusovergang"):
        conn.execute(
            "UPDATE production_steps SET status = 'succeeded', input_fingerprint = ? WHERE id = ?", (FP_A, waiting.id)
        )


def test_mark_stale_ignores_pending_running_skipped(backend: Backend) -> None:
    production = backend.production
    job = take(backend, new_job(backend))
    keys = ["intake_validate", "personalization", "story_brief", "story_bible", "story_concept", "manuscript",
            "manuscript_lock", "storyboard"]
    by_status: dict[str, int] = {}
    (pending,) = production.ensure_steps(job.id, [(keys[0], "")], actor=RUNNER)
    by_status["pending"] = pending.id
    for key, status in zip(keys[1:5], ("succeeded", "failed", "blocked", "waiting_input"), strict=True):
        run = start(backend, job, key)
        finish(backend, run, status)
        by_status[status] = run.step_id
    stale_run = start(backend, job, keys[5])
    finish(backend, stale_run)
    production.mark_stale([stale_run.step_id], reason="Eerder verouderd.", actor=RUNNER)
    by_status["stale"] = stale_run.step_id
    (skipped,) = production.ensure_steps(job.id, [(keys[6], "")], actor=RUNNER)
    production.skip_step(skipped.id, reason="Niet nodig.", actor=HUMAN)
    by_status["skipped"] = skipped.id
    running = start(backend, job, keys[7])
    by_status["running"] = running.step_id

    order = ["pending", "running", "succeeded", "failed", "blocked", "waiting_input", "stale", "skipped"]
    last = last_event_id(backend, job.project_id)
    changed = production.mark_stale([by_status[status] for status in order], reason="Invoer gewijzigd.", actor=RUNNER)
    assert [step.id for step in changed] == [by_status[s] for s in ("succeeded", "failed", "blocked", "waiting_input")]
    assert all(step.status == "stale" and step.status_reason == "Invoer gewijzigd." for step in changed)
    after = {step.id: step.status for step in production.list_steps(job.id)}
    assert [after[by_status[status]] for status in order] == [
        "pending", "running", "stale", "stale", "stale", "stale", "stale", "skipped"
    ]
    assert actions(backend, job.project_id, last) == ["step.status_changed"] * 4
    assert production.get_step(job.id, keys[6]).status == "skipped"  # overgeslagen wordt nooit vanzelf uitvoerbaar
    # Nog eens: er is niets meer te verouderen.
    assert production.mark_stale(list(after), reason="Nog eens.", actor=RUNNER) == []
    with pytest.raises(NotFoundError, match="Stap 999999 bestaat niet"):
        production.mark_stale([999_999], reason="x", actor=RUNNER)
    with pytest.raises(ValidationError, match="lijst"):
        production.mark_stale(5, reason="x", actor=RUNNER)


def test_complete_run_is_atomic(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    production = backend.production
    job = take(backend, new_job(backend))
    project_id = job.project_id
    first, second, old = (backend.scenes.create(project_id, f"Scène {n} (fictief)", "Tekst.") for n in (1, 2, 3))
    finish(backend, start(backend, job, "personalization"))
    production.ensure_steps(job.id, [("scene_art", f"scene:{old.id}")], actor=RUNNER)
    run = start(backend, job, "storyboard")

    def snapshot() -> tuple:
        return (
            production.get_run(run.id),
            production.list_steps(job.id),
            production.get_job(job.id),
            project_status(backend, project_id),
            last_event_id(backend, project_id),
        )

    kwargs = {
        "outputs": {"artifact_id": 12},
        "new_steps": [("scene_art", f"scene:{first.id}"), ("scene_art", f"scene:{second.id}")],
        "stale": [("personalization", "")],
        "skipped": [("scene_art", f"scene:{old.id}")],
        "job_status": "awaiting_human_review",
    }
    before = snapshot()
    # Het laatste onderdeel (de productie naar "wacht op beoordeling") weigert de database: er is nog geen
    # review-PDF. Dan is er niets veranderd, ook niet wat ervoor al was gedaan.
    with pytest.raises(ValidationError, match="review-PDF"):
        finish(backend, run, **kwargs)
    assert snapshot() == before
    # Een stap die niet bestaat in "stale": hetzelfde.
    with pytest.raises(ValidationError, match="heeft geen stap"):
        finish(backend, run, **{**kwargs, "stale": [("layout", "")]})
    assert snapshot() == before
    # Een fout halverwege (een crash van de code, hier nagebootst): hetzelfde.
    original = production_module.mark_stale_in

    def broken(*args: object, **kw: object) -> object:
        original(*args, **kw)
        raise RuntimeError("nagebootste fout halverwege complete_run")

    monkeypatch.setattr(production_module, "mark_stale_in", broken)
    with pytest.raises(RuntimeError, match="nagebootste fout"):
        finish(backend, run, **kwargs)
    monkeypatch.undo()
    assert snapshot() == before

    # Met een review-PDF lukt alles in één keer, met een logregel per onderdeel.
    review_pdf(backend, project_id)
    last = last_event_id(backend, project_id)
    done = finish(backend, run, **kwargs)
    assert (done.status, done.outputs) == ("succeeded", {"artifact_id": 12})
    steps = {(step.step_key, step.scope): step for step in production.list_steps(job.id)}
    assert steps[("storyboard", "")].status == "succeeded" and steps[("storyboard", "")].input_fingerprint == FP_A
    assert steps[("scene_art", f"scene:{first.id}")].status == "pending"
    assert steps[("scene_art", f"scene:{second.id}")].status == "pending"
    assert steps[("personalization", "")].status == "stale"
    assert steps[("scene_art", f"scene:{old.id}")].status == "skipped"
    job_after = production.get_job(job.id)
    assert (job_after.status, job_after.lease_owner, job_after.lease_expires_at) == ("awaiting_human_review", "", None)
    assert project_status(backend, project_id) == "in_review"
    assert actions(backend, project_id, last) == [
        "run.finished",
        "step.status_changed",  # storyboard: bezig -> gelukt
        "step.created",
        "step.created",
        "step.status_changed",  # personalisatie: verouderd
        "step.status_changed",  # oude scène: overgeslagen
        "job.status_changed",
        "project.updated",
    ]
    with pytest.raises(ConflictError, match="al afgerond"):
        finish(backend, run)


# ----------------------------------------------------------------------------
# Vervangen door een nieuwere intakeversie
# ----------------------------------------------------------------------------


def test_supersede_one_transaction(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    production = backend.production
    project_id = new_project(backend)
    old = take(backend, new_job(backend, project_id, mode="live", budget=3_000_000, approver=HUMAN))
    finish(backend, start(backend, old))
    newer = submit(backend, project_id)  # intakeversie 2
    new_config = {**LIVE_CONFIG, "note": "fictieve instellingen voor versie 2"}

    def supersede(**kwargs: object) -> JobRecord:
        values: dict = {"config": new_config, "budget_micros": 4_000_000, "actor": RUNNER, "owner": RUNNER, **kwargs}
        return production.supersede(old.id, values.pop("submission_id", newer), **values)

    before = (production.get_job(old.id), production.list_jobs(project_id), last_event_id(backend, project_id))
    with pytest.raises(ConflictError, match="Alleen die\\s+runner"):
        supersede(owner=OTHER_RUNNER)
    with pytest.raises(ConflictError):
        supersede(owner="")
    with pytest.raises(ValidationError, match="nieuwere intakeversie"):
        supersede(submission_id=old.submission_id)
    running = start(backend, old, "story_brief")
    with pytest.raises(ValidationError, match="Rond eerst de lopende stap"):
        supersede()
    finish(backend, running)
    before = (production.get_job(old.id), production.list_jobs(project_id), last_event_id(backend, project_id))

    # Een fout tussen het annuleren van de oude en het maken van de nieuwe: er verandert niets.
    def broken(*args: object, **kwargs: object) -> object:
        raise RuntimeError("nagebootste fout in supersede")

    monkeypatch.setattr(production_module, "_insert_job", broken)
    with pytest.raises(RuntimeError, match="nagebootste fout"):
        supersede()
    monkeypatch.undo()
    assert (production.get_job(old.id), production.list_jobs(project_id), last_event_id(backend, project_id)) == before

    last = last_event_id(backend, project_id)
    new = supersede()
    gone = production.get_job(old.id)
    assert (gone.status, gone.status_reason, gone.lease_owner, gone.lease_expires_at) == (
        "cancelled", "superseded", "", None
    )
    assert gone.finished_at is not None and gone.status_detail["submission_id"] == newer
    assert (new.status, new.mode, new.submission_id, new.supersedes_job_id, new.created_by) == (
        "queued", "live", newer, old.id, RUNNER
    )
    config = production.latest_config(new.id)
    assert (config.version_no, config.budget_micros, config.paid_calls_approved_by, config.config) == (
        1, 4_000_000, "", new_config
    )  # zonder goedkeurder: die geeft een mens opnieuw
    assert production.active_job(project_id) == new
    assert actions(backend, project_id, last) == ["job.status_changed", "job.created"]
    assert project_status(backend, project_id) == "in_production"
    with pytest.raises(ValidationError, match="al geannuleerd"):
        production.supersede(old.id, newer, config=new_config, budget_micros=1, actor=HUMAN)

    # Een productie die op een mens wacht, vervangt iedereen; het project gaat terug naar "in productie".
    waiting = reach(backend, "awaiting_human_review")
    assert project_status(backend, waiting.project_id) == "in_review"
    replacement = production.supersede(
        waiting.id, submit(backend, waiting.project_id), config=MOCK_CONFIG, budget_micros=0, actor=HUMAN
    )
    assert (replacement.status, replacement.mode) == ("queued", "mock")
    assert project_status(backend, waiting.project_id) == "in_production"

    # Een project op slot krijgt geen vervangende productie (A5).
    locked = reach(backend, "queued")
    later_submission = submit(backend, locked.project_id)
    backend.projects.set_archived(locked.project_id, True)
    with pytest.raises(ValidationError, match="gearchiveerd"):
        production.supersede(locked.id, later_submission, config=MOCK_CONFIG, budget_micros=0, actor=HUMAN)
    assert production.get_job(locked.id) == locked


# ----------------------------------------------------------------------------
# Hergebruik en overzicht
# ----------------------------------------------------------------------------


def test_find_run_by_fingerprint(backend: Backend) -> None:
    production = backend.production
    job = take(backend, new_job(backend))
    first = finish(backend, start(backend, job, fingerprint=FP_A), outputs={"artifact_id": 1})
    step_id = first.step_id
    production.mark_stale([step_id], reason="Invoer gewijzigd.", actor=RUNNER)
    finish(backend, start(backend, job, fingerprint=FP_B), "failed")
    production.reset_step(step_id, reason="Opnieuw.", actor=HUMAN)
    third = finish(backend, start(backend, job, fingerprint=FP_B), outputs={"artifact_id": 3})
    other = finish(backend, start(backend, job, "story_brief", fingerprint=FP_A))

    assert production.find_run_by_fingerprint(step_id, FP_A) == first
    assert production.find_run_by_fingerprint(step_id, FP_B) == third  # de mislukte uitvoering telt niet
    assert production.find_run_by_fingerprint(step_id, sha256_text("nooit gezien")) is None
    assert production.find_run_by_fingerprint(other.step_id, FP_A) == other  # alleen van deze stap
    with pytest.raises(ValidationError, match="vingerafdruk"):
        production.find_run_by_fingerprint(step_id, "kort")
    with pytest.raises(NotFoundError, match="bestaat niet"):
        production.find_run_by_fingerprint(2**70, FP_A)


class Clock:
    """Een klok die de test zet, voor de tijdstippen die ``core/production.py`` vastlegt."""

    def __init__(self, moment: str) -> None:
        self.moment = moment

    def __call__(self) -> str:
        return self.moment


def test_job_summary_costs_duration_switches(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    production = backend.production
    clock = Clock("2026-12-20T09:00:00.000Z")
    monkeypatch.setattr(production_module, "utc_now", clock)
    job = take(backend, new_job(backend, budget=1_000_000))

    clock.moment = "2026-12-20T09:00:10.000Z"
    first = start(backend, job, "personalization")
    clock.moment = "2026-12-20T09:00:20.000Z"
    new_roles = {"writer": {"provider": "mock", "model": "mock-tekst-3"}}
    changed = production.add_config_version(
        job.id, change_note="Een ander schrijfmodel (fictief).", actor=HUMAN, config={**MOCK_CONFIG, "roles": new_roles}
    )
    # INTEGRATIE (ronde 5, EF): vervang deze nep door core/ledger.py (LedgerService.start_call/finish_call).
    # Rijen in het grootboek van een proefproductie: er is geen dienst en er gaat niets over het netwerk.
    with backend.db.write() as conn:
        rows.call(conn, first.id, status="succeeded", estimated_cost_micros=500, cost_micros=300)
        failed = rows.call(conn, first.id, status="failed", failure_kind="temporary", estimated_cost_micros=200)
        fallback = rows.call(
            conn,
            first.id,
            fallback_of_call_id=failed,
            requested_model="mock-tekst-2",
            served_model="mock-tekst-2-20261201",  # een gedateerde versie van het gevraagde model: geen wissel
            status="succeeded",
            estimated_cost_micros=100,
            cost_micros=100,
            started_at="2026-12-20T09:00:40.000Z",
        )
    clock.moment = "2026-12-20T09:01:40.000Z"
    finish(backend, first, outputs={"artifact_id": 21})

    clock.moment = "2026-12-20T09:01:50.000Z"
    second = start(backend, job, "story_brief")
    with backend.db.write() as conn:
        painter = rows.call(
            conn,
            second.id,
            role="painter",
            kind="image",
            requested_model="mock-beeld-1",
            served_model="mock-beeld-9",  # de dienst gebruikte een ander model dan gevraagd
            status="succeeded",
            estimated_cost_micros=50,
            cost_micros=50,
            finished_at="2026-12-20T09:02:30.000Z",
        )
        rows.call(conn, second.id, role="checker", kind="vision", status="unknown_outcome", estimated_cost_micros=70)
    clock.moment = "2026-12-20T09:03:50.500Z"
    finish(backend, second)

    # Hergebruik (ontwerp §6.1): dezelfde invoer als de laatste geslaagde uitvoering, zonder handler.
    production.mark_stale([first.step_id], reason="Opnieuw nagekeken.", actor=RUNNER)
    clock.moment = "2026-12-20T09:04:00.000Z"
    reused = start(backend, job, "personalization")
    finish(backend, reused, outputs={"artifact_id": 21, "reused_from_run_id": first.id})
    (unused,) = production.ensure_steps(job.id, [("story_bible", "")], actor=RUNNER)

    summary = production.job_summary(job.id)
    assert summary.job == production.get_job(job.id) and summary.config == changed
    assert [step.step_key for step in summary.steps] == ["personalization", "story_brief", "story_bible"]
    assert summary.runs_per_step == {first.step_id: 2, second.step_id: 1, unused.id: 0}
    assert summary.cost_micros == 300 + 0 + 100 + 50 + 70  # mislukt zonder kosten telt niet; onbekend: de schatting
    assert (summary.mock_calls, summary.live_calls, summary.reused_runs) == (5, 0, 1)
    assert summary.duration_seconds == pytest.approx(90.0 + 120.5 + 0.0)
    assert summary.model_switches == (
        ModelSwitch(
            call_id=None,
            previous_call_id=None,
            step_key="",
            scope="",
            role="writer",
            from_model="mock-tekst-1",
            to_model="mock-tekst-3",
            served_model="",
            reason_kind="config_changed",
            reason_error="Een ander schrijfmodel (fictief).",
            created_at="2026-12-20T09:00:20.000Z",
            config_version_id=changed.id,
        ),
        ModelSwitch(
            call_id=fallback,
            previous_call_id=failed,
            step_key="personalization",
            scope="",
            role="writer",
            from_model="mock-tekst-1",
            to_model="mock-tekst-2",
            served_model="mock-tekst-2-20261201",
            reason_kind="temporary",
            reason_error="",
            created_at="2026-12-20T09:00:40.000Z",
        ),
        ModelSwitch(
            call_id=painter,
            previous_call_id=None,
            step_key="story_brief",
            scope="",
            role="painter",
            from_model="mock-beeld-1",
            to_model="mock-beeld-9",
            served_model="mock-beeld-9",
            reason_kind="served_model_differs",
            reason_error="",
            created_at="2026-12-20T09:02:30.000Z",
        ),
    )
    assert production.model_switches(job.id) == list(summary.model_switches)

    # Een echte productie telt haar aanroepen apart. Ook hier alleen een rij: geen echte aanroep.
    monkeypatch.undo()
    live_project = new_project(backend, "Echt (fictief)")
    production.set_project_budget(live_project, 10_000, actor=HUMAN)
    live = take(backend, new_job(backend, live_project, mode="live", budget=5_000, approver=HUMAN))
    live_run = start(backend, live)
    with backend.db.write() as conn:  # INTEGRATIE (ronde 5, EF): vervang deze nep door LedgerService.
        rows.call(conn, live_run.id, status="succeeded", estimated_cost_micros=1_000, cost_micros=900)
    live_summary = production.job_summary(live.id)
    assert (live_summary.mock_calls, live_summary.live_calls, live_summary.cost_micros) == (0, 1, 900)
    assert live_summary.model_switches == () and live_summary.reused_runs == 0


# ----------------------------------------------------------------------------
# Het project volgt de productie (ontwerp §3.8)
# ----------------------------------------------------------------------------


def project_changes(backend: Backend, project_id: int, after_id: int) -> list[tuple[str, str]]:
    return [
        (event.details["status"]["old"], event.details["status"]["new"])
        for event in reversed(backend.projects.events(project_id, limit=10_000))
        if event.id > after_id and event.action == "project.updated" and "status" in event.details
    ]


def test_project_follows_job_in_same_transaction(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    production = backend.production
    job = new_job(backend)
    project_id = job.project_id
    assert project_status(backend, project_id) == "draft"

    # Concept -> in productie bij de eerste reservering, in dezelfde transactie.
    last = last_event_id(backend, project_id)
    take(backend, job)
    assert project_status(backend, project_id) == "in_production"
    assert actions(backend, project_id, last) == ["job.lease_taken", "project.updated"]
    event = backend.projects.events(project_id, limit=1)[0]
    assert (event.details["job_status"], event.actor) == ("running", RUNNER)

    review_pdf(backend, project_id)
    production.release_lease(job.id, RUNNER, status="awaiting_human_review")
    assert project_status(backend, project_id) == "in_review"
    judge(backend, project_id, "changes_requested")
    production.set_status(job.id, "revision_requested", actor=HUMAN)
    assert project_status(backend, project_id) == "in_production"  # een revisie: terug in productie
    take(backend, production.get_job(job.id))
    review_pdf(backend, project_id)
    production.release_lease(job.id, RUNNER, status="awaiting_human_review")
    judge(backend, project_id, "approved")
    production.set_status(job.id, "approved", actor=HUMAN)
    assert project_status(backend, project_id) == "in_review"
    take(backend, production.get_job(job.id))
    release_pdf(backend, project_id)
    last = last_event_id(backend, project_id)
    production.release_lease(job.id, RUNNER, status="completed")
    # Eerst de productie, dan het project; wat ertussen ligt, loopt de toegestane overgangen af.
    assert actions(backend, project_id, last) == ["job.status_changed", "project.updated", "project.updated"]
    assert project_changes(backend, project_id, last) == [("in_production", "in_review"), ("in_review", "completed")]
    assert project_status(backend, project_id) == "completed"

    # Mislukt de projectovergang, dan is ook de productie niet veranderd (één transactie).
    other = take(backend, new_job(backend))
    review_pdf(backend, other.project_id)

    def broken(*args: object, **kwargs: object) -> object:
        raise RuntimeError("nagebootste fout in de projectovergang")

    monkeypatch.setattr(production_module, "apply_job_status", broken)
    with pytest.raises(RuntimeError, match="nagebootste fout"):
        production.release_lease(other.id, RUNNER, status="awaiting_human_review")
    monkeypatch.undo()
    assert production.get_job(other.id) == other
    assert project_status(backend, other.project_id) == "in_production"

    # De bouwsteen zelf: wat hij doet en wanneer hij niets doet.
    draft = new_project(backend, "Concept (fictief)")
    archived = new_project(backend, "Gearchiveerd (fictief)")
    backend.projects.set_archived(archived, True)
    last = last_event_id(backend, draft)
    with backend.db.write() as conn:
        assert apply_job_status(conn, draft, "queued", actor=HUMAN) is None  # concept: pas bij de eerste reservering
        assert apply_job_status(conn, draft, "cancelled", actor=HUMAN) is None  # geannuleerd laat het project staan
        assert apply_job_status(conn, draft, "awaiting_human_review", actor=HUMAN) == "in_review"
        assert apply_job_status(conn, draft, "approved", actor=HUMAN) is None  # al ter beoordeling
        assert apply_job_status(conn, draft, "queued", actor=HUMAN) == "in_production"  # een vervangende productie
        assert apply_job_status(conn, project_id, "running", actor=HUMAN) is None  # afgerond gaat nooit vanzelf terug
        assert apply_job_status(conn, archived, "running", actor=HUMAN) is None  # gearchiveerd: status ligt vast
        with pytest.raises(ValidationError, match="status van de productie"):
            apply_job_status(conn, draft, "onbekend", actor=HUMAN)
        with pytest.raises(ValidationError, match="status van de productie"):
            apply_job_status(conn, draft, ["running"], actor=HUMAN)  # type: ignore[arg-type]
    assert project_changes(backend, draft, last) == [
        ("draft", "in_production"), ("in_production", "in_review"), ("in_review", "in_production")
    ]
    assert (project_status(backend, project_id), project_status(backend, archived)) == ("completed", "draft")

    # Weigert de database de projectovergang, dan volgt een Nederlandse melding (geen kale IntegrityError).
    # Nagebootst met een tijdelijke trigger die alleen op deze ene verbinding bestaat.
    last = last_event_id(backend, draft)
    with backend.db.write() as conn:
        conn.execute(
            "CREATE TEMP TRIGGER proef_weigering BEFORE UPDATE OF status ON main.projects"
            " BEGIN SELECT RAISE(ABORT, 'projects: nagebootste weigering'); END"
        )
        with pytest.raises(ValidationError, match="weigert de status 'in_review'.*nagebootste weigering"):
            apply_job_status(conn, draft, "awaiting_human_review", actor=HUMAN)
        conn.execute("DROP TRIGGER temp.proef_weigering")
    assert (project_status(backend, draft), last_event_id(backend, draft)) == ("in_production", last)


def test_state_changes_are_guarded(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    """Elke wijziging van een stand noemt in de WHERE ook de stand die net is gelezen (lead-notitie 4).

    Binnen één BEGIN IMMEDIATE kan die stand niet intussen veranderen; hier bootsen we dat na met een
    verouderde rij, om te zien dat de bewaking dan weigert en er niets verandert.
    """
    job = take(backend, new_job(backend))
    before = (backend.production.get_job(job.id), last_event_id(backend, job.project_id))
    with backend.db.write() as conn:
        with pytest.raises(ConflictError, match="veranderde intussen"):
            production_module._guarded(
                conn,
                "UPDATE production_jobs SET status = 'cancelled' WHERE id = ? AND status = ?",
                (job.id, "queued"),  # verouderd: de productie loopt al
                f"Productie {job.id}",
            )
    assert (backend.production.get_job(job.id), last_event_id(backend, job.project_id)) == before

    # Het project: een verouderde rij ("concept" terwijl het al "in productie" is) wordt geweigerd.
    import kinderboek.core.projects as projects_module

    real = projects_module.require_project

    def stale(conn: sqlite3.Connection, project_id: int) -> dict:
        return {**dict(real(conn, project_id)), "status": "draft"}

    monkeypatch.setattr(projects_module, "require_project", stale)
    with backend.db.write() as conn:
        with pytest.raises(ValidationError, match="veranderde intussen van status"):
            apply_job_status(conn, job.project_id, "running", actor=HUMAN)
    monkeypatch.undo()
    assert project_status(backend, job.project_id) == "in_production"
    assert last_event_id(backend, job.project_id) == before[1]


# ----------------------------------------------------------------------------
# Getallen die SQLite niet kan bewaren (bevinding GEH-X1)
# ----------------------------------------------------------------------------


def test_huge_ids_are_not_found(backend: Backend) -> None:
    production = backend.production
    job = new_job(backend)
    for huge in (2**70, -(2**70), 2**63):
        with pytest.raises(NotFoundError, match="bestaat niet"):
            backend.projects.get(huge)
        assert backend.projects.find(huge) is None
        assert backend.projects.events(huge) == []
        with pytest.raises(NotFoundError, match="bestaat niet"):
            backend.books.begin_export(huge, actor=HUMAN)  # via require_project (bevinding GEH-X1)
        for call in (
            lambda: production.get_job(huge),
            lambda: production.latest_config(huge),
            lambda: production.list_steps(huge),
            lambda: production.runs(huge),
            lambda: production.get_run(huge),
            lambda: production.active_job(huge),
            lambda: production.project_budget(huge),
            lambda: production.list_jobs(huge),
            lambda: production.set_project_budget(huge, 1, actor=HUMAN),
            lambda: production.reset_step(huge, reason="x", actor=HUMAN),
            lambda: production.acquire_lease(huge, RUNNER),
            lambda: production.create_job(huge, 1, mode="mock", config={}, budget_micros=0, actor=HUMAN),
            lambda: production.create_job(job.project_id, huge, mode="mock", config={}, budget_micros=0, actor=HUMAN),
            lambda: production.recover_interrupted(job_id=huge, actor=HUMAN),
        ):
            with pytest.raises(NotFoundError, match="bestaat niet"):
                call()
    # Ook een waarheidswaarde of tekst is geen nummer van een productie.
    for odd in (True, "1", 1.0, None):
        with pytest.raises(NotFoundError, match="bestaat niet"):
            production.get_job(odd)  # type: ignore[arg-type]
