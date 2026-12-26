"""Tests voor de zes fictieve testprofielen in vragenlijst 1.1 (pakket ST; ontwerp §4.7 en §7.5, spec 01 §7).

Elk profiel bestaat in twee varianten: ``original`` (zoals spec 01 de invoer uit Notion codeert) en ``confirmed``
(het origineel plus het blok "Bevestigde testvariant", een testaanname). Deze tests bewijzen dat de varianten
precies zo van elkaar verschillen, dat elke tekst letterlijk uit spec 01 komt, dat de verwachte uitkomst die van
spec 01 §7.9 is, en dat er geen contactgegevens of echte namen in staan. Dezelfde gezinnen in vragenlijst 1.2 staan in
``tests/test_profiles_v2.py``.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from functools import partial
from pathlib import Path

import pytest

from kinderboek import profiles
from kinderboek.core.canonical import sha256_json
from kinderboek.profiles import PROFILE_NAMES, VARIANTS, Profile

# Dit bestand gaat bewust over 1.1. Sinds ronde 5a (Standaard V2) geven load_profile en all_profiles zonder versie de
# profielen van 1.2; hier wordt daarom overal uitdrukkelijk 1.1 gevraagd. Wat er getest wordt, is niet veranderd.
load_profile = partial(profiles.load_profile, contract_version="1.1")
all_profiles = partial(profiles.all_profiles, contract_version="1.1")

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "kinderboek" / "profiles" / "data"
SPEC01 = (ROOT / "docs" / "specs" / "01-intake-en-personalisatie.md").read_text(encoding="utf-8")
#: Spec 01 met elke reeks witruimte als één spatie: markdown breekt lange zinnen af over regels (zo staat de vraag
#: uit Notion bij Noah, spec 01 §3.3, over twee regels). Alleen voor de vragen aan de ouder; ``source_text`` en elke
#: andere tekst in de antwoorden moeten teken voor teken in ``SPEC01`` staan.
SPEC01_FLOWING = " ".join(SPEC01.split())
DESIGN = (ROOT / "docs" / "ONTWERP-PRODUCTIE-ENGINE.md").read_text(encoding="utf-8")

#: Per profiel: het hoofdstuk van spec 01 en de leeftijd.
SECTIONS = {
    "sophie": ("7.2", 5), "noah": ("7.3", 2), "emma": ("7.4", 4), "lucas": ("7.5", 3), "levi": ("7.6", 4),
    "mila": ("7.7", 4),
}
SUMMARY_KEYS = {"summary_confirmed", "summary_confirmed_at", "summary_content_hash"}


def raw(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def submissions_of(profile: Profile) -> list[dict]:
    return [profile.submission, *profile.earlier_submissions, *profile.counterexamples]


def strings(value: object, key: str = ""):
    """Alle teksten in een waarde, met de sleutel waaronder ze staan."""
    if isinstance(value, dict):
        for name, item in value.items():
            yield from strings(item, name)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item, key)
    elif isinstance(value, str):
        yield key, value


def table_rows(start: str, end: str) -> dict[str, list[str]]:
    """De rijen van een markdown-tabel tussen twee koppen, op de eerste cel."""
    section = SPEC01[SPEC01.index(start) : SPEC01.index(end)]
    found = {}
    for line in section.splitlines():
        if line.startswith("| ") and not line.startswith("|---"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            found[cells[0]] = cells
    return found


def rules_in(text: str) -> list[str]:
    """De regelnummers IV-.. in volgorde van voorkomen, elk één keer."""
    seen: list[str] = []
    for rule in re.findall(r"IV-\d\d", text):
        if rule not in seen:
            seen.append(rule)
    return seen


# ----------------------------------------------------------------------------
# Acceptatie
# ----------------------------------------------------------------------------


def test_six_profiles_two_variants() -> None:
    assert PROFILE_NAMES == ("sophie", "noah", "emma", "lucas", "levi", "mila")
    assert VARIANTS == ("confirmed", "original")
    # Sinds ronde 5a staat er één map bij: 1.2, met dezelfde zes gezinnen in de nieuwe vragenlijst.
    assert sorted(path.name for path in DATA.iterdir()) == sorted([*(f"{name}.json" for name in PROFILE_NAMES), "1.2"])
    loaded = all_profiles()
    assert [(profile.name, profile.variant) for profile in loaded] == [
        (name, variant) for name in PROFILE_NAMES for variant in VARIANTS
    ]
    for profile in loaded:
        section, age = SECTIONS[profile.name]
        assert set(raw(profile.name)) == {
            "name", "source", "original", "confirmed_additions", "earlier_submissions", "counterexamples", "expected",
        }
        assert profile.source == f"docs/specs/01-intake-en-personalisatie.md §{section}"
        assert f"### {section} {profile.name.capitalize()} ({age} jaar)" in SPEC01
        submission = profile.submission
        assert set(submission) == {"source", "external_id", "intake_version", "payload"}
        assert submission["source"] == "test"
        assert submission["external_id"] == f"profiel-{profile.name}-{profile.variant}"
        assert submission["intake_version"] == (2 if profile.name == "levi" else 1)
        answers = submission["payload"]["answers"]
        assert submission["payload"]["contract_version"] == "1.1"
        assert answers["child_name"]["value"] == profile.name.capitalize()
        assert answers["child_age"]["value"] == age
        assert set(profile.expected) == {"outcome", "reason", "rules", "questions", "notes"}
        assert profile.expected["outcome"] == ("pass" if profile.variant == "confirmed" else "needs_input")
        assert isinstance(profile.expected["reason"], str) and profile.expected["reason"]
        assert isinstance(profile.expected["notes"], str) and profile.expected["notes"]
        assert isinstance(profile.earlier_submissions, tuple) and isinstance(profile.counterexamples, tuple)
    assert load_profile("emma") == load_profile("emma", "confirmed")  # standaard: de bevestigde variant
    assert len({profile.submission["external_id"] for profile in loaded}) == 12


@pytest.mark.parametrize(
    ("name", "variant", "fragment"),
    [
        ("Sophie", "confirmed", "Onbekend testprofiel 'Sophie'"),
        ("oudere-lucas", "confirmed", "Onbekend testprofiel"),
        ("../sophie", "confirmed", "Onbekend testprofiel"),
        (None, "confirmed", "Onbekend testprofiel None"),
        ("sophie", "bevestigd", "Onbekende variant 'bevestigd' van een testprofiel (bekend: confirmed, original)"),
        ("sophie", "", "Onbekende variant"),
        ("sophie", None, "Onbekende variant"),
    ],
)
def test_unknown_profile_or_variant(name: object, variant: object, fragment: str) -> None:
    with pytest.raises(ValueError) as caught:
        load_profile(name, variant)  # type: ignore[arg-type]
    assert fragment in str(caught.value)


def test_confirmed_is_original_plus_additions() -> None:
    for name in PROFILE_NAMES:
        data = raw(name)
        original = load_profile(name, "original").submission["payload"]
        confirmed = load_profile(name, "confirmed").submission["payload"]
        additions = data["confirmed_additions"]

        # De oorspronkelijke variant is het bestand, ongewijzigd: geen aanvulling, geen hash.
        assert original == data["original"]
        assert "summary_content_hash" not in original

        # De bevestigde variant = origineel + aanvullingen, sleutel voor sleutel, plus de uitgerekende hash.
        answers = {**data["original"]["answers"], **additions["answers"]}
        expected = {key: value for key, value in data["original"].items() if key != "answers"}
        expected.update({key: value for key, value in additions.items() if key != "answers"})
        expected["answers"] = answers
        expected["summary_content_hash"] = sha256_json(answers)
        assert confirmed == expected, name

        # Alleen de aanvullingen verschillen, en elke aanvulling verschilt echt.
        changed = {key for key in answers if original["answers"].get(key) != confirmed["answers"].get(key)}
        assert changed == set(additions["answers"]), name
        for key, answer in additions["answers"].items():
            assert original["answers"].get(key) != answer, (name, key)
        changed_parts = {key for key in confirmed if key != "answers" and original.get(key) != confirmed[key]}
        assert changed_parts == ({key for key in additions if key != "answers"} | {"summary_content_hash"}), name

        # Bevestigd, met tijdstip en een hash die bij precies deze antwoorden hoort (IV-15, GAP-19).
        assert confirmed["summary_confirmed"] is True
        assert confirmed["summary_confirmed_at"] == "2026-12-18T10:00:00Z"
        assert confirmed["summary_content_hash"] == sha256_json(confirmed["answers"])
        # Alleen Levi's origineel zegt "bevestigd" (uit het prototype), zonder tijdstip en zonder hash (WR-12).
        if name == "levi":
            assert {key for key in original if key in SUMMARY_KEYS} == {"summary_confirmed"}
            assert original["summary_confirmed"] is True
        else:
            assert not SUMMARY_KEYS & set(original)


def test_quotes_verbatim_in_spec01() -> None:
    """Elke ``source_text`` staat letterlijk in spec 01, teken voor teken, zonder enige normalisatie."""
    quotes = 0
    for profile in all_profiles():
        for submission in submissions_of(profile):
            for key, text in strings(submission["payload"]["answers"]):
                if key == "source_text":
                    assert text in SPEC01, (profile.name, profile.variant, text)
                    quotes += 1
    assert quotes > 200
    # De uitleg van een wens in de bevestigde variant staat letterlijk in het blok "Bevestigde testvariant".
    for name in ("sophie", "levi", "mila"):
        interpretation = load_profile(name).submission["payload"]["answers"]["wish_interpretations"]["value"][0]
        assert f'"{interpretation["interpretation"]}"' in SPEC01
        assert interpretation["source_text"] == load_profile(name).submission["payload"]["answers"][
            interpretation["field"]
        ]["value"]


def test_every_text_comes_from_spec01() -> None:
    """Ook de waarden zelf (codering, kaarten, plannen) komen letterlijk uit spec 01: niets is erbij verzonnen."""
    for profile in all_profiles():
        for submission in submissions_of(profile):
            for _, text in strings(submission["payload"]["answers"]):
                assert text in SPEC01, (profile.name, profile.variant, text)


def test_expected_rules_match_spec01_7_9() -> None:
    table = table_rows("### 7.9 Wat de oorspronkelijke profielen", "Omdat het gebruiksmoment bij vijf van de zes")
    design_rows = {}
    start = DESIGN.index("### 7.5 De testprofielen")
    design = DESIGN[start : DESIGN.index("\n## 8. ", start)]
    for line in design.splitlines():
        found = re.match(r"\| (Sophie|Noah|Emma|Lucas|Levi|Mila) \(\d\) \| `needs_input`: ([^|]+)\| `pass`", line)
        if found:
            design_rows[found[1].lower()] = rules_in(found[2])
    assert set(design_rows) == set(PROFILE_NAMES)
    for name in PROFILE_NAMES:
        cells = table[name.capitalize()]
        original = load_profile(name, "original").expected
        confirmed = load_profile(name, "confirmed").expected
        assert original["rules"] == rules_in(cells[1]) == design_rows[name], name
        assert original["outcome"] == "needs_input"
        assert (confirmed["outcome"], confirmed["rules"], confirmed["questions"]) == ("pass", [], [])
        # De vraag aan de ouder: letterlijk uit spec 01 (de kolom van §7.9, of bij Noah de vraag van Notion, §3.3).
        assert original["questions"], name
        for question in original["questions"]:
            assert question in SPEC01_FLOWING, (name, question)
            assert question in cells[2] or (name == "noah" and "de vraag uit Notion" in cells[2])
    assert load_profile("noah", "original").expected["questions"] == [
        "Willen jullie dit boek gebruiken om Noah te vertellen dat er een baby komt, of pas nadat jullie hem dat "
        "zelf hebben verteld?"
    ]
    # Bij geen profiel (spec 01 §7.9, "Regels zonder profiel"): IV-01, 02, 04, 05, 06, 08, 09, 14 en 17; IV-16 krijgt
    # de drie testgevallen van PL-14. Bij elk profiel: IV-13 en IV-15.
    fired = {rule for name in PROFILE_NAMES for rule in load_profile(name, "original").expected["rules"]}
    assert fired == {"IV-03", "IV-07", "IV-10", "IV-11", "IV-12", "IV-13", "IV-15"}
    start = SPEC01.index("**Regels zonder profiel.**")
    never = rules_in(SPEC01[start : SPEC01.index("gaan bij geen van", start)])
    assert never == ["IV-01", "IV-02", "IV-04", "IV-05", "IV-06", "IV-08", "IV-09", "IV-14", "IV-17"]
    assert not fired & set(never) and "IV-16" not in fired
    for name in PROFILE_NAMES:
        assert {"IV-13", "IV-15"} <= set(load_profile(name, "original").expected["rules"])
    # IV-11 (een wens die uitleg nodig heeft) alleen bij Sophie, Levi en Mila; de notitie noemt welke wens.
    for name, field in (("sophie", "must_include"), ("levi", "must_avoid"), ("mila", "must_avoid")):
        assert "IV-11" in load_profile(name, "original").expected["rules"]
        assert f"IV-11 geldt de wens bij {field}" in load_profile(name, "original").expected["notes"]
    for name in ("noah", "emma", "lucas"):
        assert "IV-11" not in load_profile(name, "original").expected["rules"]
    assert "het onzekere plan wordt gemarkeerd, niet gevraagd" in table["Lucas"][1]
    assert "het onzekere plan wordt gemarkeerd, niet gevraagd" in load_profile("lucas", "original").expected["notes"]


def test_levi_earlier_submission() -> None:
    for variant in VARIANTS:
        levi = load_profile("levi", variant)
        assert len(levi.earlier_submissions) == 1
        earlier = levi.earlier_submissions[0]
        current = levi.submission
        assert set(earlier) == {"source", "external_id", "intake_version", "payload"}
        # Dezelfde ouder, dezelfde inzending: dezelfde external_id, een lagere intakeversie.
        assert earlier["source"] == current["source"] == "test"
        assert earlier["external_id"] == current["external_id"] == f"profiel-levi-{variant}"
        assert (earlier["intake_version"], current["intake_version"]) == (1, 2)
        # Versie 1 is nooit bevestigd: geen samenvatting.
        assert set(earlier["payload"]) == {"contract_version", "answers"}
        old, new = earlier["payload"]["answers"], current["payload"]["answers"]
        # Testaanname (spec 01 §7.6): zonder het bijzondere moment en zonder de eigen interesse "met lego spelen".
        assert set(new) - set(old) == {"special_moment", "special_moment_with"}
        assert set(old) <= set(new)
        assert [item["source_text"] for item in old["interests"]["value"]] == ["buiten spelen", "bouwen"]
        assert [item["source_text"] for item in new["interests"]["value"]] == [
            "buiten spelen", "bouwen", "met lego spelen",
        ]
        assert {key for key in old if old[key] != new[key]} == {"interests"}
        # LEGO en Het Klokhuis komen alleen uit versie 2 (PL-14: de laatste correctie geldt).
        assert "lego" not in json.dumps(earlier).lower() and "klokhuis" not in json.dumps(earlier).lower()
        assert "bouwen met LEGO" in json.dumps(new) and "klokhuis" in new["special_moment"]["value"]
    for name in PROFILE_NAMES:
        if name != "levi":
            assert load_profile(name).earlier_submissions == ()
            assert load_profile(name, "original").earlier_submissions == ()


def test_lucas_counterexample_own_identity() -> None:
    profile_ids = {profile.submission["external_id"] for profile in all_profiles()}
    confirmed, original = load_profile("lucas", "confirmed"), load_profile("lucas", "original")
    assert confirmed.counterexamples == original.counterexamples
    assert len(confirmed.counterexamples) == 1
    older = confirmed.counterexamples[0]
    assert set(older) == {"source", "external_id", "intake_version", "payload"}
    assert older["source"] == "test"
    assert older["external_id"] == "tegenvoorbeeld-oudere-lucas"
    assert older["external_id"] not in profile_ids and not older["external_id"].startswith("profiel-")
    assert older["intake_version"] == 1
    answers = older["payload"]["answers"]
    # Dezelfde naam, een ander kind: een naam is geen bewijs dat twee inzendingen samenhoren (spec 01 §7.5).
    assert answers["child_name"]["value"] == "Lucas"
    assert answers["child_age_note"]["value"] == "3,5 jaar"
    assert [item["source_text"] for item in answers["interests"]["value"]] == ["voetbal", "Playmobil"]
    # De bron: het oude Blueprint-profiel in Notion (spec 01 §7.5, [03·Status]).
    assert "Eerste test Lucas (3,5 jaar), voetbal, Playmobil, voorlezen met mama, zusje op komst, opa/oma tijdens " \
           "bevalling." in SPEC01
    # Playmobil komt in geen inzending van een profiel voor; alleen in het tegenvoorbeeld.
    for profile in all_profiles():
        for submission in (profile.submission, *profile.earlier_submissions):
            assert "playmobil" not in json.dumps(submission).lower(), (profile.name, profile.variant)
    assert "Playmobil" in json.dumps(older)
    for name in PROFILE_NAMES:
        if name != "lucas":
            assert load_profile(name).counterexamples == ()


def test_no_contact_data() -> None:
    """Alles is verzonnen (spec 01 §7.1): geen e-mail, telefoon, adres, postcode, website of echte naam."""
    # Alleen de bestanden van 1.1: de map 1.2 krijgt dezelfde controle in tests/test_profiles_v2.py.
    paths = sorted(DATA.glob("*.json"))
    assert len(paths) == len(PROFILE_NAMES)
    for path in paths:
        text = path.read_text(encoding="utf-8")
        lowered = text.lower()
        assert "@" not in text, path.name
        assert not re.search(r"[\w.+-]+\s*(@|\(at\)|\[at\])\s*[\w-]+\.[a-z]{2,}", lowered), path.name
        assert "http" not in lowered and "www." not in lowered, path.name
        assert not re.search(r"\+\d|\b0\d{1,3}[- ]?\d{6,8}\b|\d{6,}", text), path.name  # telefoon of lange nummers
        assert not re.search(r"\b\d{4}\s?[A-Z]{2}\b", text), path.name  # postcode
        assert not re.search(r"(straat|laan|plein|gracht|kade|dijk|steeg|weg)\s*\d", lowered), path.name
        for word in ("email", "e-mail", "phone", "telefoon", "address", "adres", "postcode", "street", "surname",
                     "achternaam", "last_name", "full_name", "birth_date", "geboortedatum", "bsn", "iban"):
            assert f'"{word}"' not in lowered, (path.name, word)
        # De enige datum is het tijdstip van de bevestiging (testaanname), geen geboortedatum.
        assert set(re.findall(r"\d{4}-\d{2}-\d{2}", text)) <= {"2026-12-18"}, path.name
    for profile in all_profiles():
        for submission in submissions_of(profile):
            answers = submission["payload"]["answers"]
            assert answers["child_name"]["value"] in {name.capitalize() for name in PROFILE_NAMES}
            cards = list(answers.get("family_members", {}).get("value", []))
            if "pet" in answers and "value" in answers["pet"]:
                cards.append(answers["pet"]["value"])
            for card in cards:
                # Personen hebben alleen een rolwoord; voornamen van familieleden staan bewust nergens (spec 01 §7.6).
                if card["kind"] == "person":
                    assert not card.get("name"), card
                    assert card["role"] in {"mama", "papa", "mami", "opa", "oma"}
                else:
                    assert card.get("name") == "Bo"  # de hond van Sophie (spec 01 §7.2)
            toy = answers.get("favourite_toy.name", {}).get("value")
            assert toy in (None, "Beer", "Dikkie")


# ----------------------------------------------------------------------------
# Meer
# ----------------------------------------------------------------------------


def test_fresh_copies() -> None:
    first = load_profile("levi")
    first.submission["payload"]["answers"]["child_name"]["value"] = "Iemand anders"
    first.expected["rules"].append("IV-99")
    assert load_profile("levi").submission["payload"]["answers"]["child_name"]["value"] == "Levi"
    assert load_profile("levi").expected["rules"] == []
    # Versie 1 en versie 2 delen geen objecten: wie de ene wijzigt, wijzigt de andere niet.
    second = load_profile("levi", "original")
    second.earlier_submissions[0]["payload"]["answers"]["child_age"]["value"] = 5
    assert second.submission["payload"]["answers"]["child_age"]["value"] == 4
    lucas = load_profile("lucas")
    lucas.counterexamples[0]["payload"]["answers"]["child_name"]["value"] = "x"
    assert load_profile("lucas").counterexamples[0]["payload"]["answers"]["child_name"]["value"] == "Lucas"


@pytest.mark.parametrize(
    "value",
    [{"b": 1, "a": [1.5, None, True]}, {"é": "ü", "Z": "z"}, [], {"nested": {"x": ["€", 0]}}, "tekst"],
)
def test_hash_is_core_canonical(value: object) -> None:
    assert profiles._sha256_json(value) == sha256_json(value)


def test_profiles_import_only_stdlib() -> None:
    """Ontwerp §2: ``kinderboek.profiles`` gebruikt alleen de standaardbibliotheek."""
    tree = ast.parse((ROOT / "src" / "kinderboek" / "profiles" / "__init__.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            imported.add((node.module or "").split(".")[0])
    imported.discard("__future__")
    assert imported and imported <= set(sys.stdlib_module_names), imported


class RawText(str):
    """Deze tekst wordt letterlijk het bestand (in plaats van de gewijzigde JSON)."""


def broken(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change) -> None:
    directory = tmp_path / "profielen"
    directory.mkdir()
    for name in PROFILE_NAMES:
        (directory / f"{name}.json").write_text((DATA / f"{name}.json").read_text(encoding="utf-8"), encoding="utf-8")
    data = raw("emma")
    result = change(data)
    text = str(result) if isinstance(result, RawText) else json.dumps(data, ensure_ascii=False)
    (directory / "emma.json").write_text(text, encoding="utf-8")
    monkeypatch.setattr(profiles, "_DATA_DIR", directory)


@pytest.mark.parametrize(
    ("change", "fragment"),
    [
        (lambda d: RawText("{geen json"), "Testprofiel emma is niet te lezen"),
        (lambda d: RawText("[]"), "het bestand moet één JSON-object zijn"),
        (lambda d: d.pop("expected"), "het bestand mist expected"),
        (lambda d: d.update(extra=1), "onbekende onderdelen: extra"),
        (lambda d: d.update(name="sophie"), "'name' is 'sophie'"),
        (
            lambda d: d["confirmed_additions"].update(summary_content_hash="0" * 64),
            "'summary_content_hash' staat in geen",
        ),
        (
            lambda d: d["confirmed_additions"]["answers"].update(child_name=d["original"]["answers"]["child_name"]),
            "de aanvulling 'child_name' is gelijk aan het origineel",
        ),
        (lambda d: d["expected"].pop("confirmed"), "'expected' moet precies confirmed, original hebben"),
        (lambda d: d["expected"]["original"].update(outcome="misschien"), "'outcome' moet"),
        (lambda d: d["expected"]["original"].pop("notes"), "'expected.original' mist notes"),
        (lambda d: d["original"].pop("answers"), "'original' mist answers"),
        (
            lambda d: d.update(earlier_submissions=[{"intake_version": 0, "drop_answers": [], "replace_answers": {},
                                                     "note": ""}]),
            "intake_version (≥ 1)",
        ),
        (
            lambda d: d.update(counterexamples=[{"external_id": "profiel-emma-x", "intake_version": 1, "basis": "",
                                                 "payload": {"answers": {}}}]),
            "eigen external_id nodig",
        ),
        (
            lambda d: d.update(earlier_submissions=[{"intake_version": 1, "drop_answers": ["pet"],
                                                     "replace_answers": {}, "note": ""}]),
            "laat 'pet' weg, maar dat antwoord is er niet",
        ),
    ],
)
def test_broken_profile_file_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change, fragment: str) -> None:
    broken(tmp_path, monkeypatch, change)
    with pytest.raises(ValueError) as caught:
        load_profile("emma")
    assert fragment in str(caught.value)
    assert load_profile("noah").name == "noah"  # de andere bestanden blijven bruikbaar


def test_profiles_cover_the_test_situations() -> None:
    """Spec 01 §7.9: welke situatie uit de opdracht welk profiel dekt."""
    answers = {name: load_profile(name).submission["payload"]["answers"] for name in PROFILE_NAMES}
    assert {a["child_age"]["value"] for a in answers.values()} == {2, 3, 4, 5}
    assert {name for name, a in answers.items() if a["sibling_kind"]["state"] == "unknown"} == {"noah", "lucas"}
    originals = {name: load_profile(name, "original").submission["payload"]["answers"] for name in PROFILE_NAMES}
    assert {name for name, a in originals.items() if a["child_informed"].get("value") in ("no", "unclear")} == {
        "noah", "levi",
    }
    assert [card["called_by_child"] for card in answers["lucas"]["family_members"]["value"]] == ["mama", "mami"]
    assert {name for name, a in answers.items() if any(
        card["role"] in ("opa", "oma") for card in a["family_members"]["value"])} == {"levi", "mila"}
    assert answers["sophie"]["pet"]["value"]["kind"] == "pet"
    assert answers["sophie"]["baby_phase"]["value"] == "born"
    assert len(answers["noah"]) < len(answers["sophie"]) and len(answers["noah"]) < len(answers["mila"])
    # Wat nergens is ingevuld, blijft weg (not_answered): er is niets bijverzonnen.
    assert "usage_moment" not in originals["sophie"] and "child_address_form" not in originals["mila"]
    assert json.loads(json.dumps(answers, allow_nan=False)) == answers  # alles is gewone JSON
