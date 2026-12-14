"""De controle vóór het drukken ("preflight"): wat is er mis met dit boek?

Twee soorten bevindingen:

- ``error``    een **blokkerende fout**. Zolang er één is, wordt er geen definitieve export gemaakt.
- ``warning``  een waarschuwing: het boek kan gedrukt worden, maar een mens moet er even naar kijken.

Dit zijn uitsluitend technische controles met gewone, voorspelbare code (ontbreekt er een beeld,
is de resolutie genoeg, past de tekst, kloppen de maten). Of een illustratie inhoudelijk góéd is,
beoordeelt een mens in het Production Lab.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import fonts
from .layout import TEMPLATE_PAGES, BookInput, InteriorLayout, Page, PlacedImage
from .printspec import SOURCE_PORTAL

ERROR = "error"
WARNING = "warning"

#: Vanaf dit deel van het beeld dat buiten de pagina valt, krijgt de mens een waarschuwing.
CROP_WARNING_SHARE = 0.15

_IMAGE_PROBLEMS = {
    "none_selected": "Er is nog geen illustratie gekozen. Kies er een bij Gegenereerde beelden of Beoordelen.",
    "file_missing": "Het bestand van de gekozen illustratie ontbreekt in de opslag.",
    "file_unreadable": "Het bestand van de gekozen illustratie is beschadigd of onleesbaar.",
}


@dataclass(frozen=True)
class Finding:
    severity: str  # ERROR | WARNING
    code: str  # vaste sleutel, bijvoorbeeld "image_low_resolution"
    message: str  # uitleg in gewone taal, met wat je eraan kunt doen
    where: str = "Boek"  # "Boek", "Omslag", "Pagina 4 · titel", "Scène 2: titel"
    page: int | None = None  # paginanummer in het binnenwerk; 0 = het omslag
    scene_id: int | None = None

    @property
    def blocking(self) -> bool:
        return self.severity == ERROR


def check_book(book: BookInput, interior: InteriorLayout, cover: Page) -> list[Finding]:
    """Alle bevindingen voor dit boek, blokkerende fouten eerst."""
    spec = book.spec
    found: list[Finding] = []

    # --- de drukspecificatie zelf
    for problem in spec.problems():
        found.append(Finding(ERROR, "spec_invalid", f"De drukspecificatie klopt niet: {problem}", "Drukspecificatie"))
    if not spec.dimensions_confirmed:
        found.append(
            Finding(
                ERROR,
                "spec_unconfirmed",
                "De exacte PDF-maten van de drukker zijn nog niet bevestigd. De huidige maten "
                f"(binnenwerk {_num(spec.page_width_mm)} × {_num(spec.page_height_mm)} mm, omslag "
                f"{_num(spec.cover_base_width_mm)} × {_num(spec.cover_height_mm)} mm) zijn afgeleid van een "
                f"voorbeeldbestand. Neem de officiële maten over uit {SOURCE_PORTAL} en bevestig ze.",
                "Drukspecificatie",
            )
        )

    # --- omvang van het boek
    requested = interior.requested_pages
    if not spec.valid_page_count(requested):
        found.append(
            Finding(
                ERROR,
                "page_count_invalid",
                f"{requested} pagina's kan niet bij dit product: kies {spec.min_pages} t/m {spec.max_pages} "
                f"pagina's, in stappen van {spec.page_step}.",
            )
        )
    if interior.needed_pages > requested:
        found.append(
            Finding(
                ERROR,
                "content_exceeds_pages",
                f"De inhoud heeft {interior.needed_pages} pagina's nodig, maar het boek is ingesteld op "
                f"{requested}. Verhoog het aantal pagina's, kies voor scènes een indeling van één pagina, "
                "of gebruik minder scènes.",
            )
        )
    if not book.scenes:
        found.append(Finding(ERROR, "no_scenes", "Dit boek heeft nog geen scènes. Voeg ze toe bij Verhaal en scènes."))
    if interior.blank_pages:
        numbers = ", ".join(str(number) for number in interior.blank_pages)
        found.append(
            Finding(
                WARNING,
                "blank_pages",
                f"Er blijven lege pagina's over ({numbers}). Voeg scènes toe of verlaag het aantal pagina's.",
                page=interior.blank_pages[0],
            )
        )

    # --- per scène
    for item, placement in zip(book.scenes, interior.placements, strict=True):
        where = f"Scène {item.scene.position}: {item.scene.title}"
        first_page = placement.pages[0]
        if placement.misaligned:
            found.append(
                Finding(
                    ERROR,
                    "spread_misaligned",
                    f"Deze scène beslaat twee pagina's maar begint op pagina {first_page}, een rechterpagina. "
                    "De twee helften komen dan niet naast elkaar te liggen. Geef één eerdere scène een indeling "
                    "van één pagina (of juist twee), zodat deze scène op een even pagina begint.",
                    where,
                    first_page,
                    item.scene.id,
                )
            )
        if item.image is None:
            message = _IMAGE_PROBLEMS.get(item.image_problem, _IMAGE_PROBLEMS["none_selected"])
            found.append(Finding(ERROR, "image_missing", message, where, first_page, item.scene.id))
        for note in item.image_notes:
            found.append(Finding(WARNING, "image_converted", note, where, first_page, item.scene.id))
        if not item.scene.story_text:
            extra = " De tekstpagina blijft dan leeg." if TEMPLATE_PAGES[placement.template] == 2 and placement.template != "spread" else ""
            found.append(
                Finding(WARNING, "scene_without_text", f"Deze scène heeft geen verhaaltekst.{extra}", where, first_page, item.scene.id)
            )

    # --- per pagina van het binnenwerk
    seen: set[tuple] = set()
    for page in interior.pages:
        found.extend(_check_page(page, book, seen))

    # --- omslag
    if not book.title:
        found.append(
            Finding(ERROR, "title_missing", "Het boek heeft geen titel. Vul die in bij de opmaak of in de Story Bible (Verhaal).", "Omslag", 0)
        )
    if book.cover_image is None:
        message = {
            "none_selected": "Er is geen beeld voor het omslag. Kies eerst een illustratie voor de eerste scène, of kies hier een omslagbeeld.",
            "file_missing": "Het bestand van het omslagbeeld ontbreekt in de opslag.",
            "file_unreadable": "Het bestand van het omslagbeeld is beschadigd of onleesbaar.",
        }.get(book.cover_image_problem, "Er is geen beeld voor het omslag.")
        found.append(Finding(ERROR, "cover_image_missing", message, "Omslag", 0))
    for note in book.cover_image_notes:
        found.append(Finding(WARNING, "image_converted", note, "Omslag", 0))
    found.extend(_check_page(cover, book, seen))

    return sorted(found, key=lambda finding: 0 if finding.blocking else 1)  # stabiel: verder in boekvolgorde


def _check_page(page: Page, book: BookInput, seen: set[tuple]) -> list[Finding]:
    spec = book.spec
    found: list[Finding] = []
    where = page.label

    for placed in page.images:
        key = (page.scene_id, placed.image.id, page.kind)
        if key in seen:  # de tweede helft van een dubbele pagina: zelfde beeld, zelfde bevinding
            continue
        seen.add(key)
        needed_min = _needed_pixels(placed, spec.dpi_min)
        needed_target = _needed_pixels(placed, spec.dpi_target)
        size = f"{placed.image.width} × {placed.image.height} pixels"
        if placed.dpi < spec.dpi_min - 0.5:
            found.append(
                Finding(
                    ERROR,
                    "image_low_resolution",
                    f"De illustratie ({size}) komt in druk op {placed.dpi:.0f} DPI; het minimum is {spec.dpi_min}. "
                    f"Voor deze indeling is minstens {needed_min} pixels nodig, en {needed_target} voor "
                    f"{spec.dpi_target} DPI. Kies een indeling waarbij het beeld kleiner wordt afgedrukt, of "
                    "lever een groter beeld aan.",
                    where,
                    page.number,
                    page.scene_id,
                )
            )
        elif placed.dpi < spec.dpi_target - 0.5:
            found.append(
                Finding(
                    WARNING,
                    "image_below_target_resolution",
                    f"De illustratie ({size}) komt in druk op {placed.dpi:.0f} DPI. Dat mag, maar voor de scherpste "
                    f"druk is {spec.dpi_target} DPI aan te raden ({needed_target} pixels).",
                    where,
                    page.number,
                    page.scene_id,
                )
            )
        if placed.cropped_share >= CROP_WARNING_SHARE:
            found.append(
                Finding(
                    WARNING,
                    "image_cropped",
                    f"Ongeveer {placed.cropped_share * 100:.0f}% van de illustratie valt buiten beeld, omdat de "
                    "verhouding van het beeld niet past bij deze indeling. Controleer in de preview of er niets "
                    "belangrijks wegvalt.",
                    where,
                    page.number,
                    page.scene_id,
                )
            )

    for text in page.texts:
        what = _ROLE_NAMES.get(text.role, "De tekst")
        if text.too_wide:
            words = ", ".join(f"“{word}”" for word in text.too_wide[:3])
            found.append(
                Finding(
                    ERROR,
                    "text_overflow",
                    f"{what} past niet: {words} is breder dan de tekstkolom. Woorden worden niet afgebroken.",
                    where,
                    page.number,
                    page.scene_id,
                )
            )
        elif text.overflow:
            found.append(
                Finding(
                    ERROR,
                    "text_overflow",
                    f"{what} past niet in de beschikbare ruimte ({len(text.lines)} regels). {_OVERFLOW_ADVICE.get(text.role, 'Kort de tekst in.')}",
                    where,
                    page.number,
                    page.scene_id,
                )
            )
        missing = fonts.missing_characters(text.text, text.style.font)
        if missing:
            found.append(
                Finding(
                    ERROR,
                    "character_not_in_font",
                    f"{what} bevat tekens die het lettertype niet heeft: {' '.join(missing[:12])}. "
                    "In druk worden dat lege blokjes. Haal ze weg of vervang ze.",
                    where,
                    page.number,
                    page.scene_id,
                )
            )
    return found


_ROLE_NAMES = {
    "story": "De verhaaltekst",
    "title": "De titel",
    "subtitle": "De ondertitel",
    "dedication": "De opdracht",
    "closing": "De slottekst",
    "back": "De tekst op de achterkant",
}

_OVERFLOW_ADVICE = {
    "story": "Kort de tekst in, kies een kleinere letter voor het hele boek, of kies een indeling met de tekst op een eigen pagina.",
    "title": "Kort de titel in.",
    "subtitle": "Kort de ondertitel in.",
    "dedication": "Kort de opdracht in.",
    "closing": "Kort de slottekst in.",
    "back": "Kort de tekst op de achterkant in.",
}


def _needed_pixels(placed: PlacedImage, dpi: int) -> str:
    """Hoeveel pixels het beeld minimaal moet hebben om het hele vlak op ``dpi`` te vullen."""
    width = math.ceil(placed.frame.w / 25.4 * dpi)
    height = math.ceil(placed.frame.h / 25.4 * dpi)
    return f"{width} × {height}"


def _num(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")
