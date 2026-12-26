"""Een compleet, fictief voorbeeldboek om de opmaak en de PDF-export mee te bekijken.

Het gewone voorbeeldproject (``kinderboek.demo``) is bedoeld om het beoordelen en vergelijken uit
te proberen en heeft maar een paar scènes. Dit voorbeeld is een **heel boek van 24 pagina's**:
twaalf scènes, elk met een gekozen illustratie op drukresolutie, een apart omslagbeeld en een
opgeslagen opmaak waarin alle indelingen van de vrije boekvorm voorkomen. Een boek in Standaard V2 maakt
``kinderboek.demo_v2``.

Alles is verzonnen. De "illustraties" tekent deze code zelf met Pillow: het zijn **placeholders,
geen AI-uitvoer**, en dat staat ook in elk beeld. Ze zijn er om de techniek te kunnen controleren
(doorlopen over twee pagina's, afloop, tekst in het beeld), niet om mooi te zijn. De goedkeuring bij elk
beeld is ook een voorbeeld: niemand heeft ze echt beoordeeld.

Net als ``kinderboek.demo`` gebruikt dit bestand alleen de publieke API van de centrale backend.

Gebruik::

    python -m kinderboek.demo_book
"""

from __future__ import annotations

import io
import math
import random

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .core import Backend
from .core.models import Project
from .demo import BANNER, DEMO_ACTOR, PLACEHOLDER_SOURCE
from .engine.fonts import FONT_DIR
from .engine.layout import cover_geometry
from .engine.printspec import DEFAULT_SPEC, PrintSpec, pixels_for

DEMO_BOOK_TITLE = "Voorbeeld: Mila en de verdwenen ster (compleet boek)"

#: Een boek wordt alleen vrijgegeven en gedrukt als elk beeld is goedgekeurd (Standaard V2, deel 7). In een
#: voorbeeldboek is die goedkeuring verzonnen; naam en toelichting zeggen dat eerlijk.
DEMO_REVIEWER = "Voorbeeldbeoordelaar (fictief)"
DEMO_REVIEW_NOTE = "Voorbeeld: een verzonnen goedkeuring, zodat het voorbeeldboek de hele weg kan laten zien."

NIGHT_TOP, NIGHT_BOTTOM = "#0E1730", "#2A4480"
GRASS, GRASS_DARK = "#2F5238", "#22402B"
PINE, PINE_DARK, TRUNK = "#1F4D3A", "#163829", "#4A3523"
PATH = "#8C7550"
YELLOW, RED, BLUE = "#F2C230", "#C8372D", "#2F5FA8"
SKIN, HAIR, EYES = "#E8B58E", "#6B4226", "#3F7A4A"
FOX, WHITE = "#E07A2B", "#FFFFFF"
GLOW, STAR, STAR_EDGE = "#FBE9A6", "#F7D048", "#C99A1B"
CREAM, WALL, FLOOR, WOOD = "#F6EFDD", "#1F2F57", "#D9B98A", "#8A5A2B"
WATER, WATER_LIGHT = "#2E5C91", "#4C7DB5"
OWL, OWL_LIGHT = "#7A5A3A", "#C9A77A"

#: (titel, verhaaltekst, illustratiebeschrijving, indeling, beeldvorm, tekenfunctie)
#: De indelingen zijn zo gekozen dat elke indeling van twee pagina's op een even pagina begint.
_SCENES: tuple[tuple[str, str, str, dict, str, str], ...] = (
    (
        "De ster is weg",
        "Elke avond telt Mila de sterren. Maar vanavond klopt er iets niet.\n“Pip,” fluistert ze, “mijn lievelingsster is weg!”",
        "Mila staat op haar bed en kijkt door het raam naar de hemel. Pip zit op de gele deken.",
        {"template": "image_right"},
        "page",
        "bedroom_awake",
    ),
    (
        "De lantaarn",
        "Mila pakt de lantaarn van de haak naast de deur.\n“Kom, Pip. We gaan haar zoeken.”",
        "Mila reikt naar de lantaarn naast de deur van haar kamer. Pip onder haar arm.",
        {"template": "image_left"},
        "page",
        "lantern_by_door",
    ),
    (
        "Naar buiten",
        "Buiten is het stil. Het gras is nat van de dauw en de maan kijkt nieuwsgierig mee.",
        "Mila loopt met de lantaarn het huis uit, de heuvel op. Grote maan, veel sterren.",
        {"template": "spread", "text_page": "right", "text_place": "bottom", "text_style": "light"},
        "spread",
        "moonlit_hills",
    ),
    (
        "Het donkere bos",
        "Met de lantaarn in haar hand en Pip onder haar arm loopt Mila het donkere bos in. De dennen fluisteren zacht.",
        "Smal pad tussen hoge dennen. Het enige licht komt van de lantaarn.",
        {"template": "spread", "text_page": "left", "text_place": "top", "text_style": "panel"},
        "spread",
        "dark_forest",
    ),
    (
        "De uil",
        "“Oehoe,” roept een uil vanaf een tak. “Zoek je iets dat glinstert? Volg dan het pad tot aan de beek.”",
        "Een uil op een dikke tak, met de maan achter zich.",
        {"template": "image_right"},
        "page",
        "owl_on_branch",
    ),
    (
        "De beek",
        "Bij de beek dansen kleine lichtjes op het water.",
        "Mila aan de rand van een beek. Boven het water zweven lichtjes.",
        {"template": "page", "text_place": "bottom", "text_style": "panel"},
        "page",
        "brook",
    ),
    (
        "Vuurvliegjes",
        "Het zijn geen sterren. Het zijn vuurvliegjes!",
        "Een wolk vuurvliegjes rond Mila en Pip.",
        {"template": "page", "text_place": "top", "text_style": "light"},
        "page",
        "fireflies",
    ),
    (
        "Dieper het bos in",
        "De vuurvliegjes vliegen voor Mila uit, dieper het bos in. Pip houdt zich goed vast.",
        "Een sliert vuurvliegjes wijst de weg over het pad, van links naar rechts.",
        {"template": "spread", "text_page": "right", "text_place": "top", "text_style": "panel"},
        "spread",
        "firefly_trail",
    ),
    (
        "De ster gevonden",
        "Daar, tussen de bomen, ligt iets te gloeien. Het is de ster! Ze past precies in Mila’s hand.",
        "Open plek in het bos. De ster ligt op de grond en verlicht alles om zich heen.",
        {"template": "spread", "text_page": "left", "text_place": "bottom", "text_style": "dark"},
        "spread",
        "star_found",
    ),
    (
        "Een beetje verdrietig",
        "“Ik ben gevallen,” zegt de ster zacht. “En ik weet de weg naar boven niet meer.”",
        "De ster van dichtbij, in Mila’s handen.",
        {"template": "image_left"},
        "page",
        "star_close_up",
    ),
    (
        "Samen terug",
        "Mila klimt op de hoogste heuvel en tilt de ster zo hoog als ze kan. Whoesj! Daar gaat ze, terug naar haar plekje.",
        "Mila op een heuveltop, armen omhoog. De ster schiet met een spoor van licht de hemel in.",
        {"template": "spread", "text_page": "right", "text_place": "bottom", "text_style": "panel"},
        "spread",
        "star_returns",
    ),
    (
        "Welterusten",
        "Thuis kruipt Mila onder de gele deken. Buiten twinkelt haar lievelingsster.\n“Welterusten, ster. Welterusten, Pip.”",
        "Mila ligt in bed, Pip naast haar. Door het raam is de ster weer te zien.",
        {"template": "image_right"},
        "page",
        "bedroom_asleep",
    ),
)


def create_demo_book(backend: Backend, *, actor: str = "", dpi: int = 300, spec: PrintSpec = DEFAULT_SPEC) -> Project:
    """Maak het complete voorbeeldboek aan en geef het project terug.

    ``dpi`` bepaalt hoe groot de placeholders worden getekend (300 = aanbevolen drukresolutie).
    """
    actor = actor or DEMO_ACTOR
    b = backend
    project = b.projects.create(
        DEMO_BOOK_TITLE,
        "Fictief voorbeeldboek van 24 pagina's om de opmaak en de PDF-export te bekijken. Alle gegevens zijn "
        "verzonnen; de beelden zijn getekende placeholders en geen AI-uitvoer.",
        actor=actor,
    )
    pid = project.id

    b.bible.save_singleton(
        pid,
        "personalization",
        {
            "child_first_name": "Mila",
            "child_age": 6,
            "favourite_toy": "Knuffelvos Pip",
            "occasion": "Zesde verjaardag",
            "giver": "Opa Joris (verzonnen)",
            "dedication": "Voor Mila,\ndie elke avond de sterren telt.",
        },
        change_note="Fictieve voorbeeldgegevens",
        actor=actor,
    )
    b.bible.save_singleton(
        pid,
        "story",
        {
            "book_title": "Mila en de verdwenen ster",
            "target_age": "4–6 jaar",
            "language": "Nederlands",
            "theme": "Durven zoeken en loslaten",
            "synopsis": "Mila mist haar lievelingsster, vindt haar met hulp van Pip, een uil en een wolk "
            "vuurvliegjes in het bos, en brengt haar terug naar de hemel.",
        },
        actor=actor,
    )

    def size_for(width_mm: float, height_mm: float) -> tuple[int, int]:
        return pixels_for(width_mm, dpi), pixels_for(height_mm, dpi)

    sizes = {
        "page": size_for(spec.page_width_mm, spec.page_height_mm),
        "spread": size_for(spec.spread_width_mm, spec.page_height_mm),
    }

    scene_layouts: dict[int, dict] = {}
    for index, (title, text, brief, layout, shape, painter) in enumerate(_SCENES, start=1):
        scene = b.scenes.create(pid, title, text, brief, actor=actor)
        scene_layouts[scene.id] = layout
        label_at = 0.10 if layout.get("text_place", "top") == "bottom" else 0.90
        art = _PAINTERS[painter](sizes[shape])
        art.label([0.25, 0.75] if shape == "spread" else [0.5], label_at)
        image = b.images.import_generated(
            pid,
            art.png(),
            f"scene-{index:02d}.png",
            scene_id=scene.id,
            generator=PLACEHOLDER_SOURCE,
            generation_settings={"formaat": f"{sizes[shape][0]} × {sizes[shape][1]} pixels"},
            title=f"Scène {index} – {title}",
            status="selected",
            actor=actor,
        )
        b.reviews.add_review(image.id, "approved", notes=DEMO_REVIEW_NOTE, reviewer=DEMO_REVIEWER)

    front = cover_geometry(spec, 24).front_image
    cover_art = _paint_cover(size_for(front.w, front.h))
    cover_art.label([0.455], 0.85)  # binnen het zichtbare deel: de rand eromheen wordt om het karton gevouwen
    cover_image = b.images.import_generated(
        pid,
        cover_art.png(),
        "omslag.png",
        generator=PLACEHOLDER_SOURCE,
        title="Omslag – voorkant",
        notes="Apart getekend omslagbeeld (staand formaat).",
        actor=actor,
    )
    b.reviews.add_review(cover_image.id, "approved", notes=DEMO_REVIEW_NOTE, reviewer=DEMO_REVIEWER)

    b.books.save_layout(
        pid,
        {
            "page_count": 24,
            "font_size": 16,
            "subtitle": "Een verhaal voor Mila",
            "closing_text": "Dit boek is speciaal gemaakt voor Mila.\nVoorbeeldboek – alle gegevens zijn verzonnen.",
            "back_text": "Elke avond telt Mila de sterren.\nMaar vanavond is haar lievelingsster weg …\n\n"
            "Een voorleesverhaal over durven zoeken en loslaten.",
            "cover": {"image_id": cover_image.id, "layout": "front", "color": "#1B2A4E", "title_place": "top", "title_style": "light"},
            "scenes": scene_layouts,
        },
        change_note="Opmaak van het voorbeeldboek",
        actor=actor,
    )
    return b.projects.get(pid)


# ----------------------------------------------------------------------------
# Tekenen van de placeholders (resolutie-onafhankelijk)
# ----------------------------------------------------------------------------


class _Art:
    """Een tekenvel. Plaatsen zijn fracties van breedte en hoogte (0..1); maten zijn duizendsten van de hoogte."""

    def __init__(self, size: tuple[int, int], top: str, bottom: str) -> None:
        self.w, self.h = size
        self.u = self.h / 1000
        self.image = ImageOps.colorize(Image.linear_gradient("L").resize(size), top, bottom)
        self.draw = ImageDraw.Draw(self.image)

    def at(self, x: float, y: float) -> tuple[float, float]:
        return x * self.w, y * self.h

    def png(self) -> bytes:
        buffer = io.BytesIO()
        self.image.save(buffer, format="PNG", compress_level=4)
        return buffer.getvalue()

    def label(self, xs: list[float], y: float) -> None:
        """Het verplichte etiket: dit is een voorbeeld, geen AI-beeld."""
        font = ImageFont.truetype(str(FONT_DIR / "Andika-Bold.ttf"), size=max(8, round(24 * self.u)))
        pad = 14 * self.u
        for x in xs:
            cx, cy = self.at(x, y)
            left, top, right, bottom = self.draw.textbbox((cx, cy), BANNER, font=font, anchor="mm")
            self.draw.rounded_rectangle((left - pad, top - pad, right + pad, bottom + pad), radius=12 * self.u, fill="#27231E")
            self.draw.text((cx, cy), BANNER, fill="#FCFBF8", font=font, anchor="mm")

    # ------------------------------------------------------------ landschap

    def stars(self, seed: int, count: int, y_max: float = 0.6) -> None:
        rng = random.Random(seed)
        for _ in range(count):
            cx, cy = self.at(rng.random(), rng.random() * y_max)
            r = rng.choice((2, 2, 3, 4)) * self.u
            self.draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=CREAM)

    def disc(self, x: float, y: float, radius: float, color: str) -> None:
        cx, cy = self.at(x, y)
        r = radius * self.u
        self.draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)

    def glow(self, x: float, y: float, radius: float, inner: str, outer: str, steps: int = 14) -> None:
        """Een zachte lichtvlek: ringen die van buiten naar binnen lichter worden (zonder transparantie)."""
        a, b = _rgb(outer), _rgb(inner)
        for step in range(steps):
            t = step / (steps - 1)
            color = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))
            self.disc(x, y, radius * (1 - 0.85 * t), "#%02X%02X%02X" % color)

    def ground(self, y: float, color: str) -> None:
        self.draw.rectangle((0, y * self.h, self.w, self.h), fill=color)

    def hill(self, x: float, y: float, rx: float, ry: float, color: str) -> None:
        cx, cy = self.at(x, y)
        self.draw.ellipse((cx - rx * self.w, cy - ry * self.h, cx + rx * self.w, cy + ry * self.h), fill=color)

    def pine(self, x: float, y: float, height: float, color: str = PINE) -> None:
        cx, base = self.at(x, y)
        h = height * self.u
        self.draw.rectangle((cx - 0.035 * h, base - 0.25 * h, cx + 0.035 * h, base), fill=TRUNK)
        for level in range(3):
            top = base - h + level * 0.24 * h
            half = (0.16 + level * 0.05) * h
            self.draw.polygon(((cx, top), (cx - half, top + 0.42 * h), (cx + half, top + 0.42 * h)), fill=color)

    def path(self, points: list[tuple[float, float]], width: float) -> None:
        self.draw.line([self.at(x, y) for x, y in points], fill=PATH, width=round(width * self.u), joint="curve")

    def fireflies(self, seed: int, count: int, box: tuple[float, float, float, float]) -> None:
        rng = random.Random(seed)
        for _ in range(count):
            x = box[0] + rng.random() * (box[2] - box[0])
            y = box[1] + rng.random() * (box[3] - box[1])
            self.disc(x, y, 11, "#8F8A4A")
            self.disc(x, y, 5, GLOW)

    # --------------------------------------------------------------- figuren

    def child(self, x: float, y: float, size: float = 1.0, *, scarf: str = RED, arms_up: bool = False) -> None:
        """Mila; x, y is het midden van de voeten."""
        cx, cy = self.at(x, y)
        s, d = size * self.u, self.draw
        d.rectangle((cx - 30 * s, cy - 34 * s, cx - 6 * s, cy), fill=BLUE)  # laarzen
        d.rectangle((cx + 6 * s, cy - 34 * s, cx + 30 * s, cy), fill=BLUE)
        if arms_up:
            d.rounded_rectangle((cx - 62 * s, cy - 250 * s, cx - 40 * s, cy - 140 * s), radius=10 * s, fill=YELLOW)
            d.rounded_rectangle((cx + 40 * s, cy - 250 * s, cx + 62 * s, cy - 140 * s), radius=10 * s, fill=YELLOW)
        d.rounded_rectangle((cx - 46 * s, cy - 170 * s, cx + 46 * s, cy - 30 * s), radius=18 * s, fill=YELLOW)  # jas
        d.ellipse((cx - 44 * s, cy - 262 * s, cx + 44 * s, cy - 174 * s), fill=SKIN)  # hoofd
        for offset in (-40, -20, 0, 20, 40):  # bruine krullen
            d.ellipse((cx + (offset - 20) * s, cy - 280 * s, cx + (offset + 20) * s, cy - 240 * s), fill=HAIR)
        d.ellipse((cx - 20 * s, cy - 226 * s, cx - 10 * s, cy - 216 * s), fill=EYES)
        d.ellipse((cx + 10 * s, cy - 226 * s, cx + 20 * s, cy - 216 * s), fill=EYES)
        d.rounded_rectangle((cx - 50 * s, cy - 182 * s, cx + 50 * s, cy - 158 * s), radius=10 * s, fill=scarf)  # sjaal
        d.rectangle((cx + 20 * s, cy - 160 * s, cx + 38 * s, cy - 104 * s), fill=scarf)

    def fox(self, x: float, y: float, size: float = 1.0) -> None:
        cx, cy = self.at(x, y)
        s, d = size * self.u, self.draw
        d.ellipse((cx - 34 * s, cy - 40 * s, cx + 34 * s, cy), fill=FOX)
        d.polygon(((cx - 30 * s, cy - 34 * s), (cx - 18 * s, cy - 72 * s), (cx - 4 * s, cy - 38 * s)), fill=FOX)
        d.polygon(((cx + 4 * s, cy - 38 * s), (cx + 18 * s, cy - 72 * s), (cx + 30 * s, cy - 34 * s)), fill=FOX)
        d.ellipse((cx - 12 * s, cy - 22 * s, cx + 12 * s, cy), fill=WHITE)
        d.ellipse((cx + 26 * s, cy - 26 * s, cx + 62 * s, cy - 6 * s), fill=FOX)
        d.ellipse((cx + 50 * s, cy - 24 * s, cx + 66 * s, cy - 8 * s), fill=WHITE)

    def lantern(self, x: float, y: float, size: float = 1.0, *, halo: float = 150) -> None:
        self.glow(x, y, halo * size, GLOW, "#5B5A3A", steps=10)
        cx, cy = self.at(x, y)
        s = size * self.u
        self.draw.rounded_rectangle((cx - 22 * s, cy - 34 * s, cx + 22 * s, cy + 34 * s), radius=8 * s, fill="#2F5D3A", outline=STAR, width=max(1, round(4 * s)))
        self.draw.rectangle((cx - 9 * s, cy - 18 * s, cx + 9 * s, cy + 18 * s), fill=GLOW)

    def star(self, x: float, y: float, radius: float, *, halo: float = 0.0, points: int = 5) -> None:
        if halo:
            self.glow(x, y, halo, "#FFF6CF", "#6E6A3C")
        cx, cy = self.at(x, y)
        r = radius * self.u
        corners = []
        for index in range(points * 2):
            angle = math.pi * index / points - math.pi / 2
            reach = r if index % 2 == 0 else r * 0.45
            corners.append((cx + reach * math.cos(angle), cy + reach * math.sin(angle)))
        self.draw.polygon(corners, fill=STAR, outline=STAR_EDGE)

    def owl(self, x: float, y: float, size: float = 1.0) -> None:
        cx, cy = self.at(x, y)
        s, d = size * self.u, self.draw
        d.ellipse((cx - 70 * s, cy - 190 * s, cx + 70 * s, cy), fill=OWL)
        d.ellipse((cx - 44 * s, cy - 120 * s, cx + 44 * s, cy - 10 * s), fill=OWL_LIGHT)
        d.polygon(((cx - 62 * s, cy - 170 * s), (cx - 48 * s, cy - 222 * s), (cx - 24 * s, cy - 182 * s)), fill=OWL)
        d.polygon(((cx + 24 * s, cy - 182 * s), (cx + 48 * s, cy - 222 * s), (cx + 62 * s, cy - 170 * s)), fill=OWL)
        for side in (-1, 1):
            d.ellipse((cx + side * 28 * s - 24 * s, cy - 160 * s, cx + side * 28 * s + 24 * s, cy - 112 * s), fill=CREAM)
            d.ellipse((cx + side * 28 * s - 10 * s, cy - 146 * s, cx + side * 28 * s + 10 * s, cy - 126 * s), fill="#27231E")
        d.polygon(((cx - 10 * s, cy - 118 * s), (cx + 10 * s, cy - 118 * s), (cx, cy - 98 * s)), fill=YELLOW)

    # ----------------------------------------------------------- slaapkamer

    def bedroom(self, *, lying: bool, star_in_window: bool) -> None:
        d = self.draw
        self.ground(0.70, FLOOR)
        left, top, right, bottom = 0.14 * self.w, 0.12 * self.h, 0.50 * self.w, 0.40 * self.h
        d.rectangle((left, top, right, bottom), fill="#0B1226", outline=CREAM, width=round(10 * self.u))
        rng = random.Random(7)
        for _ in range(9):
            sx, sy = left + (0.1 + 0.8 * rng.random()) * (right - left), top + (0.1 + 0.8 * rng.random()) * (bottom - top)
            d.ellipse((sx - 4 * self.u, sy - 4 * self.u, sx + 4 * self.u, sy + 4 * self.u), fill=CREAM)
        if star_in_window:
            self.star(0.38, 0.22, 34, halo=70)
        d.rectangle((0.08 * self.w, 0.63 * self.h, 0.62 * self.w, 0.76 * self.h), fill=WOOD)  # bed
        d.rounded_rectangle((0.08 * self.w, 0.57 * self.h, 0.62 * self.w, 0.67 * self.h), radius=24 * self.u, fill=YELLOW)
        d.rectangle((0.70 * self.w, 0.63 * self.h, 0.84 * self.w, 0.76 * self.h), fill=BLUE)  # nachtkastje
        self.glow(0.77, 0.52, 150, GLOW, "#3A4468", steps=8)
        d.rectangle((0.765 * self.w, 0.57 * self.h, 0.775 * self.w, 0.63 * self.h), fill=WOOD)
        d.polygon(
            ((0.73 * self.w, 0.57 * self.h), (0.81 * self.w, 0.57 * self.h), (0.79 * self.w, 0.50 * self.h), (0.75 * self.w, 0.50 * self.h)),
            fill=GLOW,
        )
        if lying:
            self.disc(0.17, 0.555, 46, SKIN)
            d.ellipse((0.12 * self.w, 0.50 * self.h, 0.22 * self.w, 0.545 * self.h), fill=HAIR)
            d.rounded_rectangle((0.20 * self.w, 0.585 * self.h, 0.30 * self.w, 0.61 * self.h), radius=8 * self.u, fill=RED)
            self.fox(0.40, 0.575, 1.2)
        else:
            self.child(0.32, 0.58, 1.25)
            self.fox(0.52, 0.575, 1.2)


def _rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _night(size: tuple[int, int], seed: int, stars: int = 70) -> _Art:
    art = _Art(size, NIGHT_TOP, NIGHT_BOTTOM)
    art.stars(seed, stars)
    return art


def _bedroom_awake(size: tuple[int, int]) -> _Art:
    art = _Art(size, "#18264A", WALL)
    art.bedroom(lying=False, star_in_window=False)
    return art


def _bedroom_asleep(size: tuple[int, int]) -> _Art:
    art = _Art(size, "#18264A", WALL)
    art.bedroom(lying=True, star_in_window=True)
    return art


def _lantern_by_door(size: tuple[int, int]) -> _Art:
    art = _Art(size, "#18264A", WALL)
    art.ground(0.74, FLOOR)
    art.draw.rectangle((0.60 * art.w, 0.16 * art.h, 0.86 * art.w, 0.74 * art.h), fill=WOOD)  # deur
    art.disc(0.82, 0.47, 14, YELLOW)
    art.lantern(0.48, 0.34, 1.6, halo=190)
    art.child(0.36, 0.74, 1.45)
    art.fox(0.20, 0.74, 1.3)
    return art


def _moonlit_hills(size: tuple[int, int]) -> _Art:
    art = _night(size, 11, 110)
    art.glow(0.80, 0.22, 260, "#FFF6CF", "#31508C", steps=10)
    art.disc(0.80, 0.22, 120, CREAM)
    art.hill(0.25, 1.02, 0.42, 0.40, GRASS_DARK)
    art.hill(0.74, 1.08, 0.50, 0.42, GRASS)
    art.hill(0.48, 1.20, 0.60, 0.42, "#35603F")  # loopt over het midden door
    art.draw.rectangle((0.06 * art.w, 0.46 * art.h, 0.16 * art.w, 0.66 * art.h), fill="#3A2A22")  # huis
    art.draw.polygon(((0.05 * art.w, 0.46 * art.h), (0.11 * art.w, 0.34 * art.h), (0.17 * art.w, 0.46 * art.h)), fill=RED)
    art.draw.rectangle((0.09 * art.w, 0.52 * art.h, 0.125 * art.w, 0.59 * art.h), fill=GLOW)
    art.lantern(0.345, 0.56, 1.0, halo=120)
    art.child(0.30, 0.74, 0.95)
    art.fox(0.24, 0.75, 0.9)
    return art


def _dark_forest(size: tuple[int, int]) -> _Art:
    art = _Art(size, "#070D1C", "#16263F")
    art.ground(0.78, "#1B2B20")
    art.path([(-0.02, 0.92), (0.30, 0.86), (0.55, 0.90), (1.02, 0.84)], 90)
    for index, x in enumerate((0.04, 0.13, 0.22, 0.33, 0.44, 0.50, 0.57, 0.80, 0.90, 0.97)):
        art.pine(x, 0.80 + 0.03 * (index % 2), 620 + 90 * (index % 3), PINE_DARK if index % 2 else PINE)
    art.lantern(0.705, 0.66, 1.1, halo=210)
    art.child(0.66, 0.90, 1.05)
    art.fox(0.615, 0.90, 0.95)
    return art


def _owl_on_branch(size: tuple[int, int]) -> _Art:
    art = _night(size, 23, 60)
    art.glow(0.66, 0.30, 330, "#FFF6CF", "#31508C", steps=10)
    art.disc(0.66, 0.30, 170, CREAM)
    art.draw.rectangle((0.0, 0.0, 0.14 * art.w, art.h), fill=TRUNK)  # stam
    art.draw.rounded_rectangle((0.10 * art.w, 0.60 * art.h, 0.92 * art.w, 0.66 * art.h), radius=20 * art.u, fill=TRUNK)
    art.owl(0.52, 0.605, 1.7)
    art.pine(0.86, 1.02, 380, PINE_DARK)
    return art


def _brook(size: tuple[int, int]) -> _Art:
    art = _night(size, 31, 40)
    art.ground(0.40, GRASS_DARK)
    art.draw.polygon(((0, 0.50 * art.h), (art.w, 0.42 * art.h), (art.w, 0.62 * art.h), (0, 0.72 * art.h)), fill=WATER)
    art.draw.line((0, 0.60 * art.h, art.w, 0.51 * art.h), fill=WATER_LIGHT, width=round(10 * art.u))
    art.fireflies(5, 16, (0.08, 0.30, 0.92, 0.60))
    for x in (0.08, 0.90):
        art.pine(x, 0.44, 420)
    art.child(0.34, 0.50, 0.95)
    art.fox(0.47, 0.50, 0.9)
    return art


def _fireflies(size: tuple[int, int]) -> _Art:
    art = _Art(size, "#0B1730", "#1D3A4A")
    art.ground(0.84, GRASS_DARK)
    art.glow(0.50, 0.62, 330, "#5E6A4A", "#1B3445", steps=8)
    art.fireflies(9, 46, (0.10, 0.30, 0.90, 0.80))
    art.child(0.44, 0.86, 1.35)
    art.fox(0.63, 0.86, 1.25)
    return art


def _firefly_trail(size: tuple[int, int]) -> _Art:
    art = _Art(size, "#070D1C", "#17304A")
    art.ground(0.74, "#1B2B20")
    art.path([(-0.02, 0.86), (0.25, 0.90), (0.52, 0.84), (0.80, 0.90), (1.02, 0.82)], 100)
    for index, x in enumerate((0.03, 0.12, 0.40, 0.47, 0.54, 0.93)):
        art.pine(x, 0.78, 560 + 110 * (index % 2), PINE_DARK if index % 2 else PINE)
    rng = random.Random(3)
    for step in range(34):  # een sliert lichtjes van links naar rechts, dwars over het midden
        t = step / 33
        x, y = 0.24 + 0.70 * t, 0.66 - 0.10 * math.sin(t * math.pi * 2) + rng.uniform(-0.02, 0.02)
        art.disc(x, y, 11, "#8F8A4A")
        art.disc(x, y, 5, GLOW)
    art.child(0.17, 0.88, 1.05)
    art.fox(0.115, 0.88, 0.95)
    return art


def _star_found(size: tuple[int, int]) -> _Art:
    art = _Art(size, "#122040", "#2B4A5E")
    art.ground(0.62, "#3E6B46")
    art.glow(0.60, 0.80, 1100, "#FFF3C4", "#3E6B46", steps=18)  # de open plek baadt in het licht
    for x in (0.03, 0.10, 0.90, 0.97):
        art.pine(x, 0.66, 600, PINE_DARK)
    art.star(0.66, 0.74, 70, halo=190)
    art.child(0.52, 0.80, 1.05)
    art.fox(0.435, 0.80, 0.95)
    return art


def _star_close_up(size: tuple[int, int]) -> _Art:
    art = _Art(size, "#1A2D52", "#33506B")
    art.glow(0.50, 0.46, 560, "#FFF3C4", "#33506B", steps=16)
    art.star(0.50, 0.44, 210)
    art.disc(0.44, 0.42, 14, "#27231E")  # een verdrietig gezichtje
    art.disc(0.56, 0.42, 14, "#27231E")
    art.draw.arc((0.455 * art.w, 0.485 * art.h, 0.545 * art.w, 0.545 * art.h), 200, 340, fill="#27231E", width=round(8 * art.u))
    art.draw.rounded_rectangle((0.22 * art.w, 0.70 * art.h, 0.46 * art.w, 0.80 * art.h), radius=44 * art.u, fill=SKIN)  # handen
    art.draw.rounded_rectangle((0.54 * art.w, 0.70 * art.h, 0.78 * art.w, 0.80 * art.h), radius=44 * art.u, fill=SKIN)
    art.draw.rectangle((0.0, 0.84 * art.h, art.w, art.h), fill=YELLOW)  # de mouwen van de regenjas
    return art


def _star_returns(size: tuple[int, int]) -> _Art:
    art = _night(size, 41, 130)
    art.hill(0.30, 1.10, 0.46, 0.46, GRASS)
    art.hill(0.80, 1.22, 0.50, 0.40, GRASS_DARK)
    for step in range(22):  # het lichtspoor van de ster, van de heuvel naar rechtsboven
        t = step / 21
        art.disc(0.33 + 0.36 * t, 0.36 - 0.24 * t, 16 - 10 * (1 - t), GLOW)
    art.star(0.70, 0.11, 56, halo=150)
    art.child(0.30, 0.655, 1.0, arms_up=True)
    art.fox(0.36, 0.67, 0.9)
    return art


def _paint_cover(size: tuple[int, int]) -> _Art:
    """Het omslagbeeld: het bovenste derde blijft rustige, donkere lucht, daar komt de titel."""
    art = _night(size, 57, 90)
    art.star(0.70, 0.53, 84, halo=200)
    art.hill(0.50, 1.10, 0.80, 0.40, GRASS)
    art.hill(0.10, 1.14, 0.50, 0.38, GRASS_DARK)
    for x in (0.07, 0.93):
        art.pine(x, 0.78, 380, PINE_DARK)
    art.child(0.36, 0.775, 1.25, arms_up=True)
    art.fox(0.22, 0.785, 1.15)
    return art


_PAINTERS = {
    "bedroom_awake": _bedroom_awake,
    "lantern_by_door": _lantern_by_door,
    "moonlit_hills": _moonlit_hills,
    "dark_forest": _dark_forest,
    "owl_on_branch": _owl_on_branch,
    "brook": _brook,
    "fireflies": _fireflies,
    "firefly_trail": _firefly_trail,
    "star_found": _star_found,
    "star_close_up": _star_close_up,
    "star_returns": _star_returns,
    "bedroom_asleep": _bedroom_asleep,
}


def main() -> None:
    backend = Backend()
    project = create_demo_book(backend)
    print(f"Voorbeeldboek aangemaakt: #{project.id} “{project.title}”")
    print(f"Gegevensmap: {backend.data_dir}")
    print("Start het Production Lab met: streamlit run app.py  (scherm: Opmaak en export)")


if __name__ == "__main__":
    main()
