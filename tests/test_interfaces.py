"""De signaturen van het ontwerp (§4) tegen de code (pakket CTX).

Het ontwerp zegt in §0: "Signaturen in §4 zijn bindend (namen, volgorde, soorten parameters, standaardwaarden)."
Deze test leest de codeblokken van §4 uit `docs/ONTWERP-PRODUCTIE-ENGINE.md` en vergelijkt elke signatuur met de
code: functies en methoden (ook `classmethod`, `property`, `cached_property`, `contextmanager`), dataclasses (velden,
volgorde, standaardwaarden, `frozen`), basisklassen, klasse-attributen, constanten en wat een module van een andere
overneemt. Typen (annotaties) vergelijkt hij niet: het ontwerp noemt ze niet bindend en Python dwingt ze niet af.

`TABLE` is de tabel van §4: per module de namen in de volgorde van het ontwerp. `test_table_follows_design` faalt
zodra het ontwerp een naam krijgt of verliest zonder dat de tabel meegaat. Wat alleen in de lopende tekst van §4
staat (`PROSE`, `LEADING`, `DERIVED`, `TAILS`), staat er letterlijk; de test controleert dat de tekst in het ontwerp
staat.

Een pakket dat nog niet gebouwd is (geen van zijn nieuwe namen bestaat), wordt overgeslagen en gemeld met een
waarschuwing `NotBuiltYet` in de samenvatting van pytest. Bestaat er iets van een pakket, dan moet alles van dat
pakket er zijn en kloppen; een afwijking faalt.
"""

from __future__ import annotations

import ast
import builtins
import dataclasses
import functools
import importlib
import importlib.util
import inspect
import re
import sys
import textwrap
import types
import warnings
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "docs" / "ONTWERP-PRODUCTIE-ENGINE.md"

POSITIONAL_ONLY = inspect.Parameter.POSITIONAL_ONLY
POSITIONAL_OR_KEYWORD = inspect.Parameter.POSITIONAL_OR_KEYWORD
VAR_POSITIONAL = inspect.Parameter.VAR_POSITIONAL
KEYWORD_ONLY = inspect.Parameter.KEYWORD_ONLY
VAR_KEYWORD = inspect.Parameter.VAR_KEYWORD

# De ronde van elk pakket (§9.2); alleen voor de meldingen. L1 ging aan S0 vooraf.
ROUNDS = {
    "L1": "vóór 3", "S0": "3",
    "C1": "4", "C2": "4", "CTX": "4", "SV1": "4", "ST": "4", "L2": "4",
    "V2-STD": "5a", "V2-KERN": "5a", "V2-BEELD": "5a", "V2-OPM": "5a",
    "EF": "5", "E-IN": "5", "E-STORY1": "5", "E-VQA": "5", "E-VIS1": "5", "O1": "5",
    "E-BRIEF": "6", "E-STORY2": "6", "E-REF": "6", "E-ART": "6", "E-BOOK": "6", "E-FB": "6",
    "SV2": "7", "PROEF": "7", "LAB": "7", "T14": "7", "KERN2": "7",
}

# Gebouwd en gemerged vóór of met deze test: hun signaturen worden altijd vergeleken, ook als alles ontbreekt.
# Na de integratie van ronde 4 ook C1, C2, SV1, ST en L2: verdwijnt zo'n pakket, dan faalt de test in plaats van
# het als "nog niet gebouwd" te melden.
ALWAYS = frozenset({"L1", "S0", "CTX", "C1", "C2", "SV1", "ST", "L2"})

# Namen die er al waren voordat hun pakket begon (A14: export_final blijft zo heten). Ze worden altijd vergeleken,
# maar tellen niet mee om te zien of het pakket er is.
EXISTING = frozenset({"export_final"})

# Modules buiten het pakket kinderboek (de hulp voor stap-tests staat in tests/).
TOP_LEVEL_MODULES = frozenset({"step_helpers"})


@dataclass(frozen=True)
class Entry:
    """Een regel van de tabel: pakket, module(s) en de namen van §4 in de volgorde van het ontwerp.

    Modules: "core.db" = kinderboek.core.db; "a|b" = de naam staat in een van beide (het ontwerp noemt twee
    bestanden); "a+b" = in allebei (een herhaling in `engine/__init__.py`).
    Namen: "X" = een naam van de module; "X*" = een bestaande klasse die de leden van het ontwerp krijgt;
    "K.m" = methode m van de bestaande klasse K (het ontwerp schrijft hem los, met self).
    """

    package: str
    modules: str
    names: str


TABLE = (
    # §4.1
    Entry("S0", "core.canonical", "canonical_json sha256_text sha256_bytes sha256_json"),
    # §4.2
    Entry("C1", "core.production", "JobRecord JobConfigVersion ProjectBudget StepRecord StepRunRecord JobSummary "
          "RecoveryReport ModelSwitch ProductionService"),
    Entry("C1", "core.db", "Fence Database*"),
    Entry("O1", "core.decisions", "DecisionService"),
    Entry("EF", "core.ledger", "CallStart CallFinish CallRecord CostSummary ModelSwitch LedgerRefused LedgerService"),
    Entry("CTX", "core.artifacts", "ArtifactRecord ArtifactService"),
    Entry("E-FB", "core.improvements", "ImprovementCandidate ImprovementService"),
    Entry("C1", "core.backend", "Backend*"),
    # §4.3
    Entry("C2", "core.intake", "IntakeSubmission IntakeReceipt IntakeService"),
    Entry("C2", "core.references", "BrandMaster ProjectReference ReferenceService"),
    Entry("C2", "core.qa", "QAFinding QAResult QALabel RecordedQA QAService"),
    Entry("C2", "core.reviews", "insert_review insert_issue set_issue_status_in"),
    # §4.4
    Entry("L2", "core.models", "FeedbackItem BookReview"),
    Entry("L2", "core.books", "BookService.record_review record_review_in BookService.list_reviews "
          "BookService.latest_review BookService.valid_approval"),
    Entry("L2", "engine.book+engine", "export_output export_final check_exact_text"),
    Entry("L2", "engine.pdf", "page_texts"),
    # §4.5
    Entry("SV1", "services.types", "ImageInput Message TextRequest ImageRequest VisionCheck VisionRequest Usage "
          "ProviderResponse CallContext GatewayResult ProviderError INPUT_START INPUT_END encode_input decode_input "
          "request_summary request_hash"),
    Entry("SV1", "services.base", "TextProvider ImageProvider VisionProvider"),
    Entry("SV1", "services.mock|services.types", "Responder"),
    Entry("SV1", "services.mock", "MockTextProvider MockImageProvider MockVisionProvider"),
    Entry("SV1", "services.painter", "PaintSpec IMAGE_SIZES paint"),
    Entry("SV1", "services.faults", "Fault FAULT_KINDS FaultScript"),
    Entry("SV1", "services.faults|services.testing", "SimulatedCrash"),
    Entry("SV1", "services.pricing", "Price PriceTable estimate_text_micros estimate_image_micros "
          "estimate_vision_micros actual_micros"),
    Entry("SV1", "services.settings", "PAID_CALLS_ENV KEY_ENVS EnvironmentCheck read_environment check_environment "
          "api_key"),
    Entry("SV1", "services.testing", "no_network NetworkBlocked ScriptedGateway"),
    Entry("SV2", "services.claude", "ClaudeTextProvider ClaudeVisionProvider"),
    Entry("SV2", "services.google_image", "GoogleImageProvider"),
    Entry("SV2", "services.openai_image", "OpenAIImageProvider"),
    Entry("SV2", "services.classify", "classify_anthropic_error classify_google_error classify_openai_error "
          "anthropic_outcome google_outcome openai_outcome"),
    # §4.6
    Entry("CTX", "engine.context", "ROLES RoleConfig JobConfig InputRef config_part input_fingerprint scope_kind "
          "scene_scope ref_scope review_scope Gateway GatewayError BudgetExceeded PaidCallsDisabled "
          "CredentialsMissing PriceUnknown ProvisionalStandards ProviderUnavailable ProviderRejected "
          "ProviderNeedsHuman StepContext StepResult StepDefinition"),
    # §4.7
    Entry("ST", "engine.standards", "Standard StandardSet available load load_set default_pins check_intake_shape"),
    Entry("ST", "profiles", "PROFILE_NAMES VARIANTS Profile load_profile all_profiles"),
    # §4.8
    Entry("EF", "engine.gateway|engine.providers", "LedgerGateway idempotency_key ProviderSet MOCK_RESPONDERS "
          "resolve_responder build_provider_set make_gateway"),
    # §4.9
    Entry("E-IN", "engine.intake", "VALIDATE_STEP IntakeFinding IntakeOutcome Judge validate choose_route "
          "mock_judgement"),
    Entry("E-IN", "engine.personalization", "PERSONALIZATION_STEP build_figures analyse"),
    Entry("E-BRIEF", "engine.storybrief|engine.storybible", "BRIEF_STEP build_brief BIBLE_STEP "
          "personalization_fields character_entities"),
    Entry("E-STORY1", "engine.manuscript|engine.editorial", "LOCK_STEP fixed_form_problems spread_sha256 build_lock "
          "waived_findings plate_problems verify_lock count_words code_checks passes review_shape_problems "
          "changed_outside_scope revision_scope fit_problems tidy_quotes phrase_problems reading_problems "
          "assemble_review"),
    Entry("E-STORY2", "engine.story", "CONCEPT_STEP MANUSCRIPT_STEP cards_request card_problems choose_card_request "
          "writer_request facts_request fresh_request theme_request followup_request mock_concept mock_choice "
          "mock_write mock_review"),
    Entry("E-VIS1", "engine.storyboard|engine.promptcompiler", "STORYBOARD_STEP brief_checks book_checks used_zones "
          "invalidation_scope corrections_for mock_storyboard PROMPT_STEP ReferenceUse CompiledPrompt PromptCompileError "
          "never_in_prompt free_text_problems compile_scene_prompt compile_cover_prompt compile_reference_prompt "
          "image_note mock_image_note compile_for_scene save_prompt"),
    Entry("E-REF", "engine.references", "PLAN_STEP REF_STEP plan_references portrait_order resolve_masters PlateUse "
          "resolve_plate PaintedImage paint_image"),
    Entry("E-ART", "engine.illustration|engine.autorevise", "ART_STEP COMPARE_STEP regression choose can_keep"),
    Entry("E-VQA", "engine.visualqa", "ImageCheckInput printed_region deterministic_checks paper_problems vision_checks "
          "skipped_questions findings_from_readings judge_image corrections_from detail_tiles perceptual_hash "
          "near_duplicates mock_judge"),
    Entry("E-BOOK", "engine.bookflow|engine.bookreview", "LAYOUT_STEP ASSEMBLE_STEP AWAIT_STEP RELEASE_STEP "
          "build_layout back_pages_request back_page_problems places_request mock_back_pages mock_places book_is_mock "
          "integral_check review_package notices_for notices_for_project"),
    Entry("E-FB", "engine.feedback", "FEEDBACK_STEP analyse_feedback revision_plan mock_classify"),
    # §4.10
    Entry("CTX", "orchestrator.pipeline", "PipelineNode PIPELINE resolve initial_steps dependencies dependents"),
    Entry("O1", "orchestrator.runner", "GatewayFactory RunReport Runner main"),
    Entry("O1", "orchestrator.api", "SubmissionResult StepView JobStatus ReviewResult JobOutputs "
          "submit_questionnaire run_job start_background_run job_status latest_job submit_review job_outputs "
          "decide cancel_job resume_job LiveReadiness live_readiness"),
    # §4.12 (Standaard V2)
    Entry("V2-STD", "engine.standards", "choice_label image_words"),
    Entry("V2-STD", "profiles", "CONTRACT_VERSIONS"),
    Entry("V2-KERN", "core.rooms", "room_plate_key RoomPlate RoomPlateService"),
    Entry("V2-KERN", "core.references", "FAMILY_PORTRAIT_KEY set_reference_status_in"),
    Entry("V2-KERN", "core.backend", "Backend*"),
    Entry("V2-BEELD", "services.painter", "paint_on_base"),
    Entry("V2-BEELD", "engine.rooms", "RoomZone RoomView ViewWish ViewChoice ViewPlan room_views choose_views "
          "view_problems"),
    Entry("V2-BEELD", "engine.plates", "plate_size base_image paper_plate proof_plate build_mask PasteReport "
          "paste_back count_changed_outside"),
    Entry("V2-OPM", "core.taxonomy", "BOOK_FORMATS EMPHASIS_KINDS V2_TEMPLATE V2_PAPER_COLOR V2_TEXT_COLOR "
          "V2_FONT_FAMILY V2_FONT_SIZES V2_LINE_SPACING V2_PARAGRAPH_GAP_MM V2_TEXT_ZONE V2_QUIET_ZONE_RIGHT "
          "V2_FOLD_ZONE V2_EDGE_MARGIN_MM V2_PLATE_RATIO V2_SCENE_COUNT V2_PAGE_COUNT V2_SEARCH_COUNT "
          "V2_BOOK_LAYOUT"),
    Entry("V2-OPM", "engine.layout+engine", "StoryMeasure v2_layout first_sentence measure_story"),
)

# Signaturen die alleen in de lopende tekst van §4 staan, volledig; de tekst na "def "/tot ": ..." staat letterlijk
# in het ontwerp.
PROSE = (
    ("C1", "core.errors", "class ConflictError(KinderboekError): ..."),
    ("C1", "core.projects", "def apply_job_status(conn, project_id: int, job_status: str, *, actor: str) "
                            "-> str | None: ..."),
    ("CTX", "step_helpers", 'def make_context(backend, *, step_key: str, scope: str = "", mode: str = "mock", '
                            "config: JobConfig | None = None, gateway: Gateway | None = None, standards: Any = None) "
                            "-> StepContext: ..."),
    ("T14", "demo_production", "def main(argv: Sequence[str] | None = None) -> int: ..."),
    ("PROEF", "orchestrator.trials", "def main(argv: Sequence[str] | None = None) -> int: ..."),
)

# L1 (§4.4): de tekst noemt alleen de eerste parameters. Die moeten zo heten en in deze volgorde staan; wat de code
# daarna heeft, moet een standaardwaarde hebben, zodat de aanroep van het ontwerp werkt. "(...)" = alleen bestaan.
LEADING = (
    ("L1", "engine.layout", "master_layout(scene_ids) -> dict"),
    ("L1", "engine.layout", "spread_frames(spec) -> tuple[Box, Box]"),
    ("L1", "engine.layout", "text_zone_frame(spec, zone) -> tuple[int, Box]"),
    ("L1", "engine.layout", "place_image(image: ImageRecord, frame: Box, page: Box) -> PlacedImage | None"),
    ("L1", "engine.layout", "artwork_region(placed, box)"),
    ("L1", "engine.layout", "propose_font_size(book) -> FontSizeAdvice"),
    ("L1", "engine.layout", "story_fits(interior)"),
    ("L1", "engine.typeset", "print_text(text) -> str"),
    ("L1", "engine.printspec", "pixels_for(length_mm, dpi) -> int"),
    ("L1", "engine.printspec", "load_spec(backend) -> PrintSpec"),
    ("L1", "engine.imaging", "measure_text_zones(...)"),
    ("L1", "core.taxonomy", "MASTER_TEMPLATE"),
    ("L1", "core.taxonomy", "MASTER_TEXT_ZONE"),
    ("L1", "core.taxonomy", "MASTER_QUIET_ZONE_RIGHT"),
    ("L1", "core.taxonomy", "MASTER_BOOK_LAYOUT"),
    ("L1", "core.taxonomy", "MASTER_SCENE_LAYOUT"),
)

# §4.2 "Bouwstenen op een open verbinding": <methode>_in(conn, ...) heeft de signatuur van de methode uit het ontwerp,
# met conn in plaats van self.
DERIVED = (
    ("C1", "core.production", "add_config_version_in", "ProductionService.add_config_version"),
    ("C1", "core.production", "set_project_budget_in", "ProductionService.set_project_budget"),
    ("C1", "core.production", "set_status_in", "ProductionService.set_status"),
    ("C1", "core.production", "ensure_steps_in", "ProductionService.ensure_steps"),
    ("C1", "core.production", "reset_step_in", "ProductionService.reset_step"),
    ("C1", "core.production", "mark_stale_in", "ProductionService.mark_stale"),
    ("CTX", "core.artifacts", "save_in", "ArtifactService.save"),
    ("C2", "core.qa", "add_label_in", "QAService.add_label"),
)

# Bestaande klassen en methoden die achteraan iets krijgen (de tekst staat als commentaar in een codeblok van §4).
TAILS = (
    ("C2", "core.reviews", "ReviewService.add_issue", 'detected_by: str = "human", check_id: str = ""',
     'ReviewService.add_issue(..., detected_by: str = "human", check_id: str = "")'),
    ("L2", "core.models", "Issue", 'check_id: str = ""', 'Issue krijgt achteraan: check_id: str = ""'),
)


class NotBuiltYet(UserWarning):
    """Een pakket van §4 bestaat nog niet; zijn signaturen zijn overgeslagen."""


MISSING = object()


# --- het ontwerp lezen -----------------------------------------------------------------------------------------


@functools.cache
def section_four() -> tuple[int, list[str]]:
    """De regels van §4 en het regelnummer van de eerste."""
    lines = DESIGN.read_text(encoding="utf-8").split("\n")
    start = next(i for i, line in enumerate(lines) if re.match(r"^## 4\. ", line))
    end = next(i for i in range(start + 1, len(lines)) if re.match(r"^## \d+\. ", lines[i]))
    return start + 1, lines[start:end]


def code_blocks() -> list[tuple[int, list[str]]]:
    """De Python-blokken van §4: (regelnummer van de eerste coderegel, regels)."""
    first_line, lines = section_four()
    blocks, current, start = [], None, 0
    for offset, line in enumerate(lines):
        if line.startswith("```"):
            if current is None:
                current, start = [], first_line + offset + 1
            else:
                blocks.append((start, current))
                current = None
        elif current is not None:
            current.append(line)
    return blocks


def scan(line: str) -> tuple[str, str, int]:
    """Een regel in code en commentaar, plus het netto aantal haakjes dat de code opent."""
    quote, escaped, depth = None, False, 0
    for index, char in enumerate(line):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == "#":
            return line[:index], line[index:], depth
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
    return line, "", depth


def as_python(lines: list[str]) -> str:
    """Het ontwerp schrijft een def zonder dubbele punt en zonder lichaam; dit maakt er geldige Python van.

    Het aantal regels blijft gelijk, zodat een regelnummer van ast naar het ontwerp terug te rekenen is.
    """
    result = list(lines)
    index = 0
    while index < len(result):
        code, _comment, depth = scan(result[index])
        if re.match(r"^\s*(async\s+)?def\s", code):
            indent = len(code) - len(code.lstrip())
            while depth > 0:
                index += 1
                _more, _comment, change = scan(result[index])
                depth += change
            code, comment, _depth = scan(result[index])
            code = code.rstrip()
            if not code.endswith(":"):
                code += ":"
            if not has_body(result, index + 1, indent):
                code += " ..."
            result[index] = code + (f"  {comment}" if comment else "")
        index += 1
    return "\n".join(result)


def has_body(lines: list[str], start: int, indent: int) -> bool:
    """Volgt er een lichaam: de eerste regel met code springt verder in dan de def."""
    for line in lines[start:]:
        code = scan(line)[0]
        if code.strip():
            return len(code) - len(code.lstrip()) > indent
    return False


@functools.cache
def design_nodes() -> tuple[tuple[str, ast.stmt, int], ...]:
    """Elke naam die een codeblok van §4 op het hoogste niveau definieert: (naam, ast-knoop, regel in het ontwerp)."""
    found = []
    for start, lines in code_blocks():
        try:
            tree = ast.parse(as_python(lines))
        except SyntaxError as error:
            raise AssertionError(f"Het codeblok van het ontwerp op regel {start + (error.lineno or 1) - 1} is ook "
                                 f"met aangevulde dubbele punten geen Python: {error.msg}") from error
        for node in tree.body:
            line = start + node.lineno - 1
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                found.append((node.name, node, line))
            elif isinstance(node, ast.Assign):
                found.extend((target.id, node, line) for target in node.targets if isinstance(target, ast.Name))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                found.append((node.target.id, node, line))
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    single = ast.ImportFrom(module=node.module, names=[alias], level=node.level)
                    found.append((alias.asname or alias.name, single, line))
    return tuple(found)


def design_class(name: str) -> ast.ClassDef:
    matches = [node for found, node, _line in design_nodes() if found == name and isinstance(node, ast.ClassDef)]
    assert len(matches) == 1, f"Het ontwerp heeft {len(matches)} klassen {name} in §4."
    return matches[0]


def normalized(text: str) -> str:
    return " ".join(text.split())


def in_design(quote: str) -> bool:
    return normalized(quote) in normalized("\n".join(section_four()[1]))


# --- de tabel ----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Element:
    """Een naam van §4 met zijn plaats in de code."""

    package: str
    modules: tuple[str, ...]
    every: bool
    name: str
    node: ast.stmt
    line: int
    source: str = ""  # waar het ontwerp het zegt, als het geen regel van een codeblok is

    @property
    def owner(self) -> str:
        """De naam in de module: de klasse bij "K.m" en "X*"."""
        return self.name.rstrip("*").split(".")[0]

    @property
    def member(self) -> str | None:
        return self.name.split(".")[1] if "." in self.name else None

    @property
    def extends(self) -> bool:
        return self.name.endswith("*")

    @property
    def label(self) -> str:
        where = "+".join(self.modules) if self.every else "|".join(self.modules)
        return f"{self.package}: {where}.{self.name.rstrip('*')} ({self.source or f'ontwerp regel {self.line}'})"


def module_names(spec: str) -> tuple[tuple[str, ...], bool]:
    parts = re.split(r"[|+]", spec)
    return tuple(part if part in TOP_LEVEL_MODULES else f"kinderboek.{part}" for part in parts), "+" in spec


def plain(name: str) -> str:
    return name.rstrip("*").split(".")[-1]


def table_rows() -> list[tuple[Entry, str]]:
    return [(entry, name) for entry in TABLE for name in entry.names.split()]


def table_problems() -> list[str]:
    design = [name for name, _node, _line in design_nodes()]
    table = [plain(name) for _entry, name in table_rows()]
    problems = []
    if design != table:
        index = next((i for i, (a, b) in enumerate(zip(design, table)) if a != b), min(len(design), len(table)))
        problems.append(f"De tabel volgt §4 niet vanaf naam {index + 1}: ontwerp {design[index:index + 4]}, "
                        f"tabel {table[index:index + 4]} ({len(design)} namen in het ontwerp, {len(table)} in de tabel).")
        return problems
    for (entry, name), (_found, node, line) in zip(table_rows(), design_nodes()):
        if name.endswith("*") and not isinstance(node, ast.ClassDef):
            problems.append(f"{name} (regel {line}) is in het ontwerp geen klasse.")
        is_method = isinstance(node, ast.FunctionDef) and node.args.args and node.args.args[0].arg == "self"
        if "." in name and not is_method:
            problems.append(f"{name} (regel {line}) is in het ontwerp geen methode met self.")
        if "." not in name and is_method:
            problems.append(f"{name} (regel {line}) is in het ontwerp een methode (self): schrijf Klasse.{name}.")
        if entry.package not in ROUNDS:
            problems.append(f"Pakket {entry.package} staat niet in ROUNDS.")
    return problems


@functools.cache
def elements() -> tuple[Element, ...]:
    problems = table_problems()
    assert not problems, "\n".join(problems)
    return tuple(Element(entry.package, *module_names(entry.modules), name, node, line)
                 for (entry, name), (_found, node, line) in zip(table_rows(), design_nodes()))


# --- de code lezen -----------------------------------------------------------------------------------------------


def load(module: str) -> types.ModuleType | None:
    """De module, of None als hij (of het pakket erboven) nog niet bestaat. Een kapotte module faalt gewoon."""
    if module in sys.modules:
        return sys.modules[module]
    try:
        spec = importlib.util.find_spec(module)
    except ModuleNotFoundError as error:
        if error.name and (module == error.name or module.startswith(error.name + ".")):
            return None
        raise
    return None if spec is None else importlib.import_module(module)


def locate(modules: tuple[str, ...], every: bool, name: str) -> tuple[list[tuple[types.ModuleType, object]], list[str]]:
    """Waar de naam staat, en wat er ontbreekt (bij "a|b" is één genoeg, bij "a+b" moet hij in elke module)."""
    found, missing = [], []
    for module_name in modules:
        module = load(module_name)
        if module is None:
            missing.append(f"module {module_name} bestaat niet")
        elif not hasattr(module, name):
            missing.append(f"{module_name} heeft geen {name}")
        else:
            found.append((module, getattr(module, name)))
            if not every:
                break
    return found, (missing if every or not found else [])


def resolve(dotted: str, namespace: Mapping[str, object]) -> object:
    first, *rest = dotted.split(".")
    if first in namespace:
        value = namespace[first]
    elif hasattr(builtins, first):
        value = getattr(builtins, first)
    else:
        value = importlib.import_module(first)
    for part in rest:
        value = getattr(value, part)
    return value


def same(expected: object, actual: object) -> bool:
    """Gelijk en van dezelfde soort (True is geen 1, () is geen [])."""
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, dict):
        return expected.keys() == actual.keys() and all(same(value, actual[key]) for key, value in expected.items())
    if isinstance(expected, (list, tuple)):
        return len(expected) == len(actual) and all(same(a, b) for a, b in zip(expected, actual))
    return expected == actual


def similar(expected: object, actual: object) -> bool:
    """Voor constanten: een Mapping telt als dict en een tuple of lijst als reeks (de vorm, niet de container)."""
    def shape(value: object) -> object:
        if isinstance(value, Mapping):
            return {key: shape(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return tuple(shape(item) for item in value)
        if isinstance(value, (set, frozenset)):
            return frozenset(shape(item) for item in value)
        return value
    return same(shape(expected), shape(actual))


def expectation(expr: ast.expr, namespace: Mapping[str, object]) -> Callable[[object], bool]:
    """Wat het ontwerp als waarde verwacht: een letterlijke waarde, een naam (hetzelfde object) of een lambda."""
    try:
        literal = ast.literal_eval(expr)
    except (ValueError, TypeError, SyntaxError, RecursionError):
        pass
    else:
        return lambda actual: same(literal, actual)
    if isinstance(expr, ast.Lambda) and not (expr.args.args or expr.args.posonlyargs or expr.args.kwonlyargs
                                             or expr.args.vararg or expr.args.kwarg):
        inner = expectation(expr.body, namespace)
        return lambda actual: callable(actual) and inner(actual())
    if isinstance(expr, (ast.Name, ast.Attribute)):
        target = resolve(ast.unparse(expr), namespace)
        return lambda actual: actual is target
    if (isinstance(expr, ast.Call) and ast.unparse(expr.func) in ("field", "dataclasses.field") and not expr.args):
        keywords = {keyword.arg: keyword.value for keyword in expr.keywords}
        if set(keywords) == {"default_factory"}:
            factory = keywords["default_factory"]
            if isinstance(factory, ast.Lambda):
                return expectation(factory.body, namespace)
            made = resolve(ast.unparse(factory), namespace)
            return lambda actual: same(made(), actual)
        if set(keywords) == {"default"}:
            return expectation(keywords["default"], namespace)
    raise AssertionError(f"Deze test kan de waarde {ast.unparse(expr)} uit het ontwerp niet lezen; breid "
                         f"expectation() uit.")


@dataclass(frozen=True)
class Param:
    name: str
    kind: inspect._ParameterKind
    default: object = MISSING


def design_params(arguments: ast.arguments) -> list[Param]:
    positional = [*arguments.posonlyargs, *arguments.args]
    defaults = [MISSING] * (len(positional) - len(arguments.defaults)) + list(arguments.defaults)
    params = [Param(arg.arg, POSITIONAL_ONLY if index < len(arguments.posonlyargs) else POSITIONAL_OR_KEYWORD, default)
              for index, (arg, default) in enumerate(zip(positional, defaults))]
    if arguments.vararg:
        params.append(Param(arguments.vararg.arg, VAR_POSITIONAL))
    params.extend(Param(arg.arg, KEYWORD_ONLY, MISSING if default is None else default)
                  for arg, default in zip(arguments.kwonlyargs, arguments.kw_defaults))
    if arguments.kwarg:
        params.append(Param(arguments.kwarg.arg, VAR_KEYWORD))
    return params


def code_params(func: Callable) -> list[Param]:
    return [Param(p.name, p.kind, MISSING if p.default is p.empty else p.default)
            for p in inspect.signature(func).parameters.values()]


def render(params: list[Param], show: Callable[[object], str]) -> str:
    parts, starred = [], False
    for index, param in enumerate(params):
        if param.kind is KEYWORD_ONLY and not starred:
            parts.append("*")
            starred = True
        if param.kind is VAR_POSITIONAL:
            parts.append(f"*{param.name}")
            starred = True
            continue
        if param.kind is VAR_KEYWORD:
            parts.append(f"**{param.name}")
            continue
        parts.append(param.name if param.default is MISSING else f"{param.name}={show(param.default)}")
        if param.kind is POSITIONAL_ONLY and (index + 1 == len(params) or params[index + 1].kind is not POSITIONAL_ONLY):
            parts.append("/")
    return "(" + ", ".join(parts) + ")"


def show_design(value: object) -> str:
    return ast.unparse(value)


def show_code(value: object) -> str:
    text = repr(value)
    return text if len(text) <= 40 else text[:37] + "..."


def compare_params(design: list[Param], code: list[Param], namespace: Mapping[str, object]) -> list[str]:
    if [p.name for p in design] != [p.name for p in code]:
        return [f"parameters: ontwerp {render(design, show_design)}, code {render(code, show_code)}"]
    problems = []
    for wanted, actual in zip(design, code):
        if wanted.kind is not actual.kind:
            problems.append(f"parameter {wanted.name} is in de code {actual.kind.description}, in het ontwerp "
                            f"{wanted.kind.description}")
        if wanted.default is MISSING and actual.default is not MISSING:
            problems.append(f"parameter {wanted.name} heeft in de code de standaardwaarde {show_code(actual.default)}, "
                            f"in het ontwerp geen")
        elif wanted.default is not MISSING and actual.default is MISSING:
            problems.append(f"parameter {wanted.name} mist de standaardwaarde {ast.unparse(wanted.default)}")
        elif wanted.default is not MISSING and not expectation(wanted.default, namespace)(actual.default):
            problems.append(f"parameter {wanted.name}: standaardwaarde {show_code(actual.default)} in de code, "
                            f"{ast.unparse(wanted.default)} in het ontwerp")
    return problems


def decorators(node: ast.FunctionDef | ast.ClassDef) -> set[str]:
    names = set()
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        names.add(ast.unparse(target).rsplit(".", 1)[-1])
    return names


def callable_for(node: ast.FunctionDef, value: object) -> tuple[Callable | None, str]:
    """De functie waarvan de signatuur telt, of de reden dat het niet de soort van het ontwerp is."""
    kinds = decorators(node)
    if "classmethod" in kinds:
        return (value.__func__, "") if isinstance(value, classmethod) else (None, "is geen classmethod")
    if "staticmethod" in kinds:
        return (value.__func__, "") if isinstance(value, staticmethod) else (None, "is geen staticmethod")
    if "property" in kinds:
        return (value.fget, "") if isinstance(value, property) else (None, "is geen property")
    if "cached_property" in kinds:
        return ((value.func, "") if isinstance(value, functools.cached_property)
                else (None, "is geen functools.cached_property"))
    if "contextmanager" in kinds:
        wrapped = getattr(value, "__wrapped__", None)
        if inspect.isfunction(value) and wrapped is not None and inspect.isgeneratorfunction(wrapped):
            return value, ""
        return None, "is geen contextmanager"
    if isinstance(value, (classmethod, staticmethod, property, functools.cached_property)):
        return None, f"is een {type(value).__name__}, in het ontwerp een gewone functie"
    if isinstance(value, type):
        return None, "is een klasse, in het ontwerp een functie"
    if not callable(value):
        return None, f"is niet aanroepbaar ({type(value).__name__})"
    return value, ""


def compare_function(node: ast.FunctionDef, value: object, namespace: Mapping[str, object]) -> list[str]:
    func, problem = callable_for(node, value)
    if func is None:
        return [problem]
    return compare_params(design_params(node.args), code_params(func), namespace)


def static_member(cls: type, name: str) -> object:
    try:
        return inspect.getattr_static(cls, name)
    except AttributeError:
        return MISSING


def declares(cls: type, name: str) -> bool:
    """Heeft de klasse dit attribuut: als klasse-attribuut, als annotatie, of gezet in een methode (self.naam = ...)."""
    for klass in cls.__mro__:
        if klass is object:
            continue
        if name in vars(klass) or name in inspect.get_annotations(klass):
            return True
    for klass in cls.__mro__:
        if klass is object or klass.__module__ == "builtins":
            continue
        try:
            tree = ast.parse(textwrap.dedent(inspect.getsource(klass)))
        except (OSError, TypeError, SyntaxError):
            continue
        for node in ast.walk(tree):
            targets = (node.targets if isinstance(node, ast.Assign)
                       else [node.target] if isinstance(node, (ast.AnnAssign, ast.AugAssign)) else [])
            if any(isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                   and target.value.id == "self" and target.attr == name for target in targets):
                return True
            if (isinstance(node, ast.Call) and ast.unparse(node.func).endswith("setattr") and len(node.args) >= 2
                    and isinstance(node.args[0], ast.Name) and node.args[0].id == "self"
                    and isinstance(node.args[1], ast.Constant) and node.args[1].value == name):
                return True
    return False


def dataclass_frozen(node: ast.ClassDef) -> bool | None:
    """None: geen dataclass in het ontwerp; anders of hij bevroren moet zijn."""
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if ast.unparse(target) in ("dataclass", "dataclasses.dataclass"):
            keywords = {k.arg: k.value for k in decorator.keywords} if isinstance(decorator, ast.Call) else {}
            frozen = keywords.get("frozen")
            return bool(frozen is not None and ast.literal_eval(frozen))
    return None


def design_fields(node: ast.ClassDef) -> list[tuple[str, ast.expr | None]]:
    return [(statement.target.id, statement.value) for statement in node.body
            if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name)
            and not ast.unparse(statement.annotation).startswith(("ClassVar", "typing.ClassVar"))]


def field_default(item: dataclasses.Field) -> object:
    if item.default is not dataclasses.MISSING:
        return item.default
    if item.default_factory is not dataclasses.MISSING:
        return item.default_factory()
    return MISSING


def compare_field(name: str, expr: ast.expr | None, item: dataclasses.Field,
                  namespace: Mapping[str, object]) -> list[str]:
    problems = []
    if not item.init or item.kw_only:
        problems.append(f"veld {name} staat in de code niet gewoon in de constructor (init/kw_only)")
    actual = field_default(item)
    if expr is None and actual is not MISSING:
        problems.append(f"veld {name} heeft in de code de standaardwaarde {show_code(actual)}, in het ontwerp geen")
    elif expr is not None and actual is MISSING:
        problems.append(f"veld {name} mist de standaardwaarde {ast.unparse(expr)}")
    elif expr is not None and not expectation(expr, namespace)(actual):
        problems.append(f"veld {name}: standaardwaarde {show_code(actual)} in de code, {ast.unparse(expr)} in het "
                        f"ontwerp")
    return problems


def compare_fields(node: ast.ClassDef, cls: type, namespace: Mapping[str, object]) -> list[str]:
    wanted = design_fields(node)
    actual = dataclasses.fields(cls)
    if [name for name, _expr in wanted] != [item.name for item in actual]:
        return [f"velden: ontwerp ({', '.join(name for name, _ in wanted)}), "
                f"code ({', '.join(item.name for item in actual)})"]
    problems = []
    for (name, expr), item in zip(wanted, actual):
        problems += compare_field(name, expr, item, namespace)
    return problems


def compare_bases(node: ast.ClassDef, cls: type) -> list[str]:
    problems = []
    ancestry = {klass.__name__ for klass in cls.__mro__}
    for base in node.bases:
        name = ast.unparse(base.value if isinstance(base, ast.Subscript) else base).rsplit(".", 1)[-1]
        if name == "Protocol":
            if not getattr(cls, "_is_protocol", False):
                problems.append("is geen Protocol")
        elif name not in ancestry:
            problems.append(f"erft niet van {name}")
    return problems


def compare_attribute(name: str, expr: ast.expr | None, cls: type, namespace: Mapping[str, object]) -> list[str]:
    if expr is None:
        return [] if declares(cls, name) else [f"attribuut {name} ontbreekt"]
    value = static_member(cls, name)
    if value is MISSING:
        return [f"klasse-attribuut {name} ontbreekt"]
    if not expectation(expr, namespace)(value):
        return [f"{name} = {show_code(value)} in de code, {ast.unparse(expr)} in het ontwerp"]
    return []


def compare_member(statement: ast.stmt, cls: type, namespace: Mapping[str, object]) -> list[str]:
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
        value = static_member(cls, statement.name)
        if value is MISSING:
            return [f"methode {statement.name} ontbreekt"]
        return [f"{statement.name}: {problem}" for problem in compare_function(statement, value, namespace)]
    if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
        return compare_attribute(statement.target.id, statement.value, cls, namespace)
    if isinstance(statement, ast.Assign):
        return [problem for target in statement.targets if isinstance(target, ast.Name)
                for problem in compare_attribute(target.id, statement.value, cls, namespace)]
    return []


def has_member(statement: ast.stmt, cls: type) -> bool:
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return static_member(cls, statement.name) is not MISSING
    if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
        return declares(cls, statement.target.id)
    if isinstance(statement, ast.Assign):
        return any(isinstance(t, ast.Name) and static_member(cls, t.id) is not MISSING for t in statement.targets)
    return False


def compare_class(node: ast.ClassDef, cls: object, namespace: Mapping[str, object], *,
                  members_only: bool = False) -> list[str]:
    if not isinstance(cls, type):
        return [f"is geen klasse maar {type(cls).__name__}"]
    problems = []
    frozen = dataclass_frozen(node)
    if not members_only:
        problems += compare_bases(node, cls)
        if frozen is not None:
            if not dataclasses.is_dataclass(cls):
                problems.append("is geen dataclass")
            else:
                if frozen and not cls.__dataclass_params__.frozen:
                    problems.append("is niet bevroren (frozen=True)")
                problems += compare_fields(node, cls, namespace)
    for statement in node.body:
        if frozen is not None and not members_only and isinstance(statement, ast.AnnAssign):
            continue  # een veld, hierboven vergeleken
        problems += compare_member(statement, cls, namespace)
    return problems


def compare_constant(node: ast.Assign | ast.AnnAssign, value: object, namespace: Mapping[str, object]) -> list[str]:
    if node.value is None:
        if isinstance(node, ast.AnnAssign) and ast.unparse(node.annotation) == "StepDefinition":
            from kinderboek.engine.context import StepDefinition
            if not isinstance(value, StepDefinition):
                return [f"is geen StepDefinition maar {type(value).__name__}"]
        return []
    try:
        literal = ast.literal_eval(node.value)
    except (ValueError, TypeError, SyntaxError):
        return []  # bijvoorbeeld een type (Responder = Callable[...]): alleen of hij bestaat
    return [] if similar(literal, value) else [f"waarde {show_code(value)} in de code, {ast.unparse(node.value)} "
                                                f"in het ontwerp"]


def compare_import(node: ast.ImportFrom, value: object, module: types.ModuleType) -> list[str]:
    source_name = importlib.util.resolve_name("." * node.level + (node.module or ""), module.__package__)
    source = load(source_name)
    alias = node.names[0].name
    if source is None or not hasattr(source, alias):
        return [f"de bron {source_name}.{alias} bestaat niet"]
    return [] if value is getattr(source, alias) else [f"is niet {source_name}.{alias} (het ontwerp importeert hem)"]


# --- oordelen ----------------------------------------------------------------------------------------------------


@dataclass
class Check:
    package: str
    label: str
    modules: str
    found: bool
    problems: list[str] = field(default_factory=list)
    existing: bool = False


def check_element(element: Element) -> Check:
    where = "+".join(element.modules) if element.every else "|".join(element.modules)
    check = Check(element.package, element.label, where, False, existing=element.name in EXISTING)
    located, missing = locate(element.modules, element.every, element.owner)
    check.problems += [f"{element.label}: {reason}" for reason in missing]
    for module, value in located:
        namespace = vars(module)
        node = element.node
        if element.member is not None:
            present = isinstance(value, type) and static_member(value, element.member) is not MISSING
            problems = (compare_member(node, value, namespace) if isinstance(value, type)
                        else [f"{element.owner} is geen klasse"])
        elif element.extends:
            present = isinstance(value, type) and any(has_member(statement, value) for statement in node.body)
            problems = compare_class(node, value, namespace, members_only=True)
        else:
            present = True
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                problems = compare_function(node, value, namespace)
            elif isinstance(node, ast.ClassDef):
                problems = compare_class(node, value, namespace)
            elif isinstance(node, ast.ImportFrom):
                problems = compare_import(node, value, module)
            else:
                problems = compare_constant(node, value, namespace)
        check.found = check.found or present
        check.problems += [f"{element.label} in {module.__name__}: {problem}" for problem in problems]
    return check


def prose_checks() -> list[Check]:
    checks = []
    for package, module, stub in PROSE:
        node = ast.parse(stub).body[0]
        checks.append(check_element(Element(package, *module_names(module), node.name, node, 0, "tekst van §4")))
    for package, module, text in LEADING:
        checks.append(check_leading(package, module, text))
    for package, module, name, method in DERIVED:
        class_name, method_name = method.split(".")
        design_method = next(statement for statement in design_class(class_name).body
                             if isinstance(statement, ast.FunctionDef) and statement.name == method_name)
        node = ast.parse(ast.unparse(design_method)).body[0]
        node.name, node.decorator_list = name, []
        node.args.args[0].arg = "conn"
        checks.append(check_element(Element(package, *module_names(module), name, node, 0,
                                            f"= {method} van het ontwerp met conn, §4.2")))
    for package, module, name, tail, _quote in TAILS:
        checks.append(check_tail(package, module, name, tail))
    return checks


def check_leading(package: str, module: str, text: str) -> Check:
    name = re.match(r"\w+", text).group(0)
    label = f"{package}: {module}.{name} (tekst van §4.4)"
    check = Check(package, label, module, False)
    located, missing = locate(*module_names(module), name)
    check.problems += [f"{label}: {reason}" for reason in missing]
    if not located:
        return check
    check.found = True
    value = located[0][1]
    if "(" not in text or "(...)" in text:
        return check
    node = ast.parse(f"def {text}: ...").body[0]
    wanted = [param.name for param in design_params(node.args)]
    if not callable(value):
        check.problems.append(f"{label}: is niet aanroepbaar")
        return check
    code = code_params(value)
    if [param.name for param in code[:len(wanted)]] != wanted:
        check.problems.append(f"{label}: de eerste parameters zijn ({', '.join(p.name for p in code)}), in het "
                              f"ontwerp ({', '.join(wanted)})")
    rest = [param.name for param in code[len(wanted):]
            if param.default is MISSING and param.kind not in (VAR_POSITIONAL, VAR_KEYWORD)]
    if rest:
        check.problems.append(f"{label}: de parameters {', '.join(rest)} hebben geen standaardwaarde; de aanroep "
                              f"van het ontwerp werkt dan niet")
    return check


def check_tail(package: str, module: str, name: str, tail: str) -> Check:
    owner, _dot, member = name.partition(".")
    label = f"{package}: {module}.{name} (krijgt achteraan {tail})"
    check = Check(package, label, module, False)
    located, missing = locate(*module_names(module), owner)
    check.problems += [f"{label}: {reason}" for reason in missing]
    if not located:
        return check
    owner_module, cls = located[0]
    namespace = vars(owner_module)
    if member:
        wanted = design_params(ast.parse(f"def f(*, {tail}): ...").body[0].args)
        value = static_member(cls, member)
        if value is MISSING:
            check.problems.append(f"{label}: methode {member} ontbreekt")
            return check
        code = code_params(value)
        check.found = any(param.name == wanted[-1].name for param in code)
        check.problems += [f"{label}: {problem}"
                           for problem in compare_params(wanted, code[-len(wanted):], namespace)]
    else:
        statement = ast.parse(f"class C:\n    {tail}").body[0].body[-1]
        tail_name = statement.target.id
        fields = dataclasses.fields(cls) if dataclasses.is_dataclass(cls) else ()
        check.found = any(item.name == tail_name for item in fields)
        if not fields or fields[-1].name != tail_name:
            check.problems.append(f"{label}: het laatste veld is {fields[-1].name if fields else '(geen)'}")
        else:
            check.problems += [f"{label}: {problem}"
                               for problem in compare_field(tail_name, statement.value, fields[-1], namespace)]
    return check


@dataclass
class Report:
    problems: list[str]
    skipped: dict[str, list[Check]]
    checked: int


def judge(checks: Iterable[Check], always: frozenset[str] = ALWAYS) -> Report:
    """Een pakket is er als iets nieuws ervan bestaat; dan moet alles er zijn en kloppen. Anders: overslaan en melden."""
    checks = list(checks)
    present = {check.package for check in checks if check.found and not check.existing} | set(always)
    report = Report([], {}, 0)
    for check in checks:
        if check.package in present or check.existing:
            report.problems += check.problems
            report.checked += 1
        else:
            report.skipped.setdefault(check.package, []).append(check)
    return report


def warn_skipped(report: Report) -> None:
    for package, checks in sorted(report.skipped.items()):
        modules = sorted({check.modules for check in checks})
        warnings.warn(NotBuiltYet(
            f"Pakket {package} (ronde {ROUNDS.get(package, '?')}) is nog niet gebouwd: {len(checks)} signaturen van "
            f"§4 overgeslagen ({', '.join(modules)})."), stacklevel=2)


# --- de tests ----------------------------------------------------------------------------------------------------


def test_table_follows_design():
    """Elke naam van §4 staat in de tabel, in de volgorde van het ontwerp; de tekstsignaturen staan in het ontwerp."""
    assert not table_problems(), "\n".join(table_problems())
    assert len(elements()) > 200
    quotes = [stub.removesuffix(": ...").removeprefix("def ") for _p, _m, stub in PROSE]
    quotes += [text for _p, _m, text in LEADING]
    quotes += [name for _p, _m, name, _method in DERIVED]
    quotes += [quote for *_rest, quote in TAILS]
    missing = [quote for quote in quotes if not in_design(quote)]
    assert not missing, f"Niet (meer) in §4 van het ontwerp: {missing}"
    for _package, _module, _name, method in DERIVED:
        class_name, method_name = method.split(".")
        assert any(isinstance(s, ast.FunctionDef) and s.name == method_name for s in design_class(class_name).body)
    packages = {entry.package for entry in TABLE} | {item[0] for item in (*PROSE, *LEADING, *DERIVED, *TAILS)}
    assert packages <= set(ROUNDS)


def test_signatures_match_design():
    checks = [check_element(element) for element in elements()] + prose_checks()
    report = judge(checks)
    warn_skipped(report)
    assert not report.problems, "Afwijkingen van §4:\n" + "\n".join(report.problems)
    always = [check for check in checks if check.package in ALWAYS]
    assert {check.package for check in always} == ALWAYS and all(check.found for check in always)
    assert report.checked >= len(always)


FAKE = "kinderboek_interfaces_fake"

FAKE_SOURCE = '''
import dataclasses
import functools
from dataclasses import dataclass, field


class KinderboekError(Exception):
    pass


def canonical_json(value):                                  # klopt
    return ""


def sha256_json(data):                                      # andere naam
    return ""


def scene_scope(scene_id, extra=0):                         # een parameter te veel
    return ""


def input_fingerprint(refs, step_key, scope, handler_version):   # niet meer alleen met trefwoord
    return ""


def review_scope(book_review_id=0):                         # een standaardwaarde erbij
    return ""


def ref_scope(ref_key):                                     # klopt
    return ""


ROLES = ("writer",)                                         # andere waarde


@dataclass
class InputRef:                                             # niet bevroren, velden in een andere volgorde
    ref: str
    kind: str
    id: int | None
    sha256: str

    def as_list(self):
        return []


@dataclass(frozen=True)
class StepResult:                                           # andere standaardwaarde
    status: str
    outputs: dict = field(default_factory=dict)
    reason: str = ""
    message: str = ""
    detail: dict = field(default_factory=dict)
    new_steps: tuple = ()
    stale: tuple = ()
    skipped: tuple = ()
    job_transition: str = "completed"


class GatewayError(Exception):                              # erft niet van KinderboekError; call_id niet als trefwoord
    block_reason = "internal_error"
    cause = ""

    def __init__(self, message, call_id=None, detail=None):
        super().__init__(message)


class BudgetExceeded(GatewayError):                         # andere reden
    block_reason = "over_budget"


@dataclass(frozen=True)
class PriceTable:                                           # from_dict is geen classmethod
    version: str
    prices: dict

    def from_dict(cls, data):
        return None

    def get(self, provider, model):
        return None


class Backend:                                              # production gezet, artifacts gewone property
    def __init__(self):
        self.production = object()

    @property
    def artifacts(self):
        return None
'''


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[types.ModuleType]:
    """Een echte module op schijf (inspect.getsource moet hem kunnen lezen), na de test weer weg."""
    (tmp_path / f"{FAKE}.py").write_text(textwrap.dedent(FAKE_SOURCE), encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    sys.modules.pop(FAKE, None)
    try:
        yield importlib.import_module(FAKE)
    finally:
        sys.modules.pop(FAKE, None)


def against_fake(name: str, package: str = "CTX") -> Check:
    """Vergelijk het ontwerp van naam met de nepmodule in plaats van de echte."""
    matches = [element for element in elements() if element.name.rstrip("*") == name and element.package == package]
    assert len(matches) == 1, name
    return check_element(dataclasses.replace(matches[0], modules=(FAKE,), every=False))


@pytest.mark.parametrize(("name", "package", "expected"), [
    ("sha256_json", "S0", "parameters: ontwerp (value), code (data)"),
    ("scene_scope", "CTX", "parameters: ontwerp (scene_id), code (scene_id, extra=0)"),
    ("input_fingerprint", "CTX", "parameter step_key is in de code positional or keyword, in het ontwerp keyword-only"),
    ("review_scope", "CTX", "parameter book_review_id heeft in de code de standaardwaarde 0, in het ontwerp geen"),
    ("ROLES", "CTX", "waarde ('writer',) in de code"),
    ("InputRef", "CTX", "is niet bevroren (frozen=True)"),
    ("InputRef", "CTX", "velden: ontwerp (kind, ref, id, sha256), code (ref, kind, id, sha256)"),
    ("StepResult", "CTX", "veld job_transition: standaardwaarde 'completed' in de code, '' in het ontwerp"),
    ("GatewayError", "CTX", "erft niet van KinderboekError"),
    ("GatewayError", "CTX", "__init__: parameter call_id is in de code positional or keyword"),
    ("BudgetExceeded", "CTX", "block_reason = 'over_budget' in de code, 'budget_exceeded' in het ontwerp"),
    ("PriceTable", "SV1", "from_dict: is geen classmethod"),
    ("Backend", "C1", "artifacts: is geen functools.cached_property"),
    ("Backend", "C1", "methode ledger ontbreekt"),
])
def test_a_deviation_fails(fake: types.ModuleType, name: str, package: str, expected: str):
    check = against_fake(name, package)
    assert check.found
    assert any(expected in problem for problem in check.problems), check.problems
    report = judge([check], always=frozenset())
    assert report.problems == check.problems and not report.skipped


def test_matching_code_passes(fake: types.ModuleType):
    for name in ("canonical_json", "ref_scope"):
        check = against_fake(name, "S0" if name == "canonical_json" else "CTX")
        assert check.found and check.problems == []
    # production staat in __init__ (self.production = ...): dat telt als het attribuut van het ontwerp
    assert declares(fake.Backend, "production")


def test_a_missing_name_fails_once_the_package_exists(fake: types.ModuleType):
    present = against_fake("canonical_json", "S0")
    absent = check_element(dataclasses.replace(
        next(e for e in elements() if e.name == "sha256_bytes"), modules=(FAKE,), every=False))
    assert not absent.found and absent.problems == [f"{absent.label}: {FAKE} heeft geen sha256_bytes"]
    report = judge([present, absent], always=frozenset())
    assert report.problems == absent.problems and not report.skipped


def test_a_module_that_does_not_exist_is_skipped_and_reported():
    missing = "kinderboek.bestaat_nog_niet"
    element = dataclasses.replace(next(e for e in elements() if e.name == "LedgerService"), modules=(missing,))
    check = check_element(element)
    assert not check.found and check.problems == [f"{check.label}: module {missing} bestaat niet"]
    report = judge([check], always=frozenset())
    assert report.problems == [] and report.checked == 0 and report.skipped == {"EF": [check]}
    with pytest.warns(NotBuiltYet, match=r"Pakket EF \(ronde 5\) is nog niet gebouwd: 1 signaturen van §4 "
                                         r"overgeslagen \(kinderboek.bestaat_nog_niet\)"):
        warn_skipped(report)
    # een pakket dat al gebouwd moet zijn, wordt niet overgeslagen: dan faalt het
    assert judge([check], always=frozenset({"EF"})).problems == check.problems
    # iets wat er al was (export_final), wordt ook in een ontbrekend pakket vergeleken
    existing = dataclasses.replace(check, existing=True)
    assert judge([existing], always=frozenset()).problems == check.problems


def test_design_without_colons_becomes_python():
    lines = ["class A:", "    def f(self, a: int,", "          b: str = \"#\") -> dict   # uitleg (met haakje",
             "def g() -> None"]
    tree = ast.parse(as_python(lines))
    assert [node.name for node in tree.body] == ["A", "g"]
    method = tree.body[0].body[0]
    assert [arg.arg for arg in method.args.args] == ["self", "a", "b"]
    assert ast.literal_eval(method.args.defaults[0]) == "#"
    # met dubbele punt maar zonder lichaam (zoals Backend in §4.2), en een def die wel een lichaam heeft
    lines = ["class B:", "    @functools.cached_property", "    def p(self) -> int:    # uitleg",
             "    def q(self):", "        # commentaar", "        return 1"]
    tree = ast.parse(as_python(lines))
    assert [ast.unparse(node.body[-1]) for node in tree.body[0].body] == ["...", "return 1"]
