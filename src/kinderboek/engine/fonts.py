"""Lettertypen: families aanmelden bij ReportLab, tekst meten en niet-drukbare tekens opsporen.

De lettertypebestanden staan in ``fonts/`` naast dit bestand en worden altijd **ingesloten** in de
PDF. De veertien standaardlettertypen van PDF (Helvetica, Times ...) gebruiken we nooit: die worden
niet ingesloten, en dan bepaalt de drukker hoe de tekst eruitziet.

Er zijn drie **families**, elk met drie stijlen (gewoon, cursief en een zwaarder gewicht voor titels):

- ``andika``            de letter waarmee de eerste boeken zijn gezet. Die blijft precies zoals hij was,
                        zodat een bestaand boek er niet anders uit gaat zien;
- ``eb_garamond``       de klassieke schreefletter van de Master. Deze familie wordt gezet met de
                        letterparen uit het lettertype zelf (kerning: "To" en "Va" sluiten netjes aan);
- ``liberation_serif``  de letter van Standaard V2, ook met kerning.

Welke familie een boek gebruikt, staat in de opmaak van het boek (``font_family``). De rest van de
engine werkt met de sleutel van één lettertype (``face_key("eb_garamond", "italic")``).
"""

from __future__ import annotations

import struct
import threading
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from .printspec import MM

FONT_DIR = Path(__file__).resolve().parent / "fonts"

#: De stijlen die elke familie heeft. "bold" is het zwaardere gewicht voor titels.
STYLES: tuple[str, ...] = ("regular", "italic", "bold")

#: De familie van een boek waarvoor niets is gekozen: zo zijn de bestaande boeken gezet.
DEFAULT_FAMILY = "andika"


@dataclass(frozen=True)
class FontFace:
    key: str  # hoe de opmaak het lettertype noemt
    pdf_name: str  # de naam waaronder ReportLab het kent
    filename: str  # het bestand, binnen FONT_DIR
    family: str = DEFAULT_FAMILY  # sleutel uit FAMILIES
    style: str = "regular"  # een van STYLES


@dataclass(frozen=True)
class FontFamily:
    key: str  # zoals in de opmaak (``taxonomy.LAYOUT_FONT_FAMILIES``)
    name: str
    serif: bool  # een schreefletter (de Master vraagt een klassieke schreefletter)
    kerning: bool  # zetten met de letterparen uit het lettertype
    licence: str
    licence_file: str  # de licentietekst, binnen FONT_DIR


FAMILIES: dict[str, FontFamily] = {
    "andika": FontFamily("andika", "Andika", False, False, "SIL Open Font License 1.1", "OFL.txt"),
    "eb_garamond": FontFamily(
        "eb_garamond", "EB Garamond", True, True, "SIL Open Font License 1.1", "eb_garamond/OFL.txt"
    ),
    "liberation_serif": FontFamily(
        "liberation_serif", "Liberation Serif", True, True, "SIL Open Font License 1.1", "liberation_serif/OFL.txt"
    ),
}

FACES: dict[str, FontFace] = {
    # Andika houdt de korte sleutels waarmee de bestaande boeken zijn opgemaakt.
    "regular": FontFace("regular", "Andika", "Andika-Regular.ttf", "andika", "regular"),
    "bold": FontFace("bold", "Andika-Bold", "Andika-Bold.ttf", "andika", "bold"),
    "italic": FontFace("italic", "Andika-Italic", "Andika-Italic.ttf", "andika", "italic"),
    "eb_garamond-regular": FontFace(
        "eb_garamond-regular", "EBGaramond-Regular", "eb_garamond/EBGaramond-Regular.ttf", "eb_garamond", "regular"
    ),
    "eb_garamond-italic": FontFace(
        "eb_garamond-italic", "EBGaramond-Italic", "eb_garamond/EBGaramond-Italic.ttf", "eb_garamond", "italic"
    ),
    # Voor titels het halfvette gewicht: duidelijk een titel, zonder de fijne vormen dicht te smeren.
    "eb_garamond-bold": FontFace(
        "eb_garamond-bold", "EBGaramond-SemiBold", "eb_garamond/EBGaramond-SemiBold.ttf", "eb_garamond", "bold"
    ),
    "liberation_serif-regular": FontFace(
        "liberation_serif-regular",
        "LiberationSerif",
        "liberation_serif/LiberationSerif-Regular.ttf",
        "liberation_serif",
        "regular",
    ),
    "liberation_serif-italic": FontFace(
        "liberation_serif-italic",
        "LiberationSerif-Italic",
        "liberation_serif/LiberationSerif-Italic.ttf",
        "liberation_serif",
        "italic",
    ),
    "liberation_serif-bold": FontFace(
        "liberation_serif-bold",
        "LiberationSerif-Bold",
        "liberation_serif/LiberationSerif-Bold.ttf",
        "liberation_serif",
        "bold",
    ),
}

_lock = threading.Lock()


def face_key(family: str, style: str = "regular") -> str:
    """De sleutel van het lettertype voor deze familie en stijl (``"regular"``, ``"italic"``, ``"bold"``)."""
    if family not in FAMILIES:
        raise KeyError(f"Onbekende lettertypefamilie: {family!r}")
    for face in FACES.values():
        if face.family == family and face.style == style:
            return face.key
    raise KeyError(f"De familie {family!r} heeft geen stijl {style!r}")


def family_of(key: str) -> FontFamily:
    """De familie waar dit lettertype bij hoort."""
    return FAMILIES[FACES[key].family]


def register_fonts() -> None:
    """Meld de lettertypen aan (één keer per proces; herhaald aanroepen is onschuldig)."""
    with _lock:
        registered = set(pdfmetrics.getRegisteredFontNames())
        for face in FACES.values():
            if face.pdf_name not in registered:
                pdfmetrics.registerFont(TTFont(face.pdf_name, str(FONT_DIR / face.filename)))


def pdf_name(key: str) -> str:
    return FACES[key].pdf_name


def _face(key: str):
    register_fonts()
    return pdfmetrics.getFont(FACES[key].pdf_name).face


def text_width_mm(text: str, key: str, size_pt: float) -> float:
    """De breedte van een stuk tekst in millimeters, zoals het gezet wordt (met kerning als de familie die heeft)."""
    register_fonts()
    width = pdfmetrics.stringWidth(text, FACES[key].pdf_name, size_pt)
    if family_of(key).kerning:
        width += sum(kerning(text, key)) * size_pt / 1000
    return width / MM


def cap_height_mm(key: str, size_pt: float) -> float:
    """De hoogte van een hoofdletter; daarmee zetten we regels optisch in het midden."""
    return _face(key).capHeight / 1000 * size_pt / MM


def ascent_mm(key: str, size_pt: float) -> float:
    return _face(key).ascent / 1000 * size_pt / MM


def descent_mm(key: str, size_pt: float) -> float:
    """Hoe ver staartletters (g, j, p) onder de regel uitkomen, als positief getal."""
    return abs(_face(key).descent) / 1000 * size_pt / MM


@lru_cache(maxsize=None)
def line_extent(key: str) -> tuple[float, float]:
    """Hoe ver een regel boven en onder de schrijflijn reikt, als deel van de lettergrootte (twee positieve getallen).

    Dit zijn de regelmaten uit het lettertype zelf (tabel ``hhea``), de maten waarmee gewone zetprogramma's een
    regel hoog maken. Standaard V2 zet er de regels mee (``typeset.set_sized_text``). Gebruik hiervoor niet
    ``ascent_mm``: ReportLab geeft daar een andere maat (uit de tabel ``OS/2``), en dan komen de regels van Standaard
    V2 niet op de afstand van de goedgekeurde platen.
    """
    data = (FONT_DIR / FACES[key].filename).read_bytes()
    head, hhea = _PairKerning._table(data, b"head"), _PairKerning._table(data, b"hhea")
    units = _u16(head, 18)
    ascent, descent = struct.unpack_from(">hh", hhea, 4)
    return ascent / units, -descent / units


def unprintable_characters(text: str, key: str) -> list[str]:
    """Tekens in ``text`` die niet goed gedrukt kunnen worden.

    Drie soorten:

    - tekens die het lettertype niet heeft (emoji, symbolen): in druk worden dat lege blokjes;
    - stuurtekens en onzichtbare opmaaktekens: die horen niet op papier, en wat ze in druk doen
      (niets, een blokje, twee woorden aan elkaar) is niet te voorspellen;
    - losse accenten die niet met hun letter tot één teken zijn samengevoegd: die kunnen we niet
      netjes boven de letter zetten.

    Bedoeld voor tekst die al door ``typeset.print_text`` is gegaan: alleen de gewone spatie en de
    Enter worden overgeslagen. Elke andere "witruimte" moet dus echt in het lettertype zitten.

    De controle geldt voor precies dít lettertype (``key``): een teken dat de ene familie wel heeft
    en de andere niet, wordt alleen gemeld bij de familie waarin het ontbreekt.
    """
    glyphs = _face(key).charToGlyph
    found: set[str] = set()
    for char in text:
        if char in " \n":
            continue
        category = unicodedata.category(char)
        if ord(char) not in glyphs or category in ("Cc", "Cf", "Zl", "Zp") or category.startswith("M"):
            found.add(char)
    return sorted(found)


def show_character(char: str) -> str:
    """Een teken zoals je het in een melding kunt lezen: zichtbaar als zichzelf, anders als U+2028."""
    visible = char.isprintable() and not unicodedata.category(char).startswith("M")
    return char if visible else f"U+{ord(char):04X}"


# ----------------------------------------------------------------------------
# Kerning: de letterparen uit het lettertype
# ----------------------------------------------------------------------------
#
# Een lettertype weet zelf welke letterparen dichter bij elkaar (of juist verder uit elkaar) horen:
# de "o" kruipt een stukje onder de dakrand van de "T", de "f" en de "i" krijgen juist wat lucht.
# ReportLab past die tabel niet toe, en daarom lezen we hem hier zelf uit het bestand (de tabel
# "GPOS", onderdeel "kern"). Meten en tekenen gebruiken allebei ``kerning``: wat gemeten is, is
# precies wat er op de pagina komt.

_KERN_CHARS_WITHOUT_PAIR = frozenset(" \u00a0\n")
_kerning_tables: dict[str, _PairKerning] = {}
_kerning_cache: dict[str, dict[tuple[str, str], float]] = {}


def kerning(text: str, key: str) -> tuple[float, ...]:
    """Per teken de correctie op de afstand tot het vólgende teken, in duizendsten van de lettergrootte.

    Negatief is dichter bij elkaar. Heeft de familie geen kerning, dan zijn alle correcties nul.
    Over een spatie heen wordt niet gekernd: de breedte van een regel is dan precies de som van
    zijn woorden en spaties, en dat houdt het afbreken van regels voorspelbaar.
    """
    count = len(text)
    if count < 2 or not family_of(key).kerning:
        return (0.0,) * count
    cache = _kerning_cache.setdefault(key, {})
    values: list[float] = []
    for first, second in zip(text, text[1:]):
        pair = (first, second)
        value = cache.get(pair)
        if value is None:
            value = cache[pair] = _pair_value(key, first, second)
        values.append(value)
    values.append(0.0)
    return tuple(values)


def kerned_runs(text: str, key: str) -> list[tuple[str, float]]:
    """Verdeel een regel in stukken met elk één vaste extra afstand ná elk teken (in duizendsten van de lettergrootte).

    ``"Toen"`` wordt ``[("T", -105.0), ("oen", 0.0)]``: teken het eerste stuk met die extra afstand
    tussen de tekens en ga gewoon verder met het volgende. Zo tekent ``pdf.py`` precies wat
    ``text_width_mm`` heeft gemeten. Zonder kerning is de hele regel één stuk.
    """
    runs: list[tuple[str, float]] = []
    for char, value in zip(text, kerning(text, key), strict=True):
        if runs and runs[-1][1] == value:
            runs[-1] = (runs[-1][0] + char, value)
        else:
            runs.append((char, value))
    return runs


def _pair_value(key: str, first: str, second: str) -> float:
    if first in _KERN_CHARS_WITHOUT_PAIR or second in _KERN_CHARS_WITHOUT_PAIR:
        return 0.0
    face = _face(key)
    glyphs = face.charToGlyph
    left, right = glyphs.get(ord(first)), glyphs.get(ord(second))
    if left is None or right is None:
        return 0.0
    with _lock:
        table = _kerning_tables.get(key)
        if table is None:
            table = _kerning_tables[key] = _PairKerning((FONT_DIR / FACES[key].filename).read_bytes())
    return table.units(left, right) * 1000 / face.unitsPerEm


def _u16(data: bytes, offset: int) -> int:
    return struct.unpack_from(">H", data, offset)[0]


class _PairKerning:
    """De paarkerning uit de GPOS-tabel van een TrueType-bestand: alleen wat wij nodig hebben.

    We lezen de opzoektabellen van het onderdeel ``kern`` voor Latijns schrift (paren van losse
    tekens en paren van tekenklassen) en alleen de verschuiving van het eerste teken. Staat er iets
    in dat we niet begrijpen, dan is dat een fout: een half toegepaste tabel zou stilletjes een
    ander woordbeeld geven dan de ontwerper bedoelde.
    """

    def __init__(self, data: bytes) -> None:
        self._lookups: list[list[tuple]] = []
        try:
            table = self._table(data, b"GPOS")
            if table is not None:
                self._read(table)
        except (struct.error, IndexError) as exc:
            raise ValueError("De kerningtabel van het lettertype is onleesbaar.") from exc

    def units(self, left: int, right: int) -> int:
        """De correctie tussen twee tekens (glyph-nummers), in eenheden van het lettertype."""
        total = 0
        for subtables in self._lookups:
            for kind, coverage, first, second in subtables:
                index = coverage.get(left)
                if index is None:
                    continue
                if kind == 1:  # paren van losse tekens: geldt alleen als dit paar erin staat
                    value = first[index].get(right)
                    if value is None:
                        continue
                    total += value
                else:  # paren van klassen: geldt altijd zodra het eerste teken meedoet
                    classes_left, classes_right, values = first, second[0], second[1]
                    total += values[classes_left.get(left, 0)][classes_right.get(right, 0)]
                break
        return total

    @staticmethod
    def _table(data: bytes, tag: bytes) -> bytes | None:
        for index in range(_u16(data, 4)):
            record = 12 + 16 * index
            if data[record : record + 4] == tag:
                offset, length = struct.unpack_from(">LL", data, record + 8)
                return data[offset : offset + length]
        return None

    def _read(self, table: bytes) -> None:
        script_list, feature_list, lookup_list = struct.unpack_from(">HHH", table, 4)
        wanted: set[int] = set()
        for feature_index in self._language_features(table, script_list):
            record = feature_list + 2 + 6 * feature_index
            if table[record : record + 4] != b"kern":
                continue
            feature = feature_list + _u16(table, record + 4)
            wanted.update(_u16(table, feature + 4 + 2 * index) for index in range(_u16(table, feature + 2)))
        for lookup_index in sorted(wanted):  # opzoektabellen gelden in de volgorde van het bestand
            lookup = lookup_list + _u16(table, lookup_list + 2 + 2 * lookup_index)
            kind, _flag, count = struct.unpack_from(">HHH", table, lookup)
            subtables: list[tuple] = []
            for index in range(count):
                offset = lookup + _u16(table, lookup + 6 + 2 * index)
                sub_kind = kind
                if kind == 9:  # een verwijzing naar een tabel verderop in het bestand
                    _format, sub_kind, extension = struct.unpack_from(">HHL", table, offset)
                    offset += extension
                if sub_kind != 2:
                    raise ValueError("De kerning van het lettertype gebruikt een opzoektabel die we niet kennen.")
                subtables.append(self._pair_subtable(table, offset))
            self._lookups.append(subtables)

    @staticmethod
    def _language_features(table: bytes, script_list: int) -> list[int]:
        """De onderdelen die gelden voor Nederlands in Latijns schrift (of anders de standaard van het lettertype)."""
        scripts = {
            table[script_list + 2 + 6 * index : script_list + 6 + 6 * index]: script_list
            + _u16(table, script_list + 6 + 6 * index)
            for index in range(_u16(table, script_list))
        }
        script = scripts.get(b"latn", scripts.get(b"DFLT"))
        if script is None:
            return []
        language = _u16(table, script)  # de standaardtaal van dit schrift
        for index in range(_u16(table, script + 2)):
            if table[script + 4 + 6 * index : script + 8 + 6 * index] == b"NLD ":
                language = _u16(table, script + 8 + 6 * index)
        if not language:
            return []
        language += script
        return [_u16(table, language + 6 + 2 * index) for index in range(_u16(table, language + 4))]

    def _pair_subtable(self, table: bytes, offset: int) -> tuple:
        kind, coverage_offset, format_first, format_second = struct.unpack_from(">HHHH", table, offset)
        if format_first & 0x000B or format_second:
            # Alleen "het eerste teken schuift op" kennen we; al het andere zou half worden toegepast.
            raise ValueError("De kerning van het lettertype verschuift tekens op een manier die we niet kennen.")
        size = 2 * bin(format_first).count("1")
        has_advance = bool(format_first & 0x0004)
        coverage = self._coverage(table, offset + coverage_offset)

        def advance(position: int) -> int:
            return struct.unpack_from(">h", table, position)[0] if has_advance else 0

        if kind == 1:
            pair_sets: list[dict[int, int]] = []
            for index in range(_u16(table, offset + 8)):
                pair_set = offset + _u16(table, offset + 10 + 2 * index)
                pairs: dict[int, int] = {}
                for pair in range(_u16(table, pair_set)):
                    record = pair_set + 2 + pair * (2 + size)
                    pairs[_u16(table, record)] = advance(record + 2)
                pair_sets.append(pairs)
            return (1, coverage, pair_sets, None)
        if kind == 2:
            classes_first, classes_second, count_first, count_second = struct.unpack_from(">HHHH", table, offset + 8)
            values = [
                [advance(offset + 16 + (row * count_second + column) * size) for column in range(count_second)]
                for row in range(count_first)
            ]
            left = self._classes(table, offset + classes_first)
            right = self._classes(table, offset + classes_second)
            if max(left.values(), default=0) >= count_first or max(right.values(), default=0) >= count_second:
                raise ValueError("De kerningtabel van het lettertype klopt niet (onbekende tekenklasse).")
            return (2, coverage, left, (right, values))
        raise ValueError("De kerning van het lettertype heeft een indeling die we niet kennen.")

    @staticmethod
    def _coverage(table: bytes, offset: int) -> dict[int, int]:
        """Welke tekens doen mee -> hun volgnummer in de tabel."""
        kind, count = struct.unpack_from(">HH", table, offset)
        if kind == 1:
            return {_u16(table, offset + 4 + 2 * index): index for index in range(count)}
        if kind == 2:
            covered: dict[int, int] = {}
            for index in range(count):
                start, end, first = struct.unpack_from(">HHH", table, offset + 4 + 6 * index)
                covered.update({glyph: first + glyph - start for glyph in range(start, end + 1)})
            return covered
        raise ValueError("De kerningtabel van het lettertype heeft een onbekende tekenlijst.")

    @staticmethod
    def _classes(table: bytes, offset: int) -> dict[int, int]:
        """Teken -> klasse. Een teken dat hier niet staat, zit in klasse 0."""
        kind = _u16(table, offset)
        if kind == 1:
            start, count = struct.unpack_from(">HH", table, offset + 2)
            return {start + index: _u16(table, offset + 6 + 2 * index) for index in range(count)}
        if kind == 2:
            classes: dict[int, int] = {}
            for index in range(_u16(table, offset + 2)):
                start, end, value = struct.unpack_from(">HHH", table, offset + 4 + 6 * index)
                classes.update(dict.fromkeys(range(start, end + 1), value))
            return classes
        raise ValueError("De kerningtabel van het lettertype heeft een onbekende klassenlijst.")
