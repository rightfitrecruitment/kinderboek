"""De weg van één plaat: vaste basis, schildervlak, terugplakken en natellen (Standaard V2 deel 3; ontwerp §17.6).

1. ``base_image`` maakt van een kamerplaat de vaste basis op maat. Zonder kamer is dat ``paper_plate``: effen papier.
2. ``build_mask`` maakt het masker: wit waar de AI mag schilderen, zwart waar alles blijft staan.
3. Het beeldmodel schildert. Dat gebeurt niet hier; deze module roept niets aan.
4. ``paste_back`` legt overal buiten het vlak de basis terug, slaat het resultaat op als PNG en telt in dat bestand hoeveel
   beeldpunten buiten het vlak nog anders zijn. Dat moeten er 0 zijn, anders stopt de plaat hier.

Zo kan een kamer nooit verspringen: buiten het vlak staan altijd de eigen beeldpunten van de kamerplaat.

Spelregels:

- **Een plaat is altijd 2 op 1** (1,99 tot 2,01) en wordt nooit vergroot.
- **Niets verandert stilletjes van kleur.** Een beeld met een ander kleurprofiel wordt netjes omgerekend naar sRGB; of een
  profiel anders is, wordt nagemeten, want op de naam kun je niet vertrouwen. Wat we niet betrouwbaar kunnen omzetten
  (drukkleuren, doorzichtige delen, 16 bits grijs, een kapot profiel), wordt geweigerd.
- **Een proefbeeld blijft een proefbeeld.** De PNG-tekstvelden die met ``mock`` beginnen, gaan bij elke stap mee.

Deze module kent geen project, geen database en geen aanbieder. Alles gaat met Pillow.
"""

from __future__ import annotations

import hashlib
import io
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from PIL import Image, ImageChops, ImageCms, ImageColor, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo

from ..core.errors import ValidationError
from ..services.painter import IMAGE_SIZES
from .fonts import FACES, FONT_DIR
from .rooms import NO_ROOM, QUIET_ZONE, RoomView, RoomZone, box_problem

#: De kleur van het papier (Standaard V2 deel 2).
#: INTEGRATIE: vervang deze waarde door ``taxonomy.V2_PAPER_COLOR`` (pakket V2-OPM); het is dezelfde kleur.
PAPER_COLOR = "#FDEBD4"
#: Zo breed is de zachte rand van het schildervlak, als deel van de hoogte van de plaat (in druk ruim 3 mm).
SOFT_EDGE = 0.015
#: Vanaf zo'n verschil (grootste van de drie kleuren, 0-255) telt een beeldpunt als ‘door het model veranderd’. Kleinere
#: verschillen zijn ruis van het model.
MODEL_CHANGE = 24

#: De verhouding van een kamerplaat, en hoe ver een geschilderd beeld daarvan af mag wijken (deel van 2:1).
_RATIO = (1.99, 2.01)
_PAINTED_TOLERANCE = 0.02
#: Een groter beeld lezen we niet in (beeldpunten). Een kamerplaat op 4K heeft er 7 miljoen.
_MAX_PIXELS = 89_000_000
#: Alleen deze soorten bestanden gaan open, net als in de bestandsopslag. Bij JPEG hoort ook ``MPO``, van sommige telefoons.
_FORMATS = ("PNG", "JPEG", "WEBP")
#: Beeldsoorten die zonder kleurverlies naar RGB gaan. ``I;16`` (16 bits grijs) hoort er expres niet bij: die zou wit worden.
_PLAIN_MODES = frozenset({"1", "L", "LA", "P", "PA", "RGB", "RGBA"})
_READ_ERRORS = (OSError, SyntaxError, ValueError, EOFError, Image.DecompressionBombError, Image.DecompressionBombWarning)
_SRGB = ImageCms.createProfile("sRGB")
#: Hoe een camera een beeld gedraaid kan opslaan (EXIF-veld 274) en hoe je dat rechtzet.
_TURNED = 274
_TURNS = {
    2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180, 4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE, 6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
}

Size = tuple[int, int]
Box = tuple[int, int, int, int]
ExactBox = tuple[Fraction, Fraction, Fraction, Fraction]


def plate_size(image_size: str) -> tuple[int, int]:
    """De maat van een plaat in beeldpunten: ``IMAGE_SIZES[("2:1", image_size)]``, dus voor ``1K``, ``2K`` of ``4K``."""
    sizes = {size: pixels for (ratio, size), pixels in IMAGE_SIZES.items() if ratio == "2:1"}
    if not isinstance(image_size, str) or image_size not in sizes:
        raise ValidationError(f"Deze maat van een plaat bestaat niet. Kies uit: {', '.join(sizes)}.")
    return sizes[image_size]


# ----------------------------------------------------------------------------
# De basis
# ----------------------------------------------------------------------------


def base_image(plate: bytes, size: tuple[int, int]) -> bytes:
    """Maak van een kamerplaat de vaste basis: een PNG in sRGB van precies ``size``. Dezelfde plaat geeft dezelfde bytes.

    De plaat moet minstens zo groot zijn als ``size`` en 2 op 1 (1,99 tot 2,01). Er wordt niets bijgesneden: een verschil van
    hooguit een half procent gaat op in het verkleinen. ``ValidationError`` als de plaat niet past, of als het bestand niet
    goed te lezen is.
    """
    size = _checked_size(size)
    picture, notes = _open_picture(plate, "De kamerplaat")
    _check_plate_ratio(picture.size, "De kamerplaat")
    if picture.width < size[0] or picture.height < size[1]:
        raise ValidationError(
            f"De kamerplaat is te klein: {_pixels(picture.size)}. Nodig is minstens {_pixels(size)}. "
            "Een plaat wordt nooit vergroot."
        )
    return _png(_shrunk(picture, size), notes)


def paper_plate(size: tuple[int, int]) -> bytes:
    """Effen papier: de basis van een plaat zonder kamer, en van het gezinsportret."""
    return _png(Image.new("RGB", _checked_size(size), PAPER_COLOR), {})


# ----------------------------------------------------------------------------
# Het schildervlak
# ----------------------------------------------------------------------------


def build_mask(zones: Sequence[RoomZone], size: tuple[int, int]) -> bytes:
    """Het masker voor deze vlakken samen: een PNG in grijstinten, wit = mag beschilderd worden.

    - Buiten de vlakken is het masker precies zwart (0). Een beeldpunt dat maar half in een vlak valt, telt als erbuiten.
    - De zachte rand (``SOFT_EDGE``) ligt helemaal **binnen** de vlakken. Waar twee vlakken elkaar raken of overlappen,
      is geen rand: samen zijn ze één vlak.
    - Geweigerd worden: geen enkel vlak, een vlak in de lege zone links (30 %) of buiten de plaat, en een vlak dat zo smal
      is dat er binnen de zachte rand geen wit overblijft.
    """
    width, height = _checked_size(size)
    if isinstance(zones, RoomZone) or not isinstance(zones, Sequence) or any(not isinstance(z, RoomZone) for z in zones):
        raise ValidationError("Geef de vlakken van het masker als een lijst met vlakken (RoomZone).")
    if not zones:
        raise ValidationError("Een masker heeft minstens één vlak nodig. Zonder vlak kan de AI niets schilderen.")
    boxes = []
    for number, zone in enumerate(zones, start=1):
        problem = box_problem(zone.box)
        if not problem and zone.box[0] < QUIET_ZONE:
            problem = f"het vlak begint in de lege zone links; daar komt de tekst (de eerste {QUIET_ZONE:.0%} van de plaat)"
        if problem:
            raise ValidationError(f"Vlak {number} van het masker klopt niet: {problem}.")
        boxes.append(_exact(zone.box))

    edge = max(1, round(SOFT_EDGE * height))
    mask = Image.new("L", (width, height), 0)
    for rectangle in _largest_rectangles(boxes):
        box = _whole_pixels(rectangle, (width, height))
        if box is None:
            continue
        # één rechthoek met een rand die per beeldpunt lichter wordt; van alle rechthoeken samen telt de lichtste
        layer = Image.new("L", (box[2] - box[0], box[3] - box[1]))
        for step in range(edge + 1):
            if 2 * step < min(layer.size):
                layer.paste(round(255 * (step + 1) / (edge + 1)), (step, step, layer.width - step, layer.height - step))
        mask.paste(ImageChops.lighter(mask.crop(box), layer), box[:2])
    for number, box in enumerate(boxes, start=1):
        inside = _whole_pixels(box, (width, height))
        if inside is None or mask.crop(inside).getextrema()[1] != 255:
            raise ValidationError(
                f"Vlak {number} van het masker is te smal: binnen de zachte rand blijft er geen plek over om te schilderen."
            )
    return _png(mask, {})


def _exact(box: Sequence[float]) -> ExactBox:
    """De zijden van een vlak als breuk: 0,31 is precies 31/100 en 0,1 + 0,2 is precies 3/10.

    Met kommagetallen kan een zijde net naast een beeldpunt vallen. Met breuken sluiten twee vlakken die elkaar raken
    altijd aan, en telt een beeldpunt dat er precies in past ook mee.
    """
    return tuple(Fraction(side).limit_denominator(10**9) for side in box)


def _whole_pixels(box: ExactBox, size: Size) -> Box | None:
    """De beeldpunten die helemaal binnen ``box`` vallen; ``None`` als dat er geen zijn."""
    left, top = (math.ceil(side * length) for side, length in zip(box[:2], size, strict=True))
    right, bottom = (math.floor(side * length) for side, length in zip(box[2:], size, strict=True))
    return (left, top, right, bottom) if left < right and top < bottom else None


def _largest_rectangles(boxes: Sequence[ExactBox]) -> list[ExactBox]:
    """Alle rechthoeken die binnen de vlakken samen passen en in geen enkele richting groter kunnen.

    Elk blokje dat helemaal in het geheel ligt, ligt ook helemaal in zo'n rechthoek. Daarom geeft de lichtste waarde van al
    die rechthoeken precies de afstand tot de rand van het geheel, zonder naad waar twee vlakken elkaar raken.
    """
    across = sorted({side for box in boxes for side in (box[0], box[2])})
    down = sorted({side for box in boxes for side in (box[1], box[3])})
    filled = [
        [any(box[0] <= left and right <= box[2] and box[1] <= top and bottom <= box[3] for box in boxes)
         for left, right in zip(across, across[1:], strict=False)]
        for top, bottom in zip(down, down[1:], strict=False)
    ]
    found = []
    for first in range(len(filled)):
        open_columns = [True] * (len(across) - 1)
        for last in range(first, len(filled)):
            open_columns = [is_open and cell for is_open, cell in zip(open_columns, filled[last], strict=True)]
            start = None
            for column, is_open in enumerate([*open_columns, False]):
                if is_open and start is None:
                    start = column
                elif not is_open and start is not None:
                    higher = first > 0 and all(filled[first - 1][start:column])
                    lower = last + 1 < len(filled) and all(filled[last + 1][start:column])
                    if not higher and not lower:
                        found.append((across[start], down[first], across[column], down[last + 1]))
                    start = None
    return found


# ----------------------------------------------------------------------------
# Terugplakken en natellen
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class PasteReport:
    """Het resultaat van het terugplakken, met wat er geteld is."""

    png: bytes
    sha256: str
    width: int
    height: int
    changed_outside: int  # geteld in png, na het terugplakken; hoort 0 te zijn
    model_changed_outside: float  # deel van de pixels buiten het vlak dat het model zelf veranderde (0..1)
    painted_size: tuple[int, int]  # de maat die het model gaf, vóór bijsnijden en verkleinen


def paste_back(base: bytes, painted: bytes, mask: bytes) -> PasteReport:
    """Leg overal buiten het schildervlak de vaste basis terug en tel het resultaat na.

    ``base`` is de vaste basis (``base_image``, ``paper_plate`` of ``proof_plate``), ``mask`` het masker dat erbij hoort
    (``build_mask``) en ``painted`` wat het beeldmodel teruggaf. Het resultaat is precies zo groot als de basis:

    - waar het masker wit is, staat het geschilderde beeld; waar het zwart is, de basis; in de zachte rand een mengsel;
    - een geschilderd beeld dat groter is, wordt verkleind. De laatste beeldpunten die niet in de verhouding passen, gaan er
      links en rechts of boven en onder even veel af;
    - geweigerd wordt een geschilderd beeld dat meer dan 2 % van 2 op 1 afwijkt (bijsnijden is het werk van de koppeling met
      het model) of kleiner is dan de basis: er wordt nooit vergroot.

    Daarna telt de code in de **opgeslagen** bytes. Is er buiten het vlak ook maar één beeldpunt anders dan in de basis, dan
    volgt een ``ValidationError`` en gaat de plaat niet door (Standaard V2 deel 3, stap 6).

    ``model_changed_outside`` zegt hoeveel het model zelf buiten het vlak had veranderd (verschil groter dan
    ``MODEL_CHANGE``). Is dat veel, dan liep er waarschijnlijk iemand over de rand en staat er nu een afgesneden figuur.
    """
    ground, ground_notes = _open_picture(base, "De vaste basis")
    _check_plate_ratio(ground.size, "De vaste basis")
    zone = _open_mask(mask, ground.size)
    picture, picture_notes = _open_picture(painted, "Het geschilderde beeld")
    painted_size = picture.size
    if abs(picture.width / picture.height / 2 - 1) > _PAINTED_TOLERANCE:
        raise ValidationError(
            f"Het geschilderde beeld is niet 2 op 1: {_pixels(painted_size)}. "
            "De koppeling met het beeldmodel hoort het eerst bij te snijden; uitrekken doen we nooit."
        )
    if picture.width < ground.width or picture.height < ground.height:
        raise ValidationError(
            f"Het geschilderde beeld is te klein: {_pixels(painted_size)}, en de basis is {_pixels(ground.size)}. "
            "Een beeld wordt nooit vergroot."
        )
    picture = _shrunk(_cropped(picture, ground.size), ground.size)
    outside = zone.point([255] + [0] * 255)

    png = _png(Image.composite(picture, ground, zone), {**ground_notes, **picture_notes})
    changed = _count_changed(ground, _open_picture(png, "Het resultaat")[0], outside)
    if changed:
        raise ValidationError(
            f"Na het terugplakken zijn buiten het vlak nog {changed} beeldpunten anders dan in de vaste basis. "
            "Dat moeten er 0 zijn. Deze plaat gaat niet door."
        )
    total = outside.histogram()[255]
    by_model = sum(_differences(ground, picture, outside)[MODEL_CHANGE + 1:])
    return PasteReport(
        png=png,
        sha256=hashlib.sha256(png).hexdigest(),
        width=ground.width,
        height=ground.height,
        changed_outside=changed,
        model_changed_outside=by_model / total if total else 0.0,
        painted_size=painted_size,
    )


def count_changed_outside(base: bytes, result: bytes, mask: bytes) -> int:
    """Hoeveel beeldpunten buiten het vlak (masker precies zwart) verschillen tussen de basis en het resultaat?

    Elk verschil telt, ook van één stapje in één kleur. ``ValidationError`` als de drie beelden niet even groot zijn.
    """
    ground, _ = _open_picture(base, "De vaste basis")
    picture, _ = _open_picture(result, "Het resultaat")
    if picture.size != ground.size:
        raise ValidationError(
            f"Het resultaat ({_pixels(picture.size)}) en de basis ({_pixels(ground.size)}) zijn niet even groot."
        )
    return _count_changed(ground, picture, _open_mask(mask, ground.size).point([255] + [0] * 255))


def _differences(first: Image.Image, second: Image.Image, where: Image.Image) -> list[int]:
    """Per verschil (0-255, het grootste van de drie kleuren) het aantal beeldpunten; ``where`` is 255 waar het telt."""
    red, green, blue = ImageChops.difference(first, second).split()
    largest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    return ImageChops.darker(largest, where).histogram()


def _count_changed(ground: Image.Image, picture: Image.Image, outside: Image.Image) -> int:
    return sum(_differences(ground, picture, outside)[1:])


# ----------------------------------------------------------------------------
# De proefkamer
# ----------------------------------------------------------------------------

#: Per kamer de kleur van de wand (of lucht) en van de vloer (of het gras) in een proefkamer.
_PROOF_COLORS = {
    "living_room": ("#DDE3D2", "#CBA276"),
    "kitchen": ("#F1E2BC", "#C39A6E"),
    "child_room": ("#D8E0EA", "#CDAC83"),
    "hall_nursery": ("#EBDDD4", "#BE9468"),
    "garden": ("#D2E7F0", "#A3C48E"),
}
_PROOF_OTHER = ("#DEDEDE", "#BEBEBE")
_PROOF_INK = "#4A3A2E"
_PROOF_WORD = "PROEFKAMER"
#: De vouw (delen van de breedte) en de afstand tot de rand waar het opschrift buiten blijft.
_FOLD = (0.46, 0.54)
_MARGIN = 0.03
#: Kleiner dan dit (hoogte van de letters in beeldpunten) is het opschrift niet te lezen.
_MIN_TEXT = 10


def proof_plate(view: RoomView, size: tuple[int, int]) -> bytes:
    """Een proefkamer: een simpele tekening in plaats van een echte kamerplaat, alleen voor mock.

    Je ziet een wand en een vloer, met stippellijnen om de vlakken waar iemand mag staan en om de vaste plekken, en het woord
    PROEFKAMER met de naam van de kijkhoek. Dat opschrift staat buiten elk vlak als daar plek voor is: dan blijft het na het
    schilderen altijd staan. De linker 30 % is precies de kleur van het papier. De PNG-tekstvelden zeggen ook dat het een
    proefbeeld is (``mock`` = "1" en ``mock-plate`` = de sleutel van de kamerplaat). Zonder kamer blijft het bij papier met
    het opschrift; de echte basis zonder kamer is ``paper_plate``.
    """
    width, height = _checked_size(size)
    if not isinstance(view, RoomView):
        raise ValidationError("Een proefkamer hoort bij een kijkhoek uit de standaard met de kamers (RoomView).")
    if any(not isinstance(text, str) or not text.strip() or not text.isprintable() for text in (view.plate_key, view.label)):
        raise ValidationError("De sleutel of de naam van deze kijkhoek is leeg of bevat tekens die niet te bewaren zijn.")
    marked = (*view.paint_zones, *view.spots)
    if any(box_problem(zone.box) or zone.box[0] < QUIET_ZONE for zone in marked):
        raise ValidationError("De vlakken van deze kijkhoek liggen niet goed op de plaat.")
    boxes = [_whole_pixels(_exact(zone.box), (width, height)) for zone in marked]
    picture = Image.new("RGB", (width, height), PAPER_COLOR)
    if view.room != NO_ROOM:
        _draw_room(picture, view, [box for box in boxes if box], len(view.paint_zones))
    _draw_caption(picture, view.label, [box for box in boxes if box])
    return _png(picture, {"mock": "1", "mock-plate": view.plate_key})


def _draw_room(picture: Image.Image, view: RoomView, boxes: Sequence[Box], paint_zones: int) -> None:
    """Wand, vloer en stippellijnen, rechts van de lege zone, met een zachte overgang naar het papier."""
    width, height = picture.size
    wall, floor = (ImageColor.getrgb(color) for color in _PROOF_COLORS.get(view.room, _PROOF_OTHER))
    if view.light == "evening":
        wall, floor = (tuple(round(part * share) for part, share in zip(color, (0.62, 0.60, 0.72), strict=True))
                       for color in (wall, floor))
    room = Image.new("RGB", (width, height), wall)
    draw = ImageDraw.Draw(room)
    line = max(1, round(height / 400))
    horizon = round((0.52 if view.distance == "far" else 0.36) * height)
    draw.rectangle((0, horizon, width, height), fill=floor)
    board = tuple(round(part * 0.86) for part in floor)
    spread = 14 if view.distance == "far" else 7
    for number in range(-spread, 2 * spread):  # planken die naar de kijker toe lopen
        top = width * (0.62 + (number - spread / 2) * 0.55 / spread)
        bottom = width * (0.62 + (number - spread / 2) * 1.5 / spread)
        draw.line((round(top), horizon, round(bottom), height), fill=board, width=line)
    draw.rectangle((0, horizon - 2 * line, width, horizon), fill=board)
    for number, box in enumerate(boxes):
        _dashed(draw, box, _PROOF_INK if number < paint_zones else "#B4552D", line)
    left = math.ceil(QUIET_ZONE * width)
    fade = Image.new("L", (width, height), 255)
    fade.paste(0, (0, 0, left, height))
    band = max(1, round(0.05 * width))
    ramp = Image.linear_gradient("L").transpose(Image.Transpose.ROTATE_90).resize((band, height))
    fade.paste(ramp, (left, 0))
    picture.paste(room, (0, 0), fade)


def _dashed(draw: ImageDraw.ImageDraw, box: Box, color: str, line: int) -> None:
    left, top, right, bottom = box
    dash = 7 * line
    for x in range(left, right, 2 * dash):
        end = min(x + dash, right) - 1
        draw.rectangle((x, top, end, top + line - 1), fill=color)
        draw.rectangle((x, bottom - line, end, bottom - 1), fill=color)
    for y in range(top, bottom, 2 * dash):
        end = min(y + dash, bottom) - 1
        draw.rectangle((left, y, left + line - 1, end), fill=color)
        draw.rectangle((right - line, y, right - 1, end), fill=color)


def _draw_caption(picture: Image.Image, label: str, zones: Sequence[Box]) -> None:
    """PROEFKAMER met de naam van de kijkhoek, buiten de lege zone, de vouw en de rand, en liefst buiten elk vlak."""
    width, height = picture.size
    never = [
        (0, 0, math.ceil(QUIET_ZONE * width), height),
        (math.floor(_FOLD[0] * width), 0, math.ceil(_FOLD[1] * width), height),
    ]
    for taken in ([*never, *zones], never):  # past het nergens buiten de vlakken, dan mag het er overheen
        size = max(_MIN_TEXT, round(0.05 * height))
        while size >= _MIN_TEXT:
            for lines in (1, 2, 3):
                small = max(_MIN_TEXT, round(size * 0.62))
                texts = [(_PROOF_WORD, _font("bold", size))]
                texts += [(text, _font("regular", small)) for text in _wrap(label, lines)]
                boxes = [font.getbbox(text) for text, font in texts]
                pad = max(2, round(size * 0.35))
                gap = max(1, round(size * 0.25))
                block = (max(box[2] - box[0] for box in boxes) + 2 * pad,
                         sum(box[3] - box[1] for box in boxes) + gap * (len(boxes) - 1) + 2 * pad)
                spot = _free_spot((width, height), block, taken)
                if spot is not None:
                    _write(picture, spot, block, texts, boxes, pad, gap)
                    return
            size -= max(1, size // 12)
    raise ValidationError("Deze maat is te klein: het woord PROEFKAMER is dan niet meer te lezen.")


def _write(picture: Image.Image, spot: Size, block: Size, texts, boxes, pad: int, gap: int) -> None:
    draw = ImageDraw.Draw(picture)
    x, y = spot
    draw.rectangle((x, y, x + block[0] - 1, y + block[1] - 1), fill="#FFFFFF", outline=_PROOF_INK,
                   width=max(1, pad // 5))
    y += pad
    for (text, font), box in zip(texts, boxes, strict=True):
        draw.text((x + (block[0] - (box[2] - box[0])) // 2 - box[0], y - box[1]), text, font=font, fill=_PROOF_INK)
        y += box[3] - box[1] + gap


def _free_spot(size: Size, block: Size, taken: Sequence[Box]) -> Size | None:
    """De hoogste plek, en dan zo ver mogelijk naar rechts, waar dit blok niets raakt en ver genoeg van de rand blijft."""
    width, height = size
    margin_x, margin_y = math.ceil(_MARGIN * width), math.ceil(_MARGIN * height)
    step = max(1, height // 100)
    for y in range(margin_y, height - margin_y - block[1] + 1, step):
        for x in range(width - margin_x - block[0], margin_x - 1, -step):
            box = (x, y, x + block[0], y + block[1])
            if not any(box[0] < o[2] and o[0] < box[2] and box[1] < o[3] and o[1] < box[3] for o in taken):
                return (x, y)
    return None


def _font(style: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / FACES[style].filename), size)


def _wrap(text: str, lines: int) -> list[str]:
    """``text`` over hooguit dit aantal regels, zo gelijk mogelijk verdeeld."""
    words = text.split()
    target = math.ceil(len(text) / lines)
    found: list[str] = []
    for word in words:
        if found and len(found[-1]) + 1 + len(word) <= max(target, max(map(len, words))):
            found[-1] += f" {word}"
        else:
            found.append(word)
    return found


# ----------------------------------------------------------------------------
# Lezen en opslaan
# ----------------------------------------------------------------------------


def _checked_size(size: Any) -> Size:
    if (
        not isinstance(size, (list, tuple))
        or len(size) != 2
        or any(isinstance(side, bool) or not isinstance(side, int) or side < 1 for side in size)
    ):
        raise ValidationError("De maat van een plaat is een breedte en een hoogte in hele beeldpunten.")
    width, height = size
    if width * height > _MAX_PIXELS:
        raise ValidationError("Deze maat van een plaat is te groot.")
    _check_plate_ratio((width, height), "De gevraagde maat")
    return (width, height)


def _check_plate_ratio(size: Size, what: str) -> None:
    if not _RATIO[0] <= size[0] / size[1] <= _RATIO[1]:
        raise ValidationError(f"{what} is niet 2 op 1: {_pixels(size)}. Een plaat wordt nooit uitgerekt of bijgesneden.")


def _pixels(size: Size) -> str:
    return f"{size[0]} x {size[1]} beeldpunten"


def _open_file(data: Any, what: str) -> Image.Image:
    """Open een beeldbestand en lees alleen de kop; ``ValidationError`` als dat niet kan of als het veel te groot is."""
    if not isinstance(data, (bytes, bytearray, memoryview)) or not len(data):
        raise ValidationError(f"{what} ontbreekt: er zijn geen gegevens.")
    limit = Image.MAX_IMAGE_PIXELS
    try:
        opened = Image.open(io.BytesIO(bytes(data)), formats=_FORMATS)
    except _READ_ERRORS:
        raise ValidationError(
            f"{what} is niet te lezen: het bestand is beschadigd, veel te groot of geen PNG, JPEG of WebP."
        ) from None
    if opened.width * opened.height > min(_MAX_PIXELS, limit or _MAX_PIXELS):
        raise ValidationError(f"{what} is veel te groot om te openen: {_pixels(opened.size)}.")
    return opened


def _open_picture(data: Any, what: str) -> tuple[Image.Image, dict[str, str]]:
    """Een beeld zoals je het ziet, als RGB in sRGB, met zijn ``mock``-tekstvelden.

    Een draaiing uit de camera (EXIF) wordt toegepast. Kan de kleur niet betrouwbaar mee, dan wordt het beeld geweigerd.
    """
    image = _open_file(data, what)
    if image.mode == "CMYK":
        raise ValidationError(f"{what} staat in drukkleuren (CMYK). Sla het op als RGB, dan verandert er geen kleur.")
    if image.mode not in _PLAIN_MODES:
        raise ValidationError(f"{what} heeft een soort kleuren die hier niet kan. Sla het op als gewoon RGB-beeld (8 bits).")
    try:
        # niet met ImageOps.exif_transpose: dat schrijft het hele EXIF-blok opnieuw en loopt vast als dat niet helemaal klopt
        turn = _TURNS.get(image.getexif().get(_TURNED))
        image.load()
        if turn is not None:
            image = image.transpose(turn)
        see_through = image.mode in ("LA", "PA", "RGBA") or "transparency" in image.info
        if see_through and image.convert("RGBA").getchannel("A").getextrema()[0] < 255:
            raise ValidationError(f"{what} heeft doorzichtige delen. Sla het op zonder doorzichtige delen.")
        notes = {
            str(key): str(value) for key, value in image.info.items()
            if isinstance(key, str) and key.startswith("mock") and isinstance(value, str)
        }
        return _to_srgb(image, what), notes
    except _READ_ERRORS:
        raise ValidationError(f"{what} is niet te lezen: het bestand is beschadigd.") from None


def _to_srgb(image: Image.Image, what: str) -> Image.Image:
    """Naar gewoon RGB. Zonder profiel, of met een profiel dat hetzelfde doet als sRGB, blijven de kleuren precies gelijk."""
    icc = image.info.get("icc_profile")
    grey = image.mode in ("1", "L", "LA")
    plain = image.convert("L" if grey and icc else "RGB")
    if icc:
        try:
            profile = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            transform = ImageCms.buildTransform(profile, _SRGB, plain.mode, "RGB")
            if _changes_color(transform, plain.mode):
                plain = ImageCms.applyTransform(plain, transform)
        except (ImageCms.PyCMSError, OSError, ValueError, TypeError):
            raise ValidationError(
                f"{what} heeft een kleurprofiel dat niet past of niet te lezen is. Sla het op als sRGB."
            ) from None
    clean = plain.convert("RGB")
    clean.info = {}
    return clean


def _changes_color(transform: ImageCms.ImageCmsTransform, mode: str) -> bool:
    """Geeft dit kleurprofiel andere kleuren dan sRGB? Nagemeten met alle grijzen, of met 729 kleuren.

    Twee stapjes verschil is afronding: dan blijven de kleuren zoals ze zijn.
    """
    if mode == "L":
        sample = Image.linear_gradient("L")
    else:
        steps = [round(255 * step / 8) for step in range(9)]
        sample = Image.new("RGB", (81, 9))
        sample.putdata([(red, green, blue) for red in steps for green in steps for blue in steps])
    difference = ImageChops.difference(sample.convert("RGB"), ImageCms.applyTransform(sample, transform))
    return max(high for _, high in difference.getextrema()) > 2


def _open_mask(data: Any, size: Size) -> Image.Image:
    mask = _open_file(data, "Het masker")
    if mask.format != "PNG" or mask.mode != "L" or "transparency" in mask.info:
        raise ValidationError("Het masker moet een PNG in gewone grijstinten zijn (8 bits, niets doorzichtig).")
    if mask.size != size:
        raise ValidationError(f"Het masker ({_pixels(mask.size)}) en de basis ({_pixels(size)}) zijn niet even groot.")
    try:
        mask.load()
    except _READ_ERRORS:
        raise ValidationError("Het masker is niet te lezen: het bestand is beschadigd.") from None
    return mask


def _cropped(picture: Image.Image, size: Size) -> Image.Image:
    """Het grootste stuk uit het midden met de verhouding van ``size``."""
    width = min(picture.width, round(picture.height * size[0] / size[1]))
    height = min(picture.height, round(picture.width * size[1] / size[0]))
    if (width, height) == picture.size:
        return picture
    left, top = (picture.width - width) // 2, (picture.height - height) // 2
    return picture.crop((left, top, left + width, top + height))


def _shrunk(picture: Image.Image, size: Size) -> Image.Image:
    return picture if picture.size == size else picture.resize(size, Image.Resampling.LANCZOS)


def _png(picture: Image.Image, notes: Mapping[str, str] | Iterable[tuple[str, str]]) -> bytes:
    info = PngInfo()
    if picture.mode == "RGB":
        info.add(b"sRGB", b"\x00")  # de kleuren zijn sRGB
    for key, value in dict(notes).items():
        info.add_text(key, value)
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG", pnginfo=info, compress_level=6)
    return buffer.getvalue()
