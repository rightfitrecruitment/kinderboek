"""Tekst zetten: regels afbreken en een tekstblok op zijn plaats zetten.

Uitgangspunten voor een voorleesboek:

- **geen afbreekstreepjes**: woorden blijven heel;
- **evenwichtige regels**: liever drie regels van ongeveer gelijke lengte dan twee volle en één
  los woord. Dat doen we door de smalste kolom te zoeken waarin de tekst nog in hetzelfde aantal
  regels past;
- **links uitgelijnde tekst** (``TextStyle.align == "left"``, de Master) breekt zoals je hem
  voorleest: liefst waar een zin of zinsdeel eindigt, niet tussen "de" en "boom", zonder het begin
  van een nieuwe zin achteraan een regel, en nooit één los woord op de laatste regel als dat te
  voorkomen is. Is er ruimte, dan mag een alinea daarvoor één regel extra krijgen (``roomy``);
- een Enter in de verhaaltekst is een nieuwe regel, een lege regel is een nieuwe alinea;
- de tekst wordt nooit automatisch verkleind: het hele boek houdt één lettergrootte. Past een
  tekst niet, dan is dat een fout die de mens oplost (tekst inkorten of een andere indeling kiezen);
- vóór het zetten wordt de tekst opgeschoond tot wat er gedrukt wordt (``print_text``): onzichtbare
  tekens uit tekstverwerkers en webpagina's mogen niet als blokje, streepje of gat op papier komen.

Standaard V2 zet de tekst anders, met een eigen functie (``set_sized_text``); de rest blijft precies zoals het was:

- in één regel kunnen woorden van verschillende grootte staan (hard, fluisterend), op dezelfde schrijflijn;
- een regel is zo hoog als de **grootste** letter die erin staat vraagt, met de ruimte gelijk verdeeld boven en onder
  de letters. Zo staan de regels op dezelfde afstand als op de goedgekeurde platen;
- elke Enter in de verhaaltekst begint een nieuwe alinea, met extra wit erboven. Een lege regel doet niet meer dan dat;
- een openend aanhalingsteken vooraan een regel steekt een klein stukje naar links uit, zodat de letters recht
  onder elkaar staan.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from . import fonts
from .printspec import MM

Color = tuple[float, float, float]

_PARAGRAPH_RE = re.compile(r"\n[ \t]*\n+")
_WORD_GAP_RE = re.compile(r"[ \t]+")  # een harde spatie (U+00A0) houdt woorden juist bij elkaar

HARD_SPACE = "\u00a0"

#: Alles wat een regel beëindigt (verticale tab, form feed, "next line", regelscheiding ...) is een Enter.
_LINE_BREAK_RE = re.compile("\r\n|[\r\x0b\x0c\x1c\x1d\x1e\x85\u2028]")
_PARAGRAPH_BREAK = "\u2029"
#: Onzichtbare stuurtekens die in druk niets horen te doen: het zachte afbreekstreepje (wij breken
#: woorden nooit af, dus het mag ook niet als streepje verschijnen), spaties zonder breedte, tekens
#: voor de leesrichting, variatiekiezers (die telefoons achter een symbool plakken) en het BOM-teken
#: waarmee sommige bestanden beginnen.
_INVISIBLE_RE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufe00-\ufe0f\ufeff]")
#: Tab en alle bijzondere spaties worden een gewone spatie; de twee andere spaties waarop een regel
#: niet mag breken (cijferspatie, smalle harde spatie) worden een gewone harde spatie.
_SPACES = str.maketrans(
    {
        **dict.fromkeys("\t\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2008\u2009\u200a\u205f\u3000", " "),
        "\u2007": HARD_SPACE,
        "\u202f": HARD_SPACE,
    }
)


def print_text(text: str) -> str:
    """De tekst zoals hij gedrukt wordt: zelfde woorden, zonder tekens die in druk misgaan.

    - letters met een los accent (e + ´) worden één teken (é), zodat het accent goed boven de letter staat;
    - elk soort regeleinde wordt een Enter;
    - onzichtbare stuurtekens verdwijnen, bijzondere spaties worden een gewone (of harde) spatie.

    Wat daarna nog niet gedrukt kan worden, vindt de controle (``fonts.unprintable_characters``).
    De opgeslagen tekst zelf verandert niet: dit gebeurt alleen op weg naar de pagina.
    """
    text = unicodedata.normalize("NFC", text)
    text = _LINE_BREAK_RE.sub("\n", text).replace(_PARAGRAPH_BREAK, "\n\n")
    text = _INVISIBLE_RE.sub("", text)
    return text.translate(_SPACES).strip()


@dataclass(frozen=True)
class Box:
    """Een rechthoek in millimeters; de oorsprong is linksboven op de pagina."""

    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    def inset(self, dx: float, dy: float | None = None) -> Box:
        dy = dx if dy is None else dy
        return Box(self.x + dx, self.y + dy, self.w - 2 * dx, self.h - 2 * dy)

    def intersect(self, other: Box) -> Box | None:
        x, y = max(self.x, other.x), max(self.y, other.y)
        right, bottom = min(self.right, other.right), min(self.bottom, other.bottom)
        if right <= x or bottom <= y:
            return None
        return Box(x, y, right - x, bottom - y)

    def contains(self, other: Box, tolerance: float = 0.01) -> bool:
        return (
            other.x >= self.x - tolerance
            and other.y >= self.y - tolerance
            and other.right <= self.right + tolerance
            and other.bottom <= self.bottom + tolerance
        )


@dataclass(frozen=True)
class TextStyle:
    font: str  # sleutel uit fonts.FACES
    size_pt: float
    color: Color
    leading: float = 1.5  # regelafstand als veelvoud van de lettergrootte
    paragraph_gap: float = 0.5  # extra wit tussen alinea's, als deel van de regelafstand
    align: str = "center"  # "center": gecentreerd, evenwichtige regels | "left": links, rechts vrij

    @property
    def line_height_mm(self) -> float:
        return self.size_pt * self.leading / MM


@dataclass(frozen=True)
class TextRun:
    """Een stuk van een regel in één lettergrootte (alleen bij Standaard V2)."""

    text: str
    x_mm: float  # linkerkant; in een ``SetLine`` gemeten vanaf het begin van de regel, in een ``PlacedLine`` op de pagina
    width_mm: float
    size_pt: float


@dataclass(frozen=True)
class SetLine:
    text: str
    width_mm: float
    gap_before_mm: float  # extra wit boven deze regel (begin van een nieuwe alinea)
    # Alleen bij Standaard V2 (``set_sized_text``), waar elke regel een eigen hoogte heeft:
    runs: tuple[TextRun, ...] = ()
    height_mm: float = 0.0
    baseline_mm: float = 0.0  # de schrijflijn, gemeten vanaf de bovenkant van de regel
    hang_mm: float = 0.0  # zoveel steekt het openende aanhalingsteken naar links uit


@dataclass(frozen=True)
class SetText:
    """Tekst die in regels is verdeeld, nog zonder plaats op de pagina."""

    style: TextStyle
    lines: tuple[SetLine, ...]
    width_mm: float  # de breedste regel
    height_mm: float
    too_wide: tuple[str, ...]  # woorden die breder zijn dan de kolom
    unmatched: tuple[str, ...] = ()  # harde of fluisterwoorden die niet in de tekst staan


@dataclass(frozen=True)
class PlacedLine:
    text: str
    x_mm: float  # linkerkant van de regel
    baseline_mm: float  # de lijn waarop de letters staan, gemeten vanaf de bovenkant van de pagina
    width_mm: float
    runs: tuple[TextRun, ...] = ()  # leeg: de hele regel in de stijl van het blok


@dataclass(frozen=True)
class PlacedText:
    """Een tekstblok op zijn plaats. ``role`` zegt wat het is (verhaaltekst, titel ...)."""

    role: str
    style: TextStyle
    box: Box  # het blok zelf
    frame: Box  # de ruimte waar het in moet passen
    lines: tuple[PlacedLine, ...]
    overflow: bool  # het blok past niet in zijn ruimte
    too_wide: tuple[str, ...]
    unmatched: tuple[str, ...] = ()  # harde of fluisterwoorden die niet in de tekst staan

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)


def set_text(text: str, style: TextStyle, max_width_mm: float, *, roomy: bool = False) -> SetText:
    """Verdeel ``text`` in regels van hooguit ``max_width_mm`` breed.

    Gecentreerde tekst krijgt evenwichtige regels, links uitgelijnde tekst een rustige rechterkant
    (zie ``TextStyle.align``). Alle tekst in het boek komt hierlangs, en wordt hier eerst
    opgeschoond (``print_text``).

    Een alinea krijgt zo weinig regels als kan. Met ``roomy`` mag een links uitgelijnde alinea één
    regel meer krijgen, als de regels daardoor duidelijk natuurlijker breken ("Hand in / hand" wordt
    "Hand in hand liepen ze / achter de vos aan."). De tekst wordt dan hoger: wie dit vraagt, kijkt
    zelf of hij nog past en zet hem anders zonder ``roomy``.
    """
    lines: list[SetLine] = []
    too_wide: list[str] = []
    space = fonts.text_width_mm(" ", style.font, style.size_pt)
    gap = style.line_height_mm * style.paragraph_gap

    paragraphs = [part for part in _PARAGRAPH_RE.split(print_text(text)) if part.strip()]
    for paragraph_index, paragraph in enumerate(paragraphs):
        first_of_paragraph = True
        for segment in paragraph.split("\n"):
            words = [word for word in _WORD_GAP_RE.split(segment.strip()) if word]
            if not words:
                continue
            widths = [fonts.text_width_mm(word, style.font, style.size_pt) for word in words]
            too_wide.extend(word for word, width in zip(words, widths, strict=True) if width > max_width_mm)
            if style.align == "left":
                breaks = _ragged(words, widths, space, max_width_mm, roomy=roomy)
            else:
                breaks = _balanced(widths, space, max_width_mm)
            for start, end in breaks:
                line_text = " ".join(words[start:end])
                lines.append(
                    SetLine(
                        text=line_text,
                        width_mm=fonts.text_width_mm(line_text, style.font, style.size_pt),
                        gap_before_mm=gap if (first_of_paragraph and paragraph_index > 0) else 0.0,
                    )
                )
                first_of_paragraph = False

    height = sum(style.line_height_mm + line.gap_before_mm for line in lines)
    width = max((line.width_mm for line in lines), default=0.0)
    return SetText(style, tuple(lines), width, height, tuple(dict.fromkeys(too_wide)))


def place_text(
    set_: SetText,
    frame: Box,
    *,
    role: str,
    valign: str = "center",
    align: str | None = None,
    top: float | None = None,
) -> PlacedText:
    """Zet een gezet tekstblok in ``frame``: verticaal volgens ``valign``, horizontaal volgens de stijl.

    Gecentreerde tekst komt midden in ``frame``; links uitgelijnde tekst begint tegen de linkerkant
    van ``frame`` en elke regel begint daar ook. ``align`` wijkt alleen af van de stijl als je het
    meegeeft. ``top`` legt de bovenkant van het blok zelf vast (voor blokken die onder elkaar
    gestapeld worden).
    """
    if top is None:
        if valign == "top":
            top = frame.y
        elif valign == "bottom":
            top = frame.bottom - set_.height_mm
        else:
            top = frame.cy - set_.height_mm / 2
    style = set_.style
    align = align or style.align
    left = frame.x if align == "left" else frame.cx - set_.width_mm / 2
    box = Box(left, top, set_.width_mm, set_.height_mm)
    if any(line.runs for line in set_.lines):
        return _place_sized(set_, frame, box, role=role, align=align)

    # De hoofdletterhoogte midden in de regel: dan staat tekst optisch midden in een vlak.
    baseline_offset = style.line_height_mm / 2 + fonts.cap_height_mm(style.font, style.size_pt) / 2
    placed: list[PlacedLine] = []
    cursor = top
    for line in set_.lines:
        cursor += line.gap_before_mm
        x = box.x if align == "left" else frame.cx - line.width_mm / 2
        placed.append(PlacedLine(line.text, x, cursor + baseline_offset, line.width_mm))
        cursor += style.line_height_mm

    overflow = bool(set_.too_wide) or not frame.contains(box)
    return PlacedText(role, style, box, frame, tuple(placed), overflow, set_.too_wide)


def fit_title(text: str, font: str, color: Color, max_width_mm: float, sizes: tuple[float, ...], max_lines: int) -> SetText:
    """Zet een titel zo groot mogelijk: de eerste grootte uit ``sizes`` waarbij hij past.

    Past hij bij geen enkele grootte, dan krijg je de kleinste terug; de controle meldt dan overloop.
    """
    result: SetText | None = None
    for size in sizes:
        result = set_text(text, TextStyle(font, size, color, leading=1.25), max_width_mm)
        if not result.too_wide and len(result.lines) <= max_lines:
            return result
    if result is None:
        raise ValueError("fit_title heeft minstens één lettergrootte nodig")
    return result


# ----------------------------------------------------------------------------
# Standaard V2: woorden van verschillende grootte in één tekst
# ----------------------------------------------------------------------------

#: De tekens waarmee een aanhaling opent; vooraan een regel steken ze naar links uit. De komma-aanhaling "\u2019"
#: staat er bewust niet bij: die begint een woord als "\u2019s avonds" en hoort bij dat woord.
_OPENING_QUOTES = "\"'\u2018\u201a\u201b\u201c\u201e\u201f\u00ab\u2039"
#: Een apostrof tussen twee letters hoort bij het woord: "mama\u2019s" is één woord, en niet het woord "mama".
_APOSTROPHES = "'\u2019\u02bc"

#: Een alinea van meer regels dan dit past nooit op een bladzijde. Dan heeft zoeken naar de mooiste regelval geen zin
#: (en zou het bij een heel lange tekst lang duren): elke regel wordt gewoon zo vol mogelijk.
_MAX_TUNED_LINES = 40


@dataclass(frozen=True)
class SizedWords:
    """Een stuk tekst dat overal waar het voorkomt een eigen lettergrootte krijgt."""

    text: str
    size_pt: float


def first_sentence(text: str) -> str:
    """De eerste zin van een tekst, zoals hij gedrukt wordt, met de aanhalingstekens die erachter staan.

    De zin eindigt bij het eerste ``.``, ``!``, ``?`` of ``\u2026`` na een letter of cijfer. Staat er op de eerste regel
    geen, dan is die hele regel de eerste zin: een Enter begint een nieuwe alinea, en een zin loopt daar niet overheen.
    Een afkorting ("dhr. Beer") wordt niet herkend en telt als het eind van een zin; in een prentenboek hoort die
    niet thuis.
    """
    for line in print_text(text).split("\n"):
        if line.strip():
            line = line.strip()
            return line[: _sentence_length(line)]
    return ""


def _sentence_length(line: str) -> int:
    seen_word = False
    for index, char in enumerate(line):
        seen_word = seen_word or char.isalnum()
        if char in _SENTENCE_END and seen_word:
            end = index + 1
            while end < len(line) and line[end] in _SENTENCE_END:  # "Wat?!", "Boem!!!"
                end += 1
            while end < len(line) and line[end] in _CLOSING:
                end += 1
            return end
    return len(line)


def set_sized_text(
    text: str,
    style: TextStyle,
    max_width_mm: float,
    *,
    sizes: Sequence[SizedWords] = (),
    opening_pt: float | None = None,
    paragraph_gap_mm: float = 0.0,
    quote_hang: float = 0.0,
    roomy: bool = False,
) -> SetText:
    """Verdeel tekst in regels volgens Standaard V2 (zie de kop van dit bestand), links uitgelijnd en nooit afgebroken.

    - ``style`` geeft de letter, de kleur, de gewone lettergrootte en de regelafstand (``leading`` keer de grootste letter
      op de regel);
    - ``sizes`` zijn de woorden met een eigen grootte. Elke plek waar de tekst letterlijk zo voorkomt, telt; de grootte
      geldt dan voor het hele woord, met de aanhalingstekens en leestekens die eraan vastzitten. Een stuk van een woord
      telt niet ("Boem" in "Boemerang"). Vallen twee stukken over elkaar, dan wint de grootste letter. Wat nergens in de
      tekst staat, komt terug in ``unmatched``;
    - ``opening_pt`` geeft de eerste zin (``first_sentence``) die grootte;
    - ``quote_hang`` is hoeveel millimeter per punt lettergrootte een openend aanhalingsteken naar links uitsteekt.

    ``width_mm`` van het resultaat telt vanaf de linkerkant van de kolom, dus zonder wat er uitsteekt.
    """
    paragraphs = [
        [word for word in _WORD_GAP_RE.split(line.strip()) if word] for line in print_text(text).split("\n") if line.strip()
    ]
    found: set[str] = set()
    lines: list[SetLine] = []
    too_wide: list[str] = []
    for index, words in enumerate(paragraphs):
        own_size: dict[int, float] = {}  # welk woord een eigen grootte krijgt; bij twee grootten wint de grootste
        for part in sizes:
            for position in _word_positions(words, part.text):
                found.add(part.text)
                own_size[position] = max(part.size_pt, own_size.get(position, 0.0))
        if index == 0 and opening_pt is not None:
            line = " ".join(words)
            for position in range(len(line[: _sentence_length(line)].split(" "))):
                own_size[position] = max(opening_pt, own_size.get(position, 0.0))
        paragraph = _Paragraph(words, [own_size.get(position, style.size_pt) for position in range(len(words))], style, quote_hang)

        too_wide.extend(word for position, word in enumerate(words) if paragraph.width(position, position + 1) > max_width_mm)
        for start, end in _break_sized(paragraph, max_width_mm, roomy=roomy):
            gap = paragraph_gap_mm if start == 0 and index > 0 else 0.0
            lines.append(replace(paragraph.line(start, end), gap_before_mm=gap))

    height = sum(line.height_mm + line.gap_before_mm for line in lines)
    width = max((line.width_mm - line.hang_mm for line in lines), default=0.0)
    unmatched = tuple(dict.fromkeys(part.text for part in sizes if part.text not in found))
    return SetText(style, tuple(lines), width, height, tuple(dict.fromkeys(too_wide)), unmatched)


class _Paragraph:
    """De woorden van één alinea met hun lettergrootte: meet en zet elke regel die ervan te maken is."""

    def __init__(self, words: list[str], points: list[float], style: TextStyle, quote_hang: float) -> None:
        self.words, self._points, self._style, self._quote_hang = words, points, style, quote_hang
        self._lines: dict[tuple[int, int], SetLine] = {}

    def width(self, start: int, end: int) -> float:
        """Hoe ver de regel ``words[start:end]`` naar rechts reikt, gemeten vanaf de linkerkant van de kolom."""
        line = self.line(start, end)
        return line.width_mm - line.hang_mm

    def line(self, start: int, end: int) -> SetLine:
        """De regel ``words[start:end]``: de stukken van gelijke grootte achter elkaar, op één schrijflijn."""
        if (start, end) not in self._lines:
            self._lines[start, end] = self._set_line(start, end)
        return self._lines[start, end]

    def _set_line(self, start: int, end: int) -> SetLine:
        style, base = self._style, self._style.size_pt
        pieces: list[list] = []  # [tekst, lettergrootte]
        for position in range(start, end):
            size = self._points[position]
            if position > start:
                # Een spatie heeft de grootte van de woorden eromheen; verschillen die, dan is het een gewone spatie.
                previous = self._points[position - 1]
                pieces.append([" ", size if size == previous else base])
            pieces.append([self.words[position], size])
        merged: list[list] = []
        for text, size in pieces:
            if merged and merged[-1][1] == size:
                merged[-1][0] += text
            else:
                merged.append([text, size])

        runs: list[TextRun] = []
        x = 0.0
        for text, size in merged:
            width = fonts.text_width_mm(text, style.font, size)
            runs.append(TextRun(text, x, width, size))
            x += width
        largest = max(size for _text, size in merged)
        ascent, descent = fonts.line_extent(style.font)
        above = (style.leading - ascent - descent) / 2  # het wit boven de letters; eronder blijft evenveel over
        return SetLine(
            text=" ".join(self.words[start:end]),
            width_mm=x,
            gap_before_mm=0.0,
            runs=tuple(runs),
            height_mm=style.leading * largest / MM,
            baseline_mm=(above + ascent) * largest / MM,
            hang_mm=self._quote_hang * self._points[start] if self.words[start][0] in _OPENING_QUOTES else 0.0,
        )


def _word_positions(words: list[str], wanted: str) -> list[int]:
    """Welke woorden van een alinea horen bij de plekken waar ``wanted`` letterlijk staat?

    Een plek telt alleen als ze niet midden in een woord begint of eindigt. Een harde spatie en een gewone spatie zijn
    hier hetzelfde: op papier zie je het verschil niet.
    """
    line = " ".join(words).replace(HARD_SPACE, " ")
    wanted = re.sub(r"[ \t]+", " ", print_text(wanted).replace(HARD_SPACE, " ")).strip()
    if not wanted:
        return []
    word_of: list[int] = []  # bij welk woord elk teken van de regel hoort (de spatie telt bij het woord ervoor)
    for position, word in enumerate(words):
        word_of.extend([position] * (len(word) + 1))
    positions: set[int] = set()
    start = line.find(wanted)
    while start >= 0:
        end = start + len(wanted)
        if not _inside_word(line, start) and not _inside_word(line, end):
            positions.update(range(word_of[start], word_of[end - 1] + 1))
        start = line.find(wanted, start + 1)
    return sorted(positions)


def _inside_word(line: str, cut: int) -> bool:
    """Loopt er bij ``cut`` (tussen twee tekens) een woord door? "Boem|erang" wel, "BOEM|!" en "BOEM|-BOEM" niet."""
    if cut <= 0 or cut >= len(line):
        return False
    before, after = line[cut - 1], line[cut]
    if after in _APOSTROPHES and cut + 1 < len(line):
        after = line[cut + 1]
    elif before in _APOSTROPHES and cut >= 2:
        before = line[cut - 2]
    return _is_letter(before) and _is_letter(after)


def _is_letter(char: str) -> bool:
    return char.isalnum() or unicodedata.category(char).startswith("M")


def _place_sized(set_: SetText, frame: Box, box: Box, *, role: str, align: str) -> PlacedText:
    """De plaats van tekst uit ``set_sized_text``: elke regel met haar eigen hoogte, elk stuk op dezelfde schrijflijn.

    Een openend aanhalingsteken steekt links buiten het vak uit; dat telt niet als "past niet".
    """
    placed: list[PlacedLine] = []
    cursor = box.y
    for line in set_.lines:
        cursor += line.gap_before_mm
        x = frame.x - line.hang_mm if align == "left" else frame.cx - line.width_mm / 2
        baseline = cursor + line.baseline_mm
        runs = tuple(replace(run, x_mm=x + run.x_mm) for run in line.runs)
        placed.append(PlacedLine(line.text, x, baseline, line.width_mm, runs))
        cursor += line.height_mm
    overflow = bool(set_.too_wide) or not frame.contains(box)
    return PlacedText(role, set_.style, box, frame, tuple(placed), overflow, set_.too_wide, set_.unmatched)


# ----------------------------------------------------------------------------
# Regels afbreken
# ----------------------------------------------------------------------------


def _greedy(widths: list[float], space: float, limit: float) -> list[tuple[int, int]]:
    """Vul elke regel zo vol mogelijk. Geeft per regel (eerste woord, één voorbij het laatste)."""
    lines: list[tuple[int, int]] = []
    start, used = 0, 0.0
    for index, width in enumerate(widths):
        needed = width if index == start else used + space + width
        if index > start and needed > limit:
            lines.append((start, index))
            start, used = index, width
        else:
            used = needed
    lines.append((start, len(widths)))
    return lines


def _balanced(widths: list[float], space: float, max_width: float) -> list[tuple[int, int]]:
    """Zoek de smalste kolom die evenveel regels geeft als de volle breedte, en breek daarop af."""
    lines = _greedy(widths, space, max_width)
    count = len(lines)
    if count <= 1:
        return lines
    total = sum(widths) + space * (len(widths) - 1)
    low, high = max(max(widths), total / count), max_width
    if low >= high:
        return lines
    for _ in range(20):
        middle = (low + high) / 2
        if len(_greedy(widths, space, middle)) <= count:
            high = middle
        else:
            low = middle
    return _greedy(widths, space, high)


#: Leestekens waarmee een zin eindigt, en de tekens die daar nog achter kunnen staan (aanhalingstekens, haakje).
_SENTENCE_END = (".", "!", "?", "\u2026")
_CLAUSE_END = (",", ";", ":", "\u2013", "\u2014")
_CLOSING = "\"'\u201d\u2019\u00bb\u203a)"
_OPENING = "\"'\u201e\u201c\u2018\u00ab\u2039("
_DASHES = ("\u2013", "\u2014", "-")

#: Woorden die bij het volgende woord horen: een regel eindigt er liever niet op ("in de / oude boom").
#: Lidwoorden, bezittelijke woordjes die altijd een zelfstandig naamwoord krijgen, voorzetsels en
#: voegwoorden. De boeken zijn Nederlands; een woord dat hier ontbreekt, kost gewoon niets extra.
_WEAK_ENDINGS = frozenset(
    (
        "de het een 't \u2019t mijn jouw onze "
        "aan achter bij door in langs met na naar naast om onder op over rond te tegen tot tussen uit van voor zonder "
        "als dat dus en maar of omdat terwijl want"
    ).split()
)

# Hoe zwaar elke keuze weegt bij het afbreken van links uitgelijnde tekst (lager is beter). De basis
# is het lege deel van een regel: tot 15% leeg is gewoon, want een rechterkant mag rafelen; daarboven
# telt het kwadraat van wat er meer leeg blijft (een regel die voor 45% leeg blijft, "kost" 0,09).
# Op een rustpunt (eind van een zin of zinsdeel) mag een regel korter zijn: dan telt de helft. Zo
# breekt een prentenboek zoals je het voorleest: "Vera gaapte. / Wat een dag was het geweest."
# Afgesteld op een reeks verzonnen prentenboekalinea's in EB Garamond 18–22 pt, 60–140 mm breed.
_FREE_SLACK = 0.15
_PAUSE_SLACK = 0.5
_BONUS_SENTENCE_END = 0.15  # de regel eindigt precies waar een zin eindigt
_BONUS_CLAUSE_END = 0.06  # ... of een zinsdeel: komma, dubbele punt, streepje, of "?" vóór "vroeg opa"
_PENALTY_STRANDED_OPENER = (0.15, 0.10)  # het eerste woord (of de eerste twee) van een nieuwe zin bungelt achteraan
_PENALTY_STRANDED_CLOSER = 0.03  # het laatste woord van een zin staat alleen vooraan de volgende regel
_PENALTY_WEAK_ENDING = 0.08  # de regel eindigt op een woord uit _WEAK_ENDINGS
_PENALTY_LEADING_DASH = 0.03  # de regel begint met een gedachtestreepje
_PENALTY_RUNT = 0.15  # de laatste regel is één los woord
_PENALTY_ORPHAN = 0.08  # de laatste regel is korter dan een kwart van de kolom
_ORPHAN_SHARE = 0.25
_EXTRA_LINE = 0.15  # met ``roomy``: zoveel moet een extra regel de alinea minstens verbeteren


def _ends_with(word: str, marks: tuple[str, ...]) -> bool:
    return word.rstrip(_CLOSING).endswith(marks)


def _sentence_ends(words: list[str], index: int) -> bool:
    """Eindigt bij ``words[index]`` een zin?

    Een punt, uitroepteken, vraagteken of beletselteken, gevolgd door het eind van de tekst of een
    woord met een hoofdletter. Na "“Hoor je dat?” vroeg opa" of "zand… één, twee" loopt de zin door:
    daar is het een rustpunt zoals een komma.
    """
    if not _ends_with(words[index], _SENTENCE_END):
        return False
    if index + 1 == len(words):
        return True
    following = words[index + 1].lstrip(_OPENING + "".join(_DASHES))
    return not following[:1].islower()


def _line_cost(words: list[str], start: int, end: int, width: float, max_width: float, *, last: bool) -> float:
    """Hoe onrustig of onnatuurlijk is de regel ``words[start:end]``? Lager is beter."""
    cost = 0.0
    if start > 0 and end - start > 1:
        if _sentence_ends(words, start):
            cost += _PENALTY_STRANDED_CLOSER
        if words[start] in _DASHES:
            cost += _PENALTY_LEADING_DASH
    if last:
        if start > 0:
            if end - start == 1:
                cost += _PENALTY_RUNT
            if width < _ORPHAN_SHARE * max_width:
                cost += _PENALTY_ORPHAN
        return cost
    slack = max(0.0, (max_width - width) / max_width - _FREE_SLACK)
    tail = words[end - 1]
    if _sentence_ends(words, end - 1):
        return cost + _PAUSE_SLACK * slack * slack - _BONUS_SENTENCE_END
    if _ends_with(tail, _CLAUSE_END + _SENTENCE_END):
        return cost + _PAUSE_SLACK * slack * slack - _BONUS_CLAUSE_END
    cost += slack * slack
    for count, penalty in enumerate(_PENALTY_STRANDED_OPENER, start=1):
        if end - start > count and _sentence_ends(words, end - 1 - count):
            return cost + penalty
    if tail.lower() in _WEAK_ENDINGS or tail.lstrip(_OPENING).lower() in _WEAK_ENDINGS:
        cost += _PENALTY_WEAK_ENDING
    return cost


def _ragged(
    words: list[str], widths: list[float], space: float, max_width: float, *, roomy: bool = False
) -> list[tuple[int, int]]:
    """Breek links uitgelijnde tekst af met een rustige rechterkant.

    De tekst krijgt het kleinste aantal regels dat mogelijk is (hetzelfde aantal als bij "elke regel
    zo vol mogelijk"). Binnen dat aantal kiezen we de verdeling met de laagste ``_line_cost``: liefst
    afgebroken op het eind van een zin of zinsdeel, niet midden in "in de / oude boom", en zonder dat
    het begin van een nieuwe zin achteraan een regel bungelt. De laatste regel mag korter zijn, maar
    niet één los woord. Met ``roomy`` mag het één regel meer zijn, als dat minstens ``_EXTRA_LINE``
    beter is.
    """
    prefix = [0.0]
    for width in widths:
        prefix.append(prefix[-1] + width)

    def measure(start: int, end: int) -> float:
        return prefix[end] - prefix[start] + space * (end - start - 1)

    return _best_breaks(words, _greedy(widths, space, max_width), measure, max_width, roomy=roomy)


def _break_sized(paragraph: _Paragraph, max_width: float, *, roomy: bool = False) -> list[tuple[int, int]]:
    """Breek een alinea met woorden van verschillende grootte af, met dezelfde keuzes als ``_ragged``."""
    greedy: list[tuple[int, int]] = []
    start, total = 0, len(paragraph.words)
    for end in range(1, total + 1):
        if end == total or paragraph.width(start, end + 1) > max_width:
            greedy.append((start, end))
            start = end
    if len(greedy) > _MAX_TUNED_LINES:
        return greedy
    return _best_breaks(paragraph.words, greedy, paragraph.width, max_width, roomy=roomy)


def _best_breaks(
    words: list[str],
    greedy: list[tuple[int, int]],
    measure: Callable[[int, int], float],
    max_width: float,
    *,
    roomy: bool,
) -> list[tuple[int, int]]:
    """De verdeling met de laagste ``_line_cost``; ``measure(start, end)`` geeft de breedte van een regel."""
    minimum, total = len(greedy), len(words)
    if minimum <= 1:
        return greedy
    count = minimum + 1 if roomy else minimum
    infinite = float("inf")
    best = [[infinite] * (total + 1) for _ in range(count + 1)]  # best[regels][woorden] = laagste kosten
    origin = [[0] * (total + 1) for _ in range(count + 1)]  # waar de laatste van die regels begint
    best[0][0] = 0.0
    for line in range(1, count + 1):
        for end in range(line, total + 1):
            for start in range(end - 1, line - 2, -1):
                width = measure(start, end)
                if width > max_width and end - start > 1:
                    break  # nog meer woorden erbij maakt de regel alleen maar breder
                if best[line - 1][start] < infinite:
                    cost = best[line - 1][start] + _line_cost(words, start, end, width, max_width, last=end == total)
                    if cost < best[line][end]:
                        best[line][end], origin[line][end] = cost, start
    if count > minimum and not best[count][total] + _EXTRA_LINE < best[minimum][total]:
        count = minimum  # de extra regel maakt het niet duidelijk beter
    if best[count][total] == infinite:
        return greedy
    lines: list[tuple[int, int]] = []
    end = total
    for line in range(count, 0, -1):
        start = origin[line][end]
        lines.append((start, end))
        end = start
    return lines[::-1]
