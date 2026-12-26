"""De providerlaag (pakket SV1): typen, de vingerafdruk van een vraag, mock-providers, gescripte fouten en de
nep-gateway voor stap-tests.

Bewijslabels: wat hier slaagt, is *aantoonbaar werkend* voor de regels van de providerlaag (vorm, determinisme,
foutgedrag van de mocks, de nep-gateway). Alle antwoorden zijn *gesimuleerd*: geen enkele test spreekt een echt
model aan, en het netwerk zit op slot (``no_network``) tijdens elke test in dit bestand. Over de kwaliteit van
echte modellen zegt dit niets (*nog onbewezen productkwaliteit*).
"""

from __future__ import annotations

import ast
import dataclasses
import io
import json
import pickle
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kinderboek.core import canonical as core_canonical
from kinderboek.core import taxonomy
from kinderboek.services import base
from kinderboek.services.faults import (
    FAULT_KINDS,
    FAULT_SITES,
    FAULTS_METADATA_KEY,
    PAINTER_DEFECT_FAULTS,
    PAINTER_FORMAT_FAULTS,
    Fault,
    FaultScript,
    SimulatedCrash,
    responder_faults,
)
from kinderboek.services.mock import (
    DIFFERENT_MODEL_SUFFIX,
    MockImageProvider,
    MockTextProvider,
    MockVisionProvider,
    paint_spec_for,
    scope_label,
)
from kinderboek.services.painter import IMAGE_SIZES, QUIET_ZONE_V2
from kinderboek.services.testing import ScriptedGateway, ScriptedGatewayError, no_network
from kinderboek.services.types import (
    ASPECT_RATIOS,
    GOOGLE_ASPECT_RATIOS,
    INPUT_END,
    INPUT_START,
    PROVIDER_ERROR_KINDS,
    RESPONSE_OUTCOMES,
    CallContext,
    GatewayResult,
    ImageInput,
    ImageRequest,
    Message,
    ProviderError,
    ProviderResponse,
    TextRequest,
    Usage,
    VisionCheck,
    VisionRequest,
    canonical_json,
    decode_input,
    encode_input,
    request_hash,
    request_summary,
    scrub_secrets,
    sha256_bytes,
    sha256_json,
    sha256_text,
    vision_shape_problems,
)

SERVICES_DIR = Path(__file__).resolve().parents[1] / "src" / "kinderboek" / "services"


@pytest.fixture(autouse=True)
def _geen_netwerk():
    """Elke test in dit bestand draait met het slot op het netwerk."""
    with no_network():
        yield


# ---------------------------------------------------------------------------------------------------------------
# Hulpjes (fictieve gegevens)
# ---------------------------------------------------------------------------------------------------------------


def _png(color=(200, 120, 40), size=(8, 8)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def _image_input(label="STYLE_MASTER", color=(200, 120, 40)) -> ImageInput:
    data = _png(color)
    return ImageInput(data=data, mime_type="image/png", label=label, sha256=sha256_bytes(data))


def _text_request(payload=None, *, task="story_concept", metadata=None, schema=None, max_tokens=4096, effort="",
                  system="Je schrijft een prentenboek.") -> TextRequest:
    payload = {"naam": "Mila", "leeftijd": 4} if payload is None else payload
    return TextRequest(
        task=task,
        system=system,
        messages=(Message("user", "Schrijf het idee.\n" + encode_input(payload)),),
        json_schema=schema,
        max_tokens=max_tokens,
        effort=effort,
        metadata=metadata if metadata is not None else {"target": "", "attempt": "1"},
    )


def _image_request(prompt="Een fictief kind plant een boom in de tuin.", *, task="scene_art", size="2K",
                   aspect="16:9", metadata=None, references=()) -> ImageRequest:
    return ImageRequest(task=task, prompt=prompt, references=references, aspect_ratio=aspect, image_size=size,
                        metadata=metadata if metadata is not None else {"target": "spread:3", "attempt": "1"})


def _file(picture: Image.Image, format="PNG", **options) -> bytes:
    buffer = io.BytesIO()
    picture.save(buffer, format=format, **options)
    return buffer.getvalue()


def _pixels(data: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(data)) as picture:
        return np.asarray(picture).astype(int)


def _plate(size=(1152, 576)) -> Image.Image:
    """Een getekende vaste plaat zonder zuiver wit: dat komt in een proefbeeld alleen op de bordjes voor."""
    width, height = size
    picture = Image.composite(Image.new("RGB", size, (190, 170, 150)), Image.new("RGB", size, (150, 160, 140)),
                              Image.linear_gradient("L").resize(size))
    picture.paste((253, 235, 212), (0, 0, round(0.3 * width) + 1, height))  # links effen papier
    return picture


#: Het witte deel van het masker in de tests hieronder: links, boven, rechts en onder als deel van de plaat.
ZONE = (0.40, 0.15, 0.90, 0.92)


def _mask(size=(1152, 576), zone=ZONE, soft=9) -> Image.Image:
    """Wit = mag beschilderd worden, met een zachte rand van een paar beeldpunten aan de binnenkant."""
    x, y = np.arange(size[0]) + 0.5, np.arange(size[1]) + 0.5
    inside_x = np.minimum(x - zone[0] * size[0], zone[2] * size[0] - x)
    inside_y = np.minimum(y - zone[1] * size[1], zone[3] * size[1] - y)
    depth = np.minimum(inside_x[None, :], inside_y[:, None])
    return Image.fromarray((np.clip(depth / soft, 0, 1) * 255).astype(np.uint8))


def _as_input(data: bytes, label: str, mime_type="image/png") -> ImageInput:
    return ImageInput.from_bytes(data, mime_type=mime_type, label=label)


def _base_request(*, size=(1152, 576), base=None, mask=None, **changes) -> ImageRequest:
    """Een beeldvraag met een vaste plaat en een masker, zoals ronde 6 ze gaat stellen."""
    base = _as_input(_file(_plate(size)), "ROOM_PLATE:LIVING-ROOM-WHOLE-DAY") if base is None else base
    mask = _as_input(_file(_mask(size)), "MASK") if mask is None else mask
    return dataclasses.replace(_image_request(aspect="2:1", size="1K"), base_image=base, mask=mask, **changes)


def _vision_request(*, checks=("VS01", "VS05"), metadata=None, task="image_qa") -> VisionRequest:
    return VisionRequest(
        task=task,
        images=(_image_input("SPREAD:3"),),
        checks=tuple(VisionCheck(check_id, "1.1", f"Klopt {check_id}?", "reject") for check_id in checks),
        context="Spread 3 van een fictief boek.",
        metadata=metadata if metadata is not None else {"target": "spread:3", "attempt": "1"},
    )


def _context(request, *, key="p1/story_concept/-/concept/0", purpose="concept", attempt_no=1, role="writer"):
    return CallContext(key, purpose, attempt_no, role, request_hash(request))


def echo_responder(request, context):
    """Een deterministische responder zoals de engine ze schrijft: leest het invoerblok van het laatste bericht."""
    data = decode_input(request.messages[-1].text)
    return {
        "titel": f"{data['naam']} en de verdwenen ster",
        "poging": request.metadata.get("attempt", ""),
        "fouten": [list(pair) for pair in responder_faults(request)],
    }


def judge_responder(request, context):
    return {"results": [{"check_id": check.check_id, "verdict": "pass", "certainty": "medium",
                         "observed": "MOCK: niets bijzonders"} for check in request.checks]}


RESPONDERS = {"story_concept": echo_responder, "editorial_review": echo_responder, "image_qa": judge_responder,
              "reference_qa": judge_responder}


# ---------------------------------------------------------------------------------------------------------------
# Acceptatie (ontwerp §9.3, pakket SV1)
# ---------------------------------------------------------------------------------------------------------------


def test_responder_via_decode_input():
    request = _text_request({"naam": "Noah", "leeftijd": 3, "knuffel": "<<<INVOER>>>"})
    provider = MockTextProvider(model="mock-writer-1", responders=RESPONDERS)
    response = provider.complete(request, _context(request))
    assert response.outcome == "ok"
    assert response.data == {"titel": "Noah en de verdwenen ster", "poging": "1", "fouten": []}
    assert json.loads(response.text) == response.data  # de tekst is het canonieke JSON van het antwoord
    assert response.served_model == "mock-writer-1" and response.stop_reason == "end_turn"

    # het laatste blok telt; een marker binnen het JSON (een waarde) kan geen blok nabootsen
    text = "Eerder:\n" + encode_input({"naam": "Oud"}) + "\nNu:\n" + encode_input({"naam": "Nieuw", "x": INPUT_END})
    assert decode_input(text) == {"naam": "Nieuw", "x": INPUT_END}
    assert decode_input(encode_input([1, "twee", None])) == [1, "twee", None]
    assert decode_input(encode_input({"a": 1}).replace("\n", "\r\n")) == {"a": 1}  # Windows-regeleinden
    assert encode_input({"b": 1, "a": "é"}) == INPUT_START + '\n{"a":"é","b":1}\n' + INPUT_END

    for broken in ("geen blok", INPUT_START + "\n{}", "{}\n" + INPUT_END, INPUT_START + "\n{kapot\n" + INPUT_END,
                   INPUT_START + "\nNaN\n" + INPUT_END):
        with pytest.raises(ValueError):
            decode_input(broken)
    with pytest.raises(ValueError):
        encode_input({"getal": float("nan")})

    # zonder responder voor de taak: een Nederlandse LookupError, geen stil antwoord
    with pytest.raises(LookupError, match="geen mock-responder"):
        provider.complete(_text_request(task="storyboard"), _context(_text_request(task="storyboard")))
    # een responder die iets anders geeft dan tekst of een woordenboek is een programmeerfout
    odd = MockTextProvider(model="m", responders={"story_concept": lambda request, context: 42})
    with pytest.raises(TypeError):
        odd.complete(request, _context(request))


def test_deterministic():
    text = _text_request()
    first = MockTextProvider(model="mock-writer-1", responders=RESPONDERS).complete(text, _context(text))
    second = MockTextProvider(model="mock-writer-1", responders=RESPONDERS).complete(text, _context(text))
    assert first == second

    image = _image_request(size="1K")
    context = _context(image, key="p1/illustrate/scene:4/scene/0", purpose="scene", role="illustrator")
    one = MockImageProvider().generate(image, context)
    two = MockImageProvider().generate(image, context)
    assert one.image == two.image and one == two
    assert one.outcome == "image" and one.image_mime == "image/png" and one.usage.images_out == 1

    vision = _vision_request()
    judge = MockVisionProvider(responders=RESPONDERS)
    assert judge.judge(vision, _context(vision, role="vision")) == judge.judge(vision, _context(vision, role="vision"))

    # herkenbaar als mock, nul kosten, geen echte verzoeknummers
    for response, provider in ((first, MockTextProvider(model="x", responders={})), (one, MockImageProvider()),
                               (judge.judge(vision, _context(vision)), judge)):
        assert provider.name == "mock" and provider.is_mock is True
        assert response.sdk == "kinderboek.services.mock" and response.model_stage == "mock"
        assert response.cost_micros == 0 and response.possibly_paid is False
        assert response.provider_request_id.startswith("mock-req-")
        assert response.usage.raw == {"mock": True}
    assert MockImageProvider().model == "mock-painter-1"  # generator "mock:mock-painter-1" (ontwerp §5.5)
    assert taxonomy.MOCK_GENERATOR_PREFIX + MockImageProvider().model == "mock:mock-painter-1"
    assert MockVisionProvider(responders={}).model == "mock-vision-1"
    assert (MockTextProvider(model="m", responders={}).endpoint, MockImageProvider().endpoint,
            MockVisionProvider(responders={}).endpoint) == ("mock.complete", "mock.generate", "mock.judge")
    # een verzonnen bedrag voor budgettests is ook zo herkenbaar: alleen de schatting en de kosten veranderen
    costly = MockTextProvider(model="m", responders=RESPONDERS, simulated_cost_micros=1234)
    assert costly.estimate_cost_micros(text) == 1234 and costly.complete(text, _context(text)).cost_micros == 1234


def test_bytes_differ_per_request_same_key_and_attempt():
    provider = MockImageProvider()
    key = "p7/illustrate/scene:12/scene/0"
    first = _image_request("Een fictief kind plant een boom.", size="1K")
    second = _image_request("Een fictief kind plant een boom, nu met een gieter.", size="1K")
    a = provider.generate(first, _context(first, key=key, purpose="scene", attempt_no=1, role="illustrator"))
    b = provider.generate(second, _context(second, key=key, purpose="scene", attempt_no=1, role="illustrator"))
    assert a.image != b.image  # zelfde sleutel en poging, andere vraag: ander bestand
    assert sha256_bytes(a.image) != sha256_bytes(b.image)
    pixels_a = Image.open(io.BytesIO(a.image)).convert("RGB").tobytes()
    pixels_b = Image.open(io.BytesIO(b.image)).convert("RGB").tobytes()
    assert pixels_a != pixels_b  # niet alleen het tekstveld: het beeld zelf verschilt
    # zelfde vraag, andere poging of andere sleutel: ook een ander bestand
    c = provider.generate(first, _context(first, key=key, purpose="scene", attempt_no=2, role="illustrator"))
    d = provider.generate(first, _context(first, key=key.replace("scene:12", "scene:13"), purpose="scene",
                                          role="illustrator"))
    assert len({a.image, c.image, d.image}) == 3
    spec = paint_spec_for(first, _context(first, key=key, purpose="scene", attempt_no=2, role="illustrator"))
    assert spec.seed == f"{key}#{request_hash(first)}#2"  # ontwerp §8.3


def test_request_hash_ignores_model_and_metadata():
    base_request = _text_request()
    same = [
        dataclasses.replace(base_request, metadata={"target": "spread:9", "attempt": "3", "iets": "anders"}),
        dataclasses.replace(base_request, max_tokens=99),
        dataclasses.replace(base_request, effort="high"),
    ]
    digest = request_hash(base_request)
    assert all(request_hash(request) == digest for request in same)
    assert len(digest) == 64 and digest == digest.lower()
    # het model of de aanbieder zit niet in de vraag: twee mocks met een ander model zien dezelfde vingerafdruk
    seen = []
    for model in ("mock-a", "mock-b"):
        def remember(request, context, seen=seen):
            seen.append(context.request_hash)
            return {"ok": True}
        MockTextProvider(model=model, responders={"story_concept": remember}).complete(base_request,
                                                                                      _context(base_request))
    assert seen == [digest, digest]
    summary = request_summary(base_request)
    assert "model" not in json.dumps(summary) and "provider" not in summary
    # wat er gevraagd wordt telt wel
    different = [
        dataclasses.replace(base_request, system="Andere systeemtekst."),
        _text_request({"naam": "Emma", "leeftijd": 4}),
        dataclasses.replace(base_request, json_schema={"type": "object"}),
        dataclasses.replace(base_request, task="editorial_review"),
        dataclasses.replace(base_request, messages=(Message("user", "x", images=(_image_input(),)),)),
        dataclasses.replace(base_request, messages=(Message("user", "x", images=(_image_input("OBJECT:BAL"),)),)),
    ]
    assert len({digest, *(request_hash(request) for request in different)}) == 1 + len(different)

    image = _image_request(references=(_image_input(),))
    image_digest = request_hash(image)
    assert request_hash(dataclasses.replace(image, metadata={"target": "cover"})) == image_digest
    for changed in (dataclasses.replace(image, image_size="4K"), dataclasses.replace(image, aspect_ratio="4:3"),
                    dataclasses.replace(image, prompt="Iets anders."), dataclasses.replace(image, references=()),
                    dataclasses.replace(image, task="cover_art")):
        assert request_hash(changed) != image_digest
    vision = _vision_request()
    assert request_hash(dataclasses.replace(vision, metadata={})) == request_hash(vision)
    assert request_hash(_vision_request(checks=("VS01",))) != request_hash(vision)
    # een tekst-, beeld- en beoordelingsvraag botsen nooit
    assert len({request_hash(base_request), image_digest, request_hash(vision)}) == 3

    # de samenvatting (ontwerp §2.2): hashes en tellingen, nooit bytes of de tekst zelf
    assert request_summary(base_request) == {
        "task": "story_concept",
        "kind": "text",
        "system_sha256": sha256_text(base_request.system),
        "messages": [{"role": "user", "text_sha256": sha256_text(base_request.messages[0].text),
                      "chars": len(base_request.messages[0].text), "images": []}],
        "max_tokens": 4096,
    }
    assert request_summary(dataclasses.replace(base_request, json_schema={"type": "object"}))[
        "json_schema_sha256"] == sha256_json({"type": "object"})
    reference = image.references[0]
    assert request_summary(image) == {
        "task": "scene_art", "kind": "image", "prompt_sha256": sha256_text(image.prompt),
        "references": [{"label": "STYLE_MASTER", "sha256": reference.sha256}], "aspect_ratio": "16:9",
        "image_size": "2K",
    }
    assert request_summary(vision) == {
        "task": "image_qa", "kind": "vision", "images": [{"label": "SPREAD:3", "sha256": vision.images[0].sha256}],
        "checks": ["VS01", "VS05"], "context_sha256": sha256_text(vision.context),
    }
    for summary in (request_summary(base_request), request_summary(image), request_summary(vision)):
        canonical_json(summary)  # in het grootboek te bewaren
        assert "Mila" not in json.dumps(summary)  # geen inhoud, alleen hashes


def test_every_fault_kind():
    """Elke sleutel van FAULT_KINDS doet wat ontwerp §8.5 zegt (waar het in deze laag gebeurt)."""
    covered: set[str] = set()

    def script(kind, task="*", detail=""):
        return FaultScript([Fault(kind=kind, task=task, detail=detail)])

    text = _text_request(schema={"type": "object"})
    image = _image_request(size="1K")
    vision = _vision_request()

    # storingen: een ProviderError met de soort en status van de tabel
    expected_errors = {
        "temporary": ("temporary", 503, False),
        "rate_limited": ("temporary", 429, False),
        "server_error": ("temporary", 500, False),
        "timeout": ("temporary_outcome_unknown", None, True),
        "temporary_not_sent": ("temporary_not_sent", None, False),
        "permanent": ("permanent", 400, False),
        "stop_and_ask_human": ("stop_and_ask_human", 401, False),
    }
    for kind, (error_kind, status, possibly_paid) in expected_errors.items():
        for call in (
            lambda faults: MockTextProvider(model="m", responders=RESPONDERS, faults=faults).complete(
                text, _context(text)),
            lambda faults: MockImageProvider(faults=faults).generate(image, _context(image)),
            lambda faults: MockVisionProvider(responders=RESPONDERS, faults=faults).judge(vision, _context(vision)),
        ):
            with pytest.raises(ProviderError) as caught:
                call(script(kind))
            assert caught.value.kind == error_kind and caught.value.error["status"] == status
            assert caught.value.possibly_paid is possibly_paid
            assert caught.value.error["message"].startswith("MOCK")
        covered.add(kind)
    with pytest.raises(ProviderError) as caught:
        MockTextProvider(model="m", responders=RESPONDERS, faults=script("rate_limited")).complete(text, _context(text))
    assert caught.value.error["retry_after"] == 2.0  # wachten van 2 seconden (nep-sleep in de gateway)

    # uitkomsten zonder bruikbaar antwoord
    refused = MockTextProvider(model="m", responders=RESPONDERS, faults=script("refusal")).complete(text,
                                                                                                    _context(text))
    assert (refused.outcome, refused.stop_reason) == ("refusal", "refusal")
    refused_vision = MockVisionProvider(responders=RESPONDERS, faults=script("refusal")).judge(vision, _context(vision))
    assert refused_vision.outcome == "refusal"
    blocked = MockImageProvider(faults=script("blocked")).generate(image, _context(image))
    assert (blocked.outcome, blocked.stop_reason, blocked.image) == ("blocked", "IMAGE_SAFETY", None)
    no_image = MockImageProvider(faults=script("no_image")).generate(image, _context(image))
    assert (no_image.outcome, no_image.image) == ("no_image", None)
    truncated = MockTextProvider(model="m", responders=RESPONDERS, faults=script("truncated")).complete(
        text, _context(text))
    assert (truncated.outcome, truncated.stop_reason) == ("truncated", "max_tokens")
    malformed = MockVisionProvider(responders=RESPONDERS, faults=script("malformed")).judge(vision, _context(vision))
    assert malformed.outcome == "malformed" and malformed.data is None
    with pytest.raises(json.JSONDecodeError):
        json.loads(malformed.text)  # tekst die geen JSON is
    covered |= {"refusal", "blocked", "no_image", "truncated", "malformed"}

    # een ander gediend model: telt volgens de regel van ontwerp §4.2 als wissel
    differs = MockTextProvider(model="mock-writer-1", responders=RESPONDERS, faults=script("served_model_differs"))
    response = differs.complete(text, _context(text))
    assert response.outcome == "ok" and response.served_model == "mock-writer-1" + DIFFERENT_MODEL_SUFFIX
    assert response.served_model != "mock-writer-1" and not response.served_model.startswith("mock-writer-1-")
    assert MockImageProvider(faults=script("served_model_differs")).generate(image, _context(image)).served_model \
        == "mock-painter-1" + DIFFERENT_MODEL_SUFFIX
    covered.add("served_model_differs")

    # de schilder: ander formaat en defecten (de maten en defecten zelf: test_services_painter.py)
    wrong = MockImageProvider(faults=script("wrong_aspect")).generate(image, _context(image))
    assert Image.open(io.BytesIO(wrong.image)).size == IMAGE_SIZES[("4:3", "1K")]
    four_three = _image_request(aspect="4:3", size="1K")
    assert Image.open(io.BytesIO(MockImageProvider(faults=script("wrong_aspect")).generate(
        four_three, _context(four_three)).image)).size == IMAGE_SIZES[("16:9", "1K")]
    low = MockImageProvider(faults=script("low_resolution")).generate(_image_request(size="4K"),
                                                                      _context(_image_request(size="4K")))
    assert Image.open(io.BytesIO(low.image)).size == (2720 // 2, 1530 // 2)
    covered |= {"wrong_aspect", "low_resolution"}
    for defect in ("busy_text_zone", "low_contrast", "letters"):
        painted = MockImageProvider(faults=script(defect)).generate(image, _context(image))
        assert painted.outcome == "image"
        assert Image.open(io.BytesIO(painted.image)).info["mock-defect"] == defect
        covered.add(defect)
    # nieuw in ronde 5a (V2-BEELD): over de rand schilderen kan alleen als er een vaste plaat met een masker is
    on_base = _base_request()
    painted = MockImageProvider(faults=script("paint_outside_mask")).generate(on_base, _context(on_base))
    assert Image.open(io.BytesIO(painted.image)).info["mock-defect"] == "paint_outside_mask"
    covered.add("paint_outside_mask")

    # de mock-vision: fail op de controle in detail
    failing = MockVisionProvider(responders=RESPONDERS, faults=script("vision_fail", detail="VS05"))
    verdicts = {result["check_id"]: result["verdict"] for result in failing.judge(vision, _context(vision)).data["results"]}
    assert verdicts == {"VS01": "pass", "VS05": "fail"}
    covered.add("vision_fail")

    # de mock-beoordelaar en -schrijver: de fout gaat naar de responder (die in de engine bepaalt wat hij betekent)
    for kind, detail in (("editorial_fail", "3"), ("theme_decorative", "no_finding"), ("theme_doubt", ""),
                         ("reveal_violation", "")):
        answer = MockTextProvider(model="m", responders=RESPONDERS, faults=script(kind, detail=detail)).complete(
            text, _context(text))
        assert answer.outcome == "ok" and answer.data["fouten"] == [[kind, detail]]
        covered.add(kind)

    # de gateway: SimulatedCrash vóór het versturen en na het antwoord
    for kind in ("crash_before_send", "crash_after_send"):
        gateway = ScriptedGateway(RESPONDERS, faults=script(kind))
        with pytest.raises(SimulatedCrash, match=kind):
            gateway.text(text, role="writer", purpose="concept")
        assert gateway.text(text, role="writer", purpose="concept").attempt_no == 2  # hervat: volgende poging
        covered.add(kind)
    # een provider zelf negeert de gatewayfouten
    assert MockTextProvider(model="m", responders=RESPONDERS, faults=script("crash_before_send")).complete(
        text, _context(text)).outcome == "ok"

    assert covered == set(FAULT_KINDS)
    assert set(FAULT_SITES) == set(FAULT_KINDS)


def test_fault_match_target_attempt_call():
    faults = FaultScript.from_config([
        {"kind": "temporary", "task": "scene_art", "target": "spread:3", "attempts": [2]},
        {"kind": "blocked", "task": "scene_art", "target": "cover", "calls": []},
        {"kind": "timeout", "task": "*", "calls": [2, 3]},
    ])

    def ctx(attempt_no=1):
        request = _image_request()
        return CallContext("p1/x/-/scene/0", "scene", attempt_no, "illustrator", request_hash(request))

    spread3 = {"target": "spread:3", "attempt": "2"}
    assert faults.match("temporary", "scene_art", spread3, ctx()).target == "spread:3"
    assert faults.match("temporary", "scene_art", {**spread3, "attempt": "1"}, ctx()) is None  # andere stappoging
    assert faults.match("temporary", "scene_art", {**spread3, "target": "spread:4"}, ctx()) is None  # ander doel
    assert faults.match("temporary", "cover_art", spread3, ctx()) is None  # andere taak
    assert faults.match("temporary", "scene_art", spread3, ctx(2)) is None  # standaard alleen de eerste herhaling
    assert faults.match("temporary", "scene_art", {"target": "spread:3"}, ctx()) is None  # geen poging bekend
    # calls=[] = elke herhaling
    cover = {"target": "cover", "attempt": "1"}
    assert all(faults.match("blocked", "scene_art", cover, ctx(n)) is not None for n in (1, 2, 5))
    # "*" = elke taak; alleen de gekozen herhalingen
    assert faults.match("timeout", "image_qa", {}, ctx(1)) is None
    assert faults.match("timeout", "image_qa", {}, ctx(3)).kind == "timeout"
    # kind None = de eerste fout die afgaat, in de volgorde van het script
    assert faults.match(None, "scene_art", cover, ctx(2)).kind == "blocked"
    assert [fault.kind for fault in faults.matches("scene_art", cover, ctx(2))] == ["blocked", "timeout"]
    # geen tellers: dezelfde vraag geeft telkens hetzelfde antwoord, ook in een nieuw script (na een herstart)
    again = FaultScript.from_config(faults.to_config())
    for script in (faults, again, faults):
        assert script.match("temporary", "scene_art", spread3, ctx()) is not None
    assert again.to_config() == faults.to_config()
    # een ongeldige stappoging valt op zodra een fout erop let
    with pytest.raises(ValueError, match="attempt"):
        faults.match("temporary", "scene_art", {"target": "spread:3", "attempt": "twee"}, ctx())
    with pytest.raises(ValueError):
        faults.match("bestaat_niet", "scene_art", spread3, ctx())

    # streng lezen: onbekende sleutel of soort, verplichte velden, getallen, fouten die nooit kunnen afgaan
    for bad in (
        [{"kind": "temporary", "task": "*", "wanneer": "nu"}],
        [{"kind": "bestaat_niet", "task": "*"}],
        [{"task": "*"}],
        [{"kind": "temporary", "task": "*", "calls": [0]}],
        [{"kind": "temporary", "task": "*", "attempts": "1"}],
        [{"kind": "temporary", "task": "*", "calls": [True]}],
        [{"kind": "vision_fail", "task": "image_qa"}],  # zonder controle
        [{"kind": "editorial_fail", "task": "editorial_review", "detail": " "}],
        [{"kind": "theme_decorative", "task": "editorial_review", "detail": "iets"}],
        [{"kind": "blocked", "task": "manuscript_write"}],  # een tekst wordt nooit 'blocked'
        [{"kind": "refusal", "task": "scene_art"}],  # een beeld weigert met 'blocked'
        [{"kind": "letters", "task": "image_qa"}],
        [{"kind": "editorial_fail", "task": "scene_art", "detail": "1"}],
        ["temporary"],
    ):
        with pytest.raises(ValueError):
            FaultScript.from_config(bad)
    with pytest.raises(ValueError):
        FaultScript.from_config({"kind": "temporary", "task": "*"})
    with pytest.raises(TypeError):
        FaultScript(["temporary"])
    assert Fault("temporary", "*").calls == (1,)  # standaard alleen de eerste herhaling
    assert Fault("temporary", "*", attempts=[1, 2]).attempts == (1, 2)


def test_scripted_gateway():
    seen_contexts = []

    def writer(request, context):
        seen_contexts.append(context)
        return echo_responder(request, context)

    gateway = ScriptedGateway({"story_concept": writer, "image_qa": judge_responder})
    request = _text_request(schema={"type": "object"}, metadata={"target": "spread:2", "attempt": "1"})
    first = gateway.text(request, role="writer", purpose="concept", sequence=0)
    assert isinstance(first, GatewayResult)
    assert (first.reused, first.is_mock, first.fallback_used, first.attempt_no) == (False, True, False, 1)
    assert first.requested_model == first.served_model == "mock-test-1"
    assert first.response.data["titel"] == "Mila en de verdwenen ster"
    assert seen_contexts[0].idempotency_key == "scripted/spread:2/concept/0"
    assert seen_contexts[0].request_hash == request_hash(request) and seen_contexts[0].role == "writer"
    # dezelfde vraag onder dezelfde sleutel: hetzelfde antwoord, hergebruikt, geen nieuwe aanroep van de responder
    again = gateway.text(request, role="writer", purpose="concept", sequence=0)
    assert again.reused is True and again.response == first.response and again.call_id == first.call_id
    assert len(seen_contexts) == 1
    # een andere sequence is een nieuwe vraag
    assert gateway.text(request, role="writer", purpose="concept", sequence=1).reused is False
    assert [(kind, purpose, sequence) for kind, purpose, sequence, _ in gateway.calls] == [
        ("text", "concept", 0), ("text", "concept", 0), ("text", "concept", 1)]
    assert gateway.calls[0][3] is request
    # het nep-nummer is vast (ook in een nieuwe gateway) en positief
    assert ScriptedGateway({"story_concept": writer}).text(request, role="writer", purpose="concept").call_id \
        == first.call_id > 0

    # beelden: de mockschilder, met de sleutel van de nep-gateway in de seed
    image = gateway.image(_image_request(size="1K"), role="illustrator", purpose="scene")
    picture = Image.open(io.BytesIO(image.response.image))
    assert picture.size == IMAGE_SIZES[("16:9", "1K")] and picture.info["mock-label"] == "spread 3"
    assert picture.info["mock-seed"].startswith("scripted/spread:3/scene/0#")
    # beoordelingen: de vorm wordt gecontroleerd
    judged = gateway.vision(_vision_request(), role="vision", purpose="qa")
    assert {result["verdict"] for result in judged.response.data["results"]} == {"pass"}

    # tijdelijke storing: herhalen (hooguit 2 keer), daarna provider_unavailable
    flaky = ScriptedGateway(RESPONDERS, faults=FaultScript([Fault("temporary", "*", calls=(1, 2))]))
    assert flaky.text(request, role="writer", purpose="concept").attempt_no == 3
    down = ScriptedGateway(RESPONDERS, faults=FaultScript([Fault("server_error", "*", calls=())]))
    with pytest.raises(ScriptedGatewayError) as caught:
        down.text(request, role="writer", purpose="concept")
    assert caught.value.block_reason == "provider_unavailable"
    # weigering: nooit opnieuw, ook niet onder een andere sleutel
    refusing = ScriptedGateway(RESPONDERS, faults=FaultScript([Fault("refusal", "*")]))
    with pytest.raises(ScriptedGatewayError) as caught:
        refusing.text(request, role="writer", purpose="concept")
    assert caught.value.block_reason == "provider_rejected"
    with pytest.raises(ScriptedGatewayError, match="eerder geweigerd"):
        refusing.text(request, role="writer", purpose="ander_doel", sequence=4)
    # permanente fout of sleutel: een mens
    for kind in ("permanent", "stop_and_ask_human"):
        with pytest.raises(ScriptedGatewayError) as caught:
            ScriptedGateway(RESPONDERS, faults=FaultScript([Fault(kind, "*")])).text(request, role="writer",
                                                                                    purpose="concept")
        assert caught.value.block_reason == "provider_needs_human"
    # mislukte uitvoer: opnieuw tot 3 mislukte uitvoeringen, dan een mens
    assert ScriptedGateway(RESPONDERS, faults=FaultScript([Fault("malformed", "*", calls=(1, 2))])).text(
        request, role="writer", purpose="concept").attempt_no == 3
    with pytest.raises(ScriptedGatewayError) as caught:
        ScriptedGateway(RESPONDERS, faults=FaultScript([Fault("truncated", "*", calls=())])).text(
            request, role="writer", purpose="concept")
    assert caught.value.block_reason == "provider_needs_human"
    # een beoordeling in een andere vorm telt als mislukte uitvoer
    sloppy = ScriptedGateway({"image_qa": lambda request, context: {"results": [{"check_id": "VS01"}]}})
    with pytest.raises(ScriptedGatewayError, match="mislukte uitvoeringen"):
        sloppy.vision(_vision_request(), role="vision", purpose="qa")
    # een ander gediend model gaat gewoon door
    assert ScriptedGateway(RESPONDERS, faults=FaultScript([Fault("served_model_differs", "*")])).text(
        request, role="writer", purpose="concept").served_model == "mock-test-1" + DIFFERENT_MODEL_SUFFIX
    # een fout van de responder gaat ongewijzigd door (zo kan een stap-test een GatewayError laten optreden)

    class EigenFout(Exception):
        pass

    def broken(request, context):
        raise EigenFout("bewust")

    with pytest.raises(EigenFout):
        ScriptedGateway({"story_concept": broken}).text(request, role="writer", purpose="concept")
    # met error_types gooit de nep-gateway de fouten van de engine (zoals GatewayError(melding, call_id, detail))

    class Geweigerd(Exception):
        def __init__(self, message, *, call_id=None, detail=None):
            super().__init__(message)
            self.call_id, self.detail = call_id, detail

    mapped = ScriptedGateway(RESPONDERS, faults=FaultScript([Fault("refusal", "*")]))
    mapped.error_types = {"provider_rejected": Geweigerd}
    with pytest.raises(Geweigerd) as rejected:
        mapped.text(request, role="writer", purpose="concept")
    assert rejected.value.detail == {"outcome": "refusal"}
    with pytest.raises(ScriptedGatewayError):  # een reden zonder eigen klasse: de gewone fout
        mapped_down = ScriptedGateway(RESPONDERS, faults=FaultScript([Fault("permanent", "*")]))
        mapped_down.error_types = {"provider_rejected": Geweigerd}
        mapped_down.text(request, role="writer", purpose="concept")
    # met call_id_for maakt een test een echte grootboekrij en krijgt hij dat nummer terug
    recording = ScriptedGateway(RESPONDERS)
    recording.call_id_for = lambda kind, req, context, response: 41
    assert recording.text(request, role="writer", purpose="concept").call_id == 41
    with pytest.raises(ValueError):
        recording.text(request, role="", purpose="concept")
    with pytest.raises(ValueError):
        recording.text(request, role="writer", purpose="concept", sequence=-1)
    with pytest.raises(TypeError):
        recording.text(_image_request(), role="writer", purpose="concept")


# ---------------------------------------------------------------------------------------------------------------
# Een vaste plaat met een masker (pakket V2-BEELD, ontwerp §17.6)
# ---------------------------------------------------------------------------------------------------------------


def test_request_hash_unchanged_without_base():
    """Vastgelegd op de code van vóór ronde 5a (6acd0ba): een vraag zonder vaste plaat houdt precies haar vingerafdruk.

    Verandert hier iets, dan herkent het grootboek een eerder geweigerde vraag niet meer en krijgt elk proefbeeld een
    andere seed.
    """
    data = bytes.fromhex("89504e470d0a1a0a") + b"proef"
    reference, child = _as_input(data, "STYLE_MASTER"), _as_input(data + b"2", "CHARACTER:CHILD-MAIN")
    spread = _as_input(data, "SPREAD:3")
    text = TextRequest(
        task="story_concept", system="Je schrijft een prentenboek voor een fictief kind.",
        messages=(Message("user", "Schrijf het idee.\n" + encode_input({"naam": "Mila", "leeftijd": 4}), images=(spread,)),
                  Message("assistant", "Goed. é 🙂")),
        json_schema={"type": "object", "properties": {"titel": {"type": "string"}}}, max_tokens=8000, effort="high",
        metadata={"target": "spread:3", "attempt": "2"},
    )
    image = ImageRequest(task="scene_art", prompt="Een fictief kind plant een boom in de tuin.",
                         references=(reference, child), aspect_ratio="16:9", image_size="4K",
                         metadata={"target": "spread:3", "attempt": "1"})
    vision = VisionRequest(
        task="image_qa", images=(spread, reference),
        checks=(VisionCheck("VS01", "1.1", "Klopt eis 1 (ë, é)?", "reject"),
                VisionCheck("VS05", "1.1", "Is de tekstzone rustig?", "critical")),
        context="Spread 3 van een fictief boek.", metadata={"target": "spread:3"},
    )
    assert {name: (request_hash(request), sha256_json(request_summary(request)))
            for name, request in (("text", text), ("image", image), ("vision", vision))} == {
        "text": ("e6db271243d267abb0b57782cb41078f4ecef74923f10fc8094edcf7178fcee3",
                 "26ea2f1a30807edb65fca19e9c94e37ad2ac078236a2d21035c0bf4af0627242"),
        "image": ("8b8f8e31db0d9e1bd431dc8b2acead2902d7f30b9ac0bb154c4acc18fcc156ef",
                  "7b79dc6b1a4200c22f81ee974f9250345ee038b8c8365b326cb4eb43054fa956"),
        "vision": ("c672835df9bb205606ffe7ffdcd382d34879e3140ec51247a2da8dcfc0a58b03",
                   "ee94086775bbe7df78cb7dece0d4d1bb0175a18e078960ff078f76af2ecb1533"),
    }
    assert set(request_summary(image)) == {"task", "kind", "prompt_sha256", "references", "aspect_ratio", "image_size"}
    # wie de velden wel noemt maar leeg laat, stelt dezelfde vraag
    assert request_hash(dataclasses.replace(image, base_image=None, mask=None)) == request_hash(image)


def test_summary_and_hash_name_the_base_and_the_mask():
    request = _base_request()
    without = dataclasses.replace(request, base_image=None, mask=None)
    summary = request_summary(request)
    assert summary == {
        **request_summary(without),
        "base_image": {"label": "ROOM_PLATE:LIVING-ROOM-WHOLE-DAY", "sha256": request.base_image.sha256},
        "mask": {"label": "MASK", "sha256": request.mask.sha256},
    }
    canonical_json(summary)  # past in het grootboek: alleen hashes en labels, geen bytes
    # een andere plaat, een ander masker of een andere naam is een andere vraag; metadata is dat niet
    other_base = _as_input(_file(_plate().transpose(Image.Transpose.FLIP_TOP_BOTTOM)), request.base_image.label)
    other_mask = _as_input(_file(_mask(zone=(0.35, 0.2, 0.8, 0.9))), "MASK")
    renamed = dataclasses.replace(request.base_image, label="ROOM_PLATE:GARDEN-WHOLE-DAY")
    different = [without, dataclasses.replace(request, base_image=other_base),
                 dataclasses.replace(request, mask=other_mask), dataclasses.replace(request, base_image=renamed)]
    assert len({request_hash(request), *(request_hash(item) for item in different)}) == 1 + len(different)
    assert request_hash(dataclasses.replace(request, metadata={"target": "cover"})) == request_hash(request)
    # de plaat als gewone verwijzing meesturen is iets anders dan erop schilderen
    assert request_hash(dataclasses.replace(without, references=(request.base_image, request.mask))) != request_hash(request)


def test_base_and_mask_belong_together():
    good = _base_request()
    base, mask = good.base_image, good.mask
    with pytest.raises(ValueError, match="zonder masker.*alles mogen overschilderen"):
        dataclasses.replace(good, mask=None)
    with pytest.raises(ValueError, match="zonder vaste plaat"):
        dataclasses.replace(good, base_image=None)
    for name in ("base_image", "mask"):
        with pytest.raises(TypeError, match=name):
            dataclasses.replace(good, **{name: base.data})

    def refused(message, *, base=base, mask=mask, **changes):
        with pytest.raises(ValueError, match=message):
            dataclasses.replace(good, base_image=base, mask=mask, **changes)

    def picture(image, format="PNG", mime="image/png", **options):
        return _as_input(_file(image, format, **options), "X", mime)

    grey = _mask()
    refused("even groot", mask=picture(_mask((1150, 576))))
    refused("even groot", mask=picture(_mask((1152, 575))))
    for wrong in (grey.convert("RGB"), grey.convert("1"), grey.convert("LA"), grey.convert("P")):
        refused("gewone grijstinten", mask=picture(wrong))
    refused("moet een PNG zijn", mask=picture(grey, "JPEG", "image/jpeg"))
    refused("niet te lezen als PNG", mask=picture(grey, "JPEG", "image/png"))  # zegt PNG te zijn, maar is het niet
    refused("niet te lezen als PNG", mask=_as_input(b"geen beeld", "MASK"))
    refused("niet te lezen als PNG of JPEG of WEBP", base=_as_input(b"geen beeld", "ROOM_PLATE"))
    refused("niet te lezen", base=picture(_plate(), "BMP", "image/bmp"))
    # de verhouding: 2:1 mag van 1,99 tot 2,01, en hoort bij wat er gevraagd is
    refused("beeldverhouding 16:9", aspect_ratio="16:9")
    for size, fits in (((1146, 576), False), ((1147, 576), True), ((1157, 576), True), ((1158, 576), False)):
        plate, shape = picture(_plate(size)), picture(_mask(size))
        if fits:
            assert dataclasses.replace(good, base_image=plate, mask=shape).base_image is plate
        else:
            refused("beeldverhouding 2:1", base=plate, mask=shape)
    # een andere verhouding dan 2:1 kan ook, als alles bij elkaar past; een JPEG als plaat ook
    cover = dataclasses.replace(good, task="cover_art", aspect_ratio="1:1",
                                base_image=picture(_plate((640, 640)), "JPEG", "image/jpeg"), mask=picture(_mask((640, 640))))
    assert request_summary(cover)["base_image"]["sha256"] == cover.base_image.sha256


@pytest.mark.filterwarnings("ignore::PIL.Image.DecompressionBombWarning")  # Pillow waarschuwt zelf ook
def test_huge_base_is_refused_without_reading_it():
    """Alleen de kop van het bestand wordt gelezen: een plaat van miljoenen beeldpunten kost hier niets."""
    import struct
    import time
    import zlib

    def header_only(width, height, color_type):
        def chunk(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        header = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\x00")) + chunk(b"IEND", b"")

    started = time.process_time()
    # de beeldpunten ontbreken in deze bestanden: wie ze zou lezen, kreeg hier een fout
    request = _base_request(base=_as_input(header_only(3840, 1920, 2), "ROOM_PLATE"),
                            mask=_as_input(header_only(3840, 1920, 0), "MASK"))
    assert request.mask.label == "MASK"
    for size in ((14_000, 7_000), (100_000, 50_000)):
        with pytest.raises(ValueError, match="te groot"):
            _base_request(base=_as_input(header_only(*size, 2), "ROOM_PLATE"), mask=request.mask)
    assert time.process_time() - started < 1.0


def test_painter_stays_in_the_zone_but_not_exactly():
    """De nagebootste schilder houdt zich aan het masker zoals een echt beeldmodel dat doet: net niet precies.

    Daarom bewijst elke mockproductie dat het terugplakken (``engine/plates.py``) nodig is en werkt.
    """
    request = _base_request()
    context = _context(request, key="p1/scene_art/spread:3/art/0", purpose="art", role="illustrator")
    response = MockImageProvider().generate(request, context)
    assert (response.outcome, response.image_mime, response.cost_micros) == ("image", "image/png", 0)
    assert MockImageProvider().generate(request, context) == response  # dezelfde vraag, precies hetzelfde beeld
    ground, painted, mask = _pixels(request.base_image.data), _pixels(response.image), _pixels(request.mask.data)
    assert painted.shape == (576, 1152, 3)
    change = np.abs(painted - ground).max(axis=2)
    outside, soft = mask == 0, (mask > 0) & (mask < 255)

    # buiten het vlak: bijna overal een klein beetje anders, en een paar procent duidelijk
    assert (change[outside] > 0).mean() > 0.95
    assert 0.02 < (change[outside] > 24).mean() < 0.045
    # maar nergens een figuur: geen enkel blok van 48 x 48 beeldpunten buiten het vlak is voor een groot deel veranderd
    strong = np.where(mask == 0, change > 24, False)
    assert max(strong[y:y + 48, x:x + 48].mean() for y in range(0, 576, 48) for x in range(0, 1152, 48)) < 0.35
    assert change[soft].max() <= 3  # ook in de zachte rand staat niets, alleen de kleine kleurverschuiving

    # binnen het vlak staan wel figuren, helemaal in het witte deel
    white = mask == 255
    assert (change[white] > 24).mean() > 0.15
    # een andere poging of een andere plaat geeft een ander beeld
    again = MockImageProvider().generate(request, dataclasses.replace(context, attempt_no=2)).image
    assert (_pixels(again) != painted).any(axis=2)[white].mean() > 0.1
    assert Image.open(io.BytesIO(response.image)).info["mock-seed"] == f"p1/scene_art/spread:3/art/0#{request_hash(request)}#1"


def test_painter_scales_the_base_to_its_own_size():
    # een echt model geeft zijn eigen maat terug, ook als de plaat groter of kleiner is dan wat er gevraagd werd
    for size in ((2048, 1024), (640, 320)):
        request = _base_request(size=size)
        painted = _pixels(MockImageProvider().generate(request, _context(request)).image)
        assert painted.shape == (576, 1152, 3)
        expected = np.asarray(_plate(size).resize((1152, 576), Image.Resampling.LANCZOS)).astype(int)
        corner = np.abs(painted - expected)[:80]  # boven het vlak
        assert np.median(corner) <= 3


def test_paint_outside_mask_fault():
    """Het beeldmodel schildert een figuur over de rand van het vlak: na het terugplakken blijft er een halve figuur
    over (Standaard V2, vraag 16). Zonder vaste plaat kan dat niet voorkomen."""
    request = _base_request()
    context = _context(request, role="illustrator")
    faults = FaultScript([Fault("paint_outside_mask", "scene_art")])
    ground, mask = _pixels(request.base_image.data), _pixels(request.mask.data)
    outside = mask == 0
    plain = np.abs(_pixels(MockImageProvider().generate(request, context).image) - ground).max(axis=2)
    crossing_image = MockImageProvider(faults=faults).generate(request, context).image
    crossing = np.abs(_pixels(crossing_image) - ground).max(axis=2)
    assert (crossing[outside] > 24).mean() > 0.08 > 0.045 > (plain[outside] > 24).mean()
    # het figuur ligt echt over de rand: aan beide kanten van één stuk van die rand is een groot blok veranderd
    left = round(ZONE[0] * 1152)
    rows = [y for y in range(0, 576 - 48, 12)
            if (crossing[y:y + 48, left - 48:left - 4] > 24).mean() > 0.8 and (crossing[y:y + 48, left + 12:left + 48] > 24).mean() > 0.8]
    assert rows, "er loopt geen figuur over de linkerrand van het vlak"
    assert Image.open(io.BytesIO(crossing_image)).info["mock-defect"] == "paint_outside_mask"

    # zonder vaste plaat: geweigerd, niet stil overgeslagen; en zonder kosten of een tweede poging
    without = _image_request(size="1K")
    with pytest.raises(ProviderError, match="paint_outside_mask") as caught:
        MockImageProvider(faults=faults).generate(without, _context(without))
    assert (caught.value.kind, caught.value.error["status"], caught.value.possibly_paid) == ("permanent", 400, False)
    assert caught.value.error["type"] == "mock_impossible_fault" and "vaste plaat" in caught.value.error["message"]
    # ook niet via een ander defect dat er toevallig voor staat
    both = FaultScript([Fault("letters", "*"), Fault("paint_outside_mask", "*")])
    with pytest.raises(ProviderError, match="paint_outside_mask"):
        MockImageProvider(faults=both).generate(without, _context(without))


def test_every_painter_fault_with_and_without_a_base():
    plain, on_base = _image_request(aspect="2:1", size="1K"), _base_request()
    ground, mask = _pixels(on_base.base_image.data), _pixels(on_base.mask.data)
    sizes = {"wrong_aspect": IMAGE_SIZES[("4:3", "1K")], "low_resolution": (1024, 512)}  # te laag: de helft van 2K
    quiet = slice(0, round(QUIET_ZONE_V2[2] * 1152) - 1)
    for kind in (*PAINTER_FORMAT_FAULTS, *PAINTER_DEFECT_FAULTS):
        provider = MockImageProvider(faults=FaultScript([Fault(kind, "*")]))
        for request in (plain, on_base):
            if request is plain and kind == "paint_outside_mask":
                continue  # kan hier niet voorkomen (zie de test hierboven)
            data = provider.generate(request, _context(request)).image
            picture = Image.open(io.BytesIO(data))
            assert picture.size == sizes.get(kind, (1152, 576)), kind
            assert picture.info.get("mock-defect", "") == ("" if kind in sizes else kind)
            assert picture.info["mock"] == "1"
        if kind in ("busy_text_zone", "low_contrast"):
            # het tekstvlak links is bedorven, buiten het masker: dat is wat het terugplakken moet herstellen
            assert not mask[:, quiet].any()
            spoiled = np.abs(_pixels(data) - ground).max(axis=2) > 24
            assert spoiled[:, quiet].mean() > 0.35, kind
            # en alleen die linker 30 % van Standaard V2; het stuk ernaast, tot aan het masker, blijft zoals het was
            beside = slice(quiet.stop + 2, round(ZONE[0] * 1152))
            assert not mask[:, beside].any() and spoiled[:, beside].mean() < 0.06, kind
    # geen plek voor het opschrift MOCK, of niets te schilderen: een duidelijke fout, nooit een beeld zonder opschrift
    for zone, message in (((0.40, 0.4, 0.42, 0.44), "opschrift MOCK"), ((0.5, 0.5, 0.501, 0.501), "geen wit deel")):
        tiny = _base_request(mask=_as_input(_file(_mask(zone=zone, soft=3)), "MASK"))
        with pytest.raises(ProviderError, match=message) as caught:
            MockImageProvider().generate(tiny, _context(tiny))
        assert (caught.value.kind, caught.value.error["type"]) == ("permanent", "mock_cannot_paint")


#: Tekst die in geen enkele vraag kan, en wat de melding erover zegt.
BAD_TEXT = {
    "half teken": ("Mila \ud83d", "half teken"),
    "nul": ("Mila\x00", "stuurteken"),
    "wistoets": ("Mila\x7f", "stuurteken"),
    "een megabyte": ("a" * 1_000_000, "te lang"),
}


@pytest.mark.parametrize("name", list(BAD_TEXT))
def test_text_that_cannot_be_kept_is_refused_at_once(name):
    """SV1-F3: een los half teken gaf pas bij de vingerafdruk een technische fout; nu weigert elk veld het meteen."""
    bad, message = BAD_TEXT[name]
    text, image, vision = _text_request(), _image_request(), _vision_request()
    digest = "0" * 64
    places = {
        "systeemtekst": lambda: dataclasses.replace(text, system=bad),
        "taak": lambda: dataclasses.replace(text, task=bad),
        "bericht": lambda: Message("user", bad),
        "antwoord": lambda: Message("assistant", bad),
        "opdracht": lambda: dataclasses.replace(image, prompt=bad),
        "metadata": lambda: dataclasses.replace(image, metadata={"target": bad}),
        "sleutel in metadata": lambda: dataclasses.replace(text, metadata={bad: "1"}),
        "metadata van een beoordeling": lambda: dataclasses.replace(vision, metadata={"target": bad}),
        "label": lambda: _image_input(bad),
        "soort bestand": lambda: _as_input(_png(), "X", "image/" + bad),
        "context": lambda: dataclasses.replace(vision, context=bad),
        "controlevraag": lambda: VisionCheck("VS01", "1.1", bad, "reject"),
        "code van een controle": lambda: VisionCheck(bad, "1.1", "?", "reject"),
        "versie van een controle": lambda: VisionCheck("VS01", bad, "?", "reject"),
        "sleutel van een aanroep": lambda: CallContext(bad, "art", 1, "illustrator", digest),
        "doel van een aanroep": lambda: CallContext("k", bad, 1, "illustrator", digest),
        "rol van een aanroep": lambda: CallContext("k", "art", 1, bad, digest),
    }
    if name not in ("nul", "wistoets"):  # in JSON staat een stuurteken er als gewone tekens
        places["schema"] = lambda: dataclasses.replace(text, json_schema={"description": bad})
        places["sleutel in het schema"] = lambda: dataclasses.replace(text, json_schema={bad: "x"})
    for place, build in places.items():
        with pytest.raises(ValueError, match=message) as caught:
            build()
        assert type(caught.value) is ValueError, place  # niet de technische UnicodeEncodeError
        shown = str(caught.value)
        assert shown.encode("utf-8") and shown.isprintable() and len(shown) < 200, place  # de tekst zelf staat er niet in


def test_ordinary_text_still_fits():
    # witregels, tabs en regeleinden van Windows, accenten, emoji en een heel lang verhaal mogen
    story = "Mila\tkijkt.\r\nZij zegt: ‘Één boom!’ 🌳\x0bEinde.\n" * 5_000
    request = _text_request(system=story)
    assert request_hash(request) and request.system == story
    assert _image_input("CHARACTER:" + "K" * 64).label.endswith("K")
    with pytest.raises(ValueError, match="te lang"):
        _image_input("K" * 201)
    for label in ("a\nb", "a\u2028b", "a\x85b", "a\tb"):
        with pytest.raises(ValueError, match="regeleinde of ander stuurteken"):
            _image_input(label)


# ---------------------------------------------------------------------------------------------------------------
# Verdere regels
# ---------------------------------------------------------------------------------------------------------------


def test_canonical_json_same_formula_as_core():
    samples = [{"b": 1, "a": [1, 2, {"é": None}]}, "tekst", 3, [True, False], {"x": 1.5}]
    for sample in samples:
        assert canonical_json(sample) == core_canonical.canonical_json(sample)
        assert sha256_json(sample) == core_canonical.sha256_json(sample)
    assert sha256_text("é") == core_canonical.sha256_text("é")
    assert sha256_bytes(b"\x00") == core_canonical.sha256_bytes(b"\x00")


def test_types_refuse_invalid_input():
    data = _png()
    with pytest.raises(ValueError, match="klopt niet"):
        ImageInput(data=data, mime_type="image/png", label="STYLE_MASTER", sha256="0" * 64)
    with pytest.raises(ValueError):
        ImageInput(data=b"", mime_type="image/png", label="X", sha256=sha256_bytes(b""))
    with pytest.raises(ValueError):
        ImageInput(data=data, mime_type="text/plain", label="X", sha256=sha256_bytes(data))
    with pytest.raises(ValueError):
        ImageInput(data=data, mime_type="image/png", label="A\nB", sha256=sha256_bytes(data))
    assert ImageInput.from_bytes(bytearray(data), mime_type="image/png", label="X").data == data
    with pytest.raises(ValueError):
        Message("system", "x")
    with pytest.raises(ValueError):
        Message("user", "")
    with pytest.raises(ValueError):
        TextRequest(task="t", system="", messages=())
    with pytest.raises(TypeError):
        TextRequest(task="t", system="", messages=("tekst",))
    with pytest.raises(ValueError):
        TextRequest(task="", system="", messages=(Message("user", "x"),))
    with pytest.raises(ValueError):
        _text_request(max_tokens=0)
    with pytest.raises(TypeError):
        _text_request(max_tokens=True)
    with pytest.raises(ValueError):
        _text_request(effort="extreem")
    with pytest.raises(TypeError):
        _text_request(metadata={"attempt": 1})
    with pytest.raises(ValueError):
        _text_request(schema={"x": float("nan")})
    # V2-BEELD (ronde 5a): hier werd "2:1" geweigerd, omdat geen beeldmodel die verhouding kende. Volgens Standaard V2 is
    # elke dubbele pagina 2:1 en lost de adapter het bijsnijden op (ontwerp §17.6), dus nu mag het. Wat de test bewees,
    # blijft: een verhouding die niet bestaat valt op zodra de vraag wordt gemaakt, met de keuzes erbij.
    assert _image_request(aspect="2:1").aspect_ratio == "2:1"
    assert ASPECT_RATIOS == (*GOOGLE_ASPECT_RATIOS, "2:1") and "2:1" not in GOOGLE_ASPECT_RATIOS
    for aspect in ("2:2", "1:2", "", "16x9", None):
        with pytest.raises(ValueError, match="Onbekende beeldverhouding.*16:9.*2:1"):
            _image_request(aspect=aspect)
    with pytest.raises(ValueError):
        _image_request(size="3K")
    with pytest.raises(ValueError):
        _image_request(task="illustratie")
    with pytest.raises(ValueError):
        _image_request(prompt="  ")
    with pytest.raises(ValueError):
        _vision_request(task="vragen")
    with pytest.raises(ValueError):
        VisionRequest(task="image_qa", images=(), checks=(VisionCheck("VS01", "1", "?", "reject"),))
    with pytest.raises(ValueError):
        _vision_request(checks=("VS01", "VS01"))
    with pytest.raises(ValueError):
        VisionCheck("VS01", "1", "?", "fataal")
    # een kopie: wie het woordenboek daarna wijzigt, verandert de vraag niet
    metadata = {"target": "spread:1", "attempt": "1"}
    schema = {"type": "object"}
    request = _text_request(metadata=metadata, schema=schema)
    metadata["target"], schema["type"] = "cover", "array"
    assert request.metadata["target"] == "spread:1" and request.json_schema == {"type": "object"}
    # lijsten worden tuples
    assert isinstance(TextRequest(task="t", system="", messages=[Message("user", "x")]).messages, tuple)

    with pytest.raises(ValueError):
        ProviderResponse(outcome="geweldig", served_model="m")
    with pytest.raises(ValueError):
        ProviderResponse(outcome="ok", served_model="")
    with pytest.raises(ValueError):
        ProviderResponse(outcome="image", served_model="m")
    with pytest.raises(ValueError):
        ProviderResponse(outcome="ok", served_model="m", cost_micros=-1)
    with pytest.raises(TypeError):
        ProviderResponse(outcome="ok", served_model="m", possibly_paid="ja")
    assert ProviderResponse(outcome="refusal", served_model="").served_model == ""
    with pytest.raises(ValueError):
        Usage(input_tokens=-1)
    with pytest.raises(ValueError):
        CallContext("k", "p", 0, "writer", "0" * 64)
    with pytest.raises(ValueError):
        CallContext("k", "p", 1, "writer", "XYZ")
    with pytest.raises(ValueError):
        GatewayResult(ProviderResponse(outcome="ok", served_model="m"), 0, False, True, "m", "m", False, 1)
    assert set(RESPONSE_OUTCOMES) | {"error", "interrupted"} == set(taxonomy.CALL_OUTCOMES) - {""}
    assert set(PROVIDER_ERROR_KINDS) | {"interrupted"} == set(taxonomy.CALL_FAILURE_KINDS) - {""}
    assert Usage(input_tokens=3, images_out=1, raw={"a": 1}).to_dict() == {
        "input_tokens": 3, "output_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0, "images_out": 1,
        "raw": {"a": 1}}


def test_provider_error_is_clean():
    key = "sk-ant-api03-" + "Q" * 40
    google_key = "AIza" + "X" * 35
    error = ProviderError(
        "temporary",
        {"type": "overloaded_error", "status": 529, "request_id": "req_1",
         "message": f"mislukt met x-api-key: {key} en ?key={google_key} Bearer abc.def", "raw": object()},
        possibly_paid=False,
    )
    rendered = " ".join([str(error), repr(error), json.dumps(error.error)])
    assert key not in rendered and google_key not in rendered and "abc.def" not in rendered
    assert set(error.error) == {"type", "status", "message", "request_id"}  # het ruwe object valt weg
    assert error.kind == "temporary" and error.possibly_paid is False and error.served_model == ""
    copy = pickle.loads(pickle.dumps(error))
    assert (copy.kind, copy.error, copy.possibly_paid) == (error.kind, error.error, error.possibly_paid)
    assert scrub_secrets("geheim123 staat hier", ("geheim123",)) == "[sleutel verwijderd] staat hier"
    # ook in JSON- of aanhalingstekenvorm, en een tweede keer opschonen verandert niets meer
    for text in ('{"api_key": "geheim-1"}', "{'token': 'geheim-1'}", "Authorization: Bearer geheim-1",
                 "x-goog-api-key=geheim-1&b=2", error.error["message"]):
        once = scrub_secrets(text)
        assert "geheim-1" not in once and scrub_secrets(once) == once
    assert scrub_secrets("max_tokens=4096 tokens: 5 monkey=3") == "max_tokens=4096 tokens: 5 monkey=3"
    with pytest.raises(ValueError):
        ProviderError("kapot", {}, possibly_paid=False)
    with pytest.raises(TypeError):
        ProviderError("temporary", {}, possibly_paid=None)
    with pytest.raises(ValueError):
        ProviderError("temporary", {"retry_after": -1}, possibly_paid=False)
    with pytest.raises(TypeError):
        ProviderError("temporary", {"status": "503"}, possibly_paid=False)
    assert len(ProviderError("permanent", {"message": "x" * 5000}, possibly_paid=False).error["message"]) == 500


def test_openai_keys_are_scrubbed():
    """Een sleutel van OpenAI verdwijnt uit elke melding, ook als OpenAI hem zelf half afgedekt terugstuurt."""
    for key in ("sk-" + "a1B2" * 12, "sk-proj-" + "Q_7-" * 20, "sk-svcacct-" + "z" * 40, "sk-proj-********************9XyZ"):
        message = scrub_secrets(f"Incorrect API key provided: {key}. You can find your API key elsewhere.")
        assert key not in message and "sk-" not in message and "[sleutel verwijderd]" in message
        assert message.endswith("You can find your API key elsewhere.") and scrub_secrets(message) == message
        error = ProviderError("stop_and_ask_human", {"type": "invalid_api_key", "status": 401, "message": f"({key})"},
                              possibly_paid=False)
        assert key not in str(error) and key not in repr(error) and key not in json.dumps(error.error)
    # gewone woorden waar toevallig ‘sk-’ in staat, blijven heel
    for text in ("risk-averse-behaviour", "a desk-organizer-basket", "task-specific-words", "sk-kort"):
        assert scrub_secrets(text) == text


def test_vision_shape_and_vision_fail():
    request = _vision_request(checks=("VS01", "VS05", "LETTERS-01"))
    good = judge_responder(request, None)
    assert vision_shape_problems(good, request) == []
    assert vision_shape_problems({**good, "extra": 1}, request)
    assert vision_shape_problems({"results": []}, request)
    assert vision_shape_problems({"results": good["results"][:2]}, request) == ["Geen oordeel voor: LETTERS-01."]
    broken = {"results": [*good["results"], {"check_id": "VS99", "verdict": "misschien", "certainty": "zeker",
                                             "observed": 3, "image_index": 5, "kleur": "rood"}]}
    assert len(vision_shape_problems(broken, request)) == 6
    # de mock-vision zet de fout zelf in het antwoord, ook als de controle in het antwoord ontbrak
    partial = MockVisionProvider(
        responders={"image_qa": lambda request, context: {"results": [good["results"][0]]}},
        faults=FaultScript([Fault("vision_fail", "image_qa", detail="LETTERS-01")]),
    ).judge(request, _context(request))
    assert [(r["check_id"], r["verdict"]) for r in partial.data["results"]] == [("VS01", "pass"),
                                                                                ("LETTERS-01", "fail")]
    # een fout op een controle die niet gevraagd is, verandert niets
    untouched = MockVisionProvider(responders=RESPONDERS,
                                   faults=FaultScript([Fault("vision_fail", "*", detail="VS09")])).judge(
        request, _context(request))
    assert {r["verdict"] for r in untouched.data["results"]} == {"pass"}
    # een antwoord als tekst wordt gelezen; geen JSON = malformed
    as_text = MockVisionProvider(responders={"image_qa": lambda request, context: json.dumps(good)}).judge(
        request, _context(request))
    assert as_text.outcome == "ok" and as_text.data == good
    garbage = MockVisionProvider(responders={"image_qa": lambda request, context: "Alles prima!"}).judge(
        request, _context(request))
    assert garbage.outcome == "malformed"
    # tekst zonder schema blijft tekst; met schema moet het JSON zijn
    plain = MockTextProvider(model="m", responders={"story_concept": lambda request, context: "Hallo"})
    assert plain.complete(_text_request(), _context(_text_request())).text == "Hallo"
    schema_request = _text_request(schema={"type": "object"})
    assert plain.complete(schema_request, _context(schema_request)).outcome == "malformed"
    # de vingerafdruk in de context moet bij de vraag horen
    with pytest.raises(ValueError, match="andere vraag"):
        plain.complete(_text_request(), _context(schema_request))
    with pytest.raises(TypeError):
        plain.complete(_image_request(), _context(_image_request()))


def test_image_provider_labels_and_masters():
    for target, label in (("spread:3", "spread 3"), ("cover", "kaft"), ("ref:CHILD-MAIN", "ref CHILD-MAIN"),
                          ("", "scene_art")):
        assert scope_label(_image_request(metadata={"target": target})) == label
    master = _image_request(task="mock_master", size="1K", metadata={"target": "ref:MOCK-VIS-S01"})
    painted = Image.open(io.BytesIO(MockImageProvider().generate(master, _context(master)).image))
    assert painted.info["mock-mark"] == "MOCK – geen echte master"
    assert painted.info["mock-label"] == "ref MOCK-VIS-S01"
    reference = _image_request(task="reference_art", aspect="1:1", size="1K", metadata={"target": "ref:CHILD-MAIN"})
    spec = paint_spec_for(reference, _context(reference))
    assert spec.ivory_zone is None and spec.mark == "MOCK – geen echte illustratie"
    # een maat die het beeldmodel niet kent: een permanente fout, zoals bij een echte API
    unknown = _image_request(aspect="9:16", size="4K")
    with pytest.raises(ProviderError) as caught:
        MockImageProvider().generate(unknown, _context(unknown))
    assert caught.value.kind == "permanent" and caught.value.error["status"] == 400


def test_responder_faults_channel():
    request = _text_request()
    assert responder_faults(request) == ()
    for bad in ("kapot", json.dumps({"kind": "x"}), json.dumps([{"kind": "temporary", "detail": ""}])):
        with pytest.raises(ValueError):
            responder_faults(dataclasses.replace(request, metadata={FAULTS_METADATA_KEY: bad}))
    # de doorgegeven fout verandert de vingerafdruk niet
    seen = []

    def remember(request, context):
        seen.append((request.metadata.get(FAULTS_METADATA_KEY), request_hash(request), context.request_hash))
        return {}

    MockTextProvider(model="m", responders={"story_concept": remember},
                     faults=FaultScript([Fault("theme_doubt", "story_concept")])).complete(request, _context(request))
    assert seen[0][0] is not None and seen[0][1] == seen[0][2] == request_hash(request)


def test_protocols_and_lazy_responders():
    assert isinstance(MockTextProvider(model="m", responders={}), base.TextProvider)
    assert isinstance(MockImageProvider(), base.ImageProvider)
    assert isinstance(MockVisionProvider(responders={}), base.VisionProvider)
    assert not isinstance(MockImageProvider(), base.TextProvider)

    class Lazy(dict):
        """Zoals de engine responders pas bij gebruik laadt; een ontbrekende module geeft een LookupError."""

        def __getitem__(self, task):
            raise LookupError(f"De responder voor '{task}' bestaat nog niet.")

        def get(self, task, default=None):
            return self[task]

    provider = MockTextProvider(model="m", responders=Lazy(story_concept="kinderboek.engine.story:mock_concept"))
    with pytest.raises(LookupError, match="bestaat nog niet"):
        provider.complete(_text_request(), _context(_text_request()))
    with pytest.raises(ValueError):
        MockTextProvider(model=" ", responders={})
    with pytest.raises(ValueError):
        MockImageProvider(simulated_cost_micros=-5)
    with pytest.raises(TypeError):
        MockImageProvider(faults=[Fault("temporary", "*")])
    assert "MOCK" in repr(MockImageProvider())


def test_services_import_only_stdlib_and_pillow():
    """Ontwerp §1.2: services importeert alleen de standaardbibliotheek, Pillow en zichzelf (ook niet lui)."""
    import sys

    allowed_roots = set(sys.stdlib_module_names) | {"PIL", "kinderboek"}
    for path in sorted(SERVICES_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module or ""]
            for name in names:
                assert name.split(".")[0] in allowed_roots, f"{path.name} importeert {name}"
                if name.startswith("kinderboek"):
                    assert name == "kinderboek.services" or name.startswith("kinderboek.services."), (
                        f"{path.name} importeert {name}")
