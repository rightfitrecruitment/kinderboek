"""Tests voor de documenten van de keten (``core/artifacts.py``, CTX, ontwerp §2.3 en §4.2).

Een document is alleen-toevoegen: opslaan geeft een nieuwe versie, of de nieuwste versie terug als niets
wezenlijks veranderde. Elke weigering is een Nederlandse ``ValidationError`` (of ``NotFoundError`` voor een
project dat niet bestaat) en laat de database zoals hij was: geen rij en geen regel in het logboek. Waar de
database dezelfde regel bewaakt (migratie 0006), staat ook die in de test: eerst de service, dan de database.
"""

from __future__ import annotations

import math
import sqlite3

import pytest
import schema_rows
from schema_rows import RUNNER, TESTER
from step_helpers import finish_run, make_book_review, make_context
from helpers import png_bytes

from kinderboek.core import Backend, Project
from kinderboek.core import artifacts as artifacts_module
from kinderboek.core.artifacts import EVENT_SAVED, ArtifactRecord, ArtifactService, save_in
from kinderboek.core.canonical import sha256_json
from kinderboek.core.errors import KinderboekError, NotFoundError, ValidationError

DECISION = {"kind": "retry", "actor": TESTER, "reason": "Fictieve reden", "cause": "", "data": {}}


@pytest.fixture
def service(backend: Backend) -> ArtifactService:
    return ArtifactService(backend.db)


def chain(backend: Backend, project_id: int, **options: object) -> schema_rows.Chain:
    """Een lopende keten (productie, stap en uitvoering) in het project, via de bouwers van S0."""
    with backend.db.write() as conn:
        return schema_rows.running_chain(conn, project_id, **options)


def end_run(backend: Backend, links: schema_rows.Chain, status: str = "succeeded") -> None:
    """Rond de uitvoering en de stap van een keten af."""
    with backend.db.write() as conn:
        schema_rows.advance(conn, "step_runs", links.run_id, status)
        schema_rows.advance(conn, "production_steps", links.step_id, status)


def end_job(backend: Backend, links: schema_rows.Chain) -> None:
    """Rond de uitvoering af en annuleer de productie, zodat het project een nieuwe kan krijgen."""
    end_run(backend, links)
    with backend.db.write() as conn:
        schema_rows.advance(conn, "production_jobs", links.job_id, "cancelled")


def totals(backend: Backend) -> tuple[int, int]:
    """(aantal documenten, aantal regels in het logboek)."""
    with backend.db.read() as conn:
        return (
            conn.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM events").fetchone()[0],
        )


def saved_events(backend: Backend) -> list[sqlite3.Row]:
    with backend.db.read() as conn:
        return conn.execute("SELECT * FROM events WHERE action = ? ORDER BY id", (EVENT_SAVED,)).fetchall()


def refused(backend: Backend, call, *, match: str | None = None, error: type[Exception] = ValidationError) -> str:
    """Voer ``call`` uit, verwacht een weigering en controleer dat er niets is vastgelegd."""
    before = totals(backend)
    with pytest.raises(error, match=match) as caught:
        call()
    assert totals(backend) == before, "een weigering legt niets vast (geen document, geen logregel)"
    assert not isinstance(caught.value, sqlite3.Error)
    return str(caught.value)


def raw_insert(backend: Backend, project_id: int, kind: str, **columns: object) -> None:
    """Een document met kale SQL, langs de service heen (zoals code die de service omzeilt)."""
    with backend.db.write() as conn:
        schema_rows.artifact(conn, project_id, kind, **columns)


# ----------------------------------------------------------------------------
# Acceptatietests (ontwerp §9, CTX)
# ----------------------------------------------------------------------------


def test_dedup_same_content_and_job(backend: Backend, project: Project, service: ArtifactService) -> None:
    first = chain(backend, project.id)
    content = {"b": 2, "a": [1, "één"]}
    v1 = service.save(project.id, "story_brief", content, basis="simulated", is_mock=True, step_run_id=first.run_id, actor=RUNNER)
    assert (v1.version_no, v1.job_id, v1.step_run_id) == (1, first.job_id, first.run_id)
    before = totals(backend)

    # Zelfde inhoud (andere volgorde van sleutels), basis, nep/echt en productie: dezelfde versie, niets nieuws.
    again = service.save(project.id, "story_brief", {"a": [1, "één"], "b": 2}, basis="simulated", is_mock=True,
                         step_run_id=first.run_id, actor=RUNNER)
    assert again == v1
    assert totals(backend) == before

    # Een volgende uitvoering van dezelfde productie met dezelfde inhoud: ook geen nieuwe versie (de uitvoering
    # telt niet mee, de productie wel).
    end_run(backend, first)
    with backend.db.write() as conn:
        schema_rows.advance(conn, "production_steps", first.step_id, "running")
        second_run = schema_rows.run(conn, first.step_id, job_config_id=first.config_id)
    assert service.save(project.id, "story_brief", content, basis="simulated", is_mock=True, step_run_id=second_run) == v1
    assert totals(backend) == before

    # Een andere basis of een andere nep/echt-waarde is wel een nieuwe versie.
    v2 = service.save(project.id, "story_brief", content, basis="deterministic", is_mock=True, step_run_id=second_run)
    v3 = service.save(project.id, "story_brief", content, basis="deterministic", is_mock=False, job_id=first.job_id)
    assert (v2.version_no, v3.version_no) == (2, 3)
    assert service.save(project.id, "story_brief", content, basis="deterministic", is_mock=False, job_id=first.job_id) == v3

    # Alleen de nieuwste versie telt: A, B, A geeft drie versies.
    v4 = service.save(project.id, "story_brief", {"anders": True}, basis="deterministic", is_mock=False, job_id=first.job_id)
    v5 = service.save(project.id, "story_brief", content, basis="deterministic", is_mock=False, job_id=first.job_id)
    assert (v4.version_no, v5.version_no) == (4, 5)

    # Een andere productie met dezelfde inhoud: een nieuwe versie (zo vindt elke productie haar eigen documenten).
    with backend.db.write() as conn:
        schema_rows.advance(conn, "step_runs", second_run, "succeeded")
        schema_rows.advance(conn, "production_steps", first.step_id, "succeeded")
        schema_rows.advance(conn, "production_jobs", first.job_id, "cancelled")
    other = chain(backend, project.id)
    v6 = service.save(project.id, "story_brief", content, basis="deterministic", is_mock=False, job_id=other.job_id)
    assert (v6.version_no, v6.job_id) == (6, other.job_id)
    # Zonder productie is ook een andere waarde dan "productie X".
    v7 = service.save(project.id, "story_brief", content, basis="deterministic", is_mock=False)
    assert (v7.version_no, v7.job_id) == (7, None)
    assert service.save(project.id, "story_brief", content, basis="deterministic", is_mock=False) == v7

    # Precies één logregel per nieuwe versie, met de gegevens van die versie.
    events = saved_events(backend)
    assert [event["subject_id"] for event in events] == [v.id for v in (v1, v2, v3, v4, v5, v6, v7)]
    assert all(event["subject_type"] == "artifact" and event["project_id"] == project.id for event in events)
    assert '"version_no":6' in events[5]["details"].replace(" ", "")
    assert [v.version_no for v in service.versions(project.id, "story_brief")] == [1, 2, 3, 4, 5, 6, 7]


def test_human_decision_never_deduplicated(backend: Backend, project: Project, service: ArtifactService) -> None:
    links = chain(backend, project.id)
    first = service.save(project.id, "human_decision", DECISION, basis="human", is_mock=False, job_id=links.job_id, actor=TESTER)
    second = service.save(project.id, "human_decision", DECISION, basis="human", is_mock=False, job_id=links.job_id, actor=TESTER)
    # Twee gelijke besluiten zijn twee besluiten.
    assert (first.version_no, second.version_no) == (1, 2)
    assert first.content_sha256 == second.content_sha256 and first.id != second.id
    assert len(saved_events(backend)) == 2
    assert (second.created_by, second.step_run_id, second.job_id) == (TESTER, None, links.job_id)

    # Een gewoon document met basis 'human' wordt wel samengevoegd.
    note = service.save(project.id, "story_brief", {"brief": "fictief"}, basis="human", is_mock=False, actor=TESTER)
    assert service.save(project.id, "story_brief", {"brief": "fictief"}, basis="human", is_mock=False, actor=TESTER) == note

    # De vaste regels van een besluit; telkens zonder dat er iets wordt vastgelegd.
    def decide(**changes: object) -> ArtifactRecord:
        values: dict = {"basis": "human", "is_mock": False, "job_id": links.job_id, "actor": TESTER, **changes}
        return service.save(project.id, "human_decision", DECISION, **values)

    assert "basis 'human'" in refused(backend, lambda: decide(basis="deterministic"))
    assert "productie" in refused(backend, lambda: decide(job_id=None))
    assert "uitvoering" in refused(backend, lambda: decide(step_run_id=links.run_id))
    assert "engine" in refused(backend, lambda: decide(actor="engine:runner-1"))
    assert "mens" in refused(backend, lambda: decide(actor="   "))
    # Ook de database weigert een besluit van de engine of zonder productie (CHECK op de tabel).
    for columns in ({"created_by": "engine:runner-1", "job_id": links.job_id}, {"created_by": TESTER}):
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            raw_insert(backend, project.id, "human_decision", basis="human", **columns)


def test_list_by_job_and_scope(backend: Backend, project: Project, service: ArtifactService) -> None:
    scene_one = backend.scenes.create(project.id, "Fictieve scène 1")
    scene_two = backend.scenes.create(project.id, "Fictieve scène 2")
    old = chain(backend, project.id, step_key="storyboard")
    a = service.save(project.id, "storyboard", {"n": 1}, basis="simulated", is_mock=True, step_run_id=old.run_id)
    b = service.save(project.id, "scene_brief", {"n": 1}, basis="simulated", is_mock=True,
                     scope=f"scene:{scene_one.id}", step_run_id=old.run_id)
    end_job(backend, old)
    new = chain(backend, project.id, step_key="storyboard")
    c = service.save(project.id, "scene_brief", {"n": 2}, basis="simulated", is_mock=True,
                     scope=f"scene:{scene_one.id}", step_run_id=new.run_id)
    d = service.save(project.id, "scene_brief", {"n": 3}, basis="simulated", is_mock=True,
                     scope=f"scene:{scene_two.id}", step_run_id=new.run_id)
    e = service.save(project.id, "human_decision", DECISION, basis="human", is_mock=False, job_id=new.job_id, actor=TESTER)
    loose = service.save(project.id, "story_brief", {"n": 4}, basis="deterministic", is_mock=False)

    # Een tweede project ernaast: zijn documenten komen nooit mee.
    neighbour = backend.projects.create("Buurproject (fictief)")
    elsewhere = chain(backend, neighbour.id, step_key="storyboard")
    service.save(neighbour.id, "storyboard", {"n": 1}, basis="simulated", is_mock=True, step_run_id=elsewhere.run_id)

    ids = lambda records: [record.id for record in records]  # noqa: E731
    assert ids(service.list(project.id)) == [a.id, b.id, c.id, d.id, e.id, loose.id]  # volgorde van vastleggen
    assert ids(service.list(project.id, job_id=old.job_id)) == [a.id, b.id]
    assert ids(service.list(project.id, job_id=new.job_id)) == [c.id, d.id, e.id]
    assert ids(service.list(project.id, scope=f"scene:{scene_one.id}")) == [b.id, c.id]
    assert ids(service.list(project.id, scope="")) == [a.id, e.id, loose.id]
    assert ids(service.list(project.id, kind="scene_brief", job_id=new.job_id)) == [c.id, d.id]
    assert ids(service.list(project.id, step_run_id=old.run_id)) == [a.id, b.id]
    assert ids(service.list(project.id, job_id=elsewhere.job_id)) == []
    assert service.list(neighbour.id)[0].project_id == neighbour.id
    # De nieuwste versie per scope; de versies van het buurproject tellen nergens mee.
    assert service.latest(project.id, "scene_brief", f"scene:{scene_one.id}") == c
    assert service.latest(project.id, "storyboard") == a and service.latest(neighbour.id, "storyboard").version_no == 1
    assert service.latest(project.id, "scene_brief") is None  # scope '' heeft nog geen scènebrief
    # Ongeldige filters zijn een weigering, geen lege lijst.
    for bad in ({"kind": "onbekend"}, {"scope": "scene:01"}, {"job_id": 0}, {"step_run_id": True}):
        with pytest.raises(ValidationError):
            service.list(project.id, **bad)


def test_step_document_needs_running_run_of_same_job(backend: Backend, project: Project, service: ArtifactService) -> None:
    links = chain(backend, project.id)

    # S0H-m1 (besluit van de lead): een modeloordeel of simulatie zonder uitvoering legt niets vast.
    message = refused(backend, lambda: service.save(project.id, "story_brief", {"x": 1}, basis="model_judgement", is_mock=False))
    assert "lopende uitvoering" in message and "step_run_id" in message
    refused(backend, lambda: service.save(project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=True, job_id=links.job_id),
            match="lopende uitvoering")
    with backend.db.write() as conn:
        refused(backend, lambda: save_in(conn, project.id, "story_brief", {"x": 1}, basis="model_judgement", is_mock=False),
                match="lopende uitvoering")

    # Binnen de lopende uitvoering: de productie volgt uit de uitvoering.
    inside = service.save(project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=True, step_run_id=links.run_id)
    assert (inside.job_id, inside.step_run_id) == (links.job_id, links.run_id)
    same = service.save(project.id, "story_brief", {"x": 2}, basis="deterministic", is_mock=True,
                        step_run_id=links.run_id, job_id=links.job_id)
    assert same.job_id == links.job_id

    # Een andere productie, een ander project of een uitvoering die niet bestaat: geweigerd.
    neighbour = backend.projects.create("Buurproject (fictief)")
    elsewhere = chain(backend, neighbour.id)
    refused(backend, lambda: service.save(project.id, "story_brief", {"x": 3}, basis="simulated", is_mock=True,
                                          step_run_id=links.run_id, job_id=elsewhere.job_id), match="hoort bij productie")
    refused(backend, lambda: service.save(project.id, "story_brief", {"x": 3}, basis="simulated", is_mock=True,
                                          step_run_id=elsewhere.run_id), match="ander project")
    refused(backend, lambda: service.save(project.id, "story_brief", {"x": 3}, basis="simulated", is_mock=True,
                                          step_run_id=999_999), match="bestaat niet")

    # Na het afronden van de uitvoering: geen document meer (een "zombie" na het einde).
    end_run(backend, links)
    message = refused(backend, lambda: service.save(project.id, "story_brief", {"x": 4}, basis="simulated", is_mock=True,
                                                    step_run_id=links.run_id))
    assert "loopt niet meer" in message and "'succeeded'" in message
    # Ook een onderbroken uitvoering (herstel na een verlopen reservering) schrijft niets meer bij.
    with backend.db.write() as conn:
        schema_rows.advance(conn, "production_steps", links.step_id, "running")
        cut = schema_rows.run(conn, links.step_id, job_config_id=links.config_id)
        schema_rows.advance(conn, "step_runs", cut, "interrupted")
    refused(backend, lambda: service.save(project.id, "story_brief", {"x": 5}, basis="simulated", is_mock=True,
                                          step_run_id=cut), match="'interrupted'")

    # Dezelfde regel via de context van een stap.
    ctx = make_context(backend, step_key="story_brief")
    ctx.save_artifact("story_brief", {"x": 6}, basis="simulated")
    finish_run(ctx)
    refused(backend, lambda: ctx.save_artifact("story_brief", {"x": 7}, basis="simulated"), match="loopt niet meer")

    # Dan de database: zonder service weigert zij hetzelfde.
    with pytest.raises(sqlite3.IntegrityError, match="alleen binnen een lopende uitvoering"):
        raw_insert(backend, project.id, "story_brief", basis="simulated", step_run_id=links.run_id)
    with pytest.raises(sqlite3.IntegrityError, match="hoort niet bij de productie van dit document"):
        raw_insert(backend, neighbour.id, "story_brief", basis="simulated", step_run_id=elsewhere.run_id, job_id=None)


def test_versions_numbered_per_scope(backend: Backend, project: Project, service: ArtifactService) -> None:
    scene = backend.scenes.create(project.id, "Fictieve scène")
    other_scene = backend.scenes.create(project.id, "Fictieve tweede scène")
    neighbour = backend.projects.create("Buurproject (fictief)")

    def save(project_id: int, kind: str, scope: str, n: int) -> ArtifactRecord:
        return service.save(project_id, kind, {"n": n}, basis="deterministic", is_mock=False, scope=scope)

    numbers = [
        save(project.id, "scene_brief", f"scene:{scene.id}", 1).version_no,
        save(project.id, "scene_brief", f"scene:{scene.id}", 2).version_no,
        save(project.id, "scene_brief", f"scene:{other_scene.id}", 1).version_no,
        save(project.id, "scene_brief", "", 1).version_no,
        save(project.id, "prompt_manifest", f"scene:{scene.id}", 1).version_no,
        save(project.id, "scene_brief", f"scene:{scene.id}", 3).version_no,
        save(project.id, "prompt_manifest", "ref:CHILD-MAIN", 1).version_no,
        save(project.id, "prompt_manifest", "ref:CHILD-MAIN", 2).version_no,
        save(neighbour.id, "scene_brief", "", 1).version_no,
    ]
    assert numbers == [1, 2, 1, 1, 1, 3, 1, 2, 1]
    history = service.versions(project.id, "scene_brief", f"scene:{scene.id}")
    assert [(v.version_no, v.content["n"]) for v in history] == [(1, 1), (2, 2), (3, 3)]
    assert service.latest(project.id, "scene_brief", f"scene:{scene.id}") == history[-1]
    assert service.get(history[0].id) == history[0]
    assert service.versions(project.id, "scene_brief", "cover") == []
    # De database bewaakt de nummering ook: een gat of een dubbel nummer weigert zij.
    with pytest.raises(sqlite3.IntegrityError, match="volgende nummer"):
        raw_insert(backend, project.id, "scene_brief", scope=f"scene:{scene.id}", version_no=5)
    with pytest.raises(sqlite3.IntegrityError):
        raw_insert(backend, project.id, "scene_brief", scope=f"scene:{scene.id}", version_no=3)


def test_simulated_requires_mock(backend: Backend, project: Project, service: ArtifactService) -> None:
    mock = chain(backend, project.id)
    refused(backend, lambda: service.save(project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=False,
                                          step_run_id=mock.run_id), match="altijd nep")
    refused(backend, lambda: service.save(project.id, "story_brief", {"x": 1}, basis="model_judgement", is_mock=True,
                                          step_run_id=mock.run_id), match="nooit van een nepdienst")
    refused(backend, lambda: service.save(project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=1,
                                          step_run_id=mock.run_id), match="True of False")
    # Een document van een stap volgt zijn productie: een echt document in een proefproductie kan niet.
    refused(backend, lambda: service.save(project.id, "story_brief", {"x": 1}, basis="deterministic", is_mock=False,
                                          step_run_id=mock.run_id), match="volgt zijn productie")
    simulated = service.save(project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=True, step_run_id=mock.run_id)
    assert simulated.is_mock is True and simulated.basis == "simulated"

    # In een echte productie is een simulatie onmogelijk en een modeloordeel echt.
    live_project = backend.projects.create("Echte productie (fictief)")
    live = chain(backend, live_project.id, mode="live")
    refused(backend, lambda: service.save(live_project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=True,
                                          step_run_id=live.run_id), match="volgt zijn productie")
    judged = service.save(live_project.id, "story_brief", {"x": 1}, basis="model_judgement", is_mock=False,
                          step_run_id=live.run_id)
    assert judged.is_mock is False and judged.basis == "model_judgement"

    # Dan de database: dezelfde twee regels als CHECK op de tabel.
    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        raw_insert(backend, project.id, "story_brief", basis="simulated", is_mock=False, step_run_id=mock.run_id)
    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        raw_insert(backend, live_project.id, "story_brief", basis="model_judgement", is_mock=True, step_run_id=live.run_id)


@pytest.mark.parametrize("lock", ["completed", "archived"])
def test_locked_project_refuses_save(backend: Backend, project: Project, service: ArtifactService,
                                     monkeypatch: pytest.MonkeyPatch, lock: str) -> None:
    links = chain(backend, project.id)
    service.save(project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=True, step_run_id=links.run_id)
    if lock == "completed":
        for status in ("in_production", "in_review", "completed"):
            backend.projects.update(project.id, status=status)
        expected = "Dit project is afgerond"
    else:
        backend.projects.set_archived(project.id, True)
        expected = "Dit project is gearchiveerd"
    # De melding van de service zelf (``_shared.require_editable``), niet die van de database.
    service_message = backend.projects.edit_lock(project.id)
    assert service_message.startswith(expected)

    # Eerst de service: precies haar eigen Nederlandse weigering, niets vastgelegd. (Controle-CTX, F2: met alleen
    # 'afgerond' of 'gearchiveerd' paste ook de melding van de database, en bleef de test groen zonder de controle
    # van de service.)
    for call in (
        lambda: service.save(project.id, "story_brief", {"x": 2}, basis="simulated", is_mock=True, step_run_id=links.run_id),
        lambda: service.save(project.id, "human_decision", DECISION, basis="human", is_mock=False, job_id=links.job_id,
                             actor=TESTER),
    ):
        assert refused(backend, call) == service_message
    with backend.db.write() as conn:
        message = refused(backend, lambda: save_in(conn, project.id, "story_brief", {"x": 2}, basis="deterministic",
                                                   is_mock=False))
    assert message == service_message
    # Lezen blijft gewoon mogelijk.
    assert service.latest(project.id, "story_brief").content == {"x": 1}

    # Dan de database: met kale SQL weigert de trigger van deel 9.
    with pytest.raises(sqlite3.IntegrityError, match="het project is afgerond of gearchiveerd"):
        raw_insert(backend, project.id, "story_brief", basis="simulated", step_run_id=links.run_id)
    # Slaat de service haar eigen controle over (een fout in de code), dan blijft het een Nederlandse melding.
    monkeypatch.setattr(artifacts_module, "require_editable", lambda conn, project_id: None)
    message = refused(backend, lambda: service.save(project.id, "story_brief", {"x": 3}, basis="simulated", is_mock=True,
                                                    step_run_id=links.run_id))
    assert message.startswith("De database weigerde het document: het project is afgerond of gearchiveerd")


# ----------------------------------------------------------------------------
# Verdere regels
# ----------------------------------------------------------------------------


def test_record_and_reads(backend: Backend, project: Project, service: ArtifactService) -> None:
    links = chain(backend, project.id)
    sources = [["artifact", "story_brief", 3, "a" * 64], ("config", "roles.writer", None, "b" * 64)]
    content = {"titel": "Fictief", "lijst": [1, 2.5, None, True], "diep": {"z": {"y": "ü"}}}
    record = service.save(project.id, "story_concept", content, basis="simulated", is_mock=True,
                          sources=sources, step_run_id=links.run_id, actor=RUNNER)
    assert record.content == content
    assert record.content_sha256 == sha256_json(content)
    assert record.sources == (("artifact", "story_brief", 3, "a" * 64), ("config", "roles.writer", None, "b" * 64))
    assert (record.kind, record.scope, record.created_by, record.is_mock) == ("story_concept", "", RUNNER, True)
    assert service.get(record.id) == record
    assert service.latest(project.id, "story_concept") == record
    assert service.latest(project.id, "manuscript") is None
    with pytest.raises(NotFoundError, match="bestaat niet"):
        service.get(record.id + 100)
    # De inhoud is een kopie: wat de aanroeper daarna verandert, verandert het document niet.
    content["titel"] = "Anders"
    assert service.get(record.id).content["titel"] == "Fictief"


@pytest.mark.parametrize(
    ("changes", "match"),
    [
        ({"kind": "onbekend"}, "soort document"),
        ({"kind": None}, "soort document"),
        ({"scope": "scene:0"}, "scope"),
        ({"scope": "ref:kind"}, "scope"),
        ({"scope": "ref:" + "A" * 65}, "scope"),
        ({"scope": "scene:12 "}, "scope"),
        ({"scope": "image:999999"}, "bestaat niet"),
        ({"scope": "review:999999"}, "bestaat niet"),
        ({"scope": "scene:" + "9" * 30}, "bestaat niet"),
        ({"basis": "gok"}, "basis"),
        ({"content": []}, "JSON-object"),
        ({"content": {"x": math.nan}}, "geen geldige JSON"),
        ({"content": {"x": {1, 2}}}, "geen geldige JSON"),
        ({"content": {"x": b"bytes"}}, "geen geldige JSON"),
        ({"content": {"x": "\ud800"}}, "geen geldige JSON"),
        ({"content": {1: "x"}}, "sleutel die geen tekst is"),
        ({"content": {"x": [{2: "y"}]}}, "sleutel die geen tekst is"),
        ({"sources": "abc"}, "bronnen"),
        ({"sources": [["artifact", "x", 1]]}, "vorm"),
        ({"sources": [["Artifact", "x", 1, "a" * 64]]}, "soort"),
        ({"sources": [["artifact", 5, 1, "a" * 64]]}, "verwijzing"),
        ({"sources": [["artifact", "x", 0, "a" * 64]]}, "id"),
        ({"sources": [["artifact", "x", True, "a" * 64]]}, "id"),
        ({"sources": [["artifact", "x", 1, "A" * 64]]}, "sha256"),
        ({"job_id": 0}, "productie"),
        ({"job_id": 2**63}, "productie"),
        ({"job_id": 999_999}, "bestaat niet"),
        ({"step_run_id": "1"}, "uitvoering"),
        ({"basis": "human", "actor": ""}, "naam van die mens"),
        ({"basis": "human", "actor": "engine:x"}, "engine"),
        # Herstel na controle-CTX: deze gaven een TypeError, werden stil aangenomen of misten hoofdletters.
        ({"basis": ["human"]}, "basis"),
        ({"basis": {}}, "basis"),
        ({"sources": [["artifact", "x", 2**63, "a" * 64]]}, "id"),
        ({"basis": "human", "actor": "Engine:x"}, "engine"),
        ({"basis": "human", "actor": "ENGINE:x"}, "engine"),
    ],
)
def test_refusals_are_dutch_and_write_nothing(backend: Backend, project: Project, service: ArtifactService,
                                              changes: dict, match: str) -> None:
    values: dict = {"kind": "story_brief", "content": {"x": 1}, "basis": "deterministic", "is_mock": False, **changes}
    kind, content = values.pop("kind"), values.pop("content")
    refused(backend, lambda: service.save(project.id, kind, content, **values), match=match)


#: Namen (``actor``) die de service weigert, met een deel van de melding (controle-CTX, F1 en F3).
BAD_ACTORS = [
    pytest.param("Mens \ud83d", "teken dat niet kan worden opgeslagen", id="afgekapte-emoji"),
    pytest.param("\ud800", "teken dat niet kan worden opgeslagen", id="los-surrogaat"),
    pytest.param(b"engine:runner", "moet tekst zijn, niet bytes", id="bytes-van-de-engine"),
    pytest.param(123, "moet tekst zijn, niet int", id="getal"),
    pytest.param(["Mens"], "moet tekst zijn, niet list", id="lijst"),
    pytest.param(None, "moet tekst zijn, niet NoneType", id="none"),
    pytest.param("\x00Mens", "besturingsteken", id="nul-teken-vooraan"),
    pytest.param("Mens\tNaam", "besturingsteken", id="tab"),
]


@pytest.mark.parametrize(("actor", "match"), BAD_ACTORS)
def test_actor_is_text_the_database_can_store(backend: Backend, project: Project, service: ArtifactService,
                                              actor: object, match: str) -> None:
    """Regressie (controle-CTX, F1 en F3): een half teken in de naam gaf een rauwe ``UnicodeEncodeError`` van
    SQLite, en bytes, een getal of een lijst werden stil tekst (``b'engine:runner'`` gold dan als een mens).
    Nu weigert de service zo'n naam vóór er iets wordt geschreven: geen document, geen logregel."""
    links = chain(backend, project.id)
    calls = {
        "besluit": lambda: service.save(project.id, "human_decision", DECISION, basis="human", is_mock=False,
                                        job_id=links.job_id, actor=actor),
        "vaste regel": lambda: service.save(project.id, "story_brief", {"x": 1}, basis="deterministic", is_mock=False,
                                            actor=actor),
        "stap": lambda: service.save(project.id, "story_brief", {"x": 2}, basis="simulated", is_mock=True,
                                     step_run_id=links.run_id, actor=actor),
    }
    for call in calls.values():
        message = refused(backend, call, match=match)
        assert message.startswith("De naam van wie het document vastlegt (actor)")
        assert message.endswith("er is niets vastgelegd.") or message.endswith("Er is niets vastgelegd.")
    with backend.db.write() as conn:
        refused(backend, lambda: save_in(conn, project.id, "human_decision", DECISION, basis="human", is_mock=False,
                                         job_id=links.job_id, actor=actor), match=match)
    # Een gewone naam (ook met een hele emoji of een accent) gaat wel, zonder witruimte aan begin en eind.
    record = service.save(project.id, "human_decision", DECISION, basis="human", is_mock=False, job_id=links.job_id,
                          actor="  Tëster 🙂 (fictief)  ")
    assert record.created_by == "Tëster 🙂 (fictief)"
    [event] = saved_events(backend)
    assert event["actor"] == "Tëster 🙂 (fictief)"


def test_engine_name_ignores_case_like_the_database(backend: Backend, project: Project, service: ArtifactService) -> None:
    """Regressie (controle-CTX, F4): de database vergelijkt met ``LIKE 'engine:%'`` en dat negeert hoofdletters.
    De service keek alleen naar kleine letters: 'Engine:runner' werd een menselijk document, en een besluit
    weigerde alleen de database, met een algemene melding. Eerst de service (haar eigen melding), dan de database."""
    links = chain(backend, project.id)
    for actor in ("engine:runner", "Engine:runner", "ENGINE:runner", "  eNgInE:runner"):
        for kind, extra in (("human_decision", {"job_id": links.job_id}), ("manuscript", {})):
            message = refused(backend, lambda kind=kind, extra=extra, actor=actor: service.save(
                project.id, kind, {"a": 1}, basis="human", is_mock=False, actor=actor, **extra))
            assert message.startswith("Een document met basis 'human' kan niet op naam van de engine")
    for created_by in ("Engine:runner", "ENGINE:runner"):
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            raw_insert(backend, project.id, "human_decision", basis="human", created_by=created_by, job_id=links.job_id)
    # Een naam waarin 'engine' alleen voorkomt, of zonder dubbele punt, is gewoon een mens; de engine zelf mag een
    # document van een stap op haar eigen naam vastleggen.
    for actor in ("Engineer Fictief", "Mens (engine:x)", "engine"):
        assert service.save(project.id, "human_decision", DECISION, basis="human", is_mock=False, job_id=links.job_id,
                            actor=actor).created_by == actor
    step = service.save(project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=True, step_run_id=links.run_id,
                        actor="ENGINE:runner")
    assert step.created_by == "ENGINE:runner"


@pytest.mark.parametrize("bad", [2**63, 2**64, -(2**64), 0, -1, "1", True, False, 1.0, None, [1]])
def test_get_checks_the_number_first(backend: Backend, project: Project, service: ArtifactService, bad: object) -> None:
    """Regressie (controle-CTX, F1 en F5): ``get(2**63)`` gaf een ``OverflowError`` van SQLite, en ``get('1')``,
    ``get(True)`` en ``get(1.0)`` gaven document 1. Nu weigert ``get`` zo'n nummer zoals ``latest``, ``versions``
    en ``list`` dat doen; een nummer dat kan bestaan maar niet bestaat, blijft ``NotFoundError``."""
    first = service.save(project.id, "story_brief", {"x": 1}, basis="deterministic", is_mock=False)
    assert first.id == 1 and service.get(1) == first
    with pytest.raises(ValidationError, match="Het nummer van een document is ongeldig"):
        service.get(bad)
    with backend.db.read() as conn, pytest.raises(ValidationError, match="Het nummer van een document is ongeldig"):
        artifacts_module.get_artifact(conn, bad)
    with pytest.raises(NotFoundError, match="Document 9223372036854775807 bestaat niet"):
        service.get(2**63 - 1)


def test_unknown_or_wrong_project(backend: Backend, project: Project, service: ArtifactService) -> None:
    refused(backend, lambda: service.save(999_999, "story_brief", {"x": 1}, basis="deterministic", is_mock=False),
            error=NotFoundError, match="bestaat niet")
    refused(backend, lambda: service.save(True, "story_brief", {"x": 1}, basis="deterministic", is_mock=False),
            match="projectnummer")
    # Scope, productie en uitvoering van een ander project: geweigerd, ook voor het beeld en de beoordeling.
    neighbour = backend.projects.create("Buurproject (fictief)")
    scene = backend.scenes.create(neighbour.id, "Scène van het buurproject")
    image = backend.images.import_generated(neighbour.id, png_bytes(), "fictief.png")
    elsewhere = chain(backend, neighbour.id)
    review_id = make_book_review(backend, neighbour.id)
    for scope in (f"scene:{scene.id}", f"image:{image.id}", f"review:{review_id}"):
        refused(backend, lambda scope=scope: service.save(project.id, "image_qa_report", {"x": 1}, basis="deterministic",
                                                          is_mock=False, scope=scope), match="ander project")
        with pytest.raises(sqlite3.IntegrityError, match="hoort niet bij het project van dit document"):
            raw_insert(backend, project.id, "image_qa_report", scope=scope)
    refused(backend, lambda: service.save(project.id, "story_brief", {"x": 1}, basis="deterministic", is_mock=False,
                                          job_id=elsewhere.job_id), match="ander project")
    with pytest.raises(sqlite3.IntegrityError, match="hoort niet bij het project van dit document"):
        raw_insert(backend, project.id, "story_brief", job_id=elsewhere.job_id)
    # In het eigen project gaat het wel, met elke soort scope.
    own_scene = backend.scenes.create(project.id, "Eigen scène")
    own_image = backend.images.import_generated(project.id, png_bytes("blue"), "eigen.png")
    own_review = make_book_review(backend, project.id)
    for scope in ("", "cover", f"scene:{own_scene.id}", f"image:{own_image.id}", f"review:{own_review}", "ref:CHILD-MAIN"):
        saved = service.save(project.id, "image_qa_report", {"x": 1}, basis="deterministic", is_mock=False, scope=scope)
        assert saved.scope == scope


def test_save_in_uses_the_callers_transaction(backend: Backend, project: Project) -> None:
    links = chain(backend, project.id)
    before = totals(backend)

    # Mislukt de transactie van de aanroeper daarna, dan blijft er niets over: geen document, geen logregel.
    class Abort(Exception):
        pass

    with pytest.raises(Abort):
        with backend.db.write() as conn:
            save_in(conn, project.id, "human_decision", DECISION, basis="human", is_mock=False, job_id=links.job_id, actor=TESTER)
            assert conn.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0] == before[0] + 1
            raise Abort
    assert totals(backend) == before

    # Lukt ze, dan staan document en logregel er samen.
    with backend.db.write() as conn:
        record = save_in(conn, project.id, "human_decision", DECISION, basis="human", is_mock=False,
                         job_id=links.job_id, actor=TESTER)
        same = save_in(conn, project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=True, step_run_id=links.run_id)
        assert save_in(conn, project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=True, step_run_id=links.run_id) == same
    assert totals(backend) == (before[0] + 2, before[1] + 2)
    assert ArtifactService(backend.db).get(record.id) == record


def test_every_database_refusal_becomes_a_dutch_message(backend: Backend, project: Project, service: ArtifactService,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    """Een fout in de eerste lijn mag nooit als technische SQLite-fout bij een scherm aankomen."""
    links = chain(backend, project.id)
    end_run(backend, links)
    monkeypatch.setattr(artifacts_module, "_check_run", lambda conn, project_id, run_id, job_id, is_mock: links.job_id)
    message = refused(backend, lambda: service.save(project.id, "story_brief", {"x": 1}, basis="simulated", is_mock=True,
                                                    step_run_id=links.run_id))
    assert message == (
        "De database weigerde het document: een document van een stap kan alleen binnen een lopende uitvoering. "
        "Er is niets vastgelegd."
    )
    assert isinstance(ValidationError(message), KinderboekError)
