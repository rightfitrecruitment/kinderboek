"""Prompts en hun versies.

Bij Story Bible-onderdelen en scènes is "de nieuwste versie" de geldende. Bij prompts werkt
dat anders: versies bestaan *naast elkaar* als experimenten. Wat telt is de **status**:

- ``experimental``  nieuw, nog niet beoordeeld (de standaard);
- ``approved``      goedgekeurde productieconfiguratie; hooguit één per prompt;
- ``superseded``    was goedgekeurd, maar is vervangen door een andere versie;
- ``rejected``      werkt niet; bewaard als leermateriaal.

De tekst en instellingen van een versie zijn onveranderlijk. Een aanpassing is altijd een
nieuwe versie, met een verwijzing naar de versie waarop hij gebaseerd is.

Welke statusovergang mag, staat in ``taxonomy.PROMPT_STATUS_TRANSITIONS``: een experiment wordt
goedgekeurd of afgekeurd; een goedgekeurde versie wordt alleen vervangen doordat een andere versie
wordt goedgekeurd; afgekeurd en vervangen zijn eindstatussen. Een oude versie terughalen = er een
nieuwe versie van maken (dat mag: alleen een kopie van de nieuwste versie is "niets veranderd").
In een afgerond of gearchiveerd project verandert er aan de prompts niets.
"""

from __future__ import annotations

import sqlite3

from ._shared import (
    archive_choice,
    clean_name,
    clean_settings,
    clean_text,
    edit_lock,
    next_version_no,
    record_event,
    require_editable,
    require_project,
    require_row,
    to_json,
)
from .db import Database, utc_now
from .errors import ValidationError
from .models import Prompt, PromptVersion, prompt_from_row, prompt_version_from_row
from .taxonomy import (
    PROMPT_AUTOMATIC_STATUSES,
    PROMPT_PURPOSES,
    PROMPT_STATUS_TRANSITIONS,
    PROMPT_STATUSES,
    next_statuses,
    require_choice,
    transition_problem,
)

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
            require_editable(conn, project_id)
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

        Is de inhoud precies die van de nieuwste versie van deze prompt, dan verandert er niets en
        komt er geen versie bij. Een oudere versie (bijvoorbeeld een vervangen productieversie)
        ongewijzigd opnieuw opslaan mag wel: zo haal je die terug als nieuw experiment.
        """
        content = _clean_content(text, negative_text, model, settings)
        with self._db.write() as conn:
            prompt = get_prompt(conn, prompt_id)
            require_editable(conn, prompt.project_id)
            if based_on_version_id is not None:
                base = get_version(conn, based_on_version_id)
                if get_prompt(conn, base.prompt_id).project_id != prompt.project_id:
                    raise ValidationError("De versie waarop je voortbouwt hoort bij een ander project.")
            latest = _latest_version(conn, prompt_id)
            if _content_of(latest) == content:
                raise ValidationError(
                    f"De nieuwe versie is identiek aan versie {latest.version_no}; er is niets opgeslagen."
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
        """Wijzig de status van een versie (alleen de overgangen uit ``PROMPT_STATUS_TRANSITIONS``).

        Goedkeuren vervangt een eventueel eerder goedgekeurde versie van dezelfde prompt:
        die krijgt de status 'vervangen'. Zo is er altijd hooguit één productieversie. Welke
        statussen nu mogen, vertelt ``allowed_statuses``.
        """
        require_choice(status, PROMPT_STATUSES, "de status")
        with self._db.write() as conn:
            version = get_version(conn, version_id)
            prompt = get_prompt(conn, version.prompt_id)
            require_editable(conn, prompt.project_id)
            if version.status == status:
                return version
            problem = _status_problem(version.status, status)
            if problem:
                raise ValidationError(problem)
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
            require_editable(conn, prompt.project_id)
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
        archived = archive_choice(archived)
        with self._db.write() as conn:
            prompt = get_prompt(conn, prompt_id)
            require_editable(conn, prompt.project_id)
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

    def allowed_statuses(self, version_id: int) -> tuple[str, ...]:
        """De statussen die je deze versie nu kunt geven. Leeg bij een eindstatus of een project op slot.

        "Vervangen" staat er nooit bij: dat volgt uit het goedkeuren van een andere versie.
        """
        with self._db.read() as conn:
            version = get_version(conn, version_id)
            prompt = get_prompt(conn, version.prompt_id)
            if edit_lock(require_project(conn, prompt.project_id)):
                return ()
            return tuple(
                status
                for status in next_statuses(PROMPT_STATUS_TRANSITIONS, version.status)
                if not _status_problem(version.status, status)
            )

    def status_note(self, version_id: int) -> str:
        """Uitleg in gewone taal als je de status van deze versie niet zelf kunt veranderen.

        Bijvoorbeeld bij een eindstatus: "maak er een nieuwe versie van". Leeg als er wel een stap is
        (``allowed_statuses``), en ook als het project op slot zit: dan geldt de reden van het slot
        (``projects.edit_lock``), die het scherm al bovenaan toont.
        """
        with self._db.read() as conn:
            version = get_version(conn, version_id)
            prompt = get_prompt(conn, version.prompt_id)
            if edit_lock(require_project(conn, prompt.project_id)):
                return ""
            return _status_note(version.status)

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


#: Wat je dan wél kunt doen. Deze teksten staan alleen hier: de weigering (``_status_problem``) en de
#: uitleg in het scherm (``status_note``) gebruiken dezelfde.
_REPLACE_BY_APPROVING = "Wil je een andere versie in productie? Keur die goed; deze wordt dan vervangen."
_NEW_VERSION_INSTEAD = (
    "Wil je deze versie toch weer gebruiken? Maak er een nieuwe versie van (die begint als experiment)."
)


def _status_problem(current: str, new_status: str) -> str:
    """Leeg als een versie van ``current`` naar ``new_status`` mag, anders de reden in gewone taal."""
    if new_status in PROMPT_AUTOMATIC_STATUSES:
        return (
            "Een versie wordt alleen 'vervangen' doordat je een andere versie van deze prompt goedkeurt."
        )
    problem = transition_problem(PROMPT_STATUS_TRANSITIONS, PROMPT_STATUSES, current, new_status, "Een promptversie")
    if problem and _only_automatic_steps(current):
        problem += f" {_REPLACE_BY_APPROVING}"
    elif problem and not next_statuses(PROMPT_STATUS_TRANSITIONS, current):
        problem += f" {_NEW_VERSION_INSTEAD}"
    return problem


def _only_automatic_steps(status: str) -> bool:
    """Volgt elke stap vanaf ``status`` uit een andere handeling (zoals goedgekeurd -> vervangen)?"""
    steps = next_statuses(PROMPT_STATUS_TRANSITIONS, status)
    return bool(steps) and all(step in PROMPT_AUTOMATIC_STATUSES for step in steps)


def _status_note(status: str) -> str:
    """Uitleg bij een versie zonder statusstap die je zelf kunt kiezen; leeg als die er wel is.

    Afgeleid van de overgangstabel in taxonomy.py, zodat een scherm de regels niet zelf hoeft te kennen.
    """
    label = PROMPT_STATUSES.get(status, status)
    if _only_automatic_steps(status):
        return f"Deze versie is '{label}'. {_REPLACE_BY_APPROVING}"
    if not next_statuses(PROMPT_STATUS_TRANSITIONS, status):
        return f"'{label}' is een eindstatus: de status van deze versie verandert niet meer. {_NEW_VERSION_INSTEAD}"
    return ""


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
