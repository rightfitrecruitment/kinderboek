"""De gedeelde typen van de providerlaag: vragen, antwoorden, fouten en de vingerafdruk van een vraag.

Alles in ``kinderboek.services`` gebruikt alleen de standaardbibliotheek en Pillow; nooit core, engine,
orchestrator of lab (ontwerp §1.2). Daarom staat canoniek JSON hier nog een keer, met precies dezelfde formule
als ``core/canonical.py`` (ontwerp §4.1); een test vergelijkt de twee.

Een vraag aan een model is een ``TextRequest`` (schrijven, beoordelen), een ``ImageRequest`` (een illustratie) of
een ``VisionRequest`` (beelden laten beoordelen). ``request_hash`` is de vingerafdruk van wat er gevraagd wordt,
zonder model, aanbieder, transportinstellingen en ``metadata``: dezelfde vraag aan een ander model heeft dezelfde
vingerafdruk (zo herkent het grootboek een eerder geweigerde vraag). ``request_summary`` is wat het grootboek over
een vraag bewaart: alleen hashes en tellingen, nooit de beelden zelf.

Een beeldvraag kan een vaste plaat meekrijgen (``base_image``) met een masker dat zegt waar het model mag schilderen
(``mask``; ontwerp §17.6). Die twee horen bij elkaar en staan alleen in de vingerafdruk en de samenvatting als ze er
zijn: een vraag zonder vaste plaat houdt precies de vingerafdruk die ze altijd had.

Elk type controleert zijn eigen invoer bij het aanmaken (``ValueError``/``TypeError`` met een Nederlandse melding):
een fout in een vraag hoort op te vallen voordat er iets wordt verstuurd. Dat geldt ook voor tekst die niet te bewaren
is (een half teken) of die nooit bedoeld kan zijn (een onzichtbaar stuurteken, een half miljoen tekens).
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from PIL import Image

# ---------------------------------------------------------------------------------------------------------------
# Canoniek JSON en hashes (dezelfde formule als core/canonical.py)
# ---------------------------------------------------------------------------------------------------------------


def canonical_json(value: Any) -> str:
    """Eén vaste tekstvorm van een JSON-waarde: gesorteerde sleutels, geen spaties, geen NaN of oneindig."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def sha256_text(text: str) -> str:
    """sha256 over de UTF-8-bytes van een tekst: 64 kleine hexadecimale tekens."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    """sha256 over bytes: 64 kleine hexadecimale tekens."""
    return hashlib.sha256(data).hexdigest()


def sha256_json(value: Any) -> str:
    """sha256 over de canonieke tekstvorm van een JSON-waarde."""
    return sha256_text(canonical_json(value))


def _json_copy(value: Any, what: str) -> Any:
    """Een eigen kopie als gewoon JSON (dict/list/str/getal/bool/None); weigert wat geen JSON is."""
    try:
        return json.loads(canonical_json(value))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{what} is geen geldige JSON-waarde (geen NaN, oneindig of ander objecttype).") from exc


_HEX64 = re.compile(r"[0-9a-f]{64}")

# ---------------------------------------------------------------------------------------------------------------
# Vaste woordenlijsten van de providerlaag
# ---------------------------------------------------------------------------------------------------------------

#: De soorten taak van een beeldvraag (ontwerp §4.5).
IMAGE_TASKS: tuple[str, ...] = ("scene_art", "cover_art", "reference_art", "mock_master")
#: De soorten taak van een beoordeling van beelden (ontwerp §4.5).
VISION_TASKS: tuple[str, ...] = ("image_qa", "comparative_qa", "integral_qa", "reference_qa")
#: De beeldverhoudingen die de Google-API zelf kent (spec 04 §2.3, VERIFIED). 2:1 zit er niet bij: de adapter van
#: Google vraagt voor een plaat van 2:1 dus 16:9 en snijdt boven en onder bij (ontwerp §17.6; de adapter is van SV2).
GOOGLE_ASPECT_RATIOS: tuple[str, ...] = (
    "1:1", "1:4", "4:1", "1:8", "8:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9",
)
#: De beeldverhoudingen van een beeldvraag: die van Google plus 2:1, de vaste maat van een dubbele pagina (Standaard V2,
#: ontwerp §17.6). Kent een aanbieder een verhouding niet, dan lost zijn adapter dat op, nooit de vraag.
ASPECT_RATIOS: tuple[str, ...] = (*GOOGLE_ASPECT_RATIOS, "2:1")
#: De formaten van een beeld (spec 04 §2.3).
IMAGE_SIZE_NAMES: tuple[str, ...] = ("1K", "2K", "4K", "8K")
#: Hoe hard het model mag nadenken (spec 04 §3.1); leeg = de instelling van de adapter per soort taak.
EFFORT_LEVELS: tuple[str, ...] = ("", "low", "medium", "high", "xhigh", "max")
#: Wie een bericht schrijft.
MESSAGE_ROLES: tuple[str, ...] = ("user", "assistant")
#: De ernst van een visuele controle als hij faalt (gelijk aan ``taxonomy.QA_SEVERITIES``).
VISION_SEVERITIES: tuple[str, ...] = ("critical", "reject", "signal")
#: De uitkomsten die een provider kan teruggeven (zonder fout). ``ok`` en ``image`` zijn geslaagd.
RESPONSE_OUTCOMES: tuple[str, ...] = (
    "ok", "image", "refusal", "blocked", "no_image", "truncated", "malformed", "unexpected",
)
#: De soorten storing van een ``ProviderError`` (spec 04 §5; ``taxonomy.CALL_FAILURE_KINDS`` zonder '' en
#: 'interrupted', die zet alleen de engine).
PROVIDER_ERROR_KINDS: tuple[str, ...] = (
    "temporary", "temporary_not_sent", "temporary_outcome_unknown", "stop_and_ask_human", "permanent",
)
#: Het antwoord van een beoordeling van beelden (ontwerp §4.5): per controle een oordeel.
VISION_VERDICTS: tuple[str, ...] = ("pass", "fail", "not_executable")
VISION_CERTAINTIES: tuple[str, ...] = ("low", "medium", "high")


#: Zo lang mag één tekst in een vraag hooguit zijn (tekens). Een heel prentenboek met alle regels erbij blijft daar ver
#: onder: is een tekst langer, dan gaat er iets mis en zou het versturen alleen geld kosten.
MAX_REQUEST_CHARS = 500_000
#: Zo lang mag het label van een beeld hooguit zijn (rol plus sleutel; een sleutel is hooguit 64 tekens).
MAX_LABEL_CHARS = 200
#: Stuurtekens die nooit bij een tekst horen. Een tab, een regeleinde en de zachte regel van een tekstverwerker mogen.
_CONTROL = re.compile("[\x00-\x08\x0e-\x1f\x7f]")
#: Voor een label strenger: dat is één regel, dus ook geen enkel soort regeleinde.
_LABEL_CONTROL = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029]")


def _require_text(value: Any, what: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{what} moet tekst zijn.")
    if not allow_empty and not value.strip():
        raise ValueError(f"{what} mag niet leeg zijn.")
    return value


def _check_characters(text: str, what: str) -> None:
    """Weiger tekst die niet te bewaren is of nooit bedoeld kan zijn (``ValueError``).

    Een half teken (een los surrogaat, bijvoorbeeld van een afgekapte emoji) is geen geldige UTF-8: zonder deze controle
    loopt pas het maken van de vingerafdruk vast, met een technische fout (bevinding SV1-F3). De melding toont de tekst
    zelf niet: die is niet af te drukken.
    """
    if len(text) > MAX_REQUEST_CHARS:
        raise ValueError(f"{what} is te lang: {len(text)} tekens (hooguit {MAX_REQUEST_CHARS}).")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError(f"{what} bevat een half teken (bijvoorbeeld van een afgekapte emoji); zo'n tekst kan niet "
                         "worden bewaard of verstuurd.") from None
    if _CONTROL.search(text):
        raise ValueError(f"{what} bevat een onzichtbaar stuurteken dat niet in een tekst hoort.")


def _request_text(value: Any, what: str, *, allow_empty: bool = False) -> str:
    """Een tekst in een vraag of een aanroep: tekst, niet leeg (tenzij dat mag) en met alleen tekens die kunnen."""
    _require_text(value, what, allow_empty=allow_empty)
    _check_characters(value, what)
    return value


def _require_int(value: Any, what: str, *, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{what} moet een heel getal zijn.")
    if value < minimum:
        raise ValueError(f"{what} moet minstens {minimum} zijn.")
    return value


def _require_bool(value: Any, what: str) -> bool:
    if not isinstance(value, bool):
        raise TypeError(f"{what} moet waar of onwaar zijn (bool).")
    return value


def _tuple_of(value: Any, kind: type, what: str) -> tuple:
    if isinstance(value, (str, bytes, Mapping)) or not hasattr(value, "__iter__"):
        raise TypeError(f"{what} moet een reeks zijn.")
    items = tuple(value)
    for item in items:
        if not isinstance(item, kind):
            raise TypeError(f"{what} mag alleen {kind.__name__} bevatten.")
    return items


def _metadata(value: Any) -> dict[str, str]:
    if not isinstance(value, Mapping):
        raise TypeError("metadata moet een woordenboek van tekst naar tekst zijn.")
    copy: dict[str, str] = {}
    for key, item in value.items():
        if not isinstance(key, str) or not isinstance(item, str):
            raise TypeError("metadata mag alleen tekst als sleutel en als waarde bevatten.")
        _check_characters(key, "Een sleutel in metadata")
        _check_characters(item, "Een waarde in metadata")
        copy[key] = item
    return copy


def _set(instance: Any, name: str, value: Any) -> None:
    object.__setattr__(instance, name, value)


# ---------------------------------------------------------------------------------------------------------------
# De vragen
# ---------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ImageInput:
    """Een beeld dat meegaat in een vraag. ``sha256`` is de hash van ``data`` en wordt nagerekend."""

    data: bytes
    mime_type: str
    label: str  # PROMPT_REFERENCE_ROLES + sleutel, bijv. "STYLE_MASTER", "CHARACTER:CHILD-MAIN"
    sha256: str

    def __post_init__(self) -> None:
        if isinstance(self.data, (bytearray, memoryview)):
            _set(self, "data", bytes(self.data))
        if not isinstance(self.data, bytes) or not self.data:
            raise ValueError("Een beeld in een vraag moet bytes bevatten en mag niet leeg zijn.")
        if not isinstance(self.mime_type, str) or not self.mime_type.startswith("image/"):
            raise ValueError("Het MIME-type van een beeld moet met 'image/' beginnen.")
        _check_characters(self.mime_type, "Het MIME-type van een beeld")
        label = _require_text(self.label, "Het label van een beeld")
        if len(label) > MAX_LABEL_CHARS:
            raise ValueError(f"Het label van een beeld is te lang: {len(label)} tekens (hooguit {MAX_LABEL_CHARS}).")
        if _LABEL_CONTROL.search(label):
            raise ValueError("Het label van een beeld mag geen regeleinde of ander stuurteken bevatten.")
        _check_characters(label, "Het label van een beeld")
        if not isinstance(self.sha256, str) or not _HEX64.fullmatch(self.sha256):
            raise ValueError("De sha256 van een beeld moet 64 kleine hexadecimale tekens zijn.")
        if sha256_bytes(self.data) != self.sha256:
            raise ValueError(f"De sha256 van beeld '{label}' klopt niet met de bytes.")

    @classmethod
    def from_bytes(cls, data: bytes, *, mime_type: str, label: str) -> ImageInput:
        """Maak een ``ImageInput`` en reken de sha256 zelf uit."""
        return cls(data=bytes(data), mime_type=mime_type, label=label, sha256=sha256_bytes(bytes(data)))


@dataclass(frozen=True)
class Message:
    """Eén bericht in een gesprek met een taalmodel."""

    role: str  # "user" | "assistant"
    text: str
    images: tuple[ImageInput, ...] = ()

    def __post_init__(self) -> None:
        if self.role not in MESSAGE_ROLES:
            raise ValueError("De rol van een bericht moet 'user' of 'assistant' zijn.")
        _request_text(self.text, "De tekst van een bericht", allow_empty=True)
        _set(self, "images", _tuple_of(self.images, ImageInput, "De beelden van een bericht"))
        if not self.text and not self.images:
            raise ValueError("Een bericht heeft tekst of een beeld nodig.")


@dataclass(frozen=True)
class TextRequest:
    """Een vraag aan een taalmodel. ``task`` kiest de mock-responder (ontwerp §4.8)."""

    task: str  # sleutel van MOCK_RESPONDERS (§4.8)
    system: str
    messages: tuple[Message, ...]
    json_schema: dict | None = None
    max_tokens: int = 4096
    effort: str = ""
    metadata: Mapping[str, str] = field(default_factory=dict)  # o.a. "target", "attempt"; niet in request_hash

    def __post_init__(self) -> None:
        _request_text(self.task, "De taak van een tekstvraag")
        _request_text(self.system, "De systeemtekst", allow_empty=True)
        messages = _tuple_of(self.messages, Message, "De berichten van een tekstvraag")
        if not messages:
            raise ValueError("Een tekstvraag heeft minstens één bericht nodig.")
        _set(self, "messages", messages)
        if self.json_schema is not None:
            if not isinstance(self.json_schema, Mapping):
                raise TypeError("json_schema moet een woordenboek zijn (of None).")
            schema = _json_copy(dict(self.json_schema), "json_schema")
            _check_characters(canonical_json(schema), "json_schema")
            _set(self, "json_schema", schema)
        _require_int(self.max_tokens, "max_tokens", minimum=1)
        if self.effort not in EFFORT_LEVELS:
            raise ValueError("effort moet leeg zijn of een van: low, medium, high, xhigh, max.")
        _set(self, "metadata", _metadata(self.metadata))


#: Zoveel mag de vorm van de vaste plaat afwijken van de gevraagde beeldverhouding (bij 2:1 dus 1,99 tot 2,01).
_RATIO_TOLERANCE = 0.005
#: Zoveel beeldpunten mag een vaste plaat hooguit hebben (de grootste maat van een beeldmodel is er 67 miljoen).
_MAX_BASE_PIXELS = 89_000_000
_READ_ERRORS = (OSError, SyntaxError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning)


def _picture_header(picture: ImageInput, what: str, formats: tuple[str, ...]) -> tuple[str, tuple[int, int]]:
    """De soort pixels en de maat van een beeld, uit de kop van het bestand (de pixels zelf worden niet gelezen)."""
    try:
        with Image.open(io.BytesIO(picture.data), formats=formats) as opened:
            mode, size = opened.mode, opened.size
    except _READ_ERRORS:
        raise ValueError(f"{what} is niet te lezen als {' of '.join(formats)}: het bestand is beschadigd, te groot of "
                         "van een ander soort.") from None
    if size[0] * size[1] > _MAX_BASE_PIXELS:
        raise ValueError(f"{what} is te groot: {size[0]} x {size[1]} beeldpunten.")
    return mode, size


def _check_base_and_mask(base_image: Any, mask: Any, aspect_ratio: str) -> None:
    """Een vaste plaat en haar masker horen bij elkaar, zijn even groot en hebben de gevraagde verhouding."""
    for value, what in ((base_image, "base_image"), (mask, "mask")):
        if value is not None and not isinstance(value, ImageInput):
            raise TypeError(f"{what} moet een ImageInput zijn (of None).")
    if base_image is None and mask is None:
        return
    if base_image is None:
        raise ValueError("Een masker zonder vaste plaat (base_image) kan niet: er is niets om te laten staan.")
    if mask is None:
        raise ValueError("Een vaste plaat zonder masker (mask) kan niet: dan zou het model alles mogen overschilderen.")
    _, size = _picture_header(base_image, "De vaste plaat (base_image)", ("PNG", "JPEG", "WEBP"))
    if mask.mime_type != "image/png":
        raise ValueError("Het masker (mask) moet een PNG zijn (MIME-type image/png).")
    mode, mask_size = _picture_header(mask, "Het masker (mask)", ("PNG",))
    if mode != "L":
        raise ValueError("Het masker (mask) moet een PNG in gewone grijstinten zijn: wit = mag beschilderd worden.")
    if mask_size != size:
        raise ValueError(f"Het masker is {mask_size[0]} x {mask_size[1]} beeldpunten, de vaste plaat "
                         f"{size[0]} x {size[1]}; ze moeten even groot zijn.")
    wide, high = (int(part) for part in aspect_ratio.split(":"))
    if abs(size[0] * high - size[1] * wide) > _RATIO_TOLERANCE * size[1] * wide:
        raise ValueError(f"De vaste plaat ({size[0]} x {size[1]}) heeft niet de gevraagde beeldverhouding "
                         f"{aspect_ratio}.")


@dataclass(frozen=True)
class ImageRequest:
    """Een vraag om één illustratie. De tekst komt nooit in het beeld: die zet de opmaak er later op.

    Met ``base_image`` en ``mask`` schildert het model alleen in het witte deel van het masker, op de vaste plaat
    (ontwerp §17.6). Ze gaan altijd samen: een vergeten masker mag nooit de hele kamer laten overschilderen. De adapter
    zet het masker om naar wat zijn aanbieder wil; ``engine/plates.py`` legt daarna alles buiten het vlak terug.
    """

    task: str  # "scene_art" | "cover_art" | "reference_art" | "mock_master"
    prompt: str
    references: tuple[ImageInput, ...] = ()
    aspect_ratio: str = "16:9"
    image_size: str = "4K"
    metadata: Mapping[str, str] = field(default_factory=dict)
    base_image: ImageInput | None = None  # de vaste plaat die blijft staan (§17.6)
    mask: ImageInput | None = None  # grijstinten-PNG, even groot als base_image: wit = mag beschilderd worden

    def __post_init__(self) -> None:
        if self.task not in IMAGE_TASKS:
            raise ValueError("De taak van een beeldvraag moet een van zijn: " + ", ".join(IMAGE_TASKS) + ".")
        _request_text(self.prompt, "De beeldopdracht")
        _set(self, "references", _tuple_of(self.references, ImageInput, "De referentiebeelden"))
        if self.aspect_ratio not in ASPECT_RATIOS:
            raise ValueError("Onbekende beeldverhouding. Kies uit: " + ", ".join(ASPECT_RATIOS) + ".")
        if self.image_size not in IMAGE_SIZE_NAMES:
            raise ValueError("Het beeldformaat moet een van zijn: " + ", ".join(IMAGE_SIZE_NAMES) + ".")
        _set(self, "metadata", _metadata(self.metadata))
        _check_base_and_mask(self.base_image, self.mask, self.aspect_ratio)


@dataclass(frozen=True)
class VisionCheck:
    """Eén controle die een model op een beeld uitvoert, met de ernst als hij faalt."""

    check_id: str
    version: str
    question: str
    severity_on_fail: str  # critical | reject | signal

    def __post_init__(self) -> None:
        _request_text(self.check_id, "De code van een controle")
        _request_text(self.version, "De versie van een controle")
        _request_text(self.question, "De vraag van een controle")
        if self.severity_on_fail not in VISION_SEVERITIES:
            raise ValueError("De ernst van een controle moet critical, reject of signal zijn.")


@dataclass(frozen=True)
class VisionRequest:
    """Een vraag om beelden te beoordelen: per controle een oordeel (vorm: ``vision_shape_problems``)."""

    task: str  # "image_qa" | "comparative_qa" | "integral_qa" | "reference_qa"
    images: tuple[ImageInput, ...]
    checks: tuple[VisionCheck, ...]
    context: str = ""
    metadata: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.task not in VISION_TASKS:
            raise ValueError("De taak van een beoordeling moet een van zijn: " + ", ".join(VISION_TASKS) + ".")
        images = _tuple_of(self.images, ImageInput, "De te beoordelen beelden")
        if not images:
            raise ValueError("Een beoordeling heeft minstens één beeld nodig.")
        _set(self, "images", images)
        checks = _tuple_of(self.checks, VisionCheck, "De controles")
        if not checks:
            raise ValueError("Een beoordeling heeft minstens één controle nodig.")
        ids = [check.check_id for check in checks]
        if len(set(ids)) != len(ids):
            raise ValueError("Elke controle mag maar één keer in een beoordeling staan.")
        _set(self, "checks", checks)
        _request_text(self.context, "De context van een beoordeling", allow_empty=True)
        _set(self, "metadata", _metadata(self.metadata))


AnyRequest = TextRequest | ImageRequest | VisionRequest

# ---------------------------------------------------------------------------------------------------------------
# Antwoorden en context van een aanroep
# ---------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Usage:
    """Het verbruik van één aanroep, zoals de provider het meldt (gesimuleerd bij een mock)."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    images_out: int = 0
    raw: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens", "images_out"):
            _require_int(getattr(self, name), name, minimum=0)
        if not isinstance(self.raw, Mapping):
            raise TypeError("usage.raw moet een woordenboek zijn.")
        _set(self, "raw", _json_copy(dict(self.raw), "usage.raw"))

    def to_dict(self) -> dict:
        """De vorm van ``provider_calls.usage`` (ontwerp §2.2)."""
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cache_read_tokens": self.cache_read_tokens,
            "cache_write_tokens": self.cache_write_tokens,
            "images_out": self.images_out,
            "raw": dict(self.raw),
        }


@dataclass(frozen=True)
class ProviderResponse:
    """Wat er van een provider terugkwam. Alleen ``ok`` en ``image`` zijn bruikbaar."""

    outcome: str  # ok | image | refusal | blocked | no_image | truncated | malformed | unexpected
    served_model: str
    text: str = ""
    data: Any = None
    image: bytes | None = None
    image_mime: str = ""
    stop_reason: str = ""
    stop_detail: str = ""
    provider_request_id: str = ""
    provider_response_id: str = ""
    usage: Usage = field(default_factory=Usage)
    sdk_retries: int = 0
    model_stage: str = ""
    retirement_time: str = ""
    sdk: str = ""
    cost_micros: int | None = None
    possibly_paid: bool = False

    def __post_init__(self) -> None:
        if self.outcome not in RESPONSE_OUTCOMES:
            raise ValueError("Onbekende uitkomst van een provider: " + str(self.outcome))
        _require_text(self.served_model, "served_model", allow_empty=self.outcome not in ("ok", "image"))
        for name in ("text", "image_mime", "stop_reason", "stop_detail", "provider_request_id",
                     "provider_response_id", "model_stage", "retirement_time", "sdk"):
            _require_text(getattr(self, name), name, allow_empty=True)
        if self.data is not None:
            _set(self, "data", _json_copy(self.data, "data"))
        if self.image is not None:
            if isinstance(self.image, (bytearray, memoryview)):
                _set(self, "image", bytes(self.image))
            if not isinstance(self.image, bytes) or not self.image:
                raise ValueError("Een beeld in een antwoord moet uit bytes bestaan en mag niet leeg zijn.")
        if self.outcome == "image" and (self.image is None or not self.image_mime):
            raise ValueError("Een antwoord met uitkomst 'image' heeft een beeld en een MIME-type nodig.")
        if not isinstance(self.usage, Usage):
            raise TypeError("usage moet een Usage zijn.")
        _require_int(self.sdk_retries, "sdk_retries", minimum=0)
        if self.cost_micros is not None:
            _require_int(self.cost_micros, "cost_micros", minimum=0)
        _require_bool(self.possibly_paid, "possibly_paid")


@dataclass(frozen=True)
class CallContext:
    """Wat een provider over de aanroep weet: sleutel, doel, poging, rol en de vingerafdruk van de vraag."""

    idempotency_key: str
    purpose: str
    attempt_no: int
    role: str
    request_hash: str  # request_hash(request); de mock neemt hem op in de seed (§8.3)

    def __post_init__(self) -> None:
        _request_text(self.idempotency_key, "idempotency_key")
        _request_text(self.purpose, "purpose")
        _require_int(self.attempt_no, "attempt_no", minimum=1)
        _request_text(self.role, "role")
        if not isinstance(self.request_hash, str) or not _HEX64.fullmatch(self.request_hash):
            raise ValueError("request_hash moet 64 kleine hexadecimale tekens zijn.")


@dataclass(frozen=True)
class GatewayResult:
    """Wat een stap van de gateway terugkrijgt (ook van de nep-gateway ``testing.ScriptedGateway``)."""

    response: ProviderResponse
    call_id: int
    reused: bool
    is_mock: bool
    requested_model: str
    served_model: str
    fallback_used: bool
    attempt_no: int

    def __post_init__(self) -> None:
        if not isinstance(self.response, ProviderResponse):
            raise TypeError("response moet een ProviderResponse zijn.")
        _require_int(self.call_id, "call_id", minimum=1)
        _require_bool(self.reused, "reused")
        _require_bool(self.is_mock, "is_mock")
        _require_text(self.requested_model, "requested_model")
        _require_text(self.served_model, "served_model", allow_empty=True)
        _require_bool(self.fallback_used, "fallback_used")
        _require_int(self.attempt_no, "attempt_no", minimum=1)


# ---------------------------------------------------------------------------------------------------------------
# Fouten van een provider
# ---------------------------------------------------------------------------------------------------------------

SECRET_PLACEHOLDER = "[sleutel verwijderd]"
_NOT_DONE = r"(?!\[sleutel verwijderd\])"  # een al weggehaalde sleutel niet nog eens (zo blijft het herhaalbaar)
_SECRET_PATTERNS = (
    re.compile(r"sk-ant-[A-Za-z0-9_\-]+"),  # sleutels van Anthropic
    re.compile(r"AIza[0-9A-Za-z_\-]{8,}"),  # sleutels van Google
    re.compile(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9_\-*]{8,}"),  # sleutels van OpenAI, ook half afgedekt met sterretjes
    re.compile(
        r"(?i)\b(x-api-key|x-goog-api-key|api[_-]?key|authorization|access[_-]?token|token|key)"
        r"([\"']?\s*[:=]\s*[\"']?)" + _NOT_DONE + r"(bearer\s+)?" + _NOT_DONE + r"[^\s&,;\"']+"
    ),
    re.compile(r"(?i)\bbearer\s+" + _NOT_DONE + r"[^\s&,;\"']+"),
)
#: Zo lang mag de melding van een fout hooguit zijn (de rest valt weg).
MAX_ERROR_MESSAGE = 500


def scrub_secrets(text: str, secrets: tuple[str, ...] = ()) -> str:
    """Haal alles wat op een sleutel lijkt uit een tekst (en elke meegegeven geheime waarde letterlijk).

    Voor meldingen van providers: een adapter geeft zijn eigen sleutel mee in ``secrets``, zodat die ook
    verdwijnt als hij in een onverwachte vorm in een foutmelding staat (spec 04 §5.7).
    """
    if not isinstance(text, str):
        text = str(text)
    for secret in secrets:
        if isinstance(secret, str) and len(secret) >= 4:
            text = text.replace(secret, SECRET_PLACEHOLDER)
    for pattern in _SECRET_PATTERNS:
        if pattern.groups >= 2:
            text = pattern.sub(lambda match: match.group(1) + match.group(2) + SECRET_PLACEHOLDER, text)
        else:
            text = pattern.sub(SECRET_PLACEHOLDER, text)
    return text


def _clean_error(error: Mapping[str, Any]) -> dict:
    if not isinstance(error, Mapping):
        raise TypeError("De fout van een provider moet een woordenboek zijn.")
    status = error.get("status")
    if isinstance(status, bool) or (status is not None and not isinstance(status, int)):
        raise TypeError("status van een fout moet een heel getal of None zijn.")
    cleaned: dict[str, Any] = {
        "type": scrub_secrets(str(error.get("type") or ""))[:120],
        "status": status,
        "message": scrub_secrets(str(error.get("message") or ""))[:MAX_ERROR_MESSAGE],
        "request_id": scrub_secrets(str(error.get("request_id") or ""))[:120],
    }
    retry_after = error.get("retry_after")
    if retry_after is not None:
        if isinstance(retry_after, bool) or not isinstance(retry_after, (int, float)) or not math.isfinite(
            retry_after
        ) or retry_after < 0:
            raise ValueError("retry_after moet een getal van 0 of meer seconden zijn.")
        cleaned["retry_after"] = float(retry_after)
    return cleaned


def _rebuild_provider_error(kind: str, error: dict, possibly_paid: bool, served_model: str) -> ProviderError:
    return ProviderError(kind, error, possibly_paid=possibly_paid, served_model=served_model)


class ProviderError(Exception):
    """Een aanroep mislukte zonder bruikbaar antwoord; ``kind`` zegt wat de gateway ermee mag (spec 04 §5).

    ``error`` is opgeschoond: alleen ``type``, ``status``, ``message`` en ``request_id`` (en eventueel
    ``retry_after`` in seconden, bij een limiet), nooit het ruwe foutobject en nooit een sleutel.
    """

    def __init__(self, kind: str, error: Mapping[str, Any], *, possibly_paid: bool, served_model: str = "") -> None:
        if kind not in PROVIDER_ERROR_KINDS:
            raise ValueError("Onbekende soort storing: " + str(kind))
        _require_bool(possibly_paid, "possibly_paid")
        _require_text(served_model, "served_model", allow_empty=True)
        self.kind = kind
        self.error = _clean_error(error)
        self.possibly_paid = possibly_paid
        self.served_model = served_model
        status = self.error["status"]
        summary = f"{kind}: {self.error['type'] or 'fout'}"
        if status is not None:
            summary += f" (status {status})"
        if self.error["message"]:
            summary += f" - {self.error['message']}"
        super().__init__(summary)

    def __reduce__(self):  # zodat de fout ook over procesgrenzen heen te kopiëren is
        return (_rebuild_provider_error, (self.kind, dict(self.error), self.possibly_paid, self.served_model))


# ---------------------------------------------------------------------------------------------------------------
# Het invoerblok van een mock-responder
# ---------------------------------------------------------------------------------------------------------------

INPUT_START = "<<<INVOER>>>"
INPUT_END = "<<<EINDE INVOER>>>"


def encode_input(data: Any) -> str:
    """Het invoerblok voor het laatste bericht: begin, canoniek JSON op één regel, einde."""
    try:
        body = canonical_json(data)
    except (TypeError, ValueError) as exc:
        raise ValueError("De invoer is geen geldige JSON-waarde.") from exc
    return INPUT_START + "\n" + body + "\n" + INPUT_END


def _reject_constant(name: str) -> Any:
    raise ValueError(f"De invoer bevat {name}; dat is geen geldig JSON-getal.")


def decode_input(text: str) -> Any:
    """Lees het laatste invoerblok uit een tekst (zoals ``encode_input`` het schreef).

    ``ValueError`` als er geen volledig blok is of als het laatste blok geen geldig JSON bevat. Alleen hele
    regels tellen als begin of einde, dus tekens binnen het JSON zelf kunnen geen blok nabootsen.
    """
    if not isinstance(text, str):
        raise TypeError("decode_input verwacht tekst.")
    lines = [line[:-1] if line.endswith("\r") else line for line in text.split("\n")]
    for end in range(len(lines) - 1, -1, -1):
        if lines[end] != INPUT_END:
            continue
        for start in range(end - 1, -1, -1):
            if lines[start] == INPUT_START:
                body = "\n".join(lines[start + 1:end])
                try:
                    return json.loads(body, parse_constant=_reject_constant)
                except json.JSONDecodeError as exc:
                    raise ValueError("Het laatste invoerblok bevat geen geldig JSON.") from exc
            if lines[start] == INPUT_END:
                break
        break
    raise ValueError(f"Geen invoerblok gevonden ({INPUT_START} ... {INPUT_END}).")


# ---------------------------------------------------------------------------------------------------------------
# Samenvatting en vingerafdruk van een vraag
# ---------------------------------------------------------------------------------------------------------------


def _image_refs(images: tuple[ImageInput, ...]) -> list[dict[str, str]]:
    return [{"label": image.label, "sha256": image.sha256} for image in images]


def _base_refs(request: ImageRequest) -> dict[str, dict[str, str]]:
    """``base_image`` en ``mask`` voor de samenvatting en de vingerafdruk; leeg als ze er niet zijn, zodat een vraag
    zonder vaste plaat precies dezelfde samenvatting en vingerafdruk houdt als altijd."""
    if request.base_image is None or request.mask is None:
        return {}
    base, mask = _image_refs((request.base_image, request.mask))
    return {"base_image": base, "mask": mask}


def request_summary(request: TextRequest | ImageRequest | VisionRequest) -> dict:
    """Wat het grootboek over een vraag bewaart (ontwerp §2.2): hashes, tellingen en instellingen, geen bytes.

    De rol (``role``) zet de gateway erbij; die hoort niet bij de vraag zelf.
    """
    if isinstance(request, TextRequest):
        summary: dict[str, Any] = {
            "task": request.task,
            "kind": "text",
            "system_sha256": sha256_text(request.system),
            "messages": [
                {
                    "role": message.role,
                    "text_sha256": sha256_text(message.text),
                    "chars": len(message.text),
                    "images": [image.sha256 for image in message.images],
                }
                for message in request.messages
            ],
            "max_tokens": request.max_tokens,
        }
        if request.json_schema is not None:
            summary["json_schema_sha256"] = sha256_json(request.json_schema)
        return summary
    if isinstance(request, ImageRequest):
        return {
            "task": request.task,
            "kind": "image",
            "prompt_sha256": sha256_text(request.prompt),
            "references": _image_refs(request.references),
            "aspect_ratio": request.aspect_ratio,
            "image_size": request.image_size,
            **_base_refs(request),
        }
    if isinstance(request, VisionRequest):
        return {
            "task": request.task,
            "kind": "vision",
            "images": _image_refs(request.images),
            "checks": [check.check_id for check in request.checks],
            "context_sha256": sha256_text(request.context),
        }
    raise TypeError("request_summary verwacht een TextRequest, ImageRequest of VisionRequest.")


def request_hash(request: TextRequest | ImageRequest | VisionRequest) -> str:
    """De vingerafdruk van wat er gevraagd wordt.

    Zonder model, aanbieder, ``max_tokens``, ``effort`` en ``metadata``; over de originele beelden (hun sha256 en
    label), niet over een verkleinde kopie die een adapter verstuurt.
    """
    if isinstance(request, TextRequest):
        content: dict[str, Any] = {
            "kind": "text",
            "task": request.task,
            "system": request.system,
            "messages": [
                {"role": message.role, "text": message.text, "images": _image_refs(message.images)}
                for message in request.messages
            ],
            "json_schema": request.json_schema,
        }
    elif isinstance(request, ImageRequest):
        content = {
            "kind": "image",
            "task": request.task,
            "prompt": request.prompt,
            "references": _image_refs(request.references),
            "aspect_ratio": request.aspect_ratio,
            "image_size": request.image_size,
            **_base_refs(request),
        }
    elif isinstance(request, VisionRequest):
        content = {
            "kind": "vision",
            "task": request.task,
            "images": _image_refs(request.images),
            "checks": [
                {
                    "check_id": check.check_id,
                    "version": check.version,
                    "question": check.question,
                    "severity_on_fail": check.severity_on_fail,
                }
                for check in request.checks
            ],
            "context": request.context,
        }
    else:
        raise TypeError("request_hash verwacht een TextRequest, ImageRequest of VisionRequest.")
    return sha256_json(content)


def request_kind(request: TextRequest | ImageRequest | VisionRequest) -> str:
    """``text``, ``image`` of ``vision`` (de waarde van ``provider_calls.kind``)."""
    if isinstance(request, TextRequest):
        return "text"
    if isinstance(request, ImageRequest):
        return "image"
    if isinstance(request, VisionRequest):
        return "vision"
    raise TypeError("Onbekende soort vraag.")


# ---------------------------------------------------------------------------------------------------------------
# De vorm van een beoordeling van beelden
# ---------------------------------------------------------------------------------------------------------------

_RESULT_KEYS = frozenset({"check_id", "verdict", "certainty", "observed", "region", "reason", "image_index"})


def vision_shape_problems(data: Any, request: VisionRequest) -> list[str]:
    """Wat er niet klopt aan de vorm van een beoordeling (ontwerp §4.5); leeg = de vorm klopt.

    Vorm: ``{"results": [{"check_id", "verdict", "certainty", "observed", "region"?, "reason"?,
    "image_index"?}]}``. Elke gevraagde controle krijgt minstens één oordeel; een onbekende controle of
    sleutel, een ander oordeel dan ``pass``/``fail``/``not_executable`` of een andere zekerheid dan
    ``low``/``medium``/``high`` is een fout in de vorm (de gateway rekent dat als ``malformed``).
    """
    if not isinstance(request, VisionRequest):
        raise TypeError("vision_shape_problems verwacht een VisionRequest.")
    if not isinstance(data, Mapping) or set(data) != {"results"}:
        return ["Het antwoord moet precies één sleutel 'results' hebben."]
    results = data["results"]
    if not isinstance(results, list) or not results:
        return ["'results' moet een niet-lege lijst zijn."]
    asked = [check.check_id for check in request.checks]
    problems: list[str] = []
    seen: set[str] = set()
    for number, result in enumerate(results, start=1):
        where = f"oordeel {number}"
        if not isinstance(result, Mapping):
            problems.append(f"{where} is geen object.")
            continue
        unknown = sorted(set(result) - _RESULT_KEYS)
        if unknown:
            problems.append(f"{where} heeft onbekende sleutels: {', '.join(unknown)}.")
        check_id = result.get("check_id")
        if check_id not in asked:
            problems.append(f"{where} noemt een controle die niet gevraagd is.")
        else:
            seen.add(check_id)
        if result.get("verdict") not in VISION_VERDICTS:
            problems.append(f"{where}: 'verdict' moet pass, fail of not_executable zijn.")
        if result.get("certainty") not in VISION_CERTAINTIES:
            problems.append(f"{where}: 'certainty' moet low, medium of high zijn.")
        if not isinstance(result.get("observed"), str):
            problems.append(f"{where}: 'observed' moet tekst zijn.")
        if "region" in result and not isinstance(result["region"], Mapping):
            problems.append(f"{where}: 'region' moet een object zijn.")
        if "reason" in result and not isinstance(result["reason"], str):
            problems.append(f"{where}: 'reason' moet tekst zijn.")
        if "image_index" in result:
            index = result["image_index"]
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(request.images):
                problems.append(f"{where}: 'image_index' wijst niet naar een meegestuurd beeld.")
    missing = [check_id for check_id in asked if check_id not in seen]
    if missing:
        problems.append("Geen oordeel voor: " + ", ".join(missing) + ".")
    return problems
