"""Producties: de opdracht, haar instellingen, het budget van het project, stappen, uitvoeringen en de reservering.

Een productie (``production_jobs``) maakt één boek voor één intakeversie. Ze doorloopt de stappen van de
keten (``production_steps``); elke uitvoering van een stap is geschiedenis (``step_runs``). Wat de engine
mag uitgeven, staat in versies van de instellingen (``production_job_configs``: budget en, bij een echte
productie, wie betaalde aanroepen goedkeurde) en in versies van het budget van het project
(``project_budgets``). Alleen een mens zet een budget, verhoogt het of keurt betaalde aanroepen goed.

De statussen volgen de tabellen van ontwerp §3 (``taxonomy.JOB_TRANSITIONS`` en ``STEP_TRANSITIONS``). Deze
module weigert eerst, met een Nederlandse melding; de database (migratie 0006) weigert het ook. Een nieuwe
rij begint altijd in de begintoestand (``taxonomy.INITIAL_STATUSES``); elke volgende toestand is een
UPDATE langs een toegestane overgang.

**Reservering (lease).** Per productie werkt hooguit één runner tegelijk. ``acquire_lease`` neemt de
productie met één voorwaardelijke UPDATE (wachtrij, herziening gevraagd, goedgekeurd, of een verlopen
reservering); ``renew_lease`` verlengt, ``release_lease`` en ``complete_run`` geven terug. Een runner die zijn
reservering kwijt is, krijgt een ``ConflictError`` en schrijft niets meer (``db.Database.fenced``).
``recover_interrupted`` ruimt op na een runner die wegviel: open aanroepen krijgen "afloop onbekend",
lopende uitvoeringen "onderbroken", lopende stappen gaan terug naar "nog niet begonnen" en de productie naar
de wachtrij.

**Het project volgt de productie** in dezelfde transactie (``projects.apply_job_status``, ontwerp §3.8).

**Tijd.** Elk vastgelegd tijdstip komt van de klok (``db.utc_now``). Alleen de beslissingen over de
reservering (verlopen of niet, tot wanneer) gebruiken ``now``, dat een test kan meegeven.

**Bouwstenen.** Wat ``core/decisions.py`` (O1) in één transactie combineert, bestaat hier ook als functie op
een open verbinding (``<methode>_in(conn, ...)``): dezelfde controles en logregels, zonder eigen transactie.

Geen SQL buiten ``core/``; deze module kent geen interface en geen engine.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from ._shared import archive_choice, clean_text, record_event, require_bool, require_editable, require_project
from .canonical import canonical_json, sha256_text
from .db import FENCE_LOST_MESSAGE, Database, is_sqlite_integer, utc_now
from .errors import ConflictError, NotFoundError, ValidationError
from .projects import apply_job_status, project_status_for_job
from .taxonomy import (
    ENGINE_ACTOR_PREFIX,
    JOB_MODES,
    JOB_STATUS_REASONS,
    JOB_STATUSES,
    JOB_TRANSITIONS,
    NEEDS_HUMAN_CAUSES,
    STEP_KEYS,
    STEP_RUN_STATUSES,
    STEP_STATUSES,
    STEP_TRANSITIONS,
    transition_problem,
)

#: Hoe lang een reservering standaard geldt (ontwerp §6.6) en hoe lang hooguit.
DEFAULT_LEASE_SECONDS = 900
MAX_LEASE_SECONDS = 7 * 24 * 60 * 60

#: Eindtoestanden van een productie: daarna verandert er niets meer, behalve archiveren.
FINISHED_JOB_STATUSES: frozenset[str] = frozenset({"completed", "cancelled"})
#: Vanuit deze statussen kan een runner een productie reserveren (naast een verlopen reservering).
LEASABLE_JOB_STATUSES: tuple[str, ...] = ("queued", "revision_requested", "approved")
#: Waarmee een uitvoering eindigt via ``complete_run`` ("onderbroken" zet alleen het herstel).
RUN_END_STATUSES: tuple[str, ...] = ("succeeded", "failed", "blocked", "waiting_input")
#: Wat ``mark_stale`` op "verouderd" zet; "nog niet begonnen", "bezig", "verouderd" en "overgeslagen" blijven.
STALE_FROM_STATUSES: frozenset[str] = frozenset({"succeeded", "failed", "blocked", "waiting_input"})

#: De vorm van een tijdstip, precies zoals ``utc_now`` het schrijft. Tijdstippen worden als tekst vergeleken;
#: een andere vorm zou dus verkeerd vergelijken.
_MOMENT_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z")
_MOMENT_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
_SCENE_SCOPE_RE = re.compile(r"scene:([1-9][0-9]*)")
_REVIEW_SCOPE_RE = re.compile(r"review:([1-9][0-9]*)")
_REF_SCOPE_RE = re.compile(r"ref:[A-Z][A-Z0-9-]*")
_MAX_SCOPE_LENGTH = 68  # CHECK op production_steps.scope
_MAX_NAME_LENGTH = 200
_MAX_TEXT_LENGTH = 20_000
#: Een weigering van de database begint met de naam van de tabel: "production_jobs: ...".
_REFUSAL_RE = re.compile(r"([a-z_]+): (.+)", re.DOTALL)


# ----------------------------------------------------------------------------
# Wat de service teruggeeft
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class JobRecord:
    """Eén productie (``production_jobs``)."""

    id: int
    project_id: int
    submission_id: int
    mode: str
    status: str
    status_reason: str
    status_detail: dict
    lease_owner: str
    lease_expires_at: str | None
    supersedes_job_id: int | None
    is_archived: bool
    created_by: str
    created_at: str
    updated_at: str
    finished_at: str | None


@dataclass(frozen=True)
class JobConfigVersion:
    """Een versie van de instellingen van een productie (``production_job_configs``)."""

    id: int
    job_id: int
    version_no: int
    config: dict
    config_sha256: str
    budget_micros: int
    paid_calls_approved_by: str
    change_note: str
    created_by: str
    created_at: str


@dataclass(frozen=True)
class ProjectBudget:
    """Een versie van het budget van een project voor al zijn echte producties samen (``project_budgets``)."""

    id: int
    project_id: int
    version_no: int
    budget_micros: int
    set_by: str
    note: str
    created_at: str


@dataclass(frozen=True)
class StepRecord:
    """De stand van één stap van een productie (``production_steps``)."""

    id: int
    job_id: int
    project_id: int
    step_key: str
    scope: str
    status: str
    status_reason: str
    input_fingerprint: str
    outputs: dict
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class StepRunRecord:
    """Eén uitvoering van een stap (``step_runs``)."""

    id: int
    step_id: int
    job_id: int
    project_id: int
    run_no: int
    status: str
    input_fingerprint: str
    inputs: list
    job_config_id: int
    runner: str
    outputs: dict
    error_kind: str
    error_message: str
    error_detail: str
    started_at: str
    finished_at: str | None


@dataclass(frozen=True)
class ModelSwitch:
    """Een wissel van model, uit het grootboek (``provider_calls``) of uit de instellingen (ontwerp §4.2).

    ``reason_kind``: ``temporary``, ``temporary_not_sent`` of ``temporary_outcome_unknown`` (een reservemodel na
    een technische storing), ``served_model_differs`` (de dienst gebruikte een ander model dan gevraagd; een
    gedateerde versie van hetzelfde model telt niet) of ``config_changed`` (een nieuwe versie van de
    instellingen noemt een ander model voor een rol; dan is ``call_id`` leeg, ``config_version_id`` de versie
    en ``reason_error`` de toelichting bij die versie).
    """

    call_id: int | None
    previous_call_id: int | None
    step_key: str
    scope: str
    role: str
    from_model: str
    to_model: str
    served_model: str
    reason_kind: str
    reason_error: str
    created_at: str
    config_version_id: int | None = None


@dataclass(frozen=True)
class JobSummary:
    """Het overzicht van een productie: stappen, pogingen, kosten, duur en modelwissels."""

    job: JobRecord
    config: JobConfigVersion
    steps: tuple[StepRecord, ...]
    runs_per_step: dict[int, int]  # step_id -> aantal uitvoeringen
    cost_micros: int  # som van provider_call_costs.counted_cost_micros
    mock_calls: int
    live_calls: int
    reused_runs: int
    model_switches: tuple[ModelSwitch, ...]
    duration_seconds: float  # som van (finished_at - started_at) van de uitvoeringen


@dataclass(frozen=True)
class RecoveryReport:
    """Wat ``recover_interrupted`` heeft rechtgezet (de nummers van de rijen)."""

    calls_unknown: tuple[int, ...]
    runs_interrupted: tuple[int, ...]
    steps_reset: tuple[int, ...]
    jobs_requeued: tuple[int, ...]


def _loaded(text: str | None, empty: Any) -> Any:
    return json.loads(text) if text else empty


def job_from_row(row: sqlite3.Row) -> JobRecord:
    return JobRecord(
        id=row["id"],
        project_id=row["project_id"],
        submission_id=row["submission_id"],
        mode=row["mode"],
        status=row["status"],
        status_reason=row["status_reason"],
        status_detail=_loaded(row["status_detail"], {}),
        lease_owner=row["lease_owner"],
        lease_expires_at=row["lease_expires_at"],
        supersedes_job_id=row["supersedes_job_id"],
        is_archived=bool(row["is_archived"]),
        created_by=row["created_by"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        finished_at=row["finished_at"],
    )


def config_from_row(row: sqlite3.Row) -> JobConfigVersion:
    return JobConfigVersion(
        id=row["id"],
        job_id=row["job_id"],
        version_no=row["version_no"],
        config=_loaded(row["config"], {}),
        config_sha256=row["config_sha256"],
        budget_micros=row["budget_micros"],
        paid_calls_approved_by=row["paid_calls_approved_by"],
        change_note=row["change_note"],
        created_by=row["created_by"],
        created_at=row["created_at"],
    )


def budget_from_row(row: sqlite3.Row) -> ProjectBudget:
    return ProjectBudget(
        id=row["id"],
        project_id=row["project_id"],
        version_no=row["version_no"],
        budget_micros=row["budget_micros"],
        set_by=row["set_by"],
        note=row["note"],
        created_at=row["created_at"],
    )


def step_from_row(row: sqlite3.Row) -> StepRecord:
    return StepRecord(
        id=row["id"],
        job_id=row["job_id"],
        project_id=row["project_id"],
        step_key=row["step_key"],
        scope=row["scope"],
        status=row["status"],
        status_reason=row["status_reason"],
        input_fingerprint=row["input_fingerprint"],
        outputs=_loaded(row["outputs"], {}),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def run_from_row(row: sqlite3.Row) -> StepRunRecord:
    return StepRunRecord(
        id=row["id"],
        step_id=row["step_id"],
        job_id=row["job_id"],
        project_id=row["project_id"],
        run_no=row["run_no"],
        status=row["status"],
        input_fingerprint=row["input_fingerprint"],
        inputs=_loaded(row["inputs"], []),
        job_config_id=row["job_config_id"],
        runner=row["runner"],
        outputs=_loaded(row["outputs"], {}),
        error_kind=row["error_kind"],
        error_message=row["error_message"],
        error_detail=row["error_detail"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
    )


# ----------------------------------------------------------------------------
# De service
# ----------------------------------------------------------------------------


class ProductionService:
    """Producties, hun instellingen, het budget van het project, de stappen en de reservering."""

    def __init__(self, db: Database) -> None:
        self._db = db

    # ------------------------------------------------------------- productie

    def create_job(
        self,
        project_id: int,
        submission_id: int,
        *,
        mode: str,
        config: dict,
        budget_micros: int,
        paid_calls_approved_by: str = "",
        supersedes_job_id: int | None = None,
        actor: str,
    ) -> JobRecord:
        """Een nieuwe productie in de wachtrij, met versie 1 van haar instellingen.

        Geweigerd: een project dat op slot staat (afgerond of gearchiveerd), een inzending van een ander
        project of een intakeversie die niet de nieuwste is, en een project dat al een lopende productie
        heeft. ``paid_calls_approved_by`` kan alleen bij een echte productie (``mode='live'``), alleen een mens
        en alleen met een budget groter dan 0. De projectstatus verandert pas bij de eerste reservering.
        """
        with self._db.write() as conn:
            plan = _plan_job(
                conn,
                project_id,
                submission_id,
                mode=mode,
                config=config,
                budget_micros=budget_micros,
                paid_calls_approved_by=paid_calls_approved_by,
                supersedes_job_id=supersedes_job_id,
                actor=actor,
            )
            return job_from_row(_insert_job(conn, plan))

    def supersede(
        self, job_id: int, submission_id: int, *, config: dict, budget_micros: int, actor: str, owner: str = ""
    ) -> JobRecord:
        """Vervang een productie door een nieuwe voor een nieuwere intakeversie, in één transactie.

        De oude productie wordt geannuleerd met reden 'superseded'; loopt ze, dan kan alleen de runner die
        haar heeft gereserveerd dat doen (``owner``), en alleen tussen twee stappen. De nieuwe productie
        heeft dezelfde soort (proef of echt), staat in de wachtrij, wijst naar de oude
        (``supersedes_job_id``) en krijgt de opgegeven instellingen en het budget, **zonder** goedkeurder van
        betaalde aanroepen: die geeft een mens opnieuw. Het project volgt (ontwerp §3.8): van "ter
        beoordeling" terug naar "in productie".
        """
        with self._db.write() as conn:
            old = _job_row(conn, job_id)
            actor = _actor(actor)
            owner = _text(owner, "De naam van de runner (owner)", max_length=_MAX_NAME_LENGTH)
            if old["status"] in FINISHED_JOB_STATUSES:
                raise ValidationError(
                    f"Productie {old['id']} is al {_job_label(old['status'])}; er valt niets te vervangen."
                )
            if old["status"] == "running":
                if not owner or owner != old["lease_owner"]:
                    raise ConflictError(
                        f"Productie {old['id']} loopt, gereserveerd door runner '{old['lease_owner']}'. Alleen die"
                        " runner kan haar vervangen, tussen twee stappen. Er is niets vastgelegd."
                    )
                _require_no_running_steps(conn, old["id"])
            plan = _plan_job(
                conn,
                old["project_id"],
                submission_id,
                mode=old["mode"],
                config=config,
                budget_micros=budget_micros,
                paid_calls_approved_by="",
                supersedes_job_id=old["id"],
                actor=actor,
                replacing=old,
            )
            now = utc_now()
            detail = {"message": "Vervangen door een nieuwere intakeversie.", "submission_id": plan.submission_id}
            _guarded(
                conn,
                "UPDATE production_jobs SET status = 'cancelled', status_reason = 'superseded', status_detail = ?,"
                " lease_owner = '', lease_expires_at = NULL, updated_at = ?, finished_at = ?"
                " WHERE id = ? AND status = ?",
                (canonical_json(detail), now, now, old["id"], old["status"]),
                f"Productie {old['id']}",
            )
            record_event(
                conn,
                project_id=old["project_id"],
                action="job.status_changed",
                subject_type="job",
                subject_id=old["id"],
                details={"old": old["status"], "new": "cancelled", "reason": "superseded"},
                actor=actor,
            )
            new = _insert_job(conn, plan)
            apply_job_status(conn, new["project_id"], new["status"], actor=actor)
            return job_from_row(_job_row(conn, new["id"]))

    def get_job(self, job_id: int) -> JobRecord:
        with self._db.read() as conn:
            return job_from_row(_job_row(conn, job_id))

    def list_jobs(
        self, project_id: int | None = None, *, statuses: Iterable[str] = (), include_archived: bool = False
    ) -> list[JobRecord]:
        """Producties, de nieuwste eerst. Zonder project: van alle projecten."""
        if isinstance(statuses, str):
            raise ValidationError("Geef de statussen als lijst, bijvoorbeeld ['queued', 'running'].")
        wanted = [_choice(status, JOB_STATUSES, "de status van een productie") for status in statuses]
        include_archived = require_bool(include_archived, "Gearchiveerde producties meenemen")
        query, params = "SELECT * FROM production_jobs WHERE 1 = 1", []
        with self._db.read() as conn:
            if project_id is not None:
                query += " AND project_id = ?"
                params.append(_project_row(conn, project_id)["id"])
            if wanted:
                query += f" AND status IN ({', '.join('?' * len(wanted))})"
                params.extend(wanted)
            if not include_archived:
                query += " AND is_archived = 0"
            return [job_from_row(row) for row in conn.execute(query + " ORDER BY id DESC", params)]

    def active_job(self, project_id: int) -> JobRecord | None:
        """De productie van dit project die nog niet is afgerond of geannuleerd (hooguit één)."""
        with self._db.read() as conn:
            row = _active_job_row(conn, _project_row(conn, project_id)["id"])
            return job_from_row(row) if row else None

    def set_status(
        self, job_id: int, status: str, *, actor: str, reason: str = "", detail: dict | None = None
    ) -> JobRecord:
        """Een nieuwe status langs ``taxonomy.JOB_TRANSITIONS``; de projectstatus volgt (ontwerp §3.8).

        Niet van of naar 'running': dat gaat alleen via de reservering (``acquire_lease``, ``release_lease``,
        ``complete_run``). Zie ``set_status_in``.
        """
        with self._db.write() as conn:
            return set_status_in(conn, job_id, status, actor=actor, reason=reason, detail=detail)

    def set_archived(self, job_id: int, archived: bool, *, actor: str) -> JobRecord:
        """Archiveer een afgeronde of geannuleerde productie (of zet haar terug). Er verdwijnt niets."""
        archived = archive_choice(archived)
        with self._db.write() as conn:
            job = _job_row(conn, job_id)
            actor = _actor(actor)
            if bool(job["is_archived"]) == archived:
                return job_from_row(job)
            if archived and job["status"] not in FINISHED_JOB_STATUSES:
                raise ValidationError(
                    f"Alleen een afgeronde of geannuleerde productie kan worden gearchiveerd; productie {job['id']}"
                    f" is {_job_label(job['status'])}."
                )
            _guarded(
                conn,
                "UPDATE production_jobs SET is_archived = ?, updated_at = ? WHERE id = ? AND is_archived = ?",
                (int(archived), utc_now(), job["id"], job["is_archived"]),
                f"Productie {job['id']}",
            )
            record_event(
                conn,
                project_id=job["project_id"],
                action="job.archived",
                subject_type="job",
                subject_id=job["id"],
                details={"archived": archived},
                actor=actor,
            )
            return job_from_row(_job_row(conn, job["id"]))

    def reconcile(self, job_id: int, *, actor: str) -> JobRecord:
        """Zet de projectstatus volgens deze productie (ontwerp §3.8), als die verschilt. Idempotent.

        Alleen de nieuwste productie van het project telt. Een afgerond project gaat nooit vanzelf terug, en een
        project dat een mens heeft heropend nadat deze productie was afgerond, blijft heropend.
        """
        with self._db.write() as conn:
            job = _job_row(conn, job_id)
            actor = _actor(actor)
            if _project_follows_job(conn, job):
                apply_job_status(conn, job["project_id"], job["status"], actor=actor)
            return job_from_row(job)

    def project_follows(self, job_id: int) -> str | None:
        """De projectstatus die ``reconcile`` nu zou zetten, of ``None`` als er niets verschilt (alleen lezen)."""
        with self._db.read() as conn:
            job = _job_row(conn, job_id)
            project = require_project(conn, job["project_id"])
            if project["is_archived"] or not _project_follows_job(conn, job):
                return None
            return project_status_for_job(project["status"], job["status"])

    # ----------------------------------------------------------- instellingen

    def latest_config(self, job_id: int) -> JobConfigVersion:
        with self._db.read() as conn:
            return config_from_row(_latest_config_row(conn, _job_row(conn, job_id)["id"]))

    def config_versions(self, job_id: int) -> list[JobConfigVersion]:
        """Alle versies van de instellingen, de nieuwste eerst."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM production_job_configs WHERE job_id = ? ORDER BY version_no DESC",
                (_job_row(conn, job_id)["id"],),
            )
            return [config_from_row(row) for row in rows]

    def add_config_version(
        self,
        job_id: int,
        *,
        change_note: str,
        actor: str,
        config: dict | None = None,
        budget_micros: int | None = None,
        paid_calls_approved_by: str | None = None,
    ) -> JobConfigVersion:
        """Een nieuwe versie van de instellingen; ``None`` = ongewijzigd ten opzichte van de nieuwste versie.

        Alleen een mens (``actor``, niet ``engine:``), met een toelichting. Verandert er niets, dan komt er geen
        versie bij en volgt de nieuwste terug. Zie ``add_config_version_in``.
        """
        with self._db.write() as conn:
            return add_config_version_in(
                conn,
                job_id,
                change_note=change_note,
                actor=actor,
                config=config,
                budget_micros=budget_micros,
                paid_calls_approved_by=paid_calls_approved_by,
            )

    def set_project_budget(self, project_id: int, budget_micros: int, *, actor: str, note: str = "") -> ProjectBudget:
        """Een nieuwe versie van het budget van het project (alle echte producties samen). Alleen een mens."""
        with self._db.write() as conn:
            return set_project_budget_in(conn, project_id, budget_micros, actor=actor, note=note)

    def project_budget(self, project_id: int) -> ProjectBudget | None:
        """De nieuwste versie van het budget van het project; ``None`` als een mens er nog geen vastlegde."""
        with self._db.read() as conn:
            row = _latest_budget_row(conn, _project_row(conn, project_id)["id"])
            return budget_from_row(row) if row else None

    # ------------------------------------------------------------ reservering

    def acquire_lease(
        self, job_id: int, owner: str, *, seconds: int = DEFAULT_LEASE_SECONDS, now: str | None = None
    ) -> JobRecord | None:
        """Reserveer de productie voor runner ``owner``; ``None`` als dat nu niet kan.

        Eén voorwaardelijke UPDATE: alleen vanuit de wachtrij, "herziening gevraagd" of "goedgekeurd", of als
        de reservering van een ander is verlopen (``lease_expires_at < now``). Met een geldige reservering van
        een ander (of een status waarin niet gewerkt kan worden) verandert er niets en volgt ``None``.

        Neemt de runner een verlopen reservering over, dan herstelt deze methode eerst de productie, in
        dezelfde transactie (zoals ``recover_interrupted``): zo blijft er nooit een uitvoering van de vorige
        runner op "bezig" staan. Logregel ``job.lease_taken`` (met de vorige eigenaar); het project gaat mee
        naar "in productie" (ontwerp §3.8).
        """
        owner = _runner(owner, "De naam van de runner (owner)")
        seconds = _lease_seconds(seconds)
        now_text, moment = _moment(now)
        expires = _later(moment, seconds)
        with self._db.write() as conn:
            job = _job_row(conn, job_id)
            previous_owner = job["lease_owner"]
            if job["status"] == "running" and _lease_expired(job, now_text):
                _recover_job_in(conn, job, actor=owner)
            leasable = ", ".join("?" * len(LEASABLE_JOB_STATUSES))
            cursor = _execute(
                conn,
                "UPDATE production_jobs SET status = 'running', lease_owner = ?, lease_expires_at = ?, updated_at = ?"
                f" WHERE id = ? AND (status IN ({leasable}) OR (status = 'running' AND lease_expires_at < ?))",
                (owner, expires, utc_now(), job["id"], *LEASABLE_JOB_STATUSES, now_text),
            )
            if cursor.rowcount == 0:
                return None
            record_event(
                conn,
                project_id=job["project_id"],
                action="job.lease_taken",
                subject_type="job",
                subject_id=job["id"],
                details={
                    "owner": owner,
                    "previous_owner": previous_owner,
                    "old": job["status"],
                    "new": "running",
                    "lease_expires_at": expires,
                },
                actor=owner,
            )
            apply_job_status(conn, job["project_id"], "running", actor=owner)
            return job_from_row(_job_row(conn, job["id"]))

    def renew_lease(
        self, job_id: int, owner: str, *, seconds: int = DEFAULT_LEASE_SECONDS, now: str | None = None
    ) -> JobRecord:
        """Verleng de reservering; ``ConflictError`` als die niet (meer) van ``owner`` is."""
        owner = _runner(owner, "De naam van de runner (owner)")
        seconds = _lease_seconds(seconds)
        _now_text, moment = _moment(now)
        expires = _later(moment, seconds)
        with self._db.write() as conn:
            job = _job_row(conn, job_id)
            _require_lease(job, owner)
            _guarded(
                conn,
                "UPDATE production_jobs SET lease_expires_at = ?, updated_at = ?"
                " WHERE id = ? AND status = 'running' AND lease_owner = ?",
                (expires, utc_now(), job["id"], owner),
                f"Productie {job['id']}",
            )
            record_event(
                conn,
                project_id=job["project_id"],
                action="job.lease_renewed",
                subject_type="job",
                subject_id=job["id"],
                details={"owner": owner, "lease_expires_at": expires},
                actor=owner,
            )
            return job_from_row(_job_row(conn, job["id"]))

    def release_lease(
        self, job_id: int, owner: str, *, status: str, reason: str = "", detail: dict | None = None
    ) -> JobRecord:
        """Geef de reservering terug en verlaat 'running' naar ``status``; de projectstatus volgt (§3.8).

        ``ConflictError`` als de reservering niet van ``owner`` is. Een lopende stap moet eerst zijn afgerond.
        """
        owner = _runner(owner, "De naam van de runner (owner)")
        with self._db.write() as conn:
            return job_from_row(
                _release_in(conn, job_id, owner, status=status, reason=reason, detail=detail, actor=owner)
            )

    def recover_interrupted(self, *, job_id: int | None = None, now: str | None = None, actor: str) -> RecoveryReport:
        """Ruim op na een runner die wegviel: per productie één transactie, alleen bij een verlopen reservering.

        Per productie die op dat moment (met het schrijfslot in handen) nog 'running' is met
        ``lease_expires_at < now``, in deze volgorde: (1) aanroepen die nog 'started' zijn krijgen "afloop
        onbekend" (``outcome`` en ``failure_kind`` 'interrupted', mogelijk betaald: de schatting telt mee);
        (2) lopende uitvoeringen worden 'interrupted'; (3) lopende stappen gaan terug naar 'pending'; (4) de
        productie gaat naar de wachtrij, zonder reservering (logregel ``job.recovered``). Heeft een andere runner
        de productie intussen overgenomen, dan verandert er niets. Zonder ``job_id``: elke productie met een
        verlopen reservering, elk in een eigen transactie.
        """
        actor = _actor(actor)
        now_text, _moment_value = _moment(now)
        if job_id is not None:
            candidates = [_require_id(job_id, "Productie")]
        else:
            with self._db.read() as conn:
                candidates = [
                    row["id"]
                    for row in conn.execute(
                        "SELECT id FROM production_jobs WHERE status = 'running' AND lease_expires_at < ? ORDER BY id",
                        (now_text,),
                    )
                ]
        calls: list[int] = []
        runs: list[int] = []
        steps: list[int] = []
        jobs: list[int] = []
        for candidate in candidates:
            with self._db.write() as conn:
                job = _job_row(conn, candidate)
                if job["status"] != "running" or not _lease_expired(job, now_text):
                    continue  # niet (meer) verlopen: een andere runner heeft net overgenomen, of er liep niets
                found = _recover_job_in(conn, job, actor=actor)
            calls.extend(found[0])
            runs.extend(found[1])
            steps.extend(found[2])
            jobs.append(job["id"])
        return RecoveryReport(tuple(calls), tuple(runs), tuple(steps), tuple(jobs))

    # ----------------------------------------------------------------- stappen

    def ensure_steps(self, job_id: int, steps: Iterable[tuple[str, str]], *, actor: str) -> list[StepRecord]:
        """Zorg dat deze (stap, scope)-paren bestaan; zie ``ensure_steps_in``."""
        with self._db.write() as conn:
            return ensure_steps_in(conn, job_id, steps, actor=actor)

    def get_step(self, job_id: int, step_key: str, scope: str = "") -> StepRecord | None:
        step_key, scope = _pair((step_key, scope))
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT * FROM production_steps WHERE job_id = ? AND step_key = ? AND scope = ?",
                (_job_row(conn, job_id)["id"], step_key, scope),
            ).fetchone()
            return step_from_row(row) if row else None

    def list_steps(self, job_id: int) -> list[StepRecord]:
        """De stappen van een productie, in de volgorde waarin ze zijn aangemaakt."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM production_steps WHERE job_id = ? ORDER BY id", (_job_row(conn, job_id)["id"],)
            )
            return [step_from_row(row) for row in rows]

    def mark_stale(self, steps: Iterable[int], *, reason: str, actor: str) -> list[StepRecord]:
        """Markeer stappen als verouderd; een filter (zie ``mark_stale_in``). Geeft de gewijzigde terug."""
        with self._db.write() as conn:
            return mark_stale_in(conn, steps, reason=reason, actor=actor)

    def reset_step(self, step_id: int, *, reason: str, actor: str) -> StepRecord:
        """Zet een stap terug op 'pending' (na een besluit); zie ``reset_step_in``."""
        with self._db.write() as conn:
            return reset_step_in(conn, step_id, reason=reason, actor=actor)

    def skip_step(self, step_id: int, *, reason: str, actor: str) -> StepRecord:
        """Sla een stap over (een scène vervalt, een referentie is niet meer nodig); zie ``skip_step_in``."""
        with self._db.write() as conn:
            return skip_step_in(conn, step_id, reason=reason, actor=actor)

    # ------------------------------------------------------------- uitvoeringen

    def start_run(
        self, step_id: int, *, input_fingerprint: str, inputs: list, job_config_id: int, runner: str
    ) -> StepRunRecord:
        """Begin een uitvoering: de stap gaat naar 'running' en krijgt een volgend uitvoeringsnummer.

        Alleen in een lopende productie, door de runner die haar heeft gereserveerd (anders
        ``ConflictError``), bij een stap die 'pending' of 'stale' is, met instellingen van deze productie.
        """
        fingerprint = _fingerprint(input_fingerprint)
        inputs_text = _inputs(inputs)
        runner = _runner(runner, "De naam van de runner")
        with self._db.write() as conn:
            step = _step_row(conn, step_id)
            job = _job_row(conn, step["job_id"])
            if job["status"] != "running":
                raise ValidationError(
                    f"Een stap kan alleen lopen binnen een lopende productie; productie {job['id']} is"
                    f" {_job_label(job['status'])}."
                )
            if job["lease_owner"] != runner:
                raise ConflictError(
                    f"De reservering van productie {job['id']} is van runner '{job['lease_owner']}', niet van"
                    f" '{runner}'. Er is niets vastgelegd."
                )
            if step["status"] == "running":
                raise ConflictError(f"Stap {_step_name(step)} wordt al uitgevoerd. Er is niets vastgelegd.")
            problem = transition_problem(STEP_TRANSITIONS, STEP_STATUSES, step["status"], "running", "Een stap")
            if problem:
                raise ValidationError(problem)
            config_id = _require_id(job_config_id, "Instellingenversie")
            config = conn.execute("SELECT job_id FROM production_job_configs WHERE id = ?", (config_id,)).fetchone()
            if config is None:
                raise NotFoundError(f"Instellingenversie {config_id} bestaat niet.")
            if config["job_id"] != job["id"]:
                raise ValidationError(f"Instellingenversie {config_id} hoort niet bij productie {job['id']}.")
            (run_no,) = conn.execute(
                "SELECT COALESCE(MAX(run_no), 0) + 1 FROM step_runs WHERE step_id = ?", (step["id"],)
            ).fetchone()
            now = utc_now()
            _guarded(
                conn,
                "UPDATE production_steps SET status = 'running', status_reason = '', updated_at = ?"
                " WHERE id = ? AND status = ?",
                (now, step["id"], step["status"]),
                f"Stap {_step_name(step)}",
            )
            cursor = _execute(
                conn,
                "INSERT INTO step_runs (step_id, job_id, project_id, run_no, input_fingerprint, inputs, job_config_id,"
                " runner, started_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (step["id"], job["id"], job["project_id"], run_no, fingerprint, inputs_text, config_id, runner, now),
            )
            run_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=job["project_id"],
                action="run.started",
                subject_type="step_run",
                subject_id=run_id,
                details={
                    "job_id": job["id"],
                    "step_id": step["id"],
                    "step_key": step["step_key"],
                    "scope": step["scope"],
                    "run_no": run_no,
                    "old": step["status"],
                    "new": "running",
                    "input_fingerprint": fingerprint,
                },
                actor=runner,
            )
            return run_from_row(_run_row(conn, run_id))

    def complete_run(
        self,
        run_id: int,
        *,
        owner: str,
        status: str,
        outputs: dict | None = None,
        error_kind: str = "",
        error_message: str = "",
        error_detail: str = "",
        step_reason: str = "",
        new_steps: Iterable[tuple[str, str]] = (),
        stale: Iterable[tuple[str, str]] = (),
        skipped: Iterable[tuple[str, str]] = (),
        job_status: str | None = None,
        job_reason: str = "",
        job_detail: dict | None = None,
        actor: str,
    ) -> StepRunRecord:
        """Rond een uitvoering af, met alles wat eruit volgt, in **één** transactie (ontwerp §4.2).

        In deze volgorde: de uitvoering krijgt ``status`` (eenmalig); de stap dezelfde status (bij 'succeeded'
        met de vingerafdruk van de uitvoering); ``ensure_steps(new_steps)``; ``mark_stale`` van ``stale`` (een
        filter); ``skip_step`` van ``skipped``; en met ``job_status`` de reservering terug met die status plus de
        projectovergang (§3.8). Een logregel per onderdeel. Lukt één onderdeel niet, dan verandert er niets.

        ``ConflictError`` als de uitvoering niet meer loopt of de reservering niet van ``owner`` is.
        """
        status = _choice(status, dict.fromkeys(RUN_END_STATUSES), "de afloop van een uitvoering")
        outputs_text = _json_object({} if outputs is None else outputs, "De uitkomst (outputs)")
        error_kind = _text(error_kind, "De soort fout (error_kind)", max_length=_MAX_NAME_LENGTH)
        error_message = _text(error_message, "De foutmelding", max_length=_MAX_TEXT_LENGTH)
        error_detail = _text(error_detail, "De toelichting bij de fout", max_length=_MAX_TEXT_LENGTH)
        step_reason = _text(step_reason, "De reden bij de stap", max_length=_MAX_TEXT_LENGTH)
        if status in ("failed", "blocked") and not error_kind:
            raise ValidationError(f"Een uitvoering die {STEP_RUN_STATUSES[status].lower()} is, heeft een soort fout.")
        if status == "succeeded" and error_kind:
            raise ValidationError("Een gelukte uitvoering heeft geen soort fout.")
        new_pairs, stale_pairs, skipped_pairs = _pairs(new_steps), _pairs(stale), _pairs(skipped)
        owner = _runner(owner, "De naam van de runner (owner)")
        actor = _actor(actor)
        with self._db.write() as conn:
            run = _run_row(conn, run_id)
            job = _job_row(conn, run["job_id"])
            if run["status"] != "running":
                raise ConflictError(
                    f"Uitvoering {run['id']} is al afgerond ({STEP_RUN_STATUSES.get(run['status'], run['status'])})."
                    " Er is niets vastgelegd."
                )
            if job["status"] != "running" or job["lease_owner"] != owner:
                raise ConflictError(FENCE_LOST_MESSAGE.format(run_id=run["id"], owner=owner))
            step = _step_row(conn, run["step_id"])
            now = utc_now()
            _guarded(
                conn,
                "UPDATE step_runs SET status = ?, outputs = ?, error_kind = ?, error_message = ?, error_detail = ?,"
                " finished_at = ? WHERE id = ? AND status = 'running'",
                (status, outputs_text, error_kind, error_message, error_detail, now, run["id"]),
                f"Uitvoering {run['id']}",
            )
            record_event(
                conn,
                project_id=job["project_id"],
                action="run.finished",
                subject_type="step_run",
                subject_id=run["id"],
                details={
                    "job_id": job["id"],
                    "step_id": step["id"],
                    "run_no": run["run_no"],
                    "status": status,
                    "error_kind": error_kind,
                },
                actor=actor,
            )
            problem = transition_problem(STEP_TRANSITIONS, STEP_STATUSES, step["status"], status, "Een stap")
            if problem:
                raise ValidationError(problem)
            fingerprint = run["input_fingerprint"] if status == "succeeded" else step["input_fingerprint"]
            _guarded(
                conn,
                "UPDATE production_steps SET status = ?, status_reason = ?, input_fingerprint = ?, outputs = ?,"
                " updated_at = ? WHERE id = ? AND status = 'running'",
                (status, step_reason, fingerprint, outputs_text, now, step["id"]),
                f"Stap {_step_name(step)}",
            )
            _step_event(conn, step, status, step_reason, actor=actor)
            if new_pairs:
                ensure_steps_in(conn, job["id"], new_pairs, actor=actor)
            origin = f"uitvoering {run['id']} van {_step_name(step)}"
            if stale_pairs:
                mark_stale_in(
                    conn,
                    [_pair_row(conn, job["id"], pair)["id"] for pair in stale_pairs],
                    reason=f"Verouderd na {origin}.",
                    actor=actor,
                )
            for pair in skipped_pairs:
                _skip_in(conn, _pair_row(conn, job["id"], pair), reason=f"Overgeslagen na {origin}.", actor=actor)
            if job_status is not None:
                _release_in(
                    conn, job["id"], owner, status=job_status, reason=job_reason, detail=job_detail, actor=actor
                )
            return run_from_row(_run_row(conn, run["id"]))

    def runs(self, step_id: int) -> list[StepRunRecord]:
        """De uitvoeringen van een stap, de eerste eerst."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM step_runs WHERE step_id = ? ORDER BY run_no", (_step_row(conn, step_id)["id"],)
            )
            return [run_from_row(row) for row in rows]

    def get_run(self, run_id: int) -> StepRunRecord:
        with self._db.read() as conn:
            return run_from_row(_run_row(conn, run_id))

    def find_run_by_fingerprint(self, step_id: int, input_fingerprint: str) -> StepRunRecord | None:
        """De nieuwste geslaagde uitvoering van deze stap met precies deze vingerafdruk (voor hergebruik)."""
        fingerprint = _fingerprint(input_fingerprint)
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT * FROM step_runs WHERE step_id = ? AND status = 'succeeded' AND input_fingerprint = ?"
                " ORDER BY run_no DESC LIMIT 1",
                (_step_row(conn, step_id)["id"], fingerprint),
            ).fetchone()
            return run_from_row(row) if row else None

    # ------------------------------------------------------------- overzicht

    def job_summary(self, job_id: int) -> JobSummary:
        """Stappen, uitvoeringen per stap, kosten (zoals ze voor het budget tellen), aanroepen, hergebruik,
        modelwissels en verwerkingstijd (de som van de uitvoeringen, niet de wachttijd op een mens)."""
        with self._db.read() as conn:
            job = _job_row(conn, job_id)
            config = _latest_config_row(conn, job["id"])
            steps = tuple(
                step_from_row(row)
                for row in conn.execute("SELECT * FROM production_steps WHERE job_id = ? ORDER BY id", (job["id"],))
            )
            runs_per_step = dict.fromkeys((step.id for step in steps), 0)
            for row in conn.execute(
                "SELECT step_id, COUNT(*) AS runs FROM step_runs WHERE job_id = ? GROUP BY step_id", (job["id"],)
            ):
                runs_per_step[row["step_id"]] = int(row["runs"])
            (cost,) = conn.execute(
                "SELECT COALESCE(SUM(counted_cost_micros), 0) FROM provider_call_costs WHERE job_id = ?", (job["id"],)
            ).fetchone()
            mock_calls, live_calls = conn.execute(
                "SELECT COALESCE(SUM(is_mock = 1), 0), COALESCE(SUM(is_mock = 0), 0) FROM provider_calls"
                " WHERE job_id = ?",
                (job["id"],),
            ).fetchone()
            (reused,) = conn.execute(
                "SELECT COUNT(*) FROM step_runs WHERE job_id = ? AND json_valid(outputs)"
                " AND json_type(outputs, '$.reused_from_run_id') IS NOT NULL"
                " AND json_type(outputs, '$.reused_from_run_id') <> 'null'",
                (job["id"],),
            ).fetchone()
            duration = 0.0
            for row in conn.execute(
                "SELECT started_at, finished_at FROM step_runs WHERE job_id = ? AND finished_at IS NOT NULL",
                (job["id"],),
            ):
                duration += _seconds_between(row["started_at"], row["finished_at"])
            switches = model_switches_in(conn, job["id"])
            return JobSummary(
                job=job_from_row(job),
                config=config_from_row(config),
                steps=steps,
                runs_per_step=runs_per_step,
                cost_micros=int(cost),
                mock_calls=int(mock_calls),
                live_calls=int(live_calls),
                reused_runs=int(reused),
                model_switches=tuple(switches),
                duration_seconds=duration,
            )

    def model_switches(self, job_id: int) -> list[ModelSwitch]:
        """De modelwissels van een productie, in volgorde van tijd (zie ``model_switches_in``)."""
        with self._db.read() as conn:
            return model_switches_in(conn, _job_row(conn, job_id)["id"])


# ----------------------------------------------------------------------------
# Bouwstenen op een open verbinding (ontwerp §4.2): dezelfde controles en logregels, zonder eigen transactie
# ----------------------------------------------------------------------------


def set_status_in(
    conn: sqlite3.Connection, job_id: int, status: str, *, actor: str, reason: str = "", detail: dict | None = None
) -> JobRecord:
    """Een nieuwe status voor een productie, langs ``taxonomy.JOB_TRANSITIONS``; het project volgt (§3.8).

    Niet van of naar 'running' (dat is de reservering). ``reason`` hoort bij de status: verplicht en uit
    ``JOB_STATUS_REASONS`` bij "wacht op invoer", "tegengehouden" en "geannuleerd", anders leeg. Bij
    'needs_human_decision' noemt ``detail`` de oorzaak (``cause``, ``NEEDS_HUMAN_CAUSES``). Precies dezelfde stand
    (status, reden en toelichting) nog eens zetten verandert niets; dezelfde status met een andere reden of
    toelichting is geen overgang van de tabel en wordt geweigerd.
    """
    job = _job_row(conn, job_id)
    actor = _actor(actor)
    status = _choice(status, JOB_STATUSES, "de status van een productie")
    reason = _job_reason(status, reason)
    detail_text = _job_detail(reason, detail)
    current = job["status"]
    if (status, reason, json.loads(detail_text)) == (current, job["status_reason"], _json_dict(job["status_detail"])):
        return job_from_row(job)  # precies deze stand is er al: niets te doen
    if "running" in (status, current):
        raise ValidationError(
            "Naar of van 'Bezig' gaat een productie alleen via de reservering: acquire_lease, release_lease of"
            " complete_run."
        )
    problem = transition_problem(JOB_TRANSITIONS, JOB_STATUSES, current, status, f"Productie {job['id']}")
    if problem:
        raise ValidationError(problem)
    now = utc_now()
    _guarded(
        conn,
        "UPDATE production_jobs SET status = ?, status_reason = ?, status_detail = ?, updated_at = ?, finished_at = ?"
        " WHERE id = ? AND status = ?",
        (status, reason, detail_text, now, now if status in FINISHED_JOB_STATUSES else None, job["id"], current),
        f"Productie {job['id']}",
    )
    record_event(
        conn,
        project_id=job["project_id"],
        action="job.status_changed",
        subject_type="job",
        subject_id=job["id"],
        details={"old": current, "new": status, "reason": reason},
        actor=actor,
    )
    apply_job_status(conn, job["project_id"], status, actor=actor)
    return job_from_row(_job_row(conn, job["id"]))


def add_config_version_in(
    conn: sqlite3.Connection,
    job_id: int,
    *,
    change_note: str,
    actor: str,
    config: dict | None = None,
    budget_micros: int | None = None,
    paid_calls_approved_by: str | None = None,
) -> JobConfigVersion:
    """Een nieuwe versie van de instellingen van een productie die nog niet is afgerond.

    ``None`` = ongewijzigd ten opzichte van de nieuwste versie (ook de goedkeurder van betaalde aanroepen
    blijft dan staan). Alleen een mens wijzigt instellingen (``actor`` begint niet met ``engine:``), met een
    toelichting (``change_note``). Een goedkeurder van betaalde aanroepen is een mens, kan alleen bij een
    echte productie en alleen met een budget groter dan 0; leeg (``""``) trekt de goedkeuring in. Verandert er
    niets (instellingen, budget en goedkeurder gelijk), dan komt er geen versie bij en volgt de nieuwste
    terug. Logregel ``job.config_added``.
    """
    job = _job_row(conn, job_id)
    actor = _human(actor, "Wie de instellingen wijzigt (actor)")
    note = _text(change_note, "De toelichting bij de nieuwe instellingen", required=True, max_length=_MAX_TEXT_LENGTH)
    if job["status"] in FINISHED_JOB_STATUSES:
        raise ValidationError(
            f"Productie {job['id']} is {_job_label(job['status'])}; haar instellingen veranderen niet meer."
        )
    latest = _latest_config_row(conn, job["id"])
    if config is None:
        config_text, config_sha256 = latest["config"], latest["config_sha256"]
    else:
        config_text, config_sha256 = _config(config, job["mode"])
    budget = latest["budget_micros"] if budget_micros is None else _micros(budget_micros, "Het budget van de productie")
    if paid_calls_approved_by is None:
        approver = latest["paid_calls_approved_by"]
        if approver and budget <= 0:
            raise ValidationError(
                "Betaalde aanroepen zijn goedgekeurd; het budget kan dan niet 0 zijn. Trek eerst de goedkeuring in"
                " (paid_calls_approved_by='')."
            )
    else:
        approver = _approver(paid_calls_approved_by, job["mode"], budget)
    if (config_sha256, budget, approver) == (
        latest["config_sha256"],
        latest["budget_micros"],
        latest["paid_calls_approved_by"],
    ):
        return config_from_row(latest)  # niets veranderd: geen nieuwe versie
    version_no = int(latest["version_no"]) + 1
    cursor = _execute(
        conn,
        "INSERT INTO production_job_configs (job_id, version_no, config, config_sha256, budget_micros,"
        " paid_calls_approved_by, change_note, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (job["id"], version_no, config_text, config_sha256, budget, approver, note, actor, utc_now()),
    )
    version_id = int(cursor.lastrowid)
    record_event(
        conn,
        project_id=job["project_id"],
        action="job.config_added",
        subject_type="job",
        subject_id=job["id"],
        details={
            "config_version_id": version_id,
            "version_no": version_no,
            "config_sha256": config_sha256,
            "budget_micros": budget,
            "paid_calls_approved_by": approver,
            "reason": note,
        },
        actor=actor,
    )
    return config_from_row(_config_row(conn, version_id))


def set_project_budget_in(
    conn: sqlite3.Connection, project_id: int, budget_micros: int, *, actor: str, note: str = ""
) -> ProjectBudget:
    """Een nieuwe versie van het budget van een project, voor al zijn echte producties samen (ontwerp §6.4).

    Alleen een mens (``actor`` met naam, niet ``engine:``). Zelfde budget en zelfde toelichting als de nieuwste
    versie: geen nieuwe versie. Logregel ``project.budget_set``.
    """
    project = _project_row(conn, project_id)
    budget = _micros(budget_micros, "Het budget van het project")
    actor = _human(actor, "Wie het budget van het project vastlegt (actor)")
    note = _text(note, "De toelichting bij het budget", max_length=_MAX_TEXT_LENGTH)
    latest = _latest_budget_row(conn, project["id"])
    if latest is not None and (latest["budget_micros"], latest["note"]) == (budget, note):
        return budget_from_row(latest)
    version_no = 1 if latest is None else int(latest["version_no"]) + 1
    cursor = _execute(
        conn,
        "INSERT INTO project_budgets (project_id, version_no, budget_micros, set_by, note, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (project["id"], version_no, budget, actor, note, utc_now()),
    )
    budget_id = int(cursor.lastrowid)
    record_event(
        conn,
        project_id=project["id"],
        action="project.budget_set",
        subject_type="project_budget",
        subject_id=budget_id,
        details={
            "version_no": version_no,
            "budget_micros": budget,
            "previous_micros": None if latest is None else latest["budget_micros"],
        },
        actor=actor,
    )
    row = conn.execute("SELECT * FROM project_budgets WHERE id = ?", (budget_id,)).fetchone()
    return budget_from_row(row)


def ensure_steps_in(
    conn: sqlite3.Connection, job_id: int, steps: Iterable[tuple[str, str]], *, actor: str
) -> list[StepRecord]:
    """Zorg dat elk (stap, scope)-paar bestaat; idempotent. Geeft de stappen terug in de gevraagde volgorde.

    Een nieuw paar begint als 'pending' (logregel ``step.created``); een overgeslagen stap is weer nodig en
    gaat terug naar 'pending' (ontwerp §3.2, bijvoorbeeld een scène die terugkomt); elke andere stap blijft
    zoals hij is. Een scène of beoordeling in de scope moet bij het project van de productie horen. Een
    afgeronde of geannuleerde productie krijgt geen stappen meer.
    """
    job = _job_row(conn, job_id)
    actor = _actor(actor)
    pairs = _pairs(steps)
    if pairs and job["status"] in FINISHED_JOB_STATUSES:
        raise ValidationError(f"Productie {job['id']} is {_job_label(job['status'])}; er komen geen stappen meer bij.")
    result: list[StepRecord] = []
    for step_key, scope in pairs:
        _require_scope_target(conn, job["project_id"], scope)
        row = conn.execute(
            "SELECT * FROM production_steps WHERE job_id = ? AND step_key = ? AND scope = ?",
            (job["id"], step_key, scope),
        ).fetchone()
        if row is None:
            now = utc_now()
            cursor = _execute(
                conn,
                "INSERT INTO production_steps (job_id, project_id, step_key, scope, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (job["id"], job["project_id"], step_key, scope, now, now),
            )
            row = _step_row(conn, int(cursor.lastrowid))
            record_event(
                conn,
                project_id=job["project_id"],
                action="step.created",
                subject_type="step",
                subject_id=row["id"],
                details={"job_id": job["id"], "step_key": step_key, "scope": scope},
                actor=actor,
            )
        elif row["status"] == "skipped":
            row = _set_step_status(conn, row, "pending", "Opnieuw nodig.", actor=actor)
        result.append(step_from_row(row))
    return result


def mark_stale_in(conn: sqlite3.Connection, steps: Iterable[int], *, reason: str, actor: str) -> list[StepRecord]:
    """Markeer stappen als verouderd: een filter (ontwerp §3.2).

    Alleen 'succeeded', 'failed', 'blocked' en 'waiting_input' worden 'stale'; 'pending', 'running', 'stale' en
    'skipped' blijven zoals ze zijn (een overgeslagen stap wordt zo nooit vanzelf weer uitvoerbaar). Geeft de
    gewijzigde stappen terug, in de gevraagde volgorde.
    """
    ids = _step_ids(steps)
    reason = _text(reason, "De reden", max_length=_MAX_TEXT_LENGTH)
    actor = _actor(actor)
    changed: list[StepRecord] = []
    for step_id in ids:
        row = _step_row(conn, step_id)
        if row["status"] not in STALE_FROM_STATUSES:
            continue
        _require_open_job(conn, row)
        changed.append(step_from_row(_set_step_status(conn, row, "stale", reason, actor=actor)))
    return changed


def reset_step_in(conn: sqlite3.Connection, step_id: int, *, reason: str, actor: str) -> StepRecord:
    """Zet een stap terug op 'pending', bijvoorbeeld na een besluit van een mens (ontwerp §3.2, §6.8).

    Kan vanuit 'stale', 'failed', 'blocked', 'waiting_input' en 'skipped'; een stap die al 'pending' is blijft
    zo. Een lopende stap gaat alleen via het herstel terug (``recover_interrupted``); een geslaagde stap wordt
    eerst verouderd (``mark_stale``).
    """
    row = _step_row(conn, step_id)
    reason = _text(reason, "De reden", max_length=_MAX_TEXT_LENGTH)
    actor = _actor(actor)
    if row["status"] == "pending":
        return step_from_row(row)
    if row["status"] == "running":
        raise ValidationError(
            f"Stap {_step_name(row)} loopt nog. Een lopende stap gaat alleen terug als haar runner wegviel"
            " (recover_interrupted)."
        )
    if row["status"] == "succeeded":
        raise ValidationError(
            f"Stap {_step_name(row)} is gelukt; markeer haar als verouderd (mark_stale) als haar invoer veranderde."
        )
    problem = transition_problem(STEP_TRANSITIONS, STEP_STATUSES, row["status"], "pending", "Een stap")
    if problem:
        raise ValidationError(problem)
    _require_open_job(conn, row)
    return step_from_row(_set_step_status(conn, row, "pending", reason, actor=actor))


def skip_step_in(conn: sqlite3.Connection, step_id: int, *, reason: str, actor: str) -> StepRecord:
    """Sla een stap over. Een geslaagde stap wordt eerst verouderd en dan overgeslagen (twee logregels); een
    lopende stap kan niet worden overgeslagen; een overgeslagen stap blijft zo."""
    row = _step_row(conn, step_id)
    reason = _text(reason, "De reden", max_length=_MAX_TEXT_LENGTH)
    return step_from_row(_skip_in(conn, row, reason=reason, actor=_actor(actor)))


def model_switches_in(conn: sqlite3.Connection, job_id: int) -> list[ModelSwitch]:
    """De modelwissels van een productie, in volgorde van tijd (ontwerp §4.2; ``LedgerService`` gebruikt dit ook).

    Drie soorten: een reservemodel na een technische storing (``is_fallback``; van het model van de uitgevallen
    aanroep naar het gevraagde model van de reserve), een ander gediend model dan gevraagd (een gedateerde versie
    van hetzelfde model, ``<gevraagd>-<datum>``, telt niet) en een versie van de instellingen die voor een rol
    een ander model noemt dan de laatste versie die een model voor die rol noemde.
    """
    switches: list[tuple[str, int, int, ModelSwitch]] = []
    calls = conn.execute(
        "SELECT c.*, s.step_key AS step_key, s.scope AS scope FROM provider_calls AS c"
        " JOIN step_runs AS r ON r.id = c.step_run_id JOIN production_steps AS s ON s.id = r.step_id"
        " WHERE c.job_id = ? ORDER BY c.id",
        (job_id,),
    ).fetchall()
    for call in calls:
        if call["is_fallback"]:
            reason = _json_dict(call["fallback_reason"])
            previous = None
            if call["fallback_of_call_id"] is not None:
                previous = conn.execute(
                    "SELECT requested_model FROM provider_calls WHERE id = ?", (call["fallback_of_call_id"],)
                ).fetchone()
            switch = ModelSwitch(
                call_id=call["id"],
                previous_call_id=call["fallback_of_call_id"],
                step_key=call["step_key"],
                scope=call["scope"],
                role=call["role"],
                from_model=previous["requested_model"] if previous else str(reason.get("from_model", "")),
                to_model=call["requested_model"],
                served_model=call["served_model"],
                reason_kind=str(reason.get("reason_kind", "")),
                reason_error=str(reason.get("reason_error", "")),
                created_at=call["started_at"],
            )
            switches.append((switch.created_at, 1, call["id"], switch))
        served, requested = call["served_model"], call["requested_model"]
        if served and served != requested and not served.startswith(requested + "-"):
            switch = ModelSwitch(
                call_id=call["id"],
                previous_call_id=None,
                step_key=call["step_key"],
                scope=call["scope"],
                role=call["role"],
                from_model=requested,
                to_model=served,
                served_model=served,
                reason_kind="served_model_differs",
                reason_error="",
                created_at=call["finished_at"] or call["started_at"],
            )
            switches.append((switch.created_at, 2, call["id"], switch))
    last_model: dict[str, str] = {}
    for version in conn.execute(
        "SELECT id, config, change_note, created_at FROM production_job_configs WHERE job_id = ? ORDER BY version_no",
        (job_id,),
    ):
        for role, model in _role_models(version["config"]).items():
            before = last_model.get(role, "")
            if before and model != before:
                switch = ModelSwitch(
                    call_id=None,
                    previous_call_id=None,
                    step_key="",
                    scope="",
                    role=role,
                    from_model=before,
                    to_model=model,
                    served_model="",
                    reason_kind="config_changed",
                    reason_error=version["change_note"],
                    created_at=version["created_at"],
                    config_version_id=version["id"],
                )
                switches.append((switch.created_at, 0, version["id"], switch))
            last_model[role] = model
    switches.sort(key=lambda entry: entry[:3])
    return [entry[3] for entry in switches]


# ----------------------------------------------------------------------------
# Intern: productie aanmaken, reservering, herstel
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class _JobPlan:
    """Een gecontroleerde nieuwe productie, klaar om te schrijven."""

    project_id: int
    submission_id: int
    mode: str
    config_text: str
    config_sha256: str
    budget_micros: int
    approver: str
    supersedes_job_id: int | None
    actor: str


def _plan_job(
    conn: sqlite3.Connection,
    project_id: int,
    submission_id: int,
    *,
    mode: str,
    config: dict,
    budget_micros: int,
    paid_calls_approved_by: str,
    supersedes_job_id: int | None,
    actor: str,
    replacing: sqlite3.Row | None = None,
) -> _JobPlan:
    """Alle controles voor een nieuwe productie, vóór er iets wordt geschreven."""
    project_id = _require_id(project_id, "Project")
    require_editable(conn, project_id)  # afgerond of gearchiveerd: geen nieuwe productie (A5)
    actor = _actor(actor)
    mode = _choice(mode, JOB_MODES, "de soort productie")
    config_text, config_sha256 = _config(config, mode)
    budget = _micros(budget_micros, "Het budget van de productie")
    approver = _approver(paid_calls_approved_by, mode, budget)
    submission_id = _require_id(submission_id, "Inzending")
    submission = conn.execute("SELECT * FROM intake_submissions WHERE id = ?", (submission_id,)).fetchone()
    if submission is None:
        raise NotFoundError(f"Inzending {submission_id} bestaat niet.")
    if submission["project_id"] != project_id:
        raise ValidationError(f"Inzending {submission_id} hoort niet bij project {project_id}.")
    newer = conn.execute(
        "SELECT id, intake_version FROM intake_submissions WHERE source = ? AND external_id = ? AND intake_version > ?"
        " ORDER BY intake_version DESC LIMIT 1",
        (submission["source"], submission["external_id"], submission["intake_version"]),
    ).fetchone()
    if newer is not None:
        raise ValidationError(
            f"Er is een nieuwere intakeversie van deze inzending (versie {newer['intake_version']}, inzending"
            f" {newer['id']}). Een productie hoort bij de nieuwste versie."
        )
    if replacing is not None:
        old_submission = conn.execute(
            "SELECT intake_version FROM intake_submissions WHERE id = ?", (replacing["submission_id"],)
        ).fetchone()
        if old_submission is not None and submission["intake_version"] <= old_submission["intake_version"]:
            raise ValidationError(
                f"Productie {replacing['id']} vervangen kan alleen door een nieuwere intakeversie van haar inzending;"
                f" inzending {submission_id} is versie {submission['intake_version']}."
            )
    if supersedes_job_id is not None:
        superseded = _job_row(conn, supersedes_job_id)
        if superseded["project_id"] != project_id:
            raise ValidationError(f"Productie {superseded['id']} hoort niet bij project {project_id}.")
    active = _active_job_row(conn, project_id)
    if active is not None and (replacing is None or active["id"] != replacing["id"]):
        raise ValidationError(
            f"Dit project heeft al een lopende productie (productie {active['id']}, {_job_label(active['status'])})."
            " Rond die eerst af of annuleer haar."
        )
    return _JobPlan(
        project_id=project_id,
        submission_id=submission_id,
        mode=mode,
        config_text=config_text,
        config_sha256=config_sha256,
        budget_micros=budget,
        approver=approver,
        supersedes_job_id=None if supersedes_job_id is None else int(supersedes_job_id),
        actor=actor,
    )


def _insert_job(conn: sqlite3.Connection, plan: _JobPlan) -> sqlite3.Row:
    """Schrijf een geplande productie (in de wachtrij) met versie 1 van haar instellingen, plus de logregel."""
    now = utc_now()
    cursor = _execute(
        conn,
        "INSERT INTO production_jobs (project_id, submission_id, mode, supersedes_job_id, created_by, created_at,"
        " updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (plan.project_id, plan.submission_id, plan.mode, plan.supersedes_job_id, plan.actor, now, now),
    )
    job_id = int(cursor.lastrowid)
    cursor = _execute(
        conn,
        "INSERT INTO production_job_configs (job_id, version_no, config, config_sha256, budget_micros,"
        " paid_calls_approved_by, created_by, created_at) VALUES (?, 1, ?, ?, ?, ?, ?, ?)",
        (job_id, plan.config_text, plan.config_sha256, plan.budget_micros, plan.approver, plan.actor, now),
    )
    record_event(
        conn,
        project_id=plan.project_id,
        action="job.created",
        subject_type="job",
        subject_id=job_id,
        details={
            "submission_id": plan.submission_id,
            "mode": plan.mode,
            "supersedes_job_id": plan.supersedes_job_id,
            "config_version_id": int(cursor.lastrowid),
            "config_sha256": plan.config_sha256,
            "budget_micros": plan.budget_micros,
            "paid_calls_approved_by": plan.approver,
        },
        actor=plan.actor,
    )
    return _job_row(conn, job_id)


def _release_in(
    conn: sqlite3.Connection,
    job_id: int,
    owner: str,
    *,
    status: str,
    reason: str,
    detail: dict | None,
    actor: str,
) -> sqlite3.Row:
    """Geef de reservering terug: 'running' -> ``status``, zonder eigenaar; het project volgt (§3.8)."""
    job = _job_row(conn, job_id)
    _require_lease(job, owner)
    status = _choice(status, JOB_STATUSES, "de status van een productie")
    if status == "running":
        raise ValidationError("De reservering teruggeven betekent 'Bezig' verlaten; kies de volgende status.")
    problem = transition_problem(JOB_TRANSITIONS, JOB_STATUSES, "running", status, f"Productie {job['id']}")
    if problem:
        raise ValidationError(problem)
    reason = _job_reason(status, reason)
    detail_text = _job_detail(reason, detail)
    _require_no_running_steps(conn, job["id"])
    now = utc_now()
    _guarded(
        conn,
        "UPDATE production_jobs SET status = ?, status_reason = ?, status_detail = ?, lease_owner = '',"
        " lease_expires_at = NULL, updated_at = ?, finished_at = ?"
        " WHERE id = ? AND status = 'running' AND lease_owner = ?",
        (status, reason, detail_text, now, now if status in FINISHED_JOB_STATUSES else None, job["id"], owner),
        f"Productie {job['id']}",
    )
    record_event(
        conn,
        project_id=job["project_id"],
        action="job.status_changed",
        subject_type="job",
        subject_id=job["id"],
        details={"old": "running", "new": status, "reason": reason, "released_by": owner},
        actor=actor,
    )
    apply_job_status(conn, job["project_id"], status, actor=actor)
    return _job_row(conn, job["id"])


def _recover_job_in(
    conn: sqlite3.Connection, job: sqlite3.Row, *, actor: str
) -> tuple[list[int], list[int], list[int]]:
    """Het herstel van één productie (ontwerp §4.2 en §6.5), in de transactie van de aanroeper.

    Geeft (aanroepen, uitvoeringen, stappen) die zijn rechtgezet. De aanroeper heeft al vastgesteld dat de
    productie 'running' is met een verlopen reservering.
    """
    now = utc_now()
    project_id = job["project_id"]
    calls = [
        row["id"]
        for row in conn.execute(
            "SELECT id, step_run_id FROM provider_calls WHERE job_id = ? AND status = 'started' ORDER BY id",
            (job["id"],),
        )
    ]
    for call_id in calls:
        _guarded(
            conn,
            "UPDATE provider_calls SET status = 'unknown_outcome', outcome = 'interrupted',"
            " failure_kind = 'interrupted', possibly_paid = 1, finished_at = ? WHERE id = ? AND status = 'started'",
            (now, call_id),
            f"Aanroep {call_id}",
        )
        record_event(
            conn,
            project_id=project_id,
            action="ledger.call_unknown_outcome",
            subject_type="provider_call",
            subject_id=call_id,
            details={"job_id": job["id"], "outcome": "interrupted", "possibly_paid": True},
            actor=actor,
        )
    runs = conn.execute(
        "SELECT id, step_id, run_no FROM step_runs WHERE job_id = ? AND status = 'running' ORDER BY id", (job["id"],)
    ).fetchall()
    message = f"De runner '{job['lease_owner']}' viel weg; de reservering was verlopen."
    for run in runs:
        _guarded(
            conn,
            "UPDATE step_runs SET status = 'interrupted', error_kind = 'interrupted', error_message = ?,"
            " finished_at = ? WHERE id = ? AND status = 'running'",
            (message, now, run["id"]),
            f"Uitvoering {run['id']}",
        )
        record_event(
            conn,
            project_id=project_id,
            action="run.finished",
            subject_type="step_run",
            subject_id=run["id"],
            details={
                "job_id": job["id"],
                "step_id": run["step_id"],
                "run_no": run["run_no"],
                "status": "interrupted",
                "error_kind": "interrupted",
            },
            actor=actor,
        )
    steps = conn.execute(
        "SELECT * FROM production_steps WHERE job_id = ? AND status = 'running' ORDER BY id", (job["id"],)
    ).fetchall()
    for step in steps:
        _set_step_status(conn, step, "pending", "Onderbroken; de stap loopt opnieuw.", actor=actor)
    _guarded(
        conn,
        "UPDATE production_jobs SET status = 'queued', status_reason = '', lease_owner = '', lease_expires_at = NULL,"
        " updated_at = ? WHERE id = ? AND status = 'running' AND lease_owner = ?",
        (now, job["id"], job["lease_owner"]),
        f"Productie {job['id']}",
    )
    record_event(
        conn,
        project_id=project_id,
        action="job.recovered",
        subject_type="job",
        subject_id=job["id"],
        details={
            "previous_owner": job["lease_owner"],
            "lease_expires_at": job["lease_expires_at"],
            "old": "running",
            "new": "queued",
            "calls_unknown": calls,
            "runs_interrupted": [run["id"] for run in runs],
            "steps_reset": [step["id"] for step in steps],
        },
        actor=actor,
    )
    return calls, [run["id"] for run in runs], [step["id"] for step in steps]


def _project_follows_job(conn: sqlite3.Connection, job: sqlite3.Row) -> bool:
    """Of het project deze productie volgt (``reconcile``): alleen de nieuwste productie van het project telt,
    en een afgeronde productie niet meer als een mens het project daarna heeft heropend."""
    (newest,) = conn.execute(
        "SELECT MAX(id) FROM production_jobs WHERE project_id = ?", (job["project_id"],)
    ).fetchone()
    if job["id"] != newest:
        return False
    reopened = job["status"] == "completed" and conn.execute(
        "SELECT 1 FROM events WHERE project_id = ? AND action = 'project.reopened' AND occurred_at >= ?",
        (job["project_id"], job["finished_at"] or ""),
    ).fetchone()
    return not reopened


def _lease_expired(job: sqlite3.Row, now_text: str) -> bool:
    return job["lease_expires_at"] is not None and job["lease_expires_at"] < now_text


def _require_lease(job: sqlite3.Row, owner: str) -> None:
    """``ConflictError`` als de productie niet loopt onder een reservering van ``owner``."""
    if job["status"] != "running":
        raise ConflictError(
            f"Productie {job['id']} is niet gereserveerd (status '{_job_label(job['status'])}'); runner '{owner}'"
            " heeft geen reservering. Er is niets vastgelegd."
        )
    if job["lease_owner"] != owner:
        raise ConflictError(
            f"De reservering van productie {job['id']} is van runner '{job['lease_owner']}', niet van '{owner}'."
            " Er is niets vastgelegd."
        )


def _require_no_running_steps(conn: sqlite3.Connection, job_id: int) -> None:
    running = conn.execute(
        "SELECT step_key, scope FROM production_steps WHERE job_id = ? AND status = 'running' ORDER BY id", (job_id,)
    ).fetchall()
    if running:
        names = ", ".join(_step_name(row) for row in running)
        raise ValidationError(f"Rond eerst de lopende stap van productie {job_id} af ({names}).")


# ----------------------------------------------------------------------------
# Intern: stappen
# ----------------------------------------------------------------------------


def _set_step_status(
    conn: sqlite3.Connection, row: sqlite3.Row, status: str, reason: str, *, actor: str
) -> sqlite3.Row:
    """Eén overgang van een stap, met de logregel ``step.status_changed``."""
    _guarded(
        conn,
        "UPDATE production_steps SET status = ?, status_reason = ?, updated_at = ? WHERE id = ? AND status = ?",
        (status, reason, utc_now(), row["id"], row["status"]),
        f"Stap {_step_name(row)}",
    )
    _step_event(conn, row, status, reason, actor=actor)
    return _step_row(conn, row["id"])


def _step_event(conn: sqlite3.Connection, row: sqlite3.Row, status: str, reason: str, *, actor: str) -> None:
    record_event(
        conn,
        project_id=row["project_id"],
        action="step.status_changed",
        subject_type="step",
        subject_id=row["id"],
        details={
            "job_id": row["job_id"],
            "step_key": row["step_key"],
            "scope": row["scope"],
            "old": row["status"],
            "new": status,
            "reason": reason,
        },
        actor=actor,
    )


def _skip_in(conn: sqlite3.Connection, row: sqlite3.Row, *, reason: str, actor: str) -> sqlite3.Row:
    if row["status"] == "skipped":
        return row
    if row["status"] == "running":
        raise ValidationError(
            f"Stap {_step_name(row)} loopt; een lopende stap kan niet worden overgeslagen. Rond eerst de uitvoering af."
        )
    _require_open_job(conn, row)
    if row["status"] == "succeeded":
        row = _set_step_status(conn, row, "stale", reason, actor=actor)  # gelukt -> verouderd -> overgeslagen
    return _set_step_status(conn, row, "skipped", reason, actor=actor)


def _require_open_job(conn: sqlite3.Connection, step: sqlite3.Row) -> None:
    job = _job_row(conn, step["job_id"])
    if job["status"] in FINISHED_JOB_STATUSES:
        raise ValidationError(
            f"Productie {job['id']} is {_job_label(job['status'])}; haar stappen veranderen niet meer."
        )


def _pair(value: Any) -> tuple[str, str]:
    """Een (stap, scope)-paar, gecontroleerd zoals de database het doet (CHECK op ``production_steps``)."""
    if isinstance(value, (str, bytes)) or not isinstance(value, (tuple, list)) or len(value) != 2:
        raise ValidationError(
            f"Een stap is een paar (stap, scope), bijvoorbeeld ('scene_art', 'scene:3'); niet {value!r}."
        )
    step_key, scope = value
    if not isinstance(step_key, str) or step_key not in STEP_KEYS:
        raise ValidationError(f"Onbekende stap: {step_key!r}.")
    if not isinstance(scope, str):
        raise ValidationError(f"De scope van stap {step_key} is tekst ('' voor het hele boek); niet {scope!r}.")
    problem = _scope_problem(step_key, scope)
    if problem:
        raise ValidationError(problem)
    return step_key, scope


def _scope_problem(step_key: str, scope: str) -> str:
    kind = _scope_kind(scope)
    if kind is None:
        return (
            f"Ongeldige scope {scope!r}: '' (het hele boek), 'cover', 'scene:<nummer>', 'review:<nummer>' of"
            " 'ref:<SLEUTEL>' (een hoofdletter, dan hoofdletters, cijfers en '-', samen hooguit 68 tekens)."
        )
    allowed = {
        "references": ("", "ref"),
        "prompt_compile": ("cover", "scene"),
        "scene_art": ("cover", "scene"),
        "feedback": ("review",),
    }.get(step_key, ("",))
    if kind not in allowed:
        shown = ", ".join(repr(option) if option in ("", "cover") else f"'{option}:...'" for option in allowed)
        return f"Stap {step_key} kan niet met scope {scope!r}; mogelijk: {shown}."
    return ""


def _scope_kind(scope: str) -> str | None:
    if scope in ("", "cover"):
        return scope
    if _SCENE_SCOPE_RE.fullmatch(scope):
        return "scene"
    if _REVIEW_SCOPE_RE.fullmatch(scope):
        return "review"
    if _REF_SCOPE_RE.fullmatch(scope) and len(scope) <= _MAX_SCOPE_LENGTH:
        return "ref"
    return None


def _require_scope_target(conn: sqlite3.Connection, project_id: int, scope: str) -> None:
    """Een scène of beoordeling in de scope moet bestaan en bij dit project horen."""
    for pattern, table, what in (
        (_SCENE_SCOPE_RE, "scenes", "Scène"),
        (_REVIEW_SCOPE_RE, "book_reviews", "Beoordeling"),
    ):
        match = pattern.fullmatch(scope)
        if match is None:
            continue
        target_id = int(match.group(1))
        row = None
        if is_sqlite_integer(target_id):
            row = conn.execute(f"SELECT project_id FROM {table} WHERE id = ?", (target_id,)).fetchone()  # noqa: S608
        if row is None:
            raise ValidationError(f"{what} {target_id} (scope {scope!r}) bestaat niet.")
        if row["project_id"] != project_id:
            raise ValidationError(
                f"{what} {target_id} (scope {scope!r}) hoort niet bij het project van deze productie."
            )


def _pairs(values: Iterable[tuple[str, str]]) -> list[tuple[str, str]]:
    """Gecontroleerde paren, zonder dubbele, in de gegeven volgorde."""
    if isinstance(values, (str, bytes)) or values is None:
        raise ValidationError("Geef de stappen als lijst van paren (stap, scope).")
    try:
        items = list(values)
    except TypeError as exc:
        raise ValidationError("Geef de stappen als lijst van paren (stap, scope).") from exc
    return list(dict.fromkeys(_pair(item) for item in items))


def _pair_row(conn: sqlite3.Connection, job_id: int, pair: tuple[str, str]) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM production_steps WHERE job_id = ? AND step_key = ? AND scope = ?", (job_id, *pair)
    ).fetchone()
    if row is None:
        step_key, scope = pair
        raise ValidationError(f"Productie {job_id} heeft geen stap {step_key}{' ' + scope if scope else ''}.")
    return row


def _step_ids(values: Iterable[int]) -> list[int]:
    if isinstance(values, (str, bytes)) or values is None:
        raise ValidationError("Geef de stappen als lijst van nummers.")
    try:
        items = list(values)
    except TypeError as exc:
        raise ValidationError("Geef de stappen als lijst van nummers.") from exc
    return list(dict.fromkeys(_require_id(item, "Stap") for item in items))


def _step_name(row: sqlite3.Row) -> str:
    return f"{row['step_key']}{' ' + row['scope'] if row['scope'] else ''}"


# ----------------------------------------------------------------------------
# Intern: lezen
# ----------------------------------------------------------------------------


def _shown(value: Any) -> str:
    text = str(value)
    return text if len(text) <= 40 else text[:37] + "..."


def _require_id(value: Any, what: str) -> int:
    """Een nummer om mee te zoeken. Wat geen geheel getal is dat SQLite kan bewaren, bestaat niet (GEH-X1)."""
    if not is_sqlite_integer(value):
        raise NotFoundError(f"{what} {_shown(value)} bestaat niet.")
    return int(value)


def _fetch(conn: sqlite3.Connection, table: str, row_id: Any, what: str) -> sqlite3.Row:
    row_id = _require_id(row_id, what)
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()  # noqa: S608
    if row is None:
        raise NotFoundError(f"{what} {row_id} bestaat niet.")
    return row


def _job_row(conn: sqlite3.Connection, job_id: Any) -> sqlite3.Row:
    return _fetch(conn, "production_jobs", job_id, "Productie")


def _step_row(conn: sqlite3.Connection, step_id: Any) -> sqlite3.Row:
    return _fetch(conn, "production_steps", step_id, "Stap")


def _run_row(conn: sqlite3.Connection, run_id: Any) -> sqlite3.Row:
    return _fetch(conn, "step_runs", run_id, "Uitvoering")


def _config_row(conn: sqlite3.Connection, version_id: Any) -> sqlite3.Row:
    return _fetch(conn, "production_job_configs", version_id, "Instellingenversie")


def _project_row(conn: sqlite3.Connection, project_id: Any) -> sqlite3.Row:
    return require_project(conn, _require_id(project_id, "Project"))


def _latest_config_row(conn: sqlite3.Connection, job_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM production_job_configs WHERE job_id = ? ORDER BY version_no DESC LIMIT 1", (job_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"Productie {job_id} heeft geen instellingen.")
    return row


def _latest_budget_row(conn: sqlite3.Connection, project_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM project_budgets WHERE project_id = ? ORDER BY version_no DESC LIMIT 1", (project_id,)
    ).fetchone()


def _active_job_row(conn: sqlite3.Connection, project_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM production_jobs WHERE project_id = ? AND status NOT IN ('completed', 'cancelled')"
        " ORDER BY id DESC LIMIT 1",
        (project_id,),
    ).fetchone()


def _role_models(config_text: str) -> dict[str, str]:
    """Per rol het model uit ``roles.<rol>.model`` van de instellingen (lege of vreemde waarden tellen niet)."""
    roles = _json_dict(config_text).get("roles")
    if not isinstance(roles, dict):
        return {}
    found: dict[str, str] = {}
    for role, settings in sorted(roles.items()):
        model = settings.get("model") if isinstance(settings, dict) else None
        if isinstance(model, str) and model.strip():
            found[str(role)] = model
    return found


def _json_dict(text: str | None) -> dict:
    try:
        value = json.loads(text) if text else {}
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _seconds_between(start: str | None, end: str | None) -> float:
    try:
        begin = datetime.strptime(str(start), _MOMENT_FORMAT)
        finish = datetime.strptime(str(end), _MOMENT_FORMAT)
    except ValueError:
        return 0.0  # een tijdstip in een andere vorm (alleen mogelijk buiten de services om) telt niet mee
    return max(0.0, (finish - begin).total_seconds())


# ----------------------------------------------------------------------------
# Intern: invoer controleren
# ----------------------------------------------------------------------------


def _text(value: Any, what: str, *, required: bool = False, max_length: int = _MAX_TEXT_LENGTH) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{what} is tekst; niet {_shown(repr(value))}.")
    text = clean_text(value)
    if required and not text:
        raise ValidationError(f"{what} mag niet leeg zijn.")
    if len(text) > max_length:
        raise ValidationError(f"{what} mag hooguit {max_length} tekens lang zijn.")
    return text


def _actor(value: Any) -> str:
    """Wie de bewerking doet (een mens of de engine); verplicht, voor het logboek."""
    return _text(value, "Wie dit doet (actor)", required=True, max_length=_MAX_NAME_LENGTH)


def _runner(value: Any, what: str) -> str:
    return _text(value, what, required=True, max_length=_MAX_NAME_LENGTH)


def _is_engine(name: str) -> bool:
    # De database vergelijkt met LIKE 'engine:%', en LIKE negeert hoofdletters; hier dus ook.
    return name.lower().startswith(ENGINE_ACTOR_PREFIX)


def _human(value: Any, what: str) -> str:
    name = _text(value, what, required=True, max_length=_MAX_NAME_LENGTH)
    if _is_engine(name):
        raise ValidationError(f"{what} moet een mens zijn, met naam; de engine ('{name}') kan dit niet.")
    return name


def _approver(value: Any, mode: str, budget: int) -> str:
    """Wie betaalde aanroepen goedkeurt: leeg, of een mens bij een echte productie met een budget > 0."""
    name = _text(value, "Wie betaalde aanroepen goedkeurt", max_length=_MAX_NAME_LENGTH)
    if not name:
        return ""
    if _is_engine(name):
        raise ValidationError(
            f"Betaalde aanroepen goedkeuren kan alleen een mens, met naam; de engine ('{name}') niet."
        )
    if mode != "live":
        raise ValidationError(
            "Een proefproductie gebruikt alleen nepdiensten en maakt geen betaalde aanroepen; laat de goedkeurder leeg."
        )
    if budget <= 0:
        raise ValidationError("Betaalde aanroepen goedkeuren kan alleen met een budget groter dan 0.")
    return name


def _choice(value: Any, choices: dict[str, Any], what: str) -> str:
    if not isinstance(value, str) or value not in choices:
        raise ValidationError(f"Ongeldige waarde voor {what}: {_shown(repr(value))}.")
    return value


def _micros(value: Any, what: str) -> int:
    if not is_sqlite_integer(value) or value < 0:
        raise ValidationError(f"{what} is een geheel aantal micro-dollars (0 of meer); niet {_shown(repr(value))}.")
    return int(value)


def _json_object(value: Any, what: str) -> str:
    """Een JSON-object in de vaste schrijfwijze (``canonical_json``); wat niet kan, wordt geweigerd."""
    if not isinstance(value, dict):
        raise ValidationError(f"{what} moet een JSON-object zijn (een dict).")
    return _canonical(value, what)


def _canonical(value: Any, what: str) -> str:
    try:
        text = canonical_json(value)
        text.encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:  # een UnicodeEncodeError is ook een ValueError
        raise ValidationError(f"{what} kan niet als JSON worden bewaard ({_shown(exc)}).") from exc
    return text


def _config(config: Any, mode: str) -> tuple[str, str]:
    """De instellingen als vaste JSON-tekst met hun sha256. Een ``mode`` erin moet bij de productie passen."""
    text = _json_object(config, "De instellingen van de productie")
    data = json.loads(text)
    if "mode" in data and data["mode"] != mode:
        raise ValidationError(
            f"De instellingen zijn voor {_shown(repr(data['mode']))}, maar de productie is"
            f" '{JOB_MODES[mode]}'. Nep en echt lopen nooit door elkaar."
        )
    return text, sha256_text(text)


def _inputs(value: Any) -> str:
    """De invoer van een uitvoering: een lijst van ``[soort, verwijzing, id, sha256]`` (``InputRef.as_list``)."""
    if not isinstance(value, (list, tuple)):
        raise ValidationError("De invoer van een uitvoering is een lijst van [soort, verwijzing, id, sha256].")
    for item in value:
        if (
            not isinstance(item, (list, tuple))
            or len(item) != 4
            or not isinstance(item[0], str)
            or not isinstance(item[1], str)
            or not (item[2] is None or is_sqlite_integer(item[2]))
            or not isinstance(item[3], str)
        ):
            raise ValidationError(
                f"Elk deel van de invoer is [soort, verwijzing, id of None, sha256]; niet {_shown(repr(item))}."
            )
    return _canonical(list(value), "De invoer van een uitvoering")


def _fingerprint(value: Any) -> str:
    if not isinstance(value, str) or not _SHA256_RE.fullmatch(value):
        raise ValidationError("Een vingerafdruk is een sha256: 64 kleine hexadecimale tekens.")
    return value


def _job_reason(status: str, reason: Any) -> str:
    reasons = JOB_STATUS_REASONS.get(status, {})
    reason = _text(reason, "De reden bij de status", max_length=_MAX_NAME_LENGTH)
    if reasons and reason not in reasons:
        options = ", ".join(f"'{key}'" for key in reasons)
        raise ValidationError(f"Bij de status '{JOB_STATUSES[status]}' hoort een van deze redenen: {options}.")
    if not reasons and reason:
        raise ValidationError(f"Bij de status '{JOB_STATUSES[status]}' hoort geen reden.")
    return reason


def _job_detail(reason: str, detail: Any) -> str:
    text = _json_object({} if detail is None else detail, "De toelichting bij de status (detail)")
    if reason == "needs_human_decision" and json.loads(text).get("cause") not in NEEDS_HUMAN_CAUSES:
        options = ", ".join(f"'{key}'" for key in NEEDS_HUMAN_CAUSES)
        raise ValidationError(f"Bij 'Een mens moet beslissen' noemt de toelichting de oorzaak (cause): {options}.")
    return text


def _lease_seconds(value: Any) -> int:
    if not is_sqlite_integer(value) or not 1 <= value <= MAX_LEASE_SECONDS:
        raise ValidationError(
            f"Een reservering duurt een geheel aantal seconden, van 1 tot en met {MAX_LEASE_SECONDS}; niet"
            f" {_shown(repr(value))}."
        )
    return int(value)


def _moment(value: str | None) -> tuple[str, datetime]:
    """Het tijdstip voor een beslissing over de reservering: ``now`` van de aanroeper of de klok."""
    text = utc_now() if value is None else value
    if not isinstance(text, str) or not _MOMENT_RE.fullmatch(text):
        raise ValidationError(f"Een tijdstip heeft de vorm 2026-12-20T09:30:00.000Z (UTC); niet {_shown(repr(text))}.")
    try:
        return text, datetime.strptime(text, _MOMENT_FORMAT).replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise ValidationError(f"Dit tijdstip bestaat niet: {text}.") from exc


def _later(moment: datetime, seconds: int) -> str:
    try:
        until = moment + timedelta(seconds=seconds)
    except OverflowError as exc:
        raise ValidationError("De reservering zou na het jaar 9999 verlopen.") from exc
    return until.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _job_label(status: str) -> str:
    return JOB_STATUSES.get(status, status).lower()


# ----------------------------------------------------------------------------
# Intern: een weigering van de database als Nederlandse melding
# ----------------------------------------------------------------------------


def _refusal(exc: sqlite3.IntegrityError) -> ValidationError:
    """De database weigerde (een trigger of CHECK van migratie 0006). De melding van een trigger is al
    Nederlands en begint met de tabel; die gaat naar achteren."""
    text = str(exc)
    match = _REFUSAL_RE.fullmatch(text)
    if match and match.group(1) != "CHECK constraint failed":
        message = match.group(2).rstrip(".")
        return ValidationError(f"{message[:1].upper()}{message[1:]} (geweigerd door de database, {match.group(1)}).")
    return ValidationError(f"De database weigert deze wijziging ({text}). Er is niets vastgelegd.")


def _guarded(conn: sqlite3.Connection, sql: str, params: tuple, what: str) -> None:
    """Een bewaakte wijziging van een stand: de ``WHERE`` noemt ook de stand die net is gelezen, en er moet
    precies één rij veranderen. Anders veranderde de rij intussen: ``ConflictError``, en de transactie gaat
    niet door. (Binnen één ``BEGIN IMMEDIATE`` kan dat niet; de controle houdt het zo als het ooit anders
    wordt aangeroepen.)"""
    if _execute(conn, sql, params).rowcount != 1:
        raise ConflictError(f"{what} veranderde intussen van stand. Er is niets vastgelegd.")


def _execute(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> sqlite3.Cursor:
    """Een schrijfopdracht; een weigering van de database wordt een ``ValidationError``, nooit een kale
    ``sqlite3.IntegrityError``."""
    try:
        return conn.execute(sql, params)
    except sqlite3.IntegrityError as exc:
        raise _refusal(exc) from exc

