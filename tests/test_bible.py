"""Tests voor projecten en de versiegeschiedenis van Story Bible-onderdelen."""

from __future__ import annotations

import pytest

from kinderboek.core import Backend, NotFoundError, Project, ValidationError

# ------------------------------------------------------------------- projecten


def test_create_get_and_list_projects(backend: Backend) -> None:
    first = backend.projects.create("  Mila en   de ster  ", "omschrijving")
    second = backend.projects.create("Sam bouwt een raket")

    assert first.title == "Mila en de ster"  # witruimte opgeschoond
    assert first.status == "draft" and not first.is_archived
    assert backend.projects.get(first.id) == first
    assert {project.id for project in backend.projects.list()} == {first.id, second.id}


def test_project_title_is_required(backend: Backend) -> None:
    with pytest.raises(ValidationError):
        backend.projects.create("   ")
    with pytest.raises(ValidationError):
        backend.projects.create("x" * 500)


def test_unknown_project_raises_not_found(backend: Backend) -> None:
    with pytest.raises(NotFoundError):
        backend.projects.get(999)
    assert backend.projects.find(999) is None


def test_update_project_logs_old_and_new_values(backend: Backend, project: Project) -> None:
    updated = backend.projects.update(project.id, title="Nieuwe titel", status="in_production")
    assert (updated.title, updated.status, updated.description) == ("Nieuwe titel", "in_production", project.description)

    event = backend.projects.events(project.id)[0]
    assert event.action == "project.updated"
    assert event.details["title"] == {"old": project.title, "new": "Nieuwe titel"}

    with pytest.raises(ValidationError):
        backend.projects.update(project.id, status="bestaat-niet")


def test_archived_projects_are_hidden_but_not_gone(backend: Backend, project: Project) -> None:
    backend.projects.set_archived(project.id, True)
    assert backend.projects.list() == []
    assert [item.id for item in backend.projects.list(include_archived=True)] == [project.id]

    backend.projects.set_archived(project.id, False)
    assert [item.id for item in backend.projects.list()] == [project.id]


def test_most_recently_changed_project_is_listed_first(backend: Backend) -> None:
    older = backend.projects.create("Eerste")
    newer = backend.projects.create("Tweede")
    assert [item.id for item in backend.projects.list()] == [newer.id, older.id]

    backend.bible.create_entity(older.id, "character", "Mila")  # werk aan het oudste project
    assert backend.projects.list()[0].id == older.id


# -------------------------------------------------------- Story Bible-onderdelen


def test_new_entity_starts_at_version_one(backend: Backend, project: Project) -> None:
    mila = backend.bible.create_entity(
        project.id, "character", "Mila", {"hair": "bruine krullen", "clothing": "rode sjaal"}
    )
    assert (mila.version_no, mila.name, mila.kind) == (1, "Mila", "character")
    assert mila.data == {"hair": "bruine krullen", "clothing": "rode sjaal"}
    assert backend.bible.get_entity(mila.id) == mila


def test_every_save_adds_a_version_and_keeps_the_old_ones(backend: Backend, project: Project) -> None:
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"clothing": "rode sjaal"})
    backend.bible.update_entity(mila.id, "Mila", {"clothing": "gele regenjas"}, change_note="ander seizoen")
    current = backend.bible.update_entity(mila.id, "Milla", {"clothing": "gele regenjas"}, actor="Anna")

    assert current.version_no == 3 and current.name == "Milla" and current.updated_by == "Anna"

    history = backend.bible.history(mila.id)
    assert [version.version_no for version in history] == [3, 2, 1]  # nieuwste eerst
    assert [version.data.get("clothing") for version in history] == ["gele regenjas", "gele regenjas", "rode sjaal"]
    assert history[1].change_note == "ander seizoen"
    assert backend.bible.get_version(mila.id, 1).name == "Mila"  # ook de oude naam is bewaard


def test_saving_without_changes_adds_no_version(backend: Backend, project: Project) -> None:
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"hair": "bruin"})
    # Zelfde inhoud, alleen anders ingetypt (spaties, lege velden):
    same = backend.bible.update_entity(mila.id, " Mila ", {"hair": " bruin ", "eyes": "  "})
    assert same.version_no == 1
    assert len(backend.bible.history(mila.id)) == 1


def test_restore_appends_a_copy_and_keeps_full_history(backend: Backend, project: Project) -> None:
    mila = backend.bible.create_entity(project.id, "character", "Mila", {"clothing": "rode sjaal"})
    backend.bible.update_entity(mila.id, "Mila", {"clothing": "gele regenjas"})

    restored = backend.bible.restore(mila.id, 1)

    assert restored.version_no == 3
    assert restored.data == {"clothing": "rode sjaal"}
    assert restored.change_note == "Hersteld vanaf versie 1"
    # Versie 2 is niet weg: de geschiedenis groeit alleen.
    assert backend.bible.get_version(mila.id, 2).data == {"clothing": "gele regenjas"}

    # Herstellen naar wat er al staat doet niets.
    assert backend.bible.restore(mila.id, 1).version_no == 3

    with pytest.raises(NotFoundError):
        backend.bible.restore(mila.id, 42)


def test_entity_data_is_validated_against_the_kind(backend: Backend, project: Project) -> None:
    with pytest.raises(ValidationError, match="Onbekende velden"):
        backend.bible.create_entity(project.id, "character", "Mila", {"bestaat_niet": "x"})
    with pytest.raises(ValidationError, match="geen geldige keuze"):
        backend.bible.create_entity(project.id, "character", "Mila", {"role": "Astronaut"})
    with pytest.raises(ValidationError, match="Onbekend soort"):
        backend.bible.create_entity(project.id, "ruimteschip", "Apollo")
    with pytest.raises(ValidationError):
        backend.bible.create_entity(project.id, "character", "   ")
    with pytest.raises(NotFoundError):
        backend.bible.create_entity(999, "character", "Mila")
    assert backend.bible.list_entities(project.id) == []  # er is niets half opgeslagen


def test_unicode_and_multiline_text_round_trip(backend: Backend, project: Project) -> None:
    text = "Zoë draagt een “gebreide” sjaal 🧣\nmet franjes — altijd."
    entity = backend.bible.create_entity(project.id, "character", "Zoë", {"clothing": text})
    assert backend.bible.get_entity(entity.id).data["clothing"] == text


def test_singletons_exist_once_per_project(backend: Backend, project: Project) -> None:
    assert backend.bible.get_singleton(project.id, "personalization") is None

    first = backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila", "child_age": 6})
    second = backend.bible.save_singleton(project.id, "personalization", {"child_first_name": "Mila", "child_age": 7})

    assert first.id == second.id and second.version_no == 2
    assert second.data == {"child_first_name": "Mila", "child_age": 7}
    assert len(backend.bible.list_entities(project.id, "personalization")) == 1

    with pytest.raises(ValidationError, match="moet een getal zijn"):
        backend.bible.save_singleton(project.id, "personalization", {"child_age": "zes"})
    with pytest.raises(ValidationError):
        backend.bible.create_entity(project.id, "personalization", "Tweede personalisatie")
    with pytest.raises(ValidationError):
        backend.bible.save_singleton(project.id, "character", {})
    with pytest.raises(ValidationError):
        backend.bible.set_archived(first.id, True)


def test_singletons_of_different_projects_are_independent(backend: Backend, project: Project) -> None:
    other = backend.projects.create("Ander boek")
    backend.bible.save_singleton(project.id, "style", {"medium": "aquarel"})
    backend.bible.save_singleton(other.id, "style", {"medium": "potlood"})
    assert backend.bible.get_singleton(project.id, "style").data == {"medium": "aquarel"}
    assert backend.bible.get_singleton(other.id, "style").data == {"medium": "potlood"}


def test_list_entities_filters_by_kind_and_archive_flag(backend: Backend, project: Project) -> None:
    mila = backend.bible.create_entity(project.id, "character", "Mila")
    backend.bible.create_entity(project.id, "character", "beer")
    room = backend.bible.create_entity(project.id, "location", "Slaapkamer")

    assert [entity.name for entity in backend.bible.list_entities(project.id, "character")] == ["beer", "Mila"]
    assert {entity.id for entity in backend.bible.list_entities(project.id)} >= {mila.id, room.id}

    backend.bible.set_archived(mila.id, True)
    assert [entity.name for entity in backend.bible.list_entities(project.id, "character")] == ["beer"]
    archived = backend.bible.list_entities(project.id, "character", include_archived=True)
    assert {entity.name for entity in archived} == {"beer", "Mila"}
    assert len(backend.bible.history(mila.id)) == 1  # archiveren raakt de geschiedenis niet


def test_every_change_is_logged(backend: Backend, project: Project) -> None:
    mila = backend.bible.create_entity(project.id, "character", "Mila", actor="Anna")
    backend.bible.update_entity(mila.id, "Mila", {"hair": "bruin"}, actor="Anna")
    backend.bible.restore(mila.id, 1, actor="Bram")
    backend.bible.set_archived(mila.id, True, actor="Bram")

    events = backend.projects.events(project.id)
    assert [event.action for event in events][:4] == [
        "entity.archived",
        "entity.restored",
        "entity.version_added",
        "entity.created",
    ]
    assert events[1].actor == "Bram" and events[1].details["from_version"] == 1
