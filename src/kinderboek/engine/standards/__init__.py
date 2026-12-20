"""Standaarden: vaste regels met een versie, die de stappen van de engine lezen (ontwerp §4.7 en §7).

Een standaard is een JSON-bestand ``data/<key>@<MAJOR.MINOR>.json`` met precies vijf onderdelen::

    {"key": "page_plan", "version": "0.1", "status": "provisional",
     "source": "<waar de regels vandaan komen>", "data": {...}}

Spelregels:

- **Alles begint voorlopig** (``status: "provisional"``), ook een regel die in een spec VASTGESTELD heet: het
  machineleesbare bestand zelf is nog door geen mens nagekeken. Goedkeuren = een nieuw bestand met een hogere
  versie, dezelfde ``data`` en ``status: "approved"``, door een mens (een gewone commit met tests).
- **Een gepubliceerd bestand verandert nooit.** ``tests/test_standards.py`` pint de sha256 van elk bestand van
  dit pakket. ``Standard.sha256`` is ``sha256_json`` van het hele bestand.
- **Een productie legt vast wat ze gebruikt:** ``default_pins()`` geeft per sleutel de hoogste versie met haar
  sha256; ``load_set(pins)`` laadt precies die versies weer en weigert (``ValidationError``, met de sleutel in de
  melding) als een bestand is veranderd of weg is.
- **Een stap leest drempels en regels uit ``data``**, niet uit eigen constanten.
- In ``data`` staat nooit het versienummer van het bestand zelf: goedkeuren kopieert ``data`` ongewijzigd naar
  een nieuwe versie. Wie het nummer nodig heeft (bijvoorbeeld voor ``pricing@0.1:google:...``), neemt
  ``Standard.version``.

Deze module leest alleen bestanden. Ze schrijft niets, kent geen database en roept niets aan.

De vier standaarden van pakket ST (andere pakketten voegen er later bestanden bij):

``intake_contract@1.1``
    Vragenlijst V1.1 als contract (spec 01 §2): per veld de soort waarde (``text``, ``long``, ``choice``,
    ``multi_choice``, ``list``, ``object``; binnen een vorm ook ``bool``, ``card_id``, ``ref``, ``refs`` en
    ``answers``), de keuzes, de toegestane antwoordtoestanden, de feitklasse en de vraaggroep; de
    antwoordtoestanden (met ``has_value``: hoort er een waarde bij), de markeringen en de feitklassen.
    ``check_intake_shape`` hieronder controleert daarmee de vorm van een inzending (ontwerp §7.4). Een soort
    die het contract niet kent, geeft een ``ValidationError``: de controle laat nooit iets ongecontroleerd door.
``reference_roles@0.1``
    De volgorde van referentiebeelden in een beeldopdracht, hooguit 14 per opdracht, de grens per rol en wat
    eerst afvalt (spec 03 deel 11 punt 18).
``page_plan@0.1``
    Het werkdoel van 24 pagina's, wat de pagina's rond het verhaal vult en het minimum van de drukker
    (spec 03 deel 11 punt 10, spec 02 VR-16 en VR-17).
``pricing@0.1``
    Prijzen per aanbieder en model, in miljoenste dollars, met ``verified``/``unverified``, bron en datum
    (spec 04 §2.4 en §3.1). De prijstabel van SV1 leest het **hele bestand**: met een ``Standard`` ``s`` is dat
    ``services.pricing.PriceTable.from_dict({"key": s.key, "version": s.version, "status": s.status,
    "source": s.source, "data": s.data})``. De vorm ``{"version": s.version, **s.data}`` weigert de prijstabel
    (onbekende sleutels ``currency``, ``unit``, ...; bevinding ST-M8, getest in tests/test_coherence_round4.py).

De vorm van een inzending (ontwerp §7.4)::

    {"contract_version": "1.1",
     "answers": {"<veldsleutel>": {"state": "...", "value": ..., "source_text": "...", "markers": [...]}},
     "summary_confirmed": true, "summary_confirmed_at": "2026-12-18T10:00:00Z",
     "summary_content_hash": "<sha256_json(answers)>"}

Een ontbrekende veldsleutel betekent ``not_answered``. ``check_intake_shape`` weigert alleen de **vorm**; wat
inhoudelijk ontbreekt of botst (IV-01 … IV-17, ook de bevestiging en de hash van de samenvatting) beoordeelt de
stap ``intake_validate``. Bewuste keuzes in de vorm (zie ook de ``notes`` in het contract):

- ``answered`` vraagt een waarde die niet leeg is. Een leeg antwoord heet ``not_answered`` (of de sleutel
  weglaten): zo lopen "leeg" en "niet ingevuld" nooit door elkaar (spec 01 §2.2).
- Een keuze die bij een enkelvoudige vraag "weet ik niet" of "weet nog niet" betekent, komt als toestand
  (``{"state": "unknown"}``, ``{"state": "not_decided"}``), niet als waarde. Bij een meervoudige vraag mag zo'n
  optie ook in de lijst staan, omdat oude invoer haar met andere opties kan combineren (IV-12); de lijst
  ``same_as_state`` van het veld zegt welke optie, als enige gekozen, gelijk is aan welke toestand.
- Kaarten (``family_members``, ``pet``) mogen een ``id`` hebben. Een verwijzing (bij ``birth_care_persons``,
  ``special_moment_with``, ``illustrative_design_consent``, ``must_have_details``) moet naar een bestaande kaart
  of een vaste naam wijzen; anders wordt de inzending geweigerd (spec 01 GAP-30: "technische fout").
- Lengtes en aantallen van spec 01 GAP-12: korte tekst hooguit 80 tekens, vrije tekst hooguit 500, hooguit
  drie interesses en drie must-have details. Te lang wordt geweigerd, nooit afgekapt. Het aantal doelen
  (hooguit twee) is een inhoudelijke regel (IV-09) en dus geen vormfout.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

from kinderboek.core.canonical import sha256_json
from kinderboek.core.errors import ValidationError

#: De map met de bestanden. Tests mogen hem tijdelijk vervangen (``monkeypatch``); de code leest hem bij elke
#: aanroep opnieuw.
_DATA_DIR = Path(__file__).resolve().parent / "data"

_STATUSES = ("provisional", "approved")
_FILE_KEYS = ("key", "version", "status", "source", "data")
_KEY = r"[a-z][a-z0-9_]{0,63}"
_VERSION = r"(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})"
_KEY_PATTERN = re.compile(_KEY)
_VERSION_PATTERN = re.compile(_VERSION)
_FILE_PATTERN = re.compile(rf"({_KEY})@({_VERSION})\.json")
_SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")


# ----------------------------------------------------------------------------
# Standaarden laden
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Standard:
    """Eén standaard zoals hij in zijn bestand staat."""

    key: str
    version: str
    status: str  # provisional | approved
    source: str  # bron, bijv. "docs/specs/01-intake-en-personalisatie.md §3.2"
    data: Mapping[str, Any]
    sha256: str  # sha256_json van het hele bestand


@dataclass(frozen=True)
class StandardSet:
    """De standaarden die één productie gebruikt: precies de vastgelegde versies."""

    standards: Mapping[str, Standard]

    def __post_init__(self) -> None:
        if not isinstance(self.standards, Mapping):
            raise ValidationError("Een set standaarden moet een overzicht per sleutel zijn.")
        checked: dict[str, Standard] = {}
        for key, standard in self.standards.items():
            if not isinstance(standard, Standard):
                raise ValidationError(f"Onder de sleutel {key!r} staat geen standaard.")
            if key != standard.key:
                raise ValidationError(f"Standaard {standard.key!r} staat onder de verkeerde sleutel {key!r}.")
            checked[key] = standard
        object.__setattr__(self, "standards", MappingProxyType(checked))

    def get(self, key: str) -> Standard:
        """De standaard met deze sleutel; ``ValidationError`` (nooit ``KeyError``) als hij niet in de set zit."""
        try:
            return self.standards[key]
        except (KeyError, TypeError):
            known = ", ".join(sorted(self.standards)) or "geen"
            raise ValidationError(
                f"Standaard {key!r} hoort niet bij deze productie (vastgelegd: {known})."
            ) from None

    def pins(self) -> dict[str, dict[str, str]]:
        """Per sleutel de versie en sha256: wat een productie in haar instellingen vastlegt."""
        return {key: {"version": s.version, "sha256": s.sha256} for key, s in sorted(self.standards.items())}

    def not_approved(self) -> tuple[str, ...]:
        """De sleutels van de standaarden die nog niet door een mens zijn goedgekeurd (gesorteerd)."""
        return tuple(sorted(key for key, s in self.standards.items() if s.status != "approved"))


def available() -> dict[str, tuple[str, ...]]:
    """Per sleutel de versies die er als bestand zijn, van laag naar hoog (``data/<key>@<versie>.json``).

    Een bestand met een andere naam (ook een versie met een voorloopnul, zoals ``1.01``) telt niet mee.
    """
    found: dict[str, list[str]] = {}
    directory = _DATA_DIR
    if not directory.is_dir():
        return {}
    for path in directory.iterdir():
        match = _FILE_PATTERN.fullmatch(path.name)
        if match and path.is_file():
            found.setdefault(match[1], []).append(match[2])
    return {key: tuple(sorted(versions, key=_version_order)) for key, versions in sorted(found.items())}


def load(key: str, version: str | None = None) -> Standard:
    """Eén standaard. Zonder ``version`` de hoogste (eerst MAJOR, dan MINOR, als getallen: 0.10 > 0.9).

    ``ValidationError`` als de sleutel of de versie niet bestaat of als het bestand niet klopt.
    """
    if not isinstance(key, str) or not _KEY_PATTERN.fullmatch(key):
        raise ValidationError(f"Ongeldige sleutel van een standaard: {_show(key)}.")
    if version is not None and (not isinstance(version, str) or not _VERSION_PATTERN.fullmatch(version)):
        raise ValidationError(f"Ongeldige versie van standaard {key!r}: {_show(version)} (verwacht bijv. '1.1').")
    versions = available().get(key, ())
    if not versions:
        raise ValidationError(f"Er is geen standaard {key!r}.")
    if version is None:
        version = versions[-1]
    elif version not in versions:
        raise ValidationError(
            f"Standaard {key!r} heeft geen versie {version} (wel: {', '.join(versions)})."
        )
    return _read(key, version)


def load_set(pins: Mapping[str, Mapping[str, str]]) -> StandardSet:
    """Precies de vastgelegde standaarden (``key -> {"version", "sha256"}``).

    ``ValidationError``, met de sleutel in de melding, als een versie niet (meer) bestaat of als de sha256 niet
    klopt: dan is een gepubliceerd bestand veranderd, en dat hoort nooit te gebeuren.
    """
    if not isinstance(pins, Mapping):
        raise ValidationError("De vastgelegde standaarden moeten een overzicht per sleutel zijn.")
    standards: dict[str, Standard] = {}
    for key, pin in pins.items():
        if not isinstance(key, str) or not _KEY_PATTERN.fullmatch(key):
            raise ValidationError(f"Ongeldige sleutel van een standaard: {_show(key)}.")
        if not isinstance(pin, Mapping) or set(pin) != {"version", "sha256"}:
            raise ValidationError(
                f"Standaard {key!r}: de vastlegging moet precies 'version' en 'sha256' hebben."
            )
        version, expected = pin["version"], pin["sha256"]
        if not isinstance(expected, str) or not _SHA256_PATTERN.fullmatch(expected):
            raise ValidationError(f"Standaard {key!r}: de vastgelegde sha256 is geen geldige sha256.")
        standard = load(key, version)
        if standard.sha256 != expected:
            raise ValidationError(
                f"Standaard {key}@{standard.version} is veranderd sinds deze productie hem vastlegde: "
                f"de sha256 klopt niet (vastgelegd {expected}, nu {standard.sha256}). Een gepubliceerde "
                "standaard verandert nooit; maak een nieuwe versie."
            )
        standards[key] = standard
    return StandardSet(standards)


def default_pins() -> dict[str, dict[str, str]]:
    """Per sleutel de hoogste versie en haar sha256: wat een nieuwe productie vastlegt."""
    pins: dict[str, dict[str, str]] = {}
    for key, versions in available().items():
        standard = _read(key, versions[-1])
        pins[key] = {"version": standard.version, "sha256": standard.sha256}
    return pins


def _version_order(version: str) -> tuple[int, int]:
    major, minor = version.split(".")
    return int(major), int(minor)


def _read(key: str, version: str) -> Standard:
    name = f"{key}@{version}"
    path = _DATA_DIR / f"{name}.json"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValidationError(f"Standaard {name} is niet te lezen ({type(exc).__name__}).") from None
    try:
        document = json.loads(text, object_pairs_hook=_no_duplicate_keys, parse_constant=_no_constant)
    except (ValueError, RecursionError) as exc:
        raise ValidationError(f"Standaard {name} is geen geldige JSON: {exc}") from None
    problems = _file_problems(document, key, version)
    if problems:
        raise ValidationError(f"Standaard {name} is ongeldig: " + "; ".join(problems))
    return Standard(
        key=key,
        version=version,
        status=document["status"],
        source=document["source"],
        data=document["data"],
        sha256=sha256_json(document),
    )


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"de sleutel {name!r} staat er twee keer in")
        result[name] = value
    return result


def _no_constant(name: str) -> Any:
    raise ValueError(f"{name} is geen geldige JSON-waarde")


def _file_problems(document: Any, key: str, version: str) -> list[str]:
    if not isinstance(document, dict):
        return ["het bestand moet één JSON-object zijn"]
    problems: list[str] = []
    missing = [name for name in _FILE_KEYS if name not in document]
    extra = sorted(name for name in document if name not in _FILE_KEYS)
    if missing:
        problems.append(f"onderdelen ontbreken: {', '.join(missing)}")
    if extra:
        problems.append(f"onbekende onderdelen: {', '.join(extra)}")
    if "key" in document and document["key"] != key:
        problems.append(f"'key' is {document['key']!r}, maar de bestandsnaam zegt {key!r}")
    if "version" in document and document["version"] != version:
        problems.append(f"'version' is {document['version']!r}, maar de bestandsnaam zegt {version!r}")
    if "status" in document and document["status"] not in _STATUSES:
        problems.append(f"'status' moet 'provisional' of 'approved' zijn, niet {document['status']!r}")
    source = document.get("source")
    if "source" in document and (not isinstance(source, str) or not source.strip()):
        problems.append("'source' moet een niet-lege tekst zijn (waar komen de regels vandaan?)")
    if "data" in document and not isinstance(document["data"], dict):
        problems.append("'data' moet een JSON-object zijn")
    return problems


# ----------------------------------------------------------------------------
# De vorm van een inzending (ontwerp §7.4)
# ----------------------------------------------------------------------------

#: Hooguit zoveel problemen in één melding; de rest wordt geteld.
_MAX_PROBLEMS = 50
#: Hooguit zoveel tekens van een waarde in een melding.
_MAX_SHOWN = 60
_ANSWER_KEYS = ("state", "value", "source_text", "markers")
_PAYLOAD_KEYS = ("contract_version", "answers", "summary_confirmed", "summary_confirmed_at", "summary_content_hash")
_TYPE_NAMES = {
    bool: "ja/nee",
    int: "een geheel getal",
    float: "een kommagetal",
    str: "tekst",
    list: "een lijst",
    tuple: "een lijst",
    dict: "een object",
    type(None): "leeg (null)",
}


def check_intake_shape(payload: Mapping[str, Any], contract: Standard) -> list[str]:
    """Nederlandse problemen met de vorm van een inzending; een lege lijst = de vorm klopt.

    ``contract`` is ``intake_contract`` (``load("intake_contract", "1.1")``). Alleen de vorm telt: onbekende
    onderdelen, verkeerde soorten waarden, onbekende of hier niet toegestane toestanden, een waarde bij een
    toestand zonder waarde (of geen waarde bij ``answered``), onbekende keuzes en markeringen, te lange tekst,
    te lange lijsten en verwijzingen naar een kaart die niet bestaat. Inhoudelijke regels (IV-01 … IV-17) zijn
    voor ``intake_validate``. Gebruikt door ``submit_questionnaire`` (O1) en ``intake_validate`` (E-IN).
    """
    rules = _ContractRules.from_standard(contract)
    if not isinstance(payload, Mapping):
        return [f"De inzending moet een object zijn, niet {_type_name(payload)}."]
    problems = _Problems()
    for name in _sorted_keys(payload):
        if name not in _PAYLOAD_KEYS:
            problems.append(
                f"Onbekend onderdeel {_show(name)} in de inzending (toegestaan: {', '.join(_PAYLOAD_KEYS)})."
            )
    _check_payload_fields(payload, rules, problems)
    answers = payload.get("answers")
    if isinstance(answers, Mapping):
        checker = _AnswerChecker(rules, problems)
        for name in _sorted_keys(answers):
            checker.check_answer(name, answers[name])
        checker.check_references()
    return problems.result()


class _Problems:
    """Verzamelt de meldingen. Na ``_MAX_PROBLEMS`` worden ze alleen nog geteld, zodat een enorme inzending
    geen enorme lijst geeft."""

    def __init__(self) -> None:
        self.items: list[str] = []
        self.hidden = 0

    def append(self, message: str) -> None:
        if len(self.items) < _MAX_PROBLEMS:
            self.items.append(message)
        else:
            self.hidden += 1

    def result(self) -> list[str]:
        if not self.hidden:
            return list(self.items)
        return [*self.items, f"En nog {self.hidden} problemen met de vorm."]


@dataclass(frozen=True)
class _ContractRules:
    """De delen van ``intake_contract`` die de vormcontrole gebruikt."""

    version: str
    states: Mapping[str, bool]  # toestand -> hoort er een waarde bij
    markers: frozenset[str]
    fields: Mapping[str, Mapping[str, Any]]
    shapes: Mapping[str, Mapping[str, Any]]
    limits: Mapping[str, int]
    special_subjects: frozenset[str]
    id_pattern: re.Pattern[str]

    @classmethod
    def from_standard(cls, contract: Standard) -> _ContractRules:
        if not isinstance(contract, Standard) or contract.key != "intake_contract":
            raise ValidationError("De vormcontrole van een inzending heeft het intakecontract nodig.")
        data = contract.data
        try:
            states = {name: bool(spec["has_value"]) for name, spec in data["answer_states"].items()}
            markers = frozenset(data["markers"])
            fields = data["fields"]
            shapes = data["shapes"]
            limits = {name: int(value) for name, value in data["limits"].items()}
            references = data["references"]
            special = frozenset(references["special_subjects"])
            id_pattern = re.compile(references["card_id_pattern"])
            version = str(data["contract_version"])
        except (KeyError, TypeError, ValueError, AttributeError, re.error) as exc:
            raise ValidationError(f"Het intakecontract {contract.version} is onvolledig ({exc!r}).") from None
        if version != contract.version:
            raise ValidationError(
                f"Het intakecontract {contract.version} noemt zichzelf versie {version}; dat hoort gelijk te zijn."
            )
        return cls(version, states, markers, fields, shapes, limits, special, id_pattern)


def _check_payload_fields(payload: Mapping[str, Any], rules: _ContractRules, problems: _Problems) -> None:
    if "contract_version" not in payload:
        problems.append(f"De inzending noemt geen contract_version (verwacht {rules.version!r}).")
    elif payload["contract_version"] != rules.version:
        problems.append(
            f"De inzending hoort bij contract {_show(payload['contract_version'])}; "
            f"dit is intakecontract {rules.version}."
        )
    if "answers" not in payload:
        problems.append("De inzending heeft geen antwoorden ('answers').")
    elif not isinstance(payload["answers"], Mapping):
        problems.append(f"'answers' moet een object zijn, niet {_type_name(payload['answers'])}.")
    if "summary_confirmed" in payload and not isinstance(payload["summary_confirmed"], bool):
        problems.append(
            f"'summary_confirmed' moet true of false zijn, niet {_type_name(payload['summary_confirmed'])}."
        )
    if "summary_confirmed_at" in payload and not _is_timestamp(payload["summary_confirmed_at"]):
        problems.append(
            "'summary_confirmed_at' moet een tijdstip met tijdzone zijn, zoals '2026-12-18T10:00:00Z'."
        )
    if "summary_content_hash" in payload:
        value = payload["summary_content_hash"]
        if not isinstance(value, str) or not _SHA256_PATTERN.fullmatch(value):
            problems.append("'summary_content_hash' moet een sha256 zijn: 64 kleine hexadecimale tekens.")


class _AnswerChecker:
    """Loopt de antwoorden af en verzamelt kaarten en verwijzingen voor de controle daarna."""

    def __init__(self, rules: _ContractRules, problems: _Problems) -> None:
        self.rules = rules
        self.problems = problems
        self.card_ids: dict[str, str] = {}  # id -> waar de kaart staat
        self.references: list[tuple[str, str, str]] = []  # (waar, verwijzing, soort)

    # --- een antwoord ---------------------------------------------------------------------

    def check_answer(self, name: Any, answer: Any) -> None:
        field = self.rules.fields.get(name) if isinstance(name, str) else None
        if field is None:
            self.problems.append(
                f"Onbekende vraag {_show(name)}: geen veld van intakecontract {self.rules.version}."
            )
            return
        if field.get("derived"):
            self.problems.append(
                f"Vraag {name!r} leidt de engine zelf af; die hoort niet in de inzending."
            )
            return
        self._check_answer_object(f"Antwoord op {name!r}", name, field, answer)

    def _check_answer_object(self, where: str, name: str, field: Mapping[str, Any], answer: Any) -> None:
        if not isinstance(answer, Mapping):
            self.problems.append(f"{where} moet een object zijn met een toestand ('state'), niet {_type_name(answer)}.")
            return
        for key in _sorted_keys(answer):
            if key not in _ANSWER_KEYS:
                self.problems.append(
                    f"{where} heeft een onbekend onderdeel {_show(key)} (toegestaan: {', '.join(_ANSWER_KEYS)})."
                )
        if "source_text" in answer:
            self._check_text(f"{where}, 'source_text'", answer["source_text"], "long", allow_empty=False)
        if "markers" in answer:
            self._check_markers(where, answer["markers"])
        if "state" not in answer:
            self.problems.append(f"{where} heeft geen toestand ('state').")
            return
        state = answer["state"]
        if not isinstance(state, str) or state not in self.rules.states:
            known = ", ".join(self.rules.states)
            self.problems.append(f"{where} heeft een onbekende toestand {_show(state)} (bekend: {known}).")
            return
        allowed = field.get("states", ())
        if state not in allowed:
            self.problems.append(
                f"{where}: de toestand {state!r} hoort niet bij deze vraag (toegestaan: {', '.join(allowed)})."
            )
            return
        if self.rules.states[state]:
            if "value" not in answer:
                self.problems.append(
                    f"{where}: bij de toestand {state!r} hoort een waarde ('value'). Is er geen antwoord, "
                    "laat de vraag dan weg of gebruik 'not_answered'."
                )
                return
            self._check_value(where, field, answer["value"], top_level=True)
        elif "value" in answer:
            self.problems.append(f"{where}: bij de toestand {state!r} hoort geen waarde ('value').")

    def _check_markers(self, where: str, markers: Any) -> None:
        if not isinstance(markers, (list, tuple)):
            self.problems.append(f"{where}: 'markers' moet een lijst zijn, niet {_type_name(markers)}.")
            return
        seen: list[str] = []
        for marker in markers:
            if not isinstance(marker, str) or marker not in self.rules.markers:
                known = ", ".join(sorted(self.rules.markers))
                self.problems.append(f"{where}: onbekende markering {_show(marker)} (bekend: {known}).")
            elif marker in seen:
                self.problems.append(f"{where}: de markering {marker!r} staat er twee keer in.")
            else:
                seen.append(marker)

    # --- waarden --------------------------------------------------------------------------

    def _check_value(self, where: str, spec: Mapping[str, Any], value: Any, *, top_level: bool) -> None:
        kind = spec.get("type")
        if kind in ("text", "long"):
            self._check_text(where, value, kind, allow_empty=not top_level, limit=spec.get("max_length"))
        elif kind == "bool":
            if not isinstance(value, bool):
                self.problems.append(f"{where}: de waarde moet true of false zijn, niet {_type_name(value)}.")
        elif kind == "choice":
            self._check_choice(where, spec.get("choices", ()), value)
        elif kind == "multi_choice":
            self._check_multi_choice(where, spec, value)
        elif kind == "list":
            self._check_list(where, spec, value)
        elif kind == "object":
            self._check_object(where, self._shape(spec), value)
        elif kind == "card_id":
            self._check_card_id(where, value)
        elif kind == "ref":
            self._check_reference(where, value, spec.get("ref", "card"))
        elif kind == "refs":
            self._check_references(where, value, spec.get("ref", "card"))
        elif kind == "answers":
            self._check_nested_answers(where, spec, value)
        else:
            raise ValidationError(f"Het intakecontract {self.rules.version} kent de soort {kind!r} niet ({where}).")

    def _check_text(
        self, where: str, value: Any, kind: str, *, allow_empty: bool, limit: int | None = None
    ) -> None:
        if not isinstance(value, str):
            self.problems.append(f"{where}: de waarde moet tekst zijn, niet {_type_name(value)}.")
            return
        if not allow_empty and not value.strip():
            self.problems.append(
                f"{where}: de tekst is leeg. Een vraag zonder antwoord heet 'not_answered' (of laat haar weg)."
            )
            return
        maximum = limit or self.rules.limits[f"{kind}_max_length"]
        if len(value) > maximum:
            self.problems.append(
                f"{where}: de tekst is {len(value)} tekens; hooguit {maximum} (spec 01 GAP-12). "
                "Er wordt niets afgekapt."
            )

    def _check_choice(self, where: str, choices: Any, value: Any) -> bool:
        if any(_same_choice(value, choice) for choice in choices):
            return True
        options = ", ".join(str(choice) for choice in choices)
        self.problems.append(f"{where}: {_show(value)} is geen keuze van deze vraag (kies uit {options}).")
        return False

    def _check_multi_choice(self, where: str, spec: Mapping[str, Any], value: Any) -> None:
        if not isinstance(value, (list, tuple)):
            self.problems.append(f"{where}: de waarde moet een lijst met keuzes zijn, niet {_type_name(value)}.")
            return
        if not value:
            self.problems.append(
                f"{where}: de lijst is leeg. Een vraag zonder antwoord heet 'not_answered' (of laat haar weg)."
            )
            return
        seen: list[Any] = []
        for item in value:
            if not self._check_choice(where, spec.get("choices", ()), item):
                continue
            if any(_same_choice(item, earlier) for earlier in seen):
                self.problems.append(f"{where}: {_show(item)} staat er twee keer in.")
            else:
                seen.append(item)
        self._check_count(where, spec, len(value))

    def _check_list(self, where: str, spec: Mapping[str, Any], value: Any) -> None:
        if not isinstance(value, (list, tuple)):
            self.problems.append(f"{where}: de waarde moet een lijst zijn, niet {_type_name(value)}.")
            return
        if not value:
            self.problems.append(
                f"{where}: de lijst is leeg. Een vraag zonder antwoord heet 'not_answered' (of laat haar weg)."
            )
            return
        self._check_count(where, spec, len(value))
        shape = self._shape(spec)
        for number, item in enumerate(value, start=1):
            self._check_object(f"{where}, nummer {number}", shape, item)

    def _check_count(self, where: str, spec: Mapping[str, Any], count: int) -> None:
        maximum = spec.get("max_items")
        if maximum is not None and count > maximum:
            self.problems.append(f"{where}: {count} stuks; hooguit {maximum} (spec 01 GAP-12).")

    def _shape(self, spec: Mapping[str, Any]) -> Mapping[str, Any]:
        name = spec.get("shape")
        shape = self.rules.shapes.get(name) if isinstance(name, str) else None
        if shape is None:
            raise ValidationError(f"Het intakecontract {self.rules.version} kent de vorm {name!r} niet.")
        return shape

    def _check_object(self, where: str, shape: Mapping[str, Any], value: Any) -> None:
        if not isinstance(value, Mapping):
            self.problems.append(f"{where} moet een object zijn, niet {_type_name(value)}.")
            return
        properties = shape["properties"]
        for key in _sorted_keys(value):
            if key not in properties:
                self.problems.append(
                    f"{where} heeft een onbekend onderdeel {_show(key)} (toegestaan: {', '.join(properties)})."
                )
        for key, spec in properties.items():
            if key not in value:
                if spec.get("required"):
                    self.problems.append(f"{where} mist het onderdeel {key!r}.")
                continue
            item = value[key]
            if spec.get("type") in ("text", "long") and spec.get("min_length") and isinstance(item, str):
                if not item.strip():
                    self.problems.append(f"{where}, {key!r}: de tekst is leeg.")
                    continue
            self._check_value(f"{where}, {key!r}", spec, item, top_level=False)
            if spec.get("type") == "card_id" and isinstance(item, str):
                self._register_card(where, item)

    def _check_nested_answers(self, where: str, spec: Mapping[str, Any], value: Any) -> None:
        if not isinstance(value, Mapping):
            self.problems.append(f"{where} moet een object met antwoorden zijn, niet {_type_name(value)}.")
            return
        fields = spec["fields"]
        for key in _sorted_keys(value):
            target = fields.get(key) if isinstance(key, str) else None
            if target is None:
                self.problems.append(
                    f"{where} heeft een onbekend onderdeel {_show(key)} (toegestaan: {', '.join(fields)})."
                )
                continue
            field = self.rules.fields.get(target)
            if field is None:
                raise ValidationError(f"Het intakecontract {self.rules.version} mist het veld {target!r}.")
            self._check_answer_object(f"{where}, {key!r}", target, field, value[key])

    # --- kaarten en verwijzingen --------------------------------------------------------------

    def _check_card_id(self, where: str, value: Any) -> None:
        if not isinstance(value, str) or not self.rules.id_pattern.fullmatch(value):
            self.problems.append(
                f"{where}: een kaart-id is een korte naam van kleine letters, cijfers, '-' en '_' "
                f"(bijv. 'mama' of 'kaart-1'), niet {_show(value)}."
            )
        elif value in self.rules.special_subjects:
            self.problems.append(f"{where}: {value!r} is een vaste naam en kan geen kaart-id zijn.")

    def _register_card(self, where: str, card_id: str) -> None:
        if not self.rules.id_pattern.fullmatch(card_id) or card_id in self.rules.special_subjects:
            return
        if card_id in self.card_ids:
            first = self.card_ids[card_id]
            self.problems.append(
                f"Kaart-id {card_id!r} komt twee keer voor ({first[:1].lower()}{first[1:]} en "
                f"{where[:1].lower()}{where[1:]})."
            )
        else:
            self.card_ids[card_id] = where

    def _check_reference(self, where: str, value: Any, kind: str) -> None:
        if not isinstance(value, str) or not value:
            self.problems.append(f"{where}: een verwijzing moet een niet-lege tekst zijn, niet {_show(value)}.")
            return
        self.references.append((where, value, kind))

    def _check_references(self, where: str, value: Any, kind: str) -> None:
        if not isinstance(value, (list, tuple)):
            self.problems.append(f"{where}: de waarde moet een lijst met verwijzingen zijn, niet {_type_name(value)}.")
            return
        seen: list[str] = []
        for item in value:
            if isinstance(item, str) and item in seen:
                self.problems.append(f"{where}: de verwijzing {_show(item)} staat er twee keer in.")
                continue
            self._check_reference(where, item, kind)
            if isinstance(item, str):
                seen.append(item)

    def check_references(self) -> None:
        """Elke verwijzing moet naar een kaart van deze inzending wijzen (of een vaste naam): spec 01 GAP-30."""
        for where, value, kind in self.references:
            if value in self.card_ids:
                continue
            if kind == "subject" and value in self.rules.special_subjects:
                continue
            if kind == "detail" and value in self.rules.fields:
                continue
            if kind == "subject":
                hint = f"een kaart-id of {', '.join(sorted(self.rules.special_subjects))}"
            elif kind == "detail":
                hint = "een kaart-id of de sleutel van een vraag"
            else:
                hint = "het id van een kaart in family_members of pet"
            self.problems.append(f"{where}: verwijst naar {_show(value)}, maar dat bestaat niet (verwacht {hint}).")


def _same_choice(value: Any, choice: Any) -> bool:
    """Dezelfde keuze, ook van dezelfde soort: 5 is niet "5", niet 5.0 en niet true."""
    if isinstance(choice, bool) or isinstance(value, bool):
        return isinstance(value, bool) and isinstance(choice, bool) and value is choice
    if isinstance(choice, int):
        return isinstance(value, int) and value == choice
    if isinstance(choice, str):
        return isinstance(value, str) and value == choice
    return False


def _is_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not 10 <= len(value) <= 40:
        return False
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return False
    return moment.tzinfo is not None


def _sorted_keys(mapping: Mapping[Any, Any]) -> list[Any]:
    """Sleutels in een vaste volgorde (tekst eerst), zodat dezelfde inzending dezelfde melding geeft."""
    return sorted(mapping, key=lambda key: (not isinstance(key, str), str(key)))


def _show(value: Any) -> str:
    """Een waarde uit de inzending voor in een melding: tekst tussen aanhalingstekens, de rest als JSON
    (``true``, ``5.0``, ``null``), zodat te zien is dat "5" geen 5 is. Ingekort tot hooguit 60 tekens."""
    if isinstance(value, str):
        text = repr(value[: _MAX_SHOWN + 1])
    else:
        try:
            text = json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError, RecursionError):
            text = _type_name(value)
    if len(text) > _MAX_SHOWN:
        text = text[: _MAX_SHOWN - 1] + "…"
    # Een losse surrogaat (geen geldig Unicode) wordt zichtbaar als \udxxx: de melding blijft als UTF-8 op te slaan.
    return text.encode("utf-8", "backslashreplace").decode("utf-8")


def _type_name(value: Any) -> str:
    for kind, name in _TYPE_NAMES.items():
        if type(value) is kind:
            return name
    if isinstance(value, Mapping):
        return "een object"
    return f"een {type(value).__name__}"
