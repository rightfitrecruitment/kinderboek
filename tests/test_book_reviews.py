"""Tests voor de beoordeling van het boek door een mens (``backend.books.record_review`` en verder; ontwerp §4.4).

Een beoordeling gaat over precies één versie van het boek (de vingerafdruk, ``plan.fingerprint``) en kan alleen
als er van die versie een review-PDF is. Een geldige goedkeuring is de NIEUWSTE beoordeling, en die keurt
precies deze versie goed. De productie (``job_id``) maakt hier een testhelper met SQL (``schema_rows``): de
productieservice zelf bouwt pakket C1 in dezelfde ronde.
"""

from __future__ import annotations

import sqlite3

import pytest
import schema_rows
from engine_helpers import GATE_FINGERPRINT, TEST_REVIEWER, core_export, make_book

from kinderboek.core import Backend, NotFoundError, Project, ValidationError
from kinderboek.core.books import record_review_in
from kinderboek.core.models import BookReview, FeedbackItem

OTHER = "cd" * 32  # een tweede (fictieve) versie van het boek
CHANGES = [{"target_type": "general", "target_id": None, "comment": "Meer kleur op de kaft."}]


@pytest.fixture
def reviewable(backend: Backend, project: Project) -> Project:
    """Een boek met twee review-PDF's (door de kern, zonder engine): van versie GATE_FINGERPRINT en van OTHER."""
    make_book(backend, project, ["spread"])
    core_export(backend, project.id, kind="review", fingerprint=GATE_FINGERPRINT)
    core_export(backend, project.id, kind="review", fingerprint=OTHER)
    return project


def production(backend: Backend, project_id: int) -> int:
    """Een productie van dit project, rechtstreeks in de database (zie de kop van dit bestand)."""
    with backend.db.write() as conn:
        submission = schema_rows.submission(conn, project_id)
        return schema_rows.job(conn, project_id, submission)


def test_valid_approval_only_latest_exact(backend: Backend, reviewable: Project) -> None:
    """Alleen de nieuwste beoordeling telt, en alleen voor precies de versie die zij goedkeurt."""
    books = backend.books
    assert (books.latest_review(reviewable.id), books.valid_approval(reviewable.id, GATE_FINGERPRINT)) == (None, None)

    first = books.record_review(reviewable.id, "approved", GATE_FINGERPRINT, TEST_REVIEWER)
    assert books.valid_approval(reviewable.id, GATE_FINGERPRINT) == first
    assert books.valid_approval(reviewable.id, OTHER) is None  # een andere versie

    # Iemand vraagt daarna om wijzigingen: de oudere goedkeuring telt niet meer.
    second = books.record_review(reviewable.id, "changes_requested", GATE_FINGERPRINT, TEST_REVIEWER, CHANGES)
    assert books.latest_review(reviewable.id) == second
    assert books.valid_approval(reviewable.id, GATE_FINGERPRINT) is None

    # Een goedkeuring van een andere versie: die geldt, de eerste versie niet.
    third = books.record_review(reviewable.id, "approved", OTHER, TEST_REVIEWER)
    assert books.valid_approval(reviewable.id, OTHER) == third
    assert books.valid_approval(reviewable.id, GATE_FINGERPRINT) is None
    assert books.list_reviews(reviewable.id) == [third, second, first]  # nieuwste eerst
    assert [event.action for event in backend.projects.events(reviewable.id)[:3]] == ["book.reviewed"] * 3
    event = backend.projects.events(reviewable.id)[0]
    assert (event.subject_type, event.subject_id, event.details["decision"]) == ("book_review", third.id, "approved")
    assert event.actor == TEST_REVIEWER


def test_record_review_job_id(backend: Backend, reviewable: Project) -> None:
    """N1: een beoordeling kan bij een productie van hetzelfde project horen (``job_id``)."""
    job_id = production(backend, reviewable.id)
    review = backend.books.record_review(reviewable.id, "approved", GATE_FINGERPRINT, TEST_REVIEWER, job_id=job_id)
    assert review.job_id == job_id
    assert backend.books.list_reviews(reviewable.id)[0].job_id == job_id
    assert backend.projects.events(reviewable.id)[0].details["job_id"] == job_id
    assert backend.books.record_review(reviewable.id, "approved", OTHER, TEST_REVIEWER).job_id is None

    other = backend.projects.create("Ander boek (fictief)")
    foreign = production(backend, other.id)
    count = len(backend.books.list_reviews(reviewable.id))
    with pytest.raises(ValidationError, match="hoort bij een ander project"):
        backend.books.record_review(reviewable.id, "approved", OTHER, TEST_REVIEWER, job_id=foreign)
    with pytest.raises(NotFoundError, match="Productie 999999 bestaat niet"):
        backend.books.record_review(reviewable.id, "approved", OTHER, TEST_REVIEWER, job_id=999_999)
    with pytest.raises(NotFoundError, match="bestaat niet"):
        backend.books.record_review(reviewable.id, "approved", OTHER, TEST_REVIEWER, job_id=2**70)
    for wrong in ("3", 1.0, True):
        with pytest.raises(ValidationError, match="productie"):
            backend.books.record_review(reviewable.id, "approved", OTHER, TEST_REVIEWER, job_id=wrong)
    assert len(backend.books.list_reviews(reviewable.id)) == count


def test_feedback_shape(backend: Backend, reviewable: Project) -> None:
    """Elke opmerking zegt waarover (soort en eventueel nummer) en wat; terug komen ``FeedbackItem``'s."""
    review = backend.books.record_review(
        reviewable.id,
        "changes_requested",
        GATE_FINGERPRINT,
        TEST_REVIEWER,
        [
            FeedbackItem("scene", 1, "  De vos is te klein.  "),
            {"target_type": "cover", "target_id": None, "comment": "De titel mag groter."},
            {"target_type": "text", "comment": "Een tikfout op pagina 3."},
        ],
        note="Tweede ronde.",
    )
    assert isinstance(review, BookReview)
    assert review.feedback == (
        FeedbackItem("scene", 1, "De vos is te klein."),
        FeedbackItem("cover", None, "De titel mag groter."),
        FeedbackItem("text", None, "Een tikfout op pagina 3."),
    )
    assert (review.note, review.reviewer, review.decision) == ("Tweede ronde.", TEST_REVIEWER, "changes_requested")
    assert backend.books.list_reviews(reviewable.id) == [review]  # zo staat het ook in de database

    refused = [
        ([], "minstens één opmerking"),
        ("De vos is te klein.", "moeten een lijst zijn"),
        ([{"target_type": "beeldje", "comment": "x"}], "zeg waarover die gaat"),
        ([{"target_type": "scene", "target_id": 0, "comment": "x"}], "1 of hoger"),
        ([{"target_type": "scene", "target_id": "2", "comment": "x"}], "een nummer"),
        ([{"target_type": "scene", "target_id": True, "comment": "x"}], "een nummer"),
        ([{"target_type": "general", "comment": "   "}], "is leeg"),
        ([{"target_type": "general", "comment": "x", "ernst": "hoog"}], "onbekende gegevens"),
        (["een losse zin"], "geen opmerking"),
        ([{"target_type": "general", "comment": "half \ud800 teken"}], "niet kan worden opgeslagen"),
        ([{"target_type": "general", "comment": "x" * 4001}], "hooguit 4000 tekens"),
        ([{"target_type": "general", "comment": "x"}] * 201, "hooguit 200 opmerkingen"),
    ]
    for feedback, words in refused:
        with pytest.raises(ValidationError, match=words):
            backend.books.record_review(reviewable.id, "changes_requested", GATE_FINGERPRINT, TEST_REVIEWER, feedback)
    assert backend.books.list_reviews(reviewable.id) == [review]


def test_review_rules_give_dutch_messages_and_record_nothing(backend: Backend, reviewable: Project) -> None:
    """Een mens beoordeelt, met naam, een bestaand besluit, over een versie waarvan een review-PDF bestaat."""
    books = backend.books
    cases = [
        (("approved", GATE_FINGERPRINT, "engine:boek"), ValidationError, "doet een mens"),
        (("approved", GATE_FINGERPRINT, "   "), ValidationError, "naam"),
        (("goed", GATE_FINGERPRINT, TEST_REVIEWER), ValidationError, "Kies een besluit"),
        (("approved", "abc", TEST_REVIEWER), ValidationError, "vingerafdruk"),
        (("approved", "ef" * 32, TEST_REVIEWER), ValidationError, "Maak eerst de review-PDF"),
    ]
    for (decision, fingerprint, reviewer), error, words in cases:
        with pytest.raises(error, match=words):
            books.record_review(reviewable.id, decision, fingerprint, reviewer)
    with pytest.raises(NotFoundError):
        books.record_review(987_654, "approved", GATE_FINGERPRINT, TEST_REVIEWER)
    with pytest.raises(ValidationError, match="notitie"):
        books.record_review(reviewable.id, "approved", GATE_FINGERPRINT, TEST_REVIEWER, note="half \ud800")
    assert books.list_reviews(reviewable.id) == []
    assert all(event.action != "book.reviewed" for event in backend.projects.events(reviewable.id))


def test_a_note_that_is_not_text_is_refused_not_emptied(backend: Backend, reviewable: Project) -> None:
    """Bevinding F4 (controle van L2): een getal met duizenden cijfers als notitie werd stilletjes een lege notitie.

    Niets wordt stilletjes vervangen: een notitie is tekst (of leeg), net als de notitie van een export.
    """
    books = backend.books
    for note in (10**5000, 5, ["tekst"]):
        with pytest.raises(ValidationError, match="De notitie is geen tekst. Er is niets vastgelegd."):
            books.record_review(reviewable.id, "approved", GATE_FINGERPRINT, TEST_REVIEWER, note=note)
    assert books.list_reviews(reviewable.id) == []
    assert all(event.action != "book.reviewed" for event in backend.projects.events(reviewable.id))
    # Geen notitie (None of leeg) en gewone tekst blijven gewoon kunnen.
    assert books.record_review(reviewable.id, "approved", GATE_FINGERPRINT, TEST_REVIEWER, note=None).note == ""
    review = books.record_review(reviewable.id, "approved", GATE_FINGERPRINT, TEST_REVIEWER, note="  Mooi boek.  ")
    assert review.note == "Mooi boek."


def test_review_is_not_under_the_lock_of_a_completed_project(backend: Backend, reviewable: Project) -> None:
    """Ook een afgerond boek kan worden beoordeeld (net als beeldbeoordelingen, migratie 0004 en 0006 deel 9)."""
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(reviewable.id, status=status)
    assert backend.books.record_review(reviewable.id, "approved", GATE_FINGERPRINT, TEST_REVIEWER).decision == "approved"


def test_record_review_in_same_transaction(backend: Backend, reviewable: Project) -> None:
    """N10: ``record_review_in`` schrijft binnen de transactie van de aanroeper, zonder eigen transactie.

    Gaat er daarna in dezelfde transactie iets mis, dan staat er niets: geen beoordeling en geen regel in het
    logboek. Gaat alles goed, dan staan beide er, samen met wat de aanroeper zelf schreef.
    """
    job_id = production(backend, reviewable.id)

    with pytest.raises(sqlite3.IntegrityError), backend.db.write() as conn:
        review = record_review_in(conn, reviewable.id, "approved", GATE_FINGERPRINT, TEST_REVIEWER, job_id=job_id)
        # binnen de transactie al te zien ...
        assert conn.execute("SELECT COUNT(*) FROM book_reviews").fetchone()[0] == 1
        assert review.job_id == job_id
        # ... en dan weigert de database iets anders in dezelfde transactie (een beoordeling is onveranderlijk).
        conn.execute("UPDATE book_reviews SET decision = 'changes_requested' WHERE id = ?", (review.id,))
    assert backend.books.list_reviews(reviewable.id) == []
    assert all(event.action != "book.reviewed" for event in backend.projects.events(reviewable.id))

    with backend.db.write() as conn:
        review = record_review_in(conn, reviewable.id, "approved", GATE_FINGERPRINT, TEST_REVIEWER, job_id=job_id)
        conn.execute("UPDATE production_jobs SET updated_at = updated_at WHERE id = ?", (job_id,))
    assert backend.books.list_reviews(reviewable.id) == [review]
    assert backend.projects.events(reviewable.id)[0].action == "book.reviewed"
    # De methode van de service is precies deze functie in een eigen transactie: dezelfde regels.
    with pytest.raises(ValidationError, match="doet een mens"), backend.db.write() as conn:
        record_review_in(conn, reviewable.id, "approved", GATE_FINGERPRINT, "engine:boek")
