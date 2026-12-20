"""Van boekgegevens naar pagina's: wat staat waar, in millimeters.

Dit bestand rekent alleen. Het leest geen database en maakt geen PDF: het krijgt de gegevens van
het boek (``BookInput``) en geeft pagina's terug (``Page``) waarop precies staat welk beeld en welke
tekst waar komen. ``pdf.py`` tekent die pagina's, ``checks.py`` beoordeelt ze.

De opbouw van het binnenwerk (het paginaplan):

    pagina 1          titelpagina (rechts): titel, ondertitel en opdracht
    pagina 2 ...      de scènes, in boekvolgorde, elk volgens zijn eigen indeling
    laatste pagina    slotpagina (links), alleen als er een slottekst is

Pagina 1 is een rechterpagina. Daarna liggen steeds een even (links) en een oneven (rechts)
pagina naast elkaar: 2-3, 4-5 ... Een illustratie over twee pagina's moet dus op een even
pagina beginnen.

Het aantal pagina's volgt de inhoud. Er komen geen lege pagina's bij om het werkdoel uit de opmaak
(``page_count``, bijvoorbeeld 24) of het minimum van de drukker te halen: "geen betekenisloze pagina's
om een drukformaat te vullen" (de opdracht; specificatie 03, deel 11 punt 10). Alleen als de inhoud op
een oneven aantal uitkomt, blijft er één pagina leeg, want een boek heeft altijd een even aantal pagina's;
die pagina wordt gemeld. Haalt het boek het minimum van de drukker niet, dan houdt alleen de drukklare
export dat tegen (``checks.py``); een review-PDF kan gewoon.

De review-PDF (``review_pages``) toont hetzelfde boek op het afgewerkte formaat: de voorkant van het
omslag en daarna elke pagina, als uitsnede van precies de pagina's van de drukbestanden.

Tekst is altijd een aparte laag bovenop het beeld: echte letters, nooit pixels in de illustratie.

De typografie (lettertype, grootte, kleur, uitlijning, regelafstand) hoort bij het boek en staat in
de opmaak: één keuze voor het hele boek, nooit per pagina. Bij de indeling van de Master
(``master_spread``) loopt één illustratie over de twee pagina's en staat de tekst in het
**tekstvak**: een rechthoek in procenten van de afgewerkte dubbele pagina, op de plek waar in de
illustratie de ivoren zone is geschilderd. Er wordt daar geen vlak onder de tekst getekend.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace

from ..core.models import ImageRecord, Project, Scene
from ..core.taxonomy import (
    DEFAULT_BOOK_LAYOUT,
    MASTER_BOOK_LAYOUT,
    MASTER_FONT_SIZES,
    MASTER_SCENE_LAYOUT,
    MASTER_TEMPLATE,
    NO_COVER_TEXT,
)
from . import fonts
from .printspec import PrintSpec
from .typeset import Box, Color, PlacedText, SetText, TextStyle, fit_title, place_text, print_text, set_text

# ----------------------------------------------------------------------------
# Vormgeving: één plek voor kleuren, lettergroottes en marges
# ----------------------------------------------------------------------------

BLACK: Color = (0.0, 0.0, 0.0)
WHITE: Color = (1.0, 1.0, 1.0)
PANEL_COLOR: Color = (1.0, 0.992, 0.969)  # warm wit; altijd volledig dekkend (geen transparantie)
PLACEHOLDER_COLOR: Color = (0.90, 0.90, 0.90)
PLACEHOLDER_TEXT: Color = (0.40, 0.40, 0.40)

PANEL_PADDING_MM = 6.0
PANEL_RADIUS_MM = 5.0
MAX_TEXT_WIDTH_MM = 150.0  # langere regels lezen niet prettig voor
OVERLAY_SHARE = 0.45  # tekst in een illustratie beslaat hooguit dit deel van de paginahoogte

TITLE_SIZES: tuple[float, ...] = (36.0, 32.0, 28.0, 24.0, 21.0)
TITLE_MAX_LINES = 4
COVER_TITLE_SIZES: tuple[float, ...] = (48.0, 44.0, 40.0, 36.0, 32.0, 28.0, 24.0)
COVER_TITLE_MAX_LINES = 3
SUBTITLE_SIZE = 17.0
DEDICATION_SIZE = 14.0
CLOSING_SIZE = 13.0
BACK_TEXT_SIZE = 13.0

#: De opschriften van een review-PDF (MOCK, meldingen): klein, maar in een eigen gele balk niet te missen.
BANNER_SIZE = 7.0
BANNER_PADDING_MM = 1.6
BANNER_COLOR: Color = (1.0, 0.89, 0.36)
BANNER_TEXT: Color = (0.18, 0.13, 0.05)
#: Hoeveel van de hoogte van een pagina de balk hooguit mag bedekken. Hij ligt over het boek heen: een hogere
#: balk verbergt te veel om het boek te kunnen lezen en beoordelen (bevinding F5 van de controle van L2).
#: MOCK plus één melding is ruim 9 mm, op een pagina van 210 mm minder dan de helft hiervan.
BANNER_MAX_SHARE = 0.10
#: De plaatshouder van de kaft in een review-PDF.
PLACEHOLDER_TITLE_SIZE = 26.0
PLACEHOLDER_NOTE_SIZE = 12.0

#: Hoeveel pagina's elke indeling van een scène inneemt.
TEMPLATE_PAGES: dict[str, int] = {"spread": 2, "image_left": 2, "image_right": 2, "page": 1, MASTER_TEMPLATE: 2}

#: Welke keuzes van een scène een indeling gebruikt (zie ``_scene_pages``). Een keuze die er niet bij
#: staat, doet bij die indeling niets: het Lab toont haar dan niet. Bij de Master staat de tekst altijd
#: zonder vlak in het tekstvak (``text_zone``); bij een illustratie naast de tekst op een eigen pagina.
TEMPLATE_CHOICES: dict[str, tuple[str, ...]] = {
    "spread": ("text_page", "text_place", "text_style"),
    "page": ("text_place", "text_style"),
    "image_left": (),
    "image_right": (),
    MASTER_TEMPLATE: ("text_zone",),
}


# ----------------------------------------------------------------------------
# Invoer
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class SceneInput:
    scene: Scene
    layout: dict  # template, text_page, text_place, text_style
    image: ImageRecord | None  # het gekozen beeld, als dat er is en het bestand bruikbaar is
    image_problem: str = ""  # "" of waarom er geen bruikbaar beeld is (zie checks.IMAGE_PROBLEMS)
    image_notes: tuple[str, ...] = ()  # bijzonderheden van het bestand (kleurprofiel, transparantie)

    @property
    def story_text(self) -> str:
        """De verhaaltekst zoals hij gedrukt wordt. Leeg als er niets drukbaars in staat."""
        return print_text(self.scene.story_text)


@dataclass(frozen=True)
class BookInput:
    """Alles wat nodig is om het boek op te maken, al opgehaald uit de backend."""

    project: Project
    spec: PrintSpec
    settings: dict  # de volledige opmaak (zie taxonomy.DEFAULT_BOOK_LAYOUT)
    layout_version_id: int | None
    title: str
    subtitle: str
    dedication: str
    closing_text: str
    back_text: str
    scenes: tuple[SceneInput, ...]
    cover_image: ImageRecord | None
    cover_image_problem: str = ""  # "" of waarom er geen bruikbaar omslagbeeld is (zie checks.COVER_IMAGE_PROBLEMS)
    cover_image_notes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        # De teksten van het boek zoals ze gedrukt worden; een titel van alleen onzichtbare tekens is géén titel.
        for name in ("title", "subtitle", "dedication", "closing_text", "back_text"):
            object.__setattr__(self, name, print_text(getattr(self, name)))


@dataclass(frozen=True)
class Typography:
    """De typografie van een boek: één keuze voor alle tekst, zodat het boek één geheel blijft."""

    family: str  # sleutel uit fonts.FAMILIES
    size_pt: float  # de lettergrootte van de verhaaltekst
    color: Color  # de inktkleur van alle donkere tekst
    align: str  # "center" | "left"
    leading: float  # regelafstand als veelvoud van de lettergrootte

    def face(self, style: str = "regular") -> str:
        """Het lettertype van deze familie in een stijl (``"regular"``, ``"italic"``, ``"bold"``)."""
        return fonts.face_key(self.family, style)

    @property
    def body(self) -> TextStyle:
        """De stijl van de verhaaltekst."""
        return TextStyle(self.face(), self.size_pt, self.color, leading=self.leading, align=self.align)


def book_typography(settings: dict) -> Typography:
    """De typografie uit de opmaak van het boek.

    Een opmaak van vóór deze instellingen heeft ze niet; die krijgt de waarden waarmee de boeken
    toen werden gezet (Andika, zwart, gecentreerd, regelafstand 1,5) en ziet er dus uit zoals altijd.
    """

    def value(key: str):
        return settings.get(key, DEFAULT_BOOK_LAYOUT[key])

    return Typography(
        family=value("font_family"),
        size_pt=float(value("font_size")),
        color=hex_to_rgb(value("text_color")),
        align=value("text_align"),
        leading=float(value("line_spacing")),
    )


def master_layout(scene_ids: Iterable[int] = ()) -> dict:
    """Een opmaak volgens de Master voor deze scènes: klaar om op te slaan met ``backend.books.save_layout``.

    EB Garamond 20 pt, donkerbruin, links uitgelijnd, en elke scène als één beeld over twee
    pagina's met de tekst in de ivoren zone. Je krijgt een eigen kopie die je verder mag aanpassen.
    """
    layout = copy.deepcopy(MASTER_BOOK_LAYOUT)
    layout["scenes"] = {str(scene_id): dict(MASTER_SCENE_LAYOUT) for scene_id in scene_ids}
    return layout


# ----------------------------------------------------------------------------
# Uitvoer
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class PlacedImage:
    """Een (deel van een) illustratie op een pagina."""

    image: ImageRecord
    frame: Box  # het vlak dat de hele illustratie vult; mag buiten de pagina doorlopen
    visible: Box  # het deel daarvan dat op déze pagina valt
    crop: tuple[float, float, float, float]  # welk stuk van het bronbeeld in ``visible`` komt (0..1)
    dpi: float  # de werkelijke resolutie in druk
    cropped_share: float  # welk deel van het bronbeeld nergens in beeld komt


@dataclass(frozen=True)
class Panel:
    box: Box
    color: Color
    radius_mm: float = 0.0


@dataclass(frozen=True)
class Guides:
    """Hulplijnen voor de preview. Ze komen nooit in de PDF."""

    trim: Box | None = None  # de snijlijn (binnenwerk) of het zichtbare deel van het omslag
    safe: tuple[Box, ...] = ()  # veilige zones voor tekst
    folds: tuple[float, ...] = ()  # x-posities van vouwen op het omslag (rug en kneep)
    text_zones: tuple[Box, ...] = ()  # het tekstvak van de Master-indeling (de ivoren zone)


@dataclass(frozen=True)
class Page:
    number: int  # 1, 2, 3 ... voor het binnenwerk; 0 voor het omslag en de kaft
    kind: str  # "title" | "scene" | "blank" | "closing" | "cover"; "front": de kaft van een review-PDF
    side: str  # "left" | "right" | "cover"
    width_mm: float
    height_mm: float
    background: Color | None = None  # None: wit papier
    images: tuple[PlacedImage, ...] = ()
    panels: tuple[Panel, ...] = ()
    texts: tuple[PlacedText, ...] = ()
    guides: Guides = field(default_factory=Guides)
    scene_id: int | None = None
    scene_title: str = ""
    template: str = ""
    image_missing: bool = False  # hier hoort een illustratie die er (nog) niet is
    # Opschriften die bovenop alles komen (alleen in een review-PDF: "MOCK - geen echte productie" en meldingen).
    overlay_panels: tuple[Panel, ...] = ()
    overlay_texts: tuple[PlacedText, ...] = ()

    @property
    def box(self) -> Box:
        return Box(0.0, 0.0, self.width_mm, self.height_mm)

    @property
    def label(self) -> str:
        if self.kind == "cover":
            return "Omslag"
        if self.kind == "front":
            return "Kaft"
        names = {"title": "titelpagina", "blank": "lege pagina", "closing": "slotpagina"}
        what = names.get(self.kind) or self.scene_title or "scène"
        return f"Pagina {self.number} · {what}"


@dataclass(frozen=True)
class ScenePlacement:
    """Waar een scène in het boek terecht is gekomen."""

    scene_id: int
    title: str
    template: str
    pages: tuple[int, ...]
    misaligned: bool  # een indeling van twee pagina's die op een rechterpagina begint


@dataclass(frozen=True)
class InteriorLayout:
    pages: tuple[Page, ...]
    placements: tuple[ScenePlacement, ...]
    requested_pages: int  # het werkdoel uit de opmaak (``page_count``); het boek wordt er níét naar opgevuld
    content_pages: int  # titelpagina + scènes
    needed_pages: int  # het natuurlijke aantal pagina's: wat de inhoud vraagt (even, met de slotpagina) = len(pages)
    blank_pages: tuple[int, ...]  # de lege pagina die een oneven aantal even maakt (hooguit één)


@dataclass(frozen=True)
class TextFit:
    """Past de verhaaltekst van één scène in zijn ruimte, bij de lettergrootte van het boek?"""

    scene_id: int
    scene_title: str
    template: str
    pages: tuple[int, ...]  # de pagina's van de scène
    page: int  # de pagina waarop de tekst staat
    fits: bool
    line_count: int
    height_mm: float  # hoe hoog het gezette tekstblok is
    frame_height_mm: float  # hoe hoog het mag zijn
    excess_mm: float  # hoeveel het blok te hoog is (0 als het past)
    excess_lines: int  # hoeveel regels dat zijn, naar boven afgerond
    too_wide: tuple[str, ...]  # woorden die breder zijn dan de kolom


@dataclass(frozen=True)
class FontSizeAdvice:
    """Welke lettergrootte past voor het héle boek? Een voorstel: de opmaak zelf verandert niet."""

    current: float  # de lettergrootte van het boek nu
    fits: bool  # past alle verhaaltekst bij de huidige grootte?
    proposed: float | None  # de grootste onderzochte grootte waarbij alles past; None: geen enkele
    sizes: tuple[float, ...]  # de onderzochte groottes, van groot naar klein
    overflowing: tuple[TextFit, ...]  # wat er bij de huidige grootte niet past


@dataclass(frozen=True)
class CoverGeometry:
    page: Box
    spine: Box
    visible: Box  # wat je van de buitenkant van het boek ziet (zonder de omgevouwen rand)
    front_safe: Box
    back_safe: Box
    front_image: Box  # het vlak van een illustratie op alleen de voorkant


# ----------------------------------------------------------------------------
# Maten
# ----------------------------------------------------------------------------


def page_side(number: int) -> str:
    """Oneven pagina's liggen rechts, even pagina's links."""
    return "right" if number % 2 == 1 else "left"


def page_boxes(spec: PrintSpec, side: str) -> tuple[Box, Box, Box]:
    """De drie vlakken van een binnenwerkpagina: de hele PDF-pagina, de snijlijn en de veilige zone."""
    page = Box(0.0, 0.0, spec.page_width_mm, spec.page_height_mm)
    trim = Box(spec.bleed_x_mm, spec.bleed_y_mm, spec.trim_width_mm, spec.trim_height_mm)
    outer, gutter = spec.safe_margin_mm, spec.safe_margin_mm + spec.gutter_extra_mm
    left, right = (outer, gutter) if side == "left" else (gutter, outer)  # de rug zit aan de binnenkant
    safe = Box(trim.x + left, trim.y + outer, trim.w - left - right, trim.h - 2 * outer)
    return page, trim, safe


def spread_frames(spec: PrintSpec) -> tuple[Box, Box]:
    """Het vlak van een illustratie over twee pagina's, gezien vanaf de eerste en de tweede pagina.

    Het beeld loopt aan de rugkant een stukje door op beide pagina's (de afloop aan de binnenkant),
    zodat er na het binden geen witte streep in het midden kan ontstaan.
    """
    width = spec.spread_width_mm
    first = Box(0.0, 0.0, width, spec.page_height_mm)
    second = Box(spec.page_width_mm - width, 0.0, width, spec.page_height_mm)
    return first, second


def text_zone_frame(spec: PrintSpec, zone: dict) -> tuple[int, Box]:
    """Het tekstvak op de pagina: (0 voor de linker- of 1 voor de rechterpagina, het vak in millimeters).

    ``zone`` staat in procenten van de afgewerkte dubbele pagina (twee bladzijden naast elkaar,
    zonder afloop): ``left`` en ``right`` gemeten vanaf de linker snijrand, ``top`` en ``bottom``
    vanaf de bovenste. De vouw ligt op 50%; een vak ligt altijd helemaal aan één kant daarvan.
    """
    spread_width = 2 * spec.trim_width_mm
    left, right = zone["left"] / 100 * spread_width, zone["right"] / 100 * spread_width
    top, bottom = zone["top"] / 100 * spec.trim_height_mm, zone["bottom"] / 100 * spec.trim_height_mm
    index = 0 if zone["right"] <= 50 else 1
    # Op elke pagina begint het boek zelf na de afloop; de rechterpagina begint bij de vouw.
    x = spec.bleed_x_mm + left - index * spec.trim_width_mm
    return index, Box(x, spec.bleed_y_mm + top, right - left, bottom - top)


def scene_text_zone(settings: dict, scene_layout: dict) -> dict:
    """Het tekstvak dat voor een scène geldt: haar eigen vak, anders dat van het boek, anders dat van de Master."""
    return scene_layout.get("text_zone") or settings.get("text_zone") or DEFAULT_BOOK_LAYOUT["text_zone"]


def artwork_region(placed: PlacedImage, box: Box) -> tuple[float, float, float, float] | None:
    """Welk deel van het bronbeeld wordt onder dit vlak van de pagina gedrukt?

    In fracties van het bronbeeld (links, boven, rechts, onder; 0..1), met de uitsnede erbij verrekend:
    zo meet wie de geschilderde zone onder de tekst bekijkt precies de beeldpunten waar de tekst
    op komt. ``None`` als het vlak buiten het beeld op deze pagina ligt.
    """
    inside = box.intersect(placed.visible)
    if inside is None:
        return None
    left, top, right, bottom = placed.crop
    visible = placed.visible

    def across(x: float) -> float:
        return left + (x - visible.x) / visible.w * (right - left)

    def down(y: float) -> float:
        return top + (y - visible.y) / visible.h * (bottom - top)

    return across(inside.x), down(inside.y), across(inside.right), down(inside.bottom)


def cover_geometry(spec: PrintSpec, page_count: int) -> CoverGeometry:
    """De vlakken van het omslag: achterkant links, rug in het midden, voorkant rechts."""
    width, height = spec.cover_width_mm(page_count), spec.cover_height_mm
    spine_width = spec.spine_mm(page_count)
    spine = Box((width - spine_width) / 2, 0.0, spine_width, height)
    wrap, hinge, margin = spec.cover_wrap_mm, spec.hinge_mm, spec.cover_safe_margin_mm
    visible = Box(wrap, wrap, width - 2 * wrap, height - 2 * wrap)
    safe_top, safe_height = wrap + margin, height - 2 * (wrap + margin)
    front_left = spine.right + hinge + margin
    back_left = wrap + margin
    # Een beeld op alleen de voorkant begint midden in de kneep (de gleuf naast de rug). Schuift het
    # omslag bij het binden een millimeter op, dan blijft de overgang van kleur naar beeld in die gleuf.
    image_left = spine.right + hinge / 2
    return CoverGeometry(
        page=Box(0.0, 0.0, width, height),
        spine=spine,
        visible=visible,
        front_safe=Box(front_left, safe_top, width - wrap - margin - front_left, safe_height),
        back_safe=Box(back_left, safe_top, spine.x - hinge - margin - back_left, safe_height),
        front_image=Box(image_left, 0.0, width - image_left, height),
    )


def place_image(image: ImageRecord, frame: Box, page: Box) -> PlacedImage | None:
    """Vul ``frame`` helemaal met het beeld (bijsnijden vanuit het midden) en bepaal wat op de pagina valt."""
    visible = frame.intersect(page)
    if visible is None or image.width <= 0 or image.height <= 0:
        return None
    scale = max(frame.w / image.width, frame.h / image.height)  # millimeter per pixel
    shown_w, shown_h = frame.w / scale, frame.h / scale  # het deel van het beeld dat het vlak vult
    left = (image.width - shown_w) / 2 + (visible.x - frame.x) / scale
    top = (image.height - shown_h) / 2 + (visible.y - frame.y) / scale
    crop = (
        left / image.width,
        top / image.height,
        (left + visible.w / scale) / image.width,
        (top + visible.h / scale) / image.height,
    )
    cropped_share = 1.0 - (shown_w * shown_h) / (image.width * image.height)
    return PlacedImage(image, frame, visible, crop, 25.4 / scale, max(0.0, cropped_share))


# ----------------------------------------------------------------------------
# Binnenwerk
# ----------------------------------------------------------------------------


def build_interior(book: BookInput) -> InteriorLayout:
    """Het binnenwerk: titelpagina, de scènes en, als er een slottekst is, de slotpagina.

    Het aantal pagina's volgt de inhoud (zie de kop van dit bestand): geen lege pagina's om een werkdoel of
    het minimum van de drukker te halen. Komt de inhoud op een oneven aantal uit, dan blijft één pagina leeg
    (vóór de slotpagina, of als laatste pagina); die staat in ``blank_pages`` en wordt gemeld.
    """
    spec = book.spec
    body = book_typography(book.settings).body

    pages: list[Page] = [_title_page(book)]
    placements: list[ScenePlacement] = []
    number = 2
    for item in book.scenes:
        template = item.layout["template"]
        count = TEMPLATE_PAGES[template]
        scene_pages = _scene_pages(item, number, spec, body, scene_text_zone(book.settings, item.layout))
        pages.extend(scene_pages)
        placements.append(
            ScenePlacement(
                scene_id=item.scene.id,
                title=item.scene.title,
                template=template,
                pages=tuple(page.number for page in scene_pages),
                misaligned=count == 2 and page_side(number) == "right",
            )
        )
        number += count

    content_pages = number - 1
    requested = int(book.settings["page_count"])  # het werkdoel: alleen ter vergelijking (zie checks.py)
    closing = 1 if book.closing_text else 0
    needed = content_pages + closing
    needed += needed % 2  # een boek heeft altijd een even aantal pagina's

    blank_pages: list[int] = []
    if len(pages) < needed - closing:  # de inhoud komt op een oneven aantal uit: één pagina blijft leeg
        blank_pages.append(len(pages) + 1)
        pages.append(_plain_page(len(pages) + 1, "blank", spec))
    if closing:
        pages.append(_closing_page(book, len(pages) + 1))
    return InteriorLayout(
        pages=tuple(pages),
        placements=tuple(placements),
        requested_pages=requested,
        content_pages=content_pages,
        needed_pages=needed,
        blank_pages=tuple(blank_pages),
    )


def _plain_page(number: int, kind: str, spec: PrintSpec, *, text_zones: tuple[Box, ...] = (), **extra) -> Page:
    side = page_side(number)
    page, trim, safe = page_boxes(spec, side)
    return Page(
        number=number,
        kind=kind,
        side=side,
        width_mm=page.w,
        height_mm=page.h,
        guides=Guides(trim=trim, safe=(safe,), text_zones=text_zones),
        **extra,
    )


def _title_page(book: BookInput) -> Page:
    _page, _trim, safe = page_boxes(book.spec, "right")
    width = min(safe.w, MAX_TEXT_WIDTH_MM)
    typo = book_typography(book.settings)  # titelpagina en slotpagina blijven gecentreerd, in de letter en inkt van het boek
    blocks: list[tuple[str, SetText, float]] = []  # (rol, gezette tekst, wit erboven)
    if book.title:
        title = fit_title(book.title, typo.face("bold"), typo.color, width, TITLE_SIZES, TITLE_MAX_LINES)
        blocks.append(("title", title, 0.0))
    if book.subtitle:
        style = TextStyle(typo.face(), SUBTITLE_SIZE, typo.color, leading=1.35)
        blocks.append(("subtitle", set_text(book.subtitle, style, width), 5.0))
    if book.dedication:
        style = TextStyle(typo.face("italic"), DEDICATION_SIZE, typo.color, leading=1.5)
        blocks.append(("dedication", set_text(book.dedication, style, min(width, 120.0)), 22.0))
    texts = _stack(blocks, safe, valign="center")
    return _plain_page(1, "title", book.spec, texts=texts)


def _closing_page(book: BookInput, number: int) -> Page:
    _page, _trim, safe = page_boxes(book.spec, page_side(number))
    texts: tuple[PlacedText, ...] = ()
    if book.closing_text:
        typo = book_typography(book.settings)
        style = TextStyle(typo.face("italic"), CLOSING_SIZE, typo.color, leading=1.5)
        set_ = set_text(book.closing_text, style, min(safe.w, 120.0))
        texts = (place_text(set_, safe, role="closing", valign="center"),)
    return _plain_page(number, "closing", book.spec, texts=texts)


def _scene_pages(
    item: SceneInput, first_number: int, spec: PrintSpec, body: TextStyle, zone: dict | None = None
) -> list[Page]:
    template = item.layout["template"]
    if template == MASTER_TEMPLATE:
        return _master_pages(item, first_number, spec, body, zone or DEFAULT_BOOK_LAYOUT["text_zone"])
    if template == "page":
        return [_image_page(item, first_number, spec, body, frame=None, with_text=True)]
    if template == "spread":
        first_frame, second_frame = spread_frames(spec)
        text_first = item.layout["text_page"] == "left"
        return [
            _image_page(item, first_number, spec, body, frame=first_frame, with_text=text_first),
            _image_page(item, first_number + 1, spec, body, frame=second_frame, with_text=not text_first),
        ]
    image_first = template == "image_left"
    image_number = first_number if image_first else first_number + 1
    text_number = first_number + 1 if image_first else first_number
    pages = [
        _image_page(item, image_number, spec, body, frame=None, with_text=False),
        _text_page(item, text_number, spec, body),
    ]
    return sorted(pages, key=lambda page: page.number)


def _master_pages(item: SceneInput, first_number: int, spec: PrintSpec, body: TextStyle, zone: dict) -> list[Page]:
    """De indeling van de Master: één illustratie over twee pagina's, de tekst in het tekstvak.

    De illustratie loopt aan de buitenkanten door tot in de afloop en wordt alleen bijgesneden,
    nooit vervormd of vergroot. De tekst staat links uitgelijnd (volgens de stijl van het boek) en
    verticaal in het midden van het tekstvak. Er komt géén vlak onder: het ivoor waar de tekst op
    staat, hoort bij de illustratie zelf.

    Is er ruimte, dan mag een alinea een regel extra krijgen voor een natuurlijkere regelval
    (``set_text(..., roomy=True)``). Past de tekst dan niet meer, dan wordt hij zo compact mogelijk
    gezet; past hij ook zo niet, dan meldt de controle hoeveel hij te lang is.
    """
    zone_index, frame = text_zone_frame(spec, zone)
    pages: list[Page] = []
    for index, image_frame in enumerate(spread_frames(spec)):
        number = first_number + index
        page, _trim, _safe = page_boxes(spec, page_side(number))
        placed = place_image(item.image, image_frame, page) if item.image is not None else None
        texts: tuple[PlacedText, ...] = ()
        if index == zone_index and item.story_text:
            set_ = set_text(item.story_text, body, frame.w, roomy=True)
            if set_.height_mm > frame.h:
                set_ = set_text(item.story_text, body, frame.w)
            texts = (place_text(set_, frame, role="story", valign="center"),)
        pages.append(
            _plain_page(
                number,
                "scene",
                spec,
                text_zones=(frame,) if index == zone_index else (),
                images=(placed,) if placed is not None else (),
                texts=texts,
                scene_id=item.scene.id,
                scene_title=item.scene.title,
                template=item.layout["template"],
                image_missing=placed is None,
            )
        )
    return pages


def _image_page(
    item: SceneInput,
    number: int,
    spec: PrintSpec,
    body: TextStyle,
    *,
    frame: Box | None,
    with_text: bool,
) -> Page:
    """Een pagina die helemaal gevuld is met (een deel van) de illustratie, eventueel met tekst erin."""
    page, _trim, safe = page_boxes(spec, page_side(number))
    placed = place_image(item.image, frame or page, page) if item.image is not None else None
    texts: tuple[PlacedText, ...] = ()
    panels: tuple[Panel, ...] = ()
    if with_text and item.story_text:
        text, panel = _overlay(
            item.story_text, body, safe, place=item.layout["text_place"], style_key=item.layout["text_style"]
        )
        texts = (text,)
        panels = (panel,) if panel is not None else ()
    return _plain_page(
        number,
        "scene",
        spec,
        images=(placed,) if placed is not None else (),
        panels=panels,
        texts=texts,
        scene_id=item.scene.id,
        scene_title=item.scene.title,
        template=item.layout["template"],
        image_missing=placed is None,
    )


def _text_page(item: SceneInput, number: int, spec: PrintSpec, body: TextStyle) -> Page:
    """Een witte pagina met de verhaaltekst in het midden, tegenover de illustratie."""
    _page, _trim, safe = page_boxes(spec, page_side(number))
    texts: tuple[PlacedText, ...] = ()
    if item.story_text:
        set_ = set_text(item.story_text, body, min(safe.w, MAX_TEXT_WIDTH_MM))
        texts = (place_text(set_, _block_frame(safe, set_), role="story", valign="center"),)
    return _plain_page(
        number,
        "scene",
        spec,
        texts=texts,
        scene_id=item.scene.id,
        scene_title=item.scene.title,
        template=item.layout["template"],
    )


def _overlay(text: str, body: TextStyle, safe: Box, *, place: str, style_key: str) -> tuple[PlacedText, Panel | None]:
    """Tekst bovenop een illustratie: boven of onder in de veilige zone, eventueel op een licht vlak."""
    style = replace(body, color=WHITE) if style_key == "light" else body  # donkere tekst: de inkt van het boek
    zone_height = safe.h * OVERLAY_SHARE
    zone = Box(safe.x, safe.y if place == "top" else safe.bottom - zone_height, safe.w, zone_height)
    inner = zone.inset(PANEL_PADDING_MM)
    set_ = set_text(text, style, min(inner.w, MAX_TEXT_WIDTH_MM))
    placed = place_text(set_, _block_frame(inner, set_), role="story", valign=place)
    panel = None
    if style_key == "panel":
        panel = Panel(placed.box.inset(-PANEL_PADDING_MM), PANEL_COLOR, PANEL_RADIUS_MM)
    return placed, panel


# ----------------------------------------------------------------------------
# Eén lettergrootte voor het hele boek
# ----------------------------------------------------------------------------


def story_fits(interior: InteriorLayout) -> tuple[TextFit, ...]:
    """Per scène met verhaaltekst: past de tekst in zijn ruimte, en zo niet, hoeveel is hij te lang?"""
    by_scene: dict[int, list[Page]] = {}
    for page in interior.pages:
        if page.scene_id is not None:
            by_scene.setdefault(page.scene_id, []).append(page)
    fits: list[TextFit] = []
    for placement in interior.placements:
        for page in by_scene.get(placement.scene_id, ()):
            for text in page.texts:
                if text.role != "story":
                    continue
                excess = max(0.0, text.box.h - text.frame.h)
                fits.append(
                    TextFit(
                        scene_id=placement.scene_id,
                        scene_title=placement.title,
                        template=placement.template,
                        pages=placement.pages,
                        page=page.number,
                        fits=not text.overflow,
                        line_count=len(text.lines),
                        height_mm=text.box.h,
                        frame_height_mm=text.frame.h,
                        excess_mm=excess,
                        excess_lines=math.ceil(excess / text.style.line_height_mm - 1e-6) if excess > 0.01 else 0,
                        too_wide=text.too_wide,
                    )
                )
    return tuple(fits)


def propose_font_size(book: BookInput, sizes: Sequence[float] | None = None) -> FontSizeAdvice:
    """Zoek de grootste lettergrootte waarbij de verhaaltekst van álle scènes past.

    Het boek houdt één lettergrootte: er wordt nooit per pagina verkleind en hier verandert niets
    aan de opmaak. Wie dit aanroept (een mens in het Production Lab, of later de orchestrator)
    beslist of het voorstel wordt overgenomen. ``sizes`` is het bereik waarbinnen gezocht wordt;
    standaard dat van de Master (18 t/m 22 pt). Hele groottes komen terug als geheel getal, zodat
    een voorstel zo in de opmaak kan (``font_size``).
    """

    def plain(size: float) -> float:
        return int(size) if float(size).is_integer() else float(size)

    current = plain(book_typography(book.settings).size_pt)
    overflowing = tuple(fit for fit in story_fits(build_interior(book)) if not fit.fits)
    candidates = tuple(sorted({plain(size) for size in (MASTER_FONT_SIZES if sizes is None else sizes)}, reverse=True))
    proposed: float | None = None
    for size in candidates:
        if size == current:
            fits_all = not overflowing
        else:
            trial = replace(book, settings={**book.settings, "font_size": size})
            fits_all = all(fit.fits for fit in story_fits(build_interior(trial)))
        if fits_all:
            proposed = size
            break
    return FontSizeAdvice(current, not overflowing, proposed, candidates, overflowing)


# ----------------------------------------------------------------------------
# Omslag
# ----------------------------------------------------------------------------


def build_cover(book: BookInput, page_count: int) -> Page:
    """Het omslag als één pagina: achterkant, rug en voorkant naast elkaar."""
    spec = book.spec
    geometry = cover_geometry(spec, page_count)
    settings = book.settings["cover"]
    color = hex_to_rgb(settings["color"])
    wrap_around = settings["layout"] == "wrap"

    placed = None
    if book.cover_image is not None:
        frame = geometry.page if wrap_around else geometry.front_image
        placed = place_image(book.cover_image, frame, geometry.page)

    texts: list[PlacedText] = []
    panels: list[Panel] = []

    # --- voorkant: titel en ondertitel, in de letter van het boek; donkere tekst in de inkt van het boek
    typo = book_typography(book.settings)
    title_style = settings["title_style"]
    title_color = WHITE if title_style == "light" else typo.color
    inner = geometry.front_safe.inset(PANEL_PADDING_MM)
    blocks: list[tuple[str, SetText, float]] = []
    if book.title:
        title = fit_title(book.title, typo.face("bold"), title_color, inner.w, COVER_TITLE_SIZES, COVER_TITLE_MAX_LINES)
        blocks.append(("title", title, 0.0))
    if book.subtitle:
        style = TextStyle(typo.face(), SUBTITLE_SIZE, title_color, leading=1.35)
        blocks.append(("subtitle", set_text(book.subtitle, style, inner.w), 4.0))
    front_texts = _stack(blocks, inner, valign=settings["title_place"])
    if front_texts and title_style == "panel":
        panels.append(Panel(_union(text.box for text in front_texts).inset(-PANEL_PADDING_MM), PANEL_COLOR, PANEL_RADIUS_MM))
    texts.extend(front_texts)

    # --- achterkant: korte tekst in het midden
    if book.back_text:
        on_image = wrap_around and placed is not None
        back_color = typo.color if on_image or _is_light(color) else WHITE
        back_inner = geometry.back_safe.inset(PANEL_PADDING_MM)
        style = TextStyle(typo.face(), BACK_TEXT_SIZE, back_color, leading=1.5)
        set_ = set_text(book.back_text, style, min(back_inner.w, 130.0))
        back = place_text(set_, back_inner, role="back", valign="center")
        if on_image:
            panels.append(Panel(back.box.inset(-PANEL_PADDING_MM), PANEL_COLOR, PANEL_RADIUS_MM))
        texts.append(back)

    folds = (
        geometry.spine.x - spec.hinge_mm,
        geometry.spine.x,
        geometry.spine.right,
        geometry.spine.right + spec.hinge_mm,
    )
    return Page(
        number=0,
        kind="cover",
        side="cover",
        width_mm=geometry.page.w,
        height_mm=geometry.page.h,
        background=color,
        images=(placed,) if placed is not None else (),
        panels=tuple(panels),
        texts=tuple(texts),
        guides=Guides(trim=geometry.visible, safe=(geometry.back_safe, geometry.front_safe), folds=folds),
        image_missing=placed is None,
    )


# ----------------------------------------------------------------------------
# De review-PDF: het boek op het afgewerkte formaat, in leesvolgorde
# ----------------------------------------------------------------------------


def front_cover_window(spec: PrintSpec, page_count: int) -> Box:
    """Waar op het omslag de voorkant van het afgewerkte boek ligt: een vlak van het formaat van het boek.

    Het zichtbare omslag is iets groter dan het boek (het bord steekt boven, onder en aan de snijkant uit).
    Het vlak ligt daarom tegen de buitenkant van de voorkant, met boven, onder en aan de snijkant hetzelfde
    stukje rand; de titel (in de veilige zone van de voorkant) valt er altijd binnen.
    """
    geometry = cover_geometry(spec, page_count)
    visible = geometry.visible
    overhang = max(0.0, (visible.h - spec.trim_height_mm) / 2)
    x = max(geometry.spine.right, visible.right - overhang - spec.trim_width_mm)
    return Box(x, visible.y + overhang, spec.trim_width_mm, spec.trim_height_mm)


def window_page(page: Page, window: Box, *, number: int | None = None, kind: str | None = None) -> Page:
    """Een uitsnede van een pagina als nieuwe pagina van precies dat formaat.

    Alles schuift mee, niets wordt opnieuw opgemaakt of geschaald: een beeld houdt zijn resolutie, de tekst
    staat letter voor letter zoals op de drukpagina. Wat buiten de uitsnede valt (de afloop), verdwijnt.
    """
    dx, dy = window.x, window.y

    def shift(box: Box) -> Box:
        return Box(box.x - dx, box.y - dy, box.w, box.h)

    images: list[PlacedImage] = []
    for placed in page.images:
        inside = placed.visible.intersect(window)
        region = artwork_region(placed, inside) if inside is not None else None
        if inside is None or region is None:
            continue
        images.append(replace(placed, frame=shift(placed.frame), visible=shift(inside), crop=region))
    panels = tuple(replace(panel, box=shift(panel.box)) for panel in page.panels if panel.box.intersect(window))
    texts = tuple(_shift_text(text, dx, dy) for text in page.texts if text.box.intersect(window) is not None)
    return replace(
        page,
        number=page.number if number is None else number,
        kind=page.kind if kind is None else kind,
        width_mm=window.w,
        height_mm=window.h,
        images=tuple(images),
        panels=panels,
        texts=texts,
        guides=Guides(),
    )


def cover_placeholder_page(book: BookInput, note: str = "") -> Page:
    """De kaftpagina van een review-PDF zonder (bruikbare) kaft: grijs, met "Nog geen kaft gekozen".

    Bewust onmiskenbaar een plaatshouder: geen titel op een effen kleur die voor een echte kaft kan
    doorgaan. ``note`` zegt waarom er geen kaft is als er wél een gekozen is (bijvoorbeeld afgekeurd).
    """
    spec = book.spec
    box = Box(0.0, 0.0, spec.trim_width_mm, spec.trim_height_mm)
    inner = box.inset(spec.cover_safe_margin_mm + PANEL_PADDING_MM)
    typo = book_typography(book.settings)
    heading = TextStyle(typo.face("bold"), PLACEHOLDER_TITLE_SIZE, PLACEHOLDER_TEXT, leading=1.25)
    blocks: list[tuple[str, SetText, float]] = [("placeholder", set_text(NO_COVER_TEXT, heading, inner.w), 0.0)]
    explanation = note or (
        "De kaft is een apart ontworpen beeld. Kies het bij Opmaak en export (Opmaak, De kaft). Een illustratie "
        "uit het boek wordt nooit vanzelf de kaft."
    )
    style = TextStyle(typo.face(), PLACEHOLDER_NOTE_SIZE, PLACEHOLDER_TEXT, leading=1.4)
    blocks.append(("placeholder", set_text(explanation, style, min(inner.w, 140.0)), 8.0))
    return Page(
        number=0,
        kind="front",
        side="cover",
        width_mm=box.w,
        height_mm=box.h,
        background=PLACEHOLDER_COLOR,
        texts=_stack(blocks, inner, valign="center"),
    )


def review_pages(
    book: BookInput,
    interior: InteriorLayout,
    cover: Page,
    *,
    banners: Sequence[str] = (),
    cover_note: str = "",
) -> tuple[Page, ...]:
    """De pagina's van een review-PDF of vrijgegeven boek: eerst de kaft, dan het binnenwerk, in leesvolgorde.

    Elke pagina heeft het afgewerkte formaat van het boek (zonder afloop). De kaft is de voorkant van het
    omslag (``front_cover_window``); zonder kaftbeeld komt er de plaatshouder "Nog geen kaft gekozen"
    (``cover_placeholder_page``, met ``cover_note`` als de gekozen kaft niet bruikbaar is). ``banners`` komen
    op elke pagina, in een eigen balk bovenaan, boven alles: "MOCK - geen echte productie" en meldingen zoals
    "Gemaakt met voorlopige standaarden" (ontwerp N9, N11).
    """
    spec = book.spec
    if book.cover_image is not None:
        front = window_page(cover, front_cover_window(spec, len(interior.pages)), kind="front")
        # Het omslag zelf heeft geen plaatshouder nodig: het beeld staat erop.
        front = replace(front, image_missing=False)
    else:
        front = cover_placeholder_page(book, cover_note)
    trim = Box(spec.bleed_x_mm, spec.bleed_y_mm, spec.trim_width_mm, spec.trim_height_mm)
    pages = [front, *(window_page(page, trim) for page in interior.pages)]
    return tuple(_with_banners(page, banners) for page in pages)


def banner_text(width_mm: float, banners: Sequence[str]) -> SetText | None:
    """De opschriften (MOCK, meldingen) gezet voor de balk over de hele breedte van een pagina, elk op een
    eigen regel; ``None`` als er niets te zetten is. De balk is ``banner_height_mm`` hoog."""
    lines = [print_text(banner) for banner in banners if print_text(banner)]
    if not lines:
        return None
    style = TextStyle(fonts.face_key(fonts.DEFAULT_FAMILY, "bold"), BANNER_SIZE, BANNER_TEXT, leading=1.3)
    return set_text("\n".join(lines), style, width_mm - 2 * BANNER_PADDING_MM)


def banner_height_mm(set_: SetText) -> float:
    """Hoe hoog de balk wordt met deze gezette opschriften (``banner_text``)."""
    return set_.height_mm + 2 * BANNER_PADDING_MM


def _with_banners(page: Page, banners: Sequence[str]) -> Page:
    """Zet de opschriften in een gele balk bovenaan de pagina (over de hele breedte), boven alles."""
    set_ = banner_text(page.width_mm, banners)
    if set_ is None:
        return page
    width = page.width_mm - 2 * BANNER_PADDING_MM
    frame = Box(BANNER_PADDING_MM, BANNER_PADDING_MM, width, set_.height_mm)
    band = Panel(Box(0.0, 0.0, page.width_mm, banner_height_mm(set_)), BANNER_COLOR)
    text = place_text(set_, frame, role="banner", valign="top")
    return replace(page, overlay_panels=(*page.overlay_panels, band), overlay_texts=(*page.overlay_texts, text))


def _shift_text(text: PlacedText, dx: float, dy: float) -> PlacedText:
    def shift(box: Box) -> Box:
        return Box(box.x - dx, box.y - dy, box.w, box.h)

    lines = tuple(replace(line, x_mm=line.x_mm - dx, baseline_mm=line.baseline_mm - dy) for line in text.lines)
    return replace(text, box=shift(text.box), frame=shift(text.frame), lines=lines)


# ----------------------------------------------------------------------------
# Hulpfuncties
# ----------------------------------------------------------------------------


def _stack(blocks: list[tuple[str, SetText, float]], frame: Box, *, valign: str) -> tuple[PlacedText, ...]:
    """Zet tekstblokken onder elkaar in ``frame``, met het opgegeven wit boven elk blok."""
    if not blocks:
        return ()
    total = sum(set_.height_mm + gap for _role, set_, gap in blocks)
    if valign == "top":
        cursor = frame.y
    elif valign == "bottom":
        cursor = frame.bottom - total
    else:
        cursor = frame.cy - total / 2
    placed: list[PlacedText] = []
    for role, set_, gap in blocks:
        cursor += gap
        placed.append(place_text(set_, frame, role=role, top=cursor))
        cursor += set_.height_mm
    return tuple(placed)


def _block_frame(frame: Box, set_: SetText) -> Box:
    """Waar een tekstblok komt in een indeling die om het midden is gebouwd (tekstpagina, tekst in het beeld).

    Gecentreerde tekst gebruikt gewoon ``frame``. Links uitgelijnde tekst zou anders tegen de linkerkant
    van de pagina plakken; daarom staat het blok als geheel in het midden en beginnen de regels links in
    het blok. (De Master-indeling gebruikt dit niet: daar begint de tekst links in het tekstvak.)
    """
    if set_.style.align != "left" or set_.width_mm >= frame.w:
        return frame
    return Box(frame.cx - set_.width_mm / 2, frame.y, set_.width_mm, frame.h)


def _union(boxes) -> Box:
    boxes = list(boxes)
    x, y = min(box.x for box in boxes), min(box.y for box in boxes)
    right, bottom = max(box.right for box in boxes), max(box.bottom for box in boxes)
    return Box(x, y, right - x, bottom - y)


def hex_to_rgb(value: str) -> Color:
    """``"#22304A"`` -> ``(0.13, 0.19, 0.29)``."""
    value = value.lstrip("#")
    return (int(value[0:2], 16) / 255, int(value[2:4], 16) / 255, int(value[4:6], 16) / 255)


def _is_light(color: Color) -> bool:
    """Is dit een lichte kleur? Dan hoort er donkere tekst op."""
    red, green, blue = color
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue > 0.55
