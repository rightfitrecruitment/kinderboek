"""Het Production Lab en een boek in Standaard V2 (pakket V2-OPM): de boekvorm kiezen en invullen wat per boek verschilt.

Deze tests klikken door het scherm (Streamlit ``AppTest``, zonder browser). Dat elk onderdeel van het scherm een V2-boek
tekent, staat in test_ui.py; hoe het boek eruitziet, in test_v2_layout.py.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from engine_helpers import (
    TEST_ACTOR,
    approve_image,
    codes,
    make_book,
    make_v2_book,
    picture,
    stored_layouts,
    v2_artwork,
)
from streamlit.testing.v1 import AppTest
from test_ui import open_book, problems, unescape, widget

from kinderboek import engine
from kinderboek.config import ENV_DATA_DIR
from kinderboek.core import Backend, Project, taxonomy
from kinderboek.engine import preview

pytestmark = pytest.mark.ui

SAVE = "Opmaak opslaan"
HARD, SOFT = "Hard (één per regel)", "Fluisterend (één per regel)"
UNSAVED = "Er zijn wijzigingen die nog niet zijn opgeslagen."


@pytest.fixture(autouse=True)
def lab(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Het Lab gebruikt de datamap van deze test."""
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))


def open_layout(project: Project, **state: object) -> AppTest:
    at = open_book(project.id, "layout", actor_name=TEST_ACTOR, **state)
    assert problems(at) == []
    return at


def shown(at: AppTest) -> str:
    """Alle gewone tekst op het scherm, zoals een mens hem leest."""
    return unescape("\n".join(element.value for element in (*at.markdown, *at.caption, *at.warning, *at.text)))


def click(at: AppTest, label: str) -> AppTest:
    widget(at.button, label).click()
    return at.run()


def choose_form(at: AppTest, project: Project, version_no: int, book_format: str) -> AppTest:
    return at.segmented_control(key=f"book_format_{project.id}_v{version_no}").set_value(book_format).run()


def field(at: AppTest, project: Project, version_no: int, name: str):
    """Het veld met deze sleutel, welke soort veld het ook is."""
    key = f"book_{project.id}_v{version_no}__{name}"
    fields = (*at.text_input, *at.text_area, *at.selectbox, *at.number_input, *at.color_picker)
    return next(item for item in fields if item.key == key)


# ----------------------------------------------------------------------------
# De boekvorm kiezen
# ----------------------------------------------------------------------------


def test_another_book_form_is_only_saved_after_the_button(backend: Backend, project: Project) -> None:
    """Kiezen is kijken: eerst staat er wat er wel en niet meegaat. Pas de knop maakt een nieuwe versie."""
    make_book(
        backend, project, ["spread", "image_left"], title="Mila", dedication="Voor Mila", closing_text="Einde.", font_size=18
    )
    (free,) = stored_layouts(backend, project.id)
    at = choose_form(open_layout(project), project, 1, "v2")
    assert problems(at) == []
    text = shown(at)
    assert "Dit boek overzetten naar “Standaard V2”?" in text
    assert "Gaat mee: titel, opdracht, kaftbeeld." in text
    assert "Gaat niet mee: lettergrootte, slottekst, indeling per scène." in text
    assert SAVE not in [button.label for button in at.button]  # niet twee knoppen die elk iets anders opslaan
    assert stored_layouts(backend, project.id) == [free]

    expected = engine.change_format(backend, project.id, "v2").layout
    at = click(at, "Boekvorm “Standaard V2” gebruiken")
    assert problems(at) == []
    layout = backend.books.get_layout(project.id)
    assert (layout.version_no, layout.data) == (2, expected)
    assert (layout.change_note, layout.created_by) == ("Boekvorm: Standaard V2", TEST_ACTOR)
    assert stored_layouts(backend, project.id)[0] == free  # de oude opmaak staat er nog
    # Meteen daarna staan er de onderdelen van Standaard V2, en meldt de controle wat er nog mist.
    assert [tab.label for tab in at.tabs] == ["Titel en kaft", "Gezinsportret", "Platen", "Zoek mee", "Samen praten en colofon"]
    assert "Boekvorm: Standaard V2" in shown(at)
    assert {"v2_scene_count", "portrait_missing", "search_incomplete"} <= set(
        codes(engine.build_plan(backend, project.id).errors)
    )


def test_back_to_free_and_the_old_v2_version_can_be_restored(backend: Backend, project: Project) -> None:
    make_v2_book(backend, project, emphasis={4: [{"text": "BOINK!", "kind": "loud"}]})
    (v2,) = stored_layouts(backend, project.id)
    at = choose_form(open_layout(project), project, 1, "free")
    assert "Gaat niet mee: gezinsportret, Zoek mee, Samen praten, harde en fluisterwoorden." in shown(at)
    at = click(at, "Boekvorm “Vrij” gebruiken")
    assert problems(at) == []
    layout = backend.books.get_layout(project.id)
    assert (layout.version_no, layout.data["format"], layout.data["title"]) == (2, "free", "Lucas en de bal")
    assert layout.data["cover"]["image_id"] == v2["cover"]["image_id"]
    # De vrije vorm biedt de plaat van Standaard V2 niet aan: die hoort alleen bij die boekvorm.
    offered = {option for box in at.selectbox if box.label == "Indeling" for option in box.options}
    assert offered == {taxonomy.LAYOUT_TEMPLATES[key] for key in taxonomy.FORMAT_TEMPLATES["free"]}
    assert taxonomy.LAYOUT_TEMPLATES["v2_spread"] not in offered

    at = click(at, "Terugzetten")
    assert problems(at) == []
    layout = backend.books.get_layout(project.id)
    assert (layout.version_no, layout.data) == (3, v2)
    assert [tab.label for tab in at.tabs][0] == "Titel en kaft"


def test_a_book_without_a_layout_can_start_in_v2(backend: Backend, project: Project) -> None:
    """Een nieuw project: nog geen opmaak en nog geen scènes. Er gaat dan ook niets verloren."""
    at = choose_form(open_layout(project), project, 0, "v2")
    text = shown(at)
    assert "Er komt een eerste versie van de opmaak." in text and "Gaat niet mee" not in text and "Gaat mee" not in text
    at = click(at, "Boekvorm “Standaard V2” gebruiken")
    assert problems(at) == []
    layout = backend.books.get_layout(project.id)
    assert (layout.version_no, layout.data) == (1, engine.v2_layout())
    assert "Dit boek heeft nog geen scènes." in shown(at)
    # Lege regels van "Zoek mee" zijn geen dingen: opslaan zonder iets in te vullen verandert niets en geeft geen fout.
    at = click(at, SAVE)
    assert problems(at) == [] and len(stored_layouts(backend, project.id)) == 1


# ----------------------------------------------------------------------------
# Invullen wat per boek verschilt
# ----------------------------------------------------------------------------


def test_everything_that_differs_per_book_can_be_filled_in(backend: Backend, project: Project) -> None:
    """Van een boek waar alles nog in ontbreekt naar een compleet boek, met één keer opslaan."""
    scenes = make_v2_book(backend, project, title="", dedication="", portrait={}, search={}, talk={}, colophon="")
    images = {image.original_filename: image.id for image in backend.images.list(project.id, kind="generated")}
    before = backend.books.get_layout(project.id).data
    assert len(engine.build_plan(backend, project.id).errors) > 5

    at = open_layout(project)
    typed = {
        "title": "Lucas en de bal",
        "subtitle": "Een boek voor Lucas",
        "back": "Lucas past.",
        "dedication": "Voor Lucas",
        "names": "mama\n\n  Lucas \nmami\n",  # lege regels en spaties eromheen tellen niet mee
        f"scene_{scenes[4].id}_loud": "BOINK!",
        f"scene_{scenes[7].id}_whisper": "‘Ik ook,’ fluistert Lucas.",
        "questions": "Wat zie jij?\nWie zit er op de bank?",
        "drawing_prompt": "Teken jouw eigen bal.",
        "colophon": "Dit boek is een voorbeeld.",
        "portrait": images["portret.png"],
    }
    for index in range(5):
        typed |= {
            f"search_{index}_text": f"ding {index + 1}",
            f"search_{index}_scene": scenes[index].id,
            f"search_{index}_x": 66.0,
            f"search_{index}_y": 50.0,
        }
    for name, value in typed.items():
        field(at, project, 1, name).set_value(value)
    at.run()
    assert problems(at) == [] and UNSAVED in shown(at)
    assert backend.books.get_layout(project.id).data == before  # typen slaat niets op
    assert "Zo komt het in het boek: “mama, Lucas en mami”." in shown(at)

    field(at, project, 1, "note").set_value("Alles ingevuld")
    at = click(at, SAVE)
    assert problems(at) == []
    layout = backend.books.get_layout(project.id)
    assert (layout.version_no, layout.change_note, layout.created_by) == (2, "Alles ingevuld", TEST_ACTOR)
    words = {4: [{"text": "BOINK!", "kind": "loud"}], 7: [{"text": "‘Ik ook,’ fluistert Lucas.", "kind": "whisper"}]}
    assert layout.data == {
        **before,
        "title": "Lucas en de bal",
        "subtitle": "Een boek voor Lucas",
        "back_text": "Lucas past.",
        "dedication": "Voor Lucas",
        "portrait": {"image_id": images["portret.png"], "names": ["mama", "Lucas", "mami"]},
        "scenes": {
            str(scene.id): {**before["scenes"][str(scene.id)], "emphasis": words.get(index, [])}
            for index, scene in enumerate(scenes)
        },
        "search": {
            "items": [
                {"text": f"ding {number}", "scene_id": scene.id, "x": 0.66, "y": 0.5}
                for number, scene in enumerate(scenes[:5], start=1)
            ]
        },
        "talk": {"questions": ["Wat zie jij?", "Wie zit er op de bank?"], "drawing_prompt": "Teken jouw eigen bal."},
        "colophon": "Dit boek is een voorbeeld.",
    }
    assert engine.build_plan(backend, project.id).errors == []
    assert UNSAVED not in shown(at)


def test_saving_without_a_change_makes_no_new_version(backend: Backend, project: Project) -> None:
    """Het scherm geeft terug wat er stond, ook als de woorden in een andere volgorde zijn opgeslagen dan het ze toont."""
    words = [{"text": "BOINK!", "kind": "whisper"}, {"text": "Schuif. Schuif. Duw.", "kind": "loud"}]
    make_v2_book(backend, project, emphasis={4: words}, back_text="Eén.\n\nTwee.")
    at = open_layout(project)
    assert UNSAVED not in shown(at)
    at = click(at, SAVE)
    assert problems(at) == []
    assert len(stored_layouts(backend, project.id)) == 1
    assert "Er is niets gewijzigd" in " ".join(toast.value for toast in at.toast)


def test_the_circle_moves_with_the_numbers_before_anything_is_saved(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_v2_book(backend, project)
    drawn: dict[int, tuple[float, float] | None] = {}  # per ding: het midden van de cirkel, of None = geen cirkel
    plate_view = preview.plate_view

    def watched(path: str, *, circle: tuple[float, float, float, float] | None, number: int):
        drawn[number] = None if circle is None else ((circle[0] + circle[2]) / 2, (circle[1] + circle[3]) / 2)
        return plate_view(path, circle=circle, number=number)

    monkeypatch.setattr(preview, "plate_view", watched)
    at = open_layout(project)
    assert drawn == {number: pytest.approx((0.66, 0.5)) for number in range(1, 6)}

    drawn.clear()
    field(at, project, 1, "search_1_x").set_value(84.0)
    at.run()
    assert drawn == {2: pytest.approx((0.84, 0.5))}  # alleen dit voorbeeld is opnieuw getekend
    assert UNSAVED in shown(at)

    # In de lege linkerkant van een plaat staat niets om te zoeken: dan zegt het scherm dat, en staat er geen cirkel.
    drawn.clear()
    field(at, project, 1, "search_1_x").set_value(12.0)
    at.run()
    assert drawn == {2: None}
    assert "de gekozen plek ligt in de lege linkerkant van de plaat (de eerste 30%)" in shown(at)
    assert len(stored_layouts(backend, project.id)) == 1


def test_only_pictures_and_plates_of_this_book_can_be_chosen(backend: Backend, project: Project) -> None:
    """Twee boeken naast elkaar: het ene scherm biedt niets van het andere boek aan."""
    make_v2_book(backend, project)
    other = backend.projects.create("Emma en de laarzen", "Fictief testproject")
    backend.scenes.create(other.id, "Een plaat van Emma", "Emma lacht.")
    backend.images.import_generated(other.id, v2_artwork(variant=11), "portret-emma.png")
    at = open_layout(other)
    at = click(choose_form(at, other, 0, "v2"), "Boekvorm “Standaard V2” gebruiken")
    assert problems(at) == []
    plates = [box for box in at.selectbox if box.label == "Op welke plaat?"]
    assert len(plates) == 5
    assert all(box.options == ["Kies een plaat", "1. Een plaat van Emma"] for box in plates)
    portraits = widget(at.selectbox, "Gezinsportret").options
    assert portraits[0] == "Nog geen gezinsportret gekozen"
    assert ["portret-emma.png" in label for label in portraits[1:]] == [True]
    assert len(stored_layouts(backend, project.id)) == 1  # het andere boek is niet aangeraakt

    # Een referentiebeeld kan het gezinsportret zijn (ontwerp §17.5), maar staat niet tussen de beelden voor de kaft.
    reference = backend.images.import_reference(other.id, v2_artwork(variant=12), title="Het gezin van Emma")
    at = open_layout(other)
    label = f"#{reference.id} · Referentie · Het gezin van Emma"
    assert [option for option in widget(at.selectbox, "Gezinsportret").options if "Referentie" in option] == [label]
    assert not any("Referentie" in option for option in widget(at.selectbox, "Kaftbeeld").options)


@pytest.mark.parametrize("part", ["portrait", "cover"])
def test_a_chosen_reference_stays_in_the_book(backend: Backend, project: Project, part: str) -> None:
    """Zo legt de engine het gezinsportret straks vast: als referentie. Het scherm noemde zo'n beeld "afgekeurd of
    gearchiveerd", en wie daarna alleen de namen wijzigde, sloeg een boek zonder portret op."""
    make_v2_book(backend, project)
    reference = backend.images.import_reference(project.id, v2_artwork(variant=9), "referentie.png")
    data = backend.books.get_layout(project.id).data
    backend.books.save_layout(project.id, {**data, part: {**data[part], "image_id": reference.id}})
    at = open_layout(project)
    label = {"portrait": "Gezinsportret", "cover": "Kaftbeeld"}[part]
    assert widget(at.selectbox, label).value == reference.id
    assert "afgekeurd of gearchiveerd" not in shown(at) and UNSAVED not in shown(at)

    field(at, project, 2, "names").set_value("mami\nLucas")
    at = click(at.run(), SAVE)
    assert problems(at) == []
    saved = backend.books.get_layout(project.id).data
    assert saved[part]["image_id"] == reference.id and saved["portrait"]["names"] == ["mami", "Lucas"]


# ----------------------------------------------------------------------------
# Wat vastligt, en wat niet mag
# ----------------------------------------------------------------------------


def test_the_fixed_sizes_are_text_and_not_fields(backend: Backend, project: Project) -> None:
    make_v2_book(backend, project)
    at = open_layout(project)
    table = next(element.value for element in at.markdown if element.value.startswith("| Onderdeel | Maat |"))
    rows = dict(tuple(cell.strip() for cell in line.strip("| ").split(" | ")) for line in unescape(table).splitlines()[2:])
    assert rows == dict(engine.v2_fixed_sizes())
    assert (rows["Letter"], rows["Gewone tekst"]) == ("Liberation Serif", "21,4 punten, links uitgelijnd")
    fields = (*at.text_input, *at.text_area, *at.selectbox, *at.number_input, *at.color_picker, *at.checkbox, *at.radio)
    assert {item.label for item in fields} - {"Actief project", "Je naam"} == {
        "Titel", "Ondertitel", "Kaftbeeld", "Indeling van het omslag", "Kleur", "Plaats van de titel", "Stijl van de titel",
        "Tekst op de achterkant", "Gezinsportret", "Opdracht", "Namen, van links naar rechts (één per regel)", HARD, SOFT,
        *(f"{number}. Wat is er te zoeken?" for number in range(1, 6)), "Op welke plaat?", "Van links (%)", "Van boven (%)",
        "Vragen om samen over te praten (één per regel)", "Opdracht op de tekenpagina", "Colofon (de laatste pagina)",
        "Wat heb je gewijzigd? (optioneel)",
    }  # fmt: skip


@pytest.mark.parametrize(
    ("typed", "message"),
    [
        ({"search_1_text": ""}, "“Zoek mee” nummer 2: wat er gezocht wordt is leeg."),
        ({"names": "\n".join(f"naam {number}" for number in range(7))}, "hooguit 6"),
        ({"questions": "\n".join(f"Vraag {number}?" for number in range(7))}, "hooguit 6"),
        ({"drawing_prompt": "bal " * 80}, "200 tekens"),
    ],
    ids=["ding-zonder-tekst", "te-veel-namen", "te-veel-vragen", "te-lange-opdracht"],
)
def test_what_cannot_be_right_is_refused_in_plain_dutch(
    backend: Backend, project: Project, typed: dict[str, str], message: str
) -> None:
    make_v2_book(backend, project)
    at = open_layout(project)
    for name, value in typed.items():
        field(at, project, 1, name).set_value(value)
    at = click(at, SAVE)
    assert [element.value for element in at.exception] == []
    (error,) = at.error
    assert message in unescape(error.value)
    assert len(stored_layouts(backend, project.id)) == 1
    # Wat er getypt was, staat er nog: dan hoeft het niet opnieuw.
    assert all(field(at, project, 1, name).value == value for name, value in typed.items())


def test_the_same_words_cannot_be_loud_and_whispered(backend: Backend, project: Project) -> None:
    scenes = make_v2_book(backend, project)
    at = open_layout(project)
    for kind in ("loud", "whisper"):
        field(at, project, 1, f"scene_{scenes[4].id}_{kind}").set_value("BOINK!")
    at = click(at, SAVE)
    (error,) = at.error
    assert "BOINK!" in unescape(error.value)
    assert len(stored_layouts(backend, project.id)) == 1


def test_a_finished_v2_book_cannot_be_changed(backend: Backend, project: Project) -> None:
    make_v2_book(backend, project)
    for book_format in ("free", "v2"):  # versie 2 is een vrij boek, versie 3 weer een V2-boek
        backend.books.save_layout(project.id, engine.change_format(backend, project.id, book_format).layout)
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(project.id, status=status)
    at = open_layout(project)
    assert widget(at.button, SAVE).disabled
    assert [button.disabled for button in at.button if button.label == "Terugzetten"] == [True, True]
    assert "afgerond" in shown(at)
    at = choose_form(at, project, 3, "free")
    assert widget(at.button, "Boekvorm “Vrij” gebruiken").disabled
    assert len(stored_layouts(backend, project.id)) == 3


# ----------------------------------------------------------------------------
# Als er iets mis is met een beeld
# ----------------------------------------------------------------------------


def test_a_rejected_portrait_is_named_and_never_replaced(backend: Backend, project: Project) -> None:
    make_v2_book(backend, project)
    chosen = backend.books.get_layout(project.id).data["portrait"]["image_id"]
    backend.images.set_status(chosen, "rejected")
    at = open_layout(project)
    assert "Het beeld dat als gezinsportret was gekozen, is afgekeurd of gearchiveerd." in shown(at)
    portrait = widget(at.selectbox, "Gezinsportret")
    assert portrait.value is None and "portret.png" not in " ".join(portrait.options)


@pytest.mark.parametrize("broken", ["portret", "plaat", "kaft"])
def test_a_damaged_file_is_a_message_and_not_a_broken_screen(backend: Backend, project: Project, broken: str) -> None:
    """Gevonden bij het zelf proberen: een afgekapt gezinsportret brak het hele scherm, ook de tabbladen ernaast."""
    make_v2_book(backend, project)
    book = engine.build_plan(backend, project.id).book
    image = {"portret": book.portrait_image, "plaat": book.scenes[0].image, "kaft": book.cover_image}[broken]
    path = backend.images.path(image)
    path.write_bytes(path.read_bytes()[: image.byte_size // 2])
    for section in ("preview", "layout", "spec", "export"):
        at = open_book(project.id, section)
        assert problems(at) == [], section
        assert "niet meer het bestand dat is geïmporteerd" in shown(at), section
    at = open_layout(project)
    if broken == "portret":  # het gekozen beeld blijft gekozen, en in plaats van het plaatje staat er wat er is
        assert widget(at.selectbox, "Gezinsportret").value == image.id
        assert f"Het bestand van beeld #{image.id} is beschadigd." in shown(at)


def test_a_plate_damaged_inside_is_a_message_too(backend: Backend, project: Project, data_dir: Path) -> None:
    """Even groot en met een goede kop, maar de pixels zijn stuk: dat blijkt pas bij het tekenen van het voorbeeld."""
    make_v2_book(backend, project)
    plate = engine.build_plan(backend, project.id).book.scenes[1].image
    path = backend.images.path(plate)
    data = bytearray(path.read_bytes())
    middle = len(data) // 2
    data[middle : middle + 400] = bytes(value ^ 0xFF for value in data[middle : middle + 400])
    path.write_bytes(bytes(data))
    shutil.rmtree(data_dir / "cache")  # anders staat er nog een verkleinde kopie van vóór de schade
    at = open_layout(project)
    # Bij de plaat zelf en bij het tweede ding van "Zoek mee"; de andere vier voorbeelden staan er gewoon.
    assert shown(at).count(f"Het bestand van beeld #{plate.id} is beschadigd.") == 2
    assert len(at.get("image")) == 1 + 7 + 4


def test_a_plate_without_text_or_picture_says_so(backend: Backend, project: Project) -> None:
    scenes = make_v2_book(backend, project)
    backend.scenes.update(scenes[7].id, scenes[7].title, "", "", [])
    backend.images.set_status(engine.build_plan(backend, project.id).book.scenes[6].image.id, "candidate")
    text = shown(open_layout(project))
    assert text.count("Deze scène heeft nog geen verhaaltekst.") == 1
    assert text.count("Bij deze scène is nog geen bruikbare plaat gekozen.") == 1


def test_pictures_without_an_approval_are_named_with_a_way_to_solve_it(backend: Backend, project: Project) -> None:
    """Geen oordeel is stop: het scherm zegt dat, en wijst naar het scherm waar je beoordeelt."""
    scenes = make_v2_book(backend, project)
    assert "Beelden beoordelen" not in [button.label for button in open_layout(project).button]
    fresh = backend.images.import_generated(project.id, picture((2552, 1276), "#FDEBD4"), "nieuw.png", scene_id=scenes[0].id)
    backend.images.set_status(fresh.id, "selected")
    at = open_book(project.id, "export")
    assert problems(at) == []
    assert "Beelden beoordelen" in [button.label for button in at.button]
    assert widget(at.button, "Boek vrijgeven").disabled and not widget(at.button, "Review-PDF maken").disabled


def test_the_review_button_opens_the_first_picture_that_still_needs_an_approval(backend: Backend, project: Project) -> None:
    """Een referentie staat niet in de wachtrij van Beoordelen. Met alleen een link daarheen zat een boek met een
    onbeoordeeld gezinsportret vast: het scherm zei wat er moest gebeuren, maar het beeld was nergens te vinden."""
    scenes = make_v2_book(backend, project)
    reference = backend.images.import_reference(project.id, v2_artwork(variant=9), title="Gezinsportret")
    data = backend.books.get_layout(project.id).data
    backend.books.save_layout(project.id, {**data, "portrait": {**data["portrait"], "image_id": reference.id}})
    fresh = backend.images.import_generated(project.id, v2_artwork(variant=10), "nieuw.png", scene_id=scenes[2].id)
    backend.images.set_status(fresh.id, "selected")

    # In boekvolgorde: eerst het portret (pagina 2 en 3), en is dat goedgekeurd, dan de derde plaat.
    for image in (reference, fresh):
        at = click(open_layout(project), "Beelden beoordelen")
        assert problems(at) == []
        assert next(box for box in at.selectbox if box.key == f"review_image_{project.id}").value == image.id
        assert f"**Beeld #{image.id}**" in shown(at)
        approve_image(backend, image)
    assert "Beelden beoordelen" not in [button.label for button in open_layout(project).button]
    assert engine.build_plan(backend, project.id).errors == []
