"""Databasetoegang: verbindingen, transacties en migraties.

Drie afspraken die de rest van de kern eenvoudig en veilig houden:

1. **Elke bewerking opent zijn eigen verbinding** en sluit die weer. SQLite-verbindingen
   mogen niet zomaar tussen threads gedeeld worden, en Streamlit gebruikt meerdere threads.
   Een verbinding openen kost bij SQLite vrijwel niets.
2. **Schrijven gebeurt altijd in één expliciete transactie** (``BEGIN IMMEDIATE`` … ``COMMIT``).
   Lukt er onderweg iets niet, dan wordt alles teruggedraaid. ``IMMEDIATE`` neemt het
   schrijfslot meteen, zodat "lees het hoogste versienummer en schrijf het volgende"
   nooit door twee schrijvers tegelijk kan gebeuren.
3. **Het schema verandert alleen via genummerde migratiebestanden** in ``migrations/``.
   Een toegepaste migratie wordt nooit meer aangepast; een wijziging is een nieuw bestand.

Daarnaast de afscherming van een runner (``Fence`` en ``Database.fenced``, ontwerp §6.6): binnen
zo'n blok controleert elke schrijvende transactie eerst of de uitvoering van de stap nog loopt en
de reservering van de productie nog van deze runner is.
"""

from __future__ import annotations

import io
import os
import re
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import closing, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from importlib import resources
from pathlib import Path

from .errors import ConflictError, KinderboekError, ValidationError

_MIGRATION_NAME_RE = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")
_SQL_LINE_COMMENT_RE = re.compile(r"--[^\n]*")

#: Zo begint een melding van ``Database.integrity_problems`` over de opbouw van het bestand zelf
#: (kapotte pagina's of indexen). De andere meldingen gaan over verwijzingen tussen rijen.
STRUCTURE_PROBLEM_PREFIX = "integrity_check: "

#: De boekhouding van de migratie-runner zelf. Deze tabel komt niet uit een migratiebestand.
_MIGRATIONS_TABLE = "schema_migrations"
_MIGRATIONS_TABLE_SQL = (
    f"CREATE TABLE IF NOT EXISTS {_MIGRATIONS_TABLE} ("
    " version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
)

#: De hulptabel van de bewaking uit migratie 0003: per tabel met geschiedenis één regel. Ontbreekt
#: een regel, dan weigert de database elke toevoeging aan die tabel (zie ``Database.schema_problems``).
WATERMARK_TABLE = "id_watermarks"

#: Hoe een onderdeel van het schema in een melding heet.
_SCHEMA_OBJECT_LABELS = {"table": "tabel", "index": "index", "view": "weergave", "trigger": "trigger"}

#: De gehele getallen die SQLite kan bewaren (64 bits, met teken). Een id daarbuiten kan niet bestaan, en
#: de database kan er niet eens naar zoeken: Python geeft dan een ``OverflowError`` in plaats van "bestaat
#: niet" (bevinding GEH-X1; dezelfde grens als ``books._SQLITE_INTEGERS``).
SQLITE_INTEGERS = range(-(2**63), 2**63)


def is_sqlite_integer(value: object) -> bool:
    """Een geheel getal (geen ``True``/``False``) dat SQLite kan bewaren, en waar de database dus naar kan zoeken."""
    return isinstance(value, int) and not isinstance(value, bool) and value in SQLITE_INTEGERS


@dataclass(frozen=True)
class Fence:
    """De afscherming van een runner die een stap uitvoert (ontwerp §6.6).

    ``run_id`` is de uitvoering (``step_runs``) waarvoor de runner schrijft, ``owner`` de naam waarmee hij
    de productie heeft gereserveerd (``production_jobs.lease_owner``). Zie ``Database.fenced``.
    """

    run_id: int
    owner: str


#: De afschermingen die gelden in de huidige context: (databasebestand, thread, afscherming). Een andere
#: thread (een hulpthread, een andere gebruiker van het Lab) begint met een lege context en wordt dus nooit
#: afgeschermd door het blok van een ander. Ook niet als hij de context wel meekrijgt (``copy_context``,
#: of Python 3.14 met ``thread_inherit_context``): een afscherming geldt alleen in de thread die haar zette.
_FENCES: ContextVar[tuple[tuple[str, int, Fence], ...]] = ContextVar("kinderboek_fences", default=())

#: Wat een runner te horen krijgt die zijn reservering kwijt is (ontwerp §6.6).
FENCE_LOST_MESSAGE = (
    "De reservering van deze productie is overgenomen: uitvoering #{run_id} loopt niet meer onder"
    " runner '{owner}'. Er is niets vastgelegd."
)


def utc_now() -> str:
    """De huidige tijd als ISO-8601-tekst in UTC, bijvoorbeeld ``2026-12-14T17:20:31.123Z``.

    Tekst met een vaste opmaak sorteert alfabetisch in tijdsvolgorde. Voor de volgorde
    *binnen* een tabel vertrouwen we toch op id's en versienummers, niet op de klok.
    """
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str


def load_migrations() -> list[Migration]:
    """Lees alle migratiebestanden uit het pakket ``kinderboek.core.migrations``."""
    found: list[Migration] = []
    for entry in resources.files("kinderboek.core.migrations").iterdir():
        match = _MIGRATION_NAME_RE.match(entry.name)
        if match:
            found.append(Migration(int(match.group(1)), entry.name, entry.read_text(encoding="utf-8")))
    found.sort(key=lambda migration: migration.version)
    versions = [migration.version for migration in found]
    if versions != list(range(1, len(versions) + 1)):
        raise KinderboekError(f"Migraties moeten doorlopend genummerd zijn vanaf 0001; gevonden: {versions}.")
    return found


def split_sql(script: str) -> list[str]:
    """Splits een SQL-script in losse statements.

    We laten SQLite zelf bepalen wanneer een statement compleet is. Dat gaat ook goed bij
    triggers, die puntkomma's *binnen* hun ``BEGIN … END`` hebben.

    Staat er commentaar achter een statement (``SELECT 1; -- klaar``), dan loopt dat commentaar door tot
    het einde van de regel. Nieuwere versies van SQLite noemen het statement pas compleet als dat regeleinde
    er ook staat, oudere versies al eerder. Daarom krijgt SQLite de tekst hier altijd mét een regeleinde
    erachter: elke versie geeft dan hetzelfde antwoord. Zo'n statement houdt zijn eigen regeleinde, zodat
    het ook los van de rest compleet is.

    Een regel eindigt zoals in een tekstbestand van Linux, Windows of een oude Mac. Andere tekens die op een
    regeleinde lijken (zoals U+2028) zijn voor SQLite gewone tekst, en dus hier ook.

    Waarom niet ``executescript``? Die doet stilletjes een COMMIT vóór hij begint, en dan
    is een migratie niet meer "alles of niets".
    """
    statements: list[str] = []
    buffer = ""
    for line in io.StringIO(script, newline=""):
        buffer += line
        if sqlite3.complete_statement(buffer + "\n"):
            statements.append(buffer.strip() + ("\n" if "--" in line else ""))
            buffer = ""
    if _SQL_LINE_COMMENT_RE.sub("", buffer).strip():
        raise KinderboekError("Het SQL-script eindigt met een onvolledig statement.")
    return statements


def _apply_connection_settings(conn: sqlite3.Connection) -> sqlite3.Connection:
    """Zet de twee instellingen die SQLite per verbinding bijhoudt en die standaard UIT staan.

    Elke verbinding die deze module opent krijgt ze, ook een verbinding die alleen leest of alleen
    een kopie wegschrijft. Zo hoeft niemand na te gaan welke verbinding wel en welke niet beschermd is.
    """
    # Zonder deze regel worden verwijzingen tussen tabellen niet gecontroleerd.
    conn.execute("PRAGMA foreign_keys = ON")
    # Met deze regel gaan de DELETE-triggers óók af wanneer SQLite zelf een rij weggooit bij
    # INSERT OR REPLACE of UPDATE OR REPLACE. De triggers uit migratie 0003 houden dat al tegen;
    # dit is het tweede slot op de deur.
    conn.execute("PRAGMA recursive_triggers = ON")
    return conn


@dataclass(frozen=True)
class _SchemaReference:
    """Het schema zoals de migraties het opbouwen, om een database mee te vergelijken."""

    #: (soort, naam) -> (tabel waar het bij hoort, de SQL-tekst waarmee het is gemaakt)
    objects: dict[tuple[str, str], tuple[str, str]]
    #: De regels die in de hulptabel van de bewaking horen te staan (zie ``WATERMARK_TABLE``).
    guard_rows: frozenset[str]


def _read_schema(conn: sqlite3.Connection) -> dict[tuple[str, str], tuple[str, str]]:
    """Alle tabellen, indexen, weergaven en triggers, behalve wat SQLite of de runner zelf bijhoudt."""
    rows = conn.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' AND name <> ?",
        (_MIGRATIONS_TABLE,),
    )
    return {(row[0], row[1]): (row[2], row[3] or "") for row in rows}


def _read_guard_rows(conn: sqlite3.Connection) -> frozenset[str]:
    return frozenset(row[0] for row in conn.execute(f"SELECT table_name FROM {WATERMARK_TABLE}"))


@lru_cache(maxsize=8)
def _schema_reference(migrations: tuple[Migration, ...]) -> _SchemaReference:
    """Voer de migraties uit op een lege database in het geheugen en lees het schema dat ontstaat.

    Dat is per definitie het schema dat een database met deze migraties hoort te hebben: dezelfde
    statements, door dezelfde SQLite verwerkt. Er hoeft dus geen tweede lijst van triggers te
    worden bijgehouden die uit de pas kan lopen met de migratiebestanden.
    """
    with closing(_apply_connection_settings(sqlite3.connect(":memory:", isolation_level=None))) as conn:
        conn.execute(_MIGRATIONS_TABLE_SQL)
        for migration in migrations:
            for statement in split_sql(migration.sql):
                conn.execute(statement)
        objects = _read_schema(conn)
        guard_rows = _read_guard_rows(conn) if ("table", WATERMARK_TABLE) in objects else frozenset()
    return _SchemaReference(objects, guard_rows)


class Database:
    """Eén SQLite-databasebestand."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    # ------------------------------------------------------------ verbindingen

    def connect(self) -> sqlite3.Connection:
        """Open een nieuwe verbinding. De aanroeper sluit hem zelf (gebruik liever read()/write())."""
        # isolation_level=None: Python start zelf geen transacties; dat doen wij expliciet.
        conn = sqlite3.connect(self.path, isolation_level=None, timeout=30.0)
        conn.row_factory = sqlite3.Row
        return _apply_connection_settings(conn)

    def connect_readonly(self) -> sqlite3.Connection:
        """Open het bestand alleen om te lezen, zonder er iets aan of naast te veranderen.

        Bedoeld voor een kopie die stil ligt, zoals de database in een back-up. ``immutable`` belooft
        SQLite dat niemand anders het bestand wijzigt: er komen dan geen hulpbestanden (``-wal``,
        ``-shm``) naast te staan en het bestand zelf blijft byte voor byte gelijk. Gebruik dit dus
        niet voor de database waar de applicatie op dat moment in schrijft.
        """
        uri = f"{self.path.resolve().as_uri()}?mode=ro&immutable=1"
        conn = sqlite3.connect(uri, uri=True, isolation_level=None, timeout=30.0)
        conn.row_factory = sqlite3.Row
        return _apply_connection_settings(conn)

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        """Lezen. Alle queries binnen het blok zien dezelfde momentopname van de data."""
        conn = self.connect()
        try:
            conn.execute("BEGIN")
            yield conn
        finally:
            if conn.in_transaction:
                conn.execute("ROLLBACK")  # er is niets geschreven, dus terugdraaien is hetzelfde als afsluiten
            conn.close()

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        """Schrijven in één transactie: alles in het blok lukt, of er verandert niets.

        Binnen een blok ``fenced(...)`` (in dezelfde thread) controleert de transactie direct na
        ``BEGIN IMMEDIATE`` eerst de afscherming; is de reservering kwijt, dan volgt een
        ``ConflictError`` en verandert er niets.
        """
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            fence = self._active_fence()
            if fence is not None:
                _check_fence(conn, fence)
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    # ------------------------------------------------------------ afscherming

    @contextmanager
    def fenced(self, fence: Fence) -> Iterator[None]:
        """Laat elke schrijvende transactie in dit blok eerst controleren of ``fence`` nog geldt (ontwerp §6.6).

        De runner voert een stap uit binnen ``with db.fenced(Fence(run_id, owner)):``. Elke ``write()`` op
        deze database in dat blok, ook via de bestaande services (beelden, prompts, opmaak, export),
        controleert direct na ``BEGIN IMMEDIATE`` (met het schrijfslot in handen) dat de uitvoering nog
        ``running`` is en dat de reservering van haar productie nog op naam van ``owner`` staat. Anders
        volgt een ``ConflictError`` en schrijft de transactie niets. Zo kan een runner die zijn reservering
        kwijt is (een ander nam over en herstelde de productie) niets meer vastleggen.

        De afscherming geldt alleen in deze thread (een ``ContextVar``) en alleen voor dit databasebestand.
        Lezen (``read()``) wordt niet afgeschermd.
        """
        if not isinstance(fence, Fence) or not is_sqlite_integer(fence.run_id):
            raise ValidationError("Een afscherming vraagt het nummer van een uitvoering (een geheel getal).")
        if not isinstance(fence.owner, str) or not fence.owner.strip():
            raise ValidationError("Een afscherming vraagt de naam van de runner die de productie heeft gereserveerd.")
        key, thread = self._fence_key(), threading.get_ident()
        others = tuple(entry for entry in _FENCES.get() if entry[:2] != (key, thread))
        token = _FENCES.set((*others, (key, thread, fence)))
        try:
            yield
        finally:
            _FENCES.reset(token)

    def _fence_key(self) -> str:
        return os.path.realpath(self.path)

    def _active_fence(self) -> Fence | None:
        fences = _FENCES.get()
        if not fences:
            return None  # de gewone weg: geen afscherming, dus ook geen extra query
        here = (self._fence_key(), threading.get_ident())
        return next((fence for path, thread, fence in fences if (path, thread) == here), None)

    # --------------------------------------------------------------- migraties

    def schema_version(self) -> int:
        """Het nummer van de laatst toegepaste migratie (0 = nog geen schema)."""
        if not self.path.is_file():
            return 0
        with closing(self.connect()) as conn:
            return max(_applied_versions(conn), default=0)

    def migrate(self) -> list[str]:
        """Breng het schema op de nieuwste versie.

        Veilig om bij elke start aan te roepen: reeds toegepaste migraties worden overgeslagen.
        Geeft de namen van de nu toegepaste migraties terug.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        migrations = load_migrations()
        newest_known = migrations[-1].version if migrations else 0

        with closing(self.connect()) as conn:
            # WAL: lezers en een schrijver zitten elkaar niet in de weg. Wordt in het bestand onthouden.
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute(_MIGRATIONS_TABLE_SQL)
                applied = _applied_versions(conn)
                if applied and max(applied) > newest_known:
                    raise KinderboekError(
                        "Deze database is gemaakt met een nieuwere versie van de software "
                        f"(schema {max(applied)}, deze software kent {newest_known}). Werk de software bij."
                    )
                pending = [migration for migration in migrations if migration.version not in applied]
                if pending and applied:
                    # Bestaande data: eerst een kopie maken, dan pas het schema wijzigen.
                    self._copy_to(self.path.with_name(f"{self.path.stem}.voor-migratie-{pending[0].version:04d}.db"))
                for migration in pending:
                    for statement in split_sql(migration.sql):
                        conn.execute(statement)
                    conn.execute(
                        "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                        (migration.version, migration.name, utc_now()),
                    )
                conn.execute("COMMIT")
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
        return [migration.name for migration in pending]

    # ----------------------------------------------------------------- back-up

    def backup(self, target: Path) -> Path:
        """Maak een consistente kopie van de database, ook terwijl de applicatie draait."""
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise KinderboekError(f"Back-upbestand bestaat al: {target.name}")
        self._copy_to(target)
        return target

    def standalone_copy(self, target: Path) -> Path:
        """Een consistente kopie die op zichzelf staat: precies één bestand, klaar voor een back-up.

        De gewone kopie onthoudt de WAL-stand van het origineel. Wie zo'n bestand opent, krijgt er
        hulpbestanden naast (``-wal``, ``-shm``); een back-up zou daardoor achteraf nog veranderen.
        Daarom zetten we de kopie terug naar de klassieke stand. Bij het openen als datamap
        (``Backend``) schakelt ``migrate()`` vanzelf weer over op WAL.
        """
        target = self.backup(target)
        with closing(_apply_connection_settings(sqlite3.connect(target, isolation_level=None))) as conn:
            mode = str(conn.execute("PRAGMA journal_mode = DELETE").fetchone()[0])
        if mode.lower() != "delete":
            raise KinderboekError(f"De kopie van de database kon niet zelfstandig worden gemaakt (stand: {mode}).")
        return target

    def _copy_to(self, target: Path) -> None:
        # De back-up-API van SQLite kopieert pagina voor pagina en levert altijd een geldig bestand op;
        # een gewone bestandskopie kan dat tijdens het schrijven niet garanderen.
        with (
            closing(self.connect()) as source,
            closing(_apply_connection_settings(sqlite3.connect(target, isolation_level=None))) as destination,
        ):
            source.backup(destination)

    # ---------------------------------------------------------------- controle

    def integrity_problems(self, *, readonly: bool = False) -> list[str]:
        """Laat SQLite de database controleren. Een lege lijst betekent: geen problemen.

        ``readonly=True`` is voor een kopie die stil ligt (zie ``connect_readonly``).
        """
        problems: list[str] = []
        with closing(self.connect_readonly() if readonly else self.connect()) as conn:
            for row in conn.execute("PRAGMA integrity_check"):
                if row[0] != "ok":
                    problems.append(f"{STRUCTURE_PROBLEM_PREFIX}{row[0]}")
            for row in conn.execute("PRAGMA foreign_key_check"):
                problems.append(f"Verbroken verwijzing in tabel {row[0]} (rij {row[1]}) naar {row[2]}")
        return problems

    def schema_problems(self, *, readonly: bool = False) -> list[str]:
        """Vergelijk het schema met wat de migraties opbouwen. Een lege lijst betekent: precies gelijk.

        De bewaking van de geschiedenis en van de grens tussen projecten zit in triggers. Wie een
        trigger weghaalt of verandert, schakelt die bewaking uit zonder dat er één rij verandert;
        ``integrity_check`` van SQLite ziet daar niets van. Deze controle wel: elk onderdeel van het
        schema (tabel, index, weergave, trigger) moet er staan met precies de tekst uit de migraties,
        er mag niets bij zijn gekomen, en de hulptabel van de bewaking moet al haar regels hebben.

        Wat hiermee NIET te zien is: een verbinding die de bewaking alleen voor zichzelf omzeilt. Dat
        laat geen spoor na in het schema: triggers uitzetten, eigen tijdelijke triggers, een eigen
        authorizer, of schrijven binnen een bestaande waarde met incremental BLOB I/O. De kop van
        migratie 0003 noemt deze grenzen.

        ``readonly=True`` is voor een kopie die stil ligt (zie ``connect_readonly``).
        """
        with closing(self.connect_readonly() if readonly else self.connect()) as conn:
            conn.execute("BEGIN")  # één momentopname voor alle queries hieronder
            try:
                applied = _applied_versions(conn)
                found = _read_schema(conn)
                has_guard_table = ("table", WATERMARK_TABLE) in found
                try:
                    guard_rows = _read_guard_rows(conn) if has_guard_table else frozenset()
                except sqlite3.OperationalError:
                    guard_rows = frozenset()  # de hulptabel is anders opgebouwd; dat staat hieronder al gemeld
            finally:
                conn.execute("ROLLBACK")

        migrations = load_migrations()
        version = max(applied, default=0)
        if version == 0 or version > len(migrations):
            # Nog geen schema, of gemaakt met nieuwere software: daar valt hier niets mee te vergelijken
            # (het tweede geval meldt ``migrate()`` zelf).
            return []
        reference = _schema_reference(tuple(migration for migration in migrations if migration.version <= version))

        problems: list[str] = []
        for kind, name in sorted(reference.objects.keys() | found.keys()):
            expected, actual = reference.objects.get((kind, name)), found.get((kind, name))
            if expected == actual:
                continue
            label = _SCHEMA_OBJECT_LABELS.get(kind, kind)
            table = (expected or actual)[0]
            if kind == "trigger":
                if actual is None:
                    problems.append(f"De bewaking is onvolledig: trigger {name} (tabel {table}) ontbreekt.")
                elif expected is None:
                    problems.append(
                        f"Onbekende trigger in de database: {name} (tabel {table}). Die komt niet uit de migraties."
                    )
                else:
                    problems.append(
                        f"De bewaking is gewijzigd: trigger {name} (tabel {table}) is anders dan in de migraties."
                    )
            elif actual is None:
                problems.append(f"Het schema wijkt af van de migraties: {label} {name} ontbreekt.")
            elif expected is None:
                problems.append(f"Het schema wijkt af van de migraties: {label} {name} hoort er niet in.")
            else:
                problems.append(f"Het schema wijkt af van de migraties: {label} {name} is anders opgebouwd.")
        if has_guard_table:
            for name in sorted(reference.guard_rows - guard_rows):
                problems.append(
                    f"De bewaking is onvolledig: de hulptabel {WATERMARK_TABLE} mist de regel voor tabel {name}."
                    " In die tabel kan niets meer worden toegevoegd."
                )
        return problems


def _check_fence(conn: sqlite3.Connection, fence: Fence) -> None:
    """Weiger de transactie als de uitvoering niet meer loopt of de reservering van een ander is."""
    row = conn.execute(
        "SELECT r.status AS run_status, j.lease_owner AS lease_owner"
        " FROM step_runs AS r JOIN production_jobs AS j ON j.id = r.job_id WHERE r.id = ?",
        (fence.run_id,),
    ).fetchone()
    if row is None or row["run_status"] != "running" or row["lease_owner"] != fence.owner:
        raise ConflictError(FENCE_LOST_MESSAGE.format(run_id=fence.run_id, owner=fence.owner))


def _applied_versions(conn: sqlite3.Connection) -> set[int]:
    """De nummers van de toegepaste migraties (leeg = nog geen schema)."""
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (_MIGRATIONS_TABLE,)
    ).fetchone()
    if not exists:
        return set()
    return {int(row[0]) for row in conn.execute(f"SELECT version FROM {_MIGRATIONS_TABLE}")}
