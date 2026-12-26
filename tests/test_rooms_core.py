"""Tests voor de kamerplaten: de vaste kamers van het huis (core/rooms.py; Standaard V2 deel 3, ontwerp §17.5).

Elke plaat is hier een klein proefbeeld in één kleur, en alle namen zijn fictief. De tests tonen aan dat het
bewaren, vrijgeven en nameten van een kamerplaat klopt. Of een echte plaat mooi genoeg is, zeggen ze niet: dat is
nog onbewezen productkwaliteit.
"""

from __future__ import annotations

import dataclasses
import itertools
import json
import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from helpers import jpeg_bytes, png_bytes

from kinderboek.core import Backend, NotFoundError, Project, ValidationError
from kinderboek.core import rooms as rooms_module
from kinderboek.core.canonical import sha256_bytes
from kinderboek.core.db import utc_now
from kinderboek.core.models import Event, event_from_row
from kinderboek.core.rooms import RoomPlate, RoomPlateService, room_plate_key

HUMAN = "Tester"  # een fictieve medewerker
ENGINE = "engine:test-runner"
SOURCE = "Aangeleverd door de eigenaar (proefbestand)"
WHOLE = "LIVING-ROOM-WHOLE-DAY"


def plate_png(color: str | tuple[int, int, int] = "navy", size: tuple[int, int] = (128, 64)) -> bytes:
    """Een proefplaat: een effen vlak, twee keer zo breed als hoog."""
    return png_bytes(color, size=size)


def add_plate(
    backend: Backend, data: object = None, *, room: str = "living_room", view: str = "whole", light: str = "day",
    **changes: object,
) -> RoomPlate:
    """Importeer een kamerplaat zoals een mens dat doet; ``changes`` past één gegeven aan."""
    options: dict = {"filename": "kamer.png", "source_note": SOURCE, "imported_by": HUMAN, **changes}
    return backend.rooms.import_plate(room, view, light, plate_png() if data is None else data, **options)


def release(backend: Backend, plate: RoomPlate) -> RoomPlate:
    return backend.rooms.release_plate(plate.id, released_by=HUMAN)


def brand_events(backend: Backend) -> list[Event]:
    """Het logboek zonder project (kamerplaten en masters), het oudste eerst."""
    with backend.db.read() as conn:
        rows = conn.execute("SELECT * FROM events WHERE project_id IS NULL ORDER BY id").fetchall()
    return [event_from_row(row) for row in rows]


def recorded(backend: Backend) -> tuple[list[tuple], ...]:
    """Alles wat een kamerplaat kan raken: de platen, de masters en het hele logboek."""
    with backend.db.read() as conn:
        return tuple(
            [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY id")]
            for table in ("room_plates", "brand_masters", "events")
        )


class _Rollback(Exception):
    """Om een geslaagde proef-SQL weer terug te draaien."""


def refusal_of_database(backend: Backend, sql: str, params: tuple) -> str:
    """Waarom de database deze SQL weigert ('' = ze neemt hem aan). De wijziging wordt hoe dan ook teruggedraaid."""
    try:
        with backend.db.write() as conn:
            conn.execute(sql, params)
            raise _Rollback
    except _Rollback:
        return ""
    except sqlite3.IntegrityError as exc:
        return str(exc)


INSERT_PLATE = (
    "INSERT INTO room_plates (plate_key, room, view, light, version_no, sha256, file_ext, mime_type, byte_size,"
    " width, height, source_note, imported_by, imported_at)"
    " VALUES (?, ?, ?, ?, ?, ?, 'png', 'image/png', 1, 2, 1, 'proef', ?, ?)"
)
INSERT_MASTER = (
    "INSERT INTO brand_masters (master_key, role, version_no, sha256, file_ext, mime_type, byte_size, width, height,"
    " source_note, imported_by, imported_at) VALUES (?, 'style_master', 1, ?, 'png', 'image/png', 1, 2, 1, 'proef',"
    " ?, ?)"
)


# ----------------------------------------------------------------------------
# De sleutel van een kamerplaat
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("parts", "key"),
    [
        (("living_room", "whole"), "LIVING-ROOM-WHOLE-DAY"),
        (("living_room", "whole", "day"), "LIVING-ROOM-WHOLE-DAY"),
        (("living_room", "whole", "evening"), "LIVING-ROOM-WHOLE-EVENING"),
        (("kitchen", "table", "day"), "KITCHEN-TABLE-DAY"),
        (("child_room_2", "bed_2", "evening"), "CHILD-ROOM-2-BED-2-EVENING"),
        (("none", "paper", "day"), "NONE-PAPER-DAY"),  # een beeld zonder kamer: alleen een naam, nooit een plaat
        (("mock_living_room", "whole", "day"), "MOCK-LIVING-ROOM-WHOLE-DAY"),  # de naam van een proefkamer
        (("a" * 56, "bcd", "day"), "A" * 56 + "-BCD-DAY"),  # precies 64 tekens
    ],
    ids=["zonder_stand", "dag", "avond", "keuken", "cijfers", "geen_kamer", "proefkamer", "langste"],
)
def test_room_plate_key(parts: tuple, key: str) -> None:
    assert room_plate_key(*parts) == key


@pytest.mark.parametrize(
    ("room", "view", "light", "message"),
    [
        *(
            pytest.param(value, "whole", "day", "De kamer heeft niet de goede vorm", id=f"kamer_{name}")
            for name, value in {
                "hoofdletter": "Living_room", "spatie": "living room", "streepje": "living-room", "cijfer": "2_rooms",
                "dubbel": "living__room", "vooraan": "_living", "achteraan": "living_", "leeg": "",
                "regeleinde": "kitchen\n", "accent": "chambre_à", "none": None, "getal": 3, "lijst": ["living_room"],
            }.items()
        ),
        pytest.param("living_room", "Whole", "day", "De kijkhoek heeft niet de goede vorm", id="kijkhoek_hoofdletter"),
        pytest.param("living_room", "", "day", "De kijkhoek heeft niet de goede vorm", id="kijkhoek_leeg"),
        pytest.param("living_room", None, "day", "De kijkhoek heeft niet de goede vorm", id="kijkhoek_none"),
        *(
            pytest.param(
                "living_room", "whole", value,
                r"Ongeldige waarde voor de stand van de kamerplaat \(day of evening\)", id=f"stand_{name}",
            )
            for name, value in {
                "nacht": "night", "hoofdletter": "Day", "leeg": "", "none": None, "waar": True, "lijst": ["day"],
                "enorm": 10**5000,
            }.items()
        ),
        pytest.param(
            "a" * 56, "bcde", "day", "samen te lang: de sleutel wordt 65 tekens en mag er hooguit 64 hebben", id="lang"
        ),
    ],
)
def test_room_plate_key_refuses_other_names(room: object, view: object, light: object, message: str) -> None:
    with pytest.raises(ValidationError, match=message) as refused:
        room_plate_key(room, view, light)  # type: ignore[arg-type]
    assert len(str(refused.value)) < 300


def test_only_the_border_between_room_and_view_gets_lost_in_a_key() -> None:
    """Twee verschillende platen krijgen alleen dezelfde sleutel als hun namen achter elkaar precies gelijk zijn
    (``living`` + ``room_whole`` en ``living_room`` + ``whole``). Dat geval weigert ``import_plate``, zie hieronder."""
    names = ["a", "b", "a_b", "b_a", "a_day", "day", "day_a", "a_evening", "a_2", "a_2_b", "a2"]
    plates = list(itertools.product(names, names, ("day", "evening")))
    joined = {(f"{room}_{view}", light) for room, view, light in plates}
    seen: dict[str, tuple[str, str]] = {}
    for room, view, light in plates:
        parts = (f"{room}_{view}", light)
        assert seen.setdefault(room_plate_key(room, view, light), parts) == parts
    assert len(seen) == len(joined) < len(plates)  # het geval komt hier echt voor


# ----------------------------------------------------------------------------
# Importeren, vrijgeven en intrekken
# ----------------------------------------------------------------------------


def test_import_release_retire_flow(backend: Backend) -> None:
    data = plate_png("navy", size=(200, 100))
    plate = add_plate(
        backend, data, filename="C:\\map\\van\\iemand\\woonkamer.png", source_note=f"  {SOURCE} ",
        imported_by=f" {HUMAN} ", rights_note="Eigen werk van het merk (fictief)", note="eerste proef",
    )
    assert plate == RoomPlate(
        id=plate.id,
        plate_key=WHOLE,
        room="living_room",
        view="whole",
        light="day",
        version_no=1,
        sha256=sha256_bytes(data),
        file_ext="png",
        mime_type="image/png",
        byte_size=len(data),
        width=200,
        height=100,
        original_filename="woonkamer.png",  # nooit een pad van de computer van de gebruiker
        properties={"color_mode": "RGB", "has_icc": False, "ratio": 2.0, "print_ppi": 11.8},
        source_note=SOURCE,
        rights_note="Eigen werk van het merk (fictief)",
        status="imported",
        imported_by=HUMAN,
        imported_at=plate.imported_at,
        released_by="",
        released_at=None,
        retired_by="",
        retired_at=None,
        note="eerste proef",
    )
    rooms = backend.rooms
    assert rooms.get_plate(plate.id) == plate and rooms.plates() == [plate]
    # Importeren is nog niet vrijgeven: de engine krijgt haar nog niet.
    assert rooms.released_plate(WHOLE) is None and rooms.released_plates() == {}

    released = rooms.release_plate(plate.id, released_by=HUMAN, note="Goedgekeurd door de eigenaar")
    assert (released.status, released.released_by, released.note) == ("released", HUMAN, "Goedgekeurd door de eigenaar")
    assert released.released_at is not None and released.retired_at is None
    assert rooms.released_plate(WHOLE) == released and rooms.released_plates() == {WHOLE: released}
    assert rooms.plate_bytes(released) == data
    before = recorded(backend)
    assert rooms.release_plate(plate.id, released_by="Iemand anders", note="nog eens") == released  # niets verandert
    assert recorded(backend) == before

    retired = rooms.retire_plate(plate.id, retired_by=HUMAN)
    assert (retired.status, retired.retired_by, retired.released_by) == ("retired", HUMAN, HUMAN)
    assert retired.retired_at is not None and retired.note == "Goedgekeurd door de eigenaar"  # geen nieuwe notitie
    assert rooms.released_plate(WHOLE) is None and rooms.released_plates() == {}
    before = recorded(backend)
    assert rooms.retire_plate(plate.id, retired_by="Iemand anders", note="nog eens") == retired
    assert recorded(backend) == before
    with pytest.raises(ValidationError, match="Een kamerplaat met de status 'Ingetrokken' verandert niet meer"):
        rooms.release_plate(plate.id, released_by=HUMAN)  # ingetrokken komt niet terug
    assert rooms.plate_bytes(retired) == data  # maar blijft bewaard
    assert rooms.plates(plate_key=WHOLE) == [retired]

    # Een plaat die nooit is vrijgegeven, kan ook worden ingetrokken.
    unused = add_plate(backend, plate_png("teal"))
    assert rooms.retire_plate(unused.id, retired_by=HUMAN, note="Toch niet").note == "Toch niet"

    assert [(e.action, e.subject_type, e.subject_id, e.actor, e.details) for e in brand_events(backend)] == [
        (
            "room_plate.imported", "room_plate", plate.id, HUMAN,
            {
                "plate_key": WHOLE, "room": "living_room", "view": "whole", "light": "day", "version_no": 1,
                "sha256": plate.sha256, "width": 200, "height": 100, "ratio": 2.0, "print_ppi": 11.8,
                "note": "eerste proef",
            },
        ),
        (
            "room_plate.released", "room_plate", plate.id, HUMAN,
            {
                "plate_key": WHOLE, "version_no": 1, "sha256": plate.sha256, "print_ppi": 11.8,
                "replaces_plate_id": None, "note": "Goedgekeurd door de eigenaar",
            },
        ),
        ("room_plate.retired", "room_plate", plate.id, HUMAN, {"plate_key": WHOLE, "version_no": 1, "note": ""}),
        (
            "room_plate.imported", "room_plate", unused.id, HUMAN,
            {
                "plate_key": WHOLE, "room": "living_room", "view": "whole", "light": "day", "version_no": 2,
                "sha256": unused.sha256, "width": 128, "height": 64, "ratio": 2.0, "print_ppi": 7.5, "note": "",
            },
        ),
        (
            "room_plate.retired", "room_plate", unused.id, HUMAN,
            {"plate_key": WHOLE, "version_no": 2, "note": "Toch niet"},
        ),
    ]
    assert backend.check_integrity() == []


def test_new_release_retires_the_previous_version(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    rooms = backend.rooms
    first = release(backend, add_plate(backend, plate_png("navy")))
    evening = release(backend, add_plate(backend, plate_png("black"), light="evening"))
    second = add_plate(backend, plate_png("teal"))
    third = add_plate(backend, plate_png("olive"))
    assert (first.version_no, second.version_no, third.version_no, evening.version_no) == (1, 2, 3, 1)
    assert rooms.released_plate(WHOLE) == first  # importeren alleen verandert niets aan de vrijgave

    # Valt het vrijgeven halverwege stil, dan is er niets half: de oude plaat is nog steeds vrijgegeven.
    before = recorded(backend)
    real = rooms_module.record_event

    def crash(conn: sqlite3.Connection, **kwargs: object) -> None:
        if kwargs["action"] == "room_plate.released":
            raise RuntimeError("onderbroken (gesimuleerd)")
        real(conn, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(rooms_module, "record_event", crash)
    with pytest.raises(RuntimeError):
        release(backend, second)
    assert recorded(backend) == before
    monkeypatch.setattr(rooms_module, "record_event", real)

    now = release(backend, second)
    old = rooms.get_plate(first.id)
    assert (old.status, old.retired_by, old.released_by) == ("retired", HUMAN, HUMAN)
    assert old.retired_at == now.released_at  # precies één moment: er is nooit een gat of een dubbele
    assert rooms.released_plates() == {"LIVING-ROOM-WHOLE-DAY": now, "LIVING-ROOM-WHOLE-EVENING": evening}
    assert {p.id: p.status for p in rooms.plates()} == {
        first.id: "retired", second.id: "released", third.id: "imported", evening.id: "released",
    }
    retired, released = brand_events(backend)[-2:]
    assert (retired.action, retired.subject_id, retired.details) == (
        "room_plate.retired", first.id,
        {"plate_key": WHOLE, "version_no": 1, "replaced_by_plate_id": second.id, "note": "Vervangen door versie 2."},
    )
    assert (released.action, released.subject_id) == ("room_plate.released", second.id)
    assert released.details["replaces_plate_id"] == first.id

    # Buiten de service om: ook de database laat geen tweede vrijgegeven versie toe (van een andere sleutel wel).
    sql = "UPDATE room_plates SET status = 'released', released_by = ?, released_at = ? WHERE id = ?"
    assert "heeft al een vrijgegeven versie" in refusal_of_database(backend, sql, (HUMAN, utc_now(), third.id))
    kitchen = add_plate(backend, plate_png("gray"), room="kitchen", view="table")
    assert refusal_of_database(backend, sql, (HUMAN, utc_now(), kitchen.id)) == ""


def test_import_crash_halfway_and_retry(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    before = recorded(backend)
    real = rooms_module.record_event

    def crash(conn: sqlite3.Connection, **kwargs: object) -> None:
        raise RuntimeError("onderbroken (gesimuleerd)")

    monkeypatch.setattr(rooms_module, "record_event", crash)
    with pytest.raises(RuntimeError):
        add_plate(backend)
    assert recorded(backend) == before and backend.rooms.plates() == []
    monkeypatch.setattr(rooms_module, "record_event", real)
    # Het bestand stond al in de opslag, maar er was geen plaat: gewoon nog eens importeren maakt versie 1.
    plate = add_plate(backend)
    assert (plate.version_no, plate.status) == (1, "imported")
    assert [e.action for e in brand_events(backend)] == ["room_plate.imported"]  # en geen 'hersteld bestand'

    monkeypatch.setattr(rooms_module, "record_event", crash)
    with pytest.raises(RuntimeError):
        backend.rooms.retire_plate(plate.id, retired_by=HUMAN)
    assert backend.rooms.get_plate(plate.id) == plate
    assert backend.check_integrity() == []


def test_two_people_at_the_same_time(backend: Backend) -> None:
    """Vier imports en daarna vier vrijgaven tegelijk: elke versie een eigen nummer, precies één vrijgegeven."""
    colors = ["navy", "teal", "olive", "maroon"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        plates = list(pool.map(lambda color: add_plate(backend, plate_png(color)), colors))
        assert sorted(plate.version_no for plate in plates) == [1, 2, 3, 4]
        list(pool.map(lambda plate: release(backend, plate), plates))
    statuses = [plate.status for plate in backend.rooms.plates(plate_key=WHOLE)]
    assert sorted(statuses) == ["released", "retired", "retired", "retired"]
    assert backend.check_integrity() == []


# ----------------------------------------------------------------------------
# Vrijgeven: 2 op 1, het bestand is er nog, en te weinig pixels staat erbij
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("size", "allowed"),
    [
        ((200, 100), True),
        ((199, 100), True),  # precies 1,99
        ((201, 100), True),  # precies 2,01
        ((1774, 887), True),
        ((997, 501), True),  # 1,99002: naar boven afgerond de smalste maat die mag
        ((996, 501), False),  # 1,98802
        ((198, 100), False),
        ((202, 100), False),
        ((1989, 1000), False),  # afgerond op twee cijfers zou dit 1,99 lijken
        ((2011, 1000), False),
        ((100, 200), False),  # breedte en hoogte verwisseld
        ((100, 100), False),
    ],
    ids=lambda value: "x".join(map(str, value)) if isinstance(value, tuple) else "",
)
def test_release_requires_two_to_one(backend: Backend, size: tuple[int, int], allowed: bool) -> None:
    width, height = size
    plate = add_plate(backend, plate_png("navy", size=size))  # importeren mag altijd: bijsnijden kan later nog
    assert (plate.width, plate.height, plate.status) == (width, height, "imported")
    assert plate.properties["ratio"] == round(width / height, 4)
    if allowed:
        assert release(backend, plate).status == "released"
        return
    before = recorded(backend)
    with pytest.raises(ValidationError) as refused:
        release(backend, plate)
    message = str(refused.value)
    assert message.startswith(f"Kamerplaat {WHOLE} versie 1 is {width} bij {height} pixels. Een kamerplaat is 2 op 1")
    assert f"Bij {height} pixels hoog hoort een breedte van {2 * height} pixels" in message
    assert recorded(backend) == before


def test_the_allowed_width_in_the_message_is_exact(backend: Backend) -> None:
    """De maten die de melding noemt, mogen ook echt; één pixel ernaast niet."""
    with pytest.raises(ValidationError, match=r"\(997 tot en met 1007 mag\)"):
        release(backend, add_plate(backend, plate_png("navy", size=(900, 501))))
    for color, width in (("teal", 997), ("olive", 1007)):
        assert release(backend, add_plate(backend, plate_png(color, size=(width, 501)))).status == "released"
    for color, width in (("gray", 996), ("lime", 1008)):
        with pytest.raises(ValidationError, match="2 op 1"):
            release(backend, add_plate(backend, plate_png(color, size=(width, 501))))


def test_low_resolution_is_recorded_not_refused(backend: Backend) -> None:
    """Standaard V2 vraagt minstens 150 beeldpunten per inch in druk. Te weinig houdt het vrijgeven niet tegen: het
    staat bij de plaat en in het logboek, en de controle voor het drukken beslist."""
    small = add_plate(backend, plate_png("navy", size=(1774, 887)))
    assert small.properties == {"color_mode": "RGB", "has_icc": False, "ratio": 2.0, "print_ppi": 104.3}
    assert release(backend, small).status == "released"
    large = add_plate(backend, plate_png("teal", size=(3840, 1920)))
    assert large.properties["print_ppi"] == 225.8  # 1920 pixels over 216 mm
    release(backend, large)
    shown = [
        (e.action, e.subject_id, e.details["print_ppi"]) for e in brand_events(backend) if "print_ppi" in e.details
    ]
    assert shown == [
        ("room_plate.imported", small.id, 104.3),
        ("room_plate.released", small.id, 104.3),
        ("room_plate.imported", large.id, 225.8),
        ("room_plate.released", large.id, 225.8),
    ]


def test_properties_are_measured_from_the_file(backend: Backend) -> None:
    import io

    from PIL import Image, ImageCms

    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    buffer = io.BytesIO()
    Image.new("L", (301, 150), 200).save(buffer, "JPEG", dpi=(300, 300), icc_profile=profile)
    plate = add_plate(backend, buffer.getvalue(), filename="kamer.jpg")
    assert (plate.width, plate.height, plate.mime_type, plate.file_ext) == (301, 150, "image/jpeg", "jpg")
    assert plate.properties == {
        "color_mode": "L", "has_icc": True, "dpi": [300.0, 300.0], "ratio": 2.0067, "print_ppi": 17.6,
    }
    assert backend.rooms.get_plate(plate.id).properties == plate.properties  # zo bewaard en teruggelezen


def test_release_requires_intact_file(backend: Backend) -> None:
    data = plate_png("navy")
    plate = add_plate(backend, data)
    path = backend.files.path(plate.sha256, plate.file_ext)
    before = recorded(backend)

    path.unlink()
    with pytest.raises(ValidationError, match=f"kamerplaat {WHOLE} versie 1 ontbreekt. Importeer precies het oorsp"):
        release(backend, plate)
    path.write_bytes(plate_png("red"))  # een ander bestand op dezelfde plek
    with pytest.raises(ValidationError, match=f"kamerplaat {WHOLE} versie 1 is beschadigd. Importeer precies het"):
        release(backend, plate)
    path.write_bytes(b"")
    with pytest.raises(ValidationError, match="is beschadigd"):
        release(backend, plate)
    assert recorded(backend) == before

    assert add_plate(backend, data) == plate  # hersteld
    assert release(backend, plate).status == "released"


# ----------------------------------------------------------------------------
# Wie mag wat, en welk beeld nooit een kamerplaat wordt
# ----------------------------------------------------------------------------


def test_only_a_human_imports_releases_and_retires(backend: Backend) -> None:
    plate = add_plate(backend)
    before = recorded(backend)
    for name in (ENGINE, "ENGINE:runner", "Engine:Runner", "\u200bengine:runner", "eng\u00adine:runner"):
        for call in (
            lambda name=name: add_plate(backend, plate_png("teal"), imported_by=name),
            lambda name=name: backend.rooms.release_plate(plate.id, released_by=name),
            lambda name=name: backend.rooms.retire_plate(plate.id, retired_by=name),
        ):
            with pytest.raises(ValidationError, match="moet een mens zijn, met naam; de engine .* mag dit niet"):
                call()
    assert recorded(backend) == before

    # Ook buiten de service om weigert de database de engine; dezelfde wijziging door een mens mag wel.
    other = sha256_bytes(b"een ander bestand")
    insert = (WHOLE, "living_room", "whole", "day", 2, other)
    assert "imported_by" in refusal_of_database(backend, INSERT_PLATE, (*insert, ENGINE, utc_now()))
    assert refusal_of_database(backend, INSERT_PLATE, (*insert, HUMAN, utc_now())) == ""
    for status, by, at in (("released", "released_by", "released_at"), ("retired", "retired_by", "retired_at")):
        sql = f"UPDATE room_plates SET status = '{status}', {by} = ?, {at} = ? WHERE id = ?"
        assert by in refusal_of_database(backend, sql, (ENGINE, utc_now(), plate.id))
        assert refusal_of_database(backend, sql, (HUMAN, utc_now(), plate.id)) == ""


def test_mock_file_and_mock_key_refused(backend: Backend, project: Project) -> None:
    for room, key in (("mock", "MOCK-WHOLE-DAY"), ("mock_living_room", "MOCK-LIVING-ROOM-WHOLE-DAY"),
                      ("mockup", "MOCKUP-WHOLE-DAY")):
        with pytest.raises(ValidationError, match=rf"\({key}\), is een proefkamer en kan nooit een kamerplaat zijn"):
            add_plate(backend, room=room)
    # Een beeld zonder kamer krijgt effen papier; daar hoort nooit een plaat bij.
    with pytest.raises(ValidationError, match="'none' betekent dat een beeld geen kamer heeft"):
        add_plate(backend, room="none", view="paper")

    # Een beeld van een nepdienst, ook als kopie zonder herkomst in een ander project.
    fake = plate_png("pink")
    backend.images.import_generated(project.id, fake, generator="mock:mock-painter-1")
    other = backend.projects.create("Noah en de verdwenen knuffel (fictief)")
    backend.images.import_reference(other.id, fake)
    with pytest.raises(ValidationError, match="is een nepbeeld .* Een nepbeeld kan nooit een kamerplaat zijn"):
        add_plate(backend, fake)
    # Een proefstand-in van een project (bijvoorbeeld een proefkamer als locatie).
    stand_in = plate_png("olive")
    image = backend.images.import_reference(project.id, stand_in)
    backend.references.add_reference(project.id, "MOCK-ROOM", "location", image.id, is_mock=True, actor=HUMAN)
    with pytest.raises(ValidationError, match="proefstand-in MOCK-ROOM .* Een proefstand-in kan nooit een kamerplaat"):
        add_plate(backend, stand_in)
    assert backend.rooms.plates() == [] and brand_events(backend) == []

    # Een echt beeld dat in een project gewoon een referentiebeeld is, mag wel.
    real = plate_png("silver")
    backend.images.import_reference(project.id, real)
    assert add_plate(backend, real).status == "imported"
    # De database bewaakt de MOCK-sleutel ook zelf, met welke hoofdletters ook.
    for key in ("MOCK-X-DAY", "Mock-x-day"):
        row = (key, "mock", "x", "day", 1, "0" * 64, HUMAN, utc_now())
        assert "plate_key" in refusal_of_database(backend, INSERT_PLATE, row)
    row = ("X-Y-DAY", "x", "y", "day", 1, "0" * 64, HUMAN, utc_now())
    assert refusal_of_database(backend, INSERT_PLATE, row) == ""


def test_one_file_is_never_two_plates_or_a_master(backend: Backend) -> None:
    room, style = plate_png("navy"), plate_png("teal")
    plate = add_plate(backend, room)
    options = {"source_note": SOURCE, "imported_by": HUMAN}
    master = backend.references.import_master("VIS-S02", "style_master", style, "noah.png", **options)
    before = recorded(backend)

    def refused_everywhere() -> None:
        with pytest.raises(ValidationError, match=f"al kamerplaat {WHOLE} .versie 1.. Eén beeld kan geen twee kamerpl"):
            add_plate(backend, room, view="sofa_front")
        with pytest.raises(ValidationError, match=f"al kamerplaat {WHOLE} .versie 1.. Eén beeld kan geen twee kamerpl"):
            add_plate(backend, room, light="evening")
        # Een kamerplaat is nooit ook een merkmaster, en andersom.
        for key, role in (("VIS-S02", "style_master"), ("VIS-L02", "layout_master"), ("VIS-X01", "style_master")):
            with pytest.raises(ValidationError, match=f"al kamerplaat {WHOLE} .versie 1.. Een kamerplaat kan nooit"):
                backend.references.import_master(key, role, room, **options)
        with pytest.raises(ValidationError, match="al merkmaster VIS-S02 .versie 1.. Een merkmaster kan nooit ook"):
            add_plate(backend, style)

    refused_everywhere()
    assert recorded(backend) == before
    # Ook een ingetrokken plaat of master houdt haar betekenis.
    backend.rooms.retire_plate(plate.id, retired_by=HUMAN)
    backend.references.retire_master(master.id, retired_by=HUMAN)
    refused_everywhere()

    # Buiten de service om weigert de database hetzelfde, ook als de hash in hoofdletters is geschreven. Met een ander
    # bestand mag het.
    fresh, now = sha256_bytes(b"een ander bestand"), utc_now()
    second = ("KITCHEN-TABLE-DAY", "kitchen", "table", "day", 1)
    for write in (str.lower, str.upper):
        of_plate, of_master = write(plate.sha256), write(master.sha256)
        assert "geen twee kamerplaten" in refusal_of_database(backend, INSERT_PLATE, (*second, of_plate, HUMAN, now))
        assert "al een merkmaster" in refusal_of_database(backend, INSERT_PLATE, (*second, of_master, HUMAN, now))
        assert "al een kamerplaat" in refusal_of_database(backend, INSERT_MASTER, ("VIS-X01", of_plate, HUMAN, now))
    assert refusal_of_database(backend, INSERT_PLATE, (*second, fresh, HUMAN, now)) == ""
    assert refusal_of_database(backend, INSERT_MASTER, ("VIS-X01", fresh, HUMAN, now)) == ""


def test_one_key_keeps_its_room_view_and_light(backend: Backend) -> None:
    """``living`` + ``room_whole`` geeft dezelfde sleutel als ``living_room`` + ``whole``. Wie het eerst komt, houdt de
    sleutel; de ander neemt nooit stilletjes de plek van die kijkhoek in."""
    first = release(backend, add_plate(backend, plate_png("navy")))
    before = recorded(backend)
    with pytest.raises(
        ValidationError,
        match=f"De sleutel {WHOLE} hoort al bij kamer 'living_room' met kijkhoek 'whole'. Kamer 'living' met kijkhoek"
        " 'room_whole' zou dezelfde sleutel krijgen",
    ):
        add_plate(backend, plate_png("teal"), room="living", view="room_whole")
    assert recorded(backend) == before
    # Ook niet als de eerste is ingetrokken: haar geschiedenis blijft van haar.
    backend.rooms.retire_plate(first.id, retired_by=HUMAN)
    with pytest.raises(ValidationError, match="hoort al bij kamer 'living_room'"):
        add_plate(backend, plate_png("teal"), room="living", view="room_whole")
    second = add_plate(backend, plate_png("teal"))
    assert (second.plate_key, second.room, second.view, second.light, second.version_no) == (
        WHOLE, "living_room", "whole", "day", 2,
    )

    # De avond is een eigen plaat, met een eigen nummering en een eigen vrijgave.
    evening = release(backend, add_plate(backend, plate_png("black"), light="evening"))
    assert (evening.plate_key, evening.version_no) == ("LIVING-ROOM-WHOLE-EVENING", 1)
    assert backend.rooms.released_plates() == {"LIVING-ROOM-WHOLE-EVENING": evening}

    # Buiten de service om: elke afwijking onder dezelfde sleutel wordt geweigerd, dezelfde drie delen niet.
    fresh, now = sha256_bytes(b"een ander bestand"), utc_now()
    good = ("living_room", "whole", "day")
    for parts in (("living", *good[1:]), (good[0], "room_whole", good[2]), (*good[:2], "evening")):
        problem = refusal_of_database(backend, INSERT_PLATE, (WHOLE, *parts, 3, fresh, HUMAN, now))
        assert "hoort al bij een andere kamer, kijkhoek of stand" in problem
    assert refusal_of_database(backend, INSERT_PLATE, (WHOLE, *good, 3, fresh, HUMAN, now)) == ""


def test_same_file_twice_is_a_mistake_but_a_retired_file_may_return(backend: Backend) -> None:
    data = plate_png("navy")
    plate = add_plate(backend, data)
    before = recorded(backend)
    with pytest.raises(ValidationError, match=f"al versie 1 van kamerplaat {WHOLE} .geïmporteerd.. Er is niets veran"):
        add_plate(backend, data)
    assert recorded(backend) == before
    release(backend, plate)
    with pytest.raises(ValidationError, match="al versie 1 .* .vrijgegeven.. Er is niets veranderd"):
        add_plate(backend, data)

    # Een ingetrokken versie kan als nieuwe versie terugkomen (een bewuste keuze van een mens).
    backend.rooms.retire_plate(plate.id, retired_by=HUMAN)
    back = add_plate(backend, data)
    assert (back.version_no, back.sha256, back.status) == (2, plate.sha256, "imported")
    assert release(backend, back).status == "released"
    assert backend.rooms.get_plate(plate.id).status == "retired"
    assert backend.check_integrity() == []


def test_only_the_decisions_and_the_note_of_a_plate_can_change(backend: Backend) -> None:
    """Welk bestand het is, welke kijkhoek en waar het vandaan komt, ligt voorgoed vast in de database. Elke kolom
    komt hier langs, ook een kolom die er later bij komt: dan faalt de laatste regel tot iemand kiest."""
    plate = add_plate(backend)
    fixed = {
        "plate_key": "KITCHEN-TABLE-DAY",
        "room": "kitchen",
        "view": "table",
        "light": "evening",
        "version_no": 2,
        "sha256": sha256_bytes(b"een ander bestand"),
        "file_ext": "jpg",
        "mime_type": "image/jpeg",
        "byte_size": plate.byte_size + 1,
        "width": plate.width + 1,
        "height": plate.height + 1,
        "original_filename": "anders.png",
        "properties": "{}",
        "source_note": "Ergens anders vandaan",
        "rights_note": "Andere rechten",
        "imported_by": "Iemand anders",
        "imported_at": "2020-01-01T00:00:00+00:00",
    }
    free = {
        "status": "retired",
        "released_by": HUMAN,
        "released_at": utc_now(),
        "retired_by": HUMAN,
        "retired_at": utc_now(),
        "note": "Een nieuwe notitie",
    }
    message = "room_plates: het bestand, de kamer en de herkomst van een kamerplaat liggen vast"
    for column, value in fixed.items():
        sql = f"UPDATE room_plates SET {column} = ? WHERE id = ?"
        assert refusal_of_database(backend, sql, (value, plate.id)) == message, column
    renumber = "UPDATE room_plates SET id = ? WHERE id = ?"
    refused = refusal_of_database(backend, renumber, (plate.id + 5, plate.id))
    assert refused == "room_plates: het id van een rij ligt vast"
    together = f"UPDATE room_plates SET {', '.join(f'{column} = ?' for column in free)} WHERE id = ?"
    assert refusal_of_database(backend, together, (*free.values(), plate.id)) == ""
    with backend.db.read() as conn:
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(room_plates)")]
    assert sorted(columns) == sorted(["id", *fixed, *free])


# ----------------------------------------------------------------------------
# Het bestand: herstellen, nameten, back-up en controle
# ----------------------------------------------------------------------------


def damage(backend: Backend, plate: RoomPlate, how: str) -> Path:
    path = backend.files.path(plate.sha256, plate.file_ext)
    if how == "missing":
        path.unlink()
    else:
        path.write_bytes(plate_png("red"))
    return path


@pytest.mark.parametrize("problem", ["missing", "corrupt"])
def test_same_file_repairs_a_damaged_plate(backend: Backend, project: Project, problem: str) -> None:
    """Precies hetzelfde bestand opnieuw importeren herstelt het: geen nieuwe versie, wel een logregel. Ook in elk
    project dat hetzelfde bestand gebruikt."""
    data = plate_png("navy")
    other = backend.projects.create("Levi en de zeepbellen (fictief)")
    bystander = backend.projects.create("Sophie in de tuin (fictief)")
    mine = backend.images.import_reference(project.id, data)
    theirs = backend.images.import_reference(other.id, data)
    backend.images.import_reference(bystander.id, plate_png("teal"))
    plate = release(backend, add_plate(backend, data))
    path = damage(backend, plate, problem)
    count = len(brand_events(backend))

    # Een import die wordt geweigerd, raakt het bestand niet aan.
    with pytest.raises(ValidationError, match="geen twee kamerplaten"):
        add_plate(backend, data, view="sofa_front")
    assert backend.files.check(plate.sha256, plate.file_ext) == problem

    assert add_plate(backend, data, imported_by="Iemand anders") == plate
    assert path.read_bytes() == data and backend.rooms.plate_bytes(plate) == data
    details = {"sha256": plate.sha256, "file_ext": "png", "problem": problem}
    assert [(e.action, e.subject_type, e.subject_id, e.actor, e.details) for e in brand_events(backend)[count:]] == [
        ("file.repaired", "room_plate", plate.id, "Iemand anders", {"room_plate_ids": [plate.id], **details})
    ]
    for project_id, image_id in ((project.id, mine.id), (other.id, theirs.id)):
        repairs = [e for e in backend.projects.events(project_id) if e.action == "file.repaired"]
        assert [(e.subject_type, e.subject_id, e.actor, e.details) for e in repairs] == [
            ("image", image_id, "Iemand anders", {"image_ids": [image_id], "room_plate_id": plate.id, **details})
        ]
    assert all(e.action != "file.repaired" for e in backend.projects.events(bystander.id))
    assert backend.check_integrity() == []
    with pytest.raises(ValidationError, match="Er is niets veranderd"):
        add_plate(backend, data)  # nu is het weer gewoon een vergissing


def test_new_plate_repairs_the_damaged_image_of_a_project(backend: Backend, project: Project) -> None:
    """Andersom: het bestand van een projectbeeld ontbrak, en de import van een nieuwe kamerplaat zet het terug."""
    data = plate_png("navy")
    image = backend.images.import_reference(project.id, data)
    backend.files.path(image.sha256, image.file_ext).unlink()
    plate = add_plate(backend, data)
    repairs = [e for e in backend.projects.events(project.id) if e.action == "file.repaired"]
    assert [(e.subject_id, e.details["problem"], e.details["room_plate_id"]) for e in repairs] == [
        (image.id, "missing", plate.id)
    ]
    assert [e.action for e in brand_events(backend)] == ["room_plate.imported"]  # de plaat zelf was niet kapot
    assert backend.check_integrity() == []


def test_repair_of_a_retired_version_makes_a_new_one(backend: Backend) -> None:
    """Een ingetrokken versie komt niet terug, ook niet via een herstel: het wordt een nieuwe versie. Het herstelde
    bestand is ook van de oude versie; dat staat in het logboek."""
    data = plate_png("navy")
    old = add_plate(backend, data)
    backend.rooms.retire_plate(old.id, retired_by=HUMAN)
    damage(backend, old, "corrupt")
    new = add_plate(backend, data)
    assert (new.version_no, new.status, backend.rooms.get_plate(old.id).status) == (2, "imported", "retired")
    repaired, imported = brand_events(backend)[-2:]
    assert (repaired.action, repaired.details["room_plate_ids"], repaired.details["problem"]) == (
        "file.repaired", [old.id], "corrupt",
    )
    assert (imported.action, imported.subject_id) == ("room_plate.imported", new.id)
    assert backend.rooms.plate_bytes(old) == data == backend.rooms.plate_bytes(new)


def test_plate_bytes_are_checked(backend: Backend) -> None:
    rooms, data = backend.rooms, plate_png("navy")
    plate = add_plate(backend, data)
    other = add_plate(backend, plate_png("teal"), view="sofa_front")
    assert rooms.plate_bytes(plate) == data
    # Wie of wanneer telt niet: ook een kopie van vóór het vrijgeven levert precies dit bestand.
    release(backend, plate)
    assert rooms.plate_bytes(plate) == data

    # Een zelfgemaakte kamerplaat levert nooit een bestand op, ook niet met de gegevens van een andere plaat.
    for change in (
        {"sha256": "0" * 64}, {"sha256": other.sha256}, {"file_ext": "jpg"}, {"plate_key": other.plate_key},
        {"room": "kitchen"}, {"view": "sofa_front"}, {"light": "evening"}, {"version_no": 2}, {"id": other.id},
    ):
        with pytest.raises(ValidationError, match="klopt niet met wat er is vastgelegd .* Er wordt geen bestand gelev"):
            rooms.plate_bytes(dataclasses.replace(plate, **change))
    with pytest.raises(NotFoundError, match="Kamerplaat 987654 bestaat niet"):
        rooms.plate_bytes(dataclasses.replace(plate, id=987_654))
    for value in (None, WHOLE, plate.id, dataclasses.asdict(plate)):
        with pytest.raises(ValidationError, match="Geef een kamerplaat zoals de bestandsopslag haar kent"):
            rooms.plate_bytes(value)  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="nummer"):
        rooms.plate_bytes(dataclasses.replace(plate, id="1"))  # type: ignore[arg-type]

    damage(backend, plate, "corrupt")
    with pytest.raises(ValidationError, match=f"kamerplaat {WHOLE} versie 1 is beschadigd: het is niet meer het best"):
        rooms.plate_bytes(plate)
    damage(backend, plate, "missing")
    with pytest.raises(NotFoundError, match=f"kamerplaat {WHOLE} versie 1 ontbreekt in de opslag. Importeer precies"):
        rooms.plate_bytes(plate)
    assert rooms.plate_bytes(other) == plate_png("teal")  # een andere plaat heeft daar geen last van


def test_backup_and_restore_with_plates(backend: Backend, tmp_path: Path) -> None:
    whole = release(backend, add_plate(backend, plate_png("navy")))
    evening = add_plate(backend, jpeg_bytes("black", size=(128, 64)), light="evening", filename="avond.jpg")
    events = recorded(backend)
    report = backend.create_backup()
    assert report.ok, report.problems
    assert report.file_count == 2
    assert recorded(backend) == events  # een back-up schrijft bewust geen logregel

    # Daarna raakt de datamap zoek: alles staat in de back-up, ook wie de plaat vrijgaf.
    restored = Backend.restore_backup(report.path, tmp_path / "teruggezet")
    assert restored.ok, (restored.backup_problems, restored.problems)
    copy = Backend(restored.data_dir)
    assert copy.rooms.plates() == [whole, evening]
    assert copy.rooms.released_plates() == {WHOLE: whole}
    assert [copy.rooms.plate_bytes(plate) for plate in (whole, evening)] == [
        plate_png("navy"), jpeg_bytes("black", size=(128, 64)),
    ]
    assert recorded(copy) == events and copy.check_integrity() == []
    # En er kan gewoon verder worden gewerkt: de volgende versie krijgt het volgende nummer.
    following = add_plate(copy, plate_png("teal"))
    assert following.version_no == 2 and following.id > evening.id
    assert release(copy, following).status == "released"
    assert copy.rooms.get_plate(whole.id).status == "retired"
    assert backend.rooms.get_plate(whole.id).status == "released"  # het origineel merkt daar niets van


def test_integrity_reports_damaged_plate(backend: Backend) -> None:
    whole = release(backend, add_plate(backend, plate_png("navy")))
    old = add_plate(backend, plate_png("teal"), view="sofa_front")
    backend.rooms.retire_plate(old.id, retired_by=HUMAN)
    assert backend.check_integrity() == []
    damage(backend, whole, "corrupt")
    damage(backend, old, "missing")  # ook een ingetrokken versie hoort er nog te zijn
    problems = backend.check_integrity()
    assert len(problems) == 2
    assert f"Bestand van kamerplaat #{whole.id}" in problems[0] and "beschadigd" in problems[0]
    assert f"Bestand van kamerplaat #{old.id} ontbreekt." == problems[1]
    assert add_plate(backend, plate_png("navy")) == whole
    assert backend.check_integrity() == [problems[1]]


# ----------------------------------------------------------------------------
# Foute invoer, het slot van een project, en een weigering van de database
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"data": "geen bytes"}, "moet uit bytes bestaan"),
        ({"data": bytearray(plate_png())}, "moet uit bytes bestaan"),
        ({"data": b""}, "Het bestand is leeg"),
        ({"data": b"dit is geen afbeelding"}, "geen geldige afbeelding"),
        ({"data": plate_png()[:60]}, "geen geldige afbeelding"),  # een half bestand
        ({"source_note": ""}, "De herkomst van het bestand mag niet leeg zijn"),
        ({"source_note": None}, "De herkomst van het bestand mag niet leeg zijn"),
        ({"source_note": " \u200b "}, "De herkomst van het bestand mag niet leeg zijn: er staan alleen onzichtbare"),
        ({"source_note": 7}, "De herkomst van het bestand moet tekst zijn"),
        ({"source_note": "half teken \ud800"}, "niet kan worden opgeslagen"),
        ({"imported_by": ""}, "Wie de kamerplaat importeert mag niet leeg zijn"),
        ({"imported_by": None}, "Wie de kamerplaat importeert mag niet leeg zijn"),
        ({"imported_by": "\u200b"}, "mag niet leeg zijn: er staan alleen onzichtbare"),
        ({"imported_by": ["Tester"]}, "Wie de kamerplaat importeert moet tekst zijn"),
        ({"rights_note": 3}, "De rechten moet tekst zijn"),
        ({"note": ["proef"]}, "De notitie moet tekst zijn"),
        ({"note": "nul\x00teken"}, "niet kan worden opgeslagen"),
        ({"filename": 5}, "De bestandsnaam moet tekst zijn"),
        ({"room": "Woonkamer"}, "De kamer heeft niet de goede vorm"),
        ({"view": None}, "De kijkhoek heeft niet de goede vorm"),
        ({"light": True}, "Ongeldige waarde voor de stand"),
    ],
    ids=lambda value: "-".join(value) if isinstance(value, dict) else "",
)
def test_import_checks_its_input(backend: Backend, changes: dict, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        add_plate(backend, **changes)
    assert backend.rooms.plates() == [] and brand_events(backend) == []
    assert backend.check_integrity() == []


def test_ids_names_and_keys_of_the_wrong_kind_give_a_clean_error(backend: Backend) -> None:
    rooms, plate = backend.rooms, add_plate(backend)
    before = recorded(backend)
    by_id: list[Callable[[object], object]] = [
        lambda value: rooms.get_plate(value),  # type: ignore[arg-type]
        lambda value: rooms.release_plate(value, released_by=HUMAN),  # type: ignore[arg-type]
        lambda value: rooms.retire_plate(value, retired_by=HUMAN),  # type: ignore[arg-type]
    ]
    for call in by_id:
        for value in (0, -1, 987_654, 2**70, -(2**70), 10**5000):
            with pytest.raises(NotFoundError, match="bestaat niet"):
                call(value)
        for value in (None, "1", 1.0, True, [1], plate):
            with pytest.raises(ValidationError, match="De kamerplaat moet een nummer .id. zijn"):
                call(value)
    for value in ("", "  ", None, "\u200b", "\ud800", 7, ["Tester"]):
        with pytest.raises(ValidationError, match="Wie de kamerplaat vrijgeeft"):
            rooms.release_plate(plate.id, released_by=value)  # type: ignore[arg-type]
        with pytest.raises(ValidationError, match="Wie de kamerplaat intrekt"):
            rooms.retire_plate(plate.id, retired_by=value)  # type: ignore[arg-type]
    for value in (3, ["proef"], "nul\x00teken"):
        with pytest.raises(ValidationError, match="De toelichting"):
            rooms.release_plate(plate.id, released_by=HUMAN, note=value)  # type: ignore[arg-type]
        with pytest.raises(ValidationError, match="De toelichting"):
            rooms.retire_plate(plate.id, retired_by=HUMAN, note=value)  # type: ignore[arg-type]
    for value in ("living_room", "living-room-whole-day", "", "X" * 65, 7, ["X"], 10**5000):
        with pytest.raises(ValidationError, match=r"\(bijvoorbeeld LIVING-ROOM-WHOLE-DAY\)") as refused:
            rooms.released_plate(value)  # type: ignore[arg-type]
        assert len(str(refused.value)) < 300
        with pytest.raises(ValidationError, match="De sleutel van de kamerplaat"):
            rooms.plates(plate_key=value)  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="De sleutel van de kamerplaat"):
        rooms.released_plate(None)  # type: ignore[arg-type]
    # Een sleutel die er niet is, is geen fout: er is dan gewoon geen plaat.
    assert rooms.released_plate("KITCHEN-TABLE-DAY") is None and rooms.plates(plate_key="KITCHEN-TABLE-DAY") == []
    assert rooms.released_plate("MOCK-LIVING-ROOM-WHOLE-DAY") is None  # een proefkamer is nooit vrijgegeven
    assert recorded(backend) == before


def test_released_plates_are_sorted_by_key(backend: Backend) -> None:
    wanted = (("kitchen", "table", "day"), ("garden", "whole", "day"), ("child_room", "bed", "evening"),
              ("living_room", "whole", "day"))
    for color, (room, view, light) in zip(("navy", "teal", "olive", "maroon"), wanted, strict=True):
        release(backend, add_plate(backend, plate_png(color), room=room, view=view, light=light))
    add_plate(backend, plate_png("gray"), room="hall_nursery")  # alleen geïmporteerd: telt niet mee
    keys = ["CHILD-ROOM-BED-EVENING", "GARDEN-WHOLE-DAY", "KITCHEN-TABLE-DAY", "LIVING-ROOM-WHOLE-DAY"]
    assert list(backend.rooms.released_plates()) == keys
    assert [plate.plate_key for plate in backend.rooms.plates()] == [*keys[:2], "HALL-NURSERY-WHOLE-DAY", *keys[2:]]


def test_the_lock_of_a_project_does_not_reach_the_rooms(backend: Backend, project: Project) -> None:
    """Een kamerplaat geldt voor alle boeken. Ook als elk project afgerond of gearchiveerd is, kan een mens een
    nieuwe plaat importeren, vrijgeven en intrekken; het afgeronde boek merkt daar niets van."""
    data = plate_png("navy")
    image = backend.images.import_reference(project.id, data)
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(project.id, status=status)
    events = [dataclasses.asdict(e) for e in backend.projects.events(project.id, limit=1000)]
    plate = release(backend, add_plate(backend, data))
    assert backend.rooms.retire_plate(plate.id, retired_by=HUMAN).status == "retired"
    assert [dataclasses.asdict(e) for e in backend.projects.events(project.id, limit=1000)] == events
    assert backend.images.get(image.id) == image


def test_database_refusal_is_a_clean_input_error(backend: Backend, monkeypatch: pytest.MonkeyPatch) -> None:
    """Komt iets toch langs de controles van de service, dan weigert de database het. Er volgt een nette
    Nederlandse fout (geen sqlite3-fout) en er is niets opgeslagen."""
    data = plate_png("navy")
    first = release(backend, add_plate(backend, data))
    before = recorded(backend)
    monkeypatch.setattr(rooms_module, "_check_plate_file", lambda conn, plate_key, sha256: None)
    with pytest.raises(ValidationError, match="De database weigert dit: room_plates: dit bestand is al een andere"):
        add_plate(backend, data, room="kitchen", view="table")
    monkeypatch.setattr(rooms_module, "_human", lambda value, what: value)
    second = add_plate(backend, plate_png("teal"))
    for call in (
        lambda: add_plate(backend, plate_png("olive"), imported_by=ENGINE),
        lambda: backend.rooms.release_plate(second.id, released_by=ENGINE),
        lambda: backend.rooms.retire_plate(second.id, retired_by=ENGINE),
    ):
        with pytest.raises(ValidationError, match="De database weigert dit: .* Er is niets opgeslagen"):
            call()
    # De vorige plaat is dus ook niet half ingetrokken.
    assert backend.rooms.released_plate(WHOLE) == first
    assert backend.rooms.get_plate(second.id) == second
    after = recorded(backend)
    assert [len(after[0]), len(after[2])] == [len(before[0]) + 1, len(before[2]) + 1]  # alleen de tweede import


def test_plates_are_read_as_they_were_stored(backend: Backend) -> None:
    """Een plaat die met gewone SQL is toegevoegd (zonder ``print_ppi``), is gewoon te lezen en vrij te geven."""
    data = plate_png("navy")
    stored = backend.files.put_image(data)
    with backend.db.write() as conn:
        conn.execute(INSERT_PLATE, (WHOLE, "living_room", "whole", "day", 1, stored.sha256, HUMAN, utc_now()))
    (plate,) = backend.rooms.plates()
    assert plate.properties == {} and plate.original_filename == ""
    assert release(backend, plate).status == "released"
    assert brand_events(backend)[-1].details["print_ppi"] is None
    with backend.db.read() as conn:
        raw = conn.execute("SELECT details FROM events ORDER BY id DESC LIMIT 1").fetchone()[0]
    assert json.loads(raw)["plate_key"] == WHOLE


def test_backend_gives_one_service(backend: Backend) -> None:
    assert isinstance(backend.rooms, RoomPlateService)
    assert backend.rooms is backend.rooms
