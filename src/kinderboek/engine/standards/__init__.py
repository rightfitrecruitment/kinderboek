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

De standaarden van pakket ST (ronde 4) en V2-STD (ronde 5a); andere pakketten voegen er bestanden bij:

``intake_contract@1.2``
    De vragenlijst van Standaard V2 (deel 5, ontwerp §17.3): negentien vragen over zes schermen. Nieuw ten opzichte
    van 1.1: ``question`` (de letterlijke vraag), ``required`` en ``ask_when`` per veld, ``picture_lists`` (uiterlijk
    kiest de ouder uit plaatjes, met vaste Engelse woorden voor de beeldopdracht), ``minimum_for_story``,
    ``summary_notices`` en ``replaces`` (wat er per oude sleutel is veranderd). ``choice_label`` en ``image_words``
    hieronder zoeken de woorden bij een keuze op.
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
``pricing@0.1`` en ``pricing@0.2``
    Prijzen per aanbieder en model, in miljoenste dollars, met ``verified``/``unverified``, bron en datum
    (spec 04 §2.4 en §3.1). 0.2 voegt OpenAI en de invoerprijs van Google toe (ontwerp §17.4); die bedragen zijn
    ``unverified``. De prijstabel van SV1 leest het **hele bestand**: met een ``Standard`` ``s`` is dat
    ``services.pricing.PriceTable.from_dict({"key": s.key, "version": s.version, "status": s.status,
    "source": s.source, "data": s.data})``. De vorm ``{"version": s.version, **s.data}`` weigert de prijstabel
    (onbekende sleutels ``currency``, ``unit``, ...; bevinding ST-M8, getest in tests/test_coherence_round4.py).
``style_profile@0.1``
    Het vaste Engelse stijlblok van Standaard V2 deel 2, letterlijk en per zin (voor welk soort beeld en welk licht),
    het papier, wat nooit in beeld mag en de merkmasters (ontwerp §17.4).

De vorm van een inzending (ontwerp §7.4)::

    {"contract_version": "1.2",
     "answers": {"<veldsleutel>": {"state": "...", "value": ..., "source_text": "...", "markers": [...]}},
     "summary_confirmed": true, "summary_confirmed_at": "2026-12-18T10:00:00Z",
     "summary_content_hash": "<sha256_json(answers)>"}

Een ontbrekende veldsleutel betekent ``not_answered``. ``check_intake_shape`` weigert alleen de **vorm**; wat
inhoudelijk ontbreekt of botst (IV-01 … IV-17, ook de bevestiging en de hash van de samenvatting) beoordeelt de
stap ``intake_validate``. De controle werkt voor elke versie van de vragenlijst: wat mag, staat in het contract en
niet in deze code. Bewuste keuzes in de vorm (zie ook de ``notes`` in het contract):

- ``answered`` vraagt een waarde die niet leeg is. Een leeg antwoord heet ``not_answered`` (of de sleutel
  weglaten): zo lopen "leeg" en "niet ingevuld" nooit door elkaar (spec 01 §2.2).
- Een keuze die bij een enkelvoudige vraag "weet ik niet" of "weet nog niet" betekent, komt als toestand
  (``{"state": "unknown"}``, ``{"state": "not_decided"}``), niet als waarde. Bij een meervoudige vraag mag zo'n
  optie ook in de lijst staan, omdat oude invoer haar met andere opties kan combineren (IV-12); de lijst
  ``same_as_state`` van het veld zegt welke optie, als enige gekozen, gelijk is aan welke toestand.
- Kaarten (``family_members``, ``pet``) mogen een ``id`` hebben. Een verwijzing (bij ``birth_care_persons``,
  ``special_moment_with``, in 1.1 ook ``illustrative_design_consent`` en ``must_have_details``) moet naar een
  bestaande kaart of een vaste naam wijzen; anders wordt de inzending geweigerd (spec 01 GAP-30: "technische fout").
  Een kaart-id is nooit een vaste naam of de sleutel van een vraag: dan is niet te zien wat een verwijzing bedoelt.
- Een veld met ``card_only`` (1.2: ``person.hair_color``, ``pet.coat``, ...) hoort op een kaart en wordt los in de
  inzending geweigerd.
- Lengtes en aantallen staan in het contract: korte tekst hooguit 80 tekens, vrije tekst hooguit 500 (spec 01
  GAP-12), hooguit drie interesses en in 1.2 hooguit drie mensen. Te lang wordt geweigerd, nooit afgekapt. Het aantal
  doelen in 1.1 (hooguit twee) is een inhoudelijke regel (IV-09) en dus geen vormfout.
- Een half teken (een los surrogaat, bijvoorbeeld van een afgekapte emoji) is een vormfout, waar het ook staat: zo'n
  tekst is niet op te slaan en niet te hashen.
- Een lijst die langer is dan mag, wordt niet nagelopen: ook een enorme inzending is snel beoordeeld.
"""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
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
        """De standaard met deze sleutel; ``ValidationError`` (nooit ``KeyError``) als hij niet in de set zit.

        ``data`` is een eigen kopie. Wie erin schrijft, verandert de regels van de volgende stap dus niet, terwijl
        ``pins()`` nog de oude sha256 geeft (bevinding ST-M4). Alleen via ``standards[key]`` kan dat nog wel.
        """
        try:
            standard = self.standards[key]
        except (KeyError, TypeError):
            known = ", ".join(sorted(self.standards)) or "geen"
            raise ValidationError(
                f"Standaard {key!r} hoort niet bij deze productie (vastgelegd: {known})."
            ) from None
        return replace(standard, data=copy.deepcopy(dict(standard.data)))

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
# De woorden bij een keuze (ontwerp §4.12 en §17.3)
# ----------------------------------------------------------------------------


def choice_label(contract: Standard, field_key: str, value: str) -> str:
    """Het Nederlandse label van een keuze, zoals de ouder hem ziet: ``"red_brown"`` is "roodbruin".

    Werkt voor elke vraag met vaste keuzes, ook voor de velden van een kaart (``person.hair_color``, ``pet.species``)
    en voor contract 1.1. Een keuze die een getal is, geef je als getal: ``choice_label(contract, "child_age", 4)``.
    ``ValidationError`` als de vraag of de keuze niet bestaat, of als de vraag geen vaste keuzes heeft.
    """
    field = _choice_field(contract, field_key)
    choice = _known_choice(field_key, field, value)
    label = field.get("choice_labels", {}).get(str(choice))
    if not label:
        raise ValidationError(
            f"Intakecontract {contract.version} heeft geen label bij keuze {_show(choice)} van vraag {field_key!r}."
        )
    return label


def image_words(contract: Standard, field_key: str, value: str) -> str:
    """De vaste Engelse woorden bij een keuze uit plaatjes: ``"red_brown"`` is "reddish-brown hair".

    Een beeldopdracht gebruikt altijd deze woorden en nooit eigen woorden; zo krijgt elke plaat dezelfde beschrijving.
    ``ValidationError`` als de vraag of de keuze niet bestaat, of als er bij de vraag geen plaatjes horen (dat geldt
    voor alle vragen van contract 1.1).
    """
    field = _choice_field(contract, field_key)
    name = field.get("picture_list")
    if name is None:
        raise ValidationError(
            f"Bij vraag {field_key!r} van intakecontract {contract.version} horen geen plaatjes; er zijn dus geen "
            "vaste Engelse woorden."
        )
    choice = _known_choice(field_key, field, value)
    pictures = contract.data.get("picture_lists", {}).get(name, {})
    for picture in pictures.get("choices", ()):
        if _same_choice(choice, picture["key"]):
            return picture["image_words"]
    raise ValidationError(f"Intakecontract {contract.version} mist het plaatje {_show(choice)} in de lijst {name!r}.")


def _choice_field(contract: Any, field_key: Any) -> Mapping[str, Any]:
    if not isinstance(contract, Standard) or contract.key != "intake_contract":
        raise ValidationError("De woorden bij een keuze staan in het intakecontract; geef die standaard mee.")
    fields = _ContractRules.from_standard(contract).fields
    field = fields.get(field_key) if isinstance(field_key, str) else None
    if field is None:
        raise ValidationError(f"Onbekende vraag {_show(field_key)}: geen veld van intakecontract {contract.version}.")
    return field


def _known_choice(field_key: str, field: Mapping[str, Any], value: Any) -> Any:
    choices = field.get("choices", ())
    if not choices:
        raise ValidationError(f"Vraag {field_key!r} heeft geen vaste keuzes.")
    for choice in choices:
        if _same_choice(value, choice):
            return choice
    options = ", ".join(str(choice) for choice in choices)
    raise ValidationError(f"{_show(value)} is geen keuze van vraag {field_key!r} (kies uit {options}).")


# ----------------------------------------------------------------------------
# De vorm van een inzending (ontwerp §7.4)
# ----------------------------------------------------------------------------

#: Hooguit zoveel problemen in één melding; de rest wordt geteld.
_MAX_PROBLEMS = 50
#: Hooguit zoveel tekens van een waarde in een melding.
_MAX_SHOWN = 60
#: Hooguit zoveel stappen van een plek in een melding (een diep geneste inzending geeft geen enorme melding).
_MAX_STEPS = 6
#: Een half teken: een los surrogaat. Python bewaart het in een tekst, maar als UTF-8 (hash, database) kan het niet.
_HALF_CHARACTER = re.compile(r"[\ud800-\udfff]")
_HALF_ADVICE = "Dat gebeurt bijvoorbeeld bij een afgekapte emoji. Het is niet op te slaan: vul de tekst opnieuw in."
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

    ``contract`` is ``intake_contract`` in de versie van de inzending (``load("intake_contract", "1.2")``). Alleen
    de vorm telt: onbekende onderdelen, verkeerde soorten waarden, onbekende of hier niet toegestane toestanden, een
    waarde bij een toestand zonder waarde (of geen waarde bij ``answered``), onbekende keuzes en markeringen, te lange
    tekst, te lange lijsten, halve tekens en verwijzingen naar een kaart die niet bestaat. Inhoudelijke regels (IV-01
    … IV-17, welke vragen verplicht zijn) zijn voor ``intake_validate``. Gebruikt door ``submit_questionnaire`` (O1)
    en ``intake_validate`` (E-IN). Tien keer zoveel inzending kost hooguit ongeveer tien keer zoveel tijd.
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
    _check_characters(payload, problems)
    answers = payload.get("answers")
    if isinstance(answers, Mapping):
        checker = _AnswerChecker(rules, problems, card_count=_count_cards(answers, rules.card_sources))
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

    def append_at(self, place: tuple | None, message: str) -> None:
        """Als ``append``, met de plek ervoor; die wordt alleen opgezocht voor een melding die ook getoond wordt."""
        self.append(f"{_place(place)}: {message}" if len(self.items) < _MAX_PROBLEMS else message)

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
    card_sources: tuple[str, ...]  # de vragen waar kaarten bij horen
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
            card_sources = tuple(references["card_sources"])
            special = frozenset(references["special_subjects"])
            id_pattern = re.compile(references["card_id_pattern"])
            version = str(data["contract_version"])
        except (KeyError, TypeError, ValueError, AttributeError, re.error) as exc:
            raise ValidationError(f"Het intakecontract {contract.version} is onvolledig ({exc!r}).") from None
        if version != contract.version:
            raise ValidationError(
                f"Het intakecontract {contract.version} noemt zichzelf versie {version}; dat hoort gelijk te zijn."
            )
        return cls(version, states, markers, fields, shapes, limits, card_sources, special, id_pattern)


def _check_payload_fields(payload: Mapping[str, Any], rules: _ContractRules, problems: _Problems) -> None:
    if "contract_version" not in payload:
        problems.append(f"De inzending noemt geen contract_version (verwacht {rules.version!r}).")
    elif not isinstance(payload["contract_version"], str):
        # 1.2 als getal is niet "1.2": 1.10 en 1.1 zouden als getal hetzelfde zijn (bevinding ST-M6).
        given = payload["contract_version"]
        number = isinstance(given, (int, float)) and not isinstance(given, bool)
        what = f"het getal {_show(given)}" if number else _type_name(given)
        problems.append(f'contract_version moet de tekst "{rules.version}" zijn, niet {what}.')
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


def _check_characters(payload: Mapping[str, Any], problems: _Problems) -> None:
    """Een half teken is een vormfout, in elke tekst en in elke naam van een onderdeel (bevinding ST-M2).

    Zonder deze controle ging zo'n inzending door de vormcontrole en liep pas de hash erna stuk. Loopt elk onderdeel
    één keer af, ook wat het contract niet kent, en zonder recursie: diep genest of een lus is geen probleem.
    """
    seen: dict[int, Any] = {id(payload): payload}
    # Nog na te lopen: (houder, plek). Een plek is (de plek van de houder, stap), en None is de inzending zelf.
    todo: list[tuple[Any, tuple | None]] = [(payload, None)]
    while todo:
        holder, place = todo.pop()
        if isinstance(holder, Mapping):
            parts = ((key, holder[key]) for key in _sorted_keys(holder))
        else:
            parts = enumerate(holder, start=1)
        for step, value in parts:
            if isinstance(step, str) and _HALF_CHARACTER.search(step):
                problems.append_at(place, f"de naam {_show(step)} bevat een half teken. {_HALF_ADVICE}")
            if isinstance(value, str):
                if _HALF_CHARACTER.search(value):
                    problems.append_at((place, step), f"de tekst bevat een half teken. {_HALF_ADVICE}")
            elif isinstance(value, (Mapping, list, tuple)) and id(value) not in seen:
                seen[id(value)] = value
                todo.append((value, (place, step)))


def _place(place: tuple | None) -> str:
    """Waar iets staat, voor in een melding: "Antwoord op 'family_members', nummer 1, 'called_by_child'".

    Net als in de andere meldingen staat ``value`` er niet bij: dat is het antwoord zelf.
    """
    steps: list[Any] = []
    while place is not None:
        place, step = place
        steps.append(step)
    steps.reverse()
    if not steps:
        return "De inzending"
    if steps[0] == "answers" and len(steps) > 1:
        start, rest = f"Antwoord op {_show(steps[1])}", [step for step in steps[2:] if step != "value"]
    else:
        start, rest = f"Onderdeel {_show(steps[0])}", steps[1:]
    shown = [f"nummer {step}" if isinstance(step, int) else _show(step) for step in rest[:_MAX_STEPS]]
    if len(rest) > _MAX_STEPS:
        shown.append("…")
    return ", ".join([start, *shown])


def _count_cards(answers: Mapping[Any, Any], sources: tuple[str, ...]) -> int:
    """Hoeveel kaarten er hooguit in de inzending staan. Naar meer kaarten kan geen lijst verwijzen."""
    count = 0
    for name in sources:
        answer = answers.get(name)
        value = answer.get("value") if isinstance(answer, Mapping) else None
        if isinstance(value, (list, tuple)):
            count += len(value)
        elif isinstance(value, Mapping):
            count += 1
    return count


class _AnswerChecker:
    """Loopt de antwoorden af en verzamelt kaarten en verwijzingen voor de controle daarna."""

    def __init__(self, rules: _ContractRules, problems: _Problems, *, card_count: int) -> None:
        self.rules = rules
        self.problems = problems
        self.card_count = card_count
        self.cards_skipped = False  # een te lange lijst met kaarten is niet nagelopen: niet elk id is bekend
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
        if field.get("card_only"):
            cards = " of ".join(self.rules.card_sources)
            self.problems.append(f"Vraag {name!r} hoort op een kaart ({cards}), niet los in de inzending.")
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
        known = ", ".join(sorted(self.rules.markers))
        if len(markers) > len(self.rules.markers):
            self.problems.append(
                f"{where}: {len(markers)} markeringen, maar er bestaan er maar {len(self.rules.markers)} ({known})."
            )
            return
        seen: set[str] = set()
        for marker in markers:
            if not isinstance(marker, str) or marker not in self.rules.markers:
                self.problems.append(f"{where}: onbekende markering {_show(marker)} (bekend: {known}).")
            elif marker in seen:
                self.problems.append(f"{where}: de markering {marker!r} staat er twee keer in.")
            else:
                seen.add(marker)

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
            self._check_references(where, spec, value)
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
        choices = spec.get("choices", ())
        if len(value) > len(choices):
            self.problems.append(f"{where}: {len(value)} keuzes, maar deze vraag heeft er maar {len(choices)}.")
            return
        seen: list[Any] = []  # hooguit zo lang als de keuzelijst van de vraag
        for item in value:
            if not self._check_choice(where, choices, item):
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
        shape = self._shape(spec)
        if not self._check_count(where, spec, len(value)):
            if any(part.get("type") == "card_id" for part in shape["properties"].values()):
                self.cards_skipped = True
            return
        for number, item in enumerate(value, start=1):
            self._check_object(f"{where}, nummer {number}", shape, item)

    def _check_count(self, where: str, spec: Mapping[str, Any], count: int) -> bool:
        maximum = spec.get("max_items")
        if maximum is not None and count > maximum:
            self.problems.append(f"{where}: {count} stuks; hooguit {maximum}.")
            return False
        return True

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
        elif value in self.rules.fields:
            # Anders is bij een verwijzing niet te zien of de kaart of de vraag bedoeld is (bevinding ST-M5).
            self.problems.append(f"{where}: {value!r} is de sleutel van een vraag en kan geen kaart-id zijn.")

    def _register_card(self, where: str, card_id: str) -> None:
        if (
            not self.rules.id_pattern.fullmatch(card_id)
            or card_id in self.rules.special_subjects
            or card_id in self.rules.fields
        ):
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

    def _check_references(self, where: str, spec: Mapping[str, Any], value: Any) -> None:
        if not isinstance(value, (list, tuple)):
            self.problems.append(f"{where}: de waarde moet een lijst met verwijzingen zijn, niet {_type_name(value)}.")
            return
        # Te lang is te lang: niet nalopen (bevinding ST-M1: 40.000 verwijzingen kostten eerder 9 seconden).
        if not self._check_count(where, spec, len(value)):
            return
        if spec.get("max_items") is None and len(value) > self.card_count:
            sources = " en ".join(self.rules.card_sources)
            self.problems.append(
                f"{where}: meer verwijzingen ({len(value)}) dan kaarten in de inzending ({self.card_count}, "
                f"bij {sources})."
            )
            return
        seen: set[str] = set()
        for item in value:
            if isinstance(item, str) and item in seen:
                self.problems.append(f"{where}: de verwijzing {_show(item)} staat er twee keer in.")
                continue
            self._check_reference(where, item, spec.get("ref", "card"))
            if isinstance(item, str):
                seen.add(item)

    def check_references(self) -> None:
        """Elke verwijzing moet naar een kaart van deze inzending wijzen (of een vaste naam): spec 01 GAP-30."""
        for where, value, kind in self.references:
            if value in self.card_ids:
                continue
            if kind == "subject" and value in self.rules.special_subjects:
                continue
            field = self.rules.fields.get(value) if kind == "detail" else None
            if field is not None and field.get("derived"):
                self.problems.append(
                    f"{where}: verwijst naar {value!r}, maar dat leidt de engine zelf af; de ouder vult het niet in."
                )
                continue
            if field is not None and not field.get("card_only"):
                continue
            if self.cards_skipped:
                continue  # de lijst met kaarten is al geweigerd; of deze kaart erin staat, is niet nagekeken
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
    return sorted(mapping, key=lambda key: (False, key) if isinstance(key, str) else (True, _show(key)))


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
