"""Menselijke beoordelingen en geconstateerde fouten.

Twee soorten gegevens, met elk een eigen rol:

- Een **beoordeling** (review) is het oordeel van één persoon over één beeld op één moment:
  een eindoordeel, optionele scores per kwaliteitscategorie en een toelichting.
  Beoordelingen worden nooit aangepast; een nieuw inzicht is een nieuwe beoordeling.
- Een **fout** (issue) is één concrete afwijking in één beeld: "de sjaal is blauw in plaats
  van rood". De bevinding zelf ligt vast; alleen de afhandeling (open, opgelost, …) verandert.

Fouten gebruiken dezelfde categorieën als de latere automatische vergelijkende analyse.
Het veld ``detected_by`` onthoudt wie de fout vond: een mens, of een automatische controle
(``check_id`` zegt dan welke). Daarmee kunnen we uitrekenen welke fouten de automatische controle
heeft gemist.

Drie bouwstenen werken op een open verbinding, zonder eigen transactie: ``insert_review``,
``insert_issue`` en ``set_issue_status_in``. ``ReviewService`` gebruikt ze zelf; ``core/qa.py`` en
het vastleggen van besluiten combineren ze met ander werk in één transactie. Ze doen dezelfde
controles en schrijven dezelfde logregels als de methoden. Dat is belangrijk: de database laat een
afgekeurd beeld pas terugkomen na een logregel ``review.added`` (onderwerp ``review``) met een
goedkeuring die nieuwer is dan het afkeuren (migratie 0004).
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
        # Eerst de invoer (zonder transactie), zoals altijd; de bouwsteen controleert het nog eens.
        require_choice(verdict, REVIEW_VERDICTS, "het oordeel")
        _clean_scores(scores)
        with self._db.write() as conn:
            review_id = insert_review(conn, image_id, verdict, scores=scores, notes=notes, reviewer=reviewer)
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
        check_id: str = "",
    ) -> Issue:
        """Leg een geconstateerde fout vast.

        ``entity_id``          welk personage/locatie/object wijkt af (optioneel);
        ``compared_image_id``  ten opzichte van welk ander beeld (optioneel), bijvoorbeeld het
                               referentiebeeld of de illustratie van een eerdere scène;
        ``check_id``           welke automatische controle de fout vond (alleen bij ``detected_by``
                               ``"automatic"``; ligt daarna vast).
        """
        # Eerst de invoer (zonder transactie), zoals altijd; de bouwsteen controleert het nog eens.
        _check_issue_input(category, severity, description, detected_by, check_id)
        with self._db.write() as conn:
            issue_id = insert_issue(
                conn,
                image_id,
                category,
                severity,
                description,
                entity_id=entity_id,
                compared_image_id=compared_image_id,
                review_id=review_id,
                reported_by=reported_by,
                detected_by=detected_by,
                check_id=check_id,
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
            return set_issue_status_in(
                conn,
                issue_id,
                status,
                resolution_note=resolution_note,
                resolved_in_image_id=resolved_in_image_id,
                actor=actor,
            )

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
# Bouwstenen op een open verbinding (binnen de transactie van de aanroeper)
# ----------------------------------------------------------------------------


def insert_review(
    conn: sqlite3.Connection,
    image_id: int,
    verdict: str,
    *,
    scores: dict | None,
    notes: str,
    reviewer: str,
) -> int:
    """Leg een beoordeling vast binnen een lopende transactie; geeft het id van de beoordeling.

    Dezelfde controles en dezelfde logregel als ``ReviewService.add_review``: ``review.added`` met
    onderwerp ``review``. Daarop leunt de regel dat een afgekeurd beeld pas terugkomt na een nieuwere
    goedkeuring (migratie 0004, ``images._review_problem``).
    """
    require_choice(verdict, REVIEW_VERDICTS, "het oordeel")
    clean_scores = _clean_scores(scores)
    image = get_image(conn, image_id)
    cursor = conn.execute(
        "INSERT INTO reviews (image_id, verdict, scores, notes, reviewer, created_at) VALUES (?, ?, ?, ?, ?, ?)",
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
    return review_id


def insert_issue(
    conn: sqlite3.Connection,
    image_id: int,
    category: str,
    severity: str,
    description: str,
    *,
    entity_id: int | None,
    compared_image_id: int | None,
    review_id: int | None,
    reported_by: str,
    detected_by: str,
    check_id: str,
) -> int:
    """Leg een geconstateerde fout vast binnen een lopende transactie; geeft het id van de fout.

    Dezelfde controles en dezelfde logregel (``issue.added``) als ``ReviewService.add_issue``.
    ``check_id`` (welke controle de fout vond) hoort alleen bij een automatische vinder en ligt daarna
    vast (migratie 0006).
    """
    description, check_id = _check_issue_input(category, severity, description, detected_by, check_id)
    image = get_image(conn, image_id)
    _check_issue_links(conn, image.project_id, image_id, entity_id, compared_image_id, review_id)
    now = utc_now()
    values: dict[str, object] = {
        "image_id": image_id,
        "review_id": review_id,
        "category": category,
        "severity": severity,
        "description": description,
        "entity_id": entity_id,
        "compared_image_id": compared_image_id,
        "detected_by": detected_by,
        "reported_by": clean_text(reported_by),
        "created_at": now,
        "updated_at": now,
    }
    if check_id:
        # Alleen noemen als er iets in staat: leeg is de standaardwaarde van de kolom (migratie 0006). Zo
        # schrijft een fout van een mens precies dezelfde SQL als vóór deze ronde.
        values["check_id"] = check_id
    cursor = conn.execute(
        f"INSERT INTO issues ({', '.join(values)}) VALUES ({', '.join('?' for _ in values)})",  # vaste namen
        tuple(values.values()),
    )
    issue_id = int(cursor.lastrowid)
    details: dict[str, object] = {"image_id": image_id, "category": category, "severity": severity}
    if check_id:
        details["check_id"] = check_id
    record_event(
        conn,
        project_id=image.project_id,
        action="issue.added",
        subject_type="issue",
        subject_id=issue_id,
        details=details,
        actor=reported_by,
    )
    return issue_id


def set_issue_status_in(
    conn: sqlite3.Connection,
    issue_id: int,
    status: str,
    *,
    resolution_note: str = "",
    resolved_in_image_id: int | None = None,
    actor: str = "",
) -> Issue:
    """Werk de afhandeling van een fout bij binnen een lopende transactie (zie ``set_issue_status``).

    Verandert er niets (zelfde status, toelichting en 'opgelost in'), dan komt er geen logregel en
    blijft ook ``updated_at`` staan.
    """
    require_choice(status, ISSUE_STATUSES, "de status")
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
        issue.status == status and issue.resolution_note == note and issue.resolved_in_image_id == resolved_in_image_id
    )
    if unchanged:
        return issue
    conn.execute(
        "UPDATE issues SET status = ?, resolution_note = ?, resolved_in_image_id = ?, updated_at = ? WHERE id = ?",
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


def _check_issue_input(
    category: str, severity: str, description: str, detected_by: str, check_id: str
) -> tuple[str, str]:
    """De invoer van een nieuwe fout, zonder database. Geeft ``(beschrijving, check_id)`` schoon terug."""
    require_choice(category, ISSUE_CATEGORIES, "de categorie")
    require_choice(severity, ISSUE_SEVERITIES, "de ernst")
    require_choice(detected_by, ISSUE_DETECTORS, "de vinder")
    description = clean_text(description)
    if not description:
        raise ValidationError("Beschrijf wat er afwijkt.")
    if check_id is not None and not isinstance(check_id, str):
        # Nieuw veld dat daarna vastligt: geen omzetting van iets anders naar tekst (zoals "['VQA']").
        raise ValidationError("De controle die de fout vond (check_id) moet als tekst worden opgegeven.")
    check_id = clean_text(check_id)
    if check_id and detected_by != "automatic":
        # check_id zegt welke automatische controle de fout vond; bij een mens zou het iets beweren dat niet zo is.
        raise ValidationError(
            "Alleen een fout die een automatische controle vond, noemt die controle (check_id). "
            "Een fout die een mens vond, heeft geen check_id."
        )
    return description, check_id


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
