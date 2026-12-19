"""Rooktests voor het Production Lab: elk scherm tekent zonder foutmelding.

De schermen draaien hier zonder browser (Streamlit ``AppTest``), elk tegen een eigen datamap.
Dit vangt kapotte schermen na een wijziging in de kern; het test niet hoe iets eruitziet en
klikt niet door de schermen heen.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from engine_helpers import TEST_ACTOR, confirm_spec
from helpers import png_bytes
from streamlit.testing.v1 import AppTest

from kinderboek.config import ENV_DATA_DIR
from kinderboek.core import Backend, taxonomy
from kinderboek.demo import create_demo_project
from kinderboek.demo_book import create_demo_book
from kinderboek.engine import DEFAULT_SPEC
from kinderboek.lab.app import MENU

pytestmark = pytest.mark.ui

APP = str(Path(__file__).resolve().parents[1] / "app.py")
PAGE_KEYS = [key for _section, entries in MENU for key, *_rest in entries]


def open_page(page: str, project_id: int | None = None) -> AppTest:
    """Start de applicatie en ga naar één scherm, eventueel met een actief project."""
    at = AppTest.from_file(APP, default_timeout=60)
    if project_id is not None:
        at.query_params["project"] = str(project_id)
    at.session_state["_nav_request"] = page
    return at.run()


def problems(at: AppTest) -> list[str]:
    return [element.value for element in (*at.exception, *at.error)]


def unescape(markdown: str) -> str:
    """Een melding zoals de gebruiker hem leest: zonder de backslashes van ``ui.esc``."""
    return re.sub(r"\\(.)", r"\1", markdown)


@pytest.fixture(scope="module")
def demo_data(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, int]:
    """Eén datamap met het fictieve voorbeeldproject, gedeeld door de tests in dit bestand."""
    data_dir = tmp_path_factory.mktemp("lab-demo") / "data"
    project = create_demo_project(Backend(data_dir))
    return data_dir, project.id


@pytest.mark.parametrize("page", PAGE_KEYS)
def test_screen_renders_on_an_empty_installation(page: str, data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    at = open_page(page)
    assert problems(at) == []
    # Zonder project toont een projectscherm alleen een verwijzing naar het projectenscherm.
    needs_project = {key: needs for _section, entries in MENU for key, *_rest, needs in entries}[page]
    if needs_project:
        assert [info.value for info in at.info] == ["Kies eerst een project in de zijbalk, of maak er een aan."]
    else:
        assert len(at.title) == 1


@pytest.mark.parametrize("page", PAGE_KEYS)
def test_screen_renders_with_the_demo_project(
    page: str, demo_data: tuple[Path, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir, project_id = demo_data
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    at = open_page(page, project_id)
    assert problems(at) == []
    assert len(at.title) == 1


def test_creating_a_project_in_the_lab_stores_it_in_the_central_backend(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Het Lab heeft geen eigen opslag: wat je in het scherm aanmaakt, staat in dezelfde backend."""
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    at = open_page("projects")
    next(widget for widget in at.text_input if widget.label == "Titel").set_value("Testboek via het scherm")
    next(widget for widget in at.button if widget.label == "Project aanmaken").click()
    at.run()
    assert problems(at) == []

    projects = Backend(data_dir).projects.list()
    assert [project.title for project in projects] == ["Testboek via het scherm"]


# ----------------------------------------------------------------------------
# Opmaak en export
# ----------------------------------------------------------------------------

BOOK_SECTIONS = ("preview", "layout", "spec", "export")


def open_book(project_id: int, section: str, **state: object) -> AppTest:
    """Open het scherm Opmaak en export op één onderdeel (de keuze staat in de sessie)."""
    at = AppTest.from_file(APP, default_timeout=120)
    at.query_params["project"] = str(project_id)
    at.session_state["_nav_request"] = "book"
    at.session_state[f"book_section_{project_id}"] = section
    for key, value in state.items():
        at.session_state[key] = value
    return at.run()


def widget(widgets, label: str):
    return next(item for item in widgets if item.label == label)


@pytest.mark.parametrize("section", BOOK_SECTIONS)
def test_book_screen_shows_an_unfinished_book_without_breaking(
    section: str, demo_data: tuple[Path, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Het gewone voorbeeldproject mist illustraties: dat zijn bevindingen, geen kapot scherm."""
    data_dir, project_id = demo_data
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    at = open_book(project_id, section)
    assert problems(at) == []
    shown = " ".join(element.value for element in at.markdown)
    assert "blokkerende fouten" in shown
    assert "Er is nog geen illustratie gekozen" in shown


def test_book_preview_also_shows_the_print_file_with_guides(
    demo_data: tuple[Path, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir, project_id = demo_data
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    as_book = open_book(project_id, "preview")
    as_print_file = open_book(project_id, "preview", **{f"book_preview_mode_{project_id}": "print"})
    assert problems(as_book) == problems(as_print_file) == []
    # Het omslag en dertien dubbele pagina's (pagina 1, 2-3 ... 22-23, 24).
    assert len(as_book.get("image")) == len(as_print_file.get("image")) == 14


def test_book_is_made_in_the_lab_with_the_central_backend_and_engine(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Van opmaak tot drukklare PDF via het scherm; alles komt in dezelfde backend terecht."""
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    project = create_demo_book(Backend(data_dir), dpi=150)
    export_label = "Drukklare PDF's maken"

    # 1. Zolang de maten van de drukker niet bevestigd zijn, kan er niet definitief geëxporteerd worden.
    at = open_book(project.id, "export")
    assert problems(at) == []
    assert widget(at.button, export_label).disabled
    assert Backend(data_dir).books.list_exports(project.id) == []

    # 2. De opmaak wijzigen maakt een nieuwe versie in de backend.
    at = open_book(project.id, "layout")
    widget(at.selectbox, "Lettergrootte van de verhaaltekst").set_value(18)
    widget(at.button, "Opmaak opslaan").click()
    at.run()
    assert problems(at) == []
    layout = Backend(data_dir).books.get_layout(project.id)
    assert (layout.version_no, layout.data["font_size"]) == (2, 18)

    # 3. Bevestigen zonder naam of zonder bron wordt geweigerd; met beide ligt het vast.
    #    Aangescherpt (bevinding O2): bevestigen vraagt ook een naam. Staat er geen naam in de zijbalk,
    #    dan vraagt het formulier erom en stuurt het geen lege naam naar de backend.
    at = open_book(project.id, "spec")
    confirm = "Ik heb deze maten overgenomen uit de officiële aanleverspecificatie van de drukker"
    widget(at.checkbox, confirm).check()
    widget(at.text_input, "Waar komen deze maten vandaan?").set_value("test: maten uit de portal")
    widget(at.button, "Maten vastleggen").click()
    at.run()
    assert "Vul eerst je naam in" in " ".join(error.value for error in at.error)
    assert Backend(data_dir).books.get_print_spec(DEFAULT_SPEC.product_id) is None

    widget(at.text_input, "Waar komen deze maten vandaan?").set_value("")
    widget(at.text_input, "Wie bevestigt deze maten?").set_value("Tester")
    widget(at.button, "Maten vastleggen").click()
    at.run()
    assert [error.value for error in at.error] != []
    assert Backend(data_dir).books.get_print_spec(DEFAULT_SPEC.product_id) is None

    widget(at.text_input, "Waar komen deze maten vandaan?").set_value("test: maten uit de portal")
    widget(at.button, "Maten vastleggen").click()
    at.run()
    assert problems(at) == []
    spec = Backend(data_dir).books.get_print_spec(DEFAULT_SPEC.product_id)
    assert (spec.is_confirmed, spec.created_by) == (True, "Tester")
    # De naam wordt onthouden, zoals bij het veld in de zijbalk.
    assert Backend(data_dir).settings.get("actor_name") == "Tester"

    # 4. Nu maakt de knop de twee PDF-bestanden en legt ze vast.
    at = open_book(project.id, "export")
    assert not widget(at.button, export_label).disabled
    widget(at.button, export_label).click()
    at.run()
    assert problems(at) == []
    backend = Backend(data_dir)
    (export,) = backend.books.list_exports(project.id)
    assert export.page_count == 24
    assert export.layout_version_id == layout.id
    assert export.created_by == "Tester"
    for part in ("interior", "cover"):
        assert backend.books.export_path(export, part).read_bytes().startswith(b"%PDF-")
    assert backend.check_integrity() == []


def test_book_screen_survives_dimensions_that_cannot_be_right(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Een tikfout in de maten van de drukker is een blokkerende fout in de controle, geen kapot scherm."""
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = create_demo_book(backend, dpi=150)
    impossible = {"cover_height_mm": 25.5, "page_width_mm": 150, "safe_margin_mm": 0.05}
    backend.books.save_print_spec(DEFAULT_SPEC.product_id, impossible, confirmed=False)

    for section in BOOK_SECTIONS:
        at = open_book(project.id, section)
        assert problems(at) == [], section
    at = open_book(project.id, "preview", **{f"book_preview_mode_{project.id}": "print"})
    assert problems(at) == []
    assert "De drukspecificatie klopt niet" in " ".join(element.value for element in at.markdown)


def test_book_screen_reports_damaged_files_instead_of_breaking(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Bestanden die buiten het systeem om zijn beschadigd: een melding, en nooit een kapotte PDF als download."""
    from kinderboek import engine

    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = create_demo_book(backend, dpi=150)
    data = {key: getattr(DEFAULT_SPEC, key) for key in ("page_width_mm", "page_height_mm", "cover_base_width_mm", "cover_height_mm", "cover_wrap_mm")}
    # Aangescherpt (bevinding O2): bevestigen en exporteren kan alleen met een naam.
    backend.books.save_print_spec(
        DEFAULT_SPEC.product_id, data, confirmed=True, source_note="test: maten uit de portal", actor="Tester"
    )
    export = engine.export_final(backend, project.id, actor="Tester")
    files_ready = {f"book_export_files_{export.id}": True}

    # 1. Een gave export: beide bestanden staan klaar om te downloaden.
    at = open_book(project.id, "export", **files_ready)
    assert problems(at) == []
    assert len(at.get("download_button")) == 2

    # 2. Het vastgelegde omslagbestand is beschadigd (even groot, andere inhoud): geen download, wel een melding.
    path = backend.books.export_path(export, "cover")
    damaged = bytearray(path.read_bytes())
    damaged[len(damaged) // 2] ^= 0xFF
    path.write_bytes(bytes(damaged))
    at = open_book(project.id, "export", **files_ready)
    assert problems(at) == []
    assert at.get("download_button") == []
    assert "beschadigd" in " ".join(element.value for element in at.warning)

    # 3. Een illustratie is afgekapt: elk onderdeel van het scherm blijft werken en de controle meldt het.
    image = engine.build_plan(backend, project.id).book.scenes[0].image
    source = backend.images.path(image)
    source.write_bytes(source.read_bytes()[: image.byte_size // 2])
    for section in BOOK_SECTIONS:
        at = open_book(project.id, section)
        assert problems(at) == [], section
        assert "niet meer het bestand dat is geïmporteerd" in " ".join(element.value for element in at.markdown)
    assert widget(open_book(project.id, "export").button, "Drukklare PDF's maken").disabled


def test_book_export_asks_for_a_name_instead_of_sending_none(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Bevinding O2: zonder naam in de zijbalk vraagt het scherm erom; er gaat geen lege naam naar de backend."""
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = create_demo_book(backend, dpi=150)
    confirm_spec(backend)
    label = "Drukklare PDF's maken"

    at = open_book(project.id, "export")
    assert problems(at) == []
    widget(at.button, label).click()
    at.run()
    assert "Vul eerst je naam in" in " ".join(error.value for error in at.error)
    assert backend.books.list_export_attempts(project.id) == []  # er is niet eens een poging begonnen

    widget(at.text_input, "Wie exporteert?").set_value("Tester")
    widget(at.button, label).click()
    at.run()
    assert problems(at) == []
    (export,) = backend.books.list_exports(project.id)
    assert export.created_by == "Tester"
    assert backend.settings.get("actor_name") == "Tester"  # onthouden, zoals het veld in de zijbalk


def test_book_screen_shows_blocked_export_attempts_and_the_logbook_too(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Bevinding O12: een tegengehouden poging verdwijnt niet; het scherm en het logboek tonen hem met de reden."""
    from kinderboek import engine

    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = create_demo_book(backend, dpi=150)
    confirm_spec(backend)
    image = engine.build_plan(backend, project.id).book.scenes[0].image
    issue = backend.reviews.add_issue(image.id, "character", "high", "Testfout: de hoofdpersoon heeft drie armen")
    with pytest.raises(engine.ExportBlocked):
        engine.export_final(backend, project.id, actor=TEST_ACTOR)

    at = open_book(project.id, "export", actor_name=TEST_ACTOR)
    assert problems(at) == []
    assert widget(at.button, "Drukklare PDF's maken").disabled  # de open fout blokkeert ook de knop
    assert [expander.label for expander in at.expander if expander.label.startswith("Eerdere pogingen")] == [
        "Eerdere pogingen (1)"
    ]
    shown = unescape(" ".join(element.value for element in (*at.markdown, *at.caption)))
    assert "Tegengehouden" in shown and "Poging #1" in shown
    assert f"fout #{issue.id}" in shown and "drie armen" in shown

    at = open_page("history", project.id)
    at.session_state[f"history_section_{project.id}"] = "log"
    at.run()
    assert problems(at) == []
    log = " ".join(at.dataframe[0].value["Wat"])
    assert "Export gestart: poging #1" in log
    assert "Export tegengehouden: poging #1" in log and "drie armen" in log


def test_book_export_reports_a_full_disk_in_plain_dutch(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Bevinding O15: een fout van het besturingssysteem (hier: schijf vol) is een gewone melding, geen kapot scherm."""
    import errno

    from kinderboek.core.filestore import FileStore

    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = create_demo_book(backend, dpi=150)
    confirm_spec(backend)

    def disk_full(*_args: object, **_kwargs: object) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(FileStore, "store_pdf", disk_full)
    at = open_book(project.id, "export", actor_name=TEST_ACTOR)
    widget(at.button, "Drukklare PDF's maken").click()
    at.run()
    assert [element.value for element in at.exception] == []
    shown = unescape(" ".join(error.value for error in at.error))
    assert "de schijf is vol" in shown and "Er is geen export vastgelegd" in shown
    assert backend.books.list_exports(project.id) == []
    (attempt,) = backend.books.list_export_attempts(project.id)
    assert attempt.status == "failed"
    assert "No space left on device" in attempt.reasons[0]["message"]


def test_book_screen_of_a_completed_project_locks_the_layout_but_still_exports(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Een afgerond project: de opmaak ligt vast (de backend weigert opslaan), exporteren kan nog wel."""
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = create_demo_book(backend, dpi=150)
    confirm_spec(backend)
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(project.id, status=status)

    at = open_book(project.id, "layout", actor_name=TEST_ACTOR)
    assert problems(at) == []
    assert widget(at.button, "Opmaak opslaan").disabled
    assert "afgerond" in " ".join(warning.value for warning in at.warning)

    at = open_book(project.id, "export", actor_name=TEST_ACTOR)
    widget(at.button, "Drukklare PDF's maken").click()
    at.run()
    assert problems(at) == []
    assert len(backend.books.list_exports(project.id)) == 1


def test_book_layout_form_says_when_the_chosen_cover_image_was_rejected(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Het gekozen omslagbeeld wordt nooit stilletjes vervangen: de controle blokkeert en het formulier zegt waarom."""
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = create_demo_book(backend, dpi=150)
    cover_id = backend.books.get_layout(project.id).data["cover"]["image_id"]
    assert cover_id is not None
    backend.images.set_status(cover_id, "rejected")

    at = open_book(project.id, "layout")
    assert problems(at) == []
    assert "afgekeurd" in " ".join(element.value for element in at.markdown)  # de blokkerende fout bij Controle
    assert any("afgekeurd of gearchiveerd" in element.value for element in at.warning)
    choice = widget(at.selectbox, "Illustratie op het omslag")
    assert choice.value is None  # staat op "Automatisch" ...
    # ... en dat staat er ook: zonder eigen tekst toont de browser hier het Engelse "Choose an option".
    assert choice.placeholder == "Automatisch: de illustratie van de eerste scène"

    # Opslaan legt de nieuwe, zichtbare keuze vast; daarmee is de blokkade weg.
    widget(at.button, "Opmaak opslaan").click()
    at.run()
    assert problems(at) == []
    assert backend.books.get_layout(project.id).data["cover"]["image_id"] is None
    assert "afgekeurd" not in " ".join(element.value for element in open_book(project.id, "layout").markdown)


# ----------------------------------------------------------------------------
# Statusstappen en het slot op een afgerond project
# ----------------------------------------------------------------------------


def open_screen(page: str, project_id: int, **state: object) -> AppTest:
    """Zoals ``open_page``, met extra waarden in de sessie (bijv. welk beeld het scherm toont)."""
    at = AppTest.from_file(APP, default_timeout=60)
    at.query_params["project"] = str(project_id)
    at.session_state["_nav_request"] = page
    for key, value in state.items():
        at.session_state[key] = value
    return at.run()


def labels(widgets) -> list[str]:
    return [item.label for item in widgets]


def shown_text(at: AppTest) -> str:
    return " ".join(element.value for element in (*at.markdown, *at.caption, *at.warning))


def complete(backend: Backend, project_id: int) -> None:
    """Breng een project langs de toegestane weg naar 'Afgerond'."""
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(project_id, status=status)


def test_project_status_control_offers_only_the_allowed_steps_and_reopening_needs_a_reason(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = backend.projects.create("Statusboek (fictief)")

    at = open_page("overview", project.id)
    assert problems(at) == []
    status = widget(at.selectbox, "Status")
    assert status.options == ["Concept", "In productie"]  # "Ter beoordeling" en "Afgerond" komen later
    status.set_value("in_production")
    widget(at.button, "Opslaan").click()
    at.run()
    assert problems(at) == []
    assert backend.projects.get(project.id).status == "in_production"
    assert widget(at.selectbox, "Status").options == ["In productie", "Ter beoordeling"]
    assert "Project heropenen" not in labels(at.expander)
    assert not at.warning  # nog niet op slot

    backend.projects.update(project.id, status="in_review")
    backend.projects.update(project.id, status="completed")
    at = open_page("overview", project.id)
    assert problems(at) == []
    assert any("afgerond" in element.value for element in at.warning)  # het slot staat bovenaan
    status = widget(at.selectbox, "Status")
    assert status.options == ["Afgerond"] and status.disabled  # terug kan alleen via heropenen

    widget(at.button, "Heropenen").click()
    at.run()
    assert len(at.error) == 1 and "Geef een reden op" in at.error[0].value  # de melding van de backend
    assert backend.projects.get(project.id).status == "completed"

    widget(at.text_area, "Waarom heropen je dit project?").set_value("De naam van de knuffel moet anders.")
    widget(at.button, "Heropenen").click()
    at.run()
    assert problems(at) == []
    assert backend.projects.get(project.id).status == "in_production"
    reopened = backend.projects.events(project.id, limit=1)[0]
    assert (reopened.action, reopened.details["reason"]) == ("project.reopened", "De naam van de knuffel moet anders.")
    assert not at.warning  # het slot is eraf


def test_image_screens_offer_only_the_steps_the_backend_allows(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Een afgekeurd beeld komt pas terug na een nieuwe, positieve beoordeling; de schermen bieden niets anders aan."""
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = backend.projects.create("Beeldboek (fictief)")
    scene = backend.scenes.create(project.id, "In het bos")
    image = backend.images.import_generated(
        project.id, png_bytes("red"), "mislukt.png", scene_id=scene.id, status="rejected"
    )
    show_image = {"review_request": image.id}
    reason = "pas weer kandidaat of gekozen worden na een nieuwe beoordeling"

    gallery = open_page("images", project.id)
    review = open_screen("review", project.id, **show_image)
    assert problems(gallery) == problems(review) == []
    assert "Beoordelen" in labels(gallery.button)
    for shown in (gallery, review):
        assert not {"Kiezen", "Toch kandidaat", "Kiezen voor het boek", "Weer kandidaat"} & set(labels(shown.button))
        assert reason in shown_text(shown)
    assert "Archiveren" in labels(review.button)

    backend.reviews.add_review(image.id, "approved", notes="Bij nader inzien bruikbaar.")
    gallery = open_page("images", project.id)
    assert {"Kiezen", "Toch kandidaat"} <= set(labels(gallery.button))
    assert reason not in shown_text(gallery)
    review = open_screen("review", project.id, **show_image)
    widget(review.button, "Kiezen voor het boek").click()
    review.run()
    assert problems(review) == []
    assert backend.images.get(image.id).status == "selected"

    # Afgerond: beoordelen kan nog, de status en de gegevens van het beeld liggen vast.
    complete(backend, project.id)
    review = open_screen("review", project.id, **show_image)
    gallery = open_page("images", project.id)
    assert problems(review) == problems(gallery) == []
    for shown in (review, gallery):
        assert any("afgerond" in element.value for element in shown.warning)
        offered = set(labels(shown.button))
        assert not {"Kiezen", "Afkeuren", "Niet meer gekozen", "Weer kandidaat", "Archiveren"} & offered
    assert "Beoordeling vastleggen" in labels(review.button)
    assert widget(review.button, "Opslaan").disabled  # Herkomst en gegevens


def test_review_screen_says_why_a_rejected_picture_cannot_become_a_reference(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Regressie: van een afgekeurd beeld kon je via "Ook gebruiken als referentiebeeld" een referentie
    # maken, en zo kwam het afgekeurde plaatje terug. De backend zegt nu of het kan, en waarom niet.
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = backend.projects.create("Referentieboek (fictief)")
    scene = backend.scenes.create(project.id, "In het bos")
    hero = backend.bible.create_entity(project.id, "character", "Noor")
    image = backend.images.import_generated(project.id, png_bytes("blue"), "bos.png", scene_id=scene.id)
    backend.images.set_status(image.id, "rejected")
    show_image = {"review_request": image.id}
    reason = backend.images.reference_copy_problem(image.id)
    assert reason.startswith(f"Precies dit bestand is in dit project afgekeurd (afbeelding #{image.id})")

    review = open_screen("review", project.id, **show_image)
    assert problems(review) == []
    assert widget(review.button, "Als referentie toevoegen").disabled
    assert f":material/info: {reason}" in [unescape(caption.value) for caption in review.caption]

    backend.reviews.add_review(image.id, "approved", notes="Bij nader inzien bruikbaar.")
    review = open_screen("review", project.id, **show_image)
    assert not widget(review.button, "Als referentie toevoegen").disabled
    assert f":material/info: {reason}" not in [unescape(caption.value) for caption in review.caption]
    widget(review.multiselect, "Referentie voor").set_value([hero.id])
    widget(review.button, "Als referentie toevoegen").click()
    review.run()
    assert problems(review) == []
    [reference] = backend.images.list(project.id, kind="reference")
    assert (reference.sha256, reference.entity_ids) == (image.sha256, (hero.id,))


def test_prompt_screen_offers_only_the_allowed_status_steps(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = backend.projects.create("Promptboek (fictief)")
    prompt = backend.prompts.create(project.id, "Omslag", "Een meisje met een rode sjaal")
    first = backend.prompts.versions(prompt.id)[0]
    second = backend.prompts.add_version(prompt.id, "Een meisje met een rode sjaal, zachte kleuren")
    third = backend.prompts.add_version(prompt.id, "Een meisje met een blauwe sjaal")
    backend.prompts.add_version(prompt.id, "Een meisje met een groene sjaal")
    backend.prompts.set_status(first.id, "approved")
    backend.prompts.set_status(second.id, "approved")  # versie 1 wordt vervangen
    backend.prompts.set_status(third.id, "rejected")

    at = open_page("prompts", project.id)
    assert problems(at) == []
    buttons = labels(at.button)
    # Alleen versie 4 (experimenteel) heeft knoppen. Intrekken of terugzetten bestaat niet meer.
    assert buttons.count("Goedkeuren voor productie") == buttons.count("Afkeuren") == 1
    assert not {"Goedkeuring intrekken", "Opnieuw goedkeuren", "Terug naar experimenteel"} & set(buttons)
    # De uitleg bij versies zonder knop komt uit de backend (prompts.status_note), niet uit het scherm:
    # zo kan die niet achterlopen op de overgangstabel in taxonomy.py.
    text = unescape(shown_text(at))
    for version in (first, second, third):
        note = backend.prompts.status_note(version.id)
        assert note and note in text, version.status
    assert "Keur die goed; deze wordt dan vervangen" in text  # versie 2, de productieversie
    assert text.count("is een eindstatus") == 2  # versie 1 (vervangen) en versie 3 (afgekeurd)

    widget(at.button, "Goedkeuren voor productie").click()
    at.run()
    assert problems(at) == []
    statuses = {version.version_no: version.status for version in backend.prompts.versions(prompt.id)}
    assert statuses == {1: "superseded", 2: "superseded", 3: "rejected", 4: "approved"}


def test_age_is_a_whole_number_within_the_named_limits(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import json
    import sqlite3

    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    backend = Backend(data_dir)
    project = backend.projects.create("Leeftijdboek (fictief)")
    saved = backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Noor", "child_age": 5})

    def save_typed(typed: str) -> AppTest:
        at = open_page("personalization", project.id)
        assert problems(at) == []
        widget(at.text_input, "Leeftijd").set_value(typed)
        widget(at.button, "Opslaan").click()
        return at.run()

    def stored() -> tuple[int, object]:
        current = backend.bible.get_singleton(project.id, "personalization")
        return current.version_no, current.data.get("child_age")

    # Bewust een tekstveld en geen getalveld (eerder st.number_input met min 1, max 12 en stap 1):
    # het getalveld maakte van "3.5" en "3.9" zonder melding een 3 en van "1,0" een 10, en meldde
    # een leeftijd buiten de grenzen alleen in het Engels. Nu komt het getypte ongewijzigd bij de kern.
    at = open_page("personalization", project.id)
    assert (widget(at.text_input, "Leeftijd").value, stored()) == ("5", (1, 5))
    for typed, message in [
        ("3.5", "moet een heel getal zijn, zonder cijfers achter de komma (niet 3,5)"),
        ("3,5", "moet een heel getal zijn, zonder cijfers achter de komma (niet 3,5)"),
        ("3.9", "moet een heel getal zijn, zonder cijfers achter de komma (niet 3,9)"),
        ("250", f"moet tussen {taxonomy.CHILD_AGE_MIN} en {taxonomy.CHILD_AGE_MAX} jaar liggen; 250 kan niet"),
        ("0", "moet tussen 1 en 12 jaar liggen; 0 kan niet"),
        ("vijf", "moet een getal zijn (bijvoorbeeld 5), geen tekst: “vijf”"),
        ("1.000", "moet een getal zijn (bijvoorbeeld 5), geen tekst: “1.000”"),  # duizend of één? Niet raden.
    ]:
        at = save_typed(typed)
        assert [unescape(element.value) for element in at.error] == [f"'Leeftijd' {message}."], typed
        assert stored() == (1, 5), typed  # niets opgeslagen, ook niet afgerond
        assert widget(at.text_input, "Leeftijd").value == typed  # wat je typte, blijft staan

    for typed, expected in [(" 6 ", 6), ("1,0", 1), ("12", 12)]:  # 1,0 is precies 1, geen 10
        at = save_typed(typed)
        assert problems(at) == []
        version_no, age = stored()
        assert age == expected and type(age) is int, typed
    assert version_no == 4
    assert stored() == (4, 12)
    save_typed("")  # leegmaken is de enige manier om de leeftijd weg te halen
    assert stored() == (5, None)

    # Een oude waarde van vóór de strenge regel (6,5 jaar, buiten de services om): het scherm zegt
    # wat er mis is en laat de waarde letterlijk in het veld staan. Opslaan lukt pas als het veld
    # klopt of leeg is; de oude waarde wordt dus nooit stilletjes afgerond of weggelaten.
    old_data = json.dumps({"child_first_name": "Noor", "child_age": 6.5})
    with sqlite3.connect(data_dir / "kinderboek.db") as conn:
        conn.execute(
            "INSERT INTO bible_entity_versions (entity_id, version_no, name, data, created_at) VALUES (?, ?, ?, ?, ?)",
            (saved.id, 6, saved.name, old_data, "2026-01-01T00:00:00.000Z"),
        )
    conn.close()
    at = open_page("personalization", project.id)
    assert problems(at) == []
    assert any("niet meer geldig" in element.value and "6,5" in element.value for element in at.warning)
    assert widget(at.text_input, "Leeftijd").value == "6,5"
    widget(at.text_input, "Voornaam").set_value("Noa")
    widget(at.button, "Opslaan").click()
    at.run()
    assert [unescape(element.value) for element in at.error] == [
        "'Leeftijd' moet een heel getal zijn, zonder cijfers achter de komma (niet 6,5)."
    ]
    assert backend.bible.get_singleton(project.id, "personalization").version_no == 6


def test_screens_have_no_storage_or_sql_of_their_own() -> None:
    """Harde regel: het Lab is alleen een interface. Opslag en SQL staan uitsluitend in de kern."""
    import kinderboek.lab

    sources = sorted(Path(kinderboek.lab.__file__).parent.rglob("*.py"))
    assert any(source.name == "book.py" for source in sources)
    for source_file in sources:
        source = source_file.read_text(encoding="utf-8")
        for text in ("sqlite3", ".execute(", "SELECT ", "INSERT INTO", "write_bytes", "write_text"):
            assert text not in source, f"{source_file.name} bevat {text!r}"
