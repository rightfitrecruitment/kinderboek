"""Het voorbeeldboek in Standaard V2 (``python -m kinderboek.demo_v2``, pakket V2-OPM).

De tekst is letterlijk die van deel 9 van docs/STANDAARD-V2.md; de platen zijn proefbeelden die de code zelf tekent. Of het
boek mooi is, zegt geen test: daarvoor moet iemand ernaar kijken.
"""

from __future__ import annotations

import io
import re
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from engine_helpers import TEST_ACTOR, approve_book, codes, confirm_spec
from PIL import Image
from pypdf import PdfReader

from kinderboek import demo_v2, engine
from kinderboek.core import Backend
from kinderboek.core.taxonomy import V2_FOLD_ZONE, V2_PAPER_COLOR
from kinderboek.engine.checks import blocks_output
from kinderboek.engine.layout import search_cutouts
from kinderboek.services.testing import no_network

STANDARD = (Path(__file__).parents[1] / "docs" / "STANDAARD-V2.md").read_text(encoding="utf-8")
CHAPTER = STANDARD.split("## Deel 9 ")[1].split("\n## Deel 10 ")[0]
PAPER = np.array([0xFD, 0xEB, 0xD4])


@pytest.fixture(scope="module")
def demo(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    backend = Backend(tmp_path_factory.mktemp("demo") / "data")
    with no_network():
        project = demo_v2.create_demo_v2(backend, dpi=150)
    confirm_spec(backend)
    plan = engine.build_plan(backend, project.id)
    images = [item.image for item in plan.book.scenes]
    return SimpleNamespace(
        backend=backend, project=project, plan=plan, plates=images, portrait=plan.book.portrait_image,
        cover=plan.book.cover_image,
        pixels={
            image.id: np.asarray(Image.open(io.BytesIO(backend.images.path(image).read_bytes())).convert("RGB")).astype(int)
            for image in (*images, plan.book.portrait_image, plan.book.cover_image)
        },
    )


def test_demo_book_is_complete(demo: SimpleNamespace) -> None:
    """24 pagina's, niets ontbreekt, elke tekst staat er letterlijk in, en alle drie de soorten uitvoer kunnen."""
    backend, plan = demo.backend, demo.plan
    assert plan.page_count == 24 and plan.book.is_v2 and not plan.is_mock
    assert [item for item in plan.findings if item.blocking] == []
    assert set(codes(plan.findings)) == {"image_below_target_resolution"}  # hier getekend op 150 ppi, het minimum
    assert [text for text in demo_v2.STORY] == [item.scene.story_text for item in plan.book.scenes]

    review = approve_book(backend, demo.project.id)
    released = engine.export_output(backend, demo.project.id, "released", is_mock=False, actor=TEST_ACTOR)
    final = engine.export_final(backend, demo.project.id, actor=TEST_ACTOR)
    assert [export.kind for export in (review, released, final)] == ["review", "released", "final"]
    pdf = backend.books.read_export(final, "interior")
    assert engine.check_exact_text(plan, pdf) == []
    pages = [" ".join((page.extract_text() or "").split()) for page in PdfReader(io.BytesIO(pdf)).pages]
    assert len(pages) == 24
    assert demo_v2.BOOK_TITLE in pages[0]
    assert pages[1] == "Voor Lucas. Bij ons pas jij altijd. mami, Lucas, Beer en mama"
    for number, story in enumerate(demo_v2.STORY):
        assert pages[3 + 2 * number] == " ".join(story.split())
    assert pages[19] == "Zoek mee " + " ".join(f"{n} {text}" for n, (text, *_rest) in enumerate(demo_v2.SEARCH, start=1))
    assert pages[21] == " ".join(("Samen praten", *demo_v2.QUESTIONS))
    assert pages[22] == demo_v2.DRAWING_PROMPT
    assert pages[23] == " ".join(demo_v2.COLOPHON.split())


def test_the_loud_and_whispered_words_are_in_the_text(demo: SimpleNamespace) -> None:
    sizes = {}
    for number in range(1, 9):
        (story,) = [text for text in demo.plan.interior.pages[1 + 2 * number].texts if text.role == "story"]
        for line in story.lines:
            for run in line.runs:
                sizes.setdefault((number, run.size_pt), []).append(run.text.strip())
    assert sizes[1, 30.0] == ["BOEM!"] and sizes[5, 30.0] == ["BOINK!"]
    assert " ".join(sizes[8, 19.0]) == "‘De baby,’ fluistert mama. ‘Wat zou die willen?’ ‘Ik ook,’ fluistert Lucas."
    assert {size for _number, size in sizes} == {19.0, 21.4, 30.0}


def test_the_story_is_literally_the_one_in_the_standard() -> None:
    """De code verzint of verbetert geen verhaaltekst: deel 9 van de standaard, woord voor woord."""
    for number, story in enumerate(demo_v2.STORY, start=1):
        assert f"**{number}** " + story.replace("\n", "\\\n") + "\n" in CHAPTER, number
    assert len(re.findall(r"^\*\*\d\*\* ", CHAPTER, re.MULTILINE)) == len(demo_v2.STORY) == 8
    for number, (_title, room, sight) in enumerate(demo_v2.PLATES, start=1):
        assert f"| {number} | {room} | {sight} |" in CHAPTER, number
    assert demo_v2.BOOK_TITLE in CHAPTER
    for words in demo_v2.EMPHASIS.values():
        assert all(any(item["text"] in story for story in demo_v2.STORY) for item in words)


def test_the_pictures_look_like_real_plates_but_say_what_they_are(demo: SimpleNamespace) -> None:
    """2 op 1, links helemaal papier, en bij elk beeld staat dat het een proefbeeld van de code is."""
    for image in (*demo.plates, demo.portrait):
        pixels = demo.pixels[image.id]
        height, width = pixels.shape[:2]
        assert width == 2 * height == 2552
        assert (pixels[:, : round(0.31 * width)] == PAPER).all()
        assert (np.abs(pixels - PAPER).max(axis=-1) > 12).mean() > 0.40  # rechts staat er wel iets
    for image in (*demo.plates, demo.portrait, demo.cover):
        assert "geen AI" in image.notes and image.generator == demo_v2.PLACEHOLDER_SOURCE
        (review,) = demo.backend.reviews.list_reviews(image.id)
        assert review.reviewer == demo_v2.DEMO_REVIEWER and review.notes == demo_v2.DEMO_REVIEW_NOTE
    assert len({image.sha256 for image in (*demo.plates, demo.portrait, demo.cover)}) == 10
    assert "geen AI" in demo.project.description and "verzonnen" in demo.project.description
    assert "niet door kunstmatige intelligentie" in demo_v2.COLOPHON and V2_PAPER_COLOR == "#FDEBD4"


def test_every_thing_to_search_is_really_in_its_circle(demo: SimpleNamespace) -> None:
    """Elke cirkel laat vooral tekening zien, op de gekozen plek (nergens verschoven), en nooit iets uit de lege kant."""
    cutouts = search_cutouts(demo.plan.book)
    assert len(cutouts) == 5 and "search_cutout_moved" not in codes(demo.plan.findings)
    for cutout in cutouts:
        pixels = demo.pixels[cutout.image.id]
        height, width = pixels.shape[:2]
        left, top, right, bottom = cutout.region
        part = pixels[round(top * height) : round(bottom * height), round(left * width) : round(right * width)]
        rows, columns = np.mgrid[-1 : 1 : part.shape[0] * 1j, -1 : 1 : part.shape[1] * 1j]
        inside = rows**2 + columns**2 <= 1
        assert (np.abs(part - PAPER).max(axis=-1) > 12)[inside].mean() > 0.6


def test_no_face_in_the_fold(demo: SimpleNamespace) -> None:
    """De proefplaten houden zich aan de strook rond de vouw: daar staat geen huidskleur (dus geen gezicht of hand)."""
    skin = np.array([int(demo_v2.SKIN[index : index + 2], 16) for index in (1, 3, 5)])
    for image in (*demo.plates, demo.portrait):
        pixels = demo.pixels[image.id]
        width = pixels.shape[1]
        fold = pixels[:, round(V2_FOLD_ZONE[0] / 100 * width) : round(V2_FOLD_ZONE[1] / 100 * width)]
        assert not (np.abs(fold - skin).max(axis=-1) < 4).any(), image.title


def test_the_command_makes_a_review_pdf_in_the_given_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``python -m kinderboek.demo_v2 --data-dir ...``: twee keer = twee projecten, en de tweede verandert de eerste niet."""
    monkeypatch.setattr(demo_v2, "create_demo_v2", partial(demo_v2.create_demo_v2, dpi=60))  # klein: dit gaat snel
    monkeypatch.setenv("KINDERBOEK_DATA_DIR", str(tmp_path / "gewone-map"))
    folder = tmp_path / "proefmap"
    with no_network():
        demo_v2.main(["--data-dir", str(folder)])
        first = capsys.readouterr().out
        demo_v2.main(["--data-dir", str(folder)])
    second = capsys.readouterr().out
    assert "geen AI" in first and "nog niet beoordeeld" in first
    assert not (tmp_path / "gewone-map").exists()

    paths = [Path(re.search(r"^Review-PDF: (.+)$", text, re.MULTILINE)[1]) for text in (first, second)]
    backend = Backend(folder)
    projects = backend.projects.list()
    assert len(projects) == 2 and backend.check_integrity() == []
    for path in paths:
        assert folder in path.parents and len(PdfReader(path).pages) == 25  # de kaft en 24 pagina's
    plans = [engine.build_plan(backend, project.id) for project in projects]
    assert plans[0].fingerprint != plans[1].fingerprint
    for plan in plans:  # wat er nog mist, is de bevestiging van de maten; en deze beelden zijn te klein getekend
        assert {item.code for item in plan.findings if blocks_output(item, "review")} == set()
        assert {item.code for item in plan.findings if item.blocking} == {"spec_unconfirmed", "image_low_resolution"}
