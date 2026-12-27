"""Tests voor de weg van één plaat (pakket V2-BEELD; Standaard V2 deel 3, ontwerp §17.6).

Basis, schildervlak, terugplakken en natellen. Wat de code telt, rekenen deze tests apart na met numpy, in de opgeslagen
PNG. Alles hier is nagebootst: proefkamers, effen vlakken en de proefschilder. Hoe een echt beeldmodel zich gedraagt en hoe
een echte kamerplaat eruitziet, bewijst dit niet.
"""

from __future__ import annotations

import dataclasses
import hashlib
import io
import math
import random
import struct
import zlib

import engine_helpers
import numpy as np
import pytest
from PIL import Image, ImageCms, ImageOps
from PIL.PngImagePlugin import PngInfo

from kinderboek.core.errors import ValidationError
from kinderboek.engine import plates, standards
from kinderboek.engine.plates import (
    PAPER_COLOR,
    PasteReport,
    base_image,
    build_mask,
    count_changed_outside,
    paper_plate,
    paste_back,
    plate_size,
    proof_plate,
)
from kinderboek.engine.rooms import NO_ROOM, RoomView, RoomZone, room_views
from kinderboek.services.painter import IMAGE_SIZES, MOCK_MARK, QUIET_ZONE_V2, PaintSpec, paint_on_base

VIEWS: dict[str, RoomView] = room_views(standards.load("rooms", "0.1"))
SIZE = (1152, 576)
SMALL = (128, 64)
PAPER = (253, 235, 212)


def encoded(image: Image.Image, format: str = "PNG", **options: object) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format=format, **options)
    return buffer.getvalue()


def pixels(data: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(data)) as image:
        return np.asarray(image).astype(int)


def notes(data: bytes) -> dict[str, str]:
    """De tekstvelden waaraan elk programma een proefbeeld herkent."""
    with Image.open(io.BytesIO(data)) as image:
        image.load()
        return {key: value for key, value in image.info.items() if str(key).startswith("mock")}


def noise(size: tuple[int, int], seed: int, **options: object) -> bytes:
    values = np.random.default_rng(seed).integers(0, 256, (size[1], size[0], 3), dtype=np.uint8)
    return encoded(Image.fromarray(values), **options)


def grey_mask(values: np.ndarray) -> bytes:
    return encoded(Image.fromarray(values.astype(np.uint8)))


def zone(left: float, top: float, right: float, bottom: float, key: str = "vlak") -> RoomZone:
    return RoomZone(key, "Een vlak", (left, top, right, bottom), "on the floor")


def png_file(width: int, height: int, depth: int, color_type: int, rows: bytes) -> bytes:
    """Een PNG die Pillow zelf niet schrijft (16 bits), of met een kop die liegt over de maat."""
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    header = struct.pack(">IIBBBBB", width, height, depth, color_type, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


# ----------------------------------------------------------------------------
# De basis
# ----------------------------------------------------------------------------


def test_plate_size() -> None:
    assert [plate_size(name) for name in ("1K", "2K", "4K")] == [(1152, 576), (2048, 1024), (3840, 1920)]
    assert plate_size("4K") == IMAGE_SIZES[("2:1", "4K")]
    for wrong in ("8K", "", "1k", "\ud800", None, 4, ("2:1", "1K"), ["1K"]):
        with pytest.raises(ValidationError, match="Kies uit: 1K, 2K, 4K"):
            plate_size(wrong)  # type: ignore[arg-type]


def test_base_image_never_enlarges() -> None:
    plate = noise((1300, 650), 1)
    result = base_image(plate, SIZE)
    assert pixels(result).shape == (576, 1152, 3)
    # Even groot als de plaat: precies dezelfde beeldpunten, niets opnieuw berekend.
    assert np.array_equal(pixels(base_image(plate, (1300, 650))), pixels(plate))
    for size in ((1302, 651), (1300, 651), (1301, 650), plate_size("2K"), plate_size("4K")):
        with pytest.raises(ValidationError, match="te klein: 1300 x 650 beeldpunten.*nooit vergroot"):
            base_image(plate, size)


def test_base_image_shrinks_with_care() -> None:
    """Bij het verkleinen tellen alle beeldpunten mee; er vallen er geen weg."""
    board = np.indices((200, 400)).sum(axis=0) % 2 * 255  # een schaakbord met vakjes van één beeldpunt
    result = pixels(base_image(encoded(Image.fromarray(board.astype(np.uint8)).convert("RGB")), (100, 50)))
    assert np.abs(result - 127.5).max() < 12  # overal middengrijs; wie beeldpunten overslaat, krijgt zwart en wit


def test_base_image_crops_nothing_and_keeps_two_to_one() -> None:
    # Vier hoeken met een eigen kleur: na het verkleinen staan ze er nog alle vier.
    picture = Image.new("RGB", (1206, 600), "white")  # 2,01 op 1: mag nog net
    for box, color in (((0, 0, 30, 30), "red"), ((1176, 0, 1206, 30), "lime"), ((0, 570, 30, 600), "blue"),
                       ((1176, 570, 1206, 600), "black")):
        picture.paste(color, box)
    result = pixels(base_image(encoded(picture), (1000, 500)))
    assert [tuple(result[y, x]) for y, x in ((4, 4), (4, 995), (495, 4), (495, 995))] == [
        (255, 0, 0), (0, 255, 0), (0, 0, 255), (0, 0, 0)
    ]
    for size in ((1212, 600), (1188, 600), (600, 1200), (1200, 1200), (1344, 756)):
        with pytest.raises(ValidationError, match="De kamerplaat is niet 2 op 1"):
            base_image(encoded(Image.new("RGB", size, "white")), (100, 50))
    for size in ((100, 60), (50, 100), (0, 0), (-4, -2), (100.0, 50.0), (True, True), (2, True), "1K", (100,), None, (2, 1, 3),
                 (100_000, 50_000)):
        for make in (lambda s: base_image(encoded(picture), s), paper_plate, lambda s: build_mask([zone(.4, .2, .9, .9)], s),
                     lambda s: proof_plate(VIEWS["GARDEN-WHOLE-DAY"], s)):
            with pytest.raises(ValidationError):
                make(size)


def test_base_image_gives_the_same_bytes_every_time() -> None:
    plate = noise((1300, 650), 2)
    first = base_image(plate, SIZE)
    assert first == base_image(bytearray(plate), SIZE)  # type: ignore[arg-type]
    with Image.open(io.BytesIO(first)) as image:
        assert (image.format, image.mode, image.size) == ("PNG", "RGB", SIZE)
        assert "icc_profile" not in image.info and image.info["srgb"] == 0


def _turn(number: int) -> Image.Exif:
    exif = Image.Exif()
    exif[0x0112] = number
    return exif


@pytest.mark.filterwarnings("ignore::UserWarning")  # Pillow meldt bij sommige standen dat het EXIF-blok niet klopt
def test_odd_exif_does_not_stop_a_good_picture() -> None:
    """Regressie: een EXIF-blok dat een beetje kapot is, gaf een rauwe ``struct.error`` uit Pillow."""
    standing = noise((32, 64), 8)
    exif = _turn(6)
    exif[0x010E], exif[0x011A] = "tekst", 72.0
    raw = exif.tobytes()
    results = set()
    for position in range(14, len(raw)):  # na de kop: elk byte een keer op 5 (een andere soort of een ander aantal)
        damaged = raw[:position] + b"\x05" + raw[position + 1:]
        with Image.open(io.BytesIO(standing)) as picture:
            file = encoded(picture, exif=damaged)
        try:
            results.add(pixels(base_image(file, (64, 32))).shape)
        except ValidationError as exc:
            results.add(str(exc).split(":")[0])
    assert (32, 64, 3) in results  # meestal gaat het gewoon goed
    assert results <= {(32, 64, 3), "De kamerplaat is niet te lezen", "De kamerplaat is niet 2 op 1"}


def test_no_silent_change_of_colour() -> None:
    """Elke gewone beeldsoort houdt zijn kleur, en een ander kleurprofiel wordt echt omgerekend."""
    colors = Image.fromarray(np.random.default_rng(3).integers(0, 256, (32, 64, 3), dtype=np.uint8))
    size = (64, 32)
    expected = np.asarray(colors)
    assert np.array_equal(pixels(base_image(encoded(colors), size)), expected)
    opaque = colors.convert("RGBA")
    assert np.array_equal(pixels(base_image(encoded(opaque), size)), expected)
    palette = colors.quantize(64)
    assert np.array_equal(pixels(base_image(encoded(palette), size)), np.asarray(palette.convert("RGB")))
    grey = colors.convert("L")
    assert np.array_equal(pixels(base_image(encoded(grey), size)), np.asarray(grey.convert("RGB")))
    # Een JPEG met een tweede beeld erachter, zoals sommige telefoons hem maken (MPO), en een WebP zonder verlies.
    even = Image.new("RGB", size, (60, 180, 60))
    phone = encoded(even, "MPO", save_all=True, append_images=[colors], quality=95)
    assert Image.open(io.BytesIO(phone)).format == "MPO"
    assert np.abs(pixels(base_image(phone, size)) - np.asarray(even)).max() <= 2
    assert np.array_equal(pixels(base_image(encoded(colors, "WEBP", lossless=True), size)), expected)
    # 16 bits per kleur: hooguit het laatste stapje valt weg.
    deep = np.random.default_rng(4).integers(0, 65536, (32, 64, 3)).astype(">u2")
    rows = b"".join(b"\x00" + row.tobytes() for row in deep)
    found = pixels(base_image(png_file(64, 32, 16, 2, rows), size))
    assert np.abs(found - deep.astype(int) / 257).max() <= 1.0

    # Een ruimer kleurprofiel: dezelfde getallen betekenen daar een fellere kleur, dus er moet worden omgerekend.
    wide = engine_helpers.wide_gamut_profile()
    green = Image.new("RGB", size, (60, 180, 60))
    converted = pixels(base_image(encoded(green, icc_profile=wide), size))
    assert np.array_equal(converted, pixels(base_image(encoded(green.quantize(4), icc_profile=wide), size)))
    red, value, _ = converted[0, 0]
    assert red < 50 and value > 175 and (converted == converted[0, 0]).all()
    # De naam telt niet: een profiel dat zich sRGB noemt maar het niet is, wordt net zo goed omgerekend.
    renamed = wide.replace(b"Testprofiel breed", b"sRGB, maar anders")
    assert renamed != wide and "sRGB" in ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(renamed)))
    assert np.array_equal(pixels(base_image(encoded(green, icc_profile=renamed), size)), converted)
    # Dezelfde drie kleuren als sRGB, maar een andere kromme (gamma 2,2): donkere kleuren schelen een paar stapjes.
    curved = wide
    for own, other in (((0.60974, 0.31111, 0.01947), (0.43607, 0.22249, 0.01392)),
                       ((0.20528, 0.62567, 0.06087), (0.38515, 0.71687, 0.09708)),
                       ((0.14919, 0.06322, 0.74457), (0.14307, 0.06061, 0.71410))):
        old, new = (struct.pack(">3i", *(round(part * 65536) for part in color)) for color in (own, other))
        assert curved.count(old) == 1
        curved = curved.replace(old, new)
    assert 2 < np.abs(pixels(base_image(encoded(colors, icc_profile=curved), size)) - expected).max() < 15
    # Het profiel van sRGB zelf verandert niets, ook niet met de afronding van een andere maker.
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    place = struct.unpack_from(">I", srgb, srgb.index(b"rXYZ") + 4)[0] + 8  # de tabel vooraan: naam, plaats, lengte
    rounded = bytearray(srgb)
    struct.pack_into(">i", rounded, place, struct.unpack_from(">i", srgb, place)[0] - 40)  # in stapjes van 1/65536
    rounded = bytes(rounded)
    blunt = ImageCms.profileToProfile(colors, ImageCms.ImageCmsProfile(io.BytesIO(rounded)), ImageCms.createProfile("sRGB"))
    assert not np.array_equal(np.asarray(blunt), expected)  # wie altijd omrekent, verandert hier een paar kleuren
    for profile in (srgb, rounded):
        assert np.array_equal(pixels(base_image(encoded(colors, icc_profile=profile), size)), expected)

    # Een draaiing uit de camera wordt toegepast, in alle acht standen: bijvoorbeeld staand opgeslagen, liggend bedoeld.
    for number in range(1, 9):
        stored = colors if number < 5 else colors.transpose(Image.Transpose.ROTATE_90)
        file = encoded(stored, exif=_turn(number))
        seen = np.asarray(ImageOps.exif_transpose(Image.open(io.BytesIO(file))).convert("RGB"))
        assert np.array_equal(pixels(base_image(file, size)), seen), number
    assert np.array_equal(pixels(base_image(encoded(colors.transpose(Image.Transpose.ROTATE_90), exif=_turn(6)), size)), expected)


def refused_files() -> dict[str, tuple[bytes, str]]:
    glass = Image.new("RGBA", SMALL, (200, 100, 50, 255))
    glass.putpixel((5, 5), (200, 100, 50, 254))
    see_through = Image.new("P", SMALL)
    grey16 = b"".join(b"\x00" + bytes(256) for _ in range(64))
    whole = noise(SMALL, 5)
    return {
        "leeg": (b"", "ontbreekt"),
        "geen beeld": (b"dit is geen beeld", "niet te lezen"),
        "een ander soort bestand": (noise(SMALL, 5, format="BMP"), "geen PNG, JPEG of WebP"),
        "afgekapt": (whole[: len(whole) // 2], "niet te lezen"),
        "afgekapte jpeg": (noise(SMALL, 5, format="JPEG")[:900], "niet te lezen"),
        "honderdduizend breed": (png_file(100_000, 100_000, 8, 2, b"\x00"), "veel te groot"),
        "net te groot": (png_file(14_000, 7_000, 8, 2, b"\x00"), "veel te groot"),
        "drukkleuren": (encoded(Image.new("CMYK", SMALL, (10, 20, 30, 0)), "JPEG"), "drukkleuren"),
        "16 bits grijs": (png_file(128, 64, 16, 0, grey16), "soort kleuren"),
        "bijna dicht glas": (encoded(glass), "doorzichtige delen"),
        "palet met een gat": (encoded(see_through, transparency=0), "doorzichtige delen"),
        "kapot profiel": (encoded(Image.new("RGB", SMALL, "teal"), icc_profile=b"geen profiel"), "kleurprofiel"),
        "profiel voor iets anders": (
            encoded(Image.new("L", SMALL, 90), icc_profile=engine_helpers.wide_gamut_profile()), "kleurprofiel"),
    }


@pytest.mark.filterwarnings("ignore::PIL.Image.DecompressionBombWarning")  # Pillow waarschuwt zelf ook bij ‘net te groot’
@pytest.mark.parametrize("name", list(refused_files()))
def test_files_that_cannot_be_trusted_are_refused(name: str) -> None:
    data, message = refused_files()[name]
    good, white = noise(SMALL, 6), grey_mask(np.full((64, 128), 255))
    with pytest.raises(ValidationError, match=f"^De kamerplaat .*{message}"):
        base_image(data, SMALL)
    with pytest.raises(ValidationError, match=f"^De vaste basis .*{message}"):
        paste_back(data, good, white)
    with pytest.raises(ValidationError, match=f"^Het geschilderde beeld .*{message}"):
        paste_back(good, data, white)
    with pytest.raises(ValidationError, match=f"^Het resultaat .*{message}"):
        count_changed_outside(good, data, white)
    if name != "profiel voor iets anders":  # een masker heeft geen kleur, alleen getallen: een profiel doet er niet toe
        with pytest.raises(ValidationError, match="^Het masker"):
            paste_back(good, good, data)


def test_paper_plate_is_plain_paper() -> None:
    # INTEGRATIE: vergelijk PAPER_COLOR hier met taxonomy.V2_PAPER_COLOR (pakket V2-OPM); de waarde hoort gelijk te zijn.
    assert PAPER_COLOR == "#FDEBD4"
    for size in (SIZE, SMALL):
        data = paper_plate(size)
        found = pixels(data)
        assert found.shape == (size[1], size[0], 3) and (found == PAPER).all()
        assert data == paper_plate(size) and notes(data) == {}


# ----------------------------------------------------------------------------
# Het schildervlak
# ----------------------------------------------------------------------------


def covered(zones: list[RoomZone], size: tuple[int, int]) -> np.ndarray:
    """Per beeldpunt: ligt het helemaal in de vlakken samen? Nagerekend op een fijn rooster binnen elk beeldpunt."""
    width, height = size
    steps = np.linspace(0.02, 0.98, 5)
    x = ((np.arange(width)[:, None] + steps) / width).reshape(-1)
    y = ((np.arange(height)[:, None] + steps) / height).reshape(-1)
    inside = np.zeros((len(y), len(x)), dtype=bool)
    for z in zones:
        left, top, right, bottom = z.box
        inside |= ((y >= top) & (y <= bottom))[:, None] & ((x >= left) & (x <= right))[None, :]
    return inside.reshape(height, 5, width, 5).all(axis=(1, 3))


def expected_mask(union: np.ndarray, edge: int) -> np.ndarray:
    """Het masker, anders uitgerekend dan in de code: pel het geheel laag voor laag af en tel hoe diep een beeldpunt ligt.

    Vanaf ``edge + 1`` lagen diep is het masker helemaal wit.
    """
    depth, layer = np.zeros(union.shape, dtype=int), np.pad(union, 1)
    while layer.any() and depth.max() <= edge:
        depth += layer[1:-1, 1:-1]
        layer = np.logical_and.reduce([np.roll(np.roll(layer, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
    return np.round(255 * np.minimum(depth, edge + 1) / (edge + 1))


def test_mask_is_exact_for_any_set_of_zones() -> None:
    """Willekeurige vlakken: los, over elkaar, precies tegen elkaar aan, en met zijden midden in een beeldpunt.

    Regressie: een hoekje van een smalle strook werd één stapje te licht, en een zijde die precies op een beeldpunt valt maar
    geen rond kommagetal is (692/1200), kostte een rij beeldpunten.
    """
    pick, sets, drawn = random.Random(5), [], 0
    for height in (50, 100, 150):
        for _ in range(60):  # de zijden zijn hier geteld in kwart beeldpunten
            boxes: list[tuple[int, int, int, int]] = []
            for _ in range(pick.randrange(1, 5)):
                left, top = pick.randrange(2 * height * 4 * 3 // 10 + 1, 8 * height - 8), pick.randrange(0, 4 * height - 4)
                if boxes and pick.random() < 0.5:  # tegen het vorige vlak aan
                    left, top = min(boxes[-1][2], 8 * height - 8), pick.choice((top, boxes[-1][1]))
                boxes.append((left, top, pick.randrange(left + 1, min(8 * height, left + 240) + 1),
                              pick.randrange(top + 1, min(4 * height, top + 240) + 1)))
            sets.append((height, boxes))
    sets.append((100, [(636, 165, 664, 381), (623, 127, 649, 182), (649, 318, 669, 340)]))
    sets.append((150, [(692, 93, 900, 400)]))
    for height, boxes in sets:
        size, edge = (2 * height, height), max(1, round(plates.SOFT_EDGE * height))
        quarters = np.zeros((4 * height, 8 * height), dtype=bool)
        for left, top, right, bottom in boxes:
            quarters[top:bottom, left:right] = True
        union = quarters.reshape(height, 4, 2 * height, 4).all(axis=(1, 3))
        expected = expected_mask(union, edge)
        # elk vlak moet zelf ergens wit zijn (alleen gerekend over de beeldpunten die er helemaal in vallen)
        inside = [expected[-(-top // 4):bottom // 4, -(-left // 4):right // 4] for left, top, right, bottom in boxes]
        zones = [zone(left / (8 * height), top / (4 * height), right / (8 * height), bottom / (4 * height))
                 for left, top, right, bottom in boxes]
        if all((part == 255).any() for part in inside):
            assert np.array_equal(pixels(build_mask(zones, size)), expected), (height, boxes)
            drawn += 1
        else:
            with pytest.raises(ValidationError, match="te smal"):
                build_mask(zones, size)
    assert 60 < drawn < len(sets) - 40  # allebei komt vaak genoeg voor


def test_mask_edge_is_soft_and_inside_the_zone() -> None:
    edge = round(plates.SOFT_EDGE * SIZE[1])
    for zones in (
        [zone(0.31, 0.13, 0.69, 0.66)],
        [zone(0.31, 0.13, 0.69, 0.66), zone(0.31, 0.24, 0.90, 0.93), zone(0.78, 0.07, 0.96, 0.5)],
        [zone(0.4003, 0.2007, 0.6011, 0.7013), zone(0.6011, 0.2007, 0.8019, 0.7013)],  # raken elkaar midden in een beeldpunt
        [zone(0.5, 0.0, 1.0, 1.0)],  # tot aan de rand van de plaat
        [zone(0.30, 0.1, 0.5, 0.9), zone(0.7, 0.1, 0.9, 0.9)],  # twee losse vlakken
    ):
        data = build_mask(zones, SIZE)
        assert data == build_mask(tuple(zones), SIZE)
        with Image.open(io.BytesIO(data)) as image:
            assert (image.format, image.mode, image.size) == ("PNG", "L", SIZE)
        found, union = pixels(data), covered(zones, SIZE)
        # Buiten de vlakken precies zwart, en binnen de vlakken nergens zwart.
        assert (found[~union] == 0).all() and (found[union] > 0).all()
        # De rand is overal zacht: tussen twee beeldpunten nooit een sprong, ook niet in een hoek.
        jump = math.ceil(255 / (edge + 1)) + 1
        assert np.abs(np.diff(found, axis=0)).max() <= jump and np.abs(np.diff(found, axis=1)).max() <= jump
        assert np.array_equal(found, expected_mask(union, edge))


def test_mask_has_no_seam_where_zones_meet() -> None:
    whole = pixels(build_mask([zone(0.35, 0.2, 0.95, 0.9)], SIZE))
    parts = [zone(0.35, 0.2, 0.5123, 0.9), zone(0.5123, 0.2, 0.7, 0.9), zone(0.69, 0.2, 0.95, 0.9)]
    assert np.array_equal(pixels(build_mask(parts, SIZE)), whole)
    assert np.array_equal(pixels(build_mask([*parts, *parts, zone(0.5, 0.4, 0.6, 0.5)], SIZE)), whole)
    # 0,1 + 0,2 is voor de computer niet precies 0,3; ook dan geen naad.
    shifted = [zone(0.35, 0.1, 0.95, 0.1 + 0.2), zone(0.35, 0.3, 0.95, 0.9)]
    assert np.array_equal(pixels(build_mask(shifted, SIZE)), pixels(build_mask([zone(0.35, 0.1, 0.95, 0.9)], SIZE)))


def test_mask_refuses_the_quiet_zone() -> None:
    build_mask([zone(0.30, 0.1, 0.6, 0.9)], SIZE)  # precies op de grens mag
    assert (pixels(build_mask([zone(0.30, 0.1, 0.6, 0.9)], SIZE))[:, : math.ceil(0.30 * 1152)] == 0).all()
    good = zone(0.4, 0.2, 0.8, 0.8)
    for left in (0.2999, 0.0, 0.1):
        with pytest.raises(ValidationError, match="Vlak 2 .*lege zone links; daar komt de tekst"):
            build_mask([good, zone(left, 0.2, 0.8, 0.8)], SIZE)


def test_mask_refuses_what_is_not_a_zone() -> None:
    nan, inf = float("nan"), float("inf")
    for box in ((0.4, 0.2, nan, 0.8), (0.4, -inf, 0.8, 0.8), (0.4, 0.2, inf, 0.8), (0.4, 0.2, True, 0.8), (0.4, 0.2, "1", 0.8),
                (0.4, 0.2, 0.8), None, (0.4, 0.2, 10**400, 0.8)):
        with pytest.raises(ValidationError, match="Vlak 1 .*(gewone getallen|vier getallen)"):
            build_mask([RoomZone("x", "X", box)], SIZE)  # type: ignore[arg-type]
    for box in ((0.4, 0.2, 1.01, 0.8), (0.4, -0.01, 0.8, 0.8)):
        with pytest.raises(ValidationError, match="buiten de plaat"):
            build_mask([zone(*box)], SIZE)
    for box in ((0.8, 0.2, 0.4, 0.8), (0.4, 0.8, 0.8, 0.2), (0.4, 0.2, 0.4, 0.8)):
        with pytest.raises(ValidationError, match="kleiner zijn dan rechts"):
            build_mask([zone(*box)], SIZE)
    with pytest.raises(ValidationError, match="minstens één vlak"):
        build_mask([], SIZE)
    for wrong in (zone(0.4, 0.2, 0.8, 0.8), [(0.4, 0.2, 0.8, 0.8)], "vlak", None, iter([zone(0.4, 0.2, 0.8, 0.8)])):
        with pytest.raises(ValidationError, match="als een lijst met vlakken"):
            build_mask(wrong, SIZE)  # type: ignore[arg-type]


def test_mask_refuses_a_zone_without_a_white_core() -> None:
    edge = round(plates.SOFT_EDGE * SIZE[1])
    narrow, wide_enough = 2 * edge / 1152, (2 * edge + 1) / 1152
    start = 576 / 1152
    with pytest.raises(ValidationError, match="Vlak 2 .*te smal"):
        build_mask([zone(0.7, 0.2, 0.9, 0.9), zone(start, 0.2, start + narrow, 0.9)], SIZE)
    assert pixels(build_mask([zone(start, 0.2, start + wide_enough, 0.9)], SIZE)).max() == 255
    with pytest.raises(ValidationError, match="te smal"):
        build_mask([zone(0.5, 0.5, 0.5001, 0.5001)], SIZE)  # kleiner dan één beeldpunt
    # Een smal strookje dat twee vlakken verbindt, is samen met die vlakken breed genoeg.
    joined = [zone(0.4, 0.2, 0.6, 0.9), zone(0.6, 0.2, 0.6 + narrow / 2, 0.9), zone(0.6 + narrow / 2, 0.2, 0.9, 0.9)]
    assert np.array_equal(pixels(build_mask(joined, SIZE)), pixels(build_mask([zone(0.4, 0.2, 0.9, 0.9)], SIZE)))


# ----------------------------------------------------------------------------
# Terugplakken en natellen
# ----------------------------------------------------------------------------


def masks(size: tuple[int, int], seed: int) -> dict[str, np.ndarray]:
    width, height = size
    rng = np.random.default_rng(seed)
    one = np.zeros((height, width))
    one[height // 2, width // 2] = 255
    return {
        "een vlak": pixels(build_mask([zone(0.4, 0.2, 0.9, 0.9)], size)),
        "helemaal zwart": np.zeros((height, width)),
        "helemaal wit": np.full((height, width), 255),
        "overal grijs": np.full((height, width), 128),
        "één beeldpunt": one,
        "ruis": rng.integers(0, 256, (height, width)),
        "ruis van zwart en wit": rng.integers(0, 2, (height, width)) * 255,
    }


def test_paste_back_changes_nothing_outside_the_zone() -> None:
    for seed, (name, mask) in enumerate(masks(SMALL, 1).items()):
        base, painted = noise(SMALL, 10 + seed), noise(SMALL, 50 + seed)
        report = paste_back(base, painted, grey_mask(mask))
        assert isinstance(report, PasteReport)
        # Nagerekend in de opgeslagen PNG: buiten het vlak precies de basis, in het witte deel precies het schilderwerk.
        ground, paint, found = pixels(base), pixels(painted), pixels(report.png)
        assert np.array_equal(found[mask == 0], ground[mask == 0]), name
        assert np.array_equal(found[mask == 255], paint[mask == 255]), name
        share = mask[..., None] / 255
        assert np.abs(found - (paint * share + ground * (1 - share))).max() <= 1, name  # en in de zachte rand een mengsel
        assert report.changed_outside == 0 == count_changed_outside(base, report.png, grey_mask(mask))
        assert (report.width, report.height) == SMALL == report.painted_size
        assert report.sha256 == hashlib.sha256(report.png).hexdigest()
        outside = mask == 0
        by_model = np.abs(paint - ground).max(axis=2) > plates.MODEL_CHANGE
        assert report.model_changed_outside == pytest.approx(by_model[outside].mean() if outside.any() else 0.0)
        assert paste_back(base, painted, grey_mask(mask)) == report  # dezelfde invoer, hetzelfde resultaat


def test_paste_back_with_the_real_path_of_a_plate() -> None:
    """Kamerplaat, basis, masker, proefschilder, terugplakken: zoals een mockproductie het straks doet."""
    for key in ("LIVING-ROOM-WHOLE-DAY", "CHILD-ROOM-WHOLE-EVENING", "GARDEN-GRASS-CLOSE-DAY", "NONE-PAPER-DAY"):
        view = VIEWS[key]
        base = paper_plate(SIZE) if view.room == NO_ROOM else base_image(proof_plate(view, plate_size("2K")), SIZE)
        mask = build_mask(view.paint_zones[:2], SIZE)
        painted = paint_on_base(base, mask, PaintSpec(*SIZE, seed=key, label="spread 3", ivory_zone=QUIET_ZONE_V2))
        report = paste_back(base, painted, mask)
        outside = pixels(mask) == 0
        assert (pixels(painted)[outside] != pixels(base)[outside]).any(axis=1).mean() > 0.5  # het model bleef er niet af
        assert np.array_equal(pixels(report.png)[outside], pixels(base)[outside])  # en toch is er niets veranderd
        assert report.changed_outside == 0 and 0.01 < report.model_changed_outside < 0.05
        assert (pixels(report.png)[:, : math.ceil(0.30 * SIZE[0])] == PAPER).all()  # links echt leeg


def test_count_reads_the_stored_png(monkeypatch: pytest.MonkeyPatch) -> None:
    base, mask = noise(SMALL, 20), pixels(build_mask([zone(0.4, 0.2, 0.9, 0.9)], SMALL))
    result = pixels(base).copy()
    rng = random.Random(1)
    outside = [tuple(point) for point in np.argwhere(mask == 0)]
    inside = [tuple(point) for point in np.argwhere(mask > 0)]
    for point in rng.sample(outside, 7):  # het kleinste verschil dat er is: één stapje in één kleur
        channel = rng.randrange(3)
        result[(*point, channel)] += 1 if result[(*point, channel)] < 255 else -1
    for point in rng.sample(inside, 40):  # binnen het vlak telt niet mee, ook niet in de zachte rand
        result[point] = 255 - result[point]
    changed = encoded(Image.fromarray(result.astype(np.uint8)))
    assert count_changed_outside(base, changed, grey_mask(mask)) == 7
    assert count_changed_outside(base, base, grey_mask(mask)) == 0
    # Een JPEG verandert vrijwel elk beeldpunt een beetje: dat valt dus op.
    lossy = encoded(Image.fromarray(pixels(base).astype(np.uint8)), "JPEG", quality=95)
    assert count_changed_outside(base, lossy, grey_mask(mask)) > 0.9 * len(outside)
    with pytest.raises(ValidationError, match="niet even groot"):
        count_changed_outside(base, noise((130, 65), 1), grey_mask(mask))

    # paste_back telt in wat er is opgeslagen, niet in het geheugen: gaat het opslaan mis, dan stopt de plaat.
    real = plates._png

    def damaged(picture: Image.Image, fields: dict[str, str]) -> bytes:
        broken = picture.copy()
        broken.putpixel((0, 0), tuple(255 - part for part in broken.getpixel((0, 0))))
        broken.putpixel((1, 0), tuple(255 - part for part in broken.getpixel((1, 0))))
        return real(broken, fields)

    monkeypatch.setattr(plates, "_png", damaged)
    with pytest.raises(ValidationError, match="buiten het vlak nog 2 beeldpunten anders.*gaat niet door"):
        paste_back(base, noise(SMALL, 21), grey_mask(mask))


def test_model_changes_outside_are_reported() -> None:
    ground = np.full((64, 128, 3), 100)
    mask = np.zeros((64, 128))
    mask[:, 64:] = 255
    painted = ground.copy()
    painted[0, :10, 0] = 100 + plates.MODEL_CHANGE + 1  # tien beeldpunten net erboven, in één kleur
    painted[1, :20] = 100 + plates.MODEL_CHANGE  # precies de grens telt nog als ruis
    painted[2, 60:64, 2] = 0  # vier ver eronder
    painted[3:10, 64:] = 0  # in het vlak telt niet mee
    report = paste_back(*(encoded(Image.fromarray(v.astype(np.uint8))) for v in (ground, painted)), grey_mask(mask))
    assert report.model_changed_outside == pytest.approx(14 / (64 * 64))
    assert report.changed_outside == 0
    # Zonder ‘buiten’ is er niets te melden; een schilder die nergens aankomt, geeft precies 0.
    base = encoded(Image.fromarray(ground.astype(np.uint8)))
    assert paste_back(base, noise(SMALL, 1), grey_mask(np.full((64, 128), 1))).model_changed_outside == 0.0
    assert paste_back(base, base, grey_mask(mask)).model_changed_outside == 0.0


def test_a_figure_over_the_edge_is_visible_in_the_numbers() -> None:
    view = VIEWS["LIVING-ROOM-SOFA-FRONT-DAY"]
    base, mask = proof_plate(view, SIZE), build_mask(view.paint_zones[1:2], SIZE)
    outside = pixels(mask) == 0
    share = {}
    for defect in ("", "paint_outside_mask"):
        spec = PaintSpec(*SIZE, seed="rand", label="spread 3", ivory_zone=QUIET_ZONE_V2, defect=defect)
        report = paste_back(base, paint_on_base(base, mask, spec), mask)
        assert np.array_equal(pixels(report.png)[outside], pixels(base)[outside])
        share[defect] = report.model_changed_outside
    assert share[""] < 0.05 < 0.08 < share["paint_outside_mask"]


def test_paste_back_refuses_wrong_ratio_and_too_small() -> None:
    base, mask = paper_plate(SIZE), build_mask([zone(0.4, 0.2, 0.9, 0.9)], SIZE)

    def paste(width: int, height: int) -> PasteReport:
        return paste_back(base, encoded(Image.new("RGB", (width, height), (10, 120, 200))), mask)

    for size in ((1920, 1080), (1600, 1200), (1200, 619), (1236, 600), (576, 1152), (1300, 1300)):  # 16:9, 4:3, 1,94 en 2,06
        with pytest.raises(ValidationError, match="niet 2 op 1: .*De koppeling met het beeldmodel hoort het eerst bij te snijden"):
            paste(*size)
    for size in ((1151, 576), (1152, 575), (1140, 570), (1024, 512)):  # één beeldpunt te weinig is te weinig
        with pytest.raises(ValidationError, match="te klein: .*nooit vergroot"):
            paste(*size)
    for size in (SIZE, (1160, 576), (1152, 585), (2304, 1152), (5440, 2720)):
        report = paste(*size)
        assert (report.width, report.height) == SIZE and report.painted_size == size and report.changed_outside == 0
        found = pixels(report.png)
        assert found.shape == (576, 1152, 3)
        assert tuple(found[300, 800]) == (10, 120, 200) and tuple(found[0, 0]) == PAPER


def test_last_pixels_are_cropped_from_the_middle() -> None:
    base, white = noise(SMALL, 30), grey_mask(np.full((64, 128), 255))
    wide = np.random.default_rng(31).integers(0, 256, (64, 130, 3), dtype=np.uint8)
    assert np.array_equal(pixels(paste_back(base, encoded(Image.fromarray(wide)), white).png), wide[:, 1:129])
    high = np.random.default_rng(32).integers(0, 256, (65, 128, 3), dtype=np.uint8)
    assert np.array_equal(pixels(paste_back(base, encoded(Image.fromarray(high)), white).png), high[:64])


def test_paste_back_refuses_a_wrong_base_or_mask() -> None:
    base, painted = noise(SMALL, 40), noise(SMALL, 41)
    good = grey_mask(np.full((64, 128), 255))
    with pytest.raises(ValidationError, match="De vaste basis is niet 2 op 1"):
        paste_back(noise((120, 64), 1), painted, good)
    for wrong, message in (
        (grey_mask(np.full((65, 130), 255)), "niet even groot"),
        (encoded(Image.new("RGB", SMALL, "white")), "gewone grijstinten"),
        (encoded(Image.new("1", SMALL, 1)), "gewone grijstinten"),
        (encoded(Image.new("LA", SMALL, (255, 255))), "gewone grijstinten"),
        (encoded(Image.new("L", SMALL, 255), "JPEG"), "gewone grijstinten"),
        (encoded(Image.new("L", SMALL, 255), transparency=0), "gewone grijstinten"),
        ("masker", "ontbreekt"),
        (None, "ontbreekt"),
    ):
        with pytest.raises(ValidationError, match=f"Het masker.*{message}"):
            paste_back(base, painted, wrong)  # type: ignore[arg-type]
        with pytest.raises(ValidationError, match=f"Het masker.*{message}"):
            count_changed_outside(base, painted, wrong)  # type: ignore[arg-type]


# ----------------------------------------------------------------------------
# Proefbeelden blijven proefbeelden
# ----------------------------------------------------------------------------


def test_mock_marks_survive_the_paste() -> None:
    view = VIEWS["KITCHEN-TABLE-DAY"]
    base, mask = proof_plate(view, SIZE), build_mask(view.paint_zones, SIZE)
    spec = PaintSpec(*SIZE, seed="p1/spread:3#1", label="spread 3", ivory_zone=QUIET_ZONE_V2, defect="letters")
    painted = paint_on_base(base, mask, spec)
    everything = {"mock": "1", "mock-mark": MOCK_MARK, "mock-label": "spread 3", "mock-seed": "p1/spread:3#1",
                  "mock-defect": "letters", "mock-plate": "KITCHEN-TABLE-DAY"}
    assert notes(paste_back(base, painted, mask).png) == everything
    # Is alleen een van de twee een proefbeeld, dan is het resultaat dat ook.
    real = noise(SIZE, 1)  # hier alleen: een beeld zonder proefvelden
    assert notes(paste_back(base, real, mask).png) == {"mock": "1", "mock-plate": "KITCHEN-TABLE-DAY"}
    assert notes(paste_back(real, painted, mask).png) == {k: v for k, v in everything.items() if k != "mock-plate"}
    assert notes(paste_back(real, noise(SIZE, 2), mask).png) == {}
    # Ook een proefkamer die op maat is gemaakt, blijft herkenbaar.
    assert notes(base_image(proof_plate(view, plate_size("2K")), SIZE)) == notes(base)
    # Andere tekstvelden uit een beeld (een maker, een opdracht) gaan niet mee.
    foreign = PngInfo()
    foreign.add_text("mock", "1")
    foreign.add_text("Author", "iemand")
    foreign.add_text("prompt", "een opdracht")
    marked = noise(SIZE, 3, pnginfo=foreign)
    for data in (base_image(marked, SIZE), paste_back(base, marked, mask).png):
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            assert image.info["mock"] == "1" and not {"Author", "prompt"} & set(image.info)

    # Het zichtbare opschrift staat in het vlak en komt er precies zo uit als het erin ging.
    difference = np.abs(pixels(painted) - pixels(paste_back(base, painted, mask).png)).max(axis=2)
    white = pixels(mask) == 255
    assert (difference[white] == 0).all()


def ink(data: bytes, plain: tuple[int, int, int] = (255, 255, 255)) -> np.ndarray:
    return (pixels(data) == plain).all(axis=2)


def test_proof_plate_is_recognisable_and_has_an_empty_text_zone() -> None:
    seen = set()
    for key, view in VIEWS.items():
        data = proof_plate(view, SIZE)
        assert data == proof_plate(view, SIZE)
        assert notes(data) == {"mock": "1", "mock-plate": key}
        found = pixels(data)
        assert found.shape == (576, 1152, 3)
        assert (found[:, : math.ceil(0.30 * 1152)] == PAPER).all()  # precies papier, tot en met het laatste stukje
        seen.add(hashlib.sha256(found.tobytes()).hexdigest())
        # Het witte bordje met PROEFKAMER: buiten de lege zone, de vouw en de rand.
        rows, columns = np.where(ink(data))
        left, right, top, bottom = columns.min(), columns.max(), rows.min(), rows.max()
        assert right < 0.46 * 1152 or left >= 0.54 * 1152
        assert left >= 0.30 * 1152 and right <= 0.97 * 1152 and top >= 0.03 * 576 and bottom <= 0.97 * 576
        assert right - left > 0.12 * 1152 and bottom - top > 0.07 * 576  # groot genoeg om te lezen
        # Bij een echte kamer staat het bordje buiten elk vlak en elke plek: het overleeft elk masker.
        if view.room != NO_ROOM:
            mask = pixels(build_mask([*view.paint_zones, *view.spots], SIZE))
            assert (mask[top:bottom + 1, left:right + 1] == 0).all()
    assert len(seen) == len(VIEWS)  # elke kijkhoek en elke stand ziet er anders uit
    for key in ("LIVING-ROOM-WHOLE", "CHILD-ROOM-WHOLE"):  # 's avonds is dezelfde kamer donkerder
        day, evening = (pixels(proof_plate(VIEWS[f"{key}-{light}"], SIZE))[:, 600:, :].mean() for light in ("DAY", "EVENING"))
        assert evening < 0.85 * day


def test_proof_plate_refuses_what_it_cannot_mark() -> None:
    view = VIEWS["LIVING-ROOM-WHOLE-DAY"]
    for size in ((64, 32), (20, 10)):
        with pytest.raises(ValidationError, match="niet meer te lezen"):
            proof_plate(view, size)
    with pytest.raises(ValidationError, match="kijkhoek uit de standaard"):
        proof_plate("LIVING-ROOM-WHOLE-DAY", SIZE)  # type: ignore[arg-type]
    crooked = dataclasses.replace(view, paint_zones=(zone(0.2, 0.2, 0.6, 0.6),))
    with pytest.raises(ValidationError, match="liggen niet goed op de plaat"):
        proof_plate(crooked, SIZE)
    # Een zelfgemaakte kijkhoek met tekst die niet te bewaren is: hier geweigerd, niet pas bij het opslaan van de PNG.
    for field in ("label", "plate_key"):
        for text in ("half \ud800", "nul \x00", "twee\nregels", " ", "", None, 3):
            with pytest.raises(ValidationError, match="tekens die niet te bewaren zijn"):
                proof_plate(dataclasses.replace(view, **{field: text}), SIZE)
    assert notes(proof_plate(dataclasses.replace(view, label="Kamer één", plate_key="KAMER-Ω"), SIZE))["mock-plate"] == "KAMER-Ω"


def test_a_plate_at_four_k() -> None:
    """De maat waarop echt gedrukt wordt: 3840 x 1920, de hele weg."""
    size, view = plate_size("4K"), VIEWS["HALL-NURSERY-DOOR-OPEN-DAY"]
    base = proof_plate(view, size)
    mask = build_mask(view.paint_zones, size)
    painted = paint_on_base(base, mask, PaintSpec(*size, seed="groot", label="spread 7", ivory_zone=QUIET_ZONE_V2))
    report = paste_back(base, painted, mask)
    outside = pixels(mask) == 0
    assert (report.width, report.height) == size and report.changed_outside == 0
    assert np.array_equal(pixels(report.png)[outside], pixels(base)[outside])
    assert notes(report.png)["mock-plate"] == view.plate_key and notes(report.png)["mock"] == "1"
    # Een vlak dat straks op een echte kamerplaat is opgemeten, in beeldpunten: geen rij te veel en geen rij te weinig.
    measured = zone(1921 / 3840, 301 / 1920, 3001 / 3840, 1777 / 1920)
    rows, columns = np.where(pixels(build_mask([measured], size)) > 0)
    assert (columns.min(), columns.max(), rows.min(), rows.max()) == (1921, 3000, 301, 1776)
