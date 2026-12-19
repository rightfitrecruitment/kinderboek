"""Het boek als product: de opmaak, de drukspecificatie en de definitieve exports.

Deze service *bewaart* en *bewaakt*. Het maken van pagina's en PDF-bestanden gebeurt in
``kinderboek.engine``: die leest hier de opmaak en legt hier een export vast. Zo gebruikt
elke interface (nu het Production Lab, later de webshop) dezelfde opslag én dezelfde opmaak.

Drie soorten gegevens:

- **opmaak** (per project): één JSON-document per versie, alleen-toevoegen. Inhoud (titels,
  verhaaltekst, gekozen illustraties) staat hier níét in; die komt uit de Story Bible en de scènes.
- **drukspecificatie** (per product van de drukker): de maten uit de officiële aanleverspecificatie
  en wie ze bevestigd heeft. Ook alleen-toevoegen.
- **exports**: elke definitieve export ligt vast met twee PDF-bestanden en een verantwoording.

De exportpoort
--------------
Een export komt er alleen in twee stappen, en bij de tweede stap controleert de kern zelf, zonder
de engine (audit 18-12-2026, bevinding O1):

1. ``begin_export``: er begint een exportpoging, met de naam van wie hem start.
2. ``complete_export``: de poging wordt afgerond met de twee PDF-bestanden, de verantwoording
   (``manifest``) en het verslag van de controle vóór het drukken (``check_report``). De kern meet
   de bestanden zelf na (``measure_pdf``) en vergelijkt alles met wat er nú in de opslag staat.
   Klopt er iets niet, dan wordt de poging "tegengehouden" met de redenen, en komt er geen export.

Houdt de engine het boek al eerder tegen, dan sluit die de poging af met ``block_export``; bij een
technische fout met ``fail_export``. Elke poging blijft bewaard en staat in het logboek, ook een
tegengehouden poging (bevinding O12). De database bewaakt dezelfde volgorde (migratie 0005): een
export zonder open poging van hetzelfde project wordt geweigerd.
"""

from __future__ import annotations

import copy
import hashlib
import math
import re
import sqlite3
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from ._shared import (
    MAX_NAME_LENGTH,
    clean_text,
    next_version_no,
    record_event,
    record_file_repair,
    require_bool,
    require_editable,
    require_project,
    require_row,
    storable_json,
    to_json,
)
from .db import Database, utc_now
from .errors import NotFoundError, ValidationError
from .filestore import MAX_PDF_BYTES, PDF_EXTENSION, FileStore, StoredPdf
from .images import get_image, list_images, rejected_file_problem
from .models import (
    BookExport,
    BookLayout,
    ExportAttempt,
    ImageRecord,
    ImageReviewState,
    PrintSpecVersion,
    Scene,
    book_export_from_row,
    book_layout_from_row,
    export_attempt_from_row,
    issue_from_row,
    print_spec_version_from_row,
)
from .scenes import list_scenes
from .taxonomy import (
    BLOCKING_ISSUE_SEVERITIES,
    BLOCKING_REVIEW_VERDICTS,
    COVER_LAYOUTS,
    DEFAULT_BOOK_LAYOUT,
    DEFAULT_SCENE_LAYOUT,
    EXPORT_ATTEMPT_STATUSES,
    EXPORT_KINDS,
    ISSUE_SEVERITIES,
    LAYOUT_FONT_SIZES,
    LAYOUT_TEMPLATES,
    LAYOUT_TEXT_PAGES,
    LAYOUT_TEXT_PLACES,
    LAYOUT_TEXT_STYLES,
    MAX_PRINT_SPEC_MM,
    PRINT_SPEC_FIELDS,
    PRINT_SPEC_PRINTER_FIELDS,
    REVIEW_VERDICTS,
    WARNING_REVIEW_VERDICTS,
)

# De instellingen van de typografie en het tekstvak (de Master).
from .taxonomy import (
    LAYOUT_FONT_FAMILIES,
    LAYOUT_TEXT_ALIGNS,
    LINE_SPACING_MAX,
    LINE_SPACING_MIN,
    TEXT_ZONE_MIN_SIZE,
    TEXT_ZONE_SIDES,
)

#: De twee bestanden van een export.
EXPORT_PARTS: dict[str, str] = {
    "interior": "Binnenwerk",
    "cover": "Omslag",
}

MAX_BOOK_TEXT_LENGTH = 2000
#: Ruime bovengrens voor elk drukproduct; of een aantal bij het gekozen product past, controleert de engine.
MAX_PAGE_COUNT = 400

#: Zoveel mag een paginamaat in een PDF afwijken van de maat van de drukker. Dezelfde marge als bij
#: het nameten in de engine (engine/pdf.py, SIZE_TOLERANCE_MM).
PDF_SIZE_TOLERANCE_MM = 0.05

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class ExportRefused(ValidationError):
    """De exportpoort hield de export tegen. De poging is afgesloten als "tegengehouden".

    ``reasons`` is de lijst redenen (``{"code", "where", "message"}``), ``attempt`` de afgesloten poging.
    """

    def __init__(self, reasons: list[dict], attempt: ExportAttempt) -> None:
        self.reasons = reasons
        self.attempt = attempt
        count = len(reasons)
        what = "1 reden" if count == 1 else f"{count} redenen"
        super().__init__(
            f"De export is tegengehouden ({what}); er is geen export vastgelegd. Exportpoging #{attempt.id} "
            "staat met de redenen in het logboek."
        )


@dataclass(frozen=True)
class PdfMeasurement:
    """Wat de kern zelf in een PDF-bestand nameet (zie ``measure_pdf``)."""

    byte_size: int
    page_count: int
    page_sizes_mm: tuple[tuple[float, float], ...]  # (breedte, hoogte) per pagina, in leesvolgorde


class BookService:
    def __init__(self, db: Database, files: FileStore) -> None:
        self._db = db
        self._files = files

    # ------------------------------------------------------------------ opmaak

    def save_layout(self, project_id: int, data: dict, *, change_note: str = "", actor: str = "") -> BookLayout:
        """Sla de opmaak op als nieuwe versie. Is er niets veranderd, dan komt er géén versie bij.

        De opmaak is inhoud van het boek: bij een afgerond of gearchiveerd project ligt hij vast
        (``ValidationError`` met de reden). Terugzetten van een oude versie gaat ook via deze methode.
        """
        clean = normalize_layout(data)
        with self._db.write() as conn:
            require_editable(conn, project_id)
            _check_layout_references(conn, project_id, clean)
            current = _current_layout(conn, project_id)
            _refuse_silent_reset(data, current)
            if current is not None and current.data == clean:
                return current
            version_no = next_version_no(conn, "book_layout_versions", "project_id", project_id)
            cursor = conn.execute(
                "INSERT INTO book_layout_versions (project_id, version_no, data, change_note, created_by, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (project_id, version_no, to_json(clean), clean_text(change_note), clean_text(actor), utc_now()),
            )
            version_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=project_id,
                action="book.layout_saved",
                subject_type="book_layout",
                subject_id=version_id,
                details={"version_no": version_no},
                actor=actor,
            )
            return _get_layout_version(conn, version_id)

    def get_layout(self, project_id: int) -> BookLayout | None:
        """De huidige opmaak, of ``None`` als er voor dit project nog niets is opgeslagen."""
        with self._db.read() as conn:
            require_project(conn, project_id)
            return _current_layout(conn, project_id)

    def get_layout_version(self, version_id: int) -> BookLayout:
        """Eén bepaalde opgeslagen versie van de opmaak (bijvoorbeeld die van een export)."""
        with self._db.read() as conn:
            return _get_layout_version(conn, version_id)

    def layout_history(self, project_id: int) -> list[BookLayout]:
        """Alle opgeslagen versies van de opmaak, nieuwste eerst."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM book_layout_versions WHERE project_id = ? ORDER BY version_no DESC", (project_id,)
            ).fetchall()
            return [_layout_from_row(row) for row in rows]

    # -------------------------------------------------------- drukspecificatie

    def save_print_spec(
        self,
        product_id: str,
        data: dict,
        *,
        confirmed: bool,
        source_note: str = "",
        actor: str = "",
    ) -> PrintSpecVersion:
        """Leg de maten van een drukproduct vast als nieuwe versie.

        ``confirmed=True`` betekent: deze maten zijn overgenomen uit de officiële
        aanleverspecificatie. Dat kan alleen een mens verklaren: alleen met bronvermelding, alleen
        voor een volledige set (alle maten die de drukker bepaalt moeten erbij staan) en alleen met
        de naam van wie bevestigt (audit 18-12-2026, bevinding O2). Alleen ``True`` of ``False``: de
        tekst ``"0"`` of ``"nee"`` telde anders als bevestigd (stresstests, zelfde soort fout als STR-V1).
        """
        confirmed = require_bool(confirmed, "Bevestigen")
        product = " ".join(clean_text(product_id).split())
        if not product:
            raise ValidationError("De productcode mag niet leeg zijn.")
        clean = normalize_print_spec(data)
        source = clean_text(source_note)
        if confirmed and not source:
            raise ValidationError(
                "Vermeld bij het bevestigen waar de maten vandaan komen "
                "(bijvoorbeeld: productpagina in de portal van de drukker, met datum)."
            )
        if confirmed:
            absent = [PRINT_SPEC_FIELDS[key] for key in PRINT_SPEC_PRINTER_FIELDS if key not in clean]
            if absent:
                raise ValidationError(
                    "Bevestigen kan alleen met alle maten van de drukker erbij. Er ontbreekt: " + "; ".join(absent) + "."
                )
        who = _person(actor, "het bevestigen van de maten") if confirmed else clean_text(actor)
        with self._db.write() as conn:
            current = _current_print_spec(conn, product)
            unchanged = (
                current is not None
                and current.data == clean
                and current.is_confirmed == bool(confirmed)
                and current.source_note == source
                # Een oude bevestiging zonder naam telt niet: opnieuw bevestigen maakt dan wél een versie.
                and (not confirmed or _has_visible_text(current.created_by))
            )
            if unchanged:
                return current
            version_no = next_version_no(conn, "print_spec_versions", "product_id", product)
            cursor = conn.execute(
                "INSERT INTO print_spec_versions"
                " (product_id, version_no, data, is_confirmed, source_note, created_by, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (product, version_no, to_json(clean), int(bool(confirmed)), source, who, utc_now()),
            )
            version_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=None,
                action="print_spec.saved",
                subject_type="print_spec",
                subject_id=version_id,
                details={"label": product, "version_no": version_no, "confirmed": bool(confirmed)},
                actor=who,
            )
            row = conn.execute("SELECT * FROM print_spec_versions WHERE id = ?", (version_id,)).fetchone()
            return print_spec_version_from_row(require_row(row, f"Drukspecificatie {version_id}"))

    def get_print_spec(self, product_id: str) -> PrintSpecVersion | None:
        """De laatst vastgelegde maten van een product, of ``None`` als er nog niets is vastgelegd."""
        with self._db.read() as conn:
            return _current_print_spec(conn, product_id)

    def print_spec_history(self, product_id: str) -> list[PrintSpecVersion]:
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM print_spec_versions WHERE product_id = ? ORDER BY version_no DESC", (product_id,)
            ).fetchall()
            return [print_spec_version_from_row(row) for row in rows]

    # ------------------------------------------------------ exportpoort

    def begin_export(self, project_id: int, *, actor: str, kind: str = "final") -> ExportAttempt:
        """Begin een exportpoging. Sluit hem daarna af met ``complete_export``, ``block_export`` of ``fail_export``.

        Wie exporteert, staat erbij: zonder naam begint er geen poging (``ValidationError``, er wordt
        niets vastgelegd). Ook een afgerond of gearchiveerd project mag worden geëxporteerd; de inhoud
        ligt dan juist vast (migratie 0004).
        """
        name = _person(actor, "een export")
        if not isinstance(kind, str) or kind not in EXPORT_KINDS:
            raise ValidationError(f"Onbekende soort export: {kind!r}.")
        with self._db.write() as conn:
            require_project(conn, project_id)
            cursor = conn.execute(
                "INSERT INTO export_attempts (project_id, kind, status, reasons, created_by, created_at)"
                " VALUES (?, ?, 'open', '[]', ?, ?)",
                (project_id, kind, name, utc_now()),
            )
            attempt_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=project_id,
                action="book.export_started",
                subject_type="export_attempt",
                subject_id=attempt_id,
                details={"label": f"poging #{attempt_id}", "kind": kind},
                actor=name,
            )
            return _get_attempt(conn, attempt_id)

    def complete_export(
        self,
        attempt: ExportAttempt | int,
        *,
        interior_pdf: bytes,
        cover_pdf: bytes,
        manifest: dict,
        check_report: list[dict],
        layout_version_id: int | None,
        print_spec_version_id: int | None,
        fingerprint: str = "",
        note: str = "",
    ) -> BookExport:
        """Rond een open exportpoging af: alleen als alles klopt, komt er een export.

        De kern vertrouwt hier niet op de engine, maar controleert zelf, in één transactie:

        - de poging bestaat, is nog open, en de verantwoording gaat over het project van de poging;
        - de maten van de drukker: de nieuwste versie, door iemand met naam bevestigd, compleet;
        - de opmaak: de huidige versie van dit project; het aantal pagina's is wat de opmaak vraagt;
        - de inhoud: er zijn scènes, en minstens één scène heeft verhaaltekst (bevinding O8);
        - de beelden in de verantwoording zijn de beelden die nu gekozen zijn, hun bestand is nog
          precies het geïmporteerde bestand (hash), en geen van die beelden is afgekeurd of heeft een
          open fout die het drukken tegenhoudt (bevinding O3, zie ``review_findings``);
        - het verslag van de controle bevat geen blokkerende fout en dezelfde waarschuwingen als de
          verantwoording;
        - beide bestanden zijn PDF-bestanden die de kern zelf kan nalezen, met het aantal pagina's en
          de paginamaten die de drukker vraagt én die de verantwoording noemt;
        - wat wordt vastgelegd, kan de database ook echt bewaren: geen getal dat oneindig of geen getal
          is, geen half teken, geen nummer dat de database niet kan opzoeken (controle G-3). Pas als de
          export in de database staat, komen de PDF-bestanden op schijf.

        Klopt er iets niet, dan wordt de poging afgesloten als "tegengehouden", met alle redenen
        (logboek: "book.export_blocked"), en volgt ``ExportRefused``. Is de poging al afgesloten, dan
        volgt een ``ValidationError`` en verandert er niets.

        Wat de kern níét kan nalezen: de inhoud van de pagina's (tekst, beelden, lettertypen, kleur).
        Dat meet de engine (engine/pdf.py); de kern eist alleen dat de engine daarbij niets blokkerends vond.
        """
        attempt_id = _attempt_id(attempt)
        # Eerst nameten (dat kan even duren), buiten de transactie en zonder iets op te slaan.
        measured: dict[str, PdfMeasurement | None] = {}
        early: list[dict] = []  # wat al vóór de transactie niet klopt
        for part, data in (("interior", interior_pdf), ("cover", cover_pdf)):
            label = EXPORT_PARTS[part]
            try:
                measured[part] = measure_pdf(data)
            except ValidationError as exc:
                measured[part] = None
                early.append(_reason("pdf_unreadable", f"PDF {label.lower()}", f"{label}: {exc}"))
        # De notitie en de vingerafdruk gaan zo de database in; een half teken kan daar niet in (controle G-3).
        for code, text, message in (
            (
                "note_invalid",
                note,
                "De notitie bij de export bevat een teken dat niet kan worden opgeslagen. Pas de notitie aan en "
                "probeer het opnieuw.",
            ),
            (
                "fingerprint_invalid",
                fingerprint,
                "De vingerafdruk van de export bevat een teken dat niet kan worden opgeslagen. Probeer de export "
                "opnieuw.",
            ),
        ):
            if not storable_json(clean_text(text)):
                early.append(_reason(code, "Export", message))

        refused: ExportRefused | None = None
        with self._db.write() as conn:
            current = _open_attempt(conn, attempt_id)
            problems = early + _gate_problems(
                conn,
                self._files,
                current,
                measured=measured,
                manifest=manifest,
                check_report=check_report,
                layout_version_id=layout_version_id,
                print_spec_version_id=print_spec_version_id,
            )
            if problems:
                # Afsluiten en vastleggen (deze transactie gaat gewoon door), pas daarna de fout melden.
                refused = ExportRefused(problems, _close_attempt(conn, current, "blocked", problems))
            else:
                export = self._store_export(
                    conn,
                    current,
                    interior_pdf=interior_pdf,
                    cover_pdf=cover_pdf,
                    manifest=manifest,
                    layout_version_id=layout_version_id,
                    print_spec_version_id=print_spec_version_id,
                    fingerprint=fingerprint,
                    note=note,
                )
        if refused is not None:
            raise refused
        return export

    def block_export(self, attempt: ExportAttempt | int, reasons: list[dict]) -> ExportAttempt:
        """Sluit een open poging af als "tegengehouden", met de redenen (``[{code, where, message}]``).

        Voor de engine: die roept dit aan als de controle vóór het drukken, het narekenen van de
        bronbestanden of het nameten van de PDF's iets blokkerends vindt. Logboek: "book.export_blocked".
        """
        clean = _clean_reasons(reasons)
        with self._db.write() as conn:
            return _close_attempt(conn, _open_attempt(conn, _attempt_id(attempt)), "blocked", clean)

    def fail_export(self, attempt: ExportAttempt | int, reason: str) -> ExportAttempt:
        """Sluit een open poging af als "mislukt": een technische fout, geen tegengehouden boek.

        Bijvoorbeeld een volle schijf bij het opslaan van de bestanden. Logboek: "book.export_failed".
        """
        message = clean_text(reason) or "Onbekende technische fout."
        with self._db.write() as conn:
            current = _open_attempt(conn, _attempt_id(attempt))
            return _close_attempt(conn, current, "failed", [_reason("technical_error", "Export", message)])

    def get_export_attempt(self, attempt_id: int) -> ExportAttempt:
        with self._db.read() as conn:
            return _get_attempt(conn, attempt_id)

    def list_export_attempts(self, project_id: int) -> list[ExportAttempt]:
        """Alle exportpogingen van een project, nieuwste eerst (ook tegengehouden en mislukte)."""
        with self._db.read() as conn:
            require_project(conn, project_id)
            rows = conn.execute(
                "SELECT * FROM export_attempts WHERE project_id = ? ORDER BY id DESC", (project_id,)
            ).fetchall()
            return [export_attempt_from_row(row) for row in rows]

    def review_state(self, project_id: int, image_ids: Any) -> dict[int, ImageReviewState]:
        """Per beeld wat beoordelaars hebben vastgelegd: laatste oordeel, open fouten, afgekeurd bestand.

        Eén bron voor de controle vóór het drukken (engine) en de exportpoort (``complete_export``).
        Wat dat betekent voor het drukken, zegt ``review_findings``. Beelden die niet bij dit project
        horen of niet bestaan, ontbreken in het antwoord.
        """
        with self._db.read() as conn:
            require_project(conn, project_id)
            return _review_states(conn, project_id, image_ids)

    def record_export(self, project_id: int, **_ignored: Any) -> BookExport:
        """Bestaat niet meer als weg om een export vast te leggen (audit 18-12-2026, bevinding O1).

        Hier kon vroeger elke aangeleverde "PDF" worden vastgelegd, ook voor een leeg project met
        onbevestigde maten. Een export gaat nu altijd door de exportpoort: ``begin_export`` en
        ``complete_export`` (de engine doet dat in ``engine.export_final``). Deze methode legt niets
        vast en meldt dat.
        """
        raise ValidationError(
            "Een export wordt alleen vastgelegd via de exportpoort (begin_export en complete_export, "
            "zoals engine.export_final doet). Er is niets vastgelegd."
        )

    # ----------------------------------------------------------------- exports

    def get_export(self, export_id: int) -> BookExport:
        with self._db.read() as conn:
            return _get_export(conn, export_id)

    def list_exports(self, project_id: int, *, include_archived: bool = False) -> list[BookExport]:
        """De exports van een project, nieuwste eerst."""
        query = "SELECT * FROM book_exports WHERE project_id = ?"
        if not include_archived:
            query += " AND is_archived = 0"
        with self._db.read() as conn:
            rows = conn.execute(query + " ORDER BY id DESC", (project_id,)).fetchall()
            return [book_export_from_row(row) for row in rows]

    def export_path(self, export: BookExport, part: str) -> Path:
        """Het pad van een van de twee PDF-bestanden (``"interior"`` of ``"cover"``)."""
        return self._files.path(_export_hash(export, part), PDF_EXTENSION)

    def read_export(self, export: BookExport, part: str) -> bytes:
        """De inhoud van een van de twee PDF-bestanden, nagerekend tegen de vastgelegde hash.

        Gebruik dit voor alles wat naar de drukker gaat: een ontbrekend of beschadigd bestand
        geeft een foutmelding in plaats van een PDF die niet meer de vastgelegde export is.
        """
        sha256 = _export_hash(export, part)
        label = EXPORT_PARTS[part].lower()
        try:
            data = self._files.read(sha256, PDF_EXTENSION)
        except OSError:
            raise NotFoundError(
                f"Het bestand van het {label} van export {export.id} ontbreekt in de opslag. Maak een nieuwe export."
            ) from None
        if hashlib.sha256(data).hexdigest() != sha256:
            raise ValidationError(
                f"Het bestand van het {label} van export {export.id} is beschadigd: het is niet meer het bestand "
                "dat is vastgelegd. Maak een nieuwe export."
            )
        return data

    def export_file_problems(self) -> list[tuple[BookExport, str, str]]:
        """Controleer of de PDF-bestanden van alle exports er nog zijn en kloppen met hun hash.

        Geeft alleen de probleemgevallen terug, als ``(export, onderdeel, "missing" | "corrupt")``.
        """
        with self._db.read() as conn:
            exports = [book_export_from_row(row) for row in conn.execute("SELECT * FROM book_exports ORDER BY id")]
        problems: list[tuple[BookExport, str, str]] = []
        checked: dict[str, str] = {}
        for export in exports:
            for part in EXPORT_PARTS:
                sha256 = _export_hash(export, part)
                if sha256 not in checked:
                    checked[sha256] = self._files.check(sha256, PDF_EXTENSION)
                if checked[sha256] != "ok":
                    problems.append((export, part, checked[sha256]))
        return problems

    # ------------------------------------------------------------ intern

    def _store_export(
        self,
        conn: sqlite3.Connection,
        attempt: ExportAttempt,
        *,
        interior_pdf: bytes,
        cover_pdf: bytes,
        manifest: dict,
        layout_version_id: int | None,
        print_spec_version_id: int | None,
        fingerprint: str,
        note: str,
    ) -> BookExport:
        """Leg de export vast en bewaar de bestanden (binnen de transactie van ``complete_export``).

        De database sluit de poging zelf af zodra de export erbij komt (migratie 0005,
        book_exports_needs_attempt). Was een bestand met dezelfde inhoud beschadigd of weg terwijl
        een eerdere export het gebruikt, dan is het nu hersteld en staat dat in het logboek.

        Eerst de regel in de database, pas daarna de bestanden: weigert de database de export, dan
        komt er ook geen PDF-bestand op schijf dat bij geen enkele export hoort (controle G-3). Lukt
        het opslaan van een bestand niet, dan draait de transactie de regel terug.
        """
        parts = {"interior": interior_pdf, "cover": cover_pdf}
        hashes = {part: hashlib.sha256(data).hexdigest() for part, data in parts.items()}
        users = {sha256: _pdf_users(conn, sha256) for sha256 in hashes.values()}
        cursor = conn.execute(
            "INSERT INTO book_exports (project_id, layout_version_id, print_spec_version_id, page_count,"
            " interior_sha256, interior_bytes, cover_sha256, cover_bytes, fingerprint, manifest, note,"
            " created_by, created_at, kind, attempt_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                attempt.project_id,
                layout_version_id,
                print_spec_version_id,
                manifest["page_count"],
                hashes["interior"],
                len(interior_pdf),
                hashes["cover"],
                len(cover_pdf),
                clean_text(fingerprint),
                to_json(manifest),
                clean_text(note),
                attempt.created_by,
                utc_now(),
                attempt.kind,
                attempt.id,
            ),
        )
        export_id = int(cursor.lastrowid)
        stored: dict[str, StoredPdf] = {part: self._files.store_pdf(data) for part, data in parts.items()}
        repaired: set[str] = set()
        for item in stored.values():
            if item.sha256 in repaired:  # binnenwerk en omslag met precies dezelfde inhoud
                continue
            repaired.add(item.sha256)
            before = users[item.sha256]
            # "missing" is alleen een herstel als een eerdere export het bestand gebruikte.
            problem = item.repaired_from or ("missing" if item.is_new and before else "")
            if problem:
                _record_pdf_repairs(conn, item, problem, attempt=attempt, export_id=export_id, users_before=before)
        record_event(
            conn,
            project_id=attempt.project_id,
            action="book.exported",
            subject_type="book_export",
            subject_id=export_id,
            details={
                "label": f"export #{export_id}",
                "attempt_id": attempt.id,
                "page_count": manifest["page_count"],
                "interior_bytes": stored["interior"].byte_size,
                "cover_bytes": stored["cover"].byte_size,
            },
            actor=attempt.created_by,
        )
        return _get_export(conn, export_id)


# ----------------------------------------------------------------------------
# Beoordelingen en open fouten: wat betekenen ze voor het drukken?
# ----------------------------------------------------------------------------


def review_findings(state: ImageReviewState) -> list[tuple[str, str, str]]:
    """Wat beoordelingen en open fouten bij één beeld betekenen voor het drukken.

    Geeft ``(ernst, code, melding)`` terug, met ernst ``"error"`` (blokkerend) of ``"warning"``.
    Eén regel voor twee plekken: de controle vóór het drukken in de engine (engine/checks.py) en de
    exportpoort in de kern (``complete_export``). Welke ernst van een fout en welk oordeel het drukken
    tegenhouden, staat in ``taxonomy.BLOCKING_ISSUE_SEVERITIES`` en ``taxonomy.BLOCKING_REVIEW_VERDICTS``.
    """
    found: list[tuple[str, str, str]] = []
    if state.is_archived:
        found.append(("error", "image_archived", "Dit beeld is gearchiveerd. Kies een ander beeld."))
    if state.status == "rejected":
        found.append(
            (
                "error",
                "image_rejected",
                "Dit beeld is afgekeurd. Kies een ander beeld, of geef het bij Beoordelen weer een andere status.",
            )
        )
    verdict = state.latest_verdict
    if verdict in BLOCKING_REVIEW_VERDICTS:
        found.append(
            (
                "error",
                "image_review_rejected",
                f"De laatste beoordeling van dit beeld is “{REVIEW_VERDICTS.get(verdict, verdict)}” (beoordeling "
                f"#{state.latest_review_id}). Een afgekeurd beeld wordt niet gedrukt: kies een ander beeld, of "
                "beoordeel dit beeld opnieuw bij Beoordelen.",
            )
        )
    elif verdict in WARNING_REVIEW_VERDICTS:
        found.append(
            (
                "warning",
                "image_review_needs_changes",
                f"De laatste beoordeling van dit beeld is “{REVIEW_VERDICTS.get(verdict, verdict)}” (beoordeling "
                f"#{state.latest_review_id}). Het boek kan worden gedrukt; kijk eerst of de aanpassing nog nodig is.",
            )
        )
    serious = [issue for issue in state.open_issues if issue.severity in BLOCKING_ISSUE_SEVERITIES]
    minor = [issue for issue in state.open_issues if issue.severity not in BLOCKING_ISSUE_SEVERITIES]
    if serious:
        first = serious[0]
        more = f" (en nog {len(serious) - 1} andere)" if len(serious) > 1 else ""
        found.append(
            (
                "error",
                "image_open_issue",
                f"Bij dit beeld staat een fout met ernst “{ISSUE_SEVERITIES.get(first.severity, first.severity)}” "
                f"open: fout #{first.id}, “{_short(first.description, 120)}”{more}. Handel de fout eerst af bij "
                "Beoordelen (opgelost, geaccepteerd of ingetrokken), of kies een ander beeld.",
            )
        )
    if minor:
        first = minor[0]
        count = "staat 1 open fout" if len(minor) == 1 else f"staan {len(minor)} open fouten"
        found.append(
            (
                "warning",
                "image_open_issue_minor",
                f"Bij dit beeld {count} die het drukken niet tegenhoudt, bijvoorbeeld fout #{first.id}: "
                f"“{_short(first.description, 120)}”. Het boek kan worden gedrukt; kijk of dat zo mag blijven.",
            )
        )
    if state.rejected_file:
        found.append(("error", "image_rejected_file", state.rejected_file))
    return found


def _review_states(conn: sqlite3.Connection, project_id: int, image_ids: Any) -> dict[int, ImageReviewState]:
    try:
        wanted = sorted({int(value) for value in (image_ids or ())})
    except (TypeError, ValueError):
        raise ValidationError("De beelden moeten met hun nummer worden opgegeven.") from None
    states: dict[int, ImageReviewState] = {}
    for image_id in wanted:
        row = conn.execute(
            "SELECT id, project_id, sha256, status, is_archived FROM images WHERE id = ?", (image_id,)
        ).fetchone()
        if row is None or row["project_id"] != project_id:
            continue
        review = conn.execute(
            "SELECT id, verdict FROM reviews WHERE image_id = ? ORDER BY id DESC LIMIT 1", (image_id,)
        ).fetchone()
        issues = conn.execute(
            "SELECT * FROM issues WHERE image_id = ? AND status = 'open' ORDER BY id", (image_id,)
        ).fetchall()
        states[image_id] = ImageReviewState(
            image_id=image_id,
            status=row["status"],
            is_archived=bool(row["is_archived"]),
            latest_verdict=review["verdict"] if review is not None else None,
            latest_review_id=review["id"] if review is not None else None,
            open_issues=tuple(issue_from_row(issue) for issue in issues),
            rejected_file=rejected_file_problem(conn, project_id, row["sha256"], image_id=image_id),
        )
    return states


# ----------------------------------------------------------------------------
# De exportpoort: alles wat een export tegenhoudt
# ----------------------------------------------------------------------------


def _gate_problems(
    conn: sqlite3.Connection,
    files: FileStore,
    attempt: ExportAttempt,
    *,
    measured: dict[str, PdfMeasurement | None],
    manifest: Any,
    check_report: Any,
    layout_version_id: Any,
    print_spec_version_id: Any,
) -> list[dict]:
    """De redenen om deze export tegen te houden. Een lege lijst: de export mag worden vastgelegd."""
    project_id = attempt.project_id
    problems: list[dict] = []

    # --- wat de engine aanlevert: de vorm
    shape = _manifest_problem(manifest, project_id)
    if shape:
        problems.append(
            _reason(
                "manifest_invalid",
                "Verantwoording",
                f"De verantwoording van de export is onvolledig of ongeldig: {shape}.",
            )
        )
    report, report_problem = _report_items(check_report)
    if report_problem:
        problems.append(
            _reason(
                "report_invalid",
                "Controle",
                f"Het verslag van de controle vóór het drukken is onvolledig of ongeldig: {report_problem}.",
            )
        )
    problems += [
        _reason(item["code"], item["where"], item["message"]) for item in report if item["severity"] == "error"
    ]

    # --- wat er nu in de opslag staat, los van wat de engine zegt
    spec: PrintSpecVersion | None = None
    if attempt.kind == "final":  # een latere soort (bijv. een digitale proef) kan hier andere regels krijgen
        spec_problems, spec = _spec_problems(conn, print_spec_version_id)
        problems += spec_problems
    layout_problems, layout = _layout_problems(conn, project_id, layout_version_id)
    problems += layout_problems
    scenes = list_scenes(conn, project_id)
    if not scenes:
        problems.append(
            _reason("no_scenes", "Boek", "Dit boek heeft nog geen scènes. Voeg ze toe bij Verhaal en scènes.")
        )
    elif not any(_has_visible_text(scene.story_text) for scene in scenes):
        problems.append(
            _reason(
                "no_story_text",
                "Boek",
                "Geen enkele scène heeft verhaaltekst. Een boek zonder één woord verhaal wordt niet definitief "
                "geëxporteerd: vul de tekst in bij Verhaal en scènes.",
            )
        )
    if shape or report_problem:
        return problems  # zonder bruikbare verantwoording valt er verder niets te vergelijken

    # --- de verantwoording vergelijken met het verslag, de opslag en de bestanden
    warnings = [(item["code"], item["where"], item["message"]) for item in report if item["severity"] == "warning"]
    if warnings != [(item["code"], item["where"], item["message"]) for item in manifest["warnings"]]:
        problems.append(
            _reason(
                "report_mismatch",
                "Verantwoording",
                "De waarschuwingen in de verantwoording zijn niet die uit de controle vóór het drukken. "
                "Probeer de export opnieuw.",
            )
        )
    if spec is not None:
        problems += _spec_claim_problems(spec, manifest["print_spec"])
    wanted_pages = layout.get("page_count", DEFAULT_BOOK_LAYOUT["page_count"])
    if manifest["page_count"] != wanted_pages:
        problems.append(
            _reason(
                "page_count_mismatch",
                "Boek",
                f"De verantwoording noemt {manifest['page_count']} pagina's, maar de opmaak vraagt er {wanted_pages}. "
                "Probeer de export opnieuw.",
            )
        )
    printed = _printed_images(conn, project_id, scenes, layout, manifest, problems)
    problems += _image_file_problems(files, printed)
    states = _review_states(conn, project_id, [image.id for image, _where in printed])
    for image, where in printed:
        state = states.get(image.id)
        if state is not None:
            problems += [
                _reason(code, where, f"Afbeelding #{image.id}: {message}")
                for severity, code, message in review_findings(state)
                if severity == "error"
            ]
    problems += _pdf_problems(measured, manifest, spec)
    return problems


def _manifest_problem(manifest: Any, project_id: int) -> str:
    """Wat er mis is met de vorm van de verantwoording (de eerste fout), of "" als de vorm klopt."""
    if not isinstance(manifest, dict):
        return "het is geen verzameling gegevens"
    if not storable_json(manifest):
        # Bijvoorbeeld een getal dat oneindig of "geen getal" (NaN) is, of een half teken: de database
        # zou de export dan pas bij het vastleggen weigeren, met een technische fout (controle G-3).
        return (
            "er staat iets in dat niet kan worden bewaard (bijvoorbeeld een getal dat oneindig of geen getal "
            "is, of een teken dat niet kan worden opgeslagen)"
        )
    for key in ("engine_version", "project_id", "page_count"):
        if not _is_int(manifest.get(key)) or manifest[key] < 1:
            return f"'{key}' ontbreekt of is geen positief geheel getal"
    if manifest["project_id"] != project_id:
        return "de verantwoording gaat over een ander project dan de exportpoging"
    if not isinstance(manifest.get("title"), str):
        return "'title' ontbreekt"
    spec = manifest.get("print_spec")
    if not isinstance(spec, dict) or not isinstance(spec.get("product_id"), str):
        return "'print_spec' ontbreekt of noemt geen product"
    if spec.get("version_id") is not None and not _is_int(spec.get("version_id")):
        return "'print_spec.version_id' is ongeldig"
    for key in PRINT_SPEC_PRINTER_FIELDS:
        if not _is_number(spec.get(key)):
            return f"'print_spec.{key}' ontbreekt"
    table = spec.get("spine_table")
    if (
        not isinstance(table, list)
        or not table
        or not all(
            isinstance(row, list) and len(row) == 3 and _is_int(row[0]) and _is_int(row[1]) and _is_number(row[2])
            for row in table
        )
    ):
        return "'print_spec.spine_table' ontbreekt of is ongeldig"
    scenes = manifest.get("scenes")
    if not isinstance(scenes, list):
        return "'scenes' ontbreekt"
    for entry in scenes:
        if (
            not isinstance(entry, dict)
            or not _is_int(entry.get("scene_id"))
            or not _is_int(entry.get("scene_version_no"))
            or not _given_id(entry, "image_id")
            or not _given_text(entry, "image_sha256")
        ):
            return "een scène in 'scenes' is onvolledig"
    cover = manifest.get("cover")
    if (
        not isinstance(cover, dict)
        or not _given_id(cover, "image_id")
        or not _given_text(cover, "image_sha256")
        or not all(_is_number(cover.get(key)) for key in ("width_mm", "height_mm", "spine_mm"))
    ):
        return "'cover' is onvolledig"
    for key in ("interior_pdf", "cover_pdf"):
        claimed = manifest.get(key)
        if (
            not isinstance(claimed, dict)
            or not _is_int(claimed.get("bytes"))
            or not _is_int(claimed.get("pages"))
            or not isinstance(claimed.get("page_sizes_mm"), list)
            or not all(
                isinstance(size, list) and len(size) == 2 and all(_is_number(value) for value in size)
                for size in claimed["page_sizes_mm"]
            )
        ):
            return f"'{key}' is onvolledig"
    warnings = manifest.get("warnings")
    if not isinstance(warnings, list) or not all(
        isinstance(item, dict) and all(isinstance(item.get(name), str) for name in ("code", "where", "message"))
        for item in warnings
    ):
        return "'warnings' is onvolledig"
    return ""


def _report_items(check_report: Any) -> tuple[list[dict], str]:
    """De bevindingen uit het verslag van de controle, plus wat er mis is met de vorm ("" = niets)."""
    if not isinstance(check_report, list):
        return [], "het is geen lijst met bevindingen"
    items: list[dict] = []
    for item in check_report:
        if (
            not isinstance(item, dict)
            or item.get("severity") not in ("error", "warning")
            or not all(isinstance(item.get(name), str) for name in ("code", "where", "message"))
            or not item["code"]
        ):
            return [], "een bevinding is onvolledig"
        found = {name: item[name] for name in ("severity", "code", "where", "message")}
        if not storable_json(found):  # een half teken: de redenen van de poging moeten bewaard kunnen worden
            return [], "een bevinding bevat een teken dat niet kan worden opgeslagen"
        items.append(found)
    return items, ""


def _spec_problems(conn: sqlite3.Connection, version_id: Any) -> tuple[list[dict], PrintSpecVersion | None]:
    """Een definitieve export vraagt de nieuwste maten van de drukker, compleet en door iemand met naam bevestigd."""
    where = "Drukspecificatie"
    if not _is_int(version_id):
        return [
            _reason(
                "spec_missing",
                where,
                "Er zijn nog geen bevestigde maten van de drukker. Bevestig ze bij Drukspecificatie, met de bron.",
            )
        ], None
    row = (
        conn.execute("SELECT * FROM print_spec_versions WHERE id = ?", (version_id,)).fetchone()
        if _is_row_id(version_id)
        else None
    )
    if row is None:
        return [_reason("spec_missing", where, f"De maten van de drukker (versie-id {version_id}) bestaan niet.")], None
    spec = print_spec_version_from_row(row)
    found: list[dict] = []
    if not spec.is_confirmed:
        found.append(
            _reason(
                "spec_unconfirmed",
                where,
                "De maten van de drukker zijn nog niet door een mens bevestigd. Bevestig ze bij Drukspecificatie, "
                "met de bron.",
            )
        )
    elif not _has_visible_text(spec.created_by):
        found.append(
            _reason(
                "spec_without_name",
                where,
                "De maten van de drukker zijn bevestigd zonder de naam van wie dat deed. Bevestig ze opnieuw bij "
                "Drukspecificatie, met je naam.",
            )
        )
    absent = [PRINT_SPEC_FIELDS[key] for key in PRINT_SPEC_PRINTER_FIELDS if key not in spec.data]
    if absent:
        missing = "Bij de vastgelegde maten ontbreekt: " + "; ".join(absent) + "."
        found.append(_reason("spec_incomplete", where, missing))
    latest = _current_print_spec(conn, spec.product_id)
    if latest is not None and latest.id != spec.id:
        found.append(
            _reason(
                "spec_outdated",
                where,
                f"De export gebruikt versie {spec.version_no} van de maten, maar intussen is versie "
                f"{latest.version_no} vastgelegd. Probeer de export opnieuw.",
            )
        )
    return found, spec


def _spec_claim_problems(spec: PrintSpecVersion, claimed: dict) -> list[dict]:
    """Noemt de verantwoording precies de vastgelegde versie en haar maten?"""
    where = "Drukspecificatie"
    if claimed.get("product_id") != spec.product_id or claimed.get("version_id") != spec.id:
        return [
            _reason(
                "spec_mismatch",
                where,
                "De verantwoording noemt een andere versie van de maten van de drukker dan de export. "
                "Probeer de export opnieuw.",
            )
        ]
    differ = [
        label
        for key, label in PRINT_SPEC_FIELDS.items()
        if key in spec.data
        and (not _is_number(claimed.get(key)) or abs(float(claimed[key]) - float(spec.data[key])) > 0.005)
    ]
    if differ:
        return [
            _reason(
                "spec_mismatch",
                where,
                "De verantwoording noemt andere maten dan de vastgelegde versie: " + "; ".join(differ) + ". "
                "Probeer de export opnieuw.",
            )
        ]
    return []


def _layout_problems(conn: sqlite3.Connection, project_id: int, version_id: Any) -> tuple[list[dict], dict]:
    """De export hoort bij de huidige opmaak van dit project. Geeft ook de opmaak die nu geldt."""
    where = "Opmaak"
    current = _current_layout(conn, project_id)
    data = current.data if current is not None else DEFAULT_BOOK_LAYOUT
    if version_id is None:
        if current is None:
            return [], data
        return [
            _reason(
                "layout_outdated",
                where,
                f"De export noemt geen opmaakversie, maar de opmaak van dit boek is opgeslagen (versie "
                f"{current.version_no}). Probeer de export opnieuw.",
            )
        ], data
    row = (
        conn.execute("SELECT project_id FROM book_layout_versions WHERE id = ?", (version_id,)).fetchone()
        if _is_row_id(version_id)
        else None
    )
    if row is None or row["project_id"] != project_id:
        return [_reason("layout_invalid", where, "Deze opmaakversie hoort niet bij dit project.")], data
    if current is None or current.id != version_id:
        now = f" (nu versie {current.version_no})" if current is not None else ""
        return [
            _reason(
                "layout_outdated",
                where,
                f"De opmaak is gewijzigd terwijl de export werd gemaakt{now}. Probeer de export opnieuw.",
            )
        ], data
    return [], data


def _printed_images(
    conn: sqlite3.Connection,
    project_id: int,
    scenes: list[Scene],
    layout: dict,
    manifest: dict,
    problems: list[dict],
) -> list[tuple[ImageRecord, str]]:
    """De beelden die volgens de verantwoording in het boek komen, nagekeken tegen wat er nu gekozen is.

    Vult ``problems`` aan; geeft de beelden terug die kloppen, met waar ze staan ("Scène 2: …", "Omslag").
    Er wordt nooit stilletjes een ander beeld gedrukt dan de mens koos: een ander beeld is een fout.
    """
    selected = {
        image.scene_id: image
        for image in list_images(conn, project_id, kind="generated", status="selected")
        if image.scene_id is not None
    }
    current = [(scene.id, scene.version_no) for scene in scenes]
    claimed = [(entry["scene_id"], entry["scene_version_no"]) for entry in manifest["scenes"]]
    if claimed != current:
        problems.append(
            _reason(
                "scenes_changed",
                "Boek",
                "De verantwoording noemt andere scènes (of andere versies) dan er nu in het boek staan. "
                "Probeer de export opnieuw.",
            )
        )
    by_id = {scene.id: scene for scene in scenes}
    printed: list[tuple[ImageRecord, str]] = []
    for entry in manifest["scenes"]:
        scene = by_id.get(entry["scene_id"])
        if scene is None:
            continue  # al gemeld als "scenes_changed"
        where = f"Scène {scene.position}: {scene.title}"
        image = selected.get(scene.id)
        if image is None:
            problems.append(_reason("image_missing", where, "Er is voor deze scène geen gekozen illustratie (meer)."))
        elif entry["image_id"] != image.id or entry["image_sha256"] != image.sha256:
            problems.append(
                _reason(
                    "image_not_as_chosen",
                    where,
                    f"De verantwoording noemt een ander beeld dan de gekozen illustratie (afbeelding #{image.id}). "
                    "Probeer de export opnieuw.",
                )
            )
        else:
            printed.append((image, where))

    cover, why = _expected_cover(conn, project_id, layout, scenes, selected)
    claimed_cover = manifest["cover"]
    if cover is None:
        problems.append(_reason("cover_image_missing", "Omslag", why))
    elif claimed_cover["image_id"] != cover.id or claimed_cover["image_sha256"] != cover.sha256:
        problems.append(
            _reason(
                "cover_not_as_chosen",
                "Omslag",
                f"De verantwoording noemt een ander omslagbeeld dan het gekozen beeld (afbeelding #{cover.id}). "
                "Probeer de export opnieuw.",
            )
        )
    elif all(image.id != cover.id for image, _where in printed):
        printed.append((cover, "Omslag"))
    return printed


def _expected_cover(
    conn: sqlite3.Connection,
    project_id: int,
    layout: dict,
    scenes: list[Scene],
    selected: dict[int, ImageRecord],
) -> tuple[ImageRecord | None, str]:
    """Het beeld dat op het omslag hoort, of ``None`` met de reden. Dezelfde regel als in de engine:
    zonder eigen keuze de illustratie van de eerste scène die er een heeft, anders precies het gekozen beeld."""
    chosen = (layout.get("cover") or {}).get("image_id")
    if chosen is None:
        image = next((selected[scene.id] for scene in scenes if scene.id in selected), None)
        if image is None:
            return None, "Er is geen beeld voor het omslag: geen gekozen illustratie en geen eigen omslagbeeld."
        return image, ""
    row = conn.execute("SELECT project_id, is_archived, status FROM images WHERE id = ?", (chosen,)).fetchone()
    if row is None or row["project_id"] != project_id or row["is_archived"]:
        return None, (
            "Het beeld dat voor het omslag is gekozen, is gearchiveerd of bestaat niet meer. Er wordt niet "
            "stilletjes een ander beeld gebruikt: kies bij de opmaak een ander omslagbeeld."
        )
    if row["status"] == "rejected":
        return None, "Het beeld dat voor het omslag is gekozen, is afgekeurd. Kies bij de opmaak een ander omslagbeeld."
    return get_image(conn, chosen), ""


def _image_file_problems(files: FileStore, printed: list[tuple[ImageRecord, str]]) -> list[dict]:
    """Is elk bestand nog precies het geïmporteerde bestand (hash)? Dit leest elk bestand helemaal."""
    states: dict[tuple[str, str], str] = {}
    found: list[dict] = []
    for image, where in printed:
        key = (image.sha256, image.file_ext)
        if key not in states:
            try:
                states[key] = files.check(image.sha256, image.file_ext)
            except (OSError, ValidationError):
                states[key] = "unreadable"
        if states[key] != "ok":
            found.append(
                _reason(
                    "image_file_changed",
                    where,
                    "Het bestand van dit beeld ontbreekt of is niet meer precies het bestand dat is geïmporteerd. "
                    "Importeer het opnieuw en kies het daarna.",
                )
            )
    return found


def _pdf_problems(
    measured: dict[str, PdfMeasurement | None], manifest: dict, spec: PrintSpecVersion | None
) -> list[dict]:
    """Kloppen de nagemeten bestanden met de maten van de drukker én met wat de verantwoording zegt?"""
    found: list[dict] = []
    page_count = manifest["page_count"]
    interior, cover = measured.get("interior"), measured.get("cover")
    if interior is not None:
        found += _claim_problems("interior", interior, manifest["interior_pdf"])
        if interior.page_count != page_count:
            found.append(
                _reason(
                    "pdf_page_count",
                    "PDF binnenwerk",
                    f"Binnenwerk: het PDF-bestand heeft {interior.page_count} pagina's in plaats van {page_count}.",
                )
            )
        if spec is not None and "page_width_mm" in spec.data and "page_height_mm" in spec.data:
            found += _size_problems("Binnenwerk", interior, spec.data["page_width_mm"], spec.data["page_height_mm"])
    if cover is not None:
        found += _claim_problems("cover", cover, manifest["cover_pdf"])
        if cover.page_count != 1:
            found.append(
                _reason(
                    "pdf_page_count",
                    "PDF omslag",
                    f"Omslag: het PDF-bestand heeft {cover.page_count} pagina's in plaats van 1.",
                )
            )
        if spec is not None and "cover_base_width_mm" in spec.data and "cover_height_mm" in spec.data:
            width, problem = _cover_width(spec, manifest)
            if problem is not None:
                found.append(problem)
            else:
                found += _size_problems("Omslag", cover, width, spec.data["cover_height_mm"])
    return found


def _cover_width(spec: PrintSpecVersion, manifest: dict) -> tuple[float, dict | None]:
    """De breedte van het omslag bij dit aantal pagina's: de basisbreedte (vastgelegd) plus wat de rug
    dikker is dan de dunste rug. De tabel met rugdiktes komt uit de verantwoording; de kern rekent na
    of de rug en de breedte die de verantwoording noemt, bij die tabel en dit aantal pagina's horen."""
    table = manifest["print_spec"]["spine_table"]
    page_count = manifest["page_count"]
    spine = float(next((row[2] for row in table if page_count <= row[1]), table[-1][2]))
    width = float(spec.data["cover_base_width_mm"]) + (spine - float(table[0][2]))
    claimed = manifest["cover"]
    if abs(float(claimed["spine_mm"]) - spine) > 0.005 or abs(float(claimed["width_mm"]) - width) > 0.01:
        return width, _reason(
            "cover_width_mismatch",
            "Omslag",
            f"De verantwoording noemt een andere rugdikte of omslagbreedte dan bij {page_count} pagina's hoort "
            f"(rug {spine:g} mm, omslag {width:.2f} mm breed). Probeer de export opnieuw.",
        )
    return width, None


def _size_problems(what: str, measurement: PdfMeasurement, width: float, height: float) -> list[dict]:
    wrong = [
        (number, page_width, page_height)
        for number, (page_width, page_height) in enumerate(measurement.page_sizes_mm, start=1)
        if abs(page_width - width) > PDF_SIZE_TOLERANCE_MM or abs(page_height - height) > PDF_SIZE_TOLERANCE_MM
    ]
    if not wrong:
        return []
    number, page_width, page_height = wrong[0]
    more = f" (en nog {len(wrong) - 1} andere)" if len(wrong) > 1 else ""
    return [
        _reason(
            "pdf_page_size",
            f"PDF {what.lower()}",
            f"{what}: pagina {number}{more} is {page_width:.2f} × {page_height:.2f} mm in plaats van "
            f"{width:.2f} × {height:.2f} mm.",
        )
    ]


def _claim_problems(part: str, measurement: PdfMeasurement, claimed: dict) -> list[dict]:
    """Beschrijft de verantwoording precies dit bestand (grootte, aantal pagina's, paginamaten)?"""
    label = EXPORT_PARTS[part]
    details: list[str] = []
    if claimed["bytes"] != measurement.byte_size:
        details.append(f"{measurement.byte_size} bytes in plaats van {claimed['bytes']}")
    if claimed["pages"] != measurement.page_count:
        details.append(f"{measurement.page_count} pagina's in plaats van {claimed['pages']}")
    sizes = [(float(width), float(height)) for width, height in claimed["page_sizes_mm"]]

    def near(one: tuple[float, float], other: tuple[float, float]) -> bool:
        return abs(one[0] - other[0]) <= 0.011 and abs(one[1] - other[1]) <= 0.011  # afgerond op 0,01 mm

    measured_sizes = measurement.page_sizes_mm
    if any(not any(near(size, other) for other in sizes) for size in measured_sizes) or any(
        not any(near(size, other) for other in measured_sizes) for size in sizes
    ):
        details.append("andere paginamaten")
    if not details:
        return []
    return [
        _reason(
            "pdf_not_as_reported",
            f"PDF {label.lower()}",
            f"{label}: het bestand is niet het bestand dat de verantwoording beschrijft ({'; '.join(details)}). "
            "Probeer de export opnieuw.",
        )
    ]


# ----------------------------------------------------------------------------
# Exportpogingen: lezen en afsluiten (binnen een lopende transactie)
# ----------------------------------------------------------------------------


def _attempt_id(attempt: Any) -> int:
    if isinstance(attempt, ExportAttempt):
        return attempt.id
    if _is_int(attempt):
        return attempt
    raise ValidationError("Geef de exportpoging op (de poging zelf of haar nummer).")


def _get_attempt(conn: sqlite3.Connection, attempt_id: int) -> ExportAttempt:
    row = (
        conn.execute("SELECT * FROM export_attempts WHERE id = ?", (attempt_id,)).fetchone()
        if _is_row_id(attempt_id)
        else None
    )
    return export_attempt_from_row(require_row(row, f"Exportpoging {attempt_id}"))


def _open_attempt(conn: sqlite3.Connection, attempt_id: int) -> ExportAttempt:
    """De poging, als die nog open is. Een afgesloten poging ligt vast (ook in de database, migratie 0005)."""
    attempt = _get_attempt(conn, attempt_id)
    if attempt.status != "open":
        state = EXPORT_ATTEMPT_STATUSES.get(attempt.status, attempt.status).lower()
        raise ValidationError(
            f"Exportpoging #{attempt.id} is al afgesloten ({state}). Begin een nieuwe poging; er is niets vastgelegd."
        )
    return attempt


def _close_attempt(conn: sqlite3.Connection, attempt: ExportAttempt, status: str, reasons: list[dict]) -> ExportAttempt:
    """Sluit een open poging af als "blocked" of "failed", met de redenen, en schrijf dat in het logboek."""
    conn.execute(
        "UPDATE export_attempts SET status = ?, reasons = ?, closed_at = ? WHERE id = ? AND status = 'open'",
        (status, to_json(reasons), utc_now(), attempt.id),
    )
    first = reasons[0]["message"]
    summary = first if len(reasons) == 1 else f"{first} (en nog {len(reasons) - 1} andere)"
    record_event(
        conn,
        project_id=attempt.project_id,
        action="book.export_blocked" if status == "blocked" else "book.export_failed",
        subject_type="export_attempt",
        subject_id=attempt.id,
        details={"label": f"poging #{attempt.id}", "reason": _short(summary, 400), "count": len(reasons)},
        actor=attempt.created_by,
    )
    return _get_attempt(conn, attempt.id)


def _clean_reasons(reasons: Any) -> list[dict]:
    """Redenen in vaste vorm: ``{"code", "where", "message"}``, met minstens één reden met uitleg."""
    if not isinstance(reasons, (list, tuple)) or not reasons:
        raise ValidationError("Geef minstens één reden op waarom de export is tegengehouden.")
    clean: list[dict] = []
    for item in reasons:
        message = clean_text(item.get("message")) if isinstance(item, dict) else ""
        if not message:
            raise ValidationError("Elke reden om een export tegen te houden heeft een uitleg nodig.")
        clean.append(
            _reason(clean_text(item.get("code")) or "blocked", clean_text(item.get("where")) or "Boek", message)
        )
    return clean


def _pdf_users(conn: sqlite3.Connection, sha256: str) -> dict[int, list[int]]:
    """Per project de exports (ook gearchiveerde) die dit PDF-bestand gebruiken: ``{project_id: [ids]}``."""
    users: dict[int, list[int]] = {}
    for row in conn.execute(
        "SELECT project_id, id FROM book_exports WHERE interior_sha256 = ? OR cover_sha256 = ? ORDER BY project_id, id",
        (sha256, sha256),
    ):
        users.setdefault(int(row["project_id"]), []).append(int(row["id"]))
    return users


def _record_pdf_repairs(
    conn: sqlite3.Connection,
    stored: StoredPdf,
    problem: str,
    *,
    attempt: ExportAttempt,
    export_id: int,
    users_before: dict[int, list[int]],
) -> None:
    """Leg een hersteld PDF-bestand vast in het logboek van elk project waarvan exports het gebruiken.

    Zoals bij beelden (images._record_repairs): elk logboek noemt alleen zijn eigen exports.
    """
    own = attempt.project_id
    for project_id in sorted({own, *users_before}):
        if project_id == own:
            if problem == "missing" and not users_before.get(own):
                continue  # voor dit project is het gewoon een nieuw bestand
            subject_id, export_ids = export_id, [*users_before.get(own, []), export_id]
        else:
            subject_id, export_ids = users_before[project_id][0], users_before[project_id]
        record_file_repair(
            conn,
            project_id=project_id,
            sha256=stored.sha256,
            file_ext=PDF_EXTENSION,
            problem=problem,
            subject_type="book_export",
            subject_id=subject_id,
            details={"export_ids": export_ids},
            actor=attempt.created_by,
        )


# ----------------------------------------------------------------------------
# Kleine hulpjes
# ----------------------------------------------------------------------------


def confirmed_by_name(version: PrintSpecVersion | None) -> bool:
    """Telt deze versie van de maten als bevestigd? Alleen met de naam van wie bevestigde (bevinding O2).

    Een bevestiging zonder naam kan sinds migratie 0005 niet meer worden vastgelegd; een oudere telt niet.
    """
    return version is not None and version.is_confirmed and _has_visible_text(version.created_by)


def _reason(code: str, where: str, message: str) -> dict:
    return {"code": code, "where": where, "message": message}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


#: De gehele getallen die SQLite kan bewaren (64 bits, met teken). Een id daarbuiten kan niet bestaan; de
#: database kan er niet eens naar zoeken (een OverflowError in plaats van "bestaat niet", controle G-3).
_SQLITE_INTEGERS = range(-(2**63), 2**63)


def _is_row_id(value: Any) -> bool:
    """Kan de database naar dit id zoeken (een geheel getal dat SQLite kan bewaren)?"""
    return _is_int(value) and value in _SQLITE_INTEGERS


def _is_number(value: Any) -> bool:
    """Een eindig getal (geen ``True``/``False``, geen NaN, niet oneindig, niet te groot voor een kommagetal)."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:  # een geheel getal met honderden cijfers
        return False


def _given_id(data: dict, key: str) -> bool:
    """Staat ``key`` in ``data``, met ``None`` (= niet van toepassing) of een geheel getal?

    Een sleutel die helemaal ontbreekt, telt niet als ``None``: dan is de verantwoording onvolledig.
    """
    return key in data and (data[key] is None or _is_int(data[key]))


def _given_text(data: dict, key: str) -> bool:
    """Zoals ``_given_id``, voor een tekst (bijvoorbeeld een hash)."""
    return key in data and (data[key] is None or isinstance(data[key], str))


def _has_visible_text(text: Any) -> bool:
    """Staat er minstens één zichtbaar teken in: een letter, cijfer, leesteken of symbool?

    Spaties, regeleinden, onzichtbare stuurtekens en losse accenten tellen niet.
    """
    return isinstance(text, str) and any(unicodedata.category(char)[0] in "LNPS" for char in text)


def _person(actor: Any, doing: str) -> str:
    """De naam van wie iets doet dat met naam wordt vastgelegd. Leeg = ``ValidationError``."""
    name = " ".join(clean_text(actor).split())
    if not _has_visible_text(name):
        raise ValidationError(
            f"Vul eerst je naam in: bij {doing} wordt vastgelegd wie dat deed. Er is niets vastgelegd."
        )
    if len(name) > MAX_NAME_LENGTH:
        raise ValidationError(f"Je naam mag hooguit {MAX_NAME_LENGTH} tekens lang zijn.")
    return name


def _short(text: str, limit: int) -> str:
    """Eén regel van hooguit ``limit`` tekens, voor in een melding."""
    line = " ".join(str(text).split())
    return line if len(line) <= limit else line[: limit - 1].rstrip() + "…"


# ----------------------------------------------------------------------------
# PDF nameten, zonder de engine en zonder pypdf
# ----------------------------------------------------------------------------
#
# De kern mag de engine, ReportLab en pypdf niet gebruiken. Daarom een eigen, kleine lezer die
# alleen leest wat de exportpoort nodig heeft: de klassieke opbouw van een PDF-bestand
# (kruisverwijzingstabel, trailer, catalogus, paginaboom) en per pagina de paginamaat. Zo meet de
# kern de echte bytes zelf na, in plaats van te vertrouwen op wat de engine erover zegt.
#
# Bewust beperkt: een bestand met een andere opbouw (kruisverwijzingen in een stroom, beveiliging)
# weigert hij met een duidelijke reden. De engine maakt die vormen niet (ReportLab schrijft PDF 1.4
# met een gewone tabel). De inhoud van de pagina's (tekst, beelden, lettertypen) leest hij niet.

_PDF_TAIL_BYTES = 2048
_PDF_MAX_DEPTH = 64
_PDF_MAX_XREF_SECTIONS = 32
_PDF_MAX_PAGES = 10_000
_PDF_POINTS_TO_MM = 25.4 / 72
#: Zoveel (in punten) mag een snijvlak (CropBox, TrimBox, …) afwijken van de paginamaat; als in de engine.
_PDF_BOX_TOLERANCE_PT = 0.01

_PDF_SPACE_RE = re.compile(rb"(?:[\x00\t\n\x0c\r ]+|%[^\r\n]*)*")
_PDF_NUMBER_RE = re.compile(rb"[+-]?(?:\d+\.\d*|\.\d+|\d+)")
_PDF_REF_RE = re.compile(rb"[\x00\t\n\x0c\r ]+(\d+)[\x00\t\n\x0c\r ]+R(?=[\x00\t\n\x0c\r ()<>\[\]{}/%]|$)")
_PDF_NAME_RE = re.compile(rb"/([^\x00\t\n\x0c\r ()<>\[\]{}/%]*)")
_PDF_HEX_RE = re.compile(rb"<([0-9A-Fa-f\x00\t\n\x0c\r ]*)>")
_PDF_STRING_RE = re.compile(rb"[()\\]")
_PDF_OBJ_RE = re.compile(rb"(\d+)[\x00\t\n\x0c\r ]+(\d+)[\x00\t\n\x0c\r ]+obj(?=[\x00\t\n\x0c\r ()<>\[\]{}/%])")
_PDF_STARTXREF_RE = re.compile(rb"startxref[\x00\t\n\x0c\r ]+(\d+)")
_PDF_XREF_HEADER_RE = re.compile(rb"(\d+)[ \t]+(\d+)")
_PDF_XREF_ENTRY_RE = re.compile(rb"[\x00\t\n\x0c\r ]*(\d{10})[ ](\d{5})[ ]([nf])")
_PDF_DELIMITERS = b"\x00\t\n\x0c\r ()<>[]{}/%"


class _PdfName(str):
    """Een naam in een PDF-bestand (``/Type``), zonder de schuine streep."""


@dataclass(frozen=True)
class _PdfRef:
    number: int
    generation: int


class _PdfError(Exception):
    """Intern: dit bestand kan de kern niet nalezen. De tekst zegt waarom, in gewone taal."""


def measure_pdf(data: bytes) -> PdfMeasurement:
    """Tel de pagina's van een PDF-bestand en meet het formaat van elke pagina (MediaBox), in millimeters.

    Een bestand dat de kern niet kan nalezen, of met een gedraaide pagina, een schaalfactor of een
    afwijkend snijvlak, geeft een ``ValidationError`` met de reden. Zie de uitleg hierboven.
    """
    if not isinstance(data, bytes):
        raise ValidationError("Dit is geen PDF-bestand.")
    if len(data) > MAX_PDF_BYTES:
        raise ValidationError(f"Het PDF-bestand is groter dan {MAX_PDF_BYTES // (1024 * 1024)} MB.")
    try:
        sizes = _PdfReader(data).page_sizes()
    except _PdfError as exc:
        raise ValidationError(f"Het PDF-bestand is niet na te lezen: {exc}.") from None
    except RecursionError:
        raise ValidationError("Het PDF-bestand is niet na te lezen: het is te diep genest.") from None
    return PdfMeasurement(byte_size=len(data), page_count=len(sizes), page_sizes_mm=tuple(sizes))


class _PdfReader:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.offsets: dict[int, int | None] = {}  # objectnummer -> plek in het bestand (None = vrij)
        self.cache: dict[int, Any] = {}
        if not data.startswith(b"%PDF-"):
            raise _PdfError("het begint niet met %PDF-")
        tail = data[max(0, len(data) - _PDF_TAIL_BYTES) :]
        if b"%%EOF" not in tail:
            raise _PdfError("het einde (%%EOF) ontbreekt; het bestand is misschien niet compleet")
        marker = tail.rfind(b"startxref")
        match = _PDF_STARTXREF_RE.match(tail, marker) if marker >= 0 else None
        if match is None:
            raise _PdfError("de verwijzing naar de kruisverwijzingstabel (startxref) ontbreekt")
        self.trailer = self._read_xref_chain(int(match.group(1)))

    # ------------------------------------------------------------ opbouw

    def _read_xref_chain(self, offset: int) -> dict:
        newest: dict | None = None
        seen: set[int] = set()
        next_offset: int | None = offset
        while next_offset is not None:
            if next_offset in seen or len(seen) >= _PDF_MAX_XREF_SECTIONS:
                raise _PdfError("de kruisverwijzingstabellen verwijzen in een kring naar elkaar")
            seen.add(next_offset)
            trailer = self._read_xref_section(next_offset)
            if "Encrypt" in trailer:
                raise _PdfError("het bestand is beveiligd")
            if "XRefStm" in trailer:
                raise _PdfError("het bestand bewaart kruisverwijzingen in een stroom; die vorm leest de kern niet")
            newest = newest if newest is not None else trailer
            previous = trailer.get("Prev")
            if previous is None:
                next_offset = None
            elif _is_int(previous) and previous >= 0:
                next_offset = previous
            else:
                raise _PdfError("de verwijzing naar een eerdere kruisverwijzingstabel is ongeldig")
        assert newest is not None
        return newest

    def _read_xref_section(self, offset: int) -> dict:
        data = self.data
        if offset >= len(data):
            raise _PdfError("de kruisverwijzingstabel staat buiten het bestand")
        pos = self._skip(offset)
        if not data.startswith(b"xref", pos):
            if _PDF_OBJ_RE.match(data, pos):
                raise _PdfError(
                    "het bestand bewaart kruisverwijzingen in een stroom (PDF 1.5 of nieuwer); "
                    "die vorm leest de kern niet"
                )
            raise _PdfError("op de plek van de kruisverwijzingstabel staat iets anders")
        pos += len(b"xref")
        while True:
            pos = self._skip(pos)
            if data.startswith(b"trailer", pos):
                pos += len(b"trailer")
                break
            header = _PDF_XREF_HEADER_RE.match(data, pos)
            if header is None:
                raise _PdfError("de kruisverwijzingstabel is beschadigd")
            first, count = int(header.group(1)), int(header.group(2))
            pos = header.end()
            if count * 18 > len(data) - pos:
                raise _PdfError("de kruisverwijzingstabel is beschadigd")
            for number in range(first, first + count):
                entry = _PDF_XREF_ENTRY_RE.match(data, pos)
                if entry is None:
                    raise _PdfError("de kruisverwijzingstabel is beschadigd")
                pos = entry.end()
                if number not in self.offsets:  # een nieuwere tabel gaat voor
                    self.offsets[number] = int(entry.group(1)) if entry.group(3) == b"n" else None
        trailer, _ = self._value(pos, 0)
        if not isinstance(trailer, dict):
            raise _PdfError("de trailer is beschadigd")
        return trailer

    # ------------------------------------------------------------ waarden

    def _skip(self, pos: int) -> int:
        """Sla witruimte en commentaar over."""
        match = _PDF_SPACE_RE.match(self.data, pos)
        return match.end() if match else pos

    def _value(self, pos: int, depth: int) -> tuple[Any, int]:
        if depth > _PDF_MAX_DEPTH:
            raise _PdfError("het bestand is te diep genest")
        data = self.data
        pos = self._skip(pos)
        if pos >= len(data):
            raise _PdfError("het bestand houdt onverwacht op")
        if data.startswith(b"<<", pos):
            result: dict[str, Any] = {}
            pos += 2
            while True:
                pos = self._skip(pos)
                if data.startswith(b">>", pos):
                    return result, pos + 2
                key, pos = self._value(pos, depth + 1)
                if not isinstance(key, _PdfName):
                    raise _PdfError("een sleutel in een woordenboek is geen naam")
                result[str(key)], pos = self._value(pos, depth + 1)
        char = data[pos : pos + 1]
        if char == b"[":
            items: list[Any] = []
            pos += 1
            while True:
                pos = self._skip(pos)
                if data.startswith(b"]", pos):
                    return items, pos + 1
                item, pos = self._value(pos, depth + 1)
                items.append(item)
        if char == b"(":
            return self._literal_string(pos)
        if char == b"<":
            match = _PDF_HEX_RE.match(data, pos)
            if match is None:
                raise _PdfError("een tekst in hexadecimale vorm is beschadigd")
            return bytes(match.group(1)), match.end()
        if char == b"/":
            match = _PDF_NAME_RE.match(data, pos)
            assert match is not None  # "/" alleen is ook een (lege) naam
            name = re.sub(rb"#([0-9A-Fa-f]{2})", lambda hit: bytes([int(hit.group(1), 16)]), match.group(1))
            return _PdfName(name.decode("latin-1")), match.end()
        number = _PDF_NUMBER_RE.match(data, pos)
        if number is not None:
            text = number.group(0)
            if b"." in text:
                return float(text), number.end()
            reference = _PDF_REF_RE.match(data, number.end()) if text[:1] not in b"+-" else None
            if reference is not None:
                return _PdfRef(int(text), int(reference.group(1))), reference.end()
            return int(text), number.end()
        for word, value in ((b"true", True), (b"false", False), (b"null", None)):
            end = pos + len(word)
            if data.startswith(word, pos) and (end >= len(data) or data[end : end + 1] in _PDF_DELIMITERS):
                return value, end
        raise _PdfError(f"er staat iets onverwachts op positie {pos}")

    def _literal_string(self, pos: int) -> tuple[bytes, int]:
        depth = 0
        index = pos
        while True:
            hit = _PDF_STRING_RE.search(self.data, index)
            if hit is None:
                raise _PdfError("een tekst tussen haakjes is niet afgesloten")
            char = hit.group(0)
            index = hit.end()
            if char == b"\\":
                index += 1  # het volgende teken hoort bij de tekst
            elif char == b"(":
                depth += 1
            else:
                depth -= 1
                if depth == 0:
                    return self.data[pos + 1 : index - 1], index

    def _object(self, number: int) -> Any:
        if number in self.cache:
            return self.cache[number]
        offset = self.offsets.get(number)
        if offset is None or offset >= len(self.data):
            raise _PdfError(f"object {number} ontbreekt")
        match = _PDF_OBJ_RE.match(self.data, self._skip(offset))
        if match is None or int(match.group(1)) != number:
            raise _PdfError(f"object {number} staat niet op de plek die de kruisverwijzingstabel noemt")
        value, _ = self._value(match.end(), 0)
        self.cache[number] = value
        return value

    def _resolve(self, value: Any) -> Any:
        for _hop in range(32):
            if not isinstance(value, _PdfRef):
                return value
            value = self._object(value.number)
        raise _PdfError("verwijzingen naar objecten vormen een kring")

    # ------------------------------------------------------------ pagina's

    def page_sizes(self) -> list[tuple[float, float]]:
        root = self._resolve(self.trailer.get("Root"))
        if not isinstance(root, dict) or root.get("Type") != "Catalog":
            raise _PdfError("de catalogus van het bestand ontbreekt")
        pages = root.get("Pages")
        top = self._resolve(pages)
        if not isinstance(top, dict) or top.get("Type") != "Pages":
            raise _PdfError("de paginaboom ontbreekt")
        sizes: list[tuple[float, float]] = []
        self._walk(pages, {}, sizes, set(), 0)
        count = self._resolve(top.get("Count"))
        if not _is_int(count) or count != len(sizes):
            raise _PdfError(f"de paginaboom noemt {count} pagina's, maar bevat er {len(sizes)}")
        if not sizes:
            raise _PdfError("het bestand heeft geen pagina's")
        return sizes

    def _walk(self, node_value: Any, inherited: dict, sizes: list, seen: set[int], depth: int) -> None:
        if depth > _PDF_MAX_DEPTH:
            raise _PdfError("de paginaboom is te diep genest")
        if isinstance(node_value, _PdfRef):
            if node_value.number in seen:
                raise _PdfError("de paginaboom bevat een kring")
            seen.add(node_value.number)
        node = self._resolve(node_value)
        if not isinstance(node, dict):
            raise _PdfError("een onderdeel van de paginaboom is beschadigd")
        attributes = {**inherited, **{key: node[key] for key in ("MediaBox", "CropBox", "Rotate") if key in node}}
        kind = node.get("Type")
        if kind == "Pages":
            kids = self._resolve(node.get("Kids"))
            if not isinstance(kids, list):
                raise _PdfError("een onderdeel van de paginaboom heeft geen lijst met pagina's")
            for kid in kids:
                self._walk(kid, attributes, sizes, seen, depth + 1)
        elif kind == "Page":
            if len(sizes) >= _PDF_MAX_PAGES:
                raise _PdfError("het bestand heeft te veel pagina's")
            sizes.append(self._page_size(node, attributes, len(sizes) + 1))
        else:
            raise _PdfError("een onderdeel van de paginaboom is geen pagina")

    def _page_size(self, page: dict, attributes: dict, number: int) -> tuple[float, float]:
        media = self._box(attributes.get("MediaBox"))
        if media is None:
            raise _PdfError(f"pagina {number} heeft geen geldige paginamaat (MediaBox)")
        for name in ("CropBox", "BleedBox", "TrimBox", "ArtBox"):
            value = attributes.get(name) if name == "CropBox" else page.get(name)
            if value is None:
                continue
            box = self._box(value)
            if box is None or any(abs(one - other) > _PDF_BOX_TOLERANCE_PT for one, other in zip(box, media)):
                raise _PdfError(f"pagina {number} heeft een afwijkend snijvlak ({name})")
        rotate = self._resolve(attributes.get("Rotate", 0))
        if not _is_number(rotate) or float(rotate) % 360 != 0:
            raise _PdfError(f"pagina {number} is gedraaid")
        unit = self._resolve(page.get("UserUnit", 1))
        if not _is_number(unit) or abs(float(unit) - 1) > 1e-9:
            raise _PdfError(f"pagina {number} heeft een schaalfactor (UserUnit)")
        left, bottom, right, top = media
        return (
            round((right - left) * _PDF_POINTS_TO_MM, 4),
            round((top - bottom) * _PDF_POINTS_TO_MM, 4),
        )

    def _box(self, value: Any) -> tuple[float, float, float, float] | None:
        """Een rechthoek ``[x1 y1 x2 y2]`` als (links, onder, rechts, boven), of ``None`` als hij ongeldig is."""
        box = self._resolve(value)
        if not isinstance(box, list) or len(box) != 4:
            return None
        numbers = [self._resolve(item) for item in box]
        if not all(_is_number(item) for item in numbers):
            return None
        x1, y1, x2, y2 = (float(item) for item in numbers)
        left, right, bottom, top = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
        if right - left <= 0 or top - bottom <= 0:
            return None
        return left, bottom, right, top


# ----------------------------------------------------------------------------
# Controle van de invoer
# ----------------------------------------------------------------------------


def normalize_layout(data: Any) -> dict:
    """Maak een opmaakdocument compleet en controleer het.

    Ontbrekende instellingen krijgen de standaardwaarde, zodat een opgeslagen document altijd
    dezelfde vaste vorm heeft. Onbekende instellingen en ongeldige waarden worden geweigerd.
    """
    if not isinstance(data, dict):
        raise ValidationError("De opmaak moet uit instellingen met waarden bestaan.")
    _reject_unknown(data, DEFAULT_BOOK_LAYOUT, "de opmaak")

    clean: dict = {
        "page_count": _whole_number(data.get("page_count", DEFAULT_BOOK_LAYOUT["page_count"]), "Het aantal pagina's"),
        "font_size": _whole_number(data.get("font_size", DEFAULT_BOOK_LAYOUT["font_size"]), "De lettergrootte"),
        "title": _one_line(data.get("title"), "De titel"),
        "subtitle": _one_line(data.get("subtitle"), "De ondertitel"),
        "dedication": _book_text(data.get("dedication"), "De opdracht"),
        "closing_text": _book_text(data.get("closing_text"), "De slottekst"),
        "back_text": _book_text(data.get("back_text"), "De tekst op de achterkant"),
    }
    if clean["page_count"] > MAX_PAGE_COUNT:
        raise ValidationError(f"Het aantal pagina's mag hooguit {MAX_PAGE_COUNT} zijn.")
    if clean["font_size"] not in LAYOUT_FONT_SIZES:
        allowed = ", ".join(str(size) for size in LAYOUT_FONT_SIZES)
        raise ValidationError(f"De lettergrootte moet een van deze waarden zijn: {allowed}.")
    clean.update(_typography(data))

    cover_in = data.get("cover", {})
    if not isinstance(cover_in, dict):
        raise ValidationError("De instellingen van het omslag zijn ongeldig.")
    cover_default = DEFAULT_BOOK_LAYOUT["cover"]
    _reject_unknown(cover_in, cover_default, "het omslag")
    image_id = cover_in.get("image_id")
    color = clean_text(cover_in.get("color", cover_default["color"]))
    if not _HEX_COLOR_RE.match(color):
        raise ValidationError("De kleur van het omslag moet een kleurcode zijn zoals #22304A.")
    clean["cover"] = {
        "image_id": None if image_id is None else _whole_number(image_id, "Het omslagbeeld"),
        "layout": _choice(cover_in.get("layout", cover_default["layout"]), COVER_LAYOUTS, "de indeling van het omslag"),
        "color": color.upper(),
        "title_place": _choice(
            cover_in.get("title_place", cover_default["title_place"]), LAYOUT_TEXT_PLACES, "de plaats van de titel"
        ),
        "title_style": _choice(
            cover_in.get("title_style", cover_default["title_style"]), LAYOUT_TEXT_STYLES, "de stijl van de titel"
        ),
    }

    scenes_in = data.get("scenes", {})
    if not isinstance(scenes_in, dict):
        raise ValidationError("De opmaak per scène is ongeldig.")
    scenes: dict[str, dict] = {}
    for key, value in scenes_in.items():
        scene_id = _whole_number(key, "Het nummer van een scène")
        if not isinstance(value, dict):
            raise ValidationError(f"De opmaak van scène {scene_id} is ongeldig.")
        _reject_unknown(value, DEFAULT_SCENE_LAYOUT, f"scène {scene_id}")
        merged = {**DEFAULT_SCENE_LAYOUT, **value}
        scenes[str(scene_id)] = {
            "template": _choice(merged["template"], LAYOUT_TEMPLATES, "de indeling van een scène"),
            "text_page": _choice(merged["text_page"], LAYOUT_TEXT_PAGES, "de pagina van de tekst"),
            "text_place": _choice(merged["text_place"], LAYOUT_TEXT_PLACES, "de plaats van de tekst"),
            "text_style": _choice(merged["text_style"], LAYOUT_TEXT_STYLES, "de stijl van de tekst"),
            "text_zone": None
            if merged["text_zone"] is None
            else _text_zone(merged["text_zone"], f"Het tekstvak van scène {scene_id}"),
        }
    clean["scenes"] = scenes
    return clean


#: De instellingen van de typografie en het tekstvak (op het niveau van het boek).
_TYPOGRAPHY_KEYS = ("font_family", "text_color", "text_align", "line_spacing", "text_zone")


def _typography(data: dict) -> dict:
    """Lettertype, tekstkleur, uitlijning, regelafstand en tekstvak van het boek, gecontroleerd.

    Wat ontbreekt krijgt de waarde waarmee de bestaande boeken zijn gezet (``DEFAULT_BOOK_LAYOUT``),
    zodat een oude opmaak die opnieuw wordt opgeslagen er precies zo uit blijft zien.
    """
    color = clean_text(data.get("text_color", DEFAULT_BOOK_LAYOUT["text_color"]))
    if not _HEX_COLOR_RE.match(color):
        raise ValidationError("De tekstkleur moet een kleurcode zijn zoals #503C2C.")
    spacing = _number(data.get("line_spacing", DEFAULT_BOOK_LAYOUT["line_spacing"]), "De regelafstand")
    if not LINE_SPACING_MIN <= spacing <= LINE_SPACING_MAX:
        raise ValidationError(
            f"De regelafstand moet tussen {LINE_SPACING_MIN:g} en {LINE_SPACING_MAX:g} liggen (bijvoorbeeld 1,4)."
        )
    return {
        "font_family": _choice(
            data.get("font_family", DEFAULT_BOOK_LAYOUT["font_family"]), LAYOUT_FONT_FAMILIES, "het lettertype"
        ),
        "text_color": color.upper(),
        "text_align": _choice(
            data.get("text_align", DEFAULT_BOOK_LAYOUT["text_align"]), LAYOUT_TEXT_ALIGNS, "de uitlijning van de tekst"
        ),
        "line_spacing": spacing,
        "text_zone": _text_zone(data.get("text_zone", DEFAULT_BOOK_LAYOUT["text_zone"]), "Het tekstvak"),
    }


def _text_zone(value: Any, what: str) -> dict[str, float]:
    """Een tekstvak in procenten van de afgewerkte dubbele pagina: links, rechts, boven en onder."""
    if not isinstance(value, dict):
        raise ValidationError(f"{what} is ongeldig: geef links, rechts, boven en onder op (in procenten).")
    _reject_unknown(value, TEXT_ZONE_SIDES, what[0].lower() + what[1:])
    missing = [label.lower() for key, label in TEXT_ZONE_SIDES.items() if key not in value]
    if missing:
        raise ValidationError(f"{what} is niet compleet: {', '.join(missing)} ontbreekt.")
    zone = {key: _number(value[key], f"{what} ({label.lower()})") for key, label in TEXT_ZONE_SIDES.items()}
    if min(zone.values()) < 0 or max(zone.values()) > 100:
        raise ValidationError(f"{what} moet binnen de dubbele pagina liggen: alle maten tussen 0 en 100 procent.")
    if zone["right"] - zone["left"] < TEXT_ZONE_MIN_SIZE or zone["bottom"] - zone["top"] < TEXT_ZONE_MIN_SIZE:
        raise ValidationError(
            f"{what} is te klein of staat binnenstebuiten: rechts moet minstens {TEXT_ZONE_MIN_SIZE:g} procent "
            "groter zijn dan links, en onder minstens zoveel groter dan boven."
        )
    if zone["left"] < 50 < zone["right"]:
        raise ValidationError(
            f"{what} loopt over de vouw (50 procent). Kies een vak dat helemaal op de linkerpagina "
            "of helemaal op de rechterpagina ligt."
        )
    return zone


def _number(value: Any, what: str) -> float:
    """Een gewoon getal; ook "1,4" is goed. Afgerond op twee decimalen."""
    number = math.nan
    if not isinstance(value, bool):
        try:
            number = float(str(value).strip().replace(",", "."))
        except ValueError:
            pass
    if not math.isfinite(number):
        raise ValidationError(f"{what} moet een getal zijn.")
    return round(number, 2)


def _with_typography(data: dict) -> dict:
    """Een opgeslagen opmaak, aangevuld met de typografie die gold toen die instellingen nog niet bestonden.

    Een opmaak van vóór de typografie-instellingen noemt geen lettertype, tekstkleur, uitlijning,
    regelafstand en tekstvak; zulke boeken zijn gezet met de waarden uit ``DEFAULT_BOOK_LAYOUT``
    (Andika, zwart, gecentreerd). Een opmaak die alles al noemt, blijft precies wat hij was.
    """
    full = {**{key: copy.deepcopy(DEFAULT_BOOK_LAYOUT[key]) for key in _TYPOGRAPHY_KEYS}, **data}
    full["scenes"] = {key: {"text_zone": None, **value} for key, value in data.get("scenes", {}).items()}
    return full


def _layout_from_row(row: sqlite3.Row) -> BookLayout:
    """Een opgeslagen versie van de opmaak, met de typografie die erbij hoort uitgeschreven.

    In de database verandert niets: een versie ligt vast. Wie een oude versie leest (van vóór de
    typografie-instellingen), ziet wel het lettertype en de kleur waarmee die gezet werd. Zo zet
    "Terugzetten" van zo'n versie het boek ook echt terug naar Andika, zwart en gecentreerd, en maakt
    opnieuw opslaan zonder wijziging geen nieuwe versie.
    """
    layout = book_layout_from_row(row)
    return replace(layout, data=_with_typography(layout.data))


def _refuse_silent_reset(data: dict, current: BookLayout | None) -> None:
    """Weiger een opmaak die de typografie of een eigen tekstvak ongemerkt zou terugzetten.

    Een instelling die ontbreekt, krijgt de standaardwaarde (``normalize_layout``). Voor de typografie
    is dat die van de eerste boeken: Andika, zwart, gecentreerd. Een scherm of programma dat deze
    instellingen (nog) niet kent, zou een boek in EB Garamond dan bij elke andere wijziging stilletjes
    terugzetten. Ontbreekt er zo'n instelling terwijl de huidige versie er iets anders in heeft, dan
    wordt er daarom niets opgeslagen. Bij een boek dat nog de standaard heeft, gaat er niets verloren
    en mag een instelling gewoon ontbreken.
    """
    if current is None:
        return
    old = current.data
    lost = [
        f"{_TYPOGRAPHY_NAMES[key]}{_typography_value(key, old[key])}"
        for key in _TYPOGRAPHY_KEYS
        if key not in data and old[key] != DEFAULT_BOOK_LAYOUT[key]
    ]
    for key, value in data.get("scenes", {}).items():
        scene_id = _whole_number(key, "Het nummer van een scène")
        if "text_zone" not in value and (old["scenes"].get(str(scene_id)) or {}).get("text_zone") is not None:
            lost.append(f"het eigen tekstvak van scène {scene_id}")
    if lost:
        one = len(lost) == 1
        names = lost[0] if one else f"{', '.join(lost[:-1])} en {lost[-1]}"
        raise ValidationError(
            f"De opmaak is niet opgeslagen, want {names} {'ontbreekt' if one else 'ontbreken'}. De huidige versie "
            f"heeft daar {'een eigen keuze' if one else 'eigen keuzes'} voor; zonder {'die instelling' if one else 'die instellingen'} "
            "zou het boek stilletjes teruggaan naar de standaard (Andika, zwart en gecentreerd, of het tekstvak van "
            "het boek). Sla de hele opmaak op: begin bij de huidige versie en verander alleen wat anders moet."
        )


#: Hoe de instellingen van de typografie in een melding heten.
_TYPOGRAPHY_NAMES = {
    "font_family": "het lettertype",
    "text_color": "de tekstkleur",
    "text_align": "de uitlijning",
    "line_spacing": "de regelafstand",
    "text_zone": "het tekstvak",
}


def _typography_value(key: str, value: Any) -> str:
    """De huidige waarde van een typografie-instelling, tussen haakjes voor in een melding."""
    if key == "font_family":
        return f" ({LAYOUT_FONT_FAMILIES.get(value, str(value)).split(' (')[0]})"
    if key == "text_align":
        return f" ({LAYOUT_TEXT_ALIGNS.get(value, str(value)).lower()})"
    if key == "line_spacing":
        return f" ({value:g})".replace(".", ",")
    if key == "text_color":
        return f" ({value})"
    return ""


def normalize_print_spec(data: Any) -> dict:
    """Controleer de maten van een drukproduct: alleen bekende velden, alleen positieve getallen."""
    if not isinstance(data, dict):
        raise ValidationError("De drukspecificatie moet uit maten met waarden bestaan.")
    _reject_unknown(data, PRINT_SPEC_FIELDS, "de drukspecificatie")
    clean: dict[str, float] = {}
    for key, label in PRINT_SPEC_FIELDS.items():
        if key not in data or data[key] is None:
            continue
        value = data[key]
        number = math.nan
        if not isinstance(value, bool):
            try:
                number = float(str(value).strip().replace(",", "."))  # ook "218,5" is goed
            except ValueError:
                pass
        if not math.isfinite(number) or number <= 0:
            raise ValidationError(f"'{label}' moet een getal groter dan nul zijn (in millimeters).")
        if number > MAX_PRINT_SPEC_MM:
            raise ValidationError(f"'{label}' mag hooguit {MAX_PRINT_SPEC_MM:g} millimeter zijn.")
        clean[key] = round(number, 2)
    return clean


def _reject_unknown(data: dict, known: dict, where: str) -> None:
    unknown = sorted(str(key) for key in data if key not in known)
    if unknown:
        raise ValidationError(f"Onbekende instellingen voor {where}: {', '.join(unknown)}.")


def _whole_number(value: Any, what: str) -> int:
    if isinstance(value, bool):
        raise ValidationError(f"{what} moet een geheel getal zijn.")
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValidationError(f"{what} moet een geheel getal zijn.") from None
    if number < 1:
        raise ValidationError(f"{what} moet minstens 1 zijn.")
    return number


def _one_line(value: Any, what: str) -> str:
    text = " ".join(clean_text(value).split())
    if len(text) > MAX_BOOK_TEXT_LENGTH:
        raise ValidationError(f"{what} mag hooguit {MAX_BOOK_TEXT_LENGTH} tekens lang zijn.")
    return text


def _book_text(value: Any, what: str) -> str:
    text = clean_text(value)
    if len(text) > MAX_BOOK_TEXT_LENGTH:
        raise ValidationError(f"{what} mag hooguit {MAX_BOOK_TEXT_LENGTH} tekens lang zijn.")
    return text


def _choice(value: Any, choices: dict[str, str], what: str) -> str:
    if not isinstance(value, str) or value not in choices:
        raise ValidationError(f"Ongeldige waarde voor {what}: {value!r}.")
    return value


def _check_layout_references(conn: sqlite3.Connection, project_id: int, layout: dict) -> None:
    """Scènes en het omslagbeeld waarnaar de opmaak verwijst moeten bij dit project horen."""
    scene_ids = {
        int(row["id"]) for row in conn.execute("SELECT id FROM scenes WHERE project_id = ?", (project_id,))
    }
    foreign = sorted(int(key) for key in layout["scenes"] if int(key) not in scene_ids)
    if foreign:
        raise ValidationError(f"Scène {foreign[0]} hoort niet bij dit project.")
    image_id = layout["cover"]["image_id"]
    if image_id is not None:
        row = conn.execute(
            "SELECT project_id, is_archived, status, sha256 FROM images WHERE id = ?", (image_id,)
        ).fetchone()
        if row is None or row["project_id"] != project_id:
            raise ValidationError("Het gekozen omslagbeeld hoort niet bij dit project.")
        if row["is_archived"]:
            raise ValidationError("Het gekozen omslagbeeld is gearchiveerd. Kies een ander beeld.")
        if row["status"] == "rejected":
            raise ValidationError("Het gekozen omslagbeeld is afgekeurd. Kies een ander beeld.")
        # Hetzelfde bestand als een afgekeurd beeld komt ook niet via het omslag terug (images.rejected_file_problem).
        problem = rejected_file_problem(conn, project_id, row["sha256"], image_id=image_id)
        if problem:
            raise ValidationError(f"Het gekozen omslagbeeld kan niet worden gebruikt. {problem}")


# ----------------------------------------------------------------------------
# Lezen (ook gebruikt binnen een lopende transactie)
# ----------------------------------------------------------------------------


def _current_layout(conn: sqlite3.Connection, project_id: int) -> BookLayout | None:
    row = conn.execute(
        "SELECT * FROM book_layout_versions WHERE project_id = ? ORDER BY version_no DESC LIMIT 1", (project_id,)
    ).fetchone()
    return _layout_from_row(row) if row is not None else None


def _get_layout_version(conn: sqlite3.Connection, version_id: int) -> BookLayout:
    row = require_row(
        conn.execute("SELECT * FROM book_layout_versions WHERE id = ?", (version_id,)).fetchone(),
        f"Opmaakversie {version_id}",
    )
    return _layout_from_row(row)


def _current_print_spec(conn: sqlite3.Connection, product_id: str) -> PrintSpecVersion | None:
    row = conn.execute(
        "SELECT * FROM print_spec_versions WHERE product_id = ? ORDER BY version_no DESC LIMIT 1", (product_id,)
    ).fetchone()
    return print_spec_version_from_row(row) if row is not None else None


def _get_export(conn: sqlite3.Connection, export_id: int) -> BookExport:
    row = require_row(
        conn.execute("SELECT * FROM book_exports WHERE id = ?", (export_id,)).fetchone(), f"Export {export_id}"
    )
    return book_export_from_row(row)


def _export_hash(export: BookExport, part: str) -> str:
    if part not in EXPORT_PARTS:
        raise ValidationError(f"Onbekend onderdeel van een export: {part!r}.")
    return export.interior_sha256 if part == "interior" else export.cover_sha256
