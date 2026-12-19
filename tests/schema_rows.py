"""Rijbouwers voor de tabellen van de productie-engine (migratie 0006), voor tests.

Elke functie voegt met gewone SQL één geldige rij toe en geeft het id terug. Ontbrekende waarden krijgen
een geldige standaard (een volgend versienummer, een hash die bij de inhoud past, wie en wanneer); elke
kolom is met een trefwoord te overschrijven, ook met een ongeldige waarde (om de database te laten
weigeren). JSON mag als ``dict``/``list`` (wordt canoniek JSON) of als kant-en-klare tekst.

Dit gaat bewust langs de services heen: die bestaan pas vanaf ronde 4 (C1, C2, CTX). Er komt dus ook
geen regel in het logboek (``events``). Gebruik deze bouwers alleen voor testgegevens en proeven op het
schema; de echte weg loopt altijd via ``kinderboek.core.Backend``.

De verbinding mag een kale verbinding zijn of een verbinding van de applicatie (``backend.db.write()``).
Alle gegevens zijn fictief.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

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


def insert(conn: sqlite3.Connection, table: str, values: Mapping[str, object]) -> int:
    """Voeg één rij toe met precies deze kolommen; geeft het id terug."""
    columns = list(values)
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"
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
# Intake, productie, instellingen en budget
# ----------------------------------------------------------------------------


def submission(conn: sqlite3.Connection, project_id: int, **columns: Any) -> int:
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


def job(conn: sqlite3.Connection, project_id: int, submission_id: int, **columns: Any) -> int:
    """Een productie (``production_jobs``). Wat een status vraagt (reservering, reden, einde), komt er vanzelf bij."""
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
    status = values["status"]
    if status == "running":
        values.setdefault("lease_owner", RUNNER)
        values.setdefault("lease_expires_at", later(10))
    default_reason = {
        "needs_input": "clarification_needed",
        "blocked": "internal_error",
        "cancelled": "cancelled_by_human",
    }
    if status in default_reason:
        values.setdefault("status_reason", default_reason[status])
    if values.get("status_reason") == "needs_human_decision":
        values.setdefault("status_detail", {"cause": "stop_human"})
    if status in ("completed", "cancelled"):
        values.setdefault("finished_at", now)
    return insert(conn, "production_jobs", values)


def job_config(conn: sqlite3.Connection, job_id: int, **columns: Any) -> int:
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


def project_budget(conn: sqlite3.Connection, project_id: int, **columns: Any) -> int:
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


def step(conn: sqlite3.Connection, job_id: int, step_key: str, **columns: Any) -> int:
    """De stand van een stap (``production_steps``); het project volgt uit de productie."""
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
    if values["status"] == "succeeded":
        values.setdefault("input_fingerprint", FINGERPRINT)
    return insert(conn, "production_steps", values)


def run(conn: sqlite3.Connection, step_id: int, **columns: Any) -> int:
    """Een uitvoering van een stap (``step_runs``), standaard met de nieuwste instellingen van de productie."""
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
    status = values["status"]
    if status != "running":
        values.setdefault("finished_at", utc_now())
    if status in ("failed", "blocked", "interrupted"):
        values.setdefault("error_kind", status)
    return insert(conn, "step_runs", values)


#: De uitkomst die bij een afgeronde status hoort, als er geen is opgegeven.
_OUTCOME_OF_STATUS = {"succeeded": "ok", "failed": "error", "rejected": "refusal", "unknown_outcome": "interrupted"}


def call(conn: sqlite3.Connection, step_run_id: int, **columns: Any) -> int:
    """Een aanroep van een dienst (``provider_calls``) binnen een uitvoering.

    Nep of echt volgt standaard de soort productie. Met ``fallback_of_call_id`` is het een reservemodel
    voor dezelfde vraag: sleutel, vraag en hash komen dan van de uitgevallen aanroep, de reden van zijn
    soort fout. Het pogingnummer is standaard het volgende voor deze vraag.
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
    status = values["status"]
    if status != "started":
        values.setdefault("finished_at", utc_now())
        outcome = _OUTCOME_OF_STATUS.get(status, "")
        values.setdefault("outcome", "image" if outcome == "ok" and values["kind"] == "image" else outcome)
    if status == "succeeded":
        values.setdefault("served_model", values["requested_model"])
    if status == "unknown_outcome":
        values.setdefault("possibly_paid", True)
    return insert(conn, "provider_calls", values)


# ----------------------------------------------------------------------------
# Documenten en uitkomsten van controles
# ----------------------------------------------------------------------------


def artifact(conn: sqlite3.Connection, project_id: int, kind: str, **columns: Any) -> int:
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


def qa_result(conn: sqlite3.Connection, step_run_id: int, **columns: Any) -> int:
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


def qa_label(conn: sqlite3.Connection, project_id: int, label: str, **columns: Any) -> int:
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


def book_review(conn: sqlite3.Connection, project_id: int, decision: str, fingerprint: str, **columns: Any) -> int:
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


def brand_master(conn: sqlite3.Connection, master_key: str, role: str, **columns: Any) -> int:
    """Een versie van een merkmaster (``brand_masters``). Zonder bestand erbij: een niet-bestaand testbestand
    (alleen voor proeven op het schema; geef bij echte testgegevens het bestand uit de opslag mee)."""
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
    if values["status"] == "released":
        values.setdefault("released_by", TESTER)
        values.setdefault("released_at", now)
    if values["status"] == "retired":
        values.setdefault("retired_by", TESTER)
        values.setdefault("retired_at", now)
    return insert(conn, "brand_masters", values)


def project_reference(
    conn: sqlite3.Connection, project_id: int, ref_key: str, role: str, image_id: int, **columns: Any
) -> int:
    """Een versie van een referentiebeeld van een project (``project_references``).

    Een stijl- of layoutreferentie is altijd een proefstand-in (``MOCK-...``, ``is_mock``). Wie besliste,
    komt er vanzelf bij: 'voorlopig' is de engine, 'goedgekeurd' en 'afgekeurd' een mens.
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
    if values["status"] != "candidate":
        values.setdefault("decided_by", RUNNER if values["status"] == "provisional" else TESTER)
        values.setdefault("decided_at", utc_now())
    return insert(conn, "project_references", values)


def improvement(conn: sqlite3.Connection, project_id: int, **columns: Any) -> int:
    """Een verbeterkandidaat (``improvement_candidates``); vrijgeven of afwijzen doet een mens."""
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
    if values["status"] in ("released", "rejected"):
        values.setdefault("decided_by", TESTER)
        values.setdefault("decided_at", utc_now())
    if values["status"] == "released":
        values.setdefault("test_evidence", [{"test": "fictieve gecontroleerde proef", "passed": True}])
    return insert(conn, "improvement_candidates", values)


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
