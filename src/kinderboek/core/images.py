"""Afbeeldingen: referentiebeelden en (handmatig geïmporteerde) gegenereerde beelden.

Er zijn twee soorten:

- ``reference``  een voorbeeld voor één of meer Story Bible-onderdelen (personage, locatie,
                 object of de stijl);
- ``generated``  het resultaat van een generatie, meestal voor een scène.

Van een gegenereerd beeld leggen we de **herkomst** vast: voor welke scène(versie) het is
gemaakt, met welke promptversie, in welk programma en met welke instellingen. Dat is nodig om
later te kunnen uitzoeken waarom iets fout ging en of een verbetering echt helpt.

Het bestand zelf is onveranderlijk en staat in de ``FileStore``. Afgekeurde en mislukte
beelden blijven bewaard.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from pathlib import Path

from ._shared import clean_settings, clean_text, record_event, require_project, require_row, to_json, unique_ids
from .db import Database, utc_now
from .errors import ValidationError
from .filestore import PREVIEW_PX, FileStore, StoredFile
from .models import ImageRecord, image_from_row
from .taxonomy import IMAGE_KINDS, IMAGE_STATUSES, require_choice

#: Aan deze soorten Story Bible-onderdelen kan een referentiebeeld worden gekoppeld.
REFERENCE_TARGET_KINDS: tuple[str, ...] = ("character", "location", "object", "style")


class ImageService:
    def __init__(self, db: Database, files: FileStore) -> None:
        self._db = db
        self._files = files

    # --------------------------------------------------------------- importeren

    def import_reference(
        self,
        project_id: int,
        data: bytes,
        filename: str = "",
        *,
        title: str = "",
        notes: str = "",
        entity_ids: Iterable[int] = (),
        prompt_version_id: int | None = None,
        generator: str = "",
        generation_settings: dict | None = None,
        actor: str = "",
    ) -> ImageRecord:
        """Importeer een referentiebeeld en koppel het aan Story Bible-onderdelen."""
        # Eerst het bestand (valideren + wegschrijven), dan pas de databaserij. Gaat het daarna
        # mis, dan staat er hooguit een ongebruikt bestand op schijf; nooit een rij zonder bestand.
        stored = self._files.put_image(data)
        with self._db.write() as conn:
            return _insert_image(
                conn,
                project_id=project_id,
                kind="reference",
                file=_file_fields(stored, filename),
                title=title,
                notes=notes,
                scene_id=None,
                prompt_version_id=prompt_version_id,
                generator=generator,
                generation_settings=generation_settings,
                status=None,
                entity_ids=unique_ids(entity_ids),
                actor=actor,
            )

    def import_generated(
        self,
        project_id: int,
        data: bytes,
        filename: str = "",
        *,
        scene_id: int | None = None,
        prompt_version_id: int | None = None,
        generator: str = "",
        generation_settings: dict | None = None,
        title: str = "",
        notes: str = "",
        status: str = "candidate",
        actor: str = "",
    ) -> ImageRecord:
        """Importeer een beeld dat buiten dit systeem is gegenereerd.

        ``status="rejected"`` is bedoeld voor mislukte generaties die je toch wilt bewaren.
        """
        require_choice(status, IMAGE_STATUSES, "de status")
        stored = self._files.put_image(data)
        with self._db.write() as conn:
            return _insert_image(
                conn,
                project_id=project_id,
                kind="generated",
                file=_file_fields(stored, filename),
                title=title,
                notes=notes,
                scene_id=scene_id,
                prompt_version_id=prompt_version_id,
                generator=generator,
                generation_settings=generation_settings,
                status=status,
                entity_ids=(),
                actor=actor,
            )

    def add_reference_from(
        self,
        image_id: int,
        entity_ids: Iterable[int],
        *,
        title: str = "",
        notes: str = "",
        actor: str = "",
    ) -> ImageRecord:
        """Gebruik een bestaand (meestal goedgekeurd gegenereerd) beeld óók als referentie.

        Er wordt geen bestand gekopieerd: de nieuwe referentie verwijst naar hetzelfde bestand
        en neemt de herkomst (promptversie, generator) over.
        """
        with self._db.write() as conn:
            source = get_image(conn, image_id)
            return _insert_image(
                conn,
                project_id=source.project_id,
                kind="reference",
                file={
                    "sha256": source.sha256,
                    "file_ext": source.file_ext,
                    "mime_type": source.mime_type,
                    "byte_size": source.byte_size,
                    "width": source.width,
                    "height": source.height,
                    "original_filename": source.original_filename,
                },
                title=title or source.title,
                notes=notes,
                scene_id=None,
                prompt_version_id=source.prompt_version_id,
                generator=source.generator,
                generation_settings=source.generation_settings,
                status=None,
                entity_ids=unique_ids(entity_ids),
                actor=actor,
                derived_from_image_id=source.id,
            )

    # ---------------------------------------------------------------- bijwerken

    def update_details(self, image_id: int, *, title: str, notes: str, actor: str = "") -> ImageRecord:
        """Wijzig titel en notities."""
        new_values = {"title": clean_text(title), "notes": clean_text(notes)}
        with self._db.write() as conn:
            image = get_image(conn, image_id)
            changes = _changes(image, new_values)
            if changes:
                conn.execute(
                    "UPDATE images SET title = ?, notes = ? WHERE id = ?",
                    (new_values["title"], new_values["notes"], image_id),
                )
                _record_update(conn, image, changes, actor)
            return get_image(conn, image_id)

    def set_entities(self, image_id: int, entity_ids: Iterable[int], *, actor: str = "") -> ImageRecord:
        """Leg vast welke Story Bible-onderdelen een referentiebeeld toont."""
        links = unique_ids(entity_ids)
        with self._db.write() as conn:
            image = get_image(conn, image_id)
            if image.kind != "reference":
                raise ValidationError("Alleen referentiebeelden worden direct aan Story Bible-onderdelen gekoppeld.")
            if links != image.entity_ids:
                _check_entities(conn, image.project_id, tuple(set(links) - set(image.entity_ids)))
                conn.execute("DELETE FROM image_entities WHERE image_id = ?", (image_id,))
                conn.executemany(
                    "INSERT INTO image_entities (image_id, entity_id) VALUES (?, ?)",
                    [(image_id, entity_id) for entity_id in links],
                )
                _record_update(
                    conn, image, {"entity_ids": {"old": list(image.entity_ids), "new": list(links)}}, actor
                )
            return get_image(conn, image_id)

    def update_provenance(
        self,
        image_id: int,
        *,
        scene_id: int | None,
        prompt_version_id: int | None,
        generator: str,
        generation_settings: dict | None,
        actor: str = "",
    ) -> ImageRecord:
        """Corrigeer de herkomstgegevens (bijvoorbeeld als bij het importeren de verkeerde scène is gekozen).

        De oude en nieuwe waarden komen in het logboek. Verhuist een gekozen beeld naar een
        andere scène, dan wordt het daar weer kandidaat.
        """
        with self._db.write() as conn:
            image = get_image(conn, image_id)
            if image.kind != "generated" and scene_id is not None:
                raise ValidationError("Een referentiebeeld hoort niet bij een scène.")
            _check_prompt_version(conn, image.project_id, prompt_version_id)
            new_values = {
                "scene_id": scene_id,
                "prompt_version_id": prompt_version_id,
                "generator": clean_text(generator),
                "generation_settings": clean_settings(generation_settings),
            }
            changes = _changes(image, new_values)
            if not changes:
                return image
            scene_version_id = image.scene_version_id
            status = image.status
            if "scene_id" in changes:
                scene_version_id = _current_scene_version_id(conn, image.project_id, scene_id)
                if status == "selected":
                    status = "candidate"
                    changes["status"] = {"old": "selected", "new": "candidate"}
            conn.execute(
                "UPDATE images SET scene_id = ?, scene_version_id = ?, prompt_version_id = ?, generator = ?,"
                " generation_settings = ?, status = ? WHERE id = ?",
                (
                    scene_id,
                    scene_version_id,
                    prompt_version_id,
                    new_values["generator"],
                    to_json(new_values["generation_settings"]),
                    status,
                    image_id,
                ),
            )
            _record_update(conn, image, changes, actor)
            return get_image(conn, image_id)

    def set_status(self, image_id: int, status: str, *, actor: str = "") -> ImageRecord:
        """Wijzig de status van een gegenereerd beeld: kandidaat, gekozen voor het boek of afgekeurd.

        Per scène is hooguit één beeld gekozen: kies je een ander, dan wordt het vorige weer kandidaat.
        """
        require_choice(status, IMAGE_STATUSES, "de status")
        with self._db.write() as conn:
            image = get_image(conn, image_id)
            if image.kind != "generated":
                raise ValidationError("Alleen gegenereerde beelden hebben een status.")
            if image.status == status:
                return image
            details: dict = {"old": image.status, "new": status}
            if status == "selected":
                if image.scene_id is None:
                    raise ValidationError("Koppel het beeld eerst aan een scène voordat je het kiest voor het boek.")
                if image.is_archived:
                    raise ValidationError("Een gearchiveerd beeld kan niet voor het boek worden gekozen.")
                demoted = _demote_selected(conn, image.scene_id)
                if demoted is not None:
                    details["replaces_image_id"] = demoted
            conn.execute("UPDATE images SET status = ? WHERE id = ?", (status, image_id))
            record_event(
                conn,
                project_id=image.project_id,
                action="image.status_changed",
                subject_type="image",
                subject_id=image_id,
                details=details,
                actor=actor,
            )
            return get_image(conn, image_id)

    def set_archived(self, image_id: int, archived: bool, *, actor: str = "") -> ImageRecord:
        """Archiveer een beeld (uit het zicht, niet weg). Een gekozen beeld wordt daarbij weer kandidaat."""
        with self._db.write() as conn:
            image = get_image(conn, image_id)
            if image.is_archived != bool(archived):
                if archived and image.status == "selected":
                    conn.execute("UPDATE images SET status = 'candidate' WHERE id = ?", (image_id,))
                conn.execute("UPDATE images SET is_archived = ? WHERE id = ?", (int(archived), image_id))
                record_event(
                    conn,
                    project_id=image.project_id,
                    action="image.archived" if archived else "image.unarchived",
                    subject_type="image",
                    subject_id=image_id,
                    actor=actor,
                )
            return get_image(conn, image_id)

    # ------------------------------------------------------------------- lezen

    def get(self, image_id: int) -> ImageRecord:
        with self._db.read() as conn:
            return get_image(conn, image_id)

    def list(
        self,
        project_id: int,
        *,
        kind: str | None = None,
        scene_id: int | None = None,
        status: str | None = None,
        include_archived: bool = False,
    ) -> list[ImageRecord]:
        """De beelden van een project, het nieuwste eerst. Filters zijn optioneel."""
        with self._db.read() as conn:
            return list_images(
                conn, project_id, kind=kind, scene_id=scene_id, status=status, include_archived=include_archived
            )

    def for_entity(self, entity_id: int) -> list[ImageRecord]:
        """Alle actieve beelden waarop dit Story Bible-onderdeel hoort te staan.

        Eerst de referentiebeelden die eraan gekoppeld zijn, daarna de gegenereerde beelden van
        de scènes waarin het onderdeel voorkomt, in boekvolgorde. Dit is de basis voor het
        vergelijken van één personage of object door het hele boek heen.
        """
        with self._db.read() as conn:
            reference_rows = conn.execute(
                "SELECT i.* FROM images AS i JOIN image_entities AS l ON l.image_id = i.id"
                " WHERE l.entity_id = ? AND i.is_archived = 0 ORDER BY i.id",
                (entity_id,),
            ).fetchall()
            generated_rows = conn.execute(
                "SELECT i.* FROM images AS i"
                " JOIN scenes_current AS c ON c.id = i.scene_id"
                " JOIN scene_version_entities AS l ON l.scene_version_id = c.version_id"
                " WHERE l.entity_id = ? AND i.kind = 'generated' AND i.is_archived = 0 AND c.is_archived = 0"
                " ORDER BY c.position, i.id",
                (entity_id,),
            ).fetchall()
            return [image_from_row(row, _links(conn, row["id"])) for row in (*reference_rows, *generated_rows)]

    # ---------------------------------------------------------------- bestanden

    def path(self, image: ImageRecord) -> Path:
        """Het pad van het originele bestand."""
        return self._files.path(image.sha256, image.file_ext)

    def preview(self, image: ImageRecord, max_px: int = PREVIEW_PX) -> Path:
        """Het pad van een verkleinde kopie (wordt zo nodig gemaakt)."""
        return self._files.preview_path(image.sha256, image.file_ext, max_px)

    def file_exists(self, image: ImageRecord) -> bool:
        return self._files.exists(image.sha256, image.file_ext)

    def file_problems(self, project_id: int | None = None) -> list[tuple[ImageRecord, str]]:
        """Controleer of van elk beeld het bestand er nog is en klopt met zijn hash.

        Geeft alleen de probleemgevallen terug, als ``(beeld, "missing" | "corrupt")``.
        """
        query = "SELECT * FROM images"
        params: tuple = ()
        if project_id is not None:
            query += " WHERE project_id = ?"
            params = (project_id,)
        with self._db.read() as conn:
            images = [image_from_row(row) for row in conn.execute(query + " ORDER BY id", params)]
        problems: list[tuple[ImageRecord, str]] = []
        checked: dict[tuple[str, str], str] = {}
        for image in images:
            key = (image.sha256, image.file_ext)
            if key not in checked:
                checked[key] = self._files.check(*key)
            if checked[key] != "ok":
                problems.append((image, checked[key]))
        return problems


# ----------------------------------------------------------------------------
# Interne bouwstenen (werken op een bestaande verbinding/transactie)
# ----------------------------------------------------------------------------


def get_image(conn: sqlite3.Connection, image_id: int) -> ImageRecord:
    row = require_row(
        conn.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone(),
        f"Afbeelding {image_id}",
    )
    return image_from_row(row, _links(conn, image_id))


def list_images(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    kind: str | None = None,
    scene_id: int | None = None,
    status: str | None = None,
    include_archived: bool = False,
) -> list[ImageRecord]:
    query = "SELECT * FROM images WHERE project_id = ?"
    params: list[object] = [project_id]
    if kind is not None:
        query += " AND kind = ?"
        params.append(require_choice(kind, IMAGE_KINDS, "de soort afbeelding"))
    if scene_id is not None:
        query += " AND scene_id = ?"
        params.append(scene_id)
    if status is not None:
        query += " AND status = ?"
        params.append(require_choice(status, IMAGE_STATUSES, "de status"))
    if not include_archived:
        query += " AND is_archived = 0"
    query += " ORDER BY id DESC"
    rows = conn.execute(query, params).fetchall()
    links: dict[int, list[int]] = {}
    for link in conn.execute(
        "SELECT l.image_id, l.entity_id FROM image_entities AS l JOIN images AS i ON i.id = l.image_id"
        " WHERE i.project_id = ? ORDER BY l.entity_id",
        (project_id,),
    ):
        links.setdefault(link["image_id"], []).append(link["entity_id"])
    return [image_from_row(row, tuple(links.get(row["id"], ()))) for row in rows]


def _links(conn: sqlite3.Connection, image_id: int) -> tuple[int, ...]:
    rows = conn.execute("SELECT entity_id FROM image_entities WHERE image_id = ? ORDER BY entity_id", (image_id,))
    return tuple(int(row[0]) for row in rows)


def _file_fields(stored: StoredFile, filename: str) -> dict:
    return {
        "sha256": stored.sha256,
        "file_ext": stored.ext,
        "mime_type": stored.mime_type,
        "byte_size": stored.byte_size,
        "width": stored.width,
        "height": stored.height,
        # Alleen de naam bewaren, nooit een pad van de computer van de gebruiker.
        "original_filename": clean_text(filename).replace("\\", "/").rsplit("/", 1)[-1][:255],
    }


def _check_entities(conn: sqlite3.Connection, project_id: int, entity_ids: tuple[int, ...]) -> None:
    for entity_id in entity_ids:
        row = conn.execute("SELECT project_id, kind FROM bible_entities WHERE id = ?", (entity_id,)).fetchone()
        if row is None:
            raise ValidationError(f"Story Bible-onderdeel {entity_id} bestaat niet.")
        if row["project_id"] != project_id:
            raise ValidationError(f"Story Bible-onderdeel {entity_id} hoort bij een ander project.")
        if row["kind"] not in REFERENCE_TARGET_KINDS:
            raise ValidationError(
                "Een referentiebeeld kan alleen bij een personage, locatie, object of de stijl horen."
            )


def _check_prompt_version(conn: sqlite3.Connection, project_id: int, prompt_version_id: int | None) -> None:
    if prompt_version_id is None:
        return
    row = conn.execute(
        "SELECT p.project_id FROM prompt_versions AS v JOIN prompts AS p ON p.id = v.prompt_id WHERE v.id = ?",
        (prompt_version_id,),
    ).fetchone()
    if row is None:
        raise ValidationError(f"Promptversie {prompt_version_id} bestaat niet.")
    if row["project_id"] != project_id:
        raise ValidationError(f"Promptversie {prompt_version_id} hoort bij een ander project.")


def _current_scene_version_id(conn: sqlite3.Connection, project_id: int, scene_id: int | None) -> int | None:
    """De versie van de scène die op dit moment geldt; die leggen we vast als herkomst."""
    if scene_id is None:
        return None
    row = conn.execute("SELECT project_id, version_id FROM scenes_current WHERE id = ?", (scene_id,)).fetchone()
    if row is None:
        raise ValidationError(f"Scène {scene_id} bestaat niet.")
    if row["project_id"] != project_id:
        raise ValidationError(f"Scène {scene_id} hoort bij een ander project.")
    return int(row["version_id"])


def _demote_selected(conn: sqlite3.Connection, scene_id: int) -> int | None:
    """Maak het nu gekozen beeld van een scène weer kandidaat. Geeft het id terug (of None)."""
    row = conn.execute("SELECT id FROM images WHERE scene_id = ? AND status = 'selected'", (scene_id,)).fetchone()
    if row is None:
        return None
    conn.execute("UPDATE images SET status = 'candidate' WHERE id = ?", (row["id"],))
    return int(row["id"])


def _changes(image: ImageRecord, new_values: dict) -> dict:
    return {
        key: {"old": getattr(image, key), "new": value}
        for key, value in new_values.items()
        if getattr(image, key) != value
    }


def _record_update(conn: sqlite3.Connection, image: ImageRecord, changes: dict, actor: str) -> None:
    record_event(
        conn,
        project_id=image.project_id,
        action="image.updated",
        subject_type="image",
        subject_id=image.id,
        details=changes,
        actor=actor,
    )


def _insert_image(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    kind: str,
    file: dict,
    title: str,
    notes: str,
    scene_id: int | None,
    prompt_version_id: int | None,
    generator: str,
    generation_settings: dict | None,
    status: str | None,
    entity_ids: tuple[int, ...],
    actor: str,
    derived_from_image_id: int | None = None,
) -> ImageRecord:
    require_project(conn, project_id)
    scene_version_id = _current_scene_version_id(conn, project_id, scene_id)
    _check_prompt_version(conn, project_id, prompt_version_id)
    _check_entities(conn, project_id, entity_ids)

    # Exact hetzelfde bestand nogmaals importeren voor hetzelfde doel is vrijwel altijd een vergissing.
    duplicate = conn.execute(
        "SELECT id FROM images WHERE project_id = ? AND sha256 = ? AND kind = ? AND scene_id IS ? AND is_archived = 0",
        (project_id, file["sha256"], kind, scene_id),
    ).fetchone()
    if duplicate is not None:
        raise ValidationError(f"Dit bestand staat al in dit project als afbeelding #{duplicate['id']}.")

    details: dict = {"kind": kind, "sha256": file["sha256"]}
    if status == "selected":
        if scene_id is None:
            raise ValidationError("Koppel het beeld aan een scène om het voor het boek te kiezen.")
        demoted = _demote_selected(conn, scene_id)
        if demoted is not None:
            details["replaces_image_id"] = demoted
    if derived_from_image_id is not None:
        details["derived_from_image_id"] = derived_from_image_id

    cursor = conn.execute(
        "INSERT INTO images"
        " (project_id, kind, sha256, file_ext, mime_type, byte_size, width, height, original_filename,"
        "  title, notes, scene_id, scene_version_id, prompt_version_id, generator, generation_settings,"
        "  status, created_by, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            project_id,
            kind,
            file["sha256"],
            file["file_ext"],
            file["mime_type"],
            file["byte_size"],
            file["width"],
            file["height"],
            file["original_filename"],
            clean_text(title),
            clean_text(notes),
            scene_id,
            scene_version_id,
            prompt_version_id,
            clean_text(generator),
            to_json(clean_settings(generation_settings)),
            status,
            clean_text(actor),
            utc_now(),
        ),
    )
    image_id = int(cursor.lastrowid)
    conn.executemany(
        "INSERT INTO image_entities (image_id, entity_id) VALUES (?, ?)",
        [(image_id, entity_id) for entity_id in entity_ids],
    )
    record_event(
        conn,
        project_id=project_id,
        action="image.imported",
        subject_type="image",
        subject_id=image_id,
        details=details,
        actor=actor,
    )
    return get_image(conn, image_id)
