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
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path

from .errors import KinderboekError

_MIGRATION_NAME_RE = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")
_SQL_LINE_COMMENT_RE = re.compile(r"--[^\n]*")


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

    Waarom niet ``executescript``? Die doet stilletjes een COMMIT vóór hij begint, en dan
    is een migratie niet meer "alles of niets".
    """
    statements: list[str] = []
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statements.append(buffer.strip())
            buffer = ""
    if _SQL_LINE_COMMENT_RE.sub("", buffer).strip():
        raise KinderboekError("Het SQL-script eindigt met een onvolledig statement.")
    return statements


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
        # Staat in SQLite standaard UIT en geldt per verbinding: zonder deze regel worden
        # verwijzingen tussen tabellen niet gecontroleerd.
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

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
        """Schrijven in één transactie: alles in het blok lukt, of er verandert niets."""
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    # --------------------------------------------------------------- migraties

    def schema_version(self) -> int:
        """Het nummer van de laatst toegepaste migratie (0 = nog geen schema)."""
        if not self.path.is_file():
            return 0
        with closing(self.connect()) as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'"
            ).fetchone()
            if not exists:
                return 0
            row = conn.execute("SELECT MAX(version) AS version FROM schema_migrations").fetchone()
            return int(row["version"] or 0)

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
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS schema_migrations ("
                    " version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
                )
                applied = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations")}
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

    def _copy_to(self, target: Path) -> None:
        # De back-up-API van SQLite kopieert pagina voor pagina en levert altijd een geldig bestand op;
        # een gewone bestandskopie kan dat tijdens het schrijven niet garanderen.
        with closing(self.connect()) as source, closing(sqlite3.connect(target)) as destination:
            source.backup(destination)

    # ---------------------------------------------------------------- controle

    def integrity_problems(self) -> list[str]:
        """Laat SQLite de database controleren. Een lege lijst betekent: geen problemen."""
        problems: list[str] = []
        with closing(self.connect()) as conn:
            for row in conn.execute("PRAGMA integrity_check"):
                if row[0] != "ok":
                    problems.append(f"integrity_check: {row[0]}")
            for row in conn.execute("PRAGMA foreign_key_check"):
                problems.append(f"Verbroken verwijzing in tabel {row[0]} (rij {row[1]}) naar {row[2]}")
        return problems
