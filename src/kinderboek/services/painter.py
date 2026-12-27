"""De mockschilder (ontwerp §8.3): een herkenbaar proefbeeld in plaats van een echte illustratie.

``paint(PaintSpec)`` geeft een PNG (sRGB) van precies de gevraagde maat, deterministisch per seed: dezelfde seed
geeft dezelfde bytes, een andere seed een ander beeld. Inhoud:

- links een effen ivoren vlak (standaard tot 38 % van de breedte, de rustige zone van de Master) met rechts
  daarvan een geschilderde overgang naar de illustratie;
- rechts vlakken en verlopen in kleuren uit de seed (vlakken en verlopen comprimeren goed);
- het opschrift (standaard "MOCK – geen echte illustratie") rechtsonder, buiten het ivoren vlak, hooguit 4 % van
  de beeldhoogte, met het label van de scope klein eronder ("spread 3", "kaft", "ref CHILD-MAIN"). Beide staan
  binnen het deel dat na het bijsnijden tot 2:1 en het wegsnijden van de afloop overblijft.

Er komt nooit tekst in het ivoren vlak: dat vlak is voor de verhaaltekst, die de opmaak er later op zet.

Defecten (``PaintSpec.defect``, gezet door een gescripte fout, ``faults.py``):

- ``busy_text_zone``: grove ruis in het ivoren vlak (de meting van de tekstzone vindt een grote spreiding);
- ``low_contrast``: het ivoren vlak is donker, zodat de tekstkleur ``#503C2C`` er te weinig contrast mee heeft;
- ``letters``: lettervormen in de illustratie (niet in het ivoren vlak); alleen de mock-vision "ziet" ze, via het
  PNG-tekstveld ``mock-defect``.

``paint_on_base(basis, masker, PaintSpec)`` doet alsof het een beeldmodel is dat een vaste plaat met een masker krijgt
(ontwerp §17.6). Hij schildert figuren in het witte deel van het masker en houdt zich verder aan het masker zoals een
echt model dat doet: niet precies. Expres verschuift de kleur overal een beetje en verandert een paar procent van de
beeldpunten buiten het vlak duidelijk. Zo bewijst elke mockproductie dat het terugplakken (``engine/plates.py``) werkt.
Het opschrift en het label staan hier in het witte deel, want alles daarbuiten wordt later teruggeplakt. De defecten:

- ``busy_text_zone`` en ``low_contrast`` bederven het rustige vlak links, buiten het masker: terugplakken herstelt dat;
- ``letters``: lettervormen in het witte deel;
- ``paint_outside_mask`` (alleen hier): een figuur loopt duidelijk over de rand van het vlak. Na het terugplakken blijft er
  een afgesneden figuur over (Standaard V2, vraag 16: ‘zie je nergens een rand of naad?’).

Elk beeld draagt PNG-tekstvelden: ``mock`` = "1", ``mock-mark`` (het opschrift), ``mock-label``, ``mock-seed`` en bij
een defect ``mock-defect``. Het lettertype is het ingebouwde lettertype van Pillow (Aileron); dat kent geen
gedachtestreepje, dus de schilder tekent "–" zelf als streep.
"""

from __future__ import annotations

import colorsys
import io
import math
import random
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo

#: Pixelmaten per (verhouding, formaat) van de huidige reeks beeldmodellen (spec 04 §2.3, VERIFIED uit het
#: startvoorbeeld van Google; of ``generate_content`` precies deze maten geeft, meet de adapter altijd na).
#: 2:1 komt niet van Google: dat zijn de vaste maten van een dubbele pagina uit ontwerp §17.6. Elke rand is een veelvoud
#: van 16 (eis van OpenAI) en 3840 is daar de langste rand, dus er is geen 8K.
IMAGE_SIZES: Mapping[tuple[str, str], tuple[int, int]] = {
    ("1:1", "1K"): (1024, 1024), ("1:1", "2K"): (2048, 2048), ("1:1", "4K"): (4096, 4096),
    ("1:1", "8K"): (8192, 8192),
    ("3:2", "1K"): (1248, 832), ("3:2", "2K"): (2496, 1664), ("3:2", "4K"): (4992, 3328),
    ("3:2", "8K"): (9984, 6656),
    ("4:3", "1K"): (1152, 864), ("4:3", "2K"): (2336, 1752), ("4:3", "4K"): (4672, 3504),
    ("4:3", "8K"): (9344, 7008),
    ("5:4", "1K"): (1120, 895), ("5:4", "2K"): (2272, 1817), ("5:4", "4K"): (4544, 3634),
    ("5:4", "8K"): (9088, 7268),
    ("16:9", "1K"): (1344, 756), ("16:9", "2K"): (2720, 1530), ("16:9", "4K"): (5440, 3060),
    ("16:9", "8K"): (10880, 6120),
    ("21:9", "1K"): (1493, 640), ("21:9", "2K"): (3061, 1312), ("21:9", "4K"): (6122, 2624),
    ("21:9", "8K"): (12244, 5248),
    ("4:1", "1K"): (2048, 512), ("4:1", "2K"): (4096, 1024), ("4:1", "4K"): (8192, 2048),
    ("4:1", "8K"): (16384, 4096),
    ("2:1", "1K"): (1152, 576), ("2:1", "2K"): (2048, 1024), ("2:1", "4K"): (3840, 1920),
}

MOCK_MARK = "MOCK – geen echte illustratie"
MOCK_MASTER_MARK = "MOCK – geen echte master"
DEFECTS: tuple[str, ...] = ("", "busy_text_zone", "low_contrast", "letters", "paint_outside_mask")

#: De kleur van het rustige vlak (contrast met de tekstkleur #503C2C: ongeveer 9,5 : 1).
IVORY = (250, 245, 230)
#: Het vlak bij het defect ``low_contrast`` (contrast met #503C2C: ongeveer 1,4 : 1).
LOW_CONTRAST_FILL = (100, 82, 64)
#: Donker en licht van de ruis bij ``busy_text_zone``.
_NOISE_DARK = (70, 52, 38)
#: Het opschrift is hooguit zo hoog (fractie van de beeldhoogte; ontwerp §8.3: ≤ 4 %).
MARK_MAX_HEIGHT = 0.04
_MARK_HEIGHT = 0.032
#: De onderkant van het opschrift en de rechterrand (fracties). Na bijsnijden tot 2:1 (5 % boven en onder) en de
#: afloop blijft ongeveer 6-94 % van de hoogte en 1-99 % van de breedte over; het label eindigt rond 91 %.
_MARK_BOTTOM = 0.88
_MARK_RIGHT = 0.965
#: Zo breed is de geschilderde overgang rechts van het ivoren vlak (fractie van de breedte).
_TRANSITION = 0.05
#: Zo groot mag een beeld hooguit worden (beeldpunten); 8K 4:1 is 67 miljoen.
MAX_PIXELS = 90_000_000
MIN_SIDE = 64

#: Het rustige vlak van een plaat van Standaard V2: de linker 30 % (links, boven, rechts, onder, in fracties).
QUIET_ZONE_V2 = (0.0, 0.0, 0.30, 1.0)
#: De vouw van de dubbele pagina (fracties van de breedte, Standaard V2 deel 2) en de afstand van het opschrift tot elke
#: rand van een geschilderde vaste plaat.
_FOLD = (0.46, 0.54)
_EDGE_MARGIN = 0.03
#: Kleiner dan dit is het opschrift op een vaste plaat niet meer te lezen: de hoogte van de letters in beeldpunten, en als
#: deel van de hoogte van het beeld (in druk bijna 4 mm).
_MIN_MARK_SIZE = 10
_MIN_MARK_HEIGHT = 0.018
#: Zoveel van het beeld buiten het vlak verandert de proefschilder duidelijk (deel van de hokjes), en hoeveel (per kanaal).
_STRAY_SHARE = 0.03
_STRAY_CHANGE = 40

_ALLOWED_MARK = frozenset(chr(code) for code in range(0x20, 0x7F)) | {"–"}
_ALLOWED_LABEL = frozenset(chr(code) for code in range(0x20, 0x7F))


@dataclass(frozen=True)
class PaintSpec:
    """Wat de schilder maakt: maat, seed, label, het ivoren vlak, het opschrift en eventueel een defect."""

    width: int
    height: int
    seed: str
    label: str
    ivory_zone: tuple[float, float, float, float] | None = (0.0, 0.0, 0.38, 1.0)  # links, boven, rechts, onder (fractie)
    mark: str = "MOCK – geen echte illustratie"
    defect: str = ""  # "" | "busy_text_zone" | "low_contrast" | "letters" | "paint_outside_mask"

    def __post_init__(self) -> None:
        for name in ("width", "height"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < MIN_SIDE:
                raise ValueError(f"{name} moet een heel getal van minstens {MIN_SIDE} beeldpunten zijn.")
        if self.width * self.height > MAX_PIXELS:
            raise ValueError("Het beeld is te groot voor de mockschilder.")
        if not isinstance(self.seed, str) or not self.seed:
            raise ValueError("De schilder heeft een seed nodig (tekst).")
        if not isinstance(self.label, str) or len(self.label) > 80 or not set(self.label) <= _ALLOWED_LABEL:
            raise ValueError("Het label is gewone tekst zonder accenten, hooguit 80 tekens.")
        if not isinstance(self.mark, str) or "MOCK" not in self.mark:
            raise ValueError("Het opschrift moet zeggen dat het een mock is (het woord MOCK).")
        if len(self.mark) > 80 or not set(self.mark) <= _ALLOWED_MARK:
            raise ValueError("Het opschrift is gewone tekst (met '–'), zonder accenten, hooguit 80 tekens.")
        if self.ivory_zone is not None:
            zone = tuple(self.ivory_zone)
            if len(zone) != 4 or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in zone):
                raise ValueError("Het ivoren vlak is (links, boven, rechts, onder) in fracties.")
            left, top, right, bottom = (float(v) for v in zone)
            if not (0.0 <= left < right <= 1.0 and 0.0 <= top < bottom <= 1.0):
                raise ValueError("Het ivoren vlak moet binnen het beeld liggen (0 tot 1, links < rechts, boven < onder).")
            object.__setattr__(self, "ivory_zone", (left, top, right, bottom))
        if self.defect not in DEFECTS:
            raise ValueError("Onbekend defect: " + str(self.defect))
        if self.defect in ("busy_text_zone", "low_contrast") and self.ivory_zone is None:
            raise ValueError(f"Defect '{self.defect}' heeft een ivoren vlak nodig.")


Box = tuple[int, int, int, int]


def _intersects(first: Box, second: Box) -> bool:
    return first[0] < second[2] and second[0] < first[2] and first[1] < second[3] and second[1] < first[3]


def _color(hue: float, saturation: float, value: float) -> tuple[int, int, int]:
    red, green, blue = colorsys.hsv_to_rgb(hue % 1.0, saturation, value)
    return (round(red * 255), round(green * 255), round(blue * 255))


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return ImageFont.load_default(size=max(4, size))


def _text_width(font, text: str, dash: float) -> float:
    width = 0.0
    for number, part in enumerate(text.split("–")):
        if number:
            width += dash
        width += font.getlength(part)
    return width


def _draw_text(draw: ImageDraw.ImageDraw, x: float, y: float, text: str, font, fill, size: int) -> None:
    """Tekst tekenen; elk "–" als streep (het ingebouwde lettertype kent dat teken niet)."""
    dash = size * 0.5
    thickness = max(1, round(size * 0.07))
    _, top, _, bottom = font.getbbox("x")
    middle = y + (top + bottom) / 2
    for number, part in enumerate(text.split("–")):
        if number:
            y0 = round(middle - thickness / 2)
            draw.rectangle((round(x), y0, max(round(x), round(x + dash) - 1), y0 + thickness - 1), fill=fill)
            x += dash
        if part:
            draw.text((x, y), part, font=font, fill=fill)
            x += font.getlength(part)


def _background(spec: PaintSpec, rng: random.Random) -> tuple[Image.Image, float]:
    hue = rng.random()
    top = Image.new("RGB", (spec.width, spec.height), _color(hue, 0.16 + rng.random() * 0.1, 0.97))
    bottom = Image.new("RGB", (spec.width, spec.height), _color(hue + 0.07, 0.30 + rng.random() * 0.15, 0.84))
    mask = Image.linear_gradient("L").resize((spec.width, spec.height))
    return Image.composite(bottom, top, mask), hue


def _gradient_shape(canvas: Image.Image, box: Box, first, second, ellipse: bool) -> None:
    width, height = box[2] - box[0], box[3] - box[1]
    if width < 2 or height < 2:
        return
    layer = Image.composite(
        Image.new("RGB", (width, height), second),
        Image.new("RGB", (width, height), first),
        Image.linear_gradient("L").resize((width, height)),
    )
    mask = Image.new("L", (width, height), 0)
    shape = ImageDraw.Draw(mask)
    if ellipse:
        shape.ellipse((0, 0, width - 1, height - 1), fill=255)
    else:
        shape.rounded_rectangle((0, 0, width - 1, height - 1), radius=min(width, height) // 6, fill=255)
    canvas.paste(layer, box[:2], mask)


def _shapes(canvas: Image.Image, spec: PaintSpec, rng: random.Random, hue: float) -> None:
    width, height = spec.width, spec.height
    draw = ImageDraw.Draw(canvas)
    # heuvels onderaan
    for _ in range(rng.randint(2, 3)):
        centre = rng.uniform(0.3, 1.0) * width
        radius_x = rng.uniform(0.25, 0.5) * width
        radius_y = rng.uniform(0.18, 0.3) * height
        level = rng.uniform(0.78, 0.95) * height
        draw.ellipse(
            (round(centre - radius_x), round(level - radius_y), round(centre + radius_x), round(level + radius_y * 2)),
            fill=_color(hue + rng.uniform(0.15, 0.35), rng.uniform(0.25, 0.45), rng.uniform(0.62, 0.82)),
        )
    # een zon of maan
    size = round(rng.uniform(0.12, 0.2) * height)
    x = round(rng.uniform(0.6, 0.9) * width)
    y = round(rng.uniform(0.08, 0.22) * height)
    _gradient_shape(canvas, (x, y, x + size, y + size), _color(hue + 0.5, 0.35, 0.98), _color(hue + 0.55, 0.5, 0.9),
                    ellipse=True)
    # losse vlakken, sommige met een verloop
    for _ in range(rng.randint(4, 7)):
        shape_w = round(rng.uniform(0.06, 0.16) * width)
        shape_h = round(rng.uniform(0.1, 0.3) * height)
        x = round(rng.uniform(0.4, 0.92) * width)
        y = round(rng.uniform(0.25, 0.7) * height)
        box = (x, y, min(width, x + shape_w), min(height, y + shape_h))
        first = _color(hue + rng.uniform(-0.3, 0.3), rng.uniform(0.25, 0.6), rng.uniform(0.55, 0.92))
        kind = rng.randrange(3)
        if kind == 0:
            draw.rounded_rectangle(box, radius=max(1, shape_w // 8), fill=first)
        elif kind == 1:
            draw.polygon(((box[0], box[3]), ((box[0] + box[2]) // 2, box[1]), (box[2], box[3])), fill=first)
        else:
            second = _color(hue + rng.uniform(-0.3, 0.3), rng.uniform(0.3, 0.6), rng.uniform(0.5, 0.85))
            _gradient_shape(canvas, box, first, second, ellipse=rng.random() < 0.5)


def _zone_box(spec: PaintSpec) -> Box | None:
    if spec.ivory_zone is None:
        return None
    left, top, right, bottom = spec.ivory_zone
    return (math.floor(left * spec.width), math.floor(top * spec.height),
            math.ceil(right * spec.width), math.ceil(bottom * spec.height))


def _noise(width: int, height: int, cell: int, rng: random.Random) -> Image.Image:
    """Grove ruis van hokjes in ivoor en donkerbruin (het defect ``busy_text_zone``)."""
    columns, rows = math.ceil(width / cell), math.ceil(height / cell)
    noise = Image.new("L", (columns, rows))
    noise.putdata([rng.choice((0, 0, 255, 255, 120)) for _ in range(columns * rows)])
    noise = noise.resize((columns * cell, rows * cell), Image.Resampling.NEAREST).crop((0, 0, width, height))
    return Image.composite(Image.new("RGB", (width, height), IVORY),
                           Image.new("RGB", (width, height), _NOISE_DARK), noise)


def _paint_zone(canvas: Image.Image, spec: PaintSpec, zone: Box, rng: random.Random) -> None:
    width, height = zone[2] - zone[0], zone[3] - zone[1]
    fill = LOW_CONTRAST_FILL if spec.defect == "low_contrast" else IVORY
    # de geschilderde overgang rechts van het vlak: van effen naar de illustratie
    if zone[2] < spec.width:
        band = (zone[2], zone[1], min(spec.width, zone[2] + max(1, round(_TRANSITION * spec.width))), zone[3])
        band_size = (band[2] - band[0], band[3] - band[1])
        fade = Image.linear_gradient("L").transpose(Image.Transpose.ROTATE_270).resize(band_size)
        region = canvas.crop(band)
        canvas.paste(Image.composite(Image.new("RGB", band_size, fill), region, fade), band[:2])
    if spec.defect == "busy_text_zone":
        canvas.paste(_noise(width, height, max(4, round(spec.height / 40)), rng), zone[:2])
    else:
        canvas.paste(fill, zone)


def _mark_layout(spec: PaintSpec, zone: Box | None) -> tuple[Box, list[tuple[str, int, int, int, int, int]]]:
    """Waar opschrift en label komen: een vak per tekst, buiten het ivoren vlak (anders ``ValueError``)."""
    width, height = spec.width, spec.height
    plate_h = max(3, math.floor(_MARK_HEIGHT * height))
    size = max(4, round(plate_h * 0.62))
    while True:
        font = _font(size)
        pad = max(1, round(plate_h * 0.35))
        plate_w = math.ceil(_text_width(font, spec.mark, size * 0.5)) + 2 * pad
        if plate_w <= 0.9 * width or size <= 4:
            break
        size -= 1
    label_h = max(3, round(plate_h * 0.62)) if spec.label else 0
    label_size = max(4, round(label_h * 0.7))
    label_font = _font(label_size)
    label_w = (math.ceil(label_font.getlength(spec.label)) + 2 * max(1, round(label_h * 0.3))) if spec.label else 0
    gap = max(1, round(plate_h * 0.15)) if spec.label else 0
    block_w = max(plate_w, label_w)
    block_h = plate_h + gap + label_h
    margin_x = round((1 - _MARK_RIGHT) * width)
    candidates = (
        (width - margin_x - block_w, round(_MARK_BOTTOM * height) - plate_h),  # rechtsonder
        (margin_x, round(_MARK_BOTTOM * height) - plate_h),  # linksonder
        (width - margin_x - block_w, round(0.08 * height)),  # rechtsboven
        (margin_x, round(0.08 * height)),  # linksboven
    )
    for x, y in candidates:
        block = (max(0, x), max(0, y), max(0, x) + block_w, max(0, y) + block_h)
        if block[2] > width or block[3] > height:
            continue
        if zone is not None and _intersects(block, zone):
            continue
        right = block[2]
        items = [(spec.mark, size, right - plate_w, block[1], plate_w, plate_h)]
        if spec.label:
            items.append((spec.label, label_size, right - label_w, block[1] + plate_h + gap, label_w, label_h))
        return block, items
    raise ValueError("Het ivoren vlak laat geen plek over voor het opschrift MOCK.")


def _paint_mark(canvas: Image.Image, items) -> None:
    draw = ImageDraw.Draw(canvas)
    for text, size, x, y, plate_w, plate_h in items:
        draw.rectangle((x, y, x + plate_w - 1, y + plate_h - 1), fill=(255, 255, 255),
                       outline=(40, 40, 40), width=max(1, plate_h // 18))
        font = _font(size)
        _, top, _, bottom = font.getbbox("MOCK")
        text_w = _text_width(font, text, size * 0.5)
        _draw_text(draw, x + (plate_w - text_w) / 2, y + (plate_h - (bottom - top)) / 2 - top, text, font,
                   (20, 20, 20), size)


def _paint_letters(canvas: Image.Image, spec: PaintSpec, rng: random.Random, blocked: list[Box]) -> None:
    letters = "".join(rng.choice("ABCDEFGHJKLMNPRSTUVWXYZ") for _ in range(rng.randint(3, 5)))
    size = max(8, round(0.12 * spec.height))
    font = _font(size)
    left, top, right, bottom = font.getbbox(letters)
    text_w, text_h = right - left, bottom - top
    start = 0.0 if spec.ivory_zone is None else spec.ivory_zone[2] + _TRANSITION + 0.03
    for x_fraction in (start, 0.45, 0.55, 0.65, 0.1, 0.0):
        for y_fraction in (0.12, 0.3, 0.5):
            x = round(x_fraction * spec.width)
            y = round(y_fraction * spec.height)
            box = (x, y, x + text_w, y + text_h)
            if box[2] > spec.width or box[3] > spec.height:
                continue
            if any(_intersects(box, other) for other in blocked):
                continue
            ImageDraw.Draw(canvas).text((x - left, y - top), letters, font=font, fill=(60, 45, 35))
            return
    raise ValueError("Er is geen plek voor de lettervormen buiten het ivoren vlak.")


def _png(canvas: Image.Image, spec: PaintSpec) -> bytes:
    """Het proefbeeld als PNG in sRGB, met de tekstvelden waaraan elk programma ziet dat het een mock is."""
    info = PngInfo()
    info.add(b"sRGB", b"\x00")  # de kleuren zijn sRGB (waarneming als bedoeling)
    info.add_text("mock", "1")
    info.add_text("mock-mark", spec.mark)
    info.add_text("mock-label", spec.label)
    info.add_text("mock-seed", spec.seed)
    if spec.defect:
        info.add_text("mock-defect", spec.defect)
    info.add_text("Software", "kinderboek.services.painter (MOCK)")
    buffer = io.BytesIO()
    canvas.save(buffer, format="PNG", pnginfo=info, compress_level=6)
    return buffer.getvalue()


def paint(spec: PaintSpec) -> bytes:  # PNG, sRGB, deterministisch per seed
    """Schilder een proefbeeld volgens ``spec`` en geef de PNG-bytes."""
    if not isinstance(spec, PaintSpec):
        raise TypeError("paint verwacht een PaintSpec.")
    if spec.defect == "paint_outside_mask":
        raise ValueError("Defect 'paint_outside_mask' kan alleen op een vaste plaat met een masker (paint_on_base).")
    rng = random.Random(spec.seed)
    canvas, hue = _background(spec, rng)
    _shapes(canvas, spec, rng, hue)
    zone = _zone_box(spec)
    blocked: list[Box] = []
    if zone is not None:
        _paint_zone(canvas, spec, zone, rng)
        blocked.append((zone[0], zone[1], min(spec.width, zone[2] + round(_TRANSITION * spec.width)), zone[3]))
    mark_block, items = _mark_layout(spec, zone)
    blocked.append(mark_block)
    if spec.defect == "letters":
        _paint_letters(canvas, spec, rng, blocked)
    _paint_mark(canvas, items)
    return _png(canvas, spec)


# ---------------------------------------------------------------------------------------------------------------
# Schilderen op een vaste plaat met een masker (ontwerp §17.6)
# ---------------------------------------------------------------------------------------------------------------


class _FreeSpots:
    """Waar een masker helemaal wit is, in hokjes: zo is snel een plek voor een figuur of het opschrift te vinden."""

    def __init__(self, white: Image.Image) -> None:
        """``white`` heeft alleen de waarden 0 en 255 (wit = vrij)."""
        self.size = white.size
        # hooguit 16 bij 16: dan maakt één zwart punt het gemiddelde van een hokje altijd kleiner dan 255
        self.cell = max(1, min(16, white.height // 120))
        cells = white if self.cell == 1 else white.reduce(self.cell)
        self.columns, self.rows = cells.size
        values = cells.tobytes()
        self.free = [value == 255 for value in values]

    def spots(self, width: int, height: int) -> list[tuple[int, int]]:
        """Elke plek (links, boven) waar een vak van deze maat helemaal in vrije hokjes past, van boven naar onder."""
        across, down = math.ceil(width / self.cell), math.ceil(height / self.cell)
        if across > self.columns or down > self.rows:
            return []
        # sums[y][x] = het aantal vrije hokjes linksboven van (x, y): zo is elk vak in één keer na te tellen
        sums = [[0] * (self.columns + 1)]
        for row in range(self.rows):
            line, above, total = [0], sums[-1], 0
            for column in range(self.columns):
                total += self.free[row * self.columns + column]
                line.append(above[column + 1] + total)
            sums.append(line)
        found = []
        for row in range(self.rows - down + 1):
            top, bottom = sums[row], sums[row + down]
            for column in range(self.columns - across + 1):
                count = bottom[column + across] - top[column + across] - bottom[column] + top[column]
                x, y = column * self.cell, row * self.cell
                if count == across * down and x + width <= self.size[0] and y + height <= self.size[1]:
                    found.append((x, y))
        return found

    def take(self, box: Box) -> None:
        """Houd dit vak bezet voor wat er daarna nog een plek zoekt."""
        for row in range(max(0, box[1] // self.cell), min(self.rows, math.ceil(box[3] / self.cell))):
            for column in range(max(0, box[0] // self.cell), min(self.columns, math.ceil(box[2] / self.cell))):
                self.free[row * self.columns + column] = False


def _open_picture(data: Any, what: str) -> Image.Image:
    if not isinstance(data, (bytes, bytearray, memoryview)) or not data:
        raise ValueError(f"{what} moet uit bytes bestaan en mag niet leeg zijn.")
    try:
        with Image.open(io.BytesIO(bytes(data)), formats=("PNG", "JPEG", "WEBP")) as opened:
            opened.load()
            return opened.copy()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValueError(
            f"{what} is niet te lezen: het bestand is beschadigd, te groot of geen PNG, JPEG of WebP."
        ) from None


def _figure(canvas: Image.Image, box: Box, rng: random.Random) -> None:
    """Een figuur als een pion: een schaduw, een lijf en een hoofd zonder gezicht. Herkenbaar geen illustratie."""
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    hue = rng.random()
    body = _color(hue, rng.uniform(0.45, 0.65), rng.uniform(0.5, 0.75))
    trousers = _color(hue + 0.45, rng.uniform(0.3, 0.5), rng.uniform(0.35, 0.5))
    head = _color(0.07, rng.uniform(0.3, 0.5), rng.uniform(0.7, 0.9))
    draw = ImageDraw.Draw(canvas)
    outline = (60, 45, 35)
    line = max(1, round(height * 0.008))
    draw.ellipse((left, bottom - round(height * 0.08), right - 1, bottom - 1), fill=(150, 125, 100))  # de schaduw
    middle = (left + right) // 2
    head_size = round(min(width * 0.6, height * 0.3))
    waist = top + round(height * 0.68)
    draw.rounded_rectangle((middle - round(width * 0.3), waist - round(height * 0.05), middle + round(width * 0.3),
                            bottom - round(height * 0.03)), radius=max(1, round(width * 0.08)), fill=trousers,
                           outline=outline, width=line)
    draw.rounded_rectangle((middle - round(width * 0.42), top + round(head_size * 0.9), middle + round(width * 0.42),
                            waist), radius=max(1, round(width * 0.2)), fill=body, outline=outline, width=line)
    draw.ellipse((middle - head_size // 2, top, middle - head_size // 2 + head_size, top + head_size), fill=head,
                 outline=outline, width=line)


def _paint_figures(canvas: Image.Image, free: _FreeSpots, rng: random.Random) -> int:
    """Hooguit vier figuren, elk helemaal binnen het witte deel van het masker; geeft hoeveel er een plek vonden."""
    height, painted = canvas.height, 0
    for _ in range(rng.randint(2, 4)):
        share = rng.uniform(0.42, 0.68)
        while share >= 0.12:
            figure_h = round(share * height)
            figure_w = max(6, round(figure_h * 0.42))
            spots = free.spots(figure_w, figure_h)
            if spots:
                x, y = rng.choice(spots)
                box = (x, y, x + figure_w, y + figure_h)
                _figure(canvas, box, rng)
                free.take(box)
                painted += 1
                break
            share *= 0.8
    return painted


def _paint_over_the_edge(canvas: Image.Image, white: Image.Image, rng: random.Random) -> Box:
    """Het defect ``paint_outside_mask``: een groot figuur, deels in en deels ruim buiten het witte deel."""
    width, height = canvas.size
    left, top, right, bottom = white.getbbox()
    room = {"left": left / width, "right": (width - right) / width, "top": top / height,
            "bottom": (height - bottom) / height}
    side = max(room, key=lambda name: (room[name], name))
    if room[side] < 0.03:
        raise ValueError("Defect 'paint_outside_mask' kan hier niet: het masker laat geen rand over.")
    if side in ("left", "right"):
        edge = left if side == "left" else right
        strip = white.crop((edge, 0, edge + 1, height) if side == "left" else (edge - 1, 0, edge, height)).getbbox()
        middle = (strip[1] + strip[3]) // 2
        figure_h = round(0.82 * height)
        y = min(max(0, middle - figure_h // 2), height - figure_h)
        outside, inside = round(min(room[side], 0.24) * width), round(min((right - left) / width, 0.10) * width)
        box = ((edge - outside, y, edge + inside, y + figure_h) if side == "left"
               else (edge - inside, y, edge + outside, y + figure_h))
    else:
        edge = top if side == "top" else bottom
        strip = white.crop((0, edge, width, edge + 1) if side == "top" else (0, edge - 1, width, edge)).getbbox()
        middle = (strip[0] + strip[2]) // 2
        figure_w = round(0.36 * width)
        x = min(max(0, middle - figure_w // 2), width - figure_w)
        outside, inside = round(min(room[side], 0.5) * height), round(min((bottom - top) / height, 0.2) * height)
        box = ((x, edge - outside, x + figure_w, edge + inside) if side == "top"
               else (x, edge - inside, x + figure_w, edge + outside))
    _figure(canvas, box, rng)
    return box


def _wrapped(text: str, lines: int) -> list[str]:
    """``text`` in dit aantal regels, op spaties gesplitst, met de langste regel zo kort mogelijk."""
    words = text.split()
    if lines == 1 or len(words) < lines:
        return [text] if lines == 1 else []
    best: list[str] = []
    for cut in range(1, len(words)):
        rest = _wrapped(" ".join(words[cut:]), lines - 1)
        candidate = [" ".join(words[:cut]), *rest] if rest else []
        if candidate and (not best or max(map(len, candidate)) < max(map(len, best))):
            best = candidate
    return best


def _mark_on_base(spec: PaintSpec, white: Image.Image, avoid: Box | None) -> tuple[Box, list]:
    """Een plek voor opschrift en label: helemaal in het witte deel, buiten de vouw en weg van de randen.

    Zo groot als het mag (hooguit ``MARK_MAX_HEIGHT`` per regel). Past het opschrift niet op één regel, dan komt het op
    twee of drie regels en pas daarna wordt het kleiner. Is er dan nog geen plek, dan volgt een ``ValueError``: een
    proefbeeld zonder leesbaar opschrift bestaat niet.
    """
    width, height = spec.width, spec.height
    allowed = white.copy()
    draw = ImageDraw.Draw(allowed)
    margin_x, margin_y = math.ceil(_EDGE_MARGIN * width), math.ceil(_EDGE_MARGIN * height)
    for box in (
        (0, 0, margin_x, height), (width - margin_x, 0, width, height),
        (0, 0, width, margin_y), (0, height - margin_y, width, height),
        (math.floor(_FOLD[0] * width), 0, math.ceil(_FOLD[1] * width) + 1, height),
        *(() if avoid is None else (avoid,)),
    ):
        draw.rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=0)
    free = _FreeSpots(allowed)
    largest = max(3, math.floor(MARK_MAX_HEIGHT * height))
    smallest = max(_MIN_MARK_SIZE, round(_MIN_MARK_HEIGHT * height))
    size = max(smallest, round(largest * 0.62))
    while size >= smallest:
        plate_h = min(largest, math.ceil(size / 0.62)) if largest * 0.62 >= size else math.ceil(size / 0.62)
        for lines in (1, 2, 3):
            texts = [(text, size) for text in _wrapped(spec.mark, lines)]
            if not texts:
                continue
            if spec.label:
                texts.append((spec.label, max(_MIN_MARK_SIZE, round(size * 0.75))))
            pad = max(1, round(plate_h * 0.35))
            block_w = max(math.ceil(_text_width(_font(s), t, s * 0.5)) for t, s in texts) + 2 * pad
            block_h = plate_h * len(texts)
            spots = free.spots(block_w, block_h)
            if spots:
                x, y = max(spots, key=lambda spot: (spot[1], spot[0]))  # zo laag mogelijk, daarna zo ver mogelijk rechts
                items = [(text, s, x, y + number * plate_h, block_w, plate_h)
                         for number, (text, s) in enumerate(texts)]
                return (x, y, x + block_w, y + block_h), items
        size -= max(1, size // 12)
    raise ValueError("Het witte deel van het masker laat geen plek over voor het opschrift MOCK.")


def _letters_on_base(canvas: Image.Image, free: _FreeSpots, rng: random.Random) -> None:
    letters = "".join(rng.choice("ABCDEFGHJKLMNPRSTUVWXYZ") for _ in range(4))
    size = round(0.14 * canvas.height)
    while size >= 12:
        font = _font(size)
        left, top, right, bottom = font.getbbox(letters)
        spots = free.spots(right - left, bottom - top)
        if spots:
            x, y = rng.choice(spots)
            ImageDraw.Draw(canvas).text((x - left, y - top), letters, font=font, fill=(60, 45, 35))
            return
        size = round(size * 0.8)
    raise ValueError("Er is in het witte deel van het masker geen plek voor de lettervormen.")


def paint_on_base(base: bytes, mask: bytes, spec: PaintSpec) -> bytes:
    """Schilder op een vaste plaat zoals een beeldmodel met een masker dat doet: niet precies (ontwerp §17.6).

    ``mask`` is een PNG in grijstinten, even groot als ``base``: wit = mag beschilderd worden. Het resultaat heeft de maat
    van ``spec``; is die anders dan de plaat, dan wordt de plaat eerst geschaald (een echt model geeft ook zijn eigen maat
    terug). ``spec.ivory_zone`` is hier het rustige vlak dat de defecten ``busy_text_zone`` en ``low_contrast`` buiten het
    masker bederven. Dezelfde invoer geeft altijd hetzelfde beeld.

    ``ValueError`` als de plaat of het masker niet te lezen is, ze niet even groot zijn, het witte deel geen plek heeft
    voor het opschrift, of een defect op deze plaat niet kan voorkomen.
    """
    if not isinstance(spec, PaintSpec):
        raise TypeError("paint_on_base verwacht een PaintSpec.")
    canvas = _open_picture(base, "De vaste plaat")
    shape = _open_picture(mask, "Het masker")
    if shape.mode != "L":
        raise ValueError("Het masker moet een PNG in gewone grijstinten zijn.")
    if shape.size != canvas.size:
        raise ValueError("Het masker en de vaste plaat zijn niet even groot.")
    canvas = canvas.convert("RGB")
    size = (spec.width, spec.height)
    if canvas.size != size:
        canvas = canvas.resize(size, Image.Resampling.LANCZOS)
        shape = shape.resize(size, Image.Resampling.BILINEAR)
    white = shape.point([0] * 255 + [255])
    outside = shape.point([255] + [0] * 255)
    rng = random.Random(spec.seed)

    # niet precies: overal een kleine kleurverschuiving, en hier en daar een duidelijk ander hokje buiten het vlak
    shift = [rng.choice((-3, -2, -1, 1, 2, 3)) for _ in range(3)]
    canvas = canvas.point([min(255, max(0, value + change)) for change in shift for value in range(256)])
    cell = max(2, round(spec.height / 96))
    columns, rows = math.ceil(spec.width / cell), math.ceil(spec.height / cell)
    stray = Image.new("L", (columns, rows))
    stray.putdata([255 if rng.random() < _STRAY_SHARE else 0 for _ in range(columns * rows)])
    stray = stray.resize((columns * cell, rows * cell), Image.Resampling.NEAREST).crop((0, 0, *size))
    changed = canvas.point([value - _STRAY_CHANGE if value >= 128 else value + _STRAY_CHANGE for value in range(256)] * 3)
    canvas.paste(changed, (0, 0), ImageChops.darker(stray, outside))

    if spec.defect in ("busy_text_zone", "low_contrast"):
        zone = _zone_box(spec)
        zone_size = (zone[2] - zone[0], zone[3] - zone[1])
        spoiled = outside.crop(zone)
        if spoiled.getbbox() is None:
            raise ValueError(f"Defect '{spec.defect}' kan hier niet: het rustige vlak ligt helemaal in het masker.")
        layer = (_noise(*zone_size, max(4, round(spec.height / 40)), rng) if spec.defect == "busy_text_zone"
                 else Image.new("RGB", zone_size, LOW_CONTRAST_FILL))
        canvas.paste(layer, zone[:2], spoiled)

    if white.getbbox() is None:
        raise ValueError("Het masker heeft geen wit deel: er valt niets te schilderen, ook het opschrift MOCK niet.")
    crossing = _paint_over_the_edge(canvas, white, rng) if spec.defect == "paint_outside_mask" else None
    try:
        mark_block, items = _mark_on_base(spec, white, crossing)
    except ValueError:
        if crossing is None:
            raise
        mark_block, items = _mark_on_base(spec, white, None)  # een klein vlak: dan maar over het figuur heen
    free = _FreeSpots(white)
    free.take(mark_block)
    if crossing is not None:
        free.take(crossing)
    if not _paint_figures(canvas, free, rng) and crossing is None:
        _paint_figures(canvas, _FreeSpots(white), rng)  # een klein vlak: het figuur staat dan achter het opschrift
    if spec.defect == "letters":
        free = _FreeSpots(white)
        free.take(mark_block)
        _letters_on_base(canvas, free, rng)
    _paint_mark(canvas, items)
    return _png(canvas, spec)


def mock_size(aspect_ratio: str, image_size: str) -> tuple[int, int]:
    """De pixelmaat uit ``IMAGE_SIZES``; ``KeyError``-vrij: ``ValueError`` met een Nederlandse melding."""
    try:
        return IMAGE_SIZES[(aspect_ratio, image_size)]
    except KeyError:
        raise ValueError(f"Geen bekende pixelmaat voor {aspect_ratio} op {image_size} (spec 04 §2.3).") from None
