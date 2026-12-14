"""Een fictief voorbeeldproject om het systeem mee te verkennen.

Alles hierin is verzonnen. De "illustraties" zijn eenvoudige tekeningen die deze code zelf
maakt met Pillow: het zijn **placeholders, geen AI-uitvoer**, en dat staat ook in elk beeld.
Er zitten met opzet een paar afwijkingen in (een sjaal in de verkeerde kleur, een bed aan de
verkeerde kant), zodat je het vergelijken en beoordelen kunt uitproberen.

Dit bestand gebruikt uitsluitend de publieke API van ``kinderboek.core.Backend``, precies zoals
het Production Lab en latere onderdelen dat doen. Het is daarmee ook een leesbaar voorbeeld
van hoe je de backend aanroept.

Gebruik::

    python -m kinderboek.demo
"""

from __future__ import annotations

import io
import math

from PIL import Image, ImageDraw, ImageFont

from .core import Backend
from .core.models import Project

DEMO_TITLE = "Voorbeeld: Mila en de verdwenen ster"
DEMO_ACTOR = "Voorbeeld"
PLACEHOLDER_SOURCE = "Voorbeeldtekening (Pillow-placeholder, geen AI)"
BANNER = "VOORBEELD · getekende placeholder · geen AI-beeld"

SIZE = 768
RED, BLUE, YELLOW = "#C8372D", "#2F5FA8", "#F2C230"


def create_demo_project(backend: Backend, *, actor: str = "") -> Project:
    """Maak het voorbeeldproject aan en geef het terug. Elke aanroep maakt een nieuw project."""
    actor = actor or DEMO_ACTOR
    b = backend
    project = b.projects.create(
        DEMO_TITLE,
        "Fictief voorbeeldproject. Alle gegevens zijn verzonnen; de beelden zijn getekende placeholders "
        "en geen AI-uitvoer.",
        actor=actor,
    )
    pid = project.id

    # --- Story Bible: de drie vaste onderdelen ---------------------------------------------
    b.bible.save_singleton(
        pid,
        "personalization",
        {
            "child_first_name": "Mila",
            "child_age": 6,
            "child_pronouns": "zij / haar",
            "child_birthday": "12 mei",
            "hair": "Bruine krullen tot op de schouders",
            "eyes": "Groen",
            "skin_tone": "Licht getint",
            "distinguishing_features": "Sproeten op de neus",
            "favourite_color": "Geel",
            "favourite_animal": "Vos",
            "favourite_toy": "Knuffelvos Pip",
            "interests": "Sterren kijken, buiten spelen, tekenen",
            "hometown": "Zonnedorp (verzonnen plaats)",
            "companions": "Pip – knuffelvos – gaat overal mee naartoe",
            "occasion": "Zesde verjaardag",
            "giver": "Opa Joris (verzonnen)",
            "dedication": "Voor Mila, die elke avond de sterren telt.",
        },
        change_note="Fictieve voorbeeldgegevens",
        actor=actor,
    )
    b.bible.save_singleton(
        pid,
        "story",
        {
            "book_title": "Mila en de verdwenen ster",
            "target_age": "4–6 jaar",
            "language": "Nederlands",
            "theme": "Durven zoeken en samen delen",
            "tone": "Warm, avontuurlijk en geruststellend",
            "synopsis": "Op een avond mist Mila haar lievelingsster aan de hemel. Samen met knuffelvos Pip "
            "gaat ze met een lantaarn het bos in, vindt de ster tussen de bomen en neemt hem mee naar huis.",
            "structure": "Begin: de ster is weg. Midden: de zoektocht in het bos. Einde: de ster krijgt een plek thuis.",
        },
        actor=actor,
    )
    style = b.bible.save_singleton(
        pid,
        "style",
        {
            "medium": "Zachte aquarel met dunne potloodlijnen",
            "palette": "Warm okergeel, nachtblauw en zacht rood; weinig felle kleuren",
            "linework": "Dun en los, nooit hard zwart",
            "lighting": "Avondlicht met één warme lichtbron",
            "composition": "Rustige composities met het kind duidelijk in beeld",
            "character_rendering": "Ronde vormen, grote ogen, eenvoudige gezichten",
            "format": "Vierkant 1:1",
            "avoid": "Fotorealisme, harde zwarte contouren, tekst in het beeld",
        },
        actor=actor,
    )

    # --- Personages, locaties, objecten ----------------------------------------------------
    mila = b.bible.create_entity(
        pid,
        "character",
        "Mila",
        {
            "role": "Hoofdpersoon",
            "age": "6 jaar",
            "build": "Klein en tenger",
            "hair": "Bruine krullen tot op de schouders",
            "eyes": "Groen",
            "skin_tone": "Licht getint",
            "clothing": "Gele regenjas, rode sjaal, blauwe laarzen",
            "personality": "Nieuwsgierig en dapper, soms een beetje ongeduldig",
        },
        actor=actor,
    )
    # Een tweede versie, zodat de versiegeschiedenis iets laat zien.
    mila = b.bible.update_entity(
        mila.id,
        "Mila",
        {**mila.data, "distinguishing_features": "Sproeten op de neus"},
        change_note="Sproeten toegevoegd (stonden wel bij de personalisatie)",
        actor=actor,
    )
    pip = b.bible.create_entity(
        pid,
        "character",
        "Pip",
        {
            "role": "Dier",
            "build": "Knuffelvos, ongeveer zo groot als Mila's onderarm",
            "skin_tone": "Oranje vacht met een witte staartpunt en witte buik",
            "accessories": "Geen",
            "personality": "Trouwe metgezel; zit meestal onder Mila's arm",
        },
        actor=actor,
    )
    bedroom = b.bible.create_entity(
        pid,
        "location",
        "Mila's slaapkamer",
        {
            "setting": "Binnen",
            "description": "Kleine zolderkamer met een schuin dak",
            "layout": "Bed links onder het raam, nachtkastje rechts naast het bed, deur aan de rechterkant",
            "furniture": "Houten bed met gele deken, blauw nachtkastje met een lamp, rond vloerkleed",
            "colors_materials": "Lichte houten vloer, nachtblauwe muur",
            "lighting": "Avond; warm licht van de lamp op het nachtkastje",
        },
        actor=actor,
    )
    forest = b.bible.create_entity(
        pid,
        "location",
        "Het bos",
        {
            "setting": "Buiten",
            "description": "Donker dennenbos met een smal pad",
            "layout": "Pad in het midden, hoge dennen aan weerszijden",
            "lighting": "Nacht; het enige licht komt van de lantaarn of de ster",
        },
        actor=actor,
    )
    star = b.bible.create_entity(
        pid,
        "object",
        "De ster",
        {
            "description": "Kleine gouden ster die zacht licht geeft",
            "colors_materials": "Goudgeel",
            "size": "Past in één hand van Mila",
            "distinguishing_features": "Precies vijf punten",
        },
        actor=actor,
    )
    lantern = b.bible.create_entity(
        pid,
        "object",
        "De lantaarn",
        {
            "description": "Ouderwetse handlantaarn met een hengsel",
            "colors_materials": "Donkergroen metaal met warm geel licht",
            "owner_place": "Hangt normaal naast de deur van Mila's kamer",
        },
        actor=actor,
    )

    # --- Scènes -----------------------------------------------------------------------------
    scene1 = b.scenes.create(
        pid,
        "De ster is weg",
        "Elke avond telt Mila de sterren. Maar vanavond klopt er iets niet. Haar lievelingsster is weg!",
        "Mila staat op haar bed en kijkt door het raam naar de hemel. Pip zit op de gele deken. "
        "De lamp op het nachtkastje brandt.",
        [mila.id, pip.id, bedroom.id],
        actor=actor,
    )
    scene1 = b.scenes.update(
        scene1.id,
        scene1.title,
        "Elke avond telt Mila de sterren. Maar vanavond klopt er iets niet. “Pip,” fluistert ze, "
        "“mijn lievelingsster is weg!”",
        scene1.illustration_brief,
        scene1.entity_ids,
        change_note="Dialoog toegevoegd",
        actor=actor,
    )
    scene2 = b.scenes.create(
        pid,
        "Op zoek in het bos",
        "Met de lantaarn in haar hand en Pip onder haar arm loopt Mila het donkere bos in.",
        "Mila loopt over het bospad met de lantaarn omhoog. Pip onder haar arm. Hoge dennen aan beide kanten.",
        [mila.id, pip.id, forest.id, lantern.id],
        actor=actor,
    )
    scene3 = b.scenes.create(
        pid,
        "De ster gevonden",
        "Daar, tussen de bomen, ligt iets te gloeien. Het is de ster! Hij past precies in Mila's hand.",
        "Mila knielt op het pad en houdt de gloeiende ster in haar hand. Het licht van de ster verlicht haar gezicht.",
        [mila.id, forest.id, star.id],
        actor=actor,
    )
    scene4 = b.scenes.create(
        pid,
        "Weer thuis",
        "Thuis krijgt de ster een plekje naast het bed. “Welterusten, ster,” zegt Mila. “Welterusten, Pip.”",
        "Mila ligt in bed onder de gele deken, Pip naast haar. De ster ligt op het nachtkastje naast de lamp.",
        [mila.id, pip.id, bedroom.id, star.id],
        actor=actor,
    )

    # --- Prompts met versies ----------------------------------------------------------------
    style_prompt = b.prompts.create(
        pid,
        "Stijl: basis",
        "Kinderboekillustratie in zachte aquarel met dunne potloodlijnen, warm okergeel en nachtblauw, "
        "ronde vormen, eenvoudige gezichten, vierkant formaat.",
        purpose="style",
        negative_text="fotorealistisch, harde zwarte contouren, tekst in beeld",
        settings={"beeldverhouding": "1:1"},
        change_note="Eerste opzet",
        actor=actor,
    )
    b.prompts.set_status(b.prompts.versions(style_prompt.id)[0].id, "approved", actor=actor)

    scene1_prompt = b.prompts.create(
        pid,
        "Scène 1: De ster is weg",
        "Een meisje van 6 met bruine krullen en een gele regenjas staat op haar bed en kijkt door het raam "
        "naar de sterrenhemel. Een knuffelvos zit op de gele deken.",
        scene_id=scene1.id,
        settings={"beeldverhouding": "1:1", "seed": "1234"},
        change_note="Eerste poging",
        actor=actor,
    )
    scene1_v1 = b.prompts.versions(scene1_prompt.id)[0]
    scene1_v2 = b.prompts.add_version(
        scene1_prompt.id,
        "Een meisje van 6 met bruine krullen, een gele regenjas en een RODE sjaal staat op haar bed (bed links "
        "onder het raam) en kijkt door het raam naar de sterrenhemel. Een oranje knuffelvos zit op de gele deken. "
        "Blauw nachtkastje met brandende lamp rechts naast het bed.",
        settings={"beeldverhouding": "1:1", "seed": "1234"},
        change_note="Sjaalkleur en plaats van het bed expliciet benoemd, omdat die in versie 1 fout gingen",
        based_on_version_id=scene1_v1.id,
        actor=actor,
    )
    b.prompts.set_status(scene1_v1.id, "rejected", actor=actor)
    b.prompts.set_status(scene1_v2.id, "approved", actor=actor)

    scene3_prompt = b.prompts.create(
        pid,
        "Scène 3: De ster gevonden",
        "Een meisje van 6 met bruine krullen, gele regenjas en rode sjaal knielt op een bospad en houdt een "
        "kleine gouden ster met vijf punten in haar hand. Donker dennenbos, het licht komt van de ster.",
        scene_id=scene3.id,
        settings={"beeldverhouding": "1:1"},
        change_note="Eerste poging, nog niet beoordeeld",
        actor=actor,
    )
    scene3_v1 = b.prompts.versions(scene3_prompt.id)[0]

    # --- Referentiebeelden (placeholders) ---------------------------------------------------
    def reference(data: bytes, title: str, entity_ids: list[int], notes: str = ""):
        return b.images.import_reference(
            pid,
            data,
            f"{title}.png",
            title=title,
            notes=notes,
            entity_ids=entity_ids,
            generator=PLACEHOLDER_SOURCE,
            actor=actor,
        )

    mila_reference = reference(_draw_character_sheet(), "Mila – referentie", [mila.id], "Gele jas, rode sjaal, blauwe laarzen")
    reference(_draw_bedroom(bed_left=True, lamp=True, child=None), "Slaapkamer – referentie", [bedroom.id], "Bed links, nachtkastje met lamp rechts ernaast")
    reference(_draw_palette(), "Stijl – kleurenpalet", [style.id])

    # --- "Gegenereerde" beelden (placeholders, handmatig geïmporteerd) ----------------------
    def generated(data: bytes, title: str, scene_id: int, version_id: int | None, status: str = "candidate", notes: str = ""):
        return b.images.import_generated(
            pid,
            data,
            f"{title}.png",
            scene_id=scene_id,
            prompt_version_id=version_id,
            generator=PLACEHOLDER_SOURCE,
            generation_settings={"beeldverhouding": "1:1"},
            title=title,
            notes=notes,
            status=status,
            actor=actor,
        )

    failed = generated(
        _draw_bedroom(bed_left=False, lamp=True, child={"scarf": BLUE, "pose": "standing"}, fox=True),
        "Scène 1 – poging 1",
        scene1.id,
        scene1_v1.id,
        status="rejected",
        notes="Mislukte generatie, bewaard als leermateriaal",
    )
    good = generated(
        _draw_bedroom(bed_left=True, lamp=True, child={"scarf": RED, "pose": "standing"}, fox=True),
        "Scène 1 – poging 2",
        scene1.id,
        scene1_v2.id,
    )
    b.images.set_status(good.id, "selected", actor=actor)
    generated(
        _draw_forest(child={"scarf": RED}, fox=True, lantern=True, star_points=None),
        "Scène 2 – poging 1",
        scene2.id,
        None,
    )
    scene3_image = generated(
        # Met opzet fout: blauwe sjaal en een ster met zes punten.
        _draw_forest(child={"scarf": BLUE}, fox=False, lantern=False, star_points=6),
        "Scène 3 – poging 1",
        scene3.id,
        scene3_v1.id,
    )
    generated(
        # Met opzet fout (nog niet vastgelegd): bed rechts en geen lamp.
        _draw_bedroom(bed_left=False, lamp=False, child={"scarf": RED, "pose": "lying"}, fox=True, star=True),
        "Scène 4 – poging 1",
        scene4.id,
        None,
    )

    # --- Beoordelingen en fouten ------------------------------------------------------------
    b.reviews.add_review(
        failed.id,
        "rejected",
        scores={"character": 3, "clothing": 1, "spatial_layout": 1, "style": 3},
        notes="Sjaal is blauw en het bed staat aan de verkeerde kant.",
        reviewer=actor,
    )
    scarf_issue = b.reviews.add_issue(
        failed.id,
        "clothing",
        "high",
        "De sjaal is blauw in plaats van rood.",
        entity_id=mila.id,
        compared_image_id=mila_reference.id,
        reported_by=actor,
    )
    b.reviews.set_issue_status(
        scarf_issue.id,
        "resolved",
        resolution_note="Opgelost door de sjaalkleur expliciet in promptversie 2 te zetten.",
        resolved_in_image_id=good.id,
        actor=actor,
    )
    b.reviews.add_review(
        good.id,
        "approved",
        scores={"character": 4, "clothing": 5, "furniture": 4, "spatial_layout": 5, "style": 4, "story_fidelity": 4},
        notes="Klopt met de beschrijving.",
        reviewer=actor,
    )
    b.reviews.add_issue(
        scene3_image.id,
        "clothing",
        "high",
        "De sjaal is blauw in plaats van rood (zelfde fout als bij scène 1, poging 1).",
        entity_id=mila.id,
        compared_image_id=mila_reference.id,
        reported_by=actor,
    )

    b.snapshots.create(pid, "Beginstand van het voorbeeld", "Automatisch vastgelegd bij het aanmaken", actor=actor)
    return b.projects.get(pid)


# ----------------------------------------------------------------------------
# Tekenen van de placeholders
# ----------------------------------------------------------------------------


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # oudere Pillow zonder schaalbaar standaardlettertype
        return ImageFont.load_default()


def _canvas(background: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (SIZE, SIZE), background)
    return image, ImageDraw.Draw(image)


def _finish(image: Image.Image, draw: ImageDraw.ImageDraw) -> bytes:
    """Zet de waarschuwingsbalk in beeld en geef het resultaat als PNG terug."""
    draw.rectangle((0, SIZE - 46, SIZE, SIZE), fill="#27231E")
    draw.text((SIZE // 2, SIZE - 23), BANNER, fill="#FCFBF8", font=_font(22), anchor="mm")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def _star(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, points: int = 5) -> None:
    corners = []
    for index in range(points * 2):
        angle = math.pi * index / points - math.pi / 2
        r = radius if index % 2 == 0 else radius * 0.45
        corners.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    draw.ellipse((cx - radius * 1.6, cy - radius * 1.6, cx + radius * 1.6, cy + radius * 1.6), fill="#FBE9A6")
    draw.polygon(corners, fill="#F7D048", outline="#C99A1B")


def _child(draw: ImageDraw.ImageDraw, x: int, y: int, *, scarf: str, scale: float = 1.0) -> None:
    """Een eenvoudig figuurtje: x, y is het midden van de voeten."""
    s = scale
    draw.rectangle((x - 30 * s, y - 34 * s, x - 6 * s, y), fill=BLUE)  # laarzen
    draw.rectangle((x + 6 * s, y - 34 * s, x + 30 * s, y), fill=BLUE)
    draw.rounded_rectangle((x - 46 * s, y - 170 * s, x + 46 * s, y - 30 * s), radius=int(18 * s), fill=YELLOW)  # jas
    draw.ellipse((x - 44 * s, y - 262 * s, x + 44 * s, y - 174 * s), fill="#E8B58E")  # hoofd
    for offset in (-40, -20, 0, 20, 40):  # bruine krullen
        draw.ellipse((x + (offset - 20) * s, y - 280 * s, x + (offset + 20) * s, y - 240 * s), fill="#6B4226")
    draw.ellipse((x - 20 * s, y - 226 * s, x - 10 * s, y - 216 * s), fill="#3F7A4A")  # groene ogen
    draw.ellipse((x + 10 * s, y - 226 * s, x + 20 * s, y - 216 * s), fill="#3F7A4A")
    draw.rounded_rectangle((x - 50 * s, y - 182 * s, x + 50 * s, y - 158 * s), radius=int(10 * s), fill=scarf)  # sjaal
    draw.rectangle((x + 20 * s, y - 160 * s, x + 38 * s, y - 104 * s), fill=scarf)


def _fox(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    draw.ellipse((x - 34, y - 40, x + 34, y), fill="#E07A2B")  # lijf
    draw.polygon(((x - 30, y - 34), (x - 18, y - 72), (x - 4, y - 38)), fill="#E07A2B")  # oren
    draw.polygon(((x + 4, y - 38), (x + 18, y - 72), (x + 30, y - 34)), fill="#E07A2B")
    draw.ellipse((x - 12, y - 22, x + 12, y), fill="#FFFFFF")  # buik
    draw.ellipse((x + 26, y - 26, x + 62, y - 6), fill="#E07A2B")  # staart
    draw.ellipse((x + 50, y - 24, x + 66, y - 8), fill="#FFFFFF")


def _draw_character_sheet() -> bytes:
    image, draw = _canvas("#F6EFDD")
    draw.text((SIZE // 2, 50), "Mila: vooraanzicht", fill="#27231E", font=_font(30), anchor="mm")
    _child(draw, SIZE // 2, 640, scarf=RED, scale=1.9)
    return _finish(image, draw)


def _draw_palette() -> bytes:
    image, draw = _canvas("#F6EFDD")
    draw.text((SIZE // 2, 50), "Kleurenpalet", fill="#27231E", font=_font(30), anchor="mm")
    for index, color in enumerate(("#E3A72F", "#1F2F57", "#C8372D", "#F6EFDD", "#5A7D5A")):
        left = 60 + index * 132
        draw.rounded_rectangle((left, 180, left + 116, 560), radius=16, fill=color, outline="#27231E")
    return _finish(image, draw)


def _draw_bedroom(
    *,
    bed_left: bool,
    lamp: bool,
    child: dict | None,
    fox: bool = False,
    star: bool = False,
) -> bytes:
    image, draw = _canvas("#1F2F57")  # nachtblauwe muur
    draw.rectangle((0, 520, SIZE, SIZE), fill="#D9B98A")  # houten vloer
    bed_x = 60 if bed_left else SIZE - 60 - 340
    table_x = bed_x + 360 if bed_left else bed_x - 110
    window_x = bed_x + 60
    draw.rectangle((window_x, 90, window_x + 220, 290), fill="#0E1730", outline="#F6EFDD", width=8)  # raam
    for dx, dy in ((40, 50), (120, 90), (170, 40), (80, 150)):
        draw.ellipse((window_x + dx, 90 + dy, window_x + dx + 8, 90 + dy + 8), fill="#F6EFDD")
    draw.rectangle((bed_x, 470, bed_x + 340, 560), fill="#8A5A2B")  # bed
    draw.rounded_rectangle((bed_x, 430, bed_x + 340, 500), radius=20, fill=YELLOW)  # gele deken
    draw.rectangle((table_x, 470, table_x + 90, 560), fill=BLUE)  # nachtkastje
    if lamp:
        draw.rectangle((table_x + 40, 430, table_x + 50, 470), fill="#8A5A2B")
        draw.polygon(((table_x + 15, 430), (table_x + 75, 430), (table_x + 60, 380), (table_x + 30, 380)), fill="#FBE9A6")
    if star:
        _star(draw, table_x + 20, 455, 16, points=5)
    if child is not None:
        if child.get("pose") == "lying":
            draw.ellipse((bed_x + 30, 392, bed_x + 100, 462), fill="#E8B58E")  # hoofd op het kussen
            draw.ellipse((bed_x + 26, 384, bed_x + 104, 420), fill="#6B4226")
            draw.rounded_rectangle((bed_x + 60, 440, bed_x + 140, 462), radius=8, fill=child["scarf"])
        else:
            _child(draw, bed_x + 170, 440, scarf=child["scarf"], scale=0.9)
    if fox:
        _fox(draw, bed_x + 280, 436)
    return _finish(image, draw)


def _draw_forest(*, child: dict, fox: bool, lantern: bool, star_points: int | None) -> bytes:
    image, draw = _canvas("#12213B")  # nachtlucht
    draw.rectangle((0, 560, SIZE, SIZE), fill="#2B3A2B")  # bosgrond
    draw.polygon(((300, SIZE), (468, SIZE), (410, 560), (358, 560)), fill="#6E5B3E")  # pad
    for x in (70, 190, 590, 700):  # dennen
        draw.rectangle((x - 12, 430, x + 12, 600), fill="#4A3523")
        for level in range(3):
            top = 170 + level * 90
            draw.polygon(((x, top), (x - 90 + level * 8, top + 170), (x + 90 - level * 8, top + 170)), fill="#1F4D3A")
    _child(draw, 384, 640, scarf=child["scarf"], scale=1.1)
    if fox:
        _fox(draw, 300, 560)
    if lantern:
        draw.ellipse((440, 380, 540, 480), fill="#FBE9A6")
        draw.rounded_rectangle((466, 400, 514, 470), radius=8, fill="#2F5D3A", outline="#F7D048", width=4)
    if star_points:
        _star(draw, 470, 480, 34, points=star_points)
    return _finish(image, draw)


def main() -> None:
    backend = Backend()
    project = create_demo_project(backend)
    print(f"Voorbeeldproject aangemaakt: #{project.id} “{project.title}”")
    print(f"Gegevensmap: {backend.data_dir}")
    print("Start het Production Lab met: streamlit run app.py")


if __name__ == "__main__":
    main()
