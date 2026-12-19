"""Het Production Lab en een boek volgens de Master: opslaan en terugzetten veranderen niets stilletjes.

Gevonden bij de onafhankelijke controle: het scherm *Opmaak en export* stuurde bij "Opmaak opslaan" alleen
zijn eigen velden mee. Elke opslag, ook als alleen de lettergrootte anders was, zette een boek in
EB Garamond terug naar Andika, zwart en gecentreerd, en gooide het eigen tekstvak van een scène weg.
Deze tests klikken daarom echt door het scherm (Streamlit ``AppTest``, zonder browser).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from engine_helpers import STORY, insert_old_layout, make_book, make_master_book, stored_layouts
from streamlit.testing.v1 import AppTest

from kinderboek import engine
from kinderboek.config import ENV_DATA_DIR
from kinderboek.core import Backend, Project

pytestmark = pytest.mark.ui

APP = str(Path(__file__).resolve().parents[1] / "app.py")
BLACK = (0.0, 0.0, 0.0)
BROWN = (0x50 / 255, 0x3C / 255, 0x2C / 255)  # #503C2C, de inkt van de Master


def open_book(project_id: int, section: str) -> AppTest:
    """Open het scherm Opmaak en export op één onderdeel."""
    at = AppTest.from_file(APP, default_timeout=120)
    at.query_params["project"] = str(project_id)
    at.session_state["_nav_request"] = "book"
    at.session_state[f"book_section_{project_id}"] = section
    return at.run()


def problems(at: AppTest) -> list[str]:
    return [element.value for element in (*at.exception, *at.error)]


def widget(widgets, label: str):
    return next(item for item in widgets if item.label == label)


def story_styles(backend: Backend, project_id: int) -> set[tuple]:
    """Hoe de verhaaltekst in het boek staat: (lettertype, kleur, uitlijning, grootte, regelafstand)."""
    plan = engine.build_plan(backend, project_id)
    return {
        (text.style.font, text.style.color, text.style.align, text.style.size_pt, text.style.leading)
        for page in plan.interior.pages
        for text in page.texts
        if text.role == "story"
    }


def changed_keys(new: dict, old: dict) -> set[str]:
    return {key for key in new.keys() | old.keys() if new.get(key) != old.get(key)}


def test_saving_the_layout_in_the_lab_keeps_the_master_typography_and_text_zones(
    backend: Backend, project: Project, data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    zone = {"left": 8.0, "right": 34.0, "top": 15.0, "bottom": 85.0}
    scenes = make_master_book(backend, project, [STORY, STORY], zones={1: zone})
    before = backend.books.get_layout(project.id)
    assert story_styles(backend, project.id) == {("eb_garamond-regular", BROWN, "left", 20.0, 1.4)}

    # Zoals een mens het voorstel voor één kleinere letter overneemt: alleen de lettergrootte verandert.
    at = open_book(project.id, "layout")
    widget(at.selectbox, "Lettergrootte van de verhaaltekst").set_value(19)
    widget(at.button, "Opmaak opslaan").click()
    at.run()
    assert problems(at) == []
    after = backend.books.get_layout(project.id)
    assert after.version_no == before.version_no + 1
    assert changed_keys(after.data, before.data) == {"font_size"}
    assert after.data["scenes"][str(scenes[1].id)]["text_zone"] == zone
    assert story_styles(backend, project.id) == {("eb_garamond-regular", BROWN, "left", 19.0, 1.4)}

    # Een andere indeling voor een scène kiezen gooit haar eigen tekstvak niet weg; de controle zegt dat het
    # bij die indeling niet geldt.
    at = open_book(project.id, "layout")
    at.selectbox(key=f"book_{project.id}_v{after.version_no}__scene_{scenes[1].id}_template").set_value("spread")
    widget(at.button, "Opmaak opslaan").click()
    at.run()
    assert problems(at) == []
    latest = backend.books.get_layout(project.id)
    assert changed_keys(latest.data, after.data) == {"scenes"}
    assert latest.data["scenes"][str(scenes[1].id)] == {**after.data["scenes"][str(scenes[1].id)], "template": "spread"}
    plan = engine.build_plan(backend, project.id)
    assert [finding.scene_id for finding in plan.findings if finding.code == "text_zone_unused"] == [scenes[1].id]


def test_restoring_an_old_version_in_the_lab_brings_back_its_own_typography(
    backend: Backend, project: Project, data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Terugzetten van een versie van vóór de typografie-instellingen, terwijl het boek nu in EB Garamond staat."""
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))
    scenes = make_book(backend, project, ["spread", "spread"], font_size=18)
    insert_old_layout(backend, project.id, backend.books.get_layout(project.id).data)
    old = backend.books.get_layout(project.id)
    master = backend.books.save_layout(
        project.id, {**engine.master_layout(scene.id for scene in scenes), "cover": old.data["cover"]}
    )
    assert story_styles(backend, project.id) == {("eb_garamond-regular", BROWN, "left", 20.0, 1.4)}

    at = open_book(project.id, "layout")
    at.button(key=f"book_restore_{old.id}").click()
    at.run()
    assert problems(at) == []
    restored = backend.books.get_layout(project.id)
    assert restored.version_no == master.version_no + 1
    assert restored.data == old.data
    assert stored_layouts(backend, project.id)[-1]["font_family"] == "andika"  # nu uitgeschreven in de versie
    assert story_styles(backend, project.id) == {("regular", BLACK, "center", 18.0, 1.5)}
