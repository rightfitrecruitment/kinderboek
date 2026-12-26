"""Kamerplaten: de vaste kamers van het huis waarin elk boek speelt (Standaard V2 deel 3, ontwerp §17.5).

Van elke kamer is er per kijkhoek (en soms ook voor de avond) één vaste plaat zonder mensen. De beeld-AI
schildert daar alleen mensen en spullen op; daarna legt de code de kamer zelf precies terug. De bank, de kast
en het kleed kunnen zo van bladzijde tot bladzijde niet meer verspringen. Een kamerplaat geldt voor alle boeken:
ze hoort bij geen enkel project, en het slot op een afgerond project gaat er dus niet over.

De regels zijn die van een merkmaster (``core/references.py``), en de database bewaakt ze mee (migratie 0007):

- **Alleen een mens** importeert een kamerplaat, geeft haar vrij of trekt haar in, altijd met naam. De engine
  leest ze alleen.
- **Eén sleutel is één kijkhoek.** De sleutel volgt uit de kamer, de kijkhoek en de stand (``room_plate_key``) en
  houdt die in elke versie. Per sleutel is hooguit één versie vrijgegeven: een nieuwe vrijgave trekt de vorige in,
  in dezelfde transactie.
- **Eén beeld heeft één betekenis.** Een bestand is nooit twee kamerplaten en nooit ook een merkmaster. Een
  proefkamer of een ander nepbeeld wordt nooit een kamerplaat.
- **Vrijgeven** kan alleen als de plaat 2 op 1 is (twee keer zo breed als hoog, net als twee bladzijden naast
  elkaar) en het bestand er nog precies is.
- **Te klein voor druk** houdt het vrijgeven niet tegen. Het staat wel bij de plaat (``properties["print_ppi"]``,
  beeldpunten per inch in druk; Standaard V2 vraagt er minstens 150). De controle voor het drukken beslist.
- **Verwijderen bestaat niet.** Een plaat die niet meer goed is, wordt ingetrokken en blijft bewaard.

Welke kamers en kijkhoeken er zijn, weet de kern niet: die lijst staat in een standaard van de engine. De kern
bewaakt alleen de vorm van de namen.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass

from ._shared import record_event, require_row
from .canonical import canonical_json, sha256_bytes
from .db import Database, utc_now
from .errors import NotFoundError, ValidationError
from .filestore import FileStore, prepare_image

# Een kamerplaat volgt dezelfde regels als een merkmaster; daarom ook dezelfde hulpfuncties.
from .references import (
    KEY_PATTERN,
    MOCK_KEY_PREFIX,
    _check_real_file,
    _choice,
    _database_refusals,
    _file_state,
    _file_users,
    _filename,
    _human,
    _key,
    _measure_properties,
    _record_repairs,
    _required_id,
    _text,
)
from .taxonomy import MASTER_STATUSES, MASTER_TRANSITIONS, ROOM_PLATE_LIGHTS, transition_problem

#: De vorm van de naam van een kamer of kijkhoek: kleine letters en cijfers, met '_' tussen de woorden.
_NAME_PATTERN = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")

#: De 'kamer' van een beeld zonder kamer. De engine geeft zo'n beeld effen papier; daar hoort nooit een plaat bij.
_NO_ROOM = "none"

#: Een kamerplaat is 2 op 1. Een klein verschil mag: de breedte is 1,99 tot en met 2,01 keer de hoogte. Hier in
#: honderdsten, zodat er precies kan worden gerekend.
_RATIO_MIN, _RATIO_MAX = 199, 201

#: Hoe hoog een plaat wordt gedrukt: 210 mm, plus 3 mm afloop boven en onder.
_PRINT_HEIGHT_MM = 216
_MM_PER_INCH = 25.4


@dataclass(frozen=True)
class RoomPlate:
    """Eén versie van een kamerplaat."""

    id: int
    plate_key: str
    room: str
    view: str
    light: str
    version_no: int
    sha256: str
    file_ext: str
    mime_type: str
    byte_size: int
    width: int
    height: int
    original_filename: str
    properties: dict
    source_note: str
    rights_note: str
    status: str
    imported_by: str
    imported_at: str
    released_by: str
    released_at: str | None
    retired_by: str
    retired_at: str | None
    note: str


def room_plate_key(room: str, view: str, light: str = "day") -> str:
    """De sleutel van een kamerplaat: ``room_plate_key("living_room", "whole")`` = ``"LIVING-ROOM-WHOLE-DAY"``.

    ``room`` en ``view`` bestaan uit kleine letters en cijfers, met '_' tussen de woorden, en beginnen met een
    letter (een woord van alleen cijfers mag: ``child_room_2``). ``light`` is 'day' of 'evening'. Alles wat een andere
    vorm heeft, of een sleutel van meer dan 64 tekens geeft, is een ``ValidationError``.

    De sleutel laat niet zien waar de kamer ophoudt en de kijkhoek begint: ``living`` + ``room_whole`` geeft dezelfde
    sleutel als ``living_room`` + ``whole``. De vorm van de sleutel ligt vast in het ontwerp, dus dat is hier niet te
    voorkomen. Verwisselen kan toch niet: een sleutel hoort voorgoed bij de kamer en kijkhoek waarmee hij voor het
    eerst is geïmporteerd. ``import_plate`` en de database weigeren elke andere. De stand staat altijd achteraan en is
    dus altijd duidelijk.

    De kamer ``none`` (een beeld zonder kamer) mag hier wel, want de engine heeft ook voor effen papier een naam nodig.
    Een kamerplaat importeren onder die naam kan niet.
    """
    for value, what, example in ((room, "De kamer", "living_room"), (view, "De kijkhoek", "sofa_front")):
        if not isinstance(value, str) or not _NAME_PATTERN.fullmatch(value):
            raise ValidationError(
                f"{what} heeft niet de goede vorm: alleen kleine letters en cijfers, met '_' tussen de woorden en "
                f"een letter vooraan (bijvoorbeeld {example})."
            )
    _choice(light, ROOM_PLATE_LIGHTS, "de stand van de kamerplaat (day of evening)")
    key = f"{room}_{view}_{light}".replace("_", "-").upper()
    if not KEY_PATTERN.fullmatch(key):
        raise ValidationError(
            f"De naam van de kamer en de kijkhoek zijn samen te lang: de sleutel wordt {len(key)} tekens en mag er "
            "hooguit 64 hebben. Kies kortere namen."
        )
    return key


class RoomPlateService:
    def __init__(self, db: Database, files: FileStore) -> None:
        self._db = db
        self._files = files

    def import_plate(
        self,
        room: str,
        view: str,
        light: str,
        data: bytes,
        filename: str = "",
        *,
        source_note: str,
        imported_by: str,
        rights_note: str = "",
        note: str = "",
    ) -> RoomPlate:
        """Importeer een nieuwe versie van een kamerplaat (status 'geïmporteerd'; vrijgeven is een aparte stap).

        Een mens wijst het bestand aan (``imported_by``, verplicht, nooit de engine) en zegt waar het vandaan komt
        (``source_note``, verplicht). Vastgelegd worden de hash, de pixelmaat en ``properties``: wat er bij een
        merkmaster ook staat (``color_mode``, ``has_icc``, soms ``dpi``), plus ``ratio`` (breedte gedeeld door
        hoogte) en ``print_ppi`` (beeldpunten per inch in druk).

        Een beeld dat niet 2 op 1 is, mag worden geïmporteerd (misschien wil iemand het nog bijsnijden), maar niet
        worden vrijgegeven.

        Staat precies dit bestand al als (niet ingetrokken) versie van deze kamerplaat, dan komt er geen nieuwe
        versie: dat is een vergissing (``ValidationError``), behalve als het opgeslagen bestand beschadigd was of
        ontbrak. Dan herstelt deze import het bestand (logregel ``file.repaired``) en komt de bestaande versie terug.
        """
        plate_key = _import_key(room, view, light)
        imported_by = _human(imported_by, "Wie de kamerplaat importeert")
        source_note = _text(source_note, "De herkomst van het bestand", required=True)
        rights_note = _text(rights_note, "De rechten")
        note = _text(note, "De notitie")
        original_filename = _filename(filename)
        if not isinstance(data, bytes):
            raise ValidationError("Het bestand van de kamerplaat moet uit bytes bestaan.")
        # Het bestand eerst controleren en meten (dat kan even duren), buiten de transactie.
        checked = prepare_image(data)
        properties = {**_measure_properties(data), **_plate_measures(checked.width, checked.height)}

        with _database_refusals(), self._db.write() as conn:
            versions = _plates(conn, plate_key=plate_key)
            if versions and (versions[-1].room, versions[-1].view) != (room, view):
                known = versions[-1]
                raise ValidationError(
                    f"De sleutel {plate_key} hoort al bij kamer '{known.room}' met kijkhoek '{known.view}'. Kamer "
                    f"'{room}' met kijkhoek '{view}' zou dezelfde sleutel krijgen, en dan zijn de twee niet uit elkaar "
                    "te houden. Kies een andere naam voor de kamer of de kijkhoek."
                )
            duplicate = next(
                (v for v in versions if v.sha256 == checked.sha256 and v.status != "retired"), None
            )
            if duplicate is None:
                # Zoals bij een master: alleen een nieuwe versie wordt getoetst. Precies het bestand van een bestaande
                # versie (een herstel) maakt niets nieuws.
                _check_plate_file(conn, plate_key, checked.sha256)
            users_before = _file_users(conn, checked.sha256, checked.ext)
            # Pas nu het bestand: na dit punt kan de import niet meer op de invoer stuklopen.
            stored = self._files.put_image(checked)
            problem = stored.repaired_from or ("missing" if stored.is_new and any(users_before.values()) else "")
            if duplicate is not None:
                if not problem:
                    raise ValidationError(
                        f"Precies dit bestand is al versie {duplicate.version_no} van kamerplaat {plate_key} "
                        f"({MASTER_STATUSES[duplicate.status].lower()}). Er is niets veranderd."
                    )
                _record_repairs(
                    conn,
                    stored,
                    problem,
                    subject=("room_plate", duplicate.id),
                    users_before=users_before,
                    actor=imported_by,
                )
                return duplicate
            version_no = (versions[-1].version_no if versions else 0) + 1
            cursor = conn.execute(
                "INSERT INTO room_plates"
                " (plate_key, room, view, light, version_no, sha256, file_ext, mime_type, byte_size, width, height,"
                "  original_filename, properties, source_note, rights_note, imported_by, imported_at, note)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    plate_key,
                    room,
                    view,
                    light,
                    version_no,
                    stored.sha256,
                    stored.ext,
                    stored.mime_type,
                    stored.byte_size,
                    stored.width,
                    stored.height,
                    original_filename,
                    canonical_json(properties),
                    source_note,
                    rights_note,
                    imported_by,
                    utc_now(),
                    note,
                ),
            )
            plate_id = int(cursor.lastrowid)
            if problem:
                _record_repairs(
                    conn,
                    stored,
                    problem,
                    subject=("room_plate", plate_id),
                    users_before=users_before,
                    actor=imported_by,
                )
            record_event(
                conn,
                project_id=None,
                action="room_plate.imported",
                subject_type="room_plate",
                subject_id=plate_id,
                details={
                    "plate_key": plate_key,
                    "room": room,
                    "view": view,
                    "light": light,
                    "version_no": version_no,
                    "sha256": stored.sha256,
                    "width": stored.width,
                    "height": stored.height,
                    "ratio": properties["ratio"],
                    "print_ppi": properties["print_ppi"],
                    "note": note,
                },
                actor=imported_by,
            )
            return _get_plate(conn, plate_id)

    def release_plate(self, plate_id: int, *, released_by: str, note: str = "") -> RoomPlate:
        """Geef een geïmporteerde versie vrij (alleen een mens). Een eerder vrijgegeven versie van dezelfde sleutel
        wordt in dezelfde transactie ingetrokken. Al vrijgegeven: er verandert niets.

        Dat kan alleen als de plaat 2 op 1 is en het bestand er nog precies is. Te weinig pixels voor druk houdt het
        vrijgeven niet tegen; hoeveel het er zijn (``print_ppi``), staat in de logregel.
        """
        plate_id = _required_id(plate_id, "De kamerplaat")
        released_by = _human(released_by, "Wie de kamerplaat vrijgeeft")
        note = _text(note, "De toelichting")
        with _database_refusals(), self._db.write() as conn:
            plate = _get_plate(conn, plate_id)
            if plate.status == "released":
                return plate
            problem = transition_problem(
                MASTER_TRANSITIONS, MASTER_STATUSES, plate.status, "released", "Een kamerplaat"
            ) or _ratio_problem(plate)
            if problem:
                raise ValidationError(problem)
            state = _file_state(self._files, plate.sha256, plate.file_ext)
            if state != "ok":
                raise ValidationError(
                    f"Het bestand van kamerplaat {plate.plate_key} versie {plate.version_no} "
                    f"{'ontbreekt' if state == 'missing' else 'is beschadigd'}. Importeer precies het "
                    "oorspronkelijke bestand opnieuw voordat je deze versie vrijgeeft."
                )
            now = utc_now()
            previous = conn.execute(
                "SELECT * FROM room_plates WHERE plate_key = ? AND status = 'released' AND id <> ?",
                (plate.plate_key, plate.id),
            ).fetchone()
            if previous is not None:
                # Eerst de oude versie intrekken: de database staat nooit twee vrijgegeven versies toe.
                conn.execute(
                    "UPDATE room_plates SET status = 'retired', retired_by = ?, retired_at = ? WHERE id = ?",
                    (released_by, now, previous["id"]),
                )
                record_event(
                    conn,
                    project_id=None,
                    action="room_plate.retired",
                    subject_type="room_plate",
                    subject_id=int(previous["id"]),
                    details={
                        "plate_key": plate.plate_key,
                        "version_no": int(previous["version_no"]),
                        "replaced_by_plate_id": plate.id,
                        "note": f"Vervangen door versie {plate.version_no}.",
                    },
                    actor=released_by,
                )
            conn.execute(
                "UPDATE room_plates SET status = 'released', released_by = ?, released_at = ?, note = ? WHERE id = ?",
                (released_by, now, note or plate.note, plate.id),
            )
            record_event(
                conn,
                project_id=None,
                action="room_plate.released",
                subject_type="room_plate",
                subject_id=plate.id,
                details={
                    "plate_key": plate.plate_key,
                    "version_no": plate.version_no,
                    "sha256": plate.sha256,
                    "print_ppi": plate.properties.get("print_ppi"),
                    "replaces_plate_id": None if previous is None else int(previous["id"]),
                    "note": note,
                },
                actor=released_by,
            )
            return _get_plate(conn, plate.id)

    def retire_plate(self, plate_id: int, *, retired_by: str, note: str = "") -> RoomPlate:
        """Trek een versie in (alleen een mens). Al ingetrokken: er verandert niets."""
        plate_id = _required_id(plate_id, "De kamerplaat")
        retired_by = _human(retired_by, "Wie de kamerplaat intrekt")
        note = _text(note, "De toelichting")
        with _database_refusals(), self._db.write() as conn:
            plate = _get_plate(conn, plate_id)
            if plate.status == "retired":
                return plate
            problem = transition_problem(
                MASTER_TRANSITIONS, MASTER_STATUSES, plate.status, "retired", "Een kamerplaat"
            )
            if problem:  # pragma: no cover - vanuit elke andere status kan intrekken altijd
                raise ValidationError(problem)
            conn.execute(
                "UPDATE room_plates SET status = 'retired', retired_by = ?, retired_at = ?, note = ? WHERE id = ?",
                (retired_by, utc_now(), note or plate.note, plate.id),
            )
            record_event(
                conn,
                project_id=None,
                action="room_plate.retired",
                subject_type="room_plate",
                subject_id=plate.id,
                details={"plate_key": plate.plate_key, "version_no": plate.version_no, "note": note},
                actor=retired_by,
            )
            return _get_plate(conn, plate.id)

    def get_plate(self, plate_id: int) -> RoomPlate:
        plate_id = _required_id(plate_id, "De kamerplaat")
        with self._db.read() as conn:
            return _get_plate(conn, plate_id)

    def plates(self, *, plate_key: str | None = None) -> list[RoomPlate]:
        """Alle versies van alle kamerplaten (of van één sleutel), op sleutel en versie."""
        if plate_key is not None:
            plate_key = _known_form(plate_key)
        with self._db.read() as conn:
            return _plates(conn, plate_key=plate_key)

    def released_plate(self, plate_key: str) -> RoomPlate | None:
        """De vrijgegeven versie van een kamerplaat, of ``None`` als er geen is."""
        plate_key = _known_form(plate_key)
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT * FROM room_plates WHERE plate_key = ? AND status = 'released'", (plate_key,)
            ).fetchone()
            return None if row is None else plate_from_row(row)

    def released_plates(self) -> dict[str, RoomPlate]:
        """Alle vrijgegeven kamerplaten, per sleutel en op volgorde van sleutel."""
        with self._db.read() as conn:
            rows = conn.execute("SELECT * FROM room_plates WHERE status = 'released' ORDER BY plate_key")
            return {row["plate_key"]: plate_from_row(row) for row in rows}

    def plate_bytes(self, plate: RoomPlate) -> bytes:
        """Het bestand van een kamerplaat, nagerekend: precies het bestand dat is vastgelegd, of een fout.

        ``plate`` moet een vastgelegde versie zijn zoals de database haar kent; een zelfgemaakte ``RoomPlate`` met een
        andere kamer of hash levert dus nooit een bestand op.
        """
        if not isinstance(plate, RoomPlate):
            raise ValidationError("Geef een kamerplaat zoals de bestandsopslag haar kent (RoomPlate).")
        plate_id = _required_id(plate.id, "De kamerplaat")
        with self._db.read() as conn:
            stored = _get_plate(conn, plate_id)
        if _identity(stored) != _identity(plate):
            raise ValidationError(
                f"Deze kamerplaat klopt niet met wat er is vastgelegd onder #{plate_id} "
                f"({stored.plate_key} versie {stored.version_no}). Er wordt geen bestand geleverd."
            )
        try:
            data = self._files.read(stored.sha256, stored.file_ext)
        except OSError:
            raise NotFoundError(
                f"Het bestand van kamerplaat {stored.plate_key} versie {stored.version_no} ontbreekt in de opslag. "
                "Importeer precies het oorspronkelijke bestand opnieuw."
            ) from None
        if sha256_bytes(data) != stored.sha256:
            raise ValidationError(
                f"Het bestand van kamerplaat {stored.plate_key} versie {stored.version_no} is beschadigd: het is niet "
                "meer het bestand dat is vastgelegd. Importeer precies het oorspronkelijke bestand opnieuw."
            )
        return data


# ----------------------------------------------------------------------------
# Rijen
# ----------------------------------------------------------------------------


def plate_from_row(row: sqlite3.Row) -> RoomPlate:
    return RoomPlate(
        id=row["id"],
        plate_key=row["plate_key"],
        room=row["room"],
        view=row["view"],
        light=row["light"],
        version_no=row["version_no"],
        sha256=row["sha256"],
        file_ext=row["file_ext"],
        mime_type=row["mime_type"],
        byte_size=row["byte_size"],
        width=row["width"],
        height=row["height"],
        original_filename=row["original_filename"],
        properties=json.loads(row["properties"]),
        source_note=row["source_note"],
        rights_note=row["rights_note"],
        status=row["status"],
        imported_by=row["imported_by"],
        imported_at=row["imported_at"],
        released_by=row["released_by"],
        released_at=row["released_at"],
        retired_by=row["retired_by"],
        retired_at=row["retired_at"],
        note=row["note"],
    )


def _get_plate(conn: sqlite3.Connection, plate_id: int) -> RoomPlate:
    row = conn.execute("SELECT * FROM room_plates WHERE id = ?", (plate_id,)).fetchone()
    return plate_from_row(require_row(row, f"Kamerplaat {plate_id}"))


def _plates(conn: sqlite3.Connection, *, plate_key: str | None) -> list[RoomPlate]:
    if plate_key is None:
        rows = conn.execute("SELECT * FROM room_plates ORDER BY plate_key, version_no")
    else:
        rows = conn.execute("SELECT * FROM room_plates WHERE plate_key = ? ORDER BY version_no", (plate_key,))
    return [plate_from_row(row) for row in rows]


def _identity(plate: RoomPlate) -> tuple:
    """Wat een versie van een kamerplaat vastlegt: welke kijkhoek, welke versie en welk bestand."""
    return (plate.plate_key, plate.room, plate.view, plate.light, plate.version_no, plate.sha256, plate.file_ext)


# ----------------------------------------------------------------------------
# Controles en maten
# ----------------------------------------------------------------------------


def _known_form(plate_key: str) -> str:
    return _key(plate_key, "De sleutel van de kamerplaat", "LIVING-ROOM-WHOLE-DAY")


def _import_key(room: str, view: str, light: str) -> str:
    """De sleutel van een plaat die iemand wil importeren: niet 'zonder kamer' en geen proefkamer."""
    key = room_plate_key(room, view, light)
    if room == _NO_ROOM:
        raise ValidationError(
            f"'{_NO_ROOM}' betekent dat een beeld geen kamer heeft. Zo'n beeld krijgt vanzelf effen papier als "
            "achtergrond; er hoort nooit een kamerplaat bij."
        )
    if key.startswith(MOCK_KEY_PREFIX):
        raise ValidationError(
            f"Een sleutel die met '{MOCK_KEY_PREFIX}' begint ({key}), is een proefkamer en kan nooit een kamerplaat "
            "zijn."
        )
    return key


def _check_plate_file(conn: sqlite3.Connection, plate_key: str, sha256: str) -> None:
    """Een nepbeeld gaat nooit door voor een kamerplaat, en één beeld heeft één betekenis."""
    _check_real_file(conn, sha256, "kamerplaat")
    master = conn.execute(
        "SELECT master_key, version_no FROM brand_masters WHERE sha256 = ? ORDER BY id LIMIT 1", (sha256,)
    ).fetchone()
    if master is not None:
        raise ValidationError(
            f"Precies dit bestand is al merkmaster {master['master_key']} (versie {master['version_no']}). Een "
            "merkmaster kan nooit ook een kamerplaat zijn."
        )
    other = conn.execute(
        "SELECT plate_key, version_no FROM room_plates WHERE sha256 = ? AND plate_key <> ? ORDER BY id LIMIT 1",
        (sha256, plate_key),
    ).fetchone()
    if other is not None:
        raise ValidationError(
            f"Precies dit bestand is al kamerplaat {other['plate_key']} (versie {other['version_no']}). Eén beeld kan "
            "geen twee kamerplaten zijn."
        )


def _plate_measures(width: int, height: int) -> dict:
    """De verhouding van de plaat (breedte gedeeld door hoogte) en hoe scherp ze wordt gedrukt."""
    return {
        "ratio": round(width / height, 4),
        "print_ppi": round(height * _MM_PER_INCH / _PRINT_HEIGHT_MM, 1),
    }


def _ratio_problem(plate: RoomPlate) -> str:
    """Leeg als de plaat 2 op 1 is; anders precies wat er niet klopt."""
    if _RATIO_MIN * plate.height <= 100 * plate.width <= _RATIO_MAX * plate.height:
        return ""
    narrowest = -(-_RATIO_MIN * plate.height // 100)  # naar boven afgerond
    widest = _RATIO_MAX * plate.height // 100
    return (
        f"Kamerplaat {plate.plate_key} versie {plate.version_no} is {plate.width} bij {plate.height} pixels. Een "
        "kamerplaat is 2 op 1: twee keer zo breed als hoog. "
        f"Bij {plate.height} pixels hoog hoort een breedte van {2 * plate.height} pixels ({narrowest} tot en met "
        f"{widest} mag). Snijd het beeld bij of maak het opnieuw, en importeer het als nieuwe versie."
    )
