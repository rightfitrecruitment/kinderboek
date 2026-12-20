"""Boekprojecten: aanmaken, openen, bijwerken, archiveren, heropenen.

De status volgt een vaste weg (``taxonomy.PROJECT_STATUS_TRANSITIONS``): concept, in productie,
ter beoordeling, afgerond. Van "ter beoordeling" kan het terug naar productie (herzien). Een
afgerond project is alleen-lezen; het gaat alleen terug naar productie via ``reopen``, met een
reden die in het logboek komt. Een gearchiveerd project verandert niet van status.

Titel en omschrijving zijn de interne naam van het project, niet de inhoud van het boek. Die mogen
altijd worden aangepast, ook bij een afgerond project.

Loopt er een productie (``core/production.py``), dan volgt de status van het project die van de
productie, in dezelfde transactie: ``apply_job_status`` (ontwerp §3.8).
"""

from __future__ import annotations

import sqlite3
from collections import deque

from ._shared import archive_choice, clean_name, clean_text, edit_lock, record_event, require_project
from .db import SQLITE_INTEGERS, Database, utc_now
from .errors import ValidationError
from .models import Event, Project, ProjectStats, event_from_row, project_from_row
from .taxonomy import (
    JOB_STATUSES,
    LOCKED_PROJECT_STATUSES,
    PROJECT_REOPEN,
    PROJECT_STATUS_TRANSITIONS,
    PROJECT_STATUSES,
    next_statuses,
    require_choice,
    transition_problem,
)

#: De reden voor heropenen is een korte toelichting, geen verslag.
MAX_REASON_LENGTH = 2000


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

        Een nieuwe status moet een toegestane volgende stap zijn (``allowed_statuses``). Een afgerond
        project heropen je met ``reopen``. Deze gegevens hebben geen eigen versietabel; de oude en
        nieuwe waarde komen in het logboek.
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
            if new_values["status"] != current["status"]:
                problem = _status_problem(current, new_values["status"])
                if problem:
                    raise ValidationError(problem)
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

    def reopen(self, project_id: int, reason: str, *, actor: str = "") -> Project:
        """Heropen een afgerond project: het gaat terug naar "in productie" en is weer te bewerken.

        Een reden is verplicht; die komt met de oude en nieuwe status in het logboek.
        """
        reason = clean_text(reason)
        if not reason:
            raise ValidationError("Geef een reden op: waarom wordt dit afgeronde project heropend?")
        if len(reason) > MAX_REASON_LENGTH:
            raise ValidationError(f"De reden mag hooguit {MAX_REASON_LENGTH} tekens lang zijn.")
        old_status, new_status = PROJECT_REOPEN
        with self._db.write() as conn:
            current = require_project(conn, project_id)
            if current["is_archived"]:
                raise ValidationError(_ARCHIVED_STATUS_MESSAGE)
            if current["status"] != old_status:
                label = PROJECT_STATUSES.get(current["status"], current["status"])
                raise ValidationError(
                    f"Alleen een afgerond project kan worden heropend; dit project heeft de status '{label}'."
                )
            conn.execute("UPDATE projects SET status = ? WHERE id = ?", (new_status, project_id))
            record_event(
                conn,
                project_id=project_id,
                action="project.reopened",
                subject_type="project",
                subject_id=project_id,
                details={"old": old_status, "new": new_status, "reason": reason},
                actor=actor,
            )
            return project_from_row(require_project(conn, project_id))

    def set_archived(self, project_id: int, archived: bool, *, actor: str = "") -> Project:
        archived = archive_choice(archived)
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

    def allowed_statuses(self, project_id: int) -> tuple[str, ...]:
        """De statussen die je nu met ``update`` kunt kiezen (heropenen niet: zie ``can_reopen``)."""
        with self._db.read() as conn:
            current = require_project(conn, project_id)
            return tuple(
                status
                for status in next_statuses(PROJECT_STATUS_TRANSITIONS, current["status"])
                if not _status_problem(current, status)
            )

    def can_reopen(self, project_id: int) -> bool:
        """Kan dit project nu worden heropend (afgerond en niet gearchiveerd)?"""
        with self._db.read() as conn:
            current = require_project(conn, project_id)
            return not current["is_archived"] and current["status"] == PROJECT_REOPEN[0]

    def edit_lock(self, project_id: int) -> str:
        """Waarom de inhoud van dit project nu niet mag veranderen (leeg = het mag).

        Dezelfde regel die de services toepassen (``_shared.require_editable``); een scherm kan
        hiermee vooraf zeggen dat het project alleen-lezen is.
        """
        with self._db.read() as conn:
            return edit_lock(require_project(conn, project_id))

    def find(self, project_id: int) -> Project | None:
        """Zoals ``get``, maar geeft ``None`` als het project niet bestaat."""
        if isinstance(project_id, int) and project_id not in SQLITE_INTEGERS:
            return None  # zo'n getal kan de database niet eens zoeken (bevinding GEH-X1)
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
        if isinstance(project_id, int) and project_id not in SQLITE_INTEGERS:
            return []  # zo'n project kan niet bestaan (bevinding GEH-X1)
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE project_id = ? ORDER BY id DESC LIMIT ?",
                (project_id, int(limit)),
            )
            return [event_from_row(row) for row in rows]


_ARCHIVED_STATUS_MESSAGE = "Dit project is gearchiveerd en verandert niet van status. Zet het eerst terug (Projecten)."


# ----------------------------------------------------------------------------
# Het project volgt de productie (ontwerp §3.8)
# ----------------------------------------------------------------------------

#: Welke projectstatus hoort bij een status van de productie. Een geannuleerde productie laat het project
#: staan, en staat daarom niet in deze tabel.
JOB_PROJECT_STATUS: dict[str, str] = {
    "queued": "in_production",
    "running": "in_production",
    "needs_input": "in_production",
    "blocked": "in_production",
    "revision_requested": "in_production",
    "awaiting_human_review": "in_review",
    "approved": "in_review",
    "completed": "completed",
}


def project_status_for_job(project_status: str, job_status: str) -> str | None:
    """De status die het project volgens de productie moet krijgen, of ``None`` als er niets verandert.

    Niets verandert als het project die status al heeft, als de productie is geannuleerd, als het project
    is afgerond (dat gaat nooit vanzelf terug: heropenen blijft een handeling van een mens, met een reden)
    en bij een productie in de wachtrij van een project dat nog een concept is: dat gaat pas "in productie"
    bij de eerste reservering (``acquire_lease``, status 'running').
    """
    target = JOB_PROJECT_STATUS.get(job_status)
    if target is None or target == project_status or project_status in LOCKED_PROJECT_STATUSES:
        return None
    if job_status == "queued" and project_status == "draft":
        return None
    return target


def _project_status_path(current: str, target: str) -> list[str]:
    """De kortste weg van ``current`` naar ``target`` langs de toegestane overgangen, zonder ``current``.

    Heropenen (``PROJECT_REOPEN``) telt niet mee: dat doet alleen een mens. Leeg als er geen weg is.
    """
    paths: dict[str, list[str]] = {current: []}
    waiting = deque([current])
    while waiting:
        here = waiting.popleft()
        for there in PROJECT_STATUS_TRANSITIONS.get(here, ()):
            if (here, there) == PROJECT_REOPEN or there in paths:
                continue
            paths[there] = [*paths[here], there]
            waiting.append(there)
    return paths.get(target, [])


def apply_job_status(conn: sqlite3.Connection, project_id: int, job_status: str, *, actor: str) -> str | None:
    """Zet het project op de status die bij ``job_status`` van zijn productie hoort (ontwerp §3.8).

    Een bouwsteen op een open verbinding: de aanroeper (``core/production.py``) wijzigt de productie en het
    project in dezelfde transactie, eerst de productie en dan het project. Wachtrij, bezig, wacht op invoer,
    tegengehouden en herziening gevraagd = "in productie"; wacht op beoordeling en goedgekeurd = "ter
    beoordeling"; afgerond = "afgerond". Ligt de gewenste status verder dan één stap (bijvoorbeeld van
    concept naar ter beoordeling), dan loopt het project de toegestane overgangen af, met per overgang een
    regel ``project.updated`` in het logboek. Zie ``project_status_for_job`` voor wanneer er niets verandert.

    Een gearchiveerd project verandert niet van status (migratie 0004 weigert het ook); dat blijft dan
    zoals het is, en ``ProductionService.reconcile`` zet het later recht.

    Geeft de nieuwe projectstatus, of ``None`` als er niets veranderde.
    """
    if not isinstance(job_status, str):
        raise ValidationError(f"Ongeldige waarde voor de status van de productie: {job_status!r}.")
    require_choice(job_status, JOB_STATUSES, "de status van de productie")
    project = require_project(conn, project_id)
    current = project["status"]
    target = project_status_for_job(current, job_status)
    if target is None or project["is_archived"]:
        return None
    path = _project_status_path(current, target)
    if not path:
        return None
    for new_status in path:
        try:
            # Bewaakt: alleen als het project nog precies zo staat als hierboven gelezen.
            changed = conn.execute(
                "UPDATE projects SET status = ? WHERE id = ? AND status = ? AND is_archived = 0",
                (new_status, project_id, current),
            ).rowcount
        except sqlite3.IntegrityError as exc:
            raise ValidationError(
                f"De database weigert de status '{new_status}' voor project {project_id} ({exc})."
                " Er is niets vastgelegd."
            ) from exc
        if changed != 1:
            raise ValidationError(f"Project {project_id} veranderde intussen van status. Er is niets vastgelegd.")
        record_event(
            conn,
            project_id=project_id,
            action="project.updated",
            subject_type="project",
            subject_id=project_id,
            details={"status": {"old": current, "new": new_status}, "job_status": job_status},
            actor=actor,
        )
        current = new_status
    return current


def _status_problem(current: sqlite3.Row, new_status: str) -> str:
    """Leeg als het project met ``update`` naar ``new_status`` mag, anders de reden in gewone taal."""
    if current["is_archived"]:
        return _ARCHIVED_STATUS_MESSAGE
    if current["status"] == PROJECT_REOPEN[0]:
        # Vanaf "afgerond" bestaat maar één stap, en die gaat via heropenen (met een reden).
        return "Een afgerond project gaat alleen terug naar productie door het te heropenen, met een reden."
    return transition_problem(
        PROJECT_STATUS_TRANSITIONS, PROJECT_STATUSES, current["status"], new_status, "Een project"
    )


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
