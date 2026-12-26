"""Illustraties klaarmaken voor de PDF: naar sRGB, het juiste stuk uitsnijden, als JPEG coderen.

De bronbestanden in de bestandsopslag worden nooit gewijzigd. Wat hier gebeurt, gebeurt op een
kopie in het geheugen:

- **sRGB**: de drukker verwacht sRGB. Een beeld met een ander kleurprofiel (of CMYK) wordt omgerekend;
- **uitsnijden**: van een illustratie over twee pagina's krijgt elke pagina precies zijn eigen deel,
  op hele pixels afgerond zodat de twee helften naadloos op elkaar aansluiten;
- **niet opblazen**: een beeld wordt nooit groter gemaakt dan het is. Het wordt alleen verkleind als
  het méér pixels heeft dan in druk zichtbaar is (boven ``max_dpi``); dat houdt het PDF-bestand klein.
  Het doel is dan het kleinste hele aantal pixels dat ``max_dpi`` haalt (``pixels_for``), dezelfde maat
  die de controle adviseert: een beeld van precies die maat wordt dus niet opnieuw bemonsterd.
"""

from __future__ import annotations

import io
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageCms, ImageOps

from ..core.errors import KinderboekError
from ..core.models import ImageRecord
from ..core.taxonomy import MASTER_TEMPLATE
from .layout import Page, artwork_region
from .printspec import pixels_for
from .typeset import Box, Color

JPEG_QUALITY_PRINT = 95
JPEG_QUALITY_PREVIEW = 82

_SRGB_PROFILE = ImageCms.createProfile("sRGB")

#: De soorten beeld die we betrouwbaar naar sRGB omzetten: zwart-wit, grijs, palet, RGB en CMYK,
#: met of zonder transparantie. Wat hier niet bij staat (grijswaarden van 16 bits per pixel) zou
#: zonder foutmelding als een volledig witte pagina in de PDF komen, en wordt daarom geweigerd.
SUPPORTED_MODES = frozenset({"1", "L", "LA", "P", "PA", "RGB", "RGBA", "CMYK"})

#: Wat Pillow kan melden bij een beschadigd of afgekapt bestand.
READ_ERRORS = (OSError, SyntaxError, ValueError, Image.DecompressionBombError)


class UnsupportedImage(ValueError):
    """Het bestand is leesbaar, maar heeft een soort pixels die we niet goed kunnen drukken."""


class ImageUnreadable(KinderboekError):
    """Een bronbestand kon bij het maken van de PDF niet worden ingelezen."""

    def __init__(self, image: ImageRecord) -> None:
        self.image = image
        name = f" ({image.original_filename})" if image.original_filename else ""
        super().__init__(
            f"Beeld {image.id}{name} kon niet worden ingelezen: het bestand is beschadigd of heeft een formaat dat "
            "niet gedrukt kan worden. Controleer de opslag bij Systeem en importeer het beeld zo nodig opnieuw."
        )


def source_notes(path: Path) -> tuple[str, ...]:
    """Bijzonderheden van een bronbestand die de mens moet weten vóór het drukken.

    Leest alleen de kop van het bestand, niet de pixels. Een onleesbaar bestand geeft een ``OSError``,
    een soort beeld dat we niet goed kunnen drukken een ``UnsupportedImage``.
    """
    notes: list[str] = []
    with Image.open(path) as image:
        if image.mode not in SUPPORTED_MODES:
            raise UnsupportedImage(image.mode)
        if _has_alpha(image):
            notes.append("Het beeld heeft doorzichtige delen; die worden wit in druk.")
        if image.mode == "CMYK":
            notes.append("Het beeld is CMYK en wordt omgerekend naar sRGB; kleuren kunnen iets verschuiven.")
        else:
            name = _profile_name(image.info.get("icc_profile"))
            if name and "srgb" not in name.lower():
                notes.append(f"Het beeld heeft kleurprofiel “{name}” en wordt omgerekend naar sRGB.")
    return tuple(notes)


def load_rgb(path: Path) -> Image.Image:
    """Open een beeld zoals je het ziet (EXIF-draaiing toegepast), als sRGB zonder transparantie."""
    with Image.open(path) as opened:
        if opened.mode not in SUPPORTED_MODES:
            raise UnsupportedImage(opened.mode)
        image = ImageOps.exif_transpose(opened)
        image.load()
    icc = image.info.get("icc_profile")
    if _has_alpha(image):
        rgba = image.convert("RGBA")
        flattened = Image.new("RGB", rgba.size, "white")
        flattened.paste(rgba, mask=rgba.getchannel("A"))
        image = flattened
    elif image.mode in ("P", "1"):
        image = image.convert("RGB")  # een palet eerst uitschrijven, anders kan het kleurprofiel niet worden toegepast
    name = _profile_name(icc)
    if icc and name and "srgb" not in name.lower() and image.mode in ("RGB", "CMYK", "L"):
        try:
            source = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            converted = ImageCms.profileToProfile(image, source, _SRGB_PROFILE, outputMode="RGB")
            if converted is not None:
                return converted
        except (ImageCms.PyCMSError, OSError, ValueError, TypeError):
            pass  # onbruikbaar profiel: val terug op de gewone omzetting hieronder
    return image if image.mode == "RGB" else image.convert("RGB")


def crop_to_jpeg(
    image: Image.Image,
    crop: tuple[float, float, float, float],
    visible: Box,
    *,
    max_dpi: float,
    quality: int,
) -> tuple[bytes, Box]:
    """Snij het deel ``crop`` (fracties 0..1) uit en codeer het als JPEG.

    Geeft de JPEG terug plus het vlak (in mm) dat die pixels precies beslaan. Dat vlak is hooguit
    een pixel groter dan ``visible``, omdat we op hele pixels afronden.
    """
    width, height = image.size
    left, top, right, bottom = crop[0] * width, crop[1] * height, crop[2] * width, crop[3] * height
    mm_per_px_x = visible.w / (right - left)
    mm_per_px_y = visible.h / (bottom - top)
    px_left, px_top = max(0, math.floor(left + 1e-6)), max(0, math.floor(top + 1e-6))
    px_right, px_bottom = min(width, math.ceil(right - 1e-6)), min(height, math.ceil(bottom - 1e-6))
    part = image.crop((px_left, px_top, px_right, px_bottom))
    box = Box(
        visible.x - (left - px_left) * mm_per_px_x,
        visible.y - (top - px_top) * mm_per_px_y,
        (px_right - px_left) * mm_per_px_x,
        (px_bottom - px_top) * mm_per_px_y,
    )

    target_width = pixels_for(box.w, max_dpi)
    if 0 < target_width < part.width:
        target_height = max(1, round(part.height * target_width / part.width))
        part = part.resize((target_width, target_height), Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    # subsampling=0: kleur op volle resolutie, zodat randen van lijnen en letters in het beeld scherp blijven.
    part.save(buffer, format="JPEG", quality=quality, subsampling=0, optimize=True)
    return buffer.getvalue(), box


def _has_alpha(image: Image.Image) -> bool:
    return image.mode in ("RGBA", "LA", "PA") or (image.mode == "P" and "transparency" in image.info)


def _profile_name(icc: bytes | None) -> str:
    if not icc:
        return ""
    try:
        return (ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc))) or "").strip()
    except (ImageCms.PyCMSError, OSError, ValueError, TypeError):
        return "onbekend"


# ----------------------------------------------------------------------------
# De geschilderde zone onder de tekst meten (zonder oordeel)
# ----------------------------------------------------------------------------

#: Op hoeveel beeldpunten (in de lengte) een zone hooguit wordt gemeten: een verkleinde kopie is snel en
#: ruim nauwkeurig genoeg voor een gemiddelde en een spreiding.
TONE_SAMPLE_PX = 200


@dataclass(frozen=True)
class Tone:
    """Hoe licht en hoe rustig een stuk van een illustratie is. Een meting, geen oordeel."""

    lightness: float  # gemiddelde lichtheid (CIE L*): 0 = zwart, 100 = wit
    variation: float  # spreiding van de lichtheid (standaardafwijking van L*): hoe kleiner, hoe rustiger
    luminance: float  # gemiddelde relatieve luminantie (0..1), waarmee de contrastverhouding wordt berekend


@dataclass(frozen=True)
class ZoneTone:
    """De meting van de geschilderde zone onder de verhaaltekst van één dubbele pagina volgens de Master."""

    scene_id: int
    page: int  # de pagina waarop de tekst staat
    text: Tone  # onder het tekstblok zelf
    frame: Tone  # onder het hele tekstvak (daar moet ook een langere tekst nog op passen)
    contrast: float  # contrastverhouding van de tekstkleur met de ondergrond onder het tekstblok (1 tot 21)


def measure_text_zones(pages: Sequence[Page], path_of: Callable[[ImageRecord], Path]) -> tuple[ZoneTone, ...]:
    """Meet per dubbele pagina volgens de Master hoe licht en rustig de illustratie onder de tekst is.

    Alleen getallen, geen oordeel en geen bevinding: welke waarde "licht en rustig genoeg" is, wordt
    afgesteld op de layoutmaster zodra die er is, en een beeld afkeuren hoort bij de visuele controle
    (VS05); zie ``docs/specs/03-beeld-qa-en-opmaak.md``, deel 11 punt 6. Gemeten wordt in het bronbeeld,
    precies onder de plek waar de tekst komt (``layout.artwork_region``, de uitsnede verrekend).

    Dit leest de beeldbestanden (elk één keer) en hoort daarom niet bij het opbouwen van het boek; roep
    het aan waar de meting getoond wordt, met ``path_of=backend.images.path``. Een beeld dat niet te
    lezen is, wordt overgeslagen: dat meldt de controle van het boek al.
    """
    loaded: dict[str, Image.Image | None] = {}
    measured: list[ZoneTone] = []
    for page in pages:
        if page.template != MASTER_TEMPLATE or not page.images:
            continue
        placed = page.images[0]
        for text in page.texts:
            if text.role != "story":
                continue
            block = text.box.intersect(text.frame) or text.box
            under_text, under_frame = artwork_region(placed, block), artwork_region(placed, text.frame)
            if under_text is None or under_frame is None:
                continue
            key = placed.image.sha256
            if key not in loaded:
                try:
                    loaded[key] = load_rgb(path_of(placed.image))
                except (UnsupportedImage, *READ_ERRORS):
                    loaded[key] = None
            image = loaded[key]
            if image is None:
                continue
            tone = region_tone(image, under_text)
            measured.append(
                ZoneTone(
                    scene_id=page.scene_id,
                    page=page.number,
                    text=tone,
                    frame=region_tone(image, under_frame),
                    contrast=contrast_ratio(relative_luminance(text.style.color), tone.luminance),
                )
            )
    return tuple(measured)


def share_beside_color(
    image: Image.Image, region: tuple[float, float, float, float], color: Color, distance: int
) -> float:
    """Welk deel (0..1) van dit stuk van een sRGB-beeld heeft een andere kleur dan ``color``?

    Een beeldpunt telt mee als een van zijn drie kanalen (0-255) meer dan ``distance`` afwijkt. Gemeten op elk beeldpunt
    van het beeld zelf, niet op een verkleinde kopie: een dunne lijn vervaagt daarin. ``region`` in fracties (links,
    boven, rechts, onder).
    """
    width, height = image.size
    left, top = min(int(region[0] * width), width - 1), min(int(region[1] * height), height - 1)
    right, bottom = max(left + 1, int(region[2] * width)), max(top + 1, int(region[3] * height))
    part = image.crop((left, top, min(right, width), min(bottom, height)))
    plain = Image.new("RGB", part.size, tuple(round(channel * 255) for channel in color))
    red, green, blue = ImageChops.difference(part, plain).split()
    counts = ImageChops.lighter(ImageChops.lighter(red, green), blue).histogram()
    return sum(counts[distance + 1 :]) / (part.width * part.height)


def region_tone(image: Image.Image, region: tuple[float, float, float, float]) -> Tone:
    """Hoe licht en rustig dit stuk van een sRGB-beeld is; ``region`` in fracties (links, boven, rechts, onder)."""
    width, height = image.size
    left, top, right, bottom = region
    box = (
        max(0, math.floor(left * width)),
        max(0, math.floor(top * height)),
        min(width, max(math.ceil(right * width), math.floor(left * width) + 1)),
        min(height, max(math.ceil(bottom * height), math.floor(top * height) + 1)),
    )
    part = image.crop(box)
    part.thumbnail((TONE_SAMPLE_PX, TONE_SAMPLE_PX), Image.Resampling.BOX)
    data = part.tobytes()
    luminances = [
        0.2126 * _LINEAR[data[index]] + 0.7152 * _LINEAR[data[index + 1]] + 0.0722 * _LINEAR[data[index + 2]]
        for index in range(0, len(data), 3)
    ]
    stars = [_lightness(value) for value in luminances]
    mean = sum(stars) / len(stars)
    spread = math.sqrt(sum((value - mean) ** 2 for value in stars) / len(stars))
    return Tone(lightness=round(mean, 1), variation=round(spread, 1), luminance=sum(luminances) / len(luminances))


def relative_luminance(color: Color) -> float:
    """De relatieve luminantie van een sRGB-kleur (kanalen 0..1), zoals de WCAG-formule die gebruikt."""
    red, green, blue = (_linear(channel) for channel in color)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first: float, second: float) -> float:
    """De contrastverhouding tussen twee luminanties (WCAG): 1 = geen verschil, 21 = zwart op wit."""
    high, low = max(first, second), min(first, second)
    return round((high + 0.05) / (low + 0.05), 2)


def _linear(channel: float) -> float:
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


#: Per waarde van een kanaal (0-255): de lineaire lichtsterkte.
_LINEAR = tuple(_linear(value / 255) for value in range(256))


def _lightness(luminance: float) -> float:
    """CIE L* bij een relatieve luminantie (0..1)."""
    edge = (6 / 29) ** 3
    scaled = luminance ** (1 / 3) if luminance > edge else luminance / (3 * (6 / 29) ** 2) + 4 / 29
    return 116 * scaled - 16
