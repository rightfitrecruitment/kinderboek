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

Statussen (alleen gegenereerde beelden): kandidaat, gekozen voor het boek of afgekeurd. Welke
overgang mag, staat in ``taxonomy.IMAGE_STATUS_TRANSITIONS``. Een afgekeurd beeld komt alleen terug
na een nieuwe beoordeling met een positief oordeel. In een afgerond of gearchiveerd project
verandert er aan de beelden niets (``_shared.require_editable``).

Een beschadigd bestand wordt hersteld door exact hetzelfde bestand opnieuw te importeren. Dat herstel
komt in het logboek ("file.repaired") van elk project waarvan beelden dat bestand gebruiken. Een
bestand dat geen enkel beeld gebruikt (dat blijft alleen over na een import die na het opslaan
misliep), hoort bij geen project: het herstel daarvan krijgt bewust geen logregel (zie
``_import_image``).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from pathlib import Path

from ._shared import (
    archive_choice,
    clean_settings,
    clean_text,
    edit_lock,
    record_event,
    record_file_repair,
    require_editable,
    require_project,
    require_row,
    storable_json,
    to_json,
    unique_ids,
)
from .db import Database, utc_now
from .errors import ValidationError
from .filestore import PREVIEW_PX, CheckedImage, FileStore, StoredFile, prepare_image
from .models import ImageRecord, StatusChoice, image_from_row
from .taxonomy import (
    IMAGE_KINDS,
    IMAGE_STATUS_TRANSITIONS,
    IMAGE_STATUSES,
    IMAGE_STATUSES_NEEDING_NEW_REVIEW,
    POSITIVE_REVIEW_VERDICTS,
    REVIEW_VERDICTS,
    next_statuses,
    require_choice,
    transition_problem,
)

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
        """Importeer een referentiebeeld en koppel het aan Story Bible-onderdelen.

        Staat precies dit bestand al bij hetzelfde doel in het project, dan is dat een vergissing
        (``ValidationError``), behalve als het opgeslagen bestand beschadigd was: dan herstelt deze
        import het en komt het bestaande beeld terug (zie ``_import_image``).
        """
        # Het bestand eerst controleren (dat kan even duren), buiten de transactie en zonder iets op te slaan.
        checked = prepare_image(data)
        with self._db.write() as conn:
            return _import_image(
                conn,
                self._files,
                checked,
                project_id=project_id,
                kind="reference",
                filename=filename,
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

        ``status="rejected"`` is bedoeld voor mislukte generaties die je toch wilt bewaren. Voor een
        dubbele import en het herstellen van een beschadigd bestand: zie ``import_reference``.
        """
        require_choice(status, IMAGE_STATUSES, "de status")
        checked = prepare_image(data)
        with self._db.write() as conn:
            return _import_image(
                conn,
                self._files,
                checked,
                project_id=project_id,
                kind="generated",
                filename=filename,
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
        en neemt de herkomst (promptversie, generator) over. Een afgekeurd beeld wordt pas een
        referentie na een nieuwe, positieve beoordeling (``reference_copy_problem``).
        """
        links = unique_ids(entity_ids)
        with self._db.write() as conn:
            source = get_image(conn, image_id)
            scene_version_id, duplicate_id = _check_new_image(
                conn,
                project_id=source.project_id,
                kind="reference",
                sha256=source.sha256,
                scene_id=None,
                prompt_version_id=source.prompt_version_id,
                entity_ids=links,
                status=None,
            )
            if duplicate_id is not None:
                raise ValidationError(_duplicate_message(duplicate_id))
            return _write_image(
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
                scene_version_id=scene_version_id,
                prompt_version_id=source.prompt_version_id,
                generator=source.generator,
                generation_settings=source.generation_settings,
                status=None,
                entity_ids=links,
                actor=actor,
                derived_from_image_id=source.id,
            )

    # ---------------------------------------------------------------- bijwerken

    def update_details(self, image_id: int, *, title: str, notes: str, actor: str = "") -> ImageRecord:
        """Wijzig titel en notities."""
        new_values = {"title": clean_text(title), "notes": clean_text(notes)}
        with self._db.write() as conn:
            image = get_image(conn, image_id)
            require_editable(conn, image.project_id)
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
            require_editable(conn, image.project_id)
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
            require_editable(conn, image.project_id)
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
                if scene_version_id != image.scene_version_id:
                    # Ook de scèneversie is herkomst: zonder deze regel is nergens meer te zien voor
                    # welke versie van de scène het beeld gemaakt was.
                    changes["scene_version_id"] = {"old": image.scene_version_id, "new": scene_version_id}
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
        Een afgekeurd beeld komt alleen terug als het ná het afkeuren opnieuw is beoordeeld en de
        laatste beoordeling positief is. Welke stap nu mag, vertelt ``status_choices``.
        """
        require_choice(status, IMAGE_STATUSES, "de status")
        with self._db.write() as conn:
            image = get_image(conn, image_id)
            if image.kind != "generated":
                raise ValidationError("Alleen gegenereerde beelden hebben een status.")
            require_editable(conn, image.project_id)
            if image.status == status:
                return image
            problem = _status_problem(conn, image, status)
            if problem:
                raise ValidationError(problem)
            details: dict = {"old": image.status, "new": status}
            if status == "selected":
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
        archived = archive_choice(archived)
        with self._db.write() as conn:
            image = get_image(conn, image_id)
            require_editable(conn, image.project_id)
            if image.is_archived != bool(archived):
                details = None
                if archived and image.status == "selected":
                    conn.execute("UPDATE images SET status = 'candidate' WHERE id = ?", (image_id,))
                    # Het logboek is de enige geschiedenis van statuswijzigingen: ook deze hoort erin.
                    details = {"status": {"old": "selected", "new": "candidate"}}
                conn.execute("UPDATE images SET is_archived = ? WHERE id = ?", (int(archived), image_id))
                record_event(
                    conn,
                    project_id=image.project_id,
                    action="image.archived" if archived else "image.unarchived",
                    subject_type="image",
                    subject_id=image_id,
                    details=details,
                    actor=actor,
                )
            return get_image(conn, image_id)

    # ------------------------------------------------------------------- lezen

    def get(self, image_id: int) -> ImageRecord:
        with self._db.read() as conn:
            return get_image(conn, image_id)

    def status_choices(self, image_id: int) -> tuple[StatusChoice, ...]:
        """De vervolgstappen van een gegenereerd beeld, elk met "mag nu" of de reden waarom niet.

        Een referentiebeeld heeft geen status: dan is het resultaat leeg. ``set_status`` past
        precies dezelfde regels toe.
        """
        with self._db.read() as conn:
            image = get_image(conn, image_id)
            if image.kind != "generated":
                return ()
            lock = edit_lock(require_project(conn, image.project_id))
            choices = []
            for status in next_statuses(IMAGE_STATUS_TRANSITIONS, image.status):
                reason = lock or _status_problem(conn, image, status)
                choices.append(StatusChoice(status=status, allowed=not reason, reason=reason))
            return tuple(choices)

    def allowed_statuses(self, image_id: int) -> tuple[str, ...]:
        """De statussen waar dit beeld nu heen mag (zie ``status_choices``)."""
        return tuple(choice.status for choice in self.status_choices(image_id) if choice.allowed)

    def reference_copy_problem(self, image_id: int) -> str:
        """Waarom dit beeld nu niet óók als referentie kan dienen (``add_reference_from``). Leeg = het kan.

        Dezelfde regels als bij het toevoegen zelf: het project zit niet op slot, en het bestand hoort
        niet bij een afgekeurd beeld dat sindsdien niet opnieuw positief is beoordeeld.
        """
        with self._db.read() as conn:
            image = get_image(conn, image_id)
            lock = edit_lock(require_project(conn, image.project_id))
            if lock:
                return lock
            return rejected_file_problem(conn, image.project_id, image.sha256, image_id=None, use=_USE_AS_REFERENCE)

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


#: Het moment waarop een beeld voor het laatst is afgekeurd: het nummer van die logregel. Een beeld
#: dat als "afgekeurd" is geïmporteerd, is afgekeurd bij de import. De logregel van de import is
#: altijd de eerste van een beeld; het hoogste nummer is dus altijd de laatste keer afkeuren.
#: Logregels worden alleen toegevoegd en hun nummers lopen alleen op (migratie 0003), dus de volgorde
#: van de nummers is de volgorde in de tijd. De database gebruikt dezelfde regel (trigger
#: images_rejected_needs_new_review in migratie 0004).
_REJECTED_AT_SQL = (
    "SELECT COALESCE(MAX(id), 0) FROM events"
    " WHERE project_id = ? AND subject_type = 'image' AND subject_id = ?"
    "   AND (action = 'image.imported'"
    "        OR (action = 'image.status_changed' AND json_extract(details, '$.new') = 'rejected'))"
)

#: De laatste beoordeling van een beeld, met het nummer van de logregel waarmee hij is vastgelegd.
_LATEST_REVIEW_SQL = (
    "SELECT r.verdict,"
    "       (SELECT MAX(e.id) FROM events AS e"
    "         WHERE e.project_id = ? AND e.action = 'review.added' AND e.subject_type = 'review'"
    "           AND e.subject_id = r.id) AS event_id"
    " FROM reviews AS r WHERE r.image_id = ? ORDER BY r.id DESC LIMIT 1"
)


def _status_problem(conn: sqlite3.Connection, image: ImageRecord, new_status: str) -> str:
    """Leeg als dit gegenereerde beeld nu naar ``new_status`` mag, anders de reden in gewone taal.

    Of het project op slot zit, controleert de aanroeper (``require_editable`` / ``edit_lock``).
    """
    problem = transition_problem(IMAGE_STATUS_TRANSITIONS, IMAGE_STATUSES, image.status or "", new_status, "Een beeld")
    if problem:
        return problem
    if new_status == "selected":
        if image.scene_id is None:
            return "Koppel het beeld eerst aan een scène voordat je het kiest voor het boek."
        if image.is_archived:
            return "Een gearchiveerd beeld kan niet voor het boek worden gekozen."
    if image.status in IMAGE_STATUSES_NEEDING_NEW_REVIEW:
        problem = _review_problem(conn, image)
        if problem:
            return problem
    if new_status == "selected":
        return rejected_file_problem(conn, image.project_id, image.sha256, image_id=image.id, use=_USE_IN_BOOK)
    return ""


def _review_problem(conn: sqlite3.Connection, image: ImageRecord) -> str:
    """Leeg als een afgekeurd beeld terug mag: de laatste beoordeling is van ná het afkeuren en positief.

    Bewust streng: telt alleen de laatste beoordeling. Zegt een latere beoordeling "aanpassen" of
    "afgekeurd", dan geldt een eerdere goedkeuring niet meer.
    """
    rejected_at = int(conn.execute(_REJECTED_AT_SQL, (image.project_id, image.id)).fetchone()[0])
    latest = conn.execute(_LATEST_REVIEW_SQL, (image.project_id, image.id)).fetchone()
    positive = _positive_verdicts()
    if latest is None or latest["event_id"] is None or int(latest["event_id"]) <= rejected_at:
        return (
            "Dit beeld is afgekeurd. Het kan pas weer kandidaat of gekozen worden na een nieuwe beoordeling "
            f"met het oordeel {positive}."
        )
    if latest["verdict"] not in POSITIVE_REVIEW_VERDICTS:
        verdict = REVIEW_VERDICTS.get(latest["verdict"], latest["verdict"])
        return (
            f"Dit beeld is afgekeurd en de laatste beoordeling luidt '{verdict}'. Het kan pas terug na een "
            f"nieuwe beoordeling met het oordeel {positive}."
        )
    return ""


def _positive_verdicts() -> str:
    """De oordelen die een afgekeurd beeld vrijgeven, zoals ze in een melding staan: 'Goedgekeurd'."""
    return "'" + "', '".join(REVIEW_VERDICTS[verdict] for verdict in sorted(POSITIVE_REVIEW_VERDICTS)) + "'"


#: Waarvoor een beeld met het bestand van een afgekeurd beeld gebruikt wordt (zie ``rejected_file_problem``).
_USE_IN_BOOK = "voor het boek worden gekozen"
_USE_AS_REFERENCE = "als referentie dienen"


def rejected_file_problem(
    conn: sqlite3.Connection, project_id: int, sha256: str, *, image_id: int | None, use: str = _USE_IN_BOOK
) -> str:
    """Leeg als dit bestand niet vastzit aan een afgekeurd beeld; anders de reden in gewone taal.

    Hetzelfde bestand is hetzelfde plaatje. Is in dit project een gegenereerd beeld met precies dit
    bestand afgekeurd, en is dat beeld sindsdien niet opnieuw positief beoordeeld (``_review_problem``),
    dan komt het plaatje ook niet via een ánder beeld terug: niet door het opnieuw te importeren en te
    kiezen, niet via een andere scène en niet als nieuwe referentie. ``image_id`` is het beeld dat het
    bestand wil gebruiken (``None`` bij een nieuw beeld); zijn eigen afkeuring bewaakt ``_status_problem``.

    Ook bedoeld voor het omslagbeeld (core/books.py). De database past dezelfde regel toe (migratie 0004,
    triggers images_rejected_file_not_selected en images_rejected_file_not_reused).
    """
    rows = conn.execute(
        "SELECT * FROM images WHERE project_id = ? AND sha256 = ? AND kind = 'generated' AND status = 'rejected'"
        " AND id IS NOT ? ORDER BY id",
        (project_id, sha256, image_id),
    ).fetchall()
    for row in rows:
        rejected = image_from_row(row)
        if _review_problem(conn, rejected):
            archived = ", gearchiveerd" if rejected.is_archived else ""
            return (
                f"Precies dit bestand is in dit project afgekeurd (afbeelding #{rejected.id}{archived}). Het kan pas "
                f"{use} na een nieuwe beoordeling van #{rejected.id} met het oordeel {_positive_verdicts()}."
            )
    return ""


def _duplicate_message(image_id: int) -> str:
    return f"Dit bestand staat al in dit project als afbeelding #{image_id}."


def _check_new_image(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    kind: str,
    sha256: str,
    scene_id: int | None,
    prompt_version_id: int | None,
    entity_ids: tuple[int, ...],
    status: str | None,
) -> tuple[int | None, int | None]:
    """Controleer alles voor een nieuwe beeldrij, zonder iets te schrijven.

    Geeft ``(scene_version_id, id van een bestaand beeld met hetzelfde bestand en doel of None)``.
    """
    require_editable(conn, project_id)
    scene_version_id = _current_scene_version_id(conn, project_id, scene_id)
    _check_prompt_version(conn, project_id, prompt_version_id)
    _check_entities(conn, project_id, entity_ids)
    if status == "selected" and scene_id is None:
        raise ValidationError("Koppel het beeld aan een scène om het voor het boek te kiezen.")
    # Exact hetzelfde bestand nogmaals importeren voor hetzelfde doel is vrijwel altijd een vergissing.
    duplicate = conn.execute(
        "SELECT id FROM images WHERE project_id = ? AND sha256 = ? AND kind = ? AND scene_id IS ? AND is_archived = 0",
        (project_id, sha256, kind, scene_id),
    ).fetchone()
    if duplicate is not None:
        # Er komt geen nieuw beeld (alleen een herstel of een melding): niets om verder te toetsen.
        return scene_version_id, int(duplicate["id"])
    # Een afgekeurd plaatje komt niet via een nieuw beeld terug in het boek of als voorbeeld.
    use = _USE_AS_REFERENCE if kind == "reference" else _USE_IN_BOOK if status == "selected" else ""
    problem = rejected_file_problem(conn, project_id, sha256, image_id=None, use=use) if use else ""
    if problem:
        raise ValidationError(problem)
    return scene_version_id, None


def _file_users(conn: sqlite3.Connection, project_id: int, sha256: str, file_ext: str) -> list[int]:
    """De beelden van dit project (ook gearchiveerde) die dit bestand gebruiken."""
    rows = conn.execute(
        "SELECT id FROM images WHERE project_id = ? AND sha256 = ? AND file_ext = ? ORDER BY id",
        (project_id, sha256, file_ext),
    )
    return [int(row[0]) for row in rows]


def _check_import_text(
    *,
    filename: str,
    title: str,
    notes: str,
    generator: str,
    generation_settings: dict | None,
    actor: str,
) -> None:
    """Toets de tekst en instellingen van een import vóórdat het bestand wordt opgeslagen.

    Instellingen die geen namen met waarden zijn, en tekst met een teken dat de database niet kan
    opslaan (een half teken: een los surrogaat, bijvoorbeeld van een afgekapte emoji), werden eerder
    pas ná het opslaan van het bestand geweigerd. Een beschadigd bestand dat een ander beeld gebruikte,
    was dan al hersteld, en de logregel over dat herstel verdween met de rest van de transactie
    (stresstests, bij bevinding STR-V2).
    """
    settings = clean_settings(generation_settings)  # geen namen met waarden: hier al de ValidationError
    for label, value in (
        ("De bestandsnaam", clean_text(filename)),
        ("De titel", clean_text(title)),
        ("De notitie", clean_text(notes)),
        ("Het programma", clean_text(generator)),
        ("Een van de instellingen", settings),
        ("De naam van wie importeert", clean_text(actor)),
    ):
        if not storable_json(value):
            raise ValidationError(
                f"{label} bevat een teken dat niet kan worden opgeslagen. Pas dit aan en probeer het opnieuw; "
                "er is niets opgeslagen."
            )


def _import_image(
    conn: sqlite3.Connection,
    files: FileStore,
    checked: CheckedImage,
    *,
    project_id: int,
    kind: str,
    filename: str,
    title: str,
    notes: str,
    scene_id: int | None,
    prompt_version_id: int | None,
    generator: str,
    generation_settings: dict | None,
    status: str | None,
    entity_ids: tuple[int, ...],
    actor: str,
) -> ImageRecord:
    """Sla een gecontroleerde afbeelding op en leg haar vast (binnen de transactie van de aanroeper).

    Volgorde: eerst alles controleren (ook of alle tekst kan worden opgeslagen: ``_check_import_text``),
    dan het bestand, dan de databaserij. Na het opslaan van het bestand kan de import dus niet meer op
    de invoer stuklopen. Zo wordt een beschadigd bestand nooit hersteld door een import die daarna toch
    wordt geweigerd: dan zou de transactie de logregel over het herstel terugdraaien, maar het herstelde
    bestand niet. Gaat het na het opslaan toch nog mis (bijvoorbeeld doordat de computer uitvalt), dan
    staat er hooguit een (goed) bestand op schijf dat niemand gebruikt; nooit een rij zonder bestand.

    Was het opgeslagen bestand beschadigd of weg terwijl beelden het gebruiken, dan is het nu hersteld
    en komt er een logregel "file.repaired" bij, in het logboek van elk project waarvan beelden dit
    bestand gebruiken (zie ``_record_repairs``). Gebruikte geen enkel beeld het bestand (zo'n
    ongebruikt bestand blijft alleen over na een import die na het opslaan misliep), dan is er geen
    project waarvoor het herstel iets betekent: dan komt er bewust geen logregel. Is deze import
    verder een dubbel (zelfde bestand, zelfde doel), dan is herstellen het hele doel: er komt geen
    tweede beeld en het bestaande beeld komt terug. Een dubbel zónder herstel blijft een fout.
    """
    _check_import_text(
        filename=filename,
        title=title,
        notes=notes,
        generator=generator,
        generation_settings=generation_settings,
        actor=actor,
    )
    scene_version_id, duplicate_id = _check_new_image(
        conn,
        project_id=project_id,
        kind=kind,
        sha256=checked.sha256,
        scene_id=scene_id,
        prompt_version_id=prompt_version_id,
        entity_ids=entity_ids,
        status=status,
    )
    users_before = _file_users_per_project(conn, checked.sha256, checked.ext)
    stored = files.put_image(checked)
    # "missing" is alleen een herstel als er beelden waren die het bestand gebruiken (in welk project ook).
    problem = stored.repaired_from or ("missing" if stored.is_new and users_before else "")
    if duplicate_id is not None:
        if not problem:
            raise ValidationError(_duplicate_message(duplicate_id))
        image = get_image(conn, duplicate_id)
        _record_repairs(conn, stored, problem, image=image, users_before=users_before, actor=actor)
        return image
    image = _write_image(
        conn,
        project_id=project_id,
        kind=kind,
        file=_file_fields(stored, filename),
        title=title,
        notes=notes,
        scene_id=scene_id,
        scene_version_id=scene_version_id,
        prompt_version_id=prompt_version_id,
        generator=generator,
        generation_settings=generation_settings,
        status=status,
        entity_ids=entity_ids,
        actor=actor,
    )
    if problem:
        _record_repairs(conn, stored, problem, image=image, users_before=users_before, actor=actor)
    return image


def _file_users_per_project(conn: sqlite3.Connection, sha256: str, file_ext: str) -> dict[int, list[int]]:
    """Per project de beelden (ook gearchiveerde) die dit bestand gebruiken: ``{project_id: [ids]}``.

    De opslag is per inhoud, niet per project: twee projecten met hetzelfde bestand delen het.
    """
    users: dict[int, list[int]] = {}
    for row in conn.execute(
        "SELECT project_id, id FROM images WHERE sha256 = ? AND file_ext = ? ORDER BY project_id, id",
        (sha256, file_ext),
    ):
        users.setdefault(int(row["project_id"]), []).append(int(row["id"]))
    return users


def _record_repairs(
    conn: sqlite3.Connection,
    stored: StoredFile,
    problem: str,
    *,
    image: ImageRecord,
    users_before: dict[int, list[int]],
    actor: str,
) -> None:
    """Leg een herstel vast in het logboek van elk project waarvan beelden dit bestand gebruiken.

    Het bestand is gedeeld, dus een herstel via het ene project herstelt het ook voor een ander
    project; dat moet daar ook te zien zijn. Elk logboek noemt alleen zijn eigen beelden: het logboek
    van een project noemt geen ander project. Voor het importerende project gaat de regel over
    ``image``. Gebruikte dit project het bestand nog niet, dan is dit voor dit project gewoon een
    import, of het bestand nu ontbrak of beschadigd was: alleen de projecten die het bestand al
    gebruikten, krijgen dan een regel. Gebruikte geen enkel project het bestand, dan komt er dus
    nergens een regel: er is geen project waarvoor het herstel iets betekent.
    """
    for project_id in sorted({image.project_id, *users_before}):
        if project_id == image.project_id:
            if not users_before.get(project_id):
                continue
            subject_id = image.id
        else:
            subject_id = users_before[project_id][0]
        record_file_repair(
            conn,
            project_id=project_id,
            sha256=stored.sha256,
            file_ext=stored.ext,
            problem=problem,
            subject_type="image",
            subject_id=subject_id,
            details={"image_ids": _file_users(conn, project_id, stored.sha256, stored.ext)},
            actor=actor,
        )


def _write_image(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    kind: str,
    file: dict,
    title: str,
    notes: str,
    scene_id: int | None,
    scene_version_id: int | None,
    prompt_version_id: int | None,
    generator: str,
    generation_settings: dict | None,
    status: str | None,
    entity_ids: tuple[int, ...],
    actor: str,
    derived_from_image_id: int | None = None,
) -> ImageRecord:
    """Schrijf de rij van een nieuw beeld (alles is al gecontroleerd met ``_check_new_image``)."""
    details: dict = {"kind": kind, "sha256": file["sha256"]}
    if status is not None:
        details["status"] = status
    if status == "selected":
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
