"""Hulpfuncties voor tests (geen fixtures)."""

from __future__ import annotations

import io

from PIL import Image


def png_bytes(color: str | tuple[int, int, int] = "red", size: tuple[int, int] = (64, 48)) -> bytes:
    """Een klein, geldig PNG-bestand in één kleur. Elke kleur geeft een ander bestand (andere hash)."""
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, "PNG")
    return buffer.getvalue()


def jpeg_bytes(color: str = "blue", size: tuple[int, int] = (80, 60)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, "JPEG")
    return buffer.getvalue()
