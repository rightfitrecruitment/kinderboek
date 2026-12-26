"""De opmaakgegevens van een boek in Standaard V2 (pakket V2-OPM): opslaan, weigeren, de exportpoort en de back-up.

Hoe het boek eruitziet staat in test_v2_layout.py, en "geen oordeel is stop" in test_v2_review_rule.py.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from engine_helpers import (
    GATE_FINGERPRINT,
    TEST_ACTOR,
    approve_image,
    codes,
    core_approve,
    core_export,
    gate_parts,
    insert_old_layout,
    make_book,
    make_master_book,
    make_v2_book,
    set_layout,
    stored_layouts,
    v2_artwork,
)

from kinderboek import engine
from kinderboek.core import Backend, Project, ValidationError
from kinderboek.core import taxonomy as tax
from kinderboek.core.books import ExportRefused, normalize_emphasis, normalize_layout, v2_missing_parts, v2_page_kinds
from kinderboek.engine import v2_layout

HALF = "\ud83d"  # een half teken (losse surrogaat): dat kan de database niet bewaren
STANDARD = (Path(__file__).parents[1] / "docs" / "STANDAARD-V2.md").read_text(encoding="utf-8")


def nested(depth: int = 100_000) -> list:
    """Lijsten die zo diep in elkaar zitten dat Python ze niet als tekst kan schrijven."""
    value: list = []
    for _ in range(depth):
        value = [value]
    return value


def a_scene(backend: Backend, project: Project, text: str = "BOEM!") -> int:
    return backend.scenes.create(project.id, "Plaat 1", text).id


def refused(backend: Backend, project: Project, change: dict) -> str:
    """Bewaar een V2-opmaak met deze wijziging: dat wordt geweigerd en er verandert niets. Geeft de melding terug."""
    scenes = [scene.id for scene in backend.scenes.list(project.id)]
    before = stored_layouts(backend, project.id)
    with pytest.raises(ValidationError) as refusal:
        backend.books.save_layout(project.id, {**v2_layout(scenes), **change})
    assert stored_layouts(backend, project.id) == before
    message = str(refusal.value)
    message.encode("utf-8")  # een half teken komt nooit rauw in een melding
    return message


# ----------------------------------------------------------------------------
# De woordenlijst en de vaste waarden
# ----------------------------------------------------------------------------


def test_the_constants_are_those_of_the_standard() -> None:
    """De getallen uit deel 2 van docs/STANDAARD-V2.md, hier los uitgeschreven."""
    assert (tax.V2_PAPER_COLOR, tax.V2_TEXT_COLOR) == ("#FDEBD4", "#452E1E")
    assert tax.V2_FONT_SIZES == {"normal": 21.4, "loud": 30.0, "whisper": 19.0}
    assert (tax.V2_LINE_SPACING, tax.V2_PARAGRAPH_GAP_MM, tax.V2_EDGE_MARGIN_MM) == (1.22, 7.5, 10.0)
    zone = {side: percent / 100 * (420 if side in ("left", "right") else 210) for side, percent in tax.V2_TEXT_ZONE.items()}
    assert zone == pytest.approx({"left": 28, "right": 120, "top": 22.5, "bottom": 187.5})
    assert tax.V2_QUIET_ZONE_RIGHT == 30.0 and tuple(tax.V2_FOLD_ZONE) == (46.0, 54.0)
    assert tuple(tax.V2_PLATE_RATIO) == (1.99, 2.01)
    assert (tax.V2_SCENE_COUNT, tax.V2_PAGE_COUNT, tax.V2_SEARCH_COUNT) == (8, 24, 5)
    for fact in ("#FDEBD4", "#452E1E", "21,4 pt", "30 pt", "19 pt", "7,5 mm", "28 mm", "24 pagina’s",
                 "6,7–28,6% breed en 10,7–89,3% hoog", "loopt tot 30%"):
        assert fact in STANDARD, fact


def test_the_standard_layout_is_itself_a_valid_layout() -> None:
    assert normalize_layout(tax.V2_BOOK_LAYOUT) == tax.V2_BOOK_LAYOUT
    assert normalize_layout(tax.DEFAULT_BOOK_LAYOUT) == tax.DEFAULT_BOOK_LAYOUT
    assert normalize_layout({}) == tax.DEFAULT_BOOK_LAYOUT and tax.DEFAULT_BOOK_LAYOUT["format"] == "free"
    assert normalize_layout({"format": "v2"}) == tax.V2_BOOK_LAYOUT  # wat ontbreekt, krijgt de vaste waarde
    assert json.loads(json.dumps(tax.V2_BOOK_LAYOUT)) == tax.V2_BOOK_LAYOUT
    layout = v2_layout([7, 3])
    assert layout["scenes"] == {"7": tax.V2_SCENE_LAYOUT, "3": tax.V2_SCENE_LAYOUT}
    layout["scenes"]["7"]["emphasis"].append("x")  # elke aanroep geeft een eigen kopie
    assert v2_layout([7])["scenes"]["7"]["emphasis"] == [] and tax.V2_SCENE_LAYOUT["emphasis"] == []


# ----------------------------------------------------------------------------
# Oude opmaken blijven wat ze zijn
# ----------------------------------------------------------------------------


def test_a_layout_from_before_the_format_is_free_and_stays_unchanged(backend: Backend, project: Project) -> None:
    scene = a_scene(backend, project)
    set_layout(backend, project, {scene: {"template": "page"}}, title="Lucas", font_size=20)
    insert_old_layout(backend, project.id, stored_layouts(backend, project.id)[-1], keep_typography=True)
    assert "format" not in stored_layouts(backend, project.id)[-1]

    current = backend.books.get_layout(project.id)
    assert (current.data["format"], current.data["portrait"]) == ("free", {"image_id": None, "names": []})
    assert current.data["search"] == {"items": []} and current.data["scenes"][str(scene)]["emphasis"] == []
    # Precies zo opslaan is geen wijziging, en wat de nieuwe sleutels niet noemt ook niet.
    assert backend.books.save_layout(project.id, current.data).id == current.id
    old_shape = {key: value for key, value in stored_layouts(backend, project.id)[-1].items()}
    assert backend.books.save_layout(project.id, old_shape).id == current.id
    assert len(stored_layouts(backend, project.id)) == 2


def test_v2_settings_never_disappear_silently(backend: Backend, project: Project) -> None:
    """Een opslag die een onderdeel vergeet, zou het stilletjes leegmaken. Dat wordt geweigerd."""
    make_v2_book(backend, project, emphasis={4: [{"text": "BOINK!", "kind": "loud"}]}, confirm=False, colophon="Van Lucas.")
    current = backend.books.get_layout(project.id).data
    fifth = list(current["scenes"])[4]
    # Helemaal zonder boekvorm (zoals een programma van vóór Standaard V2 opslaat): dan zou het een vrij boek worden.
    with pytest.raises(ValidationError) as refusal:
        backend.books.save_layout(project.id, {"title": "Lucas en de bal"})
    assert "de boekvorm (Standaard V2), het gezinsportret met de namen" in str(refusal.value)
    for key, name in (
        ("portrait", "het gezinsportret met de namen"),
        ("search", "de lijst van “Zoek mee”"),
        ("talk", "“Samen praten”"),
        ("colophon", "het colofon"),
    ):
        with pytest.raises(ValidationError) as refusal:
            backend.books.save_layout(project.id, {k: v for k, v in current.items() if k != key})
        assert name in str(refusal.value) and "stilletjes" in str(refusal.value)
    with pytest.raises(ValidationError, match="alleen bij de boekvorm “Standaard V2”: gezinsportret, Zoek mee"):
        backend.books.save_layout(project.id, {key: value for key, value in current.items() if key != "format"})
    scenes = copy.deepcopy(current["scenes"])
    del scenes[fifth]["emphasis"]
    with pytest.raises(ValidationError, match=f"de harde en fluisterwoorden van scène {fifth}"):
        backend.books.save_layout(project.id, {**current, "scenes": scenes})
    assert len(stored_layouts(backend, project.id)) == 1

    # De vaste typografie mag wel ontbreken, want die ligt vast; en bewust leegmaken mag altijd.
    typography = ("font_family", "font_size", "text_color", "text_align", "line_spacing", "text_zone", "page_count")
    shorter = {key: value for key, value in current.items() if key not in typography}
    assert backend.books.save_layout(project.id, shorter).version_no == 1  # niets gewijzigd
    assert backend.books.save_layout(project.id, {**current, "search": {"items": []}}).version_no == 2


def test_switching_the_format_makes_a_new_version_and_keeps_the_old_one(backend: Backend, project: Project) -> None:
    scene = a_scene(backend, project)
    set_layout(backend, project, {scene: {"template": "spread"}}, title="Lucas", font_family="eb_garamond", text_color="#503C2C")
    free = backend.books.get_layout(project.id).data
    # Uitdrukkelijk naar Standaard V2: de oude typografie hoeft er niet bij, want in die vorm ligt hij vast.
    backend.books.save_layout(project.id, {**v2_layout([scene]), "title": "Lucas"})
    chosen = backend.books.get_layout(project.id)
    assert (chosen.version_no, chosen.data["format"], chosen.data["font_family"]) == (2, "v2", "liberation_serif")
    # En terug, met de versie van toen.
    backend.books.save_layout(project.id, free)
    assert backend.books.get_layout(project.id).data == free
    assert [layout.get("format") for layout in stored_layouts(backend, project.id)] == ["free", "v2", "free"]


def test_change_format_to_v2_takes_the_texts_along_and_names_the_rest(backend: Backend, project: Project) -> None:
    """``engine.change_format`` stelt voor en slaat niets op; wat een mens had gekozen en niet meegaat, noemt hij."""
    texts = {"title": "Mila", "subtitle": "Een boek", "dedication": "Voor Mila", "back_text": "Dag."}
    scenes = make_master_book(backend, project, ["Eén.", "Twee."], closing_text="Slot.", **texts)
    old = backend.books.get_layout(project.id)
    change = engine.change_format(backend, project.id, "v2")
    assert backend.books.get_layout(project.id) == old
    v2 = v2_layout(scene.id for scene in scenes)
    assert change.layout == {**v2, **texts, "cover": {**v2["cover"], "image_id": old.data["cover"]["image_id"]}}
    assert change.kept == ("titel", "ondertitel", "opdracht", "tekst op de achterkant", "kaftbeeld")
    assert change.left_behind == (
        "lettergrootte", "lettertype", "tekstkleur", "regelafstand", "slottekst", "indeling per scène"
    )  # fmt: skip
    saved = backend.books.save_layout(project.id, change.layout)
    assert (saved.version_no, saved.data) == (2, change.layout)


@pytest.mark.parametrize(("setting", "value"), [("color", "#336699"), ("title_style", "panel")])
def test_change_format_names_the_look_of_the_cover_that_stays_behind(
    backend: Backend, project: Project, setting: str, value: str
) -> None:
    """De kaft van Standaard V2 begint in de kleur van het papier met een donkere titel. Koos een mens iets anders, dan
    staat er dat die keuze niet meegaat; de kleuren waarmee elk oud boek begint, zijn geen keuze."""
    assert value not in (tax.DEFAULT_BOOK_LAYOUT["cover"][setting], tax.V2_BOOK_LAYOUT["cover"][setting])
    make_book(backend, project, ["spread"], title="Mila")
    data = backend.books.get_layout(project.id).data
    assert engine.change_format(backend, project.id, "v2").left_behind == ()
    backend.books.save_layout(project.id, {**data, "cover": {**data["cover"], setting: value}})
    change = engine.change_format(backend, project.id, "v2")
    assert change.left_behind == ("kleur en titelstijl van de kaft",)
    assert change.layout["cover"][setting] == tax.V2_BOOK_LAYOUT["cover"][setting]


def test_change_format_to_free_leaves_the_fixed_parts_behind(backend: Backend, project: Project) -> None:
    loud = [{"text": "BOINK!", "kind": "loud"}]
    scenes = make_v2_book(backend, project, emphasis={4: loud}, colophon="Een eigen colofon.", back_text="Dag.")
    old = backend.books.get_layout(project.id).data
    change = engine.change_format(backend, project.id, "free")
    assert change.kept == ("titel", "opdracht", "tekst op de achterkant", "kaftbeeld")
    assert change.left_behind == ("gezinsportret", "Zoek mee", "Samen praten", "colofon", "harde en fluisterwoorden")
    assert change.layout == {
        **copy.deepcopy(tax.DEFAULT_BOOK_LAYOUT),
        "title": "Lucas en de bal",
        "dedication": "Voor Lucas",
        "back_text": "Dag.",
        "cover": old["cover"],
        # Een liggende plaat gaat in een vrij boek over twee pagina's.
        "scenes": {str(scene.id): {**tax.DEFAULT_SCENE_LAYOUT, "template": "spread"} for scene in scenes},
    }
    assert backend.books.save_layout(project.id, change.layout).data == change.layout
    # Heen en terug: alleen wat het had genoemd, is weg.
    again = engine.change_format(backend, project.id, "v2")
    assert again.left_behind == ()
    assert again.layout == {
        **old, "portrait": {"image_id": None, "names": []}, "search": {"items": []},
        "talk": {"questions": [], "drawing_prompt": ""}, "colophon": tax.V2_BOOK_LAYOUT["colophon"],
        "scenes": {key: {**scene, "emphasis": []} for key, scene in old["scenes"].items()},
    }  # fmt: skip


def test_change_format_to_the_form_of_now_changes_nothing(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread"], title="Mila")
    change = engine.change_format(backend, project.id, "free")
    assert change == engine.FormatChange(backend.books.get_layout(project.id).data)
    assert (change.kept, change.left_behind) == ((), ())


@pytest.mark.parametrize("book_format", ["v3", "V2", "", None, 2, ["v2"], {"v2": 1}, HALF], ids=repr)
def test_change_format_refuses_an_unknown_form(backend: Backend, project: Project, book_format: object) -> None:
    with pytest.raises(ValidationError) as refusal:
        engine.change_format(backend, project.id, book_format)
    assert str(refusal.value) == "Onbekende boekvorm. Kies een van deze: Vrij, Standaard V2."


# ----------------------------------------------------------------------------
# Wat er niet in mag
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"format": "v3"}, "Ongeldige waarde voor de boekvorm"),
        ({"format": None}, "Ongeldige waarde voor de boekvorm"),
        ({"format": ["v2"]}, "Ongeldige waarde voor de boekvorm"),
        ({"format": HALF}, "Ongeldige waarde voor de boekvorm"),
        ({HALF: 1}, "Onbekende instellingen voor de opmaak"),
        ({"portrait": None}, "Het gezinsportret: de instellingen zijn ongeldig"),
        ({"portrait": {"foto": 1}}, "Onbekende instellingen voor het gezinsportret: foto"),
        ({"portrait": {"image_id": "abc"}}, "Het nummer van het gezinsportret moet een geheel getal zijn"),
        ({"portrait": {"image_id": True}}, "Het nummer van het gezinsportret moet een geheel getal zijn"),
        ({"portrait": {"image_id": 0}}, "moet minstens 1 zijn"),
        ({"portrait": {"image_id": 10**30}}, "dit getal is te groot"),
        ({"portrait": {"image_id": 10**6000}}, "Het nummer van het gezinsportret moet een geheel getal zijn"),
        ({"portrait": {"image_id": float("nan")}}, "Het nummer van het gezinsportret moet een geheel getal zijn"),
        ({"portrait": {"image_id": 999}}, "Het gekozen gezinsportret hoort niet bij dit project"),
        ({"portrait": {"names": "mama"}}, "De namen bij het gezinsportret: dat moet een lijst zijn"),
        ({"portrait": {"names": ["mama"] * 7}}, "hooguit 6 namen"),
        ({"portrait": {"names": ["mama", " \u200b"]}}, "Naam 2 bij het gezinsportret is leeg"),
        ({"portrait": {"names": [None]}}, "Naam 1 bij het gezinsportret moet tekst zijn"),
        ({"portrait": {"names": ["m" * 41]}}, "mag hooguit 40 tekens"),
        ({"portrait": {"names": ["Lu" + HALF]}}, "Naam 1 bij het gezinsportret bevat een half teken"),
        ({"search": {"items": [{"text": "bal"}] * 6}}, "De lijst van “Zoek mee”: hooguit 5 dingen"),
        ({"search": {"items": ["bal"]}}, "“Zoek mee” nummer 1 is ongeldig"),
        ({"search": {"items": [{"text": "bal", "z": 1}]}}, "Onbekende instellingen voor “Zoek mee” nummer 1: z"),
        ({"search": {"items": [{}]}}, "wat er gezocht wordt is leeg"),
        ({"search": {"items": [{"text": "bal", "x": 1.01}]}}, "de plek van links moet een getal van 0 tot en met 1 zijn"),
        ({"search": {"items": [{"text": "bal", "y": -0.1}]}}, "de plek van boven moet een getal van 0 tot en met 1 zijn"),
        ({"search": {"items": [{"text": "bal", "x": True}]}}, "de plek van links moet een getal"),
        ({"search": {"items": [{"text": "bal", "x": float("inf")}]}}, "de plek van links moet een getal"),
        ({"search": {"items": [{"text": "bal", "x": nested()}]}}, "de plek van links moet een getal"),
        ({"search": {"items": [{"text": "bal", "scene_id": 10**30}]}}, "“Zoek mee” nummer 1: de scène: dit getal is te groot"),
        ({"search": {"items": [{"text": "bal", "scene_id": 999}]}}, "Scène 999 van “Zoek mee” (nummer 1) hoort niet"),
        ({"talk": {"questions": ["Wat?"] * 7}}, "De vragen van “Samen praten”: hooguit 6 vragen"),
        ({"talk": {"questions": ["", "Wat?"]}}, "Vraag 1 van “Samen praten” is leeg"),
        ({"talk": {"questions": ["x" * 201]}}, "mag hooguit 200 tekens"),
        ({"talk": {"drawing_prompt": 5}}, "De tekenopdracht moet tekst zijn"),
        ({"talk": {"drawing_prompt": HALF}}, "De tekenopdracht bevat een half teken"),
        ({"colophon": None}, "Het colofon moet tekst zijn"),
        ({"colophon": nested()}, "Het colofon moet tekst zijn"),
        ({"colophon": "Voor Lucas" + HALF}, "Het colofon bevat een half teken"),
        ({"dedication": "Voor Lucas" + HALF}, "De opdracht bevat een half teken"),
        ({"cover": {"color": "rood"}}, "De kleur van het omslag moet een kleurcode zijn"),
    ],
)
def test_nonsense_in_the_v2_parts_is_refused(backend: Backend, project: Project, change: dict, message: str) -> None:
    a_scene(backend, project)
    assert message in refused(backend, project, change)


@pytest.mark.parametrize(
    ("emphasis", "message"),
    [
        ("BOEM!", "de harde en fluisterwoorden: dat moet een lijst zijn"),
        ([{"text": "BOEM!"}], "bestaat uit een tekst (text) en een soort (kind)"),
        ([{"text": "BOEM!", "kind": "loud", "size": 40}], "bestaat uit een tekst (text) en een soort (kind)"),
        ([["BOEM!", "loud"]], "bestaat uit een tekst (text) en een soort (kind)"),
        ([{"text": "BOEM!", "kind": "hard"}], "Ongeldige waarde voor de soort"),
        ([{"text": "BOEM!", "kind": ["loud"]}], "Ongeldige waarde voor de soort"),
        ([{"text": "\u200b", "kind": "loud"}], "een hard of fluisterwoord is leeg"),
        ([{"text": 5, "kind": "loud"}], "een hard of fluisterwoord moet tekst zijn"),
        ([{"text": HALF, "kind": "loud"}], "een hard of fluisterwoord bevat een half teken"),
        ([{"text": str(number), "kind": "loud"} for number in range(11)], "hooguit 10 stukken tekst"),
        ([{"text": "Boink", "kind": "loud"}] * 2, "“Boink” staat er twee keer in"),
    ],
)
def test_nonsense_in_the_emphasis_is_refused(backend: Backend, project: Project, emphasis: object, message: str) -> None:
    scene = a_scene(backend, project)
    text = refused(backend, project, {"scenes": {str(scene): {"emphasis": emphasis}}})
    assert message in text and f"Scène {scene}" in text or "Ongeldige waarde" in text
    with pytest.raises(ValidationError):
        normalize_emphasis(emphasis)


def test_what_is_saved_has_one_fixed_shape(backend: Backend, project: Project) -> None:
    """Spaties, hele getallen en Enters: wat er staat is altijd hetzelfde geschreven, dus twee keer opslaan is één versie."""
    scene = a_scene(backend, project)
    layout = v2_layout([scene])
    layout["scenes"][str(scene)]["emphasis"] = ({"kind": "whisper", "text": " de  bal "},)
    saved = backend.books.save_layout(
        project.id,
        {
            **layout,
            "text_color": "#452e1e",
            "portrait": {"names": (" mama ", "Lucas\n")},
            "search": {"items": [{"text": "de bal", "scene_id": scene, "x": 1, "y": 0.123456}]},
            "talk": {"questions": ["Wat zie jij?  "]},
            "colophon": "  Voor Lucas\r\nen Beer  ",
        },
    )
    data = saved.data
    assert data["scenes"][str(scene)]["emphasis"] == [{"text": "de bal", "kind": "whisper"}]
    assert data["portrait"] == {"image_id": None, "names": ["mama", "Lucas"]}
    assert data["search"]["items"] == [{"text": "de bal", "scene_id": scene, "x": 1.0, "y": 0.1235}]
    assert data["talk"] == {"questions": ["Wat zie jij?"], "drawing_prompt": ""}
    assert data["colophon"] == "Voor Lucas\nen Beer" and data["text_color"] == "#452E1E"
    assert stored_layouts(backend, project.id) == [data]
    assert backend.books.save_layout(project.id, data).id == saved.id


def test_a_finished_book_cannot_get_another_layout(backend: Backend, project: Project) -> None:
    """Ook voor de onderdelen van Standaard V2 geldt het slot: afgerond is alleen-lezen."""
    make_v2_book(backend, project, confirm=False)
    data = backend.books.get_layout(project.id).data
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(project.id, status=status)
    with pytest.raises(ValidationError):
        backend.books.save_layout(project.id, {**data, "colophon": "Anders."})
    assert backend.books.get_layout(project.id).data == data


# ----------------------------------------------------------------------------
# Het gezinsportret en "Zoek mee" horen bij dit project
# ----------------------------------------------------------------------------


def test_the_portrait_follows_the_rule_of_the_cover(backend: Backend, project: Project) -> None:
    """Elk beeld van dit project mag, ook een geïmporteerde referentie; niet gearchiveerd, afgekeurd of van een ander."""
    scene = a_scene(backend, project)
    layout = v2_layout([scene])

    def choose(image_id: int):
        return backend.books.save_layout(project.id, {**layout, "portrait": {"image_id": image_id, "names": ["mama"]}})

    reference = backend.images.import_reference(project.id, v2_artwork(variant=1), "foto.png")
    drawn = backend.images.import_generated(project.id, v2_artwork(variant=2), "portret.png")
    for image in (reference, drawn):
        assert choose(image.id).data["portrait"]["image_id"] == image.id

    other = backend.projects.create("Emma")
    foreign = backend.images.import_generated(other.id, v2_artwork(variant=3), "emma.png")
    archived = backend.images.import_reference(project.id, v2_artwork(variant=4), "oud.png")
    backend.images.set_archived(archived.id, True)
    rejected = backend.images.import_generated(project.id, v2_artwork(variant=5), "fout.png")
    twin = backend.images.import_reference(project.id, v2_artwork(variant=5), "fout-kopie.png")
    backend.images.set_status(rejected.id, "rejected")
    for image, reason in (
        (foreign, "hoort niet bij dit project"),
        (archived, "is gearchiveerd"),
        (rejected, "is afgekeurd"),
        (twin, "kan niet worden gebruikt"),
    ):
        with pytest.raises(ValidationError, match=f"Het gekozen gezinsportret {reason}"):
            choose(image.id)
    assert backend.books.get_layout(project.id).data["portrait"]["image_id"] == drawn.id


def test_a_scene_of_another_book_cannot_be_searched(backend: Backend, project: Project) -> None:
    scene = a_scene(backend, project)
    foreign = a_scene(backend, backend.projects.create("Emma"))
    items = [{"text": "de bal", "scene_id": scene}, {"text": "de muts", "scene_id": foreign}]
    message = refused(backend, project, {"search": {"items": items}})
    assert f"Scène {foreign} van “Zoek mee” (nummer 2) hoort niet bij dit project" in message


def test_the_integrity_check_finds_a_portrait_or_search_scene_of_another_project(
    backend: Backend, project: Project
) -> None:
    """Ook als de gegevens buiten de software om zijn veranderd, en ook achter een dubbele of vermomde sleutel."""
    make_v2_book(backend, project, confirm=False)
    other = backend.projects.create("Emma")
    foreign_scene = a_scene(backend, other)
    foreign_image = backend.images.import_generated(other.id, v2_artwork(variant=11), "emma.png").id
    assert backend.check_integrity() == []

    good = json.dumps(backend.books.get_layout(project.id).data)
    own = json.dumps(backend.books.get_layout(project.id).data["portrait"])
    documents = {
        "portret": good.replace(own, json.dumps({"image_id": foreign_image, "names": []})),
        "dubbele sleutel": good.replace('"portrait": ', f'"portrait": {{"image_id": {foreign_image}}}, "portrait": '),
        "vermomde sleutel": good.replace(
            '"portrait": ', f'"p\\u006frtrait": {{"im\\u0061ge_id": {foreign_image}}}, "portrait": '
        ),
        "zoek mee": good.replace('"items": [', f'"items": [{{"text": "x", "scene_id": {foreign_scene}}}, ', 1),
    }
    with backend.db.write() as conn:
        # Bewaakt een migratie deze verwijzingen al in de database, dan kon zo'n rij alleen ontstaan zonder die bewaking.
        guards = conn.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'trigger' AND name LIKE 'book_layout_versions_same_project%'"
        ).fetchall()
        for name, _sql in guards:
            conn.execute(f"DROP TRIGGER {name}")
        first = conn.execute("SELECT MAX(id) FROM book_layout_versions").fetchone()[0] + 1
        for number, document in enumerate(documents.values()):
            assert document != good
            conn.execute(
                "INSERT INTO book_layout_versions (project_id, version_no, data, change_note, created_by, created_at)"
                " VALUES (?, ?, ?, '', '', '2026-12-26T00:00:00.000Z')",
                (project.id, 2 + number, document),
            )
        for _name, sql in guards:
            conn.execute(sql)
    portrait = f"gebruikt afbeelding #{foreign_image} van een ander project als gezinsportret."
    assert backend.check_integrity() == [
        f"Opmaakversie {first} {portrait}",
        f"Opmaakversie {first + 1} {portrait}",
        f"Opmaakversie {first + 2} {portrait}",
        f"Opmaakversie {first + 3} noemt bij “Zoek mee” scène {foreign_scene} van een ander project.",
    ]


def test_the_portrait_survives_a_backup(backend: Backend, project: Project, tmp_path: Path) -> None:
    make_v2_book(backend, project)
    plan = engine.build_plan(backend, project.id)
    path = backend.create_backup().path
    assert Backend.verify_backup(path) == []
    Backend.restore_backup(path, tmp_path / "terug")
    new = Backend(tmp_path / "terug")
    again = engine.build_plan(new, project.id)
    assert again.fingerprint == plan.fingerprint and again.book.portrait_image == plan.book.portrait_image
    assert new.images.path(again.book.portrait_image).read_bytes() == v2_artwork(variant=8)
    # Zonder het bestand van het portret is de back-up niet goed, en dat zegt de controle.
    (file,) = [item for item in path.rglob("*") if item.is_file() and plan.book.portrait_image.sha256 in item.name]
    file.unlink()
    (problem,) = Backend.verify_backup(path)
    assert "ontbreekt" in problem


# ----------------------------------------------------------------------------
# De exportpoort van de kern, zonder engine
# ----------------------------------------------------------------------------


def gate_codes(backend: Backend, project: Project, kind: str = "released", manifest=None) -> list[str]:
    """De redenen waarom de poort van de kern dit boek tegenhoudt; leeg = het mag door."""
    parts = gate_parts(backend, project.id, kind=kind, fingerprint=GATE_FINGERPRINT)
    if manifest is not None:
        manifest(parts["manifest"])
    try:
        core_export(backend, project.id, kind=kind, manifest=parts["manifest"], fingerprint=GATE_FINGERPRINT)
    except ExportRefused as refusal:
        return sorted({reason["code"] for reason in refusal.reasons})
    return []


def test_the_fixed_order_and_the_missing_parts() -> None:
    fixed = ["title", "portrait", "portrait", *["scene"] * 16, "search", "search", "talk", "drawing", "colophon"]
    for count in (0, 1, 7, 8):
        assert list(v2_page_kinds(count)) == fixed and len(fixed) == tax.V2_PAGE_COUNT
    assert len(v2_page_kinds(10)) == 28 and v2_page_kinds(10).count("scene") == 20
    empty = {code for code, _where, _message in v2_missing_parts(normalize_layout({"format": "v2", "colophon": ""}), [])}
    assert empty == {
        "portrait_names_missing", "search_incomplete", "talk_questions_missing", "drawing_prompt_missing", "colophon_missing",
    }


def test_the_core_gate_refuses_a_v2_book_with_gaps(backend: Backend, project: Project) -> None:
    """Ook zonder engine: de kern rekent zelf na wat er ontbreekt. Een review-PDF mag wel."""
    scenes = make_v2_book(backend, project)
    data = backend.books.get_layout(project.id).data
    core_approve(backend, project.id)
    assert gate_codes(backend, project, "released") == gate_codes(backend, project, "final") == []

    for change, code in (
        ({"portrait": {**data["portrait"], "names": []}}, "portrait_names_missing"),
        ({"portrait": {**data["portrait"], "image_id": None}}, "portrait_missing"),
        ({"search": {"items": data["search"]["items"][:4]}}, "search_incomplete"),
        ({"talk": {**data["talk"], "questions": []}}, "talk_questions_missing"),
        ({"talk": {**data["talk"], "drawing_prompt": ""}}, "drawing_prompt_missing"),
        ({"colophon": ""}, "colophon_missing"),
    ):
        backend.books.save_layout(project.id, {**data, **change})
        assert gate_codes(backend, project, "released") == gate_codes(backend, project, "final") == [code], change
        assert gate_codes(backend, project, "review") == []
    backend.books.save_layout(project.id, data)
    # Een scène die uit het boek gaat: er is een plaat te weinig, en een ding om te zoeken heeft geen plaat meer.
    backend.scenes.set_archived(scenes[0].id, True)
    assert set(gate_codes(backend, project, "released")) == {"v2_scene_count", "search_incomplete"}
    assert gate_codes(backend, project, "review") == []


def test_the_core_gate_checks_the_pages_and_the_portrait_it_is_told(backend: Backend, project: Project) -> None:
    make_v2_book(backend, project)
    core_approve(backend, project.id)
    other = approve_image(backend, backend.images.import_generated(project.id, v2_artwork(variant=12), "ander.png"))

    def swap_pages(manifest: dict) -> None:
        pages = manifest["page_plan"]["pages"]
        pages[21]["kind"], pages[22]["kind"] = pages[22]["kind"], pages[21]["kind"]

    def other_format(manifest: dict) -> None:
        manifest["page_plan"]["format"] = "free"

    def without_format(manifest: dict) -> None:
        del manifest["page_plan"]["format"]

    def other_portrait(manifest: dict) -> None:
        manifest["portrait"].update(image_id=other.id, image_sha256=other.sha256)

    def other_names(manifest: dict) -> None:
        manifest["portrait"]["names"] = ["Lucas", "mama", "mami"]

    def no_portrait(manifest: dict) -> None:
        manifest["portrait"].update(image_id=None, image_sha256=None)

    for change, code in (
        (swap_pages, "page_plan_mismatch"),
        (other_format, "page_plan_mismatch"),
        (without_format, "page_plan_mismatch"),
        (other_portrait, "portrait_not_as_chosen"),
        (other_names, "portrait_not_as_chosen"),
        (no_portrait, "portrait_not_as_chosen"),
    ):
        assert gate_codes(backend, project, "released", change) == [code], change.__name__
    # Een leeg portret mag alleen in een review-PDF: dan staat er een grijs vak.
    assert gate_codes(backend, project, "review", no_portrait) == []

    for broken in (lambda m: m.pop("portrait"), lambda m: m.update(portrait=[]), lambda m: m["portrait"].update(names=[1])):
        parts = gate_parts(backend, project.id, kind="review")
        broken(parts["manifest"])
        with pytest.raises(ExportRefused) as refusal:
            core_export(backend, project.id, kind="review", manifest=parts["manifest"])
        (reason,) = refusal.value.reasons
        assert "'portrait' ontbreekt of is onvolledig" in reason["message"]


def test_a_free_book_has_no_portrait_in_its_account(backend: Backend, project: Project) -> None:
    make_v2_book(backend, project)
    portrait = backend.books.get_layout(project.id).data["portrait"]["image_id"]
    cover = backend.books.get_layout(project.id).data["cover"]["image_id"]
    empty = {key: tax.DEFAULT_BOOK_LAYOUT[key] for key in ("portrait", "search", "talk", "colophon")}
    backend.books.save_layout(
        project.id, {"format": "free", "text_color": "#000000", "font_family": "andika", "text_align": "center",
                     "line_spacing": 1.5, "text_zone": {"left": 6, "right": 32, "top": 12, "bottom": 88},
                     "cover": {"image_id": cover}, **empty}
    )
    assert gate_codes(backend, project, "review", lambda manifest: manifest.pop("portrait")) == []  # hoeft het niet te noemen
    image = backend.images.get(portrait)

    def claims_portrait(manifest: dict) -> None:
        manifest["portrait"] = {"image_id": image.id, "image_sha256": image.sha256, "names": []}

    assert gate_codes(backend, project, "review", claims_portrait) == ["portrait_not_as_chosen"]
    assert engine.export_output(backend, project.id, "review", is_mock=False, actor=TEST_ACTOR).manifest["portrait"] == {
        "image_id": None, "image_sha256": None, "names": [],
    }


@pytest.mark.parametrize(
    ("part", "code"), [("portrait", "portrait_missing"), ("cover", "cover_image_missing")], ids=["portret", "kaft"]
)
def test_the_core_gate_stops_for_a_chosen_picture_that_was_put_away(
    backend: Backend, project: Project, part: str, code: str
) -> None:
    """Een gekozen beeld dat daarna is gearchiveerd of afgekeurd, wordt niet gedrukt en nooit stilletjes vervangen."""
    make_v2_book(backend, project)
    core_approve(backend, project.id)
    chosen = backend.images.get(backend.books.get_layout(project.id).data[part]["image_id"])
    for put_away, reason in (
        (lambda: backend.images.set_archived(chosen.id, True), "is gearchiveerd of bestaat niet meer"),
        (lambda: (backend.images.set_archived(chosen.id, False), backend.images.set_status(chosen.id, "rejected")), "is afgekeurd"),
    ):
        put_away()
        parts = gate_parts(backend, project.id, kind="final", fingerprint=GATE_FINGERPRINT)
        with pytest.raises(ExportRefused) as refusal:
            core_export(backend, project.id, kind="final", manifest=parts["manifest"], fingerprint=GATE_FINGERPRINT)
        (stop,) = [item for item in refusal.value.reasons if item["code"] == code]
        assert reason in stop["message"]
        assert code in codes(engine.build_plan(backend, project.id).errors)  # de engine zegt hetzelfde


def test_the_portrait_file_is_checked_by_the_core_gate(backend: Backend, project: Project) -> None:
    make_v2_book(backend, project)
    core_approve(backend, project.id)
    portrait = backend.images.get(backend.books.get_layout(project.id).data["portrait"]["image_id"])
    path = backend.images.path(portrait)
    data = path.read_bytes()
    path.write_bytes(v2_artwork(variant=13))
    assert gate_codes(backend, project, "released") != []
    path.write_bytes(data)
    assert gate_codes(backend, project, "released") == []


def test_two_v2_books_side_by_side_stay_apart(backend: Backend, project: Project) -> None:
    make_v2_book(backend, project)
    first = engine.build_plan(backend, project.id).fingerprint
    other = backend.projects.create("Emma")
    scenes = make_v2_book(backend, other, confirm=False, title="Emma en de muts")
    second = engine.build_plan(backend, other.id)
    assert engine.build_plan(backend, project.id).fingerprint == first != second.fingerprint
    assert {item["scene_id"] for item in second.book.settings["search"]["items"]} == {scene.id for scene in scenes[:5]}
    assert [finding for finding in codes(second.findings) if finding != "image_below_target_resolution"] == []
