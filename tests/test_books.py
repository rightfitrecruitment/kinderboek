"""Tests voor de opslag van het boek: opmaak, drukspecificatie en exports (``backend.books``)."""

from __future__ import annotations

import sqlite3

import pytest
from engine_helpers import (
    GATE_FINGERPRINT,
    TEST_ACTOR,
    TEST_REVIEWER,
    allow_small_books,
    approve_book,
    core_export,
    gate_parts,
    make_book,
)
from helpers import png_bytes

from kinderboek import engine
from kinderboek.core import Backend, BookExport, NotFoundError, Project, ValidationError
from kinderboek.core import books as books_module
from kinderboek.core.books import ExportRefused
from kinderboek.core.db import utc_now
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


def exported(backend: Backend, project: Project, monkeypatch, **options) -> BookExport:
    """Een klein, compleet boek, goedgekeurd en geëxporteerd langs de gewone weg.

    Aangepast (pakket L2): drukklare bestanden vragen een geldige goedkeuring van precies deze versie van het
    boek (ontwerp §3.4, GEH-G-5; ``approve_book``: review-PDF + beoordeling), en het boekje van 4 pagina's haalt
    het minimum van het echte product (24) niet (N4). Deze tests gaan over het vastleggen van een export, dus:
    het product met een minimum van 2 pagina's (``allow_small_books``).
    """
    allow_small_books(monkeypatch)
    make_book(backend, project, ["spread"])
    approve_book(backend, project.id)
    return engine.export_final(backend, project.id, actor=TEST_ACTOR, **options)


def test_export_is_recorded_with_both_files(backend: Backend, project: Project, monkeypatch) -> None:
    export = exported(backend, project, monkeypatch, note="eerste proefdruk")
    interior = backend.books.export_path(export, "interior").read_bytes()
    cover = backend.books.export_path(export, "cover").read_bytes()

    # Aangepast (pakket L2, N4): het boekje volgt de inhoud (titel, één dubbele pagina, een lege pagina om op een
    # even aantal te komen) en wordt niet meer tot 24 pagina's aangevuld.
    assert (export.page_count, export.note, export.created_by, export.kind) == (4, "eerste proefdruk", TEST_ACTOR, "final")
    assert (export.interior_bytes, export.cover_bytes) == (len(interior), len(cover))
    assert interior.startswith(b"%PDF-") and cover.startswith(b"%PDF-")
    assert export.manifest["page_count"] == 4 and export.manifest["project_id"] == project.id
    assert export.layout_version_id == backend.books.get_layout(project.id).id
    assert export.print_spec_version_id == backend.books.get_print_spec("boek_hc_21x21").id
    assert (backend.books.read_export(export, "interior"), backend.books.read_export(export, "cover")) == (interior, cover)
    assert backend.books.get_export(export.id) == export
    # Aangepast (pakket L2): vóór de drukklare bestanden staat de review-PDF die is goedgekeurd.
    assert [(item.id, item.kind) for item in backend.books.list_exports(project.id)] == [
        (export.id, "final"),
        (export.id - 1, "review"),
    ]
    attempt = backend.books.get_export_attempt(export.attempt_id)
    assert (attempt.status, attempt.export_id, attempt.created_by, attempt.reasons) == ("completed", export.id, TEST_ACTOR, [])
    assert [event.action for event in backend.projects.events(project.id)[:2]] == ["book.exported", "book.export_started"]
    assert backend.check_integrity() == []


def test_exports_are_listed_newest_first(backend: Backend, project: Project, monkeypatch) -> None:
    first = exported(backend, project, monkeypatch)
    second = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    # De goedgekeurde review-PDF (pakket L2) staat als oudste achteraan.
    assert [export.id for export in backend.books.list_exports(project.id)] == [second.id, first.id, first.id - 1]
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


def test_database_refuses_to_change_or_delete_exports(backend: Backend, project: Project, monkeypatch) -> None:
    export = exported(backend, project, monkeypatch)
    for statement in (
        "UPDATE book_exports SET page_count = 99",
        "UPDATE book_exports SET attempt_id = NULL",
        "DELETE FROM book_exports",
    ):
        with pytest.raises(sqlite3.IntegrityError), backend.db.write() as conn:
            conn.execute(statement)
    with backend.db.write() as conn:  # archiveren mag wél
        conn.execute("UPDATE book_exports SET is_archived = 1 WHERE id = ?", (export.id,))
    # Aangepast (pakket L2): de goedgekeurde review-PDF (export.id - 1) blijft gewoon in de lijst.
    assert [item.id for item in backend.books.list_exports(project.id)] == [export.id - 1]
    assert [item.id for item in backend.books.list_exports(project.id, include_archived=True)] == [export.id, export.id - 1]


def test_integrity_check_reports_a_missing_export_file(backend: Backend, project: Project, monkeypatch) -> None:
    export = exported(backend, project, monkeypatch)
    backend.books.export_path(export, "cover").unlink()

    problems = backend.check_integrity()

    assert len(problems) == 1
    assert "omslag" in problems[0] and f"#{export.id}" in problems[0]


def test_damaged_or_missing_export_file_is_never_handed_out(backend: Backend, project: Project, monkeypatch) -> None:
    """Wat naar de drukker gaat, moet het vastgelegde bestand zijn: liever een foutmelding dan een kapotte PDF."""
    export = exported(backend, project, monkeypatch)
    path = backend.books.export_path(export, "interior")
    damaged = bytearray(path.read_bytes())
    damaged[len(damaged) // 2] ^= 0xFF  # even groot, andere inhoud
    path.write_bytes(bytes(damaged))
    backend.books.export_path(export, "cover").unlink()

    with pytest.raises(ValidationError, match="beschadigd"):
        backend.books.read_export(export, "interior")
    with pytest.raises(NotFoundError, match="ontbreekt"):
        backend.books.read_export(export, "cover")


def test_new_export_repairs_a_damaged_file_with_the_same_content(backend: Backend, project: Project, monkeypatch) -> None:
    """Dezelfde inhoud heeft dezelfde bestandsnaam: een nieuwe export mag niet naar een kapot bestand wijzen."""
    first = exported(backend, project, monkeypatch)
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


def test_unknown_export_part(backend: Backend, project: Project, monkeypatch) -> None:
    export = exported(backend, project, monkeypatch)
    with pytest.raises(ValidationError):
        backend.books.export_path(export, "rug")
    with pytest.raises(ValidationError):
        backend.books.read_export(export, "rug")


# ------------------------------------------------------ welke controle vond een fout (N8)


def test_issue_check_id_mapped(backend: Backend, project: Project) -> None:
    """``Issue.check_id`` zegt welke controle een fout vond (ontwerp N8; de kolom komt uit migratie 0006).

    De automatische fout staat hier met SQL in de database, zoals ontwerp §14 (koppeling 4) voorschrijft:
    ``add_issue(..., check_id=...)`` komt van pakket C2 in dezelfde ronde. Een fout van een mens heeft er geen.
    """
    image = backend.images.import_generated(project.id, png_bytes("blue"), "tuin.png")
    human = backend.reviews.add_issue(image.id, "clothing", "low", "De sjaal is iets te blauw.")
    now = utc_now()
    # INTEGRATIE: vervang deze nep door kinderboek.core.reviews (pakket C2: ``add_issue(..., detected_by="automatic",
    # check_id="VS05")``), of laat hem staan: ontwerp §9.4 schrijft deze SQL-insert voor zolang C2 er niet is.
    with backend.db.write() as conn:
        found_by_check = conn.execute(
            "INSERT INTO issues (image_id, category, severity, description, detected_by, check_id, created_at,"
            " updated_at) VALUES (?, 'clothing', 'high', 'De sjaal heeft een andere kleur dan in de Story Bible.',"
            " 'automatic', 'VS05', ?, ?)",
            (image.id, now, now),
        ).lastrowid

    issue = backend.reviews.get_issue(found_by_check)
    assert (issue.check_id, issue.detected_by, issue.severity) == ("VS05", "automatic", "high")
    assert human.check_id == "" == backend.reviews.get_issue(human.id).check_id
    assert {item.id: item.check_id for item in backend.reviews.list_issues(project.id)} == {
        human.id: "",
        found_by_check: "VS05",
    }
    # De exportpoort leest dezelfde fouten, ook met het nummer van de controle.
    (state,) = backend.books.review_state(project.id, [image.id]).values()
    assert [item.check_id for item in state.open_issues] == ["", "VS05"]


# ------------------------------------------- slot en kaft bij het opslaan van de opmaak (N12)


def test_layout_save_locked_project_dutch_message(backend: Backend, project: Project) -> None:
    """Een afgerond of gearchiveerd project: opslaan van de opmaak geeft een Nederlandse melding (ontwerp N12, A23).

    ``save_layout`` roept zelf ``_shared.require_editable`` aan, dus de melding komt niet pas van de database
    (zie ook tests/test_integrity_services.py, waar alle andere schrijvende services op slot staan). Er komt
    geen versie en geen regel in het logboek bij.
    """
    first = backend.books.save_layout(project.id, {"title": "Mila en de ster"})
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(project.id, status=status)
    events = len(backend.projects.events(project.id))

    with pytest.raises(ValidationError, match="^Dit project is afgerond; de inhoud kan niet meer worden gewijzigd"):
        backend.books.save_layout(project.id, {"title": "Een andere titel"})
    assert backend.books.layout_history(project.id) == [first]
    assert len(backend.projects.events(project.id)) == events

    archived = backend.projects.create("Gearchiveerd boek (fictief)")
    backend.books.save_layout(archived.id, {"title": "Oud"})
    backend.projects.set_archived(archived.id, True)
    with pytest.raises(ValidationError, match="gearchiveerd") as refusal:
        backend.books.save_layout(archived.id, {"title": "Nieuw"})
    assert str(refusal.value) == backend.projects.edit_lock(archived.id)
    assert len(backend.books.layout_history(archived.id)) == 1


def test_file_whose_twin_was_rejected_at_review_is_no_cover_and_is_not_printed(
    backend: Backend, project: Project, monkeypatch
) -> None:
    """GEH-K2: een kopie waarvan de LAATSTE beoordeling "Afgekeurd" is, telt als afgekeurd, ook zonder statuswissel.

    Vroeger keek de regel voor afgekeurde bestanden (``images.rejected_file_problem``) alleen naar de status. Nu
    houden de kaftkeuze, de controle van de engine en de exportpoort van de kern hetzelfde bestand tegen, tot
    iemand die kopie opnieuw (positief) beoordeelt.
    """
    allow_small_books(monkeypatch)
    _first, second = make_book(backend, project, ["page", "page"])
    chosen = {image.scene_id: image for image in backend.images.list(project.id, kind="generated", status="selected")}
    original = chosen[second.id]
    twin = backend.images.import_generated(project.id, backend.images.path(original).read_bytes(), "kopie.png")
    backend.reviews.add_review(twin.id, "rejected", notes="De vos heeft vijf poten.")
    assert backend.images.get(twin.id).status == "candidate"  # alleen beoordeeld, de status is niet veranderd

    # De kaft: hetzelfde bestand wordt geweigerd, met de reden.
    layout = backend.books.get_layout(project.id)
    with pytest.raises(ValidationError, match="Het gekozen omslagbeeld kan niet worden gebruikt") as refusal:
        backend.books.save_layout(project.id, {**layout.data, "cover": {**layout.data["cover"], "image_id": original.id}})
    assert f"(afbeelding #{twin.id}) is bij Beoordelen “Afgekeurd”" in str(refusal.value)
    assert backend.books.layout_history(project.id) == [layout]

    # Het binnenwerk: de engine meldt het bij de scène, en houdt vrijgeven en drukken tegen (de review-PDF niet).
    plan = engine.build_plan(backend, project.id)
    (finding,) = [item for item in plan.errors if item.code == "image_rejected_file"]
    assert finding.scene_id == second.id
    assert f"afbeelding #{twin.id}" in finding.message
    review = approve_book(backend, project.id)  # beoordelen kan: de review-PDF wordt gewoon gemaakt
    with pytest.raises(engine.ExportBlocked):
        engine.export_final(backend, project.id, actor=TEST_ACTOR)
    # De kern alleen (zonder engine) houdt het ook tegen.
    with pytest.raises(ExportRefused) as gate:
        core_export(backend, project.id, fingerprint=review.fingerprint)
    assert "image_rejected_file" in [reason["code"] for reason in gate.value.reasons]

    # Een nieuwe, positieve beoordeling van de kopie geeft het bestand weer vrij.
    backend.reviews.add_review(twin.id, "approved", notes="Bij nader inzien goed.")
    assert "image_rejected_file" not in [item.code for item in engine.build_plan(backend, project.id).errors]
    saved = backend.books.save_layout(project.id, {**layout.data, "cover": {**layout.data["cover"], "image_id": original.id}})
    assert saved.data["cover"]["image_id"] == original.id


# --------------------------------------- de exportpoort: wat de kern zelf naleest (pakket L2)


def gate_attempt(backend: Backend, project: Project, **changes) -> tuple[ExportRefused, int]:
    """Een export door de kern met ``changes`` in de verantwoording; geeft de weigering en het nummer van de poging."""
    attempt = backend.books.begin_export(project.id, actor=TEST_ACTOR)
    parts = gate_parts(backend, project.id)
    manifest_changes = changes.pop("manifest", {})
    for key, value in manifest_changes.items():
        if isinstance(value, dict):
            parts["manifest"][key] = {**parts["manifest"][key], **value}
        else:
            parts["manifest"][key] = value
    with pytest.raises(ExportRefused) as refusal:
        backend.books.complete_export(attempt, **{**parts, **changes})
    closed = backend.books.get_export_attempt(attempt.id)
    assert closed.status == "blocked"
    assert backend.projects.events(project.id)[0].action == "book.export_blocked"
    return refusal.value, attempt.id


def reason_codes(refusal: ExportRefused) -> list[str]:
    return [reason["code"] for reason in refusal.reasons]


def test_gate_refuses_typography_that_differs_from_the_layout_version(backend: Backend, project: Project) -> None:
    """INT2-SR2-01: de verantwoording moet zeggen waarmee het boek echt is gemaakt, ook de typografie."""
    make_book(backend, project, ["spread"])
    layout = backend.books.get_layout(project.id)
    backend.books.save_layout(project.id, {**layout.data, "text_color": "#402A1C"})

    refusal, _attempt = gate_attempt(
        backend, project, manifest={"layout": {**layout.data, "font_family": "andika", "text_color": "#000000"}}
    )
    assert reason_codes(refusal) == ["layout_mismatch"]
    assert "(tekstkleur)" in refusal.reasons[0]["message"]  # in gewone taal, niet de sleutel text_color
    assert backend.books.list_exports(project.id) == []
    # Met de echte opmaak in de verantwoording gaat dezelfde export wel door.
    assert core_export(backend, project.id).kind == "final"


def test_gate_compares_the_cover_height_in_the_manifest(backend: Backend, project: Project) -> None:
    """EXP-F3: de hoogte van het omslag in de verantwoording moet de hoogte van de drukker zijn."""
    make_book(backend, project, ["spread"])
    refusal, _attempt = gate_attempt(backend, project, manifest={"cover": {"height_mm": 999}})
    assert reason_codes(refusal) == ["cover_height_mismatch"]


def test_gate_compares_what_the_manifest_says_about_the_cover_pdf(backend: Backend, project: Project) -> None:
    """EXP-F2 (mutant c13b): een verantwoording die iets anders over het omslagbestand zegt dan er is."""
    make_book(backend, project, ["spread"])
    parts = gate_parts(backend, project.id)
    refusal, _attempt = gate_attempt(
        backend, project, manifest={"cover_pdf": {"bytes": parts["manifest"]["cover_pdf"]["bytes"] + 1}}
    )
    assert reason_codes(refusal) == ["pdf_not_as_reported"]
    assert "Omslag" in refusal.reasons[0]["message"] or "omslag" in refusal.reasons[0]["message"]


def test_gate_blocks_a_scene_whose_illustration_is_no_longer_chosen(backend: Backend, project: Project) -> None:
    """EXP-F2 (mutant c29): tussen het maken van de bestanden en het vastleggen is het beeld niet meer gekozen."""
    make_book(backend, project, ["spread"])
    attempt = backend.books.begin_export(project.id, actor=TEST_ACTOR)
    parts = gate_parts(backend, project.id)
    (image,) = backend.images.list(project.id, kind="generated", status="selected")
    backend.images.set_status(image.id, "candidate")

    with pytest.raises(ExportRefused) as refusal:
        backend.books.complete_export(attempt, **parts)
    assert reason_codes(refusal.value) == ["image_missing"]
    assert "geen gekozen illustratie" in refusal.value.reasons[0]["message"]
    assert backend.books.get_export_attempt(attempt.id).status == "blocked"


@pytest.mark.parametrize("depth", [999, 1000, 1500, 9000])
def test_deeply_nested_manifest_is_refused_and_the_attempt_closed(backend: Backend, project: Project, depth: int) -> None:
    """GEH-G3-REST: SQLite bewaart JSON tot 999 niveaus diep; dieper gaf een ruwe fout en een open poging."""
    make_book(backend, project, ["spread"])
    nested: list = []
    for _ in range(depth):
        nested = [nested]
    refusal, _attempt = gate_attempt(backend, project, manifest={"extra": nested})
    assert reason_codes(refusal) == ["manifest_invalid"]
    assert backend.books.list_exports(project.id) == []


def test_numbers_the_database_cannot_hold_give_a_dutch_message(backend: Backend, project: Project) -> None:
    """GEH-X1 en GEH-G3-REST: een nummer van meer dan 64 bits (of duizenden cijfers) is een gewone melding.

    Vroeger: OverflowError of ValueError, en een poging die open bleef staan.
    """
    make_book(backend, project, ["spread"])
    huge = 2**70
    with pytest.raises(NotFoundError, match="bestaat niet"):
        backend.books.begin_export(huge, actor=TEST_ACTOR)
    with pytest.raises(NotFoundError, match="bestaat niet"):
        backend.books.get_export(huge)
    with pytest.raises(NotFoundError, match="bestaat niet"):
        backend.books.get_export_attempt(huge)
    with pytest.raises(NotFoundError, match="een getal met duizenden cijfers"):
        backend.books.get_export_attempt(10**5000)
    with pytest.raises(NotFoundError, match="een getal met duizenden cijfers"):
        backend.books.complete_export(10**5000, **gate_parts(backend, project.id))
    assert backend.books.review_state(project.id, [huge]) == {}
    assert backend.books.list_exports(huge) == []
    layout = backend.books.get_layout(project.id)
    with pytest.raises(ValidationError, match="dit getal is te groot"):
        backend.books.save_layout(project.id, {**layout.data, "cover": {"image_id": huge}})
    assert backend.books.list_export_attempts(project.id) == []

    refusal, _attempt = gate_attempt(backend, project, print_spec_version_id=10**5000)
    assert reason_codes(refusal) == ["spec_missing"]
    assert len(refusal.reasons[0]["message"]) < 400  # het getal zelf staat er niet in
    assert [attempt.status for attempt in backend.books.list_export_attempts(project.id)] == ["blocked"]


@pytest.mark.parametrize("close", ["block", "fail"])
def test_half_character_in_a_reason_closes_the_attempt_and_says_so(backend: Backend, project: Project, close: str) -> None:
    """GEH-X2: een half teken (losse surrogaat) in een reden gaf een UnicodeEncodeError en een open poging."""
    attempt = backend.books.begin_export(project.id, actor=TEST_ACTOR)
    with pytest.raises(ValidationError, match="half teken") as refusal:
        if close == "block":
            backend.books.block_export(attempt, [{"code": "x", "where": "Boek", "message": "half \ud800 teken"}])
        else:
            backend.books.fail_export(attempt, "half \ud800 teken")
    assert f"Exportpoging #{attempt.id} is afgesloten" in str(refusal.value)
    closed = backend.books.get_export_attempt(attempt.id)
    assert closed.status == ("blocked" if close == "block" else "failed")
    assert closed.reasons[0]["message"] == "half \ufffd teken"
    assert backend.projects.events(project.id)[0].action == f"book.export_{'blocked' if close == 'block' else 'failed'}"


def deeply_nested(depth: int = 100_000) -> list:
    """Lijsten in elkaar: zo diep dat Python ze niet als tekst kan schrijven (``RecursionError``)."""
    value: list = []
    for _ in range(depth):
        value = [value]
    return value


def test_values_python_cannot_write_as_text_give_a_dutch_message(backend: Backend, project: Project) -> None:
    """Bevinding F3 (controle van L2): een soort als getal met duizenden cijfers gaf een kale ``ValueError``.

    Hetzelfde gold voor zo'n getal als keuze of tekst in de opmaak en als onderdeel van een export; lijsten die heel
    diep in elkaar zitten gaven een ``RecursionError``. Nu: een gewone melding, en er is niets vastgelegd.
    """
    make_book(backend, project, ["page"])
    layout = backend.books.get_layout(project.id)
    nested = deeply_nested()
    for kind, shown in ((10**5000, "een getal met duizenden cijfers"), (nested, "een waarde die te diep genest is"), (5, "5")):
        with pytest.raises(ValidationError, match=f"Onbekende soort export: {shown}"):
            backend.books.begin_export(project.id, actor=TEST_ACTOR, kind=kind)
    with pytest.raises(ValidationError, match="Onbekende soort export: 'proef'"):
        backend.books.begin_export(project.id, actor=TEST_ACTOR, kind="proef")
    for key in ("text_align", "font_family"):
        for value in (10**5000, nested):
            with pytest.raises(ValidationError, match="Ongeldige waarde voor"):
                backend.books.save_layout(project.id, {**layout.data, key: value})
    for key, what in (("title", "De titel"), ("dedication", "De opdracht"), ("closing_text", "De slottekst")):
        for value in (10**5000, nested):
            with pytest.raises(ValidationError, match=f"{what} moet tekst zijn"):
                backend.books.save_layout(project.id, {**layout.data, key: value})
    with pytest.raises(ValidationError, match="Onbekend onderdeel van een export: een getal met duizenden cijfers"):
        backend.books.export_path(None, 10**5000)
    assert backend.books.list_export_attempts(project.id) == []
    assert backend.books.get_layout(project.id) == layout


@pytest.mark.parametrize(
    "reasons",
    [
        [],
        [1],
        ["tekst"],
        [{"code": "x"}],
        [{"code": "x", "where": "Boek", "message": 10**5000}],
        [{"code": "x", "where": "Boek", "message": 5}],
        [{"code": deeply_nested(), "where": "Boek", "message": "Uitleg."}],
        [{"code": "x", "where": "Boek", "message": "Uitleg."}, {"message": "   "}],
    ],
    ids=["leeg", "getal", "tekst", "zonder-uitleg", "reuzengetal", "uitleg-getal", "diep-genest", "tweede-leeg"],
)
def test_invalid_reasons_leave_the_attempt_open_so_it_can_still_be_closed(
    backend: Backend, project: Project, reasons: list
) -> None:
    """Bevinding F8 (controle van L2): ongeldige redenen geven een gewone melding en veranderen niets.

    Zo staat het sinds ronde 1 vast (``test_an_attempt_is_closed_once_and_only_its_own_project_counts``): de poging
    blijft open, zodat wie haar begon haar alsnog met een geldige reden afsluit (of als mislukt). Anders dan bij een
    half teken in een geldige reden (GEH-X2, de test hierboven): dan wordt de poging wél afgesloten.
    """
    attempt = backend.books.begin_export(project.id, actor=TEST_ACTOR)
    with pytest.raises(ValidationError, match="reden"):
        backend.books.block_export(attempt, reasons)
    assert backend.books.get_export_attempt(attempt.id).status == "open"
    assert backend.projects.events(project.id)[0].action == "book.export_started"
    closed = backend.books.block_export(attempt, [{"code": "test", "where": "Boek", "message": "Tegengehouden."}])
    assert (closed.status, closed.reasons) == ("blocked", [{"code": "test", "where": "Boek", "message": "Tegengehouden."}])


@pytest.mark.parametrize("kind", ["review", "released", "final"])
def test_refusal_by_the_database_closes_the_attempt_with_a_dutch_reason(
    backend: Backend, project: Project, monkeypatch, kind: str
) -> None:
    """S0-F4: weigert de database een export (migratie 0006, deel 8), dan is dat een gewone, Nederlandse reden.

    De kern controleert de goedkeuring zelf al eerder; om het vangnet te testen, slaat deze test die controle
    over (alsof de kern een regel van de database mist). Vroeger kwam er dan een ruwe sqlite3.IntegrityError en
    bleef de poging open staan. Per soort de regel van deel 8 die dan afgaat.
    """
    make_book(backend, project, ["spread"])
    if kind == "final":
        # Na een beoordeling kan een drukklaar boek alleen van precies de goedgekeurde versie.
        core_export(backend, project.id, kind="review")
        backend.books.record_review(project.id, "changes_requested", GATE_FINGERPRINT, TEST_REVIEWER,
                                    [{"target_type": "general", "target_id": None, "comment": "Meer kleur."}])
    monkeypatch.setattr(books_module, "_approval_problems", lambda *args, **kwargs: [])
    attempt = backend.books.begin_export(project.id, actor=TEST_ACTOR, kind=kind)
    parts = gate_parts(backend, project.id, kind=kind)
    parts["fingerprint"] = "" if kind == "review" else GATE_FINGERPRINT  # review: zonder versie

    with pytest.raises(ExportRefused) as refusal:
        backend.books.complete_export(attempt, **parts)
    (reason,) = refusal.value.reasons
    expected = {
        "review": ("fingerprint_missing", "dragen de versie van het boek"),
        "released": ("approval_missing", "vrijgeven kan alleen met een geldige goedkeuring"),
        "final": ("approval_missing", "alleen van precies de goedgekeurde versie"),
    }[kind]
    assert (reason["code"], expected[1] in reason["message"]) == (expected[0], True)
    assert reason["message"].startswith("De database weigerde de export: ")
    assert backend.books.get_export_attempt(attempt.id).status == "blocked"
    assert backend.projects.events(project.id)[0].action == "book.export_blocked"
    assert [export.kind for export in backend.books.list_exports(project.id)] == (["review"] if kind == "final" else [])
