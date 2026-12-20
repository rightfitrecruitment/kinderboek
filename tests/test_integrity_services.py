"""Regressietests voor de integriteit van de services (ronde 1, onderdeel "integriteit-services").

1. Een beschadigd bestand in de opslag wordt bij een juiste nieuwe import hersteld, en dat herstel
   staat in het logboek: ook als het beschadigde bestand even groot is, en ook bij PDF's. Een gaaf
   bestand wordt nooit opnieuw geschreven. Delen projecten een bestand, dan staat het herstel in
   het logboek van elk van die projecten, met alleen de eigen beelden.
2. Elk veld van de Story Bible heeft een vaste soort. Een getalveld krijgt een echt, heel getal
   binnen de grenzen; ja/nee, tekst of een kommagetal wordt geweigerd en nooit stilletjes omgezet.
   Een formulier leest getypte cijfers zonder te raden (``taxonomy.number_from_form``).
3. Statussen gaan alleen langs vaste stappen (project, promptversie, beeld): in de services én in
   de database (migratie 0004). Hetzelfde bestand is hetzelfde plaatje: een afgekeurd plaatje komt
   ook via een ander beeld pas terug na een nieuwe, positieve beoordeling.
4. Een afgerond of gearchiveerd project is alleen-lezen voor de inhoud, tot het wordt heropend.

Alle gegevens zijn fictief.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Callable
from contextlib import closing
from decimal import Decimal
from fractions import Fraction
from itertools import count
from pathlib import Path

import pytest
from helpers import png_bytes

from kinderboek.core import Backend, KinderboekError, Project, ValidationError, taxonomy
from kinderboek.core import db as db_module
from kinderboek.core import filestore as filestore_module
from kinderboek.core._shared import record_file_repair
from kinderboek.core.filestore import THUMBNAIL_PX, FileStore
from kinderboek.core.models import Event, ImageRecord, PromptVersion

NOW = "2026-12-19T10:00:00.000Z"
LOCKED_BY_DATABASE = "het project is afgerond of gearchiveerd"

_colors = count(1)


def new_png(**kwargs: object) -> bytes:
    """Elke aanroep een ander klein PNG-bestand (andere kleur, dus een andere hash)."""
    number = next(_colors)
    return png_bytes((number % 256, (number * 7) % 256, (number * 13) % 256), **kwargs)


def raw(backend: Backend) -> sqlite3.Connection:
    """Een kale verbinding buiten de services om, zoals een los script die zou gebruiken."""
    return sqlite3.connect(backend.db.path, isolation_level=None)


def refused(backend: Backend, sql: str, params: tuple = ()) -> str:
    """De database moet deze opdracht weigeren; geeft de melding terug."""
    with closing(raw(backend)) as conn:
        try:
            conn.execute(sql, params)
        except sqlite3.IntegrityError as exc:
            return str(exc)
    raise AssertionError(f"De database had dit moeten weigeren: {sql} {params!r}")


def accepted(backend: Backend, sql: str, params: tuple = ()) -> None:
    with closing(raw(backend)) as conn:
        conn.execute(sql, params)


def logged(backend: Backend, project_id: int, action: str) -> list[Event]:
    """De logregels van één soort, de oudste eerst."""
    return [event for event in reversed(backend.projects.events(project_id, limit=10_000)) if event.action == action]


def flip_middle_byte(path: Path) -> None:
    """Beschadig een bestand zonder dat de grootte verandert (de lastigste soort schade)."""
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 0xFF
    path.write_bytes(bytes(data))


def data_sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_state(path: Path) -> tuple[int, int]:
    """Inode en wijzigingstijd: veranderen die, dan is het bestand opnieuw geschreven."""
    stat = path.stat()
    return stat.st_ino, stat.st_mtime_ns


# ============================================================================
# 1. Beschadigde bestanden herstellen bij een juiste nieuwe import
# ============================================================================


def test_same_size_corrupted_image_is_repaired_on_a_correct_reimport(backend: Backend, project: Project) -> None:
    data = new_png()
    image = backend.images.import_generated(project.id, data, "bos.png", actor="tester")
    path = backend.images.path(image)
    flip_middle_byte(path)
    assert path.stat().st_size == len(data)  # even groot ...
    assert [(item.id, state) for item, state in backend.images.file_problems(project.id)] == [(image.id, "corrupt")]

    again = backend.images.import_generated(project.id, data, "bos-opnieuw.png", actor="tester")

    # Geen tweede beeld: het bestand herstellen was het hele effect van deze import.
    assert again == image
    assert path.read_bytes() == data
    assert backend.images.file_problems(project.id) == []
    assert len(backend.images.list(project.id, include_archived=True)) == 1
    [repair] = logged(backend, project.id, "file.repaired")
    assert (repair.subject_type, repair.subject_id, repair.actor) == ("image", image.id, "tester")
    assert repair.details == {"image_ids": [image.id], "sha256": image.sha256, "file_ext": "png", "problem": "corrupt"}
    assert logged(backend, project.id, "image.imported")[-1].subject_id == image.id  # geen tweede import gelogd
    assert backend.check_integrity() == []


def test_corrupted_file_is_repaired_when_it_is_imported_for_another_scene(backend: Backend, project: Project) -> None:
    first_scene = backend.scenes.create(project.id, "De tuin")
    second_scene = backend.scenes.create(project.id, "Het bos")
    data = new_png()
    image = backend.images.import_generated(project.id, data, "tuin.png", scene_id=first_scene.id)
    flip_middle_byte(backend.images.path(image))

    other = backend.images.import_generated(project.id, data, "bos.png", scene_id=second_scene.id)

    assert other.id != image.id and other.sha256 == image.sha256
    assert backend.images.path(image).read_bytes() == data
    [repair] = logged(backend, project.id, "file.repaired")
    assert repair.subject_id == other.id
    assert repair.details["image_ids"] == [image.id, other.id]  # beide beelden gebruiken het herstelde bestand
    assert repair.details["problem"] == "corrupt"


def test_a_corrupted_reference_image_is_repaired_too(backend: Backend, project: Project) -> None:
    hero = backend.bible.create_entity(project.id, "character", "Noor")
    data = new_png()
    reference = backend.images.import_reference(project.id, data, "noor.png", entity_ids=[hero.id])
    flip_middle_byte(backend.images.path(reference))
    assert backend.images.import_reference(project.id, data, "noor.png", entity_ids=[hero.id]) == reference
    assert backend.images.path(reference).read_bytes() == data
    assert [event.details["problem"] for event in logged(backend, project.id, "file.repaired")] == ["corrupt"]


def test_a_missing_file_is_restored_and_logged(backend: Backend, project: Project) -> None:
    data = new_png()
    image = backend.images.import_generated(project.id, data, "weg.png")
    backend.images.path(image).unlink()
    assert backend.images.import_generated(project.id, data, "weg.png") == image
    assert backend.images.path(image).read_bytes() == data
    [repair] = logged(backend, project.id, "file.repaired")
    assert repair.details["problem"] == "missing"


def test_an_unreadable_file_is_replaced_and_logged(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = new_png()
    image = backend.images.import_generated(project.id, data, "slot.png")

    def unreadable(path: Path) -> str:
        raise PermissionError(f"geen toegang tot {path.name} (test)")

    with monkeypatch.context() as patch:
        patch.setattr(filestore_module, "_sha256_of_file", unreadable)
        assert backend.images.import_generated(project.id, data, "slot.png") == image
    [repair] = logged(backend, project.id, "file.repaired")
    assert repair.details["problem"] == "unreadable"
    assert backend.images.file_problems(project.id) == []


def test_an_intact_file_is_never_written_again(backend: Backend, project: Project) -> None:
    first_scene = backend.scenes.create(project.id, "De tuin")
    second_scene = backend.scenes.create(project.id, "Het bos")
    data = new_png()
    image = backend.images.import_generated(project.id, data, "tuin.png", scene_id=first_scene.id)
    path = backend.images.path(image)
    before = file_state(path)

    with pytest.raises(ValidationError, match=f"staat al in dit project als afbeelding #{image.id}"):
        backend.images.import_generated(project.id, data, "tuin.png", scene_id=first_scene.id)
    other = backend.images.import_generated(project.id, data, "bos.png", scene_id=second_scene.id)

    assert other.id != image.id
    assert file_state(path) == before  # niet opnieuw geschreven
    assert logged(backend, project.id, "file.repaired") == []


def test_a_refused_import_does_not_repair_anything(backend: Backend, project: Project) -> None:
    """Een import die wordt geweigerd, raakt de opslag niet: ook een herstel gebeurt nooit stilletjes."""
    data = new_png()
    image = backend.images.import_generated(project.id, data, "tuin.png")
    path = backend.images.path(image)
    flip_middle_byte(path)
    damaged = path.read_bytes()
    complete(backend, project.id)

    with pytest.raises(ValidationError, match="afgerond"):
        backend.images.import_generated(project.id, data, "tuin.png")
    assert path.read_bytes() == damaged
    assert logged(backend, project.id, "file.repaired") == []

    backend.projects.reopen(project.id, "Het bestand van de tuin moet worden hersteld.")
    assert backend.images.import_generated(project.id, data, "tuin.png") == image
    assert path.read_bytes() == data


def test_something_else_in_place_of_a_stored_file_is_reported_and_left_alone(
    backend: Backend, project: Project
) -> None:
    data = new_png()
    image = backend.images.import_generated(project.id, data, "map.png")
    path = backend.images.path(image)
    path.unlink()
    path.mkdir()
    with pytest.raises(KinderboekError, match="iets anders dan een bestand"):
        backend.images.import_generated(project.id, data, "map.png")
    assert path.is_dir()
    assert logged(backend, project.id, "file.repaired") == []


def test_a_stale_preview_of_a_damaged_file_is_dropped_when_the_file_is_repaired(
    backend: Backend, project: Project
) -> None:
    data = new_png(size=(900, 600))
    image = backend.images.import_generated(project.id, data, "groot.png")
    preview = backend.images.preview(image, THUMBNAIL_PX)
    assert preview != backend.images.path(image) and preview.is_file()

    flip_middle_byte(backend.images.path(image))
    backend.images.import_generated(project.id, data, "groot.png")

    assert not preview.exists()  # de kopie kon van het beschadigde bestand zijn gemaakt
    assert backend.images.preview(image, THUMBNAIL_PX).is_file()  # en wordt opnieuw gemaakt


def test_a_damaged_pdf_is_repaired_when_the_same_pdf_is_stored_again(data_dir: Path) -> None:
    files = FileStore(data_dir)
    data = b"%PDF-1.4\n% binnenwerk (fictief testbestand)\n%%EOF\n"
    first = files.store_pdf(data)
    assert (first.is_new, first.repaired) == (True, False)
    path = files.path(first.sha256, "pdf")
    before = file_state(path)

    second = files.store_pdf(data)
    assert (second.is_new, second.repaired) == (False, False)
    assert file_state(path) == before  # een gaaf bestand wordt niet opnieuw geschreven

    flip_middle_byte(path)
    assert path.stat().st_size == len(data)
    third = files.store_pdf(data)
    assert (third.is_new, third.repaired_from) == (True, "corrupt")
    assert path.read_bytes() == data

    path.unlink()
    fourth = files.store_pdf(data)
    assert (fourth.is_new, fourth.repaired_from) == (True, "")  # ontbrak: gewoon opnieuw geschreven
    assert files.put_pdf(data) == (first.sha256, len(data))  # de bestaande ingang blijft werken
    with pytest.raises(ValidationError, match="geen PDF"):
        files.store_pdf(b"dit is geen pdf")


def test_any_service_can_log_a_file_repair_with_the_shared_helper(backend: Backend, project: Project) -> None:
    """Voor de export (core/books.py): dezelfde logregel als bij beelden, via ``_shared.record_file_repair``."""
    sha256 = "ab" * 32
    with backend.db.write() as conn:
        record_file_repair(
            conn,
            project_id=project.id,
            sha256=sha256,
            file_ext="pdf",
            problem="corrupt",
            subject_type="book_export",
            subject_id=7,
            actor="tester",
        )
    [event] = logged(backend, project.id, "file.repaired")
    assert (event.subject_type, event.subject_id, event.actor) == ("book_export", 7, "tester")
    assert event.details == {"sha256": sha256, "file_ext": "pdf", "problem": "corrupt"}
    assert set(taxonomy.FILE_PROBLEMS) == {"corrupt", "unreadable", "missing"}
    assert "file.repaired" in taxonomy.EVENT_LABELS


def test_a_shared_file_repaired_through_one_project_is_logged_in_each_project_with_its_own_images(
    backend: Backend,
) -> None:
    """Twee projecten met hetzelfde bestand delen het: een herstel via B staat ook in het logboek van A.

    Elk logboek noemt alleen de eigen beelden (het logboek van een project noemt geen ander project).
    """
    first = backend.projects.create("Project A (fictief)")
    second = backend.projects.create("Project B (fictief)")
    data = new_png()
    in_first = backend.images.import_generated(first.id, data, "a.png")
    also_first = backend.images.import_reference(first.id, data, "a-ref.png")
    in_second = backend.images.import_generated(second.id, data, "b.png")
    flip_middle_byte(backend.images.path(in_first))

    assert backend.images.import_generated(second.id, data, "b.png", actor="tester") == in_second

    [repair_second] = logged(backend, second.id, "file.repaired")
    assert (repair_second.subject_id, repair_second.details["image_ids"]) == (in_second.id, [in_second.id])
    [repair_first] = logged(backend, first.id, "file.repaired")
    assert (repair_first.subject_type, repair_first.subject_id, repair_first.actor) == ("image", in_first.id, "tester")
    assert repair_first.details == {
        "image_ids": [in_first.id, also_first.id],
        "sha256": data_sha(data),
        "file_ext": "png",
        "problem": "corrupt",
    }
    assert backend.check_integrity() == []


def test_a_missing_file_of_one_project_restored_by_an_import_into_another_is_logged_where_it_was_missing(
    backend: Backend,
) -> None:
    # Regressie: het ontbrekende bestand van project A kwam terug door een import in project B, zonder
    # logregel ergens (B gebruikte het bestand nog niet, dus "missing" telde niet).
    first = backend.projects.create("Project A (fictief)")
    second = backend.projects.create("Project B (fictief)")
    data = new_png()
    lost = backend.images.import_generated(first.id, data, "a.png")
    backend.images.path(lost).unlink()
    assert backend.check_integrity() == [f"Bestand van afbeelding #{lost.id} ontbreekt."]

    new = backend.images.import_generated(second.id, data, "b.png")

    assert new.id != lost.id and backend.images.path(lost).read_bytes() == data
    [repair] = logged(backend, first.id, "file.repaired")
    assert (repair.subject_id, repair.details["image_ids"], repair.details["problem"]) == (
        lost.id,
        [lost.id],
        "missing",
    )
    # Voor B is dit gewoon een eerste import: geen herstelregel, wel de import zelf.
    assert logged(backend, second.id, "file.repaired") == []
    assert [event.subject_id for event in logged(backend, second.id, "image.imported")] == [new.id]
    assert backend.check_integrity() == []


# ============================================================================
# 2. Velden met een vaste soort
# ============================================================================

#: De sleutels in de database veranderen nooit (CLAUDE.md). Dit is de lijst van vóór deze ronde.
FIELD_KEYS = {
    "personalization": (
        "child_first_name", "child_nickname", "child_age", "child_pronouns", "child_birthday", "hair", "eyes",
        "skin_tone", "distinguishing_features", "favourite_color", "favourite_animal", "favourite_toy", "interests",
        "hometown", "companions", "occasion", "giver", "dedication", "wishes",
    ),
    "story": ("book_title", "target_age", "language", "theme", "tone", "synopsis", "structure", "full_text", "notes"),
    "style": (
        "medium", "palette", "linework", "lighting", "composition", "character_rendering", "format", "avoid", "notes",
    ),
    "character": (
        "role", "age", "build", "face", "hair", "eyes", "skin_tone", "clothing", "accessories",
        "distinguishing_features", "personality", "notes",
    ),
    "location": ("setting", "description", "layout", "furniture", "colors_materials", "lighting", "notes"),
    "object": ("description", "colors_materials", "size", "distinguishing_features", "owner_place", "notes"),
}  # fmt: skip


def test_every_field_has_an_explicit_type_and_the_keys_did_not_change() -> None:
    assert {key: tuple(field.key for field in kind.fields) for key, kind in taxonomy.ENTITY_KINDS.items()} == FIELD_KEYS
    for kind in taxonomy.ENTITY_KINDS.values():
        for field in kind.fields:
            assert field.type in taxonomy.FIELD_TYPES, (kind.key, field.key)
    with pytest.raises(TypeError):
        taxonomy.Field("x", "X")  # zonder soort kan niet meer
    with pytest.raises(ValueError, match="soort"):
        taxonomy.Field("x", "X", type="nummer")
    age = taxonomy.PERSONALIZATION.field("child_age")
    assert (age.type, age.minimum, age.maximum, age.unit) == ("integer", 1, 12, "jaar")
    assert (taxonomy.CHILD_AGE_MIN, taxonomy.CHILD_AGE_MAX) == (1, 12)


@pytest.mark.parametrize("value", [True, False])
def test_a_yes_no_value_in_a_number_field_is_refused(backend: Backend, project: Project, value: bool) -> None:
    with pytest.raises(ValidationError, match="'Leeftijd' moet een getal zijn, geen ja/nee-waarde"):
        backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Noor", "child_age": value})
    assert backend.bible.get_singleton(project.id, "personalization") is None  # niets opgeslagen, ook de naam niet


@pytest.mark.parametrize(
    ("age", "message"),
    [
        (-3, "'Leeftijd' moet tussen 1 en 12 jaar liggen; -3 kan niet"),
        (0, "'Leeftijd' moet tussen 1 en 12 jaar liggen; 0 kan niet"),
        (250, "'Leeftijd' moet tussen 1 en 12 jaar liggen; 250 kan niet"),
        (13, "tussen 1 en 12 jaar"),
        (3.5, r"'Leeftijd' moet een heel getal zijn, zonder cijfers achter de komma \(niet 3,5\)"),
        (True, "geen ja/nee-waarde"),
        ("vijf", "'Leeftijd' moet een getal zijn \\(bijvoorbeeld 5\\), geen tekst: “vijf”"),
        ("5", "geen tekst"),  # tekst weigert de kern; het Lab zet getypte cijfers eerst om (number_from_form)
        (float("nan"), "moet een getal zijn"),
        (float("inf"), "moet een getal zijn"),
        ([5], "moet een getal zijn"),
    ],
)
def test_an_age_outside_the_rules_is_refused(backend: Backend, project: Project, age: object, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Noor", "child_age": age})
    assert backend.bible.get_singleton(project.id, "personalization") is None


@pytest.mark.parametrize("age", [2, 3, 4, 5])
def test_an_age_from_two_to_five_is_accepted(backend: Backend, project: Project, age: int) -> None:
    saved = backend.bible.save_singleton(project.id, "personalization", {"child_age": age})
    assert saved.data == {"child_age": age} and type(saved.data["child_age"]) is int


def test_age_limits_and_whole_floats(backend: Backend, project: Project) -> None:
    age = taxonomy.PERSONALIZATION.field("child_age")
    assert taxonomy.clean_field_value(age, taxonomy.CHILD_AGE_MIN) == 1
    assert taxonomy.clean_field_value(age, taxonomy.CHILD_AGE_MAX) == 12
    for same in (5.0, Decimal(5), Decimal("5.000"), Fraction(10, 2)):  # hetzelfde getal, ander getaltype
        whole = taxonomy.clean_field_value(age, same)
        assert whole == 5 and type(whole) is int
    for fraction in (Decimal("3.5"), Fraction(7, 2)):
        with pytest.raises(ValidationError, match=r"heel getal.*\(niet 3,5\)"):
            taxonomy.clean_field_value(age, fraction)
    for impossible in (Decimal("NaN"), Decimal("sNaN"), Decimal("-Infinity")):
        with pytest.raises(ValidationError, match="moet een getal zijn"):
            taxonomy.clean_field_value(age, impossible)
    with pytest.raises(ValidationError, match="zo'n groot getal kan niet"):  # geen getal van 400 cijfers in beeld
        taxonomy.clean_field_value(age, 10**400)
    for empty in (None, "", "   "):
        assert taxonomy.clean_field_value(age, empty) is None  # niet ingevuld
    saved = backend.bible.save_singleton(project.id, "personalization", {"child_age": 4.0, "child_first_name": " Noor"})
    assert saved.data == {"child_first_name": "Noor", "child_age": 4}


def test_absurd_numbers_are_refused_at_once_without_writing_them_out() -> None:
    # Regressie: Decimal("1E+99999999") werd eerst naar een int omgezet (minutenlang rekenen) en
    # abs() daarop gaf decimal.Overflow; een breuk met een enorme teller gaf OverflowError. Nu wordt
    # eerst getoetst (heel getal? binnen de grenzen?) en pas daarna omgezet.
    age = taxonomy.PERSONALIZATION.field("child_age")
    with pytest.raises(ValidationError, match="moet tussen 1 en 12 jaar liggen; zo'n groot getal kan niet"):
        taxonomy.clean_field_value(age, Decimal("1E+99999999"))
    with pytest.raises(ValidationError, match="moet tussen 1 en 12 jaar liggen; zo'n groot getal kan niet"):
        taxonomy.clean_field_value(age, Decimal("-1E+99999999"))
    no_digits = r"^'Leeftijd' moet een heel getal zijn, zonder cijfers achter de komma\.$"  # geen 400 cijfers
    with pytest.raises(ValidationError, match=no_digits):
        taxonomy.clean_field_value(age, Fraction(10**400 + 1, 2))
    with pytest.raises(ValidationError, match="heel getal"):
        taxonomy.clean_field_value(age, Decimal("1.5E-99999999"))
    # Een tekstveld met een int van duizenden cijfers: Python kan die niet eens als tekst tonen.
    first_name = taxonomy.PERSONALIZATION.field("child_first_name")
    with pytest.raises(ValidationError, match=r"'Voornaam' moet tekst zijn, geen getal\.$"):
        taxonomy.clean_field_value(first_name, 10**5000)
    # Daarom heeft elk getalveld grenzen; dat bewaakt de woordenlijst zelf.
    with pytest.raises(ValueError, match="kleinste en een grootste waarde"):
        taxonomy.Field("x", "X", type="integer")
    with pytest.raises(ValueError, match="kleinste en een grootste waarde"):
        taxonomy.Field("x", "X", type="integer", minimum=5, maximum=1)


@pytest.mark.parametrize(
    "age",
    [
        Fraction(10**5000 + 1, 10**5000),  # bijna 1: binnen de grenzen, maar teller en noemer van 5001 cijfers
        Fraction(1, 10**4400),  # bijna 0: een noemer van 4401 cijfers
        Fraction(-(10**4400) - 1, 10**4400),  # bijna -1
    ],
)
def test_a_fraction_with_thousands_of_digits_gets_a_dutch_message(
    backend: Backend, project: Project, age: Fraction
) -> None:
    # Regressie (bevinding N1): de melding schreef teller en noemer uit. Python weigert een int van meer
    # dan 4300 cijfers als tekst ("Exceeds the limit (4300 digits) for integer string conversion"), dus
    # kwam er een kale ValueError in het Engels in plaats van een Nederlandse ValidationError. Zo'n getal
    # noemt de melding toch niet (te lang); de melding is dezelfde als bij elk ander te lang getal.
    no_digits = r"^'Leeftijd' moet een heel getal zijn, zonder cijfers achter de komma\.$"
    with pytest.raises(ValidationError, match=no_digits):
        taxonomy.clean_field_value(taxonomy.PERSONALIZATION.field("child_age"), age)
    with pytest.raises(ValidationError, match=no_digits):
        backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Noor", "child_age": age})
    assert backend.bible.get_singleton(project.id, "personalization") is None
    # Een korte breuk noemt de melding nog steeds precies.
    with pytest.raises(ValidationError, match=r"zonder cijfers achter de komma \(niet 1/3\)\.$"):
        backend.bible.save_singleton(project.id, "personalization", {"child_age": Fraction(1, 3)})


@pytest.mark.parametrize(
    ("typed", "read_as"),
    [
        ("5", 5),
        (" 6 ", 6),
        ("+7", 7),
        ("0012", 12),
        ("-3", -3),
        ("0", 0),
        ("250", 250),
        ("3,5", Decimal("3.5")),
        ("3.5", Decimal("3.5")),
        ("3,9", Decimal("3.9")),
        ("1,0", Decimal("1.0")),  # precies 1: geen 10, zoals het getalveld van de browser ervan maakte
        ("5.00", Decimal("5.00")),
        ("12,000000000000002", Decimal("12.000000000000002")),
        ("1.000", "1.000"),  # duizend of één? Dat raden we niet: het blijft tekst
        ("1,000", "1,000"),
        ("1.000,5", "1.000,5"),
        ("vijf", "vijf"),
        ("5 jaar", "5 jaar"),
        ("３", "３"),  # alleen de cijfers 0-9
        ("−3", "−3"),  # een ander minteken: tekst
        ("3,", "3,"),
        ("", None),
        ("   ", None),
        (5, 5),  # al een getal: ongewijzigd
        (None, None),
    ],
)
def test_a_form_reads_typed_numbers_without_guessing(typed: object, read_as: object) -> None:
    read = taxonomy.number_from_form(typed)
    assert read == read_as and type(read) is type(read_as)


@pytest.mark.parametrize(
    ("typed", "outcome"),
    [
        ("3,5", "'Leeftijd' moet een heel getal zijn, zonder cijfers achter de komma (niet 3,5)."),
        ("3.9", "'Leeftijd' moet een heel getal zijn, zonder cijfers achter de komma (niet 3,9)."),
        ("250", "'Leeftijd' moet tussen 1 en 12 jaar liggen; 250 kan niet."),
        ("0", "'Leeftijd' moet tussen 1 en 12 jaar liggen; 0 kan niet."),
        ("-3", "'Leeftijd' moet tussen 1 en 12 jaar liggen; -3 kan niet."),
        ("vijf", "'Leeftijd' moet een getal zijn (bijvoorbeeld 5), geen tekst: “vijf”."),
        ("1.000", "'Leeftijd' moet een getal zijn (bijvoorbeeld 5), geen tekst: “1.000”."),
        ("9" * 5000, "'Leeftijd' moet tussen 1 en 12 jaar liggen; zo'n groot getal kan niet."),
        ("1,0", 1),
        ("5.00", 5),
        (" 4 ", 4),
    ],
)
def test_what_a_form_reads_is_judged_by_the_field(
    backend: Backend, project: Project, typed: str, outcome: str | int
) -> None:
    """Het formulier zet alleen om; de service beslist, met een Nederlandse melding."""
    data = {"child_first_name": "Noor", "child_age": taxonomy.number_from_form(typed)}
    if isinstance(outcome, int):
        saved = backend.bible.save_singleton(project.id, "personalization", data)
        assert saved.data["child_age"] == outcome and type(saved.data["child_age"]) is int
        return
    with pytest.raises(ValidationError) as refusal:
        backend.bible.save_singleton(project.id, "personalization", data)
    assert str(refusal.value) == outcome
    assert backend.bible.get_singleton(project.id, "personalization") is None


def test_a_refusal_shows_the_number_that_was_refused() -> None:
    # Regressie: 12.000000000000002 gaf "(niet 12)": de melding verborg precies wat er mis was.
    age = taxonomy.PERSONALIZATION.field("child_age")
    for value, shown in [
        (12.000000000000002, "niet 12,000000000000002"),
        (11.999999999999998, "niet 11,999999999999998"),
        (Decimal("3.50"), "niet 3,50"),
        (Fraction(7, 2), "niet 3,5"),
        (Fraction(1, 3), "niet 1/3"),  # als kommagetal zouden er cijfers verdwijnen
    ]:
        with pytest.raises(ValidationError, match=re.escape(f"zonder cijfers achter de komma ({shown}).")):
            taxonomy.clean_field_value(age, value)
    # Een getal van honderden cijfers achter de komma noemen we niet.
    with pytest.raises(ValidationError, match=r"zonder cijfers achter de komma\.$"):
        taxonomy.clean_field_value(age, Decimal("3." + "1" * 100))


def test_restoring_what_is_already_there_changes_nothing_even_if_it_breaks_the_current_rules(
    backend: Backend, project: Project
) -> None:
    # Regressie: de huidige versie "herstellen" gaf een fout als die gegevens de regels van nu niet
    # meer haalden. Terugzetten wat er al staat, verandert niets en is dus geen fout.
    saved = backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Noor", "child_age": 5})
    accepted(
        backend,
        "INSERT INTO bible_entity_versions (entity_id, version_no, name, data, created_at) VALUES (?, 2, ?, ?, ?)",
        (saved.id, saved.name, json.dumps({"child_first_name": "Noor", "child_age": 250}), NOW),
    )
    events_before = len(backend.projects.events(project.id, limit=10_000))

    current = backend.bible.restore(saved.id, 2)

    assert (current.version_no, current.data["child_age"]) == (2, 250)
    assert len(backend.projects.events(project.id, limit=10_000)) == events_before  # geen logregel
    # Is er inmiddels een andere versie, dan is terugzetten wél een wijziging en gelden de regels van nu.
    assert backend.bible.save_singleton(project.id, "personalization", {"child_age": 6}).version_no == 3
    with pytest.raises(ValidationError, match="Versie 2 kan niet worden hersteld"):
        backend.bible.restore(saved.id, 2)
    assert backend.bible.restore(saved.id, 1).data == {"child_first_name": "Noor", "child_age": 5}


def test_text_and_choice_fields_refuse_other_values(backend: Backend, project: Project) -> None:
    for data, message in [
        ({"child_first_name": 5}, "'Voornaam' moet tekst zijn, geen getal"),
        ({"child_first_name": True}, "'Voornaam' moet tekst zijn"),
        ({"child_first_name": ["Noor"]}, "'Voornaam' moet tekst zijn"),
        ({"child_pronouns": "het"}, "'het' is geen geldige keuze voor 'Aanspreekvorm in het verhaal'"),
        ({"child_shoe_size": 30}, "Onbekende velden voor personalisatie: child_shoe_size"),
    ]:
        with pytest.raises(ValidationError, match=message):
            backend.bible.save_singleton(project.id, "personalization", data)
    assert backend.bible.get_singleton(project.id, "personalization") is None
    # Alleen de leeftijd van het kind is een getal. Die van een personage blijft vrije tekst.
    hero = backend.bible.create_entity(project.id, "character", "Opa Wim", {"age": "ergens in de zeventig"})
    assert hero.data == {"age": "ergens in de zeventig"}


def test_restoring_an_old_version_that_breaks_the_current_rules_is_refused(backend: Backend, project: Project) -> None:
    saved = backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Noor", "child_age": 5})
    # Een versie van vóór de strenge regel, buiten de services om (zoals oude gegevens).
    accepted(
        backend,
        "INSERT INTO bible_entity_versions (entity_id, version_no, name, data, created_at) VALUES (?, 2, ?, ?, ?)",
        (saved.id, saved.name, json.dumps({"child_first_name": "Noor", "child_age": 6.5}), NOW),
    )
    current = backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Noor", "child_age": 6})
    assert current.version_no == 3

    with pytest.raises(ValidationError, match=r"Versie 2 kan niet worden hersteld: 'Leeftijd' moet een heel getal"):
        backend.bible.restore(saved.id, 2)
    assert backend.bible.get_singleton(project.id, "personalization").version_no == 3
    restored = backend.bible.restore(saved.id, 1)
    assert (restored.version_no, restored.data) == (4, {"child_first_name": "Noor", "child_age": 5})

    # Een veld dat taxonomy.py niet meer kent, gaat bij herstellen letterlijk mee: er gaat niets verloren.
    # De velden die nog bestaan, volgen de regels van nu (5.0 wordt 5).
    accepted(
        backend,
        "INSERT INTO bible_entity_versions (entity_id, version_no, name, data, created_at) VALUES (?, 5, ?, ?, ?)",
        (saved.id, saved.name, json.dumps({"child_age": 5.0, "shoe_size": "28"}), NOW),
    )
    backend.bible.save_singleton(project.id, "personalization", {"child_age": 7})  # versie 6
    restored = backend.bible.restore(saved.id, 5)
    assert (restored.version_no, restored.data) == (7, {"child_age": 5, "shoe_size": "28"})
    with pytest.raises(ValidationError, match="Onbekende velden"):  # zelf invullen kan dat veld niet meer
        backend.bible.save_singleton(project.id, "personalization", restored.data)


# ============================================================================
# 3. Statusovergangen
# ============================================================================

#: De afgesproken stappen, hier bewust nog eens uitgeschreven (los van taxonomy.py).
PROJECT_STEPS = {
    ("draft", "in_production"),
    ("in_production", "in_review"),
    ("in_review", "completed"),
    ("in_review", "in_production"),
}
REOPEN = ("completed", "in_production")  # alleen via heropenen, met een reden
PROMPT_STEPS = {("experimental", "approved"), ("experimental", "rejected")}
SUPERSEDE = ("approved", "superseded")  # alleen doordat een andere versie wordt goedgekeurd
IMAGE_FREE_STEPS = {
    ("candidate", "selected"),
    ("candidate", "rejected"),
    ("selected", "candidate"),
    ("selected", "rejected"),
}
IMAGE_STEPS_AFTER_NEW_REVIEW = {("rejected", "candidate"), ("rejected", "selected")}

PROJECT_PATH = ("draft", "in_production", "in_review", "completed")
PROJECT_PAIRS = [(old, new) for old in taxonomy.PROJECT_STATUSES for new in taxonomy.PROJECT_STATUSES if old != new]
PROMPT_PAIRS = [(old, new) for old in taxonomy.PROMPT_STATUSES for new in taxonomy.PROMPT_STATUSES if old != new]
IMAGE_PAIRS = [(old, new) for old in taxonomy.IMAGE_STATUSES for new in taxonomy.IMAGE_STATUSES if old != new]


def as_pairs(table: dict[str, tuple[str, ...]]) -> set[tuple[str, str]]:
    return {(old, new) for old, targets in table.items() for new in targets}


def test_the_transition_tables_in_taxonomy_are_the_agreed_ones() -> None:
    assert as_pairs(taxonomy.PROJECT_STATUS_TRANSITIONS) == PROJECT_STEPS | {REOPEN}
    assert taxonomy.PROJECT_REOPEN == REOPEN
    assert as_pairs(taxonomy.PROMPT_STATUS_TRANSITIONS) == PROMPT_STEPS | {SUPERSEDE}
    assert as_pairs(taxonomy.IMAGE_STATUS_TRANSITIONS) == IMAGE_FREE_STEPS | IMAGE_STEPS_AFTER_NEW_REVIEW
    # Elke status staat in de tabel, ook een eindstatus (met een lege lijst).
    assert set(taxonomy.PROJECT_STATUS_TRANSITIONS) == set(taxonomy.PROJECT_STATUSES)
    assert set(taxonomy.PROMPT_STATUS_TRANSITIONS) == set(taxonomy.PROMPT_STATUSES)
    assert set(taxonomy.IMAGE_STATUS_TRANSITIONS) == set(taxonomy.IMAGE_STATUSES)
    assert taxonomy.next_statuses(taxonomy.PROMPT_STATUS_TRANSITIONS, "rejected") == ()


# ----------------------------------------------------------------------------
# Project
# ----------------------------------------------------------------------------


def project_with_status(backend: Backend, status: str, title: str = "Statusproject (fictief)") -> Project:
    """Een project dat langs de toegestane weg bij ``status`` is aangekomen."""
    project = backend.projects.create(title)
    for step in PROJECT_PATH[1 : PROJECT_PATH.index(status) + 1]:
        project = backend.projects.update(project.id, status=step)
    return project


def complete(backend: Backend, project_id: int) -> None:
    for status in PROJECT_PATH[1:]:
        backend.projects.update(project_id, status=status)


@pytest.mark.parametrize(("old", "new"), PROJECT_PAIRS)
def test_a_project_changes_status_only_along_the_allowed_steps(backend: Backend, old: str, new: str) -> None:
    project = project_with_status(backend, old)
    legal = (old, new) in PROJECT_STEPS
    assert (new in backend.projects.allowed_statuses(project.id)) == legal
    if legal:
        assert backend.projects.update(project.id, status=new, actor="tester").status == new
        assert logged(backend, project.id, "project.updated")[-1].details["status"] == {"old": old, "new": new}
    else:
        with pytest.raises(ValidationError) as refusal:
            backend.projects.update(project.id, status=new)
        if old == "completed":  # afgerond: alleen terug via heropenen, met een reden
            assert "door het te heropenen, met een reden" in str(refusal.value)
        else:
            assert f"Een project kan niet van '{taxonomy.PROJECT_STATUSES[old]}'" in str(refusal.value)
        assert backend.projects.get(project.id).status == old


@pytest.mark.parametrize(("old", "new"), PROJECT_PAIRS)
def test_the_database_refuses_a_project_status_change_outside_the_steps(backend: Backend, old: str, new: str) -> None:
    project = project_with_status(backend, old)
    sql = "UPDATE projects SET status = ? WHERE id = ?"
    if (old, new) in PROJECT_STEPS | {REOPEN}:  # de reden bij heropenen kan alleen de service bewaken
        accepted(backend, sql, (new, project.id))
        assert backend.projects.get(project.id).status == new
    else:
        assert refused(backend, sql, (new, project.id)) == "projects: deze statusovergang is niet toegestaan"


REASON = "De naam van de knuffel moet anders."


def test_reopening_a_completed_project_needs_a_reason_and_is_logged(backend: Backend) -> None:
    project = project_with_status(backend, "completed")
    assert backend.projects.can_reopen(project.id)
    assert backend.projects.allowed_statuses(project.id) == ()  # terug gaat alleen via heropenen
    for reason in ("", "   \n  "):
        with pytest.raises(ValidationError, match="Geef een reden op"):
            backend.projects.reopen(project.id, reason)
    with pytest.raises(ValidationError, match="hooguit 2000 tekens"):
        backend.projects.reopen(project.id, "x" * 2001)
    assert backend.projects.get(project.id).status == "completed"
    assert logged(backend, project.id, "project.reopened") == []

    reopened = backend.projects.reopen(project.id, f"  {REASON}  ", actor="de eigenaar")

    assert reopened.status == "in_production"
    assert not backend.projects.can_reopen(project.id)
    [event] = logged(backend, project.id, "project.reopened")
    assert event.actor == "de eigenaar"
    assert event.details == {"old": "completed", "new": "in_production", "reason": REASON}
    with pytest.raises(ValidationError, match="Alleen een afgerond project kan worden heropend"):
        backend.projects.reopen(project.id, "Nog een keer.")


def test_an_archived_project_does_not_change_status(backend: Backend) -> None:
    project = project_with_status(backend, "in_production")
    backend.projects.set_archived(project.id, True)
    assert backend.projects.allowed_statuses(project.id) == ()
    with pytest.raises(ValidationError, match="gearchiveerd en verandert niet van status"):
        backend.projects.update(project.id, status="in_review")
    assert backend.projects.update(project.id, title="Nieuwe titel (fictief)").title == "Nieuwe titel (fictief)"
    assert (
        refused(backend, "UPDATE projects SET status = 'in_review' WHERE id = ?", (project.id,))
        == "projects: een gearchiveerd project verandert niet van status"
    )

    backend.projects.set_archived(project.id, False)
    # Archiveren en tegelijk de status wijzigen gaat ook niet.
    assert "gearchiveerd" in refused(
        backend, "UPDATE projects SET status = 'in_review', is_archived = 1 WHERE id = ?", (project.id,)
    )
    assert backend.projects.update(project.id, status="in_review").status == "in_review"

    complete(backend, project.id)  # vanaf ter beoordeling: alleen nog afronden
    backend.projects.set_archived(project.id, True)
    assert not backend.projects.can_reopen(project.id)
    with pytest.raises(ValidationError, match="gearchiveerd"):
        backend.projects.reopen(project.id, "Een reden.")


# ----------------------------------------------------------------------------
# Promptversies
# ----------------------------------------------------------------------------


def version_with_status(backend: Backend, project: Project, status: str) -> PromptVersion:
    """Een promptversie die langs de toegestane weg bij ``status`` is aangekomen."""
    prompt = backend.prompts.create(project.id, f"Prompt ({status})", "een tuin bij nacht")
    version = backend.prompts.versions(prompt.id)[0]
    if status in ("approved", "superseded"):
        backend.prompts.set_status(version.id, "approved")
    if status == "superseded":
        other = backend.prompts.add_version(prompt.id, "een tuin bij dag")
        backend.prompts.set_status(other.id, "approved")
    if status == "rejected":
        backend.prompts.set_status(version.id, "rejected")
    version = backend.prompts.get_version(version.id)
    assert version.status == status
    return version


@pytest.mark.parametrize(("old", "new"), PROMPT_PAIRS)
def test_a_prompt_version_changes_status_only_along_the_allowed_steps(
    backend: Backend, project: Project, old: str, new: str
) -> None:
    version = version_with_status(backend, project, old)
    legal = (old, new) in PROMPT_STEPS
    assert (new in backend.prompts.allowed_statuses(version.id)) == legal
    if legal:
        assert backend.prompts.set_status(version.id, new).status == new
    else:
        with pytest.raises(ValidationError):
            backend.prompts.set_status(version.id, new)
        assert backend.prompts.get_version(version.id).status == old


@pytest.mark.parametrize(("old", "new"), PROMPT_PAIRS)
def test_the_database_refuses_a_prompt_status_change_outside_the_steps(
    backend: Backend, project: Project, old: str, new: str
) -> None:
    version = version_with_status(backend, project, old)
    sql = "UPDATE prompt_versions SET status = ? WHERE id = ?"
    if (old, new) in PROMPT_STEPS | {SUPERSEDE}:
        accepted(backend, sql, (new, version.id))
    else:
        assert refused(backend, sql, (new, version.id)) == "prompt_versions: deze statusovergang is niet toegestaan"


def test_an_approved_version_is_superseded_only_by_approving_another(backend: Backend, project: Project) -> None:
    prompt = backend.prompts.create(project.id, "Omslag", "een meisje met een rode sjaal")
    first = backend.prompts.versions(prompt.id)[0]
    backend.prompts.set_status(first.id, "approved")
    with pytest.raises(ValidationError, match="alleen 'vervangen' doordat je een andere versie"):
        backend.prompts.set_status(first.id, "superseded")
    with pytest.raises(ValidationError, match="Keur die goed; deze wordt dan vervangen"):
        backend.prompts.set_status(first.id, "experimental")

    second = backend.prompts.add_version(prompt.id, "een meisje met een rode sjaal, zachte kleuren")
    backend.prompts.set_status(second.id, "approved")

    assert backend.prompts.get_version(first.id).status == "superseded"
    assert backend.prompts.get(prompt.id).approved_version_no == 2
    for final in (first, version_with_status(backend, project, "rejected")):
        assert backend.prompts.allowed_statuses(final.id) == ()
        with pytest.raises(ValidationError, match="verandert niet meer van status"):
            backend.prompts.set_status(final.id, "approved")


def test_an_old_version_can_come_back_as_a_new_experiment_but_a_copy_of_the_latest_cannot(
    backend: Backend, project: Project
) -> None:
    prompt = backend.prompts.create(project.id, "Omslag", "eerste tekst")
    first = backend.prompts.versions(prompt.id)[0]
    backend.prompts.set_status(first.id, "approved")
    second = backend.prompts.add_version(prompt.id, "tweede tekst")
    backend.prompts.set_status(second.id, "approved")  # de eerste is nu vervangen: een eindstatus

    with pytest.raises(ValidationError, match="identiek aan versie 2"):
        backend.prompts.add_version(prompt.id, "tweede tekst", based_on_version_id=second.id)
    again = backend.prompts.add_version(prompt.id, "eerste tekst", based_on_version_id=first.id)
    assert (again.version_no, again.status, again.based_on_version_no) == (3, "experimental", 1)


def test_the_note_under_a_prompt_status_comes_from_the_backend(backend: Backend, project: Project) -> None:
    # Regressie: het promptscherm had deze uitleg als eigen teksten per status (een bedrijfsregel in
    # een scherm). Nu leidt de backend ze af uit de overgangstabel, met dezelfde zinnen als de weigering.
    versions = {status: version_with_status(backend, project, status) for status in taxonomy.PROMPT_STATUSES}
    notes = {status: backend.prompts.status_note(version.id) for status, version in versions.items()}
    new_version = "Wil je deze versie toch weer gebruiken? Maak er een nieuwe versie van (die begint als experiment)."
    assert notes == {
        "experimental": "",  # hier zijn stappen mogelijk: de knoppen zeggen genoeg
        "approved": (
            "Deze versie is 'Goedgekeurd voor productie'. Wil je een andere versie in productie? "
            "Keur die goed; deze wordt dan vervangen."
        ),
        "superseded": f"'Vervangen' is een eindstatus: de status van deze versie verandert niet meer. {new_version}",
        "rejected": f"'Afgekeurd' is een eindstatus: de status van deze versie verandert niet meer. {new_version}",
    }
    # Uitleg en weigering lopen niet uiteen: de weigering eindigt met dezelfde zin.
    for status, target in (("approved", "rejected"), ("superseded", "approved"), ("rejected", "approved")):
        with pytest.raises(ValidationError) as refusal:
            backend.prompts.set_status(versions[status].id, target)
        assert str(refusal.value).endswith(notes[status].split(". ", 1)[1]), status
    # Op slot: geen uitleg per versie; dan geldt de reden van het slot (die staat al bovenaan).
    complete(backend, project.id)
    assert {backend.prompts.status_note(version.id) for version in versions.values()} == {""}


# ----------------------------------------------------------------------------
# Beelden
# ----------------------------------------------------------------------------


def image_with_status(backend: Backend, project: Project, status: str) -> ImageRecord:
    scene = backend.scenes.create(project.id, f"Scène ({status})")
    image = backend.images.import_generated(project.id, new_png(), "beeld.png", scene_id=scene.id)
    if status != "candidate":
        image = backend.images.set_status(image.id, status)
    assert image.status == status
    return image


@pytest.mark.parametrize(("old", "new"), IMAGE_PAIRS)
def test_an_image_changes_status_along_the_table(backend: Backend, project: Project, old: str, new: str) -> None:
    image = image_with_status(backend, project, old)
    if (old, new) in IMAGE_FREE_STEPS:
        assert new in backend.images.allowed_statuses(image.id)
        assert backend.images.set_status(image.id, new).status == new
        return
    # Van afgekeurd terug: alleen na een nieuwe, positieve beoordeling.
    assert (old, new) in IMAGE_STEPS_AFTER_NEW_REVIEW
    assert new not in backend.images.allowed_statuses(image.id)
    with pytest.raises(ValidationError, match="na een nieuwe beoordeling met het oordeel 'Goedgekeurd'"):
        backend.images.set_status(image.id, new)
    backend.reviews.add_review(image.id, "approved", notes="Bij nader inzien goed.")
    assert new in backend.images.allowed_statuses(image.id)
    assert backend.images.set_status(image.id, new).status == new


def test_a_rejected_image_is_selected_again_only_after_a_new_positive_review(
    backend: Backend, project: Project
) -> None:
    scene = backend.scenes.create(project.id, "De tuin")
    image = backend.images.import_generated(project.id, new_png(), "tuin.png", scene_id=scene.id)
    backend.reviews.add_review(image.id, "approved", notes="Mooi.")  # vóór het afkeuren: telt straks niet
    backend.images.set_status(image.id, "rejected")

    # Zonder nieuwe beoordeling: geweigerd, met de reden in gewone taal.
    with pytest.raises(ValidationError, match="Het kan pas weer kandidaat of gekozen worden na een nieuwe beoordeling"):
        backend.images.set_status(image.id, "selected")
    choices = {choice.status: choice for choice in backend.images.status_choices(image.id)}
    assert set(choices) == {"candidate", "selected"}
    assert not choices["selected"].allowed and "nieuwe beoordeling" in choices["selected"].reason

    # Een nieuwe beoordeling die niet positief is, helpt niet.
    backend.reviews.add_review(image.id, "needs_changes", notes="De sjaal klopt niet.")
    with pytest.raises(ValidationError, match="de laatste beoordeling luidt 'Aanpassen'"):
        backend.images.set_status(image.id, "selected")

    # Een nieuwe, positieve beoordeling: nu mag het weer.
    backend.reviews.add_review(image.id, "approved", notes="Sjaal opnieuw bekeken: klopt.")
    assert set(backend.images.allowed_statuses(image.id)) == {"candidate", "selected"}
    assert backend.images.set_status(image.id, "selected").status == "selected"

    # Opnieuw afgekeurd: de goedkeuring van daarvoor telt niet meer.
    backend.images.set_status(image.id, "rejected")
    with pytest.raises(ValidationError, match="nieuwe beoordeling"):
        backend.images.set_status(image.id, "candidate")


def test_an_image_imported_as_rejected_needs_a_review_after_the_import(backend: Backend, project: Project) -> None:
    image = backend.images.import_generated(project.id, new_png(), "mislukt.png", status="rejected")
    with pytest.raises(ValidationError, match="nieuwe beoordeling"):
        backend.images.set_status(image.id, "candidate")
    backend.reviews.add_review(image.id, "approved", notes="Toch bruikbaar.")
    assert backend.images.set_status(image.id, "candidate").status == "candidate"


def test_the_database_also_keeps_a_rejected_image_out_until_a_new_positive_review(
    backend: Backend, project: Project
) -> None:
    image = image_with_status(backend, project, "candidate")
    backend.reviews.add_review(image.id, "approved", notes="Mooi.")
    backend.images.set_status(image.id, "rejected")
    sql = "UPDATE images SET status = ? WHERE id = ?"
    message = "images: een afgekeurd beeld komt pas terug na een nieuwe, positieve beoordeling"
    for new in ("candidate", "selected"):
        assert refused(backend, sql, (new, image.id)) == message
    backend.reviews.add_review(image.id, "needs_changes", notes="Nog niet.")
    assert refused(backend, sql, ("selected", image.id)) == message
    backend.reviews.add_review(image.id, "approved", notes="Nu wel.")
    accepted(backend, sql, ("selected", image.id))
    assert backend.images.get(image.id).status == "selected"


def test_still_at_most_one_selected_image_per_scene(backend: Backend, project: Project) -> None:
    scene = backend.scenes.create(project.id, "De tuin")
    first = backend.images.import_generated(project.id, new_png(), "een.png", scene_id=scene.id)
    second = backend.images.import_generated(project.id, new_png(), "twee.png", scene_id=scene.id)
    backend.images.set_status(first.id, "selected")
    backend.images.set_status(second.id, "selected")
    assert [backend.images.get(image.id).status for image in (first, second)] == ["candidate", "selected"]
    assert (
        refused(backend, "UPDATE images SET status = 'selected' WHERE id = ?", (first.id,))
        == "images: deze scène heeft al een gekozen beeld"
    )


def test_status_choices_say_why_a_step_is_not_possible(backend: Backend, project: Project) -> None:
    loose = backend.images.import_generated(project.id, new_png(), "los.png")  # zonder scène
    choices = {choice.status: choice for choice in backend.images.status_choices(loose.id)}
    assert choices["rejected"].allowed and not choices["selected"].allowed
    assert choices["selected"].reason == "Koppel het beeld eerst aan een scène voordat je het kiest voor het boek."

    hero = backend.bible.create_entity(project.id, "character", "Noor")
    reference = backend.images.import_reference(project.id, new_png(), "noor.png", entity_ids=[hero.id])
    assert backend.images.status_choices(reference.id) == ()
    with pytest.raises(ValidationError, match="Alleen gegenereerde beelden hebben een status"):
        backend.images.set_status(reference.id, "selected")


def rejected_file_message(image_id: int, use: str, *, archived: bool = False) -> str:
    """De melding als precies dit bestand in het project is afgekeurd (``images.rejected_file_problem``)."""
    where = f"afbeelding #{image_id}, gearchiveerd" if archived else f"afbeelding #{image_id}"
    return (
        f"Precies dit bestand is in dit project afgekeurd ({where}). Het kan pas {use} na een nieuwe "
        f"beoordeling van #{image_id} met het oordeel 'Goedgekeurd'."
    )


IN_BOOK = "voor het boek worden gekozen"
AS_REFERENCE = "als referentie dienen"


def test_a_rejected_picture_does_not_return_through_another_image_with_the_same_file(
    backend: Backend, project: Project
) -> None:
    # Regressie: een afgekeurd plaatje kwam terug in het boek door het te archiveren en hetzelfde
    # bestand opnieuw te importeren als "gekozen", of door het in een andere scène te importeren, of
    # als nieuwe referentie. Hetzelfde bestand is hetzelfde plaatje: het komt pas terug na een nieuwe,
    # positieve beoordeling van het afgekeurde beeld zelf.
    garden = backend.scenes.create(project.id, "De tuin")
    forest = backend.scenes.create(project.id, "Het bos")
    hero = backend.bible.create_entity(project.id, "character", "Noor")
    data = new_png()
    original = backend.images.import_generated(project.id, data, "tuin.png", scene_id=garden.id)
    backend.reviews.add_review(original.id, "approved", notes="Eerst goed gevonden.")  # vóór het afkeuren
    backend.images.set_status(original.id, "rejected")
    before = database_state(backend)

    attempts = {
        "andere scène, gekozen": (
            lambda: backend.images.import_generated(project.id, data, "bos.png", scene_id=forest.id, status="selected"),
            IN_BOOK,
        ),
        "nieuwe referentie": (
            lambda: backend.images.import_reference(project.id, data, "noor.png", entity_ids=[hero.id]),
            AS_REFERENCE,
        ),
        "referentie van het afgekeurde beeld": (
            lambda: backend.images.add_reference_from(original.id, [hero.id]),
            AS_REFERENCE,
        ),
    }
    for name, (attempt, use) in attempts.items():
        with pytest.raises(ValidationError) as refusal:
            attempt()
        assert str(refusal.value) == rejected_file_message(original.id, use), name
        assert database_state(backend) == before, name  # niets vastgelegd, ook geen logregel
    assert backend.images.reference_copy_problem(original.id) == rejected_file_message(original.id, AS_REFERENCE)

    # Archiveren verandert daar niets aan: het afgekeurde beeld telt nog steeds mee.
    backend.images.set_archived(original.id, True)
    with pytest.raises(ValidationError) as refusal:
        backend.images.import_generated(project.id, data, "tuin.png", scene_id=garden.id, status="selected")
    assert str(refusal.value) == rejected_file_message(original.id, IN_BOOK, archived=True)

    # Als kandidaat importeren mag wel (zo kan het opnieuw worden bekeken), maar kiezen niet: ook niet
    # na een goedkeuring van die kopie, en ook niet na verhuizen naar een andere scène.
    copy = backend.images.import_generated(project.id, data, "bos.png", scene_id=forest.id)
    assert copy.status == "candidate" and copy.sha256 == original.sha256
    backend.reviews.add_review(copy.id, "approved", notes="De kopie lijkt goed.")
    copy = backend.images.update_provenance(
        copy.id, scene_id=garden.id, prompt_version_id=None, generator="", generation_settings={}
    )
    choices = {choice.status: choice for choice in backend.images.status_choices(copy.id)}
    assert choices["rejected"].allowed and not choices["selected"].allowed
    assert choices["selected"].reason == rejected_file_message(original.id, IN_BOOK, archived=True)
    with pytest.raises(ValidationError, match=re.escape(f"(afbeelding #{original.id}, gearchiveerd)")):
        backend.images.set_status(copy.id, "selected")
    assert backend.images.get(copy.id).status == "candidate"

    # Ook een nieuwe beoordeling van het afgekeurde beeld die niet positief is, helpt niet.
    backend.reviews.add_review(original.id, "needs_changes", notes="Nog steeds niet goed.")
    assert backend.images.allowed_statuses(copy.id) == ("rejected",)

    # Een nieuwe, positieve beoordeling van het afgekeurde beeld zelf: nu mag het overal weer.
    backend.reviews.add_review(original.id, "approved", notes="Bij nader inzien goed.")
    assert backend.images.reference_copy_problem(copy.id) == ""
    assert backend.images.set_status(copy.id, "selected").status == "selected"
    reference = backend.images.add_reference_from(copy.id, [hero.id])
    assert (reference.kind, reference.sha256, reference.entity_ids) == ("reference", original.sha256, (hero.id,))
    assert backend.images.get(original.id).status == "rejected"  # het afgekeurde beeld zelf blijft afgekeurd
    assert backend.check_integrity() == []


def test_the_file_rule_is_per_project_and_does_not_change_what_was_chosen_before(backend: Backend) -> None:
    first = backend.projects.create("Project A (fictief)")
    second = backend.projects.create("Project B (fictief)")
    garden = backend.scenes.create(first.id, "De tuin")
    forest = backend.scenes.create(first.id, "Het bos")
    data = new_png()
    chosen = backend.images.import_generated(first.id, data, "bos.png", scene_id=forest.id, status="selected")
    original = backend.images.import_generated(first.id, data, "tuin.png", scene_id=garden.id)

    backend.images.set_status(original.id, "rejected")

    # Wat al gekozen was, blijft gekozen: niets verandert stilletjes. Opnieuw kiezen na terugzetten
    # naar kandidaat mag pas na een nieuwe, positieve beoordeling van het afgekeurde beeld.
    assert backend.images.get(chosen.id).status == "selected"
    backend.images.set_status(chosen.id, "candidate")
    with pytest.raises(ValidationError, match=re.escape(f"(afbeelding #{original.id})")):
        backend.images.set_status(chosen.id, "selected")
    # Een ander project heeft zijn eigen beoordelingen: daar telt de afkeuring in A niet.
    elsewhere = backend.scenes.create(second.id, "Het strand")
    image = backend.images.import_generated(second.id, data, "strand.png", scene_id=elsewhere.id, status="selected")
    assert image.status == "selected"
    assert backend.images.import_reference(second.id, data, "ref.png").kind == "reference"


def test_the_database_also_keeps_a_rejected_file_out_of_the_book_and_the_references(
    backend: Backend, project: Project
) -> None:
    garden = backend.scenes.create(project.id, "De tuin")
    forest = backend.scenes.create(project.id, "Het bos")
    data = new_png()
    original = backend.images.import_generated(project.id, data, "tuin.png", scene_id=garden.id)
    backend.images.set_status(original.id, "rejected")
    copy = backend.images.import_generated(project.id, data, "bos.png", scene_id=forest.id)
    message = (
        "images: precies dit bestand is in dit project afgekeurd; het komt pas terug na een nieuwe, positieve"
        " beoordeling"
    )
    insert = (
        "INSERT INTO images (project_id, kind, sha256, file_ext, mime_type, byte_size, width, height, scene_id,"
        " scene_version_id, status, created_at) VALUES (?, ?, ?, 'png', 'image/png', 1, 1, 1, ?, ?, ?, ?)"
    )
    scene_version_id = backend.scenes.get(forest.id).version_id
    select_copy = ("UPDATE images SET status = 'selected' WHERE id = ?", (copy.id,))
    new_selected = (insert, (project.id, "generated", original.sha256, forest.id, scene_version_id, "selected", NOW))
    new_reference = (insert, (project.id, "reference", original.sha256, None, None, None, NOW))
    for sql, params in (select_copy, new_selected, new_reference):
        assert refused(backend, sql, params) == message, params
    # Als kandidaat mag het plaatje er wel bij, om opnieuw te bekijken.
    accepted(backend, insert, (project.id, "generated", original.sha256, None, None, "candidate", NOW))
    # Een goedkeuring van de kopie telt niet; een nieuwe, positieve beoordeling van het afgekeurde beeld wel.
    backend.reviews.add_review(copy.id, "approved", notes="De kopie.")
    assert refused(backend, *select_copy) == message
    backend.reviews.add_review(original.id, "approved", notes="Bij nader inzien goed.")
    accepted(backend, *select_copy)
    accepted(backend, *new_reference)


# ============================================================================
# 4. Een afgerond of gearchiveerd project is alleen-lezen voor de inhoud
# ============================================================================


def filled_project(backend: Backend, title: str = "Afgerond boek (fictief)"):
    project = backend.projects.create(title)
    hero = backend.bible.create_entity(project.id, "character", "Noor", {"hair": "zwarte krullen"})
    backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Noor", "child_age": 5})
    scene = backend.scenes.create(project.id, "De tuin", "Noor zoekt de ster.", "Tuin bij nacht", [hero.id])
    second = backend.scenes.create(project.id, "Het bos", "Noor loopt het bos in.", "Donker bos", [hero.id])
    prompt = backend.prompts.create(project.id, "Tuin", "een tuin bij nacht, aquarel", scene_id=scene.id)
    version = backend.prompts.versions(prompt.id)[0]
    image = backend.images.import_generated(
        project.id, new_png(), "tuin.png", scene_id=scene.id, prompt_version_id=version.id
    )
    reference = backend.images.import_reference(project.id, new_png(), "noor.png", entity_ids=[hero.id])
    backend.books.save_layout(project.id, {"title": "Noor en de ster"})
    return project, hero, scene, second, prompt, version, image, reference


def content_writes(backend: Backend, project_id: int, hero, scene, second, prompt, version, image, reference):
    """Elke schrijvende bewerking op de inhoud, met geldige invoer (bij een open project lukt elk ervan)."""
    return {
        "bible.create_entity": lambda: backend.bible.create_entity(project_id, "character", "Vos"),
        "bible.update_entity": lambda: backend.bible.update_entity(hero.id, "Noor", {"hair": "korte krullen"}),
        "bible.save_singleton": lambda: backend.bible.save_singleton(project_id, "personalization", {"child_age": 6}),
        "bible.restore": lambda: backend.bible.restore(hero.id, 1),
        "scenes.create": lambda: backend.scenes.create(project_id, "Het strand"),
        "scenes.update": lambda: backend.scenes.update(scene.id, "De tuin", "Andere tekst.", "Tuin", [hero.id]),
        "scenes.restore": lambda: backend.scenes.restore(scene.id, 1),
        "scenes.move": lambda: backend.scenes.move(second.id, -1),
        "scenes.reorder": lambda: backend.scenes.reorder(
            project_id, [item.id for item in reversed(backend.scenes.list(project_id))]
        ),
        "prompts.create": lambda: backend.prompts.create(project_id, "Bos", "een donker bos"),
        "prompts.add_version": lambda: backend.prompts.add_version(prompt.id, "een tuin bij dag, aquarel"),
        "prompts.set_status": lambda: backend.prompts.set_status(version.id, "approved"),
        "prompts.update_details": lambda: backend.prompts.update_details(
            prompt.id, name="Tuin bij nacht", purpose="illustration", scene_id=scene.id
        ),
        "images.import_generated": lambda: backend.images.import_generated(project_id, new_png(), "nieuw.png"),
        "images.import_reference": lambda: backend.images.import_reference(project_id, new_png(), "ref.png"),
        "images.add_reference_from": lambda: backend.images.add_reference_from(image.id, [hero.id]),
        "images.update_details": lambda: backend.images.update_details(image.id, title="Tuin", notes="Nieuw."),
        "images.set_entities": lambda: backend.images.set_entities(reference.id, []),
        "images.update_provenance": lambda: backend.images.update_provenance(
            image.id, scene_id=second.id, prompt_version_id=None, generator="eigen generator", generation_settings={}
        ),
        "images.set_status (kiezen)": lambda: backend.images.set_status(image.id, "selected"),
        "images.set_status (afkeuren)": lambda: backend.images.set_status(image.id, "rejected"),
        # Archiveren als laatste: daarna zijn de onderdelen niet meer te gebruiken.
        "bible.set_archived": lambda: backend.bible.set_archived(hero.id, True),
        "scenes.set_archived": lambda: backend.scenes.set_archived(second.id, True),
        "prompts.set_archived": lambda: backend.prompts.set_archived(prompt.id, True),
        "images.set_archived": lambda: backend.images.set_archived(image.id, True),
    }


def database_state(backend: Backend) -> dict[str, list[tuple]]:
    with closing(raw(backend)) as conn:
        tables = [
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")
        ]
        return {name: conn.execute(f"SELECT rowid, * FROM {name} ORDER BY rowid").fetchall() for name in tables}


def test_a_completed_project_refuses_content_writes_until_it_is_reopened(backend: Backend) -> None:
    project, hero, scene, second, prompt, version, image, reference = filled_project(backend)
    complete(backend, project.id)
    writes = content_writes(backend, project.id, hero, scene, second, prompt, version, image, reference)
    before = database_state(backend)

    for name, write in writes.items():
        with pytest.raises(ValidationError, match="Dit project is afgerond; de inhoud kan niet meer worden gewijzigd"):
            write()
        assert database_state(backend) == before, name  # niets veranderd, ook geen logregel
    # De opmaak. Aangescherpt (exportpoort): books.py meldt het nu zelf in gewone taal (require_editable),
    # in plaats van dat pas de database het weigert.
    with pytest.raises(ValidationError, match="Dit project is afgerond; de inhoud kan niet meer worden gewijzigd"):
        backend.books.save_layout(project.id, {"title": "Een andere titel"})
    assert database_state(backend) == before
    assert backend.projects.edit_lock(project.id).startswith("Dit project is afgerond")

    # Wel: lezen, beoordelen, fouten afhandelen, snapshots, exports vastleggen en teruglezen, back-ups.
    backend.reviews.add_review(image.id, "approved", notes="Eindcontrole.")
    issue = backend.reviews.add_issue(image.id, "clothing", "low", "De sjaal is iets te blauw.")
    backend.reviews.set_issue_status(issue.id, "wont_fix", resolution_note="Geaccepteerd voor deze druk.")
    assert backend.snapshots.create(project.id, "Eindversie").version_no == 1
    # Exporteren blijft mogelijk: de exportpoort zit niet op slot (de inhoud ligt dan juist vast).
    # Aangepast (exportpoort, audit 18-12-2026, bevinding O1): zelfgemaakte bestanden vastleggen met
    # record_export kan niet meer. Dit boek is niet compleet, dus de kern houdt de poging tegen en legt
    # haar vast. Een geslaagde export van een afgerond project, en het teruglezen ervan, staan in
    # tests/test_integrity_export.py.
    interior = b"%PDF-1.4\n% binnenwerk (fictief)\n%%EOF\n"
    cover = b"%PDF-1.4\n% omslag (fictief)\n%%EOF\n"
    attempt = backend.books.begin_export(project.id, actor="Tester")
    with pytest.raises(ValidationError, match="tegengehouden"):
        backend.books.complete_export(
            attempt,
            interior_pdf=interior,
            cover_pdf=cover,
            manifest={},
            check_report=[],
            layout_version_id=None,
            print_spec_version_id=None,
        )
    assert backend.books.get_export_attempt(attempt.id).status == "blocked"
    assert backend.books.list_exports(project.id) == []
    assert backend.projects.update(project.id, title="Tweede titel (fictief)").title == "Tweede titel (fictief)"
    assert backend.create_backup().ok
    assert backend.projects.stats(project.id).scenes == 2
    assert backend.check_integrity() == []

    backend.projects.reopen(project.id, "De klant wil nog een scène.")
    assert backend.projects.edit_lock(project.id) == ""
    parts = (hero, scene, second, prompt, version, image, reference)
    for name, write in content_writes(backend, project.id, *parts).items():
        if name in ("images.set_status (afkeuren)", "images.set_archived"):
            continue  # zou het gekozen beeld weer weghalen; kiezen hierboven is genoeg
        write()
    assert backend.books.save_layout(project.id, {"title": "Een andere titel"}).version_no == 2
    assert backend.images.get(image.id).status == "selected"
    assert backend.check_integrity() == []


def test_an_archived_project_is_read_only_for_content_too(backend: Backend) -> None:
    project, hero, scene, second, prompt, version, image, reference = filled_project(backend, "Gearchiveerd (fictief)")
    backend.projects.set_archived(project.id, True)
    before = database_state(backend)
    parts = (hero, scene, second, prompt, version, image, reference)
    for name, write in content_writes(backend, project.id, *parts).items():
        with pytest.raises(ValidationError, match="Dit project is gearchiveerd"):
            write()
        assert database_state(backend) == before, name
    backend.reviews.add_review(image.id, "needs_changes", notes="Beoordelen mag wel.")
    backend.projects.set_archived(project.id, False)
    assert backend.scenes.create(project.id, "Het strand").position == 3


@pytest.mark.parametrize("lock", ["completed", "archived"])
def test_a_locked_project_offers_no_steps_and_says_why(backend: Backend, lock: str) -> None:
    """Wat een scherm aanbiedt, volgt het slot: elke stap is "kan niet", met de reden van het slot."""
    project, hero, _scene, _second, _prompt, version, image, _reference = filled_project(backend)
    if lock == "completed":
        complete(backend, project.id)
    else:
        backend.projects.set_archived(project.id, True)
    reason = backend.projects.edit_lock(project.id)
    assert reason.startswith("Dit project is afgerond" if lock == "completed" else "Dit project is gearchiveerd")

    choices = backend.images.status_choices(image.id)
    assert {choice.status for choice in choices} == {"selected", "rejected"}  # het beeld is kandidaat
    assert [(choice.allowed, choice.reason) for choice in choices] == [(False, reason)] * len(choices)
    assert backend.images.allowed_statuses(image.id) == ()
    assert backend.images.reference_copy_problem(image.id) == reason
    assert backend.prompts.allowed_statuses(version.id) == ()
    for status in ("selected", "rejected"):
        with pytest.raises(ValidationError, match=re.escape(reason)):
            backend.images.set_status(image.id, status)
    with pytest.raises(ValidationError, match=re.escape(reason)):
        backend.images.add_reference_from(image.id, [hero.id])


def test_the_database_refuses_content_changes_of_a_locked_project_also_outside_the_services(backend: Backend) -> None:
    project, hero, scene, _second, prompt, version, image, reference = filled_project(backend)
    friend = backend.bible.create_entity(project.id, "character", "Vos")
    complete(backend, project.id)
    pid = project.id
    statements: list[tuple[str, tuple]] = [
        ("INSERT INTO bible_entities (project_id, kind, created_at) VALUES (?, 'character', ?)", (pid, NOW)),
        ("UPDATE bible_entities SET is_archived = 1 WHERE id = ?", (hero.id,)),
        (
            (
                "INSERT INTO bible_entity_versions (entity_id, version_no, name, data, created_at)"
                " VALUES (?, 9, 'Noor', '{}', ?)"
            ),
            (hero.id, NOW),
        ),
        ("INSERT INTO scenes (project_id, position, created_at) VALUES (?, 9, ?)", (pid, NOW)),
        ("UPDATE scenes SET position = 9 WHERE id = ?", (scene.id,)),
        (
            "INSERT INTO scene_versions (scene_id, version_no, title, created_at) VALUES (?, 9, 'Nieuw', ?)",
            (scene.id, NOW),
        ),
        (
            "INSERT INTO scene_version_entities (scene_version_id, entity_id) VALUES (?, ?)",
            (scene.version_id, friend.id),
        ),
        ("INSERT INTO prompts (project_id, name, created_at) VALUES (?, 'Nieuw', ?)", (pid, NOW)),
        ("UPDATE prompts SET name = 'Anders' WHERE id = ?", (prompt.id,)),
        (
            "INSERT INTO prompt_versions (prompt_id, version_no, text, created_at) VALUES (?, 9, 'nieuwe tekst', ?)",
            (prompt.id, NOW),
        ),
        ("UPDATE prompt_versions SET status = 'approved' WHERE id = ?", (version.id,)),
        (
            (
                "INSERT INTO images (project_id, kind, sha256, file_ext, mime_type, byte_size, width, height,"
                " created_at) VALUES (?, 'reference', ?, 'png', 'image/png', 1, 1, 1, ?)"
            ),
            (pid, "cd" * 32, NOW),
        ),
        ("UPDATE images SET status = 'selected' WHERE id = ?", (image.id,)),
        ("UPDATE images SET title = 'Anders' WHERE id = ?", (reference.id,)),
        ("INSERT INTO image_entities (image_id, entity_id) VALUES (?, ?)", (reference.id, friend.id)),
        ("UPDATE image_entities SET entity_id = ? WHERE image_id = ?", (friend.id, reference.id)),
        (
            "INSERT INTO book_layout_versions (project_id, version_no, data, created_at) VALUES (?, 9, '{}', ?)",
            (pid, NOW),
        ),
    ]
    before = database_state(backend)
    for sql, params in statements:
        assert LOCKED_BY_DATABASE in refused(backend, sql, params), sql
    assert database_state(backend) == before

    # Wat bewust niet op slot zit, lukt ook buiten de services om.
    accepted(backend, "UPDATE projects SET title = 'Nieuwe titel' WHERE id = ?", (pid,))
    accepted(
        backend,
        "INSERT INTO reviews (image_id, verdict, created_at) VALUES (?, 'approved', ?)",
        (image.id, NOW),
    )


# ============================================================================
# Migratie 0004
# ============================================================================


def test_migration_0004_adds_only_triggers() -> None:
    migration = db_module.load_migrations()[3]
    assert migration.name == "0004_status_rules.sql"
    statements = [re.sub(r"--[^\n]*\n", "", statement).strip() for statement in db_module.split_sql(migration.sql)]
    names = [re.match(r"CREATE TRIGGER (\w+) BEFORE (INSERT|UPDATE) ON (\w+)", statement) for statement in statements]
    # Elke opdracht is een trigger vóór INSERT of UPDATE. Geen DELETE-trigger: die betekent in dit
    # schema "geschiedenis, hier gaat nooit iets weg" (zie test_integrity_db.py).
    assert all(names), [statement[:60] for statement, name in zip(statements, names, strict=True) if not name]
    locked_tables = {name.group(3) for name in names if name.group(1).endswith(("_locked_insert", "_locked_update"))}
    assert locked_tables == {
        "bible_entities",
        "bible_entity_versions",
        "scenes",
        "scene_versions",
        "scene_version_entities",
        "prompts",
        "prompt_versions",
        "images",
        "image_entities",
        "book_layout_versions",
    }


def test_migration_0004_applies_to_a_database_with_data_without_touching_it(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Een bestaande database (schema 3) met rijen die de nieuwe regels al schenden: die blijven staan."""
    migrations = db_module.load_migrations()
    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations[:3])
    old = Backend(data_dir)
    assert old.db.schema_version() == 3
    project, hero, scene, _second, prompt, version, image, _reference = filled_project(old)
    entity = old.bible.get_singleton(project.id, "personalization")
    backend_of_other = old.projects.create("Ander project (fictief)")
    # Zo lek was schema 3: deze opdrachten lukten nog buiten de services om.
    with closing(raw(old)) as conn:
        conn.execute("UPDATE projects SET status = 'completed' WHERE id = ?", (project.id,))  # van concept direct af
        conn.execute("UPDATE images SET status = 'rejected' WHERE id = ?", (image.id,))
        conn.execute("UPDATE prompt_versions SET status = 'rejected' WHERE id = ?", (version.id,))
        conn.execute("UPDATE prompt_versions SET status = 'experimental' WHERE id = ?", (version.id,))
        conn.execute(
            "INSERT INTO bible_entity_versions (entity_id, version_no, name, data, created_at) VALUES (?, 2, ?, ?, ?)",
            (entity.id, entity.name, json.dumps({"child_age": 6.5}), NOW),
        )
    before = database_state(old)

    # Tot en met 0004: deze test gaat over 0004. Aangepast toen migratie 0005 (de exportpoort) erbij
    # kwam; die heeft een eigen test van dezelfde soort in tests/test_integrity_export.py.
    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations[:4])
    new = Backend(data_dir)

    assert new.db.schema_version() == 4
    assert (data_dir / "kinderboek.voor-migratie-0004.db").is_file()
    after = database_state(new)
    assert [row[1] for row in after.pop("schema_migrations")] == [1, 2, 3, 4]
    assert len(before.pop("schema_migrations")) == 3
    assert after == before  # geen rij gewijzigd of verdwenen, ook de scheve niet
    assert new.check_integrity() == []

    # Vanaf nu gelden de regels, ook voor de oude rijen.
    assert new.projects.get(project.id).status == "completed"
    with pytest.raises(ValidationError, match="afgerond"):
        new.scenes.update(scene.id, "De tuin", "Nieuwe tekst.", "Tuin", [hero.id])
    assert LOCKED_BY_DATABASE in refused(new, "UPDATE prompts SET name = 'Anders' WHERE id = ?", (prompt.id,))
    new.projects.reopen(project.id, "Oude gegevens nakijken.")
    # Versie 2 (6,5 jaar) is de huidige versie: die "terugzetten" verandert niets en is dus geen fout
    # (eerder gaf dit wel een fout, omdat de regels van nu vóór de vergelijking werden getoetst).
    assert new.bible.restore(entity.id, 2).version_no == 2
    new.bible.save_singleton(project.id, "personalization", {"child_age": 6})  # versie 3
    with pytest.raises(ValidationError, match="Versie 2 kan niet worden hersteld"):
        new.bible.restore(entity.id, 2)
    assert (
        refused(new, "UPDATE projects SET status = 'completed' WHERE id = ?", (backend_of_other.id,))
        == "projects: deze statusovergang is niet toegestaan"
    )
    with pytest.raises(ValidationError, match="nieuwe beoordeling"):
        new.images.set_status(image.id, "candidate")


# ============================================================================
# Hulp voor schermen: wat mag nu?
# ============================================================================


def test_screens_can_ask_which_steps_are_possible(backend: Backend) -> None:
    """Schermen kennen de regels niet zelf; ze vragen de backend wat er nu mag."""
    project = backend.projects.create("Keuzes (fictief)")
    checks: list[tuple[Callable[[], object], object]] = [
        (lambda: backend.projects.allowed_statuses(project.id), ("in_production",)),
        (lambda: backend.projects.can_reopen(project.id), False),
        (lambda: backend.projects.edit_lock(project.id), ""),
    ]
    for ask, expected in checks:
        assert ask() == expected
    version = version_with_status(backend, project, "experimental")
    assert backend.prompts.allowed_statuses(version.id) == ("approved", "rejected")
    complete(backend, project.id)
    assert backend.projects.can_reopen(project.id)
    assert backend.prompts.allowed_statuses(version.id) == ()  # op slot: geen stappen
