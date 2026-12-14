"""Illustraties klaarmaken voor de PDF: naar sRGB, het juiste stuk uitsnijden, als JPEG coderen.

De bronbestanden in de bestandsopslag worden nooit gewijzigd. Wat hier gebeurt, gebeurt op een
kopie in het geheugen:

- **sRGB**: de drukker verwacht sRGB. Een beeld met een ander kleurprofiel (of CMYK) wordt omgerekend;
- **uitsnijden**: van een illustratie over twee pagina's krijgt elke pagina precies zijn eigen deel,
  op hele pixels afgerond zodat de twee helften naadloos op elkaar aansluiten;
- **niet opblazen**: een beeld wordt nooit groter gemaakt dan het is. Het wordt alleen verkleind als
  het méér pixels heeft dan in druk zichtbaar is (boven ``max_dpi``); dat houdt het PDF-bestand klein.
"""

from __future__ import annotations

import io
import math
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

from .typeset import Box

JPEG_QUALITY_PRINT = 95
JPEG_QUALITY_PREVIEW = 82

_SRGB_PROFILE = ImageCms.createProfile("sRGB")


def source_notes(path: Path) -> tuple[str, ...]:
    """Bijzonderheden van een bronbestand die de mens moet weten vóór het drukken.

    Leest alleen de kop van het bestand, niet de pixels. Een onleesbaar bestand geeft een ``OSError``.
    """
    notes: list[str] = []
    with Image.open(path) as image:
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
        image = ImageOps.exif_transpose(opened)
        image.load()
    icc = image.info.get("icc_profile")
    if _has_alpha(image):
        rgba = image.convert("RGBA")
        flattened = Image.new("RGB", rgba.size, "white")
        flattened.paste(rgba, mask=rgba.getchannel("A"))
        image = flattened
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

    target_width = round(box.w / 25.4 * max_dpi)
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
