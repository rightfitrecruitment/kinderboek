"""Mock-providers: dezelfde interface als de echte adapters, met verzonnen antwoorden (ontwerp §8.1).

Een mock loopt door dezelfde keten als een echte provider; alleen het antwoord is verzonnen. Hij is overal
herkenbaar: ``name = "mock"``, ``is_mock = True``, ``sdk = "kinderboek.services.mock"``, ``model_stage = "mock"``,
in het grootboek ``provider = "mock"`` en bij beelden ``generator = "mock:<model>"`` en het opschrift "MOCK – geen
echte illustratie". Een mock maakt nooit een netwerkverbinding en kost nooit geld; ``simulated_cost_micros`` is
een verzonnen bedrag om budgetregels te testen (standaard 0).

- ``MockTextProvider`` en ``MockVisionProvider`` vragen het antwoord aan een responder per taak
  (``Responder``; de responders staan in de engine, ontwerp §4.8). Een responder leest de invoer met
  ``types.decode_input`` uit het laatste bericht en is deterministisch.
- ``MockImageProvider`` schildert met ``painter.paint``; seed = ``idempotency_key#request_hash#attempt_no``, zodat elke
  poging en elke andere vraag onder dezelfde sleutel een ander bestand geeft (ontwerp §8.3). Heeft de vraag een vaste
  plaat met een masker, dan schildert hij daarop met ``painter.paint_on_base`` (ontwerp §17.6).

Gescripte fouten (``faults.FaultScript``) werken hier zoals ontwerp §8.5 zegt; zie ``faults.FAULT_SITES``.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any

from kinderboek.services.faults import (
    FAULT_SITES,
    OUTCOME_FAULTS,
    PAINTER_DEFECT_FAULTS,
    RESPONDER_FAULTS,
    Fault,
    FaultScript,
    with_responder_faults,
)
from kinderboek.services.painter import (
    MOCK_MARK,
    MOCK_MASTER_MARK,
    QUIET_ZONE_V2,
    PaintSpec,
    mock_size,
    paint,
    paint_on_base,
)
from kinderboek.services.types import (
    CallContext,
    ImageRequest,
    ProviderError,
    ProviderResponse,
    TextRequest,
    Usage,
    VisionRequest,
    canonical_json,
    request_hash,
    sha256_text,
)

Responder = Callable[[TextRequest | VisionRequest, CallContext], str | dict]

MOCK_PROVIDER = "mock"
MOCK_SDK = "kinderboek.services.mock"
MOCK_MODEL_STAGE = "mock"
#: Wat er achter het model komt bij de fout ``served_model_differs``. Niet met "-": volgens de regel van ontwerp
#: §4.2 is "<model>-..." een gedateerde versie van hetzelfde model en dus geen wissel.
DIFFERENT_MODEL_SUFFIX = "_mock-anders"
#: Het verzonnen verbruik van een mock-aanroep: geen tokens, alleen de markering.
_MOCK_RAW = {"mock": True}

#: De mock-fouten die een ``ProviderError`` geven: soort, status en eventueel ``retry_after`` (ontwerp §8.5).
_ERRORS: Mapping[str, tuple[str, int | None, float | None, bool]] = {
    "temporary": ("temporary", 503, None, False),
    "rate_limited": ("temporary", 429, 2.0, False),
    "server_error": ("temporary", 500, None, False),
    "timeout": ("temporary_outcome_unknown", None, None, True),
    "temporary_not_sent": ("temporary_not_sent", None, None, False),
    "permanent": ("permanent", 400, None, False),
    "stop_and_ask_human": ("stop_and_ask_human", 401, None, False),
}


def _check_call(request: Any, expected: type, context: Any) -> None:
    if not isinstance(request, expected):
        raise TypeError(f"Deze mock verwacht een {expected.__name__}.")
    if not isinstance(context, CallContext):
        raise TypeError("Een aanroep heeft een CallContext nodig.")
    if context.request_hash != request_hash(request):
        raise ValueError("CallContext.request_hash hoort bij een andere vraag dan deze.")


def _ids(context: CallContext) -> tuple[str, str]:
    digest = sha256_text(f"{context.idempotency_key}#{context.request_hash}#{context.attempt_no}")
    return "mock-req-" + digest[:16], "mock-resp-" + digest[16:32]


def _applicable(faults: FaultScript | None, site: str, request: Any, context: CallContext) -> tuple[Fault, ...]:
    if faults is None:
        return ()
    kinds = [kind for kind, sites in FAULT_SITES.items() if site in sites]
    return faults.matches(request.task, request.metadata, context, kinds)


def _served_model(model: str, faults: tuple[Fault, ...]) -> str:
    if any(fault.kind == "served_model_differs" for fault in faults):
        return model + DIFFERENT_MODEL_SUFFIX
    return model


class _MockBase:
    name = MOCK_PROVIDER
    is_mock = True
    endpoint = ""

    def __init__(self, *, model: str, faults: FaultScript | None, simulated_cost_micros: int) -> None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Een mock heeft een modelnaam nodig.")
        if faults is not None and not isinstance(faults, FaultScript):
            raise TypeError("faults moet een FaultScript zijn (of None).")
        if isinstance(simulated_cost_micros, bool) or not isinstance(simulated_cost_micros, int) \
                or simulated_cost_micros < 0:
            raise ValueError("simulated_cost_micros moet een heel getal van 0 of meer zijn.")
        self.model = model
        self.faults = faults
        self.simulated_cost_micros = simulated_cost_micros

    def __repr__(self) -> str:
        return f"{type(self).__name__}(model={self.model!r}, MOCK)"

    def _response(self, context: CallContext, faults: tuple[Fault, ...], **fields: Any) -> ProviderResponse:
        request_id, response_id = _ids(context)
        return ProviderResponse(
            served_model=_served_model(self.model, faults),
            provider_request_id=request_id,
            provider_response_id=response_id,
            sdk=MOCK_SDK,
            model_stage=MOCK_MODEL_STAGE,
            cost_micros=self.simulated_cost_micros,
            possibly_paid=False,
            **fields,
        )

    def _raise_or_outcome(self, context: CallContext, faults: tuple[Fault, ...], image: bool) -> ProviderResponse | None:
        """De eerste storing of uitkomstfout uit het script: gooit een ``ProviderError`` of geeft de uitkomst."""
        for fault in faults:
            if fault.kind not in OUTCOME_FAULTS:
                continue
            if fault.kind in _ERRORS:
                kind, status, retry_after, possibly_paid = _ERRORS[fault.kind]
                request_id, _ = _ids(context)
                error: dict[str, Any] = {
                    "type": f"mock_{fault.kind}",
                    "status": status,
                    "message": f"MOCK: gescripte fout '{fault.kind}'" + (f" ({fault.detail})" if fault.detail else ""),
                    "request_id": request_id,
                }
                if retry_after is not None:
                    error["retry_after"] = retry_after
                raise ProviderError(kind, error, possibly_paid=possibly_paid)
            usage = Usage(raw=_MOCK_RAW)
            if fault.kind == "refusal":
                return self._response(context, faults, outcome="refusal", stop_reason="refusal",
                                      stop_detail="MOCK: gescripte weigering", usage=usage)
            if fault.kind == "blocked":
                return self._response(context, faults, outcome="blocked", stop_reason="IMAGE_SAFETY",
                                      stop_detail="MOCK: gescripte blokkade", usage=usage)
            if fault.kind == "no_image":
                return self._response(context, faults, outcome="no_image", stop_reason="NO_IMAGE",
                                      stop_detail="MOCK: gescript antwoord zonder beeld", usage=usage)
            if fault.kind == "truncated":
                return self._response(context, faults, outcome="truncated", text="MOCK – afgekapt antwoord",
                                      stop_reason="MAX_TOKENS" if image else "max_tokens", usage=usage)
            if fault.kind == "malformed":
                return self._response(context, faults, outcome="malformed", text="MOCK – dit is geen JSON {",
                                      stop_reason="end_turn", usage=usage)
        return None


def _parse_json_text(text: str) -> tuple[bool, Any]:
    def _reject(name: str) -> Any:
        raise ValueError(name)

    try:
        return True, json.loads(text, parse_constant=_reject)
    except ValueError:
        return False, None


class _MockAsker(_MockBase):
    """Gemeenschappelijk voor tekst en beoordeling: een responder per taak."""

    def __init__(self, *, model: str, responders: Mapping[str, Responder], faults: FaultScript | None,
                 simulated_cost_micros: int) -> None:
        super().__init__(model=model, faults=faults, simulated_cost_micros=simulated_cost_micros)
        if not isinstance(responders, Mapping):
            raise TypeError("responders moet een woordenboek van taak naar functie zijn.")
        # Bewust geen kopie en geen controle vooraf: de engine mag een lui woordenboek meegeven dat een responder
        # pas bij gebruik laadt (ontwerp §4.8, resolve_responder); een ontbrekende responder valt bij de aanroep op.
        self.responders = responders

    def _ask(self, request: TextRequest | VisionRequest, context: CallContext, site: str) -> ProviderResponse:
        faults = _applicable(self.faults, site, request, context)
        stopped = self._raise_or_outcome(context, faults, image=False)
        if stopped is not None:
            return stopped
        responder = self.responders.get(request.task)
        if responder is None:
            raise LookupError(f"Er is geen mock-responder voor taak '{request.task}'.")
        if not callable(responder):
            raise TypeError(f"De mock-responder voor taak '{request.task}' is geen functie.")
        passed = [fault for fault in faults if fault.kind in RESPONDER_FAULTS]
        answer = responder(with_responder_faults(request, passed), context)
        usage = Usage(raw=_MOCK_RAW)
        if isinstance(answer, Mapping):
            data = dict(answer)
            if site == "vision":
                data = _apply_vision_fail(data, request, passed)
            return self._response(context, faults, outcome="ok", text=canonical_json(data), data=data,
                                  stop_reason="end_turn", usage=usage)
        if isinstance(answer, str):
            wants_json = site == "vision" or request.json_schema is not None
            if not wants_json:
                return self._response(context, faults, outcome="ok", text=answer, stop_reason="end_turn", usage=usage)
            parsed, data = _parse_json_text(answer)
            if not parsed:
                return self._response(context, faults, outcome="malformed", text=answer, stop_reason="end_turn",
                                      usage=usage)
            if site == "vision" and isinstance(data, dict):
                data = _apply_vision_fail(data, request, passed)
            return self._response(context, faults, outcome="ok", text=answer, data=data, stop_reason="end_turn",
                                  usage=usage)
        raise TypeError(f"De mock-responder voor taak '{request.task}' gaf geen tekst of woordenboek terug.")


def _apply_vision_fail(data: dict, request: VisionRequest, faults: list[Fault]) -> dict:
    """De fout ``vision_fail``: de controle in ``detail`` krijgt ``fail`` (ontwerp §8.5, mock-vision)."""
    targets = [fault.detail for fault in faults if fault.kind == "vision_fail"]
    asked = {check.check_id for check in request.checks}
    targets = [check_id for check_id in targets if check_id in asked]
    results = data.get("results")
    if not targets or not isinstance(results, list):
        return data
    changed: list[Any] = []
    seen: set[str] = set()
    for result in results:
        if isinstance(result, dict) and result.get("check_id") in targets:
            seen.add(result["check_id"])
            result = {**result, "verdict": "fail", "certainty": "high",
                      "observed": "MOCK: gescripte fout vision_fail"}
        changed.append(result)
    for check_id in targets:
        if check_id not in seen:
            changed.append({"check_id": check_id, "verdict": "fail", "certainty": "high",
                            "observed": "MOCK: gescripte fout vision_fail"})
    return {**data, "results": changed}


class MockTextProvider(_MockAsker):
    """Een taalmodel dat antwoordt met de responder van de taak."""

    endpoint = "mock.complete"

    def __init__(self, *, model: str, responders: Mapping[str, Responder], faults: FaultScript | None = None,
                 simulated_cost_micros: int = 0) -> None:
        super().__init__(model=model, responders=responders, faults=faults, simulated_cost_micros=simulated_cost_micros)

    def estimate_cost_micros(self, request: TextRequest) -> int:
        """De verzonnen kosten van één aanroep (geen echt geld)."""
        if not isinstance(request, TextRequest):
            raise TypeError("MockTextProvider schat alleen een TextRequest.")
        return self.simulated_cost_micros

    def complete(self, request: TextRequest, context: CallContext) -> ProviderResponse:
        """Beantwoord een tekstvraag (of laat een gescripte fout zien)."""
        _check_call(request, TextRequest, context)
        return self._ask(request, context, "text")


class MockVisionProvider(_MockAsker):
    """Een beoordelaar van beelden die antwoordt met de responder van de taak."""

    endpoint = "mock.judge"

    def __init__(self, *, model: str = "mock-vision-1", responders: Mapping[str, Responder],
                 faults: FaultScript | None = None, simulated_cost_micros: int = 0) -> None:
        super().__init__(model=model, responders=responders, faults=faults, simulated_cost_micros=simulated_cost_micros)

    def estimate_cost_micros(self, request: VisionRequest) -> int:
        """De verzonnen kosten van één aanroep (geen echt geld)."""
        if not isinstance(request, VisionRequest):
            raise TypeError("MockVisionProvider schat alleen een VisionRequest.")
        return self.simulated_cost_micros

    def judge(self, request: VisionRequest, context: CallContext) -> ProviderResponse:
        """Beoordeel beelden (of laat een gescripte fout zien)."""
        _check_call(request, VisionRequest, context)
        return self._ask(request, context, "vision")


def scope_label(request: ImageRequest) -> str:
    """Het label onder het opschrift: "spread 3", "kaft", "ref CHILD-MAIN" (uit ``metadata["target"]``)."""
    target = request.metadata.get("target", "")
    if target.startswith("spread:"):
        label = "spread " + target[len("spread:"):]
    elif target == "cover":
        label = "kaft"
    elif target.startswith("ref:"):
        label = "ref " + target[len("ref:"):]
    else:
        label = target or request.task
    printable = "".join(char if 0x20 <= ord(char) < 0x7F else "?" for char in label)
    return printable[:80]


def paint_spec_for(request: ImageRequest, context: CallContext, faults: tuple[Fault, ...] = ()) -> PaintSpec:
    """Wat de mockschilder voor deze vraag en aanroep maakt (maat, seed, label, defect).

    Bij een vraag met een vaste plaat is het rustige vlak dat van Standaard V2 (de linker 30 %); de schilder verft dat
    niet, maar weet zo welk vlak een defect moet bederven.
    """
    aspect, size = request.aspect_ratio, request.image_size
    kinds = {fault.kind for fault in faults}
    if "wrong_aspect" in kinds:
        aspect = "16:9" if aspect == "4:3" else "4:3"
    width, height = mock_size(aspect, size)
    if "low_resolution" in kinds:
        width, height = mock_size(aspect, "2K")
        width, height = width // 2, height // 2
    defect = next((fault.kind for fault in faults if fault.kind in PAINTER_DEFECT_FAULTS), "")
    ivory_zone = None if request.task == "reference_art" else (0.0, 0.0, 0.38, 1.0)
    if request.base_image is not None:
        ivory_zone = QUIET_ZONE_V2
    if ivory_zone is None and defect in ("busy_text_zone", "low_contrast"):
        ivory_zone = (0.0, 0.0, 0.38, 1.0)  # een defect van het tekstvlak heeft een tekstvlak nodig
    return PaintSpec(
        width=width,
        height=height,
        seed=f"{context.idempotency_key}#{context.request_hash}#{context.attempt_no}",
        label=scope_label(request),
        ivory_zone=ivory_zone,
        mark=MOCK_MASTER_MARK if request.task == "mock_master" else MOCK_MARK,
        defect=defect,
    )


class MockImageProvider(_MockBase):
    """Een beeldmodel dat een herkenbaar proefbeeld schildert (``painter.paint`` of ``painter.paint_on_base``)."""

    endpoint = "mock.generate"

    def __init__(self, *, model: str = "mock-painter-1", faults: FaultScript | None = None,
                 simulated_cost_micros: int = 0) -> None:
        super().__init__(model=model, faults=faults, simulated_cost_micros=simulated_cost_micros)

    def estimate_cost_micros(self, request: ImageRequest) -> int:
        """De verzonnen kosten van één aanroep (geen echt geld)."""
        if not isinstance(request, ImageRequest):
            raise TypeError("MockImageProvider schat alleen een ImageRequest.")
        return self.simulated_cost_micros

    @staticmethod
    def _refused(context: CallContext, kind: str, message: str) -> ProviderError:
        """De vraag kan zo niet worden uitgevoerd: zoals een echte API, een fout in de vraag (status 400)."""
        return ProviderError("permanent", {"type": kind, "status": 400, "message": message,
                                           "request_id": _ids(context)[0]}, possibly_paid=False)

    def generate(self, request: ImageRequest, context: CallContext) -> ProviderResponse:
        """Schilder een proefbeeld, op de vaste plaat als de vraag die heeft (of laat een gescripte fout zien)."""
        _check_call(request, ImageRequest, context)
        faults = _applicable(self.faults, "image", request, context)
        stopped = self._raise_or_outcome(context, faults, image=True)
        if stopped is not None:
            return stopped
        if request.base_image is None and any(fault.kind == "paint_outside_mask" for fault in faults):
            raise self._refused(context, "mock_impossible_fault",
                                "MOCK: de gescripte fout 'paint_outside_mask' kan hier niet voorkomen: deze vraag heeft "
                                "geen vaste plaat met een masker.")
        try:
            spec = paint_spec_for(request, context, faults)
        except ValueError as exc:  # een maat die dit model niet kent
            raise self._refused(context, "mock_unsupported_size", str(exc)) from None
        if request.base_image is None or request.mask is None:  # ImageRequest laat ze alleen samen toe
            image = paint(spec)
        else:
            try:
                image = paint_on_base(request.base_image.data, request.mask.data, spec)
            except ValueError as exc:  # een plaat, een masker of een defect waarop niet te schilderen valt
                raise self._refused(context, "mock_cannot_paint", str(exc)) from None
        return self._response(context, faults, outcome="image", image=image, image_mime="image/png",
                              stop_reason="STOP", usage=Usage(images_out=1, raw=_MOCK_RAW))
