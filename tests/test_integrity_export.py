"""De exportpoort: een definitieve export komt alleen door de kern als alles klopt (audit 18-12-2026).

Bevindingen uit docs/audit-2026-12-18/scenarios-en-bevindingen.md:

- O1   de poort zat alleen in de engine; de kern legde elke aangeleverde "PDF" vast (proef p08);
- O2   de maten bevestigen en exporteren kon zonder naam;
- O3   beoordelingen en open fouten telden niet mee in de controle vóór het drukken;
- O8   een boek zonder één woord verhaaltekst kon definitief worden geëxporteerd;
- O10  een dubbele export levert een tweede, aparte export op (zo bedoeld, hier vastgelegd);
- O12  tegengehouden exportpogingen kwamen niet in het logboek (proef p11b);
- O15  een technische fout bij het exporteren (bijvoorbeeld een volle schijf).

Drie lagen, elk apart getest:

1. de engine (``engine.export_final``): de controle vóór het drukken; elke poging staat in het logboek;
2. de kern (``begin_export`` / ``complete_export``): rekent alles zelf na, ook als de engine wordt omzeild;
3. de database (migratie 0005): weigert een export zonder geldige, open poging, ook via losse SQL.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sqlite3
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

import pytest
from engine_helpers import (
    PAGE_150,
    TEST_ACTOR,
    add_scene,
    codes,
    confirm_spec,
    core_export,
    gate_parts,
    make_book,
    pdf_document,
    picture,
)

from kinderboek import engine
from kinderboek.core import Backend, NotFoundError, Project, ValidationError
from kinderboek.core import db as db_module
from kinderboek.core.books import ExportRefused, measure_pdf
from kinderboek.core.filestore import FileStore
from kinderboek.demo_book import create_demo_book
from kinderboek.engine import DEFAULT_SPEC

NOW = "2026-12-19T10:00:00.000Z"


def raw(backend: Backend) -> sqlite3.Connection:
    """Een kale verbinding, buiten de applicatie om (zoals een los script of databaseprogramma)."""
    return sqlite3.connect(backend.db.path, isolation_level=None)


def refused(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> str:
    """De database moet dit weigeren; geeft de melding terug."""
    with pytest.raises(sqlite3.IntegrityError) as refusal:
        conn.execute(sql, params)
    return str(refusal.value)


def selected_image(backend: Backend, project: Project):
    (image,) = backend.images.list(project.id, kind="generated", status="selected")
    return image


def pdf_files(backend: Backend) -> list[Path]:
    return sorted(backend.data_dir.joinpath("files").rglob("*.pdf"))


def logged(backend: Backend, project_id: int, count: int = 2) -> list[str]:
    return [event.action for event in backend.projects.events(project_id, limit=count)]


def warning_codes(export) -> list[str]:
    """De waarschuwingen waarmee een export is gemaakt (de beelden van ``make_book`` geven er al een paar)."""
    return [warning["code"] for warning in export.manifest["warnings"]]


# ----------------------------------------------------------------------------
# 1. De gewone weg: het complete voorbeeldboek
# ----------------------------------------------------------------------------


def test_complete_demo_book_is_exported_and_reads_back_with_a_verified_hash(backend: Backend) -> None:
    project = create_demo_book(backend, dpi=150)
    confirm_spec(backend)
    export = engine.export_final(backend, project.id, actor=TEST_ACTOR, note="eerste proefdruk")

    expected = ("final", TEST_ACTOR, 24, "eerste proefdruk")
    assert (export.kind, export.created_by, export.page_count, export.note) == expected
    attempt = backend.books.get_export_attempt(export.attempt_id)
    assert (attempt.status, attempt.export_id, attempt.reasons, attempt.created_by) == (
        "completed",
        export.id,
        [],
        TEST_ACTOR,
    )
    assert attempt.closed_at == export.created_at
    for part, pages in (("interior", 24), ("cover", 1)):
        data = backend.books.read_export(export, part)
        assert hashlib.sha256(data).hexdigest() == getattr(export, f"{part}_sha256")
        # De kern leest het bestand van ReportLab zelf na, zonder engine.
        assert measure_pdf(data).page_count == pages
    assert logged(backend, project.id) == ["book.exported", "book.export_started"]
    assert backend.books.list_export_attempts(project.id) == [attempt]
    assert backend.check_integrity() == []


# ----------------------------------------------------------------------------
# 2. De engine houdt tegen, en elke poging staat in het logboek (O3, O12)
# ----------------------------------------------------------------------------


def test_open_serious_issue_blocks_the_export_and_the_attempt_is_logged(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["page"])
    image = selected_image(backend, project)
    issue = backend.reviews.add_issue(image.id, "character", "high", "Het gezicht van Mila klopt niet")

    with pytest.raises(engine.ExportBlocked) as blocked:
        engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert codes(blocked.value.findings) == ["image_open_issue"]
    attempt = blocked.value.attempt
    assert f"Poging #{attempt.id} staat met de redenen in het logboek" in str(blocked.value)
    assert (attempt.status, attempt.created_by, attempt.export_id) == ("blocked", TEST_ACTOR, None)
    assert [reason["code"] for reason in attempt.reasons] == ["image_open_issue"]
    assert f"fout #{issue.id}" in attempt.reasons[0]["message"]
    assert backend.books.list_exports(project.id) == [] and pdf_files(backend) == []

    event, started = backend.projects.events(project.id, limit=2)
    assert (event.action, event.actor, event.subject_id) == ("book.export_blocked", TEST_ACTOR, attempt.id)
    assert f"fout #{issue.id}" in event.details["reason"]
    assert (started.action, started.subject_id) == ("book.export_started", attempt.id)

    # Een kleine open fout houdt het drukken niet tegen: dat is een waarschuwing (in de verantwoording).
    backend.reviews.set_issue_status(issue.id, "resolved")
    backend.reviews.add_issue(image.id, "clothing", "medium", "De mouw is iets te lang")
    export = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert "image_open_issue_minor" in warning_codes(export) and "image_open_issue" not in warning_codes(export)


def test_selected_image_whose_latest_review_is_a_rejection_blocks_the_export(
    backend: Backend, project: Project
) -> None:
    make_book(backend, project, ["page"])
    image = selected_image(backend, project)
    backend.reviews.add_review(image.id, "approved")
    review = backend.reviews.add_review(image.id, "rejected", notes="De vos heeft drie poten")
    assert backend.images.get(image.id).status == "selected"  # het beeld is nog gekozen; het oordeel telt

    with pytest.raises(engine.ExportBlocked) as blocked:
        engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert codes(blocked.value.findings) == ["image_review_rejected"]
    assert f"beoordeling #{review.id}" in blocked.value.findings[0].message
    assert backend.books.list_export_attempts(project.id)[0].status == "blocked"

    # "Aanpassen" is een waarschuwing; een nieuwe goedkeuring geeft het beeld helemaal vrij.
    backend.reviews.add_review(image.id, "needs_changes")
    warned = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert "image_review_needs_changes" in warning_codes(warned)
    backend.reviews.add_review(image.id, "approved")
    approved = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert not {"image_review_needs_changes", "image_review_rejected"} & set(warning_codes(approved))


def test_unconfirmed_dimensions_block_the_export_and_the_attempt_is_logged(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["page"], confirm=False)
    with pytest.raises(engine.ExportBlocked) as blocked:
        engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert "spec_unconfirmed" in codes(blocked.value.findings)
    (attempt,) = backend.books.list_export_attempts(project.id)
    assert attempt.status == "blocked" and "spec_unconfirmed" in [reason["code"] for reason in attempt.reasons]
    assert logged(backend, project.id) == ["book.export_blocked", "book.export_started"]
    assert backend.books.list_exports(project.id) == []


def test_book_without_a_word_of_story_is_blocked_but_one_silent_scene_is_only_a_warning(
    backend: Backend, project: Project
) -> None:
    """Bevinding O8. Een preview of proef kan wel; de definitieve export niet."""
    make_book(backend, project, ["page", "page"], text="")
    plan = engine.build_plan(backend, project.id)
    assert "no_story_text" in codes(plan.errors)
    with pytest.raises(engine.ExportBlocked):
        engine.export_final(backend, project.id, actor=TEST_ACTOR)
    # De kern houdt het ook tegen als de engine wordt omzeild (een leeg verslag van de controle).
    with pytest.raises(ExportRefused) as refusal:
        core_export(backend, project.id)
    assert "no_story_text" in [reason["code"] for reason in refusal.value.reasons]

    # Eén scène met tekst is genoeg; de stille scène blijft een waarschuwing.
    first = backend.scenes.list(project.id)[0]
    text = "Mila kijkt omhoog naar de sterren."
    backend.scenes.update(first.id, first.title, text, first.illustration_brief, first.entity_ids)
    export = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert warning_codes(export).count("scene_without_text") == 1


def test_empty_name_is_refused_for_exporting_and_confirming_and_nothing_is_recorded(
    backend: Backend, project: Project
) -> None:
    """Bevinding O2: wie exporteert of de maten bevestigt, staat erbij."""
    make_book(backend, project, ["page"])
    events = len(backend.projects.events(project.id, limit=1000))
    for nobody in ("", "   ", "\u200b\u200b", "\n\t"):
        with pytest.raises(ValidationError, match="Vul eerst je naam in"):
            engine.export_final(backend, project.id, actor=nobody)
        with pytest.raises(ValidationError, match="Vul eerst je naam in"):
            backend.books.begin_export(project.id, actor=nobody)
    assert backend.books.list_export_attempts(project.id) == [] and backend.books.list_exports(project.id) == []
    assert len(backend.projects.events(project.id, limit=1000)) == events

    spec = backend.books.get_print_spec(DEFAULT_SPEC.product_id)
    for nobody in ("", "   ", "\u200b"):
        with pytest.raises(ValidationError, match="Vul eerst je naam in"):
            backend.books.save_print_spec(
                spec.product_id, spec.data, confirmed=True, source_note="test: maten uit de portal", actor=nobody
            )
    assert backend.books.print_spec_history(spec.product_id) == [spec]
    # Niet bevestigen kan nog steeds zonder naam: dan wordt er niets bevestigd.
    unconfirmed = backend.books.save_print_spec(spec.product_id, {**spec.data, "page_width_mm": 220.0}, confirmed=False)
    assert (unconfirmed.is_confirmed, unconfirmed.created_by) == (False, "")


def test_a_technical_failure_closes_the_attempt_as_failed(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Bevinding O15: een volle schijf is geen tegengehouden boek, maar ook dat staat in het logboek."""
    make_book(backend, project, ["page"])

    def disk_full(self: FileStore, data: bytes) -> None:
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as patch:
        patch.setattr(FileStore, "store_pdf", disk_full)
        with pytest.raises(OSError, match="No space left on device"):
            engine.export_final(backend, project.id, actor=TEST_ACTOR)
    (attempt,) = backend.books.list_export_attempts(project.id)
    assert attempt.status == "failed" and attempt.closed_at
    assert attempt.reasons == [
        {
            "code": "technical_error",
            "where": "Export",
            "message": "Een bestand kon niet worden gelezen of opgeslagen (No space left on device).",
        }
    ]
    assert logged(backend, project.id) == ["book.export_failed", "book.export_started"]
    assert backend.books.list_exports(project.id) == [] and pdf_files(backend) == []

    # Een onverwachte fout in de engine sluit de poging ook af; de oorspronkelijke fout komt terug.
    def broken(*_args: object, **_kwargs: object) -> bytes:
        raise RuntimeError("tekenfout")

    with monkeypatch.context() as patch:
        patch.setattr(engine.book, "render_cover", broken)
        with pytest.raises(RuntimeError, match="tekenfout"):
            engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert backend.books.list_export_attempts(project.id)[0].reasons[0]["message"] == (
        "Er ging iets mis bij het maken van de export: tekenfout"
    )

    # Daarna gewoon opnieuw: een nieuwe poging, en die lukt.
    export = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert [attempt.status for attempt in backend.books.list_export_attempts(project.id)] == [
        "completed",
        "failed",
        "failed",
    ]
    assert backend.books.get_export_attempt(export.attempt_id).export_id == export.id


def test_exporting_twice_gives_two_exports_each_with_its_own_attempt(backend: Backend, project: Project) -> None:
    """Bevinding O10, vastgelegd zoals het nu werkt: een export vervangt nooit een oude; een tweede klik is
    een tweede export. De bestanden zijn gelijk (dezelfde invoer geeft dezelfde bytes) en staan er één keer."""
    make_book(backend, project, ["page"])
    first = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    second = engine.export_final(backend, project.id, actor="Tweede tester")
    assert second.id > first.id and second.attempt_id != first.attempt_id
    assert (second.interior_sha256, second.cover_sha256) == (first.interior_sha256, first.cover_sha256)
    assert len(pdf_files(backend)) == 2
    assert [export.created_by for export in backend.books.list_exports(project.id)] == ["Tweede tester", TEST_ACTOR]


def test_completed_project_can_still_be_exported_but_its_layout_is_locked(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["page"])
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(project.id, status=status)
    layout = backend.books.get_layout(project.id)
    with pytest.raises(ValidationError, match="Dit project is afgerond; de inhoud kan niet meer worden gewijzigd"):
        backend.books.save_layout(project.id, {**layout.data, "font_size": 18})
    assert backend.books.layout_history(project.id) == [layout]

    export = engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert backend.books.read_export(export, "interior").startswith(b"%PDF-")


# ----------------------------------------------------------------------------
# 3. De kern rekent zelf na, ook als de engine wordt omzeild (O1)
# ----------------------------------------------------------------------------


def test_the_old_way_of_recording_any_pdf_is_gone(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["page"])
    with pytest.raises(ValidationError, match="alleen vastgelegd via de exportpoort"):
        backend.books.record_export(
            project.id,
            interior_pdf=b"%PDF-1.4\n%%EOF\n",
            cover_pdf=b"%PDF-1.4\n%%EOF\n",
            page_count=24,
            manifest={},
            layout_version_id=None,
            print_spec_version_id=None,
            actor=TEST_ACTOR,
        )
    assert backend.books.list_exports(project.id) == [] and backend.books.list_export_attempts(project.id) == []


def test_audit_probe_p08_empty_project_with_unconfirmed_dimensions_gets_no_export(backend: Backend) -> None:
    """Letterlijk proef p08: een leeg project, geen bevestigde maten en twee "PDF's" van een paar bytes."""
    project = backend.projects.create("Leeg project", "Fictief testproject")
    attempt = backend.books.begin_export(project.id, actor=TEST_ACTOR)
    with pytest.raises(ExportRefused) as refusal:
        backend.books.complete_export(
            attempt,
            interior_pdf=b"%PDF-1.4\n% niets\n%%EOF\n",
            cover_pdf=b"%PDF-1.4\n% niets\n%%EOF\n",
            manifest={"title": "Leeg"},
            check_report=[],
            layout_version_id=None,
            print_spec_version_id=None,
        )
    found = [reason["code"] for reason in refusal.value.reasons]
    assert {"pdf_unreadable", "manifest_invalid", "spec_missing", "no_scenes"} <= set(found), found
    assert backend.books.get_export_attempt(attempt.id).status == "blocked"
    assert backend.books.list_exports(project.id) == [] and pdf_files(backend) == []


def test_the_core_accepts_an_export_whose_every_claim_checks_out(backend: Backend, project: Project) -> None:
    """De tegenproef voor de tabel hieronder: zonder vervalsing komt de export er wel."""
    make_book(backend, project, ["page"])
    export = core_export(backend, project.id)
    assert backend.books.get_export_attempt(export.attempt_id).status == "completed"
    assert len(pdf_files(backend)) == 2 and backend.check_integrity() == []


def _claim(data: bytes, sizes: list[tuple[float, float]]) -> dict:
    return {"bytes": len(data), "pages": len(sizes), "page_sizes_mm": [list(size) for size in sorted(set(sizes))]}


def _files(parts: dict, *, interior: list | None = None, cover: list | None = None, pages: int | None = None) -> dict:
    """Andere PDF-bestanden met een verantwoording die ze eerlijk beschrijft: alleen de bestanden zelf kloppen niet."""
    manifest = copy.deepcopy(parts["manifest"])
    changes: dict = {"manifest": manifest}
    if interior is not None:
        changes["interior_pdf"] = pdf_document(interior, "vervalst binnenwerk")
        manifest["interior_pdf"] = _claim(changes["interior_pdf"], interior)
    if cover is not None:
        changes["cover_pdf"] = pdf_document(cover, "vervalst omslag")
        manifest["cover_pdf"] = _claim(changes["cover_pdf"], cover)
    if pages is not None:
        manifest["page_count"] = pages
    return changes


def _manifest(parts: dict, change: Callable[[dict], None]) -> dict:
    manifest = copy.deepcopy(parts["manifest"])
    change(manifest)
    return {"manifest": manifest}


def _new_spec(backend: Backend, *, confirmed: bool) -> None:
    spec = backend.books.get_print_spec(DEFAULT_SPEC.product_id)
    backend.books.save_print_spec(
        spec.product_id,
        {**spec.data, "safe_margin_mm": float(spec.data.get("safe_margin_mm", 10.0)) + 1},
        confirmed=confirmed,
        source_note="test: maten uit de portal",
        actor=TEST_ACTOR,
    )


def _unconfirmed_latest(backend: Backend, parts: dict) -> dict:
    _new_spec(backend, confirmed=False)
    latest = backend.books.get_print_spec(DEFAULT_SPEC.product_id)
    return {
        "print_spec_version_id": latest.id,
        **_manifest(parts, lambda manifest: manifest["print_spec"].update(version_id=latest.id, **latest.data)),
    }


def _other_project(backend: Backend) -> Project:
    other = backend.projects.create("Een ander boek", "Fictief testproject")
    backend.books.save_layout(other.id, {"font_size": 18})
    return other


def _damage_image(backend: Backend, project: Project) -> dict:
    path = backend.images.path(selected_image(backend, project))
    path.write_bytes(picture(PAGE_150, "#FF00FF"))
    return {}


#: (wat er wordt vervalst, de reden die de kern moet geven, de vervalsing). Elke vervalsing krijgt een
#: geldige poging en verder precies wat ``gate_parts`` maakt; zo is zeker dat alleen dit het probleem is.
FORGERIES: list[tuple[str, str, Callable[[Backend, Project, dict], dict]]] = [
    ("geen echte PDF", "pdf_unreadable", lambda b, p, parts: {"interior_pdf": b"%PDF-1.4\n% niets\n%%EOF\n"}),
    (
        "A4 in plaats van 216 x 216 mm",
        "pdf_page_size",
        lambda b, p, parts: _files(parts, interior=[(210.0, 297.0)] * 24),
    ),
    ("te weinig pagina's", "pdf_page_count", lambda b, p, parts: _files(parts, interior=[(216.0, 216.0)] * 20)),
    ("omslag te smal", "pdf_page_size", lambda b, p, parts: _files(parts, cover=[(400.0, 254.0)])),
    ("omslag van twee pagina's", "pdf_page_count", lambda b, p, parts: _files(parts, cover=[(478.0, 254.0)] * 2)),
    (
        "de verantwoording beschrijft een ander bestand",
        "pdf_not_as_reported",
        lambda b, p, parts: _manifest(parts, lambda m: m["interior_pdf"].update(bytes=m["interior_pdf"]["bytes"] + 1)),
    ),
    (
        "een rug die niet bij het aantal pagina's hoort",
        "cover_width_mismatch",
        lambda b, p, parts: _manifest(parts, lambda m: m["cover"].update(spine_mm=9.0)),
    ),
    (
        "andere pagina's dan de opmaak vraagt",
        "page_count_mismatch",
        lambda b, p, parts: _files(parts, interior=[(216.0, 216.0)] * 28, pages=28),
    ),
    (
        "een blokkerende fout in het verslag",
        "image_low_dpi",
        lambda b, p, parts: {
            "check_report": [
                {"severity": "error", "code": "image_low_dpi", "where": "Scène 1", "message": "Te weinig pixels."}
            ]
        },
    ),
    ("een verslag dat geen verslag is", "report_invalid", lambda b, p, parts: {"check_report": "alles goed"}),
    (
        "een waarschuwing die niet in de verantwoording staat",
        "report_mismatch",
        lambda b, p, parts: {
            "check_report": [{"severity": "warning", "code": "x", "where": "Boek", "message": "Let op."}]
        },
    ),
    ("een lege verantwoording", "manifest_invalid", lambda b, p, parts: {"manifest": {}}),
    (
        "een verantwoording van een ander project",
        "manifest_invalid",
        lambda b, p, parts: _manifest(parts, lambda m: m.update(project_id=_other_project(b).id)),
    ),
    (
        "andere maten dan de vastgelegde versie",
        "spec_mismatch",
        lambda b, p, parts: _manifest(parts, lambda m: m["print_spec"].update(page_width_mm=220.0)),
    ),
    ("intussen nieuwe maten", "spec_outdated", lambda b, p, parts: _new_spec(b, confirmed=True) or {}),
    ("de nieuwste maten zijn niet bevestigd", "spec_unconfirmed", lambda b, p, parts: _unconfirmed_latest(b, parts)),
    (
        "intussen een nieuwe opmaak",
        "layout_outdated",
        lambda b, p, parts: b.books.save_layout(p.id, {**b.books.get_layout(p.id).data, "font_size": 18}) and {},
    ),
    ("geen opmaakversie genoemd", "layout_outdated", lambda b, p, parts: {"layout_version_id": None}),
    (
        "de opmaak van een ander project",
        "layout_invalid",
        lambda b, p, parts: {"layout_version_id": b.books.get_layout(_other_project(b).id).id},
    ),
    ("andere scènes", "scenes_changed", lambda b, p, parts: _manifest(parts, lambda m: m.update(scenes=[]))),
    (
        "een ander beeld dan het gekozen beeld",
        "image_not_as_chosen",
        lambda b, p, parts: _manifest(parts, lambda m: m["scenes"][0].update(image_sha256="0" * 64)),
    ),
    (
        "een ander omslagbeeld dan het gekozen beeld",
        "cover_not_as_chosen",
        lambda b, p, parts: _manifest(parts, lambda m: m["cover"].update(image_id=m["scenes"][0]["image_id"])),
    ),
    ("het beeldbestand is veranderd", "image_file_changed", lambda b, p, parts: _damage_image(b, p)),
    (
        "het gekozen beeld is afgekeurd bij Beoordelen",
        "image_review_rejected",
        lambda b, p, parts: b.reviews.add_review(selected_image(b, p).id, "rejected") and {},
    ),
    (
        "bij het gekozen beeld staat een ernstige fout open",
        "image_open_issue",
        lambda b, p, parts: b.reviews.add_issue(selected_image(b, p).id, "character", "high", "Drie armen") and {},
    ),
    (
        "het omslagbeeld is afgekeurd",
        "cover_image_missing",
        lambda b, p, parts: b.images.set_status(parts["manifest"]["cover"]["image_id"], "rejected") and {},
    ),
]


@pytest.mark.parametrize(
    ("code", "forge"),
    [(code, forge) for _what, code, forge in FORGERIES],
    ids=[what for what, *_rest in FORGERIES],
)
def test_the_core_refuses_an_export_that_does_not_check_out(
    backend: Backend, project: Project, code: str, forge: Callable[[Backend, Project, dict], dict]
) -> None:
    make_book(backend, project, ["page"])
    parts = gate_parts(backend, project.id)
    attempt = backend.books.begin_export(project.id, actor=TEST_ACTOR)
    changes = forge(backend, project, parts)

    with pytest.raises(ExportRefused) as refusal:
        backend.books.complete_export(attempt, **{**parts, **changes})
    found = [reason["code"] for reason in refusal.value.reasons]
    assert found == [code], found
    assert refusal.value.attempt.id == attempt.id
    assert f"Exportpoging #{attempt.id} staat met de redenen in het logboek" in str(refusal.value)

    closed = backend.books.get_export_attempt(attempt.id)
    assert (closed.status, closed.reasons, closed.export_id) == ("blocked", refusal.value.reasons, None)
    assert backend.books.list_exports(project.id) == [] and pdf_files(backend) == []
    event = backend.projects.events(project.id, limit=1)[0]
    assert (event.action, event.subject_id, event.actor, event.details["count"]) == (
        "book.export_blocked",
        attempt.id,
        TEST_ACTOR,
        1,
    )


def test_an_attempt_is_closed_once_and_only_its_own_project_counts(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["page"])
    blocked = backend.books.block_export(
        backend.books.begin_export(project.id, actor=TEST_ACTOR),
        [{"code": "test", "where": "Boek", "message": "Tegengehouden in een test."}],
    )
    export = core_export(backend, project.id)
    completed = backend.books.get_export_attempt(export.attempt_id)
    failed = backend.books.fail_export(backend.books.begin_export(project.id, actor=TEST_ACTOR), "Schijf vol.")
    rows = len(backend.books.list_export_attempts(project.id))

    for closed in (blocked, completed, failed):
        state = {"blocked": "tegengehouden", "completed": "gelukt", "failed": "mislukt"}[closed.status]
        with pytest.raises(ValidationError, match=f"Exportpoging #{closed.id} is al afgesloten \\({state}"):
            backend.books.complete_export(closed, **gate_parts(backend, project.id))
        with pytest.raises(ValidationError, match="al afgesloten"):
            backend.books.block_export(closed.id, [{"message": "nog eens"}])
        with pytest.raises(ValidationError, match="al afgesloten"):
            backend.books.fail_export(closed, "nog eens")
    assert backend.books.get_export_attempt(blocked.id) == blocked
    assert len(backend.books.list_export_attempts(project.id)) == rows
    assert [export.id for export in backend.books.list_exports(project.id)] == [export.id]

    open_attempt = backend.books.begin_export(project.id, actor=TEST_ACTOR)
    with pytest.raises(ValidationError, match="minstens één reden"):
        backend.books.block_export(open_attempt, [])
    with pytest.raises(ValidationError, match="uitleg"):
        backend.books.block_export(open_attempt, [{"code": "x"}])
    assert backend.books.get_export_attempt(open_attempt.id).status == "open"
    with pytest.raises(ValidationError, match="Onbekende soort export"):
        backend.books.begin_export(project.id, actor=TEST_ACTOR, kind="proef")
    with pytest.raises(NotFoundError):
        backend.books.begin_export(987_654, actor=TEST_ACTOR)

    # Pogingen horen bij hun project: het andere project ziet ze niet.
    other = backend.projects.create("Een ander boek")
    assert backend.books.list_export_attempts(other.id) == []
    newest = [attempt.id for attempt in backend.books.list_export_attempts(project.id)][:2]
    assert newest == [open_attempt.id, failed.id]


def test_review_state_only_answers_for_images_of_the_project(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["page"])
    image = selected_image(backend, project)
    other = backend.projects.create("Een ander boek")
    stranger = backend.images.import_generated(other.id, picture((40, 40), "#123456"), "x.png")
    review = backend.reviews.add_review(image.id, "needs_changes")
    states = backend.books.review_state(project.id, [image.id, stranger.id, 987_654])
    assert list(states) == [image.id]
    assert (states[image.id].latest_verdict, states[image.id].latest_review_id) == ("needs_changes", review.id)


# ----------------------------------------------------------------------------
# 4. De database weigert een export zonder geldige, open poging (migratie 0005)
# ----------------------------------------------------------------------------

EXPORT_COLUMNS = (
    "project_id",
    "kind",
    "attempt_id",
    "layout_version_id",
    "print_spec_version_id",
    "page_count",
    "interior_sha256",
    "interior_bytes",
    "cover_sha256",
    "cover_bytes",
    "manifest",
    "created_by",
    "created_at",
)


def _sql(row: dict, **changes: object) -> tuple[str, tuple]:
    """Een INSERT in book_exports met de waarden van ``row``, met ``changes`` erin."""
    values = {**row, **changes}
    columns, marks = ", ".join(values), ", ".join("?" * len(values))
    return f"INSERT INTO book_exports ({columns}) VALUES ({marks})", tuple(values.values())


def insert_export(conn: sqlite3.Connection, row: dict, **changes: object) -> int:
    return conn.execute(*_sql(row, **changes)).lastrowid


def test_database_refuses_an_export_without_a_valid_open_attempt(backend: Backend, project: Project) -> None:
    """Met losse SQL, buiten de kern om: een export kan alleen als afronding van een open poging."""
    make_book(backend, project, ["page"])
    export = core_export(backend, project.id)
    blocked = backend.books.block_export(
        backend.books.begin_export(project.id, actor=TEST_ACTOR), [{"message": "Tegengehouden in een test."}]
    )
    other = backend.projects.create("Een ander boek")
    foreign = backend.books.begin_export(other.id, actor=TEST_ACTOR)
    attempt = backend.books.begin_export(project.id, actor=TEST_ACTOR)
    with closing(raw(backend)) as conn:
        conn.row_factory = sqlite3.Row
        stored = conn.execute(f"SELECT {', '.join(EXPORT_COLUMNS)} FROM book_exports WHERE id = ?", (export.id,))
        row = {**dict(stored.fetchone()), "attempt_id": attempt.id, "created_at": NOW}

        assert "hoort bij een exportpoging" in refused(conn, *_sql(row, attempt_id=None))
        assert "hoort niet bij het project" in refused(conn, *_sql(row, attempt_id=foreign.id))
        assert "hoort niet bij het project" in refused(conn, *_sql(row, attempt_id=987_654))
        assert "al afgesloten" in refused(conn, *_sql(row, attempt_id=blocked.id))
        assert "al afgesloten" in refused(conn, *_sql(row, attempt_id=export.attempt_id))
        assert "door wie de exportpoging begon" in refused(conn, *_sql(row, created_by="Iemand anders"))
        assert "soort export is een andere" in refused(conn, *_sql(row, kind="proef"))
        spec = backend.books.get_print_spec(DEFAULT_SPEC.product_id)
        _new_spec(backend, confirmed=False)
        assert "nieuwste maten van de drukker" in refused(conn, *_sql(row))  # de vorige versie is niet meer de nieuwste
        latest = backend.books.get_print_spec(DEFAULT_SPEC.product_id)
        assert "nieuwste maten van de drukker" in refused(conn, *_sql(row, print_spec_version_id=latest.id))
        assert latest.id != spec.id

        # De tegenproef: met bevestigde nieuwste maten mag het, en dan sluit de database de poging zelf af.
        _new_spec(backend, confirmed=True)
        newest = backend.books.get_print_spec(DEFAULT_SPEC.product_id)
        new_id = insert_export(conn, row, print_spec_version_id=newest.id)
        assert "al afgesloten" in refused(conn, *_sql(row, print_spec_version_id=newest.id))
    closed = backend.books.get_export_attempt(attempt.id)
    assert (closed.status, closed.export_id, closed.closed_at) == ("completed", new_id, NOW)
    assert backend.books.get_export_attempt(foreign.id).status == "open"


def test_database_keeps_attempts_and_their_link_to_the_export_as_they_are(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["page"])
    export = core_export(backend, project.id)
    blocked = backend.books.block_export(
        backend.books.begin_export(project.id, actor=TEST_ACTOR), [{"message": "Tegengehouden in een test."}]
    )
    attempt = backend.books.begin_export(project.id, actor=TEST_ACTOR)
    with closing(raw(backend)) as conn:
        deleted = refused(conn, "DELETE FROM export_attempts WHERE id = ?", (attempt.id,))
        assert "verwijderen is niet toegestaan" in deleted
        for sql in (
            "UPDATE export_attempts SET status = 'open', closed_at = NULL, reasons = '[]' WHERE id = ?",
            "UPDATE export_attempts SET reasons = '[{\"message\": \"anders\"}]' WHERE id = ?",
            "UPDATE export_attempts SET created_by = 'Iemand anders' WHERE id = ?",
        ):
            assert "een afgesloten exportpoging ligt vast" in refused(conn, sql, (blocked.id,))
        assert "alleen de afloop" in refused(
            conn, "UPDATE export_attempts SET created_by = 'Iemand anders' WHERE id = ?", (attempt.id,)
        )
        assert "hoort bij de export die hij opleverde" in refused(
            conn,
            "UPDATE export_attempts SET status = 'completed', export_id = ?, closed_at = ? WHERE id = ?",
            (export.id, NOW, attempt.id),
        )
        elsewhere = backend.projects.create("Ander").id
        assert "kan niet naar een ander project" in refused(
            conn, "UPDATE export_attempts SET project_id = ? WHERE id = ?", (elsewhere, attempt.id)
        )
        for column, value in (("kind", "proef"), ("attempt_id", attempt.id), ("attempt_id", None)):
            assert "een export ligt vast" in refused(
                conn, f"UPDATE book_exports SET {column} = ? WHERE id = ?", (value, export.id)
            )

        new_attempt = (
            "INSERT INTO export_attempts (project_id, kind, status, reasons, export_id, created_by, created_at,"
            " closed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
        )
        unknown_kind = (project.id, "proef", "open", "[]", None, "T", NOW, None)
        assert "onbekende soort export" in refused(conn, new_attempt, unknown_kind)
        assert "CHECK" in refused(conn, new_attempt, (project.id, "final", "open", "[]", None, "  ", NOW, None))
        assert "CHECK" in refused(conn, new_attempt, (project.id, "final", "blocked", "[]", None, "T", NOW, NOW))
        assert "CHECK" in refused(conn, new_attempt, (project.id, "final", "completed", "[]", None, "T", NOW, NOW))
        assert "hoort bij de export die hij opleverde" in refused(
            conn, new_attempt, (project.id, "final", "completed", "[]", export.id, "T", NOW, NOW)
        )
        # Bevestigde maten alleen met een naam.
        assert "met de naam van wie ze bevestigde" in refused(
            conn,
            "INSERT INTO print_spec_versions"
            " (product_id, version_no, data, is_confirmed, source_note, created_by, created_at)"
            " VALUES (?, 99, '{}', 1, 'portal', ' ', ?)",
            (DEFAULT_SPEC.product_id, NOW),
        )
    assert backend.check_integrity() == []


# ----------------------------------------------------------------------------
# 5. Van vóór de exportpoort: bestaande exports blijven geldig, een bevestiging zonder naam telt niet
# ----------------------------------------------------------------------------


def test_migration_0005_keeps_old_exports_and_ignores_a_confirmation_without_a_name(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    migrations = db_module.load_migrations()
    assert migrations[4].name == "0005_export_attempts.sql"
    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations[:4])
    old = Backend(data_dir)
    assert old.db.schema_version() == 4
    project = old.projects.create("Mila en de verdwenen ster", "Fictief testproject")
    make_book(old, project, ["page"], confirm=False)
    printer_fields = ("page_width_mm", "page_height_mm", "cover_base_width_mm", "cover_height_mm", "cover_wrap_mm")
    spec_data = {key: getattr(DEFAULT_SPEC, key) for key in printer_fields}
    interior = old.files.store_pdf(pdf_document([(216.0, 216.0)] * 24, "oud binnenwerk"))
    cover = old.files.store_pdf(pdf_document([(478.0, 254.0)], "oud omslag"))
    with closing(raw(old)) as conn:
        # Zo kon het vóór 0005: maten "bevestigd" zonder naam, en een export zonder poging.
        spec_id = conn.execute(
            "INSERT INTO print_spec_versions"
            " (product_id, version_no, data, is_confirmed, source_note, created_by, created_at)"
            " VALUES (?, 1, ?, 1, 'test: maten uit de portal', '', ?)",
            (DEFAULT_SPEC.product_id, json.dumps(spec_data), NOW),
        ).lastrowid
        export_id = conn.execute(
            "INSERT INTO book_exports (project_id, layout_version_id, print_spec_version_id, page_count,"
            " interior_sha256, interior_bytes, cover_sha256, cover_bytes, manifest, created_at)"
            " VALUES (?, ?, ?, 24, ?, ?, ?, ?, '{}', ?)",
            (
                project.id,
                old.books.get_layout(project.id).id,
                spec_id,
                interior.sha256,
                interior.byte_size,
                cover.sha256,
                cover.byte_size,
                NOW,
            ),
        ).lastrowid
    assert old.check_integrity() == []

    monkeypatch.setattr(db_module, "load_migrations", lambda: migrations)
    new = Backend(data_dir)
    assert new.db.schema_version() == len(migrations)
    # De oude export blijft geldig en leesbaar: soort 'final', zonder poging.
    legacy = new.books.get_export(export_id)
    assert (legacy.kind, legacy.attempt_id) == ("final", None)
    assert hashlib.sha256(new.books.read_export(legacy, "interior")).hexdigest() == interior.sha256
    assert new.books.list_export_attempts(project.id) == []
    assert new.check_integrity() == []

    # De bevestiging zonder naam telt niet: de engine vraagt om bevestigen, de kern en de database weigeren.
    assert "spec_unconfirmed" in codes(engine.build_plan(new, project.id).errors)
    with pytest.raises(engine.ExportBlocked):
        engine.export_final(new, project.id, actor=TEST_ACTOR)
    with pytest.raises(ExportRefused) as refusal:
        core_export(new, project.id)
    assert [reason["code"] for reason in refusal.value.reasons] == ["spec_without_name"]

    # Opnieuw bevestigen, met naam, maakt een nieuwe versie (ook al zijn de maten gelijk); dan lukt het.
    confirmed = new.books.save_print_spec(
        DEFAULT_SPEC.product_id, spec_data, confirmed=True, source_note="test: maten uit de portal", actor=TEST_ACTOR
    )
    assert (confirmed.version_no, confirmed.created_by) == (2, TEST_ACTOR)
    export = engine.export_final(new, project.id, actor=TEST_ACTOR)
    assert export.print_spec_version_id == confirmed.id
    assert new.check_integrity() == []


# ----------------------------------------------------------------------------
# 6. De kern leest PDF-bestanden zelf na
# ----------------------------------------------------------------------------


def test_the_core_measures_the_pdfs_of_the_engine_itself(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["page"], page_count=28)
    plan = engine.build_plan(backend, project.id)
    interior = measure_pdf(engine.render_interior(backend, plan, quality="preview"))
    cover = measure_pdf(engine.render_cover(backend, plan, quality="preview"))
    assert (interior.page_count, set(interior.page_sizes_mm)) == (28, {(216.0, 216.0)})
    assert cover.page_count == 1
    assert cover.page_sizes_mm[0] == pytest.approx((plan.cover.width_mm, plan.cover.height_mm), abs=0.01)


def _rewrite(data: bytes, old: bytes, new: bytes) -> bytes:
    """Verander iets in een PDF van ``pdf_document`` en houd de kruisverwijzingen kloppend (zelfde lengte)."""
    assert len(old) == len(new) and data.count(old) == 1
    return data.replace(old, new)


@pytest.mark.parametrize(
    ("what", "data"),
    [
        ("geen PDF", b"Hallo, ik ben geen PDF."),
        ("leeg", b""),
        ("half", pdf_document([(216.0, 216.0)] * 3)[:200]),
        ("zonder einde", pdf_document([(216.0, 216.0)]).replace(b"%%EOF", b"%%END")),
        ("beveiligd", pdf_document([(216.0, 216.0)], trailer_extra="/Encrypt 4 0 R ")),
        ("gedraaid", pdf_document([(216.0, 216.0)], page_extra="/Rotate 90 ")),
        ("met een kleiner snijvlak", pdf_document([(216.0, 216.0)], page_extra="/TrimBox [0 0 600 600] ")),
        ("met een schaalfactor", pdf_document([(216.0, 216.0)], page_extra="/UserUnit 2 ")),
        ("te weinig pagina's in de boom", _rewrite(pdf_document([(216.0, 216.0)] * 2), b"/Count 2", b"/Count 3")),
        ("verschoven object", _rewrite(pdf_document([(216.0, 216.0)]), b"1 0 obj", b"7 0 obj")),
    ],
)
def test_the_core_refuses_a_pdf_it_cannot_check(what: str, data: bytes) -> None:
    with pytest.raises(ValidationError) as refusal:
        measure_pdf(data)
    message = str(refusal.value)
    explained = message == "Dit is geen PDF-bestand." or message.startswith("Het PDF-bestand is niet na te lezen: ")
    assert explained, (what, message)


def test_the_core_does_not_read_cross_reference_streams() -> None:
    """PDF 1.5 kan kruisverwijzingen in een (gecomprimeerde) stroom bewaren; die vorm leest de kern niet."""
    data = pdf_document([(216.0, 216.0)])
    start = data.rindex(b"xref\n0 ")
    stream = b"9 0 obj\n<< /Type /XRef /Size 5 /W [1 4 2] /Root 1 0 R /Length 0 >>\nstream\n\nendstream\nendobj\n"
    forged = data[:start] + stream + f"startxref\n{start}\n%%EOF\n".encode()
    with pytest.raises(ValidationError, match="kruisverwijzingen in een stroom"):
        measure_pdf(forged)


def test_the_gate_looks_at_the_book_as_it_is_now(backend: Backend, project: Project) -> None:
    """Een boek dat in stappen ontstaat: de poort kijkt naar de opslag van nu, niet naar die van eerder."""
    add_scene(backend, project, "De tuin", size=PAGE_150)
    confirm_spec(backend)
    parts = gate_parts(backend, project.id)
    add_scene(backend, project, "Het bos", size=PAGE_150, color="#1F3B73")
    with pytest.raises(ExportRefused) as refusal:
        core_export(backend, project.id, **{key: parts[key] for key in ("manifest", "interior_pdf", "cover_pdf")})
    assert [reason["code"] for reason in refusal.value.reasons] == ["scenes_changed"]
    assert core_export(backend, project.id).manifest["scenes"][1]["scene_id"] == backend.scenes.list(project.id)[1].id
