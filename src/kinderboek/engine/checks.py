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
from ..core.taxonomy import (
    LAYOUT_FONT_FAMILIES,
    LAYOUT_TEMPLATES,
    MASTER_FONT_SIZES,
    MASTER_LINE_SPACING,
    MASTER_QUIET_ZONE_RIGHT,
    MASTER_TEMPLATE,
)
from . import fonts
from .layout import TEMPLATE_PAGES, BookInput, InteriorLayout, Page, PlacedImage
from .layout import book_typography, propose_font_size, scene_text_zone, story_fits  # de Master-indeling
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
            extra = " De tekstpagina blijft dan leeg." if TEMPLATE_PAGES[placement.template] == 2 and placement.template not in ("spread", MASTER_TEMPLATE) else ""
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

    # --- de Master-indeling: past de tekst in het tekstvak, en staat hij veilig?
    found.extend(_check_master(book, interior))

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
        elif text.overflow and page.template == MASTER_TEMPLATE and text.role == "story":
            pass  # zie _check_master: die zegt hoeveel de tekst te lang is en wat eraan te doen is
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


def _check_master(book: BookInput, interior: InteriorLayout) -> list[Finding]:
    """De controles van de Master-indeling (``master_spread``).

    Blokkerend: tekst die niet in het tekstvak past, en tekst in de onveilige rand bij de vouw of
    de snijlijn. Waar de Master een aanbeveling geeft en geen regel (lettertype, lettergrootte,
    regelafstand, hoe ver het tekstvak naar rechts loopt), blijft het bij een waarschuwing.
    """
    unused = _unused_text_zones(book, interior)
    placements = {placement.scene_id: placement for placement in interior.placements if placement.template == MASTER_TEMPLATE}
    if not placements:
        return unused
    spec = book.spec
    found: list[Finding] = list(unused)
    pages = {page.number: page for page in interior.pages}
    typo = book_typography(book.settings)
    fits = [fit for fit in story_fits(interior) if fit.scene_id in placements]

    # --- één lettergrootte voor het hele boek: wat niet past, wordt gemeld en nooit stilletjes verkleind
    too_long = [fit for fit in fits if not fit.fits and not fit.too_wide]
    advice = ""
    if too_long:
        proposal = propose_font_size(book)
        first, last = proposal.sizes[-1], proposal.sizes[0]
        if proposal.proposed is not None and proposal.proposed < typo.size_pt:
            advice = (
                f"Een kleinere letter kan alleen voor het hele boek: bij {_num(proposal.proposed)} pt past de tekst "
                "van alle scènes. Dat is een voorstel; er wordt niets vanzelf verkleind."
            )
        else:
            advice = (
                f"Bij geen enkele lettergrootte van de Master ({_num(first)} t/m {_num(last)} pt) past alle tekst: "
                "een kleinere letter lost dit niet op."
            )
            if any(fit.too_wide for fit in proposal.overflowing):
                advice += (
                    " Let op: in het boek staat ook een woord dat breder is dan zijn tekstvak (zie die melding); "
                    "los dat eerst op."
                )
    for fit in too_long:
        page = pages[fit.page]
        found.append(
            Finding(
                ERROR,
                "text_overflow",
                f"De verhaaltekst van {_spread(fit.pages)} past niet in het tekstvak: bij {_num(typo.size_pt)} pt is "
                f"hij {_decimal(fit.excess_mm)} mm te hoog ({_line_count(fit.excess_lines)} te veel). De tekst heeft "
                f"{_decimal(fit.height_mm)} mm nodig en het tekstvak is {_decimal(fit.frame_height_mm)} mm hoog. Maak "
                "het tekstvak van deze scène groter (de ivoren zone in de illustratie moet dan ook groter zijn) of "
                f"laat de tekst herzien en goedkeuren. {advice}",
                page.label,
                page.number,
                fit.scene_id,
            )
        )

    # --- tekst in de onveilige rand, en een tekstvak dat verder loopt dan de rustige zone
    outer, gutter = _num(spec.safe_margin_mm), _num(spec.safe_margin_mm + spec.gutter_extra_mm)
    for item in book.scenes:
        placement = placements.get(item.scene.id)
        if placement is None or not item.story_text:
            continue
        zone = scene_text_zone(book.settings, item.layout)
        for number in placement.pages:
            page = pages[number]
            safe = page.guides.safe[0]
            for text in page.texts:
                if text.role != "story":
                    continue
                # Een te lange tekst steekt boven en onder uit zijn tekstvak; dat meldt de fout hierboven al.
                # Hier gaat het om de plek van het vak zelf: wat van de tekst binnen zijn vak staat, telt.
                inside = text.box.intersect(text.frame) or text.box
                if not safe.contains(inside):
                    found.append(
                        Finding(
                            ERROR,
                            "text_in_unsafe_zone",
                            f"De verhaaltekst van {_spread(placement.pages)} staat in de onveilige rand: binnen "
                            f"{outer} mm van de snijlijn of binnen {gutter} mm van de vouw. Daar kan tekst worden "
                            "afgesneden of in de vouw verdwijnen. Schuif het tekstvak van deze scène naar binnen.",
                            page.label,
                            page.number,
                            item.scene.id,
                        )
                    )
                elif not safe.contains(text.frame):
                    found.append(
                        Finding(
                            WARNING,
                            "text_zone_unsafe",
                            f"Het tekstvak van {_spread(placement.pages)} loopt door tot in de onveilige rand (binnen "
                            f"{outer} mm van de snijlijn of {gutter} mm van de vouw). De tekst zelf staat nu veilig, "
                            "maar een langere tekst niet meer. Maak het tekstvak kleiner.",
                            page.label,
                            page.number,
                            item.scene.id,
                        )
                    )
                # Gemeten in de illustratie zelf: die wordt links en rechts een stukje bijgesneden, en bij een
                # beeld dat breder is dan 2:1 schuift de geschilderde zone daardoor op ten opzichte van de pagina.
                reach = _share_of_image(page.images[0], text.frame.right) if page.images else zone["right"]
                if reach > MASTER_QUIET_ZONE_RIGHT + 0.05:
                    found.append(
                        Finding(
                            WARNING,
                            "text_zone_beyond_quiet_zone",
                            f"Het tekstvak van {_spread(placement.pages)} loopt tot {_decimal(reach)}% van de breedte "
                            f"van de illustratie. De rustige ivoren zone van de Master loopt tot "
                            f"{_num(MASTER_QUIET_ZONE_RIGHT)}%; daarna begint de illustratie. Controleer in de preview "
                            "dat er geen tekst over de illustratie staat.",
                            page.label,
                            page.number,
                            item.scene.id,
                        )
                    )

    # --- scènes met een andere indeling: het boek is dan geen geheel volgens de Master
    others = [placement for placement in interior.placements if placement.template != MASTER_TEMPLATE]
    if others:
        where = ", ".join(_spread(placement.pages) for placement in others[:6]) + (" ..." if len(others) > 6 else "")
        count = "1 scène heeft" if len(others) == 1 else f"{len(others)} scènes hebben"
        found.append(
            Finding(
                WARNING,
                "master_mixed_templates",
                f"Dit boek gebruikt de Master-indeling, maar {count} een andere indeling ({where}). Dat mag, maar "
                "het boek is dan niet overal volgens de Master opgemaakt. Kies bij de opmaak voor elke scène de "
                "Master-indeling, of kijk in de preview of het zo bedoeld is.",
                page=others[0].pages[0],
            )
        )

    # --- de typografie van het boek naast de aanbevelingen van de Master
    notes: list[str] = []
    family = fonts.FAMILIES[typo.family]
    if not family.serif:
        notes.append(f"het lettertype is {LAYOUT_FONT_FAMILIES[typo.family].split(' (')[0]} en geen klassieke schreefletter")
    if typo.align != "left":
        notes.append("de tekst is niet links uitgelijnd")
    if not MASTER_FONT_SIZES[0] <= typo.size_pt <= MASTER_FONT_SIZES[-1]:
        notes.append(
            f"de lettergrootte is {_num(typo.size_pt)} pt (de Master werkt met {MASTER_FONT_SIZES[0]} t/m "
            f"{MASTER_FONT_SIZES[-1]} pt)"
        )
    low, high = MASTER_LINE_SPACING
    if not low - 1e-9 <= typo.leading <= high + 1e-9:
        notes.append(f"de regelafstand is {_num(typo.leading)} (aanbevolen: {_num(low)} tot {_num(high)})")
    if _luminance(typo.color) > 0.45:
        notes.append("de tekstkleur is licht en op een ivoren ondergrond slecht leesbaar")
    if notes:
        first_page = min(number for placement in placements.values() for number in placement.pages)
        found.append(
            Finding(
                WARNING,
                "master_typography",
                "Dit boek gebruikt de Master-indeling, maar wijkt af van de typografie van de Master (EB Garamond, "
                f"links uitgelijnd, donkerbruin): {'; '.join(notes)}. Dat mag, maar kijk in de preview of het klopt.",
                page=first_page,
            )
        )
    return found


def _unused_text_zones(book: BookInput, interior: InteriorLayout) -> list[Finding]:
    """Een eigen tekstvak bij een scène zonder de Master-indeling: het wordt niet gebruikt, dus zeg dat.

    Het tekstvak blijft wel bewaard (er wordt niets stilletjes weggegooid): kiest iemand later weer de
    Master-indeling, dan geldt het weer.
    """
    found: list[Finding] = []
    for item, placement in zip(book.scenes, interior.placements, strict=True):
        if item.layout.get("text_zone") is None or placement.template == MASTER_TEMPLATE:
            continue
        found.append(
            Finding(
                WARNING,
                "text_zone_unused",
                "Deze scène heeft een eigen tekstvak, maar dat geldt alleen bij de Master-indeling. Bij de indeling "
                f"“{LAYOUT_TEMPLATES[placement.template]}” staat de tekst op de vaste plek van die indeling; het "
                "tekstvak wordt niet gebruikt. Kies de Master-indeling, of laat het eigen tekstvak weg.",
                scene_label(item.scene),
                placement.pages[0],
                item.scene.id,
            )
        )
    return found


def _spread(pages: tuple[int, ...]) -> str:
    """Hoe een dubbele pagina in een melding heet: "pagina 4–5"."""
    return f"pagina {pages[0]}" if len(pages) == 1 else f"pagina {pages[0]}–{pages[-1]}"


def _share_of_image(placed: PlacedImage, x_mm: float) -> float:
    """Welke plek in de illustratie ligt op deze x-positie van de pagina? In procenten van haar breedte, vanaf links."""
    start, _top, end, _bottom = placed.crop
    return (start + (x_mm - placed.visible.x) / placed.visible.w * (end - start)) * 100


def _luminance(color: tuple[float, float, float]) -> float:
    red, green, blue = color
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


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


def _decimal(value: float) -> str:
    """Een getal met hooguit één decimaal, zoals in "8,3 mm"."""
    return f"{value:.1f}".rstrip("0").rstrip(".").replace(".", ",")
