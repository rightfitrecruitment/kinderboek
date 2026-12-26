"""De database bewaakt zelf de geschiedenis en de grens tussen projecten; een back-up is te herstellen.

Drie onderwerpen, in deze volgorde:

1. **Geschiedenis.** Een bestaande rij kan niet worden overschreven, ook niet met ``INSERT OR REPLACE``,
   ``REPLACE INTO``, ``UPDATE OR REPLACE`` of via de schuilnamen van het id (``rowid``, ``oid``, ``_rowid_``).
2. **Projecten.** Een rij kan niet van project wisselen en kan niet verwijzen naar iets van een ander project.
3. **Back-up.** Database én bestanden, nagerekend, en aantoonbaar te herstellen.

De aanvallen gaan via een *kale* verbinding: zoals een los script of een databaseprogramma het bestand
opent, zonder de instellingen van de applicatie (``recursive_triggers`` en ``foreign_keys`` staan dan
uit). Juist dan moet de database het zelf tegenhouden.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import time
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from contextlib import closing, contextmanager, suppress
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
import schema_rows as rows
from engine_helpers import TEST_ACTOR, confirm_spec, core_export
from helpers import png_bytes

from kinderboek.config import ENV_DATA_DIR
from kinderboek.core import Backend, BookExport, KinderboekError
from kinderboek.core import backend as backend_module
from kinderboek.core import db as db_module
from kinderboek.core.canonical import sha256_text

NOW = "2026-12-18T10:00:00.000Z"
PRODUCT = "boek_hc_21x21"

#: De tabellen van de productie-engine (migratie 0006). Allemaal geschiedenis.
PRODUCTION_TABLES = {
    "intake_submissions",
    "production_jobs",
    "production_job_configs",
    "project_budgets",
    "production_steps",
    "step_runs",
    "provider_calls",
    "artifacts",
    "qa_results",
    "qa_labels",
    "book_reviews",
    "brand_masters",
    "project_references",
    "improvement_candidates",
}

#: Alle tabellen met geschiedenis: hier mag nooit een rij verdwijnen of worden overschreven.
HISTORY_TABLES = {
    "projects",
    "bible_entities",
    "bible_entity_versions",
    "scenes",
    "scene_versions",
    "scene_version_entities",
    "prompts",
    "prompt_versions",
    "images",
    "reviews",
    "issues",
    "bible_snapshots",
    "events",
    "book_layout_versions",
    "print_spec_versions",
    "book_exports",
    "export_attempts",  # migratie 0005: ook een tegengehouden of mislukte exportpoging is geschiedenis
    *PRODUCTION_TABLES,  # migratie 0006
    "room_plates",  # migratie 0007: de kamerplaten van Standaard V2
}

#: Alle tabellen die bij precies één project horen.
PROJECT_TABLES = {
    "bible_entities",
    "scenes",
    "prompts",
    "images",
    "bible_snapshots",
    "events",
    "book_layout_versions",
    "book_exports",
    "export_attempts",
    # Migratie 0006. Niet hier: de instellingen van een productie (bij het project via de productie), de
    # merkmasters en de kamerplaten van migratie 0007 (die twee gelden voor alle boeken).
    *(PRODUCTION_TABLES - {"production_job_configs", "brand_masters"}),
}

ROWID_NAMES = ("rowid", "oid", "_rowid_")

#: De hulptabel van de bewaking (migratie 0003). Geen productiegegevens en geen geschiedenis: per tabel
#: met geschiedenis één regel, waarvan alleen de waarde verandert.
GUARD_TABLE = "id_watermarks"

#: Zoveel bestanden heeft de bestandsopslag van de testgegevens: per project drie beelden, de twee
#: PDF-bestanden van de drukklare export en (sinds migratie 0006) de review-PDF waarbij het boek is
#: beoordeeld (``fill_production``: één bestand voor binnenwerk en kaft samen). Was 10, toen 12. Sinds
#: migratie 0007 ook de drie kamerplaten (``add_room_plates``), die bij geen project horen.
STORED_FILES = 15


# ----------------------------------------------------------------------------
# Testgegevens: twee fictieve projecten waarin elke tabel gevuld is, via de services
# ----------------------------------------------------------------------------


def pdf_bytes(label: str) -> bytes:
    return f"%PDF-1.4\n% {label} (testbestand)\n%%EOF\n".encode()


def fill(backend: Backend, title: str, child: str, color: str, *, legacy: bool = False) -> SimpleNamespace:
    """Eén fictief project waarin elke tabel met geschiedenis minstens één rij heeft.

    De export gaat door de exportpoort van de kern (migratie 0005), zonder engine (``core_export``); daarna
    blijft er per project één exportpoging open staan, zoals na een computer die uitviel. Met ``legacy``
    (een database van vóór migratie 0005) komt de export er zoals toen: zonder poging.

    Sinds migratie 0006 krijgt ook elke tabel van de productie-engine rijen (``fill_production``), behalve
    met ``legacy``: die tabellen bestaan dan nog niet. Het boek is dan al beoordeeld en goedgekeurd; de
    definitieve export is van precies de goedgekeurde versie (``fingerprint``, migratie 0006, deel 8).
    """
    project = backend.projects.create(title, "Fictief testproject")
    backend.bible.save_singleton(project.id, "story", {"book_title": title, "theme": "moed"})
    hero = backend.bible.create_entity(project.id, "character", child, {"hair": "bruine krullen"})
    hero = backend.bible.update_entity(hero.id, child, {"hair": "korte bruine krullen"}, change_note="haar korter")
    friend = backend.bible.create_entity(project.id, "character", "Vos", {"role": "Dier"})

    scene = backend.scenes.create(project.id, "De tuin", f"{child} zoekt de ster.", "Tuin bij nacht", [hero.id])
    scene = backend.scenes.update(
        scene.id, "De tuin", f"{child} zoekt de ster in de tuin.", "Tuin bij nacht", [hero.id]
    )

    prompt = backend.prompts.create(project.id, "Tuin", "een tuin bij nacht, aquarel", scene_id=scene.id)
    approved = backend.prompts.set_status(backend.prompts.versions(prompt.id)[0].id, "approved")
    experiment = backend.prompts.add_version(prompt.id, "een tuin bij nacht, aquarel, met vuurvliegjes")

    reference = backend.images.import_reference(
        project.id, png_bytes(color, (40, 30)), "referentie.png", title=child, entity_ids=[hero.id]
    )
    chosen = backend.images.import_generated(
        project.id,
        png_bytes(color, (64, 64)),
        "tuin-1.png",
        scene_id=scene.id,
        prompt_version_id=approved.id,
        status="selected",
    )
    candidate = backend.images.import_generated(project.id, png_bytes(color, (66, 64)), "tuin-2.png", scene_id=scene.id)

    review = backend.reviews.add_review(chosen.id, "needs_changes", scores={"character": 3}, notes="Haar klopt niet.")
    issue = backend.reviews.add_issue(
        chosen.id,
        "character",
        "medium",
        "Het haar is te lang.",
        entity_id=hero.id,
        compared_image_id=reference.id,
        review_id=review.id,
    )
    snapshot = backend.snapshots.create(project.id, "Eerste versie")
    layout = backend.books.save_layout(
        project.id, {"scenes": {scene.id: {"template": "page"}}, "cover": {"image_id": chosen.id}}
    )
    spec = backend.books.get_print_spec(PRODUCT)
    # Aangescherpt (audit 18-12-2026, bevinding O1): de kern legt een export alleen nog vast als afronding
    # van een exportpoging, en alleen als alles klopt. Elke scène heeft dan een gekozen illustratie; de
    # tweede scène komt er daarom pas ná de export bij (en mist zo nog steeds een illustratie).
    if legacy:
        export, attempt, stopped = legacy_export(backend, project.id, layout.id, spec.id, title), None, None
        production = None
    else:
        production = fill_production(
            backend,
            project.id,
            child,
            hero=hero.id,
            scene=scene.id,
            reference=reference.id,
            chosen=chosen.id,
            candidate=candidate.id,
            issue=issue.id,
            layout=layout.id,
        )
        export = core_export(backend, project.id, fingerprint=production.fingerprint)
        attempt = backend.books.get_export_attempt(export.attempt_id)
        stopped = backend.books.begin_export(project.id, actor=TEST_ACTOR)  # een poging die nooit afliep
    second_scene = backend.scenes.create(project.id, "Het bos", f"{child} loopt het bos in.", "Donker bos", [hero.id])
    return SimpleNamespace(
        project=project,
        hero=hero,
        friend=friend,
        scene=scene,
        second_scene=second_scene,
        prompt=prompt,
        approved=approved,
        experiment=experiment,
        reference=reference,
        chosen=chosen,
        candidate=candidate,
        review=review,
        issue=issue,
        snapshot=snapshot,
        layout=layout,
        spec=spec,
        export=export,
        attempt=attempt,
        stopped=stopped,
        production=production,
    )


def fill_production(
    backend: Backend,
    project_id: int,
    child: str,
    *,
    hero: int,
    scene: int,
    reference: int,
    chosen: int,
    candidate: int,
    issue: int,
    layout: int,
) -> SimpleNamespace:
    """De tabellen van de productie-engine (migratie 0006) voor één project, met ``schema_rows``.

    Zo heeft elke nieuwe tabel met geschiedenis rijen voor de generieke tests van dit bestand. Waar de
    database "hooguit één" bewaakt (een lopende productie per project, een lopende uitvoering per stap, één
    reservemodel per uitgevallen aanroep, één vrijgegeven versie per master), is er een rij waarvoor die
    regel geldt en een rij waarvoor niet: de tests vallen beide soorten aan. Er zijn nog geen services
    voor deze tabellen (ronde 4); de rijen gaan daarom met gewone SQL, binnen één transactie.

    Het verhaal van de rijen: een eerste proefproductie is door een mens gestopt; de tweede loopt. Haar
    intakestap is gelukt; de personalisatie loopt voor de tweede keer (de eerste uitvoering werd
    onderbroken). Een aanroep viel tijdelijk uit en een reservemodel nam het over; een tweede aanroep is
    net verstuurd. Het boek is als review-PDF beoordeeld: eerst "wijzigingen gevraagd", daarna goedgekeurd,
    allebei bij dezelfde versie (``fingerprint``). Het bestand van de review-PDF is één PDF (binnenwerk en
    kaft samen); per project komt er dus één bestand bij in de opslag.
    """
    fingerprint = sha256_text(f"fictief boek van {child}, versie 1")
    review_pdf = backend.files.store_pdf(pdf_bytes(f"review-PDF {child}"))
    with backend.db.write() as conn:
        submission = rows.submission(conn, project_id, external_id=f"bestelling-{child.lower()}")
        stopped_job = rows.job(conn, project_id, submission, status="cancelled")
        rows.job_config(conn, stopped_job)
        rows.step(conn, stopped_job, "intake_validate")  # nooit begonnen: de productie werd gestopt
        job = rows.job(conn, project_id, submission, status="running", supersedes_job_id=stopped_job)
        rows.job_config(conn, job)
        rows.project_budget(conn, project_id, budget_micros=2_000_000)
        rows.step(conn, job, "intake_validate", status="succeeded")
        step = rows.step(conn, job, "personalization", status="running")
        rows.run(conn, step, status="interrupted")
        run = rows.run(conn, step)
        failed = rows.call(conn, run, status="failed", outcome="error", failure_kind="temporary")
        fallback = rows.call(
            conn, run, fallback_of_call_id=failed, requested_model="mock-tekst-2", status="succeeded"
        )
        rows.call(conn, run, role="checker", kind="vision", requested_model="mock-kijker-1")  # nog bezig
        analysis = rows.artifact(conn, project_id, "personalization_analysis", step_run_id=run, is_mock=True)
        rows.artifact(conn, project_id, "clarification_request", step_run_id=run, basis="simulated")
        rows.artifact(
            conn,
            project_id,
            "human_decision",
            job_id=job,
            content={"decision_kind": "retry", "note": f"Fictief besluit over het boek van {child}."},
        )
        finding = rows.qa_result(
            conn,
            run,
            rule_id="VS03",
            target_type="image",
            image_id=chosen,
            provider_call_id=fallback,
            outcome="finding",
            severity="reject",
            basis="simulated",
            issue_id=issue,
        )
        rows.qa_result(conn, run, rule_id="PA-01", target_type="scene", scene_id=scene, artifact_id=analysis)
        rows.qa_label(conn, project_id, "confirmed", qa_result_id=finding, image_id=chosen, issue_id=issue)
        rows.qa_label(conn, project_id, "missed", rule_id="VS03", image_id=candidate, scene_id=scene)
        rows.book_export(
            conn,
            project_id,
            kind="review",
            sha256=review_pdf.sha256,
            byte_size=review_pdf.byte_size,
            fingerprint=fingerprint,
            layout_version_id=layout,
        )
        feedback = [{"target_type": "scene", "target_id": scene, "comment": f"Het haar van {child} is te lang."}]
        changes = rows.book_review(conn, project_id, "changes_requested", fingerprint, job_id=job, feedback=feedback)
        rows.book_review(conn, project_id, "approved", fingerprint, job_id=job, note="Toch goed zo.")
        rows.project_reference(
            conn, project_id, "CHILD-MAIN", "character", reference, entity_id=hero, status="provisional"
        )
        rows.project_reference(conn, project_id, "MOCK-VIS-S01", "style_master", candidate)
        rows.improvement(
            conn, project_id, book_review_id=changes, target_kind="prompt_template", title="Haar vaker controleren"
        )
        rows.improvement(conn, project_id, target_kind="check", status="testing", title="Nieuwe controle op het haar")
    return SimpleNamespace(fingerprint=fingerprint, job=job, run=run)


def add_brand_masters(backend: Backend, picture_id: int) -> None:
    """De merkmasters gelden voor alle boeken (migratie 0006): een stijlmaster met een vrijgegeven en een
    nieuwere, nog niet vrijgegeven versie, en een ingetrokken layoutmaster. Fictieve sleutels.

    Hun bestand staat in dezelfde, inhoud-geadresseerde opslag. Hier is dat het bestand van een beeld dat
    geen test beschadigt (``picture_id``): zo komt er geen bestand bij en blijven de tellingen van de
    back-uptests gelijk, ook als de controle later ook de bestanden van de masters narekent (ronde 4).
    """
    picture = backend.images.get(picture_id)
    file = {
        "sha256": picture.sha256,
        "file_ext": picture.file_ext,
        "mime_type": picture.mime_type,
        "byte_size": picture.byte_size,
        "width": picture.width,
        "height": picture.height,
    }
    with backend.db.write() as conn:
        rows.brand_master(conn, "TEST-STIJL", "style_master", status="released", **file)
        rows.brand_master(conn, "TEST-STIJL", "style_master", **file)
        rows.brand_master(conn, "TEST-LAYOUT", "layout_master", status="retired", **file)


def add_room_plates(backend: Backend) -> SimpleNamespace:
    """De kamerplaten gelden voor alle boeken (migratie 0007): een kijkhoek met een vrijgegeven en een nieuwere,
    nog niet vrijgegeven versie, en een ingetrokken kijkhoek bij avondlicht. Via de service, zoals een mens het doet.

    Elke versie is een eigen bestand (één bestand kan geen twee kamerplaten zijn), dat bij geen project hoort:
    zo tellen de back-uptests ze mee. Effen vlakken van 2 op 1, geen echte kamers.
    """
    plates = [
        backend.rooms.import_plate(
            "living_room",
            view,
            light,
            png_bytes(color, (128, 64)),
            "proefkamer.png",
            source_note="Effen testvlak, geen echte kamerplaat.",
            imported_by=TEST_ACTOR,
        )
        for color, view, light in (
            ("#88aa77", "whole", "day"),
            ("#8aac79", "whole", "day"),
            ("#c8b090", "sofa_front", "evening"),
        )
    ]
    return SimpleNamespace(
        released=backend.rooms.release_plate(plates[0].id, released_by=TEST_ACTOR),
        imported=plates[1],
        retired=backend.rooms.retire_plate(plates[2].id, retired_by=TEST_ACTOR),
    )


def legacy_export(backend: Backend, project_id: int, layout_id: int, spec_id: int, title: str) -> BookExport:
    """Een export zoals de kern die vóór migratie 0005 vastlegde: elk aangeleverd bestand, zonder poging."""
    interior = backend.files.store_pdf(pdf_bytes(f"binnenwerk {title}"))
    cover = backend.files.store_pdf(pdf_bytes(f"omslag {title}"))
    with closing(raw(backend)) as conn:
        export_id = conn.execute(
            "INSERT INTO book_exports (project_id, layout_version_id, print_spec_version_id, page_count,"
            " interior_sha256, interior_bytes, cover_sha256, cover_bytes, manifest, created_at)"
            " VALUES (?, ?, ?, 24, ?, ?, ?, ?, ?, ?)",
            (
                project_id,
                layout_id,
                spec_id,
                interior.sha256,
                interior.byte_size,
                cover.sha256,
                cover.byte_size,
                json.dumps({"title": title}),
                NOW,
            ),
        ).lastrowid
    return backend.books.get_export(export_id)


@pytest.fixture
def world(backend: Backend) -> SimpleNamespace:
    """Twee fictieve projecten naast elkaar (Mila en Noor) in dezelfde database."""
    backend.books.save_print_spec(PRODUCT, {"page_width_mm": 216, "page_height_mm": 216}, confirmed=False)
    backend.books.save_print_spec(PRODUCT, {"page_width_mm": 218.5, "page_height_mm": 216}, confirmed=False)
    # Een definitieve export vraagt bevestigde maten, met de naam van wie ze bevestigde (migratie 0005).
    confirm_spec(backend)
    mila = fill(backend, "Mila en de verdwenen ster", "Mila", "#336699")
    noor = fill(backend, "Noor en de draak", "Noor", "#993366")
    add_brand_masters(backend, noor.candidate.id)
    plates = add_room_plates(backend)
    return SimpleNamespace(backend=backend, mila=mila, noor=noor, plates=plates)


# ----------------------------------------------------------------------------
# Hulpmiddelen
# ----------------------------------------------------------------------------


def raw(backend: Backend) -> sqlite3.Connection:
    """Een kale verbinding, buiten de applicatie om."""
    conn = sqlite3.connect(backend.db.path, isolation_level=None)
    assert conn.execute("PRAGMA recursive_triggers").fetchone()[0] == 0
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 0
    return conn


def table_names(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    )
    return [row[0] for row in rows]


def dump(conn: sqlite3.Connection) -> dict[str, list[tuple]]:
    """De volledige inhoud van de database, per tabel, met het rowid erbij."""
    return {
        name: [tuple(row) for row in conn.execute(f"SELECT rowid, * FROM {name} ORDER BY rowid")]
        for name in table_names(conn)
    }


def refused(conn: sqlite3.Connection, sql: str, params: Sequence = ()) -> str:
    """De opdracht moet door de database worden geweigerd; geeft de melding terug."""
    try:
        conn.execute(sql, tuple(params))
    except sqlite3.IntegrityError as exc:
        return str(exc)
    raise AssertionError(f"De database had dit moeten weigeren: {sql} {tuple(params)!r}")


@contextmanager
def undone(conn: sqlite3.Connection) -> Iterator[None]:
    """Voer iets uit en draai het daarna terug (om te tonen dat een opdracht op zichzelf geldig is)."""
    conn.execute("SAVEPOINT proef")
    try:
        yield
    finally:
        conn.execute("ROLLBACK TO proef")
        conn.execute("RELEASE proef")


@dataclass(frozen=True)
class UniqueKey:
    name: str
    columns: tuple[str, ...]
    predicate: str | None  # de voorwaarde van een gedeeltelijke index


@dataclass(frozen=True)
class Shape:
    """Wat de test over een tabel moet weten om hem aan te vallen."""

    name: str
    columns: tuple[str, ...]
    id_column: str | None  # de INTEGER PRIMARY KEY: een andere naam voor het rowid
    unique_keys: tuple[UniqueKey, ...]
    foreign_columns: frozenset[str]
    text_columns: frozenset[str]

    @property
    def data_columns(self) -> tuple[str, ...]:
        return tuple(column for column in self.columns if column != self.id_column)


def shape_of(conn: sqlite3.Connection, table: str) -> Shape:
    info = conn.execute(f"PRAGMA table_info({table})").fetchall()
    primary = [row[1] for row in info if row[5]]
    single_integer_key = len(primary) == 1 and next(row[2] for row in info if row[1] == primary[0]) == "INTEGER"
    id_column = primary[0] if single_integer_key else None
    keys = []
    for _seq, name, unique, _origin, partial in conn.execute(f"PRAGMA index_list({table})").fetchall():
        if not unique:
            continue
        columns = tuple(row[2] for row in conn.execute(f"PRAGMA index_info({name})"))
        predicate = None
        if partial:
            sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = ?", (name,)).fetchone()[0]
            predicate = re.search(r"\bWHERE\b(.*)$", sql, re.DOTALL).group(1).strip()
        keys.append(UniqueKey(name, columns, predicate))
    return Shape(
        name=table,
        columns=tuple(row[1] for row in info),
        id_column=id_column,
        unique_keys=tuple(keys),
        foreign_columns=frozenset(row[3] for row in conn.execute(f"PRAGMA foreign_key_list({table})")),
        text_columns=frozenset(row[1] for row in info if row[2] == "TEXT"),
    )


def rows_of(conn: sqlite3.Connection, shape: Shape, where: str = "1") -> list[tuple[int, dict]]:
    """Rijen als (rowid, {kolom: waarde})."""
    cursor = conn.execute(f"SELECT rowid, * FROM {shape.name} WHERE {where} ORDER BY rowid")
    return [(row[0], dict(zip(shape.columns, row[1:], strict=True))) for row in cursor]


def insert_sql(verb: str, table: str, columns: Sequence[str]) -> str:
    return f"{verb} {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"


def history_tables(conn: sqlite3.Connection) -> list[str]:
    """De tabellen waarvan een trigger het verwijderen weigert: dát is de geschiedenis.

    De hulptabel van de bewaking weigert verwijderen ook, maar is geen geschiedenis; die heeft zijn
    eigen test (``test_helper_table_of_the_guard_keeps_exactly_its_rows``).
    """
    rows = conn.execute(
        "SELECT DISTINCT tbl_name FROM sqlite_master"
        " WHERE type = 'trigger' AND sql LIKE '%BEFORE DELETE ON%' AND tbl_name <> ? ORDER BY tbl_name",
        (GUARD_TABLE,),
    )
    return [row[0] for row in rows]


#: De bewaking tegen vervangen bij het toevoegen bestaat uit twee triggers per tabel: een controle vooraf
#: en een controle achteraf. De tweede leunt op wat de eerste klaarzet; ze gaan dus samen weg.
#: Sinds migratie 0006 hoort daar bij de documenten (``artifacts``) ook ``artifacts_version_sequence`` bij:
#: een nieuwe versie krijgt het volgende nummer, dus ook die trigger weigert een kopie van een bestaande
#: versie (en gaat zelfs eerder af). Zonder hem weg te halen zou de aanval op de tweeling nooit slagen.
#: Sinds de herstelronde van S0 gaan ook de triggers ``<tabel>_initial_status`` weg. Die horen niet bij de
#: bewaking tegen vervangen, maar een kopie van een rij in een latere toestand (een lopende productie, een
#: afgeronde aanroep, een vrijgegeven master) is ook een nieuwe rij in een latere toestand, en die weigert de
#: begintoestand al, wat er ook vervangen wordt. Op de echte database gaat de bewaking tegen vervangen als
#: eerste af (migratie 0006 maakt de begintoestand eerder aan, en SQLite laat de laatst aangemaakte trigger
#: als eerste afgaan); de tests controleren dat aan de melding.
REPLACE_GUARDS = ("_no_replace", "_id_ascending", "_version_sequence", "_initial_status")

#: Wie een rij van migratie 0006 of 0007 vervangt via een van deze unieke sleutels, krijgt een eigen melding (zonder
#: "kan niet worden vervangen"): de regels "hooguit één" (een partiële unieke index) zeggen wat er al is, en
#: bij een document gaat de regel voor het volgende versienummer eerder af dan de bewaking tegen vervangen.
#: Ook dan verandert er niets (de tests vergelijken de hele database); alleen de reden luidt anders.
OWN_REFUSALS: dict[tuple[str, str], str] = {
    ("production_jobs", "ux_production_jobs_one_active"): "production_jobs: dit project heeft al een lopende productie",
    ("step_runs", "ux_step_runs_one_running"): "step_runs: deze stap wordt al uitgevoerd",
    ("provider_calls", "ux_provider_calls_one_fallback"): (
        "provider_calls: voor deze aanroep is al een reservemodel gebruikt"
    ),
    ("brand_masters", "ux_brand_masters_one_released"): "brand_masters: deze master heeft al een vrijgegeven versie",
    ("artifacts", "sqlite_autoindex_artifacts_1"): "artifacts: een nieuwe versie krijgt het volgende nummer",
    ("room_plates", "ux_room_plates_one_released"): "room_plates: deze kamerplaat heeft al een vrijgegeven versie",
}

#: Bij deze tabellen van migratie 0006 en 0007 ontwijkt een kopie van een rij een unieke sleutel via een andere
#: kolom dan de eerste vrije kolom van die sleutel, met deze waarde (``None``: het gewone verzonnen getal).
#: Een verzonnen waarde in die eerste kolom zou om een heel andere reden worden geweigerd: door een
#: CHECK-lijst (de soort document, de sleutel van een stap), door de regel dat een project bij één
#: inzending hoort, door de regel dat een reservemodel dezelfde vraag krijgt, door de regel dat een
#: stijlreferentie een proefstand-in is (sleutel ``MOCK-...``), of door de regel dat één bestand geen twee
#: kamerplaten kan zijn. 'release' en 'cover' komen in de testgegevens niet voor.
SIDESTEP_COLUMNS: dict[str, tuple[str, object]] = {
    "intake_submissions": ("intake_version", None),
    "production_steps": ("step_key", "release"),
    "provider_calls": ("attempt_no", None),
    "artifacts": ("scope", "cover"),
    "project_references": ("version_no", None),
    "room_plates": ("version_no", None),
}


def unguarded_twin(
    backend: Backend, target: Path, without: str | tuple[str, ...] = REPLACE_GUARDS
) -> sqlite3.Connection:
    """Een kopie van de database ZONDER één soort bewaking (de triggers waarvan de naam eindigt op ``without``).

    Daarop moet een aanval slagen. Zo is zeker dat een geweigerde aanval op de echte database een
    echte aanval was, en niet een opdracht die om een andere reden al ongeldig was.
    """
    backend.db.backup(target)
    conn = sqlite3.connect(target, isolation_level=None)
    names = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")]
    dropped = [name for name in names if name.endswith(without)]
    assert dropped, f"geen triggers gevonden die eindigen op {without}"
    for name in dropped:
        conn.execute(f"DROP TRIGGER {name}")
    return conn


@dataclass(frozen=True)
class Attack:
    what: str
    sql: str
    params: tuple
    victim: int  # het rowid van de rij die zou verdwijnen
    key: str | None  # de unieke index waarop de nieuwe rij botst; None = op het id zelf
    only_this: bool  # botst de nieuwe rij uitsluitend hierop?


def sidestep(shape: Shape, keep: UniqueKey | None) -> tuple[dict[str, object], list[str], bool]:
    """Hoe een kopie van een rij elke unieke sleutel ontwijkt, behalve ``keep``.

    Geeft terug: de kolommen die een nieuwe waarde krijgen, de voorwaarden waaraan de gekopieerde
    rij moet voldoen, en of het ontwijken volledig lukt. Het lukt niet als een sleutel alleen uit
    verwijzingen bestaat: een andere waarde zou dan om een heel andere reden worden geweigerd.
    """
    changed: dict[str, object] = {}
    where = [f"({keep.predicate})"] if keep and keep.predicate else []
    complete = True
    kept = keep.columns if keep else ()
    for number, other in enumerate(shape.unique_keys, start=1):
        if keep is not None and other.name == keep.name:
            continue
        free = [column for column in other.columns if column not in kept and column not in shape.foreign_columns]
        if other.predicate:
            where.append(f"NOT ({other.predicate})")  # kies rijen waarvoor die andere regel niet geldt
        elif free:
            column, value = SIDESTEP_COLUMNS.get(shape.name, (free[0], None))
            if column not in free:
                column, value = free[0], None
            if value is None:
                value = f"uniek-{number}" if column in shape.text_columns else 990_000 + number
            changed[column] = value
        else:
            complete = False
    return changed, where, complete


def replacing_inserts(conn: sqlite3.Connection, shape: Shape) -> list[Attack]:
    """Elke manier om met een INSERT een bestaande rij van deze tabel te vervangen."""
    attacks: list[Attack] = []

    # 1. Een rij toevoegen onder het id van een bestaande rij, via elke naam van dat id.
    changed, where, complete = sidestep(shape, None)
    for rowid, values in rows_of(conn, shape, " AND ".join(where) or "1"):
        data = tuple(changed.get(column, values[column]) for column in shape.data_columns)
        for name in ([shape.id_column] if shape.id_column else []) + list(ROWID_NAMES):
            for verb in ("INSERT OR REPLACE INTO", "REPLACE INTO"):
                sql = insert_sql(verb, shape.name, [name, *shape.data_columns])
                attacks.append(Attack(f"{verb} met {name} = {rowid}", sql, (rowid, *data), rowid, None, complete))
        # Het id als tekst of als kommagetal: de database rekent dat om naar hetzelfde id.
        sql = insert_sql("INSERT OR REPLACE INTO", shape.name, ["rowid", *shape.data_columns])
        attacks.append(Attack(f"rowid = '{rowid}' (tekst)", sql, (str(rowid), *data), rowid, None, complete))
        attacks.append(
            Attack(f"rowid = {float(rowid)} (kommagetal)", sql, (float(rowid), *data), rowid, None, complete)
        )

    # 2. Een nieuwe rij (nieuw id) die op één unieke sleutel botst met een bestaande rij.
    for key in shape.unique_keys:
        changed, where, complete = sidestep(shape, key)
        for rowid, values in rows_of(conn, shape, " AND ".join(where) or "1"):
            data = tuple(changed.get(column, values[column]) for column in shape.data_columns)
            for verb in ("INSERT OR REPLACE INTO", "REPLACE INTO"):
                sql = insert_sql(verb, shape.name, shape.data_columns)
                what = f"{verb} die botst op {key.name} van rij {rowid}"
                attacks.append(Attack(what, sql, data, rowid, key.name, complete))
    return attacks


# ----------------------------------------------------------------------------
# 1. Geschiedenis: INSERT OR REPLACE en REPLACE INTO
# ----------------------------------------------------------------------------


def test_insert_or_replace_cannot_rewrite_a_review(world: SimpleNamespace) -> None:
    """Het aangetoonde lek: een beoordeling "van afgekeurd naar goedgekeurd" overschrijven."""
    backend, review = world.backend, world.mila.review
    with closing(raw(backend)) as conn:
        before = dump(conn)
        for verb in ("INSERT OR REPLACE INTO", "REPLACE INTO"):
            message = refused(
                conn,
                f"{verb} reviews (id, image_id, verdict, scores, notes, reviewer, created_at)"
                " VALUES (?, ?, 'approved', '{}', 'vervalst', 'iemand', ?)",
                (review.id, review.image_id, NOW),
            )
            assert message == "reviews: dit id bestaat al; een bestaande beoordeling kan niet worden vervangen"
        assert dump(conn) == before

    stored = backend.reviews.list_reviews(review.image_id)
    assert [(item.id, item.verdict, item.notes) for item in stored] == [
        (review.id, "needs_changes", "Haar klopt niet.")
    ]
    assert backend.check_integrity() == []


def test_insert_or_replace_cannot_rewrite_a_scene_version(world: SimpleNamespace) -> None:
    """Het aangetoonde lek: de tekst van een oude scèneversie overschrijven."""
    backend, scene = world.backend, world.mila.scene
    first = backend.scenes.get_version(scene.id, 1)
    with closing(raw(backend)) as conn:
        before = dump(conn)
        by_id = refused(
            conn,
            "INSERT OR REPLACE INTO scene_versions (id, scene_id, version_no, title, story_text, created_at)"
            " VALUES (?, ?, 1, 'De tuin', 'vervalste tekst', ?)",
            (first.id, scene.id, NOW),
        )
        by_version = refused(
            conn,
            "REPLACE INTO scene_versions (scene_id, version_no, title, story_text, created_at)"
            " VALUES (?, 1, 'De tuin', 'vervalste tekst', ?)",
            (scene.id, NOW),
        )
        assert dump(conn) == before

    assert by_id == "scene_versions: dit id bestaat al; een bestaande versie kan niet worden vervangen"
    assert by_version == "scene_versions: deze versie bestaat al; een bestaande versie kan niet worden vervangen"
    assert backend.scenes.get_version(scene.id, 1) == first
    assert first.story_text == "Mila zoekt de ster."
    assert [version.version_no for version in backend.scenes.history(scene.id)] == [2, 1]


def test_no_history_table_accepts_an_insert_that_replaces_a_row(world: SimpleNamespace, tmp_path: Path) -> None:
    """Loopt ALLE tabellen met geschiedenis langs, en van elke tabel het id en elke unieke sleutel.

    De tabellen en hun sleutels worden uit de database zelf gelezen. Komt er later een tabel met
    geschiedenis bij zonder bewaking tegen vervangen, dan faalt deze test vanzelf.
    """
    backend = world.backend
    with closing(raw(backend)) as conn, closing(unguarded_twin(backend, tmp_path / "tweeling.db")) as twin:
        tables = history_tables(conn)
        assert set(tables) >= HISTORY_TABLES
        before = dump(conn)
        attempts = 0
        own_seen: set[tuple[str, str]] = set()
        for table in tables:
            shape = shape_of(conn, table)
            attacks = replacing_inserts(conn, shape)
            # Het id én elke unieke index van de tabel zijn aangevallen.
            assert {attack.key for attack in attacks} == {None, *(key.name for key in shape.unique_keys)}, table
            for attack in attacks:
                # Zonder de bewaking slaagt de aanval; bij een botsing op een index is de oude rij daarna weg.
                with undone(twin):
                    twin.execute(attack.sql, attack.params)
                    left = twin.execute(f"SELECT COUNT(*) FROM {table} WHERE rowid = ?", (attack.victim,)).fetchone()[0]
                    assert left == (1 if attack.key is None else 0), f"{table}: {attack.what} verving niets"
                # Met de bewaking weigert de database, en wel omdat er iets vervangen zou worden.
                message = refused(conn, attack.sql, attack.params)
                own = OWN_REFUSALS.get((table, attack.key or ""))
                if own is not None:
                    assert message == own, (attack.what, message)
                    own_seen.add((table, attack.key or ""))
                else:
                    assert message.startswith(f"{table}: ") and message.endswith("kan niet worden vervangen"), (
                        attack.what,
                        message,
                    )
                if attack.only_this:
                    about_the_id = "dit id bestaat al" in message or "deze rij bestaat al" in message
                    assert about_the_id == (attack.key is None), (attack.what, message)
                attempts += 1
        assert dump(conn) == before
    assert attempts > 500
    assert own_seen == set(OWN_REFUSALS)  # elke uitzondering is echt nodig (en dus ook echt geprobeerd)
    assert backend.check_integrity() == []


def test_hidden_rowid_of_a_scene_link_cannot_be_reused(world: SimpleNamespace, tmp_path: Path) -> None:
    """De koppeltabel tussen scèneversies en onderdelen heeft geen id-kolom, maar wel een verborgen rowid.

    Een nieuwe, op zichzelf geldige koppeling die het rowid van een bestaande koppeling opgeeft, zou
    die bestaande koppeling vervangen.
    """
    backend, mila = world.backend, world.mila
    sql = "INSERT OR REPLACE INTO scene_version_entities (rowid, scene_version_id, entity_id) VALUES (?, ?, ?)"
    with closing(raw(backend)) as conn, closing(unguarded_twin(backend, tmp_path / "tweeling.db")) as twin:
        before = dump(conn)
        rowid, version_id, entity_id = before["scene_version_entities"][0][:3]
        new_link = (rowid, mila.second_scene.version_id, mila.friend.id)
        assert (version_id, entity_id) != new_link[1:]

        twin.execute(sql, new_link)  # zonder bewaking: de oude koppeling is overschreven
        replaced = twin.execute(
            "SELECT scene_version_id, entity_id FROM scene_version_entities WHERE rowid = ?", (rowid,)
        ).fetchone()
        assert replaced == new_link[1:]

        for name in ROWID_NAMES:
            message = refused(conn, sql.replace("(rowid,", f"({name},"), new_link)
            assert message == "scene_version_entities: deze rij bestaat al; een bestaande rij kan niet worden vervangen"
        assert dump(conn) == before


def test_conflicting_insert_is_an_error_even_with_or_ignore_or_upsert(world: SimpleNamespace) -> None:
    """Bewust gevolg van de bewaking: op een tabel met geschiedenis geeft een botsende INSERT altijd een fout.

    Ook de varianten die een botsing normaal stil afhandelen. Op ``app_settings`` (geen geschiedenis)
    blijft een upsert gewoon werken; de applicatie gebruikt hem alleen daar.
    """
    backend, review = world.backend, world.mila.review
    values = "(id, image_id, verdict, created_at) VALUES (?, ?, 'approved', ?)"
    with closing(raw(backend)) as conn:
        before = dump(conn)
        for sql in (
            f"INSERT OR IGNORE INTO reviews {values}",
            f"INSERT INTO reviews {values} ON CONFLICT (id) DO NOTHING",
            f"INSERT INTO reviews {values} ON CONFLICT (id) DO UPDATE SET notes = 'vervalst'",
        ):
            refused(conn, sql, (review.id, review.image_id, NOW))
        assert dump(conn) == before

    backend.settings.set("laatste_naam", "Sanne")
    backend.settings.set("laatste_naam", "Noor")
    assert backend.settings.get("laatste_naam") == "Noor"


# ----------------------------------------------------------------------------
# 1b. Geschiedenis: het id ligt vast, en "hooguit één" geldt ook bij UPDATE OR REPLACE
# ----------------------------------------------------------------------------


def test_no_history_table_lets_an_update_renumber_or_replace_a_row(world: SimpleNamespace) -> None:
    """Een id is onder vier namen te wijzigen: de kolom zelf, ``rowid``, ``oid`` en ``_rowid_``.

    Een trigger "UPDATE OF id" let alleen op de eerste naam. En met UPDATE OR REPLACE naar het id van
    een andere rij zou die andere rij verdwijnen.
    """
    backend = world.backend
    with closing(raw(backend)) as conn:
        before = dump(conn)
        for table in history_tables(conn):
            shape = shape_of(conn, table)
            rowids = [row[0] for row in before[table]]
            assert len(rowids) >= 2, f"de testgegevens hebben te weinig rijen in {table}"
            unused = max(rowids) + 1000
            for name in ([shape.id_column] if shape.id_column else []) + list(ROWID_NAMES):
                refused(conn, f"UPDATE {table} SET {name} = ? WHERE rowid = ?", (unused, rowids[0]))
                refused(conn, f"UPDATE OR REPLACE {table} SET {name} = ? WHERE rowid = ?", (unused, rowids[0]))
                refused(conn, f"UPDATE OR REPLACE {table} SET {name} = ? WHERE rowid = ?", (rowids[0], rowids[-1]))
        assert dump(conn) == before


@pytest.mark.parametrize(
    "table",
    ["projects", "bible_entities", "scenes", "prompts", "prompt_versions", "images", "issues", "book_exports"],
)
def test_renumbering_was_possible_without_the_new_guard(world: SimpleNamespace, tmp_path: Path, table: str) -> None:
    """Tegenproef voor de vorige test: zonder de nieuwe triggers lukt hernummeren via ``rowid`` wél."""
    with closing(unguarded_twin(world.backend, tmp_path / "tweeling.db", "_id_immutable")) as twin:
        first, last = twin.execute(f"SELECT MIN(rowid), MAX(rowid) FROM {table}").fetchone()
        count = twin.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        twin.execute(f"UPDATE {table} SET rowid = ? WHERE rowid = ?", (last + 1000, first))
        assert twin.execute(f"SELECT COUNT(*) FROM {table} WHERE rowid = ?", (first,)).fetchone()[0] == 0
        # ... en met OR REPLACE naar een bestaand id verdwijnt er een rij.
        twin.execute(f"UPDATE OR REPLACE {table} SET rowid = ? WHERE rowid = ?", (last, last + 1000))
        assert twin.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == count - 1


def test_update_or_replace_cannot_push_out_the_chosen_image_the_approved_prompt_or_the_story(
    world: SimpleNamespace, tmp_path: Path
) -> None:
    """Zonder bewaking gooit UPDATE OR REPLACE de rij weg die "hooguit één" in de weg zit."""
    backend, mila = world.backend, world.mila
    story = backend.bible.get_singleton(mila.project.id, "story")
    other_chosen = backend.images.import_generated(
        mila.project.id, png_bytes("#224466", (70, 64)), "bos.png", scene_id=mila.second_scene.id, status="selected"
    )
    attacks = [
        # (opdracht, parameters, tabel, id van de rij die zou verdwijnen, melding)
        (
            "UPDATE OR REPLACE images SET status = 'selected' WHERE id = ?",
            (mila.candidate.id,),
            ("images", mila.chosen.id),
            "images: deze scène heeft al een gekozen beeld",
        ),
        (
            "UPDATE OR REPLACE images SET scene_id = ?, scene_version_id = ? WHERE id = ?",
            (mila.scene.id, mila.scene.version_id, other_chosen.id),
            ("images", mila.chosen.id),
            "images: deze scène heeft al een gekozen beeld",
        ),
        (
            "UPDATE OR REPLACE prompt_versions SET status = 'approved' WHERE id = ?",
            (mila.experiment.id,),
            ("prompt_versions", mila.approved.id),
            "prompt_versions: deze prompt heeft al een goedgekeurde versie",
        ),
        (
            "UPDATE OR REPLACE bible_entities SET kind = 'story' WHERE id = ?",
            (mila.friend.id,),
            ("bible_entities", story.id),
            "bible_entities: dit onderdeel bestaat al voor dit project",
        ),
    ]
    twin_path = tmp_path / "tweeling.db"
    with closing(raw(backend)) as conn, closing(unguarded_twin(backend, twin_path, "_on_update")) as twin:
        before = dump(conn)
        for sql, params, (table, victim), expected in attacks:
            with undone(twin):
                twin.execute(sql, params)
                assert twin.execute(f"SELECT COUNT(*) FROM {table} WHERE id = ?", (victim,)).fetchone()[0] == 0
            assert refused(conn, sql, params) == expected
            # Ook zonder OR REPLACE is het een fout (dat was het al: de unieke index).
            refused(conn, sql.replace("UPDATE OR REPLACE", "UPDATE"), params)
        assert dump(conn) == before

    # De gewone weg blijft werken: de services maken eerst plaats.
    assert backend.images.set_status(mila.candidate.id, "selected").status == "selected"
    assert backend.images.get(mila.chosen.id).status == "candidate"
    assert backend.prompts.set_status(mila.experiment.id, "approved").status == "approved"
    assert backend.prompts.get_version(mila.approved.id).status == "superseded"
    assert backend.check_integrity() == []


def test_new_rows_cannot_get_an_id_below_one(world: SimpleNamespace) -> None:
    """Zolang SQLite een id nog moet uitdelen, ziet een trigger -1. Daarom bestaan er geen id's onder de 1:
    anders zou een rij met zo'n id buiten de bewaking tegen vervangen vallen."""
    backend, mila = world.backend, world.mila
    with closing(raw(backend)) as conn:
        before = dump(conn)
        for table in history_tables(conn):
            shape = shape_of(conn, table)
            changed, where, complete = sidestep(shape, None)
            rowid, values = rows_of(conn, shape, " AND ".join(where) or "1")[0]
            # Een nieuwe rij begint in de begintoestand van zijn statusmachine (migratie 0006); de kopie dus ook.
            values = rows.as_new(conn, table, values)
            data = tuple(changed.get(column, values[column]) for column in shape.data_columns)
            with undone(conn):
                make_room(conn, world, table)
                for new_id in (0, -1, -5):
                    for verb in ("INSERT INTO", "INSERT OR REPLACE INTO"):
                        sql = insert_sql(verb, table, ["rowid", *shape.data_columns])
                        message = refused(conn, sql, (new_id, *data))
                        if complete:
                            assert message == f"{table}: een id moet 1 of hoger zijn", message
        # De koppeltabel zonder id-kolom: een nieuwe, geldige koppeling met een rowid onder de 1.
        message = refused(
            conn,
            "INSERT INTO scene_version_entities (rowid, scene_version_id, entity_id) VALUES (0, ?, ?)",
            (mila.second_scene.version_id, mila.friend.id),
        )
        assert message == "scene_version_entities: een rowid moet 1 of hoger zijn"
        assert dump(conn) == before


def test_application_connections_also_fire_delete_triggers_on_replace(world: SimpleNamespace) -> None:
    """Tweede slot op de deur: elke verbinding van de applicatie heeft ``recursive_triggers`` aan.

    Dan gaan bij een REPLACE ook de oude DELETE-triggers af. Hier is de nieuwe trigger weggehaald om
    te tonen dat de applicatie dan nog steeds geen beoordeling kan overschrijven.
    """
    backend, review = world.backend, world.mila.review
    with closing(backend.db.connect()) as conn:
        assert conn.execute("PRAGMA recursive_triggers").fetchone()[0] == 1
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with backend.db.read() as conn:
        assert conn.execute("PRAGMA recursive_triggers").fetchone()[0] == 1
    with backend.db.write() as conn:
        assert conn.execute("PRAGMA recursive_triggers").fetchone()[0] == 1
        conn.execute("DROP TRIGGER reviews_no_replace")

    deleted = "reviews: beoordelingen kunnen niet worden verwijderd"
    with pytest.raises(sqlite3.IntegrityError, match=deleted), backend.db.write() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO reviews (id, image_id, verdict, created_at) VALUES (?, ?, 'approved', ?)",
            (review.id, review.image_id, NOW),
        )
    assert backend.reviews.list_reviews(review.image_id)[0].verdict == "needs_changes"
    # En de controle zegt dat het eerste slot ontbreekt.
    assert backend.check_integrity() == [
        "De bewaking is onvolledig: trigger reviews_no_replace (tabel reviews) ontbreekt."
    ]


def test_every_connection_the_database_class_opens_gets_both_settings(
    world: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``foreign_keys`` en ``recursive_triggers`` gelden per verbinding en staan standaard uit.

    Elke verbinding die de applicatie opent krijgt ze: ook de verbinding die alleen leest, en de
    verbindingen die een kopie van de database wegschrijven (bevinding E van de onafhankelijke controle).
    """
    backend = world.backend
    seen: list[tuple[str, int, int]] = []
    genuine_connect = sqlite3.connect

    class Watched(sqlite3.Connection):
        def close(self) -> None:
            file = self.execute("PRAGMA database_list").fetchone()[2]
            settings = [self.execute(f"PRAGMA {name}").fetchone()[0] for name in ("foreign_keys", "recursive_triggers")]
            seen.append((Path(file).name if file else "in het geheugen", *settings))
            super().close()

    def watched_connect(*args: object, **kwargs: object) -> sqlite3.Connection:
        return genuine_connect(*args, factory=Watched, **kwargs)  # type: ignore[call-overload]

    monkeypatch.setattr(sqlite3, "connect", watched_connect)
    db_module._schema_reference.cache_clear()  # zodat ook de vergelijkingsdatabase opnieuw wordt opgebouwd
    with closing(backend.db.connect()), closing(backend.db.connect_readonly()):
        pass
    with backend.db.read(), backend.db.write():
        pass
    backend.db.migrate()
    backend.db.backup(tmp_path / "kopie.db")
    copy = db_module.Database(backend.db.standalone_copy(tmp_path / "los.db"))
    assert copy.integrity_problems(readonly=True) == [] and copy.schema_problems(readonly=True) == []
    assert backend.check_integrity() == []
    report = backend.create_backup()
    assert Backend.verify_backup(report.path) == []
    assert Backend.restore_backup(report.path, tmp_path / "teruggezet").ok
    monkeypatch.undo()

    assert len(seen) > 20
    assert {(foreign_keys, recursive) for _file, foreign_keys, recursive in seen} == {(1, 1)}, seen
    assert {file for file, *_settings in seen} == {"kinderboek.db", "kopie.db", "los.db", "in het geheugen"}


# ----------------------------------------------------------------------------
# 1c. Een id dat tussen twee berekeningen verandert (bevinding A van de onafhankelijke controle)
# ----------------------------------------------------------------------------


class Flip:
    """De SQL-functie ``flip(a, b)``: de eerste berekening geeft a, de tweede b, de derde weer a, ...

    SQLite rekent de expressie voor het id van een nieuwe rij twee keer uit: één keer voor de trigger
    vóór het toevoegen en één keer voor de rij zelf. Met ``random()`` is een aanval daarop een gok;
    hiermee is hij elke keer raak, en dus te testen.
    """

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.calls = 0
        conn.create_function("flip", 2, self)

    def __call__(self, first: object, second: object) -> object:
        self.calls += 1
        return first if self.calls % 2 else second


def make_room(conn: sqlite3.Connection, world: SimpleNamespace, table: str) -> None:
    """Plaats voor een nieuwe rij in de begintoestand, zoals de keten die maakt; gebruik binnen ``undone``.

    Een nieuwe productie begint in de wachtrij, en een project heeft hooguit één productie die niet is
    afgerond of geannuleerd. Een nieuwe uitvoering begint als 'running', bij een lopende stap zonder lopende
    uitvoering. In deze wereld heeft elk project een lopende productie met een lopende uitvoering. Hier gaat
    het werk aan het boek van Mila daarom eerst opzij, langs de toegestane overgangen: de uitvoering wordt
    onderbroken, en voor een nieuwe productie gaat de stap terug naar 'pending' en wordt de productie
    geannuleerd. Andere tabellen hebben geen plaats nodig.
    """
    if table not in ("production_jobs", "step_runs"):
        return
    production = world.mila.production
    (step_id,) = conn.execute("SELECT step_id FROM step_runs WHERE id = ?", (production.run,)).fetchone()
    rows.advance(conn, "step_runs", production.run, "interrupted")
    if table == "production_jobs":
        rows.advance(conn, "production_steps", step_id, "pending")
        rows.advance(conn, "production_jobs", production.job, "cancelled")


def valid_new_row(conn: sqlite3.Connection, shape: Shape, world: SimpleNamespace) -> tuple:
    """De waarden (zonder id) van een rij die gewoon toegevoegd mag worden: nergens een botsing."""
    changed, where, complete = sidestep(shape, None)
    # Sinds migratie 0005 hoort een nieuwe export bij een open exportpoging, en een "gelukte" poging bij de
    # export die hij opleverde. Een kopie van een bestaande rij botst daarop; een kopie van de open poging,
    # en een export bij die open poging, niet.
    if shape.name == "export_attempts":
        _rowid, values = rows_of(conn, shape, f"id = {world.mila.stopped.id}")[0]
        return tuple(values[column] for column in shape.data_columns)
    if shape.name == "book_exports":
        _rowid, values = rows_of(conn, shape, f"id = {world.mila.export.id}")[0]
        return tuple(world.mila.stopped.id if column == "attempt_id" else values[column] for column in shape.data_columns)
    if complete:
        _rowid, values = rows_of(conn, shape, " AND ".join(where) or "1")[0]
        # Sinds de herstelronde van S0 begint een nieuwe rij met een status in de begintoestand van zijn
        # statusmachine; voor een productie en een uitvoering moet er dan ook plaats zijn (``make_room``).
        values = rows.as_new(conn, shape.name, values)
        return tuple(changed.get(column, values[column]) for column in shape.data_columns)
    # De enige tabel waar een kopie van een rij niet volstaat: de sleutel bestaat uit alleen verwijzingen.
    assert shape.name == "scene_version_entities", shape.name
    return (world.mila.second_scene.version_id, world.mila.friend.id)


def test_id_that_changes_between_two_evaluations_cannot_replace_a_row(world: SimpleNamespace, tmp_path: Path) -> None:
    """Het lek uit de onafhankelijke controle, op ALLE tabellen met geschiedenis en via elke naam van het id.

    De trigger vóór het toevoegen krijgt een vrij id te zien (of "nog geen id"), de rij zelf krijgt het id
    van een bestaande rij. Op de tweeling ontbreekt alleen de controle NA het toevoegen: daar wordt de
    bestaande rij vervangen, ook al staat de controle vooraf er nog.
    """
    backend = world.backend
    twin_path = tmp_path / "tweeling.db"
    with closing(raw(backend)) as conn, closing(unguarded_twin(backend, twin_path, "_id_ascending")) as twin:
        flip, twin_flip = Flip(conn), Flip(twin)
        before = dump(conn)
        tables = history_tables(conn)
        assert set(tables) == HISTORY_TABLES
        attempts = 0
        for table in tables:
            shape = shape_of(conn, table)
            data = valid_new_row(conn, shape, world)
            rowids = [row[0] for row in before[table]]
            assert len(rowids) >= 2, table
            with undone(conn), undone(twin):
                # Plaats voor een nieuwe productie of uitvoering, op beide databases hetzelfde (zie make_room).
                make_room(conn, world, table)
                make_room(twin, world, table)
                for victim in (min(rowids), max(rowids)):  # de oudste rij en de rij met het hoogste id
                    expected = dict(zip(shape.data_columns, data, strict=True))
                    if shape.id_column:
                        expected[shape.id_column] = victim
                    for name in ([shape.id_column] if shape.id_column else []) + list(ROWID_NAMES):
                        for verb in ("INSERT OR REPLACE INTO", "REPLACE INTO"):
                            for seen_by_the_trigger in (max(rowids) + 1000, None):  # een vrij id, of nog geen id
                                columns = ", ".join(shape.data_columns)
                                marks = ", ".join("?" * len(shape.data_columns))
                                sql = f"{verb} {table} ({name}, {columns}) VALUES (flip(?, ?), {marks})"
                                params = (seen_by_the_trigger, victim, *data)

                                # Zonder de controle achteraf: de bestaande rij is vervangen (er is geen rij
                                # bijgekomen).
                                twin_flip.calls = 0
                                with undone(twin):
                                    twin.execute(sql, params)
                                    assert twin_flip.calls == 2
                                    replaced = rows_of(twin, shape, f"rowid = {victim}")
                                    assert replaced == [(victim, expected)], (table, sql)
                                    assert len(rows_of(twin, shape)) == len(rowids)

                                # Met de controle achteraf: geweigerd, en om de goede reden.
                                flip.calls = 0
                                message = refused(conn, sql, params)
                                assert flip.calls == 2
                                # "een bestaande?": sinds migratie 0006 ook "een bestaand oordeel" (qa_labels).
                                assert re.fullmatch(
                                    rf"{table}: een nieuw (id|rowid) moet hoger zijn dan elk bestaand (id|rowid);"
                                    r" een bestaande? \w+ kan niet worden vervangen",
                                    message,
                                ), (sql, message)
                                attempts += 1
        assert dump(conn) == before
    assert attempts > 400
    assert backend.check_integrity() == []


def test_reported_replace_with_random_no_longer_rewrites_history(world: SimpleNamespace) -> None:
    """Letterlijk de drie opdrachten waarmee de onafhankelijke controle een beoordeling, een scèneversie en
    een logboekregel overschreef.

    ``random()`` is een gok: soms komt er gewoon een rij bij (toevoegen mag altijd), maar een bestaande
    rij verandert nooit meer.
    """
    backend, mila = world.backend, world.mila
    version = backend.scenes.get_version(mila.scene.id, 1)
    wobble = "CASE WHEN random() % 2 THEN ? ELSE 900000 + abs(random() % 100000) END"
    statements = [
        (
            "INSERT OR REPLACE INTO reviews (id, image_id, verdict, scores, notes, reviewer, created_at)"
            f" VALUES ({wobble}, ?, 'approved', '{{}}', 'VERVALST', 'iemand', ?)",
            (mila.review.id, mila.review.image_id, NOW),
        ),
        (
            "REPLACE INTO scene_versions (id, scene_id, version_no, title, story_text, created_at)"
            f" VALUES ({wobble}, ?, 70 + abs(random() % 100000), 'De tuin', 'VERVALSTE TEKST', ?)",
            (version.id, mila.scene.id, NOW),
        ),
        (
            f"INSERT OR REPLACE INTO events (id, action, occurred_at) VALUES ({wobble}, 'vervalst.logboek', ?)",
            (1, NOW),
        ),
    ]
    outcomes: Counter[str] = Counter()
    with closing(raw(backend)) as conn:
        before = dump(conn)
        for sql, params in statements:
            for _ in range(200):
                try:
                    conn.execute(sql, params)
                    outcomes["toegevoegd"] += 1
                except sqlite3.IntegrityError:
                    outcomes["geweigerd"] += 1
        after = dump(conn)
    for table, old_rows in before.items():
        if table != GUARD_TABLE:
            assert after[table][: len(old_rows)] == old_rows, table  # elke rij van vooraf staat er nog, ongewijzigd
    assert outcomes["geweigerd"] > 300  # bij elke berekening het bestaande id: de helft van de pogingen of meer
    assert backend.reviews.list_reviews(mila.review.image_id)[-1].notes == "Haar klopt niet."
    assert backend.scenes.get_version(mila.scene.id, 1).story_text == "Mila zoekt de ster."
    assert backend.check_integrity() == []


def test_sqlite_evaluates_the_id_of_a_new_row_twice_and_everything_else_once(world: SimpleNamespace) -> None:
    """De twee feiten over SQLite waar de bewaking op leunt, vastgelegd op de echte tabellen.

    1. Bij ``INSERT ... VALUES`` wordt de expressie voor het id twee keer uitgerekend. Daarom is er een
       controle NA het toevoegen.
    2. Elke andere kolom wordt één keer uitgerekend, en bij UPDATE ook het id. Daarom volstaat voor de
       andere unieke sleutels, voor de grens tussen projecten en voor "het id ligt vast" een controle vooraf.

    Verandert een latere SQLite hier iets aan, dan faalt deze test en moet de bewaking opnieuw worden bekeken.
    """
    backend = world.backend
    counts: Counter[str] = Counter()

    def tick(label: str, value: object) -> object:
        counts[label] += 1
        return value

    with closing(raw(backend)) as conn:
        conn.create_function("tick", 2, tick)
        before = dump(conn)
        for table in history_tables(conn):
            shape = shape_of(conn, table)
            data = valid_new_row(conn, shape, world)
            new_id = max(row[0] for row in before[table]) + 1
            columns = ", ".join(shape.data_columns)
            marks = ", ".join(["tick(?, ?)"] * (len(shape.data_columns) + 1))
            params = [part for pair in zip(["id", *shape.data_columns], [new_id, *data], strict=True) for part in pair]
            with undone(conn):
                make_room(conn, world, table)  # plaats voor een nieuwe productie of uitvoering
                for verb in ("INSERT INTO", "INSERT OR REPLACE INTO"):
                    counts.clear()
                    with undone(conn):
                        conn.execute(f"{verb} {table} (rowid, {columns}) VALUES ({marks})", params)
                    assert counts == {"id": 2, **dict.fromkeys(shape.data_columns, 1)}, (table, verb, counts)

        # UPDATE: alleen te meten waar niet elke wijziging al wordt geweigerd.
        guarded = [row[0] for row in conn.execute("SELECT tbl_name FROM sqlite_master WHERE name LIKE '%id_immutable'")]
        # 8 tot migratie 0005; daar kwam export_attempts bij. Migratie 0006 voegt er 8 toe: de 7 nieuwe tabellen
        # waarin nog iets mag wijzigen, en issues_check_id_immutable (het nummer van de controle ligt vast).
        # Migratie 0007 voegt er 1 toe: van een kamerplaat kan alleen de status (en de notitie) nog wijzigen.
        assert len(guarded) == 18
        # Een afgeronde uitvoering of aanroep weigert elke wijziging (migratie 0006); die hebben dus een open rij nodig.
        still_open = {"step_runs": "status = 'running'", "provider_calls": "status = 'started'"}
        for table in guarded:
            (rowid,) = conn.execute(f"SELECT MIN(rowid) FROM {table} WHERE {still_open.get(table, '1')}").fetchone()
            counts.clear()
            conn.execute(f"UPDATE {table} SET rowid = tick('id', rowid) WHERE rowid = ?", (rowid,))
            assert counts == {"id": 1}, (table, counts)
        assert dump(conn) == before


def test_value_that_changes_between_evaluations_cannot_replace_a_row_through_another_key(
    world: SimpleNamespace, tmp_path: Path
) -> None:
    """Dezelfde truc op een andere unieke sleutel dan het id (bijvoorbeeld het versienummer).

    Daar werkt hij niet: zo'n kolom wordt maar één keer uitgerekend, dus de trigger vóór het toevoegen
    ziet precies wat er wordt geschreven. Ziet hij de botsende waarde, dan weigert hij; ziet hij de vrije
    waarde, dan is er geen botsing en komt er hooguit een rij bij.
    """
    backend = world.backend
    with closing(raw(backend)) as conn, closing(unguarded_twin(backend, tmp_path / "tweeling.db")) as twin:
        flip, twin_flip = Flip(conn), Flip(twin)
        before = dump(conn)
        tried: set[str] = set()
        for table in history_tables(conn):
            shape = shape_of(conn, table)
            for attack in replacing_inserts(conn, shape):
                key = next((key for key in shape.unique_keys if key.name == attack.key), None)
                wobbling = [column for column in (key.columns if key else ()) if column not in shape.foreign_columns]
                if not wobbling or not attack.sql.startswith("REPLACE"):
                    continue
                column = wobbling[0]
                position = shape.data_columns.index(column)
                clashing = attack.params[position]
                free = "vrij" if column in shape.text_columns else 990_700
                marks = ", ".join("flip(?, ?)" if name == column else "?" for name in shape.data_columns)
                sql = f"REPLACE INTO {table} ({', '.join(shape.data_columns)}) VALUES ({marks})"
                victim = rows_of(conn, shape, f"rowid = {attack.victim}")

                def params(first: object, second: object, attack: Attack = attack, position: int = position) -> tuple:
                    return (*attack.params[:position], first, second, *attack.params[position + 1 :])

                # De tegenproef: zonder bewaking verdringt de botsende waarde de bestaande rij.
                twin_flip.calls = 0
                with undone(twin):
                    twin.execute(sql, params(clashing, free))
                    assert twin_flip.calls == 1
                    assert rows_of(twin, shape, f"rowid = {attack.victim}") == []

                # De trigger ziet de botsende waarde: geweigerd.
                flip.calls = 0
                message = refused(conn, sql, params(clashing, free))
                own = OWN_REFUSALS.get((table, attack.key or ""))
                assert flip.calls == 1 and (message == own if own else message.endswith("kan niet worden vervangen")), (
                    sql,
                    message,
                )

                # De trigger ziet de vrije waarde, en die wordt ook geschreven: er wordt niets vervangen.
                flip.calls = 0
                with undone(conn):
                    # Om een andere reden ongeldig (een waarde die de tabel niet kent) is ook goed.
                    with suppress(sqlite3.IntegrityError):
                        conn.execute(sql, params(free, clashing))
                    assert flip.calls == 1
                    assert rows_of(conn, shape, f"rowid = {attack.victim}") == victim, (sql, attack.what)
                tried.add(f"{table}.{column}")
        assert dump(conn) == before
    assert tried >= {
        "bible_entities.kind",
        "bible_entity_versions.version_no",
        "scene_versions.version_no",
        "prompt_versions.version_no",
        "bible_snapshots.version_no",
        "book_layout_versions.version_no",
        "print_spec_versions.product_id",
        "room_plates.plate_key",
    }, tried


@pytest.mark.parametrize("table", ["scenes", "prompts", "bible_entities"])
def test_replace_cannot_move_a_row_to_another_project(world: SimpleNamespace, tmp_path: Path, table: str) -> None:
    """Een rij "verplaatsen" door hem te vervangen door een kopie met een ander project.

    UPDATE is al dicht; dit is dezelfde verplaatsing via INSERT OR REPLACE met een wisselend id.
    """
    backend, mila, noor = world.backend, world.mila, world.noor
    row_id = {"scenes": mila.scene.id, "prompts": mila.prompt.id, "bible_entities": mila.hero.id}[table]
    twin_path = tmp_path / "tweeling.db"
    with closing(raw(backend)) as conn, closing(unguarded_twin(backend, twin_path, "_id_ascending")) as twin:
        Flip(conn), Flip(twin)
        shape = shape_of(conn, table)
        before = dump(conn)
        _rowid, values = rows_of(conn, shape, f"id = {row_id}")[0]
        moved = {**values, "project_id": noor.project.id}
        if "scene_id" in moved:
            moved["scene_id"] = None  # een prompt hoeft niet bij een scène te horen
        columns = ", ".join(shape.data_columns)
        marks = ", ".join("?" * len(shape.data_columns))
        sql = f"INSERT OR REPLACE INTO {table} (id, {columns}) VALUES (flip(NULL, ?), {marks})"
        params = (row_id, *(moved[column] for column in shape.data_columns))

        twin.execute(sql, params)  # zonder de controle achteraf: de rij hoort nu bij het andere project
        assert twin.execute(f"SELECT project_id FROM {table} WHERE id = ?", (row_id,)).fetchone()[0] == noor.project.id

        message = refused(conn, sql, params)
        assert message.startswith(f"{table}: een nieuw id moet hoger zijn dan elk bestaand id")
        assert dump(conn) == before
    assert backend.check_integrity() == []


def test_helper_table_of_the_guard_keeps_exactly_its_rows(world: SimpleNamespace, tmp_path: Path) -> None:
    """De hulptabel van de bewaking: er kan geen regel bij of af, en een regel kan niet van naam of plek wisselen.

    Alleen de waarde kan wijzigen (dat moeten de triggers van de andere tabellen kunnen), en die waarde is
    voor een aanvaller niets waard: hij wordt vóór elk gebruik opnieuw berekend.
    """
    backend, review = world.backend, world.mila.review
    with closing(raw(backend)) as conn:
        before = dump(conn)
        assert {row[1] for row in before[GUARD_TABLE]} == HISTORY_TABLES == set(history_tables(conn))
        (rowid, name, _value), (other_rowid, other_name, _other_value) = before[GUARD_TABLE][:2]

        no_insert = "id_watermarks: deze hulptabel hoort bij de bewaking; er kan geen regel worden toegevoegd"
        for sql, params in (
            ("INSERT INTO id_watermarks (table_name, max_id) VALUES ('nieuw', 0)", ()),
            ("INSERT OR REPLACE INTO id_watermarks (table_name, max_id) VALUES (?, 0)", (name,)),
            ("REPLACE INTO id_watermarks (rowid, table_name, max_id) VALUES (?, 'nieuw', 0)", (rowid,)),
            ("INSERT OR IGNORE INTO id_watermarks (table_name, max_id) VALUES (?, 0)", (name,)),
            (
                "INSERT INTO id_watermarks (table_name, max_id) VALUES (?, 0)"
                " ON CONFLICT (table_name) DO UPDATE SET max_id = 0",
                (name,),
            ),
        ):
            assert refused(conn, sql, params) == no_insert
        assert refused(conn, "DELETE FROM id_watermarks WHERE table_name = ?", (name,)) == (
            "id_watermarks: deze hulptabel hoort bij de bewaking; een regel kan niet worden verwijderd"
        )
        for sql, params in (
            ("UPDATE id_watermarks SET table_name = 'anders' WHERE table_name = ?", (name,)),
            ("UPDATE OR REPLACE id_watermarks SET table_name = ? WHERE table_name = ?", (other_name, name)),
            *(
                (f"UPDATE id_watermarks SET {alias} = ? WHERE table_name = ?", (rowid + 1000, name))
                for alias in ROWID_NAMES
            ),
            ("UPDATE OR REPLACE id_watermarks SET rowid = ? WHERE table_name = ?", (other_rowid, name)),
        ):
            assert refused(conn, sql, params) == (
                "id_watermarks: deze hulptabel hoort bij de bewaking; alleen de waarde van een regel kan wijzigen"
            )
        assert dump(conn) == before

        # De waarde vervalsen helpt niet: de aanval wordt nog steeds geweigerd ...
        flip = Flip(conn)
        for tampered in (0, -1, 2**63 - 1):
            conn.execute("UPDATE id_watermarks SET max_id = ?", (tampered,))
            flip.calls = 0
            message = refused(
                conn,
                "INSERT OR REPLACE INTO reviews (id, image_id, verdict, created_at)"
                " VALUES (flip(NULL, ?), ?, 'approved', ?)",
                (review.id, review.image_id, NOW),
            )
            assert message.startswith("reviews: een nieuw id moet hoger zijn dan elk bestaand id")
    # ... en het gewone werk heeft er geen last van, ook niet met de hoogst mogelijke waarde erin.
    assert backend.reviews.add_review(review.image_id, "approved").id > review.id
    assert backend.reviews.list_reviews(review.image_id)[-1].verdict == "needs_changes"
    assert backend.check_integrity() == []

    # Ontbreekt een regel toch (hier: op een kopie waar de bewaking van de hulptabel zelf is weggehaald),
    # dan gaat die tabel dicht in plaats van open, en zegt de controle waarom.
    copy_dir = tmp_path / "kopie"
    shutil.copytree(backend.data_dir, copy_dir)
    with closing(sqlite3.connect(copy_dir / "kinderboek.db", isolation_level=None)) as conn:
        conn.execute("DROP TRIGGER id_watermarks_no_delete")
        conn.execute("DELETE FROM id_watermarks WHERE table_name = 'reviews'")
        message = refused(
            conn,
            "INSERT INTO reviews (image_id, verdict, created_at) VALUES (?, 'approved', ?)",
            (review.image_id, NOW),
        )
        assert message == (
            "reviews: de hulptabel id_watermarks mist de regel voor deze tabel; er kan niets worden toegevoegd"
        )
    assert Backend(copy_dir).check_integrity() == [
        "De bewaking is onvolledig: trigger id_watermarks_no_delete (tabel id_watermarks) ontbreekt.",
        "De bewaking is onvolledig: de hulptabel id_watermarks mist de regel voor tabel reviews."
        " In die tabel kan niets meer worden toegevoegd.",
    ]


# ----------------------------------------------------------------------------
# 2. Projecten: een rij wisselt niet van project en wijst niet naar een ander project
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("table", "message"),
    [
        ("scenes", "scenes: een scène kan niet naar een ander project worden verplaatst"),
        ("prompts", "prompts: een prompt kan niet naar een ander project worden verplaatst"),
        ("bible_entities", "bible_entities: een onderdeel kan niet naar een ander project worden verplaatst"),
    ],
)
def test_scene_prompt_and_bible_entity_cannot_be_moved_to_another_project(
    world: SimpleNamespace, table: str, message: str
) -> None:
    """Het aangetoonde lek: met losse SQL het project van een scène, prompt of Story Bible-onderdeel wijzigen."""
    backend, mila, noor = world.backend, world.mila, world.noor
    row_id = {"scenes": mila.scene.id, "prompts": mila.prompt.id, "bible_entities": mila.hero.id}[table]
    with closing(raw(backend)) as conn:
        before = dump(conn)
        for sql, params in (
            (f"UPDATE {table} SET project_id = ? WHERE id = ?", (noor.project.id, row_id)),
            (f"UPDATE OR REPLACE {table} SET project_id = ? WHERE id = ?", (noor.project.id, row_id)),
            (
                f"UPDATE {table} SET (project_id, is_archived) = (?, is_archived) WHERE id = ?",
                (noor.project.id, row_id),
            ),
            (
                f"UPDATE {table} SET project_id = p.id FROM projects AS p WHERE p.id = ? AND {table}.id = ?",
                (noor.project.id, row_id),
            ),
            (f"UPDATE {table} SET project_id = ? WHERE id = ?", (987_654, row_id)),  # een project dat niet bestaat
        ):
            assert refused(conn, sql, params) == message
        conn.execute(f"UPDATE {table} SET project_id = project_id WHERE id = ?", (row_id,))  # niets wijzigen mag
        assert dump(conn) == before

    assert [scene.id for scene in backend.scenes.list(noor.project.id)] == [noor.scene.id, noor.second_scene.id]
    assert [prompt.id for prompt in backend.prompts.list(noor.project.id)] == [noor.prompt.id]
    assert mila.hero.id not in [entity.id for entity in backend.bible.list_entities(noor.project.id)]


def test_no_table_lets_a_row_change_project(world: SimpleNamespace) -> None:
    """Loopt ALLE tabellen met een project langs (uit het schema gelezen), en daarvan elke rij."""
    backend, mila, noor = world.backend, world.mila, world.noor
    with closing(raw(backend)) as conn:
        tables = [name for name in table_names(conn) if "project_id" in shape_of(conn, name).columns]
        assert set(tables) >= PROJECT_TABLES
        before = dump(conn)
        for table in tables:
            own_rows = conn.execute(f"SELECT rowid FROM {table} WHERE project_id = ?", (mila.project.id,))
            rowids = [row[0] for row in own_rows]
            assert rowids, f"de testgegevens hebben geen rij in {table}"
            for rowid in rowids:
                for verb in ("UPDATE", "UPDATE OR REPLACE"):
                    refused(conn, f"{verb} {table} SET project_id = ? WHERE rowid = ?", (noor.project.id, rowid))
        assert dump(conn) == before


IMAGE_SQL = (
    "INSERT INTO images (project_id, kind, sha256, file_ext, mime_type, byte_size, width, height,"
    " scene_id, scene_version_id, prompt_version_id, status, created_at)"
    " VALUES (?, 'generated', ?, 'png', 'image/png', 10, 1, 1, ?, ?, ?, 'candidate', ?)"
)
ISSUE_SQL = (
    "INSERT INTO issues (image_id, review_id, entity_id, compared_image_id, resolved_in_image_id,"
    " category, severity, description, created_at, updated_at)"
    " VALUES (?, ?, ?, ?, ?, 'character', 'low', 'x', ?, ?)"
)
LAYOUT_SQL = "INSERT INTO book_layout_versions (project_id, version_no, data, created_at) VALUES (?, 99, ?, ?)"
#: Sinds migratie 0005 hoort een export bij een open exportpoging van hetzelfde project en dezelfde maker,
#: met de nieuwste bevestigde maten: daarom staan poging, maten en maker erbij. Sinds migratie 0006 (deel 8)
#: is een drukklaar boek na een beoordeling alleen van precies de goedgekeurde versie: daarom de fingerprint.
EXPORT_SQL = (
    "INSERT INTO book_exports (project_id, layout_version_id, print_spec_version_id, attempt_id, page_count,"
    " interior_sha256, interior_bytes, cover_sha256, cover_bytes, fingerprint, manifest, created_by, created_at)"
    f" VALUES (?, ?, ?, ?, 24, ?, 10, ?, 10, ?, '{{}}', '{TEST_ACTOR}', ?)"
)
SHA = "a" * 64


def links_across_projects(
    own: SimpleNamespace, other: SimpleNamespace, first_version_id: int, review_of_other_image: int
) -> list[tuple[str, str, tuple, tuple]]:
    """Elke verwijzing waarbij beide kanten bij een project horen.

    Per regel: (omschrijving, opdracht, parameters die naar ``other`` wijzen, dezelfde opdracht binnen
    het eigen project). Die laatste moet slagen: zo is zeker dat alleen de verwijzing het probleem is.
    """
    project = own.project.id
    scene, version = own.scene.id, own.scene.version_id
    return [
        (
            "scèneversie noemt een onderdeel van een ander project",
            "INSERT INTO scene_version_entities (scene_version_id, entity_id) VALUES (?, ?)",
            (own.second_scene.version_id, other.hero.id),
            (own.second_scene.version_id, own.friend.id),
        ),
        (
            "nieuwe prompt bij een scène van een ander project",
            "INSERT INTO prompts (project_id, scene_id, name, created_at) VALUES (?, ?, 'x', ?)",
            (project, other.scene.id, NOW),
            (project, scene, NOW),
        ),
        (
            "prompt verplaatst naar een scène van een ander project",
            "UPDATE prompts SET scene_id = ? WHERE id = ?",
            (other.scene.id, own.prompt.id),
            (own.second_scene.id, own.prompt.id),
        ),
        (
            "promptversie bouwt voort op een versie van een ander project",
            "INSERT INTO prompt_versions (prompt_id, version_no, text, based_on_version_id, created_at)"
            " VALUES (?, 99, 'x', ?, ?)",
            (own.prompt.id, other.approved.id, NOW),
            (own.prompt.id, own.approved.id, NOW),
        ),
        (
            "nieuw beeld bij een scène van een ander project",
            IMAGE_SQL,
            (project, SHA, other.scene.id, other.scene.version_id, None, NOW),
            (project, SHA, scene, version, None, NOW),
        ),
        (
            "nieuw beeld met een scèneversie van een ander project",
            IMAGE_SQL,
            (project, SHA, scene, other.scene.version_id, None, NOW),
            (project, SHA, scene, first_version_id, None, NOW),
        ),
        (
            "nieuw beeld met een promptversie van een ander project",
            IMAGE_SQL,
            (project, SHA, scene, version, other.approved.id, NOW),
            (project, SHA, scene, version, own.approved.id, NOW),
        ),
        (
            "beeld verplaatst naar een scène van een ander project",
            "UPDATE images SET scene_id = ?, scene_version_id = ? WHERE id = ?",
            (other.scene.id, other.scene.version_id, own.candidate.id),
            (own.second_scene.id, own.second_scene.version_id, own.candidate.id),
        ),
        (
            "beeld krijgt een scèneversie van een ander project",
            "UPDATE images SET scene_version_id = ? WHERE id = ?",
            (other.scene.version_id, own.candidate.id),
            (first_version_id, own.candidate.id),
        ),
        (
            "beeld krijgt een promptversie van een ander project",
            "UPDATE images SET prompt_version_id = ? WHERE id = ?",
            (other.approved.id, own.candidate.id),
            (own.experiment.id, own.candidate.id),
        ),
        (
            "referentiebeeld gekoppeld aan een onderdeel van een ander project",
            "INSERT INTO image_entities (image_id, entity_id) VALUES (?, ?)",
            (own.reference.id, other.hero.id),
            (own.reference.id, own.friend.id),
        ),
        (
            "koppeling van een referentiebeeld omgezet naar een onderdeel van een ander project",
            "UPDATE image_entities SET entity_id = ? WHERE image_id = ?",
            (other.hero.id, own.reference.id),
            (own.friend.id, own.reference.id),
        ),
        (
            "koppeling van een onderdeel omgezet naar een beeld van een ander project",
            "UPDATE image_entities SET image_id = ? WHERE image_id = ?",
            (other.reference.id, own.reference.id),
            (own.chosen.id, own.reference.id),
        ),
        (
            "fout verwijst naar de beoordeling van een ander beeld",
            ISSUE_SQL,
            (own.chosen.id, review_of_other_image, None, None, None, NOW, NOW),
            (own.chosen.id, own.review.id, None, None, None, NOW, NOW),
        ),
        (
            "fout verwijst naar een onderdeel van een ander project",
            ISSUE_SQL,
            (own.chosen.id, None, other.hero.id, None, None, NOW, NOW),
            (own.chosen.id, None, own.friend.id, None, None, NOW, NOW),
        ),
        (
            "fout vergelijkt met een beeld van een ander project",
            ISSUE_SQL,
            (own.chosen.id, None, None, other.chosen.id, None, NOW, NOW),
            (own.chosen.id, None, None, own.reference.id, None, NOW, NOW),
        ),
        (
            "nieuwe fout is opgelost in een beeld van een ander project",
            ISSUE_SQL,
            (own.chosen.id, None, None, None, other.chosen.id, NOW, NOW),
            (own.chosen.id, None, None, None, own.candidate.id, NOW, NOW),
        ),
        (
            "bestaande fout wordt opgelost in een beeld van een ander project",
            "UPDATE issues SET status = 'resolved', resolved_in_image_id = ? WHERE id = ?",
            (other.chosen.id, own.issue.id),
            (own.candidate.id, own.issue.id),
        ),
        (
            "export verwijst naar de opmaak van een ander project",
            EXPORT_SQL,
            (project, other.layout.id, own.spec.id, own.stopped.id, SHA, SHA, own.production.fingerprint, NOW),
            (project, own.layout.id, own.spec.id, own.stopped.id, SHA, SHA, own.production.fingerprint, NOW),
        ),
        (
            "opmaak gebruikt het omslagbeeld van een ander project",
            LAYOUT_SQL,
            (project, json.dumps({"cover": {"image_id": other.chosen.id}}), NOW),
            (project, json.dumps({"cover": {"image_id": own.chosen.id}}), NOW),
        ),
        (
            "opmaak noemt een scène van een ander project",
            LAYOUT_SQL,
            (project, json.dumps({"scenes": {str(scene): {}, str(other.scene.id): {}}}), NOW),
            (project, json.dumps({"scenes": {str(scene): {}, str(own.second_scene.id): {}}}), NOW),
        ),
    ]


def layout_links_of_a_v2_book(own: SimpleNamespace, other: SimpleNamespace) -> list[tuple[str, str, tuple, tuple]]:
    """De twee verwijzingen die de opmaak van een V2-boek erbij heeft (migratie 0007, deel 5), in dezelfde vorm.

    Apart van ``links_across_projects``: die lijst is ook de proef van ``check_integrity`` op oude, scheve rijen,
    en die leest deze twee nog niet (``_LAYOUT_CHECKS`` in core/backend.py). De database weigert ze wel.
    """
    project, scene = own.project.id, own.scene.id

    def portrait(image_id: int) -> str:
        return json.dumps({"format": "v2", "portrait": {"image_id": image_id, "names": ["Mila"]}})

    def search(*scene_ids: int) -> str:
        items = [{"text": "de rode bal", "scene_id": scene_id, "x": 0.4, "y": 0.6} for scene_id in scene_ids]
        return json.dumps({"format": "v2", "search": {"items": items}})

    return [
        (
            "opmaak gebruikt het gezinsportret van een ander project",
            LAYOUT_SQL,
            (project, portrait(other.reference.id), NOW),
            (project, portrait(own.reference.id), NOW),
        ),
        (
            "opmaak laat zoeken in een scène van een ander project",
            LAYOUT_SQL,
            (project, search(scene, other.scene.id), NOW),
            (project, search(scene, own.second_scene.id), NOW),
        ),
    ]


@pytest.mark.parametrize("connection", ["kaal", "applicatie"])
def test_no_row_can_point_to_something_of_another_project(world: SimpleNamespace, connection: str) -> None:
    """Elke verwijzing tussen twee dingen die bij een project horen, bij toevoegen én bij wijzigen.

    Hieronder valt het aangetoonde lek: een beeld met losse SQL bij de scène van een ander project hangen.
    """
    backend, mila, noor = world.backend, world.mila, world.noor
    first_version_id = backend.scenes.get_version(mila.scene.id, 1).id
    review_of_other_image = backend.reviews.add_review(mila.candidate.id, "approved").id  # zelfde project, ander beeld
    links = links_across_projects(mila, noor, first_version_id, review_of_other_image)
    links += layout_links_of_a_v2_book(mila, noor)
    links.append(  # de versie van een andere scène is ook binnen één project fout
        (
            "beeld krijgt alleen een andere scène, de versie hoort er dan niet meer bij",
            "UPDATE images SET scene_id = ? WHERE id = ?",
            (mila.second_scene.id, mila.candidate.id),
            (mila.scene.id, mila.candidate.id),
        )
    )
    with closing(raw(backend) if connection == "kaal" else backend.db.connect()) as conn:
        before = dump(conn)
        for what, sql, foreign, own in links:
            with undone(conn):
                conn.execute(sql, own)
            message = refused(conn, sql, foreign)
            assert "hoort niet bij" in message or "horen niet bij" in message, (what, message)
        assert dump(conn) == before
    assert backend.check_integrity() == []


def test_link_to_something_that_does_not_exist_is_refused_too(world: SimpleNamespace) -> None:
    """Een kale verbinding controleert geen verwijzingen (``foreign_keys`` staat uit).

    Zonder deze regel kon een rij naar een id wijzen dat nog niet bestaat; krijgt later iets van een
    ander project dat id, dan is de koppeling tussen twee projecten er alsnog.
    """
    backend, mila = world.backend, world.mila
    nothing = SimpleNamespace(id=987_654, version_id=987_654)
    ghost = SimpleNamespace(
        hero=nothing, scene=nothing, approved=nothing, chosen=nothing, reference=nothing, layout=nothing
    )
    first_version_id = backend.scenes.get_version(mila.scene.id, 1).id
    links = links_across_projects(mila, ghost, first_version_id, nothing.id) + layout_links_of_a_v2_book(mila, ghost)
    with closing(raw(backend)) as conn:
        before = dump(conn)
        for what, sql, missing, _own in links:
            message = refused(conn, sql, missing)
            assert "hoort niet bij" in message or "horen niet bij" in message, (what, message)
        assert dump(conn) == before


# ----------------------------------------------------------------------------
# 2b. De opmaak van een boek: een verwijzing verstopt achter een dubbele sleutel (bevinding C)
# ----------------------------------------------------------------------------


def hidden_layout_references(own: SimpleNamespace, other: SimpleNamespace) -> list[tuple[str, str, int, str]]:
    """Opmaakdocumenten waarin één keer een beeld of scène van ``other`` staat, verstopt.

    Per regel: (omschrijving, "cover" of "scenes", het id waar het om gaat, de JSON-tekst).

    Staat een sleutel twee keer in een JSON-document, dan leest de ene lezer de eerste en de andere de
    laatste (Python, en dus de applicatie, leest de laatste). Een sleutel kan ook met een escape zijn
    geschreven: ``"c\u006fver"`` is voor elke lezer gewoon ``cover``.
    """
    mine, theirs = own.chosen.id, other.chosen.id
    here, there = own.scene.id, other.scene.id
    escaped_there = "".join(f"\\u00{ord(digit):02x}" for digit in str(there))
    return [
        ("omslag twee keer, het andere project eerst", "cover", theirs, f'{{"cover": {{"image_id": {theirs}}}, "cover": {{"image_id": {mine}}}}}'),
        ("omslag twee keer, het andere project laatst", "cover", theirs, f'{{"cover": {{"image_id": {mine}}}, "cover": {{"image_id": {theirs}}}}}'),
        ("beeld twee keer, het andere project eerst", "cover", theirs, f'{{"cover": {{"image_id": {theirs}, "image_id": {mine}}}}}'),
        ("beeld twee keer, het andere project laatst", "cover", theirs, f'{{"cover": {{"image_id": {mine}, "image_id": {theirs}}}}}'),
        ("omslag met een escape, eerst", "cover", theirs, f'{{"c\\u006fver": {{"image_id": {theirs}}}, "cover": {{"image_id": {mine}}}}}'),
        ("omslag met een escape, laatst", "cover", theirs, f'{{"cover": {{"image_id": {mine}}}, "c\\u006fver": {{"image_id": {theirs}}}}}'),
        ("beeld met een escape", "cover", theirs, f'{{"cover": {{"image_id": {mine}, "image\\u005fid": {theirs}}}}}'),
        ("beeld als tekst", "cover", theirs, f'{{"cover": {{"image_id": {mine}}}, "cover": {{"image_id": "{theirs}"}}}}'),
        ("beeld als kommagetal", "cover", theirs, f'{{"cover": {{"image_id": {mine}}}, "cover": {{"image_id": {theirs}.0}}}}'),
        ("scènes twee keer, het andere project eerst", "scenes", there, f'{{"scenes": {{"{there}": {{}}}}, "scenes": {{"{here}": {{}}}}}}'),
        ("scènes twee keer, het andere project laatst", "scenes", there, f'{{"scenes": {{"{here}": {{}}}}, "scenes": {{"{there}": {{}}}}}}'),
        ("scènes met een escape", "scenes", there, f'{{"scenes": {{"{here}": {{}}}}, "sc\\u0065nes": {{"{there}": {{}}}}}}'),
        ("scène-id met een escape", "scenes", there, f'{{"scenes": {{"{here}": {{}}, "{escaped_there}": {{}}}}}}'),
    ]


@pytest.mark.parametrize("connection", ["kaal", "applicatie"])
def test_layout_cannot_hide_a_reference_behind_a_duplicate_or_escaped_key(
    world: SimpleNamespace, connection: str
) -> None:
    """Het lek uit de onafhankelijke controle: de database las de eerste sleutel, de applicatie de laatste."""
    backend, mila, noor = world.backend, world.mila, world.noor
    messages = {
        "cover": "book_layout_versions: het omslagbeeld hoort niet bij het project van deze opmaak",
        "scenes": "book_layout_versions: een scène in de opmaak hoort niet bij het project van deze opmaak",
    }
    hidden = hidden_layout_references(mila, noor)
    harmless = hidden_layout_references(mila, mila)  # dezelfde vormen, maar alles van het eigen project
    # Zo leest de applicatie het: bij een dubbele sleutel telt de laatste. De oude bewaking keek naar de eerste.
    assert json.loads(hidden[1][3])["cover"]["image_id"] == noor.chosen.id
    assert list(json.loads(hidden[10][3])["scenes"]) == [str(noor.scene.id)]
    with closing(raw(backend) if connection == "kaal" else backend.db.connect()) as conn:
        before = dump(conn)
        for (what, part, _target, document), (_what, _part, _own, own_document) in zip(hidden, harmless, strict=True):
            assert json.loads(document) is not None and conn.execute("SELECT json_valid(?)", (document,)).fetchone()[0]
            with undone(conn):
                conn.execute(LAYOUT_SQL, (mila.project.id, own_document, NOW))  # de vorm zelf is toegestaan
            assert refused(conn, LAYOUT_SQL, (mila.project.id, document, NOW)) == messages[part], what
        assert dump(conn) == before
    assert backend.check_integrity() == []


def hidden_references_of_a_v2_book(own: SimpleNamespace, other: SimpleNamespace) -> list[tuple[str, str, str]]:
    """Hetzelfde voor het gezinsportret en 'Zoek mee' (migratie 0007): (omschrijving, "portrait" of "search", JSON)."""
    mine, theirs = own.reference.id, other.reference.id
    here, there = own.scene.id, other.scene.id
    return [
        ("portret twee keer, het andere project eerst", "portrait", f'{{"portrait": {{"image_id": {theirs}}}, "portrait": {{"image_id": {mine}}}}}'),
        ("portret twee keer, het andere project laatst", "portrait", f'{{"portrait": {{"image_id": {mine}}}, "portrait": {{"image_id": {theirs}}}}}'),
        ("beeld twee keer, het andere project eerst", "portrait", f'{{"portrait": {{"image_id": {theirs}, "image_id": {mine}}}}}'),
        ("beeld twee keer, het andere project laatst", "portrait", f'{{"portrait": {{"image_id": {mine}, "image_id": {theirs}}}}}'),
        ("portret met een escape", "portrait", f'{{"portrait": {{"image_id": {mine}}}, "portr\\u0061it": {{"image_id": {theirs}}}}}'),
        ("beeld met een escape", "portrait", f'{{"portrait": {{"image_id": {mine}, "image\\u005fid": {theirs}}}}}'),
        ("beeld als tekst", "portrait", f'{{"portrait": {{"image_id": {mine}}}, "portrait": {{"image_id": "{theirs}"}}}}'),
        ("beeld als kommagetal", "portrait", f'{{"portrait": {{"image_id": {mine}}}, "portrait": {{"image_id": {theirs}.0}}}}'),
        ("zoeken twee keer, het andere project eerst", "search", f'{{"search": {{"items": [{{"scene_id": {there}}}]}}, "search": {{"items": [{{"scene_id": {here}}}]}}}}'),
        ("zoeken twee keer, het andere project laatst", "search", f'{{"search": {{"items": [{{"scene_id": {here}}}]}}, "search": {{"items": [{{"scene_id": {there}}}]}}}}'),
        ("lijst twee keer, het andere project eerst", "search", f'{{"search": {{"items": [{{"scene_id": {there}}}], "items": [{{"scene_id": {here}}}]}}}}'),
        ("scène twee keer in één opdracht", "search", f'{{"search": {{"items": [{{"scene_id": {there}, "scene_id": {here}}}]}}}}'),
        ("zoeken met een escape", "search", f'{{"search": {{"items": [{{"scene_id": {here}}}]}}, "se\\u0061rch": {{"items": [{{"scene_id": {there}}}]}}}}'),
        ("lijst met een escape", "search", f'{{"search": {{"items": [{{"scene_id": {here}}}], "it\\u0065ms": [{{"scene_id": {there}}}]}}}}'),
        ("scène met een escape", "search", f'{{"search": {{"items": [{{"scene_id": {here}, "scene\\u005fid": {there}}}]}}}}'),
        ("scène als tekst", "search", f'{{"search": {{"items": [{{"scene_id": {here}}}, {{"scene_id": "{there}"}}]}}}}'),
        ("scène als kommagetal", "search", f'{{"search": {{"items": [{{"scene_id": {here}}}, {{"scene_id": {there}.0}}]}}}}'),
        ("de lijst als een object", "search", f'{{"search": {{"items": {{"0": {{"scene_id": {here}}}, "1": {{"scene_id": {there}}}}}}}}}'),
    ]


@pytest.mark.parametrize("connection", ["kaal", "applicatie"])
def test_layout_of_a_v2_book_cannot_hide_a_reference_either(world: SimpleNamespace, connection: str) -> None:
    """Migratie 0007 leest het gezinsportret en 'Zoek mee' net zo grondig: elke sleutel telt, hoe ook geschreven."""
    backend, mila, noor = world.backend, world.mila, world.noor
    messages = {
        "portrait": "book_layout_versions: het gezinsportret hoort niet bij het project van deze opmaak",
        "search": "book_layout_versions: een scène van Zoek mee hoort niet bij het project van deze opmaak",
    }
    hidden = hidden_references_of_a_v2_book(mila, noor)
    harmless = hidden_references_of_a_v2_book(mila, mila)  # dezelfde vormen, maar alles van het eigen project
    assert json.loads(hidden[1][2])["portrait"]["image_id"] == noor.reference.id  # zo leest de applicatie het
    assert json.loads(hidden[14][2])["search"]["items"] == [{"scene_id": noor.scene.id}]
    with closing(raw(backend) if connection == "kaal" else backend.db.connect()) as conn:
        before = dump(conn)
        for (what, part, document), (_what, _part, own_document) in zip(hidden, harmless, strict=True):
            assert json.loads(document) is not None and conn.execute("SELECT json_valid(?)", (document,)).fetchone()[0]
            with undone(conn):
                conn.execute(LAYOUT_SQL, (mila.project.id, own_document, NOW))  # de vorm zelf is toegestaan
            assert refused(conn, LAYOUT_SQL, (mila.project.id, document, NOW)) == messages[part], what
        assert dump(conn) == before
    assert backend.check_integrity() == []


@pytest.mark.parametrize("connection", ["kaal", "applicatie"])
def test_layout_of_a_v2_book_never_gives_a_raw_json_error(world: SimpleNamespace, connection: str) -> None:
    """Ontbrekende, lege of vreemde waarden: de database neemt de opmaak aan of weigert met haar eigen melding.

    Of de waarden zinnig zijn, controleren de kern en de engine; de database let alleen op andere projecten. Een
    waarde die geen bestaand beeld of geen bestaande scène van dit project aanwijst, weigert zij.
    """
    backend, mila, noor = world.backend, world.mila, world.noor
    project, image, scene = mila.project.id, mila.reference.id, mila.scene.id
    portrait_elsewhere = "book_layout_versions: het gezinsportret hoort niet bij het project van deze opmaak"
    search_elsewhere = "book_layout_versions: een scène van Zoek mee hoort niet bij het project van deze opmaak"
    huge = "99999999999999999999999999"

    def of_portrait(value: str) -> str:
        return f'{{"portrait": {{"image_id": {value}}}}}'

    def of_search(value: str) -> str:
        return f'{{"search": {{"items": [{{"scene_id": {scene}}}, {{"scene_id": {value}}}]}}}}'

    allowed = [
        "{}",
        '{"portrait": null, "search": null}',
        '{"portrait": {}, "search": {}}',
        '{"portrait": [], "search": []}',
        '{"portrait": "Mila", "search": 5}',
        '{"portrait": {"names": ["Mila"]}, "search": {"items": null}}',
        '{"search": {"items": []}}',
        '{"search": {"items": [{"text": "de bal"}, null, 5, "de bal", []]}}',
        of_portrait("null"),
        of_portrait(str(image)),
        of_search("null"),
        of_search(str(scene)),
        # Dezelfde sleutels op een andere plek zijn geen verwijzing van het portret of van Zoek mee.
        f'{{"note": {{"portrait": {{"image_id": {noor.reference.id}}}}}}}',
        f'{{"note": {{"search": {{"items": [{{"scene_id": {noor.scene.id}}}]}}}}}}',
        f'{{"search": {{"scene_id": {noor.scene.id}, "note": [{{"scene_id": {noor.scene.id}}}]}}}}',
        f'{{"note": {{"items": [{{"scene_id": {noor.scene.id}}}]}}, "search": {{"items": []}}}}',
    ]
    strange = ("0", "-1", "987654", f"{image}.5", '"abc"', '""', "false", "[1]", "{}", huge, f"-{huge}", "1e999")
    with closing(raw(backend) if connection == "kaal" else backend.db.connect()) as conn:
        before = dump(conn)
        for document in allowed:
            with undone(conn):
                conn.execute(LAYOUT_SQL, (project, document, NOW))
        for value in strange:
            assert refused(conn, LAYOUT_SQL, (project, of_portrait(value), NOW)) == portrait_elsewhere, value
            assert refused(conn, LAYOUT_SQL, (project, of_search(value), NOW)) == search_elsewhere, value
        # SQLite leest true als 1. Beeld 1 en scène 1 horen bij het boek van Mila; in dat van Noor horen ze niet.
        assert (backend.images.get(1).project_id, backend.scenes.get(1).project_id) == (project, project)
        only_true = '{"search": {"items": [{"scene_id": true}]}}'
        for document, message in ((of_portrait("true"), portrait_elsewhere), (only_true, search_elsewhere)):
            with undone(conn):
                conn.execute(LAYOUT_SQL, (project, document, NOW))
            assert refused(conn, LAYOUT_SQL, (noor.project.id, document, NOW)) == message
        assert dump(conn) == before


def test_check_integrity_finds_a_layout_reference_behind_a_duplicate_or_escaped_key(
    world: SimpleNamespace, tmp_path: Path
) -> None:
    """Stond zo'n opmaak er al (van vóór de bewaking), dan meldt de controle hem, in welke vorm ook."""
    backend, mila, noor = world.backend, world.mila, world.noor
    old_dir = tmp_path / "oud"
    shutil.copytree(backend.data_dir, old_dir)
    expected = []
    with closing(sqlite3.connect(old_dir / "kinderboek.db", isolation_level=None)) as conn:
        (guard,) = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'book_layout_versions_same_project'"
        ).fetchone()
        conn.execute("DROP TRIGGER book_layout_versions_same_project")
        sql = "INSERT INTO book_layout_versions (project_id, version_no, data, created_at) VALUES (?, ?, ?, ?)"
        for number, (_what, part, target, document) in enumerate(hidden_layout_references(mila, noor), start=100):
            layout_id = conn.execute(sql, (mila.project.id, number, document, NOW)).lastrowid
            expected.append(
                f"Opmaakversie {layout_id} gebruikt afbeelding #{target} van een ander project als omslagbeeld."
                if part == "cover"
                else f"Opmaakversie {layout_id} noemt scène {target} van een ander project."
            )
        # Twee verwijzingen in één document, en één die twee keer voorkomt: elk doel wordt één keer gemeld.
        both = (
            f'{{"cover": {{"image_id": {noor.chosen.id}}}, "cover": {{"image_id": {noor.chosen.id}}},'
            f' "scenes": {{"{noor.scene.id}": {{}}, "{noor.second_scene.id}": {{}}}}}}'
        )
        layout_id = conn.execute(sql, (mila.project.id, 200, both, NOW)).lastrowid
        expected += [
            f"Opmaakversie {layout_id} gebruikt afbeelding #{noor.chosen.id} van een ander project als omslagbeeld.",
            f"Opmaakversie {layout_id} noemt scène {noor.scene.id} van een ander project.",
            f"Opmaakversie {layout_id} noemt scène {noor.second_scene.id} van een ander project.",
        ]
        conn.execute(guard)  # de bewaking komt erbij, zoals de migratie dat deed; de rijen blijven staan
    assert Backend(old_dir).check_integrity() == expected


def test_links_that_were_already_fixed_stay_fixed(world: SimpleNamespace) -> None:
    """De verwijzingen die sinds het eerste schema al vastlagen, liggen nog steeds vast."""
    backend, mila, noor = world.backend, world.mila, world.noor
    with closing(raw(backend)) as conn:
        before = dump(conn)
        for sql, params in (
            ("UPDATE images SET project_id = ? WHERE id = ?", (noor.project.id, mila.chosen.id)),
            ("UPDATE issues SET image_id = ? WHERE id = ?", (noor.chosen.id, mila.issue.id)),
            ("UPDATE issues SET review_id = ? WHERE id = ?", (noor.review.id, mila.issue.id)),
            ("UPDATE issues SET entity_id = ? WHERE id = ?", (noor.hero.id, mila.issue.id)),
            ("UPDATE issues SET compared_image_id = ? WHERE id = ?", (noor.chosen.id, mila.issue.id)),
            ("UPDATE prompt_versions SET prompt_id = ? WHERE id = ?", (noor.prompt.id, mila.experiment.id)),
            ("UPDATE prompt_versions SET based_on_version_id = ? WHERE id = ?", (noor.approved.id, mila.experiment.id)),
            ("UPDATE book_exports SET layout_version_id = ? WHERE id = ?", (noor.layout.id, mila.export.id)),
            ("UPDATE book_exports SET project_id = ? WHERE id = ?", (noor.project.id, mila.export.id)),
            ("UPDATE scene_versions SET scene_id = ? WHERE id = ?", (noor.scene.id, mila.scene.version_id)),
            ("UPDATE scene_version_entities SET entity_id = ? WHERE entity_id = ?", (noor.hero.id, mila.hero.id)),
            ("UPDATE bible_entity_versions SET entity_id = ? WHERE entity_id = ?", (noor.hero.id, mila.hero.id)),
            ("UPDATE reviews SET image_id = ? WHERE id = ?", (noor.chosen.id, mila.review.id)),
        ):
            refused(conn, sql, params)
        assert dump(conn) == before


def test_ordinary_work_is_not_hindered_by_the_guards(world: SimpleNamespace) -> None:
    """Alles wat de services binnen één project doen, blijft gewoon werken."""
    backend, mila = world.backend, world.mila
    project = mila.project.id

    # Een beeld naar een andere scène van hetzelfde project, en weer terug naar "geen scène".
    moved = backend.images.update_provenance(
        mila.candidate.id,
        scene_id=mila.second_scene.id,
        prompt_version_id=mila.experiment.id,
        generator="",
        generation_settings=None,
    )
    assert (moved.scene_id, moved.scene_version_id) == (mila.second_scene.id, mila.second_scene.version_id)
    loose = backend.images.update_provenance(
        mila.candidate.id, scene_id=None, prompt_version_id=None, generator="", generation_settings=None
    )
    assert (loose.scene_id, loose.scene_version_id, loose.prompt_version_id) == (None, None, None)

    # Koppelingen van een referentiebeeld vervangen (die tabel is geen geschiedenis).
    assert backend.images.set_entities(mila.reference.id, [mila.friend.id]).entity_ids == (mila.friend.id,)
    assert backend.images.set_entities(mila.reference.id, [mila.hero.id, mila.friend.id]).entity_ids == (
        mila.hero.id,
        mila.friend.id,
    )

    # Een prompt aan een andere scène hangen, voortbouwen op een andere prompt van hetzelfde project.
    rehung = backend.prompts.update_details(
        mila.prompt.id, name="Bos", purpose="illustration", scene_id=mila.second_scene.id
    )
    assert rehung.scene_id == mila.second_scene.id
    other_prompt = backend.prompts.create(project, "Omslag", "een omslag met sterren")
    derived = backend.prompts.add_version(other_prompt.id, "een tuin bij nacht", based_on_version_id=mila.approved.id)
    assert derived.based_on_version_id == mila.approved.id

    # Versies toevoegen en terugzetten, een fout afhandelen, archiveren, een nieuwe opmaak en snapshot.
    assert backend.scenes.restore(mila.scene.id, 1).version_no == 3
    assert backend.bible.restore(mila.hero.id, 1).version_no == 3
    resolved = backend.reviews.set_issue_status(mila.issue.id, "resolved", resolved_in_image_id=mila.chosen.id)
    assert resolved.resolved_in_image_id == mila.chosen.id
    assert backend.scenes.set_archived(mila.second_scene.id, True).is_archived
    assert backend.bible.set_archived(mila.friend.id, True).is_archived
    assert backend.books.save_layout(project, {"font_size": 18, "cover": {"image_id": mila.chosen.id}}).version_no == 2
    assert backend.snapshots.create(project, "Tweede versie").version_no == 2
    assert backend.projects.set_archived(project, True).is_archived
    assert backend.check_integrity() == []


# ----------------------------------------------------------------------------
# De migratie zelf
# ----------------------------------------------------------------------------


def test_migration_0003_adds_only_triggers_and_the_helper_table_of_the_guard() -> None:
    # Aangepast na de onafhankelijke controle (bevinding A). Eerst gold hier: "alleen triggers". Een
    # trigger vóór het toevoegen ziet bij een wisselende id-expressie een ander id dan de rij krijgt, en
    # kan het vervangen van een rij dus niet alleen tegenhouden. De controle achteraf heeft het hoogste
    # id van vlak daarvoor nodig, en dat staat in één nieuwe hulptabel. Aan de bestaande tabellen en
    # rijen verandert nog steeds niets: dat is wat deze test bewaakt.
    migration = db_module.load_migrations()[2]
    assert migration.name.startswith("0003_")
    statements = db_module.split_sql(migration.sql)
    without_comments = [re.sub(r"--[^\n]*\n", "", statement).strip() for statement in statements]
    kinds = [re.match(r"(CREATE TRIGGER|CREATE TABLE|INSERT INTO) (\w+)", statement) for statement in without_comments]
    assert all(kinds), [statement[:60] for statement, kind in zip(without_comments, kinds, strict=True) if not kind]
    other = [(kind.group(1), kind.group(2)) for kind in kinds if kind.group(1) != "CREATE TRIGGER"]
    assert other == [("CREATE TABLE", GUARD_TABLE), ("INSERT INTO", GUARD_TABLE)]
    assert len(statements) - len(other) == 61  # triggers


def test_migration_0003_applies_to_a_database_with_data_without_touching_it(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Een bestaande database (schema 2) met gegevens, waaronder rijen die de nieuwe regels al schenden."""
    migrations = db_module.load_migrations()
    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations[:2])
    old = Backend(data_dir)
    assert old.db.schema_version() == 2
    old.books.save_print_spec(PRODUCT, {"page_width_mm": 216, "page_height_mm": 216}, confirmed=False)
    mila = fill(old, "Mila en de verdwenen ster", "Mila", "#336699", legacy=True)
    noor = fill(old, "Noor en de draak", "Noor", "#993366", legacy=True)
    assert old.check_integrity() == []  # ook het schema: vergeleken met de migraties tot en met 0002

    with closing(raw(old)) as conn:
        # Zo lek was schema 2. Dit zijn de aangetoonde fouten; ze laten hier oude, scheve rijen achter.
        conn.execute(
            "INSERT OR REPLACE INTO reviews (id, image_id, verdict, notes, created_at)"
            " VALUES (?, ?, 'approved', 'vervalst', ?)",
            (noor.review.id, noor.review.image_id, NOW),
        )
        conn.execute("UPDATE scenes SET project_id = ? WHERE id = ?", (mila.project.id, noor.second_scene.id))
        conn.execute(
            "UPDATE images SET scene_id = ?, scene_version_id = ? WHERE id = ?",
            (mila.scene.id, mila.scene.version_id, noor.candidate.id),
        )
        conn.execute("INSERT INTO events (id, action, occurred_at) VALUES (-1, 'oud.negatief_id', ?)", (NOW,))
        conn.execute("INSERT INTO events (id, action, occurred_at) VALUES (0, 'oud.id_nul', ?)", (NOW,))
        before = dump(conn)
    assert old.reviews.list_reviews(noor.review.image_id)[0].notes == "vervalst"

    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations)
    new = Backend(data_dir)

    # Bijgewerkt bij migratie 0004 (statusregels): de nieuwe software brengt het schema in één keer
    # naar de nieuwste versie. 0004 voegt alleen triggers toe; voor de rijen hieronder verandert niets.
    assert new.db.schema_version() == len(migrations)
    assert (data_dir / "kinderboek.voor-migratie-0003.db").is_file()  # de kopie van vóór de migratie
    with closing(raw(new)) as conn:
        after = dump(conn)
        assert [row[1] for row in after.pop("schema_migrations")] == list(range(1, len(migrations) + 1))
        assert len(before.pop("schema_migrations")) == 2
        # Nieuw is alleen de hulptabel van de bewaking: per tabel met geschiedenis één regel.
        assert {row[1]: row[2] for row in after.pop(GUARD_TABLE)} == dict.fromkeys(HISTORY_TABLES, 0)
        # Bijgewerkt bij migratie 0005 (de exportpoort): een nieuwe, lege tabel met exportpogingen, en bij elke
        # bestaande export twee kolommen achteraan: de soort ('final') en geen poging. De export blijft geldig.
        assert after.pop("export_attempts") == []
        exports = after.pop("book_exports")
        assert [row[-2:] for row in exports] == [("final", None)] * 2  # Mila en Noor: elk één export
        assert [row[:-2] for row in exports] == before.pop("book_exports")
        # Bijgewerkt bij migratie 0006 (de productie-engine): veertien nieuwe, lege tabellen, en bij elke
        # bestaande fout een kolom achteraan: het nummer van de controle die haar vond (leeg: een mens).
        # Bijgewerkt bij migratie 0007 (de kamerplaten): nog één nieuwe, lege tabel.
        assert {table: after.pop(table) for table in PRODUCTION_TABLES} == dict.fromkeys(PRODUCTION_TABLES, [])
        assert after.pop("room_plates") == []
        issues = after.pop("issues")
        assert [row[-1] for row in issues] == [""] * 2  # Mila en Noor: elk één fout
        assert [row[:-1] for row in issues] == before.pop("issues")
        assert after == before  # geen rij is gewijzigd of verdwenen, ook de scheve niet

        # Vanaf nu weigert de database wat hierboven nog lukte.
        refused(
            conn,
            "INSERT OR REPLACE INTO reviews (id, image_id, verdict, created_at) VALUES (?, ?, 'approved', ?)",
            (mila.review.id, mila.review.image_id, NOW),
        )
        refused(conn, "UPDATE scenes SET project_id = ? WHERE id = ?", (noor.project.id, mila.scene.id))
        refused(
            conn,
            "UPDATE images SET scene_id = ?, scene_version_id = ? WHERE id = ?",
            (noor.scene.id, noor.scene.version_id, mila.candidate.id),
        )
        # Oude rijen met een id onder de 1 zijn ook niet te vervangen ...
        for old_id in (-1, 0):
            sql = "INSERT OR REPLACE INTO events (id, action, occurred_at) VALUES (?, 'vervalst', ?)"
            assert refused(conn, sql, (old_id, NOW)) == "events: een id moet 1 of hoger zijn"
        assert conn.execute("SELECT id, action FROM events WHERE id < 1 ORDER BY id").fetchall() == [
            (-1, "oud.negatief_id"),
            (0, "oud.id_nul"),
        ]

    # ... en zitten het gewone werk niet in de weg: het logboek schrijft gewoon door.
    assert new.projects.create("Na de migratie").id > noor.project.id
    assert new.projects.events(mila.project.id, limit=1)[0].id > 0

    # De migratie laat de scheve rijen staan, maar de controle meldt ze voortaan wel.
    moved_scene = (
        f"Scèneversie {noor.second_scene.version_id} noemt Story Bible-onderdeel {noor.hero.id} van een ander project."
    )
    assert new.check_integrity() == [
        moved_scene,
        f"Afbeelding #{noor.candidate.id} hoort bij scène {mila.scene.id} van een ander project.",
    ]

    # Een oude, scheve rij is nog te behandelen (archiveren) en te corrigeren (terug naar het eigen project).
    misplaced = new.images.get(noor.candidate.id)
    assert (misplaced.project_id, misplaced.scene_id) == (noor.project.id, mila.scene.id)
    assert new.images.set_archived(misplaced.id, True).is_archived
    with closing(raw(new)) as conn:
        refused(
            conn,
            "UPDATE images SET scene_id = ?, scene_version_id = ? WHERE id = ?",
            (mila.second_scene.id, mila.second_scene.version_id, misplaced.id),
        )
        conn.execute(
            "UPDATE images SET scene_id = ?, scene_version_id = ? WHERE id = ?",
            (noor.scene.id, noor.scene.version_id, misplaced.id),
        )
    assert new.images.get(misplaced.id).scene_id == noor.scene.id
    assert new.check_integrity() == [moved_scene]  # het beeld is rechtgezet, de verplaatste scène niet


# ----------------------------------------------------------------------------
# Wat er van vóór de bewaking nog scheef ligt, meldt de controle
# ----------------------------------------------------------------------------


def test_check_integrity_reports_every_kind_of_link_between_projects(world: SimpleNamespace, tmp_path: Path) -> None:
    """Scheve rijen van vóór migratie 0003 blijven staan; de controle moet ze dan wel allemaal melden.

    Elke verwijzing wordt gelegd in een eigen kopie van de datamap waarin de nieuwe bewaking ontbreekt:
    zo zag een database eruit voordat de migratie er was.
    """
    backend, mila, noor = world.backend, world.mila, world.noor
    first_version_id = backend.scenes.get_version(mila.scene.id, 1).id
    review_of_other_image = backend.reviews.add_review(mila.candidate.id, "approved").id
    assert backend.check_integrity() == []

    kinds: set[str] = set()
    for number, (what, sql, foreign, _own) in enumerate(
        links_across_projects(mila, noor, first_version_id, review_of_other_image)
    ):
        old_dir = tmp_path / f"oud-{number}"
        shutil.copytree(backend.data_dir, old_dir)
        with closing(sqlite3.connect(old_dir / "kinderboek.db", isolation_level=None)) as conn:
            guards = conn.execute(
                "SELECT name, sql FROM sqlite_master WHERE type = 'trigger' AND name LIKE '%same_project%'"
            ).fetchall()
            assert guards
            for name, _definition in guards:
                conn.execute(f"DROP TRIGGER {name}")
            conn.execute(sql, foreign)
            # Daarna komt de bewaking erbij, zoals de migratie dat deed: de scheve rij blijft staan.
            # (Zonder deze stap zou de controle terecht ook melden dat er triggers ontbreken.)
            for _name, definition in guards:
                conn.execute(definition)
        # Een verzonnen beeld of export heeft geen bestand; die meldingen horen hier niet bij.
        found = [
            problem
            for problem in Backend(old_dir).check_integrity()
            if not problem.startswith(("Bestand van", "PDF-bestand"))
        ]
        assert len(found) == 1, (what, found)
        assert re.search(r"ander project|ander beeld|andere scène", found[0]), (what, found)
        kinds.add(re.sub(r"\d+", "N", found[0]))
    # Elke soort melding is gezien: twaalf via een query, twee via het lezen van de opmaak (JSON).
    assert len(backend_module._CROSS_PROJECT_CHECKS) + len(backend_module._LAYOUT_CHECKS) == 14
    assert len(kinds) == 14


# ----------------------------------------------------------------------------
# De controle ziet het als de bewaking zelf is aangetast (bevinding F)
# ----------------------------------------------------------------------------


def test_check_integrity_reports_a_guard_that_is_missing_changed_or_unknown(world: SimpleNamespace) -> None:
    """De bewaking zit in triggers. Wie er een weghaalt of verandert, wijzigt geen enkele rij; de controle
    vergelijkt daarom het schema met wat de migraties opbouwen."""
    backend = world.backend
    assert backend.check_integrity() == []
    with closing(raw(backend)) as conn:
        (original,) = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'scenes_project_immutable'").fetchone()

        conn.execute("DROP TRIGGER scenes_project_immutable")
        assert backend.check_integrity() == [
            "De bewaking is onvolledig: trigger scenes_project_immutable (tabel scenes) ontbreekt."
        ]
        # Dezelfde naam, maar een trigger die niets meer tegenhoudt.
        conn.execute("CREATE TRIGGER scenes_project_immutable BEFORE UPDATE ON scenes BEGIN SELECT 1; END")
        assert backend.check_integrity() == [
            "De bewaking is gewijzigd: trigger scenes_project_immutable (tabel scenes) is anders dan in de migraties."
        ]
        conn.execute("DROP TRIGGER scenes_project_immutable")
        conn.execute(original)
        assert backend.check_integrity() == []  # precies de tekst uit de migratie: weer in orde

        conn.execute("CREATE TRIGGER stiekem AFTER INSERT ON reviews BEGIN SELECT 1; END")
        conn.execute("CREATE TABLE losse_tabel (x)")
        conn.execute("DROP INDEX ix_reviews_image")
        assert backend.check_integrity() == [
            "Het schema wijkt af van de migraties: index ix_reviews_image ontbreekt.",
            "Het schema wijkt af van de migraties: tabel losse_tabel hoort er niet in.",
            "Onbekende trigger in de database: stiekem (tabel reviews). Die komt niet uit de migraties.",
        ]


def test_dropping_every_guard_is_noticed_by_the_check_the_backup_and_the_restore(
    world: SimpleNamespace, tmp_path: Path
) -> None:
    """Zonder één trigger zegt de controle het, zegt de back-up het, en zegt het terugzetten het."""
    backend = world.backend
    with closing(raw(backend)) as conn:
        triggers = conn.execute(
            "SELECT name, tbl_name FROM sqlite_master WHERE type = 'trigger' ORDER BY name"
        ).fetchall()
        assert len(triggers) > 80
        for name, _table in triggers:
            conn.execute(f"DROP TRIGGER {name}")
        # Nu houdt niets het meer tegen.
        conn.execute("UPDATE reviews SET notes = 'vervalst' WHERE id = ?", (world.mila.review.id,))
    missing = [f"De bewaking is onvolledig: trigger {name} (tabel {table}) ontbreekt." for name, table in triggers]

    assert backend.check_integrity() == missing
    report = backend.create_backup()
    in_the_backup = [f"Database in de back-up: {problem}" for problem in missing]
    assert not report.ok and list(report.problems) == in_the_backup
    assert Backend.verify_backup(report.path) == in_the_backup

    # Terugzetten gaat door (de gegevens zijn er), maar zegt erbij dat de bewaking ontbreekt.
    restored = Backend.restore_backup(report.path, tmp_path / "teruggezet")
    assert not restored.ok and restored.file_count == STORED_FILES
    assert list(restored.backup_problems) == in_the_backup and list(restored.problems) == missing


# ----------------------------------------------------------------------------
# Back-up: database én bestanden, nagerekend en aantoonbaar terug te zetten
# ----------------------------------------------------------------------------

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tree(root: Path) -> dict[str, str]:
    """Alle bestanden onder een map: pad -> hash van de inhoud."""
    return {
        path.relative_to(root).as_posix(): sha256_of(path.read_bytes())
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def stored_files(data_dir: Path) -> dict[str, str]:
    """Elk bestand waar de database in deze map naar verwijst: pad binnen de map -> hash volgens de database."""
    with closing(sqlite3.connect(data_dir / "kinderboek.db")) as conn:
        names = conn.execute("SELECT sha256, file_ext FROM images").fetchall()
        names += conn.execute("SELECT sha256, file_ext FROM room_plates").fetchall()
        for interior, cover in conn.execute("SELECT interior_sha256, cover_sha256 FROM book_exports"):
            names += [(interior, "pdf"), (cover, "pdf")]
    return {f"files/{sha256[:2]}/{sha256}.{ext}": sha256 for sha256, ext in names}


def backup_file(backup: Path, sha256: str, ext: str) -> Path:
    return backup / "files" / sha256[:2] / f"{sha256}.{ext}"


def read_manifest(backup: Path) -> dict:
    return json.loads((backup / "manifest.json").read_text(encoding="utf-8"))


def edit_manifest(backup: Path, change: Callable[[dict], None]) -> None:
    manifest = read_manifest(backup)
    change(manifest)
    (backup / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_backup_holds_the_database_every_file_and_a_table_of_contents(world: SimpleNamespace) -> None:
    backend = world.backend
    wanted = stored_files(backend.data_dir)
    # Per project drie beelden, twee PDF-bestanden en de review-PDF; en de drie kamerplaten.
    assert len(wanted) == STORED_FILES
    with closing(raw(backend)) as conn:
        content = dump(conn)

    report = backend.create_backup()

    assert report.ok and report.problems == ()
    assert report.path.parent == backend.data_dir / "backups"
    assert [path.name for path in report.path.parent.iterdir()] == [report.path.name]  # geen werkmap blijft achter
    found = tree(report.path)
    assert set(found) == {"manifest.json", "kinderboek.db", *wanted}
    assert {path: found[path] for path in wanted} == wanted  # elk bestand is precies het bestand van zijn hash

    # De database in de back-up is één los bestand met dezelfde inhoud; de gegevens zelf zijn niet aangeraakt.
    with closing(sqlite3.connect(report.path / "kinderboek.db")) as conn:
        assert dump(conn) == content
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
    with closing(raw(backend)) as conn:
        assert dump(conn) == content  # een back-up schrijft niets in de gegevens, ook geen logboekregel

    manifest = read_manifest(report.path)
    assert (manifest["format"], manifest["format_version"]) == ("kinderboek-backup", 1)
    assert manifest["schema_version"] == backend.db.schema_version()
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", manifest["created_at"])
    assert manifest["database"] == {
        "path": "kinderboek.db",
        "sha256": found["kinderboek.db"],
        "bytes": (report.path / "kinderboek.db").stat().st_size,
    }
    assert manifest["row_counts"] == {table: len(rows) for table, rows in content.items()}
    assert (manifest["row_counts"]["projects"], manifest["row_counts"]["images"]) == (2, 6)
    assert {entry["path"]: entry["sha256"] for entry in manifest["files"]} == wanted
    assert all(entry["bytes"] == (report.path / entry["path"]).stat().st_size for entry in manifest["files"])
    assert manifest["file_count"] == STORED_FILES
    assert manifest["file_bytes"] == sum(entry["bytes"] for entry in manifest["files"]) > 0
    assert manifest["not_saved"] == []

    # Het rapport zegt hetzelfde als de inhoudsopgave.
    assert (report.schema_version, report.file_count, report.file_bytes) == (
        manifest["schema_version"],
        STORED_FILES,
        manifest["file_bytes"],
    )
    assert (report.database_bytes, report.created_at) == (manifest["database"]["bytes"], manifest["created_at"])
    assert report.row_counts == manifest["row_counts"]

    # Narekenen vindt niets, en verandert zelf ook niets aan de back-up (geen hulpbestanden ernaast).
    assert Backend.verify_backup(report.path) == []
    assert tree(report.path) == found
    assert sorted(path.name for path in report.path.iterdir()) == ["files", "kinderboek.db", "manifest.json"]


def test_backup_succeeds_while_another_save_holds_the_write_lock(world: SimpleNamespace) -> None:
    """Waarom een back-up geen logregel krijgt: een logregel vraagt het schrijfslot van de database.

    Een back-up moet ook lukken terwijl een andere bewerking halverwege is en dat slot vasthoudt. Hij bevat
    dan alleen wat al vastlag. Een logregel zou op het slot moeten wachten en na de wachttijd mislukken.
    """
    backend = world.backend
    with closing(raw(backend)) as conn:
        before = dump(conn)
    with backend.db.write() as conn:
        conn.execute(
            "INSERT INTO projects (title, description, is_archived, created_at, updated_at)"
            " VALUES ('Nog niet vastgelegd', '', 0, ?, ?)",
            (NOW, NOW),
        )
        report = backend.create_backup()
        other = sqlite3.connect(backend.db.path, isolation_level=None, timeout=0.2)
        with closing(other), pytest.raises(sqlite3.OperationalError, match="locked"):
            other.execute("INSERT INTO events (action, occurred_at) VALUES ('backup.created', ?)", (NOW,))

    assert report.ok and report.problems == ()
    with closing(sqlite3.connect(report.path / "kinderboek.db")) as conn:
        assert dump(conn) == before  # alleen wat al vastlag, zonder de halve bewerking
    with closing(raw(backend)) as conn:
        after = dump(conn)
    assert after["events"] == before["events"]  # geen logregel van de back-up
    assert len(after["projects"]) == len(before["projects"]) + 1  # de andere bewerking is gewoon doorgegaan


def test_backup_brings_everything_back_after_the_live_data_is_destroyed(world: SimpleNamespace, tmp_path: Path) -> None:
    """Back-up maken, de gegevens vernielen, terugzetten: alles is er weer, byte voor byte."""
    backend, mila, noor = world.backend, world.mila, world.noor
    data_dir = backend.data_dir
    wanted = stored_files(data_dir)
    originals = {path: (data_dir / path).read_bytes() for path in wanted}
    assert {path: sha256_of(data) for path, data in originals.items()} == wanted
    with closing(raw(backend)) as conn:
        content = dump(conn)
    report = backend.create_backup()
    assert report.ok
    saved = tree(report.path)

    # De ramp: een beeld weg, een PDF overschreven en daarna de hele database onbruikbaar.
    backend.images.path(mila.chosen).unlink()
    backend.books.export_path(noor.export, "interior").write_bytes(b"geen PDF meer")
    assert backend.check_integrity() == [
        f"Bestand van afbeelding #{mila.chosen.id} ontbreekt.",
        f"PDF-bestand (binnenwerk) van export #{noor.export.id} is beschadigd (hash klopt niet).",
    ]
    for side_file in data_dir.glob("kinderboek.db-*"):
        side_file.unlink()
    (data_dir / "kinderboek.db").write_bytes(b"dit is geen database meer")
    with pytest.raises(sqlite3.DatabaseError):
        Backend(data_dir)

    target = tmp_path / "teruggezet"
    restored = Backend.restore_backup(report.path, target)

    assert restored.ok and restored.problems == () and restored.backup_problems == ()
    assert (restored.data_dir, restored.schema_version) == (target, report.schema_version)
    assert (restored.file_count, restored.file_bytes) == (STORED_FILES, report.file_bytes)
    new = Backend(target)
    assert new.check_integrity() == []
    with closing(raw(new)) as conn:
        assert dump(conn) == content  # elke rij van elke tabel: versies, beoordelingen, logboek
    assert stored_files(target) == wanted
    assert {path: (target / path).read_bytes() for path in wanted} == originals  # gelijke bestanden, dus gelijke hashes

    # Ook zoals het Lab en de export ze lezen (read_export rekent de hash na).
    assert new.images.path(new.images.get(mila.chosen.id)).read_bytes() == png_bytes("#336699", (64, 64))
    interior = new.books.read_export(new.books.get_export(noor.export.id), "interior")
    assert interior == originals[f"files/{noor.export.interior_sha256[:2]}/{noor.export.interior_sha256}.pdf"]
    assert {project.title for project in new.projects.list()} == {"Mila en de verdwenen ster", "Noor en de draak"}

    # De teruggezette map is een gewone datamap waarin je verder werkt; de back-up zelf is niet veranderd.
    assert new.projects.create("Na het terugzetten").id > noor.project.id
    assert tree(report.path) == saved


# Schade aan een back-up. Elke functie beschadigt iets en geeft terug: wat het narekenen moet melden, en
# wat er na het terugzetten ontbreekt (wat de controle op de teruggezette gegevens moet melden).


def image_removed(backup: Path, mila: SimpleNamespace) -> tuple[list[str], list[str]]:
    backup_file(backup, mila.chosen.sha256, "png").unlink()
    return (
        [f"Bestand van afbeelding #{mila.chosen.id} ontbreekt in de back-up."],
        [f"Bestand van afbeelding #{mila.chosen.id} ontbreekt."],
    )


def image_changed_by_one_bit(backup: Path, mila: SimpleNamespace) -> tuple[list[str], list[str]]:
    path = backup_file(backup, mila.reference.sha256, "png")
    data = bytearray(path.read_bytes())
    data[-1] ^= 0x01
    path.write_bytes(bytes(data))
    return (
        [f"Bestand van afbeelding #{mila.reference.id} is beschadigd in de back-up (hash klopt niet)."],
        [f"Bestand van afbeelding #{mila.reference.id} ontbreekt."],
    )


def pdf_replaced_by_another(backup: Path, mila: SimpleNamespace) -> tuple[list[str], list[str]]:
    backup_file(backup, mila.export.cover_sha256, "pdf").write_bytes(pdf_bytes("een andere omslag"))
    return (
        [f"Bestand van export #{mila.export.id} (omslag) is beschadigd in de back-up (hash klopt niet)."],
        [f"PDF-bestand (omslag) van export #{mila.export.id} ontbreekt."],
    )


def unknown_file_added(backup: Path, mila: SimpleNamespace) -> tuple[list[str], list[str]]:
    (backup / "files" / "zz").mkdir()
    (backup / "files" / "zz" / "vreemd.png").write_bytes(png_bytes("green"))
    return ["Onbekend bestand in de back-up: files/zz/vreemd.png."], []


def manifest_describes_a_file_wrongly(backup: Path, mila: SimpleNamespace) -> tuple[list[str], list[str]]:
    def change(manifest: dict) -> None:
        entry = next(entry for entry in manifest["files"] if entry["sha256"] == mila.candidate.sha256)
        entry["bytes"] += 1
        manifest["file_bytes"] += 1

    edit_manifest(backup, change)
    return [f"Bestand van afbeelding #{mila.candidate.id} staat niet (of niet juist) in de inhoudsopgave."], []


def manifest_counts_too_many_files(backup: Path, mila: SimpleNamespace) -> tuple[list[str], list[str]]:
    edit_manifest(backup, lambda manifest: manifest.update(file_count=manifest["file_count"] + 1))
    return ["De inhoudsopgave klopt niet: het aantal of de grootte van de bestanden wijkt af."], []


def manifest_counts_too_few_rows(backup: Path, mila: SimpleNamespace) -> tuple[list[str], list[str]]:
    edit_manifest(backup, lambda manifest: manifest["row_counts"].update(reviews=manifest["row_counts"]["reviews"] - 1))
    return ["Het aantal rijen in de database klopt niet met de inhoudsopgave (tabel: reviews)."], []


def manifest_names_another_schema(backup: Path, mila: SimpleNamespace) -> tuple[list[str], list[str]]:
    version = read_manifest(backup)["schema_version"]
    edit_manifest(backup, lambda manifest: manifest.update(schema_version=version - 1))
    return [f"De schemaversie van de database ({version}) klopt niet met de inhoudsopgave ({version - 1})."], []


def manifest_gives_another_database_size(backup: Path, mila: SimpleNamespace) -> tuple[list[str], list[str]]:
    edit_manifest(backup, lambda manifest: manifest["database"].update(bytes=manifest["database"]["bytes"] + 1))
    return ["De inhoudsopgave klopt niet: de grootte van de database wijkt af."], []


def manifest_lists_a_file_nobody_uses(backup: Path, mila: SimpleNamespace) -> tuple[list[str], list[str]]:
    name = f"files/ab/{'ab' * 32}.png"

    def change(manifest: dict) -> None:
        manifest["files"].append({"path": name, "sha256": "ab" * 32, "bytes": 0})
        manifest["file_count"] += 1

    edit_manifest(backup, change)
    return [f"De inhoudsopgave noemt een bestand waar de database niet naar verwijst: {name}."], []


@pytest.mark.parametrize(
    "damage",
    [
        image_removed,
        image_changed_by_one_bit,
        pdf_replaced_by_another,
        unknown_file_added,
        manifest_describes_a_file_wrongly,
        manifest_counts_too_many_files,
        manifest_counts_too_few_rows,
        manifest_names_another_schema,
        manifest_gives_another_database_size,
        manifest_lists_a_file_nobody_uses,
    ],
    ids=lambda damage: damage.__name__,
)
def test_missing_or_tampered_file_in_a_backup_is_reported(
    world: SimpleNamespace, tmp_path: Path, damage: Callable[[Path, SimpleNamespace], tuple[list[str], list[str]]]
) -> None:
    backend, mila = world.backend, world.mila
    report = backend.create_backup()
    assert Backend.verify_backup(report.path) == []

    reported, lost = damage(report.path, mila)

    assert Backend.verify_backup(report.path) == reported
    # Terugzetten gaat door met alles wat klopt, slaat over wat niet klopt, en zegt dat erbij.
    restored = Backend.restore_backup(report.path, tmp_path / "teruggezet")
    assert not restored.ok
    assert list(restored.backup_problems) == reported
    assert list(restored.problems) == lost
    assert restored.file_count == STORED_FILES - len(lost)
    wanted = stored_files(restored.data_dir)
    brought_back = {path: digest for path, digest in tree(restored.data_dir).items() if path.startswith("files/")}
    assert len(brought_back) == restored.file_count
    assert brought_back.items() <= wanted.items()  # niets vreemds en niets beschadigds is meegekomen


# Schade waardoor de database in de back-up niet meer te vertrouwen is. Elke functie geeft de reden terug.


def database_edited(backup: Path, mila: SimpleNamespace) -> str:
    """Iemand zet in de back-up de bewaking uit en herschrijft een beoordeling."""
    with closing(sqlite3.connect(backup / "kinderboek.db", isolation_level=None)) as conn:
        guards = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'reviews'"
        ).fetchall()
        for (name,) in guards:
            conn.execute(f"DROP TRIGGER {name}")
        conn.execute("UPDATE reviews SET notes = 'vervalst' WHERE id = ?", (mila.review.id,))
    return "De database in de back-up is gewijzigd of beschadigd: de hash klopt niet met de inhoudsopgave."


def database_overwritten(backup: Path, mila: SimpleNamespace) -> str:
    (backup / "kinderboek.db").write_bytes(b"dit is geen database meer")
    return "De database in de back-up is gewijzigd of beschadigd: de hash klopt niet met de inhoudsopgave."


def database_removed(backup: Path, mila: SimpleNamespace) -> str:
    (backup / "kinderboek.db").unlink()
    return "De database ontbreekt in de back-up of is niet te lezen."


def manifest_removed(backup: Path, mila: SimpleNamespace) -> str:
    (backup / "manifest.json").unlink()
    return "Dit is geen volledige back-up van dit systeem: manifest.json ontbreekt."


def manifest_cut_off(backup: Path, mila: SimpleNamespace) -> str:
    path = backup / "manifest.json"
    path.write_bytes(path.read_bytes()[:200])
    return "De inhoudsopgave van de back-up (manifest.json) is onleesbaar of onvolledig."


def manifest_of_another_format(backup: Path, mila: SimpleNamespace) -> str:
    edit_manifest(backup, lambda manifest: manifest.update(format_version=2))
    return "Deze back-up is gemaakt met een andere versie van de software en is hier niet te lezen."


@pytest.mark.parametrize(
    "damage",
    [
        database_edited,
        database_overwritten,
        database_removed,
        manifest_removed,
        manifest_cut_off,
        manifest_of_another_format,
    ],
    ids=lambda damage: damage.__name__,
)
def test_backup_whose_database_cannot_be_trusted_is_reported_and_not_restored(
    world: SimpleNamespace, tmp_path: Path, damage: Callable[[Path, SimpleNamespace], str]
) -> None:
    report = world.backend.create_backup()
    reason = damage(report.path, world.mila)

    assert Backend.verify_backup(report.path)[0] == reason
    target = tmp_path / "teruggezet"
    with pytest.raises(KinderboekError) as error:
        Backend.restore_backup(report.path, target)
    message = str(error.value)
    assert message.startswith("Deze back-up kan niet worden teruggezet.") and reason in message
    assert message.endswith("Er is niets teruggezet.")
    assert not target.exists()


def test_folder_that_is_no_backup_is_not_restored(world: SimpleNamespace, tmp_path: Path) -> None:
    """De datamap zelf, de losse kopie van alleen de database of een map die niet bestaat: geen volledige back-up."""
    backend = world.backend
    database_only = backend.backup_database()
    assert database_only.is_file() and database_only.parent == backend.data_dir / "backups"
    no_manifest = "Dit is geen volledige back-up van dit systeem: manifest.json ontbreekt."
    for no_backup in (backend.data_dir, database_only.parent, tmp_path / "bestaat-niet"):
        assert Backend.verify_backup(no_backup) == [no_manifest]
        with pytest.raises(KinderboekError, match="kan niet worden teruggezet"):
            Backend.restore_backup(no_backup, tmp_path / "teruggezet")
    assert not (tmp_path / "teruggezet").exists()


def test_file_that_was_already_damaged_is_not_copied_into_the_backup_but_reported(
    world: SimpleNamespace, tmp_path: Path
) -> None:
    """Een back-up neemt een kapot bestand niet stilletjes over: hij zegt wat er ontbreekt en waarom."""
    backend, mila, noor = world.backend, world.mila, world.noor
    backend.images.path(mila.chosen).unlink()
    backend.books.export_path(noor.export, "cover").write_bytes(b"beschadigd")
    blocked = backend.images.path(noor.reference)
    blocked.unlink()
    blocked.mkdir()  # een map op de plek van het bestand: openen om te lezen lukt dan niet

    report = backend.create_backup()

    assert not report.ok
    assert sorted(report.problems) == sorted(
        [
            f"Bestand van afbeelding #{mila.chosen.id} zit niet in de back-up:"
            " het ontbrak al in de gegevensmap toen de back-up werd gemaakt.",
            f"Bestand van export #{noor.export.id} (omslag) zit niet in de back-up:"
            " het was al beschadigd toen de back-up werd gemaakt (hash klopte niet).",
            f"Bestand van afbeelding #{noor.reference.id} zit niet in de back-up:"
            " het was niet te lezen toen de back-up werd gemaakt.",
        ]
    )
    assert report.file_count == STORED_FILES - 3
    wanted = stored_files(backend.data_dir)
    found = tree(report.path)
    # De overige bestanden, de database en de inhoudsopgave; geen half of fout bestand.
    assert len(found) == STORED_FILES - 3 + 2
    assert all(found[path] == wanted[path] for path in found if path.startswith("files/"))
    assert sorted(entry["reason"] for entry in read_manifest(report.path)["not_saved"]) == [
        "corrupt",
        "missing",
        "unreadable",
    ]
    assert Backend.verify_backup(report.path) == list(report.problems)  # ook later blijft dit gemeld

    restored = Backend.restore_backup(report.path, tmp_path / "teruggezet")
    assert not restored.ok and restored.backup_problems == report.problems
    assert restored.file_count == STORED_FILES - 3
    assert sorted(restored.problems) == sorted(
        [
            f"Bestand van afbeelding #{mila.chosen.id} ontbreekt.",
            f"Bestand van afbeelding #{noor.reference.id} ontbreekt.",
            f"PDF-bestand (omslag) van export #{noor.export.id} ontbreekt.",
        ]
    )


def test_backup_says_so_when_the_database_holds_a_broken_reference(world: SimpleNamespace, tmp_path: Path) -> None:
    """Een verwijzing naar iets wat niet bestaat (gelegd buiten de applicatie om) komt in het rapport."""
    backend = world.backend
    with closing(raw(backend)) as conn:
        orphan = conn.execute(
            "INSERT INTO events (project_id, action, occurred_at) VALUES (987654, 'buitenom', ?)", (NOW,)
        ).lastrowid
    broken = f"Verbroken verwijzing in tabel events (rij {orphan}) naar projects"
    assert backend.check_integrity() == [broken]

    report = backend.create_backup()

    assert list(report.problems) == [f"Database in de back-up: {broken}"]
    restored = Backend.restore_backup(report.path, tmp_path / "teruggezet")  # de gegevens zijn er wel allemaal
    assert list(restored.problems) == [broken] and restored.file_count == STORED_FILES


def test_restore_never_writes_over_existing_data(world: SimpleNamespace, tmp_path: Path) -> None:
    backend = world.backend
    report = backend.create_backup()
    saved, live = tree(report.path), tree(backend.data_dir)
    occupied, a_file = tmp_path / "bezet", tmp_path / "bestand.txt"
    occupied.mkdir()
    (occupied / "notitie.txt").write_text("van iemand anders", encoding="utf-8")
    a_file.write_text("geen map", encoding="utf-8")

    for target in (backend.data_dir, occupied, a_file):
        with pytest.raises(KinderboekError, match="alleen in een nieuwe, lege map"):
            Backend.restore_backup(report.path, target)
    with pytest.raises(KinderboekError, match="buiten de back-up zelf"):
        Backend.restore_backup(report.path, report.path / "terug")

    assert tree(backend.data_dir) == live and tree(report.path) == saved
    assert tree(occupied) == {"notitie.txt": sha256_of(b"van iemand anders")}
    assert a_file.read_text(encoding="utf-8") == "geen map"

    # Wel toegestaan: een map die nog niet bestaat (ook dieper) en een bestaande lege map.
    empty = tmp_path / "leeg"
    empty.mkdir()
    assert Backend.restore_backup(report.path, empty).ok
    assert Backend.restore_backup(report.path, tmp_path / "diep" / "nieuw").ok


def test_restore_judges_the_real_path_not_the_path_as_typed(
    world: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Het lek uit de onafhankelijke controle (bevinding B): ``bestaat-niet/../data`` bestaat volgens het
    besturingssysteem niet, maar is na het aanmaken van de tussenmap gewoon de gegevensmap in gebruik."""
    backend = world.backend
    data_dir = backend.data_dir
    backend.projects.create("Gemaakt na de back-up? Nee: ervoor")
    report = backend.create_backup()
    backend.projects.create("Gemaakt na de back-up")  # dit project zou verdwijnen als de back-up eroverheen ging
    live, saved = tree(data_dir), tree(report.path)
    titles = [project.title for project in backend.projects.list()]

    detours = [
        tmp_path / "bestaat-niet" / ".." / data_dir.name,
        data_dir / "bestaat-niet" / "..",
        tmp_path / "a" / "b" / ".." / ".." / data_dir.name / "." / "",
        Path(os.path.relpath(data_dir, tmp_path)),  # een relatief pad, gezien vanuit de werkmap
    ]
    link = tmp_path / "snelkoppeling"
    try:
        link.symlink_to(data_dir, target_is_directory=True)
        detours += [link, tmp_path / "bestaat-niet" / ".." / link.name]
    except OSError:  # geen rechten voor snelkoppelingen (Windows zonder ontwikkelaarsmodus)
        pass
    monkeypatch.chdir(tmp_path)
    for target in detours:
        with pytest.raises(KinderboekError, match="alleen in een nieuwe, lege map") as error:
            Backend.restore_backup(report.path, target)
        assert str(data_dir) in str(error.value)  # de melding noemt de map waar het werkelijk om gaat
    # Ook als het halverwege misgaat, is er op dat moment nog niets aangeraakt.
    monkeypatch.setattr(backend_module, "_copy_verified", lambda *args, **options: 1 / 0)
    for target in detours:
        with pytest.raises(KinderboekError, match="alleen in een nieuwe, lege map"):
            Backend.restore_backup(report.path, target)
    monkeypatch.undo()

    assert tree(data_dir) == live and tree(report.path) == saved
    assert [project.title for project in Backend(data_dir).projects.list()] == titles
    assert not (tmp_path / "bestaat-niet").exists() and not (tmp_path / "a").exists()
    assert not (data_dir / "bestaat-niet").exists()

    # Een omweg naar een map die echt nieuw is, mag: het rapport noemt het echte pad.
    restored = Backend.restore_backup(report.path, tmp_path / "bestaat-niet" / ".." / "nieuw")
    assert restored.ok and restored.data_dir == tmp_path / "nieuw"
    assert not (tmp_path / "bestaat-niet").exists()


def test_restore_refuses_a_folder_inside_existing_data(world: SimpleNamespace, tmp_path: Path) -> None:
    """Ook een nieuwe submap van een gegevensmap in gebruik is geen plek om terug te zetten (bevinding G)."""
    backend = world.backend
    data_dir = backend.data_dir
    report = backend.create_backup()
    other_backup = backend.create_backup()
    live = tree(data_dir)
    for target in (
        data_dir / "nieuw",
        data_dir / "files" / "zz",
        data_dir / "backups" / "teruggezet",
        data_dir / "diep" / "dieper" / "nieuw",
        tmp_path / "bestaat-niet" / ".." / data_dir.name / "nieuw",
        other_backup.path / "teruggezet",  # een andere back-up is ook een map met een database
    ):
        with pytest.raises(KinderboekError, match="Kies een map buiten bestaande gegevens") as error:
            Backend.restore_backup(report.path, target)
        assert "kinderboek.db" in str(error.value) and str(error.value).endswith("Er is niets gewijzigd.")
    assert tree(data_dir) == live
    assert not (data_dir / "nieuw").exists() and not (data_dir / "files" / "zz").exists()
    assert not (data_dir / "diep").exists() and not (tmp_path / "bestaat-niet").exists()


def test_interrupted_restore_removes_only_what_it_made_itself(
    world: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Zet iemand anders tijdens het terugzetten iets in de map, dan blijft dat staan als het terugzetten mislukt.

    Vroeger werd bij een mislukking de hele map weggegooid.
    """
    report = world.backend.create_backup()
    genuine = backend_module._copy_verified
    target = tmp_path / "doel"
    copied: list[Path] = []

    def someone_else_then_disk_full(source: Path, destination: Path, sha256: str, **options: bool) -> tuple[str, int]:
        if len(copied) == 2:
            (target / "van-een-ander.txt").write_text("niet van de back-up", encoding="utf-8")
            (target / "files" / "map-van-een-ander").mkdir()
        if len(copied) == 3:
            raise OSError(28, "No space left on device")
        copied.append(destination)
        return genuine(source, destination, sha256, **options)

    monkeypatch.setattr(backend_module, "_copy_verified", someone_else_then_disk_full)
    with pytest.raises(KinderboekError, match="Het terugzetten is niet gelukt"):
        Backend.restore_backup(report.path, target)

    assert len(copied) == 3 and not any(path.exists() for path in copied)  # wat wij neerzetten is weer weg
    assert tree(target) == {"van-een-ander.txt": sha256_of(b"niet van de back-up")}
    assert sorted(path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_dir()) == [
        "files",
        "files/map-van-een-ander",
    ]


def test_restore_never_replaces_a_file_that_appears_while_it_runs(
    world: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Staat er op de plek van een terug te zetten bestand intussen iets anders, dan wordt dat niet overschreven."""
    report = world.backend.create_backup()
    genuine = backend_module._copy_verified
    foreign: list[Path] = []
    copied: list[Path] = []

    def someone_was_first(source: Path, destination: Path, sha256: str, **options: bool) -> tuple[str, int]:
        if len(copied) == 2:  # de database en één bestand staan er al
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(b"van iemand anders")
            foreign.append(destination)
        copied.append(destination)
        return genuine(source, destination, sha256, **options)

    monkeypatch.setattr(backend_module, "_copy_verified", someone_was_first)
    target = tmp_path / "doel"
    with pytest.raises(KinderboekError, match="iets anders neergezet") as error:
        Backend.restore_backup(report.path, target)
    assert "Dat is niet overschreven" in str(error.value)
    assert len(foreign) == 1 and foreign[0].read_bytes() == b"van iemand anders"
    assert [path for path in target.rglob("*") if path.is_file()] == foreign  # onze eigen bestanden zijn weer weg

    # Hetzelfde voor de database, en voor het tijdelijke bestand dat er tijdens het kopiëren naast staat.
    monkeypatch.undo()
    real_copy = backend_module._copy_verified
    for name in ("kinderboek.db", "kinderboek.db.deel"):
        occupied = tmp_path / f"bezet-{name}"

        def planted(source: Path, destination: Path, sha256: str, name: str = name, **options: bool) -> tuple[str, int]:
            if not any(destination.parent.iterdir()):
                (destination.parent / name).write_bytes(b"van iemand anders")
            return real_copy(source, destination, sha256, **options)

        with monkeypatch.context() as patch:
            patch.setattr(backend_module, "_copy_verified", planted)
            with pytest.raises(KinderboekError, match="iets anders neergezet"):
                Backend.restore_backup(report.path, occupied)
        assert tree(occupied) == {name: sha256_of(b"van iemand anders")}


def test_malformed_file_reference_is_reported_and_does_not_stop_check_backup_or_restore(
    world: SimpleNamespace, tmp_path: Path
) -> None:
    """Een rij met een bestandsverwijzing die geen geldige hash is (geschreven buiten de applicatie om).

    Vroeger eindigden de controle en het terugzetten dan met een foutmelding, het terugzetten zelfs
    nadat alles al was gekopieerd (bevinding D).
    """
    backend, mila = world.backend, world.mila
    not_a_hash = "Z" * 64
    with closing(raw(backend)) as conn:
        image_id = conn.execute(
            IMAGE_SQL, (mila.project.id, not_a_hash, mila.scene.id, mila.scene.version_id, None, NOW)
        ).lastrowid
        export_id = conn.execute(
            EXPORT_SQL,
            (
                mila.project.id,
                mila.layout.id,
                mila.spec.id,
                mila.stopped.id,
                not_a_hash,
                "0" * 64,
                mila.production.fingerprint,
                NOW,
            ),
        ).lastrowid
    invalid_image = f"Bestand van afbeelding #{image_id}: de database bevat een ongeldige bestandsverwijzing."
    in_the_data = [
        invalid_image,
        f"PDF-bestand (binnenwerk) van export #{export_id}: de database bevat een ongeldige bestandsverwijzing.",
        f"PDF-bestand (omslag) van export #{export_id} ontbreekt.",
    ]
    assert backend.check_integrity() == in_the_data

    report = backend.create_backup()
    in_the_backup = sorted(
        [
            invalid_image,
            f"Bestand van export #{export_id} (binnenwerk): de database bevat een ongeldige bestandsverwijzing.",
            f"Bestand van export #{export_id} (omslag) zit niet in de back-up:"
            " het ontbrak al in de gegevensmap toen de back-up werd gemaakt.",
        ]
    )
    assert sorted(report.problems) == in_the_backup and report.file_count == STORED_FILES

    restored = Backend.restore_backup(report.path, tmp_path / "teruggezet")  # een rapport, geen foutmelding
    assert sorted(restored.backup_problems) == in_the_backup
    assert list(restored.problems) == in_the_data and restored.file_count == STORED_FILES
    assert Backend(restored.data_dir).images.get(image_id).sha256 == not_a_hash


def test_restore_reports_it_when_the_restored_data_cannot_be_opened(
    world: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lukt het bewijs achteraf niet, dan is dat een uitkomst in het rapport en geen foutmelding: de
    bestanden zijn op dat moment al teruggezet en stuk voor stuk nagerekend."""
    report = world.backend.create_backup()

    def cannot_check(self: Backend) -> list[str]:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(Backend, "check_integrity", cannot_check)
    restored = Backend.restore_backup(report.path, tmp_path / "teruggezet")
    monkeypatch.undo()

    assert not restored.ok and restored.backup_problems == ()
    assert list(restored.problems) == [
        "De teruggezette gegevens konden niet worden geopend en gecontroleerd (database is locked)."
    ]
    assert (restored.schema_version, restored.file_count) == (report.schema_version, STORED_FILES)
    assert Backend(restored.data_dir).check_integrity() == []


def test_interrupted_restore_leaves_nothing_half_done(
    world: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Valt het terugzetten halverwege uit (schijf vol), dan blijft er geen halve datamap achter."""
    report = world.backend.create_backup()
    genuine = backend_module._copy_verified
    copied: list[Path] = []

    def disk_full_after_three(source: Path, target: Path, sha256: str, **options: bool) -> tuple[str, int]:
        if len(copied) == 3:
            raise OSError(28, "No space left on device")
        copied.append(target)
        return genuine(source, target, sha256, **options)

    monkeypatch.setattr(backend_module, "_copy_verified", disk_full_after_three)
    new, empty = tmp_path / "nieuw", tmp_path / "leeg"
    empty.mkdir()
    for target in (new, empty):
        copied.clear()
        with pytest.raises(KinderboekError, match="Het terugzetten is niet gelukt") as error:
            Backend.restore_backup(report.path, target)
        assert str(error.value).endswith("Er is niets teruggezet.")
        assert len(copied) == 3  # er stond dus al een database en twee bestanden
    assert not new.exists()
    assert empty.is_dir() and list(empty.iterdir()) == []


def test_backup_made_by_newer_software_is_not_restored(
    world: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = world.backend.create_backup()
    older = db_module.load_migrations()[:-1]
    monkeypatch.setattr(backend_module, "load_migrations", lambda: older)

    expected = rf"nieuwere versie van de software \(schema {report.schema_version}, deze software kent {len(older)}\)"
    with pytest.raises(KinderboekError, match=expected):
        Backend.restore_backup(report.path, tmp_path / "teruggezet")
    assert not (tmp_path / "teruggezet").exists()


def test_interrupted_backup_leaves_no_half_backup_behind(
    world: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend = world.backend

    def disk_full(source: Path, target: Path, sha256: str) -> tuple[str, int]:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(backend_module, "_copy_verified", disk_full)
    with pytest.raises(KinderboekError, match="De back-up is niet gelukt") as error:
        backend.create_backup()
    assert str(error.value).endswith("Er is geen back-up bewaard.")
    assert list((backend.data_dir / "backups").iterdir()) == []

    monkeypatch.undo()
    assert backend.check_integrity() == []
    assert backend.create_backup().ok


def test_backups_in_the_same_second_each_get_their_own_name(
    world: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Dubbelklik op de knop: de tweede back-up overschrijft de eerste niet en mislukt ook niet."""

    class FrozenClock(datetime):
        @classmethod
        def now(cls, tz: object = None) -> datetime:  # type: ignore[override]
            return datetime(2026, 12, 18, 15, 30, 0)

    monkeypatch.setattr(backend_module, "datetime", FrozenClock)
    backend = world.backend

    first = backend.create_backup()
    kept = tree(first.path)
    backend.projects.create("Na de eerste back-up")
    second = backend.create_backup()
    database_only = [backend.backup_database(), backend.backup_database()]

    assert [first.path.name, second.path.name] == ["kinderboek-20261218-153000", "kinderboek-20261218-153000-2"]
    assert first.ok and second.ok and tree(first.path) == kept
    assert (first.row_counts["projects"], second.row_counts["projects"]) == (2, 3)
    # De losse kopie van alleen de database bestaat nog, voor wie die al gebruikte; ook die botst niet.
    assert [path.name for path in database_only] == ["kinderboek-20261218-153000.db", "kinderboek-20261218-153000-2.db"]
    assert all(path.is_file() and path.parent == backend.data_dir / "backups" for path in database_only)
    assert Backend.verify_backup(first.path) == Backend.verify_backup(second.path) == []


def test_backup_of_an_empty_installation_can_be_restored_too(backend: Backend, tmp_path: Path) -> None:
    report = backend.create_backup()
    assert report.ok and (report.file_count, report.file_bytes) == (0, 0)
    assert sorted(tree(report.path)) == ["kinderboek.db", "manifest.json"]

    restored = Backend.restore_backup(report.path, tmp_path / "teruggezet")
    assert restored.ok and restored.file_count == 0
    assert Backend(restored.data_dir).projects.list() == []


def test_check_integrity_reports_what_an_interrupted_save_or_backup_left_behind(
    world: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend, mila = world.backend, world.mila
    report = backend.create_backup()

    # Zo noemt de bestandsopslag zijn tijdelijke bestand echt (afgekeken bij een gewone opslag).
    temporary_names: list[str] = []
    genuine_replace = os.replace

    def remember(source: str, target: Path) -> None:
        temporary_names.append(Path(source).name)
        genuine_replace(source, target)

    monkeypatch.setattr(os, "replace", remember)
    extra = backend.images.import_reference(mila.project.id, png_bytes("orange"), "extra.png")
    monkeypatch.undo()
    assert len(temporary_names) == 1

    # Alsof het programma net vóór het hernoemen is gestopt: het tijdelijke bestand staat er nog.
    folder = backend.images.path(extra).parent
    old_part, new_part = folder / temporary_names[0], folder / f"{temporary_names[0][:-5]}-nu.part"
    old_backup, new_backup = (
        report.path.parent / "kinderboek-20260101-000000.bezig",
        report.path.parent / "kinderboek-20260102-000000.bezig",
    )
    for path in (old_part, new_part):
        path.write_bytes(b"half geschreven")
    for path in (old_backup, new_backup):
        path.mkdir()
    long_ago = time.time() - 3 * 3600
    for path in (old_part, old_backup):
        os.utime(path, (long_ago, long_ago))

    # Alleen wat al een tijd ligt is een achterblijver; wat nu bezig is, is geen probleem.
    assert backend.check_integrity() == [
        f"Achtergebleven tijdelijk bestand in de bestandsopslag: {old_part.relative_to(backend.data_dir).as_posix()}."
        " Een opslag is ooit halverwege afgebroken; het bestand hoort nergens bij.",
        "Onafgemaakte back-up: backups/kinderboek-20260101-000000.bezig. Deze map is niet bruikbaar als back-up.",
    ]
    # Zulke resten zitten een nieuwe back-up niet in de weg en komen er ook niet in terecht.
    clean = backend.create_backup()
    assert clean.ok and not [path for path in tree(clean.path) if path.endswith(".part")]


# ----------------------------------------------------------------------------
# Bekende grenzen. Dit is GEEN bescherming: deze tests leggen vast wat triggers niet kunnen tegenhouden,
# zodat niemand denkt dat het dicht is. De kop van migratie 0003 noemt dezelfde grenzen.
# ----------------------------------------------------------------------------


def test_known_limit_a_connection_that_switches_triggers_off_is_neither_stopped_nor_noticed(
    world: SimpleNamespace,
) -> None:
    """Een verbinding kan triggers voor zichzelf uitzetten zonder het schema te wijzigen. Dan geldt geen
    enkele bewaking, en achteraf is er niets van te zien: de triggers staan er nog."""
    backend, review = world.backend, world.mila.review
    with closing(raw(backend)) as conn:
        if not hasattr(conn, "setconfig"):
            pytest.skip("Connection.setconfig bestaat pas vanaf Python 3.12")
        conn.setconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_TRIGGER, False)
        conn.execute("UPDATE reviews SET verdict = 'approved', notes = 'vervalst' WHERE id = ?", (review.id,))
    assert backend.reviews.list_reviews(review.image_id)[0].notes == "vervalst"
    assert backend.check_integrity() == []  # de controle ziet het niet


def test_known_limit_a_temporary_trigger_of_the_connection_can_skip_the_check_after_insert(
    world: SimpleNamespace,
) -> None:
    """Een verbinding kan eigen tijdelijke triggers maken. Die gaan vóór de triggers van de database af.

    Met ``RAISE(IGNORE)`` in zo'n tijdelijke trigger NA het toevoegen worden de latere triggers overgeslagen
    terwijl de rij blijft staan. Samen met een wisselend id is de controle achteraf zo te ontlopen. De
    controles vooraf zijn hier niet gevoelig voor: daar slaat ``RAISE(IGNORE)`` ook de bewerking zelf over.
    """
    backend, review = world.backend, world.mila.review
    forged = (review.id, review.image_id, NOW)
    with closing(raw(backend)) as conn:
        Flip(conn)
        conn.execute("CREATE TEMP TRIGGER vooraf BEFORE INSERT ON main.reviews BEGIN SELECT RAISE(IGNORE); END")
        conn.execute(
            "INSERT OR REPLACE INTO reviews (id, image_id, verdict, created_at) VALUES (?, ?, 'approved', ?)", forged
        )
        assert conn.execute("SELECT verdict FROM reviews WHERE id = ?", (review.id,)).fetchone()[0] == "needs_changes"
        conn.execute("DROP TRIGGER temp.vooraf")

        conn.execute("CREATE TEMP TRIGGER achteraf AFTER INSERT ON main.reviews BEGIN SELECT RAISE(IGNORE); END")
        conn.execute(
            "INSERT OR REPLACE INTO reviews (id, image_id, verdict, created_at)"
            " VALUES (flip(NULL, ?), ?, 'approved', ?)",
            forged,
        )
        assert conn.execute("SELECT verdict FROM reviews WHERE id = ?", (review.id,)).fetchone()[0] == "approved"
    assert backend.check_integrity() == []  # de controle ziet het niet: een tijdelijke trigger laat geen spoor na


def test_known_limit_an_authorizer_of_the_connection_can_blind_the_guard(world: SimpleNamespace) -> None:
    """Een verbinding kan een eigen authorizer zetten. Die kan elke kolom die een trigger leest als leeg (NULL)
    laten lezen. Dan ziet de bewaking niets meer, en achteraf is er niets van te zien."""
    backend, review = world.backend, world.mila.review

    def blind(action: int, table: str | None, column: str | None, _schema: str | None, trigger: str | None) -> int:
        if action == sqlite3.SQLITE_READ and (table, column) == ("reviews", "id") and trigger:
            return sqlite3.SQLITE_IGNORE
        return sqlite3.SQLITE_OK

    forged = (review.id, review.image_id, NOW)
    statement = "INSERT OR REPLACE INTO reviews (id, image_id, verdict, created_at) VALUES (?, ?, 'approved', ?)"
    with closing(raw(backend)) as conn:
        with pytest.raises(sqlite3.IntegrityError, match="kan niet worden vervangen"):
            conn.execute(statement, forged)  # zonder eigen authorizer: geweigerd
        conn.set_authorizer(blind)
        conn.execute(statement, forged)
        conn.set_authorizer(None)
        assert conn.execute("SELECT verdict FROM reviews WHERE id = ?", (review.id,)).fetchone()[0] == "approved"
    assert backend.check_integrity() == []  # de controle ziet het niet


def test_known_limit_writing_inside_a_value_with_blob_io_passes_every_trigger(world: SimpleNamespace) -> None:
    """Incremental BLOB I/O schrijft binnen een bestaande waarde zonder SQL-opdracht: er gaat geen trigger en
    geen CHECK af. De lengte blijft gelijk, de inhoud niet; achteraf is er niets van te zien."""
    backend, review = world.backend, world.mila.review
    assert review.notes == "Haar klopt niet."
    forged = "Haar klopt goed."  # even lang: BLOB I/O kan een waarde niet langer of korter maken
    with closing(raw(backend)) as conn:
        with pytest.raises(sqlite3.IntegrityError, match="onveranderlijk"):
            conn.execute("UPDATE reviews SET notes = ? WHERE id = ?", (forged, review.id))  # met SQL: geweigerd
        with conn.blobopen("reviews", "notes", review.id) as blob:
            blob.write(forged.encode("utf-8"))
    assert backend.reviews.list_reviews(review.image_id)[0].notes == forged
    assert backend.check_integrity() == []  # de controle ziet het niet


def test_known_limit_switched_off_check_rules_let_a_layout_in_that_the_check_does_report(
    world: SimpleNamespace,
) -> None:
    """``PRAGMA ignore_check_constraints`` zet de CHECK-regels uit. Een opmaak die geen strikte JSON is (NaN)
    komt dan langs de CHECK én langs de opmaak-trigger, die alleen geldige JSON bekijkt. De applicatie (Python)
    leest zo'n opmaak wel. Niet tegengehouden, maar "Gegevens controleren" meldt het."""
    backend, mila, noor = world.backend, world.mila, world.noor
    document = f'{{"cover": {{"image_id": {noor.chosen.id}}}, "marge": NaN}}'
    assert json.loads(document)["cover"]["image_id"] == noor.chosen.id
    with closing(raw(backend)) as conn:
        message = refused(conn, LAYOUT_SQL, (mila.project.id, document, NOW))
        assert message == "CHECK constraint failed: json_valid(data)"
        conn.execute("PRAGMA ignore_check_constraints = ON")
        layout_id = conn.execute(LAYOUT_SQL, (mila.project.id, document, NOW)).lastrowid
    assert backend.check_integrity() == [
        "integrity_check: CHECK constraint failed in book_layout_versions",
        f"Opmaakversie {layout_id} gebruikt afbeelding #{noor.chosen.id} van een ander project als omslagbeeld.",
    ]


@pytest.mark.ui
def test_system_screen_makes_a_full_backup_and_says_what_the_check_found(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """De knoppen in het scherm Systeem: wat is er bewaard, is de controle geslaagd, en wat vond de controle?"""
    from streamlit.testing.v1 import AppTest  # hier pas: de rest van dit bestand heeft de schermen niet nodig

    backend = Backend(data_dir)
    project = backend.projects.create("Mila en de verdwenen ster", "Fictief testproject")
    backend.images.import_reference(project.id, png_bytes("#336699"), "mila.png", title="Mila")
    lost = backend.images.import_reference(project.id, png_bytes("#993366"), "vos.png", title="Vos")
    monkeypatch.setenv(ENV_DATA_DIR, str(data_dir))

    def press(label: str) -> AppTest:
        at = AppTest.from_file(APP, default_timeout=60)
        at.session_state["_nav_request"] = "system"
        at.run()
        next(button for button in at.button if button.label == label).click()
        return at.run()

    at = press("Volledige back-up maken")
    assert [element.value for element in (*at.exception, *at.error, *at.warning)] == []
    assert len(at.success) == 1
    assert "2 bestanden" in at.success[0].value and "De controle is geslaagd" in at.success[0].value
    made = Path(at.code[-1].value)
    assert made.parent == data_dir / "backups" and Backend.verify_backup(made) == []

    at = press("Gegevens controleren")
    assert [element.value for element in (*at.exception, *at.error, *at.warning)] == []
    assert [element.value for element in at.success] == [
        "Alles in orde: de database is intact, de bewaking is compleet en alle bestanden kloppen."
    ]

    # Ontbreekt er een bestand, dan zegt het scherm dat erbij in plaats van "gelukt".
    backend.images.path(lost).unlink()
    at = press("Volledige back-up maken")
    assert [element.value for element in (*at.exception, *at.error, *at.success)] == []
    assert len(at.warning) == 1
    assert "de controle is niet geslaagd" in at.warning[0].value and "1 bestand " in at.warning[0].value
    assert (
        f"Bestand van afbeelding #{lost.id} zit niet in de back-up:"
        " het ontbrak al in de gegevensmap toen de back-up werd gemaakt."
    ) in [element.value for element in at.text]

    # De controle zegt het ook, in gewone taal (eerder stond er "1 probleem/problemen gevonden").
    at = press("Gegevens controleren")
    assert [element.value for element in (*at.exception, *at.warning, *at.success)] == []
    assert [element.value for element in at.error] == ["1 probleem gevonden:"]
    assert [element.value for element in at.text] == [f"Bestand van afbeelding #{lost.id} ontbreekt."]
