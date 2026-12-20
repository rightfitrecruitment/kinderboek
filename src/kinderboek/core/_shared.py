"""Kleine hulpfuncties die alle services delen."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from .db import SQLITE_INTEGERS, utc_now
from .errors import NotFoundError, ValidationError
from .taxonomy import LOCKED_PROJECT_STATUSES

MAX_NAME_LENGTH = 200


def to_json(value: Any) -> str:
    """Vaste JSON-vorm: gesorteerde sleutels, geen overbodige spaties, leesbare letters.

    Dezelfde inhoud levert zo altijd exact dezelfde tekst op. Daardoor kunnen we
    inhoud vergelijken en er een hash van maken.
    """
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def storable_json(value: Any) -> bool:
    """Kan ``value`` met ``to_json`` precies zo in de database worden bewaard?

    Nee bij iets wat JSON niet kent (bijvoorbeeld een verzameling of bytes), bij oneindig of "geen
    getal" (NaN: Python schrijft dat wel op, maar het is geen geldige JSON en de database weigert het),
    bij een half teken (een losse surrogaat: die kan niet als UTF-8 worden opgeslagen) en bij een
    document dat te diep genest is. Zo kan een service zulke invoer weigeren met een eigen melding,
    in plaats van een technische fout van de database achteraf.
    """
    try:
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError):  # een UnicodeEncodeError is ook een ValueError
        return False
    return True


def from_json(text: str | None) -> Any:
    return json.loads(text) if text else {}


def clean_text(value: Any) -> str:
    """Vrije tekst: nooit None, zonder witruimte aan begin en eind, met uniforme regeleinden."""
    if value is None:
        return ""
    return str(value).replace("\r\n", "\n").replace("\r", "\n").strip()


def clean_name(value: Any, what: str) -> str:
    """Een verplichte korte naam of titel."""
    name = " ".join(clean_text(value).split())
    if not name:
        raise ValidationError(f"{what} mag niet leeg zijn.")
    if len(name) > MAX_NAME_LENGTH:
        raise ValidationError(f"{what} mag hooguit {MAX_NAME_LENGTH} tekens lang zijn.")
    return name


def clean_settings(value: Any, what: str = "Instellingen") -> dict[str, str]:
    """Instellingen zijn een platte lijst naam -> waarde (bijv. ``{"seed": "1234"}``)."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValidationError(f"{what} moeten uit namen met waarden bestaan.")
    clean: dict[str, str] = {}
    for key, item in value.items():
        name, text = clean_text(key), clean_text(item)
        if name and text:
            clean[name] = text
    return clean


def unique_ids(values: Any) -> tuple[int, ...]:
    """Een lijst id's zonder dubbelen, oplopend gesorteerd."""
    return tuple(sorted({int(value) for value in (values or ())}))


def require_bool(value: Any, what: str) -> bool:
    """Een ja/nee-keuze: alleen ``True`` of ``False`` zelf, geen andere waarde.

    Python noemt ook tekst en getallen "waar" of "onwaar": de tekst ``"0"`` en het getal ``0.5`` tellen
    allebei als ja. Daarmee zou de kern raden wat er bedoeld is. Een service die een ja/nee-keuze
    vastlegt, roept dit aan vóórdat er iets verandert; zo kunnen de rij en het logboek nooit iets
    anders zeggen. (Stresstests, bevinding STR-V1: ``set_archived(…, "0")`` schreef de logregel
    "gearchiveerd", terwijl het beeld niet was gearchiveerd en wel zijn plek in het boek kwijt was.)
    """
    if not isinstance(value, bool):
        raise ValidationError(
            f"{what} kan alleen met ja of nee (True of False), niet met een andere waarde. Er is niets veranderd."
        )
    return value


def archive_choice(value: Any) -> bool:
    """De keuze bij ``set_archived`` van elke service: archiveren (``True``) of terugzetten (``False``)."""
    return require_bool(value, "Archiveren of terugzetten")


def require_row(row: sqlite3.Row | None, what: str) -> sqlite3.Row:
    if row is None:
        raise NotFoundError(f"{what} bestaat niet.")
    return row


def require_project(conn: sqlite3.Connection, project_id: int) -> sqlite3.Row:
    if isinstance(project_id, int) and project_id not in SQLITE_INTEGERS:
        # Een getal dat SQLite niet kan bewaren, kan geen project zijn; de database kan er niet eens naar
        # zoeken (een OverflowError in plaats van "bestaat niet", bevinding GEH-X1).
        raise NotFoundError(f"Project {project_id} bestaat niet.")
    return require_row(
        conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone(),
        f"Project {project_id}",
    )


def edit_lock(project: sqlite3.Row) -> str:
    """Waarom de inhoud van dit project nu niet mag veranderen. Leeg = het mag.

    Een gearchiveerd of afgerond project is alleen-lezen voor de inhoud: Story Bible, scènes,
    prompts, beelden (ook welk beeld gekozen is) en de opmaak. Lezen, beoordelen, fouten
    afhandelen, snapshots, exports teruglezen en back-ups gaan gewoon door.
    """
    if project["is_archived"]:
        return (
            "Dit project is gearchiveerd; de inhoud kan niet worden gewijzigd. "
            "Zet het project eerst terug (Projecten)."
        )
    if project["status"] in LOCKED_PROJECT_STATUSES:
        return (
            "Dit project is afgerond; de inhoud kan niet meer worden gewijzigd. "
            "Heropen het project eerst, met een reden (Overzicht)."
        )
    return ""


def require_editable(conn: sqlite3.Connection, project_id: int) -> sqlite3.Row:
    """Het project, als de inhoud mag veranderen. Anders een ``ValidationError`` met de reden.

    Elke service die inhoud schrijft roept dit aan, binnen dezelfde transactie als de wijziging.
    De database weigert hetzelfde nog eens (migratie 0004), ook als code de services omzeilt.
    """
    project = require_project(conn, project_id)
    reason = edit_lock(project)
    if reason:
        raise ValidationError(reason)
    return project


def next_version_no(conn: sqlite3.Connection, table: str, parent_column: str, parent_id: int) -> int:
    """Het volgende versienummer. Veilig omdat schrijven altijd in een IMMEDIATE-transactie gebeurt.

    ``table`` en ``parent_column`` zijn vaste namen uit onze eigen code, nooit invoer van buiten.
    """
    row = conn.execute(
        f"SELECT COALESCE(MAX(version_no), 0) + 1 FROM {table} WHERE {parent_column} = ?",  # noqa: S608
        (parent_id,),
    ).fetchone()
    return int(row[0])


def record_event(
    conn: sqlite3.Connection,
    *,
    project_id: int | None,
    action: str,
    subject_type: str = "",
    subject_id: int | None = None,
    details: dict | None = None,
    actor: str = "",
) -> None:
    """Schrijf een regel in het logboek en markeer het project als zojuist gewijzigd.

    Elke schrijvende bewerking roept dit aan, binnen dezelfde transactie als de wijziging
    zelf. Het logboek kan dus nooit iets melden dat niet gebeurd is, of andersom.
    """
    now = utc_now()
    conn.execute(
        "INSERT INTO events (project_id, action, subject_type, subject_id, details, actor, occurred_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (project_id, action, subject_type, subject_id, to_json(details or {}), clean_text(actor), now),
    )
    if project_id is not None:
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))


def record_file_repair(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    sha256: str,
    file_ext: str,
    problem: str,
    subject_type: str,
    subject_id: int,
    details: dict | None = None,
    actor: str = "",
) -> None:
    """Leg in het logboek vast dat een opgeslagen bestand is hersteld met de juiste inhoud.

    ``problem`` is wat er mis was: "corrupt" (de inhoud klopte niet met de hash), "unreadable"
    (niet te lezen) of "missing" (het bestand ontbrak). Het herstel van een bestand dat een beeld of
    export al gebruikte, gebeurt nooit stilletjes: de service die het bestand opnieuw aanbiedt (een
    import, een export) roept dit aan voor elk project dat het bestand gebruikte, in dezelfde
    transactie als de rest van die bewerking. Een bestand dat nog niets gebruikte (een rest van een
    bewerking die na het opslaan misliep), hoort bij geen project. Bij een import komt er dan geen
    regel (``images._record_repairs``); bij een export noemt de regel alleen de nieuwe export, ook
    als het bestand beschadigd was (``books._record_pdf_repairs``; zie docs/ADVERSARIAL-ANALYSE.md,
    "Nog open").
    """
    record_event(
        conn,
        project_id=project_id,
        action="file.repaired",
        subject_type=subject_type,
        subject_id=subject_id,
        details={**(details or {}), "sha256": sha256, "file_ext": file_ext, "problem": problem},
        actor=actor,
    )
