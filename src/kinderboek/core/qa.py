"""Uitkomsten van controles (QA) en het oordeel van mensen daarover.

Elke uitgevoerde controle wordt een rij in ``qa_results``: ook een controle die slaagde (``pass``) of
niet kon worden uitgevoerd (``not_executable``, met de reden). Elke uitkomst noemt haar regel en versie,
haar niveau (één onderdeel, vergelijkend, het hele boek) en waarop ze berust (``basis``: een vaste regel,
een oordeel van een model of een simulatie) en of er een nepdienst bij betrokken was (``is_mock``).

Gaat een controle over een beeld, dan komt er ook iets in de bestaande tabellen, zodat de schermen
Beoordelen en Fouten en de controle vóór het drukken het zien (ontwerp §5.6):

- per beeld per uitvoering van een stap (``step_run_id``) één beoordeling (``reviews``) van de engine.
  Het oordeel gaat over álle uitkomsten van dat beeld in die uitvoering, ook die van eerdere aanroepen
  (een stap kan in één uitvoering meer keer vastleggen, bijvoorbeeld eerst de controles van een poging
  en daarna de regressiecontrole VS10, of een beeld in twee overlappende groepen van de vergelijkende
  controle): 'afgekeurd' zodra er één blokkerende bevinding bij is (ernst ``critical`` of ``reject``),
  anders 'goedgekeurd'. Een blokkerende bevinding wordt in die uitvoering nooit meer goedgemaakt. Een
  volgende aanroep in dezelfde uitvoering geeft alleen een nieuwe beoordeling als het oordeel daardoor
  verandert in 'afgekeurd', of als ze zelf een blokkerende bevinding heeft terwijl iemand het beeld na de
  afkeuring van deze uitvoering nog beoordeelde: na een aanroep met een blokkerende bevinding is de
  laatste beoordeling van het beeld altijd een afkeuring. Anders blijft de beoordeling van die uitvoering
  staan.
- Een goedkeuring van de engine gaat nooit over een besluit van een mens heen en zegt nooit meer dan er
  gecontroleerd is. Daarom komt er géén goedkeuring (alleen de uitkomsten; de reden staat in de logregel,
  zie ``APPROVAL_WITHHELD``) als het beeld is afgekeurd (dan zou het volgens de regel van ronde 1, A7,
  terug mogen komen, en dat besluit is aan een mens), als een controle in deze uitvoering niet kon worden
  uitgevoerd, of als de laatste beoordeling dóór een mens een afkeuring of 'wijzigingen nodig' is (ook als
  er sindsdien beoordelingen van de engine bij kwamen). Een controle die niet kon worden uitgevoerd,
  oordeelt niet: ze trekt een goedkeuring die er al was (ook een van eerder in dezelfde uitvoering) niet
  in. Wat er dan moet gebeuren, beslist de stap die controleerde; de uitkomst staat met haar reden in
  ``qa_results``.
- per bevinding een fout (``issues``) met ``detected_by = 'automatic'`` en ``check_id`` = de regel. Staat
  er al een open automatische fout voor hetzelfde beeld en dezelfde regel met minstens dezelfde ernst, dan
  wijst de uitkomst daarnaar in plaats van een tweede fout te maken (bijvoorbeeld als een stap na een
  onderbreking opnieuw controleert). Een zwaardere bevinding krijgt een eigen fout met haar eigen ernst:
  ze verdwijnt nooit achter een lichtere fout.

Er is geen totaalscore: geen kolom en geen functie die scores optelt. Blokkerend is alleen een bevinding
met ernst ``critical`` of ``reject``.

Een mens kan een uitkomst labelen (``qa_labels``): terecht, onterecht, bewust zo gelaten (met reden), of
een fout melden die de controle gemist heeft. Daaruit komen de trefzekerheid per regel (``label_stats``)
en de regressieset (``regression_examples``).
"""

from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from typing import Any

from ._shared import clean_text, record_event, require_bool, require_project, require_row
from .canonical import canonical_json
from .db import Database, utc_now
from .errors import NotFoundError, ValidationError
from .images import get_image
from .models import ImageRecord
from .reviews import insert_issue, insert_review, set_issue_status_in
from .taxonomy import (
    ENGINE_ACTOR_PREFIX,
    EVIDENCE_LABELS,
    ISSUE_CATEGORIES,
    POSITIVE_REVIEW_VERDICTS,
    QA_CERTAINTIES,
    QA_LABELS,
    QA_LEVELS,
    QA_OUTCOMES,
    QA_SEVERITIES,
    QA_SEVERITY_TO_ISSUE,
    QA_TARGET_TYPES,
    evidence_label,
    require_choice,
)

#: Een bevinding met deze ernst houdt haar doel tegen (ontwerp §5.6).
BLOCKING_QA_SEVERITIES: frozenset[str] = frozenset({"critical", "reject"})

#: De ernst van een fout (``taxonomy.ISSUE_SEVERITIES``) van licht naar zwaar. Een uitkomst wijst alleen
#: naar een open fout die minstens zo zwaar is als zijzelf.
ISSUE_SEVERITY_RANK: dict[str, int] = {"low": 0, "medium": 1, "high": 2}

#: Het grootste nummer dat SQLite als geheel getal kan bewaren: een groter nummer (id) bestaat nergens.
_MAX_ID = 2**63 - 1

#: Waarop een uitkomst van een controle kan berusten. Een besluit van een mens is geen uitkomst maar een label.
QA_RESULT_BASES: tuple[str, ...] = ("deterministic", "model_judgement", "simulated")

#: Van zwak naar sterk (ontwerp §2.3, "zwakste basis"): de beoordeling van een beeld noemt de zwakste.
_BASIS_STRENGTH: dict[str, int] = {"simulated": 0, "model_judgement": 1, "deterministic": 2}

#: Hooguit zoveel tekens in een regelnummer of regelversie.
MAX_RULE_LENGTH = 100

#: Waarom de engine een beeld zonder blokkerende bevinding toch niet goedkeurt (dan komen alleen de uitkomsten
#: en eventuele fouten in de database, geen beoordeling). Staat per beeld in de logregel ``qa.results_recorded``.
APPROVAL_WITHHELD: dict[str, str] = {
    # Een goedkeuring zou het afgekeurde beeld volgens de regel van ronde 1 (A7) terug laten komen; dat is
    # aan een mens (ontwerp O-10).
    "image_rejected": "Het beeld is afgekeurd; alleen een mens kan het terughalen.",
    # Niet alle controles van deze uitvoering liepen: een goedkeuring zou meer beweren dan er gecontroleerd
    # is, en een eerdere afkeuring van de engine ongedaan maken.
    "not_executable": "Niet elke controle van deze uitvoering kon worden uitgevoerd.",
    # De laatste beoordeling dóór een mens is een afkeuring of 'wijzigingen nodig': de controle vóór het
    # drukken kijkt naar de laatste beoordeling, en een automatische goedkeuring mag dat besluit niet
    # wegdrukken, ook niet als er sindsdien beoordelingen van de engine bij kwamen.
    "human_review": "De laatste beoordeling door een mens is een afkeuring of 'wijzigingen nodig'.",
}


@dataclass(frozen=True)
class QAFinding:
    """Invoer: één uitgevoerde controle op één doel."""

    rule_id: str
    rule_version: str
    level: str
    target_type: str
    outcome: str
    basis: str
    is_mock: bool
    severity: str = ""  # critical | reject | signal (alleen bij outcome 'finding')
    image_id: int | None = None
    scene_id: int | None = None
    artifact_id: int | None = None
    provider_call_id: int | None = None
    certainty: str = ""
    expected: str = ""
    observed: str = ""
    region: dict = field(default_factory=dict)
    evidence: dict = field(default_factory=dict)
    intentional_change: bool = False
    revision_target: str = ""
    reason: str = ""
    category: str = ""  # taxonomy.ISSUE_CATEGORIES; verplicht bij een bevinding met image_id
    entity_id: int | None = None
    compared_image_id: int | None = None


@dataclass(frozen=True)
class QAResult:
    """Eén vastgelegde uitkomst (alle kolommen van ``qa_results``)."""

    id: int
    project_id: int
    step_run_id: int
    provider_call_id: int | None
    rule_id: str
    rule_version: str
    level: str
    target_type: str
    image_id: int | None
    scene_id: int | None
    artifact_id: int | None
    outcome: str
    severity: str
    basis: str
    is_mock: bool
    certainty: str
    expected: str
    observed: str
    region: dict
    evidence: dict
    intentional_change: bool
    revision_target: str
    reason: str
    issue_id: int | None
    reviewer: str
    created_at: str


@dataclass(frozen=True)
class QALabel:
    """Het oordeel van een mens over een uitkomst, of een gemiste fout (zonder uitkomst)."""

    id: int
    project_id: int
    qa_result_id: int | None
    label: str
    rule_id: str
    image_id: int | None
    scene_id: int | None
    issue_id: int | None
    description: str
    reviewer: str
    created_at: str


@dataclass(frozen=True)
class RecordedQA:
    """Wat ``record_results`` vastlegde: de uitkomsten (in de volgorde van de invoer), de nieuwe
    beoordelingen en de nieuwe fouten. Een uitkomst die naar een al open fout wijst, staat in
    ``QAResult.issue_id``; die fout staat niet in ``issue_ids``."""

    results: tuple[QAResult, ...]
    review_ids: tuple[int, ...]
    issue_ids: tuple[int, ...]


class QAService:
    def __init__(self, db: Database) -> None:
        self._db = db

    # --------------------------------------------------------------- uitkomsten

    def record_results(
        self, project_id: int, step_run_id: int, findings: Sequence[QAFinding], *, reviewer: str
    ) -> RecordedQA:
        """Leg de uitkomsten van een controle vast, in één transactie (zie de moduletekst).

        ``step_run_id`` is de lopende uitvoering van de stap die controleerde; ``reviewer`` is de engine
        (een naam die met ``engine:`` begint). Bij een beeld komen er ook een beoordeling en fouten bij.
        Een stap mag in één uitvoering meer keer vastleggen: het oordeel over een beeld telt alle
        uitkomsten van dat beeld in die uitvoering, en een blokkerende bevinding wordt daarin nooit
        goedgemaakt. Geen uitkomsten: er wordt niets vastgelegd. Een ongeldige uitkomst: er wordt niets
        vastgelegd.
        """
        project_id = _required_id(project_id, "Het project")
        step_run_id = _required_id(step_run_id, "De uitvoering")
        reviewer = _engine_actor(reviewer)
        if isinstance(findings, (str, bytes)) or not isinstance(findings, Sequence):
            raise ValidationError("De uitkomsten moeten een lijst van QAFinding zijn.")
        clean = [_clean_finding(finding, position) for position, finding in enumerate(findings, start=1)]
        with _database_refusals(), self._db.write() as conn:
            return _record(conn, project_id, step_run_id, clean, reviewer)

    def results(
        self,
        project_id: int,
        *,
        image_id: int | None = None,
        step_run_id: int | None = None,
        rule_id: str | None = None,
        level: str | None = None,
    ) -> list[QAResult]:
        """De uitkomsten van een project, in de volgorde waarin ze zijn vastgelegd. Filters zijn optioneel."""
        project_id = _required_id(project_id, "Het project")
        filters = (
            ("image_id", _optional_id(image_id, "Het beeld")),
            ("step_run_id", _optional_id(step_run_id, "De uitvoering")),
            ("rule_id", None if rule_id is None else _rule(rule_id, "De regel (rule_id)", required=False)),
        )
        query = "SELECT * FROM qa_results WHERE project_id = ?"
        params: list[object] = [project_id]
        for column, value in filters:
            if value is not None:
                query += f" AND {column} = ?"  # vaste kolomnamen, geen invoer
                params.append(value)
        if level is not None:
            query += " AND level = ?"
            params.append(_choice(level, QA_LEVELS, "het niveau"))
        with self._db.read() as conn:
            require_project(conn, project_id)
            return [result_from_row(row) for row in conn.execute(query + " ORDER BY id", params)]

    def get_result(self, result_id: int) -> QAResult:
        result_id = _required_id(result_id, "De uitkomst")
        with self._db.read() as conn:
            return _get_result(conn, result_id)

    # ------------------------------------------------------------------ labels

    def add_label(
        self,
        project_id: int,
        label: str,
        *,
        reviewer: str,
        qa_result_id: int | None = None,
        description: str = "",
        rule_id: str = "",
        image_id: int | None = None,
        scene_id: int | None = None,
        issue_id: int | None = None,
    ) -> QALabel:
        """Leg het oordeel van een mens vast (zie ``add_label_in``)."""
        with _database_refusals(), self._db.write() as conn:
            return add_label_in(
                conn,
                project_id,
                label,
                reviewer=reviewer,
                qa_result_id=qa_result_id,
                description=description,
                rule_id=rule_id,
                image_id=image_id,
                scene_id=scene_id,
                issue_id=issue_id,
            )

    def labels(
        self, project_id: int | None = None, *, rule_id: str | None = None, image_id: int | None = None
    ) -> list[QALabel]:
        """De labels (van één project, of van alle projecten), in de volgorde waarin ze zijn gegeven."""
        project_id = _optional_id(project_id, "Het project")
        filters = (
            ("project_id", project_id),
            ("rule_id", None if rule_id is None else _rule(rule_id, "De regel (rule_id)", required=False)),
            ("image_id", _optional_id(image_id, "Het beeld")),
        )
        query = "SELECT * FROM qa_labels WHERE 1 = 1"
        params: list[object] = []
        for column, value in filters:
            if value is not None:
                query += f" AND {column} = ?"  # vaste kolomnamen, geen invoer
                params.append(value)
        with self._db.read() as conn:
            if project_id is not None:
                require_project(conn, project_id)
            return [label_from_row(row) for row in conn.execute(query + " ORDER BY id", params)]

    def label_stats(self, *, rule_id: str | None = None) -> dict[str, dict[str, int]]:
        """Per regel hoe mensen de uitkomsten beoordeelden, over alle projecten.

        ``{rule_id: {"confirmed", "false_positive", "missed", "accepted", "unlabelled"}}``. Per uitkomst telt
        het laatste label; een uitkomst zonder label telt als ``unlabelled``. ``missed`` telt de gemiste
        fouten die een mens bij die regel meldde (een gemiste fout zonder regel staat onder ``""``).
        Er wordt niets opgeteld tot een score.
        """
        if rule_id is not None:
            rule_id = _rule(rule_id, "De regel (rule_id)", required=False)
        stats: dict[str, dict[str, int]] = {}

        def bucket(key: str) -> dict[str, int]:
            return stats.setdefault(key, {**{name: 0 for name in QA_LABELS}, "unlabelled": 0})

        where, params = ("WHERE r.rule_id = ?", [rule_id]) if rule_id is not None else ("", [])
        with self._db.read() as conn:
            for row in conn.execute(
                "SELECT r.rule_id, l.label FROM qa_results AS r"
                " LEFT JOIN qa_labels AS l ON l.id = (SELECT MAX(id) FROM qa_labels WHERE qa_result_id = r.id) "
                + where,
                params,
            ):
                bucket(row["rule_id"])[row["label"] or "unlabelled"] += 1
            missed_where = " AND rule_id = ?" if rule_id is not None else ""
            for row in conn.execute(
                "SELECT rule_id, COUNT(*) AS n FROM qa_labels WHERE label = 'missed'"
                + missed_where
                + " GROUP BY rule_id",
                params,
            ):
                bucket(row["rule_id"])["missed"] += int(row["n"])
        return {key: stats[key] for key in sorted(stats)}

    def regression_examples(self, *, rule_id: str | None = None) -> list[dict]:
        """De regressieset uit de labels: voorbeelden waarvan een mens zei wat de juiste uitkomst is.

        Elk voorbeeld: ``{rule_id, label, image_sha256, region, outcome, qa_result_id}``. Per uitkomst telt
        het laatste label. Alleen voorbeelden met een beeld (de hash zegt precies welk bestand) en een regel;
        een gemist voorbeeld heeft geen uitkomst (``outcome`` leeg, ``qa_result_id`` ``None``).
        """
        if rule_id is not None:
            rule_id = _rule(rule_id, "De regel (rule_id)", required=False)
        result_filter = " WHERE r.rule_id = ?" if rule_id is not None else ""
        missed_filter = " AND l.rule_id = ?" if rule_id is not None else ""
        params = [rule_id, rule_id] if rule_id is not None else []
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT l.id AS label_id, r.rule_id AS rule_id, l.label AS label, i.sha256 AS image_sha256,"
                " r.region AS region, r.outcome AS outcome, r.id AS qa_result_id"
                " FROM qa_results AS r"
                " JOIN qa_labels AS l ON l.id = (SELECT MAX(id) FROM qa_labels WHERE qa_result_id = r.id)"
                " JOIN images AS i ON i.id = r.image_id"
                f"{result_filter}"  # alleen een vaste tekst met een vraagteken, geen invoer
                " UNION ALL"
                " SELECT l.id, l.rule_id, l.label, i.sha256, '{}', '', NULL"
                " FROM qa_labels AS l JOIN images AS i ON i.id = l.image_id"
                f" WHERE l.label = 'missed' AND l.rule_id <> ''{missed_filter}"
                " ORDER BY label_id",
                params,
            ).fetchall()
        return [
            {
                "rule_id": row["rule_id"],
                "label": row["label"],
                "image_sha256": row["image_sha256"],
                "region": json.loads(row["region"]),
                "outcome": row["outcome"],
                "qa_result_id": row["qa_result_id"],
            }
            for row in rows
        ]

    # ------------------------------------------------------------------- fouten

    def resolve_superseded_issues(
        self,
        project_id: int,
        *,
        image_ids: Sequence[int],
        resolved_in_image_id: int,
        note: str,
        actor: str,
    ) -> list[int]:
        """Sluit de open automatische fouten van vervangen pogingen af: 'opgelost' in het nieuwe beeld.

        Voor elke open fout met ``detected_by = 'automatic'`` van de beelden ``image_ids``: status
        'opgelost' met ``resolved_in_image_id`` (via ``set_issue_status_in``, met de gewone logregel), plus
        één regel ``qa.issues_resolved``. Fouten die een mens vond, blijven open: die sluit een mens.
        Nog eens aanroepen verandert niets meer (er is dan niets open). Geeft de gesloten fouten, oplopend.
        """
        project_id = _required_id(project_id, "Het project")
        if isinstance(image_ids, (str, bytes)) or not isinstance(image_ids, Sequence):
            raise ValidationError("Geef de vervangen beelden als een lijst van nummers (id's).")
        superseded = sorted({_required_id(image_id, "Een vervangen beeld") for image_id in image_ids})
        resolved_in_image_id = _required_id(resolved_in_image_id, "Het nieuwe beeld")
        note = _text(note, "De toelichting")
        actor = _text(actor, "Wie de fouten afsluit", required=True)
        if resolved_in_image_id in superseded:
            raise ValidationError("Het nieuwe beeld kan niet zelf een van de vervangen beelden zijn.")
        with _database_refusals(), self._db.write() as conn:
            require_project(conn, project_id)
            for image_id in (resolved_in_image_id, *superseded):
                if get_image(conn, image_id).project_id != project_id:
                    raise ValidationError(f"Afbeelding #{image_id} hoort bij een ander project.")
            if not superseded:
                return []
            marks = ", ".join("?" for _ in superseded)
            open_ids = [
                int(row[0])
                for row in conn.execute(
                    f"SELECT id FROM issues WHERE image_id IN ({marks})"  # alleen vraagtekens, geen invoer
                    " AND detected_by = 'automatic' AND status = 'open' ORDER BY id",
                    superseded,
                )
            ]
            for issue_id in open_ids:
                set_issue_status_in(
                    conn,
                    issue_id,
                    "resolved",
                    resolution_note=note,
                    resolved_in_image_id=resolved_in_image_id,
                    actor=actor,
                )
            if open_ids:
                record_event(
                    conn,
                    project_id=project_id,
                    action="qa.issues_resolved",
                    subject_type="image",
                    subject_id=resolved_in_image_id,
                    details={"image_ids": superseded, "issue_ids": open_ids, "note": note},
                    actor=actor,
                )
            return open_ids


# ----------------------------------------------------------------------------
# Bouwsteen op een open verbinding
# ----------------------------------------------------------------------------


def add_label_in(
    conn: sqlite3.Connection,
    project_id: int,
    label: str,
    *,
    reviewer: str,
    qa_result_id: int | None = None,
    description: str = "",
    rule_id: str = "",
    image_id: int | None = None,
    scene_id: int | None = None,
    issue_id: int | None = None,
) -> QALabel:
    """Leg het oordeel van een mens over een uitkomst vast, binnen een lopende transactie.

    - ``confirmed`` (terecht), ``false_positive`` (onterecht) en ``accepted`` (bewust zo gelaten, altijd
      met een reden in ``description``) horen bij een uitkomst (``qa_result_id``); onterecht en bewust zo
      gelaten alleen bij een bevinding. Regel, beeld, scène en fout komen van de uitkomst; wie ze opgeeft,
      moet dezelfde opgeven.
    - ``missed`` (gemist) hoort bij geen uitkomst: de controle meldde niets. Beschrijf wat er gemist is;
      regel, beeld, scène en fout zijn optioneel.

    Alleen een mens oordeelt (``reviewer`` verplicht, nooit ``engine:``). Eén label = één nieuwe rij en een
    regel ``qa.labelled``; per uitkomst telt het laatste label.
    """
    project_id = _required_id(project_id, "Het project")
    label = _choice(label, QA_LABELS, "het oordeel")
    reviewer = _text(reviewer, "Wie oordeelt", required=True)
    if _is_engine(reviewer):
        raise ValidationError(f"Alleen een mens oordeelt over een uitkomst; de engine ({reviewer}) niet.")
    description = _text(description, "De toelichting")
    rule_id = _rule(rule_id, "De regel (rule_id)", required=False)
    qa_result_id = _optional_id(qa_result_id, "De uitkomst")
    image_id = _optional_id(image_id, "Het beeld")
    scene_id = _optional_id(scene_id, "De scène")
    issue_id = _optional_id(issue_id, "De fout")
    if label == "missed" and qa_result_id is not None:
        raise ValidationError(
            "Een gemiste fout hoort bij geen uitkomst: de controle meldde niets. Laat de uitkomst leeg en "
            "beschrijf wat er gemist is."
        )
    if label != "missed" and qa_result_id is None:
        raise ValidationError(f"Bij het oordeel '{QA_LABELS[label]}' hoort een uitkomst; alleen 'Gemist' kan zonder.")
    if label in ("missed", "accepted") and not description:
        raise ValidationError(f"Bij het oordeel '{QA_LABELS[label]}' hoort een toelichting: wat en waarom.")

    require_project(conn, project_id)
    if qa_result_id is not None:
        result = _get_result(conn, qa_result_id)
        if result.project_id != project_id:
            raise ValidationError("De uitkomst hoort bij een ander project.")
        if label in ("false_positive", "accepted") and result.outcome != "finding":
            raise ValidationError(
                f"Alleen een bevinding kan '{QA_LABELS[label]}' zijn; deze uitkomst is "
                f"'{QA_OUTCOMES[result.outcome]}'."
            )
        rule_id = _same(rule_id or None, result.rule_id, "de regel")
        image_id = _same(image_id, result.image_id, "het beeld")
        scene_id = _same(scene_id, result.scene_id, "de scène")
        issue_id = _same(issue_id, result.issue_id, "de fout")
    else:
        if image_id is not None and get_image(conn, image_id).project_id != project_id:
            raise ValidationError("Het beeld hoort bij een ander project.")
        if scene_id is not None:
            _require_in_project(conn, "scenes", scene_id, project_id, "Scène")
        if issue_id is not None:
            issue_image = _issue_image(conn, issue_id)
            if issue_image.project_id != project_id:
                raise ValidationError("De fout hoort bij een ander project.")
            if image_id is not None and image_id != issue_image.id:
                raise ValidationError("De fout gaat over een ander beeld dan het opgegeven beeld.")
            image_id = issue_image.id
    cursor = conn.execute(
        "INSERT INTO qa_labels"
        " (project_id, qa_result_id, label, rule_id, image_id, scene_id, issue_id, description, reviewer, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (project_id, qa_result_id, label, rule_id, image_id, scene_id, issue_id, description, reviewer, utc_now()),
    )
    label_id = int(cursor.lastrowid)
    record_event(
        conn,
        project_id=project_id,
        action="qa.labelled",
        subject_type="qa_label",
        subject_id=label_id,
        details={
            "label": label,
            "qa_result_id": qa_result_id,
            "rule_id": rule_id,
            "image_id": image_id,
            "issue_id": issue_id,
        },
        actor=reviewer,
    )
    row = conn.execute("SELECT * FROM qa_labels WHERE id = ?", (label_id,)).fetchone()
    return label_from_row(row)


# ----------------------------------------------------------------------------
# Vastleggen
# ----------------------------------------------------------------------------


def _record(
    conn: sqlite3.Connection, project_id: int, step_run_id: int, findings: list[QAFinding], reviewer: str
) -> RecordedQA:
    require_project(conn, project_id)
    run = conn.execute("SELECT project_id, status FROM step_runs WHERE id = ?", (step_run_id,)).fetchone()
    if run is None:
        raise NotFoundError(f"Uitvoering {step_run_id} bestaat niet.")
    if run["project_id"] != project_id:
        raise ValidationError(f"Uitvoering {step_run_id} hoort bij een ander project.")
    if run["status"] != "running":
        raise ValidationError(
            f"Uitkomsten worden alleen vastgelegd binnen een lopende uitvoering van een stap; uitvoering "
            f"{step_run_id} heeft de status {run['status']!r}."
        )
    if not findings:
        return RecordedQA(results=(), review_ids=(), issue_ids=())

    images: dict[int, ImageRecord] = {}
    for position, finding in enumerate(findings, start=1):
        _check_links(conn, project_id, finding, position, images)

    # Per beeld het oordeel van deze uitvoering, in de volgorde waarin de beelden voor het eerst voorkomen.
    per_image: dict[int, list[QAFinding]] = {}
    for finding in findings:
        if finding.image_id is not None:
            per_image.setdefault(finding.image_id, []).append(finding)
    review_of: dict[int, int] = {}  # beeld -> nieuwe beoordeling van deze aanroep
    review_for: dict[int, int] = {}  # beeld -> de beoordeling van deze uitvoering waar zijn fouten bij horen
    withheld: list[dict[str, object]] = []
    kept: list[dict[str, object]] = []  # beelden waarvan de beoordeling van deze uitvoering blijft staan
    for image_id, own in per_image.items():
        # Wat er in deze uitvoering al over dit beeld is vastgelegd (eerdere aanroepen; de uitkomsten van
        # deze aanroep staan er nog niet in) en de beoordeling die de engine daarbij gaf.
        earlier = conn.execute(
            "SELECT outcome, severity FROM qa_results WHERE step_run_id = ? AND image_id = ? ORDER BY id",
            (step_run_id, image_id),
        ).fetchall()
        run_review = _run_review(conn, project_id, step_run_id, image_id)
        if run_review is not None:
            review_for[image_id] = int(run_review["id"])
        blocking_now = _is_blocking(own)
        blocking = blocking_now or any(
            row["outcome"] == "finding" and row["severity"] in BLOCKING_QA_SEVERITIES for row in earlier
        )
        if blocking:
            if (
                run_review is not None
                and run_review["verdict"] == "rejected"
                and (not blocking_now or _latest_review_id(conn, image_id) == int(run_review["id"]))
            ):
                # Deze uitvoering keurde het beeld al af; een tweede afkeuring zegt niets nieuws. Beoordeelde
                # iemand het beeld daarna (een mens tijdens de uitvoering, of een andere uitvoering) en vindt
                # déze aanroep een blokkerende bevinding, dan keurt de engine wel opnieuw af: die bevinding
                # is nieuw, en de laatste beoordeling moet haar laten zien.
                kept.append({"image_id": image_id, "review_id": int(run_review["id"])})
                continue
            verdict = "rejected"  # een afkeuring door de engine kan altijd
        else:
            outcomes = [row["outcome"] for row in earlier] + [finding.outcome for finding in own]
            reason = _approval_problem(conn, images[image_id], outcomes)
            if reason:  # geen goedkeuring: alleen de uitkomsten (en eventuele fouten)
                withheld.append({"image_id": image_id, "reason": reason})
                continue
            if run_review is not None:
                # Deze uitvoering keurde het beeld al goed: één beoordeling per beeld per uitvoering.
                kept.append({"image_id": image_id, "review_id": int(run_review["id"])})
                continue
            verdict = "approved"
        review_of[image_id] = review_for[image_id] = insert_review(
            conn,
            image_id,
            verdict,
            scores=None,
            notes=_review_notes(step_run_id, own, earlier=len(earlier)),
            reviewer=reviewer,
        )

    new_issues: list[int] = []
    linked_issues: list[int] = []
    results: list[QAResult] = []
    now = utc_now()
    for finding in findings:
        issue_id: int | None = None
        if finding.outcome == "finding" and finding.image_id is not None:
            severity = QA_SEVERITY_TO_ISSUE[finding.severity]
            existing = _open_issue_for(conn, finding.image_id, finding.rule_id, severity)
            if existing is not None:
                issue_id = existing
                if issue_id not in new_issues and issue_id not in linked_issues:
                    linked_issues.append(issue_id)
            else:
                issue_id = insert_issue(
                    conn,
                    finding.image_id,
                    finding.category,
                    severity,
                    _issue_description(finding),
                    entity_id=finding.entity_id,
                    compared_image_id=finding.compared_image_id,
                    review_id=review_for.get(finding.image_id),
                    reported_by=reviewer,
                    detected_by="automatic",
                    check_id=finding.rule_id,
                )
                new_issues.append(issue_id)
        cursor = conn.execute(
            "INSERT INTO qa_results"
            " (project_id, step_run_id, provider_call_id, rule_id, rule_version, level, target_type, image_id,"
            "  scene_id, artifact_id, outcome, severity, basis, is_mock, certainty, expected, observed, region,"
            "  evidence, intentional_change, revision_target, reason, issue_id, reviewer, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                project_id,
                step_run_id,
                finding.provider_call_id,
                finding.rule_id,
                finding.rule_version,
                finding.level,
                finding.target_type,
                finding.image_id,
                finding.scene_id,
                finding.artifact_id,
                finding.outcome,
                finding.severity,
                finding.basis,
                int(finding.is_mock),
                finding.certainty,
                finding.expected,
                finding.observed,
                canonical_json(finding.region),
                canonical_json(finding.evidence),
                int(finding.intentional_change),
                finding.revision_target,
                finding.reason,
                issue_id,
                reviewer,
                now,
            ),
        )
        results.append(_get_result(conn, int(cursor.lastrowid)))

    outcomes = {key: sum(1 for f in findings if f.outcome == key) for key in QA_OUTCOMES}
    record_event(
        conn,
        project_id=project_id,
        action="qa.results_recorded",
        subject_type="step_run",
        subject_id=step_run_id,
        details={
            "result_ids": [result.id for result in results],
            "outcomes": outcomes,
            "blocking": sum(1 for f in findings if f.outcome == "finding" and f.severity in BLOCKING_QA_SEVERITIES),
            "image_ids": list(per_image),
            # Deze sleutel koppelt een beoordeling aan haar uitvoering (zie ``_run_review``): nooit hernoemen.
            "review_ids": list(review_of.values()),
            "approval_withheld": withheld,
            "review_kept": kept,
            "issue_ids": new_issues,
            "linked_issue_ids": linked_issues,
        },
        actor=reviewer,
    )
    return RecordedQA(results=tuple(results), review_ids=tuple(review_of.values()), issue_ids=tuple(new_issues))


def _is_blocking(findings: Sequence[QAFinding]) -> bool:
    return any(finding.outcome == "finding" and finding.severity in BLOCKING_QA_SEVERITIES for finding in findings)


def _run_review(conn: sqlite3.Connection, project_id: int, step_run_id: int, image_id: int) -> sqlite3.Row | None:
    """De laatste beoordeling die de engine in deze uitvoering voor dit beeld vastlegde (``id``, ``verdict``).

    ``reviews`` heeft geen kolom voor de uitvoering, en deze ronde voegt geen migratie toe. De koppeling
    staat in de logregel ``qa.results_recorded`` van dezelfde transactie: ``subject_id`` is de uitvoering,
    ``details.review_ids`` zijn de beoordelingen van die aanroep. Logregels worden alleen toegevoegd en
    nooit gewijzigd (migraties 0001 en 0003), dus de koppeling is betrouwbaar; zo leest ronde 1 ook uit het
    logboek wanneer een beeld is afgekeurd (``images._REJECTED_AT_SQL``). Naam en sleutel van die
    logregel veranderen daarom nooit.
    """
    return conn.execute(
        "SELECT rv.id, rv.verdict"
        " FROM events AS e, json_each(e.details, '$.review_ids') AS j"
        " JOIN reviews AS rv ON rv.id = j.value"
        " WHERE e.project_id = ? AND e.action = 'qa.results_recorded' AND e.subject_type = 'step_run'"
        "   AND e.subject_id = ? AND rv.image_id = ?"
        " ORDER BY rv.id DESC LIMIT 1",
        (project_id, step_run_id, image_id),
    ).fetchone()


def _latest_review_id(conn: sqlite3.Connection, image_id: int) -> int | None:
    """De nieuwste beoordeling van dit beeld (door wie dan ook), of ``None``."""
    row = conn.execute("SELECT MAX(id) AS id FROM reviews WHERE image_id = ?", (image_id,)).fetchone()
    return None if row["id"] is None else int(row["id"])


def _open_issue_for(conn: sqlite3.Connection, image_id: int, rule_id: str, severity: str) -> int | None:
    """De oudste open automatische fout voor dit beeld en deze regel die minstens zo zwaar is, of ``None``.

    Zo wordt dezelfde bevinding na een onderbreking geen tweede fout (ontwerp §4.3, §6.5). Een zwaardere
    bevinding wijst nooit naar een lichtere fout: dan zou de controle vóór het drukken haar als minder
    ernstig zien dan ze is. Ze krijgt een eigen fout met haar eigen ernst.
    """
    for row in conn.execute(
        "SELECT id, severity FROM issues WHERE image_id = ? AND check_id = ? AND detected_by = 'automatic'"
        " AND status = 'open' ORDER BY id",
        (image_id, rule_id),
    ):
        if ISSUE_SEVERITY_RANK.get(row["severity"], -1) >= ISSUE_SEVERITY_RANK[severity]:
            return int(row["id"])
    return None


def _check_links(
    conn: sqlite3.Connection, project_id: int, finding: QAFinding, position: int, images: dict[int, ImageRecord]
) -> None:
    """Alles waar een uitkomst naar wijst, bestaat en hoort bij dit project (de database bewaakt het ook)."""
    where = f"Uitkomst {position} ({finding.rule_id})"
    for image_id in (finding.image_id, finding.compared_image_id):
        if image_id is not None and image_id not in images:
            image = get_image(conn, image_id)
            if image.project_id != project_id:
                raise ValidationError(f"{where}: afbeelding #{image_id} hoort bij een ander project.")
            images[image_id] = image
    if finding.compared_image_id is not None and finding.compared_image_id == finding.image_id:
        raise ValidationError(f"{where}: een beeld kan niet met zichzelf worden vergeleken.")
    if finding.scene_id is not None:
        _require_in_project(conn, "scenes", finding.scene_id, project_id, f"{where}: scène")
    if finding.artifact_id is not None:
        _require_in_project(conn, "artifacts", finding.artifact_id, project_id, f"{where}: document")
    if finding.provider_call_id is not None:
        call = _require_in_project(conn, "provider_calls", finding.provider_call_id, project_id, f"{where}: aanroep")
        if call["is_mock"] and not finding.is_mock:
            raise ValidationError(
                f"{where}: aanroep {finding.provider_call_id} ging naar een nepdienst; een uitkomst die daarop berust "
                "is altijd nep (is_mock=True, basis 'simulated')."
            )
    if finding.entity_id is not None:
        _require_in_project(conn, "bible_entities", finding.entity_id, project_id, f"{where}: Story Bible-onderdeel")


def _approval_problem(conn: sqlite3.Connection, image: ImageRecord, outcomes: list[str]) -> str:
    """Leeg als de engine dit beeld mag goedkeuren; anders de reden (een sleutel van ``APPROVAL_WITHHELD``).

    ``outcomes`` zijn de uitkomsten van dit beeld in deze uitvoering (ook van eerdere aanroepen). Een
    automatische goedkeuring gaat nooit over een besluit van een mens heen, en zegt nooit meer dan de
    controles hebben laten zien.
    """
    if image.status == "rejected":
        return "image_rejected"
    if "not_executable" in outcomes:
        return "not_executable"
    # Het besluit van een mens is zijn laatste beoordeling, ook als de engine daarna nog beoordeelde: een
    # afkeuring van de engine ertussen maakt een afkeuring door een mens niet ongedaan.
    reviews = conn.execute("SELECT verdict, reviewer FROM reviews WHERE image_id = ? ORDER BY id DESC", (image.id,))
    for review in reviews:
        if not _is_engine(review["reviewer"]):
            return "" if review["verdict"] in POSITIVE_REVIEW_VERDICTS else "human_review"
    return ""


def _review_notes(step_run_id: int, findings: list[QAFinding], *, earlier: int = 0) -> str:
    """De toelichting bij een beoordeling van de engine, met het bewijslabel (ontwerp §0.3)."""
    weakest = min((f.basis for f in findings), key=_BASIS_STRENGTH.__getitem__)
    is_mock = any(f.is_mock for f in findings)
    label = EVIDENCE_LABELS[evidence_label(is_mock, weakest)]
    found = [f for f in findings if f.outcome == "finding"]
    blocking = [f for f in found if f.severity in BLOCKING_QA_SEVERITIES]
    not_executable = sum(1 for f in findings if f.outcome == "not_executable")
    text = (
        f"Automatische controle (uitvoering #{step_run_id}): {len(findings)} controle(s), {len(found)} bevinding(en), "
        f"waarvan {len(blocking)} blokkerend; {not_executable} niet uit te voeren. "
        f"Bewijslabel: {label}{' (met een nepdienst)' if is_mock else ''}."
    )
    if found:
        named = sorted({f"{f.rule_id} ({QA_SEVERITIES[f.severity]})" for f in found})
        text += " Bevindingen: " + ", ".join(named) + "."
    if earlier:
        text += f" Eerder in deze uitvoering: {earlier} controle(s) van dit beeld."
    return text


def _issue_description(finding: QAFinding) -> str:
    parts = [finding.observed]
    if finding.expected:
        parts.append(f"Verwacht: {finding.expected}")
    if finding.reason:
        parts.append(f"Reden: {finding.reason}")
    text = " ".join(part.rstrip(".") + "." for part in parts if part)
    return f"[{finding.rule_id}] {text}" if text else f"[{finding.rule_id}] Bevinding van de automatische controle."


# ----------------------------------------------------------------------------
# Rijen
# ----------------------------------------------------------------------------


def result_from_row(row: sqlite3.Row) -> QAResult:
    return QAResult(
        id=row["id"],
        project_id=row["project_id"],
        step_run_id=row["step_run_id"],
        provider_call_id=row["provider_call_id"],
        rule_id=row["rule_id"],
        rule_version=row["rule_version"],
        level=row["level"],
        target_type=row["target_type"],
        image_id=row["image_id"],
        scene_id=row["scene_id"],
        artifact_id=row["artifact_id"],
        outcome=row["outcome"],
        severity=row["severity"],
        basis=row["basis"],
        is_mock=bool(row["is_mock"]),
        certainty=row["certainty"],
        expected=row["expected"],
        observed=row["observed"],
        region=json.loads(row["region"]),
        evidence=json.loads(row["evidence"]),
        intentional_change=bool(row["intentional_change"]),
        revision_target=row["revision_target"],
        reason=row["reason"],
        issue_id=row["issue_id"],
        reviewer=row["reviewer"],
        created_at=row["created_at"],
    )


def label_from_row(row: sqlite3.Row) -> QALabel:
    return QALabel(
        id=row["id"],
        project_id=row["project_id"],
        qa_result_id=row["qa_result_id"],
        label=row["label"],
        rule_id=row["rule_id"],
        image_id=row["image_id"],
        scene_id=row["scene_id"],
        issue_id=row["issue_id"],
        description=row["description"],
        reviewer=row["reviewer"],
        created_at=row["created_at"],
    )


def _get_result(conn: sqlite3.Connection, result_id: int) -> QAResult:
    row = conn.execute("SELECT * FROM qa_results WHERE id = ?", (result_id,)).fetchone()
    return result_from_row(require_row(row, f"Uitkomst {result_id}"))


def _issue_image(conn: sqlite3.Connection, issue_id: int) -> ImageRecord:
    row = conn.execute("SELECT image_id FROM issues WHERE id = ?", (issue_id,)).fetchone()
    if row is None:
        raise ValidationError(f"Fout {issue_id} bestaat niet.")
    return get_image(conn, int(row["image_id"]))


def _require_in_project(
    conn: sqlite3.Connection, table: str, row_id: int, project_id: int, what: str
) -> sqlite3.Row:
    """De rij, als die bestaat en bij dit project hoort. ``table`` is een vaste naam uit deze module."""
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()  # noqa: S608
    if row is None:
        raise ValidationError(f"{what} {row_id} bestaat niet.")
    if row["project_id"] != project_id:
        raise ValidationError(f"{what} {row_id} hoort bij een ander project.")
    return row


# ----------------------------------------------------------------------------
# Controle van de invoer (zonder database)
# ----------------------------------------------------------------------------


@contextmanager
def _database_refusals() -> Iterator[None]:
    """Een weigering van de database (CHECK of trigger) als nette ``ValidationError``.

    De controles van deze module vangen wat de database weigert al eerder af, met een eigen melding.
    Weigert de database toch, dan is de transactie al teruggedraaid: er is niets opgeslagen.
    """
    try:
        yield
    except sqlite3.IntegrityError as exc:
        raise ValidationError(f"De database weigert dit: {exc}. Er is niets opgeslagen.") from exc


def _clean_finding(finding: Any, position: int) -> QAFinding:
    """Een uitkomst gecontroleerd en schoon, of een ``ValidationError`` die zegt welke uitkomst en wat."""
    if not isinstance(finding, QAFinding):
        raise ValidationError(f"Uitkomst {position} is geen QAFinding.")
    rule_id = _rule(finding.rule_id, f"Uitkomst {position}: de regel (rule_id)", required=True)
    where = f"Uitkomst {position} ({rule_id})"
    rule_version = _rule(finding.rule_version, f"{where}: de versie van de regel", required=True)
    _choice(finding.level, QA_LEVELS, f"{where}: het niveau")
    _choice(finding.target_type, QA_TARGET_TYPES, f"{where}: het soort doel")
    _choice(finding.outcome, QA_OUTCOMES, f"{where}: de uitkomst")
    if not isinstance(finding.basis, str) or finding.basis not in QA_RESULT_BASES:
        raise ValidationError(
            f"{where}: een uitkomst berust op een vaste regel, een oordeel van een model of een simulatie "
            f"(niet {finding.basis!r}). Het oordeel van een mens is een label."
        )
    is_mock = require_bool(finding.is_mock, f"{where}: is_mock")
    if finding.basis == "simulated" and not is_mock:
        raise ValidationError(f"{where}: een gesimuleerde uitkomst komt altijd van een nepdienst (is_mock=True).")
    if finding.basis == "model_judgement" and is_mock:
        raise ValidationError(f"{where}: een oordeel van een nepdienst is gesimuleerd, geen oordeel van een model.")
    if finding.outcome == "finding":
        _choice(finding.severity, QA_SEVERITIES, f"{where}: de ernst")
    elif finding.severity != "":
        raise ValidationError(f"{where}: alleen een bevinding heeft een ernst.")
    if finding.certainty != "":
        _choice(finding.certainty, QA_CERTAINTIES, f"{where}: de zekerheid")
    reason = _text(finding.reason, f"{where}: de reden")
    if finding.outcome == "not_executable" and not reason:
        raise ValidationError(f"{where}: bij 'niet uit te voeren' hoort de reden.")
    image_id = _optional_id(finding.image_id, f"{where}: het beeld")
    entity_id = _optional_id(finding.entity_id, f"{where}: het Story Bible-onderdeel")
    compared_image_id = _optional_id(finding.compared_image_id, f"{where}: het vergelijkingsbeeld")
    category = finding.category
    if category != "":
        _choice(category, ISSUE_CATEGORIES, f"{where}: de categorie")
    gives_issue = finding.outcome == "finding" and image_id is not None
    if gives_issue and not category:
        raise ValidationError(f"{where}: een bevinding bij een beeld wordt een fout en heeft een categorie nodig.")
    if (entity_id is not None or compared_image_id is not None) and not gives_issue:
        raise ValidationError(
            f"{where}: het onderdeel en het vergelijkingsbeeld worden bij de fout bewaard, en alleen een bevinding "
            "bij een beeld wordt een fout. Zet een vergelijking anders in evidence (compared_image_ids)."
        )
    return replace(
        finding,
        rule_id=rule_id,
        rule_version=rule_version,
        is_mock=is_mock,
        image_id=image_id,
        scene_id=_optional_id(finding.scene_id, f"{where}: de scène"),
        artifact_id=_optional_id(finding.artifact_id, f"{where}: het document"),
        provider_call_id=_optional_id(finding.provider_call_id, f"{where}: de aanroep"),
        expected=_text(finding.expected, f"{where}: wat er verwacht werd"),
        observed=_text(finding.observed, f"{where}: wat er gezien is"),
        region=_region(finding.region, where),
        evidence=_json_object(finding.evidence, f"{where}: het bewijs (evidence)"),
        intentional_change=require_bool(finding.intentional_change, f"{where}: intentional_change"),
        revision_target=_text(finding.revision_target, f"{where}: het herzieningsdoel"),
        reason=reason,
        entity_id=entity_id,
        compared_image_id=compared_image_id,
    )


def _choice(value: Any, choices: dict[str, str], what: str) -> str:
    """Zoals ``taxonomy.require_choice``, maar ook iets wat geen tekst is (een lijst, ``None``) is een nette fout."""
    if not isinstance(value, str):
        raise ValidationError(f"Ongeldige waarde voor {what}: {value!r}.")
    return require_choice(value, choices, what)


def _storable(text: str) -> bool:
    """Kan deze tekst precies zo worden opgeslagen? Nee bij een NUL-teken of een half teken (los surrogaat)."""
    if "\x00" in text:
        return False
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _text(value: Any, what: str, *, required: bool = False) -> str:
    """Vrije tekst: ``None`` is leeg, anders alleen tekst; zonder witruimte aan begin en eind."""
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValidationError(f"{what} moet tekst zijn.")
    text = clean_text(value)
    if not _storable(text):
        raise ValidationError(f"{what} bevat een teken dat niet kan worden opgeslagen. Er is niets opgeslagen.")
    if required and not text:
        raise ValidationError(f"{what} mag niet leeg zijn.")
    return text


def _rule(value: Any, what: str, *, required: bool) -> str:
    """Een regelnummer of regelversie: precies zoals bedoeld (geen spaties aan begin of eind)."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise ValidationError(f"{what} moet tekst zijn.")
    if required and not value.strip():
        raise ValidationError(f"{what} mag niet leeg zijn.")
    if value != value.strip() or any(ord(char) < 32 for char in value) or not _storable(value):
        raise ValidationError(f"{what} mag geen spaties aan begin of eind, regeleinden of andere stuurtekens bevatten.")
    if len(value) > MAX_RULE_LENGTH:
        raise ValidationError(f"{what} mag hooguit {MAX_RULE_LENGTH} tekens lang zijn.")
    return value


def _is_engine(name: str) -> bool:
    # De database vergelijkt met LIKE 'engine:%': zonder onderscheid tussen hoofd- en kleine letters.
    return name.lower().startswith(ENGINE_ACTOR_PREFIX)


def _engine_actor(value: Any) -> str:
    """De beoordelaar van een automatische controle is altijd de engine (ontwerp O-10)."""
    name = _text(value, "De beoordelaar (de engine)", required=True)
    if not _is_engine(name):
        raise ValidationError(
            f"Uitkomsten van controles legt de engine vast, met een naam die met '{ENGINE_ACTOR_PREFIX}' begint "
            f"(niet {name!r}). Een mens geeft een label of een beoordeling."
        )
    return name


def _required_id(value: Any, what: str) -> int:
    """Een nummer (id): een geheel getal, geen ``True``/``False`` en geen tekst. Een getal dat SQLite niet
    kan bewaren, bestaat nergens (``NotFoundError``, in plaats van een ruwe ``OverflowError``)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{what} moet een nummer (id) zijn.")
    if not -_MAX_ID - 1 <= value <= _MAX_ID:
        raise NotFoundError(f"{what} met nummer {value} bestaat niet.")
    return value


def _optional_id(value: Any, what: str) -> int | None:
    return None if value is None else _required_id(value, what)


def _same(given: Any, actual: Any, what: str) -> Any:
    """Wat een label over een uitkomst zegt, moet kloppen met de uitkomst zelf."""
    if given is not None and given != actual:
        raise ValidationError(f"Het label noemt een andere waarde voor {what} dan de uitkomst zelf.")
    return actual


def _region(value: Any, where: str) -> dict:
    """``{}`` of ``{"x", "y", "w", "h"}`` in procenten van het beeld (ontwerp §2.2)."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValidationError(f"{where}: het gebied (region) moet {{}} zijn of x, y, w en h in procenten hebben.")
    if not value:
        return {}
    if set(value) != {"x", "y", "w", "h"}:
        raise ValidationError(f"{where}: het gebied (region) heeft precies x, y, w en h (in procenten van het beeld).")
    for key, number in value.items():
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number):
            raise ValidationError(f"{where}: {key} van het gebied moet een getal zijn.")
        if not 0 <= number <= 100:
            raise ValidationError(f"{where}: {key} van het gebied moet tussen 0 en 100 (procent) liggen.")
    if value["x"] + value["w"] > 100 + 1e-6 or value["y"] + value["h"] > 100 + 1e-6:
        raise ValidationError(f"{where}: het gebied valt buiten het beeld (x + w en y + h zijn hooguit 100).")
    return dict(value)


def _json_object(value: Any, what: str) -> dict:
    """Een JSON-object dat precies zo wordt bewaard en teruggelezen (geen tuple, geen getal als sleutel, geen NaN)."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValidationError(f"{what} moet een object zijn (namen met waarden).")
    try:
        same = json.loads(canonical_json(value)) == value
        canonical_json(value).encode("utf-8")
    except (TypeError, ValueError, RecursionError):  # een UnicodeEncodeError is ook een ValueError
        same = False
    if not same:
        raise ValidationError(
            f"{what} bevat iets wat geen gewone JSON is (bijvoorbeeld een tuple, een getal als naam, NaN of een "
            "teken dat niet kan worden opgeslagen)."
        )
    return value
