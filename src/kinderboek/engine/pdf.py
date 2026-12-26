"""Pagina's tekenen als PDF, en het resultaat nameten.

Wat een PDF van ons altijd is:

- **exact op maat**: elke pagina heeft precies de maat uit de drukspecificatie, zonder snijtekens
  (die plaatst de drukker zelf);
- **echte tekst**: letters worden als tekst met een ingesloten lettertype op de pagina gezet, bovenop
  de illustratie. Er wordt nooit tekst in een illustratie gebakken;
- **sRGB**, zonder transparantie en zonder lagen, zodat de drukker niets hoeft om te zetten;
- **herhaalbaar**: dezelfde invoer geeft byte voor byte hetzelfde bestand.

Na het maken lezen we het bestand opnieuw in met een andere bibliotheek (pypdf) en meten we na of
het echt klopt: de maten (``inspect_pdf``) en de tekst per pagina (``page_texts``). Vertrouwen is goed,
nameten is beter.
"""

from __future__ import annotations

import io
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from pypdf import PdfReader
from pypdf.errors import PyPdfError
from reportlab import rl_config
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from ..core.models import ImageRecord
from . import fonts, imaging
from .checks import ERROR, WARNING, Finding
from .layout import BLACK, PLACEHOLDER_COLOR, PLACEHOLDER_TEXT, Page, Panel
from .printspec import MM
from .typeset import Box, PlacedText

#: Hoeveel een gemeten paginamaat mag afwijken van de specificatie (afrondingen in het PDF-formaat).
SIZE_TOLERANCE_MM = 0.05
#: Wat er in preview en proef staat op de plek van een illustratie die er niet is.
MISSING_IMAGE_LABEL = "Hier ontbreekt de illustratie"

PROOF_LABEL = "PROEF · niet voor de drukker"
_PROOF_BAND: tuple[float, float, float] = (1.0, 0.85, 0.30)

# ReportLab heeft één instelling voor het hele programma; daarom maken we één PDF tegelijk.
_render_lock = threading.Lock()


@contextmanager
def _binary_streams() -> Iterator[None]:
    """Sla beelden en pagina's gewoon binair op.

    ReportLab verpakt ze standaard als leesbare tekst (ASCII85). Dat maakt het bestand een kwart
    groter en heeft voor een drukker geen enkel nut.
    """
    with _render_lock:
        previous = rl_config.useA85
        rl_config.useA85 = 0
        try:
            yield
        finally:
            rl_config.useA85 = previous


@dataclass(frozen=True)
class PdfReport:
    """Wat we in een gemaakt PDF-bestand hebben gemeten."""

    byte_size: int
    page_count: int
    page_sizes_mm: tuple[tuple[float, float], ...]
    odd_boxes: bool  # een pagina met een afwijkende Crop/Trim/Bleed/ArtBox, draaiing of schaal
    fonts: tuple[tuple[str, bool], ...]  # (naam, ingesloten?)
    image_count: int
    non_rgb_images: int
    has_layers: bool
    has_transparency: bool
    is_encrypted: bool

    def to_dict(self) -> dict:
        sizes = sorted({(round(width, 2), round(height, 2)) for width, height in self.page_sizes_mm})
        return {
            "bytes": self.byte_size,
            "pages": self.page_count,
            "page_sizes_mm": [list(size) for size in sizes],
            "fonts": [name for name, _embedded in self.fonts],
            "images": self.image_count,
        }


# ----------------------------------------------------------------------------
# Tekenen
# ----------------------------------------------------------------------------


def render_pdf(
    pages: Sequence[Page],
    source: Callable[[ImageRecord], Path],
    *,
    title: str,
    subject: str,
    max_dpi: float,
    jpeg_quality: int,
    proof: bool = False,
) -> bytes:
    """Teken ``pages`` als één PDF-bestand.

    ``source`` geeft bij een beeld het bestand dat gebruikt moet worden (het origineel voor druk,
    een verkleinde kopie voor de preview). ``proof=True`` zet op elke pagina een duidelijke balk,
    zodat een proefbestand nooit per ongeluk naar de drukker gaat.
    """
    if not pages:
        raise ValueError("Een PDF heeft minstens één pagina nodig.")
    fonts.register_fonts()
    buffer = io.BytesIO()
    with _binary_streams():
        pdf = canvas.Canvas(
            buffer,
            pagesize=(pages[0].width_mm * MM, pages[0].height_mm * MM),
            pageCompression=1,
            invariant=1,  # geen datum of willekeurig nummer in het bestand: zelfde invoer, zelfde bestand
            enforceColorSpace="RGB",
            # Zonder dit verwijst elke pagina naar Helvetica, een lettertype dat niet wordt ingesloten.
            initialFontName=fonts.pdf_name(_book_face(pages)),
        )
        pdf.setTitle(title)
        pdf.setSubject(subject)
        pdf.setAuthor("Kinderboek")
        pdf.setCreator("Kinderboek · opmaak en PDF-export")

        loaded: dict[Path, Image.Image] = {}  # hooguit één beeld tegelijk in het geheugen
        for page in pages:
            pdf.setPageSize((page.width_mm * MM, page.height_mm * MM))
            _draw_page(pdf, page, source, loaded, max_dpi=max_dpi, jpeg_quality=jpeg_quality)
            if proof:
                _draw_proof_band(pdf, page)
            pdf.showPage()
        pdf.save()
    return buffer.getvalue()


def _draw_page(
    pdf: canvas.Canvas,
    page: Page,
    source: Callable[[ImageRecord], Path],
    loaded: dict[Path, Image.Image],
    *,
    max_dpi: float,
    jpeg_quality: int,
) -> None:
    height = page.height_mm

    def rect(box, color, radius: float = 0.0, *, stroke: int = 0) -> None:
        fill = int(color is not None)
        if fill:
            pdf.setFillColorRGB(*color)
        x, y, w, h = box.x * MM, (height - box.bottom) * MM, box.w * MM, box.h * MM
        if radius > 0:
            pdf.roundRect(x, y, w, h, radius * MM, stroke=stroke, fill=fill)
        else:
            pdf.rect(x, y, w, h, stroke=stroke, fill=fill)

    def draw_panel(panel: Panel) -> None:
        lined = panel.line_color is not None and panel.line_mm > 0
        if lined:
            pdf.setStrokeColorRGB(*panel.line_color)
            pdf.setLineWidth(panel.line_mm * MM)
        rect(panel.box, panel.color, panel.radius_mm, stroke=int(lined))

    if page.background is not None:
        rect(page.box, page.background)

    for placed in page.images:
        path = source(placed.image)
        if path not in loaded:
            loaded.clear()
            try:
                loaded[path] = imaging.load_rgb(path)
            except imaging.READ_ERRORS as exc:
                raise imaging.ImageUnreadable(placed.image) from exc
        jpeg, box = imaging.crop_to_jpeg(loaded[path], placed.crop, placed.visible, max_dpi=max_dpi, quality=jpeg_quality)
        with _clipped_to(pdf, placed.circle, height):
            pdf.drawImage(
                ImageReader(io.BytesIO(jpeg)),
                box.x * MM,
                (height - box.bottom) * MM,
                width=box.w * MM,
                height=box.h * MM,
                mask=None,
            )

    if page.grey_placeholder:
        # Alleen te zien in preview en proef: met een ontbrekend beeld komt er geen definitieve export.
        # De tekst zegt bewust niet waarom het beeld ontbreekt (niet gekozen, bestand weg of
        # beschadigd ...): de reden staat bij de controle.
        area = page.guides.trim or page.box
        rect(page.box, PLACEHOLDER_COLOR)
        _centered(pdf, MISSING_IMAGE_LABEL, area.cx, area.cy, height, PLACEHOLDER_TEXT, 13)

    for panel in page.panels:
        draw_panel(panel)

    for text in page.texts:
        _draw_text(pdf, text, height)

    # De opschriften van een review-PDF ("MOCK - geen echte productie", meldingen) komen boven alles.
    for panel in page.overlay_panels:
        draw_panel(panel)
    for text in page.overlay_texts:
        _draw_text(pdf, text, height)


@contextmanager
def _clipped_to(pdf: canvas.Canvas, circle: Box | None, page_height: float) -> Iterator[None]:
    """Teken alleen wat binnen deze cirkel valt (een ronde uitsnede). Zonder cirkel verandert er niets.

    Het beeld zelf blijft een gewoon rechthoekig plaatje in het bestand; een uitsnijpad in de PDF laat er een cirkel van
    zien. Dat is geen transparantie: de drukker hoeft niets om te zetten.
    """
    if circle is None:
        yield
        return
    pdf.saveState()
    path = pdf.beginPath()
    path.circle(circle.cx * MM, (page_height - circle.cy) * MM, circle.w / 2 * MM)
    pdf.clipPath(path, stroke=0, fill=0)
    try:
        yield
    finally:
        pdf.restoreState()


def _draw_text(pdf: canvas.Canvas, text: PlacedText, page_height: float) -> None:
    pdf.setFillColorRGB(*text.style.color)
    if fonts.family_of(text.style.font).kerning:
        _draw_kerned(pdf, text, page_height)
        return
    pdf.setFont(fonts.pdf_name(text.style.font), text.style.size_pt)
    for line in text.lines:
        pdf.drawString(line.x_mm * MM, (page_height - line.baseline_mm) * MM, line.text)


def _draw_kerned(pdf: canvas.Canvas, text: PlacedText, page_height: float) -> None:
    """Teken tekst met de letterparen uit het lettertype (kerning), zoals ``fonts.text_width_mm`` hem heeft gemeten.

    Elk stuk van een regel krijgt zijn eigen extra afstand tussen de tekens ("Tc" in de PDF). Het
    blijft gewone, doorzoekbare tekst: er staat precies dezelfde tekst in het bestand, in dezelfde volgorde.
    Een regel met verschillende lettergroottes (Standaard V2) bestaat uit stukken met elk hun eigen grootte; die staan
    op dezelfde lijn en volgen direct op elkaar.
    """
    size = text.style.size_pt
    out = pdf.beginText()
    out.setFont(fonts.pdf_name(text.style.font), size)
    spacing = 0.0  # in punten
    for line in text.lines:
        out.setTextOrigin(line.x_mm * MM, (page_height - line.baseline_mm) * MM)
        for part, part_size in [(run.text, run.size_pt) for run in line.runs] or [(line.text, text.style.size_pt)]:
            if part_size != size:
                size = part_size
                out.setFont(fonts.pdf_name(text.style.font), size)
            for chunk, value in fonts.kerned_runs(part, text.style.font):
                if value * size / 1000 != spacing:
                    spacing = value * size / 1000
                    out.setCharSpace(spacing)
                out.textOut(chunk)
    if spacing:
        out.setCharSpace(0)  # de afstand blijft anders gelden voor alles wat hierna op de pagina komt
    pdf.drawText(out)


def _book_face(pages: Sequence[Page]) -> str:
    """De gewone letter van het boek: het lettertype waar elke pagina standaard naar verwijst."""
    for page in pages:
        for text in page.texts:
            return fonts.face_key(fonts.FACES[text.style.font].family)
    return fonts.face_key(fonts.DEFAULT_FAMILY)


def _centered(pdf: canvas.Canvas, text: str, cx: float, cy: float, page_height: float, color, size: float) -> None:
    pdf.setFillColorRGB(*color)
    pdf.setFont(fonts.pdf_name("regular"), size)
    pdf.drawCentredString(cx * MM, (page_height - cy) * MM, text)


def _draw_proof_band(pdf: canvas.Canvas, page: Page) -> None:
    area = page.guides.trim or page.box
    band_height = 8.0
    pdf.setFillColorRGB(*_PROOF_BAND)
    pdf.rect(area.x * MM, (page.height_mm - area.y - band_height) * MM, area.w * MM, band_height * MM, stroke=0, fill=1)
    pdf.setFillColorRGB(*BLACK)
    pdf.setFont(fonts.pdf_name("bold"), 10)
    pdf.drawCentredString(area.cx * MM, (page.height_mm - area.y - band_height / 2) * MM - 3.5, PROOF_LABEL)


# ----------------------------------------------------------------------------
# Nameten
# ----------------------------------------------------------------------------


def inspect_pdf(data: bytes) -> PdfReport:
    """Lees een PDF-bestand in en meet wat erin zit. Een onleesbaar bestand geeft een ``ValueError``."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            return PdfReport(len(data), 0, (), False, (), 0, 0, False, False, True)
        sizes: list[tuple[float, float]] = []
        found_fonts: dict[str, bool] = {}
        image_ids: set[int] = set()
        non_rgb = 0
        odd_boxes = False
        transparency = False
        for page in reader.pages:
            media = page.mediabox
            sizes.append((float(media.width) / MM, float(media.height) / MM))
            for other in (page.cropbox, page.trimbox, page.bleedbox, page.artbox):
                if any(abs(float(a) - float(b)) > 0.01 for a, b in zip(other, media, strict=True)):
                    odd_boxes = True
            if int(page.get("/Rotate", 0) or 0) % 360 != 0 or float(page.get("/UserUnit", 1) or 1) != 1.0:
                odd_boxes = True
            resources = _resolve(page.get("/Resources")) or {}
            for font_ref in (_resolve(resources.get("/Font")) or {}).values():
                font = _resolve(font_ref)
                found_fonts[str(font.get("/BaseFont", "onbekend")).lstrip("/")] = _font_embedded(font)
            for state_ref in (_resolve(resources.get("/ExtGState")) or {}).values():
                state = _resolve(state_ref)
                if any(float(state.get(key, 1)) < 1 for key in ("/ca", "/CA")):
                    transparency = True
                if str(state.get("/SMask", "/None")) != "/None" or str(state.get("/BM", "/Normal")) not in ("/Normal", "/Compatible"):
                    transparency = True
            for xobject_ref in (_resolve(resources.get("/XObject")) or {}).values():
                xobject = _resolve(xobject_ref)
                if xobject.get("/Subtype") != "/Image":
                    continue
                marker = getattr(xobject_ref, "idnum", None) or id(xobject)
                if marker in image_ids:
                    continue
                image_ids.add(marker)
                if not _is_rgb(xobject.get("/ColorSpace")):
                    non_rgb += 1
                if "/SMask" in xobject or "/Mask" in xobject:
                    transparency = True
        catalog = reader.trailer["/Root"]
        return PdfReport(
            byte_size=len(data),
            page_count=len(reader.pages),
            page_sizes_mm=tuple(sizes),
            odd_boxes=odd_boxes,
            fonts=tuple(sorted(found_fonts.items())),
            image_count=len(image_ids),
            non_rgb_images=non_rgb,
            has_layers="/OCProperties" in catalog,
            has_transparency=transparency,
            is_encrypted=False,
        )
    except (PyPdfError, KeyError, TypeError, ValueError, OSError) as exc:
        raise ValueError(f"Het PDF-bestand kon niet worden nagemeten: {exc}") from exc


def page_texts(data: bytes) -> list[str]:
    """De tekst van elke pagina, zoals een andere bibliotheek (pypdf) hem uit het bestand leest.

    Daarmee controleert ``book.check_exact_text`` dat er letter voor letter staat wat de opmaak zette:
    een lettertype zonder juiste tekentabel of een weggevallen teken zou je op het scherm niet zien.
    Een onleesbaar of beveiligd bestand geeft een ``ValueError``.
    """
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("het bestand is beveiligd met een wachtwoord")
        return [page.extract_text() or "" for page in reader.pages]
    except (PyPdfError, KeyError, TypeError, ValueError, OSError, IndexError) as exc:
        raise ValueError(f"De tekst van het PDF-bestand kon niet worden gelezen: {exc}") from exc


def verify_pdf(
    report: PdfReport,
    *,
    what: str,
    expected_pages: int,
    expected_width_mm: float,
    expected_height_mm: float,
    max_file_mb: int,
    tolerance_mm: float = SIZE_TOLERANCE_MM,
) -> list[Finding]:
    """Vergelijk wat we gemeten hebben met wat de drukker verwacht. ``what``: "Binnenwerk" of "Omslag"."""
    found: list[Finding] = []
    page = 0 if what == "Omslag" else None

    def error(code: str, message: str) -> None:
        found.append(Finding(ERROR, code, f"{what}: {message}", f"PDF {what.lower()}", page))

    if report.is_encrypted:
        error("pdf_encrypted", "het PDF-bestand is beveiligd met een wachtwoord.")
        return found
    if report.page_count != expected_pages:
        error("pdf_page_count", f"het PDF-bestand heeft {report.page_count} pagina's in plaats van {expected_pages}.")
    wrong = [
        (index + 1, width, height)
        for index, (width, height) in enumerate(report.page_sizes_mm)
        if abs(width - expected_width_mm) > tolerance_mm or abs(height - expected_height_mm) > tolerance_mm
    ]
    if wrong:
        number, width, height = wrong[0]
        more = f" (en nog {len(wrong) - 1} andere)" if len(wrong) > 1 else ""
        error(
            "pdf_page_size",
            f"pagina {number}{more} is {width:.2f} × {height:.2f} mm in plaats van "
            f"{expected_width_mm:.2f} × {expected_height_mm:.2f} mm.",
        )
    if report.odd_boxes:
        error("pdf_page_boxes", "een pagina heeft een afwijkend snijvlak, een draaiing of een schaalfactor.")
    missing_fonts = [name for name, embedded in report.fonts if not embedded]
    if missing_fonts:
        error("pdf_font_not_embedded", f"niet-ingesloten lettertype: {', '.join(missing_fonts)}.")
    if report.non_rgb_images:
        error("pdf_color_space", f"{report.non_rgb_images} afbeelding(en) zijn niet in RGB opgeslagen.")
    if report.has_transparency:
        error("pdf_transparency", "het bestand bevat transparantie.")
    if report.has_layers:
        error("pdf_layers", "het bestand bevat lagen.")
    megabytes = report.byte_size / (1024 * 1024)
    if megabytes > max_file_mb:
        error("pdf_too_large", f"het bestand is {megabytes:.0f} MB; de richtlijn van de drukker is hooguit {max_file_mb} MB.")
    elif megabytes > 0.8 * max_file_mb:
        found.append(
            Finding(
                WARNING,
                "pdf_large",
                f"{what}: het bestand is {megabytes:.0f} MB en nadert de richtlijn van {max_file_mb} MB.",
                f"PDF {what.lower()}",
                page,
            )
        )
    return found


def _resolve(value):
    """pypdf geeft soms een verwijzing naar een object in plaats van het object zelf."""
    return value.get_object() if hasattr(value, "get_object") else value


def _font_embedded(font) -> bool:
    if font.get("/Subtype") == "/Type0":
        descendants = _resolve(font.get("/DescendantFonts")) or []
        font = _resolve(descendants[0]) if descendants else font
    descriptor = _resolve(font.get("/FontDescriptor"))
    if not descriptor:
        return False
    return any(key in descriptor for key in ("/FontFile", "/FontFile2", "/FontFile3"))


def _is_rgb(color_space) -> bool:
    color_space = _resolve(color_space)
    if color_space == "/DeviceRGB":
        return True
    if isinstance(color_space, list) and color_space and color_space[0] == "/ICCBased":
        return int(_resolve(color_space[1]).get("/N", 0)) == 3
    return False
