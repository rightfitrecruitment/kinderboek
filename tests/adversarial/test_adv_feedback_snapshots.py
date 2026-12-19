"""Adversariële tests voor feedback en momentopnamen: beoordelingen, fouten, snapshots, diffing, tellingen en logboek.

Deze tests vallen de beloften uit CLAUDE.md ("Regels van het datamodel") aan via de publieke API:

- beoordelingen zijn onveranderlijk; bij een fout ligt de bevinding vast en wijzigt alleen de afhandeling;
- elke lijst en elke telling is strikt per project;
- een snapshot is een zelfstandig document met hash: dezelfde toestand geeft dezelfde hash, elke
  echte wijziging een andere, en een vastgelegde snapshot verandert nooit meer;
- ``summarize_changes`` beschrijft elk verschil tussen twee documenten en loopt nooit vast;
- elke schrijvende bewerking schrijft precies één logregel; het logboek is per project en nieuwste eerst.

Tests met ``xfail(strict=True, reason="BUG: ...")`` leggen een gevonden fout in de kern vast: ze slagen
"onverwacht" zodra de fout is opgelost en moeten dan hun markering kwijtraken. Zulke tests gebruiken
``given()`` voor hun uitgangssituatie: klopt die niet, dan faalt de test echt in plaats van stil "verwacht".

Ruwe SQL wordt alleen gebruikt om de toestand te bekijken, nooit als het geteste onderdeel.
"""

from __future__ import annotations

import hashlib
import itertools
import random
import sqlite3
import threading
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from helpers import png_bytes
from kinderboek.core import Backend, KinderboekError, NotFoundError, Project, ValidationError, diffing
from kinderboek.core._shared import to_json
from kinderboek.core.snapshots import FORMAT, FORMAT_VERSION, summarize_changes
from kinderboek.core.taxonomy import EVENT_LABELS, ISSUE_STATUSES

# ----------------------------------------------------------------------------
# Hulpfuncties
# ----------------------------------------------------------------------------


class BrokenPrecondition(RuntimeError):
    """De uitgangssituatie van een test klopt niet (iets anders dan de fout die de test wil aantonen)."""


def given(condition: object, message: str) -> None:
    """Bewaak de uitgangssituatie. Bewust géén ``assert``: een xfail-test mag hierop niet "verwacht" falen."""
    if not condition:
        raise BrokenPrecondition(message)


def doc_hash(document: dict) -> str:
    """Dezelfde hash als de kern gebruikt voor een Story Bible-document."""
    return hashlib.sha256(to_json(document).encode("utf-8")).hexdigest()


def event_count(backend: Backend) -> int:
    """Het aantal regels in het hele logboek (alle projecten samen)."""
    with backend.db.read() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM events").fetchone()[0])


def build_world(backend: Backend, title: str = "Mila en de verdwenen ster") -> SimpleNamespace:
    """Een compleet, fictief project met van alles minstens één. Geeft alle id's terug.

    Twee aanroepen leveren twee inhoudelijk gelijke projecten op (zelfde teksten, zelfde bestanden),
    ideaal om te bewijzen dat er niets van het ene project in het andere lekt.
    """
    b = backend
    w = SimpleNamespace()
    w.project = pid = b.projects.create(title, "Fictief testproject").id
    b.bible.save_singleton(pid, "personalization", {"child_first_name": "Mila", "child_age": 6})
    b.bible.save_singleton(pid, "story", {"book_title": title, "synopsis": "Mila zoekt een ster.\nZe vindt hem."})
    b.bible.save_singleton(pid, "style", {"medium": "aquarel"})
    w.mila = b.bible.create_entity(pid, "character", "Mila", {"clothing": "rode sjaal"}).id
    b.bible.update_entity(w.mila, "Mila", {"clothing": "rode sjaal", "hair": "bruine krullen"})  # versie 2
    w.opa = b.bible.create_entity(pid, "character", "Opa Jan").id
    w.room = b.bible.create_entity(pid, "location", "Slaapkamer").id
    w.lamp = b.bible.create_entity(pid, "object", "Sterrenlamp").id
    w.old_hat = b.bible.create_entity(pid, "object", "Oude hoed").id
    b.bible.set_archived(w.old_hat, True)  # gearchiveerd en nergens aan gekoppeld

    w.s1 = b.scenes.create(pid, "Wakker worden", "Mila opent haar ogen.", "Ochtendlicht", [w.mila, w.room]).id
    w.s2 = b.scenes.create(pid, "De lamp", "De lamp flikkert.", "", [w.mila, w.lamp]).id
    w.s3 = b.scenes.create(pid, "Opa komt", "", "", [w.opa]).id

    w.pa = b.prompts.create(
        pid, "Scène 1", "Een meisje wordt wakker", scene_id=w.s1, model="model-x", settings={"seed": "1"}
    ).id
    w.pa_v1 = b.prompts.versions(w.pa)[0].id
    b.prompts.set_status(w.pa_v1, "approved")
    w.pa_v2 = b.prompts.add_version(w.pa, "Een meisje met krullen wordt wakker", based_on_version_id=w.pa_v1).id
    w.pb = b.prompts.create(pid, "Stijl", "Zachte aquarel", purpose="style").id

    w.r1 = b.images.import_reference(pid, png_bytes("red"), "mila.png", title="Mila referentie", entity_ids=[w.mila]).id
    w.r2 = b.images.import_reference(pid, png_bytes("orange"), entity_ids=[w.lamp]).id
    w.g1 = b.images.import_generated(
        pid,
        png_bytes("blue"),
        "s1.png",
        scene_id=w.s1,
        prompt_version_id=w.pa_v1,
        generator="handmatig",
        generation_settings={"seed": "7"},
        status="selected",
    ).id
    w.g2 = b.images.import_generated(pid, png_bytes("green"), scene_id=w.s1, prompt_version_id=w.pa_v2).id
    w.g3 = b.images.import_generated(pid, png_bytes("yellow"), scene_id=w.s2, status="rejected").id
    w.g4 = b.images.import_generated(pid, png_bytes("purple")).id
    w.g_old = b.images.import_generated(pid, png_bytes("black"), scene_id=w.s3).id
    b.images.set_archived(w.g_old, True)  # gearchiveerd, zonder beoordelingen of fouten

    # Ná het importeren krijgt scène 1 een tweede versie: g1 en g2 zijn dus voor versie 1 gemaakt.
    b.scenes.update(w.s1, "Wakker worden", "Mila opent haar ogen en gaapt.", "Ochtendlicht", [w.mila, w.room])

    w.rv1 = b.reviews.add_review(
        w.g1, "needs_changes", scores={"clothing": 2, "style": 4}, notes="sjaal klopt niet", reviewer="Anna"
    ).id
    w.rv2 = b.reviews.add_review(w.g1, "approved", reviewer="Bram").id
    w.rv3 = b.reviews.add_review(w.g2, "rejected", scores={"character": 1}, reviewer="Anna").id
    w.rv4 = b.reviews.add_review(w.r1, "approved", reviewer="Anna").id

    w.i1 = b.reviews.add_issue(
        w.g1,
        "clothing",
        "high",
        "Sjaal is blauw in plaats van rood",
        entity_id=w.mila,
        compared_image_id=w.r1,
        review_id=w.rv1,
        reported_by="Anna",
    ).id
    w.i2 = b.reviews.add_issue(w.g2, "character", "medium", "Haar is steil", entity_id=w.mila).id
    w.i3 = b.reviews.add_issue(
        w.g3, "recurring_object", "low", "Lamp ontbreekt", entity_id=w.lamp, compared_image_id=w.r2
    ).id
    b.reviews.set_issue_status(
        w.i3, "resolved", resolution_note="Opnieuw gegenereerd", resolved_in_image_id=w.g2, actor="Anna"
    )
    w.i4 = b.reviews.add_issue(w.r1, "style", "low", "Te donker").id
    b.reviews.set_issue_status(w.i4, "wont_fix", resolution_note="Bewust zo")
    return w


def random_step(backend: Backend, project_id: int, rng: random.Random, serial: Iterator[int]) -> str:
    """Voer één willekeurige (geldige of geweigerde) bewerking uit en geef de naam ervan terug.

    Alleen nette weigeringen (``KinderboekError``) worden opgevangen; elke andere uitzondering is een vondst.
    """
    b, pid = backend, project_id
    entities = b.bible.list_entities(pid, include_archived=True)
    cast = [entity for entity in entities if entity.kind in ("character", "location", "object")]
    active_cast = [entity for entity in cast if not entity.is_archived]
    scenes = b.scenes.list(pid, include_archived=True)
    active_scenes = [scene for scene in scenes if not scene.is_archived]
    prompts = b.prompts.list(pid, include_archived=True)
    versions = b.prompts.project_versions(pid, include_archived=True)
    images = b.images.list(pid, include_archived=True)
    generated = [image for image in images if image.kind == "generated"]
    references = [image for image in images if image.kind == "reference"]
    issues = b.reviews.list_issues(pid)
    n = next(serial)

    def some_cast() -> list[int]:
        return [entity.id for entity in rng.sample(active_cast, min(len(active_cast), rng.randint(0, 2)))]

    def scene_or_none() -> int | None:
        return rng.choice([None, *(scene.id for scene in scenes)])

    def fresh_png() -> bytes:
        k = next(serial)
        return png_bytes((k % 256, (k // 256) % 256, 99), size=(8, 8))

    def set_issue_status() -> None:
        status = rng.choice(sorted(ISSUE_STATUSES))
        evidence = rng.choice([None, *(image.id for image in images)]) if status == "resolved" else None
        b.reviews.set_issue_status(
            rng.choice(issues).id, status, resolution_note=rng.choice(["", "toelichting"]), resolved_in_image_id=evidence
        )

    def add_issue() -> None:
        image = rng.choice(images)
        b.reviews.add_issue(
            image.id,
            rng.choice(["style", "clothing", "artifact"]),
            rng.choice(["low", "medium", "high"]),
            f"fout {n}",
            entity_id=rng.choice([None, *(entity.id for entity in entities)]),
            compared_image_id=rng.choice([None, *(other.id for other in images if other.id != image.id)]),
        )

    def update_provenance() -> None:
        image = rng.choice(generated)
        b.images.update_provenance(
            image.id,
            scene_id=rng.choice([image.scene_id, scene_or_none()]),
            prompt_version_id=rng.choice([image.prompt_version_id, None, *(version.id for version in versions)]),
            generator=rng.choice(["", "handmatig"]),
            generation_settings=rng.choice([None, {"seed": "1"}]),
        )

    def update_prompt_details() -> None:
        prompt = rng.choice(prompts)
        b.prompts.update_details(
            prompt.id,
            name=rng.choice([prompt.name, f"Prompt {rng.randint(0, 3)}"]),
            purpose=rng.choice(["illustration", "style", "other"]),
            scene_id=scene_or_none(),
        )

    def update_scene() -> None:
        scene = rng.choice(scenes)
        b.scenes.update(scene.id, scene.title, f"tekst {rng.randint(0, 2)}", "", scene.entity_ids)

    operations: dict[str, Callable[[], object] | None] = {
        "project.update": lambda: b.projects.update(
            pid,
            title=rng.choice(["Boek A", "Boek B"]),
            description=rng.choice(["", "omschrijving"]),
            status=rng.choice(["draft", "in_production", "in_review", "completed"]),
        ),
        "story.save": lambda: b.bible.save_singleton(pid, "story", {"notes": f"notitie {rng.randint(0, 3)}"}),
        "style.save": lambda: b.bible.save_singleton(pid, "style", {"notes": f"notitie {rng.randint(0, 3)}"}),
        "personalization.save": lambda: b.bible.save_singleton(
            pid, "personalization", {"child_age": rng.choice([5, 6, 6.5])}
        ),
        "entity.create": lambda: b.bible.create_entity(
            pid, rng.choice(["character", "location", "object"]), f"Onderdeel {n}", {"notes": "x"}
        ),
        "entity.update": cast
        and (
            lambda: b.bible.update_entity(
                rng.choice(cast).id, f"Onderdeel {rng.randint(0, 5)}", {"notes": f"n{rng.randint(0, 2)}"}
            )
        ),
        "entity.restore": cast and (lambda: b.bible.restore(rng.choice(cast).id, 1)),
        "entity.archive": cast and (lambda: b.bible.set_archived(rng.choice(cast).id, rng.random() < 0.6)),
        "scene.create": lambda: b.scenes.create(pid, f"Scène {n}", "tekst", "", some_cast()),
        "scene.update": scenes and update_scene,
        "scene.restore": scenes and (lambda: b.scenes.restore(rng.choice(scenes).id, 1)),
        "scene.move": active_scenes and (lambda: b.scenes.move(rng.choice(active_scenes).id, rng.choice([-2, -1, 1, 2]))),
        "scene.reorder": lambda: b.scenes.reorder(
            pid, rng.sample([scene.id for scene in active_scenes], len(active_scenes))
        ),
        "scene.archive": scenes and (lambda: b.scenes.set_archived(rng.choice(scenes).id, rng.random() < 0.6)),
        "prompt.create": lambda: b.prompts.create(pid, f"Prompt {n}", f"tekst {n}", scene_id=scene_or_none()),
        "prompt.add_version": prompts
        and (lambda: b.prompts.add_version(rng.choice(prompts).id, f"tekst {n}", settings={"seed": str(n)})),
        "prompt.set_status": versions
        and (
            lambda: b.prompts.set_status(
                rng.choice(versions).id, rng.choice(["experimental", "approved", "superseded", "rejected"])
            )
        ),
        "prompt.update_details": prompts and update_prompt_details,
        "prompt.archive": prompts and (lambda: b.prompts.set_archived(rng.choice(prompts).id, rng.random() < 0.6)),
        "image.import_reference": lambda: b.images.import_reference(pid, fresh_png(), entity_ids=some_cast()),
        "image.import_generated": lambda: b.images.import_generated(
            pid,
            fresh_png(),
            scene_id=scene_or_none(),
            status=rng.choice(["candidate", "candidate", "selected", "rejected"]),
        ),
        "image.add_reference_from": generated
        and (lambda: b.images.add_reference_from(rng.choice(generated).id, [entity.id for entity in active_cast[:1]])),
        "image.update_details": images
        and (
            lambda: b.images.update_details(
                rng.choice(images).id, title=rng.choice(["", "Titel 1", "Titel 2"]), notes=rng.choice(["", "notitie"])
            )
        ),
        "image.set_entities": references and (lambda: b.images.set_entities(rng.choice(references).id, some_cast())),
        "image.update_provenance": generated and update_provenance,
        "image.set_status": generated
        and (lambda: b.images.set_status(rng.choice(generated).id, rng.choice(["candidate", "selected", "rejected"]))),
        "image.archive": images and (lambda: b.images.set_archived(rng.choice(images).id, rng.random() < 0.6)),
        "review.add": images
        and (
            lambda: b.reviews.add_review(
                rng.choice(images).id,
                rng.choice(["approved", "needs_changes", "rejected"]),
                scores={"style": rng.randint(1, 5)},
            )
        ),
        "issue.add": images and add_issue,
        "issue.set_status": issues and set_issue_status,
        "snapshot.create": lambda: b.snapshots.create(pid, f"v{n}"),
    }
    name = rng.choice(sorted(operations))
    operation = operations[name]
    if operation:  # leeg als er nog niets is om de bewerking op uit te voeren
        try:
            operation()
        except KinderboekError:
            pass  # een nette weigering hoort erbij
    return name


def brute_force_counts(backend: Backend, project_id: int) -> dict:
    """De tellingen van het projectoverzicht, opnieuw uitgerekend via de gewone lijsten van de API.

    ``reviews`` en ``open_issues`` ontbreken bewust: of die beelden uit het archief moeten meetellen
    is precies de vraag van ``test_open_issue_numbers_agree_after_archiving_an_image``.
    """
    b = backend
    scenes = b.scenes.list(project_id)
    prompts = b.prompts.list(project_id)
    versions = [version for prompt in prompts for version in b.prompts.versions(prompt.id)]
    images = b.images.list(project_id)
    generated = [image for image in images if image.kind == "generated"]
    active_scene_ids = {scene.id for scene in scenes}
    return {
        "entities": dict(Counter(entity.kind for entity in b.bible.list_entities(project_id))),
        "scenes": len(scenes),
        "prompts": len(prompts),
        "prompt_versions": len(versions),
        "approved_prompts": sum(version.status == "approved" for version in versions),
        "reference_images": sum(image.kind == "reference" for image in images),
        "generated_images": len(generated),
        "images_by_status": dict(Counter(image.status for image in generated)),
        "scenes_with_selected_image": len(
            {image.scene_id for image in generated if image.status == "selected" and image.scene_id in active_scene_ids}
        ),
        "snapshots": len(b.snapshots.list(project_id)),
    }


def dangling_references(document: dict) -> list[str]:
    """Alle verwijzingen in een Story Bible-document naar iets dat niet in het document zelf staat."""
    bible = document["bible"]
    entity_ids = {bible[kind]["id"] for kind in ("personalization", "story", "style") if bible[kind]}
    entity_ids |= {item["id"] for section in ("characters", "locations", "objects") for item in bible[section]}
    scene_ids = {scene["id"] for scene in document["scenes"]}
    version_ids = {version["id"] for prompt in document["prompts"] for version in prompt["versions"]}
    image_ids = {image["id"] for image in document["images"]}
    review_ids = {review["id"] for review in document["reviews"]}

    problems: list[str] = []

    def check(owner: str, field: str, value: int | None, known: set[int]) -> None:
        if value is not None and value not in known:
            problems.append(f"{owner}.{field} -> {value}")

    for scene in document["scenes"]:
        for entity_id in scene["entity_ids"]:
            check(f"scene#{scene['id']}", "entity_ids", entity_id, entity_ids)
    for prompt in document["prompts"]:
        check(f"prompt#{prompt['id']}", "scene_id", prompt["scene_id"], scene_ids)
        for version in prompt["versions"]:
            check(f"prompt_version#{version['id']}", "based_on_version_id", version["based_on_version_id"], version_ids)
    for image in document["images"]:
        check(f"image#{image['id']}", "scene_id", image["scene_id"], scene_ids)
        check(f"image#{image['id']}", "prompt_version_id", image["prompt_version_id"], version_ids)
        for entity_id in image["entity_ids"]:
            check(f"image#{image['id']}", "entity_ids", entity_id, entity_ids)
    for review in document["reviews"]:
        check(f"review#{review['id']}", "image_id", review["image_id"], image_ids)
    for issue in document["issues"]:
        check(f"issue#{issue['id']}", "image_id", issue["image_id"], image_ids)
        check(f"issue#{issue['id']}", "entity_id", issue["entity_id"], entity_ids)
        check(f"issue#{issue['id']}", "compared_image_id", issue["compared_image_id"], image_ids)
        check(f"issue#{issue['id']}", "resolved_in_image_id", issue["resolved_in_image_id"], image_ids)
        if "review_id" in issue:
            check(f"issue#{issue['id']}", "review_id", issue["review_id"], review_ids)
    return problems


@pytest.fixture
def world(backend: Backend) -> SimpleNamespace:
    return build_world(backend)


# ----------------------------------------------------------------------------
# Beoordelingen
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [0, 6, -1, 10**20, "3", 3.0, 2.5, True, False, [3], {"score": 3}, float("nan")],
    ids=lambda value: repr(value),
)
def test_a_score_is_a_whole_number_from_1_to_5_or_nothing_is_stored(
    backend: Backend, project: Project, value: object
) -> None:
    image = backend.images.import_generated(project.id, png_bytes("blue"))
    events_before = event_count(backend)
    with pytest.raises(ValidationError):
        # Eén foute score tussen twee goede: de hele beoordeling moet worden geweigerd.
        backend.reviews.add_review(image.id, "approved", scores={"style": 5, "clothing": value, "character": 1})
    assert backend.reviews.project_reviews(project.id) == [] and event_count(backend) == events_before


def test_score_edge_cases_that_are_allowed(backend: Backend, world: SimpleNamespace) -> None:
    lowest_and_highest = backend.reviews.add_review(world.g4, "approved", scores={"style": 1, "clothing": 5})
    assert lowest_and_highest.scores == {"style": 1, "clothing": 5}

    # 'Niet beoordeeld' (None) wordt niet opgeslagen; lege en ontbrekende scores zijn hetzelfde.
    assert backend.reviews.add_review(world.g4, "rejected", scores={"style": None, "furniture": None}).scores == {}
    assert backend.reviews.add_review(world.g4, "rejected", scores={}).scores == {}
    assert backend.reviews.add_review(world.g4, "rejected", scores=None).scores == {}

    # De volgorde van de sleutels maakt niet uit en lekt niet door naar wat er wordt teruggelezen.
    one = backend.reviews.add_review(world.g4, "approved", scores={"style": 3, "character": 2})
    other = backend.reviews.add_review(world.g4, "approved", scores={"character": 2, "style": 3})
    assert one.scores == other.scores
    with backend.db.read() as conn:
        stored = [row[0] for row in conn.execute("SELECT scores FROM reviews WHERE id IN (?, ?)", (one.id, other.id))]
    assert stored[0] == stored[1] == '{"character":2,"style":3}'

    # Een onbekende categorie wordt altijd geweigerd als er een score bij staat.
    with pytest.raises(ValidationError):
        backend.reviews.add_review(world.g4, "approved", scores={"smaak": 3})


@pytest.mark.xfail(
    strict=True,
    raises=AttributeError,
    reason="BUG: scores die geen dict zijn geven een rauwe AttributeError i.p.v. ValidationError",
)
def test_scores_in_the_wrong_shape_are_a_clean_input_error(backend: Backend, world: SimpleNamespace) -> None:
    with pytest.raises(ValidationError):
        backend.reviews.add_review(world.g4, "approved", scores=[("style", 3)])


def test_reviews_pile_up_per_image_and_none_is_ever_rewritten(backend: Backend, world: SimpleNamespace) -> None:
    """Veel beoordelingen door elkaar op drie soorten beelden: gewoon, referentie en (later) gearchiveerd."""
    targets = [world.g1, world.r2, world.g3]
    written: dict[int, list] = {image_id: [] for image_id in targets}
    verdicts = ["approved", "needs_changes", "rejected"]
    for round_no in range(12):
        for image_id in targets:
            review = backend.reviews.add_review(
                image_id,
                verdicts[(round_no + image_id) % 3],
                scores={"style": 1 + round_no % 5},
                notes=f"ronde {round_no}\nregel twee",
                reviewer="  Anna  ",
            )
            assert (review.reviewer, review.notes) == ("Anna", f"ronde {round_no}\nregel twee")
            written[image_id].append(review)

    backend.images.set_archived(world.g3, True)  # archiveren laat de beoordelingen ongemoeid
    backend.reviews.add_review(world.g1, "approved", notes="allerlaatste")
    newest_on_archived = backend.reviews.add_review(world.g3, "rejected", notes="ook op een gearchiveerd beeld")
    backend.images.set_status(world.g2, "selected")
    backend.scenes.set_archived(world.s2, True)

    latest = backend.reviews.latest_reviews(world.project)
    assert latest[world.g1].notes == "allerlaatste"
    assert latest[world.r2] == written[world.r2][-1]
    assert latest[world.g3] == newest_on_archived
    assert latest[world.g2].id == world.rv3 and latest[world.r1].id == world.rv4  # uit de uitgangssituatie
    assert set(latest) == {world.g1, world.g2, world.g3, world.r1, world.r2}
    for image_id, review in latest.items():
        assert review.image_id == image_id
        assert review.id == max(item.id for item in backend.reviews.list_reviews(image_id))

    # Alles wat eerder is teruggegeven staat er nog precies zo, nieuwste eerst.
    assert backend.reviews.list_reviews(world.r2) == written[world.r2][::-1]
    assert backend.reviews.list_reviews(world.g3)[1:] == written[world.g3][::-1]
    everything = backend.reviews.project_reviews(world.project)
    assert [review.id for review in everything] == sorted((review.id for review in everything), reverse=True)
    assert len(everything) == 4 + 36 + 2
    assert all(review in everything for reviews in written.values() for review in reviews)


# ----------------------------------------------------------------------------
# Strikt per project
# ----------------------------------------------------------------------------


def test_two_equal_projects_never_leak_into_each_other(backend: Backend) -> None:
    """Twee projecten met dezelfde titel, dezelfde teksten en dezelfde bestanden."""
    first, second = build_world(backend), build_world(backend)
    snapshots = {w.project: backend.snapshots.create(w.project, "v1") for w in (first, second)}

    for own, other in ((first, second), (second, first)):
        pid = own.project
        latest = backend.reviews.latest_reviews(pid)
        assert {image_id: review.id for image_id, review in latest.items()} == {
            own.g1: own.rv2,
            own.g2: own.rv3,
            own.r1: own.rv4,
        }
        assert [review.id for review in backend.reviews.project_reviews(pid)] == [own.rv4, own.rv3, own.rv2, own.rv1]
        assert backend.reviews.open_issue_counts(pid) == {own.g1: 1, own.g2: 1}
        assert [issue.id for issue in backend.reviews.list_issues(pid)] == [own.i4, own.i3, own.i2, own.i1]
        assert [issue.id for issue in backend.reviews.list_issues(pid, status="open")] == [own.i2, own.i1]
        assert [issue.id for issue in backend.reviews.list_issues(pid, status="resolved")] == [own.i3]
        assert [issue.id for issue in backend.reviews.list_issues(pid, category="clothing")] == [own.i1]
        assert [issue.id for issue in backend.reviews.list_issues(pid, entity_id=own.mila)] == [own.i2, own.i1]
        assert [issue.id for issue in backend.reviews.list_issues(pid, image_id=own.g3)] == [own.i3]
        # Een filter met een id van het andere project mag nooit iets van dat andere project opleveren.
        assert backend.reviews.list_issues(pid, image_id=other.g1) == []
        assert backend.reviews.list_issues(pid, entity_id=other.mila) == []

        assert asdict(backend.projects.stats(pid)) == {
            "entities": {"personalization": 1, "story": 1, "style": 1, "character": 2, "location": 1, "object": 1},
            "scenes": 3,
            "prompts": 2,
            "prompt_versions": 3,
            "approved_prompts": 1,
            "reference_images": 2,
            "generated_images": 4,
            "images_by_status": {"selected": 1, "candidate": 2, "rejected": 1},
            "scenes_with_selected_image": 1,
            "reviews": 4,
            "open_issues": 2,
            "snapshots": 1,
        }

        events = backend.projects.events(pid, limit=10_000)
        assert events and all(event.project_id == pid for event in events)
        logged = {kind: {event.subject_id for event in events if event.subject_type == kind} for kind in ("issue", "review")}
        assert logged == {"issue": {own.i1, own.i2, own.i3, own.i4}, "review": {own.rv1, own.rv2, own.rv3, own.rv4}}

        assert backend.snapshots.list(pid) == [snapshots[pid]]
        assert snapshots[pid].version_no == 1  # nummering per project
        document = backend.snapshots.export_current(pid)
        assert document == backend.snapshots.content(snapshots[pid].id)
        assert document["project"]["id"] == pid
        assert {image["id"] for image in document["images"]} == {own.r1, own.r2, own.g1, own.g2, own.g3, own.g4}
        assert {review["id"] for review in document["reviews"]} == {own.rv1, own.rv2, own.rv3, own.rv4}
        assert {issue["id"] for issue in document["issues"]} == {own.i1, own.i2, own.i3, own.i4}
        assert {scene["id"] for scene in document["scenes"]} == {own.s1, own.s2, own.s3}
        assert {prompt["id"] for prompt in document["prompts"]} == {own.pa, own.pb}
        assert {item["id"] for item in document["bible"]["characters"]} == {own.mila, own.opa}
        assert dangling_references(document) == []

    # Een storm van wijzigingen in het tweede project laat het eerste volledig ongemoeid.
    frozen = (
        backend.snapshots.export_current(first.project),
        backend.projects.stats(first.project),
        backend.projects.events(first.project, limit=10_000),
        backend.projects.get(first.project),
        backend.reviews.list_issues(first.project),
    )
    rng, serial = random.Random(5), itertools.count(1)
    for _ in range(40):
        random_step(backend, second.project, rng, serial)
    assert (
        backend.snapshots.export_current(first.project),
        backend.projects.stats(first.project),
        backend.projects.events(first.project, limit=10_000),
        backend.projects.get(first.project),
        backend.reviews.list_issues(first.project),
    ) == frozen
    assert not backend.snapshots.changed_since_latest(first.project)
    assert backend.check_integrity() == []


def test_issue_filters_agree_with_brute_force_in_every_combination(backend: Backend) -> None:
    first, second = build_world(backend), build_world(backend)
    rng = random.Random(21)
    for w in (first, second):  # extra fouten in alle soorten en statussen, in beide projecten door elkaar
        images = [w.g1, w.g2, w.g3, w.g4, w.r1, w.r2]
        for n in range(14):
            image_id = rng.choice(images)
            issue = backend.reviews.add_issue(
                image_id,
                rng.choice(["clothing", "style", "artifact", "other"]),
                rng.choice(["low", "medium", "high"]),
                f"extra fout {n}",
                entity_id=rng.choice([None, w.mila, w.lamp, w.opa]),
                compared_image_id=rng.choice([None, *(other for other in images if other != image_id)]),
            )
            status = rng.choice(sorted(ISSUE_STATUSES))
            evidence = w.g4 if status == "resolved" else None
            backend.reviews.set_issue_status(issue.id, status, resolved_in_image_id=evidence)
        backend.images.set_archived(w.g2, True)  # archiveren ná het melden: de fouten blijven vindbaar
        backend.bible.set_archived(w.lamp, True)

    for own, other in ((first, second), (second, first)):
        everything = backend.reviews.list_issues(own.project)
        assert len(everything) == 18
        assert [issue.id for issue in everything] == sorted((issue.id for issue in everything), reverse=True)
        own_images = {image.id for image in backend.images.list(own.project, include_archived=True)}
        assert all(issue.image_id in own_images for issue in everything)

        image_choices = [None, own.g1, own.g2, other.g1]
        status_choices = [None, *ISSUE_STATUSES]
        category_choices = [None, "clothing", "other"]
        entity_choices = [None, own.lamp, other.mila]
        seen_non_empty = 0
        for image_id, status, category, entity_id in itertools.product(
            image_choices, status_choices, category_choices, entity_choices
        ):
            expected = [
                issue
                for issue in everything
                if (image_id is None or issue.image_id == image_id)
                and (status is None or issue.status == status)
                and (category is None or issue.category == category)
                and (entity_id is None or issue.entity_id == entity_id)
            ]
            found = backend.reviews.list_issues(
                own.project, image_id=image_id, status=status, category=category, entity_id=entity_id
            )
            assert found == expected, (image_id, status, category, entity_id)
            seen_non_empty += bool(found)
        assert seen_non_empty > 25  # de filters leveren echt iets op, niet alleen lege lijsten

        counts = backend.reviews.open_issue_counts(own.project)
        assert counts == dict(Counter(issue.image_id for issue in everything if issue.status == "open"))
        assert counts and all(count > 0 for count in counts.values())


# ----------------------------------------------------------------------------
# Fouten: de bevinding ligt vast, alleen de afhandeling wijzigt
# ----------------------------------------------------------------------------

FINDING_FIELDS = (
    "id",
    "image_id",
    "review_id",
    "category",
    "severity",
    "description",
    "entity_id",
    "compared_image_id",
    "detected_by",
    "reported_by",
    "created_at",
)


RAW_FINDING_QUERY = f"SELECT {', '.join(FINDING_FIELDS)} FROM issues WHERE id = ?"  # vaste namen, geen invoer


def finding_of(issue: object) -> tuple:
    return tuple(getattr(issue, field) for field in FINDING_FIELDS)


def test_every_status_transition_keeps_the_finding_and_logs_only_real_changes(
    backend: Backend, world: SimpleNamespace
) -> None:
    description = "  Sjaal is blauw.\r\nMoet rood zijn (zie referentie). ✂ "
    issue = backend.reviews.add_issue(
        world.g1,
        "clothing",
        "high",
        description,
        entity_id=world.mila,
        compared_image_id=world.r1,
        review_id=world.rv1,
        reported_by=" Anna ",
        detected_by="automatic",
    )
    assert issue.description == "Sjaal is blauw.\nMoet rood zijn (zie referentie). ✂"
    assert (issue.status, issue.resolution_note, issue.resolved_in_image_id) == ("open", "", None)
    assert (issue.reported_by, issue.detected_by, issue.updated_at) == ("Anna", "automatic", issue.created_at)
    finding = finding_of(issue)
    with backend.db.read() as conn:
        raw_finding = tuple(conn.execute(RAW_FINDING_QUERY, (issue.id,)).fetchone())

    statuses = sorted(ISSUE_STATUSES)
    # Een route die élke overgang oud -> nieuw (ook naar dezelfde status) minstens één keer loopt.
    route = [status for old in statuses for new in statuses for status in (old, new)]
    assert {(old, new) for old, new in zip(route, route[1:])} >= set(itertools.product(statuses, statuses))
    current = issue
    for step, status in enumerate(route):
        evidence = world.g2 if status == "resolved" and step % 2 else None
        note = f"toelichting {step}" if step % 3 else ""
        events_before = event_count(backend)
        updated = backend.reviews.set_issue_status(
            issue.id, status, resolution_note=f"  {note}  ", resolved_in_image_id=evidence, actor="Bram"
        )
        really_changed = (current.status, current.resolution_note, current.resolved_in_image_id) != (
            status,
            note,
            evidence,
        )

        assert finding_of(updated) == finding
        assert (updated.status, updated.resolution_note, updated.resolved_in_image_id) == (status, note, evidence)
        assert updated.updated_at >= current.updated_at
        assert updated == backend.reviews.get_issue(issue.id)
        assert event_count(backend) == events_before + (1 if really_changed else 0)
        if really_changed:
            event = backend.projects.events(world.project, limit=1)[0]
            assert (event.action, event.subject_type, event.subject_id, event.actor) == (
                "issue.status_changed",
                "issue",
                issue.id,
                "Bram",
            )
            assert event.details == {
                "old": current.status,
                "new": status,
                "resolution_note": note,
                "resolved_in_image_id": evidence,
            }
        else:
            assert updated == current  # ook updated_at blijft staan
        # Precies dezelfde afhandeling nog eens opslaan is geen wijziging: geen logregel, geen nieuwe updated_at.
        events_before = event_count(backend)
        again = backend.reviews.set_issue_status(
            issue.id, status, resolution_note=note, resolved_in_image_id=evidence, actor="Chris"
        )
        assert again == updated and event_count(backend) == events_before
        current = updated

    # De bevinding is ook in de tabel zelf byte voor byte gelijk gebleven.
    with backend.db.read() as conn:
        assert tuple(conn.execute(RAW_FINDING_QUERY, (issue.id,)).fetchone()) == raw_finding
    # Elke toelichting die ooit is ingevuld staat nog in het logboek, ook als hij later is overschreven.
    logged_notes = {
        event.details["resolution_note"]
        for event in backend.projects.events(world.project, limit=10_000)
        if event.action == "issue.status_changed" and event.subject_id == issue.id
    }
    assert {f"toelichting {step}" for step in range(len(route)) if step % 3} <= logged_notes | {""}
    assert backend.check_integrity() == []


def test_rules_for_the_image_in_which_an_issue_was_resolved(backend: Backend, world: SimpleNamespace) -> None:
    other = build_world(backend, "Ander boek")
    untouched = backend.reviews.get_issue(world.i1)
    events_before = event_count(backend)

    refused: list[Callable[[], object]] = [
        # Een bewijsbeeld hoort alleen bij 'opgelost'.
        lambda: backend.reviews.set_issue_status(world.i1, "open", resolved_in_image_id=world.g2),
        lambda: backend.reviews.set_issue_status(world.i1, "wont_fix", resolved_in_image_id=world.g2),
        lambda: backend.reviews.set_issue_status(world.i1, "withdrawn", resolved_in_image_id=world.g2),
        # Nooit een beeld van een ander project, ook niet als het er precies hetzelfde uitziet.
        lambda: backend.reviews.set_issue_status(world.i1, "resolved", resolved_in_image_id=other.g2),
        # Onbekende beelden, fouten en statussen.
        lambda: backend.reviews.set_issue_status(world.i1, "resolved", resolved_in_image_id=987_654),
        lambda: backend.reviews.set_issue_status(987_654, "resolved"),
        lambda: backend.reviews.set_issue_status(world.i1, "opgelost"),
        lambda: backend.reviews.set_issue_status(world.i1, ""),
        # Koppelingen van een nieuwe fout naar het andere project.
        lambda: backend.reviews.add_issue(world.g1, "style", "low", "x", review_id=other.rv1),
        lambda: backend.reviews.add_issue(world.g1, "style", "low", "x", review_id=world.rv3),  # beoordeling van g2
        lambda: backend.reviews.add_issue(world.g1, "style", "low", "x", entity_id=other.mila),
        lambda: backend.reviews.add_issue(world.g1, "style", "low", "x", compared_image_id=other.r1),
        lambda: backend.reviews.add_issue(world.g1, "style", "low", "x", review_id=987_654),
    ]
    for call in refused:
        with pytest.raises(KinderboekError):
            call()
    assert backend.reviews.get_issue(world.i1) == untouched
    assert event_count(backend) == events_before
    assert len(backend.reviews.list_issues(world.project)) == 4

    # Wél toegestaan: opgelost in een ander beeld van hetzelfde project, en bij heropenen vervalt het bewijs.
    resolved = backend.reviews.set_issue_status(
        world.i1, "resolved", resolution_note="v2", resolved_in_image_id=world.g2
    )
    assert (resolved.status, resolved.resolved_in_image_id) == ("resolved", world.g2)
    reopened = backend.reviews.set_issue_status(world.i1, "open")
    assert (reopened.status, reopened.resolution_note, reopened.resolved_in_image_id) == ("open", "", None)
    # Wat er bij de eerdere afhandeling stond is niet weg: het staat in het logboek.
    resolved_event = backend.projects.events(world.project, limit=2)[1]
    assert resolved_event.details == {
        "old": "open",
        "new": "resolved",
        "resolution_note": "v2",
        "resolved_in_image_id": world.g2,
    }


@pytest.mark.xfail(
    strict=True,
    raises=pytest.fail.Exception,
    reason="BUG: een fout kan 'opgelost in' het beeld zelf worden gezet waarin hij is geconstateerd",
)
def test_an_issue_cannot_be_resolved_in_the_very_image_that_shows_it(backend: Backend, world: SimpleNamespace) -> None:
    """``resolved_in_image_id`` is "het beeld waarin de fout niet meer voorkomt": nooit het foute beeld zelf.

    Vergelijk ``compared_image_id``: daar wordt een verwijzing naar het eigen beeld wél geweigerd.
    """
    issue = backend.reviews.get_issue(world.i1)
    given(issue.image_id == world.g1 and issue.status == "open", "i1 hoort een open fout op g1 te zijn")
    with pytest.raises(ValidationError):
        backend.reviews.set_issue_status(world.i1, "resolved", resolved_in_image_id=world.g1)


def test_issues_outlive_the_archiving_of_everything_they_point_to(backend: Backend, world: SimpleNamespace) -> None:
    before = {issue.id: issue for issue in backend.reviews.list_issues(world.project)}
    backend.bible.set_archived(world.mila, True)  # het personage van i1 en i2
    backend.bible.set_archived(world.lamp, True)  # het object van i3
    backend.images.set_archived(world.r1, True)  # vergelijkingsbeeld van i1, eigen beeld van i4
    backend.images.set_archived(world.g2, True)  # eigen beeld van i2, bewijsbeeld van i3
    backend.scenes.set_archived(world.s2, True)  # de scène van g3 (eigen beeld van i3)
    backend.projects.set_archived(world.project, True)

    assert {issue.id: issue for issue in backend.reviews.list_issues(world.project)} == before
    about_mila = backend.reviews.list_issues(world.project, entity_id=world.mila)
    assert [issue.id for issue in about_mila] == [world.i2, world.i1]
    assert [issue.id for issue in backend.reviews.list_issues(world.project, image_id=world.r1)] == [world.i4]
    assert backend.reviews.get_issue(world.i3).resolved_in_image_id == world.g2

    # De afhandeling kan gewoon verder, ook als het beeld inmiddels uit het zicht is.
    closed = backend.reviews.set_issue_status(world.i2, "withdrawn", resolution_note="beeld is toch vervallen")
    assert finding_of(closed) == finding_of(before[world.i2]) and closed.status == "withdrawn"
    reopened = backend.reviews.set_issue_status(world.i4, "open")
    assert reopened.status == "open"
    assert backend.check_integrity() == []


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="BUG: open fouten van een gearchiveerd beeld tellen nog mee in stats/open_issue_counts, maar niet in export_current",
)
def test_open_issue_numbers_agree_after_archiving_an_image(backend: Backend, world: SimpleNamespace) -> None:
    """Het projectoverzicht toont ``stats().open_issues``: dat moet kloppen met wat er in het project te zien is."""

    def open_issue_numbers() -> dict[str, int]:
        document = backend.snapshots.export_current(world.project)
        return {
            "stats().open_issues": backend.projects.stats(world.project).open_issues,
            "open_issue_counts() opgeteld": sum(backend.reviews.open_issue_counts(world.project).values()),
            "list_issues(status='open')": len(backend.reviews.list_issues(world.project, status="open")),
            "export_current()": sum(issue["status"] == "open" for issue in document["issues"]),
        }

    given(set(open_issue_numbers().values()) == {2}, "voor het archiveren zijn alle bronnen het eens: 2 open fouten")
    backend.images.set_archived(world.g1, True)  # g1 heeft één open fout (i1)

    # Welke kant het ook op moet (meetellen of niet): overzicht, lijsten en Story Bible horen hetzelfde te zeggen.
    numbers = open_issue_numbers()
    assert len(set(numbers.values())) == 1, numbers


# ----------------------------------------------------------------------------
# Tellingen en logboek
# ----------------------------------------------------------------------------


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_stats_match_brute_force_counting_after_random_operations(backend: Backend, seed: int) -> None:
    rng, serial = random.Random(seed), itertools.count(1)
    project_ids = [backend.projects.create("Boek één").id, backend.projects.create("Boek twee").id]
    for step in range(90):
        random_step(backend, rng.choice(project_ids), rng, serial)
        if step % 9:
            continue
        for project_id in project_ids:
            stats = asdict(backend.projects.stats(project_id))
            reviews, open_issues = stats.pop("reviews"), stats.pop("open_issues")
            assert stats == brute_force_counts(backend, project_id), (seed, step)
            # De tellingen van feedback kloppen onderling, welke definitie er ook geldt voor het archief.
            assert reviews == len(backend.reviews.project_reviews(project_id))
            assert open_issues == sum(backend.reviews.open_issue_counts(project_id).values())
            assert open_issues == len(backend.reviews.list_issues(project_id, status="open"))
            document = backend.snapshots.export_current(project_id)
            assert reviews >= len(document["reviews"])
            assert open_issues >= sum(issue["status"] == "open" for issue in document["issues"])
    assert backend.check_integrity() == []


def test_the_log_is_newest_first_complete_and_strictly_per_project(backend: Backend) -> None:
    rng, serial = random.Random(11), itertools.count(1)
    project_ids = [backend.projects.create("Boek één").id, backend.projects.create("Boek twee").id]
    for step in range(600):  # door elkaar in beide projecten, tot elk logboek langer is dan de standaardlimiet
        random_step(backend, rng.choice(project_ids), rng, serial)
        if step % 20 == 19 and all(len(backend.projects.events(pid, limit=60)) == 60 for pid in project_ids):
            break
    with backend.db.read() as conn:
        rows = conn.execute("SELECT id, project_id FROM events ORDER BY id").fetchall()
    assert {row["project_id"] for row in rows} == set(project_ids)

    for project_id in project_ids:
        own_ids = [row["id"] for row in rows if row["project_id"] == project_id]
        assert len(own_ids) > 50  # anders test de standaardlimiet hieronder niets
        events = backend.projects.events(project_id, limit=len(rows) + 5)
        assert [event.id for event in events] == own_ids[::-1]
        assert all(event.project_id == project_id for event in events)
        assert all(type(event.details) is dict for event in events)
        assert {event.action for event in events} <= set(EVENT_LABELS)  # elke soort regel heeft een leesbaar label
        assert [event.occurred_at for event in events] == sorted((event.occurred_at for event in events), reverse=True)
        assert events[0].occurred_at <= backend.projects.get(project_id).updated_at
        assert events[-1].action == "project.created"

        for limit in (0, 1, 2, 7, 50, len(own_ids) - 1, len(own_ids), len(own_ids) + 1, 10**9, 2**63 - 1):
            assert backend.projects.events(project_id, limit=limit) == events[:limit], limit
        assert backend.projects.events(project_id) == events[:50]  # de standaardlimiet


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="BUG: een negatieve limit schakelt de limiet uit (SQLite LIMIT -1): events() geeft het hele logboek terug",
)
def test_a_negative_limit_never_returns_more_than_limit_zero(backend: Backend, world: SimpleNamespace) -> None:
    given(len(backend.projects.events(world.project, limit=10_000)) > 20, "het logboek is goed gevuld")
    given(backend.projects.events(world.project, limit=0) == [], "limit=0 geeft niets")
    for limit in (-1, -50):
        try:
            events = backend.projects.events(world.project, limit=limit)
        except ValidationError:
            continue  # netjes weigeren is ook een goed antwoord
        assert events == [], f"limit={limit} gaf {len(events)} logregels terug"


def test_feedback_writes_log_exactly_one_event_and_failed_ones_none(backend: Backend, world: SimpleNamespace) -> None:
    def newest() -> object:
        return backend.projects.events(world.project, limit=1)[0]

    def subject_of(event: object) -> tuple:
        return (event.action, event.subject_type, event.subject_id, event.actor)

    def stored() -> tuple:
        return (
            backend.projects.get(world.project),
            backend.reviews.project_reviews(world.project),
            backend.reviews.list_issues(world.project),
            backend.snapshots.list(world.project),
        )

    count = event_count(backend)
    review = backend.reviews.add_review(world.g4, "needs_changes", scores={"style": 2}, reviewer=" Anna\n")
    assert event_count(backend) == (count := count + 1)
    event = newest()
    assert subject_of(event) == ("review.added", "review", review.id, "Anna")
    assert event.details == {"image_id": world.g4, "verdict": "needs_changes"}
    assert event.occurred_at == backend.projects.get(world.project).updated_at >= review.created_at

    issue = backend.reviews.add_issue(
        world.g4, "artifact", "medium", "Zes vingers", review_id=review.id, reported_by="Bram"
    )
    assert event_count(backend) == (count := count + 1)
    event = newest()
    assert subject_of(event) == ("issue.added", "issue", issue.id, "Bram")
    assert event.details == {"image_id": world.g4, "category": "artifact", "severity": "medium"}

    snapshot = backend.snapshots.create(world.project, "  v1 – na ronde 1 ", " notitie ", actor="Anna")
    assert event_count(backend) == (count := count + 1)
    event = newest()
    assert subject_of(event) == ("snapshot.created", "snapshot", snapshot.id, "Anna")
    assert event.details == {"version_no": 1, "label": "v1 – na ronde 1"}
    assert (snapshot.label, snapshot.note, snapshot.created_by) == ("v1 – na ronde 1", "notitie", "Anna")

    # Lezen schrijft nooit iets, en geweigerde bewerkingen laten geen regel en geen rij achter.
    state = stored()
    backend.snapshots.export_current(world.project)
    backend.snapshots.changed_since_latest(world.project)
    backend.snapshots.content(snapshot.id)
    backend.projects.stats(world.project)
    backend.reviews.latest_reviews(world.project)
    refused: list[Callable[[], object]] = [
        lambda: backend.reviews.add_review(world.g4, "misschien"),
        lambda: backend.reviews.add_review(987_654, "approved"),
        lambda: backend.reviews.add_issue(world.g4, "style", "low", " \n "),
        lambda: backend.reviews.add_issue(987_654, "style", "low", "x"),
        lambda: backend.reviews.add_issue(world.g4, "style", "low", "x", compared_image_id=world.g4),
        lambda: backend.snapshots.create(987_654, "v1"),
        lambda: backend.snapshots.content(987_654),
        lambda: backend.snapshots.get(987_654),
        lambda: backend.snapshots.export_current(987_654),
        lambda: backend.projects.stats(987_654),
        lambda: backend.reviews.list_issues(987_654),
        lambda: backend.reviews.list_issues(world.project, status="alles"),
        lambda: backend.reviews.list_issues(world.project, category="smaak"),
    ]
    for call in refused:
        with pytest.raises(KinderboekError):
            call()
    assert event_count(backend) == count
    assert stored() == state


# ----------------------------------------------------------------------------
# Snapshots: zelfde toestand = zelfde hash, elke wijziging = andere hash
# ----------------------------------------------------------------------------


def test_snapshot_of_an_empty_project_and_summaries_against_a_full_one(backend: Backend, project: Project) -> None:
    empty = backend.snapshots.export_current(project.id)
    assert empty == {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "project": {"id": project.id, "title": project.title, "description": project.description, "status": "draft"},
        "bible": {
            "personalization": None,
            "story": None,
            "style": None,
            "characters": [],
            "locations": [],
            "objects": [],
        },
        "scenes": [],
        "prompts": [],
        "images": [],
        "reviews": [],
        "issues": [],
    }
    assert backend.snapshots.changed_since_latest(project.id)  # nog geen snapshot
    snapshot = backend.snapshots.create(project.id)
    assert (snapshot.version_no, snapshot.label, snapshot.note, snapshot.content_hash) == (1, "", "", doc_hash(empty))
    assert backend.snapshots.content(snapshot.id) == empty
    assert not backend.snapshots.changed_since_latest(project.id)
    assert summarize_changes(empty, empty) == []

    full = backend.snapshots.export_current(build_world(backend).project)
    filled_in = summarize_changes(empty, full)
    emptied = summarize_changes(full, empty)
    assert all(isinstance(line, str) and line.strip() for line in filled_in + emptied)
    for expected in (
        "Personalisatie ingevuld (versie 1)",
        "Personage toegevoegd: Mila",
        "Scène toegevoegd: De lamp",
        "4 nieuwe beoordeling(en)",
    ):
        assert expected in filled_in
    for expected in (
        "Illustratiestijl verdwenen",
        "Locatie verwijderd of gearchiveerd: Slaapkamer",
        "Prompt verwijderd of gearchiveerd: Stijl",
    ):
        assert expected in emptied
    assert sum(line.startswith("Afbeelding toegevoegd") for line in filled_in) == 6
    assert sum(line.startswith("Fout verwijderd of gearchiveerd") for line in emptied) == 4


@pytest.mark.xfail(
    strict=True,
    raises=ValidationError,
    reason=(
        "VERWACHTING ACHTERHAALD (514ce39): leeftijd '6.5' is geen geldige invoer meer (geen tekst, alleen hele"
        " getallen). Dezelfde bewering met een geldige leeftijd:"
        " test_same_state_gives_the_same_hash_whoever_asks_and_however_it_was_written_with_a_valid_age"
    ),
)
def test_same_state_gives_the_same_hash_whoever_asks_and_however_it_was_written(
    backend: Backend, world: SimpleNamespace, data_dir: Path
) -> None:
    # Lastige inhoud: regeleinden, aanhalingstekens, emoji, niet-Latijns schrift, een NUL-teken en een kommagetal.
    tricky = 'Mila zegt: "Hé, ster!" ✨\n\tТам, 那里 \u2028 a\x00b \\n'
    backend.scenes.update(world.s3, "Opa komt", tricky, "", [world.opa])
    backend.bible.save_singleton(world.project, "personalization", {"child_first_name": "Mila", "child_age": "6.5"})
    backend.reviews.add_review(world.g4, "approved", notes=tricky, reviewer="Zoë")
    backend.images.set_entities(world.r1, [world.opa, world.mila])

    first = backend.snapshots.create(world.project, "v1")
    document = backend.snapshots.content(first.id)
    assert document["scenes"][2]["story_text"] == tricky
    assert document["bible"]["personalization"]["data"]["child_age"] == 6.5
    assert first.content_hash == doc_hash(document)  # de hash bewijst de inhoud, ook na teruglezen
    assert document == backend.snapshots.export_current(world.project)
    assert not backend.snapshots.changed_since_latest(world.project)

    # Dezelfde toestand nog eens opschrijven in een andere volgorde is geen wijziging.
    backend.images.set_entities(world.r1, [world.mila, world.opa, world.mila])
    backend.scenes.update(
        world.s1, "Wakker worden", "Mila opent haar ogen en gaapt.", "Ochtendlicht", [world.room, world.mila]
    )
    backend.images.update_provenance(
        world.g1,
        scene_id=world.s1,
        prompt_version_id=world.pa_v1,
        generator=" handmatig ",
        generation_settings={"seed": 7},
    )
    backend.scenes.reorder(world.project, [world.s1, world.s2, world.s3])
    assert not backend.snapshots.changed_since_latest(world.project)

    # Een vers Backend-object op dezelfde datamap ziet exact hetzelfde document en dezelfde hash.
    reopened = Backend(data_dir)
    assert reopened.snapshots.export_current(world.project) == document
    assert not reopened.snapshots.changed_since_latest(world.project)
    second = reopened.snapshots.create(world.project, "v2 - zelfde inhoud")
    assert (second.version_no, second.content_hash) == (2, first.content_hash)
    assert backend.snapshots.list(world.project) == [second, first]
    assert backend.snapshots.get(first.id) == first


# Ronde 1 (514ce39): een getalveld neemt alleen hele getallen aan en geen tekst ("6.5" is dus twee keer
# ongeldig). Een kommagetal kan daardoor nergens meer in de Story Bible staan: dat deel van de "lastige
# inhoud" vervalt. De rest van de bewering blijft staan, en "hoe het geschreven is" geldt nu ook voor het
# getal: Decimal("6"), 6.0 en 6 zijn dezelfde toestand.
def test_same_state_gives_the_same_hash_whoever_asks_and_however_it_was_written_with_a_valid_age(
    backend: Backend, world: SimpleNamespace, data_dir: Path
) -> None:
    # Lastige inhoud: regeleinden, aanhalingstekens, emoji, niet-Latijns schrift en een NUL-teken.
    tricky = 'Mila zegt: "Hé, ster!" ✨\n\tТам, 那里 \u2028 a\x00b \\n'
    backend.scenes.update(world.s3, "Opa komt", tricky, "", [world.opa])
    backend.bible.save_singleton(
        world.project, "personalization", {"child_first_name": "Mila", "child_age": Decimal("6")}
    )
    backend.reviews.add_review(world.g4, "approved", notes=tricky, reviewer="Zoë")
    backend.images.set_entities(world.r1, [world.opa, world.mila])

    first = backend.snapshots.create(world.project, "v1")
    document = backend.snapshots.content(first.id)
    assert document["scenes"][2]["story_text"] == tricky
    child_age = document["bible"]["personalization"]["data"]["child_age"]
    assert (child_age, type(child_age)) == (6, int)
    assert first.content_hash == doc_hash(document)  # de hash bewijst de inhoud, ook na teruglezen
    assert document == backend.snapshots.export_current(world.project)
    assert not backend.snapshots.changed_since_latest(world.project)

    # Dezelfde toestand nog eens opschrijven in een andere volgorde of spelling is geen wijziging.
    backend.bible.save_singleton(world.project, "personalization", {"child_age": 6.0, "child_first_name": " Mila "})
    backend.images.set_entities(world.r1, [world.mila, world.opa, world.mila])
    backend.scenes.update(
        world.s1, "Wakker worden", "Mila opent haar ogen en gaapt.", "Ochtendlicht", [world.room, world.mila]
    )
    backend.images.update_provenance(
        world.g1,
        scene_id=world.s1,
        prompt_version_id=world.pa_v1,
        generator=" handmatig ",
        generation_settings={"seed": 7},
    )
    backend.scenes.reorder(world.project, [world.s1, world.s2, world.s3])
    assert not backend.snapshots.changed_since_latest(world.project)

    # Een vers Backend-object op dezelfde datamap ziet exact hetzelfde document en dezelfde hash.
    reopened = Backend(data_dir)
    assert reopened.snapshots.export_current(world.project) == document
    assert not reopened.snapshots.changed_since_latest(world.project)
    second = reopened.snapshots.create(world.project, "v2 - zelfde inhoud")
    assert (second.version_no, second.content_hash) == (2, first.content_hash)
    assert backend.snapshots.list(world.project) == [second, first]
    assert backend.snapshots.get(first.id) == first


CHANGES: dict[str, Callable[[Backend, SimpleNamespace], object]] = {
    "project-title": lambda b, w: b.projects.update(w.project, title="Mila en de maan"),
    "project-description": lambda b, w: b.projects.update(w.project, description="Nieuwe omschrijving"),
    "project-status": lambda b, w: b.projects.update(w.project, status="in_review"),
    # Ronde 1 (514ce39): vanuit 'concept' mag alleen 'in productie' (zie STATUS_ROUTE_REFUSED hieronder).
    "project-status-start": lambda b, w: b.projects.update(w.project, status="in_production"),
    "singleton-edit": lambda b, w: b.bible.save_singleton(w.project, "style", {"medium": "gouache"}),
    "entity-create": lambda b, w: b.bible.create_entity(w.project, "object", "Knuffelkonijn"),
    "entity-edit": lambda b, w: b.bible.update_entity(w.opa, "Opa Jan", {"hair": "grijs"}),
    "entity-rename": lambda b, w: b.bible.update_entity(w.opa, "Opa Johannes", {}),
    "entity-restore": lambda b, w: b.bible.restore(w.mila, 1),
    "entity-archive": lambda b, w: b.bible.set_archived(w.opa, True),
    "entity-unarchive": lambda b, w: b.bible.set_archived(w.old_hat, False),
    "scene-create": lambda b, w: b.scenes.create(w.project, "Slapen"),
    "scene-edit": lambda b, w: b.scenes.update(w.s3, "Opa komt", "Opa klopt aan.", "", [w.opa]),
    "scene-relink": lambda b, w: b.scenes.update(w.s3, "Opa komt", "", "", [w.opa, w.room]),
    "scene-restore": lambda b, w: b.scenes.restore(w.s1, 1),
    "scene-move": lambda b, w: b.scenes.move(w.s1, 1),
    "scene-reorder": lambda b, w: b.scenes.reorder(w.project, [w.s3, w.s2, w.s1]),
    "scene-archive": lambda b, w: b.scenes.set_archived(w.s3, True),
    "prompt-create": lambda b, w: b.prompts.create(w.project, "Nieuw", "tekst"),
    "prompt-add-version": lambda b, w: b.prompts.add_version(w.pb, "Zachte aquarel, warm licht"),
    "prompt-approve-other": lambda b, w: b.prompts.set_status(w.pa_v2, "approved"),
    "prompt-reject": lambda b, w: b.prompts.set_status(w.pa_v2, "rejected"),
    "prompt-rename": lambda b, w: b.prompts.update_details(w.pb, name="Stijlprompt", purpose="style", scene_id=None),
    "prompt-purpose": lambda b, w: b.prompts.update_details(w.pb, name="Stijl", purpose="other", scene_id=None),
    "prompt-scene": lambda b, w: b.prompts.update_details(w.pb, name="Stijl", purpose="style", scene_id=w.s2),
    "prompt-archive": lambda b, w: b.prompts.set_archived(w.pb, True),
    "image-import-reference": lambda b, w: b.images.import_reference(w.project, png_bytes("white"), entity_ids=[w.opa]),
    "image-import-generated": lambda b, w: b.images.import_generated(w.project, png_bytes("pink"), scene_id=w.s3),
    "image-reuse-as-reference": lambda b, w: b.images.add_reference_from(w.g1, [w.mila]),
    "image-title": lambda b, w: b.images.update_details(w.g2, title="Poging 2", notes=""),
    "image-notes": lambda b, w: b.images.update_details(w.g2, title="", notes="te donker"),
    "image-links": lambda b, w: b.images.set_entities(w.r1, [w.mila, w.opa]),
    "image-move-scene": lambda b, w: b.images.update_provenance(
        w.g4, scene_id=w.s3, prompt_version_id=None, generator="", generation_settings=None
    ),
    "image-prompt-version": lambda b, w: b.images.update_provenance(
        w.g4, scene_id=None, prompt_version_id=w.pa_v2, generator="", generation_settings=None
    ),
    "image-generator": lambda b, w: b.images.update_provenance(
        w.g4, scene_id=None, prompt_version_id=None, generator="handmatig", generation_settings={"seed": "9"}
    ),
    "image-status": lambda b, w: b.images.set_status(w.g2, "selected"),
    "image-archive": lambda b, w: b.images.set_archived(w.g3, True),
    "image-unarchive": lambda b, w: b.images.set_archived(w.g_old, False),
    "review-add": lambda b, w: b.reviews.add_review(w.g4, "approved"),
    "issue-add": lambda b, w: b.reviews.add_issue(w.g4, "artifact", "low", "Zes vingers"),
    "issue-status": lambda b, w: b.reviews.set_issue_status(w.i1, "withdrawn"),
    "issue-note": lambda b, w: b.reviews.set_issue_status(
        w.i3, "resolved", resolution_note="Andere toelichting", resolved_in_image_id=w.g2
    ),
    "issue-evidence": lambda b, w: b.reviews.set_issue_status(
        w.i3, "resolved", resolution_note="Opnieuw gegenereerd", resolved_in_image_id=w.g1
    ),
}

#: Wijzigingen die de hash wél veranderen, maar waarover ``summarize_changes(oud, nieuw)`` niets meldt
#: (zie ``test_a_summary_is_never_empty_when_the_documents_differ``).
UNREPORTED_CHANGES = {
    "prompt-purpose",
    "prompt-scene",
    "image-title",
    "image-notes",
    "image-prompt-version",
    "image-generator",
    "issue-note",
    "issue-evidence",
}
#: In de omgekeerde richting (nieuw, oud) komen daar verdwenen beoordelingen en promptversies bij.
UNREPORTED_WHEN_REVERSED = UNREPORTED_CHANGES | {"review-add", "prompt-add-version"}


#: Ronde 1 (514ce39) legde de projectstatussen vast (taxonomy.PROJECT_STATUS_TRANSITIONS): vanuit 'concept'
#: kan alleen 'in productie'. "project-status" (concept -> in beoordeling) wordt daarom geweigerd; dezelfde
#: bewering met de overgang die wel mag, staat onder "project-status-start".
STATUS_ROUTE_REFUSED = pytest.mark.xfail(
    strict=True,
    raises=ValidationError,
    reason=(
        "VERWACHTING ACHTERHAALD (514ce39): concept -> in beoordeling is geen toegestane overgang meer"
        " (taxonomy.PROJECT_STATUS_TRANSITIONS). Dezelfde bewering met concept -> in productie: project-status-start"
    ),
)


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(change, marks=STATUS_ROUTE_REFUSED) if change == "project-status" else change
        for change in sorted(CHANGES)
    ],
)
def test_every_real_change_flips_changed_since_latest_and_leaves_the_snapshot_alone(
    backend: Backend, world: SimpleNamespace, change: str
) -> None:
    snapshot = backend.snapshots.create(world.project, "voor de wijziging")
    frozen = backend.snapshots.content(snapshot.id)
    assert not backend.snapshots.changed_since_latest(world.project)
    events_before = event_count(backend)

    CHANGES[change](backend, world)

    assert event_count(backend) == events_before + 1  # het was een echte wijziging
    assert backend.snapshots.changed_since_latest(world.project)
    current = backend.snapshots.export_current(world.project)
    assert doc_hash(current) != snapshot.content_hash
    # De vastgelegde snapshot is niet meeveranderd.
    assert backend.snapshots.content(snapshot.id) == frozen
    assert backend.snapshots.get(snapshot.id) == snapshot and doc_hash(frozen) == snapshot.content_hash
    # Een nieuwe snapshot legt de nieuwe toestand vast, naast de oude.
    newer = backend.snapshots.create(world.project, "na de wijziging")
    assert (newer.version_no, newer.content_hash) == (2, doc_hash(current))
    assert not backend.snapshots.changed_since_latest(world.project)
    assert backend.snapshots.content(snapshot.id) == frozen

    # De samenvatting in gewone taal noemt de wijziging, in beide richtingen (bekende gaten: zie de xfail-test).
    if change not in UNREPORTED_CHANGES:
        assert summarize_changes(frozen, current) != []
    if change not in UNREPORTED_WHEN_REVERSED:
        assert summarize_changes(current, frozen) != []


def test_no_ops_refusals_and_invisible_bookkeeping_do_not_flip_changed_since_latest(
    backend: Backend, world: SimpleNamespace
) -> None:
    snapshot = backend.snapshots.create(world.project, "v1")
    events_before = event_count(backend)

    no_ops: list[Callable[[], object]] = [
        lambda: backend.projects.update(world.project, title="  Mila en  de verdwenen ster ", status="draft"),
        lambda: backend.projects.update(world.project),
        lambda: backend.bible.save_singleton(world.project, "style", {"medium": " aquarel "}),
        lambda: backend.bible.update_entity(world.opa, "Opa  Jan", {"hair": "  "}),
        lambda: backend.bible.restore(world.mila, 2),
        lambda: backend.bible.set_archived(world.old_hat, True),
        lambda: backend.scenes.update(world.s3, "Opa komt", " ", "", [world.opa, world.opa]),
        lambda: backend.scenes.restore(world.s1, 2),
        lambda: backend.scenes.move(world.s1, -5),
        lambda: backend.scenes.move(world.s3, 99),
        lambda: backend.scenes.move(world.s2, 0),
        lambda: backend.scenes.reorder(world.project, [world.s1, world.s2, world.s3]),
        lambda: backend.scenes.set_archived(world.s1, False),
        lambda: backend.prompts.set_status(world.pa_v1, "approved"),
        lambda: backend.prompts.update_details(world.pb, name=" Stijl ", purpose="style", scene_id=None),
        lambda: backend.prompts.set_archived(world.pa, False),
        lambda: backend.images.update_details(world.r1, title=" Mila referentie ", notes=""),
        lambda: backend.images.set_entities(world.r1, [world.mila, world.mila]),
        lambda: backend.images.set_status(world.g1, "selected"),
        lambda: backend.images.set_archived(world.g_old, True),
        lambda: backend.reviews.set_issue_status(world.i1, "open"),
        lambda: backend.reviews.set_issue_status(
            world.i3, "resolved", resolution_note=" Opnieuw gegenereerd\n", resolved_in_image_id=world.g2
        ),
        lambda: backend.settings.set("reviewer", "Anna"),
    ]
    for index, call in enumerate(no_ops):
        call()
        assert event_count(backend) == events_before, f"no-op {index} schreef een logregel"
        assert not backend.snapshots.changed_since_latest(world.project), f"no-op {index}"

    refused: list[Callable[[], object]] = [
        lambda: backend.prompts.add_version(world.pb, "Zachte aquarel"),  # identiek aan de vorige versie
        lambda: backend.reviews.add_review(world.g1, "approved", scores={"style": 9}),
        lambda: backend.reviews.add_issue(world.g1, "style", "low", ""),
        lambda: backend.images.set_status(world.g4, "selected"),  # geen scène
        lambda: backend.scenes.reorder(world.project, [world.s1, world.s2]),
        lambda: backend.images.import_generated(world.project, png_bytes("blue"), scene_id=world.s1),  # dubbel bestand
    ]
    for call in refused:
        with pytest.raises(ValidationError):
            call()
    assert event_count(backend) == events_before
    assert not backend.snapshots.changed_since_latest(world.project)
    assert backend.snapshots.export_current(world.project) == backend.snapshots.content(snapshot.id)

    # Nog een snapshot maken verandert de Story Bible zelf niet.
    assert backend.snapshots.create(world.project, "v2").content_hash == snapshot.content_hash
    assert not backend.snapshots.changed_since_latest(world.project)


def test_snapshots_stay_frozen_through_a_storm_of_later_edits(backend: Backend, data_dir: Path) -> None:
    world = build_world(backend)
    rng, serial = random.Random(8), itertools.count(1)
    taken: list[tuple[object, dict]] = []
    for step in range(70):
        random_step(backend, world.project, rng, serial)
        if step % 7 == 0:
            expected = backend.snapshots.export_current(world.project)
            snapshot = backend.snapshots.create(world.project, f"tussenstand {step}")
            assert snapshot.content_hash == doc_hash(expected)
            assert not backend.snapshots.changed_since_latest(world.project)
            taken.append((snapshot, expected))
    given(len({snapshot.content_hash for snapshot, _ in taken}) > 5, "de storm moet de toestand echt veranderen")

    for source in (backend, Backend(data_dir)):  # ook na een "herstart"
        listed = source.snapshots.list(world.project)
        assert [snapshot.version_no for snapshot in listed] == list(range(len(listed), 0, -1))
        assert len({snapshot.id for snapshot in listed}) == len(listed) >= len(taken)
        for snapshot, expected in taken:
            assert source.snapshots.get(snapshot.id) == snapshot and snapshot in listed
            content = source.snapshots.content(snapshot.id)
            assert content == expected
            assert doc_hash(content) == snapshot.content_hash
        assert source.projects.stats(world.project).snapshots == len(listed)
    # Elk teruggegeven document is een eigen kopie: eraan sleutelen raakt de opslag niet.
    snapshot, expected = taken[0]
    backend.snapshots.content(snapshot.id)["project"]["title"] = "gesloopt"
    assert backend.snapshots.content(snapshot.id) == expected


def test_concurrent_feedback_and_snapshots_through_separate_backends_stay_consistent(
    backend: Backend, world: SimpleNamespace, data_dir: Path
) -> None:
    """Vier "gebruikers" met elk een eigen Backend op dezelfde datamap schrijven tegelijk."""
    rounds, workers = 6, 4
    statuses = sorted(ISSUE_STATUSES)
    failures: list[BaseException] = []
    start = threading.Barrier(workers)

    def work(worker: int) -> None:
        own = Backend(data_dir)
        try:
            start.wait(timeout=10)
            for round_no in range(rounds):
                own.snapshots.create(world.project, f"gebruiker {worker}, ronde {round_no}")
                own.reviews.add_review(world.g1, "approved", notes=f"{worker}-{round_no}", reviewer=f"gebruiker {worker}")
                own.reviews.set_issue_status(
                    world.i1, statuses[(worker + round_no) % 4], resolution_note=f"{worker}-{round_no}"
                )
        except BaseException as error:  # noqa: BLE001 - alles wat misgaat moet de test laten falen
            failures.append(error)

    reviews_before = len(backend.reviews.list_reviews(world.g1))
    threads = [threading.Thread(target=work, args=(worker,)) for worker in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert failures == [] and not any(thread.is_alive() for thread in threads)

    # Snapshots zijn doorlopend genummerd en elke hash klopt met de vastgelegde inhoud.
    snapshots = backend.snapshots.list(world.project)
    assert [snapshot.version_no for snapshot in snapshots] == list(range(rounds * workers, 0, -1))
    assert all(doc_hash(backend.snapshots.content(snapshot.id)) == snapshot.content_hash for snapshot in snapshots)
    # Geen beoordeling is verloren gegaan of dubbel opgeslagen.
    notes = [review.notes for review in backend.reviews.list_reviews(world.g1)][: rounds * workers]
    assert sorted(notes) == sorted(f"{worker}-{round_no}" for worker in range(workers) for round_no in range(rounds))
    assert len(backend.reviews.list_reviews(world.g1)) == reviews_before + rounds * workers
    # Het logboek van de fout is een sluitende keten: elke 'oud' is de 'nieuw' van de vorige wijziging.
    events = backend.projects.events(world.project, limit=10_000)
    chain = [e for e in reversed(events) if e.action == "issue.status_changed" and e.subject_id == world.i1]
    assert chain[0].details["old"] == "open"
    assert all(earlier.details["new"] == later.details["old"] for earlier, later in zip(chain, chain[1:]))
    final = backend.reviews.get_issue(world.i1)
    assert (final.status, final.resolution_note) == (chain[-1].details["new"], chain[-1].details["resolution_note"])
    assert [event.occurred_at for event in events] == sorted((event.occurred_at for event in events), reverse=True)
    assert backend.check_integrity() == []


def test_an_archived_project_keeps_its_bible_and_can_still_be_snapshotted(
    backend: Backend, world: SimpleNamespace
) -> None:
    before = backend.snapshots.create(world.project, "voor het archiveren")
    archived = backend.projects.set_archived(world.project, True)
    assert archived.is_archived

    # Archiveren van het project is geen wijziging van de Story Bible zelf.
    assert backend.snapshots.export_current(world.project) == backend.snapshots.content(before.id)
    assert not backend.snapshots.changed_since_latest(world.project)
    after = backend.snapshots.create(world.project, "in het archief")
    assert (after.version_no, after.content_hash) == (2, before.content_hash)
    assert backend.snapshots.list(world.project) == [after, before]
    assert backend.projects.stats(world.project).snapshots == 2
    newest_two = backend.projects.events(world.project, limit=2)
    assert [event.action for event in newest_two] == ["snapshot.created", "project.archived"]


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="BUG: het 'zelfstandige' snapshot-document verwijst na archiveren naar dingen die er niet in staan",
)
def test_a_snapshot_document_never_points_at_something_it_does_not_contain(
    backend: Backend, world: SimpleNamespace
) -> None:
    """Beoordelingen en fouten van gearchiveerde beelden worden netjes weggelaten; alle andere verwijzingen niet."""
    given(dangling_references(backend.snapshots.export_current(world.project)) == [], "de uitgangssituatie is gesloten")
    backend.bible.set_archived(world.mila, True)  # issue.entity_id, scene.entity_ids, image.entity_ids
    backend.images.set_archived(world.r1, True)  # issue.compared_image_id
    backend.images.set_archived(world.g2, True)  # issue.resolved_in_image_id
    backend.prompts.set_archived(world.pa, True)  # image.prompt_version_id
    backend.scenes.set_archived(world.s2, True)  # image.scene_id

    snapshot = backend.snapshots.create(world.project, "na het opruimen")
    assert dangling_references(backend.snapshots.content(snapshot.id)) == []


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="BUG: een snapshot noemt scene_version_id van een beeld, maar nergens welke scèneversie dat is",
)
def test_a_snapshot_tells_for_which_scene_version_an_image_was_made(backend: Backend, world: SimpleNamespace) -> None:
    """g1 is gemaakt voor versie 1 van scène 1; de scène staat nu op versie 2. Dat moet het document zelf vertellen."""
    image = backend.images.get(world.g1)
    made_for = next(version for version in backend.scenes.history(world.s1) if version.id == image.scene_version_id)
    given(made_for.version_no == 1, "g1 is gemaakt voor versie 1 van de scène")
    given(backend.scenes.get(world.s1).version_no == 2, "de scène staat inmiddels op versie 2")

    document = backend.snapshots.export_current(world.project)
    exported_image = next(item for item in document["images"] if item["id"] == world.g1)
    exported_scene = next(item for item in document["scenes"] if item["id"] == world.s1)
    given(exported_image["scene_version_id"] == image.scene_version_id, "het document noemt het interne versie-id")

    # Elke vorm is goed: het versienummer bij het beeld, of een lijst versies (met id) bij de scène.
    known_version_ids = {version.get("id") for version in exported_scene.get("versions", [])}
    if exported_scene.get("version_id") is not None:
        known_version_ids.add(exported_scene["version_id"])
    assert exported_image.get("scene_version_no") == 1 or exported_image["scene_version_id"] in known_version_ids


# ----------------------------------------------------------------------------
# summarize_changes: loopt nooit vast en verzwijgt niets
# ----------------------------------------------------------------------------

#: Soorten bewerkingen uit ``random_step`` waarvan (een deel van) het effect niet in de samenvatting komt.
FORWARD_GAP_OPERATIONS = {
    "image.update_details",
    "image.update_provenance",
    "issue.set_status",
    "prompt.update_details",
}
BACKWARD_GAP_OPERATIONS = FORWARD_GAP_OPERATIONS | {"prompt.add_version", "review.add"}


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_summarize_changes_never_crashes_and_only_has_the_known_gaps(backend: Backend, seed: int) -> None:
    rng, serial = random.Random(seed), itertools.count(1)
    project_id = backend.projects.create("Boek").id
    empty = backend.snapshots.export_current(project_id)
    documents = [empty]
    for step in range(80):
        before = documents[-1]
        name = random_step(backend, project_id, rng, serial)
        after = backend.snapshots.export_current(project_id)
        forward, backward = summarize_changes(before, after), summarize_changes(after, before)
        assert all(isinstance(line, str) and line.strip() for line in forward + backward)
        if doc_hash(before) == doc_hash(after):
            assert forward == [] and backward == [], (seed, step, name)  # geen spookwijzigingen
        else:
            assert forward or name in FORWARD_GAP_OPERATIONS, f"{name} wordt verzwegen (seed {seed}, stap {step})"
            assert backward or name in BACKWARD_GAP_OPERATIONS, f"{name} omgekeerd (seed {seed}, stap {step})"
        documents.append(after)

    # Willekeurige paren, ver uit elkaar, in beide richtingen, en elk document tegen een leeg project.
    given(len({doc_hash(document) for document in documents}) > 30, "de reeks levert veel verschillende toestanden op")
    for old, new in itertools.product(documents[::9], documents[::7]):
        lines = summarize_changes(old, new)
        assert all(isinstance(line, str) and line.strip() for line in lines)
        if doc_hash(old) == doc_hash(new):
            assert lines == []
    for document in documents[::5]:
        assert summarize_changes(document, document) == []
        summarize_changes(empty, document)
        summarize_changes(document, empty)

    # Ook de vastgelegde snapshots zelf (teruggelezen uit de database) zijn onderling te vergelijken.
    contents = [backend.snapshots.content(snapshot.id) for snapshot in backend.snapshots.list(project_id)]
    for old, new in itertools.permutations(contents[:6], 2):
        summarize_changes(old, new)


@pytest.mark.parametrize(
    ("change", "reversed_order"),
    [*((change, False) for change in sorted(UNREPORTED_CHANGES)), ("review-add", True), ("prompt-add-version", True)],
)
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="BUG: summarize_changes meldt niets terwijl de documenten (en dus de hashes) verschillen",
)
def test_a_summary_is_never_empty_when_the_documents_differ(
    backend: Backend, world: SimpleNamespace, change: str, reversed_order: bool
) -> None:
    old = backend.snapshots.export_current(world.project)
    events_before = event_count(backend)
    CHANGES[change](backend, world)
    new = backend.snapshots.export_current(world.project)
    given(event_count(backend) == events_before + 1, "de wijziging is echt uitgevoerd")
    given(doc_hash(old) != doc_hash(new), "de wijziging is zichtbaar in het document")

    summary = summarize_changes(new, old) if reversed_order else summarize_changes(old, new)
    assert summary != [], f"{change}: de documenten verschillen, maar de samenvatting is leeg"


def test_summary_names_reordering_archiving_relinking_and_superseding(backend: Backend, world: SimpleNamespace) -> None:
    old = backend.snapshots.export_current(world.project)
    backend.scenes.reorder(world.project, [world.s3, world.s1, world.s2])
    backend.scenes.set_archived(world.s2, True)
    backend.bible.set_archived(world.lamp, True)
    backend.bible.set_archived(world.old_hat, False)
    backend.bible.update_entity(world.opa, "Opa Johannes", {})
    backend.prompts.set_status(world.pa_v2, "approved")  # vervangt versie 1
    backend.prompts.update_details(world.pb, name="Stijlprompt", purpose="style", scene_id=None)
    backend.images.set_entities(world.r2, [])
    backend.images.update_provenance(
        world.g4, scene_id=world.s3, prompt_version_id=None, generator="", generation_settings=None
    )
    backend.images.set_status(world.g2, "selected")  # g1 wordt daardoor weer kandidaat
    backend.images.set_archived(world.g3, True)  # neemt fout i3 mee uit het document
    backend.reviews.set_issue_status(world.i4, "open", resolution_note="Bewust zo")  # alleen de status wijzigt
    backend.projects.update(world.project, title="Mila en de maan", description="")
    new = backend.snapshots.export_current(world.project)

    summary = summarize_changes(old, new)
    for expected in (
        "Project – titel gewijzigd: “Mila en de verdwenen ster” → “Mila en de maan”",
        "Project – omschrijving gewijzigd: “Fictief testproject” → “”",
        "Personage Opa Johannes: versie 1 → 2 (heette “Opa Jan”)",
        "Object verwijderd of gearchiveerd: Sterrenlamp",
        "Object toegevoegd: Oude hoed",
        "Scène verwijderd of gearchiveerd: De lamp",
        "Scène Opa komt: plaats 3 → 1",
        "Scène Wakker worden: plaats 1 → 2",
        "Prompt Scène 1: versie 1: Goedgekeurd voor productie → Vervangen",
        "Prompt Scène 1: versie 2: Experimenteel → Goedgekeurd voor productie",
        "Prompt Stijlprompt: heette “Stijl”",
        f"Afbeelding #{world.r2}: koppelingen met de Story Bible gewijzigd",
        f"Afbeelding #{world.g4}: gekoppeld aan een andere scène",
        f"Afbeelding #{world.g1}: Gekozen voor het boek → Kandidaat",
        f"Afbeelding #{world.g2}: Kandidaat → Gekozen voor het boek",
        f"Afbeelding verwijderd of gearchiveerd: #{world.g3}",
        f"Fout verwijderd of gearchiveerd: #{world.i3} (Lamp ontbreekt)",
        f"Fout #{world.i4} (Te donker): Geaccepteerd → Open",
    ):
        assert expected in summary, expected
    assert len(summary) == len(set(summary)) == 18  # niets dubbel en niets verzonnen
    assert summarize_changes(new, new) == []


# ----------------------------------------------------------------------------
# diffing: versies als tekst
# ----------------------------------------------------------------------------


def test_text_helpers_cope_with_unusual_data() -> None:
    # Bekende velden in de volgorde van de woordenlijst, onbekende daarna op alfabet; meerregelige tekst springt in.
    data = {"zzz": "regel 1\nregel 2", "notes": "n", "aaa": 3, "hair": "bruin", "role": "Dier"}
    text = diffing.entity_text("character", "Mila", data)
    assert text.split("\n") == [
        "Naam: Mila",
        "Rol: Dier",
        "Haar: bruin",
        "Notities: n",
        "aaa: 3",
        "zzz:",
        "  regel 1",
        "  regel 2",
    ]
    # De volgorde waarin de velden zijn aangeleverd doet er niet toe.
    assert diffing.entity_text("character", "Mila", dict(reversed(list(data.items())))) == text

    # Een soort die de woordenlijst niet (meer) kent, lege data en lege waarden lopen niet vast.
    assert diffing.entity_text("draak", "Smaug", {"b": 0, "a": ""}).split("\n") == ["Naam: Smaug", "a: -", "b: 0"]
    assert diffing.entity_text("character", "Mila", {}) == "Naam: Mila"
    assert diffing.entity_text("", "", {}) == "Naam: "
    # None komt via de API nooit in de data, maar oude of handgemaakte data mag de weergave niet laten vastlopen.
    with_none = diffing.entity_text("character", "Mila", {"hair": None, "onbekend": None}).split("\n")
    assert len(with_none) == 3 and with_none[0] == "Naam: Mila" and with_none[1].startswith("Haar: ")

    scene = diffing.scene_text("Titel", "een\n\ntwee", "", ["opa", "Mila", "Zus", "mila"])
    assert scene.split("\n") == [
        "Titel: Titel",
        "Verhaaltekst:",
        "  een",
        "  ",
        "  twee",
        "Illustratie: -",
        "Komt voor: Mila, mila, opa, Zus",
    ]
    empty_scene = diffing.scene_text("T", "", "", [])
    assert empty_scene.split("\n") == ["Titel: T", "Verhaaltekst: -", "Illustratie: -", "Komt voor: -"]

    assert diffing.unified_diff(text, text) == ""
    assert diffing.unified_diff("", "") == ""
    diff = diffing.unified_diff("a\nb\nc", "a\nB\nc", "versie 1", "versie 2").split("\n")
    assert diff[:2] == ["--- versie 1", "+++ versie 2"] and "-b" in diff and "+B" in diff

    assert diffing.pretty_json({"b": [1, {"z": None, "a": "é✨"}], "a": {}}) == (
        '{\n  "a": {},\n  "b": [\n    1,\n    {\n      "a": "é✨",\n      "z": null\n    }\n  ]\n}'
    )


def test_diff_between_real_versions_shows_exactly_what_changed(backend: Backend, world: SimpleNamespace) -> None:
    newest, oldest = backend.bible.history(world.mila)
    entity_diff = diffing.unified_diff(
        diffing.entity_text("character", oldest.name, oldest.data),
        diffing.entity_text("character", newest.name, newest.data),
    )
    changed = [line for line in entity_diff.split("\n")[2:] if line.startswith(("+", "-"))]
    assert changed == ["+Haar: bruine krullen"]

    new_scene, old_scene = backend.scenes.history(world.s1)
    names = {entity.id: entity.name for entity in backend.bible.list_entities(world.project)}

    def text_of(version: object) -> str:
        return diffing.scene_text(
            version.title, version.story_text, version.illustration_brief, [names[i] for i in version.entity_ids]
        )

    scene_diff = diffing.unified_diff(text_of(old_scene), text_of(new_scene))
    changed = [line for line in scene_diff.split("\n")[2:] if line.startswith(("+", "-"))]
    assert changed == ["-Verhaaltekst: Mila opent haar ogen.", "+Verhaaltekst: Mila opent haar ogen en gaapt."]

    second, first = backend.prompts.versions(world.pa)
    prompt_diff = diffing.unified_diff(diffing.prompt_text(first), diffing.prompt_text(second))
    changed = [line for line in prompt_diff.split("\n")[2:] if line.startswith(("+", "-"))]
    assert changed == [
        "-Status: Goedgekeurd voor productie",
        "-Prompt: Een meisje wordt wakker",
        "+Status: Experimenteel",
        "+Prompt: Een meisje met krullen wordt wakker",
        "-Model: model-x",
        "-Instelling seed: 1",
        "+Model: -",
    ]
    for version in (first, second):
        assert diffing.unified_diff(diffing.prompt_text(version), diffing.prompt_text(version)) == ""


@pytest.mark.parametrize("subject", ["scene-story-text", "prompt-model", "prompt-negative-text"])
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="BUG: een leeg veld wordt als '-' getoond; een versie met de waarde '-' geeft dezelfde tekst en een lege diff",
)
def test_two_different_versions_never_render_to_the_same_text(
    backend: Backend, world: SimpleNamespace, subject: str
) -> None:
    """``unified_diff`` belooft: "lege tekst betekent: geen verschillen". Deze versies verschillen wél."""
    if subject == "scene-story-text":
        updated = backend.scenes.update(world.s3, "Opa komt", "-", "", [world.opa])  # was leeg
        given(updated.version_no == 2, "de kern ziet '-' als een echte wijziging en bewaart een nieuwe versie")
        new, old = backend.scenes.history(world.s3)
        given(old.story_text != new.story_text, "de versies verschillen")
        texts = [
            diffing.scene_text(version.title, version.story_text, version.illustration_brief, ["Opa Jan"])
            for version in (old, new)
        ]
    else:
        extra = {"model": "-"} if subject == "prompt-model" else {"negative_text": "-"}
        added = backend.prompts.add_version(world.pb, "Zachte aquarel", **extra)  # zelfde tekst, ander model/negatief
        given(added.version_no == 2, "de kern ziet dit als een andere versie")
        new, old = backend.prompts.versions(world.pb)
        given((old.model, old.negative_text) != (new.model, new.negative_text), "de versies verschillen")
        texts = [diffing.prompt_text(version) for version in (old, new)]

    assert diffing.unified_diff(*texts) != ""


# ----------------------------------------------------------------------------
# Rauwe fouten uit de opslaglaag (zelfde oorzaak als in de andere adversariële bestanden: clean_text)
# ----------------------------------------------------------------------------

BAD_TEXT_CALLS: dict[str, Callable[[Backend, SimpleNamespace], object]] = {
    "issue-description-nul": lambda b, w: b.reviews.add_issue(w.g4, "style", "low", "\x00Sjaal is blauw"),
    "issue-description-surrogate": lambda b, w: b.reviews.add_issue(w.g4, "style", "low", "Sjaal \ud83d"),
    "review-notes-surrogate": lambda b, w: b.reviews.add_review(w.g4, "approved", notes="Mooi \ud83d"),
    "review-reviewer-surrogate": lambda b, w: b.reviews.add_review(w.g4, "approved", reviewer="Anna \ud83d"),
    "resolution-note-surrogate": lambda b, w: b.reviews.set_issue_status(w.i1, "wont_fix", resolution_note="ok \ud83d"),
    "snapshot-label-surrogate": lambda b, w: b.snapshots.create(w.project, "v1 \ud83d"),
}


@pytest.mark.parametrize("call", sorted(BAD_TEXT_CALLS))
@pytest.mark.xfail(
    strict=True,
    raises=(sqlite3.IntegrityError, UnicodeEncodeError),
    reason="BUG: tekst met een NUL-teken vooraan of een los surrogaat geeft een rauwe sqlite3-/Unicode-fout",
)
def test_unstorable_text_in_feedback_is_a_clean_input_error(
    backend: Backend, world: SimpleNamespace, call: str
) -> None:
    with pytest.raises(ValidationError):
        BAD_TEXT_CALLS[call](backend, world)


def test_unstorable_text_at_least_leaves_nothing_half_written(backend: Backend, world: SimpleNamespace) -> None:
    """Hoe de fout ook gemeld wordt: er mag geen halve beoordeling, fout, snapshot of logregel achterblijven."""
    state = (
        backend.reviews.project_reviews(world.project),
        backend.reviews.list_issues(world.project),
        backend.snapshots.list(world.project),
        backend.projects.get(world.project),
        event_count(backend),
    )
    for call in BAD_TEXT_CALLS.values():
        with pytest.raises((KinderboekError, sqlite3.Error, UnicodeError)):
            call(backend, world)
    assert (
        backend.reviews.project_reviews(world.project),
        backend.reviews.list_issues(world.project),
        backend.snapshots.list(world.project),
        backend.projects.get(world.project),
        event_count(backend),
    ) == state
    assert backend.check_integrity() == []


def test_unknown_ids_give_clean_errors_or_empty_answers_never_a_crash(backend: Backend, world: SimpleNamespace) -> None:
    must_refuse: list[Callable[[], object]] = [
        lambda: backend.reviews.get_issue(987_654),
        lambda: backend.reviews.add_review(987_654, "approved"),
        lambda: backend.reviews.set_issue_status(987_654, "open"),
        lambda: backend.snapshots.get(987_654),
        lambda: backend.snapshots.content(987_654),
        lambda: backend.snapshots.create(987_654),
        lambda: backend.snapshots.export_current(987_654),
        lambda: backend.projects.stats(987_654),
    ]
    for call in must_refuse:
        with pytest.raises(NotFoundError):
            call()

    # Lijsten over iets dat niet bestaat: een lege lijst of een nette NotFoundError, maar nooit iets anders.
    may_be_empty: list[Callable[[], object]] = [
        lambda: backend.reviews.list_reviews(987_654),
        lambda: backend.reviews.latest_reviews(987_654),
        lambda: backend.reviews.open_issue_counts(987_654),
        lambda: backend.reviews.project_reviews(987_654),
        lambda: backend.reviews.list_issues(987_654),
        lambda: backend.snapshots.list(987_654),
        lambda: backend.projects.events(987_654),
    ]
    for call in may_be_empty:
        try:
            result = call()
        except NotFoundError:
            continue
        assert not result
