"""Boekprojecten: aanmaken, openen, bijwerken, archiveren."""

from __future__ import annotations

import sqlite3

from ._shared import clean_name, clean_text, record_event, require_project
from .db import Database, utc_now
from .models import Event, Project, ProjectStats, event_from_row, project_from_row
from .taxonomy import PROJECT_STATUSES, require_choice


class ProjectService:
    def __init__(self, db: Database) -> None:
        self._db = db

    # ---------------------------------------------------------------- schrijven

    def create(self, title: str, description: str = "", *, actor: str = "") -> Project:
        title = clean_name(title, "De titel")
        now = utc_now()
        with self._db.write() as conn:
            cursor = conn.execute(
                "INSERT INTO projects (title, description, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (title, clean_text(description), now, now),
            )
            project_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=project_id,
                action="project.created",
                subject_type="project",
                subject_id=project_id,
                details={"title": title},
                actor=actor,
            )
            return project_from_row(require_project(conn, project_id))

    def update(
        self,
        project_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        status: str | None = None,
        actor: str = "",
    ) -> Project:
        """Wijzig titel, omschrijving en/of status. Wat je weglaat blijft ongewijzigd.

        Deze gegevens hebben geen eigen versietabel; de oude en nieuwe waarde komen in het logboek.
        """
        with self._db.write() as conn:
            current = require_project(conn, project_id)
            new_values = {
                "title": current["title"] if title is None else clean_name(title, "De titel"),
                "description": current["description"] if description is None else clean_text(description),
                "status": current["status"]
                if status is None
                else require_choice(status, PROJECT_STATUSES, "de projectstatus"),
            }
            changes = {
                key: {"old": current[key], "new": value} for key, value in new_values.items() if current[key] != value
            }
            if changes:
                conn.execute(
                    "UPDATE projects SET title = ?, description = ?, status = ? WHERE id = ?",
                    (new_values["title"], new_values["description"], new_values["status"], project_id),
                )
                record_event(
                    conn,
                    project_id=project_id,
                    action="project.updated",
                    subject_type="project",
                    subject_id=project_id,
                    details=changes,
                    actor=actor,
                )
            return project_from_row(require_project(conn, project_id))

    def set_archived(self, project_id: int, archived: bool, *, actor: str = "") -> Project:
        with self._db.write() as conn:
            current = require_project(conn, project_id)
            if bool(current["is_archived"]) != bool(archived):
                conn.execute("UPDATE projects SET is_archived = ? WHERE id = ?", (int(archived), project_id))
                record_event(
                    conn,
                    project_id=project_id,
                    action="project.archived" if archived else "project.unarchived",
                    subject_type="project",
                    subject_id=project_id,
                    actor=actor,
                )
            return project_from_row(require_project(conn, project_id))

    # ------------------------------------------------------------------- lezen

    def get(self, project_id: int) -> Project:
        with self._db.read() as conn:
            return project_from_row(require_project(conn, project_id))

    def find(self, project_id: int) -> Project | None:
        """Zoals ``get``, maar geeft ``None`` als het project niet bestaat."""
        with self._db.read() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            return project_from_row(row) if row else None

    def list(self, *, include_archived: bool = False) -> list[Project]:
        """Alle projecten, het laatst gewijzigde eerst."""
        query = "SELECT * FROM projects"
        if not include_archived:
            query += " WHERE is_archived = 0"
        query += " ORDER BY updated_at DESC, id DESC"
        with self._db.read() as conn:
            return [project_from_row(row) for row in conn.execute(query)]

    def stats(self, project_id: int) -> ProjectStats:
        with self._db.read() as conn:
            require_project(conn, project_id)
            return _stats(conn, project_id)

    def events(self, project_id: int, *, limit: int = 50) -> list[Event]:
        """Het logboek van een project, het nieuwste eerst."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE project_id = ? ORDER BY id DESC LIMIT ?",
                (project_id, int(limit)),
            )
            return [event_from_row(row) for row in rows]


def _count(conn: sqlite3.Connection, query: str, *params: object) -> int:
    return int(conn.execute(query, params).fetchone()[0])


def _grouped(conn: sqlite3.Connection, query: str, *params: object) -> dict[str, int]:
    return {row[0]: int(row[1]) for row in conn.execute(query, params)}


def _stats(conn: sqlite3.Connection, project_id: int) -> ProjectStats:
    return ProjectStats(
        entities=_grouped(
            conn,
            "SELECT kind, COUNT(*) FROM bible_entities WHERE project_id = ? AND is_archived = 0 GROUP BY kind",
            project_id,
        ),
        scenes=_count(conn, "SELECT COUNT(*) FROM scenes WHERE project_id = ? AND is_archived = 0", project_id),
        prompts=_count(conn, "SELECT COUNT(*) FROM prompts WHERE project_id = ? AND is_archived = 0", project_id),
        prompt_versions=_count(
            conn,
            "SELECT COUNT(*) FROM prompt_versions AS v JOIN prompts AS p ON p.id = v.prompt_id"
            " WHERE p.project_id = ? AND p.is_archived = 0",
            project_id,
        ),
        approved_prompts=_count(
            conn,
            "SELECT COUNT(*) FROM prompt_versions AS v JOIN prompts AS p ON p.id = v.prompt_id"
            " WHERE p.project_id = ? AND p.is_archived = 0 AND v.status = 'approved'",
            project_id,
        ),
        reference_images=_count(
            conn,
            "SELECT COUNT(*) FROM images WHERE project_id = ? AND kind = 'reference' AND is_archived = 0",
            project_id,
        ),
        generated_images=_count(
            conn,
            "SELECT COUNT(*) FROM images WHERE project_id = ? AND kind = 'generated' AND is_archived = 0",
            project_id,
        ),
        images_by_status=_grouped(
            conn,
            "SELECT status, COUNT(*) FROM images"
            " WHERE project_id = ? AND kind = 'generated' AND is_archived = 0 GROUP BY status",
            project_id,
        ),
        scenes_with_selected_image=_count(
            conn,
            "SELECT COUNT(DISTINCT i.scene_id) FROM images AS i JOIN scenes AS s ON s.id = i.scene_id"
            " WHERE i.project_id = ? AND i.status = 'selected' AND i.is_archived = 0 AND s.is_archived = 0",
            project_id,
        ),
        reviews=_count(
            conn,
            "SELECT COUNT(*) FROM reviews AS r JOIN images AS i ON i.id = r.image_id WHERE i.project_id = ?",
            project_id,
        ),
        open_issues=_count(
            conn,
            "SELECT COUNT(*) FROM issues AS s JOIN images AS i ON i.id = s.image_id"
            " WHERE i.project_id = ? AND s.status = 'open'",
            project_id,
        ),
        snapshots=_count(conn, "SELECT COUNT(*) FROM bible_snapshots WHERE project_id = ?", project_id),
    )
