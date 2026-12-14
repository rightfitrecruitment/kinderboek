"""Tests voor de opmaak: drukspecificatie, tekst zetten, paginering en de controle vóór het drukken."""

from __future__ import annotations

import dataclasses
import subprocess
import sys
from pathlib import Path

import pytest
from engine_helpers import PAGE_150, SPREAD_150, SPREAD_300, add_scene, codes, confirm_spec, make_book, picture, set_layout

from kinderboek import engine
from kinderboek.core import Backend, Project
from kinderboek.core.taxonomy import PRINT_SPEC_FIELDS
from kinderboek.engine import DEFAULT_SPEC, fonts
from kinderboek.engine.layout import cover_geometry, page_boxes
from kinderboek.engine.printspec import PrintSpec, load_spec
from kinderboek.engine.typeset import Box, TextStyle, fit_title, place_text, set_text

BLACK = (0.0, 0.0, 0.0)
BODY = TextStyle("regular", 16, BLACK)


# ------------------------------------------------------------ drukspecificatie


@pytest.mark.parametrize(
    ("pages", "spine"),
    [(24, 6), (36, 6), (38, 7), (50, 7), (52, 8), (120, 12), (192, 18), (200, 18)],
)
def test_spine_width_follows_the_table_of_the_printer(pages: int, spine: float) -> None:
    assert DEFAULT_SPEC.spine_mm(pages) == spine
    # De omslag-PDF wordt precies zoveel breder als de rug dikker is dan de dunste rug (6 mm).
    assert DEFAULT_SPEC.cover_width_mm(pages) == pytest.approx(478.5 + spine - 6)


def test_only_page_counts_of_the_product_are_valid() -> None:
    valid = [count for count in range(1, 260) if DEFAULT_SPEC.valid_page_count(count)]
    assert valid == list(range(24, 201, 2))


def test_default_spec_is_usable_but_not_confirmed() -> None:
    spec = DEFAULT_SPEC
    assert spec.problems() == []
    assert not spec.dimensions_confirmed
    assert (spec.trim_width_mm, spec.trim_height_mm) == (210, 210)
    assert (spec.bleed_x_mm, spec.bleed_y_mm) == (4, 3)
    assert spec.spread_width_mm == 428


@pytest.mark.parametrize(
    "change",
    [
        {"page_width_mm": 200.0},  # smaller dan het boek zelf
        {"page_height_mm": 209.0},
        {"page_width_mm": 240.0},  # 15 mm afloop per kant
        {"cover_height_mm": 240.0},
        {"cover_base_width_mm": 400.0},
        {"safe_margin_mm": 1.0},
        {"safe_margin_mm": 60.0},
    ],
)
def test_impossible_dimensions_are_reported(change: dict) -> None:
    assert dataclasses.replace(DEFAULT_SPEC, **change).problems()


def test_every_editable_dimension_exists_on_the_spec() -> None:
    names = {field.name for field in dataclasses.fields(PrintSpec)}
    assert set(PRINT_SPEC_FIELDS) <= names


def test_stored_dimensions_override_the_defaults(backend: Backend) -> None:
    assert load_spec(backend) == DEFAULT_SPEC

    backend.books.save_print_spec("boek_hc_21x21", {"page_width_mm": "216", "page_height_mm": 216}, confirmed=False)
    draft = load_spec(backend)
    assert (draft.page_width_mm, draft.bleed_x_mm) == (216, 3)
    assert not draft.dimensions_confirmed
    assert draft.cover_height_mm == DEFAULT_SPEC.cover_height_mm  # niet ingevuld: de standaard blijft

    confirm_spec(backend, page_width_mm=216)
    confirmed = load_spec(backend)
    assert confirmed.dimensions_confirmed
    assert (confirmed.version_no, confirmed.source_note) == (2, "test: maten uit de portal")


def test_overview_shows_what_is_verified(backend: Backend) -> None:
    provisional = {fact.label: fact.verified for fact in DEFAULT_SPEC.facts()}
    assert provisional["Formaat van het boek"] is True
    assert provisional["Binnenwerk: PDF-pagina"] is False
    assert provisional["Omslag: PDF bij de dunste rug"] is False

    confirm_spec(backend)
    assert all(fact.verified for fact in load_spec(backend).facts())


def test_overview_tells_public_facts_from_confirmed_and_provisional_ones(backend: Backend) -> None:
    """Wat op de openbare site staat, wat een mens bevestigde en wat we zelf kozen, blijft uit elkaar."""
    before = {fact.label: fact.status for fact in DEFAULT_SPEC.facts()}
    assert before["Formaat van het boek"] == "verified"
    assert before["Rugdikte"] == "verified"
    assert before["Veilige zone voor tekst (binnenwerk)"] == "own"
    needs_confirmation = {label for label, status in before.items() if status == "provisional"}
    assert needs_confirmation == {
        "Binnenwerk: PDF-pagina",
        "Binnenwerk: afloop",
        "Omslag: PDF bij de dunste rug",
        "Omslag: omgevouwen rand",
    }

    confirm_spec(backend)
    after = {fact.label: fact.status for fact in load_spec(backend).facts()}
    assert {label for label, status in after.items() if status == "confirmed"} == needs_confirmation
    assert {label: status for label, status in after.items() if label not in needs_confirmation} == {
        label: status for label, status in before.items() if label not in needs_confirmation
    }


# ---------------------------------------------------------------- tekst zetten


def test_lines_are_balanced_and_fit_the_column() -> None:
    text = (
        "Met de lantaarn in haar hand en Pip onder haar arm loopt Mila het donkere bos in. "
        "De dennen fluisteren zacht."
    )
    set_ = set_text(text, BODY, 100)
    widths = [line.width_mm for line in set_.lines]

    assert len(widths) >= 3
    assert max(widths) <= 100
    assert min(widths) > 0.7 * max(widths)  # geen los woord op de laatste regel
    assert " ".join(line.text for line in set_.lines) == text  # niets kwijt, niets afgebroken
    assert set_.too_wide == ()


def test_enter_starts_a_new_line_and_a_blank_line_a_new_paragraph() -> None:
    set_ = set_text("Eén.\nTwee.\n\nDrie.", BODY, 100)

    assert [line.text for line in set_.lines] == ["Eén.", "Twee.", "Drie."]
    assert [line.gap_before_mm > 0 for line in set_.lines] == [False, False, True]
    assert set_.height_mm == pytest.approx(3.5 * BODY.line_height_mm)


def test_hard_space_keeps_words_together() -> None:
    assert len(set_text("opa Joris", BODY, 15).lines) == 2
    assert [line.text for line in set_text("opa Joris", BODY, 15).lines] == ["opa Joris"]


def test_a_word_wider_than_the_column_is_reported_not_broken() -> None:
    set_ = set_text("Een hottentottententententoonstelling hier", BODY, 40)

    assert set_.too_wide == ("hottentottententententoonstelling",)
    assert [line.text for line in set_.lines] == ["Een", "hottentottententententoonstelling", "hier"]


def test_text_block_is_centred_and_overflow_is_detected() -> None:
    frame = Box(10, 20, 100, 30)
    placed = place_text(set_text("Een korte zin.", BODY, 100), frame, role="story")

    assert placed.box.cx == pytest.approx(frame.cx)
    assert placed.box.cy == pytest.approx(frame.cy)
    assert frame.y < placed.lines[0].baseline_mm < frame.bottom
    assert not placed.overflow

    too_long = set_text(" ".join(["woord"] * 80), BODY, 100)
    assert place_text(too_long, frame, role="story").overflow


def test_title_gets_the_largest_size_that_fits() -> None:
    sizes = (36.0, 28.0, 21.0)
    short = fit_title("Mila", "bold", BLACK, 150, sizes, 2)
    long = fit_title("Mila en de wonderbaarlijke reis naar de verdwenen ster", "bold", BLACK, 150, sizes, 2)

    assert short.style.size_pt == 36
    assert long.style.size_pt < 36
    assert len(long.lines) <= 2


def test_font_has_dutch_characters_but_no_symbols_or_emoji() -> None:
    assert fonts.missing_characters("Zoë zei: “één café, alsjeblieft” – voor € 2,50 …", "regular") == []
    assert fonts.missing_characters("een ster ★ en een vos 🦊", "bold") == ["★", "🦊"]


# ------------------------------------------------------------------ paginering


def test_empty_project_gives_blank_pages_and_blocking_errors(backend: Backend, project: Project) -> None:
    plan = engine.build_plan(backend, project.id)

    assert [page.kind for page in plan.interior.pages] == ["title"] + ["blank"] * 22 + ["closing"]
    assert {"no_scenes", "cover_image_missing", "spec_unconfirmed"} <= set(codes(plan.errors))
    assert "blank_pages" in codes(plan.warnings)
    assert not plan.can_export


def test_scenes_are_paginated_according_to_their_templates(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread", "image_left", "image_right", "page", "page", "spread"])
    plan = engine.build_plan(backend, project.id)
    pages = {page.number: page for page in plan.interior.pages}

    assert [placement.pages for placement in plan.interior.placements] == [(2, 3), (4, 5), (6, 7), (8,), (9,), (10, 11)]
    assert [pages[number].side for number in (1, 2, 3, 24)] == ["right", "left", "right", "left"]
    # dubbele pagina: op beide pagina's een deel van het beeld, de tekst op één ervan (standaard rechts)
    assert (len(pages[2].images), len(pages[3].images)) == (1, 1)
    assert (len(pages[2].texts), len(pages[3].texts)) == (0, 1)
    # beeld links, tekst rechts - en andersom
    assert (len(pages[4].images), len(pages[4].texts), len(pages[5].images), len(pages[5].texts)) == (1, 0, 0, 1)
    assert (len(pages[6].images), len(pages[6].texts), len(pages[7].images), len(pages[7].texts)) == (0, 1, 1, 0)
    # losse pagina: beeld en tekst op dezelfde pagina
    assert (len(pages[8].images), len(pages[8].texts)) == (1, 1)

    assert plan.interior.blank_pages == tuple(range(12, 24))
    assert (pages[24].kind, plan.page_count) == ("closing", 24)
    assert plan.errors == []
    assert set(codes(plan.warnings)) == {"blank_pages", "image_below_target_resolution"}
    assert plan.can_export


@pytest.mark.parametrize("count", [1, 5, 11, 12, 15])
def test_any_number_of_scenes_gives_a_complete_book(backend: Backend, project: Project, count: int) -> None:
    make_book(backend, project, ["spread"] * count)
    plan = engine.build_plan(backend, project.id)

    # titelpagina + twee pagina's per scène, afgerond op een even aantal, en minstens wat is ingesteld (24)
    assert plan.page_count == max(24, 2 * count + 2)
    assert [page.number for page in plan.interior.pages] == list(range(1, plan.page_count + 1))
    assert len(plan.interior.placements) == count
    assert ("content_exceeds_pages" in codes(plan.errors)) == (count > 11)
    assert all(not placement.misaligned for placement in plan.interior.placements)


def test_raising_the_page_count_makes_room(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread"] * 12)
    assert codes(engine.build_plan(backend, project.id).errors) == ["content_exceeds_pages"]

    settings, _saved = engine.current_settings(backend, project.id)
    backend.books.save_layout(project.id, {**settings, "page_count": 26})
    plan = engine.build_plan(backend, project.id)

    assert plan.can_export
    assert plan.page_count == 26
    assert plan.interior.pages[-1].kind == "closing"


@pytest.mark.parametrize("page_count", [22, 25, 202])
def test_page_count_must_exist_for_the_product(backend: Backend, project: Project, page_count: int) -> None:
    make_book(backend, project, ["spread"], page_count=page_count)
    plan = engine.build_plan(backend, project.id)

    assert "page_count_invalid" in codes(plan.errors)
    assert not plan.can_export


def test_closing_text_gets_the_last_page(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread"] * 11, closing_text="Dit boek is gemaakt voor Mila.")
    plan = engine.build_plan(backend, project.id)
    last = plan.interior.pages[-1]

    assert (last.number, last.kind, last.side) == (24, "closing", "left")
    assert [text.role for text in last.texts] == ["closing"]
    assert plan.interior.blank_pages == ()

    # Is het boek precies vol, dan heeft de slottekst twee pagina's extra nodig.
    extra, _image = add_scene(backend, project, "Extra", size=PAGE_150)
    settings, _saved = engine.current_settings(backend, project.id)
    settings["scenes"][str(extra.id)] = {"template": "page"}
    backend.books.save_layout(project.id, settings)
    assert engine.build_plan(backend, project.id).interior.needed_pages == 26


def test_two_page_scene_on_a_right_page_is_blocked(backend: Backend, project: Project) -> None:
    scenes = make_book(backend, project, ["page", "spread"])
    plan = engine.build_plan(backend, project.id)
    finding = next(finding for finding in plan.errors if finding.code == "spread_misaligned")

    assert (finding.page, finding.scene_id) == (3, scenes[1].id)
    assert "rechterpagina" in finding.message
    assert not plan.can_export


def test_archived_scene_leaves_the_book(backend: Backend, project: Project) -> None:
    scenes = make_book(backend, project, ["spread", "spread"])
    backend.scenes.set_archived(scenes[1].id, True)
    plan = engine.build_plan(backend, project.id)

    assert [placement.scene_id for placement in plan.interior.placements] == [scenes[0].id]


def test_default_template_follows_the_shape_of_the_illustration(backend: Backend, project: Project) -> None:
    wide, _ = add_scene(backend, project, "Liggend", size=SPREAD_150)
    square, _ = add_scene(backend, project, "Vierkant", size=PAGE_150)
    empty, _ = add_scene(backend, project, "Nog geen beeld", size=None)

    settings, saved = engine.current_settings(backend, project.id)

    assert saved is None  # er is nog niets opgeslagen; dit is het voorstel
    templates = [settings["scenes"][str(scene.id)]["template"] for scene in (wide, square, empty)]
    assert templates == ["spread", "image_right", "spread"]


def test_title_and_dedication_fall_back_to_the_story_bible(backend: Backend, project: Project) -> None:
    assert engine.build_plan(backend, project.id).book.title == project.title

    backend.bible.save_singleton(project.id, "story", {"book_title": "Mila en de ster"})
    backend.bible.save_singleton(project.id, "personalization", {"dedication": "Voor Mila"})
    book = engine.build_plan(backend, project.id).book
    assert (book.title, book.dedication) == ("Mila en de ster", "Voor Mila")

    set_layout(backend, project, title="Een andere titel", dedication="Voor jou", subtitle="Een voorleesboek")
    plan = engine.build_plan(backend, project.id)
    assert (plan.book.title, plan.book.dedication) == ("Een andere titel", "Voor jou")
    assert [text.role for text in plan.interior.pages[0].texts] == ["title", "subtitle", "dedication"]


# ------------------------------------------------------- beeld op de pagina


def test_safe_zone_keeps_extra_distance_from_the_spine() -> None:
    page, trim, left_safe = page_boxes(DEFAULT_SPEC, "left")
    _page, _trim, right_safe = page_boxes(DEFAULT_SPEC, "right")

    assert page == Box(0, 0, 218, 216)
    assert trim == Box(4, 3, 210, 210)
    # 12 mm vanaf de snijlijn, 16 mm aan de kant van de rug
    assert (left_safe.x - trim.x, trim.right - left_safe.right) == (12, 16)
    assert (right_safe.x - trim.x, trim.right - right_safe.right) == (16, 12)
    assert (left_safe.y - trim.y, trim.bottom - left_safe.bottom) == (12, 12)


def test_both_halves_of_a_spread_meet_exactly_at_the_spine(backend: Backend, project: Project) -> None:
    scene, _image = add_scene(backend, project, size=SPREAD_300)
    set_layout(backend, project, {scene.id: {"template": "spread"}})
    plan = engine.build_plan(backend, project.id)
    spec = plan.book.spec
    left, right = plan.interior.pages[1].images[0], plan.interior.pages[2].images[0]

    def source_x(placed, page_x: float) -> float:
        """Welke plek in het bronbeeld (0..1, van links naar rechts) ligt op deze plek op de pagina?"""
        start, _top, end, _bottom = placed.crop
        return start + (page_x - placed.visible.x) / placed.visible.w * (end - start)

    assert left.frame.w == right.frame.w == spec.spread_width_mm
    # De snijlijn aan de rugkant ligt op de linkerpagina bij 4 + 210 mm en op de rechterpagina bij 4 mm.
    # Op beide plekken hoort precies het midden van de illustratie te liggen.
    assert source_x(left, spec.bleed_x_mm + spec.trim_width_mm) == pytest.approx(0.5)
    assert source_x(right, spec.bleed_x_mm) == pytest.approx(0.5)
    # Beide pagina's lopen aan de rugkant door (afloop) en overlappen elkaar daar dus.
    assert left.crop[0] == 0
    assert right.crop[2] == pytest.approx(1)
    assert left.crop[2] - right.crop[0] == pytest.approx(2 * spec.bleed_x_mm / spec.spread_width_mm)
    assert left.dpi == pytest.approx(300, abs=0.5)


def test_image_with_a_different_shape_is_cropped_from_the_centre(backend: Backend, project: Project) -> None:
    scene, _image = add_scene(backend, project, size=(3000, 1500))  # een liggend beeld op één pagina
    set_layout(backend, project, {scene.id: {"template": "page"}})
    plan = engine.build_plan(backend, project.id)
    placed = plan.interior.pages[1].images[0]
    left, top, right, bottom = placed.crop

    assert (top, bottom) == pytest.approx((0, 1))
    assert left == pytest.approx(1 - right)
    assert 0.2 < left < 0.3
    assert placed.cropped_share == pytest.approx(1 - (218 / 216 * 1500) / 3000)
    finding = next(finding for finding in plan.warnings if finding.code == "image_cropped" and finding.scene_id == scene.id)
    assert "50%" in finding.message


def test_text_stays_in_the_safe_zone_and_panels_on_the_page(backend: Backend, project: Project) -> None:
    scenes = make_book(backend, project, ["spread", "spread", "image_left", "image_right", "page", "page"])
    settings, _saved = engine.current_settings(backend, project.id)
    variants = [("left", "top", "panel"), ("right", "bottom", "light"), ("left", "top", "dark")]
    for scene, (text_page, place, style) in zip([scenes[0], scenes[1], scenes[4]], variants, strict=True):
        settings["scenes"][str(scene.id)].update(text_page=text_page, text_place=place, text_style=style)
    backend.books.save_layout(project.id, {**settings, "closing_text": "Einde.", "dedication": "Voor Mila"})
    plan = engine.build_plan(backend, project.id)

    checked = 0
    for page in plan.interior.pages:
        (safe,) = page.guides.safe
        for text in page.texts:
            assert safe.contains(text.box), page.label
            checked += 1
        for panel in page.panels:
            assert page.guides.trim.contains(panel.box), page.label
    assert checked >= 8
    assert plan.errors == []
    # scène 1: tekst op de linkerpagina, bovenaan, op een licht vlak
    first = plan.interior.pages[1]
    assert len(first.panels) == 1
    assert first.texts[0].box.cy < first.height_mm / 2
    # scène 2: witte letters zonder vlak, onderaan op de rechterpagina
    second = plan.interior.pages[4]
    assert second.panels == ()
    assert second.texts[0].style.color == (1.0, 1.0, 1.0)
    assert second.texts[0].box.cy > second.height_mm / 2


# --------------------------------------------------------------------- omslag


def test_cover_has_back_spine_and_front_with_safe_zones() -> None:
    geometry = cover_geometry(DEFAULT_SPEC, 24)
    spine = geometry.spine

    assert (geometry.page.w, geometry.page.h) == (478.5, 255)
    assert spine.w == 6
    assert spine.cx == pytest.approx(478.5 / 2)
    assert geometry.visible == Box(20, 20, 438.5, 215)  # zonder de rand die om het karton wordt gevouwen
    assert geometry.visible.contains(geometry.back_safe)
    assert geometry.visible.contains(geometry.front_safe)
    assert geometry.back_safe.right == pytest.approx(spine.x - 10 - 10)  # kneep + marge
    assert geometry.front_safe.x == pytest.approx(spine.right + 10 + 10)
    assert geometry.back_safe.w == pytest.approx(geometry.front_safe.w)
    assert geometry.front_image.x == pytest.approx(spine.right + 5)  # midden in de kneep
    assert geometry.front_image.right == pytest.approx(geometry.page.w)
    assert geometry.front_image.h == geometry.page.h


def test_cover_grows_with_the_spine() -> None:
    thin, thick = cover_geometry(DEFAULT_SPEC, 24), cover_geometry(DEFAULT_SPEC, 80)

    assert thick.spine.w - thin.spine.w == 4
    assert thick.page.w - thin.page.w == 4
    assert thick.front_safe.w == pytest.approx(thin.front_safe.w)


def test_cover_layouts(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread"], subtitle="Voor Mila", back_text="Een verhaal voor het slapengaan.")
    plan = engine.build_plan(backend, project.id)
    geometry = cover_geometry(plan.book.spec, plan.page_count)
    cover = plan.cover
    texts = {text.role: text for text in cover.texts}

    assert (cover.number, cover.kind) == (0, "cover")
    assert (cover.width_mm, cover.height_mm) == (478.5, 255)
    assert cover.images[0].frame == geometry.front_image  # standaard: beeld alleen op de voorkant
    assert set(texts) == {"title", "subtitle", "back"}
    assert geometry.front_safe.contains(texts["title"].box)
    assert geometry.front_safe.contains(texts["subtitle"].box)
    assert geometry.back_safe.contains(texts["back"].box)
    assert cover.guides.folds == (geometry.spine.x - 10, geometry.spine.x, geometry.spine.right, geometry.spine.right + 10)
    assert cover.panels == ()

    settings, _saved = engine.current_settings(backend, project.id)
    backend.books.save_layout(project.id, {**settings, "cover": {**settings["cover"], "layout": "wrap"}})
    wrapped = engine.build_plan(backend, project.id).cover
    assert wrapped.images[0].frame == geometry.page  # één beeld over achterkant, rug en voorkant
    assert len(wrapped.panels) == 1  # de tekst op de achterkant krijgt dan een licht vlak


def test_cover_without_own_image_uses_the_first_illustration(backend: Backend, project: Project) -> None:
    _scene, image = add_scene(backend, project, size=SPREAD_300)
    plan = engine.build_plan(backend, project.id)

    assert plan.book.cover_image == image
    assert "cover_image_missing" not in codes(plan.errors)


# ------------------------------------------------------------------- controles


def test_unconfirmed_dimensions_block_the_export(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread"], confirm=False)
    plan = engine.build_plan(backend, project.id)

    assert codes(plan.errors) == ["spec_unconfirmed"]
    assert "218 × 216 mm" in plan.errors[0].message
    assert not plan.can_export

    confirm_spec(backend)
    assert engine.build_plan(backend, project.id).can_export


def test_impossible_confirmed_dimensions_block_the_export(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread"], confirm=False)
    confirm_spec(backend, page_width_mm=200)  # smaller dan het boek zelf

    assert "spec_invalid" in codes(engine.build_plan(backend, project.id).errors)


def test_missing_illustration_blocks_the_export(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread"])
    extra, _none = add_scene(backend, project, "Zonder beeld", size=None)
    backend.images.import_generated(project.id, picture(SPREAD_150, "#112233"), scene_id=extra.id)  # kandidaat, niet gekozen
    plan = engine.build_plan(backend, project.id)
    finding = next(finding for finding in plan.errors if finding.code == "image_missing")

    assert (finding.scene_id, finding.page) == (extra.id, 4)
    assert "nog geen illustratie gekozen" in finding.message
    page = plan.interior.pages[3]
    assert page.image_missing
    assert page.images == ()
    assert not plan.can_export


def test_illustration_file_that_disappeared_is_reported(backend: Backend, project: Project) -> None:
    scene, image = add_scene(backend, project, size=SPREAD_150, color="#445566")
    backend.images.path(image).unlink()
    plan = engine.build_plan(backend, project.id)
    finding = next(finding for finding in plan.errors if finding.code == "image_missing")

    assert finding.scene_id == scene.id
    assert "ontbreekt" in finding.message
    assert "cover_image_missing" in codes(plan.errors)  # het omslag zou hetzelfde beeld gebruiken


def test_resolution_too_low_blocks_and_below_target_warns(backend: Backend, project: Project) -> None:
    low, _ = add_scene(backend, project, "Te klein", size=(1200, 600))
    enough, _ = add_scene(backend, project, "Net genoeg", size=SPREAD_150)
    sharp, _ = add_scene(backend, project, "Scherp", size=SPREAD_300)
    set_layout(backend, project, {scene.id: {"template": "spread"} for scene in (low, enough, sharp)})
    plan = engine.build_plan(backend, project.id)
    found = {(finding.scene_id, finding.code) for finding in plan.findings if finding.code.startswith("image_")}

    assert (low.id, "image_low_resolution") in found
    assert (enough.id, "image_below_target_resolution") in found
    assert not any(scene_id == sharp.id for scene_id, _code in found)
    error = next(f for f in plan.errors if f.code == "image_low_resolution" and f.scene_id == low.id)
    assert "71 DPI" in error.message
    assert "2528 × 1276" in error.message  # wat er minimaal nodig is
    assert "5056 × 2552" in error.message  # en voor 300 DPI
    # één bevinding per illustratie, ook al staat die op twee pagina's
    assert [f.scene_id for f in plan.errors if f.code == "image_low_resolution"].count(low.id) == 1


def test_smaller_placement_raises_the_resolution(backend: Backend, project: Project) -> None:
    scene, _image = add_scene(backend, project, size=(1400, 1400))
    set_layout(backend, project, {scene.id: {"template": "spread"}})
    as_spread = engine.build_plan(backend, project.id)
    set_layout(backend, project, {scene.id: {"template": "image_right"}})
    as_page = engine.build_plan(backend, project.id)

    def low_resolution(plan) -> bool:
        return any(f.code == "image_low_resolution" and f.scene_id == scene.id for f in plan.errors)

    assert low_resolution(as_spread)  # 1400 pixels over 428 mm
    assert not low_resolution(as_page)  # dezelfde pixels over 218 mm


def test_text_that_does_not_fit_blocks_the_export(backend: Backend, project: Project) -> None:
    long_text = " ".join(["Dit is een veel te lange verhaaltekst voor één pagina."] * 40)
    scene, _image = add_scene(backend, project, text=long_text)
    set_layout(backend, project, {scene.id: {"template": "spread"}})
    finding = next(f for f in engine.build_plan(backend, project.id).errors if f.code == "text_overflow")

    assert finding.scene_id == scene.id
    assert finding.page == 3
    assert "past niet" in finding.message


def test_text_fits_better_on_its_own_page(backend: Backend, project: Project) -> None:
    text = " ".join(["Mila kijkt omhoog en telt de sterren, één voor één."] * 9)
    scene, _image = add_scene(backend, project, text=text, size=PAGE_150)
    set_layout(backend, project, {scene.id: {"template": "page"}})
    assert "text_overflow" in codes(engine.build_plan(backend, project.id).errors)

    set_layout(backend, project, {scene.id: {"template": "image_right"}})
    assert "text_overflow" not in codes(engine.build_plan(backend, project.id).errors)


def test_word_wider_than_the_column_blocks_the_export(backend: Backend, project: Project) -> None:
    scene, _image = add_scene(backend, project, text="Kijk: " + "o" * 120)
    set_layout(backend, project, {scene.id: {"template": "spread"}})
    finding = next(f for f in engine.build_plan(backend, project.id).errors if f.code == "text_overflow")

    assert "breder dan de tekstkolom" in finding.message


def test_characters_the_font_lacks_block_the_export(backend: Backend, project: Project) -> None:
    scene, _image = add_scene(backend, project, text="Kijk, een ster ★ en een vos 🦊!")
    set_layout(backend, project, {scene.id: {"template": "spread"}})
    finding = next(f for f in engine.build_plan(backend, project.id).errors if f.code == "character_not_in_font")

    assert finding.scene_id == scene.id
    assert "★" in finding.message
    assert "🦊" in finding.message


def test_scene_without_text_is_only_a_warning(backend: Backend, project: Project) -> None:
    scene, _image = add_scene(backend, project, text="")
    set_layout(backend, project, {scene.id: {"template": "spread"}})
    plan = engine.build_plan(backend, project.id)

    assert "scene_without_text" in codes(plan.warnings)
    assert plan.interior.pages[2].texts == ()


def test_errors_come_first_and_can_be_found_per_page(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread"], confirm=False)
    add_scene(backend, project, "Zonder beeld", size=None)
    plan = engine.build_plan(backend, project.id)
    severities = [finding.blocking for finding in plan.findings]

    assert severities == sorted(severities, reverse=True)
    assert codes(plan.findings_for((4, 5))) == ["image_missing"]
    assert plan.findings_for((2, 3)) != []  # de waarschuwing over de resolutie van scène 1


def test_fingerprint_changes_with_everything_that_changes_the_book(backend: Backend, project: Project) -> None:
    scenes = make_book(backend, project, ["spread"])
    first = engine.build_plan(backend, project.id).fingerprint
    assert engine.build_plan(backend, project.id).fingerprint == first

    scene = scenes[0]
    backend.scenes.update(scene.id, scene.title, "Een andere tekst.", scene.illustration_brief, scene.entity_ids)
    second = engine.build_plan(backend, project.id).fingerprint

    settings, _saved = engine.current_settings(backend, project.id)
    backend.books.save_layout(project.id, {**settings, "font_size": 18})
    third = engine.build_plan(backend, project.id).fingerprint

    confirm_spec(backend, page_height_mm=217)
    fourth = engine.build_plan(backend, project.id).fingerprint

    assert len({first, second, third, fourth}) == 4


# ------------------------------------------------------------------ architectuur


def test_engine_is_not_a_separate_production_system() -> None:
    """De engine heeft geen eigen interface en geen eigen opslag: alles loopt via de centrale backend."""
    code = "import sys, kinderboek.engine; print('streamlit' in sys.modules)"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"

    forbidden = (
        "import streamlit",
        "from streamlit",
        "kinderboek.lab",
        "from ..lab",
        "sqlite3",  # alle SQL staat in kinderboek.core
        ".execute(",
        "write_bytes",  # bestanden vastleggen doet alleen de bestandsopslag van de kern
        "write_text",
    )
    sources = sorted(Path(engine.__file__).parent.rglob("*.py"))
    assert len(sources) >= 9
    for source_file in sources:
        source = source_file.read_text(encoding="utf-8")
        for text in forbidden:
            assert text not in source, f"{source_file.name} bevat {text!r}"
