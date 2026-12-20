"""Tests voor de pijplijn (``orchestrator/pipeline.py``, CTX, ontwerp §4.10, §5.1 en §6.2).

De pijplijn is het contract voor elk stappakket: namen, volgorde, scopes, handlers en afhankelijkheden
moeten precies die van het ontwerp zijn. Daarom leest deze test ook de tabellen van het ontwerp zelf
(§5.1, §6.2 en de handlers van §4.9): komt er een stap bij of valt er een weg zonder dat het ontwerp
mee verandert (of andersom), dan faalt hij.

De functies lezen van een stap alleen ``step_key``, ``scope``, ``status`` en ``outputs`` (koppeling 4 van
§9.4); de test gebruikt daarom een eigen dataclass met precies die velden, geen ``StepRecord`` van C1.
"""

from __future__ import annotations

import ast
import re
import sqlite3
import sys
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import schema_rows
from step_helpers import make_book_review

from kinderboek.core import Backend, Project, taxonomy
from kinderboek.core.errors import ValidationError
from kinderboek.engine import context
from kinderboek.engine.context import StepDefinition, StepResult
from kinderboek.orchestrator import pipeline
from kinderboek.orchestrator.pipeline import (
    PIPELINE,
    PipelineNode,
    dependencies,
    dependencies_met,
    dependents,
    initial_steps,
    resolve,
)

DESIGN = Path(__file__).resolve().parents[1] / "docs" / "ONTWERP-PRODUCTIE-ENGINE.md"


@dataclass(frozen=True)
class Step:
    """Wat de pijplijn van een stap leest (§9.4): niet meer."""

    step_key: str
    scope: str
    status: str = "pending"
    outputs: dict[str, Any] = field(default_factory=dict)


# ----------------------------------------------------------------------------
# Het ontwerp lezen
# ----------------------------------------------------------------------------


def design_section(heading: str) -> list[str]:
    """De regels van een sectie van het ontwerp, tot de volgende kop (een ``#`` in een codeblok is geen kop)."""
    lines = DESIGN.read_text(encoding="utf-8").splitlines()
    start = next(number for number, line in enumerate(lines) if line.startswith(heading + " "))
    in_code = False
    for number in range(start + 1, len(lines)):
        if lines[number].startswith("```"):
            in_code = not in_code
        elif not in_code and re.match(r"#+ ", lines[number]):
            return lines[start:number]
    return lines[start:]


def first_table(lines: list[str]) -> list[list[str]]:
    """De rijen (zonder kop en scheidingsregel) van de eerste tabel in ``lines``, als lijsten van cellen."""
    rows: list[list[str]] = []
    for line in lines:
        if line.startswith("|"):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
        elif rows:
            break
    return [row for row in rows[1:] if not set("".join(row)) <= set("-: ")]


def scope_kinds_of(cell: str) -> tuple[str, ...]:
    """De soorten scope uit een cel van §5.1: '' , `cover`, `scene:<id>`, `ref:<KEY>`, `review:<id>`."""
    kinds = []
    for match in re.finditer(r"''|`(cover)`|`(scene|ref|review):<[^>]+>`", cell):
        kinds.append("" if match.group(0) == "''" else match.group(1) or match.group(2))
    return tuple(kinds)


def design_pipeline() -> list[tuple[str, tuple[str, ...], str, str]]:
    """De stappen van §5.1 in volgorde: (step_key, soorten scope, module van de handler, cel "Na")."""
    steps = []
    for cells in first_table(design_section("### 5.1")):
        key = re.fullmatch(r"`([a-z_]+)`", cells[1])
        if key is None:  # de intake zelf (api.submit_questionnaire) is geen stap van de keten
            continue
        module = re.search(r"`engine/([a-z_]+)\.py`", cells[3])
        assert module is not None, cells
        steps.append((key.group(1), scope_kinds_of(cells[2]), module.group(1), cells[4]))
    return steps


def design_handlers() -> dict[str, tuple[tuple[str, ...], tuple[str, tuple[str, ...]]]]:
    """De handlers van §4.9: CONSTANTE -> (modules van de kop, (step_key, soorten scope))."""
    found: dict[str, tuple[tuple[str, ...], tuple[str, tuple[str, ...]]]] = {}
    modules: tuple[str, ...] = ()
    for line in design_section("### 4.9"):
        if line.startswith("# engine/"):
            modules = tuple(re.findall(r"engine/([a-z_]+)\.py", line))
        match = re.match(r"([A-Z_]+_STEP): StepDefinition\s+# (\('[a-z_]+', \([^)]*\)\))", line)
        if match:
            found[match.group(1)] = (modules, ast.literal_eval(match.group(2)))
    return found


def design_dependencies() -> dict[tuple[str, str], tuple[frozenset[str], frozenset[str], frozenset[str]]]:
    """De tabel van §6.2: (step_key, soort scope) -> (inhoud, vernauwd tot dezelfde of de lege scope, volgorde)."""
    order = [key for key, _kinds, _module, _after in design_pipeline()]
    kinds_of = {key: kinds for key, kinds, _module, _after in design_pipeline()}

    def steps_in(cell: str) -> list[tuple[str, str]]:
        steps: list[tuple[str, str]] = []
        for part in cell.split(","):
            tokens = re.findall(r"`([^`]+)`", part)
            if "…" in part:
                first, last = tokens
                keys = order[order.index(first) : order.index(last) + 1]
                steps += [(key, kind) for key in keys for kind in kinds_of[key]]
                continue
            for token in tokens:
                key, _, scope = token.partition(" ")
                if scope in ("", "X"):
                    steps += [(key, kind) for kind in kinds_of[key]]
                else:
                    steps.append((key, context.scope_kind(scope.replace("N", "1").replace("''", "").replace("K", "KEY"))))
        return steps

    table = {}
    for left, right in first_table(design_section("### 6.2")):
        content_part, _, order_part = right.partition("**volgorde**")
        tokens = re.findall(r"`([^`]+)`", content_part)
        content = {token.split()[0] for token in tokens if token.split()[0] in taxonomy.STEP_KEYS}
        narrowed = {token.split()[0] for token in tokens if token.split()[0] in taxonomy.STEP_KEYS and " " in token}
        ordering = {token.split()[0] for token in re.findall(r"`([^`]+)`", order_part) if token.split()[0] in taxonomy.STEP_KEYS}
        for key, kind in steps_in(left):
            deps = set(content)
            if "de vorige" in content_part:
                deps.add(order[order.index(key) - 1])
            table[(key, kind)] = (frozenset(deps), frozenset(narrowed), frozenset(ordering))
    return table


# ----------------------------------------------------------------------------
# Een volledige productie als voorbeeld (drie scènes in boekvolgorde 12, 7, 30)
# ----------------------------------------------------------------------------

SCENES = ("scene:12", "scene:7", "scene:30")
REFS = ("ref:CHILD-MAIN", "ref:MOCK-VIS-S01")
BOOK_STEPS = ("intake_validate", "personalization", "story_brief", "story_bible", "story_concept", "manuscript",
              "manuscript_lock", "storyboard")


def full_job(status: str = "pending", **statuses: str) -> list[Step]:
    """Alle stappen van een productie, in boekvolgorde; ``statuses``: 'key|scope' -> status."""
    pairs = [(key, "") for key in BOOK_STEPS] + [("references", "")] + [("references", r) for r in REFS]
    pairs += [("prompt_compile", s) for s in SCENES] + [("prompt_compile", "cover")]
    pairs += [("scene_art", s) for s in SCENES] + [("scene_art", "cover")]
    pairs += [("comparative_qa", ""), ("layout", ""), ("book_assemble", ""), ("await_review", ""),
              ("feedback", "review:5"), ("release", "")]
    return [Step(key, scope, statuses.get(f"{key}|{scope}", status)) for key, scope in pairs]


def pairs(records: list[Any]) -> list[tuple[str, str]]:
    return [(record.step_key, record.scope) for record in records]


def with_status(steps: list[Step], key: str, scope: str, status: str, **outputs: Any) -> list[Step]:
    return [Step(s.step_key, s.scope, status, dict(outputs)) if (s.step_key, s.scope) == (key, scope) else s for s in steps]


# ----------------------------------------------------------------------------
# Acceptatietests (ontwerp §9, CTX)
# ----------------------------------------------------------------------------


def test_keys_match_taxonomy() -> None:
    nodes = [(node.step_key, node.scope_kind) for node in PIPELINE]
    keys = list(dict.fromkeys(node.step_key for node in PIPELINE))
    # Elke stap van de taxonomie staat in de pijplijn, en niets anders.
    assert set(keys) == set(taxonomy.STEP_KEYS) and len(keys) == len(taxonomy.STEP_KEYS) == 17
    assert len(set(nodes)) == len(nodes) == 20
    # Precies de stappen, scopes en volgorde van §5.1 (de tabel van het ontwerp zelf).
    design = design_pipeline()
    assert nodes == [(key, kind) for key, kinds, _module, _after in design for kind in kinds]
    # Per stap dezelfde soorten scope als de context en de CHECK op production_steps (0006).
    for key in taxonomy.STEP_KEYS:
        assert {kind for k, kind in nodes if k == key} == set(context._STEP_SCOPE_KINDS.get(key, ("",)))
    # De handler van elke knoop: de module van §5.1 en een constante van §4.9 voor deze stap en scope.
    modules = {key: module for key, _kinds, module, _after in design}
    handlers = design_handlers()
    for node in PIPELINE:
        module, _, constant = node.handler.partition(":")
        assert module == f"kinderboek.engine.{modules[node.step_key]}", node
        header_modules, (step_key, kinds) = handlers[constant]
        assert modules[node.step_key] in header_modules and step_key == node.step_key and node.scope_kind in kinds, node
        assert node.label.strip() and node.label == node.label.strip()
    assert {node.handler.partition(":")[2] for node in PIPELINE} == set(handlers)  # geen handler zonder knoop
    assert len({node.label for node in PIPELINE}) == len(PIPELINE)
    assert isinstance(PIPELINE, tuple) and all(isinstance(node, PipelineNode) for node in PIPELINE)


def test_dependency_table() -> None:
    # 1. De regels van de knopen zijn die van §6.2 (en van de kolom "Na" van §5.1 waar die één stap noemt).
    table = design_dependencies()
    nodes = {(node.step_key, node.scope_kind): node for node in PIPELINE}
    assert set(table) == set(nodes) - {("intake_validate", "")}  # de eerste stap hangt nergens van af
    assert nodes[("intake_validate", "")].after == ()
    for pair, (content, narrowed, ordering) in table.items():
        assert set(nodes[pair].after) == content, pair
        assert ordering == ({"scene_art"} if pair == ("prompt_compile", "scene") else set()), pair
    assert table[("references", "ref")][1] == {"references"} and table[("scene_art", "scene")][1] == {"prompt_compile"}
    for key, _kinds, _module, after in design_pipeline():
        if re.fullmatch(r"[a-z_]+", after):
            assert all(nodes[pair].after == (after,) for pair in nodes if pair[0] == key), key

    # 2. Wat dat betekent voor een volledige productie.
    job = full_job()
    refs = [("references", ""), *(("references", r) for r in REFS)]
    expected = {
        ("intake_validate", ""): [],
        ("personalization", ""): [("intake_validate", "")],
        ("storyboard", ""): [("manuscript_lock", "")],
        ("references", ""): [("storyboard", "")],
        ("references", REFS[1]): [("references", "")],  # alleen het plan, niet de andere referenties
        ("prompt_compile", "scene:12"): [("storyboard", ""), *refs],  # de eerste scène: geen vorige
        ("prompt_compile", "scene:7"): [("storyboard", ""), *refs, ("scene_art", "scene:12")],
        ("prompt_compile", "scene:30"): [("storyboard", ""), *refs, ("scene_art", "scene:7")],
        ("prompt_compile", "cover"): [("storyboard", ""), *refs],
        ("scene_art", "scene:7"): [("prompt_compile", "scene:7")],  # alleen dezelfde scope
        ("scene_art", "cover"): [("prompt_compile", "cover")],
        ("comparative_qa", ""): [("scene_art", s) for s in (*SCENES, "cover")],
        ("layout", ""): [("comparative_qa", "")],
        ("book_assemble", ""): [("layout", "")],
        ("await_review", ""): [("book_assemble", "")],
        ("feedback", "review:5"): [("await_review", "")],
        ("release", ""): [("await_review", "")],
    }
    for step, wanted in expected.items():
        assert pairs(dependencies(step, job)) == wanted, step
    # Wat er (nog) niet is, telt niet: zonder referenties wacht een prompt alleen op het storyboard.
    assert pairs(dependencies(("prompt_compile", "cover"), [Step("storyboard", "")])) == [("storyboard", "")]
    assert dependencies(("layout", ""), []) == []

    # 3. Uitvoerbaar: elke afhankelijkheid gelukt of overgeslagen; verouderd of mislukt is niet klaar.
    assert [pair for pair in pairs(job) if dependencies_met(pair, job)] == [("intake_validate", "")]
    done = full_job("succeeded")
    assert dependencies_met(("prompt_compile", "cover"), with_status(done, "references", REFS[0], "skipped"))
    for status in ("stale", "failed", "blocked", "waiting_input", "running", "pending"):
        assert not dependencies_met(("prompt_compile", "cover"), with_status(done, "references", REFS[0], status))
    assert not dependencies_met(("comparative_qa", ""), with_status(done, "scene_art", "cover", "stale"))

    # 4. De volgorde met het gekozen beeld (§6.2): pas na een gekozen beeld van de vorige scène.
    ready = with_status(done, "scene_art", "scene:12", "succeeded", selected_image_id=41)
    assert dependencies_met(("prompt_compile", "scene:7"), ready)
    correction = with_status(done, "scene_art", "scene:12", "succeeded", selected_image_id=None, correction_requested=True)
    assert not dependencies_met(("prompt_compile", "scene:7"), correction)  # nog geen gekozen beeld
    assert not dependencies_met(("prompt_compile", "scene:7"), with_status(done, "scene_art", "scene:12", "succeeded"))
    assert not dependencies_met(("prompt_compile", "scene:7"), with_status(ready, "scene_art", "scene:12", "stale", selected_image_id=41))
    assert dependencies_met(("prompt_compile", "scene:12"), done)  # de eerste scène wacht op geen beeld
    assert dependencies_met(("prompt_compile", "cover"), done)  # de kaft volgt de scènes niet
    # Een overgeslagen scène telt niet: scène 30 volgt dan op scène 12.
    skipped = with_status(with_status(ready, "scene_art", "scene:7", "skipped"), "prompt_compile", "scene:7", "skipped")
    assert pairs(dependencies(("prompt_compile", "scene:30"), skipped))[-1] == ("scene_art", "scene:12")
    assert dependencies_met(("prompt_compile", "scene:30"), skipped)
    # De boekvolgorde is die van de lijst: in een andere volgorde is een andere scène de vorige.
    reordered = sorted(job, key=lambda step: step.scope != "scene:30")
    assert pairs(dependencies(("prompt_compile", "scene:12"), reordered))[-1] == ("scene_art", "scene:30")

    # 5. Verouderen: alles wat (transitief) afhangt, in de volgorde van de lijst; de volgorderegel telt niet mee.
    after_storyboard = pairs(job)[pairs(job).index(("storyboard", "")) + 1 :]
    assert pairs(dependents(("storyboard", ""), job)) == after_storyboard
    assert pairs(dependents(("intake_validate", ""), job)) == pairs(job)[1:]
    tail = [("comparative_qa", ""), ("layout", ""), ("book_assemble", ""), ("await_review", ""), ("feedback", "review:5"), ("release", "")]
    assert pairs(dependents(("scene_art", "scene:12"), job)) == tail  # niet prompt_compile scene:7 (O-16)
    assert pairs(dependents(("prompt_compile", "scene:7"), job)) == [("scene_art", "scene:7"), *tail]
    reference = pairs(dependents(("references", REFS[0]), job))
    assert reference == [*(("prompt_compile", s) for s in (*SCENES, "cover")), *(("scene_art", s) for s in (*SCENES, "cover")), *tail]
    assert pairs(dependents(("await_review", ""), job)) == [("feedback", "review:5"), ("release", "")]
    assert dependents(("release", ""), job) == [] and dependents(("feedback", "review:5"), job) == []

    # 6. Een stap of scope die de pijplijn niet kent: een fout, geen lege lijst.
    for wrong in (("onbekend", ""), ("scene_art", ""), ("layout", "cover"), ("feedback", ""), ("scene_art", "image:3"), "layout"):
        for function in (dependencies, dependencies_met, dependents):
            with pytest.raises(ValidationError):
                function(wrong, job)


def test_resolve_missing_module_none(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # Een module die nog niet bestaat (een pakket van een latere ronde): None, de runner blokkeert dan.
    missing = PipelineNode("layout", "", ("comparative_qa",), "kinderboek.engine.bestaat_nog_niet:LAYOUT_STEP", "Opmaak")
    assert resolve(missing) is None
    # Elke knoop van de pijplijn: None zolang zijn module er niet is, anders een passende StepDefinition.
    for node in PIPELINE:
        definition = resolve(node)
        assert definition is None or (definition.step_key == node.step_key and node.scope_kind in definition.scope_kinds)

    # Een module die er wel is (hier een nep in sys.modules) en een passende constante: die definitie.
    def inputs(ctx: Any) -> list:
        return []

    def run(ctx: Any) -> StepResult:
        return StepResult(status="succeeded")

    module = types.ModuleType("kinderboek.engine.nep_stappen")
    module.LAYOUT_STEP = StepDefinition("layout", ("",), "1", inputs, run)
    module.ART_STEP = StepDefinition("scene_art", ("scene",), "1", inputs, run)
    module.NOT_A_STEP = "geen definitie"
    monkeypatch.setitem(sys.modules, module.__name__, module)
    node = PipelineNode("layout", "", ("comparative_qa",), f"{module.__name__}:LAYOUT_STEP", "Opmaak")
    assert resolve(node) is module.LAYOUT_STEP
    # Een constante die (nog) ontbreekt: ook None.
    assert resolve(PipelineNode("layout", "", (), f"{module.__name__}:LATER_STEP", "Opmaak")) is None
    # Maar een verkeerde definitie is een fout in de code, nooit "nog niet gebouwd".
    with pytest.raises(ValidationError, match="geen StepDefinition"):
        resolve(PipelineNode("layout", "", (), f"{module.__name__}:NOT_A_STEP", "Opmaak"))
    with pytest.raises(ValidationError, match="handelt"):
        resolve(PipelineNode("layout", "", (), f"{module.__name__}:ART_STEP", "Opmaak"))
    with pytest.raises(ValidationError, match="handelt"):
        resolve(PipelineNode("scene_art", "cover", (), f"{module.__name__}:ART_STEP", "Kaft"))
    # Een module die bestaat maar zelf een ontbrekende module importeert: die fout komt door.
    package = tmp_path / "nep_ctx_pakket"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "stap.py").write_text("import bestaat_echt_niet_ctx  # noqa: F401\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(ModuleNotFoundError, match="bestaat_echt_niet_ctx"):
        resolve(PipelineNode("layout", "", (), "nep_ctx_pakket.stap:LAYOUT_STEP", "Opmaak"))
    with pytest.raises(ValidationError, match="PipelineNode"):
        resolve(("layout", ""))  # type: ignore[arg-type]


# ----------------------------------------------------------------------------
# Verdere regels
# ----------------------------------------------------------------------------


def test_initial_steps() -> None:
    steps = initial_steps()
    assert steps == [
        ("intake_validate", ""), ("personalization", ""), ("story_brief", ""), ("story_bible", ""),
        ("story_concept", ""), ("manuscript", ""), ("manuscript_lock", ""), ("storyboard", ""), ("references", ""),
        ("comparative_qa", ""), ("layout", ""), ("book_assemble", ""), ("await_review", ""),
    ]
    # De stappen per scène, kaft en referentie maken storyboard en references zelf; feedback en vrijgave
    # komen pas bij een beoordeling.
    assert ("release", "") not in steps and all(scope == "" for _key, scope in steps)
    assert initial_steps() is not steps  # een nieuwe lijst; de aanroeper mag hem veranderen


def test_node_scopes_match_the_database(backend: Backend, project: Project) -> None:
    """Elke knoop kan als rij in ``production_steps`` (CHECK per stap in 0006); een verkeerde scope niet."""
    scene = backend.scenes.create(project.id, "Fictieve scène")
    review = make_book_review(backend, project.id)
    example = {"": "", "scene": f"scene:{scene.id}", "cover": "cover", "ref": "ref:CHILD-MAIN", "review": f"review:{review}"}
    with backend.db.write() as conn:
        submission = schema_rows.submission(conn, project.id)
        job = schema_rows.job(conn, project.id, submission)
        for node in PIPELINE:
            schema_rows.step(conn, job, node.step_key, scope=example[node.scope_kind])
    for node in PIPELINE:
        for kind, scope in example.items():
            if kind in {n.scope_kind for n in PIPELINE if n.step_key == node.step_key}:
                continue
            with pytest.raises(ValidationError, match="kent de stap"):
                dependencies((node.step_key, scope), [])
            with pytest.raises(sqlite3.IntegrityError, match="CHECK|scope"):
                with backend.db.write() as conn:
                    schema_rows.step(conn, job, node.step_key, scope=scope)


def test_pipeline_reads_only_the_four_fields_and_writes_nothing() -> None:
    """De functies werken met elk object dat ``step_key``, ``scope``, ``status`` en ``outputs`` heeft."""
    job = full_job("succeeded")
    before = list(job)
    for node in PIPELINE:
        scope = {"": "", "scene": "scene:7", "cover": "cover", "ref": REFS[0], "review": "review:5"}[node.scope_kind]
        dependencies((node.step_key, scope), job)
        dependents((node.step_key, scope), job)
        dependencies_met((node.step_key, scope), job)
    assert job == before
    assert pipeline.__doc__ and "§6.2" in pipeline.__doc__
