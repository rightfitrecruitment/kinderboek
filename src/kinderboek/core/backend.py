"""De centrale backend: één object dat alle onderdelen van de kern samenbrengt.

Iedere interface maakt precies één ``Backend`` aan en roept daarop de services aan:

    backend = Backend()                       # opent (of maakt) de datamap
    project = backend.projects.create("Mila en de verdwenen ster")
    backend.bible.create_entity(project.id, "character", "Mila", {"hair": "bruine krullen"})

Het Production Lab doet dat nu. Een latere webshop, orchestrator of opdrachtregel-tool doet
precies hetzelfde. Er is dus maar één plek waar productiegegevens worden gelezen en geschreven.

Hier staan ook de back-ups. Een volledige back-up is een map met dezelfde indeling als de datamap:

    <datamap>/backups/kinderboek-20261218-153000/
        manifest.json        de inhoudsopgave: wat erin zit, met van elk bestand de hash
        kinderboek.db        een consistente kopie van de database
        files/ab/abcd….png   elk bestand waar die database naar verwijst: afbeeldingen, PDF's, de
                             bestanden van de merkmasters en de kamerplaten, en de beelden in de
                             antwoorden van aanroepen

``create_backup`` maakt hem, ``verify_backup`` rekent hem na en ``restore_backup`` zet hem terug in
een nieuwe, lege map en bewijst het resultaat door die map als ``Backend`` te openen.

Wat het narekenen bewijst: dat de back-up compleet en onbeschadigd is, gemeten aan zijn eigen
inhoudsopgave. Wat het NIET bewijst: dat de back-up van dit systeem komt en sinds het maken niet is
aangepast. De inhoudsopgave ligt in dezelfde map; wie de database vervangt en de hash in de
inhoudsopgave bijwerkt, krijgt een back-up die hier in orde lijkt. Buiten de back-up wordt niets
vastgelegd. Bewaar back-ups daarom op een plek waar alleen de eigenaar bij kan.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import shutil
import sqlite3
import time
from contextlib import closing, suppress
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from .. import __version__
from ..config import default_data_dir
from .bible import BibleService
from .books import EXPORT_PARTS, BookService
from .db import STRUCTURE_PROBLEM_PREFIX, Database, load_migrations, utc_now
from .errors import KinderboekError, ValidationError
from .filestore import PDF_EXTENSION, FileStore
from .images import ImageService
from .production import ProductionService
from .projects import ProjectService
from .prompts import PromptService
from .reviews import ReviewService
from .scenes import SceneService
from .snapshots import SnapshotService

if TYPE_CHECKING:  # alleen voor de typen; deze modules komen van andere pakketten (ontwerp §4.2)
    from .artifacts import ArtifactService
    from .decisions import DecisionService
    from .improvements import ImprovementService
    from .intake import IntakeService
    from .ledger import LedgerService
    from .qa import QAService
    from .references import ReferenceService
    from .rooms import RoomPlateService

#: STRICT-tabellen bestaan sinds 3.37, ingebouwde JSON-functies sinds 3.38.
MIN_SQLITE_VERSION = (3, 38, 0)

DATABASE_FILENAME = "kinderboek.db"

#: Submap van de datamap waarin back-ups komen te staan.
BACKUP_DIRNAME = "backups"
#: De inhoudsopgave van een volledige back-up.
BACKUP_MANIFEST = "manifest.json"
BACKUP_FORMAT = "kinderboek-backup"
BACKUP_FORMAT_VERSION = 1

#: Zo heet de map van een back-up zolang hij nog wordt gevuld. Pas als alles erin staat krijgt hij
#: zijn definitieve naam; een map zonder dit achtervoegsel is dus altijd een afgemaakte back-up.
_UNFINISHED_SUFFIX = ".bezig"
#: Zo heet een bestand in een back-up zolang het nog wordt gekopieerd en nagerekend.
_PARTIAL_SUFFIX = ".deel"
_CHUNK_BYTES = 1024 * 1024

#: Tijdelijke bestanden van de bestandsopslag (zie ``filestore._write_atomically``). Blijft er een
#: staan, dan is een opslag ooit halverwege afgebroken.
_TEMP_FILE_PATTERN = ".tmp-*.part"
#: Pas na deze tijd noemen we iets "achtergebleven": een bestand dat nú wordt weggeschreven, of een
#: back-up die nú wordt gemaakt, is geen probleem.
_TEMP_FILE_STALE_SECONDS = 60
_UNFINISHED_BACKUP_STALE_SECONDS = 60 * 60

#: Waarom een bestand niet in een back-up zit (sleutel in het manifest -> uitleg in een melding).
_NOT_SAVED_REASONS: dict[str, str] = {
    "missing": "het ontbrak al in de gegevensmap toen de back-up werd gemaakt",
    "corrupt": "het was al beschadigd toen de back-up werd gemaakt (hash klopte niet)",
    "unreadable": "het was niet te lezen toen de back-up werd gemaakt",
}

#: Verwijzingen tussen twee projecten. Sinds migratie 0003 weigert de database ze; rijen van
#: daarvóór blijven staan zoals ze waren en worden door ``check_integrity`` gemeld.
#: Per regel: de melding ({0} = de rij, {1} = waar hij naar wijst) en de query die zulke rijen vindt.
_CROSS_PROJECT_CHECKS: tuple[tuple[str, str], ...] = (
    (
        "Scèneversie {0} noemt Story Bible-onderdeel {1} van een ander project.",
        "SELECT l.scene_version_id, l.entity_id FROM scene_version_entities AS l"
        " JOIN scene_versions AS v ON v.id = l.scene_version_id"
        " JOIN scenes AS s ON s.id = v.scene_id"
        " JOIN bible_entities AS e ON e.id = l.entity_id"
        " WHERE s.project_id <> e.project_id ORDER BY 1, 2",
    ),
    (
        "Prompt {0} hoort bij scène {1} van een ander project.",
        "SELECT p.id, p.scene_id FROM prompts AS p JOIN scenes AS s ON s.id = p.scene_id"
        " WHERE s.project_id <> p.project_id ORDER BY 1",
    ),
    (
        "Promptversie {0} bouwt voort op promptversie {1} van een ander project.",
        "SELECT v.id, v.based_on_version_id FROM prompt_versions AS v"
        " JOIN prompts AS p ON p.id = v.prompt_id"
        " JOIN prompt_versions AS b ON b.id = v.based_on_version_id"
        " JOIN prompts AS bp ON bp.id = b.prompt_id"
        " WHERE p.project_id <> bp.project_id ORDER BY 1",
    ),
    (
        "Afbeelding #{0} hoort bij scène {1} van een ander project.",
        "SELECT i.id, i.scene_id FROM images AS i JOIN scenes AS s ON s.id = i.scene_id"
        " WHERE s.project_id <> i.project_id ORDER BY 1",
    ),
    (
        "Afbeelding #{0} verwijst naar scèneversie {1}, maar die hoort bij een andere scène.",
        "SELECT i.id, i.scene_version_id FROM images AS i JOIN scene_versions AS v ON v.id = i.scene_version_id"
        " WHERE v.scene_id <> i.scene_id ORDER BY 1",
    ),
    (
        "Afbeelding #{0} verwijst naar promptversie {1} van een ander project.",
        "SELECT i.id, i.prompt_version_id FROM images AS i"
        " JOIN prompt_versions AS v ON v.id = i.prompt_version_id"
        " JOIN prompts AS p ON p.id = v.prompt_id"
        " WHERE p.project_id <> i.project_id ORDER BY 1",
    ),
    (
        "Afbeelding #{0} is gekoppeld aan Story Bible-onderdeel {1} van een ander project.",
        "SELECT l.image_id, l.entity_id FROM image_entities AS l"
        " JOIN images AS i ON i.id = l.image_id"
        " JOIN bible_entities AS e ON e.id = l.entity_id"
        " WHERE i.project_id <> e.project_id ORDER BY 1, 2",
    ),
    (
        "Fout {0} verwijst naar beoordeling {1}, maar die gaat over een ander beeld.",
        "SELECT f.id, f.review_id FROM issues AS f JOIN reviews AS r ON r.id = f.review_id"
        " WHERE r.image_id <> f.image_id ORDER BY 1",
    ),
    (
        "Fout {0} verwijst naar Story Bible-onderdeel {1} van een ander project.",
        "SELECT f.id, f.entity_id FROM issues AS f"
        " JOIN images AS i ON i.id = f.image_id"
        " JOIN bible_entities AS e ON e.id = f.entity_id"
        " WHERE e.project_id <> i.project_id ORDER BY 1",
    ),
    (
        "Fout {0} vergelijkt met afbeelding #{1} van een ander project.",
        "SELECT f.id, f.compared_image_id FROM issues AS f"
        " JOIN images AS i ON i.id = f.image_id"
        " JOIN images AS c ON c.id = f.compared_image_id"
        " WHERE c.project_id <> i.project_id ORDER BY 1",
    ),
    (
        "Fout {0} is opgelost in afbeelding #{1} van een ander project.",
        "SELECT f.id, f.resolved_in_image_id FROM issues AS f"
        " JOIN images AS i ON i.id = f.image_id"
        " JOIN images AS r ON r.id = f.resolved_in_image_id"
        " WHERE r.project_id <> i.project_id ORDER BY 1",
    ),
    (
        "Export #{0} verwijst naar opmaakversie {1} van een ander project.",
        "SELECT x.id, x.layout_version_id FROM book_exports AS x"
        " JOIN book_layout_versions AS l ON l.id = x.layout_version_id"
        " WHERE l.project_id <> x.project_id ORDER BY 1",
    ),
)

#: Dezelfde controle voor de tabellen van de productie-engine (migratie 0006): per voorwaarde van een
#: trigger ``*_same_project`` (deel 7 van 0006) één regel, plus de reserve van een aanroep. Een scope
#: (``scene:12``, ``image:7``, ``review:3``) is tekst en heeft geen vreemde sleutel; daar telt ook een doel
#: dat niet bestaat. ``check_integrity`` loopt deze lijst direct na ``_CROSS_PROJECT_CHECKS`` door.
_PRODUCTION_CROSS_PROJECT_CHECKS: tuple[tuple[str, str], ...] = (
    (
        "Productie {0} hoort bij inzending {1} van een ander project.",
        "SELECT j.id, j.submission_id FROM production_jobs AS j"
        " JOIN intake_submissions AS s ON s.id = j.submission_id"
        " WHERE s.project_id <> j.project_id ORDER BY 1",
    ),
    (
        "Productie {0} vervangt productie {1} van een ander project.",
        "SELECT j.id, j.supersedes_job_id FROM production_jobs AS j"
        " JOIN production_jobs AS o ON o.id = j.supersedes_job_id"
        " WHERE o.project_id <> j.project_id ORDER BY 1",
    ),
    (
        "Stap {0} hoort bij productie {1} van een ander project.",
        "SELECT s.id, s.job_id FROM production_steps AS s JOIN production_jobs AS j ON j.id = s.job_id"
        " WHERE j.project_id <> s.project_id ORDER BY 1",
    ),
    (
        "Stap {0} gaat over scène {1}, die niet bestaat of bij een ander project hoort.",
        "SELECT s.id, CAST(substr(s.scope, 7) AS INTEGER) FROM production_steps AS s"
        " LEFT JOIN scenes AS c ON c.id = CAST(substr(s.scope, 7) AS INTEGER)"
        " WHERE s.scope GLOB 'scene:*' AND c.project_id IS NOT s.project_id ORDER BY 1",
    ),
    (
        "Stap {0} gaat over beoordeling {1}, die niet bestaat of bij een ander project hoort.",
        "SELECT s.id, CAST(substr(s.scope, 8) AS INTEGER) FROM production_steps AS s"
        " LEFT JOIN book_reviews AS r ON r.id = CAST(substr(s.scope, 8) AS INTEGER)"
        " WHERE s.scope GLOB 'review:*' AND r.project_id IS NOT s.project_id ORDER BY 1",
    ),
    (
        "Uitvoering {0} hoort bij stap {1} van een andere productie of een ander project.",
        "SELECT r.id, r.step_id FROM step_runs AS r JOIN production_steps AS s ON s.id = r.step_id"
        " WHERE s.job_id <> r.job_id OR s.project_id <> r.project_id ORDER BY 1",
    ),
    (
        "Uitvoering {0} gebruikt instellingenversie {1} van een andere productie.",
        "SELECT r.id, r.job_config_id FROM step_runs AS r JOIN production_job_configs AS c ON c.id = r.job_config_id"
        " WHERE c.job_id <> r.job_id ORDER BY 1",
    ),
    (
        "Aanroep #{0} hoort bij productie {1} van een ander project.",
        "SELECT c.id, c.job_id FROM provider_calls AS c JOIN production_jobs AS j ON j.id = c.job_id"
        " WHERE j.project_id <> c.project_id ORDER BY 1",
    ),
    (
        "Aanroep #{0} hoort bij uitvoering {1} van een andere productie.",
        "SELECT c.id, c.step_run_id FROM provider_calls AS c JOIN step_runs AS r ON r.id = c.step_run_id"
        " WHERE r.job_id <> c.job_id ORDER BY 1",
    ),
    (
        "Aanroep #{0} gebruikt instellingenversie {1} van een andere productie.",
        "SELECT c.id, c.job_config_id FROM provider_calls AS c"
        " JOIN production_job_configs AS v ON v.id = c.job_config_id"
        " WHERE v.job_id <> c.job_id ORDER BY 1",
    ),
    (
        "Aanroep #{0} is de reserve van aanroep #{1} van een andere productie of een ander project.",
        "SELECT c.id, c.fallback_of_call_id FROM provider_calls AS c"
        " JOIN provider_calls AS f ON f.id = c.fallback_of_call_id"
        " WHERE f.project_id <> c.project_id OR f.job_id <> c.job_id ORDER BY 1",
    ),
    (
        "Document {0} komt uit uitvoering {1} van een ander project.",
        "SELECT a.id, a.step_run_id FROM artifacts AS a JOIN step_runs AS r ON r.id = a.step_run_id"
        " WHERE r.project_id <> a.project_id ORDER BY 1",
    ),
    (
        "Document {0} hoort bij productie {1} van een ander project.",
        "SELECT a.id, a.job_id FROM artifacts AS a JOIN production_jobs AS j ON j.id = a.job_id"
        " WHERE j.project_id <> a.project_id ORDER BY 1",
    ),
    (
        # Ook als het document geen productie noemt: een document uit een uitvoering hoort bij haar productie.
        "Document {0} komt uit uitvoering {1}, die niet bij de productie van dit document hoort.",
        "SELECT a.id, a.step_run_id FROM artifacts AS a JOIN step_runs AS r ON r.id = a.step_run_id"
        " WHERE r.project_id = a.project_id AND r.job_id IS NOT a.job_id ORDER BY 1",
    ),
    (
        "Document {0} gaat over scène {1}, die niet bestaat of bij een ander project hoort.",
        "SELECT a.id, CAST(substr(a.scope, 7) AS INTEGER) FROM artifacts AS a"
        " LEFT JOIN scenes AS c ON c.id = CAST(substr(a.scope, 7) AS INTEGER)"
        " WHERE a.scope GLOB 'scene:*' AND c.project_id IS NOT a.project_id ORDER BY 1",
    ),
    (
        "Document {0} gaat over afbeelding #{1}, die niet bestaat of bij een ander project hoort.",
        "SELECT a.id, CAST(substr(a.scope, 7) AS INTEGER) FROM artifacts AS a"
        " LEFT JOIN images AS i ON i.id = CAST(substr(a.scope, 7) AS INTEGER)"
        " WHERE a.scope GLOB 'image:*' AND i.project_id IS NOT a.project_id ORDER BY 1",
    ),
    (
        "Document {0} gaat over beoordeling {1}, die niet bestaat of bij een ander project hoort.",
        "SELECT a.id, CAST(substr(a.scope, 8) AS INTEGER) FROM artifacts AS a"
        " LEFT JOIN book_reviews AS r ON r.id = CAST(substr(a.scope, 8) AS INTEGER)"
        " WHERE a.scope GLOB 'review:*' AND r.project_id IS NOT a.project_id ORDER BY 1",
    ),
    (
        "QA-uitkomst {0} komt uit uitvoering {1} van een ander project.",
        "SELECT q.id, q.step_run_id FROM qa_results AS q JOIN step_runs AS r ON r.id = q.step_run_id"
        " WHERE r.project_id <> q.project_id ORDER BY 1",
    ),
    (
        "QA-uitkomst {0} verwijst naar aanroep #{1} van een ander project.",
        "SELECT q.id, q.provider_call_id FROM qa_results AS q JOIN provider_calls AS c ON c.id = q.provider_call_id"
        " WHERE c.project_id <> q.project_id ORDER BY 1",
    ),
    (
        "QA-uitkomst {0} gaat over afbeelding #{1} van een ander project.",
        "SELECT q.id, q.image_id FROM qa_results AS q JOIN images AS i ON i.id = q.image_id"
        " WHERE i.project_id <> q.project_id ORDER BY 1",
    ),
    (
        "QA-uitkomst {0} gaat over scène {1} van een ander project.",
        "SELECT q.id, q.scene_id FROM qa_results AS q JOIN scenes AS s ON s.id = q.scene_id"
        " WHERE s.project_id <> q.project_id ORDER BY 1",
    ),
    (
        "QA-uitkomst {0} verwijst naar document {1} van een ander project.",
        "SELECT q.id, q.artifact_id FROM qa_results AS q JOIN artifacts AS a ON a.id = q.artifact_id"
        " WHERE a.project_id <> q.project_id ORDER BY 1",
    ),
    (
        "QA-uitkomst {0} verwijst naar fout {1}, maar die gaat over een ander beeld.",
        "SELECT q.id, q.issue_id FROM qa_results AS q JOIN issues AS f ON f.id = q.issue_id"
        " WHERE f.image_id IS NOT q.image_id ORDER BY 1",
    ),
    (
        "QA-oordeel {0} gaat over QA-uitkomst {1} van een ander project.",
        "SELECT l.id, l.qa_result_id FROM qa_labels AS l JOIN qa_results AS q ON q.id = l.qa_result_id"
        " WHERE q.project_id <> l.project_id ORDER BY 1",
    ),
    (
        "QA-oordeel {0} gaat over afbeelding #{1} van een ander project.",
        "SELECT l.id, l.image_id FROM qa_labels AS l JOIN images AS i ON i.id = l.image_id"
        " WHERE i.project_id <> l.project_id ORDER BY 1",
    ),
    (
        "QA-oordeel {0} gaat over scène {1} van een ander project.",
        "SELECT l.id, l.scene_id FROM qa_labels AS l JOIN scenes AS s ON s.id = l.scene_id"
        " WHERE s.project_id <> l.project_id ORDER BY 1",
    ),
    (
        "QA-oordeel {0} gaat over fout {1} van een ander project.",
        "SELECT l.id, l.issue_id FROM qa_labels AS l JOIN issues AS f ON f.id = l.issue_id"
        " JOIN images AS i ON i.id = f.image_id WHERE i.project_id <> l.project_id ORDER BY 1",
    ),
    (
        "Beoordeling van het boek {0} hoort bij productie {1} van een ander project.",
        "SELECT r.id, r.job_id FROM book_reviews AS r JOIN production_jobs AS j ON j.id = r.job_id"
        " WHERE j.project_id <> r.project_id ORDER BY 1",
    ),
    (
        "Projectreferentie {0} gebruikt afbeelding #{1} van een ander project.",
        "SELECT p.id, p.image_id FROM project_references AS p JOIN images AS i ON i.id = p.image_id"
        " WHERE i.project_id <> p.project_id ORDER BY 1",
    ),
    (
        "Projectreferentie {0} hoort bij Story Bible-onderdeel {1} van een ander project.",
        "SELECT p.id, p.entity_id FROM project_references AS p JOIN bible_entities AS e ON e.id = p.entity_id"
        " WHERE e.project_id <> p.project_id ORDER BY 1",
    ),
    (
        "Verbeterkandidaat {0} komt uit beoordeling van het boek {1} van een ander project.",
        "SELECT c.id, c.book_review_id FROM improvement_candidates AS c"
        " JOIN book_reviews AS r ON r.id = c.book_review_id"
        " WHERE r.project_id <> c.project_id ORDER BY 1",
    ),
)

#: Dezelfde controle voor de opmaak van een boek. Dat is een JSON-document, en daar is één query
#: niet genoeg: staat een sleutel twee keer in het document, dan leest SQLite (``json_extract``) de
#: eerste en Python (``json.loads``) de laatste. ``_layout_references`` bekijkt ze daarom allemaal.
#: Per regel: de tabel waar de verwijzing naar wijst en de melding ({0} = de opmaakversie, {1} = het doel).
_LAYOUT_CHECKS: dict[str, tuple[str, str]] = {
    "cover": ("images", "Opmaakversie {0} gebruikt afbeelding #{1} van een ander project als omslagbeeld."),
    "scenes": ("scenes", "Opmaakversie {0} noemt scène {1} van een ander project."),
}

#: Wat er met een bestand aan de hand kan zijn (zie ``Backend._file_problems``).
_FILE_PROBLEMS: dict[str, str] = {
    "missing": " ontbreekt",
    "corrupt": " is beschadigd (hash klopt niet)",
    "unreadable": " is niet te lezen",
    "invalid": ": de database bevat een ongeldige bestandsverwijzing",
}


@dataclass(frozen=True)
class SystemInfo:
    data_dir: Path
    database_path: Path
    database_bytes: int
    schema_version: int
    sqlite_version: str
    project_count: int
    image_count: int


@dataclass(frozen=True)
class BackupReport:
    """Wat een volledige back-up heeft opgeleverd, inclusief de uitkomst van de controle erna."""

    path: Path  # de map van de back-up
    created_at: str
    schema_version: int
    database_bytes: int
    file_count: int  # afbeeldingen en PDF-bestanden die in de back-up zitten
    file_bytes: int
    row_counts: dict[str, int]  # aantal rijen per tabel in de gekopieerde database
    problems: tuple[str, ...]  # wat ``verify_backup`` meldt; leeg = volledig en nagerekend

    @property
    def ok(self) -> bool:
        return not self.problems


@dataclass(frozen=True)
class RestoreReport:
    """Wat het terugzetten van een back-up heeft opgeleverd."""

    data_dir: Path  # de nieuwe datamap: het volledige, echte pad (zonder ".." of snelkoppelingen)
    schema_version: int
    file_count: int  # teruggezette afbeeldingen en PDF-bestanden
    file_bytes: int
    backup_problems: tuple[str, ...]  # wat er aan de back-up zelf mankeerde
    problems: tuple[str, ...]  # wat ``check_integrity`` op de teruggezette gegevens meldt

    @property
    def ok(self) -> bool:
        return not self.backup_problems and not self.problems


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
        self.production = ProductionService(self.db)

    # ------------------------------------------- services van de productie-engine (lui)
    #
    # De services hieronder komen van andere pakketten (ontwerp §4.2 en §9.2). Ze worden pas geladen als
    # iemand ze gebruikt; zolang hun module er niet is, geeft gebruik een ImportError. Zo is de backend te
    # bouwen en te testen zonder hen, en blijft het één ``Backend`` voor elke interface.

    @functools.cached_property
    def artifacts(self) -> ArtifactService:
        """De documenten van de keten (``core/artifacts.py``, pakket CTX)."""
        from .artifacts import ArtifactService

        return ArtifactService(self.db)

    @functools.cached_property
    def ledger(self) -> LedgerService:
        """Het grootboek van aanroepen van externe diensten (``core/ledger.py``, pakket EF)."""
        from .ledger import LedgerService

        return LedgerService(self.db, self.files)

    @functools.cached_property
    def decisions(self) -> DecisionService:
        """Besluiten van een mens over een productie (``core/decisions.py``, pakket O1)."""
        from .decisions import DecisionService

        return DecisionService(self.db)

    @functools.cached_property
    def improvements(self) -> ImprovementService:
        """Verbeterkandidaten uit feedback (``core/improvements.py``, pakket E-FB)."""
        from .improvements import ImprovementService

        return ImprovementService(self.db)

    @functools.cached_property
    def intake(self) -> IntakeService:
        """Inzendingen en hun intakeversies (``core/intake.py``, pakket C2)."""
        from .intake import IntakeService

        return IntakeService(self.db)

    @functools.cached_property
    def references(self) -> ReferenceService:
        """Merkmasters en projectreferenties (``core/references.py``, pakket C2)."""
        from .references import ReferenceService

        return ReferenceService(self.db, self.files)

    @functools.cached_property
    def rooms(self) -> RoomPlateService:
        """De kamerplaten: de vaste kamers waarin elk boek speelt (``core/rooms.py``, pakket V2-KERN)."""
        from .rooms import RoomPlateService

        return RoomPlateService(self.db, self.files)

    @functools.cached_property
    def qa(self) -> QAService:
        """Uitkomsten van controles en de oordelen van een mens erover (``core/qa.py``, pakket C2)."""
        from .qa import QAService

        return QAService(self.db)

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

    # ----------------------------------------------------------------- back-up

    def backup_database(self) -> Path:
        """Maak een kopie van alléén de database in ``<datamap>/backups/`` (één ``.db``-bestand).

        De afbeeldingen en PDF-bestanden (en de bestanden van de merkmasters, de kamerplaten en de
        antwoorden van aanroepen) zitten daar niet in. Voor een back-up waarmee alles terug te zetten
        is: gebruik ``create_backup``.

        Net als ``create_backup`` bewust zonder logregel: een back-up verandert niets aan de gegevens
        (besluit van de eigenaar).
        """
        backups = self.data_dir / BACKUP_DIRNAME
        for name in _backup_names(datetime.now().strftime("%Y%m%d-%H%M%S")):
            target = backups / f"{name}.db"
            if not target.exists():  # twee back-ups in dezelfde seconde krijgen elk een eigen naam
                return self.db.backup(target)
        raise KinderboekError("Er kon geen vrije naam voor de back-up worden gevonden.")

    def create_backup(self) -> BackupReport:
        """Maak een volledige back-up: de database én elk bestand waar die database naar verwijst.

        De back-up komt in een nieuwe map onder ``<datamap>/backups/``. "Elk bestand" is: elke
        afbeelding, elk PDF-bestand van een export, het bestand van elke merkmaster en elke kamerplaat,
        en het beeld in het antwoord van een aanroep (``_referenced_files``). Elk bestand wordt tijdens
        het kopiëren nagerekend (SHA-256). Een bestand dat ontbreekt of beschadigd is, wordt níet
        gekopieerd maar gemeld: de back-up is dan onvolledig en het rapport zegt precies wat er mist.
        Na afloop wordt de hele back-up nagerekend met ``verify_backup``; de uitkomst staat in
        ``BackupReport.problems`` (leeg = volledig en in orde).

        Een back-up wijzigt niets aan de gegevens en komt daarom niet in het logboek; de
        inhoudsopgave in de back-up zelf (``manifest.json``) is de vastlegging. Dat is een bewuste
        uitzondering op "elke bewerking krijgt een logregel": een logregel schrijven vraagt het
        schrijfslot van de database. Een back-up moet ook lukken terwijl een andere bewerking dat slot
        vasthoudt; met een logregel zou hij dan wachten en na de wachttijd mislukken
        (tests/test_integrity_db.py legt dit vast). Dat blijft zo nu ook het grootboek, de merkmasters en
        de kamerplaten erin zitten: geen logregel, ook niet in het project van een aanroep (besluit van
        de eigenaar).
        """
        work, final = _reserve_backup_dir(self.data_dir / BACKUP_DIRNAME, datetime.now().strftime("%Y%m%d-%H%M%S"))
        try:
            self._fill_backup(work)
            work.rename(final)
        except (OSError, sqlite3.Error) as exc:
            shutil.rmtree(work, ignore_errors=True)
            raise KinderboekError(f"De back-up is niet gelukt ({exc}). Er is geen back-up bewaard.") from exc
        except BaseException:
            shutil.rmtree(work, ignore_errors=True)
            raise
        inspection = _inspect_backup(final)
        manifest = inspection.manifest or {}
        return BackupReport(
            path=final,
            created_at=str(manifest.get("created_at", "")),
            schema_version=int(manifest.get("schema_version", 0)),
            database_bytes=int(manifest.get("database", {}).get("bytes", 0)),
            file_count=int(manifest.get("file_count", 0)),
            file_bytes=int(manifest.get("file_bytes", 0)),
            row_counts=dict(manifest.get("row_counts", {})),
            problems=tuple(inspection.problems),
        )

    def _fill_backup(self, work: Path) -> None:
        """Vul de werkmap: eerst de database, dan de bestanden die díe kopie nodig heeft, dan het manifest."""
        created_at = utc_now()
        copy = Database(self.db.standalone_copy(work / DATABASE_FILENAME))
        with closing(copy.connect_readonly()) as conn:
            schema_version, row_counts = _describe_database(conn)
            wanted = _referenced_files(conn)

        store = FileStore(work)  # een back-up heeft dezelfde indeling als de datamap
        files: list[dict] = []
        not_saved: list[dict] = []
        for (sha256, ext), used_by in sorted(wanted.items()):
            try:
                source, target = self.files.path(sha256, ext), store.path(sha256, ext)
            except ValidationError:
                not_saved.append({"sha256": sha256, "ext": ext, "reason": "invalid", "used_by": used_by})
                continue
            relative = target.relative_to(work).as_posix()
            state, size = _copy_verified(source, target, sha256)
            if state == "ok":
                files.append({"path": relative, "sha256": sha256, "bytes": size})
            else:
                not_saved.append({"path": relative, "sha256": sha256, "reason": state, "used_by": used_by})

        database_sha256, database_bytes = _hash_file(copy.path)
        manifest = {
            "format": BACKUP_FORMAT,
            "format_version": BACKUP_FORMAT_VERSION,
            "created_at": created_at,
            "software_version": __version__,
            "sqlite_version": sqlite3.sqlite_version,
            "schema_version": schema_version,
            "database": {"path": DATABASE_FILENAME, "sha256": database_sha256, "bytes": database_bytes},
            "row_counts": row_counts,
            "file_count": len(files),
            "file_bytes": sum(entry["bytes"] for entry in files),
            "files": files,
            "not_saved": not_saved,
        }
        _write_durably(work / BACKUP_MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))

    @staticmethod
    def verify_backup(path: Path | str) -> list[str]:
        """Reken een volledige back-up na. Een lege lijst betekent: compleet en terug te zetten.

        De back-up wordt alleen gelezen, er verandert niets aan. Gecontroleerd wordt: dat de database
        nog precies de kopie van toen is (hash), dat SQLite hem in orde vindt (``integrity_check`` en
        ``foreign_key_check``), dat elk bestand waar de database naar verwijst aanwezig is met de
        juiste hash, en dat de inhoudsopgave klopt met wat er werkelijk staat.

        Ook het schema van de database wordt vergeleken met de migraties: een back-up van een
        database waarin een trigger ontbreekt of is veranderd, zet een database zonder die bewaking
        terug. Dat wordt gemeld; het houdt het terugzetten niet tegen.

        Wat dit NIET bewijst: dat de back-up van dit systeem komt en sinds het maken onaangeroerd
        is. De inhoudsopgave ligt in dezelfde map als de database. Wie de database vervangt en de
        hash in de inhoudsopgave bijwerkt, krijgt een back-up die hier in orde lijkt.

        Dit werkt ook zonder open datamap: ``Backend.verify_backup(map)``.
        """
        return list(_inspect_backup(Path(path)).problems)

    @staticmethod
    def restore_backup(path: Path | str, target_dir: Path | str) -> RestoreReport:
        """Zet een volledige back-up terug in een NIEUWE, lege map en bewijs dat het resultaat werkt.

        Er wordt nooit over bestaande gegevens heen gezet. Daarvoor gelden vier regels, en ze gaan
        over het ECHTE pad van ``target_dir`` (eerst wordt ``..`` weggewerkt en worden snelkoppelingen
        gevolgd; een pad als ``bestaat-niet/../data`` is gewoon ``data``):

        * de map bestaat nog niet, of is helemaal leeg;
        * de map ligt niet in de back-up zelf en niet in een map waar al een database staat (een
          gegevensmap in gebruik of een andere back-up);
        * een bestand dat er al staat wordt nooit overschreven, ook niet als het er pas tijdens het
          terugzetten bij komt;
        * mislukt het onderweg, dan wordt alleen weggehaald wat deze aanroep zelf heeft aangemaakt.

        Is de database in de back-up beschadigd of gewijzigd, dan wordt er niets teruggezet. Een
        beschadigd of ontbrekend los bestand houdt het terugzetten niet tegen: het wordt
        overgeslagen en gemeld.

        Het bewijs: de nieuwe map wordt geopend als ``Backend`` en ``check_integrity()`` wordt
        gedraaid; wat die meldt staat in ``RestoreReport.problems``. Lukt zelfs dat openen niet, dan
        staat dát daar: de bestanden zijn dan wel teruggezet.

        Dit werkt ook zonder open datamap: ``Backend.restore_backup(map, nieuwe_map)``.
        """
        return _restore_backup(Path(path), Path(target_dir))

    # ---------------------------------------------------------------- controle

    def check_integrity(self) -> list[str]:
        """Controleer database, bewaking én bestanden. Een lege lijst betekent: alles in orde.

        Vijf dingen, in deze volgorde: wat SQLite zelf van het bestand vindt; of het schema (met alle
        triggers die de geschiedenis bewaken) nog precies is wat de migraties opbouwen; of elk
        bestand er nog is en klopt met zijn hash; of er rijen naar een ander project wijzen; en of
        er resten van een afgebroken opslag of back-up liggen.

        Niet te zien: wat een verbinding heeft gedaan die de bewaking voor zichzelf omzeilde (triggers
        uit, eigen tijdelijke triggers, een eigen authorizer, schrijven met BLOB I/O; zie de kop van
        migratie 0003). Dat laat geen spoor na.
        """
        problems = self.db.integrity_problems()
        problems.extend(self.db.schema_problems())
        problems.extend(self._file_problems())
        problems.extend(self._cross_project_problems())
        problems.extend(self._leftover_problems())
        return problems

    def _file_problems(self) -> list[str]:
        """Van elk beeld, elke export, elke merkmaster, elke kamerplaat en elk antwoord van een aanroep met
        een bestand: is het bestand er nog, en is het nog precies dat bestand?

        Elke rij wordt apart bekeken. Een rij met een verwijzing die geen geldige hash is (dat kan
        alleen als iets buiten de services om in de database schreef) wordt gemeld en houdt de rest
        van de controle niet tegen.
        """
        with self.db.read() as conn:
            images = conn.execute("SELECT id, sha256, file_ext FROM images ORDER BY id").fetchall()
            exports = conn.execute("SELECT id, interior_sha256, cover_sha256 FROM book_exports ORDER BY id").fetchall()
            tables = _table_names(conn)  # een oudere datamap (van vóór 0006 of 0007) heeft deze tabellen niet
            masters = (
                conn.execute("SELECT id, sha256, file_ext FROM brand_masters ORDER BY id").fetchall()
                if "brand_masters" in tables
                else []
            )
            plates = (
                conn.execute("SELECT id, sha256, file_ext FROM room_plates ORDER BY id").fetchall()
                if "room_plates" in tables
                else []
            )
            responses = (
                conn.execute(
                    "SELECT id, response_sha256, response_ext FROM provider_calls"
                    " WHERE response_sha256 IS NOT NULL OR response_ext IS NOT NULL ORDER BY id"
                ).fetchall()
                if "provider_calls" in tables
                else []
            )
        checked: dict[tuple[str, str], str] = {}

        def state_of(sha256: object, ext: object) -> str:
            if not isinstance(sha256, str) or not isinstance(ext, str):
                return "invalid"  # alleen mogelijk buiten de services om (bijvoorbeeld een hash zonder extensie)
            if (sha256, ext) not in checked:  # hetzelfde bestand hoeft maar één keer te worden nagerekend
                try:
                    checked[sha256, ext] = self.files.check(sha256, ext)
                except ValidationError:
                    checked[sha256, ext] = "invalid"
                except OSError:
                    checked[sha256, ext] = "unreadable"
            return checked[sha256, ext]

        problems: list[str] = []
        for row in images:
            state = state_of(row["sha256"], row["file_ext"])
            if state != "ok":
                problems.append(f"Bestand van afbeelding #{row['id']}{_FILE_PROBLEMS[state]}.")
        for row in exports:
            for part, sha256 in (("interior", row["interior_sha256"]), ("cover", row["cover_sha256"])):
                state = state_of(sha256, PDF_EXTENSION)
                if state != "ok":
                    what = f"PDF-bestand ({EXPORT_PARTS[part].lower()}) van export #{row['id']}"
                    problems.append(f"{what}{_FILE_PROBLEMS[state]}.")
        for row in masters:
            state = state_of(row["sha256"], row["file_ext"])
            if state != "ok":
                problems.append(f"Bestand van merkmaster #{row['id']}{_FILE_PROBLEMS[state]}.")
        for row in plates:
            state = state_of(row["sha256"], row["file_ext"])
            if state != "ok":
                problems.append(f"Bestand van kamerplaat #{row['id']}{_FILE_PROBLEMS[state]}.")
        for row in responses:
            state = state_of(row["response_sha256"], row["response_ext"])
            if state != "ok":
                problems.append(f"Bestand van het antwoord van aanroep #{row['id']}{_FILE_PROBLEMS[state]}.")
        return problems

    def _cross_project_problems(self) -> list[str]:
        """Rijen die naar iets van een ander project wijzen.

        Sinds migratie 0003 weigert de database ze. Ze kunnen er nog staan in gegevens van daarvóór,
        of zijn erin gekomen terwijl de bewaking uit stond.
        """
        problems: list[str] = []
        with self.db.read() as conn:
            checks = _CROSS_PROJECT_CHECKS
            if "production_jobs" in _table_names(conn):  # migratie 0006 maakt al haar tabellen tegelijk
                checks += _PRODUCTION_CROSS_PROJECT_CHECKS
            for message, query in checks:
                problems.extend(message.format(row[0], row[1]) for row in conn.execute(query))
            problems.extend(_layout_problems(conn))
        return problems

    def _leftover_problems(self) -> list[str]:
        """Resten van een afgebroken opslag of back-up. Ze horen nergens bij en mogen weg."""
        problems: list[str] = []
        now = time.time()

        def is_stale(path: Path, seconds: int) -> bool:
            try:
                return now - path.stat().st_mtime > seconds
            except OSError:
                return False  # net verdwenen: dan was het dus geen achterblijver

        if self.files.files_dir.is_dir():
            for path in sorted(self.files.files_dir.rglob(_TEMP_FILE_PATTERN)):
                if path.is_file() and is_stale(path, _TEMP_FILE_STALE_SECONDS):
                    relative = path.relative_to(self.data_dir).as_posix()
                    problems.append(
                        f"Achtergebleven tijdelijk bestand in de bestandsopslag: {relative}."
                        " Een opslag is ooit halverwege afgebroken; het bestand hoort nergens bij."
                    )
        backups = self.data_dir / BACKUP_DIRNAME
        if backups.is_dir():
            for path in sorted(backups.glob(f"*{_UNFINISHED_SUFFIX}")):
                if path.is_dir() and is_stale(path, _UNFINISHED_BACKUP_STALE_SECONDS):
                    relative = path.relative_to(self.data_dir).as_posix()
                    problems.append(f"Onafgemaakte back-up: {relative}. Deze map is niet bruikbaar als back-up.")
        return problems


# ----------------------------------------------------------------------------
# Controle: verwijzingen in de opmaak van een boek (een JSON-document)
# ----------------------------------------------------------------------------


class _Members(list):
    """Een JSON-object als lijst van ``(sleutel, waarde)``.

    Python maakt van een JSON-object normaal een ``dict`` en houdt bij een dubbele sleutel alleen de
    laatste over. Als lijst blijft elke keer dat een sleutel voorkomt zichtbaar.
    """


def _layout_references(data: str) -> dict[str, list[object]]:
    """Elk omslagbeeld en elke scène die een opmaakdocument noemt, óók achter een dubbele sleutel.

    Geeft ``{"cover": [...], "scenes": [...]}`` terug: de waarden van ``cover.image_id`` en de
    sleutels van ``scenes``, van elke keer dat die sleutels direct in het document staan. Het lezen
    haalt JSON-escapes uit sleutels weg (``"c\\u006fver"`` is gewoon ``cover``).
    """
    document = json.loads(data, object_pairs_hook=_Members)
    found: dict[str, list[object]] = {"cover": [], "scenes": []}
    if not isinstance(document, _Members):
        return found
    for key, value in document:
        if not isinstance(value, _Members):
            continue
        if key == "cover":
            found["cover"].extend(item for name, item in value if name == "image_id" and item is not None)
        elif key == "scenes":
            found["scenes"].extend(name for name, _item in value)
    return found


def _layout_problems(conn: sqlite3.Connection) -> list[str]:
    """Opmaakversies die een beeld of een scène van een ander project noemen."""
    problems: list[str] = []
    rows = conn.execute("SELECT id, project_id, data FROM book_layout_versions ORDER BY id").fetchall()
    for row in rows:
        try:
            references = _layout_references(row["data"])
        except (ValueError, TypeError, RecursionError):
            problems.append(f"Opmaakversie {row['id']} is niet te lezen: het document is geen geldige JSON.")
            continue
        for part, (table, message) in _LAYOUT_CHECKS.items():
            foreign: set[int] = set()
            for value in references[part]:
                if not isinstance(value, (int, float, str)):
                    continue  # een lijst of object is geen verwijzing
                try:
                    # De database vergelijkt zelf, precies zoals de trigger uit migratie 0003 dat doet
                    # ("2", 2 en 2.0 zijn dan hetzelfde id).
                    target = conn.execute(
                        f"SELECT id FROM {table} WHERE id = ? AND project_id <> ?", (value, row["project_id"])
                    ).fetchone()
                except (OverflowError, sqlite3.Error):
                    continue  # een getal dat niet in de database past, kan nergens naar wijzen
                if target is not None:
                    foreign.add(int(target[0]))
            problems.extend(message.format(row["id"], target_id) for target_id in sorted(foreign))
    return problems


# ----------------------------------------------------------------------------
# Back-up: hulpfuncties (werken op een map, niet op een open Backend)
# ----------------------------------------------------------------------------


@dataclass
class _Inspection:
    """De uitkomst van het narekenen van een back-up."""

    problems: list[str] = field(default_factory=list)
    #: Redenen waarom er niets terug te zetten valt (geen back-up, of de database deugt niet).
    blocking: list[str] = field(default_factory=list)
    manifest: dict | None = None
    #: De schemaversie van de database in de back-up (0 = niet vast te stellen).
    schema_version: int = 0
    #: De bestanden die aanwezig zijn met de juiste hash: (sha256, extensie).
    files: list[tuple[str, str]] = field(default_factory=list)

    def block(self, problem: str) -> None:
        self.problems.append(problem)
        self.blocking.append(problem)


def _backup_names(stamp: str) -> list[str]:
    """Namen voor een back-up van dit moment: eerst zonder volgnummer, daarna -2, -3, ..."""
    return [f"kinderboek-{stamp}"] + [f"kinderboek-{stamp}-{number}" for number in range(2, 1000)]


def _reserve_backup_dir(backups: Path, stamp: str) -> tuple[Path, Path]:
    """Kies een vrije naam voor een nieuwe back-up en maak de werkmap aan.

    Geeft ``(werkmap, definitieve map)`` terug. ``mkdir`` slaagt maar voor één aanvrager tegelijk,
    dus twee back-ups in dezelfde seconde (dubbelklik) krijgen elk hun eigen map.
    """
    backups.mkdir(parents=True, exist_ok=True)
    for name in _backup_names(stamp):
        final, work = backups / name, backups / f"{name}{_UNFINISHED_SUFFIX}"
        if final.exists():
            continue
        try:
            work.mkdir()
        except FileExistsError:
            continue
        if final.exists():  # een ander was in de tussentijd net klaar met precies deze naam
            work.rmdir()
            continue
        return work, final
    raise KinderboekError("Er kon geen vrije naam voor de back-up worden gevonden.")


def _hash_file(path: Path) -> tuple[str, int]:
    """De SHA-256-hash en de grootte van een bestand."""
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK_BYTES), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _write_durably(path: Path, data: bytes) -> None:
    with path.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _copy_verified(source: Path, target: Path, sha256: str, *, keep_existing: bool = False) -> tuple[str, int]:
    """Kopieer één bestand en reken onderweg na of de inhoud bij de hash hoort.

    Geeft ``(toestand, aantal bytes)`` terug. De toestand is ``"ok"``, ``"missing"`` (de bron is er
    niet), ``"unreadable"`` (de bron is niet te lezen) of ``"corrupt"`` (de hash klopt niet). Alleen
    bij ``"ok"`` staat er daarna een bestand op ``target``; een half of fout bestand blijft nooit
    achter. Lukt het *schrijven* niet (schijf vol), dan is dat een gewone ``OSError``: de hele
    back-up of het hele terugzetten is dan mislukt.

    ``keep_existing=True`` is voor terugzetten: staat er op ``target`` (of op de tijdelijke naam
    ernaast) al iets, dan volgt ``FileExistsError`` en blijft wat er stond onaangeroerd.
    """
    try:
        reader = source.open("rb")
    except FileNotFoundError:
        return "missing", 0
    except OSError:
        return "unreadable", 0
    digest = hashlib.sha256()
    size = 0
    state = "ok"
    with reader:
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + _PARTIAL_SUFFIX)
        # "xb" maakt het bestand alleen aan als het er nog niet is. Mislukt dat, dan is er hier nog
        # niets van ons om op te ruimen, en van het bestand van een ander blijven we af.
        writer = partial.open("xb" if keep_existing else "wb")
        try:
            with writer:
                while True:
                    try:
                        chunk = reader.read(_CHUNK_BYTES)
                    except OSError:
                        state = "unreadable"
                        break
                    if not chunk:
                        break
                    digest.update(chunk)
                    writer.write(chunk)
                    size += len(chunk)
                writer.flush()
                os.fsync(writer.fileno())
            if state == "ok" and digest.hexdigest() != sha256:
                state = "corrupt"
            if state == "ok":
                _move_into_place(partial, target, keep_existing=keep_existing)
        finally:
            with suppress(OSError):
                partial.unlink()  # na een geslaagde kopie is dit bestand er al niet meer
    return (state, size) if state == "ok" else (state, 0)


def _move_into_place(partial: Path, target: Path, *, keep_existing: bool) -> None:
    """Geef een afgemaakt bestand zijn definitieve naam.

    Met ``keep_existing`` wordt eerst de naam vastgelegd met een leeg bestand. Dat lukt alleen als er
    nog niets met die naam staat (``FileExistsError`` als dat wel zo is), op elk bestandssysteem.
    Daarna vervangt het afgemaakte bestand die eigen plaatshouder, en dus nooit iets van een ander.
    """
    if not keep_existing:
        os.replace(partial, target)
        return
    os.close(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL))
    try:
        os.replace(partial, target)
    except BaseException:
        with suppress(OSError):
            target.unlink()  # onze eigen lege plaatshouder
        raise


def _describe_database(conn: sqlite3.Connection) -> tuple[int, dict[str, int]]:
    """De schemaversie en het aantal rijen per tabel."""
    schema_version = int(conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] or 0)
    names = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    row_counts = {name: int(conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]) for name in names}
    return schema_version, row_counts


def _referenced_files(conn: sqlite3.Connection) -> dict[tuple[str, str], list[str]]:
    """Elk bestand waar de database naar verwijst: ``(sha256, extensie)`` -> wie het gebruikt.

    Afbeeldingen, de PDF-bestanden van exports, sinds migratie 0006 ook het bestand van elke merkmaster en
    het beeld in het antwoord van een aanroep (ontwerp §4.2), en sinds 0007 het bestand van elke kamerplaat.
    Een oudere back-up heeft die tabellen niet; dan horen ze er ook niet bij.
    """
    tables = _table_names(conn)
    wanted: dict[tuple[str, str], list[str]] = {}
    for row in conn.execute("SELECT id, sha256, file_ext FROM images ORDER BY id"):
        wanted.setdefault((row["sha256"], row["file_ext"]), []).append(f"afbeelding #{row['id']}")
    for row in conn.execute("SELECT id, interior_sha256, cover_sha256 FROM book_exports ORDER BY id"):
        for part, sha256 in (("interior", row["interior_sha256"]), ("cover", row["cover_sha256"])):
            user = f"export #{row['id']} ({EXPORT_PARTS[part].lower()})"
            wanted.setdefault((sha256, PDF_EXTENSION), []).append(user)
    if "brand_masters" in tables:
        for row in conn.execute("SELECT id, sha256, file_ext FROM brand_masters ORDER BY id"):
            wanted.setdefault((row["sha256"], row["file_ext"]), []).append(f"merkmaster #{row['id']}")
    if "room_plates" in tables:
        for row in conn.execute("SELECT id, sha256, file_ext FROM room_plates ORDER BY id"):
            wanted.setdefault((row["sha256"], row["file_ext"]), []).append(f"kamerplaat #{row['id']}")
    if "provider_calls" in tables:
        for row in conn.execute(
            "SELECT id, response_sha256, response_ext FROM provider_calls"
            " WHERE response_sha256 IS NOT NULL OR response_ext IS NOT NULL ORDER BY id"
        ):
            key = (str(row["response_sha256"]), str(row["response_ext"]))
            wanted.setdefault(key, []).append(f"het antwoord van aanroep #{row['id']}")
    return wanted


def _table_names(conn: sqlite3.Connection) -> set[str]:
    """De tabellen in deze database (een back-up of een oudere datamap kan een ouder schema hebben)."""
    return {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def _who(used_by: list[str]) -> str:
    """Wie een bestand gebruikt, kort: 'afbeelding #3' of 'afbeelding #3 (en 2 andere)'."""
    return used_by[0] if len(used_by) == 1 else f"{used_by[0]} (en {len(used_by) - 1} andere)"


def _load_manifest(path: Path) -> dict | None:
    """Lees de inhoudsopgave van een back-up; ``None`` als die onleesbaar of onvolledig is."""
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        usable = (
            manifest["format"] == BACKUP_FORMAT
            and isinstance(manifest["format_version"], int)
            and isinstance(manifest["schema_version"], int)
            and isinstance(manifest["database"]["sha256"], str)
            and isinstance(manifest["row_counts"], dict)
            and all(
                isinstance(entry["path"], str) and isinstance(entry["sha256"], str) and isinstance(entry["bytes"], int)
                for entry in manifest["files"]
            )
            and all(isinstance(entry.get("reason", ""), str) for entry in manifest["not_saved"])
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return manifest if usable else None


def _inspect_backup(backup_dir: Path) -> _Inspection:
    """Reken een back-up na zonder er iets aan te veranderen."""
    result = _Inspection()
    if not (backup_dir / BACKUP_MANIFEST).is_file():
        result.block(f"Dit is geen volledige back-up van dit systeem: {BACKUP_MANIFEST} ontbreekt.")
        return result
    manifest = _load_manifest(backup_dir / BACKUP_MANIFEST)
    if manifest is None:
        result.block(f"De inhoudsopgave van de back-up ({BACKUP_MANIFEST}) is onleesbaar of onvolledig.")
        return result
    if manifest["format_version"] != BACKUP_FORMAT_VERSION:
        result.block("Deze back-up is gemaakt met een andere versie van de software en is hier niet te lezen.")
        return result
    result.manifest = manifest

    # 1. De database: nog precies de kopie van toen, en in orde volgens SQLite zelf.
    database = backup_dir / DATABASE_FILENAME
    try:
        database_sha256, database_bytes = _hash_file(database)
    except OSError:
        result.block("De database ontbreekt in de back-up of is niet te lezen.")
        return result
    if database_sha256 != manifest["database"]["sha256"]:
        result.block("De database in de back-up is gewijzigd of beschadigd: de hash klopt niet met de inhoudsopgave.")
    elif database_bytes != manifest["database"].get("bytes"):
        result.problems.append("De inhoudsopgave klopt niet: de grootte van de database wijkt af.")
    copy = Database(database)
    try:
        database_problems = copy.integrity_problems(readonly=True)
        # Ontbreekt er een trigger, dan zet deze back-up een database zonder die bewaking terug.
        # Dat is geen reden om het terugzetten te weigeren (de gegevens zijn er), wel om het te melden.
        schema_problems = copy.schema_problems(readonly=True)
        with closing(copy.connect_readonly()) as conn:
            schema_version, row_counts = _describe_database(conn)
            wanted = _referenced_files(conn)
    except sqlite3.Error as exc:
        result.block(f"De database in de back-up is niet te lezen ({exc}).")
        return result
    result.schema_version = schema_version
    for problem in database_problems:
        message = f"Database in de back-up: {problem}"
        if problem.startswith(STRUCTURE_PROBLEM_PREFIX):
            result.block(message)
        else:
            result.problems.append(message)
    result.problems.extend(f"Database in de back-up: {problem}" for problem in schema_problems)
    if schema_version != manifest["schema_version"]:
        result.problems.append(
            f"De schemaversie van de database ({schema_version}) klopt niet met de inhoudsopgave"
            f" ({manifest['schema_version']})."
        )
    if row_counts != manifest["row_counts"]:
        listed_counts = manifest["row_counts"]
        tables = sorted(
            name for name in {*row_counts, *listed_counts} if row_counts.get(name) != listed_counts.get(name)
        )
        result.problems.append(
            f"Het aantal rijen in de database klopt niet met de inhoudsopgave (tabel: {', '.join(tables)})."
        )

    # 2. De bestanden: alles waar de database naar verwijst, aanwezig en met de juiste hash.
    store = FileStore(backup_dir)
    listed = {entry["path"]: entry for entry in manifest["files"]}
    not_saved = {entry["path"]: entry for entry in manifest["not_saved"] if isinstance(entry.get("path"), str)}
    expected: set[str] = set()
    for (sha256, ext), used_by in sorted(wanted.items()):
        who = _who(used_by)
        try:
            target = store.path(sha256, ext)
        except ValidationError:
            result.problems.append(f"Bestand van {who}: de database bevat een ongeldige bestandsverwijzing.")
            continue
        relative = target.relative_to(backup_dir).as_posix()
        expected.add(relative)
        if relative in not_saved and not target.exists():
            reason = _NOT_SAVED_REASONS.get(str(not_saved[relative].get("reason")), "het kon niet worden gekopieerd")
            result.problems.append(f"Bestand van {who} zit niet in de back-up: {reason}.")
            continue
        try:
            state = store.check(sha256, ext)
            size = target.stat().st_size if state == "ok" else 0
        except OSError:
            state, size = "unreadable", 0
        if state == "missing":
            result.problems.append(f"Bestand van {who} ontbreekt in de back-up.")
        elif state == "corrupt":
            result.problems.append(f"Bestand van {who} is beschadigd in de back-up (hash klopt niet).")
        elif state == "unreadable":
            result.problems.append(f"Bestand van {who} is niet te lezen in de back-up.")
        else:
            result.files.append((sha256, ext))
            entry = listed.get(relative)
            if entry is None or entry["sha256"] != sha256 or entry["bytes"] != size:
                result.problems.append(f"Bestand van {who} staat niet (of niet juist) in de inhoudsopgave.")

    # 3. De inhoudsopgave en de map zelf: de tellingen kloppen en er staat niets in wat er niet hoort.
    if manifest.get("file_count") != len(listed) or manifest.get("file_bytes") != sum(
        entry["bytes"] for entry in listed.values()
    ):
        result.problems.append("De inhoudsopgave klopt niet: het aantal of de grootte van de bestanden wijkt af.")
    for relative in sorted(set(listed) - expected):
        result.problems.append(f"De inhoudsopgave noemt een bestand waar de database niet naar verwijst: {relative}.")
    known = expected | {BACKUP_MANIFEST, DATABASE_FILENAME}
    for path in sorted(backup_dir.rglob("*")):
        if path.is_file() and path.relative_to(backup_dir).as_posix() not in known:
            result.problems.append(f"Onbekend bestand in de back-up: {path.relative_to(backup_dir).as_posix()}.")
    return result


@dataclass
class _Footprint:
    """Wat één terugzetactie zelf heeft aangemaakt. Alleen dát mag bij een mislukking weer weg."""

    dirs: list[Path] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)

    def make_directory(self, path: Path) -> None:
        """Maak een map en alle ontbrekende mappen erboven, één voor één, en onthoud welke nieuw zijn."""
        missing: list[Path] = []
        current = path
        while not os.path.lexists(current):
            missing.append(current)
            if current.parent == current:
                break
            current = current.parent
        for directory in reversed(missing):
            try:
                directory.mkdir()  # zonder exist_ok: slaagt alleen als wíj de map aanmaken
            except FileExistsError:
                if not directory.is_dir():
                    raise
                continue  # een ander maakte hem intussen: niet van ons, dus ook niet van ons om op te ruimen
            self.dirs.append(directory)

    def undo(self) -> None:
        """Haal weg wat deze actie heeft aangemaakt, en niets anders."""
        for path in reversed(self.files):
            with suppress(OSError):
                path.unlink()
        for path in reversed(self.dirs):
            with suppress(OSError):
                path.rmdir()  # lukt alleen bij een lege map: wat een ander erin zette, blijft staan


def _real_path(path: Path, what: str) -> Path:
    """Het volledige, echte pad: ``..`` weggewerkt en snelkoppelingen gevolgd.

    ``Path.exists()`` zegt van ``bestaat-niet/../data`` dat het niet bestaat, terwijl het na het
    aanmaken van de tussenliggende map gewoon ``data`` is. Regels over "bestaat de map al?" horen
    daarom over dit pad te gaan, niet over het pad zoals het is ingetikt.
    """
    try:
        return path.resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise KinderboekError(f"Het pad van {what} is niet te gebruiken ({exc}). Er is niets gewijzigd.") from exc


def _require_new_or_empty(target: Path) -> None:
    """Terugzetten mag alleen in een map die nog niet bestaat of helemaal leeg is."""
    if not os.path.lexists(target):
        return
    try:
        occupied = not target.is_dir() or any(target.iterdir())
    except OSError as exc:
        raise KinderboekError(f"De map {target} is niet te lezen ({exc}). Er is niets gewijzigd.") from exc
    if occupied:
        raise KinderboekError(
            f"Terugzetten kan alleen in een nieuwe, lege map. In {target} staat al iets; er is niets gewijzigd."
        )


def _restore_backup(backup_dir: Path, target: Path) -> RestoreReport:
    # Alles hieronder gaat over het echte pad (zie _real_path).
    backup_dir, target = _real_path(backup_dir, "de back-up"), _real_path(target, "de map om in terug te zetten")
    if target == backup_dir or backup_dir in target.parents:
        raise KinderboekError("Kies een map buiten de back-up zelf. Er is niets gewijzigd.")
    for parent in target.parents:
        # Een map met een database is een gegevensmap in gebruik (of een andere back-up). Daarbinnen
        # zetten we niets neer, ook niet in een nieuwe submap: de bestandsopslag, de back-ups en de
        # tijdelijke bestanden van die gegevensmap horen van die gegevensmap alleen te zijn.
        if (parent / DATABASE_FILENAME).exists():
            raise KinderboekError(
                f"Kies een map buiten bestaande gegevens: in {parent} staat al een database"
                f" ({DATABASE_FILENAME}). Er is niets gewijzigd."
            )
    _require_new_or_empty(target)

    inspection = _inspect_backup(backup_dir)
    if inspection.blocking or inspection.manifest is None:
        reasons = " ".join(inspection.blocking)
        raise KinderboekError(f"Deze back-up kan niet worden teruggezet. {reasons} Er is niets teruggezet.")
    newest_known = len(load_migrations())
    if inspection.schema_version > newest_known:
        raise KinderboekError(
            "Deze back-up is gemaakt met een nieuwere versie van de software"
            f" (schema {inspection.schema_version}, deze software kent {newest_known})."
            " Werk de software bij. Er is niets teruggezet."
        )

    backup_problems = list(inspection.problems)
    file_count = file_bytes = 0
    made = _Footprint()
    try:
        made.make_directory(target)
        _require_new_or_empty(target)  # nog een keer, vlak voor het kopiëren: er kan intussen iets zijn neergezet
        # De database gaat eerst. Zijn naam kan maar één keer worden vastgelegd (zie _move_into_place):
        # proberen twee terugzetacties tegelijk dezelfde map te vullen, dan stopt de tweede hier.
        database_sha256 = inspection.manifest["database"]["sha256"]
        database = target / DATABASE_FILENAME
        state, _size = _copy_verified(backup_dir / DATABASE_FILENAME, database, database_sha256, keep_existing=True)
        if state != "ok":
            raise KinderboekError(
                "De database in de back-up veranderde tijdens het terugzetten. Er is niets teruggezet."
            )
        made.files.append(database)
        source, destination = FileStore(backup_dir), FileStore(target)
        for sha256, ext in inspection.files:
            restored_file = destination.path(sha256, ext)
            made.make_directory(restored_file.parent)
            state, size = _copy_verified(source.path(sha256, ext), restored_file, sha256, keep_existing=True)
            if state == "ok":
                made.files.append(restored_file)
                file_count += 1
                file_bytes += size
            else:
                backup_problems.append(f"Bestand {sha256}.{ext} veranderde tijdens het terugzetten en is overgeslagen.")
    except BaseException as exc:
        # Half teruggezet is niet teruggezet. We halen alleen weg wat we zelf hebben aangemaakt.
        made.undo()
        if isinstance(exc, FileExistsError):
            raise KinderboekError(
                f"In {target} is tijdens het terugzetten iets anders neergezet ({exc})."
                " Dat is niet overschreven; wat al was teruggezet is weer weggehaald."
            ) from exc
        if isinstance(exc, OSError):
            raise KinderboekError(f"Het terugzetten is niet gelukt ({exc}). Er is niets teruggezet.") from exc
        raise

    # Het bewijs: de nieuwe map opent als gewone datamap en de controle wordt erop gedraaid.
    try:
        restored = Backend(target)
        schema_version = restored.db.schema_version()
        problems = restored.check_integrity()
    except (sqlite3.Error, KinderboekError, OSError) as exc:
        # De bestanden staan er, stuk voor stuk nagerekend. Dat het geheel niet te openen is, is een
        # uitkomst die de aanroeper moet zien; geen reden om hier met een fout te stoppen.
        schema_version = inspection.schema_version
        problems = [f"De teruggezette gegevens konden niet worden geopend en gecontroleerd ({exc})."]
    return RestoreReport(
        data_dir=target,
        schema_version=schema_version,
        file_count=file_count,
        file_bytes=file_bytes,
        backup_problems=tuple(backup_problems),
        problems=tuple(problems),
    )
