"""Vijandige tests voor prompts en afbeeldingen (``core/prompts.py`` en ``core/images.py``).

Deze tests vallen de beloofde regels van het datamodel aan via de publieke API:

- hooguit één goedgekeurde versie per prompt en hooguit één gekozen beeld per scène, na
  *elke* reeks bewerkingen;
- herkomst van beelden klopt altijd (scèneversie hoort bij de scène, niets lekt tussen projecten);
- elke echte wijziging staat in het logboek, een mislukte of lege bewerking laat geen spoor na;
- een gebruikersfout levert een ``ValidationError``/``NotFoundError`` op, nooit een rauwe SQLite-fout.

Ruwe SQL (``backend.db``) wordt alleen gebruikt om de toestand te *bekijken*.
Tests met ``xfail(strict=True, reason="BUG: ...")`` leggen een gevonden fout vast: ze slagen
vanzelf "onverwacht" zodra de fout is opgelost en moeten dan hun markering kwijtraken.
"""

from __future__ import annotations

import json
import random
import sqlite3
import threading
from pathlib import Path

import pytest
from helpers import jpeg_bytes, png_bytes

from kinderboek.core import Backend, KinderboekError, NotFoundError, Project, Prompt, ValidationError

PROMPT_STATUSES = ("experimental", "approved", "superseded", "rejected")
IMAGE_STATUSES = ("candidate", "selected", "rejected")


# ----------------------------------------------------------------------------
# Hulpfuncties (alleen kijken, nooit schrijven)
# ----------------------------------------------------------------------------


def event_count(backend: Backend) -> int:
    with backend.db.read() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM events").fetchone()[0])


def last_event_id(backend: Backend) -> int:
    with backend.db.read() as conn:
        return int(conn.execute("SELECT COALESCE(MAX(id), 0) FROM events").fetchone()[0])


def events_since(backend: Backend, project_id: int, after_id: int) -> list:
    """De logregels van een project die ná ``after_id`` zijn geschreven, de oudste eerst."""
    newer = [event for event in backend.projects.events(project_id, limit=1000) if event.id > after_id]
    return sorted(newer, key=lambda event: event.id)


def db_state(backend: Backend) -> dict[str, list[tuple]]:
    """Een volledige momentopname van alles wat prompts en afbeeldingen kunnen wijzigen."""
    tables = {
        "prompts": "id",
        "prompt_versions": "id",
        "images": "id",
        "image_entities": "image_id, entity_id",
    }
    with backend.db.read() as conn:
        return {
            table: [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY {order}")]  # noqa: S608
            for table, order in tables.items()
        }


def broken_rules(backend: Backend) -> list[str]:
    """Controleer de harde regels rechtstreeks in de database. Een lege lijst = alles klopt."""
    checks = {
        "meer dan één goedgekeurde versie per prompt": (
            "SELECT prompt_id FROM prompt_versions WHERE status = 'approved' GROUP BY prompt_id HAVING COUNT(*) > 1"
        ),
        "meer dan één gekozen beeld per scène": (
            "SELECT scene_id FROM images WHERE status = 'selected' GROUP BY scene_id HAVING COUNT(*) > 1"
        ),
        "gekozen beeld zonder scène of in het archief": (
            "SELECT id FROM images WHERE status = 'selected' AND (scene_id IS NULL OR is_archived = 1)"
        ),
        "referentiebeeld met status of scène": (
            "SELECT id FROM images WHERE kind = 'reference' AND (status IS NOT NULL OR scene_id IS NOT NULL)"
        ),
        "gegenereerd beeld zonder status": "SELECT id FROM images WHERE kind = 'generated' AND status IS NULL",
        "scèneversie hoort niet bij de scène van het beeld": (
            "SELECT i.id FROM images AS i LEFT JOIN scene_versions AS v ON v.id = i.scene_version_id"
            " WHERE (i.scene_id IS NULL) != (i.scene_version_id IS NULL) OR v.scene_id != i.scene_id"
        ),
        "beeld verwijst naar een scène van een ander project": (
            "SELECT i.id FROM images AS i JOIN scenes AS s ON s.id = i.scene_id WHERE s.project_id != i.project_id"
        ),
        "beeld verwijst naar een promptversie van een ander project": (
            "SELECT i.id FROM images AS i JOIN prompt_versions AS v ON v.id = i.prompt_version_id"
            " JOIN prompts AS p ON p.id = v.prompt_id WHERE p.project_id != i.project_id"
        ),
        "beeld gekoppeld aan een onderdeel van een ander project, of koppeling op een gegenereerd beeld": (
            "SELECT i.id FROM image_entities AS l JOIN images AS i ON i.id = l.image_id"
            " JOIN bible_entities AS e ON e.id = l.entity_id"
            " WHERE e.project_id != i.project_id OR i.kind != 'reference'"
        ),
        "promptversie gebaseerd op een versie uit een ander project": (
            "SELECT v.id FROM prompt_versions AS v JOIN prompt_versions AS b ON b.id = v.based_on_version_id"
            " JOIN prompts AS p ON p.id = v.prompt_id JOIN prompts AS bp ON bp.id = b.prompt_id"
            " WHERE p.project_id != bp.project_id"
        ),
        "prompt gekoppeld aan een scène van een ander project": (
            "SELECT p.id FROM prompts AS p JOIN scenes AS s ON s.id = p.scene_id WHERE s.project_id != p.project_id"
        ),
    }
    with backend.db.read() as conn:
        return [label for label, query in checks.items() if conn.execute(query).fetchone() is not None]


def active_copies(backend: Backend, project_id: int, sha256: str, kind: str, scene_id: int | None) -> list[int]:
    """De actieve beelden met exact dit bestand voor hetzelfde doel (soort + scène)."""
    return sorted(
        image.id
        for image in backend.images.list(project_id, kind=kind)
        if image.sha256 == sha256 and image.scene_id == scene_id
    )


@pytest.fixture
def world(backend: Backend, project: Project) -> dict[str, int]:
    """Een klein boek: twee personages, drie scènes en een prompt met één versie."""
    mila = backend.bible.create_entity(project.id, "character", "Mila")
    lamp = backend.bible.create_entity(project.id, "object", "Sterrenlamp")
    first = backend.scenes.create(project.id, "Wakker worden", entity_ids=[mila.id])
    second = backend.scenes.create(project.id, "De tuin", entity_ids=[mila.id, lamp.id])
    third = backend.scenes.create(project.id, "Lege kamer")
    prompt = backend.prompts.create(project.id, "Scène 1", "Een meisje wordt wakker", scene_id=first.id)
    return {
        "mila": mila.id,
        "lamp": lamp.id,
        "first": first.id,
        "second": second.id,
        "third": third.id,
        "prompt": prompt.id,
        "prompt_version": backend.prompts.versions(prompt.id)[0].id,
    }


@pytest.fixture
def foreign(backend: Backend) -> dict[str, int]:
    """Een tweede project met eigen onderdeel, scène, prompt en beeld."""
    other = backend.projects.create("Ander boek", "Fictief tweede testproject")
    entity = backend.bible.create_entity(other.id, "character", "Vreemde")
    scene = backend.scenes.create(other.id, "Vreemde scène", entity_ids=[entity.id])
    prompt = backend.prompts.create(other.id, "Vreemde prompt", "x")
    image = backend.images.import_generated(other.id, png_bytes("purple"), scene_id=scene.id)
    return {
        "project": other.id,
        "entity": entity.id,
        "scene": scene.id,
        "prompt": prompt.id,
        "prompt_version": backend.prompts.versions(prompt.id)[0].id,
        "image": image.id,
    }


# ============================================================================
# Prompts: hooguit één goedgekeurde versie
# ============================================================================


@pytest.mark.xfail(
    strict=True,
    raises=ValidationError,
    reason=(
        "VERWACHTING ACHTERHAALD (514ce39): de wandeling neemt aan dat elke statusovergang mag; de overgangen"
        " liggen nu vast (taxonomy.PROMPT_STATUS_TRANSITIONS: 'vervangen' en 'afgekeurd' zijn eindstatussen,"
        " 'vervangen' kies je niet zelf). Dezelfde invarianten met de vaste overgangen:"
        " test_at_most_one_approved_version_after_any_sequence_of_allowed_and_refused_status_changes"
    ),
)
def test_at_most_one_approved_version_after_any_sequence_of_status_changes(backend: Backend, project: Project) -> None:
    """Een lange, vaste reeks willekeurige statuswijzigingen (ook op gearchiveerde prompts).

    Na elke stap: hooguit één goedgekeurde versie, een kloppende ``approved_version_no``, precies
    één logregel per echte wijziging en geen enkel effect op de andere prompt.
    """
    rng = random.Random(20261214)
    prompts = [backend.prompts.create(project.id, f"Prompt {number}", "basis") for number in (1, 2)]
    version_ids: dict[int, list[int]] = {}
    for prompt in prompts:
        version_ids[prompt.id] = [backend.prompts.versions(prompt.id)[0].id]
        version_ids[prompt.id] += [backend.prompts.add_version(prompt.id, f"variant {n}").id for n in range(3)]

    def statuses(prompt_id: int) -> dict[int, str]:
        return {version.id: version.status for version in backend.prompts.versions(prompt_id)}

    for _ in range(160):
        prompt, other = rng.sample(prompts, 2)
        if rng.random() < 0.15:  # af en toe (de)archiveren: dat mag de statussen niet raken
            backend.prompts.set_archived(prompt.id, rng.random() < 0.5)
        version_id = rng.choice(version_ids[prompt.id])
        new_status = rng.choice(PROMPT_STATUSES)

        before = backend.prompts.get_version(version_id)
        statuses_before = statuses(prompt.id)
        other_before = statuses(other.id)
        approved_before = backend.prompts.get(prompt.id).approved_version_no
        marker = last_event_id(backend)

        result = backend.prompts.set_status(version_id, new_status, actor="Anna")

        assert result.status == new_status
        versions = backend.prompts.versions(prompt.id)
        approved = [version for version in versions if version.status == "approved"]
        assert len(approved) <= 1
        assert backend.prompts.get(prompt.id).approved_version_no == (approved[0].version_no if approved else None)
        assert statuses(other.id) == other_before
        assert broken_rules(backend) == []

        new_events = events_since(backend, project.id, marker)
        if before.status == new_status:
            assert new_events == [], "een lege statuswijziging hoort geen logregel te geven"
            assert statuses(prompt.id) == statuses_before
            continue
        assert [event.action for event in new_events] == ["prompt_version.status_changed"]
        details = new_events[0].details
        assert (new_events[0].subject_id, new_events[0].actor) == (version_id, "Anna")
        assert (details["old"], details["new"], details["version_no"]) == (before.status, new_status, before.version_no)

        # Alleen deze versie verandert, plus (bij goedkeuren) de vorige productieversie.
        expected = dict(statuses_before)
        expected[version_id] = new_status
        if new_status == "approved" and approved_before is not None:
            replaced = next(version for version in versions if version.version_no == approved_before)
            expected[replaced.id] = "superseded"
            assert details["superseded_version_no"] == approved_before
        else:
            assert "superseded_version_no" not in details
        assert statuses(prompt.id) == expected


def prompt_statuses(backend: Backend, prompt_id: int) -> dict[int, str]:
    return {version.id: version.status for version in backend.prompts.versions(prompt_id)}


def status_step(
    backend: Backend,
    project_id: int,
    prompt: Prompt,
    other: Prompt,
    version_id: int,
    new_status: str,
    taken: dict[str, int],
) -> None:
    """Eén statuswijziging uit de wandelingen hieronder, met alle eisen die daarbij horen.

    Mag de overgang volgens de vaste overgangen niet, dan komt er een nette ``ValidationError`` zonder
    enig spoor. Anders: hooguit één goedgekeurde versie, een kloppende ``approved_version_no``, precies
    één logregel per echte wijziging en geen enkel effect op de andere prompt. ``taken`` telt welke
    soort stap het was.
    """
    before = backend.prompts.get_version(version_id)
    statuses_before = prompt_statuses(backend, prompt.id)
    other_before = prompt_statuses(backend, other.id)
    approved_before = backend.prompts.get(prompt.id).approved_version_no
    marker = last_event_id(backend)

    if before.status != new_status and new_status not in backend.prompts.allowed_statuses(version_id):
        with pytest.raises(ValidationError):
            backend.prompts.set_status(version_id, new_status, actor="Anna")
        assert events_since(backend, project_id, marker) == []
        assert (prompt_statuses(backend, prompt.id), prompt_statuses(backend, other.id)) == (
            statuses_before,
            other_before,
        )
        assert backend.prompts.get(prompt.id).approved_version_no == approved_before
        assert broken_rules(backend) == []
        taken["geweigerd"] += 1
        return

    result = backend.prompts.set_status(version_id, new_status, actor="Anna")

    assert result.status == new_status
    versions = backend.prompts.versions(prompt.id)
    approved = [version for version in versions if version.status == "approved"]
    assert len(approved) <= 1
    assert backend.prompts.get(prompt.id).approved_version_no == (approved[0].version_no if approved else None)
    assert prompt_statuses(backend, other.id) == other_before
    assert broken_rules(backend) == []

    new_events = events_since(backend, project_id, marker)
    if before.status == new_status:
        assert new_events == [], "een lege statuswijziging hoort geen logregel te geven"
        assert prompt_statuses(backend, prompt.id) == statuses_before
        taken["leeg"] += 1
        return
    assert [event.action for event in new_events] == ["prompt_version.status_changed"]
    details = new_events[0].details
    assert (new_events[0].subject_id, new_events[0].actor) == (version_id, "Anna")
    assert (details["old"], details["new"], details["version_no"]) == (before.status, new_status, before.version_no)
    taken["gewijzigd"] += 1

    # Alleen deze versie verandert, plus (bij goedkeuren) de vorige productieversie.
    expected = dict(statuses_before)
    expected[version_id] = new_status
    if new_status == "approved" and approved_before is not None:
        replaced = next(version for version in versions if version.version_no == approved_before)
        expected[replaced.id] = "superseded"
        assert details["superseded_version_no"] == approved_before
        taken["vervangen"] += 1
    else:
        assert "superseded_version_no" not in details
    assert prompt_statuses(backend, prompt.id) == expected


# Ronde 1 (514ce39) legde de statusovergangen vast (taxonomy.PROMPT_STATUS_TRANSITIONS). De wandeling
# hierboven neemt aan dat elke overgang mag en is daarom geparkeerd. Deze wandeling zet precies dezelfde
# stappen met dezelfde invarianten, en eist bovendien dat een geweigerde overgang een nette
# ValidationError geeft zonder enig spoor. Let op: met de vaste eindstatussen zijn de acht versies hier
# snel "op". Gemeten: van de 160 stappen worden er 115 geweigerd en zijn er 37 leeg; maar 8 veranderen
# echt iets, en maar 2 keer wordt een goedgekeurde versie vervangen. Dat wisselen toetst daarom vooral
# de wandeling hierna, waarin onderweg nieuwe versies ontstaan.
def test_at_most_one_approved_version_after_any_sequence_of_allowed_and_refused_status_changes(
    backend: Backend, project: Project
) -> None:
    """Dezelfde vaste reeks als hierboven; wat volgens de vaste overgangen niet mag, wordt netjes geweigerd."""
    rng = random.Random(20261214)
    prompts = [backend.prompts.create(project.id, f"Prompt {number}", "basis") for number in (1, 2)]
    version_ids: dict[int, list[int]] = {}
    for prompt in prompts:
        version_ids[prompt.id] = [backend.prompts.versions(prompt.id)[0].id]
        version_ids[prompt.id] += [backend.prompts.add_version(prompt.id, f"variant {n}").id for n in range(3)]

    taken = {"geweigerd": 0, "leeg": 0, "gewijzigd": 0, "vervangen": 0}
    for _ in range(160):
        prompt, other = rng.sample(prompts, 2)
        if rng.random() < 0.15:  # af en toe (de)archiveren: dat mag de statussen niet raken
            backend.prompts.set_archived(prompt.id, rng.random() < 0.5)
        version_id = rng.choice(version_ids[prompt.id])
        new_status = rng.choice(PROMPT_STATUSES)
        status_step(backend, project.id, prompt, other, version_id, new_status, taken)

    assert all(taken.values()), taken  # elke soort stap is in deze reeks echt voorgekomen


#: Ondergrenzen voor de wandeling hieronder. Gemeten met deze vaste reeks: 50 echte wijzigingen, waarvan
#: 23 keer een goedgekeurde versie werd vervangen (en 93 nieuwe versies, 109 geweigerde en 48 lege stappen).
MIN_REAL_CHANGES = 40
MIN_SWAPS = 15


# Dezelfde eisen per stap als hierboven, maar er ontstaan onderweg nieuwe versies (een nieuw experiment
# mag altijd). Zo blijven er echte wijzigingen komen en wisselt de goedgekeurde versie vaak van rol.
def test_at_most_one_approved_version_while_new_versions_keep_arriving(backend: Backend, project: Project) -> None:
    """Een lange, vaste reeks statuswijzigingen tussen steeds nieuwe versies door, ook op gearchiveerde prompts."""
    rng = random.Random(20261219)
    prompts = [backend.prompts.create(project.id, f"Prompt {number}", "basis") for number in (1, 2)]
    version_ids = {prompt.id: [backend.prompts.versions(prompt.id)[0].id] for prompt in prompts}

    taken = {"nieuwe versie": 0, "geweigerd": 0, "leeg": 0, "gewijzigd": 0, "vervangen": 0}
    for step in range(300):
        prompt, other = rng.sample(prompts, 2)
        if rng.random() < 0.1:  # af en toe (de)archiveren: dat mag de statussen niet raken
            backend.prompts.set_archived(prompt.id, rng.random() < 0.5)
        if rng.random() < 0.3:
            # Een nieuw experiment raakt geen enkele bestaande status en niet de goedgekeurde versie.
            statuses_before, other_before = prompt_statuses(backend, prompt.id), prompt_statuses(backend, other.id)
            approved_before = backend.prompts.get(prompt.id).approved_version_no
            marker = last_event_id(backend)
            new = backend.prompts.add_version(prompt.id, f"variant {step}")
            assert [event.action for event in events_since(backend, project.id, marker)] == ["prompt.version_added"]
            assert prompt_statuses(backend, prompt.id) == {**statuses_before, new.id: "experimental"}
            assert prompt_statuses(backend, other.id) == other_before
            assert backend.prompts.get(prompt.id).approved_version_no == approved_before
            version_ids[prompt.id].append(new.id)
            taken["nieuwe versie"] += 1
            continue
        version_id = rng.choice(version_ids[prompt.id])
        new_status = rng.choice(PROMPT_STATUSES)
        status_step(backend, project.id, prompt, other, version_id, new_status, taken)

    # Hier gebeurt het wisselen echt vaak (zie de gemeten aantallen bij MIN_REAL_CHANGES). De ondergrens
    # houdt dat zo, ook als de reeks of de regels later veranderen.
    assert taken["gewijzigd"] >= MIN_REAL_CHANGES and taken["vervangen"] >= MIN_SWAPS, taken


@pytest.mark.xfail(
    strict=True,
    raises=ValidationError,
    reason=(
        "VERWACHTING ACHTERHAALD (514ce39): een vervangen versie opnieuw goedkeuren mag niet meer; 'vervangen' is"
        " een eindstatus (taxonomy.PROMPT_STATUS_TRANSITIONS, melding: maak er een nieuwe versie van). De route"
        " die wel mag: test_a_superseded_version_comes_back_as_a_new_version_that_swaps_the_roles"
    ),
)
def test_reapproving_a_superseded_version_swaps_the_roles(backend: Backend, project: Project) -> None:
    """A goedkeuren, dan B, dan weer A: A is productie, B is vervangen, en het logboek zegt dat ook."""
    prompt = backend.prompts.create(project.id, "Scène 1", "versie A")
    version_a = backend.prompts.versions(prompt.id)[0]
    version_b = backend.prompts.add_version(prompt.id, "versie B")

    backend.prompts.set_status(version_a.id, "approved")
    backend.prompts.set_status(version_b.id, "approved")
    marker = last_event_id(backend)
    again = backend.prompts.set_status(version_a.id, "approved")

    assert again.status == "approved"
    assert backend.prompts.get_version(version_b.id).status == "superseded"
    assert backend.prompts.get(prompt.id).approved_version_no == 1
    (event,) = events_since(backend, project.id, marker)
    assert event.details == {
        "prompt": "Scène 1",
        "version_no": 1,
        "old": "superseded",
        "new": "approved",
        "superseded_version_no": 2,
    }

    # Nogmaals goedkeuren verandert niets: geen logregel, en B wordt niet opnieuw "vervangen".
    marker = last_event_id(backend)
    assert backend.prompts.set_status(version_a.id, "approved").status == "approved"
    assert events_since(backend, project.id, marker) == []
    assert backend.prompts.get_version(version_b.id).status == "superseded"


# Ronde 1 (514ce39): 'vervangen' is een eindstatus. Wie versie A terug wil, maakt er een nieuwe versie van
# (herstellen = een kopie toevoegen als nieuwe versie). Dezelfde eisen aan rollen en logboek als hierboven.
def test_a_superseded_version_comes_back_as_a_new_version_that_swaps_the_roles(
    backend: Backend, project: Project
) -> None:
    """A goedkeuren, dan B. A zelf blijft vervangen; een nieuwe versie met de tekst van A neemt het over."""
    prompt = backend.prompts.create(project.id, "Scène 1", "versie A")
    version_a = backend.prompts.versions(prompt.id)[0]
    version_b = backend.prompts.add_version(prompt.id, "versie B")
    backend.prompts.set_status(version_a.id, "approved")
    backend.prompts.set_status(version_b.id, "approved")

    marker = last_event_id(backend)
    with pytest.raises(ValidationError, match="Maak er een nieuwe versie van"):
        backend.prompts.set_status(version_a.id, "approved")
    assert events_since(backend, project.id, marker) == []
    assert backend.prompts.get_version(version_a.id).status == "superseded"
    assert backend.prompts.get(prompt.id).approved_version_no == 2

    copy_of_a = backend.prompts.add_version(prompt.id, "versie A", based_on_version_id=version_a.id)
    marker = last_event_id(backend)
    again = backend.prompts.set_status(copy_of_a.id, "approved")

    assert (again.status, again.version_no) == ("approved", 3)
    assert backend.prompts.get_version(version_b.id).status == "superseded"
    assert backend.prompts.get(prompt.id).approved_version_no == 3
    (event,) = events_since(backend, project.id, marker)
    assert event.details == {
        "prompt": "Scène 1",
        "version_no": 3,
        "old": "experimental",
        "new": "approved",
        "superseded_version_no": 2,
    }

    # Nogmaals goedkeuren verandert niets: geen logregel, en B wordt niet opnieuw "vervangen".
    marker = last_event_id(backend)
    assert backend.prompts.set_status(copy_of_a.id, "approved").status == "approved"
    assert events_since(backend, project.id, marker) == []
    assert backend.prompts.get_version(version_b.id).status == "superseded"


def test_approval_on_an_archived_prompt_keeps_a_single_production_version(backend: Backend, project: Project) -> None:
    """Archiveren van de prompt mag de regel "hooguit één goedgekeurd" niet omzeilen."""
    prompt = backend.prompts.create(project.id, "Scène 1", "versie een")
    first = backend.prompts.versions(prompt.id)[0]
    backend.prompts.set_status(first.id, "approved")
    backend.prompts.set_archived(prompt.id, True)

    second = backend.prompts.add_version(prompt.id, "versie twee", based_on_version_id=first.id)
    backend.prompts.set_status(second.id, "approved")

    statuses = {version.version_no: version.status for version in backend.prompts.versions(prompt.id)}
    assert statuses == {1: "superseded", 2: "approved"}
    restored = backend.prompts.set_archived(prompt.id, False)
    assert (restored.approved_version_no, restored.version_count, restored.is_archived) == (2, 2, False)


def test_concurrent_approvals_through_separate_backends_leave_one_winner(
    backend: Backend, project: Project, data_dir: Path
) -> None:
    """Acht threads, elk met een eigen ``Backend`` op dezelfde datamap, keuren elk een andere versie goed."""
    prompt = backend.prompts.create(project.id, "Scène 1", "versie 1")
    versions = [backend.prompts.versions(prompt.id)[0]]
    versions += [backend.prompts.add_version(prompt.id, f"versie {number}") for number in range(2, 9)]
    marker = last_event_id(backend)

    barrier = threading.Barrier(len(versions))
    failures: list[BaseException] = []

    def approve(version_id: int) -> None:
        try:
            own_backend = Backend(data_dir)
            barrier.wait(timeout=20)
            own_backend.prompts.set_status(version_id, "approved")
        except BaseException as exc:  # noqa: BLE001 - alles melden aan de hoofdthread
            failures.append(exc)

    threads = [threading.Thread(target=approve, args=(version.id,)) for version in versions]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert failures == []
    statuses = sorted(version.status for version in backend.prompts.versions(prompt.id))
    assert statuses == ["approved"] + ["superseded"] * 7
    events = events_since(backend, project.id, marker)
    assert len(events) == 8  # elke goedkeuring is één keer gelogd
    # Alle goedkeuringen behalve de allereerste vervingen een andere versie, en nooit zichzelf.
    assert sum("superseded_version_no" in event.details for event in events) == 7
    assert all(event.details.get("superseded_version_no") != event.details["version_no"] for event in events)
    assert backend.check_integrity() == []


# ============================================================================
# Prompts: identieke versies en afstamming
# ============================================================================


def test_identical_content_is_recognised_whatever_the_notation(backend: Backend, project: Project) -> None:
    """Volgorde van instellingen, witruimte, regeleinden en getal-of-tekst maken geen nieuwe versie."""
    prompt = backend.prompts.create(
        project.id,
        "Scène 1",
        "regel een\nregel twee",
        negative_text="geen tekst in beeld",
        model="voorbeeldmodel",
        settings={"seed": "42", "steps": 30, "aspect": "3:2"},
    )
    same_in_other_words = [
        {"text": "regel een\r\nregel twee", "settings": {"aspect": "3:2", "steps": "30", "seed": 42}},
        {"text": "  regel een\rregel twee\n\n", "settings": {" seed ": " 42 ", "steps": 30, "aspect": "3:2", "leeg": ""}},
        {"text": "regel een\nregel twee", "settings": {"steps": 30, "seed": 42, "aspect": "3:2", "niets": None}},
    ]
    for variant in same_in_other_words:
        with pytest.raises(ValidationError, match="identiek"):
            backend.prompts.add_version(
                prompt.id,
                variant["text"],
                negative_text=" geen tekst in beeld ",
                model="voorbeeldmodel\n",
                settings=variant["settings"],
                change_note="alleen de notitie is anders",
            )
    assert backend.prompts.get(prompt.id).version_count == 1

    # Echte verschillen worden wél een versie: ander getal, andere negatieve prompt, ander model.
    common = {"negative_text": "geen tekst in beeld", "model": "voorbeeldmodel"}
    settings = {"seed": "42", "steps": 30, "aspect": "3:2"}
    backend.prompts.add_version(prompt.id, "regel een\nregel twee", settings={**settings, "steps": 31}, **common)
    backend.prompts.add_version(prompt.id, "regel een\nregel twee", settings=settings, model="voorbeeldmodel")
    backend.prompts.add_version(prompt.id, "regel een\nregel twee", settings=settings, **{**common, "model": "ander"})
    assert backend.prompts.get(prompt.id).version_count == 4


# Was xfail ("add_version vergelijkt alleen met based_on"). Opgelost in 514ce39: markering weggehaald.
def test_copy_of_latest_version_is_refused_when_based_on_an_older_version(backend: Backend, project: Project) -> None:
    """Voortbouwen op versie 1 maar exact versie 2 intikken: er verandert niets, dus geen versie 3."""
    prompt = backend.prompts.create(project.id, "Scène 1", "eerste poging", settings={"seed": "1"})
    first = backend.prompts.versions(prompt.id)[0]
    backend.prompts.add_version(prompt.id, "tweede poging", settings={"seed": "2"})

    with pytest.raises(ValidationError, match="identiek"):
        backend.prompts.add_version(prompt.id, "tweede poging", settings={"seed": 2}, based_on_version_id=first.id)
    assert backend.prompts.get(prompt.id).version_count == 2


# Was xfail ("based_on van een andere prompt schakelt de controle uit"). Opgelost in 514ce39: markering weggehaald.
def test_copy_of_latest_version_is_refused_when_based_on_another_prompt(backend: Backend, project: Project) -> None:
    """Dezelfde inhoud nogmaals opslaan met een afstamming uit een andere prompt is nog steeds een kopie."""
    source = backend.prompts.create(project.id, "Bron", "gedeelde tekst")
    target = backend.prompts.create(project.id, "Doel", "gedeelde tekst")
    base = backend.prompts.versions(source.id)[0]

    with pytest.raises(ValidationError, match="identiek"):
        backend.prompts.add_version(target.id, "gedeelde tekst", based_on_version_id=base.id)
    assert backend.prompts.get(target.id).version_count == 1


def test_lineage_refuses_foreign_and_missing_versions_without_side_effects(
    backend: Backend, project: Project, foreign: dict[str, int]
) -> None:
    prompt = backend.prompts.create(project.id, "Scène 1", "basis")
    archived = backend.prompts.create(project.id, "Oud idee", "oude tekst")
    archived_version = backend.prompts.versions(archived.id)[0]
    backend.prompts.set_archived(archived.id, True)
    state, events = db_state(backend), event_count(backend)

    with pytest.raises(ValidationError, match="ander project"):
        backend.prompts.add_version(prompt.id, "nieuw", based_on_version_id=foreign["prompt_version"])
    with pytest.raises(KinderboekError, match="bestaat niet"):
        backend.prompts.add_version(prompt.id, "nieuw", based_on_version_id=987654)
    with pytest.raises(KinderboekError, match="bestaat niet"):
        backend.prompts.add_version(987654, "nieuw")
    assert (db_state(backend), event_count(backend)) == (state, events)

    # Voortbouwen op een versie van een gearchiveerde prompt in hetzelfde project mag.
    derived = backend.prompts.add_version(prompt.id, "oude tekst", based_on_version_id=archived_version.id)
    assert (derived.version_no, derived.based_on_version_id, derived.status) == (2, archived_version.id, "experimental")
    assert backend.prompts.get_version(derived.based_on_version_id).prompt_id == archived.id
    assert broken_rules(backend) == []


def test_project_versions_lists_only_own_active_prompts_newest_version_first(
    backend: Backend, project: Project, foreign: dict[str, int]
) -> None:
    zebra = backend.prompts.create(project.id, "zebra", "z1")
    apple = backend.prompts.create(project.id, "Appel", "a1")
    hidden = backend.prompts.create(project.id, "Midden", "m1")
    backend.prompts.add_version(zebra.id, "z2")
    backend.prompts.add_version(apple.id, "a2")
    backend.prompts.add_version(apple.id, "a3")
    backend.prompts.set_archived(hidden.id, True)

    listed = [(version.prompt_id, version.version_no) for version in backend.prompts.project_versions(project.id)]
    assert listed == [(apple.id, 3), (apple.id, 2), (apple.id, 1), (zebra.id, 2), (zebra.id, 1)]
    with_archived = backend.prompts.project_versions(project.id, include_archived=True)
    assert [version.prompt_id for version in with_archived].count(hidden.id) == 1
    assert foreign["prompt"] not in {version.prompt_id for version in with_archived}
    assert [prompt.id for prompt in backend.prompts.list(project.id)] == [apple.id, zebra.id]
    assert [prompt.id for prompt in backend.prompts.list(project.id, include_archived=True)][-1] == hidden.id


# ============================================================================
# Prompts en beelden: nooit een rauwe SQLite-fout
# ============================================================================

#: Tekst die volgens Python niet leeg is, maar volgens SQLite (length() stopt bij NUL) wel.
NUL_CALLS = {
    "create_text": lambda backend, project, prompt: backend.prompts.create(project.id, "Naam", "\x00tekst"),
    "create_name": lambda backend, project, prompt: backend.prompts.create(project.id, "\x00Naam", "tekst"),
    "add_version_text": lambda backend, project, prompt: backend.prompts.add_version(prompt.id, "\x00andere tekst"),
    "update_details_name": lambda backend, project, prompt: backend.prompts.update_details(
        prompt.id, name="\x00Naam", purpose="illustration", scene_id=None
    ),
}


@pytest.mark.xfail(
    strict=True,
    raises=sqlite3.IntegrityError,
    reason="BUG: naam/tekst die met een NUL-teken begint geeft een rauwe sqlite3.IntegrityError (CHECK length(trim()))",
)
@pytest.mark.parametrize("call", sorted(NUL_CALLS))
def test_text_starting_with_nul_character_never_leaks_a_raw_sqlite_error(
    backend: Backend, project: Project, call: str
) -> None:
    """Een geplakte tekst met een NUL-teken vooraan: netjes weigeren of opslaan, maar geen databasefout."""
    prompt = backend.prompts.create(project.id, "Bestaand", "tekst")
    try:
        NUL_CALLS[call](backend, project, prompt)
    except KinderboekError:
        pass  # een nette weigering is prima


TRUTHY_ARCHIVE_CALLS = {
    "prompt": lambda backend, ids: backend.prompts.set_archived(ids["prompt"], 2),
    "image": lambda backend, ids: backend.images.set_archived(ids["image"], 2),
}


# Was geparkeerd als BUG (set_archived vergeleek met bool(archived) maar schreef int(archived): een rauwe
# sqlite3.IntegrityError bij 2, en bij "0" of 0.5 een onware logregel "gearchiveerd"). Opgelost met
# _shared.archive_choice: elke set_archived weigert nu alles wat geen echte bool is (bevinding STR-V1).
# Regressietest voor alle vijf services: tests/test_integrity_extra.py.
@pytest.mark.parametrize("subject", sorted(TRUTHY_ARCHIVE_CALLS))
def test_set_archived_with_a_truthy_non_bool_never_leaks_a_raw_sqlite_error(
    backend: Backend, project: Project, subject: str
) -> None:
    """De code behandelt ``archived`` als waar/onwaar; een "ware" waarde als 2 mag dan geen CHECK-fout geven."""
    ids = {
        "prompt": backend.prompts.create(project.id, "Scène 1", "tekst").id,
        "image": backend.images.import_generated(project.id, png_bytes("red")).id,
    }
    try:
        result = TRUTHY_ARCHIVE_CALLS[subject](backend, ids)
    except KinderboekError:
        return  # een nette weigering is ook goed
    assert result.is_archived is True


def test_unknown_ids_and_values_give_kinderboek_errors_everywhere(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    """Elke methode met een niet-bestaand id of een onbekende waarde: altijd een eigen foutsoort, en geen spoor."""
    reference = backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[world["mila"]])
    generated = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=world["first"])
    story = backend.bible.save_singleton(project.id, "story", {})
    missing = 987654
    provenance = {"scene_id": None, "prompt_version_id": None, "generator": "", "generation_settings": None}
    state, events = db_state(backend), event_count(backend)

    calls = [
        lambda: backend.prompts.create(missing, "Naam", "tekst"),
        lambda: backend.prompts.create(project.id, "Naam", "tekst", scene_id=missing),
        lambda: backend.prompts.create(project.id, "Naam", "tekst", settings=["seed", 1]),
        lambda: backend.prompts.create(project.id, "x" * 201, "tekst"),
        lambda: backend.prompts.get(missing),
        lambda: backend.prompts.versions(missing),
        lambda: backend.prompts.get_version(missing),
        lambda: backend.prompts.set_status(missing, "approved"),
        lambda: backend.prompts.set_status(world["prompt_version"], "selected"),
        lambda: backend.prompts.set_status(world["prompt_version"], ""),
        lambda: backend.prompts.set_archived(missing, True),
        lambda: backend.prompts.update_details(missing, name="Naam", purpose="style", scene_id=None),
        lambda: backend.prompts.update_details(world["prompt"], name="Naam", purpose="style", scene_id=missing),
        lambda: backend.prompts.update_details(world["prompt"], name=" \n ", purpose="style", scene_id=None),
        lambda: backend.images.import_generated(missing, png_bytes("green")),
        lambda: backend.images.import_generated(project.id, png_bytes("green"), scene_id=missing),
        lambda: backend.images.import_generated(project.id, png_bytes("green"), prompt_version_id=missing),
        lambda: backend.images.import_generated(project.id, png_bytes("green"), status="approved"),
        lambda: backend.images.import_generated(project.id, png_bytes("green"), status="selected"),  # zonder scène
        lambda: backend.images.import_generated(project.id, png_bytes("green"), generation_settings="seed=1"),
        lambda: backend.images.import_reference(missing, png_bytes("green")),
        lambda: backend.images.import_reference(project.id, png_bytes("green"), entity_ids=[missing]),
        lambda: backend.images.import_reference(project.id, png_bytes("green"), entity_ids=[story.id]),
        lambda: backend.images.import_reference(project.id, png_bytes("green"), prompt_version_id=missing),
        lambda: backend.images.add_reference_from(missing, [world["mila"]]),
        lambda: backend.images.add_reference_from(generated.id, [missing]),
        lambda: backend.images.get(missing),
        lambda: backend.images.update_details(missing, title="x", notes=""),
        lambda: backend.images.set_entities(missing, [world["mila"]]),
        lambda: backend.images.set_entities(reference.id, [world["mila"], missing]),
        lambda: backend.images.set_entities(reference.id, [story.id]),
        lambda: backend.images.set_entities(generated.id, [world["mila"]]),
        lambda: backend.images.update_provenance(missing, **provenance),
        lambda: backend.images.update_provenance(generated.id, **{**provenance, "scene_id": missing}),
        lambda: backend.images.update_provenance(generated.id, **{**provenance, "prompt_version_id": missing}),
        lambda: backend.images.update_provenance(generated.id, **{**provenance, "generation_settings": [1]}),
        lambda: backend.images.set_status(missing, "selected"),
        lambda: backend.images.set_status(generated.id, "approved"),
        lambda: backend.images.set_archived(missing, True),
        lambda: backend.images.list(project.id, kind="photo"),
        lambda: backend.images.list(project.id, status="approved"),
    ]
    for number, call in enumerate(calls):
        with pytest.raises(KinderboekError):
            call()
            pytest.fail(f"aanroep {number} werd niet geweigerd")
        assert (db_state(backend), event_count(backend)) == (state, events), f"aanroep {number} liet een spoor na"


# ============================================================================
# Beelden: hooguit één gekozen beeld per scène
# ============================================================================


def test_image_rules_hold_after_any_sequence_of_operations(
    backend: Backend, project: Project, world: dict[str, int], foreign: dict[str, int]
) -> None:
    """Een vaste reeks van 220 willekeurige bewerkingen op beelden, ook met id's van een ander project.

    Na elke stap gelden alle harde regels. Een geweigerde bewerking verandert niets en schrijft
    niets in het logboek; een wijziging zonder logregel bestaat niet; en er komt nooit een
    andere fout naar buiten dan een ``KinderboekError``.
    """
    rng = random.Random(4711)
    colors = ["red", "blue", "green", "black", "white"]
    projects = [project.id, project.id, project.id, foreign["project"]]
    scenes = [world["first"], world["second"], world["third"], foreign["scene"], None]
    entities = [world["mila"], world["lamp"], foreign["entity"]]
    prompt_versions = [world["prompt_version"], foreign["prompt_version"], None]
    image_ids = [foreign["image"]]

    def step() -> None:
        operation = rng.choice(
            ["import", "import", "reference", "derive", "link", "provenance", "provenance", "status", "status", "archive"]
        )
        target = rng.choice(image_ids)
        if operation == "import":
            created = backend.images.import_generated(
                rng.choice(projects),
                png_bytes(rng.choice(colors)),
                scene_id=rng.choice(scenes),
                prompt_version_id=rng.choice(prompt_versions),
                status=rng.choice(IMAGE_STATUSES),
            )
            image_ids.append(created.id)
        elif operation == "reference":
            created = backend.images.import_reference(
                project.id, png_bytes(rng.choice(colors)), entity_ids=rng.sample(entities, rng.randint(0, 2))
            )
            image_ids.append(created.id)
        elif operation == "derive":
            image_ids.append(backend.images.add_reference_from(target, rng.sample(entities, rng.randint(0, 2))).id)
        elif operation == "link":
            backend.images.set_entities(target, rng.sample(entities, rng.randint(0, 2)))
        elif operation == "provenance":
            backend.images.update_provenance(
                target,
                scene_id=rng.choice(scenes),
                prompt_version_id=rng.choice(prompt_versions),
                generator=rng.choice(["", "Programma X"]),
                generation_settings=rng.choice([None, {"seed": 1}]),
            )
        elif operation == "status":
            backend.images.set_status(target, rng.choice(IMAGE_STATUSES))
        else:
            backend.images.set_archived(target, rng.random() < 0.5)

    accepted = refused = 0
    for _ in range(220):
        state, events = db_state(backend), event_count(backend)
        try:
            step()
        except KinderboekError:
            refused += 1
            assert (db_state(backend), event_count(backend)) == (state, events)
        else:
            accepted += 1
            if db_state(backend) != state:
                assert event_count(backend) > events, "een wijziging zonder logregel"
            else:
                assert event_count(backend) == events, "een logregel zonder wijziging"
        assert broken_rules(backend) == []

    assert accepted > 60 and refused > 30  # de reeks raakt echt beide soorten paden
    selected = backend.images.list(project.id, status="selected")
    assert len({image.scene_id for image in selected}) == len(selected)
    assert backend.check_integrity() == []


def test_moving_a_selected_image_into_a_scene_that_already_has_one(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    """Twee gekozen beelden, één verhuist naar de scène van de ander: het blijft bij één keuze per scène."""
    stays = backend.images.import_generated(project.id, png_bytes("red"), scene_id=world["second"], status="selected")
    moves = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=world["first"], status="selected")
    marker = last_event_id(backend)

    moved = backend.images.update_provenance(
        moves.id, scene_id=world["second"], prompt_version_id=None, generator="", generation_settings=None
    )

    assert (moved.scene_id, moved.status) == (world["second"], "candidate")
    assert backend.images.get(stays.id).status == "selected"  # de bestaande keuze blijft staan
    assert backend.images.list(project.id, scene_id=world["first"]) == []
    (event,) = events_since(backend, project.id, marker)
    assert event.details["status"] == {"old": "selected", "new": "candidate"}
    assert event.details["scene_id"] == {"old": world["first"], "new": world["second"]}

    # Daarna alsnog kiezen ruilt de rollen netjes om, en terugverhuizen maakt de eerste scène niet "gekozen".
    backend.images.set_status(moves.id, "selected")
    assert backend.images.get(stays.id).status == "candidate"
    back = backend.images.update_provenance(
        moves.id, scene_id=world["first"], prompt_version_id=None, generator="", generation_settings=None
    )
    assert back.status == "candidate"
    assert backend.images.list(project.id, status="selected") == []
    assert broken_rules(backend) == []


def test_unarchiving_a_formerly_selected_image_does_not_steal_the_slot(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    old = backend.images.import_generated(project.id, png_bytes("red"), scene_id=world["first"], status="selected")
    backend.images.set_archived(old.id, True)
    new = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=world["first"], status="selected")

    restored = backend.images.set_archived(old.id, False)

    assert (restored.is_archived, restored.status) == (False, "candidate")
    assert backend.images.get(new.id).status == "selected"
    # Opnieuw kiezen kan weer, en vervangt dan de nieuwe keuze.
    backend.images.set_status(old.id, "selected")
    assert [image.id for image in backend.images.list(project.id, status="selected")] == [old.id]
    assert backend.images.get(new.id).status == "candidate"
    assert broken_rules(backend) == []


@pytest.mark.xfail(
    strict=True,
    raises=ValidationError,
    reason=(
        "VERWACHTING ACHTERHAALD (514ce39): een afgekeurd beeld wordt pas weer kandidaat na een nieuwe, positieve"
        " beoordeling (taxonomy.IMAGE_STATUSES_NEEDING_NEW_REVIEW); de test zet het zonder beoordeling terug."
        " Dezelfde beweringen met die beoordeling: test_status_rules_for_archived_images_with_a_new_review"
    ),
)
def test_status_rules_for_archived_images(backend: Backend, project: Project, world: dict[str, int]) -> None:
    """Een gearchiveerd beeld kan worden afgekeurd, maar nooit gekozen; een mislukte keuze laat de scène met rust."""
    chosen = backend.images.import_generated(project.id, png_bytes("red"), scene_id=world["first"], status="selected")
    shelved = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=world["first"])
    backend.images.set_archived(shelved.id, True)
    state, events = db_state(backend), event_count(backend)

    with pytest.raises(ValidationError, match="gearchiveerd"):
        backend.images.set_status(shelved.id, "selected")
    assert (db_state(backend), event_count(backend)) == (state, events)
    assert backend.images.get(chosen.id).status == "selected"  # niet alvast "onttroond"

    assert backend.images.set_status(shelved.id, "rejected").status == "rejected"
    assert backend.images.set_status(shelved.id, "candidate").status == "candidate"
    assert backend.images.set_status(shelved.id, "candidate").status == "candidate"  # leeg: geen logregel
    assert event_count(backend) == events + 2
    assert backend.images.get(shelved.id).is_archived


# Ronde 1 (514ce39): een afgekeurd beeld gaat pas terug naar kandidaat (of gekozen) na een nieuwe, positieve
# beoordeling van ná de afkeuring. De test hierboven zet het gearchiveerde beeld zonder beoordeling terug en
# is daarom geparkeerd; hier dezelfde beweringen met die beoordeling ertussen.
def test_status_rules_for_archived_images_with_a_new_review(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    """Een gearchiveerd beeld kan worden afgekeurd, maar nooit gekozen; een mislukte keuze laat de scène met rust."""
    chosen = backend.images.import_generated(project.id, png_bytes("red"), scene_id=world["first"], status="selected")
    shelved = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=world["first"])
    backend.images.set_archived(shelved.id, True)
    state, events = db_state(backend), event_count(backend)

    with pytest.raises(ValidationError, match="gearchiveerd"):
        backend.images.set_status(shelved.id, "selected")
    assert (db_state(backend), event_count(backend)) == (state, events)
    assert backend.images.get(chosen.id).status == "selected"  # niet alvast "onttroond"

    assert backend.images.set_status(shelved.id, "rejected").status == "rejected"
    with pytest.raises(ValidationError, match="nieuwe beoordeling"):
        backend.images.set_status(shelved.id, "candidate")  # zonder nieuwe beoordeling nog niet
    backend.reviews.add_review(shelved.id, "approved", notes="Bij nader inzien goed.")
    assert backend.images.set_status(shelved.id, "candidate").status == "candidate"
    assert backend.images.set_status(shelved.id, "candidate").status == "candidate"  # leeg: geen logregel
    assert event_count(backend) == events + 3  # afgekeurd, beoordeling, weer kandidaat
    with pytest.raises(ValidationError, match="gearchiveerd"):
        backend.images.set_status(shelved.id, "selected")  # ook na de goedkeuring: gearchiveerd wordt nooit gekozen
    assert backend.images.get(shelved.id).is_archived
    assert backend.images.get(chosen.id).status == "selected"


def test_failed_import_as_selected_does_not_dethrone_the_current_choice(
    backend: Backend, project: Project, world: dict[str, int], foreign: dict[str, int]
) -> None:
    """Een geweigerde import met ``status="selected"`` mag het huidige gekozen beeld niet terugzetten."""
    data = png_bytes("red")
    chosen = backend.images.import_generated(project.id, data, "keuze.png", scene_id=world["first"], status="selected")
    state, events = db_state(backend), event_count(backend)

    with pytest.raises(ValidationError, match=f"#{chosen.id}"):  # zelfde bestand, andere naam
        backend.images.import_generated(project.id, data, "kopie.png", scene_id=world["first"], status="selected")
    with pytest.raises(ValidationError, match="ander project"):
        backend.images.import_generated(
            project.id,
            png_bytes("blue"),
            scene_id=world["first"],
            prompt_version_id=foreign["prompt_version"],
            status="selected",
        )
    assert (db_state(backend), event_count(backend)) == (state, events)
    assert backend.images.get(chosen.id).status == "selected"


def test_concurrent_selection_and_duplicate_import_through_separate_backends(
    backend: Backend, project: Project, world: dict[str, int], data_dir: Path
) -> None:
    """Zes threads kiezen elk een ander beeld van dezelfde scène en importeren tegelijk hetzelfde bestand."""
    candidates = [
        backend.images.import_generated(project.id, png_bytes((40 * number, 0, 0)), scene_id=world["first"])
        for number in range(6)
    ]
    same_file = png_bytes("white")
    barrier = threading.Barrier(len(candidates))
    failures: list[BaseException] = []
    imported: list[int] = []
    refused: list[str] = []

    def work(image_id: int) -> None:
        try:
            own_backend = Backend(data_dir)
            barrier.wait(timeout=20)
            own_backend.images.set_status(image_id, "selected")
            try:
                imported.append(own_backend.images.import_generated(project.id, same_file, scene_id=world["first"]).id)
            except ValidationError as exc:
                refused.append(str(exc))
        except BaseException as exc:  # noqa: BLE001 - alles melden aan de hoofdthread
            failures.append(exc)

    threads = [threading.Thread(target=work, args=(image.id,)) for image in candidates]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert failures == []
    assert len(backend.images.list(project.id, scene_id=world["first"], status="selected")) == 1
    assert (len(imported), len(refused)) == (1, 5)
    assert all(f"#{imported[0]}" in message for message in refused)
    assert broken_rules(backend) == []
    assert backend.check_integrity() == []


# ============================================================================
# Beelden: dubbele bestanden
# ============================================================================


def test_duplicate_detection_matrix(backend: Backend, project: Project, world: dict[str, int]) -> None:
    """Zelfde bestand voor hetzelfde doel wordt geweigerd; voor een ander doel of na archiveren mag het."""
    data = png_bytes("red")
    loose = backend.images.import_generated(project.id, data, "los.png")
    in_scene = backend.images.import_generated(project.id, data, "scene.png", scene_id=world["first"])

    # Een andere bestandsnaam, titel of status maakt het geen ander bestand.
    with pytest.raises(ValidationError, match=f"#{loose.id}"):
        backend.images.import_generated(project.id, data, "andere-naam.png", title="Anders", status="rejected")
    with pytest.raises(ValidationError, match=f"#{in_scene.id}"):
        backend.images.import_generated(project.id, data, "C:\\elders\\x.png", scene_id=world["first"])

    # Een andere scène, of als referentie: dat is een ander doel.
    backend.images.import_generated(project.id, data, scene_id=world["second"])
    reference = backend.images.import_reference(project.id, data, entity_ids=[world["mila"]])
    with pytest.raises(ValidationError, match=f"#{reference.id}"):
        backend.images.import_reference(project.id, data, "kopie.png", entity_ids=[world["lamp"]])

    # Een bestaand beeld óók als referentie gebruiken telt als hetzelfde referentiebestand.
    with pytest.raises(ValidationError, match=f"#{reference.id}"):
        backend.images.add_reference_from(in_scene.id, [world["lamp"]])
    with pytest.raises(ValidationError, match=f"#{reference.id}"):
        backend.images.add_reference_from(reference.id, [world["lamp"]])  # een referentie van een referentie

    # Dezelfde pixels in een ander bestandsformaat zijn een ander bestand.
    other_format = backend.images.import_generated(project.id, jpeg_bytes("red", (64, 48)), scene_id=world["first"])
    assert (other_format.file_ext, other_format.sha256 != in_scene.sha256) == ("jpg", True)

    # Na archiveren van de referentie mag het opnieuw, ook vanuit een gearchiveerd bronbeeld.
    backend.images.set_archived(reference.id, True)
    backend.images.set_archived(in_scene.id, True)
    derived = backend.images.add_reference_from(in_scene.id, [world["lamp"]], title="Lamp")
    assert (derived.kind, derived.status, derived.scene_id, derived.is_archived) == ("reference", None, None, False)
    assert (derived.sha256, derived.entity_ids, derived.title) == (in_scene.sha256, (world["lamp"],), "Lamp")
    assert len(list(backend.files.files_dir.rglob("*.png"))) == 1  # nog steeds één bestand op schijf
    assert broken_rules(backend) == []


@pytest.mark.xfail(
    strict=True,
    reason="BUG: set_archived(False) controleert niet op dubbelen: twee actieve beelden met hetzelfde bestand per scène",
)
def test_unarchiving_does_not_create_two_active_copies_of_the_same_file(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    """Archiveren, hetzelfde bestand opnieuw importeren, en dan het oude beeld terughalen."""
    data = png_bytes("green")
    first = backend.images.import_generated(project.id, data, scene_id=world["first"])
    backend.images.set_archived(first.id, True)
    second = backend.images.import_generated(project.id, data, scene_id=world["first"])

    try:
        backend.images.set_archived(first.id, False)
    except ValidationError:
        pass  # weigeren is de verwachte, nette uitkomst

    assert active_copies(backend, project.id, first.sha256, "generated", world["first"]) == [second.id]


@pytest.mark.xfail(
    strict=True,
    reason="BUG: update_provenance verhuist een beeld naar een scène waar exact hetzelfde bestand al actief staat",
)
def test_moving_an_image_does_not_create_two_active_copies_of_the_same_file(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    """Hetzelfde bestand staat (terecht) bij twee scènes; het ene beeld verhuist naar de scène van het andere."""
    data = png_bytes("green")
    resident = backend.images.import_generated(project.id, data, scene_id=world["first"])
    visitor = backend.images.import_generated(project.id, data, scene_id=world["second"])

    try:
        backend.images.update_provenance(
            visitor.id, scene_id=world["first"], prompt_version_id=None, generator="", generation_settings=None
        )
    except ValidationError:
        pass  # weigeren is de verwachte, nette uitkomst

    assert active_copies(backend, project.id, resident.sha256, "generated", world["first"]) == [resident.id]


# ============================================================================
# Beelden: herkomst en logboek
# ============================================================================


def test_scene_version_provenance_is_fixed_at_import_and_refreshed_on_a_move(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    def scene_versions(scene_id: int) -> dict[int, int]:
        return {version.version_no: version.id for version in backend.scenes.history(scene_id)}

    archived_prompt = backend.prompts.create(project.id, "Oud idee", "oude tekst")
    archived_version = backend.prompts.versions(archived_prompt.id)[0]
    backend.prompts.set_archived(archived_prompt.id, True)

    image = backend.images.import_generated(
        project.id, png_bytes("red"), scene_id=world["first"], prompt_version_id=archived_version.id
    )
    assert image.scene_version_id == scene_versions(world["first"])[1]
    assert image.prompt_version_id == archived_version.id  # een versie van een gearchiveerde prompt blijft herkomst

    backend.scenes.update(world["first"], "Wakker worden", "nieuwe tekst", "", [world["mila"]])
    backend.scenes.update(world["first"], "Wakker worden", "nog nieuwere tekst", "", [world["mila"]])

    # Alleen de generator corrigeren raakt de vastgelegde scèneversie niet.
    corrected = backend.images.update_provenance(
        image.id,
        scene_id=world["first"],
        prompt_version_id=archived_version.id,
        generator="Programma X",
        generation_settings={"seed": 7},
    )
    assert corrected.scene_version_id == scene_versions(world["first"])[1]

    # Een later geïmporteerd beeld krijgt wél de nieuwste versie.
    later = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=world["first"])
    assert later.scene_version_id == scene_versions(world["first"])[3]

    # Verhuizen: de versie die op dat moment geldt in de nieuwe scène; losmaken: geen van beide.
    provenance = {"prompt_version_id": archived_version.id, "generator": "Programma X", "generation_settings": {"seed": 7}}
    moved = backend.images.update_provenance(image.id, scene_id=world["second"], **provenance)
    assert moved.scene_version_id == scene_versions(world["second"])[1]
    loose = backend.images.update_provenance(image.id, scene_id=None, **provenance)
    assert (loose.scene_id, loose.scene_version_id) == (None, None)
    back = backend.images.update_provenance(image.id, scene_id=world["first"], **provenance)
    assert back.scene_version_id == scene_versions(world["first"])[3]
    assert (back.prompt_version_id, back.generator, back.generation_settings) == (
        archived_version.id,
        "Programma X",
        {"seed": "7"},
    )
    assert broken_rules(backend) == []


def test_update_provenance_with_the_same_values_is_a_silent_no_op(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    """Dezelfde waarden in een andere schrijfwijze: geen logregel, geen nieuwe scèneversie, status blijft."""
    image = backend.images.import_generated(
        project.id,
        png_bytes("red"),
        scene_id=world["first"],
        prompt_version_id=world["prompt_version"],
        generator="Programma X",
        generation_settings={"seed": 7, "aspect": "3:2"},
        status="selected",
    )
    backend.scenes.update(world["first"], "Wakker worden", "nieuwe tekst", "", [world["mila"]])
    state, events = db_state(backend), event_count(backend)

    same = backend.images.update_provenance(
        image.id,
        scene_id=world["first"],
        prompt_version_id=world["prompt_version"],
        generator="  Programma X\n",
        generation_settings={"aspect": " 3:2 ", "seed": "7", "leeg": ""},
        actor="Anna",
    )

    assert same == image
    assert (db_state(backend), event_count(backend)) == (state, events)

    # Eén echt verschil geeft precies één logregel met alleen dat verschil; de keuze blijft staan.
    marker = last_event_id(backend)
    changed = backend.images.update_provenance(
        image.id,
        scene_id=world["first"],
        prompt_version_id=world["prompt_version"],
        generator="Programma X",
        generation_settings={"aspect": "3:2", "seed": 8},
        actor="Anna",
    )
    assert (changed.status, changed.scene_version_id) == ("selected", image.scene_version_id)
    (event,) = events_since(backend, project.id, marker)
    assert (event.action, event.subject_id, event.actor) == ("image.updated", image.id, "Anna")
    assert event.details == {
        "generation_settings": {"old": {"aspect": "3:2", "seed": "7"}, "new": {"aspect": "3:2", "seed": "8"}}
    }


# Was xfail ("update_provenance overschrijft scene_version_id zonder te loggen"). Opgelost in de
# stresstestanalyse van ronde 2 (core/images.py); regressietest in tests/test_integrity_extra.py.
def test_moving_an_image_logs_the_old_and_new_scene_version(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    """De docstring belooft: "De oude en nieuwe waarden komen in het logboek" - ook de scèneversie is herkomst."""
    backend.scenes.update(world["first"], "Wakker worden", "tweede versie", "", [world["mila"]])
    image = backend.images.import_generated(project.id, png_bytes("red"), scene_id=world["first"])
    backend.scenes.update(world["first"], "Wakker worden", "derde versie", "", [world["mila"]])
    marker = last_event_id(backend)

    moved = backend.images.update_provenance(
        image.id, scene_id=world["second"], prompt_version_id=None, generator="", generation_settings=None
    )

    (event,) = events_since(backend, project.id, marker)
    assert event.details["scene_id"] == {"old": world["first"], "new": world["second"]}
    # Zonder deze regel is nergens meer terug te vinden voor welke versie van de scène het beeld gemaakt was.
    assert event.details.get("scene_version_id") == {"old": image.scene_version_id, "new": moved.scene_version_id}


# Was xfail ("archiveren zet een gekozen beeld stil terug naar kandidaat"). Opgelost in de
# stresstestanalyse van ronde 2 (core/images.py); regressietest in tests/test_integrity_extra.py.
def test_archiving_a_selected_image_logs_the_status_change(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    """Het logboek is de enige geschiedenis van statuswijzigingen, dus ook deze hoort erin."""
    image = backend.images.import_generated(project.id, png_bytes("red"), scene_id=world["first"], status="selected")
    marker = last_event_id(backend)

    archived = backend.images.set_archived(image.id, True, actor="Anna")

    assert (archived.is_archived, archived.status) == (True, "candidate")
    events = events_since(backend, project.id, marker)
    assert events and all(event.subject_id == image.id for event in events)
    logged = json.dumps([event.details for event in events])
    assert "selected" in logged and "candidate" in logged


def test_reference_images_never_get_a_status_or_a_scene(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    generated = backend.images.import_generated(
        project.id,
        png_bytes("red"),
        scene_id=world["first"],
        prompt_version_id=world["prompt_version"],
        generator="Programma X",
        generation_settings={"seed": 7},
        status="selected",
        title="Mila wordt wakker",
        notes="alleen voor het bronbeeld",
    )
    derived = backend.images.add_reference_from(generated.id, [world["mila"], world["mila"]], actor="Anna")
    derive_event = backend.projects.events(project.id, limit=1)[0]
    imported = backend.images.import_reference(project.id, png_bytes("blue"), entity_ids=[world["lamp"]])

    # Herkomst gaat mee, status en scène niet; het bronbeeld blijft gekozen.
    assert (derived.kind, derived.status, derived.scene_id, derived.scene_version_id) == ("reference", None, None, None)
    assert (derived.prompt_version_id, derived.generator, derived.generation_settings) == (
        world["prompt_version"],
        "Programma X",
        {"seed": "7"},
    )
    assert (derived.title, derived.entity_ids, derived.created_by) == ("Mila wordt wakker", (world["mila"],), "Anna")
    assert backend.images.get(generated.id).status == "selected"
    assert (derive_event.action, derive_event.subject_id) == ("image.imported", derived.id)
    assert derive_event.details["derived_from_image_id"] == generated.id  # de enige plek waar de bron vastligt

    for reference in (derived, imported):
        for status in IMAGE_STATUSES:
            with pytest.raises(ValidationError, match="gegenereerde"):
                backend.images.set_status(reference.id, status)
        with pytest.raises(ValidationError, match="scène"):
            backend.images.update_provenance(
                reference.id, scene_id=world["first"], prompt_version_id=None, generator="", generation_settings=None
            )
        assert backend.images.get(reference.id) == reference  # de mislukte pogingen hebben niets veranderd

    # De overige herkomst van een referentie corrigeren kan wel, en geeft nog steeds geen status.
    corrected = backend.images.update_provenance(
        imported.id,
        scene_id=None,
        prompt_version_id=world["prompt_version"],
        generator="Programma Y",
        generation_settings={"seed": 3},
    )
    assert (corrected.status, corrected.scene_id, corrected.prompt_version_id, corrected.generator) == (
        None,
        None,
        world["prompt_version"],
        "Programma Y",
    )
    # Archiveren en terughalen van een referentie raakt status en koppelingen niet.
    backend.images.set_archived(imported.id, True)
    restored = backend.images.set_archived(imported.id, False)
    assert (restored.status, restored.entity_ids) == (None, (world["lamp"],))
    assert broken_rules(backend) == []


ARCHIVED_LINK_CALLS = {
    "import_reference": lambda backend, project, ids: backend.images.import_reference(
        project.id, png_bytes("green"), entity_ids=[ids["archived_entity"]]
    ),
    "add_reference_from": lambda backend, project, ids: backend.images.add_reference_from(
        ids["generated"], [ids["archived_entity"]]
    ),
    "set_entities": lambda backend, project, ids: backend.images.set_entities(
        ids["reference"], [ids["active_entity"], ids["archived_entity"]]
    ),
}


@pytest.mark.xfail(
    strict=True,
    reason="BUG: _check_entities controleert is_archived niet; een referentie kan nieuw aan een gearchiveerd onderdeel",
)
@pytest.mark.parametrize("call", sorted(ARCHIVED_LINK_CALLS))
def test_new_reference_link_to_an_archived_entity_is_refused(
    backend: Backend, project: Project, world: dict[str, int], call: str
) -> None:
    """``set_entities`` controleert bewust alleen *nieuwe* koppelingen, zodat een bestaande koppeling naar een
    inmiddels gearchiveerd onderdeel mag blijven. Dat heeft alleen zin als een nieuwe koppeling geweigerd wordt.
    """
    ids = {
        "active_entity": world["mila"],
        "archived_entity": world["lamp"],
        "reference": backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[world["mila"]]).id,
        "generated": backend.images.import_generated(project.id, png_bytes("blue"), scene_id=world["first"]).id,
    }
    backend.bible.set_archived(world["lamp"], True)
    state, events = db_state(backend), event_count(backend)

    with pytest.raises(ValidationError):
        ARCHIVED_LINK_CALLS[call](backend, project, ids)
    assert (db_state(backend), event_count(backend)) == (state, events)


def test_existing_link_to_a_later_archived_entity_survives_relinking(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    """De andere helft van dezelfde afspraak: een bestaande koppeling blijft staan, ook als het onderdeel weg is."""
    reference = backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[world["lamp"]])
    backend.bible.set_archived(world["lamp"], True)

    relinked = backend.images.set_entities(reference.id, [world["lamp"], world["mila"]])

    assert relinked.entity_ids == tuple(sorted([world["lamp"], world["mila"]]))
    assert [image.id for image in backend.images.for_entity(world["lamp"])] == [reference.id]
    # Dezelfde verzameling opnieuw opgeven (andere volgorde, dubbel genoemd) wijzigt niets: geen logregel.
    events = event_count(backend)
    backend.images.set_entities(reference.id, [world["mila"], world["lamp"], world["mila"]])
    assert event_count(backend) == events
    assert backend.images.set_entities(reference.id, []).entity_ids == ()
    assert backend.images.for_entity(world["lamp"]) == []


# ============================================================================
# Beelden: niets lekt tussen projecten
# ============================================================================


def test_ids_of_another_project_are_refused_by_every_method_without_side_effects(
    backend: Backend, project: Project, world: dict[str, int], foreign: dict[str, int]
) -> None:
    reference = backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[world["mila"]])
    generated = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=world["first"], status="selected")
    provenance = {"scene_id": world["first"], "prompt_version_id": None, "generator": "", "generation_settings": None}
    state, events = db_state(backend), event_count(backend)

    calls = [
        lambda: backend.prompts.create(project.id, "Fout", "tekst", scene_id=foreign["scene"]),
        lambda: backend.prompts.update_details(world["prompt"], name="Fout", purpose="style", scene_id=foreign["scene"]),
        lambda: backend.prompts.add_version(world["prompt"], "nieuw", based_on_version_id=foreign["prompt_version"]),
        lambda: backend.images.import_reference(project.id, png_bytes("green"), entity_ids=[foreign["entity"]]),
        lambda: backend.images.import_reference(
            project.id, png_bytes("green"), entity_ids=[world["mila"], foreign["entity"]]
        ),
        lambda: backend.images.import_reference(
            project.id, png_bytes("green"), prompt_version_id=foreign["prompt_version"]
        ),
        lambda: backend.images.import_generated(project.id, png_bytes("green"), scene_id=foreign["scene"]),
        lambda: backend.images.import_generated(
            project.id, png_bytes("green"), scene_id=world["first"], prompt_version_id=foreign["prompt_version"]
        ),
        lambda: backend.images.add_reference_from(generated.id, [foreign["entity"]]),
        lambda: backend.images.add_reference_from(foreign["image"], [world["mila"]]),
        lambda: backend.images.set_entities(reference.id, [world["mila"], foreign["entity"]]),
        lambda: backend.images.update_provenance(generated.id, **{**provenance, "scene_id": foreign["scene"]}),
        lambda: backend.images.update_provenance(
            generated.id, **{**provenance, "prompt_version_id": foreign["prompt_version"]}
        ),
        lambda: backend.images.update_provenance(foreign["image"], **provenance),
    ]
    for number, call in enumerate(calls):
        with pytest.raises(ValidationError, match="ander project"):
            call()
            pytest.fail(f"aanroep {number} werd niet geweigerd")
        assert (db_state(backend), event_count(backend)) == (state, events), f"aanroep {number} liet een spoor na"

    # Ook de leesmethoden geven niets van het andere project prijs.
    own_ids = {reference.id, generated.id}
    assert {image.id for image in backend.images.list(project.id, include_archived=True)} == own_ids
    assert backend.images.list(project.id, scene_id=foreign["scene"]) == []
    assert backend.images.list(foreign["project"], scene_id=world["first"]) == []
    assert [image.id for image in backend.images.for_entity(foreign["entity"])] == [foreign["image"]]
    assert {image.id for image in backend.images.for_entity(world["mila"])} == own_ids
    assert backend.images.file_problems(project.id) == []
    assert foreign["prompt"] not in {prompt.id for prompt in backend.prompts.list(project.id, include_archived=True)}
    assert backend.images.get(generated.id).status == "selected"
    assert broken_rules(backend) == []


# ============================================================================
# Beelden: opvragen
# ============================================================================


def test_for_entity_follows_archiving_and_the_current_scene_version(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    """``for_entity`` = actieve referenties + actieve beelden van actieve scènes waarin het onderdeel nú voorkomt."""
    mila, first, second, third = world["mila"], world["first"], world["second"], world["third"]
    reference = backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[mila, world["lamp"]])
    hidden_reference = backend.images.import_reference(project.id, png_bytes("blue"), entity_ids=[mila])
    in_second = backend.images.import_generated(project.id, png_bytes("green"), scene_id=second, status="rejected")
    in_first = backend.images.import_generated(project.id, png_bytes("black"), scene_id=first, status="selected")
    hidden_generated = backend.images.import_generated(project.id, png_bytes("white"), scene_id=first)
    in_third = backend.images.import_generated(project.id, png_bytes("yellow"), scene_id=third)
    loose = backend.images.import_generated(project.id, png_bytes("orange"))
    backend.images.set_archived(hidden_reference.id, True)
    backend.images.set_archived(hidden_generated.id, True)

    def ids(entity_id: int) -> list[int]:
        return [image.id for image in backend.images.for_entity(entity_id)]

    # Referenties eerst, dan boekvolgorde; afgekeurde beelden tellen mee, gearchiveerde en losse niet.
    assert ids(mila) == [reference.id, in_first.id, in_second.id]
    assert ids(world["lamp"]) == [reference.id, in_second.id]
    assert loose.id not in ids(mila) and in_third.id not in ids(mila)
    assert backend.images.for_entity(mila)[0].entity_ids == tuple(sorted([mila, world["lamp"]]))

    # De boekvolgorde omdraaien draait ook de beelden om.
    backend.scenes.reorder(project.id, [third, second, first])
    assert ids(mila) == [reference.id, in_second.id, in_first.id]

    # Mila uit scène 1 halen en aan scène 3 toevoegen: de huidige versie van de scène bepaalt het.
    backend.scenes.update(first, "Wakker worden", "", "", [])
    backend.scenes.update(third, "Lege kamer", "", "", [mila])
    assert ids(mila) == [reference.id, in_third.id, in_second.id]
    backend.scenes.restore(first, 1)  # oude versie terugzetten brengt ook de koppeling terug
    assert ids(mila) == [reference.id, in_third.id, in_second.id, in_first.id]

    # Een gearchiveerde scène doet niet mee; teruggehaald komt hij achteraan in het boek.
    backend.scenes.set_archived(third, True)
    assert ids(mila) == [reference.id, in_second.id, in_first.id]
    backend.scenes.set_archived(third, False)
    assert ids(mila) == [reference.id, in_second.id, in_first.id, in_third.id]

    # Een beeld dat naar een andere scène verhuist, verhuist mee in het overzicht; de koppeling losmaken haalt
    # de referentie weg. Teruggehaalde beelden verschijnen weer.
    backend.images.update_provenance(
        in_third.id, scene_id=None, prompt_version_id=None, generator="", generation_settings=None
    )
    backend.images.set_entities(reference.id, [world["lamp"]])
    backend.images.set_archived(hidden_reference.id, False)
    backend.images.set_archived(hidden_generated.id, False)
    assert ids(mila) == [hidden_reference.id, in_second.id, in_first.id, hidden_generated.id]
    assert ids(987654) == []


def test_list_filters_combine_and_newest_comes_first(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    first, second = world["first"], world["second"]
    reference = backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[world["lamp"], world["mila"]])
    candidate = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=first)
    chosen = backend.images.import_generated(project.id, png_bytes("green"), scene_id=first, status="selected")
    rejected = backend.images.import_generated(project.id, png_bytes("black"), scene_id=second, status="rejected")
    loose = backend.images.import_generated(project.id, png_bytes("white"))
    shelved = backend.images.import_generated(project.id, png_bytes("yellow"), scene_id=first, status="rejected")
    backend.images.set_archived(shelved.id, True)

    def ids(**filters: object) -> list[int]:
        return [image.id for image in backend.images.list(project.id, **filters)]

    assert ids() == [loose.id, rejected.id, chosen.id, candidate.id, reference.id]
    assert ids(include_archived=True)[0] == shelved.id
    assert ids(kind="reference") == [reference.id]
    assert ids(kind="generated") == [loose.id, rejected.id, chosen.id, candidate.id]
    assert ids(scene_id=first) == [chosen.id, candidate.id]
    assert ids(scene_id=first, include_archived=True) == [shelved.id, chosen.id, candidate.id]
    assert ids(status="rejected") == [rejected.id]
    assert ids(status="rejected", include_archived=True) == [shelved.id, rejected.id]
    assert ids(scene_id=first, status="selected", kind="generated") == [chosen.id]
    assert ids(scene_id=second, status="selected") == []
    assert ids(kind="reference", status="candidate") == []  # referenties hebben geen status
    assert ids(kind="reference", scene_id=first) == []

    # Wat list() teruggeeft is hetzelfde als get(), inclusief de koppelingen.
    for image in backend.images.list(project.id, include_archived=True):
        assert image == backend.images.get(image.id)
    assert backend.images.get(reference.id).entity_ids == tuple(sorted([world["lamp"], world["mila"]]))
    with pytest.raises(NotFoundError):
        backend.images.get(987654)
