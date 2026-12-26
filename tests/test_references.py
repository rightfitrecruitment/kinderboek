"""Tests voor merkmasters en referenties van een project (core/references.py; ontwerp §3.5, §3.6, §4.3).

Alle beelden zijn kleine proefbeelden in één kleur; alle namen zijn fictief.
"""

from __future__ import annotations

import dataclasses
import sqlite3

import pytest
import schema_rows as rows
from helpers import jpeg_bytes, png_bytes

from kinderboek.core import Backend, NotFoundError, Project, ValidationError
from kinderboek.core import references as references_module
from kinderboek.core.db import utc_now
from kinderboek.core.models import Event, event_from_row
from kinderboek.core.production import set_status_in
from kinderboek.core.references import (
    FAMILY_PORTRAIT_KEY,
    KNOWN_MASTER_ROLES,
    BrandMaster,
    ProjectReference,
    ReferenceService,
    set_reference_status_in,
)

HUMAN = "Tester"  # een fictieve medewerker
ENGINE = "engine:test-runner"
SOURCE = "Aangeleverd door de eigenaar (proefbestand)"


class _DecidesOnAnOpenConnection(ReferenceService):
    """Dezelfde service, maar een besluit gaat via ``set_reference_status_in`` op een verbinding van de aanroeper.

    Zo gebruikt de orchestrator de functie straks ook (ronde 5): zonder eigen vertaling van een weigering.
    """

    def set_reference_status(
        self, reference_id: int, status: str, *, decided_by: str, note: str = ""
    ) -> ProjectReference:
        with self._db.write() as conn:
            return set_reference_status_in(conn, reference_id, status, decided_by=decided_by, note=note)


@pytest.fixture
def refs(request: pytest.FixtureRequest, backend: Backend) -> ReferenceService:
    way = getattr(request, "param", "methode")
    service = {"methode": ReferenceService, "functie": _DecidesOnAnOpenConnection}[way]
    return service(backend.db, backend.files)


#: Ronde 5a: elke test waarin een besluit kan worden geweigerd, draait twee keer: met de methode
#: ``set_reference_status`` en met de functie ``set_reference_status_in``. Beide weigeren precies hetzelfde.
both_ways = pytest.mark.parametrize("refs", ["methode", "functie"], indirect=True)


def import_style(refs: ReferenceService, data: bytes, key: str = "VIS-S01", **kwargs: object) -> BrandMaster:
    options: dict = {"source_note": SOURCE, "imported_by": HUMAN, **kwargs}
    role = options.pop("role", "layout_master" if key in ("VIS-L01", "VIS-L02") else "style_master")
    return refs.import_master(key, role, data, "stijl.png", **options)


def master_events(backend: Backend) -> list[Event]:
    """Het logboek van de masters (geen project), het oudste eerst."""
    with backend.db.read() as conn:
        rows = conn.execute("SELECT * FROM events WHERE project_id IS NULL ORDER BY id").fetchall()
    return [event_from_row(row) for row in rows]


def project_events(backend: Backend, project_id: int, prefix: str = "reference.") -> list[Event]:
    found = reversed(backend.projects.events(project_id, limit=1000))
    return [event for event in found if event.action.startswith(prefix)]


class _Rollback(Exception):
    """Om een geslaagde proef-SQL weer terug te draaien."""


def accepted_by_database(backend: Backend, sql: str, params: tuple) -> bool:
    """Neemt de database deze SQL aan? De wijziging wordt hoe dan ook teruggedraaid.

    Zo laat een test zien dat een weigering door de database echt door de bedoelde regel komt: dezelfde
    SQL met alleen die ene waarde anders wordt wel aangenomen.
    """
    try:
        with backend.db.write() as conn:
            conn.execute(sql, params)
            raise _Rollback
    except _Rollback:
        return True
    except sqlite3.IntegrityError:
        return False


def row_count(backend: Backend, table: str) -> int:
    with backend.db.read() as conn:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


@pytest.fixture
def cast(backend: Backend, project: Project) -> dict[str, int]:
    """Een fictieve cast met referentiebeelden (alleen geïmporteerd, nog geen referenties)."""
    mila = backend.bible.create_entity(project.id, "character", "Mila")
    forest = backend.bible.create_entity(project.id, "location", "Het donkere bos")
    lamp = backend.bible.create_entity(project.id, "object", "De lantaarn")
    images = {
        "mila": backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[mila.id]).id,
        "mila2": backend.images.import_reference(project.id, png_bytes("orange"), entity_ids=[mila.id]).id,
        "forest": backend.images.import_reference(project.id, png_bytes("green"), entity_ids=[forest.id]).id,
        "lamp": backend.images.import_reference(project.id, png_bytes("yellow"), entity_ids=[lamp.id]).id,
        "style": backend.images.import_reference(project.id, png_bytes("purple")).id,
        "layout": backend.images.import_reference(project.id, png_bytes("gray")).id,
        "mock": backend.images.import_reference(
            project.id, png_bytes("pink"), generator="mock:mock-painter-1", entity_ids=[mila.id]
        ).id,
    }
    return {"mila": mila.id, "forest": forest.id, "lamp": lamp.id, **{f"img_{k}": v for k, v in images.items()}}


# ----------------------------------------------------------------------------
# Merkmasters (acceptatietests)
# ----------------------------------------------------------------------------


def test_master_lifecycle_human_only(backend: Backend, refs: ReferenceService) -> None:
    first_bytes = png_bytes("purple", size=(80, 40))
    first = import_style(refs, first_bytes, rights_note="Eigen werk van het merk (fictief)", note="eerste proef")

    assert first.status == "imported"
    assert (first.master_key, first.role, first.version_no) == ("VIS-S01", "style_master", 1)
    assert (first.width, first.height, first.file_ext, first.mime_type) == (80, 40, "png", "image/png")
    assert first.properties["color_mode"] == "RGB"
    assert first.properties["has_icc"] is False
    assert first.original_filename == "stijl.png"
    assert first.imported_by == HUMAN and first.source_note == SOURCE
    assert first.released_by == "" and first.released_at is None
    assert refs.released_master("VIS-S01") is None

    # De engine importeert, geeft vrij en trekt in: nooit (ook niet met hoofdletters).
    with pytest.raises(ValidationError, match="mens"):
        import_style(refs, png_bytes("navy"), imported_by=ENGINE)
    with pytest.raises(ValidationError, match="mens"):
        import_style(refs, png_bytes("navy"), imported_by="ENGINE:runner")
    with pytest.raises(ValidationError, match="mens"):
        refs.release_master(first.id, released_by=ENGINE)
    with pytest.raises(ValidationError, match="mens"):
        refs.retire_master(first.id, retired_by=ENGINE)
    with pytest.raises(ValidationError, match="niet leeg"):
        refs.release_master(first.id, released_by="  ")
    with pytest.raises(ValidationError, match="herkomst"):
        import_style(refs, png_bytes("navy"), source_note="")
    assert refs.get_master(first.id).status == "imported"

    released = refs.release_master(first.id, released_by=HUMAN, note="Goedgekeurd door de eigenaar")
    assert released.status == "released"
    assert released.released_by == HUMAN and released.released_at is not None
    assert refs.released_master("VIS-S01") == released
    assert refs.release_master(first.id, released_by=HUMAN) == released  # al vrijgegeven: niets verandert

    second = import_style(refs, jpeg_bytes("blue", size=(90, 45)))
    assert (second.version_no, second.status, second.file_ext) == (2, "imported", "jpg")
    assert refs.released_master("VIS-S01") == released  # importeren alleen verandert niets aan de vrijgave
    now_released = refs.release_master(second.id, released_by=HUMAN)
    old = refs.get_master(first.id)
    assert now_released.status == "released"
    assert old.status == "retired" and old.retired_by == HUMAN and old.retired_at is not None
    assert refs.released_master("VIS-S01") == now_released

    with pytest.raises(ValidationError, match="Ingetrokken"):
        refs.release_master(first.id, released_by=HUMAN)  # ingetrokken komt niet terug
    retired = refs.retire_master(second.id, retired_by=HUMAN, note="Merk vernieuwd")
    assert retired.status == "retired" and retired.note == "Merk vernieuwd"
    assert refs.retire_master(second.id, retired_by=HUMAN) == retired  # al ingetrokken: niets verandert
    assert refs.released_master("VIS-S01") is None
    assert refs.master_bytes(retired) == jpeg_bytes("blue", size=(90, 45))

    assert [(e.action, e.subject_id, e.actor) for e in master_events(backend)] == [
        ("master.imported", first.id, HUMAN),
        ("master.released", first.id, HUMAN),
        ("master.imported", second.id, HUMAN),
        ("master.retired", first.id, HUMAN),
        ("master.released", second.id, HUMAN),
        ("master.retired", second.id, HUMAN),
    ]
    replaced = master_events(backend)[3]
    assert replaced.details["replaced_by_master_id"] == second.id
    assert master_events(backend)[4].details["replaces_master_id"] == first.id

    # Ook buiten de service om weigert de database de engine als vrijgever (een mens: wel).
    third = import_style(refs, png_bytes("teal"))
    release = "UPDATE brand_masters SET status = 'released', released_by = ?, released_at = ? WHERE id = ?"
    assert not accepted_by_database(backend, release, (ENGINE, utc_now(), third.id))
    assert accepted_by_database(backend, release, (HUMAN, utc_now(), third.id))
    assert refs.get_master(third.id).status == "imported"
    assert backend.check_integrity() == []


def test_mock_master_key_refused(backend: Backend, project: Project, refs: ReferenceService) -> None:
    for key in ("MOCK-S01", "MOCK", "MOCKUP-1"):
        with pytest.raises(ValidationError, match="proefstand-in"):
            import_style(refs, png_bytes("navy"), key=key)
    for key in ("mock-s01", "vis-s01", "VIS S01", "-VIS", "", "X" * 65, None, 7):
        with pytest.raises(ValidationError, match="sleutel"):
            import_style(refs, png_bytes("navy"), key=key)  # type: ignore[arg-type]
    # Een bekende sleutel heeft een vaste rol.
    with pytest.raises(ValidationError, match="stijlmaster"):
        import_style(refs, png_bytes("navy"), key="VIS-S01", role="layout_master")
    with pytest.raises(ValidationError, match="layoutmaster"):
        import_style(refs, png_bytes("navy"), key="VIS-L01", role="style_master")

    # Een nepbeeld uit een project gaat nooit door voor een merkmaster, ook niet onder een echte sleutel.
    fake = png_bytes("pink")
    backend.images.import_generated(project.id, fake, generator="mock:mock-painter-1")
    with pytest.raises(ValidationError, match="nepbeeld"):
        import_style(refs, fake)
    # Net zo min de proefstand-in van een project (een nepreferentie MOCK-...).
    stand_in = png_bytes("olive")
    image = backend.images.import_reference(project.id, stand_in)
    refs.add_reference(project.id, "MOCK-STYLE", "style_master", image.id, is_mock=True, actor=HUMAN)
    with pytest.raises(ValidationError, match="proefstand-in"):
        import_style(refs, stand_in)
    # En één bestand is nooit twee merkmasters.
    shared = png_bytes("maroon")
    import_style(refs, shared, key="VIS-S01")
    with pytest.raises(ValidationError, match="twee merkmasters"):
        import_style(refs, shared, key="VIS-L01")

    assert [m.master_key for m in refs.masters()] == ["VIS-S01"]
    # De database bewaakt de MOCK-regel ook zelf (ook bij kleine letters in de sleutel).
    insert = (
        "INSERT INTO brand_masters (master_key, role, version_no, sha256, file_ext, mime_type, byte_size,"
        " width, height, source_note, imported_by, imported_at)"
        " VALUES (?, 'style_master', 1, ?, 'png', 'image/png', 1, 1, 1, 'x', ?, ?)"
    )
    assert not accepted_by_database(backend, insert, ("Mock-X", "0" * 64, HUMAN, utc_now()))
    assert accepted_by_database(backend, insert, ("VIS-Z01", "0" * 64, HUMAN, utc_now()))


def test_one_released_per_key(backend: Backend, refs: ReferenceService) -> None:
    s1 = import_style(refs, png_bytes("navy"))
    s2 = import_style(refs, png_bytes("teal"))
    s3 = import_style(refs, png_bytes("lime"))
    l1 = import_style(refs, png_bytes("silver"), key="VIS-L01")

    refs.release_master(s1.id, released_by=HUMAN)
    refs.release_master(l1.id, released_by=HUMAN)  # een andere sleutel: die mag ernaast
    refs.release_master(s2.id, released_by=HUMAN)

    statuses = {m.id: m.status for m in refs.masters()}
    assert statuses == {s1.id: "retired", s2.id: "released", s3.id: "imported", l1.id: "released"}
    assert [m.id for m in refs.masters(master_key="VIS-S01")] == [s1.id, s2.id, s3.id]
    assert refs.released_master("VIS-S01").id == s2.id  # type: ignore[union-attr]
    assert refs.released_master("VIS-L01").id == l1.id  # type: ignore[union-attr]
    assert refs.released_master("VIS-X99") is None
    assert refs.released_master("MOCK-STYLE") is None  # een proefstand-in is nooit een vrijgegeven master
    with pytest.raises(ValidationError, match="sleutel"):
        refs.released_master(["VIS-S01"])  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="sleutel"):
        refs.masters(master_key="vis-s01")

    # Buiten de service om: de database laat geen tweede vrijgegeven versie toe (van een andere sleutel wel).
    release = "UPDATE brand_masters SET status = 'released', released_by = ?, released_at = ? WHERE id = ?"
    assert not accepted_by_database(backend, release, (HUMAN, utc_now(), s3.id))
    x1 = import_style(refs, png_bytes("black"), key="VIS-X01")
    assert accepted_by_database(backend, release, (HUMAN, utc_now(), x1.id))
    assert sum(m.status == "released" for m in refs.masters(master_key="VIS-S01")) == 1
    # Een nieuwe versie houdt de rol van de sleutel.
    with pytest.raises(ValidationError, match="dezelfde rol"):
        import_style(refs, png_bytes("white"), key="VIS-X01", role="layout_master")


def test_master_import_checks_and_duplicates(backend: Backend, refs: ReferenceService) -> None:
    with pytest.raises(ValidationError, match="rol"):
        import_style(refs, png_bytes("navy"), role="cover_master")
    with pytest.raises(ValidationError, match="rol"):
        import_style(refs, png_bytes("navy"), role=["style_master"])  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="bytes"):
        import_style(refs, "geen bytes")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        import_style(refs, b"dit is geen afbeelding")
    with pytest.raises(ValidationError, match="tekst"):
        import_style(refs, png_bytes("navy"), note=3)
    assert refs.masters() == []

    data = png_bytes("navy")
    master = refs.import_master("VIS-S01", "style_master", data, "C:\\map\\van\\iemand\\stijl.png",
                                source_note=SOURCE, imported_by=HUMAN)
    assert master.original_filename == "stijl.png"  # nooit een pad van de computer van de gebruiker
    with pytest.raises(ValidationError, match="al versie 1"):
        import_style(refs, data)
    assert len(refs.masters()) == 1

    # Een ingetrokken versie kan als nieuwe versie terugkomen (een bewuste keuze van een mens).
    refs.retire_master(master.id, retired_by=HUMAN)
    back = import_style(refs, data)
    assert (back.version_no, back.sha256, back.status) == (2, master.sha256, "imported")
    with pytest.raises(NotFoundError):
        refs.get_master(987_654)


def test_master_file_is_checked_and_repaired(backend: Backend, refs: ReferenceService) -> None:
    data = png_bytes("navy")
    master = import_style(refs, data)
    path = backend.files.path(master.sha256, master.file_ext)

    path.unlink()
    with pytest.raises(ValidationError, match="ontbreekt"):
        refs.release_master(master.id, released_by=HUMAN)
    with pytest.raises(NotFoundError, match="ontbreekt"):
        refs.master_bytes(master)
    repaired = import_style(refs, data)  # precies hetzelfde bestand opnieuw: herstel, geen nieuwe versie
    assert repaired == master
    assert refs.master_bytes(master) == data
    repair = master_events(backend)[-1]
    assert repair.action == "file.repaired"
    assert repair.subject_type == "brand_master" and repair.subject_id == master.id
    assert repair.details["problem"] == "missing"

    path.write_bytes(png_bytes("red"))  # beschadigd: een ander bestand op dezelfde plek
    with pytest.raises(ValidationError, match="beschadigd"):
        refs.master_bytes(master)
    with pytest.raises(ValidationError, match="beschadigd"):
        refs.release_master(master.id, released_by=HUMAN)
    import_style(refs, data)
    assert master_events(backend)[-1].details["problem"] == "corrupt"
    assert refs.release_master(master.id, released_by=HUMAN).status == "released"

    # Een zelfgemaakte BrandMaster met een andere hash levert nooit een bestand op.
    forged = dataclasses.replace(master, sha256="0" * 64)
    with pytest.raises(ValidationError, match="klopt niet"):
        refs.master_bytes(forged)
    with pytest.raises(ValidationError):
        refs.master_bytes("VIS-S01")  # type: ignore[arg-type]
    assert backend.check_integrity() == []


def test_master_crash_halfway_and_retry(
    backend: Backend, refs: ReferenceService, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = references_module.record_event

    def crash(conn, **kwargs):  # type: ignore[no-untyped-def]
        if kwargs["action"] == "master.released":
            raise RuntimeError("onderbroken (gesimuleerd)")
        return real(conn, **kwargs)

    old = import_style(refs, png_bytes("navy"))
    refs.release_master(old.id, released_by=HUMAN)
    new = import_style(refs, png_bytes("teal"))
    monkeypatch.setattr(references_module, "record_event", crash)
    with pytest.raises(RuntimeError):
        refs.release_master(new.id, released_by=HUMAN)
    # Niets half: de oude versie is nog vrijgegeven, de nieuwe nog geïmporteerd.
    assert refs.get_master(old.id).status == "released"
    assert refs.get_master(new.id).status == "imported"

    monkeypatch.setattr(references_module, "record_event", real)
    assert refs.release_master(new.id, released_by=HUMAN).status == "released"
    assert refs.get_master(old.id).status == "retired"


# ----------------------------------------------------------------------------
# Referenties van een project (acceptatietests)
# ----------------------------------------------------------------------------


@both_ways
def test_reference_status_rules(backend: Backend, project: Project, refs: ReferenceService, cast: dict) -> None:
    ref = refs.add_reference(
        project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False, entity_id=cast["mila"], actor=HUMAN
    )
    assert isinstance(ref, ProjectReference)
    assert (ref.status, ref.version_no, ref.decided_by, ref.decided_at) == ("candidate", 1, "", None)

    # De engine kan nooit goedkeuren; een mens zet nooit 'voorlopig'.
    with pytest.raises(ValidationError, match="Alleen een mens"):
        refs.set_reference_status(ref.id, "approved", decided_by=ENGINE)
    with pytest.raises(ValidationError, match="Alleen een mens"):
        refs.set_reference_status(ref.id, "approved", decided_by="Engine:Runner")
    with pytest.raises(ValidationError, match="engine"):
        refs.set_reference_status(ref.id, "provisional", decided_by=HUMAN)
    with pytest.raises(ValidationError, match="niet leeg"):
        refs.set_reference_status(ref.id, "rejected", decided_by="")
    with pytest.raises(ValidationError, match="status"):
        refs.set_reference_status(ref.id, "selected", decided_by=HUMAN)
    with pytest.raises(ValidationError, match="status"):
        refs.set_reference_status(ref.id, ["approved"], decided_by=HUMAN)  # type: ignore[arg-type]

    provisional = refs.set_reference_status(ref.id, "provisional", decided_by=ENGINE, note="Controle geslaagd")
    assert (provisional.status, provisional.decided_by) == ("provisional", ENGINE)
    assert provisional.decided_at is not None and provisional.decision_note == "Controle geslaagd"
    with pytest.raises(ValidationError, match="Alleen een mens"):
        refs.set_reference_status(ref.id, "approved", decided_by=ENGINE)
    with pytest.raises(ValidationError, match="reden"):
        refs.set_reference_status(ref.id, "rejected", decided_by=ENGINE)  # de engine alleen met een reden
    with pytest.raises(ValidationError):
        refs.set_reference_status(ref.id, "candidate", decided_by=HUMAN)  # terug kan niet
    approved = refs.set_reference_status(ref.id, "approved", decided_by=HUMAN)
    assert (approved.status, approved.decided_by) == ("approved", HUMAN)
    assert refs.set_reference_status(ref.id, "approved", decided_by=HUMAN) == approved  # niets verandert
    with pytest.raises(ValidationError, match="alleen een mens"):
        refs.set_reference_status(ref.id, "rejected", decided_by=ENGINE, note="Vergelijking mislukt")
    rejected = refs.set_reference_status(ref.id, "rejected", decided_by=HUMAN, note="Verkeerde sjaal")
    assert rejected.status == "rejected"
    for status in ("candidate", "provisional", "approved"):
        with pytest.raises(ValidationError):
            refs.set_reference_status(ref.id, status, decided_by=HUMAN)

    # De engine mag een kandidaat afkeuren (controle mislukt) en met een reden een voorlopige.
    other = refs.add_reference(project.id, "LOC-FOREST", "location", cast["img_forest"], is_mock=False)
    assert refs.set_reference_status(other.id, "rejected", decided_by=ENGINE).status == "rejected"
    lamp = refs.add_reference(project.id, "OBJ-LAMP", "object", cast["img_lamp"], is_mock=False)
    refs.set_reference_status(lamp.id, "provisional", decided_by=ENGINE)
    late = refs.set_reference_status(lamp.id, "rejected", decided_by=ENGINE, note="Latere vergelijking: andere vorm")
    assert (late.status, late.decision_note) == ("rejected", "Latere vergelijking: andere vorm")

    changes = [e for e in project_events(backend, project.id) if e.action == "reference.status_changed"]
    assert [(e.details["old"], e.details["new"], e.actor) for e in changes] == [
        ("candidate", "provisional", ENGINE),
        ("provisional", "approved", HUMAN),
        ("approved", "rejected", HUMAN),
        ("candidate", "rejected", ENGINE),
        ("candidate", "provisional", ENGINE),
        ("provisional", "rejected", ENGINE),
    ]
    # Ook buiten de service om: de database weigert een goedkeuring door de engine (door een mens: niet).
    fresh = refs.add_reference(project.id, "CHILD-MAIN-B", "character", cast["img_mila2"], is_mock=False)
    approve = "UPDATE project_references SET status = 'approved', decided_by = ?, decided_at = ? WHERE id = ?"
    assert not accepted_by_database(backend, approve, (ENGINE, utc_now(), fresh.id))
    assert accepted_by_database(backend, approve, (HUMAN, utc_now(), fresh.id))
    assert refs.get_reference(fresh.id).status == "candidate"
    with pytest.raises(NotFoundError):
        refs.set_reference_status(987_654, "approved", decided_by=HUMAN)


def test_current_references_order(backend: Backend, project: Project, refs: ReferenceService, cast: dict) -> None:
    # Bewust in een andere volgorde toegevoegd dan de volgorde van een promptmanifest.
    lamp = refs.add_reference(project.id, "OBJ-LAMP", "object", cast["img_lamp"], is_mock=False, entity_id=cast["lamp"])
    forest = refs.add_reference(
        project.id, "LOC-FOREST", "location", cast["img_forest"], is_mock=False, entity_id=cast["forest"]
    )
    mila1 = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    layout = refs.add_reference(project.id, "MOCK-LAYOUT", "layout_master", cast["img_layout"], is_mock=True)
    style = refs.add_reference(project.id, "MOCK-STYLE", "style_master", cast["img_style"], is_mock=True)
    friend = refs.add_reference(project.id, "CHILD-FRIEND", "character", cast["img_mock"], is_mock=True)

    current = refs.current_references(project.id)
    assert list(current) == ["MOCK-STYLE", "MOCK-LAYOUT", "CHILD-FRIEND", "CHILD-MAIN", "LOC-FOREST", "OBJ-LAMP"]
    assert current["MOCK-STYLE"] == style and current["MOCK-LAYOUT"] == layout and current["OBJ-LAMP"] == lamp
    assert [r.id for r in refs.references(project.id)] == [
        style.id, layout.id, friend.id, mila1.id, forest.id, lamp.id
    ]

    # Een nieuwe versie wint; gearchiveerd of afgekeurd telt niet mee.
    mila2 = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila2"], is_mock=False)
    assert mila2.version_no == 2
    assert refs.current_references(project.id)["CHILD-MAIN"] == mila2
    refs.set_reference_archived(mila2.id, True, actor=HUMAN)
    assert refs.current_references(project.id)["CHILD-MAIN"] == mila1
    refs.set_reference_status(mila1.id, "rejected", decided_by=HUMAN, note="Verkeerde haarkleur")
    assert "CHILD-MAIN" not in refs.current_references(project.id)
    refs.set_reference_archived(mila2.id, False, actor=HUMAN)
    assert refs.current_references(project.id)["CHILD-MAIN"].id == mila2.id

    # Filters en gearchiveerde versies.
    refs.set_reference_archived(forest.id, True, actor=HUMAN)
    assert [r.ref_key for r in refs.references(project.id, role="character")] == [
        "CHILD-FRIEND", "CHILD-MAIN", "CHILD-MAIN"
    ]
    assert [r.id for r in refs.references(project.id, status="rejected")] == [mila1.id]
    assert forest.id not in [r.id for r in refs.references(project.id)]
    assert forest.id in [r.id for r in refs.references(project.id, include_archived=True)]
    with pytest.raises(ValidationError):
        refs.references(project.id, role="cover")
    with pytest.raises(ValidationError):
        refs.references(project.id, status="selected")
    with pytest.raises(ValidationError, match="rol"):
        refs.references(project.id, role=["character"])  # type: ignore[arg-type]
    with pytest.raises(NotFoundError):
        refs.current_references(987_654)

    actions = [e.action for e in project_events(backend, project.id) if e.action != "reference.status_changed"]
    assert actions == ["reference.added"] * 7 + ["reference.archived", "reference.unarchived", "reference.archived"]
    assert backend.check_integrity() == []


@both_ways
def test_locked_project_refuses_references(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict
) -> None:
    ref = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(project.id, status=status)

    # De service meldt het slot zelf, in gewone taal (niet pas de database: dat is de laatste verdediging).
    locked = "Dit project is afgerond; de inhoud kan niet meer worden gewijzigd. Heropen"
    with pytest.raises(ValidationError, match=locked):
        refs.add_reference(project.id, "LOC-FOREST", "location", cast["img_forest"], is_mock=False)
    with pytest.raises(ValidationError, match=locked):
        refs.set_reference_status(ref.id, "approved", decided_by=HUMAN)
    with pytest.raises(ValidationError, match=locked):
        refs.set_reference_archived(ref.id, True, actor=HUMAN)
    assert refs.references(project.id, include_archived=True) == [ref]  # lezen kan altijd
    # Merkmasters zijn van het merk, niet van een project: daar geldt het slot niet.
    assert import_style(refs, png_bytes("navy")).status == "imported"
    # Buiten de service om weigert de database het ook (0006).
    assert not accepted_by_database(backend, "UPDATE project_references SET is_archived = 1 WHERE id = ?", (ref.id,))

    backend.projects.reopen(project.id, "Referentie moet beter (fictief).")
    assert refs.set_reference_status(ref.id, "approved", decided_by=HUMAN).status == "approved"

    backend.projects.set_archived(project.id, True)
    with pytest.raises(ValidationError, match="Dit project is gearchiveerd"):
        refs.add_reference(project.id, "LOC-FOREST", "location", cast["img_forest"], is_mock=False)
    assert refs.get_reference(ref.id).status == "approved"


# ----------------------------------------------------------------------------
# Referenties: foute invoer, herhaling, onderbreking, twee projecten naast elkaar
# ----------------------------------------------------------------------------


def test_reference_keys_never_pass_as_master(project: Project, refs: ReferenceService, cast: dict) -> None:
    for key in ("VIS-S01", "VIS-L01", "VIS-X99"):
        with pytest.raises(ValidationError, match="merkmaster"):
            refs.add_reference(project.id, key, "style_master", cast["img_style"], is_mock=True)
        with pytest.raises(ValidationError, match="merkmaster"):
            refs.add_reference(project.id, key, "character", cast["img_mila"], is_mock=False)
    # Een stijl- of layoutreferentie is in een project altijd een herkenbare, nep proefstand-in.
    with pytest.raises(ValidationError, match="proefstand-in"):
        refs.add_reference(project.id, "STYLE-REAL", "style_master", cast["img_style"], is_mock=True)
    with pytest.raises(ValidationError, match="proefstand-in"):
        refs.add_reference(project.id, "MOCK-STYLE", "style_master", cast["img_style"], is_mock=False)
    with pytest.raises(ValidationError, match="proefstand-in"):
        refs.add_reference(project.id, "MOCK-CHILD", "character", cast["img_mila"], is_mock=False)
    with pytest.raises(ValidationError, match="Story Bible"):
        refs.add_reference(
            project.id, "MOCK-STYLE", "style_master", cast["img_style"], is_mock=True, entity_id=cast["mila"]
        )
    assert refs.references(project.id, include_archived=True) == []


def test_add_reference_checks_image_entity_and_versions(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict
) -> None:
    other_project = backend.projects.create("Ander project (fictief)")
    foreign = backend.images.import_reference(other_project.id, png_bytes("black")).id
    generated = backend.images.import_generated(project.id, png_bytes("white")).id
    archived = backend.images.import_reference(project.id, png_bytes("brown")).id
    backend.images.set_archived(archived, True)

    refused = [
        (dict(ref_key="child-main"), "sleutel"),
        (dict(role="hero"), "rol"),
        (dict(role=["character"]), "rol"),
        (dict(is_mock="nee"), "is_mock"),
        (dict(image_id=foreign), "ander project"),
        (dict(image_id=generated), "referentiebeeld"),
        (dict(image_id=archived), "gearchiveerd"),
        (dict(image_id=cast["img_mock"]), "nepdienst"),  # een nepbeeld is altijd een nepreferentie
        (dict(image_id="1"), "nummer"),
        (dict(entity_id=cast["forest"]), "soort"),  # een locatie is geen personage
        (dict(entity_id=987_654), "bestaat niet"),
        (dict(usage_note=["geen tekst"]), "tekst"),
    ]
    base = dict(ref_key="CHILD-MAIN", role="character", image_id=cast["img_mila"], is_mock=False)
    for changes, message in refused:
        arguments = {**base, **changes}
        with pytest.raises(ValidationError, match=message):
            refs.add_reference(
                project.id,
                arguments.pop("ref_key"),
                arguments.pop("role"),
                arguments.pop("image_id"),
                **arguments,
            )
    with pytest.raises(NotFoundError):
        refs.add_reference(project.id, "CHILD-MAIN", "character", 987_654, is_mock=False)
    backend.bible.set_archived(cast["mila"], True)
    with pytest.raises(ValidationError, match="gearchiveerd"):
        refs.add_reference(
            project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False, entity_id=cast["mila"]
        )
    backend.bible.set_archived(cast["mila"], False)
    assert refs.references(project.id, include_archived=True) == []

    first = refs.add_reference(
        project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False, entity_id=cast["mila"],
        usage_note="Gezicht en sjaal", actor=HUMAN,
    )
    # Precies hetzelfde nog eens: de bestaande komt terug, geen nieuwe versie of logregel.
    events_before = len(project_events(backend, project.id))
    again = refs.add_reference(
        project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False, entity_id=cast["mila"],
        usage_note="Gezicht en sjaal", actor=HUMAN,
    )
    assert again == first
    assert len(project_events(backend, project.id)) == events_before
    with pytest.raises(ValidationError, match="al versie 1"):
        refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False, usage_note="anders")
    with pytest.raises(ValidationError, match="dezelfde rol"):
        refs.add_reference(project.id, "CHILD-MAIN", "object", cast["img_lamp"], is_mock=False)
    # Een afgekeurd beeld komt onder deze sleutel niet terug als nieuwe versie.
    second = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila2"], is_mock=False)
    refs.set_reference_status(second.id, "rejected", decided_by=HUMAN, note="Te donker")
    third = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    assert third.version_no == 3  # het beeld van versie 1 mag wel terug: dat is niet afgekeurd
    with pytest.raises(ValidationError, match="afgekeurd"):
        refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila2"], is_mock=False)

    # Een bestand dat in dit project als illustratie is afgekeurd, wordt ook geen referentie.
    copy = backend.images.import_generated(project.id, png_bytes("yellow"))
    backend.images.set_status(copy.id, "rejected", actor=HUMAN)
    with pytest.raises(ValidationError, match="afgekeurd"):
        refs.add_reference(project.id, "OBJ-LAMP", "object", cast["img_lamp"], is_mock=False)
    with pytest.raises(NotFoundError):
        refs.get_reference(987_654)


def test_reference_archive_repeat_and_unarchive(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict
) -> None:
    ref = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    archived = refs.set_reference_archived(ref.id, True, actor=HUMAN)
    assert archived.is_archived is True
    assert refs.set_reference_archived(ref.id, True, actor=HUMAN) == archived  # niets verandert
    with pytest.raises(ValidationError):
        refs.set_reference_archived(ref.id, "ja", actor=HUMAN)  # type: ignore[arg-type]
    restored = refs.set_reference_archived(ref.id, False, actor=HUMAN)
    assert restored.is_archived is False
    archive_events = [e for e in project_events(backend, project.id) if "archived" in e.action]
    assert [(e.action, e.details["archived"]) for e in archive_events] == [
        ("reference.archived", True),
        ("reference.unarchived", False),
    ]


@both_ways
def test_reference_crash_halfway_and_retry(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    def crash(conn, **kwargs):  # type: ignore[no-untyped-def]
        raise RuntimeError("onderbroken (gesimuleerd)")

    real = references_module.record_event
    monkeypatch.setattr(references_module, "record_event", crash)
    with pytest.raises(RuntimeError):
        refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    assert row_count(backend, "project_references") == 0
    monkeypatch.setattr(references_module, "record_event", real)
    ref = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    assert ref.version_no == 1

    monkeypatch.setattr(references_module, "record_event", crash)
    with pytest.raises(RuntimeError):
        refs.set_reference_status(ref.id, "approved", decided_by=HUMAN)
    assert refs.get_reference(ref.id).status == "candidate"
    monkeypatch.setattr(references_module, "record_event", real)
    assert refs.set_reference_status(ref.id, "approved", decided_by=HUMAN).status == "approved"


def test_database_refusal_is_a_clean_input_error(
    backend: Backend, refs: ReferenceService, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Komt een MOCK-sleutel toch langs de controle van de service, dan weigert de database hem en volgt
    een nette Nederlandse fout (geen sqlite3-fout); er is niets opgeslagen."""
    monkeypatch.setattr(references_module, "_master_key", lambda value: value)
    with pytest.raises(ValidationError, match="De database weigert dit"):
        import_style(refs, png_bytes("navy"), key="MOCK-S01")
    assert refs.masters() == []
    assert master_events(backend) == []


@both_ways
def test_two_projects_side_by_side(backend: Backend, project: Project, refs: ReferenceService, cast: dict) -> None:
    other = backend.projects.create("Noor en de vuurtoren (fictief)")
    noor = backend.bible.create_entity(other.id, "character", "Noor")
    noor_image = backend.images.import_reference(other.id, png_bytes("cyan"), entity_ids=[noor.id]).id

    mine = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    theirs = refs.add_reference(other.id, "CHILD-MAIN", "character", noor_image, is_mock=False, entity_id=noor.id)
    assert (mine.version_no, theirs.version_no) == (1, 1)  # zelfde sleutel, eigen nummering per project
    with pytest.raises(ValidationError, match="ander project"):
        refs.add_reference(other.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    with pytest.raises(ValidationError, match="ander project"):
        refs.add_reference(other.id, "CHILD-SIDE", "character", noor_image, is_mock=False, entity_id=cast["mila"])

    refs.set_reference_status(theirs.id, "approved", decided_by=HUMAN)
    assert refs.current_references(project.id)["CHILD-MAIN"].status == "candidate"
    assert refs.current_references(other.id)["CHILD-MAIN"].status == "approved"
    assert [r.id for r in refs.references(other.id)] == [theirs.id]
    # Het slot van het ene project raakt het andere niet.
    backend.projects.set_archived(other.id, True)
    assert refs.set_reference_status(mine.id, "approved", decided_by=HUMAN).status == "approved"
    assert backend.check_integrity() == []


def test_master_properties_are_measured(refs: ReferenceService) -> None:
    import io

    from PIL import Image, ImageCms

    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    buffer = io.BytesIO()
    Image.new("RGB", (120, 60), "teal").save(buffer, "JPEG", dpi=(300, 300), icc_profile=profile)
    master = import_style(refs, buffer.getvalue(), key="VIS-L01")

    assert (master.width, master.height, master.mime_type) == (120, 60, "image/jpeg")
    assert master.properties == {"color_mode": "RGB", "has_icc": True, "dpi": [300.0, 300.0]}
    assert refs.get_master(master.id).properties == master.properties  # zo bewaard en teruggelezen
    assert master.byte_size == len(buffer.getvalue())


def test_master_file_used_as_stand_in_can_still_be_repaired(
    backend: Backend, project: Project, refs: ReferenceService
) -> None:
    """De eigenaar gebruikt het masterbestand in een proefproductie als proefstand-in (MOCK-STYLE). Herstellen
    van het masterbestand moet dan nog kunnen; een nieuwe versie of een andere master van dat bestand niet."""
    data = png_bytes("navy")
    master = import_style(refs, data)
    image = backend.images.import_reference(project.id, data)
    refs.add_reference(project.id, "MOCK-STYLE", "style_master", image.id, is_mock=True, actor=HUMAN)

    backend.files.path(master.sha256, master.file_ext).unlink()
    assert import_style(refs, data) == master  # herstel: precies hetzelfde bestand, geen nieuwe versie
    assert backend.files.check(master.sha256, master.file_ext) == "ok"
    repaired = [e for e in backend.projects.events(project.id) if e.action == "file.repaired"]
    assert len(repaired) == 1 and repaired[0].details["brand_master_id"] == master.id  # ook in het project
    assert master_events(backend)[-1].action == "file.repaired"

    with pytest.raises(ValidationError, match="proefstand-in"):
        import_style(refs, data, key="VIS-X02")
    refs.retire_master(master.id, retired_by=HUMAN)
    with pytest.raises(ValidationError, match="proefstand-in"):
        import_style(refs, data)  # na intrekken zou het een nieuwe versie worden: dat kan niet meer
    assert [m.version_no for m in refs.masters()] == [1]


# ----------------------------------------------------------------------------
# Na de onafhankelijke controle (controle-C2)
# ----------------------------------------------------------------------------


@both_ways
def test_rejected_reference_file_never_comes_back(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict
) -> None:
    """Bevinding F3 (controle-C2): het bestand van een afgekeurde referentie kwam terug onder een andere sleutel,
    en als kopie (een nieuw beeld met precies dezelfde bytes) onder dezelfde sleutel."""
    main = refs.add_reference(
        project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False, entity_id=cast["mila"], actor=HUMAN
    )
    side = refs.add_reference(project.id, "CHILD-SIDE", "character", cast["img_mila"], is_mock=False, actor=HUMAN)
    refs.set_reference_status(main.id, "rejected", decided_by=HUMAN, note="Lijkt niet op het kind (fictief)")
    before = row_count(backend, "project_references")

    # (a) Hetzelfde beeld onder een andere sleutel.
    with pytest.raises(ValidationError, match="afgekeurd"):
        refs.add_reference(
            project.id, "CHILD-ALT", "character", cast["img_mila"], is_mock=False, entity_id=cast["mila"]
        )
    # (b) Een kopie: dezelfde bytes opnieuw geïmporteerd (het origineel gearchiveerd), onder elke sleutel.
    backend.images.set_archived(cast["img_mila"], True)
    copy = backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[cast["mila"]])
    assert copy.id != cast["img_mila"] and copy.sha256 == backend.images.get(cast["img_mila"]).sha256
    for key, is_mock in (("CHILD-MAIN", False), ("CHILD-ALT", False), ("MOCK-CHILD", True)):
        with pytest.raises(ValidationError, match="ook niet onder een andere sleutel of als kopie"):
            refs.add_reference(project.id, key, "character", copy.id, is_mock=is_mock)
    assert row_count(backend, "project_references") == before

    # (c) Een versie met dat bestand die er al stond: telt niet meer mee en wordt niet meer voorlopig of
    # goedgekeurd; afkeuren kan wel.
    assert "CHILD-SIDE" not in refs.current_references(project.id)
    with pytest.raises(ValidationError, match="afgekeurd"):
        refs.set_reference_status(side.id, "provisional", decided_by=ENGINE)
    with pytest.raises(ValidationError, match="afgekeurd"):
        refs.set_reference_status(side.id, "approved", decided_by=HUMAN)
    assert refs.get_reference(side.id).status == "candidate"
    assert refs.set_reference_status(side.id, "rejected", decided_by=HUMAN, note="Zelfde bestand").status == "rejected"

    # Ook een gearchiveerde afkeuring telt: archiveren verbergt, het besluit blijft.
    refs.set_reference_archived(main.id, True, actor=HUMAN)
    with pytest.raises(ValidationError, match="afgekeurd"):
        refs.add_reference(project.id, "CHILD-NEW", "character", copy.id, is_mock=False)

    # Een ander bestand mag wel, en een ander project mag dit bestand gewoon gebruiken.
    new = refs.add_reference(
        project.id, "CHILD-MAIN", "character", cast["img_mila2"], is_mock=False, entity_id=cast["mila"]
    )
    assert refs.current_references(project.id)["CHILD-MAIN"] == new
    other = backend.projects.create("Noor en de vuurtoren (fictief)")
    elsewhere = backend.images.import_reference(other.id, png_bytes("red"))
    assert refs.add_reference(other.id, "CHILD-MAIN", "character", elsewhere.id, is_mock=False).status == "candidate"
    assert backend.check_integrity() == []


@both_ways
def test_engine_never_rejects_a_file_a_human_approved(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict
) -> None:
    """Bij het herstel van F3 nagelopen: een afkeuring geldt nu voor het bestand. Via een tweede versie met
    hetzelfde bestand zou de engine zo een goedkeuring door een mens ongedaan maken; dat besluit is aan een mens
    (ontwerp §3.5: een goedgekeurde referentie keurt alleen een mens af)."""
    main = refs.add_reference(
        project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False, entity_id=cast["mila"], actor=HUMAN
    )
    refs.set_reference_status(main.id, "approved", decided_by=HUMAN, note="Lijkt op het kind (fictief)")
    side = refs.add_reference(project.id, "CHILD-SIDE", "character", cast["img_mila"], is_mock=False, actor=HUMAN)
    with pytest.raises(ValidationError, match="Dat besluit is aan een mens"):
        refs.set_reference_status(side.id, "rejected", decided_by=ENGINE)
    assert refs.set_reference_status(side.id, "provisional", decided_by=ENGINE).status == "provisional"
    # Ook als de goedgekeurde versie gearchiveerd is: wordt ze teruggezet, dan geldt het besluit weer.
    refs.set_reference_archived(main.id, True, actor=HUMAN)
    with pytest.raises(ValidationError, match="Dat besluit is aan een mens"):
        refs.set_reference_status(side.id, "rejected", decided_by=ENGINE, note="Te donker (fictief)")
    refs.set_reference_archived(main.id, False, actor=HUMAN)
    assert refs.get_reference(side.id).status == "provisional"
    assert refs.current_references(project.id)["CHILD-MAIN"].id == main.id

    # Een ander bestand keurt de engine gewoon af; dit bestand alleen een mens, en dan telt geen enkele versie
    # met dat bestand meer mee.
    alt = refs.add_reference(project.id, "CHILD-ALT", "character", cast["img_mila2"], is_mock=False)
    assert refs.set_reference_status(alt.id, "rejected", decided_by=ENGINE).status == "rejected"
    refs.set_reference_status(side.id, "rejected", decided_by=HUMAN, note="Toch niet (fictief)")
    assert refs.current_references(project.id) == {}


def test_mock_bytes_never_become_a_real_reference(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict
) -> None:
    """Bevinding M2 (controle-C2): de bytes van een nepbeeld, opnieuw geïmporteerd als referentiebeeld zonder
    generator, werden een echte (niet-nep) referentie."""
    scene = backend.scenes.create(project.id, "Mila vindt de ster")
    painted = png_bytes("lime")
    backend.images.import_generated(project.id, painted, scene_id=scene.id, generator="mock:mock-painter-1")
    again = backend.images.import_reference(project.id, painted, entity_ids=[cast["mila"]])
    assert again.generator == ""
    with pytest.raises(ValidationError, match="nepbeeld"):
        refs.add_reference(project.id, "CHILD-X", "character", again.id, is_mock=False, entity_id=cast["mila"])
    assert refs.add_reference(project.id, "MOCK-CHILD", "character", again.id, is_mock=True).is_mock is True

    # Net zo: een bestand dat al een proefstand-in is, in dit project of (als kopie) in een ander project.
    refs.add_reference(project.id, "MOCK-STYLE", "style_master", cast["img_style"], is_mock=True, actor=HUMAN)
    with pytest.raises(ValidationError, match="nepbeeld"):
        refs.add_reference(project.id, "OBJ-STAR", "object", cast["img_style"], is_mock=False)
    other = backend.projects.create("Noor en de vuurtoren (fictief)")
    purple = backend.images.import_reference(other.id, png_bytes("purple"))
    with pytest.raises(ValidationError, match="nepbeeld"):
        refs.add_reference(other.id, "OBJ-STAR", "object", purple.id, is_mock=False)
    # Een gewoon referentiebeeld blijft een gewone referentie.
    assert refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False).is_mock is False


@both_ways
def test_reference_ids_of_the_wrong_kind_give_a_clean_error(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict
) -> None:
    """Bevinding M3 (controle-C2): een te groot nummer gaf een ruwe OverflowError. Nu een nette fout."""
    big = 2**70
    ref = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    add = {"ref_key": "CHILD-ALT", "role": "character", "image_id": cast["img_mila2"], "is_mock": False}
    not_found = [
        lambda: refs.get_master(big),
        lambda: refs.release_master(big, released_by=HUMAN),
        lambda: refs.retire_master(-big, retired_by=HUMAN),
        lambda: refs.add_reference(big, **add),
        lambda: refs.add_reference(project.id, **{**add, "image_id": big}),
        lambda: refs.add_reference(project.id, **add, entity_id=big),
        lambda: refs.set_reference_status(big, "approved", decided_by=HUMAN),
        lambda: refs.set_reference_archived(big, True, actor=HUMAN),
        lambda: refs.get_reference(big),
        lambda: refs.references(big),
        lambda: refs.current_references(big),
    ]
    invalid = [
        lambda: refs.get_master(None),
        lambda: refs.get_master("1"),
        lambda: refs.release_master(True, released_by=HUMAN),
        lambda: refs.add_reference(str(project.id), **add),
        lambda: refs.set_reference_status(str(ref.id), "approved", decided_by=HUMAN),
        lambda: refs.set_reference_archived(None, True, actor=HUMAN),
        lambda: refs.get_reference(1.0),
        lambda: refs.references("x"),
        lambda: refs.current_references("x"),
    ]
    before = row_count(backend, "project_references")
    for call in not_found:
        with pytest.raises(NotFoundError, match="bestaat niet"):
            call()
    for call in invalid:
        with pytest.raises(ValidationError, match="nummer"):
            call()
    assert row_count(backend, "project_references") == before
    assert refs.get_reference(ref.id) == ref


# ----------------------------------------------------------------------------
# Ronde 5a (Standaard V2): de nieuwe masters, het gezinsportret en een besluit op een open verbinding
# ----------------------------------------------------------------------------

#: Precies hoe een besluit van de engine buiten de service om eruit zou zien (voor een proef op de database).
DECIDE = "UPDATE project_references SET status = ?, decided_by = ?, decided_at = ? WHERE id = ?"


def add_portrait(refs: ReferenceService, project_id: int, image_id: int, *, is_mock: bool = False) -> ProjectReference:
    """Een nieuwe versie van het gezinsportret, zoals de engine dat aflevert."""
    return refs.add_reference(
        project_id, FAMILY_PORTRAIT_KEY, "character", image_id, is_mock=is_mock, actor=ENGINE
    )


def recorded(backend: Backend, project_id: int) -> tuple[list[tuple], ...]:
    """Alles van dit project wat een besluit kan raken: referenties, producties, het project en het hele logboek."""
    with backend.db.read() as conn:
        return tuple(
            [tuple(row) for row in conn.execute(f"SELECT * FROM {table} WHERE {column} = ? ORDER BY id", (project_id,))]
            for table, column in (
                ("project_references", "project_id"),
                ("production_jobs", "project_id"),
                ("projects", "id"),
                ("events", "project_id"),
            )
        )


def test_known_master_roles(backend: Backend, refs: ReferenceService) -> None:
    """VIS-S02 en VIS-L02 (Standaard V2) komen naast S01 en L01: een eigen sleutel, een vaste rol, een eigen bestand."""
    assert KNOWN_MASTER_ROLES == {
        "VIS-S01": "style_master",
        "VIS-L01": "layout_master",
        "VIS-S02": "style_master",
        "VIS-L02": "layout_master",
    }
    names = {"style_master": "stijlmaster", "layout_master": "layoutmaster"}
    released = {}
    for color, (key, role) in zip(("navy", "teal", "olive", "maroon"), KNOWN_MASTER_ROLES.items(), strict=True):
        wrong = "layout_master" if role == "style_master" else "style_master"
        with pytest.raises(ValidationError, match=f"Master {key} is de {names[role]} .* kan niet als {names[wrong]}"):
            import_style(refs, png_bytes(color), key=key, role=wrong)
        master = import_style(refs, png_bytes(color), key=key)
        assert (master.role, master.version_no) == (role, 1)
        released[key] = refs.release_master(master.id, released_by=HUMAN)
    # De nieuwe trekken de oude niet in: elke sleutel heeft een eigen vrijgegeven versie.
    assert {key: refs.released_master(key) for key in KNOWN_MASTER_ROLES} == released

    # Een bestand van S01 of L01 wordt nooit als S02 of L02 uitgegeven, en andersom ook niet.
    for color, old, new in (("navy", "VIS-S01", "VIS-S02"), ("teal", "VIS-L01", "VIS-L02")):
        with pytest.raises(ValidationError, match=f"al master {old} .versie 1.. Eén beeld kan geen twee merkmasters"):
            import_style(refs, png_bytes(color), key=new)
    for color, new, old in (("olive", "VIS-S02", "VIS-S01"), ("maroon", "VIS-L02", "VIS-L01")):
        with pytest.raises(ValidationError, match=f"al master {new} .versie 1.. Eén beeld kan geen twee merkmasters"):
            import_style(refs, png_bytes(color), key=old)
    assert len(refs.masters()) == 4
    assert backend.check_integrity() == []


def test_family_portrait_is_always_a_character_reference(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict
) -> None:
    assert FAMILY_PORTRAIT_KEY == "FAMILY-PORTRAIT"  # vast: de engine en de database gebruiken precies deze sleutel
    for role, image in (("location", "img_forest"), ("object", "img_lamp")):
        with pytest.raises(ValidationError, match="is het gezinsportret; de rol daarvan is altijd 'Personage'"):
            refs.add_reference(project.id, FAMILY_PORTRAIT_KEY, role, cast[image], is_mock=False)
    # Als stijl- of layoutreferentie kan de sleutel al niet: zo'n proefstand-in heet MOCK-....
    with pytest.raises(ValidationError, match="proefstand-in"):
        refs.add_reference(project.id, FAMILY_PORTRAIT_KEY, "style_master", cast["img_style"], is_mock=True)
    assert refs.references(project.id, include_archived=True) == []

    real = add_portrait(refs, project.id, cast["img_mila"])
    fake = add_portrait(refs, project.id, cast["img_mock"], is_mock=True)
    assert [(r.ref_key, r.role, r.version_no, r.is_mock, r.status) for r in (real, fake)] == [
        ("FAMILY-PORTRAIT", "character", 1, False, "candidate"),
        ("FAMILY-PORTRAIT", "character", 2, True, "candidate"),  # in een proef dezelfde sleutel, herkenbaar als nep
    ]
    # Ook buiten de service om weigert de database een andere rol (onder een andere sleutel niet).
    insert = (
        "INSERT INTO project_references (project_id, ref_key, role, version_no, image_id, is_mock, created_at)"
        " VALUES (?, ?, 'object', 3, ?, 0, ?)"
    )
    assert accepted_by_database(backend, insert, (project.id, "OBJ-LAMP", cast["img_lamp"], utc_now()))
    assert not accepted_by_database(backend, insert, (project.id, FAMILY_PORTRAIT_KEY, cast["img_lamp"], utc_now()))


@both_ways
@pytest.mark.parametrize("is_mock", [False, True], ids=["echt", "nep"])
def test_family_portrait_is_never_provisional(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict, is_mock: bool
) -> None:
    portrait = add_portrait(refs, project.id, cast["img_mock" if is_mock else "img_mila"], is_mock=is_mock)
    child = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila2"], is_mock=False)
    before = recorded(backend, project.id)
    for decider in (ENGINE, "Engine:Runner", HUMAN):
        with pytest.raises(ValidationError, match="Het gezinsportret wordt nooit 'voorlopig'. De ouder .* laatste ja"):
            refs.set_reference_status(portrait.id, "provisional", decided_by=decider, note="Controle geslaagd")
    assert recorded(backend, project.id) == before  # geen besluit en geen logregel
    # Ook buiten de service om weigert de database het; voor elke andere referentie mag de engine dit wel.
    assert accepted_by_database(backend, DECIDE, ("provisional", ENGINE, utc_now(), child.id))
    assert not accepted_by_database(backend, DECIDE, ("provisional", ENGINE, utc_now(), portrait.id))
    # Tot een mens beslist, blijft het de kandidaat van dit project.
    assert refs.current_references(project.id)[FAMILY_PORTRAIT_KEY] == portrait
    assert portrait.status == "candidate"


@both_ways
@pytest.mark.parametrize("is_mock", [False, True], ids=["echt", "nep"])
def test_only_a_human_decides_the_family_portrait(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict, is_mock: bool
) -> None:
    images = [cast["img_mila"], cast["img_mila2"]]
    first = add_portrait(refs, project.id, images[0], is_mock=is_mock)
    child = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_style"], is_mock=False)
    before = recorded(backend, project.id)
    for status in ("approved", "rejected"):
        for decider in (ENGINE, "ENGINE:Runner", "\u200bengine:runner"):
            with pytest.raises(ValidationError, match="Over het gezinsportret beslist alleen een mens"):
                refs.set_reference_status(first.id, status, decided_by=decider, note="De controle zegt dit (fictief)")
    assert recorded(backend, project.id) == before
    # De database weigert de engine ook zelf; een andere kandidaat mag de engine wel afkeuren.
    assert accepted_by_database(backend, DECIDE, ("rejected", ENGINE, utc_now(), child.id))
    assert not accepted_by_database(backend, DECIDE, ("rejected", ENGINE, utc_now(), first.id))
    assert not accepted_by_database(backend, DECIDE, ("approved", ENGINE, utc_now(), first.id))
    assert accepted_by_database(backend, DECIDE, ("rejected", HUMAN, utc_now(), first.id))

    # Is het niet goed genoeg, dan maakt de engine een nieuwe versie; een mens zegt nee en ja.
    second = add_portrait(refs, project.id, images[1], is_mock=is_mock)
    assert (second.version_no, second.status) == (2, "candidate")
    no = refs.set_reference_status(first.id, "rejected", decided_by=HUMAN, note="Opa mist zijn bril (fictief)")
    yes = refs.set_reference_status(second.id, "approved", decided_by=HUMAN, note="Zo zijn wij (fictief)")
    assert (no.status, no.decided_by, no.decision_note) == ("rejected", HUMAN, "Opa mist zijn bril (fictief)")
    assert (yes.status, yes.decided_by, yes.decision_note) == ("approved", HUMAN, "Zo zijn wij (fictief)")
    assert refs.current_references(project.id)[FAMILY_PORTRAIT_KEY] == yes

    # Aan een ja of een nee van een mens verandert de engine niets, ook niet met 'hetzelfde nog eens'.
    before = recorded(backend, project.id)
    for reference in (no, yes):
        for status in ("provisional", "approved", "rejected"):
            with pytest.raises(ValidationError, match="gezinsportret"):
                refs.set_reference_status(reference.id, status, decided_by=ENGINE, note="Toch anders (fictief)")
    assert refs.set_reference_status(second.id, "approved", decided_by=HUMAN) == yes  # een mens nog eens: niets nieuws
    assert recorded(backend, project.id) == before
    # Een mens mag op een ja terugkomen.
    assert refs.set_reference_status(second.id, "rejected", decided_by=HUMAN, note="Toch niet").status == "rejected"
    assert FAMILY_PORTRAIT_KEY not in refs.current_references(project.id)
    decisions = [e for e in project_events(backend, project.id) if e.action == "reference.status_changed"]
    assert [(e.subject_id, e.details["old"], e.details["new"], e.actor) for e in decisions] == [
        (first.id, "candidate", "rejected", HUMAN),
        (second.id, "candidate", "approved", HUMAN),
        (second.id, "approved", "rejected", HUMAN),
    ]


@both_ways
def test_engine_does_not_reject_the_portrait_by_a_detour(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict
) -> None:
    """Een afkeuring geldt voor het bestand. Via een andere referentie met precies hetzelfde beeld zou de engine het
    gezinsportret dus toch kunnen afkeuren, nog voordat de ouder het heeft gezien."""
    portrait = add_portrait(refs, project.id, cast["img_mila"])
    side = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    refusal = r"in dit project het gezinsportret \(versie 1\).* Dat besluit is aan een mens"
    with pytest.raises(ValidationError, match=refusal):
        refs.set_reference_status(side.id, "rejected", decided_by=ENGINE, note="Te donker (fictief)")
    # Ook als het portret gearchiveerd is: wordt het teruggezet, dan telt het weer mee.
    refs.set_reference_archived(portrait.id, True, actor=HUMAN)
    with pytest.raises(ValidationError, match=refusal):
        refs.set_reference_status(side.id, "rejected", decided_by=ENGINE)
    refs.set_reference_archived(portrait.id, False, actor=HUMAN)
    assert refs.get_reference(side.id).status == "candidate"
    # 'Voorlopig' mag de andere referentie wel worden: dat zegt niets over het portret.
    assert refs.set_reference_status(side.id, "provisional", decided_by=ENGINE).status == "provisional"
    assert refs.current_references(project.id)[FAMILY_PORTRAIT_KEY] == portrait

    # Het portret van een ander gezin (hetzelfde bestand in een ander project) houdt niets tegen.
    other = backend.projects.create("Emma en de vuurtoren (fictief)")
    copy = backend.images.import_reference(other.id, png_bytes("red"))
    elsewhere = refs.add_reference(other.id, "CHILD-MAIN", "character", copy.id, is_mock=False)
    assert refs.set_reference_status(elsewhere.id, "rejected", decided_by=ENGINE).status == "rejected"

    # Heeft een mens het portret afgekeurd, dan is het besluit genomen en mag de engine de andere ook afkeuren.
    refs.set_reference_status(portrait.id, "rejected", decided_by=HUMAN, note="Lijkt niet (fictief)")
    rejected = refs.set_reference_status(side.id, "rejected", decided_by=ENGINE, note="Portret afgekeurd (fictief)")
    assert rejected.status == "rejected"


def test_set_reference_status_in_rolls_back_with_the_transaction(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict
) -> None:
    """Zoals de orchestrator het in ronde 5 doet: het ja op het portret en de status van de productie samen."""
    portrait = add_portrait(refs, project.id, cast["img_mila"])
    with backend.db.write() as conn:  # een productie die op een mens wacht
        job_id = rows.job(conn, project.id, rows.submission(conn, project.id), status="needs_input")
    before = recorded(backend, project.id)

    # Onderbroken na het besluit: het besluit en de logregels zijn weg, precies alsof er niets is gebeurd.
    with pytest.raises(RuntimeError, match="onderbroken"), backend.db.write() as conn:
        decided = set_reference_status_in(conn, portrait.id, "approved", decided_by=HUMAN, note="Ja (fictief)")
        assert (decided.status, decided.decided_by) == ("approved", HUMAN)  # in de transactie staat het er al
        logged = conn.execute("SELECT COUNT(*) FROM events WHERE project_id = ?", (project.id,)).fetchone()[0]
        assert logged == len(before[-1]) + 1  # en de logregel ook
        set_status_in(conn, job_id, "queued", actor=HUMAN)
        raise RuntimeError("onderbroken (gesimuleerd)")
    assert recorded(backend, project.id) == before
    assert refs.get_reference(portrait.id) == portrait

    # Weigert het tweede deel, dan gaat het eerste ook niet door. In beide volgordes.
    with pytest.raises(ValidationError, match="kan niet"), backend.db.write() as conn:
        set_reference_status_in(conn, portrait.id, "approved", decided_by=HUMAN)
        set_status_in(conn, job_id, "approved", actor=HUMAN)
    with pytest.raises(ValidationError, match="beslist alleen een mens"), backend.db.write() as conn:
        set_status_in(conn, job_id, "queued", actor=HUMAN)
        set_reference_status_in(conn, portrait.id, "approved", decided_by=ENGINE)
    assert recorded(backend, project.id) == before

    # Gaat alles goed, dan is alles samen vastgelegd.
    with backend.db.write() as conn:
        set_reference_status_in(conn, portrait.id, "approved", decided_by=HUMAN, note="Ja (fictief)")
        set_status_in(conn, job_id, "queued", actor=HUMAN)
    assert refs.get_reference(portrait.id).status == "approved"
    assert backend.production.get_job(job_id).status == "queued"
    new = project_events(backend, project.id, prefix="")[len(before[-1]) :]
    assert [event.action for event in new] == ["reference.status_changed", "job.status_changed"]


def test_method_and_function_give_the_same_result_and_events(backend: Backend) -> None:
    """Dezelfde besluiten in twee projecten naast elkaar: in het ene met de methode, in het andere met de functie."""
    outcomes = []
    for title, kind in (("Emma (fictief)", ReferenceService), ("Lucas (fictief)", _DecidesOnAnOpenConnection)):
        project_id = backend.projects.create(title).id
        service = kind(backend.db, backend.files)
        images = [backend.images.import_reference(project_id, png_bytes(color)).id for color in ("navy", "teal")]
        child = service.add_reference(project_id, "CHILD-MAIN", "character", images[0], is_mock=False)
        portrait = add_portrait(service, project_id, images[1])
        results = [
            service.set_reference_status(child.id, "provisional", decided_by=ENGINE, note="  Controle geslaagd "),
            service.set_reference_status(child.id, "provisional", decided_by=ENGINE),  # nog eens: geen logregel
            service.set_reference_status(child.id, "approved", decided_by=f" {HUMAN} "),
            service.set_reference_status(portrait.id, "rejected", decided_by=HUMAN, note="Nee (fictief)"),
        ]
        refusals = []
        for reference, status, decider in (
            (child, "candidate", HUMAN),
            (child, "rejected", ENGINE),
            (child, "gekozen", HUMAN),
            (portrait, "provisional", ENGINE),
            (portrait, "approved", HUMAN),
        ):
            with pytest.raises(ValidationError) as refused:
                service.set_reference_status(reference.id, status, decided_by=decider)
            refusals.append(str(refused.value))
        events = [e for e in project_events(backend, project_id) if e.action == "reference.status_changed"]
        assert [e.subject_id for e in events] == [child.id, child.id, portrait.id]
        outcomes.append(
            (
                [(r.ref_key, r.version_no, r.status, r.decided_by, r.decision_note) for r in results],
                refusals,
                [(e.actor, e.subject_type, e.details) for e in events],
            )
        )
    assert outcomes[0] == outcomes[1]


@both_ways
def test_database_refusal_of_a_decision_is_a_clean_input_error(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Komt een besluit van de engine over het portret toch langs de controle van de service, dan houdt de database
    het tegen. Ook dan een nette Nederlandse fout, en er is niets opgeslagen."""
    portrait = add_portrait(refs, project.id, cast["img_mila"])
    before = recorded(backend, project.id)
    monkeypatch.setattr(references_module, "_family_portrait_problem", lambda status, decider: "")
    monkeypatch.setattr(references_module, "_portrait_file", lambda conn, project_id, sha256: None)
    for status in ("provisional", "rejected"):
        with pytest.raises(ValidationError, match="De database weigert dit: project_references: .*gezinsportret"):
            refs.set_reference_status(portrait.id, status, decided_by=ENGINE)
    assert recorded(backend, project.id) == before


@both_ways
@pytest.mark.parametrize(
    ("name", "message"),
    [
        (None, "mag niet leeg zijn"),
        ("  \n", "mag niet leeg zijn"),
        ("\u200b\u2060", "mag niet leeg zijn: er staan alleen onzichtbare"),
        ("\u0301", "mag niet leeg zijn: er staan alleen onzichtbare"),
        ("Tester\x00", "niet kan worden opgeslagen"),
        ("\ud800", "niet kan worden opgeslagen"),
        (["Tester"], "moet tekst zijn"),
        (7, "moet tekst zijn"),
    ],
    ids=["none", "witruimte", "onzichtbaar", "los_accent", "nul", "half_teken", "lijst", "getal"],
)
def test_a_decision_needs_a_name_you_can_see(
    backend: Backend, project: Project, refs: ReferenceService, cast: dict, name: object, message: str
) -> None:
    """Een besluit van een mens is alleen iets waard als er staat wie het nam."""
    master = import_style(refs, png_bytes("navy"))
    child = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    portrait = add_portrait(refs, project.id, cast["img_mila2"])
    before, masters = recorded(backend, project.id), refs.masters()
    for call in (
        lambda: import_style(refs, png_bytes("teal"), imported_by=name),
        lambda: refs.release_master(master.id, released_by=name),  # type: ignore[arg-type]
        lambda: refs.retire_master(master.id, retired_by=name),  # type: ignore[arg-type]
        lambda: refs.set_reference_status(child.id, "approved", decided_by=name),  # type: ignore[arg-type]
        lambda: refs.set_reference_status(portrait.id, "approved", decided_by=name),  # type: ignore[arg-type]
    ):
        with pytest.raises(ValidationError, match=message):
            call()
    assert (recorded(backend, project.id), refs.masters()) == (before, masters)
    # Een naam met een accent of in een ander schrift is gewoon een naam.
    for reference, person in ((child, "Beoordelaar één"), (portrait, "Проверка")):
        assert refs.set_reference_status(reference.id, "approved", decided_by=person).decided_by == person


@both_ways
def test_the_engine_does_not_pass_as_a_human_with_invisible_characters(
    project: Project, refs: ReferenceService, cast: dict
) -> None:
    master = import_style(refs, png_bytes("navy"))
    child = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    for name in ("\u200bengine:runner", "eng\u00adine:runner", "Engine :runner", "\ufeffENGINE:runner"):
        with pytest.raises(ValidationError, match="moet een mens zijn"):
            refs.release_master(master.id, released_by=name)
        with pytest.raises(ValidationError, match="Alleen een mens kan een referentie goedkeuren"):
            refs.set_reference_status(child.id, "approved", decided_by=name)
    # 'engine' zonder dubbele punt vooraan is gewoon tekst in een naam.
    assert refs.release_master(master.id, released_by="Test-engineer (fictief)").status == "released"


@both_ways
def test_absurd_values_give_a_short_dutch_message(project: Project, refs: ReferenceService, cast: dict) -> None:
    """Een getal met duizenden cijfers of een lijst die heel diep in elkaar zit, kan Python niet als tekst schrijven.
    Ook dan volgt een nette, korte melding."""
    child = refs.add_reference(project.id, "CHILD-MAIN", "character", cast["img_mila"], is_mock=False)
    deep: list = []
    for _ in range(100_000):
        deep = [deep]
    for value in (10**5000, deep, "x" * 100_000, b"approved", {"status": "approved"}, float("nan")):
        for call in (
            lambda value=value: refs.set_reference_status(child.id, value, decided_by=HUMAN),
            lambda value=value: import_style(refs, png_bytes("navy"), key=value),
            lambda value=value: import_style(refs, png_bytes("navy"), role=value),
            lambda value=value: refs.add_reference(project.id, value, "character", cast["img_mila"], is_mock=False),
            lambda value=value: refs.references(project.id, role=value),
            lambda value=value: refs.released_master(value),
        ):
            with pytest.raises(ValidationError) as refused:
                call()
            assert len(str(refused.value)) < 300
    assert refs.get_reference(child.id) == child and refs.masters() == []
