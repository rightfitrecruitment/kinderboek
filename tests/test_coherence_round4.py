"""Samenhang na de integratie van ronde 4 (C1, C2, CTX, SV1, ST en L2; ontwerp §9.4 en §9.5).

Elk pakket van ronde 4 is apart getest. Deze tests gaan over wat pas na het samenvoegen kan:

- de keten van ontwerp §9.5: het voorbeeldboek -> review-PDF -> goedkeuring door een mens -> vrijgegeven boek;
  drukklaar geweigerd zonder bevestigde maten en zonder geldige goedkeuring; een bevestigde inzending van het
  testprofiel Sophie tot een productie met haar eerste stappen;
- de koppelingen tussen de pakketten: de prijzen van ST in de prijstabel van SV1 (bevinding ST-M8), een gescripte
  weigering van SV1 die bij een stap aankomt als fout van de engine (SV1-F1), de hulpjes van de tests van C1 die nu
  de echte services van C2 en L2 gebruiken, en een drukklare export na een goedkeuring van een andere versie
  (SR3-m1);
- de regels die de integratie gelijktrok: elke naam in het logboek heeft een label, de volgorde van de stappen,
  ``Issue.check_id`` als laatste veld en de regeleinden van vastgepinde bestanden (ST-M3).

Alle gegevens zijn fictief; er gaat niets over het netwerk en er is geen betaalde aanroep.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib
import json
from pathlib import Path

import pytest
from engine_helpers import TEST_ACTOR, allow_small_books, approve_book, confirm_spec, make_book
from helpers import png_bytes
from step_helpers import ENGINE_GATEWAY_ERRORS, make_context
from test_backend_files import add_master, png
from test_production import latest_export, new_job, new_project, release_pdf, review_pdf, submit, take
from test_production import judge as judge_book

from kinderboek import core, demo_book, engine
from kinderboek.core import Backend, KinderboekError, Project, models, taxonomy
from kinderboek.core.models import Issue
from kinderboek.engine import ENGINE_VERSION, context
from kinderboek.engine.context import JobConfig, StepDefinition, StepResult
from kinderboek.engine.preview import rasterize
from kinderboek.engine.standards import check_intake_shape, default_pins, load_set
from kinderboek.orchestrator.pipeline import PIPELINE, initial_steps
from kinderboek.profiles import load_profile
from kinderboek.services.faults import Fault, FaultScript
from kinderboek.services.pricing import PriceTable, estimate_text_micros
from kinderboek.services.testing import ScriptedGateway, ScriptedGatewayError
from kinderboek.services.types import Message, TextRequest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "kinderboek"
#: Een mens (fictief) en de runner van de engine.
HUMAN = "Tester (fictief)"
RUNNER = "engine:runner-1"
#: Een vraag aan de schrijver van een fictief verhaal (geen echte klant).
REQUEST = TextRequest(
    task="story_concept",
    system="Je schrijft een fictief prentenboek.",
    messages=(Message("user", "Bedenk een idee voor een fictief kind van zes."),),
    metadata={"target": "", "attempt": "1"},
)


# ----------------------------------------------------------------------------
# Het logboek: elke naam heeft een label (bevinding C2-integratie-labels)
# ----------------------------------------------------------------------------


def _event_names_in(path: Path) -> set[str]:
    """Alle namen die ``record_event(..., action=...)`` in dit bestand kan schrijven.

    Een vaste tekst, een keuze tussen twee vaste teksten (``a if x else b``) of een constante van de module.
    Iets anders kan deze test niet nalopen: dan faalt hij, zodat een nieuwe vorm hier bewust bij komt.
    """
    text = path.read_text(encoding="utf-8")
    if "record_event(" not in text:
        return set()
    parts = path.relative_to(SRC.parent).with_suffix("").parts
    module = importlib.import_module(".".join(parts[:-1] if parts[-1] == "__init__" else parts))
    names: set[str] = set()

    def resolve(node: ast.expr) -> list[str]:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return [node.value]
        if isinstance(node, ast.IfExp):
            return resolve(node.body) + resolve(node.orelse)
        if isinstance(node, ast.Name) and isinstance(getattr(module, node.id, None), str):
            return [getattr(module, node.id)]
        raise AssertionError(
            f"{path.relative_to(ROOT)}:{node.lineno}: de naam van deze logregel is niet na te lopen "
            f"({ast.unparse(node)}); geef een vaste tekst of een constante van de module."
        )

    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Call):
            called = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            if called == "record_event":
                (action,) = [keyword.value for keyword in node.keywords if keyword.arg == "action"]
                names.update(resolve(action))
    return names


def test_every_event_name_written_by_core_has_a_label() -> None:
    """Het Lab toont het logboek met ``taxonomy.EVENT_LABELS``; een naam zonder label stond er als ruwe sleutel.

    Bij de integratie van ronde 4 ontbrak alleen ``reference.unarchived`` (C2). Deze test loopt elke aanroep van
    ``record_event`` in de broncode na, zodat een nieuwe naam niet meer ongemerkt zonder label blijft.
    """
    names: set[str] = set()
    for path in sorted(SRC.rglob("*.py")):
        names |= _event_names_in(path)
    assert len(names) > 60 and {"reference.unarchived", "intake.received", "book.reviewed"} <= names
    missing = sorted(name for name in names if not str(taxonomy.EVENT_LABELS.get(name, "")).strip())
    assert missing == []


def test_reference_archive_and_unarchive_are_labelled(backend: Backend, project: Project) -> None:
    image = backend.images.import_reference(project.id, png_bytes("#3a5f8a"), "held.png", title="Proefbeeld (fictief)")
    reference = backend.references.add_reference(project.id, "HELD-MILA", "character", image.id, is_mock=False,
                                                 actor=HUMAN)
    backend.references.set_reference_archived(reference.id, True, actor=HUMAN)
    backend.references.set_reference_archived(reference.id, False, actor=HUMAN)
    latest = backend.projects.events(project.id, limit=2)
    assert [event.action for event in reversed(latest)] == ["reference.archived", "reference.unarchived"]
    assert [taxonomy.EVENT_LABELS[event.action] for event in reversed(latest)] == [
        "Referentie gearchiveerd", "Referentie teruggezet"
    ]


def test_issue_check_id_is_the_last_field_with_a_default() -> None:
    """``Issue.check_id`` (L2, ontwerp N8) staat als laatste veld met standaardwaarde: oude aanroepen blijven werken."""
    last = dataclasses.fields(Issue)[-1]
    assert (last.name, last.default) == ("check_id", "")


def test_core_exports_the_book_review_models() -> None:
    """De modellen van de beoordeling van een boek (L2) staan naast de andere modellen in ``kinderboek.core``."""
    assert (core.BookReview, core.FeedbackItem) == (models.BookReview, models.FeedbackItem)
    assert {"BookReview", "FeedbackItem"} <= set(core.__all__)


# ----------------------------------------------------------------------------
# De volgorde van de stappen en de vastgepinde bestanden
# ----------------------------------------------------------------------------


def test_step_keys_follow_the_pipeline() -> None:
    """``taxonomy.STEP_KEYS`` staat in de volgorde van ontwerp §5.1 en ``PIPELINE``: ``feedback`` vóór ``release``."""
    assert list(taxonomy.STEP_KEYS) == list(dict.fromkeys(node.step_key for node in PIPELINE))
    keys = list(taxonomy.STEP_KEYS)
    assert keys.index("await_review") < keys.index("feedback") < keys.index("release") == len(keys) - 1


#: Bestanden die op elk platform byte voor byte gelijk moeten blijven (bevinding ST-M3).
PINNED_PATTERNS = (
    "src/kinderboek/engine/standards/data/*.json",
    "src/kinderboek/profiles/data/*.json",
    "src/kinderboek/profiles/data/1.2/*.json",
    "src/kinderboek/core/migrations/*.sql",
)


def test_pinned_files_keep_their_bytes_on_every_platform() -> None:
    """``.gitattributes`` zet de regeleinden van vastgepinde bestanden vast op LF (ook bij core.autocrlf=true).

    Zonder die regel maakt Git for Windows er CRLF van; dan klopt de vastgepinde sha256 van de bytes niet meer
    (tests/test_standards.py::test_own_files_pinned). Lettertypen zijn binair.
    """
    rules = {
        line.split()[0]: line.split()[1:]
        for line in (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }
    for pattern in PINNED_PATTERNS:
        assert rules.get(pattern) == ["text", "eol=lf"], pattern
        files = sorted(ROOT.glob(pattern))
        assert files, pattern
        assert [path.name for path in files if b"\r" in path.read_bytes()] == []
    assert rules.get("*.ttf") == ["binary"]


# ----------------------------------------------------------------------------
# Prijzen: de standaard van ST in de prijstabel van SV1 (bevinding ST-M8)
# ----------------------------------------------------------------------------


def test_pricing_standard_loads_into_the_price_table() -> None:
    """De werkende overdracht is het hele bestand, niet ``{"version": ..., **data}`` (de overdracht van ST noemde
    die vorm; de prijstabel weigert hem)."""
    standard = load_set(default_pins()).get("pricing")
    whole = {"key": standard.key, "version": standard.version, "status": standard.status, "source": standard.source,
             "data": standard.data}
    table = PriceTable.from_dict(whole)
    raw = json.loads((SRC / "engine" / "standards" / "data" / f"pricing@{standard.version}.json").read_text("utf-8"))
    # Sinds ronde 5a is pricing@0.2 de hoogste versie (met OpenAI erbij); een nieuwe productie legt die vast.
    assert PriceTable.from_dict(raw) == table and table.version == standard.version == "0.2"
    assert set(table.prices) == {(entry["provider"], entry["model"]) for entry in standard.data["prices"]}
    for (provider, model), price in table.prices.items():
        assert price.price_ref == f"pricing@{standard.version}:{provider}:{model}"
    for entry in standard.data.get("not_priced", []):
        assert table.get(entry["provider"], entry["model"]) is None  # bewust zonder prijs: een echte aanroep weigert
    with pytest.raises(ValueError, match="Onbekende sleutel"):
        PriceTable.from_dict({"version": standard.version, **standard.data})
    # Een schatting met een geverifieerde tekstprijs uit de standaard: een bovengrens groter dan 0.
    text_prices = [price for price in table.prices.values()
                   if price.is_verified and price.input_micros_per_mtok and price.output_micros_per_mtok]
    assert text_prices and all(estimate_text_micros(price, REQUEST) > 0 for price in text_prices)


# ----------------------------------------------------------------------------
# Een gescripte weigering komt bij de stap aan als fout van de engine (bevinding SV1-F1)
# ----------------------------------------------------------------------------


def _concept_step() -> tuple[StepDefinition, list[BaseException]]:
    """Een kleine stap zoals een stappakket hem schrijft: een gatewayfout wordt een tegengehouden uitkomst."""
    seen: list[BaseException] = []

    def run(ctx: context.StepContext) -> StepResult:
        try:
            ctx.gateway.text(REQUEST, role="writer", purpose="concept")
        except context.GatewayError as exc:
            seen.append(exc)
            return StepResult(status="blocked", reason=exc.block_reason, message=exc.message, detail=exc.detail)
        return StepResult(status="succeeded")

    return StepDefinition("story_concept", ("",), "1", lambda ctx: [], run), seen


def _gateway(kind: str) -> ScriptedGateway:
    return ScriptedGateway({"story_concept": lambda request, call: {"titel": "Fictief"}},
                           faults=FaultScript([Fault(kind, "*", calls=())]))


@pytest.mark.parametrize(
    ("fault", "error", "reason"),
    [
        ("refusal", context.ProviderRejected, "provider_rejected"),
        ("server_error", context.ProviderUnavailable, "provider_unavailable"),
        ("permanent", context.ProviderNeedsHuman, "provider_needs_human"),
    ],
)
def test_scripted_refusal_reaches_the_step_as_an_engine_error(
    backend: Backend, fault: str, error: type, reason: str
) -> None:
    """Een stap vangt ``GatewayError`` van de engine; ``make_context`` koppelt die klassen aan ``ScriptedGateway``.

    Zonder die koppeling gooide de nep-gateway zijn eigen ``ScriptedGatewayError`` (geen ``GatewayError``), en
    ging de fout langs de stap heen. ``services`` importeert de engine niet: de koppeling zit in de testhulp.
    """
    gateway = _gateway(fault)
    assert gateway.error_types == {}  # de nep-gateway zelf kent de engine niet
    ctx = make_context(backend, step_key="story_concept", gateway=gateway)
    assert ctx.gateway is gateway and dict(gateway.error_types) == dict(ENGINE_GATEWAY_ERRORS)
    step, seen = _concept_step()

    result = step.run(ctx)

    (caught,) = seen
    assert type(caught) is error and isinstance(caught, KinderboekError)
    assert (result.status, result.reason) == ("blocked", reason) and reason in taxonomy.JOB_STATUS_REASONS["blocked"]
    assert caught.block_reason == reason and result.message == caught.message
    if fault == "refusal":
        assert result.detail == caught.detail == {"outcome": "refusal"}


def test_own_error_types_of_a_test_stay(backend: Backend) -> None:
    """Wat een test zelf koppelt, laat ``make_context`` staan; zonder context blijft de gewone nep-fout."""

    class OwnRejection(Exception):
        def __init__(self, message: str, *, call_id: int | None = None, detail: dict | None = None) -> None:
            super().__init__(message)

    gateway = _gateway("refusal")
    gateway.error_types = {"provider_rejected": OwnRejection}
    ctx = make_context(backend, step_key="story_concept", gateway=gateway)
    assert gateway.error_types["provider_rejected"] is OwnRejection
    assert gateway.error_types["provider_unavailable"] is context.ProviderUnavailable
    with pytest.raises(OwnRejection):
        ctx.gateway.text(REQUEST, role="writer", purpose="concept")
    with pytest.raises(ScriptedGatewayError) as plain:
        _gateway("refusal").text(REQUEST, role="writer", purpose="concept")
    assert plain.value.block_reason == "provider_rejected"


# ----------------------------------------------------------------------------
# De hulpjes van de tests van C1 gebruiken de echte services van C2 en L2
# ----------------------------------------------------------------------------


def test_production_test_helpers_use_the_real_services(backend: Backend) -> None:
    """De nep-inzending, -review-PDF, -beoordeling, -vrijgave en -merkmaster van C1 zijn vervangen (ronde 4)."""
    project_id = new_project(backend, "Fictief project voor de hulpjes")
    first = backend.intake.latest(project_id)
    assert (first.source, first.intake_version, first.project_id) == ("test", 1, project_id)
    newer = backend.intake.get(submit(backend, project_id))
    assert (newer.external_id, newer.intake_version) == (first.external_id, 2)
    job = take(backend, new_job(backend, project_id))
    assert backend.intake.get(job.submission_id).intake_version == 3

    assert backend.books.list_exports(project_id) == []
    review_id = review_pdf(backend, project_id)
    review = latest_export(backend, project_id, "review")
    assert review.id == review_id and review.fingerprint == engine.build_plan(backend, project_id).fingerprint
    assert backend.books.read_export(review, "interior").startswith(b"%PDF")
    approval_id = judge_book(backend, project_id, "approved")
    approval = backend.books.latest_review(project_id)
    assert (approval.id, approval.decision, approval.fingerprint) == (approval_id, "approved", review.fingerprint)
    released = release_pdf(backend, project_id)
    assert latest_export(backend, project_id, "released").id == released
    actions = {event.action for event in backend.projects.events(project_id, limit=1_000)}
    assert {"intake.received", "book.output_exported", "book.reviewed"} <= actions

    stored = backend.files.put_image(png("#2f6f4f"))
    master = backend.references.get_master(add_master(backend, stored))
    assert (master.sha256, master.status, master.imported_by) == (stored.sha256, "imported", "Tester")
    assert backend.check_integrity() == []


# ----------------------------------------------------------------------------
# Drukklaar na een goedkeuring van een andere versie (bevinding SR3-m1)
# ----------------------------------------------------------------------------


def test_final_after_approval_of_another_version_is_blocked_with_a_reason(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Vroeger: een kale ``sqlite3.IntegrityError`` en een "mislukte" poging; en het bevestigen van de maten
    veranderde de vingerafdruk al (ontwerp N2 zegt: dat maakt een goedkeuring niet ongeldig)."""
    allow_small_books(monkeypatch)
    make_book(backend, project, ["spread"], confirm=False)
    review = approve_book(backend, project.id)
    confirm_spec(backend)  # dezelfde maten, nu door een mens bevestigd: de goedkeuring blijft geldig (N2)
    final = engine.export_output(backend, project.id, "final", is_mock=False, actor=TEST_ACTOR)
    assert final.fingerprint == review.fingerprint

    # Daarna verandert het boek: drukklaar wordt tegengehouden met een reden, niet met een databasefout.
    (scene,) = backend.scenes.list(project.id)
    backend.scenes.update(scene.id, scene.title, "Een andere zin van het fictieve verhaal.", "", [])
    with pytest.raises(engine.ExportBlocked) as blocked:
        engine.export_output(backend, project.id, "final", is_mock=False, actor=TEST_ACTOR)
    (missing,) = [reason for reason in blocked.value.attempt.reasons if reason["code"] == "approval_missing"]
    assert missing["message"].startswith("Drukklare bestanden maken kan alleen met een geldige goedkeuring")
    assert "is van een andere versie" in missing["message"] and "IntegrityError" not in str(blocked.value)
    statuses = [attempt.status for attempt in backend.books.list_export_attempts(project.id)]
    assert "failed" not in statuses and statuses.count("blocked") == 1
    assert backend.projects.events(project.id, limit=1)[0].action == "book.export_blocked"


# ----------------------------------------------------------------------------
# De keten van ontwerp §9.5 na ronde 4
# ----------------------------------------------------------------------------


def _blocked_codes(backend: Backend, project_id: int, kind: str) -> list[str]:
    with pytest.raises(engine.ExportBlocked) as blocked:
        engine.export_output(backend, project_id, kind, is_mock=False, actor=HUMAN)
    return [reason["code"] for reason in blocked.value.attempt.reasons]


def test_chain_of_design_9_5(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Het voorbeeldboek (zoals ``python -m kinderboek.demo_book``) tot een vrijgegeven boek, en Sophie tot een
    productie. Wat hier gedrukt wordt, is een voorbeeld: getekende placeholders, geen AI-beelden en geen order."""
    monkeypatch.setenv("KINDERBOEK_DATA_DIR", str(data_dir))
    demo_book.main()
    backend = Backend()
    assert backend.data_dir == data_dir.resolve()
    (project,) = backend.projects.list()

    # Drukklaar kan niet: de maten van de drukker zijn niet bevestigd en er is geen goedkeuring.
    assert set(_blocked_codes(backend, project.id, "final")) >= {"spec_unconfirmed", "approval_missing"}
    review = engine.export_output(backend, project.id, "review", is_mock=False, actor=HUMAN)
    assert review.page_count == 24
    # De review-PDF: kaft + binnenwerk in leesvolgorde (migratie 0006, EXPORT_KINDS).
    assert len(rasterize(backend.books.read_export(review, "interior"), 6)) == review.page_count + 1
    assert _blocked_codes(backend, project.id, "released") == ["approval_missing"]
    backend.books.record_review(project.id, "approved", review.fingerprint, "Beoordelaar (fictief)")
    released = engine.export_output(backend, project.id, "released", is_mock=False, actor=HUMAN)
    assert (released.fingerprint, released.page_count) == (review.fingerprint, 24)
    # Met een geldige goedkeuring blijft drukklaar tegengehouden tot een mens de maten bevestigt.
    assert _blocked_codes(backend, project.id, "final") == ["spec_unconfirmed"]

    # Sophie, bevestigde variant: inzending (C2) -> productie (C1) met de eerste stappen (CTX), standaarden (ST).
    profile = load_profile("sophie", "confirmed")
    submission = profile.submission
    contract = load_set(default_pins()).get("intake_contract")
    # Sinds ronde 5a loopt deze keten met vragenlijst 1.2 (Standaard V2): het profiel en de standaard horen bij elkaar.
    assert submission["payload"]["contract_version"] == contract.version == "1.2"
    assert check_intake_shape(submission["payload"], contract) == []
    receipt = backend.intake.receive(
        source=submission["source"],
        external_id=submission["external_id"],
        intake_version=submission["intake_version"],
        contract_version=submission["payload"]["contract_version"],
        payload=submission["payload"],
        title="Sophie (fictief testprofiel)",
        actor=HUMAN,
    )
    assert receipt.created and receipt.project_created
    config = JobConfig.default("mock", standards=default_pins(), engine_version=ENGINE_VERSION)
    job = backend.production.create_job(
        receipt.submission.project_id, receipt.submission.id, mode="mock", config=config.to_dict(), budget_micros=0,
        actor=HUMAN,
    )
    steps = backend.production.ensure_steps(job.id, initial_steps(), actor=RUNNER)
    assert [(step.step_key, step.scope) for step in steps] == initial_steps()
    assert {step.status for step in steps} == {"pending"} and job.status == "queued"
    assert JobConfig.from_dict(backend.production.latest_config(job.id).config) == config
    assert load_set(config.standards).pins() == default_pins()
    assert backend.check_integrity() == []
