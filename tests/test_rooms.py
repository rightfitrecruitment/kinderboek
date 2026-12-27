"""Tests voor het vaste huis (pakket V2-BEELD; Standaard V2 deel 3, ontwerp §17.6).

Drie delen: de twee nieuwe standaarden (``rooms@0.1`` naast ``docs/STANDAARD-V2.md`` gelegd, en ``reference_roles@0.2``),
het lezen en nakijken van de standaard (``room_views``) en de keuze per plaat (``choose_views``, ``view_problems``). De
keuze is hier ook vergeleken met alle mogelijkheden uitproberen, met een eigen, simpele uitwerking van de geschreven
volgorde. Er is geen enkele echte kamerplaat: alle vlakken zijn een voorstel (``measured: false``).
"""

from __future__ import annotations

import copy
import hashlib
import itertools
import json
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from kinderboek.core import taxonomy
from kinderboek.core.errors import ValidationError
from kinderboek.engine import standards
from kinderboek.engine.rooms import (
    NO_ROOM,
    QUIET_ZONE,
    RoomView,
    RoomZone,
    ViewChoice,
    ViewPlan,
    ViewWish,
    choose_views,
    room_views,
    view_problems,
)
from kinderboek.engine.standards import Standard
from kinderboek.services.painter import QUIET_ZONE_V2

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "kinderboek" / "engine" / "standards" / "data"
STANDAARD = (ROOT / "docs" / "STANDAARD-V2.md").read_text(encoding="utf-8")
ROOMS = standards.load("rooms", "0.1")
VIEWS = room_views(ROOMS)

#: De twee standaarden van dit pakket: (``Standard.sha256``, sha256 van de bytes). Een gepubliceerde standaard verandert
#: nooit (ontwerp §7.1): wie iets wil veranderen, maakt een nieuwe versie.
PINNED = {
    "rooms@0.1": (
        "c80cf92aabfed2ee6dc02ae9355e92f1fb88585ecd2261537dc293f4e116df2c",
        "fcfec15ca8befc0929169dffa2d9952f1ddfdef6ab5dabfd6ea4e7d9f318e355",
    ),
    "reference_roles@0.2": (
        "a6d903a1949c59a95c77e5518a90b10097e35ba9108455b571c5d0c06c0a8715",
        "4df28fc8c43200aa50f5fe8b4ca5d316554362f31220f0f657edfcc0c0db13ab",
    ),
}


# INTEGRATIE: vervang deze nep door kinderboek.core.rooms.room_plate_key (pakket V2-KERN)
def room_plate_key(room: str, view: str, light: str = "day") -> str:
    return "-".join(part.upper().replace("_", "-") for part in (room, view, light))


def changed(**limits: int) -> Standard:
    """De echte standaard met andere grenzen: zo komen de grenzen ook bij een klein boek in beeld."""
    data = copy.deepcopy(dict(ROOMS.data))
    data["limits"].update(limits)
    return Standard("rooms", "0.1", "provisional", "proef", data, "0" * 64)


def keys(plan: ViewPlan) -> list[str]:
    return [choice.plate_key for choice in plan.choices]


def wish(spread: int, room: str = "", view: str = "", distance: str = "", light: str = "day") -> ViewWish:
    return ViewWish(spread, room, view, distance, light)


# ----------------------------------------------------------------------------
# rooms@0.1 naast Standaard V2
# ----------------------------------------------------------------------------


def house_table() -> dict[str, tuple[list[str], bool]]:
    """De tabel ‘Het huis’ uit deel 3: kamer -> (kijkhoeken, is er ook een avondversie)."""
    part = STANDAARD.split("### Het huis", 1)[1].split("\n### ", 1)[0]
    found = {}
    for line in part.splitlines():
        if not line.startswith("| ") or line.startswith("| Kamer "):
            continue
        room, views, _ = (cell.strip() for cell in line.strip("| ").split(" | "))
        names, evening = re.subn(r"\. Ook avond$", "", views)
        found[room] = ([name.strip() for name in names.split("·")], bool(evening))
    return found


def number_in(pattern: str) -> int:
    """Het getal op de plek van (\\d+) in Standaard V2; precies één zin moet passen."""
    found = re.findall(pattern, STANDAARD)
    assert len(found) == 1, f"{pattern!r}: {len(found)} keer gevonden"
    return int(found[0])


def test_rooms_standard_matches_standaard_v2() -> None:
    data = ROOMS.data
    assert ROOMS.status == "provisional" and data["house"] == "house-1"

    # Elke kamer en kijkhoek uit de tabel, met dezelfde Nederlandse namen en in dezelfde volgorde.
    table = house_table()
    assert len(table) == 6
    assert {room["label"]: [view["label"] for view in room["views"]] for room in data["rooms"]} == {
        name: views for name, (views, _) in table.items()
    }
    assert [room["key"] for room in data["rooms"]] == [
        "living_room", "kitchen", "child_room", "hall_nursery", "garden", "none"
    ]
    # De avond: alleen bij de kamers waar de tabel ‘Ook avond’ zegt, en dan van de hele kamer (een aanname).
    for room in data["rooms"]:
        evening = [view["key"] for view in room["views"] if "evening" in view["lights"]]
        assert evening == (["whole"] if table[room["label"]][1] else [])
    assert data["provenance"]["evening"].startswith("aanname")
    # Samen 11 kamerplaten en 2 avondversies, plus effen papier.
    plates = [view for view in VIEWS.values() if view.room != NO_ROOM]
    assert sum(view.light == "day" for view in plates) == number_in(r"Samen (\d+) kamerplaten en \d+ avondversies")
    assert sum(view.light == "evening" for view in plates) == number_in(r"Samen \d+ kamerplaten en (\d+) avondversies")
    assert [view.plate_key for view in VIEWS.values() if view.room == NO_ROOM] == ["NONE-PAPER-DAY"]

    # Ver en dichtbij, zoals de aanwijzing van de lead het verdeelt.
    far = {(view.room, view.view) for view in VIEWS.values() if view.distance == "far"}
    assert far == {("living_room", "whole"), ("kitchen", "counter"), ("child_room", "whole"),
                   ("hall_nursery", "door_open"), ("garden", "whole")}
    assert VIEWS["NONE-PAPER-DAY"].distance == "close"

    # De grenzen, met de getallen uit de tekst zelf.
    assert data["limits"] == {
        "max_rooms_per_book": number_in(r"Hooguit (\d+) kamers per boek\."),
        "max_plates_without_room": number_in(r"Hooguit (\d+) platen per boek zonder kamer\."),
        "max_same_view_in_a_row": number_in(r"dezelfde kijkhoek mag hooguit (\d+) platen achter elkaar"),
        "max_figures_per_plate": number_in(r"Hooguit (\d+) figuren op een plaat\."),
        "max_story_objects_per_book": number_in(r"Hooguit (\d+) verhaalspullen per boek"),
    }
    assert set(data["limits_basis"]) == set(data["limits"])

    # Wat in de woonkamer vastligt: de negen regels van deel 3, letterlijk. De andere kamers liggen nog niet vast.
    part = STANDAARD.split("#### Woonkamer: dit ligt vast", 1)[1].split("\n## ", 1)[0]
    lines = tuple(line[2:].strip() for line in part.splitlines() if line.startswith("- "))
    assert len(lines) == 9
    for view in VIEWS.values():
        assert view.fixed == (lines if view.room == "living_room" else ())
    for room in data["rooms"][1:-1]:
        assert "nog niet vast" in room["fixed_basis"]


def test_rooms_standard_is_an_honest_proposal() -> None:
    # Er is nog geen kamerplaat, dus niets is opgemeten, en dat staat bij elke kijkhoek.
    for room in ROOMS.data["rooms"]:
        for view in room["views"]:
            assert view["measured"] is False and view["basis"].startswith("voorstel van de lead")
    assert not any(view.measured for view in VIEWS.values())
    assert "voorstel" in ROOMS.data["provenance"]["zones_and_spots"]


@pytest.mark.parametrize("name", list(PINNED))
def test_published_standards_never_change(name: str) -> None:
    key, version = name.split("@")
    raw = (DATA / f"{name}.json").read_bytes()
    standard = standards.load(key, version)
    assert (standard.sha256, hashlib.sha256(raw).hexdigest()) == PINNED[name]
    # Dezelfde huisregels als voor de andere standaarden: voorlopig, een bron in deze map, geen webadres.
    text = raw.decode("utf-8")
    assert list(json.loads(text)) == ["key", "version", "status", "source", "data"]
    assert standard.status == "provisional" and "version" not in standard.data
    assert "http" not in text and "www." not in text and "\r" not in text
    assert "goedgekeurd" not in text and "approved" not in text
    documents = set(re.findall(r"docs/[A-Za-z0-9/_.-]+\.md", text))
    assert documents and all((ROOT / document).is_file() for document in documents)


def test_every_view_has_a_unique_plate_key() -> None:
    # room_views heeft de sleutels als ingang; de vergelijking met de data zelf laat zien dat er geen dubbele wegviel.
    listed = [key for room in ROOMS.data["rooms"] for view in room["views"] for key in view["plate_key"].values()]
    assert len(listed) == len(set(listed)) == len(VIEWS) == 14
    assert list(VIEWS) == listed  # de volgorde van de standaard
    for key, view in VIEWS.items():
        assert key == view.plate_key == room_plate_key(view.room, view.view, view.light)
    assert {"LIVING-ROOM-WHOLE-DAY", "LIVING-ROOM-WHOLE-EVENING", "LIVING-ROOM-SOFA-FRONT-DAY"} <= set(VIEWS)
    assert len({view.label for view in VIEWS.values()}) == len(VIEWS)
    assert VIEWS["CHILD-ROOM-WHOLE-EVENING"].label == "Kinderkamer, hele kamer, avond"


def test_zones_stay_clear_of_the_text_and_the_cut() -> None:
    # Een plaat van 432 x 216 mm hangt 6 mm links en rechts en 3 mm boven en onder over een spread van 420 x 210 mm.
    left, right = (0.30 * 420 + 6) / 432, 1 - (6 + 10) / 432
    top, bottom = (3 + 10) / 216, 1 - (3 + 10) / 216
    for view in VIEWS.values():
        for zone in (*view.paint_zones, *view.spots):
            assert left <= zone.box[0] < zone.box[2] <= right, (view.plate_key, zone.key)
            assert top <= zone.box[1] < zone.box[3] <= bottom, (view.plate_key, zone.key)
            assert re.fullmatch(r"(?:on|in|at|standing|sitting)\b[a-z ,-]+", zone.words), zone.words  # past in een zin
            assert zone.label[0].isupper()
    assert QUIET_ZONE == QUIET_ZONE_V2[2] == 0.30


def test_every_view_has_room_for_two_people_and_a_child() -> None:
    for room in ROOMS.data["rooms"]:
        for view in room["views"]:
            sizes = {fits: [z["box"] for z in view["paint_zones"] if z["fits"] == fits] for fits in ("child", "two_people")}
            assert sizes["two_people"]
            assert all(box[2] - box[0] >= 0.30 and box[3] - box[1] >= 0.50 for box in sizes["two_people"])
            assert all(box[2] - box[0] >= 0.15 and box[3] - box[1] >= 0.50 for box in sizes["child"])
            # Zonder kamer is er één breed vlak: daar past een kind ook in.
            assert len(sizes["child"]) >= (0 if room["key"] == NO_ROOM else 1)


def test_spots_only_where_the_room_can_have_them() -> None:
    found: dict[str, set[str]] = {}
    for view in VIEWS.values():
        found.setdefault(view.room, set()).update(spot.key for spot in view.spots)
    assert set().union(*found.values()) == {"frame_on_cabinet", "toy_basket", "shelf", "pet_basket"}
    assert "frame_on_cabinet" in found["living_room"]  # alleen daar staat de kast
    assert all("frame_on_cabinet" not in spots for room, spots in found.items() if room != "living_room")
    assert found["garden"] == found[NO_ROOM] == set()


def test_descriptions_name_no_people_and_no_story_objects() -> None:
    forbidden = re.compile(
        r"\b(people|person|child(?:ren)?|kid|toddler|boy|girl|baby|mother|mum|mom|father|dad|parent|family|man|woman|"
        r"dog|cat|pet|teddy|toys?|doll|ball|cars?|drawing|garage|photo)\b", re.IGNORECASE)
    for view in VIEWS.values():
        assert not forbidden.search(view.description), (view.plate_key, forbidden.search(view.description))
        assert view.description.isascii() and view.description.endswith(".")
        assert ("evening" in view.description) == (view.light == "evening")
        assert re.search(r"room|kitchen|hallway|garden|paper", view.description)


def test_reference_roles() -> None:
    old, new = standards.load("reference_roles", "0.1").data, standards.load("reference_roles", "0.2").data
    assert new["order"] == list(taxonomy.PROMPT_REFERENCE_ROLES)
    assert new["always_first"] == new["order"][0] == "ROOM_PLATE" and "masker" in new["always_first_basis"]
    assert new["never_drop"] == new["order"][:4] == ["ROOM_PLATE", "FAMILY_PORTRAIT", "STYLE_MASTER", "LAYOUT_MASTER"]
    assert new["drop_order"] == ["PREVIOUS_SPREAD", "OBJECT", "LOCATION", "CHARACTER"]
    # Elke rol valt ergens onder: nooit weg, of een plek in de volgorde van weglaten.
    assert set(new["never_drop"]).isdisjoint(new["drop_order"])
    assert set(new["never_drop"]) | set(new["drop_order"]) == set(new["order"])
    assert "voorstel" in new["drop_order_basis"]
    # De grens van Google blijft staan met dezelfde bron; die van OpenAI is niet nagekeken, en dat staat er.
    assert new["max_per_request"] == old["max_per_request"] == 14 and new["max_per_role"] == old["max_per_role"]
    assert {key: new["limits_basis"][key] for key in old["limits_basis"]} == old["limits_basis"]
    assert "niet nagekeken" in new["limits_basis"]["openai"]
    # Alles behalve een los personage telt voorzichtig mee bij de grens voor voorwerpen (10 + 4 = 14).
    assert set(new["object_limit_includes"]) == set(new["order"]) - {"CHARACTER"}
    assert new["object_limit_basis"]["status"] == "HYPOTHESE"
    for same in ("when_still_too_many", "scene_subjects_only", "record_omitted", "list_in_prompt"):
        assert new[same] == old[same]


# ----------------------------------------------------------------------------
# room_views leest en controleert
# ----------------------------------------------------------------------------


def test_room_views_reads_the_whole_view() -> None:
    view = VIEWS["LIVING-ROOM-WHOLE-EVENING"]
    day = VIEWS["LIVING-ROOM-WHOLE-DAY"]
    assert isinstance(view, RoomView)
    assert (view.room, view.view, view.light, view.distance) == ("living_room", "whole", "evening", "far")
    assert view.paint_zones[0] == RoomZone("sofa", "Op de bank", (0.31, 0.13, 0.69, 0.66), "on the sage-green sofa")
    assert [spot.key for spot in view.spots] == ["frame_on_cabinet", "toy_basket", "pet_basket"]
    # Avond en dag zijn dezelfde kamer: alleen de sleutel, de stand, de naam en één Engelse zin verschillen.
    assert (view.paint_zones, view.spots, view.fixed) == (day.paint_zones, day.spots, day.fixed)
    assert view.description.startswith(day.description) and "warm lamplight" in view.description
    # Wie het antwoord aanpast, verandert de standaard of een volgende aanroep niet.
    first = room_views(ROOMS)
    first.clear()
    assert room_views(ROOMS) == VIEWS


def _view(data: dict, room: int = 0, view: int = 0) -> dict:
    return data["rooms"][room]["views"][view]


BROKEN = {
    "geen huis": (lambda d: d.pop("house"), "mist 'house'"),
    "geen kamers": (lambda d: d.pop("rooms"), "mist 'rooms'"),
    "geen echte kamer": (lambda d: d.update(rooms=d["rooms"][-1:]), "geen enkele echte kamer"),
    "zonder kamer ontbreekt": (lambda d: d["rooms"].pop(), "zonder kamer"),
    "kamer dubbel": (lambda d: d["rooms"].insert(1, d["rooms"][1]), "kamer 'kitchen' staat er twee keer in"),
    "kijkhoek dubbel": (
        lambda d: d["rooms"][1]["views"].append(_view(d, 1)),
        "kijkhoek kitchen/counter staat er twee keer in",
    ),
    "kamer met een vreemde sleutel": (lambda d: d["rooms"][1].update(key="Keuken 2"), "kleine letters"),
    "kijkhoek met een vreemde sleutel": (lambda d: _view(d, 1).update(key="aan-recht"), "kleine letters"),
    "sleutel dubbel": (lambda d: _view(d, 1)["plate_key"].update(day="KITCHEN-TABLE-DAY"), "staat er twee keer in"),
    "sleutel met een andere vorm": (lambda d: _view(d, 1)["plate_key"].update(day="kitchen"), "verkeerde vorm"),
    "grens ontbreekt": (lambda d: d["limits"].pop("max_same_view_in_a_row"), "mist 'max_same_view_in_a_row'"),
    "grens is waar/onwaar": (lambda d: d["limits"].update(max_rooms_per_book=True), "mist 'max_rooms_per_book'"),
    "grens nul": (lambda d: d["limits"].update(max_rooms_per_book=0), "te klein"),
    "regel laat de tekst los": (lambda d: d["zone_rules"].update(min_left=0.2), "lege zone links"),
    "vlak in de lege zone": (lambda d: _view(d)["paint_zones"][0].update(box=[0.30, 0.2, 0.6, 0.6]), "lege zone links"),
    "vlak bij de rand": (lambda d: _view(d)["spots"][0].update(box=[0.7, 0.2, 0.97, 0.6]), "te dicht bij de rand"),
    "vlak buiten de plaat": (lambda d: _view(d)["paint_zones"][0].update(box=[0.4, 0.2, 1.2, 0.6]), "buiten de plaat"),
    "vlak omgedraaid": (lambda d: _view(d)["paint_zones"][0].update(box=[0.6, 0.2, 0.4, 0.6]), "kleiner zijn dan rechts"),
    "vlak zonder breedte": (lambda d: _view(d)["paint_zones"][0].update(box=[0.5, 0.2, 0.5, 0.6]), "kleiner zijn dan rechts"),
    "vlak zonder hoogte": (lambda d: _view(d)["paint_zones"][0].update(box=[0.4, 0.6, 0.5, 0.6]), "kleiner dan onder"),
    "vlak met een reuzengetal": (lambda d: _view(d)["paint_zones"][0].update(box=[0.4, 0.2, 10**400, 0.6]), "gewone getallen"),
    "vlak met NaN": (lambda d: _view(d)["paint_zones"][0].update(box=[0.4, float("nan"), 0.6, 0.6]), "gewone getallen"),
    "vlak met True": (lambda d: _view(d)["paint_zones"][0].update(box=[0.4, 0.2, True, 0.6]), "gewone getallen"),
    "vlak met drie getallen": (lambda d: _view(d)["paint_zones"][0].update(box=[0.4, 0.2, 0.6]), "vier getallen"),
    "vlak dubbel": (lambda d: _view(d)["paint_zones"].append(_view(d)["paint_zones"][0]), "twee keer hetzelfde vlak"),
    "geen vlak": (lambda d: _view(d).update(paint_zones=[]), "waar twee mensen passen"),
    "alleen plek voor een kind": (lambda d: [z.update(fits="child") for z in _view(d)["paint_zones"]], "twee mensen passen"),
    "onbekende maat": (lambda d: _view(d)["paint_zones"][-1].update(fits="everyone"), "onbekende maat bij 'fits'"),
    "vlak zonder Engelse woorden": (lambda d: _view(d)["paint_zones"][0].update(words=" "), "is leeg"),
    "avond zonder plaat": (lambda d: _view(d, 1).update(lights=["day", "evening"]), "voor precies elke stand"),
    "plaat zonder avond": (lambda d: _view(d, 0).update(lights=["day"]), "voor precies elke stand"),
    "alleen avond": (lambda d: _view(d, 0).update(lights=["evening"]), "eerst 'day' noemen"),
    "onbekende stand": (lambda d: _view(d, 0).update(lights=["day", "night"]), "eerst 'day' noemen"),
    "avond zonder kamer": (
        lambda d: _view(d, 5).update(lights=["day", "evening"], plate_key={"day": "NONE-A", "evening": "NONE-B"}),
        "alleen overdag",
    ),
    "onbekende afstand": (lambda d: _view(d).update(distance="medium"), "onbekende afstand"),
    "opgemeten is tekst": (lambda d: _view(d).update(measured="nee"), "mist 'measured'"),
    "geen beschrijving": (lambda d: _view(d).update(description=""), "is leeg"),
    "half teken": (lambda d: _view(d).update(label="bank \ud800"), "tekens die niet kunnen"),
    "regel in vastligt": (lambda d: d["rooms"][0]["fixed"].append(3), "lijst met gewone regels"),
    "geen woorden voor de avond": (lambda d: d["light_words"].update(evening=""), "woorden bij stand 'evening'"),
}


@pytest.mark.parametrize("name", list(BROKEN))
def test_broken_standard_is_refused(name: str) -> None:
    damage, message = BROKEN[name]
    data = copy.deepcopy(dict(ROOMS.data))
    damage(data)
    broken = Standard("rooms", "0.1", "provisional", "proef", data, "0" * 64)
    for use in (room_views, lambda s: choose_views([wish(1)], s), lambda s: view_problems([], s)):
        with pytest.raises(ValidationError, match=re.escape(message)) as caught:
            use(broken)
        assert str(caught.value).startswith("Standaard rooms@0.1 klopt niet:")
        str(caught.value).encode("utf-8")  # geen half teken in de melding


def test_another_standard_is_refused() -> None:
    with pytest.raises(ValidationError, match="niet de standaard met de kamers"):
        room_views(standards.load("page_plan"))
    with pytest.raises(ValidationError, match="Hier hoort de standaard met de kamers"):
        room_views(ROOMS.data)  # type: ignore[arg-type]


# ----------------------------------------------------------------------------
# De keuze: grenzen, volgorde en redenen
# ----------------------------------------------------------------------------


def within_limits(views: list[RoomView], rooms: int = 2, without: int = 3, row: int = 3) -> bool:
    """De drie grenzen, hier opnieuw en zo simpel mogelijk uitgeschreven."""
    return (
        len({view.room for view in views if view.room != "none"}) <= rooms
        and sum(view.room == "none" for view in views) <= without
        and all(len(list(group)) <= row for _, group in itertools.groupby(views, key=lambda v: (v.room, v.view)))
    )


def preference(wishes: list[ViewWish], views: tuple[RoomView, ...]) -> tuple:
    """De acht regels bovenaan ``engine/rooms.py``, één voor één; lager is beter."""
    pairs = list(zip(wishes, views, strict=True))
    order = list(VIEWS)
    return (
        sum(v.room == "none" and not (w.room == "none" or (w.room == "" and w.view == "paper")) for w, v in pairs),
        -sum(w.view != "" and w.view == v.view for w, v in pairs),
        -sum(w.light != "" and w.light == v.light for w, v in pairs),
        -sum(w.distance != "" and w.distance == v.distance for w, v in pairs),
        sum(v.room == "none" for v in views),
        len({v.room for v in views} - {"none"}),
        sum((a.room, a.view) == (b.room, b.view) for a, b in itertools.pairwise(views)),
        [order.index(v.plate_key) for v in views],
    )


def try_everything(wishes: list[ViewWish], available: set[str] | None, **limits: int) -> list[str] | None:
    """Alle rijen kijkhoeken die mogen, en daarvan de beste; ``None`` als er geen enkele mag."""
    present = [v for v in VIEWS.values() if available is None or v.room == "none" or v.plate_key in available]
    options = [[v for v in present if w.room in ("", v.room)] for w in wishes]
    allowed = (views for views in itertools.product(*options) if within_limits(list(views), **limits))
    best = min(allowed, key=lambda views: preference(wishes, views), default=None)
    return None if best is None else [view.plate_key for view in best]


def random_wishes(rng: random.Random, count: int, rooms: list[str], *, own_room: float = 0.6) -> list[ViewWish]:
    """Wensen die kloppen: hooguit deze kamers, en een kijkhoek die in de gevraagde kamer bestaat."""
    wishes = []
    for spread in range(1, count + 1):
        room = rng.choice([*rooms, NO_ROOM]) if rng.random() < own_room else ""
        views = sorted({v.view for v in VIEWS.values() if room in ("", v.room)})
        wishes.append(ViewWish(
            spread, room, rng.choice(views) if rng.random() < 0.5 else "",
            rng.choice(("", "", "far", "close")), rng.choice(("day", "day", "", "evening")),
        ))
    return wishes


def check_plan(wishes: list[ViewWish], plan: ViewPlan, available: set[str] | None) -> None:
    """Alles wat voor elke keuze moet gelden, behalve dat het de beste is."""
    assert plan.problems == ()
    views = [VIEWS[key] for key in keys(plan)]
    assert [choice.spread for choice in plan.choices] == [w.spread for w in wishes]
    assert within_limits(views)
    assert view_problems(keys(plan), ROOMS, available=available) == []
    for asked, choice, view in zip(wishes, plan.choices, views, strict=True):
        assert asked.room in ("", view.room), "een gevraagde kamer wordt nooit stilletjes een andere"
        assert available is None or view.room == NO_ROOM or view.plate_key in available
        away = sum((bool(asked.view) and asked.view != view.view, bool(asked.light) and asked.light != view.light,
                    bool(asked.distance) and asked.distance != view.distance))
        assert choice.reason.count("Gevraagd: ") == away, (asked, choice)
        assert bool(choice.reason) == bool(away)
        assert not re.search(r"want\s*\.|\s{2,}|_|\bNone\b", choice.reason), choice.reason  # af, en zonder codewoorden


def test_choose_views_keeps_every_limit() -> None:
    rng = random.Random(20261226)
    solved = 0
    for _ in range(300):
        available = None if rng.random() < 0.3 else set(rng.sample(list(VIEWS), rng.randint(0, len(VIEWS))))
        real = [room for room in dict.fromkeys(v.room for v in VIEWS.values()) if room != NO_ROOM]
        wishes = random_wishes(rng, rng.randint(0, 12), rng.sample(real, rng.randint(1, 2)))
        plan = choose_views(wishes, ROOMS, available=available)
        assert plan == choose_views(list(wishes), ROOMS, available=available)  # dezelfde vraag, hetzelfde antwoord
        if plan.problems:
            assert plan.choices == () and all(problem.strip() for problem in plan.problems)
        else:
            solved += 1
            check_plan(wishes, plan, available)
    assert solved > 150  # de test gaat vooral over boeken die kunnen


def test_choose_views_is_exact() -> None:
    """Vergeleken met alle mogelijkheden uitproberen, volgens de acht regels bovenaan de module."""
    rng = random.Random(5)
    impossible = 0
    for number in range(170):
        limits = {} if number % 3 else {"max_rooms_per_book": 1, "max_plates_without_room": 1, "max_same_view_in_a_row": 2}
        available = set(rng.sample([key for key in VIEWS if key != "NONE-PAPER-DAY"], rng.randint(0, 5)))
        rooms = sorted({VIEWS[key].room for key in available}) or ["garden"]
        rng.shuffle(rooms)
        wishes = random_wishes(rng, rng.randint(1, 4), rooms[:1 if limits else 2], own_room=0.4)
        plan = choose_views(wishes, changed(**limits), available=available)
        best = try_everything(wishes, available, **({"rooms": 1, "without": 1, "row": 2} if limits else {}))
        assert (keys(plan) or None) == best, (wishes, sorted(available), limits, plan)
        assert bool(plan.problems) == (best is None)
        impossible += best is None
    assert 5 < impossible < 100
    # En een paar keer met het hele huis.
    for wishes in (
        [wish(1), wish(2, light="evening"), wish(3, distance="close")],
        [wish(1, view="whole"), wish(2, view="table"), wish(3, view="grass_close")],
        [wish(1, "garden"), wish(2, light="evening"), wish(3, view="counter", light="evening")],
        [wish(1, "none"), wish(2, view="paper", light="evening"), wish(3, distance="far")],
    ):
        assert keys(choose_views(wishes, ROOMS)) == try_everything(wishes, None)


def test_the_written_order_of_preference() -> None:
    """Elke regel van de volgorde één keer apart, met een boek waarin twee regels botsen."""
    def chosen(*wishes: ViewWish, available: set[str] | None = None) -> list[str]:
        return keys(choose_views(wishes, ROOMS, available=available))

    # 1 gaat voor 4: niemand vroeg om papier, dus liever een kamer van ver dan papier van dichtbij.
    assert chosen(wish(1, distance="close"), available={"GARDEN-WHOLE-DAY"}) == ["GARDEN-WHOLE-DAY"]
    # 2 gaat voor 3: de gevraagde kijkhoek blijft, ook als die er alleen overdag is.
    assert chosen(wish(1, "living_room", "sofa_front", light="evening")) == ["LIVING-ROOM-SOFA-FRONT-DAY"]
    # 3 gaat voor 4: een vrije kijkhoek met ‘avond’ en ‘dichtbij’ wordt de avondversie, van ver.
    assert chosen(wish(1, distance="close", light="evening")) == ["LIVING-ROOM-WHOLE-EVENING"]
    # 4 gaat voor 6: een tweede kamer mag, als dat een gevraagde afstand oplevert.
    assert chosen(wish(1, "garden"), wish(2, distance="close"),
                  available={"GARDEN-WHOLE-DAY", "KITCHEN-TABLE-DAY"}) == ["GARDEN-WHOLE-DAY", "KITCHEN-TABLE-DAY"]
    # 1 gaat voor 6: vier keer dezelfde kijkhoek mag niet, en dan liever een tweede kamer dan papier waar niemand om vroeg.
    assert chosen(*(wish(n) for n in range(1, 5)), available={"GARDEN-WHOLE-DAY", "KITCHEN-TABLE-DAY"}) == [
        "KITCHEN-TABLE-DAY", "GARDEN-WHOLE-DAY", "KITCHEN-TABLE-DAY", "GARDEN-WHOLE-DAY"
    ]
    # 6 gaat voor 7: een vrije plaat komt in de kamer die er al is, ook al staat daar dan twee keer dezelfde kijkhoek.
    assert chosen(wish(1, "garden"), wish(2), available={"GARDEN-WHOLE-DAY", "KITCHEN-TABLE-DAY"}) == [
        "GARDEN-WHOLE-DAY", "GARDEN-WHOLE-DAY"
    ]
    # 7 gaat voor 8: liever twee verschillende kijkhoeken dan twee keer de eerste uit de lijst.
    assert chosen(wish(1), wish(2)) == ["LIVING-ROOM-WHOLE-DAY", "LIVING-ROOM-SOFA-FRONT-DAY"]
    # 8: bij een gelijke stand wint de kamerplaat die eerder in de standaard staat.
    assert chosen(wish(1)) == ["LIVING-ROOM-WHOLE-DAY"]
    assert chosen(wish(1, distance="close")) == ["LIVING-ROOM-SOFA-FRONT-DAY"]
    assert chosen(wish(1, light="")) == ["LIVING-ROOM-WHOLE-DAY"]  # ook de stand mag vrij zijn


def test_a_free_plate_joins_a_room_of_the_book() -> None:
    plan = choose_views([wish(1), wish(2, "kitchen"), wish(3), wish(4, "garden"), wish(5)], ROOMS)
    assert {VIEWS[key].room for key in keys(plan)} == {"kitchen", "garden"}
    assert all(choice.reason == "" for choice in plan.choices)  # vrij is geen afwijking


def test_deviation_has_a_reason() -> None:
    def reason(*wishes: ViewWish, plate: int = 0, available: set[str] | None = None) -> str:
        return choose_views(wishes, ROOMS, available=available).choices[plate].reason

    # Geen afwijking, geen reden.
    assert reason(wish(1, "kitchen", "table", "close")) == ""
    # De grens van drie keer achter elkaar.
    row = [wish(n, "living_room", "rug_close") for n in range(1, 5)]
    plan = choose_views(row, ROOMS)
    away = [choice for choice in plan.choices if choice.reason]
    assert [choice.plate_key for choice in away] == ["LIVING-ROOM-WHOLE-DAY"]
    assert away[0].reason == (
        "Gevraagd: kleed dichtbij. Gekozen: hele kamer, want dezelfde kijkhoek mag hooguit 3 platen achter elkaar."
    )
    # Een kamerplaat die er nog niet is, met haar naam.
    assert reason(wish(1, "living_room", "rug_close"), available={"LIVING-ROOM-WHOLE-DAY"}) == (
        "Gevraagd: kleed dichtbij. Gekozen: hele kamer, want de kamerplaat ‘Woonkamer, kleed dichtbij’ is er nog niet."
    )
    assert "de 6 kamerplaten die daarbij passen, zijn er nog niet" in reason(
        wish(1, distance="close"), available={"GARDEN-WHOLE-DAY"})
    # De avond bestaat niet van elke kijkhoek, niet in elke kamer en niet zonder kamer.
    assert reason(wish(1, "living_room", "sofa_front", light="evening")) == (
        "Gevraagd: avond. Gekozen: overdag, want van ‘bank van voren’ is er geen avondversie."
    )
    assert reason(wish(1, "kitchen", light="evening")) == (
        "Gevraagd: avond. Gekozen: overdag, want voor ‘keuken’ is er geen avondversie."
    )
    assert reason(wish(1, "none", distance="far", light="evening")) == (
        "Gevraagd: avond. Gekozen: overdag, want zonder kamer is er geen avondversie. "
        "Gevraagd: ver. Gekozen: dichtbij, want zonder kamer is het altijd dichtbij."
    )
    # De avondversie zelf ontbreekt nog, of alleen de avondversie is er.
    assert "de kamerplaat ‘Woonkamer, hele kamer, avond’ is er nog niet" in reason(
        wish(1, "living_room", light="evening"), available={"LIVING-ROOM-WHOLE-DAY"})
    assert reason(wish(1, "living_room", "whole"), available={"LIVING-ROOM-WHOLE-EVENING"}) == (
        "Gevraagd: overdag. Gekozen: avond, want de kamerplaat ‘Woonkamer, hele kamer’ is er nog niet."
    )
    # Een wens die zichzelf tegenspreekt: de kijkhoek gaat voor de afstand.
    assert reason(wish(1, "living_room", "whole", "close")) == (
        "Gevraagd: dichtbij. Gekozen: ver, want ‘hele kamer’ is altijd ver."
    )
    assert "de avondversie is er alleen van ver" in reason(wish(1, distance="close", light="evening"))
    # De grens van twee kamers en die van drie platen zonder kamer.
    assert "een boek heeft hooguit 2 kamers" in reason(
        wish(1, "garden"), wish(2, "kitchen"), wish(3, view="bed_close"), plate=2)
    paper = [wish(n, "none") for n in (1, 3, 5)] + [wish(2, "garden"), wish(6, "garden"), wish(8, view="paper")]
    assert reason(*paper, plate=5) == (
        # na ‘hele tuin’ op plaat 6 wint hier de andere kijkhoek van de tuin
        "Gevraagd: alleen mensen op crème papier. Gekozen: gras dichtbij, want hooguit 3 platen mogen zonder kamer."
    )


def test_impossible_book_gives_problems() -> None:
    def problems(*wishes: ViewWish, available: set[str] | None = None) -> tuple[str, ...]:
        plan = choose_views(wishes, ROOMS, available=available)
        assert plan.choices == () and plan.problems
        return plan.problems

    # Meer dan twee kamers en meer dan drie platen zonder kamer, met de nummers van de platen.
    assert problems(wish(1, "garden"), wish(2, "kitchen"), wish(4, "living_room"), wish(7, "garden")) == (
        "Een boek heeft hooguit 2 kamers. Hier zijn er 3 gevraagd: tuin (plaat 1 en 7), keuken (plaat 2) en "
        "woonkamer (plaat 4).",
    )
    assert problems(*(wish(n, "none") for n in (1, 2, 5, 6))) == (
        "Hooguit 3 platen mogen zonder kamer. Hier zijn het er 4: plaat 1, 2, 5 en 6.",
    )
    # Een gevraagde kamer waarvan er nog geen enkele kamerplaat is.
    assert problems(wish(2, "garden"), wish(3, "kitchen"), wish(5, "garden"), available={"KITCHEN-TABLE-DAY"}) == (
        "Plaat 2 en 5: van ‘tuin’ is er nog geen kamerplaat.",
    )
    # Vier keer achter elkaar een kamer met maar één kijkhoek.
    (row,) = problems(*(wish(n, "garden") for n in range(3, 7)), available={"GARDEN-WHOLE-DAY"})
    assert row.startswith("Plaat 3, 4, 5 en 6: 4 keer achter elkaar ‘tuin’") and "‘hele tuin’" in row
    # Er is nog niets, en het boek is te lang voor alleen papier.
    assert problems(*(wish(n) for n in range(1, 9)), available=set()) == (
        "Er is nog geen enkele kamerplaat. Hooguit 3 platen mogen zonder kamer; dit boek heeft 8 platen.",
    )
    # Elke wens kan apart, maar samen loopt het vast: het nummer van de plaat staat erbij.
    (stuck,) = problems(*(wish(n) for n in range(1, 17)), available={"KITCHEN-TABLE-DAY"})
    assert stuck.startswith("Plaat 16: hier loopt het vast.")
    # Onbekende woorden: alles in één keer gemeld, met de keuzes erbij en zonder rare tekens in de melding.
    unknown = problems(wish(1, "attic"), wish(2, "garden", "table"), wish(3, view="roof"),
                       wish(4, light="midnight", distance="medium"), wish(5, "\ud800\x00" + "x" * 500))
    assert len(unknown) == 6
    assert "‘attic’ is er niet in het huis" in unknown[0] and "garden (tuin)" in unknown[0]
    assert "‘table’ is er niet bij ‘tuin’" in unknown[1] and "whole (hele tuin)" in unknown[1]
    assert "‘roof’ is er niet" in unknown[2] and "whole (hele kamer of hele tuin)" in unknown[2]
    assert "‘midnight’" in unknown[3] and "‘medium’" in unknown[4]
    assert all(len(problem) < 400 and problem.encode("utf-8") and problem.isprintable() for problem in unknown)


def test_available_plates_only() -> None:
    wishes = [wish(n, view="whole") for n in range(1, 9)]
    some = {"GARDEN-WHOLE-DAY", "KITCHEN-TABLE-DAY", "ATTIC-WHOLE-DAY"}  # een kamerplaat die dit huis niet kent, telt niet
    plan = choose_views(wishes, ROOMS, available=some)
    check_plan(wishes, plan, some)
    assert set(keys(plan)) == {"GARDEN-WHOLE-DAY", "KITCHEN-TABLE-DAY"}
    # None = alles bestaat (mock). Papier is er altijd, ook als er verder niets is.
    assert choose_views(wishes, ROOMS) == choose_views(wishes, ROOMS, available=set(VIEWS))
    assert keys(choose_views([wish(1), wish(2, "none")], ROOMS, available=())) == ["NONE-PAPER-DAY"] * 2
    # Zoals de kern ze geeft: een overzicht met de sleutel als ingang.
    assert choose_views(wishes, ROOMS, available=dict.fromkeys(some)) == plan
    for wrong in ("GARDEN-WHOLE-DAY", b"GARDEN", 3, [3], [None], iter(some)):
        with pytest.raises(ValidationError, match="amerplaat|amerplaten"):
            choose_views(wishes, ROOMS, available=wrong)  # type: ignore[arg-type]
        with pytest.raises(ValidationError):
            view_problems([], ROOMS, available=wrong)  # type: ignore[arg-type]


def test_view_problems() -> None:
    good = ["LIVING-ROOM-WHOLE-DAY"] * 3 + ["NONE-PAPER-DAY"] + ["LIVING-ROOM-WHOLE-DAY"] * 3 + ["KITCHEN-TABLE-DAY"]
    assert view_problems(good, ROOMS) == [] and view_problems([], ROOMS) == [] and view_problems(tuple(good), ROOMS) == []
    # Vier keer achter elkaar; de avond telt als dezelfde kijkhoek.
    row = ["GARDEN-WHOLE-DAY", *["LIVING-ROOM-WHOLE-DAY", "LIVING-ROOM-WHOLE-EVENING"] * 2]
    assert view_problems(row, ROOMS) == [
        "Plaat 2, 3, 4 en 5: 4 keer achter elkaar dezelfde kijkhoek (‘Woonkamer, hele kamer’); dat mag hooguit 3 keer."
    ]
    assert view_problems(["GARDEN-WHOLE-DAY", "KITCHEN-TABLE-DAY", "CHILD-ROOM-WHOLE-DAY"], ROOMS) == [
        "Een boek heeft hooguit 2 kamers. Hier zijn er 3 gebruikt: tuin (plaat 1), keuken (plaat 2) en "
        "kinderkamer (plaat 3)."
    ]
    paper = ["NONE-PAPER-DAY", "GARDEN-WHOLE-DAY", "NONE-PAPER-DAY", "NONE-PAPER-DAY", "GARDEN-WHOLE-DAY", "NONE-PAPER-DAY"]
    assert view_problems(paper, ROOMS) == [
        "Hooguit 3 platen mogen zonder kamer. Hier zijn het er 4: plaat 1, 3, 4 en 6."
    ]
    # Onbekend, en bekend maar er nog niet.
    found = view_problems(["ATTIC-WHOLE-DAY", "GARDEN-WHOLE-DAY", "NONE-PAPER-DAY", "\udfff"], ROOMS, available=[])
    assert found == [
        "Plaat 1: kamerplaat ‘ATTIC-WHOLE-DAY’ hoort niet bij het huis.",
        "Plaat 2: de kamerplaat ‘Tuin, hele tuin’ is er nog niet.",
        "Plaat 4: kamerplaat ‘?’ hoort niet bij het huis.",
    ]
    # Een onbekende plaat tussen twee dezelfde telt niet stilletjes mee als dezelfde.
    assert len(view_problems(["GARDEN-WHOLE-DAY"] * 3 + ["X-Y"] + ["GARDEN-WHOLE-DAY"] * 3, ROOMS)) == 1
    for wrong in ("GARDEN-WHOLE-DAY", 3, [3], [ViewChoice(1, "GARDEN-WHOLE-DAY")], {"GARDEN-WHOLE-DAY"}):
        with pytest.raises(ValidationError):
            view_problems(wrong, ROOMS)  # type: ignore[arg-type]


def test_wishes_with_a_wrong_shape_are_refused() -> None:
    for wrong, message in (
        ("woonkamer", "als een lijst"),
        (wish(1), "als een lijst"),
        ([("living_room",)], "moet een ViewWish zijn"),
        ([wish(True)], "heel getal boven 0"),  # type: ignore[arg-type]
        ([wish(0)], "heel getal boven 0"),
        ([wish(1.0)], "heel getal boven 0"),  # type: ignore[arg-type]
        ([wish(1), wish(2), wish(1)], "Plaat 1 staat twee keer"),
        ([ViewWish(1, None)], "moeten tekst zijn"),  # type: ignore[arg-type]
        ([ViewWish(1, light=None)], "moeten tekst zijn"),  # type: ignore[arg-type]
    ):
        with pytest.raises(ValidationError, match=message):
            choose_views(wrong, ROOMS)  # type: ignore[arg-type]


def test_order_of_the_wishes_does_not_matter() -> None:
    wishes = [wish(1, "garden"), wish(2, "garden", "whole"), wish(3, "garden", "whole"), wish(4, "garden", "whole"),
              wish(5, "garden", "whole"), wish(9, light="evening")]
    plan = choose_views(wishes, ROOMS)
    assert [choice.spread for choice in plan.choices] == [1, 2, 3, 4, 5, 9]
    for shuffled in itertools.islice(itertools.permutations(wishes), 0, 720, 97):
        assert choose_views(shuffled, ROOMS) == plan
    assert choose_views([], ROOMS) == ViewPlan((), ())


def test_choice_is_the_same_in_another_process() -> None:
    """Dezelfde keuze met een andere PYTHONHASHSEED: nergens telt de toevallige volgorde van een verzameling."""
    code = (
        "from kinderboek.engine import standards\n"
        "from kinderboek.engine.rooms import ViewWish as W, choose_views, view_problems\n"
        "s = standards.load('rooms', '0.1')\n"
        "print(choose_views([W(1), W(2, 'kitchen', light='evening'), W(3, view='whole'), W(4, distance='close'), W(5, 'none')], s))\n"
        "print(choose_views([W(1, 'garden'), W(2, 'kitchen'), W(3, 'child_room'), W(4, 'hall_nursery')], s, available={'KITCHEN-TABLE-DAY'}))\n"
    )
    outputs = {
        subprocess.run([sys.executable, "-c", code], env={**os.environ, "PYTHONHASHSEED": seed}, capture_output=True,
                       check=True, timeout=60).stdout
        for seed in ("1", "2", "77")
    }
    assert len(outputs) == 1 and b"KITCHEN" in outputs.pop()


def test_choice_is_fast_enough() -> None:
    # Ontwerp: 8 platen in milliseconden, 40 platen binnen een seconde (hier ruim gemeten in rekentijd).
    for count, seconds in ((8, 0.25), (40, 1.0)):
        started = time.process_time()
        plan = choose_views([wish(n) for n in range(1, count + 1)], ROOMS)
        assert time.process_time() - started < seconds
        assert len(plan.choices) == count
