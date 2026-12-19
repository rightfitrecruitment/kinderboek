"""De preview: PDF-pagina's omzetten naar plaatjes en die als boek naast elkaar leggen.

De preview wordt gemaakt van **dezelfde PDF-code** als de definitieve export (alleen met
verkleinde beelden). Wat je in de preview ziet, is dus wat er in de PDF staat.

Twee weergaven:

- *als boek*: elke pagina afgesneden op de snijlijn, linker- en rechterpagina tegen elkaar aan,
  zoals het gebonden boek eruit gaat zien;
- *als drukbestand*: de volledige PDF-pagina's inclusief afloop, met hulplijnen voor de snijlijn
  (rood), de veilige zone voor tekst (groen), het tekstvak van de Master-indeling (oranje) en de
  vouwen van het omslag (blauw). De hulplijnen staan alleen in de preview, nooit in de PDF.
"""

from __future__ import annotations

import threading
from collections.abc import Sequence
from dataclasses import dataclass

import pypdfium2 as pdfium
from PIL import Image, ImageDraw

from .layout import Page
from .typeset import Box

PREVIEW_DPI = 80.0

TRIM_COLOR = (229, 72, 77)
SAFE_COLOR = (46, 158, 91)
FOLD_COLOR = (59, 111, 217)
TEXT_ZONE_COLOR = (224, 138, 30)
_EMPTY_HALF = (236, 236, 236)  # waar bij pagina 1 en de laatste pagina geen bladzijde tegenover ligt
_GUTTER_LINE = (205, 205, 205)

# PDFium kan niet door meerdere threads tegelijk worden gebruikt; Streamlit werkt met threads.
_pdfium_lock = threading.Lock()


@dataclass(frozen=True)
class PreviewItem:
    label: str
    pages: tuple[int, ...]  # paginanummers in dit plaatje; 0 = het omslag
    image: Image.Image


def rasterize(pdf_bytes: bytes, dpi: float = PREVIEW_DPI) -> list[Image.Image]:
    """Zet elke pagina van een PDF om in een plaatje."""
    with _pdfium_lock:
        document = pdfium.PdfDocument(pdf_bytes)
        try:
            images: list[Image.Image] = []
            for index in range(len(document)):
                page = document[index]
                try:
                    bitmap = page.render(scale=dpi / 72.0)
                    images.append(bitmap.to_pil().convert("RGB"))
                    bitmap.close()
                finally:
                    page.close()
            return images
        finally:
            document.close()


def book_view(pages: Sequence[Page], rasters: Sequence[Image.Image], *, guides: bool = False) -> list[PreviewItem]:
    """Leg de pagina's van het binnenwerk als dubbele pagina's naast elkaar."""
    prepared = [_prepare(page, raster, guides=guides) for page, raster in zip(pages, rasters, strict=True)]
    items: list[PreviewItem] = []
    index = 0
    while index < len(pages):
        page = pages[index]
        if page.side == "right":  # pagina 1, of een rechterpagina zonder linkerbuur
            left, right, numbers = None, prepared[index], (page.number,)
            index += 1
        elif index + 1 < len(pages) and pages[index + 1].side == "right":
            left, right, numbers = prepared[index], prepared[index + 1], (page.number, pages[index + 1].number)
            index += 2
        else:  # de laatste pagina ligt links, tegenover het schutblad
            left, right, numbers = prepared[index], None, (page.number,)
            index += 1
        label = f"Pagina {numbers[0]}" if len(numbers) == 1 else f"Pagina {numbers[0]}–{numbers[1]}"
        items.append(PreviewItem(label, numbers, _join(left, right, gap=6 if guides else 0)))
    return items


def cover_view(cover: Page, raster: Image.Image, *, guides: bool = False) -> PreviewItem:
    """Het omslag: zoals je het boek van buiten ziet, of het volledige drukbestand met hulplijnen."""
    return PreviewItem("Omslag (achterkant · rug · voorkant)", (0,), _prepare(cover, raster, guides=guides))


def _prepare(page: Page, raster: Image.Image, *, guides: bool) -> Image.Image:
    scale = raster.width / page.width_mm  # pixels per millimeter

    def px(box: Box) -> tuple[int, int, int, int]:
        return (round(box.x * scale), round(box.y * scale), round(box.right * scale) - 1, round(box.bottom * scale) - 1)

    def drawable(box: Box | None) -> bool:
        # Bij maten die niet kunnen kloppen (een tikfout in de drukspecificatie) kan een vlak
        # "binnenstebuiten" staan. De controle meldt dat; de preview slaat zo'n vlak dan over.
        if box is None:
            return False
        left, top, right, bottom = px(box)
        return right >= left and bottom >= top

    if not guides:
        if not drawable(page.guides.trim):
            return raster
        left, top, right, bottom = px(page.guides.trim)
        return raster.crop((left, top, right + 1, bottom + 1))

    image = raster.copy()
    draw = ImageDraw.Draw(image)
    for x in page.guides.folds:
        draw.line((round(x * scale), 0, round(x * scale), image.height), fill=FOLD_COLOR, width=1)
    for safe in page.guides.safe:
        if drawable(safe):
            draw.rectangle(px(safe), outline=SAFE_COLOR, width=1)
    for zone in page.guides.text_zones:
        if drawable(zone):
            draw.rectangle(px(zone), outline=TEXT_ZONE_COLOR, width=1)
    if drawable(page.guides.trim):
        draw.rectangle(px(page.guides.trim), outline=TRIM_COLOR, width=2)
    return image


def _join(left: Image.Image | None, right: Image.Image | None, *, gap: int) -> Image.Image:
    """Zet een linker- en een rechterpagina naast elkaar; een ontbrekende helft blijft lichtgrijs."""
    sample = left or right
    if sample is None:
        raise ValueError("Een dubbele pagina heeft minstens één pagina nodig.")
    width, height = sample.size
    canvas = Image.new("RGB", (2 * width + gap, height), _EMPTY_HALF if gap == 0 else (255, 255, 255))
    if left is None or right is None:
        ImageDraw.Draw(canvas).rectangle(
            (0 if left is None else width + gap, 0, (width if left is None else 2 * width + gap) - 1, height - 1),
            fill=_EMPTY_HALF,
        )
    if left is not None:
        canvas.paste(left, (0, 0))
    if right is not None:
        canvas.paste(right, (width + gap, 0))
    if gap == 0 and left is not None and right is not None:
        ImageDraw.Draw(canvas).line((width, 0, width, height), fill=_GUTTER_LINE, width=1)
    return canvas
