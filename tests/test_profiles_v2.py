"""Tests voor de zes fictieve testgezinnen in vragenlijst 1.2 (pakket V2-STD).

Bronnen: ontwerp §17.3 en §4.7, en ``docs/STANDAARD-V2.md`` deel 5, 6, 9 en 10.

Elk gezin bestaat al in vragenlijst 1.1 (``tests/test_profiles.py``). Deze tests leggen 1.2 ernaast en bewijzen per
antwoord waar het vandaan komt: letterlijk overgenomen, omgezet (hetzelfde feit in een nieuwe keuze) of verzonnen voor
deze test. Welke vragen nog openstaan en welke route het verhaal krijgt, rekent een test uit het contract en de
standaard na; de regels daarvoor in de software zelf maakt pakket E-IN (ronde 5).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest

from kinderboek import profiles
from kinderboek.core import Backend
from kinderboek.core.canonical import sha256_json
from kinderboek.engine.standards import check_intake_shape, choice_label, load
from kinderboek.profiles import CONTRACT_VERSIONS, PROFILE_NAMES, VARIANTS, Profile, all_profiles, load_profile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "kinderboek" / "profiles" / "data"
STANDARD = (ROOT / "docs" / "STANDAARD-V2.md").read_text(encoding="utf-8")
DESIGN = (ROOT / "docs" / "ONTWERP-PRODUCTIE-ENGINE.md").read_text(encoding="utf-8")
SPEC01 = (ROOT / "docs" / "specs" / "01-intake-en-personalisatie.md").read_text(encoding="utf-8")

CONTRACT = load("intake_contract", "1.2").data
REPLACES = CONTRACT["replaces"]
#: Per gezin: het hoofdstuk van spec 01 en de leeftijd.
SECTIONS = {
    "sophie": ("7.2", 5), "noah": ("7.3", 2), "emma": ("7.4", 4), "lucas": ("7.5", 3), "levi": ("7.6", 4),
    "mila": ("7.7", 4),
}
#: Eén van deze drie heeft een verhaal nodig (minimum_for_story); zo staat dat in ``open_fields``.
ONE_OF = "laughs_about|catchphrase|feelings_observation"

#: sha256 van de bytes. Een profielbestand dat in de repository staat, verandert nooit meer: een andere inhoud is een
#: nieuwe versie van de vragenlijst of een nieuw profiel.
PINNED = {
    "1.1": {
        "sophie": "7657143b769a81fdb8065bd0a318803f8bdb62b0cb5b7c0500cc24fd71664d9f",
        "noah": "c042640d5fe4feead95d4fb60a815017c9028a7ba9160df575c218fdfba4b013",
        "emma": "ebf446691e46d33f39021be8ddef1b87764720221da1a54d78b68509eb1d3bed",
        "lucas": "c5ff1bb394b69ad0e4e12cbd52f4ec818c69fd7bd114f4f6a0ba67e03e7d33c2",
        "levi": "9808c45baaac6fd2d05bbeb096a89fd76adb59db3d480e8ebf77e41706d679e0",
        "mila": "73b4a12615697a239f57e56168cb05f34344dd6f9db1c490cd6b7ea012ff3e60",
    },
    "1.2": {
        "sophie": "5d5daf74e58f9238a20e522aa21380bf466e975a34ce9bc7dc33920a9f6f0f2b",
        "noah": "b520d38793c2b476d937b281290aaec2875d70645295c266dfc79f901203e219",
        "emma": "8403d4110eb1ad9e34c2a97deb4d7f730091593e2436ac940b87289df91c4773",
        "lucas": "cf14086750a2dcf83f05bf24bfb06a56be43b84f58b2f24cbb6e73e884e73394",
        "levi": "59142bf7feb7449bbaa2008f67a727523dccf0e862f45065faa2ecb0b380f6c2",
        "mila": "bb6b26f38ed4e5d38d35e50f2057d6ee4555bde309fb8ac5187bf3a81bb574d8",
    },
}


def path_of(name: str, version: str) -> Path:
    return DATA / f"{name}.json" if version == "1.1" else DATA / version / f"{name}.json"


def raw(name: str, version: str = "1.2") -> dict:
    return json.loads(path_of(name, version).read_text(encoding="utf-8"))


def answers_of(name: str, variant: str = "confirmed", version: str = "1.2") -> dict:
    return load_profile(name, variant, contract_version=version).submission["payload"]["answers"]


def submissions_of(profile: Profile) -> list[dict]:
    return [profile.submission, *profile.earlier_submissions, *profile.counterexamples]


def strings(value: object, key: str = ""):
    """Alle teksten in een waarde, met de naam van het onderdeel waar ze in staan."""
    if isinstance(value, dict):
        for name, item in value.items():
            yield from strings(item, name)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from strings(item, key)
    elif isinstance(value, str):
        yield key, value


# --- wat het contract zegt, hier nagerekend ---------------------------------------------------


def asked(ask_when: dict | None, answers: dict) -> bool:
    """Wordt een vraag met deze voorwaarde gesteld bij deze antwoorden?"""
    if ask_when is None:
        return True
    if "any_of" in ask_when:
        return any(asked(case, answers) for case in ask_when["any_of"])
    return all(answers.get(key, {}).get("value") in values for key, values in ask_when.items())


def counts(key: str, answers: dict) -> bool:
    """Heeft deze vraag een antwoord? 'Weten we nog niet' telt alleen waar de standaard het goedvindt."""
    state = answers.get(key, {"state": "not_answered"})["state"]
    if state == "unknown":
        return CONTRACT["fields"][key].get("unknown_counts", False)
    return CONTRACT["answer_states"][state]["counts_as_answer"]


def open_fields(answers: dict) -> list[str]:
    """De verplichte vragen zonder antwoord, in de volgorde van het contract, en wat een verhaal nog mist."""
    fields, minimum = CONTRACT["fields"], CONTRACT["minimum_for_story"]
    found = [
        key for key, field in fields.items()
        if (field["required"] or key in minimum["all_of"])
        and not field.get("card_only")
        and asked(field.get("ask_when"), answers)
        and not counts(key, answers)
    ]
    if not any(counts(key, answers) for key in minimum["any_of"]):
        found.append("|".join(minimum["any_of"]))
    return found


def route_of(answers: dict) -> str | None:
    """De verhaalroute volgens Standaard V2 deel 6, stap 1. None: die volgt nog niet, of een mens kijkt eerst."""
    value = {key: answer.get("value") for key, answer in answers.items()}
    if value.get("baby_phase") == "born":
        age = value.get("baby_age_months")
        if not isinstance(age, int):
            return None
        return "newborn" if age < 4 else "baby_joins_in"
    if value.get("child_informed") == "no_book_may_tell":
        return "news"
    if value.get("child_informed") is None:
        return None
    return value.get("book_moment")  # 'waiting' en 'around_birth' heten ook als route zo


# ----------------------------------------------------------------------------
# Zes gezinnen, twee varianten, twee vragenlijsten
# ----------------------------------------------------------------------------


def test_six_families_in_both_questionnaires() -> None:
    assert CONTRACT_VERSIONS == ("1.1", "1.2")
    assert sorted(path.name for path in (DATA / "1.2").iterdir()) == sorted(f"{name}.json" for name in PROFILE_NAMES)
    loaded = all_profiles()
    assert [(profile.name, profile.variant) for profile in loaded] == [
        (name, variant) for name in PROFILE_NAMES for variant in VARIANTS
    ]
    for profile in loaded:
        section, age = SECTIONS[profile.name]
        assert profile.contract_version == profile.submission["payload"]["contract_version"] == "1.2"
        assert profile.source.startswith(f"docs/specs/01-intake-en-personalisatie.md §{section}, omgezet naar ")
        assert "docs/STANDAARD-V2.md deel 5" in profile.source
        answers = profile.submission["payload"]["answers"]
        assert answers["child_name"]["value"] == profile.name.capitalize()
        assert answers["child_age"] == {"state": "answered", "value": age}
        assert f"### {section} {profile.name.capitalize()} ({age} jaar)" in SPEC01
        assert set(profile.expected) == {"outcome", "route", "reason", "open_fields", "notes"}
        assert profile.expected["reason"].strip() and profile.expected["notes"].strip()
        assert isinstance(profile.not_carried_over, tuple) and profile.not_carried_over
    # Zonder versie krijg je de vragenlijst van nu; de oude vraag je uitdrukkelijk.
    assert load_profile("emma") == load_profile("emma", "confirmed", contract_version="1.2")
    assert all_profiles() == all_profiles(contract_version="1.2") != all_profiles(contract_version="1.1")
    with pytest.raises(TypeError):
        load_profile("emma", "confirmed", "1.1")  # type: ignore[misc]
    old = load_profile("emma", contract_version="1.1")
    assert (old.contract_version, old.provenance, old.not_carried_over) == ("1.1", {}, ())
    assert old.submission["payload"]["contract_version"] == "1.1"


@pytest.mark.parametrize("version", ["1.0", "1.3", "", "1.20", 1.2, 1, None, True, ["1.2"]])
def test_unknown_contract_version(version: object) -> None:
    message = f"Onbekende versie van de vragenlijst {version!r} (bekend, als tekst: '1.1', '1.2')."
    with pytest.raises(ValueError) as caught:
        load_profile("noah", contract_version=version)  # type: ignore[arg-type]
    assert str(caught.value) == message
    with pytest.raises(ValueError) as caught:
        all_profiles(contract_version=version)  # type: ignore[arg-type]
    assert str(caught.value) == message


def test_external_ids_differ_from_1_1() -> None:
    """Een inzending van 1.2 is nooit dezelfde als een van 1.1: het nummer eindigt op '-1.2'."""
    found: dict[str, dict[str, set[tuple[str, int]]]] = {}
    for version in CONTRACT_VERSIONS:
        ids = found.setdefault(version, {})
        for profile in all_profiles(contract_version=version):
            suffix = "" if version == "1.1" else "-1.2"
            assert profile.submission["external_id"] == f"profiel-{profile.name}-{profile.variant}{suffix}"
            assert profile.submission["intake_version"] == (2 if profile.name == "levi" else 1)
            for submission in submissions_of(profile):
                assert set(submission) == {"source", "external_id", "intake_version", "payload"}
                assert submission["source"] == "test"
                assert submission["external_id"].endswith("-1.2") is (version == "1.2")
                ids.setdefault(submission["external_id"], set()).add(submission["intake_version"])
    old, new = found["1.1"], found["1.2"]
    assert not set(old) & set(new)
    assert {f"{external_id}-1.2": versions for external_id, versions in old.items()} == new
    assert len(new) == 13  # twaalf varianten en de oudere Lucas
    assert {external_id for external_id, versions in new.items() if versions == {1, 2}} == {
        "profiel-levi-confirmed-1.2", "profiel-levi-original-1.2",
    }


def test_confirmed_is_original_plus_the_invented_answers() -> None:
    for name in PROFILE_NAMES:
        data = raw(name)
        original = load_profile(name, "original").submission["payload"]
        confirmed = load_profile(name).submission["payload"]
        # Het origineel is nergens bevestigd: ook niet bij Levi, want dat akkoord hoorde bij de oude vragenlijst.
        assert original == data["original"] and set(original) == {"contract_version", "answers"}, name
        additions = data["confirmed_additions"]["answers"]
        assert confirmed["answers"] == {**original["answers"], **additions}, name
        changed = {key for key, answer in confirmed["answers"].items() if answer != original["answers"].get(key)}
        assert changed == set(additions), name
        assert set(confirmed) == {
            "contract_version", "answers", "summary_confirmed", "summary_confirmed_at", "summary_content_hash",
        }
        assert confirmed["summary_confirmed"] is True and confirmed["summary_confirmed_at"] == "2026-12-26T10:00:00Z"
        # De hash hoort bij precies deze antwoorden en staat in geen bestand: de lader rekent hem uit.
        assert confirmed["summary_content_hash"] == sha256_json(confirmed["answers"])
        assert "summary_content_hash" not in json.dumps(data)


# ----------------------------------------------------------------------------
# Waar elk antwoord vandaan komt
# ----------------------------------------------------------------------------


def with_provenance(name: str):
    """Elke inzending van een gezin met haar herkomst en dezelfde inzending in 1.1: (waar, 1.2, herkomst, 1.1)."""
    data = raw(name)
    for variant in VARIANTS:
        new = load_profile(name, variant)
        old = load_profile(name, variant, contract_version="1.1")
        yield f"{name} {variant}", new.submission, dict(new.provenance), old.submission
        for item, new_item, old_item in zip(
            data["earlier_submissions"], new.earlier_submissions, old.earlier_submissions, strict=True
        ):
            kept = {key: origin for key, origin in new.provenance.items() if key not in item["drop_answers"]}
            yield f"{name} {variant}, eerder", new_item, {**kept, **item["provenance"]}, old_item
        for item, new_item, old_item in zip(
            data["counterexamples"], new.counterexamples, old.counterexamples, strict=True
        ):
            yield f"{name} {variant}, tegenvoorbeeld", new_item, item["provenance"], old_item


def test_every_answer_has_a_provenance() -> None:
    seen: dict[str, int] = {}
    for name in PROFILE_NAMES:
        for where, submission, provenance, _ in with_provenance(name):
            answers = submission["payload"]["answers"]
            assert set(provenance) == set(answers), where
            for key, origin in provenance.items():
                assert origin in ("taken_over", "converted", "fictitious"), (where, key)
                seen[origin] = seen.get(origin, 0) + 1
                # Er is geen ouder die een verzonnen antwoord gaf: dan staan er ook geen woorden van een ouder bij.
                if origin == "fictitious":
                    assert "source_text" not in answers[key], (where, key)
        # In het origineel, de eerdere inzending en het tegenvoorbeeld staat niets wat verzonnen is.
        assert "fictitious" not in load_profile(name, "original").provenance.values(), name
        data = raw(name)
        for item in (*data["earlier_submissions"], *data["counterexamples"]):
            assert "fictitious" not in item["provenance"].values(), name
        # De bevestigde variant voegt vooral verzonnen antwoorden toe, en zegt dat er per antwoord bij.
        assert load_profile(name).provenance == {
            **data["provenance"]["original"], **data["provenance"]["confirmed_additions"],
        }
    assert min(seen.values()) > 40, seen


ROLES = {"mama": "mother", "mami": "mother", "papa": "father", "opa": "grandfather", "oma": "grandmother"}


def convert(where: str, key: str, old: dict) -> dict:
    """Hetzelfde feit uit 1.1, in de woorden van 1.2. Gokken kan hier niet: er is per vraag maar één uitkomst.

    De drie plekken met 'besluit van de lead' gaan verder dan letterlijk omzetten. Ze staan zo in de aanwijzingen
    voor dit pakket en in de notities van het profiel.
    """
    name = where.split()[0]
    if key == "sibling_kind":  # 'geslacht onbekend' was een toestand, 'nog een verrassing' is nu een keuze
        assert old[key]["state"] == "unknown"
        return {**old[key], "state": "answered", "value": "surprise"}
    if key.startswith("appearance."):
        words = {"kort krullend": "korte krullen", "donker": "donkerbruin"}  # donker: besluit van de lead
        label = words.get(old[key]["value"], old[key]["value"])
        (choice,) = [choice for choice, known in CONTRACT["fields"][key]["choice_labels"].items() if known == label]
        return {**old[key], "value": choice}
    if key == "family_members":
        cards = [{"id": card["id"], "kind": "person", "relation": ROLES[card["role"]],
                  "called_by_child": card["called_by_child"]} for card in old[key]["value"]]
        return {**old[key], "value": cards}
    if key == "pet":
        card = old[key]["value"]
        assert card["role"] == "hond"
        return {**old[key], "value": {"id": card["id"], "kind": "pet", "species": "dog", "name": card["name"]}}
    if key == "birth_care_persons":  # zonder kaarten staan de mensen er in de woorden van de ouder
        value = {"other_text": old[key]["source_text"], "plan_certainty": old[key]["value"]["plan_certainty"]}
        return {**old[key], "value": value}
    if key == "favourite_toy.kind":
        words = old["favourite_toy.description"]
        labels = CONTRACT["fields"][key]["choice_labels"]
        (choice,) = [choice for choice, label in labels.items() if label in words["value"]]
        return {**words, "value": choice}
    if key == "feelings_observation":  # wat het kind verwacht, hoort nu bij dezelfde vraag: beide zinnen, letterlijk
        text = f"{old[key]['source_text']} {old['child_expectation']['source_text']}"
        return {"state": "answered", "value": text, "source_text": text}
    if key == "finds_difficult":
        words = old["child_concerns"]
        if words["state"] == "unknown":
            return words
        if words["value"] == ["nothing_noticed"]:
            return {"state": "nothing_noticed", "source_text": words["source_text"]}
        if name == "sophie":  # 1.1 had alleen de keuze 'aandacht delen', zonder woorden van de ouder
            assert words == {"state": "answered", "value": ["sharing_attention"]}
            return {"state": "answered", "value": "Dat mama minder tijd heeft."}  # besluit van de lead
        text = words["source_text"]
        return {**words, "value": text if text.endswith(".") else f"{text[0].upper()}{text[1:]}."}
    assert key == "parent_goal", key
    (goal,) = old["parent_goals"]["value"]
    if name == "noah":  # ‘Dat hij eraan went.’ is wennen aan het dagelijks leven: besluit van de lead
        assert goal == "other" and old["parent_goals"]["source_text"] == "Dat hij eraan went."
        goal = "get_used_to_daily_life"
    return {**old["parent_goals"], "value": goal}


def test_carried_over_answers_equal_1_1() -> None:
    """Overgenomen is letterlijk gelijk, in dezelfde variant. Omgezet is hetzelfde feit, zonder te gokken."""
    taken, converted = 0, set()
    for name in PROFILE_NAMES:
        for where, submission, provenance, before in with_provenance(name):
            answers, old = submission["payload"]["answers"], before["payload"]["answers"]
            for key, origin in provenance.items():
                if origin == "taken_over":
                    assert key in old and answers[key] == old[key], (where, key)
                    taken += 1
                elif origin == "converted":
                    assert answers[key] == convert(where, key, old), (where, key)
                    converted.add((where, key))
                else:
                    # Verzonnen is echt nieuw: niet stilletjes toch hetzelfde als wat 1.1 al had.
                    assert answers[key] != old.get(key), (where, key)
    assert taken > 150 and len(converted) > 50
    # De drie besluiten van de lead staan er, voor wie het profiel leest, ook in gewone woorden bij.
    for name in ("noah", "lucas", "sophie"):
        assert "besluit van de lead" in load_profile(name).expected["notes"], name


def test_words_of_the_parent_stay_literal() -> None:
    """Elke ``source_text`` staat teken voor teken in spec 01; alleen bij vraag 14 zijn het er twee na elkaar."""
    checked = 0
    for name in PROFILE_NAMES:
        for where, submission, provenance, before in with_provenance(name):
            for key, answer in submission["payload"]["answers"].items():
                if "source_text" not in answer:
                    continue
                text = answer["source_text"]
                if key == "feelings_observation" and provenance[key] == "converted":
                    old = before["payload"]["answers"]
                    parts = [old[part]["source_text"] for part in (key, "child_expectation")]
                    assert " ".join(parts) == text, where
                else:
                    parts = [text]
                assert all(part in SPEC01 for part in parts), (where, key)
                checked += 1
    assert checked > 180


def test_every_not_carried_over_answer_has_a_reason() -> None:
    """Wat 1.1 wist en 1.2 niet meer heeft, staat er met de reden bij: niets verdwijnt stil, niets staat er te veel."""

    def carried(key: str, provenance: dict[str, str]) -> bool:
        if provenance.get(key) == "taken_over":
            return True
        successor = REPLACES[key]["new"] if key in REPLACES else key
        return successor is not None and provenance.get(successor) == "converted"

    for name in PROFILE_NAMES:
        old, new = raw(name, "1.1"), raw(name)
        in_original = new["provenance"]["original"]
        in_confirmed = {**in_original, **new["provenance"]["confirmed_additions"]}
        lost = {key for key in old["original"]["answers"] if not carried(key, in_original)}
        lost |= {key for key in old["confirmed_additions"]["answers"] if not carried(key, in_confirmed)}
        if "summary_confirmed" in old["original"]:
            lost.add("summary_confirmed")
        listed = [(name, lost, new["not_carried_over"])]
        for item, before in zip(new["counterexamples"], old["counterexamples"], strict=True):
            keys = {key for key in before["payload"]["answers"] if not carried(key, item["provenance"])}
            listed.append((f"{name}, tegenvoorbeeld", keys, item["not_carried_over"]))
        for where, expected, items in listed:
            assert {item["key"] for item in items} == expected, where
            assert len(items) == len(expected), where
            for item in items:
                assert set(item) == {"key", "reason"} and item["reason"].strip().endswith("."), (where, item["key"])
                # Vervalt de vraag, dan is de reden die van het contract, eventueel met een toelichting erachter.
                if item["key"] in REPLACES and REPLACES[item["key"]]["new"] is None:
                    assert item["reason"].startswith(REPLACES[item["key"]]["reason"]), (where, item["key"])
        assert load_profile(name).not_carried_over == tuple(new["not_carried_over"])
    # Omzetten zou hier gokken zijn (aanwijzing 11). De vraag blijft open in het origineel; de reden zegt dat.
    for name, key, still_open in (
        ("noah", "child_informed", "child_informed"),
        ("levi", "child_informed", "child_informed"),
        ("levi", "family_members", "family_members"),
        ("sophie", "child_concerns", "finds_difficult"),
        ("sophie", "appearance.hair_style", "appearance.hair_style"),
        ("sophie", "appearance.distinguishing_features", "appearance.glasses"),
        ("emma", "appearance.hair_style", "appearance.hair_style"),
        ("mila", "appearance.hair_style", "appearance.hair_style"),
    ):
        reasons = {item["key"]: item["reason"] for item in load_profile(name).not_carried_over}
        assert "blijft open in original" in reasons[key], (name, key)
        assert still_open not in answers_of(name, "original"), (name, key)
    (levi_goals,) = [item for item in load_profile("levi").not_carried_over if item["key"] == "parent_goals"]
    assert "twee doelen" in levi_goals["reason"]


# ----------------------------------------------------------------------------
# De gezinnen naast het contract en de standaard
# ----------------------------------------------------------------------------


def test_confirmed_families_fit_the_contract() -> None:
    """Elke inzending heeft de vorm van vragenlijst 1.2: de twaalf varianten, Levi's eerdere en de oudere Lucas."""
    contract, old_contract = load("intake_contract", "1.2"), load("intake_contract", "1.1")
    checked = 0
    for profile in all_profiles():
        for submission in submissions_of(profile):
            assert check_intake_shape(submission["payload"], contract) == [], (profile.name, submission["external_id"])
            assert check_intake_shape(submission["payload"], old_contract), submission["external_id"]
            checked += 1
    assert checked == 12 + 2 + 2
    # Hooguit drie mensen, en 'zwanger' alleen bij een gezin dat nog wacht: steeds precies één kaart.
    for name in PROFILE_NAMES:
        answers = answers_of(name)
        cards = answers["family_members"]["value"]
        assert 1 <= len(cards) <= 3
        pregnant = [card["id"] for card in cards if card.get("pregnant")]
        assert pregnant == ([] if answers["baby_phase"]["value"] == "born" else ["mama"]), name
        # Wie op een kaart staat, is te tekenen: haar, kapsel en huid zijn gekozen.
        for card in cards:
            assert {"hair_color", "hair_style", "skin_tone"} <= set(card["appearance"]), (name, card["id"])
            assert all(answer["state"] == "answered" for answer in card["appearance"].values()), (name, card["id"])


def test_required_answers_present_when_confirmed() -> None:
    fields = CONTRACT["fields"]
    for name in PROFILE_NAMES:
        profile = load_profile(name)
        answers = profile.submission["payload"]["answers"]
        assert open_fields(answers) == profile.expected["open_fields"] == [], name
        assert profile.expected["outcome"] == "pass", name
        for key, field in fields.items():
            if field["required"] and not field.get("card_only") and asked(field.get("ask_when"), answers):
                assert counts(key, answers), (name, key)
            # Een vraag die niet gesteld is, heeft geen antwoord met een waarde: dat zou elkaar tegenspreken.
            if key in answers and not asked(field.get("ask_when"), answers):
                assert answers[key]["state"] in ("not_applicable", "not_answered"), (name, key)
        # Genoeg voor een verhaal: het moment, wat het kind graag doet, en iets eigens.
        assert all(counts(key, answers) for key in CONTRACT["minimum_for_story"]["all_of"]), name
        assert any(counts(key, answers) for key in CONTRACT["minimum_for_story"]["any_of"]), name
        # Een dubbelzinnige wens is uitgelegd in de woorden van het profiel, en bevestigd.
        for item in answers.get("wish_interpretations", {}).get("value", []):
            assert item["confirmed"] is True and item["source_text"] == answers[item["field"]]["value"], name
    assert {name for name in PROFILE_NAMES if "wish_interpretations" in answers_of(name)} == {"sophie", "levi", "mila"}


def test_open_fields_of_original_follow_from_the_contract() -> None:
    known = {**CONTRACT["fields"], ONE_OF: None}
    for name in PROFILE_NAMES:
        profile = load_profile(name, "original")
        answers = profile.submission["payload"]["answers"]
        assert profile.expected["open_fields"] == open_fields(answers), name
        assert profile.expected["outcome"] == "needs_input" and profile.expected["open_fields"], name
        assert set(profile.expected["open_fields"]) <= set(known), name
    # Alleen bij Noah en Levi is er nog niets om de grap of het eigen trekje op te bouwen.
    assert {name for name in PROFILE_NAMES if ONE_OF in load_profile(name, "original").expected["open_fields"]} == {
        "noah", "levi",
    }
    # De helper rekent echt: haal een antwoord weg, dan staat precies die vraag open.
    for key in ("child_name", "book_moment", "special_moment", "interests"):
        answers = answers_of("noah")
        del answers[key]
        assert open_fields(answers) == [key], key
    answers = answers_of("sophie")
    for key in CONTRACT["minimum_for_story"]["any_of"]:
        answers[key] = {"state": "unknown"}
    assert open_fields(answers) == [ONE_OF]


def test_routes_match_the_standard() -> None:
    # Per gezin de route van de tabel in ontwerp §17.3.
    table = DESIGN[DESIGN.index("| Gezin | Route |") : DESIGN.index("Routesleutels (E-IN legt de regel vast):")]
    rows = {name.lower(): route for name, route in re.findall(r"^\| (\w+) \(\d\) \| `(\w+)` \|", table, flags=re.M)}
    assert set(rows) == set(PROFILE_NAMES)
    for name in PROFILE_NAMES:
        confirmed, original = load_profile(name), load_profile(name, "original")
        assert confirmed.expected["route"] == rows[name] == route_of(answers_of(name)), name
        # In het origineel ontbreekt bij elk gezin nog iets waar de route van afhangt.
        assert original.expected["route"] is None and route_of(answers_of(name, "original")) is None, name
    # De voorbeelden die Standaard V2 zelf noemt (deel 6, stap 1).
    assert "Voorbeelden: Noah en Lucas zijn Wachten. Mila is Rond de geboorte. Sophie is Pas geboren." in STANDARD
    assert (rows["noah"], rows["lucas"], rows["mila"], rows["sophie"]) == (
        "waiting", "waiting", "around_birth", "newborn",
    )
    # De route die geen gezin heeft, is te maken uit Sophie met een oudere baby. En de grenzen van de standaard:
    # jonger dan 4 maanden, 4 maanden of ouder, en ouder dan een jaar (dan kijkt een mens).
    for age, route in ((0, "newborn"), (3, "newborn"), (4, "baby_joins_in"), (12, "baby_joins_in"),
                       ("older_than_year", None)):
        answers = {**answers_of("sophie"), "baby_age_months": {"state": "answered", "value": age}}
        assert route_of(answers) == route, age
        payload = {"contract_version": "1.2", "answers": answers}
        assert check_intake_shape(payload, load("intake_contract", "1.2")) == [] and open_fields(answers) == []
    # ‘Vertellen de ouders het eerst zelf? Dan is het de route Wachten.’
    assert "Vertellen de ouders het eerst zelf? Dan is het de route Wachten." in STANDARD
    levi = {**answers_of("levi"), "child_informed": {"state": "answered", "value": "no_parents_tell_first"}}
    assert route_of(levi) == "waiting"
    # De lader kent precies de routes van het ontwerp.
    text = DESIGN[DESIGN.index("Routesleutels (E-IN legt de regel vast):") :].split("Geen testgezin")[0]
    assert list(profiles._ROUTES) == re.findall(r"`(\w+)`", text)


def test_families_match_the_stories_of_the_standard() -> None:
    """De verzonnen antwoorden passen bij de verhalen en platen van Standaard V2 en bij de tabel van ontwerp §17.3."""
    table = DESIGN[DESIGN.index("| Gezin | Route |") : DESIGN.index("Routesleutels (E-IN legt de regel vast):")]
    rows = re.findall(r"^\| (\w+) \(\d\) \| `\w+` \| (.+) \|$", table, flags=re.M)
    facts = {name.lower(): text for name, text in rows}
    assert set(facts) == set(PROFILE_NAMES)

    def value(name: str, key: str) -> object:
        return answers_of(name)[key].get("value")

    def card(name: str, card_id: str) -> dict:
        (found,) = [item for item in answers_of(name)["family_members"]["value"] if item["id"] == card_id]
        return {"pregnant": found.get("pregnant", False),
                **{part: answer["value"] for part, answer in found["appearance"].items()}}

    # Noah: zoals op de platen, en de grap van zijn verhaal (deel 10).
    assert "roodbruine korte krullen, lichte huid, bruine ogen, okergele trui" in facts["noah"]
    assert [value("noah", f"appearance.{part}") for part in ("hair_color", "hair_style", "skin_tone", "eye_color")] == [
        "red_brown", "short_curls", "light", "brown",
    ]
    assert value("noah", "clothing") == "Zijn okergele trui."
    assert "mama zwanger, bruin haar in een knot; papa donker kort krullend haar met stoppels" in facts["noah"]
    mama, papa = card("noah", "mama"), card("noah", "papa")
    assert (mama["pregnant"], mama["hair_color"], mama["hair_style"]) == (True, "brown", "bun")
    assert (papa["hair_color"], papa["hair_style"], papa["facial_hair"]) == ("dark_brown", "short_curls", "stubble")
    assert value("noah", "catchphrase") == "Broem!" and "zegt vaak ‘Broem!’" in facts["noah"]
    assert "BROEM!" in STANDARD
    assert "Papa rijdt expres de verkeerde kant op." in value("noah", "special_moment")
    assert "‘Verkeerde kant, papa!’" in STANDARD
    assert "roodbruin" in load_profile("noah").expected["notes"]  # 1.1 zei bruin; de notitie legt het verschil uit

    # Lucas: precies de verzonnen testantwoorden die deel 9 noemt.
    assert (
        "Verzonnen testantwoorden: mama is zwanger, Lucas zegt vaak ‘Ik ook!’, hij lacht als mami hem nadoet, "
        "dicht bij mama zitten helpt."
    ) in STANDARD
    assert card("lucas", "mama")["pregnant"] is True and card("lucas", "mami")["pregnant"] is False
    assert value("lucas", "catchphrase") == "Ik ook!" and value("lucas", "laughs_about") == "Als mami hem nadoet."
    assert value("lucas", "what_helps") == ["on_lap"]
    assert (value("lucas", "favourite_toy.name"), value("lucas", "favourite_toy.kind")) == ("Beer", "bear")

    # Mila, Emma, Levi en Sophie: de tabel van het ontwerp.
    assert [item["id"] for item in answers_of("mila")["family_members"]["value"]] == ["mama", "papa", "oma"]
    assert value("mila", "birth_care_persons") == {"refs": ["oma"], "plan_certainty": "expected"}
    assert (value("mila", "favourite_toy.name"), value("mila", "favourite_toy.kind")) == ("Dikkie", "dinosaur")
    assert "poten" in value("mila", "laughs_about") and "lacht om dieren met te veel poten" in facts["mila"]
    assert value("emma", "favourite_toy.kind") == "rabbit" and "een konijntje als knuffel" in facts["emma"]
    assert [item["source_text"] for item in value("emma", "interests")] == ["dansen", "poppen"]
    assert [item["id"] for item in answers_of("levi")["family_members"]["value"]] == ["mama", "papa", "opa"]
    assert "oma komt niet in beeld" in facts["levi"]
    assert "oma komt niet in beeld" in load_profile("levi").expected["notes"]
    assert "Levi heeft 4 gezinsleden. In vragenlijst 1.2 mogen er 3 in het boek. Leg vast welke." in STANDARD
    assert "Klokhuis" in facts["levi"] and "klokhuis" in value("levi", "special_moment")
    assert value("levi", "child_informed") == "no_book_may_tell"
    assert value("sophie", "baby_age_months") == 1 and "baby (zusje) van 1 maand" in facts["sophie"]
    assert value("sophie", "appearance.glasses") == "round" and "ronde bril" in facts["sophie"]
    assert value("sophie", "pet")["name"] == "Bo" and value("sophie", "pet")["species"] == "dog"
    # De naam van Sophies zusje is niet gegeven. Er wordt er nooit een verzonnen.
    assert answers_of("sophie")["baby_name"] == {"state": "not_answered"}
    assert all("baby_name" not in answers_of(name) for name in PROFILE_NAMES if name != "sophie")
    # Elk doel en elke keuze is in gewone woorden terug te lezen.
    assert choice_label(load("intake_contract", "1.2"), "parent_goal", value("sophie", "parent_goal")) == (
        "zich geliefd voelen"
    )


# ----------------------------------------------------------------------------
# Levi's eerdere inzending en de oudere Lucas
# ----------------------------------------------------------------------------


def test_levi_sent_a_shorter_submission_first() -> None:
    """Dezelfde ouder, eerst korter: zo kan E-IN met 1.2 testen dat de laatste versie geldt."""
    for variant in VARIANTS:
        levi = load_profile("levi", variant)
        (earlier,) = levi.earlier_submissions
        assert earlier["external_id"] == levi.submission["external_id"] == f"profiel-levi-{variant}-1.2"
        assert (earlier["intake_version"], levi.submission["intake_version"]) == (1, 2)
        # Nooit bevestigd, dus zonder samenvatting en zonder hash.
        assert set(earlier["payload"]) == {"contract_version", "answers"}
        old, new = earlier["payload"]["answers"], levi.submission["payload"]["answers"]
        assert set(new) - set(old) == {"special_moment", "special_moment_with"} and set(old) <= set(new)
        assert {key for key in old if old[key] != new[key]} == {"interests"}
        assert "lego" not in json.dumps(earlier).lower() and "klokhuis" not in json.dumps(earlier).lower()
        assert "bouwen met LEGO" in json.dumps(new) and "klokhuis" in new["special_moment"]["value"]
        # Het contract vraagt juist wat hier ontbreekt.
        assert {"special_moment", "special_moment_with"} <= set(open_fields(old))
    assert all(load_profile(name).earlier_submissions == () for name in PROFILE_NAMES if name != "levi")


def test_older_lucas_is_another_child() -> None:
    """Een naam is geen bewijs dat twee inzendingen bij elkaar horen (spec 01 §7.5, PL-14): ook niet in 1.2."""
    confirmed, original = load_profile("lucas"), load_profile("lucas", "original")
    assert confirmed.counterexamples == original.counterexamples
    (older,) = confirmed.counterexamples
    assert (older["external_id"], older["intake_version"]) == ("tegenvoorbeeld-oudere-lucas-1.2", 1)
    assert set(older["payload"]) == {"contract_version", "answers"}
    answers = older["payload"]["answers"]
    assert answers["child_name"]["value"] == "Lucas"
    assert [item["source_text"] for item in answers["interests"]["value"]] == ["voetbal", "Playmobil"]
    # De opmerking '3,5 jaar' vraagt 1.2 niet meer; dat staat er met de reden bij.
    assert "child_age_note" not in answers
    (item,) = raw("lucas")["counterexamples"]
    assert [entry["key"] for entry in item["not_carried_over"]] == ["child_age_note"]
    for profile in all_profiles():
        for submission in (profile.submission, *profile.earlier_submissions):
            assert "playmobil" not in json.dumps(submission).lower(), (profile.name, profile.variant)
    assert all(load_profile(name).counterexamples == () for name in PROFILE_NAMES if name != "lucas")


# ----------------------------------------------------------------------------
# Opslaan, privacy en de bestanden zelf
# ----------------------------------------------------------------------------


def test_submissions_fit_the_database(backend: Backend) -> None:
    """Alle inzendingen van 1.1 en 1.2 samen in één database, via de gewone dienst: niets botst, alles blijft heel."""
    projects: dict[str, int] = {}
    stored: dict[tuple[str, int], tuple[str, dict]] = {}
    for version in CONTRACT_VERSIONS:
        for profile in all_profiles(contract_version=version):
            for submission in sorted(submissions_of(profile), key=lambda item: item["intake_version"]):
                external_id, intake_version = submission["external_id"], submission["intake_version"]
                receipt = backend.intake.receive(
                    **submission, contract_version=version, title=f"Proef {external_id}", actor="Tester (fictief)",
                )
                # De oudere Lucas hoort bij beide varianten: de tweede keer is precies dezelfde inzending.
                assert receipt.created is ((external_id, intake_version) not in stored), external_id
                # Elk nummer een eigen project; Levi's tweede versie komt bij het project van de eerste.
                assert receipt.project_created is (external_id not in projects), external_id
                project_id = projects.setdefault(external_id, receipt.submission.project_id)
                assert receipt.submission.project_id == project_id
                stored[external_id, intake_version] = (version, submission["payload"])
    assert len(stored) == 2 * (12 + 2 + 1) and len(set(projects.values())) == len(projects) == 2 * 13
    with backend.db.read() as conn:
        rows = conn.execute(
            "SELECT external_id, intake_version, contract_version, payload FROM intake_submissions"
        ).fetchall()
    assert {(row[0], row[1]): (row[2], json.loads(row[3])) for row in rows} == stored
    assert backend.check_integrity() == []


def test_no_contact_data() -> None:
    """Alles is verzonnen: geen achternaam, e-mail, telefoon, adres, website, geboortedatum of nieuw merk."""
    brands = ("lego", "klokhuis", "playmobil")
    for name in PROFILE_NAMES:
        text = path_of(name, "1.2").read_text(encoding="utf-8")
        lowered = text.lower()
        assert "@" not in text and "http" not in lowered and "www." not in lowered, name
        assert not re.search(r"\+\d|\b0\d{1,3}[- ]?\d{6,8}\b|\d{6,}", text), name  # telefoon of lange nummers
        assert not re.search(r"\b\d{4}\s?[A-Z]{2}\b", text), name  # postcode
        assert not re.search(r"(straat|laan|plein|gracht|kade|dijk|steeg|weg)\s*\d", lowered), name
        for word in ("email", "e-mail", "phone", "telefoon", "address", "adres", "postcode", "surname", "achternaam",
                     "last_name", "full_name", "birth_date", "geboortedatum", "bsn", "iban"):
            assert f'"{word}"' not in lowered, (name, word)
        # De enige datum is het tijdstip van het akkoord (testaanname), geen geboortedatum of uitgerekende datum.
        assert set(re.findall(r"\d{4}-\d{2}-\d{2}", text)) <= {"2026-12-26"}, name
        # Een merknaam staat er alleen als hij in hetzelfde profiel van 1.1 al stond.
        before = path_of(name, "1.1").read_text(encoding="utf-8").lower()
        assert all(brand in before for brand in brands if brand in lowered), name
    for profile in all_profiles():
        for submission in submissions_of(profile):
            answers = submission["payload"]["answers"]
            assert answers["child_name"]["value"] in {name.capitalize() for name in PROFILE_NAMES}
            for card in answers.get("family_members", {}).get("value", []):
                # Mensen hebben alleen het woord waarmee het kind ze noemt; een voornaam past niet eens op de kaart.
                assert card["called_by_child"] in ROLES and card["relation"] == ROLES[card["called_by_child"]]
            assert answers.get("favourite_toy.name", {}).get("value") in (None, "Beer", "Dikkie", "Flop")
        # In de verzonnen antwoorden staat midden in een zin geen naam, behalve die van de hond.
        answers = profile.submission["payload"]["answers"]
        for key, origin in profile.provenance.items():
            if origin == "fictitious":
                for _, text in strings(answers[key].get("value")):
                    for sentence in re.split(r"(?<=[.!?:]) ", text):
                        names = {word for word in sentence.split()[1:] if word[0].isupper()}
                        assert names <= {"Bo"}, (profile.name, key)


def test_profile_files_pinned() -> None:
    """Een profielbestand verandert nooit meer, ook dat van 1.1 niet: V2-STD zette er alleen bestanden naast."""
    for version, pins in PINNED.items():
        for name, pinned in pins.items():
            path = path_of(name, version)
            assert hashlib.sha256(path.read_bytes()).hexdigest() == pinned, f"{version}/{name} is veranderd"
            assert b"\r" not in path.read_bytes()


def test_fresh_copies() -> None:
    """Elke aanroep geeft nieuwe objecten: wie een profiel wijzigt, wijzigt geen ander."""
    levi, lucas = load_profile("levi"), load_profile("lucas")
    levi.submission["payload"]["answers"]["child_name"]["value"] = "Iemand anders"
    levi.earlier_submissions[0]["payload"]["answers"]["child_age"]["value"] = 5
    assert levi.submission["payload"]["answers"]["child_age"]["value"] == 4  # de twee versies delen ook niets
    levi.expected["open_fields"].append("child_name")
    levi.provenance["child_name"] = "fictitious"  # type: ignore[index]
    levi.not_carried_over[0]["reason"] = "x"
    lucas.counterexamples[0]["payload"]["answers"]["child_name"]["value"] = "x"
    again = load_profile("levi")
    assert again.submission["payload"]["answers"]["child_name"]["value"] == "Levi"
    assert again.earlier_submissions[0]["payload"]["answers"]["child_age"]["value"] == 4
    assert again.expected["open_fields"] == [] and again.provenance["child_name"] == "taken_over"
    assert again.not_carried_over[0]["reason"] != "x"
    assert load_profile("lucas").counterexamples[0]["payload"]["answers"]["child_name"]["value"] == "Lucas"


# ----------------------------------------------------------------------------
# De lader is voor 1.2 net zo streng als voor 1.1
# ----------------------------------------------------------------------------


class RawText(str):
    """Deze tekst wordt letterlijk het bestand (in plaats van de gewijzigde JSON)."""


def _set(path: str, value: object):
    """Zet een onderdeel van het bestand op ``value`` ('/' tussen de stappen; een getal is een plek in een lijst)."""

    def change(data: dict) -> None:
        holder: object = data
        *steps, last = path.split("/")
        for step in steps:
            holder = holder[int(step)] if isinstance(holder, list) else holder[step]  # type: ignore[index]
        holder[last] = value  # type: ignore[index]

    return change


def _pop(path: str):
    def change(data: dict) -> None:
        holder: object = data
        *steps, last = path.split("/")
        for step in steps:
            holder = holder[int(step)] if isinstance(holder, list) else holder[step]  # type: ignore[index]
        del holder[last]  # type: ignore[attr-defined]

    return change


BROKEN_FILES = {
    "geen JSON": ("emma", lambda d: RawText("{geen json"), "Testprofiel emma is niet te lezen"),
    "geen object": ("emma", lambda d: RawText("[]"), "het bestand moet één JSON-object zijn"),
    "een bestand van 1.1": (
        "emma", lambda d: RawText(path_of("emma", "1.1").read_text(encoding="utf-8")),
        "het bestand mist contract_version, provenance, not_carried_over",
    ),
    "zonder herkomst": ("emma", _pop("provenance"), "het bestand mist provenance"),
    "zonder wat wegvalt": ("emma", _pop("not_carried_over"), "het bestand mist not_carried_over"),
    "onbekend onderdeel": ("emma", _set("extra", 1), "onbekende onderdelen: extra"),
    "ander gezin": ("emma", _set("name", "sophie"), "'name' is 'sophie', maar het bestand heet emma.json"),
    "andere vragenlijst": (
        "emma", _set("contract_version", "1.1"), "'contract_version' is '1.1', maar dit bestand hoort bij '1.2'",
    ),
    "vragenlijst als getal": ("emma", _set("contract_version", 1.2), "'contract_version' is 1.2, maar"),
    "origineel van 1.1": (
        "emma", _set("original/contract_version", "1.1"), "'original' hoort bij vragenlijst '1.1', niet bij '1.2'",
    ),
    "hash in het bestand": (
        "emma", _set("confirmed_additions/summary_content_hash", "0" * 64), "'summary_content_hash' staat in geen",
    ),
    "aanvulling die niets toevoegt": (
        "emma",
        lambda d: d["confirmed_additions"]["answers"].update(child_name=d["original"]["answers"]["child_name"]),
        "de aanvulling 'child_name' is gelijk aan het origineel",
    ),
    "herkomst van één variant": ("emma", _pop("provenance/original"), "'provenance' mist original"),
    "antwoord zonder herkomst": (
        "emma", _pop("provenance/original/child_name"), "'original': geen herkomst bij child_name",
    ),
    "herkomst zonder antwoord": (
        "emma", _set("provenance/confirmed_additions/shoe_size", "fictitious"),
        "'confirmed_additions': herkomst zonder antwoord bij shoe_size",
    ),
    "verzonnen in het origineel": (
        "emma", _set("provenance/original/child_name", "fictitious"),
        "'original': de herkomst moet taken_over of converted zijn bij child_name",
    ),
    "onbekende herkomst": (
        "emma", _set("provenance/confirmed_additions/clothing", "guessed"),
        "'confirmed_additions': de herkomst moet taken_over of converted of fictitious zijn bij clothing",
    ),
    "herkomst als lijst": (
        "emma", _set("provenance/original/child_name", ["taken_over"]), "de herkomst moet taken_over of converted zijn",
    ),
    "herkomst is geen object": ("emma", _set("provenance/original", []), "'provenance' moet een JSON-object zijn"),
    "weggelaten zonder reden": (
        "emma", _set("not_carried_over", [{"key": "favourite_color", "reason": " "}]),
        "bij 'not_carried_over' heeft elk antwoord een sleutel en een reden nodig",
    ),
    "weggelaten, reden ontbreekt": (
        "emma", _set("not_carried_over", [{"key": "favourite_color"}]), "'not_carried_over' (een item) mist reason",
    ),
    "twee keer weggelaten": (
        "emma", _set("not_carried_over", [{"key": "a", "reason": "b"}, {"key": "a", "reason": "c"}]),
        "een antwoord staat twee keer in 'not_carried_over'",
    ),
    "verwachting van één variant": (
        "emma", _pop("expected/original"), "'expected' moet precies confirmed, original hebben",
    ),
    "verwachting in de vorm van 1.1": (
        "emma", _set("expected/original", {"outcome": "pass", "reason": "", "rules": [], "questions": [], "notes": ""}),
        "'expected.original'",
    ),
    "onbekende uitkomst": (
        "emma", _set("expected/original/outcome", "ok"), "'outcome' moet pass, needs_input, blocked",
    ),
    "onbekende route": (
        "emma", _set("expected/confirmed/route", "wachten"),
        "'route' moet null zijn of news, waiting, around_birth, newborn, baby_joins_in",
    ),
    "klaar zonder route": ("emma", _set("expected/confirmed/route", None), "bij 'pass' hoort een route"),
    "klaar met een open vraag": (
        "emma", _set("expected/confirmed/open_fields", ["child_name"]), "er staat geen vraag meer open",
    ),
    "open vragen als tekst": (
        "emma", _set("expected/original/open_fields", "child_name"), "'open_fields' is een lijst met tekst",
    ),
    "eerdere inzending zonder herkomst": ("levi", _pop("earlier_submissions/0/provenance"), "mist provenance"),
    "eerdere inzending, herkomst klopt niet": (
        "levi", _set("earlier_submissions/0/provenance", {}), "een eerdere inzending: geen herkomst bij interests",
    ),
    "eerdere inzending, verzonnen": (
        "levi", _set("earlier_submissions/0/provenance/interests", "fictitious"),
        "een eerdere inzending: de herkomst moet taken_over of converted zijn bij interests",
    ),
    "tegenvoorbeeld met een nummer van 1.1": (
        "lucas", _set("counterexamples/0/external_id", "tegenvoorbeeld-oudere-lucas"),
        "een tegenvoorbeeld heeft een eigen external_id nodig, die eindigt op -1.2",
    ),
    "tegenvoorbeeld met het nummer van een profiel": (
        "lucas", _set("counterexamples/0/external_id", "profiel-lucas-confirmed-1.2"),
        "een tegenvoorbeeld heeft een eigen external_id nodig",
    ),
    "tegenvoorbeeld van 1.1": (
        "lucas", _set("counterexamples/0/payload/contract_version", "1.1"),
        "een tegenvoorbeeld hoort bij vragenlijst '1.1', niet bij '1.2'",
    ),
    "tegenvoorbeeld, antwoord zonder herkomst": (
        "lucas", _pop("counterexamples/0/provenance/child_name"), "een tegenvoorbeeld: geen herkomst bij child_name",
    ),
    "tegenvoorbeeld, verzonnen antwoord": (
        "lucas", _set("counterexamples/0/provenance/child_age", "fictitious"),
        "een tegenvoorbeeld: de herkomst moet taken_over of converted zijn bij child_age",
    ),
    "tegenvoorbeeld zonder antwoorden": (
        "lucas", _pop("counterexamples/0/payload/answers"), "een tegenvoorbeeld mist answers",
    ),
    "tegenvoorbeeld met een lege reden": (
        "lucas", _set("counterexamples/0/not_carried_over", [{"key": "child_age_note", "reason": ""}]),
        "een tegenvoorbeeld: bij 'not_carried_over' heeft elk antwoord een sleutel en een reden nodig",
    ),
}


@pytest.mark.parametrize("case", list(BROKEN_FILES))
def test_broken_1_2_file_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    name, change, fragment = BROKEN_FILES[case]
    directory = tmp_path / "profielen"
    shutil.copytree(DATA, directory)
    monkeypatch.setattr(profiles, "_DATA_DIR", directory)
    assert load_profile(name).name == name  # de kopie zelf is goed
    data = raw(name)
    result = change(data)
    text = str(result) if isinstance(result, RawText) else json.dumps(data, ensure_ascii=False)
    (directory / "1.2" / f"{name}.json").write_text(text, encoding="utf-8")
    for variant in VARIANTS:
        with pytest.raises(ValueError) as caught:
            load_profile(name, variant)
        assert fragment in str(caught.value), str(caught.value)
        assert str(caught.value).startswith(f"Testprofiel {name}")
    # De andere bestanden, ook dat van hetzelfde gezin in 1.1, hebben er geen last van.
    assert load_profile(name, contract_version="1.1").contract_version == "1.1"
    assert load_profile("noah").name == "noah"


def test_missing_file_is_a_clear_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(profiles, "_DATA_DIR", tmp_path)
    for version in CONTRACT_VERSIONS:
        with pytest.raises(ValueError, match="Testprofiel mila is niet te lezen"):
            load_profile("mila", contract_version=version)
