"""Het boek maken: gegevens ophalen, opmaken, controleren, PDF's maken en een export vastleggen.

Dit is de ingang van de Production Engine voor opmaak en PDF. Elke interface (nu het Production
Lab, later de webshop of de orchestrator) roept deze functies aan met de centrale backend.
De engine heeft geen eigen opslag: lezen en vastleggen gaat altijd via ``Backend``.

De stappen, van gegevens naar drukker:

    build_plan()      scènes + gekozen illustraties + opmaak + beoordelingen  ->  pagina's + bevindingen
    render_*()        pagina's  ->  PDF (preview, proef, review of drukkwaliteit)
    export_output()   één van de drie soorten uitvoer maken, nameten en vastleggen (``taxonomy.EXPORT_KINDS``):

        review     de review-PDF: de kaft en daarna elke pagina op het afgewerkte formaat, om het boek te
                   lezen en te beoordelen. Kan altijd zodra er verhaaltekst is: zonder bevestigde maten,
                   zonder goedkeuring, zonder kaft (dan met de plaatshouder "Nog geen kaft gekozen").
        released   het vrijgegeven boek: hetzelfde, maar alleen van precies de versie die een mens heeft
                   goedgekeurd (``backend.books.record_review``), met een gekozen kaft.
        final      de drukklare bestanden (binnenwerk en omslag met afloop, ``export_final``): als vrijgegeven,
                   én bevestigde maten, én een aantal pagina's dat de drukker maakt; nooit van mockinhoud.

Vastleggen gaat door de exportpoort van de kern: een exportpoging (``backend.books.begin_export``)
die de engine afrondt (``complete_export``) of afsluit (``block_export``, ``fail_export``). De kern
controleert bij het afronden alles nog eens zelf; de engine kan een export dus niet "doordrukken".
Elke poging blijft bewaard, ook een tegengehouden poging (met de redenen).
"""

from __future__ import annotations

import contextlib
import copy
import functools
import hashlib
import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from PIL import Image

from ..core import Backend, BookExport, BookLayout, ImageRecord, KinderboekError, Scene, ValidationError
from ..core.books import ExportRefused, confirmed_by_name
from ..core.filestore import PREVIEW_PX
from ..core.models import ExportAttempt
from ..core.taxonomy import (
    BOOK_FORMATS,
    DEFAULT_BOOK_LAYOUT,
    DEFAULT_SCENE_LAYOUT,
    EXPORT_KINDS,
    LAYOUT_SETTING_LABELS,
    MOCK_BANNER_TEXT,
    MOCK_GENERATOR_PREFIX,
    V2_BOOK_LAYOUT,
    V2_SCENE_LAYOUT,
    V2_TEMPLATE,
)
from . import imaging
from .checks import (
    COVER_IMAGE_PROBLEMS,
    ERROR,
    IMAGE_PROBLEMS,
    PAPER_CHECK_REGION,
    PAPER_DISTANCE,
    PORTRAIT_PROBLEMS,
    Finding,
    blocks_output,
    check_book,
    scene_label,
)
from .layout import (
    BANNER_MAX_SHARE,
    V2_PAPER,
    BookInput,
    InteriorLayout,
    Page,
    SceneInput,
    artwork_region,
    banner_height_mm,
    banner_text,
    build_cover,
    build_interior,
    names_line,
    review_pages,
    v2_layout,
)
from .pdf import MISSING_IMAGE_LABEL, PdfReport, inspect_pdf, page_texts, render_pdf, verify_pdf
from .printspec import load_spec
from .typeset import print_text

#: Verhoog dit getal als de opmaakregels zo veranderen dat een bestaand boek er anders uit gaat zien.
#: 2: tekst wordt vóór het zetten opgeschoond (onzichtbare tekens, bijzondere spaties en regeleinden).
#: 3: de maten van de drukker uit de portal (binnenwerk 216 × 216 mm, omslag 478 × 254 mm, omvouw 19 mm), en
#:    een te groot beeld wordt verkleind tot de geadviseerde pixelmaat (naar boven afgerond, niet een pixel minder).
#: 4: de typografie (lettertype, tekstkleur, uitlijning, regelafstand) en het tekstvak staan in de opmaak en dus in
#:    de vingerafdruk en de verantwoording van een export; de Master-indeling ("master_spread") en EB Garamond
#:    (gezet met de letterparen uit het lettertype) zijn erbij gekomen. Een bestaande opmaak zonder deze
#:    instellingen wordt gezet zoals altijd (Andika, zwart, gecentreerd): de pagina's zelf veranderen niet.
#: 5: het aantal pagina's volgt de inhoud (het paginaplan): geen lege pagina's meer om het werkdoel uit de opmaak
#:    te halen, een slotpagina alleen met een slottekst, en hooguit één lege pagina voor een even aantal. Zonder
#:    gekozen kaft komt er geen illustratie uit het boek op het omslag. De vingerafdruk telt de bevestiging van
#:    de maten niet meer mee (ontwerp N2). Nieuw: de review-PDF en het vrijgegeven boek (kaft en binnenwerk op
#:    het afgewerkte formaat), en de controle op de leesbaarheid van tekst op zijn ondergrond.
#: 6: de boekvorm Standaard V2 (Liberation Serif, 24 vaste pagina's, het gezinsportret) is erbij gekomen, en een beeld
#:    zonder oordeel of met het oordeel "Aanpassen" houdt vrijgeven en drukken tegen. De pagina's van een bestaand boek
#:    veranderen niet.
ENGINE_VERSION = 6

#: Vanaf deze breedte-hoogteverhouding is een beeld "liggend" en krijgt het standaard twee pagina's.
WIDE_IMAGE_RATIO = 1.4

PREVIEW_MAX_DPI = 100.0
#: De review-PDF is om te lezen en te beoordelen, niet om te drukken: scherp genoeg op elk scherm.
REVIEW_MAX_DPI = 150.0

#: Wat niet meetelt in de vingerafdruk: of en door wie de maten zijn bevestigd. Een bevestiging maakt een
#: nieuwe versie van de maten (een ander nummer) zonder dat er een pagina verandert; een goedkeuring van het
#: boek blijft dan geldig (ontwerp N2). De maten zelf (de geometrie) tellen wel. N2 noemt alleen
#: ``dimensions_confirmed`` en ``source_note``; ``version_id`` en ``version_no`` horen er voor hetzelfde doel bij,
#: want ook die veranderen bij elke bevestiging (afwijking van de letter van N2, gemeld bij pakket L2).
UNFINGERPRINTED_SPEC_KEYS = frozenset({"dimensions_confirmed", "source_note", "version_id", "version_no"})

#: Hoe lang een melding (``notices``) mag zijn; ze komt op elke pagina.
MAX_NOTICE_LENGTH = 200


class ExportBlocked(ValidationError):
    """Er zijn blokkerende fouten: er wordt geen export gemaakt.

    ``attempt`` is de afgesloten exportpoging (status "tegengehouden"); die staat in het logboek.
    ``kind`` is de soort uitvoer (``taxonomy.EXPORT_KINDS``).
    """

    def __init__(self, findings: list[Finding], attempt: ExportAttempt | None = None, kind: str = "final") -> None:
        self.findings = findings
        self.attempt = attempt
        self.kind = kind
        count = len(findings)
        what = "1 blokkerende fout" if count == 1 else f"{count} blokkerende fouten"
        logged = f" Poging #{attempt.id} staat met de redenen in het logboek." if attempt is not None else ""
        subject = {"final": "De definitieve export", "review": "De review-PDF", "released": "Het vrijgeven"}.get(
            kind, "De export"
        )
        super().__init__(f"{subject} is tegengehouden: {what}. Los die eerst op.{logged}")


@dataclass(frozen=True)
class BookPlan:
    """Het opgemaakte boek: alle pagina's, het omslag en wat de controle ervan vindt."""

    book: BookInput
    interior: InteriorLayout
    cover: Page
    findings: tuple[Finding, ...]
    fingerprint: str  # verandert zodra íéts verandert dat het boek anders maakt

    @property
    def page_count(self) -> int:
        return len(self.interior.pages)

    @property
    def errors(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.blocking]

    @property
    def warnings(self) -> list[Finding]:
        return [finding for finding in self.findings if not finding.blocking]

    @property
    def can_export(self) -> bool:
        return not self.errors

    @property
    def is_mock(self) -> bool:
        """Staat er mockinhoud in het boek? Een beeld van een mock (``generator`` "mock:...") maakt het boek mock (N9)."""
        return bool(mock_images(self.book))

    def findings_for(self, numbers: tuple[int, ...]) -> list[Finding]:
        """De bevindingen die bij deze pagina's horen (0 = omslag)."""
        return [finding for finding in self.findings if finding.page in numbers]


# ----------------------------------------------------------------------------
# Opmaak: wat geldt er nu?
# ----------------------------------------------------------------------------


def current_settings(backend: Backend, project_id: int) -> tuple[dict, BookLayout | None]:
    """De opmaak die nu geldt, compleet gemaakt voor alle huidige scènes.

    Is er nog niets opgeslagen, of is er een scène bijgekomen, dan krijgt die een standaardindeling:
    een liggend beeld over twee pagina's, een ander beeld op de rechterpagina met de tekst links.
    """
    saved = backend.books.get_layout(project_id)
    scenes = backend.scenes.list(project_id)
    selected = _selected_images(backend, project_id)
    return _complete_settings(saved.data if saved else None, scenes, selected), saved


def _complete_settings(saved: dict | None, scenes: list[Scene], selected: dict[int, ImageRecord]) -> dict:
    settings = copy.deepcopy(saved if saved is not None else DEFAULT_BOOK_LAYOUT)
    # Een opmaak van vóór de typografie-instellingen krijgt de waarden waarmee die boeken zijn gezet.
    is_v2 = settings.get("format") == "v2"
    for key, value in (V2_BOOK_LAYOUT if is_v2 else DEFAULT_BOOK_LAYOUT).items():
        settings.setdefault(key, copy.deepcopy(value))
    stored = settings.get("scenes", {})
    settings["scenes"] = {
        str(scene.id): dict(
            stored.get(str(scene.id))
            or (copy.deepcopy(V2_SCENE_LAYOUT) if is_v2 else default_scene_layout(selected.get(scene.id)))
        )
        for scene in scenes
    }
    return settings


def default_scene_layout(image: ImageRecord | None) -> dict:
    layout = copy.deepcopy(DEFAULT_SCENE_LAYOUT)
    if image is not None and image.height > 0 and image.width / image.height < WIDE_IMAGE_RATIO:
        layout["template"] = "image_right"
    return layout


@dataclass(frozen=True)
class FormatChange:
    """De opmaak van een boek in een andere boekvorm, en wat er bij die overstap wel en niet meegaat.

    Er is nog niets opgeslagen: dat doet ``backend.books.save_layout(project_id, change.layout)``. De opmaak van nu
    blijft dan als eerdere versie bewaard.
    """

    layout: dict
    kept: tuple[str, ...] = ()  # wat er was ingevuld en meegaat, in gewone taal
    left_behind: tuple[str, ...] = ()  # wat er was ingevuld en niet meegaat


#: De teksten van een boek die in elke boekvorm passen.
_KEPT_TEXTS = ("title", "subtitle", "dedication", "back_text")


def change_format(backend: Backend, project_id: int, book_format: str) -> FormatChange:
    """Zet de opmaak die nu geldt over naar een andere boekvorm (``taxonomy.BOOK_FORMATS``).

    De titel, de ondertitel, de opdracht, de tekst op de achterkant en het kaftbeeld (met zijn indeling en de plaats
    van de titel) gaan mee. Naar Standaard V2 begint de rest bij ``v2_layout``: de letter en de maten liggen vast, en de
    kleuren van de kaft zijn het voorstel van Standaard V2. Naar vrij krijgt elke scène weer een indeling die bij haar
    beeld past; het portret, "Zoek mee" en de andere vaste onderdelen bestaan daar niet.
    """
    if not isinstance(book_format, str) or book_format not in BOOK_FORMATS:
        raise ValidationError(f"Onbekende boekvorm. Kies een van deze: {', '.join(BOOK_FORMATS.values())}.")
    old, _saved = current_settings(backend, project_id)
    if old["format"] == book_format:
        return FormatChange(old)
    selected = _selected_images(backend, project_id)
    automatic = {key: default_scene_layout(selected.get(int(key))) for key in old["scenes"]}
    if book_format == "v2":
        layout, was = v2_layout(old["scenes"]), DEFAULT_BOOK_LAYOUT
        carried = ("image_id", "layout", "title_place")
        scenes_lost = "indeling per scène" if old["scenes"] != automatic else ""
    else:
        layout, was = {**copy.deepcopy(DEFAULT_BOOK_LAYOUT), "scenes": automatic}, V2_BOOK_LAYOUT
        carried = tuple(old["cover"])
        scenes_lost = "harde en fluisterwoorden" if any(scene["emphasis"] for scene in old["scenes"].values()) else ""
    layout.update({key: old[key] for key in _KEPT_TEXTS})
    layout["cover"].update({key: old["cover"][key] for key in carried})

    kept = [LAYOUT_SETTING_LABELS[key] for key in _KEPT_TEXTS if old[key]]
    if old["cover"]["image_id"] is not None:
        kept.append("kaftbeeld")
    # Alleen wat iemand zelf had gekozen of ingevuld, telt als "gaat niet mee".
    lost = [
        label
        for key, label in LAYOUT_SETTING_LABELS.items()
        if key not in ("format", "cover", "scenes") and old[key] not in (was[key], layout[key])
    ]
    if any(old["cover"][key] not in (was["cover"][key], layout["cover"][key]) for key in ("color", "title_style")):
        lost.append("kleur en titelstijl van de kaft")
    if scenes_lost:
        lost.append(scenes_lost)
    return FormatChange(layout, tuple(kept), tuple(lost))


def _selected_images(backend: Backend, project_id: int) -> dict[int, ImageRecord]:
    images = backend.images.list(project_id, kind="generated", status="selected")
    return {image.scene_id: image for image in images if image.scene_id is not None}


# ----------------------------------------------------------------------------
# Plan
# ----------------------------------------------------------------------------


def build_plan(backend: Backend, project_id: int) -> BookPlan:
    """Maak het boek op en controleer het. Er wordt niets opgeslagen en nog geen PDF gemaakt."""
    book = _gather(backend, project_id)
    interior = build_interior(book)
    cover = build_cover(book, len(interior.pages))
    reviews = backend.books.review_state(project_id, _printed_image_ids(book))
    backgrounds = _text_backgrounds(backend, (*interior.pages, cover))
    findings = check_book(book, interior, cover, reviews, backgrounds, _filled_text_boxes(backend, interior.pages))
    # Beoordelingen veranderen niets aan hoe het boek eruitziet, dus niet aan de vingerafdruk.
    return BookPlan(book, interior, cover, tuple(findings), _fingerprint(book))


def page_plan(plan: BookPlan) -> dict:
    """Het paginaplan van het boek: welke pagina's, in welke volgorde, en hoe dat zich verhoudt tot de doelen.

    ``page_target`` is het werkdoel uit de opmaak (bijvoorbeeld 24), ``natural_page_count`` het aantal
    pagina's dat de inhoud vraagt (zo wordt het boek, zonder opvullen), ``empty_pages`` de pagina's die leeg
    blijven, ``below_printer_minimum`` of de drukker dit aantal nog niet maakt (dan wachten alleen de
    drukklare bestanden), ``format`` de boekvorm. Zo staat het in de verantwoording van elke export
    (``manifest["page_plan"]``).
    """
    interior = plan.interior
    pages: list[dict] = []
    for page in interior.pages:
        entry: dict = {"page": page.number, "kind": page.kind}
        if page.scene_id is not None:
            entry["scene_id"] = page.scene_id
        pages.append(entry)
    return {
        "format": plan.book.settings["format"],
        "page_target": interior.requested_pages,
        "natural_page_count": len(interior.pages),
        "pages": pages,
        "empty_pages": list(interior.blank_pages),
        "below_printer_minimum": len(interior.pages) < plan.book.spec.min_pages,
        "layout_version_id": plan.book.layout_version_id,
    }


def mock_images(book: BookInput) -> list[tuple[ImageRecord, str]]:
    """De beelden in het boek die een mock maakte (``taxonomy.MOCK_GENERATOR_PREFIX``), met waar ze staan."""
    found: list[tuple[ImageRecord, str]] = []
    for item in book.scenes:
        if item.image is not None and item.image.generator.startswith(MOCK_GENERATOR_PREFIX):
            found.append((item.image, scene_label(item.scene)))
    for other, where in ((book.portrait_image, "Gezinsportret"), (book.cover_image, "Omslag")):
        if other is not None and other.generator.startswith(MOCK_GENERATOR_PREFIX):
            if all(image.id != other.id for image, _where in found):
                found.append((other, where))
    return found


def _printed_image_ids(book: BookInput) -> list[int]:
    """De beelden die in het boek komen: de illustraties van de scènes, het gezinsportret en het omslagbeeld.

    De ronde uitsneden van "Zoek mee" komen uit de illustraties van de scènes: die staan er dus al bij.
    """
    ids = [item.image.id for item in book.scenes if item.image is not None]
    ids += [image.id for image in (book.portrait_image, book.cover_image) if image is not None]
    return ids


def _gather(backend: Backend, project_id: int) -> BookInput:
    project = backend.projects.get(project_id)
    saved = backend.books.get_layout(project_id)
    scenes = backend.scenes.list(project_id)
    selected = _selected_images(backend, project_id)
    settings = _complete_settings(saved.data if saved else None, scenes, selected)

    story = backend.bible.get_singleton(project_id, "story")
    personalization = backend.bible.get_singleton(project_id, "personalization")
    story_title = str(story.data.get("book_title", "")) if story else ""
    bible_dedication = str(personalization.data.get("dedication", "")) if personalization else ""

    scene_inputs: list[SceneInput] = []
    for scene in scenes:
        image, problem, notes = _usable(backend, selected.get(scene.id))
        scene_inputs.append(SceneInput(scene, settings["scenes"][str(scene.id)], image, problem, notes))

    cover_image, cover_problem, cover_notes = _chosen(backend, project_id, settings["cover"]["image_id"])
    portrait: tuple[ImageRecord | None, str, tuple[str, ...]] = (None, "", ())
    if settings["format"] == "v2":  # alleen een boek in Standaard V2 heeft een gezinsportret
        portrait = _chosen(backend, project_id, settings["portrait"]["image_id"])

    spec = load_spec(backend)
    if spec.dimensions_confirmed and not confirmed_by_name(backend.books.get_print_spec(spec.product_id)):
        # Een oude bevestiging zonder naam telt niet (bevinding O2): dan is bevestigen nog nodig.
        spec = replace(spec, dimensions_confirmed=False)

    return BookInput(
        project=project,
        spec=spec,
        settings=settings,
        layout_version_id=saved.id if saved else None,
        # Een tekst van alleen onzichtbare tekens is leeg: dan geldt de volgende bron.
        title=print_text(settings["title"]) or print_text(story_title) or project.title,
        subtitle=settings["subtitle"],
        dedication=print_text(settings["dedication"]) or bible_dedication,
        closing_text=settings["closing_text"],
        back_text=settings["back_text"],
        scenes=tuple(scene_inputs),
        cover_image=cover_image,
        cover_image_problem=cover_problem,
        cover_image_notes=cover_notes,
        portrait_image=portrait[0],
        portrait_image_problem=portrait[1],
        portrait_image_notes=portrait[2],
    )


def _chosen(backend: Backend, project_id: int, image_id: int | None) -> tuple[ImageRecord | None, str, tuple[str, ...]]:
    """Het beeld dat een mens voor het omslag of als gezinsportret koos: (beeld of None, waarom niet, bijzonderheden).

    De kaft is een apart ontworpen beeld dat een mens kiest (``layout["cover"]["image_id"]``). Zonder keuze
    is er geen kaft: er komt nooit vanzelf een illustratie uit het boek op (ontwerp N3). Is er wél een beeld
    gekozen, dan komt dát beeld op het omslag of geen enkel: is de keuze gearchiveerd of afgekeurd, dan is
    dat een blokkerende fout, en er wordt nooit stilletjes een ander beeld gedrukt. Voor het gezinsportret
    (``layout["portrait"]["image_id"]``) geldt precies hetzelfde.
    """
    if image_id is None:
        return None, "none_selected", ()
    try:
        image = backend.images.get(image_id)
    except KinderboekError:
        return None, "chosen_gone", ()
    if image.project_id != project_id or image.is_archived:
        return None, "chosen_gone", ()
    if image.status == "rejected":
        return None, "chosen_rejected", ()
    return _usable(backend, image)


def _usable(backend: Backend, image: ImageRecord | None) -> tuple[ImageRecord | None, str, tuple[str, ...]]:
    """Kan dit beeld gebruikt worden? Geeft (beeld of None, reden waarom niet, bijzonderheden).

    Dit loopt bij elke opbouw van het boek en is daarom goedkoop: bestaat het bestand, is het nog
    even groot als bij het importeren, en is de kop leesbaar. De volledige controle (de hash van
    elk bestand narekenen) gebeurt bij elke export, zie ``_changed_sources``.
    """
    if image is None:
        return None, "none_selected", ()
    if not backend.images.file_exists(image):
        return None, "file_missing", ()
    path = backend.images.path(image)
    try:
        if path.stat().st_size != image.byte_size:
            return None, "file_changed", ()
        notes = imaging.source_notes(path)
    except imaging.UnsupportedImage:
        return None, "unsupported_format", ()
    except imaging.READ_ERRORS:
        return None, "file_unreadable", ()
    return image, "", notes


def _text_backgrounds(backend: Backend, pages: Sequence[Page]) -> dict[tuple[int, int], float]:
    """Meet onder elk tekstblok dat op een illustratie staat hoe licht de illustratie daar is.

    Per tekstblok (paginanummer, volgnummer op de pagina): de gemiddelde relatieve luminantie van de
    beeldpunten precies onder het blok (``layout.artwork_region``, de uitsnede verrekend), gemeten in de
    verkleinde kopie uit de cache van de bestandsopslag. Tekst op een vlak of op papier heeft geen meting
    nodig. ``checks`` beoordeelt het contrast (INT2-SR2-02). Een beeld dat niet te lezen is, wordt
    overgeslagen: dat meldt de controle van het boek al.
    """
    measured: dict[tuple[int, int], float] = {}
    for page in pages:
        for index, text in enumerate(page.texts):
            on_panel = any(panel.color is not None and panel.box.intersect(text.box) is not None for panel in page.panels)
            if not text.lines or on_panel:
                continue
            for placed in page.images:
                region = artwork_region(placed, text.box)
                if region is None:
                    continue
                luminance = _luminance_under(backend, placed.image, region)
                if luminance is not None:
                    measured[(page.number, index)] = luminance
                break
    return measured


def _luminance_under(backend: Backend, image: ImageRecord, region: tuple[float, float, float, float]) -> float | None:
    try:
        path = backend.images.preview(image, PREVIEW_PX)
        stat = path.stat()
        return _region_luminance(str(path), stat.st_mtime_ns, stat.st_size, tuple(round(value, 6) for value in region))
    except (imaging.UnsupportedImage, KinderboekError, *imaging.READ_ERRORS):
        return None


@functools.lru_cache(maxsize=1024)
def _region_luminance(path: str, _mtime: int, _size: int, region: tuple[float, ...]) -> float:
    """De gemiddelde luminantie van een stuk van een beeld; onthouden zolang het bestand niet verandert."""
    return imaging.region_tone(_loaded(path, _mtime, _size), region).luminance  # type: ignore[arg-type]


def _filled_text_boxes(backend: Backend, pages: Sequence[Page]) -> dict[int, float]:
    """Meet bij Standaard V2 op elke plaat en op het portret hoeveel van het tekstvak geen leeg papier is (0..1).

    Per plaat het nummer van haar linkerpagina. Gemeten in het bronbeeld zelf, op twee stukken: het vak waar de tekst
    gedrukt wordt, en het stuk dat de eigenaar meet bij het keuren van een plaat (``checks.PAPER_CHECK_REGION``). Het
    hoogste telt. Een beeld dat niet te lezen is, wordt overgeslagen: dat meldt de controle van het boek al.
    """
    measured: dict[int, float] = {}
    for page in pages:
        if page.template != V2_TEMPLATE or not page.images or not page.guides.text_zones:
            continue
        placed = page.images[0]
        printed = artwork_region(placed, page.guides.text_zones[0])
        regions = (PAPER_CHECK_REGION, *([tuple(round(value, 6) for value in printed)] if printed else []))
        try:
            path = backend.images.path(placed.image)
            stat = path.stat()
            measured[page.number] = _filled_share(str(path), stat.st_mtime_ns, stat.st_size, regions)
        except (imaging.UnsupportedImage, KinderboekError, *imaging.READ_ERRORS):
            continue
    return measured


@functools.lru_cache(maxsize=1024)
def _filled_share(path: str, _mtime: int, _size: int, regions: tuple[tuple[float, float, float, float], ...]) -> float:
    """Het grootste deel dat in een van deze stukken geen papierkleur is; onthouden zolang het bestand niet verandert."""
    image = imaging.load_rgb(Path(path))
    return max(imaging.share_beside_color(image, region, V2_PAPER, PAPER_DISTANCE) for region in regions)


@functools.lru_cache(maxsize=4)
def _loaded(path: str, _mtime: int, _size: int) -> Image.Image:
    image = imaging.load_rgb(Path(path))
    image.load()
    return image


def _changed_sources(backend: Backend, plan: BookPlan) -> list[Finding]:
    """Reken van elk beeld dat in het boek komt de hash na: is het nog het geïmporteerde bestand?

    Zo komt er nooit een ander of beschadigd bestand in een export dan in de verantwoording staat.
    Dit leest elk bestand helemaal en gebeurt daarom alleen bij een export.
    """
    states: dict[str, str] = {}

    def changed(image: ImageRecord | None) -> bool:
        if image is None:
            return False
        if image.sha256 not in states:
            states[image.sha256] = backend.files.check(image.sha256, image.file_ext)
        return states[image.sha256] != "ok"

    found: list[Finding] = []
    for item, placement in zip(plan.book.scenes, plan.interior.placements, strict=True):
        if changed(item.image):
            found.append(
                Finding(ERROR, "image_missing", IMAGE_PROBLEMS["file_changed"], scene_label(item.scene), placement.pages[0], item.scene.id)
            )
    if changed(plan.book.portrait_image):
        found.append(Finding(ERROR, "portrait_missing", PORTRAIT_PROBLEMS["file_changed"], "Gezinsportret", 2))
    if changed(plan.book.cover_image):
        found.append(Finding(ERROR, "cover_image_missing", COVER_IMAGE_PROBLEMS["file_changed"], "Omslag", 0))
    return found


def _fingerprint(book: BookInput) -> str:
    def image_key(image: ImageRecord | None) -> list | None:
        return None if image is None else [image.id, image.sha256, image.width, image.height]

    payload = {
        "engine": ENGINE_VERSION,
        # De maten van de drukker, zonder of en door wie ze zijn bevestigd (N2).
        "spec": {key: value for key, value in book.spec.to_dict().items() if key not in UNFINGERPRINTED_SPEC_KEYS},
        "settings": book.settings,
        "texts": [book.title, book.subtitle, book.dedication, book.closing_text, book.back_text],
        "scenes": [
            [item.scene.id, item.scene.title, item.scene.story_text, item.layout, image_key(item.image), item.image_problem]
            for item in book.scenes
        ],
        "cover": [image_key(book.cover_image), book.cover_image_problem],
        "portrait": [image_key(book.portrait_image), book.portrait_image_problem],
    }
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------
# PDF's
# ----------------------------------------------------------------------------


def render_interior(backend: Backend, plan: BookPlan, *, quality: str = "print", proof: bool = False) -> bytes:
    """Het binnenwerk als PDF: losse pagina's, in leesvolgorde."""
    return _render(backend, plan, plan.interior.pages, "Binnenwerk", quality, proof)


def render_cover(backend: Backend, plan: BookPlan, *, quality: str = "print", proof: bool = False) -> bytes:
    """Het omslag als PDF: één pagina met achterkant, rug en voorkant."""
    return _render(backend, plan, (plan.cover,), "Omslag", quality, proof)


def reading_pages(plan: BookPlan, *, is_mock: bool = False, notices: Sequence[str] = ()) -> tuple[Page, ...]:
    """De pagina's van een review-PDF of vrijgegeven boek: de kaft, dan het binnenwerk, op het afgewerkte formaat.

    Met mockinhoud (``is_mock``, of een beeld van een mock in het boek) staat op elke pagina
    "MOCK - geen echte productie"; elke melding uit ``notices`` staat er ook op elke pagina.
    """
    return review_pages(
        plan.book,
        plan.interior,
        plan.cover,
        banners=output_banners(is_mock=is_mock or plan.is_mock, notices=notices),
        cover_note=_cover_note(plan.book),
    )


def output_banners(*, is_mock: bool, notices: Sequence[str] = ()) -> tuple[str, ...]:
    """De opschriften op elke pagina van een review-PDF of vrijgegeven boek (N9, N11)."""
    return ((MOCK_BANNER_TEXT,) if is_mock else ()) + tuple(notices)


def render_reading(
    backend: Backend, plan: BookPlan, *, kind: str = "review", is_mock: bool = False, notices: Sequence[str] = ()
) -> tuple[bytes, bytes]:
    """Een review-PDF of vrijgegeven boek: (het hele boek als één PDF, de kaftpagina alleen).

    Elke pagina op het afgewerkte formaat van het boek. De review-PDF is om te lezen (``REVIEW_MAX_DPI``);
    het vrijgegeven boek heeft de beelden op drukresolutie.
    """
    pages = reading_pages(plan, is_mock=is_mock, notices=notices)
    quality = "review" if kind == "review" else "print"
    label = EXPORT_KINDS.get(kind, "Review-PDF")
    return (
        _render(backend, plan, pages, label, quality, False),
        _render(backend, plan, pages[:1], f"{label} · kaft", quality, False),
    )


def _cover_note(book: BookInput) -> str:
    """Waarom de kaft in een review-PDF een plaatshouder is, als er wél een kaft gekozen is."""
    if book.cover_image is not None or book.cover_image_problem in ("", "none_selected"):
        return ""
    return COVER_IMAGE_PROBLEMS.get(book.cover_image_problem, "")


def _render(backend: Backend, plan: BookPlan, pages, part: str, quality: str, proof: bool) -> bytes:
    spec = plan.book.spec
    if quality == "print":
        source, max_dpi, jpeg_quality = backend.images.path, float(spec.dpi_target), imaging.JPEG_QUALITY_PRINT
    elif quality == "review":
        source, max_dpi, jpeg_quality = backend.images.path, REVIEW_MAX_DPI, imaging.JPEG_QUALITY_PREVIEW
    elif quality == "preview":
        # Verkleinde kopieën uit de cache van de bestandsopslag: snel, en ruim genoeg voor het scherm.
        def source(image: ImageRecord):
            return backend.images.preview(image, PREVIEW_PX)

        max_dpi, jpeg_quality = PREVIEW_MAX_DPI, imaging.JPEG_QUALITY_PREVIEW
    else:
        raise ValueError(f"Onbekende kwaliteit: {quality!r}")
    return render_pdf(
        pages,
        source,
        title=plan.book.title or plan.book.project.title,
        subject=f"{part} · {spec.product_name}",
        max_dpi=max_dpi,
        jpeg_quality=jpeg_quality,
        proof=proof,
    )


def measure(plan: BookPlan, interior_pdf: bytes, cover_pdf: bytes) -> tuple[PdfReport, PdfReport, list[Finding]]:
    """Meet de twee gemaakte PDF-bestanden na en vergelijk ze met de drukspecificatie."""
    spec = plan.book.spec
    interior_report = inspect_pdf(interior_pdf)
    cover_report = inspect_pdf(cover_pdf)
    findings = verify_pdf(
        interior_report,
        what="Binnenwerk",
        expected_pages=plan.page_count,
        expected_width_mm=spec.page_width_mm,
        expected_height_mm=spec.page_height_mm,
        max_file_mb=spec.max_file_mb,
    )
    findings += verify_pdf(
        cover_report,
        what="Omslag",
        expected_pages=1,
        expected_width_mm=spec.cover_width_mm(plan.page_count),
        expected_height_mm=spec.cover_height_mm,
        max_file_mb=spec.max_file_mb,
    )
    return interior_report, cover_report, findings


def measure_reading(plan: BookPlan, book_pdf: bytes, cover_pdf: bytes) -> tuple[PdfReport, PdfReport, list[Finding]]:
    """Meet een review-PDF of vrijgegeven boek na: de kaft plus elke pagina, alles op het afgewerkte formaat."""
    spec = plan.book.spec
    book_report = inspect_pdf(book_pdf)
    cover_report = inspect_pdf(cover_pdf)
    findings = verify_pdf(
        book_report,
        what="Binnenwerk",
        expected_pages=plan.page_count + 1,
        expected_width_mm=spec.trim_width_mm,
        expected_height_mm=spec.trim_height_mm,
        max_file_mb=spec.max_file_mb,
    )
    findings += verify_pdf(
        cover_report,
        what="Omslag",
        expected_pages=1,
        expected_width_mm=spec.trim_width_mm,
        expected_height_mm=spec.trim_height_mm,
        max_file_mb=spec.max_file_mb,
    )
    return book_report, cover_report, findings


# ----------------------------------------------------------------------------
# De tekst in het PDF-bestand, letter voor letter
# ----------------------------------------------------------------------------


def check_exact_text(plan: BookPlan, interior_pdf: bytes) -> list[Finding]:
    """Staat in het PDF-bestand letter voor letter de tekst van het boek? Per pagina (ontwerp §5.2).

    De tekst wordt uit het bestand gelezen met een andere bibliotheek (``pdf.page_texts``, pypdf) en
    vergeleken met wat de opmaak op die pagina zet, en die opmaak met de tekst van de scènes en het boek.
    Opschoning vóór het vergelijken, aan beide kanten hetzelfde: ``typeset.print_text`` (de tekst zoals hij
    gedrukt wordt), en daarna telt alleen of er wit tussen twee tekens staat, niet hoeveel of welk soort:
    de regeleinden van de opmaak, spaties en harde spaties tellen dus niet. Elk ander teken telt.

    Welk bestand het is, volgt uit het aantal pagina's:

    - zoveel als het binnenwerk: het binnenwerk van de drukklare bestanden. Daar staat alleen de tekst van
      het boek op.
    - één meer: een review-PDF of vrijgegeven boek (eerst de kaft, dan het binnenwerk). Daar kan bovenaan
      elke pagina de gele balk staan met "MOCK - geen echte productie" en meldingen zoals "Gemaakt met
      voorlopige standaarden" (N9, N11). Die balk wordt herkend: het is de tekst die ná de eigen tekst van
      een pagina staat (de balk wordt als laatste getekend) en die op elke pagina dezelfde is. Staat er op
      één pagina een andere balk, dan is dat een afwijking op die pagina. Een boek met mockinhoud moet de
      balk hebben, en die begint met "MOCK - geen echte productie" (anders ``mock_banner_missing``).

    De letterlijke tekst van een melding kent deze controle niet (die staat niet in het boek, maar in de
    verantwoording van de export). ``export_output`` weet welke meldingen hij zette en vergelijkt bij elke
    export ook de balk letter voor letter. Een ander aantal pagina's wordt gemeld, zonder verder te vergelijken.
    """
    return _text_findings(plan, interior_pdf, None)


def comparable_text(text: str) -> str:
    """Tekst zoals ``check_exact_text`` hem vergelijkt: ``print_text``, en alle wit als één spatie."""
    return " ".join(print_text(text).split())


def _text_findings(plan: BookPlan, pdf: bytes, drawn: Sequence[Page] | None) -> list[Finding]:
    """De vergelijking van ``check_exact_text``.

    ``drawn``: de pagina's die precies zo getekend zijn, met de balk erop (``export_output`` weet dat); dan
    telt ook elke letter van de balk. ``None``: afleiden uit het aantal pagina's, en een balk herkennen.
    """
    try:
        found = page_texts(pdf)
    except ValueError as exc:
        return [Finding(ERROR, "text_unreadable", f"{exc} De tekst kan niet worden gecontroleerd.", "PDF")]
    recognise = drawn is None and len(found) == len(plan.interior.pages) + 1
    if drawn is None:
        drawn = _plain_reading_pages(plan) if recognise else plan.interior.pages
    if len(found) != len(drawn):
        return [
            Finding(
                ERROR,
                "text_page_count",
                f"Het PDF-bestand heeft {len(found)} pagina's en de opmaak {len(drawn)}: de tekst kan niet per "
                "pagina worden vergeleken.",
                "PDF",
            )
        ]
    own = [comparable_text(" ".join(_drawn_lines(page))) for page in drawn]
    actual = [comparable_text(text) for text in found]
    band = _recognised_band(own, actual) if recognise else ""
    findings: list[Finding] = []
    for number, (page, text, read) in enumerate(zip(drawn, own, actual, strict=True), start=1):
        expected = " ".join(part for part in (text, band) if part)
        if expected != read:
            findings.append(_text_difference(page, number, expected, read))
    mock = comparable_text(MOCK_BANNER_TEXT)
    if recognise and plan.is_mock and band != mock and not band.startswith(mock + " "):
        findings.append(
            Finding(
                ERROR,
                "mock_banner_missing",
                f"Dit boek heeft mockinhoud (gesimuleerd), maar de pagina's van dit PDF-bestand dragen niet "
                f"“{mock}”. Een boek met mockinhoud mag nooit voor een echte productie kunnen doorgaan.",
                "PDF",
            )
        )
    findings += _layout_text_problems(plan, drawn)
    return findings


def _plain_reading_pages(plan: BookPlan) -> tuple[Page, ...]:
    """De pagina's van een review-PDF of vrijgegeven boek zonder de balk (``reading_pages`` zonder opschriften)."""
    return review_pages(plan.book, plan.interior, plan.cover, cover_note=_cover_note(plan.book))


def _recognised_band(own: Sequence[str], actual: Sequence[str]) -> str:
    """De tekst van de balk bovenaan een review-PDF, zoals die in het bestand staat ("" als er geen balk is).

    ``pdf.render_pdf`` tekent de balk na al het andere op de pagina (hij ligt erbovenop), dus pypdf leest hem
    als laatste. Per pagina telt wat er ná de eigen tekst staat; de balk is wat de meeste pagina's daar hebben
    (bij gelijke stand die van de eerste van die pagina's). Een pagina waarvan de eigen tekst al niet klopt,
    telt niet mee: die meldt ``check_exact_text`` als afwijking.
    """
    counts: dict[str, int] = {}
    for text, read in zip(own, actual, strict=True):
        if read == text:
            rest = ""
        elif not text:
            rest = read
        elif read.startswith(text + " "):
            rest = read[len(text) + 1 :]
        else:
            continue
        counts[rest] = counts.get(rest, 0) + 1
    return max(counts, key=counts.__getitem__, default="")


def _drawn_lines(page: Page) -> list[str]:
    """De tekst die ``pdf.render_pdf`` op deze pagina zet, in de volgorde waarin hij getekend wordt."""
    lines: list[str] = []
    if page.grey_placeholder:
        lines.append(MISSING_IMAGE_LABEL)
    for text in (*page.texts, *page.overlay_texts):
        lines.extend(line.text for line in text.lines)
    return lines


def _text_difference(page: Page, number: int, expected: str, actual: str) -> Finding:
    at = next(
        (index for index, (one, other) in enumerate(zip(expected, actual)) if one != other),
        min(len(expected), len(actual)),
    )

    def around(text: str) -> str:
        start = max(0, at - 20)
        part = text[start : at + 30]
        return ("…" if start else "") + part + ("…" if at + 30 < len(text) else "") if part else "(niets)"

    return Finding(
        ERROR,
        "text_mismatch",
        f"Pagina {number} van het PDF-bestand ({page.label}): de tekst wijkt af van de opmaak, vanaf teken {at + 1}. "
        f"Verwacht: “{around(expected)}”; in het bestand: “{around(actual)}”.",
        page.label,
        0 if page.kind in ("cover", "front") else page.number,
        page.scene_id,
    )


#: Hoe een pagina in de melding hieronder heet.
PAGE_TITLES = {
    "title": "de titelpagina",
    "closing": "de slotpagina",
    "portrait": "het gezinsportret",
    "search": "“Zoek mee”",
    "talk": "“Samen praten”",
    "drawing": "de tekenpagina",
    "colophon": "het colofon",
}


def _layout_text_problems(plan: BookPlan, drawn: Sequence[Page]) -> list[Finding]:
    """Staat de tekst van elke scène en van de andere pagina's volledig en letter voor letter in de opmaak?"""
    book = plan.book
    settings = book.settings
    findings: list[Finding] = []

    def placed(pages: Sequence[Page], role: str) -> str:
        return " ".join(line.text for page in pages for text in page.texts if text.role == role for line in text.lines)

    for item in book.scenes:
        pages = [page for page in drawn if page.scene_id == item.scene.id and page.kind == "scene"]
        if not pages:
            continue
        expected, actual = comparable_text(item.story_text), comparable_text(placed(pages, "story"))
        if expected != actual:
            findings.append(
                Finding(
                    ERROR,
                    "text_not_as_written",
                    f"De verhaaltekst van {scene_label(item.scene)} staat niet letter voor letter in de opmaak. "
                    f"Verwacht: “{_short(expected)}”; in de opmaak: “{_short(actual)}”.",
                    scene_label(item.scene),
                    pages[0].number,
                    item.scene.id,
                )
            )
    checks = [("title", "title", book.title), ("subtitle", "title", book.subtitle)]
    if book.is_v2:
        checks += [
            ("dedication", "portrait", book.dedication),
            ("names", "portrait", names_line(settings["portrait"]["names"])),
            ("search", "search", " ".join(item["text"] for item in settings["search"]["items"])),
            ("talk", "talk", " ".join(settings["talk"]["questions"])),
            ("drawing_prompt", "drawing", settings["talk"]["drawing_prompt"]),
            ("colophon", "colophon", settings["colophon"]),
        ]
    else:
        checks += [("dedication", "title", book.dedication), ("closing", "closing", book.closing_text)]
    for role, kind, source in checks:
        pages = [page for page in drawn if page.kind == kind]
        if not pages:
            continue
        expected, actual = comparable_text(source), comparable_text(placed(pages, role))
        if expected != actual:
            findings.append(
                Finding(
                    ERROR,
                    "text_not_as_written",
                    f"De tekst ({role}) van {PAGE_TITLES[kind]} staat niet letter voor letter in de opmaak. "
                    f"Verwacht: “{_short(expected)}”; in de opmaak: “{_short(actual)}”.",
                    pages[0].label,
                    pages[0].number,
                )
            )
    return findings


def _short(text: str, limit: int = 80) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


# ----------------------------------------------------------------------------
# Wat een soort uitvoer tegenhoudt
# ----------------------------------------------------------------------------


def output_blockers(
    backend: Backend,
    plan: BookPlan,
    kind: str,
    *,
    is_mock: bool = False,
    notices: Sequence[str] = (),
) -> list[Finding]:
    """Wat deze soort uitvoer nu tegenhoudt (leeg: de export kan). Dezelfde regel als ``export_output``.

    - ``review``: alleen een boek zonder scènes, zonder één woord verhaal of met maten die niet kloppen
      (``checks.REVIEW_BLOCKING``);
    - ``released``: elke blokkerende fout behalve onbevestigde maten en het paginaminimum
      (``checks.FINAL_ONLY``), en een geldige goedkeuring van precies deze versie (``plan.fingerprint``);
    - ``final``: elke blokkerende fout, een geldige goedkeuring, geen mockinhoud, geen meldingen, en het
      nieuwste vrijgegeven boek heeft geen meldingen (ontwerp N11, O-25).

    Bij elke soort: een boek met een beeld van een mock dat niet als mock is gemarkeerd (``is_mock``),
    wordt tegengehouden (N9), anders zou "MOCK - geen echte productie" er niet op staan. Bij ``review`` en
    ``released``: de gele balk met MOCK en meldingen mag het boek niet onleesbaar maken (``_banner_findings``).
    """
    kind = _output_kind(kind)
    found = [finding for finding in plan.findings if blocks_output(finding, kind)]
    mock = mock_images(plan.book)
    if mock and not is_mock:
        image, where = mock[0]
        more = f" (en nog {len(mock) - 1} andere)" if len(mock) > 1 else ""
        found.append(
            Finding(
                ERROR,
                "mock_not_declared",
                f"Afbeelding #{image.id} is gemaakt door een mock ({image.generator}){more}, maar de export is niet als "
                "mock gemarkeerd. Een boek met mockinhoud draagt op elke pagina “MOCK - geen echte productie”.",
                where,
            )
        )
    if kind != "final":
        found += _banner_findings(plan, output_banners(is_mock=is_mock or bool(mock), notices=notices))
    if kind != "review":
        found += _approval_findings(backend, plan, kind)
    if kind == "final":
        if is_mock or mock:
            found.append(
                Finding(
                    ERROR,
                    "mock_final",
                    "Dit boek is gemaakt met mockinhoud (gesimuleerd, geen echte productie). Daar komen nooit "
                    "drukklare bestanden van.",
                )
            )
        if notices:
            found.append(
                Finding(
                    ERROR,
                    "final_with_notices",
                    f"Drukklare bestanden kunnen niet met een melding (“{_short(notices[0])}”). Los eerst op waar de "
                    "melding over gaat.",
                )
            )
        found += _released_notice_findings(backend, plan.book.project.id)
    return found


def _banner_findings(plan: BookPlan, banners: Sequence[str]) -> list[Finding]:
    """Kan wie het boek leest het nog zien? De gele balk (MOCK, meldingen) ligt bovenaan elke pagina over het boek.

    Hij mag hooguit ``layout.BANNER_MAX_SHARE`` van de hoogte van de pagina bedekken, en elk woord moet op de
    pagina passen (anders valt een deel van een melding van de pagina). Bevinding F5 van de controle van L2:
    zestig meldingen bedekten een hele pagina, en de review-PDF ging gewoon door.
    """
    spec = plan.book.spec
    set_ = banner_text(spec.trim_width_mm, banners)
    if set_ is None:
        return []
    findings: list[Finding] = []
    height, limit = banner_height_mm(set_), BANNER_MAX_SHARE * spec.trim_height_mm
    if height > limit:
        findings.append(
            Finding(
                ERROR,
                "banner_too_tall",
                f"De gele balk met opschriften (MOCK, meldingen) bovenaan elke pagina wordt {_mm(height)} mm hoog: "
                f"meer dan {BANNER_MAX_SHARE * 100:g} procent van de pagina ({_mm(limit)} mm). Hij ligt over het boek "
                "heen, en dan is het boek niet goed te lezen en te beoordelen. Geef minder of kortere meldingen.",
                "Meldingen",
            )
        )
    if set_.too_wide:
        findings.append(
            Finding(
                ERROR,
                "banner_too_wide",
                f"Een melding heeft een woord dat breder is dan de pagina (“{_short(set_.too_wide[0], 40)}”): dat "
                "valt van de pagina af, en dan is de melding niet helemaal te lezen. Zet er spaties in.",
                "Meldingen",
            )
        )
    return findings


def _mm(value: float) -> str:
    """Een maat in millimeters zoals in het Nederlands: "9,6"."""
    return f"{value:.1f}".replace(".", ",")


def _approval_findings(backend: Backend, plan: BookPlan, kind: str) -> list[Finding]:
    """Vrijgeven en drukklaar vragen een geldige goedkeuring van precies deze versie (GEH-G-5), altijd.

    De database eist dat pas zodra een project een beoordeling heeft; de engine eist het voor elk project.
    """
    project_id = plan.book.project.id
    if backend.books.valid_approval(project_id, plan.fingerprint) is not None:
        return []
    latest = backend.books.latest_review(project_id)
    if latest is None:
        why = "Het boek is nog niet beoordeeld: maak de review-PDF, lees die en leg de beoordeling vast."
    elif latest.decision != "approved":
        why = (
            f"De laatste beoordeling (#{latest.id}, door {latest.reviewer}) vraagt om wijzigingen. Pas het boek aan, "
            "maak een nieuwe review-PDF en laat die beoordelen."
        )
    else:
        why = (
            f"De laatste goedkeuring (#{latest.id}, door {latest.reviewer}) is van een andere versie: het boek is "
            "sindsdien veranderd. Maak een nieuwe review-PDF en laat die beoordelen."
        )
    what = "Vrijgeven" if kind == "released" else "Drukklare bestanden maken"
    return [
        Finding(
            ERROR,
            "approval_missing",
            f"{what} kan alleen met een geldige goedkeuring van precies deze versie van het boek. {why}",
            "Beoordeling",
        )
    ]


def _released_notice_findings(backend: Backend, project_id: int) -> list[Finding]:
    """Geen drukklare bestanden zolang het nieuwste vrijgegeven boek meldingen draagt (N11, O-25)."""
    released = [export for export in backend.books.list_exports(project_id, include_archived=True) if export.kind == "released"]
    if not released:
        return []
    newest = max(released, key=lambda export: export.id)
    notices = newest.manifest.get("notices") if isinstance(newest.manifest, dict) else None
    shown = [notice for notice in notices if isinstance(notice, str)] if isinstance(notices, list) else []
    if not shown:
        return []
    return [
        Finding(
            ERROR,
            "released_with_notices",
            f"Het nieuwste vrijgegeven boek (export #{newest.id}) draagt de melding “{_short(shown[0])}”. Zolang dat "
            "zo is, komen er geen drukklare bestanden: geef eerst een versie vrij zonder meldingen.",
        )
    ]


def latest_output(backend: Backend, plan: BookPlan, kind: str) -> BookExport | None:
    """De nieuwste uitvoer van deze soort van precies deze versie van het boek (``plan.fingerprint``), of ``None``.

    Bijvoorbeeld: is er al een review-PDF van het boek zoals het nu is? Alleen dan kan een mens het
    beoordelen (de kern eist dat ook, ``backend.books.record_review``).
    """
    kind = _output_kind(kind)
    matching = [
        export
        for export in backend.books.list_exports(plan.book.project.id)
        if export.kind == kind and export.fingerprint == plan.fingerprint
    ]
    return max(matching, key=lambda export: export.id, default=None)


# ----------------------------------------------------------------------------
# Uitvoer vastleggen: review-PDF, vrijgegeven boek, drukklare bestanden
# ----------------------------------------------------------------------------


def export_output(
    backend: Backend,
    project_id: int,
    kind: str,
    *,
    is_mock: bool,
    actor: str = "",
    note: str = "",
    job_id: int | None = None,
    notices: Sequence[str] = (),
) -> BookExport:
    """Maak één soort uitvoer (``taxonomy.EXPORT_KINDS``), meet hem na en leg hem vast in de centrale backend.

    ``is_mock``: is dit boek gemaakt in een mockproductie (gesimuleerd)? Een beeld van een mock in het boek
    maakt het boek hoe dan ook mock; zegt de aanroeper dan ``False``, dan wordt de export tegengehouden (N9).
    ``notices`` (bijvoorbeeld "Gemaakt met voorlopige standaarden") komen op elke pagina van een review-PDF of
    vrijgegeven boek en in de verantwoording; drukklare bestanden kunnen niet met een melding (N11).
    ``job_id`` is de productie waarvoor de uitvoer is gemaakt (in de verantwoording).

    Elke poging begint met de naam van wie exporteert (``backend.books.begin_export``; zonder naam een
    ``ValidationError``, en dan wordt er niets vastgelegd) en wordt altijd afgesloten (N6):

    - houdt de regel van deze soort iets tegen (``output_blockers``), is een bronbestand niet meer het
      geïmporteerde bestand, klopt de nameting van de PDF niet of staat er niet letter voor letter de tekst
      van het boek in (de vergelijking van ``check_exact_text``, hier met precies de getekende pagina's: ook
      de balk met MOCK en meldingen telt letter voor letter), dan wordt de poging "tegengehouden", met de
      redenen (``ExportBlocked``);
    - daarna controleert de kern het geheel nog eens zelf (``complete_export``); houdt die het tegen, dan
      volgt ook ``ExportBlocked``;
    - bij een technische fout (bijvoorbeeld een volle schijf: ``OSError``) wordt de poging "mislukt" en komt
      de oorspronkelijke fout terug.

    In al die gevallen wordt er geen export vastgelegd, en staat de poging met de reden in het logboek.
    """
    kind = _output_kind(kind)
    if not isinstance(is_mock, bool):
        raise ValidationError("Geef aan of het boek mockinhoud heeft: is_mock is True of False.")
    shown = _notices(notices)
    if job_id is not None and (isinstance(job_id, bool) or not isinstance(job_id, int) or job_id < 1):
        raise ValidationError("Het nummer van de productie (job_id) is geen geldig nummer.")
    attempt = backend.books.begin_export(project_id, actor=actor, kind=kind)
    try:
        plan = build_plan(backend, project_id)
        blockers = output_blockers(backend, plan, kind, is_mock=is_mock, notices=shown)
        if blockers:
            raise _blocked(backend, attempt, blockers, kind)
        changed = _changed_sources(backend, plan)
        if changed:
            raise _blocked(backend, attempt, changed, kind)

        mock = is_mock or plan.is_mock
        if kind == "final":
            interior_pdf = render_interior(backend, plan)
            cover_pdf = render_cover(backend, plan)
            drawn = plan.interior.pages
            measuring = measure
        else:
            drawn = reading_pages(plan, is_mock=mock, notices=shown)
            interior_pdf, cover_pdf = render_reading(backend, plan, kind=kind, is_mock=mock, notices=shown)
            measuring = measure_reading
        try:
            interior_report, cover_report, measured = measuring(plan, interior_pdf, cover_pdf)
        except ValueError as exc:  # een bestand dat niet na te meten is, wordt niet vastgelegd
            raise _blocked(backend, attempt, [Finding(ERROR, "pdf_unreadable", str(exc), "PDF")], kind) from None
        blocking = [finding for finding in measured if finding.blocking]
        blocking += _text_findings(plan, interior_pdf, drawn)
        if blocking:
            raise _blocked(backend, attempt, blocking, kind)

        # Wat deze soort niet tegenhoudt, is hier een waarschuwing (voor de kern: "error" houdt tegen).
        reported = [*plan.findings, *measured]
        return backend.books.complete_export(
            attempt,
            interior_pdf=interior_pdf,
            cover_pdf=cover_pdf,
            manifest=_manifest(
                plan,
                interior_report,
                cover_report,
                reported,
                kind=kind,
                is_mock=mock,
                notices=shown,
                job_id=job_id,
            ),
            check_report=[_finding_dict(finding, severity="warning") for finding in reported],
            layout_version_id=plan.book.layout_version_id,
            print_spec_version_id=plan.book.spec.version_id,
            fingerprint=plan.fingerprint,
            note=note,
        )
    except ExportRefused as exc:  # de kern hield het tegen; de poging is al afgesloten
        raise ExportBlocked([_finding_from_reason(reason) for reason in exc.reasons], exc.attempt, kind) from None
    except ExportBlocked:
        raise
    except Exception as exc:
        _record_failure(backend, attempt, exc)
        raise


def export_final(backend: Backend, project_id: int, *, note: str = "", actor: str = "") -> BookExport:
    """Maak de twee drukklare PDF-bestanden en leg ze vast: ``export_output(kind="final", is_mock=False)``.

    Drukklaar kan alleen met een geldige goedkeuring van precies deze versie van het boek (een review-PDF,
    beoordeeld door een mens), bevestigde maten, een aantal pagina's dat de drukker maakt en zonder
    blokkerende fout. Zie ``export_output`` voor hoe een poging wordt vastgelegd.
    """
    return export_output(backend, project_id, "final", is_mock=False, actor=actor, note=note)


def _output_kind(kind: object) -> str:
    if not isinstance(kind, str) or kind not in EXPORT_KINDS:
        known = ", ".join(f"“{key}” ({label})" for key, label in EXPORT_KINDS.items())
        # Alleen tekst wordt getoond: een getal met duizenden cijfers kan Python niet eens als tekst schrijven
        # (een technische ValueError in plaats van deze melding, bevinding F3 van de controle van L2).
        shown = repr(kind[:60]) if isinstance(kind, str) else "(geen tekst)"
        raise ValidationError(f"Onbekende soort uitvoer: {shown}. Kies uit {known}.")
    return kind


def _notices(notices: object) -> tuple[str, ...]:
    """De meldingen voor op elke pagina: gewone, zichtbare tekst, elk hooguit ``MAX_NOTICE_LENGTH`` tekens."""
    if isinstance(notices, (str, bytes)) or not isinstance(notices, Sequence):
        raise ValidationError("De meldingen (notices) zijn een lijst met teksten.")
    shown: list[str] = []
    for notice in notices:
        text = " ".join(print_text(notice).split()) if isinstance(notice, str) else ""
        if not text:
            raise ValidationError("Een melding (notices) is leeg of geen tekst.")
        if len(text) > MAX_NOTICE_LENGTH:
            raise ValidationError(f"Een melding (notices) is langer dan {MAX_NOTICE_LENGTH} tekens.")
        try:
            text.encode("utf-8")
        except UnicodeEncodeError:
            raise ValidationError("Een melding (notices) bevat een teken dat niet kan worden opgeslagen.") from None
        shown.append(text)
    return tuple(shown)


def _blocked(backend: Backend, attempt: ExportAttempt, findings: list[Finding], kind: str = "final") -> ExportBlocked:
    """Sluit de poging af als "tegengehouden" (met de redenen) en geef de fout terug om te melden."""
    closed = backend.books.block_export(attempt, [_finding_dict(finding) for finding in findings])
    return ExportBlocked(findings, closed, kind)


def _record_failure(backend: Backend, attempt: ExportAttempt, exc: Exception) -> None:
    """Leg vast dat de poging mislukte. Lukt ook dat niet, dan blijft de poging "niet afgerond" staan;
    de oorspronkelijke fout gaat altijd voor."""
    if isinstance(exc, OSError):
        reason = f"Een bestand kon niet worden gelezen of opgeslagen ({exc.strerror or exc})."
    else:
        reason = f"Er ging iets mis bij het maken van de export: {exc or type(exc).__name__}"
    with contextlib.suppress(Exception):
        backend.books.fail_export(attempt, reason)


def _finding_dict(finding: Finding, *, severity: str | None = None) -> dict:
    return {
        "severity": severity or finding.severity,
        "code": finding.code,
        "where": finding.where,
        "message": finding.message,
    }


def _finding_from_reason(reason: dict) -> Finding:
    where = str(reason.get("where") or "Boek")
    return Finding(
        ERROR,
        str(reason.get("code") or "blocked"),
        str(reason.get("message") or ""),
        where,
        0 if where == "Omslag" else None,
    )


def _manifest(
    plan: BookPlan,
    interior: PdfReport,
    cover: PdfReport,
    warnings: list[Finding],
    *,
    kind: str = "final",
    is_mock: bool = False,
    notices: Sequence[str] = (),
    job_id: int | None = None,
) -> dict:
    """De verantwoording van een export: waarmee is dit boek precies gemaakt?"""
    book = plan.book
    spec = book.spec
    reading = kind != "final"
    images = {item.scene.id: item.image for item in book.scenes}
    dpi = {page.scene_id: page.images[0].dpi for page in plan.interior.pages if page.images}
    return {
        "engine_version": ENGINE_VERSION,
        "kind": kind,
        "project_id": book.project.id,
        "title": book.title,
        "page_count": plan.page_count,
        "page_plan": page_plan(plan),
        "print_spec": spec.to_dict(),
        "layout": book.settings,
        "is_mock": is_mock,
        "notices": list(notices),
        "job_id": job_id,
        "scenes": [
            {
                "scene_id": placement.scene_id,
                "title": placement.title,
                "scene_version_no": item.scene.version_no,
                "template": placement.template,
                "pages": list(placement.pages),
                "image_id": images[placement.scene_id].id if images[placement.scene_id] else None,
                "image_sha256": images[placement.scene_id].sha256 if images[placement.scene_id] else None,
                "dpi": round(dpi.get(placement.scene_id, 0.0), 1),
            }
            for item, placement in zip(book.scenes, plan.interior.placements, strict=True)
        ],
        "cover": {
            "image_id": book.cover_image.id if book.cover_image else None,
            "image_sha256": book.cover_image.sha256 if book.cover_image else None,
            # Een review-PDF of vrijgegeven boek toont alleen de voorkant, op het formaat van het boek.
            "width_mm": spec.trim_width_mm if reading else round(spec.cover_width_mm(plan.page_count), 2),
            "height_mm": spec.trim_height_mm if reading else spec.cover_height_mm,
            "spine_mm": spec.spine_mm(plan.page_count),
            "dpi": round(plan.cover.images[0].dpi, 1) if plan.cover.images else 0.0,
        },
        # Het gezinsportret van een boek in Standaard V2 (bij een vrij boek leeg).
        "portrait": {
            "image_id": book.portrait_image.id if book.portrait_image else None,
            "image_sha256": book.portrait_image.sha256 if book.portrait_image else None,
            "names": list(book.settings["portrait"]["names"]),
        },
        "interior_pdf": interior.to_dict(),
        "cover_pdf": cover.to_dict(),
        "warnings": [
            {
                "code": finding.code,
                "where": finding.where,
                "message": finding.message,
                # Een fout die deze soort niet tegenhoudt, maar de drukklare bestanden wel.
                "print_blocking": finding.blocking,
            }
            for finding in warnings
        ],
    }


def export_filename(title: str, part: str, *, proof: bool = False, kind: str = "final") -> str:
    """Een nette bestandsnaam voor een download, bijvoorbeeld ``mila-en-de-ster-binnenwerk.pdf``.

    Een review-PDF en een vrijgegeven boek heten naar hun soort: ``mila-en-de-ster-review.pdf``,
    ``mila-en-de-ster-vrijgegeven.pdf`` (en ``-kaft`` voor de kaftpagina alleen).
    """
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:60] or "boek"
    if kind in ("review", "released"):
        base = {"review": "review", "released": "vrijgegeven"}[kind]
        label = base if part == "interior" else f"{base}-kaft"
    else:
        label = {"interior": "binnenwerk", "cover": "omslag"}[part]
    return f"{slug}-{label}{'-PROEF' if proof else ''}.pdf"
