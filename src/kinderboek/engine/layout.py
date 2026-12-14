"""Van boekgegevens naar pagina's: wat staat waar, in millimeters.

Dit bestand rekent alleen. Het leest geen database en maakt geen PDF: het krijgt de gegevens van
het boek (``BookInput``) en geeft pagina's terug (``Page``) waarop precies staat welk beeld en welke
tekst waar komen. ``pdf.py`` tekent die pagina's, ``checks.py`` beoordeelt ze.

De opbouw van het binnenwerk:

    pagina 1          titelpagina (rechts): titel, ondertitel en opdracht
    pagina 2 ...      de scènes, in boekvolgorde, elk volgens zijn eigen indeling
    laatste pagina    slotpagina (links): de slottekst, of leeg

Pagina 1 is een rechterpagina. Daarna liggen steeds een even (links) en een oneven (rechts)
pagina naast elkaar: 2-3, 4-5 ... Een illustratie over twee pagina's moet dus op een even
pagina beginnen.

Tekst is altijd een aparte laag bovenop het beeld: echte letters, nooit pixels in de illustratie.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from ..core.models import ImageRecord, Project, Scene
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

#: Hoeveel pagina's elke indeling van een scène inneemt.
TEMPLATE_PAGES: dict[str, int] = {"spread": 2, "image_left": 2, "image_right": 2, "page": 1}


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


@dataclass(frozen=True)
class Page:
    number: int  # 1, 2, 3 ... voor het binnenwerk; 0 voor het omslag
    kind: str  # "title" | "scene" | "blank" | "closing" | "cover"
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

    @property
    def box(self) -> Box:
        return Box(0.0, 0.0, self.width_mm, self.height_mm)

    @property
    def label(self) -> str:
        if self.kind == "cover":
            return "Omslag"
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
    requested_pages: int  # zoals ingesteld
    content_pages: int  # titelpagina + scènes
    needed_pages: int  # wat de inhoud minimaal nodig heeft (even, inclusief slottekst)
    blank_pages: tuple[int, ...]  # lege pagina's vóór de slotpagina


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
    spec = book.spec
    body = TextStyle("regular", float(book.settings["font_size"]), BLACK)

    pages: list[Page] = [_title_page(book)]
    placements: list[ScenePlacement] = []
    number = 2
    for item in book.scenes:
        template = item.layout["template"]
        count = TEMPLATE_PAGES[template]
        scene_pages = _scene_pages(item, number, spec, body)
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
    requested = int(book.settings["page_count"])
    needed = content_pages + (1 if book.closing_text else 0)
    needed += needed % 2  # een boek heeft altijd een even aantal pagina's
    total = max(requested, needed)

    blank_pages: list[int] = []
    while len(pages) < total - 1:
        blank_pages.append(len(pages) + 1)
        pages.append(_plain_page(len(pages) + 1, "blank", spec))
    if len(pages) < total:
        pages.append(_closing_page(book, total))
    return InteriorLayout(
        pages=tuple(pages),
        placements=tuple(placements),
        requested_pages=requested,
        content_pages=content_pages,
        needed_pages=needed,
        blank_pages=tuple(blank_pages),
    )


def _plain_page(number: int, kind: str, spec: PrintSpec, **extra) -> Page:
    side = page_side(number)
    page, trim, safe = page_boxes(spec, side)
    return Page(
        number=number,
        kind=kind,
        side=side,
        width_mm=page.w,
        height_mm=page.h,
        guides=Guides(trim=trim, safe=(safe,)),
        **extra,
    )


def _title_page(book: BookInput) -> Page:
    _page, _trim, safe = page_boxes(book.spec, "right")
    width = min(safe.w, MAX_TEXT_WIDTH_MM)
    blocks: list[tuple[str, SetText, float]] = []  # (rol, gezette tekst, wit erboven)
    if book.title:
        blocks.append(("title", fit_title(book.title, "bold", BLACK, width, TITLE_SIZES, TITLE_MAX_LINES), 0.0))
    if book.subtitle:
        style = TextStyle("regular", SUBTITLE_SIZE, BLACK, leading=1.35)
        blocks.append(("subtitle", set_text(book.subtitle, style, width), 5.0))
    if book.dedication:
        style = TextStyle("italic", DEDICATION_SIZE, BLACK, leading=1.5)
        blocks.append(("dedication", set_text(book.dedication, style, min(width, 120.0)), 22.0))
    texts = _stack(blocks, safe, valign="center")
    return _plain_page(1, "title", book.spec, texts=texts)


def _closing_page(book: BookInput, number: int) -> Page:
    _page, _trim, safe = page_boxes(book.spec, page_side(number))
    texts: tuple[PlacedText, ...] = ()
    if book.closing_text:
        style = TextStyle("italic", CLOSING_SIZE, BLACK, leading=1.5)
        set_ = set_text(book.closing_text, style, min(safe.w, 120.0))
        texts = (place_text(set_, safe, role="closing", valign="center"),)
    return _plain_page(number, "closing", book.spec, texts=texts)


def _scene_pages(item: SceneInput, first_number: int, spec: PrintSpec, body: TextStyle) -> list[Page]:
    template = item.layout["template"]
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
        texts = (place_text(set_, safe, role="story", valign="center"),)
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
    style = replace(body, color=WHITE if style_key == "light" else BLACK)
    zone_height = safe.h * OVERLAY_SHARE
    zone = Box(safe.x, safe.y if place == "top" else safe.bottom - zone_height, safe.w, zone_height)
    inner = zone.inset(PANEL_PADDING_MM)
    set_ = set_text(text, style, min(inner.w, MAX_TEXT_WIDTH_MM))
    placed = place_text(set_, inner, role="story", valign=place)
    panel = None
    if style_key == "panel":
        panel = Panel(placed.box.inset(-PANEL_PADDING_MM), PANEL_COLOR, PANEL_RADIUS_MM)
    return placed, panel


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

    # --- voorkant: titel en ondertitel
    title_style = settings["title_style"]
    title_color = WHITE if title_style == "light" else BLACK
    inner = geometry.front_safe.inset(PANEL_PADDING_MM)
    blocks: list[tuple[str, SetText, float]] = []
    if book.title:
        title = fit_title(book.title, "bold", title_color, inner.w, COVER_TITLE_SIZES, COVER_TITLE_MAX_LINES)
        blocks.append(("title", title, 0.0))
    if book.subtitle:
        style = TextStyle("regular", SUBTITLE_SIZE, title_color, leading=1.35)
        blocks.append(("subtitle", set_text(book.subtitle, style, inner.w), 4.0))
    front_texts = _stack(blocks, inner, valign=settings["title_place"])
    if front_texts and title_style == "panel":
        panels.append(Panel(_union(text.box for text in front_texts).inset(-PANEL_PADDING_MM), PANEL_COLOR, PANEL_RADIUS_MM))
    texts.extend(front_texts)

    # --- achterkant: korte tekst in het midden
    if book.back_text:
        on_image = wrap_around and placed is not None
        back_color = BLACK if on_image or _is_light(color) else WHITE
        back_inner = geometry.back_safe.inset(PANEL_PADDING_MM)
        style = TextStyle("regular", BACK_TEXT_SIZE, back_color, leading=1.5)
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
