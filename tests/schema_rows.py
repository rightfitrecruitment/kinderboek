"""Rijbouwers voor de tabellen van de productie-engine (migratie 0006) en de kamerplaten (0007), voor tests.

Elke functie voegt met gewone SQL één geldige rij toe en geeft het id terug. Ontbrekende waarden krijgen
een geldige standaard (een volgend versienummer, een hash die bij de inhoud past, wie en wanneer); elke
kolom is met een trefwoord te overschrijven, ook met een ongeldige waarde (om de database te laten
weigeren). JSON mag als ``dict``/``list`` (wordt canoniek JSON) of als kant-en-klare tekst.

De eerste argumenten van een bouwer (het project, de productie, de stap of de uitvoering waar de rij bij
hoort) zijn alleen positioneel. De bouwer leest daar de rest van de keten uit; een trefwoord met dezelfde
naam overschrijft daarna alleen die kolom. Zo wijst ``step(conn, job, "story_brief", job_id=987_654)``
naar een productie die niet bestaat, terwijl het project van ``job`` komt.

Dit gaat bewust langs de services heen: die bestaan pas vanaf ronde 4 (C1, C2, CTX). Er komt dus ook
geen regel in het logboek (``events``). Gebruik deze bouwers alleen voor testgegevens en proeven op het
schema; de echte weg loopt altijd via ``kinderboek.core.Backend``.

Een rij met een status maken de bouwers wel zoals de services dat zullen doen: de database neemt een
nieuwe rij alleen aan in de begintoestand van zijn statusmachine (``taxonomy.INITIAL_STATUSES``). Een
bouwer voegt de rij dus toe in die begintoestand en brengt hem daarna met een UPDATE per overgang naar de
gevraagde status (``advance``), langs de kortste weg van de taxonomie. Elke voorwaarde van een overgang
doet zo mee: een stap kan alleen lopen in een lopende productie, "wacht op beoordeling" vraagt een
review-PDF van deze productie, enzovoort. Met ``direct=True`` is het één kale INSERT met precies de
gevraagde status: alleen voor een proef die wil zien dat de database die weg weigert.

De verbinding mag een kale verbinding zijn of een verbinding van de applicatie (``backend.db.write()``).
Alle gegevens zijn fictief.
"""

from __future__ import annotations

import sqlite3
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from kinderboek.core import taxonomy
from kinderboek.core.canonical import canonical_json, sha256_json, sha256_text
from kinderboek.core.db import utc_now

#: Een mens (fictief), zoals in de andere tests (``engine_helpers.TEST_ACTOR``).
TESTER = "Tester"
#: De engine als actor: zo'n naam weigert de database waar een mens moet beslissen.
RUNNER = "engine:test-runner"
#: Een geldige vingerafdruk (64 kleine hexadecimale tekens) als niets anders is opgegeven.
FINGERPRINT = sha256_text("fictieve invoer van een stap")


@dataclass(frozen=True)
class Chain:
    """Een lopende keten: inzending, productie ('running'), instellingen, stap ('running') en uitvoering."""

    project_id: int
    submission_id: int
    job_id: int
    config_id: int
    step_id: int
    run_id: int


# ----------------------------------------------------------------------------
# Hulpmiddelen
# ----------------------------------------------------------------------------


def later(minutes: int) -> str:
    """Een tijdstip zoveel minuten na nu, in dezelfde opmaak als ``utc_now`` (voor een reservering)."""
    moment = datetime.now(UTC) + timedelta(minutes=minutes)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _sql_value(value: object) -> object:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, Mapping | list | tuple):
        return canonical_json(value)
    return value


def _hash_of(value: object) -> str:
    """De sha256 van een JSON-waarde zoals hij wordt opgeslagen (tekst wordt als tekst gehasht)."""
    return sha256_text(value) if isinstance(value, str) else sha256_json(value)


def insert(conn: sqlite3.Connection, table: str, values: Mapping[str, object], *, verb: str = "INSERT") -> int:
    """Voeg één rij toe met precies deze kolommen; geeft het id terug.

    ``verb`` is standaard een gewone INSERT; een proef op de bewaking kan ook bijvoorbeeld "INSERT OR REPLACE"
    vragen.
    """
    columns = list(values)
    sql = f"{verb} INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"
    return int(conn.execute(sql, [_sql_value(values[column]) for column in columns]).lastrowid)


def next_number(conn: sqlite3.Connection, table: str, column: str, **where: object) -> int:
    """Het volgende nummer in ``column`` binnen de rijen die aan ``where`` voldoen (1 als er nog geen is)."""
    condition = " AND ".join(f"{name} = ?" for name in where) or "1"
    row = conn.execute(f"SELECT COALESCE(MAX({column}), 0) + 1 FROM {table} WHERE {condition}", tuple(where.values()))
    return int(row.fetchone()[0])


def _one(conn: sqlite3.Connection, sql: str, params: tuple) -> tuple:
    row = conn.execute(sql, params).fetchone()
    if row is None:
        raise LookupError(f"Niet gevonden: {sql} {params!r}")
    return tuple(row)


# ----------------------------------------------------------------------------
# De begintoestand en de weg naar een status
# ----------------------------------------------------------------------------

#: De overgangen per tabel met een statusmachine (ontwerp §3, dezelfde gegevens als ``taxonomy``). Een
#: uitvoering en een aanroep worden vanuit hun begintoestand één keer afgerond (§3.3).
_TRANSITIONS: dict[str, Mapping[str, tuple[str, ...]]] = {
    "production_jobs": taxonomy.JOB_TRANSITIONS,
    "production_steps": taxonomy.STEP_TRANSITIONS,
    "step_runs": {"running": tuple(status for status in taxonomy.STEP_RUN_STATUSES if status != "running")},
    "provider_calls": {"started": tuple(status for status in taxonomy.CALL_STATUSES if status != "started")},
    "brand_masters": taxonomy.MASTER_TRANSITIONS,
    "project_references": taxonomy.REFERENCE_TRANSITIONS,
    "improvement_candidates": taxonomy.IMPROVEMENT_TRANSITIONS,
    "room_plates": taxonomy.MASTER_TRANSITIONS,  # een kamerplaat volgt dezelfde statussen als een master (0007)
}

#: De stand van een rij: de kolommen die na het toevoegen nog mogen wijzigen (0006 deel 4 en 0007 deel 2).
#: Een bouwer voegt de rij toe zonder deze kolommen en zet ze bij de laatste overgang.
_STATE_COLUMNS: dict[str, frozenset[str]] = {
    "production_jobs": frozenset(
        {"status", "status_reason", "status_detail", "lease_owner", "lease_expires_at", "is_archived", "finished_at"}
    ),
    "production_steps": frozenset({"status", "status_reason", "input_fingerprint", "outputs"}),
    "step_runs": frozenset({"status", "outputs", "error_kind", "error_message", "error_detail", "finished_at"}),
    "provider_calls": frozenset(
        {
            "status", "served_model", "outcome", "failure_kind", "possibly_paid", "response", "response_sha256",
            "response_ext", "response_bytes", "stop_reason", "stop_detail", "provider_request_id",
            "provider_response_id", "error", "sdk_retries", "model_stage", "retirement_time", "sdk", "usage",
            "cost_micros", "price_ref", "finished_at",
        }
    ),
    "brand_masters": frozenset({"status", "released_by", "released_at", "retired_by", "retired_at", "note"}),
    "room_plates": frozenset({"status", "released_by", "released_at", "retired_by", "retired_at", "note"}),
    "project_references": frozenset(
        {"status", "usage_note", "decided_by", "decided_at", "decision_note", "is_archived"}
    ),
    "improvement_candidates": frozenset(
        {"status", "test_evidence", "decided_by", "decided_at", "decision_note", "is_archived"}
    ),
}

#: De reden die een status van een productie standaard krijgt (elke andere status: geen reden).
_JOB_REASONS = {"needs_input": "clarification_needed", "blocked": "internal_error", "cancelled": "cancelled_by_human"}

#: De uitkomst die bij een afgeronde status van een aanroep hoort, als er geen is opgegeven.
_OUTCOME_OF_STATUS = {"succeeded": "ok", "failed": "error", "rejected": "refusal", "unknown_outcome": "interrupted"}

#: Bewijs van een gecontroleerde proef, in de vorm van ontwerp §2.2: ``[{"test", "result", "commit"?, "note"?}]``.
TEST_EVIDENCE: list[dict[str, str]] = [
    {"test": "fictieve gecontroleerde proef", "result": "passed", "note": "fictief bewijs voor een test"}
]


def route(table: str, start: str, status: str) -> list[str]:
    """De kortste weg van ``start`` naar ``status`` langs de toegestane overgangen, zonder ``start`` zelf.

    Is er geen weg (een status die de statusmachine niet kent, of een eindtoestand), dan is de weg die
    ene stap: de database weigert hem dan, en dat is precies wat een proef op zo'n overgang wil zien.
    """
    if status == start:
        return []
    transitions = _TRANSITIONS[table]
    paths: dict[str, list[str]] = {start: []}
    waiting = deque([start])
    while waiting:
        here = waiting.popleft()
        for there in transitions.get(here, ()):
            if there not in paths:
                paths[there] = [*paths[here], there]
                waiting.append(there)
    return paths.get(status, [status])


def _state_of(table: str, status: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """De stand die bij ``status`` hoort (reden, reservering, einde, wie besliste): zo blijven de CHECK's heel.

    ``row`` levert wat de stand nodig heeft van de rij zelf (soort en gevraagd model van een aanroep).
    """
    now = utc_now()
    state: dict[str, Any] = {"status": status}
    if table == "production_jobs":
        running = status == "running"
        state.update(
            status_reason=_JOB_REASONS.get(status, ""),
            status_detail={},
            lease_owner=RUNNER if running else "",
            lease_expires_at=later(10) if running else None,
            finished_at=now if status in ("completed", "cancelled") else None,
        )
    elif table == "production_steps":
        state["status_reason"] = ""
        if status == "succeeded":
            state["input_fingerprint"] = FINGERPRINT
    elif table == "step_runs":
        state["finished_at"] = None if status == "running" else now
        state["error_kind"] = status if status in ("failed", "blocked", "interrupted") else ""
    elif table == "provider_calls" and status != "started":
        outcome = _OUTCOME_OF_STATUS.get(status, "")
        state["finished_at"] = now
        state["outcome"] = "image" if outcome == "ok" and row["kind"] == "image" else outcome
        if status == "succeeded":
            state["served_model"] = row["requested_model"]
        if status == "unknown_outcome":
            state["possibly_paid"] = True
    elif table in ("brand_masters", "room_plates") and status in ("released", "retired"):
        state.update({f"{status}_by": TESTER, f"{status}_at": now})
    elif table == "project_references" and status != "candidate":
        state.update(decided_by=RUNNER if status == "provisional" else TESTER, decided_at=now)
    elif table == "improvement_candidates" and status in ("released", "rejected"):
        state.update(decided_by=TESTER, decided_at=now)
        if status == "released":
            state["test_evidence"] = TEST_EVIDENCE
    return state


def _update(conn: sqlite3.Connection, table: str, row_id: int, values: Mapping[str, object]) -> None:
    assignments = ", ".join(f"{column} = ?" for column in values)
    conn.execute(f"UPDATE {table} SET {assignments} WHERE id = ?", [*map(_sql_value, values.values()), row_id])


def advance(conn: sqlite3.Connection, table: str, row_id: int, status: str, **columns: Any) -> None:
    """Breng een bestaande rij langs de toegestane overgangen naar ``status``, met één UPDATE per overgang.

    Elke tussenstap krijgt de stand die erbij hoort; ``columns`` gaan mee met de laatste stap. Wat een
    overgang vraagt (een lopende productie, een review-PDF van deze productie, een goedkeuring), moet er al
    zijn: anders weigert de database, net als bij een service.
    """
    cursor = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,))
    found = cursor.fetchone()
    if found is None:
        raise LookupError(f"Niet gevonden: {table} {row_id}")
    row = dict(zip([column[0] for column in cursor.description], found, strict=True))
    path = route(table, row["status"], status) or [status]
    for passing in path[:-1]:
        _update(conn, table, row_id, _state_of(table, passing, row))
    _update(conn, table, row_id, {**_state_of(table, path[-1], row), **columns})


def _create(conn: sqlite3.Connection, table: str, values: Mapping[str, Any], *, direct: bool) -> int:
    """Voeg een rij met een status toe zoals een service dat doet, en geef het id terug.

    De rij komt erbij in de begintoestand en gaat dan met ``advance`` naar de gevraagde status. Met
    ``direct`` (of als de gevraagde status de begintoestand is) is het één INSERT met precies deze waarden.
    """
    state_columns = _STATE_COLUMNS[table]
    status = values["status"]
    given = {column: value for column, value in values.items() if column in state_columns and column != "status"}
    initial = taxonomy.INITIAL_STATUSES[table]
    if direct or status == initial:
        return insert(conn, table, {**values, **_state_of(table, status, values), **given})
    start = {column: value for column, value in values.items() if column not in state_columns}
    row_id = insert(conn, table, {**start, "status": initial})
    advance(conn, table, row_id, status, **given)
    return row_id


def as_new(conn: sqlite3.Connection, table: str, values: Mapping[str, Any]) -> dict[str, Any]:
    """Een kopie van een bestaande rij (kolom -> waarde) zoals een nieuwe rij moet beginnen.

    Bij een tabel met een statusmachine: de begintoestand, en de rest van de stand (reden, reservering, einde,
    uitkomst, wie besliste) op de standaardwaarde van de tabel. Bij een andere tabel: de kopie zelf.
    """
    if table not in taxonomy.INITIAL_STATUSES:
        return dict(values)
    defaults = {
        name: None if default is None else conn.execute(f"SELECT {default}").fetchone()[0]
        for _position, name, _type, _not_null, default, _key in conn.execute(f"PRAGMA table_info({table})")
    }
    reset = {column: defaults[column] for column in _STATE_COLUMNS[table]}
    return {**values, **reset, "status": taxonomy.INITIAL_STATUSES[table]}


# ----------------------------------------------------------------------------
# Intake, productie, instellingen en budget
# ----------------------------------------------------------------------------


def submission(conn: sqlite3.Connection, project_id: int, /, **columns: Any) -> int:
    """Een inzending (``intake_submissions``). Zonder ``intake_version``: de volgende van deze inzending."""
    values: dict[str, Any] = {
        "project_id": project_id,
        "source": "test",
        "external_id": f"test-{project_id}",
        "contract_version": "1.1",
        "payload": {"child": {"first_name": "Fictief kind"}, "note": "fictieve testinzending"},
        "received_by": TESTER,
        "received_at": utc_now(),
        **columns,
    }
    values.setdefault(
        "intake_version",
        next_number(
            conn, "intake_submissions", "intake_version", source=values["source"], external_id=values["external_id"]
        ),
    )
    values.setdefault("payload_sha256", _hash_of(values["payload"]))
    return insert(conn, "intake_submissions", values)


def job(
    conn: sqlite3.Connection, project_id: int, submission_id: int, /, *, direct: bool = False, **columns: Any
) -> int:
    """Een productie (``production_jobs``). Wat een status vraagt (reservering, reden, einde), komt er vanzelf bij.

    Een productie begint in de wachtrij; een andere status bereikt de bouwer langs de overgangen. Wat een
    overgang vraagt (een review-PDF van deze productie, een goedkeuring, een vrijgegeven boek), moet er dus al
    zijn; maak de productie anders eerst in de wachtrij en gebruik daarna ``advance``.
    """
    now = utc_now()
    values: dict[str, Any] = {
        "project_id": project_id,
        "submission_id": submission_id,
        "mode": "mock",
        "status": "queued",
        "created_by": TESTER,
        "created_at": now,
        "updated_at": now,
        **columns,
    }
    if values.get("status_reason") == "needs_human_decision":
        values.setdefault("status_detail", {"cause": "stop_human"})
    return _create(conn, "production_jobs", values, direct=direct)


def job_config(conn: sqlite3.Connection, job_id: int, /, **columns: Any) -> int:
    """Een versie van de instellingen van een productie (``production_job_configs``)."""
    values: dict[str, Any] = {
        "job_id": job_id,
        "config": {"roles": {}, "note": "fictieve instellingen"},
        "budget_micros": 0,
        "created_by": TESTER,
        "created_at": utc_now(),
        **columns,
    }
    values.setdefault("version_no", next_number(conn, "production_job_configs", "version_no", job_id=job_id))
    values.setdefault("config_sha256", _hash_of(values["config"]))
    return insert(conn, "production_job_configs", values)


def project_budget(conn: sqlite3.Connection, project_id: int, /, **columns: Any) -> int:
    """Een versie van het budget van een project (``project_budgets``); alleen een mens zet het."""
    values: dict[str, Any] = {
        "project_id": project_id,
        "budget_micros": 1_000_000,
        "set_by": TESTER,
        "created_at": utc_now(),
        **columns,
    }
    values.setdefault("version_no", next_number(conn, "project_budgets", "version_no", project_id=project_id))
    return insert(conn, "project_budgets", values)


# ----------------------------------------------------------------------------
# Stappen, uitvoeringen en aanroepen
# ----------------------------------------------------------------------------


def step(
    conn: sqlite3.Connection, job_id: int, step_key: str, /, *, direct: bool = False, **columns: Any
) -> int:
    """De stand van een stap (``production_steps``); het project volgt uit de productie.

    Een stap begint als 'pending'. Lopen (en dus ook gelukt of mislukt zijn) kan alleen binnen een lopende
    productie; zonder uitvoering erbij, want die bouwt ``run``.
    """
    (project_id,) = _one(conn, "SELECT project_id FROM production_jobs WHERE id = ?", (job_id,))
    now = utc_now()
    values: dict[str, Any] = {
        "job_id": job_id,
        "project_id": project_id,
        "step_key": step_key,
        "status": "pending",
        "created_at": now,
        "updated_at": now,
        **columns,
    }
    return _create(conn, "production_steps", values, direct=direct)


def run(conn: sqlite3.Connection, step_id: int, /, *, direct: bool = False, **columns: Any) -> int:
    """Een uitvoering van een stap (``step_runs``), standaard met de nieuwste instellingen van de productie.

    Een uitvoering begint als 'running' bij een stap die loopt (en zonder andere lopende uitvoering); een
    afgeronde uitvoering is een lopende die daarna één keer is afgerond.
    """
    job_id, project_id = _one(conn, "SELECT job_id, project_id FROM production_steps WHERE id = ?", (step_id,))
    values: dict[str, Any] = {
        "step_id": step_id,
        "job_id": job_id,
        "project_id": project_id,
        "status": "running",
        "input_fingerprint": FINGERPRINT,
        "runner": RUNNER,
        "started_at": utc_now(),
        **columns,
    }
    if "job_config_id" not in values:
        (values["job_config_id"],) = _one(
            conn, "SELECT MAX(id) FROM production_job_configs WHERE job_id = ?", (values["job_id"],)
        )
    values.setdefault("run_no", next_number(conn, "step_runs", "run_no", step_id=step_id))
    return _create(conn, "step_runs", values, direct=direct)


def call(conn: sqlite3.Connection, step_run_id: int, /, *, direct: bool = False, **columns: Any) -> int:
    """Een aanroep van een dienst (``provider_calls``) binnen een uitvoering.

    Nep of echt volgt standaard de soort productie. Met ``fallback_of_call_id`` is het een reservemodel
    voor dezelfde vraag: sleutel, vraag en hash komen dan van de uitgevallen aanroep, de reden van zijn
    soort fout. Het pogingnummer is standaard het volgende voor deze vraag. Een aanroep wordt vastgelegd
    als 'started' (vóór het versturen) en daarna één keer afgerond, met de uitkomst die bij de status hoort.
    """
    project_id, job_id, config_id, mode = _one(
        conn,
        "SELECT r.project_id, r.job_id, r.job_config_id, j.mode"
        " FROM step_runs AS r JOIN production_jobs AS j ON j.id = r.job_id WHERE r.id = ?",
        (step_run_id,),
    )
    values: dict[str, Any] = {
        "project_id": project_id,
        "job_id": job_id,
        "step_run_id": step_run_id,
        "job_config_id": config_id,
        "role": "writer",
        "kind": "text",
        "is_mock": mode == "mock",
        "status": "started",
        "started_at": utc_now(),
        **columns,
    }
    values.setdefault("provider", "mock" if values["is_mock"] else "test-dienst")
    values.setdefault("requested_model", "mock-tekst-1" if values["is_mock"] else "test-model-1")
    original = values.get("fallback_of_call_id")
    if original is not None:
        key, request, request_hash, model, failure_kind = _one(
            conn,
            "SELECT idempotency_key, request, request_hash, requested_model, failure_kind"
            " FROM provider_calls WHERE id = ?",
            (original,),
        )
        values.setdefault("is_fallback", True)
        values.setdefault("idempotency_key", key)
        values.setdefault("request", request)
        values.setdefault("request_hash", request_hash)
        values.setdefault(
            "fallback_reason", {"reason_kind": failure_kind, "from_model": model, "to_model": values["requested_model"]}
        )
    values.setdefault("idempotency_key", f"uitvoering-{step_run_id}:{values['role']}")
    values.setdefault("request", {"prompt": "fictieve vraag", "role": values["role"]})
    values.setdefault("request_hash", _hash_of(values["request"]))
    values.setdefault(
        "attempt_no",
        next_number(
            conn,
            "provider_calls",
            "attempt_no",
            idempotency_key=values["idempotency_key"],
            request_hash=values["request_hash"],
        ),
    )
    return _create(conn, "provider_calls", values, direct=direct)


# ----------------------------------------------------------------------------
# Documenten en uitkomsten van controles
# ----------------------------------------------------------------------------


def artifact(conn: sqlite3.Connection, project_id: int, kind: str, /, **columns: Any) -> int:
    """Een versie van een document van de keten (``artifacts``). Zonder ``version_no``: de volgende.

    Bij een uitvoering hoort de productie van die uitvoering; een besluit van een mens
    (``human_decision``) heeft standaard basis 'human' en de naam van de tester.
    """
    values: dict[str, Any] = {
        "project_id": project_id,
        "kind": kind,
        "scope": "",
        "content": {"kind": kind, "note": "fictief document"},
        "basis": "human" if kind == "human_decision" else "deterministic",
        "created_at": utc_now(),
        **columns,
    }
    values.setdefault("is_mock", values["basis"] == "simulated")
    if values.get("step_run_id") is not None and "job_id" not in values:
        (values["job_id"],) = _one(conn, "SELECT job_id FROM step_runs WHERE id = ?", (values["step_run_id"],))
    if kind == "human_decision":
        values.setdefault("created_by", TESTER)
    values.setdefault(
        "version_no",
        next_number(conn, "artifacts", "version_no", project_id=project_id, kind=kind, scope=values["scope"]),
    )
    values.setdefault("content_sha256", _hash_of(values["content"]))
    return insert(conn, "artifacts", values)


def qa_result(conn: sqlite3.Connection, step_run_id: int, /, **columns: Any) -> int:
    """De uitkomst van één controle op één doel (``qa_results``); het project volgt uit de uitvoering."""
    (project_id,) = _one(conn, "SELECT project_id FROM step_runs WHERE id = ?", (step_run_id,))
    values: dict[str, Any] = {
        "project_id": project_id,
        "step_run_id": step_run_id,
        "rule_id": "TEST-01",
        "rule_version": "1",
        "level": "individual",
        "target_type": "book",
        "outcome": "pass",
        "basis": "deterministic",
        "created_at": utc_now(),
        **columns,
    }
    values.setdefault("is_mock", values["basis"] == "simulated")
    if values["outcome"] == "finding":
        values.setdefault("severity", "signal")
    if values["outcome"] == "not_executable":
        values.setdefault("reason", "Fictieve reden: niet uit te voeren.")
    return insert(conn, "qa_results", values)


def qa_label(conn: sqlite3.Connection, project_id: int, label: str, /, **columns: Any) -> int:
    """Het oordeel van een mens over een uitkomst (``qa_labels``); "gemist" zonder uitkomst."""
    values: dict[str, Any] = {
        "project_id": project_id,
        "label": label,
        "reviewer": TESTER,
        "created_at": utc_now(),
        **columns,
    }
    if label in ("missed", "accepted"):
        values.setdefault("description", "Fictieve toelichting van de beoordelaar.")
    return insert(conn, "qa_labels", values)


# ----------------------------------------------------------------------------
# Uitvoer en beoordeling van het boek
# ----------------------------------------------------------------------------


def book_export(
    conn: sqlite3.Connection,
    project_id: int,
    /,
    *,
    kind: str,
    sha256: str,
    byte_size: int,
    fingerprint: str,
    **columns: Any,
) -> int:
    """Een export van een andere soort dan 'final' (``review`` of ``released``), met een eigen exportpoging.

    Zoals de exportpoort van ronde 1 dat vraagt (migratie 0005): eerst een open poging van dezelfde
    soort en dezelfde maker; de database sluit die af als de export erbij komt. Eén PDF-bestand
    (``sha256``, ``byte_size``; het moet in de bestandsopslag staan) dient als binnenwerk én kaft.
    """
    now = utc_now()
    created_by = columns.pop("created_by", TESTER)
    attempt_id = insert(
        conn,
        "export_attempts",
        {"project_id": project_id, "kind": kind, "status": "open", "created_by": created_by, "created_at": now},
    )
    values: dict[str, Any] = {
        "project_id": project_id,
        "kind": kind,
        "attempt_id": attempt_id,
        "page_count": 24,
        "interior_sha256": sha256,
        "interior_bytes": byte_size,
        "cover_sha256": sha256,
        "cover_bytes": byte_size,
        "fingerprint": fingerprint,
        "manifest": {"kind": kind, "fingerprint": fingerprint, "note": "fictieve export"},
        "created_by": created_by,
        "created_at": now,
        **columns,
    }
    return insert(conn, "book_exports", values)


def book_review(
    conn: sqlite3.Connection, project_id: int, decision: str, fingerprint: str, /, **columns: Any
) -> int:
    """Een beoordeling van het hele boek door een mens (``book_reviews``)."""
    values: dict[str, Any] = {
        "project_id": project_id,
        "decision": decision,
        "fingerprint": fingerprint,
        "reviewer": TESTER,
        "created_at": utc_now(),
        **columns,
    }
    if decision == "changes_requested":
        values.setdefault("feedback", [{"target_type": "general", "target_id": None, "comment": "Fictieve opmerking."}])
    return insert(conn, "book_reviews", values)


# ----------------------------------------------------------------------------
# Merkmasters, projectreferenties en verbeterkandidaten
# ----------------------------------------------------------------------------


def brand_master(
    conn: sqlite3.Connection, master_key: str, role: str, /, *, direct: bool = False, **columns: Any
) -> int:
    """Een versie van een merkmaster (``brand_masters``). Zonder bestand erbij: een niet-bestaand testbestand
    (alleen voor proeven op het schema; geef bij echte testgegevens het bestand uit de opslag mee).

    Een master begint als 'imported'; vrijgeven of intrekken is een overgang daarna."""
    now = utc_now()
    values: dict[str, Any] = {
        "master_key": master_key,
        "role": role,
        "sha256": "0" * 64,
        "file_ext": "png",
        "mime_type": "image/png",
        "byte_size": 1,
        "width": 1,
        "height": 1,
        "source_note": "Fictieve testmaster, geen echt merkbestand.",
        "status": "imported",
        "imported_by": TESTER,
        "imported_at": now,
        **columns,
    }
    values.setdefault("version_no", next_number(conn, "brand_masters", "version_no", master_key=master_key))
    return _create(conn, "brand_masters", values, direct=direct)


def room_plate(
    conn: sqlite3.Connection, room: str, view: str, light: str = "day", /, *, direct: bool = False, **columns: Any
) -> int:
    """Een versie van een kamerplaat (``room_plates``, migratie 0007). Zonder bestand erbij, zoals ``brand_master``.

    De sleutel volgt uit de kamer, de kijkhoek en de stand (LIVING-ROOM-WHOLE-DAY). De hash hangt aan de sleutel:
    twee kamerplaten krijgen zo vanzelf een verschillend bestand, want één bestand kan er geen twee zijn."""
    values: dict[str, Any] = {
        "plate_key": f"{room}-{view}-{light}".replace("_", "-").upper(),
        "room": room,
        "view": view,
        "light": light,
        "file_ext": "png",
        "mime_type": "image/png",
        "byte_size": 1,
        "width": 2,
        "height": 1,
        "source_note": "Fictieve testkamer, geen echte kamerplaat.",
        "status": "imported",
        "imported_by": TESTER,
        "imported_at": utc_now(),
        **columns,
    }
    values.setdefault("sha256", sha256_text(f"kamerplaat {values['plate_key']}"))
    values.setdefault("version_no", next_number(conn, "room_plates", "version_no", plate_key=values["plate_key"]))
    return _create(conn, "room_plates", values, direct=direct)


def project_reference(
    conn: sqlite3.Connection,
    project_id: int,
    ref_key: str,
    role: str,
    image_id: int,
    /,
    *,
    direct: bool = False,
    **columns: Any,
) -> int:
    """Een versie van een referentiebeeld van een project (``project_references``).

    Een stijl- of layoutreferentie is altijd een proefstand-in (``MOCK-...``, ``is_mock``). Een referentie
    begint als kandidaat; wie besliste, komt er bij de overgang vanzelf bij: 'voorlopig' is de engine,
    'goedgekeurd' en 'afgekeurd' een mens.
    """
    values: dict[str, Any] = {
        "project_id": project_id,
        "ref_key": ref_key,
        "role": role,
        "image_id": image_id,
        "status": "candidate",
        "is_mock": role in ("style_master", "layout_master"),
        "created_by": RUNNER,
        "created_at": utc_now(),
        **columns,
    }
    values.setdefault(
        "version_no", next_number(conn, "project_references", "version_no", project_id=project_id, ref_key=ref_key)
    )
    return _create(conn, "project_references", values, direct=direct)


def improvement(conn: sqlite3.Connection, project_id: int, /, *, direct: bool = False, **columns: Any) -> int:
    """Een verbeterkandidaat (``improvement_candidates``); vrijgeven of afwijzen doet een mens.

    Een kandidaat begint als 'proposed'; vrijgeven gaat via 'testing', met bewijs van de proef in de vorm van
    het ontwerp (``TEST_EVIDENCE``).
    """
    values: dict[str, Any] = {
        "project_id": project_id,
        "target_kind": "standard",
        "title": "Fictieve verbeterkandidaat",
        "basis": "human",
        "status": "proposed",
        "created_by": TESTER,
        "created_at": utc_now(),
        **columns,
    }
    return _create(conn, "improvement_candidates", values, direct=direct)


# ----------------------------------------------------------------------------
# Een lopende keten in één keer
# ----------------------------------------------------------------------------


def running_chain(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    step_key: str = "personalization",
    scope: str = "",
    mode: str = "mock",
    budget_micros: int = 0,
    paid_calls_approved_by: str = "",
    config: Mapping[str, Any] | None = None,
) -> Chain:
    """Inzending (de nieuwste van het project, of een nieuwe), een lopende productie, instellingen, een
    lopende stap en een lopende uitvoering: alles wat een stap nodig heeft om iets vast te leggen."""
    found = conn.execute(
        "SELECT id FROM intake_submissions WHERE project_id = ? ORDER BY intake_version DESC, id DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    submission_id = int(found[0]) if found else submission(conn, project_id)
    job_id = job(conn, project_id, submission_id, mode=mode, status="running")
    config_values: dict[str, Any] = {"budget_micros": budget_micros, "paid_calls_approved_by": paid_calls_approved_by}
    if config is not None:
        config_values["config"] = dict(config)
    config_id = job_config(conn, job_id, **config_values)
    step_id = step(conn, job_id, step_key, scope=scope, status="running")
    run_id = run(conn, step_id, job_config_id=config_id)
    return Chain(project_id, submission_id, job_id, config_id, step_id, run_id)
