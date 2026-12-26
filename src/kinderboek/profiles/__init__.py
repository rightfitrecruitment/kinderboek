"""De zes fictieve testprofielen van spec 01 §7, elk in twee varianten (ontwerp §4.7, §7.5 en §17.3).

Alle zes zijn verzonnen (spec 01 §7.1): geen klantgegevens, geen achternamen, geen contactgegevens. Familieleden
hebben alleen een rolwoord ("mama", "opa"); voornamen van familieleden staan hier bewust niet.

Elk profiel bestaat voor twee versies van de vragenlijst (``CONTRACT_VERSIONS``): 1.2 (Standaard V2) in
``data/1.2/<naam>.json`` en 1.1 in ``data/<naam>.json``. Zonder ``contract_version`` krijg je 1.2. De bestanden van 1.1
veranderen niet meer. Een inzending van 1.2 heeft altijd een eigen ``external_id`` (hij eindigt op ``-1.2``) en is dus
nooit dezelfde als die van 1.1.

Wat er in elk bestand staat:

- ``original``: de inzending zoals spec 01 §7.2-7.7 het profiel uit Notion codeert (``contract_version`` en
  ``answers``; in 1.1 bij Levi ook ``summary_confirmed: true`` uit het prototype, zonder hash).
- ``confirmed_additions``: verzonnen antwoorden en de bevestiging (testaanname, niet uit Notion).
  ``load_profile(naam, "confirmed")`` = ``original`` met deze aanvullingen erover, sleutel voor sleutel (per
  antwoord en per onderdeel van de inzending). Zo verschilt de bevestigde variant aantoonbaar alleen in de
  aanvullingen. ``summary_content_hash`` staat in geen bestand: de lader rekent hem uit als ``sha256_json`` van
  de antwoorden (dezelfde rekenwijze als ``kinderboek.core.canonical``), alleen bij de bevestigde variant.
- ``earlier_submissions`` (alleen Levi): hoe de eerste, kortere inzending van dezelfde ouder van de huidige
  afwijkt (welke antwoorden weg zijn, welke anders). Zo'n eerdere versie is nooit bevestigd en heeft dus geen
  samenvatting. De huidige inzending krijgt de volgende intakeversie.
- ``counterexamples`` (alleen Lucas): de oudere Lucas (3,5 jaar) uit Notion, een ánder profiel met een eigen
  ``external_id``, alleen voor de test op profielscheiding (spec 01 §7.5, PL-14).
- ``expected``: wat er met elke variant hoort te gebeuren. In 1.1 ``{"outcome", "reason", "rules", "questions",
  "notes"}`` (spec 01 §7.9), in 1.2 ``{"outcome", "route", "reason", "open_fields", "notes"}``.

Alleen in 1.2:

- ``provenance``: de herkomst van elk antwoord. ``taken_over`` = sleutel en antwoord staan letterlijk zo in dezelfde
  variant van 1.1 (ook wat daar al een testaanname was, zoals de uitleg van een wens). ``converted`` = hetzelfde
  gegeven met een sleutel of keuze van 1.2 (``bruin`` wordt ``brown``). ``fictitious`` = verzonnen voor deze test; is
  één onderdeel verzonnen, dan heet het hele antwoord zo. In ``original``, een eerdere inzending en een tegenvoorbeeld
  staat nooit iets verzonnens: die komen uit 1.1.
- ``not_carried_over``: elk antwoord uit 1.1 dat niet meekomt, met de reden: de vraag is vervallen, of omzetten zou
  gokken zijn ("krullend" zegt niet hoe lang het haar is). De vraag blijft dan open in ``original``.
- ``expected``: ``route`` is de verhaalroute, of ``null`` als die nog niet uit de antwoorden volgt. ``open_fields``
  noemt de verplichte vragen die gesteld worden en geen antwoord hebben, in de volgorde van het contract. Ontbreekt
  ook het ene persoonlijke antwoord dat een verhaal nodig heeft, dan staat daarachter één tekst met de vragen
  waaruit te kiezen is: ``"laughs_about|catchphrase|feelings_observation"``. De ontbrekende bevestiging (vraag 19)
  staat er niet bij: dat is geen antwoord.

Elke ``source_text`` van een overgenomen of omgezet antwoord is letterlijk de tekst die spec 01 citeert, teken voor
teken en zonder enige normalisatie (``tests/test_profiles.py`` en ``tests/test_profiles_v2.py``). Een verzonnen
antwoord heeft geen ``source_text``: er is geen ouder die het zei.

Deze module gebruikt alleen de standaardbibliotheek (ontwerp §2: ``kinderboek.profiles`` importeert niets van
kinderboek). Een fout in de aanroep of in een bestand geeft daarom een ``ValueError`` met een Nederlandse melding.
Elke aanroep leest het bestand opnieuw en geeft nieuwe objecten: wie een profiel wijzigt, wijzigt geen ander.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROFILE_NAMES = ("sophie", "noah", "emma", "lucas", "levi", "mila")
VARIANTS = ("confirmed", "original")
#: De versies van de vragenlijst waarvoor elk profiel een bestand heeft.
CONTRACT_VERSIONS = ("1.1", "1.2")

#: De map met de bestanden: die van 1.1 direct, die van 1.2 in de map ``1.2``. Tests mogen hem tijdelijk vervangen
#: (``monkeypatch``).
_DATA_DIR = Path(__file__).resolve().parent / "data"

_SOURCE = "test"  # de bron van elke inzending van een testprofiel (ontwerp §7.4: lab, webshop of test)
_FILE_KEYS = {
    "1.1": (
        "name", "source", "original", "confirmed_additions", "earlier_submissions", "counterexamples", "expected",
    ),
    "1.2": (
        "name", "contract_version", "source", "original", "confirmed_additions", "earlier_submissions",
        "counterexamples", "provenance", "not_carried_over", "expected",
    ),
}
_ORIGINAL_KEYS = ("contract_version", "answers", "summary_confirmed", "summary_confirmed_at")
_ADDITION_KEYS = ("answers", "summary_confirmed", "summary_confirmed_at")
_EARLIER_KEYS = {
    "1.1": ("intake_version", "drop_answers", "replace_answers", "note"),
    "1.2": ("intake_version", "drop_answers", "replace_answers", "provenance", "note"),
}
_COUNTEREXAMPLE_KEYS = {
    "1.1": ("external_id", "intake_version", "basis", "payload"),
    "1.2": ("external_id", "intake_version", "basis", "payload", "provenance", "not_carried_over"),
}
_EXPECTED_KEYS = {
    "1.1": ("outcome", "reason", "rules", "questions", "notes"),
    "1.2": ("outcome", "route", "reason", "open_fields", "notes"),
}
_OUTCOMES = ("pass", "needs_input", "blocked")
#: De verhaalroutes van Standaard V2 deel 6 (ontwerp §17.3).
_ROUTES = ("news", "waiting", "around_birth", "newborn", "baby_joins_in")
_PROVENANCES = ("taken_over", "converted", "fictitious")
#: Wat uit 1.1 komt: het origineel, een eerdere inzending en een tegenvoorbeeld. Daar is niets voor verzonnen.
_FROM_1_1 = _PROVENANCES[:2]


@dataclass(frozen=True)
class Profile:
    """Eén testprofiel in één variant, klaar om in te zenden."""

    name: str
    variant: str
    submission: dict  # {"source", "external_id", "intake_version", "payload"} (ontwerp §7.4)
    earlier_submissions: tuple[dict, ...]  # lagere intakeversies met dezelfde external_id (alleen Levi)
    counterexamples: tuple[dict, ...]  # andere profielbronnen met een eigen external_id (alleen Lucas)
    expected: dict  # 1.1: {"outcome", "reason", "rules", "questions", "notes"}; 1.2: met "route" en "open_fields"
    source: str  # "docs/specs/01-intake-en-personalisatie.md §7.x", bij 1.2 met waar de omzetting vandaan komt
    contract_version: str = "1.1"
    provenance: Mapping[str, str] = field(default_factory=dict)  # 1.2: antwoord -> taken_over | converted | fictitious
    not_carried_over: tuple[dict, ...] = ()  # 1.2: {"key", "reason"} per antwoord uit 1.1 dat niet meekomt


def load_profile(name: str, variant: str = "confirmed", *, contract_version: str = "1.2") -> Profile:
    """Het profiel ``name`` in de variant ``variant`` (``confirmed`` of ``original``) voor deze vragenlijst.

    ``ValueError`` bij een onbekende naam, variant of versie, of als het bestand niet de afgesproken vorm heeft.
    """
    if not isinstance(name, str) or name not in PROFILE_NAMES:
        raise ValueError(f"Onbekend testprofiel {name!r} (bekend: {', '.join(PROFILE_NAMES)}).")
    if not isinstance(variant, str) or variant not in VARIANTS:
        raise ValueError(f"Onbekende variant {variant!r} van een testprofiel (bekend: {', '.join(VARIANTS)}).")
    if not isinstance(contract_version, str) or contract_version not in CONTRACT_VERSIONS:
        known = ", ".join(repr(version) for version in CONTRACT_VERSIONS)
        raise ValueError(f"Onbekende versie van de vragenlijst {contract_version!r} (bekend, als tekst: {known}).")
    data = _read(name, contract_version)
    payload = _payload(data, variant)
    # Een inzending voor 1.2 is nooit dezelfde als die voor 1.1: dezelfde (source, external_id) zou dat wel zeggen.
    suffix = "" if contract_version == "1.1" else f"-{contract_version}"
    external_id = f"profiel-{name}-{variant}{suffix}"
    earlier = tuple(_earlier_submission(name, spec, payload, external_id) for spec in data["earlier_submissions"])
    current_version = max((item["intake_version"] for item in earlier), default=0) + 1
    submission = {
        "source": _SOURCE,
        "external_id": external_id,
        "intake_version": current_version,
        "payload": payload,
    }
    counterexamples = tuple(
        {
            "source": _SOURCE,
            "external_id": item["external_id"],
            "intake_version": item["intake_version"],
            "payload": copy.deepcopy(item["payload"]),
        }
        for item in data["counterexamples"]
    )
    for item in counterexamples:
        if item["external_id"].startswith("profiel-") or not item["external_id"].endswith(suffix):
            raise ValueError(
                f"Testprofiel {name}: een tegenvoorbeeld heeft een eigen external_id nodig"
                f"{f', die eindigt op {suffix}' if suffix else ''}, niet {item['external_id']!r}."
            )
    provenance = dict(data.get("provenance", {}).get("original", {}))
    if variant == "confirmed":
        provenance.update(data.get("provenance", {}).get("confirmed_additions", {}))
    return Profile(
        name=name,
        variant=variant,
        submission=copy.deepcopy(submission),
        earlier_submissions=copy.deepcopy(earlier),
        counterexamples=counterexamples,
        expected=copy.deepcopy(data["expected"][variant]),
        source=data["source"],
        contract_version=contract_version,
        provenance=provenance,
        not_carried_over=tuple(dict(item) for item in data.get("not_carried_over", ())),
    )


def all_profiles(*, contract_version: str = "1.2") -> list[Profile]:
    """Alle zes profielen in beide varianten: 12 stuks, per profiel eerst ``confirmed``, dan ``original``."""
    return [
        load_profile(name, variant, contract_version=contract_version)
        for name in PROFILE_NAMES
        for variant in VARIANTS
    ]


# ----------------------------------------------------------------------------
# Intern
# ----------------------------------------------------------------------------


def _sha256_json(value: Any) -> str:
    """Zelfde rekenwijze als ``kinderboek.core.canonical.sha256_json`` (deze module mag die niet importeren)."""
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _payload(data: dict, variant: str) -> dict:
    payload = copy.deepcopy(data["original"])
    if variant == "original":
        return payload
    additions = copy.deepcopy(data["confirmed_additions"])
    answers = payload["answers"]
    answers.update(additions.pop("answers"))
    payload.update(additions)
    if payload.get("summary_confirmed") is True:
        payload["summary_content_hash"] = _sha256_json(payload["answers"])
    return payload


def _earlier_submission(name: str, spec: dict, current: dict, external_id: str) -> dict:
    answers = copy.deepcopy(current["answers"])
    for key in spec["drop_answers"]:
        if key not in answers:
            raise ValueError(
                f"Testprofiel {name}: de eerdere inzending laat {key!r} weg, maar dat antwoord is er niet."
            )
        del answers[key]
    for key, answer in spec["replace_answers"].items():
        if key not in answers:
            raise ValueError(
                f"Testprofiel {name}: de eerdere inzending vervangt {key!r}, maar dat antwoord is er niet."
            )
        if answers[key] == answer:
            raise ValueError(f"Testprofiel {name}: de eerdere inzending vervangt {key!r} door hetzelfde antwoord.")
        answers[key] = copy.deepcopy(answer)
    return {
        "source": _SOURCE,
        "external_id": external_id,
        "intake_version": spec["intake_version"],
        # Een eerdere versie is nooit bevestigd: geen summary_* (spec 01 §7.6, testaanname).
        "payload": {"contract_version": current["contract_version"], "answers": answers},
    }


def _read(name: str, version: str) -> dict:
    path = _DATA_DIR / f"{name}.json" if version == "1.1" else _DATA_DIR / version / f"{name}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise ValueError(f"Testprofiel {name} is niet te lezen: {exc}") from None
    problems = _problems(name, version, data)
    if problems:
        raise ValueError(f"Testprofiel {name} heeft niet de afgesproken vorm: " + "; ".join(problems))
    return data


def _problems(name: str, version: str, data: Any) -> list[str]:
    if not isinstance(data, dict):
        return ["het bestand moet één JSON-object zijn"]
    problems = _keys_problems("het bestand", data, _FILE_KEYS[version], required=_FILE_KEYS[version])
    if problems:
        return problems
    if data["name"] != name:
        problems.append(f"'name' is {data['name']!r}, maar het bestand heet {name}.json")
    if data.get("contract_version", version) != version:
        problems.append(f"'contract_version' is {data['contract_version']!r}, maar dit bestand hoort bij {version!r}")
    if not isinstance(data["source"], str) or not data["source"].startswith("docs/specs/01-"):
        problems.append("'source' moet naar spec 01 verwijzen")
    if _has_key(data, "summary_content_hash"):
        problems.append("'summary_content_hash' staat in geen bestand: de lader rekent hem uit")
    problems += _payload_problems("'original'", data["original"], _ORIGINAL_KEYS, ("contract_version", "answers"))
    problems += _payload_problems("'confirmed_additions'", data["confirmed_additions"], _ADDITION_KEYS, ("answers",))
    if not problems:
        original, additions = data["original"], data["confirmed_additions"]
        for key, answer in additions["answers"].items():
            if original["answers"].get(key) == answer:
                problems.append(f"de aanvulling {key!r} is gelijk aan het origineel")
        for key in ("summary_confirmed", "summary_confirmed_at"):
            if key in additions and original.get(key) == additions[key]:
                problems.append(f"de aanvulling {key!r} is gelijk aan het origineel")
        if original["contract_version"] != version:
            problems.append(f"'original' hoort bij vragenlijst {original['contract_version']!r}, niet bij {version!r}")
    problems += _list_problems("'earlier_submissions'", data["earlier_submissions"], _EARLIER_KEYS[version])
    problems += _list_problems("'counterexamples'", data["counterexamples"], _COUNTEREXAMPLE_KEYS[version])
    for item in data["earlier_submissions"] if isinstance(data["earlier_submissions"], list) else ():
        if isinstance(item, dict) and not (
            _is_version(item.get("intake_version"))
            and isinstance(item.get("drop_answers"), list)
            and isinstance(item.get("replace_answers"), dict)
        ):
            problems.append("een eerdere inzending heeft intake_version (≥ 1), drop_answers en replace_answers nodig")
    for item in data["counterexamples"] if isinstance(data["counterexamples"], list) else ():
        if isinstance(item, dict) and not (
            isinstance(item.get("external_id"), str)
            and _is_version(item.get("intake_version"))
            and isinstance(item.get("payload"), dict)
        ):
            problems.append("een tegenvoorbeeld heeft external_id, intake_version (≥ 1) en payload nodig")
    if version != "1.1" and not problems:
        problems += _origin_problems(version, data)
    expected = data["expected"]
    if not isinstance(expected, dict) or set(expected) != set(VARIANTS):
        problems.append(f"'expected' moet precies {', '.join(VARIANTS)} hebben")
    else:
        for variant in VARIANTS:
            problems += _expected_problems(variant, version, expected[variant])
    return problems


def _origin_problems(version: str, data: dict) -> list[str]:
    """Vanaf 1.2: heeft elk antwoord een herkomst, en elk weggelaten antwoord een reden?"""
    problems = _keys_problems(
        "'provenance'", data["provenance"], ("original", "confirmed_additions"),
        required=("original", "confirmed_additions"),
    )
    if not problems:
        for part, allowed in (("original", _FROM_1_1), ("confirmed_additions", _PROVENANCES)):
            problems += _provenance_problems(f"{part!r}", data[part]["answers"], data["provenance"][part], allowed)
    problems += _reasons_problems("het bestand", data["not_carried_over"])
    for item in data["earlier_submissions"]:
        problems += _provenance_problems(
            "een eerdere inzending", item["replace_answers"], item["provenance"], _FROM_1_1
        )
    for item in data["counterexamples"]:
        where = "een tegenvoorbeeld"
        problems += _payload_problems(where, item["payload"], _ORIGINAL_KEYS, ("contract_version", "answers"))
        if problems:
            continue
        payload = item["payload"]
        if payload["contract_version"] != version:
            problems.append(f"{where} hoort bij vragenlijst {payload['contract_version']!r}, niet bij {version!r}")
        problems += _provenance_problems(where, payload["answers"], item["provenance"], _FROM_1_1)
        problems += _reasons_problems(where, item["not_carried_over"])
    return problems


def _provenance_problems(where: str, answers: dict, provenance: Any, allowed: tuple[str, ...]) -> list[str]:
    if not isinstance(provenance, dict):
        return [f"{where}: 'provenance' moet een JSON-object zijn"]
    problems = []
    missing = [key for key in answers if key not in provenance]
    unknown = [key for key in provenance if key not in answers]
    wrong = [key for key, value in provenance.items() if value not in allowed]
    if missing:
        problems.append(f"{where}: geen herkomst bij {', '.join(missing)}")
    if unknown:
        problems.append(f"{where}: herkomst zonder antwoord bij {', '.join(unknown)}")
    if wrong:
        problems.append(f"{where}: de herkomst moet {' of '.join(allowed)} zijn bij {', '.join(wrong)}")
    return problems


def _reasons_problems(where: str, value: Any) -> list[str]:
    problems = _list_problems(f"{where}: 'not_carried_over'", value, ("key", "reason"))
    if problems:
        return problems
    if not all(_is_text(item["key"]) and _is_text(item["reason"]) for item in value):
        problems.append(f"{where}: bij 'not_carried_over' heeft elk antwoord een sleutel en een reden nodig")
    elif len({item["key"] for item in value}) != len(value):
        problems.append(f"{where}: een antwoord staat twee keer in 'not_carried_over'")
    return problems


def _keys_problems(where: str, value: Any, allowed: tuple[str, ...], *, required: tuple[str, ...]) -> list[str]:
    if not isinstance(value, dict):
        return [f"{where} moet een JSON-object zijn"]
    problems = []
    missing = [key for key in required if key not in value]
    unknown = sorted(key for key in value if key not in allowed)
    if missing:
        problems.append(f"{where} mist {', '.join(missing)}")
    if unknown:
        problems.append(f"{where} heeft onbekende onderdelen: {', '.join(unknown)}")
    return problems


def _payload_problems(where: str, value: Any, allowed: tuple[str, ...], required: tuple[str, ...]) -> list[str]:
    problems = _keys_problems(where, value, allowed, required=required)
    if not problems and not isinstance(value["answers"], dict):
        problems.append(f"{where}: 'answers' moet een JSON-object zijn")
    return problems


def _list_problems(where: str, value: Any, allowed: tuple[str, ...]) -> list[str]:
    if not isinstance(value, list):
        return [f"{where} moet een lijst zijn"]
    problems: list[str] = []
    for item in value:
        problems += _keys_problems(f"{where} (een item)", item, allowed, required=allowed)
    return problems


def _expected_problems(variant: str, version: str, value: Any) -> list[str]:
    where = f"'expected.{variant}'"
    problems = _keys_problems(where, value, _EXPECTED_KEYS[version], required=_EXPECTED_KEYS[version])
    if problems:
        return problems
    if value["outcome"] not in _OUTCOMES:
        problems.append(f"{where}: 'outcome' moet {', '.join(_OUTCOMES)} zijn")
    if not isinstance(value["reason"], str) or not isinstance(value["notes"], str):
        problems.append(f"{where}: 'reason' en 'notes' zijn tekst")
    for key in ("rules", "questions") if version == "1.1" else ("open_fields",):
        if not isinstance(value[key], list) or not all(isinstance(item, str) for item in value[key]):
            problems.append(f"{where}: {key!r} is een lijst met tekst")
    if version == "1.1" or problems:
        return problems
    if value["route"] is not None and value["route"] not in _ROUTES:
        problems.append(f"{where}: 'route' moet null zijn of {', '.join(_ROUTES)}")
    if value["outcome"] == "pass" and (value["route"] is None or value["open_fields"]):
        problems.append(f"{where}: bij 'pass' hoort een route, en er staat geen vraag meer open")
    return problems


def _has_key(value: Any, key: str) -> bool:
    if isinstance(value, dict):
        return key in value or any(_has_key(item, key) for item in value.values())
    if isinstance(value, list):
        return any(_has_key(item, key) for item in value)
    return False


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_version(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1
