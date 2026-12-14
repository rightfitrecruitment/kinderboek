"""Prompts en hun versies.

Bij Story Bible-onderdelen en scènes is "de nieuwste versie" de geldende. Bij prompts werkt
dat anders: versies bestaan *naast elkaar* als experimenten. Wat telt is de **status**:

- ``experimental``  nieuw, nog niet beoordeeld (de standaard);
- ``approved``      goedgekeurde productieconfiguratie; hooguit één per prompt;
- ``superseded``    was goedgekeurd, maar is vervangen door een andere versie;
- ``rejected``      werkt niet; bewaard als leermateriaal.

De tekst en instellingen van een versie zijn onveranderlijk. Een aanpassing is altijd een
nieuwe versie, met een verwijzing naar de versie waarop hij gebaseerd is.
"""

from __future__ import annotations

import sqlite3

from ._shared import (
    clean_name,
    clean_settings,
    clean_text,
    next_version_no,
    record_event,
    require_project,
    require_row,
    to_json,
)
from .db import Database, utc_now
from .errors import ValidationError
from .models import Prompt, PromptVersion, prompt_from_row, prompt_version_from_row
from .taxonomy import PROMPT_PURPOSES, PROMPT_STATUSES, require_choice

_PROMPT_QUERY = """
SELECT p.*,
       (SELECT COUNT(*) FROM prompt_versions WHERE prompt_id = p.id) AS version_count,
       (SELECT MAX(version_no) FROM prompt_versions WHERE prompt_id = p.id) AS latest_version_no,
       (SELECT version_no FROM prompt_versions WHERE prompt_id = p.id AND status = 'approved')
           AS approved_version_no
FROM prompts AS p
"""

_VERSION_QUERY = """
SELECT v.*, b.version_no AS based_on_version_no
FROM prompt_versions AS v
LEFT JOIN prompt_versions AS b ON b.id = v.based_on_version_id
"""


class PromptService:
    def __init__(self, db: Database) -> None:
        self._db = db

    # ---------------------------------------------------------------- schrijven

    def create(
        self,
        project_id: int,
        name: str,
        text: str,
        *,
        purpose: str = "illustration",
        scene_id: int | None = None,
        negative_text: str = "",
        model: str = "",
        settings: dict | None = None,
        change_note: str = "",
        actor: str = "",
    ) -> Prompt:
        """Maak een nieuwe prompt aan met versie 1 (status: experimenteel)."""
        name = clean_name(name, "De naam")
        require_choice(purpose, PROMPT_PURPOSES, "het doel van de prompt")
        content = _clean_content(text, negative_text, model, settings)
        with self._db.write() as conn:
            require_project(conn, project_id)
            _check_scene(conn, project_id, scene_id)
            cursor = conn.execute(
                "INSERT INTO prompts (project_id, scene_id, name, purpose, created_at) VALUES (?, ?, ?, ?, ?)",
                (project_id, scene_id, name, purpose, utc_now()),
            )
            prompt_id = int(cursor.lastrowid)
            _insert_version(conn, prompt_id, content, None, change_note, actor)
            record_event(
                conn,
                project_id=project_id,
                action="prompt.created",
                subject_type="prompt",
                subject_id=prompt_id,
                details={"name": name, "purpose": purpose},
                actor=actor,
            )
            return get_prompt(conn, prompt_id)

    def add_version(
        self,
        prompt_id: int,
        text: str,
        *,
        negative_text: str = "",
        model: str = "",
        settings: dict | None = None,
        change_note: str = "",
        based_on_version_id: int | None = None,
        actor: str = "",
    ) -> PromptVersion:
        """Voeg een nieuwe versie toe (status: experimenteel).

        ``based_on_version_id`` legt vast van welke versie deze is afgeleid. Dat mag ook een
        versie van een andere prompt in hetzelfde project zijn.
        """
        content = _clean_content(text, negative_text, model, settings)
        with self._db.write() as conn:
            prompt = get_prompt(conn, prompt_id)
            if based_on_version_id is not None:
                base = get_version(conn, based_on_version_id)
                if get_prompt(conn, base.prompt_id).project_id != prompt.project_id:
                    raise ValidationError("De versie waarop je voortbouwt hoort bij een ander project.")
            else:
                base = _latest_version(conn, prompt_id)
            if base.prompt_id == prompt_id and _content_of(base) == content:
                raise ValidationError(
                    f"De nieuwe versie is identiek aan versie {base.version_no}; er is niets opgeslagen."
                )
            version_id = _insert_version(conn, prompt_id, content, based_on_version_id, change_note, actor)
            version = get_version(conn, version_id)
            record_event(
                conn,
                project_id=prompt.project_id,
                action="prompt.version_added",
                subject_type="prompt_version",
                subject_id=version_id,
                details={"prompt": prompt.name, "version_no": version.version_no},
                actor=actor,
            )
            return version

    def set_status(self, version_id: int, status: str, *, actor: str = "") -> PromptVersion:
        """Wijzig de status van een versie.

        Goedkeuren vervangt een eventueel eerder goedgekeurde versie van dezelfde prompt:
        die krijgt de status 'vervangen'. Zo is er altijd hooguit één productieversie.
        """
        require_choice(status, PROMPT_STATUSES, "de status")
        with self._db.write() as conn:
            version = get_version(conn, version_id)
            if version.status == status:
                return version
            prompt = get_prompt(conn, version.prompt_id)
            details = {
                "prompt": prompt.name,
                "version_no": version.version_no,
                "old": version.status,
                "new": status,
            }
            if status == "approved" and prompt.approved_version_no is not None:
                details["superseded_version_no"] = prompt.approved_version_no
                conn.execute(
                    "UPDATE prompt_versions SET status = 'superseded' WHERE prompt_id = ? AND status = 'approved'",
                    (prompt.id,),
                )
            conn.execute("UPDATE prompt_versions SET status = ? WHERE id = ?", (status, version_id))
            record_event(
                conn,
                project_id=prompt.project_id,
                action="prompt_version.status_changed",
                subject_type="prompt_version",
                subject_id=version_id,
                details=details,
                actor=actor,
            )
            return get_version(conn, version_id)

    def update_details(
        self,
        prompt_id: int,
        *,
        name: str,
        purpose: str,
        scene_id: int | None,
        actor: str = "",
    ) -> Prompt:
        """Wijzig naam, doel en gekoppelde scène van de prompt zelf (niet van een versie)."""
        name = clean_name(name, "De naam")
        require_choice(purpose, PROMPT_PURPOSES, "het doel van de prompt")
        with self._db.write() as conn:
            prompt = get_prompt(conn, prompt_id)
            _check_scene(conn, prompt.project_id, scene_id)
            new_values = {"name": name, "purpose": purpose, "scene_id": scene_id}
            changes = {
                key: {"old": getattr(prompt, key), "new": value}
                for key, value in new_values.items()
                if getattr(prompt, key) != value
            }
            if changes:
                conn.execute(
                    "UPDATE prompts SET name = ?, purpose = ?, scene_id = ? WHERE id = ?",
                    (name, purpose, scene_id, prompt_id),
                )
                record_event(
                    conn,
                    project_id=prompt.project_id,
                    action="prompt.updated",
                    subject_type="prompt",
                    subject_id=prompt_id,
                    details=changes,
                    actor=actor,
                )
            return get_prompt(conn, prompt_id)

    def set_archived(self, prompt_id: int, archived: bool, *, actor: str = "") -> Prompt:
        with self._db.write() as conn:
            prompt = get_prompt(conn, prompt_id)
            if prompt.is_archived != bool(archived):
                conn.execute("UPDATE prompts SET is_archived = ? WHERE id = ?", (int(archived), prompt_id))
                record_event(
                    conn,
                    project_id=prompt.project_id,
                    action="prompt.archived" if archived else "prompt.unarchived",
                    subject_type="prompt",
                    subject_id=prompt_id,
                    details={"name": prompt.name},
                    actor=actor,
                )
            return get_prompt(conn, prompt_id)

    # ------------------------------------------------------------------- lezen

    def get(self, prompt_id: int) -> Prompt:
        with self._db.read() as conn:
            return get_prompt(conn, prompt_id)

    def list(self, project_id: int, *, include_archived: bool = False) -> list[Prompt]:
        with self._db.read() as conn:
            return list_prompts(conn, project_id, include_archived=include_archived)

    def versions(self, prompt_id: int) -> list[PromptVersion]:
        """Alle versies van een prompt, de nieuwste eerst."""
        with self._db.read() as conn:
            get_prompt(conn, prompt_id)
            return list_versions(conn, prompt_id)

    def get_version(self, version_id: int) -> PromptVersion:
        with self._db.read() as conn:
            return get_version(conn, version_id)

    def project_versions(self, project_id: int, *, include_archived: bool = False) -> list[PromptVersion]:
        """Alle promptversies van een project (voor keuzelijsten), per prompt de nieuwste eerst."""
        query = _VERSION_QUERY + " JOIN prompts AS p ON p.id = v.prompt_id WHERE p.project_id = ?"
        if not include_archived:
            query += " AND p.is_archived = 0"
        query += " ORDER BY p.name COLLATE NOCASE, p.id, v.version_no DESC"
        with self._db.read() as conn:
            return [prompt_version_from_row(row) for row in conn.execute(query, (project_id,))]


# ----------------------------------------------------------------------------
# Interne bouwstenen (werken op een bestaande verbinding/transactie)
# ----------------------------------------------------------------------------


def get_prompt(conn: sqlite3.Connection, prompt_id: int) -> Prompt:
    row = conn.execute(_PROMPT_QUERY + " WHERE p.id = ?", (prompt_id,)).fetchone()
    return prompt_from_row(require_row(row, f"Prompt {prompt_id}"))


def list_prompts(conn: sqlite3.Connection, project_id: int, *, include_archived: bool = False) -> list[Prompt]:
    query = _PROMPT_QUERY + " WHERE p.project_id = ?"
    if not include_archived:
        query += " AND p.is_archived = 0"
    query += " ORDER BY p.is_archived, p.name COLLATE NOCASE, p.id"
    return [prompt_from_row(row) for row in conn.execute(query, (project_id,))]


def get_version(conn: sqlite3.Connection, version_id: int) -> PromptVersion:
    row = conn.execute(_VERSION_QUERY + " WHERE v.id = ?", (version_id,)).fetchone()
    return prompt_version_from_row(require_row(row, f"Promptversie {version_id}"))


def list_versions(conn: sqlite3.Connection, prompt_id: int) -> list[PromptVersion]:
    rows = conn.execute(_VERSION_QUERY + " WHERE v.prompt_id = ? ORDER BY v.version_no DESC", (prompt_id,))
    return [prompt_version_from_row(row) for row in rows]


def _latest_version(conn: sqlite3.Connection, prompt_id: int) -> PromptVersion:
    return list_versions(conn, prompt_id)[0]


def _clean_content(text: str, negative_text: str, model: str, settings: dict | None) -> dict:
    prompt_text = clean_text(text)
    if not prompt_text:
        raise ValidationError("De prompttekst mag niet leeg zijn.")
    return {
        "text": prompt_text,
        "negative_text": clean_text(negative_text),
        "model": clean_text(model),
        "settings": clean_settings(settings),
    }


def _content_of(version: PromptVersion) -> dict:
    return {
        "text": version.text,
        "negative_text": version.negative_text,
        "model": version.model,
        "settings": version.settings,
    }


def _check_scene(conn: sqlite3.Connection, project_id: int, scene_id: int | None) -> None:
    if scene_id is None:
        return
    row = conn.execute("SELECT project_id FROM scenes WHERE id = ?", (scene_id,)).fetchone()
    if row is None:
        raise ValidationError(f"Scène {scene_id} bestaat niet.")
    if row["project_id"] != project_id:
        raise ValidationError(f"Scène {scene_id} hoort bij een ander project.")


def _insert_version(
    conn: sqlite3.Connection,
    prompt_id: int,
    content: dict,
    based_on_version_id: int | None,
    change_note: str,
    actor: str,
) -> int:
    version_no = next_version_no(conn, "prompt_versions", "prompt_id", prompt_id)
    cursor = conn.execute(
        "INSERT INTO prompt_versions"
        " (prompt_id, version_no, text, negative_text, model, settings, based_on_version_id,"
        "  change_note, created_by, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            prompt_id,
            version_no,
            content["text"],
            content["negative_text"],
            content["model"],
            to_json(content["settings"]),
            based_on_version_id,
            clean_text(change_note),
            clean_text(actor),
            utc_now(),
        ),
    )
    return int(cursor.lastrowid)
