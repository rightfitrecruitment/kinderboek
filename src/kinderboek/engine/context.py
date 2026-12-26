"""De context van een stap van de productie-engine (ontwerp §4.6).

Alles wat een stap van de keten nodig heeft om te lezen, te rekenen en vast te leggen, staat in één
bevroren object: ``StepContext``. Een stap (een ``StepDefinition``) heeft twee functies:

- ``inputs(ctx)``: alleen lezen. Geeft de invoer als ``InputRef``'s; daaruit volgt de vingerafdruk
  (``input_fingerprint``). Gelijke vingerafdruk = de vorige uitvoering wordt hergebruikt (§6.2).
- ``run(ctx)``: doet het werk binnen een lopende uitvoering (``ctx.run_id``) en geeft een ``StepResult``.

Verder staan hier de instellingen van een productie (``JobConfig`` met per rol een ``RoleConfig``), de
scopes van stappen (``scene:<id>``, ``cover``, ``ref:<SLEUTEL>``, ``review:<id>``), het protocol van de
gateway en de fouten die de gateway geeft (``GatewayError`` en subklassen). Zo kan elk stappakket bouwen
en testen zonder de gateway (EF) of de runner (O1).

Lagen (§1.2): de engine leest en schrijft alleen via ``Backend`` (geen SQL hier). Typen uit core, services
en standards staan onder ``TYPE_CHECKING``; tijdens het draaien gebruikt deze module uit core alleen de
woordenlijsten (``taxonomy``), de vaste schrijfwijze van JSON (``canonical``) en de fouten (``errors``).
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, fields
from typing import TYPE_CHECKING, Any, Protocol

from kinderboek.core import taxonomy
from kinderboek.core.canonical import canonical_json, sha256_json
from kinderboek.core.errors import KinderboekError, ValidationError

if TYPE_CHECKING:
    from kinderboek.core import Backend
    from kinderboek.core.artifacts import ArtifactRecord
    from kinderboek.core.models import ImageRecord
    from kinderboek.engine.standards import StandardSet
    from kinderboek.services.types import GatewayResult, ImageRequest, TextRequest, VisionRequest

#: De rollen van een productie, elk met een eigen model (ontwerp §4.6).
ROLES = ("writer", "editor", "storyboard", "illustrator", "vision")

#: De diensten die een rol kan gebruiken. ``mock`` is de nepdienst van een proefproductie.
_PROVIDERS = ("mock", "anthropic", "google", "openai")
#: Alleen de illustrator kan deze dienst kiezen (ontwerp §17.1 en §17.6): daar komt alleen beeld vandaan.
_IMAGE_ONLY_PROVIDERS = ("openai",)
#: Deze dienst kwam er in ronde 5a bij. Instellingen van een oudere productie noemen haar niet in ``temporary_retries``;
#: zij laden ongewijzigd, zolang geen rol de dienst gebruikt.
_PROVIDERS_ADDED_LATER = ("openai",)

#: De standaardmodellen van een echte productie (open beslissing O-5). Voor de illustrator kiest de eigenaar na de
#: proefplaat tussen Google en OpenAI; tot dan blijft het Google (ontwerp §17.6).
_LIVE_ROLES: dict[str, tuple[str, str]] = {
    "writer": ("anthropic", "claude-opus-5-5"),
    "editor": ("anthropic", "claude-opus-5-5"),
    "storyboard": ("anthropic", "claude-opus-5-5"),
    "illustrator": ("google", "gemini-nano-banana-3"),
    "vision": ("anthropic", "claude-opus-5-5"),
}

#: De nepmodellen van een proefproductie. De namen van schilder en beoordelaar zijn die van de mockproviders
#: (§4.5: ``mock-painter-1``, ``mock-vision-1``); de andere drie zijn herkenbaar als nep.
_MOCK_ROLES: dict[str, str] = {
    "writer": "mock-writer-1",
    "editor": "mock-editor-1",
    "storyboard": "mock-storyboard-1",
    "illustrator": "mock-painter-1",
    "vision": "mock-vision-1",
}

#: Beeldinstellingen van de illustrator (O-20, O-24): 4K in 2:1, de vaste maat van een dubbele pagina (Standaard V2,
#: ontwerp §17.6). De scenario's kiezen zelf 2K; een oudere productie houdt haar eigen 16:9.
_ILLUSTRATOR_IMAGE = {"image_size": "4K", "aspect_ratio": "2:1"}

_BOOK_KEYS = ("page_target", "product_id", "language")
_MASTER_KEYS = ("style_master", "layout_master")
_MOCK_KEYS = ("faults", "seed", "simulated_cost_micros")
_STANDARD_PIN_KEYS = ("version", "sha256")

#: Delen van de instellingen die nooit in een vingerafdruk tellen (§6.2): budget en plafonds, de goedkeurder
#: en wat alleen het transport regelt (storingen, herhalingen, wachttijden, gesimuleerde kosten).
_NOT_IN_FINGERPRINT: dict[str, str] = {
    "step_caps_micros": "een plafond van de kosten",
    "attempt_caps_micros": "een plafond van de kosten",
    "provisional_standards_accepted_by": "de goedkeurder",
    "temporary_retries": "transport (herhalingen bij een storing)",
    "retry_wait_seconds": "transport (wachten bij een storing)",
    "mock.faults": "transport (gescripte storingen)",
    "mock.simulated_cost_micros": "de gesimuleerde kosten",
}
#: Het prijsplafond van een rol (O-12) telt ook nooit mee.
_PRICE_CAP_PART = "max_price_micros"

#: Per stap de soorten scope (dezelfde regel als de CHECK op ``production_steps``, migratie 0006).
_STEP_SCOPE_KINDS: dict[str, tuple[str, ...]] = {
    "references": ("", "ref"),
    "prompt_compile": ("scene", "cover"),
    "scene_art": ("scene", "cover"),
    "feedback": ("review",),
}

_SCOPE_RE = re.compile(r"(?:(?P<cover>cover)|(?P<kind>scene|review):(?P<id>[1-9][0-9]*)|ref:(?P<key>[A-Z][A-Z0-9-]{0,63}))?")
_REF_KEY_RE = re.compile(r"[A-Z][A-Z0-9-]{0,63}")
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
_INPUT_KIND_RE = re.compile(r"[a-z][a-z0-9_]{0,63}")
_SLOT_RE = re.compile(r"P[0-9]{2}")
_IMAGE_SIZE_RE = re.compile(r"[1-9][0-9]*K")
_ASPECT_RATIO_RE = re.compile(r"[1-9][0-9]*:[1-9][0-9]*")

#: De uitkomsten van een stap en de overgangen van de productie die een stap mag vragen.
_RESULT_STATUSES = ("succeeded", "waiting_input", "blocked")
_JOB_TRANSITIONS = ("", "awaiting_human_review", "completed")
#: Waarom een mens moet beslissen, als een stap dat zelf vaststelt (de andere oorzaken geeft de gateway).
_STEP_NEEDS_HUMAN_CAUSES = ("stop_human", "theme_doubt")
#: Het grootste id dat de database kan bewaren.
_MAX_ID = 2**63 - 1


# ----------------------------------------------------------------------------
# Instellingen van een productie
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class RoleConfig:
    """Het model van één rol. Een reservemodel staat standaard uit (O-6)."""

    provider: str  # "mock" | "anthropic" | "google" | "openai"
    model: str
    fallback_provider: str = ""
    fallback_model: str = ""
    max_tokens: int = 4096
    effort: str = ""
    image_size: str = ""  # alleen illustrator: bijvoorbeeld "4K"
    aspect_ratio: str = ""  # alleen illustrator: bijvoorbeeld "2:1"
    max_price_micros: int | None = None  # alleen live (O-12); telt nooit mee in config_part

    def __post_init__(self) -> None:
        if not isinstance(self.provider, str) or self.provider not in _PROVIDERS:
            raise ValidationError(f"Onbekende dienst voor een rol: {self.provider!r}. Kies uit: {', '.join(_PROVIDERS)}.")
        _require_name(self.model, "Het model van een rol")
        if not isinstance(self.fallback_provider, str) or not isinstance(self.fallback_model, str):
            raise ValidationError("Dienst en model van het reservemodel zijn tekst (leeg = geen reservemodel).")
        if bool(self.fallback_provider) != bool(self.fallback_model):
            raise ValidationError("Een reservemodel heeft een dienst én een model, of geen van beide.")
        if self.fallback_provider:
            if self.fallback_provider not in _PROVIDERS:
                raise ValidationError(f"Onbekende dienst voor het reservemodel: {self.fallback_provider!r}.")
            _require_name(self.fallback_model, "Het reservemodel")
            if (self.fallback_provider, self.fallback_model) == (self.provider, self.model):
                raise ValidationError("Het reservemodel moet een ander model zijn dan het gewone model.")
        _require_int(self.max_tokens, "max_tokens van een rol", minimum=1)
        if not isinstance(self.effort, str):
            raise ValidationError("effort van een rol is tekst (leeg = de standaard van het model).")
        if not _storable_text(self.effort):
            raise ValidationError(
                f"effort van een rol bevat een teken dat niet kan worden opgeslagen: {self.effort!r}."
            )
        if not isinstance(self.image_size, str) or (self.image_size and not _IMAGE_SIZE_RE.fullmatch(self.image_size)):
            raise ValidationError(f"Ongeldige beeldgrootte: {self.image_size!r} (bijvoorbeeld '4K' of '2K').")
        if not isinstance(self.aspect_ratio, str) or (
            self.aspect_ratio and not _ASPECT_RATIO_RE.fullmatch(self.aspect_ratio)
        ):
            raise ValidationError(f"Ongeldige beeldverhouding: {self.aspect_ratio!r} (bijvoorbeeld '2:1').")
        if self.max_price_micros is not None:
            _require_int(self.max_price_micros, "max_price_micros van een rol", minimum=0)


@dataclass(frozen=True)
class JobConfig:
    """De instellingen van een productie (``production_job_configs.config`` = ``to_dict()``, zonder budget).

    Een proefproductie (``mock``) gebruikt alleen nepdiensten, een echte (``live``) geen enkele: dat ligt vast
    bij het begin en de database bewaakt het ook bij elke aanroep. Lijsten en tabellen worden bij het maken
    gekopieerd, zodat een latere wijziging van het origineel deze instellingen niet verandert.
    """

    mode: str  # mock | live
    roles: Mapping[str, RoleConfig]
    step_caps_micros: Mapping[str, int] = field(default_factory=dict)  # step_key -> plafond, alle scopes samen
    attempt_caps_micros: Mapping[str, int] = field(default_factory=dict)  # rol -> plafond per vraag
    keep_image_on_slot_change: tuple[str, ...] = ("P01",)  # §5.4, O-22
    max_image_attempts: int = 3
    max_manuscript_versions: int = 3  # eerste versie + 2 revisies
    failed_output_attempts: int = 3
    max_comparative_rounds: int = 2
    temporary_retries: Mapping[str, int] = field(
        default_factory=lambda: {"google": 2, "openai": 2, "anthropic": 0, "mock": 2}
    )
    retry_wait_seconds: tuple[float, float] = (1.0, 60.0)
    book: Mapping[str, Any] = field(
        default_factory=lambda: {"page_target": 24, "product_id": "boek_hc_21x21", "language": "nl"}
    )
    standards: Mapping[str, Mapping[str, str]] = field(default_factory=dict)  # key -> {"version", "sha256"}
    engine_version: int = 0  # engine.ENGINE_VERSION bij het aanmaken
    masters: Mapping[str, str] = field(default_factory=lambda: {"style_master": "VIS-S02", "layout_master": "VIS-L02"})
    provisional_standards_accepted_by: str = ""  # alleen live: een mens aanvaardt voorlopige standaarden
    mock: Mapping[str, Any] = field(
        default_factory=lambda: {"faults": [], "seed": "dear-chapter", "simulated_cost_micros": 0}
    )

    def __post_init__(self) -> None:
        _check_mode(self.mode)
        assign = object.__setattr__  # bevroren dataclass: alleen hier, bij het maken, de kopieën vastleggen
        assign(self, "roles", _check_roles(self.roles, self.mode))
        assign(self, "step_caps_micros", _check_caps(self.step_caps_micros, taxonomy.STEP_KEYS, "step_caps_micros"))
        assign(self, "attempt_caps_micros", _check_caps(self.attempt_caps_micros, ROLES, "attempt_caps_micros"))
        assign(self, "keep_image_on_slot_change", _check_slots(self.keep_image_on_slot_change))
        for name in ("max_image_attempts", "max_manuscript_versions", "failed_output_attempts", "max_comparative_rounds"):
            _require_int(getattr(self, name), name, minimum=1)
        assign(self, "temporary_retries", _check_retries(self.temporary_retries, self.roles))
        assign(self, "retry_wait_seconds", _check_wait(self.retry_wait_seconds))
        assign(self, "book", _check_book(self.book))
        assign(self, "standards", _check_standards(self.standards))
        _require_int(self.engine_version, "engine_version", minimum=0)
        assign(self, "masters", _check_masters(self.masters))
        _check_accepted_by(self.provisional_standards_accepted_by)
        assign(self, "mock", _check_mock(self.mock, self.mode))

    def to_dict(self) -> dict:
        """De instellingen als JSON-object (zonder budget; dat staat in ``production_job_configs.budget_micros``)."""
        return {
            "mode": self.mode,
            "roles": {
                role: {item.name: getattr(config, item.name) for item in fields(RoleConfig)}
                for role, config in self.roles.items()
            },
            "step_caps_micros": dict(self.step_caps_micros),
            "attempt_caps_micros": dict(self.attempt_caps_micros),
            "keep_image_on_slot_change": list(self.keep_image_on_slot_change),
            "max_image_attempts": self.max_image_attempts,
            "max_manuscript_versions": self.max_manuscript_versions,
            "failed_output_attempts": self.failed_output_attempts,
            "max_comparative_rounds": self.max_comparative_rounds,
            "temporary_retries": dict(self.temporary_retries),
            "retry_wait_seconds": list(self.retry_wait_seconds),
            "book": _json_copy(self.book),
            "standards": {key: dict(pin) for key, pin in self.standards.items()},
            "engine_version": self.engine_version,
            "masters": dict(self.masters),
            "provisional_standards_accepted_by": self.provisional_standards_accepted_by,
            "mock": _json_copy(self.mock),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> JobConfig:
        """Instellingen uit hun JSON-vorm. ``ValidationError`` bij een onbekende sleutel, een ontbrekende rol,
        een nepdienst in een echte productie of een echte dienst in een proefproductie, en bij elke andere
        waarde die niet past. Ontbreekt een sleutel met een standaard, dan geldt die standaard."""
        if not isinstance(data, Mapping):
            raise ValidationError("De instellingen van een productie zijn een JSON-object.")
        known = {item.name for item in fields(cls)}
        unknown = sorted(str(key) for key in data if key not in known)
        if unknown:
            raise ValidationError(f"Onbekende sleutel in de instellingen van een productie: {', '.join(unknown)}.")
        for required in ("mode", "roles"):
            if required not in data:
                raise ValidationError(f"De instellingen van een productie missen {required!r}.")
        values = dict(data)
        values["roles"] = _roles_from_dict(data["roles"])
        for name in ("keep_image_on_slot_change", "retry_wait_seconds"):
            if name in values and isinstance(values[name], list):
                values[name] = tuple(values[name])
        return cls(**values)

    @classmethod
    def default(cls, mode: str, *, standards: Mapping[str, Mapping[str, str]], engine_version: int) -> JobConfig:
        """De standaardinstellingen (open beslissingen O-1 tot O-6): echt = de modellen van O-5, nep = de
        mockmodellen. ``standards`` zijn de gepinde standaarden (``engine.standards.default_pins()``)."""
        _check_mode(mode)
        roles: dict[str, RoleConfig] = {}
        for role in ROLES:
            image = _ILLUSTRATOR_IMAGE if role == "illustrator" else {}
            if mode == "mock":
                roles[role] = RoleConfig(provider="mock", model=_MOCK_ROLES[role], **image)
            else:
                provider, model = _LIVE_ROLES[role]
                roles[role] = RoleConfig(provider=provider, model=model, **image)
        return cls(mode=mode, roles=roles, standards=standards, engine_version=engine_version)


# ----------------------------------------------------------------------------
# Invoer en vingerafdruk
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class InputRef:
    """Eén stuk invoer van een stap. ``id`` is alleen herkomst; de vingerafdruk gebruikt het niet.

    ``kind`` is een korte sleutel (kleine letters, cijfers en '_'), bijvoorbeeld ``submission``, ``artifact``,
    ``scene_version``, ``image``, ``standard``, ``config`` of ``engine``; ``ref`` zegt welk deel
    (bijvoorbeeld ``manuscript_lock``, ``scene:12`` of ``roles.writer``).
    """

    kind: str
    ref: str
    id: int | None
    sha256: str

    def __post_init__(self) -> None:
        if not isinstance(self.kind, str) or not _INPUT_KIND_RE.fullmatch(self.kind):
            raise ValidationError(
                f"Ongeldige soort invoer: {self.kind!r} (kleine letters, cijfers en '_', hooguit 64 tekens)."
            )
        if not isinstance(self.ref, str):
            raise ValidationError(f"De verwijzing van een invoer is tekst, niet {self.ref!r}.")
        if not _storable_text(self.ref):
            # Een half teken gaf pas in input_fingerprint een UnicodeEncodeError (controle-CTX, F6).
            raise ValidationError(
                f"De verwijzing van een invoer bevat een teken dat niet kan worden opgeslagen (een half teken, "
                f"bijvoorbeeld van een afgekapte emoji): {self.ref!r}."
            )
        if self.id is not None:
            _require_id(self.id, "Het id van een invoer")
        if not isinstance(self.sha256, str) or not _SHA256_RE.fullmatch(self.sha256):
            raise ValidationError(
                f"De sha256 van een invoer is 64 kleine hexadecimale tekens, niet {self.sha256!r}."
            )

    def as_list(self) -> list:
        """``[kind, ref, id, sha256]``: de vorm van ``step_runs.inputs`` en ``artifacts.sources``."""
        return [self.kind, self.ref, self.id, self.sha256]


def config_part(config: JobConfig, *paths: str) -> InputRef:
    """De invoer "deze delen van de instellingen": de sha256 van alleen die delen.

    Een pad is een sleutel of een pad met punten (``"roles.writer"``, ``"mock.seed"``, ``"book"``). Budget,
    plafonds, de goedkeurder, ``max_price_micros`` en wat alleen het transport regelt (storingen, herhalingen,
    wachttijden, gesimuleerde kosten) tellen nooit mee: vraagt een pad zo'n deel, dan volgt een
    ``ValidationError``; zit het in een groter deel (een hele rol, ``mock``), dan valt het daaruit weg.
    """
    if not isinstance(config, JobConfig):
        raise ValidationError("config_part vraagt de instellingen van een productie (JobConfig).")
    if not paths:
        raise ValidationError("Noem minstens één deel van de instellingen (bijvoorbeeld 'roles.writer').")
    data = _content_of_config(config)
    parts: dict[str, Any] = {}
    for path in paths:
        if not isinstance(path, str) or not path or any(not segment for segment in path.split(".")):
            raise ValidationError(f"Ongeldig deel van de instellingen: {path!r}.")
        reason = _excluded_reason(path)
        if reason:
            raise ValidationError(
                f"{path!r} telt nooit mee in de invoer van een stap ({reason}); zo maakt een andere waarde geen "
                "stap verouderd (ontwerp §6.2)."
            )
        value: Any = data
        for segment in path.split("."):
            if not isinstance(value, dict) or segment not in value:
                raise ValidationError(f"Onbekend deel van de instellingen: {path!r}.")
            value = value[segment]
        parts[path] = value
    names = sorted(parts)
    return InputRef("config", ",".join(names), None, sha256_json({name: parts[name] for name in names}))


def input_fingerprint(refs: Sequence[InputRef], *, step_key: str, scope: str, handler_version: str) -> str:
    """De vingerafdruk van een uitvoering (§6.2): dezelfde inhoud geeft dezelfde vingerafdruk.

    ``sha256_json({"step", "scope", "handler", "inputs": gesorteerd [kind, ref, sha256]})``: de volgorde van
    de invoer en de id's tellen niet; een nieuwe versie met dezelfde inhoud geeft dus dezelfde vingerafdruk.
    """
    _check_step(step_key, scope)
    _require_name(handler_version, "De versie van een stap (handler_version)")
    if isinstance(refs, str | bytes) or not isinstance(refs, Sequence):
        raise ValidationError("De invoer van een stap is een lijst van InputRef's.")
    for ref in refs:
        if not isinstance(ref, InputRef):
            raise ValidationError(f"De invoer van een stap bestaat uit InputRef's, niet uit {ref!r}.")
    inputs = sorted([ref.kind, ref.ref, ref.sha256] for ref in refs)
    return sha256_json({"step": step_key, "scope": scope, "handler": handler_version, "inputs": inputs})


# ----------------------------------------------------------------------------
# Scopes
# ----------------------------------------------------------------------------


def scope_kind(scope: str) -> str:
    """De soort van een scope van een stap: ``''``, ``'scene'``, ``'cover'``, ``'ref'`` of ``'review'``.

    Een ongeldige scope geeft een ``ValidationError`` (dezelfde regel als de CHECK op ``production_steps``).
    """
    match = _SCOPE_RE.fullmatch(scope) if isinstance(scope, str) else None
    if match is None:
        raise ValidationError(
            f"Ongeldige scope van een stap: {scope!r}. Toegestaan: '' (het hele boek), 'cover', 'scene:<id>', "
            "'ref:<SLEUTEL>' of 'review:<id>'."
        )
    if match.group("cover"):
        return "cover"
    if match.group("kind"):
        if int(match.group("id")) > _MAX_ID:
            raise ValidationError(f"Ongeldige scope van een stap: {scope!r} (het id is te groot).")
        return match.group("kind")
    if match.group("key"):
        return "ref"
    return ""


def scene_scope(scene_id: int) -> str:
    """``"scene:<id>"`` voor een scène."""
    return f"scene:{_require_id(scene_id, 'Het id van een scène')}"


def ref_scope(ref_key: str) -> str:
    """``"ref:<KEY>"``; de sleutel begint met een hoofdletter, daarna hoofdletters, cijfers en '-' (≤ 64)."""
    if not isinstance(ref_key, str) or not _REF_KEY_RE.fullmatch(ref_key):
        raise ValidationError(
            f"Ongeldige sleutel van een referentie: {ref_key!r}. Een sleutel begint met een hoofdletter, daarna "
            "hoofdletters, cijfers en '-', hooguit 64 tekens (bijvoorbeeld 'CHILD-MAIN')."
        )
    return f"ref:{ref_key}"


def review_scope(book_review_id: int) -> str:
    """``"review:<id>"`` voor een beoordeling van het boek."""
    return f"review:{_require_id(book_review_id, 'Het id van een beoordeling')}"


# ----------------------------------------------------------------------------
# De gateway en zijn fouten
# ----------------------------------------------------------------------------


class Gateway(Protocol):
    """Wat een stap gebruikt om een model aan te roepen; de echte gateway (EF) houdt het grootboek bij.

    ``purpose`` en ``sequence`` maken de sleutel van de vraag: een stap die dezelfde vraag bewust opnieuw stelt
    (een nieuwe beeldpoging), geeft een ander ``sequence``.
    """

    def text(self, request: TextRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult: ...

    def image(self, request: ImageRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult: ...

    def vision(self, request: VisionRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult: ...


class GatewayError(KinderboekError):
    """De gateway kan of mag de aanroep niet doen. De runner zet de productie op ``blocked`` met
    ``block_reason`` (een sleutel van ``JOB_STATUS_REASONS['blocked']``) en, bij ``needs_human_decision``,
    ``cause`` in ``status_detail``. Deze basisklasse zelf betekent een interne fout."""

    block_reason: str = "internal_error"
    cause: str = ""

    def __init__(self, message: str, *, call_id: int | None = None, detail: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.call_id = call_id
        self.detail = dict(detail or {})


class BudgetExceeded(GatewayError):
    """Het budget van de productie of het project, of een plafond, is op (``detail['limit']`` zegt welk)."""

    block_reason = "budget_exceeded"


class PaidCallsDisabled(GatewayError):
    block_reason = "paid_calls_disabled"


class CredentialsMissing(GatewayError):
    block_reason = "credentials_missing"


class PriceUnknown(GatewayError):
    block_reason = "needs_human_decision"
    cause = "price_unknown"


class ProvisionalStandards(GatewayError):
    """Live met voorlopige standaarden die een mens nog niet heeft aanvaard."""

    block_reason = "needs_human_decision"
    cause = "provisional_standards"


class ProviderUnavailable(GatewayError):
    block_reason = "provider_unavailable"


class ProviderRejected(GatewayError):
    block_reason = "provider_rejected"


class ProviderNeedsHuman(GatewayError):
    block_reason = "provider_needs_human"


# ----------------------------------------------------------------------------
# Context, uitkomst en definitie van een stap
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class StepContext:
    """Alles wat een stap nodig heeft. ``run_id`` is ``None`` tijdens ``inputs()``; dan kan er niets worden
    vastgelegd. ``gateway`` is alleen bruikbaar in ``run()``."""

    backend: Backend
    job_id: int
    project_id: int
    step_key: str
    scope: str
    run_id: int | None
    config: JobConfig
    job_config_id: int
    gateway: Gateway
    standards: StandardSet
    actor: str
    is_mock: bool
    now: Callable[[], str]

    def __post_init__(self) -> None:
        _check_step(self.step_key, self.scope)
        _require_id(self.job_id, "Het nummer van de productie")
        _require_id(self.project_id, "Het projectnummer")
        _require_id(self.job_config_id, "Het nummer van de instellingen")
        if self.run_id is not None:
            _require_id(self.run_id, "Het nummer van de uitvoering")
        if not isinstance(self.config, JobConfig):
            raise ValidationError("De context van een stap vraagt de instellingen als JobConfig.")
        if not isinstance(self.is_mock, bool) or self.is_mock != (self.config.mode == "mock"):
            raise ValidationError(
                "is_mock van de context volgt de soort productie: True bij een proefproductie, False bij een echte."
            )

    def artifact(self, kind: str, scope: str = "") -> ArtifactRecord | None:
        """De nieuwste versie van een document van dit project (of ``None``)."""
        return self.backend.artifacts.latest(self.project_id, kind, scope)

    def save_artifact(
        self,
        kind: str,
        content: dict,
        *,
        basis: str,
        scope: str | None = None,
        sources: Sequence[InputRef] = (),
    ) -> ArtifactRecord:
        """Leg een document vast binnen deze uitvoering: met de productie, de uitvoering, nep/echt en de naam
        van de runner van deze context. ``scope`` ``None`` = de scope van de stap."""
        if self.run_id is None:
            raise ValidationError(
                "Een stap legt alleen in run() iets vast, binnen een lopende uitvoering; inputs() leest alleen."
            )
        refs = list(sources)
        for ref in refs:
            if not isinstance(ref, InputRef):
                raise ValidationError(f"De bronnen van een document zijn InputRef's, niet {ref!r}.")
        return self.backend.artifacts.save(
            self.project_id,
            kind,
            content,
            basis=basis,
            is_mock=self.is_mock,
            scope=self.scope if scope is None else scope,
            sources=[ref.as_list() for ref in refs],
            job_id=self.job_id,
            step_run_id=self.run_id,
            actor=self.actor,
        )

    def find_image_for_call(self, call_id: int) -> ImageRecord | None:
        """Het beeld dat al bij deze aanroep is geïmporteerd (``generation_settings['call_id']``), niet
        gearchiveerd; bij meer dan één het oudste. Zo geeft een hergebruikt antwoord het bestaande beeld terug."""
        wanted = str(_require_id(call_id, "Het nummer van een aanroep"))
        matches = [
            image
            for image in self.backend.images.list(self.project_id)
            if image.generation_settings.get("call_id") == wanted
        ]
        return min(matches, key=lambda image: image.id) if matches else None

    def target(self) -> str:
        """Het doel van deze stap voor metadata en meldingen: ``"spread:<n>"`` (de positie van de scène),
        ``"cover"``, ``"ref:<KEY>"`` of ``""``."""
        kind = scope_kind(self.scope)
        if kind == "scene":
            scene = self.backend.scenes.get(int(self.scope.removeprefix("scene:")))
            return f"spread:{scene.position}"
        if kind in ("cover", "ref"):
            return self.scope
        return ""


@dataclass(frozen=True)
class StepResult:
    """De uitkomst van ``run()``. De runner legt hem in één transactie vast (C1 ``complete_run``)."""

    status: str  # succeeded | waiting_input | blocked
    outputs: Mapping[str, Any] = field(default_factory=dict)
    reason: str = ""  # JOB_STATUS_REASONS bij waiting_input (needs_input) of blocked
    message: str = ""  # Nederlands, voor status_detail
    detail: Mapping[str, Any] = field(default_factory=dict)  # bij needs_human_decision altijd met "cause"
    new_steps: tuple[tuple[str, str], ...] = ()
    stale: tuple[tuple[str, str], ...] = ()
    skipped: tuple[tuple[str, str], ...] = ()
    job_transition: str = ""  # "" | "awaiting_human_review" | "completed"

    def __post_init__(self) -> None:
        if not isinstance(self.status, str) or self.status not in _RESULT_STATUSES:
            raise ValidationError(f"Onbekende uitkomst van een stap: {self.status!r}. Kies uit: {', '.join(_RESULT_STATUSES)}.")
        if not isinstance(self.message, str):
            raise ValidationError("De melding van een stap is tekst.")
        if not _storable_text(self.message):
            raise ValidationError(
                f"De melding van een stap bevat een teken dat niet kan worden opgeslagen: {self.message!r}."
            )
        object.__setattr__(self, "outputs", _json_mapping(self.outputs, "De uitvoer van een stap"))
        object.__setattr__(self, "detail", _json_mapping(self.detail, "De toelichting van een stap"))
        self._check_reason()
        for name in ("new_steps", "stale", "skipped"):
            object.__setattr__(self, name, _step_pairs(getattr(self, name), name))
        if not isinstance(self.job_transition, str) or self.job_transition not in _JOB_TRANSITIONS:
            raise ValidationError(f"Een stap kan de productie niet naar {self.job_transition!r} brengen.")
        if self.job_transition and self.status != "succeeded":
            raise ValidationError("Alleen een geslaagde stap brengt de productie naar een volgende status.")

    def _check_reason(self) -> None:
        if self.status == "succeeded":
            if self.reason:
                raise ValidationError("Een geslaagde stap heeft geen reden (reason).")
            return
        job_status = "needs_input" if self.status == "waiting_input" else "blocked"
        if not isinstance(self.reason, str) or self.reason not in taxonomy.JOB_STATUS_REASONS[job_status]:
            raise ValidationError(
                f"Een stap met uitkomst {self.status!r} noemt een reden uit: "
                f"{', '.join(taxonomy.JOB_STATUS_REASONS[job_status])} (niet {self.reason!r})."
            )
        if self.reason == "needs_human_decision" and self.detail.get("cause") not in _STEP_NEEDS_HUMAN_CAUSES:
            raise ValidationError(
                "Een stap die een mens laat beslissen, noemt de oorzaak in detail['cause']: "
                f"{' of '.join(_STEP_NEEDS_HUMAN_CAUSES)}."
            )


@dataclass(frozen=True)
class StepDefinition:
    """Een stap van de keten. ``handler_version`` verhogen = elke stap van deze soort opnieuw."""

    step_key: str
    scope_kinds: tuple[str, ...]  # welke soorten scope deze definitie afhandelt
    handler_version: str
    inputs: Callable[[StepContext], list[InputRef]]  # alleen lezen, geen bijwerkingen, geen aanroepen
    run: Callable[[StepContext], StepResult]

    def __post_init__(self) -> None:
        if not isinstance(self.step_key, str) or self.step_key not in taxonomy.STEP_KEYS:
            raise ValidationError(f"Onbekende stap: {self.step_key!r}.")
        allowed = _STEP_SCOPE_KINDS.get(self.step_key, ("",))
        if (
            not isinstance(self.scope_kinds, tuple)
            or not self.scope_kinds
            or len(set(self.scope_kinds)) != len(self.scope_kinds)
            or any(kind not in allowed for kind in self.scope_kinds)
        ):
            raise ValidationError(
                f"Stap {self.step_key!r} handelt scopes af van de soort {', '.join(map(repr, allowed))}, "
                f"zonder dubbele (niet {self.scope_kinds!r})."
            )
        _require_name(self.handler_version, "De versie van een stap (handler_version)")
        if not callable(self.inputs) or not callable(self.run):
            raise ValidationError("inputs en run van een stap zijn functies.")


# ----------------------------------------------------------------------------
# Hulpfuncties
# ----------------------------------------------------------------------------


def _check_mode(mode: Any) -> None:
    if not isinstance(mode, str) or mode not in taxonomy.JOB_MODES:
        raise ValidationError(f"Onbekende soort productie: {mode!r}. Kies uit: {', '.join(taxonomy.JOB_MODES)}.")


def _storable_text(text: str) -> bool:
    """Kan deze tekst als UTF-8 worden geschreven (in een hash of in de database)? Nee bij een half teken: een
    los surrogaat, bijvoorbeeld van een afgekapte emoji (controle-CTX, F6)."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _is_engine_name(name: str) -> bool:
    """Is dit de engine? Dezelfde regel als de database (``NOT LIKE 'engine:%'``, migratie 0006): ``LIKE``
    maakt geen verschil tussen hoofdletters en kleine letters (controle-CTX, F4)."""
    return name.lower().startswith(taxonomy.ENGINE_ACTOR_PREFIX)


def _require_name(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValidationError(f"{what} is een niet-lege tekst zonder spaties aan begin of eind, niet {value!r}.")
    if not _storable_text(value):
        raise ValidationError(f"{what} bevat een teken dat niet kan worden opgeslagen (een half teken): {value!r}.")
    return value


def _require_int(value: Any, what: str, *, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValidationError(f"{what} is een heel getal van {minimum} of hoger, niet {value!r}.")
    return value


def _require_id(value: Any, what: str) -> int:
    """Een id uit de database: een heel getal van 1 of hoger dat SQLite kan bewaren. ``what`` begint met een
    hoofdletter (bijvoorbeeld ``"Het projectnummer"``)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValidationError(f"{what} is ongeldig: {value!r}. Verwacht een heel getal van 1 of hoger.")
    if value > _MAX_ID:
        raise ValidationError(f"{what} is ongeldig: {value}. Zo'n groot getal kan de database niet bewaren.")
    return value


def _check_step(step_key: Any, scope: Any) -> None:
    """Een geldig paar (stap, scope): de soort scope past bij de stap (CHECK op ``production_steps``)."""
    if not isinstance(step_key, str) or step_key not in taxonomy.STEP_KEYS:
        raise ValidationError(f"Onbekende stap: {step_key!r}.")
    kind = scope_kind(scope)
    allowed = _STEP_SCOPE_KINDS.get(step_key, ("",))
    if kind not in allowed:
        raise ValidationError(
            f"Stap {step_key!r} past niet bij scope {scope!r}; toegestaan zijn scopes van de soort "
            f"{', '.join(map(repr, allowed))}."
        )


def _step_pairs(value: Any, what: str) -> tuple[tuple[str, str], ...]:
    if isinstance(value, str | bytes) or not isinstance(value, Sequence):
        raise ValidationError(f"{what} van een stap is een lijst van (stap, scope)-paren.")
    pairs: list[tuple[str, str]] = []
    for pair in value:
        if isinstance(pair, str | bytes) or not isinstance(pair, Sequence) or len(pair) != 2:
            raise ValidationError(f"{what} van een stap bevat geen (stap, scope)-paar: {pair!r}.")
        step_key, scope = pair
        _check_step(step_key, scope)
        pairs.append((step_key, scope))
    return tuple(pairs)


def _json_copy(value: Any) -> Any:
    """Een losse kopie van een JSON-waarde (zelfde inhoud, geen gedeelde lijsten of tabellen)."""
    return json.loads(canonical_json(value))


def _json_mapping(value: Any, what: str) -> dict:
    """Een JSON-object met tekst als sleutels (oppervlakkige kopie); anders een ``ValidationError``."""
    if not isinstance(value, Mapping):
        raise ValidationError(f"{what} is een JSON-object.")
    copy = dict(value)
    _check_json(copy, what)
    return copy


def _check_json(value: Any, what: str) -> None:
    """``value`` kan precies zo als JSON worden bewaard en gehasht; anders een ``ValidationError``.

    ``json`` schrijft een half teken (een los surrogaat) gewoon op, maar die tekst is geen UTF-8: de hash of de
    database faalt dan pas later met een technische fout (controle-CTX, F6). En een sleutel die geen tekst is,
    zet ``json`` stil om in tekst (``{1: "x"}`` wordt ``{"1": "x"}``), ook dieper in de waarde.
    """
    try:
        text = canonical_json(value)
    except (TypeError, ValueError, RecursionError):
        raise ValidationError(f"{what} is geen geldige JSON (bijvoorbeeld NaN, bytes of een verzameling).") from None
    if not _storable_text(text):
        raise ValidationError(f"{what} bevat een teken dat niet kan worden opgeslagen (een half teken).")
    waiting = [value]
    while waiting:  # geen lus mogelijk: canonical_json weigert een waarde die zichzelf bevat
        item = waiting.pop()
        if isinstance(item, Mapping):
            for key, inner in item.items():
                if not isinstance(key, str):
                    raise ValidationError(
                        f"{what} heeft alleen tekst als sleutels, ook dieper in de waarde (niet {key!r})."
                    )
                waiting.append(inner)
        elif isinstance(item, list | tuple):
            waiting.extend(item)


def _check_roles(roles: Any, mode: str) -> dict[str, RoleConfig]:
    if not isinstance(roles, Mapping):
        raise ValidationError("De rollen van een productie zijn een tabel rol -> RoleConfig.")
    unknown = sorted(str(role) for role in roles if role not in ROLES)
    if unknown:
        raise ValidationError(f"Onbekende rol in de instellingen: {', '.join(unknown)}. Rollen: {', '.join(ROLES)}.")
    missing = [role for role in ROLES if role not in roles]
    if missing:
        raise ValidationError(f"De instellingen missen de rol {', '.join(missing)}.")
    checked: dict[str, RoleConfig] = {}
    for role in ROLES:
        config = roles[role]
        if not isinstance(config, RoleConfig):
            raise ValidationError(f"De rol {role!r} heeft geen RoleConfig.")
        for provider in filter(None, (config.provider, config.fallback_provider)):
            if mode == "mock" and provider != "mock":
                raise ValidationError(
                    f"Een proefproductie (mock) gebruikt alleen nepdiensten; rol {role!r} gebruikt {provider!r}."
                )
            if mode == "live" and provider == "mock":
                raise ValidationError(f"Een echte productie (live) gebruikt geen nepdienst; rol {role!r} gebruikt 'mock'.")
            if role != "illustrator" and provider in _IMAGE_ONLY_PROVIDERS:
                raise ValidationError(f"De dienst {provider!r} maakt hier alleen beelden; rol {role!r} kan haar niet gebruiken.")
        if role != "illustrator" and (config.image_size or config.aspect_ratio):
            raise ValidationError(f"Beeldgrootte en beeldverhouding horen alleen bij de illustrator, niet bij {role!r}.")
        if role == "illustrator" and config.fallback_provider not in ("", config.provider):
            raise ValidationError(
                f"Alle platen van een boek komen van dezelfde dienst: het reservemodel van de illustrator is van "
                f"{config.fallback_provider!r}, het gewone model van {config.provider!r}."
            )
        checked[role] = config
    return checked


def _roles_from_dict(data: Any) -> dict[str, RoleConfig]:
    if not isinstance(data, Mapping):
        raise ValidationError("De rollen in de instellingen zijn een JSON-object.")
    known = {item.name for item in fields(RoleConfig)}
    roles: dict[str, Any] = {}
    for role, values in data.items():
        if not isinstance(values, Mapping):
            raise ValidationError(f"De rol {role!r} in de instellingen is een JSON-object.")
        unknown = sorted(str(key) for key in values if key not in known)
        if unknown:
            raise ValidationError(f"Onbekende sleutel bij de rol {role!r}: {', '.join(unknown)}.")
        for required in ("provider", "model"):
            if required not in values:
                raise ValidationError(f"De rol {role!r} mist {required!r}.")
        roles[role] = RoleConfig(**values)
    return roles


def _check_caps(caps: Any, keys: Mapping[str, str] | Sequence[str], what: str) -> dict[str, int]:
    if not isinstance(caps, Mapping):
        raise ValidationError(f"{what} is een tabel.")
    checked: dict[str, int] = {}
    for key, value in caps.items():
        if key not in keys:
            raise ValidationError(f"Onbekende sleutel in {what}: {key!r}.")
        checked[key] = _require_int(value, f"{what}[{key!r}]", minimum=0)
    return checked


def _check_slots(slots: Any) -> tuple[str, ...]:
    if isinstance(slots, str | bytes) or not isinstance(slots, Sequence):
        raise ValidationError("keep_image_on_slot_change is een lijst van promptvakken (bijvoorbeeld 'P01').")
    for slot in slots:
        if not isinstance(slot, str) or not _SLOT_RE.fullmatch(slot):
            raise ValidationError(f"Ongeldig promptvak in keep_image_on_slot_change: {slot!r} (bijvoorbeeld 'P01').")
    return tuple(slots)


def _check_retries(retries: Any, roles: Mapping[str, RoleConfig]) -> dict[str, int]:
    """Het aantal herhalingen per dienst. Een dienst die er later bij kwam, mag ontbreken zolang geen rol haar gebruikt:
    zo laden de instellingen van een oudere productie precies zoals ze zijn opgeslagen."""
    if not isinstance(retries, Mapping):
        raise ValidationError("temporary_retries is een tabel dienst -> aantal herhalingen.")
    used = {provider for config in roles.values() for provider in (config.provider, config.fallback_provider)}
    missing = [provider for provider in _PROVIDERS
               if provider not in retries and (provider not in _PROVIDERS_ADDED_LATER or provider in used)]
    if missing or not set(retries) <= set(_PROVIDERS):
        raise ValidationError(f"temporary_retries noemt het aantal herhalingen voor elke dienst: {', '.join(_PROVIDERS)}.")
    return {provider: _require_int(retries[provider], f"temporary_retries[{provider!r}]", minimum=0)
            for provider in _PROVIDERS if provider in retries}


def _check_wait(wait: Any) -> tuple[float, float]:
    if isinstance(wait, str | bytes) or not isinstance(wait, Sequence) or len(wait) != 2:
        raise ValidationError("retry_wait_seconds is (kortste, langste) wachttijd in seconden.")
    for value in wait:
        if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value) or value < 0:
            raise ValidationError(f"Een wachttijd in retry_wait_seconds is een getal van 0 of meer, niet {value!r}.")
    shortest, longest = float(wait[0]), float(wait[1])
    if shortest > longest:
        raise ValidationError("In retry_wait_seconds komt eerst de kortste, dan de langste wachttijd.")
    return (shortest, longest)


def _check_book(book: Any) -> dict[str, Any]:
    if not isinstance(book, Mapping) or set(book) != set(_BOOK_KEYS):
        raise ValidationError(f"book in de instellingen heeft precies de sleutels {', '.join(_BOOK_KEYS)}.")
    _require_int(book["page_target"], "book['page_target']", minimum=1)
    _require_name(book["product_id"], "book['product_id']")
    _require_name(book["language"], "book['language']")
    return {key: book[key] for key in _BOOK_KEYS}


def _check_standards(standards: Any) -> dict[str, dict[str, str]]:
    if not isinstance(standards, Mapping):
        raise ValidationError("standards in de instellingen is een tabel sleutel -> {version, sha256}.")
    checked: dict[str, dict[str, str]] = {}
    for key, pin in standards.items():
        _require_name(key, "De sleutel van een standaard")
        if not isinstance(pin, Mapping) or set(pin) != set(_STANDARD_PIN_KEYS):
            raise ValidationError(f"De standaard {key!r} in de instellingen heeft precies 'version' en 'sha256'.")
        _require_name(pin["version"], f"De versie van de standaard {key!r}")
        if not isinstance(pin["sha256"], str) or not _SHA256_RE.fullmatch(pin["sha256"]):
            raise ValidationError(f"De sha256 van de standaard {key!r} is 64 kleine hexadecimale tekens.")
        checked[key] = {"version": pin["version"], "sha256": pin["sha256"]}
    return checked


def _check_masters(masters: Any) -> dict[str, str]:
    if not isinstance(masters, Mapping) or set(masters) != set(_MASTER_KEYS):
        raise ValidationError(f"masters in de instellingen heeft precies de sleutels {', '.join(_MASTER_KEYS)}.")
    return {key: _require_name(masters[key], f"masters[{key!r}]") for key in _MASTER_KEYS}


def _check_accepted_by(name: Any) -> None:
    if not isinstance(name, str) or name != name.strip():
        raise ValidationError("provisional_standards_accepted_by is de naam van een mens (of leeg).")
    if not _storable_text(name):
        raise ValidationError("provisional_standards_accepted_by bevat een teken dat niet kan worden opgeslagen.")
    if _is_engine_name(name):
        raise ValidationError("Alleen een mens aanvaardt voorlopige standaarden, niet de engine.")


def _check_mock(mock: Any, mode: str) -> dict[str, Any]:
    if not isinstance(mock, Mapping) or set(mock) != set(_MOCK_KEYS):
        raise ValidationError(f"mock in de instellingen heeft precies de sleutels {', '.join(_MOCK_KEYS)}.")
    faults = mock["faults"]
    if isinstance(faults, str | bytes) or not isinstance(faults, Sequence) or any(
        not isinstance(item, Mapping) for item in faults
    ):
        raise ValidationError("mock['faults'] is een lijst van gescripte storingen (JSON-objecten).")
    if faults and mode != "mock":
        raise ValidationError("Gescripte storingen (mock['faults']) horen alleen bij een proefproductie.")
    if not isinstance(mock["seed"], str):
        raise ValidationError("mock['seed'] is tekst.")
    _require_int(mock["simulated_cost_micros"], "mock['simulated_cost_micros']", minimum=0)
    values = {key: mock[key] for key in _MOCK_KEYS}
    _check_json(values, "mock in de instellingen")  # ook een half teken in de seed of een sleutel die geen tekst is
    return _json_copy(values)


def _content_of_config(config: JobConfig) -> dict:
    """``to_dict()`` zonder wat nooit in een vingerafdruk telt (§6.2)."""
    data = config.to_dict()
    for path in _NOT_IN_FINGERPRINT:
        container: Any = data
        *parents, last = path.split(".")
        for segment in parents:
            container = container[segment]
        container.pop(last, None)
    for role in data["roles"].values():
        role.pop(_PRICE_CAP_PART, None)
    return data


def _excluded_reason(path: str) -> str:
    """Waarom dit deel nooit in een vingerafdruk telt (leeg = het telt wel)."""
    for excluded, reason in _NOT_IN_FINGERPRINT.items():
        if path == excluded or path.startswith(excluded + "."):
            return reason
    segments = path.split(".")
    if len(segments) >= 3 and segments[0] == "roles" and segments[2] == _PRICE_CAP_PART:
        return "het prijsplafond van een rol"
    return ""
