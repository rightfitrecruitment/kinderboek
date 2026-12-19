"""Hulpfuncties voor de tests van de opmaak en de PDF-export (geen fixtures).

De maten hieronder horen bij de standaardspecificatie (de maten uit de portal van de drukker): een
hele pagina is 216 × 216 mm, een illustratie over twee pagina's 426 × 216 mm en een beeld op alleen de
voorkant van het omslag 231 × 254 mm.
"""

from __future__ import annotations

import io
import json
import math
import struct
from collections.abc import Sequence
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from kinderboek.core import Backend, ImageRecord, Project, Scene
from kinderboek.engine import DEFAULT_SPEC, fonts, master_layout

#: Pixelmaten die bij 150 DPI (het minimum) precies een pagina of een dubbele pagina vullen.
PAGE_150 = (1276, 1276)
SPREAD_150 = (2516, 1276)
COVER_150 = (1365, 1500)  # een beeld op alleen de voorkant van het omslag
#: Idem bij 300 DPI (de aanbevolen resolutie).
PAGE_300 = (2552, 2552)
SPREAD_300 = (5032, 2552)
COVER_300 = (2729, 3000)

#: Een bewust níét vierkante PDF-pagina voor het binnenwerk: 5 mm afloop links en rechts, 3 mm boven en
#: onder. De maten uit de portal zijn vierkant (216 × 216 mm), en dan valt het niet op als ergens breedte
#: en hoogte (x en y) worden verwisseld. Met deze maten wel.
NOT_SQUARE = {"page_width_mm": 220.0}

#: Een beeld van 2:1 voor de Master-indeling. Het vult de dubbele pagina in de hoogte (216 mm) en is dan
#: 432 mm breed: links en rechts valt 3 mm extra buiten de pagina. Bij 150 en bij 300 DPI.
MASTER_150 = (2552, 1276)
MASTER_300 = (5104, 2552)
#: De ivoren zone van het proefbeeld hieronder (zo ziet de zone er op de pagina uit, gedrukt als JPEG).
MASTER_IVORY = (246, 239, 225)

STORY = "Mila loopt door de tuin. Pip, haar knuffelvos, gaat mee onder haar arm."

_COLORS = ("#2F5D3A", "#1F3B73", "#8A4B2A", "#5B3A7A", "#2C6E7F", "#7A2C3B")


@lru_cache(maxsize=None)
def picture(size: tuple[int, int], color: str = "#2F5D3A", *, pattern: bool = False) -> bytes:
    """Een PNG van de gevraagde maat. Met ``pattern`` staan er verticale strepen in (elke kolom anders)."""
    image = Image.new("RGB", size, color)
    if pattern:
        draw = ImageDraw.Draw(image)
        for x in range(0, size[0], 16):
            shade = (x * 37) % 256
            draw.rectangle((x, 0, x + 7, size[1]), fill=(shade, 255 - shade, (x * 11) % 256))
    buffer = io.BytesIO()
    image.save(buffer, "PNG", compress_level=1)
    return buffer.getvalue()


@lru_cache(maxsize=None)
def master_artwork(size: tuple[int, int] = MASTER_150, *, quiet_until: float = 38.0, variant: int = 0) -> bytes:
    """Een zelfgemaakt PROEFBEELD voor de Master-indeling: duidelijk géén echte illustratie.

    Links een warme ivoren zone (tot ``quiet_until`` procent van de breedte, met een zachte, golvende
    overgang die al een paar procent eerder begint), rechts een "geschilderd" vlak van kleurverlopen met
    een paar grove vormen. Het woord PROEFBEELD staat er groot in, zodat niemand het voor een
    illustratie aanziet. ``variant`` geeft een andere kleur, en daarmee een ander bestand.
    """
    width, height = size
    palettes = [
        ((86, 140, 152), (232, 190, 132), (58, 96, 84)),
        ((118, 112, 168), (238, 176, 150), (70, 78, 120)),
        ((96, 150, 110), (236, 208, 140), (62, 100, 70)),
        ((170, 120, 96), (240, 204, 160), (110, 70, 62)),
    ]
    sky, glow, land = palettes[variant % len(palettes)]

    # Het "schilderij": een klein plaatje met kleurverlopen, zacht opgerekt tot de volle maat.
    small_w, small_h = 96, 48
    small = Image.new("RGB", (small_w, small_h))
    pixels = small.load()
    for y in range(small_h):
        for x in range(small_w):
            down = y / (small_h - 1)
            wave = 0.5 + 0.5 * math.sin(x / 9.0 + down * 4.0)
            mix = min(1.0, max(0.0, down * 0.9 + 0.12 * wave))
            pixels[x, y] = tuple(round(sky[i] * (1 - mix) + glow[i] * mix) for i in range(3))
    art = small.resize(size, Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(art)
    # Grove vormen: een zon en twee heuvels. De linker heuvel loopt door over de vouw (het midden).
    sun, sun_x, sun_y = round(height * 0.13), round(width * 0.78), round(height * 0.24)
    draw.ellipse((sun_x - sun, sun_y - sun, sun_x + sun, sun_y + sun), fill=(250, 232, 180))
    draw.ellipse((round(width * 0.30), round(height * 0.70), round(width * 0.82), round(height * 1.45)), fill=land)
    lighter = tuple(min(255, round(value * 1.25)) for value in land)
    draw.ellipse((round(width * 0.62), round(height * 0.78), round(width * 1.15), round(height * 1.50)), fill=lighter)
    font = ImageFont.truetype(str(fonts.FONT_DIR / "Andika-Bold.ttf"), round(height * 0.085))
    label_x, light = round(width * 0.735), (255, 250, 240)
    draw.text((label_x, round(height * 0.52)), "PROEFBEELD", font=font, fill=light, anchor="mm")
    small_font = ImageFont.truetype(str(fonts.FONT_DIR / "Andika-Regular.ttf"), round(height * 0.032))
    note = "geen illustratie · alleen om de opmaak te testen"
    draw.text((label_x, round(height * 0.60)), note, font=small_font, fill=light, anchor="mm")

    # De ivoren zone: volledig dekkend tot een paar procent vóór ``quiet_until``, daarna een zachte,
    # golvende overgang naar het schilderij (zoals een natuurlijk geschilderde rand).
    mask_w, mask_h = 256, 128
    mask = Image.new("L", (mask_w, mask_h))
    mask_pixels = mask.load()
    start, end = (quiet_until - 6.0) / 100, (quiet_until + 5.0) / 100
    for y in range(mask_h):
        # De golf schuift de rand alleen naar rechts: links van ``start`` blijft het ivoor overal dekkend.
        shift = 0.012 * (1 + math.sin(y / 7.0)) + 0.006 * (1 + math.sin(y / 2.3 + 1.0))
        for x in range(mask_w):
            t = (x / (mask_w - 1) - shift - start) / (end - start)
            t = min(1.0, max(0.0, t))
            mask_pixels[x, y] = round(255 * (1 - t * t * (3 - 2 * t)))
    ivory = Image.new("RGB", size, MASTER_IVORY)
    art.paste(ivory, (0, 0), mask.resize(size, Image.Resampling.BICUBIC))
    buffer = io.BytesIO()
    art.save(buffer, "PNG", compress_level=1)
    return buffer.getvalue()


def encoded(image: Image.Image, image_format: str = "PNG", **options) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, image_format, **options)
    return buffer.getvalue()


def grey16_png(size: tuple[int, int], value: int = 30000) -> bytes:
    """Een PNG met grijswaarden van 16 bits per pixel (middengrijs bij de standaardwaarde)."""
    return encoded(Image.frombytes("I;16", size, struct.pack("<H", value) * (size[0] * size[1])))


def wide_gamut_profile() -> bytes:
    """Een klein ICC-kleurprofiel met de kleurruimte van Adobe RGB (1998): níét sRGB.

    Zelf opgebouwd (ICC-versie 2, matrixprofiel), zodat de tests geen profielbestand van buiten nodig hebben.
    """

    def fixed(value: float) -> bytes:
        return struct.pack(">i", round(value * 65536))

    def xyz(x: float, y: float, z: float) -> bytes:
        return b"XYZ " + bytes(4) + fixed(x) + fixed(y) + fixed(z)

    name = b"Testprofiel breed kleurbereik\0"
    description = b"desc" + bytes(4) + struct.pack(">I", len(name)) + name + bytes(78)
    curve = b"curv" + bytes(4) + struct.pack(">IH", 1, round(563 / 256 * 256)) + bytes(2)  # gamma 2,2
    tags = [
        (b"desc", description),
        (b"cprt", b"text" + bytes(4) + b"test\0"),
        (b"wtpt", xyz(0.9642, 1.0, 0.8249)),
        (b"rXYZ", xyz(0.60974, 0.31111, 0.01947)),
        (b"gXYZ", xyz(0.20528, 0.62567, 0.06087)),
        (b"bXYZ", xyz(0.14919, 0.06322, 0.74457)),
        (b"rTRC", curve),
        (b"gTRC", curve),
        (b"bTRC", curve),
    ]
    table, body, offset = b"", b"", 128 + 4 + 12 * len(tags)
    for signature, data in tags:
        data += bytes(-len(data) % 4)
        table += signature + struct.pack(">II", offset, len(data))
        body += data
        offset += len(data)
    header = (
        struct.pack(">I", offset) + b"lcms" + struct.pack(">I", 0x02100000) + b"mntrRGB XYZ "
        + struct.pack(">6H", 2026, 12, 14, 0, 0, 0) + b"acspAPPL" + bytes(24)
        + fixed(0.9642) + fixed(1.0) + fixed(0.8249) + b"lcms" + bytes(44)
    )
    assert len(header) == 128
    return header + struct.pack(">I", len(tags)) + table + body


def add_scene(
    backend: Backend,
    project: Project,
    title: str = "Scène",
    text: str = STORY,
    *,
    size: tuple[int, int] | None = SPREAD_150,
    color: str = "#2F5D3A",
    data: bytes | None = None,
) -> tuple[Scene, ImageRecord | None]:
    """Voeg een scène toe met (tenzij ``size=None``) een gekozen illustratie van de gevraagde maat."""
    scene = backend.scenes.create(project.id, title, text)
    if size is None and data is None:
        return scene, None
    image = backend.images.import_generated(
        project.id,
        data if data is not None else picture(size, color),
        "beeld.png",
        scene_id=scene.id,
        status="selected",
    )
    return scene, image


def set_layout(backend: Backend, project: Project, scenes: dict[int, dict] | None = None, **settings) -> None:
    """Sla de opmaak op; ``scenes`` is {scene_id: {"template": ...}}."""
    backend.books.save_layout(project.id, {**settings, "scenes": scenes or {}})


def make_book(
    backend: Backend,
    project: Project,
    templates: Sequence[str] = ("spread",),
    *,
    dpi: int = 150,
    confirm: bool = True,
    text: str = STORY,
    **settings,
) -> list[Scene]:
    """Een compleet boekje zonder blokkerende fouten.

    Per indeling een scène met een illustratie van precies de goede maat, een apart omslagbeeld en
    (tenzij ``confirm=False``) bevestigde maten van de drukker.
    """
    sizes = {150: (PAGE_150, SPREAD_150, COVER_150), 300: (PAGE_300, SPREAD_300, COVER_300)}[dpi]
    scenes: list[Scene] = []
    layouts: dict[int, dict] = {}
    for index, template in enumerate(templates, start=1):
        size = sizes[1] if template == "spread" else sizes[0]
        color = _COLORS[(index - 1) % len(_COLORS)]  # elke scène een eigen kleur, dus een eigen bestand
        scene, _image = add_scene(backend, project, f"Scène {index}", text, size=size, color=color)
        scenes.append(scene)
        layouts[scene.id] = {"template": template}
    cover = backend.images.import_generated(project.id, picture(sizes[2], "#1B2A4E"), "omslag.png")
    set_layout(backend, project, layouts, cover={"image_id": cover.id}, **settings)
    if confirm:
        confirm_spec(backend)
    return scenes


def make_master_book(
    backend: Backend,
    project: Project,
    texts: Sequence[str] = (STORY,),
    *,
    dpi: int = 150,
    confirm: bool = True,
    zones: dict[int, dict] | None = None,
    artwork: bytes | None = None,
    **settings,
) -> list[Scene]:
    """Een boekje volgens de Master zonder blokkerende fouten: per tekst een scène met een proefbeeld van 2:1.

    De opmaak is ``engine.master_layout`` (EB Garamond 20 pt, donkerbruin, links uitgelijnd); ``settings``
    wijkt daar per instelling van af en ``zones`` geeft een scène (op volgorde, vanaf 0) een eigen tekstvak.
    ``artwork`` is een ander beeld voor elke scène (standaard: het proefbeeld met een ivoren zone).
    """
    size, cover_size = {150: (MASTER_150, COVER_150), 300: (MASTER_300, COVER_300)}[dpi]
    scenes: list[Scene] = []
    for index, text in enumerate(texts):
        data = master_artwork(size, variant=index) if artwork is None else artwork
        scene, _image = add_scene(backend, project, f"Scène {index + 1}", text, data=data)
        scenes.append(scene)
    layout = master_layout(scene.id for scene in scenes)
    for index, zone in (zones or {}).items():
        layout["scenes"][str(scenes[index].id)]["text_zone"] = zone
    cover = backend.images.import_generated(project.id, picture(cover_size, "#1B2A4E"), "omslag.png")
    backend.books.save_layout(project.id, {**layout, "cover": {"image_id": cover.id}, **settings})
    if confirm:
        confirm_spec(backend)
    return scenes


def stored_layouts(backend: Backend, project_id: int) -> list[dict]:
    """De versies van de opmaak precies zoals ze in de database staan, oudste eerst."""
    with backend.db.read() as conn:
        rows = conn.execute(
            "SELECT data FROM book_layout_versions WHERE project_id = ? ORDER BY version_no", (project_id,)
        ).fetchall()
    return [json.loads(row["data"]) for row in rows]


def insert_old_layout(backend: Backend, project_id: int, data: dict) -> None:
    """Zet een opmaak in de database zoals die er van vóór de typografie-instellingen uitziet.

    De backend schrijft zo'n versie niet meer (opslaan maakt hem altijd compleet); in een bestaande
    database staan ze wel.
    """
    new_keys = ("font_family", "text_color", "text_align", "line_spacing", "text_zone")
    old = {key: value for key, value in data.items() if key not in new_keys}
    old["scenes"] = {
        key: {name: value for name, value in scene.items() if name != "text_zone"} for key, scene in data["scenes"].items()
    }
    with backend.db.write() as conn:
        version_no = conn.execute(
            "SELECT COALESCE(MAX(version_no), 0) + 1 FROM book_layout_versions WHERE project_id = ?", (project_id,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO book_layout_versions (project_id, version_no, data, change_note, created_by, created_at)"
            " VALUES (?, ?, ?, '', '', '2026-12-14T00:00:00.000Z')",
            (project_id, version_no, json.dumps(old)),
        )


def confirm_spec(backend: Backend, **dimensions: float) -> None:
    """Bevestig de maten van de drukker (in tests: de standaardmaten, tenzij anders opgegeven)."""
    data = {
        "page_width_mm": DEFAULT_SPEC.page_width_mm,
        "page_height_mm": DEFAULT_SPEC.page_height_mm,
        "cover_base_width_mm": DEFAULT_SPEC.cover_base_width_mm,
        "cover_height_mm": DEFAULT_SPEC.cover_height_mm,
        "cover_wrap_mm": DEFAULT_SPEC.cover_wrap_mm,
        **dimensions,
    }
    backend.books.save_print_spec(DEFAULT_SPEC.product_id, data, confirmed=True, source_note="test: maten uit de portal")


def codes(findings) -> list[str]:
    return [finding.code for finding in findings]
