"""Tests voor de context van een stap (``engine/context.py``, CTX, ontwerp §4.6 en §6.2).

De instellingen van een productie (``JobConfig``), de invoer en de vingerafdruk van een stap, de scopes,
de fouten van de gateway, de uitkomst en de definitie van een stap, en de context zelf (met
``tests/step_helpers.make_context``).
"""

from __future__ import annotations

import dataclasses
import json
import math

import pytest
import schema_rows
from helpers import png_bytes
from step_helpers import NoGateway, finish_run, make_book_review, make_context, sibling_context

from kinderboek import engine
from kinderboek.core import Backend, taxonomy
from kinderboek.core.canonical import sha256_json, sha256_text
from kinderboek.core.errors import KinderboekError, ValidationError
from kinderboek.engine import context
from kinderboek.engine.standards import StandardSet, default_pins
from kinderboek.engine.context import (
    ROLES,
    BudgetExceeded,
    CredentialsMissing,
    GatewayError,
    InputRef,
    JobConfig,
    PaidCallsDisabled,
    PriceUnknown,
    ProviderNeedsHuman,
    ProviderRejected,
    ProviderUnavailable,
    ProvisionalStandards,
    RoleConfig,
    StepContext,
    StepDefinition,
    StepResult,
    config_part,
    input_fingerprint,
    ref_scope,
    review_scope,
    scene_scope,
    scope_kind,
)

PINS = {"intake_contract": {"version": "1.1.0", "sha256": "c" * 64}}


def mock_config(**changes: object) -> JobConfig:
    return dataclasses.replace(JobConfig.default("mock", standards=PINS, engine_version=4), **changes)


def live_config(**changes: object) -> JobConfig:
    return dataclasses.replace(JobConfig.default("live", standards=PINS, engine_version=4), **changes)


def with_role(config: JobConfig, role: str, **changes: object) -> JobConfig:
    roles = dict(config.roles)
    roles[role] = dataclasses.replace(roles[role], **changes)
    return dataclasses.replace(config, roles=roles)


def ref(kind: str, name: str, text: str, ref_id: int | None = None) -> InputRef:
    return InputRef(kind, name, ref_id, sha256_text(text))


# ----------------------------------------------------------------------------
# Acceptatietests (ontwerp §9, CTX)
# ----------------------------------------------------------------------------


def test_jobconfig_roundtrip_and_refusals() -> None:
    for config in (mock_config(), live_config(), mock_config(step_caps_micros={"scene_art": 5}, max_image_attempts=4)):
        data = config.to_dict()
        assert json.loads(json.dumps(data)) == data  # zuiver JSON
        assert JobConfig.from_dict(json.loads(json.dumps(data))) == config
        assert set(data) == {item.name for item in dataclasses.fields(JobConfig)}
        assert set(data["roles"]) == set(ROLES)

    mock, live = mock_config(), live_config()
    assert {role.provider for role in mock.roles.values()} == {"mock"}
    assert "mock" not in {role.provider for role in live.roles.values()}
    # V2-BEELD (ronde 5a): was "16:9". Volgens Standaard V2 is elke dubbele pagina 2:1 (ontwerp §17.6); een productie
    # van vóór ronde 5a houdt haar eigen 16:9 (test_old_job_configs_still_load).
    for config in (mock, live):
        assert (config.roles["illustrator"].image_size, config.roles["illustrator"].aspect_ratio) == ("4K", "2:1")
        assert dict(config.masters) == {"style_master": "VIS-S02", "layout_master": "VIS-L02"}
        assert dict(config.temporary_retries) == {"google": 2, "openai": 2, "anthropic": 0, "mock": 2}
    assert all(not role.fallback_provider for role in live.roles.values())  # reservemodel standaard uit (O-6)
    assert (mock.standards, mock.engine_version) == (PINS, 4)
    assert JobConfig.default("mock", standards={}, engine_version=engine.ENGINE_VERSION).engine_version == engine.ENGINE_VERSION
    # Een ontbrekende sleutel met een standaard krijgt die standaard.
    minimal = {"mode": "mock", "roles": mock.to_dict()["roles"]}
    assert JobConfig.from_dict(minimal) == JobConfig(mode="mock", roles=mock.roles)

    data = mock.to_dict()
    refusals = [
        ({**data, "onbekend": 1}, "Onbekende sleutel"),
        ({key: value for key, value in data.items() if key != "roles"}, "roles"),
        ({key: value for key, value in data.items() if key != "mode"}, "mode"),
        ({**data, "mode": "half"}, "soort productie"),
        ({**data, "roles": {role: data["roles"][role] for role in ROLES if role != "vision"}}, "missen de rol vision"),
        ({**data, "roles": {**data["roles"], "critic": data["roles"]["writer"]}}, "Onbekende rol"),
        ({**data, "roles": {**data["roles"], "writer": {**data["roles"]["writer"], "provider": "anthropic"}}}, "alleen nepdiensten"),
        ({**data, "roles": {**data["roles"], "writer": {**data["roles"]["writer"], "temperature": 1}}}, "Onbekende sleutel bij de rol"),
        ({**data, "roles": {**data["roles"], "writer": {"model": "x"}}}, "mist 'provider'"),
        ({**data, "roles": {**data["roles"], "writer": {**data["roles"]["writer"], "image_size": "4K"}}}, "alleen bij de illustrator"),
        ({**data, "max_image_attempts": 0}, "max_image_attempts"),
        ({**data, "max_image_attempts": True}, "max_image_attempts"),
        ({**data, "step_caps_micros": {"onbekende_stap": 1}}, "step_caps_micros"),
        ({**data, "attempt_caps_micros": {"writer": -1}}, "attempt_caps_micros"),
        ({**data, "keep_image_on_slot_change": ["X1"]}, "promptvak"),
        ({**data, "temporary_retries": {"google": 2}}, "temporary_retries"),
        ({**data, "temporary_retries": {**data["temporary_retries"], "onbekend": 1}}, "temporary_retries"),
        ({**data, "temporary_retries": {**data["temporary_retries"], "openai": -1}}, "temporary_retries"),
        ({**data, "temporary_retries": [["google", 2]]}, "temporary_retries"),
        ({**data, "temporary_retries": ["google", "openai", "anthropic", "mock"]}, "temporary_retries"),
        # alleen OpenAI mag ontbreken (kwam er later bij); een andere dienst nooit, ook niet als geen rol haar gebruikt
        ({**data, "temporary_retries": {"openai": 2, "anthropic": 0, "mock": 2}}, "temporary_retries"),
        ({**data, "temporary_retries": {"google": 2, "openai": 2, "mock": 2}}, "temporary_retries"),
        ({**data, "retry_wait_seconds": [60.0, 1.0]}, "kortste"),
        ({**data, "retry_wait_seconds": [1.0, math.inf]}, "wachttijd"),
        ({**data, "book": {"page_target": 24}}, "book"),
        ({**data, "standards": {"intake_contract": {"version": "1.0.0"}}}, "version' en 'sha256"),
        ({**data, "masters": {"style_master": "VIS-S01"}}, "masters"),
        ({**data, "provisional_standards_accepted_by": "engine:runner"}, "Alleen een mens"),
        ({**data, "mock": {"faults": [], "seed": "x"}}, "mock"),
        ({**data, "engine_version": -1}, "engine_version"),
        ("geen object", "JSON-object"),
    ]
    for bad, match in refusals:
        with pytest.raises(ValidationError, match=match):
            JobConfig.from_dict(bad)
    live_data = live.to_dict()
    with pytest.raises(ValidationError, match="geen nepdienst"):
        JobConfig.from_dict({**live_data, "roles": {**live_data["roles"], "vision": data["roles"]["vision"]}})
    with pytest.raises(ValidationError, match="alleen bij een proefproductie"):
        JobConfig.from_dict({**live_data, "mock": {"faults": [{"kind": "temporary"}], "seed": "x", "simulated_cost_micros": 0}})
    with pytest.raises(ValidationError, match="geen nepdienst"):  # ook het reservemodel telt
        with_role(live, "writer", fallback_provider="mock", fallback_model="mock-writer-1")
    # De instellingen zijn een kopie: een latere wijziging van het origineel verandert ze niet.
    caps = {"scene_art": 10}
    config = mock_config(step_caps_micros=caps)
    caps["scene_art"] = 99
    assert config.step_caps_micros == {"scene_art": 10}
    with pytest.raises(dataclasses.FrozenInstanceError):
        config.mode = "live"  # type: ignore[misc]


def test_live_illustrator_may_use_openai() -> None:
    """OpenAI is een tweede keuze voor de beelden, en alleen daarvoor; per boek één dienst (ontwerp §17.1 en §17.6)."""
    model = "fictief-beeldmodel"
    live, mock = live_config(), mock_config()
    chosen = with_role(live, "illustrator", provider="openai", model=model)
    assert JobConfig.from_dict(json.loads(json.dumps(chosen.to_dict()))) == chosen
    assert (chosen.roles["illustrator"].provider, chosen.roles["illustrator"].aspect_ratio) == ("openai", "2:1")
    # Een andere dienst is een ander deel van de instellingen: gemaakte beelden zijn dan verouderd.
    assert config_part(chosen, "roles.illustrator") != config_part(live, "roles.illustrator")
    assert config_part(chosen, "roles.writer") == config_part(live, "roles.writer")
    # Zolang de eigenaar niet heeft gekozen, blijft de standaard Google.
    assert live.roles["illustrator"].provider == "google"

    # Tekst en beoordelen kunnen er niet mee, ook niet als reserve.
    for role in ("writer", "editor", "storyboard", "vision"):
        with pytest.raises(ValidationError, match=f"alleen beelden; rol '{role}'"):
            with_role(live, role, provider="openai", model=model)
        with pytest.raises(ValidationError, match=f"alleen beelden; rol '{role}'"):
            with_role(live, role, fallback_provider="openai", fallback_model=model)
    # Een proefproductie gebruikt alleen nepdiensten.
    with pytest.raises(ValidationError, match="alleen nepdiensten"):
        with_role(mock, "illustrator", provider="openai", model=model)

    # Nooit binnen een boek wisselen van dienst: een reservemodel van een andere dienst wordt geweigerd ...
    for provider, reserve in (("google", "openai"), ("openai", "google"), ("google", "anthropic")):
        with pytest.raises(ValidationError, match="van dezelfde dienst"):
            with_role(live, "illustrator", provider=provider, model=model, fallback_provider=reserve, fallback_model=model)
    # ... en een ander model van dezelfde dienst mag, zoals een oudere productie het kan hebben.
    for provider in ("google", "openai"):
        config = with_role(live, "illustrator", provider=provider, model=model, fallback_provider=provider,
                           fallback_model="fictief-reservemodel")
        assert JobConfig.from_dict(config.to_dict()) == config
    # Voor tekst verandert er niets: daar mag het reservemodel van een andere dienst zijn (O-6).
    assert with_role(live, "writer", fallback_provider="google", fallback_model="fictief-tekstmodel")

    # Wie OpenAI gebruikt, zegt ook hoe vaak een tijdelijke storing opnieuw mag.
    without = {name: count for name, count in live.temporary_retries.items() if name != "openai"}
    with pytest.raises(ValidationError, match="temporary_retries"):
        dataclasses.replace(chosen, temporary_retries=without)
    assert dataclasses.replace(chosen, temporary_retries={**without, "openai": 0}).temporary_retries["openai"] == 0


def old_config(mode: str) -> dict:
    """Instellingen zoals ze vóór ronde 5a in de database kwamen, letterlijk: 16:9, VIS-S01 en geen openai."""
    text = {"live": ("anthropic",) + ("claude-opus-5-5",) * 4, "mock": ("mock", *(f"mock-{r}-1" for r in (
        "writer", "editor", "storyboard", "vision")))}[mode]
    painter = {"live": ("google", "gemini-nano-banana-3"), "mock": ("mock", "mock-painter-1")}[mode]

    def role(provider: str, model: str, image_size: str = "", aspect_ratio: str = "") -> dict:
        return {"provider": provider, "model": model, "fallback_provider": "", "fallback_model": "", "max_tokens": 4096,
                "effort": "", "image_size": image_size, "aspect_ratio": aspect_ratio, "max_price_micros": None}

    return {
        "mode": mode,
        "roles": {**{name: role(text[0], model) for name, model in zip(("writer", "editor", "storyboard", "vision"), text[1:],
                                                                      strict=True)},
                  "illustrator": role(*painter, "4K", "16:9")},
        "step_caps_micros": {}, "attempt_caps_micros": {}, "keep_image_on_slot_change": ["P01"], "max_image_attempts": 3,
        "max_manuscript_versions": 3, "failed_output_attempts": 3, "max_comparative_rounds": 2,
        "temporary_retries": {"google": 2, "anthropic": 0, "mock": 2}, "retry_wait_seconds": [1.0, 60.0],
        "book": {"page_target": 24, "product_id": "boek_hc_21x21", "language": "nl"},
        "standards": {"intake_contract": {"version": "1.1.0", "sha256": "c" * 64}}, "engine_version": 4,
        "masters": {"style_master": "VIS-S01", "layout_master": "VIS-L01"}, "provisional_standards_accepted_by": "",
        "mock": {"faults": [], "seed": "dear-chapter", "simulated_cost_micros": 0},
    }


def test_old_job_configs_still_load() -> None:
    """Een productie van vóór ronde 5a laadt precies zoals ze is opgeslagen, met dezelfde vingerafdrukken.

    De hashes zijn gemeten op de code van vóór ronde 5a (6acd0ba). Verandert er een, dan zou elke stap van een oudere
    productie verouderd lijken en opnieuw (betaald) worden gemaakt.
    """
    measured = {
        "live": {"": "e318864683c6a59846d33db796a56a48fe64d4403f775fcb697c3c385c686922",
                 "roles": "9674ef8aedbf325fef0bfaa314c74bb986a6f4968979132d40f8c5b18547f76d",
                 "roles.illustrator": "b1bef32b9411e818a53adef6a7ef7a04208d17934cf4b1453e465d15babb39b0",
                 "masters": "be5517fd7e18d93e997e5114999c4068de6d4f7b86b9b16a75635620018e62b9"},
        "mock": {"": "07d27c51136c7b96180dd09a7ee33834a12d2e7b07613fd9d6956d6b02278360",
                 "roles": "6e37460bd6584c37ae7d300606ee33de827420a522b1003dc213564c646cd2ea",
                 "roles.illustrator": "28e9b29258d2b5fddf78e60bc42dbd96517bb39798b09d5767c38429935dffc1",
                 "masters": "be5517fd7e18d93e997e5114999c4068de6d4f7b86b9b16a75635620018e62b9"},
    }
    for mode, expected in measured.items():
        stored = old_config(mode)
        config = JobConfig.from_dict(json.loads(json.dumps(stored)))
        assert config.to_dict() == stored  # er komt niets bij en er valt niets weg, ook niet in temporary_retries
        assert sha256_json(config.to_dict()) == expected.pop("")
        assert {path: config_part(config, path).sha256 for path in expected} == expected
        assert config.roles["illustrator"].aspect_ratio == "16:9" and "openai" not in config.temporary_retries
        # Ook een nieuwe versie van die instellingen (een ander plafond) houdt de rest zoals het was.
        changed = dataclasses.replace(config, max_image_attempts=4)
        assert changed.to_dict() == {**stored, "max_image_attempts": 4}
    # Met een reservemodel van dezelfde dienst, zoals een oudere productie dat kan hebben.
    stored = old_config("live")
    stored["roles"]["illustrator"].update(fallback_provider="google", fallback_model="fictief-reservemodel")
    assert JobConfig.from_dict(stored).to_dict() == stored
    # Wisselt zo'n productie alsnog naar OpenAI, dan moet er staan hoe vaak een storing daar opnieuw mag.
    stored["roles"]["illustrator"].update(provider="openai", fallback_provider="", fallback_model="")
    with pytest.raises(ValidationError, match="temporary_retries"):
        JobConfig.from_dict(stored)
    stored["temporary_retries"]["openai"] = 1
    assert JobConfig.from_dict(stored).to_dict() == stored


def test_old_settings_in_the_database_still_work(backend: Backend) -> None:
    """Hetzelfde via de database: een stap van een oudere productie krijgt haar eigen instellingen terug."""
    config = JobConfig.from_dict(old_config("mock"))
    ctx = make_context(backend, step_key="personalization", config=config)
    with backend.db.read() as conn:
        row = conn.execute("SELECT config FROM production_job_configs WHERE id = ?", (ctx.job_config_id,)).fetchone()
    assert json.loads(row["config"]) == old_config("mock")
    assert JobConfig.from_dict(json.loads(row["config"])) == ctx.config == config


def test_fingerprint_independent_of_order() -> None:
    refs = [ref("artifact", "story_brief", "brief"), ref("standard", "intake_contract", "contract"), ref("engine", "engine", "4")]
    fingerprint = input_fingerprint(refs, step_key="story_concept", scope="", handler_version="1")
    assert input_fingerprint(list(reversed(refs)), step_key="story_concept", scope="", handler_version="1") == fingerprint
    assert input_fingerprint(tuple(refs[1:] + refs[:1]), step_key="story_concept", scope="", handler_version="1") == fingerprint
    # De formule van §6.2.
    expected = sha256_json(
        {"step": "story_concept", "scope": "", "handler": "1", "inputs": sorted([r.kind, r.ref, r.sha256] for r in refs)}
    )
    assert fingerprint == expected
    # Stap, scope, versie van de stap en elke invoer tellen wel.
    others = {
        input_fingerprint(refs, step_key="manuscript", scope="", handler_version="1"),
        input_fingerprint(refs, step_key="story_concept", scope="", handler_version="2"),
        input_fingerprint(refs[:2], step_key="story_concept", scope="", handler_version="1"),
        input_fingerprint([*refs, ref("artifact", "story_brief", "brief")], step_key="story_concept", scope="", handler_version="1"),
        input_fingerprint(refs, step_key="prompt_compile", scope="cover", handler_version="1"),
        input_fingerprint(refs, step_key="prompt_compile", scope="scene:3", handler_version="1"),
    }
    assert fingerprint not in others and len(others) == 6
    with pytest.raises(ValidationError, match="past niet bij scope"):
        input_fingerprint(refs, step_key="story_concept", scope="cover", handler_version="1")
    with pytest.raises(ValidationError, match="InputRef"):
        input_fingerprint([["artifact", "x", None, "a" * 64]], step_key="story_concept", scope="", handler_version="1")
    with pytest.raises(ValidationError, match="handler_version"):
        input_fingerprint(refs, step_key="story_concept", scope="", handler_version="")


def test_fingerprint_ignores_ids() -> None:
    first = [ref("artifact", "story_brief", "brief", 3), ref("scene_version", "scene:12", "tekst", 40)]
    renumbered = [ref("artifact", "story_brief", "brief", 9), ref("scene_version", "scene:12", "tekst", None)]
    key = {"step_key": "manuscript_lock", "scope": "", "handler_version": "1"}
    # Een nieuwe versie met dezelfde inhoud onder een ander id: dezelfde vingerafdruk.
    assert input_fingerprint(first, **key) == input_fingerprint(renumbered, **key)
    # Andere inhoud of een andere verwijzing: een andere.
    assert input_fingerprint(first, **key) != input_fingerprint([first[0], ref("scene_version", "scene:12", "anders", 40)], **key)
    assert input_fingerprint(first, **key) != input_fingerprint([first[0], ref("scene_version", "scene:13", "tekst", 40)], **key)
    # Het id staat wel in de herkomst (step_runs.inputs).
    assert first[0].as_list() == ["artifact", "story_brief", 3, sha256_text("brief")]


def test_config_part_never_budget_or_price_cap() -> None:
    live = live_config()
    part = config_part(live, "roles.writer")
    assert (part.kind, part.ref, part.id) == ("config", "roles.writer", None)
    expected_role = {name: value for name, value in live.to_dict()["roles"]["writer"].items() if name != "max_price_micros"}
    assert part.sha256 == sha256_json({"roles.writer": expected_role})

    # Plafonds, prijsgrens, goedkeurder en transport veranderen het deel niet.
    unchanged = [
        with_role(live, "writer", max_price_micros=250_000),
        live_config(step_caps_micros={"manuscript": 1_000}, attempt_caps_micros={"writer": 500}),
        live_config(provisional_standards_accepted_by="Tester"),
        live_config(temporary_retries={"google": 5, "anthropic": 1, "mock": 0}, retry_wait_seconds=(2.0, 30.0)),
    ]
    for config in unchanged:
        assert config_part(config, "roles.writer") == part
        assert config_part(config, "roles") == config_part(live, "roles")
    # Wat de inhoud wel verandert, verandert het deel.
    assert config_part(with_role(live, "writer", model="claude-ander-model"), "roles.writer") != part
    assert config_part(with_role(live, "writer", max_tokens=8000), "roles.writer") != part
    assert config_part(with_role(live, "editor", model="claude-ander-model"), "roles.writer") == part

    # Om zo'n deel vragen is een fout: het telt nooit mee (§6.2).
    for path in ("roles.writer.max_price_micros", "step_caps_micros", "step_caps_micros.manuscript",
                 "attempt_caps_micros", "provisional_standards_accepted_by", "temporary_retries",
                 "retry_wait_seconds", "mock.faults", "mock.simulated_cost_micros"):
        with pytest.raises(ValidationError, match="telt nooit mee"):
            config_part(live, path)
    # Het budget staat niet eens in de instellingen (production_job_configs.budget_micros).
    for path in ("budget_micros", "roles.critic", "book.pagina", "", "roles..writer"):
        with pytest.raises(ValidationError, match="deel van de instellingen"):
            config_part(live, path)
    with pytest.raises(ValidationError, match="minstens één deel"):
        config_part(live)

    # In een proefproductie telt de seed wel, de gescripte storingen en gesimuleerde kosten niet.
    mock = mock_config()
    seed = config_part(mock, "mock.seed")
    assert config_part(mock_config(mock={"faults": [], "seed": "ander zaadje", "simulated_cost_micros": 0}), "mock.seed") != seed
    faults = mock_config(mock={"faults": [{"role": "writer", "kind": "temporary"}], "seed": "dear-chapter", "simulated_cost_micros": 7})
    assert config_part(faults, "mock") == config_part(mock, "mock")
    assert config_part(faults, "mock.seed") == seed
    # Meer delen tegelijk: de volgorde van de paden telt niet.
    both = config_part(mock, "roles.vision", "max_image_attempts")
    assert both == config_part(mock, "max_image_attempts", "roles.vision")
    assert both.ref == "max_image_attempts,roles.vision"


def test_make_context_running_run(backend: Backend) -> None:
    ctx = make_context(backend, step_key="personalization")
    assert isinstance(ctx, StepContext)
    assert (ctx.step_key, ctx.scope, ctx.is_mock, ctx.config.mode) == ("personalization", "", True, "mock")
    assert ctx.actor.startswith(taxonomy.ENGINE_ACTOR_PREFIX)
    # Integratie ronde 4: zonder eigen standaarden krijgt de context de echte set van ST (eerst een lege nep-set);
    # de instellingen leggen precies die versies vast.
    assert isinstance(ctx.gateway, NoGateway) and isinstance(ctx.standards, StandardSet)
    assert ctx.standards.pins() == default_pins() and set(default_pins()) >= {"intake_contract", "pricing"}
    assert ctx.config == JobConfig.default("mock", standards=default_pins(), engine_version=engine.ENGINE_VERSION)
    with backend.db.read() as conn:
        run = conn.execute("SELECT * FROM step_runs WHERE id = ?", (ctx.run_id,)).fetchone()
        step = conn.execute("SELECT * FROM production_steps WHERE id = ?", (run["step_id"],)).fetchone()
        job = conn.execute("SELECT * FROM production_jobs WHERE id = ?", (ctx.job_id,)).fetchone()
        config = conn.execute("SELECT * FROM production_job_configs WHERE id = ?", (ctx.job_config_id,)).fetchone()
    assert (run["status"], step["status"], job["status"], job["mode"]) == ("running", "running", "running", "mock")
    assert (run["job_id"], run["project_id"], run["job_config_id"]) == (ctx.job_id, ctx.project_id, ctx.job_config_id)
    assert (step["step_key"], step["scope"]) == ("personalization", "")
    assert json.loads(config["config"]) == ctx.config.to_dict()
    assert backend.projects.get(ctx.project_id).title.startswith("Fictief")

    # De context legt vast binnen zijn uitvoering, met productie, uitvoering, nep/echt en de runner.
    saved = ctx.save_artifact("personalization_analysis", {"leeftijd": 6}, basis="simulated",
                              sources=[InputRef("artifact", "intake_normalized", 1, "a" * 64)])
    assert (saved.job_id, saved.step_run_id, saved.is_mock, saved.created_by) == (ctx.job_id, ctx.run_id, True, ctx.actor)
    assert saved.sources == (("artifact", "intake_normalized", 1, "a" * 64),)
    assert ctx.artifact("personalization_analysis") == saved
    assert ctx.artifact("story_brief") is None
    with pytest.raises(ValidationError, match="InputRef"):
        ctx.save_artifact("story_brief", {"x": 1}, basis="simulated", sources=[["artifact", "x", None, "a" * 64]])
    # Tijdens inputs() (zonder uitvoering) legt de context niets vast.
    reading = dataclasses.replace(ctx, run_id=None)
    with pytest.raises(ValidationError, match="inputs"):
        reading.save_artifact("story_brief", {"x": 1}, basis="simulated")
    # Zonder gateway weigert elke aanroep; er wordt nooit iets aangeroepen.
    with pytest.raises(RuntimeError, match="geen gateway"):
        ctx.gateway.text(object(), role="writer", purpose="test")

    # Een tweede stap in dezelfde productie; na het afronden legt de eerste niets meer vast.
    brief = sibling_context(ctx, step_key="story_brief")
    assert (brief.job_id, brief.project_id, brief.job_config_id) == (ctx.job_id, ctx.project_id, ctx.job_config_id)
    finish_run(ctx, outputs={"klaar": True})
    with pytest.raises(ValidationError, match="loopt niet meer"):
        ctx.save_artifact("personalization_analysis", {"leeftijd": 7}, basis="simulated")
    brief.save_artifact("story_brief", {"brief": "fictief"}, basis="simulated")
    again = sibling_context(ctx, step_key="personalization")  # dezelfde stap opnieuw: een nieuwe uitvoering
    assert again.run_id not in (ctx.run_id, brief.run_id)
    with pytest.raises(ValidationError, match="loopt al"):
        sibling_context(ctx, step_key="personalization")

    # Een echte productie: alleen echte diensten, en geen nepdocumenten.
    live = make_context(backend, step_key="story_concept", mode="live")
    assert (live.is_mock, live.config.mode, live.project_id != ctx.project_id) == (False, "live", True)
    assert live.save_artifact("story_concept", {"idee": "fictief"}, basis="model_judgement").is_mock is False
    with pytest.raises(ValidationError):
        live.save_artifact("story_concept", {"idee": "nep"}, basis="simulated")
    with pytest.raises(ValidationError, match="soort"):
        make_context(backend, step_key="story_concept", mode="live", config=mock_config())
    with pytest.raises(ValidationError, match="past niet bij scope"):
        make_context(backend, step_key="story_concept", scope="cover")


def test_make_context_with_scene_review_and_reference_scopes(backend: Backend) -> None:
    project = backend.projects.create("Mila en de verdwenen ster", "Fictief testproject")
    first = backend.scenes.create(project.id, "Fictieve scène 1")
    second = backend.scenes.create(project.id, "Fictieve scène 2")
    prompt = make_context(backend, step_key="prompt_compile", scope=scene_scope(second.id))
    assert prompt.project_id == project.id and prompt.target() == "spread:2"
    art = make_context(backend, step_key="scene_art", scope=scene_scope(second.id))
    assert (art.job_id, art.project_id) == (prompt.job_id, project.id)  # dezelfde lopende productie
    assert make_context(backend, step_key="scene_art", scope=scene_scope(first.id)).target() == "spread:1"
    cover = sibling_context(art, step_key="scene_art", scope="cover")
    assert cover.target() == "cover"
    reference = sibling_context(art, step_key="references", scope=ref_scope("CHILD-MAIN"))
    assert reference.target() == "ref:CHILD-MAIN"
    assert sibling_context(art, step_key="layout").target() == ""

    review = make_book_review(backend, project.id)
    feedback = make_context(backend, step_key="feedback", scope=review_scope(review))
    assert (feedback.project_id, feedback.job_id) == (project.id, prompt.job_id)
    assert feedback.save_artifact("feedback_analysis", {"items": []}, basis="simulated").scope == f"review:{review}"
    # De lopende productie van het project is een proefproductie: een echte context erin kan niet.
    with pytest.raises(ValidationError, match="soort 'mock'"):
        make_context(backend, step_key="scene_art", scope=scene_scope(first.id), mode="live")
    with pytest.raises(ValidationError, match="bestaat niet"):
        make_context(backend, step_key="feedback", scope="review:999999")


def test_find_image_for_call(backend: Backend) -> None:
    project = backend.projects.create("Mila en de verdwenen ster", "Fictief testproject")
    scene = backend.scenes.create(project.id, "Fictieve scène")
    ctx = make_context(backend, step_key="scene_art", scope=scene_scope(scene.id))
    assert ctx.find_image_for_call(7) is None
    first = backend.images.import_generated(project.id, png_bytes("red"), "a.png", scene_id=scene.id,
                                            generator="mock:mock-painter-1", generation_settings={"call_id": "7"})
    backend.images.import_generated(project.id, png_bytes("blue"), "b.png", scene_id=scene.id,
                                    generation_settings={"call_id": "70"})
    later = backend.images.import_generated(project.id, png_bytes("green"), "c.png", scene_id=scene.id,
                                            generation_settings={"call_id": "7"})
    assert ctx.find_image_for_call(7) == first  # bij meer dan één: het oudste
    backend.images.set_archived(first.id, True)
    assert ctx.find_image_for_call(7) == backend.images.get(later.id)  # gearchiveerd telt niet
    other = backend.projects.create("Buurproject (fictief)")
    backend.images.import_generated(other.id, png_bytes("yellow"), "d.png", generation_settings={"call_id": "8"})
    assert ctx.find_image_for_call(8) is None  # alleen beelden van dit project
    with pytest.raises(ValidationError):
        ctx.find_image_for_call(0)


# ----------------------------------------------------------------------------
# Scopes, invoer, rollen
# ----------------------------------------------------------------------------


def test_scope_helpers() -> None:
    assert [scope_kind(s) for s in ("", "cover", "scene:12", "ref:CHILD-MAIN", "review:3")] == ["", "cover", "scene", "ref", "review"]
    for bad in ("image:3", "scene:0", "scene:012", "scene:", "Cover", "ref:child", "ref:", "ref:" + "A" * 65,
                "review:-1", " cover", "scene:1 ", None, 3, "scene:" + "9" * 20):
        with pytest.raises(ValidationError, match="scope"):
            scope_kind(bad)
    assert (scene_scope(12), ref_scope("CHILD-MAIN"), review_scope(3)) == ("scene:12", "ref:CHILD-MAIN", "review:3")
    assert ref_scope("A" * 64) == "ref:" + "A" * 64
    for bad_id in (0, -1, True, "12", 2**63):
        with pytest.raises(ValidationError):
            scene_scope(bad_id)
        with pytest.raises(ValidationError):
            review_scope(bad_id)
    for bad_key in ("child", "1CHILD", "-X", "A" * 65, "CHILD MAIN", "", None):
        with pytest.raises(ValidationError, match="sleutel"):
            ref_scope(bad_key)


def test_input_ref_and_role_config_refuse_bad_values() -> None:
    assert InputRef("config", "roles.writer", None, "a" * 64).as_list() == ["config", "roles.writer", None, "a" * 64]
    for args in (("Artifact", "x", None, "a" * 64), ("artifact", 3, None, "a" * 64), ("artifact", "x", 0, "a" * 64),
                 ("artifact", "x", True, "a" * 64), ("artifact", "x", None, "A" * 64), ("artifact", "x", None, "a" * 63)):
        with pytest.raises(ValidationError):
            InputRef(*args)
    # V2-BEELD (ronde 5a): "openai" was hier het voorbeeld van een onbekende dienst; die bestaat nu, maar alleen voor de
    # illustrator (test_live_illustrator_may_use_openai). Een dienst die niet bestaat, wordt nog steeds geweigerd.
    for changes in ({"provider": "onbekend"}, {"provider": "OpenAI"}, {"provider": ""}, {"model": ""}, {"model": " x"},
                    {"fallback_provider": "anthropic"},
                    {"fallback_provider": "anthropic", "fallback_model": "claude-opus-5-5"}, {"max_tokens": 0},
                    {"image_size": "4k"}, {"aspect_ratio": "16x9"}, {"max_price_micros": -1}, {"effort": None}):
        with pytest.raises(ValidationError):
            dataclasses.replace(RoleConfig(provider="anthropic", model="claude-opus-5-5"), **changes)
    fallback = RoleConfig(provider="anthropic", model="claude-opus-5-5", fallback_provider="anthropic", fallback_model="claude-ander")
    assert fallback.fallback_model == "claude-ander"


#: Een half teken: een los surrogaat, zoals van een afgekapte emoji. Python kan het in tekst en in JSON zetten,
#: maar niet als UTF-8 schrijven: een hash of de database faalt er dan op.
HALF = "\ud83d"


def test_text_that_cannot_be_stored_is_refused_where_it_enters() -> None:
    """Regressie (controle-CTX, F6): een half teken in de verwijzing van een ``InputRef`` werd aangenomen, en
    ``input_fingerprint`` gaf daarna een rauwe ``UnicodeEncodeError``. Hetzelfde gold voor tekst in de
    instellingen (``config_part``) en de versie van een stap; in de uitkomst van een stap kwam het pas bij het
    vastleggen aan het licht. Nu weigert het object zelf, met een Nederlandse melding."""
    refs = [ref("artifact", "story_brief", "brief")]
    with pytest.raises(ValidationError, match="verwijzing van een invoer bevat een teken"):
        InputRef("artifact", "x" + HALF, None, "a" * 64)
    with pytest.raises(ValidationError, match="handler_version"):
        input_fingerprint(refs, step_key="story_brief", scope="", handler_version="1" + HALF)
    with pytest.raises(ValidationError, match="handler_version"):
        StepDefinition("story_brief", ("",), "1" + HALF, lambda ctx: [], lambda ctx: StepResult(status="succeeded"))
    # Een hele emoji of een accent is gewone tekst.
    fine = InputRef("artifact", "verhaal 🙂 é", None, "a" * 64)
    assert len(input_fingerprint([fine], step_key="story_brief", scope="", handler_version="1")) == 64

    # De instellingen: elke plek waar tekst staat (ook de inhoud van een gescripte storing).
    with pytest.raises(ValidationError, match="Het model van een rol bevat een teken"):
        with_role(mock_config(), "writer", model="mock-writer" + HALF)
    with pytest.raises(ValidationError, match="Het reservemodel bevat een teken"):
        with_role(live_config(), "writer", fallback_provider="anthropic", fallback_model="claude" + HALF)
    with pytest.raises(ValidationError, match="effort van een rol bevat een teken"):
        RoleConfig(provider="anthropic", model="claude-opus-5-5", effort=HALF)
    data = mock_config().to_dict()
    for bad, match in [
        ({**data, "book": {**data["book"], "language": "nl" + HALF}}, r"book\['language'\] bevat een teken"),
        ({**data, "standards": {"intake" + HALF: {"version": "1", "sha256": "c" * 64}}}, "sleutel van een standaard"),
        ({**data, "standards": {"intake": {"version": "1" + HALF, "sha256": "c" * 64}}}, "versie van de standaard"),
        ({**data, "masters": {**data["masters"], "style_master": "VIS" + HALF}}, "masters"),
        ({**data, "mock": {**data["mock"], "seed": "zaad" + HALF}}, "mock in de instellingen bevat een teken"),
        ({**data, "mock": {**data["mock"], "faults": [{"role": "writer" + HALF}]}}, "mock in de instellingen bevat"),
        # json zet een sleutel die geen tekst is stil om ({1: ...} wordt {"1": ...}); dat gebeurt niet meer.
        ({**data, "mock": {**data["mock"], "faults": [{"kind": "temporary", "at": {1: "x"}}]}}, "alleen tekst als sleutels"),
        ({**live_config().to_dict(), "provisional_standards_accepted_by": "Mens" + HALF}, "provisional_standards_accepted_by"),
    ]:
        with pytest.raises(ValidationError, match=match):
            JobConfig.from_dict(bad)
    with pytest.raises(ValidationError, match="sleutel van een standaard"):
        JobConfig.default("mock", standards={"intake" + HALF: {"version": "1", "sha256": "c" * 64}}, engine_version=4)

    # De uitkomst van een stap: uitvoer, toelichting en melding.
    for values, match in [
        ({"outputs": {"tekst": "zon" + HALF}}, "uitvoer van een stap bevat een teken"),
        ({"outputs": {"lijst": [{"diep": HALF}]}}, "uitvoer van een stap bevat een teken"),
        ({"outputs": {"x": {1: "y"}}}, "alleen tekst als sleutels"),
        ({"outputs": {"x": [{"y": {2: "z"}}]}}, "alleen tekst als sleutels"),
        ({"detail": {"cause": "stop_human", "toelichting": HALF}}, "toelichting van een stap bevat een teken"),
        ({"message": "Klaar" + HALF}, "melding van een stap bevat een teken"),
    ]:
        with pytest.raises(ValidationError, match=match):
            StepResult(status="succeeded", **values)
    assert StepResult(status="succeeded", outputs={"x": {"y": ["🙂"]}}, message="Klaar 🙂").outputs == {"x": {"y": ["🙂"]}}


def test_accepted_by_engine_name_ignores_case() -> None:
    """Regressie (controle-CTX, F4): alleen een mens aanvaardt voorlopige standaarden; zoals ``LIKE 'engine:%'``
    in de database tellen hoofdletters daarbij niet. 'ENGINE:x' werd eerder als mens aangenomen."""
    live = live_config().to_dict()
    for name in ("engine:runner", "Engine:runner", "ENGINE:runner"):
        with pytest.raises(ValidationError, match="Alleen een mens"):
            JobConfig.from_dict({**live, "provisional_standards_accepted_by": name})
    for name in ("Engineer Fictief", "Mens (engine:x)", "engine"):
        assert JobConfig.from_dict({**live, "provisional_standards_accepted_by": name}).provisional_standards_accepted_by == name


def test_ids_are_checked_with_a_clear_message() -> None:
    """Een nummer dat geen id kan zijn, geeft een melding in gewoon Nederlands (eerder: 'Ongeldig het id ...')."""
    with pytest.raises(ValidationError, match=r"^Het id van een scène is ongeldig: '3'\. Verwacht een heel getal van 1 of hoger\.$"):
        scene_scope("3")
    with pytest.raises(ValidationError, match="Zo'n groot getal kan de database niet bewaren"):
        review_scope(2**63)
    assert review_scope(2**63 - 1) == f"review:{2**63 - 1}"


# ----------------------------------------------------------------------------
# Fouten van de gateway, uitkomst en definitie van een stap
# ----------------------------------------------------------------------------


def test_gateway_errors_name_a_blocked_reason() -> None:
    expected = {
        GatewayError: ("internal_error", ""),
        BudgetExceeded: ("budget_exceeded", ""),
        PaidCallsDisabled: ("paid_calls_disabled", ""),
        CredentialsMissing: ("credentials_missing", ""),
        PriceUnknown: ("needs_human_decision", "price_unknown"),
        ProvisionalStandards: ("needs_human_decision", "provisional_standards"),
        ProviderUnavailable: ("provider_unavailable", ""),
        ProviderRejected: ("provider_rejected", ""),
        ProviderNeedsHuman: ("provider_needs_human", ""),
    }
    for cls, (reason, cause) in expected.items():
        assert issubclass(cls, GatewayError) and issubclass(cls, KinderboekError)
        assert (cls.block_reason, cls.cause) == (reason, cause)
        assert reason in taxonomy.JOB_STATUS_REASONS["blocked"]
        assert cause == "" or cause in taxonomy.NEEDS_HUMAN_CAUSES
    error = BudgetExceeded("Het budget is op.", call_id=12, detail={"limit": "job"})
    assert (str(error), error.message, error.call_id, error.detail) == ("Het budget is op.", "Het budget is op.", 12, {"limit": "job"})
    assert GatewayError("x").call_id is None and GatewayError("x").detail == {}


def test_step_result_rules() -> None:
    done = StepResult(status="succeeded", outputs={"selected_image_id": None}, stale=[["prompt_compile", "scene:4"]],
                      new_steps=[("scene_art", "cover")], job_transition="awaiting_human_review")
    assert done.stale == (("prompt_compile", "scene:4"),) and done.new_steps == (("scene_art", "cover"),)
    assert StepResult(status="waiting_input", reason="brief_open_decision").reason == "brief_open_decision"
    assert StepResult(status="blocked", reason="needs_human_decision", detail={"cause": "theme_doubt"}).detail == {"cause": "theme_doubt"}
    outputs = {"n": 1}
    result = StepResult(status="succeeded", outputs=outputs)
    outputs["n"] = 2
    assert result.outputs == {"n": 1}  # een kopie
    refusals = [
        ({"status": "failed"}, "Onbekende uitkomst"),
        ({"status": "succeeded", "reason": "internal_error"}, "geen reden"),
        ({"status": "waiting_input", "reason": "internal_error"}, "reden"),
        ({"status": "blocked", "reason": "clarification_needed"}, "reden"),
        ({"status": "blocked", "reason": "needs_human_decision"}, "cause"),
        ({"status": "blocked", "reason": "needs_human_decision", "detail": {"cause": "price_unknown"}}, "cause"),
        ({"status": "blocked", "reason": "internal_error", "job_transition": "completed"}, "geslaagde stap"),
        ({"status": "succeeded", "job_transition": "approved"}, "productie niet naar"),
        ({"status": "succeeded", "outputs": {"x": math.nan}}, "JSON"),
        ({"status": "succeeded", "outputs": {1: "x"}}, "sleutels"),
        ({"status": "succeeded", "outputs": ["x"]}, "JSON-object"),
        ({"status": "succeeded", "stale": [("scene_art", "image:3")]}, "scope"),
        ({"status": "succeeded", "skipped": [("onbekend", "")]}, "Onbekende stap"),
        ({"status": "succeeded", "new_steps": "scene_art"}, "paren"),
        ({"status": "succeeded", "new_steps": [("scene_art",)]}, "paar"),
        ({"status": "succeeded", "message": None}, "melding"),
    ]
    for values, match in refusals:
        with pytest.raises(ValidationError, match=match):
            StepResult(**values)


def test_step_definition_rules() -> None:
    def inputs(ctx: StepContext) -> list[InputRef]:
        return []

    def run(ctx: StepContext) -> StepResult:
        return StepResult(status="succeeded")

    definition = StepDefinition("prompt_compile", ("scene", "cover"), "1", inputs, run)
    assert definition.scope_kinds == ("scene", "cover")
    for values, match in [
        (("onbekend", ("",), "1", inputs, run), "Onbekende stap"),
        (("prompt_compile", ("",), "1", inputs, run), "scopes"),
        (("prompt_compile", ["scene"], "1", inputs, run), "scopes"),
        (("prompt_compile", (), "1", inputs, run), "scopes"),
        (("prompt_compile", ("scene", "scene"), "1", inputs, run), "scopes"),
        (("feedback", ("review",), "", inputs, run), "handler_version"),
        (("feedback", ("review",), "1", None, run), "functies"),
    ]:
        with pytest.raises(ValidationError, match=match):
            StepDefinition(*values)


def test_step_context_checks_its_own_fields(backend: Backend) -> None:
    ctx = make_context(backend, step_key="manuscript")
    with pytest.raises(ValidationError, match="is_mock"):
        dataclasses.replace(ctx, is_mock=False)
    with pytest.raises(ValidationError, match="is_mock"):
        dataclasses.replace(ctx, is_mock=1)
    with pytest.raises(ValidationError, match="past niet bij scope"):
        dataclasses.replace(ctx, scope="cover")
    with pytest.raises(ValidationError, match="JobConfig"):
        dataclasses.replace(ctx, config=ctx.config.to_dict())
    with pytest.raises(ValidationError, match="uitvoering"):
        dataclasses.replace(ctx, run_id=0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        ctx.run_id = None  # type: ignore[misc]
    # Een stap kan via zijn context niet in een ander project schrijven: het project ligt vast in de context.
    other = make_context(backend, step_key="manuscript")
    crossed = dataclasses.replace(ctx, project_id=other.project_id)
    with pytest.raises(ValidationError, match="ander project"):
        crossed.save_artifact("manuscript", {"x": 1}, basis="simulated")
    assert schema_rows.RUNNER == ctx.actor


def test_context_imports_only_types_from_core_at_runtime() -> None:
    """``engine/context.py`` gebruikt uit core tijdens het draaien alleen taxonomy, canonical en errors (§4.6)."""
    assert context.taxonomy is taxonomy
    for name in ("Backend", "ArtifactRecord", "ImageRecord", "StandardSet", "GatewayResult"):
        assert name not in vars(context)
