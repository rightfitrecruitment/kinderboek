"""Het boek als product: de opmaak, de drukspecificatie en de definitieve exports.

Deze service *bewaart* en *bewaakt*. Het maken van pagina's en PDF-bestanden gebeurt in
``kinderboek.engine``: die leest hier de opmaak en legt hier een export vast. Zo gebruikt
elke interface (nu het Production Lab, later de webshop) dezelfde opslag én dezelfde opmaak.

Drie soorten gegevens:

- **opmaak** (per project): één JSON-document per versie, alleen-toevoegen. Inhoud (titels,
  verhaaltekst, gekozen illustraties) staat hier níét in; die komt uit de Story Bible en de scènes.
  Er zijn twee boekvormen (``format``): ``free``, en ``v2`` met de vaste maten en onderdelen van Standaard V2.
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

Drie soorten uitvoer (``taxonomy.EXPORT_KINDS``, pakket L2)
-----------------------------------------------------------
- ``review``: de review-PDF, om het boek te lezen en te beoordelen. Eén PDF met de kaft en daarna het
  binnenwerk, in leesvolgorde, op het afgewerkte formaat. Vraagt geen bevestigde maten en geen goedkeuring.
  In de export is ``interior`` die hele PDF en ``cover`` alleen de kaftpagina daarvan.
- ``released``: het vrijgegeven boek, opgemaakt als de review-PDF. Alleen als de laatste beoordeling van het
  boek (``record_review``) een goedkeuring is van precies deze versie (de vingerafdruk).
- ``final``: de drukklare bestanden (binnenwerk en omslag, met afloop), zoals in ronde 1, met bevestigde maten.

Een boek beoordelen doet een mens (``record_review``), en alleen bij een review-PDF van precies die
versie. Of er een goedkeuring is, eist de kern bij ``final`` pas na de eerste beoordeling van het project,
net als de database (migratie 0006, deel 8); de engine (``engine.export_output``) eist hem altijd.

"Geen oordeel is stop" (Standaard V2, deel 7): elk beeld dat gedrukt wordt, heeft een goedkeurende laatste
beoordeling. Zonder beoordeling, of met "Aanpassen" of "Afgekeurd", komt er geen vrijgegeven boek en komen er geen
drukklare bestanden (``review_findings``). Dat geldt voor elk boek, ook voor oude; een review-PDF kan altijd.
"""

from __future__ import annotations

import copy
import hashlib
import math
import re
import sqlite3
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from ._shared import (
    MAX_NAME_LENGTH,
    clean_text,
    from_json,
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
    BookReview,
    ExportAttempt,
    FeedbackItem,
    ImageRecord,
    ImageReviewState,
    PrintSpecVersion,
    Scene,
    book_export_from_row,
    book_layout_from_row,
    book_review_from_row,
    export_attempt_from_row,
    issue_from_row,
    print_spec_version_from_row,
)
from .scenes import list_scenes
from .taxonomy import (
    BLOCKING_ISSUE_SEVERITIES,
    BLOCKING_REVIEW_VERDICTS,
    BOOK_REVIEW_DECISIONS,
    COVER_LAYOUTS,
    DEFAULT_BOOK_LAYOUT,
    DEFAULT_SCENE_LAYOUT,
    ENGINE_ACTOR_PREFIX,
    EXPORT_ATTEMPT_STATUSES,
    EXPORT_KINDS,
    FEEDBACK_TARGET_TYPES,
    ISSUE_SEVERITIES,
    LAYOUT_FONT_SIZES,
    LAYOUT_SETTING_LABELS,
    LAYOUT_TEMPLATES,
    LAYOUT_TEXT_PAGES,
    LAYOUT_TEXT_PLACES,
    LAYOUT_TEXT_STYLES,
    MAX_PRINT_SPEC_MM,
    MOCK_GENERATOR_PREFIX,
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

# De boekvorm Standaard V2.
from .taxonomy import (
    BOOK_FORMATS,
    EMPHASIS_KINDS,
    FORMAT_TEMPLATES,
    V2_BOOK_LAYOUT,
    V2_MAX_EMPHASIS,
    V2_MAX_LINE_LENGTH,
    V2_MAX_NAME_LENGTH,
    V2_MAX_NAMES,
    V2_MAX_QUESTIONS,
    V2_PAGE_COUNT,
    V2_SCENE_COUNT,
    V2_SCENE_LAYOUT,
    V2_SEARCH_COUNT,
    V2_TEMPLATE,
)

#: De twee bestanden van een export.
EXPORT_PARTS: dict[str, str] = {
    "interior": "Binnenwerk",
    "cover": "Omslag",
}

MAX_BOOK_TEXT_LENGTH = 2000
#: Hoe lang één opmerking of de notitie bij de beoordeling van een boek mag zijn.
MAX_FEEDBACK_LENGTH = 4000
#: Hoe diep de verantwoording van een export genest mag zijn. De echte verantwoording is een paar lagen
#: diep; SQLite weigert JSON dieper dan 1000 lagen met een technische fout (controle G-3, GEH-G3-REST).
MAX_MANIFEST_DEPTH = 64
#: De soorten uitvoer die als één boek in leesvolgorde zijn opgemaakt (kaft + binnenwerk, afgewerkt formaat).
READING_KINDS = ("review", "released")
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
        _check_project_id(project_id)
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
            _require_project(conn, project_id)
            return _current_layout(conn, project_id)

    def get_layout_version(self, version_id: int) -> BookLayout:
        """Eén bepaalde opgeslagen versie van de opmaak (bijvoorbeeld die van een export)."""
        with self._db.read() as conn:
            return _get_layout_version(conn, version_id)

    def layout_history(self, project_id: int) -> list[BookLayout]:
        """Alle opgeslagen versies van de opmaak, nieuwste eerst."""
        if _is_int(project_id) and not _is_row_id(project_id):
            return []  # zo'n nummer kan de database niet eens opzoeken (controle G-3)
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
            raise ValidationError(f"Onbekende soort export: {_shown(kind)}.")
        with self._db.write() as conn:
            _require_project(conn, project_id)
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
          precies het geïmporteerde bestand (hash), en elk van die beelden is goedgekeurd: geen oordeel
          is stop, en een open fout met ernst "Ernstig" ook (zie ``review_findings``);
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

        Per soort (de soort van de poging, ``begin_export(kind=...)``):

        - ``final``: alles hierboven; heeft het project al een beoordeling, dan alleen als de laatste een
          goedkeuring is van precies deze versie (``fingerprint``), en niet zolang het nieuwste vrijgegeven
          boek meldingen draagt (zoals "Gemaakt met voorlopige standaarden").
        - ``review`` en ``released``: geen maten van de drukker nodig; de vingerafdruk is verplicht; een
          scène of de kaft mag in een review-PDF een plaatshouder hebben (wat wél getoond wordt, moet het
          gekozen beeld zijn); alle pagina's hebben het afgewerkte formaat. ``released`` vraagt bovendien
          een geldige goedkeuring, een gekozen kaft en geen blokkerende bevinding bij een beeld in het boek.

        Weigert de database de export toch (een regel van migratie 0006, deel 8), dan wordt dat een
        gewone reden en wordt de poging ook dan afgesloten als "tegengehouden" (bevinding S0-F4).

        Wat de kern níét kan nalezen: de inhoud van de pagina's (tekst, beelden, lettertypen, kleur) en
        het natuurlijke aantal pagina's. Dat meet en rekent de engine (engine/pdf.py, engine/layout.py);
        de kern eist alleen dat de engine daarbij niets blokkerends vond. Zo ook de vingerafdruk: de kern
        eist een goedkeuring van precies de vingerafdruk die de aanroeper opgeeft, maar of die bij de inhoud
        van deze export hoort, kan alleen de engine uitrekenen. Dat dwingt dus alleen ``engine.export_output``
        af (ontwerp §2.4; bevinding F6 van de controle van L2): een andere aanroeper die een oude vingerafdruk
        meegeeft, omzeilt de goedkeuring. Elke interface maakt een export daarom via de engine.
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
            if text is not None and not isinstance(text, str) or not storable_json(_safe_text(text)):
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
                fingerprint=_safe_text(fingerprint),
            )
            if not problems:
                try:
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
                except _DatabaseRefusal as refusal:
                    # Een regel van de database weigerde de export (bevinding S0-F4). Alleen die opdracht is
                    # teruggedraaid, niet de transactie: de poging wordt hieronder gewoon afgesloten.
                    problems = [refusal.reason]
            if problems:
                # Afsluiten en vastleggen (deze transactie gaat gewoon door), pas daarna de fout melden.
                refused = ExportRefused(problems, _close_attempt(conn, current, "blocked", problems))
        if refused is not None:
            raise refused
        return export

    def block_export(self, attempt: ExportAttempt | int, reasons: list[dict]) -> ExportAttempt:
        """Sluit een open poging af als "tegengehouden", met de redenen (``[{code, where, message}]``).

        Voor de engine: die roept dit aan als de controle vóór het drukken, het narekenen van de
        bronbestanden of het nameten van de PDF's iets blokkerends vindt. Logboek: "book.export_blocked".

        Zijn de redenen zelf ongeldig (geen lijst, een lege lijst, een reden zonder uitleg, iets anders dan
        tekst), dan volgt een ``ValidationError`` en verandert er niets: de poging blijft open, zodat wie haar
        begon haar alsnog kan afsluiten, met een geldige reden of met ``fail_export`` (zo vastgelegd in ronde 1,
        ``test_an_attempt_is_closed_once_and_only_its_own_project_counts``). Anders is het bij een half teken in
        een geldige reden (GEH-X2): dan wordt de poging wél afgesloten, met dat teken vervangen, en volgt daarna
        een ``ValidationError``.
        """
        clean, replaced = _clean_reasons(reasons)
        with self._db.write() as conn:
            closed = _close_attempt(conn, _open_attempt(conn, _attempt_id(attempt)), "blocked", clean)
        if replaced:
            raise _replaced_characters(closed)
        return closed

    def fail_export(self, attempt: ExportAttempt | int, reason: str) -> ExportAttempt:
        """Sluit een open poging af als "mislukt": een technische fout, geen tegengehouden boek.

        Bijvoorbeeld een volle schijf bij het opslaan van de bestanden. Logboek: "book.export_failed".
        """
        message, replaced = _storable(_safe_text(reason))
        with self._db.write() as conn:
            current = _open_attempt(conn, _attempt_id(attempt))
            closed = _close_attempt(
                conn, current, "failed", [_reason("technical_error", "Export", message or "Onbekende technische fout.")]
            )
        if replaced:
            raise _replaced_characters(closed)
        return closed

    def get_export_attempt(self, attempt_id: int) -> ExportAttempt:
        with self._db.read() as conn:
            return _get_attempt(conn, attempt_id)

    def list_export_attempts(self, project_id: int) -> list[ExportAttempt]:
        """Alle exportpogingen van een project, nieuwste eerst (ook tegengehouden en mislukte)."""
        with self._db.read() as conn:
            _require_project(conn, project_id)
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
            _require_project(conn, project_id)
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
        """De exports van een project (alle soorten, zie ``BookExport.kind``), nieuwste eerst."""
        if _is_int(project_id) and not _is_row_id(project_id):
            return []  # zo'n nummer kan de database niet eens opzoeken: er is geen project, dus geen export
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

    # ---------------------------------------------------- beoordeling van het boek

    def record_review(
        self,
        project_id: int,
        decision: str,
        fingerprint: str,
        reviewer: str,
        feedback: Sequence[FeedbackItem | Mapping[str, Any]] = (),
        note: str = "",
        *,
        job_id: int | None = None,
    ) -> BookReview:
        """Leg de beoordeling van het boek door een mens vast (logboek: "book.reviewed").

        Precies ``record_review_in`` in een eigen transactie; zie daar welke regels gelden.
        """
        with self._db.write() as conn:
            return record_review_in(
                conn, project_id, decision, fingerprint, reviewer, feedback, note, job_id=job_id
            )

    def list_reviews(self, project_id: int) -> list[BookReview]:
        """Alle beoordelingen van het boek van dit project, nieuwste eerst."""
        with self._db.read() as conn:
            _require_project(conn, project_id)
            rows = conn.execute(
                "SELECT * FROM book_reviews WHERE project_id = ? ORDER BY id DESC", (project_id,)
            ).fetchall()
            return [book_review_from_row(row) for row in rows]

    def latest_review(self, project_id: int) -> BookReview | None:
        """De nieuwste beoordeling van het boek, of ``None`` als het nog niet is beoordeeld."""
        with self._db.read() as conn:
            _require_project(conn, project_id)
            return _latest_review(conn, project_id)

    def valid_approval(self, project_id: int, fingerprint: str) -> BookReview | None:
        """De goedkeuring van precies deze versie van het boek, maar alleen als dat de NIEUWSTE beoordeling is.

        Een oudere goedkeuring telt niet meer zodra er een nieuwere beoordeling is: vroeg iemand daarna om
        wijzigingen, of keurde iemand een andere versie goed, dan geldt die. Anders ``None``.
        """
        with self._db.read() as conn:
            _require_project(conn, project_id)
            latest = _latest_review(conn, project_id)
        if latest is None or latest.decision != "approved" or latest.fingerprint != fingerprint:
            return None
        return latest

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
        try:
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
        except sqlite3.IntegrityError as exc:
            # Een regel van migratie 0006, deel 8, weigert de export (soort, versie, goedkeuring). Alleen deze
            # opdracht is teruggedraaid; er staat nog geen bestand op schijf. ``complete_export`` sluit de poging
            # af als "tegengehouden". Elke andere weigering is een technische fout (controle G-3): die gaat
            # ongewijzigd door, en de engine sluit de poging af als "mislukt".
            reason = _database_refusal(exc)
            if reason is None:
                raise
            raise _DatabaseRefusal(reason) from None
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
        details = {
            "label": f"export #{export_id}",
            "attempt_id": attempt.id,
            "page_count": manifest["page_count"],
            "interior_bytes": stored["interior"].byte_size,
            "cover_bytes": stored["cover"].byte_size,
        }
        if attempt.kind != "final":
            # De drukklare export houdt de logregel van ronde 1 ("book.exported"); een review-PDF en een
            # vrijgegeven boek krijgen hun eigen regel, met de soort en de versie van het boek erbij.
            details.update(kind=attempt.kind, fingerprint=clean_text(fingerprint))
        record_event(
            conn,
            project_id=attempt.project_id,
            action="book.exported" if attempt.kind == "final" else "book.output_exported",
            subject_type="book_export",
            subject_id=export_id,
            details=details,
            actor=attempt.created_by,
        )
        return _get_export(conn, export_id)


# ----------------------------------------------------------------------------
# De beoordeling van het boek door een mens (N1, N10)
# ----------------------------------------------------------------------------

#: Hoeveel opmerkingen één beoordeling mag hebben (ruim; een echte beoordeling heeft er een paar).
MAX_FEEDBACK_ITEMS = 200


def record_review_in(
    conn: sqlite3.Connection,
    project_id: int,
    decision: str,
    fingerprint: str,
    reviewer: str,
    feedback: Sequence[FeedbackItem | Mapping[str, Any]] = (),
    note: str = "",
    *,
    job_id: int | None = None,
) -> BookReview:
    """Leg de beoordeling van een boek vast, binnen de transactie van de aanroeper (N10).

    Voor wie de beoordeling en iets anders in één transactie vastlegt (later ``DecisionService.submit_review``:
    beoordeling en statuswissel van de productie samen). ``BookService.record_review`` is deze functie in een
    eigen transactie. Regels (ook de database bewaakt ze, migratie 0006):

    - een mens beoordeelt, met naam; een naam die met ``engine:`` begint, wordt geweigerd;
    - het besluit is "approved" of "changes_requested" (``taxonomy.BOOK_REVIEW_DECISIONS``);
    - de beoordeling gaat over precies één versie van het boek (``fingerprint``), en daarvan bestaat een
      review-PDF: wie beoordeelt, heeft precies dit boek kunnen lezen;
    - elke opmerking zegt waarover (``taxonomy.FEEDBACK_TARGET_TYPES``, met een nummer of leeg) en wat;
      wie om wijzigingen vraagt, geeft minstens één opmerking;
    - een productie (``job_id``) hoort bij hetzelfde project.

    Een beoordeling is onveranderlijk. Ze valt niet onder het slot: ook een afgerond boek kan worden beoordeeld.
    Logboek: "book.reviewed".
    """
    name = _person(reviewer, "een beoordeling")
    if name[: len(ENGINE_ACTOR_PREFIX)].lower() == ENGINE_ACTOR_PREFIX:
        raise ValidationError(
            "Een boek beoordelen doet een mens: de engine kan een boek niet zelf beoordelen. Er is niets vastgelegd."
        )
    if not isinstance(decision, str) or decision not in BOOK_REVIEW_DECISIONS:
        choices = " of ".join(f"“{label}”" for label in BOOK_REVIEW_DECISIONS.values())
        raise ValidationError(f"Kies een besluit: {choices}. Er is niets vastgelegd.")
    if not _is_fingerprint(fingerprint):
        raise ValidationError(
            "De versie van het boek ontbreekt of is ongeldig (de vingerafdruk: 64 tekens 0-9 en a-f). "
            "Er is niets vastgelegd."
        )
    items = _feedback_items(feedback)
    if decision == "changes_requested" and not items:
        raise ValidationError(
            "Wie om wijzigingen vraagt, geeft minstens één opmerking: wat moet er anders? Er is niets vastgelegd."
        )
    if note is not None and not isinstance(note, str):
        # Niet omzetten: een getal met duizenden cijfers werd zo stilletjes een lege notitie (bevinding F4 van de
        # controle van L2). Zoals bij de notitie van een export (``complete_export``): alleen tekst.
        raise ValidationError("De notitie is geen tekst. Er is niets vastgelegd.")
    remark = clean_text(note)
    if not storable_json(remark):
        raise ValidationError("De notitie bevat een teken dat niet kan worden opgeslagen. Er is niets vastgelegd.")
    if len(remark) > MAX_FEEDBACK_LENGTH:
        raise ValidationError(f"De notitie mag hooguit {MAX_FEEDBACK_LENGTH} tekens lang zijn.")
    if job_id is not None and not _is_int(job_id):
        raise ValidationError("Geef de productie op met haar nummer, of laat haar leeg.")
    _require_project(conn, project_id)
    if job_id is not None:
        job = (
            conn.execute("SELECT project_id FROM production_jobs WHERE id = ?", (job_id,)).fetchone()
            if _is_row_id(job_id)
            else None
        )
        if job is None:
            raise NotFoundError(f"Productie {_number_text(job_id)} bestaat niet.")
        if job["project_id"] != project_id:
            raise ValidationError("Deze productie hoort bij een ander project. Er is niets vastgelegd.")
    review_pdf = conn.execute(
        "SELECT 1 FROM book_exports WHERE project_id = ? AND kind = 'review' AND fingerprint = ?",
        (project_id, fingerprint),
    ).fetchone()
    if review_pdf is None:
        raise ValidationError(
            "Beoordelen kan alleen bij een review-PDF van precies deze versie van het boek. Maak eerst de "
            "review-PDF en lees die; is het boek intussen veranderd, maak dan een nieuwe. Er is niets vastgelegd."
        )
    try:
        cursor = conn.execute(
            "INSERT INTO book_reviews (project_id, decision, fingerprint, feedback, note, reviewer, created_at, job_id)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (project_id, decision, fingerprint, to_json(items), remark, name, utc_now(), job_id),
        )
    except sqlite3.IntegrityError as exc:  # de regels van de database (0006); de kern weigert alles al eerder
        table, _sep, text = str(exc).partition(": ")
        reason = text if table == "book_reviews" and text else _short(str(exc), 200)
        raise ValidationError(f"De beoordeling is niet vastgelegd: {reason}.") from None
    review_id = int(cursor.lastrowid)
    record_event(
        conn,
        project_id=project_id,
        action="book.reviewed",
        subject_type="book_review",
        subject_id=review_id,
        details={
            "label": f"beoordeling #{review_id}",
            "decision": decision,
            "fingerprint": fingerprint,
            "comments": len(items),
            "job_id": job_id,
        },
        actor=name,
    )
    row = conn.execute("SELECT * FROM book_reviews WHERE id = ?", (review_id,)).fetchone()
    return book_review_from_row(require_row(row, f"Beoordeling {review_id}"))


def _feedback_items(feedback: Any) -> list[dict]:
    """De opmerkingen bij een beoordeling in vaste vorm: ``{"target_type", "target_id", "comment"}``."""
    if feedback is None:
        return []
    if isinstance(feedback, (str, bytes, bytearray, Mapping)) or not isinstance(feedback, Sequence):
        raise ValidationError("De opmerkingen moeten een lijst zijn (elke opmerking: waarover en wat).")
    if len(feedback) > MAX_FEEDBACK_ITEMS:
        raise ValidationError(f"Eén beoordeling kan hooguit {MAX_FEEDBACK_ITEMS} opmerkingen hebben.")
    items: list[dict] = []
    for number, item in enumerate(feedback, start=1):
        if isinstance(item, FeedbackItem):
            data: Mapping[str, Any] = {
                "target_type": item.target_type,
                "target_id": item.target_id,
                "comment": item.comment,
            }
        elif isinstance(item, Mapping):
            data = item
            unknown = sorted(str(key) for key in data if key not in ("target_type", "target_id", "comment"))
            if unknown:
                raise ValidationError(f"Opmerking {number}: onbekende gegevens ({', '.join(unknown)}).")
        else:
            raise ValidationError(f"Opmerking {number} is geen opmerking (waarover en wat).")
        target_type = data.get("target_type")
        if not isinstance(target_type, str) or target_type not in FEEDBACK_TARGET_TYPES:
            choices = ", ".join(FEEDBACK_TARGET_TYPES.values())
            raise ValidationError(f"Opmerking {number}: zeg waarover die gaat ({choices}).")
        target_id = data.get("target_id")
        if target_id is not None and (not _is_row_id(target_id) or target_id < 1):
            raise ValidationError(f"Opmerking {number}: het doel is een nummer (1 of hoger) of leeg.")
        comment = _safe_text(data.get("comment")) if isinstance(data.get("comment"), str) else ""
        if not _has_visible_text(comment):
            raise ValidationError(f"Opmerking {number} is leeg: schrijf op wat er anders moet.")
        if not storable_json(comment):
            raise ValidationError(f"Opmerking {number} bevat een teken dat niet kan worden opgeslagen.")
        if len(comment) > MAX_FEEDBACK_LENGTH:
            raise ValidationError(f"Opmerking {number} mag hooguit {MAX_FEEDBACK_LENGTH} tekens lang zijn.")
        items.append({"target_type": target_type, "target_id": target_id, "comment": comment})
    return items


# ----------------------------------------------------------------------------
# Beoordelingen en open fouten: wat betekenen ze voor het drukken?
# ----------------------------------------------------------------------------


def review_findings(state: ImageReviewState) -> list[tuple[str, str, str]]:
    """Wat beoordelingen en open fouten bij één beeld betekenen voor het drukken.

    Geeft ``(ernst, code, melding)`` terug, met ernst ``"error"`` (blokkerend) of ``"warning"``.
    Eén regel voor twee plekken: de controle vóór het drukken in de engine (engine/checks.py) en de
    exportpoort in de kern (``complete_export``). Alleen een beeld waarvan de laatste beoordeling "Goedgekeurd" is,
    wordt vrijgegeven of gedrukt: geen oordeel is stop (Standaard V2, deel 7). Een goedkeuring van de engine
    (naam ``engine:...``) telt ook als oordeel. Welke ernst van een fout het drukken tegenhoudt, staat in
    ``taxonomy.BLOCKING_ISSUE_SEVERITIES``. Een review-PDF kan altijd: die is er juist om te kunnen oordelen.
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
                "error",
                "image_review_needs_changes",
                f"De laatste beoordeling van dit beeld is “{REVIEW_VERDICTS.get(verdict, verdict)}” (beoordeling "
                f"#{state.latest_review_id}). Zo wordt het beeld niet vrijgegeven en niet gedrukt: pas het aan en kies het "
                "nieuwe beeld, of beoordeel dit beeld opnieuw bij Beoordelen.",
            )
        )
    elif verdict is None:
        found.append(
            (
                "error",
                "image_review_missing",
                "Dit beeld is nog niet beoordeeld. Zonder goedkeuring wordt een beeld niet vrijgegeven en niet gedrukt: "
                "beoordeel het bij Beoordelen. Een review-PDF kan al wel.",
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
        if not _is_row_id(image_id):
            continue  # GEH-X1: zo'n nummer kan de database niet opzoeken, dus zo'n beeld bestaat niet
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
            rejected_file=rejected_file_problem(conn, project_id, row["sha256"], image_id=image_id)
            or _rejected_twin_problem(conn, project_id, row["sha256"], image_id),
        )
    return states


def _rejected_twin_problem(conn: sqlite3.Connection, project_id: int, sha256: str, image_id: int | None) -> str:
    """Is precies hetzelfde bestand in dit project afgekeurd bij Beoordelen (GEH-K2)?

    ``images.rejected_file_problem`` kijkt naar de status "Afgekeurd". De eigenaar besliste: een kopie
    waarvan de laatste beoordeling "Afgekeurd" is, telt ook als afgekeurd, ook als niemand de status
    veranderde. Tot iemand die kopie opnieuw beoordeelt, komt het bestand niet terug als gekozen beeld of kaft.
    Geeft de reden, of "" als er niets aan de hand is.
    """
    for row in conn.execute(
        "SELECT id FROM images WHERE project_id = ? AND sha256 = ? AND id IS NOT ? ORDER BY id",
        (project_id, sha256, image_id),
    ):
        review = conn.execute(
            "SELECT id, verdict FROM reviews WHERE image_id = ? ORDER BY id DESC LIMIT 1", (row["id"],)
        ).fetchone()
        if review is not None and review["verdict"] in BLOCKING_REVIEW_VERDICTS:
            label = REVIEW_VERDICTS.get(review["verdict"], review["verdict"])
            return (
                f"Precies hetzelfde bestand (afbeelding #{row['id']}) is bij Beoordelen “{label}” "
                f"(beoordeling #{review['id']}). Het komt pas terug als die afbeelding opnieuw is beoordeeld; "
                "kies tot dan een ander beeld."
            )
    return ""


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
    fingerprint: str,
) -> list[dict]:
    """De redenen om deze export tegen te houden. Een lege lijst: de export mag worden vastgelegd.

    Wat er geldt, hangt af van de soort van de poging (``attempt.kind``, zie de kop van dit bestand).
    """
    project_id = attempt.project_id
    kind = attempt.kind
    problems: list[dict] = []

    # --- wat de engine aanlevert: de vorm
    shape = _manifest_problem(manifest, project_id, kind)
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
    # "error" = blokkerend voor deze soort; de engine zet wat deze soort niet tegenhoudt als "warning".
    problems += [
        _reason(item["code"], item["where"], item["message"]) for item in report if item["severity"] == "error"
    ]

    # --- wat er nu in de opslag staat, los van wat de engine zegt
    spec: PrintSpecVersion | None = None
    if kind == "final":
        spec_problems, spec = _spec_problems(conn, print_spec_version_id)
        problems += spec_problems
    elif print_spec_version_id is not None:  # een review-PDF of vrijgegeven boek: bevestigen hoeft (nog) niet
        spec_problems, spec = _spec_problems(conn, print_spec_version_id, confirmed=False)
        problems += spec_problems
    layout_problems, layout = _layout_problems(conn, project_id, layout_version_id)
    problems += layout_problems
    scenes = list_scenes(conn, project_id)
    if not scenes:
        problems.append(
            _reason("no_scenes", "Boek", "Dit boek heeft nog geen scènes. Voeg ze toe bij Verhaal en scènes.")
        )
    elif not any(_has_visible_text(scene.story_text) for scene in scenes):
        what = "niet definitief geëxporteerd" if kind == "final" else f"geen {EXPORT_KINDS[kind].lower()}"
        problems.append(
            _reason(
                "no_story_text",
                "Boek",
                f"Geen enkele scène heeft verhaaltekst. Een boek zonder één woord verhaal wordt {what}: vul de "
                "tekst in bij Verhaal en scènes.",
            )
        )
    problems += _approval_problems(conn, project_id, kind, fingerprint)
    if kind == "final":
        problems += _released_notice_problems(conn, project_id)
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
    elif kind != "final":
        problems += _spec_unnamed_problems(conn, manifest["print_spec"])
    if not layout_problems:  # bij een andere opmaakversie is dat al de reden
        problems += _layout_claim_problems(layout, scenes, manifest)
    problems += _page_plan_problems(layout, scenes, manifest, kind)
    if _is_v2(layout) and kind != "review":  # een review-PDF laat juist zien wat er nog ontbreekt
        problems += [_reason(code, where, message) for code, where, message in v2_missing_parts(layout, scenes)]
    problems += _job_problems(conn, project_id, manifest.get("job_id"))
    printed = _printed_images(conn, project_id, scenes, layout, manifest, problems, kind)
    problems += _image_file_problems(files, printed)
    if kind != "review":  # een review-PDF is er juist om zo'n boek te bekijken
        states = _review_states(conn, project_id, [image.id for image, _where in printed])
        for image, where in printed:
            state = states.get(image.id)
            if state is not None:
                problems += [
                    _reason(code, where, f"Afbeelding #{image.id}: {message}")
                    for severity, code, message in review_findings(state)
                    if severity == "error"
                ]
    problems += _mock_problems(kind, manifest, printed)
    problems += _pdf_problems(measured, manifest, spec, kind)
    return problems


def _approval_problems(conn: sqlite3.Connection, project_id: int, kind: str, fingerprint: str) -> list[dict]:
    """De versie van het boek en de goedkeuring daarvan, per soort (zie de kop van dit bestand).

    Een review-PDF en een vrijgegeven boek dragen altijd de versie (de vingerafdruk). Vrijgeven vraagt
    een geldige goedkeuring van precies die versie; drukklaar ook, zodra het project een beoordeling heeft
    (zoals de database, migratie 0006 deel 8; de engine eist het altijd, ``engine.export_output``).

    De kern vergelijkt de vingerafdruk die de aanroeper opgeeft; uitrekenen uit het boek zelf kan alleen de engine
    (``plan.fingerprint``). Dat die vingerafdruk bij de inhoud van deze export hoort, dwingt dus alleen
    ``engine.export_output`` af (ontwerp §2.4; bevinding F6 van de controle van L2).
    """
    if kind in READING_KINDS and not _is_fingerprint(fingerprint):
        return [
            _reason(
                "fingerprint_missing",
                "Boek",
                f"Een {EXPORT_KINDS[kind].lower()} draagt de versie van het boek (de vingerafdruk: 64 tekens 0-9 "
                "en a-f). Die ontbreekt of is ongeldig. Probeer de export opnieuw.",
            )
        ]
    if kind == "review":
        return []
    latest = _latest_review(conn, project_id) if _has_table(conn, "book_reviews") else None
    if kind == "final" and latest is None:
        return []
    if latest is not None and latest.decision == "approved" and latest.fingerprint == fingerprint:
        return []
    if latest is None:
        why = "Het boek is nog niet beoordeeld: maak de review-PDF, lees die en leg de beoordeling vast."
    elif latest.decision != "approved":
        why = (
            f"De laatste beoordeling (#{latest.id}, door {latest.reviewer}) vraagt om wijzigingen. Pas het boek "
            "aan, maak een nieuwe review-PDF en laat die beoordelen."
        )
    else:
        why = (
            f"De laatste goedkeuring (#{latest.id}, door {latest.reviewer}) is van een andere versie: het boek is "
            "sindsdien veranderd. Maak een nieuwe review-PDF en laat die beoordelen."
        )
    what = "Vrijgeven" if kind == "released" else "Drukklare bestanden maken"
    return [
        _reason(
            "approval_missing",
            "Beoordeling",
            f"{what} kan alleen met een geldige goedkeuring van precies deze versie van het boek. {why}",
        )
    ]


def _released_notice_problems(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    """Geen drukklaar boek zolang het nieuwste vrijgegeven boek meldingen draagt (N11, O-25).

    Bijvoorbeeld "Gemaakt met voorlopige standaarden": zo'n boek mag niet ongemerkt drukklaar worden.
    Ook een gearchiveerd vrijgegeven boek telt: archiveren haalt de melding niet weg.
    """
    row = conn.execute(
        "SELECT id, manifest FROM book_exports WHERE project_id = ? AND kind = 'released' ORDER BY id DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    if row is None:
        return []
    manifest = from_json(row["manifest"])
    notices = manifest.get("notices") if isinstance(manifest, dict) else None
    shown = [notice for notice in notices if isinstance(notice, str)] if isinstance(notices, list) else []
    if not shown:
        return []
    return [
        _reason(
            "released_with_notices",
            "Boek",
            f"Het nieuwste vrijgegeven boek (export #{row['id']}) draagt de melding “{_short(shown[0], 120)}”. "
            "Zolang dat zo is, komen er geen drukklare bestanden: geef eerst een versie vrij zonder meldingen.",
        )
    ]


def _manifest_problem(manifest: Any, project_id: int, kind: str = "final") -> str:
    """Wat er mis is met de vorm van de verantwoording (de eerste fout), of "" als de vorm klopt."""
    if not isinstance(manifest, dict):
        return "het is geen verzameling gegevens"
    if _too_deep(manifest, MAX_MANIFEST_DEPTH):
        # Zo diep is een echte verantwoording nooit; de database weigert JSON van meer dan 1000 lagen met
        # een technische fout, en daaronder zou het alleen de opslag vullen (controle G-3, GEH-G3-REST).
        return f"ze is dieper genest dan {MAX_MANIFEST_DEPTH} lagen"
    if not storable_json(manifest):
        # Bijvoorbeeld een getal dat oneindig of "geen getal" (NaN) is, of een half teken: de database
        # zou de export dan pas bij het vastleggen weigeren, met een technische fout (controle G-3).
        return (
            "er staat iets in dat niet kan worden bewaard (bijvoorbeeld een getal dat oneindig of geen getal "
            "is, of een teken dat niet kan worden opgeslagen)"
        )
    for key in ("engine_version", "project_id", "page_count"):
        if not _is_row_id(manifest.get(key)) or manifest[key] < 1:
            return f"'{key}' ontbreekt of is geen positief geheel getal"
    if manifest["project_id"] != project_id:
        return "de verantwoording gaat over een ander project dan de exportpoging"
    if manifest.get("kind", kind) != kind:
        return "de verantwoording noemt een andere soort uitvoer dan de exportpoging"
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
    if kind in READING_KINDS:
        for key in ("trim_width_mm", "trim_height_mm"):  # een review-PDF heeft het afgewerkte formaat
            if not _is_number(spec.get(key)) or spec[key] <= 0:
                return f"'print_spec.{key}' ontbreekt"
    if kind == "final":
        for key in ("min_pages", "max_pages", "page_step"):  # het aantal pagina's moet bij de drukker passen
            if not _is_row_id(spec.get(key)) or spec[key] < 1:
                return f"'print_spec.{key}' ontbreekt of is geen positief geheel getal"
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
    if not isinstance(manifest.get("layout"), dict):  # de opmaak waarmee het boek is gezet (INT2-SR2-01)
        return "'layout' ontbreekt"
    plan = manifest.get("page_plan")
    if (
        not isinstance(plan, dict)
        or not all(_is_row_id(plan.get(key)) and plan[key] >= 1 for key in ("page_target", "natural_page_count"))
        or not isinstance(plan.get("pages"), list)
        or not all(isinstance(page, dict) and _is_int(page.get("page")) for page in plan["pages"])
        or not isinstance(plan.get("empty_pages"), list)
        or not all(_is_int(number) for number in plan["empty_pages"])
        or not isinstance(plan.get("below_printer_minimum"), bool)
    ):
        return "'page_plan' ontbreekt of is onvolledig"
    if not isinstance(manifest.get("is_mock"), bool):
        return "'is_mock' ontbreekt (is het boek gemaakt met mockinhoud: ja of nee)"
    job_id = manifest.get("job_id")
    if job_id is not None and (not _is_row_id(job_id) or job_id < 1):
        return "'job_id' is geen geldig nummer van een productie"
    notices = manifest.get("notices")
    if not isinstance(notices, list) or not all(_has_visible_text(notice) for notice in notices):
        return "'notices' ontbreekt of bevat een lege melding"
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
    if "portrait" in manifest or manifest["layout"].get("format") == "v2":  # een vrij boek hoeft het niet te noemen
        portrait = manifest.get("portrait")
        if (
            not isinstance(portrait, dict)
            or not _given_id(portrait, "image_id")
            or not _given_text(portrait, "image_sha256")
            or not isinstance(portrait.get("names"), list)
            or not all(isinstance(name, str) for name in portrait["names"])
        ):
            return "'portrait' ontbreekt of is onvolledig"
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


def _spec_problems(
    conn: sqlite3.Connection, version_id: Any, *, confirmed: bool = True
) -> tuple[list[dict], PrintSpecVersion | None]:
    """Een definitieve export vraagt de nieuwste maten van de drukker, compleet en door iemand met naam bevestigd.

    Met ``confirmed=False`` (een review-PDF of vrijgegeven boek) alleen: de versie bestaat en is de nieuwste.
    """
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
        return [
            _reason("spec_missing", where, f"De maten van de drukker (versie-id {_number_text(version_id)}) bestaan niet.")
        ], None
    spec = print_spec_version_from_row(row)
    found: list[dict] = []
    if not confirmed:
        pass
    elif not spec.is_confirmed:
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
    if absent and confirmed:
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


def _spec_unnamed_problems(conn: sqlite3.Connection, claimed: dict) -> list[dict]:
    """Een review-PDF zonder versie van de maten: alleen goed als er voor dit product nog niets is vastgelegd."""
    latest = _current_print_spec(conn, claimed["product_id"])
    if latest is None and claimed.get("version_id") is None:
        return []
    return [
        _reason(
            "spec_mismatch",
            "Drukspecificatie",
            "De export noemt geen vastgelegde versie van de maten van de drukker, maar die is er wel (of de "
            "verantwoording noemt er een). Probeer de export opnieuw.",
        )
    ]


def _layout_claim_problems(layout: dict, scenes: list[Scene], manifest: dict) -> list[dict]:
    """Is het boek gezet met precies de opmaak van de opmaakversie die de export noemt (INT2-SR2-01)?

    De engine zet de opmaak in de verantwoording (``layout``). Elke instelling van het boek (typografie,
    teksten, omslag, paginadoel) moet gelijk zijn aan de opgeslagen versie, en de opgeslagen opmaak van elke
    scène ook; een scène zonder eigen opmaak krijgt in de engine de standaard, die kan de kern niet narekenen.
    """
    claimed = manifest["layout"]
    differ = [
        LAYOUT_SETTING_LABELS.get(key, key)
        for key in DEFAULT_BOOK_LAYOUT
        if key != "scenes" and claimed.get(key) != layout.get(key, DEFAULT_BOOK_LAYOUT[key])
    ]
    claimed_scenes = claimed.get("scenes") if isinstance(claimed.get("scenes"), dict) else {}
    current = {str(scene.id) for scene in scenes}
    differ += [
        f"scène {key}"
        for key, value in sorted((layout.get("scenes") or {}).items())
        if key in current and claimed_scenes.get(key) != value
    ]
    if not differ:
        return []
    return [
        _reason(
            "layout_mismatch",
            "Opmaak",
            "De verantwoording noemt een andere opmaak dan de opmaakversie van de export ("
            + ", ".join(_short(str(name), 40) for name in differ[:6])
            + (" en meer" if len(differ) > 6 else "")
            + "). Het boek is dan niet gezet zoals de opmaak zegt. Probeer de export opnieuw.",
        )
    ]


def _is_v2(layout: dict) -> bool:
    return layout.get("format", DEFAULT_BOOK_LAYOUT["format"]) == "v2"


def v2_page_kinds(scene_count: int) -> tuple[str, ...]:
    """De vaste volgorde van de pagina's in een boek in Standaard V2, met de soort van elke pagina.

    Met 8 scènes zijn het er 24 (``V2_PAGE_COUNT``). Met minder ook: op elke lege plek komt een grijs vak. Met meer
    scènes wordt het boek langer; zo'n boek kan alleen als review-PDF.
    """
    plates = max(scene_count, V2_SCENE_COUNT)
    return ("title", *("portrait",) * 2, *("scene",) * (2 * plates), *("search",) * 2, "talk", "drawing", "colophon")


def v2_missing_parts(layout: dict, scenes: Iterable[Scene]) -> list[tuple[str, str, str]]:
    """Wat er in de opmaak van een boek in Standaard V2 nog ontbreekt: (code, waar, melding).

    Eén regel voor twee plekken: de controle in de engine (``engine/checks.py``) en de exportpoort. Zolang er iets
    ontbreekt, staat er in de review-PDF een grijs vak op die plek, en wordt het boek niet vrijgegeven of gedrukt. De
    opdracht mag leeg blijven. Of het gezinsportret er is, controleren de engine en de poort als bij elk gedrukt beeld.
    """
    present = {scene.id for scene in scenes}
    found: list[tuple[str, str, str]] = []
    count = len(present)
    if count and count != V2_SCENE_COUNT:  # een boek zonder scènes heeft al een eigen melding
        gap = V2_SCENE_COUNT - count
        what = "1 scène" if abs(gap) == 1 else f"{abs(gap)} scènes"
        found.append(
            (
                "v2_scene_count",
                "Boek",
                f"Een boek in Standaard V2 heeft {V2_SCENE_COUNT} verhaalplaten; dit boek heeft er {count}. "
                + (
                    f"Voeg {what} toe bij Verhaal en scènes. Tot dan staat er in de review-PDF een grijs vak op elke plek "
                    "waar een plaat ontbreekt."
                    if gap > 0
                    else f"Haal {what} weg bij Verhaal en scènes. In de review-PDF staan ze er nu allemaal in, en is het "
                    f"boek langer dan {V2_PAGE_COUNT} pagina's."
                ),
            )
        )
    if not any(_has_visible_text(name) for name in layout["portrait"]["names"]):
        found.append(
            (
                "portrait_names_missing",
                "Gezinsportret",
                "Er staan nog geen namen bij het gezinsportret. Vul ze in bij de opmaak, in de volgorde waarin iedereen op "
                "het portret staat, van links naar rechts.",
            )
        )
    items = layout["search"]["items"]
    absent = V2_SEARCH_COUNT - len(items)
    if absent > 0:
        found.append(
            (
                "search_incomplete",
                "Zoek mee",
                f"“Zoek mee” heeft {V2_SEARCH_COUNT} dingen om te zoeken; er {'ontbreekt' if absent == 1 else 'ontbreken'} er "
                f"nog {absent}. Vul ze in bij de opmaak: wat er gezocht wordt, op welke plaat het staat en waar.",
            )
        )
    for number, item in enumerate(items, start=1):
        if item["scene_id"] not in present:
            why = "er is nog geen plaat bij gekozen (of die scène zit niet meer in het boek)"
        elif item["x"] is None or item["y"] is None:
            why = "de plek op de plaat is nog niet gekozen"
        else:
            continue
        found.append(
            (
                "search_incomplete",
                "Zoek mee",
                f"“Zoek mee” nummer {number} (“{_short(item['text'], 60)}”): {why}. Zonder dat is er geen ronde uitsnede van "
                "te maken.",
            )
        )
    if not any(_has_visible_text(question) for question in layout["talk"]["questions"]):
        found.append(
            ("talk_questions_missing", "Samen praten", "“Samen praten” heeft nog geen vragen. Vul ze in bij de opmaak.")
        )
    if not _has_visible_text(layout["talk"]["drawing_prompt"]):
        found.append(
            (
                "drawing_prompt_missing",
                "Tekenpagina",
                "De tekenpagina heeft nog geen opdracht. Vul die in bij de opmaak.",
            )
        )
    if not _has_visible_text(layout["colophon"]):
        found.append(("colophon_missing", "Colofon", "Het colofon is leeg. Vul het in bij de opmaak."))
    return found


def _page_plan_problems(layout: dict, scenes: list[Scene], manifest: dict, kind: str) -> list[dict]:
    """Het paginaplan: het werkdoel uit de opmaak, het natuurlijke aantal pagina's en, bij drukklaar, de drukker.

    Het aantal pagina's volgt de inhoud (de engine rekent het uit); de opmaak bewaart het werkdoel
    (``page_count``, bijvoorbeeld 24). Er wordt nooit opgevuld om een doel of het minimum van de drukker te
    halen: alleen drukklare bestanden vragen een aantal dat de drukker kan maken (N4). In Standaard V2 ligt de
    volgorde van de pagina's vast (``v2_page_kinds``), dus daar kan de kern het hele plan narekenen.
    """
    found: list[dict] = []
    plan = manifest["page_plan"]
    book_format = layout.get("format", DEFAULT_BOOK_LAYOUT["format"])
    if plan.get("format", DEFAULT_BOOK_LAYOUT["format"]) != book_format:
        found.append(
            _reason(
                "page_plan_mismatch",
                "Boek",
                "De verantwoording noemt een andere boekvorm dan de opmaak "
                f"(“{BOOK_FORMATS.get(book_format, book_format)}”). Probeer de export opnieuw.",
            )
        )
    elif _is_v2(layout) and tuple(page.get("kind") for page in plan["pages"]) != v2_page_kinds(len(scenes)):
        found.append(
            _reason(
                "page_plan_mismatch",
                "Boek",
                "De pagina's in de verantwoording staan niet in de vaste volgorde van Standaard V2. Probeer de export "
                "opnieuw.",
            )
        )
    target = layout.get("page_count", DEFAULT_BOOK_LAYOUT["page_count"])
    if plan["page_target"] != target:
        found.append(
            _reason(
                "page_plan_mismatch",
                "Boek",
                f"De verantwoording noemt een werkdoel van {_number_text(plan['page_target'])} pagina's, maar de "
                f"opmaak zegt {target}. Probeer de export opnieuw.",
            )
        )
    page_count = manifest["page_count"]
    if plan["natural_page_count"] != page_count or len(plan["pages"]) != page_count:
        found.append(
            _reason(
                "page_count_mismatch",
                "Boek",
                f"De verantwoording noemt {_number_text(page_count)} pagina's, maar het paginaplan van het boek "
                f"heeft er {_number_text(plan['natural_page_count'])}. Probeer de export opnieuw.",
            )
        )
    if kind == "final":
        spec = manifest["print_spec"]
        low, high, step = spec["min_pages"], spec["max_pages"], spec["page_step"]
        if not (low <= page_count <= high and (page_count - low) % step == 0):
            found.append(
                _reason(
                    "page_count_invalid",
                    "Boek",
                    f"Dit boek heeft {_number_text(page_count)} pagina's; de drukker maakt {low} tot en met {high} "
                    f"pagina's, in stappen van {step}. Drukklare bestanden kunnen er dan niet komen; een review-PDF "
                    "wel. Voeg inhoud toe (scènes, een opdracht of een slottekst) of kies een ander product.",
                )
            )
    return found


def _job_problems(conn: sqlite3.Connection, project_id: int, job_id: Any) -> list[dict]:
    """Noemt de verantwoording een productie (``job_id``), dan bestaat die en hoort ze bij dit project."""
    if job_id is None:
        return []
    row = conn.execute("SELECT project_id FROM production_jobs WHERE id = ?", (job_id,)).fetchone()
    if row is not None and row["project_id"] == project_id:
        return []
    return [
        _reason(
            "job_invalid",
            "Productie",
            f"De verantwoording noemt productie {_number_text(job_id)}, maar die bestaat niet of hoort bij een "
            "ander project.",
        )
    ]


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
    kind: str = "final",
) -> list[tuple[ImageRecord, str]]:
    """De beelden die volgens de verantwoording in het boek komen, nagekeken tegen wat er nu gekozen is.

    Vult ``problems`` aan; geeft de beelden terug die kloppen, met waar ze staan ("Scène 2: …", "Gezinsportret",
    "Omslag"). Er wordt nooit stilletjes een ander beeld gedrukt dan de mens koos: een ander beeld is een fout. Alleen
    een review-PDF mag een plaatshouder tonen (de verantwoording noemt dan geen beeld): voor een scène
    zonder bruikbare illustratie, of als er nog geen kaft of gezinsportret is gekozen. De ronde uitsneden van
    "Zoek mee" komen uit de illustraties van de scènes, dus die zijn dan al nagekeken.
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
        if kind == "review" and _placeholder(entry):
            continue  # de review-PDF toont "Hier ontbreekt de illustratie"; de controle van de engine zegt waarom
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

    claimed_portrait = manifest.get("portrait") or {"image_id": None, "image_sha256": None, "names": []}
    portrait, why = _expected_portrait(conn, project_id, layout) if _is_v2(layout) else (None, "")
    if kind == "review" and _placeholder(claimed_portrait):
        pass  # de review-PDF toont "Hier ontbreekt nog het gezinsportret"
    elif portrait is None and _is_v2(layout):
        problems.append(_reason("portrait_missing", "Gezinsportret", why))
    elif portrait is None:
        if not _placeholder(claimed_portrait):
            problems.append(
                _reason(
                    "portrait_not_as_chosen",
                    "Gezinsportret",
                    f"De verantwoording noemt een gezinsportret, maar dat hoort alleen bij de boekvorm “{BOOK_FORMATS['v2']}”. "
                    "Probeer de export opnieuw.",
                )
            )
    elif claimed_portrait["image_id"] != portrait.id or claimed_portrait["image_sha256"] != portrait.sha256:
        problems.append(
            _reason(
                "portrait_not_as_chosen",
                "Gezinsportret",
                f"De verantwoording noemt een ander beeld dan het gekozen gezinsportret (afbeelding #{portrait.id}). "
                "Probeer de export opnieuw.",
            )
        )
    elif all(image.id != portrait.id for image, _where in printed):
        printed.append((portrait, "Gezinsportret"))
    if _is_v2(layout) and claimed_portrait["names"] != layout["portrait"]["names"]:
        problems.append(
            _reason(
                "portrait_not_as_chosen",
                "Gezinsportret",
                "De verantwoording noemt andere namen bij het gezinsportret dan de opmaak. Probeer de export opnieuw.",
            )
        )

    cover, why = _expected_cover(conn, project_id, layout)
    claimed_cover = manifest["cover"]
    if kind == "review" and _placeholder(claimed_cover):
        pass  # de review-PDF toont "Nog geen kaft gekozen" (of waarom de gekozen kaft niet kan)
    elif cover is None:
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


def _placeholder(entry: dict) -> bool:
    """Noemt de verantwoording hier geen beeld (een plaatshouder in een review-PDF)?"""
    return entry["image_id"] is None and entry["image_sha256"] is None


def _expected_cover(conn: sqlite3.Connection, project_id: int, layout: dict) -> tuple[ImageRecord | None, str]:
    """Het beeld dat op het omslag hoort, of ``None`` met de reden. Dezelfde regel als in de engine: precies
    het gekozen omslagbeeld. Er is geen terugval op een illustratie uit het boek (N3): de kaft is een apart
    ontworpen beeld, en zonder keuze komt er geen vrijgegeven of drukklaar boek."""
    chosen = (layout.get("cover") or {}).get("image_id")
    if chosen is None:
        return None, (
            "Er is nog geen kaft gekozen. De kaft is een apart ontworpen beeld: kies het bij Opmaak en export, "
            "onder Opmaak (De kaft). Er wordt nooit vanzelf een illustratie uit het boek als kaft gebruikt."
        )
    return _expected_choice(conn, project_id, chosen, "Het beeld dat voor het omslag is gekozen", "een ander omslagbeeld")


def _expected_portrait(conn: sqlite3.Connection, project_id: int, layout: dict) -> tuple[ImageRecord | None, str]:
    """Het gezinsportret van een boek in Standaard V2, of ``None`` met de reden. Dezelfde regel als bij de kaft."""
    chosen = layout["portrait"]["image_id"]
    if chosen is None:
        return None, (
            "Er is nog geen gezinsportret gekozen. Kies het bij Opmaak en export, onder Opmaak (Het gezinsportret)."
        )
    return _expected_choice(conn, project_id, chosen, "Het beeld dat als gezinsportret is gekozen", "een ander gezinsportret")


def _expected_choice(
    conn: sqlite3.Connection, project_id: int, chosen: Any, what: str, other: str
) -> tuple[ImageRecord | None, str]:
    """Kan het beeld dat een mens in de opmaak koos nog gedrukt worden? Zo niet, dan ``None`` met de reden."""
    row = (
        conn.execute("SELECT project_id, is_archived, status FROM images WHERE id = ?", (chosen,)).fetchone()
        if _is_row_id(chosen)
        else None
    )
    if row is None or row["project_id"] != project_id or row["is_archived"]:
        return None, (
            f"{what}, is gearchiveerd of bestaat niet meer. Er wordt niet stilletjes een ander beeld gebruikt: kies bij "
            f"de opmaak {other}."
        )
    if row["status"] == "rejected":
        return None, f"{what}, is afgekeurd. Kies bij de opmaak {other}."
    return get_image(conn, chosen), ""


def _mock_problems(kind: str, manifest: dict, printed: list[tuple[ImageRecord, str]]) -> list[dict]:
    """MOCK volgt de inhoud (N9): een beeld in het boek van een mock maakt het boek mock. Nooit drukklaar (N5).

    Een boek met mockinhoud dat niet als mock is gemarkeerd, wordt bij elke soort tegengehouden: anders
    staat "MOCK - geen echte productie" er niet op. Meldingen (``notices``) horen niet in drukklare bestanden.
    """
    found: list[dict] = []
    mock = [(image, where) for image, where in printed if image.generator.startswith(MOCK_GENERATOR_PREFIX)]
    if mock and not manifest["is_mock"]:
        image, where = mock[0]
        more = f" (en nog {len(mock) - 1} andere)" if len(mock) > 1 else ""
        found.append(
            _reason(
                "mock_not_declared",
                where,
                f"Afbeelding #{image.id} is gemaakt door een mock ({_short(image.generator, 60)}){more}, maar de "
                "export is niet als mock gemarkeerd. Een boek met mockinhoud draagt op elke pagina “MOCK - geen "
                "echte productie”.",
            )
        )
    if kind == "final" and (mock or manifest["is_mock"]):
        found.append(
            _reason(
                "mock_final",
                "Boek",
                "Dit boek is gemaakt met mockinhoud (gesimuleerd, geen echte productie). Daar komen nooit drukklare "
                "bestanden van.",
            )
        )
    if kind == "final" and manifest["notices"]:
        found.append(
            _reason(
                "final_with_notices",
                "Boek",
                f"Drukklare bestanden kunnen niet met een melding (“{_short(manifest['notices'][0], 120)}”). "
                "Los eerst op waar de melding over gaat.",
            )
        )
    return found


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
    measured: dict[str, PdfMeasurement | None],
    manifest: dict,
    spec: PrintSpecVersion | None,
    kind: str = "final",
) -> list[dict]:
    """Kloppen de nagemeten bestanden met de maten van de drukker én met wat de verantwoording zegt?

    Drukklaar: het binnenwerk heeft ``page_count`` pagina's met afloop, het omslag één pagina met de rug.
    Een review-PDF of vrijgegeven boek: één PDF met de kaft en dan het binnenwerk (``page_count`` + 1
    pagina's), en als tweede bestand de kaftpagina alleen; alle pagina's op het afgewerkte formaat.
    """
    found: list[dict] = []
    page_count = manifest["page_count"]
    interior, cover = measured.get("interior"), measured.get("cover")
    reading = kind in READING_KINDS
    trim = (manifest["print_spec"].get("trim_width_mm"), manifest["print_spec"].get("trim_height_mm"))
    if interior is not None:
        found += _claim_problems("interior", interior, manifest["interior_pdf"])
        expected = page_count + 1 if reading else page_count
        if interior.page_count != expected:
            what = "de kaft en het binnenwerk samen" if reading else "het binnenwerk"
            found.append(
                _reason(
                    "pdf_page_count",
                    "PDF binnenwerk",
                    f"Binnenwerk: het PDF-bestand heeft {interior.page_count} pagina's in plaats van {expected} "
                    f"({what}).",
                )
            )
        if reading:
            found += _size_problems("Binnenwerk", interior, float(trim[0]), float(trim[1]))
        elif spec is not None and "page_width_mm" in spec.data and "page_height_mm" in spec.data:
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
        if reading:
            found += _size_problems("Omslag", cover, float(trim[0]), float(trim[1]))
        elif spec is not None and "cover_base_width_mm" in spec.data and "cover_height_mm" in spec.data:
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
    height = float(spec.data["cover_height_mm"])
    if abs(float(claimed["height_mm"]) - height) > 0.01:  # EXP-F3: ook de hoogte die de verantwoording noemt
        return width, _reason(
            "cover_height_mismatch",
            "Omslag",
            f"De verantwoording noemt een andere hoogte van het omslag dan de vastgelegde maten ({height:.2f} mm). "
            "Probeer de export opnieuw.",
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
    return export_attempt_from_row(require_row(row, f"Exportpoging {_number_text(attempt_id)}"))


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


def _clean_reasons(reasons: Any) -> tuple[list[dict], bool]:
    """Redenen in vaste vorm: ``{"code", "where", "message"}``, met minstens één reden met uitleg.

    Geeft ook terug of er een teken moest worden vervangen: een half teken (een losse surrogaat) kan de
    database niet bewaren. Dat wordt "\ufffd", zodat de poging tóch kan worden afgesloten (GEH-X2).
    """
    if not isinstance(reasons, (list, tuple)) or not reasons:
        raise ValidationError("Geef minstens één reden op waarom de export is tegengehouden.")
    clean: list[dict] = []
    replaced = False
    for item in reasons:
        values = [item.get(key) for key in ("code", "where", "message")] if isinstance(item, dict) else [None] * 3
        if any(value is not None and not isinstance(value, str) for value in values):
            # Niet omzetten: een getal met duizenden cijfers of een diep geneste lijst kan Python niet eens als
            # tekst schrijven, en iets anders dan tekst is hier altijd een fout van de aanroeper.
            raise ValidationError("Een reden om een export tegen te houden bestaat uit tekst: code, plaats en uitleg.")
        message = clean_text(values[2])
        if not message:
            raise ValidationError("Elke reden om een export tegen te houden heeft een uitleg nodig.")
        texts = [_storable(text) for text in (clean_text(values[0]), clean_text(values[1]), message)]
        replaced = replaced or any(changed for _text, changed in texts)
        (code, _c), (where, _w), (text, _t) = texts
        clean.append(_reason(code or "blocked", where or "Boek", text))
    return clean, replaced


def _replaced_characters(closed: ExportAttempt) -> ValidationError:
    """De melding als een reden een teken bevatte dat niet kon worden bewaard (de poging is wél afgesloten)."""
    return ValidationError(
        f"Exportpoging #{closed.id} is afgesloten, maar de reden bevatte een teken dat niet kan worden opgeslagen "
        "(een half teken). Dat teken staat in het logboek als “\ufffd”."
    )


class _DatabaseRefusal(Exception):
    """De database weigerde een export (intern; ``complete_export`` maakt er een gewone reden van)."""

    def __init__(self, reason: dict) -> None:
        super().__init__(reason["message"])
        self.reason = reason


#: Wat de regels van de database (migratie 0006, deel 8) betekenen, als reden van de exportpoort.
_DATABASE_REFUSALS: tuple[tuple[str, str], ...] = (
    ("dragen de versie van het boek", "fingerprint_missing"),
    ("vrijgeven kan alleen met een geldige goedkeuring", "approval_missing"),
    ("alleen van precies de goedgekeurde versie", "approval_missing"),
)


def _database_refusal(exc: sqlite3.IntegrityError) -> dict | None:
    """Een regel van migratie 0006, deel 8, als reden van de exportpoort, in het Nederlands (bevinding S0-F4).

    Die regels melden zich met "book_exports: <uitleg>"; de uitleg is al Nederlands. Geeft None bij elke andere
    weigering: dat is geen regel over de soort of de goedkeuring, maar een technische fout (controle G-3).
    """
    table, _sep, text = str(exc).partition(": ")
    code = next((code for part, code in _DATABASE_REFUSALS if part in text), None) if table == "book_exports" else None
    if code is None:
        return None
    return _reason(code, "Export", f"De database weigerde de export: {text}. Er is niets vastgelegd; los dit eerst op.")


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
    name = " ".join(_safe_text(actor).split())
    if not _has_visible_text(name):
        raise ValidationError(
            f"Vul eerst je naam in: bij {doing} wordt vastgelegd wie dat deed. Er is niets vastgelegd."
        )
    if len(name) > MAX_NAME_LENGTH:
        raise ValidationError(f"Je naam mag hooguit {MAX_NAME_LENGTH} tekens lang zijn.")
    if not storable_json(name):  # een half teken kan de database niet bewaren (GEH-X2)
        raise ValidationError("Je naam bevat een teken dat niet kan worden opgeslagen. Er is niets vastgelegd.")
    return name


def _safe_text(value: Any) -> str:
    """Zoals ``clean_text``, maar zonder technische fout bij een getal met duizenden cijfers of lijsten die heel
    diep in elkaar zitten (dan leeg)."""
    try:
        return clean_text(value)
    except (ValueError, RecursionError):  # "Exceeds the limit (4300 digits) for integer string conversion"
        return ""


def _storable(text: str) -> tuple[str, bool]:
    """``text`` met elk half teken (een losse surrogaat) vervangen door "\ufffd", en of dat nodig was."""
    fixed = "".join("\ufffd" if 0xD800 <= ord(char) <= 0xDFFF else char for char in text)
    return fixed, fixed != text


def _number_text(value: Any) -> str:
    """Een nummer voor in een melding; een getal met duizenden cijfers kan Python niet eens als tekst schrijven."""
    try:
        return str(value)
    except ValueError:
        return "met dit nummer (een getal met duizenden cijfers)"


def _shown(value: Any, limit: int = 60) -> str:
    """Een ongeldige waarde voor in een melding, zoals Python hem schrijft (``repr``), hooguit ``limit`` tekens.

    Zonder technische fout: een getal met duizenden cijfers of lijsten die heel diep in elkaar zitten, kan
    Python niet als tekst schrijven (bevinding F3 van de controle van L2: een kale ``ValueError``).
    """
    try:
        return _short(repr(value), limit)
    except ValueError:
        return "een getal met duizenden cijfers"
    except RecursionError:
        return "een waarde die te diep genest is"


def _check_project_id(project_id: Any) -> None:
    """Een projectnummer dat de database niet eens kan opzoeken: dat project bestaat niet (controle G-3, GEH-X1).

    Zonder deze controle gaf zo'n nummer een technische fout ("Python int too large to convert to SQLite
    INTEGER") in plaats van "bestaat niet".
    """
    if _is_int(project_id) and not _is_row_id(project_id):
        raise NotFoundError(f"Project {_number_text(project_id)} bestaat niet.")


def _require_project(conn: sqlite3.Connection, project_id: Any) -> sqlite3.Row:
    _check_project_id(project_id)
    return require_project(conn, project_id)


def _is_fingerprint(value: Any) -> bool:
    """De versie van een boek: een sha256 in kleine letters (64 tekens 0-9 en a-f), zoals de database eist."""
    return isinstance(value, str) and len(value) == 64 and all(char in "0123456789abcdef" for char in value)


def _too_deep(value: Any, limit: int) -> bool:
    """Is ``value`` (lijsten en verzamelingen in elkaar) dieper genest dan ``limit`` lagen? Zonder recursie."""
    stack: list[tuple[Any, int]] = [(value, 1)]
    while stack:
        item, depth = stack.pop()
        children = item.values() if isinstance(item, dict) else item if isinstance(item, (list, tuple)) else ()
        for child in children:
            if isinstance(child, (dict, list, tuple)):
                if depth + 1 > limit:
                    return True
                stack.append((child, depth + 1))
    return False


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

    De boekvorm (``format``) bepaalt wat er mag. Zonder boekvorm is een opmaak ``free``. In een boek in Standaard V2
    (``v2``) liggen de letter, de maten en het tekstvak vast: wie iets anders meegeeft, krijgt een melding met de
    vaste waarde. De onderdelen van Standaard V2 (portret, namen, "Zoek mee" ...) bestaan alleen in zo'n boek.
    """
    if not isinstance(data, dict):
        raise ValidationError("De opmaak moet uit instellingen met waarden bestaan.")
    _reject_unknown(data, DEFAULT_BOOK_LAYOUT, "de opmaak")
    book_format = _choice(data.get("format", DEFAULT_BOOK_LAYOUT["format"]), BOOK_FORMATS, "de boekvorm")
    is_v2 = book_format == "v2"
    default = V2_BOOK_LAYOUT if is_v2 else DEFAULT_BOOK_LAYOUT

    clean: dict = {
        "format": book_format,
        "title": _one_line(data.get("title"), "De titel"),
        "subtitle": _one_line(data.get("subtitle"), "De ondertitel"),
        "dedication": _book_text(data.get("dedication"), "De opdracht"),
        "closing_text": _book_text(data.get("closing_text"), "De slottekst"),
        "back_text": _book_text(data.get("back_text"), "De tekst op de achterkant"),
    }
    clean.update(_v2_parts(data, default))
    if not is_v2:  # vóór de letter: zo hoort wie de boekvorm vergeet, meteen waar het aan ligt
        used = [LAYOUT_SETTING_LABELS[key] for key in _V2_PARTS if clean[key] != DEFAULT_BOOK_LAYOUT[key]]
        if used:
            raise ValidationError(
                f"Dit hoort alleen bij de boekvorm “{BOOK_FORMATS['v2']}”: {', '.join(used)}. Kies eerst die boekvorm, of "
                "laat het leeg."
            )
    if is_v2:
        clean.update(_fixed_v2_settings(data))
        if clean["closing_text"]:
            raise ValidationError(
                "Een boek in Standaard V2 heeft geen slotpagina (de laatste pagina is het colofon), dus de slottekst zou "
                "nergens staan. Haal de slottekst weg, of kies de boekvorm “Vrij”."
            )
    else:
        clean["page_count"] = _whole_number(data.get("page_count", default["page_count"]), "Het aantal pagina's")
        clean["font_size"] = _whole_number(data.get("font_size", default["font_size"]), "De lettergrootte")
        if clean["page_count"] > MAX_PAGE_COUNT:
            raise ValidationError(f"Het aantal pagina's mag hooguit {MAX_PAGE_COUNT} zijn.")
        if clean["font_size"] not in LAYOUT_FONT_SIZES:
            allowed = ", ".join(str(size) for size in LAYOUT_FONT_SIZES)
            raise ValidationError(f"De lettergrootte moet een van deze waarden zijn: {allowed}.")
        clean.update(_typography(data))

    cover_in = data.get("cover", {})
    if not isinstance(cover_in, dict):
        raise ValidationError("De instellingen van het omslag zijn ongeldig.")
    cover_default = default["cover"]
    _reject_unknown(cover_in, cover_default, "het omslag")
    image_id = cover_in.get("image_id")
    color = _layout_text(cover_in.get("color", cover_default["color"]), "De kleur van het omslag")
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
        merged = {**(V2_SCENE_LAYOUT if is_v2 else DEFAULT_SCENE_LAYOUT), **value}
        template = _choice(merged["template"], LAYOUT_TEMPLATES, "de indeling van een scène")
        if template not in FORMAT_TEMPLATES[book_format]:
            raise ValidationError(
                f"Scène {scene_id}: in een boek in Standaard V2 heeft elke scène de indeling “{LAYOUT_TEMPLATES[V2_TEMPLATE]}”."
                if is_v2
                else f"Scène {scene_id}: de indeling “{LAYOUT_TEMPLATES[template]}” hoort alleen bij de boekvorm "
                f"“{BOOK_FORMATS['v2']}”. Kies eerst die boekvorm."
            )
        zone = merged["text_zone"]
        if is_v2:
            if zone is not None and not _is_fixed_value("text_zone", zone):
                raise _v2_is_fixed("text_zone", f"Scène {scene_id}: in")
            zone = None
        emphasis = normalize_emphasis(merged["emphasis"], where=f"Scène {scene_id}")
        if emphasis and not is_v2:
            raise ValidationError(
                f"Scène {scene_id}: harde en fluisterwoorden horen alleen bij de boekvorm “{BOOK_FORMATS['v2']}”."
            )
        scenes[str(scene_id)] = {
            "template": template,
            "text_page": _choice(merged["text_page"], LAYOUT_TEXT_PAGES, "de pagina van de tekst"),
            "text_place": _choice(merged["text_place"], LAYOUT_TEXT_PLACES, "de plaats van de tekst"),
            "text_style": _choice(merged["text_style"], LAYOUT_TEXT_STYLES, "de stijl van de tekst"),
            "text_zone": None if zone is None else _text_zone(zone, f"Het tekstvak van scène {scene_id}"),
            "emphasis": emphasis,
        }
    clean["scenes"] = scenes
    return clean


# --- Standaard V2 ---------------------------------------------------------------------------------

#: De onderdelen die alleen een V2-boek heeft.
_V2_PARTS = ("portrait", "search", "talk", "colophon")
#: Wat er later bij kwam voor Standaard V2 (op het niveau van het boek): een oudere opmaak noemt het niet.
_V2_KEYS = ("format", *_V2_PARTS)
#: Wat in een V2-boek vastligt, en hoe dat in een melding heet.
_V2_FIXED: dict[str, str] = {
    "page_count": "24 pagina's",
    "font_size": "gewone tekst van 21,4 pt",
    "font_family": "de letter Liberation Serif",
    "text_color": "de tekstkleur #452E1E",
    "text_align": "links uitgelijnde tekst",
    "line_spacing": "regelafstand 1,22",
    "text_zone": "het tekstvak van 28 tot 120 mm van links en 22,5 tot 187,5 mm van boven (bij 21 × 21 cm)",
}


def _fixed_v2_settings(data: dict) -> dict:
    """De vaste maten van Standaard V2. Wat is meegegeven en daarvan afwijkt, wordt geweigerd, met de vaste waarde erbij."""
    for key in _V2_FIXED:
        if key in data and not _is_fixed_value(key, data[key]):
            raise _v2_is_fixed(key, "In")
    return {key: copy.deepcopy(V2_BOOK_LAYOUT[key]) for key in _V2_FIXED}


def _v2_is_fixed(key: str, start: str) -> ValidationError:
    return ValidationError(
        f"{start} een boek in Standaard V2 ligt dit vast: {_V2_FIXED[key]}. Iets anders kan alleen met de boekvorm "
        f"“{BOOK_FORMATS['free']}”."
    )


def _is_fixed_value(key: str, value: Any) -> bool:
    """Is dit de vaste waarde van Standaard V2? Getallen tellen op twee decimalen, zoals overal in de opmaak."""
    fixed = V2_BOOK_LAYOUT[key]
    if isinstance(fixed, dict):
        return (
            isinstance(value, dict)
            and set(value) == set(fixed)
            and all(_same_number(value[side], fixed[side]) for side in fixed)
        )
    if isinstance(fixed, str):
        return isinstance(value, str) and (value == fixed or (key == "text_color" and value.strip().upper() == fixed))
    return _same_number(value, fixed)


def _same_number(value: Any, fixed: float) -> bool:
    number = _finite(value)
    return number is not None and round(number, 2) == round(fixed, 2)


def _v2_parts(data: dict, default: dict) -> dict:
    """Het portret met de namen, "Zoek mee", "Samen praten" en het colofon, gecontroleerd."""
    portrait = _part(data, default, "portrait", "Het gezinsportret")
    image_id = portrait["image_id"]
    search = _part(data, default, "search", "“Zoek mee”")
    talk = _part(data, default, "talk", "“Samen praten”")
    items = []
    for number, item in enumerate(_entries(search["items"], "De lijst van “Zoek mee”", V2_SEARCH_COUNT, "dingen"), start=1):
        what = f"“Zoek mee” nummer {number}"
        if not isinstance(item, dict):
            raise ValidationError(f"{what} is ongeldig.")
        _reject_unknown(item, _SEARCH_ITEM, what)
        item = {**_SEARCH_ITEM, **item}
        items.append(
            {
                "text": _visible_line(item["text"], f"{what}: wat er gezocht wordt", V2_MAX_LINE_LENGTH),
                "scene_id": None if item["scene_id"] is None else _whole_number(item["scene_id"], f"{what}: de scène"),
                "x": _plate_fraction(item["x"], f"{what}: de plek van links"),
                "y": _plate_fraction(item["y"], f"{what}: de plek van boven"),
            }
        )
    return {
        "portrait": {
            "image_id": None if image_id is None else _whole_number(image_id, "Het nummer van het gezinsportret"),
            "names": [
                _visible_line(name, f"Naam {number} bij het gezinsportret", V2_MAX_NAME_LENGTH)
                for number, name in enumerate(
                    _entries(portrait["names"], "De namen bij het gezinsportret", V2_MAX_NAMES, "namen"), start=1
                )
            ],
        },
        "search": {"items": items},
        "talk": {
            "questions": [
                _visible_line(question, f"Vraag {number} van “Samen praten”", V2_MAX_LINE_LENGTH)
                for number, question in enumerate(
                    _entries(talk["questions"], "De vragen van “Samen praten”", V2_MAX_QUESTIONS, "vragen"), start=1
                )
            ],
            "drawing_prompt": _only_text(talk["drawing_prompt"], "De tekenopdracht", V2_MAX_LINE_LENGTH),
        },
        "colophon": _book_text(_require_text(data.get("colophon", default["colophon"]), "Het colofon"), "Het colofon"),
    }


#: De vorm van één ding in "Zoek mee". ``x`` en ``y`` zijn de plek op de plaat, als deel (0 tot en met 1) van haar
#: breedte en hoogte, gemeten vanaf links en vanaf boven.
_SEARCH_ITEM: dict[str, Any] = {"text": "", "scene_id": None, "x": None, "y": None}


def normalize_emphasis(value: Any, *, where: str = "Het verhaal") -> list[dict[str, str]]:
    """Controleer de harde en fluisterwoorden van één scène: ``[{"text": "BOINK!", "kind": "loud"}, ...]``.

    Hooguit ``V2_MAX_EMPHASIS``, elk met een zichtbare tekst van één regel en een soort uit
    ``taxonomy.EMPHASIS_KINDS``. Dezelfde tekst staat er niet twee keer in: ook niet met een andere soort, want dan is
    niet te zeggen hoe die woorden moeten klinken. Of de tekst echt in het verhaal staat, meet de engine.
    """
    clean: list[dict[str, str]] = []
    known: dict[str, str] = {}
    for item in _entries(value, f"{where}: de harde en fluisterwoorden", V2_MAX_EMPHASIS, "stukken tekst"):
        if not isinstance(item, Mapping) or set(item) != {"text", "kind"}:
            raise ValidationError(f"{where}: een hard of fluisterwoord bestaat uit een tekst (text) en een soort (kind).")
        text = _visible_line(item["text"], f"{where}: een hard of fluisterwoord", V2_MAX_LINE_LENGTH)
        kind = _choice(item["kind"], EMPHASIS_KINDS, "de soort van een hard of fluisterwoord")
        if text in known:
            raise ValidationError(
                f"{where}: “{_short(text, 60)}” staat er twee keer in"
                + (", één keer hard en één keer fluisterend. Kies er één." if known[text] != kind else ".")
            )
        known[text] = kind
        clean.append({"text": text, "kind": kind})
    return clean


def _part(data: dict, default: dict, key: str, what: str) -> dict:
    """Eén onderdeel van de opmaak (een groepje instellingen), aangevuld met wat ontbreekt."""
    value = data.get(key, default[key])
    if not isinstance(value, dict):
        raise ValidationError(f"{what}: de instellingen zijn ongeldig.")
    _reject_unknown(value, default[key], what[0].lower() + what[1:])
    return {**default[key], **value}


def _entries(value: Any, what: str, limit: int, of: str) -> list:
    if not isinstance(value, (list, tuple)):
        raise ValidationError(f"{what}: dat moet een lijst zijn.")
    if len(value) > limit:
        raise ValidationError(f"{what}: hooguit {limit} {of}.")
    return list(value)


def _require_text(value: Any, what: str) -> str:
    """Alleen echte tekst: een getal of een lijst wordt niet omgezet."""
    if not isinstance(value, str):
        raise ValidationError(f"{what} moet tekst zijn.")
    return value


def _only_text(value: Any, what: str, limit: int) -> str:
    """Een korte tekst van één regel; leeg mag."""
    text = _one_line(_require_text(value, what), what)
    if len(text) > limit:
        raise ValidationError(f"{what} mag hooguit {limit} tekens lang zijn.")
    return text


def _visible_line(value: Any, what: str, limit: int) -> str:
    """Een korte tekst van één regel met minstens één zichtbaar teken."""
    text = _only_text(value, what, limit)
    if not _has_visible_text(text):
        raise ValidationError(f"{what} is leeg. Vul het in, of haal het weg.")
    return text


def _plate_fraction(value: Any, what: str) -> float | None:
    """Een plek op een plaat, als deel van haar breedte of hoogte (0 tot en met 1); ``None`` = nog niet gekozen."""
    if value is None:
        return None
    number = _finite(value)
    if number is None or not 0 <= number <= 1:
        raise ValidationError(f"{what} moet een getal van 0 tot en met 1 zijn (een deel van de plaat).")
    return round(number, 4)


# --- typografie -------------------------------------------------------------------------------------

#: De instellingen van de typografie en het tekstvak (op het niveau van het boek).
_TYPOGRAPHY_KEYS = ("font_family", "text_color", "text_align", "line_spacing", "text_zone")


def _typography(data: dict) -> dict:
    """Lettertype, tekstkleur, uitlijning, regelafstand en tekstvak van het boek, gecontroleerd.

    Wat ontbreekt krijgt de waarde waarmee de bestaande boeken zijn gezet (``DEFAULT_BOOK_LAYOUT``),
    zodat een oude opmaak die opnieuw wordt opgeslagen er precies zo uit blijft zien.
    """
    color = _layout_text(data.get("text_color", DEFAULT_BOOK_LAYOUT["text_color"]), "De tekstkleur")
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
    number = _finite(value)
    if number is None:
        raise ValidationError(f"{what} moet een getal zijn.")
    return round(number, 2)


def _finite(value: Any) -> float | None:
    """Een gewoon, eindig getal (ook geschreven als "1,4"), of ``None`` als het dat niet is.

    Zonder technische fout bij een getal met duizenden cijfers of lijsten die heel diep in elkaar zitten: Python kan die
    niet als tekst schrijven.
    """
    if isinstance(value, bool):
        return None
    try:
        number = float(str(value).strip().replace(",", "."))
    except (ValueError, RecursionError):
        return None
    return number if math.isfinite(number) else None


def _with_typography(data: dict) -> dict:
    """Een opgeslagen opmaak, aangevuld met de typografie die gold toen die instellingen nog niet bestonden.

    Een opmaak van vóór de typografie-instellingen noemt geen lettertype, tekstkleur, uitlijning,
    regelafstand en tekstvak; zulke boeken zijn gezet met de waarden uit ``DEFAULT_BOOK_LAYOUT``
    (Andika, zwart, gecentreerd). Een opmaak van vóór Standaard V2 noemt geen boekvorm: dat is altijd ``free``, zonder
    de onderdelen van een V2-boek. Een opmaak die alles al noemt, blijft precies wat hij was.
    """
    added = (*_TYPOGRAPHY_KEYS, *_V2_KEYS)
    full = {**{key: copy.deepcopy(DEFAULT_BOOK_LAYOUT[key]) for key in added}, **data}
    full["scenes"] = {
        key: {"text_zone": None, "emphasis": [], **value} for key, value in data.get("scenes", {}).items()
    }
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

    Hetzelfde geldt voor Standaard V2: een opslag zonder boekvorm zou een V2-boek anders ongemerkt weer een vrij boek
    maken, en zonder portret, namen, "Zoek mee", "Samen praten", colofon of harde woorden zouden die verdwijnen. Kiest
    iemand uitdrukkelijk Standaard V2, dan hoeft de typografie er niet bij: die ligt dan vast.
    """
    if current is None:
        return
    old = current.data
    to_v2 = data.get("format") == "v2"
    default = V2_BOOK_LAYOUT if to_v2 else DEFAULT_BOOK_LAYOUT
    lost = [
        f"{_TYPOGRAPHY_NAMES[key]}{_typography_value(key, old[key])}"
        for key in _TYPOGRAPHY_KEYS
        if key not in data and old[key] != default[key] and not to_v2
    ]
    lost += [
        _V2_NAMES[key] for key in _V2_KEYS if key not in data and old[key] not in (default[key], DEFAULT_BOOK_LAYOUT[key])
    ]
    for key, value in data.get("scenes", {}).items():
        scene_id = _whole_number(key, "Het nummer van een scène")
        before = old["scenes"].get(str(scene_id)) or {}
        if "text_zone" not in value and before.get("text_zone") is not None and not to_v2:
            lost.append(f"het eigen tekstvak van scène {scene_id}")
        if "emphasis" not in value and before.get("emphasis"):
            lost.append(f"de harde en fluisterwoorden van scène {scene_id}")
    if lost:
        one = len(lost) == 1
        names = lost[0] if one else f"{', '.join(lost[:-1])} en {lost[-1]}"
        raise ValidationError(
            f"De opmaak is niet opgeslagen, want {names} {'ontbreekt' if one else 'ontbreken'}. De huidige versie "
            f"heeft daar {'een eigen keuze' if one else 'eigen keuzes'} voor; zonder {'die instelling' if one else 'die instellingen'} "
            "zou het boek stilletjes teruggaan naar de standaard (Andika, zwart en gecentreerd, of het tekstvak van "
            "het boek; en een vrije boekvorm zonder de onderdelen van Standaard V2). Sla de hele opmaak op: begin bij "
            "de huidige versie en verander alleen wat anders moet."
        )


#: Hoe de instellingen van de typografie in een melding heten.
_TYPOGRAPHY_NAMES = {
    "font_family": "het lettertype",
    "text_color": "de tekstkleur",
    "text_align": "de uitlijning",
    "line_spacing": "de regelafstand",
    "text_zone": "het tekstvak",
}

#: Hetzelfde voor wat bij Standaard V2 hoort.
_V2_NAMES = {
    "format": "de boekvorm (Standaard V2)",
    "portrait": "het gezinsportret met de namen",
    "search": "de lijst van “Zoek mee”",
    "talk": "“Samen praten” (de vragen en de tekenopdracht)",
    "colophon": "het colofon",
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
    unknown = sorted(_storable(_short(key, 40) if isinstance(key, str) else _shown(key, 40))[0] for key in data if key not in known)
    if unknown:
        raise ValidationError(f"Onbekende instellingen voor {where}: {', '.join(unknown)}.")


def _whole_number(value: Any, what: str) -> int:
    if isinstance(value, bool):
        raise ValidationError(f"{what} moet een geheel getal zijn.")
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError, RecursionError):
        raise ValidationError(f"{what} moet een geheel getal zijn.") from None
    if number < 1:
        raise ValidationError(f"{what} moet minstens 1 zijn.")
    if not _is_row_id(number):  # GEH-X1: zo'n nummer kan de database niet bewaren of opzoeken
        raise ValidationError(f"{what}: dit getal is te groot, zo'n nummer bestaat niet.")
    return number


def _one_line(value: Any, what: str) -> str:
    text = " ".join(_layout_text(value, what).split())
    if len(text) > MAX_BOOK_TEXT_LENGTH:
        raise ValidationError(f"{what} mag hooguit {MAX_BOOK_TEXT_LENGTH} tekens lang zijn.")
    return text


def _book_text(value: Any, what: str) -> str:
    text = _layout_text(value, what)
    if len(text) > MAX_BOOK_TEXT_LENGTH:
        raise ValidationError(f"{what} mag hooguit {MAX_BOOK_TEXT_LENGTH} tekens lang zijn.")
    return text


def _layout_text(value: Any, what: str) -> str:
    """``clean_text``, maar een waarde die Python niet als tekst kan schrijven (een getal met duizenden cijfers,
    lijsten die heel diep in elkaar zitten) geeft een gewone melding in plaats van een technische fout. Een half
    teken (een losse surrogaat) ook: dat kan de database niet bewaren."""
    try:
        text = clean_text(value)
    except (ValueError, RecursionError):
        raise ValidationError(f"{what} moet tekst zijn.") from None
    if _storable(text)[1]:
        raise ValidationError(f"{what} bevat een half teken dat niet kan worden opgeslagen. Typ dat stuk opnieuw.")
    return text


def _choice(value: Any, choices: dict[str, str], what: str) -> str:
    if not isinstance(value, str) or value not in choices:
        raise ValidationError(f"Ongeldige waarde voor {what}: {_shown(value)}.")
    return value


def _check_layout_references(conn: sqlite3.Connection, project_id: int, layout: dict) -> None:
    """Scènes, het omslagbeeld en het gezinsportret waarnaar de opmaak verwijst moeten bij dit project horen.

    Voor het gezinsportret geldt precies de regel van het omslagbeeld: elk beeld van dit project mag (een gemaakt beeld
    zonder scène of een geïmporteerde referentie), zolang het niet gearchiveerd of afgekeurd is, en ook geen kopie is
    van een afgekeurd bestand.
    """
    scene_ids = {
        int(row["id"]) for row in conn.execute("SELECT id FROM scenes WHERE project_id = ?", (project_id,))
    }
    foreign = sorted(int(key) for key in layout["scenes"] if int(key) not in scene_ids)
    if foreign:
        raise ValidationError(f"Scène {foreign[0]} hoort niet bij dit project.")
    for number, item in enumerate(layout["search"]["items"], start=1):
        if item["scene_id"] is not None and item["scene_id"] not in scene_ids:
            raise ValidationError(f"Scène {item['scene_id']} van “Zoek mee” (nummer {number}) hoort niet bij dit project.")
    _check_chosen_image(conn, project_id, layout["cover"]["image_id"], "omslagbeeld")
    _check_chosen_image(conn, project_id, layout["portrait"]["image_id"], "gezinsportret")


def _check_chosen_image(conn: sqlite3.Connection, project_id: int, image_id: int | None, what: str) -> None:
    """Mag dit beeld gekozen worden als omslagbeeld of als gezinsportret?"""
    if image_id is None:
        return
    row = conn.execute(
        "SELECT project_id, is_archived, status, sha256 FROM images WHERE id = ?", (image_id,)
    ).fetchone()
    if row is None or row["project_id"] != project_id:
        raise ValidationError(f"Het gekozen {what} hoort niet bij dit project.")
    if row["is_archived"]:
        raise ValidationError(f"Het gekozen {what} is gearchiveerd. Kies een ander beeld.")
    if row["status"] == "rejected":
        raise ValidationError(f"Het gekozen {what} is afgekeurd. Kies een ander beeld.")
    # Hetzelfde bestand als een afgekeurd beeld komt ook niet via deze keuze terug (images.rejected_file_problem),
    # ook niet als die kopie alleen bij Beoordelen is afgekeurd (GEH-K2).
    problem = rejected_file_problem(conn, project_id, row["sha256"], image_id=image_id) or _rejected_twin_problem(
        conn, project_id, row["sha256"], image_id
    )
    if problem:
        raise ValidationError(f"Het gekozen {what} kan niet worden gebruikt. {problem}")


# ----------------------------------------------------------------------------
# Lezen (ook gebruikt binnen een lopende transactie)
# ----------------------------------------------------------------------------


def _current_layout(conn: sqlite3.Connection, project_id: int) -> BookLayout | None:
    row = conn.execute(
        "SELECT * FROM book_layout_versions WHERE project_id = ? ORDER BY version_no DESC LIMIT 1", (project_id,)
    ).fetchone()
    return _layout_from_row(row) if row is not None else None


def _get_layout_version(conn: sqlite3.Connection, version_id: int) -> BookLayout:
    row = (
        conn.execute("SELECT * FROM book_layout_versions WHERE id = ?", (version_id,)).fetchone()
        if not _is_int(version_id) or _is_row_id(version_id)
        else None
    )
    return _layout_from_row(require_row(row, f"Opmaakversie {_number_text(version_id)}"))


def _current_print_spec(conn: sqlite3.Connection, product_id: str) -> PrintSpecVersion | None:
    row = conn.execute(
        "SELECT * FROM print_spec_versions WHERE product_id = ? ORDER BY version_no DESC LIMIT 1", (product_id,)
    ).fetchone()
    return print_spec_version_from_row(row) if row is not None else None


def _get_export(conn: sqlite3.Connection, export_id: int) -> BookExport:
    row = (
        conn.execute("SELECT * FROM book_exports WHERE id = ?", (export_id,)).fetchone()
        if not _is_int(export_id) or _is_row_id(export_id)  # GEH-X1: een nummer buiten 64 bits bestaat niet
        else None
    )
    return book_export_from_row(require_row(row, f"Export {_number_text(export_id)}"))


def _latest_review(conn: sqlite3.Connection, project_id: int) -> BookReview | None:
    row = conn.execute(
        "SELECT * FROM book_reviews WHERE project_id = ? ORDER BY id DESC LIMIT 1", (project_id,)
    ).fetchone()
    return book_review_from_row(row) if row is not None else None


def _has_table(conn: sqlite3.Connection, name: str) -> bool:
    """Bestaat deze tabel? Alleen een database van vóór migratie 0006 mist de tabellen van de productie-engine.

    In gebruik komt dat niet voor (``Backend`` migreert bij het openen), wel in de migratietests: die maken met
    de huidige code een boek in een oud schema en exporteren het daar. Zo'n database heeft geen beoordeling van
    een boek en geen productie; de poort werkt er dus zoals vóór 0006.
    """
    found = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone()
    return found is not None


def _export_hash(export: BookExport, part: str) -> str:
    if part not in EXPORT_PARTS:
        raise ValidationError(f"Onbekend onderdeel van een export: {_shown(part)}.")
    return export.interior_sha256 if part == "interior" else export.cover_sha256
