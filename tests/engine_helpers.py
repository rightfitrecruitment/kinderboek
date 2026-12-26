"""Hulpfuncties voor de tests van de opmaak en de PDF-export (geen fixtures).

De maten hieronder horen bij de standaardspecificatie (de maten uit de portal van de drukker): een
hele pagina is 216 × 216 mm, een illustratie over twee pagina's 426 × 216 mm en een beeld op alleen de
voorkant van het omslag 231 × 254 mm.
"""

from __future__ import annotations

import copy
import dataclasses
import io
import json
import math
import struct
from collections.abc import Sequence
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from kinderboek import engine
from kinderboek.core import Backend, BookExport, ImageRecord, Project, Scene
from kinderboek.core.books import v2_page_kinds
from kinderboek.core.taxonomy import DEFAULT_BOOK_LAYOUT, V2_PAPER_COLOR
from kinderboek.engine import DEFAULT_SPEC, fonts, master_layout, v2_layout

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


@lru_cache(maxsize=None)
def v2_artwork(size: tuple[int, int] = MASTER_150, *, variant: int = 0, empty_until: float = 34.0) -> bytes:
    """Een zelfgemaakt PROEFBEELD voor een boek in Standaard V2: duidelijk géén echte illustratie.

    Links (tot ``empty_until`` procent van de breedte) precies de papierkleur, rechts een gekleurd vlak met een cirkel
    precies in het midden van dat vlak. ``variant`` geeft een andere kleur, en daarmee een ander bestand.
    """
    width, height = size
    image = Image.new("RGB", size, V2_PAPER_COLOR)
    draw = ImageDraw.Draw(image)
    color = ("#C9D6C0", "#D9C7A8", "#BFCBD8", "#E0C0B0", "#D6D2E0", "#CFE0DC", "#E6D3B3", "#C8C4B0", "#DDBFC4", "#B9CDB9")[
        variant % 10
    ]
    left = round(width * empty_until / 100)
    draw.rectangle((left, round(height * 0.06), round(width * 0.98), round(height * 0.94)), fill=color)
    middle, radius = (left + round(width * 0.98)) // 2, height // 12
    draw.ellipse((middle - radius, height // 2 - radius, middle + radius, height // 2 + radius), fill="#8A4B2A")
    font = ImageFont.truetype(str(fonts.FONT_DIR / "Andika-Bold.ttf"), round(height * 0.06))
    draw.text((middle, round(height * 0.80)), "PROEFBEELD", font=font, fill="#27231E", anchor="mm")
    buffer = io.BytesIO()
    image.save(buffer, "PNG", compress_level=1)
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
    """Voeg een scène toe met (tenzij ``size=None``) een gekozen, goedgekeurde illustratie van de gevraagde maat."""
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
    return scene, approve_image(backend, image)


def approve_image(backend: Backend, image: ImageRecord) -> ImageRecord:
    """Een mens (fictief) keurt dit beeld goed.

    Sinds Standaard V2 (ronde 5a) is geen oordeel ook stop: een gedrukt beeld zonder goedkeurende laatste beoordeling
    houdt een vrijgegeven boek en de drukklare bestanden tegen, bij elk boek. Een testboek zonder fouten heeft dus voor
    elk gedrukt beeld een beoordeling. Geeft hetzelfde beeld terug.
    """
    backend.reviews.add_review(image.id, "approved", reviewer=TEST_REVIEWER)
    return image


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
    """Een compleet boekje zonder blokkerende fouten (op het paginaminimum van het echte product na).

    Per indeling een scène met een illustratie van precies de goede maat, een apart omslagbeeld en
    (tenzij ``confirm=False``) bevestigde maten van de drukker. Sinds pakket L2 volgt het boek de inhoud:
    een boekje van een paar pagina's haalt het minimum van het echte product (24) niet en dat houdt alleen
    de drukklare bestanden tegen; tests over iets anders gebruiken daarom ``allow_small_books``.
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
    approve_image(backend, cover)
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
    Net als bij ``make_book`` telt het paginaminimum van het echte product (24) bij een kort boekje wel mee:
    zie ``allow_small_books``.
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
    approve_image(backend, cover)
    backend.books.save_layout(project.id, {**layout, "cover": {"image_id": cover.id}, **settings})
    if confirm:
        confirm_spec(backend)
    return scenes


#: Acht korte teksten voor een testboek in Standaard V2 (over het testgezin van Lucas; geen verhaal van de eigenaar).
V2_TEXTS = (
    "BOEM!\n\nLucas schopt de bal\nover het gras.",
    "Mama zit op de bank.\nLucas klimt erbij.",
    "‘Ik ook!’ roept Lucas.",
    "De bal past onder zijn trui.\n\nMooi rond.",
    "Schuif. Schuif. Duw.\n\nBOINK!\n\nDaar rolt de bal.",
    "Lucas pakt zijn bal van het kleed.",
    "Lucas kruipt onder de arm van mama.",
    "‘Ik ook,’ fluistert Lucas.",
)


def make_v2_book(
    backend: Backend,
    project: Project,
    texts: Sequence[str] = V2_TEXTS,
    *,
    confirm: bool = True,
    emphasis: dict[int, list[dict]] | None = None,
    artwork: bytes | None = None,
    **settings,
) -> list[Scene]:
    """Een compleet boek in Standaard V2 zonder blokkerende fouten: 24 pagina's, met proefbeelden van 2:1.

    Per tekst een scène met een goedgekeurde proefplaat (150 ppi, het minimum van de drukker), een gezinsportret met
    namen, een kaft, vijf dingen om te zoeken (het midden van het gekleurde vlak op de eerste vijf platen), vragen, een
    tekenopdracht en het voorgestelde colofon. ``emphasis`` geeft een scène (op volgorde, vanaf 0) harde of
    fluisterwoorden, ``artwork`` elke plaat een ander beeld, en ``settings`` wijkt af van de opmaak (``portrait={}``
    haalt bijvoorbeeld het portret weg).
    """
    scenes: list[Scene] = []
    for index, text in enumerate(texts):
        data = v2_artwork(variant=index) if artwork is None else artwork
        scene, _image = add_scene(backend, project, f"Plaat {index + 1}", text, data=data)
        scenes.append(scene)
    portrait = approve_image(backend, backend.images.import_generated(project.id, v2_artwork(variant=8), "portret.png"))
    cover = approve_image(backend, backend.images.import_generated(project.id, picture(COVER_150, "#E0C0B0"), "kaft.png"))
    layout = v2_layout(scene.id for scene in scenes)
    for index, words in (emphasis or {}).items():
        layout["scenes"][str(scenes[index].id)]["emphasis"] = words
    layout.update(
        title="Lucas en de bal",
        dedication="Voor Lucas",
        portrait={"image_id": portrait.id, "names": ["mama", "Lucas", "mami"]},
        search={
            "items": [
                {"text": f"ding {number}", "scene_id": scene.id, "x": 0.66, "y": 0.5}
                for number, scene in enumerate(scenes[:5], start=1)
            ]
        },
        talk={"questions": ["Wat zie jij?", "Wie zit er op de bank?"], "drawing_prompt": "Teken jouw eigen bal."},
        cover={**layout["cover"], "image_id": cover.id},
    )
    backend.books.save_layout(project.id, {**layout, **settings})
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


def insert_old_layout(backend: Backend, project_id: int, data: dict, *, keep_typography: bool = False) -> None:
    """Zet een opmaak in de database zoals die er van vóór de typografie-instellingen uitziet.

    De backend schrijft zo'n versie niet meer (opslaan maakt hem altijd compleet); in een bestaande
    database staan ze wel. Met ``keep_typography`` is het een opmaak van ná de typografie-instellingen, maar van vóór
    Standaard V2: zonder boekvorm, en zonder de onderdelen van een V2-boek.
    """
    v2_keys = ("format", "portrait", "search", "talk", "colophon")  # ronde 5a: Standaard V2
    new_keys = v2_keys + (() if keep_typography else ("font_family", "text_color", "text_align", "line_spacing", "text_zone"))
    new_scene_keys = ("emphasis",) + (() if keep_typography else ("text_zone",))
    old = {key: value for key, value in data.items() if key not in new_keys}
    old["scenes"] = {
        key: {name: value for name, value in scene.items() if name not in new_scene_keys}
        for key, scene in data["scenes"].items()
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


#: Wie in de tests exporteert en de maten bevestigt (fictief). Sinds de exportpoort (audit 18-12-2026,
#: bevinding O2) gaat dat niet meer zonder naam.
TEST_ACTOR = "Tester"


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
    # Aangescherpt (bevinding O2): bevestigen kan alleen met de naam van wie bevestigt.
    backend.books.save_print_spec(
        DEFAULT_SPEC.product_id, data, confirmed=True, source_note="test: maten uit de portal", actor=TEST_ACTOR
    )


def allow_small_books(monkeypatch) -> engine.PrintSpec:
    """Een product van de drukker met een minimum van 2 pagina's, voor tests met een boekje van een paar pagina's.

    Sinds pakket L2 volgt het boek de inhoud (ontwerp N4, INT2-SR2-04): een testboekje met één scène heeft 4
    pagina's, en bij het echte product (minimum 24) houdt dat de drukklare bestanden tegen
    (``page_count_below_minimum``). Tests die over iets anders gaan dan het paginaminimum (de export, het
    nameten, de poort) gebruiken daarom dit product: verder precies de standaardspecificatie, en dezelfde code.
    Het paginaminimum zelf testen tests/test_engine_outputs.py en tests/test_engine_layout.py met het echte
    product. ``engine.load_spec`` leest de standaard pas bij het aanroepen, dus dit geldt voor de hele test.
    """
    from kinderboek.engine import printspec

    small = dataclasses.replace(printspec.DEFAULT_SPEC, min_pages=2)
    monkeypatch.setattr(printspec, "DEFAULT_SPEC", small)
    return small


def codes(findings) -> list[str]:
    return [finding.code for finding in findings]


# ----------------------------------------------------------------------------
# De exportpoort van de kern, zonder de engine (audit 18-12-2026, bevinding O1)
# ----------------------------------------------------------------------------


def pdf_document(
    page_sizes_mm: Sequence[tuple[float, float]], label: str = "", *, page_extra: str = "", trailer_extra: str = ""
) -> bytes:
    """Een klein maar echt PDF-bestand: lege pagina's van precies deze maten (breedte, hoogte in mm).

    Met een klassieke xref-tabel, zoals ReportLab die schrijft. ``label`` komt in de metadata, zodat
    elk bestand een eigen inhoud (en dus een eigen hash) krijgt. ``page_extra`` en ``trailer_extra``
    komen letterlijk in elke pagina en in de trailer (om de kern iets vreemds aan te bieden).
    """
    count = len(page_sizes_mm)
    kids = " ".join(f"{3 + number} 0 R" for number in range(count))
    bodies = [b"<< /Type /Catalog /Pages 2 0 R >>", f"<< /Type /Pages /Kids [{kids}] /Count {count} >>".encode()]
    for width, height in page_sizes_mm:
        box = " ".join(f"{round(value * 72 / 25.4, 4)}" for value in (width, height))
        bodies.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {box}] {page_extra}>>".encode())
    bodies.append(f"<< /Title <{label.encode().hex()}> >>".encode())
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(bodies, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    start = len(out)
    out += f"xref\n0 {len(bodies) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += f"trailer\n<< /Size {len(bodies) + 1} /Root 1 0 R /Info {len(bodies)} 0 R {trailer_extra}>>\n".encode()
    out += f"startxref\n{start}\n%%EOF\n".encode()
    return bytes(out)


#: De rugdikte in ``gate_parts``: één regel in de tabel, dus het omslag heeft de basisbreedte.
GATE_SPINE = (24, 200, 6.0)
#: Een fictieve versie van een boek (64 tekens 0-9 en a-f), voor tests van de kern zonder engine.
GATE_FINGERPRINT = "ab" * 32
#: Wie in de tests een boek beoordeelt (fictief).
TEST_REVIEWER = "Beoordelaar (fictief)"


def gate_parts(
    backend: Backend, project_id: int, *, label: str = "", kind: str = "final", fingerprint: str | None = None
) -> dict:
    """Alles wat ``complete_export`` vraagt, voor het boek zoals het nu in de opslag staat, zonder engine.

    Voor tests van de kern en de opslag die een export nodig hebben, maar niet de drukbestanden zelf.
    De PDF's zijn klein maar echt (lege pagina's van precies de maten van de drukker) en de
    verantwoording klopt met de database. LET OP: de controle van de engine (resolutie, past de
    tekst) draait hier niet; het verslag van de controle is leeg. Dat kan de kern niet narekenen (zie
    de kop van core/books.py). De echte weg, ``engine.export_final``, staat in test_integrity_export.py.

    ``kind`` is de soort uitvoer (``final``, ``review`` of ``released``). Een review-PDF en een vrijgegeven
    boek zijn één PDF met de kaft en het binnenwerk op het afgewerkte formaat (plus de kaftpagina apart), met
    een versie van het boek (``fingerprint``, standaard ``GATE_FINGERPRINT``). Het aantal pagina's is hier
    het werkdoel uit de opmaak: de kern rekent het natuurlijke aantal niet zelf uit (dat doet de engine).
    Zonder gekozen kaft noemt de verantwoording geen omslagbeeld (een plaatshouder, alleen goed bij ``review``).
    """
    books = backend.books
    title = label or backend.projects.get(project_id).title
    layout = books.get_layout(project_id)
    data = copy.deepcopy(layout.data) if layout is not None else copy.deepcopy(DEFAULT_BOOK_LAYOUT)
    stored_spec = books.get_print_spec(DEFAULT_SPEC.product_id)
    spec_data = stored_spec.data if stored_spec is not None else {}
    scenes = backend.scenes.list(project_id)
    chosen = {image.scene_id: image for image in backend.images.list(project_id, kind="generated", status="selected")}
    cover_id = data["cover"]["image_id"]
    cover = backend.images.get(cover_id) if cover_id is not None else None  # geen terugval op een scène (N3)
    portrait_id = data["portrait"]["image_id"]  # het gezinsportret van Standaard V2
    portrait = backend.images.get(portrait_id) if portrait_id is not None else None
    page_count = int(data.get("page_count", 24))
    # In Standaard V2 ligt de volgorde van de pagina's vast, en die rekent de kern na.
    kinds = v2_page_kinds(len(scenes)) if data["format"] == "v2" else ("scene",) * page_count
    reading = kind in ("review", "released")
    printer = {key: float(spec_data.get(key, getattr(DEFAULT_SPEC, key))) for key in (
        "page_width_mm", "page_height_mm", "cover_base_width_mm", "cover_height_mm", "cover_wrap_mm"
    )}
    trim = (DEFAULT_SPEC.trim_width_mm, DEFAULT_SPEC.trim_height_mm)
    page = trim if reading else (printer["page_width_mm"], printer["page_height_mm"])
    wrap = trim if reading else (printer["cover_base_width_mm"], printer["cover_height_mm"])
    interior_pages = page_count + 1 if reading else page_count
    interior = pdf_document([page] * interior_pages, f"binnenwerk {kind} {title}")
    cover_pdf = pdf_document([wrap], f"omslag {kind} {title}")
    manifest = {
        "engine_version": 1,
        "kind": kind,
        "project_id": project_id,
        "title": title,
        "page_count": page_count,
        "print_spec": {
            "product_id": DEFAULT_SPEC.product_id,
            "version_id": stored_spec.id if stored_spec is not None else None,
            **printer,
            **spec_data,
            "trim_width_mm": trim[0],
            "trim_height_mm": trim[1],
            "min_pages": DEFAULT_SPEC.min_pages,
            "max_pages": DEFAULT_SPEC.max_pages,
            "page_step": DEFAULT_SPEC.page_step,
            "spine_table": [list(GATE_SPINE)],
        },
        "layout": data,
        "page_plan": {
            "format": data["format"],
            "page_target": page_count,
            "natural_page_count": page_count,
            "pages": [{"page": number, "kind": kind} for number, kind in enumerate(kinds, start=1)],
            "empty_pages": [],
            "below_printer_minimum": page_count < DEFAULT_SPEC.min_pages,
            "layout_version_id": layout.id if layout is not None else None,
        },
        "is_mock": False,
        "notices": [],
        "scenes": [
            {
                "scene_id": scene.id,
                "scene_version_no": scene.version_no,
                "image_id": chosen[scene.id].id if scene.id in chosen else None,
                "image_sha256": chosen[scene.id].sha256 if scene.id in chosen else None,
            }
            for scene in scenes
        ],
        "cover": {
            "image_id": cover.id if cover is not None else None,
            "image_sha256": cover.sha256 if cover is not None else None,
            "width_mm": wrap[0],
            "height_mm": wrap[1],
            "spine_mm": GATE_SPINE[2],
        },
        "portrait": {
            "image_id": portrait.id if portrait is not None else None,
            "image_sha256": portrait.sha256 if portrait is not None else None,
            "names": list(data["portrait"]["names"]),
        },
        "interior_pdf": {"bytes": len(interior), "pages": interior_pages, "page_sizes_mm": [list(page)]},
        "cover_pdf": {"bytes": len(cover_pdf), "pages": 1, "page_sizes_mm": [list(wrap)]},
        "warnings": [],
    }
    parts = {
        "interior_pdf": interior,
        "cover_pdf": cover_pdf,
        "manifest": manifest,
        "check_report": [],
        "layout_version_id": layout.id if layout is not None else None,
        "print_spec_version_id": stored_spec.id if stored_spec is not None else None,
    }
    if reading or fingerprint is not None:
        parts["fingerprint"] = GATE_FINGERPRINT if fingerprint is None else fingerprint
    return parts


def core_export(backend: Backend, project_id: int, *, actor: str = TEST_ACTOR, kind: str = "final", **changes):
    """Een export door de exportpoort van de kern (begin_export + complete_export), zonder engine.

    ``changes`` vervangt onderdelen van ``gate_parts`` (om de kern iets verkeerds aan te bieden).
    """
    attempt = backend.books.begin_export(project_id, actor=actor, kind=kind)
    parts = gate_parts(backend, project_id, kind=kind, fingerprint=changes.get("fingerprint"))
    return backend.books.complete_export(attempt, **{**parts, **changes})


def core_approve(backend: Backend, project_id: int, fingerprint: str = GATE_FINGERPRINT, **review) -> None:
    """Een review-PDF van deze versie (door de kern, zonder engine) en een goedkeuring door een mens (fictief)."""
    core_export(backend, project_id, kind="review", fingerprint=fingerprint)
    backend.books.record_review(project_id, "approved", fingerprint, review.pop("reviewer", TEST_REVIEWER), **review)


def approve_book(backend: Backend, project_id: int, *, reviewer: str = TEST_REVIEWER) -> BookExport:
    """De echte weg naar een goedgekeurd boek: de engine maakt de review-PDF, een mens (fictief) keurt hem goed.

    Sinds pakket L2 (ontwerp N3/N11, GEH-G-5) vragen vrijgeven en drukklaar maken een geldige goedkeuring van
    precies deze versie van het boek. Geeft de review-PDF terug.
    """
    review = engine.export_output(backend, project_id, "review", is_mock=False, actor=TEST_ACTOR)
    backend.books.record_review(project_id, "approved", review.fingerprint, reviewer)
    return review
