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
