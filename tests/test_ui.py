"""Rooktests voor het Production Lab: elk scherm tekent zonder foutmelding.

De schermen draaien hier zonder browser (Streamlit ``AppTest``), elk tegen een eigen datamap.
Dit vangt kapotte schermen na een wijziging in de kern; het test niet hoe iets eruitziet en
klikt niet door de schermen heen.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from kinderboek.config import ENV_DATA_DIR
from kinderboek.core import Backend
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

    # 3. Bevestigen zonder bron wordt geweigerd; met bron ligt het vast.
    at = open_book(project.id, "spec")
    confirm = "Ik heb deze maten overgenomen uit de officiële aanleverspecificatie van de drukker"
    widget(at.checkbox, confirm).check()
    widget(at.button, "Maten vastleggen").click()
    at.run()
    assert [error.value for error in at.error] != []
    assert Backend(data_dir).books.get_print_spec(DEFAULT_SPEC.product_id) is None

    widget(at.text_input, "Waar komen deze maten vandaan?").set_value("test: maten uit de portal")
    widget(at.button, "Maten vastleggen").click()
    at.run()
    assert problems(at) == []
    assert Backend(data_dir).books.get_print_spec(DEFAULT_SPEC.product_id).is_confirmed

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
    for part in ("interior", "cover"):
        assert backend.books.export_path(export, part).read_bytes().startswith(b"%PDF-")
    assert backend.check_integrity() == []


def test_screens_have_no_storage_or_sql_of_their_own() -> None:
    """Harde regel: het Lab is alleen een interface. Opslag en SQL staan uitsluitend in de kern."""
    import kinderboek.lab

    sources = sorted(Path(kinderboek.lab.__file__).parent.rglob("*.py"))
    assert any(source.name == "book.py" for source in sources)
    for source_file in sources:
        source = source_file.read_text(encoding="utf-8")
        for text in ("sqlite3", ".execute(", "SELECT ", "INSERT INTO", "write_bytes", "write_text"):
            assert text not in source, f"{source_file.name} bevat {text!r}"
