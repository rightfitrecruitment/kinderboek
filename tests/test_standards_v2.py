"""Tests voor de standaarden van ronde 5a en de strengere vormcontrole (pakket V2-STD; ontwerp §17.2-§17.4 en §4.12).

De vragenlijst ligt hier naast de tekst van Standaard V2 deel 5 en naast de tabel van ontwerp §17.3, het stijlprofiel
naast het stijlblok van deel 2, en ``pricing@0.2`` naast versie 0.1. Daarna ``check_intake_shape``: elke soort fout met
vragenlijst 1.2, en de bevindingen ST-M1, ST-M2, ST-M4, ST-M5 en ST-M6 met beide vragenlijsten. De andere tests over
vragenlijst 1.1 staan in ``tests/test_standards.py``, die over de zes testgezinnen in ``tests/test_profiles_v2.py``.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import time
from dataclasses import replace
from pathlib import Path

import pytest

from kinderboek import profiles
from kinderboek.core.canonical import sha256_json
from kinderboek.core.errors import ValidationError
from kinderboek.engine.standards import (
    Standard,
    check_intake_shape,
    choice_label,
    default_pins,
    image_words,
    load,
    load_set,
)
from kinderboek.services.pricing import PriceTable, actual_micros, estimate_image_micros
from kinderboek.services.types import ImageRequest, Usage

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "kinderboek" / "engine" / "standards" / "data"
STANDARD = (ROOT / "docs" / "STANDAARD-V2.md").read_text(encoding="utf-8")
DESIGN = (ROOT / "docs" / "ONTWERP-PRODUCTIE-ENGINE.md").read_text(encoding="utf-8")

#: De bestanden van V2-STD: (``Standard.sha256``, sha256 van de bytes). Een gepubliceerde standaard verandert nooit
#: (ontwerp §7.1): wie iets wil veranderen, maakt een nieuwe versie.
PINNED_V2 = {
    "intake_contract@1.2": (
        "258c57a2baf67b10c0ab13e8966c79ee2958658eb1ab5705d2420d5f1590dca7",
        "3fe72b2c81303917dbb4519c21d7df9a9ae6a7b72697c81afaa3f5249caa506f",
    ),
    "pricing@0.2": (
        "c64a124ae5bc97fbd29760b6b010dff430d926ab11d7218b0cbdeaf0a479ca0a",
        "2fd44ebda5ae17a157692c3939aa008c968720cf6a3efdea4e004510861888a5",
    ),
    "style_profile@0.1": (
        "2d517765741fe4c899c3b3465e87264eaf0b60e9a924e9f545638470cde47896",
        "ca4bdb9bee4f75edb46e45a3a3c732a80c84d06fd08124247b793d19cfba7ab5",
    ),
}
#: De bestanden van ronde 4: V2-STD zet er nieuwe versies naast en verandert er geen byte aan.
PINNED_OLD = {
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

APPEARANCE = tuple(f"appearance.{part}" for part in ("hair_color", "hair_style", "skin_tone", "eye_color", "glasses"))
CARD_ONLY = (
    "person.relation", "person.hair_color", "person.hair_style", "person.skin_tone", "person.glasses",
    "person.facial_hair", "pet.species", "pet.coat", "pet.size",
)
#: De plaatjes per lijst, zoals de lead ze voorstelt (aanwijzing 5 van V2-STD).
PICTURES = {
    "hair_color_child": "blond dark_blond red red_brown light_brown brown dark_brown black",
    "hair_color_adult": "blond dark_blond red red_brown light_brown brown dark_brown black grey white",
    "hair_style": "very_short short_straight short_curls shoulder_straight shoulder_wavy long_straight long_curls "
                  "ponytail two_tails braids bun afro headscarf bald",
    "skin_tone": "very_light light light_medium medium brown dark_brown",
    "eye_color": "blue green grey hazel brown dark_brown",
    "glasses": "none round rectangular",
    "facial_hair": "none stubble moustache beard",
    "pet_species": "dog cat rabbit guinea_pig bird other",
    "pet_coat": "white cream brown ginger grey black spotted striped",
    "pet_size": "small medium large",
    "toy_kind": "bear rabbit dinosaur dog cat elephant doll comfort_cloth other",
    "toy_color": "white cream brown grey yellow orange red pink purple blue green multicolour",
}
#: Bij welke vraag welke lijst met plaatjes hoort.
PICTURE_FIELDS = {
    "appearance.hair_color": "hair_color_child",
    "appearance.hair_style": "hair_style",
    "appearance.skin_tone": "skin_tone",
    "appearance.eye_color": "eye_color",
    "appearance.glasses": "glasses",
    "person.hair_color": "hair_color_adult",
    "person.hair_style": "hair_style",
    "person.skin_tone": "skin_tone",
    "person.glasses": "glasses",
    "person.facial_hair": "facial_hair",
    "pet.species": "pet_species",
    "pet.coat": "pet_coat",
    "pet.size": "pet_size",
    "favourite_toy.kind": "toy_kind",
    "favourite_toy.color": "toy_color",
}
#: De keuzes zonder plaatjes, zoals de tabel van ontwerp §17.3 ze noemt.
DESIGN_CHOICES = {
    "child_age": [2, 3, 4, 5, "other"],
    "child_address_form": ["he", "she", "die", "by_name", "other"],
    "baby_phase": ["expected", "born"],
    "baby_due_month": list(range(1, 13)),
    "child_informed": ["yes", "no_book_may_tell", "no_parents_tell_first"],
    "book_moment": ["waiting", "around_birth"],
    "baby_age_months": [*range(13), "older_than_year"],
    "sibling_kind": ["brother", "sister", "surprise", "multiple_or_other"],
    "person.relation": [
        "mother", "father", "grandmother", "grandfather", "brother", "sister", "aunt", "uncle", "other",
    ],
    "child_feelings": [
        "happy", "curious", "insecure_or_afraid", "angry_or_frustrated", "sad", "changeable", "no_clear_reaction",
    ],
    "what_helps": [
        "on_lap", "alone_for_a_while", "a_joke", "do_something_together", "the_cuddly_toy", "a_song",
    ],
    "parent_goal": [
        "talk_together", "understand_changes", "know_what_baby_can_do", "feel_loved", "get_used_to_daily_life",
        "discover_news", "enjoyment", "other",
    ],
}


def contract(version: str = "1.2") -> Standard:
    return load("intake_contract", version)


def part(text: str, start: str, end: str) -> str:
    begin = text.index(start)
    return text[begin : text.index(end, begin + len(start))]


def quoted(text: str) -> list[str]:
    """Wat er in een tekst tussen ‘ en ’ staat."""
    return re.findall(r"‘([^’]+)’", text)


def coded(text: str) -> list[str]:
    """Wat er in een tekst tussen `accenten` staat."""
    return re.findall(r"`([^`]+)`", text)


def questions_of_the_standard() -> dict[int, dict]:
    """De negentien vragen van Standaard V2 deel 5, precies zoals ze er staan."""
    found: dict[int, dict] = {}
    screen, title = 0, ""
    for line in part(STANDARD, "### De vragen\n", "### Regels bij de vragenlijst").splitlines():
        if match := re.fullmatch(r"\*\*Scherm (\d) · (.+)\*\*", line):
            screen, title = int(match[1]), match[2]
        elif match := re.fullmatch(r"- \*\*(\d+)\.\*\* (.+)", line):
            found[int(match[1])] = {
                "screen": screen,
                "title": title,
                "question": " ".join(re.sub(r"\*\(.+?\)\*", " ", match[2]).split()),
                "requirement": re.findall(r"\*\((.+?)\)\*", match[2]),
                "follow_ups": [],
            }
        elif match := re.fullmatch(r"\t- (.+)", line):
            found[max(found)]["follow_ups"].append(match[1])
        else:
            assert line in ("", "### De vragen"), f"onverwachte regel in deel 5: {line!r}"
    return found


def design_rows() -> dict[int, tuple[int, str, str]]:
    """De tabel van ontwerp §17.3: per vraag het scherm, de cel met sleutels en de cel met soorten."""
    rows = {}
    for line in part(DESIGN, "### 17.3 Vragenlijst 1.2", "**De zes testgezinnen in 1.2.**").splitlines():
        if match := re.fullmatch(r"\| (\d+) \| (\d) \| (.+) \| (.+) \|", line):
            rows[int(match[1])] = (int(match[2]), match[3], match[4])
    return rows


def full_names(tokens: list[str]) -> list[str]:
    """``appearance.hair_color``, ``.hair_style`` wordt ``appearance.hair_color``, ``appearance.hair_style``."""
    names: list[str] = []
    prefix = ""
    for token in tokens:
        if token.startswith("."):
            names.append(prefix + token)
        else:
            names.append(token)
            if re.fullmatch(r"[a-z_]+\.[a-z_]+", token):
                prefix = token.partition(".")[0]
    return names


def cases_of(ask_when: dict) -> list[dict]:
    """De gevallen waarin een vraag gesteld wordt: één, of met ``any_of`` meer."""
    return ask_when["any_of"] if "any_of" in ask_when else [ask_when]


# ----------------------------------------------------------------------------
# De vragenlijst naast Standaard V2 en het ontwerp
# ----------------------------------------------------------------------------


def test_contract_questions_match_the_standard() -> None:
    """Elke vraag 1-19 van deel 5 staat letterlijk in het contract: de tekst, het scherm, en verplicht of niet."""
    data = contract().data
    standard = questions_of_the_standard()
    groups = data["question_groups"]
    assert list(standard) == [group["group"] for group in groups] == list(range(1, 20))
    titles = {literal["screen"]: literal["title"] for literal in standard.values()}
    assert titles == {
        1: "Jullie kind", 2: "De baby", 3: "Wie komen erin?", 4: "Zo is [naam]", 5: "[naam] en de baby", 6: "Tot slot",
    }
    assert data["screens"] == [{"screen": screen, "title": title} for screen, title in titles.items()]
    for group in groups:
        literal = standard[group["group"]]
        assert group["screen"] == literal["screen"], group["group"]
        assert group["question"] == literal["question"], group["group"]
        assert group["requirement"] == literal["requirement"], group["group"]
        assert group["required"] is any("verplicht" in item for item in literal["requirement"]), group["group"]
        assert [item["question"] for item in group.get("follow_ups", [])] == literal["follow_ups"], group["group"]
    assert [group["group"] for group in groups if group["required"]] == [1, 2, 3, 5, 6, 7, 9, 10, 19]
    # Verplicht of niet per veld volgt de vraag. Alleen vraag 6 heeft beide: broertje of zusje moet, de naam mag leeg.
    fields = data["fields"]
    for group in groups:
        needed = {key for key in group["fields"] if fields[key]["required"]}
        if group["group"] == 6:
            assert needed == {"sibling_kind"} and group["requirement"] == ["verplicht", "mag leeg"]
        elif group["group"] == 7:
            assert needed == {"family_members"}  # ‘hooguit 1 huisdier’: een gezin zonder huisdier mag ook
        else:
            assert needed == (set(group["fields"]) if group["required"] else set()), group["group"]
    # De vervolgvragen van vraag 5 horen bij 'nee' (de baby komt nog) en bij 'ja' (de baby is er al).
    follow_ups = groups[4]["follow_ups"]
    assert [item["ask_when"] for item in follow_ups] == [{"baby_phase": ["expected"]}, {"baby_phase": ["born"]}]
    assert [item["question"].split(":")[0] for item in follow_ups] == ["Nee", "Ja"]
    labels = [choice_label(contract(), "baby_phase", phase) for phase in ("expected", "born")]
    assert [label.split(",")[0] for label in labels] == ["nee", "ja"]


def test_buttons_and_fixed_answers_of_the_standard() -> None:
    """De knoppen en vaste antwoorden uit de tekst van deel 5 staan er letterlijk in, in dezelfde volgorde."""
    data = contract().data
    fields = data["fields"]
    texts = {number: literal["question"] for number, literal in questions_of_the_standard().items()}

    def labels(key: str) -> list[str]:
        return [choice_label(contract(), key, choice) for choice in fields[key]["choices"]]

    def buttons(number: int, word: str) -> list[str]:
        return re.search(rf"{word}: ([^.]+)\.", texts[number])[1].split(", ")

    assert fields["special_moment"]["help_buttons"] == buttons(9, "Hulpknoppen")
    assert labels("child_feelings") == buttons(14, "Knoppen")
    assert labels("what_helps") == buttons(15, "Knoppen")
    forms = labels("child_address_form")
    assert f"Schrijven we {', '.join(forms[:-1])} of {forms[-1]}?" in texts[2]
    assert texts[2].startswith("Hoe oud is [naam]: 2, 3, 4 of 5?")
    assert texts[6].startswith("Broertje, zusje of nog een verrassing?")
    assert labels("sibling_kind")[:3] == ["broertje", "zusje", "nog een verrassing"]
    follow_up = questions_of_the_standard()[5]["follow_ups"][0]
    assert quoted(follow_up) == labels("child_informed")
    assert "Gaat het boek over het wachten, of over de dagen rond de geboorte?" in follow_up
    assert labels("book_moment") == ["het wachten", "de dagen rond de geboorte"]
    assert quoted(texts[16]) == ["Gewoon plezier"]
    assert choice_label(contract(), "parent_goal", "enjoyment") == "gewoon plezier"
    # Antwoorden zonder waarde: ‘Kies maar voor ons’, ‘Niks gemerkt’ en ‘weten we nog niet’.
    assert quoted(texts[3]) == ["Kies maar voor ons"] == [data["answer_states"]["design_freely"]["label"]]
    for key in APPEARANCE:
        assert fields[key]["state_labels"]["design_freely"] == "Kies maar voor ons"
    assert quoted(texts[15]) == ["Niks gemerkt"]
    assert data["answer_states"]["nothing_noticed"]["label"] == "niks gemerkt"
    assert fields["finds_difficult"]["state_labels"] == {"nothing_noticed": "niks gemerkt"}
    assert quoted(questions_of_the_standard()[8]["requirement"][0]) == ["weten we nog niet"]
    for key in ("birth_care_persons", "baby_due_month"):
        assert fields[key]["state_labels"] == {"unknown": "weten we nog niet"} and fields[key]["unknown_counts"] is True
    # Vraag 10: één tot drie dingen. Vraag 7: hooguit drie mensen en één huisdier.
    assert questions_of_the_standard()[10]["requirement"] == ["1 tot 3 dingen, verplicht"]
    assert fields["interests"]["max_items"] == 3
    assert texts[7].startswith("Kies hooguit 3 mensen en 1 huisdier.") and fields["family_members"]["max_items"] == 3
    # Het minimum voor een verhaal: vraag 9 en 10, en minstens één van 11, 12 of 14.
    assert "**Minimum voor een verhaal:** antwoord 9, antwoord 10 en minstens één van 11, 12 of 14." in STANDARD
    assert data["minimum_for_story"] == {
        "all_of": ["special_moment", "interests"], "any_of": ["laughs_about", "catchphrase", "feelings_observation"],
    }
    assert [fields[key]["group"] for key in data["minimum_for_story"]["all_of"]] == [9, 10]
    assert [fields[key]["group"] for key in data["minimum_for_story"]["any_of"]] == [11, 12, 14]


def test_contract_choices_match_the_design() -> None:
    """De tabel van ontwerp §17.3 en het contract noemen dezelfde sleutels, soorten, keuzes en verplichte vragen."""
    data = contract().data
    fields, shapes = data["fields"], data["shapes"]
    rows = design_rows()
    assert list(rows) == list(range(1, 20))
    for group in data["question_groups"]:
        screen, keys_cell, kind_cell = rows[group["group"]]
        assert group["screen"] == screen
        keys = {*group["fields"], *group.get("payload_fields", [])}
        names = full_names(coded(f"{keys_cell} {kind_cell}"))
        # Elke sleutel van het contract staat in de tabel, en de tabel noemt niets wat het contract niet kent.
        assert keys <= set(names), group["group"]
        known = keys | set(shapes) | set(data["answer_states"])
        for key in group["fields"]:
            known |= {str(choice) for choice in fields[key].get("choices", ())}
        assert set(names) - known <= {"book_moment = around_birth", "kind = other"}, group["group"]
        kinds = {kind for kind in ("text", "long", "choice", "multi_choice", "list", "object")
                 if re.search(rf"\b{kind}\b", kind_cell)}
        assert kinds == {fields[key]["type"] for key in group["fields"]}, group["group"]
        # ‘V’ = verplicht: altijd gesteld en altijd verplicht. Bij vraag 3 geldt dat voor elk van de vijf.
        needed = set(group["fields"]) if "elk V" in keys_cell else set(re.findall(r"`([^`]+)` V\b", keys_cell))
        always = {key for key in group["fields"] if fields[key]["required"] and "ask_when" not in fields[key]}
        assert needed == always, group["group"]
    # Verplicht als de vraag gesteld wordt: de standaard noemt vraag 5 verplicht met haar vervolgvragen erbij.
    assert {key for key, field in fields.items() if field["required"] and "ask_when" in field} == {
        "child_address_form_other", "baby_due_month", "child_informed", "book_moment", "baby_age_months",
    }

    # De keuzes: letterlijk die van het ontwerp, en de plaatjes van het voorstel van de lead.
    with_choices = {key: field["choices"] for key, field in fields.items() if "choices" in field}
    assert set(with_choices) == set(DESIGN_CHOICES) | set(PICTURE_FIELDS)
    described = part(DESIGN, "### 17.3 Vragenlijst 1.2", "**De zes testgezinnen in 1.2.**")
    for key, choices in DESIGN_CHOICES.items():
        assert [(type(choice), choice) for choice in with_choices[key]] == [(type(c), c) for c in choices], key
        if key in ("child_address_form", "child_feelings"):
            # Het ontwerp noemt deze sleutels niet. Het zijn die van 1.1, met de woorden van de standaard als label
            # (test_buttons_and_fixed_answers_of_the_standard).
            old_choices = contract("1.1").data["fields"][key]["choices"]
            assert choices == [choice for choice in old_choices if choice in choices]
            continue
        for choice in choices:
            assert f"`{choice}`" in described or isinstance(choice, int), (key, choice)
    for text in ("(2, 3, 4, 5, `other`)", "`baby_due_month` (1–12)", "`baby_age_months` (0–12, `older_than_year`)"):
        assert text in rows[2][1] + rows[5][1]

    # De twee kaarten: precies de onderdelen die het ontwerp noemt.
    text = part(DESIGN, "- `person_card`: ", "- De velden van een kaart")
    person, pet = text.split("`pet_card`:")
    for shape_name, card in (("person_card", person), ("pet_card", pet)):
        properties = shapes[shape_name]["properties"]
        expected = {*properties, *properties["appearance"]["fields"]}
        for spec in properties.values():
            expected |= set(spec.get("choices", ()))
        assert set(coded(card)) - {"person_card"} == expected, shape_name
    assert re.findall(r"`([^`]+)` V\b", person) == ["relation", "called_by_child"]
    required_parts = {name for name, spec in shapes["person_card"]["properties"].items() if spec.get("required")}
    assert required_parts == {"kind", "relation", "called_by_child"}
    assert {name for name, spec in shapes["pet_card"]["properties"].items() if spec.get("required")} == {
        "kind", "species",
    }

    # De lijsten onder de tabel: hulpknoppen, wat vervalt en het minimum voor een verhaal.
    help_line = part(DESIGN, "- Hulpknoppen van vraag 9", "- `not_in_contract`")
    assert coded(help_line) == [*fields["special_moment"]["help_buttons"], "help_buttons"]
    dropped = coded(part(DESIGN, "- `not_in_contract` noemt met reden", "- `minimum_for_story`"))
    assert set(dropped) - {"not_in_contract"} <= {entry["key"] for entry in data["not_in_contract"]}
    minimum = coded(part(DESIGN, "- `minimum_for_story` staat", "- Hoe de baby eruitziet"))
    assert minimum[1:] == [*data["minimum_for_story"]["all_of"], *data["minimum_for_story"]["any_of"]]


def test_contract_is_consistent() -> None:
    data = contract().data
    old = contract("1.1").data
    fields, shapes, states = data["fields"], data["shapes"], data["answer_states"]
    assert data["contract_version"] == contract().version == "1.2"
    # Dezelfde onderdelen als 1.1, plus vier nieuwe.
    assert set(data) == set(old) | {"picture_lists", "minimum_for_story", "replaces", "summary_notices"}
    assert data["limits"] == old["limits"] and data["markers"] == old["markers"]
    assert data["fact_classes"] == old["fact_classes"] and data["language"] == old["language"] == "nl"

    # Toestanden: die van 1.1 zonder 'geen voorkeur' en 'weet nog niet', plus 'niks gemerkt'.
    assert set(states) == (set(old["answer_states"]) - {"no_preference", "not_decided"}) | {"nothing_noticed"}
    assert [name for name, spec in states.items() if spec["has_value"]] == ["answered"]
    assert {name for name, spec in states.items() if spec["counts_as_answer"]} == {
        "answered", "design_freely", "nothing_noticed",
    }
    assert all(spec["label"].strip() and spec["meaning"].strip() for spec in states.values())

    # Elk veld staat in precies één vraag, en weet zelf bij welke.
    listed = [(key, group["group"]) for group in data["question_groups"]
              for key in (*group["fields"], *group.get("card_fields", ()))]
    assert [key for key, _ in listed] == list(fields)
    for key, number in listed:
        assert fields[key]["group"] == number, key
    assert data["question_groups"][6]["card_fields"] == list(CARD_ONLY)
    assert {key for key, field in fields.items() if field.get("card_only")} == set(CARD_ONLY)
    assert {name for name, spec in data["payload_fields"].items() if spec.get("group") == 19} == set(
        data["question_groups"][18]["payload_fields"]
    ) == {"summary_confirmed", "summary_confirmed_at", "summary_content_hash"}
    assert set(data["payload_fields"]) == set(old["payload_fields"])

    for key, field in fields.items():
        assert field["type"] in ("text", "long", "choice", "multi_choice", "list", "object"), key
        assert field["label"].strip() and len(field["label"]) <= 80, key
        assert set(field["states"]) <= set(states) and "answered" in field["states"], key
        assert field["fact_class"] in data["fact_classes"] or key == "wish_interpretations", key
        assert field["code"] in ("R", "O", "C,R", "C,O"), key
        assert ("R" in field["code"].split(",")) is field["required"], key
        assert ("C" in field["code"].split(",")) is ("ask_when" in field), key
        assert (field["type"] in ("list", "object")) is ("shape" in field), key
        assert field.get("shape") is None or field["shape"] in shapes, key
        assert (field["type"] in ("choice", "multi_choice")) is ("choices" in field), key
        # Elke keuze heeft een label, en geen label hoort bij een keuze die er niet is.
        choices = [str(choice) for choice in field.get("choices", ())]
        assert list(field.get("choice_labels", {})) == choices and len(set(choices)) == len(choices), key
        assert len(set(field.get("choice_labels", {}).values())) == len(choices), key
        assert set(field.get("state_labels", {})) <= set(field["states"]), key
        if field.get("unknown_counts"):
            assert "unknown" in field["states"], key
        if "other_text_field" in field:
            assert "other" in choices and fields[field["other_text_field"]]["ask_when"] == {key: ["other"]}, key
    # 'Kies maar voor ons' alleen bij het uiterlijk van het kind, 'niks gemerkt' alleen bij wat het lastig vindt.
    assert {key for key, field in fields.items() if "design_freely" in field["states"]} == set(APPEARANCE)
    assert {key for key, field in fields.items() if "nothing_noticed" in field["states"]} == {"finds_difficult"}

    # Een voorwaarde noemt een eerdere vraag en keuzes die daar bestaan: een formulier kan de volgorde aanhouden.
    order = list(fields)
    for key, field in fields.items():
        for case in cases_of(field["ask_when"]) if "ask_when" in field else ():
            assert case, key
            for asked, values in case.items():
                assert order.index(asked) < order.index(key), key
                assert values and set(values) <= set(fields[asked]["choices"]), key
                assert all(isinstance(value, str) for value in values), key
    assert {key for key, field in fields.items() if "any_of" in field.get("ask_when", {})} == {
        "feelings_observation", "child_feelings",
    }
    # Samen dekken de voorwaarden elke situatie: het kind weet het (of de baby is er), of het weet het nog niet.
    asked_when = {v for case in cases_of(fields["child_feelings"]["ask_when"]) for v in case.get("child_informed", ())}
    assert asked_when | set(fields["parent_expected_reaction"]["ask_when"]["child_informed"]) == set(
        fields["child_informed"]["choices"]
    )

    # Kaarten en verwijzingen.
    assert data["references"]["card_sources"] == ["family_members", "pet"]
    assert data["references"]["card_id_pattern"] == old["references"]["card_id_pattern"]
    assert not set(data["references"]["special_subjects"]) & set(fields)
    assert shapes["person_card"]["properties"]["kind"]["choices"] == ["person"]
    assert shapes["pet_card"]["properties"]["kind"]["choices"] == ["pet"]
    assert "design_freely" not in {state for key in CARD_ONLY for state in fields[key]["states"]}
    for name, shape in shapes.items():
        for part_name, spec in shape["properties"].items():
            where = (name, part_name)
            assert spec["type"] in ("text", "long", "bool", "choice", "card_id", "ref", "refs", "answers"), where
            if spec["type"] == "refs":
                assert 1 <= spec["max_items"] <= 4, where  # ook de vorm zelf begrenst het aantal (ST-M1)
            if spec["type"] == "choice" and "choice_labels" in spec:
                assert list(spec["choice_labels"]) == spec["choices"], where
            for target in spec.get("fields", {}).values():
                assert fields[target]["card_only"] is True, where
    for shape_name, field_key, part_name in (
        ("person_card", "person.relation", "relation"), ("pet_card", "pet.species", "species"),
    ):
        spec = shapes[shape_name]["properties"][part_name]
        assert (spec["choices"], spec["choice_labels"]) == (
            fields[field_key]["choices"], fields[field_key]["choice_labels"],
        )
    nested = {target for shape in shapes.values() for spec in shape["properties"].values()
              for target in spec.get("fields", {}).values()}
    assert nested | {"person.relation", "pet.species"} == set(CARD_ONLY)

    # Het overzicht zegt de ouder dat wij de baby ontwerpen: één Nederlandse zin (aanwijzing 7).
    (notice,) = data["summary_notices"]
    assert "wij ontwerpen de baby zelf" in notice and "\n" not in notice and notice.endswith(".")
    assert all(isinstance(note, str) and note.strip() for note in data["notes"])


def test_dropped_questions_have_a_reason() -> None:
    """Wat er met elke vraag uit 1.1 gebeurt, staat erbij; en een oude sleutel betekent nooit stilletjes iets anders."""
    data, old = contract().data, contract("1.1").data
    fields, replaces = data["fields"], data["replaces"]
    dropped = {entry["key"]: entry["reason"] for entry in data["not_in_contract"]}
    assert len(dropped) == len(data["not_in_contract"])
    assert all(reason.strip().endswith((".", "?")) for reason in dropped.values())
    assert not set(dropped) & set(fields)
    # Elke sleutel uit 1.1 die er niet meer is, staat met reden bij de vervallen vragen én bij replaces.
    gone = set(old["fields"]) - set(fields)
    assert gone <= set(dropped)
    assert {key for key, item in replaces.items() if item["new"] != key} == gone
    for key in gone:
        assert replaces[key]["reason"] == dropped[key], key
    # Wat 1.1 al niet kende, blijft er met een reden buiten. Alleen de naam van de baby vraagt 1.2 nu wel (vraag 6).
    outside = {entry["key"] for entry in old["not_in_contract"]}
    assert outside & set(fields) == {"baby_name"} and set(dropped) - gone == outside - {"baby_name"}
    for key, item in replaces.items():
        assert set(item) == {"new", "reason"} and item["reason"].strip(), key
        assert key in old["fields"], key
        assert item["new"] is None or item["new"] in fields, key

    # Wat de standaard zelf laat vervallen (deel 5, regels bij de vragenlijst).
    rule = part(STANDARD, "- **Vervalt:** ", "\n- De lijst is ongeveer")
    for words, key, new in (
        ("lievelingskleur", "favourite_color", None),
        ("lievelingseten", "favourite_food", None),
        ("kennis over baby’s", "baby_knowledge", None),
        ("een tweede doel", "parent_goals", "parent_goal"),
        ("terugkijken op de eerste ontmoeting", "first_meeting_place", None),
        ("Wat het kind verwacht, past nu in vraag 14", "child_expectation", "feelings_observation"),
    ):
        assert words in rule and replaces[key]["new"] == new, key
    assert fields["feelings_observation"]["group"] == 14

    # Een sleutel uit 1.1 die niet in replaces staat, betekent nog precies hetzelfde: dezelfde soort, dezelfde keuzes en
    # dezelfde vorm. Alleen woorden (labels, notities), de plek in de lijst en een maximum mogen verschillen.
    def meaning(source: dict, key: str) -> dict:
        field = source["fields"][key]
        shape = source["shapes"].get(field.get("shape"), {}).get("properties", {})
        return {
            "type": field["type"],
            "choices": field.get("choices"),
            "fact_class": field["fact_class"],
            "states": sorted(field["states"]),
            "shape": {name: {k: v for k, v in spec.items() if k not in ("max_items", "choice_labels", "note")}
                      for name, spec in shape.items()},
        }

    same = [key for key in old["fields"] if key in fields and key not in replaces]
    assert len(same) == 13 and {"child_name", "child_age", "interests", "special_moment_with"} <= set(same)
    for key in same:
        assert meaning(data, key) == meaning(old, key), key
    # Staat ze er wel in, onder dezelfde naam, dan is er ook echt iets anders.
    for key, item in replaces.items():
        if item["new"] == key:
            assert meaning(data, key) != meaning(old, key), key
    # De keuzes die 1.1 en 1.2 allebei kennen, houden dezelfde sleutel; wat eraf gaat, noemt de reden.
    assert set(old["fields"]["child_informed"]["choices"]) - set(fields["child_informed"]["choices"]) == {
        "no", "unclear",
    }
    assert set(fields["sibling_kind"]["choices"]) - set(old["fields"]["sibling_kind"]["choices"]) == {"surprise"}
    assert set(fields["child_feelings"]["choices"]) < set(old["fields"]["child_feelings"]["choices"])


# ----------------------------------------------------------------------------
# Plaatjes, labels en Engelse woorden
# ----------------------------------------------------------------------------


def test_picture_lists_have_labels_and_image_words() -> None:
    data = contract().data
    lists = {name: [item["key"] for item in entry["choices"]] for name, entry in data["picture_lists"].items()}
    assert lists == {name: keys.split() for name, keys in PICTURES.items()}
    assert {key: field["picture_list"] for key, field in data["fields"].items() if "picture_list" in field} == (
        PICTURE_FIELDS
    )
    #: Zo eindigt of begint een beschrijving, zodat ze los in een beeldopdracht past.
    nouns = {
        "hair_color_child": "hair", "hair_color_adult": "hair", "skin_tone": "skin", "eye_color": "eyes",
        "glasses": "glasses", "pet_size": "build", "toy_color": "fabric",
    }
    for name, entry in data["picture_lists"].items():
        assert entry["label"].strip()
        assert entry["basis"] == "voorstel van de lead, de eigenaar kiest de definitieve plaatjes", name
        labels = [item["label"] for item in entry["choices"]]
        words = [item["image_words"] for item in entry["choices"]]
        assert len(set(labels)) == len(set(words)) == len(entry["choices"]), name
        for item in entry["choices"]:
            assert set(item) - {"adults_only"} == {"key", "label", "image_words"}, item
            assert item["label"] == item["label"].strip() != "", item
            # Engels, klein geschreven, zonder leesteken aan het eind: een naamwoordgroep die in een zin past.
            assert re.fullmatch(r"[a-z]+(?:[ -][a-z]+)*", item["image_words"]), item
            assert nouns.get(name, "") in item["image_words"], item
    # Alleen een volwassene kan kiezen voor kaal of een hoofddoek.
    adults_only = [item["key"] for item in data["picture_lists"]["hair_style"]["choices"] if item.get("adults_only")]
    assert adults_only == ["headscarf", "bald"]
    # Bij een vraag staan precies de keuzes en labels van haar lijst (bij het kind zonder die twee).
    for key, name in PICTURE_FIELDS.items():
        pictures = [item for item in data["picture_lists"][name]["choices"]
                    if key.startswith("person.") or not item.get("adults_only")]
        assert data["fields"][key]["choices"] == [item["key"] for item in pictures], key
        assert data["fields"][key]["choice_labels"] == {item["key"]: item["label"] for item in pictures}, key
    child, adult = (data["picture_lists"][f"hair_color_{who}"]["choices"] for who in ("child", "adult"))
    assert adult[: len(child)] == child  # dezelfde kleur, dezelfde woorden: bij kind en ouder


def test_image_words_and_choice_label() -> None:
    current, old = contract(), contract("1.1")
    # Elke keuze van elk veld met plaatjes heeft een Nederlands label en vaste Engelse woorden, ook op een kaart.
    for key, name in PICTURE_FIELDS.items():
        pictures = {item["key"]: item for item in current.data["picture_lists"][name]["choices"]}
        for choice in current.data["fields"][key]["choices"]:
            assert choice_label(current, key, choice) == pictures[choice]["label"], (key, choice)
            assert image_words(current, key, choice) == pictures[choice]["image_words"], (key, choice)
    for key, choices in DESIGN_CHOICES.items():
        for choice in choices:
            assert choice_label(current, key, choice).strip(), (key, choice)
    # Voorbeelden die de rest van de engine zo gaat gebruiken.
    assert image_words(current, "appearance.hair_color", "red_brown") == "reddish-brown hair"
    assert image_words(current, "person.hair_style", "bun") == "hair tied up in a bun"
    assert image_words(current, "person.facial_hair", "none") == "no facial hair"
    assert image_words(current, "appearance.glasses", "none") == "no glasses"
    assert image_words(current, "pet.species", "guinea_pig") == "a guinea pig"
    assert choice_label(current, "appearance.hair_color", "red_brown") == "roodbruin"
    assert choice_label(current, "person.relation", "grandmother") == "oma"
    assert choice_label(current, "child_age", 4) == "4 jaar"
    assert choice_label(current, "baby_age_months", "older_than_year") == "ouder dan 1 jaar"
    assert choice_label(current, "baby_due_month", 12) == "december"
    # De oude vragenlijst heeft labels, maar geen plaatjes.
    assert choice_label(old, "child_address_form", "by_name") == "bij naam"
    assert choice_label(old, "child_age", 2) == "2 jaar"


@pytest.mark.parametrize(
    ("version", "key", "value", "label_problem", "words_problem"),
    [
        ("1.2", "shoe_size", "30", "Onbekende vraag 'shoe_size': geen veld van intakecontract 1.2.", None),
        ("1.2", "favourite_color", "blue", "Onbekende vraag 'favourite_color'", None),
        ("1.1", "appearance.glasses", "none", "geen veld van intakecontract 1.1.", None),
        ("1.2", None, "brown", "Onbekende vraag null", None),
        ("1.2", ["pet.coat"], "brown", "Onbekende vraag [\"pet.coat\"]", None),
        ("1.2", "clothing", "trui", "Vraag 'clothing' heeft geen vaste keuzes.", "horen geen plaatjes"),
        ("1.2", "child_age", "4", "'4' is geen keuze van vraag 'child_age' (kies uit 2, 3, 4, 5, other).",
         "Bij vraag 'child_age' van intakecontract 1.2 horen geen plaatjes; er zijn dus geen vaste Engelse woorden."),
        ("1.2", "child_age", 4.0, "4.0 is geen keuze", "geen plaatjes"),
        ("1.2", "child_age", True, "true is geen keuze", "geen plaatjes"),
        ("1.2", "appearance.eye_color", "purple", "'purple' is geen keuze van vraag 'appearance.eye_color'", None),
        ("1.2", "appearance.eye_color", "Brown", "'Brown' is geen keuze", None),
        ("1.2", "appearance.eye_color", None, "null is geen keuze", None),
        ("1.2", "appearance.eye_color", False, "false is geen keuze", None),
        ("1.2", "appearance.eye_color", ["brown"], "[\"brown\"] is geen keuze", None),
        ("1.2", "person.hair_color", "\ud800", "'\\ud800' is geen keuze", None),
        # Wat alleen bij een volwassene mag, kent de vraag over het kind niet.
        ("1.2", "appearance.hair_style", "headscarf", "'headscarf' is geen keuze", None),
        ("1.2", "appearance.hair_color", "grey", "'grey' is geen keuze", None),
        ("1.1", "appearance.hair_color", "brown", "Vraag 'appearance.hair_color' heeft geen vaste keuzes.",
         "Bij vraag 'appearance.hair_color' van intakecontract 1.1 horen geen plaatjes"),
        ("1.1", "concerns_basis", "observed",
         "Intakecontract 1.1 heeft geen label bij keuze 'observed' van vraag 'concerns_basis'.", "geen plaatjes"),
    ],
)
def test_words_of_an_unknown_choice_are_refused(
    version: str, key: object, value: object, label_problem: str, words_problem: str | None
) -> None:
    """Een onbekende vraag of keuze geeft een Nederlandse melding, nooit een leeg of verzonnen woord."""
    for function, problem in ((choice_label, label_problem), (image_words, words_problem or label_problem)):
        with pytest.raises(ValidationError) as caught:
            function(contract(version), key, value)  # type: ignore[arg-type]
        assert problem in str(caught.value), function.__name__
        str(caught.value).encode("utf-8")


@pytest.mark.parametrize("function", [choice_label, image_words])
def test_words_need_a_whole_contract(function) -> None:
    for wrong in (load("pricing"), None, {"key": "intake_contract"}, "1.2"):
        with pytest.raises(ValidationError, match="De woorden bij een keuze staan in het intakecontract"):
            function(wrong, "appearance.hair_color", "brown")
    # Een contract met een gat geeft een melding met de plek, geen KeyError.
    broken = copy.deepcopy(dict(contract().data))
    broken["picture_lists"]["eye_color"]["choices"].pop(0)
    broken["fields"]["appearance.eye_color"]["choice_labels"].pop("blue")
    gap = "mist het plaatje 'blue' in de lijst 'eye_color'|geen label bij keuze 'blue' van vraag 'appearance.eye_color'"
    with pytest.raises(ValidationError, match=gap):
        function(replace(contract(), data=broken), "appearance.eye_color", "blue")


# ----------------------------------------------------------------------------
# De vorm van een inzending met vragenlijst 1.2
# ----------------------------------------------------------------------------


def family(name: str, variant: str = "confirmed", version: str = "1.2") -> dict:
    return profiles.load_profile(name, variant, contract_version=version).submission["payload"]


def problems_of(payload: object, version: str = "1.2") -> list[str]:
    """De meldingen, met wat voor elke melding geldt: gewone Nederlandse tekst die op te slaan is."""
    problems = check_intake_shape(payload, contract(version))  # type: ignore[arg-type]
    for problem in problems:
        assert isinstance(problem, str) and problem.strip()
        assert "Traceback" not in problem and "Error" not in problem
        problem.encode("utf-8")
    return problems


def put(path: str, value: object):
    """Zet ``answers/<vraag>/...`` op ``value`` ('/' tussen de stappen; een getal is een plek in een lijst)."""

    def change(payload: dict) -> None:
        holder: object = payload["answers"]
        *steps, last = path.split("/")
        for step in steps:
            holder = holder[int(step)] if isinstance(holder, list) else holder[step]  # type: ignore[index]
        holder[int(last) if isinstance(holder, list) else last] = value  # type: ignore[index]

    return change


def drop(path: str):
    def change(payload: dict) -> None:
        holder: object = payload["answers"]
        *steps, last = path.split("/")
        for step in steps:
            holder = holder[int(step)] if isinstance(holder, list) else holder[step]  # type: ignore[index]
        del holder[last]  # type: ignore[attr-defined]

    return change


def answered(value: object) -> dict:
    return {"state": "answered", "value": value}


def person(card_id: str, **parts: object) -> dict:
    return {"id": card_id, "kind": "person", "relation": "aunt", "called_by_child": card_id, **parts}


#: Per soort fout: (gezin, wat er verandert, wat er in de melding staat).
SHAPE_REFUSALS_V2 = {
    # --- de inzending zelf
    "vragenlijst 1.1 bij contract 1.2": (
        "sophie", lambda p: p.update(contract_version="1.1"),
        "De inzending hoort bij contract '1.1'; dit is intakecontract 1.2.",
    ),
    "onbekend onderdeel van de inzending": ("sophie", lambda p: p.update(extra=1), "Onbekend onderdeel 'extra'"),
    "geen antwoorden": ("sophie", lambda p: p.pop("answers"), "De inzending heeft geen antwoorden"),
    "akkoord als tekst": (
        "sophie", lambda p: p.update(summary_confirmed="ja"), "'summary_confirmed' moet true of false zijn",
    ),
    # --- vragen
    "vraag die vervallen is": (
        "sophie", put("favourite_color", answered("blauw")),
        "Onbekende vraag 'favourite_color': geen veld van intakecontract 1.2.",
    ),
    "vraag die een andere naam kreeg": (
        "sophie", put("child_concerns", answered(["x"])), "Onbekende vraag 'child_concerns'",
    ),
    "veld van een kaart los in de inzending": (
        "sophie", put("person.hair_color", answered("brown")),
        "Vraag 'person.hair_color' hoort op een kaart (family_members of pet), niet los in de inzending.",
    ),
    "antwoord zonder toestand": ("sophie", drop("child_name/state"), "heeft geen toestand ('state')"),
    "onbekend onderdeel van een antwoord": (
        "sophie", put("clothing/colour", "blauw"), "Antwoord op 'clothing' heeft een onbekend onderdeel 'colour'",
    ),
    # --- toestanden
    "toestand die vervallen is": (
        "sophie", put("parent_goal", {"state": "no_preference"}), "heeft een onbekende toestand 'no_preference'",
    ),
    "niks gemerkt bij een andere vraag": (
        "sophie", put("what_helps", {"state": "nothing_noticed"}),
        "Antwoord op 'what_helps': de toestand 'nothing_noticed' hoort niet bij deze vraag",
    ),
    "kies maar voor ons bij een ouder": (
        "sophie", put("family_members/value/0/appearance/hair_color", {"state": "design_freely"}),
        "nummer 1, 'appearance', 'hair_color': de toestand 'design_freely' hoort niet bij deze vraag",
    ),
    "niks gemerkt met een waarde": (
        "sophie", put("finds_difficult", {"state": "nothing_noticed", "value": "niets"}),
        "bij de toestand 'nothing_noticed' hoort geen waarde",
    ),
    "beantwoord zonder waarde": ("sophie", drop("clothing/value"), "bij de toestand 'answered' hoort een waarde"),
    # --- keuzes
    "leeftijd als tekst": ("sophie", put("child_age/value", "5"), "'5' is geen keuze van deze vraag"),
    "leeftijd als ja/nee": ("sophie", put("child_age/value", True), "true is geen keuze van deze vraag"),
    "maand 13": ("noah", put("baby_due_month/value", 13), "13 is geen keuze van deze vraag (kies uit 1, 2, 3,"),
    "maand 0": ("noah", put("baby_due_month/value", 0), "0 is geen keuze van deze vraag"),
    "maand als naam": ("noah", put("baby_due_month/value", "april"), "'april' is geen keuze van deze vraag"),
    "baby van dertien maanden": ("sophie", put("baby_age_months/value", 13), "13 is geen keuze van deze vraag"),
    "baby van anderhalve maand": ("sophie", put("baby_age_months/value", 1.5), "1.5 is geen keuze van deze vraag"),
    "keuze 'nee' uit 1.1": (
        "noah", put("child_informed/value", "no"),
        "'no' is geen keuze van deze vraag (kies uit yes, no_book_may_tell, no_parents_tell_first)",
    ),
    "gevoel 'anders' uit 1.1": ("noah", put("child_feelings/value", ["other"]), "'other' is geen keuze van deze vraag"),
    "uiterlijk in eigen woorden": (
        "noah", put("appearance.hair_color/value", "roodbruin"), "'roodbruin' is geen keuze van deze vraag",
    ),
    "grijs haar bij een kind": ("noah", put("appearance.hair_color/value", "grey"), "'grey' is geen keuze"),
    "hoofddoek bij een kind": ("noah", put("appearance.hair_style/value", "headscarf"), "'headscarf' is geen keuze"),
    "twee doelen": (
        "sophie", put("parent_goal/value", ["feel_loved", "enjoyment"]), "is geen keuze van deze vraag",
    ),
    "keuze twee keer": ("noah", put("what_helps/value", ["a_joke", "a_joke"]), "'a_joke' staat er twee keer in"),
    "meer keuzes dan er zijn": (
        "noah", put("what_helps/value", ["a_joke"] * 7), "7 keuzes, maar deze vraag heeft er maar 6",
    ),
    # --- tekst
    "getal als tekst": ("sophie", put("catchphrase/value", 5), "de waarde moet tekst zijn, niet een geheel getal"),
    "leeg zinnetje": ("sophie", put("catchphrase/value", "  "), "de tekst is leeg"),
    "te lang zinnetje": ("sophie", put("catchphrase/value", "x" * 81), "de tekst is 81 tekens; hooguit 80"),
    "te lang moment": ("sophie", put("special_moment/value", "x" * 501), "de tekst is 501 tekens; hooguit 500"),
    "meer markeringen dan er zijn": (
        "sophie", put("clothing/markers", ["vague", "conflict", "vague"]),
        "3 markeringen, maar er bestaan er maar 2 (conflict, vague)",
    ),
    # --- kaarten
    "een vierde persoon": (
        "mila", lambda p: p["answers"]["family_members"]["value"].append(person("tante")),
        "Antwoord op 'family_members': 4 stuks; hooguit 3.",
    ),
    "huisdier bij de mensen": (
        "noah",
        lambda p: p["answers"]["family_members"]["value"].append({"id": "bo", "kind": "pet", "species": "dog"}),
        "nummer 3, 'kind': 'pet' is geen keuze van deze vraag (kies uit person)",
    ),
    "persoon als huisdier": ("sophie", put("pet/value/kind", "person"), "'person' is geen keuze van deze vraag"),
    "twee huisdieren": (
        "sophie", put("pet/value", [{"kind": "pet", "species": "dog"}, {"kind": "pet", "species": "cat"}]),
        "Antwoord op 'pet' moet een object zijn, niet een lijst",
    ),
    "kaart zonder relatie": (
        "sophie", drop("family_members/value/0/relation"), "nummer 1 mist het onderdeel 'relation'",
    ),
    "kaart zonder aanspreeknaam": (
        "sophie", drop("family_members/value/0/called_by_child"), "nummer 1 mist het onderdeel 'called_by_child'",
    ),
    "lege aanspreeknaam": (
        "sophie", put("family_members/value/0/called_by_child", " "), "'called_by_child': de tekst is leeg",
    ),
    "relatie in eigen woorden": (
        "sophie", put("family_members/value/0/relation", "mama"),
        "'mama' is geen keuze van deze vraag (kies uit mother,",
    ),
    "zwanger als tekst": (
        "noah", put("family_members/value/0/pregnant", "ja"), "'pregnant': de waarde moet true of false zijn",
    ),
    "voornaam op een kaart": (
        "sophie", put("family_members/value/0/name", "Een naam"), "nummer 1 heeft een onbekend onderdeel 'name'",
    ),
    "uiterlijk van een persoon zonder toestand": (
        "sophie", put("family_members/value/0/appearance/hair_color", "brown"),
        "'hair_color' moet een object zijn met een toestand ('state'), niet tekst",
    ),
    "vacht bij een persoon": (
        "sophie", put("family_members/value/0/appearance/coat", answered("brown")),
        "'appearance' heeft een onbekend onderdeel 'coat'",
    ),
    "huisdier zonder soort": ("sophie", drop("pet/value/species"), "Antwoord op 'pet' mist het onderdeel 'species'"),
    "kaart-id twee keer": ("sophie", put("family_members/value/1/id", "mama"), "Kaart-id 'mama' komt twee keer voor"),
    "kaart-id gelijk aan het huisdier": ("sophie", put("pet/value/id", "papa"), "Kaart-id 'papa' komt twee keer voor"),
    "vaste naam als kaart-id": (
        "sophie", put("family_members/value/0/id", "favourite_toy"),
        "'favourite_toy' is een vaste naam en kan geen kaart-id zijn",
    ),
    "vraag als kaart-id": (
        "sophie", put("family_members/value/0/id", "pet"),
        "'pet' is de sleutel van een vraag en kan geen kaart-id zijn",
    ),
    # --- verwijzingen
    "verwijzing naar iemand die er niet is": (
        "sophie", put("special_moment_with/value/refs", ["oma"]), "verwijst naar 'oma', maar dat bestaat niet",
    ),
    "verwijzing twee keer": (
        "sophie", put("special_moment_with/value/refs", ["mama", "mama"]), "de verwijzing 'mama' staat er twee keer in",
    ),
    "vijf keer met wie": (
        "sophie", put("special_moment_with/value/refs", ["mama", "papa", "bo", "a", "b"]), "5 stuks; hooguit 4.",
    ),
    "vier mensen bij de geboorte": (
        "mila", put("birth_care_persons/value/refs", ["mama", "papa", "oma", "opa"]), "4 stuks; hooguit 3.",
    ),
    "met wie als lijst": ("sophie", put("special_moment_with/value", ["mama"]), "moet een object zijn, niet een lijst"),
    "opvang die al gebeurd is (1.1)": (
        "mila", put("birth_care_persons/value/plan_certainty", "happened"),
        "'happened' is geen keuze van deze vraag (kies uit expected, uncertain)",
    ),
    # --- lijsten
    "vier dingen die het kind graag doet": (
        "noah", put("interests/value", [{"source_text": word} for word in "abcd"]), "4 stuks; hooguit 3.",
    ),
    "lege lijst": ("noah", put("interests/value", []), "de lijst is leeg"),
    "interesse als tekst": ("noah", put("interests/value", ["auto's"]), "nummer 1 moet een object zijn, niet tekst"),
    "uitleg zonder akkoord": (
        "sophie", drop("wish_interpretations/value/0/confirmed"), "mist het onderdeel 'confirmed'",
    ),
    "uitleg bij een andere vraag": (
        "sophie", put("wish_interpretations/value/0/field", "clothing"), "'clothing' is geen keuze van deze vraag",
    ),
    "zeven keer uitleg": (
        "sophie", lambda p: p["answers"]["wish_interpretations"]["value"].extend(
            copy.deepcopy(p["answers"]["wish_interpretations"]["value"]) * 6
        ), "7 stuks; hooguit 6.",
    ),
}


@pytest.mark.parametrize("case", list(SHAPE_REFUSALS_V2))
def test_shape_refusals_v2(case: str) -> None:
    name, change, fragment = SHAPE_REFUSALS_V2[case]
    payload = family(name)
    assert problems_of(payload) == []
    change(payload)
    problems = problems_of(payload)
    assert any(fragment in problem for problem in problems), problems


def test_shape_is_not_content_v2() -> None:
    """Wat een vraag inhoudelijk vraagt, beoordeelt ``intake_validate`` (E-IN), niet de vormcontrole."""
    allowed = {
        "niets ingevuld": lambda p: p.update(answers={}),
        "niet bevestigd": lambda p: p.update(summary_confirmed=False),
        "vraag beantwoord die niet gesteld wordt": put("birth_care_persons", answered({"other_text": "Oma misschien"})),
        "maand onbekend": put("baby_due_month", {"state": "unknown", "source_text": "weten we nog niet"}),
        "baby ouder dan een jaar": put("baby_age_months", answered("older_than_year")),
        "meerling": put("sibling_kind", answered("multiple_or_other")),
        "kaart zonder uiterlijk en zonder id": put(
            "family_members", answered([{"kind": "person", "relation": "aunt", "called_by_child": "tante"}])
        ),
        "iemand anders zonder eigen woorden": put("family_members/value/1/relation", "other"),
        "huisdier zonder naam": put("pet", answered({"kind": "pet", "species": "other"})),
        "met wie: iemand die niet in het boek komt": put(
            "special_moment_with", answered({"other_text": "de buurvrouw"})
        ),
        "doel 'iets anders' zonder eigen woorden": put("parent_goal", answered("other")),
        "alle knoppen tegelijk": put("what_helps", answered(DESIGN_CHOICES["what_helps"])),
        "lange tekst van precies 500 tekens": put("special_moment", answered("é" * 500)),
        "emoji": put("catchphrase", answered("Kijk dan! \U0001F600")),
        "uiterlijk onbekend": put("appearance.eye_color", {"state": "unknown"}),
        "kaal": put("family_members/value/1/appearance/hair_style", answered("bald")),
    }
    for case, change in allowed.items():
        payload = family("sophie")
        payload["answers"]["family_members"]["value"][0]["id"] = "mama"
        change(payload)
        if "family_members" in case or case.startswith("kaart zonder"):
            payload["answers"].pop("special_moment_with")  # verwees naar mama, die er nu niet meer is
        assert problems_of(payload) == [], case


def test_card_only_fields_refused_at_top_level() -> None:
    """Een veld van een kaart hoort op een kaart: los in de inzending wordt het geweigerd, wat er ook in staat."""
    for key in CARD_ONLY:
        choice = contract().data["fields"][key]["choices"][0]
        for answer in (answered(choice), {"state": "unknown"}, {"state": "not_answered"}, "los", None):
            payload = {"contract_version": "1.2", "answers": {key: answer}}
            assert problems_of(payload) == [
                f"Vraag {key!r} hoort op een kaart (family_members of pet), niet los in de inzending."
            ]
    # Op de kaart zelf mogen ze wel; dat bewijst dat de melding niet over het veld zelf gaat.
    appearance = {name: answered(contract().data["fields"][f"person.{name}"]["choices"][-1])
                  for name in ("hair_color", "hair_style", "skin_tone", "glasses", "facial_hair")}
    cards = {
        "family_members": answered([person("tante", appearance=appearance)]),
        "pet": answered({"kind": "pet", "species": "bird",
                         "appearance": {"coat": answered("striped"), "size": answered("small")}}),
    }
    assert problems_of({"contract_version": "1.2", "answers": cards}) == []
    # Het komt uit het contract en niet uit een lijst met namen in de code: zonder de vlag is de vraag gewoon los.
    data = copy.deepcopy(dict(contract().data))
    del data["fields"]["pet.size"]["card_only"]
    loose = {"contract_version": "1.2", "answers": {"pet.size": answered("small")}}
    assert check_intake_shape(loose, replace(contract(), data=data)) == []


def test_nothing_noticed_only_at_finds_difficult() -> None:
    data = contract().data
    for state, keys in (("nothing_noticed", {"finds_difficult"}), ("design_freely", set(APPEARANCE))):
        for key in data["fields"]:
            if key in CARD_ONLY:
                continue
            problems = problems_of({"contract_version": "1.2", "answers": {key: {"state": state}}})
            if key in keys:
                assert problems == [], key
            else:
                assert len(problems) == 1 and f"de toestand {state!r} hoort niet bij deze vraag" in problems[0], key
        # Ook op een kaart niet: hoe een ouder eruitziet, verzinnen wij nooit.
        for name in ("hair_color", "glasses", "facial_hair"):
            cards = answered([person("tante", appearance={name: {"state": state}})])
            problems = problems_of({"contract_version": "1.2", "answers": {"family_members": cards}})
            assert len(problems) == 1 and f"de toestand {state!r} hoort niet bij deze vraag" in problems[0], name
    # In 1.1 bestaat 'niks gemerkt' niet als toestand.
    old = problems_of({"contract_version": "1.1", "answers": {"child_name": {"state": "nothing_noticed"}}}, "1.1")
    assert len(old) == 1 and "onbekende toestand 'nothing_noticed'" in old[0]


def test_both_versions_side_by_side() -> None:
    """Een inzending hoort bij één vragenlijst. Met de andere wordt ze geweigerd, met de reden als eerste melding."""
    for name in profiles.PROFILE_NAMES:
        for version, other in (("1.1", "1.2"), ("1.2", "1.1")):
            payload = family(name, version=version)
            assert problems_of(payload, version) == []
            problems = problems_of(payload, other)
            assert problems[0] == (
                f"De inzending hoort bij contract '{version}'; dit is intakecontract {other}."
            )
    # Alleen het nummer omzetten maakt van een inzending van 1.1 geen inzending van 1.2.
    renamed = {**family("sophie", version="1.1"), "contract_version": "1.2"}
    assert any("Onbekende vraag 'usage_moment'" in problem for problem in problems_of(renamed))
    assert any("is geen keuze van deze vraag" in problem for problem in problems_of(renamed))


# ----------------------------------------------------------------------------
# ST-M1: een grote inzending is snel beoordeeld
# ----------------------------------------------------------------------------


class Counted(str):
    """Tekst die telt hoe vaak hij met iets anders wordt vergeleken: zo is te zien of elk paar wordt nagelopen."""

    compared = 0

    def __eq__(self, other: object) -> bool:
        Counted.compared += 1
        return str.__eq__(self, other)

    __hash__ = str.__hash__


def test_reference_check_is_linear() -> None:
    """ST-M1: elke verwijzing met elke andere vergelijken kostte bij 40.000 verwijzingen negen seconden."""
    count = 3_000
    # 1.1 kent geen maximum: evenveel kaarten als verwijzingen is een geldige inzending en wordt helemaal nagelopen.
    cards = [{"id": f"kaart-{number}", "kind": "person", "role": "tante"} for number in range(count)]
    refs = [Counted(f"kaart-{number}") for number in range(count)]
    payload = {
        "contract_version": "1.1",
        "answers": {"family_members": answered(cards), "special_moment_with": answered({"refs": refs})},
    }
    Counted.compared = 0
    assert problems_of(payload, "1.1") == []
    # Elk paar vergelijken is hier 4,5 miljoen keer; nu hooguit een paar keer per verwijzing.
    assert Counted.compared <= 5 * count

    # Een lijst die te lang is, wordt niet nagelopen: één melding en geen enkele vergelijking.
    many = 100_000
    too_many = {
        "verwijzingen (1.2)": (
            "1.2", "special_moment_with", {"refs": [Counted("mama")] * many}, "100000 stuks; hooguit 4.",
        ),
        "verwijzingen (1.1)": (
            "1.1", "special_moment_with", {"refs": [Counted("mama")] * many},
            "meer verwijzingen (100000) dan kaarten in de inzending (0, bij family_members en pet)",
        ),
        "keuzes (1.2)": (
            "1.2", "child_feelings", [Counted("happy")] * many, "100000 keuzes, maar deze vraag heeft er maar 7.",
        ),
        "keuzes (1.1)": (
            "1.1", "child_feelings", [Counted("happy")] * many, "100000 keuzes, maar deze vraag heeft er maar 9.",
        ),
        "kaarten": ("1.2", "family_members", [Counted("mama")] * many, "100000 stuks; hooguit 3."),
        "dingen": ("1.2", "interests", [Counted("auto's")] * many, "100000 stuks; hooguit 3."),
    }
    for case, (version, key, value, fragment) in too_many.items():
        Counted.compared = 0
        problems = problems_of({"contract_version": version, "answers": {key: answered(value)}}, version)
        assert len(problems) == 1 and fragment in problems[0], (case, problems)
        assert Counted.compared == 0, case
    Counted.compared = 0
    markers = {"state": "unknown", "markers": [Counted("vague")] * many}
    (problem,) = problems_of({"contract_version": "1.2", "answers": {"clothing": markers}})
    assert "100000 markeringen, maar er bestaan er maar 2 (conflict, vague)." in problem and Counted.compared == 0


@pytest.mark.parametrize("version", ["1.1", "1.2"])
def test_a_huge_submission_is_judged_quickly(version: str) -> None:
    """Honderdduizend van alles. Ruim genomen: elk geval duurt hier minder dan een seconde, met elk paar vergelijken
    minuten. De telling hierboven is het echte bewijs; dit vangt een trage lus op een plek waar niemand telt."""
    many = 100_000
    cards = [{"id": f"kaart-{number}", "kind": "person"} for number in range(many)]
    refs = [f"kaart-{number}" for number in range(many)]
    cases = {
        "kaarten en verwijzingen": {"family_members": answered(cards), "special_moment_with": answered({"refs": refs})},
        "onbekende vragen": {f"vraag-{number}": {"state": "answered"} for number in range(many)},
        "onbekende onderdelen": {"child_name": {f"deel-{number}": number for number in range(many)}},
        "halve tekens": {"child_name": answered(["\ud800"] * many)},
        "lange tekst": {"child_name": {"state": "answered", "value": "x" * 5_000_000, "source_text": "é" * 1_000_000}},
    }
    for case, answers in cases.items():
        started = time.perf_counter()
        problems = problems_of({"contract_version": version, "answers": answers}, version)
        assert time.perf_counter() - started < 20, case
        # In 1.1 is het aantal kaarten niet begrensd: honderdduizend goede kaarten is daar gewoon een goede vorm.
        assert len(problems) <= 51 and bool(problems) is not (version == "1.1" and case == "kaarten en verwijzingen")
        assert sum(map(len, problems)) < 60_000, case


def test_too_many_cards_give_one_reason() -> None:
    """Is de lijst met mensen te lang, dan wordt ze niet nagelopen. Dan heet een goede verwijzing ook niet onbekend."""
    names = ("mama", "papa", "oma", "opa")
    answers = {
        "family_members": answered([person(name) for name in names]),
        "special_moment_with": answered({"refs": ["opa"]}),
    }
    assert problems_of({"contract_version": "1.2", "answers": answers}) == [
        "Antwoord op 'family_members': 4 stuks; hooguit 3."
    ]
    # Met drie mensen telt de verwijzing weer gewoon mee.
    del answers["family_members"]["value"][0]
    assert problems_of({"contract_version": "1.2", "answers": answers}) == []
    answers["special_moment_with"]["value"]["refs"] = ["mama"]
    (problem,) = problems_of({"contract_version": "1.2", "answers": answers})
    assert "verwijst naar 'mama', maar dat bestaat niet" in problem


# ----------------------------------------------------------------------------
# ST-M2: een half teken
# ----------------------------------------------------------------------------


def text_places(value: object, path: tuple = ()):
    """Elke tekst in een inzending: ('tekst', pad) voor een waarde, ('naam', pad) voor de naam van een onderdeel."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield "naam", (*path, key)
            yield from text_places(item, (*path, key))
    elif isinstance(value, list):
        for number, item in enumerate(value):
            yield from text_places(item, (*path, number))
    elif isinstance(value, str):
        yield "tekst", path


@pytest.mark.parametrize("version", ["1.1", "1.2"])
@pytest.mark.parametrize("half", ["\ud800", "\udfff"])
def test_lone_surrogate_is_a_shape_problem(version: str, half: str) -> None:
    """Een half teken wordt op elke plek geweigerd, met een Nederlandse melding waar het teken zelf niet in staat."""
    checked = 0
    for name in ("sophie", "levi"):
        payload = family(name, version=version)
        for kind, path in text_places(payload):
            broken = copy.deepcopy(payload)
            holder = broken
            for step in path[:-1]:
                holder = holder[step]
            if kind == "tekst":
                holder[path[-1]] = f"{holder[path[-1]]}{half}"
            else:
                holder[f"{path[-1]}{half}"] = holder.pop(path[-1])
            problems = problems_of(broken, version)
            told = [problem for problem in problems if "bevat een half teken" in problem]
            assert len(told) == 1, (path, problems)
            assert "vul de tekst opnieuw in" in told[0]
            assert half not in "".join(problems)
            # Waarom dit moet: zonder deze melding liep het vastleggen er pas later op stuk.
            with pytest.raises(UnicodeEncodeError):
                sha256_json(broken)
            checked += 1
    assert checked > 250


def test_half_character_messages_name_the_place() -> None:
    answers = {
        "child_name": answered("Mil\ud83e"),
        "family_members": answered([person("tante"), person("oom", called_by_child="oom\udc00")]),
        "\ud800": {"state": "unknown"},
    }
    problems = problems_of({"contract_version": "1.2", "answers": answers, "\udead": 1})
    advice = "Dat gebeurt bijvoorbeeld bij een afgekapte emoji. Het is niet op te slaan: vul de tekst opnieuw in."
    assert f"Antwoord op 'child_name': de tekst bevat een half teken. {advice}" in problems
    place = "Antwoord op 'family_members', nummer 2, 'called_by_child'"
    assert f"{place}: de tekst bevat een half teken. {advice}" in problems
    assert f"Onderdeel 'answers': de naam '\\ud800' bevat een half teken. {advice}" in problems
    assert f"De inzending: de naam '\\udead' bevat een half teken. {advice}" in problems
    # Een tuple is hier net zo goed een lijst (zo komt hij ook in de database): ook daarin wordt gekeken.
    pair = {"child_name": answered("Mila"), "interests": answered(({"source_text": "dieren\ud83e"},))}
    (problem,) = problems_of({"contract_version": "1.2", "answers": pair})
    assert problem.startswith("Antwoord op 'interests', nummer 1, 'source_text': de tekst bevat een half teken.")
    # Een hele emoji is gewoon tekst. Twee losse helften achter elkaar zijn dat niet: zo is het ook niet op te slaan.
    assert problems_of({"contract_version": "1.2", "answers": {"child_name": answered("\U0001F600")}}) == []
    assert len(problems_of({"contract_version": "1.2", "answers": {"child_name": answered("\ud83d\ude00")}})) == 1
    # Uit gewone JSON komt een emoji altijd heel binnen, ook als zij daar in twee helften is geschreven.
    whole = json.loads('{"state": "answered", "value": "\\ud83d\\ude00"}')
    assert whole["value"] == "\U0001F600"
    assert problems_of({"contract_version": "1.2", "answers": {"child_name": whole}}) == []


# ----------------------------------------------------------------------------
# ST-M4, ST-M5 en ST-M6
# ----------------------------------------------------------------------------


@pytest.mark.parametrize("version", ["1.1", "1.2"])
def test_card_id_cannot_be_a_question_key(version: str) -> None:
    """ST-M5: heet een kaart 'pet' of 'child_name', dan is bij een verwijzing niet te zien wat er bedoeld is."""
    rules = contract(version).data
    fixed = rules["references"]["special_subjects"]
    pattern = re.compile(rules["references"]["card_id_pattern"])
    card = person("x") if version == "1.2" else {"kind": "person", "role": "tante"}
    checked = 0
    for card_id in [*rules["fields"], *fixed]:
        answers = {
            "family_members": answered([{**card, "id": card_id}]),
            "special_moment_with": answered({"refs": [card_id]}),
        }
        problems = problems_of({"contract_version": version, "answers": answers}, version)
        where = "Antwoord op 'family_members', nummer 1, 'id': "
        if card_id in fixed:
            expected = f"{where}{card_id!r} is een vaste naam en kan geen kaart-id zijn."
        elif pattern.fullmatch(card_id):
            expected = f"{where}{card_id!r} is de sleutel van een vraag en kan geen kaart-id zijn."
            checked += 1
        else:
            expected = f"{where}een kaart-id is een korte naam van kleine letters"  # met een punt erin kan het nooit
        assert any(problem.startswith(expected) for problem in problems), (card_id, problems)
        # En ernaar verwijzen kan ook niet: zo'n kaart bestaat niet.
        assert any(f"verwijst naar {card_id!r}, maar dat bestaat niet" in problem for problem in problems), card_id
    assert checked >= 20
    # Op het huisdier precies zo.
    pet = {"kind": "pet", "id": "child_name", **({"species": "dog"} if version == "1.2" else {})}
    (problem,) = problems_of({"contract_version": version, "answers": {"pet": answered(pet)}}, version)
    assert "'child_name' is de sleutel van een vraag en kan geen kaart-id zijn." in problem


def test_detail_cannot_point_to_a_derived_field() -> None:
    """ST-M5: 'concerns_basis' leidt de engine zelf af; een ouder kan er in 1.1 geen detail van maken."""
    payload = family("sophie", version="1.1")
    payload["answers"]["must_have_details"] = answered([{"ref": "concerns_basis"}])
    (problem,) = problems_of(payload, "1.1")
    assert "verwijst naar 'concerns_basis', maar dat leidt de engine zelf af; de ouder vult het niet in." in problem


@pytest.mark.parametrize("version", ["1.1", "1.2"])
@pytest.mark.parametrize(
    ("given", "what"),
    [
        (1.1, "het getal 1.1"), (1.2, "het getal 1.2"), (1, "het getal 1"), (True, "ja/nee"), (None, "leeg (null)"),
        (["1.2"], "een lijst"), ({}, "een object"),
    ],
)
def test_contract_version_as_number(version: str, given: object, what: str) -> None:
    """ST-M6: 1.2 als getal is niet de tekst "1.2" (1.1 en 1.10 zijn als getal hetzelfde). De melding zegt dat."""
    payload = {**family("noah", version=version), "contract_version": given}
    assert problems_of(payload, version) == [f'contract_version moet de tekst "{version}" zijn, niet {what}.']


@pytest.mark.parametrize("given", ["1.20", " 1.2", "1.2 ", "1,2", "v1.2", "", "1.3"])
def test_another_contract_version_is_refused(given: str) -> None:
    (problem,) = problems_of({**family("noah"), "contract_version": given})
    assert problem == f"De inzending hoort bij contract {given!r}; dit is intakecontract 1.2."


def test_standard_set_gives_its_own_copy() -> None:
    """ST-M4: wie in de gegevens van een standaard schrijft, verandert de regels van de volgende stap niet."""
    production = load_set(default_pins())
    first = production.get("intake_contract")
    first.data["fields"]["child_age"]["choices"].append(6)
    first.data["limits"]["text_max_length"] = 1  # type: ignore[index]
    del first.data["fields"]["child_name"]
    second = production.get("intake_contract")
    assert second == load("intake_contract", "1.2") != first
    assert second.data["fields"]["child_age"]["choices"] == [2, 3, 4, 5, "other"]
    # De vastlegging en de inhoud horen dus nog bij elkaar.
    whole = {"key": second.key, "version": second.version, "status": second.status, "source": second.source,
             "data": dict(second.data)}
    assert production.pins()["intake_contract"]["sha256"] == second.sha256 == sha256_json(whole)


# ----------------------------------------------------------------------------
# Vreemde invoer: altijd een antwoord, nooit een foutmelding van Python
# ----------------------------------------------------------------------------


def nested(depth: int) -> dict:
    value: object = "diep"
    for _ in range(depth):
        value = {"value": [value]}
    return value  # type: ignore[return-value]


def loop() -> dict:
    payload: dict = {"contract_version": "1.2", "answers": {}}
    payload["answers"]["family_members"] = answered([payload])
    payload["zelf"] = payload
    return payload


ODD_INPUT = {
    "niets": lambda: None,
    "tekst": lambda: "Noah",
    "lijst": lambda: [family("noah")],
    "getal": lambda: 1.2,
    "leeg object": lambda: {},
    "antwoorden null": lambda: {"contract_version": "1.2", "answers": None},
    "antwoord null": lambda: {"contract_version": "1.2", "answers": {"child_name": None}},
    "sleutels die geen tekst zijn": lambda: {
        None: 1, 5: 2, (1, 2): 3, "contract_version": "1.2", "answers": {None: 1, 7: {}},
    },
    "geen JSON: NaN": lambda: {"contract_version": "1.2", "answers": {"child_age": answered(float("nan"))}},
    "geen JSON: oneindig": lambda: {"contract_version": "1.2", "answers": {"child_age": answered(float("inf"))}},
    "geen JSON: bytes": lambda: {"contract_version": "1.2", "answers": {"child_name": answered(b"Noah")}},
    "geen JSON: set": lambda: {"contract_version": "1.2", "answers": {"child_feelings": answered({"happy"})}},
    "enorm getal": lambda: {"contract_version": "1.2", "answers": {"child_age": answered(10**5000)}},
    "heel diep": lambda: {"contract_version": "1.2", "answers": {"pet": answered(nested(50_000))}},
    "in zichzelf": loop,
}


@pytest.mark.parametrize("case", list(ODD_INPUT))
@pytest.mark.parametrize("version", ["1.1", "1.2"])
def test_odd_input_gives_problems_not_errors(case: str, version: str) -> None:
    problems = problems_of(ODD_INPUT[case](), version)
    assert problems and len(problems) <= 51
    assert all(len(problem) < 1_200 for problem in problems), max(map(len, problems))


# ----------------------------------------------------------------------------
# Prijzen, stijl en de bestanden zelf
# ----------------------------------------------------------------------------


def raw(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def test_pricing_v2() -> None:
    """0.2 = de prijzen van 0.1 met twee wijzigingen (ontwerp §17.4): OpenAI erbij, en de invoerprijs van Google."""
    new, old = raw("pricing@0.2"), raw("pricing@0.1")
    # De prijstabel leest het hele bestand, zonder wijziging in services/ (aanwijzing 9).
    table = PriceTable.from_dict(new)
    assert table.version == "0.2" and len(table.prices) == len(new["data"]["prices"]) == 8
    assert {key: value for key, value in new["data"].items() if key != "prices"} == {
        key: value for key, value in old["data"].items() if key != "prices"
    }
    before = {(price["provider"], price["model"]): price for price in old["data"]["prices"]}
    after = {(price["provider"], price["model"]): price for price in new["data"]["prices"]}
    google = {("google", "gemini-nano-banana-3"), ("google", "gemini-nano-banana-2.1")}
    openai = {("openai", "gpt-image-2.6-sunburst"), ("openai", "gpt-image-2.6-flare")}
    assert set(after) - set(before) == openai and set(before) <= set(after)
    for key, price in after.items():
        if key in before and key not in google:
            assert price == before[key], key
            assert price["checked_on"] == "2026-12-18"
            continue
        # Alles wat nieuw is, is niet bij de bron gelezen: niet bevestigd, met datum, bron en uitleg erbij.
        assert (price["status"], price["checked_on"]) == ("unverified", "2026-12-26"), key
        assert "docs/ONTWERP-PRODUCTIE-ENGINE.md §17.4" in price["source"], key
        assert "de pagina zelf was niet te openen" in price["notes"], key
        assert "Vóór de eerste betaalde aanroep opnieuw nakijken bij de bron." in price["notes"], key
    for key in google:
        assert after[key]["input_micros_per_mtok"] == 1_500_000 and before[key]["input_micros_per_mtok"] is None
        for part_name in ("output_micros_per_mtok", "image_micros"):
            assert after[key][part_name] == before[key][part_name], key
    for key in openai:
        assert (after[key]["input_micros_per_mtok"], after[key]["output_micros_per_mtok"]) == (8_000_000, 30_000_000)
        assert after[key]["image_micros"] == {}
        assert "tekst $5 (5000000)" in after[key]["notes"] and "O-12" in after[key]["notes"]
        assert "3840 x 1920" in after[key]["notes"]
    # Het ontwerp noemt dezelfde bedragen.
    design = " ".join(part(DESIGN, "### 17.4 Prijzen en stijl", "### 17.5 ").split())
    for text in ("`gpt-image-2.6-sunburst` en `gpt-image-2.6-flare`, status `unverified`", "8.000.000", "5.000.000",
                 "30.000.000", "invoerprijs 1.500.000"):
        assert text in design, text

    # Zonder prijs per beeld is er geen schatting: een weigering, nooit 0. Dan moet een mens een plafond zetten.
    request = ImageRequest("scene_art", "Een fictieve kamer", image_size="4K")
    for provider, model in sorted(openai):
        price = table.get(provider, model)
        assert price is not None and not price.is_verified
        assert price.price_ref == f"pricing@0.2:{provider}:{model}"
        with pytest.raises(ValueError, match="Geen prijs per beeld voor formaat 4K"):
            estimate_image_micros(price, request)
        with pytest.raises(ValueError):
            actual_micros(price, Usage(input_tokens=1_000, images_out=1), image_size="4K")
    # Bij Google geeft de schatting nu wel een bedrag, maar de prijs blijft niet bevestigd.
    for provider, model in sorted(google):
        price = table.get(provider, model)
        assert price is not None and not price.is_verified
        assert estimate_image_micros(price, request) > price.image_micros["4K"] == 113_400
    assert {key for key in after if after[key]["status"] == "verified"} == {
        ("anthropic", "claude-opus-5-5"), ("anthropic", "claude-sonnet-5-5"), ("anthropic", "claude-fable-5-2"),
    }


def test_style_block_is_literal() -> None:
    """Het stijlblok is letterlijk dat van Standaard V2 deel 2, en de zeven zinnen zijn samen precies hetzelfde blok."""
    data = load("style_profile", "0.1").data
    section = part(STANDARD, "#### Vast stijlblok voor elke opdracht aan de beeld-AI (Engels)", "### Vaste maten")
    (literal,) = re.findall(r"```text\n(.+?)\n```", section, flags=re.DOTALL)
    assert data["style_block"] == literal
    assert data["style_block_sha256"] == hashlib.sha256(literal.encode("utf-8")).hexdigest()
    sentences = data["style_sentences"]
    assert len(sentences) == 7 and " ".join(sentence["text"] for sentence in sentences) == literal
    kinds, lights = list(data["kinds"]), list(data["lights"])
    assert (kinds, lights) == (["plate", "portrait", "cover", "object"], ["day", "evening"])
    for sentence in sentences:
        assert set(sentence) == {"text", "kinds", "lights"}
        # Alleen een plaat en het portret hebben links een leeg vlak; op de kaft zet de code de titel.
        left_empty = "the left 30 percent of the image stays completely empty" in sentence["text"]
        assert sentence["kinds"] == (["plate", "portrait"] if left_empty else kinds), sentence["text"]
        assert sentence["lights"] == (["day"] if sentence["text"] == "Warm daylight." else lights), sentence["text"]
    assert sum(sentence["kinds"] != kinds for sentence in sentences) == 1
    assert sum(sentence["lights"] != lights for sentence in sentences) == 1
    assert any("Voorstel van de lead" in note for note in data["notes"])

    # De rest van deel 2: papier, het lege deel, wat nooit mag, en welke plaat het voorbeeld is.
    assert data["paper_color"] == "#FDEBD4" and f"colour {data['paper_color']}" in literal
    assert data["empty_left_percent"] == 30
    style = part(STANDARD, "### Stijl ", "#### Vast stijlblok")
    assert f"- Nooit: {', '.join(data['never'][:-1])} of {data['never'][-1]}.\n" in style
    assert "Pagina 1 is het voorbeeld voor een hele kamer. Pagina 3 is het voorbeeld voor dichterbij." in style
    assert [(item["example"], item["use"]) for item in data["examples"]] == [
        ("Noah, pagina 1", "whole_room"), ("Noah, pagina 3", "closer"),
    ]
    assert "Sophie in de keuken is geen stijlmaatstaf meer. Haar verhaal blijft wel gelden." in style
    assert [item["example"] for item in data["no_longer_examples"]] == ["Sophie in de keuken"]
    assert data["masters"] == {"style_master": "VIS-S02", "layout_master": "VIS-L02"}
    assert "nieuwe sleutels VIS-S02 en VIS-L02" in STANDARD
    # De maat van de voorbeeldplaten staat ook in de standaard; ze zijn te klein om te drukken.
    assert data["examples_note"].startswith("De Noah-platen zijn 1774 x 887 pixels")
    assert "- De Noah-platen zijn 1774 × 887 pixels." in STANDARD and "te klein om te drukken" in data["examples_note"]
    # Geen naam van een aanbieder of model: het stijlblok geldt voor elk beeldmodel.
    text = json.dumps(dict(data), ensure_ascii=False).lower()
    assert not re.search(r"google|openai|gemini|gpt|nano banana|anthropic|claude", text)


def test_new_files_have_the_shape_of_a_standard() -> None:
    """Dezelfde regels als voor de bestanden van ronde 4 (tests/test_standards.py::test_file_shape_and_provisional)."""
    for name in PINNED_V2:
        key, version = name.split("@")
        path = DATA / f"{name}.json"
        text = path.read_text(encoding="utf-8")
        document = json.loads(text)
        assert list(document) == ["key", "version", "status", "source", "data"], name
        assert (document["key"], document["version"], document["status"]) == (key, version, "provisional")
        assert document["data"] and "version" not in document["data"], name
        sources = re.findall(r"docs/[A-Za-z0-9_./-]+\.md", document["source"])
        assert sources and all((ROOT / source).is_file() for source in sources), name
        # Niets doet zich voor als goedgekeurd, en er staat geen adres van een website in.
        lowered = text.lower().replace('"status": "provisional"', "")
        for word in ("approved", "goedgekeurd", "http", "www."):
            assert word not in lowered, (name, word)
        assert b"\r" not in path.read_bytes() and text.endswith("}\n")
    # Een nieuwe productie legt de nieuwe versies vast; de oude blijven te laden.
    pins = default_pins()
    assert (pins["intake_contract"]["version"], pins["pricing"]["version"]) == ("1.2", "0.2")
    assert pins["style_profile"]["version"] == "0.1"
    assert {"intake_contract", "pricing", "style_profile"} <= set(load_set(pins).not_approved())


def test_v2_files_pinned() -> None:
    for name, pinned in PINNED_V2.items():
        key, version = name.split("@")
        found = (load(key, version).sha256, hashlib.sha256((DATA / f"{name}.json").read_bytes()).hexdigest())
        assert found == pinned, f"{name} is veranderd: maak een nieuwe versie"


def test_old_versions_unchanged() -> None:
    for name, pinned in PINNED_OLD.items():
        key, version = name.split("@")
        found = (load(key, version).sha256, hashlib.sha256((DATA / f"{name}.json").read_bytes()).hexdigest())
        assert found == pinned, f"{name} is een oude versie en hoort nooit te veranderen"
    # Een productie van vóór ronde 5a laadt haar eigen versies nog.
    pins = {}
    for name, (content_sha, _) in PINNED_OLD.items():
        key, version = name.split("@")
        pins[key] = {"version": version, "sha256": content_sha}
    production = load_set(pins)
    assert production.get("intake_contract").version == "1.1" and production.get("pricing").version == "0.1"
