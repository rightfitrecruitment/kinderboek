"""De onderdelen van de Story Bible: personalisatie, verhaal, stijl, personages, locaties, objecten.

Alle soorten gebruiken hetzelfde versiemechanisme:

- opslaan voegt een nieuwe versie toe (tenzij er niets veranderd is);
- de hoogste versie is de huidige;
- herstellen voegt een kopie van een oude versie toe als nieuwe versie.

Welke soorten er zijn en welke velden ze hebben staat in ``taxonomy.py``.
"""

from __future__ import annotations

import sqlite3

from ._shared import (
    archive_choice,
    clean_name,
    clean_text,
    next_version_no,
    record_event,
    require_editable,
    require_row,
    to_json,
)
from .db import Database, utc_now
from .errors import NotFoundError, ValidationError
from .models import Entity, EntityVersion, entity_from_row, entity_version_from_row
from .taxonomy import ENTITY_KINDS, entity_kind, normalize_entity_data


class BibleService:
    def __init__(self, db: Database) -> None:
        self._db = db

    # ---------------------------------------------------------------- schrijven

    def create_entity(
        self,
        project_id: int,
        kind: str,
        name: str,
        data: dict | None = None,
        *,
        change_note: str = "",
        actor: str = "",
    ) -> Entity:
        """Maak een nieuw onderdeel aan (versie 1)."""
        spec = entity_kind(kind)
        if spec.singleton:
            raise ValidationError(f"Van '{spec.label}' bestaat er één per project; gebruik save_singleton().")
        name = clean_name(name, "De naam")
        clean_data = normalize_entity_data(kind, data or {})
        with self._db.write() as conn:
            require_editable(conn, project_id)
            entity_id = _insert_entity(conn, project_id, kind)
            _insert_version(conn, entity_id, name, clean_data, change_note, actor)
            record_event(
                conn,
                project_id=project_id,
                action="entity.created",
                subject_type="entity",
                subject_id=entity_id,
                details={"kind": kind, "name": name},
                actor=actor,
            )
            return _get_entity(conn, entity_id)

    def update_entity(
        self,
        entity_id: int,
        name: str,
        data: dict,
        *,
        change_note: str = "",
        actor: str = "",
    ) -> Entity:
        """Sla een nieuwe versie op. Is er niets veranderd, dan komt er géén versie bij."""
        name = clean_name(name, "De naam")
        with self._db.write() as conn:
            current = _get_entity(conn, entity_id)
            require_editable(conn, current.project_id)
            clean_data = normalize_entity_data(current.kind, data)
            return _save_if_changed(conn, current, name, clean_data, change_note, actor)

    def save_singleton(
        self,
        project_id: int,
        kind: str,
        data: dict,
        *,
        change_note: str = "",
        actor: str = "",
    ) -> Entity:
        """Sla een onderdeel op waarvan er precies één per project is (personalisatie, verhaal, stijl).

        Bestaat het nog niet, dan wordt het aangemaakt.
        """
        spec = entity_kind(kind)
        if not spec.singleton:
            raise ValidationError(f"'{spec.label}' is geen enkelvoudig onderdeel; gebruik create_entity().")
        clean_data = normalize_entity_data(kind, data)
        with self._db.write() as conn:
            require_editable(conn, project_id)
            current = _find_singleton(conn, project_id, kind)
            if current is not None:
                return _save_if_changed(conn, current, spec.label, clean_data, change_note, actor)
            entity_id = _insert_entity(conn, project_id, kind)
            _insert_version(conn, entity_id, spec.label, clean_data, change_note, actor)
            record_event(
                conn,
                project_id=project_id,
                action="entity.created",
                subject_type="entity",
                subject_id=entity_id,
                details={"kind": kind, "name": spec.label},
                actor=actor,
            )
            return _get_entity(conn, entity_id)

    def restore(self, entity_id: int, version_no: int, *, actor: str = "") -> Entity:
        """Zet een oude versie terug door hem als nieuwe versie toe te voegen.

        De geschiedenis blijft dus compleet: ook de versies ná de herstelde versie blijven bestaan.
        Herstellen is een kopie, met één grens: een waarde in een veld dat nog bestaat, moet voldoen
        aan de regels van nu (``normalize_entity_data``). Een versie met bijvoorbeeld een ongeldige
        leeftijd wordt dus niet teruggezet; de melding zegt waarom. Een veld dat niet meer in
        ``taxonomy.py`` staat, komt ongewijzigd mee: bij herstellen gaat niets verloren.

        Is de gekozen versie precies wat er nu staat (bijvoorbeeld de huidige versie zelf), dan
        verandert er niets en komt er geen versie bij, ook als die gegevens de regels van nu niet
        meer halen: terugzetten wat er al staat, maakt niets ongeldiger.
        """
        with self._db.write() as conn:
            current = _get_entity(conn, entity_id)
            require_editable(conn, current.project_id)
            old = _get_version(conn, entity_id, version_no)
            if old.name == current.name and old.data == current.data:
                return current
            old_data = _restorable_data(current.kind, old.data, version_no)
            if old.name == current.name and old_data == current.data:
                return current
            new_version_no = _insert_version(
                conn, entity_id, old.name, old_data, f"Hersteld vanaf versie {version_no}", actor
            )
            record_event(
                conn,
                project_id=current.project_id,
                action="entity.restored",
                subject_type="entity",
                subject_id=entity_id,
                details={"kind": current.kind, "name": old.name, "from_version": version_no, "version_no": new_version_no},
                actor=actor,
            )
            return _get_entity(conn, entity_id)

    def set_archived(self, entity_id: int, archived: bool, *, actor: str = "") -> Entity:
        archived = archive_choice(archived)
        with self._db.write() as conn:
            current = _get_entity(conn, entity_id)
            require_editable(conn, current.project_id)
            spec = ENTITY_KINDS.get(current.kind)
            if spec is not None and spec.singleton:
                raise ValidationError("Dit onderdeel hoort vast bij het project en kan niet worden gearchiveerd.")
            if current.is_archived != bool(archived):
                conn.execute("UPDATE bible_entities SET is_archived = ? WHERE id = ?", (int(archived), entity_id))
                record_event(
                    conn,
                    project_id=current.project_id,
                    action="entity.archived" if archived else "entity.unarchived",
                    subject_type="entity",
                    subject_id=entity_id,
                    details={"kind": current.kind, "name": current.name},
                    actor=actor,
                )
            return _get_entity(conn, entity_id)

    # ------------------------------------------------------------------- lezen

    def get_entity(self, entity_id: int) -> Entity:
        with self._db.read() as conn:
            return _get_entity(conn, entity_id)

    def get_singleton(self, project_id: int, kind: str) -> Entity | None:
        """Het enkelvoudige onderdeel van dit project, of ``None`` als het nog niet is ingevuld."""
        entity_kind(kind)
        with self._db.read() as conn:
            return _find_singleton(conn, project_id, kind)

    def list_entities(
        self,
        project_id: int,
        kind: str | None = None,
        *,
        include_archived: bool = False,
    ) -> list[Entity]:
        with self._db.read() as conn:
            return list_entities(conn, project_id, kind, include_archived=include_archived)

    def history(self, entity_id: int) -> list[EntityVersion]:
        """Alle versies van een onderdeel, de nieuwste eerst."""
        with self._db.read() as conn:
            _get_entity(conn, entity_id)
            rows = conn.execute(
                "SELECT * FROM bible_entity_versions WHERE entity_id = ? ORDER BY version_no DESC",
                (entity_id,),
            )
            return [entity_version_from_row(row) for row in rows]

    def get_version(self, entity_id: int, version_no: int) -> EntityVersion:
        with self._db.read() as conn:
            return _get_version(conn, entity_id, version_no)


# ----------------------------------------------------------------------------
# Interne bouwstenen (werken op een bestaande verbinding/transactie)
# ----------------------------------------------------------------------------


def list_entities(
    conn: sqlite3.Connection,
    project_id: int,
    kind: str | None = None,
    *,
    include_archived: bool = False,
) -> list[Entity]:
    query = "SELECT * FROM bible_entities_current WHERE project_id = ?"
    params: list[object] = [project_id]
    if kind is not None:
        query += " AND kind = ?"
        params.append(kind)
    if not include_archived:
        query += " AND is_archived = 0"
    query += " ORDER BY kind, name COLLATE NOCASE, id"
    return [entity_from_row(row) for row in conn.execute(query, params)]


def _restorable_data(kind: str, data: dict, version_no: int) -> dict:
    """De gegevens van een oude versie zoals ze worden teruggezet (zie ``BibleService.restore``)."""
    spec = ENTITY_KINDS.get(kind)
    if spec is None:  # een soort die taxonomy.py niet (meer) kent: letterlijk kopiëren
        return dict(data)
    known = {key: value for key, value in data.items() if spec.field(key) is not None}
    try:
        clean = normalize_entity_data(kind, known)
    except ValidationError as exc:
        raise ValidationError(
            f"Versie {version_no} kan niet worden hersteld: {exc} Vul de gegevens opnieuw in via het formulier."
        ) from None
    # Velden die taxonomy.py niet meer kent, gaan letterlijk mee (nooit stilletjes weglaten).
    clean.update({key: value for key, value in data.items() if key not in known})
    return clean


def _get_entity(conn: sqlite3.Connection, entity_id: int) -> Entity:
    row = conn.execute("SELECT * FROM bible_entities_current WHERE id = ?", (entity_id,)).fetchone()
    return entity_from_row(require_row(row, f"Story Bible-onderdeel {entity_id}"))


def _find_singleton(conn: sqlite3.Connection, project_id: int, kind: str) -> Entity | None:
    row = conn.execute(
        "SELECT * FROM bible_entities_current WHERE project_id = ? AND kind = ?",
        (project_id, kind),
    ).fetchone()
    return entity_from_row(row) if row else None


def _get_version(conn: sqlite3.Connection, entity_id: int, version_no: int) -> EntityVersion:
    row = conn.execute(
        "SELECT * FROM bible_entity_versions WHERE entity_id = ? AND version_no = ?",
        (entity_id, version_no),
    ).fetchone()
    if row is None:
        raise NotFoundError(f"Versie {version_no} van onderdeel {entity_id} bestaat niet.")
    return entity_version_from_row(row)


def _insert_entity(conn: sqlite3.Connection, project_id: int, kind: str) -> int:
    cursor = conn.execute(
        "INSERT INTO bible_entities (project_id, kind, created_at) VALUES (?, ?, ?)",
        (project_id, kind, utc_now()),
    )
    return int(cursor.lastrowid)


def _insert_version(
    conn: sqlite3.Connection,
    entity_id: int,
    name: str,
    data: dict,
    change_note: str,
    actor: str,
) -> int:
    version_no = next_version_no(conn, "bible_entity_versions", "entity_id", entity_id)
    conn.execute(
        "INSERT INTO bible_entity_versions (entity_id, version_no, name, data, change_note, created_by, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (entity_id, version_no, name, to_json(data), clean_text(change_note), clean_text(actor), utc_now()),
    )
    return version_no


def _save_if_changed(
    conn: sqlite3.Connection,
    current: Entity,
    name: str,
    data: dict,
    change_note: str,
    actor: str,
) -> Entity:
    if name == current.name and data == current.data:
        return current  # niets veranderd: geen nieuwe versie, geen ruis in de geschiedenis
    version_no = _insert_version(conn, current.id, name, data, change_note, actor)
    record_event(
        conn,
        project_id=current.project_id,
        action="entity.version_added",
        subject_type="entity",
        subject_id=current.id,
        details={"kind": current.kind, "name": name, "version_no": version_no},
        actor=actor,
    )
    return _get_entity(conn, current.id)
