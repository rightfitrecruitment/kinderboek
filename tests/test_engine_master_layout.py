"""Tests voor de typografie van het boek en de indeling van de Master.

De Master (de werkstandaard van de eigenaar): één illustratie van 2:1 over twee pagina's, de tekst in
de ivoren zone op de linkerpagina, gezet in EB Garamond 20 pt, donkerbruin, links uitgelijnd. Eén
lettergrootte voor het hele boek; wat niet past, wordt gemeld en nooit stilletjes verkleind.

De illustraties in deze tests zijn zelfgemaakte proefbeelden (``engine_helpers.master_artwork``): een
kleurverloop met het woord PROEFBEELD erin. Ze zeggen iets over de opmaak, niets over beeldkwaliteit.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import io
import itertools
import json
import re
import struct

import numpy as np
import pytest
from engine_helpers import (
    MASTER_150,
    MASTER_IVORY,
    NOT_SQUARE,
    PAGE_150,
    STORY,
    TEST_ACTOR,
    add_scene,
    allow_small_books,
    approve_book,
    codes,
    confirm_spec,
    insert_old_layout,
    make_book,
    make_master_book,
    master_artwork,
    picture,
    stored_layouts,
)
from PIL import Image, ImageFont, features
from pypdf import PdfReader
from reportlab.pdfbase import pdfmetrics

from kinderboek import engine
from kinderboek.core import Backend, Project, ValidationError
from kinderboek.core.books import normalize_layout
from kinderboek.core.taxonomy import (
    DEFAULT_BOOK_LAYOUT,
    LAYOUT_FONT_FAMILIES,
    LAYOUT_FONT_SIZES,
    LAYOUT_TEMPLATES,
    MASTER_BOOK_LAYOUT,
    MASTER_FONT_SIZES,
    MASTER_TEMPLATE,
    MASTER_TEXT_ZONE,
)
from kinderboek.engine import fonts, layout, preview
from kinderboek.engine.layout import PANEL_COLOR, Typography, page_boxes, text_zone_frame
from kinderboek.engine.pdf import inspect_pdf, verify_pdf
from kinderboek.engine.printspec import MM, pixels_for
from kinderboek.engine.typeset import Box, TextStyle, place_text, print_text, set_text

BLACK = (0.0, 0.0, 0.0)
BROWN = (0x50 / 255, 0x3C / 255, 0x2C / 255)  # #503C2C, de inkt van de Master
GARAMOND = "eb_garamond-regular"
LIBERATION = "liberation_serif-regular"  # de letter van Standaard V2
#: De stijl van de verhaaltekst volgens de Master.
MASTER_BODY = TextStyle(GARAMOND, 20.0, BROWN, leading=1.4, align="left")
#: Het tekstvak van de Master op een pagina van 216 × 216 mm (3 mm afloop): 6-32% van 420 mm breed, 12-88% van 210 mm hoog.
MASTER_FRAME = Box(28.2, 28.2, 109.2, 159.6)

SENTENCE = "Vera knikte en liep achter de vos aan, dieper het bos in."
PARAGRAPH = "Toen bleef de vos staan. Hij keek om, alsof hij wilde zeggen: komen jullie nog?"
#: Bij 20 pt is deze tekst 8,3 mm (1 regel) te hoog voor het tekstvak van de Master; bij 19 pt past hij ruim.
TOO_LONG_AT_20 = "\n\n".join([" ".join([SENTENCE] * 8), PARAGRAPH, PARAGRAPH])
#: Te hoog bij 20 en bij 19 pt, passend bij 18 pt.
FITS_ONLY_AT_18 = " ".join([SENTENCE] * 13)
#: Te hoog bij elke lettergrootte van de Master.
FITS_NOWHERE = " ".join([SENTENCE] * 30)
#: Past bij 21 pt, maar niet meer bij 22 pt.
FITS_UP_TO_21 = "\n\n".join([" ".join([SENTENCE] * 8), "“Kom maar,” zei opa zacht.", "“Kom maar,” zei opa zacht."])


def font_tables(key: str) -> dict[str, bytes]:
    """De tabellen van een lettertypebestand, rechtstreeks uit het bestand gelezen (zonder ReportLab)."""
    data = (fonts.FONT_DIR / fonts.FACES[key].filename).read_bytes()
    tables = {}
    for index in range(struct.unpack_from(">H", data, 4)[0]):
        tag, _checksum, offset, length = struct.unpack_from(">4sLLL", data, 12 + 16 * index)
        tables[tag.decode("latin-1")] = data[offset : offset + length]
    return tables


def page_text(pdf: bytes, page_number: int) -> str:
    return " ".join(PdfReader(io.BytesIO(pdf)).pages[page_number - 1].extract_text().split())


def page_content(pdf: bytes, page_number: int) -> bytes:
    return PdfReader(io.BytesIO(pdf)).pages[page_number - 1].get_contents().get_data()


def measured(pdf: bytes, **expected) -> list[str]:
    defaults = {
        "what": "Binnenwerk",
        "expected_pages": 24,
        "expected_width_mm": 216,
        "expected_height_mm": 216,
        "max_file_mb": 500,
    }
    return codes(verify_pdf(inspect_pdf(pdf), **{**defaults, **expected}))


def findings(plan, code: str) -> list:
    return [finding for finding in plan.findings if finding.code == code]


def sides(box: Box) -> tuple[float, float, float, float]:
    """Een vlak als vier getallen (x, y, breedte, hoogte), om met een kleine speling te vergelijken."""
    return (box.x, box.y, box.w, box.h)


def story_texts(plan) -> list:
    """Alle verhaalteksten van het binnenwerk, met hun pagina: [(pagina, tekstblok)]."""
    return [(page, text) for page in plan.interior.pages for text in page.texts if text.role == "story"]


# --------------------------------------------------------------- lettertypen


def test_every_family_of_the_layout_has_three_styles_and_its_licence() -> None:
    assert set(fonts.FAMILIES) == set(LAYOUT_FONT_FAMILIES)
    for family in fonts.FAMILIES.values():
        for style in fonts.STYLES:
            face = fonts.FACES[fonts.face_key(family.key, style)]
            assert (face.family, face.style) == (family.key, style)
            assert (fonts.FONT_DIR / face.filename).is_file(), face.filename
        licence = (fonts.FONT_DIR / family.licence_file).read_text(encoding="utf-8")
        assert "SIL OPEN FONT LICENSE Version 1.1" in licence, family.key
    # Elk lettertype heeft een eigen naam in de PDF en een eigen bestand.
    # (Drie families van drie stijlen: Andika, EB Garamond en, sinds Standaard V2, Liberation Serif.)
    assert len({face.pdf_name for face in fonts.FACES.values()}) == len(fonts.FACES) == 9
    assert len({face.filename for face in fonts.FACES.values()}) == 9


def test_the_font_files_are_the_ones_the_readme_describes() -> None:
    """Elk lettertypebestand is ongewijzigd: het controlegetal (SHA-256) is dat uit de README naast de bestanden."""
    readme = (fonts.FONT_DIR / "README.md").read_text(encoding="utf-8")
    listed = dict(re.findall(r"`([\w/.-]+)` `([0-9a-f]{64})`", readme))
    for face in fonts.FACES.values():
        digest = hashlib.sha256((fonts.FONT_DIR / face.filename).read_bytes()).hexdigest()
        assert listed[face.filename] == digest, face.filename
    # De licentie van Liberation Serif is compleet: copyrightregels, voorbehouden namen en de hele licentietekst.
    licence = (fonts.FONT_DIR / fonts.FAMILIES["liberation_serif"].licence_file).read_text(encoding="utf-8")
    assert listed["liberation_serif/OFL.txt"] == hashlib.sha256(licence.encode("utf-8")).hexdigest()
    assert licence.startswith("Digitized data copyright (c) 2010 Google Corporation")
    assert "Copyright (c) 2012 Red Hat, Inc. with Reserved Font Name Liberation." in licence
    assert licence.rstrip().endswith("DEALINGS IN THE FONT SOFTWARE.")


def test_andika_keeps_the_keys_of_the_existing_books() -> None:
    """De bestaande boeken zijn opgemaakt met "regular", "bold" en "italic": die sleutels blijven van Andika."""
    assert [fonts.face_key("andika", style) for style in ("regular", "bold", "italic")] == ["regular", "bold", "italic"]
    assert [fonts.pdf_name(key) for key in ("regular", "bold", "italic")] == ["Andika", "Andika-Bold", "Andika-Italic"]
    assert fonts.face_key("eb_garamond") == GARAMOND
    assert fonts.family_of("eb_garamond-italic").name == "EB Garamond"
    assert (fonts.family_of("regular").serif, fonts.family_of(GARAMOND).serif) == (False, True)
    assert fonts.face_key("liberation_serif") == LIBERATION
    assert fonts.family_of("liberation_serif-bold").name == "Liberation Serif"
    assert fonts.family_of(LIBERATION).serif
    with pytest.raises(KeyError):
        fonts.face_key("comic_sans")
    with pytest.raises(KeyError):
        fonts.face_key("andika", "black")


@pytest.mark.parametrize("key", sorted(fonts.FACES))
def test_font_file_may_be_embedded_and_is_a_static_truetype_font(key: str) -> None:
    """Rechtstreeks uit het bestand: fsType 0 ("installable embedding": insluiten in een PDF mag zonder voorwaarden)."""
    tables = font_tables(key)
    (embedding_rights,) = struct.unpack_from(">H", tables["OS/2"], 8)  # het veld fsType
    assert embedding_rights == 0
    assert "glyf" in tables  # TrueType-contouren: die sluit ReportLab in
    assert "CFF " not in tables
    assert "fvar" not in tables  # geen variabel lettertype: één vast gewicht per bestand


def test_each_file_is_the_weight_and_style_it_is_registered_as() -> None:
    """Het zwaardere gewicht van EB Garamond is het halfvette (600), niet het vette: fijner in grote titels."""

    def weight_and_italic(key: str) -> tuple[int, bool]:
        os2 = font_tables(key)["OS/2"]
        return struct.unpack_from(">H", os2, 4)[0], bool(struct.unpack_from(">H", os2, 62)[0] & 1)

    assert weight_and_italic("eb_garamond-regular") == (400, False)
    assert weight_and_italic("eb_garamond-italic") == (400, True)
    assert weight_and_italic("eb_garamond-bold") == (600, False)
    assert weight_and_italic("regular") == (400, False)
    assert weight_and_italic("italic") == (400, True)
    assert weight_and_italic("bold") == (700, False)
    assert weight_and_italic("liberation_serif-regular") == (400, False)
    assert weight_and_italic("liberation_serif-italic") == (400, True)
    assert weight_and_italic("liberation_serif-bold") == (700, False)


@pytest.mark.parametrize("style", fonts.STYLES)
def test_the_line_height_of_standard_v2_comes_from_the_font_file(style: str) -> None:
    """0,891 boven en 0,216 onder de schrijflijn (tabel hhea): daarmee staan de regels zo ver uit elkaar als op de platen."""
    key = fonts.face_key("liberation_serif", style)
    tables = font_tables(key)
    (units,) = struct.unpack_from(">H", tables["head"], 18)
    ascent, descent = struct.unpack_from(">hh", tables["hhea"], 4)
    assert (units, ascent, descent) == (2048, 1825, -443)
    assert fonts.line_extent(key) == (1825 / 2048, 443 / 2048)
    assert fonts.line_extent(key) == pytest.approx((0.891, 0.216), abs=0.0005)
    # ReportLab geeft als stijghoogte een andere maat (0,68 tot 0,69); daarmee zouden de regels verkeerd staan.
    assert fonts.ascent_mm(key, 1000) * MM / 1000 < 0.70


#: Wat Nederlandse tekst nodig heeft: letters, cijfers, accenten en trema's, de ij als één teken,
#: aanhalingstekens, streepjes, het beletselteken, de euro en de harde spatie.
DUTCH = (
    "abcdefghijklmnopqrstuvwxyz ABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789 "
    "áàâäéèêëíìîïóòôöúùûüýÿçñ ÁÀÂÄÉÈÊËÍÌÎÏÓÒÔÖÚÙÛÜÝÇÑ ĳ Ĳ "
    "‘ ’ ‚ “ ” „ ' \" « » ‹ › – — - … € . , ; : ! ? ( ) & % / * + = @ · • ° § \u00a0"
)


@pytest.mark.parametrize("key", sorted(fonts.FACES))
def test_every_font_has_the_characters_dutch_text_needs(key: str) -> None:
    assert fonts.unprintable_characters(DUTCH, key) == []
    assert fonts.text_width_mm("ĳsvogel – “één” … €5", key, 20) > 0


def test_what_cannot_be_printed_is_judged_for_the_font_that_is_used() -> None:
    """Een teken dat de ene familie wel heeft en de andere niet, wordt alleen gemeld waar het ontbreekt."""
    # Een sierhartje zit wel in EB Garamond en niet in Andika; de letter ᵫ juist andersom.
    assert fonts.unprintable_characters("Voor Vera ❦", GARAMOND) == []
    assert fonts.unprintable_characters("Voor Vera ❦", "regular") == ["❦"]
    assert fonts.unprintable_characters("ᵫ", "regular") == []
    assert fonts.unprintable_characters("ᵫ", GARAMOND) == ["ᵫ"]
    # Ook binnen één familie telt het bestand: de cursieve EB Garamond heeft geen kleine ².
    assert fonts.unprintable_characters("5 m²", GARAMOND) == []
    assert fonts.unprintable_characters("5 m²", "eb_garamond-italic") == ["²"]
    assert fonts.unprintable_characters("Voor Vera ❦, 5 m²", LIBERATION) == ["❦"]
    # Wat geen enkel lettertype heeft, wordt bij elk lettertype gemeld; stuurtekens en losse accenten ook.
    for key in fonts.FACES:
        assert fonts.unprintable_characters("Een ster ★ en een vos 🦊!", key) == ["★", "🦊"]
        assert fonts.unprintable_characters("a\u200bb\x00 x\u0301", key) == ["\x00", "\u0301", "\u200b"]


@pytest.mark.parametrize("key", ["regular", GARAMOND, LIBERATION])
def test_text_is_cleaned_the_same_way_for_every_family(key: str) -> None:
    messy = "Vera zei:\u2028“Kom, opa\u00ad!”\u200b\x0bZoe\u0308 lacht.\u3000Klaar.\u202fEcht."
    style = TextStyle(key, 16, BLACK, align="left")
    lines = [line.text for line in set_text(messy, style, 500).lines]

    assert lines == ["Vera zei:", "“Kom, opa!”", "Zoë lacht. Klaar.\u00a0Echt."]
    assert "\n".join(lines) == print_text(messy)
    assert fonts.unprintable_characters(print_text(messy), key) == []


def test_characters_the_font_of_the_book_lacks_block_the_export(backend: Backend, project: Project) -> None:
    """De controle kijkt per tekst naar het lettertype waarin die tekst gezet wordt (de opdracht is cursief)."""
    make_master_book(backend, project, ["Vera meet het gras: 5 m² ❦"], dedication="Voor Vera, 5 m² groot")
    found = findings(engine.build_plan(backend, project.id), "character_not_in_font")

    assert [(finding.page, finding.blocking) for finding in found] == [(1, True)]  # alleen de (cursieve) opdracht
    assert "De opdracht" in found[0].message
    assert "²" in found[0].message

    # Hetzelfde boek in Andika: nu ontbreekt juist het sierhartje in de verhaaltekst.
    settings, _saved = engine.current_settings(backend, project.id)
    backend.books.save_layout(project.id, {**settings, "font_family": "andika"})
    found = findings(engine.build_plan(backend, project.id), "character_not_in_font")
    assert [(finding.page, "❦" in finding.message) for finding in found] == [(2, True)]


# -------------------------------------------------------------------- kerning


def test_kerning_comes_from_the_font_and_never_crosses_a_space() -> None:
    assert fonts.kerning("Toen", GARAMOND) == (-105.0, 0.0, 0.0, 0.0)  # de o schuift onder de dakrand van de T
    assert fonts.kerning("AV", GARAMOND) == (-140.0, 0.0)
    assert fonts.kerning("fi", GARAMOND) == (70.0, 0.0)  # zonder ligatuur krijgen f en i juist wat lucht
    assert fonts.kerning("Va", "eb_garamond-bold")[0] < 0
    assert fonts.kerning("Va", "eb_garamond-italic")[0] < 0
    # Over een spatie (ook een harde) en over een regeleinde heen wordt niet gekernd.
    assert fonts.kerning("T o", GARAMOND) == (0.0, 0.0, 0.0)
    assert fonts.kerning("T\u00a0o", GARAMOND) == (0.0, 0.0, 0.0)
    assert fonts.kerning("T\no", GARAMOND) == (0.0, 0.0, 0.0)
    # Een teken dat het lettertype niet heeft, krijgt geen kerning (de controle meldt het teken zelf).
    assert fonts.kerning("T🦊o", GARAMOND) == (0.0, 0.0, 0.0)
    assert fonts.kerning("", GARAMOND) == ()
    assert fonts.kerning("T", GARAMOND) == (0.0,)
    # Liberation Serif, de letter van Standaard V2 (2048 eenheden per em: -143, -264 en -227).
    assert fonts.kerning("Toen", LIBERATION) == (-143 * 1000 / 2048, 0.0, 0.0, 0.0)
    assert fonts.kerning("AV", LIBERATION) == (-264 * 1000 / 2048, 0.0)
    assert fonts.kerning("Va", LIBERATION) == (-227 * 1000 / 2048, 0.0)
    assert fonts.kerning("fi", LIBERATION) == (0.0, 0.0)
    assert fonts.kerning("A V", LIBERATION) == (0.0, 0.0, 0.0)  # in het bestand staat hier wel een paar: wij doen dat niet


def test_andika_is_set_without_kerning_as_before() -> None:
    """De bestaande boeken zijn zonder kerning gezet; dat blijft zo, anders verschuiven hun regels."""
    assert not fonts.family_of("regular").kerning
    assert fonts.family_of(GARAMOND).kerning
    for key in ("regular", "bold", "italic"):
        assert fonts.kerning("Toen Vera AV", key) == (0.0,) * 12
        assert fonts.kerned_runs("Toen Vera AV", key) == [("Toen Vera AV", 0.0)]
    # De breedte is dan gewoon de som van de tekens, zoals ReportLab die uit het lettertype leest.
    plain = pdfmetrics.stringWidth("Toen Vera", "Andika", 16)
    assert fonts.text_width_mm("Toen Vera", "regular", 16) == pytest.approx(plain / MM)


def test_measured_width_is_exactly_what_is_drawn() -> None:
    text = "Toen Vera wakker werd, was het AVontuur al begonnen."
    plain = pdfmetrics.stringWidth(text, "EBGaramond-Regular", 20)
    adjustment = sum(fonts.kerning(text, GARAMOND)) * 20 / 1000
    assert adjustment < -5  # in punten: samen een paar millimeter dichter bij elkaar
    assert fonts.text_width_mm(text, GARAMOND, 20) == pytest.approx((plain + adjustment) / MM)

    # Wat getekend wordt (stukken met elk één extra afstand tussen de tekens) is dezelfde tekst ...
    runs = fonts.kerned_runs(text, GARAMOND)
    assert "".join(chunk for chunk, _value in runs) == text
    assert runs[:4] == [("T", -105.0), ("oen ", 0.0), ("V", -100.0), ("era ", 0.0)]
    assert all(value != following for (_a, value), (_b, following) in itertools.pairwise(runs))
    # ... en even breed als gemeten: de breedte van elk stuk plus zijn extra afstand per teken.
    drawn = sum(pdfmetrics.stringWidth(chunk, "EBGaramond-Regular", 20) + len(chunk) * value * 20 / 1000 for chunk, value in runs)
    assert drawn / MM == pytest.approx(fonts.text_width_mm(text, GARAMOND, 20))

    # Omdat er niet over een spatie heen wordt gekernd, is een regel precies de som van zijn woorden en spaties.
    words = text.split()
    space = fonts.text_width_mm(" ", GARAMOND, 20)
    total = sum(fonts.text_width_mm(word, GARAMOND, 20) for word in words) + (len(words) - 1) * space
    assert fonts.text_width_mm(text, GARAMOND, 20) == pytest.approx(total)


@pytest.mark.parametrize(
    ("key", "pairs"),
    [
        ("eb_garamond-regular", 500),
        ("eb_garamond-italic", 500),
        ("eb_garamond-bold", 500),
        # Liberation Serif heeft van zichzelf minder letterparen: ongeveer honderd bij deze tekens.
        ("liberation_serif-regular", 90),
        ("liberation_serif-italic", 90),
        ("liberation_serif-bold", 90),
    ],
)
def test_kerning_agrees_with_an_independent_text_shaper(key: str, pairs: int) -> None:
    """Onze eigen lezer van de kerningtabel naast HarfBuzz (via Pillow): voor elk paar dezelfde afstand.

    Eén bewust verschil: over een spatie heen kernen wij nooit (zie ``fonts.kerning``). EB Garamond heeft zulke paren
    niet, Liberation Serif wel ("A" en een spatie); daar hoort bij ons dus nul uit te komen.
    """
    if not features.check("raqm"):
        pytest.skip("Pillow is hier gebouwd zonder Raqm/HarfBuzz; er is dan niets om mee te vergelijken")
    characters = (
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        ".,;:!?'\"()-–—…‘’“”„‚«»áàâäéèêëíïóöúüçñÁÉËÏÖÜĳĲ€& "
    )
    shaper = ImageFont.truetype(str(fonts.FONT_DIR / fonts.FACES[key].filename), 1000, layout_engine=ImageFont.Layout.RAQM)
    # Alleen de letterparen vergelijken: ligaturen en andere vervangingen gebruiken wij niet (de tekst blijft exact).
    other = ["-liga", "-clig", "-calt", "-dlig", "-locl", "-ccmp", "-rlig", "-hlig"]
    with_kerning = 0
    for first, second in itertools.product(characters, repeat=2):
        pair = first + second
        expected = shaper.getlength(pair, features=["kern", *other]) - shaper.getlength(pair, features=["-kern", *other])
        ours = fonts.kerning(pair, key)[0]
        if " " in pair and key.startswith("liberation_serif"):
            assert ours == 0, pair
            continue
        assert ours == pytest.approx(expected, abs=0.51), pair  # Pillow rondt af op hele eenheden
        with_kerning += ours != 0
    assert with_kerning > pairs  # het is geen vergelijking van nullen: genoeg paren hebben echt kerning


def kerning_file(*lookups: tuple[int, list[bytes]]) -> bytes:
    """Een zo klein mogelijk "lettertypebestand" met alleen een kerningtabel (GPOS, schrift latn, onderdeel kern).

    ``lookups`` is per opzoektabel (soort, [subtabellen]). Zo testen we de lezer ook op wat de echte
    lettertypen niet bevatten: onbekende indelingen moeten een fout geven, geen gok.
    """

    def with_offsets(header: bytes, parts: list[bytes], start: int) -> bytes:
        offsets, body = [], b""
        for part in parts:
            offsets.append(start + len(body))
            body += part
        return header + b"".join(struct.pack(">H", offset) for offset in offsets) + body

    script_list = struct.pack(">H4sH", 1, b"latn", 8) + struct.pack(">HH", 4, 0) + struct.pack(">HHHH", 0, 0xFFFF, 1, 0)
    feature = struct.pack(">HH", 0, len(lookups)) + b"".join(struct.pack(">H", index) for index in range(len(lookups)))
    feature_list = struct.pack(">H4sH", 1, b"kern", 8) + feature
    tables = [
        with_offsets(struct.pack(">HHH", kind, 0, len(subtables)), subtables, 6 + 2 * len(subtables))
        for kind, subtables in lookups
    ]
    lookup_list = with_offsets(struct.pack(">H", len(tables)), tables, 2 + 2 * len(tables))
    header = struct.pack(">HHHHH", 1, 0, 10, 10 + len(script_list), 10 + len(script_list) + len(feature_list))
    gpos = header + script_list + feature_list + lookup_list
    return struct.pack(">LHHHH", 0x00010000, 1, 0, 0, 0) + struct.pack(">4sLLL", b"GPOS", 0, 28, len(gpos)) + gpos


def glyph_pairs(pairs: dict[int, dict[int, int]], value_format: int = 0x0004) -> bytes:
    """Paren van losse tekens: {eerste teken: {tweede teken: verschuiving van het eerste}}."""
    firsts = sorted(pairs)
    start = 10 + 2 * len(firsts)
    sets, offsets = b"", []
    for first in firsts:
        offsets.append(start + len(sets))
        seconds = sorted(pairs[first])
        sets += struct.pack(">H", len(seconds)) + b"".join(struct.pack(">Hh", second, pairs[first][second]) for second in seconds)
    coverage = struct.pack(">HH", 1, len(firsts)) + b"".join(struct.pack(">H", glyph) for glyph in firsts)
    head = struct.pack(">HHHHH", 1, start + len(sets), value_format, 0, len(firsts))
    return head + b"".join(struct.pack(">H", offset) for offset in offsets) + sets + coverage


def class_pairs(first_classes: dict[int, int], second_classes: dict[int, int], values: list[list[int]]) -> bytes:
    """Paren van tekenklassen: ``values[klasse van het eerste][klasse van het tweede]``. Klasse 0 = alle andere tekens."""

    def class_ranges(classes: dict[int, int]) -> bytes:
        ranges = b"".join(struct.pack(">HHH", glyph, glyph, value) for glyph, value in sorted(classes.items()))
        return struct.pack(">HH", 2, len(classes)) + ranges

    matrix = b"".join(struct.pack(">h", value) for row in values for value in row)
    covered = sorted(first_classes)
    coverage = struct.pack(">HH", 2, len(covered)) + b"".join(
        struct.pack(">HHH", glyph, glyph, index) for index, glyph in enumerate(covered)
    )
    first_def, second_def = class_ranges(first_classes), class_ranges(second_classes)
    start = 16 + len(matrix)
    first_at, second_at = start + len(coverage), start + len(coverage) + len(first_def)
    head = struct.pack(">HHHHHHHH", 2, start, 0x0004, 0, first_at, second_at, len(values), len(values[0]))
    return head + matrix + coverage + first_def + second_def


def test_kerning_reader_follows_the_rules_of_the_font_format() -> None:
    reader = fonts._PairKerning  # de lezer zelf, los van de twee echte lettertypen
    by_glyph = glyph_pairs({5: {7: -50}})
    by_class = class_pairs({5: 1, 6: 1}, {7: 1, 8: 2}, [[0, 0, 0], [0, -30, -20]])

    table = reader(kerning_file((2, [by_glyph, by_class])))
    assert table.units(5, 7) == -50  # het paar staat in de eerste subtabel: die geldt, de tweede niet meer
    assert table.units(5, 8) == -20  # niet als los paar, wel als klassenpaar
    assert table.units(6, 7) == -30
    assert table.units(6, 9) == 0  # het tweede teken zit in geen klasse
    assert table.units(9, 7) == 0  # het eerste teken doet nergens mee

    # Twee opzoektabellen tellen bij elkaar op; een verwijzing naar een tabel verderop (soort 9) wordt gevolgd.
    assert reader(kerning_file((2, [by_glyph]), (2, [glyph_pairs({5: {7: -5}})]))).units(5, 7) == -55
    assert reader(kerning_file((9, [struct.pack(">HHL", 1, 2, 8) + by_glyph]))).units(5, 7) == -50
    # Een bestand zonder kerningtabel heeft gewoon geen kerning.
    assert reader(struct.pack(">LHHHH", 0x00010000, 0, 0, 0, 0)).units(5, 7) == 0


@pytest.mark.parametrize(
    ("data", "words"),
    [
        # het tweede teken zou ook verschuiven, of het eerste zou omhoog gaan: dat passen wij niet toe
        (kerning_file((2, [glyph_pairs({5: {7: -50}}, value_format=0x0005)])), "verschuift tekens"),
        (kerning_file((2, [glyph_pairs({5: {7: -50}}, value_format=0x0006)])), "verschuift tekens"),
        # een andere soort opzoektabel (bijvoorbeeld accenten plaatsen) onder "kern"
        (kerning_file((4, [glyph_pairs({5: {7: -50}})])), "opzoektabel die we niet kennen"),
        (kerning_file((9, [struct.pack(">HHL", 1, 4, 8) + glyph_pairs({5: {7: -50}})])), "opzoektabel die we niet kennen"),
        # een afgekapt bestand
        (kerning_file((2, [glyph_pairs({5: {7: -50}})]))[:-6], "onleesbaar"),
    ],
    ids=["tweede-waarde", "omhoog", "andere-soort", "verwijzing-andere-soort", "afgekapt"],
)
def test_kerning_that_is_not_understood_is_an_error_not_a_guess(data: bytes, words: str) -> None:
    """Een half toegepaste tabel geeft stilletjes een ander woordbeeld; liever een duidelijke fout."""
    with pytest.raises(ValueError, match=words):
        fonts._PairKerning(data)


# ------------------------------------------------- links uitgelijnd tekst zetten


def filled_lines(text: str, style: TextStyle, width: float) -> list[str]:
    """Elke regel zo vol mogelijk: de eenvoudigste manier van afbreken, om mee te vergelijken."""
    lines: list[list[str]] = [[]]
    for word in text.split():
        if lines[-1] and fonts.text_width_mm(" ".join([*lines[-1], word]), style.font, style.size_pt) > width:
            lines.append([])
        lines[-1].append(word)
    return [" ".join(line) for line in lines]


def test_left_aligned_text_keeps_every_word_and_uses_no_extra_lines() -> None:
    text = " ".join([SENTENCE, PARAGRAPH] * 4)
    for width in (60.0, 109.2, 150.0):
        set_ = set_text(text, MASTER_BODY, width)
        lines = [line.text for line in set_.lines]

        assert " ".join(lines) == text  # dezelfde woorden in dezelfde volgorde, niets afgebroken
        assert all(line.width_mm <= width for line in set_.lines)
        assert len(lines) == len(filled_lines(text, MASTER_BODY, width))  # een rustige rand kost geen extra regel
        assert set_.width_mm == max(line.width_mm for line in set_.lines)
        assert set_.height_mm == pytest.approx(len(lines) * 20 * 1.4 / MM)


def lines_of(text: str, width: float) -> list[str]:
    return [line.text for line in set_text(text, MASTER_BODY, width).lines]


def test_left_aligned_text_does_not_leave_one_word_on_the_last_line() -> None:
    text = "Toen Vera wakker werd, was het al licht. Buiten zong een merel, hoog in de oude appelboom."
    # Zo vol mogelijk staat "appelboom." alleen onderaan. Ook een lang los woord is een los woord.
    assert filled_lines(text, MASTER_BODY, 109.2) == [
        "Toen Vera wakker werd, was het al licht.",
        "Buiten zong een merel, hoog in de oude",
        "appelboom.",
    ]
    assert lines_of(text, 109.2) == [
        "Toen Vera wakker werd, was het al licht.",
        "Buiten zong een merel,",
        "hoog in de oude appelboom.",
    ]
    text = "Vera knikte. Hand in hand liepen ze achter de vos aan, dieper het bos in, waar het mos zacht was."
    assert filled_lines(text, MASTER_BODY, 126)[-1] == "was."
    assert lines_of(text, 126) == [
        "Vera knikte. Hand in hand liepen ze",
        "achter de vos aan, dieper het bos in,",
        "waar het mos zacht was.",
    ]


def test_left_aligned_lines_break_where_you_pause_when_reading_aloud() -> None:
    """Een prentenboek wordt voorgelezen: een regel eindigt liefst waar een zin of zinsdeel eindigt."""
    # Elke zin op een eigen regel, ook al wordt de eerste regel dan kort.
    assert filled_lines("Vera gaapte. Wat een dag was het geweest.", MASTER_BODY, 109.2) == [
        "Vera gaapte. Wat een dag was het",
        "geweest.",
    ]
    assert lines_of("Vera gaapte. Wat een dag was het geweest.", 109.2) == ["Vera gaapte.", "Wat een dag was het geweest."]
    # Het begin van een nieuwe zin bungelt niet achteraan de regel ("Vandaag ging ze / met opa").
    assert lines_of("“Wat fijn!” fluisterde ze. Vandaag ging ze met opa naar het bos.", 109.2) == [
        "“Wat fijn!” fluisterde ze.",
        "Vandaag ging ze met opa naar het bos.",
    ]
    # Een komma is ook een rustpunt; "“mijn / lievelingsster" breekt midden in wat bij elkaar hoort.
    assert lines_of("“Pip,” fluistert ze, “mijn lievelingsster is weg!”", 109.2) == [
        "“Pip,” fluistert ze,",
        "“mijn lievelingsster is weg!”",
    ]
    # Na "?” vroeg opa" loopt de zin door: de vraag staat niet alleen op een regel.
    assert lines_of("“Hoor je dat?” vroeg opa. Vera knikte. Ze hield Pip een beetje steviger vast.", 100) == [
        "“Hoor je dat?” vroeg opa.",
        "Vera knikte.",
        "Ze hield Pip een beetje steviger vast.",
    ]


#: "Hand in hand liepen ze achter de vos aan." is net iets te breed voor één regel van het tekstvak.
KOM_MAAR = "„Kom maar,” zei opa zacht. Hand in hand liepen ze achter de vos aan."


def test_roomy_text_may_take_one_more_line_to_break_naturally() -> None:
    # Met zo weinig mogelijk regels breekt "Hand in / hand": er is geen betere verdeling over twee regels.
    assert lines_of(KOM_MAAR, 109.2) == ["„Kom maar,” zei opa zacht. Hand in", "hand liepen ze achter de vos aan."]
    roomy = set_text(KOM_MAAR, MASTER_BODY, 109.2, roomy=True)
    assert [line.text for line in roomy.lines] == ["„Kom maar,” zei opa zacht.", "Hand in hand liepen ze", "achter de vos aan."]
    assert roomy.height_mm == pytest.approx(3 * 28 / MM)  # één regel hoger
    # Alleen als het duidelijk beter is; anders blijft het bij zo weinig mogelijk regels.
    for text in ("Vera gaapte. Wat een dag was het geweest.", "Vera gaapte.", " ".join([SENTENCE] * 8)):
        assert [line.text for line in set_text(text, MASTER_BODY, 109.2, roomy=True).lines] == lines_of(text, 109.2)
    # Gecentreerde tekst (de bestaande indelingen) verandert er niet door.
    centred = dataclasses.replace(MASTER_BODY, align="center")
    assert set_text(KOM_MAAR, centred, 109.2, roomy=True) == set_text(KOM_MAAR, centred, 109.2)


def test_master_text_takes_the_extra_line_only_while_it_still_fits(backend: Backend, project: Project) -> None:
    fits_roomy = "\n\n".join([KOM_MAAR] * 4)  # ruim: 12 regels (133,3 mm); compact: 8
    too_tall_roomy = "\n\n".join([KOM_MAAR] * 5)  # ruim: 15 regels (167,9 mm, het vak is 159,6 mm); compact: 10
    make_master_book(backend, project, [fits_roomy, too_tall_roomy])
    plan = engine.build_plan(backend, project.id)

    first, second = engine.story_fits(plan.interior)
    assert (first.line_count, first.fits) == (12, True)
    assert (second.line_count, second.fits) == (10, True)  # compact gezet: zo past hij wel
    (text,) = plan.interior.pages[1].texts
    assert [line.text for line in text.lines[:3]] == ["„Kom maar,” zei opa zacht.", "Hand in hand liepen ze", "achter de vos aan."]
    (text,) = plan.interior.pages[3].texts
    assert [line.text for line in text.lines[:2]] == ["„Kom maar,” zei opa zacht. Hand in", "hand liepen ze achter de vos aan."]
    assert findings(plan, "text_overflow") == []


def test_left_aligned_lines_do_not_end_on_a_word_that_belongs_to_the_next() -> None:
    # Een lidwoord of voorzetsel hoort bij het woord erna: "lag een / egel" en "door de / bladeren" niet.
    assert filled_lines("Onder de grote kastanjeboom lag een egel te slapen.", MASTER_BODY, 109.2)[0].endswith(" een")
    assert lines_of("Onder de grote kastanjeboom lag een egel te slapen.", 109.2) == [
        "Onder de grote kastanjeboom lag",
        "een egel te slapen.",
    ]
    text = "Tussen de bomen was het stil. Alleen de wind ritselde zacht door de bladeren, en ergens ver weg tikte een specht."
    assert filled_lines(text, MASTER_BODY, 104) == [
        "Tussen de bomen was het stil. Alleen",
        "de wind ritselde zacht door de",
        "bladeren, en ergens ver weg tikte een",
        "specht.",
    ]
    assert lines_of(text, 104) == [
        "Tussen de bomen was het stil.",
        "Alleen de wind ritselde zacht",
        "door de bladeren, en ergens ver weg",
        "tikte een specht.",
    ]


def test_paragraphs_and_line_breaks_work_the_same_in_left_aligned_text() -> None:
    set_ = set_text("Daar zat hij.\nEen kleine vos.\n\n“Zullen we?” fluisterde opa.", MASTER_BODY, 109.2)

    assert [line.text for line in set_.lines] == ["Daar zat hij.", "Een kleine vos.", "“Zullen we?” fluisterde opa."]
    line_height = 20 * 1.4 / MM
    # Een nieuwe alinea krijgt een halve regel extra wit; een Enter niet.
    assert [line.gap_before_mm for line in set_.lines] == pytest.approx([0, 0, line_height / 2])
    assert set_.height_mm == pytest.approx(3.5 * line_height)
    assert set_text("Kijk: " + "o" * 80, MASTER_BODY, 109.2).too_wide == ("o" * 80,)  # woorden worden niet afgebroken


def test_left_aligned_block_starts_at_the_left_edge_of_its_frame() -> None:
    frame = Box(28.2, 28.2, 109.2, 159.6)
    set_ = set_text(" ".join([SENTENCE] * 3) + "\n\n" + PARAGRAPH, MASTER_BODY, frame.w)
    placed = place_text(set_, frame, role="story")

    assert len(placed.lines) >= 5
    assert {line.x_mm for line in placed.lines} == {frame.x}  # elke regel begint op dezelfde plek
    assert placed.box.x == frame.x
    assert placed.box.cy == pytest.approx(frame.cy)  # verticaal in het midden van het vak
    assert placed.box.right <= frame.right
    assert not placed.overflow
    # Vaste regelafstand: 20 pt × 1,4 = 28 pt; alleen vóór een nieuwe alinea komt er een halve regel bij.
    steps = [second.baseline_mm - first.baseline_mm for first, second in itertools.pairwise(placed.lines)]
    line_height = 28 / MM
    assert sorted(set(round(step / line_height, 6) for step in steps)) == [1.0, 1.5]
    # De stijl bepaalt de uitlijning; wie het anders wil, zegt dat erbij.
    centred = place_text(set_, frame, role="story", align="center")
    assert centred.box.cx == pytest.approx(frame.cx)
    assert len({line.x_mm for line in centred.lines}) > 1


def test_centred_text_is_still_balanced_and_centred() -> None:
    """De bestaande boeken: gecentreerd, evenwichtige regels (zoals vóór de typografie-instellingen)."""
    style = TextStyle("regular", 16, BLACK)
    assert (style.align, style.leading, style.paragraph_gap) == ("center", 1.5, 0.5)
    frame = Box(20, 20, 150, 100)
    placed = place_text(set_text(" ".join([SENTENCE] * 3), style, frame.w), frame, role="story")

    assert all(line.x_mm + line.width_mm / 2 == pytest.approx(frame.cx) for line in placed.lines)
    widths = [line.width_mm for line in placed.lines]
    assert min(widths) > 0.6 * max(widths)  # geen los woord op de laatste regel


# ------------------------------------------------ de typografie in de opmaak


def test_layout_without_typography_gets_the_values_of_the_first_books() -> None:
    clean = normalize_layout({})

    assert (clean["font_family"], clean["font_size"], clean["text_color"]) == ("andika", 16, "#000000")
    assert (clean["text_align"], clean["line_spacing"]) == ("center", 1.5)
    assert clean["text_zone"] == MASTER_TEXT_ZONE
    assert clean == normalize_layout(DEFAULT_BOOK_LAYOUT)
    # Precies de stijl waarmee de bestaande boeken zijn gezet (Andika 16 pt, zwart, gecentreerd, regelafstand 1,5).
    assert engine.book_typography(clean) == Typography("andika", 16.0, BLACK, "center", 1.5)
    assert engine.book_typography(clean).body == TextStyle("regular", 16.0, BLACK)
    assert engine.book_typography({"font_size": 18}).body == TextStyle("regular", 18.0, BLACK)  # een opmaak van vroeger


def test_master_layout_has_the_typography_of_the_master(backend: Backend, project: Project) -> None:
    first, _image = add_scene(backend, project, data=master_artwork())
    second, _image = add_scene(backend, project, data=master_artwork(variant=1))
    saved = backend.books.save_layout(project.id, engine.master_layout([first.id, second.id]))

    data = saved.data
    assert (data["font_family"], data["font_size"], data["text_color"]) == ("eb_garamond", 20, "#503C2C")
    assert (data["text_align"], data["line_spacing"]) == ("left", 1.4)
    assert data["text_zone"] == {"left": 6.0, "right": 32.0, "top": 12.0, "bottom": 88.0}
    assert {key: value["template"] for key, value in data["scenes"].items()} == {
        str(first.id): "master_spread",
        str(second.id): "master_spread",
    }
    assert all(value["text_zone"] is None for value in data["scenes"].values())  # het tekstvak van het boek
    typography = engine.book_typography(data)
    assert typography == Typography("eb_garamond", 20.0, BROWN, "left", 1.4)
    assert typography.body == MASTER_BODY
    assert [typography.face(style) for style in fonts.STYLES] == ["eb_garamond-regular", "eb_garamond-italic", "eb_garamond-bold"]

    # Wat je terugkrijgt is een eigen kopie: aanpassen verandert de standaard van de Master niet.
    mine = engine.master_layout([first.id])
    mine["text_zone"]["right"] = 45.0
    mine["cover"]["color"] = "#FFFFFF"
    assert engine.master_layout()["text_zone"] == MASTER_TEXT_ZONE == MASTER_BOOK_LAYOUT["text_zone"]
    assert engine.master_layout()["cover"] == DEFAULT_BOOK_LAYOUT["cover"]
    assert engine.master_layout()["scenes"] == {}


def test_master_values_are_choices_the_layout_accepts() -> None:
    assert MASTER_TEMPLATE in LAYOUT_TEMPLATES
    assert layout.TEMPLATE_PAGES[MASTER_TEMPLATE] == 2
    assert set(MASTER_FONT_SIZES) <= set(LAYOUT_FONT_SIZES)
    assert MASTER_FONT_SIZES == (18, 19, 20, 21, 22)  # het bereik van de Master, met 20 pt als proefbasis
    assert normalize_layout(MASTER_BOOK_LAYOUT) == MASTER_BOOK_LAYOUT


def test_typography_is_stored_clean() -> None:
    zone = {"left": "6", "right": 32, "top": 12.004, "bottom": 88}
    clean = normalize_layout({"text_color": " #503c2c ", "line_spacing": "1,4", "font_size": 19, "text_zone": zone})

    assert clean["text_color"] == "#503C2C"
    assert clean["line_spacing"] == 1.4
    assert clean["font_size"] == 19
    assert clean["text_zone"] == {"left": 6.0, "right": 32.0, "top": 12.0, "bottom": 88.0}


ZONE = {"left": 6, "right": 32, "top": 12, "bottom": 88}


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ({"font_family": "comic_sans"}, "Ongeldige waarde voor het lettertype"),
        ({"font_family": None}, "Ongeldige waarde voor het lettertype"),
        ({"text_color": "bruin"}, "De tekstkleur moet een kleurcode zijn zoals #503C2C"),
        ({"text_color": "#503C2"}, "De tekstkleur moet een kleurcode zijn"),
        ({"text_align": "justify"}, "Ongeldige waarde voor de uitlijning van de tekst"),
        ({"line_spacing": 0.9}, "De regelafstand moet tussen 1 en 2 liggen"),
        ({"line_spacing": 2.5}, "De regelafstand moet tussen 1 en 2 liggen"),
        ({"line_spacing": "ruim"}, "De regelafstand moet een getal zijn"),
        ({"line_spacing": True}, "De regelafstand moet een getal zijn"),
        ({"line_spacing": float("nan")}, "De regelafstand moet een getal zijn"),
        ({"font_size": 17}, "De lettergrootte moet een van deze waarden zijn: 14, 16, 18, 19, 20, 21, 22"),
        ({"text_zone": "links"}, "Het tekstvak is ongeldig"),
        ({"text_zone": {"left": 6, "right": 32, "top": 12}}, "Het tekstvak is niet compleet: onder ontbreekt"),
        ({"text_zone": {**ZONE, "width": 26}}, "Onbekende instellingen voor het tekstvak: width"),
        ({"text_zone": {**ZONE, "left": "veel"}}, "Het tekstvak (links) moet een getal zijn"),
        ({"text_zone": {**ZONE, "left": -1}}, "alle maten tussen 0 en 100 procent"),
        ({"text_zone": {**ZONE, "bottom": 101}}, "alle maten tussen 0 en 100 procent"),
        ({"text_zone": {**ZONE, "right": 12}}, "te klein of staat binnenstebuiten"),
        ({"text_zone": {**ZONE, "left": 40, "right": 30}}, "te klein of staat binnenstebuiten"),
        ({"text_zone": {**ZONE, "top": 60, "bottom": 65}}, "te klein of staat binnenstebuiten"),
        ({"text_zone": {**ZONE, "right": 55}}, "loopt over de vouw (50 procent)"),
    ],
)
def test_typography_that_cannot_be_right_is_refused(change: dict, words: str) -> None:
    with pytest.raises(ValidationError) as refused:
        normalize_layout(change)
    assert words in str(refused.value)


def test_text_zone_may_end_at_the_fold_or_lie_on_the_right_page() -> None:
    """Over de vouw heen mag niet; tot aan de vouw of helemaal rechts mag wel (de controle waarschuwt dan)."""
    assert normalize_layout({"text_zone": {**ZONE, "right": 50}})["text_zone"]["right"] == 50.0
    assert normalize_layout({"text_zone": {**ZONE, "left": 50, "right": 80}})["text_zone"]["left"] == 50.0
    assert normalize_layout({"text_zone": {**ZONE, "left": 68, "right": 94}})["text_zone"]["right"] == 94.0


def test_scene_can_have_its_own_text_zone(backend: Backend, project: Project) -> None:
    scenes = make_master_book(backend, project, [STORY, STORY], zones={1: {"left": 8, "right": 36, "top": 20, "bottom": 80}})
    data = backend.books.get_layout(project.id).data

    assert data["scenes"][str(scenes[0].id)]["text_zone"] is None
    assert data["scenes"][str(scenes[1].id)]["text_zone"] == {"left": 8.0, "right": 36.0, "top": 20.0, "bottom": 80.0}
    plan = engine.build_plan(backend, project.id)
    frames = {page.number: page.guides.text_zones for page in plan.interior.pages if page.guides.text_zones}
    assert sorted(frames) == [2, 4]  # op de linkerpagina van elke dubbele pagina
    assert sides(frames[2][0]) == pytest.approx(sides(MASTER_FRAME))
    assert sides(frames[4][0]) == pytest.approx((3 + 0.08 * 420, 3 + 0.20 * 210, 0.28 * 420, 0.60 * 210))

    # Ook het tekstvak van een scène wordt gecontroleerd, met de scène erbij in de melding.
    settings, _saved = engine.current_settings(backend, project.id)
    settings["scenes"][str(scenes[1].id)]["text_zone"] = {"left": 30, "right": 60, "top": 20, "bottom": 80}
    with pytest.raises(ValidationError) as refused:
        backend.books.save_layout(project.id, settings)
    assert f"Het tekstvak van scène {scenes[1].id} loopt over de vouw" in str(refused.value)


@pytest.mark.parametrize("template", ["spread", "image_left", "image_right", "page"])
def test_own_text_zone_of_a_scene_without_the_master_layout_is_reported_not_ignored(
    backend: Backend, project: Project, template: str
) -> None:
    """Een eigen tekstvak geldt alleen bij de Master-indeling. Bij een andere indeling zegt de controle dat.

    Gevonden bij de onafhankelijke controle: het tekstvak werd opgeslagen maar zonder melding genegeerd.
    Het blijft bewaard (er wordt niets weggegooid), zodat het weer geldt als de scène terug gaat naar de Master.
    """
    zone = {"left": 8.0, "right": 30.0, "top": 20.0, "bottom": 80.0}
    scenes = make_master_book(backend, project, [STORY, STORY], zones={0: zone})
    settings = backend.books.get_layout(project.id).data
    settings["scenes"][str(scenes[0].id)]["template"] = template
    saved = backend.books.save_layout(project.id, settings)
    assert saved.data["scenes"][str(scenes[0].id)]["text_zone"] == zone

    plan = engine.build_plan(backend, project.id)
    (unused,) = findings(plan, "text_zone_unused")
    assert (unused.severity, unused.scene_id, unused.page) == (engine.WARNING, scenes[0].id, 2)
    assert f"“{LAYOUT_TEMPLATES[template]}”" in unused.message
    assert "wordt niet gebruikt" in unused.message
    assert not unused.blocking  # een waarschuwing: het boek kan er gewoon mee gedrukt worden
    # De tekst staat op de vaste plek van die indeling, niet in het tekstvak.
    assert all(not page.guides.text_zones for page in plan.interior.pages if page.scene_id == scenes[0].id)

    # Ook als geen enkele scène de Master-indeling meer heeft.
    settings["scenes"][str(scenes[1].id)]["template"] = template
    backend.books.save_layout(project.id, settings)
    assert [finding.scene_id for finding in findings(engine.build_plan(backend, project.id), "text_zone_unused")] == [
        scenes[0].id
    ]

    # Terug naar de Master: het bewaarde tekstvak geldt weer, en de melding is weg.
    for scene in scenes:
        settings["scenes"][str(scene.id)]["template"] = MASTER_TEMPLATE
    backend.books.save_layout(project.id, settings)
    plan = engine.build_plan(backend, project.id)
    assert findings(plan, "text_zone_unused") == []
    frame = next(page.guides.text_zones[0] for page in plan.interior.pages if page.scene_id == scenes[0].id and page.guides.text_zones)
    assert frame.w == pytest.approx(0.22 * 420)


def test_layout_saved_before_the_typography_existed_still_works(backend: Backend, project: Project, monkeypatch) -> None:
    """Een opmaak van vroeger (zonder lettertype, kleur, uitlijning, regelafstand en tekstvak) blijft wat hij was."""
    allow_small_books(monkeypatch)  # pakket L2 (N4): anders telt ook het paginaminimum (24) als fout
    scenes = make_book(backend, project, ["spread", "image_left"], font_size=18)
    insert_old_layout(backend, project.id, backend.books.get_layout(project.id).data)
    # Uitgebreid (ronde 5a): ook wat er voor Standaard V2 bij kwam, noemt zo'n oude opmaak niet.
    v2_keys = ("format", "portrait", "search", "talk", "colophon")
    new_keys = ("font_family", "text_color", "text_align", "line_spacing", "text_zone", *v2_keys)
    old = stored_layouts(backend, project.id)[-1]
    assert not set(new_keys) & set(old)
    assert all(not {"text_zone", "emphasis"} & set(scene) for scene in old["scenes"].values())

    # In de database blijft de oude versie wat hij was, maar wie hem leest, ziet de typografie waarmee hij
    # gezet werd. Zo kan "Terugzetten" hem ook echt terugzetten (zie de test hieronder).
    stored = backend.books.get_layout(project.id)
    assert [stored.data[key] for key in new_keys[:5]] == ["andika", "#000000", "center", 1.5, MASTER_TEXT_ZONE]
    assert {key: stored.data[key] for key in v2_keys} == {key: DEFAULT_BOOK_LAYOUT[key] for key in v2_keys}
    assert stored.data["format"] == "free"
    assert stored.data["scenes"][str(scenes[0].id)]["text_zone"] is None
    assert stored.data["scenes"][str(scenes[0].id)]["emphasis"] == []
    assert {key: value for key, value in stored.data.items() if key not in new_keys and key != "scenes"} == {
        key: value for key, value in old.items() if key != "scenes"
    }
    assert backend.books.layout_history(project.id)[0] == stored == backend.books.get_layout_version(stored.id)
    # Het tekstvak dat erbij komt, is een eigen kopie: wie hem wijzigt, wijzigt niet de standaard.
    stored.data["text_zone"]["left"] = 1.0
    assert DEFAULT_BOOK_LAYOUT["text_zone"] == MASTER_TEXT_ZONE

    settings, saved = engine.current_settings(backend, project.id)
    assert saved == backend.books.get_layout(project.id)
    assert [settings[key] for key in new_keys[:4]] == ["andika", "#000000", "center", 1.5]
    plan = engine.build_plan(backend, project.id)
    assert plan.errors == []
    assert {text.style for _page, text in story_texts(plan)} == {TextStyle("regular", 18.0, BLACK)}

    # Opnieuw opslaan zonder iets te wijzigen maakt geen nieuwe versie (de regel van het datamodel) ...
    assert backend.books.save_layout(project.id, settings) == saved
    assert len(backend.books.layout_history(project.id)) == 2
    # ... en een echte wijziging wel; die versie heeft de typografie er dan uitgeschreven bij.
    changed = backend.books.save_layout(project.id, {**settings, "text_color": "#503C2C"})
    assert changed.version_no == saved.version_no + 1
    assert changed.data["font_family"] == "andika"
    assert stored_layouts(backend, project.id)[-1]["font_family"] == "andika"


def old_client_layout(settings: dict, **changes) -> dict:
    """Wat een scherm of programma opslaat dat de typografie-instellingen nog niet kent.

    Zo deed het Production Lab het tot deze wijziging: alleen de instellingen uit zijn formulier.
    """
    data = {key: settings[key] for key in ("page_count", "font_size", "title", "subtitle", "dedication")}
    data.update({key: settings[key] for key in ("closing_text", "back_text", "cover")})
    data["scenes"] = {
        key: {name: scene[name] for name in ("template", "text_page", "text_place", "text_style")}
        for key, scene in settings["scenes"].items()
    }
    return {**data, **changes}


def test_saving_without_the_typography_never_silently_resets_a_master_book(backend: Backend, project: Project) -> None:
    """Een opslag zonder de typografie zou een Master-boek terugzetten naar Andika, zwart, gecentreerd: geweigerd.

    Gevonden bij de onafhankelijke controle: het Production Lab stuurde alleen zijn eigen velden mee, en elke
    opslag (bijvoorbeeld van de voorgestelde lettergrootte) zette de typografie en een eigen tekstvak
    ongemerkt terug. Het scherm stuurt nu alles mee; de backend weigert bovendien zo'n opslag van elk ander
    scherm of programma.
    """
    zone = {"left": 8.0, "right": 34.0, "top": 15.0, "bottom": 85.0}
    scenes = make_master_book(backend, project, [STORY, STORY], zones={1: zone})
    before = backend.books.get_layout(project.id)
    events = len(backend.projects.events(project.id))

    with pytest.raises(ValidationError) as refused:
        backend.books.save_layout(project.id, old_client_layout(before.data, font_size=19))
    message = str(refused.value)
    assert message.startswith("De opmaak is niet opgeslagen, want het lettertype (EB Garamond), de tekstkleur (#503C2C), ")
    assert "de uitlijning (links uitgelijnd, rechts vrij), de regelafstand (1,4) en het eigen tekstvak van scène" in message
    assert f"scène {scenes[1].id} ontbreken" in message
    assert "stilletjes" in message
    # Er is niets opgeslagen en niets in het logboek gekomen.
    assert backend.books.layout_history(project.id) == [before]
    assert len(backend.projects.events(project.id)) == events

    # Ontbreekt alleen het eigen tekstvak van een scène, dan ook niet.
    data = copy.deepcopy(before.data)
    del data["scenes"][str(scenes[1].id)]["text_zone"]
    with pytest.raises(ValidationError, match=f"want het eigen tekstvak van scène {scenes[1].id} ontbreekt"):
        backend.books.save_layout(project.id, data)

    # Met de hele opmaak erbij verandert alleen wat er veranderd is.
    after = backend.books.save_layout(project.id, {**before.data, "font_size": 19})
    assert after.version_no == before.version_no + 1
    assert {key: value for key, value in after.data.items() if after.data[key] != before.data[key]} == {"font_size": 19}
    plan = engine.build_plan(backend, project.id)
    assert {text.style for _page, text in story_texts(plan)} == {dataclasses.replace(MASTER_BODY, size_pt=19.0)}
    assert findings(plan, "master_typography") == []


def test_a_missing_setting_is_still_fine_when_nothing_would_be_lost(backend: Backend, project: Project) -> None:
    """Een boek met de standaardtypografie verliest niets: daar mag een instelling gewoon ontbreken (zoals altijd)."""
    make_book(backend, project, ["spread"], font_size=18)
    before = backend.books.get_layout(project.id)

    after = backend.books.save_layout(project.id, old_client_layout(before.data, font_size=20))
    assert (after.version_no, after.data["font_size"], after.data["font_family"]) == (2, 20, "andika")
    # Wie de standaard uitdrukkelijk kiest, zet niets stilletjes terug: dat mag ook bij een Master-boek.
    master_project = backend.projects.create("Master-boek", "Fictief")
    make_master_book(backend, master_project, [STORY], confirm=False)
    current = backend.books.get_layout(master_project.id).data
    plain = {"font_family": "andika", "text_color": "#000000", "text_align": "center", "line_spacing": 1.5}
    chosen = backend.books.save_layout(master_project.id, {**old_client_layout(current), **plain})
    assert {key: chosen.data[key] for key in plain} == plain


def test_restoring_a_version_from_before_the_typography_brings_back_its_own_typography(
    backend: Backend, project: Project
) -> None:
    """Terugzetten van een oude versie (zonder typografie-instellingen) geeft het boek weer Andika, zwart, gecentreerd.

    Ook als het boek intussen in EB Garamond staat: de oude versie wordt gelezen mét de typografie waarmee hij
    gezet werd, dus de weigering van een onvolledige opslag hierboven speelt hier niet.
    """
    scenes = make_book(backend, project, ["spread", "spread"], font_size=18)
    insert_old_layout(backend, project.id, backend.books.get_layout(project.id).data)
    old = backend.books.get_layout(project.id)
    master = backend.books.save_layout(project.id, {**engine.master_layout(scene.id for scene in scenes), "cover": old.data["cover"]})
    assert master.data["font_family"] == "eb_garamond"

    restored = backend.books.save_layout(project.id, backend.books.layout_history(project.id)[1].data)
    assert restored.version_no == master.version_no + 1
    assert restored.data == old.data
    assert stored_layouts(backend, project.id)[-1] == old.data  # nu met de typografie uitgeschreven
    plan = engine.build_plan(backend, project.id)
    assert {text.style for _page, text in story_texts(plan)} == {TextStyle("regular", 18.0, BLACK)}


# ------------------------------------------------ de indeling van de Master


def source_x(placed, page_x: float) -> float:
    """Welke plek in het bronbeeld (0..1, van links naar rechts) ligt op deze plek op de pagina?"""
    start, _top, end, _bottom = placed.crop
    return start + (page_x - placed.visible.x) / placed.visible.w * (end - start)


def millimetres_per_pixel(placed) -> tuple[float, float]:
    """De schaal waarop het beeld wordt afgedrukt, horizontaal en verticaal. Niet vervormd = allebei gelijk."""
    left, top, right, bottom = placed.crop
    return placed.visible.w / ((right - left) * placed.image.width), placed.visible.h / ((bottom - top) * placed.image.height)


@pytest.mark.parametrize("change", [{}, NOT_SQUARE], ids=["portal", "niet-vierkant"])
def test_master_spread_is_one_artwork_across_both_pages(backend: Backend, project: Project, change: dict, monkeypatch) -> None:
    allow_small_books(monkeypatch)  # pakket L2 (N4): anders telt ook het paginaminimum (24) als fout
    make_master_book(backend, project, [STORY], confirm=False)
    confirm_spec(backend, **change)
    plan = engine.build_plan(backend, project.id)
    spec = plan.book.spec
    left_page, right_page = plan.interior.pages[1], plan.interior.pages[2]
    (left,), (right,) = left_page.images, right_page.images

    assert (left_page.template, right_page.template) == (MASTER_TEMPLATE, MASTER_TEMPLATE)
    assert (left_page.side, right_page.side) == ("left", "right")
    assert left.image.id == right.image.id  # één beeld, over twee pagina's
    # Het vlak van de illustratie is de hele dubbele pagina, met de afloop aan de buitenkanten erbij ...
    assert left.frame.w == right.frame.w == spec.spread_width_mm == 2 * spec.trim_width_mm + 2 * spec.bleed_x_mm
    assert left.frame.h == right.frame.h == spec.page_height_mm
    # ... en elke pagina is er helemaal mee gevuld, tot en met de afloop.
    assert sides(left.visible) == sides(right.visible) == (0.0, 0.0, spec.page_width_mm, spec.page_height_mm)
    # Het midden van de illustratie ligt op beide pagina's precies op de vouw.
    assert source_x(left, spec.bleed_x_mm + spec.trim_width_mm) == pytest.approx(0.5)
    assert source_x(right, spec.bleed_x_mm) == pytest.approx(0.5)

    # Een beeld van 2:1 wordt op de hoogte gepast (216 mm hoog, dus 432 mm breed): boven en onder valt niets
    # weg, links en rechts een smalle strook buiten de afloop (3 mm bij de maten uit de portal).
    outside = (2 * spec.page_height_mm - spec.spread_width_mm) / 2
    assert outside == pytest.approx(1.0 if change else 3.0)
    assert (left.crop[1], left.crop[3]) == pytest.approx((0, 1))
    assert left.crop[0] == pytest.approx(outside / (2 * spec.page_height_mm))
    assert right.crop[2] == pytest.approx(1 - outside / (2 * spec.page_height_mm))
    assert left.cropped_share == pytest.approx(1 - spec.spread_width_mm / (2 * spec.page_height_mm))
    # Bijgesneden, niet vervormd en niet vergroot: dezelfde schaal in beide richtingen, en precies 150 DPI.
    for placed in (left, right):
        horizontal, vertical = millimetres_per_pixel(placed)
        assert horizontal == pytest.approx(vertical)
        assert placed.dpi == pytest.approx(MASTER_150[1] / (spec.page_height_mm / 25.4))
        assert placed.dpi >= spec.dpi_min

    # De tekst staat op de linkerpagina, zonder vlak eronder; de rechterpagina is alleen beeld.
    assert (len(left_page.texts), right_page.texts) == (1, ())
    assert left_page.panels == right_page.panels == ()
    assert left_page.background is None
    assert (len(left_page.guides.text_zones), right_page.guides.text_zones) == (1, ())
    assert plan.errors == []
    # Aangepast (pakket L2, N4): het boekje volgt de inhoud (4 pagina's); het werkdoel van 24 is een gegeven,
    # het verschil een waarschuwing (page_target_missed). Vroeger vulden lege pagina's het aan tot 24.
    assert set(codes(plan.warnings)) == {"blank_pages", "image_below_target_resolution", "page_target_missed"}


def test_pixels_for_a_master_artwork_come_from_the_print_spec(backend: Backend, project: Project) -> None:
    """Hoeveel pixels een beeld van 2:1 nodig heeft, volgt uit ``printspec.pixels_for`` (naar boven afgerond)."""
    spec = engine.DEFAULT_SPEC
    assert MASTER_150 == (2 * pixels_for(spec.page_height_mm, 150), pixels_for(spec.page_height_mm, 150))
    make_master_book(backend, project, [STORY])
    plan = engine.build_plan(backend, project.id)

    (warning,) = [finding for finding in findings(plan, "image_below_target_resolution") if finding.page == 2]
    # Aangescherpt (pakket L2, INT2-SR2-06): het advies was 5032 × 2552, en dat is geen 2:1. Een beeld voor de
    # Master is altijd 2:1 en wordt op de hoogte gepast: de hoogte van de pagina op 300 DPI, en tweemaal die breedte.
    needed = f"{2 * pixels_for(spec.page_height_mm, 300)} × {pixels_for(spec.page_height_mm, 300)} pixels"
    assert needed == "5104 × 2552 pixels"
    assert needed in warning.message
    assert "2552 × 1276 pixels" in warning.message  # het beeld zelf

    # Eén pixel te laag is onder het minimum: dat blokkeert, er wordt niets opgerekt.
    scene, _image = add_scene(backend, project, "Te klein", STORY, data=master_artwork((2400, 1200)))
    settings, _saved = engine.current_settings(backend, project.id)
    settings["scenes"][str(scene.id)] = {"template": MASTER_TEMPLATE}
    backend.books.save_layout(project.id, settings)
    plan = engine.build_plan(backend, project.id)
    (error,) = findings(plan, "image_low_resolution")
    assert (error.page, error.blocking) == (4, True)
    assert "141 DPI" in error.message
    assert "minstens 2552 × 1276 pixels" in error.message  # pakket L2 (INT2-SR2-06): ook het minimum is 2:1 (was 2516 × 1276)
    small = plan.interior.pages[3].images[0]
    assert small.dpi == pytest.approx(1200 / (216 / 25.4))
    assert millimetres_per_pixel(small)[0] == pytest.approx(millimetres_per_pixel(small)[1])


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({}, (28.2, 28.2, 109.2, 159.6)),
        (NOT_SQUARE, (30.2, 28.2, 109.2, 159.6)),  # 5 mm afloop opzij: het vak schuift 2 mm mee
        # Een boek dat lager is dan breed: zou de code breedte en hoogte verwisselen, dan klopt dit niet.
        ({"trim_height_mm": 200.0, "page_height_mm": 206.0}, (28.2, 27.0, 109.2, 152.0)),
        ({"trim_width_mm": 200.0, "page_width_mm": 206.0}, (27.0, 28.2, 104.0, 159.6)),
    ],
    ids=["portal", "niet-vierkant", "lager-dan-breed", "smaller-dan-hoog"],
)
def test_text_frame_is_a_share_of_the_finished_spread(change: dict, expected: tuple) -> None:
    """6-32% van de breedte van twee bladzijden naast elkaar, 12-88% van de hoogte; de afloop telt niet mee."""
    spec = dataclasses.replace(engine.DEFAULT_SPEC, **change)
    index, frame = text_zone_frame(spec, MASTER_TEXT_ZONE)
    _page, trim, safe = page_boxes(spec, "left")

    assert index == 0  # de linkerpagina
    assert sides(frame) == pytest.approx(expected)
    assert safe.contains(frame)
    # Dezelfde marge links, boven en onder (12% van de hoogte is 6% van de dubbele breedte) ...
    margin = frame.x - trim.x
    assert margin == pytest.approx(0.06 * 2 * spec.trim_width_mm)
    if spec.trim_width_mm == spec.trim_height_mm:
        assert (frame.y - trim.y, trim.bottom - frame.bottom) == pytest.approx((margin, margin))
    # ... en ruim uit de buurt van de vouw: het vak eindigt op 32% van de breedte, de vouw ligt op 50%.
    assert trim.right - frame.right == pytest.approx(0.18 * 2 * spec.trim_width_mm)


def test_text_zone_can_lie_on_either_page_but_never_on_both() -> None:
    spec = dataclasses.replace(engine.DEFAULT_SPEC, **NOT_SQUARE)
    zone = {"left": 68.0, "right": 94.0, "top": 12.0, "bottom": 88.0}
    index, frame = text_zone_frame(spec, zone)

    assert index == 1  # de rechterpagina; die begint bij de vouw
    assert sides(frame) == pytest.approx((5 + 0.68 * 420 - 210, 28.2, 109.2, 159.6))
    _page, trim, _safe = page_boxes(spec, "right")
    assert trim.right - frame.right == pytest.approx(0.06 * 420)  # gespiegeld: dezelfde marge aan de buitenkant
    # Tot aan de vouw hoort bij de linkerpagina, vanaf de vouw bij de rechter.
    assert text_zone_frame(spec, {**zone, "left": 24.0, "right": 50.0})[0] == 0
    index, frame = text_zone_frame(spec, {**zone, "left": 50.0, "right": 76.0})
    assert (index, frame.x) == (1, pytest.approx(spec.bleed_x_mm))


def test_master_text_stands_in_the_text_zone_without_a_panel(backend: Backend, project: Project, monkeypatch) -> None:
    allow_small_books(monkeypatch)  # pakket L2 (N4): anders telt ook het paginaminimum (24) als fout
    text = (
        "Toen Vera wakker werd, was het al licht. Buiten zong een merel, hoog in de oude appelboom.\n\n"
        "“Wat fijn!” fluisterde ze. Vandaag ging ze met opa naar het bos."
    )
    make_master_book(backend, project, [text])
    plan = engine.build_plan(backend, project.id)
    page = plan.interior.pages[1]
    (placed,) = page.texts
    (zone,) = page.guides.text_zones
    (safe,) = page.guides.safe

    assert (placed.role, placed.style) == ("story", MASTER_BODY)  # EB Garamond 20 pt, donkerbruin, links, regelafstand 1,4
    assert placed.frame == zone
    assert sides(zone) == pytest.approx(sides(MASTER_FRAME))
    assert " ".join(placed.text.split()) == " ".join(text.split())  # precies de tekst van het manuscript
    assert len(placed.lines) >= 5
    assert {line.x_mm for line in placed.lines} == {zone.x}  # links uitgelijnd tegen de rand van het vak
    assert placed.box.cy == pytest.approx(zone.cy)  # het blok staat verticaal in het midden
    assert zone.contains(placed.box)
    assert safe.contains(placed.box)
    assert not placed.overflow
    assert page.guides.trim.right - placed.box.right > 70  # ver van de vouw
    assert page.panels == ()  # het ivoor hoort bij de illustratie: er wordt geen vlak onder de tekst gelegd
    assert plan.errors == []


def test_master_layout_follows_a_trim_that_is_not_square(backend: Backend, project: Project) -> None:
    """Rechtstreeks met een boek dat lager is dan breed (206 mm hoge pagina's): niets wordt vervormd."""
    make_master_book(backend, project, [STORY])
    book = engine.build_plan(backend, project.id).book
    spec = dataclasses.replace(book.spec, trim_height_mm=200.0, page_height_mm=206.0)
    interior = layout.build_interior(dataclasses.replace(book, spec=spec))
    page = interior.pages[1]
    (placed,) = page.images
    (text,) = page.texts

    assert (page.width_mm, page.height_mm) == (216.0, 206.0)
    assert sides(placed.frame) == (0.0, 0.0, 426.0, 206.0)
    # Nu is het beeld van 2:1 juist te hoog: het wordt op de breedte gepast en boven en onder bijgesneden.
    assert placed.crop[0] == pytest.approx(0)
    assert placed.crop[1] == pytest.approx(1 - placed.crop[3])
    assert 0.01 < placed.crop[1] < 0.03
    horizontal, vertical = millimetres_per_pixel(placed)
    assert horizontal == pytest.approx(vertical) == pytest.approx(426 / MASTER_150[0])
    assert sides(text.frame) == pytest.approx((28.2, 27.0, 109.2, 152.0))
    assert text.frame.contains(text.box)
    assert page.guides.safe[0].contains(text.box)


def test_title_closing_and_cover_use_the_letter_and_ink_of_the_book(backend: Backend, project: Project, monkeypatch) -> None:
    allow_small_books(monkeypatch)  # pakket L2 (N4): anders telt ook het paginaminimum (24) als fout
    make_master_book(
        backend,
        project,
        [STORY],
        title="Vera en de vos",
        subtitle="Een verhaal voor Vera",
        dedication="Voor Vera",
        closing_text="Dit boek is speciaal voor Vera gemaakt.",
        back_text="Vera gaat met opa naar het bos.",
    )
    plan = engine.build_plan(backend, project.id)
    title_page, closing_page = plan.interior.pages[0], plan.interior.pages[-1]

    assert [(text.role, text.style.font, text.style.color) for text in title_page.texts] == [
        ("title", "eb_garamond-bold", BROWN),
        ("subtitle", "eb_garamond-regular", BROWN),
        ("dedication", "eb_garamond-italic", BROWN),
    ]
    (closing,) = closing_page.texts
    assert (closing.role, closing.style.font, closing.style.color) == ("closing", "eb_garamond-italic", BROWN)
    # Titelpagina en slotpagina blijven gecentreerd, ook in een boek met links uitgelijnde verhaaltekst.
    for page in (title_page, closing_page):
        (safe,) = page.guides.safe
        assert all(line.x_mm + line.width_mm / 2 == pytest.approx(safe.cx) for text in page.texts for line in text.lines)

    # Het omslag: de letter van het boek. Op het donkere standaardomslag blijft de tekst wit ...
    cover = {text.role: text.style for text in plan.cover.texts}
    assert (cover["title"].font, cover["subtitle"].font, cover["back"].font) == ("eb_garamond-bold", GARAMOND, GARAMOND)
    assert {style.color for style in cover.values()} == {(1.0, 1.0, 1.0)}
    # ... en op een licht omslag (of een licht vlak) staat hij in de inkt van het boek, niet in zwart.
    settings, _saved = engine.current_settings(backend, project.id)
    settings["cover"].update(title_style="panel", color="#F4EDE0")
    backend.books.save_layout(project.id, settings)
    cover = {text.role: text.style for text in engine.build_plan(backend, project.id).cover.texts}
    assert {style.color for style in cover.values()} == {BROWN}
    assert plan.errors == []


def test_left_aligned_text_in_the_older_templates_is_centred_as_a_block(backend: Backend, project: Project) -> None:
    """Een boek in de letter van de Master met een bestaande indeling: de regels links gelijk, het blok in het midden."""
    text = PARAGRAPH + "\n\n“Zullen we?” fluisterde opa."
    first, _image = add_scene(backend, project, "Scène 1", text, size=PAGE_150)
    second, _image = add_scene(backend, project, "Scène 2", text, data=master_artwork())
    backend.books.save_layout(
        project.id,
        {**engine.master_layout(), "scenes": {first.id: {"template": "image_left"}, second.id: {"template": "spread"}}},
    )
    plan = engine.build_plan(backend, project.id)
    text_page, overlay_page = plan.interior.pages[2], plan.interior.pages[4]

    for page in (text_page, overlay_page):
        (placed,) = page.texts
        (safe,) = page.guides.safe
        assert placed.style == MASTER_BODY
        assert {line.x_mm for line in placed.lines} == {placed.box.x}  # links uitgelijnd
        assert placed.box.cx == pytest.approx(safe.cx)  # en als blok midden op de pagina
        assert safe.contains(placed.box)
        assert not placed.overflow
    (panel,) = overlay_page.panels
    assert panel.box.cx == pytest.approx(overlay_page.guides.safe[0].cx)
    assert text_page.panels == ()
    assert "text_overflow" not in codes(plan.errors)


def test_master_scene_without_text_or_without_image(backend: Backend, project: Project) -> None:
    scenes = make_master_book(backend, project, ["", STORY])
    extra, _image = add_scene(backend, project, "Zonder beeld", STORY, size=None)
    settings, _saved = engine.current_settings(backend, project.id)
    settings["scenes"][str(extra.id)] = {"template": MASTER_TEMPLATE}
    backend.books.save_layout(project.id, settings)
    plan = engine.build_plan(backend, project.id)
    pages = {page.number: page for page in plan.interior.pages}

    # Zonder tekst: alleen het beeld, met een waarschuwing (er is hier geen aparte tekstpagina die leeg blijft).
    (warning,) = findings(plan, "scene_without_text")
    assert (warning.scene_id, warning.message) == (scenes[0].id, "Deze scène heeft geen verhaaltekst.")
    assert pages[2].texts == pages[3].texts == ()
    assert (len(pages[2].images), len(pages[3].images)) == (1, 1)
    # Zonder beeld: een blokkerende fout; de tekst staat wel op zijn plaats, zodat de preview het boek laat zien.
    (error,) = findings(plan, "image_missing")
    assert (error.scene_id, error.page, error.blocking) == (extra.id, 6, True)
    assert pages[6].image_missing and pages[7].image_missing
    assert (len(pages[6].texts), pages[7].texts) == (1, ())
    assert "Hier ontbreekt de illustratie" in page_text(engine.render_interior(backend, plan, quality="preview"), 6)


def test_master_spread_must_start_on_a_left_page(backend: Backend, project: Project) -> None:
    single, _image = add_scene(backend, project, "Eén pagina", STORY, size=PAGE_150)
    double, _image = add_scene(backend, project, "Twee pagina's", STORY, data=master_artwork())
    templates = {single.id: {"template": "page"}, double.id: {"template": MASTER_TEMPLATE}}
    backend.books.save_layout(project.id, {**engine.master_layout(), "scenes": templates})
    plan = engine.build_plan(backend, project.id)

    (error,) = findings(plan, "spread_misaligned")
    assert (error.scene_id, error.page, error.blocking) == (double.id, 3, True)


# ------------------------------------- één lettergrootte voor het hele boek


def test_story_fits_says_per_scene_whether_the_text_fits_and_how_much_is_too_long(backend: Backend, project: Project) -> None:
    scenes = make_master_book(backend, project, [STORY, " ".join([SENTENCE] * 8), TOO_LONG_AT_20])
    plan = engine.build_plan(backend, project.id)
    short, medium, long = engine.story_fits(plan.interior)

    assert [(fit.scene_id, fit.template, fit.pages, fit.page, fit.fits) for fit in (short, medium, long)] == [
        (scenes[0].id, MASTER_TEMPLATE, (2, 3), 2, True),
        (scenes[1].id, MASTER_TEMPLATE, (4, 5), 4, True),
        (scenes[2].id, MASTER_TEMPLATE, (6, 7), 6, False),
    ]
    # Er is ruimte, dus breekt de korte tekst op drie regels zoals je hem voorleest (compact zijn het er twee).
    assert (short.line_count, short.excess_mm, short.excess_lines) == (3, 0.0, 0)
    (short_text,) = plan.interior.pages[1].texts
    assert [line.text for line in short_text.lines] == ["Mila loopt door de tuin.", "Pip, haar knuffelvos,", "gaat mee onder haar arm."]
    assert (medium.excess_mm, medium.excess_lines) == (0.0, 0)
    assert [fit.frame_height_mm for fit in (short, medium, long)] == pytest.approx([159.6] * 3)
    # 16 regels en twee alineawitten van een halve regel: 17 regelhoogten van 28 pt, en het vak is 159,6 mm hoog.
    assert long.line_count == 16
    assert long.height_mm == pytest.approx(17 * 28 / MM)
    assert long.excess_mm == pytest.approx(17 * 28 / MM - 159.6)
    assert (round(long.excess_mm, 1), long.excess_lines, long.too_wide) == (8.3, 1, ())


def test_text_that_is_too_long_blocks_the_export_and_names_the_spread(backend: Backend, project: Project) -> None:
    scenes = make_master_book(backend, project, [STORY, TOO_LONG_AT_20])
    plan = engine.build_plan(backend, project.id)

    (finding,) = findings(plan, "text_overflow")
    assert finding.blocking
    assert (finding.page, finding.scene_id, finding.where) == (4, scenes[1].id, "Pagina 4 · Scène 2")
    for words in (
        "De verhaaltekst van pagina 4–5 past niet in het tekstvak",  # welke dubbele pagina
        "bij 20 pt is hij 8,3 mm te hoog (1 regel te veel)",  # hoeveel te lang
        "De tekst heeft 167,9 mm nodig en het tekstvak is 159,6 mm hoog",
        "Maak het tekstvak van deze scène groter",  # eerst het tekstvak of de tekst, niet de letter
        "laat de tekst herzien en goedkeuren",
        "bij 19 pt past de tekst van alle scènes",  # het voorstel voor het hele boek
        "er wordt niets vanzelf verkleind",
    ):
        assert words in finding.message
    assert not plan.can_export
    # Aangescherpt bij de integratie met de exportpoort (bevinding O2): exporteren gaat alleen nog met de
    # naam van wie exporteert. De te lange tekst houdt de poging tegen, en de poging staat met die reden vast.
    with pytest.raises(engine.ExportBlocked) as blocked:
        engine.export_final(backend, project.id, actor=TEST_ACTOR)
    assert blocked.value.attempt.status == "blocked"
    assert "text_overflow" in [reason["code"] for reason in blocked.value.attempt.reasons]

    # Er is niets stilletjes aangepast: elke tekst staat op 20 pt, ook de te lange, en die staat er helemaal.
    assert {text.style.size_pt for _page, text in story_texts(plan)} == {20.0}
    (too_long,) = plan.interior.pages[3].texts
    assert too_long.overflow
    assert " ".join(too_long.text.split()) == " ".join(TOO_LONG_AT_20.split())
    assert backend.books.get_layout(project.id).data["font_size"] == 20
    assert len(backend.books.layout_history(project.id)) == 1


def test_proposed_font_size_is_the_largest_at_which_every_spread_fits(backend: Backend, project: Project, monkeypatch) -> None:
    allow_small_books(monkeypatch)  # pakket L2 (N4): anders telt ook het paginaminimum (24) als fout
    make_master_book(backend, project, [STORY, TOO_LONG_AT_20, FITS_UP_TO_21])
    plan = engine.build_plan(backend, project.id)
    advice = engine.propose_font_size(plan.book)

    assert (advice.current, advice.fits, advice.proposed) == (20, False, 19)
    assert advice.sizes == (22, 21, 20, 19, 18)  # het bereik van de Master, van groot naar klein
    assert [(fit.pages, fit.excess_lines) for fit in advice.overflowing] == [((4, 5), 1)]
    # Het is een voorstel: de opmaak is niet veranderd.
    assert plan.book.settings["font_size"] == 20
    assert len(backend.books.layout_history(project.id)) == 1

    # Wie het voorstel overneemt, slaat het op voor het hele boek. Daarna past alles, overal in dezelfde grootte.
    settings, _saved = engine.current_settings(backend, project.id)
    backend.books.save_layout(project.id, {**settings, "font_size": advice.proposed})
    plan = engine.build_plan(backend, project.id)
    assert findings(plan, "text_overflow") == []
    assert {text.style.size_pt for _page, text in story_texts(plan)} == {19.0}
    assert all(fit.fits for fit in engine.story_fits(plan.interior))
    assert plan.can_export
    # Nu alles past, is het voorstel de grootste grootte die nog past: dat is hier 19 pt zelf.
    again = engine.propose_font_size(plan.book)
    assert (again.current, again.fits, again.proposed, again.overflowing) == (19, True, 19, ())


def test_proposal_stays_inside_the_range_it_is_given(backend: Backend, project: Project) -> None:
    make_master_book(backend, project, [FITS_UP_TO_21])
    book = engine.build_plan(backend, project.id).book

    # Alles past bij 20 pt; binnen het bereik van de Master zou 21 pt ook nog kunnen, 22 pt niet meer.
    advice = engine.propose_font_size(book)
    assert (advice.current, advice.fits, advice.proposed) == (20, True, 21)
    # Een eigen bereik: alleen die groottes worden onderzocht (ook halve punten).
    assert engine.propose_font_size(book, sizes=(22,)).proposed is None
    assert engine.propose_font_size(book, sizes=[18, 20.5, 22]).proposed == 20.5
    assert engine.propose_font_size(book, sizes=[18, 20.5, 22]).sizes == (22, 20.5, 18)


def test_when_no_size_of_the_master_fits_the_check_says_so(backend: Backend, project: Project) -> None:
    make_master_book(backend, project, [STORY, FITS_NOWHERE, FITS_ONLY_AT_18])
    plan = engine.build_plan(backend, project.id)
    advice = engine.propose_font_size(plan.book)

    assert (advice.fits, advice.proposed) == (False, None)
    assert [fit.pages for fit in advice.overflowing] == [(4, 5), (6, 7)]
    found = findings(plan, "text_overflow")
    assert [finding.page for finding in found] == [4, 6]
    no_size = "Bij geen enkele lettergrootte van de Master (18 t/m 22 pt) past alle tekst"
    assert all(no_size in finding.message for finding in found)
    assert "26 regels te veel" in found[0].message
    assert "3 regels te veel" in found[1].message

    # Zonder de tekst die nergens past, is 18 pt het voorstel: de grootste waarbij de rest wél past.
    scene = backend.scenes.list(project.id)[1]
    backend.scenes.update(scene.id, scene.title, STORY, scene.illustration_brief, scene.entity_ids)
    plan = engine.build_plan(backend, project.id)
    assert engine.propose_font_size(plan.book).proposed == 18
    (finding,) = findings(plan, "text_overflow")
    assert "bij 18 pt past de tekst van alle scènes" in finding.message

    # Een woord dat breder is dan het tekstvak, past bij geen enkele grootte. De melding over de te lange
    # tekst zegt er dan bij dat dát de oorzaak is, en niet de lengte van de eigen tekst.
    backend.scenes.update(scene.id, scene.title, "Kijk: " + "o" * 80, scene.illustration_brief, scene.entity_ids)
    plan = engine.build_plan(backend, project.id)
    assert engine.propose_font_size(plan.book).proposed is None
    too_wide, too_long = sorted(findings(plan, "text_overflow"), key=lambda finding: "breder dan de tekstkolom" not in finding.message)
    assert (too_wide.page, too_long.page) == (4, 6)
    assert "is breder dan de tekstkolom" in too_wide.message
    assert no_size in too_long.message
    assert "ook een woord dat breder is dan zijn tekstvak" in too_long.message


def test_one_font_size_counts_for_every_template_in_the_book(backend: Backend, project: Project) -> None:
    """Ook een scène met een bestaande indeling telt mee: het boek houdt één lettergrootte."""
    scenes = make_master_book(backend, project, [STORY, " ".join([SENTENCE] * 9)])
    settings, _saved = engine.current_settings(backend, project.id)
    settings["scenes"][str(scenes[1].id)] = {"template": "spread"}  # tekst in het beeld: daar past veel minder
    backend.books.save_layout(project.id, settings)
    plan = engine.build_plan(backend, project.id)

    fits = engine.story_fits(plan.interior)
    assert [(fit.template, fit.fits) for fit in fits] == [(MASTER_TEMPLATE, True), ("spread", False)]
    advice = engine.propose_font_size(plan.book)
    assert not advice.fits
    assert advice.proposed is None or advice.proposed < 20


def test_word_wider_than_the_text_zone_is_reported_once(backend: Backend, project: Project) -> None:
    make_master_book(backend, project, ["Kijk: " + "o" * 80])
    plan = engine.build_plan(backend, project.id)

    (finding,) = findings(plan, "text_overflow")
    assert "breder dan de tekstkolom" in finding.message
    assert finding.blocking
    assert not engine.story_fits(plan.interior)[0].fits


# --------------------------------------------- controles van de Master-indeling


@pytest.mark.parametrize(
    ("zone", "edge"),
    [
        ({"left": 24, "right": 50, "top": 12, "bottom": 88}, "vouw"),
        ({"left": 1, "right": 27, "top": 12, "bottom": 88}, "snijrand"),
    ],
    ids=["tot-in-de-vouw", "tegen-de-snijrand"],
)
def test_text_near_the_fold_or_the_trim_blocks_the_export(backend: Backend, project: Project, zone: dict, edge: str) -> None:
    scenes = make_master_book(backend, project, [" ".join([SENTENCE] * 4)], zones={0: zone})
    plan = engine.build_plan(backend, project.id)
    page = plan.interior.pages[1]
    (text,) = page.texts
    (safe,) = page.guides.safe

    assert not text.overflow  # de tekst past in zijn vak; het vak zelf ligt verkeerd
    if edge == "vouw":
        assert text.box.right > safe.right  # binnen 16 mm van de vouw
    else:
        assert text.box.x < safe.x  # binnen 12 mm van de snijlijn
    (finding,) = findings(plan, "text_in_unsafe_zone")
    assert finding.blocking
    assert (finding.page, finding.scene_id) == (2, scenes[0].id)
    assert "De verhaaltekst van pagina 2–3 staat in de onveilige rand" in finding.message
    assert "binnen 12 mm van de snijlijn of binnen 16 mm van de vouw" in finding.message
    assert not plan.can_export


def test_text_zone_that_reaches_into_the_margin_is_a_warning_while_the_text_is_safe(
    backend: Backend, project: Project, monkeypatch
) -> None:
    allow_small_books(monkeypatch)  # pakket L2 (N4): anders telt ook het paginaminimum (24) als fout
    zone = {"left": 6, "right": 32, "top": 2, "bottom": 88}  # het vak begint 4,2 mm onder de snijlijn
    make_master_book(backend, project, [" ".join([SENTENCE] * 4)], zones={0: zone})
    plan = engine.build_plan(backend, project.id)
    page = plan.interior.pages[1]

    assert page.guides.safe[0].contains(page.texts[0].box)  # de korte tekst staat midden in het vak: veilig
    assert findings(plan, "text_in_unsafe_zone") == []
    (warning,) = findings(plan, "text_zone_unsafe")
    assert not warning.blocking
    assert "Het tekstvak van pagina 2–3 loopt door tot in de onveilige rand" in warning.message
    assert plan.can_export


def test_too_long_text_is_not_also_blamed_on_the_place_of_the_zone(backend: Backend, project: Project, monkeypatch) -> None:
    """Een veel te lange tekst steekt uit zijn vak tot over de rand van de pagina: dat is één fout, met één oplossing."""
    allow_small_books(monkeypatch)  # pakket L2 (N4): anders telt ook het paginaminimum (24) als fout
    make_master_book(backend, project, [FITS_NOWHERE])
    plan = engine.build_plan(backend, project.id)
    (text,) = plan.interior.pages[1].texts

    assert not plan.interior.pages[1].box.contains(text.box)
    assert [finding.code for finding in plan.errors] == ["text_overflow"]


def test_text_zone_beyond_the_quiet_zone_is_a_warning(backend: Backend, project: Project, monkeypatch) -> None:
    allow_small_books(monkeypatch)  # pakket L2 (N4): anders telt ook het paginaminimum (24) als fout
    wide = {"left": 6, "right": 40, "top": 12, "bottom": 88}
    right_page = {"left": 68, "right": 94, "top": 12, "bottom": 88}
    scenes = make_master_book(backend, project, [STORY, STORY, STORY], zones={1: wide, 2: right_page})
    plan = engine.build_plan(backend, project.id)

    found = findings(plan, "text_zone_beyond_quiet_zone")
    # Het tekstvak van de Master (scène 1) blijft binnen de rustige zone; de twee andere niet.
    assert [(finding.scene_id, finding.page, finding.blocking) for finding in found] == [
        (scenes[1].id, 4, False),
        (scenes[2].id, 7, False),  # de tekst staat hier op de rechterpagina
    ]
    assert "loopt tot 40,3% van de breedte van de illustratie" in found[0].message
    assert "De rustige ivoren zone van de Master loopt tot 38%" in found[0].message
    assert (len(plan.interior.pages[5].texts), len(plan.interior.pages[6].texts)) == (0, 1)
    assert plan.can_export


def test_quiet_zone_is_measured_in_the_artwork_itself(backend: Backend, project: Project) -> None:
    """Een beeld dat breder is dan 2:1 wordt opzij bijgesneden: de geschilderde zone schuift dan naar links."""
    scene, _image = add_scene(backend, project, "Breed beeld", STORY, data=master_artwork((3828, 1276)))  # 3:1
    backend.books.save_layout(project.id, engine.master_layout([scene.id]))
    plan = engine.build_plan(backend, project.id)
    placed = plan.interior.pages[1].images[0]
    (text,) = plan.interior.pages[1].texts

    # Hetzelfde tekstvak (tot 32% van de pagina) reikt nu tot voorbij 38% van het beeld.
    assert source_x(placed, text.frame.right) * 100 == pytest.approx(38.3, abs=0.05)
    (warning,) = findings(plan, "text_zone_beyond_quiet_zone")
    assert "loopt tot 38,3% van de breedte van de illustratie" in warning.message
    (cropped,) = [finding for finding in findings(plan, "image_cropped") if finding.page == 2]
    assert "34%" in cropped.message
    assert millimetres_per_pixel(placed)[0] == pytest.approx(millimetres_per_pixel(placed)[1])  # bijgesneden, niet vervormd


#: Een beeld van 16:9 op de dubbele pagina van 426 × 216 mm wordt op de breedte gepast: 426 mm breed en
#: 239,6 mm hoog, dus boven en onder valt elk 11,8 mm weg.
WIDE_169 = (2276, 1280)
_HEIGHT_169 = WIDE_169[1] * 426 / WIDE_169[0]
_OFF_169 = (_HEIGHT_169 - 216) / 2


@pytest.mark.parametrize(
    ("change", "size", "expected"),
    [
        # 216 × 216 mm: het beeld van 2:1 is 432 × 216 mm; links en rechts valt 3 mm buiten de afloop. Het
        # tekstvak (6-32% van 420 mm, 12-88% van 210 mm) begint dus 3 + 3 + 25,2 = 31,2 mm van de linkerrand van
        # het beeld, en 3 + 25,2 = 28,2 mm van de bovenrand.
        ({}, MASTER_150, (31.2 / 432, 28.2 / 216, 140.4 / 432, 187.8 / 216)),
        # 220 mm breed met dezelfde snijmaat: de afloop opzij wordt 5 mm en het beeld valt opzij nog maar 1 mm weg.
        # Op de pagina ligt het tekstvak 2 mm verder naar rechts (30,2 mm), in het beeld op precies dezelfde plek.
        (NOT_SQUARE, MASTER_150, (31.2 / 432, 28.2 / 216, 140.4 / 432, 187.8 / 216)),
        # 16:9: niets valt opzij weg, maar boven en onder elk 11,8 mm.
        ({}, WIDE_169, (28.2 / 426, (28.2 + _OFF_169) / _HEIGHT_169, 137.4 / 426, (187.8 + _OFF_169) / _HEIGHT_169)),
    ],
    ids=["portal", "niet-vierkant", "16:9"],
)
def test_artwork_region_is_the_part_of_the_artwork_under_the_text_zone(
    backend: Backend, project: Project, change: dict, size: tuple[int, int], expected: tuple
) -> None:
    """Welke beeldpunten van het bronbeeld onder het tekstvak liggen, met de uitsnede verrekend."""
    scene, _image = add_scene(backend, project, "Scène", STORY, data=master_artwork(size))
    backend.books.save_layout(project.id, engine.master_layout([scene.id]))
    confirm_spec(backend, **change)
    plan = engine.build_plan(backend, project.id)
    page = plan.interior.pages[1]
    (placed,), (text,) = page.images, page.texts

    assert text.frame.x == pytest.approx(30.2 if change else 28.2)
    assert layout.artwork_region(placed, text.frame) == pytest.approx(expected)
    # Een vlak dat buiten het beeld op deze pagina ligt, heeft geen stuk van het beeld onder zich.
    assert layout.artwork_region(placed, Box(-20.0, 10.0, 15.0, 10.0)) is None


def test_painted_zone_under_the_text_is_measured_without_a_verdict(backend: Backend, project: Project) -> None:
    """Hoe licht en rustig de illustratie onder de tekst is: getallen, geen oordeel (spec 03, deel 11 punt 6).

    Gevonden bij de onafhankelijke controle: donkerbruine tekst op een donkerblauw beeld leverde geen enkele
    meting op. Afkeuren hoort bij de visuele controle (VS05), met een grens die nog op de layoutmaster moet
    worden afgesteld; de engine meet alleen.
    """
    light = make_master_book(backend, project, [STORY, STORY])
    light_plan = engine.build_plan(backend, project.id)
    dark_project = backend.projects.create("Donker proefbeeld", "Fictief")
    dark_scenes = make_master_book(backend, dark_project, [STORY, STORY], artwork=picture(MASTER_150, "#1B2A4E"), confirm=False)
    dark_plan = engine.build_plan(backend, dark_project.id)

    measured = engine.measure_text_zones(light_plan.interior.pages, backend.images.path)
    assert [(zone.scene_id, zone.page) for zone in measured] == [(light[0].id, 2), (light[1].id, 4)]
    for zone in measured:
        # Het ivoor van het proefbeeld (246, 239, 225) heeft een lichtheid van 94,6; het is effen, dus rustig.
        assert zone.text.lightness == pytest.approx(94.6, abs=0.6)
        assert zone.text.variation < 1.0
        assert zone.frame.lightness == pytest.approx(94.6, abs=0.6)
        assert zone.contrast == pytest.approx(9.07, abs=0.15)  # #503C2C op ivoor

    for zone in engine.measure_text_zones(dark_plan.interior.pages, backend.images.path):
        assert zone.text.lightness == pytest.approx(17.6, abs=0.6)  # donkerblauw (#1B2A4E)
        assert zone.contrast == pytest.approx(1.36, abs=0.05)
    # De meting zelf oordeelt niet. Aangescherpt (pakket L2, INT2-SR2-02): het oordeel staat nu in de controle
    # (engine/checks.py, contrast volgens WCAG, voorlopige grens 4,5 : 1): donkerbruine tekst op donkerblauw is per
    # scène één fout text_low_contrast. Verder krijgt het donkere boek precies dezelfde meldingen als het lichte.
    contrast = [finding for finding in dark_plan.findings if finding.code == "text_low_contrast"]
    assert [(finding.scene_id, finding.blocking) for finding in contrast] == [(scene.id, True) for scene in dark_scenes]
    assert "1,4 : 1" in contrast[0].message
    assert findings(light_plan, "text_low_contrast") == []
    assert sorted(code for code in codes(dark_plan.findings) if code != "text_low_contrast") == sorted(codes(light_plan.findings))

    # Een tekstvak dat tot in de geschilderde overgang loopt: onder het vak is het donkerder en onrustiger.
    wide = backend.projects.create("Breed tekstvak", "Fictief")
    make_master_book(backend, wide, [STORY], text_zone={"left": 6, "right": 48, "top": 12, "bottom": 88}, confirm=False)
    (zone,) = engine.measure_text_zones(engine.build_plan(backend, wide.id).interior.pages, backend.images.path)
    assert zone.frame.variation > 5 * max(zone.text.variation, 0.5)
    assert zone.frame.lightness < zone.text.lightness - 3


def test_typography_that_differs_from_the_master_is_a_warning(backend: Backend, project: Project, monkeypatch) -> None:
    allow_small_books(monkeypatch)  # pakket L2 (N4): anders telt ook het paginaminimum (24) als fout
    make_master_book(backend, project, [STORY])
    assert findings(engine.build_plan(backend, project.id), "master_typography") == []  # de Master zelf: niets te melden

    settings, _saved = engine.current_settings(backend, project.id)
    old = {"font_family": "andika", "font_size": 16, "text_color": "#000000", "text_align": "center", "line_spacing": 1.5}
    backend.books.save_layout(project.id, {**settings, **old})
    plan = engine.build_plan(backend, project.id)
    (warning,) = findings(plan, "master_typography")
    assert not warning.blocking
    assert (warning.page, warning.where) == (2, "Boek")
    for words in (
        "het lettertype is Andika en geen klassieke schreefletter",
        "de tekst is niet links uitgelijnd",
        "de lettergrootte is 16 pt",
    ):
        assert words in warning.message
    assert "regelafstand" not in warning.message  # 1,5 valt binnen de aanbeveling van de Master (1,3 tot 1,5)
    assert plan.can_export
    # De tekst staat dan gecentreerd in het tekstvak, in de oude letter: het mag, het is alleen niet de Master.
    (text,) = plan.interior.pages[1].texts
    assert text.style == TextStyle("regular", 16.0, BLACK)
    assert text.box.cx == pytest.approx(text.frame.cx)

    backend.books.save_layout(project.id, {**settings, "text_color": "#F0E0D0", "line_spacing": 1.8, "font_size": 22})
    (warning,) = findings(engine.build_plan(backend, project.id), "master_typography")
    assert "de regelafstand is 1,8 (aanbevolen: 1,3 tot 1,5)" in warning.message
    assert "de tekstkleur is licht" in warning.message
    assert "lettergrootte" not in warning.message  # 22 pt hoort nog bij de Master


def test_other_templates_in_a_master_book_are_a_warning(backend: Backend, project: Project) -> None:
    scenes = make_master_book(backend, project, [STORY, STORY, STORY])
    assert findings(engine.build_plan(backend, project.id), "master_mixed_templates") == []

    settings, _saved = engine.current_settings(backend, project.id)
    settings["scenes"][str(scenes[1].id)] = {"template": "spread"}
    backend.books.save_layout(project.id, settings)
    plan = engine.build_plan(backend, project.id)
    (warning,) = findings(plan, "master_mixed_templates")
    assert not warning.blocking
    assert warning.page == 4
    assert "1 scène heeft een andere indeling (pagina 4–5)" in warning.message

    # Een scène die er later bij komt, krijgt (zoals altijd) een standaardindeling: ook dat wordt zo zichtbaar.
    add_scene(backend, project, "Nieuw", STORY, data=master_artwork(variant=3))
    plan = engine.build_plan(backend, project.id)
    (warning,) = findings(plan, "master_mixed_templates")
    assert "2 scènes hebben een andere indeling (pagina 4–5, pagina 8–9)" in warning.message
    # Een boek zonder de Master-indeling krijgt deze controles niet.
    other = backend.projects.create("Een boek van vroeger", "Fictief testproject")
    make_book(backend, other, ["spread", "image_left"])
    assert not {"master_mixed_templates", "master_typography"} & set(codes(engine.build_plan(backend, other.id).findings))


# -------------------------------------------------------------------- de PDF

VERA = "Toen Vera wakker werd, was het al licht. Buiten zong een merel.\n\n“Wat fijn!” fluisterde ze."
_PDF_STRING = re.compile(rb"\((?:\\.|[^\\()])*\)")
#: De opdrachten waarmee een PDF een vorm tekent en vult (rechthoek, lijn, boog, vullen ...).
_PDF_SHAPE = re.compile(rb"(?<![\w.])(re|m|l|c|h|f|f\*|B|S|n)(?![\w.])")


def drawn_shapes(pdf: bytes, page_number: int) -> set[bytes]:
    """Welke teken-opdrachten voor vormen staan er op deze pagina? (De letters van de tekst zelf tellen niet mee.)"""
    return set(_PDF_SHAPE.findall(_PDF_STRING.sub(b"()", page_content(pdf, page_number))))


def rendered(pdf: bytes, page_number: int, dpi: float = 300):
    """Een pagina als pixels, plus een functie die een vlak in millimeters uitsnijdt."""
    pixels = np.asarray(preview.rasterize(pdf, dpi=dpi)[page_number - 1]).astype(int)
    scale = dpi / 25.4

    def region(box: Box) -> np.ndarray:
        rows = slice(round(box.y * scale), round(box.bottom * scale))
        return pixels[rows, round(box.x * scale) : round(box.right * scale)].reshape(-1, 3)

    return pixels, region


def test_master_pdf_embeds_only_the_fonts_of_the_book(backend: Backend, project: Project) -> None:
    texts = {"title": "Vera en de vos", "dedication": "Voor Vera", "closing_text": "Einde.", "back_text": "Een verhaal."}
    make_master_book(backend, project, [VERA], **texts)
    plan = engine.build_plan(backend, project.id)
    interior = engine.render_interior(backend, plan)
    cover = engine.render_cover(backend, plan)

    report = inspect_pdf(interior)
    assert {name.split("+")[-1]: embedded for name, embedded in report.fonts} == {
        "EBGaramond-Regular": True,
        "EBGaramond-Italic": True,
        "EBGaramond-SemiBold": True,
    }
    assert {name.split("+")[-1]: embedded for name, embedded in inspect_pdf(cover).fonts} == {
        "EBGaramond-Regular": True,
        "EBGaramond-SemiBold": True,
    }
    # Aangepast (pakket L2, N4): het boekje volgt de inhoud (titel, één dubbele pagina, slot: 4 pagina's) en
    # wordt niet meer met lege pagina's tot 24 aangevuld.
    assert plan.page_count == 4
    # maten, ingesloten lettertypen, RGB, geen transparantie of lagen
    assert measured(interior, expected_pages=plan.page_count) == []
    assert not (report.has_transparency or report.has_layers or report.non_rgb_images)
    # Dezelfde invoer geeft byte voor byte hetzelfde bestand, ook met de letterparen uit het lettertype.
    assert engine.render_interior(backend, engine.build_plan(backend, project.id)) == interior


def test_master_text_is_exact_searchable_text_in_the_ink_of_the_book(backend: Backend, project: Project) -> None:
    make_master_book(backend, project, [VERA], title="Vera en de vos", dedication="Voor Vera", closing_text="Einde.")
    plan = engine.build_plan(backend, project.id)
    pdf = engine.render_interior(backend, plan)

    # De tekst van het manuscript staat er precies zo in, als echte letters: geen spaties erbij door de kerning,
    # geen ligaturen die "fijn" of "fluisterde" onvindbaar maken.
    assert page_text(pdf, 2) == " ".join(VERA.split())
    assert page_text(pdf, 1) == "Vera en de vos Voor Vera"
    assert plan.page_count == 4  # pakket L2 (N4): het slot staat direct na de laatste scène, niet op pagina 24
    assert page_text(pdf, 4) == "Einde."
    assert page_text(pdf, 3) == ""  # de rechterpagina is alleen beeld
    content = page_content(pdf, 2)
    assert 0 < content.index(b" Do") < content.index(b"BT")  # eerst het beeld, de tekst als aparte laag erbovenop
    assert b".313725 .235294 .172549 rg" in content  # #503C2C
    assert b"/F" in content and b" 20 Tf" in content
    # De letterparen: "T" met de "o" er dichter tegenaan (-105/1000 van 20 pt = -2,1 pt), daarna weer gewoon.
    assert b"-2.1 Tc" in content
    spacings = re.findall(rb"(-?[\d.]+) Tc", _PDF_STRING.sub(b"()", content))
    assert len(spacings) > 10
    assert spacings[-1] == b"0"  # de extra afstand staat weer op nul voordat de tekst is afgelopen
    assert content.rstrip().endswith(b"ET")


def test_no_panel_is_drawn_under_master_text(backend: Backend, project: Project) -> None:
    """Op de pagina: het ivoor van de illustratie zelf, met alleen letters erop. Geen vlak, geen wit."""
    scenes = make_master_book(backend, project, [VERA, VERA])
    settings, _saved = engine.current_settings(backend, project.id)
    settings["scenes"][str(scenes[1].id)] = {"template": "spread"}  # ter vergelijking: tekst op een licht vlak
    backend.books.save_layout(project.id, settings)
    plan = engine.build_plan(backend, project.id)
    pdf = engine.render_interior(backend, plan)

    assert drawn_shapes(pdf, 2) == set()  # de Master-pagina: beeld en tekst, verder niets
    assert drawn_shapes(pdf, 3) == set()
    assert {b"f", b"c"} <= drawn_shapes(pdf, 5)  # de bestaande indeling tekent wél een (afgerond) vlak

    page = plan.interior.pages[1]
    (text,) = page.texts
    _pixels, region = rendered(pdf, 2)
    # Het tekstvak boven het tekstblok: overal precies het ivoor van het proefbeeld, niet het wit van een vlak.
    above = region(Box(text.frame.x + 2, text.frame.y + 2, text.frame.w - 4, text.box.y - text.frame.y - 5))
    assert len(above) > 100_000
    assert above.min(axis=0) == pytest.approx(MASTER_IVORY, abs=2)
    assert above.max(axis=0) == pytest.approx(MASTER_IVORY, abs=2)
    assert tuple(round(value * 255) for value in PANEL_COLOR) == (255, 253, 247)
    # In het tekstblok: donkerbruine letters (#503C2C) op datzelfde ivoor.
    block = region(text.box)
    brightness = block @ np.array([0.2126, 0.7152, 0.0722])
    assert block[brightness.argmin()] == pytest.approx((0x50, 0x3C, 0x2C), abs=3)
    assert block[brightness.argmax()] == pytest.approx(MASTER_IVORY, abs=2)
    assert 0.02 < (brightness < 120).mean() < 0.15  # letters, geen gevuld vlak
    # Rechts van het tekstvak, tot aan de vouw, staat nergens een letter: daar begint de illustratie.
    beside = region(Box(text.frame.right + 1, text.frame.y, page.width_mm - text.frame.right - 1, text.frame.h))
    assert (np.abs(beside - np.array([0x50, 0x3C, 0x2C])).max(axis=1) < 12).mean() < 0.001


def test_master_artwork_is_placed_untouched_and_never_enlarged(backend: Backend, project: Project) -> None:
    make_master_book(backend, project, [VERA])
    plan = engine.build_plan(backend, project.id)
    pdf = engine.render_interior(backend, plan)

    for number in (2, 3):
        page = PdfReader(io.BytesIO(pdf)).pages[number - 1]
        (xobject,) = [item.get_object() for item in page["/Resources"]["/XObject"].values()]
        if xobject.get("/Subtype") != "/Image":  # ReportLab verpakt het beeld in een vlak met het beeld erin
            (xobject,) = [item.get_object() for item in xobject["/Resources"]["/XObject"].values()]
        assert xobject["/Filter"] in ("/DCTDecode", ["/DCTDecode"])
        image = Image.open(io.BytesIO(xobject.get_data()))
        # 216 mm hoog op 150 DPI is 1276 pixels: precies de pixels van het bronbeeld, niet opgerekt of verkleind.
        assert image.height == MASTER_150[1] == pixels_for(216, 150)
        assert 1276 <= image.width <= 1278  # de zichtbare 216 mm, op hele pixels van het bronbeeld afgerond
    # De linkerhelft is het ivoren deel van het proefbeeld, de rechterhelft het geschilderde deel.
    pixels, _region = rendered(pdf, 2, dpi=50)
    assert pixels[:, :40].reshape(-1, 3).mean(axis=0) == pytest.approx(MASTER_IVORY, abs=2)
    pixels, _region = rendered(pdf, 3, dpi=50)
    assert np.abs(pixels.reshape(-1, 3).mean(axis=0) - np.array(MASTER_IVORY)).max() > 40


def test_final_export_of_a_master_book_records_how_it_was_made(backend: Backend, project: Project, monkeypatch) -> None:
    allow_small_books(monkeypatch)  # pakket L2 (N4): anders telt ook het paginaminimum (24) als fout
    scenes = make_master_book(backend, project, [VERA, STORY], title="Vera en de vos", closing_text="Einde.")
    plan = engine.build_plan(backend, project.id)
    assert plan.errors == []

    # Aangescherpt (pakket L2, ontwerp §3.4 en N1): drukklare bestanden alleen met een geldige goedkeuring van
    # precies deze versie van het boek (een review-PDF en een beoordeling "goedgekeurd").
    approve_book(backend, project.id)
    export = engine.export_final(backend, project.id, actor="Test")

    manifest = export.manifest
    assert manifest["engine_version"] == engine.ENGINE_VERSION
    assert engine.ENGINE_VERSION >= 4  # vanaf versie 4 staan de typografie en het tekstvak in de verantwoording
    recorded = manifest["layout"]
    assert (recorded["font_family"], recorded["font_size"], recorded["text_color"]) == ("eb_garamond", 20, "#503C2C")
    assert (recorded["text_align"], recorded["line_spacing"], recorded["text_zone"]) == ("left", 1.4, MASTER_TEXT_ZONE)
    assert [(entry["scene_id"], entry["template"], entry["pages"]) for entry in manifest["scenes"]] == [
        (scenes[0].id, MASTER_TEMPLATE, [2, 3]),
        (scenes[1].id, MASTER_TEMPLATE, [4, 5]),
    ]
    assert all(entry["dpi"] == pytest.approx(150, abs=0.5) for entry in manifest["scenes"])
    embedded = {name.split("+")[-1] for name in manifest["interior_pdf"]["fonts"]}
    assert embedded == {"EBGaramond-Regular", "EBGaramond-Italic", "EBGaramond-SemiBold"}
    assert export.fingerprint == plan.fingerprint
    interior = backend.books.read_export(export, "interior")
    assert page_text(interior, 2) == " ".join(VERA.split())
    assert measured(interior, expected_pages=6) == []  # pakket L2 (N4): titel, 2 dubbele pagina's, slot
    assert backend.check_integrity() == []


def test_fingerprint_changes_with_every_typography_setting(backend: Backend, project: Project) -> None:
    make_master_book(backend, project, [STORY])
    settings, _saved = engine.current_settings(backend, project.id)
    seen = {engine.build_plan(backend, project.id).fingerprint}
    changes = [
        {"font_family": "andika"},
        {"font_size": 19},
        {"text_color": "#402C1C"},
        {"text_align": "center"},
        {"line_spacing": 1.3},
        {"text_zone": {"left": 6, "right": 34, "top": 12, "bottom": 88}},
    ]
    for change in changes:
        backend.books.save_layout(project.id, {**settings, **change})
        seen.add(engine.build_plan(backend, project.id).fingerprint)
    scene_id = next(iter(settings["scenes"]))
    own_zone = {"template": MASTER_TEMPLATE, "text_zone": {"left": 8, "right": 30, "top": 12, "bottom": 88}}
    backend.books.save_layout(project.id, {**settings, "scenes": {scene_id: own_zone}})
    seen.add(engine.build_plan(backend, project.id).fingerprint)

    assert len(seen) == len(changes) + 2


def test_preview_shows_the_text_frame_only_as_a_guide(backend: Backend, project: Project) -> None:
    make_master_book(backend, project, [VERA])
    plan = engine.build_plan(backend, project.id)
    rasters = preview.rasterize(engine.render_interior(backend, plan, quality="preview"), dpi=40)
    page = plan.interior.pages[1]
    (zone,) = page.guides.text_zones
    scale = rasters[1].width / page.width_mm
    corner = (round(zone.x * scale), round(zone.y * scale))  # de linkerbovenhoek van het tekstvak

    as_file = preview.book_view(plan.interior.pages, rasters, guides=True)
    assert as_file[1].pages == (2, 3)
    assert as_file[1].image.getpixel(corner) == preview.TEXT_ZONE_COLOR
    assert preview.TEXT_ZONE_COLOR not in (preview.TRIM_COLOR, preview.SAFE_COLOR, preview.FOLD_COLOR)
    # De hulplijn staat alleen in de weergave "als drukbestand": niet in de PDF en niet in de weergave "als boek".
    assert rasters[1].getpixel(corner) != preview.TEXT_ZONE_COLOR
    as_book = preview.book_view(plan.interior.pages, rasters)
    colours = {colour for _count, colour in as_book[1].image.getcolors(maxcolors=1_000_000)}
    assert preview.TEXT_ZONE_COLOR not in colours


# ------------------------------------------- bestaande boeken blijven zoals ze zijn


def layout_digest(plan) -> str:
    """Eén vingerafdruk van álles wat de opmaak op de pagina's zet: elk vlak, elke regel, elke positie."""

    def box(value) -> list[float]:
        return [round(number, 4) for number in (value.x, value.y, value.w, value.h)]

    def image(placed) -> list:
        return [box(placed.frame), box(placed.visible), [round(edge, 6) for edge in placed.crop], round(placed.dpi, 3)]

    def line(placed) -> list:
        return [placed.text, round(placed.x_mm, 4), round(placed.baseline_mm, 4), round(placed.width_mm, 4)]

    def style(value) -> list:
        return [value.font, value.size_pt, list(value.color), value.leading, value.paragraph_gap]

    def described(page) -> dict:
        size = [round(page.width_mm, 4), round(page.height_mm, 4)]
        return {
            "page": [page.number, page.kind, page.side, *size, page.background],
            "images": [image(placed) for placed in page.images],
            "panels": [[box(panel.box), list(panel.color), panel.radius_mm] for panel in page.panels],
            "texts": [
                {
                    "role": text.role,
                    "style": style(text.style),
                    "box": box(text.box),
                    "overflow": text.overflow,
                    "lines": [line(placed) for placed in text.lines],
                }
                for text in page.texts
            ],
        }

    pages = [described(page) for page in (*plan.interior.pages, plan.cover)]
    return hashlib.sha256(json.dumps(pages, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


@pytest.mark.parametrize(
    ("change", "digest"),
    [
        ({}, "4bc4bfbd1367ecc901f77f4ee56354a2a8dd6d6335da3ae90678aadf0a3a9e39"),
        (NOT_SQUARE, "95718c4cd46a8b54adf72791295a3f5fcbb1c78794514403b36b8a3cb763f071"),
    ],
    ids=["portal", "niet-vierkant"],
)
def test_existing_books_are_laid_out_exactly_as_before(backend: Backend, project: Project, change: dict, digest: str) -> None:
    """Een boek zonder typografie-instellingen: elke regel en elk vlak op precies dezelfde plek als vóór deze wijziging.

    De twee vingerafdrukken zijn gemeten op de code van vóór de typografie-instellingen (commit 76cca7b,
    ENGINE_VERSION 3) en daarna op de nieuwe code: gelijk. Faalt deze test, dan is de opmaak van bestaande
    boeken veranderd. Is dat de bedoeling, verhoog dan ``engine.ENGINE_VERSION`` en zet hier de nieuwe
    vingerafdruk neer; is het niet de bedoeling, dan is het een fout.

    ENGINE_VERSION 5 (pakket L2, ronde 4; nieuwe vingerafdrukken): het boek volgt de inhoud (ontwerp N4,
    INT2-SR2-04). De twaalf lege pagina's (12-23) die dit boek tot het werkdoel van 24 aanvulden, zijn weg; de
    slotpagina is nu pagina 12 in plaats van 24. Nagemeten tegen commit 641e87d (ENGINE_VERSION 4), beide
    varianten: pagina 1-11, de slotpagina (op haar nummer na) en het omslag zijn per vlak en per regel gelijk.
    """
    scenes = make_book(
        backend,
        project,
        ["spread", "image_left", "image_right", "page", "page", "spread"],
        text=STORY + "\n\nDe dennen fluisteren zacht. “Kom,” zegt Mila.",
        font_size=18,
        title="Mila en de verdwenen ster",
        subtitle="Een verhaal voor Mila",
        dedication="Voor Mila, van oma.",
        closing_text="Dit boek is speciaal voor Mila gemaakt.",
        back_text="Mila zoekt een ster. Pip gaat mee.",
    )
    settings, _saved = engine.current_settings(backend, project.id)
    styles = ["panel", "dark", "light", "panel", "light", "dark"]
    for scene, style, place, page in zip(scenes, styles, ["top", "bottom"] * 3, ["left", "right"] * 3, strict=True):
        settings["scenes"][str(scene.id)].update(text_style=style, text_place=place, text_page=page)
    settings["cover"].update(layout="wrap", title_style="panel", title_place="bottom")
    backend.books.save_layout(project.id, settings)
    confirm_spec(backend, **change)
    plan = engine.build_plan(backend, project.id)

    assert layout_digest(plan) == digest
    # En in de PDF: alleen Andika, gewoon getekend (zonder extra afstand tussen de tekens).
    pdf = engine.render_interior(backend, plan)
    assert {name.split("+")[-1] for name, _embedded in inspect_pdf(pdf).fonts} == {"Andika", "Andika-Bold", "Andika-Italic"}
    assert all(b" Tc" not in page_content(pdf, number) for number in range(1, plan.page_count + 1))
