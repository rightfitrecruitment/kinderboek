"""Bevestigde inzendingen van de vragenlijst (intake).

Een **inzending** is de vragenlijst zoals een ouder die bevestigde, precies zoals ontvangen, met een
hash van de inhoud. Ze komt binnen via het Lab, later via de webshop, of uit een test. De identiteit
van een inzending is ``(source, external_id)``; ``intake_version`` telt de versies van dezelfde
inzending (een ouder past iets aan).

Regels (ontwerp §4.3, A5):

- Een nieuwe identiteit krijgt een nieuw project. Twee inzendingen met een ander ``external_id`` worden
  nooit samengevoegd, ook niet als de inhoud gelijk is: het zijn twee bestellingen.
- Precies dezelfde inzending nog eens (zelfde identiteit, versie, contractversie en inhoud) maakt niets
  nieuws: de bestaande komt terug (``created=False``). Zo is opnieuw versturen na een storing veilig.
- Dezelfde versie met een andere inhoud of een andere contractversie wordt geweigerd: een wijziging is
  een hogere versie. Ook die weigering staat in het logboek (``intake.refused``).
- Een lagere versie dan de nieuwste wordt geweigerd, met een regel ``intake.refused`` in het logboek
  van het project (zonder persoonsgegevens: de bron, een hash van het nummer en de versies).
- Een hogere versie hoort bij hetzelfde project, behalve als dat project afgerond of gearchiveerd is.

Alles van één ontvangst gebeurt in één transactie: project, inzending en logregels, of niets. De
database bewaakt hetzelfde nog eens (migratie 0006, ``intake_submissions_one_identity``).
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from ._shared import clean_name, clean_text, edit_lock, record_event, require_project, require_row
from .canonical import canonical_json, sha256_text
from .db import Database, utc_now
from .errors import NotFoundError, ValidationError

#: Waar een inzending vandaan komt (ontwerp §7.4). Alleen deze bronnen zijn bekend.
INTAKE_SOURCES: dict[str, str] = {
    "lab": "Production Lab",
    "webshop": "Webshop",
    "test": "Test of proefprofiel",
}

#: Hooguit zoveel tekens in een nummer of contractversie; meer is vrijwel zeker een vergissing.
MAX_ID_LENGTH = 200

#: Het grootste versienummer (en nummer) dat de database als geheel getal kan bewaren.
_MAX_VERSION = 2**63 - 1


@dataclass(frozen=True)
class IntakeSubmission:
    """Eén ontvangen versie van een inzending, precies zoals ontvangen."""

    id: int
    project_id: int
    source: str
    external_id: str
    intake_version: int
    contract_version: str
    payload: dict
    payload_sha256: str
    received_by: str
    received_at: str


@dataclass(frozen=True)
class IntakeReceipt:
    """Wat ``IntakeService.receive`` teruggeeft."""

    submission: IntakeSubmission
    created: bool  # False: precies deze inzending (zelfde identiteit en hash) bestond al
    project_created: bool


class IntakeService:
    def __init__(self, db: Database) -> None:
        self._db = db

    def receive(
        self,
        *,
        source: str,
        external_id: str,
        intake_version: int,
        contract_version: str,
        payload: dict,
        title: str,
        actor: str,
    ) -> IntakeReceipt:
        """Leg een bevestigde inzending vast (zie de regels bovenaan deze module).

        ``title`` is de titel van een nieuw project; bij een volgende versie blijft het project zoals
        het is. ``actor`` is wie de inzending doorgeeft (verplicht). Een geweigerde inzending geeft een
        ``ValidationError``; bij een bestaand project staat de weigering dan ook in het logboek.
        """
        source = _identity_text(source, "De bron")
        if source not in INTAKE_SOURCES:
            options = ", ".join(f"'{key}'" for key in INTAKE_SOURCES)
            raise ValidationError(f"Onbekende bron van een inzending: {source!r}. Kies uit {options}.")
        external_id = _identity_text(external_id, "Het nummer van de inzending")
        contract_version = _identity_text(contract_version, "De contractversie")
        intake_version = _version(intake_version)
        payload_text, payload_sha256 = _payload(payload, contract_version)
        title = clean_name(title, "De titel")
        actor = _actor(actor)

        refusal = ""
        with _database_refusals(), self._db.write() as conn:
            existing = _for_identity(conn, source, external_id)
            if not existing:
                project_id = _create_project(conn, title, actor)
                submission = _insert(
                    conn,
                    project_id,
                    source,
                    external_id,
                    intake_version,
                    contract_version,
                    payload_text,
                    payload_sha256,
                    actor,
                )
                return IntakeReceipt(submission=submission, created=True, project_created=True)

            project_id = existing[-1].project_id
            newest = existing[-1].intake_version
            same_version = next((item for item in existing if item.intake_version == intake_version), None)
            if same_version is not None:
                same_content = same_version.payload_sha256 == payload_sha256
                if same_content and same_version.contract_version == contract_version:
                    return IntakeReceipt(submission=same_version, created=False, project_created=False)
                if same_content:
                    # Dezelfde inhoud onder een ander contract is een andere inzending: de velden kunnen
                    # dan iets anders betekenen. Nooit stil de bestaande teruggeven.
                    reason = "same_version_other_contract"
                    refusal = (
                        f"Versie {intake_version} van deze inzending bestaat al, met contractversie "
                        f"{same_version.contract_version!r} in plaats van {contract_version!r}. Een wijziging is "
                        f"een nieuwe versie: stuur een hogere intakeversie (de nieuwste is {newest})."
                    )
                else:
                    reason = "same_version_other_content"
                    refusal = (
                        f"Versie {intake_version} van deze inzending bestaat al, met een andere inhoud. "
                        "Een wijziging is een nieuwe versie: stuur een hogere intakeversie "
                        f"(de nieuwste is {newest})."
                    )
            elif intake_version < newest:
                reason = "lower_version"
                refusal = (
                    f"Van deze inzending bestaat al versie {newest}; een oudere versie ({intake_version}) "
                    "wordt niet meer aangenomen. Stuur een hogere intakeversie."
                )
            else:
                lock = edit_lock(require_project(conn, project_id))
                if not lock:
                    submission = _insert(
                        conn,
                        project_id,
                        source,
                        external_id,
                        intake_version,
                        contract_version,
                        payload_text,
                        payload_sha256,
                        actor,
                    )
                    return IntakeReceipt(submission=submission, created=True, project_created=False)
                reason = "project_locked"
                refusal = f"Deze inzending hoort bij een project dat vastligt. {lock}"
            # Geweigerd: de weigering zelf hoort in het logboek van het project. De transactie wordt
            # daarvoor gewoon afgerond; de fout volgt daarna.
            record_event(
                conn,
                project_id=project_id,
                action="intake.refused",
                subject_type="project",
                subject_id=project_id,
                details={
                    "reason": reason,
                    "source": source,
                    "external_id_sha256": sha256_text(external_id),
                    "intake_version": intake_version,
                    "newest_version": newest,
                    "contract_version": contract_version,
                    "payload_sha256": payload_sha256,
                },
                actor=actor,
            )
        raise ValidationError(refusal)

    def get(self, submission_id: int) -> IntakeSubmission:
        submission_id = _required_id(submission_id, "De inzending")
        with self._db.read() as conn:
            row = conn.execute("SELECT * FROM intake_submissions WHERE id = ?", (submission_id,)).fetchone()
            return submission_from_row(require_row(row, f"Inzending {submission_id}"))

    def latest(self, project_id: int) -> IntakeSubmission | None:
        """De nieuwste versie van de inzending van een project, of ``None`` (een project zonder inzending)."""
        project_id = _required_id(project_id, "Het project")
        with self._db.read() as conn:
            require_project(conn, project_id)
            row = conn.execute(
                "SELECT * FROM intake_submissions WHERE project_id = ? ORDER BY intake_version DESC, id DESC LIMIT 1",
                (project_id,),
            ).fetchone()
            return None if row is None else submission_from_row(row)

    def for_identity(self, source: str, external_id: str) -> list[IntakeSubmission]:
        """Alle versies van één inzending, de oudste eerst (leeg als die er niet is)."""
        if not isinstance(source, str) or not isinstance(external_id, str):
            raise ValidationError("Zoek een inzending op met de bron en het nummer, allebei als tekst.")
        with self._db.read() as conn:
            return _for_identity(conn, source, external_id)

    def for_project(self, project_id: int) -> list[IntakeSubmission]:
        """Alle versies van de inzending van een project, de oudste eerst."""
        project_id = _required_id(project_id, "Het project")
        with self._db.read() as conn:
            require_project(conn, project_id)
            rows = conn.execute(
                "SELECT * FROM intake_submissions WHERE project_id = ? ORDER BY intake_version, id", (project_id,)
            )
            return [submission_from_row(row) for row in rows]


# ----------------------------------------------------------------------------
# Rijen en controles
# ----------------------------------------------------------------------------


def submission_from_row(row: sqlite3.Row) -> IntakeSubmission:
    return IntakeSubmission(
        id=row["id"],
        project_id=row["project_id"],
        source=row["source"],
        external_id=row["external_id"],
        intake_version=row["intake_version"],
        contract_version=row["contract_version"],
        payload=json.loads(row["payload"]),
        payload_sha256=row["payload_sha256"],
        received_by=row["received_by"],
        received_at=row["received_at"],
    )


def _for_identity(conn: sqlite3.Connection, source: Any, external_id: Any) -> list[IntakeSubmission]:
    rows = conn.execute(
        "SELECT * FROM intake_submissions WHERE source = ? AND external_id = ? ORDER BY intake_version, id",
        (source, external_id),
    )
    return [submission_from_row(row) for row in rows]


def _create_project(conn: sqlite3.Connection, title: str, actor: str) -> int:
    """Een nieuw project voor een nieuwe inzending: dezelfde kolommen en logregel als ``ProjectService.create``."""
    now = utc_now()
    cursor = conn.execute(
        "INSERT INTO projects (title, description, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (title, "", now, now),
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
    return project_id


def _insert(
    conn: sqlite3.Connection,
    project_id: int,
    source: str,
    external_id: str,
    intake_version: int,
    contract_version: str,
    payload_text: str,
    payload_sha256: str,
    actor: str,
) -> IntakeSubmission:
    cursor = conn.execute(
        "INSERT INTO intake_submissions"
        " (project_id, source, external_id, intake_version, contract_version, payload, payload_sha256,"
        "  received_by, received_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            project_id,
            source,
            external_id,
            intake_version,
            contract_version,
            payload_text,
            payload_sha256,
            actor,
            utc_now(),
        ),
    )
    submission_id = int(cursor.lastrowid)
    record_event(
        conn,
        project_id=project_id,
        action="intake.received",
        subject_type="intake_submission",
        subject_id=submission_id,
        details={
            "source": source,
            "external_id_sha256": sha256_text(external_id),
            "intake_version": intake_version,
            "contract_version": contract_version,
            "payload_sha256": payload_sha256,
        },
        actor=actor,
    )
    row = conn.execute("SELECT * FROM intake_submissions WHERE id = ?", (submission_id,)).fetchone()
    return submission_from_row(row)


@contextmanager
def _database_refusals() -> Iterator[None]:
    """Een weigering van de database (CHECK of trigger) als nette ``ValidationError``.

    De controles hierboven vangen alles wat de database weigert al eerder af, met een eigen melding.
    Weigert de database toch (bijvoorbeeld door iets wat buiten deze service om veranderde), dan is de
    transactie al teruggedraaid: er is niets opgeslagen.
    """
    try:
        yield
    except sqlite3.IntegrityError as exc:
        raise ValidationError(f"De database weigert deze inzending: {exc}. Er is niets opgeslagen.") from exc


def _storable(text: str) -> bool:
    """Kan deze tekst precies zo worden opgeslagen? Nee bij een NUL-teken of een half teken (los surrogaat)."""
    if "\x00" in text:
        return False
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _identity_text(value: Any, what: str) -> str:
    """Een deel van de identiteit (bron, nummer, contractversie): tekst, precies zoals bedoeld.

    Bewust geen opschoning: " 123" en "123" zouden anders dezelfde inzending worden, en twee
    bestellingen mogen nooit samenvallen. Spaties aan begin of eind worden dus geweigerd.
    """
    if not isinstance(value, str):
        raise ValidationError(f"{what} moet tekst zijn.")
    if not value.strip():
        raise ValidationError(f"{what} mag niet leeg zijn.")
    if value != value.strip() or any(ord(char) < 32 for char in value):
        raise ValidationError(f"{what} mag geen spaties aan begin of eind en geen regeleinden of tabs bevatten.")
    if len(value) > MAX_ID_LENGTH:
        raise ValidationError(f"{what} mag hooguit {MAX_ID_LENGTH} tekens lang zijn.")
    if not _storable(value):
        raise ValidationError(f"{what} bevat een teken dat niet kan worden opgeslagen.")
    return value


def _required_id(value: Any, what: str) -> int:
    """Een nummer (id): een geheel getal, geen ``True``/``False`` en geen tekst. Een getal dat SQLite niet
    kan bewaren, bestaat nergens (``NotFoundError``, in plaats van een ruwe ``OverflowError``)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{what} moet een nummer (id) zijn.")
    if not -_MAX_VERSION - 1 <= value <= _MAX_VERSION:
        raise NotFoundError(f"{what} met nummer {value} bestaat niet.")
    return value


def _version(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= _MAX_VERSION:
        raise ValidationError("De intakeversie moet een geheel getal van 1 of hoger zijn.")
    return value


def _actor(value: Any) -> str:
    if not isinstance(value, str):
        raise ValidationError("Wie de inzending doorgeeft, moet als tekst worden opgegeven.")
    actor = clean_text(value)
    if not actor:
        raise ValidationError("Vul in wie de inzending doorgeeft.")
    if not _storable(actor):
        raise ValidationError("De naam van wie de inzending doorgeeft bevat een teken dat niet kan worden opgeslagen.")
    return actor


def _payload(payload: Any, contract_version: str) -> tuple[str, str]:
    """De inzending als vaste JSON-tekst met haar sha256. Geweigerd: wat geen gewone JSON is.

    ``canonical_json`` zet sommige dingen zonder melding om (een tuple wordt een lijst, een getal als
    sleutel wordt tekst). Een inzending wordt bewaard zoals ontvangen, dus dat wordt hier geweigerd:
    teruggelezen moet precies hetzelfde opleveren. Bewaard wordt de vaste JSON-tekst zelf, zodat
    ``sha256_text(payload in de database) == payload_sha256`` altijd na te rekenen is.
    """
    if not isinstance(payload, dict):
        raise ValidationError("De inzending moet een JSON-object zijn (velden met waarden).")
    text = digest = ""
    try:
        text = canonical_json(payload)
        digest = sha256_text(text)  # een half teken (los surrogaat) geeft hier een UnicodeEncodeError
        same = json.loads(text) == payload
    except (TypeError, ValueError, RecursionError):  # een UnicodeEncodeError is ook een ValueError
        same = False
    if not same:
        raise ValidationError(
            "De inzending bevat iets wat geen gewone JSON is (bijvoorbeeld een getal als veldnaam, een "
            "verzameling, NaN of een teken dat niet kan worden opgeslagen). Er is niets opgeslagen."
        )
    if "contract_version" in payload and payload["contract_version"] != contract_version:
        raise ValidationError(
            f"De inzending zegt contractversie {payload['contract_version']!r}, maar is aangeboden als "
            f"{contract_version!r}. Die twee moeten gelijk zijn."
        )
    return text, digest
