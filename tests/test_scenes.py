"""Tests voor scènes: versies van de inhoud, koppelingen met de Story Bible en de volgorde in het boek."""

from __future__ import annotations

import pytest

from kinderboek.core import Backend, NotFoundError, Project, ValidationError


@pytest.fixture
def cast(backend: Backend, project: Project) -> dict[str, int]:
    return {
        "mila": backend.bible.create_entity(project.id, "character", "Mila").id,
        "room": backend.bible.create_entity(project.id, "location", "Slaapkamer").id,
        "lamp": backend.bible.create_entity(project.id, "object", "Sterrenlamp").id,
    }


def test_scenes_are_appended_in_book_order(backend: Backend, project: Project) -> None:
    for title in ("Wakker worden", "De tuin", "Naar bed"):
        backend.scenes.create(project.id, title)
    scenes = backend.scenes.list(project.id)
    assert [(scene.position, scene.title) for scene in scenes] == [(1, "Wakker worden"), (2, "De tuin"), (3, "Naar bed")]


def test_scene_content_is_versioned(backend: Backend, project: Project, cast: dict[str, int]) -> None:
    scene = backend.scenes.create(project.id, "Wakker worden", "Mila opent haar ogen.", "Ochtendlicht", [cast["mila"]])
    updated = backend.scenes.update(
        scene.id,
        "Wakker worden",
        "Mila opent haar ogen en gaapt.",
        "Ochtendlicht door het raam",
        [cast["mila"], cast["room"]],
        change_note="tekst aangescherpt",
    )

    assert updated.version_no == 2
    assert updated.entity_ids == tuple(sorted([cast["mila"], cast["room"]]))

    history = backend.scenes.history(scene.id)
    assert [version.version_no for version in history] == [2, 1]
    assert history[1].story_text == "Mila opent haar ogen."
    assert history[1].entity_ids == (cast["mila"],)  # ook de koppelingen horen bij de versie
    assert history[0].change_note == "tekst aangescherpt"


def test_saving_scene_without_changes_adds_no_version(backend: Backend, project: Project, cast: dict[str, int]) -> None:
    scene = backend.scenes.create(project.id, "Titel", "Tekst", "Beeld", [cast["mila"], cast["lamp"]])
    # Zelfde inhoud; koppelingen in andere volgorde en dubbel, Windows-regeleinden in de tekst.
    same = backend.scenes.update(scene.id, " Titel ", "Tekst\r\n", "Beeld", [cast["lamp"], cast["mila"], cast["mila"]])
    assert same.version_no == 1


def test_restore_scene_brings_back_text_and_links(backend: Backend, project: Project, cast: dict[str, int]) -> None:
    scene = backend.scenes.create(project.id, "Titel", "Eerste tekst", "", [cast["mila"]])
    backend.scenes.update(scene.id, "Titel", "Tweede tekst", "", [cast["room"]])

    restored = backend.scenes.restore(scene.id, 1)

    assert restored.version_no == 3
    assert restored.story_text == "Eerste tekst" and restored.entity_ids == (cast["mila"],)
    assert backend.scenes.get_version(scene.id, 2).story_text == "Tweede tekst"
    with pytest.raises(NotFoundError):
        backend.scenes.restore(scene.id, 9)


def test_scene_links_must_point_to_cast_of_the_same_project(backend: Backend, project: Project) -> None:
    other_project = backend.projects.create("Ander boek")
    stranger = backend.bible.create_entity(other_project.id, "character", "Vreemde")
    style = backend.bible.save_singleton(project.id, "style", {"medium": "aquarel"})

    with pytest.raises(ValidationError, match="ander project"):
        backend.scenes.create(project.id, "Titel", entity_ids=[stranger.id])
    with pytest.raises(ValidationError, match="Alleen personages"):
        backend.scenes.create(project.id, "Titel", entity_ids=[style.id])
    with pytest.raises(ValidationError, match="bestaat niet"):
        backend.scenes.create(project.id, "Titel", entity_ids=[98765])
    assert backend.scenes.list(project.id) == []  # de mislukte pogingen lieten niets achter


def test_scene_keeps_link_to_an_entity_that_was_archived_later(
    backend: Backend, project: Project, cast: dict[str, int]
) -> None:
    scene = backend.scenes.create(project.id, "Titel", entity_ids=[cast["mila"], cast["lamp"]])
    backend.bible.set_archived(cast["lamp"], True)
    updated = backend.scenes.update(scene.id, "Titel", "nieuwe tekst", "", [cast["mila"], cast["lamp"]])
    assert updated.version_no == 2 and cast["lamp"] in updated.entity_ids


def test_move_and_reorder(backend: Backend, project: Project) -> None:
    a, b, c = (backend.scenes.create(project.id, title) for title in "ABC")

    backend.scenes.move(c.id, -2)
    assert [scene.title for scene in backend.scenes.list(project.id)] == ["C", "A", "B"]

    backend.scenes.move(c.id, -5)  # verder dan het begin kan niet: blijft op 1
    backend.scenes.move(a.id, +1)
    assert [(scene.position, scene.title) for scene in backend.scenes.list(project.id)] == [(1, "C"), (2, "B"), (3, "A")]

    backend.scenes.reorder(project.id, [a.id, b.id, c.id])
    assert [scene.title for scene in backend.scenes.list(project.id)] == ["A", "B", "C"]

    with pytest.raises(ValidationError):
        backend.scenes.reorder(project.id, [a.id, b.id])  # onvolledig
    with pytest.raises(ValidationError):
        backend.scenes.reorder(project.id, [a.id, b.id, b.id])  # dubbel

    # Volgorde wijzigen maakt geen nieuwe inhoudsversies.
    assert all(scene.version_no == 1 for scene in backend.scenes.list(project.id))


def test_archiving_closes_the_gap_and_unarchiving_appends(backend: Backend, project: Project) -> None:
    a, b, c = (backend.scenes.create(project.id, title) for title in "ABC")

    archived = backend.scenes.set_archived(b.id, True)
    assert archived.is_archived and archived.position == 0
    assert [(scene.position, scene.title) for scene in backend.scenes.list(project.id)] == [(1, "A"), (2, "C")]
    with pytest.raises(ValidationError):
        backend.scenes.move(b.id, 1)

    backend.scenes.set_archived(b.id, False)
    assert [(scene.position, scene.title) for scene in backend.scenes.list(project.id)] == [(1, "A"), (2, "C"), (3, "B")]
    assert len(backend.scenes.list(project.id, include_archived=True)) == 3
    assert backend.scenes.get(a.id).position == 1 and backend.scenes.get(c.id).position == 2


def test_featuring_finds_scenes_by_current_links_only(backend: Backend, project: Project, cast: dict[str, int]) -> None:
    first = backend.scenes.create(project.id, "Een", entity_ids=[cast["mila"], cast["lamp"]])
    second = backend.scenes.create(project.id, "Twee", entity_ids=[cast["mila"]])
    backend.scenes.update(first.id, "Een", "", "", [cast["mila"]])  # lamp verdwijnt uit scène 1

    assert [scene.id for scene in backend.scenes.featuring(cast["mila"])] == [first.id, second.id]
    assert backend.scenes.featuring(cast["lamp"]) == []
