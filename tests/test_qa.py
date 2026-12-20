"""Tests voor uitkomsten van controles en labels (core/qa.py) en de bouwstenen van core/reviews.py
(ontwerp §4.3, §5.6, O-10, A7, A16).

De uitvoeringen van stappen komen uit ``schema_rows`` (gewone SQL, zonder logregels): de services voor
producties bestaan in deze ronde in een ander pakket. Alle beelden zijn proefbeelden in één kleur.
"""

from __future__ import annotations

import dataclasses
import sqlite3
from dataclasses import dataclass

import pytest
import schema_rows as rows
from helpers import png_bytes

from kinderboek.core import Backend, NotFoundError, Project, ValidationError
from kinderboek.core import qa as qa_module
from kinderboek.core.books import review_findings
from kinderboek.core.models import Event, event_from_row
from kinderboek.core.qa import (
    APPROVAL_WITHHELD,
    BLOCKING_QA_SEVERITIES,
    ISSUE_SEVERITY_RANK,
    QAFinding,
    QALabel,
    QAResult,
    QAService,
    RecordedQA,
    add_label_in,
)
from kinderboek.core.reviews import insert_issue, insert_review, set_issue_status_in
from kinderboek.core.taxonomy import ISSUE_SEVERITIES

ENGINE = rows.RUNNER  # "engine:test-runner"
HUMAN = "Tester"  # een fictieve medewerker


@dataclass(frozen=True)
class World:
    project_id: int
    scene_id: int
    mila_id: int
    first: int
    second: int
    third: int
    chain: rows.Chain


def make_world(backend: Backend, project: Project) -> World:
    mila = backend.bible.create_entity(project.id, "character", "Mila")
    scene = backend.scenes.create(project.id, "Mila vindt de ster", entity_ids=[mila.id])
    first, second, third = (
        backend.images.import_generated(
            project.id, png_bytes(color), scene_id=scene.id, generator="mock:mock-painter-1"
        ).id
        for color in ("red", "green", "blue")
    )
    with backend.db.write() as conn:
        chain = rows.running_chain(conn, project.id)
    return World(project.id, scene.id, mila.id, first, second, third, chain)


@pytest.fixture
def world(backend: Backend, project: Project) -> World:
    return make_world(backend, project)


@pytest.fixture
def qa(backend: Backend) -> QAService:
    return QAService(backend.db)


def finding(rule_id: str = "VQA-HANDS", outcome: str = "finding", **changes: object) -> QAFinding:
    """Een uitkomst van een (gesimuleerde) controle; standaard een afkeurende bevinding."""
    values: dict = {"rule_version": "1", "level": "individual", "target_type": "image", "basis": "simulated",
                    "is_mock": True}
    if outcome == "finding":
        values.update(severity="reject", category="artifact", observed="Zes vingers aan de linkerhand")
    if outcome == "not_executable":
        values.update(reason="Het beeld kon niet worden gemeten")
    values.update(changes)
    return QAFinding(rule_id=rule_id, outcome=outcome, **values)


def deterministic(rule_id: str, outcome: str = "pass", **changes: object) -> QAFinding:
    return finding(rule_id, outcome, basis="deterministic", is_mock=False, **changes)


def all_events(backend: Backend, action: str | None = None) -> list[Event]:
    with backend.db.read() as conn:
        found = [event_from_row(row) for row in conn.execute("SELECT * FROM events ORDER BY id")]
    return [event for event in found if action is None or event.action == action]


def counts(backend: Backend) -> dict[str, int]:
    """Hoeveel rijen er zijn: om te zien dat een weigering niets achterlaat."""
    with backend.db.read() as conn:
        return {
            table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in ("qa_results", "qa_labels", "reviews", "issues", "events")
        }


def check_id_of(backend: Backend, issue_id: int) -> str:
    # Issue.check_id komt in deze ronde van een ander pakket (L2); de kolom bestaat al (S0).
    with backend.db.read() as conn:
        return conn.execute("SELECT check_id FROM issues WHERE id = ?", (issue_id,)).fetchone()[0]


def sha256_of(backend: Backend, image_id: int) -> str:
    return backend.images.get(image_id).sha256


def next_run(backend: Backend, chain: rows.Chain, run_id: int) -> int:
    """Een nieuwe uitvoering van dezelfde stap, na een onderbroken vorige (zoals na een stroomstoring)."""
    with backend.db.write() as conn:
        rows.advance(conn, "step_runs", run_id, "interrupted")
        return rows.run(conn, chain.step_id)


def gate(backend: Backend, project_id: int, image_id: int) -> list[tuple[str, str]]:
    """Wat de controle vóór het drukken van ronde 1 (``books.review_findings``) over dit beeld zegt."""
    state = backend.books.review_state(project_id, [image_id])[image_id]
    return [(severity, code) for severity, code, _ in review_findings(state)]


class _Rollback(Exception):
    """Om een transactie van een test bewust terug te draaien."""


# ----------------------------------------------------------------------------
# Acceptatietests (pakketkaart C2)
# ----------------------------------------------------------------------------


def test_review_per_image_and_issues(backend: Backend, qa: QAService, world: World) -> None:
    findings = [
        finding("VQA-HANDS", image_id=world.first, region={"x": 10, "y": 20, "w": 30, "h": 15}, certainty="high",
                expected="Vijf vingers", evidence={"answer": "nep", "image_index": 0}),
        deterministic("VQA-CONTRAST", "finding", image_id=world.first, severity="signal", category="style",
                      observed="Te veel contrast in het tekstvak"),
        deterministic("VQA-TEXTZONE", image_id=world.first),
        deterministic("VQA-TEXTZONE", image_id=world.second),
        finding("VQA-FACE", image_id=world.third, severity="critical", category="character",
                basis="model_judgement", is_mock=False, entity_id=world.mila_id, compared_image_id=world.first,
                observed="Ander gezicht dan de referentie"),
        deterministic("BOOK-PAGES", "not_executable", level="integral", target_type="book", reason="Nog geen opmaak"),
    ]
    recorded = qa.record_results(world.project_id, world.chain.run_id, findings, reviewer=ENGINE)

    assert isinstance(recorded, RecordedQA)
    assert [r.rule_id for r in recorded.results] == [f.rule_id for f in findings]  # de volgorde van de invoer
    assert all(isinstance(r, QAResult) and r.step_run_id == world.chain.run_id for r in recorded.results)
    hands = recorded.results[0]
    assert (hands.region, hands.evidence, hands.certainty) == (
        {"x": 10, "y": 20, "w": 30, "h": 15}, {"answer": "nep", "image_index": 0}, "high"
    )
    assert (hands.basis, hands.is_mock, hands.reviewer, hands.severity) == ("simulated", True, ENGINE, "reject")
    assert qa.results(world.project_id) == list(recorded.results)
    assert qa.get_result(hands.id) == hands

    # Eén beoordeling per beeld: afgekeurd bij een blokkerende bevinding, anders goedgekeurd.
    assert len(recorded.review_ids) == 3
    images = (world.first, world.second, world.third)
    first, second, third = (backend.reviews.list_reviews(image)[0] for image in images)
    assert [r.id for r in (first, second, third)] == list(recorded.review_ids)
    assert (first.verdict, second.verdict, third.verdict) == ("rejected", "approved", "rejected")
    assert {r.reviewer for r in (first, second, third)} == {ENGINE}
    assert {tuple(r.scores) for r in (first, second, third)} == {()}  # geen scores, geen totaal
    # De toelichting noemt het bewijslabel van de zwakste basis (ontwerp §0.3) en de nepdienst.
    assert "Gesimuleerd (met een nepdienst)" in first.notes
    assert "Aantoonbaar werkend" in second.notes and "nepdienst" not in second.notes
    assert "Productkwaliteit onbewezen" in third.notes

    # Per bevinding bij een beeld een automatische fout, met de regel als check_id.
    assert len(recorded.issue_ids) == 3
    issues = [backend.reviews.get_issue(issue_id) for issue_id in recorded.issue_ids]
    assert [(i.image_id, i.category, i.severity, i.review_id) for i in issues] == [
        (world.first, "artifact", "medium", first.id),
        (world.first, "style", "low", first.id),
        (world.third, "character", "high", third.id),
    ]
    assert {(i.detected_by, i.reported_by, i.status) for i in issues} == {("automatic", ENGINE, "open")}
    assert [check_id_of(backend, i.id) for i in issues] == ["VQA-HANDS", "VQA-CONTRAST", "VQA-FACE"]
    assert (issues[2].entity_id, issues[2].compared_image_id) == (world.mila_id, world.first)
    assert "Zes vingers" in issues[0].description
    assert [r.issue_id for r in recorded.results] == [issues[0].id, issues[1].id, None, None, issues[2].id, None]

    # Logboek: de bestaande regels (die de trigger van A7 leest) en één samenvatting.
    assert [(e.subject_type, e.subject_id) for e in all_events(backend, "review.added")] == [
        ("review", review_id) for review_id in recorded.review_ids
    ]
    assert [e.details["check_id"] for e in all_events(backend, "issue.added")] == [
        "VQA-HANDS", "VQA-CONTRAST", "VQA-FACE"
    ]
    (summary,) = all_events(backend, "qa.results_recorded")
    assert (summary.project_id, summary.subject_type, summary.subject_id, summary.actor) == (
        world.project_id, "step_run", world.chain.run_id, ENGINE
    )
    assert summary.details == {
        "result_ids": [r.id for r in recorded.results],
        "outcomes": {"pass": 2, "finding": 3, "not_executable": 1},
        "blocking": 2,
        "image_ids": [world.first, world.second, world.third],
        "review_ids": list(recorded.review_ids),
        "approval_withheld": [],
        "review_kept": [],
        "issue_ids": list(recorded.issue_ids),
        "linked_issue_ids": [],
    }
    assert backend.reviews.latest_reviews(world.project_id)[world.first].verdict == "rejected"
    assert backend.check_integrity() == []


def test_findings_without_image_only_qa_results(backend: Backend, qa: QAService, world: World) -> None:
    with backend.db.write() as conn:
        manuscript = rows.artifact(conn, world.project_id, "manuscript")
        call = rows.call(conn, world.chain.run_id)
    before = counts(backend)
    findings = [
        deterministic("length", "finding", level="integral", target_type="manuscript", artifact_id=manuscript,
                      severity="critical", category="", observed="Tekst is te lang voor 24 pagina's"),
        finding("H2", level="integral", target_type="manuscript", artifact_id=manuscript, provider_call_id=call,
                severity="signal", category="", observed="Spanningsboog zakt in het midden"),
        deterministic("SCENE-CAST", "finding", target_type="scene", scene_id=world.scene_id, severity="reject",
                      category=""),
        deterministic("BOOK-PAGES", level="integral", target_type="book"),
    ]
    recorded = qa.record_results(world.project_id, world.chain.run_id, findings, reviewer=ENGINE)

    assert (recorded.review_ids, recorded.issue_ids) == ((), ())
    assert [(r.artifact_id, r.scene_id, r.image_id, r.issue_id) for r in recorded.results] == [
        (manuscript, None, None, None),
        (manuscript, None, None, None),
        (None, world.scene_id, None, None),
        (None, None, None, None),
    ]
    assert recorded.results[1].provider_call_id == call
    after = counts(backend)
    assert after == {**before, "qa_results": before["qa_results"] + 4, "events": before["events"] + 1}
    (summary,) = all_events(backend, "qa.results_recorded")
    assert summary.details["blocking"] == 2
    assert summary.details["review_ids"] == [] and summary.details["issue_ids"] == []


def test_no_automatic_approval_of_rejected_image(backend: Backend, qa: QAService, world: World) -> None:
    backend.images.set_status(world.first, "rejected", actor=HUMAN)
    run = world.chain.run_id

    only_passes = qa.record_results(world.project_id, run, [deterministic("VQA-TEXTZONE", image_id=world.first)],
                                    reviewer=ENGINE)
    assert only_passes.review_ids == ()
    assert len(only_passes.results) == 1
    assert backend.reviews.list_reviews(world.first) == []
    summary = all_events(backend, "qa.results_recorded")[-1]
    assert summary.details["approval_withheld"] == [{"image_id": world.first, "reason": "image_rejected"}]
    with pytest.raises(ValidationError):
        backend.images.set_status(world.first, "selected", actor=HUMAN)  # A7: nog steeds afgekeurd

    # Een signaal (niet blokkerend) geeft wel een fout, maar ook geen goedkeuring.
    signal = qa.record_results(
        world.project_id, run, [finding("VQA-CONTRAST", image_id=world.first, severity="signal", category="style")],
        reviewer=ENGINE,
    )
    assert signal.review_ids == () and len(signal.issue_ids) == 1
    assert backend.reviews.get_issue(signal.issue_ids[0]).review_id is None
    # Een blokkerende bevinding mag wel: een afkeuring haalt niets terug.
    blocking = qa.record_results(world.project_id, run, [finding("VQA-HANDS", image_id=world.first)], reviewer=ENGINE)
    assert [r.verdict for r in backend.reviews.list_reviews(world.first)] == ["rejected"]
    assert backend.reviews.get_issue(blocking.issue_ids[0]).review_id == blocking.review_ids[0]
    with pytest.raises(ValidationError):
        backend.images.set_status(world.first, "selected", actor=HUMAN)

    # Een mens beslist: na zijn goedkeuring mag het beeld terug.
    backend.reviews.add_review(world.first, "approved", reviewer=HUMAN)
    assert backend.images.set_status(world.first, "selected", actor=HUMAN).status == "selected"


def test_record_results_links_open_issue(backend: Backend, qa: QAService, world: World) -> None:
    first_run = qa.record_results(world.project_id, world.chain.run_id, [finding("VQA-HANDS", image_id=world.first)],
                                  reviewer=ENGINE)
    (issue_a,) = first_run.issue_ids

    # De stap wordt onderbroken en controleert opnieuw: geen tweede fout, de uitkomst wijst naar de open fout.
    run2 = next_run(backend, world.chain, world.chain.run_id)
    again = qa.record_results(
        world.project_id,
        run2,
        [
            finding("VQA-HANDS", image_id=world.first),
            finding("VQA-HANDS", image_id=world.first, observed="Ook rechts zes vingers"),
            finding("VQA-HANDS", image_id=world.second),  # ander beeld: eigen fout
            finding("VQA-FEET", image_id=world.first, category="character"),  # andere regel: eigen fout
        ],
        reviewer=ENGINE,
    )
    assert again.results[0].issue_id == again.results[1].issue_id == issue_a
    assert len(again.issue_ids) == 2
    assert issue_a not in again.issue_ids
    assert again.results[2].issue_id == again.issue_ids[0] and again.results[3].issue_id == again.issue_ids[1]
    assert len(again.review_ids) == 2  # elke vastlegging geeft per beeld een eigen beoordeling
    summary = all_events(backend, "qa.results_recorded")[-1]
    assert summary.details["linked_issue_ids"] == [issue_a]
    assert summary.details["issue_ids"] == list(again.issue_ids)
    hands_on_first = [i for i in backend.reviews.list_issues(world.project_id) if i.image_id == world.first
                      and check_id_of(backend, i.id) == "VQA-HANDS"]
    assert [i.id for i in hands_on_first] == [issue_a]

    # Een fout van een mens telt niet mee; een afgehandelde fout ook niet: dan komt er een nieuwe.
    backend.reviews.add_issue(world.first, "artifact", "medium", "Handen lijken vreemd", reported_by=HUMAN)
    backend.reviews.set_issue_status(issue_a, "resolved", resolution_note="Opgelost in de retouche", actor=HUMAN)
    later = qa.record_results(world.project_id, run2, [finding("VQA-HANDS", image_id=world.first)], reviewer=ENGINE)
    (issue_b,) = later.issue_ids
    assert issue_b != issue_a
    assert later.results[0].issue_id == issue_b
    assert check_id_of(backend, issue_b) == "VQA-HANDS"


def test_labels_and_regression_examples(backend: Backend, qa: QAService, world: World) -> None:
    recorded = qa.record_results(
        world.project_id,
        world.chain.run_id,
        [
            finding("VQA-HANDS", image_id=world.first, region={"x": 10, "y": 10, "w": 20, "h": 20}),
            deterministic("VQA-HANDS", image_id=world.second),
            finding("VQA-TEXT", image_id=world.second, severity="signal", category="other"),
            deterministic("VQA-TEXT", image_id=world.third),
            deterministic("BOOK-PAGES", level="integral", target_type="book"),
        ],
        reviewer=ENGINE,
    )
    r_hands, r_hands_pass, r_text, r_text_pass, r_book = recorded.results

    confirmed = qa.add_label(world.project_id, "confirmed", reviewer=HUMAN, qa_result_id=r_hands.id)
    assert isinstance(confirmed, QALabel)
    # Regel, beeld en fout komen van de uitkomst zelf.
    assert (confirmed.rule_id, confirmed.image_id, confirmed.issue_id) == ("VQA-HANDS", world.first, r_hands.issue_id)
    true_negative = qa.add_label(world.project_id, "confirmed", reviewer=HUMAN, qa_result_id=r_hands_pass.id)
    wrong = qa.add_label(world.project_id, "false_positive", reviewer=HUMAN, qa_result_id=r_text.id,
                         description="Het tekstvak is rustig genoeg")
    accepted = qa.add_label(world.project_id, "accepted", reviewer=HUMAN, qa_result_id=r_text.id,
                            description="Bewust zo: de ster steekt in het tekstvak")
    missed = qa.add_label(world.project_id, "missed", reviewer=HUMAN, rule_id="VQA-HANDS", image_id=world.third,
                          description="De duim ontbreekt")
    loose = qa.add_label(world.project_id, "missed", reviewer=HUMAN, description="Iets anders gemist, zonder regel")
    book = qa.add_label(world.project_id, "confirmed", reviewer=HUMAN, qa_result_id=r_book.id)
    assert missed.qa_result_id is None and loose.rule_id == ""

    # Per uitkomst telt het laatste label; gemiste fouten tellen bij hun regel.
    stats = qa.label_stats()
    zero = {"confirmed": 0, "false_positive": 0, "missed": 0, "accepted": 0, "unlabelled": 0}
    assert stats == {
        "": {**zero, "missed": 1},
        "BOOK-PAGES": {**zero, "confirmed": 1},
        "VQA-HANDS": {**zero, "confirmed": 2, "missed": 1},
        "VQA-TEXT": {**zero, "accepted": 1, "unlabelled": 1},
    }
    assert qa.label_stats(rule_id="VQA-TEXT") == {"VQA-TEXT": stats["VQA-TEXT"]}

    expected = [
        {"rule_id": "VQA-HANDS", "label": "confirmed", "image_sha256": sha256_of(backend, world.first),
         "region": {"x": 10, "y": 10, "w": 20, "h": 20}, "outcome": "finding", "qa_result_id": r_hands.id},
        {"rule_id": "VQA-HANDS", "label": "confirmed", "image_sha256": sha256_of(backend, world.second),
         "region": {}, "outcome": "pass", "qa_result_id": r_hands_pass.id},
        {"rule_id": "VQA-TEXT", "label": "accepted", "image_sha256": sha256_of(backend, world.second),
         "region": {}, "outcome": "finding", "qa_result_id": r_text.id},
        {"rule_id": "VQA-HANDS", "label": "missed", "image_sha256": sha256_of(backend, world.third),
         "region": {}, "outcome": "", "qa_result_id": None},
    ]
    assert qa.regression_examples() == expected
    assert qa.regression_examples(rule_id="VQA-HANDS") == [expected[0], expected[1], expected[3]]
    assert qa.regression_examples(rule_id="NIETS") == []

    ids = [label.id for label in (confirmed, true_negative, wrong, accepted, missed, loose, book)]
    assert [label.id for label in qa.labels(world.project_id)] == ids
    assert [label.id for label in qa.labels()] == ids
    assert [label.id for label in qa.labels(world.project_id, rule_id="VQA-TEXT")] == [wrong.id, accepted.id]
    assert [label.id for label in qa.labels(world.project_id, image_id=world.third)] == [missed.id]
    labelled = all_events(backend, "qa.labelled")
    assert [(e.subject_type, e.subject_id, e.actor) for e in labelled] == [("qa_label", i, HUMAN) for i in ids]
    assert labelled[0].details["qa_result_id"] == r_hands.id
    assert r_text_pass.id not in {label.qa_result_id for label in qa.labels()}


def test_resolve_superseded_issues_idempotent(backend: Backend, qa: QAService, world: World) -> None:
    recorded = qa.record_results(
        world.project_id,
        world.chain.run_id,
        [
            finding("VQA-HANDS", image_id=world.first),
            finding("VQA-CONTRAST", image_id=world.first, severity="signal", category="style"),
            finding("VQA-HANDS", image_id=world.second),
            finding("VQA-HANDS", image_id=world.third),  # het gekozen beeld zelf: die fout blijft open
        ],
        reviewer=ENGINE,
    )
    failed_attempts = sorted(recorded.issue_ids[:3])
    own_issue = recorded.issue_ids[3]
    human = backend.reviews.add_issue(world.first, "clothing", "high", "Sjaal heeft de verkeerde kleur",
                                      reported_by=HUMAN)
    handled = backend.reviews.add_issue(world.second, "artifact", "low", "Vlekje", reported_by=ENGINE,
                                        detected_by="automatic", check_id="VQA-SPOT")
    backend.reviews.set_issue_status(handled.id, "wont_fix", resolution_note="Valt niet op", actor=HUMAN)

    closed = qa.resolve_superseded_issues(world.project_id, image_ids=[world.second, world.first],
                                          resolved_in_image_id=world.third, note="Poging 3 gekozen", actor=ENGINE)
    assert closed == failed_attempts
    for issue_id in closed:
        issue = backend.reviews.get_issue(issue_id)
        assert (issue.status, issue.resolved_in_image_id, issue.resolution_note) == (
            "resolved", world.third, "Poging 3 gekozen"
        )
    assert backend.reviews.get_issue(human.id).status == "open"  # een mens sluit zijn eigen fout
    assert backend.reviews.get_issue(own_issue).status == "open"
    assert backend.reviews.get_issue(handled.id).status == "wont_fix"
    changes = all_events(backend, "issue.status_changed")[-3:]
    assert [(e.subject_id, e.actor, e.details["new"]) for e in changes] == [(i, ENGINE, "resolved") for i in closed]
    (summary,) = all_events(backend, "qa.issues_resolved")
    assert (summary.project_id, summary.subject_type, summary.subject_id) == (world.project_id, "image", world.third)
    assert summary.details == {"image_ids": sorted([world.first, world.second]), "issue_ids": closed,
                               "note": "Poging 3 gekozen"}

    before = counts(backend)
    again = qa.resolve_superseded_issues(world.project_id, image_ids=[world.first, world.second],
                                         resolved_in_image_id=world.third, note="Poging 3 gekozen", actor=ENGINE)
    assert again == []
    assert counts(backend) == before  # geen logregel bij een herhaling
    assert qa.resolve_superseded_issues(world.project_id, image_ids=[], resolved_in_image_id=world.third,
                                        note="", actor=ENGINE) == []
    assert counts(backend) == before


def test_insert_review_writes_review_added_event(backend: Backend, world: World) -> None:
    backend.images.set_status(world.first, "rejected", actor=HUMAN)
    with pytest.raises(ValidationError):
        backend.images.set_status(world.first, "selected", actor=HUMAN)

    with backend.db.write() as conn:  # de bouwsteen draait in de transactie van de aanroeper
        review_id = insert_review(conn, world.first, "approved", scores=None, notes="Opnieuw bekeken", reviewer=HUMAN)
    event = all_events(backend, "review.added")[-1]
    assert (event.project_id, event.subject_type, event.subject_id, event.actor) == (
        world.project_id, "review", review_id, HUMAN
    )
    assert event.details == {"image_id": world.first, "verdict": "approved"}
    # De trigger van 0004 leest die logregel: nu mag het afgekeurde beeld terug.
    assert backend.images.set_status(world.first, "selected", actor=HUMAN).status == "selected"

    # Dezelfde controles als add_review, en alles gaat terug met de transactie van de aanroeper.
    with pytest.raises(ValidationError), backend.db.write() as conn:
        insert_review(conn, world.second, "misschien", scores=None, notes="", reviewer=HUMAN)
    with pytest.raises(ValidationError), backend.db.write() as conn:
        insert_review(conn, world.second, "approved", scores={"style": 9}, notes="", reviewer=HUMAN)
    with pytest.raises(NotFoundError), backend.db.write() as conn:
        insert_review(conn, 987_654, "approved", scores=None, notes="", reviewer=HUMAN)
    with pytest.raises(_Rollback), backend.db.write() as conn:
        insert_review(conn, world.second, "rejected", scores={"style": 2}, notes="", reviewer=HUMAN)
        raise _Rollback
    assert backend.reviews.list_reviews(world.second) == []
    assert len(all_events(backend, "review.added")) == 1

    # De andere twee bouwstenen werken net zo.
    with backend.db.write() as conn:
        issue_id = insert_issue(conn, world.second, "artifact", "high", "Zes vingers", entity_id=world.mila_id,
                                compared_image_id=None, review_id=None, reported_by=ENGINE, detected_by="automatic",
                                check_id="VQA-HANDS")
        changed = set_issue_status_in(conn, issue_id, "wont_fix", resolution_note="Valt niet op", actor=HUMAN)
    assert changed.status == "wont_fix"
    assert check_id_of(backend, issue_id) == "VQA-HANDS"
    assert [e.action for e in all_events(backend)[-2:]] == ["issue.added", "issue.status_changed"]
    with pytest.raises(_Rollback), backend.db.write() as conn:
        insert_issue(conn, world.second, "artifact", "low", "Vlek", entity_id=None, compared_image_id=None,
                     review_id=None, reported_by=ENGINE, detected_by="automatic", check_id="VQA-SPOT")
        raise _Rollback
    assert [i.id for i in backend.reviews.list_issues(world.project_id)] == [issue_id]


def test_add_issue_check_id(backend: Backend, world: World) -> None:
    automatic = backend.reviews.add_issue(world.first, "artifact", "high", "Zes vingers", reported_by=ENGINE,
                                          detected_by="automatic", check_id="VQA-HANDS")
    assert automatic.detected_by == "automatic"
    assert check_id_of(backend, automatic.id) == "VQA-HANDS"
    assert all_events(backend, "issue.added")[-1].details == {
        "image_id": world.first, "category": "artifact", "severity": "high", "check_id": "VQA-HANDS"
    }
    # Een fout van een mens: geen check_id, en dezelfde logregel als altijd (zonder check_id).
    human = backend.reviews.add_issue(world.first, "clothing", "low", "Sjaal is te kort", reported_by=HUMAN)
    assert (human.detected_by, check_id_of(backend, human.id)) == ("human", "")
    assert all_events(backend, "issue.added")[-1].details == {
        "image_id": world.first, "category": "clothing", "severity": "low"
    }
    # Een automatische fout zonder check_id blijft mogelijk (zoals vóór deze ronde).
    unnamed = backend.reviews.add_issue(world.first, "other", "low", "Iets", detected_by="automatic")
    assert check_id_of(backend, unnamed.id) == ""

    before = counts(backend)
    with pytest.raises(ValidationError, match="check_id"):
        backend.reviews.add_issue(world.first, "artifact", "low", "Vlek", check_id="VQA-SPOT")
    with pytest.raises(ValidationError):
        backend.reviews.add_issue(world.first, "artifact", "low", "Vlek", detected_by="robot")
    with pytest.raises(ValidationError):
        backend.reviews.add_issue(world.first, "artifact", "low", "   ", detected_by="automatic", check_id="VQA-SPOT")
    with pytest.raises(ValidationError, match="check_id"):
        backend.reviews.add_issue(world.first, "artifact", "low", "Vlek", detected_by="automatic",
                                  check_id=["VQA-SPOT"])  # type: ignore[arg-type]
    assert counts(backend) == before
    # De bevinding ligt vast: ook de check_id verandert niet meer (de database weigert het).
    with pytest.raises(sqlite3.IntegrityError), backend.db.write() as conn:
        conn.execute("UPDATE issues SET check_id = 'VQA-OTHER' WHERE id = ?", (automatic.id,))
    assert check_id_of(backend, automatic.id) == "VQA-HANDS"


def test_no_total_score_api(backend: Backend, qa: QAService, world: World) -> None:
    public = [name for name in dir(QAService) if not name.startswith("_")]
    assert public and not [name for name in public if "score" in name.lower() or "total" in name.lower()]
    assert not [name for name in vars(qa_module) if "score" in name.lower() and not name.startswith("_")]
    for cls in (QAFinding, QAResult, QALabel, RecordedQA):
        assert not [f.name for f in dataclasses.fields(cls) if "score" in f.name]
    with backend.db.read() as conn:
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(qa_results)")]
    assert columns and not [c for c in columns if "score" in c]
    recorded = qa.record_results(
        world.project_id, world.chain.run_id,
        [finding("VQA-HANDS", image_id=world.first), deterministic("VQA-TEXTZONE", image_id=world.second)],
        reviewer=ENGINE,
    )
    assert {tuple(backend.reviews.list_reviews(i)[0].scores) for i in (world.first, world.second)} == {()}
    assert len(recorded.review_ids) == 2
    assert frozenset({"critical", "reject"}) == BLOCKING_QA_SEVERITIES  # blokkerend = ernst, niet een som


# ----------------------------------------------------------------------------
# Meer regels en foute invoer
# ----------------------------------------------------------------------------


def test_engine_approval_never_overrides_a_human_or_an_unfinished_check(
    backend: Backend, qa: QAService, world: World
) -> None:
    run = world.chain.run_id
    # Een mens vroeg wijzigingen: een latere controle zonder bevinding keurt dat niet weg.
    backend.reviews.add_review(world.first, "needs_changes", notes="Sjaal moet rood", reviewer=HUMAN)
    quiet = qa.record_results(world.project_id, run, [deterministic("VQA-TEXTZONE", image_id=world.first)],
                              reviewer=ENGINE)
    assert quiet.review_ids == ()
    assert backend.reviews.list_reviews(world.first)[0].verdict == "needs_changes"
    # Een controle die niet kon lopen, levert geen goedkeuring op: ook niet als een latere aanroep in dezelfde
    # uitvoering alleen geslaagde controles meldt (de uitvoering heeft dan niet alles kunnen controleren).
    unfinished = qa.record_results(
        world.project_id, run,
        [deterministic("VQA-TEXTZONE", image_id=world.second), finding("VQA-HANDS", "not_executable",
                                                                       image_id=world.second)],
        reviewer=ENGINE,
    )
    later = qa.record_results(world.project_id, run, [deterministic("VS10", image_id=world.second)], reviewer=ENGINE)
    assert unfinished.review_ids == later.review_ids == ()
    assert backend.reviews.list_reviews(world.second) == []
    assert [e.details["approval_withheld"] for e in all_events(backend, "qa.results_recorded")[-2:]] == [
        [{"image_id": world.second, "reason": "not_executable"}],
    ] * 2
    # Na een eigen afkeuring keurt de engine pas weer goed in een nieuwe uitvoering met een volledige controle.
    # Aangescherpt na de onafhankelijke controle (controle-C2, bevinding F1): deze test legde eerst vast dat de
    # engine in dézelfde uitvoering na een eigen afkeuring goedkeurde; zo werd een blokkerende bevinding
    # ongedaan gemaakt en zag de controle vóór het drukken alleen nog een waarschuwing.
    rejected = qa.record_results(world.project_id, run, [finding("VQA-HANDS", image_id=world.third)], reviewer=ENGINE)
    same_run = qa.record_results(world.project_id, run, [deterministic("VQA-HANDS", image_id=world.third)],
                                 reviewer=ENGINE)
    assert same_run.review_ids == ()
    run2 = next_run(backend, world.chain, run)
    fresh = qa.record_results(world.project_id, run2, [deterministic("VQA-HANDS", image_id=world.third)],
                              reviewer=ENGINE)
    assert [r.id for r in backend.reviews.list_reviews(world.third)] == [fresh.review_ids[0], rejected.review_ids[0]]
    assert backend.reviews.list_reviews(world.third)[0].verdict == "approved"
    # Na een goedkeuring door een mens ook.
    backend.reviews.add_review(world.first, "approved", reviewer=HUMAN)
    assert len(qa.record_results(world.project_id, run2, [deterministic("VQA-TEXTZONE", image_id=world.first)],
                                 reviewer=ENGINE).review_ids) == 1
    assert set(APPROVAL_WITHHELD) == {"image_rejected", "not_executable", "human_review"}


def test_blocking_finding_is_never_compensated_within_a_run(backend: Backend, qa: QAService, world: World) -> None:
    """Bevinding F1 (controle-C2). Een stap legt in één uitvoering soms meer keer vast: eerst de controles van
    een poging, daarna de regressiecontrole VS10 (ontwerp §4.9: ``regression(previous, current)`` leest de
    vastgelegde uitkomsten), of een beeld in twee overlappende groepen van de vergelijkende controle. Een
    tweede aanroep keurde het beeld dan goed, en de controle vóór het drukken zag de afkeuring niet meer."""
    run = world.chain.run_id
    attempt = qa.record_results(
        world.project_id, run,
        [finding("VQA-HANDS", image_id=world.first), deterministic("VQA-TEXTZONE", image_id=world.first),
         finding("VQA-FACE", "not_executable", image_id=world.first)],
        reviewer=ENGINE,
    )
    (rejection,) = attempt.review_ids
    blocked = [("error", "image_review_rejected"), ("warning", "image_open_issue_minor")]
    assert gate(backend, world.project_id, world.first) == blocked

    regression = qa.record_results(world.project_id, run, [deterministic("VS10", image_id=world.first)],
                                   reviewer=ENGINE)
    # De afkeuring van deze uitvoering blijft staan, om de blokkerende bevinding (niet om iets anders).
    assert all_events(backend, "qa.results_recorded")[-1].details["review_kept"] == [
        {"image_id": world.first, "review_id": rejection}
    ]
    signal = qa.record_results(world.project_id, run,
                               [finding("VQA-CONTRAST", image_id=world.first, severity="signal", category="style")],
                               reviewer=ENGINE)
    # Ook een tweede blokkerende bevinding geeft geen tweede afkeuring: één beoordeling per beeld per uitvoering.
    feet = qa.record_results(world.project_id, run, [finding("VQA-FEET", image_id=world.first, category="character")],
                             reviewer=ENGINE)
    assert regression.review_ids == signal.review_ids == feet.review_ids == ()
    assert [r.id for r in backend.reviews.list_reviews(world.first)] == [rejection]
    assert gate(backend, world.project_id, world.first) == blocked
    # De fouten van die aanroepen horen bij de afkeuring van deze uitvoering.
    assert {backend.reviews.get_issue(i).review_id for i in (*signal.issue_ids, *feet.issue_ids)} == {rejection}
    summary = all_events(backend, "qa.results_recorded")[-1]
    assert summary.details["review_kept"] == [{"image_id": world.first, "review_id": rejection}]
    assert (summary.details["review_ids"], summary.details["approval_withheld"]) == ([], [])

    # Andersom: eerst goedgekeurd, dan een blokkerende regressie in dezelfde uitvoering: dan wél een afkeuring.
    approval = qa.record_results(world.project_id, run, [deterministic("VQA-HANDS", image_id=world.second)],
                                 reviewer=ENGINE).review_ids[0]
    assert qa.record_results(world.project_id, run, [deterministic("VQA-TEXTZONE", image_id=world.second)],
                             reviewer=ENGINE).review_ids == ()  # één goedkeuring per uitvoering
    assert all_events(backend, "qa.results_recorded")[-1].details["review_kept"] == [
        {"image_id": world.second, "review_id": approval}
    ]
    regressed = qa.record_results(
        world.project_id, run, [finding("VS10", image_id=world.second, category="clothing", observed="Sjaal nu blauw")],
        reviewer=ENGINE,
    )
    (late_rejection,) = regressed.review_ids
    reviews = backend.reviews.list_reviews(world.second)
    assert [(r.id, r.verdict) for r in reviews] == [(late_rejection, "rejected"), (approval, "approved")]
    assert "Eerder in deze uitvoering: 2 controle(s) van dit beeld." in reviews[0].notes
    assert backend.reviews.get_issue(regressed.issue_ids[0]).review_id == late_rejection
    assert qa.record_results(world.project_id, run, [deterministic("VQA-FACE", image_id=world.second)],
                             reviewer=ENGINE).review_ids == ()
    assert gate(backend, world.project_id, world.second)[0] == ("error", "image_review_rejected")

    # Een andere uitvoering (bijvoorbeeld na een onderbreking) oordeelt zelf: dezelfde afkeuring komt terug,
    # gekoppeld aan de open fout (ontwerp §6.5).
    run2 = next_run(backend, world.chain, run)
    redo = qa.record_results(world.project_id, run2, [finding("VQA-HANDS", image_id=world.first)], reviewer=ENGINE)
    assert len(redo.review_ids) == 1 and redo.issue_ids == ()
    assert backend.reviews.list_reviews(world.first)[0].verdict == "rejected"


def test_review_during_a_run_and_a_new_blocking_finding(backend: Backend, qa: QAService, world: World) -> None:
    """Bij het herstel van F1 nagelopen: beoordeelt een mens het beeld terwijl de uitvoering nog loopt, dan blijft
    zijn besluit staan voor wat hij gezien heeft (de engine keurt niet opnieuw af op dezelfde bevinding), maar een
    nieuwe blokkerende bevinding van daarna wordt weer de laatste beoordeling."""
    run = world.chain.run_id
    (rejection,) = qa.record_results(world.project_id, run, [finding("VQA-HANDS", image_id=world.first)],
                                     reviewer=ENGINE).review_ids
    backend.reviews.add_review(world.first, "approved", notes="De vingers zijn goed (fictief)", reviewer=HUMAN)
    human = backend.reviews.list_reviews(world.first)[0].id
    quiet = qa.record_results(world.project_id, run, [deterministic("VS10", image_id=world.first)], reviewer=ENGINE)
    assert quiet.review_ids == ()
    assert backend.reviews.list_reviews(world.first)[0].id == human
    scarf = finding("VS10", image_id=world.first, category="clothing", observed="Sjaal nu blauw")
    regressed = qa.record_results(world.project_id, run, [scarf], reviewer=ENGINE)
    (again,) = regressed.review_ids
    assert [r.id for r in backend.reviews.list_reviews(world.first)] == [again, human, rejection]
    assert backend.reviews.get_issue(regressed.issue_ids[0]).review_id == again
    assert gate(backend, world.project_id, world.first)[0] == ("error", "image_review_rejected")
    feet = finding("VQA-FEET", image_id=world.first, category="character")
    assert qa.record_results(world.project_id, run, [feet], reviewer=ENGINE).review_ids == ()  # weer één afkeuring

    # Een controle die niet kon worden uitgevoerd, oordeelt niet: een goedkeuring van eerder in dezelfde uitvoering
    # blijft staan (wat er dan moet gebeuren, beslist de stap), en er komt geen tweede beoordeling.
    (approval,) = qa.record_results(world.project_id, run, [deterministic("VQA-HANDS", image_id=world.second)],
                                    reviewer=ENGINE).review_ids
    unfinished = qa.record_results(world.project_id, run, [finding("VS10", "not_executable", image_id=world.second)],
                                   reviewer=ENGINE)
    assert unfinished.review_ids == ()
    assert [r.id for r in backend.reviews.list_reviews(world.second)] == [approval]
    assert all_events(backend, "qa.results_recorded")[-1].details["approval_withheld"] == [
        {"image_id": world.second, "reason": "not_executable"}
    ]


def test_engine_never_approves_over_the_latest_human_rejection(
    backend: Backend, qa: QAService, world: World
) -> None:
    """Bevinding F2 (controle-C2): stond er een afkeuring van de engine tussen, dan keek de engine niet meer naar
    het besluit van de mens ervoor en keurde ze het beeld in een volgende uitvoering goed."""
    with backend.db.write() as conn:  # een tweede stap van dezelfde productie, met een eigen uitvoering
        compare_step = rows.step(conn, world.chain.job_id, "comparative_qa", status="running")
        compare_run = rows.run(conn, compare_step, job_config_id=world.chain.config_id)
    backend.images.set_status(world.first, "selected", actor=HUMAN)
    backend.reviews.add_review(world.first, "rejected", notes="Gezicht klopt niet (fictief)", reviewer=HUMAN)
    backend.reviews.add_review(world.second, "needs_changes", notes="Sjaal moet rood (fictief)", reviewer=HUMAN)
    assert gate(backend, world.project_id, world.first) == [("error", "image_review_rejected")]

    for image_id in (world.first, world.second):
        own = qa.record_results(world.project_id, world.chain.run_id, [finding("VQA-HANDS", image_id=image_id)],
                                reviewer=ENGINE)
        assert len(own.review_ids) == 1  # afkeuren kan de engine altijd
        later = qa.record_results(world.project_id, compare_run,
                                  [deterministic("VS03", image_id=image_id, level="comparative")], reviewer=ENGINE)
        assert later.review_ids == ()
        assert all_events(backend, "qa.results_recorded")[-1].details["approval_withheld"] == [
            {"image_id": image_id, "reason": "human_review"}
        ]
    assert [(r.verdict, r.reviewer) for r in backend.reviews.list_reviews(world.first)] == [
        ("rejected", ENGINE), ("rejected", HUMAN)
    ]
    assert [r.verdict for r in backend.reviews.list_reviews(world.second)] == ["rejected", "needs_changes"]
    assert gate(backend, world.project_id, world.first)[0] == ("error", "image_review_rejected")

    # Pas als de laatste beoordeling van een mens een goedkeuring is, kan de engine weer goedkeuren.
    backend.reviews.add_review(world.first, "approved", notes="Toch goed (fictief)", reviewer=HUMAN)
    after = qa.record_results(world.project_id, compare_run,
                              [deterministic("VS04", image_id=world.first, level="comparative")], reviewer=ENGINE)
    assert len(after.review_ids) == 1
    assert backend.reviews.list_reviews(world.first)[0].verdict == "approved"


def test_heavier_finding_never_hides_behind_a_lighter_open_issue(
    backend: Backend, qa: QAService, world: World
) -> None:
    """Bevinding M1 (controle-C2): een kritieke bevinding wees naar een open fout 'Klein' van een eerder signaal
    van dezelfde regel; na een goedkeuring door een mens hield niets het drukken meer tegen."""
    run = world.chain.run_id
    light = qa.record_results(world.project_id, run, [finding("VQA-HANDS", image_id=world.first, severity="signal")],
                              reviewer=ENGINE)
    critical = finding("VQA-HANDS", image_id=world.first, severity="critical", observed="Zeven vingers")
    heavy = qa.record_results(world.project_id, run, [critical], reviewer=ENGINE)
    (low,), (high,) = light.issue_ids, heavy.issue_ids
    assert heavy.results[0].issue_id == high != low
    assert sorted((i.id, i.severity) for i in backend.reviews.list_issues(world.project_id)) == [
        (low, "low"), (high, "high")
    ]
    assert all_events(backend, "qa.results_recorded")[-1].details["linked_issue_ids"] == []

    # Dezelfde bevindingen nog eens (zoals na een onderbreking): elk wijst naar een open fout die minstens zo
    # zwaar is; er komt geen nieuwe fout bij.
    run2 = next_run(backend, world.chain, run)
    levels = ("signal", "critical", "reject")
    repeated = [finding("VQA-HANDS", image_id=world.first, severity=level) for level in levels]
    again = qa.record_results(world.project_id, run2, repeated, reviewer=ENGINE)
    assert again.issue_ids == ()
    assert [r.issue_id for r in again.results] == [low, high, high]
    # Een mens keurt goed: de kritieke bevinding houdt het drukken toch tegen, via haar eigen fout.
    backend.reviews.add_review(world.first, "approved", reviewer=HUMAN)
    assert gate(backend, world.project_id, world.first) == [
        ("error", "image_open_issue"), ("warning", "image_open_issue_minor")
    ]
    assert set(ISSUE_SEVERITY_RANK) == set(ISSUE_SEVERITIES)


def test_ids_and_filters_of_the_wrong_kind_give_a_clean_error(backend: Backend, qa: QAService, world: World) -> None:
    """Bevinding M3 (controle-C2): een te groot nummer gaf een ruwe OverflowError en een filter van de verkeerde
    soort een sqlite3-fout. Nu: een nette Nederlandse fout, en er is niets vastgelegd."""
    big = 2**70
    run = world.chain.run_id
    valid = [finding("VQA-HANDS", image_id=world.first)]
    resolve = {"image_ids": [world.first], "resolved_in_image_id": world.third, "note": "", "actor": ENGINE}
    not_found = [
        lambda: qa.record_results(big, run, valid, reviewer=ENGINE),
        lambda: qa.record_results(world.project_id, big, valid, reviewer=ENGINE),
        lambda: qa.record_results(world.project_id, run, [finding("VQA-HANDS", image_id=big)], reviewer=ENGINE),
        lambda: qa.results(big),
        lambda: qa.results(world.project_id, image_id=big),
        lambda: qa.results(world.project_id, step_run_id=-big),
        lambda: qa.get_result(big),
        lambda: qa.labels(big),
        lambda: qa.labels(image_id=big),
        lambda: qa.add_label(big, "missed", reviewer=HUMAN, description="x"),
        lambda: qa.add_label(world.project_id, "confirmed", reviewer=HUMAN, qa_result_id=big),
        lambda: qa.resolve_superseded_issues(big, **resolve),
        lambda: qa.resolve_superseded_issues(world.project_id, **{**resolve, "image_ids": [big]}),
    ]
    invalid = [
        lambda: qa.record_results(world.project_id, str(run), valid, reviewer=ENGINE),
        lambda: qa.record_results(str(world.project_id), run, valid, reviewer=ENGINE),
        lambda: qa.results(world.project_id, image_id="x"),
        lambda: qa.results(world.project_id, rule_id=[1]),
        lambda: qa.results(world.project_id, step_run_id=True),
        lambda: qa.get_result("1"),
        lambda: qa.labels(world.project_id, rule_id={}),
        lambda: qa.labels("x"),
        lambda: qa.label_stats(rule_id=5),
        lambda: qa.regression_examples(rule_id=[]),
        lambda: qa.add_label("1", "missed", reviewer=HUMAN, description="x"),
        lambda: qa.resolve_superseded_issues(None, **resolve),
    ]
    before = counts(backend)
    for call in not_found:
        with pytest.raises(NotFoundError, match="bestaat niet"):
            call()
    for call in invalid:
        with pytest.raises(ValidationError):
            call()
    assert counts(backend) == before


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda w: "geen lijst", "lijst"),
        (lambda w: [{"rule_id": "VQA-HANDS"}], "geen QAFinding"),
        (lambda w: [finding("", image_id=w.first)], "niet leeg"),
        (lambda w: [finding(" VQA-HANDS", image_id=w.first)], "spaties"),
        (lambda w: [finding("VQA\tHANDS", image_id=w.first)], "stuurtekens"),
        (lambda w: [finding("R" * 101, image_id=w.first)], "hooguit 100"),
        (lambda w: [finding(image_id=w.first, rule_version="")], "niet leeg"),
        (lambda w: [finding(image_id=w.first, rule_version=2)], "tekst"),
        (lambda w: [finding(image_id=w.first, level="global")], "niveau"),
        (lambda w: [finding(image_id=w.first, level=["individual"])], "niveau"),
        (lambda w: [finding(image_id=w.first, basis=None)], "simulatie"),
        (lambda w: [finding(image_id=w.first, severity={"reject"})], "ernst"),
        (lambda w: [finding(image_id=w.first, target_type="poster")], "soort doel"),
        (lambda w: [finding("X", "maybe", image_id=w.first)], "uitkomst"),
        (lambda w: [finding(image_id=w.first, basis="human", is_mock=False)], "label"),
        (lambda w: [finding(image_id=w.first, basis="guess")], "simulatie"),
        (lambda w: [finding(image_id=w.first, is_mock=False)], "nepdienst"),  # gesimuleerd is altijd nep
        (lambda w: [finding(image_id=w.first, basis="model_judgement", is_mock=True)], "gesimuleerd"),
        (lambda w: [finding(image_id=w.first, is_mock=1)], "is_mock"),
        (lambda w: [finding(image_id=w.first, severity="")], "ernst"),
        (lambda w: [finding(image_id=w.first, severity="blocker")], "ernst"),
        (lambda w: [finding("X", "pass", image_id=w.first, severity="signal")], "ernst"),
        (lambda w: [finding(image_id=w.first, certainty="zeker")], "zekerheid"),
        (lambda w: [finding("X", "not_executable", image_id=w.first, reason="  ")], "reden"),
        (lambda w: [finding(image_id=w.first, region={"x": 10})], "x, y, w en h"),
        (lambda w: [finding(image_id=w.first, region={"x": 90, "y": 0, "w": 20, "h": 10})], "buiten het beeld"),
        (lambda w: [finding(image_id=w.first, region={"x": -1, "y": 0, "w": 20, "h": 10})], "tussen 0 en 100"),
        (lambda w: [finding(image_id=w.first, region={"x": True, "y": 0, "w": 1, "h": 1})], "getal"),
        (lambda w: [finding(image_id=w.first, region=[1, 2, 3, 4])], "region"),
        (lambda w: [finding(image_id=w.first, evidence={"pair": (1, 2)})], "gewone JSON"),
        (lambda w: [finding(image_id=w.first, evidence={1: "x"})], "gewone JSON"),
        (lambda w: [finding(image_id=w.first, evidence={"v": float("nan")})], "gewone JSON"),
        (lambda w: [finding(image_id=w.first, evidence="tekst")], "object"),
        (lambda w: [finding(image_id=w.first, observed="half teken \ud800")], "opgeslagen"),
        (lambda w: [finding(image_id=w.first, expected=3)], "tekst"),
        (lambda w: [finding(image_id=w.first, intentional_change="ja")], "intentional_change"),
        (lambda w: [finding(image_id=w.first, category="")], "categorie"),
        (lambda w: [finding(image_id=w.first, category="kleur")], "categorie"),
        (lambda w: [deterministic("X", entity_id=w.mila_id, image_id=w.first)], "evidence"),
        (lambda w: [finding(image_id=w.first, compared_image_id=w.first)], "zichzelf"),
        (lambda w: [finding(image_id=True)], "nummer"),
        (lambda w: [finding(image_id=str(w.first))], "nummer"),
        (lambda w: [finding(target_type="scene", scene_id=987_654, category="")], "bestaat niet"),
        (lambda w: [finding(target_type="manuscript", artifact_id=987_654, category="")], "bestaat niet"),
        (lambda w: [finding(target_type="manuscript", provider_call_id=987_654, category="")], "bestaat niet"),
        (lambda w: [finding(image_id=w.first, entity_id=987_654)], "bestaat niet"),
    ],
)
def test_record_results_refuses_invalid_findings(
    backend: Backend, qa: QAService, world: World, make, message: str  # type: ignore[no-untyped-def]
) -> None:
    before = counts(backend)
    valid = deterministic("VQA-TEXTZONE", image_id=world.second)
    findings = make(world)
    with pytest.raises(ValidationError, match=message):
        qa.record_results(world.project_id, world.chain.run_id,
                          [valid, *findings] if isinstance(findings, list) else findings, reviewer=ENGINE)
    assert counts(backend) == before  # ook de geldige uitkomst ervoor is niet vastgelegd


def test_record_results_checks_reviewer_run_and_project(
    backend: Backend, project: Project, qa: QAService, world: World
) -> None:
    valid = [deterministic("VQA-TEXTZONE", image_id=world.first)]
    other = make_world(backend, backend.projects.create("Noor en de vuurtoren (fictief)"))
    with backend.db.write() as conn:
        mock_call = rows.call(conn, world.chain.run_id)
    before = counts(backend)
    for reviewer in (HUMAN, "", None, "engine"):
        with pytest.raises(ValidationError):
            qa.record_results(world.project_id, world.chain.run_id, valid, reviewer=reviewer)  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        qa.record_results(world.project_id, 987_654, valid, reviewer=ENGINE)
    with pytest.raises(NotFoundError):
        qa.record_results(987_654, world.chain.run_id, valid, reviewer=ENGINE)
    with pytest.raises(NotFoundError):
        qa.record_results(world.project_id, world.chain.run_id, [deterministic("X", image_id=987_654)],
                          reviewer=ENGINE)

    with pytest.raises(ValidationError, match="ander project"):
        qa.record_results(world.project_id, other.chain.run_id, valid, reviewer=ENGINE)
    with pytest.raises(ValidationError, match="ander project"):
        qa.record_results(world.project_id, world.chain.run_id, [deterministic("X", image_id=other.first)],
                          reviewer=ENGINE)
    with pytest.raises(ValidationError, match="ander project"):
        qa.record_results(world.project_id, world.chain.run_id,
                          [finding(image_id=world.first, compared_image_id=other.first)], reviewer=ENGINE)
    with pytest.raises(ValidationError, match="ander project"):
        qa.record_results(world.project_id, world.chain.run_id,
                          [deterministic("X", target_type="scene", scene_id=other.scene_id)], reviewer=ENGINE)
    with pytest.raises(ValidationError, match="ander project"):
        qa.record_results(world.project_id, world.chain.run_id,
                          [finding(image_id=world.first, entity_id=other.mila_id)], reviewer=ENGINE)
    # Een uitkomst die op een nepaanroep berust, is nooit echt.
    with pytest.raises(ValidationError, match="nepdienst"):
        qa.record_results(world.project_id, world.chain.run_id,
                          [deterministic("X", target_type="manuscript", provider_call_id=mock_call)], reviewer=ENGINE)

    # Alleen binnen een lopende uitvoering.
    run2 = next_run(backend, world.chain, world.chain.run_id)
    with pytest.raises(ValidationError, match="lopende uitvoering"):
        qa.record_results(world.project_id, world.chain.run_id, valid, reviewer=ENGINE)
    assert counts(backend) == before
    assert len(qa.record_results(world.project_id, run2, valid, reviewer=ENGINE).results) == 1
    # Niets vast te leggen: niets veranderd (ook geen logregel).
    after = counts(backend)
    empty = qa.record_results(world.project_id, run2, [], reviewer=ENGINE)
    assert empty == RecordedQA(results=(), review_ids=(), issue_ids=())
    assert counts(backend) == after


def test_record_results_crash_halfway_and_retry(
    backend: Backend, qa: QAService, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = qa_module.record_event

    def crash(conn, **kwargs):  # type: ignore[no-untyped-def]
        if kwargs["action"] == "qa.results_recorded":
            raise RuntimeError("onderbroken (gesimuleerd)")
        return real(conn, **kwargs)

    findings = [finding("VQA-HANDS", image_id=world.first), deterministic("VQA-TEXTZONE", image_id=world.second)]
    before = counts(backend)
    monkeypatch.setattr(qa_module, "record_event", crash)
    with pytest.raises(RuntimeError):
        qa.record_results(world.project_id, world.chain.run_id, findings, reviewer=ENGINE)
    assert counts(backend) == before  # geen uitkomst, beoordeling, fout of logregel half achtergebleven

    monkeypatch.setattr(qa_module, "record_event", real)
    recorded = qa.record_results(world.project_id, world.chain.run_id, findings, reviewer=ENGINE)
    assert (len(recorded.results), len(recorded.review_ids), len(recorded.issue_ids)) == (2, 2, 1)


def test_add_label_refusals_and_building_block(backend: Backend, qa: QAService, world: World) -> None:
    recorded = qa.record_results(
        world.project_id, world.chain.run_id,
        [finding("VQA-HANDS", image_id=world.first), deterministic("VQA-TEXTZONE", image_id=world.second)],
        reviewer=ENGINE,
    )
    hands, textzone = recorded.results
    other = make_world(backend, backend.projects.create("Noor en de vuurtoren (fictief)"))
    foreign = qa.record_results(other.project_id, other.chain.run_id, [deterministic("X", image_id=other.first)],
                                reviewer=ENGINE).results[0]
    before = counts(backend)
    refused = [
        (dict(label="confirmed", qa_result_id=hands.id, reviewer=ENGINE), "mens"),
        (dict(label="confirmed", qa_result_id=hands.id, reviewer="ENGINE:x"), "mens"),
        (dict(label="confirmed", qa_result_id=hands.id, reviewer="  "), "niet leeg"),
        (dict(label="good", qa_result_id=hands.id), "oordeel"),
        (dict(label=["confirmed"], qa_result_id=hands.id), "oordeel"),
        (dict(label="missed", qa_result_id=hands.id, description="x"), "geen uitkomst"),
        (dict(label="confirmed"), "hoort een uitkomst"),
        (dict(label="accepted", qa_result_id=hands.id), "toelichting"),
        (dict(label="missed", rule_id="VQA-HANDS"), "toelichting"),
        (dict(label="false_positive", qa_result_id=textzone.id), "Alleen een bevinding"),
        (dict(label="accepted", qa_result_id=textzone.id, description="x"), "Alleen een bevinding"),
        (dict(label="confirmed", qa_result_id=hands.id, rule_id="VQA-OTHER"), "andere waarde"),
        (dict(label="confirmed", qa_result_id=hands.id, image_id=world.second), "andere waarde"),
        (dict(label="confirmed", qa_result_id=foreign.id), "ander project"),
        (dict(label="missed", description="x", image_id=other.first), "ander project"),
        (dict(label="missed", description="x", scene_id=other.scene_id), "ander project"),
        (dict(label="missed", description="x", issue_id=hands.issue_id, image_id=world.second), "ander beeld"),
        (dict(label="missed", description="x", issue_id=987_654), "bestaat niet"),
        (dict(label="missed", description="x", rule_id=" VQA"), "spaties"),
        (dict(label="missed", description="x", image_id="3"), "nummer"),
    ]
    for arguments, message in refused:
        options = {"reviewer": HUMAN, **arguments}
        with pytest.raises(ValidationError, match=message):
            qa.add_label(world.project_id, options.pop("label"), **options)
    with pytest.raises(NotFoundError):
        qa.add_label(world.project_id, "confirmed", reviewer=HUMAN, qa_result_id=987_654)
    with pytest.raises(NotFoundError):
        qa.add_label(987_654, "missed", reviewer=HUMAN, description="x")
    assert counts(backend) == before

    # Een gemiste fout bij een bestaande fout krijgt het beeld van die fout.
    via_issue = qa.add_label(world.project_id, "missed", reviewer=HUMAN, issue_id=hands.issue_id,
                             description="Ook de duim is verkeerd")
    assert (via_issue.image_id, via_issue.issue_id) == (world.first, hands.issue_id)

    # De bouwsteen: in de transactie van de aanroeper, en terug als die mislukt.
    with pytest.raises(_Rollback), backend.db.write() as conn:
        add_label_in(conn, world.project_id, "confirmed", reviewer=HUMAN, qa_result_id=textzone.id)
        raise _Rollback
    assert [label.qa_result_id for label in qa.labels(world.project_id)] == [None]
    with backend.db.write() as conn:
        label = add_label_in(conn, world.project_id, "confirmed", reviewer=HUMAN, qa_result_id=textzone.id)
    assert qa.labels(world.project_id)[-1] == label
    assert all_events(backend, "qa.labelled")[-1].subject_id == label.id

    # Labels zijn geen inhoud van het boek: ook bij een afgerond project kan een mens nog oordelen.
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(world.project_id, status=status)
    late = qa.add_label(world.project_id, "confirmed", reviewer=HUMAN, qa_result_id=hands.id)
    assert late.qa_result_id == hands.id


def test_results_filters_and_two_projects_side_by_side(backend: Backend, qa: QAService, world: World) -> None:
    other = make_world(backend, backend.projects.create("Noor en de vuurtoren (fictief)"))
    mine = qa.record_results(
        world.project_id, world.chain.run_id,
        [finding("VQA-HANDS", image_id=world.first), deterministic("BOOK-PAGES", level="integral", target_type="book")],
        reviewer=ENGINE,
    )
    theirs = qa.record_results(other.project_id, other.chain.run_id, [finding("VQA-HANDS", image_id=other.first)],
                               reviewer=ENGINE)
    run2 = next_run(backend, world.chain, world.chain.run_id)
    later = qa.record_results(world.project_id, run2, [finding("VQA-HANDS", image_id=world.first)], reviewer=ENGINE)

    assert [r.id for r in qa.results(world.project_id)] == [*(r.id for r in mine.results), later.results[0].id]
    assert [r.id for r in qa.results(other.project_id)] == [theirs.results[0].id]
    assert [r.id for r in qa.results(world.project_id, image_id=world.first)] == [mine.results[0].id,
                                                                                  later.results[0].id]
    assert [r.id for r in qa.results(world.project_id, step_run_id=run2)] == [later.results[0].id]
    assert [r.id for r in qa.results(world.project_id, rule_id="BOOK-PAGES")] == [mine.results[1].id]
    assert [r.id for r in qa.results(world.project_id, level="integral")] == [mine.results[1].id]
    with pytest.raises(ValidationError):
        qa.results(world.project_id, level="global")
    with pytest.raises(ValidationError, match="niveau"):
        qa.results(world.project_id, level=["integral"])
    with pytest.raises(NotFoundError):
        qa.results(987_654)
    with pytest.raises(NotFoundError):
        qa.get_result(987_654)
    # Dezelfde regel op het beeld van het andere project: een eigen fout, nooit gekoppeld over projecten heen.
    assert later.results[0].issue_id == mine.results[0].issue_id
    assert theirs.results[0].issue_id != mine.results[0].issue_id
    # Fouten van het andere project afsluiten vanuit dit project kan niet.
    with pytest.raises(ValidationError, match="ander project"):
        qa.resolve_superseded_issues(world.project_id, image_ids=[other.first], resolved_in_image_id=world.third,
                                     note="", actor=ENGINE)
    assert backend.reviews.get_issue(theirs.issue_ids[0]).status == "open"
    assert backend.check_integrity() == []


def test_resolve_superseded_issues_refusals_and_crash(
    backend: Backend, qa: QAService, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    recorded = qa.record_results(world.project_id, world.chain.run_id, [finding("VQA-HANDS", image_id=world.first)],
                                 reviewer=ENGINE)
    before = counts(backend)
    refused = [
        (dict(image_ids=[world.first], resolved_in_image_id=world.first), "zelf"),
        (dict(image_ids=str(world.first)), "lijst"),
        (dict(image_ids=[True]), "nummer"),
        (dict(resolved_in_image_id="3"), "nummer"),
        (dict(actor=""), "niet leeg"),
        (dict(note=["x"]), "tekst"),
    ]
    for changes, message in refused:
        arguments = {"image_ids": [world.first], "resolved_in_image_id": world.third, "note": "", "actor": ENGINE,
                     **changes}
        with pytest.raises(ValidationError, match=message):
            qa.resolve_superseded_issues(world.project_id, **arguments)
    with pytest.raises(NotFoundError):
        qa.resolve_superseded_issues(world.project_id, image_ids=[987_654], resolved_in_image_id=world.third,
                                     note="", actor=ENGINE)
    with pytest.raises(NotFoundError):
        qa.resolve_superseded_issues(987_654, image_ids=[world.first], resolved_in_image_id=world.third,
                                     note="", actor=ENGINE)
    assert counts(backend) == before

    real = qa_module.record_event

    def crash(conn, **kwargs):  # type: ignore[no-untyped-def]
        if kwargs["action"] == "qa.issues_resolved":
            raise RuntimeError("onderbroken (gesimuleerd)")
        return real(conn, **kwargs)

    monkeypatch.setattr(qa_module, "record_event", crash)
    with pytest.raises(RuntimeError):
        qa.resolve_superseded_issues(world.project_id, image_ids=[world.first], resolved_in_image_id=world.third,
                                     note="Nieuwe poging", actor=ENGINE)
    assert backend.reviews.get_issue(recorded.issue_ids[0]).status == "open"  # niets half afgesloten
    assert counts(backend) == before
    monkeypatch.setattr(qa_module, "record_event", real)
    assert qa.resolve_superseded_issues(world.project_id, image_ids=[world.first], resolved_in_image_id=world.third,
                                        note="Nieuwe poging", actor=ENGINE) == list(recorded.issue_ids)
