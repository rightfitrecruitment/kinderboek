"""Een compleet, fictief voorbeeldboek in Standaard V2: "Lucas zegt: ik ook!".

Zo is te zien hoe een boek van 24 pagina's in de vaste vorm eruitziet, vóórdat er echte platen zijn. Wat is wat:

- **de tekst** staat letterlijk in ``docs/STANDAARD-V2.md`` (deel 9). Het is een proef: de eigenaar heeft hem nog niet
  beoordeeld;
- **de platen, het gezinsportret en de kaft** tekent deze code zelf met Pillow. Het zijn PROEFBEELDEN, geen AI-uitvoer,
  en dat staat ook in elk beeld. Links zijn ze leeg papier, zoals een echte plaat dat moet zijn;
- **"Zoek mee", "Samen praten", de opdracht en het colofon** zijn een voorstel voor dit voorbeeld;
- **het gezin** is het testgezin Lucas (``kinderboek.profiles``); alle gegevens zijn verzonnen;
- **de goedkeuring** bij elk beeld is ook een voorbeeld: niemand heeft ze echt beoordeeld.

Net als ``kinderboek.demo_book`` gebruikt dit bestand alleen de publieke API van de backend en de engine. Er wordt niets
buiten de eigen datamap aangeroepen.

Gebruik::

    python -m kinderboek.demo_v2                       # in de gewone datamap (KINDERBOEK_DATA_DIR)
    python -m kinderboek.demo_v2 --data-dir proefmap   # in een andere map

Aan het eind staat waar de review-PDF ligt.
"""

from __future__ import annotations

import argparse
import io
import math
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import engine
from .core import Backend
from .core.models import ImageRecord, Project
from .core.taxonomy import V2_PAPER_COLOR, V2_TEXT_COLOR
from .demo import DEMO_ACTOR, PLACEHOLDER_SOURCE
from .demo_book import DEMO_REVIEW_NOTE, DEMO_REVIEWER
from .engine.fonts import FONT_DIR
from .engine.layout import cover_geometry
from .engine.printspec import DEFAULT_SPEC, PrintSpec, pixels_for

DEMO_V2_TITLE = "Voorbeeld: Lucas zegt: ik ook! (Standaard V2)"
DEMO_V2_DESCRIPTION = (
    "Fictief voorbeeldboek in Standaard V2, om de vaste vorm van 24 pagina's te bekijken. De tekst komt uit deel 9 van de "
    "standaard en is nog niet beoordeeld door de eigenaar. De platen, het gezinsportret en de kaft zijn proefbeelden: "
    "getekend door code, geen AI. Alle gegevens zijn verzonnen."
)
BOOK_TITLE = "Lucas zegt: ik ook!"

#: Het verhaal, letterlijk uit docs/STANDAARD-V2.md, deel 9: één tekst per plaat. Elk regeleinde begint een nieuwe alinea.
STORY: tuple[str, ...] = (
    "BOEM!\n"
    "Lucas schopt de bal over het gras.\n"
    "Beer is de keeper. Beer houdt niets tegen.\n"
    "‘Doelpunt!’ juicht mami. ‘Poeh. Ik moet even zitten.’\n"
    "‘Ik ook!’ roept Lucas.",
    "Op de bank zit mama. Met haar grote buik.\n"
    "Lucas klimt erbij.\n"
    "Hij schuift naar links. Hij schuift naar rechts. Hij schuift er bijna af.\n"
    "‘Mama?’ vraagt hij. ‘Waar is je schoot?’",
    "‘Mijn schoot is een beetje op,’ zegt mama. ‘Daar zit nu de baby.’\n"
    "Op?\n"
    "Lucas kijkt naar zijn eigen buik. Die is plat.\n"
    "Dan kijkt hij naar de bal.\n"
    "En naar zijn trui.",
    "‘Kijk!’ roept Lucas. ‘Ik heb ook een dikke buik!’\n"
    "Mama kijkt. Mami kijkt.\n"
    "Mami pakt een kussen. Ze propt het onder haar trui.\n"
    "‘Ik ook!’ zegt mami.",
    "Drie dikke buiken willen op één bank.\n"
    "Schuif. Schuif. Duw.\n"
    "BOINK!\n"
    "Daar floept de bal onder Lucas’ trui uit.\n"
    "‘Hé!’ roept Lucas. ‘Mijn buik rolt weg!’",
    "Lucas pakt zijn bal van het kleed. Dan is hij even stil.\n"
    "‘Mama? Mag ik straks nog wel bij jou zitten?’\n"
    "‘Ja,’ zegt mama meteen.\n"
    "Ze schuift van de bank. Naast Lucas.\n"
    "Ze tilt haar arm op. ‘Wie past hier?’",
    "Lucas past. Precies.\n"
    "Beer past ook.\n"
    "En mami, als ze haar kussen weglegt.\n"
    "Lucas legt zijn hand op mama’s buik.\n"
    "Boink.\n"
    "‘Wat was dat?’",
    "‘De baby,’ fluistert mama. ‘Wat zou die willen?’\n"
    "Dat weet Lucas wel.\n"
    "‘Voetballen!’\n"
    "Boink, doet de baby.\n"
    "‘Ik ook,’ fluistert Lucas.",
)

#: Harde en fluisterwoorden per plaat (geteld vanaf 1). De eerste zin van het boek (BOEM!) wordt vanzelf hard.
EMPHASIS: dict[int, list[dict[str, str]]] = {
    5: [{"text": "BOINK!", "kind": "loud"}],
    8: [
        {"text": "‘De baby,’ fluistert mama. ‘Wat zou die willen?’", "kind": "whisper"},
        {"text": "‘Ik ook,’ fluistert Lucas.", "kind": "whisper"},
    ],
}

#: Wat er op elke plaat komt, letterlijk uit de platentabel van deel 9: (titel van de scène, kamer, wat je ziet).
PLATES: tuple[tuple[str, str, str], ...] = (
    ("Doelpunt", "tuin, hele tuin", "Lucas schiet. Beer zit scheef in het doel. Mami juicht"),
    ("Op de bank", "woonkamer, hele kamer", "Mama zit op de bank. Lucas hangt half over de leuning"),
    ("Een platte buik", "zonder kamer", "Lucas tilt zijn trui op en kijkt naar zijn platte buik"),
    ("Ook een dikke buik", "woonkamer, bank van voren", "Lucas met de bal onder zijn trui. Mami met het kussen"),
    ("Drie dikke buiken", "woonkamer, bank van voren", "Drie dikke buiken tegen elkaar. De bal schiet weg"),
    ("Wie past hier?", "woonkamer, bank van voren", "Mama zit op het kleed, naast Lucas. Haar arm is omhoog"),
    ("Lucas past", "zonder kamer", "Lucas onder mama’s arm, hand op haar buik. Beer zit ertussen"),
    ("Boink", "zonder kamer", "Lucas vlak bij mama’s buik. Hij grijnst"),
)

#: "Zoek mee": (wat er gezocht wordt, op welke plaat, de plek op die plaat van links en van boven).
SEARCH: tuple[tuple[str, int, float, float], ...] = (
    ("de bal in het gras", 1, 0.660, 0.720),
    ("mama’s dikke buik", 2, 0.715, 0.590),
    ("de platte buik van Lucas", 3, 0.650, 0.615),
    ("het kussen van mami", 4, 0.835, 0.640),
    ("Beer, die ook past", 7, 0.595, 0.770),
)

QUESTIONS = (
    "Wat stopt Lucas onder zijn trui?",
    "Bij wie kruip jij graag onder een arm?",
    "Wat zou de baby willen, denk jij?",
)
DRAWING_PROMPT = "Teken wie er bij jou op de bank past."
DEDICATION = "Voor Lucas.\nBij ons pas jij altijd."
#: Wie er op het gezinsportret staan, van links naar rechts.
NAMES = ("mami", "Lucas", "Beer", "mama")
BACK_TEXT = "Mama heeft een dikke buik.\nMami ook, met een kussen.\n\n‘Ik ook!’ zegt Lucas."
COLOPHON = (
    "Dit is een voorbeeldboek van Dear Chapter. Alle gegevens zijn verzonnen.\n"
    "De tekst is een proef en is nog niet goedgekeurd.\n"
    "De platen zijn proefbeelden: getekend door code, niet door kunstmatige intelligentie.\n"
    "De letter is Liberation Serif (SIL Open Font License 1.1)."
)


def create_demo_v2(backend: Backend, *, actor: str = "", dpi: int = 300, spec: PrintSpec = DEFAULT_SPEC) -> Project:
    """Maak het voorbeeldboek in Standaard V2 aan en geef het project terug. Elke aanroep maakt een nieuw project.

    ``dpi`` bepaalt hoe groot de proefbeelden worden getekend (300 = de aanbevolen drukresolutie, 150 = het minimum).
    """
    actor = actor or DEMO_ACTOR
    b = backend
    project = b.projects.create(DEMO_V2_TITLE, DEMO_V2_DESCRIPTION, actor=actor)
    pid = project.id
    b.bible.save_singleton(
        pid,
        "personalization",
        {
            "child_first_name": "Lucas",
            "child_age": 3,
            "hair": "Donker haar",
            "eyes": "Bruin",
            "favourite_color": "Blauw",
            "favourite_toy": "Beer",
            "interests": "Voetbal, samen buiten spelen",
            "occasion": "Er is een baby op komst (testgezin)",
        },
        change_note="Fictieve gegevens van het testgezin Lucas",
        actor=actor,
    )
    b.bible.save_singleton(
        pid,
        "story",
        {
            "book_title": BOOK_TITLE,
            "target_age": "3 jaar",
            "language": "Nederlands",
            "theme": "Ook nog bij mama mogen zitten",
            "synopsis": "Mama’s schoot is een beetje op, want daar zit de baby. Lucas maakt zelf een dikke buik, van een bal. "
            "Onder mama’s arm blijkt plek genoeg. (Een proef uit Standaard V2, nog niet goedgekeurd.)",
        },
        actor=actor,
    )

    def add(art: Image.Image, name: str, title: str, **kwargs) -> ImageRecord:
        buffer = io.BytesIO()
        art.save(buffer, "PNG", compress_level=1)
        image = b.images.import_generated(
            pid,
            buffer.getvalue(),
            f"{name}.png",
            generator=PLACEHOLDER_SOURCE,
            generation_settings={"formaat": f"{art.width} × {art.height} pixels"},
            title=title,
            notes="Proefbeeld: getekend door code, geen AI.",
            actor=actor,
            **kwargs,
        )
        b.reviews.add_review(image.id, "approved", notes=DEMO_REVIEW_NOTE, reviewer=DEMO_REVIEWER)
        return image

    # Een plaat is precies 2 op 1 en vult de dubbele pagina, met de afloop, in de hoogte.
    height = pixels_for(spec.page_height_mm, dpi)
    size = (2 * height, height)
    scenes = []
    for number, (text, (title, room, sight)) in enumerate(zip(STORY, PLATES, strict=True), start=1):
        scene = b.scenes.create(pid, title, text, f"{sight}. Kamer: {room}.", actor=actor)
        scenes.append(scene)
        plate = _plate(_PAINTERS[number - 1], size)
        add(plate, f"plaat-{number}", f"Proefplaat {number} – {title}", scene_id=scene.id, status="selected")
    portrait = add(_plate(_family, size), "gezinsportret", "Proefbeeld – gezinsportret")
    front = cover_geometry(spec, engine.v2_layout()["page_count"]).front_image
    cover = add(_cover((pixels_for(front.w, dpi), pixels_for(front.h, dpi))), "kaft", "Proefbeeld – kaft")

    layout = engine.v2_layout(scene.id for scene in scenes)
    for number, words in EMPHASIS.items():
        layout["scenes"][str(scenes[number - 1].id)]["emphasis"] = words
    layout.update(
        title=BOOK_TITLE,
        subtitle="Een voorleesboek voor Lucas",
        dedication=DEDICATION,
        back_text=BACK_TEXT,
        cover={**layout["cover"], "image_id": cover.id},
        portrait={"image_id": portrait.id, "names": list(NAMES)},
        search={
            "items": [
                {"text": text, "scene_id": scenes[plate - 1].id, "x": x, "y": y} for text, plate, x, y in SEARCH
            ]
        },
        talk={"questions": list(QUESTIONS), "drawing_prompt": DRAWING_PROMPT},
        colophon=COLOPHON,
    )
    b.books.save_layout(pid, layout, change_note="Voorbeeld van een boek in Standaard V2", actor=actor)
    return b.projects.get(pid)


# ----------------------------------------------------------------------------
# De proefbeelden
# ----------------------------------------------------------------------------
#
# Alles is getekend in eenheden van één honderdste van de hoogte: een plaat is 200 breed en 100 hoog. Zo is een beeld op
# elke resolutie hetzelfde. Een plaat begint met een vel in de papierkleur; de tekening komt er met een zachte rand op,
# en links (tot minstens 31%) blijft het papier precies de papierkleur.

SKIN, SKIN_DARK, CHEEK = "#F0CBAC", "#DDA988", "#E8A28C"
HAIR_LUCAS, HAIR_MAMA, HAIR_MAMI = "#3E2C24", "#6E4530", "#B98A4E"
BLUE, BLUE_DARK, OCHRE, ROSE, TROUSERS = "#7C9CBD", "#5F7F9F", "#D9AE62", "#C98C7C", "#7D8A93"
SAGE, SAGE_DARK, WOOD, WALL, FLOOR = "#A9B99A", "#93A585", "#6F4E37", "#F5E1C4", "#E9CDA4"
GRASS, GRASS_DARK, LEAF = "#C6D2AE", "#AFC094", "#9DB184"
BEAR, BEAR_LIGHT, CREAM, LINE = "#A9744A", "#D9B48A", "#FFF8EA", V2_TEXT_COLOR
RUG, RUG_EDGE, CUSHION = "#D8A48F", "#C48B76", "#E6C3AE"


class _Sheet:
    """Een tekenvel van ``width`` bij 100 eenheden."""

    def __init__(self, size: tuple[int, int], background: str = V2_PAPER_COLOR) -> None:
        self.image = Image.new("RGB", size, background)
        self.draw = ImageDraw.Draw(self.image)
        self.unit = size[1] / 100
        self.width = size[0] / self.unit

    def ellipse(self, x: float, y: float, rx: float, ry: float, fill: str) -> None:
        u = self.unit
        self.draw.ellipse(((x - rx) * u, (y - ry) * u, (x + rx) * u, (y + ry) * u), fill=fill)

    def disc(self, x: float, y: float, r: float, fill: str) -> None:
        self.ellipse(x, y, r, r, fill)

    def box(self, x0: float, y0: float, x1: float, y1: float, fill: str, r: float = 0.0) -> None:
        u = self.unit
        self.draw.rounded_rectangle((x0 * u, y0 * u, x1 * u, y1 * u), radius=r * u, fill=fill)

    def line(self, points: list[tuple[float, float]], width: float, fill: str) -> None:
        """Een lijn met ronde uiteinden en hoeken."""
        u = self.unit
        self.draw.line([(x * u, y * u) for x, y in points], fill=fill, width=max(1, round(width * u)), joint="curve")
        for x, y in points:
            self.disc(x, y, width / 2, fill)

    def arc(self, x: float, y: float, rx: float, ry: float, start: float, end: float, width: float, fill: str) -> None:
        steps = 16
        angles = [math.radians(start + (end - start) * step / steps) for step in range(steps + 1)]
        self.line([(x + rx * math.cos(a), y + ry * math.sin(a)) for a in angles], width, fill)

    def label(self, x: float, y: float, text: str, size: float = 2.3) -> None:
        font = ImageFont.truetype(str(FONT_DIR / "Andika-Regular.ttf"), max(8, round(size * self.unit)))
        self.draw.text((x * self.unit, y * self.unit), text, font=font, fill="#8C7460", anchor="mm")


def _soft_edge(size: tuple[int, int], left: float, right: float, top: float, bottom: float, fade: float) -> Image.Image:
    """Waar de tekening zichtbaar is: een vlak met een zachte, licht golvende rand, in eenheden; daarbuiten precies 0."""
    scale = 2
    width, height = round(size[0] / size[1] * 100) * scale, 100 * scale
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    corner = 16.0
    outline: list[tuple[float, float]] = []
    for step in range(120):
        angle = math.tau * step / 120
        wave = 0.8 * math.sin(5 * angle) + 0.6 * math.sin(9 * angle + 1.0)
        cos, sin = math.cos(angle), math.sin(angle)
        x = (right - corner if cos > 0 else left + corner) + (corner + wave) * cos
        y = (bottom - corner if sin > 0 else top + corner) + (corner + wave) * sin
        outline.append((x * scale, y * scale))
    draw.polygon(outline, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(fade * scale))
    # Wat bijna niets is, wordt helemaal niets: het papier links moet precies de papierkleur blijven.
    return mask.point(lambda value: 0 if value < 6 else value).resize(size, Image.Resampling.BILINEAR)


def _plate(paint: Callable[[_Sheet], None], size: tuple[int, int]) -> Image.Image:
    """Eén plaat van 2 op 1: links leeg papier, rechts de tekening die zacht in het papier overloopt."""
    art = _Sheet(size, WALL)
    paint(art)
    art.label(158.0, 11.5, "PROEFBEELD · getekend door code · geen AI")
    plate = Image.new("RGB", size, V2_PAPER_COLOR)
    plate.paste(art.image, (0, 0), _soft_edge(size, 70.0, 193.0, 7.0, 95.0, 2.2))
    return plate


def _cover(size: tuple[int, int]) -> Image.Image:
    """De kaft: papier, met onderaan Lucas en Beer. Boven blijft plaats voor de titel (die zet de code erop)."""
    art = _Sheet(size, WALL)
    middle = art.width / 2 - 4.0  # de rand rechts wordt omgevouwen
    art.ellipse(middle, 98.0, 62.0, 21.0, GRASS)
    _person(art, middle - 6.0, 85.5, 48.0, _LUCAS, ball=True)
    _bear(art, middle + 20.0, 84.5, 19.0)
    art.label(middle, 88.8, "PROEFBEELD · getekend door code · geen AI", 1.7)
    cover = Image.new("RGB", size, V2_PAPER_COLOR)
    cover.paste(art.image, (0, 0), _soft_edge(size, middle - 36.0, middle + 38.0, 29.0, 97.0, 3.0))
    return cover


# --- mensen, Beer en spullen

#: Kleren, haar en vorm per gezinslid. ``head`` is de straal van het hoofd als deel van de lengte.
_LUCAS = {"top": BLUE, "legs": TROUSERS, "hair": HAIR_LUCAS, "style": "short", "head": 0.165}
_MAMA = {"top": ROSE, "legs": TROUSERS, "hair": HAIR_MAMA, "style": "long", "head": 0.115}
_MAMI = {"top": OCHRE, "legs": BLUE_DARK, "hair": HAIR_MAMI, "style": "bun", "head": 0.115}


def _person(
    art: _Sheet,
    x: float,
    foot: float,
    height: float,
    look: dict,
    *,
    arms: str = "down",
    belly: float = 0.0,
    ball: bool = False,
    cushion: bool = False,
    seated: bool = False,
    reach: tuple[float, float] | None = None,
) -> None:
    """Een poppetje van voren. ``x`` is het midden, ``foot`` waar de voeten staan (zittend: de onderkant van de benen).

    ``reach`` is een plek waar één hand naartoe gaat, zoals de buik van mama.
    """
    h, r = height, look["head"] * height
    hip = foot - (0.26 if seated else 0.36) * h
    top = foot - h + (0.16 * h if seated else 0.0)  # wie zit, is lager
    head_y, shoulder = top + r, top + 2.05 * r
    half = 0.13 * h if look["head"] < 0.14 else 0.15 * h
    # benen en voeten
    for side in (-1, 1):
        leg_x = x + side * 0.065 * h
        if seated:
            art.line([(leg_x, hip), (leg_x + side * 0.02 * h, hip + 0.06 * h)], 0.115 * h, look["legs"])
        art.line([(leg_x, hip), (leg_x, foot - 0.03 * h)], 0.095 * h, look["legs"])
        art.ellipse(leg_x + side * 0.012 * h, foot - 0.015 * h, 0.062 * h, 0.03 * h, WOOD)
    # haar achter het hoofd
    if look["style"] == "long":
        art.box(x - 1.12 * r, head_y - 0.9 * r, x + 1.12 * r, head_y + 1.75 * r, look["hair"], 0.9 * r)
    if look["style"] == "bun":
        art.disc(x, head_y - 1.15 * r, 0.48 * r, look["hair"])
    # romp
    art.box(x - half, shoulder, x + half, hip + 0.05 * h, look["top"], 0.075 * h)
    if belly:
        art.ellipse(x, hip - 0.075 * h, belly * h, belly * h * 0.95, look["top"])
        art.arc(x, hip - 0.075 * h, belly * h * 0.97, belly * h * 0.92, 20, 160, 0.008 * h, _darker(look["top"]))
    if ball:
        art.disc(x, hip - 0.095 * h, 0.215 * h, look["top"])
        art.arc(x, hip - 0.095 * h, 0.207 * h, 0.207 * h, 15, 165, 0.010 * h, _darker(look["top"]))
    if cushion:
        _cushion(art, x, hip - 0.055 * h, 0.27 * h, 0.20 * h)
        art.box(x - half, hip - 0.25 * h, x + half, hip - 0.075 * h, look["top"], 0.05 * h)  # half onder de trui
    # armen: van de schouder naar de hand
    for side in (-1, 1):
        start = (x + side * (half - 0.025 * h), shoulder + 0.06 * h)
        if reach is not None and (reach[0] - x) * side > 0:
            elbow, hand = ((start[0] + reach[0]) / 2, (start[1] + reach[1]) / 2 + 0.03 * h), reach
        elif arms == "up" or (arms == "right_up" and side == 1) or (arms == "left_up" and side == -1):
            elbow, hand = (x + side * 0.24 * h, shoulder - 0.02 * h), (x + side * 0.27 * h, shoulder - 0.20 * h)
        elif arms == "around" and side == -1:  # een arm om wie ernaast zit
            elbow, hand = (x - 0.353 * h, shoulder - 0.013 * h), (x - 0.493 * h, shoulder + 0.156 * h)
        elif ball:
            elbow, hand = (x + side * 0.265 * h, shoulder + 0.14 * h), (x + side * 0.205 * h, hip - 0.02 * h)
        elif arms == "belly":
            elbow, hand = (x + side * 0.215 * h, shoulder + 0.17 * h), (x + side * 0.135 * h, hip - 0.04 * h)
        else:
            elbow, hand = (x + side * 0.175 * h, shoulder + 0.15 * h), (x + side * 0.185 * h, hip - 0.01 * h)
        art.line([start, elbow, hand], 0.07 * h, _darker(look["top"], 0.94))
        art.disc(*hand, 0.040 * h, SKIN)
    # hoofd
    art.box(x - 0.035 * h, head_y + 0.7 * r, x + 0.035 * h, shoulder + 0.02 * h, SKIN_DARK, 0.01 * h)
    art.disc(x, head_y, r, SKIN)
    u = art.unit
    art.draw.chord(
        ((x - 1.04 * r) * u, (head_y - 1.08 * r) * u, (x + 1.04 * r) * u, (head_y + 0.95 * r) * u), 196, 344, fill=look["hair"]
    )
    for side in (-1, 1):
        art.disc(x + side * 0.36 * r, head_y + 0.12 * r, 0.085 * r, LINE)
        art.disc(x + side * 0.60 * r, head_y + 0.42 * r, 0.16 * r, CHEEK)
    art.arc(x, head_y + 0.30 * r, 0.27 * r, 0.24 * r, 25, 155, 0.07 * r, LINE)


def _bear(art: _Sheet, x: float, foot: float, height: float, *, tilt: float = 0.0) -> None:
    """Beer, zittend. ``tilt`` schuift het hoofd opzij: zo zit hij scheef."""
    h = height
    for side in (-1, 1):
        art.ellipse(x + side * 0.24 * h, foot - 0.10 * h, 0.15 * h, 0.11 * h, BEAR)
        art.ellipse(x + side * 0.29 * h, foot - 0.10 * h, 0.07 * h, 0.06 * h, BEAR_LIGHT)
        art.line([(x + side * 0.16 * h, foot - 0.45 * h), (x + side * 0.31 * h, foot - 0.30 * h)], 0.12 * h, BEAR)
    art.ellipse(x, foot - 0.28 * h, 0.23 * h, 0.27 * h, BEAR)
    art.ellipse(x, foot - 0.25 * h, 0.13 * h, 0.17 * h, BEAR_LIGHT)
    head_x, head_y = x + tilt * h, foot - 0.70 * h
    for side in (-1, 1):
        art.disc(head_x + side * 0.18 * h, head_y - 0.17 * h, 0.09 * h, BEAR)
        art.disc(head_x + side * 0.18 * h, head_y - 0.17 * h, 0.045 * h, BEAR_LIGHT)
    art.disc(head_x, head_y, 0.23 * h, BEAR)
    art.ellipse(head_x, head_y + 0.08 * h, 0.11 * h, 0.085 * h, BEAR_LIGHT)
    art.ellipse(head_x, head_y + 0.045 * h, 0.035 * h, 0.025 * h, LINE)
    for side in (-1, 1):
        art.disc(head_x + side * 0.09 * h, head_y - 0.035 * h, 0.022 * h, LINE)


def _ball(art: _Sheet, x: float, y: float, r: float) -> None:
    art.disc(x, y, r, _darker(CREAM, 0.80))
    art.disc(x, y, 0.94 * r, CREAM)
    art.disc(x, y, 0.32 * r, ROSE)
    for step in range(5):
        angle = math.tau * step / 5 - math.pi / 2
        art.disc(x + 0.72 * r * math.cos(angle), y + 0.72 * r * math.sin(angle), 0.15 * r, ROSE)


def _cushion(art: _Sheet, x: float, y: float, w: float, h: float, fill: str = CUSHION) -> None:
    art.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2, fill, 0.28 * h)
    art.arc(x, y + 0.12 * h, 0.32 * w, 0.16 * h, 20, 160, 0.03 * h, _darker(fill))


def _sofa(art: _Sheet, x: float, floor: float, w: float) -> None:
    """De bank van voren: saliegroen, twee zitkussens, donkere houten poten. ``floor`` is waar de poten staan."""
    h, left, right = 0.40 * w, x - w / 2, x + w / 2
    for leg in (left + 0.07 * w, right - 0.07 * w):
        art.box(leg - 0.012 * w, floor - 0.07 * w, leg + 0.012 * w, floor, WOOD, 0.006 * w)
    art.box(left + 0.04 * w, floor - h, right - 0.04 * w, floor - 0.10 * w, SAGE_DARK, 0.06 * w)
    art.box(left + 0.06 * w, floor - 0.13 * w, right - 0.06 * w, floor - 0.05 * w, SAGE_DARK, 0.015 * w)
    for start, end in ((left + 0.08 * w, x - 0.004 * w), (x + 0.004 * w, right - 0.08 * w)):
        art.box(start, floor - 0.20 * w, end, floor - 0.11 * w, SAGE, 0.03 * w)
    for start in (left, right - 0.10 * w):
        art.box(start, floor - 0.27 * w, start + 0.10 * w, floor - 0.05 * w, SAGE, 0.045 * w)


def _living_room(art: _Sheet, floor: float = 62.0) -> None:
    art.box(0.0, floor, art.width, 100.0, FLOOR)
    art.line([(0.0, floor), (art.width, floor)], 0.5, _darker(FLOOR, 0.93))


def _rug(art: _Sheet, x: float, y: float, rx: float, ry: float) -> None:
    art.ellipse(x, y, rx, ry, RUG_EDGE)
    art.ellipse(x, y, rx - 1.6, ry - 1.0, RUG)


def _darker(color: str, factor: float = 0.86) -> str:
    return "#" + "".join(f"{round(int(color[start:start + 2], 16) * factor):02X}" for start in (1, 3, 5))


# --- de acht platen en het gezinsportret


def _garden(art: _Sheet) -> None:
    art.ellipse(150.0, 104.0, 130.0, 52.0, GRASS)
    for x, y, r in ((172.0, 47.0, 13.0), (186.0, 50.0, 11.0), (80.0, 57.0, 9.0)):
        art.disc(x, y, r, LEAF)
    for x, y in ((92.0, 83.0), (118.0, 88.0), (160.0, 84.0), (178.0, 80.0)):
        art.arc(x, y, 2.2, 3.0, 200, 340, 0.5, GRASS_DARK)
    # het doel, met Beer er scheef in
    art.line([(146.0, 74.0), (146.0, 46.0), (178.0, 46.0), (178.0, 74.0)], 1.8, CREAM)
    _bear(art, 163.0, 73.5, 19.0, tilt=0.12)
    _person(art, 123.5, 66.0, 47.0, _MAMI, arms="up")
    _person(art, 83.0, 85.0, 33.0, _LUCAS)
    art.arc(110.0, 78.0, 20.0, 9.0, 205, 300, 0.35, _darker(GRASS, 0.90))
    _ball(art, 132.0, 72.0, 5.2)


def _whole_room(art: _Sheet) -> None:
    _living_room(art)
    art.box(84.0, 18.0, 102.0, 42.0, CREAM, 1.0)
    art.box(85.6, 19.6, 100.4, 40.4, "#D5E0E2", 0.6)
    art.line([(93.0, 19.6), (93.0, 40.4)], 0.8, CREAM)
    _rug(art, 142.0, 83.0, 44.0, 7.5)
    _sofa(art, 143.0, 78.0, 92.0)
    _person(art, 143.0, 80.0, 52.0, _MAMA, arms="belly", belly=0.155, seated=True)
    _person(art, 180.0, 69.0, 33.0, _LUCAS, arms="right_up", seated=True)
    _bear(art, 116.0, 86.0, 15.0)


def _flat_belly(art: _Sheet) -> None:
    art.ellipse(136.0, 86.0, 44.0, 7.0, _darker(WALL, 0.95))
    _person(art, 130.0, 86.0, 66.0, _LUCAS, arms="belly")
    # de trui is opgetild: een stukje blote, platte buik
    art.box(122.2, 58.0, 137.8, 65.5, SKIN, 3.0)
    art.disc(130.0, 62.0, 0.55, SKIN_DARK)
    _ball(art, 164.0, 78.0, 8.0)


def _two_bellies(art: _Sheet) -> None:
    _living_room(art, 66.0)
    _sofa(art, 140.0, 82.0, 100.0)
    _person(art, 120.0, 88.0, 47.0, _LUCAS, ball=True)
    _person(art, 167.0, 88.0, 63.0, _MAMI, arms="belly", cushion=True)


def _three_bellies(art: _Sheet) -> None:
    _living_room(art, 66.0)
    _rug(art, 140.0, 87.0, 50.0, 6.5)
    _sofa(art, 140.0, 80.0, 104.0)
    _person(art, 118.0, 82.0, 54.0, _MAMI, arms="belly", belly=0.150, seated=True)
    _person(art, 143.0, 80.0, 38.0, _LUCAS, arms="up", seated=True)
    _person(art, 167.0, 82.0, 54.0, _MAMA, arms="belly", belly=0.155, seated=True)
    _ball(art, 80.0, 82.0, 6.0)
    for start in (0.0, 3.6, 7.2):
        art.arc(86.0 + start, 82.0, 3.0, 5.0, -55, 55, 0.4, _darker(FLOOR, 0.86))


def _arm_up(art: _Sheet) -> None:
    _living_room(art, 62.0)
    _sofa(art, 142.0, 74.0, 100.0)
    _rug(art, 138.0, 85.0, 52.0, 8.5)
    _person(art, 154.0, 88.0, 58.0, _MAMA, arms="left_up", belly=0.155, seated=True)
    _person(art, 118.0, 87.0, 37.0, _LUCAS, seated=True)
    _ball(art, 85.0, 84.0, 5.6)


def _all_fit(art: _Sheet) -> None:
    art.ellipse(142.0, 87.0, 48.0, 7.0, _darker(WALL, 0.95))
    _bear(art, 119.0, 87.5, 21.0)
    _person(art, 161.0, 88.0, 68.0, _MAMA, arms="around", belly=0.155, seated=True)
    _person(art, 139.0, 88.0, 42.0, _LUCAS, seated=True, reach=(154.0, 66.0))


def _near_belly(art: _Sheet) -> None:
    art.ellipse(148.0, 89.0, 46.0, 6.0, _darker(WALL, 0.95))
    _person(art, 134.0, 89.0, 74.0, _MAMA, belly=0.165)
    _person(art, 161.0, 89.0, 46.0, _LUCAS, reach=(145.5, 59.0))
    for start in (0.0, 2.6):  # Boink, doet de baby
        art.arc(127.0 + start, 57.0, 2.4, 4.2, 125, 235, 0.6, _darker(ROSE))


def _family(art: _Sheet) -> None:
    # iedereen rechts van de vouw en van top tot teen in beeld
    art.ellipse(150.0, 88.5, 46.0, 6.0, _darker(WALL, 0.94))
    _person(art, 124.0, 88.0, 64.0, _MAMI)
    _person(art, 145.5, 88.5, 39.0, _LUCAS)
    _bear(art, 159.0, 89.5, 16.0)
    _person(art, 176.5, 88.0, 65.0, _MAMA, belly=0.155)


_PAINTERS: tuple[Callable[[_Sheet], None], ...] = (
    _garden,
    _whole_room,
    _flat_belly,
    _two_bellies,
    _three_bellies,
    _arm_up,
    _all_fit,
    _near_belly,
)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Maak een fictief voorbeeldboek in Standaard V2, met een review-PDF.")
    parser.add_argument("--data-dir", type=Path, default=None, help="de datamap (standaard: de gewone datamap)")
    options = parser.parse_args(argv)
    backend = Backend(options.data_dir) if options.data_dir is not None else Backend()
    project = create_demo_v2(backend)
    export = engine.export_output(backend, project.id, "review", is_mock=False, actor=DEMO_ACTOR)
    print(f"Voorbeeldboek aangemaakt: #{project.id} “{project.title}”")
    print("De tekst is een proef uit Standaard V2 en nog niet beoordeeld; de platen zijn proefbeelden (geen AI).")
    print(f"Gegevensmap: {backend.data_dir}")
    print(f"Review-PDF: {backend.books.export_path(export, 'interior')}")
    print("Start het Production Lab met: streamlit run app.py  (scherm: Opmaak en export)")


if __name__ == "__main__":
    main()
