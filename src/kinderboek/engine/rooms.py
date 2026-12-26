"""Het vaste huis: de kijkhoeken uit ``rooms@0.1`` en de keuze per plaat (Standaard V2 deel 3; ontwerp §17.6).

De AI verzint nooit een kamer. Elke kamer bestaat als vaste plaat, en de code kiest per verhaalplaat welke plaat eronder
ligt. Deze module kent geen project, geen database en geen aanbieder; ze leest alleen de standaard die ze meekrijgt.

- ``room_views(standaard)`` leest de standaard, controleert hem en geeft per kamerplaat een ``RoomView``: het schildervlak,
  de vaste plekken, de Engelse beschrijving en wat er vastligt. Een standaard die niet klopt, wordt geweigerd.
- ``choose_views(wensen, standaard)`` kiest voor elke plaat een kijkhoek. Dezelfde invoer geeft altijd dezelfde keuze.
- ``view_problems(plaatsleutels, standaard)`` kijkt een lijst na die al klaar is, tegen dezelfde grenzen.

Woorden: een **kijkhoek** is een blik in een kamer (``living_room``/``whole``); de **stand** is overdag of avond; samen
wijzen ze één kamerplaat aan (``LIVING-ROOM-WHOLE-EVENING``). De kamer ``none`` betekent: zonder kamer, effen papier.

Afspraken over de keuze
-----------------------
**De grenzen** (uit de standaard, ``limits``) worden nooit overschreden:

- hooguit 2 kamers per boek (``none`` telt niet als kamer);
- hooguit 3 platen zonder kamer;
- dezelfde kijkhoek hooguit 3 platen achter elkaar. Overdag en avond zijn dan dezelfde kijkhoek. ‘Achter elkaar’ gaat over
  de platen in de volgorde van hun nummer.

**Een gevraagde kamer staat vast.** Er komt nooit stilletjes een andere kamer. Kan het niet, dan komt er een probleem terug
(Nederlands, met de nummers van de platen) en **geen enkele keuze**: een half boek helpt niemand. Een mens of de
verhaalkaart lost het op.

**Een lege kamer in de wens is vrij.** Een plaat zonder kamer komt er dan alleen als er niets anders past.

**Van alles wat mag, wint de beste.** ‘Beste’ is, in deze volgorde (een volgende regel telt pas bij een gelijke stand):

1. zo min mogelijk platen zonder kamer die niemand vroeg. Gevraagd is: kamer ``none``, of een vrije kamer met de kijkhoek van
   ``none`` (``paper``);
2. zo veel mogelijk gevraagde kijkhoeken;
3. zo veel mogelijk gevraagde standen (overdag of avond);
4. zo veel mogelijk gevraagde afstanden (dichtbij of ver);
5. zo min mogelijk platen zonder kamer;
6. zo min mogelijk kamers;
7. zo min mogelijk platen met dezelfde kijkhoek als de plaat ervoor;
8. de volgorde van de standaard: bij de eerste plaat waar twee mogelijkheden verschillen, wint de kamerplaat die daar het
   eerst in staat.

``tests/test_rooms.py`` vergelijkt dit met alle mogelijkheden uitproberen.

**Elke afwijking heeft een reden** (``ViewChoice.reason``): een andere kijkhoek, stand of afstand dan gevraagd. Zonder
afwijking blijft de reden leeg, ook als een vrije plaat zonder kamer komt: daar was niets over gevraagd.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Any

from ..core.errors import ValidationError
from .standards import Standard

#: De ‘kamer’ die geen kamer is: mensen en spullen op effen papier.
NO_ROOM = "none"
#: Links hiervan komt nooit iets te staan: daar komt de tekst (Standaard V2 deel 2, 30 % van de dubbele pagina).
QUIET_ZONE = 0.30

_DAY, _EVENING = "day", "evening"
_LIGHTS = (_DAY, _EVENING)
_DISTANCES = ("far", "close")
_FITS = ("child", "two_people")
_LIMITS = (
    "max_rooms_per_book",
    "max_plates_without_room",
    "max_same_view_in_a_row",
    "max_figures_per_plate",
    "max_story_objects_per_book",
)
_WORD = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")
_PLATE_KEY = re.compile(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+")
#: Zoveel kamerplaten die er nog niet zijn, noemt een reden hooguit bij naam.
_MOST_NAMED = 3


@dataclass(frozen=True)
class RoomZone:
    """Een vlak of vaste plek, als deel van de plaat."""

    key: str
    label: str  # Nederlands
    box: tuple[float, float, float, float]  # links, boven, rechts, onder (0..1)
    words: str = ""  # Engels, voor de beeldopdracht


@dataclass(frozen=True)
class RoomView:
    """Eén kijkhoek met één stand, uit ``rooms@0.1``."""

    plate_key: str
    room: str
    view: str
    light: str
    distance: str  # "far" | "close"
    label: str  # Nederlands, bijvoorbeeld "Woonkamer, hele kamer, avond"
    paint_zones: tuple[RoomZone, ...]
    spots: tuple[RoomZone, ...]
    description: str  # Engels, voor de beeldopdracht
    fixed: tuple[str, ...]  # wat vastligt (Nederlands, voor de controles)
    measured: bool


@dataclass(frozen=True)
class ViewWish:
    """Wat de verhaalkaart voor één plaat vraagt; "" = geen voorkeur."""

    spread: int
    room: str = ""
    view: str = ""
    distance: str = ""
    light: str = "day"


@dataclass(frozen=True)
class ViewChoice:
    """De gekozen kamerplaat van één plaat."""

    spread: int
    plate_key: str
    reason: str = ""  # Nederlands; alleen als de keuze afwijkt van de wens


@dataclass(frozen=True)
class ViewPlan:
    """De keuze voor een heel boek, op volgorde van de platen. Met problemen zijn er geen keuzes."""

    choices: tuple[ViewChoice, ...]
    problems: tuple[str, ...]  # Nederlands; niet leeg = zo kan het boek niet


# ----------------------------------------------------------------------------
# De standaard lezen en controleren
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class _House:
    """De standaard, nagekeken en klaar voor gebruik."""

    views: Mapping[str, RoomView]  # plate_key -> kijkhoek, in de volgorde van de standaard
    room_labels: Mapping[str, str]  # "living_room" -> "Woonkamer"
    view_labels: Mapping[tuple[str, str], str]  # ("living_room", "whole") -> "hele kamer"
    light_labels: Mapping[str, str]
    distance_labels: Mapping[str, str]
    max_rooms: int
    max_without_room: int
    max_in_a_row: int


def room_views(rooms: Standard) -> dict[str, RoomView]:
    """Elke kamerplaat uit de standaard ``rooms``: ``plate_key`` -> kijkhoek, ook ``NONE-PAPER-DAY`` (zonder kamer).

    De volgorde is die van de standaard. ``ValidationError`` als de standaard niet klopt, bijvoorbeeld: een vlak dat
    buiten de plaat of in de lege zone links ligt, twee keer dezelfde sleutel, een avondversie die niet in de lijst staat
    of een grens die ontbreekt.
    """
    return dict(_read_house(rooms).views)


def _read_house(rooms: Any) -> _House:
    if not isinstance(rooms, Standard):
        raise ValidationError("Hier hoort de standaard met de kamers (rooms), geladen met engine.standards.")
    if rooms.key != "rooms":
        raise ValidationError(f"Dit is de standaard {_shown(rooms.key)}, niet de standaard met de kamers (rooms).")
    name = f"Standaard rooms@{rooms.version} klopt niet"

    def refuse(what: str) -> ValidationError:
        return ValidationError(f"{name}: {what}.")

    def part(holder: Any, key: str, kind: type | tuple[type, ...], where: str) -> Any:
        value = holder.get(key) if isinstance(holder, Mapping) else None
        if not isinstance(value, kind) or (isinstance(value, bool) and kind is not bool):
            raise refuse(f"{where} mist {key!r} of de waarde heeft de verkeerde vorm")
        return value

    def text(holder: Any, key: str, where: str) -> str:
        value = part(holder, key, str, where)
        if not value.strip() or _unusable(value):
            raise refuse(f"{key!r} bij {where} is leeg of bevat tekens die niet kunnen")
        return value

    def word(holder: Any, key: str, where: str) -> str:
        value = text(holder, key, where)
        if not _WORD.fullmatch(value):
            raise refuse(f"{key!r} bij {where} moet uit kleine letters, cijfers en _ bestaan")
        return value

    data = rooms.data
    text(data, "house", "het huis")
    lights = {key: text(part(data, "lights", Mapping, "het huis"), key, "de standen") for key in _LIGHTS}
    distances = {key: text(part(data, "distances", Mapping, "het huis"), key, "de afstanden") for key in _DISTANCES}
    light_words = part(data, "light_words", Mapping, "het huis")
    limits = {}
    for key in _LIMITS:
        limits[key] = part(part(data, "limits", Mapping, "het huis"), key, int, "de grenzen")
        if limits[key] < (0 if key == "max_plates_without_room" else 1):
            raise refuse(f"grens {key!r} is te klein")
    rules = part(data, "zone_rules", Mapping, "het huis")
    left, top, right, bottom = (
        _number(part(rules, key, (int, float), "de regels voor een vlak"))
        for key in ("min_left", "min_top", "max_right", "max_bottom")
    )
    if box_problem((left, top, right, bottom)) or left < QUIET_ZONE:
        raise refuse(f"de regels voor een vlak laten de lege zone links ({QUIET_ZONE:.0%}) of de rand van de plaat los")

    def zone(value: Any, where: str) -> RoomZone:
        key = word(value, "key", where)
        where = f"{key!r} bij {where}"
        sides = part(value, "box", (list, tuple), where)
        problem = box_problem(sides)
        if problem:
            raise refuse(f"vlak {where}: {problem}")
        box = tuple(float(side) for side in sides)
        if box[0] < left or box[1] < top or box[2] > right or box[3] > bottom:
            raise refuse(f"vlak {where} ligt in de lege zone links of te dicht bij de rand")
        return RoomZone(key, text(value, "label", where), box, text(value, "words", where))

    def zones(view: Any, name: str, where: str) -> tuple[RoomZone, ...]:
        found = tuple(zone(value, where) for value in part(view, name, (list, tuple), where))
        if len({value.key for value in found}) != len(found):
            raise refuse(f"{where} heeft twee keer hetzelfde vlak of dezelfde plek in {name!r}")
        return found

    views: dict[str, RoomView] = {}
    room_labels: dict[str, str] = {}
    view_labels: dict[tuple[str, str], str] = {}
    for room in part(data, "rooms", (list, tuple), "het huis"):
        room_key = word(room, "key", "een kamer")
        where = f"kamer {room_key!r}"
        if room_key in room_labels:
            raise refuse(f"{where} staat er twee keer in")
        room_labels[room_key] = text(room, "label", where)
        text(room, "words", where)
        fixed = tuple(part(room, "fixed", (list, tuple), where))
        if any(not isinstance(line, str) or not line.strip() or _unusable(line) for line in fixed):
            raise refuse(f"wat vastligt in {where} moet een lijst met gewone regels zijn")
        for view in part(room, "views", (list, tuple), where):
            view_key = word(view, "key", f"een kijkhoek van {where}")
            where = f"kijkhoek {room_key}/{view_key}"
            if (room_key, view_key) in view_labels:
                raise refuse(f"{where} staat er twee keer in")
            view_labels[(room_key, view_key)] = text(view, "label", where)
            distance = part(view, "distance", str, where)
            if distance not in distances:
                raise refuse(f"{where} heeft een onbekende afstand")
            paint_zones, spots = zones(view, "paint_zones", where), zones(view, "spots", where)
            fits = [part(value, "fits", str, f"een vlak van {where}") for value in view["paint_zones"]]
            if set(fits) - set(_FITS) or "two_people" not in fits:
                raise refuse(f"{where} heeft geen vlak waar twee mensen passen, of een onbekende maat bij 'fits'")
            description = text(view, "description", where)
            measured = part(view, "measured", bool, where)
            own_lights = part(view, "lights", (list, tuple), where)
            if not own_lights or own_lights[0] != _DAY or list(own_lights) != [key for key in _LIGHTS if key in own_lights]:
                raise refuse(f"{where} moet eerst 'day' noemen en daarna hooguit nog 'evening'")
            plate_keys = part(view, "plate_key", Mapping, where)
            if set(plate_keys) != set(own_lights):
                raise refuse(f"{where} heeft niet voor precies elke stand uit 'lights' een kamerplaat")
            for light in own_lights:
                plate_key = part(plate_keys, light, str, where)
                if not _PLATE_KEY.fullmatch(plate_key):
                    raise refuse(f"{where} heeft een sleutel met een verkeerde vorm")
                if plate_key in views:
                    raise refuse(f"kamerplaat {plate_key!r} staat er twee keer in")
                extra = part(light_words, light, str, "de woorden bij een stand")
                if (light != _DAY and not extra.strip()) or _unusable(extra):
                    raise refuse(f"de woorden bij stand {light!r} ontbreken of bevatten tekens die niet kunnen")
                label = [room_labels[room_key], view_labels[(room_key, view_key)]]
                views[plate_key] = RoomView(
                    plate_key=plate_key,
                    room=room_key,
                    view=view_key,
                    light=light,
                    distance=distance,
                    label=", ".join(label if light == _DAY else [*label, lights[light]]),
                    paint_zones=paint_zones,
                    spots=spots,
                    description=" ".join(filter(None, (description.strip(), extra.strip()))),
                    fixed=fixed,
                    measured=measured,
                )
    if [view.light for view in views.values() if view.room == NO_ROOM] != [_DAY]:
        raise refuse(f"kamer {NO_ROOM!r} (zonder kamer) moet precies één kijkhoek hebben, alleen overdag")
    if len(room_labels) < 2:
        raise refuse("er staat geen enkele echte kamer in")
    return _House(
        views=views,
        room_labels=room_labels,
        view_labels=view_labels,
        light_labels=lights,
        distance_labels=distances,
        max_rooms=limits["max_rooms_per_book"],
        max_without_room=limits["max_plates_without_room"],
        max_in_a_row=limits["max_same_view_in_a_row"],
    )


def box_problem(box: Any) -> str:
    """Wat er mis is met een vlak ``(links, boven, rechts, onder)`` in delen van de plaat; "" = niets."""
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return "een vlak heeft vier getallen: links, boven, rechts en onder"
    sides = [_number(side) for side in box]
    if any(math.isnan(side) for side in sides):
        return "links, boven, rechts en onder moeten gewone getallen zijn"
    if not all(0.0 <= side <= 1.0 for side in sides):
        return "het vlak ligt buiten de plaat (links, boven, rechts en onder gaan van 0 tot 1)"
    if sides[0] >= sides[2] or sides[1] >= sides[3]:
        return "links moet kleiner zijn dan rechts, en boven kleiner dan onder"
    return ""


def _number(value: Any) -> float:
    """``value`` als getal; geen gewoon getal (ook ``True``, oneindig of te groot) geeft NaN."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return math.nan
    try:
        number = float(value)
    except OverflowError:
        return math.nan
    return number if math.isfinite(number) else math.nan


def _unusable(value: str) -> bool:
    """Bevat deze tekst een half teken (bijvoorbeeld '\\ud800') of een stuurteken, zoals een regeleinde?"""
    return any(ord(char) < 32 or 0x7F <= ord(char) < 0xA0 or 0xD800 <= ord(char) < 0xE000 for char in value)


# ----------------------------------------------------------------------------
# De keuze
# ----------------------------------------------------------------------------


def choose_views(
    wishes: Sequence[ViewWish], rooms: Standard, *, available: Collection[str] | None = None
) -> ViewPlan:
    """Kies voor elke plaat een kamerplaat; de beste volgens de volgorde bovenaan deze module.

    ``available`` = de sleutels van de kamerplaten die er zijn; ``None`` = allemaal (mock). Effen papier is er altijd.
    Een sleutel die niet in de standaard staat, doet niet mee.

    De keuzes staan op volgorde van het nummer van de plaat (``spread``), ook als de wensen door elkaar binnenkomen. Kan
    het niet binnen de grenzen, dan zijn er geen keuzes en zegt ``problems`` wat er niet kan. Een onbekende kamer,
    kijkhoek, stand of afstand is ook een probleem. Een wens met een verkeerde vorm (een nummer dat geen heel getal boven 0
    is, twee keer hetzelfde nummer, iets dat geen tekst is) geeft een ``ValidationError``.
    """
    house = _read_house(rooms)
    ordered = _checked_wishes(wishes)
    present = _present(house, available)
    problems = _wish_problems(ordered, house, present)
    if problems:
        return ViewPlan((), tuple(problems))
    chosen, stuck = _best(ordered, house, present)
    if chosen is None:
        return ViewPlan((), (_stuck_problem(ordered, stuck, house, present),))
    return ViewPlan(
        tuple(
            ViewChoice(wish.spread, view.plate_key, _reason(number, ordered, chosen, house, present))
            for number, (wish, view) in enumerate(zip(ordered, chosen, strict=True))
        ),
        (),
    )


def view_problems(
    plate_keys: Sequence[str], rooms: Standard, *, available: Collection[str] | None = None
) -> list[str]:
    """Wat er niet klopt aan een lijst kamerplaten die al gekozen is (Nederlands); ``[]`` = alles past.

    Dezelfde grenzen als ``choose_views``. De lijst staat op volgorde van het boek; ‘plaat 1’ is de eerste.
    """
    house = _read_house(rooms)
    if isinstance(plate_keys, str) or not isinstance(plate_keys, Sequence):
        raise ValidationError("Geef de gekozen kamerplaten als een lijst met sleutels.")
    if any(not isinstance(key, str) for key in plate_keys):
        raise ValidationError("Elke gekozen kamerplaat is een sleutel, bijvoorbeeld LIVING-ROOM-WHOLE-DAY.")
    present = {view.plate_key for view in _present(house, available)}
    problems = []
    for number, key in enumerate(plate_keys, start=1):
        if key not in house.views:
            problems.append(f"Plaat {number}: kamerplaat {_shown(key)} hoort niet bij het huis.")
        elif key not in present:
            problems.append(f"Plaat {number}: de kamerplaat ‘{house.views[key].label}’ is er nog niet.")
    views = [house.views.get(key) for key in plate_keys]
    numbers = range(1, len(views) + 1)

    by_room = _by_room((number, view.room) for number, view in zip(numbers, views, strict=True) if view)
    problems += _count_problems(by_room, house, "gebruikt")
    start = 0
    for end in range(1, len(views) + 1):
        if end < len(views) and views[start] and views[end] and _place(views[end]) == _place(views[start]):
            continue
        if views[start] and end - start > house.max_in_a_row:
            problems.append(
                f"{_plates(numbers[start:end])}: {end - start} keer achter elkaar dezelfde kijkhoek "
                f"(‘{_place_label(views[start], house)}’); dat mag hooguit {house.max_in_a_row} keer."
            )
        start = end
    return problems


def _checked_wishes(wishes: Any) -> list[ViewWish]:
    if isinstance(wishes, str) or not isinstance(wishes, Sequence):
        raise ValidationError("Geef de wensen als een lijst, met één wens (ViewWish) per plaat.")
    for wish in wishes:
        if not isinstance(wish, ViewWish):
            raise ValidationError("Elke wens moet een ViewWish zijn.")
        if isinstance(wish.spread, bool) or not isinstance(wish.spread, int) or wish.spread < 1:
            raise ValidationError("Het nummer van een plaat moet een heel getal boven 0 zijn.")
        if any(not isinstance(value, str) for value in (wish.room, wish.view, wish.distance, wish.light)):
            raise ValidationError(f"Plaat {wish.spread}: kamer, kijkhoek, afstand en stand moeten tekst zijn.")
    ordered = sorted(wishes, key=lambda wish: wish.spread)
    for first, second in zip(ordered, ordered[1:], strict=False):
        if first.spread == second.spread:
            raise ValidationError(f"Plaat {first.spread} staat twee keer in de wensen.")
    return ordered


def _present(house: _House, available: Any) -> list[RoomView]:
    """De kijkhoeken waarvan de kamerplaat er is; zonder kamer kan altijd."""
    if available is None:
        return list(house.views.values())
    if isinstance(available, (str, bytes)) or not isinstance(available, Collection):
        raise ValidationError("Geef de kamerplaten die er zijn als een verzameling sleutels, niet als losse tekst.")
    if any(not isinstance(key, str) for key in available):
        raise ValidationError("Elke kamerplaat die er is, is een sleutel, bijvoorbeeld LIVING-ROOM-WHOLE-DAY.")
    keys = set(available)
    return [view for view in house.views.values() if view.room == NO_ROOM or view.plate_key in keys]


def _place(view: RoomView) -> tuple[str, str]:
    """De kijkhoek zonder de stand: overdag en avond zijn dezelfde kijkhoek."""
    return (view.room, view.view)


def _place_label(view: RoomView, house: _House) -> str:
    return f"{house.room_labels[view.room]}, {house.view_labels[_place(view)]}"


def _by_room(pairs: Iterable[tuple[int, str]]) -> dict[str, list[int]]:
    found: dict[str, list[int]] = {}
    for number, room in pairs:
        found.setdefault(room, []).append(number)
    return found


def _count_problems(by_room: Mapping[str, list[int]], house: _House, verb: str) -> list[str]:
    """Te veel kamers of te veel platen zonder kamer."""
    problems = []
    real = {room: numbers for room, numbers in by_room.items() if room != NO_ROOM}
    if len(real) > house.max_rooms:
        listed = _listed(f"{_lower(house.room_labels[room])} ({_plates(numbers).lower()})" for room, numbers in real.items())
        problems.append(f"Een boek heeft hooguit {house.max_rooms} kamers. Hier zijn er {len(real)} {verb}: {listed}.")
    without = by_room.get(NO_ROOM, [])
    if len(without) > house.max_without_room:
        problems.append(
            f"Hooguit {house.max_without_room} platen mogen zonder kamer. Hier zijn het er {len(without)}: "
            f"{_plates(without).lower()}."
        )
    return problems


def _wish_problems(wishes: list[ViewWish], house: _House, present: list[RoomView]) -> list[str]:
    """Wat er al aan de wensen zelf niet kan, met de nummers van de platen."""
    problems = []
    room_keys, light_keys, distance_keys = house.room_labels, house.light_labels, house.distance_labels
    for wish in wishes:
        where = f"Plaat {wish.spread}"
        if wish.room and wish.room not in room_keys:
            problems.append(f"{where}: kamer {_shown(wish.room)} is er niet in het huis. {_choices(room_keys)}")
        elif wish.view:
            views = _view_names(house, wish.room)
            if wish.view not in views:
                whose = "" if not wish.room else f" bij ‘{_lower(room_keys[wish.room])}’"
                problems.append(f"{where}: kijkhoek {_shown(wish.view)} is er niet{whose}. {_choices(views)}")
        if wish.light and wish.light not in light_keys:
            problems.append(f"{where}: stand {_shown(wish.light)} is er niet. {_choices(light_keys)}")
        if wish.distance and wish.distance not in distance_keys:
            problems.append(f"{where}: afstand {_shown(wish.distance)} is er niet. {_choices(distance_keys)}")
    wished = _by_room((wish.spread, wish.room) for wish in wishes if wish.room in room_keys)
    problems += _count_problems(wished, house, "gevraagd")

    places = {room: sorted({view.view for view in present if view.room == room}) for room in wished}
    for room, numbers in wished.items():
        if not places[room]:
            problems.append(f"{_plates(numbers)}: van ‘{_lower(room_keys[room])}’ is er nog geen kamerplaat.")
    start = 0
    for end in range(1, len(wishes) + 1):
        if end < len(wishes) and wishes[end].room == wishes[start].room:
            continue
        room = wishes[start].room
        # zonder kamer: dat zijn er al hooguit drie, en anders zegt _count_problems het al
        if room != NO_ROOM and len(places.get(room, ())) == 1 and end - start > house.max_in_a_row:
            problems.append(
                f"{_plates([wish.spread for wish in wishes[start:end]])}: {end - start} keer achter elkaar "
                f"‘{_lower(room_keys[room])}’, maar daarvan is er maar één kijkhoek "
                f"(‘{house.view_labels[(room, places[room][0])]}’). Dezelfde kijkhoek mag hooguit "
                f"{house.max_in_a_row} platen achter elkaar."
            )
        start = end
    return problems


def _stuck_problem(wishes: list[ViewWish], stuck: int, house: _House, present: list[RoomView]) -> str:
    """De wensen kloppen elk voor zich, maar samen passen ze niet binnen de grenzen."""
    if all(view.room == NO_ROOM for view in present):
        return (
            f"Er is nog geen enkele kamerplaat. Hooguit {house.max_without_room} platen mogen zonder kamer; "
            f"dit boek heeft {len(wishes)} platen."
        )
    return (
        f"Plaat {wishes[stuck].spread}: hier loopt het vast. Met de kamerplaten die er zijn, past het boek niet binnen de "
        f"grenzen: hooguit {house.max_in_a_row} platen achter elkaar dezelfde kijkhoek, hooguit {house.max_rooms} kamers en "
        f"hooguit {house.max_without_room} platen zonder kamer."
    )


def _view_names(house: _House, room: str) -> dict[str, str]:
    """De kijkhoeken van een kamer ("" = van alle kamers) met hun naam: ``whole`` is ‘hele kamer of hele tuin’."""
    names: dict[str, list[str]] = {}
    for (own_room, view), label in house.view_labels.items():
        if room in ("", own_room) and label not in names.setdefault(view, []):
            names[view].append(label)
    return {view: " of ".join(labels) for view, labels in names.items()}


def _asked_without_room(wish: ViewWish, view: RoomView) -> bool:
    """Vroeg deze wens zelf om een plaat zonder kamer?"""
    return wish.room == NO_ROOM or (not wish.room and wish.view == view.view)


def _may(wish: ViewWish, view: RoomView) -> bool:
    """Mag deze kijkhoek volgens de kamer in de wens? Een vrije wens mag alles."""
    return not wish.room or wish.room == view.room


def _best(
    wishes: list[ViewWish], house: _House, present: list[RoomView]
) -> tuple[list[RoomView] | None, int]:
    """De beste keuze (zie bovenaan), of ``None`` met de plaats waar het vastloopt.

    Per groepje van hooguit ``max_rooms`` kamers gaat ``_cheapest`` de platen één voor één langs. Het beste van alle
    groepjes wint. Een groepje met een kamer die niemand gebruikt, wint nooit: zonder die kamer telt dezelfde keuze lager.
    """
    asked = {wish.room for wish in wishes if wish.room and wish.room != NO_ROOM}
    free = any(not wish.room for wish in wishes)
    others = [room for room in house.room_labels
              if room != NO_ROOM and room not in asked and any(view.room == room for view in present)]
    order = {key: number for number, key in enumerate(house.views)}
    best: tuple[tuple, list[RoomView]] | None = None
    furthest = 0
    for extra in range((house.max_rooms - len(asked) if free else 0) + 1):
        for more in combinations(others, extra):
            group = asked | set(more) | {NO_ROOM}
            options = []
            for wish in wishes:
                steps = []
                for view in present:
                    if view.room in group and _may(wish, view):
                        without = view.room == NO_ROOM
                        steps.append((view, order[view.plate_key], (
                            int(without and not _asked_without_room(wish, view)),
                            int(bool(wish.view) and wish.view != view.view),
                            int(bool(wish.light) and wish.light != view.light),
                            int(bool(wish.distance) and wish.distance != view.distance),
                            int(without),
                        )))
                options.append(steps)
            cost, chosen, reached = _cheapest(options, house, len(order))
            furthest = max(furthest, reached)
            if chosen is not None:
                full = (*cost[:5], len(group) - 1, *cost[5:])  # regel 6: het aantal kamers
                if best is None or full < best[0]:
                    best = (full, chosen)
    return (None, furthest) if best is None else (best[1], furthest)


def _cheapest(options: list[list], house: _House, base: int) -> tuple[tuple, list[RoomView] | None, int]:
    """De beste rij kijkhoeken binnen één groepje kamers, plaat voor plaat opgebouwd.

    Voor het vervolg telt alleen: de laatste kijkhoek, hoe vaak die al achter elkaar kwam en hoeveel platen er zonder kamer
    zijn. Per zo'n stand blijft alleen de beste rij over. Daardoor is dit exact en toch snel.
    """
    states: dict[tuple, tuple[tuple, Any]] = {(None, 0, 0): ((0, 0, 0, 0, 0, 0, 0), None)}
    for position, steps in enumerate(options):
        following: dict[tuple, tuple[tuple, Any]] = {}
        for (last, run, without), (cost, path) in states.items():
            for view, number, step in steps:
                place = (view.room, view.view)
                again = place == last
                length = run + 1 if again else 1
                papers = without + step[4]
                if length > house.max_in_a_row or papers > house.max_without_room:
                    continue
                total = (
                    cost[0] + step[0], cost[1] + step[1], cost[2] + step[2], cost[3] + step[3], cost[4] + step[4],
                    cost[5] + again,
                    cost[6] * base + number,  # de volgorde van de standaard: een eerdere plaat weegt zwaarder
                )
                known = following.get((place, length, papers))
                if known is None or total < known[0]:
                    following[(place, length, papers)] = (total, (path, view))
        if not following:
            return (), None, position
        states = following
    cost, path = min(states.values(), key=lambda state: state[0])
    chosen: list[RoomView] = []
    while path is not None:
        path, view = path
        chosen.append(view)
    return cost, chosen[::-1], len(options)


# ----------------------------------------------------------------------------
# De redenen
# ----------------------------------------------------------------------------


def _reason(
    number: int, wishes: list[ViewWish], chosen: list[RoomView], house: _House, present: list[RoomView]
) -> str:
    """Waarom deze plaat afwijkt van de wens, in gewone woorden; "" als er niets afwijkt."""
    wish, view = wishes[number], chosen[number]
    view_kept = not wish.view or wish.view == view.view
    light_kept = not wish.light or wish.light == view.light
    distance_kept = not wish.distance or wish.distance == view.distance
    sentences = []

    def explain(asked: str, got: str, matches: Callable[[RoomView], bool], never: str) -> None:
        cause = _cause(number, wishes, chosen, house, present, matches) or never
        sentences.append(f"Gevraagd: {asked}. Gekozen: {got}, want {cause}.")

    if not view_kept:
        explain(_view_names(house, wish.room)[wish.view], house.view_labels[_place(view)],
                lambda other: other.view == wish.view, "")
    if not light_kept:
        name = house.light_labels[wish.light]
        if wish.view and view_kept:
            never = f"van ‘{house.view_labels[_place(view)]}’ is er geen {name}versie"
        else:
            never = f"{_whose(view, house)} is er geen {name}versie"
        explain(name, house.light_labels[view.light],
                lambda other: other.light == wish.light and (not (wish.view and view_kept) or other.view == wish.view), never)
    if not distance_kept:
        name, got = house.distance_labels[wish.distance], house.distance_labels[view.distance]
        if wish.view and view_kept:
            never = f"‘{house.view_labels[_place(view)]}’ is altijd {got}"
        elif wish.light != _DAY and wish.light and light_kept:
            never = f"de {house.light_labels[wish.light]}versie is er alleen van {got}"
        else:
            never = f"{_whose(view, house)} is het altijd {got}"
        explain(name, got, lambda other: other.distance == wish.distance
                and (not (wish.view and view_kept) or other.view == wish.view)
                and (not (wish.light and light_kept) or other.light == wish.light), never)
    return " ".join(sentences)


def _whose(view: RoomView, house: _House) -> str:
    """"zonder kamer" of "voor ‘keuken’"."""
    name = _lower(house.room_labels[view.room])
    return name if view.room == NO_ROOM else f"voor ‘{name}’"


def _cause(
    number: int,
    wishes: list[ViewWish],
    chosen: list[RoomView],
    house: _House,
    present: list[RoomView],
    matches: Callable[[RoomView], bool],
) -> str:
    """Waarom geen enkele kijkhoek die aan ``matches`` voldoet op deze plaat kon; "" = zo'n kijkhoek bestaat niet.

    De keuze is de beste die mag. Een kijkhoek die een wens méér had vervuld, past dus altijd niet: de kamerplaat is er
    nog niet, of met die kijkhoek op deze plek gaat er een grens over. Welke, rekent deze functie na.
    """
    wish = wishes[number]
    wanted = [view for view in house.views.values()
              if _may(wish, view) and matches(view) and (view.room != NO_ROOM or _asked_without_room(wish, view))]
    missing = [view.label for view in wanted if view not in present]
    broken = {limit for view in wanted if view in present for limit in _broken_limits(number, view, chosen, house)}
    causes = []
    if len(missing) > _MOST_NAMED:
        causes.append(f"de {len(missing)} kamerplaten die daarbij passen, zijn er nog niet")
    elif missing:
        named = _listed(f"‘{label}’" for label in missing)
        causes.append(f"de kamerplaat {named} is er nog niet" if len(missing) == 1
                      else f"de kamerplaten {named} zijn er nog niet")
    if "row" in broken:
        causes.append(f"dezelfde kijkhoek mag hooguit {house.max_in_a_row} platen achter elkaar")
    if "rooms" in broken:
        causes.append(f"een boek heeft hooguit {house.max_rooms} kamers")
    if "without" in broken:
        causes.append(f"hooguit {house.max_without_room} platen mogen zonder kamer")
    return " en ".join(causes)


def _broken_limits(number: int, view: RoomView, chosen: list[RoomView], house: _House) -> set[str]:
    """Welke grenzen gaan erover als deze plaat ``view`` krijgt en de rest gelijk blijft?"""
    changed = [*chosen[:number], view, *chosen[number + 1:]]
    first = last = number
    while first > 0 and _place(changed[first - 1]) == _place(view):
        first -= 1
    while last + 1 < len(changed) and _place(changed[last + 1]) == _place(view):
        last += 1
    broken = set()
    if last - first + 1 > house.max_in_a_row:
        broken.add("row")
    if len({other.room for other in changed} - {NO_ROOM}) > house.max_rooms:
        broken.add("rooms")
    if sum(other.room == NO_ROOM for other in changed) > house.max_without_room:
        broken.add("without")
    return broken


# ----------------------------------------------------------------------------
# Woorden
# ----------------------------------------------------------------------------


def _plates(numbers: Iterable[int]) -> str:
    """"Plaat 3" of "Plaat 1, 2 en 4"."""
    return f"Plaat {_listed(str(number) for number in numbers)}"


def _listed(parts: Iterable[str]) -> str:
    items = list(parts)
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} en {items[-1]}"


def _lower(label: str) -> str:
    return label[:1].lower() + label[1:]


def _choices(labels: Mapping[str, str]) -> str:
    return "Kies uit: " + ", ".join(f"{key} ({_lower(label)})" for key, label in labels.items()) + "."


def _shown(value: str) -> str:
    """Een onbekend woord veilig in een melding: kort, en zonder tekens die een logboek of scherm niet aankan."""
    plain = value if len(value) <= 40 else value[:40] + "…"
    return "‘" + "".join(
        char if char.isprintable() and not 0xD800 <= ord(char) < 0xE000 else "?" for char in plain
    ) + "’"
