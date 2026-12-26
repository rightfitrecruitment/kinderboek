"""De boekvorm van Standaard V2 (pakket V2-OPM, ontwerp §4.12 en §17.7): de letter, 24 vaste pagina's en de controles.

Wat op papier telt, wordt ook op papier gemeten: in de PDF (plaats en grootte van de letters) of op de gerasterde pagina
(papier, cirkels). De opslag en de exportpoort van de kern staan in test_v2_book_data.py.
"""

from __future__ import annotations

import dataclasses
import io
import random
from types import SimpleNamespace

import numpy as np
import pytest
import test_engine_master_layout as master_tests
from engine_helpers import (
    NOT_SQUARE,
    TEST_ACTOR,
    V2_TEXTS,
    approve_image,
    codes,
    confirm_spec,
    encoded,
    insert_old_layout,
    make_book,
    make_master_book,
    make_v2_book,
    picture,
    stored_layouts,
    v2_artwork,
)
from PIL import Image, ImageDraw
from pypdf import PdfReader

from kinderboek import engine
from kinderboek.core import Backend, Project, Scene, ValidationError
from kinderboek.core.taxonomy import MOCK_BANNER_TEXT, V2_BOOK_LAYOUT, V2_PAPER_COLOR, V2_TEXT_ZONE
from kinderboek.engine import DEFAULT_SPEC, first_sentence, fonts, imaging, measure_story, preview, v2_layout
from kinderboek.engine.checks import ERROR, PAPER_CHECK_REGION, blocks_output, check_book
from kinderboek.engine.layout import (
    BANNER_MAX_SHARE,
    V2_INK,
    V2_PAPER,
    banner_height_mm,
    banner_text,
    build_cover,
    build_interior,
    names_line,
    review_pages,
    search_cutout,
    search_cutouts,
    text_zone_frame,
)
from kinderboek.engine.pdf import inspect_pdf
from kinderboek.engine.printspec import MM
from kinderboek.engine.typeset import SizedWords, TextStyle, set_sized_text

NORMAL, LOUD, WHISPER = 21.4, 30.0, 19.0  # punten (Standaard V2, deel 2)
PAPER = (0xFD, 0xEB, 0xD4)
#: De vaste volgorde uit deel 2, hier uitgeschreven: niet overgenomen uit de code die hij controleert.
FIXED_ORDER = ["title", "portrait", "portrait", *["scene"] * 16, "search", "search", "talk", "drawing", "colophon"]
BOINK = [{"text": "BOINK!", "kind": "loud"}]
WHISPERED = [{"text": "‘Ik ook,’ fluistert Lucas.", "kind": "whisper"}]


# ----------------------------------------------------------------------------
# Hulpjes
# ----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    """Eén compleet V2-boek voor alle tests die alleen kijken: het plan en de drukbestanden."""
    backend = Backend(tmp_path_factory.mktemp("v2") / "data")
    project = backend.projects.create("Lucas en de bal", "Fictief testproject")
    scenes = make_v2_book(
        backend, project, emphasis={4: BOINK, 7: WHISPERED}, subtitle="Een boek voor Lucas", back_text="Lucas past."
    )
    plan = engine.build_plan(backend, project.id)
    interior = engine.render_interior(backend, plan)
    return SimpleNamespace(
        backend=backend,
        project=project,
        scenes=scenes,
        plan=plan,
        pages=plan.interior.pages,
        interior=interior,
        cover=engine.render_cover(backend, plan),
        rasters=preview.rasterize(interior, 100),
    )


def bare_book(backend: Backend, project: Project, texts, *, emphasis=None, **settings) -> list[Scene]:
    """Een V2-boek zonder beelden: genoeg voor alles wat over tekst gaat."""
    scenes = [backend.scenes.create(project.id, f"Plaat {number}", text) for number, text in enumerate(texts, start=1)]
    layout = v2_layout(scene.id for scene in scenes)
    for index, words in (emphasis or {}).items():
        layout["scenes"][str(scenes[index].id)]["emphasis"] = words
    backend.books.save_layout(project.id, {**layout, "title": "Lucas en de bal", **settings})
    return scenes


def relayout(backend: Backend, project: Project, settings: dict, **changes) -> engine.BookPlan:
    """Sla deze opmaak op met een paar wijzigingen en maak het boek opnieuw op."""
    backend.books.save_layout(project.id, {**settings, **changes})
    return engine.build_plan(backend, project.id)


def blocking(plan: engine.BookPlan, kind: str = "released") -> list[str]:
    """De codes van alles wat deze soort uitvoer tegenhoudt."""
    return sorted({finding.code for finding in plan.findings if blocks_output(finding, kind)})


def found(plan: engine.BookPlan, code: str) -> list:
    return [finding for finding in plan.findings if finding.code == code]


def sized(text: str, words=(), *, opening: bool = False, width: float = 92.0, gap: float = 0.0):
    """Zet een tekst met de letter en de maten van Standaard V2. ``words`` is een rij (tekst, puntgrootte)."""
    face = fonts.face_key("liberation_serif")
    style = TextStyle(face, NORMAL, V2_INK, leading=1.22, paragraph_gap=0.0, align="left")
    return set_sized_text(
        text,
        style,
        width,
        sizes=[SizedWords(*word) for word in words],
        opening_pt=LOUD if opening else None,
        paragraph_gap_mm=gap,
        quote_hang=0.6 / NORMAL,
    )


def words_at(set_, points: float) -> list[str]:
    """Alle stukken tekst in deze lettergrootte, van boven naar beneden."""
    return [run.text.strip() for line in set_.lines for run in line.runs if run.size_pt == points and run.text.strip()]


def baselines(set_) -> list[float]:
    """De schrijflijn van elke regel, in millimeters vanaf de bovenkant van het blok."""
    result, top = [], 0.0
    for line in set_.lines:
        top += line.gap_before_mm
        result.append(top + line.baseline_mm)
        top += line.height_mm
    return result


def drawn(pdf: bytes, number: int) -> list[SimpleNamespace]:
    """Wat er in de PDF op deze pagina aan tekst staat: elk stuk met plaats (mm, van linksboven), grootte en letter."""
    page = PdfReader(io.BytesIO(pdf)).pages[number - 1]
    height = float(page.mediabox.height)
    pieces: list[SimpleNamespace] = []

    def visit(text, _cm, matrix, font, size) -> None:
        if text.strip():
            name = (font or {}).get("/BaseFont", "").split("+")[-1]
            pieces.append(
                SimpleNamespace(
                    text=text.strip(), x=matrix[4] / MM, y=(height - matrix[5]) / MM, size=round(size, 2), font=name
                )
            )

    page.extract_text(visitor_text=visit)
    return pieces


def flat_text(pdf: bytes, number: int) -> str:
    return " ".join((PdfReader(io.BytesIO(pdf)).pages[number - 1].extract_text() or "").split())


def patch(raster: Image.Image, page, x: float, y: float, side: float) -> np.ndarray:
    """Een vierkant stukje van een gerasterde pagina, met het midden op (x, y) in millimeters."""
    scale = raster.width / page.width_mm
    size = round(side * scale)
    left, top = round((x - side / 2) * scale), round((y - side / 2) * scale)
    return np.asarray(raster.convert("RGB").crop((left, top, left + size, top + size))).astype(int)


def on_page(placed, across: float, down: float) -> tuple[float, float]:
    """Waar een punt van het beeld (als deel van zijn breedte en hoogte) op de bladzijde terechtkomt, in millimeters."""
    left, top, right, bottom = placed.crop
    return (
        placed.visible.x + (across - left) / (right - left) * placed.visible.w,
        placed.visible.y + (down - top) / (bottom - top) * placed.visible.h,
    )


def off_paper(pixels: np.ndarray, distance: int = 6) -> np.ndarray:
    """Waar is dit geen papierkleur?"""
    return np.abs(pixels - np.array(PAPER)).max(axis=-1) > distance


# ----------------------------------------------------------------------------
# Oude boeken blijven zoals ze zijn
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "digest"),
    [
        ({}, "4bc4bfbd1367ecc901f77f4ee56354a2a8dd6d6335da3ae90678aadf0a3a9e39"),
        (NOT_SQUARE, "95718c4cd46a8b54adf72791295a3f5fcbb1c78794514403b36b8a3cb763f071"),
    ],
    ids=["portal", "niet-vierkant"],
)
def test_old_books_keep_their_page_fingerprints(backend: Backend, project: Project, change: dict, digest: str) -> None:
    """ENGINE_VERSION 6 verandert geen bladzijde van een bestaand boek.

    De twee vingerafdrukken staan hier bewust nog een keer: het zijn die van ENGINE_VERSION 5. Wie ze in de andere test
    aanpast, moet dat ook hier doen, en dus weten dat oude boeken veranderen.
    """
    assert engine.ENGINE_VERSION == 6
    master_tests.test_existing_books_are_laid_out_exactly_as_before(backend, project, change, digest)

    # Dezelfde opmaak zoals hij in een bestaande database staat: zonder boekvorm en zonder iets van Standaard V2.
    insert_old_layout(backend, project.id, stored_layouts(backend, project.id)[-1], keep_typography=True)
    assert "format" not in stored_layouts(backend, project.id)[-1]
    plan = engine.build_plan(backend, project.id)
    assert master_tests.layout_digest(plan) == digest
    assert not plan.book.is_v2


@pytest.mark.parametrize(
    ("change", "digest"),
    [
        ({}, "a4fa653120457abd87a04e2536eb65c31f3b859d2bc65a4b846b23a155d95e08"),
        (NOT_SQUARE, "9b93c95b2d9609d8af5e70833ae063f6cf14b312c07126553280669db00a8dab"),
    ],
    ids=["portal", "niet-vierkant"],
)
def test_master_books_keep_their_page_fingerprints(backend: Backend, project: Project, change: dict, digest: str) -> None:
    """Ook een boek met de Master-indeling verandert niet. Gemeten op de code van vóór Standaard V2 (commit 6acd0ba)."""
    make_master_book(
        backend,
        project,
        ("Vera loopt door de tuin.\n\n‘Kom je?’ roept opa.", "De maan komt op.\nPip slaapt al."),
        title="Vera en de maan",
        dedication="Voor Vera.",
        closing_text="Einde.",
        back_text="Opa wacht.",
    )
    confirm_spec(backend, **change)
    assert master_tests.layout_digest(engine.build_plan(backend, project.id)) == digest


# ----------------------------------------------------------------------------
# De letter: regels, harde en fluisterwoorden
# ----------------------------------------------------------------------------


def test_line_pitch_matches_the_noah_plates(whole: SimpleNamespace) -> None:
    """Zo ver staan de regels uit elkaar, van schrijflijn tot schrijflijn.

    Gemeten op de vier Noah-platen: gewone regels 9,0 tot 9,3 mm, naar een harde regel toe 11,1 tot 12,0 mm en van een
    harde regel af 9,8 tot 11,5 mm. De standaard noemt 9,2 mm, en 7,5 mm extra tussen alinea's.
    """
    # Drie woorden die elk op een eigen regel moeten, in één alinea: het middelste hard.
    first, second, third = baselines(sized("Lucas BOEM! schopt", [("BOEM!", LOUD)], width=34.0))
    assert second - first == pytest.approx(12.08, abs=0.006)
    assert third - second == pytest.approx(10.04, abs=0.006)
    first, second = baselines(sized("Lucas voetbalt", width=34.0))
    assert second - first == pytest.approx(9.21, abs=0.006)
    first, second = baselines(sized("Lucas\nvoetbalt", gap=7.5))
    assert second - first == pytest.approx(9.21 + 7.5, abs=0.006)
    # Een fluisterregel is lager, op dezelfde manier: 1,22 keer de grootste letter op die regel.
    assert sized("Boink", [("Boink", WHISPER)]).height_mm == pytest.approx(1.22 * WHISPER / MM, abs=1e-6)

    # En zo staat het in de PDF: elke Enter is een nieuwe alinea, dus er komt telkens 7,5 mm bij.
    boom, kicks, grass = [piece.y for piece in drawn(whole.interior, 4)]
    assert kicks - boom == pytest.approx(10.04 + 7.5, abs=0.02)
    assert grass - kicks == pytest.approx(9.21 + 7.5, abs=0.02)
    shove, boink, rolls = [piece.y for piece in drawn(whole.interior, 12)]
    assert boink - shove == pytest.approx(12.08 + 7.5, abs=0.02)
    assert rolls - boink == pytest.approx(10.04 + 7.5, abs=0.02)


def test_an_empty_line_adds_nothing_to_a_new_paragraph() -> None:
    assert sized("Lucas past.\n\n\n Beer ook.", gap=7.5) == sized("Lucas past.\nBeer ook.", gap=7.5)


@pytest.mark.parametrize(
    ("text", "sentence"),
    [
        ("BOEM!\nLucas schopt de bal.", "BOEM!"),
        ("Op de bank zit mama. Met haar grote buik.", "Op de bank zit mama."),
        ("‘Klaar voor de race?’ Noah lacht.", "‘Klaar voor de race?’"),
        ("“Kom!”, riep mama. Lucas kwam.", "“Kom!”"),
        ("Wat?! Nu al?", "Wat?!"),
        ("Sst… Lucas slaapt.", "Sst…"),
        ("… en toen was het stil. Heel stil.", "… en toen was het stil."),
        ("Lucas schopt de bal\nover het gras.", "Lucas schopt de bal"),  # geen eindteken: tot de eerste Enter
        ("\n\n  Beer past ook.  \n", "Beer past ook."),
        ("Beer", "Beer"),
        ("", ""),
        ("  \n ", ""),
    ],
)
def test_the_first_sentence_ends_where_a_reader_pauses(text: str, sentence: str) -> None:
    assert first_sentence(text) == sentence


def test_first_sentence_is_loud(backend: Backend, project: Project, whole: SimpleNamespace) -> None:
    """De eerste zin van het boek krijgt vanzelf 30 pt, en alleen die."""
    set_ = sized("‘Klaar voor de race?’ Noah lacht. En Lucas ook.", opening=True, width=200.0)
    assert words_at(set_, LOUD) == ["‘Klaar voor de race?’"]
    assert words_at(set_, NORMAL) == ["Noah lacht. En Lucas ook."]

    assert [(piece.text, piece.size) for piece in drawn(whole.interior, 4)] == [
        ("BOEM!", LOUD), ("Lucas schopt de bal", NORMAL), ("over het gras.", NORMAL),
    ]
    assert {piece.size for piece in drawn(whole.interior, 6)} == {NORMAL}  # plaat 2 begint gewoon

    # Heeft de eerste plaat geen tekst, dan begint het boek bij de eerste tekst die er wel is.
    bare_book(backend, project, ["", "Beer past ook. Precies.", "Lucas past."])
    pages = engine.build_plan(backend, project.id).interior.pages
    assert pages[3].texts == ()
    assert words_at(pages[5].texts[0], LOUD) == ["Beer past ook."]
    assert words_at(pages[7].texts[0], LOUD) == []


@pytest.mark.parametrize(
    ("text", "wanted", "loud"),
    [
        ("‘Drie, twee, één… BROEM!’", "BROEM", ["BROEM!’"]),
        ("De Boemerang zegt Boem.", "Boem", ["Boem."]),  # een stuk van een woord telt niet
        ("boem Boem BOEM", "Boem", ["Boem"]),  # hoofdletters tellen mee
        ("Boink, doet de baby. En nog eens: Boink!", "Boink", ["Boink,", "Boink!"]),  # elke keer dat het er staat
        ("Dan klinkt (BOEM) heel hard.", "BOEM", ["(BOEM)"]),
        ("BOEM-BOEM doet de trom.", "BOEM", ["BOEM-BOEM"]),
        ("‘Ik ook,’ zegt Lucas.", "Ik ook", ["‘Ik ook,’"]),
        ("Dat is mama’s buik, en daar zit mama.", "mama", ["mama."]),  # "mama’s" is een ander woord
        ("Daar\u00a0rolt de bal.", "Daar rolt", ["Daar\u00a0rolt"]),  # een harde spatie zie je op papier niet
        ("Schuif. Schuif. Duw.", "Schuif. Schuif.", ["Schuif. Schuif."]),
    ],
)
def test_emphasis_takes_the_whole_word_with_its_marks(text: str, wanted: str, loud: list[str]) -> None:
    set_ = sized(text, [(wanted, LOUD)], width=400.0)
    assert words_at(set_, LOUD) == loud
    assert set_.unmatched == ()
    assert " ".join(line.text for line in set_.lines) == text  # er verdwijnt of verschijnt geen teken


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ("De Boemerang raakt de bal.", "Boem"),
        ("Een grote trom.", "rom"),
        ("Zo’n dikke buik!", "n dikke buik"),  # een apostrof hoort bij het woord: hier begint geen woord
        ("Dat is mama’s buik.", "mama"),
        ("Boem.", "\u200b"),  # alleen een onzichtbaar teken: dat staat nergens, en zeker niet overal
    ],
)
def test_emphasis_that_is_not_a_whole_word_is_not_found(text: str, wanted: str) -> None:
    set_ = sized(text, [(wanted, LOUD)], width=400.0)
    assert words_at(set_, LOUD) == [] and words_at(set_, NORMAL) == [text]
    assert set_.unmatched == (wanted,)


def test_loud_wins_from_whisper_and_every_size_stands_on_one_line(backend: Backend, project: Project) -> None:
    set_ = sized("Dan zegt BOEM heel zacht iets.", [("zegt BOEM heel zacht", WHISPER), ("BOEM", LOUD)], width=400.0)
    assert words_at(set_, LOUD) == ["BOEM"]
    assert words_at(set_, WHISPER) == ["zegt", "heel zacht"]
    assert words_at(set_, NORMAL) == ["Dan", "iets."]
    assert set_ == sized("Dan zegt BOEM heel zacht iets.", [("BOEM", LOUD), ("zegt BOEM heel zacht", WHISPER)], width=400.0)

    # In de PDF staan de stukken van één regel op dezelfde lijn, in hun eigen grootte.
    bare_book(backend, project, ["Kijk.", "Boink, doet de baby."], emphasis={1: [{"text": "Boink", "kind": "loud"}]})
    pieces = drawn(engine.render_interior(backend, engine.build_plan(backend, project.id)), 6)
    assert [(piece.text, piece.size) for piece in pieces] == [("Boink,", LOUD), ("doet de baby.", NORMAL)]
    assert pieces[0].y == pieces[1].y


def test_the_same_words_cannot_be_loud_and_whispered(backend: Backend, project: Project) -> None:
    both = [{"text": "Boink", "kind": "loud"}, {"text": "Boink", "kind": "whisper"}]
    with pytest.raises(ValidationError, match="één keer hard en één keer fluisterend. Kies er één"):
        bare_book(backend, project, ["Boink."], emphasis={0: both})
    with pytest.raises(ValidationError, match="Kies er één"):
        measure_story("Boink.", emphasis=both)


def test_unknown_emphasis_blocks(backend: Backend, project: Project) -> None:
    """Een hard of fluisterwoord dat niet precies zo in de tekst staat, wordt nooit stilletjes overgeslagen."""
    words = {
        1: [{"text": "Boem", "kind": "loud"}, {"text": "bal", "kind": "whisper"}],  # "Boem" zit alleen in "Boemerang"
        2: [{"text": "PATS", "kind": "loud"}, {"text": "Sst", "kind": "whisper"}],
        3: [{"text": "Hé!", "kind": "loud"}],  # deze scène heeft geen tekst
    }
    scenes = bare_book(backend, project, ["BOEM!", "De Boemerang raakt de bal.", "Stil.", ""], emphasis=words)
    plan = engine.build_plan(backend, project.id)

    first, second, third = found(plan, "emphasis_unmatched")
    assert [item.scene_id for item in (first, second, third)] == [scene.id for scene in scenes[1:]]
    assert "Plaat 2" in first.where
    assert "“Boem”" in first.message and "“bal”" not in first.message
    assert "“PATS”, “Sst”" in second.message
    assert "“Hé!”" in third.message
    for finding in (first, second, third):
        assert finding.severity == ERROR
        assert [blocks_output(finding, kind) for kind in ("review", "released", "final")] == [False, True, True]
    assert measure_story("De Boemerang raakt de bal.", emphasis=words[1]).unmatched == ("Boem",)


def test_an_opening_quote_hangs_outside_the_column(whole: SimpleNamespace) -> None:
    """De letters staan recht onder elkaar op 28 mm; alleen het openende aanhalingsteken steekt 0,6 mm uit."""
    quote, plain = drawn(whole.interior, 8)[0], drawn(whole.interior, 6)[0]
    assert quote.text.startswith("‘Ik ook!’")
    assert plain.x - DEFAULT_SPEC.bleed_x_mm == pytest.approx(28.0, abs=0.01)
    assert quote.x - DEFAULT_SPEC.bleed_x_mm == pytest.approx(27.4, abs=0.01)
    # Naar verhouding van de letter, en niet bij een weglatingsteken dat bij het woord hoort.
    assert sized("‘BOEM!’", [("BOEM!", LOUD)]).lines[0].hang_mm == pytest.approx(0.6 * LOUD / NORMAL)
    assert sized("’s Avonds is het stil.").lines[0].hang_mm == 0.0


def test_too_long_text_says_how_many_lines(backend: Backend, project: Project) -> None:
    """Past een tekst niet, dan wordt hij korter. De letters worden nooit kleiner."""
    word = "voetbalwedstrijdjes"  # twee passen er niet naast elkaar: elk woord is één regel van 9,21 mm

    def lines(count: int) -> str:
        return " ".join([word] * count)

    assert measure_story(lines(17)).fits  # 17 regels zijn 156,6 mm, 18 regels 165,8 mm
    for count, excess in ((17, 0), (18, 1), (19, 2), (20, 3), (30, 13)):
        measure = measure_story(lines(count))
        assert (measure.line_count, measure.excess_lines, measure.fits) == (count, excess, excess == 0)
        assert measure.frame_height_mm == pytest.approx(165.0)
        assert measure_story(lines(count - excess)).fits  # zoveel regels eraf is genoeg

    bare_book(backend, project, ["BOEM!", lines(18), lines(20), "Beer past."])
    plan = engine.build_plan(backend, project.id)
    one, three = found(plan, "text_overflow")
    assert "pagina 6–7 is te lang: er moet 1 regel af" in one.message
    assert "pagina 8–9 is te lang: er moeten 3 regels af" in three.message
    for finding in (one, three):
        assert finding.severity == ERROR and blocks_output(finding, "released") and not blocks_output(finding, "review")
        assert "Maak de tekst korter" in finding.message and "nooit kleiner" in finding.message
        assert "pt" not in finding.message  # er wordt geen andere lettergrootte voorgesteld
    sizes = {run.size_pt for page in plan.interior.pages for text in page.texts if text.role == "story"
             for line in text.lines for run in line.runs}
    assert sizes == {NORMAL, LOUD}
    # Ook wie erom vraagt, krijgt geen kleinere letter voorgesteld: alleen welke platen te lang zijn.
    advice = engine.propose_font_size(plan.book)
    assert (advice.current, advice.fits, advice.proposed, advice.sizes) == (NORMAL, False, None, ())
    assert [(fit.pages, fit.excess_lines) for fit in advice.overflowing] == [((6, 7), 1), ((8, 9), 3)]


def test_a_very_long_paragraph_is_filled_line_by_line() -> None:
    """Meer dan 40 regels past nooit op een plaat: dan zoekt de code niet meer naar de mooiste verdeling. Er verdwijnt
    niets, en elke regel is zo vol als hij kan."""
    text = " ".join(["Lucas schopt de bal over het gras."] * 40)
    set_ = sized(text)
    assert len(set_.lines) > 40 and " ".join(line.text for line in set_.lines) == text
    for line, following in zip(set_.lines, set_.lines[1:], strict=False):
        one_more = f"{line.text} {following.text.split()[0]}"
        assert line.width_mm <= 92.0 < sized(one_more, width=1000.0).lines[0].width_mm


def test_a_word_wider_than_the_column_blocks(backend: Backend, project: Project) -> None:
    word = "Verjaardagsfeestvoorbereidingen"
    measure = measure_story(f"Zij doet {word}.")
    assert measure.too_wide == (f"{word}.",) and not measure.fits and measure.excess_lines == 0
    bare_book(backend, project, ["BOEM!", f"Zij doet {word}."])
    plan = engine.build_plan(backend, project.id)
    (finding,) = [item for item in plan.findings if word in item.message]
    assert finding.severity == ERROR and blocks_output(finding, "released")


def random_story(rng: random.Random) -> tuple[str, list[dict]]:
    """Een willekeurige tekst met aanhalingen, lange woorden, lege regels, en harde en fluisterwoorden."""
    words = ["Lucas", "mama’s", "buik", "bal", "BOINK!", "‘Ik", "ook!’", "roept", "de", "een", "onder", "trui", "Schuif.",
             "voetbalwedstrijd", "Verjaardagsfeestvoorbereidingen", "’s", "avonds", "…", "Hé!", "op", "één", "bank."]
    weights = [6] * 13 + [1, 0.15] + [3] * 7
    paragraphs = [
        " ".join(rng.choices(words, weights, k=rng.randint(1, 14))) for _ in range(rng.randint(1, 9))
    ]
    text = rng.choice(["\n", "\n\n", "\r\n"]).join(paragraphs)
    options = ["BOINK!", "Ik ook!", "bal", "Schuif.", "Boem", "de een", "buik"]
    emphasis = [
        {"text": part, "kind": rng.choice(["loud", "whisper"])} for part in rng.sample(options, rng.randint(0, 4))
    ]
    return text, emphasis


def test_measure_story_equals_the_book(backend: Backend) -> None:
    """``measure_story`` en het echte boek geven precies dezelfde maten, ook bij te lange teksten en te brede woorden."""
    rng = random.Random(20261226)
    outcomes = set()
    for _book in range(6):
        project = backend.projects.create("Lucas")
        stories = [random_story(rng) for _ in range(8)]
        scenes = bare_book(
            backend, project, [text for text, _ in stories], emphasis={n: words for n, (_, words) in enumerate(stories)}
        )
        plan = engine.build_plan(backend, project.id)
        for index, ((text, emphasis), scene) in enumerate(zip(stories, scenes, strict=True)):
            measure = measure_story(text, emphasis=emphasis, opening=index == 0)
            page = plan.interior.pages[3 + 2 * index]
            (placed,) = [item for item in page.texts if item.role == "story"]
            assert page.scene_id == scene.id
            assert measure.line_count == len(placed.lines)
            assert measure.height_mm == pytest.approx(placed.box.h, abs=1e-9)
            assert measure.frame_height_mm == pytest.approx(placed.frame.h, abs=1e-9)
            assert measure.too_wide == placed.too_wide and measure.unmatched == placed.unmatched
            assert measure.fits == (not placed.overflow)
            findings = [item for item in plan.findings if item.scene_id == scene.id and item.severity == ERROR]
            assert ("emphasis_unmatched" in codes(findings)) == bool(measure.unmatched)
            overflow = [item for item in findings if item.code == "text_overflow" and "is te lang" in item.message]
            assert len(overflow) == (measure.excess_lines > 0)
            if overflow:
                assert f" {measure.excess_lines} regel" in overflow[0].message
            outcomes.add((measure.fits, bool(measure.excess_lines), bool(measure.too_wide), bool(measure.unmatched)))
    # De steekproef raakt elk geval: past, te lang, te breed, en nadruk die er niet staat.
    assert {(True, False, False, False), (False, True, False, True)} <= outcomes
    assert any(too_wide for _fits, _excess, too_wide, _unmatched in outcomes)


def test_measure_story_needs_no_book_and_refuses_nonsense() -> None:
    empty = measure_story("")
    assert (empty.fits, empty.line_count, empty.height_mm, empty.excess_lines) == (True, 0, 0, 0)
    assert dataclasses.is_dataclass(empty) and empty == measure_story("  \n ")
    assert measure_story("Boink", emphasis=({"text": "Boink", "kind": "loud"},)).height_mm > measure_story("Boink").height_mm
    for wrong in (None, 12, ["Boink"], b"Boink"):
        with pytest.raises(ValidationError, match="De verhaaltekst is geen tekst"):
            measure_story(wrong)  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="half teken") as refusal:
        measure_story("Boink \ud83d!")
    assert "\ud83d" not in str(refusal.value)
    for wrong in ("BOINK!", [{"text": "BOINK!"}], [{"text": "BOINK!", "kind": "hard"}], [{"text": " ", "kind": "loud"}]):
        with pytest.raises(ValidationError):
            measure_story("BOINK!", emphasis=wrong)  # type: ignore[arg-type]


# ----------------------------------------------------------------------------
# De 24 pagina's
# ----------------------------------------------------------------------------


def test_twenty_four_pages_in_the_fixed_order(whole: SimpleNamespace) -> None:
    pages = whole.pages
    assert [page.kind for page in pages] == FIXED_ORDER
    assert [page.number for page in pages] == list(range(1, 25))
    assert len(PdfReader(io.BytesIO(whole.interior)).pages) == 24
    assert blocking(whole.plan, "final") == [] and engine.check_exact_text(whole.plan, whole.interior) == []

    on_paper = {number: [(piece.text, piece.size) for piece in drawn(whole.interior, number)] for number in range(1, 25)}
    # 1: de titel, minstens 30 pt, met de ondertitel; pagina 1 ligt rechts.
    (title, title_size), subtitle = on_paper[1]
    assert (title, subtitle) == ("Lucas en de bal", ("Een boek voor Lucas", WHISPER)) and title_size >= LOUD
    assert pages[0].side == "right"
    # 2-3: links de opdracht en daaronder de namen, in de volgorde van het portret; één beeld over twee pagina's.
    assert on_paper[2] == [("Voor Lucas", NORMAL), ("mama, Lucas en mami", WHISPER)] and on_paper[3] == []
    dedication, names = drawn(whole.interior, 2)
    assert names.y > dedication.y and names.x == dedication.x
    assert len({page.images[0].image.id for page in pages[1:3]}) == 1
    # 4-19: elke scène op twee pagina's, links de tekst.
    for index, scene in enumerate(whole.scenes):
        left, right = pages[3 + 2 * index], pages[4 + 2 * index]
        assert (left.side, right.side) == ("left", "right")
        assert left.scene_id == right.scene_id == scene.id
        assert [text.role for text in left.texts] == ["story"] and right.texts == ()
        assert flat_text(whole.interior, left.number) == " ".join(V2_TEXTS[index].split())
    # 20-21: de lijst met vijf nummers, en vijf cirkels met dezelfde nummers.
    expected = [("Zoek mee", LOUD)]
    for number in range(1, 6):
        expected += [(str(number), NORMAL), (f"ding {number}", NORMAL)]
    assert on_paper[20] == expected
    assert on_paper[21] == [(str(number), WHISPER) for number in range(1, 6)]
    assert len(pages[20].images) == 5
    # 22-24: de vragen, een kader om in te tekenen, en het colofon in kleine letters onderaan.
    assert on_paper[22] == [("Samen praten", LOUD), ("Wat zie jij?", NORMAL), ("Wie zit er op de bank?", NORMAL)]
    assert on_paper[23] == [("Teken jouw eigen bal.", NORMAL)]
    assert {size for _text, size in on_paper[24]} == {10.0}
    assert min(piece.y for piece in drawn(whole.interior, 24)) > 150
    assert flat_text(whole.interior, 24) == " ".join(V2_BOOK_LAYOUT["colophon"].split())


def test_every_letter_in_a_v2_book_is_liberation_serif(whole: SimpleNamespace) -> None:
    fonts = {name.split("+")[-1]: embedded for name, embedded in inspect_pdf(whole.interior).fonts}
    assert fonts == {"LiberationSerif": True}  # binnenin alleen de gewone letter, en ingesloten
    assert {name.split("+")[-1] for name, _embedded in inspect_pdf(whole.cover).fonts} == {
        "LiberationSerif", "LiberationSerif-Bold",
    }
    colors = {text.style.color for page in (*whole.pages, whole.plan.cover) for text in page.texts}
    assert colors == {V2_INK} and V2_INK == pytest.approx((0x45 / 255, 0x2E / 255, 0x1E / 255))


def test_pages_without_a_plate_are_paper_and_leave_the_edge_free(whole: SimpleNamespace) -> None:
    """Papierkleur tot en met de afloop, en in de 10 mm langs de snijlijn staat niets."""
    for number in (1, 20, 21, 22, 23, 24):
        raster, page = whole.rasters[number - 1], whole.pages[number - 1]
        filled = off_paper(np.asarray(raster.convert("RGB")).astype(int))
        rows, columns = np.nonzero(filled)
        scale = raster.width / page.width_mm
        trim = page.guides.trim
        assert columns.min() / scale >= trim.x + 10 and columns.max() / scale <= trim.right - 10
        assert rows.min() / scale >= trim.y + 10 and rows.max() / scale <= trim.bottom - 10
    for page in whole.pages:
        assert page.background == V2_PAPER
        for text in page.texts:
            assert page.guides.trim.inset(10.0).contains(text.box)
            assert all(safe.contains(text.box) for safe in page.guides.safe)


@pytest.mark.parametrize("count", [1, 5, 7])
def test_fewer_than_eight_plates_leave_visible_gaps(backend: Backend, project: Project, count: int) -> None:
    bare_book(backend, project, V2_TEXTS[:count])
    plan = engine.build_plan(backend, project.id)
    assert [page.kind for page in plan.interior.pages] == FIXED_ORDER
    pdf = engine.render_interior(backend, plan)
    assert f"Hier ontbreekt nog plaat {count}: Plaat {count}" in flat_text(pdf, 3 + 2 * count)
    for plate in range(count + 1, 9):
        left = 2 + 2 * plate
        assert flat_text(pdf, left) == f"Hier ontbreekt nog de tekst van plaat {plate}."
        assert f"Hier ontbreekt nog plaat {plate}." in flat_text(pdf, left + 1)
    (finding,) = found(plan, "v2_scene_count")
    assert f"heeft 8 verhaalplaten; dit boek heeft er {count}." in finding.message
    assert ("Voeg 1 scène toe" if count == 7 else f"Voeg {8 - count} scènes toe") in finding.message
    assert blocks_output(finding, "released") and blocks_output(finding, "final") and not blocks_output(finding, "review")


def test_more_than_eight_plates_all_stay_in_the_book_and_block(backend: Backend, project: Project) -> None:
    scenes = bare_book(backend, project, [f"Tekst van plaat {number}." for number in range(1, 11)])
    plan = engine.build_plan(backend, project.id)
    assert plan.page_count == 28  # er verdwijnt niets stilletjes
    assert [page.kind for page in plan.interior.pages] == [*FIXED_ORDER[:3], *["scene"] * 20, *FIXED_ORDER[-5:]]
    pdf = engine.render_interior(backend, plan)
    assert [flat_text(pdf, 4 + 2 * index) for index in range(10)] == [scene.story_text for scene in scenes]
    (finding,) = found(plan, "v2_scene_count")
    assert "Haal 2 scènes weg" in finding.message and "langer dan 24 pagina's" in finding.message
    assert blocks_output(finding, "released") and not blocks_output(finding, "review")


def test_not_square_page_scales(backend: Backend, project: Project, whole: SimpleNamespace) -> None:
    """Het tekstvak schaalt mee met de bladzijde; de letters en het wit tussen alinea's blijven even groot."""
    # Een andere afloop links en rechts dan boven en onder: op de afgesneden bladzijde verandert er niets.
    make_v2_book(backend, project, emphasis={4: BOINK, 7: WHISPERED}, subtitle="Een boek voor Lucas", back_text="Lucas past.")
    confirm_spec(backend, **NOT_SQUARE)
    plan = engine.build_plan(backend, project.id)
    assert blocking(plan, "final") == []
    shift = plan.book.spec.bleed_x_mm - DEFAULT_SPEC.bleed_x_mm
    assert shift == 2.0
    for page, same in zip(plan.interior.pages, whole.pages, strict=True):
        assert len(page.texts) == len(same.texts)
        for text, other in zip(page.texts, same.texts, strict=True):
            assert [line.text for line in text.lines] == [line.text for line in other.lines]
            assert text.box.x - shift == pytest.approx(other.box.x) and text.box.y == pytest.approx(other.box.y)

    # Een echt ander formaat: 200 bij 260 mm.
    spec = dataclasses.replace(
        plan.book.spec, trim_width_mm=200.0, trim_height_mm=260.0, page_width_mm=210.0, page_height_mm=266.0
    )
    book = dataclasses.replace(plan.book, spec=spec)
    interior = build_interior(book)
    assert [page.kind for page in interior.pages] == FIXED_ORDER
    index, frame = text_zone_frame(spec, V2_TEXT_ZONE)
    trim = interior.pages[3].guides.trim
    assert index == 0
    assert (frame.x - trim.x) / 200 == pytest.approx(28 / 210) and frame.w / 200 == pytest.approx(92 / 210)
    assert (frame.y - trim.y) / 260 == pytest.approx(22.5 / 210) and frame.h / 260 == pytest.approx(165 / 210)
    for page in interior.pages:
        for text in page.texts:
            assert trim.inset(10.0).contains(text.box), (page.number, text.role)
        for placed in page.images:
            if placed.circle is not None:
                assert placed.circle.w == pytest.approx(placed.circle.h) == pytest.approx(60 / 210 * 200)
    sizes = {run.size_pt for page in interior.pages for text in page.texts if text.role == "story"
             for line in text.lines for run in line.runs}
    assert sizes == {NORMAL, LOUD, WHISPER}
    bank, climbs = [text for text in interior.pages[5].texts if text.role == "story"][0].lines[-2:]
    assert climbs.baseline_mm - bank.baseline_mm == pytest.approx(9.21 + 7.5, abs=0.006)
    findings = check_book(book, interior, build_cover(book, len(interior.pages)))
    assert "text_in_unsafe_zone" not in codes(findings) and "text_overflow" not in codes(findings)


def test_the_fixed_sizes_in_plain_words_are_those_of_the_book() -> None:
    """Wat het scherm als vaste maten toont, uitgeschreven zoals in Standaard V2, deel 2, en waar de tekst echt staat."""
    sizes = dict(engine.v2_fixed_sizes())
    assert sizes == {
        "Het boek": "24 pagina's, met 8 platen over twee pagina's",
        "Letter": "Liberation Serif",
        "Kleuren": "letters #452E1E op papier #FDEBD4",
        "Gewone tekst": "21,4 punten, links uitgelijnd",
        "Harde woorden, en de eerste zin van het boek": "30 punten",
        "Fluisterwoorden": "19 punten",
        "Hoogte van een regel": "1,22 keer de grootste letter op die regel",
        "Extra ruimte tussen twee alinea's": "7,5 mm",
        "Tekstvak": "28 tot 120 mm van links en 22,5 tot 187,5 mm van boven",
        "Plaat": "twee keer zo breed als hoog; de linker 30% is leeg papier",
        "Rond de vouw": "geen gezicht of hand van 46% tot 54% van de breedte",
        "Langs de rand": "niets belangrijks binnen 10 mm",
    }
    spec = dataclasses.replace(
        DEFAULT_SPEC, trim_width_mm=200.0, trim_height_mm=260.0, page_width_mm=210.0, page_height_mm=266.0
    )
    other = dict(engine.v2_fixed_sizes(spec))
    assert {name for name, size in other.items() if size != sizes[name]} == {"Tekstvak"}  # alleen het tekstvak schaalt
    _index, frame = text_zone_frame(spec, V2_TEXT_ZONE)
    left, top = spec.bleed_x_mm, spec.bleed_y_mm
    numbers = [float(word.replace(",", ".")) for word in other["Tekstvak"].split() if word[0].isdigit()]
    edges = (frame.x - left, frame.right - left, frame.y - top, frame.bottom - top)
    assert numbers == [pytest.approx(edge, abs=0.005) for edge in edges]


def test_names_are_one_line_in_the_order_of_the_portrait() -> None:
    assert names_line(["papa", "Noah", "mama"]) == "papa, Noah en mama"
    assert names_line(["mama", "Lucas"]) == "mama en Lucas"
    assert names_line(["Emma"]) == "Emma" and names_line([]) == ""


# ----------------------------------------------------------------------------
# De vaste vorm
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "fixed"),
    [
        ({"font_family": "eb_garamond"}, "de letter Liberation Serif"),
        ({"font_size": 20}, "gewone tekst van 21,4 pt"),
        ({"font_size": 21}, "gewone tekst van 21,4 pt"),
        ({"text_color": "#000000"}, "de tekstkleur #452E1E"),
        ({"text_align": "center"}, "links uitgelijnde tekst"),
        ({"line_spacing": 1.4}, "regelafstand 1,22"),
        ({"text_zone": {"left": 6, "right": 32, "top": 12, "bottom": 88}}, "het tekstvak van 28 tot 120 mm"),
        ({"page_count": 32}, "24 pagina's"),
        ({"font_size": True}, "gewone tekst van 21,4 pt"),
        ({"font_size": float("nan")}, "gewone tekst van 21,4 pt"),
        ({"text_zone": None}, "het tekstvak van 28 tot 120 mm"),
    ],
)
def test_v2_refuses_other_typography(backend: Backend, project: Project, change: dict, fixed: str) -> None:
    scene = backend.scenes.create(project.id, "Plaat 1", "BOEM!")
    layout = v2_layout([scene.id])
    backend.books.save_layout(project.id, layout)
    with pytest.raises(ValidationError) as refusal:
        backend.books.save_layout(project.id, {**layout, **change})
    assert "Standaard V2 ligt dit vast" in str(refusal.value) and fixed in str(refusal.value)
    assert "de boekvorm “Vrij" in str(refusal.value)
    assert len(stored_layouts(backend, project.id)) == 1


def test_v2_refuses_another_arrangement_per_scene(backend: Backend, project: Project) -> None:
    scene = backend.scenes.create(project.id, "Plaat 1", "BOEM!")
    layout = v2_layout([scene.id])
    for own, reason in (
        ({"template": "spread"}, "heeft elke scène de indeling"),
        ({"text_zone": {"left": 6, "right": 32, "top": 12, "bottom": 88}}, "het tekstvak van 28 tot 120 mm"),
    ):
        with pytest.raises(ValidationError, match=reason):
            backend.books.save_layout(project.id, {**layout, "scenes": {str(scene.id): own}})
    with pytest.raises(ValidationError, match="geen slotpagina"):
        backend.books.save_layout(project.id, {**layout, "closing_text": "Einde."})


def test_the_free_format_refuses_the_v2_parts(backend: Backend, project: Project) -> None:
    scene = backend.scenes.create(project.id, "Plaat 1", "BOEM!")
    for change, part in (
        ({"portrait": {"names": ["mama"]}}, "gezinsportret"),
        ({"search": {"items": [{"text": "de bal"}]}}, "Zoek mee"),
        ({"talk": {"questions": ["Wat zie jij?"]}}, "Samen praten"),
        ({"colophon": "Gemaakt voor Lucas."}, "olofon"),
        ({"scenes": {str(scene.id): {"template": "v2_spread"}}}, "hoort alleen bij de boekvorm"),
        ({"scenes": {str(scene.id): {"emphasis": BOINK}}}, "harde en fluisterwoorden horen alleen bij"),
    ):
        with pytest.raises(ValidationError) as refusal:
            backend.books.save_layout(project.id, change)
        assert part in str(refusal.value) and "Standaard V2" in str(refusal.value)
    assert stored_layouts(backend, project.id) == []


# ----------------------------------------------------------------------------
# Wat ontbreekt, is te zien en houdt drukken tegen
# ----------------------------------------------------------------------------


def test_missing_parts_are_visible_and_block(backend: Backend, project: Project) -> None:
    """Een boek met alleen tekst: een review-PDF kan, met op elke plek een vak dat zegt wat er nog moet komen."""
    bare_book(backend, project, V2_TEXTS[:7], colophon="", dedication="")
    confirm_spec(backend)
    plan = engine.build_plan(backend, project.id)
    missing = {
        "cover_image_missing", "image_missing", "portrait_missing", "portrait_names_missing", "v2_scene_count",
        "search_incomplete", "talk_questions_missing", "drawing_prompt_missing", "colophon_missing",
    }
    assert set(blocking(plan, "released")) == set(blocking(plan, "final")) == missing
    assert blocking(plan, "review") == []

    export = engine.export_output(backend, project.id, "review", is_mock=False, actor=TEST_ACTOR)
    pdf = backend.books.read_export(export, "interior")  # één PDF: de kaft, dan pagina 1 tot en met 24
    shown = {number: flat_text(pdf, number + 1) for number in range(1, 25)}
    assert shown[2] == "Hier ontbreken nog de namen bij het gezinsportret, van links naar rechts."
    assert shown[3] == "Hier ontbreekt nog het gezinsportret."
    assert shown[5] == "Hier ontbreekt nog plaat 1: Plaat 1"
    assert shown[18] == "Hier ontbreekt nog de tekst van plaat 8."
    assert shown[20] == "Zoek mee Hier ontbreken nog 5 dingen om te zoeken."
    assert shown[21] == "1 2 3 4 5"
    assert shown[22] == "Samen praten Hier ontbreken nog de vragen om samen over te praten."
    assert shown[23] == "Hier ontbreekt nog de tekenopdracht."
    assert shown[24] == "Hier ontbreekt nog het colofon."

    for kind in ("released", "final"):
        with pytest.raises(engine.ExportBlocked) as refusal:
            engine.export_output(backend, project.id, kind, is_mock=False, actor=TEST_ACTOR)
        assert missing <= set(codes(refusal.value.findings))


def test_each_missing_part_blocks_on_its_own(backend: Backend, project: Project) -> None:
    make_v2_book(backend, project)
    settings, _saved = engine.current_settings(backend, project.id)
    assert blocking(engine.build_plan(backend, project.id), "final") == []
    portrait, items = settings["portrait"], settings["search"]["items"]

    def items_with(**change) -> dict:
        return {"items": [*items[:4], {**items[4], **change}]}

    for change, code, part in (
        ({"portrait": {**portrait, "image_id": None}}, "portrait_missing", "nog geen gezinsportret gekozen"),
        ({"portrait": {**portrait, "names": []}}, "portrait_names_missing", "geen namen"),
        ({"search": {"items": items[:4]}}, "search_incomplete", "er ontbreekt er nog 1"),
        ({"search": {"items": items[:2]}}, "search_incomplete", "er ontbreken er nog 3"),
        ({"search": items_with(scene_id=None)}, "search_incomplete", "nummer 5 (“ding 5”): er is nog geen plaat"),
        ({"search": items_with(x=None)}, "search_incomplete", "nummer 5 (“ding 5”): de plek op de plaat is nog niet"),
        ({"search": items_with(x=0.2)}, "search_incomplete", "nummer 5 (“ding 5”): de gekozen plek ligt in de lege"),
        ({"talk": {**settings["talk"], "questions": []}}, "talk_questions_missing", "geen vragen"),
        ({"talk": {**settings["talk"], "drawing_prompt": ""}}, "drawing_prompt_missing", "geen opdracht"),
        ({"colophon": " \n"}, "colophon_missing", "colofon is leeg"),
    ):
        plan = relayout(backend, project, settings, **change)
        assert blocking(plan, "released") == blocking(plan, "final") == [code], change
        assert blocking(plan, "review") == []
        assert part in found(plan, code)[0].message
        assert engine.check_exact_text(plan, engine.render_interior(backend, plan, quality="preview")) == []
    # De opdracht, de ondertitel en de tekst op de achterkant mogen wel leeg blijven.
    plan = relayout(backend, project, settings, dedication="", subtitle="", back_text="")
    assert blocking(plan, "final") == []


def test_portrait_counts_as_a_printed_picture(backend: Backend, project: Project) -> None:
    """Het gezinsportret telt overal mee waar een plaat meetelt."""
    make_v2_book(backend, project)
    settings, _saved = engine.current_settings(backend, project.id)
    before = engine.build_plan(backend, project.id)
    portrait = before.book.portrait_image
    assert portrait is not None and not before.is_mock
    assert [page.images[0].image.id for page in before.interior.pages[1:3]] == [portrait.id] * 2

    # De vingerafdruk verandert mee; een mockportret maakt het boek een mock.
    other = approve_image(
        backend,
        backend.images.import_generated(project.id, v2_artwork(variant=9), "ander.png", generator="mock:portret"),
    )
    plan = relayout(backend, project, settings, portrait={**settings["portrait"], "image_id": other.id})
    assert plan.fingerprint != before.fingerprint
    assert plan.is_mock and engine.mock_images(plan.book) == [(other, "Gezinsportret")]
    with pytest.raises(engine.ExportBlocked):  # niet als mock gemarkeerd
        engine.export_output(backend, project.id, "review", is_mock=False, actor=TEST_ACTOR)
    export = engine.export_output(backend, project.id, "review", is_mock=True, actor=TEST_ACTOR)
    assert export.manifest["portrait"] == {
        "image_id": other.id, "image_sha256": other.sha256, "names": ["mama", "Lucas", "mami"],
    }

    # Te weinig beeldpunten, een verkeerde vorm of een beschadigd bestand: precies als bij een plaat.
    small = approve_image(backend, backend.images.import_generated(project.id, picture((800, 400), V2_PAPER_COLOR), "k.png"))
    plan = relayout(backend, project, settings, portrait={**settings["portrait"], "image_id": small.id})
    (low,) = found(plan, "image_low_resolution")
    assert "2552 × 1276" in low.message and "Kies een indeling" not in low.message
    plan = relayout(backend, project, settings)
    path = backend.images.path(portrait)
    original = path.read_bytes()
    path.write_bytes(v2_artwork(variant=7))  # iemand verwisselt het bestand op schijf
    plan = engine.build_plan(backend, project.id)
    assert blocking(plan) == ["portrait_missing"]
    assert "niet meer het bestand dat is geïmporteerd" in found(plan, "portrait_missing")[0].message
    export = engine.export_output(backend, project.id, "review", is_mock=False, actor=TEST_ACTOR)
    assert export.manifest["portrait"]["image_id"] is None  # het verwisselde bestand komt ook niet in de review-PDF
    assert "Hier ontbreekt nog het gezinsportret." in flat_text(backend.books.read_export(export, "interior"), 4)
    path.unlink()
    (gone,) = found(engine.build_plan(backend, project.id), "portrait_missing")
    assert "ontbreekt in de opslag" in gone.message
    # Eén ander teken in het bestand, en even groot: dat blijkt pas als een export elk bestand narekent. Dan stopt hij.
    path.write_bytes(original[:-20] + bytes([original[-20] ^ 0xFF]) + original[-19:])
    assert blocking(engine.build_plan(backend, project.id)) == []
    with pytest.raises(engine.ExportBlocked) as refusal:
        engine.export_output(backend, project.id, "review", is_mock=False, actor=TEST_ACTOR)
    assert [(finding.code, finding.where) for finding in refusal.value.findings] == [("portrait_missing", "Gezinsportret")]
    path.write_bytes(original)
    assert blocking(engine.build_plan(backend, project.id)) == []

    # Wat er bij het drukken met het beeld gebeurt, staat erbij, net als bij een plaat.
    see_through = Image.open(io.BytesIO(v2_artwork(variant=6))).convert("RGBA")
    see_through.putpixel((see_through.width - 1, 0), (0, 0, 0, 0))
    glass = approve_image(backend, backend.images.import_generated(project.id, encoded(see_through), "glas.png"))
    plan = relayout(backend, project, settings, portrait={**settings["portrait"], "image_id": glass.id})
    (note,) = found(plan, "image_converted")
    assert (note.where, note.page, note.blocking) == ("Gezinsportret", 2, False) and "doorzichtige delen" in note.message
    relayout(backend, project, settings)

    # Afgekeurd of gearchiveerd: er komt nooit stilletjes een ander beeld voor in de plaats.
    backend.images.set_status(portrait.id, "rejected")
    plan = engine.build_plan(backend, project.id)
    assert "is afgekeurd" in found(plan, "portrait_missing")[0].message
    assert plan.book.portrait_image is None and plan.interior.pages[1].images == ()


# ----------------------------------------------------------------------------
# "Zoek mee": ronde uitsneden op ware grootte
# ----------------------------------------------------------------------------


def test_search_crops_are_never_enlarged(whole: SimpleNamespace) -> None:
    """Een ding is in de cirkel precies zo groot als op de plaat: nagemeten op de gerasterde pagina's."""
    circles = whole.pages[20].images
    assert len(circles) == 5
    for index, placed in enumerate(circles):
        plate = whole.pages[4 + 2 * index]  # de rechterhelft van plaat 1 tot en met 5
        on_plate = plate.images[0]
        assert placed.image.id == on_plate.image.id
        assert placed.dpi == pytest.approx(on_plate.dpi)
        point = on_page(on_plate, 0.66, 0.5)
        side = 40.0  # past helemaal in de cirkel van 60 mm, en het ronde ding op de plaat (36 mm) past er helemaal in
        printed = patch(whole.rasters[plate.number - 1], plate, *point, side)
        cut = patch(whole.rasters[20], whole.pages[20], placed.circle.cx, placed.circle.cy, side)
        lower = slice(len(cut) // 2, None)  # linksboven staat het nummer op de cirkel
        assert off_paper(cut)[lower].all()
        assert np.abs(printed - cut)[lower].mean() < 1.5
        # Drie procent groter zou opvallen: de meting hierboven is dus streng genoeg.
        bigger = Image.fromarray(patch(whole.rasters[plate.number - 1], plate, *point, side / 1.03).astype("uint8"))
        bigger = np.asarray(bigger.resize((len(cut), len(cut)))).astype(int)
        assert np.abs(bigger - cut)[lower].mean() > 1.5


def test_search_circles_are_round_and_lie_on_paper(whole: SimpleNamespace) -> None:
    """Het beeld is in de PDF door een uitsnijpad begrensd: buiten de cirkel is er alleen papier."""
    page, raster = whole.pages[20], whole.rasters[20]
    scale = raster.width / page.width_mm
    pixels = np.asarray(raster.convert("RGB")).astype(int)
    ys, xs = np.mgrid[0 : pixels.shape[0], 0 : pixels.shape[1]] / scale
    inside = np.zeros(pixels.shape[:2], dtype=bool)
    for placed in page.images:
        inside |= np.hypot(xs - placed.circle.cx, ys - placed.circle.cy) <= placed.circle.w / 2 + 0.6
    numbers = np.zeros_like(inside)
    for text in page.texts:  # het nummer staat op de rand van zijn cirkel
        numbers |= np.hypot(xs - text.box.cx, ys - text.box.cy) <= 6.5
    assert not off_paper(pixels)[~inside & ~numbers].any()
    assert off_paper(pixels)[inside].mean() > 0.8
    assert whole.interior.count(b"/SMask") == 0  # geen doorzichtigheid


def test_a_search_point_near_the_edge_moves_inwards_and_says_so(backend: Backend, project: Project) -> None:
    make_v2_book(backend, project)
    settings, _saved = engine.current_settings(backend, project.id)
    items = [dict(item) for item in settings["search"]["items"]]
    for item, (x, y) in zip(items, ((1.0, 1.0), (0.31, 0.5), (0.9, 0.0), (0.66, 0.5), (0.3, 0.5)), strict=True):
        item.update(x=x, y=y)
    plan = relayout(backend, project, settings, search={"items": items})
    cutouts = search_cutouts(plan.book)
    assert [cutout.problem for cutout in cutouts] == [""] * 5  # 30% is net niet meer de lege kant
    for cutout in cutouts:
        left, top, right, bottom = cutout.region
        assert 0.30 - 1e-9 <= left < right <= 1 + 1e-9 and -1e-9 <= top < bottom <= 1 + 1e-9
        assert (right - left) * 432 == pytest.approx(60) == pytest.approx((bottom - top) * 216)
    moved = found(plan, "search_cutout_moved")
    assert [item.message.split("”")[1].split(" (")[0].strip() for item in moved] == [f"nummer {n}" for n in (1, 2, 3, 5)]
    assert not any(finding.blocking for finding in moved)
    assert blocking(plan, "final") == []


def test_a_cutout_can_be_seen_before_it_is_saved(backend: Backend, project: Project) -> None:
    """Het scherm vraagt de cirkel van een ding dat nog niet is opgeslagen: precies dezelfde als daarna in het boek."""
    scenes = make_v2_book(backend, project)
    settings, _saved = engine.current_settings(backend, project.id)
    plan = engine.build_plan(backend, project.id)
    item = {"text": "de bal", "scene_id": scenes[2].id, "x": 0.41, "y": 0.93}
    seen = search_cutout(plan.book, item)
    assert (seen.problem, seen.image) == ("", plan.book.scenes[2].image) and seen.moved_mm > 1
    changed = relayout(backend, project, settings, search={"items": [item, *settings["search"]["items"][1:]]})
    assert search_cutouts(changed.book)[0] == seen
    for change, problem in (
        ({"scene_id": None}, "no_scene"), ({"scene_id": 999}, "no_scene"), ({"x": None}, "no_point"),
        ({"y": None}, "no_point"), ({"x": 0.29}, "empty_side"),
    ):  # fmt: skip
        other = search_cutout(plan.book, {**item, **change})
        assert (other.problem, other.image) == (problem, None), change


# ----------------------------------------------------------------------------
# De platen: 2 op 1, met een leeg tekstvak
# ----------------------------------------------------------------------------


def with_plate(backend: Backend, project: Project, data: bytes) -> tuple[engine.BookPlan, engine.BookPlan]:
    """Twee keer een boek met één scène: dit beeld als plaat, en dit beeld als gezinsportret."""
    scene = backend.scenes.create(project.id, "Plaat 1", "BOEM!")
    image = approve_image(backend, backend.images.import_generated(project.id, data, "plaat.png", scene_id=scene.id))
    layout = v2_layout([scene.id])
    backend.books.save_layout(project.id, {**layout, "portrait": {"image_id": image.id, "names": ["mama"]}})
    as_portrait = engine.build_plan(backend, project.id)
    backend.images.set_status(image.id, "selected")
    backend.books.save_layout(project.id, {**layout, "portrait": {"names": ["mama"]}})
    return engine.build_plan(backend, project.id), as_portrait


@pytest.mark.parametrize(("width", "fine"), [(397, False), (398, True), (400, True), (402, True), (403, False), (300, False)])
def test_plate_must_be_two_to_one(backend: Backend, project: Project, width: int, fine: bool) -> None:
    """Een plaat is 1,99 tot 2,01 keer zo breed als hoog. Er wordt nooit iets uitgerekt."""
    as_plate, as_portrait = with_plate(backend, project, picture((width, 200), V2_PAPER_COLOR))
    for plan, what, page in ((as_plate, "De plaat is", 4), (as_portrait, "Het gezinsportret is", 2)):
        findings = found(plan, "plate_ratio")
        assert len(findings) == (0 if fine else 1)
        for finding in findings:
            assert what in finding.message and f"{width} × 200 pixels" in finding.message
            assert finding.page == page
            assert blocks_output(finding, "released") and not blocks_output(finding, "review")
        (placed,) = plan.interior.pages[page - 1].images
        left, top, right, bottom = placed.crop
        across, down = placed.visible.w / ((right - left) * width), placed.visible.h / ((bottom - top) * 200)
        assert across == pytest.approx(down)  # even groot in de breedte als in de hoogte: alleen bijgesneden


def owner_measure(data: bytes) -> float:
    """Zo meet de eigenaar bij het keuren van een plaat of het tekstvak leeg is (met de papierkleur van de standaard)."""
    pixels = np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).astype(int)
    height, width = pixels.shape[:2]
    box = pixels[int(height * 0.107) : int(height * 0.893), int(width * 0.067) : int(width * 0.286)]
    return float((np.abs(box - np.array(PAPER)).max(2) > 40).mean())


def test_the_paper_measurement_is_the_one_of_the_owner() -> None:
    rng = np.random.default_rng(7)
    noise = np.array(PAPER) - rng.integers(0, 60, size=(300, 600, 3))
    for pixels in (noise, np.full((201, 399, 3), PAPER)):
        data = encoded(Image.fromarray(pixels.clip(0, 255).astype("uint8")))
        image = Image.open(io.BytesIO(data)).convert("RGB")
        share = imaging.share_beside_color(image, PAPER_CHECK_REGION, V2_PAPER, 40)
        assert share == pytest.approx(owner_measure(data), abs=1e-12)
    assert owner_measure(v2_artwork()) == 0


def test_text_box_must_be_empty(backend: Backend, project: Project) -> None:
    """In het tekstvak mag hooguit een half procent iets anders dan papier zijn; dat is een voorlopige grens."""

    def plate(*spots: tuple[tuple[int, int, int, int], str]) -> bytes:
        image = Image.new("RGB", (1276, 638), V2_PAPER_COLOR)
        for box, color in spots:
            ImageDraw.Draw(image).rectangle(box, fill=color)
        return encoded(image)

    # Een vlek van 40 × 15 punten is 0,43 tot 0,45% van het vak, een van 40 × 20 punten 0,57 tot 0,61%.
    small, large = ((150, 200, 189, 214), "#8A4B2A"), ((150, 200, 189, 219), "#8A4B2A")
    whole_plate = (0, 0, 1275, 637)
    for data, fine in (
        (plate(), True),
        (plate(small), True),
        (plate(large), False),
        (plate((whole_plate, "#FDEBAC")), True),  # 40 minder blauw: dat is nog papier
        (plate((whole_plate, "#FDEBAB")), False),  # 41 minder: niet meer
        (plate(((0, 0, 80, 637), "#8A4B2A"), ((400, 0, 1275, 637), "#8A4B2A")), True),  # naast het vak mag alles
        (v2_artwork((1276, 638), empty_until=24.0), False),  # de tekening begint te ver naar links
    ):
        own = backend.projects.create("Lucas")
        for plan, what, page in zip(
            with_plate(backend, own, data), ("De plaat is", "Het gezinsportret is"), (4, 2), strict=True
        ):
            findings = found(plan, "text_zone_not_empty")
            assert len(findings) == (0 if fine else 1)
            for finding in findings:
                assert what in finding.message and "voorlopige grens" in finding.message and V2_PAPER_COLOR in finding.message
                assert finding.page == page
                assert blocks_output(finding, "released") and not blocks_output(finding, "review")


def test_text_on_a_dark_plate_is_also_judged_for_contrast(backend: Backend, project: Project) -> None:
    dark, _portrait = with_plate(backend, project, picture((400, 200), "#5A4030"))
    assert blocks_output(found(dark, "text_low_contrast")[0], "released") == found(dark, "text_low_contrast")[0].blocking
    light, _portrait = with_plate(backend, backend.projects.create("Lucas"), picture((400, 200), V2_PAPER_COLOR))
    assert found(light, "text_low_contrast") == []


def test_text_in_the_margin_of_the_printer_blocks(whole: SimpleNamespace) -> None:
    """De tekst ligt vast op 28 mm van links. Vraagt een drukker meer marge, dan schuift er niets: de controle zegt het."""

    def pages_too_close(margin: float) -> list[int]:
        spec = dataclasses.replace(whole.plan.book.spec, safe_margin_mm=margin)
        book = dataclasses.replace(whole.plan.book, spec=spec)
        interior = build_interior(book)
        findings = check_book(book, interior, build_cover(book, len(interior.pages)), {})
        close = [finding for finding in findings if finding.code == "text_in_unsafe_zone" and finding.page]
        for finding in close:
            assert finding.severity == ERROR and "Daar kan tekst worden afgesneden" in finding.message
            assert f"binnen {margin:g} mm van de snijlijn" in finding.message
        return [finding.page for finding in close]

    assert pages_too_close(12.0) == []
    # Eén melding per pagina, ook als er meer op staat: elke bladzijde met tekst op 28 mm, en de nummers bij de cirkels.
    assert pages_too_close(30.0) == [2, *range(4, 19, 2), 20, 21, 22, 23, 24]


def test_every_text_of_the_book_is_compared_with_the_layout(whole: SimpleNamespace) -> None:
    """``check_exact_text`` kijkt niet alleen of de PDF klopt met de opmaak, maar ook of elke tekst van het boek letter
    voor letter in de opmaak staat. Hier hoort er telkens één tekst anders te zijn dan wat er is opgemaakt."""
    book = whole.plan.book
    portrait, items, talk = book.settings["portrait"], book.settings["search"]["items"], book.settings["talk"]
    first = book.scenes[0]
    assert engine.check_exact_text(whole.plan, whole.interior) == []

    def with_settings(**change) -> dict:
        return {"settings": {**book.settings, **change}}

    for change, page, part, wanted in (
        ({"title": "Lucas en de maan"}, 1, "de titelpagina", "Lucas en de maan"),
        ({"subtitle": "Nog een regel"}, 1, "de titelpagina", "Nog een regel"),
        ({"dedication": "Voor Emma"}, 2, "het gezinsportret", "Voor Emma"),
        (with_settings(portrait={**portrait, "names": ["mami", "Lucas"]}), 2, "het gezinsportret", "mami en Lucas"),
        ({"scenes": (dataclasses.replace(first, scene=dataclasses.replace(first.scene, story_text="Stil.")), *book.scenes[1:])},
         4, "Plaat 1", "Stil."),
        (with_settings(search={"items": [{**items[0], "text": "de maan"}, *items[1:]]}), 20, "“Zoek mee”", "de maan ding 2"),
        (with_settings(talk={**talk, "questions": ["Wie slaapt er?"]}), 22, "“Samen praten”", "Wie slaapt er?"),
        (with_settings(talk={**talk, "drawing_prompt": "Teken de maan."}), 23, "de tekenpagina", "Teken de maan."),
        (with_settings(colophon="Een ander colofon."), 24, "het colofon", "Een ander colofon."),
    ):
        plan = dataclasses.replace(whole.plan, book=dataclasses.replace(book, **change))
        (difference,) = engine.check_exact_text(plan, whole.interior)
        assert (difference.severity, difference.code, difference.page) == (ERROR, "text_not_as_written", page), part
        assert part in difference.message and f"Verwacht: “{wanted}" in difference.message


def test_master_checks_and_v2_checks_do_not_mix(backend: Backend, project: Project, whole: SimpleNamespace) -> None:
    v2_only = {"plate_ratio", "text_zone_not_empty", "v2_scene_count", "portrait_missing", "colophon_missing"}
    make_book(backend, project, ["spread", "page"], text="Lucas past.")
    assert not v2_only & set(codes(engine.build_plan(backend, project.id).findings))
    master = backend.projects.create("Vera")
    make_master_book(backend, master, ["Vera past."])
    assert not v2_only & set(codes(engine.build_plan(backend, master.id).findings))
    assert codes(whole.plan.findings) == ["image_below_target_resolution"] * 10  # 150 ppi mag; 300 is het advies


# ----------------------------------------------------------------------------
# De preview
# ----------------------------------------------------------------------------


def test_preview_shows_the_v2_guides_only_as_guides(whole: SimpleNamespace) -> None:
    """De lege zone (30%), de strook om de vouw (46-54%) en de rand van 10 mm staan op hun plek, en nooit in de PDF."""
    own_colors = {preview.QUIET_ZONE_COLOR, preview.EDGE_COLOR, preview.TEXT_ZONE_COLOR}
    left, right = whole.pages[3].guides, whole.pages[4].guides
    trim = left.trim
    (quiet,), (fold,), (fold_right,) = left.quiet_zones, left.fold_zones, right.fold_zones
    assert quiet.right - trim.x == pytest.approx(0.30 * 420) and right.quiet_zones == ()
    assert fold.x - trim.x == pytest.approx(0.46 * 420) and fold.right == pytest.approx(trim.right)
    assert fold_right.right - right.trim.x == pytest.approx(0.54 * 420 - 210) and fold_right.x == pytest.approx(right.trim.x)
    # Een plaat loopt over de vouw door: daar geldt de rand niet.
    assert left.edges[0].right == pytest.approx(trim.right) and left.edges[0].x == pytest.approx(trim.x + 10)
    assert right.edges[0].x == pytest.approx(right.trim.x) and right.edges[0].right == pytest.approx(right.trim.right - 10)

    def colors(item) -> set:
        return {color for _count, color in item.image.convert("RGB").getcolors(maxcolors=10_000_000)}

    as_file = preview.book_view(whole.pages, whole.rasters, guides=True)
    as_book = preview.book_view(whole.pages, whole.rasters)
    spread = next(index for index, item in enumerate(as_file) if item.pages == (4, 5))
    assert own_colors <= colors(as_file[spread])
    assert not own_colors & colors(as_book[spread])


@pytest.mark.parametrize("size", [(210.0, 210.0), (200.0, 260.0), (260.0, 200.0)], ids=["21x21", "staand", "liggend"])
def test_the_yellow_banner_covers_no_word_and_no_circle(whole: SimpleNamespace, size: tuple[float, float]) -> None:
    """MOCK en meldingen staan in een gele balk bovenaan elke pagina, over het boek heen. Ook onder de hoogste balk die mag,
    blijft op de 24 pagina's elk woord, elke ronde uitsnede en het tekenkader vrij: een proefproductie is gewoon te lezen."""
    width, height = size
    spec = dataclasses.replace(
        whole.plan.book.spec, trim_width_mm=width, trim_height_mm=height, page_width_mm=width + 6, page_height_mm=height + 6
    )
    book = dataclasses.replace(whole.plan.book, spec=spec)
    interior = build_interior(book)
    cover = build_cover(book, len(interior.pages))
    usual = (MOCK_BANNER_TEXT, "Gemaakt met voorlopige standaarden")
    most = usual
    while banner_height_mm(banner_text(width, (*most, "Nog een melding"))) <= BANNER_MAX_SHARE * height:
        most = (*most, "Nog een melding")
    assert len(most) > len(usual)

    pages = review_pages(book, interior, cover, banners=most)
    assert [page.kind for page in pages] == ["front", *FIXED_ORDER]
    for page in pages[1:]:
        (band,) = page.overlay_panels
        tops = [text.box.y for text in page.texts if text.lines]
        tops += [placed.circle.y for placed in page.images if placed.circle is not None]
        tops += [panel.box.y for panel in page.panels if panel.line_color is not None]
        assert min(tops, default=height) >= band.box.bottom, page.label
    # Op de kaft staat de titel hoger; daar blijft hij vrij onder de twee regels van een gewone proefproductie.
    if size == (210.0, 210.0):
        front = review_pages(book, interior, cover, banners=usual)[0]
        assert front.texts and min(text.box.y for text in front.texts) >= front.overlay_panels[0].box.bottom


def test_plate_view_shows_the_circle_where_the_book_cuts(backend: Backend, project: Project, tmp_path) -> None:
    """Het voorbeeld in het scherm: de plaat met een schaal in procenten, en de cirkel precies om de uitsnede."""
    scenes = make_v2_book(backend, project)
    book = engine.build_plan(backend, project.id).book
    cutout = search_cutout(book, {"text": "ding", "scene_id": scenes[0].id, "x": 0.7, "y": 0.4})
    path = backend.images.path(cutout.image)
    plain = np.asarray(preview.plate_view(path)).astype(int)
    marked = np.asarray(preview.plate_view(path, circle=cutout.region, number=3)).astype(int)
    edge = plain.shape[1] - preview.PLATE_VIEW_PX  # de witte rand met de schaal, boven en links even breed
    assert plain.shape == marked.shape == (edge + preview.PLATE_VIEW_PX // 2, edge + preview.PLATE_VIEW_PX, 3)
    # Zonder cirkel is het gewoon de plaat, en de schaal staat ernaast en niet erop.
    with Image.open(path) as plate:
        small = np.asarray(plate.convert("RGB").resize((preview.PLATE_VIEW_PX, preview.PLATE_VIEW_PX // 2), Image.LANCZOS))
    assert (plain[edge:, edge:] == small).all()
    assert (plain[:edge, edge:] < 200).any(axis=2).any(axis=0)[90 - 1 : 90 + 2].any()  # het streepje bij 10%
    # Alles wat verandert, ligt op de rand van de uitsnede (en het nummer), niet erbuiten.
    ys, xs = np.nonzero((plain != marked).any(axis=2))
    left, top, right, bottom = (
        edge + share * size for share, size in zip(cutout.region, (900, 450, 900, 450), strict=True)
    )
    assert (xs.min(), ys.min(), xs.max(), ys.max()) == pytest.approx((left, top, right, bottom), abs=2)
    middle = marked[round((top + bottom) / 2) - 20 : round((top + bottom) / 2) + 20, round((left + right) / 2)]
    assert (middle == plain[round((top + bottom) / 2) - 20 : round((top + bottom) / 2) + 20, round((left + right) / 2)]).all()


def test_plate_view_turns_and_flattens_a_plate_like_the_book_does(tmp_path) -> None:
    """Een gedraaide of doorzichtige plaat ziet er in het voorbeeld net zo uit als in het boek."""
    exif = Image.Exif()
    exif[0x0112] = 6  # een kwartslag naar rechts: zo slaat een camera een liggende foto soms op
    upright = picture((300, 600), "#336699")
    turned = tmp_path / "gedraaid.png"
    with Image.open(io.BytesIO(upright)) as image:
        image.save(turned, exif=exif)
    assert preview.plate_view(turned).height < preview.plate_view(turned).width  # liggend, zoals imaging.load_rgb
    clear = tmp_path / "doorzichtig.png"
    Image.new("RGBA", (200, 100), (0, 0, 0, 0)).save(clear)
    assert preview.plate_view(clear).getpixel((500, 250)) == (255, 255, 255)  # wit, zoals in druk
