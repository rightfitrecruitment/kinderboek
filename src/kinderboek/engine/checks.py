"""De controle vóór het drukken ("preflight"): wat is er mis met dit boek?

Twee soorten bevindingen:

- ``error``    een **blokkerende fout**. Zolang er één is, wordt er geen definitieve export gemaakt.
- ``warning``  een waarschuwing: het boek kan gedrukt worden, maar een mens moet er even naar kijken.

Dit zijn controles met gewone, voorspelbare code (ontbreekt er een beeld, is de resolutie genoeg,
past de tekst, kloppen de maten). Of een illustratie inhoudelijk góéd is, beoordeelt een mens in het
Production Lab. Wat die mens vastlegt, telt hier wel mee (audit 18-12-2026, bevinding O3): een beeld
in het boek met een afkeurende laatste beoordeling, een open fout met ernst "Ernstig" of een bestand
dat elders is afgekeurd, houdt de export tegen. Die regel staat in de kern (``core.books.review_findings``),
zodat de exportpoort van de kern precies hetzelfde toetst.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from ..core.books import review_findings
from ..core.models import ImageRecord, ImageReviewState, Scene
from . import fonts
from .layout import TEMPLATE_PAGES, BookInput, InteriorLayout, Page, PlacedImage
from .printspec import PORTAL_READ_ON, SOURCE_PORTAL, pixels_for

ERROR = "error"
WARNING = "warning"

#: Vanaf dit deel van het beeld dat buiten de pagina valt, krijgt de mens een waarschuwing.
CROP_WARNING_SHARE = 0.15

_REIMPORT = "Importeer het beeld opnieuw bij Gegenereerde beelden en kies het daarna."
_UNSUPPORTED = (
    "heeft grijswaarden van 16 bits per pixel; die kunnen we niet betrouwbaar drukken (de pagina zou wit "
    "worden). Sla het beeld op als gewone PNG of JPEG in RGB (8 bits per kleur) en importeer het opnieuw."
)

#: Waarom er voor een scène geen bruikbare illustratie is: reden -> melding.
IMAGE_PROBLEMS = {
    "none_selected": "Er is nog geen illustratie gekozen. Kies er een bij Gegenereerde beelden of Beoordelen.",
    "file_missing": "Het bestand van de gekozen illustratie ontbreekt in de opslag.",
    "file_unreadable": "Het bestand van de gekozen illustratie is beschadigd of onleesbaar.",
    "file_changed": "Het bestand van de gekozen illustratie is niet meer het bestand dat is geïmporteerd: het is "
    f"beschadigd of vervangen. {_REIMPORT}",
    "unsupported_format": f"De gekozen illustratie {_UNSUPPORTED}",
}

#: Hetzelfde voor het omslag.
COVER_IMAGE_PROBLEMS = {
    "none_selected": "Er is geen beeld voor het omslag. Kies eerst een illustratie voor de eerste scène, of kies bij de "
    "opmaak een omslagbeeld.",
    "file_missing": "Het bestand van het omslagbeeld ontbreekt in de opslag.",
    "file_unreadable": "Het bestand van het omslagbeeld is beschadigd of onleesbaar.",
    "file_changed": "Het bestand van het omslagbeeld is niet meer het bestand dat is geïmporteerd: het is beschadigd of "
    f"vervangen. {_REIMPORT}",
    "unsupported_format": f"Het omslagbeeld {_UNSUPPORTED}",
    "chosen_gone": "Het beeld dat voor het omslag is gekozen, is gearchiveerd of bestaat niet meer. Er wordt niet "
    "stilletjes een ander beeld gebruikt: kies bij de opmaak een ander omslagbeeld.",
    "chosen_rejected": "Het beeld dat voor het omslag is gekozen, is afgekeurd. Kies bij de opmaak een ander "
    "omslagbeeld, of geef het beeld bij Beoordelen weer een andere status.",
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


def check_book(
    book: BookInput,
    interior: InteriorLayout,
    cover: Page,
    reviews: Mapping[int, ImageReviewState] | None = None,
) -> list[Finding]:
    """Alle bevindingen voor dit boek, blokkerende fouten eerst.

    ``reviews`` is per beeld wat beoordelaars hebben vastgelegd (``backend.books.review_state``).
    ``build_plan`` geeft dat altijd mee; zonder (``None``) tellen beoordelingen en fouten niet mee.
    """
    spec = book.spec
    reviews = reviews or {}
    found: list[Finding] = []

    # --- de drukspecificatie zelf
    for problem in spec.problems():
        found.append(Finding(ERROR, "spec_invalid", f"De drukspecificatie klopt niet: {problem}", "Drukspecificatie"))
    if not spec.dimensions_confirmed:
        # De maten staan niet op een openbare pagina van de drukker: een mens moet ze bevestigen.
        origin = (
            f"Ze zijn op {PORTAL_READ_ON} overgenomen uit {SOURCE_PORTAL}. Controleer ze en bevestig ze"
            if spec.has_portal_values
            else f"Vergelijk ze met {SOURCE_PORTAL} en bevestig ze"
        )
        found.append(
            Finding(
                ERROR,
                "spec_unconfirmed",
                "De maten van de drukker zijn nog niet door een mens bevestigd (binnenwerk "
                f"{_num(spec.page_width_mm)} × {_num(spec.page_height_mm)} mm, omslag "
                f"{_num(spec.cover_base_width_mm)} × {_num(spec.cover_height_mm)} mm, omvouw {_num(spec.cover_wrap_mm)} mm). "
                f"{origin} bij Drukspecificatie.",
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
        where = scene_label(item.scene)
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
            message = IMAGE_PROBLEMS.get(item.image_problem, IMAGE_PROBLEMS["none_selected"])
            found.append(Finding(ERROR, "image_missing", message, where, first_page, item.scene.id))
        for note in item.image_notes:
            found.append(Finding(WARNING, "image_converted", note, where, first_page, item.scene.id))
        if not item.story_text:
            extra = " De tekstpagina blijft dan leeg." if TEMPLATE_PAGES[placement.template] == 2 and placement.template != "spread" else ""
            found.append(
                Finding(WARNING, "scene_without_text", f"Deze scène heeft geen verhaaltekst.{extra}", where, first_page, item.scene.id)
            )
        if item.image is not None:
            found.extend(_review_findings(item.image, reviews, where, first_page, item.scene.id))
    # Eén scène zonder tekst kan een bewuste keuze zijn (een stille dubbele pagina). Een boek waarin
    # géén enkele scène tekst heeft, is bijna zeker een vergissing (audit 18-12-2026, bevinding O8).
    if book.scenes and not any(item.story_text for item in book.scenes):
        found.append(
            Finding(
                ERROR,
                "no_story_text",
                "Geen enkele scène heeft verhaaltekst. Een boek zonder één woord verhaal wordt niet definitief "
                "geëxporteerd (een preview of proef kan wel). Vul de tekst in bij Verhaal en scènes.",
            )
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
        message = COVER_IMAGE_PROBLEMS.get(book.cover_image_problem, COVER_IMAGE_PROBLEMS["none_selected"])
        found.append(Finding(ERROR, "cover_image_missing", message, "Omslag", 0))
    for note in book.cover_image_notes:
        found.append(Finding(WARNING, "image_converted", note, "Omslag", 0))
    scene_images = {item.image.id for item in book.scenes if item.image is not None}
    if book.cover_image is not None and book.cover_image.id not in scene_images:  # anders al gemeld bij de scène
        found.extend(_review_findings(book.cover_image, reviews, "Omslag", 0, None))
    found.extend(_check_page(cover, book, seen))

    return sorted(found, key=lambda finding: 0 if finding.blocking else 1)  # stabiel: verder in boekvolgorde


def _review_findings(
    image: ImageRecord,
    reviews: Mapping[int, ImageReviewState],
    where: str,
    page: int | None,
    scene_id: int | None,
) -> list[Finding]:
    """Wat beoordelingen en open fouten bij dit beeld betekenen voor het drukken.

    De regel zelf staat in de kern (``core.books.review_findings``), zodat de exportpoort hetzelfde toetst.
    """
    state = reviews.get(image.id)
    if state is None:
        return []
    return [
        Finding(severity, code, f"Afbeelding #{image.id}: {message}", where, page, scene_id)
        for severity, code, message in review_findings(state)
    ]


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
        # De halve DPI speling hoort bij het afronden in de melding: een beeld dat "op 150 DPI" komt
        # (149,6 afgerond) keuren we niet af met de tekst "150 DPI; het minimum is 150".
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
                    f"{what} past niet in de beschikbare ruimte ({_line_count(len(text.lines))}). "
                    f"{_OVERFLOW_ADVICE.get(text.role, 'Kort de tekst in.')}",
                    where,
                    page.number,
                    page.scene_id,
                )
            )
        unprintable = fonts.unprintable_characters(text.text, text.style.font)
        if unprintable:
            shown = " ".join(fonts.show_character(char) for char in unprintable[:12])
            found.append(
                Finding(
                    ERROR,
                    "character_not_in_font",
                    f"{what} bevat tekens die niet goed gedrukt kunnen worden: {shown}. Het lettertype heeft ze "
                    "niet (in druk worden dat lege blokjes), of het zijn onzichtbare stuurtekens of losse accenten. "
                    "Haal ze weg of vervang ze; een teken dat je niet ziet (U+…) verdwijnt als je het woord "
                    "eromheen opnieuw typt.",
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


def scene_label(scene: Scene) -> str:
    """Hoe een scène in een bevinding heet: "Scène 3: De tuin"."""
    return f"Scène {scene.position}: {scene.title}"


def _line_count(count: int) -> str:
    return "1 regel" if count == 1 else f"{count} regels"


def _needed_pixels(placed: PlacedImage, dpi: int) -> str:
    """Hoeveel pixels het beeld minimaal moet hebben om het hele vlak op ``dpi`` te vullen."""
    return f"{pixels_for(placed.frame.w, dpi)} × {pixels_for(placed.frame.h, dpi)}"


def _num(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")
