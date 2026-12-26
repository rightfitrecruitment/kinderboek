"""Gescripte fouten voor de mock-modus (ontwerp §8.5): zo test de keten elke storing zonder echte provider.

Een fout staat in ``config.mock["faults"]`` (een lijst van woordenboeken, zie ``FaultScript.from_config``). Of een
fout afgaat, hangt alleen af van de vraag en de aanroep: de taak, het doel (``metadata["target"]``), de poging van
de stap (``metadata["attempt"]``) en de herhaling van de gateway (``CallContext.attempt_no``). Er zijn geen
tellers in het geheugen, dus dezelfde fout gaat na een herstart op precies hetzelfde moment af. Standaard faalt
alleen de eerste herhaling (``calls=(1,)``), zodat een herhaling slaagt.

Bij welke soort vraag (``text``, ``vision``, ``image``) een fout kan afgaan, staat in ``FAULT_SITES``. Wie hem
uitvoert:

- ``OUTCOME_FAULTS``: de mock-provider zelf (een ``ProviderError`` of een uitkomst zonder bruikbaar antwoord);
  ``served_model_differs`` ook (een ander ``served_model``).
- ``PAINTER_FORMAT_FAULTS`` en ``PAINTER_DEFECT_FAULTS``: de mock-beeldprovider schildert een ander formaat of een
  defect (``painter.paint``, of ``painter.paint_on_base`` als de vraag een vaste plaat met een masker heeft).
  ``paint_outside_mask`` kan alleen op een vaste plaat; zonder vaste plaat weigert de mock-beeldprovider de vraag
  (``permanent``) in plaats van de fout stil over te slaan.
- ``RESPONDER_FAULTS``: de mock-provider geeft de fout door aan de responder in ``metadata[FAULTS_METADATA_KEY]``
  (lees met ``responder_faults``); de responder (in de engine) bepaalt wat de fout in zijn antwoord betekent.
  ``vision_fail`` past de mock-vision ook zelf toe op het antwoord.
- ``GATEWAY_FAULTS``: de gateway (en ``testing.ScriptedGateway``) gooit ``SimulatedCrash``.

Een fout die bij geen enkele provider kan afgaan (bijvoorbeeld ``blocked`` voor een teksttaak) weigert
``from_config`` meteen: een stille fout die nooit afgaat, zou een test laten slagen die niets test.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from kinderboek.services.types import (
    IMAGE_TASKS,
    VISION_TASKS,
    CallContext,
    ImageRequest,
    TextRequest,
    VisionRequest,
    canonical_json,
)

#: Alle soorten fouten, met wat de mock doet (ontwerp §8.5).
FAULT_KINDS: Mapping[str, str] = {
    "temporary": "Tijdelijke storing: ProviderError 'temporary', status 503.",
    "rate_limited": "Limiet bereikt: ProviderError 'temporary', status 429, retry_after 2 seconden.",
    "server_error": "Serverfout: ProviderError 'temporary', status 500.",
    "timeout": "Time-out: ProviderError 'temporary_outcome_unknown', mogelijk betaald.",
    "temporary_not_sent": "Verbinding mislukt vóór het versturen: ProviderError 'temporary_not_sent'.",
    "permanent": "Fout in de vraag: ProviderError 'permanent', status 400.",
    "stop_and_ask_human": "Sleutel of toegang: ProviderError 'stop_and_ask_human', status 401.",
    "refusal": "Het model weigert (tekst en beoordeling): uitkomst 'refusal', stop_reason 'refusal'.",
    "blocked": "Het beeld is geblokkeerd: uitkomst 'blocked', stop_reason 'IMAGE_SAFETY'.",
    "truncated": "Afgekapt antwoord (tekst en beoordeling): uitkomst 'truncated', stop_reason 'max_tokens'.",
    "malformed": "Onleesbaar antwoord (tekst en beoordeling): uitkomst 'malformed', tekst die geen JSON is.",
    "no_image": "Geen beeld in het antwoord: uitkomst 'no_image'.",
    "served_model_differs": "Een ander model antwoordde: served_model '<model>_mock-anders'.",
    "wrong_aspect": "De schilder maakt een andere beeldverhouding (4:3; of 16:9 als 4:3 gevraagd is).",
    "low_resolution": "De schilder maakt de helft van het 2K-formaat.",
    "busy_text_zone": "Defect: ruis in het ivoren tekstvlak.",
    "low_contrast": "Defect: het tekstvlak is zo donker dat de tekstkleur te weinig contrast heeft.",
    "letters": "Defect: lettervormen in de illustratie (PNG-tekstveld 'mock-defect: letters').",
    "paint_outside_mask": "Defect: een figuur loopt over de rand van het vlak waar het model mag schilderen; na het "
                          "terugplakken blijft er een afgesneden figuur over (alleen met een vaste plaat en een masker).",
    "vision_fail": "De mock-vision geeft 'fail' op de controle in detail (een check_id).",
    "editorial_fail": "De mock-beoordelaar geeft een blocker op het criterium in detail.",
    "theme_decorative": "De mock-beoordelaar noemt het thema decoratief (detail 'no_finding': zonder bevinding).",
    "theme_doubt": "De mock-beoordelaar twijfelt over het thema.",
    "reveal_violation": "De mock-schrijver onthult het nieuws; de mock-beoordelaar geeft een H3-blocker.",
    "crash_before_send": "De gateway gooit SimulatedCrash na start_call, vóór het versturen.",
    "crash_after_send": "De gateway gooit SimulatedCrash na het antwoord, vóór finish_call.",
}

_PROVIDER_ERRORS = ("temporary", "rate_limited", "server_error", "timeout", "temporary_not_sent", "permanent",
                    "stop_and_ask_human")
_GATEWAY = ("crash_before_send", "crash_after_send")

#: Bij welke soort vraag elke fout kan afgaan: ``text``, ``vision`` en/of ``image`` (wie hem uitvoert: zie boven).
FAULT_SITES: Mapping[str, tuple[str, ...]] = {
    **{kind: ("text", "vision", "image") for kind in _PROVIDER_ERRORS},
    "refusal": ("text", "vision"),
    "blocked": ("image",),
    "truncated": ("text", "vision"),
    "malformed": ("text", "vision"),
    "no_image": ("image",),
    "served_model_differs": ("text", "vision", "image"),
    "wrong_aspect": ("image",),
    "low_resolution": ("image",),
    "busy_text_zone": ("image",),
    "low_contrast": ("image",),
    "letters": ("image",),
    "paint_outside_mask": ("image",),
    "vision_fail": ("vision",),
    "editorial_fail": ("text",),
    "theme_decorative": ("text",),
    "theme_doubt": ("text",),
    "reveal_violation": ("text",),
    **{kind: ("text", "vision", "image") for kind in _GATEWAY},
}

#: De fouten die de provider laat zien als storing of als uitkomst (zonder bruikbaar antwoord).
OUTCOME_FAULTS: tuple[str, ...] = (*_PROVIDER_ERRORS, "refusal", "blocked", "truncated", "malformed", "no_image")
#: De fouten van de schilder: een ander formaat of een defect in het beeld.
PAINTER_FORMAT_FAULTS: tuple[str, ...] = ("wrong_aspect", "low_resolution")
PAINTER_DEFECT_FAULTS: tuple[str, ...] = ("busy_text_zone", "low_contrast", "letters", "paint_outside_mask")
#: De fouten die de mock-provider doorgeeft aan de responder (ontwerp §8.2).
RESPONDER_FAULTS: tuple[str, ...] = ("vision_fail", "editorial_fail", "theme_decorative", "theme_doubt",
                                     "reveal_violation")
#: De fouten die de gateway zelf uitvoert.
GATEWAY_FAULTS: tuple[str, ...] = _GATEWAY
#: Onder deze sleutel van ``metadata`` geeft de mock-provider de responderfouten door (canoniek JSON).
FAULTS_METADATA_KEY = "mock_faults"

_CONFIG_KEYS = frozenset({"kind", "task", "target", "attempts", "calls", "detail"})


def _positive_ints(value: Any, what: str) -> tuple[int, ...]:
    if isinstance(value, (str, bytes, Mapping)) or not hasattr(value, "__iter__"):
        raise ValueError(f"{what} moet een lijst van hele getallen zijn.")
    numbers = tuple(value)
    for number in numbers:
        if isinstance(number, bool) or not isinstance(number, int) or number < 1:
            raise ValueError(f"{what} mag alleen hele getallen van 1 of meer bevatten.")
    return numbers


def _task_site(task: str) -> str:
    if task in IMAGE_TASKS:
        return "image"
    if task in VISION_TASKS:
        return "vision"
    return "text"


@dataclass(frozen=True)
class Fault:
    """Eén gescripte fout. ``task`` is een taak of ``"*"`` (elke taak)."""

    kind: str
    task: str  # task or "*"
    target: str = ""  # "" = elk; anders metadata["target"]: "spread:<n>" | "cover" | "ref:<KEY>"
    attempts: tuple[int, ...] = ()  # metadata["attempt"]; leeg = elke
    calls: tuple[int, ...] = (1,)  # CallContext.attempt_no; leeg = elke
    detail: str = ""

    def __post_init__(self) -> None:
        if self.kind not in FAULT_KINDS:
            raise ValueError(f"Onbekende soort fout: '{self.kind}'.")
        if not isinstance(self.task, str) or not self.task.strip():
            raise ValueError("Een fout heeft een taak nodig (of '*' voor elke taak).")
        if not isinstance(self.target, str):
            raise ValueError("Het doel van een fout moet tekst zijn.")
        object.__setattr__(self, "attempts", _positive_ints(self.attempts, "attempts"))
        object.__setattr__(self, "calls", _positive_ints(self.calls, "calls"))
        if not isinstance(self.detail, str):
            raise ValueError("Het detail van een fout moet tekst zijn.")
        if self.kind in ("vision_fail", "editorial_fail") and not self.detail.strip():
            raise ValueError(f"Fout '{self.kind}' heeft een detail nodig (de controle of het criterium).")
        if self.kind == "theme_decorative" and self.detail not in ("", "no_finding"):
            raise ValueError("Fout 'theme_decorative' kent alleen detail '' of 'no_finding'.")
        if self.task != "*" and _task_site(self.task) not in FAULT_SITES[self.kind]:
            raise ValueError(
                f"Fout '{self.kind}' kan niet afgaan bij taak '{self.task}' (alleen bij: "
                + ", ".join(FAULT_SITES[self.kind]) + ")."
            )

    def to_config(self) -> dict:
        """De vorm van ``config.mock["faults"]``; ``FaultScript.from_config`` leest hem terug."""
        return {
            "kind": self.kind,
            "task": self.task,
            "target": self.target,
            "attempts": list(self.attempts),
            "calls": list(self.calls),
            "detail": self.detail,
        }


def _step_attempt(metadata: Mapping[str, str]) -> int | None:
    value = metadata.get("attempt")
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not (value.isascii() and value.isdigit()) or int(value) < 1:
        raise ValueError("metadata['attempt'] moet een heel getal van 1 of meer zijn (als tekst).")
    return int(value)


class FaultScript:
    """Een vaste lijst gescripte fouten; ``match`` kiest zonder tellers welke afgaat."""

    def __init__(self, faults: Iterable[Fault] = ()) -> None:
        items = tuple(faults)
        for fault in items:
            if not isinstance(fault, Fault):
                raise TypeError("Een FaultScript bevat alleen Fault-objecten.")
        self.faults: tuple[Fault, ...] = items

    @classmethod
    def from_config(cls, items: Sequence[Mapping[str, Any]]) -> FaultScript:
        """Lees ``config.mock["faults"]``: een lijst van woordenboeken met de velden van ``Fault``.

        Streng: een onbekende sleutel, een onbekende soort of een fout die bij die taak nooit kan afgaan geeft een
        ``ValueError`` met de plek in de lijst.
        """
        if isinstance(items, (str, bytes, Mapping)) or not isinstance(items, Sequence):
            raise ValueError("De gescripte fouten moeten een lijst zijn.")
        faults: list[Fault] = []
        for number, item in enumerate(items, start=1):
            if not isinstance(item, Mapping):
                raise ValueError(f"Fout {number} in de lijst is geen woordenboek.")
            unknown = sorted(str(key) for key in item if key not in _CONFIG_KEYS)
            if unknown:
                raise ValueError(f"Fout {number}: onbekende sleutel(s) {', '.join(unknown)}.")
            if "kind" not in item or "task" not in item:
                raise ValueError(f"Fout {number}: 'kind' en 'task' zijn verplicht.")
            arguments = dict(item)
            for name in ("attempts", "calls"):
                if name in arguments:
                    arguments[name] = _positive_ints(arguments[name], f"Fout {number}: {name}")
            try:
                faults.append(Fault(**arguments))
            except ValueError as exc:
                raise ValueError(f"Fout {number}: {exc}") from exc
        return cls(faults)

    def to_config(self) -> list[dict]:
        """De lijst zoals ``from_config`` hem leest."""
        return [fault.to_config() for fault in self.faults]

    def matches(self, request_task: str, metadata: Mapping[str, str], context: CallContext,
                kinds: Iterable[str] | None = None) -> tuple[Fault, ...]:
        """Alle fouten die bij deze aanroep afgaan, in de volgorde van het script (alleen ``kinds`` als gegeven)."""
        if not isinstance(context, CallContext):
            raise TypeError("matches verwacht een CallContext.")
        wanted = None if kinds is None else frozenset(kinds)
        target = metadata.get("target", "")
        found: list[Fault] = []
        for fault in self.faults:
            if wanted is not None and fault.kind not in wanted:
                continue
            if fault.task != "*" and fault.task != request_task:
                continue
            if fault.target and fault.target != target:
                continue
            if fault.attempts:
                attempt = _step_attempt(metadata)  # alleen gelezen als een fout erop let
                if attempt is None or attempt not in fault.attempts:
                    continue
            if fault.calls and context.attempt_no not in fault.calls:
                continue
            found.append(fault)
        return tuple(found)

    def match(self, kind: str | None, request_task: str, metadata: Mapping[str, str],
              context: CallContext) -> Fault | None:
        """De eerste fout van soort ``kind`` (``None`` = elke soort) die bij deze aanroep afgaat, anders ``None``."""
        if kind is not None and kind not in FAULT_KINDS:
            raise ValueError(f"Onbekende soort fout: '{kind}'.")
        found = self.matches(request_task, metadata, context, None if kind is None else (kind,))
        return found[0] if found else None

    def __iter__(self):
        return iter(self.faults)

    def __len__(self) -> int:
        return len(self.faults)

    def __repr__(self) -> str:
        return f"FaultScript({', '.join(fault.kind for fault in self.faults) or 'leeg'})"


class SimulatedCrash(BaseException):
    """Een gesimuleerde crash van het proces (``crash_before_send``/``crash_after_send``).

    Een ``BaseException``: een gewone ``except Exception`` in een stap vangt hem niet, net als een echte crash.
    """


def with_responder_faults(request: TextRequest | VisionRequest, faults: Sequence[Fault]) -> TextRequest | VisionRequest:
    """Een kopie van de vraag met de responderfouten in ``metadata[FAULTS_METADATA_KEY]``.

    De metadata telt niet mee in ``request_hash``; de vraag blijft dus voor het grootboek dezelfde vraag.
    """
    if not faults:
        return request
    payload = [{"kind": fault.kind, "detail": fault.detail} for fault in faults]
    metadata = {**request.metadata, FAULTS_METADATA_KEY: canonical_json(payload)}
    return dataclasses.replace(request, metadata=metadata)


def responder_faults(request: TextRequest | ImageRequest | VisionRequest) -> tuple[tuple[str, str], ...]:
    """De fouten die de mock-provider aan de responder doorgaf, als ``(soort, detail)`` in scriptvolgorde.

    Voor de mock-responders van de engine (``mock_review``, ``mock_write``, ``mock_judge``): leeg als er geen fout
    afgaat. ``ValueError`` als het veld wel bestaat maar niet de vorm heeft die de provider schrijft.
    """
    raw = request.metadata.get(FAULTS_METADATA_KEY)
    if raw is None:
        return ()
    try:
        items = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"metadata['{FAULTS_METADATA_KEY}'] is geen geldig JSON.") from exc
    pairs: list[tuple[str, str]] = []
    if not isinstance(items, list):
        raise ValueError(f"metadata['{FAULTS_METADATA_KEY}'] moet een lijst zijn.")
    for item in items:
        if (not isinstance(item, dict) or set(item) != {"kind", "detail"} or item["kind"] not in RESPONDER_FAULTS
                or not isinstance(item["detail"], str)):
            raise ValueError(f"metadata['{FAULTS_METADATA_KEY}'] heeft een onbekende vorm.")
        pairs.append((item["kind"], item["detail"]))
    return tuple(pairs)
