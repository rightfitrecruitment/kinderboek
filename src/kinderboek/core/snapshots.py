"""Momentopnamen (snapshots) van de hele Story Bible.

De losse onderdelen hebben elk hun eigen versiegeschiedenis. Een snapshot legt daar
bovenop de toestand van het *hele* project vast op één moment, onder een eigen
versienummer en label ("v3 – na feedbackronde 1").

Een snapshot is één op zichzelf staand JSON-document. Daardoor:

- blijft hij leesbaar, ook als het databaseschema later verandert;
- kun je hem downloaden, vergelijken en later aan een taalmodel of controle meegeven;
- bewijst de hash dat de inhoud niet veranderd is.

Bewust nog niet gebouwd: het hele project in één keer terugzetten naar een snapshot.
Per onderdeel en per scène kan dat wel al (``restore``).
"""

from __future__ import annotations

import hashlib
import sqlite3

from ._shared import clean_text, from_json, next_version_no, record_event, require_project, require_row, to_json
from .bible import list_entities
from .db import Database, utc_now
from .images import list_images
from .models import Snapshot, snapshot_from_row
from .prompts import list_prompts, list_versions
from .reviews import list_issues, list_project_reviews
from .scenes import list_scenes
from .taxonomy import IMAGE_STATUSES, ISSUE_STATUSES, PROJECT_STATUSES, PROMPT_STATUSES

FORMAT = "kinderboek.story-bible"
FORMAT_VERSION = 1

_SINGLETONS = {"personalization": "Personalisatie", "story": "Verhaal", "style": "Illustratiestijl"}
_COLLECTIONS = {"characters": ("character", "Personage"), "locations": ("location", "Locatie"), "objects": ("object", "Object")}


class SnapshotService:
    def __init__(self, db: Database) -> None:
        self._db = db

    def export_current(self, project_id: int) -> dict:
        """De huidige Story Bible van een project als één document."""
        with self._db.read() as conn:
            return export_project(conn, project_id)

    def create(self, project_id: int, label: str = "", note: str = "", *, actor: str = "") -> Snapshot:
        """Leg de huidige toestand vast als nieuwe snapshot."""
        with self._db.write() as conn:
            content = to_json(export_project(conn, project_id))
            version_no = next_version_no(conn, "bible_snapshots", "project_id", project_id)
            cursor = conn.execute(
                "INSERT INTO bible_snapshots"
                " (project_id, version_no, label, note, content, content_hash, created_by, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    project_id,
                    version_no,
                    clean_text(label),
                    clean_text(note),
                    content,
                    _hash(content),
                    clean_text(actor),
                    utc_now(),
                ),
            )
            snapshot_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=project_id,
                action="snapshot.created",
                subject_type="snapshot",
                subject_id=snapshot_id,
                details={"version_no": version_no, "label": clean_text(label)},
                actor=actor,
            )
            return _get(conn, snapshot_id)

    def list(self, project_id: int) -> list[Snapshot]:
        """De snapshots van een project, de nieuwste eerst."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM bible_snapshots WHERE project_id = ? ORDER BY version_no DESC", (project_id,)
            )
            return [snapshot_from_row(row) for row in rows]

    def get(self, snapshot_id: int) -> Snapshot:
        with self._db.read() as conn:
            return _get(conn, snapshot_id)

    def content(self, snapshot_id: int) -> dict:
        """De vastgelegde inhoud van een snapshot."""
        with self._db.read() as conn:
            row = conn.execute("SELECT content FROM bible_snapshots WHERE id = ?", (snapshot_id,)).fetchone()
            return from_json(require_row(row, f"Snapshot {snapshot_id}")["content"])

    def changed_since_latest(self, project_id: int) -> bool:
        """Is de Story Bible veranderd sinds de laatste snapshot? (True als er nog geen snapshot is.)"""
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT content_hash FROM bible_snapshots WHERE project_id = ? ORDER BY version_no DESC LIMIT 1",
                (project_id,),
            ).fetchone()
            if row is None:
                return True
            return _hash(to_json(export_project(conn, project_id))) != row["content_hash"]


# ----------------------------------------------------------------------------
# Exporteren
# ----------------------------------------------------------------------------


def _hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _get(conn: sqlite3.Connection, snapshot_id: int) -> Snapshot:
    row = conn.execute("SELECT * FROM bible_snapshots WHERE id = ?", (snapshot_id,)).fetchone()
    return snapshot_from_row(require_row(row, f"Snapshot {snapshot_id}"))


def export_project(conn: sqlite3.Connection, project_id: int) -> dict:
    """Bouw het Story Bible-document op uit de huidige, niet-gearchiveerde gegevens.

    Het document bevat geen "moment van exporteren": dezelfde toestand levert dus altijd
    exact hetzelfde document (en dezelfde hash) op.
    """
    project = require_project(conn, project_id)
    entities = list_entities(conn, project_id)
    images = list_images(conn, project_id)
    image_ids = {image.id for image in images}

    def entity_item(entity) -> dict:
        return {
            "id": entity.id,
            "version_no": entity.version_no,
            "name": entity.name,
            "data": entity.data,
            "updated_at": entity.updated_at,
        }

    bible: dict = {
        kind: next((entity_item(entity) for entity in entities if entity.kind == kind), None)
        for kind in _SINGLETONS
    }
    for section, (kind, _label) in _COLLECTIONS.items():
        bible[section] = [entity_item(entity) for entity in entities if entity.kind == kind]

    return {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "project": {
            "id": project["id"],
            "title": project["title"],
            "description": project["description"],
            "status": project["status"],
        },
        "bible": bible,
        "scenes": [
            {
                "id": scene.id,
                "position": scene.position,
                "version_no": scene.version_no,
                "title": scene.title,
                "story_text": scene.story_text,
                "illustration_brief": scene.illustration_brief,
                "entity_ids": list(scene.entity_ids),
                "updated_at": scene.updated_at,
            }
            for scene in list_scenes(conn, project_id)
        ],
        "prompts": [
            {
                "id": prompt.id,
                "name": prompt.name,
                "purpose": prompt.purpose,
                "scene_id": prompt.scene_id,
                "versions": [
                    {
                        "id": version.id,
                        "version_no": version.version_no,
                        "status": version.status,
                        "text": version.text,
                        "negative_text": version.negative_text,
                        "model": version.model,
                        "settings": version.settings,
                        "based_on_version_id": version.based_on_version_id,
                        "change_note": version.change_note,
                        "created_at": version.created_at,
                    }
                    for version in reversed(list_versions(conn, prompt.id))
                ],
            }
            for prompt in list_prompts(conn, project_id)
        ],
        "images": [
            {
                "id": image.id,
                "kind": image.kind,
                "sha256": image.sha256,
                "file_ext": image.file_ext,
                "width": image.width,
                "height": image.height,
                "byte_size": image.byte_size,
                "title": image.title,
                "notes": image.notes,
                "scene_id": image.scene_id,
                "scene_version_id": image.scene_version_id,
                "prompt_version_id": image.prompt_version_id,
                "generator": image.generator,
                "generation_settings": image.generation_settings,
                "status": image.status,
                "entity_ids": list(image.entity_ids),
                "created_at": image.created_at,
            }
            for image in reversed(images)
        ],
        "reviews": [
            {
                "id": review.id,
                "image_id": review.image_id,
                "verdict": review.verdict,
                "scores": review.scores,
                "notes": review.notes,
                "reviewer": review.reviewer,
                "created_at": review.created_at,
            }
            for review in reversed(list_project_reviews(conn, project_id))
            if review.image_id in image_ids
        ],
        "issues": [
            {
                "id": issue.id,
                "image_id": issue.image_id,
                "category": issue.category,
                "severity": issue.severity,
                "description": issue.description,
                "entity_id": issue.entity_id,
                "compared_image_id": issue.compared_image_id,
                "detected_by": issue.detected_by,
                "reported_by": issue.reported_by,
                "status": issue.status,
                "resolution_note": issue.resolution_note,
                "resolved_in_image_id": issue.resolved_in_image_id,
                "created_at": issue.created_at,
            }
            for issue in reversed(list_issues(conn, project_id))
            if issue.image_id in image_ids
        ],
    }


# ----------------------------------------------------------------------------
# Vergelijken
# ----------------------------------------------------------------------------


def summarize_changes(old: dict, new: dict) -> list[str]:
    """Beschrijf in gewone taal wat er tussen twee Story Bible-documenten is veranderd."""
    lines: list[str] = []

    for key, label in (("title", "Titel"), ("description", "Omschrijving"), ("status", "Status")):
        before, after = old["project"].get(key), new["project"].get(key)
        if before != after:
            if key == "status":
                before, after = PROJECT_STATUSES.get(before, before), PROJECT_STATUSES.get(after, after)
            lines.append(f"Project – {label.lower()} gewijzigd: “{before}” → “{after}”")

    for kind, label in _SINGLETONS.items():
        before, after = old["bible"].get(kind), new["bible"].get(kind)
        if before is None and after is not None:
            lines.append(f"{label} ingevuld (versie {after['version_no']})")
        elif before is not None and after is None:
            lines.append(f"{label} verdwenen")
        elif before and after and before["version_no"] != after["version_no"]:
            lines.append(f"{label} gewijzigd: versie {before['version_no']} → {after['version_no']}")

    for section, (_kind, label) in _COLLECTIONS.items():
        lines.extend(
            _compare(
                old["bible"].get(section, []),
                new["bible"].get(section, []),
                label,
                name=lambda item: item["name"],
                changed=_version_change,
            )
        )

    lines.extend(_compare(old["scenes"], new["scenes"], "Scène", name=lambda item: item["title"], changed=_scene_change))
    lines.extend(_compare(old["prompts"], new["prompts"], "Prompt", name=lambda item: item["name"], changed=_prompt_change))
    lines.extend(
        _compare(
            old["images"],
            new["images"],
            "Afbeelding",
            name=lambda item: f"#{item['id']}" + (f" {item['title']}" if item["title"] else ""),
            changed=_image_change,
        )
    )

    new_reviews = len({item["id"] for item in new["reviews"]} - {item["id"] for item in old["reviews"]})
    if new_reviews:
        lines.append(f"{new_reviews} nieuwe beoordeling(en)")

    lines.extend(
        _compare(
            old["issues"],
            new["issues"],
            "Fout",
            name=lambda item: f"#{item['id']} ({item['description'][:60]})",
            changed=_issue_change,
        )
    )
    return lines


def _compare(old_items: list[dict], new_items: list[dict], label: str, *, name, changed) -> list[str]:
    before = {item["id"]: item for item in old_items}
    after = {item["id"]: item for item in new_items}
    lines = [f"{label} toegevoegd: {name(after[key])}" for key in after if key not in before]
    lines += [f"{label} verwijderd of gearchiveerd: {name(before[key])}" for key in before if key not in after]
    for key in after:
        if key in before:
            for detail in changed(before[key], after[key]):
                lines.append(f"{label} {name(after[key])}: {detail}")
    return lines


def _version_change(before: dict, after: dict) -> list[str]:
    if before["version_no"] == after["version_no"]:
        return []
    renamed = f" (heette “{before['name']}”)" if before["name"] != after["name"] else ""
    return [f"versie {before['version_no']} → {after['version_no']}{renamed}"]


def _scene_change(before: dict, after: dict) -> list[str]:
    details = []
    if before["version_no"] != after["version_no"]:
        details.append(f"versie {before['version_no']} → {after['version_no']}")
    if before["position"] != after["position"]:
        details.append(f"plaats {before['position']} → {after['position']}")
    return details


def _prompt_change(before: dict, after: dict) -> list[str]:
    details = []
    old_versions = {version["id"]: version for version in before["versions"]}
    for version in after["versions"]:
        previous = old_versions.get(version["id"])
        if previous is None:
            details.append(f"versie {version['version_no']} toegevoegd")
        elif previous["status"] != version["status"]:
            details.append(
                f"versie {version['version_no']}: "
                f"{PROMPT_STATUSES.get(previous['status'], previous['status'])} → "
                f"{PROMPT_STATUSES.get(version['status'], version['status'])}"
            )
    if before["name"] != after["name"]:
        details.append(f"heette “{before['name']}”")
    return details


def _image_change(before: dict, after: dict) -> list[str]:
    details = []
    if before["status"] != after["status"]:
        details.append(
            f"{IMAGE_STATUSES.get(before['status'], before['status'])} → "
            f"{IMAGE_STATUSES.get(after['status'], after['status'])}"
        )
    if before["scene_id"] != after["scene_id"]:
        details.append("gekoppeld aan een andere scène")
    if before["entity_ids"] != after["entity_ids"]:
        details.append("koppelingen met de Story Bible gewijzigd")
    return details


def _issue_change(before: dict, after: dict) -> list[str]:
    if before["status"] == after["status"]:
        return []
    return [
        f"{ISSUE_STATUSES.get(before['status'], before['status'])} → "
        f"{ISSUE_STATUSES.get(after['status'], after['status'])}"
    ]
