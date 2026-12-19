"""Het boek maken: gegevens ophalen, opmaken, controleren, PDF's maken en een export vastleggen.

Dit is de ingang van de Production Engine voor opmaak en PDF. Elke interface (nu het Production
Lab, later de webshop of de orchestrator) roept deze functies aan met de centrale backend.
De engine heeft geen eigen opslag: lezen en vastleggen gaat altijd via ``Backend``.

De stappen, van gegevens naar drukker:

    build_plan()      scènes + gekozen illustraties + opmaak  ->  pagina's + bevindingen
    render_*()        pagina's  ->  PDF (preview, proef of drukkwaliteit)
    export_final()    alleen zonder blokkerende fouten: twee PDF's maken, nameten en vastleggen
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass

from ..core import Backend, BookExport, BookLayout, ImageRecord, KinderboekError, Scene, ValidationError
from ..core.filestore import PREVIEW_PX
from ..core.taxonomy import DEFAULT_BOOK_LAYOUT, DEFAULT_SCENE_LAYOUT
from . import imaging
from .checks import COVER_IMAGE_PROBLEMS, ERROR, IMAGE_PROBLEMS, Finding, check_book, scene_label
from .layout import BookInput, InteriorLayout, Page, SceneInput, build_cover, build_interior
from .pdf import PdfReport, inspect_pdf, render_pdf, verify_pdf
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
ENGINE_VERSION = 4

#: Vanaf deze breedte-hoogteverhouding is een beeld "liggend" en krijgt het standaard twee pagina's.
WIDE_IMAGE_RATIO = 1.4

PREVIEW_MAX_DPI = 100.0


class ExportBlocked(ValidationError):
    """Er zijn blokkerende fouten: er wordt geen definitieve export gemaakt."""

    def __init__(self, findings: list[Finding]) -> None:
        self.findings = findings
        count = len(findings)
        what = "1 blokkerende fout" if count == 1 else f"{count} blokkerende fouten"
        super().__init__(f"De definitieve export is tegengehouden: {what}. Los die eerst op.")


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
    for key, value in DEFAULT_BOOK_LAYOUT.items():
        settings.setdefault(key, copy.deepcopy(value))
    stored = settings.get("scenes", {})
    settings["scenes"] = {
        str(scene.id): dict(stored.get(str(scene.id)) or default_scene_layout(selected.get(scene.id)))
        for scene in scenes
    }
    return settings


def default_scene_layout(image: ImageRecord | None) -> dict:
    layout = dict(DEFAULT_SCENE_LAYOUT)
    if image is not None and image.height > 0 and image.width / image.height < WIDE_IMAGE_RATIO:
        layout["template"] = "image_right"
    return layout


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
    findings = check_book(book, interior, cover)
    return BookPlan(book, interior, cover, tuple(findings), _fingerprint(book))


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

    cover_choice, choice_problem = _cover_choice(backend, project_id, settings["cover"]["image_id"], scenes, selected)
    if choice_problem:
        cover_image, cover_problem, cover_notes = None, choice_problem, ()
    else:
        cover_image, cover_problem, cover_notes = _usable(backend, cover_choice)

    return BookInput(
        project=project,
        spec=load_spec(backend),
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
    )


def _cover_choice(
    backend: Backend,
    project_id: int,
    image_id: int | None,
    scenes: list[Scene],
    selected: dict[int, ImageRecord],
) -> tuple[ImageRecord | None, str]:
    """Het beeld voor het omslag, plus de reden als het gekozen beeld niet gebruikt mag worden.

    Zonder eigen keuze: de illustratie van de eerste scène die er een heeft. Is er wél een beeld
    gekozen, dan komt dát beeld op het omslag of geen enkel. Er wordt nooit stilletjes een ander
    beeld gedrukt dan de mens heeft gekozen: is de keuze gearchiveerd of afgekeurd, dan is dat
    een blokkerende fout.
    """
    if image_id is None:
        return next((selected[scene.id] for scene in scenes if scene.id in selected), None), ""
    try:
        image = backend.images.get(image_id)
    except KinderboekError:
        return None, "chosen_gone"
    if image.project_id != project_id or image.is_archived:
        return None, "chosen_gone"
    if image.status == "rejected":
        return None, "chosen_rejected"
    return image, ""


def _usable(backend: Backend, image: ImageRecord | None) -> tuple[ImageRecord | None, str, tuple[str, ...]]:
    """Kan dit beeld gebruikt worden? Geeft (beeld of None, reden waarom niet, bijzonderheden).

    Dit loopt bij elke opbouw van het boek en is daarom goedkoop: bestaat het bestand, is het nog
    even groot als bij het importeren, en is de kop leesbaar. De volledige controle (de hash van
    elk bestand narekenen) gebeurt bij de definitieve export, zie ``_changed_sources``.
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


def _changed_sources(backend: Backend, plan: BookPlan) -> list[Finding]:
    """Reken van elk beeld dat in het boek komt de hash na: is het nog het geïmporteerde bestand?

    Zo komt er nooit een ander of beschadigd bestand in de drukklare PDF dan in de verantwoording
    van de export staat. Dit leest elk bestand helemaal en gebeurt daarom alleen bij de definitieve export.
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
    if changed(plan.book.cover_image):
        found.append(Finding(ERROR, "cover_image_missing", COVER_IMAGE_PROBLEMS["file_changed"], "Omslag", 0))
    return found


def _fingerprint(book: BookInput) -> str:
    def image_key(image: ImageRecord | None) -> list | None:
        return None if image is None else [image.id, image.sha256, image.width, image.height]

    payload = {
        "engine": ENGINE_VERSION,
        "spec": book.spec.to_dict(),
        "settings": book.settings,
        "texts": [book.title, book.subtitle, book.dedication, book.closing_text, book.back_text],
        "scenes": [
            [item.scene.id, item.scene.title, item.scene.story_text, item.layout, image_key(item.image), item.image_problem]
            for item in book.scenes
        ],
        "cover": [image_key(book.cover_image), book.cover_image_problem],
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


def _render(backend: Backend, plan: BookPlan, pages, part: str, quality: str, proof: bool) -> bytes:
    spec = plan.book.spec
    if quality == "print":
        source, max_dpi, jpeg_quality = backend.images.path, float(spec.dpi_target), imaging.JPEG_QUALITY_PRINT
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


# ----------------------------------------------------------------------------
# Definitieve export
# ----------------------------------------------------------------------------


def export_final(backend: Backend, project_id: int, *, note: str = "", actor: str = "") -> BookExport:
    """Maak de twee drukklare PDF-bestanden en leg ze vast in de centrale backend.

    Weigert (``ExportBlocked``) zolang de controle blokkerende fouten vindt, vóór of ná het maken
    van de bestanden. Er wordt dan niets vastgelegd.
    """
    plan = build_plan(backend, project_id)
    if plan.errors:
        raise ExportBlocked(plan.errors)
    changed = _changed_sources(backend, plan)
    if changed:
        raise ExportBlocked(changed)

    interior_pdf = render_interior(backend, plan)
    cover_pdf = render_cover(backend, plan)
    interior_report, cover_report, measured = measure(plan, interior_pdf, cover_pdf)
    blocking = [finding for finding in measured if finding.blocking]
    if blocking:
        raise ExportBlocked(blocking)

    warnings = [*plan.warnings, *measured]
    return backend.books.record_export(
        project_id,
        interior_pdf=interior_pdf,
        cover_pdf=cover_pdf,
        page_count=plan.page_count,
        manifest=_manifest(plan, interior_report, cover_report, warnings),
        layout_version_id=plan.book.layout_version_id,
        print_spec_version_id=plan.book.spec.version_id,
        fingerprint=plan.fingerprint,
        note=note,
        actor=actor,
    )


def _manifest(plan: BookPlan, interior: PdfReport, cover: PdfReport, warnings: list[Finding]) -> dict:
    """De verantwoording van een export: waarmee is dit boek precies gemaakt?"""
    book = plan.book
    spec = book.spec
    images = {item.scene.id: item.image for item in book.scenes}
    dpi = {page.scene_id: page.images[0].dpi for page in plan.interior.pages if page.images}
    return {
        "engine_version": ENGINE_VERSION,
        "title": book.title,
        "page_count": plan.page_count,
        "print_spec": spec.to_dict(),
        "layout": book.settings,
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
            "width_mm": round(spec.cover_width_mm(plan.page_count), 2),
            "height_mm": spec.cover_height_mm,
            "spine_mm": spec.spine_mm(plan.page_count),
            "dpi": round(plan.cover.images[0].dpi, 1) if plan.cover.images else 0.0,
        },
        "interior_pdf": interior.to_dict(),
        "cover_pdf": cover.to_dict(),
        "warnings": [{"code": finding.code, "where": finding.where, "message": finding.message} for finding in warnings],
    }


def export_filename(title: str, part: str, *, proof: bool = False) -> str:
    """Een nette bestandsnaam voor een download, bijvoorbeeld ``mila-en-de-ster-binnenwerk.pdf``."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:60] or "boek"
    label = {"interior": "binnenwerk", "cover": "omslag"}[part]
    return f"{slug}-{label}{'-PROEF' if proof else ''}.pdf"
