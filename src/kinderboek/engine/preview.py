"""De preview: PDF-pagina's omzetten naar plaatjes en die als boek naast elkaar leggen.

De preview wordt gemaakt van **dezelfde PDF-code** als de definitieve export (alleen met
verkleinde beelden). Wat je in de preview ziet, is dus wat er in de PDF staat.

Twee weergaven:

- *als boek*: elke pagina afgesneden op de snijlijn, linker- en rechterpagina tegen elkaar aan,
  zoals het gebonden boek eruit gaat zien;
- *als drukbestand*: de volledige PDF-pagina's inclusief afloop, met hulplijnen voor de snijlijn
  (rood), de veilige zone voor tekst (groen), het tekstvak (oranje) en de vouwen van het omslag
  (blauw). Bij een boek in Standaard V2 ook: tot waar een plaat leeg papier is (paars), de strook om
  de vouw waar geen gezicht of hand hoort (blauw) en de 10 mm langs de rand (grijs). De hulplijnen
  staan alleen in de preview, nooit in de PDF.

Daarnaast ``plate_view``: een plaat met een schaal in procenten langs de rand, om er een plek op aan te
wijzen voor "Zoek mee".
"""

from __future__ import annotations

import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFont

from . import fonts, imaging
from .layout import Page
from .typeset import Box

PREVIEW_DPI = 80.0

TRIM_COLOR = (229, 72, 77)
SAFE_COLOR = (46, 158, 91)
FOLD_COLOR = (59, 111, 217)
TEXT_ZONE_COLOR = (224, 138, 30)
QUIET_ZONE_COLOR = (142, 78, 198)
EDGE_COLOR = (128, 128, 128)
_EMPTY_HALF = (236, 236, 236)  # waar bij pagina 1 en de laatste pagina geen bladzijde tegenover ligt
_GUTTER_LINE = (205, 205, 205)

PLATE_VIEW_PX = 900  # zo breed is een plaat in ``plate_view``
_SCALE_PX = 26  # de witte rand met de schaal
_SCALE_COLOR = (90, 90, 90)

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


def plate_view(
    path: Path | str, *, circle: tuple[float, float, float, float] | None = None, number: int | None = None
) -> Image.Image:
    """De plaat in dit bestand, met langs de boven- en de linkerrand een schaal in procenten om een plek aan te wijzen.

    ``circle`` is het vierkant om een ronde uitsnede, als deel van de plaat (``layout.SearchCutout.region``): precies
    die cirkel wordt erop getekend, met ``number`` erbij. Dit is alleen voor het scherm; in het boek staat het niet.
    """
    plate, width = imaging.load_rgb(Path(path)), PLATE_VIEW_PX
    height = max(1, round(width * plate.height / plate.width))
    picture = plate.resize((width, height), Image.Resampling.LANCZOS)
    view = Image.new("RGB", (_SCALE_PX + width, _SCALE_PX + height), (255, 255, 255))
    view.paste(picture, (_SCALE_PX, _SCALE_PX))
    draw = ImageDraw.Draw(view)
    font_path = str(fonts.FONT_DIR / fonts.FACES["regular"].filename)
    small = ImageFont.truetype(font_path, 13)
    for percent in range(10, 100, 10):
        x, y = (_SCALE_PX + round(size * percent / 100) for size in (width, height))
        draw.line((x, _SCALE_PX - 6, x, _SCALE_PX - 1), fill=_SCALE_COLOR, width=1)
        draw.text((x, _SCALE_PX - 8), str(percent), fill=_SCALE_COLOR, font=small, anchor="ms")
        draw.line((_SCALE_PX - 6, y, _SCALE_PX - 1, y), fill=_SCALE_COLOR, width=1)
        draw.text((_SCALE_PX - 8, y), str(percent), fill=_SCALE_COLOR, font=small, anchor="rm")
    if circle is not None:
        left, right = (_SCALE_PX + share * width for share in (circle[0], circle[2]))
        top, bottom = (_SCALE_PX + share * height for share in (circle[1], circle[3]))
        # Een witte rand met een donkere lijn erin: zichtbaar op elke ondergrond.
        draw.ellipse((left, top, right, bottom), outline=(255, 255, 255), width=8)
        draw.ellipse((left + 2, top + 2, right - 2, bottom - 2), outline=TRIM_COLOR, width=4)
        if number is not None:
            reach, radius = (right - left) / 2 * 0.7071, 15
            x, y = (left + right) / 2 - reach, (top + bottom) / 2 - reach
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=TRIM_COLOR, outline=(255, 255, 255), width=2)
            draw.text((x, y), str(number), fill=(255, 255, 255), font=ImageFont.truetype(font_path, 18), anchor="mm")
    return view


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
    guides_drawn = (
        (page.guides.edges, EDGE_COLOR),
        (page.guides.quiet_zones, QUIET_ZONE_COLOR),
        (page.guides.fold_zones, FOLD_COLOR),
        (page.guides.safe, SAFE_COLOR),
        (page.guides.text_zones, TEXT_ZONE_COLOR),
    )
    for boxes, color in guides_drawn:
        for box in boxes:
            if drawable(box):
                draw.rectangle(px(box), outline=color, width=1)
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
