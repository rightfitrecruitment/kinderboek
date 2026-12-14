"""Blijven gegevens bewaard na het herstarten van de applicatie?

Twee niveaus:

1. Een nieuw ``Backend``-object op dezelfde datamap (zoals bij een herstart van Streamlit).
2. Een écht nieuw Python-proces: het ene proces schrijft en stopt, een ander proces leest.
   Dat is precies wat er gebeurt als je de applicatie afsluit en later weer opstart.

Verder: de regel dat de kern geen interface-bibliotheek importeert.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

from helpers import png_bytes

import kinderboek.core
from kinderboek.config import ENV_DATA_DIR, default_data_dir
from kinderboek.core import Backend


def _fill(backend: Backend) -> dict:
    """Maak een compleet projectje aan en geef terug wat er later weer moet staan."""
    project = backend.projects.create("Mila en de verdwenen ster", "Fictief")
    backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila", "child_age": 6})
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"clothing": "rode sjaal"})
    backend.bible.update_entity(mila.id, "Mila", {"clothing": "gele regenjas"}, change_note="ander seizoen")
    scene = backend.scenes.create(project.id, "Wakker worden", "Mila opent haar ogen.", "Ochtendlicht", [mila.id])
    prompt = backend.prompts.create(project.id, "Scène 1", "Een meisje wordt wakker", scene_id=scene.id)
    first_version = backend.prompts.versions(prompt.id)[0]
    second_version = backend.prompts.add_version(prompt.id, "Een meisje met krullen wordt wakker", based_on_version_id=first_version.id)
    backend.prompts.set_status(second_version.id, "approved")
    reference = backend.images.import_reference(project.id, png_bytes("red"), "mila.png", entity_ids=[mila.id])
    image = backend.images.import_generated(
        project.id, png_bytes("blue"), "scene1.png", scene_id=scene.id, prompt_version_id=second_version.id, status="selected"
    )
    review = backend.reviews.add_review(image.id, "needs_changes", scores={"clothing": 2}, notes="jas klopt niet", reviewer="Anna")
    backend.reviews.add_issue(
        image.id, "clothing", "high", "Jas is groen", entity_id=mila.id, compared_image_id=reference.id, review_id=review.id
    )
    backend.snapshots.create(project.id, "v1")
    backend.settings.set("reviewer", "Anna")
    return _state(backend, project.id)


def _state(backend: Backend, project_id: int) -> dict:
    """Alles wat we na een herstart terug willen zien, als één vergelijkbaar geheel."""
    images = backend.images.list(project_id)
    return {
        "projects": [project.title for project in backend.projects.list()],
        "bible": backend.snapshots.export_current(project_id),
        "entity_history": {
            entity.id: [(version.version_no, version.data, version.change_note) for version in backend.bible.history(entity.id)]
            for entity in backend.bible.list_entities(project_id)
        },
        "prompt_versions": [
            (version.version_no, version.status, version.text, version.based_on_version_no)
            for version in backend.prompts.project_versions(project_id)
        ],
        "image_files_ok": [backend.images.path(image).read_bytes()[:8].hex() for image in images],
        "issues": [(issue.category, issue.description, issue.status) for issue in backend.reviews.list_issues(project_id)],
        "snapshots": [(snapshot.version_no, snapshot.content_hash) for snapshot in backend.snapshots.list(project_id)],
        "events": len(backend.projects.events(project_id, limit=1000)),
        "reviewer": backend.settings.get("reviewer"),
        "integrity": backend.check_integrity(),
    }


def test_data_survives_a_new_backend_on_the_same_directory(data_dir: Path) -> None:
    before = _fill(Backend(data_dir))

    reopened = Backend(data_dir)  # "herstart": niets gedeeld met het eerste object
    after = _state(reopened, project_id=1)

    assert after == before
    assert after["integrity"] == []
    assert len(after["entity_history"]) == 2 and after["prompt_versions"][0][1] == "approved"


def test_data_survives_a_real_process_restart(tmp_path: Path) -> None:
    """Proces 1 schrijft en stopt. Proces 2 start daarna en moet exact hetzelfde teruglezen."""
    data_dir = tmp_path / "data"
    env = {**os.environ, ENV_DATA_DIR: str(data_dir)}
    tests_dir = str(Path(__file__).parent)

    def run(code: str) -> dict:
        script = f"import sys, json\nsys.path.insert(0, {tests_dir!r})\n" + textwrap.dedent(code)
        result = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=120)
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    written = run(
        """
        from kinderboek.core import Backend
        from test_persistence import _fill
        print(json.dumps(_fill(Backend()), default=str))
        """
    )
    read_back = run(
        """
        from kinderboek.core import Backend
        from test_persistence import _state
        print(json.dumps(_state(Backend(), project_id=1), default=str))
        """
    )

    assert read_back == written
    assert read_back["projects"] == ["Mila en de verdwenen ster"]
    assert read_back["integrity"] == []
    assert (data_dir / "kinderboek.db").is_file()


def test_failed_operation_leaves_no_partial_data(backend: Backend, project) -> None:
    """Een bewerking die halverwege mislukt, laat niets achter (ook geen logregel)."""
    events_before = len(backend.projects.events(project.id, limit=1000))
    try:
        backend.scenes.create(project.id, "Scène met kapotte koppeling", entity_ids=[424242])
    except Exception:
        pass
    assert backend.scenes.list(project.id, include_archived=True) == []
    assert len(backend.projects.events(project.id, limit=1000)) == events_before


def test_data_directory_comes_from_the_environment(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(tmp_path / "elders"))
    assert default_data_dir() == (tmp_path / "elders").resolve()
    backend = Backend()
    assert backend.data_dir == (tmp_path / "elders").resolve()
    assert backend.info().schema_version >= 1


def test_database_backup_is_a_complete_copy(backend: Backend, project) -> None:
    backend.bible.create_entity(project.id, "character", "Mila")
    backup_path = backend.backup_database()
    assert backup_path.parent == backend.data_dir / "backups"

    restored_dir = backend.data_dir.parent / "teruggezet"
    restored_dir.mkdir()
    (restored_dir / "kinderboek.db").write_bytes(backup_path.read_bytes())
    restored = Backend(restored_dir)
    assert [item.title for item in restored.projects.list()] == [project.title]
    assert [entity.name for entity in restored.bible.list_entities(project.id, "character")] == ["Mila"]


# ------------------------------------------------------------------ architectuur


def test_core_does_not_import_any_interface_library() -> None:
    """De kern moet bruikbaar zijn zonder Streamlit: zo kan elke interface dezelfde backend gebruiken."""
    code = "import sys, kinderboek.core; print('streamlit' in sys.modules)"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"

    core_dir = Path(kinderboek.core.__file__).parent
    for source_file in core_dir.rglob("*.py"):
        source = source_file.read_text(encoding="utf-8")
        assert "import streamlit" not in source and "from streamlit" not in source, source_file.name
        assert "kinderboek.lab" not in source and "from ..lab" not in source, source_file.name
