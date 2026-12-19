"""Adversariële tests voor de opslaglaag: ``db.py``, ``filestore.py`` en ``backend.py``.

Deze tests vallen de beloften van de opslag aan via de publieke API (``Backend`` en zijn services):

- ongebruikelijke maar geldige afbeeldingen worden goed geïmporteerd en krijgen een bruikbare preview;
- ongeldige invoer geeft altijd een ``ValidationError`` en laat geen bestanden achter;
- schrijven is atomair: nooit een half bestand, nooit een rij zonder bestand;
- meerdere threads en processen op één datamap houden versienummers en posities kloppend;
- opstarten, migraties, back-ups en instellingen gedragen zich ook in randgevallen voorspelbaar.

Tests met ``xfail(strict=True, reason="BUG: ...")`` leggen een echte fout in de kern vast.
Ruwe SQL en monkeypatching worden alleen gebruikt om de toestand te bekijken of om een storing
(vol schijf, tweede proces dat net opstart) na te bootsen.
"""

from __future__ import annotations

import io
import os
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import threading
import time
import zlib
from collections.abc import Callable
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

from helpers import jpeg_bytes, png_bytes
from kinderboek.config import ENV_DATA_DIR
from kinderboek.core import Backend, KinderboekError, Project, ValidationError
from kinderboek.core import backend as backend_module
from kinderboek.core import db as db_module
from kinderboek.core import images as images_module
from kinderboek.core.db import Database, Migration, load_migrations, split_sql, utc_now

TESTS_DIR = Path(__file__).resolve().parent.parent
ADVERSARIAL_DIR = Path(__file__).resolve().parent

RED, GREEN, BLUE, YELLOW, WHITE = (220, 30, 30), (30, 160, 60), (30, 60, 200), (240, 220, 40), (255, 255, 255)
EXIF_ORIENTATION = 0x0112

#: EXIF-oriëntatie -> de bewerking die een kijker uitvoert om het beeld rechtop te tonen.
ORIENTATION_TRANSPOSE = {
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_270,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
}


# ----------------------------------------------------------------------------
# Hulpfuncties
# ----------------------------------------------------------------------------


def encode(image: Image.Image, image_format: str, **options: object) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, image_format, **options)
    return buffer.getvalue()


def quadrants(size: tuple[int, int] = (800, 400)) -> Image.Image:
    """Vier gekleurde vlakken (rood, groen / blauw, geel): draaien of spiegelen valt meteen op."""
    width, height = size
    image = Image.new("RGB", size, RED)
    image.paste(GREEN, (width // 2, 0, width, height // 2))
    image.paste(BLUE, (0, height // 2, width // 2, height))
    image.paste(YELLOW, (width // 2, height // 2, width, height))
    return image


def with_white_top_left(image: Image.Image) -> Image.Image:
    """Hetzelfde beeld met het vlak linksboven wit: zo hoort een transparant vlak in een preview te staan."""
    result = image.convert("RGB")
    result.paste(WHITE, (0, 0, image.width // 2, image.height // 2))
    return result


def top_left_mask(size: tuple[int, int]) -> Image.Image:
    """Alfakanaal: linksboven doorzichtig, de rest dekkend."""
    mask = Image.new("L", size, 255)
    mask.paste(0, (0, 0, size[0] // 2, size[1] // 2))
    return mask


def detailed(size: tuple[int, int] = (48, 36)) -> Image.Image:
    """Een vast (niet-willekeurig) beeld met veel detail, zodat het bestand niet triviaal klein is."""
    linear = Image.linear_gradient("L")
    return Image.merge("RGB", (linear, Image.radial_gradient("L"), linear.rotate(90))).resize(size)


def quadrant_colors(image: Image.Image) -> list[tuple[int, int, int]]:
    """De kleur in het midden van elk van de vier vlakken."""
    rgb = image.convert("RGB")
    width, height = rgb.size
    return [
        rgb.getpixel((x, y))
        for y in (height // 4, (3 * height) // 4)
        for x in (width // 4, (3 * width) // 4)
    ]


def assert_same_colors(actual: Image.Image, expected: Image.Image, tolerance: int = 40) -> None:
    for got, wanted in zip(quadrant_colors(actual), quadrant_colors(expected), strict=True):
        assert all(abs(a - b) <= tolerance for a, b in zip(got, wanted, strict=True)), (got, wanted)


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))


def raw_png(width: int, height: int, bit_depth: int, color_type: int, pixel_data: bytes) -> bytes:
    """Een met de hand opgebouwd PNG-bestand, voor varianten die Pillow zelf niet kan schrijven."""
    header = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", zlib.compress(pixel_data))
        + png_chunk(b"IEND", b"")
    )


def raw_exif(entries: list[tuple[int, int, int, bytes]]) -> bytes:
    """Een minimaal EXIF-blok: ``(tag, type, aantal, waarde)`` per regel. Type 2 = tekst, 3 = SHORT."""
    ifd = struct.pack("<H", len(entries))
    for tag, value_type, count, value in entries:
        ifd += struct.pack("<HHI4s", tag, value_type, count, value.ljust(4, b"\0"))
    return b"Exif\0\0" + b"II*\0" + struct.pack("<I", 8) + ifd + struct.pack("<I", 0)


def gray_icc_profile() -> bytes:
    """Een minimaal, fictief ICC-profiel voor *grijswaarden* (zoals "Gray Gamma 2.2" uit een tekenprogramma)."""

    def padded(block: bytes) -> bytes:
        return block + b"\0" * (-len(block) % 4)

    text = b"Fictief grijsprofiel\0"
    white_point = struct.pack(">3i", round(0.9642 * 65536), 65536, round(0.8249 * 65536))
    tags = [
        (b"desc", b"desc\0\0\0\0" + struct.pack(">I", len(text)) + text + b"\0" * 78),
        (b"wtpt", b"XYZ \0\0\0\0" + white_point),
        (b"kTRC", b"curv\0\0\0\0" + struct.pack(">IH", 1, round(2.2 * 256))),
        (b"cprt", b"text\0\0\0\0" + b"Fictief voorbeeldprofiel\0"),
    ]
    offset = 128 + 4 + 12 * len(tags)
    table, body = struct.pack(">I", len(tags)), b""
    for signature, payload in tags:
        table += signature + struct.pack(">II", offset + len(body), len(payload))
        body += padded(payload)
    header = struct.pack(">I4sI4s4s4s", offset + len(body), b"\0" * 4, 0x02100000, b"mntr", b"GRAY", b"XYZ ")
    header += struct.pack(">6H", 2026, 1, 1, 0, 0, 0) + b"acsp" + b"\0" * 28 + white_point
    return header.ljust(128, b"\0") + table + body


def srgb_icc_profile() -> bytes:
    from PIL import ImageCms

    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def files_under(directory: Path) -> list[str]:
    """Alle bestanden onder een map (ook verborgen en tijdelijke), als relatieve paden."""
    if not directory.exists():
        return []
    return sorted(str(path.relative_to(directory)) for path in directory.rglob("*") if path.is_file())


def temp_files(directory: Path) -> list[str]:
    return [name for name in files_under(directory) if name.endswith(".part") or "/.tmp-" in f"/{name}"]


def event_count(backend: Backend) -> int:
    with backend.db.read() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM events").fetchone()[0])


def image_rows(backend: Backend) -> int:
    with backend.db.read() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM images").fetchone()[0])


def open_preview(path: Path) -> Image.Image:
    """Lees een preview volledig in (en sluit het bestand weer)."""
    with Image.open(path) as opened:
        opened.load()
        return opened.copy()


def run_threads(workers: list[Callable[[], None]]) -> list[BaseException]:
    """Start alle functies tegelijk in eigen threads en geef de opgetreden fouten terug."""
    barrier = threading.Barrier(len(workers))
    errors: list[BaseException] = []

    def wrap(work: Callable[[], None]) -> None:
        try:
            barrier.wait(timeout=30)
            work()
        except BaseException as exc:  # noqa: BLE001 - we willen élke fout zien
            errors.append(exc)

    threads = [threading.Thread(target=wrap, args=(work,)) for work in workers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    assert not any(thread.is_alive() for thread in threads), "een thread hangt"
    return errors


# ----------------------------------------------------------------------------
# 1. Ongebruikelijke maar geldige afbeeldingen
# ----------------------------------------------------------------------------


def _sixteen_bit_gray(image: Image.Image) -> Image.Image:
    return image.convert("L").convert("I").point(lambda value: value * 257).convert("I;16")


VALID_IMAGES: dict[str, tuple[Callable[[], bytes], str, str, tuple[int, int]]] = {
    "palette_png_with_transparency": (
        lambda: encode(quadrants((64, 48)).quantize(4), "PNG", transparency=0),
        "png",
        "image/png",
        (64, 48),
    ),
    "rgba_png": (lambda: encode(quadrants((64, 48)).convert("RGBA"), "PNG"), "png", "image/png", (64, 48)),
    "gray_alpha_png": (lambda: encode(quadrants((64, 48)).convert("LA"), "PNG"), "png", "image/png", (64, 48)),
    "gray_16_bit_png": (lambda: encode(_sixteen_bit_gray(quadrants((64, 48))), "PNG"), "png", "image/png", (64, 48)),
    "rgb_16_bit_png": (
        lambda: raw_png(8, 4, 16, 2, b"".join(b"\0" + struct.pack(">3H", 60000, 3000, 3000) * 8 for _ in range(4))),
        "png",
        "image/png",
        (8, 4),
    ),
    "bilevel_png": (lambda: encode(quadrants((64, 48)).convert("1"), "PNG"), "png", "image/png", (64, 48)),
    "animated_png": (
        lambda: encode(quadrants((64, 48)), "PNG", save_all=True, append_images=[Image.new("RGB", (64, 48), BLUE)]),
        "png",
        "image/png",
        (64, 48),
    ),
    "gray_jpeg": (lambda: encode(quadrants((80, 60)).convert("L"), "JPEG"), "jpg", "image/jpeg", (80, 60)),
    "cmyk_jpeg": (lambda: encode(quadrants((80, 60)).convert("CMYK"), "JPEG"), "jpg", "image/jpeg", (80, 60)),
    "progressive_jpeg": (
        lambda: encode(detailed((80, 60)), "JPEG", progressive=True),
        "jpg",
        "image/jpeg",
        (80, 60),
    ),
    "multi_picture_jpeg": (
        lambda: encode(quadrants((80, 60)), "MPO", save_all=True, append_images=[Image.new("RGB", (80, 60), BLUE)]),
        "jpg",
        "image/jpeg",
        (80, 60),
    ),
    "lossless_webp": (lambda: encode(quadrants((64, 48)), "WEBP", lossless=True), "webp", "image/webp", (64, 48)),
    "webp_with_alpha": (
        lambda: encode(quadrants((64, 48)).convert("RGBA"), "WEBP", lossless=True),
        "webp",
        "image/webp",
        (64, 48),
    ),
    "animated_webp": (
        lambda: encode(
            quadrants((64, 48)), "WEBP", save_all=True, append_images=[Image.new("RGB", (64, 48), BLUE)], duration=100
        ),
        "webp",
        "image/webp",
        (64, 48),
    ),
    "one_pixel_png": (lambda: png_bytes("red", (1, 1)), "png", "image/png", (1, 1)),
    "one_pixel_jpeg": (lambda: jpeg_bytes("blue", (1, 1)), "jpg", "image/jpeg", (1, 1)),
    "one_pixel_webp": (lambda: encode(Image.new("RGB", (1, 1), RED), "WEBP"), "webp", "image/webp", (1, 1)),
    "wide_panorama_png": (lambda: png_bytes("green", (6000, 2)), "png", "image/png", (6000, 2)),
    "tall_strip_jpeg": (lambda: jpeg_bytes("red", (3, 4000)), "jpg", "image/jpeg", (3, 4000)),
    "png_with_icc_profile": (
        lambda: encode(quadrants((64, 48)), "PNG", icc_profile=srgb_icc_profile()),
        "png",
        "image/png",
        (64, 48),
    ),
}


@pytest.mark.parametrize("case", sorted(VALID_IMAGES))
def test_unusual_but_valid_images_are_imported_with_the_right_metadata(
    backend: Backend, project: Project, case: str
) -> None:
    """Elke geldige PNG/JPEG/WEBP-variant komt ongewijzigd in de opslag, met de juiste afmetingen."""
    build, ext, mime_type, size = VALID_IMAGES[case]
    data = build()

    image = backend.images.import_reference(project.id, data, f"{case}.bin")

    assert (image.file_ext, image.mime_type) == (ext, mime_type)
    assert (image.width, image.height) == size
    assert image.byte_size == len(data)
    assert backend.images.path(image).read_bytes() == data  # het origineel wordt nooit omgezet
    assert backend.check_integrity() == []
    assert temp_files(backend.data_dir) == []

    # Een preview is altijd een leesbaar beeld waarvan de langste zijde binnen de maat blijft
    # (of het origineel zelf, als dat al klein genoeg is).
    preview_path = backend.images.preview(image, 32)
    if max(size) <= 32:
        assert preview_path == backend.images.path(image)
    elif case != "gray_16_bit_png":  # zie test_preview_of_a_16_bit_grayscale_png_is_made
        preview = open_preview(preview_path)
        assert preview_path != backend.images.path(image)
        assert max(preview.size) == 32 and min(preview.size) >= 1


def _preview_cases() -> dict[str, tuple[Callable[[], bytes], Callable[[], Image.Image]]]:
    """Grote beelden per kleurmodus: ``(bestand, hoe de preview eruit hoort te zien)``."""
    base = quadrants()
    gray = base.convert("L")
    rgba = base.convert("RGBA")
    rgba.putalpha(top_left_mask(base.size))
    gray_alpha = gray.convert("LA")
    gray_alpha.putalpha(top_left_mask(base.size))
    palette = base.quantize(4)
    bilevel = base.convert("1", dither=Image.Dither.NONE)
    return {
        "rgb_png": (lambda: encode(base, "PNG"), lambda: base),
        "rgba_png": (lambda: encode(rgba, "PNG"), lambda: with_white_top_left(base)),
        "gray_alpha_png": (lambda: encode(gray_alpha, "PNG"), lambda: with_white_top_left(gray)),
        "palette_png_with_transparency": (
            lambda: encode(palette, "PNG", transparency=palette.getpixel((10, 10))),
            lambda: with_white_top_left(base),
        ),
        "gray_png": (lambda: encode(gray, "PNG"), lambda: gray),
        "bilevel_png": (lambda: encode(bilevel, "PNG"), lambda: bilevel),
        "cmyk_jpeg": (lambda: encode(base.convert("CMYK"), "JPEG", quality=95), lambda: base),
        "progressive_jpeg": (lambda: encode(base, "JPEG", progressive=True, quality=95), lambda: base),
        "webp_with_alpha": (lambda: encode(rgba, "WEBP", lossless=True), lambda: with_white_top_left(base)),
        "animated_webp": (
            lambda: encode(
                base, "WEBP", lossless=True, save_all=True, append_images=[Image.new("RGB", base.size, BLUE)]
            ),
            lambda: base,  # het eerste beeld van de animatie
        ),
        "gray_16_bit_png": (lambda: encode(_sixteen_bit_gray(base), "PNG"), lambda: gray),
        "rgb_png_with_color_key": (
            lambda: encode(base, "PNG", transparency=RED),
            lambda: with_white_top_left(base),
        ),
        "gray_png_with_color_key": (
            lambda: encode(gray, "PNG", transparency=gray.getpixel((10, 10))),
            lambda: with_white_top_left(gray),
        ),
    }


def _assert_preview_is_right(backend: Backend, project: Project, case: str) -> None:
    build, expected = _preview_cases()[case]
    image = backend.images.import_reference(project.id, build(), f"{case}.bin")
    assert (image.width, image.height) == (800, 400)

    preview_path = backend.images.preview(image, 200)

    assert preview_path != backend.images.path(image), "er is geen preview gemaakt"
    assert backend.files.cache_dir in preview_path.parents  # previews staan in de wegwerpbare cachemap
    preview = open_preview(preview_path)
    assert preview.format == "JPEG" or preview.mode in ("RGB", "L")
    assert preview.size == (200, 100)
    assert_same_colors(preview, expected())
    assert backend.images.path(image).read_bytes() == build()  # het origineel blijft onaangeroerd


@pytest.mark.parametrize(
    "case",
    [
        "rgb_png",
        "rgba_png",
        "gray_alpha_png",
        "palette_png_with_transparency",
        "gray_png",
        "bilevel_png",
        "cmyk_jpeg",
        "progressive_jpeg",
        "webp_with_alpha",
        "animated_webp",
    ],
)
def test_previews_have_the_right_size_and_colors_in_every_color_mode(
    backend: Backend, project: Project, case: str
) -> None:
    """Transparante delen worden wit; kleuren en verhouding blijven kloppen."""
    _assert_preview_is_right(backend, project, case)


@pytest.mark.xfail(
    strict=True,
    reason="BUG: van een 16-bits grijswaarden-PNG (I;16) wordt nooit een preview gemaakt; je krijgt altijd het origineel",
)
def test_preview_of_a_16_bit_grayscale_png_is_made(backend: Backend, project: Project) -> None:
    """Een 16-bits scan (bijv. een potloodschets) hoort net als elk ander beeld een kleine preview te krijgen."""
    _assert_preview_is_right(backend, project, "gray_16_bit_png")


@pytest.mark.xfail(
    strict=True,
    reason="BUG: transparantie via een kleursleutel (tRNS bij RGB/grijs-PNG) wordt in de preview niet wit maar de sleutelkleur",
)
@pytest.mark.parametrize("case", ["rgb_png_with_color_key", "gray_png_with_color_key"])
def test_preview_of_a_png_with_color_key_transparency_gets_a_white_background(
    backend: Backend, project: Project, case: str
) -> None:
    """PNG-optimalisatieprogramma's slaan 'aan/uit'-transparantie vaak op als één doorzichtige kleur.

    Voor palet-PNG's en RGBA legt de preview het beeld op wit; hier hoort hetzelfde te gebeuren.
    """
    _assert_preview_is_right(backend, project, case)


@pytest.mark.parametrize(
    ("image_format", "orientation"),
    [("JPEG", number) for number in sorted(ORIENTATION_TRANSPOSE)] + [("PNG", 6), ("WEBP", 8), ("WEBP", 5)],
)
def test_exif_rotation_is_applied_to_dimensions_and_preview(
    backend: Backend, project: Project, image_format: str, orientation: int
) -> None:
    """Afmetingen en preview volgen het beeld zoals je het ziet, niet zoals het op schijf staat."""
    stored_pixels = quadrants((400, 200))
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = orientation
    options = {"quality": 95} if image_format == "JPEG" else {"lossless": True} if image_format == "WEBP" else {}
    data = encode(stored_pixels, image_format, exif=exif, **options)
    as_seen = stored_pixels.transpose(ORIENTATION_TRANSPOSE[orientation])

    image = backend.images.import_generated(project.id, data, "gedraaid")

    assert (image.width, image.height) == as_seen.size
    preview_path = backend.images.preview(image, 100)
    assert preview_path != backend.images.path(image)
    preview = open_preview(preview_path)
    assert preview.size == (as_seen.width // 4, as_seen.height // 4)
    assert_same_colors(preview, as_seen)
    # De preview mag niet nóg een keer gedraaid worden door een kijker die EXIF volgt.
    assert preview.getexif().get(EXIF_ORIENTATION, 1) == 1
    assert backend.images.path(image).read_bytes() == data


def test_rgb_color_profile_survives_in_the_preview(backend: Backend, project: Project) -> None:
    profile = srgb_icc_profile()
    image = backend.images.import_reference(project.id, encode(quadrants(), "PNG", icc_profile=profile))

    preview = open_preview(backend.images.preview(image, 200))

    assert preview.info.get("icc_profile") == profile


@pytest.mark.xfail(
    strict=True,
    reason="BUG: de preview is RGB maar krijgt het grijs/CMYK-kleurprofiel van het origineel mee (profiel past niet bij de pixels)",
)
@pytest.mark.parametrize("image_format", ["PNG", "JPEG"])
def test_preview_never_carries_a_color_profile_of_another_color_space(
    backend: Backend, project: Project, image_format: str
) -> None:
    """Een grijswaardenbeeld mét grijsprofiel wordt naar RGB omgezet; het grijsprofiel hoort daar niet meer bij."""
    profile = gray_icc_profile()
    data = encode(quadrants().convert("L"), image_format, icc_profile=profile)
    image = backend.images.import_reference(project.id, data)

    preview = open_preview(backend.images.preview(image, 200))

    embedded = preview.info.get("icc_profile")
    color_space = {"RGB": b"RGB ", "L": b"GRAY", "CMYK": b"CMYK"}[preview.mode]
    assert embedded is None or embedded[16:20] == color_space, (preview.mode, embedded[16:20])


@pytest.mark.xfail(
    strict=True,
    reason="BUG: gedraaide foto met een EXIF-veld van het verkeerde type geeft struct.error/TypeError i.p.v. import of ValidationError",
)
@pytest.mark.parametrize(
    ("tag", "text"),
    [(0x0128, b"2\0"), (0x011A, b"72\0")],
    ids=["resolution_unit_as_text", "x_resolution_as_text"],
)
def test_rotated_photo_with_a_sloppy_exif_field_never_leaks_a_raw_exception(
    backend: Backend, project: Project, tag: int, text: bytes
) -> None:
    """Sommige programma's schrijven een getal als tekst in EXIF. Elke kijker toont zo'n foto gewoon.

    De kern mag hem importeren of netjes weigeren, maar nooit met een andere fout stuklopen.
    """
    exif = raw_exif(
        sorted([(EXIF_ORIENTATION, 3, 1, struct.pack("<H", 6)), (tag, 2, len(text), text)])
    )
    data = encode(quadrants((400, 200)), "JPEG", exif=exif)
    with Image.open(io.BytesIO(data)) as check:  # het is echt een leesbare JPEG
        check.load()

    try:
        image = backend.images.import_reference(project.id, data, "telefoonfoto.jpg")
    except ValidationError:
        assert files_under(backend.files.files_dir) == []
    else:
        assert (image.width, image.height) == (200, 400)


# ----------------------------------------------------------------------------
# 2. Ongeldige invoer: altijd ValidationError, nooit resten op schijf
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "build", "tolerated_tail"),
    [
        # Pillow leest de laatste vier bytes van een PNG (de controlesom van het slotblok) niet;
        # zonder die bytes zijn alle pixels er nog. Die vier knippunten slaan we daarom over.
        ("png", lambda: encode(detailed(), "PNG"), 4),
        ("palette_png", lambda: encode(detailed().quantize(16), "PNG", transparency=0), 4),
        ("jpeg", lambda: encode(detailed(), "JPEG"), 0),
        ("progressive_jpeg", lambda: encode(detailed(), "JPEG", progressive=True), 0),
        ("webp", lambda: encode(detailed(), "WEBP"), 0),
        ("lossless_webp", lambda: encode(detailed(), "WEBP", lossless=True), 0),
        ("animated_webp", lambda: encode(detailed(), "WEBP", save_all=True, append_images=[quadrants((48, 36))]), 0),
    ],
)
def test_truncated_files_are_refused_at_every_cut_point(
    backend: Backend, name: str, build: Callable[[], bytes], tolerated_tail: int
) -> None:
    """Een afgebroken upload (op welke byte dan ook) is nooit een geldige afbeelding."""
    data = build()
    backend.files.put_image(data)  # het hele bestand is wél geldig
    shutil.rmtree(backend.files.files_dir)

    wrongly_accepted: list[int] = []
    other_errors: list[tuple[int, str]] = []
    for cut in range(len(data) - tolerated_tail):
        try:
            backend.files.put_image(data[:cut])
            wrongly_accepted.append(cut)
        except ValidationError:
            pass
        except Exception as exc:  # noqa: BLE001 - juist de onverwachte soorten zoeken we
            other_errors.append((cut, type(exc).__name__))

    assert other_errors == []
    assert wrongly_accepted == []
    assert files_under(backend.files.files_dir) == []


def _unsupported(image_format: str) -> bytes:
    return encode(quadrants((32, 24)), image_format)


INVALID_FILES: dict[str, Callable[[], bytes]] = {
    "empty": lambda: b"",
    "one_byte": lambda: b"\x89",
    "text": lambda: "Dit is geen plaatje, maar een fictief briefje.".encode(),
    "svg": lambda: b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>',
    "html": lambda: b"<!DOCTYPE html><html><body><img src=x></body></html>",
    "pdf_header": lambda: b"%PDF-1.7\n1 0 obj\n<< >>\nendobj\ntrailer\n<< >>\n%%EOF\n",
    "gif": lambda: _unsupported("GIF"),
    "bmp": lambda: _unsupported("BMP"),
    "tiff": lambda: _unsupported("TIFF"),
    "ico": lambda: _unsupported("ICO"),
    "ppm": lambda: _unsupported("PPM"),
    "png_magic_then_garbage": lambda: b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 4,
    "jpeg_magic_then_garbage": lambda: b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + bytes(range(256)) * 4,
    "webp_magic_then_garbage": lambda: b"RIFF\x00\x04\x00\x00WEBPVP8 " + bytes(range(256)) * 4,
    "png_header_only": lambda: png_bytes()[:33],
    "png_with_zero_width": lambda: raw_png(0, 10, 8, 2, b"\0" * 40),
    "png_with_damaged_pixels": lambda: (lambda data: data[:60] + bytes(20) + data[80:])(encode(detailed(), "PNG")),
    "png_claiming_3600_megapixels": lambda: raw_png(60000, 60000, 8, 2, b"\0" * 100),
    "nul_bytes": lambda: bytes(4096),
}


@pytest.mark.parametrize("case", sorted(INVALID_FILES))
def test_invalid_files_give_a_validation_error_and_leave_nothing_behind(
    backend: Backend, project: Project, case: str
) -> None:
    data = INVALID_FILES[case]()
    scene = backend.scenes.create(project.id, "Scène")
    events_before = event_count(backend)

    with pytest.raises(ValidationError):
        backend.images.import_reference(project.id, data, "kapot.png")
    with pytest.raises(ValidationError):
        backend.images.import_generated(project.id, data, "kapot.png", scene_id=scene.id, status="selected")

    assert image_rows(backend) == 0
    assert event_count(backend) == events_before
    assert files_under(backend.files.files_dir) == []
    assert files_under(backend.files.cache_dir) == []


@pytest.mark.parametrize("wrap", [bytearray, memoryview], ids=["bytearray", "memoryview"])
def test_other_bytes_like_objects_are_stored_exactly_like_bytes(
    backend: Backend, project: Project, wrap: Callable[[bytes], object]
) -> None:
    """Een upload komt soms als ``bytearray`` of ``memoryview`` binnen; dat mag geen ander bestand opleveren."""
    data = png_bytes("red", (40, 30))
    expected = backend.files.put_image(data)

    image = backend.images.import_reference(project.id, wrap(data), "a.png")  # type: ignore[arg-type]

    assert (image.sha256, image.byte_size, image.width, image.height) == (expected.sha256, len(data), 40, 30)
    assert backend.images.path(image).read_bytes() == data
    assert files_under(backend.files.files_dir) == [f"{expected.sha256[:2]}/{expected.sha256}.png"]


def test_missing_data_gives_a_validation_error(backend: Backend, project: Project) -> None:
    with pytest.raises(ValidationError):
        backend.images.import_reference(project.id, None, "niets.png")  # type: ignore[arg-type]
    assert image_rows(backend) == 0 and files_under(backend.files.files_dir) == []


@pytest.mark.xfail(
    strict=True,
    reason="BUG: invoer die geen bytes is (str, getal, bestandsobject, pad) geeft TypeError i.p.v. ValidationError",
)
@pytest.mark.parametrize(
    "bad_input",
    ["geen bytes maar tekst", 12345, io.BytesIO(png_bytes()), Path("plaatje.png"), [137, 80, 78, 71]],
    ids=["str", "int", "file_object", "path", "list"],
)
def test_input_that_is_not_bytes_gives_a_validation_error(backend: Backend, project: Project, bad_input: object) -> None:
    """Een interface die per ongeluk tekst, een pad of het upload-object zelf doorgeeft, krijgt een nette melding."""
    with pytest.raises(ValidationError):
        backend.images.import_reference(project.id, bad_input, "x.png")  # type: ignore[arg-type]
    assert image_rows(backend) == 0 and files_under(backend.files.files_dir) == []


# ----------------------------------------------------------------------------
# 3. Atomair schrijven
# ----------------------------------------------------------------------------


@pytest.mark.parametrize("failing_call", ["replace", "fsync"])
def test_failed_file_write_leaves_no_partial_file_no_temp_file_and_no_row(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch, failing_call: str
) -> None:
    """Schijf vol tijdens het wegschrijven: niets op het eindpad, niets tijdelijks, niets in de database."""
    data = png_bytes("red", (50, 40))
    events_before = event_count(backend)

    def disk_full(*args: object, **kwargs: object) -> None:
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as patch:
        patch.setattr(os, failing_call, disk_full)
        with pytest.raises(OSError, match="No space left"):
            backend.images.import_reference(project.id, data, "a.png")

    assert files_under(backend.files.files_dir) == []
    assert image_rows(backend) == 0
    assert event_count(backend) == events_before

    # Daarna werkt alles weer gewoon.
    image = backend.images.import_reference(project.id, data, "a.png")
    assert backend.images.path(image).read_bytes() == data
    assert temp_files(backend.data_dir) == []
    assert backend.check_integrity() == []


def test_database_failure_after_the_file_was_stored_leaves_no_row(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Gaat het ná het wegschrijven van het bestand mis, dan is er hooguit een ongebruikt bestand; nooit een rij."""
    data = png_bytes("red", (50, 40))
    events_before = event_count(backend)

    def broken(*args: object, **kwargs: object) -> None:
        raise sqlite3.OperationalError("disk I/O error")

    with monkeypatch.context() as patch:
        patch.setattr(images_module, "record_event", broken)
        with pytest.raises(sqlite3.OperationalError):
            backend.images.import_reference(project.id, data, "a.png")
    with pytest.raises(ValidationError):  # de scène bestaat niet: ook dan is het bestand al geschreven
        backend.images.import_generated(project.id, data, "a.png", scene_id=987654)

    assert image_rows(backend) == 0
    assert event_count(backend) == events_before
    assert len(files_under(backend.files.files_dir)) <= 1  # een wees-bestand mag
    assert backend.check_integrity() == []

    image = backend.images.import_reference(project.id, data, "a.png")
    assert image.id == 1 and backend.images.file_exists(image)
    assert len(files_under(backend.files.files_dir)) == 1


def test_failed_preview_write_falls_back_to_the_original_without_leftovers(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = backend.images.import_reference(project.id, png_bytes("red", (1200, 600)))

    def disk_full(*args: object, **kwargs: object) -> None:
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", disk_full)
        assert backend.images.preview(image, 300) == backend.images.path(image)
    assert files_under(backend.files.cache_dir) == []

    preview = backend.images.preview(image, 300)  # schijf weer in orde: nu komt de preview er wel
    assert open_preview(preview).size == (300, 150)
    assert temp_files(backend.data_dir) == []


# ----------------------------------------------------------------------------
# 4. Zelfherstel en integriteitscontrole
# ----------------------------------------------------------------------------


@pytest.mark.xfail(
    strict=True,
    raises=pytest.fail.Exception,
    reason=(
        "VERWACHTING ACHTERHAALD (514ce39): een dubbel die een beschadigd bestand herstelt, is bewust geen fout"
        " meer; het bestaande beeld komt terug en het herstel staat in het logboek (core/images.py,"
        " _import_image). Het herstel zelf: test_truncated_file_is_repaired_and_the_existing_image_comes_back"
    ),
)
def test_truncated_file_is_repaired_by_importing_the_same_bytes_again(backend: Backend, project: Project) -> None:
    data = png_bytes("red", (50, 40))
    image = backend.images.import_reference(project.id, data)
    backend.images.path(image).write_bytes(data[: len(data) // 2])
    assert [problem for _, problem in backend.images.file_problems()] == ["corrupt"]

    # Hetzelfde beeld nogmaals aanbieden wordt als dubbel geweigerd, maar het bestand is daarna weer heel.
    with pytest.raises(ValidationError, match=f"#{image.id}"):
        backend.images.import_reference(project.id, data)

    assert backend.images.path(image).read_bytes() == data
    assert backend.check_integrity() == []
    assert image_rows(backend) == 1


# Ronde 1 (514ce39) maakte dit bewust anders: is herstellen het enige wat een dubbele import doet, dan is
# dat geen fout. Het bestaande beeld komt terug en het herstel staat in het logboek. Een dubbel zonder iets
# te herstellen blijft een fout. Zelfde beweringen over het bestand als hierboven.
def test_truncated_file_is_repaired_and_the_existing_image_comes_back(backend: Backend, project: Project) -> None:
    data = png_bytes("red", (50, 40))
    image = backend.images.import_reference(project.id, data)
    backend.images.path(image).write_bytes(data[: len(data) // 2])
    assert [problem for _, problem in backend.images.file_problems()] == ["corrupt"]

    assert backend.images.import_reference(project.id, data) == image

    assert backend.images.path(image).read_bytes() == data
    assert backend.check_integrity() == []
    assert image_rows(backend) == 1
    [repair] = [event for event in backend.projects.events(project.id) if event.action == "file.repaired"]
    assert (repair.subject_id, repair.details["problem"]) == (image.id, "corrupt")
    # Nu valt er niets meer te herstellen: nogmaals aanbieden is weer gewoon een dubbel.
    with pytest.raises(ValidationError, match=f"#{image.id}"):
        backend.images.import_reference(project.id, data)
    assert image_rows(backend) == 1


# Was xfail ("alleen de grootte wordt vergeleken"). Opgelost in 514ce39 (de hash wordt nagerekend):
# markering weggehaald.
def test_damaged_file_of_the_same_size_is_repaired_by_storing_the_same_bytes_again(
    backend: Backend, project: Project
) -> None:
    """Bitrot verandert de grootte niet. Wie het goede bestand opnieuw aanbiedt, verwacht daarna een goed bestand."""
    data = png_bytes("red", (50, 40))
    image = backend.images.import_reference(project.id, data)
    damaged = bytearray(data)
    damaged[len(data) // 2] ^= 0xFF
    backend.images.path(image).write_bytes(bytes(damaged))
    assert backend.files.check(image.sha256, image.file_ext) == "corrupt"

    stored = backend.files.put_image(data)

    assert backend.files.check(image.sha256, image.file_ext) == "ok"
    assert stored.is_new  # er stond niet "exact dit bestand"
    assert backend.check_integrity() == []


def test_integrity_check_reports_every_image_that_shares_a_broken_file(backend: Backend, project: Project) -> None:
    """Eén bestand kan bij meerdere beelden horen (ook gearchiveerde, ook in een ander project)."""
    other = backend.projects.create("Ander boek")
    scene = backend.scenes.create(project.id, "Scène")
    shared = png_bytes("red", (50, 40))
    generated = backend.images.import_generated(project.id, shared, scene_id=scene.id)
    reference = backend.images.add_reference_from(generated.id, [])
    elsewhere = backend.images.import_reference(other.id, shared)
    healthy = backend.images.import_reference(project.id, png_bytes("blue", (50, 40)))
    backend.images.set_archived(reference.id, True)
    assert backend.check_integrity() == []

    backend.images.path(generated).unlink()

    assert {(image.id, problem) for image, problem in backend.images.file_problems()} == {
        (generated.id, "missing"),
        (reference.id, "missing"),
        (elsewhere.id, "missing"),
    }
    assert [image.id for image, _ in backend.images.file_problems(other.id)] == [elsewhere.id]
    problems = backend.check_integrity()
    assert len(problems) == 3 and all("ontbreekt" in problem for problem in problems)
    assert not backend.images.file_exists(generated) and backend.images.file_exists(healthy)

    # Opnieuw importeren (in een derde project) zet het bestand terug voor alle beelden tegelijk.
    third = backend.projects.create("Derde boek")
    backend.images.import_reference(third.id, shared)
    assert backend.check_integrity() == []


# ----------------------------------------------------------------------------
# 5. De preview-cache
# ----------------------------------------------------------------------------


def test_preview_cache_can_be_thrown_away_at_any_time(backend: Backend, project: Project) -> None:
    image = backend.images.import_reference(project.id, png_bytes("red", (1200, 600)))
    first = backend.images.preview(image, 300)
    content = first.read_bytes()

    first.unlink()
    assert backend.images.preview(image, 300).read_bytes() == content

    shutil.rmtree(backend.files.cache_dir)
    again = backend.images.preview(image, 300)
    assert again == first and again.read_bytes() == content
    # Elke maat heeft een eigen kopie; ze zitten elkaar niet in de weg.
    assert open_preview(backend.images.preview(image, 150)).size == (150, 75)
    assert open_preview(backend.images.preview(image, 300)).size == (300, 150)
    assert files_under(backend.files.files_dir) == [f"{image.sha256[:2]}/{image.sha256}.png"]


@pytest.mark.parametrize("max_px", [1, 2, 599, 1199, 1200, 1201, 10**9, -1, -300])
def test_preview_with_odd_sizes_never_fails_and_never_exceeds_the_limit(
    backend: Backend, project: Project, max_px: int
) -> None:
    image = backend.images.import_reference(project.id, png_bytes("red", (1200, 600)))
    original = backend.images.path(image)

    path = backend.images.preview(image, max_px)

    result = open_preview(path)
    if max_px >= 1200 or max_px < 1:
        assert path == original  # al klein genoeg, of een onzinnige maat: het origineel
    else:
        assert max(result.size) == max_px and min(result.size) >= 1
    assert temp_files(backend.data_dir) == []


@pytest.mark.xfail(strict=True, reason="BUG: preview met max_px=0 geeft ZeroDivisionError i.p.v. het origineel terug")
def test_preview_with_size_zero_falls_back_to_the_original(backend: Backend, project: Project) -> None:
    """De docstring belooft: lukt verkleinen niet, dan krijg je het pad van het origineel."""
    image = backend.images.import_reference(project.id, png_bytes("red", (1200, 600)))
    assert backend.images.preview(image, 0) == backend.images.path(image)


def test_preview_when_the_original_is_gone(backend: Backend, project: Project) -> None:
    """Zonder origineel: een bestaande preview blijft bruikbaar, een nieuwe maat geeft geen fout."""
    image = backend.images.import_reference(project.id, png_bytes("red", (1200, 600)))
    cached = backend.images.preview(image, 300)
    backend.images.path(image).unlink()

    assert backend.images.preview(image, 300) == cached and cached.is_file()
    fallback = backend.images.preview(image, 150)
    assert fallback == backend.images.path(image) and not fallback.exists()
    assert files_under(backend.files.cache_dir) == [str(cached.relative_to(backend.files.cache_dir))]
    assert len(backend.check_integrity()) == 1


def test_preview_of_a_damaged_original_falls_back_without_an_exception(backend: Backend, project: Project) -> None:
    data = encode(detailed((900, 600)), "PNG")
    image = backend.images.import_reference(project.id, data)
    original = backend.images.path(image)
    for cut in (0, 1, 8, 33, 60, len(data) // 2, len(data) - 30):
        original.write_bytes(data[:cut])
        assert backend.images.preview(image, 300) == original
    original.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 8)
    assert backend.images.preview(image, 300) == original
    assert files_under(backend.files.cache_dir) == []


# ----------------------------------------------------------------------------
# 6. Meerdere threads en processen op één datamap
# ----------------------------------------------------------------------------


def storage_workload(
    data_dir: str, worker_no: int, project_id: int, shared_entity_id: int, rounds: int, gate_dir: str = ""
) -> None:
    """Het werk van één gebruiker/proces: onderdelen, versies, scènes en beelden in een gedeeld project.

    Wordt zowel in threads als (via ``python -c``) in losse processen uitgevoerd.
    """
    backend = Backend(data_dir)
    if gate_dir:  # wacht tot alle processen klaarstaan, zodat ze echt tegelijk schrijven
        Path(gate_dir, f"ready-{worker_no}").touch()
        deadline = time.monotonic() + 60
        while not Path(gate_dir, "go").exists():
            if time.monotonic() > deadline:
                raise TimeoutError("startsein niet ontvangen")
            time.sleep(0.01)
    for round_no in range(rounds):
        label = f"{worker_no}-{round_no}"
        entity = backend.bible.create_entity(project_id, "character", f"Figuur {label}")
        backend.bible.update_entity(shared_entity_id, "Mila", {"clothing": f"jas {label}"})
        scene = backend.scenes.create(project_id, f"Scène {label}", entity_ids=[entity.id])
        image = backend.images.import_generated(
            project_id, png_bytes((worker_no, round_no, 200), (300, 200)), f"{label}.png", scene_id=scene.id
        )
        backend.images.preview(image, 64)
        backend.settings.set(f"worker-{worker_no}", str(round_no))


def prepare_shared_project(data_dir: Path) -> tuple[Backend, int, int, int]:
    backend = Backend(data_dir)
    project = backend.projects.create("Gedeeld fictief project")
    shared = backend.bible.create_entity(project.id, "character", "Mila", {"clothing": "rode sjaal"})
    return backend, project.id, shared.id, len(backend.projects.events(project.id, limit=100_000))


def assert_consistent_after_workload(
    backend: Backend, project_id: int, shared_entity_id: int, events_before: int, workers: int, rounds: int
) -> None:
    total = workers * rounds
    history = backend.bible.history(shared_entity_id)
    assert sorted(version.version_no for version in history) == list(range(1, total + 2))
    assert {version.data.get("clothing") for version in history} == {"rode sjaal"} | {
        f"jas {worker}-{round_no}" for worker in range(workers) for round_no in range(rounds)
    }
    assert backend.bible.get_entity(shared_entity_id).version_no == total + 1

    scenes = backend.scenes.list(project_id)
    assert sorted(scene.position for scene in scenes) == list(range(1, total + 1))
    assert all(scene.version_no == 1 and len(scene.entity_ids) == 1 for scene in scenes)
    assert len(backend.bible.list_entities(project_id, "character")) == total + 1

    images = backend.images.list(project_id)
    assert len(images) == total and len({image.sha256 for image in images}) == total
    assert sorted(image.scene_id for image in images) == sorted(scene.id for scene in scenes)
    assert len(files_under(backend.files.files_dir)) == total
    assert len(files_under(backend.files.cache_dir)) == total

    # Vier schrijvende bewerkingen op het project per ronde, elk met precies één logregel.
    assert len(backend.projects.events(project_id, limit=100_000)) == events_before + 4 * total
    assert [backend.settings.get(f"worker-{worker}") for worker in range(workers)] == [str(rounds - 1)] * workers
    assert backend.check_integrity() == []
    assert temp_files(backend.data_dir) == []


def test_threads_with_their_own_backend_keep_numbering_and_counts_correct(data_dir: Path) -> None:
    workers, rounds = 6, 4
    backend, project_id, shared_id, events_before = prepare_shared_project(data_dir)

    errors = run_threads(
        [
            (lambda number=number: storage_workload(str(data_dir), number, project_id, shared_id, rounds))
            for number in range(workers)
        ]
    )

    assert errors == []
    assert_consistent_after_workload(backend, project_id, shared_id, events_before, workers, rounds)


def test_threads_sharing_one_backend_keep_numbering_and_counts_correct(data_dir: Path) -> None:
    """Streamlit deelt één Backend-object over de threads van alle sessies."""
    workers, rounds = 6, 3
    backend, project_id, shared_id, events_before = prepare_shared_project(data_dir)

    def work(number: int) -> None:
        for round_no in range(rounds):
            label = f"{number}-{round_no}"
            entity = backend.bible.create_entity(project_id, "character", f"Figuur {label}")
            backend.bible.update_entity(shared_id, "Mila", {"clothing": f"jas {label}"})
            scene = backend.scenes.create(project_id, f"Scène {label}", entity_ids=[entity.id])
            image = backend.images.import_generated(
                project_id, png_bytes((number, round_no, 200), (300, 200)), scene_id=scene.id
            )
            backend.images.preview(image, 64)
            backend.settings.set(f"worker-{number}", str(round_no))

    errors = run_threads([(lambda number=number: work(number)) for number in range(workers)])

    assert errors == []
    assert_consistent_after_workload(backend, project_id, shared_id, events_before, workers, rounds)


def test_separate_processes_keep_numbering_and_counts_correct(tmp_path: Path) -> None:
    """Later schrijven Lab, orchestrator en engine als losse processen in dezelfde datamap."""
    workers, rounds = 3, 4
    data_dir = tmp_path / "data"
    gate_dir = tmp_path / "gate"
    gate_dir.mkdir()
    backend, project_id, shared_id, events_before = prepare_shared_project(data_dir)
    script = (
        "import sys\n"
        f"sys.path[:0] = [{str(TESTS_DIR)!r}, {str(ADVERSARIAL_DIR)!r}]\n"
        "from test_adv_storage import storage_workload\n"
        "storage_workload(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])\n"
    )
    env = {**os.environ, ENV_DATA_DIR: str(data_dir)}  # ook bij een vergissing nooit de echte datamap
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", script, str(data_dir), str(number), str(project_id), str(shared_id), str(rounds), str(gate_dir)],
            env=env,
            cwd=tmp_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for number in range(workers)
    ]
    try:
        deadline = time.monotonic() + 60
        while len(list(gate_dir.glob("ready-*"))) < workers and time.monotonic() < deadline:
            if any(process.poll() is not None for process in processes):
                break  # een proces is al gestopt; de foutmelding volgt hieronder
            time.sleep(0.02)
        (gate_dir / "go").touch()  # startsein: nu schrijven ze allemaal tegelijk
        outputs = [process.communicate(timeout=90) for process in processes]
        results = [(process.returncode, stderr) for process, (_, stderr) in zip(processes, outputs, strict=True)]
    finally:
        for process in processes:
            if process.poll() is None:
                process.kill()

    assert [code for code, _ in results] == [0] * workers, [stderr for _, stderr in results]
    assert_consistent_after_workload(backend, project_id, shared_id, events_before, workers, rounds)


def test_same_file_imported_by_many_threads_at_once_is_stored_once(data_dir: Path) -> None:
    """Acht gebruikers uploaden op hetzelfde moment exact hetzelfde bestand, elk in een eigen project."""
    setup = Backend(data_dir)
    projects = [setup.projects.create(f"Boek {number}") for number in range(8)]
    data = encode(detailed((900, 600)), "PNG")
    results: dict[int, tuple[str, Path]] = {}

    def work(project_id: int) -> None:
        backend = Backend(data_dir)
        image = backend.images.import_reference(project_id, data, "gedeeld.png")
        results[project_id] = (image.sha256, backend.images.preview(image, 128))

    errors = run_threads([(lambda project=project: work(project.id)) for project in projects])

    assert errors == []
    assert len(results) == 8 and len({sha256 for sha256, _ in results.values()}) == 1
    assert len({preview for _, preview in results.values()}) == 1
    assert open_preview(next(iter(results.values()))[1]).size == (128, 85)
    assert len(files_under(setup.files.files_dir)) == 1
    assert len(files_under(setup.files.cache_dir)) == 1
    assert image_rows(setup) == 8
    assert setup.check_integrity() == []
    assert temp_files(data_dir) == []


def test_two_backends_on_one_directory_see_each_others_writes_immediately(data_dir: Path) -> None:
    first, second = Backend(data_dir), Backend(data_dir)

    project = first.projects.create("Gedeeld")
    assert [item.title for item in second.projects.list()] == ["Gedeeld"]

    entity = second.bible.create_entity(project.id, "character", "Mila", {"clothing": "rode sjaal"})
    updated = first.bible.update_entity(entity.id, "Mila", {"clothing": "gele regenjas"})
    assert updated.version_no == 2
    assert second.bible.get_entity(entity.id).data == {"clothing": "gele regenjas"}
    assert second.bible.update_entity(entity.id, "Mila", {"clothing": "blauwe jas"}).version_no == 3

    image = first.images.import_reference(project.id, png_bytes("red", (900, 600)))
    assert second.images.get(image.id).sha256 == image.sha256
    assert second.images.path(image).read_bytes() == first.images.path(image).read_bytes()
    assert second.images.preview(image, 100) == first.images.preview(image, 100)
    with pytest.raises(ValidationError, match=f"#{image.id}"):  # ook de dubbel-controle ziet het andere object
        second.images.import_reference(project.id, png_bytes("red", (900, 600)))

    first.settings.set("reviewer", "Anna")
    assert second.settings.get("reviewer") == "Anna"
    assert second.info().project_count == first.info().project_count == 1
    assert first.check_integrity() == second.check_integrity() == []


def test_reading_block_sees_one_snapshot_while_others_write(backend: Backend, project: Project) -> None:
    """``Database.read()`` belooft: alle queries in het blok zien dezelfde momentopname."""
    with backend.db.read() as conn:
        before = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
        backend.projects.create("Tussendoor aangemaakt")  # andere verbinding, eigen transactie
        during = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    assert (before, during) == (1, 1)
    assert len(backend.projects.list()) == 2


# ----------------------------------------------------------------------------
# 7. Opstarten en migraties
# ----------------------------------------------------------------------------


def test_many_backends_start_at_once_on_an_existing_directory(data_dir: Path) -> None:
    Backend(data_dir).projects.create("Bestaat al")
    titles: list[list[str]] = []

    def start() -> None:
        backend = Backend(data_dir)
        backend.projects.create("Nieuw")
        titles.append([project.title for project in backend.projects.list()])

    errors = run_threads([start] * 8)

    assert errors == []
    assert len(Backend(data_dir).projects.list()) == 9
    with Backend(data_dir).db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == len(load_migrations())
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


@pytest.mark.xfail(
    strict=True,
    reason="BUG: eerste start faalt direct met 'database is locked' als een andere starter net het schrijfslot heeft (time-out van 30 s wordt overgeslagen)",
)
def test_first_start_waits_for_another_starter_instead_of_failing(data_dir: Path) -> None:
    """Twee processen starten tegelijk op een lege datamap.

    Het omschakelen naar WAL gebeurt in SQLite met een korte schrijftransactie op het nog niet
    omgeschakelde bestand. Die toestand bootsen we hier na met een tweede verbinding die het
    schrijfslot 50 ms vasthoudt. De andere starter hoort even te wachten (er is een time-out
    van 30 seconden ingesteld), niet meteen te stoppen met een ruwe SQLite-fout.

    Zonder nabootsing treedt dezelfde fout op bij ongeveer 1 op de 20 keer dat 6-8 threads tegelijk
    ``Database.migrate()`` aanroepen op een nieuw bestand.
    """
    data_dir.mkdir(parents=True)
    other_starter = sqlite3.connect(data_dir / "kinderboek.db", isolation_level=None, check_same_thread=False)
    other_starter.execute("BEGIN IMMEDIATE")
    release = threading.Timer(0.05, lambda: other_starter.execute("COMMIT"))
    release.start()
    try:
        backend = Backend(data_dir)
    finally:
        release.join()
        other_starter.close()

    assert backend.info().schema_version == len(load_migrations())
    assert backend.projects.create("Gelukt").id == 1


def test_data_directory_with_spaces_and_unicode_given_as_text(tmp_path: Path) -> None:
    data_dir = tmp_path / "Mijn boeken (fictief)" / "ünïcödé – 日本語 'data'" / "diep" / "genest"

    backend = Backend(str(data_dir))  # als tekst, niet als Path
    project = backend.projects.create("Mila en de verdwenen ster")
    image = backend.images.import_reference(project.id, png_bytes("red", (900, 600)), "mila.png")

    assert isinstance(backend.data_dir, Path) and backend.data_dir == data_dir
    assert backend.db.path == data_dir / "kinderboek.db"
    assert data_dir in backend.images.path(image).parents
    assert open_preview(backend.images.preview(image, 90)).size == (90, 60)
    backup = backend.backup_database()
    assert backup.parent == data_dir / "backups" and backup.is_file()
    reopened = Backend(data_dir)
    assert [item.title for item in reopened.projects.list()] == ["Mila en de verdwenen ster"]
    assert reopened.check_integrity() == []
    info = reopened.info()
    assert (info.project_count, info.image_count, info.schema_version) == (1, 1, len(load_migrations()))
    assert info.database_bytes > 0


def test_foreign_file_named_like_the_database_is_never_damaged(data_dir: Path) -> None:
    """Staat er toevallig een ander bestand met de naam ``kinderboek.db``, dan blijft dat onaangetast."""
    data_dir.mkdir(parents=True)
    content = b"Dit is geen database maar een fictief tekstbestand.\n" * 40
    (data_dir / "kinderboek.db").write_bytes(content)

    with pytest.raises(Exception):  # noqa: B017, PT011 - het sóórt fout staat in de volgende test
        Backend(data_dir)

    assert (data_dir / "kinderboek.db").read_bytes() == content
    assert files_under(data_dir) == ["kinderboek.db"]


def _blocked_by_text_file(data_dir: Path) -> Path:
    data_dir.mkdir(parents=True)
    (data_dir / "kinderboek.db").write_bytes(b"Dit is geen database maar een fictief tekstbestand.\n" * 40)
    return data_dir


def _blocked_by_file_as_directory(data_dir: Path) -> Path:
    data_dir.parent.mkdir(parents=True, exist_ok=True)
    data_dir.write_text("hier staat een bestand waar de datamap had moeten komen", encoding="utf-8")
    return data_dir


def _blocked_by_directory_as_database(data_dir: Path) -> Path:
    (data_dir / "kinderboek.db").mkdir(parents=True)
    return data_dir


@pytest.mark.xfail(
    strict=True,
    reason="BUG: een onbruikbare datamap geeft bij het opstarten een ruwe sqlite3-/OSError i.p.v. een KinderboekError met uitleg",
)
@pytest.mark.parametrize(
    "prepare",
    [_blocked_by_text_file, _blocked_by_file_as_directory, _blocked_by_directory_as_database],
    ids=["database_is_a_text_file", "data_dir_is_a_file", "database_is_a_directory"],
)
def test_unusable_data_directory_gives_a_kinderboek_error(data_dir: Path, prepare: Callable[[Path], Path]) -> None:
    """De interface vangt ``KinderboekError`` op en toont de Nederlandse tekst; al het andere is een crash."""
    with pytest.raises(KinderboekError):
        Backend(prepare(data_dir))


@pytest.mark.xfail(
    strict=True,
    reason="BUG: een relatieve datamap wordt niet absoluut gemaakt; na een wissel van werkmap wijst de Backend naar een andere plek",
)
def test_relative_data_directory_keeps_pointing_at_the_same_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``default_data_dir()`` maakt paden absoluut; een zelf opgegeven relatief pad hoort net zo stabiel te zijn."""
    (tmp_path / "start").mkdir()
    (tmp_path / "elders").mkdir()
    monkeypatch.chdir(tmp_path / "start")
    backend = Backend("data")
    project = backend.projects.create("Relatief")

    monkeypatch.chdir(tmp_path / "elders")

    assert [item.title for item in backend.projects.list()] == ["Relatief"]
    image = backend.images.import_reference(project.id, png_bytes())
    assert (tmp_path / "start" / "data") in backend.images.path(image).resolve().parents
    assert files_under(tmp_path / "elders") == []


def test_migration_file_with_windows_line_endings_strings_and_triggers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Een migratiebestand dat op Windows is bewerkt (CRLF) en geen afsluitende regel heeft, werkt gewoon."""
    database = Database(tmp_path / "map met spatie" / "test.db")
    database.migrate()
    real = load_migrations()
    sql = (
        "-- kop; met puntkomma\r\n"
        "CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL);\r\n"
        "/* blok;\r\n   commentaar */\r\n"
        "INSERT INTO notes (body) VALUES ('een; twee -- geen commentaar\r\ndrie /* ook niet */; vier');\r\n"
        "CREATE TRIGGER notes_fixed BEFORE UPDATE ON notes\r\n"
        "BEGIN\r\n"
        "    SELECT CASE WHEN NEW.body <> OLD.body THEN RAISE(ABORT, 'ligt vast; echt') END;\r\n"
        "END;\r\n"
        "INSERT INTO notes (body) VALUES ('laatste');"
    )
    extra = Migration(len(real) + 1, "9999_windows.sql", sql)
    monkeypatch.setattr(db_module, "load_migrations", lambda: [*real, extra])

    assert len(split_sql(sql)) == 4
    assert database.migrate() == ["9999_windows.sql"]
    assert database.migrate() == []

    with database.read() as conn:
        bodies = [row["body"] for row in conn.execute("SELECT body FROM notes ORDER BY id")]
    assert bodies == ["een; twee -- geen commentaar\r\ndrie /* ook niet */; vier", "laatste"]
    with pytest.raises(sqlite3.IntegrityError, match="ligt vast; echt"), database.write() as conn:
        conn.execute("UPDATE notes SET body = 'anders'")
    assert database.schema_version() == len(real) + 1
    assert database.integrity_problems() == []


def test_retried_migration_is_applied_once_and_backed_up_from_the_latest_state(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Een mislukte migratie wordt later opnieuw geprobeerd, door zes starters tegelijk.

    Precies één past hem toe, en de veiligheidskopie bevat de data van vlak vóór die geslaagde poging.
    """
    backend = Backend(data_dir)
    backend.projects.create("Voor de mislukte poging")
    real = load_migrations()
    name = "9999_extra.sql"
    broken = Migration(len(real) + 1, name, "CREATE TABLE extra (id INTEGER PRIMARY KEY);\nINSERT INTO nergens VALUES (1);\n")
    fixed = Migration(len(real) + 1, name, "CREATE TABLE extra (id INTEGER PRIMARY KEY);\n")

    monkeypatch.setattr(db_module, "load_migrations", lambda: [*real, broken])
    with pytest.raises(sqlite3.OperationalError):
        backend.db.migrate()
    assert backend.db.schema_version() == len(real)
    backend.projects.create("Na de mislukte poging")  # er wordt gewoon doorgewerkt

    monkeypatch.setattr(db_module, "load_migrations", lambda: [*real, fixed])
    applied: list[list[str]] = []
    errors = run_threads([lambda: applied.append(Database(backend.db.path).migrate())] * 6)

    assert errors == []
    assert sorted(applied) == [[], [], [], [], [], [name]]
    assert backend.db.schema_version() == len(real) + 1
    backups = sorted(data_dir.glob("kinderboek.voor-migratie-*.db"))
    assert [path.name for path in backups] == [f"kinderboek.voor-migratie-{len(real) + 1:04d}.db"]
    with closing(sqlite3.connect(backups[0])) as conn:
        titles = [row[0] for row in conn.execute("SELECT title FROM projects ORDER BY id")]
        has_new_table = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'extra'").fetchone()
    assert titles == ["Voor de mislukte poging", "Na de mislukte poging"] and has_new_table is None
    assert len(backend.projects.list()) == 2
    assert backend.db.integrity_problems() == []


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        ("", 0),
        ("\n  \n-- alleen commentaar\n", 0),
        ("CREATE TABLE a (x); -- klaar", 1),
        ("CREATE TABLE a (x); /* klaar */", 1),
        ("CREATE TABLE a (x);\n-- slot met 'aanhalingsteken\n", 1),
        ("/* kop; met puntkomma */\nCREATE TABLE a (x);\n", 1),
        ("INSERT INTO t VALUES ('a;\nb');\nSELECT 1;", 2),
        ("INSERT INTO t VALUES ('regel\u2028; scheiding');\nSELECT 2;\n", 2),
        ("CREATE TABLE a (x);\rCREATE TABLE b (y);\r", 2),
    ],
    ids=[
        "empty",
        "only_comments",
        "line_comment_after_statement",
        "block_comment_after_statement",
        "closing_line_comment_with_quote",
        "leading_block_comment_with_semicolon",
        "semicolon_and_newline_inside_string",
        "unicode_line_separator_inside_string",
        "old_mac_line_endings",
    ],
)
def test_split_sql_counts_statements_in_edge_cases(script: str, expected: int) -> None:
    statements = split_sql(script)
    assert len(statements) == expected
    # Er gaat geen SQL verloren en de volgorde blijft gelijk; alleen commentaar ná het laatste
    # statement mag wegvallen.
    assert "".join(script.split()).startswith("".join("".join(statements).split()))
    assert all(sqlite3.complete_statement(statement) for statement in statements)


@pytest.mark.parametrize("script", ["CREATE TABLE onaf (id INTEGER", "INSERT INTO t VALUES ('--')", "SELECT 'open"])
def test_split_sql_refuses_an_unfinished_last_statement(script: str) -> None:
    """Een afgebroken migratiebestand mag nooit stilletjes voor de helft worden uitgevoerd."""
    with pytest.raises(KinderboekError):
        split_sql("CREATE TABLE heel (id INTEGER);\n" + script)


@pytest.mark.xfail(
    strict=True,
    reason="BUG: split_sql splitst twee statements op één regel niet; de migratie strandt op 'You can only execute one statement at a time'",
)
def test_migration_with_two_statements_on_one_line_is_applied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = Database(tmp_path / "test.db")
    database.migrate()
    real = load_migrations()
    sql = "CREATE TABLE one (id INTEGER PRIMARY KEY); CREATE TABLE two (id INTEGER PRIMARY KEY);\n"
    monkeypatch.setattr(db_module, "load_migrations", lambda: [*real, Migration(len(real) + 1, "9999_compact.sql", sql)])

    try:
        applied = database.migrate()
    finally:
        # Wat er ook gebeurt: een migratie is alles-of-niets.
        with database.read() as conn:
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE name IN ('one', 'two')")}
        assert tables in (set(), {"one", "two"})

    assert applied == ["9999_compact.sql"]
    assert tables == {"one", "two"}
    assert len(split_sql(sql)) == 2


@pytest.mark.xfail(
    strict=True,
    reason="BUG: split_sql weigert een script dat eindigt met een /* blokcommentaar */ als 'onvolledig statement'",
)
def test_split_sql_accepts_a_closing_block_comment() -> None:
    """Regelcommentaar aan het eind mag wel; blokcommentaar hoort hetzelfde behandeld te worden."""
    assert split_sql("CREATE TABLE a (x);\n-- einde\n") == ["CREATE TABLE a (x);"]
    assert split_sql("CREATE TABLE a (x);\n/* einde van de migratie */\n") == ["CREATE TABLE a (x);"]


# ----------------------------------------------------------------------------
# 8. Back-up, instellingen en tijd
# ----------------------------------------------------------------------------


def test_backup_during_an_open_write_transaction_is_consistent(backend: Backend, project: Project) -> None:
    """Een back-up terwijl iemand halverwege een bewerking zit, bevat alleen wat al vastligt."""
    backend.bible.create_entity(project.id, "character", "Mila")
    with backend.db.write() as conn:
        conn.execute(
            "INSERT INTO projects (title, description, is_archived, created_at, updated_at)"
            " VALUES ('Nog niet vastgelegd', '', 0, 'x', 'x')"
        )
        backup_path = backend.backup_database()

    assert len(backend.projects.list()) == 2  # daarna is de bewerking wél vastgelegd
    restored_dir = backend.data_dir.parent / "teruggezet"
    restored_dir.mkdir()
    shutil.copyfile(backup_path, restored_dir / "kinderboek.db")
    restored = Backend(restored_dir)
    assert [item.title for item in restored.projects.list()] == [project.title]
    assert [entity.name for entity in restored.bible.list_entities(project.id)] == ["Mila"]
    assert restored.db.integrity_problems() == []
    assert files_under(backend.data_dir / "backups") == [backup_path.name]


# Was xfail ("de tweede faalt met 'Back-upbestand bestaat al'"). Opgelost in 3794989 (nieuwe back-up-
# opzet): markering weggehaald.
def test_two_backups_within_the_same_second_both_succeed(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Dubbelklik op de knop, of een automatische back-up vlak na een handmatige."""

    class FrozenClock(datetime):
        @classmethod
        def now(cls, tz: object = None) -> datetime:  # type: ignore[override]
            return datetime(2026, 12, 14, 12, 0, 0)

    monkeypatch.setattr(backend_module, "datetime", FrozenClock)

    first = backend.backup_database()
    backend.projects.create("Na de eerste back-up")
    second = backend.backup_database()

    assert first != second and first.is_file() and second.is_file()
    with closing(sqlite3.connect(second)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 2


def test_backup_never_overwrites_an_existing_backup(
    backend: Backend, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Wat er bij een botsing ook gebeurt: de eerdere back-up blijft exact zoals hij was."""

    class FrozenClock(datetime):
        @classmethod
        def now(cls, tz: object = None) -> datetime:  # type: ignore[override]
            return datetime(2026, 12, 14, 12, 0, 0)

    monkeypatch.setattr(backend_module, "datetime", FrozenClock)
    first = backend.backup_database()
    content = first.read_bytes()
    backend.projects.create("Na de eerste back-up")

    try:
        backend.backup_database()
    except KinderboekError:
        pass

    assert first.read_bytes() == content


def test_settings_round_trip_with_odd_keys_and_values(backend: Backend) -> None:
    long_value = "ä😀\n" * 200_000
    cases = {
        "": "lege sleutel",
        "leeg": "",
        " spaties ": "  blijven staan  ",
        "unicode-ключ-鍵": "ünï 😀 \u2028 regel",
        "nul": "voor\x00na",
        "lang": long_value,
        "sql": "'; DROP TABLE app_settings; --",
        "k" * 5000: "lange sleutel",
    }
    for key, value in cases.items():
        backend.settings.set(key, value)

    reopened = Backend(backend.data_dir)
    for key, value in cases.items():
        assert reopened.settings.get(key, "STANDAARD") == value
    assert reopened.settings.get("bestaat niet") == ""
    assert reopened.settings.get("bestaat niet", "STANDAARD") == "STANDAARD"
    assert reopened.settings.get("LEEG", "hoofdlettergevoelig") == "hoofdlettergevoelig"

    backend.settings.set("leeg", "nu gevuld")  # overschrijven, geen tweede rij
    backend.settings.set("getal", 42)  # type: ignore[arg-type]
    backend.settings.set("vlag", False)  # type: ignore[arg-type]
    assert (reopened.settings.get("leeg"), reopened.settings.get("getal"), reopened.settings.get("vlag")) == (
        "nu gevuld",
        "42",
        "False",
    )
    with backend.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM app_settings").fetchone()[0] == len(cases) + 2
    assert backend.db.integrity_problems() == []


def test_utc_now_has_a_fixed_sortable_format() -> None:
    stamps = [utc_now() for _ in range(2000)]

    assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z", stamp) for stamp in stamps)
    assert stamps == sorted(stamps)  # tekstvolgorde = tijdsvolgorde
    parsed = datetime.fromisoformat(stamps[0].replace("Z", "+00:00"))
    assert parsed.utcoffset() is not None and parsed.utcoffset().total_seconds() == 0
    assert abs((datetime.now(parsed.tzinfo) - parsed).total_seconds()) < 60


def test_timestamps_written_by_the_services_use_that_same_format(backend: Backend, project: Project) -> None:
    scene = backend.scenes.create(project.id, "Scène")
    backend.images.import_generated(project.id, png_bytes(), scene_id=scene.id)
    pattern = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z")
    with backend.db.read() as conn:
        event_stamps = [row[0] for row in conn.execute("SELECT occurred_at FROM events ORDER BY id")]
        image_stamps = [row[0] for row in conn.execute("SELECT created_at FROM images")]
        migration_stamps = [row[0] for row in conn.execute("SELECT applied_at FROM schema_migrations")]
    stamps = event_stamps + image_stamps + migration_stamps
    assert len(stamps) >= 5 and all(pattern.fullmatch(stamp) for stamp in stamps)
    assert event_stamps and image_stamps and migration_stamps  # elke bron telt echt mee
    # Aangepast in de stresstestanalyse van ronde 2: eerst stond hier stamps[:-2], alsof er precies twee
    # migraties zijn (nu zijn het er meer, en er komen er bij). De stempels van het logboek worden nu apart
    # gelezen; de eis aan het formaat en aan de volgorde is dezelfde gebleven.
    assert event_stamps == sorted(event_stamps)
    # De oude test vergeleek zo ook (in dezelfde milliseconde) het tijdstip van het beeld met dat van de
    # laatste logregel. Robuust gezegd: het beeld is gemaakt tussen de eerste en de laatste logregel.
    assert event_stamps[0] <= image_stamps[0] <= event_stamps[-1]
