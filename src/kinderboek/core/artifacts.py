"""Documenten van de keten (tabel ``artifacts``): versies, herkomst en bewijs.

Elke stap van de productie-engine legt wat hij maakte vast als document: een genormaliseerde intake, een
manuscript, een redactieoordeel, een storyboard, een rapport van een controle, een besluit van een mens
(ontwerp §2.3). Een document heeft geen status: een versie verandert nooit, "geldend" is de hoogste
``version_no`` binnen (project, soort, scope), en of iets is aanvaard zegt een volgende stap.

Regels die hier (de eerste lijn, met een Nederlandse melding) en in de database (het vangnet, migratie 0006)
gelden:

- **Alleen toevoegen.** Opslaan maakt een nieuwe versie met het volgende nummer. Is de inhoud (sha256), de
  ``basis``, ``is_mock`` en de productie (``job_id``) gelijk aan die van de nieuwste versie, dan komt die
  versie terug en verandert er niets (geen versie, geen regel in het logboek). Een besluit van een mens
  (``human_decision``) wordt nooit samengevoegd: twee gelijke besluiten zijn twee besluiten.
- **Bewijs.** ``basis`` zegt waarop de inhoud berust (``taxonomy.EVIDENCE_BASES``). Gesimuleerd is altijd
  nep (``is_mock``), een oordeel van een model nooit.
- **Alleen binnen een lopende uitvoering** (besluit van de lead bij S0H-m1). Een document met basis
  ``simulated`` of ``model_judgement`` komt altijd van een stap: dan is ``step_run_id`` verplicht en moet
  die uitvoering nog lopen. De productie volgt uit de uitvoering. De database dwingt dat laatste nog niet
  af (0006 laat ``step_run_id`` leeg toe); dat komt in een latere migratie. Een document van een stap
  volgt bovendien de soort productie: in een proefproductie nep, in een echte productie echt.
- **Besluit van een mens.** ``human_decision`` heeft basis ``human``, hoort bij een productie (``job_id``),
  ontstaat nooit in een uitvoering van een stap en staat op naam van een mens (niet ``engine:...``; net als
  ``LIKE`` in de database maken hoofdletters daarbij niet uit).
- **Wie.** ``actor`` is tekst die de database precies zo kan bewaren: geen andere soort (die zou anders stil
  tekst worden), geen half teken en geen besturingsteken.
- **Slot.** Een afgerond of gearchiveerd project neemt geen documenten meer aan
  (``_shared.require_editable``; de database weigert het ook).
- **Geen verwijzing naar een ander project**: de uitvoering, de productie en het doel van de scope
  (``scene:<id>``, ``image:<id>``, ``review:<id>``) horen bij hetzelfde project.

Een weigering is altijd een ``ValidationError`` met Nederlandse tekst; een weigering van de database wordt
ook zo'n melding, nooit een technische fout van SQLite. Alleen SQL hier; geen engine, geen Streamlit.
"""

from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from ._shared import clean_text, record_event, require_editable, require_row, storable_json
from .canonical import canonical_json, sha256_text
from .db import Database, utc_now
from .errors import ValidationError
from .taxonomy import ARTIFACT_KINDS, ENGINE_ACTOR_PREFIX, EVIDENCE_BASES

#: Het label van een document in het logboek (``events.action``). Deze naam verandert nooit.
EVENT_SAVED = "artifact.saved"

#: De vorm van een scope van een document: dezelfde regel als de CHECK op ``artifacts.scope`` (0006).
#: Een id zonder voorloopnul; een sleutel begint met een hoofdletter, daarna hoofdletters, cijfers en '-',
#: samen hooguit 64 tekens.
_SCOPE_RE = re.compile(r"(?:cover|(?:scene|image|review):[1-9][0-9]*|ref:[A-Z][A-Z0-9-]{0,63})?")

#: Hoe een scope met een id naar zijn doel verwijst: tabel en naam in een melding.
_SCOPE_TARGETS = {
    "scene": ("scenes", "Scène"),
    "image": ("images", "Afbeelding"),
    "review": ("book_reviews", "Beoordeling van het boek"),
}

#: Basissen die alleen van een stap kunnen komen (een oordeel van een model of een nepdienst).
_STEP_ONLY_BASES = ("simulated", "model_judgement")

_SHA256_RE = re.compile(r"[0-9a-f]{64}")
#: Het grootste id dat SQLite kan bewaren; een groter getal bestaat dus nooit.
_MAX_ID = 2**63 - 1
_SOURCE_KIND_RE = re.compile(r"[a-z][a-z0-9_]{0,63}")


@dataclass(frozen=True)
class ArtifactRecord:
    """Eén versie van een document. ``content`` en ``sources`` komen terug zoals ze zijn opgeslagen."""

    id: int
    project_id: int
    kind: str
    scope: str
    version_no: int
    content: dict
    content_sha256: str
    is_mock: bool
    basis: str
    sources: tuple[tuple[str, str, int | None, str], ...]  # (kind, ref, id, sha256)
    job_id: int | None
    step_run_id: int | None
    created_by: str
    created_at: str


class ArtifactService:
    """Documenten van de keten opslaan en teruglezen. Elke schrijvende methode is één transactie."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def save(
        self,
        project_id: int,
        kind: str,
        content: dict,
        *,
        basis: str,
        is_mock: bool,
        scope: str = "",
        sources: Iterable[Sequence] = (),
        job_id: int | None = None,
        step_run_id: int | None = None,
        actor: str = "",
    ) -> ArtifactRecord:
        """Leg een document vast als nieuwe versie, of geef de gelijke nieuwste versie terug.

        Zie de module-uitleg voor de regels. ``sources`` is een lijst van ``[soort, verwijzing, id, sha256]``
        (dezelfde vorm als ``step_runs.inputs``). Bij een weigering is er niets vastgelegd.
        """
        with self._db.write() as conn:
            return save_in(
                conn,
                project_id,
                kind,
                content,
                basis=basis,
                is_mock=is_mock,
                scope=scope,
                sources=sources,
                job_id=job_id,
                step_run_id=step_run_id,
                actor=actor,
            )

    def get(self, artifact_id: int) -> ArtifactRecord:
        """Eén versie van een document; ``NotFoundError`` als hij niet bestaat. Een nummer dat geen heel getal
        van 1 of hoger is (tekst, ja/nee, een kommagetal) of dat de database niet kan bewaren, geeft net als bij
        ``latest``, ``versions`` en ``list`` een ``ValidationError``."""
        with self._db.read() as conn:
            return get_artifact(conn, artifact_id)

    def latest(self, project_id: int, kind: str, scope: str = "") -> ArtifactRecord | None:
        """De nieuwste versie van (project, soort, scope), of ``None`` als er nog geen is."""
        _check_id(project_id, "Het projectnummer")
        _check_kind(kind)
        _check_scope(scope)
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT * FROM artifacts WHERE project_id = ? AND kind = ? AND scope = ?"
                " ORDER BY version_no DESC LIMIT 1",
                (project_id, kind, scope),
            ).fetchone()
            return None if row is None else _record_from_row(row)

    def versions(self, project_id: int, kind: str, scope: str = "") -> list[ArtifactRecord]:
        """Alle versies van (project, soort, scope), de oudste eerst."""
        _check_id(project_id, "Het projectnummer")
        _check_kind(kind)
        _check_scope(scope)
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM artifacts WHERE project_id = ? AND kind = ? AND scope = ? ORDER BY version_no",
                (project_id, kind, scope),
            ).fetchall()
            return [_record_from_row(row) for row in rows]

    def list(
        self,
        project_id: int,
        *,
        kind: str | None = None,
        scope: str | None = None,
        job_id: int | None = None,
        step_run_id: int | None = None,
    ) -> list[ArtifactRecord]:
        """De documenten van een project in volgorde van vastleggen (id), met optionele filters.

        Met ``job_id`` vindt een stap wat in zijn eigen productie is vastgelegd (ontwerp §2.3, §6.2).
        """
        query = "SELECT * FROM artifacts WHERE project_id = ?"
        params: list[object] = [_check_id(project_id, "Het projectnummer")]
        if kind is not None:
            query += " AND kind = ?"
            params.append(_check_kind(kind))
        if scope is not None:
            query += " AND scope = ?"
            params.append(_check_scope(scope))
        if job_id is not None:
            query += " AND job_id = ?"
            params.append(_check_id(job_id, "Het nummer van de productie (job_id)"))
        if step_run_id is not None:
            query += " AND step_run_id = ?"
            params.append(_check_id(step_run_id, "Het nummer van de uitvoering (step_run_id)"))
        query += " ORDER BY id"
        with self._db.read() as conn:
            return [_record_from_row(row) for row in conn.execute(query, params).fetchall()]


# ----------------------------------------------------------------------------
# Bouwstenen op een open verbinding (ontwerp §4.2: dezelfde controles en events, geen eigen transactie)
# ----------------------------------------------------------------------------


def save_in(
    conn: sqlite3.Connection,
    project_id: int,
    kind: str,
    content: dict,
    *,
    basis: str,
    is_mock: bool,
    scope: str = "",
    sources: Iterable[Sequence] = (),
    job_id: int | None = None,
    step_run_id: int | None = None,
    actor: str = "",
) -> ArtifactRecord:
    """``ArtifactService.save`` binnen de transactie van de aanroeper (bijvoorbeeld een besluit, O1).

    Alles wordt gecontroleerd vóór er iets wordt geschreven; een weigering is een ``ValidationError`` en laat
    de database zoals hij was (ook geen regel in het logboek).
    """
    # 1. De waarden zelf, zonder database.
    project_id = _check_id(project_id, "Het projectnummer")
    _check_kind(kind)
    _check_scope(scope)
    if not isinstance(basis, str) or basis not in EVIDENCE_BASES:  # eerst de soort: een lijst gaf een TypeError
        raise ValidationError(
            f"Onbekende basis van een document: {basis!r}. Kies uit: {', '.join(EVIDENCE_BASES)}. "
            "Er is niets vastgelegd."
        )
    if not isinstance(is_mock, bool):
        raise ValidationError(
            "Nep of echt (is_mock) kan alleen met ja of nee (True of False), niet met een andere waarde. "
            "Er is niets vastgelegd."
        )
    if basis == "simulated" and not is_mock:
        raise ValidationError(
            "Een gesimuleerd document (basis 'simulated') komt van een nepdienst en is dus altijd nep: "
            "geef is_mock=True. Er is niets vastgelegd."
        )
    if basis == "model_judgement" and is_mock:
        raise ValidationError(
            "Een oordeel van een model (basis 'model_judgement') komt nooit van een nepdienst: geef "
            "is_mock=False, of basis 'simulated' bij een nepdienst. Er is niets vastgelegd."
        )
    job_id = None if job_id is None else _check_id(job_id, "Het nummer van de productie (job_id)")
    step_run_id = None if step_run_id is None else _check_id(step_run_id, "Het nummer van de uitvoering (step_run_id)")
    actor = _clean_actor(actor)
    if basis in _STEP_ONLY_BASES and step_run_id is None:
        # Besluit van de lead bij S0H-m1: zonder lopende uitvoering geen modeloordeel en geen simulatie.
        raise ValidationError(
            f"Een document met basis {basis!r} komt van een stap en kan alleen binnen een lopende uitvoering "
            "worden vastgelegd: geef step_run_id. Er is niets vastgelegd."
        )
    if basis == "human":
        _check_human(actor, step_run_id)
    if kind == "human_decision":
        _check_human_decision(basis, job_id)
    stored_content = _content_json(content)
    stored_sources = _sources_json(sources)

    # 2. Wat de database weet: het slot, de uitvoering, de productie en het doel van de scope.
    require_editable(conn, project_id)
    if step_run_id is not None:
        job_id = _check_run(conn, project_id, step_run_id, job_id, is_mock)
    if job_id is not None:
        _check_job(conn, project_id, job_id)
    _check_scope_target(conn, project_id, scope)

    # 3. Gelijk aan de nieuwste versie? Dan die versie, en verder niets.
    content_sha256 = sha256_text(stored_content)  # = sha256_json(content): dezelfde canonieke tekst
    newest = conn.execute(
        "SELECT * FROM artifacts WHERE project_id = ? AND kind = ? AND scope = ? ORDER BY version_no DESC LIMIT 1",
        (project_id, kind, scope),
    ).fetchone()
    if (
        newest is not None
        and kind != "human_decision"
        and newest["content_sha256"] == content_sha256
        and newest["basis"] == basis
        and bool(newest["is_mock"]) == is_mock
        and newest["job_id"] == job_id
    ):
        return _record_from_row(newest)

    # 4. Een nieuwe versie. Elke kolom met een standaardwaarde krijgt een echte waarde (nooit NULL).
    version_no = 1 if newest is None else int(newest["version_no"]) + 1
    try:
        cursor = conn.execute(
            "INSERT INTO artifacts (project_id, kind, scope, version_no, content, content_sha256, is_mock, basis,"
            " sources, step_run_id, job_id, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                project_id,
                kind,
                scope,
                version_no,
                stored_content,
                content_sha256,
                int(is_mock),
                basis,
                stored_sources,
                step_run_id,
                job_id,
                actor,
                utc_now(),
            ),
        )
    except sqlite3.IntegrityError as error:
        raise ValidationError(_database_refusal(error)) from None
    artifact_id = int(cursor.lastrowid)
    record_event(
        conn,
        project_id=project_id,
        action=EVENT_SAVED,
        subject_type="artifact",
        subject_id=artifact_id,
        details={
            "kind": kind,
            "scope": scope,
            "version_no": version_no,
            "basis": basis,
            "is_mock": is_mock,
            "job_id": job_id,
            "step_run_id": step_run_id,
            "content_sha256": content_sha256,
        },
        actor=actor,
    )
    return get_artifact(conn, artifact_id)


def get_artifact(conn: sqlite3.Connection, artifact_id: int) -> ArtifactRecord:
    """Eén versie van een document op een open verbinding; ``NotFoundError`` als hij niet bestaat.

    Het nummer wordt eerst gecontroleerd zoals elk ander nummer van deze module (``_check_id``): ``'1'``,
    ``True`` en ``1.0`` vonden anders document 1, en een getal dat de database niet kan bewaren gaf een
    ``OverflowError`` in plaats van een melding (controle-CTX, F1 en F5).
    """
    artifact_id = _check_id(artifact_id, "Het nummer van een document")
    row = conn.execute("SELECT * FROM artifacts WHERE id = ?", (artifact_id,)).fetchone()
    return _record_from_row(require_row(row, f"Document {artifact_id}"))


# ----------------------------------------------------------------------------
# Controles
# ----------------------------------------------------------------------------


def _check_id(value: Any, what: str) -> int:
    """Een id uit de database: een heel getal van 1 of hoger (geen ja/nee, geen tekst, geen kommagetal) dat
    SQLite kan bewaren. ``what`` begint met een hoofdletter (bijvoorbeeld ``"Het projectnummer"``)."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValidationError(f"{what} is ongeldig: {value!r}. Verwacht een heel getal van 1 of hoger.")
    if value > _MAX_ID:
        raise ValidationError(f"{what} is ongeldig: {value}. Zo'n groot getal kan de database niet bewaren.")
    return value


def _check_kind(kind: Any) -> str:
    if not isinstance(kind, str) or kind not in ARTIFACT_KINDS:
        raise ValidationError(f"Onbekende soort document: {kind!r}.")
    return kind


def _check_scope(scope: Any) -> str:
    if not isinstance(scope, str) or _SCOPE_RE.fullmatch(scope) is None:
        raise ValidationError(
            f"Ongeldige scope voor een document: {scope!r}. Toegestaan: '' (het hele boek), 'cover', "
            "'scene:<id>', 'image:<id>', 'review:<id>' of 'ref:<SLEUTEL>' (een hoofdletter, daarna hoofdletters, "
            "cijfers en '-', hooguit 64 tekens)."
        )
    return scope


def _clean_actor(actor: Any) -> str:
    """De naam van wie het document vastlegt, zoals hij wordt bewaard (leeg mag; bij basis 'human' niet).

    Geweigerd wordt: een andere soort dan tekst (bytes, een getal of een lijst werd anders stil tekst, en
    ``b'engine:runner'`` gold dan als een mens: controle-CTX, F3), een half teken (een los surrogaat,
    bijvoorbeeld van een afgekapte emoji: dat kan de database niet opslaan en gaf een ``UnicodeEncodeError``,
    F1) en een besturingsteken (een nul-teken vooraan maakt de naam voor de database leeg, zodat zij een besluit
    van een mens alleen met een algemene melding weigerde).
    """
    if not isinstance(actor, str):
        raise ValidationError(
            f"De naam van wie het document vastlegt (actor) moet tekst zijn, niet {type(actor).__name__}. "
            "Er is niets vastgelegd."
        )
    actor = clean_text(actor)
    if not storable_json(actor):
        raise ValidationError(
            "De naam van wie het document vastlegt (actor) bevat een teken dat niet kan worden opgeslagen (een "
            "half teken, bijvoorbeeld van een afgekapte emoji). Pas de naam aan; er is niets vastgelegd."
        )
    if any(unicodedata.category(char) == "Cc" for char in actor):
        raise ValidationError(
            "De naam van wie het document vastlegt (actor) bevat een besturingsteken (zoals een tab, een "
            "regeleinde of een nul-teken). Een naam is gewone tekst; er is niets vastgelegd."
        )
    return actor


def _is_engine_name(name: str) -> bool:
    """Is dit de engine? Dezelfde regel als de database (``NOT LIKE 'engine:%'``, migratie 0006): ``LIKE``
    maakt geen verschil tussen hoofdletters en kleine letters, dus ``'Engine:x'`` is ook de engine (F4)."""
    return name.lower().startswith(ENGINE_ACTOR_PREFIX)


def _check_human(actor: str, step_run_id: int | None) -> None:
    if not actor:
        raise ValidationError(
            "Een document met basis 'human' is een besluit van een mens: de naam van die mens (actor) is "
            "verplicht. Er is niets vastgelegd."
        )
    if _is_engine_name(actor):
        raise ValidationError(
            f"Een document met basis 'human' kan niet op naam van de engine ({actor!r}); alleen een mens "
            "besluit. Er is niets vastgelegd."
        )
    if step_run_id is not None:
        raise ValidationError(
            "Een document met basis 'human' ontstaat niet in een uitvoering van een stap: laat step_run_id weg. "
            "Er is niets vastgelegd."
        )


def _check_human_decision(basis: str, job_id: int | None) -> None:
    """De regels van een besluit van een mens; dat het niet in een uitvoering ontstaat, controleert al
    ``_check_human`` (basis 'human')."""
    if basis != "human":
        raise ValidationError(
            "Een besluit van een mens (human_decision) heeft altijd basis 'human'. Er is niets vastgelegd."
        )
    if job_id is None:
        raise ValidationError(
            "Een besluit van een mens (human_decision) hoort bij een productie: geef job_id. "
            "Er is niets vastgelegd."
        )


def _content_json(content: Any) -> str:
    """De inhoud als canonieke JSON-tekst; alleen een JSON-object met tekst als sleutels."""
    if not isinstance(content, dict):
        raise ValidationError(
            "De inhoud van een document moet een JSON-object zijn (een dict). Er is niets vastgelegd."
        )
    if not storable_json(content):
        raise ValidationError(
            "De inhoud van een document is geen geldige JSON: bijvoorbeeld een verzameling, bytes, NaN of "
            "oneindig, een half teken, een sleutel die geen tekst is, een lus of te diep genest. "
            "Er is niets vastgelegd."
        )
    key = _non_text_key(content)
    if key is not None:
        raise ValidationError(
            f"De inhoud van een document heeft een sleutel die geen tekst is ({key!r}). JSON kent alleen tekst "
            "als sleutel; zet hem zelf om. Er is niets vastgelegd."
        )
    return canonical_json(content)


def _non_text_key(value: Any) -> object | None:
    """De eerste sleutel die geen tekst is, ergens in ``value`` (``None`` als die er niet is)."""
    waiting = [value]
    while waiting:
        item = waiting.pop()
        if isinstance(item, dict):
            for key, inner in item.items():
                if not isinstance(key, str):
                    return key
                waiting.append(inner)
        elif isinstance(item, list | tuple):
            waiting.extend(item)
    return None


def _sources_json(sources: Any) -> str:
    """De bronnen als JSON-lijst van ``[soort, verwijzing, id of None, sha256]``."""
    if isinstance(sources, str | bytes) or not isinstance(sources, Iterable):
        raise ValidationError(
            "De bronnen van een document zijn een lijst van [soort, verwijzing, id, sha256]. Er is niets vastgelegd."
        )
    cleaned: list[list[Any]] = []
    for number, source in enumerate(sources, start=1):
        if isinstance(source, str | bytes) or not isinstance(source, Sequence) or len(source) != 4:
            raise ValidationError(
                f"Bron {number} van een document heeft niet de vorm [soort, verwijzing, id of None, sha256]. "
                "Er is niets vastgelegd."
            )
        kind, ref, source_id, sha256 = source
        if not isinstance(kind, str) or _SOURCE_KIND_RE.fullmatch(kind) is None:
            raise ValidationError(
                f"Bron {number} van een document heeft een ongeldige soort: {kind!r} (kleine letters, cijfers en '_'). "
                "Er is niets vastgelegd."
            )
        if not isinstance(ref, str):
            raise ValidationError(f"Bron {number} van een document heeft een verwijzing die geen tekst is: {ref!r}.")
        if source_id is not None and (
            isinstance(source_id, bool) or not isinstance(source_id, int) or not 1 <= source_id <= _MAX_ID
        ):
            raise ValidationError(
                f"Bron {number} van een document heeft een ongeldig id: {source_id!r} (een heel getal van 1 of hoger "
                "dat de database kan bewaren, of None)."
            )
        if not isinstance(sha256, str) or _SHA256_RE.fullmatch(sha256) is None:
            raise ValidationError(
                f"Bron {number} van een document heeft geen geldige sha256 (64 kleine hexadecimale tekens): {sha256!r}."
            )
        cleaned.append([kind, ref, source_id, sha256])
    if not storable_json(cleaned):
        raise ValidationError("De bronnen van een document zijn geen geldige JSON (bijvoorbeeld een half teken).")
    return canonical_json(cleaned)


def _check_run(
    conn: sqlite3.Connection, project_id: int, step_run_id: int, job_id: int | None, is_mock: bool
) -> int:
    """De uitvoering loopt nog en hoort bij dit project; geeft de productie van die uitvoering terug."""
    row = conn.execute(
        "SELECT r.project_id, r.job_id, r.status, j.mode FROM step_runs AS r"
        " JOIN production_jobs AS j ON j.id = r.job_id WHERE r.id = ?",
        (step_run_id,),
    ).fetchone()
    if row is None:
        raise ValidationError(f"Uitvoering {step_run_id} bestaat niet. Er is niets vastgelegd.")
    if row["project_id"] != project_id:
        raise ValidationError(f"Uitvoering {step_run_id} hoort bij een ander project. Er is niets vastgelegd.")
    if row["status"] != "running":
        raise ValidationError(
            f"Uitvoering {step_run_id} loopt niet meer (status {row['status']!r}). Een document van een stap kan "
            "alleen binnen een lopende uitvoering worden vastgelegd. Er is niets vastgelegd."
        )
    run_job_id = int(row["job_id"])
    if job_id is not None and job_id != run_job_id:
        raise ValidationError(
            f"Uitvoering {step_run_id} hoort bij productie {run_job_id}, niet bij productie {job_id}. "
            "Er is niets vastgelegd."
        )
    if is_mock != (row["mode"] == "mock"):
        raise ValidationError(
            "Een document van een stap volgt zijn productie: in een proefproductie is het nep (is_mock=True), "
            "in een echte productie echt (is_mock=False). Er is niets vastgelegd."
        )
    return run_job_id


def _check_job(conn: sqlite3.Connection, project_id: int, job_id: int) -> None:
    row = conn.execute("SELECT project_id FROM production_jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        raise ValidationError(f"Productie {job_id} bestaat niet. Er is niets vastgelegd.")
    if row["project_id"] != project_id:
        raise ValidationError(f"Productie {job_id} hoort bij een ander project. Er is niets vastgelegd.")


def _check_scope_target(conn: sqlite3.Connection, project_id: int, scope: str) -> None:
    """Een scope met een id wijst naar iets van hetzelfde project."""
    prefix, _, number = scope.partition(":")
    if prefix not in _SCOPE_TARGETS:
        return
    table, label = _SCOPE_TARGETS[prefix]
    if int(number) > _MAX_ID:
        raise ValidationError(f"{label} {number} (scope {scope!r}) bestaat niet. Er is niets vastgelegd.")
    row = conn.execute(f"SELECT project_id FROM {table} WHERE id = ?", (int(number),)).fetchone()  # noqa: S608
    if row is None:
        raise ValidationError(f"{label} {number} (scope {scope!r}) bestaat niet. Er is niets vastgelegd.")
    if row["project_id"] != project_id:
        raise ValidationError(f"{label} {number} (scope {scope!r}) hoort bij een ander project. Er is niets vastgelegd.")


def _database_refusal(error: sqlite3.IntegrityError) -> str:
    """Een weigering van de database als Nederlandse melding (de triggers spreken al Nederlands)."""
    message = str(error)
    if message.startswith("artifacts: "):
        return f"De database weigerde het document: {message.removeprefix('artifacts: ')}. Er is niets vastgelegd."
    if "UNIQUE" in message:
        return "Er is intussen een andere versie van dit document vastgelegd; probeer het opnieuw. Er is niets vastgelegd."
    return "De database weigerde het document (een regel van het schema). Er is niets vastgelegd."


# ----------------------------------------------------------------------------
# Rijen naar records
# ----------------------------------------------------------------------------


def _record_from_row(row: sqlite3.Row) -> ArtifactRecord:
    sources = tuple(
        (str(kind), str(ref), None if source_id is None else int(source_id), str(sha256))
        for kind, ref, source_id, sha256 in json.loads(row["sources"])
    )
    return ArtifactRecord(
        id=int(row["id"]),
        project_id=int(row["project_id"]),
        kind=row["kind"],
        scope=row["scope"],
        version_no=int(row["version_no"]),
        content=json.loads(row["content"]),
        content_sha256=row["content_sha256"],
        is_mock=bool(row["is_mock"]),
        basis=row["basis"],
        sources=sources,
        job_id=None if row["job_id"] is None else int(row["job_id"]),
        step_run_id=None if row["step_run_id"] is None else int(row["step_run_id"]),
        created_by=row["created_by"],
        created_at=row["created_at"],
    )
