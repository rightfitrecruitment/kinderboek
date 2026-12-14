"""Het boek als product: de opmaak, de drukspecificatie en de definitieve exports.

Deze service *bewaart* alleen. Het maken van pagina's en PDF-bestanden gebeurt in
``kinderboek.engine``: die leest hier de opmaak en legt hier een export vast. Zo gebruikt
elke interface (nu het Production Lab, later de webshop) dezelfde opslag én dezelfde opmaak.

Drie soorten gegevens:

- **opmaak** (per project): één JSON-document per versie, alleen-toevoegen. Inhoud (titels,
  verhaaltekst, gekozen illustraties) staat hier níét in; die komt uit de Story Bible en de scènes.
- **drukspecificatie** (per product van de drukker): de maten uit de officiële aanleverspecificatie
  en of iemand die bevestigd heeft. Ook alleen-toevoegen.
- **exports**: elke definitieve export ligt vast met twee PDF-bestanden en een verantwoording.
"""

from __future__ import annotations

import hashlib
import math
import re
import sqlite3
from pathlib import Path
from typing import Any

from ._shared import clean_text, next_version_no, record_event, require_project, require_row, to_json
from .db import Database, utc_now
from .errors import NotFoundError, ValidationError
from .filestore import PDF_EXTENSION, FileStore
from .models import (
    BookExport,
    BookLayout,
    PrintSpecVersion,
    book_export_from_row,
    book_layout_from_row,
    print_spec_version_from_row,
)
from .taxonomy import (
    COVER_LAYOUTS,
    DEFAULT_BOOK_LAYOUT,
    DEFAULT_SCENE_LAYOUT,
    LAYOUT_FONT_SIZES,
    LAYOUT_TEMPLATES,
    LAYOUT_TEXT_PAGES,
    LAYOUT_TEXT_PLACES,
    LAYOUT_TEXT_STYLES,
    MAX_PRINT_SPEC_MM,
    PRINT_SPEC_FIELDS,
    PRINT_SPEC_PRINTER_FIELDS,
)

#: De twee bestanden van een export.
EXPORT_PARTS: dict[str, str] = {
    "interior": "Binnenwerk",
    "cover": "Omslag",
}

MAX_BOOK_TEXT_LENGTH = 2000
#: Ruime bovengrens voor elk drukproduct; of een aantal bij het gekozen product past, controleert de engine.
MAX_PAGE_COUNT = 400

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class BookService:
    def __init__(self, db: Database, files: FileStore) -> None:
        self._db = db
        self._files = files

    # ------------------------------------------------------------------ opmaak

    def save_layout(self, project_id: int, data: dict, *, change_note: str = "", actor: str = "") -> BookLayout:
        """Sla de opmaak op als nieuwe versie. Is er niets veranderd, dan komt er géén versie bij."""
        clean = normalize_layout(data)
        with self._db.write() as conn:
            require_project(conn, project_id)
            _check_layout_references(conn, project_id, clean)
            current = _current_layout(conn, project_id)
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
            return [book_layout_from_row(row) for row in rows]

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
        aanleverspecificatie. Dat kan alleen een mens verklaren, alleen met bronvermelding, en
        alleen voor een volledige set: alle maten die de drukker bepaalt moeten erbij staan.
        """
        product = " ".join(clean_text(product_id).split())
        if not product:
            raise ValidationError("De productcode mag niet leeg zijn.")
        clean = normalize_print_spec(data)
        source = clean_text(source_note)
        if confirmed and not source:
            raise ValidationError(
                "Vermeld bij het bevestigen waar de maten vandaan komen "
                "(bijvoorbeeld: aanleverspecificaties in de productenlijst van de drukker, met datum)."
            )
        if confirmed:
            absent = [PRINT_SPEC_FIELDS[key] for key in PRINT_SPEC_PRINTER_FIELDS if key not in clean]
            if absent:
                raise ValidationError(
                    "Bevestigen kan alleen met alle maten van de drukker erbij. Er ontbreekt: " + "; ".join(absent) + "."
                )
        with self._db.write() as conn:
            current = _current_print_spec(conn, product)
            unchanged = (
                current is not None
                and current.data == clean
                and current.is_confirmed == bool(confirmed)
                and current.source_note == source
            )
            if unchanged:
                return current
            version_no = next_version_no(conn, "print_spec_versions", "product_id", product)
            cursor = conn.execute(
                "INSERT INTO print_spec_versions"
                " (product_id, version_no, data, is_confirmed, source_note, created_by, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (product, version_no, to_json(clean), int(bool(confirmed)), source, clean_text(actor), utc_now()),
            )
            version_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=None,
                action="print_spec.saved",
                subject_type="print_spec",
                subject_id=version_id,
                details={"label": product, "version_no": version_no, "confirmed": bool(confirmed)},
                actor=actor,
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

    # ----------------------------------------------------------------- exports

    def record_export(
        self,
        project_id: int,
        *,
        interior_pdf: bytes,
        cover_pdf: bytes,
        page_count: int,
        manifest: dict,
        layout_version_id: int | None = None,
        print_spec_version_id: int | None = None,
        fingerprint: str = "",
        note: str = "",
        actor: str = "",
    ) -> BookExport:
        """Leg een definitieve export vast: beide PDF-bestanden plus de verantwoording.

        Of een boek geëxporteerd *mag* worden (geen blokkerende fouten) beslist de engine;
        deze methode bewaart alleen wat de engine aanlevert.
        """
        if not isinstance(manifest, dict):
            raise ValidationError("De verantwoording van een export moet een verzameling gegevens zijn.")
        if isinstance(page_count, bool) or not isinstance(page_count, int) or page_count < 1:
            raise ValidationError("Het aantal pagina's van een export moet een positief geheel getal zijn.")
        # Eerst de bestanden, dan pas de databaserij (zelfde volgorde als bij afbeeldingen).
        interior_sha256, interior_bytes = self._files.put_pdf(interior_pdf)
        cover_sha256, cover_bytes = self._files.put_pdf(cover_pdf)
        with self._db.write() as conn:
            require_project(conn, project_id)
            if layout_version_id is not None:
                row = conn.execute(
                    "SELECT project_id FROM book_layout_versions WHERE id = ?", (layout_version_id,)
                ).fetchone()
                if row is None or row["project_id"] != project_id:
                    raise ValidationError("Deze opmaakversie hoort niet bij dit project.")
            if print_spec_version_id is not None:
                require_row(
                    conn.execute("SELECT id FROM print_spec_versions WHERE id = ?", (print_spec_version_id,)).fetchone(),
                    f"Drukspecificatie {print_spec_version_id}",
                )
            cursor = conn.execute(
                "INSERT INTO book_exports (project_id, layout_version_id, print_spec_version_id, page_count,"
                " interior_sha256, interior_bytes, cover_sha256, cover_bytes, fingerprint, manifest, note,"
                " created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    project_id,
                    layout_version_id,
                    print_spec_version_id,
                    page_count,
                    interior_sha256,
                    interior_bytes,
                    cover_sha256,
                    cover_bytes,
                    clean_text(fingerprint),
                    to_json(manifest),
                    clean_text(note),
                    clean_text(actor),
                    utc_now(),
                ),
            )
            export_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=project_id,
                action="book.exported",
                subject_type="book_export",
                subject_id=export_id,
                details={"page_count": page_count, "interior_bytes": interior_bytes, "cover_bytes": cover_bytes},
                actor=actor,
            )
            return _get_export(conn, export_id)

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
        }
    clean["scenes"] = scenes
    return clean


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
        row = conn.execute("SELECT project_id, is_archived, status FROM images WHERE id = ?", (image_id,)).fetchone()
        if row is None or row["project_id"] != project_id:
            raise ValidationError("Het gekozen omslagbeeld hoort niet bij dit project.")
        if row["is_archived"]:
            raise ValidationError("Het gekozen omslagbeeld is gearchiveerd. Kies een ander beeld.")
        if row["status"] == "rejected":
            raise ValidationError("Het gekozen omslagbeeld is afgekeurd. Kies een ander beeld.")


# ----------------------------------------------------------------------------
# Lezen (ook gebruikt binnen een lopende transactie)
# ----------------------------------------------------------------------------


def _current_layout(conn: sqlite3.Connection, project_id: int) -> BookLayout | None:
    row = conn.execute(
        "SELECT * FROM book_layout_versions WHERE project_id = ? ORDER BY version_no DESC LIMIT 1", (project_id,)
    ).fetchone()
    return book_layout_from_row(row) if row is not None else None


def _get_layout_version(conn: sqlite3.Connection, version_id: int) -> BookLayout:
    row = require_row(
        conn.execute("SELECT * FROM book_layout_versions WHERE id = ?", (version_id,)).fetchone(),
        f"Opmaakversie {version_id}",
    )
    return book_layout_from_row(row)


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
