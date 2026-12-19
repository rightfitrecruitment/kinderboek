"""Adversariële tests voor het versiemechanisme: Story Bible-onderdelen, scènes en ``normalize_entity_data``.

Deze tests vallen de beloften uit CLAUDE.md ("Regels van het datamodel") aan via de publieke API:

- versies zijn alleen-toevoegen, doorlopend genummerd en de hoogste is de huidige;
- opslaan zonder wijziging maakt geen versie, geen logregel en raakt ``projects.updated_at`` niet;
- actieve scènes zijn altijd precies 1..n genummerd, gearchiveerde staan op 0;
- elke geslaagde schrijvende bewerking schrijft precies één logregel, een mislukte geen.

Tests met ``xfail(strict=True, reason="BUG: ...")`` leggen een echte fout in de kern vast.
Ruwe SQL wordt alleen gebruikt om de toestand te bekijken of om oude data na te bootsen.
"""

from __future__ import annotations

import random
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

import pytest

from helpers import png_bytes
from kinderboek.core import Backend, Event, NotFoundError, Project, ValidationError
from kinderboek.core.taxonomy import number_from_form

CAST_KINDS = ("character", "location", "object")
SINGLETON_KINDS = ("personalization", "story", "style")


# ----------------------------------------------------------------------------
# Hulpfuncties
# ----------------------------------------------------------------------------


def event_count(backend: Backend) -> int:
    """Het aantal regels in het hele logboek (alle projecten samen)."""
    with backend.db.read() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM events").fetchone()[0])


def world_state(backend: Backend, project_ids: list[int]) -> dict:
    """Alles wat een schrijvende bewerking in dit deel van de kern kan veranderen, per project.

    ``version_id`` legt de inhoud vast (versies zijn onveranderlijk), dus dit is goedkoop en volledig.
    """
    state = {}
    for project_id in project_ids:
        entities = backend.bible.list_entities(project_id, include_archived=True)
        scenes = backend.scenes.list(project_id, include_archived=True)
        state[project_id] = (
            tuple((entity.id, entity.is_archived, entity.version_id) for entity in entities),
            tuple((scene.id, scene.position, scene.is_archived, scene.version_id) for scene in scenes),
            len(backend.snapshots.list(project_id)),
        )
    return state


def all_histories(backend: Backend, project_ids: list[int]) -> dict:
    """De volledige versiegeschiedenis van alle onderdelen en scènes (nieuwste eerst)."""
    dump = {}
    for project_id in project_ids:
        for entity in backend.bible.list_entities(project_id, include_archived=True):
            dump["entity", entity.id] = backend.bible.history(entity.id)
        for scene in backend.scenes.list(project_id, include_archived=True):
            dump["scene", scene.id] = backend.scenes.history(scene.id)
    return dump


def assert_version_invariants(backend: Backend, project_ids: list[int]) -> None:
    """Versienummers lopen door vanaf 1 en de huidige versie is de hoogste."""
    for project_id in project_ids:
        for entity in backend.bible.list_entities(project_id, include_archived=True):
            history = backend.bible.history(entity.id)
            assert [version.version_no for version in history] == list(range(len(history), 0, -1))
            assert (entity.version_no, entity.version_id) == (history[0].version_no, history[0].id)
            assert (entity.name, entity.data) == (history[0].name, history[0].data)
        for scene in backend.scenes.list(project_id, include_archived=True):
            history = backend.scenes.history(scene.id)
            assert [version.version_no for version in history] == list(range(len(history), 0, -1))
            assert (scene.version_no, scene.version_id) == (history[0].version_no, history[0].id)
            assert (scene.title, scene.story_text, scene.entity_ids) == (
                history[0].title,
                history[0].story_text,
                history[0].entity_ids,
            )


def assert_book_order(backend: Backend, project_id: int) -> None:
    """Actieve scènes staan op 1..n, gearchiveerde op 0 - volgens de API én volgens de tabel zelf."""
    active = backend.scenes.list(project_id)
    assert [scene.position for scene in active] == list(range(1, len(active) + 1))
    everything = backend.scenes.list(project_id, include_archived=True)
    assert [scene.id for scene in everything[: len(active)]] == [scene.id for scene in active]
    assert all(scene.is_archived and scene.position == 0 for scene in everything[len(active) :])
    with backend.db.read() as conn:
        rows = conn.execute(
            "SELECT position, is_archived FROM scenes WHERE project_id = ? ORDER BY position, id", (project_id,)
        ).fetchall()
    assert sorted(row["position"] for row in rows if not row["is_archived"]) == list(range(1, len(active) + 1))
    assert all(row["position"] == 0 for row in rows if row["is_archived"])


@contextmanager
def leaves_no_trace(backend: Backend, project_id: int) -> Iterator[None]:
    """Het blok mag geen logregel schrijven en het project niet als 'zojuist gewijzigd' markeren."""
    before = (event_count(backend), backend.projects.get(project_id).updated_at)
    time.sleep(0.003)  # de klok tikt per milliseconde: zo zou een stiekeme wijziging van updated_at zichtbaar zijn
    yield
    assert (event_count(backend), backend.projects.get(project_id).updated_at) == before


def one_event(backend: Backend, project_id: int, call: Callable[[], object]) -> tuple[object, Event]:
    """Voer ``call`` uit en eis dat er precies één logregel bij komt; geef resultaat en logregel terug."""
    before = event_count(backend)
    result = call()
    assert event_count(backend) == before + 1
    return result, backend.projects.events(project_id, limit=1)[0]


@pytest.fixture
def cast(backend: Backend, project: Project) -> dict[str, int]:
    return {
        "mila": backend.bible.create_entity(project.id, "character", "Mila").id,
        "room": backend.bible.create_entity(project.id, "location", "Slaapkamer").id,
        "lamp": backend.bible.create_entity(project.id, "object", "Sterrenlamp").id,
    }


# ----------------------------------------------------------------------------
# Opslaan zonder wijziging: wat telt als "hetzelfde"?
# ----------------------------------------------------------------------------

BASE_NAME = "Mila de Grote"
BASE_DATA = {"role": "Hoofdpersoon", "hair": "bruin", "clothing": "rode sjaal\nblauwe laarzen"}


@pytest.mark.parametrize(
    ("name", "data"),
    [
        pytest.param(BASE_NAME, dict(reversed(list(BASE_DATA.items()))), id="andere-sleutelvolgorde"),
        pytest.param(BASE_NAME, {**BASE_DATA, "eyes": None, "face": "", "notes": " \n\t "}, id="lege-velden"),
        pytest.param(BASE_NAME, {**BASE_DATA, "hair": "\t bruin \n"}, id="witruimte-om-tekst"),
        pytest.param(BASE_NAME, {**BASE_DATA, "role": "  Hoofdpersoon "}, id="witruimte-om-keuze"),
        pytest.param("  Mila   de\tGrote ", BASE_DATA, id="witruimte-in-naam"),
        pytest.param("Mila\nde\r\nGrote", BASE_DATA, id="regeleinden-in-naam"),
        pytest.param("Mila de Grote", BASE_DATA, id="harde-spatie-in-naam"),
    ],
)
def test_entity_resave_in_other_spelling_leaves_no_trace(
    backend: Backend, project: Project, name: str, data: dict
) -> None:
    mila = backend.bible.create_entity(project.id, "character", BASE_NAME, BASE_DATA)

    with leaves_no_trace(backend, project.id):
        same = backend.bible.update_entity(mila.id, name, data, change_note="niets veranderd", actor="Anna")

    assert same == mila  # ook wijzigingsnotitie en 'gewijzigd door' blijven die van versie 1
    assert backend.bible.history(mila.id) == [backend.bible.get_version(mila.id, 1)]


#: Ronde 1 (514ce39): de kern neemt geen tekst aan als getal (taxonomy.FIELD_TYPES). Een formulier zet
#: getypte tekst eerst om met ``number_from_form``; tekst die zo bij de kern aankomt, is een invoerfout.
TEXT_IS_NO_NUMBER = pytest.mark.xfail(
    strict=True,
    raises=ValidationError,
    reason=(
        "VERWACHTING ACHTERHAALD (514ce39): de kern neemt geen tekst aan als getal (taxonomy.FIELD_TYPES), dus"
        " een getal als tekst is een invoerfout en geen 'zelfde waarde'. De beweringen met de regel:"
        " test_number_spellings_typed_in_a_form_are_no_change_or_a_clean_refusal"
    ),
)


@pytest.mark.parametrize(
    "age",
    [
        pytest.param("6", marks=TEXT_IS_NO_NUMBER),
        6.0,
        pytest.param(" 6 ", marks=TEXT_IS_NO_NUMBER),
        pytest.param("6.0", marks=TEXT_IS_NO_NUMBER),
        pytest.param("06", marks=TEXT_IS_NO_NUMBER),
        pytest.param("6e0", marks=TEXT_IS_NO_NUMBER),
        pytest.param("\t6\n", marks=TEXT_IS_NO_NUMBER),
        Decimal("6"),
        pytest.param("６", marks=TEXT_IS_NO_NUMBER),
    ],
)
def test_number_spellings_of_the_same_value_are_no_change(backend: Backend, project: Project, age: object) -> None:
    first = backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila", "child_age": 6})

    with leaves_no_trace(backend, project.id):
        same = backend.bible.save_singleton(
            project.id, "personalization", {"child_age": age, "child_first_name": " Mila "}
        )

    assert same == first
    assert same.data == {"child_first_name": "Mila", "child_age": 6}
    assert type(same.data["child_age"]) is int  # geen 6.0 of True in de opslag


# Ronde 1 (514ce39): de kern neemt geen tekst aan als getal; een formulier zet getypte tekst eerst om met
# taxonomy.number_from_form. "Zelfde getal, andere spelling = geen wijziging" geldt nu voor wat het formulier
# ervan maakt. Wat tekst blijft, en tekst die buiten het formulier om binnenkomt, is een nette invoerfout.
# Alles zonder spoor.
@pytest.mark.parametrize("age", ["6", " 6 ", "6.0", "06", "6e0", "\t6\n", "６"])
def test_number_spellings_typed_in_a_form_are_no_change_or_a_clean_refusal(
    backend: Backend, project: Project, age: str
) -> None:
    first = backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila", "child_age": 6})
    typed = number_from_form(age)

    with leaves_no_trace(backend, project.id):
        if isinstance(typed, str):  # het formulier laat het als tekst staan: het veld weigert het
            with pytest.raises(ValidationError, match="geen tekst"):
                backend.bible.save_singleton(
                    project.id, "personalization", {"child_age": typed, "child_first_name": " Mila "}
                )
        else:
            same = backend.bible.save_singleton(
                project.id, "personalization", {"child_age": typed, "child_first_name": " Mila "}
            )
            assert same == first
        with pytest.raises(ValidationError, match="geen tekst"):  # buiten het formulier om: altijd een invoerfout
            backend.bible.save_singleton(project.id, "personalization", {"child_age": age, "child_first_name": "Mila"})

    stored = backend.bible.get_singleton(project.id, "personalization")
    assert stored == first
    assert stored.data == {"child_first_name": "Mila", "child_age": 6}
    assert type(stored.data["child_age"]) is int  # geen 6.0 of Decimal in de opslag


@pytest.mark.xfail(
    strict=True,
    raises=ValidationError,
    reason=(
        "VERWACHTING ACHTERHAALD (514ce39): leeftijd 6.5 en '6' zijn geen geldige invoer meer (alleen hele getallen"
        " 1 t/m 12, geen tekst). De wijzigingen met geldige waarden:"
        " test_case_and_real_text_changes_do_count_as_changes_with_valid_numbers"
    ),
)
def test_case_and_real_text_changes_do_count_as_changes(backend: Backend, project: Project) -> None:
    """De andere kant van de medaille: een echte wijziging mag nooit als 'hetzelfde' worden gezien."""
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"hair": "bruin haar"})

    renamed, event = one_event(backend, project.id, lambda: backend.bible.update_entity(mila.id, "mila", mila.data))
    assert (renamed.version_no, renamed.name) == (2, "mila")
    assert event.details == {"kind": "character", "name": "mila", "version_no": 2}

    inner, _ = one_event(
        backend, project.id, lambda: backend.bible.update_entity(mila.id, "mila", {"hair": "bruin  haar"})
    )
    assert (inner.version_no, inner.data) == (3, {"hair": "bruin  haar"})  # witruimte ín tekst is inhoud

    emptied, _ = one_event(backend, project.id, lambda: backend.bible.update_entity(mila.id, "mila", {"hair": " "}))
    assert (emptied.version_no, emptied.data) == (4, {})  # een veld leegmaken is ook een wijziging

    half, _ = one_event(
        backend, project.id, lambda: backend.bible.save_singleton(project.id, "personalization", {"child_age": 6.5})
    )
    again, _ = one_event(
        backend, project.id, lambda: backend.bible.save_singleton(project.id, "personalization", {"child_age": "6"})
    )
    assert (half.data, again.data, again.version_no) == ({"child_age": 6.5}, {"child_age": 6}, 2)


# Ronde 1 (514ce39): een getalveld neemt alleen hele getallen binnen de grenzen aan, geen tekst. Dezelfde
# bewering als hierboven (een echte wijziging telt altijd), met waarden die nu geldig zijn.
def test_case_and_real_text_changes_do_count_as_changes_with_valid_numbers(backend: Backend, project: Project) -> None:
    """De andere kant van de medaille: een echte wijziging mag nooit als 'hetzelfde' worden gezien."""
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"hair": "bruin haar"})

    renamed, event = one_event(backend, project.id, lambda: backend.bible.update_entity(mila.id, "mila", mila.data))
    assert (renamed.version_no, renamed.name) == (2, "mila")
    assert event.details == {"kind": "character", "name": "mila", "version_no": 2}

    inner, _ = one_event(
        backend, project.id, lambda: backend.bible.update_entity(mila.id, "mila", {"hair": "bruin  haar"})
    )
    assert (inner.version_no, inner.data) == (3, {"hair": "bruin  haar"})  # witruimte ín tekst is inhoud

    emptied, _ = one_event(backend, project.id, lambda: backend.bible.update_entity(mila.id, "mila", {"hair": " "}))
    assert (emptied.version_no, emptied.data) == (4, {})  # een veld leegmaken is ook een wijziging

    six, _ = one_event(
        backend, project.id, lambda: backend.bible.save_singleton(project.id, "personalization", {"child_age": 6})
    )
    seven, _ = one_event(
        backend, project.id, lambda: backend.bible.save_singleton(project.id, "personalization", {"child_age": 7.0})
    )
    assert (six.data, seven.data, seven.version_no) == ({"child_age": 6}, {"child_age": 7}, 2)
    assert type(seven.data["child_age"]) is int


def test_name_length_limit_counts_the_cleaned_name(backend: Backend, project: Project) -> None:
    """200 tekens mag, 201 niet - geteld ná het opschonen van witruimte, voor onderdelen én scènes."""
    padded = "  " + "ab " * 66 + "é" * 2 + "   \n"  # 66 x "ab " + 2 = precies 200 tekens na opschonen
    entity = backend.bible.create_entity(project.id, "character", padded)
    scene = backend.scenes.create(project.id, padded)
    assert len(entity.name) == len(scene.title) == 200 and entity.name == scene.title

    with leaves_no_trace(backend, project.id):
        assert backend.bible.update_entity(entity.id, entity.name + " ", {}) == entity
        assert backend.scenes.update(scene.id, "\t" + scene.title, "", "", []) == scene
        for too_long in (entity.name + "x", "x " * 100 + "y"):
            with pytest.raises(ValidationError, match="hooguit 200"):
                backend.bible.update_entity(entity.id, too_long, {})
            with pytest.raises(ValidationError, match="hooguit 200"):
                backend.scenes.update(scene.id, too_long, "", "", [])
            with pytest.raises(ValidationError, match="hooguit 200"):
                backend.scenes.create(project.id, too_long)


NASTY_TEXTS = [
    pytest.param("Zoë draagt een café-jasje", id="unicode-nfd"),
    pytest.param("regel 1\r\nregel 2\rregel 3", id="windows-en-mac-regeleinden"),
    pytest.param("voor\x00na", id="nul-teken-midden-in"),
    pytest.param("​onzichtbaar​", id="nulbreedte-spatie"),
    pytest.param("שלום 🧣 ‮omgekeerd", id="rtl-en-emoji"),
    pytest.param("x" * 300_000, id="heel-lang"),
    pytest.param('{"json": [1, 2]} \\ " \' -- ; DROP TABLE scenes', id="aanhalingstekens"),
]


@pytest.mark.parametrize("text", NASTY_TEXTS)
def test_saving_back_what_was_just_stored_is_never_a_change(backend: Backend, project: Project, text: str) -> None:
    """Wat de kern ook met lastige tekst doet: dezelfde invoer nóg eens opslaan, of opslaan wat je terugleest,
    mag geen versie opleveren. Zo niet, dan vult elke klik op 'Opslaan' de geschiedenis met ruis."""
    entity = backend.bible.create_entity(project.id, "character", "Zoë", {"clothing": text, "notes": text})
    scene = backend.scenes.create(project.id, "Titel", text, text, [entity.id])

    with leaves_no_trace(backend, project.id):
        # 1. exact dezelfde invoer opnieuw
        assert backend.bible.update_entity(entity.id, "Zoë", {"clothing": text, "notes": text}) == entity
        assert backend.scenes.update(scene.id, "Titel", text, text, [entity.id]) == scene
        # 2. opslaan wat de kern zelf teruggeeft
        assert backend.bible.update_entity(entity.id, entity.name, entity.data) == entity
        assert (
            backend.scenes.update(scene.id, scene.title, scene.story_text, scene.illustration_brief, scene.entity_ids)
            == scene
        )
        # 3. herstellen naar wat er al staat
        assert backend.bible.restore(entity.id, 1) == entity
        assert backend.scenes.restore(scene.id, 1) == scene

    assert len(backend.bible.history(entity.id)) == 1 and len(backend.scenes.history(scene.id)) == 1
    assert backend.check_integrity() == []


@pytest.mark.xfail(
    strict=True,
    reason="BUG: normalize_entity_data laat \\r\\n staan; dezelfde tekst met Windows-regeleinden geeft een nieuwe versie",
)
def test_windows_line_endings_in_entity_text_are_no_change(backend: Backend, project: Project) -> None:
    """Scènes behandelen ``\\r\\n`` en ``\\n`` als dezelfde tekst (zie test_scenes.py); de Story Bible hoort dat ook te doen.

    Een formulier in een browser stuurt regeleinden als ``\\r\\n``. Het veld 'companions' is zelfs
    uitdrukkelijk "één per regel".
    """
    saved = backend.bible.save_singleton(project.id, "personalization", {"companions": "Opa Jan\nPoes Minoes"})

    same = backend.bible.save_singleton(project.id, "personalization", {"companions": "Opa Jan\r\nPoes Minoes"})

    assert same.version_no == saved.version_no == 1
    assert "\r" not in same.data["companions"]


@pytest.mark.parametrize(
    ("title", "story_text", "brief", "links"),
    [
        pytest.param("  De   tuin\n", "Tekst\nmet regels", "Beeld", ["lamp", "mila"], id="titel-witruimte"),
        pytest.param("De tuin", "\r\n Tekst\r\nmet regels \r\n", "Beeld\r", ["mila", "lamp"], id="windows-regeleinden"),
        pytest.param("De tuin", "Tekst\rmet regels", "\tBeeld ", ["mila", "lamp"], id="oude-mac-regeleinden"),
        pytest.param("De tuin", "Tekst\nmet regels", "Beeld", ["lamp", "mila", "lamp", "mila"], id="dubbele-koppelingen"),
    ],
)
def test_scene_resave_in_other_spelling_leaves_no_trace(
    backend: Backend, project: Project, cast: dict[str, int], title: str, story_text: str, brief: str, links: list[str]
) -> None:
    scene = backend.scenes.create(project.id, "De tuin", "Tekst\nmet regels", "Beeld", [cast["mila"], cast["lamp"]])

    with leaves_no_trace(backend, project.id):
        same = backend.scenes.update(
            scene.id, title, story_text, brief, [cast[key] for key in links], change_note="niets", actor="Anna"
        )
        # Id's als tekst (zoals ze uit een formulier komen) zijn dezelfde koppelingen.
        backend.scenes.update(scene.id, title, story_text, brief, [str(cast[key]) for key in links])

    assert same == scene
    assert len(backend.scenes.history(scene.id)) == 1


def test_noop_saves_do_not_make_the_bible_look_changed_since_the_snapshot(
    backend: Backend, project: Project, cast: dict[str, int]
) -> None:
    """Samenspel met snapshots: 'niets veranderd' moet ook voor de hash van de hele bible gelden."""
    style = backend.bible.save_singleton(project.id, "style", {"medium": "aquarel"})
    first, second = (backend.scenes.create(project.id, title, "tekst", "", [cast["mila"]]) for title in ("Een", "Twee"))
    backend.snapshots.create(project.id, "v1")
    assert backend.snapshots.changed_since_latest(project.id) is False

    with leaves_no_trace(backend, project.id):
        backend.bible.save_singleton(project.id, "style", {"medium": " aquarel ", "notes": None})
        backend.bible.update_entity(cast["mila"], " Mila ", {})
        backend.bible.restore(style.id, 1)
        backend.bible.set_archived(cast["mila"], False)
        backend.scenes.update(first.id, "Een", "tekst\r\n", "", [cast["mila"], cast["mila"]])
        backend.scenes.restore(first.id, 1)
        backend.scenes.move(first.id, 0)
        backend.scenes.move(first.id, -7)  # staat al vooraan
        backend.scenes.move(second.id, 10**9)  # staat al achteraan
        backend.scenes.reorder(project.id, [first.id, second.id])
        backend.scenes.set_archived(first.id, False)
    assert backend.snapshots.changed_since_latest(project.id) is False

    backend.scenes.move(second.id, -1)  # alleen de volgorde wijzigt: geen nieuwe inhoudsversie, wél een andere bible
    assert backend.snapshots.changed_since_latest(project.id) is True
    assert backend.scenes.get(second.id).version_no == 1


# ----------------------------------------------------------------------------
# Getallen en onopslaanbare invoer
# ----------------------------------------------------------------------------


# Was xfail ("nan/inf/te grote getallen geven IntegrityError of OverflowError"). Opgelost in 514ce39:
# markering weggehaald. Bij de vier tekstwaarden komt de ValidationError nu uit de regel "geen tekst als
# getal"; bij float('nan'), float('inf') en 10**400 uit de controle op eindige getallen en grenzen.
@pytest.mark.parametrize(
    "age",
    [
        "nan",
        "inf",
        "-Infinity",
        "1e999",
        pytest.param(float("nan"), id="float-nan"),
        pytest.param(float("inf"), id="float-inf"),
        pytest.param(10**400, id="int-10**400"),
    ],
)
def test_non_finite_numbers_are_rejected_as_input_errors(backend: Backend, project: Project, age: object) -> None:
    """Wie 'inf' of 'nan' in het veld Leeftijd typt, hoort "'Leeftijd' moet een getal zijn." te krijgen."""
    with pytest.raises(ValidationError):
        backend.bible.save_singleton(project.id, "personalization", {"child_age": age})


@pytest.mark.xfail(
    strict=True,
    raises=ValidationError,
    reason=(
        "VERWACHTING ACHTERHAALD (514ce39): de 'geldige' vervolgpoging gebruikt leeftijd -0.0, en dat is nu buiten"
        " de grenzen (1 t/m 12). Dezelfde beweringen met een geldige leeftijd:"
        " test_a_save_that_blows_up_leaves_nothing_half_written_and_the_next_valid_save_is_version_1"
    ),
)
def test_a_save_that_blows_up_leaves_nothing_half_written(backend: Backend, project: Project) -> None:
    """Welke fout een onmogelijk getal ook geeft: er mag geen half onderdeel (zonder versie) achterblijven."""
    with leaves_no_trace(backend, project.id):
        with pytest.raises(Exception):  # noqa: B017,PT011 - het soort fout is hier niet het punt (zie de test hierboven)
            backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila", "child_age": "inf"})

    assert backend.bible.get_singleton(project.id, "personalization") is None
    with backend.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM bible_entities").fetchone()[0] == 0
    # De volgende, geldige poging begint gewoon bij versie 1.
    saved = backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila", "child_age": -0.0})
    assert (saved.version_no, saved.data) == (1, {"child_first_name": "Mila", "child_age": 0})
    assert backend.check_integrity() == []


# Ronde 1 (514ce39): een leeftijd ligt tussen 1 en 12. Dezelfde beweringen als hierboven; de geldige
# vervolgpoging gebruikt nu 6.0 (ook een kommagetal dat als heel getal wordt opgeslagen).
def test_a_save_that_blows_up_leaves_nothing_half_written_and_the_next_valid_save_is_version_1(
    backend: Backend, project: Project
) -> None:
    """Welke fout een onmogelijk getal ook geeft: er mag geen half onderdeel (zonder versie) achterblijven."""
    with leaves_no_trace(backend, project.id):
        with pytest.raises(Exception):  # noqa: B017,PT011 - het soort fout is hier niet het punt (zie de test hierboven)
            backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila", "child_age": "inf"})

    assert backend.bible.get_singleton(project.id, "personalization") is None
    with backend.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM bible_entities").fetchone()[0] == 0
    # De volgende, geldige poging begint gewoon bij versie 1.
    saved = backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila", "child_age": 6.0})
    assert (saved.version_no, saved.data) == (1, {"child_first_name": "Mila", "child_age": 6})
    assert type(saved.data["child_age"]) is int
    assert backend.check_integrity() == []


@pytest.mark.xfail(
    strict=True,
    reason="BUG: naam/titel die met een NUL-teken begint komt langs clean_name en strandt op de CHECK in SQLite (IntegrityError)",
)
@pytest.mark.parametrize("target", ["entity_name", "entity_rename", "scene_title", "scene_retitle"])
def test_name_starting_with_nul_character_is_a_clean_input_error(
    backend: Backend, project: Project, target: str
) -> None:
    """SQLite telt ``length()`` tot het eerste NUL-teken; voor de database is zo'n naam dus leeg.

    Accepteren (en netjes opslaan) of weigeren met een ValidationError is allebei goed;
    een ruwe databasefout is dat niet.
    """
    entity = backend.bible.create_entity(project.id, "character", "Mila")
    scene = backend.scenes.create(project.id, "Titel")
    calls = {
        "entity_name": lambda: backend.bible.create_entity(project.id, "character", "\x00Mila"),
        "entity_rename": lambda: backend.bible.update_entity(entity.id, "\x00Mila", {}),
        "scene_title": lambda: backend.scenes.create(project.id, "\x00Titel"),
        "scene_retitle": lambda: backend.scenes.update(scene.id, "\x00Titel", "", "", []),
    }
    try:
        calls[target]()
    except ValidationError:
        pass


@pytest.mark.xfail(
    strict=True,
    reason="BUG: tekst met een los surrogaat (afgekapte emoji uit JavaScript/JSON) geeft UnicodeEncodeError i.p.v. ValidationError",
)
@pytest.mark.parametrize("target", ["entity_data", "scene_text"])
def test_text_with_lone_surrogate_is_a_clean_input_error(backend: Backend, project: Project, target: str) -> None:
    broken = "sjaal \ud83e"  # eerste helft van 🧣, zoals een op lengte afgekapte JS-string die oplevert
    try:
        if target == "entity_data":
            backend.bible.create_entity(project.id, "character", "Mila", {"clothing": broken})
        else:
            backend.scenes.create(project.id, "Titel", broken)
    except ValidationError:
        pass


# ----------------------------------------------------------------------------
# Herstellen
# ----------------------------------------------------------------------------


def test_restore_chains_keep_numbering_and_copy_content_exactly(backend: Backend, project: Project) -> None:
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"clothing": "rode sjaal"}, actor="Anna")
    backend.bible.update_entity(mila.id, "Milla", {"clothing": "gele regenjas", "hair": "bruin"}, change_note="v2")
    backend.bible.update_entity(mila.id, "Mila", {"hair": "bruin"}, change_note="v3")

    fourth, event = one_event(backend, project.id, lambda: backend.bible.restore(mila.id, 2, actor=" Bram "))
    assert (fourth.version_no, fourth.name, fourth.data) == (4, "Milla", {"clothing": "gele regenjas", "hair": "bruin"})
    assert (fourth.change_note, fourth.updated_by) == ("Hersteld vanaf versie 2", "Bram")
    assert event.action == "entity.restored" and event.actor == "Bram"
    assert event.details == {"kind": "character", "name": "Milla", "from_version": 2, "version_no": 4}

    with leaves_no_trace(backend, project.id):
        assert backend.bible.restore(mila.id, 2).version_no == 4  # inhoud van 2 staat er al
        assert backend.bible.restore(mila.id, 4).version_no == 4  # de huidige versie zelf

    fifth = backend.bible.restore(mila.id, 3)
    sixth = backend.bible.restore(mila.id, 4)  # een herstelde versie herstellen
    assert (fifth.version_no, sixth.version_no) == (5, 6)
    assert (sixth.name, sixth.data) == (fourth.name, fourth.data)
    assert sixth.change_note == "Hersteld vanaf versie 4"

    history = backend.bible.history(mila.id)
    assert [version.version_no for version in history] == [6, 5, 4, 3, 2, 1]
    assert [version.name for version in history] == ["Milla", "Mila", "Milla", "Mila", "Milla", "Mila"]
    assert history[-1].created_by == "Anna" and history[-1].data == {"clothing": "rode sjaal"}

    for bad in (0, -1, 7, 10**6):
        with leaves_no_trace(backend, project.id), pytest.raises(NotFoundError):
            backend.bible.restore(mila.id, bad)


def test_restore_on_archived_entity_and_scene_adds_a_version_but_keeps_them_archived(
    backend: Backend, project: Project, cast: dict[str, int]
) -> None:
    backend.bible.update_entity(cast["lamp"], "Sterrenlamp", {"size": "klein"})
    keep = backend.scenes.create(project.id, "Blijft")
    scene = backend.scenes.create(project.id, "Titel", "eerste", "", [cast["lamp"]])
    backend.scenes.update(scene.id, "Titel", "tweede", "", [])
    backend.bible.set_archived(cast["lamp"], True)
    backend.scenes.set_archived(scene.id, True)

    lamp, _ = one_event(backend, project.id, lambda: backend.bible.restore(cast["lamp"], 1))
    assert (lamp.version_no, lamp.data, lamp.is_archived) == (3, {}, True)

    restored, event = one_event(backend, project.id, lambda: backend.scenes.restore(scene.id, 1))
    assert (restored.version_no, restored.story_text, restored.entity_ids) == (3, "eerste", (cast["lamp"],))
    assert (restored.is_archived, restored.position) == (True, 0)  # herstellen van inhoud zet hem niet terug in het boek
    assert event.details == {"title": "Titel", "from_version": 1, "version_no": 3}

    assert [item.id for item in backend.scenes.list(project.id)] == [keep.id]
    assert backend.scenes.featuring(cast["lamp"]) == []  # gearchiveerde scène telt niet mee
    assert_book_order(backend, project.id)


def test_scene_restore_brings_back_links_to_entities_archived_since(
    backend: Backend, project: Project, cast: dict[str, int]
) -> None:
    """Koppelingen horen bij de versie: ook een later gearchiveerd onderdeel komt bij herstellen terug."""
    scene = backend.scenes.create(project.id, "Titel", "v1", "", [cast["mila"], cast["lamp"]])
    backend.scenes.update(scene.id, "Titel", "v2", "", [cast["mila"]])
    backend.bible.set_archived(cast["lamp"], True)
    backend.bible.update_entity(cast["lamp"], "Maanlamp", {"size": "groot"})  # het onderdeel zelf verandert ook nog

    restored = backend.scenes.restore(scene.id, 1)

    assert restored.version_no == 3 and restored.entity_ids == tuple(sorted([cast["mila"], cast["lamp"]]))
    assert [version.entity_ids for version in backend.scenes.history(scene.id)] == [
        tuple(sorted([cast["mila"], cast["lamp"]])),
        (cast["mila"],),
        tuple(sorted([cast["mila"], cast["lamp"]])),
    ]
    assert [item.id for item in backend.scenes.featuring(cast["lamp"])] == [scene.id]
    assert backend.check_integrity() == []


def test_restore_copies_a_version_with_fields_the_taxonomy_no_longer_knows(
    backend: Backend, project: Project
) -> None:
    """Oude data nabootsen: een versie met een veld dat inmiddels uit taxonomy.py is verdwenen.

    Herstellen is een letterlijke kopie en mag daar niet over struikelen; daarna moet het onderdeel
    met de huidige velden gewoon weer op te slaan zijn.
    """
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"hair": "bruin"})
    with backend.db.write() as conn:  # versie 2 "van vroeger", buiten de service om
        conn.execute(
            "INSERT INTO bible_entity_versions (entity_id, version_no, name, data, created_at)"
            " VALUES (?, 2, 'Mila', '{\"hair\":\"bruin\",\"shoe_size\":\"28\"}', '2020-01-01T00:00:00.000Z')",
            (mila.id,),
        )
    backend.bible.update_entity(mila.id, "Mila", {"hair": "blond"})

    restored = backend.bible.restore(mila.id, 2)
    assert (restored.version_no, restored.data) == (4, {"hair": "bruin", "shoe_size": "28"})

    with leaves_no_trace(backend, project.id), pytest.raises(ValidationError, match="Onbekende velden"):
        backend.bible.update_entity(mila.id, "Mila", restored.data)  # het oude veld terugsturen kan niet meer
    current = backend.bible.update_entity(mila.id, "Mila", {"hair": "bruin"})
    assert (current.version_no, current.data) == (5, {"hair": "bruin"})
    assert backend.bible.get_version(mila.id, 2).data == {"hair": "bruin", "shoe_size": "28"}


# ----------------------------------------------------------------------------
# Enkelvoudige onderdelen (personalisatie, verhaal, stijl)
# ----------------------------------------------------------------------------


@pytest.mark.parametrize("kind", SINGLETON_KINDS)
def test_singleton_rules_hold_for_every_singleton_kind(backend: Backend, project: Project, kind: str) -> None:
    other = backend.projects.create("Ander boek")
    field = "wishes" if kind == "personalization" else "notes"

    with leaves_no_trace(backend, project.id), pytest.raises(ValidationError):
        backend.bible.create_entity(project.id, kind, "Tweede")
    assert backend.bible.get_singleton(project.id, kind) is None

    first, event = one_event(backend, project.id, lambda: backend.bible.save_singleton(project.id, kind, {field: "a"}))
    assert event.action == "entity.created" and event.details == {"kind": kind, "name": first.name}

    with leaves_no_trace(backend, project.id):
        assert backend.bible.save_singleton(project.id, kind, {field: " a "}) == first
        with pytest.raises(ValidationError):
            backend.bible.set_archived(first.id, True)
        with pytest.raises(ValidationError):
            backend.bible.create_entity(project.id, kind, "Tweede")

    backend.bible.save_singleton(other.id, kind, {field: "ander boek"})
    second = backend.bible.save_singleton(project.id, kind, {field: "b"})
    assert (second.id, second.version_no, second.name) == (first.id, 2, first.name)
    assert backend.bible.get_singleton(project.id, kind) == second
    assert [entity.id for entity in backend.bible.list_entities(project.id, kind, include_archived=True)] == [first.id]
    assert backend.bible.get_singleton(other.id, kind).version_no == 1
    with backend.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM bible_entities WHERE kind = ?", (kind,)).fetchone()[0] == 2


@pytest.mark.xfail(
    strict=True,
    reason="BUG: update_entity kan een enkelvoudig onderdeel hernoemen; save_singleton zet de naam daarna stil terug met een extra versie",
)
def test_singleton_cannot_be_renamed_through_update_entity(backend: Backend, project: Project) -> None:
    """``save_singleton`` legt de naam vast op het label van de soort; ``update_entity`` hoort dat niet te doorbreken."""
    style = backend.bible.save_singleton(project.id, "style", {"medium": "aquarel"})

    try:
        backend.bible.update_entity(style.id, "Mijn eigen stijl", {"medium": "aquarel"})
    except ValidationError:
        pass  # weigeren is een goede oplossing; de naam stil vasthouden ook

    assert backend.bible.get_singleton(project.id, "style").name == "Illustratiestijl"
    # ... en dezelfde gegevens nog eens opslaan is dan ook echt "geen wijziging".
    assert backend.bible.save_singleton(project.id, "style", {"medium": "aquarel"}).version_no == 1


@pytest.mark.xfail(
    strict=True,
    reason="BUG: get_singleton accepteert een niet-enkelvoudige soort en geeft dan een willekeurig (ook gearchiveerd) personage terug",
)
def test_get_singleton_refuses_kinds_that_are_not_singletons(
    backend: Backend, project: Project, cast: dict[str, int]
) -> None:
    backend.bible.set_archived(cast["mila"], True)
    with pytest.raises(ValidationError):  # net als save_singleton(project, "character", ...)
        backend.bible.get_singleton(project.id, "character")


def test_backends_on_the_same_directory_share_one_singleton_and_one_numbering(
    backend: Backend, project: Project, data_dir: Path, cast: dict[str, int]
) -> None:
    """Meerdere Backend-objecten (Lab + latere webshop) schrijven tegelijk naar dezelfde datamap."""
    workers, rounds = 4, 8
    errors: list[BaseException] = []
    barrier = threading.Barrier(workers)
    # Elke draad zijn eigen Backend op dezelfde map. Aanmaken gebeurt hier, na elkaar: het gelijktijdig
    # *opstarten* is het terrein van db.py en niet het onderwerp van deze test.
    backends = [Backend(data_dir) for _ in range(workers)]

    def work(worker: int) -> None:
        try:
            own = backends[worker]
            barrier.wait(timeout=10)
            for round_no in range(rounds):
                own.bible.save_singleton(project.id, "story", {"notes": f"{worker}-{round_no}"})
                own.bible.update_entity(cast["mila"], "Mila", {"notes": f"{worker}-{round_no}"})
                own.scenes.create(project.id, f"Scène {worker}-{round_no}", entity_ids=[cast["mila"]])
        except BaseException as error:  # noqa: BLE001 - doorgeven aan de hoofddraad
            errors.append(error)

    threads = [threading.Thread(target=work, args=(worker,)) for worker in range(workers)]
    before = event_count(backend)
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert errors == []

    total = workers * rounds  # alle waarden zijn verschillend, dus elke opslag is een echte wijziging
    story = backend.bible.get_singleton(project.id, "story")
    assert [version.version_no for version in backend.bible.history(story.id)] == list(range(total, 0, -1))
    assert sorted(version.data["notes"] for version in backend.bible.history(story.id)) == sorted(
        f"{worker}-{round_no}" for worker in range(workers) for round_no in range(rounds)
    )
    assert [version.version_no for version in backend.bible.history(cast["mila"])] == list(range(total + 1, 0, -1))
    assert len(backend.scenes.list(project.id)) == total
    assert event_count(backend) == before + 3 * total
    assert_book_order(backend, project.id)
    assert_version_invariants(backend, [project.id])
    assert backend.check_integrity() == []


# ----------------------------------------------------------------------------
# Volgorde van scènes
# ----------------------------------------------------------------------------


def test_positions_stay_dense_per_project_when_projects_are_interleaved(backend: Backend, project: Project) -> None:
    other = backend.projects.create("Ander boek")
    a1 = backend.scenes.create(project.id, "A1")
    b1 = backend.scenes.create(other.id, "B1")
    a2 = backend.scenes.create(project.id, "A2")
    b2 = backend.scenes.create(other.id, "B2")
    a3 = backend.scenes.create(project.id, "A3")
    assert [(a1.position, a2.position, a3.position), (b1.position, b2.position)] == [(1, 2, 3), (1, 2)]

    backend.scenes.set_archived(a1.id, True)
    backend.scenes.move(b2.id, -1)
    a4 = backend.scenes.create(project.id, "A4")  # na het archiveren: plek 3, niet 4
    backend.scenes.set_archived(b2.id, True)
    backend.scenes.set_archived(a1.id, False)  # komt achteraan terug
    b3 = backend.scenes.create(other.id, "B3")
    backend.scenes.move(a1.id, -10**12)
    backend.scenes.set_archived(a3.id, True)
    backend.scenes.set_archived(a3.id, True)  # dubbel archiveren
    backend.scenes.reorder(other.id, [b3.id, b1.id])
    backend.scenes.set_archived(b2.id, False)

    assert [(scene.position, scene.title) for scene in backend.scenes.list(project.id)] == [
        (1, "A1"),
        (2, "A2"),
        (3, "A4"),
    ]
    assert [(scene.position, scene.title) for scene in backend.scenes.list(other.id)] == [
        (1, "B3"),
        (2, "B1"),
        (3, "B2"),
    ]
    assert [scene.title for scene in backend.scenes.list(project.id, include_archived=True)] == ["A1", "A2", "A4", "A3"]
    assert a4.position == 3 and backend.scenes.get(a3.id).position == 0
    for project_id in (project.id, other.id):
        assert_book_order(backend, project_id)
    # Schuiven en archiveren maakt nergens een inhoudsversie.
    assert all(scene.version_no == 1 for scene in backend.scenes.list(project.id, include_archived=True))


def test_move_clamps_and_logs_the_real_displacement(backend: Backend, project: Project) -> None:
    a, b, c, d = (backend.scenes.create(project.id, title) for title in "ABCD")

    moved, event = one_event(backend, project.id, lambda: backend.scenes.move(a.id, 10**18, actor="Anna"))
    assert moved.position == 4
    assert (event.action, event.subject_type, event.subject_id) == ("scene.reordered", "scene", a.id)
    assert event.details == {"title": "A", "from": 1, "to": 4} and event.actor == "Anna"

    moved, event = one_event(backend, project.id, lambda: backend.scenes.move(d.id, -1))
    assert moved.position == 2 and event.details == {"title": "D", "from": 3, "to": 2}
    assert [scene.title for scene in backend.scenes.list(project.id)] == ["B", "D", "C", "A"]

    with leaves_no_trace(backend, project.id):
        assert backend.scenes.move(c.id, 0).position == 3
        assert backend.scenes.move(b.id, -1).position == 1  # kan niet verder naar voren
        assert backend.scenes.move(a.id, 3).position == 4  # kan niet verder naar achteren

    backend.scenes.set_archived(c.id, True)
    with leaves_no_trace(backend, project.id):
        for offset in (-1, 0, 1):
            with pytest.raises(ValidationError):
                backend.scenes.move(c.id, offset)
        with pytest.raises(NotFoundError):
            backend.scenes.move(987654, 1)
    assert_book_order(backend, project.id)


def test_reorder_accepts_only_exactly_the_active_scenes_of_this_project(backend: Backend, project: Project) -> None:
    other = backend.projects.create("Ander boek")
    foreign = backend.scenes.create(other.id, "Vreemd")
    a, b, c, gone = (backend.scenes.create(project.id, title) for title in "ABCX")
    backend.scenes.set_archived(gone.id, True)

    wrong_orders = [
        [],
        [a.id, b.id],
        [a.id, b.id, b.id],
        [a.id, a.id, b.id, c.id],
        [a.id, b.id, c.id, gone.id],  # gearchiveerde scène erbij
        [a.id, b.id, gone.id],  # gearchiveerde in plaats van actieve
        [a.id, b.id, foreign.id],  # scène van een ander project
        [a.id, b.id, c.id, foreign.id],
        [a.id, b.id, 424242],
        [a.id, b.id, -c.id],
        [a.id, b.id, 0],
    ]
    for wrong in wrong_orders:
        with leaves_no_trace(backend, project.id), pytest.raises(ValidationError):
            backend.scenes.reorder(project.id, wrong)
    with leaves_no_trace(backend, project.id), pytest.raises(ValidationError):
        backend.scenes.reorder(other.id, [a.id, b.id, c.id])  # de juiste scènes, het verkeerde project
    with pytest.raises(NotFoundError):
        backend.scenes.reorder(987654, [])
    assert [scene.title for scene in backend.scenes.list(project.id)] == ["A", "B", "C"]

    result, event = one_event(backend, project.id, lambda: backend.scenes.reorder(project.id, iter([c.id, a.id, b.id])))
    assert [(scene.position, scene.title) for scene in result] == [(1, "C"), (2, "A"), (3, "B")]
    assert (event.action, event.subject_type, event.subject_id) == ("scene.reordered", "project", project.id)
    assert event.details == {"order": [c.id, a.id, b.id]}
    assert [scene.position for scene in backend.scenes.list(other.id)] == [1]

    empty = backend.projects.create("Leeg boek")
    with leaves_no_trace(backend, empty.id):
        assert backend.scenes.reorder(empty.id, []) == []
    for project_id in (project.id, other.id, empty.id):
        assert_book_order(backend, project_id)


# ----------------------------------------------------------------------------
# Koppelingen tussen scènes en de Story Bible
# ----------------------------------------------------------------------------


def test_links_belong_to_the_version_and_survive_everything_that_happens_later(
    backend: Backend, project: Project, cast: dict[str, int]
) -> None:
    mila, room, lamp = cast["mila"], cast["room"], cast["lamp"]
    scene = backend.scenes.create(project.id, "Titel", "v1", "", [lamp, mila, lamp, str(mila)])
    assert scene.entity_ids == tuple(sorted([mila, lamp]))  # zonder dubbelen, oplopend
    with backend.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM scene_version_entities").fetchone()[0] == 2

    backend.scenes.update(scene.id, "Titel", "v1", "", [room])  # alleen de koppelingen wijzigen = nieuwe versie
    backend.scenes.update(scene.id, "Titel", "v3", "", [])
    frozen = backend.scenes.history(scene.id)
    assert [version.entity_ids for version in frozen] == [(), (room,), tuple(sorted([mila, lamp]))]

    # Daarna gebeurt er van alles met de onderdelen en met de scène zelf.
    backend.bible.update_entity(mila, "Mila de Grote", {"hair": "rood"})
    backend.bible.set_archived(lamp, True)
    backend.bible.restore(mila, 1)
    backend.scenes.set_archived(scene.id, True)
    backend.scenes.set_archived(scene.id, False)
    backend.scenes.create(project.id, "Nog een", entity_ids=[room])
    backend.scenes.move(scene.id, 1)
    backend.snapshots.create(project.id, "tussenstand")
    image = backend.images.import_generated(project.id, png_bytes("green"), "beeld.png", scene_id=scene.id)

    assert backend.scenes.history(scene.id) == frozen
    assert backend.scenes.get_version(scene.id, 1).entity_ids == tuple(sorted([mila, lamp]))
    assert image.scene_version_id == frozen[0].id  # herkomst wijst naar de versie van dat moment

    backend.scenes.update(scene.id, "Titel", "v4", "", [mila])
    assert backend.scenes.history(scene.id)[1:] == frozen
    assert backend.images.get(image.id).scene_version_id == frozen[0].id
    assert [item.id for item in backend.scenes.featuring(mila)] == [scene.id]
    assert backend.scenes.featuring(lamp) == []


def test_bad_links_are_refused_on_update_too_and_leave_no_version(
    backend: Backend, project: Project, cast: dict[str, int]
) -> None:
    other = backend.projects.create("Ander boek")
    stranger = backend.bible.create_entity(other.id, "character", "Vreemde")
    singletons = [
        backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila"}),
        backend.bible.save_singleton(project.id, "story", {"book_title": "De ster"}),
        backend.bible.save_singleton(project.id, "style", {"medium": "aquarel"}),
    ]
    scene = backend.scenes.create(project.id, "Titel", "tekst", "", [cast["mila"]])

    bad_links = [[stranger.id], [424242], [0], [-cast["mila"]], *[[item.id] for item in singletons]]
    for bad in bad_links:
        with leaves_no_trace(backend, project.id):
            with pytest.raises(ValidationError):
                backend.scenes.update(scene.id, "Nieuwe titel", "nieuwe tekst", "", [cast["mila"], *bad])
            with pytest.raises(ValidationError):
                backend.scenes.create(project.id, "Nieuw", entity_ids=bad)
    with leaves_no_trace(backend, other.id), pytest.raises(ValidationError):
        backend.scenes.create(other.id, "Nieuw", entity_ids=[cast["mila"]])

    assert backend.scenes.get(scene.id) == scene
    assert [item.id for item in backend.scenes.list(project.id)] == [scene.id]
    assert backend.scenes.list(other.id) == []
    with backend.db.read() as conn:  # ook geen losse versie- of koppelrijen achtergebleven
        assert conn.execute("SELECT COUNT(*) FROM scene_versions").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM scene_version_entities").fetchone()[0] == 1


@pytest.mark.xfail(
    strict=True,
    reason="BUG: _check_links controleert is_archived niet; een gearchiveerd onderdeel kan nieuw aan een scène worden gekoppeld",
)
@pytest.mark.parametrize("via", ["create", "update"])
def test_new_link_to_an_archived_entity_is_refused(
    backend: Backend, project: Project, cast: dict[str, int], via: str
) -> None:
    """Het commentaar in ``SceneService.update`` zegt dat alleen *bestaande* koppelingen naar een inmiddels
    gearchiveerd onderdeel mogen blijven staan. Een nieuwe koppeling hoort dus geweigerd te worden."""
    scene = backend.scenes.create(project.id, "Titel", entity_ids=[cast["mila"]])
    backend.bible.set_archived(cast["lamp"], True)

    with pytest.raises(ValidationError):
        if via == "create":
            backend.scenes.create(project.id, "Nieuw", entity_ids=[cast["lamp"]])
        else:
            backend.scenes.update(scene.id, "Titel", "", "", [cast["mila"], cast["lamp"]])


# ----------------------------------------------------------------------------
# Logboek
# ----------------------------------------------------------------------------


def test_every_successful_write_logs_exactly_one_sensible_event(backend: Backend, project: Project) -> None:
    bible, scenes, pid = backend.bible, backend.scenes, project.id

    mila, event = one_event(backend, pid, lambda: bible.create_entity(pid, "character", " Mila ", actor=" Anna "))
    assert (event.action, event.subject_type, event.subject_id, event.actor) == ("entity.created", "entity", mila.id, "Anna")
    assert event.details == {"kind": "character", "name": "Mila"} and event.project_id == pid

    _, event = one_event(backend, pid, lambda: bible.update_entity(mila.id, "Milla", {"hair": "bruin"}, actor="Anna"))
    assert (event.action, event.subject_id) == ("entity.version_added", mila.id)
    assert event.details == {"kind": "character", "name": "Milla", "version_no": 2}

    _, event = one_event(backend, pid, lambda: bible.restore(mila.id, 1))
    assert event.action == "entity.restored"
    assert event.details == {"kind": "character", "name": "Mila", "from_version": 1, "version_no": 3}

    _, event = one_event(backend, pid, lambda: bible.set_archived(mila.id, True, actor="Bram"))
    assert (event.action, event.subject_id, event.actor) == ("entity.archived", mila.id, "Bram")
    assert event.details == {"kind": "character", "name": "Mila"}
    _, event = one_event(backend, pid, lambda: bible.set_archived(mila.id, False))
    assert event.action == "entity.unarchived"

    style, event = one_event(backend, pid, lambda: bible.save_singleton(pid, "style", {"medium": "aquarel"}))
    assert (event.action, event.subject_id) == ("entity.created", style.id)
    assert event.details == {"kind": "style", "name": "Illustratiestijl"}
    _, event = one_event(backend, pid, lambda: bible.save_singleton(pid, "style", {"medium": "potlood"}))
    assert event.action == "entity.version_added"
    assert event.details == {"kind": "style", "name": "Illustratiestijl", "version_no": 2}

    created = []
    for position, title in enumerate(("A", "B", "C"), start=1):
        scene, event = one_event(backend, pid, lambda title=title: scenes.create(pid, title, entity_ids=[mila.id]))
        assert (event.action, event.subject_type, event.subject_id) == ("scene.created", "scene", scene.id)
        assert event.details == {"title": title, "position": position}
        created.append(scene)
    a, b, c = created

    _, event = one_event(backend, pid, lambda: scenes.update(a.id, "A2", "tekst", "", [], actor="Anna"))
    assert (event.action, event.subject_id, event.actor) == ("scene.version_added", a.id, "Anna")
    assert event.details == {"title": "A2", "version_no": 2}

    _, event = one_event(backend, pid, lambda: scenes.restore(a.id, 1))
    assert event.action == "scene.restored" and event.details == {"title": "A", "from_version": 1, "version_no": 3}

    _, event = one_event(backend, pid, lambda: scenes.set_archived(b.id, True))
    assert (event.action, event.subject_id, event.details) == ("scene.archived", b.id, {"title": "B"})
    _, event = one_event(backend, pid, lambda: scenes.set_archived(b.id, False))
    assert (event.action, event.subject_id, event.details) == ("scene.unarchived", b.id, {"title": "B"})

    # Het hele logboek, oudste eerst: geen dubbele of ontbrekende regels en alles bij dit project.
    events = backend.projects.events(pid, limit=1000)
    assert [item.action for item in reversed(events)] == [
        "project.created",
        "entity.created",
        "entity.version_added",
        "entity.restored",
        "entity.archived",
        "entity.unarchived",
        "entity.created",
        "entity.version_added",
        "scene.created",
        "scene.created",
        "scene.created",
        "scene.version_added",
        "scene.restored",
        "scene.archived",
        "scene.unarchived",
    ]
    assert [item.id for item in events] == sorted((item.id for item in events), reverse=True)
    assert event_count(backend) == len(events)
    assert [scene.title for scene in scenes.list(pid)] == ["A", "C", "B"] and c.position == 3


def test_failed_calls_change_nothing_and_log_nothing(backend: Backend, project: Project) -> None:
    other = backend.projects.create("Ander boek")
    stranger = backend.bible.create_entity(other.id, "character", "Vreemde")
    foreign_scene = backend.scenes.create(other.id, "Vreemd")
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"hair": "bruin"})
    style = backend.bible.save_singleton(project.id, "style", {"medium": "aquarel"})
    a = backend.scenes.create(project.id, "A", "tekst", "", [mila.id])
    gone = backend.scenes.create(project.id, "Weg")
    backend.scenes.set_archived(gone.id, True)
    bible, scenes, pid = backend.bible, backend.scenes, project.id

    failing: list[tuple[type[Exception], Callable[[], object]]] = [
        (ValidationError, lambda: bible.create_entity(pid, "character", " \n ")),
        (ValidationError, lambda: bible.create_entity(pid, "character", None)),
        (ValidationError, lambda: bible.create_entity(pid, "character", "x" * 201)),
        (ValidationError, lambda: bible.create_entity(pid, "character", "Mila", {"shoe_size": "28"})),
        (ValidationError, lambda: bible.create_entity(pid, "character", "Mila", {"role": "hoofdpersoon"})),
        (ValidationError, lambda: bible.create_entity(pid, "location", "Kamer", {"setting": "Binnen/Buiten"})),
        (ValidationError, lambda: bible.create_entity(pid, "Character", "Mila")),
        (ValidationError, lambda: bible.create_entity(pid, "style", "Tweede stijl")),
        (NotFoundError, lambda: bible.create_entity(987654, "character", "Mila")),
        (ValidationError, lambda: bible.update_entity(mila.id, "", {"hair": "blond"})),
        (ValidationError, lambda: bible.update_entity(mila.id, "Mila", {"hair": "blond", "medium": "aquarel"})),
        (ValidationError, lambda: bible.update_entity(mila.id, "Mila", {"role": "Astronaut"})),
        (ValidationError, lambda: bible.update_entity(style.id, "Illustratiestijl", {"hair": "blond"})),
        (NotFoundError, lambda: bible.update_entity(987654, "Mila", {})),
        (ValidationError, lambda: bible.save_singleton(pid, "character", {"hair": "blond"})),
        (ValidationError, lambda: bible.save_singleton(pid, "ruimteschip", {})),
        (ValidationError, lambda: bible.save_singleton(pid, "personalization", {"child_age": "zes"})),
        (ValidationError, lambda: bible.save_singleton(pid, "personalization", {"child_age": "6,5"})),
        (ValidationError, lambda: bible.save_singleton(pid, "personalization", {"child_age": [6]})),
        (ValidationError, lambda: bible.save_singleton(pid, "personalization", {"child_pronouns": "zij"})),
        (NotFoundError, lambda: bible.save_singleton(987654, "style", {"medium": "potlood"})),
        (NotFoundError, lambda: bible.restore(mila.id, 0)),
        (NotFoundError, lambda: bible.restore(mila.id, 2)),
        (NotFoundError, lambda: bible.restore(987654, 1)),
        (ValidationError, lambda: bible.set_archived(style.id, True)),
        (NotFoundError, lambda: bible.set_archived(987654, True)),
        (ValidationError, lambda: scenes.create(pid, "\t")),
        (ValidationError, lambda: scenes.create(pid, "x" * 201)),
        (ValidationError, lambda: scenes.create(pid, "Titel", entity_ids=[stranger.id])),
        (ValidationError, lambda: scenes.create(pid, "Titel", entity_ids=[mila.id, style.id])),
        (NotFoundError, lambda: scenes.create(987654, "Titel")),
        (ValidationError, lambda: scenes.update(a.id, " ", "andere tekst", "", [mila.id])),
        (ValidationError, lambda: scenes.update(a.id, "A", "andere tekst", "", [mila.id, stranger.id])),
        (NotFoundError, lambda: scenes.update(987654, "A", "", "", [])),
        (NotFoundError, lambda: scenes.restore(a.id, 2)),
        (NotFoundError, lambda: scenes.restore(987654, 1)),
        (ValidationError, lambda: scenes.move(gone.id, -1)),
        (NotFoundError, lambda: scenes.move(987654, 1)),
        (ValidationError, lambda: scenes.reorder(pid, [a.id, gone.id])),
        (ValidationError, lambda: scenes.reorder(pid, [foreign_scene.id])),
        (NotFoundError, lambda: scenes.set_archived(987654, True)),
    ]
    project_ids = [pid, other.id]
    state, histories = world_state(backend, project_ids), all_histories(backend, project_ids)

    for index, (expected, call) in enumerate(failing):
        with leaves_no_trace(backend, pid), leaves_no_trace(backend, other.id):
            with pytest.raises(expected):
                call()
                pytest.fail(f"aanroep {index} had moeten mislukken")

    assert world_state(backend, project_ids) == state
    assert all_histories(backend, project_ids) == histories
    with backend.db.read() as conn:  # ook buiten het zicht van de API is er niets bijgekomen
        assert conn.execute("SELECT COUNT(*) FROM bible_entities").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM bible_entity_versions").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM scenes").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM scene_versions").fetchone()[0] == 3
    assert backend.check_integrity() == []
    # Na al die mislukte pogingen gaat het nummeren gewoon verder waar het was.
    assert bible.update_entity(mila.id, "Mila", {"hair": "blond"}).version_no == 2
    assert scenes.create(pid, "B").position == 2


# ----------------------------------------------------------------------------
# Alles door elkaar: willekeurige reeksen bewerkingen tegen een eenvoudig model
# ----------------------------------------------------------------------------

NAMES = ["Mila", "mila", "Mila  de Grote", "Beer", "Zoë", "Sterrenlamp"]
NOTE_DATA = [{}, {"notes": "a"}, {"notes": " a "}, {"notes": "b"}, {"notes": "a\nb"}, {"notes": None}]
AGE_DATA = [{}, {"child_age": 6}, {"child_age": "6"}, {"child_age": 6.0}, {"child_age": 7}, {"child_first_name": "Mila"}]
TITLES = ["Wakker worden", " Wakker  worden ", "De tuin", "Naar bed"]
TEXTS = ["", "Mila gaapt.", "Mila gaapt.\r\n", "Het is donker.\nDe lamp brandt."]
OPERATIONS = [
    "create_entity",
    "update_entity",
    "update_entity",
    "save_singleton",
    "restore_entity",
    "archive_entity",
    "create_scene",
    "create_scene",
    "update_scene",
    "update_scene",
    "restore_scene",
    "move_scene",
    "move_scene",
    "reorder_scenes",
    "archive_scene",
    "archive_scene",
    "snapshot",
]


def _data_choices(kind: str) -> list[dict]:
    return AGE_DATA if kind == "personalization" else NOTE_DATA


@pytest.mark.parametrize("seed", [20261214, 7, 424242])
def test_random_operation_sequences_keep_every_invariant(backend: Backend, seed: int) -> None:
    """Na élke stap van een willekeurige (maar vaste) reeks bewerkingen over twee projecten gelden alle regels:

    - bestaande versies zijn niet veranderd; er komt hooguit één versie tegelijk bij (bovenaan);
    - versienummers lopen door en de huidige versie is de hoogste;
    - de boekvolgorde is precies die van een eenvoudig model, genummerd 1..n; gearchiveerd = 0;
    - toestand gewijzigd <=> precies één logregel; mislukt of niets gewijzigd <=> geen logregel;
    - het andere project merkt er niets van.
    """
    rng = random.Random(seed)
    project_ids = [backend.projects.create("Boek A").id, backend.projects.create("Boek B").id]
    order: dict[int, list[int]] = {project_id: [] for project_id in project_ids}  # het model: verwachte boekvolgorde
    tally = {"changed": 0, "unchanged": 0, "failed": 0}

    def some_links(cast_ids: list[int], foreign_ids: list[int]) -> list[int]:
        pool = list(cast_ids)
        if foreign_ids and rng.random() < 0.08:
            pool.append(rng.choice(foreign_ids))  # onderdeel van het andere project: moet geweigerd worden
        if rng.random() < 0.04:
            pool.append(999_999)
        picked = rng.sample(pool, rng.randint(0, min(3, len(pool))))
        return picked + picked[:1]  # met opzet een dubbele

    def run(operation: str, pid: int, other: int) -> None:
        entities = backend.bible.list_entities(pid, include_archived=True)
        scenes = backend.scenes.list(pid, include_archived=True)
        cast_ids = [entity.id for entity in entities if entity.kind in CAST_KINDS]
        foreign_ids = [entity.id for entity in backend.bible.list_entities(other, include_archived=True)]

        if operation == "create_entity":
            kind = rng.choice([*CAST_KINDS, "style"])  # 'style' moet geweigerd worden
            backend.bible.create_entity(pid, kind, rng.choice(NAMES), rng.choice(_data_choices(kind)))
        elif operation == "update_entity" and entities:
            entity = rng.choice(entities)
            name = rng.choice([*NAMES, entity.name])
            data = rng.choice([*_data_choices(entity.kind), entity.data])
            if entity.kind in SINGLETON_KINDS:  # enkelvoudige onderdelen via hun eigen ingang (naam ligt vast)
                name = entity.name
                saved = backend.bible.save_singleton(pid, entity.kind, data)
            else:
                saved = backend.bible.update_entity(entity.id, name, data)
            if name == entity.name and data == entity.data:
                assert saved == entity  # letterlijk hetzelfde teruggestuurd: er mag niets gebeurd zijn
            else:
                assert saved.version_no in (entity.version_no, entity.version_no + 1)
        elif operation == "save_singleton":
            kind = rng.choice([*SINGLETON_KINDS, "character"])  # 'character' moet geweigerd worden
            backend.bible.save_singleton(pid, kind, rng.choice(_data_choices(kind)))
        elif operation == "restore_entity" and entities:
            entity = rng.choice(entities)
            backend.bible.restore(entity.id, rng.randint(0, entity.version_no + 1))
        elif operation == "archive_entity" and entities:
            backend.bible.set_archived(rng.choice(entities).id, rng.random() < 0.6)
        elif operation == "create_scene":
            scene = backend.scenes.create(
                pid, rng.choice(TITLES), rng.choice(TEXTS), rng.choice(TEXTS), some_links(cast_ids, foreign_ids)
            )
            assert scene.position == len(order[pid]) + 1
            order[pid].append(scene.id)
        elif operation == "update_scene" and scenes:
            scene = rng.choice(scenes)
            title = rng.choice([*TITLES, scene.title])
            text = rng.choice([*TEXTS, scene.story_text])
            links = rng.choice([list(scene.entity_ids), some_links(cast_ids, foreign_ids)])
            saved = backend.scenes.update(scene.id, title, text, scene.illustration_brief, links)
            assert saved.entity_ids == tuple(sorted(set(links)))
            if (title, text, saved.entity_ids) == (scene.title, scene.story_text, scene.entity_ids):
                assert saved == scene  # letterlijk hetzelfde teruggestuurd: er mag niets gebeurd zijn
        elif operation == "restore_scene" and scenes:
            scene = rng.choice(scenes)
            backend.scenes.restore(scene.id, rng.randint(0, scene.version_no + 1))
        elif operation == "move_scene" and scenes:
            scene = rng.choice(scenes)
            offset = rng.choice([-50, -2, -1, 0, 1, 2, 50])
            moved = backend.scenes.move(scene.id, offset)
            assert not scene.is_archived  # een gearchiveerde scène had geweigerd moeten worden
            old_index = order[pid].index(scene.id)
            new_index = max(0, min(len(order[pid]) - 1, old_index + offset))
            order[pid].insert(new_index, order[pid].pop(old_index))
            assert moved.position == new_index + 1
        elif operation == "reorder_scenes":
            new_order = list(order[pid])
            rng.shuffle(new_order)
            archived_ids = [scene.id for scene in scenes if scene.is_archived]
            foreign_scene_ids = [scene.id for scene in backend.scenes.list(other, include_archived=True)]
            mutation = rng.choice(["none", "none", "none", "duplicate", "missing", "archived", "foreign"])
            if mutation == "duplicate" and new_order:
                new_order.append(new_order[0])
            elif mutation == "missing" and new_order:
                new_order.pop()
            elif mutation == "archived" and archived_ids:
                new_order.append(rng.choice(archived_ids))
            elif mutation == "foreign" and foreign_scene_ids:
                new_order.append(rng.choice(foreign_scene_ids))
            result = backend.scenes.reorder(pid, new_order)
            assert sorted(new_order) == sorted(order[pid])  # anders had dit geweigerd moeten worden
            assert [scene.id for scene in result] == new_order
            order[pid] = new_order
        elif operation == "archive_scene" and scenes:
            scene = rng.choice(scenes)
            archive = rng.random() < 0.5
            backend.scenes.set_archived(scene.id, archive)
            if archive and scene.id in order[pid]:
                order[pid].remove(scene.id)
            elif not archive and scene.id not in order[pid]:
                order[pid].append(scene.id)  # terughalen = achteraan
        elif operation == "snapshot":
            backend.snapshots.create(pid, "tussenstand")

    def stamps() -> dict[int, str]:
        return {project_id: backend.projects.get(project_id).updated_at for project_id in project_ids}

    # De toestand ná stap n is de toestand vóór stap n+1.
    state_after, histories_after = world_state(backend, project_ids), all_histories(backend, project_ids)
    events_after, stamps_after = event_count(backend), stamps()

    for _step in range(150):
        pid = rng.choice(project_ids)
        other = next(project_id for project_id in project_ids if project_id != pid)
        operation = rng.choice(OPERATIONS)

        state_before, histories_before = state_after, histories_after
        events_before, stamps_before = events_after, stamps_after
        order_before = {project_id: list(ids) for project_id, ids in order.items()}

        failed = False
        try:
            run(operation, pid, other)
        except (ValidationError, NotFoundError):
            failed = True
            order = order_before  # het model verandert alleen als de aanroep slaagt

        state_after, histories_after = world_state(backend, project_ids), all_histories(backend, project_ids)
        events_after, stamps_after = event_count(backend), stamps()
        new_events = events_after - events_before
        changed = state_after != state_before
        context = f"seed {seed}, stap {_step}: {operation} op project {pid}"

        # Logboek en 'laatst gewijzigd'.
        if failed:
            assert not changed and new_events == 0, context
        assert new_events == (1 if changed else 0), context
        assert state_after[other] == state_before[other] and stamps_after[other] == stamps_before[other], context
        if changed:
            assert backend.projects.events(pid, limit=1)[0].project_id == pid, context
            assert stamps_after[pid] >= stamps_before[pid], context
        else:
            assert stamps_after == stamps_before, context
        tally["failed" if failed else "changed" if changed else "unchanged"] += 1

        # Geschiedenis: alleen-toevoegen, hooguit één versie erbij, niets verdwenen.
        added = 0
        for key, old in histories_before.items():
            new = histories_after[key]
            assert new[len(new) - len(old) :] == old, context
            added += len(new) - len(old)
        added += sum(len(history) for key, history in histories_after.items() if key not in histories_before)
        assert added <= 1, context
        # Doorlopende nummering en "huidige = hoogste", rechtstreeks uit wat we al gelezen hebben.
        for history in histories_after.values():
            assert [version.version_no for version in history] == list(range(len(history), 0, -1)), context
        for project_id in project_ids:
            entity_rows, scene_rows, _snapshots = state_after[project_id]
            assert all(histories_after["entity", row[0]][0].id == row[2] for row in entity_rows), context
            assert all(histories_after["scene", row[0]][0].id == row[3] for row in scene_rows), context
        if _step % 15 == 0:
            assert_version_invariants(backend, project_ids)  # de uitgebreide controle, af en toe

        # Boekvolgorde volgens het model.
        for project_id in project_ids:
            assert [scene.id for scene in backend.scenes.list(project_id)] == order[project_id], context
            assert_book_order(backend, project_id)

    # De reeks moet de drie soorten uitkomsten ook echt geraakt hebben, anders test hij niets.
    assert min(tally.values()) >= 10, tally
    assert_version_invariants(backend, project_ids)
    assert backend.check_integrity() == []
