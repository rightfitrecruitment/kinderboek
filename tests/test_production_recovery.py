"""Reservering, herstel na een onderbreking en afscherming (ontwerp §6.5 en §6.6).

Een runner die wegvalt, laat een productie op 'running' achter met een reservering die verloopt. De volgende
runner herstelt (``recover_interrupted``) en neemt over (``acquire_lease``). Een runner die zijn reservering
kwijt is maar nog doorwerkt (een "zombie"), schrijft niets meer (``Database.fenced``). En ``complete_run`` is
één transactie: valt het proces daarin weg, dan is er niets half gedaan.

Tijd: de reservering rekent met ``now`` van de test (``at``), ver na vandaag; zo hangt geen test af van de klok.
Het wegvallen van het proces bootsen we na met ``SimulatedCrash`` (een ``BaseException``, zoals het einde van
een proces niet als gewone fout wordt opgevangen); de open transactie wordt dan teruggedraaid, zoals SQLite dat
na een echte crash ook doet. Alle gegevens zijn fictief; er gaat niets over het netwerk.
"""

from __future__ import annotations

import contextvars
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import schema_rows as rows
from kinderboek.core import Backend
from kinderboek.core import production as production_module
from kinderboek.core.db import Fence
from kinderboek.core.errors import ConflictError, ValidationError
from kinderboek.core.production import JobRecord, RecoveryReport
from test_production import (
    HUMAN,
    LIVE_CONFIG,
    MOCK_CONFIG,
    OTHER_RUNNER,
    RUNNER,
    actions,
    finish,
    judge,
    last_event_id,
    new_job,
    new_project,
    project_status,
    release_pdf,
    review_pdf,
    start,
    submit,
    take,
)

THIRD_RUNNER = "engine:runner-3"
#: Een runner die nergens meedoet.
OUTSIDER = "engine:buitenstaander"
NOTHING = RecoveryReport((), (), (), ())
_START = datetime(2031, 1, 6, 9, 0, tzinfo=UTC)


def at(seconds: float) -> str:
    """Een tijdstip ``seconds`` na het begin van de proef, in de vorm van ``utc_now``."""
    return (_START + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class SimulatedCrash(BaseException):
    """Het proces valt weg (nagebootst). Geen ``Exception``: niets in de code vangt dit als gewone fout op."""


def crash(*args: object, **kwargs: object) -> None:
    raise SimulatedCrash("het proces valt hier weg")


def state(backend: Backend, job: JobRecord) -> tuple:
    """Alles wat een onderbreking zou kunnen raken, om te vergelijken."""
    production = backend.production
    steps = production.list_steps(job.id)
    return (
        production.get_job(job.id),
        steps,
        [production.runs(step.id) for step in steps],
        project_status(backend, job.project_id),
        last_event_id(backend, job.project_id),
    )


# ----------------------------------------------------------------------------
# De reservering
# ----------------------------------------------------------------------------


def test_acquire_lease_one_winner(backend: Backend) -> None:
    production = backend.production
    job = new_job(backend)
    contenders = [f"engine:runner-{number}" for number in range(1, 5)]
    barrier = threading.Barrier(len(contenders))
    results: dict[str, JobRecord | None] = {}

    def contend(name: str) -> None:
        barrier.wait()
        results[name] = production.acquire_lease(job.id, name, seconds=600, now=at(0))

    threads = [threading.Thread(target=contend, args=(name,)) for name in contenders]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    winners = [name for name, taken in results.items() if taken is not None]
    assert len(results) == 4 and len(winners) == 1
    (winner,) = winners
    held = production.get_job(job.id)
    assert (held.status, held.lease_owner, held.lease_expires_at) == ("running", winner, at(600))
    assert actions(backend, job.project_id).count("job.lease_taken") == 1

    # Binnen de reservering neemt niemand over, ook de eigenaar zelf niet (die verlengt).
    for name in (OTHER_RUNNER, winner):
        assert production.acquire_lease(job.id, name, now=at(599)) is None
    renewed = production.renew_lease(job.id, winner, seconds=300, now=at(100))
    assert renewed.lease_expires_at == at(400)
    with pytest.raises(ConflictError, match="niet van"):
        production.renew_lease(job.id, OUTSIDER, now=at(100))

    # Na het verlopen neemt een ander over. Wat de vorige runner open liet, wordt eerst hersteld.
    loser = next(name for name in contenders if name != winner)
    run = start(backend, held, owner=winner)
    assert production.acquire_lease(job.id, loser, now=at(399)) is None
    taken = production.acquire_lease(job.id, loser, seconds=600, now=at(401))
    assert taken is not None and (taken.lease_owner, taken.lease_expires_at) == (loser, at(1001))
    assert production.get_run(run.id).status == "interrupted"
    assert production.list_steps(job.id)[0].status == "pending"
    event = backend.projects.events(job.project_id, limit=1)[0]
    assert (event.action, event.details["previous_owner"], event.details["owner"]) == ("job.lease_taken", winner, loser)

    # Wat een reservering niet kan zijn.
    for seconds in (0, -1, 7 * 24 * 3600 + 1, 1.5, True, "900"):
        with pytest.raises(ValidationError, match="seconden"):
            production.acquire_lease(job.id, OTHER_RUNNER, seconds=seconds)
    for now in ("2031-01-06 09:00:00", "2031-13-01T09:00:00.000Z", "2031-02-30T09:00:00.000Z", "gisteren", 5):
        with pytest.raises(ValidationError, match="tijdstip|bestaat niet"):
            production.acquire_lease(job.id, OTHER_RUNNER, now=now)
    for owner in ("", "  ", None):
        with pytest.raises(ValidationError, match="runner"):
            production.acquire_lease(job.id, owner)  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="9999"):
        production.acquire_lease(job.id, OTHER_RUNNER, seconds=3600, now="9999-12-31T23:30:00.000Z")


def test_release_lease_wrong_owner_conflict(backend: Backend) -> None:
    production = backend.production
    job = take(backend, new_job(backend))
    noor = take(backend, new_job(backend, new_project(backend, "Noor (fictief)")), OTHER_RUNNER)
    run = start(backend, job)
    # De echte intake (C2) schrijft een logregel; daarom komt de nieuwere versie vóór de vergelijking hieronder.
    later_submission = submit(backend, job.project_id)
    before = state(backend, job)
    with pytest.raises(ConflictError, match=f"van runner '{RUNNER}', niet van '{OTHER_RUNNER}'"):
        production.release_lease(job.id, OTHER_RUNNER, status="queued")
    with pytest.raises(ConflictError):
        production.renew_lease(job.id, OTHER_RUNNER)
    with pytest.raises(ConflictError, match="overgenomen"):
        finish(backend, run, owner=OTHER_RUNNER)
    with pytest.raises(ConflictError, match="Alleen die\\s+runner"):
        production.supersede(job.id, later_submission, config=MOCK_CONFIG, budget_micros=0, actor=HUMAN,
                             owner=OTHER_RUNNER)
    assert state(backend, job) == before

    # De eigenaar: eerst de lopende stap afronden, dan een toegestane volgende status.
    with pytest.raises(ValidationError, match="Rond eerst de lopende stap"):
        production.release_lease(job.id, RUNNER, status="queued")
    finish(backend, run)
    with pytest.raises(ValidationError, match="kies de volgende status"):
        production.release_lease(job.id, RUNNER, status="running")
    with pytest.raises(ValidationError, match="kan niet van"):
        production.release_lease(job.id, RUNNER, status="approved")
    released = production.release_lease(job.id, RUNNER, status="queued")
    assert (released.status, released.lease_owner, released.lease_expires_at) == ("queued", "", None)
    with pytest.raises(ConflictError, match="niet gereserveerd"):
        production.release_lease(job.id, RUNNER, status="queued")
    with pytest.raises(ConflictError, match="niet gereserveerd"):
        production.renew_lease(job.id, RUNNER)

    # Twee projecten naast elkaar: elke runner alleen de eigen reservering.
    with pytest.raises(ConflictError):
        production.release_lease(noor.id, RUNNER, status="queued")
    assert production.release_lease(noor.id, OTHER_RUNNER, status="queued").status == "queued"


def test_engine_actor_cannot_approve_paid_calls(backend: Backend) -> None:
    production = backend.production
    project_id = new_project(backend)
    submission = submit(backend, project_id)
    for name in (RUNNER, "ENGINE:Runner", "engine:"):
        with pytest.raises(ValidationError, match="alleen een mens"):
            production.create_job(project_id, submission, mode="live", config=LIVE_CONFIG, budget_micros=1_000_000,
                                  paid_calls_approved_by=name, actor=HUMAN)
    job = new_job(backend, project_id, mode="live", budget=1_000_000)
    with pytest.raises(ValidationError, match="alleen een mens"):
        production.add_config_version(job.id, change_note="Goedkeuren.", actor=HUMAN, paid_calls_approved_by=RUNNER)
    with pytest.raises(ValidationError, match="moet een mens zijn"):
        production.add_config_version(job.id, change_note="Goedkeuren.", actor=RUNNER, paid_calls_approved_by=HUMAN)
    with pytest.raises(ValidationError, match="moet een mens zijn"):
        production.set_project_budget(project_id, 1_000_000, actor=RUNNER)
    assert production.latest_config(job.id).paid_calls_approved_by == ""

    # Ook de database weigert de engine als goedkeurder, en een betaalde aanroep zonder goedkeuring.
    with backend.db.write() as conn, pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        rows.job_config(conn, job.id, paid_calls_approved_by=RUNNER, budget_micros=1)
    production.set_project_budget(project_id, 1_000_000, actor=HUMAN)
    run = start(backend, take(backend, job))
    with backend.db.write() as conn, pytest.raises(sqlite3.IntegrityError, match="een mens heeft goedgekeurd"):
        rows.call(conn, run.id)  # een rij, geen echte aanroep: er gaat niets over het netwerk

    # Een mens kan het wel; een vervangende productie begint weer zonder goedkeurder.
    approved = production.add_config_version(
        job.id, change_note="Goedgekeurd door een mens.", actor=HUMAN, paid_calls_approved_by=HUMAN
    )
    assert approved.paid_calls_approved_by == HUMAN
    finish(backend, run)
    replacement = production.supersede(
        job.id, submit(backend, project_id), config=LIVE_CONFIG, budget_micros=1_000_000, actor=RUNNER, owner=RUNNER
    )
    assert production.latest_config(replacement.id).paid_calls_approved_by == ""


# ----------------------------------------------------------------------------
# Herstel na een runner die wegviel (ontwerp §6.5)
# ----------------------------------------------------------------------------


def test_expired_lease_recovery_order(backend: Backend) -> None:
    production = backend.production
    job = take(backend, new_job(backend, budget=1_000_000), now=at(0), seconds=60)
    finish(backend, start(backend, job, "personalization"))
    run = start(backend, job, "story_brief")
    # INTEGRATIE (ronde 5, EF): vervang deze nep door core/ledger.py (LedgerService.start_call/finish_call).
    with backend.db.write() as conn:
        open_calls = (
            rows.call(conn, run.id, estimated_cost_micros=40),
            rows.call(conn, run.id, role="checker", kind="vision", estimated_cost_micros=60),
        )
        rows.call(conn, run.id, role="painter", status="succeeded", estimated_cost_micros=10, cost_micros=10)
    other = take(backend, new_job(backend, new_project(backend, "Noor (fictief)")), now=at(0), seconds=30)
    valid = take(backend, new_job(backend, new_project(backend, "Sem (fictief)")), now=at(0), seconds=3_600)

    # Zolang de reservering geldt, gebeurt er niets.
    before = state(backend, job)
    assert production.recover_interrupted(job_id=job.id, now=at(59), actor=THIRD_RUNNER) == NOTHING
    assert state(backend, job) == before

    last = last_event_id(backend, job.project_id)
    report = production.recover_interrupted(now=at(61), actor=THIRD_RUNNER)
    assert report == RecoveryReport(open_calls, (run.id,), (run.step_id,), (job.id, other.id))

    # (1) open aanroepen: afloop onbekend, mogelijk betaald; de schatting telt mee.
    with backend.db.read() as conn:
        calls = conn.execute(
            "SELECT id, status, outcome, failure_kind, possibly_paid, finished_at FROM provider_calls ORDER BY id"
        ).fetchall()
    assert [tuple(call)[:5] for call in calls] == [
        (open_calls[0], "unknown_outcome", "interrupted", "interrupted", 1),
        (open_calls[1], "unknown_outcome", "interrupted", "interrupted", 1),
        (calls[2]["id"], "succeeded", "ok", "", 0),
    ]
    assert production.job_summary(job.id).cost_micros == 40 + 60 + 10
    # (2) de lopende uitvoering is onderbroken; (3) de stap begint opnieuw; de geslaagde stap blijft.
    interrupted = production.get_run(run.id)
    assert (interrupted.status, interrupted.error_kind) == ("interrupted", "interrupted")
    assert interrupted.finished_at is not None and RUNNER in interrupted.error_message
    assert [(step.step_key, step.status) for step in production.list_steps(job.id)] == [
        ("personalization", "succeeded"), ("story_brief", "pending")
    ]
    # (4) de productie staat weer in de wachtrij, zonder reservering; het project blijft "in productie".
    requeued = production.get_job(job.id)
    assert (requeued.status, requeued.status_reason, requeued.lease_owner, requeued.lease_expires_at) == (
        "queued", "", "", None
    )
    assert project_status(backend, job.project_id) == "in_production"
    assert actions(backend, job.project_id, last) == [
        "ledger.call_unknown_outcome",
        "ledger.call_unknown_outcome",
        "run.finished",
        "step.status_changed",
        "job.recovered",
    ]
    assert production.get_job(other.id).status == "queued"
    assert production.get_job(valid.id) == valid  # een geldige reservering blijft staan

    # Nog eens herstellen verandert niets; de volgende runner gaat verder met een nieuwe uitvoering.
    assert production.recover_interrupted(job_id=job.id, now=at(61), actor=THIRD_RUNNER) == NOTHING
    take(backend, requeued, OTHER_RUNNER, now=at(62))
    again = start(backend, requeued, "story_brief", owner=OTHER_RUNNER)
    assert again.run_no == 2 and again.runner == OTHER_RUNNER


def test_recover_twice_does_not_interrupt_new_owner(backend: Backend) -> None:
    production = backend.production
    job = take(backend, new_job(backend), now=at(0), seconds=60)
    start(backend, job)
    assert production.recover_interrupted(job_id=job.id, now=at(61), actor=OTHER_RUNNER).jobs_requeued == (job.id,)
    take(backend, job, OTHER_RUNNER, now=at(61), seconds=600)
    new_run = start(backend, job, owner=OTHER_RUNNER)

    # Een tweede, late hersteller met dezelfde kijk op de tijd: de nieuwe eigenaar heeft een geldige reservering.
    last = last_event_id(backend, job.project_id)
    for kwargs in ({"job_id": job.id}, {}):
        assert production.recover_interrupted(now=at(61), actor=THIRD_RUNNER, **kwargs) == NOTHING
    assert production.acquire_lease(job.id, THIRD_RUNNER, now=at(62)) is None
    assert production.get_run(new_run.id).status == "running"
    assert production.get_job(job.id).lease_owner == OTHER_RUNNER
    assert last_event_id(backend, job.project_id) == last

    # Verloopt ook die reservering, en herstellen twee runners tegelijk: één herstelt, de ander doet niets.
    barrier = threading.Barrier(2)

    def recover(name: str) -> RecoveryReport:
        barrier.wait()
        return production.recover_interrupted(job_id=job.id, now=at(700), actor=name)

    with ThreadPoolExecutor(max_workers=2) as pool:
        reports = list(pool.map(recover, (RUNNER, THIRD_RUNNER)))
    assert sorted(reports, key=lambda report: len(report.jobs_requeued)) == [
        NOTHING, RecoveryReport((), (new_run.id,), (new_run.step_id,), (job.id,))
    ]
    assert actions(backend, job.project_id, last).count("job.recovered") == 1


# ----------------------------------------------------------------------------
# Een crash binnen complete_run: niets half (ontwerp §6.5)
# ----------------------------------------------------------------------------


def test_crash_in_complete_run_storyboard(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    production = backend.production
    job = take(backend, new_job(backend), now=at(0), seconds=60)
    scenes = [backend.scenes.create(job.project_id, f"Scène {n} (fictief)", "Tekst.") for n in (1, 2)]
    finish(backend, start(backend, job, "personalization"))
    run = start(backend, job, "storyboard")
    new_steps = [("scene_art", f"scene:{scene.id}") for scene in scenes]
    before = state(backend, job)

    # Het proces valt weg nadat de nieuwe stappen al zijn aangemaakt, nog in dezelfde transactie.
    original = production_module.ensure_steps_in

    def ensure_then_crash(*args: object, **kwargs: object) -> object:
        original(*args, **kwargs)
        crash()

    monkeypatch.setattr(production_module, "ensure_steps_in", ensure_then_crash)
    with pytest.raises(SimulatedCrash):
        finish(backend, run, outputs={"artifact_id": 3}, new_steps=new_steps, stale=[("personalization", "")])
    monkeypatch.undo()
    assert state(backend, job) == before  # geen scènestap, geen verouderde stap, de uitvoering loopt nog

    # Na het verlopen herstelt de volgende runner; de stap loopt opnieuw en alles komt er in één keer bij.
    assert production.recover_interrupted(job_id=job.id, now=at(61), actor=OTHER_RUNNER).runs_interrupted == (run.id,)
    take(backend, job, OTHER_RUNNER, now=at(62))
    again = start(backend, job, "storyboard", owner=OTHER_RUNNER)
    assert again.run_no == 2
    finish(backend, again, owner=OTHER_RUNNER, outputs={"artifact_id": 3}, new_steps=new_steps,
           stale=[("personalization", "")])
    steps = {(step.step_key, step.scope): step.status for step in production.list_steps(job.id)}
    assert steps == {
        ("personalization", ""): "stale",
        ("storyboard", ""): "succeeded",
        **{pair: "pending" for pair in new_steps},
    }


def test_crash_in_complete_run_await_review(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    production = backend.production
    job = take(backend, new_job(backend), now=at(0), seconds=60)
    review_pdf(backend, job.project_id)
    run = start(backend, job, "await_review")
    before = state(backend, job)

    # Het proces valt weg nadat de uitvoering en de stap al zijn bijgewerkt, vlak voor de productie.
    monkeypatch.setattr(production_module, "_release_in", crash)
    with pytest.raises(SimulatedCrash):
        finish(backend, run, job_status="awaiting_human_review")
    monkeypatch.undo()
    assert state(backend, job) == before
    assert production.get_job(job.id).lease_owner == RUNNER
    assert project_status(backend, job.project_id) == "in_production"

    production.recover_interrupted(job_id=job.id, now=at(61), actor=OTHER_RUNNER)
    take(backend, job, OTHER_RUNNER, now=at(62))
    again = start(backend, job, "await_review", owner=OTHER_RUNNER)
    finish(backend, again, owner=OTHER_RUNNER, job_status="awaiting_human_review")
    waiting = production.get_job(job.id)
    assert (waiting.status, waiting.lease_owner) == ("awaiting_human_review", "")
    assert project_status(backend, job.project_id) == "in_review"
    assert production.get_step(job.id, "await_review").status == "succeeded"


def test_crash_in_complete_run_release(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    production = backend.production
    job = take(backend, new_job(backend), now=at(0), seconds=600)
    review_pdf(backend, job.project_id)
    production.release_lease(job.id, RUNNER, status="awaiting_human_review")
    judge(backend, job.project_id, "approved")
    production.set_status(job.id, "approved", actor=HUMAN)
    job = take(backend, job, now=at(10), seconds=60)
    release_pdf(backend, job.project_id)
    run = start(backend, job, "release")
    before = state(backend, job)

    # Het proces valt weg nadat de productie al op "afgerond" stond, vlak voor het project.
    monkeypatch.setattr(production_module, "apply_job_status", crash)
    with pytest.raises(SimulatedCrash):
        finish(backend, run, job_status="completed")
    monkeypatch.undo()
    assert state(backend, job) == before
    assert production.get_job(job.id).finished_at is None and project_status(backend, job.project_id) == "in_production"

    production.recover_interrupted(job_id=job.id, now=at(71), actor=OTHER_RUNNER)
    take(backend, job, OTHER_RUNNER, now=at(72))
    finish(backend, start(backend, job, "release", owner=OTHER_RUNNER), owner=OTHER_RUNNER, job_status="completed")
    done = production.get_job(job.id)
    assert (done.status, done.lease_owner) == ("completed", "") and done.finished_at is not None
    assert project_status(backend, job.project_id) == "completed"


# ----------------------------------------------------------------------------
# Het project rechtzetten (ontwerp §3.8 en §6.5)
# ----------------------------------------------------------------------------


def test_reconcile_project_status(backend: Backend) -> None:
    production = backend.production
    job = take(backend, new_job(backend))
    project_id = job.project_id
    review_pdf(backend, project_id)
    # Losse SQL (oude gegevens, een handmatige wijziging): de productie wacht op beoordeling, het project niet.
    with backend.db.write() as conn:
        rows.advance(conn, "production_jobs", job.id, "awaiting_human_review")
    assert project_status(backend, project_id) == "in_production"
    assert production.project_follows(job.id) == "in_review"
    production.reconcile(job.id, actor=HUMAN)
    assert project_status(backend, project_id) == "in_review"
    assert production.project_follows(job.id) is None
    last = last_event_id(backend, project_id)
    for _ in range(2):  # idempotent: geen wijziging en geen logregel
        assert production.reconcile(job.id, actor=HUMAN) == production.get_job(job.id)
    assert last_event_id(backend, project_id) == last

    # Een concept met een lopende productie (losse SQL): naar "in productie".
    draft = new_job(backend)
    with backend.db.write() as conn:
        rows.advance(conn, "production_jobs", draft.id, "running")
    production.reconcile(draft.id, actor=HUMAN)
    assert project_status(backend, draft.project_id) == "in_production"

    # Een afgeronde productie van een project dat een mens daarna heropende: het project blijft heropend.
    done = take(backend, new_job(backend))
    review_pdf(backend, done.project_id)
    judge(backend, done.project_id, "approved")
    release_pdf(backend, done.project_id)
    production.release_lease(done.id, RUNNER, status="completed")
    assert project_status(backend, done.project_id) == "completed"
    backend.projects.reopen(done.project_id, "Fictieve reden: nog een correctie in de tekst.")
    assert production.project_follows(done.id) is None
    production.reconcile(done.id, actor=HUMAN)
    assert project_status(backend, done.project_id) == "in_production"
    # Ook een oudere productie telt niet meer zodra er een nieuwere is.
    newer = new_job(backend, done.project_id)
    production.set_status(newer.id, "cancelled", actor=HUMAN, reason="cancelled_by_human")
    production.reconcile(done.id, actor=HUMAN)
    assert project_status(backend, done.project_id) == "in_production"

    # Geannuleerd laat het project staan; een gearchiveerd project verandert niet van status.
    cancelled = new_job(backend)
    production.set_status(cancelled.id, "cancelled", actor=HUMAN, reason="cancelled_by_human")
    production.reconcile(cancelled.id, actor=HUMAN)
    assert project_status(backend, cancelled.project_id) == "draft"
    archived = new_job(backend)
    with backend.db.write() as conn:
        rows.advance(conn, "production_jobs", archived.id, "running")
    backend.projects.set_archived(archived.project_id, True)
    production.reconcile(archived.id, actor=HUMAN)
    assert project_status(backend, archived.project_id) == "draft"
    assert production.project_follows(archived.id) is None


def test_release_while_project_in_production(backend: Backend) -> None:
    production = backend.production
    job = take(backend, new_job(backend))
    project_id = job.project_id

    # "Wacht op invoer" houdt het project in productie: geen projectregel.
    last = last_event_id(backend, project_id)
    production.release_lease(job.id, RUNNER, status="needs_input", reason="clarification_needed")
    assert project_status(backend, project_id) == "in_production"
    assert actions(backend, project_id, last) == ["job.status_changed"]
    production.set_status(job.id, "queued", actor=HUMAN)
    take(backend, production.get_job(job.id))

    # Een mens zette het project in het Lab al op "ter beoordeling"; tegengehouden zet het terug.
    backend.projects.update(project_id, status="in_review")
    production.release_lease(job.id, RUNNER, status="blocked", reason="provider_unavailable")
    assert project_status(backend, project_id) == "in_production"
    production.set_status(job.id, "queued", actor=HUMAN)
    take(backend, production.get_job(job.id))

    # Rechtstreeks afronden vanuit "in productie": het project loopt beide overgangen af, in dezelfde transactie.
    review_pdf(backend, project_id)
    judge(backend, project_id, "approved")
    release_pdf(backend, project_id)
    last = last_event_id(backend, project_id)
    production.release_lease(job.id, RUNNER, status="completed")
    assert project_status(backend, project_id) == "completed"
    changes = [event for event in reversed(backend.projects.events(project_id, limit=10)) if event.id > last]
    assert [(event.action, event.details.get("status")) for event in changes] == [
        ("job.status_changed", None),
        ("project.updated", {"old": "in_production", "new": "in_review"}),
        ("project.updated", {"old": "in_review", "new": "completed"}),
    ]


# ----------------------------------------------------------------------------
# Afscherming van een runner die zijn reservering kwijt is (ontwerp §6.6)
# ----------------------------------------------------------------------------


def lose_lease(backend: Backend, job: JobRecord) -> None:
    """Een andere runner herstelt de productie en neemt haar over (in een andere thread, zoals in het echt)."""

    def take_over() -> None:
        backend.production.recover_interrupted(job_id=job.id, now=at(61), actor=OTHER_RUNNER)
        take(backend, job, OTHER_RUNNER, now=at(62))

    thread = threading.Thread(target=take_over)
    thread.start()
    thread.join()
    assert backend.production.get_job(job.id).lease_owner == OTHER_RUNNER


def test_zombie_writes_refused(backend: Backend) -> None:
    production = backend.production
    job = take(backend, new_job(backend), now=at(0), seconds=60)
    run = start(backend, job)
    with backend.db.fenced(Fence(run.id, RUNNER)):
        # Zolang de reservering geldt, schrijft de runner gewoon, ook via de bestaande services.
        mila = backend.bible.create_entity(job.project_id, "character", "Mila", {"hair": "bruine krullen"})
        production.renew_lease(job.id, RUNNER, seconds=30, now=at(20))

        lose_lease(backend, job)
        last = last_event_id(backend, job.project_id)
        for write in (
            lambda: backend.bible.create_entity(job.project_id, "character", "Noor", {"hair": "zwart"}),
            lambda: backend.bible.update_entity(mila.id, name="Mila", data={"hair": "rood"}),
            lambda: backend.projects.update(job.project_id, description="Van een zombie."),
            lambda: production.renew_lease(job.id, RUNNER),
            lambda: production.ensure_steps(job.id, [("story_brief", "")], actor=RUNNER),
            lambda: finish(backend, run),
        ):
            with pytest.raises(ConflictError, match="overgenomen"):
                write()
        # Lezen gaat gewoon door; er is niets vastgelegd.
        assert [entity.name for entity in backend.bible.list_entities(job.project_id, "character")] == ["Mila"]
        assert last_event_id(backend, job.project_id) == last
    assert production.get_run(run.id).status == "interrupted"
    assert production.get_job(job.id).lease_owner == OTHER_RUNNER

    # Na het blok is er geen afscherming meer: deze thread schrijft weer gewoon.
    assert backend.projects.update(job.project_id, description="Na het blok.").description == "Na het blok."


def test_fence_does_not_leak_to_other_threads(backend: Backend, tmp_path: Path) -> None:
    production = backend.production
    job = take(backend, new_job(backend), now=at(0), seconds=60)
    dead = start(backend, job)
    lose_lease(backend, job)
    live_run = start(backend, job, "story_brief", owner=OTHER_RUNNER)
    other_backend = Backend(tmp_path / "tweede-datamap")
    results: dict[str, str] = {}

    def elsewhere() -> None:
        results["thread"] = backend.projects.update(job.project_id, description="Uit een andere thread.").description

    with backend.db.fenced(Fence(dead.id, RUNNER)):
        with pytest.raises(ConflictError):
            backend.projects.update(job.project_id, description="Afgeschermd.")
        # Een nieuwe thread erft de afscherming niet ...
        thread = threading.Thread(target=elsewhere)
        thread.start()
        thread.join()
        with ThreadPoolExecutor(max_workers=1) as pool:
            results["pool"] = pool.submit(
                lambda: backend.projects.update(job.project_id, description="Uit de pool.").description
            ).result()
        # ... ook niet als hij de context wel meekrijgt (zoals met Python 3.14 en thread_inherit_context).
        def with_context() -> None:
            results["copied"] = backend.projects.update(job.project_id, description="Met de context.").description

        copied = threading.Thread(target=contextvars.copy_context().run, args=(with_context,))
        copied.start()
        copied.join()
        # ... en een andere database valt er niet onder.
        results["other"] = other_backend.projects.create("Tweede datamap (fictief)").title
        # Een binnenste afscherming van dezelfde database geldt in haar blok; daarna weer de buitenste.
        with backend.db.fenced(Fence(live_run.id, OTHER_RUNNER)):
            results["inner"] = backend.projects.update(job.project_id, description="Binnen.").description
        with pytest.raises(ConflictError):
            backend.projects.update(job.project_id, description="Weer afgeschermd.")
    assert results == {
        "thread": "Uit een andere thread.",
        "pool": "Uit de pool.",
        "copied": "Met de context.",
        "other": "Tweede datamap (fictief)",
        "inner": "Binnen.",
    }
    assert backend.projects.get(job.project_id).description == "Binnen."
    assert production.get_run(live_run.id).status == "running"

    # Wat geen afscherming is, wordt geweigerd voordat er iets gebeurt.
    for bad in (object(), Fence(2**70, RUNNER), Fence(True, RUNNER), Fence(1, ""), Fence(1, "  ")):
        with pytest.raises(ValidationError, match="afscherming"):
            with backend.db.fenced(bad):  # type: ignore[arg-type]
                pass
    # Een uitvoering die niet bestaat: elke schrijfactie in het blok wordt geweigerd.
    with backend.db.fenced(Fence(999_999, RUNNER)), pytest.raises(ConflictError):
        backend.projects.update(job.project_id, description="Nergens van.")
