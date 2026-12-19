"""Tests voor prompts: versies naast elkaar, en de scheiding experimenteel / goedgekeurd."""

from __future__ import annotations

import pytest

from kinderboek.core import Backend, Project, ValidationError


def test_new_prompt_starts_experimental_at_version_one(backend: Backend, project: Project) -> None:
    prompt = backend.prompts.create(
        project.id, "Scène 1", "Een meisje wordt wakker", model="voorbeeldmodel", settings={"seed": 42, "leeg": " "}
    )
    assert (prompt.version_count, prompt.latest_version_no, prompt.approved_version_no) == (1, 1, None)

    version = backend.prompts.versions(prompt.id)[0]
    assert version.status == "experimental"
    assert version.settings == {"seed": "42"}  # waarden als tekst, lege instellingen vervallen
    assert version.based_on_version_id is None


def test_versions_accumulate_with_lineage(backend: Backend, project: Project) -> None:
    prompt = backend.prompts.create(project.id, "Scène 1", "versie een")
    v1 = backend.prompts.versions(prompt.id)[0]
    v2 = backend.prompts.add_version(prompt.id, "versie twee", based_on_version_id=v1.id, change_note="meer detail")
    v3 = backend.prompts.add_version(prompt.id, "versie drie", based_on_version_id=v1.id)  # tweede experiment vanaf v1

    assert [version.version_no for version in backend.prompts.versions(prompt.id)] == [3, 2, 1]
    assert (v2.based_on_version_no, v3.based_on_version_no) == (1, 1)
    assert v2.change_note == "meer detail"
    assert backend.prompts.get_version(v1.id).text == "versie een"  # oude tekst onaangetast
    assert backend.prompts.get(prompt.id).version_count == 3


def test_identical_version_is_refused(backend: Backend, project: Project) -> None:
    prompt = backend.prompts.create(project.id, "Scène 1", "zelfde tekst", settings={"seed": "1"})
    with pytest.raises(ValidationError, match="identiek"):
        backend.prompts.add_version(prompt.id, " zelfde tekst ", settings={"seed": 1})
    # Een andere instelling is wél een nieuwe versie.
    assert backend.prompts.add_version(prompt.id, "zelfde tekst", settings={"seed": "2"}).version_no == 2


def test_prompt_text_is_required(backend: Backend, project: Project) -> None:
    with pytest.raises(ValidationError):
        backend.prompts.create(project.id, "Leeg", "   ")
    prompt = backend.prompts.create(project.id, "Scène 1", "tekst")
    with pytest.raises(ValidationError):
        backend.prompts.add_version(prompt.id, "")
    with pytest.raises(ValidationError):
        backend.prompts.create(project.id, "Fout doel", "tekst", purpose="onbekend")


def test_only_one_version_per_prompt_can_be_approved(backend: Backend, project: Project) -> None:
    prompt = backend.prompts.create(project.id, "Scène 1", "versie een")
    v1 = backend.prompts.versions(prompt.id)[0]
    v2 = backend.prompts.add_version(prompt.id, "versie twee")
    v3 = backend.prompts.add_version(prompt.id, "versie drie")

    backend.prompts.set_status(v1.id, "approved")
    assert backend.prompts.get(prompt.id).approved_version_no == 1

    backend.prompts.set_status(v3.id, "approved")  # goedkeuren vervangt de vorige productieversie
    statuses = {version.version_no: version.status for version in backend.prompts.versions(prompt.id)}
    assert statuses == {1: "superseded", 2: "experimental", 3: "approved"}
    assert backend.prompts.get(prompt.id).approved_version_no == 3

    backend.prompts.set_status(v2.id, "rejected")
    # Aangescherpt (statusregels): goedkeuring intrekken kon eerst, nu niet meer. Een goedgekeurde
    # versie wordt alleen vervangen doordat je een andere versie goedkeurt; zo staat er nooit
    # ongemerkt géén productieversie meer klaar. Afgekeurd en vervangen zijn eindstatussen.
    with pytest.raises(ValidationError, match="Keur die goed"):
        backend.prompts.set_status(v3.id, "experimental")
    with pytest.raises(ValidationError, match="verandert niet meer van status"):
        backend.prompts.set_status(v2.id, "experimental")
    assert backend.prompts.get(prompt.id).approved_version_no == 3

    with pytest.raises(ValidationError):
        backend.prompts.set_status(v2.id, "bestaat-niet")


def test_approval_is_per_prompt(backend: Backend, project: Project) -> None:
    first = backend.prompts.create(project.id, "Scène 1", "a")
    second = backend.prompts.create(project.id, "Scène 2", "b")
    backend.prompts.set_status(backend.prompts.versions(first.id)[0].id, "approved")
    backend.prompts.set_status(backend.prompts.versions(second.id)[0].id, "approved")
    assert backend.prompts.get(first.id).approved_version_no == 1
    assert backend.prompts.get(second.id).approved_version_no == 1


def test_status_changes_are_logged_with_old_and_new_value(backend: Backend, project: Project) -> None:
    prompt = backend.prompts.create(project.id, "Scène 1", "a")
    v1 = backend.prompts.versions(prompt.id)[0]
    v2 = backend.prompts.add_version(prompt.id, "b")
    backend.prompts.set_status(v1.id, "approved", actor="Anna")
    backend.prompts.set_status(v2.id, "approved", actor="Anna")

    event = backend.projects.events(project.id)[0]
    assert event.action == "prompt_version.status_changed" and event.actor == "Anna"
    assert event.details == {
        "prompt": "Scène 1",
        "version_no": 2,
        "old": "experimental",
        "new": "approved",
        "superseded_version_no": 1,
    }


def test_prompt_can_be_tied_to_a_scene_of_the_same_project_only(backend: Backend, project: Project) -> None:
    scene = backend.scenes.create(project.id, "Scène 1")
    other_scene = backend.scenes.create(backend.projects.create("Ander boek").id, "Vreemde scène")

    prompt = backend.prompts.create(project.id, "Scène 1", "tekst", scene_id=scene.id)
    assert prompt.scene_id == scene.id
    with pytest.raises(ValidationError, match="ander project"):
        backend.prompts.create(project.id, "Fout", "tekst", scene_id=other_scene.id)

    updated = backend.prompts.update_details(prompt.id, name="Stijlprompt", purpose="style", scene_id=None)
    assert (updated.name, updated.purpose, updated.scene_id) == ("Stijlprompt", "style", None)
    assert updated.version_count == 1  # details wijzigen maakt geen nieuwe versie


def test_lineage_may_cross_prompts_but_not_projects(backend: Backend, project: Project) -> None:
    source = backend.prompts.create(project.id, "Scène 1", "basis")
    target = backend.prompts.create(project.id, "Scène 2", "iets anders")
    base = backend.prompts.versions(source.id)[0]
    derived = backend.prompts.add_version(target.id, "basis", based_on_version_id=base.id)
    assert derived.based_on_version_id == base.id

    foreign = backend.prompts.create(backend.projects.create("Ander boek").id, "Vreemd", "x")
    with pytest.raises(ValidationError, match="ander project"):
        backend.prompts.add_version(target.id, "nog anders", based_on_version_id=backend.prompts.versions(foreign.id)[0].id)


def test_archived_prompts_are_hidden_from_lists(backend: Backend, project: Project) -> None:
    prompt = backend.prompts.create(project.id, "Scène 1", "tekst")
    backend.prompts.set_archived(prompt.id, True)
    assert backend.prompts.list(project.id) == []
    assert backend.prompts.project_versions(project.id) == []
    assert len(backend.prompts.list(project.id, include_archived=True)) == 1
    assert len(backend.prompts.versions(prompt.id)) == 1  # de versies zelf blijven
