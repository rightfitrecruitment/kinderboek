"""Tests voor de PDF-export: tekenen, nameten, de definitieve export, de proef en de preview."""

from __future__ import annotations

import dataclasses
import io
import re

import numpy as np
import pytest
from engine_helpers import (
    NOT_SQUARE,
    PAGE_150,
    PAGE_300,
    SPREAD_300,
    TEST_ACTOR,
    add_scene,
    allow_small_books,
    approve_book,
    codes,
    confirm_spec,
    encoded,
    grey16_png,
    make_book,
    picture,
    set_layout,
    wide_gamut_profile,
)
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DictionaryObject, NameObject, RectangleObject
from reportlab.pdfgen import canvas

from kinderboek import engine
from kinderboek.core import Backend, KinderboekError, Project, ValidationError
from kinderboek.demo_book import create_demo_book
from kinderboek.engine import book as book_module
from kinderboek.engine import fonts, imaging, preview
from kinderboek.engine.layout import cover_geometry
from kinderboek.engine.pdf import PROOF_LABEL, inspect_pdf, verify_pdf
from kinderboek.engine.printspec import MM, pixels_for

_IMAGE_RE = re.compile(rb"([-\d.]+) 0 0 ([-\d.]+) ([-\d.]+) ([-\d.]+) cm\s+/(\S+) Do")


def placed_images(pdf: bytes, page_number: int) -> list[tuple[np.ndarray, float, float]]:
    """De beelden op een pagina zoals ze in de PDF staan: (pixels, x in mm, breedte in mm)."""
    page = PdfReader(io.BytesIO(pdf)).pages[page_number - 1]
    xobjects = page["/Resources"].get("/XObject", {})
    found = []
    for width, _height, x, _y, name in _IMAGE_RE.findall(page.get_contents().get_data()):
        stream = xobjects["/" + name.decode()].get_object()
        assert stream["/Filter"] == ["/DCTDecode"]  # de JPEG staat ongewijzigd in het bestand
        pixels = np.asarray(Image.open(io.BytesIO(stream.get_data())).convert("RGB")).astype(int)
        found.append((pixels, float(x) / MM, float(width) / MM))
    return found


def page_text(pdf: bytes, page_number: int) -> str:
    return " ".join(PdfReader(io.BytesIO(pdf)).pages[page_number - 1].extract_text().split())


def plain_pdf(width_mm: float, height_mm: float, pages: int = 1, draw=None) -> bytes:
    """Een PDF buiten de engine om, om de nameting mee op de proef te stellen."""
    fonts.register_fonts()
    buffer = io.BytesIO()
    # ReportLab zet op elke pagina een beginlettertype; met het eigen lettertype is dat een ingesloten lettertype.
    font = fonts.pdf_name("regular")
    pdf = canvas.Canvas(buffer, pagesize=(width_mm * MM, height_mm * MM), invariant=1, initialFontName=font)
    for _ in range(pages):
        if draw is not None:
            draw(pdf)
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def rewritten(pdf: bytes, change) -> bytes:
    """Dezelfde PDF, nadat ``change(writer)`` er iets aan heeft veranderd."""
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf)))
    change(writer)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def measured(pdf: bytes, **expected) -> list[str]:
    defaults = {"what": "Binnenwerk", "expected_pages": 1, "expected_width_mm": 216, "expected_height_mm": 216, "max_file_mb": 500}
    return codes(verify_pdf(inspect_pdf(pdf), **{**defaults, **expected}))


# ------------------------------------------------------------------- de PDF's


def test_interior_pdf_matches_the_spec(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread", "image_right", "page"], dedication="Voor Mila", closing_text="Einde.")
    plan = engine.build_plan(backend, project.id)
    pdf = engine.render_interior(backend, plan)
    report = inspect_pdf(pdf)

    assert pdf.startswith(b"%PDF-")
    # Aangepast (pakket L2, ontwerp N4): het boek volgt de inhoud in plaats van 24 pagina's met opvulling:
    # titelpagina, 2 + 2 + 1 scènepagina's, één lege pagina (een even aantal) en de slotpagina.
    assert report.page_count == plan.page_count == 8
    assert all(size == pytest.approx((216, 216), abs=0.01) for size in report.page_sizes_mm)
    assert {name.split("+")[-1] for name, _embedded in report.fonts} == {"Andika", "Andika-Bold", "Andika-Italic"}
    assert all(embedded for _name, embedded in report.fonts)
    # Drie illustraties. De twee helften van de (egaal gekleurde) dubbele pagina zijn precies hetzelfde
    # plaatje en staan daarom maar één keer in het bestand.
    assert report.image_count == 3
    assert report.non_rgb_images == 0
    assert not (report.odd_boxes or report.has_layers or report.has_transparency or report.is_encrypted)
    assert measured(pdf, expected_pages=8) == []


@pytest.mark.parametrize(("page_count", "width"), [(24, 478), (38, 479), (80, 482)])
def test_cover_pdf_grows_with_the_number_of_pages(backend: Backend, project: Project, page_count: int, width: float) -> None:
    # Aangepast (pakket L2, ontwerp N4): het aantal pagina's volgt de inhoud, niet het werkdoel in de opmaak.
    # Daarom hier zoveel scènes van één pagina (zonder beeld: dat doet voor de omslag niet ter zake) dat het
    # boek precies op dit aantal uitkomt: titelpagina + scènes, aangevuld tot een even aantal.
    scenes = [add_scene(backend, project, f"Scène {n}", size=None)[0] for n in range(page_count - 2)]
    set_layout(
        backend,
        project,
        {scene.id: {"template": "page"} for scene in scenes},
        page_count=page_count,
        back_text="Een verhaal voor het slapengaan.",
    )
    plan = engine.build_plan(backend, project.id)
    interior, cover, findings = engine.measure(plan, engine.render_interior(backend, plan), engine.render_cover(backend, plan))

    assert (interior.page_count, cover.page_count) == (page_count, 1)
    assert cover.page_sizes_mm[0] == pytest.approx((width, 254), abs=0.01)
    assert findings == []


def test_story_text_is_real_text_on_top_of_the_untouched_illustration(backend: Backend, project: Project) -> None:
    text = "Mila zoekt haar lievelingsster."
    scene, _image = add_scene(backend, project, text=text, size=PAGE_150, color="#2F5D3A")
    set_layout(backend, project, {scene.id: {"template": "page", "text_style": "light"}}, title="Het sterrenboek")
    plan = engine.build_plan(backend, project.id)
    pdf = engine.render_interior(backend, plan)

    # De tekst staat als echte, selecteerbare letters in de PDF ...
    assert text in page_text(pdf, 2)
    assert "Het sterrenboek" in page_text(pdf, 1)
    # ... en wordt ná het beeld getekend, er bovenop.
    content = PdfReader(io.BytesIO(pdf)).pages[1].get_contents().get_data()
    assert 0 < content.index(b" Do") < content.index(b"BT")
    # De illustratie zelf is niet aangeraakt: nog steeds één egale kleur, zonder letters erin.
    ((pixels, _x, _width),) = placed_images(pdf, 2)
    assert pixels.reshape(-1, 3).std(axis=0).max() < 1.0
    assert pixels.reshape(-1, 3).mean(axis=0) == pytest.approx((0x2F, 0x5D, 0x3A), abs=2)


def test_messy_text_is_printed_clean(backend: Backend, project: Project) -> None:
    """Onzichtbare tekens uit een tekstverwerker komen niet als blokje, streepje of gat in de PDF."""
    messy = "Mila zei:\u2028“Kom, Pip\u00ad!”\u200b\x0bZoe\u0308 lacht.\u3000Klaar."
    scene, _image = add_scene(backend, project, text=messy, size=PAGE_150)
    set_layout(backend, project, {scene.id: {"template": "page"}})
    plan = engine.build_plan(backend, project.id)

    assert page_text(engine.render_interior(backend, plan), 2) == "Mila zei: “Kom, Pip!” Zoë lacht. Klaar."


def test_text_panel_is_drawn_between_illustration_and_text(backend: Backend, project: Project) -> None:
    scene, _image = add_scene(backend, project, size=PAGE_150, color="#1F3B73")
    set_layout(backend, project, {scene.id: {"template": "page", "text_place": "bottom", "text_style": "panel"}})
    plan = engine.build_plan(backend, project.id)
    page = plan.interior.pages[1]
    (panel,) = page.panels
    raster = preview.rasterize(engine.render_interior(backend, plan), dpi=72)[1]
    scale = raster.width / page.width_mm

    def color_at(x_mm: float, y_mm: float) -> tuple[int, int, int]:
        return raster.getpixel((round(x_mm * scale), round(y_mm * scale)))

    # Net binnen de rand van het vlak: warm wit, volledig dekkend. Erbuiten: de illustratie.
    assert color_at(panel.box.x + 8, panel.box.y + 2.5) == pytest.approx((255, 253, 247), abs=3)
    assert color_at(panel.box.x + 8, panel.box.y - 4) == pytest.approx((0x1F, 0x3B, 0x73), abs=4)
    # In het vlak staat de tekst, in zwart.
    text = page.texts[0]
    inside = raster.crop(tuple(round(v * scale) for v in (text.box.x, text.box.y, text.box.right, text.box.bottom)))
    assert inside.convert("L").getextrema()[0] < 60


def test_the_same_book_gives_the_same_file(backend: Backend, project: Project) -> None:
    scenes = make_book(backend, project, ["spread", "page"])
    plan = engine.build_plan(backend, project.id)
    first = engine.render_interior(backend, plan)

    assert engine.render_interior(backend, engine.build_plan(backend, project.id)) == first
    assert engine.render_cover(backend, plan) == engine.render_cover(backend, plan)

    scene = scenes[0]
    backend.scenes.update(scene.id, scene.title, "Een andere tekst.", scene.illustration_brief, scene.entity_ids)
    assert engine.render_interior(backend, engine.build_plan(backend, project.id)) != first


def test_illustrations_are_never_enlarged_and_reduced_above_300_dpi(backend: Backend, project: Project) -> None:
    small, _ = add_scene(backend, project, "Klein", size=PAGE_150)
    large, _ = add_scene(backend, project, "Groot", size=(3827, 3827))  # 450 DPI op een hele pagina
    set_layout(backend, project, {small.id: {"template": "page"}, large.id: {"template": "page"}})
    pdf = engine.render_interior(backend, engine.build_plan(backend, project.id))
    ((small_pixels, _, _),) = placed_images(pdf, 2)
    ((large_pixels, _, large_width),) = placed_images(pdf, 3)

    assert small_pixels.shape[:2] == (1276, 1276)  # precies de pixels van het bronbeeld
    assert large_pixels.shape[1] == pytest.approx(large_width / 25.4 * 300, abs=1)
    assert large_pixels.shape[:2] == (2552, 2552) == (pixels_for(large_width, 300),) * 2  # de geadviseerde maat


def test_illustration_of_the_advised_size_is_not_resampled(backend: Backend, project: Project) -> None:
    """Een beeld van precies de maat uit het advies (300 DPI) komt met al zijn pixels in de PDF."""
    spread, _ = add_scene(backend, project, "Dubbel", size=SPREAD_300)
    page, _ = add_scene(backend, project, "Pagina", size=PAGE_300)
    set_layout(backend, project, {spread.id: {"template": "spread"}, page.id: {"template": "page"}})
    pdf = engine.render_interior(backend, engine.build_plan(backend, project.id))
    ((left, _, _),) = placed_images(pdf, 2)
    ((right, _, _),) = placed_images(pdf, 3)
    ((page_pixels, _, _),) = placed_images(pdf, 4)

    assert page_pixels.shape[:2] == (2552, 2552)  # niet 2551: dat haalt net geen 300 DPI
    assert left.shape[:2] == right.shape[:2] == (2552, 2552)  # elke helft: 216 van de 426 mm


@pytest.mark.parametrize("change", [{}, NOT_SQUARE], ids=["portal", "niet-vierkant"])
def test_both_halves_of_a_spread_line_up_in_the_pdf(backend: Backend, project: Project, change: dict) -> None:
    scene, _image = add_scene(backend, project, data=picture(SPREAD_300, pattern=True))
    set_layout(backend, project, {scene.id: {"template": "spread"}})
    confirm_spec(backend, **change)
    plan = engine.build_plan(backend, project.id)
    spec = plan.book.spec
    pdf = engine.render_interior(backend, plan)
    ((left, left_x, left_width),) = placed_images(pdf, 2)
    ((right, right_x, right_width),) = placed_images(pdf, 3)

    def column_at(pixels: np.ndarray, x: float, width: float, page_x: float) -> int:
        """De pixelkolom die op deze plek van de pagina (in mm) wordt afgedrukt."""
        return round((page_x - x) / width * pixels.shape[1])

    # De snijlijn aan de rugkant: op de linkerpagina bij afloop + 210 mm, op de rechterpagina bij de afloop
    # (met de maten uit de portal: 213 en 3 mm).
    seam_left = column_at(left, left_x, left_width, spec.bleed_x_mm + spec.trim_width_mm)
    seam_right = column_at(right, right_x, right_width, spec.bleed_x_mm)
    # Kolommen aan weerszijden; het streeppatroon verandert elke 8 pixels. Op de rechterpagina ligt de snijlijn
    # maar een paar millimeter (bij 3 mm zo'n 35 pixels) van de rand van het beeld: het venster mag daar niet overheen.
    window = min(40, seam_right, left.shape[1] - seam_left - 1)
    assert window >= 16

    def difference(shift: int) -> float:
        a = left[:200, seam_left - window + shift : seam_left + window + shift]
        b = right[:200, seam_right - window : seam_right + window]
        return float(np.abs(a - b).mean())

    assert difference(0) < 2.0  # dezelfde pixels, op precies dezelfde plek
    assert min(difference(-1), difference(1)) > 10 * max(difference(0), 0.5)  # één pixel ernaast valt meteen op
    assert left.shape == right.shape


def test_transparent_and_cmyk_images_are_converted_to_plain_rgb(backend: Backend, project: Project) -> None:
    transparent = Image.new("RGBA", PAGE_150, (200, 30, 30, 255))
    transparent.paste((0, 0, 0, 0), (0, 0, 400, 400))  # een doorzichtige hoek
    buffer = io.BytesIO()
    transparent.save(buffer, "PNG", compress_level=1)
    see_through, _ = add_scene(backend, project, "Doorzichtig", data=buffer.getvalue())
    buffer = io.BytesIO()
    Image.new("CMYK", PAGE_150, (0, 200, 200, 0)).save(buffer, "JPEG", quality=90)
    cmyk, _ = add_scene(backend, project, "CMYK", data=buffer.getvalue())
    set_layout(backend, project, {see_through.id: {"template": "page"}, cmyk.id: {"template": "page"}})

    plan = engine.build_plan(backend, project.id)
    notes = {finding.scene_id: finding.message for finding in plan.warnings if finding.code == "image_converted"}
    assert "doorzichtige" in notes[see_through.id]
    assert "CMYK" in notes[cmyk.id]

    pdf = engine.render_interior(backend, plan)
    report = inspect_pdf(pdf)
    assert (report.non_rgb_images, report.has_transparency) == (0, False)
    ((pixels, _, _),) = placed_images(pdf, 2)
    assert pixels[100, 100].min() > 250  # doorzichtig is wit geworden
    assert pixels[800, 800] == pytest.approx((200, 30, 30), abs=6)
    ((cmyk_pixels, _, _),) = placed_images(pdf, 3)
    assert cmyk_pixels[600, 600, 0] > 180 > cmyk_pixels[600, 600, 1]  # rood gebleven, als RGB


def test_colour_profile_is_applied_to_palette_images_too(backend: Backend, project: Project) -> None:
    """Een beeld met een eigen kleurprofiel wordt omgerekend naar sRGB, ook als het een palet-PNG is."""
    profile = wide_gamut_profile()
    plain = Image.new("RGB", PAGE_150, (200, 60, 40))
    full, _ = add_scene(backend, project, "RGB met profiel", data=encoded(plain, icc_profile=profile, compress_level=1))
    palette, _ = add_scene(backend, project, "Palet met profiel", data=encoded(plain.quantize(8), icc_profile=profile))
    without, _ = add_scene(backend, project, "Zonder profiel", data=encoded(plain.quantize(4)))
    set_layout(backend, project, {scene.id: {"template": "page"} for scene in (full, palette, without)})

    plan = engine.build_plan(backend, project.id)
    notes = {finding.scene_id: finding.message for finding in plan.warnings if finding.code == "image_converted"}
    assert "Testprofiel" in notes[full.id] and "Testprofiel" in notes[palette.id]
    assert without.id not in notes

    pdf = engine.render_interior(backend, plan)
    colours = [placed_images(pdf, number)[0][0][600, 600] for number in (2, 3, 4)]
    assert colours[0] == pytest.approx((231, 57, 34), abs=4)  # (200, 60, 40) in het brede profiel is dit in sRGB
    assert colours[1] == pytest.approx(colours[0], abs=4)  # het paletbeeld krijgt dezelfde omrekening
    assert colours[2] == pytest.approx((200, 60, 40), abs=4)  # zonder profiel blijft de kleur wat hij is


def test_unsupported_pixels_never_become_a_white_page(backend: Backend, project: Project, tmp_path) -> None:
    path = tmp_path / "grijs16.png"
    path.write_bytes(grey16_png((64, 64)))

    with pytest.raises(imaging.UnsupportedImage):
        imaging.load_rgb(path)
    with pytest.raises(imaging.UnsupportedImage):
        imaging.source_notes(path)


# ------------------------------------------------------------------- nameten


def test_measurement_accepts_an_exact_file() -> None:
    assert measured(plain_pdf(216, 216, pages=24), expected_pages=24) == []
    assert measured(plain_pdf(216.03, 216), expected_pages=1) == []  # binnen de afrondingsmarge van 0,05 mm


def test_measurement_finds_wrong_page_size_and_page_count() -> None:
    found = verify_pdf(
        inspect_pdf(plain_pdf(210, 297, pages=3)),
        what="Binnenwerk",
        expected_pages=24,
        expected_width_mm=216,
        expected_height_mm=216,
        max_file_mb=500,
    )

    assert codes(found) == ["pdf_page_count", "pdf_page_size"]
    assert all(finding.blocking for finding in found)
    assert "210.00 × 297.00 mm in plaats van 216.00 × 216.00 mm" in found[1].message
    assert "en nog 2 andere" in found[1].message
    assert measured(plain_pdf(216.2, 216)) == ["pdf_page_size"]


def test_measurement_finds_fonts_that_are_not_embedded() -> None:
    pdf = plain_pdf(216, 216, draw=lambda c: (c.setFont("Helvetica", 12), c.drawString(50, 50, "tekst")))
    found = verify_pdf(
        inspect_pdf(pdf), what="Binnenwerk", expected_pages=1, expected_width_mm=216, expected_height_mm=216, max_file_mb=500
    )

    assert codes(found) == ["pdf_font_not_embedded"]
    assert "Helvetica" in found[0].message


def test_measurement_finds_a_font_whose_file_was_left_out() -> None:
    def strip_font_file(writer: PdfWriter) -> None:
        for font in writer.pages[0]["/Resources"]["/Font"].values():
            del font.get_object()["/FontDescriptor"].get_object()["/FontFile2"]

    with_text = plain_pdf(216, 216, draw=lambda c: c.drawString(50, 50, "tekst"))

    assert measured(with_text) == []
    assert measured(rewritten(with_text, strip_font_file)) == ["pdf_font_not_embedded"]


def test_measurement_finds_transparency_layers_and_wrong_colour_space() -> None:
    def half_transparent(c: canvas.Canvas) -> None:
        c.setFillAlpha(0.5)
        c.rect(10, 10, 100, 100, fill=1)

    def grey_image(c: canvas.Canvas) -> None:
        c.drawImage(canvas.ImageReader(Image.new("L", (20, 20), 128)), 10, 10, 100, 100)

    def add_layers(writer: PdfWriter) -> None:
        writer._root_object[NameObject("/OCProperties")] = DictionaryObject()

    assert measured(plain_pdf(216, 216, draw=half_transparent)) == ["pdf_transparency"]
    assert measured(plain_pdf(216, 216, draw=grey_image)) == ["pdf_color_space"]
    assert measured(rewritten(plain_pdf(216, 216), add_layers)) == ["pdf_layers"]


def test_measurement_finds_odd_boxes_rotation_and_encryption() -> None:
    def crop(writer: PdfWriter) -> None:
        writer.pages[0].cropbox = RectangleObject([10, 10, 300, 300])

    def rotate(writer: PdfWriter) -> None:
        writer.pages[0].rotate(90)

    def encrypt(writer: PdfWriter) -> None:
        writer.encrypt("geheim")

    assert measured(rewritten(plain_pdf(216, 216), crop)) == ["pdf_page_boxes"]
    assert measured(rewritten(plain_pdf(216, 216), rotate)) == ["pdf_page_boxes"]
    assert measured(rewritten(plain_pdf(216, 216), encrypt)) == ["pdf_encrypted"]


def test_measurement_watches_the_file_size() -> None:
    report = inspect_pdf(plain_pdf(216, 216))
    megabyte = 1024 * 1024

    def check(megabytes: int):
        sized = dataclasses.replace(report, byte_size=megabytes * megabyte)
        return verify_pdf(sized, what="Omslag", expected_pages=1, expected_width_mm=216, expected_height_mm=216, max_file_mb=500)

    assert check(100) == []
    assert [(finding.code, finding.blocking, finding.page) for finding in check(450)] == [("pdf_large", False, 0)]
    assert [(finding.code, finding.blocking) for finding in check(600)] == [("pdf_too_large", True)]


def test_unreadable_file_cannot_be_measured() -> None:
    with pytest.raises(ValueError, match="kon niet worden nagemeten"):
        inspect_pdf(b"dit is geen PDF")


# ------------------------------------------------------- definitieve export
#
# Aangescherpt (audit 18-12-2026, bevinding O2): exporteren kan niet meer zonder naam. Daarom geven
# alle exports in deze tests een (fictieve) naam mee; zonder naam: zie tests/test_integrity_export.py.


def test_export_is_refused_while_there_are_blocking_errors(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    allow_small_books(monkeypatch)
    make_book(backend, project, ["spread"], confirm=False)
    add_scene(backend, project, "Zonder beeld", size=None)

    with pytest.raises(engine.ExportBlocked) as blocked:
        engine.export_final(backend, project.id, actor="Sanne")

    assert isinstance(blocked.value, ValidationError)  # het Production Lab toont de melding direct
    # Aangescherpt (pakket L2, GEH-G-5): drukklaar vraagt ook een goedkeuring van precies deze versie.
    assert "3 blokkerende fouten" in str(blocked.value)
    assert set(codes(blocked.value.findings)) == {"spec_unconfirmed", "image_missing", "approval_missing"}
    assert backend.books.list_exports(project.id) == []
    assert list(backend.data_dir.rglob("*.pdf")) == []  # er is ook geen bestand achtergebleven


def test_final_export_stores_both_files_and_how_they_were_made(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Aangepast (pakket L2): het boek volgt de inhoud (6 pagina's: titel, 2 + 2 scènepagina's, slottekst, met het
    # werkdoel op 6) en drukklaar vraagt een goedkeuring van precies deze versie (approve_book).
    allow_small_books(monkeypatch)
    scenes = make_book(backend, project, ["spread", "image_left"], dpi=300, closing_text="Einde.", page_count=6)
    plan = engine.build_plan(backend, project.id)
    assert codes(plan.findings) == []  # geen fouten en geen waarschuwingen
    review = approve_book(backend, project.id)

    export = engine.export_final(backend, project.id, note="eerste drukproef", actor="Sanne")

    assert (export.kind, export.page_count, export.note, export.created_by) == ("final", 6, "eerste drukproef", "Sanne")
    assert export.fingerprint == plan.fingerprint == review.fingerprint
    assert export.layout_version_id == backend.books.get_layout(project.id).id
    assert export.print_spec_version_id == backend.books.get_print_spec("boek_hc_21x21").id
    for part, pages, size in (("interior", 6, (216, 216)), ("cover", 1, (478, 254))):
        data = backend.books.export_path(export, part).read_bytes()
        report = inspect_pdf(data)
        assert len(data) == getattr(export, f"{part}_bytes")
        assert report.page_count == pages
        assert report.page_sizes_mm[0] == pytest.approx(size, abs=0.01)

    manifest = export.manifest
    assert manifest["engine_version"] == engine.ENGINE_VERSION
    assert manifest["print_spec"]["dimensions_confirmed"] is True
    assert manifest["interior_pdf"]["page_sizes_mm"] == [[216.0, 216.0]]
    assert manifest["cover"]["spine_mm"] == 6.0
    assert manifest["warnings"] == []
    assert (manifest["kind"], manifest["is_mock"], manifest["notices"]) == ("final", False, [])
    assert manifest["page_plan"]["natural_page_count"] == manifest["page_plan"]["page_target"] == 6
    assert [(entry["scene_id"], entry["template"], entry["pages"]) for entry in manifest["scenes"]] == [
        (scenes[0].id, "spread", [2, 3]),
        (scenes[1].id, "image_left", [4, 5]),
    ]
    assert all(entry["image_sha256"] and entry["dpi"] == pytest.approx(300, abs=0.5) for entry in manifest["scenes"])

    assert backend.books.list_exports(project.id) == [export, review]
    assert "book.exported" in [event.action for event in backend.projects.events(project.id)]
    assert backend.check_integrity() == []

    again = engine.export_final(backend, project.id, actor="Sanne")
    assert (again.interior_sha256, again.cover_sha256) == (export.interior_sha256, export.cover_sha256)
    assert again.id != export.id  # elke export wordt apart vastgelegd


def test_export_measures_a_page_that_is_not_square_the_right_way_round(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Met bevestigde maten die niet vierkant zijn, komen breedte en hoogte goed in de PDF en in de nameting."""
    allow_small_books(monkeypatch)  # pakket L2: het boek volgt de inhoud (4 pagina's)
    make_book(backend, project, ["spread", "page"], dpi=300)
    confirm_spec(backend, **NOT_SQUARE)
    approve_book(backend, project.id)  # pakket L2: drukklaar vraagt een goedkeuring van precies deze versie

    export = engine.export_final(backend, project.id, actor=TEST_ACTOR)  # zou tegengehouden worden als het nameten x en y verwisselt

    assert export.manifest["interior_pdf"]["page_sizes_mm"] == [[220.0, 216.0]]
    report = inspect_pdf(backend.books.export_path(export, "interior").read_bytes())
    assert report.page_sizes_mm[0] == pytest.approx((220, 216), abs=0.01)
    assert export.manifest["cover_pdf"]["page_sizes_mm"] == [[478.0, 254.0]]


def test_export_keeps_the_warnings_it_was_made_with(backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    allow_small_books(monkeypatch)  # pakket L2: het boek volgt de inhoud (4 pagina's)
    make_book(backend, project, ["spread"])  # 150 DPI: mag, maar met een waarschuwing
    approve_book(backend, project.id)  # pakket L2: drukklaar vraagt een goedkeuring van precies deze versie
    export = engine.export_final(backend, project.id, actor=TEST_ACTOR)

    # Pakket L2: ook dat het boek niet op het werkdoel (24) uitkomt, is een waarschuwing (een gegeven, geen fout).
    assert {entry["code"] for entry in export.manifest["warnings"]} == {
        "blank_pages",
        "image_below_target_resolution",
        "page_target_missed",
    }


def test_export_is_refused_when_a_file_does_not_measure_up(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    allow_small_books(monkeypatch)  # pakket L2: het boek volgt de inhoud (4 pagina's)
    make_book(backend, project, ["spread"])
    approve_book(backend, project.id)  # pakket L2: drukklaar vraagt een goedkeuring van precies deze versie
    monkeypatch.setattr(book_module, "render_cover", lambda *args, **kwargs: plain_pdf(480, 255))

    with pytest.raises(engine.ExportBlocked) as blocked:
        engine.export_final(backend, project.id, actor=TEST_ACTOR)

    assert codes(blocked.value.findings) == ["pdf_page_size"]
    assert "Omslag" in blocked.value.findings[0].message
    assert [export.kind for export in backend.books.list_exports(project.id)] == ["review"]


def test_export_checks_every_source_file_against_its_recorded_hash(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Een bestand dat na het importeren is veranderd (zelfde grootte, andere pixels) komt nooit in de drukklare PDF."""
    allow_small_books(monkeypatch)  # pakket L2: het boek volgt de inhoud (4 pagina's)
    scenes = make_book(backend, project, ["spread", "page"])
    review = approve_book(backend, project.id)  # pakket L2: goedgekeurd vóór het bestand veranderde
    image = engine.build_plan(backend, project.id).book.scenes[1].image
    path = backend.images.path(image)
    original = path.read_bytes()
    damaged = bytearray(original)
    damaged[len(damaged) // 2] ^= 0xFF  # één byte anders, midden in het bestand
    path.write_bytes(bytes(damaged))

    assert engine.build_plan(backend, project.id).can_export  # de snelle controle ziet dit niet ...
    with pytest.raises(engine.ExportBlocked) as blocked:  # ... de export rekent elk bestand na
        engine.export_final(backend, project.id, actor=TEST_ACTOR)

    assert codes(blocked.value.findings) == ["image_missing"]
    assert blocked.value.findings[0].scene_id == scenes[1].id
    assert "niet meer het bestand dat is geïmporteerd" in blocked.value.findings[0].message
    assert backend.books.list_exports(project.id) == [review]
    # Er is geen bestand bij gekomen: alleen de twee van de review-PDF.
    assert sorted(path.name for path in backend.data_dir.rglob("*.pdf")) == sorted(
        f"{sha}.pdf" for sha in (review.interior_sha256, review.cover_sha256)
    )

    path.write_bytes(original)
    assert engine.export_final(backend, project.id, actor=TEST_ACTOR).page_count == 4


def test_export_checks_the_cover_image_against_its_recorded_hash(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    allow_small_books(monkeypatch)  # pakket L2: het boek volgt de inhoud (4 pagina's)
    make_book(backend, project, ["spread"])
    approve_book(backend, project.id)  # pakket L2: goedgekeurd vóór het bestand veranderde
    cover = engine.build_plan(backend, project.id).book.cover_image
    data = bytearray(backend.images.path(cover).read_bytes())
    data[len(data) // 2] ^= 0xFF
    backend.images.path(cover).write_bytes(bytes(data))

    with pytest.raises(engine.ExportBlocked) as blocked:
        engine.export_final(backend, project.id, actor=TEST_ACTOR)

    assert codes(blocked.value.findings) == ["cover_image_missing"]
    assert [export.kind for export in backend.books.list_exports(project.id)] == ["review"]


def test_unreadable_source_gives_a_clear_error_instead_of_a_crash(backend: Backend, project: Project) -> None:
    """Een bestand dat even groot is gebleven maar niet meer te decoderen is: een nette melding, geen ruwe fout."""
    scene, image = add_scene(backend, project, data=picture(PAGE_150, "#335577", pattern=True))
    set_layout(backend, project, {scene.id: {"template": "page"}})
    plan = engine.build_plan(backend, project.id)
    path = backend.images.path(image)
    data = bytearray(path.read_bytes())
    data[200 : len(data) - 200] = bytes(len(data) - 400)  # de kop blijft heel, de pixels zijn weg
    path.write_bytes(bytes(data))

    for quality in ("print", "preview"):
        with pytest.raises(imaging.ImageUnreadable, match=f"Beeld {image.id}"):
            engine.render_interior(backend, plan, quality=quality)
    assert issubclass(imaging.ImageUnreadable, KinderboekError)  # het Production Lab toont dit als melding


def test_export_filenames_are_plain() -> None:
    assert engine.export_filename("Mila en de verdwenen ster", "interior") == "mila-en-de-verdwenen-ster-binnenwerk.pdf"
    assert engine.export_filename("Zoë's café!", "cover", proof=True) == "zoe-s-cafe-omslag-PROEF.pdf"
    assert engine.export_filename("★", "cover") == "boek-omslag.pdf"


# ---------------------------------------------------------- proef en preview


def test_proof_is_marked_on_every_page(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread"], confirm=False)  # een proef kan ook met blokkerende fouten
    plan = engine.build_plan(backend, project.id)
    proof = engine.render_interior(backend, plan, quality="preview", proof=True)
    cover_proof = engine.render_cover(backend, plan, quality="preview", proof=True)

    assert all(PROOF_LABEL in page_text(proof, number) for number in range(1, plan.page_count + 1))
    assert PROOF_LABEL in page_text(cover_proof, 1)
    assert PROOF_LABEL not in page_text(engine.render_interior(backend, plan), 2)


def test_preview_of_an_incomplete_book_shows_what_is_missing(backend: Backend, project: Project) -> None:
    add_scene(backend, project, "Zonder beeld", size=None)
    plan = engine.build_plan(backend, project.id)
    pdf = engine.render_interior(backend, plan, quality="preview")

    assert "Hier ontbreekt de illustratie" in page_text(pdf, 2)
    assert inspect_pdf(engine.render_cover(backend, plan, quality="preview")).page_count == 1


def test_preview_quality_uses_smaller_images_than_print(backend: Backend, project: Project) -> None:
    scene, _image = add_scene(backend, project, data=picture(SPREAD_300, pattern=True))
    set_layout(backend, project, {scene.id: {"template": "spread"}})
    plan = engine.build_plan(backend, project.id)
    for_print = engine.render_interior(backend, plan)
    for_screen = engine.render_interior(backend, plan, quality="preview")

    assert len(for_screen) < len(for_print) / 2
    ((pixels, _, width),) = placed_images(for_screen, 2)
    assert pixels.shape[1] <= round(width / 25.4 * 100) + 1  # hooguit 100 DPI
    with pytest.raises(ValueError):
        engine.render_interior(backend, plan, quality="mooi")


def test_preview_lays_the_pages_side_by_side_like_the_book(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread", "image_right"])
    plan = engine.build_plan(backend, project.id)
    rasters = preview.rasterize(engine.render_interior(backend, plan, quality="preview"), dpi=40)
    # Aangepast (pakket L2, ontwerp N4): het boek volgt de inhoud: titelpagina, 2 + 2 scènepagina's en één lege
    # pagina (een even aantal), in plaats van 24 pagina's met opvulling.
    assert len(rasters) == plan.page_count == 6

    as_book = preview.book_view(plan.interior.pages, rasters)
    assert [item.pages for item in as_book] == [(1,), (2, 3), (4, 5), (6,)]
    assert [item.label for item in as_book][:2] == ["Pagina 1", "Pagina 2–3"]
    width, height = as_book[1].image.size
    assert width == pytest.approx(2 * height, rel=0.02)  # twee vierkante bladzijden, afgesneden op de snijlijn
    assert {item.image.size for item in as_book} == {(width, height)}
    # Pagina 1 ligt rechts; links ervan ligt niets (lichtgrijs). De laatste pagina (6) ligt links.
    assert as_book[0].image.getpixel((5, 5)) == (236, 236, 236)
    assert as_book[0].image.getpixel((width - 5, 5)) == (255, 255, 255)
    assert as_book[-1].image.getpixel((width - 5, 5)) == (236, 236, 236)

    as_file = preview.book_view(plan.interior.pages, rasters, guides=True)
    assert as_file[1].image.width == 2 * rasters[0].width + 6  # volledige pagina's, met wit ertussen
    assert as_file[1].image.height == rasters[0].height


def test_preview_survives_dimensions_that_cannot_be_right(backend: Backend, project: Project) -> None:
    """Met onmogelijke maten (een tikfout) meldt de controle een fout; de preview mag daar niet op stuklopen."""
    make_book(backend, project, ["spread"], confirm=False)
    backend.books.save_print_spec("boek_hc_21x21", {"cover_height_mm": 25.5}, confirmed=False)
    plan = engine.build_plan(backend, project.id)
    assert "spec_invalid" in codes(plan.errors)

    raster = preview.rasterize(engine.render_cover(backend, plan, quality="preview"))[0]
    assert preview.cover_view(plan.cover, raster).image.size == raster.size  # niet bij te snijden: zoals hij is
    assert preview.cover_view(plan.cover, raster, guides=True).image.size == raster.size


def test_cover_preview_shows_the_outside_of_the_book(backend: Backend, project: Project) -> None:
    make_book(backend, project, ["spread"])
    plan = engine.build_plan(backend, project.id)
    (raster,) = preview.rasterize(engine.render_cover(backend, plan, quality="preview"), dpi=40)
    geometry = cover_geometry(plan.book.spec, plan.page_count)

    outside = preview.cover_view(plan.cover, raster)
    full = preview.cover_view(plan.cover, raster, guides=True)

    assert outside.pages == full.pages == (0,)
    assert full.image.size == raster.size
    assert outside.image.width / outside.image.height == pytest.approx(geometry.visible.w / geometry.visible.h, rel=0.02)
    # Alleen in de weergave "als drukbestand" staan hulplijnen (hier: de blauwe vouwlijn van de rug).
    fold_x = round(geometry.spine.x * raster.width / geometry.page.w)
    assert full.image.getpixel((fold_x, 3)) == preview.FOLD_COLOR
    assert raster.getpixel((fold_x, 3)) != preview.FOLD_COLOR


# ----------------------------------------------------- het hele voorbeeldboek


def test_complete_example_book_can_be_exported(backend: Backend) -> None:
    project = create_demo_book(backend, dpi=150)
    plan = engine.build_plan(backend, project.id)

    assert plan.page_count == 24
    assert len(plan.interior.placements) == 12
    assert plan.interior.blank_pages == ()
    assert codes(plan.errors) == ["spec_unconfirmed"]  # het enige wat een mens nog moet doen
    assert set(codes(plan.warnings)) == {"image_below_target_resolution"}  # getekend op 150 DPI om de test snel te houden

    # Pakket L2: drukklaar vraagt een goedkeuring van precies deze versie. Bevestigen van de maten verandert
    # de versie niet (ontwerp N2): de goedkeuring van vóór het bevestigen blijft gelden.
    review = approve_book(backend, project.id)
    confirm_spec(backend)
    export = engine.export_final(backend, project.id, actor="Test")

    assert export.fingerprint == review.fingerprint
    assert export.page_count == 24
    assert len(export.manifest["scenes"]) == 12
    assert inspect_pdf(backend.books.export_path(export, "interior").read_bytes()).page_count == 24
    assert "Mila en de verdwenen ster" in page_text(backend.books.export_path(export, "cover").read_bytes(), 1)
