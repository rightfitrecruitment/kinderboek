"""Scènes: de verhaaltekst per pagina, de beschrijving van de illustratie en wie/wat erin voorkomt.

Een scène heeft twee soorten gegevens:

- **inhoud** (titel, verhaaltekst, illustratiebeschrijving, gekoppelde Story Bible-onderdelen):
  dit is geversioneerd, precies zoals de onderdelen van de Story Bible;
- **plaats in het boek** (``position``): dit is structuur en wordt niet per scène geversioneerd.
  Wijzigingen in de volgorde staan in het logboek en in snapshots van de hele bible.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable

from ._shared import (
    archive_choice,
    clean_name,
    clean_text,
    next_version_no,
    record_event,
    require_editable,
    require_row,
    unique_ids,
)
from .db import Database, utc_now
from .errors import NotFoundError, ValidationError
from .models import Scene, SceneVersion, scene_from_row, scene_version_from_row
from .taxonomy import CAST_KINDS


class SceneService:
    def __init__(self, db: Database) -> None:
        self._db = db

    # ---------------------------------------------------------------- schrijven

    def create(
        self,
        project_id: int,
        title: str,
        story_text: str = "",
        illustration_brief: str = "",
        entity_ids: Iterable[int] = (),
        *,
        change_note: str = "",
        actor: str = "",
    ) -> Scene:
        """Voeg een scène toe aan het einde van het boek (versie 1)."""
        title = clean_name(title, "De titel")
        links = unique_ids(entity_ids)
        with self._db.write() as conn:
            require_editable(conn, project_id)
            _check_links(conn, project_id, links)
            position = 1 + int(
                conn.execute(
                    "SELECT COUNT(*) FROM scenes WHERE project_id = ? AND is_archived = 0", (project_id,)
                ).fetchone()[0]
            )
            cursor = conn.execute(
                "INSERT INTO scenes (project_id, position, created_at) VALUES (?, ?, ?)",
                (project_id, position, utc_now()),
            )
            scene_id = int(cursor.lastrowid)
            _insert_version(conn, scene_id, title, story_text, illustration_brief, links, change_note, actor)
            record_event(
                conn,
                project_id=project_id,
                action="scene.created",
                subject_type="scene",
                subject_id=scene_id,
                details={"title": title, "position": position},
                actor=actor,
            )
            return get_scene(conn, scene_id)

    def update(
        self,
        scene_id: int,
        title: str,
        story_text: str,
        illustration_brief: str,
        entity_ids: Iterable[int],
        *,
        change_note: str = "",
        actor: str = "",
    ) -> Scene:
        """Sla een nieuwe versie van de inhoud op. Is er niets veranderd, dan komt er géén versie bij."""
        title = clean_name(title, "De titel")
        story_text = clean_text(story_text)
        illustration_brief = clean_text(illustration_brief)
        links = unique_ids(entity_ids)
        with self._db.write() as conn:
            current = get_scene(conn, scene_id)
            require_editable(conn, current.project_id)
            unchanged = (
                title == current.title
                and story_text == current.story_text
                and illustration_brief == current.illustration_brief
                and links == current.entity_ids
            )
            if unchanged:
                return current
            # Alleen nieuw toegevoegde koppelingen controleren: een bestaande koppeling naar een
            # inmiddels gearchiveerd onderdeel mag gewoon blijven staan.
            _check_links(conn, current.project_id, tuple(set(links) - set(current.entity_ids)))
            version_no = _insert_version(
                conn, scene_id, title, story_text, illustration_brief, links, change_note, actor
            )
            record_event(
                conn,
                project_id=current.project_id,
                action="scene.version_added",
                subject_type="scene",
                subject_id=scene_id,
                details={"title": title, "version_no": version_no},
                actor=actor,
            )
            return get_scene(conn, scene_id)

    def restore(self, scene_id: int, version_no: int, *, actor: str = "") -> Scene:
        """Zet een oude versie terug door hem als nieuwe versie toe te voegen (inclusief koppelingen)."""
        with self._db.write() as conn:
            current = get_scene(conn, scene_id)
            require_editable(conn, current.project_id)
            old = _get_version(conn, scene_id, version_no)
            unchanged = (
                old.title == current.title
                and old.story_text == current.story_text
                and old.illustration_brief == current.illustration_brief
                and old.entity_ids == current.entity_ids
            )
            if unchanged:
                return current
            new_version_no = _insert_version(
                conn,
                scene_id,
                old.title,
                old.story_text,
                old.illustration_brief,
                old.entity_ids,
                f"Hersteld vanaf versie {version_no}",
                actor,
            )
            record_event(
                conn,
                project_id=current.project_id,
                action="scene.restored",
                subject_type="scene",
                subject_id=scene_id,
                details={"title": old.title, "from_version": version_no, "version_no": new_version_no},
                actor=actor,
            )
            return get_scene(conn, scene_id)

    def move(self, scene_id: int, offset: int, *, actor: str = "") -> Scene:
        """Schuif een scène ``offset`` plaatsen op (negatief = naar voren, positief = naar achteren)."""
        with self._db.write() as conn:
            scene = get_scene(conn, scene_id)
            require_editable(conn, scene.project_id)
            if scene.is_archived:
                raise ValidationError("Een gearchiveerde scène heeft geen plaats in het boek.")
            order = _active_ids(conn, scene.project_id)
            old_index = order.index(scene_id)
            new_index = max(0, min(len(order) - 1, old_index + int(offset)))
            if new_index != old_index:
                order.insert(new_index, order.pop(old_index))
                _apply_order(conn, order)
                record_event(
                    conn,
                    project_id=scene.project_id,
                    action="scene.reordered",
                    subject_type="scene",
                    subject_id=scene_id,
                    details={"title": scene.title, "from": old_index + 1, "to": new_index + 1},
                    actor=actor,
                )
            return get_scene(conn, scene_id)

    def reorder(self, project_id: int, ordered_scene_ids: Iterable[int], *, actor: str = "") -> list[Scene]:
        """Leg de volgorde van alle actieve scènes in één keer vast."""
        new_order = [int(scene_id) for scene_id in ordered_scene_ids]
        with self._db.write() as conn:
            require_editable(conn, project_id)
            current_order = _active_ids(conn, project_id)
            if sorted(new_order) != sorted(current_order):
                raise ValidationError("De nieuwe volgorde moet precies alle actieve scènes van dit project bevatten.")
            if new_order != current_order:
                _apply_order(conn, new_order)
                record_event(
                    conn,
                    project_id=project_id,
                    action="scene.reordered",
                    subject_type="project",
                    subject_id=project_id,
                    details={"order": new_order},
                    actor=actor,
                )
            return list_scenes(conn, project_id)

    def set_archived(self, scene_id: int, archived: bool, *, actor: str = "") -> Scene:
        """Archiveer een scène (hij verdwijnt uit het boek) of haal hem terug (achteraan)."""
        archived = archive_choice(archived)
        with self._db.write() as conn:
            scene = get_scene(conn, scene_id)
            require_editable(conn, scene.project_id)
            if scene.is_archived != bool(archived):
                if archived:
                    conn.execute("UPDATE scenes SET is_archived = 1, position = 0 WHERE id = ?", (scene_id,))
                    _apply_order(conn, _active_ids(conn, scene.project_id))  # gat in de nummering dichten
                else:
                    position = 1 + len(_active_ids(conn, scene.project_id))
                    conn.execute(
                        "UPDATE scenes SET is_archived = 0, position = ? WHERE id = ?", (position, scene_id)
                    )
                record_event(
                    conn,
                    project_id=scene.project_id,
                    action="scene.archived" if archived else "scene.unarchived",
                    subject_type="scene",
                    subject_id=scene_id,
                    details={"title": scene.title},
                    actor=actor,
                )
            return get_scene(conn, scene_id)

    # ------------------------------------------------------------------- lezen

    def get(self, scene_id: int) -> Scene:
        with self._db.read() as conn:
            return get_scene(conn, scene_id)

    def list(self, project_id: int, *, include_archived: bool = False) -> list[Scene]:
        """De scènes in boekvolgorde; gearchiveerde (indien gevraagd) achteraan."""
        with self._db.read() as conn:
            return list_scenes(conn, project_id, include_archived=include_archived)

    def history(self, scene_id: int) -> list[SceneVersion]:
        """Alle versies van een scène, de nieuwste eerst."""
        with self._db.read() as conn:
            get_scene(conn, scene_id)
            rows = conn.execute(
                "SELECT * FROM scene_versions WHERE scene_id = ? ORDER BY version_no DESC", (scene_id,)
            ).fetchall()
            return [scene_version_from_row(row, _version_links(conn, row["id"])) for row in rows]

    def get_version(self, scene_id: int, version_no: int) -> SceneVersion:
        with self._db.read() as conn:
            return _get_version(conn, scene_id, version_no)

    def featuring(self, entity_id: int) -> list[Scene]:
        """De actieve scènes waarin dit Story Bible-onderdeel (in de huidige versie) voorkomt."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT c.* FROM scenes_current AS c"
                " JOIN scene_version_entities AS l ON l.scene_version_id = c.version_id"
                " WHERE l.entity_id = ? AND c.is_archived = 0 ORDER BY c.position, c.id",
                (entity_id,),
            ).fetchall()
            return [scene_from_row(row, _version_links(conn, row["version_id"])) for row in rows]


# ----------------------------------------------------------------------------
# Interne bouwstenen (werken op een bestaande verbinding/transactie)
# ----------------------------------------------------------------------------


def get_scene(conn: sqlite3.Connection, scene_id: int) -> Scene:
    row = require_row(
        conn.execute("SELECT * FROM scenes_current WHERE id = ?", (scene_id,)).fetchone(),
        f"Scène {scene_id}",
    )
    return scene_from_row(row, _version_links(conn, row["version_id"]))


def list_scenes(conn: sqlite3.Connection, project_id: int, *, include_archived: bool = False) -> list[Scene]:
    query = "SELECT * FROM scenes_current WHERE project_id = ?"
    if not include_archived:
        query += " AND is_archived = 0"
    query += " ORDER BY is_archived, position, id"
    rows = conn.execute(query, (project_id,)).fetchall()
    return [scene_from_row(row, _version_links(conn, row["version_id"])) for row in rows]


def _version_links(conn: sqlite3.Connection, scene_version_id: int) -> tuple[int, ...]:
    rows = conn.execute(
        "SELECT entity_id FROM scene_version_entities WHERE scene_version_id = ? ORDER BY entity_id",
        (scene_version_id,),
    )
    return tuple(int(row[0]) for row in rows)


def _get_version(conn: sqlite3.Connection, scene_id: int, version_no: int) -> SceneVersion:
    row = conn.execute(
        "SELECT * FROM scene_versions WHERE scene_id = ? AND version_no = ?", (scene_id, version_no)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"Versie {version_no} van scène {scene_id} bestaat niet.")
    return scene_version_from_row(row, _version_links(conn, row["id"]))


def _check_links(conn: sqlite3.Connection, project_id: int, entity_ids: tuple[int, ...]) -> None:
    """Koppelingen mogen alleen wijzen naar personages, locaties en objecten van hetzelfde project."""
    for entity_id in entity_ids:
        row = conn.execute("SELECT project_id, kind FROM bible_entities WHERE id = ?", (entity_id,)).fetchone()
        if row is None:
            raise ValidationError(f"Story Bible-onderdeel {entity_id} bestaat niet.")
        if row["project_id"] != project_id:
            raise ValidationError(f"Story Bible-onderdeel {entity_id} hoort bij een ander project.")
        if row["kind"] not in CAST_KINDS:
            raise ValidationError("Alleen personages, locaties en objecten kunnen aan een scène worden gekoppeld.")


def _insert_version(
    conn: sqlite3.Connection,
    scene_id: int,
    title: str,
    story_text: str,
    illustration_brief: str,
    entity_ids: tuple[int, ...],
    change_note: str,
    actor: str,
) -> int:
    version_no = next_version_no(conn, "scene_versions", "scene_id", scene_id)
    cursor = conn.execute(
        "INSERT INTO scene_versions"
        " (scene_id, version_no, title, story_text, illustration_brief, change_note, created_by, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            scene_id,
            version_no,
            title,
            clean_text(story_text),
            clean_text(illustration_brief),
            clean_text(change_note),
            clean_text(actor),
            utc_now(),
        ),
    )
    scene_version_id = int(cursor.lastrowid)
    conn.executemany(
        "INSERT INTO scene_version_entities (scene_version_id, entity_id) VALUES (?, ?)",
        [(scene_version_id, entity_id) for entity_id in entity_ids],
    )
    return version_no


def _active_ids(conn: sqlite3.Connection, project_id: int) -> list[int]:
    rows = conn.execute(
        "SELECT id FROM scenes WHERE project_id = ? AND is_archived = 0 ORDER BY position, id", (project_id,)
    )
    return [int(row[0]) for row in rows]


def _apply_order(conn: sqlite3.Connection, ordered_ids: list[int]) -> None:
    """Nummer de scènes 1..n in de gegeven volgorde."""
    conn.executemany(
        "UPDATE scenes SET position = ? WHERE id = ?",
        [(position, scene_id) for position, scene_id in enumerate(ordered_ids, start=1)],
    )
