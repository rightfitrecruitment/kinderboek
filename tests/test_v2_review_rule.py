""""Geen oordeel is stop" (Standaard V2, deel 7; ontwerp §17.7; pakket V2-OPM).

Een beeld komt alleen in een vrijgegeven boek of in de drukklare bestanden als zijn laatste beoordeling "Goedgekeurd"
is. Dat geldt voor elk gedrukt beeld (scène, kaft, gezinsportret) en voor elk boek, ook voor een oud boek met de vrije
vorm of de Master-indeling. Een review-PDF kan altijd: die is er juist om te kunnen oordelen.
"""

from __future__ import annotations

import io
from collections.abc import Callable

import pytest
import schema_rows as rows
from engine_helpers import (
    COVER_150,
    GATE_FINGERPRINT,
    SPREAD_150,
    TEST_ACTOR,
    TEST_REVIEWER,
    approve_book,
    approve_image,
    codes,
    core_approve,
    core_export,
    encoded,
    gate_parts,
    make_book,
    make_master_book,
    make_v2_book,
    master_artwork,
    picture,
    v2_artwork,
)
from PIL import Image

from kinderboek import engine
from kinderboek.core import Backend, Project
from kinderboek.core.books import ExportRefused
from kinderboek.core.models import ImageRecord
from kinderboek.core.qa import QAFinding
from kinderboek.engine.checks import ERROR, REVIEW_BLOCKING, blocks_output

Forms = dict[str, Callable[[Backend, Project], object]]
#: Een oud boek, een boek volgens de Master en een boek in Standaard V2: voor alle drie geldt dezelfde regel.
FORMS: Forms = {
    "vrij": lambda backend, project: make_book(backend, project, ["spread", "spread"]),
    "master": lambda backend, project: make_master_book(backend, project, ["Vera past.", "Pip slaapt."]),
    "v2": lambda backend, project: make_v2_book(backend, project),
}
#: Het proefbeeld voor een scène, in de vorm van het boek.
ARTWORK = {
    "vrij": lambda: picture(SPREAD_150, "#1F3B73"),
    "master": lambda: master_artwork(variant=1),
    "v2": lambda: v2_artwork(variant=1),
}


def fresh(data: bytes) -> bytes:
    """Hetzelfde proefbeeld met één ander punt in de hoek: een nieuw bestand, dat nog niemand heeft gezien."""
    image = Image.open(io.BytesIO(data)).convert("RGB")
    image.putpixel((image.width - 1, 0), (1, 2, 3))
    return encoded(image)


def swap(backend: Backend, project: Project, form: str, place: str) -> ImageRecord:
    """Zet op deze plek in het boek een nieuw beeld dat nog niemand heeft beoordeeld."""
    if place == "scene":
        scene = backend.scenes.list(project.id)[1]
        return backend.images.import_generated(
            project.id, fresh(ARTWORK[form]()), "nieuw.png", scene_id=scene.id, status="selected"
        )
    data = backend.books.get_layout(project.id).data
    new = fresh(picture(COVER_150, "#C0D0B0") if place == "cover" else v2_artwork(variant=2))
    image = backend.images.import_generated(project.id, new, f"{place}.png")
    backend.books.save_layout(project.id, {**data, place: {**data[place], "image_id": image.id}})
    return image


PLACES = [(form, place) for form in FORMS for place in ("scene", "cover")] + [("v2", "portrait")]
WHERE = {"scene": "Scène 2", "cover": "Omslag", "portrait": "Gezinsportret"}


def about_reviews(backend: Backend, project: Project) -> list:
    """De bevindingen over het oordeel, zonder die over de resolutie en de lengte van het boek."""
    return [item for item in engine.build_plan(backend, project.id).findings if item.code.startswith("image_review")]


@pytest.mark.parametrize(("form", "place"), PLACES)
def test_no_verdict_blocks_release_and_final(backend: Backend, project: Project, form: str, place: str) -> None:
    FORMS[form](backend, project)
    assert about_reviews(backend, project) == []  # alles is goedgekeurd
    image = swap(backend, project, form, place)

    (finding,) = about_reviews(backend, project)
    assert (finding.severity, finding.code) == (ERROR, "image_review_missing")
    assert finding.where.startswith(WHERE[place])
    assert finding.image_id == image.id  # hiermee opent het Lab precies dit beeld om te beoordelen
    assert "nog niet beoordeeld" in finding.message and "beoordeel het bij Beoordelen" in finding.message
    assert [blocks_output(finding, kind) for kind in ("review", "released", "final")] == [False, True, True]
    plan = engine.build_plan(backend, project.id)
    for kind in ("released", "final"):
        assert "image_review_missing" in codes(engine.output_blockers(backend, plan, kind))
        with pytest.raises(engine.ExportBlocked) as refusal:
            engine.export_output(backend, project.id, kind, is_mock=False, actor=TEST_ACTOR)
        assert "image_review_missing" in codes(refusal.value.findings)
    # Een mens kijkt en keurt goed: dan is er niets meer over te zeggen.
    approve_image(backend, image)
    assert about_reviews(backend, project) == []


@pytest.mark.parametrize(("form", "place"), PLACES)
def test_needs_changes_blocks(backend: Backend, project: Project, form: str, place: str) -> None:
    """"Aanpassen" was een waarschuwing en is nu ook stop: het beeld is dan nog niet goed."""
    FORMS[form](backend, project)
    image = swap(backend, project, form, place)
    approve_image(backend, image)
    review = backend.reviews.add_review(image.id, "needs_changes", reviewer=TEST_REVIEWER)

    (finding,) = about_reviews(backend, project)
    assert (finding.severity, finding.code) == (ERROR, "image_review_needs_changes")
    assert finding.where.startswith(WHERE[place]) and f"#{review.id}" in finding.message
    assert finding.image_id == image.id
    assert [blocks_output(finding, kind) for kind in ("review", "released", "final")] == [False, True, True]
    with pytest.raises(engine.ExportBlocked) as refusal:
        engine.export_output(backend, project.id, "released", is_mock=False, actor=TEST_ACTOR)
    assert "image_review_needs_changes" in codes(refusal.value.findings)
    # Alleen het laatste oordeel telt.
    approve_image(backend, image)
    assert about_reviews(backend, project) == []


@pytest.mark.parametrize("form", FORMS)
def test_review_pdf_stays_possible(backend: Backend, project: Project, form: str) -> None:
    """Zonder oordeel, met "Aanpassen" en met een afkeuring komt er een review-PDF, met de beelden er gewoon in."""
    FORMS[form](backend, project)
    scene = swap(backend, project, form, "scene")
    cover = swap(backend, project, form, "cover")
    export = engine.export_output(backend, project.id, "review", is_mock=False, actor=TEST_ACTOR)
    assert export.manifest["scenes"][1]["image_id"] == scene.id and export.manifest["cover"]["image_id"] == cover.id

    backend.reviews.add_review(scene.id, "needs_changes", reviewer=TEST_REVIEWER)
    backend.reviews.add_review(cover.id, "rejected", reviewer=TEST_REVIEWER)
    assert {item.code for item in about_reviews(backend, project)} == {"image_review_needs_changes", "image_review_rejected"}
    again = engine.export_output(backend, project.id, "review", is_mock=False, actor=TEST_ACTOR)
    assert again.id > export.id
    assert not {"image_review_missing", "image_review_needs_changes", "image_review_rejected"} & REVIEW_BLOCKING


def gate_reviews(backend: Backend, project: Project, kind: str) -> list[str]:
    """Wat de poort van de kern over de oordelen zegt, zonder de engine."""
    parts = gate_parts(backend, project.id, kind=kind, fingerprint=GATE_FINGERPRINT)
    try:
        core_export(backend, project.id, kind=kind, manifest=parts["manifest"], fingerprint=GATE_FINGERPRINT)
    except ExportRefused as refusal:
        return sorted(reason["code"] for reason in refusal.reasons if reason["code"].startswith("image_"))
    return []


@pytest.mark.parametrize("form", FORMS)
def test_core_gate_and_engine_agree(backend: Backend, project: Project, form: str) -> None:
    """Dezelfde regel op twee plekken: wat de engine tegenhoudt, houdt de poort van de kern ook tegen, en andersom."""
    FORMS[form](backend, project)
    places = [place for own_form, place in PLACES if own_form == form]
    images = {place: swap(backend, project, form, place) for place in places}
    # De poort vraagt een goedkeuring van het boek; die van een mens staat los van de oordelen over de beelden.
    core_approve(backend, project.id)

    def both(kind: str) -> list[str]:
        plan = engine.build_plan(backend, project.id)
        of_engine = sorted(
            item.code for item in engine.output_blockers(backend, plan, kind) if item.code.startswith("image_")
        )
        assert gate_reviews(backend, project, kind) == of_engine
        return of_engine

    assert both("review") == []
    assert both("released") == both("final") == ["image_review_missing"] * len(places)
    for verdict, code in (("needs_changes", "image_review_needs_changes"), ("rejected", "image_review_rejected")):
        for image in images.values():
            backend.reviews.add_review(image.id, verdict, reviewer=TEST_REVIEWER)
        assert both("released") == both("final") == [code] * len(places)
        assert both("review") == []
    for image in images.values():
        approve_image(backend, image)
    assert both("released") == both("final") == both("review") == []


def test_an_approval_by_the_engine_counts_as_a_verdict(backend: Backend, project: Project) -> None:
    """Besluit O-10: een goedkeurende controle van de engine (``engine:...``) is ook een oordeel."""
    make_v2_book(backend, project)
    plate, portrait = swap(backend, project, "v2", "scene"), swap(backend, project, "v2", "portrait")
    assert codes(about_reviews(backend, project)) == ["image_review_missing"] * 2
    with backend.db.write() as conn:
        run = rows.running_chain(conn, project.id).run_id

    def controlled(image: ImageRecord, outcome: str, **changes) -> None:
        finding = QAFinding(
            rule_id="VQA-TEXTZONE", rule_version="1", level="individual", target_type="image", outcome=outcome,
            image_id=image.id, basis="deterministic", is_mock=False, **changes,
        )
        backend.qa.record_results(project.id, run, [finding], reviewer=rows.RUNNER)

    controlled(portrait, "pass")
    (review,) = backend.reviews.list_reviews(portrait.id)
    assert (review.verdict, review.reviewer) == ("approved", rows.RUNNER) and review.reviewer.startswith("engine:")
    # Een controle die niet kon worden uitgevoerd, oordeelt niet: daar blijft het stop.
    controlled(plate, "not_executable", reason="Het beeld kon niet worden gemeten")
    assert [(item.code, item.where) for item in about_reviews(backend, project)] == [
        ("image_review_missing", "Scène 2: Plaat 2")
    ]


def test_a_copy_of_an_approved_picture_needs_its_own_verdict(backend: Backend, project: Project) -> None:
    """Een oordeel hoort bij één beeld. Hetzelfde bestand als kaft is een ander gebruik en vraagt een eigen oordeel."""
    make_v2_book(backend, project)
    data = backend.books.get_layout(project.id).data
    approved = backend.images.get(data["cover"]["image_id"])
    copy = backend.images.import_reference(project.id, backend.images.path(approved).read_bytes(), "kopie.png")
    assert copy.sha256 == approved.sha256
    backend.books.save_layout(project.id, {**data, "cover": {**data["cover"], "image_id": copy.id}})
    assert [(item.code, item.where) for item in about_reviews(backend, project)] == [("image_review_missing", "Omslag")]


def test_a_released_book_needs_every_verdict_and_an_approval(backend: Backend, project: Project) -> None:
    """De hele weg: alles goedgekeurd, het boek goedgekeurd, vrijgegeven; daarna één nieuw beeld, en het is weer stop.

    Het nieuwe beeld is een referentie van het project: zo legt de engine het gezinsportret straks vast (ontwerp §17.5)."""
    make_v2_book(backend, project)
    approve_book(backend, project.id)
    released = engine.export_output(backend, project.id, "released", is_mock=False, actor=TEST_ACTOR)
    final = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert (released.kind, final.kind) == ("released", "final") and final.manifest["page_count"] == 24
    data = backend.books.get_layout(project.id).data
    reference = backend.images.import_reference(project.id, v2_artwork(variant=9), "portret.png")
    backend.books.save_layout(project.id, {**data, "portrait": {**data["portrait"], "image_id": reference.id}})
    with pytest.raises(engine.ExportBlocked) as refusal:
        engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert set(codes(refusal.value.findings)) == {"image_review_missing", "approval_missing"}
    approve_image(backend, reference)
    approve_book(backend, project.id)
    newest = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert newest.id > final.id and newest.manifest["portrait"]["image_id"] == reference.id


def test_two_books_do_not_share_their_verdicts(backend: Backend, project: Project) -> None:
    """Hetzelfde bestand in twee projecten: een oordeel in het ene boek zegt niets over het andere."""
    make_v2_book(backend, project)
    other = backend.projects.create("Emma")
    make_v2_book(backend, other, confirm=False)
    mine, theirs = swap(backend, project, "v2", "scene"), swap(backend, other, "v2", "scene")
    assert mine.sha256 == theirs.sha256
    approve_image(backend, theirs)
    assert codes(about_reviews(backend, project)) == ["image_review_missing"]
    assert about_reviews(backend, other) == []
