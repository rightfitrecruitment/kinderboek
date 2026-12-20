"""De pijplijn van de productie-engine: welke stappen, in welke volgorde, na welke andere (ontwerp §5.1, §6.2).

``PIPELINE`` noemt elke stap van de keten één keer per soort scope, in de volgorde van §5.1. Een knoop wijst
naar de code van zijn stap als tekst (``"module:CONSTANTE"``); ``resolve`` laadt die pas als hij nodig is.
Bestaat de module nog niet (een pakket van een latere ronde), dan geeft ``resolve`` ``None`` en zet de
runner de productie op ``blocked`` ``internal_error`` "stap nog niet gebouwd".

Afhankelijkheden (§6.2). ``after`` noemt de stappen die eerst klaar moeten zijn; "klaar" = ``succeeded`` of
``skipped``, en dan telt elke bestaande stap met die sleutel mee, met twee verfijningen:

- ``references ref:<KEY>`` wacht alleen op ``references ''`` (het plan), niet op de andere referenties;
- ``scene_art X`` wacht alleen op ``prompt_compile X`` (dezelfde scope).

Daarnaast is er één volgorderegel: ``prompt_compile scene:N`` wacht op ``scene_art`` van de vorige
niet-overgeslagen scène, en die moet ``succeeded`` zijn mét ``outputs.selected_image_id`` (het gekozen beeld
gaat als ``PREVIOUS_SPREAD`` mee in de prompt). Dat is alleen volgorde: de vorige beelden staan niet in de
vingerafdruk, dus ``dependents`` volgt deze regel niet (een nieuw beeld van scène 2 maakt scène 3 niet
verouderd; de samenhang bewaakt ``comparative_qa``, O-16). Welke scène de vorige is, volgt uit de volgorde
van ``existing``: geef de stappen in boekvolgorde (scènes op ``position`` van de huidige scèneversie, zoals
de runner ze kiest).

De functies lezen van een stap alleen ``step_key``, ``scope``, ``status`` en ``outputs`` (§9.4); ze
schrijven niets. Geen SQL hier.
"""

from __future__ import annotations

import importlib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from kinderboek.core import taxonomy
from kinderboek.core.errors import ValidationError
from kinderboek.engine import context

if TYPE_CHECKING:
    from kinderboek.core.production import StepRecord
    from kinderboek.engine.context import StepDefinition

#: Een afhankelijkheid is klaar als hij gelukt is of overgeslagen (§6.2).
_DONE = ("succeeded", "skipped")


@dataclass(frozen=True)
class PipelineNode:
    """Eén stap van de keten voor één soort scope."""

    step_key: str
    scope_kind: str  # '' | 'scene' | 'cover' | 'ref' | 'review'
    after: tuple[str, ...]  # step_keys die eerst klaar moeten zijn (regel in §6.2)
    handler: str  # "kinderboek.engine.story:CONCEPT_STEP", lui geladen
    label: str  # Nederlands, voor schermen


def _node(step_key: str, scope_kind: str, after: tuple[str, ...], handler: str, label: str = "") -> PipelineNode:
    return PipelineNode(step_key, scope_kind, after, f"kinderboek.engine.{handler}", label or taxonomy.STEP_KEYS[step_key])


#: De keten in de volgorde van §5.1. De handlers zijn de constanten van §4.9.
PIPELINE: tuple[PipelineNode, ...] = (
    _node("intake_validate", "", (), "intake:VALIDATE_STEP"),
    _node("personalization", "", ("intake_validate",), "personalization:PERSONALIZATION_STEP"),
    _node("story_brief", "", ("personalization",), "storybrief:BRIEF_STEP"),
    _node("story_bible", "", ("story_brief",), "storybible:BIBLE_STEP"),
    _node("story_concept", "", ("story_bible",), "story:CONCEPT_STEP"),
    _node("manuscript", "", ("story_concept",), "story:MANUSCRIPT_STEP"),
    _node("manuscript_lock", "", ("manuscript",), "manuscript:LOCK_STEP"),
    _node("storyboard", "", ("manuscript_lock",), "storyboard:STORYBOARD_STEP"),
    _node("references", "", ("storyboard",), "references:PLAN_STEP", "Referenties plannen"),
    _node("references", "ref", ("references",), "references:REF_STEP", "Referentiebeeld maken"),
    _node("prompt_compile", "scene", ("storyboard", "references"), "promptcompiler:PROMPT_STEP", "Prompt van een scène"),
    _node("prompt_compile", "cover", ("storyboard", "references"), "promptcompiler:PROMPT_STEP", "Prompt van de kaft"),
    _node("scene_art", "scene", ("prompt_compile",), "illustration:ART_STEP", "Illustratie van een scène"),
    _node("scene_art", "cover", ("prompt_compile",), "illustration:ART_STEP", "Illustratie van de kaft"),
    _node("comparative_qa", "", ("scene_art",), "illustration:COMPARE_STEP"),
    _node("layout", "", ("comparative_qa",), "bookflow:LAYOUT_STEP"),
    _node("book_assemble", "", ("layout",), "bookflow:ASSEMBLE_STEP"),
    _node("await_review", "", ("book_assemble",), "bookflow:AWAIT_STEP"),
    _node("feedback", "review", ("await_review",), "feedback:FEEDBACK_STEP"),
    _node("release", "", ("await_review",), "bookflow:RELEASE_STEP"),
)


def resolve(node: PipelineNode) -> StepDefinition | None:
    """De ``StepDefinition`` van een knoop, lui geladen; ``None`` als de module of de constante nog niet bestaat.

    Een module die wel bestaat maar bij het laden zelf faalt, of een constante die geen passende
    ``StepDefinition`` is, geeft een fout: dat is een fout in de code, geen stap die nog niet gebouwd is.
    """
    if not isinstance(node, PipelineNode):
        raise ValidationError(f"resolve vraagt een knoop van de pijplijn (PipelineNode), niet {node!r}.")
    module_name, _, attribute = node.handler.partition(":")
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as error:
        if error.name == module_name:
            return None
        raise
    definition = getattr(module, attribute, None)
    if definition is None:
        return None
    if not isinstance(definition, context.StepDefinition):
        raise ValidationError(f"{node.handler} is geen StepDefinition.")
    if definition.step_key != node.step_key or node.scope_kind not in definition.scope_kinds:
        raise ValidationError(
            f"{node.handler} handelt ({definition.step_key!r}, {definition.scope_kinds!r}) af, "
            f"niet ({node.step_key!r}, {node.scope_kind!r})."
        )
    return definition


def initial_steps() -> list[tuple[str, str]]:
    """De stappen die een nieuwe productie meteen krijgt: die met scope ``''``, tot en met ``await_review``.

    De stappen per scène, kaft en referentie maken ``storyboard`` en ``references`` zelf aan; ``feedback`` en
    ``release`` komen er pas bij een beoordeling (§5.1).
    """
    steps: list[tuple[str, str]] = []
    for node in PIPELINE:
        if node.scope_kind == "":
            steps.append((node.step_key, ""))
        if node.step_key == "await_review":
            break
    return steps


def dependencies(step: tuple[str, str], existing: Sequence[StepRecord]) -> list[StepRecord]:
    """De bestaande stappen waar ``step`` op wacht (§6.2), in de volgorde van ``after`` en daarbinnen van
    ``existing``; bij ``prompt_compile scene:N`` als laatste de volgorderegel (``scene_art`` van de vorige
    niet-overgeslagen scène). Of de stap kan draaien, zegt ``dependencies_met``."""
    found = _content_dependencies(step, existing)
    order = _order_dependency(step, existing)
    if order is not None:
        found.append(order)
    return found


def dependencies_met(step: tuple[str, str], existing: Sequence[StepRecord]) -> bool:
    """Zijn alle afhankelijkheden van ``step`` klaar? (§6.2: ``succeeded`` of ``skipped``; de volgorderegel van
    ``prompt_compile scene:N``: ``succeeded`` mét ``outputs.selected_image_id``.)

    Uitvoerbaar is een stap pas als hij zelf ``pending`` of ``stale`` is, de productie loopt, en dit klopt.
    """
    if any(record.status not in _DONE for record in _content_dependencies(step, existing)):
        return False
    order = _order_dependency(step, existing)
    if order is None:
        return True
    return order.status == "succeeded" and (order.outputs or {}).get("selected_image_id") is not None


def dependents(step: tuple[str, str], existing: Sequence[StepRecord]) -> list[StepRecord]:
    """Alle bestaande stappen die (transitief) van ``step`` afhangen, in de volgorde van ``existing``.

    Na een uitgevoerde geslaagde stap worden zij verouderd (``stale``). De volgorderegel telt hier niet mee
    (zie de module-uitleg).
    """
    _node_for(step)
    seen = {tuple(step)}
    waiting = [tuple(step)]
    while waiting:
        current = waiting.pop()
        for record in existing:
            pair = (record.step_key, record.scope)
            if pair in seen:
                continue
            if any((dep.step_key, dep.scope) == current for dep in _content_dependencies(pair, existing)):
                seen.add(pair)
                waiting.append(pair)
    return [record for record in existing if (record.step_key, record.scope) in seen and (record.step_key, record.scope) != tuple(step)]


# ----------------------------------------------------------------------------
# Hulpfuncties
# ----------------------------------------------------------------------------


def _node_for(step: tuple[str, str]) -> PipelineNode:
    """De knoop van een (stap, scope)-paar; ``ValidationError`` als de keten dat paar niet kent."""
    if isinstance(step, str | bytes) or not isinstance(step, Sequence) or len(step) != 2:
        raise ValidationError(f"Een stap is een paar (step_key, scope), niet {step!r}.")
    step_key, scope = step
    kind = context.scope_kind(scope)
    for node in PIPELINE:
        if node.step_key == step_key and node.scope_kind == kind:
            return node
    raise ValidationError(f"De pijplijn kent de stap {step_key!r} met scope {scope!r} niet.")


def _content_dependencies(step: tuple[str, str], existing: Sequence[StepRecord]) -> list[StepRecord]:
    """De afhankelijkheden van de tabel in §6.2, zonder de volgorderegel."""
    node = _node_for(step)
    scope = step[1]
    found: list[StepRecord] = []
    for key in node.after:
        for record in existing:
            if record.step_key != key:
                continue
            if node.step_key == "references" and node.scope_kind == "ref" and record.scope != "":
                continue  # references ref:K wacht alleen op het plan (references '')
            if node.step_key == "scene_art" and record.scope != scope:
                continue  # scene_art X wacht alleen op prompt_compile X
            found.append(record)
    return found


def _order_dependency(step: tuple[str, str], existing: Sequence[StepRecord]) -> StepRecord | None:
    """``scene_art`` van de vorige niet-overgeslagen scène voor ``prompt_compile scene:N`` (anders ``None``).

    De volgorde van de scènes is die van hun eerste stap in ``existing``; een scène die daar (nog) niet in
    staat, komt achteraan.
    """
    node = _node_for(step)
    if (node.step_key, node.scope_kind) != ("prompt_compile", "scene"):
        return None
    scenes: list[str] = []
    for record in existing:
        if context.scope_kind(record.scope) == "scene" and record.scope not in scenes:
            scenes.append(record.scope)
    position = scenes.index(step[1]) if step[1] in scenes else len(scenes)
    art = {record.scope: record for record in existing if record.step_key == "scene_art"}
    for previous in reversed(scenes[:position]):
        record = art.get(previous)
        if record is not None and record.status != "skipped":
            return record
    return None
