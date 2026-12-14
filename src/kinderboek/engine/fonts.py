"""Lettertypen: aanmelden bij ReportLab, tekst meten en niet-drukbare tekens opsporen.

De lettertypebestanden staan in ``fonts/`` naast dit bestand en worden altijd **ingesloten** in de
PDF. De veertien standaardlettertypen van PDF (Helvetica, Times ...) gebruiken we nooit: die worden
niet ingesloten, en dan bepaalt de drukker hoe de tekst eruitziet.
"""

from __future__ import annotations

import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from .printspec import MM

FONT_DIR = Path(__file__).resolve().parent / "fonts"


@dataclass(frozen=True)
class FontFace:
    key: str  # hoe de opmaak het lettertype noemt
    pdf_name: str  # de naam waaronder ReportLab het kent
    filename: str


FACES: dict[str, FontFace] = {
    "regular": FontFace("regular", "Andika", "Andika-Regular.ttf"),
    "bold": FontFace("bold", "Andika-Bold", "Andika-Bold.ttf"),
    "italic": FontFace("italic", "Andika-Italic", "Andika-Italic.ttf"),
}

_lock = threading.Lock()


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
    """De breedte van een stuk tekst in millimeters."""
    register_fonts()
    return pdfmetrics.stringWidth(text, FACES[key].pdf_name, size_pt) / MM


def cap_height_mm(key: str, size_pt: float) -> float:
    """De hoogte van een hoofdletter; daarmee zetten we regels optisch in het midden."""
    return _face(key).capHeight / 1000 * size_pt / MM


def ascent_mm(key: str, size_pt: float) -> float:
    return _face(key).ascent / 1000 * size_pt / MM


def descent_mm(key: str, size_pt: float) -> float:
    """Hoe ver staartletters (g, j, p) onder de regel uitkomen, als positief getal."""
    return abs(_face(key).descent) / 1000 * size_pt / MM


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
