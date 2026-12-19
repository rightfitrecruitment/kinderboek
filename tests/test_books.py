"""Tests voor de opslag van het boek: opmaak, drukspecificatie en exports (``backend.books``)."""

from __future__ import annotations

import sqlite3

import pytest
from engine_helpers import TEST_ACTOR, make_book
from helpers import png_bytes

from kinderboek import engine
from kinderboek.core import Backend, BookExport, NotFoundError, Project, ValidationError
from kinderboek.core.taxonomy import DEFAULT_BOOK_LAYOUT, DEFAULT_SCENE_LAYOUT

PRODUCT = "boek_hc_21x21"
#: Een volledige set maten van de drukker (testwaarden).
PRINTER_DIMENSIONS = {
    "page_width_mm": 218.5,
    "page_height_mm": 216,
    "cover_base_width_mm": 478.5,
    "cover_height_mm": 255,
    "cover_wrap_mm": 20,
}
#: Een "PDF" die alleen met %PDF- begint. Vroeger kon record_export zo'n bestand als export vastleggen
#: (audit 18-12-2026, bevinding O1); nu weigert de kern dat.
FAKE_PDF = b"%PDF-1.4\n% geen boek (testbestand)\n%%EOF\n"


# ------------------------------------------------------------------ opmaak


def test_project_without_saved_layout_has_none(backend: Backend, project: Project) -> None:
    assert backend.books.get_layout(project.id) is None
    assert backend.books.layout_history(project.id) == []


def test_saving_a_layout_fills_in_defaults(backend: Backend, project: Project) -> None:
    scene = backend.scenes.create(project.id, "De tuin")

    layout = backend.books.save_layout(
        project.id,
        {"title": "  Mila   en de ster ", "scenes": {scene.id: {"template": "page"}}},
        change_note="eerste opzet",
        actor="Sanne",
    )

    assert layout.version_no == 1
    assert (layout.change_note, layout.created_by) == ("eerste opzet", "Sanne")
    assert layout.data["title"] == "Mila en de ster"
    assert layout.data["page_count"] == DEFAULT_BOOK_LAYOUT["page_count"]
    assert layout.data["cover"] == DEFAULT_BOOK_LAYOUT["cover"]
    # Een scène krijgt altijd alle vier de instellingen; de sleutel is het scènenummer als tekst.
    assert layout.data["scenes"] == {str(scene.id): {**DEFAULT_SCENE_LAYOUT, "template": "page"}}
    assert backend.books.get_layout(project.id) == layout


def test_layout_versions_are_append_only(backend: Backend, project: Project) -> None:
    first = backend.books.save_layout(project.id, {"font_size": 16})
    same = backend.books.save_layout(project.id, {"font_size": 16})  # niets gewijzigd: geen nieuwe versie
    second = backend.books.save_layout(project.id, {"font_size": 18}, change_note="groter")

    assert same == first
    assert (first.version_no, second.version_no) == (1, 2)
    assert [version.version_no for version in backend.books.layout_history(project.id)] == [2, 1]
    assert backend.books.get_layout_version(first.id).data["font_size"] == 16
    assert backend.books.get_layout(project.id).data["font_size"] == 18

    actions = [event.action for event in backend.projects.events(project.id)]
    assert actions.count("book.layout_saved") == 2


@pytest.mark.parametrize(
    "data",
    [
        {"onbekend": 1},
        {"page_count": 0},
        {"page_count": "veel"},
        {"page_count": True},
        {"page_count": 100_000},
        {"font_size": 17},
        {"cover": {"color": "blauw"}},
        {"cover": {"layout": "rond"}},
        {"cover": {"extra": 1}},
        {"cover": "voorkant"},
        {"scenes": {"x": {}}},
        {"scenes": {"1": {"template": "poster"}}},
        {"scenes": {"1": {"text_style": "neon"}}},
        {"scenes": {"1": {"kleur": "rood"}}},
        {"scenes": []},
        {"title": "x" * 2001},
    ],
)
def test_invalid_layout_is_rejected(backend: Backend, project: Project, data: dict) -> None:
    backend.scenes.create(project.id, "Scène één")
    with pytest.raises(ValidationError):
        backend.books.save_layout(project.id, data)
    assert backend.books.get_layout(project.id) is None


def test_layout_must_be_a_dict(backend: Backend, project: Project) -> None:
    with pytest.raises(ValidationError):
        backend.books.save_layout(project.id, ["spread"])  # type: ignore[arg-type]


def test_layout_may_only_refer_to_its_own_project(backend: Backend, project: Project) -> None:
    other = backend.projects.create("Ander boek")
    foreign_scene = backend.scenes.create(other.id, "Elders")
    foreign_image = backend.images.import_reference(other.id, png_bytes("green"))
    own_image = backend.images.import_reference(project.id, png_bytes("red"))

    with pytest.raises(ValidationError, match="hoort niet bij dit project"):
        backend.books.save_layout(project.id, {"scenes": {foreign_scene.id: {}}})
    with pytest.raises(ValidationError, match="omslagbeeld hoort niet"):
        backend.books.save_layout(project.id, {"cover": {"image_id": foreign_image.id}})
    with pytest.raises(ValidationError, match="omslagbeeld hoort niet"):
        backend.books.save_layout(project.id, {"cover": {"image_id": 999_999}})

    saved = backend.books.save_layout(project.id, {"cover": {"image_id": own_image.id}})
    assert saved.data["cover"]["image_id"] == own_image.id

    backend.images.set_archived(own_image.id, True)
    with pytest.raises(ValidationError, match="gearchiveerd"):
        backend.books.save_layout(project.id, {"cover": {"image_id": own_image.id}, "font_size": 18})


def test_rejected_image_cannot_be_chosen_for_the_cover(backend: Backend, project: Project) -> None:
    image = backend.images.import_generated(project.id, png_bytes("blue"), "omslag.png")
    backend.images.set_status(image.id, "rejected")

    with pytest.raises(ValidationError, match="afgekeurd"):
        backend.books.save_layout(project.id, {"cover": {"image_id": image.id}})

    # Aangescherpt (statusregels, migratie 0004): een afgekeurd beeld wordt pas weer kandidaat na
    # een nieuwe, positieve beoordeling. Eerst die beoordeling dus, dan pas terug naar kandidaat.
    backend.reviews.add_review(image.id, "approved", notes="Toch bruikbaar als omslag.")
    backend.images.set_status(image.id, "candidate")
    assert backend.books.save_layout(project.id, {"cover": {"image_id": image.id}}).data["cover"]["image_id"] == image.id


def test_cover_follows_rejected_file_rule(backend: Backend, project: Project) -> None:
    """Hetzelfde bestand is hetzelfde plaatje (``images.rejected_file_problem``), ook op het omslag (controle G-2).

    Een kopie van een beeld dat later is afgekeurd (een tweede import zonder scène, of een referentie)
    wordt geen omslag, en een opmaak met zo'n omslag wordt niet opnieuw opgeslagen. Een nieuwe, positieve
    beoordeling van het afgekeurde beeld zelf geeft het bestand weer vrij.
    """
    scene = backend.scenes.create(project.id, "De tuin")
    data = png_bytes("blue")
    original = backend.images.import_generated(project.id, data, "tuin.png", scene_id=scene.id)
    twin = backend.images.import_generated(project.id, data, "omslag.png")  # zelfde bestand, zonder scène
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"role": "Hoofdpersoon"})
    reference = backend.images.add_reference_from(original.id, [mila.id])
    layout = backend.books.save_layout(project.id, {"cover": {"image_id": twin.id}})

    backend.reviews.add_review(original.id, "rejected", notes="Mila heeft drie armen.")
    backend.images.set_status(original.id, "rejected")
    for cover in (twin, reference):
        with pytest.raises(ValidationError, match="Het gekozen omslagbeeld kan niet worden gebruikt") as refusal:
            backend.books.save_layout(project.id, {"cover": {"image_id": cover.id}, "font_size": 18})
        assert f"afgekeurd (afbeelding #{original.id})" in str(refusal.value)
    assert backend.books.layout_history(project.id) == [layout]

    backend.reviews.add_review(original.id, "approved", notes="Bij nader inzien toch goed.")
    saved = backend.books.save_layout(project.id, {"cover": {"image_id": reference.id}, "font_size": 18})
    assert (saved.version_no, saved.data["cover"]["image_id"]) == (2, reference.id)


def test_layout_of_unknown_project(backend: Backend) -> None:
    with pytest.raises(NotFoundError):
        backend.books.get_layout(12345)
    with pytest.raises(NotFoundError):
        backend.books.save_layout(12345, {})


def test_database_refuses_to_change_or_delete_layout_versions(backend: Backend, project: Project) -> None:
    backend.books.save_layout(project.id, {})
    for statement in (
        "UPDATE book_layout_versions SET data = '{}'",
        "DELETE FROM book_layout_versions",
    ):
        with pytest.raises(sqlite3.IntegrityError), backend.db.write() as conn:
            conn.execute(statement)


# -------------------------------------------------------- drukspecificatie


def test_print_spec_is_versioned_per_product(backend: Backend) -> None:
    assert backend.books.get_print_spec(PRODUCT) is None

    first = backend.books.save_print_spec(PRODUCT, {"page_width_mm": "218,5", "page_height_mm": 216}, confirmed=False)
    same = backend.books.save_print_spec(PRODUCT, {"page_width_mm": 218.5, "page_height_mm": 216.0}, confirmed=False)
    second = backend.books.save_print_spec(
        PRODUCT,
        PRINTER_DIMENSIONS,
        confirmed=True,
        source_note="Productenlijst van de drukker, 14-12-2026",
        actor="Sanne",
    )

    assert first.data == {"page_width_mm": 218.5, "page_height_mm": 216.0}
    assert same == first
    assert (first.version_no, first.is_confirmed) == (1, False)
    assert (second.version_no, second.is_confirmed, second.created_by) == (2, True, "Sanne")
    assert backend.books.get_print_spec(PRODUCT) == second
    assert [version.version_no for version in backend.books.print_spec_history(PRODUCT)] == [2, 1]
    assert backend.books.get_print_spec("ander_product") is None


def test_confirming_a_print_spec_requires_a_source(backend: Backend) -> None:
    with pytest.raises(ValidationError, match="waar de maten vandaan komen"):
        backend.books.save_print_spec(PRODUCT, PRINTER_DIMENSIONS, confirmed=True)
    with pytest.raises(ValidationError, match="waar de maten vandaan komen"):
        backend.books.save_print_spec(PRODUCT, PRINTER_DIMENSIONS, confirmed=True, source_note="   ")
    assert backend.books.get_print_spec(PRODUCT) is None


@pytest.mark.parametrize("left_out", [*PRINTER_DIMENSIONS, None])
def test_confirming_requires_every_dimension_of_the_printer(backend: Backend, left_out: str | None) -> None:
    """Zonder alle maten zou "bevestigd" ook gelden voor waarden die niemand heeft overgenomen."""
    data = {} if left_out is None else {key: value for key, value in PRINTER_DIMENSIONS.items() if key != left_out}

    with pytest.raises(ValidationError, match="alle maten van de drukker"):
        backend.books.save_print_spec(PRODUCT, data, confirmed=True, source_note="portal, 15-12-2026")
    assert backend.books.get_print_spec(PRODUCT) is None

    # Onbevestigd vastleggen mag wél met een deel van de maten; de eigen marges zijn nooit verplicht.
    assert backend.books.save_print_spec(PRODUCT, data, confirmed=False).is_confirmed is False
    # Aangescherpt (bevinding O2): bevestigen kan alleen met de naam van wie bevestigt.
    confirmed = backend.books.save_print_spec(
        PRODUCT, PRINTER_DIMENSIONS, confirmed=True, source_note="portal", actor="Sanne"
    )
    assert confirmed.is_confirmed


@pytest.mark.parametrize(
    "data",
    [
        {"page_width_mm": 0},
        {"page_width_mm": -5},
        {"page_width_mm": "breed"},
        {"page_width_mm": float("nan")},
        {"page_width_mm": float("inf")},
        {"page_width_mm": True},
        {"page_width_mm": 2180},  # tikfout: tien keer te groot
        {"cover_height_mm": 1e9},
        {"dikte": 3},
    ],
)
def test_invalid_print_spec_is_rejected(backend: Backend, data: dict) -> None:
    with pytest.raises(ValidationError):
        backend.books.save_print_spec(PRODUCT, data, confirmed=False)


def test_print_spec_needs_a_product(backend: Backend) -> None:
    with pytest.raises(ValidationError):
        backend.books.save_print_spec("  ", {}, confirmed=False)


def test_database_refuses_to_change_print_spec_versions(backend: Backend) -> None:
    backend.books.save_print_spec(PRODUCT, {"page_width_mm": 218}, confirmed=False)
    for statement in ("UPDATE print_spec_versions SET is_confirmed = 1", "DELETE FROM print_spec_versions"):
        with pytest.raises(sqlite3.IntegrityError), backend.db.write() as conn:
            conn.execute(statement)


# ----------------------------------------------------------------- exports
#
# Aangescherpt (audit 18-12-2026, bevinding O1): een export kan niet meer los worden vastgelegd met
# record_export en zelfgemaakte bestanden. Deze tests maken daarom een echt (klein) boek en exporteren
# het via de exportpoort (engine.export_final -> begin_export + complete_export). De poort zelf wordt
# getest in tests/test_integrity_export.py.


def exported(backend: Backend, project: Project, **options) -> BookExport:
    """Een klein, compleet boek, geëxporteerd langs de gewone weg."""
    make_book(backend, project, ["spread"])
    return engine.export_final(backend, project.id, actor=TEST_ACTOR, **options)


def test_export_is_recorded_with_both_files(backend: Backend, project: Project) -> None:
    export = exported(backend, project, note="eerste proefdruk")
    interior = backend.books.export_path(export, "interior").read_bytes()
    cover = backend.books.export_path(export, "cover").read_bytes()

    assert (export.page_count, export.note, export.created_by, export.kind) == (24, "eerste proefdruk", TEST_ACTOR, "final")
    assert (export.interior_bytes, export.cover_bytes) == (len(interior), len(cover))
    assert interior.startswith(b"%PDF-") and cover.startswith(b"%PDF-")
    assert export.manifest["page_count"] == 24 and export.manifest["project_id"] == project.id
    assert export.layout_version_id == backend.books.get_layout(project.id).id
    assert export.print_spec_version_id == backend.books.get_print_spec("boek_hc_21x21").id
    assert (backend.books.read_export(export, "interior"), backend.books.read_export(export, "cover")) == (interior, cover)
    assert backend.books.get_export(export.id) == export
    assert backend.books.list_exports(project.id) == [export]
    attempt = backend.books.get_export_attempt(export.attempt_id)
    assert (attempt.status, attempt.export_id, attempt.created_by, attempt.reasons) == ("completed", export.id, TEST_ACTOR, [])
    assert [event.action for event in backend.projects.events(project.id)[:2]] == ["book.exported", "book.export_started"]
    assert backend.check_integrity() == []


def test_exports_are_listed_newest_first(backend: Backend, project: Project) -> None:
    first = exported(backend, project)
    second = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert [export.id for export in backend.books.list_exports(project.id)] == [second.id, first.id]
    assert first.attempt_id != second.attempt_id  # elke export komt uit een eigen poging


def test_the_old_way_of_recording_an_export_is_refused(backend: Backend, project: Project) -> None:
    """record_export legde vroeger elke aangeleverde "PDF" vast; nu weigert hij altijd, en legt niets vast."""
    make_book(backend, project, ["spread"])
    layout = backend.books.get_layout(project.id)
    spec = backend.books.get_print_spec("boek_hc_21x21")

    with pytest.raises(ValidationError, match="exportpoort"):
        backend.books.record_export(
            project.id,
            interior_pdf=FAKE_PDF,
            cover_pdf=FAKE_PDF,
            page_count=24,
            manifest={},
            layout_version_id=layout.id,
            print_spec_version_id=spec.id,
            actor=TEST_ACTOR,
        )
    assert backend.books.list_exports(project.id) == []
    assert backend.books.list_export_attempts(project.id) == []
    assert list(backend.data_dir.rglob("*.pdf")) == []


def test_beginning_an_export_checks_its_input(backend: Backend, project: Project) -> None:
    with pytest.raises(NotFoundError):
        backend.books.begin_export(98765, actor=TEST_ACTOR)
    with pytest.raises(ValidationError, match="soort export"):
        backend.books.begin_export(project.id, actor=TEST_ACTOR, kind="proef")
    with pytest.raises(ValidationError, match="naam"):
        backend.books.begin_export(project.id, actor="   ")
    assert backend.books.list_export_attempts(project.id) == []


def test_database_refuses_to_change_or_delete_exports(backend: Backend, project: Project) -> None:
    export = exported(backend, project)
    for statement in (
        "UPDATE book_exports SET page_count = 99",
        "UPDATE book_exports SET attempt_id = NULL",
        "DELETE FROM book_exports",
    ):
        with pytest.raises(sqlite3.IntegrityError), backend.db.write() as conn:
            conn.execute(statement)
    with backend.db.write() as conn:  # archiveren mag wél
        conn.execute("UPDATE book_exports SET is_archived = 1 WHERE id = ?", (export.id,))
    assert backend.books.list_exports(project.id) == []
    assert [item.id for item in backend.books.list_exports(project.id, include_archived=True)] == [export.id]


def test_integrity_check_reports_a_missing_export_file(backend: Backend, project: Project) -> None:
    export = exported(backend, project)
    backend.books.export_path(export, "cover").unlink()

    problems = backend.check_integrity()

    assert len(problems) == 1
    assert "omslag" in problems[0] and f"#{export.id}" in problems[0]


def test_damaged_or_missing_export_file_is_never_handed_out(backend: Backend, project: Project) -> None:
    """Wat naar de drukker gaat, moet het vastgelegde bestand zijn: liever een foutmelding dan een kapotte PDF."""
    export = exported(backend, project)
    path = backend.books.export_path(export, "interior")
    damaged = bytearray(path.read_bytes())
    damaged[len(damaged) // 2] ^= 0xFF  # even groot, andere inhoud
    path.write_bytes(bytes(damaged))
    backend.books.export_path(export, "cover").unlink()

    with pytest.raises(ValidationError, match="beschadigd"):
        backend.books.read_export(export, "interior")
    with pytest.raises(NotFoundError, match="ontbreekt"):
        backend.books.read_export(export, "cover")


def test_new_export_repairs_a_damaged_file_with_the_same_content(backend: Backend, project: Project) -> None:
    """Dezelfde inhoud heeft dezelfde bestandsnaam: een nieuwe export mag niet naar een kapot bestand wijzen."""
    first = exported(backend, project)
    path = backend.books.export_path(first, "interior")
    original = path.read_bytes()
    damaged = bytearray(original)
    damaged[len(damaged) // 2] ^= 0xFF
    path.write_bytes(bytes(damaged))
    assert backend.check_integrity() != []

    second = engine.export_final(backend, project.id, actor=TEST_ACTOR)  # hetzelfde boek: precies dezelfde bestanden

    assert second.interior_sha256 == first.interior_sha256
    assert path.read_bytes() == original
    assert backend.books.read_export(first, "interior") == original
    assert backend.check_integrity() == []
    # Een herstel gebeurt nooit stilletjes: het staat in het logboek, bij de nieuwe export.
    [repair] = [event for event in backend.projects.events(project.id) if event.action == "file.repaired"]
    assert (repair.subject_type, repair.subject_id, repair.details["problem"]) == ("book_export", second.id, "corrupt")
    assert repair.details["export_ids"] == [first.id, second.id]


def test_unknown_export_part(backend: Backend, project: Project) -> None:
    export = exported(backend, project)
    with pytest.raises(ValidationError):
        backend.books.export_path(export, "rug")
    with pytest.raises(ValidationError):
        backend.books.read_export(export, "rug")
