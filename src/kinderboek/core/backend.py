"""De centrale backend: één object dat alle onderdelen van de kern samenbrengt.

Iedere interface maakt precies één ``Backend`` aan en roept daarop de services aan:

    backend = Backend()                       # opent (of maakt) de datamap
    project = backend.projects.create("Mila en de verdwenen ster")
    backend.bible.create_entity(project.id, "character", "Mila", {"hair": "bruine krullen"})

Het Production Lab doet dat nu. Een latere webshop, orchestrator of opdrachtregel-tool doet
precies hetzelfde. Er is dus maar één plek waar productiegegevens worden gelezen en geschreven.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..config import default_data_dir
from .bible import BibleService
from .books import EXPORT_PARTS, BookService
from .db import Database
from .errors import KinderboekError
from .filestore import FileStore
from .images import ImageService
from .projects import ProjectService
from .prompts import PromptService
from .reviews import ReviewService
from .scenes import SceneService
from .snapshots import SnapshotService

#: STRICT-tabellen bestaan sinds 3.37, ingebouwde JSON-functies sinds 3.38.
MIN_SQLITE_VERSION = (3, 38, 0)

DATABASE_FILENAME = "kinderboek.db"


@dataclass(frozen=True)
class SystemInfo:
    data_dir: Path
    database_path: Path
    database_bytes: int
    schema_version: int
    sqlite_version: str
    project_count: int
    image_count: int


class SettingsService:
    """Kleine voorkeuren van de applicatie zelf, bijvoorbeeld de laatst gebruikte naam."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, key: str, default: str = "") -> str:
        with self._db.read() as conn:
            row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else default

    def set(self, key: str, value: str) -> None:
        with self._db.write() as conn:
            conn.execute(
                "INSERT INTO app_settings (key, value) VALUES (?, ?)"
                " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                (key, str(value)),
            )


class Backend:
    """Toegang tot alle gegevens en bewerkingen van het systeem, gebonden aan één datamap."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        if sqlite3.sqlite_version_info < MIN_SQLITE_VERSION:
            needed = ".".join(str(part) for part in MIN_SQLITE_VERSION)
            raise KinderboekError(
                f"SQLite {needed} of nieuwer is nodig; deze Python-installatie heeft {sqlite3.sqlite_version}."
            )
        self.data_dir = Path(data_dir) if data_dir is not None else default_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.db = Database(self.data_dir / DATABASE_FILENAME)
        self.db.migrate()
        self.files = FileStore(self.data_dir)

        self.projects = ProjectService(self.db)
        self.bible = BibleService(self.db)
        self.scenes = SceneService(self.db)
        self.prompts = PromptService(self.db)
        self.images = ImageService(self.db, self.files)
        self.reviews = ReviewService(self.db)
        self.snapshots = SnapshotService(self.db)
        self.books = BookService(self.db, self.files)
        self.settings = SettingsService(self.db)

    # ------------------------------------------------------------------ beheer

    def info(self) -> SystemInfo:
        with self.db.read() as conn:
            project_count = int(conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0])
            image_count = int(conn.execute("SELECT COUNT(*) FROM images").fetchone()[0])
        return SystemInfo(
            data_dir=self.data_dir,
            database_path=self.db.path,
            database_bytes=self.db.path.stat().st_size if self.db.path.is_file() else 0,
            schema_version=self.db.schema_version(),
            sqlite_version=sqlite3.sqlite_version,
            project_count=project_count,
            image_count=image_count,
        )

    def backup_database(self) -> Path:
        """Maak een kopie van de database in ``<datamap>/backups/``.

        De afbeeldingen zelf zitten daar niet in: die zijn onveranderlijk en staan in
        ``<datamap>/files/``. Kopieer voor een volledige back-up ook die map.
        """
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        return self.db.backup(self.data_dir / "backups" / f"kinderboek-{stamp}.db")

    def check_integrity(self) -> list[str]:
        """Controleer database én bestanden. Een lege lijst betekent: alles in orde."""
        problems = self.db.integrity_problems()
        for image, problem in self.images.file_problems():
            description = "ontbreekt" if problem == "missing" else "is beschadigd (hash klopt niet)"
            problems.append(f"Bestand van afbeelding #{image.id} {description}.")
        for export, part, problem in self.books.export_file_problems():
            description = "ontbreekt" if problem == "missing" else "is beschadigd (hash klopt niet)"
            problems.append(f"PDF-bestand ({EXPORT_PARTS[part].lower()}) van export #{export.id} {description}.")
        return problems
