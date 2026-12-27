"""Tests voor de standaarden en de vormcontrole van een inzending (pakket ST; ontwerp §4.7 en §7).

De vormcontrole wordt hier met vragenlijst 1.1 getest; die van 1.2 en de standaarden van ronde 5a staan in
``tests/test_standards_v2.py``.

Een standaard is een onveranderlijk JSON-bestand met een versie. Deze tests bewijzen: de lader kiest de hoogste
versie op getal, weigert een veranderd of kapot bestand, de vier bestanden van ST zijn voorlopig en vastgepind, en
``check_intake_shape`` laat alle testprofielen door en weigert elke vormfout met een Nederlandse melding.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
from pathlib import Path
from types import MappingProxyType

import pytest
import schema_rows as rows

from kinderboek import profiles
from kinderboek.core import Backend, taxonomy
from kinderboek.core.canonical import sha256_json
from kinderboek.core.errors import ValidationError
from kinderboek.engine import standards
from kinderboek.engine.printspec import PrintSpec
from kinderboek.engine.standards import (
    Standard,
    StandardSet,
    available,
    check_intake_shape,
    default_pins,
    load,
    load_set,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "kinderboek" / "engine" / "standards" / "data"
SPEC01 = ROOT / "docs" / "specs" / "01-intake-en-personalisatie.md"
SPEC03 = ROOT / "docs" / "specs" / "03-beeld-qa-en-opmaak.md"
SPEC04 = ROOT / "docs" / "specs" / "04-externe-diensten.md"
OPDRACHT = ROOT / "docs" / "OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md"

#: De vier bestanden van pakket ST: (``Standard.sha256`` = ``sha256_json`` van het hele bestand, wat een productie
#: vastlegt; sha256 van de bytes van het bestand). Een gepubliceerde standaard verandert nooit (ontwerp §7.1): wie
#: iets wil veranderen, maakt een nieuwe versie (en goedkeuren = een nieuwe versie met dezelfde ``data``).
PINNED = {
    "intake_contract@1.1": (
        "c14dca3f0c4a85b364688f564aaabf5b39c365b43823a0779cf8693f45b0e955",
        "a537100478f2d327da9589b96ab7e32f145207725bac37d9cb6413123299ce66",
    ),
    "reference_roles@0.1": (
        "9e8928b828465c5c903e451be5aef69aa02219c3f42c141a0c9abd984e1fbded",
        "17b377e0879ed133da826cb068801aa91bafff7b417e17cb660ce75573464da8",
    ),
    "page_plan@0.1": (
        "57fd911a5012e9bfa7cc999e6c22a4aad31707995db7b02b1bf85421a1480a7c",
        "1a2bf92ed863b4ffe56b981367c5ba073fb7f6874037e69b615324a01b788aae",
    ),
    "pricing@0.1": (
        "e1810b9eacfa22c671027199d7f2da6694bfa65fbf15473a7c56083e71aa1b26",
        "bafb4bc0fedb32175d72ce392f1e21c4a1e0e4bf329829b63a0e19e4be0d5e30",
    ),
}
ST_KEYS = ("intake_contract", "page_plan", "pricing", "reference_roles")


def contract() -> Standard:
    return load("intake_contract", "1.1")


def normalized(text: str) -> str:
    """Witruimte (spaties, regeleinden) telt als één spatie: zo staat een citaat over twee regels ook goed."""
    return " ".join(text.split())


@pytest.fixture
def scratch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Een lege map met standaarden in plaats van de echte (de lader leest ``_DATA_DIR`` bij elke aanroep)."""
    directory = tmp_path / "standaarden"
    directory.mkdir()
    monkeypatch.setattr(standards, "_DATA_DIR", directory)
    return directory


def write(directory: Path, key: str, version: str, **overrides: object) -> Path:
    document = {"key": key, "version": version, "status": "provisional", "source": "proef", "data": {"v": version}}
    document.update(overrides)
    path = directory / f"{key}@{version}.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


# ----------------------------------------------------------------------------
# De lader
# ----------------------------------------------------------------------------


def test_load_highest_version(scratch: Path) -> None:
    # Bewust door elkaar aangemaakt: de volgorde op schijf telt niet, alleen MAJOR en MINOR als getallen.
    for version in ("0.10", "0.2", "0.9"):
        write(scratch, "alpha", version)
    for version in ("1.0", "0.12"):
        write(scratch, "beta", version)
    # Telt niet mee: een versie met een voorloopnul, een andere naam, een andere extensie, een map.
    write(scratch, "beta", "1.01")
    (scratch / "beta@01.0.json").write_text("{}", encoding="utf-8")
    (scratch / "Beta@9.9.json").write_text("{}", encoding="utf-8")
    (scratch / "beta@9.9.json.bak").write_text("{}", encoding="utf-8")
    (scratch / "beta@9.9.JSON").write_text("{}", encoding="utf-8")
    (scratch / "gamma@1.0.json").mkdir()

    assert available() == {"alpha": ("0.2", "0.9", "0.10"), "beta": ("0.12", "1.0")}
    assert load("alpha").version == "0.10"  # 10 > 9: getallen, geen tekst
    assert load("beta").version == "1.0"  # MAJOR telt eerst
    assert load("alpha", "0.9").data == {"v": "0.9"}
    assert default_pins() == {
        "alpha": {"version": "0.10", "sha256": load("alpha", "0.10").sha256},
        "beta": {"version": "1.0", "sha256": load("beta", "1.0").sha256},
    }
    # Steeds hetzelfde antwoord.
    assert [load("alpha").sha256 for _ in range(3)] == [load("alpha", "0.10").sha256] * 3


def test_load_reads_whole_file(scratch: Path) -> None:
    path = write(scratch, "alpha", "1.2", status="approved", source="docs/x.md §1", data={"a": [1, 2]})
    standard = load("alpha")
    assert standard == Standard(
        key="alpha",
        version="1.2",
        status="approved",
        source="docs/x.md §1",
        data={"a": [1, 2]},
        sha256=sha256_json(json.loads(path.read_text(encoding="utf-8"))),
    )


def test_real_standards_of_st_available() -> None:
    found = available()
    for name in PINNED:
        key, version = name.split("@")
        assert version in found[key]
    assert load("intake_contract", "1.1").key == "intake_contract"


@pytest.mark.parametrize("key", ["../alpha", "alpha/../beta", "alpha@0.1", "", "Alpha", "1alpha", None, 5, "a" * 65])
def test_load_refuses_invalid_key(scratch: Path, key: object) -> None:
    write(scratch, "alpha", "0.1")
    with pytest.raises(ValidationError, match="Ongeldige sleutel van een standaard"):
        load(key)  # type: ignore[arg-type]


@pytest.mark.parametrize("version", ["1", "1.01", "01.1", "1.1.1", "../0.1", "0.1 ", 0.1, "1.x"])
def test_load_refuses_invalid_version(scratch: Path, version: object) -> None:
    write(scratch, "alpha", "0.1")
    with pytest.raises(ValidationError, match="Ongeldige versie van standaard 'alpha'"):
        load("alpha", version)  # type: ignore[arg-type]


def test_load_refuses_unknown_key_and_version(scratch: Path) -> None:
    write(scratch, "alpha", "0.1")
    write(scratch, "alpha", "0.2")
    with pytest.raises(ValidationError, match="Er is geen standaard 'beta'"):
        load("beta")
    with pytest.raises(ValidationError, match=r"Standaard 'alpha' heeft geen versie 0\.3 \(wel: 0\.1, 0\.2\)"):
        load("alpha", "0.3")


BROKEN_FILES = {
    "geen JSON": ("{niet: json}", "geen geldige JSON"),
    "dubbele sleutel": ('{"key": "alpha", "key": "alpha"}', "twee keer"),
    "NaN": ('{"key": "alpha", "version": "0.1", "status": "provisional", "source": "x", "data": {"x": NaN}}', "NaN"),
    "geen object": ("[1, 2]", "één JSON-object"),
    "onderdeel ontbreekt": ('{"key": "alpha", "version": "0.1", "status": "provisional", "source": "x"}', "ontbreken"),
    "onbekend onderdeel": (
        '{"key": "alpha", "version": "0.1", "status": "provisional", "source": "x", "data": {}, "extra": 1}',
        "onbekende onderdelen: extra",
    ),
    "andere sleutel": (
        '{"key": "beta", "version": "0.1", "status": "provisional", "source": "x", "data": {}}',
        "bestandsnaam zegt 'alpha'",
    ),
    "andere versie": (
        '{"key": "alpha", "version": "0.2", "status": "provisional", "source": "x", "data": {}}',
        "bestandsnaam zegt '0.1'",
    ),
    "onbekende status": (
        '{"key": "alpha", "version": "0.1", "status": "final", "source": "x", "data": {}}',
        "'status' moet 'provisional' of 'approved' zijn",
    ),
    "lege bron": (
        '{"key": "alpha", "version": "0.1", "status": "provisional", "source": "  ", "data": {}}',
        "'source' moet een niet-lege tekst zijn",
    ),
    "data geen object": (
        '{"key": "alpha", "version": "0.1", "status": "provisional", "source": "x", "data": [1]}',
        "'data' moet een JSON-object zijn",
    ),
}


@pytest.mark.parametrize("case", list(BROKEN_FILES))
def test_load_refuses_broken_file(scratch: Path, case: str) -> None:
    text, fragment = BROKEN_FILES[case]
    (scratch / "alpha@0.1.json").write_text(text, encoding="utf-8")
    with pytest.raises(ValidationError) as caught:
        load("alpha")
    assert str(caught.value).startswith("Standaard alpha@0.1 ")
    assert fragment in str(caught.value)


def test_load_refuses_file_that_is_not_utf8(scratch: Path) -> None:
    (scratch / "alpha@0.1.json").write_bytes(b'{"key": "\xff"}')
    with pytest.raises(ValidationError, match="Standaard alpha@0.1 is niet te lezen"):
        load("alpha")


def test_load_set_rejects_changed_sha(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copied = tmp_path / "data"
    shutil.copytree(DATA, copied)
    monkeypatch.setattr(standards, "_DATA_DIR", copied)
    pins = default_pins()
    assert load_set(pins).pins() == pins

    # Dezelfde inhoud, anders opgemaakt: dezelfde standaard (de sha256 gaat over de inhoud, sha256_json). Dat een
    # eigen bestand ook geen spatie verandert, bewaakt test_own_files_pinned met de sha256 van de bytes.
    # De versies komen uit de vastlegging, niet uit deze test: elk pakket mag een hogere versie toevoegen.
    pricing = f"pricing@{pins['pricing']['version']}"
    path = copied / f"{pricing}.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(document, indent=4), encoding="utf-8")
    assert load_set(pins).pins() == pins

    # Eén prijs anders: de productie die dit bestand vastlegde, weigert het.
    document["data"]["prices"][0]["output_micros_per_mtok"] += 1
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValidationError) as caught:
        load_set(pins)
    message = str(caught.value)
    assert f"{pricing} is veranderd" in message
    assert pins["pricing"]["sha256"] in message
    assert "maak een nieuwe versie" in message

    # Een vastgelegde standaard die weg is (elke versie ervan): ook geweigerd, met de sleutel in de melding.
    for page_plan in list(copied.glob("page_plan@*.json")):
        page_plan.rename(page_plan.with_suffix(".json.weg"))
    with pytest.raises(ValidationError, match="Er is geen standaard 'page_plan'"):
        load_set({"page_plan": pins["page_plan"]})


@pytest.mark.parametrize(
    ("pins", "fragment"),
    [
        ([("pricing", "0.1")], "overzicht per sleutel"),
        ({"pricing": {"version": "0.1"}}, "precies 'version' en 'sha256'"),
        ({"pricing": {"version": "0.1", "sha256": "0" * 64, "status": "approved"}}, "precies 'version' en 'sha256'"),
        ({"pricing": {"version": "0.1", "sha256": "ABC"}}, "geen geldige sha256"),
        ({"pricing": {"version": "0.1", "sha256": "A" * 64}}, "geen geldige sha256"),
        ({"pricing": "0.1"}, "precies 'version' en 'sha256'"),
        ({"../pricing": {"version": "0.1", "sha256": "0" * 64}}, "Ongeldige sleutel"),
        ({"bestaat_niet": {"version": "0.1", "sha256": "0" * 64}}, "Er is geen standaard 'bestaat_niet'"),
        ({"pricing": {"version": "9.9", "sha256": "0" * 64}}, "heeft geen versie 9.9"),
        ({"pricing": {"version": "0.1", "sha256": "0" * 64}}, "is veranderd"),
    ],
)
def test_load_set_refuses_bad_pins(pins: object, fragment: str) -> None:
    with pytest.raises(ValidationError) as caught:
        load_set(pins)  # type: ignore[arg-type]
    assert fragment in str(caught.value)


def test_standard_set() -> None:
    pins = default_pins()
    production = load_set(pins)
    assert production.get("pricing") == load("pricing", pins["pricing"]["version"])
    assert production.pins() == pins
    assert list(production.pins()) == sorted(pins)
    # Alle vier standaarden van ST zijn voorlopig; not_approved() noemt ze (gesorteerd).
    assert set(ST_KEYS) <= set(production.not_approved())
    assert list(production.not_approved()) == sorted(production.not_approved())
    with pytest.raises(ValidationError, match="Standaard 'bestaat_niet' hoort niet bij deze productie"):
        production.get("bestaat_niet")
    with pytest.raises(ValidationError, match="hoort niet bij deze productie"):
        production.get(["geen", "tekst"])  # type: ignore[arg-type]
    # Alleen-lezen: een set verandert niet onder een productie door.
    assert isinstance(production.standards, MappingProxyType)
    with pytest.raises(TypeError):
        production.standards["pricing"] = production.get("pricing")  # type: ignore[index]

    approved = Standard("alpha", "1.0", "approved", "proef", {}, "0" * 64)
    provisional = Standard("beta", "0.1", "provisional", "proef", {}, "1" * 64)
    mixed = StandardSet({"beta": provisional, "alpha": approved})
    assert mixed.not_approved() == ("beta",)
    assert mixed.pins() == {
        "alpha": {"version": "1.0", "sha256": "0" * 64}, "beta": {"version": "0.1", "sha256": "1" * 64},
    }
    assert StandardSet({}).not_approved() == ()
    with pytest.raises(ValidationError, match="Standaard 'alpha' hoort niet bij deze productie \\(vastgelegd: geen\\)"):
        StandardSet({}).get("alpha")


def test_standard_set_refuses_wrong_entries() -> None:
    approved = Standard("alpha", "1.0", "approved", "proef", {}, "0" * 64)
    with pytest.raises(ValidationError, match="verkeerde sleutel 'beta'"):
        StandardSet({"beta": approved})
    with pytest.raises(ValidationError, match="staat geen standaard"):
        StandardSet({"alpha": {"version": "1.0"}})  # type: ignore[dict-item]
    with pytest.raises(ValidationError, match="overzicht per sleutel"):
        StandardSet([approved])  # type: ignore[arg-type]


# ----------------------------------------------------------------------------
# De bestanden van ST
# ----------------------------------------------------------------------------


def test_file_shape_and_provisional() -> None:
    pattern = re.compile(r"([a-z][a-z0-9_]{0,63})@((?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))\.json")
    names = {path.name for path in DATA.iterdir()}
    for name in PINNED:
        assert f"{name}.json" in names
    for name in PINNED:
        path = DATA / f"{name}.json"
        match = pattern.fullmatch(path.name)
        assert match, path.name
        document = json.loads(path.read_text(encoding="utf-8"))
        assert list(document) == ["key", "version", "status", "source", "data"]
        assert (document["key"], document["version"]) == (match[1], match[2])
        # Alles begint voorlopig (ontwerp §7.1): ook wat een spec VASTGESTELD noemt.
        assert document["status"] == "provisional", name
        assert isinstance(document["data"], dict) and document["data"], name
        assert "version" not in document["data"], f"{name}: data bevat nooit de eigen versie (goedkeuren kopieert data)"
        # Elke bron bestaat in de repository.
        sources = re.findall(r"docs/[A-Za-z0-9_./-]+\.md", document["source"])
        assert sources, name
        for source in sources:
            assert (ROOT / source).is_file(), f"{name}: bron {source} bestaat niet"
        # Niets in een voorlopige standaard doet zich voor als goedgekeurd.
        text = path.read_text(encoding="utf-8").lower()
        assert "approved" not in text.replace('"status": "provisional"', "")
        assert "goedgekeurd" not in text
        # Geen adressen van websites in een standaard (bronnen zijn documenten in de repository).
        assert "http" not in text and "www." not in text
        standard = load(document["key"], document["version"])
        assert standard.status == "provisional"
    production = load_set(default_pins())
    assert set(ST_KEYS) <= set(production.not_approved())


def test_own_files_pinned() -> None:
    for name, (content_sha, byte_sha) in PINNED.items():
        key, version = name.split("@")
        assert load(key, version).sha256 == content_sha, f"{name} is veranderd: maak een nieuwe versie"
        assert hashlib.sha256((DATA / f"{name}.json").read_bytes()).hexdigest() == byte_sha, name


# ----------------------------------------------------------------------------
# Het intakecontract
# ----------------------------------------------------------------------------


def spec01_section_2_4() -> str:
    text = SPEC01.read_text(encoding="utf-8")
    return text[text.index("### 2.4 De 18 vraaggroepen") : text.index("### 2.5 ")]


def test_contract_fields_match_spec01_2_4() -> None:
    """Elke sleutel uit de tabellen van spec 01 §2.4 is een veld van het contract, en omgekeerd."""
    fields = contract().data["fields"]
    keys = set()
    for line in spec01_section_2_4().splitlines():
        found = re.match(r"\| `([^`]+)`", line)
        if found:
            keys.add(found[1].removesuffix("[]"))
    # Onderdelen van een kaart of lijst (family_members[].role, ...) zijn vormen (shapes) van het contract.
    parts = {key for key in keys if "[]." in key or key.endswith(".*")}
    payload_fields = {"summary_confirmed", "summary_confirmed_at", "summary_content_hash"}
    assert payload_fields <= keys
    assert set(contract().data["payload_fields"]) == {"contract_version", "answers", *payload_fields}
    not_in_contract = {entry["key"] for entry in contract().data["not_in_contract"]}
    assert "reference_photo" in keys & not_in_contract
    # plan_certainty is een onderdeel van de antwoorden op vraaggroep 7 (vorm care en meeting).
    assert set(contract().data["shapes"]["care"]["properties"]["plan_certainty"]["choices"]) == {
        "expected", "uncertain", "happened",
    }
    assert keys - parts - payload_fields - {"reference_photo", "plan_certainty"} == set(fields)


def test_contract_choices_match_spec01_2_4() -> None:
    """De keuzes van elke keuzevraag zijn precies die van spec 01 §2.4; "onbekend" en "weet nog niet" van een
    enkelvoudige vraag zijn een toestand van het antwoord."""
    fields = contract().data["fields"]
    checked = []
    for line in spec01_section_2_4().splitlines():
        found = re.match(r"\| `([^`]+)`", line)
        if not found:
            continue
        key = found[1].removesuffix("[]")
        field = fields.get(key)
        if field is None or field["type"] not in ("choice", "multi_choice") or field.get("derived"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        tokens = set(re.findall(r"`([^`]+)`", cells[2]))
        choices = {str(choice) for choice in field["choices"]}
        assert choices <= tokens, key
        assert tokens - choices <= set(field["states"]), key
        checked.append(key)
    # Elke keuzevraag van het contract (behalve het afgeleide concerns_basis) is zo nagelopen.
    assert sorted(checked) == sorted(
        key for key, field in fields.items() if field["type"] in ("choice", "multi_choice") and not field.get("derived")
    )
    assert len(checked) == 10


def test_contract_is_consistent() -> None:
    data = contract().data
    fields, shapes = data["fields"], data["shapes"]
    states = data["answer_states"]
    assert data["contract_version"] == contract().version == "1.1"
    assert set(states) == {
        "answered", "unknown", "not_answered", "not_applicable", "no_preference", "not_decided", "design_freely",
    }
    assert [name for name, spec in states.items() if spec["has_value"]] == ["answered"]
    assert set(data["markers"]) == {"vague", "conflict"}
    assert data["limits"] == {"text_max_length": 80, "long_max_length": 500}
    # 18 vraaggroepen over 5 schermen; elk veld in precies één groep.
    groups = data["question_groups"]
    assert [group["group"] for group in groups] == list(range(1, 19))
    assert {group["screen"] for group in groups} == {1, 2, 3, 4, 5}
    listed = [key for group in groups for key in group["fields"]]
    assert sorted(listed) == sorted(fields)
    for group in groups:
        for key in group["fields"]:
            assert fields[key]["group"] == group["group"]
    # Aangescherpt: "integer" komt in contract 1.1 nergens voor en de vormcontrole kent die soort dus niet meer
    # (een soort die ze niet kent, geeft een ValidationError; zie test_check_needs_the_contract).
    for key, field in fields.items():
        assert field["type"] in ("text", "long", "choice", "multi_choice", "list", "object"), key
        assert set(field["states"]) <= set(states), key
        assert field["label"].strip(), key
        assert field["fact_class"] is None or field["fact_class"] in data["fact_classes"], key
        if field["type"] in ("list", "object"):
            assert field["shape"] in shapes, key
        for option, state in field.get("same_as_state", {}).items():
            assert option in field["choices"] and state in field["states"], key
    # Toestanden die maar bij één soort vraag horen.
    with_state = {name: sorted(key for key, f in fields.items() if name in f["states"]) for name in states}
    assert with_state["no_preference"] == ["parent_goals"]
    assert with_state["not_decided"] == ["usage_moment"]
    assert with_state["design_freely"] == sorted(
        f"appearance.{part}" for part in ("hair_color", "hair_style", "skin_tone", "eye_color")
    )
    # De keuzes per babyfase en de momenten met geboorte of kennismaking (GAP-05) komen uit de keuzelijst.
    usage = fields["usage_moment"]
    assert set(usage["choices_by_phase"]) == set(fields["baby_phase"]["choices"])
    assert sorted(sum(usage["choices_by_phase"].values(), [])) == sorted(usage["choices"])
    assert set(usage["birth_or_meeting_moments"]) <= set(usage["choices"])
    # Verwijzingen: kaarten komen uit family_members en pet; de vaste namen zijn geen geldige kaart.
    assert data["references"]["card_sources"] == ["family_members", "pet"]
    assert shapes["pet_card"]["properties"]["kind"]["choices"] == ["pet"]
    assert fields["interests"]["max_items"] == fields["must_have_details"]["max_items"] == 3
    assert fields["concerns_basis"]["derived"] is True
    # Elke soort binnen een vorm is er een die de vormcontrole kent.
    for name, shape in shapes.items():
        for part, spec in shape["properties"].items():
            assert spec["type"] in (
                "text", "long", "bool", "choice", "card_id", "ref", "refs", "answers",
            ), (name, part)


DESIGN_EXAMPLE_ANSWERS = {
    "child_name": {"state": "answered", "value": "Sophie", "source_text": "Sophie"},
    "child_age": {"state": "answered", "value": 5},
    "usage_moment": {"state": "not_decided"},
    "appearance.hair_color": {"state": "design_freely"},
    "family_members": {"state": "answered", "value": [
        {"kind": "person", "role": "mother", "called_by_child": "mama", "name": "",
         "appearance": {"hair_color": {"state": "unknown"}}}]},
    "must_avoid": {"state": "answered", "value": "…", "source_text": "…", "markers": ["vague"]},
}


def design_example() -> dict:
    """Het voorbeeld van ontwerp §7.4, letterlijk."""
    answers = copy.deepcopy(DESIGN_EXAMPLE_ANSWERS)
    return {
        "contract_version": "1.1",
        "answers": answers,
        "summary_confirmed": True,
        "summary_confirmed_at": "2026-12-18T10:00:00Z",
        "summary_content_hash": sha256_json(answers),
    }


def test_shape_accepts_all_profiles() -> None:
    checked = 0
    # Bewust 1.1: zonder versie geeft all_profiles sinds ronde 5a de profielen van vragenlijst 1.2.
    for profile in profiles.all_profiles(contract_version="1.1"):
        for submission in (profile.submission, *profile.earlier_submissions, *profile.counterexamples):
            problems = check_intake_shape(submission["payload"], contract())
            assert problems == [], (profile.name, profile.variant, submission["external_id"], problems)
            checked += 1
    assert checked == 12 + 2 + 2  # twaalf profielen, Levi versie 1 (twee varianten), de oudere Lucas (twee)
    assert check_intake_shape(design_example(), contract()) == []
    # Zonder antwoorden is de vorm ook goed: wat ontbreekt, beoordeelt intake_validate (IV-01 …).
    assert check_intake_shape({"contract_version": "1.1", "answers": {}}, contract()) == []


def sophie() -> dict:
    """Een inzending van 1.1 met elke soort waarde (kaarten, verwijzingen, lijsten, uitleg, toestemming)."""
    return profiles.load_profile("sophie", contract_version="1.1").submission["payload"]


def answers_of(payload: dict) -> dict:
    return payload["answers"]


def mutation(function):
    """Pas een kopie van Sophie (bevestigd) aan en geef haar terug."""

    def make() -> object:
        payload = sophie()
        result = function(payload)
        return payload if result is None else result

    return make


def _walk(target: object, steps: list[str]) -> tuple[object, object]:
    """Loop een pad af ('/' tussen de stappen; een getal is een plek in een lijst); geeft (houder, laatste stap)."""
    *path, last = steps
    for step in path:
        target = target[int(step)] if isinstance(target, list) else target[step]  # type: ignore[index]
    return target, (int(last) if isinstance(target, list) else last)


def _set(path: str, value: object):
    """Zet ``answers/<veld>/...`` op ``value``."""

    def change(payload: dict) -> None:
        holder, last = _walk(payload["answers"], path.split("/"))
        holder[last] = value  # type: ignore[index]

    return change


def _without(path: str):
    """Haal ``<pad>`` weg (het pad begint bij de inzending zelf)."""

    def change(payload: dict) -> None:
        holder, last = _walk(payload, path.split("/"))
        del holder[last]  # type: ignore[attr-defined]

    return change


SHAPE_REFUSALS = {
    # De vier van de acceptatie: onbekende sleutel, verkeerd type, onbekende toestand, waarde bij een toestand
    # zonder waarde. Elke soort in een paar gedaanten.
    "onbekende sleutel in de inzending": (lambda p: p.update(extra=1), "Onbekend onderdeel 'extra' in de inzending"),
    "onbekende vraag": (
        _set("shoe_size", {"state": "answered", "value": "30"}),
        "Onbekende vraag 'shoe_size': geen veld van intakecontract 1.1",
    ),
    "vraag uit V1 (geen veld van 1.1)": (
        _set("declined", {"state": "answered", "value": "x"}), "Onbekende vraag 'declined'",
    ),
    "onbekend onderdeel van een antwoord": (
        _set("child_name/comment", "x"), "Antwoord op 'child_name' heeft een onbekend onderdeel 'comment'",
    ),
    "onbekend onderdeel van een kaart": (
        _set("family_members/value/0/age", 40), "nummer 1 heeft een onbekend onderdeel 'age'",
    ),
    "onbekend uiterlijk op een kaart": (
        _set("family_members/value/0/appearance", {"shoe": {"state": "unknown"}}),
        "'appearance' heeft een onbekend onderdeel 'shoe'",
    ),
    "verkeerd type: getal als naam": (_set("child_name/value", 5), "de waarde moet tekst zijn, niet een geheel getal"),
    "verkeerd type: tekst als leeftijd": (_set("child_age/value", "5"), "'5' is geen keuze van deze vraag"),
    "verkeerd type: ja/nee als leeftijd": (_set("child_age/value", True), "true is geen keuze van deze vraag"),
    "verkeerd type: kommagetal als leeftijd": (_set("child_age/value", 5.0), "5.0 is geen keuze van deze vraag"),
    "verkeerd type: tekst in plaats van lijst": (
        _set("child_feelings/value", "happy"), "de waarde moet een lijst met keuzes zijn, niet tekst",
    ),
    "verkeerd type: lijst in plaats van object": (
        _set("special_moment_with/value", ["mama"]), "moet een object zijn, niet een lijst",
    ),
    "verkeerd type: antwoord zonder object": (
        _set("child_name", "Sophie"), "moet een object zijn met een toestand ('state'), niet tekst",
    ),
    "verkeerd type: answers is een lijst": (lambda p: p.update(answers=[]), "'answers' moet een object zijn"),
    "verkeerd type: bevestiging als tekst": (
        lambda p: p.update(summary_confirmed="ja"), "'summary_confirmed' moet true of false zijn",
    ),
    "verkeerd type: bevestigd als tekst bij een uitleg": (
        _set("wish_interpretations/value/0/confirmed", "yes"), "de waarde moet true of false zijn",
    ),
    "verkeerd type: verwijzingen als tekst": (
        _set("special_moment_with/value/refs", "mama"), "een lijst met verwijzingen",
    ),
    "verkeerd type: inzending is geen object": (lambda p: [p], "De inzending moet een object zijn, niet een lijst"),
    "onbekende toestand": (_set("child_name/state", "declined"), "heeft een onbekende toestand 'declined'"),
    "onbekende toestand in een kaart": (
        _set("family_members/value/0/appearance", {"hair_color": {"state": "maybe"}}),
        "heeft een onbekende toestand 'maybe'",
    ),
    "toestand geen tekst": (_set("child_name/state", ["answered"]), "onbekende toestand [\"answered\"]"),
    "toestand ontbreekt": (_without("answers/child_name/state"), "heeft geen toestand ('state')"),
    "toestand hoort niet bij de vraag: zelf ontwerpen bij de naam": (
        _set("child_name", {"state": "design_freely"}), "de toestand 'design_freely' hoort niet bij deze vraag",
    ),
    "toestand hoort niet bij de vraag: weet nog niet buiten vraaggroep 5": (
        _set("child_informed", {"state": "not_decided"}), "de toestand 'not_decided' hoort niet bij deze vraag",
    ),
    "toestand hoort niet bij de vraag: geen voorkeur buiten vraaggroep 12": (
        _set("child_feelings", {"state": "no_preference"}), "de toestand 'no_preference' hoort niet bij deze vraag",
    ),
    "waarde bij een toestand zonder waarde: zelf ontwerpen": (
        _set("appearance.skin_tone/value", "licht"), "bij de toestand 'design_freely' hoort geen waarde",
    ),
    "waarde bij een toestand zonder waarde: onbekend": (
        _set("sibling_kind", {"state": "unknown", "value": "sister"}), "bij de toestand 'unknown' hoort geen waarde",
    ),
    "waarde bij een toestand zonder waarde: niet ingevuld": (
        _set("favourite_food/state", "not_answered"), "bij de toestand 'not_answered' hoort geen waarde",
    ),
    "beantwoord zonder waarde": (_without("answers/child_name/value"), "bij de toestand 'answered' hoort een waarde"),
    "lege tekst": (_set("child_name/value", "   "), "de tekst is leeg"),
    "lege lijst": (_set("child_feelings/value", []), "de lijst is leeg"),
    "lege lijst met kaarten": (_set("family_members/value", []), "de lijst is leeg"),
    "onbekende keuze": (_set("sibling_kind/value", "twin"), "'twin' is geen keuze van deze vraag"),
    "keuze van een andere vraag": (_set("child_feelings/value", ["happy", "feel_loved"]), "'feel_loved' is geen keuze"),
    "dubbele keuze": (_set("child_feelings/value", ["happy", "happy"]), "'happy' staat er twee keer in"),
    "onbekende markering": (_set("child_concerns/markers", ["urgent"]), "onbekende markering 'urgent'"),
    "dubbele markering": (
        _set("child_concerns/markers", ["vague", "vague"]), "de markering 'vague' staat er twee keer",
    ),
    "markeringen geen lijst": (_set("child_concerns/markers", "vague"), "'markers' moet een lijst zijn"),
    "te lange korte tekst (GAP-12)": (_set("child_name/value", "x" * 81), "de tekst is 81 tekens; hooguit 80"),
    "te lange vrije tekst (GAP-12)": (_set("must_include/value", "x" * 501), "de tekst is 501 tekens; hooguit 500"),
    "te lange brontekst (GAP-12)": (_set("child_name/source_text", "x" * 501), "hooguit 500"),
    "te veel interesses (GAP-12)": (
        _set("interests/value", [{"source_text": word} for word in ("a", "b", "c", "d")]), "4 stuks; hooguit 3",
    ),
    "interesse zonder brontekst": (
        _set("interests/value", [{"normalized": "tekenen"}]), "mist het onderdeel 'source_text'",
    ),
    "uitleg zonder uitleg": (
        _without("answers/wish_interpretations/value/0/interpretation"), "mist het onderdeel 'interpretation'",
    ),
    "kaart zonder soort": (_without("answers/family_members/value/0/kind"), "mist het onderdeel 'kind'"),
    "persoon als huisdier (vraaggroep 15)": (_set("pet/value/kind", "person"), "'person' is geen keuze"),
    "afgeleid veld in de inzending": (
        _set("concerns_basis", {"state": "answered", "value": "observed"}), "leidt de engine zelf af",
    ),
    "verwijzing die nergens heen wijst (GAP-30)": (
        _set("special_moment_with/value/refs", ["opa"]), "verwijst naar 'opa', maar dat bestaat niet",
    ),
    "toestemming voor iemand die er niet is": (
        _set("illustrative_design_consent/value/1/subject", "opa"), "verwijst naar 'opa', maar dat bestaat niet",
    ),
    "vaste naam waar een kaart hoort": (
        _set("special_moment_with/value/refs", ["baby"]),
        "verwijst naar 'baby', maar dat bestaat niet (verwacht het id van een kaart in family_members of pet)",
    ),
    "sleutel van een vraag waar een kaart hoort": (
        _set("special_moment_with/value/refs", ["pet"]), "verwijst naar 'pet', maar dat bestaat niet",
    ),
    "sleutel van een vraag als onderwerp van toestemming": (
        _set("illustrative_design_consent/value/1/subject", "pet"),
        "verwijst naar 'pet', maar dat bestaat niet (verwacht een kaart-id of baby, child, favourite_toy)",
    ),
    "detail dat nergens heen wijst": (
        _set("must_have_details", {"state": "answered", "value": [{"ref": "opa"}]}),
        "verwijst naar 'opa', maar dat bestaat niet (verwacht een kaart-id of de sleutel van een vraag)",
    ),
    "dubbele verwijzing": (_set("special_moment_with/value/refs", ["mama", "mama"]), "'mama' staat er twee keer in"),
    "dubbel kaart-id": (_set("family_members/value/1/id", "mama"), "Kaart-id 'mama' komt twee keer voor"),
    "kaart-id gelijk aan het huisdier": (_set("pet/value/id", "papa"), "Kaart-id 'papa' komt twee keer voor"),
    "vaste naam als kaart-id": (_set("family_members/value/0/id", "baby"), "'baby' is een vaste naam"),
    "ongeldig kaart-id": (_set("family_members/value/0/id", "Mama Lief"), "een kaart-id is een korte naam"),
    "andere contractversie": (lambda p: p.update(contract_version="1.0"), "De inzending hoort bij contract '1.0'"),
    "contractversie ontbreekt": (_without("contract_version"), "De inzending noemt geen contract_version"),
    "antwoorden ontbreken": (_without("answers"), "De inzending heeft geen antwoorden"),
    "tijdstip zonder tijdzone": (
        lambda p: p.update(summary_confirmed_at="2026-12-18T10:00:00"), "tijdstip met tijdzone",
    ),
    "tijdstip dat geen tijdstip is": (lambda p: p.update(summary_confirmed_at="gisteren"), "tijdstip met tijdzone"),
    "hash die geen sha256 is": (lambda p: p.update(summary_content_hash="ABC"), "64 kleine hexadecimale tekens"),
}


@pytest.mark.parametrize("case", list(SHAPE_REFUSALS))
def test_shape_refusals(case: str) -> None:
    change, fragment = SHAPE_REFUSALS[case]
    assert check_intake_shape(sophie(), contract()) == []
    payload = mutation(change)()
    problems = check_intake_shape(payload, contract())
    assert problems, case
    assert any(fragment in problem for problem in problems), problems
    for problem in problems:
        assert isinstance(problem, str) and problem.strip()
        assert "Traceback" not in problem and "Error" not in problem
        problem.encode("utf-8")  # elke melding is op te slaan


def test_shape_is_not_content() -> None:
    """Inhoudelijke regels (IV-03, IV-08, IV-09, IV-12) zijn voor intake_validate, niet voor de vormcontrole."""
    allowed = {
        "drie doelen (IV-09)": _set("parent_goals/value", ["feel_loved", "talk_together", "enjoyment"]),
        "geen voorkeur met een doel (IV-12)": _set("parent_goals/value", ["no_preference", "feel_loved"]),
        "niets opgemerkt met een zorg (IV-12)": _set("child_concerns/value", ["nothing_noticed", "routine_change"]),
        "onbekend als enige keuze (same_as_state)": _set("child_feelings/value", ["unknown"]),
        "kaart zonder rol en aanspreeknaam (IV-08)": _set("family_members/value/0", {"id": "mama", "kind": "person"}),
        "aanspreekvorm anders zonder tekst (IV-03)": _set("child_address_form/value", "other"),
        "leeftijd buiten de pilot (IV-02)": _set("child_age/value", "other"),
        "leeg object (inhoud)": _set("special_moment_with/value", {}),
        "kaart met lege naam (ontwerp §7.4)": _set("family_members/value/0/name", ""),
        "toestand zonder waarde met brontekst": _set("sibling_kind", {"state": "unknown", "source_text": "geen idee"}),
        "niet bevestigd": lambda p: p.update(summary_confirmed=False),
        "detail: een vraag, een kaart en het huisdier": _set(
            "must_have_details",
            {"state": "answered", "value": [{"ref": "favourite_food"}, {"ref": "mama"}, {"ref": "bo"}]},
        ),
        "toestemming voor de vaste namen": _set(
            "illustrative_design_consent/value",
            [{"subject": "child", "consent": "yes"}, {"subject": "baby", "consent": "no"},
             {"subject": "favourite_toy", "consent": "not_asked"}],
        ),
    }
    for case, change in allowed.items():
        assert check_intake_shape(mutation(change)(), contract()) == [], case


def test_problems_are_capped_and_sorted() -> None:
    answers = {f"vraag_{number:03d}": {"state": "answered", "value": "x"} for number in range(60)}
    problems = check_intake_shape({"contract_version": "1.1", "answers": answers}, contract())
    assert len(problems) == 51
    assert problems[0].startswith("Onbekende vraag 'vraag_000'")
    assert problems[-1] == "En nog 10 problemen met de vorm."
    reversed_answers = dict(reversed(list(answers.items())))
    assert check_intake_shape({"answers": reversed_answers, "contract_version": "1.1"}, contract()) == problems


def test_problem_shows_values_briefly_and_safely() -> None:
    payload = sophie()
    payload["answers"]["sibling_kind"]["value"] = "z" * 10_000
    payload["answers"]["child_feelings"]["value"] = ["\ud800", 10**5000]
    payload["answers"]["child_address_form"]["value"] = ["\ud800"]  # geen tekst: wordt als JSON getoond
    problems = check_intake_shape(payload, contract())
    # Aangescherpt in ronde 5a (bevinding ST-M2): een half teken is nu ook zelf een vormfout, omdat zo'n inzending niet
    # op te slaan is. De twee halve tekens hierboven geven dus elk een eigen melding, naast de vier die er al waren.
    assert len(problems) == 6
    assert sum("de tekst bevat een half teken" in problem for problem in problems) == 2
    assert all(len(problem) < 300 for problem in problems)
    # Ingekort tot 60 tekens: een aanhalingsteken, 58 tekens en "…".
    assert any(f"'{'z' * 58}… is geen keuze" in problem for problem in problems)
    assert not any("z" * 59 in problem for problem in problems)
    # Een losse surrogaat (geen geldig Unicode) wordt zichtbaar als \ud800, ook binnen JSON.
    assert any("'\\ud800'" in problem for problem in problems)
    assert any('["\\ud800"] is geen keuze' in problem for problem in problems)
    assert any("een geheel getal is geen keuze" in problem for problem in problems)
    for problem in problems:
        problem.encode("utf-8")


def test_check_needs_the_contract() -> None:
    with pytest.raises(ValidationError, match="heeft het intakecontract nodig"):
        check_intake_shape(design_example(), load("pricing", "0.1"))
    with pytest.raises(ValidationError, match="heeft het intakecontract nodig"):
        check_intake_shape(design_example(), {"key": "intake_contract"})  # type: ignore[arg-type]
    broken = Standard("intake_contract", "1.1", "provisional", "proef", {"fields": {}}, "0" * 64)
    with pytest.raises(ValidationError, match="Het intakecontract 1.1 is onvolledig"):
        check_intake_shape(design_example(), broken)
    real = contract()
    other_version = Standard(
        "intake_contract", "1.1", "provisional", "proef", {**real.data, "contract_version": "1.2"}, "0" * 64
    )
    with pytest.raises(ValidationError, match="noemt zichzelf versie 1.2; dat hoort gelijk te zijn"):
        check_intake_shape(design_example(), other_version)
    # Een soort die de vormcontrole niet kent, laat ze niet ongecontroleerd door.
    fields = copy.deepcopy(dict(real.data["fields"]))
    fields["child_age"] = {**fields["child_age"], "type": "integer"}
    unknown_kind = Standard("intake_contract", "1.1", "provisional", "proef", {**real.data, "fields": fields}, "0" * 64)
    with pytest.raises(ValidationError, match="kent de soort 'integer' niet"):
        check_intake_shape(design_example(), unknown_kind)


def test_profile_submissions_fit_the_database(backend: Backend) -> None:
    """De inzendingen van de profielen passen in ``intake_submissions`` (migratie 0006): elk eigen external_id
    een eigen project, Levi versie 1 en 2 onder één external_id, en de database blijft heel."""
    submissions: dict[tuple[str, int], dict] = {}
    # Bewust 1.1; de inzendingen van 1.2 staan in tests/test_profiles_v2.py::test_submissions_fit_the_database.
    for profile in profiles.all_profiles(contract_version="1.1"):
        for submission in (*profile.earlier_submissions, profile.submission, *profile.counterexamples):
            # De oudere Lucas hoort bij beide varianten van Lucas: één inzending.
            submissions.setdefault((submission["external_id"], submission["intake_version"]), submission)
    projects = {
        external_id: backend.projects.create(f"Proef {external_id}", "fictief").id
        for external_id in sorted({external_id for external_id, _ in submissions})
    }
    with backend.db.write() as conn:
        for (external_id, intake_version), submission in sorted(submissions.items()):
            rows.submission(
                conn,
                projects[external_id],
                source=submission["source"],
                external_id=external_id,
                intake_version=intake_version,
                contract_version=submission["payload"]["contract_version"],
                payload=submission["payload"],
            )
        stored = conn.execute(
            "SELECT external_id, intake_version, payload FROM intake_submissions ORDER BY external_id, intake_version"
        ).fetchall()
    assert len(stored) == 12 + 2 + 1
    levi = [row for row in stored if row[0] == "profiel-levi-confirmed"]
    assert [row[1] for row in levi] == [1, 2]
    assert json.loads(levi[1][2]) == profiles.load_profile("levi", contract_version="1.1").submission["payload"]
    assert backend.check_integrity() == []


# ----------------------------------------------------------------------------
# reference_roles, page_plan en pricing
# ----------------------------------------------------------------------------


def test_reference_roles() -> None:
    data = load("reference_roles", "0.1").data
    # Versie 0.1 is van vóór Standaard V2 en verandert niet: zij kent de kamerplaat en het gezinsportret nog niet.
    # Sinds ontwerp §17.6 heeft de woordenlijst die twee erbij; versie 0.2 noemt ze allemaal.
    assert data["order"] == [
        role for role in taxonomy.PROMPT_REFERENCE_ROLES if role not in ("ROOM_PLATE", "FAMILY_PORTRAIT")
    ]
    assert data["max_per_request"] == 14
    assert data["max_per_role"] == {"CHARACTER": 4, "OBJECT": 10}
    # De voorzichtige lezing (HYPOTHESE): alles behalve personages telt bij de grens van 10; 10 + 4 = 14.
    assert set(data["object_limit_includes"]) == set(data["order"]) - {"CHARACTER"}
    assert sum(data["max_per_role"].values()) == data["max_per_request"]
    assert data["object_limit_basis"]["status"] == "HYPOTHESE"
    # Wat eerst afvalt en wat nooit afvalt: eerdere spreads, dan voorwerpen; masters en personages nooit.
    assert data["drop_order"] == ["PREVIOUS_SPREAD", "OBJECT"]
    assert data["never_drop"] == ["STYLE_MASTER", "LAYOUT_MASTER", "CHARACTER"]
    assert not set(data["drop_order"]) & set(data["never_drop"])
    assert data["when_still_too_many"] == "stop_for_human"
    assert data["scene_subjects_only"] is True and data["record_omitted"] is True
    # De grenzen staan letterlijk in spec 04 (VERIFIED); de onzekerheid letterlijk in spec 03 punt 18.
    assert data["limits_basis"]["status"] == "VERIFIED"
    assert normalized(data["limits_basis"]["fact"]) in normalized(SPEC04.read_text(encoding="utf-8"))
    uncertain = re.search(r"'([^']+)'", data["object_limit_basis"]["source"])[1]
    assert normalized(uncertain) in normalized(SPEC03.read_text(encoding="utf-8"))


def test_page_plan() -> None:
    data = load("page_plan", "0.1").data
    opdracht = normalized(OPDRACHT.read_text(encoding="utf-8"))
    assert data["page_target"] == 24
    for quote in re.findall(r'"([^"]+)"', data["page_target_basis"]):
        assert normalized(quote) in opdracht
    assert normalized(data["fill_rule"]) in opdracht
    # Geen vulpagina's: niet tot het werkdoel en niet tot het minimum van de drukker.
    assert data["below_target"] == "signal"
    assert data["fill_to_target"] is False
    assert data["fill_to_printer_minimum"] is False
    assert data["story_stretched_to_fill"] is False
    assert data["engine_writes_text_outside_story"] is False
    assert set(data["texts_outside_story"]) <= set(taxonomy.DEFAULT_BOOK_LAYOUT)
    # Het minimum van de drukker komt uit de aanleverspecificatie en blokkeert alleen de definitieve export.
    module, _, attribute = data["printer_minimum"]["from"].rpartition(".")
    assert module == "kinderboek.engine.printspec.PrintSpec" and attribute == "min_pages"
    assert isinstance(PrintSpec().min_pages, int) and PrintSpec().min_pages >= 1
    assert data["printer_minimum"]["blocks"] == ["final"]
    assert set(data["printer_minimum"]["blocks"]) | set(data["printer_minimum"]["allows"]) == set(taxonomy.EXPORT_KINDS)
    assert not set(data["printer_minimum"]["blocks"]) & set(data["printer_minimum"]["allows"])
    # Lege pagina's alleen waar de volgorde ze vraagt, altijd gemeld.
    assert data["empty_pages"] == {
        "only_for": ["even_page_count", "spread_alignment"], "reported_in": "empty_pages", "silently_filled": False,
    }
    assert data["page_kinds"] == ["title", "scene", "blank", "closing"]
    assert [part["kind"] for part in data["sequence"]] == ["title", "scene", "closing"]
    assert data["even_page_count"] is True
    assert len(data["open_decisions"]) == 2


#: Tokens per beeld volgens spec 04 §2.4 (zoekfragment, UNVERIFIED): nagerekend als tokens × prijs per token.
IMAGE_TOKENS = {
    "gemini-nano-banana-3": {"1K": 1120, "2K": 1680, "4K": 3780, "8K": 11340},
    "gemini-nano-banana-2.1": {"1K": 1120, "2K": 1680, "4K": 3780},
    "gemini-3-pro-image": {"1K": 1120, "2K": 1120, "4K": 2000},
}


def test_pricing() -> None:
    standard = load("pricing", "0.1")
    data = standard.data
    assert data["currency"] == "USD" and data["unit"] == "micro_usd"
    spec04 = SPEC04.read_text(encoding="utf-8")
    prices = data["prices"]
    assert len({(price["provider"], price["model"]) for price in prices}) == len(prices)
    for price in prices:
        assert set(price) == {
            "provider", "model", "status", "input_micros_per_mtok", "output_micros_per_mtok", "image_micros",
            "source", "checked_on",
        }
        assert price["status"] in ("verified", "unverified")
        assert price["checked_on"] == "2026-12-18"
        assert price["source"].startswith("docs/specs/04-externe-diensten.md §")
        amounts = (price["input_micros_per_mtok"], price["output_micros_per_mtok"], *price["image_micros"].values())
        for amount in amounts:
            assert amount is None or (type(amount) is int and amount > 0)
    by_model = {price["model"]: price for price in prices}
    # Anthropic: bevestigd op de officiële prijspagina (spec 04 §3.1); de bedragen staan zo in de tabel.
    expected_anthropic = {"claude-opus-5-5": (4, 20), "claude-sonnet-5-5": (2, 10), "claude-fable-5-2": (8, 40)}
    for model, (dollars_in, dollars_out) in expected_anthropic.items():
        price = by_model[model]
        assert (price["provider"], price["status"]) == ("anthropic", "verified")
        assert price["input_micros_per_mtok"] == dollars_in * 1_000_000
        assert price["output_micros_per_mtok"] == dollars_out * 1_000_000
        assert price["image_micros"] == {}
        assert re.search(rf"\| `{re.escape(model)}` \|[^|]*\| \${dollars_in} / \${dollars_out} \|", spec04), model
    # Google: niet bevestigd (zoekfragment, spec 04 §2.4); de invoerprijs is onbekend; per beeld = tokens × prijs.
    for model, tokens in IMAGE_TOKENS.items():
        price = by_model[model]
        assert (price["provider"], price["status"]) == ("google", "unverified")
        assert price["input_micros_per_mtok"] is None
        assert price["image_micros"] == {
            size: count * price["output_micros_per_mtok"] // 1_000_000 for size, count in tokens.items()
        }
    assert "1K = 1.120 tokens ($0,034), 2K = 1.680 tokens ($0,050), 4K = 3.780 tokens ($0,113), 8K = 11.340" in spec04
    assert "beelduitvoer $30 per miljoen tokens" in spec04 and "beelduitvoer $120 per miljoen tokens" in spec04
    assert "1K en 2K = 1.120 tokens ($0,134); 4K = 2.000 tokens ($0,24)" in spec04
    # Haiku heeft twee tarieven: geen prijs, dus geen echte aanroep tot een mens een plafond zet.
    assert "claude-haiku-5-5" not in by_model
    assert [entry["model"] for entry in data["not_priced"]] == ["claude-haiku-5-5"]
    # De prijsverwijzing komt uit de versie van het bestand, niet uit data (goedkeuren kopieert data).
    assert data["price_ref_format"] == "pricing@<versie van dit bestand>:<provider>:<model>"
    assert "price_ref" not in json.dumps(prices)
    assert f"pricing@{standard.version}:google:gemini-nano-banana-3" == "pricing@0.1:google:gemini-nano-banana-3"
