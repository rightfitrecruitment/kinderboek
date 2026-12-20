"""Tests voor de drie soorten uitvoer van het boek (pakket L2, ontwerp §3.4 en N1-N12).

- de **review-PDF** (``review``): kaft en binnenwerk in leesvolgorde, elke pagina op het afgewerkte formaat;
  zonder bevestigde maten en zonder goedkeuring, om het boek te kunnen lezen en beoordelen;
- het **vrijgegeven boek** (``released``): hetzelfde, maar alleen met een geldige goedkeuring van precies
  deze versie van het boek (de vingerafdruk, ``plan.fingerprint``);
- de **drukklare bestanden** (``final``): binnenwerk en omslag voor de drukker; bevestigde maten, een
  goedkeuring, een aantal pagina's dat de drukker maakt, geen mockinhoud en geen meldingen.

De illustraties zijn zelfgemaakte proefbeelden (effen kleuren): ze zeggen iets over de opmaak, niets over
beeldkwaliteit. De beelden met ``generator`` "mock:..." in deze tests zijn gesimuleerd (een mock), geen echte
AI-uitvoer.
"""

from __future__ import annotations

import dataclasses
import inspect

import pytest
from engine_helpers import (
    NOT_SQUARE,
    PAGE_150,
    SPREAD_150,
    STORY,
    TEST_ACTOR,
    TEST_REVIEWER,
    add_scene,
    allow_small_books,
    approve_book,
    codes,
    confirm_spec,
    make_book,
    make_master_book,
    master_artwork,
    picture,
    set_layout,
)

from kinderboek import engine
from kinderboek.core import Backend, Project, ValidationError
from kinderboek.core.taxonomy import MOCK_BANNER_TEXT, NO_COVER_TEXT
from kinderboek.engine.pdf import inspect_pdf, page_texts
from kinderboek.engine.printspec import DEFAULT_SPEC

NOTICE = "Gemaakt met voorlopige standaarden"
CHANGES = [{"target_type": "general", "target_id": None, "comment": "De vos mag groter."}]


def output(backend: Backend, project: Project, kind: str, **options) -> object:
    """Eén uitvoer langs de gewone weg (de engine), door de fictieve tester."""
    return engine.export_output(backend, project.id, kind, is_mock=options.pop("is_mock", False), actor=TEST_ACTOR, **options)


def blocked_codes(backend: Backend, project: Project, kind: str, **options) -> list[str]:
    """Probeer een uitvoer; die moet worden tegengehouden. Geeft de codes van de redenen."""
    before = len(backend.books.list_exports(project.id, include_archived=True))
    with pytest.raises(engine.ExportBlocked) as refusal:
        output(backend, project, kind, **options)
    attempt = refusal.value.attempt
    assert (attempt.status, attempt.kind) == ("blocked", kind)
    assert len(backend.books.list_exports(project.id, include_archived=True)) == before
    return [finding.code for finding in refusal.value.findings]


def rewrite(backend: Backend, scene, story_text: str) -> None:
    """Een nieuwe versie van de verhaaltekst van een scène (de rest blijft zoals hij was)."""
    backend.scenes.update(scene.id, scene.title, story_text, scene.illustration_brief, scene.entity_ids)


def sizes(pdf: bytes) -> list[tuple[float, float]]:
    return [(round(width, 1), round(height, 1)) for width, height in inspect_pdf(pdf).page_sizes_mm]


def mock_scene(backend: Backend, project: Project) -> None:
    """Een scène met een beeld van een mock (gesimuleerd): ``generator`` begint met "mock:"."""
    scene = backend.scenes.create(project.id, "Gesimuleerde scène", story_text=STORY)
    image = backend.images.import_generated(
        project.id, picture(PAGE_150, "#3A5F8A"), "mock.png", scene_id=scene.id, generator="mock:painter"
    )
    backend.images.set_status(image.id, "selected")
    settings, _saved = engine.current_settings(backend, project.id)
    settings["scenes"][str(scene.id)] = {**settings["scenes"][str(scene.id)], "template": "page"}
    backend.books.save_layout(project.id, settings)


# ---------------------------------------------------------------------- review-PDF


@pytest.mark.parametrize(
    ("variant", "trim"),
    [("portal", (210.0, 210.0)), ("niet-vierkant", (210.0, 210.0)), ("lager-dan-breed", (210.0, 200.0))],
)
def test_review_without_confirmed_dimensions(
    backend: Backend, project: Project, monkeypatch, variant: str, trim: tuple[float, float]
) -> None:
    """Een review-PDF kan altijd zodra er verhaal is: zonder bevestigde maten, zonder goedkeuring, onder het minimum.

    Elke pagina heeft het afgewerkte formaat (zonder afloop). "niet-vierkant": een PDF-pagina van 220 mm breed
    (5 mm afloop opzij), het boek blijft 210 × 210. "lager-dan-breed": een boek van 210 × 200 mm; zou de code
    breedte en hoogte verwisselen, dan valt dat hier op.
    """
    if variant == "lager-dan-breed":
        from kinderboek.engine import printspec

        monkeypatch.setattr(
            printspec,
            "DEFAULT_SPEC",
            dataclasses.replace(printspec.DEFAULT_SPEC, trim_height_mm=200.0, page_height_mm=206.0),
        )
    make_book(backend, project, ["spread"], confirm=False)
    if variant == "niet-vierkant":
        backend.books.save_print_spec(DEFAULT_SPEC.product_id, NOT_SQUARE, confirmed=False)
    plan = engine.build_plan(backend, project.id)
    assert {"spec_unconfirmed", "page_count_below_minimum"} <= set(codes(plan.errors))

    review = output(backend, project, "review")

    assert (review.kind, review.fingerprint, review.page_count) == ("review", plan.fingerprint, plan.page_count)
    book = backend.books.read_export(review, "interior")
    cover = backend.books.read_export(review, "cover")
    # De kaft en daarna elke pagina van het binnenwerk, allemaal op het afgewerkte formaat (zonder afloop).
    assert (plan.book.spec.trim_width_mm, plan.book.spec.trim_height_mm) == trim
    assert sizes(book) == [trim] * (plan.page_count + 1)
    assert sizes(cover) == [trim]
    assert review.manifest["print_spec"]["dimensions_confirmed"] is False
    assert review.manifest["warnings"] and all("print_blocking" in item for item in review.manifest["warnings"])
    assert backend.books.get_export_attempt(review.attempt_id).status == "completed"
    assert backend.projects.events(project.id)[0].action == "book.output_exported"
    # Vrijgeven en drukklaar wachten nog. (Bij de pagina van 220 mm is het proefbeeld van 150 DPI bovendien te
    # klein voor de bredere afloop: image_low_resolution, terecht.)
    assert "approval_missing" in blocked_codes(backend, project, "released")
    assert {"spec_unconfirmed", "page_count_below_minimum", "approval_missing"} <= set(
        blocked_codes(backend, project, "final")
    )


def test_review_pdf_is_the_cover_then_every_page_in_reading_order(backend: Backend, project: Project) -> None:
    """De tekst van elke pagina staat in de volgorde van het boek in de review-PDF (gelezen met pypdf)."""
    make_book(backend, project, ["spread", "page"], title="Mila en de ster", closing_text="Einde.")
    plan = engine.build_plan(backend, project.id)
    review = output(backend, project, "review")
    texts = page_texts(backend.books.read_export(review, "interior"))

    # Titel, dubbele pagina, pagina, een lege pagina (een even aantal), slot: 6 pagina's, en de kaft ervoor.
    assert (plan.page_count, len(texts)) == (6, 7)
    assert [page.kind for page in plan.interior.pages] == ["title", "scene", "scene", "scene", "blank", "closing"]
    assert "Mila en de ster" in texts[0]  # de kaft (de voorkant)
    assert "Mila en de ster" in texts[1]  # de titelpagina
    story = " ".join(STORY.split())
    assert story in " ".join(" ".join(texts[2:4]).split())  # de dubbele pagina (binnenwerk 2-3)
    assert story in " ".join(texts[4].split())  # de pagina van scène 2 (binnenwerk 4)
    assert texts[5].strip() == ""  # de lege pagina
    assert " ".join(texts[-1].split()) == "Einde."
    assert engine.check_exact_text(plan, backend.books.read_export(review, "interior")) == []


# ---------------------------------------------------------------- vrijgegeven boek


def test_released_needs_valid_approval(backend: Backend, project: Project) -> None:
    """Vrijgeven: alleen als de NIEUWSTE beoordeling een goedkeuring is van precies deze versie."""
    scenes = make_book(backend, project, ["spread"], confirm=False)  # maten en paginaminimum tellen hier niet
    assert blocked_codes(backend, project, "released") == ["approval_missing"]

    review = output(backend, project, "review")
    backend.books.record_review(project.id, "changes_requested", review.fingerprint, TEST_REVIEWER, CHANGES)
    assert blocked_codes(backend, project, "released") == ["approval_missing"]

    backend.books.record_review(project.id, "approved", review.fingerprint, TEST_REVIEWER)
    released = output(backend, project, "released")
    assert (released.kind, released.fingerprint) == ("released", review.fingerprint)
    assert backend.projects.events(project.id)[0].action == "book.output_exported"

    # Het boek verandert (één woord): de goedkeuring hoort bij de vorige versie.
    rewrite(backend, scenes[0], STORY + " Toen viel ze in slaap.")
    assert engine.build_plan(backend, project.id).fingerprint != review.fingerprint
    (finding,) = [item for item in engine.output_blockers(backend, engine.build_plan(backend, project.id), "released")]
    assert finding.code == "approval_missing"
    assert "is van een andere versie" in finding.message
    assert blocked_codes(backend, project, "released") == ["approval_missing"]


def test_released_needs_the_cover_and_an_unblocked_book(backend: Backend, project: Project) -> None:
    """Vrijgeven wacht op elke blokkerende fout, behalve op wat alleen de drukker aangaat (N3, N4)."""
    make_book(backend, project, ["spread"], confirm=False)
    settings, _saved = engine.current_settings(backend, project.id)
    backend.books.save_layout(project.id, {**settings, "cover": {**settings["cover"], "image_id": None}})
    approve_book(backend, project.id)
    assert blocked_codes(backend, project, "released") == ["cover_image_missing"]


# ------------------------------------------------------------ drukklare bestanden


def test_final_needs_confirmation_and_approval(backend: Backend, project: Project, monkeypatch) -> None:
    """GEH-G-5: drukklaar vraagt bevestigde maten én een geldige goedkeuring; zonder beide geen export."""
    allow_small_books(monkeypatch)  # het paginaminimum heeft een eigen test
    make_book(backend, project, ["spread"], confirm=False)
    assert set(blocked_codes(backend, project, "final")) == {"spec_unconfirmed", "approval_missing"}

    approve_book(backend, project.id)  # goedgekeurd, maar de maten zijn nog niet bevestigd
    assert blocked_codes(backend, project, "final") == ["spec_unconfirmed"]

    confirm_spec(backend)
    final = output(backend, project, "final")
    assert (final.kind, final.manifest["is_mock"], final.manifest["notices"]) == ("final", False, [])
    assert backend.projects.events(project.id)[0].action == "book.exported"
    assert backend.check_integrity() == []

    # Een nieuwere beoordeling die om wijzigingen vraagt, maakt de goedkeuring ongeldig.
    backend.books.record_review(project.id, "changes_requested", final.fingerprint, TEST_REVIEWER, CHANGES)
    assert blocked_codes(backend, project, "final") == ["approval_missing"]


def test_final_refuses_mock_generator(backend: Backend, project: Project, monkeypatch) -> None:
    """N5: van mockinhoud komen nooit drukklare bestanden, ook niet als de aanroeper "mock" zegt."""
    allow_small_books(monkeypatch)
    make_book(backend, project, ["spread"])
    mock_scene(backend, project)
    review = output(backend, project, "review", is_mock=True)
    backend.books.record_review(project.id, "approved", review.fingerprint, TEST_REVIEWER)

    assert "mock_final" in blocked_codes(backend, project, "final", is_mock=True)
    assert {"mock_final", "mock_not_declared"} <= set(blocked_codes(backend, project, "final"))
    # Ook een boek zonder mockbeeld wordt geen drukklaar boek als de productie zelf mock was.
    plain = backend.projects.create("Zonder mockbeeld (fictief)")
    make_book(backend, plain, ["spread"])
    approve_book(backend, plain.id)
    assert blocked_codes(backend, plain, "final", is_mock=True) == ["mock_final"]


def test_page_minimum_blocks_only_final(backend: Backend, project: Project) -> None:
    """N4: het boek volgt de inhoud; onder het minimum van de drukker wachten alleen de drukklare bestanden."""
    make_book(backend, project, ["spread"], closing_text="Einde.")
    plan = engine.build_plan(backend, project.id)
    assert plan.page_count == 4  # titel, één dubbele pagina, slot: nooit aangevuld met lege pagina's
    assert [page.kind for page in plan.interior.pages] == ["title", "scene", "scene", "closing"]
    (minimum,) = [finding for finding in plan.errors if finding.code == "page_count_below_minimum"]
    assert "Het boek heeft 4 pagina's; de drukker maakt dit product vanaf 24 pagina's" in minimum.message
    assert "Er worden geen" in minimum.message  # geen opvulpagina's, en wat je wél kunt doen
    assert not engine.blocks_output(minimum, "review") and not engine.blocks_output(minimum, "released")

    review = output(backend, project, "review")
    assert review.manifest["page_plan"]["below_printer_minimum"] is True
    backend.books.record_review(project.id, "approved", review.fingerprint, TEST_REVIEWER)
    assert output(backend, project, "released").page_count == 4
    assert blocked_codes(backend, project, "final") == ["page_count_below_minimum"]


def test_page_count_the_printer_cannot_make_blocks_only_final(backend: Backend, project: Project, monkeypatch) -> None:
    """Een aantal pagina's dat niet in de stappen van de drukker valt: uitleg en keuzes, alleen drukklaar wacht."""
    from kinderboek.engine import printspec

    monkeypatch.setattr(printspec, "DEFAULT_SPEC", dataclasses.replace(printspec.DEFAULT_SPEC, min_pages=4, page_step=4))
    make_book(backend, project, ["spread"], closing_text="Einde.", dedication="Voor Mila")  # 4 pagina's: past
    assert "page_count_invalid" not in codes(engine.build_plan(backend, project.id).findings)
    scenes = backend.scenes.list(project.id)
    extra, _image = add_scene(backend, project, "Extra", STORY, size=PAGE_150, color="#5B3A7A")
    settings, _saved = engine.current_settings(backend, project.id)
    settings["scenes"][str(extra.id)] = {**settings["scenes"][str(extra.id)], "template": "page"}
    backend.books.save_layout(project.id, settings)
    plan = engine.build_plan(backend, project.id)
    assert (len(scenes), plan.page_count) == (1, 6)
    (invalid,) = [finding for finding in plan.errors if finding.code == "page_count_invalid"]
    assert "in stappen van 4" in invalid.message
    approve_book(backend, project.id)
    assert output(backend, project, "released").page_count == 6
    assert blocked_codes(backend, project, "final") == ["page_count_invalid"]


def test_fingerprint_ignores_confirmation(backend: Backend, project: Project, monkeypatch) -> None:
    """N2: maten bevestigen na een goedkeuring maakt die niet ongeldig; een andere maat wél."""
    allow_small_books(monkeypatch)
    make_book(backend, project, ["spread"], confirm=False)
    before = engine.build_plan(backend, project.id).fingerprint
    review = approve_book(backend, project.id)

    confirm_spec(backend)  # dezelfde maten, nu door een mens bevestigd
    after = engine.build_plan(backend, project.id)
    assert after.book.spec.dimensions_confirmed
    assert after.fingerprint == before == review.fingerprint
    assert output(backend, project, "final").fingerprint == review.fingerprint

    confirm_spec(backend, **NOT_SQUARE)  # een andere maat: een ander boek
    assert engine.build_plan(backend, project.id).fingerprint != before
    assert "approval_missing" in blocked_codes(backend, project, "final")


# ------------------------------------------------------------------- de kaft (N3)


def test_no_cover_fallback_placeholder(backend: Backend, project: Project) -> None:
    """Zonder gekozen kaft geen illustratie uit het boek als kaft; de review-PDF toont de plaatshouder."""
    _scene, _image = add_scene(backend, project, size=SPREAD_150)
    plan = engine.build_plan(backend, project.id)
    assert plan.book.cover_image is None
    (missing,) = [finding for finding in plan.errors if finding.code == "cover_image_missing"]
    assert "Er is nog geen kaft gekozen" in missing.message

    review = output(backend, project, "review")
    book = backend.books.read_export(review, "interior")
    first = page_texts(book)[0]
    assert NO_COVER_TEXT in " ".join(first.split())
    assert review.manifest["cover"]["image_id"] is None
    (front, *_rest) = engine.reading_pages(plan)
    assert front.images == ()  # niets van de illustraties op de plaats van de kaft
    assert {placed.role for placed in front.texts} >= {"placeholder"}
    approve = backend.books.record_review(project.id, "approved", review.fingerprint, TEST_REVIEWER)
    assert approve.decision == "approved"
    assert "cover_image_missing" in blocked_codes(backend, project, "released")
    assert "cover_image_missing" in blocked_codes(backend, project, "final")


def test_cover_title_is_set_deterministically_in_the_letter_of_the_book(backend: Backend, project: Project) -> None:
    """De titel op de kaft: altijd dezelfde opmaak bij dezelfde invoer, in de letter van de Master, als tekstlaag."""
    make_master_book(backend, project, [STORY], title="Vera en de vos", artwork=master_artwork())
    first = engine.build_plan(backend, project.id)
    again = engine.build_plan(backend, project.id)
    assert first.cover == again.cover
    front = engine.reading_pages(first)[0]
    titles = [placed for placed in front.texts if placed.role == "title"]
    assert titles and titles[0].style.font == "eb_garamond-bold"
    assert [line.text for line in titles[0].lines] == ["Vera en de vos"]
    # Nooit in het beeld gebakken: de kaftpagina heeft het beeld en daarboven de tekst als aparte laag.
    assert front.images and all(image.image.id == first.book.cover_image.id for image in front.images)


def test_cover_title_stands_in_the_title_zone_and_must_be_readable(backend: Backend, project: Project) -> None:
    """Cover Design Framework (VOORLOPIG): rustige titelruimte bovenaan (CV-03) en contrast rond de tekst (CV-07).

    De titel is gewone tekst bovenop het kaftbeeld (CV-09). Witte letters op een licht kaftbeeld zijn een
    blokkerende fout bij vrijgeven en drukklaar; donkere letters op hetzelfde beeld niet.
    """
    make_book(backend, project, ["spread"], title="Mila en de ster")
    light = backend.images.import_generated(project.id, picture((1365, 1500), "#F4EDE0"), "lichte-kaft.png")
    settings, _saved = engine.current_settings(backend, project.id)
    backend.books.save_layout(
        project.id, {**settings, "cover": {**settings["cover"], "image_id": light.id, "title_style": "light"}}
    )
    plan = engine.build_plan(backend, project.id)
    (title,) = [placed for placed in plan.cover.texts if placed.role == "title"]
    assert title.box.cy < plan.cover.height_mm / 2  # de titel staat bovenaan (title_place "top", de standaard)
    (low,) = [finding for finding in plan.errors if finding.code == "text_low_contrast"]
    assert (low.page, low.where) == (0, "Omslag")
    assert low.message.startswith("De titel is slecht leesbaar")
    assert engine.blocks_output(low, "released") and not engine.blocks_output(low, "review")

    backend.books.save_layout(
        project.id, {**settings, "cover": {**settings["cover"], "image_id": light.id, "title_style": "dark"}}
    )
    assert "text_low_contrast" not in codes(engine.build_plan(backend, project.id).findings)


# ------------------------------------------------------------- tekst, pogingen, mock


def test_exact_text_detects_changed_character(backend: Backend, project: Project) -> None:
    """``check_exact_text`` leest het PDF-bestand met pypdf en vindt één ander teken; regeleinden tellen niet."""
    scenes = make_book(backend, project, ["spread", "page"])
    plan = engine.build_plan(backend, project.id)
    pdf = engine.render_interior(backend, plan, quality="preview")
    assert engine.check_exact_text(plan, pdf) == []

    # Een andere lettergrootte zet de regels anders af, maar de tekst is dezelfde: geen verschil.
    settings, _saved = engine.current_settings(backend, project.id)
    backend.books.save_layout(project.id, {**settings, "font_size": 20})
    assert engine.check_exact_text(engine.build_plan(backend, project.id), pdf) == []

    # Eén teken anders in het boek (Mila -> Mira): het oude bestand klopt niet meer, met pagina en plek.
    rewrite(backend, scenes[1], STORY.replace("Mila", "Mira"))
    changed = engine.build_plan(backend, project.id)
    (difference,) = engine.check_exact_text(changed, pdf)
    assert (difference.code, difference.page, difference.scene_id) == ("text_mismatch", 4, scenes[1].id)
    assert "vanaf teken 3" in difference.message
    assert "Verwacht: “Mira loopt" in difference.message
    assert "in het bestand: “Mila loopt" in difference.message


def test_export_is_blocked_when_the_pdf_does_not_hold_the_text_letter_for_letter(
    backend: Backend, project: Project, monkeypatch
) -> None:
    """De controle zit in elke export: een PDF met één ander teken wordt niet vastgelegd (poging tegengehouden)."""
    make_book(backend, project, ["spread"])
    real = engine.book.render_reading

    def one_letter_off(backend_, plan, **options):
        other = dataclasses.replace(
            plan.book,
            scenes=tuple(
                dataclasses.replace(
                    item, scene=dataclasses.replace(item.scene, story_text=item.scene.story_text.replace("Pip", "Pop"))
                )
                for item in plan.book.scenes
            ),
        )
        interior = engine.layout.build_interior(other)
        return real(backend_, dataclasses.replace(plan, book=other, interior=interior), **options)

    monkeypatch.setattr(engine.book, "render_reading", one_letter_off)
    found = blocked_codes(backend, project, "review")
    assert "text_mismatch" in found
    assert backend.books.list_exports(project.id) == []


def test_check_exact_text_has_the_signature_of_the_design() -> None:
    """Ontwerp §4.4 is bindend: ``check_exact_text(plan, interior_pdf)``; E-BOOK en T14 roepen hem zo aan (F1)."""
    for function in (engine.check_exact_text, engine.book.check_exact_text):
        assert list(inspect.signature(function).parameters) == ["plan", "interior_pdf"]


@pytest.mark.parametrize(
    "options",
    [{}, {"is_mock": True}, {"notices": [NOTICE]}, {"is_mock": True, "notices": [NOTICE, "Nog een melding"]}],
    ids=["zonder-balk", "mock", "melding", "mock-en-twee-meldingen"],
)
def test_exact_text_recognises_the_band_of_a_review_pdf(
    backend: Backend, project: Project, monkeypatch, options: dict
) -> None:
    """Bevinding F1 (controle van L2): met twee argumenten, zoals het ontwerp hem geeft, gaf de gele balk (MOCK,
    meldingen) op elke pagina van een review-PDF een afwijking: zo zou elke mockproductie op de boekcontrole vastlopen.

    De balk wordt nu herkend. Een onveranderde review-PDF of een onveranderd vrijgegeven boek geeft niets; één ander
    teken in het boek wordt nog steeds gevonden, op de juiste pagina.
    """
    allow_small_books(monkeypatch)
    scenes = make_book(backend, project, ["spread", "page"], closing_text="Einde.")
    review = output(backend, project, "review", **options)
    plan = engine.build_plan(backend, project.id)
    pdf = backend.books.read_export(review, "interior")
    assert engine.check_exact_text(plan, pdf) == []
    backend.books.record_review(project.id, "approved", review.fingerprint, TEST_REVIEWER)
    released = output(backend, project, "released", **options)
    assert engine.check_exact_text(plan, backend.books.read_export(released, "interior")) == []

    # Eén teken anders in het boek (Mila -> Mira): alleen die pagina wijkt af; de balk erachter telt gewoon mee.
    rewrite(backend, scenes[1], STORY.replace("Mila", "Mira"))
    (difference,) = engine.check_exact_text(engine.build_plan(backend, project.id), pdf)
    assert (difference.code, difference.page, difference.scene_id) == ("text_mismatch", 4, scenes[1].id)
    assert "Pagina 5 van het PDF-bestand (Pagina 4" in difference.message
    assert "Verwacht: “Mira loopt" in difference.message and "in het bestand: “Mila loopt" in difference.message


def test_exact_text_finds_a_band_that_differs_and_a_mock_book_without_mock(
    backend: Backend, project: Project, monkeypatch
) -> None:
    """De balk moet op elke pagina dezelfde zijn, en een boek met mockinhoud moet "MOCK - geen echte productie" dragen.

    De PDF-bestanden hier zijn met de hand samengesteld (zo maakt ``export_output`` ze nooit): wat zou de controle
    zien als er iets mis was gegaan?
    """
    allow_small_books(monkeypatch)
    make_book(backend, project, ["spread", "page"])
    plan = engine.build_plan(backend, project.id)

    def drawn(pages) -> bytes:
        return engine.pdf.render_pdf(
            tuple(pages), backend.images.path, title="Proef", subject="Proef", max_dpi=72.0, jpeg_quality=60
        )

    # Op één pagina een andere (en langere) balk: de balk is wat de meeste pagina's dragen, dus alleen die ene
    # pagina wijkt af, niet alle andere.
    other = "Een andere en veel langere melding dan de gewone"
    pages = list(engine.reading_pages(plan, notices=[NOTICE]))
    pages[2] = engine.reading_pages(plan, notices=[other])[2]
    (difference,) = engine.check_exact_text(plan, drawn(pages))
    assert (difference.code, difference.page) == ("text_mismatch", pages[2].number)
    assert "Een andere en veel" in difference.message
    # Zonder balk op één pagina: ook dat is een afwijking op die pagina.
    pages[2] = engine.reading_pages(plan)[2]
    assert [(found.code, found.page) for found in engine.check_exact_text(plan, drawn(pages))] == [
        ("text_mismatch", pages[2].number)
    ]

    mock_scene(backend, project)
    mock = engine.build_plan(backend, project.id)
    assert mock.is_mock
    assert engine.check_exact_text(mock, drawn(engine.reading_pages(mock, notices=[NOTICE]))) == []
    for banners in ((), (NOTICE,)):
        pages = engine.layout.review_pages(mock.book, mock.interior, mock.cover, banners=banners)
        assert codes(engine.check_exact_text(mock, drawn(pages))) == ["mock_banner_missing"]
    # De drukklare bestanden hebben nooit een balk: daar is elke extra tekst een afwijking.
    interior = engine.render_interior(backend, plan, quality="preview")
    assert engine.check_exact_text(plan, interior) == []


def test_blocked_attempt_recorded(backend: Backend, project: Project) -> None:
    """N6: elke poging wordt vastgelegd, ook een tegengehouden poging, met soort, naam en redenen."""
    for kind in ("review", "released", "final"):
        found = blocked_codes(backend, project, kind)  # een leeg project
        assert "no_scenes" in found
    attempts = backend.books.list_export_attempts(project.id)
    assert [(attempt.kind, attempt.status, attempt.created_by) for attempt in attempts] == [
        ("final", "blocked", TEST_ACTOR),
        ("released", "blocked", TEST_ACTOR),
        ("review", "blocked", TEST_ACTOR),
    ]
    assert all({"code", "where", "message"} <= set(reason) for attempt in attempts for reason in attempt.reasons)
    assert [event.action for event in backend.projects.events(project.id)[:2]] == [
        "book.export_blocked",
        "book.export_started",
    ]
    # Zonder naam begint er geen poging: een gewone melding, en niets vastgelegd.
    with pytest.raises(ValidationError, match="naam"):
        engine.export_output(backend, project.id, "review", is_mock=False, actor="  ")
    assert len(backend.books.list_export_attempts(project.id)) == 3
    with pytest.raises(ValidationError, match="Onbekende soort uitvoer"):
        engine.export_output(backend, project.id, "proef", is_mock=False, actor=TEST_ACTOR)
    # Bevinding F3 (controle van L2): een soort die Python niet als tekst kan schrijven (een getal met duizenden
    # cijfers) gaf een kale ValueError in plaats van deze melding. Er begint dan ook geen poging.
    for kind in (10**5000, 7, None):
        with pytest.raises(ValidationError, match=r"Onbekende soort uitvoer: \(geen tekst\)\. Kies uit"):
            engine.export_output(backend, project.id, kind, is_mock=False, actor=TEST_ACTOR)
    assert len(backend.books.list_export_attempts(project.id)) == 3


def test_mock_banner_from_content(backend: Backend, project: Project, monkeypatch) -> None:
    """N9: een mockbeeld in het boek maakt het boek mock; zonder die vlag wordt elke soort tegengehouden."""
    allow_small_books(monkeypatch)
    make_book(backend, project, ["spread"])
    plan = engine.build_plan(backend, project.id)
    assert not plan.is_mock
    plain = output(backend, project, "review")
    assert all(MOCK_BANNER_TEXT not in text for text in page_texts(backend.books.read_export(plain, "interior")))

    mock_scene(backend, project)
    assert engine.build_plan(backend, project.id).is_mock
    for kind in ("review", "released", "final"):
        assert "mock_not_declared" in blocked_codes(backend, project, kind)

    review = output(backend, project, "review", is_mock=True)
    pages = page_texts(backend.books.read_export(review, "interior"))
    assert len(pages) == review.page_count + 1
    assert all(MOCK_BANNER_TEXT in " ".join(text.split()) for text in pages)  # op elke pagina, ook de kaft
    assert MOCK_BANNER_TEXT in " ".join(page_texts(backend.books.read_export(review, "cover"))[0].split())
    assert review.manifest["is_mock"] is True


def test_notices_on_every_page_and_block_final(backend: Backend, project: Project, monkeypatch) -> None:
    """N11: een melding staat op elke pagina van de review-PDF en het vrijgegeven boek; drukklaar wacht dan."""
    allow_small_books(monkeypatch)
    make_book(backend, project, ["spread", "page"])
    review = output(backend, project, "review", notices=[NOTICE])
    for text in page_texts(backend.books.read_export(review, "interior")):
        assert NOTICE in " ".join(text.split())
    assert review.manifest["notices"] == [NOTICE]

    backend.books.record_review(project.id, "approved", review.fingerprint, TEST_REVIEWER)
    released = output(backend, project, "released", notices=[NOTICE])
    released_pages = page_texts(backend.books.read_export(released, "interior"))
    assert len(released_pages) == released.page_count + 1
    assert all(NOTICE in " ".join(text.split()) for text in released_pages)

    assert blocked_codes(backend, project, "final") == ["released_with_notices"]
    assert "final_with_notices" in blocked_codes(backend, project, "final", notices=[NOTICE])
    # Een vrijgegeven versie zonder melding: dan kan drukklaar wel.
    assert output(backend, project, "released").manifest["notices"] == []
    assert output(backend, project, "final").kind == "final"


def test_record_review_needs_a_review_pdf_of_exactly_this_version(backend: Backend, project: Project) -> None:
    """Beoordelen kan alleen bij een review-PDF van precies deze versie; de engine zelf beoordeelt nooit."""
    make_book(backend, project, ["spread"])
    fingerprint = engine.build_plan(backend, project.id).fingerprint
    with pytest.raises(ValidationError, match="Maak eerst de review-PDF"):
        backend.books.record_review(project.id, "approved", fingerprint, TEST_REVIEWER)
    review = output(backend, project, "review")
    assert engine.latest_output(backend, engine.build_plan(backend, project.id), "review") == review
    with pytest.raises(ValidationError, match="doet een mens"):
        backend.books.record_review(project.id, "approved", review.fingerprint, "engine:boek")
    assert backend.books.list_reviews(project.id) == []


# ------------------------------------------------------- leesbaarheid (INT2-SR2-02)


@pytest.mark.parametrize("change", [{}, NOT_SQUARE], ids=["portal", "niet-vierkant"])
def test_text_with_too_little_contrast_blocks_release_but_not_the_review(
    backend: Backend, project: Project, monkeypatch, change: dict
) -> None:
    """Donkere tekst op een donker beeld: een fout (WCAG, voorlopig); de review-PDF kan wel."""
    allow_small_books(monkeypatch)
    make_master_book(backend, project, [STORY], artwork=picture((2552, 1276), "#1B2A4E"), confirm=False)
    confirm_spec(backend, **change)
    plan = engine.build_plan(backend, project.id)
    (low,) = [finding for finding in plan.errors if finding.code == "text_low_contrast"]
    assert low.page == 2
    # 20 pt is grote tekst: daar is minstens 3 : 1 nodig (gewone tekst: 4,5 : 1).
    assert "1,4 : 1" in low.message and "minstens 3 : 1 is nodig (grote tekst" in low.message
    assert not engine.blocks_output(low, "review")
    assert engine.blocks_output(low, "released") and engine.blocks_output(low, "final")

    review = output(backend, project, "review")
    assert any(item["code"] == "text_low_contrast" and item["print_blocking"] for item in review.manifest["warnings"])
    backend.books.record_review(project.id, "approved", review.fingerprint, TEST_REVIEWER)
    assert blocked_codes(backend, project, "released") == ["text_low_contrast"]

    # Op het lichte proefbeeld van de Master (ivoor) is dezelfde tekst goed leesbaar.
    light = backend.projects.create("Licht proefbeeld (fictief)")
    make_master_book(backend, light, [STORY])
    assert "text_low_contrast" not in codes(engine.build_plan(backend, light.id).findings)


def test_light_text_on_a_light_illustration_is_found_too(backend: Backend, project: Project, monkeypatch) -> None:
    """Ook witte letters zonder vlak op een licht beeld (de stijl "Lichte tekst op het beeld")."""
    allow_small_books(monkeypatch)
    (scene,) = make_book(backend, project, ["page"])
    image = backend.images.import_generated(project.id, picture(PAGE_150, "#F4EDE0"), "licht.png", scene_id=scene.id)
    backend.images.set_status(image.id, "selected")
    set_layout(backend, project, {scene.id: {"template": "page", "text_style": "light"}},
               cover=backend.books.get_layout(project.id).data["cover"])
    found = [finding for finding in engine.build_plan(backend, project.id).errors if finding.code == "text_low_contrast"]
    assert [finding.scene_id for finding in found] == [scene.id]


# ------------------------------------------------- de balk met meldingen (bevinding F5)


def test_a_band_that_would_hide_the_book_is_refused(backend: Backend, project: Project, monkeypatch) -> None:
    """Bevinding F5 (controle van L2): zestig meldingen bedekten een hele pagina, en de review-PDF ging gewoon door.

    De balk mag hooguit een tiende van de hoogte van de pagina bedekken (``layout.BANNER_MAX_SHARE``), en elk woord
    moet op de pagina passen. De poging staat met de redenen in het logboek (N6). MOCK met één melding, zoals een
    mockproductie met voorlopige standaarden, kan gewoon.
    """
    allow_small_books(monkeypatch)
    make_book(backend, project, ["spread", "page"])
    found = blocked_codes(backend, project, "review", notices=["m" * 199 + "!"] * 60)
    assert found == ["banner_too_tall", "banner_too_wide"]
    (attempt,) = backend.books.list_export_attempts(project.id)
    assert attempt.status == "blocked" and [reason["code"] for reason in attempt.reasons] == found
    assert "Geef minder of kortere meldingen" in attempt.reasons[0]["message"]

    review = output(backend, project, "review", is_mock=True, notices=[NOTICE])
    assert review.manifest["notices"] == [NOTICE]
    backend.books.record_review(project.id, "approved", review.fingerprint, TEST_REVIEWER)
    assert blocked_codes(backend, project, "released", notices=[NOTICE] * 8) == ["banner_too_tall"]


def test_the_band_limit_follows_the_height_of_the_page(backend: Backend, project: Project, monkeypatch) -> None:
    """De balk is zo breed als de pagina en mag een tiende van haar HOOGTE bedekken.

    Een boek van 210 mm breed en 140 mm hoog: MOCK met drie korte meldingen is vier regels (16 mm), meer dan een
    tiende van 140 mm. Zou de code breedte en hoogte verwisselen, dan was de grens 21 mm en viel dat hier op.
    """
    from kinderboek.engine import printspec

    monkeypatch.setattr(
        printspec,
        "DEFAULT_SPEC",
        dataclasses.replace(printspec.DEFAULT_SPEC, min_pages=2, trim_height_mm=140.0, page_height_mm=146.0),
    )
    make_book(backend, project, ["page"], confirm=False)
    plan = engine.build_plan(backend, project.id)
    assert (plan.book.spec.trim_width_mm, plan.book.spec.trim_height_mm) == (210.0, 140.0)
    three = ["Melding een", "Melding twee", "Melding drie"]
    for kind in ("review", "released"):
        found = engine.output_blockers(backend, plan, kind, is_mock=True, notices=three)
        assert "banner_too_tall" in codes(found)
        assert "banner_too_tall" not in codes(engine.output_blockers(backend, plan, kind, is_mock=True, notices=three[:2]))
    # Drukklare bestanden hebben geen balk: daar houdt een melding het altijd tegen (N11).
    assert "banner_too_tall" not in codes(engine.output_blockers(backend, plan, "final", notices=three))


# ----------------------------------------------------- paginaplan (INT2-SR2-04)


def test_master_book_with_twelve_scenes_gets_every_page_it_needs(backend: Backend, project: Project) -> None:
    """INT2-SR2-04: 12 Master-scènes hebben 26 pagina's nodig; dat blokkeert niets meer (werkdoel 24 = gegeven)."""
    texts = [STORY] * 12
    make_master_book(backend, project, texts, closing_text="Einde.")
    plan = engine.build_plan(backend, project.id)
    assert plan.page_count == 26
    assert [page.kind for page in plan.interior.pages].count("blank") == 0
    assert "content_exceeds_pages" not in codes(plan.findings)
    assert "page_target_missed" in codes(plan.warnings)  # 26 in plaats van het werkdoel 24: alleen een melding
    assert plan.errors == []
