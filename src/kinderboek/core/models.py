"""De gegevensobjecten die de kern teruggeeft.

Het zijn eenvoudige, onveranderlijke dataclasses. Een interface krijgt dus nooit een
databaseverbinding of -rij in handen, alleen deze objecten.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from ._shared import from_json


@dataclass(frozen=True)
class Project:
    id: int
    title: str
    description: str
    status: str
    is_archived: bool
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class ProjectStats:
    """Tellingen voor het projectoverzicht."""

    entities: dict[str, int]  # per soort, alleen niet-gearchiveerde
    scenes: int
    prompts: int
    prompt_versions: int
    approved_prompts: int
    reference_images: int
    generated_images: int
    images_by_status: dict[str, int]
    scenes_with_selected_image: int
    reviews: int
    open_issues: int
    snapshots: int


@dataclass(frozen=True)
class Entity:
    """Een Story Bible-onderdeel met zijn huidige versie."""

    id: int
    project_id: int
    kind: str
    is_archived: bool
    created_at: str
    version_id: int
    version_no: int
    name: str
    data: dict
    change_note: str
    updated_by: str
    updated_at: str


@dataclass(frozen=True)
class EntityVersion:
    id: int
    entity_id: int
    version_no: int
    name: str
    data: dict
    change_note: str
    created_by: str
    created_at: str


@dataclass(frozen=True)
class Scene:
    """Een scène met zijn huidige versie."""

    id: int
    project_id: int
    position: int  # 1..n binnen het boek; 0 als de scène gearchiveerd is
    is_archived: bool
    created_at: str
    version_id: int
    version_no: int
    title: str
    story_text: str
    illustration_brief: str
    entity_ids: tuple[int, ...]
    change_note: str
    updated_by: str
    updated_at: str


@dataclass(frozen=True)
class SceneVersion:
    id: int
    scene_id: int
    version_no: int
    title: str
    story_text: str
    illustration_brief: str
    entity_ids: tuple[int, ...]
    change_note: str
    created_by: str
    created_at: str


@dataclass(frozen=True)
class Prompt:
    id: int
    project_id: int
    scene_id: int | None
    name: str
    purpose: str
    is_archived: bool
    created_at: str
    version_count: int
    latest_version_no: int
    approved_version_no: int | None  # None: er is (nog) geen goedgekeurde productieversie


@dataclass(frozen=True)
class PromptVersion:
    id: int
    prompt_id: int
    version_no: int
    text: str
    negative_text: str
    model: str
    settings: dict[str, str]
    status: str
    based_on_version_id: int | None
    based_on_version_no: int | None
    change_note: str
    created_by: str
    created_at: str


@dataclass(frozen=True)
class ImageRecord:
    """De gegevens over één afbeelding. Het bestand zelf staat in de bestandsopslag."""

    id: int
    project_id: int
    kind: str  # "reference" | "generated"
    sha256: str
    file_ext: str
    mime_type: str
    byte_size: int
    width: int
    height: int
    original_filename: str
    title: str
    notes: str
    scene_id: int | None
    scene_version_id: int | None
    prompt_version_id: int | None
    generator: str
    generation_settings: dict[str, str]
    status: str | None  # alleen bij gegenereerde beelden
    is_archived: bool
    created_by: str
    created_at: str
    entity_ids: tuple[int, ...] = field(default=())  # gekoppelde Story Bible-onderdelen (referenties)


@dataclass(frozen=True)
class StatusChoice:
    """Een status waar iets volgens de overgangstabel heen kan, en of dat op dit moment mag.

    Zo kan een scherm alle vervolgstappen tonen zonder zelf de regels te kennen: wat niet mag, staat
    er met de reden bij (bijvoorbeeld "eerst opnieuw beoordelen").
    """

    status: str
    allowed: bool
    reason: str = ""  # als het nu niet mag: waarom niet, in gewone taal


@dataclass(frozen=True)
class Review:
    id: int
    image_id: int
    verdict: str
    scores: dict[str, int]
    notes: str
    reviewer: str
    created_at: str


@dataclass(frozen=True)
class Issue:
    id: int
    image_id: int
    review_id: int | None
    category: str
    severity: str
    description: str
    entity_id: int | None
    compared_image_id: int | None
    detected_by: str
    reported_by: str
    status: str
    resolution_note: str
    resolved_in_image_id: int | None
    created_at: str
    updated_at: str
    check_id: str = ""  # welke controle de fout vond (bijv. "VS05"); leeg bij een fout van een mens (migratie 0006)


@dataclass(frozen=True)
class Snapshot:
    """Een momentopname van de hele Story Bible (de inhoud vraag je apart op)."""

    id: int
    project_id: int
    version_no: int
    label: str
    note: str
    content_hash: str
    created_by: str
    created_at: str


@dataclass(frozen=True)
class BookLayout:
    """Eén opgeslagen versie van de opmaak van een boek (zie ``taxonomy.DEFAULT_BOOK_LAYOUT``)."""

    id: int
    project_id: int
    version_no: int
    data: dict
    change_note: str
    created_by: str
    created_at: str


@dataclass(frozen=True)
class PrintSpecVersion:
    """Eén vastgelegde versie van de aanleverspecificatie van de drukker voor een product."""

    id: int
    product_id: str
    version_no: int
    data: dict  # maten in millimeters, sleutels uit taxonomy.PRINT_SPEC_FIELDS
    is_confirmed: bool
    source_note: str
    created_by: str
    created_at: str


@dataclass(frozen=True)
class BookExport:
    """Een definitieve export: twee PDF-bestanden plus de verantwoording van wat erin zit."""

    id: int
    project_id: int
    layout_version_id: int | None  # None: het boek is gemaakt met de standaardopmaak
    print_spec_version_id: int | None
    page_count: int
    interior_sha256: str
    interior_bytes: int
    cover_sha256: str
    cover_bytes: int
    fingerprint: str
    manifest: dict
    note: str
    is_archived: bool
    created_by: str
    created_at: str
    kind: str = "final"  # de soort export, zie taxonomy.EXPORT_KINDS
    attempt_id: int | None = None  # de exportpoging waaruit deze export kwam; None bij exports van vóór migratie 0005


@dataclass(frozen=True)
class FeedbackItem:
    """Eén opmerking bij de beoordeling van een boek: waarover (``target_type``, ``target_id``) en wat."""

    target_type: str  # text | scene | image | cover | layout | general (taxonomy.FEEDBACK_TARGET_TYPES)
    target_id: int | None  # bijv. het nummer van de scène of het beeld; None bij "Algemeen"
    comment: str


@dataclass(frozen=True)
class BookReview:
    """De beoordeling van een boek door een mens, van precies één versie (``fingerprint``). Onveranderlijk."""

    id: int
    project_id: int
    decision: str  # approved | changes_requested (taxonomy.BOOK_REVIEW_DECISIONS)
    fingerprint: str  # de versie van het boek die beoordeeld is (sha256, zie engine.BookPlan.fingerprint)
    feedback: tuple[FeedbackItem, ...]
    note: str
    reviewer: str
    created_at: str
    job_id: int | None  # de productie waarbij de beoordeling hoort; None zonder productie


@dataclass(frozen=True)
class ExportAttempt:
    """Eén poging om een export te maken: van wie, wanneer, en hoe hij afliep.

    Een poging begint ``open`` en wordt één keer afgesloten: ``completed`` (met ``export_id``),
    ``blocked`` (tegengehouden) of ``failed`` (technische fout). Bij die laatste twee staat in
    ``reasons`` waarom, als lijst van ``{"code", "where", "message"}``.
    """

    id: int
    project_id: int
    kind: str  # zie taxonomy.EXPORT_KINDS
    status: str  # zie taxonomy.EXPORT_ATTEMPT_STATUSES
    reasons: list[dict]
    export_id: int | None
    created_by: str
    created_at: str
    closed_at: str | None


@dataclass(frozen=True)
class ImageReviewState:
    """Wat beoordelaars over één beeld hebben vastgelegd, voor de controle vóór het drukken.

    Eén bron voor de engine (de controle in het Production Lab) en de kern (de exportpoort):
    zo tellen beoordelingen en open fouten op beide plekken op dezelfde manier mee.
    """

    image_id: int
    status: str | None  # de status van het beeld (kandidaat, gekozen, afgekeurd)
    is_archived: bool
    latest_verdict: str | None  # het oordeel van de laatste beoordeling; None = nog niet beoordeeld
    latest_review_id: int | None
    open_issues: tuple[Issue, ...]  # fouten bij dit beeld die nog open staan, oudste eerst
    rejected_file: str  # "" of waarom dit bestand vastzit aan een afgekeurd beeld (images.rejected_file_problem)


@dataclass(frozen=True)
class Event:
    id: int
    project_id: int | None
    action: str
    subject_type: str
    subject_id: int | None
    details: dict
    actor: str
    occurred_at: str


# ----------------------------------------------------------------------------
# Van databaserij naar object
# ----------------------------------------------------------------------------


def project_from_row(row: sqlite3.Row) -> Project:
    return Project(
        id=row["id"],
        title=row["title"],
        description=row["description"],
        status=row["status"],
        is_archived=bool(row["is_archived"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def entity_from_row(row: sqlite3.Row) -> Entity:
    """Verwacht een rij uit de weergave ``bible_entities_current``."""
    return Entity(
        id=row["id"],
        project_id=row["project_id"],
        kind=row["kind"],
        is_archived=bool(row["is_archived"]),
        created_at=row["created_at"],
        version_id=row["version_id"],
        version_no=row["version_no"],
        name=row["name"],
        data=from_json(row["data"]),
        change_note=row["change_note"],
        updated_by=row["updated_by"],
        updated_at=row["updated_at"],
    )


def entity_version_from_row(row: sqlite3.Row) -> EntityVersion:
    return EntityVersion(
        id=row["id"],
        entity_id=row["entity_id"],
        version_no=row["version_no"],
        name=row["name"],
        data=from_json(row["data"]),
        change_note=row["change_note"],
        created_by=row["created_by"],
        created_at=row["created_at"],
    )


def scene_from_row(row: sqlite3.Row, entity_ids: tuple[int, ...]) -> Scene:
    """Verwacht een rij uit de weergave ``scenes_current``."""
    return Scene(
        id=row["id"],
        project_id=row["project_id"],
        position=row["position"],
        is_archived=bool(row["is_archived"]),
        created_at=row["created_at"],
        version_id=row["version_id"],
        version_no=row["version_no"],
        title=row["title"],
        story_text=row["story_text"],
        illustration_brief=row["illustration_brief"],
        entity_ids=entity_ids,
        change_note=row["change_note"],
        updated_by=row["updated_by"],
        updated_at=row["updated_at"],
    )


def scene_version_from_row(row: sqlite3.Row, entity_ids: tuple[int, ...]) -> SceneVersion:
    return SceneVersion(
        id=row["id"],
        scene_id=row["scene_id"],
        version_no=row["version_no"],
        title=row["title"],
        story_text=row["story_text"],
        illustration_brief=row["illustration_brief"],
        entity_ids=entity_ids,
        change_note=row["change_note"],
        created_by=row["created_by"],
        created_at=row["created_at"],
    )


def prompt_from_row(row: sqlite3.Row) -> Prompt:
    return Prompt(
        id=row["id"],
        project_id=row["project_id"],
        scene_id=row["scene_id"],
        name=row["name"],
        purpose=row["purpose"],
        is_archived=bool(row["is_archived"]),
        created_at=row["created_at"],
        version_count=row["version_count"],
        latest_version_no=row["latest_version_no"],
        approved_version_no=row["approved_version_no"],
    )


def prompt_version_from_row(row: sqlite3.Row) -> PromptVersion:
    return PromptVersion(
        id=row["id"],
        prompt_id=row["prompt_id"],
        version_no=row["version_no"],
        text=row["text"],
        negative_text=row["negative_text"],
        model=row["model"],
        settings=from_json(row["settings"]),
        status=row["status"],
        based_on_version_id=row["based_on_version_id"],
        based_on_version_no=row["based_on_version_no"],
        change_note=row["change_note"],
        created_by=row["created_by"],
        created_at=row["created_at"],
    )


def image_from_row(row: sqlite3.Row, entity_ids: tuple[int, ...] = ()) -> ImageRecord:
    return ImageRecord(
        id=row["id"],
        project_id=row["project_id"],
        kind=row["kind"],
        sha256=row["sha256"],
        file_ext=row["file_ext"],
        mime_type=row["mime_type"],
        byte_size=row["byte_size"],
        width=row["width"],
        height=row["height"],
        original_filename=row["original_filename"],
        title=row["title"],
        notes=row["notes"],
        scene_id=row["scene_id"],
        scene_version_id=row["scene_version_id"],
        prompt_version_id=row["prompt_version_id"],
        generator=row["generator"],
        generation_settings=from_json(row["generation_settings"]),
        status=row["status"],
        is_archived=bool(row["is_archived"]),
        created_by=row["created_by"],
        created_at=row["created_at"],
        entity_ids=entity_ids,
    )


def review_from_row(row: sqlite3.Row) -> Review:
    return Review(
        id=row["id"],
        image_id=row["image_id"],
        verdict=row["verdict"],
        scores=from_json(row["scores"]),
        notes=row["notes"],
        reviewer=row["reviewer"],
        created_at=row["created_at"],
    )


def issue_from_row(row: sqlite3.Row) -> Issue:
    return Issue(
        id=row["id"],
        image_id=row["image_id"],
        review_id=row["review_id"],
        category=row["category"],
        severity=row["severity"],
        description=row["description"],
        entity_id=row["entity_id"],
        compared_image_id=row["compared_image_id"],
        detected_by=row["detected_by"],
        reported_by=row["reported_by"],
        status=row["status"],
        resolution_note=row["resolution_note"],
        resolved_in_image_id=row["resolved_in_image_id"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        # De kolom van migratie 0006 (ontwerp N8); leeg bij een fout van een mens. Een database van vóór 0006 (de
        # migratietests werken met zo'n schema) heeft de kolom nog niet: dan is er ook geen controle die vond.
        check_id=row["check_id"] if "check_id" in row.keys() else "",
    )


def snapshot_from_row(row: sqlite3.Row) -> Snapshot:
    return Snapshot(
        id=row["id"],
        project_id=row["project_id"],
        version_no=row["version_no"],
        label=row["label"],
        note=row["note"],
        content_hash=row["content_hash"],
        created_by=row["created_by"],
        created_at=row["created_at"],
    )


def event_from_row(row: sqlite3.Row) -> Event:
    return Event(
        id=row["id"],
        project_id=row["project_id"],
        action=row["action"],
        subject_type=row["subject_type"],
        subject_id=row["subject_id"],
        details=from_json(row["details"]),
        actor=row["actor"],
        occurred_at=row["occurred_at"],
    )


def book_layout_from_row(row: sqlite3.Row) -> BookLayout:
    return BookLayout(
        id=row["id"],
        project_id=row["project_id"],
        version_no=row["version_no"],
        data=from_json(row["data"]),
        change_note=row["change_note"],
        created_by=row["created_by"],
        created_at=row["created_at"],
    )


def print_spec_version_from_row(row: sqlite3.Row) -> PrintSpecVersion:
    return PrintSpecVersion(
        id=row["id"],
        product_id=row["product_id"],
        version_no=row["version_no"],
        data=from_json(row["data"]),
        is_confirmed=bool(row["is_confirmed"]),
        source_note=row["source_note"],
        created_by=row["created_by"],
        created_at=row["created_at"],
    )


def book_export_from_row(row: sqlite3.Row) -> BookExport:
    return BookExport(
        id=row["id"],
        project_id=row["project_id"],
        layout_version_id=row["layout_version_id"],
        print_spec_version_id=row["print_spec_version_id"],
        page_count=row["page_count"],
        interior_sha256=row["interior_sha256"],
        interior_bytes=row["interior_bytes"],
        cover_sha256=row["cover_sha256"],
        cover_bytes=row["cover_bytes"],
        fingerprint=row["fingerprint"],
        manifest=from_json(row["manifest"]),
        note=row["note"],
        is_archived=bool(row["is_archived"]),
        created_by=row["created_by"],
        created_at=row["created_at"],
        # Een database van vóór migratie 0005 kent deze twee kolommen nog niet.
        kind=row["kind"] if "kind" in row.keys() else "final",
        attempt_id=row["attempt_id"] if "attempt_id" in row.keys() else None,
    )


def export_attempt_from_row(row: sqlite3.Row) -> ExportAttempt:
    return ExportAttempt(
        id=row["id"],
        project_id=row["project_id"],
        kind=row["kind"],
        status=row["status"],
        reasons=list(from_json(row["reasons"]) or []),
        export_id=row["export_id"],
        created_by=row["created_by"],
        created_at=row["created_at"],
        closed_at=row["closed_at"],
    )


def book_review_from_row(row: sqlite3.Row) -> BookReview:
    feedback = from_json(row["feedback"]) or []
    return BookReview(
        id=row["id"],
        project_id=row["project_id"],
        decision=row["decision"],
        fingerprint=row["fingerprint"],
        feedback=tuple(
            FeedbackItem(item["target_type"], item.get("target_id"), item["comment"])
            for item in feedback
            if isinstance(item, dict)
        ),
        note=row["note"],
        reviewer=row["reviewer"],
        created_at=row["created_at"],
        job_id=row["job_id"],
    )
