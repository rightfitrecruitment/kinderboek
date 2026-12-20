"""De zes fictieve testprofielen van spec 01 §7, elk in twee varianten (ontwerp §4.7 en §7.5).

Alle zes zijn verzonnen (spec 01 §7.1): geen klantgegevens, geen achternamen, geen contactgegevens. Familieleden
hebben alleen een rolwoord ("mama", "opa"); voornamen van familieleden staan hier bewust niet.

Een bestand ``data/<naam>.json`` heeft precies zeven onderdelen::

    {"name", "source", "original", "confirmed_additions", "earlier_submissions", "counterexamples", "expected"}

- ``original``: de inzending zoals spec 01 §7.2-7.7 het profiel uit Notion codeert (``contract_version`` en
  ``answers``; bij Levi ook ``summary_confirmed: true`` uit het prototype, zonder hash).
- ``confirmed_additions``: het blok "Bevestigde testvariant" van spec 01 (testaanname, niet uit Notion).
  ``load_profile(naam, "confirmed")`` = ``original`` met deze aanvullingen erover, sleutel voor sleutel (per
  antwoord en per onderdeel van de inzending). Zo verschilt de bevestigde variant aantoonbaar alleen in de
  aanvullingen. ``summary_content_hash`` staat in geen bestand: de lader rekent hem uit als ``sha256_json`` van
  de antwoorden (dezelfde rekenwijze als ``kinderboek.core.canonical``), alleen bij de bevestigde variant.
- ``earlier_submissions`` (alleen Levi): hoe de eerste, kortere inzending van dezelfde ouder van de huidige
  afwijkt (welke antwoorden weg zijn, welke anders). Zo'n eerdere versie is nooit bevestigd en heeft dus geen
  samenvatting. De huidige inzending krijgt de volgende intakeversie.
- ``counterexamples`` (alleen Lucas): de oudere Lucas (3,5 jaar) uit Notion, een ánder profiel met een eigen
  ``external_id``, alleen voor de test op profielscheiding (spec 01 §7.5, PL-14).
- ``expected``: per variant ``{"outcome", "reason", "rules", "questions", "notes"}`` (spec 01 §7.9).

Elke ``source_text`` is letterlijk de tekst die spec 01 citeert, teken voor teken en zonder enige normalisatie;
ook elke andere tekst in de antwoorden komt zo uit spec 01 (``tests/test_profiles.py::test_quotes_verbatim_in_spec01``
en ``::test_every_text_comes_from_spec01``).

Deze module gebruikt alleen de standaardbibliotheek (ontwerp §2: ``kinderboek.profiles`` importeert niets van
kinderboek). Een fout in de aanroep of in een bestand geeft daarom een ``ValueError`` met een Nederlandse melding.
Elke aanroep leest het bestand opnieuw en geeft nieuwe objecten: wie een profiel wijzigt, wijzigt geen ander.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROFILE_NAMES = ("sophie", "noah", "emma", "lucas", "levi", "mila")
VARIANTS = ("confirmed", "original")

#: De map met de zes bestanden. Tests mogen hem tijdelijk vervangen (``monkeypatch``).
_DATA_DIR = Path(__file__).resolve().parent / "data"

_SOURCE = "test"  # de bron van elke inzending van een testprofiel (ontwerp §7.4: lab, webshop of test)
_FILE_KEYS = (
    "name", "source", "original", "confirmed_additions", "earlier_submissions", "counterexamples", "expected",
)
_ORIGINAL_KEYS = ("contract_version", "answers", "summary_confirmed", "summary_confirmed_at")
_ADDITION_KEYS = ("answers", "summary_confirmed", "summary_confirmed_at")
_EARLIER_KEYS = ("intake_version", "drop_answers", "replace_answers", "note")
_COUNTEREXAMPLE_KEYS = ("external_id", "intake_version", "basis", "payload")
_EXPECTED_KEYS = ("outcome", "reason", "rules", "questions", "notes")
_OUTCOMES = ("pass", "needs_input", "blocked")


@dataclass(frozen=True)
class Profile:
    """Eén testprofiel in één variant, klaar om in te zenden."""

    name: str
    variant: str
    submission: dict  # {"source", "external_id", "intake_version", "payload"} (ontwerp §7.4)
    earlier_submissions: tuple[dict, ...]  # lagere intakeversies met dezelfde external_id (alleen Levi)
    counterexamples: tuple[dict, ...]  # andere profielbronnen met een eigen external_id (alleen Lucas)
    expected: dict  # {"outcome", "reason", "rules", "questions", "notes"}
    source: str  # "docs/specs/01-intake-en-personalisatie.md §7.x"


def load_profile(name: str, variant: str = "confirmed") -> Profile:
    """Het profiel ``name`` in de variant ``variant`` (``confirmed`` of ``original``).

    ``ValueError`` bij een onbekende naam of variant, of als het bestand niet de afgesproken vorm heeft.
    """
    if not isinstance(name, str) or name not in PROFILE_NAMES:
        raise ValueError(f"Onbekend testprofiel {name!r} (bekend: {', '.join(PROFILE_NAMES)}).")
    if not isinstance(variant, str) or variant not in VARIANTS:
        raise ValueError(f"Onbekende variant {variant!r} van een testprofiel (bekend: {', '.join(VARIANTS)}).")
    data = _read(name)
    payload = _payload(data, variant)
    external_id = f"profiel-{name}-{variant}"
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
        if item["external_id"].startswith("profiel-"):
            raise ValueError(
                f"Testprofiel {name}: een tegenvoorbeeld heeft een eigen external_id nodig, niet "
                f"{item['external_id']!r}."
            )
    return Profile(
        name=name,
        variant=variant,
        submission=copy.deepcopy(submission),
        earlier_submissions=copy.deepcopy(earlier),
        counterexamples=counterexamples,
        expected=copy.deepcopy(data["expected"][variant]),
        source=data["source"],
    )


def all_profiles() -> list[Profile]:
    """Alle zes profielen in beide varianten: 12 stuks, per profiel eerst ``confirmed``, dan ``original``."""
    return [load_profile(name, variant) for name in PROFILE_NAMES for variant in VARIANTS]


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


def _read(name: str) -> dict:
    path = _DATA_DIR / f"{name}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise ValueError(f"Testprofiel {name} is niet te lezen: {exc}") from None
    problems = _problems(name, data)
    if problems:
        raise ValueError(f"Testprofiel {name} heeft niet de afgesproken vorm: " + "; ".join(problems))
    return data


def _problems(name: str, data: Any) -> list[str]:
    if not isinstance(data, dict):
        return ["het bestand moet één JSON-object zijn"]
    problems = _keys_problems("het bestand", data, _FILE_KEYS, required=_FILE_KEYS)
    if problems:
        return problems
    if data["name"] != name:
        problems.append(f"'name' is {data['name']!r}, maar het bestand heet {name}.json")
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
    problems += _list_problems("'earlier_submissions'", data["earlier_submissions"], _EARLIER_KEYS)
    problems += _list_problems("'counterexamples'", data["counterexamples"], _COUNTEREXAMPLE_KEYS)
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
    expected = data["expected"]
    if not isinstance(expected, dict) or set(expected) != set(VARIANTS):
        problems.append(f"'expected' moet precies {', '.join(VARIANTS)} hebben")
    else:
        for variant in VARIANTS:
            problems += _expected_problems(variant, expected[variant])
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


def _expected_problems(variant: str, value: Any) -> list[str]:
    where = f"'expected.{variant}'"
    problems = _keys_problems(where, value, _EXPECTED_KEYS, required=_EXPECTED_KEYS)
    if problems:
        return problems
    if value["outcome"] not in _OUTCOMES:
        problems.append(f"{where}: 'outcome' moet {', '.join(_OUTCOMES)} zijn")
    if not isinstance(value["reason"], str) or not isinstance(value["notes"], str):
        problems.append(f"{where}: 'reason' en 'notes' zijn tekst")
    for key in ("rules", "questions"):
        if not isinstance(value[key], list) or not all(isinstance(item, str) for item in value[key]):
            problems.append(f"{where}: {key!r} is een lijst met tekst")
    return problems


def _has_key(value: Any, key: str) -> bool:
    if isinstance(value, dict):
        return key in value or any(_has_key(item, key) for item in value.values())
    if isinstance(value, list):
        return any(_has_key(item, key) for item in value)
    return False


def _is_version(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1
