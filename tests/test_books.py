"""Tests voor de opslag van het boek: opmaak, drukspecificatie en exports (``backend.books``)."""

from __future__ import annotations

import sqlite3

import pytest
from helpers import png_bytes

from kinderboek.core import Backend, NotFoundError, Project, ValidationError
from kinderboek.core.taxonomy import DEFAULT_BOOK_LAYOUT, DEFAULT_SCENE_LAYOUT

PRODUCT = "boek_hc_21x21"
PDF_A = b"%PDF-1.4\n% binnenwerk (testbestand)\n%%EOF\n"
PDF_B = b"%PDF-1.4\n% omslag (testbestand)\n%%EOF\n"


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
        {"page_width_mm": 218.5, "page_height_mm": 216},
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
        backend.books.save_print_spec(PRODUCT, {"page_width_mm": 218}, confirmed=True)
    assert backend.books.get_print_spec(PRODUCT) is None


@pytest.mark.parametrize(
    "data",
    [
        {"page_width_mm": 0},
        {"page_width_mm": -5},
        {"page_width_mm": "breed"},
        {"page_width_mm": float("nan")},
        {"page_width_mm": float("inf")},
        {"page_width_mm": True},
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


def test_export_is_recorded_with_both_files(backend: Backend, project: Project) -> None:
    layout = backend.books.save_layout(project.id, {})
    spec = backend.books.save_print_spec(PRODUCT, {"page_width_mm": 218}, confirmed=True, source_note="test")

    export = backend.books.record_export(
        project.id,
        interior_pdf=PDF_A,
        cover_pdf=PDF_B,
        page_count=24,
        manifest={"product_id": PRODUCT, "warnings": []},
        layout_version_id=layout.id,
        print_spec_version_id=spec.id,
        fingerprint="abc",
        note="eerste proefdruk",
        actor="Sanne",
    )

    assert export.page_count == 24
    assert (export.interior_bytes, export.cover_bytes) == (len(PDF_A), len(PDF_B))
    assert export.manifest == {"product_id": PRODUCT, "warnings": []}
    assert (export.layout_version_id, export.print_spec_version_id) == (layout.id, spec.id)
    assert backend.books.export_path(export, "interior").read_bytes() == PDF_A
    assert backend.books.export_path(export, "cover").read_bytes() == PDF_B
    assert backend.books.get_export(export.id) == export
    assert backend.books.list_exports(project.id) == [export]
    assert backend.projects.events(project.id)[0].action == "book.exported"
    assert backend.check_integrity() == []


def test_exports_are_listed_newest_first(backend: Backend, project: Project) -> None:
    first = backend.books.record_export(project.id, interior_pdf=PDF_A, cover_pdf=PDF_B, page_count=24, manifest={})
    second = backend.books.record_export(project.id, interior_pdf=PDF_A, cover_pdf=PDF_B, page_count=26, manifest={})
    assert [export.id for export in backend.books.list_exports(project.id)] == [second.id, first.id]


def test_export_rejects_invalid_input(backend: Backend, project: Project) -> None:
    other = backend.projects.create("Ander boek")
    foreign_layout = backend.books.save_layout(other.id, {})
    good = {"interior_pdf": PDF_A, "cover_pdf": PDF_B, "page_count": 24, "manifest": {}}

    with pytest.raises(ValidationError, match="geen PDF"):
        backend.books.record_export(project.id, **{**good, "interior_pdf": b"<html>"})
    with pytest.raises(ValidationError, match="geen PDF"):
        backend.books.record_export(project.id, **{**good, "cover_pdf": b""})
    with pytest.raises(ValidationError):
        backend.books.record_export(project.id, **{**good, "page_count": 0})
    with pytest.raises(ValidationError):
        backend.books.record_export(project.id, **{**good, "manifest": "tekst"})
    with pytest.raises(ValidationError, match="opmaakversie hoort niet"):
        backend.books.record_export(project.id, **good, layout_version_id=foreign_layout.id)
    with pytest.raises(NotFoundError):
        backend.books.record_export(project.id, **good, print_spec_version_id=404)
    with pytest.raises(NotFoundError):
        backend.books.record_export(98765, **good)
    assert backend.books.list_exports(project.id) == []


def test_database_refuses_to_change_or_delete_exports(backend: Backend, project: Project) -> None:
    export = backend.books.record_export(project.id, interior_pdf=PDF_A, cover_pdf=PDF_B, page_count=24, manifest={})
    for statement in ("UPDATE book_exports SET page_count = 99", "DELETE FROM book_exports"):
        with pytest.raises(sqlite3.IntegrityError), backend.db.write() as conn:
            conn.execute(statement)
    with backend.db.write() as conn:  # archiveren mag wél
        conn.execute("UPDATE book_exports SET is_archived = 1 WHERE id = ?", (export.id,))
    assert backend.books.list_exports(project.id) == []
    assert [item.id for item in backend.books.list_exports(project.id, include_archived=True)] == [export.id]


def test_integrity_check_reports_a_missing_export_file(backend: Backend, project: Project) -> None:
    export = backend.books.record_export(project.id, interior_pdf=PDF_A, cover_pdf=PDF_B, page_count=24, manifest={})
    backend.books.export_path(export, "cover").unlink()

    problems = backend.check_integrity()

    assert len(problems) == 1
    assert "omslag" in problems[0] and f"#{export.id}" in problems[0]


def test_unknown_export_part(backend: Backend, project: Project) -> None:
    export = backend.books.record_export(project.id, interior_pdf=PDF_A, cover_pdf=PDF_B, page_count=24, manifest={})
    with pytest.raises(ValidationError):
        backend.books.export_path(export, "rug")
