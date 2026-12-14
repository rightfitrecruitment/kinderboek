"""Menselijke beoordelingen en geconstateerde fouten.

Twee soorten gegevens, met elk een eigen rol:

- Een **beoordeling** (review) is het oordeel van één persoon over één beeld op één moment:
  een eindoordeel, optionele scores per kwaliteitscategorie en een toelichting.
  Beoordelingen worden nooit aangepast; een nieuw inzicht is een nieuwe beoordeling.
- Een **fout** (issue) is één concrete afwijking in één beeld: "de sjaal is blauw in plaats
  van rood". De bevinding zelf ligt vast; alleen de afhandeling (open, opgelost, …) verandert.

Fouten gebruiken dezelfde categorieën als de latere automatische vergelijkende analyse.
Het veld ``detected_by`` onthoudt wie de fout vond (nu altijd een mens). Daarmee kunnen we
straks uitrekenen welke fouten de automatische controle heeft gemist.
"""

from __future__ import annotations

import sqlite3

from ._shared import clean_text, record_event, require_project, require_row, to_json
from .db import Database, utc_now
from .errors import ValidationError
from .images import get_image
from .models import Issue, Review, issue_from_row, review_from_row
from .taxonomy import (
    ISSUE_CATEGORIES,
    ISSUE_DETECTORS,
    ISSUE_SEVERITIES,
    ISSUE_STATUSES,
    QC_CATEGORIES,
    REVIEW_VERDICTS,
    SCORE_MAX,
    SCORE_MIN,
    require_choice,
)


class ReviewService:
    def __init__(self, db: Database) -> None:
        self._db = db

    # ------------------------------------------------------------ beoordelingen

    def add_review(
        self,
        image_id: int,
        verdict: str,
        *,
        scores: dict | None = None,
        notes: str = "",
        reviewer: str = "",
    ) -> Review:
        """Leg een beoordeling vast. ``scores`` is ``{categorie: 1..5}``; categorieën mogen ontbreken."""
        require_choice(verdict, REVIEW_VERDICTS, "het oordeel")
        clean_scores = _clean_scores(scores)
        with self._db.write() as conn:
            image = get_image(conn, image_id)
            cursor = conn.execute(
                "INSERT INTO reviews (image_id, verdict, scores, notes, reviewer, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (image_id, verdict, to_json(clean_scores), clean_text(notes), clean_text(reviewer), utc_now()),
            )
            review_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=image.project_id,
                action="review.added",
                subject_type="review",
                subject_id=review_id,
                details={"image_id": image_id, "verdict": verdict},
                actor=reviewer,
            )
            return _get_review(conn, review_id)

    def list_reviews(self, image_id: int) -> list[Review]:
        """De beoordelingen van één beeld, de nieuwste eerst."""
        with self._db.read() as conn:
            rows = conn.execute("SELECT * FROM reviews WHERE image_id = ? ORDER BY id DESC", (image_id,))
            return [review_from_row(row) for row in rows]

    def latest_reviews(self, project_id: int) -> dict[int, Review]:
        """Per beeld de meest recente beoordeling: ``{image_id: Review}``."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT r.* FROM reviews AS r JOIN images AS i ON i.id = r.image_id"
                " WHERE i.project_id = ?"
                "   AND r.id = (SELECT MAX(id) FROM reviews WHERE image_id = r.image_id)",
                (project_id,),
            )
            return {row["image_id"]: review_from_row(row) for row in rows}

    def project_reviews(self, project_id: int) -> list[Review]:
        """Alle beoordelingen van een project, de nieuwste eerst."""
        with self._db.read() as conn:
            return list_project_reviews(conn, project_id)

    # ------------------------------------------------------------------- fouten

    def add_issue(
        self,
        image_id: int,
        category: str,
        severity: str,
        description: str,
        *,
        entity_id: int | None = None,
        compared_image_id: int | None = None,
        review_id: int | None = None,
        reported_by: str = "",
        detected_by: str = "human",
    ) -> Issue:
        """Leg een geconstateerde fout vast.

        ``entity_id``          welk personage/locatie/object wijkt af (optioneel);
        ``compared_image_id``  ten opzichte van welk ander beeld (optioneel), bijvoorbeeld het
                               referentiebeeld of de illustratie van een eerdere scène.
        """
        require_choice(category, ISSUE_CATEGORIES, "de categorie")
        require_choice(severity, ISSUE_SEVERITIES, "de ernst")
        require_choice(detected_by, ISSUE_DETECTORS, "de vinder")
        description = clean_text(description)
        if not description:
            raise ValidationError("Beschrijf wat er afwijkt.")
        now = utc_now()
        with self._db.write() as conn:
            image = get_image(conn, image_id)
            _check_issue_links(conn, image.project_id, image_id, entity_id, compared_image_id, review_id)
            cursor = conn.execute(
                "INSERT INTO issues"
                " (image_id, review_id, category, severity, description, entity_id, compared_image_id,"
                "  detected_by, reported_by, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    image_id,
                    review_id,
                    category,
                    severity,
                    description,
                    entity_id,
                    compared_image_id,
                    detected_by,
                    clean_text(reported_by),
                    now,
                    now,
                ),
            )
            issue_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=image.project_id,
                action="issue.added",
                subject_type="issue",
                subject_id=issue_id,
                details={"image_id": image_id, "category": category, "severity": severity},
                actor=reported_by,
            )
            return _get_issue(conn, issue_id)

    def set_issue_status(
        self,
        issue_id: int,
        status: str,
        *,
        resolution_note: str = "",
        resolved_in_image_id: int | None = None,
        actor: str = "",
    ) -> Issue:
        """Werk de afhandeling van een fout bij.

        ``resolved_in_image_id`` verwijst naar het beeld waarin de fout niet meer voorkomt.
        Zo ligt vast wáármee een verbetering is aangetoond.
        """
        require_choice(status, ISSUE_STATUSES, "de status")
        with self._db.write() as conn:
            issue = _get_issue(conn, issue_id)
            image = get_image(conn, issue.image_id)
            if resolved_in_image_id is not None:
                fixed = get_image(conn, resolved_in_image_id)
                if fixed.project_id != image.project_id:
                    raise ValidationError("Het beeld waarin de fout is opgelost hoort bij een ander project.")
                if status != "resolved":
                    raise ValidationError("Een 'opgelost in'-beeld kan alleen bij de status 'opgelost'.")
            note = clean_text(resolution_note)
            unchanged = (
                issue.status == status
                and issue.resolution_note == note
                and issue.resolved_in_image_id == resolved_in_image_id
            )
            if unchanged:
                return issue
            conn.execute(
                "UPDATE issues SET status = ?, resolution_note = ?, resolved_in_image_id = ?, updated_at = ?"
                " WHERE id = ?",
                (status, note, resolved_in_image_id, utc_now(), issue_id),
            )
            record_event(
                conn,
                project_id=image.project_id,
                action="issue.status_changed",
                subject_type="issue",
                subject_id=issue_id,
                details={
                    "old": issue.status,
                    "new": status,
                    "resolution_note": note,
                    "resolved_in_image_id": resolved_in_image_id,
                },
                actor=actor,
            )
            return _get_issue(conn, issue_id)

    def get_issue(self, issue_id: int) -> Issue:
        with self._db.read() as conn:
            return _get_issue(conn, issue_id)

    def list_issues(
        self,
        project_id: int,
        *,
        image_id: int | None = None,
        status: str | None = None,
        category: str | None = None,
        entity_id: int | None = None,
    ) -> list[Issue]:
        """De fouten van een project, de nieuwste eerst. Filters zijn optioneel."""
        with self._db.read() as conn:
            require_project(conn, project_id)
            return list_issues(
                conn, project_id, image_id=image_id, status=status, category=category, entity_id=entity_id
            )

    def open_issue_counts(self, project_id: int) -> dict[int, int]:
        """Per beeld het aantal open fouten: ``{image_id: aantal}``."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT s.image_id, COUNT(*) FROM issues AS s JOIN images AS i ON i.id = s.image_id"
                " WHERE i.project_id = ? AND s.status = 'open' GROUP BY s.image_id",
                (project_id,),
            )
            return {int(row[0]): int(row[1]) for row in rows}


# ----------------------------------------------------------------------------
# Interne bouwstenen (werken op een bestaande verbinding/transactie)
# ----------------------------------------------------------------------------


def list_project_reviews(conn: sqlite3.Connection, project_id: int) -> list[Review]:
    rows = conn.execute(
        "SELECT r.* FROM reviews AS r JOIN images AS i ON i.id = r.image_id"
        " WHERE i.project_id = ? ORDER BY r.id DESC",
        (project_id,),
    )
    return [review_from_row(row) for row in rows]


def list_issues(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    image_id: int | None = None,
    status: str | None = None,
    category: str | None = None,
    entity_id: int | None = None,
) -> list[Issue]:
    query = "SELECT s.* FROM issues AS s JOIN images AS i ON i.id = s.image_id WHERE i.project_id = ?"
    params: list[object] = [project_id]
    if image_id is not None:
        query += " AND s.image_id = ?"
        params.append(image_id)
    if status is not None:
        query += " AND s.status = ?"
        params.append(require_choice(status, ISSUE_STATUSES, "de status"))
    if category is not None:
        query += " AND s.category = ?"
        params.append(require_choice(category, ISSUE_CATEGORIES, "de categorie"))
    if entity_id is not None:
        query += " AND s.entity_id = ?"
        params.append(entity_id)
    query += " ORDER BY s.id DESC"
    return [issue_from_row(row) for row in conn.execute(query, params)]


def _get_review(conn: sqlite3.Connection, review_id: int) -> Review:
    row = conn.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
    return review_from_row(require_row(row, f"Beoordeling {review_id}"))


def _get_issue(conn: sqlite3.Connection, issue_id: int) -> Issue:
    row = conn.execute("SELECT * FROM issues WHERE id = ?", (issue_id,)).fetchone()
    return issue_from_row(require_row(row, f"Fout {issue_id}"))


def _clean_scores(scores: dict | None) -> dict[str, int]:
    clean: dict[str, int] = {}
    for category, value in (scores or {}).items():
        if value is None:
            continue  # niet beoordeeld / niet van toepassing
        require_choice(category, QC_CATEGORIES, "de scorecategorie")
        if isinstance(value, bool) or not isinstance(value, int) or not SCORE_MIN <= value <= SCORE_MAX:
            raise ValidationError(
                f"De score voor '{QC_CATEGORIES[category]}' moet een geheel getal van {SCORE_MIN} t/m {SCORE_MAX} zijn."
            )
        clean[category] = value
    return clean


def _check_issue_links(
    conn: sqlite3.Connection,
    project_id: int,
    image_id: int,
    entity_id: int | None,
    compared_image_id: int | None,
    review_id: int | None,
) -> None:
    if entity_id is not None:
        row = conn.execute("SELECT project_id FROM bible_entities WHERE id = ?", (entity_id,)).fetchone()
        if row is None:
            raise ValidationError(f"Story Bible-onderdeel {entity_id} bestaat niet.")
        if row["project_id"] != project_id:
            raise ValidationError("Het gekozen Story Bible-onderdeel hoort bij een ander project.")
    if compared_image_id is not None:
        if compared_image_id == image_id:
            raise ValidationError("Een beeld kan niet met zichzelf worden vergeleken.")
        if get_image(conn, compared_image_id).project_id != project_id:
            raise ValidationError("Het vergelijkingsbeeld hoort bij een ander project.")
    if review_id is not None:
        row = conn.execute("SELECT image_id FROM reviews WHERE id = ?", (review_id,)).fetchone()
        if row is None:
            raise ValidationError(f"Beoordeling {review_id} bestaat niet.")
        if row["image_id"] != image_id:
            raise ValidationError("De beoordeling hoort bij een ander beeld.")
