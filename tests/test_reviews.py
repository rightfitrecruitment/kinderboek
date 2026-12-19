"""Tests voor menselijke beoordelingen, geconstateerde fouten en snapshots van de Story Bible."""

from __future__ import annotations

import pytest
from helpers import png_bytes

from kinderboek.core import Backend, NotFoundError, Project, ValidationError
from kinderboek.core.snapshots import FORMAT, summarize_changes


@pytest.fixture
def world(backend: Backend, project: Project) -> dict[str, int]:
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"clothing": "rode sjaal"})
    scene = backend.scenes.create(project.id, "Wakker worden", entity_ids=[mila.id])
    reference = backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[mila.id])
    image = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=scene.id)
    return {"mila": mila.id, "scene": scene.id, "reference": reference.id, "image": image.id}


# ---------------------------------------------------------------- beoordelingen


def test_reviews_accumulate_and_never_overwrite(backend: Backend, world: dict[str, int]) -> None:
    first = backend.reviews.add_review(
        world["image"], "needs_changes", scores={"clothing": 2, "style": 4, "character": None}, notes="sjaal", reviewer="Anna"
    )
    second = backend.reviews.add_review(world["image"], "approved", reviewer="Bram")

    assert first.scores == {"clothing": 2, "style": 4}  # 'niet beoordeeld' wordt niet opgeslagen
    reviews = backend.reviews.list_reviews(world["image"])
    assert [(review.verdict, review.reviewer) for review in reviews] == [("approved", "Bram"), ("needs_changes", "Anna")]


def test_review_input_is_validated(backend: Backend, world: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        backend.reviews.add_review(world["image"], "misschien")
    with pytest.raises(ValidationError):
        backend.reviews.add_review(world["image"], "approved", scores={"clothing": 6})
    with pytest.raises(ValidationError):
        backend.reviews.add_review(world["image"], "approved", scores={"clothing": 2.5})
    with pytest.raises(ValidationError):
        backend.reviews.add_review(world["image"], "approved", scores={"smaak": 3})
    with pytest.raises(NotFoundError):
        backend.reviews.add_review(9999, "approved")
    assert backend.reviews.list_reviews(world["image"]) == []


def test_latest_reviews_gives_one_review_per_image(backend: Backend, project: Project, world: dict[str, int]) -> None:
    backend.reviews.add_review(world["image"], "rejected")
    newest = backend.reviews.add_review(world["image"], "approved")
    backend.reviews.add_review(world["reference"], "needs_changes")

    latest = backend.reviews.latest_reviews(project.id)
    assert latest[world["image"]] == newest
    assert latest[world["reference"]].verdict == "needs_changes"
    assert len(backend.reviews.project_reviews(project.id)) == 3


# ----------------------------------------------------------------------- fouten


def test_issue_records_what_deviates_from_what(backend: Backend, project: Project, world: dict[str, int]) -> None:
    review = backend.reviews.add_review(world["image"], "needs_changes", reviewer="Anna")
    issue = backend.reviews.add_issue(
        world["image"],
        "clothing",
        "high",
        "Sjaal is blauw in plaats van rood",
        entity_id=world["mila"],
        compared_image_id=world["reference"],
        review_id=review.id,
        reported_by="Anna",
    )
    assert (issue.status, issue.detected_by, issue.reported_by) == ("open", "human", "Anna")
    assert (issue.entity_id, issue.compared_image_id, issue.review_id) == (world["mila"], world["reference"], review.id)
    assert backend.reviews.list_issues(project.id) == [issue]
    assert backend.reviews.open_issue_counts(project.id) == {world["image"]: 1}


def test_issue_input_is_validated(backend: Backend, project: Project, world: dict[str, int]) -> None:
    other = backend.projects.create("Ander boek")
    foreign_entity = backend.bible.create_entity(other.id, "character", "Vreemde")
    foreign_image = backend.images.import_generated(other.id, png_bytes("green"))

    bad_calls = [
        dict(category="smaak", severity="low", description="x"),
        dict(category="style", severity="enorm", description="x"),
        dict(category="style", severity="low", description="   "),
        dict(category="style", severity="low", description="x", entity_id=foreign_entity.id),
        dict(category="style", severity="low", description="x", compared_image_id=foreign_image.id),
        dict(category="style", severity="low", description="x", compared_image_id=world["image"]),
        dict(category="style", severity="low", description="x", detected_by="orakel"),
    ]
    for arguments in bad_calls:
        with pytest.raises(ValidationError):
            backend.reviews.add_issue(world["image"], **arguments)
    assert backend.reviews.list_issues(project.id) == []


def test_issue_lifecycle_keeps_the_finding_and_logs_the_handling(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    issue = backend.reviews.add_issue(world["image"], "clothing", "high", "Sjaal is blauw")
    fixed_image = backend.images.import_generated(project.id, png_bytes("green"), scene_id=world["scene"])

    resolved = backend.reviews.set_issue_status(
        issue.id, "resolved", resolution_note="Opnieuw gegenereerd met prompt v2", resolved_in_image_id=fixed_image.id, actor="Anna"
    )
    assert (resolved.status, resolved.resolved_in_image_id) == ("resolved", fixed_image.id)
    assert resolved.description == "Sjaal is blauw" and resolved.created_at == issue.created_at
    assert backend.reviews.open_issue_counts(project.id) == {}

    event = backend.projects.events(project.id)[0]
    assert event.action == "issue.status_changed" and event.details["old"] == "open"

    reopened = backend.reviews.set_issue_status(issue.id, "open")
    assert reopened.status == "open" and reopened.resolved_in_image_id is None

    with pytest.raises(ValidationError):
        backend.reviews.set_issue_status(issue.id, "wont_fix", resolved_in_image_id=fixed_image.id)
    with pytest.raises(ValidationError):
        backend.reviews.set_issue_status(issue.id, "weg")


def test_issues_can_be_filtered(backend: Backend, project: Project, world: dict[str, int]) -> None:
    clothing = backend.reviews.add_issue(world["image"], "clothing", "high", "sjaal", entity_id=world["mila"])
    style = backend.reviews.add_issue(world["image"], "style", "low", "te donker")
    backend.reviews.set_issue_status(style.id, "wont_fix")

    assert backend.reviews.list_issues(project.id, status="open") == [clothing]
    assert [issue.id for issue in backend.reviews.list_issues(project.id, category="style")] == [style.id]
    assert [issue.id for issue in backend.reviews.list_issues(project.id, status="wont_fix")] == [style.id]
    assert backend.reviews.list_issues(project.id, entity_id=world["mila"]) == [clothing]
    assert backend.reviews.list_issues(project.id, image_id=world["reference"]) == []
    assert [issue.id for issue in backend.reviews.list_issues(project.id)] == [style.id, clothing.id]


# -------------------------------------------------------------------- snapshots


def test_snapshot_freezes_the_whole_bible(backend: Backend, project: Project, world: dict[str, int]) -> None:
    backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila", "child_age": 6})
    snapshot = backend.snapshots.create(project.id, "v1 – eerste opzet", "voor de feedbackronde", actor="Anna")
    assert (snapshot.version_no, snapshot.label, snapshot.created_by) == (1, "v1 – eerste opzet", "Anna")

    content = backend.snapshots.content(snapshot.id)
    assert content["format"] == FORMAT
    assert content["project"]["title"] == project.title
    assert content["bible"]["personalization"]["data"]["child_first_name"] == "Mila"
    assert [item["name"] for item in content["bible"]["characters"]] == ["Mila"]
    assert content["scenes"][0]["entity_ids"] == [world["mila"]]
    assert {image["kind"] for image in content["images"]} == {"reference", "generated"}

    # Latere wijzigingen raken de snapshot niet.
    backend.bible.update_entity(world["mila"], "Mila", {"clothing": "gele regenjas"})
    assert backend.snapshots.content(snapshot.id) == content
    assert backend.snapshots.content(snapshot.id)["bible"]["characters"][0]["data"] == {"clothing": "rode sjaal"}


def test_snapshot_versions_count_up_per_project(backend: Backend, project: Project) -> None:
    other = backend.projects.create("Ander boek")
    assert [backend.snapshots.create(project.id).version_no for _ in range(3)] == [1, 2, 3]
    assert backend.snapshots.create(other.id).version_no == 1
    assert [snapshot.version_no for snapshot in backend.snapshots.list(project.id)] == [3, 2, 1]
    with pytest.raises(NotFoundError):
        backend.snapshots.create(9999)


def test_same_state_gives_same_hash_and_changes_are_detected(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    assert backend.snapshots.changed_since_latest(project.id)  # nog geen snapshot
    first = backend.snapshots.create(project.id)
    assert not backend.snapshots.changed_since_latest(project.id)
    assert backend.snapshots.create(project.id).content_hash == first.content_hash

    backend.scenes.update(world["scene"], "Wakker worden", "nieuwe tekst", "", [world["mila"]])
    assert backend.snapshots.changed_since_latest(project.id)
    assert backend.snapshots.create(project.id).content_hash != first.content_hash


def test_archived_items_leave_the_bible_but_stay_in_old_snapshots(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    before = backend.snapshots.create(project.id)
    backend.bible.set_archived(world["mila"], True)
    backend.images.set_archived(world["image"], True)
    current = backend.snapshots.export_current(project.id)

    assert current["bible"]["characters"] == []
    assert [image["id"] for image in current["images"]] == [world["reference"]]
    assert len(backend.snapshots.content(before.id)["bible"]["characters"]) == 1


def test_summarize_changes_describes_differences_in_plain_language(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    issue = backend.reviews.add_issue(world["image"], "clothing", "high", "Sjaal is blauw")
    prompt = backend.prompts.create(project.id, "Scène 1", "tekst")
    old = backend.snapshots.export_current(project.id)
    assert summarize_changes(old, old) == []

    # Aangescherpt (statusregels): van concept direct naar "ter beoordeling" mag niet meer; een
    # project gaat eerst in productie. De samenvatting vergelijkt alleen begin en eind.
    backend.projects.update(project.id, status="in_production")
    backend.projects.update(project.id, status="in_review")
    backend.bible.update_entity(world["mila"], "Milla", {"clothing": "gele regenjas"})
    backend.bible.create_entity(project.id, "object", "Sterrenlamp")
    backend.bible.save_singleton(project.id, "style", {"medium": "aquarel"})
    backend.scenes.create(project.id, "De tuin")
    backend.prompts.set_status(backend.prompts.versions(prompt.id)[0].id, "approved")
    backend.images.set_status(world["image"], "selected")
    backend.images.set_archived(world["reference"], True)
    backend.reviews.set_issue_status(issue.id, "resolved")
    backend.reviews.add_review(world["image"], "approved")

    summary = "\n".join(summarize_changes(old, backend.snapshots.export_current(project.id)))
    for expected in (
        "status gewijzigd: “Concept” → “Ter beoordeling”",
        "Personage Milla: versie 1 → 2 (heette “Mila”)",
        "Object toegevoegd: Sterrenlamp",
        "Illustratiestijl ingevuld (versie 1)",
        "Scène toegevoegd: De tuin",
        "Prompt Scène 1: versie 1: Experimenteel → Goedgekeurd voor productie",
        "Kandidaat → Gekozen voor het boek",
        f"Afbeelding verwijderd of gearchiveerd: #{world['reference']}",
        "1 nieuwe beoordeling(en)",
        "Open → Opgelost",
    ):
        assert expected in summary
