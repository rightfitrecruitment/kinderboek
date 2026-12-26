"""Merkmasters en de referentiebeelden van een project.

**Merkmasters** (``brand_masters``) gelden voor alle boeken: een stijlmaster en een layoutmaster. Ze zijn
versies per sleutel. Alleen een mens importeert er een, geeft hem vrij of trekt hem in, altijd met naam; de
engine schrijft hier nooit (de database weigert een naam die met ``engine:`` begint). Per sleutel is hooguit
één versie vrijgegeven: een nieuwe vrijgave trekt de vorige in, in dezelfde transactie. Er zijn vier bekende
sleutels:

- VIS-S02 (stijl) en VIS-L02 (layout) gelden sinds Standaard V2. Het zijn de Noah-platen **zonder tekst**. De
  beeld-AI tekent nooit letters, want de code zet de tekst; een voorbeeld waar al letters in staan, lokt dat
  juist uit.
- VIS-S01 en VIS-L01 (spec 03 §4.3) horen bij de stijl van daarvoor. Ze blijven bekend, zodat de geschiedenis
  klopt. Een S02 of L02 wordt nooit als S01 of L01 uitgegeven, en andersom ook niet.

De vaste kamers van Standaard V2 staan apart: zie ``core/rooms.py``. Een kamerplaat volgt dezelfde regels als
een master en gebruikt daarom hulpfuncties van deze module.

Een vervangend beeld mag nooit doorgaan voor een merkmaster (opdracht, spec 03 deel 11 punt 1):

- een sleutel die met ``MOCK`` begint (een proefstand-in) kan nooit een merkmaster zijn;
- een bekende sleutel heeft een vaste rol (VIS-S01 en VIS-S02 stijl, VIS-L01 en VIS-L02 layout);
- een bestand dat in een project als nepbeeld bekend is (generator ``mock:...``, of het beeld van een
  nepreferentie) wordt geweigerd;
- één bestand is nooit twee merkmasters, en nooit ook een kamerplaat;
- ``master_bytes`` levert alleen precies het vastgelegde bestand (de hash wordt nagerekend).

**Projectreferenties** (``project_references``) zijn referentiebeelden van één project (personage,
locatie, object), met een sleutel, een rol en een versie. Een stijl- of layoutreferentie is in een project
altijd een herkenbare proefstand-in (``MOCK-...``, nep); een sleutel ``VIS-...`` kan daar niet. Een bestand
dat als nepbeeld bekend is (van een nepdienst, of al een proefstand-in), wordt nooit een echte referentie.
De status volgt ontwerp §3.5: 'voorlopig' zet alleen de engine (na een geslaagde controle), 'goedgekeurd'
alleen een mens. Een afgerond of gearchiveerd project ligt vast (A5).

**Het gezinsportret** is de projectreferentie met de vaste sleutel FAMILY-PORTRAIT (rol personage). Daarop ziet
de ouder hoe het gezin er in het hele boek uitziet; de ouder (in deze fase: de eigenaar) geeft dus het laatste
ja. Het portret blijft 'kandidaat' tot een mens het goed- of afkeurt. De engine zet het nooit op 'voorlopig' en
keurt het ook niet af: is het niet goed genoeg, dan maakt hij een nieuwe versie. Dat geldt ook voor een
proefportret (``is_mock=True``), en de database bewaakt het mee (migratie 0007).

Een afgekeurd referentiebestand (sha256) komt in dat project niet terug als referentie: niet onder dezelfde
sleutel, niet onder een andere sleutel en niet als kopie (een ander beeld met precies dezelfde bytes). Een
versie met dat bestand die er al stond, wordt niet meer voorlopig of goedgekeurd en telt niet meer mee in
``current_references``. Omdat een afkeuring zo voor het bestand geldt, keurt de engine een bestand dat een
mens in dit project als referentie heeft goedgekeurd nooit af: dat besluit is aan een mens.

De sleutel van een referentie of master heeft de vorm van een stapsleutel ``ref:<SLEUTEL>`` (ontwerp
§4.6): eerst een hoofdletter, dan hoofdletters, cijfers en '-', hooguit 64 tekens.
"""

from __future__ import annotations

import io
import json
import math
import re
import sqlite3
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from PIL import Image

from ._shared import (
    archive_choice,
    clean_text,
    record_event,
    record_file_repair,
    require_bool,
    require_editable,
    require_project,
    require_row,
)
from .canonical import canonical_json, sha256_bytes
from .db import Database, is_sqlite_integer, utc_now
from .errors import NotFoundError, ValidationError
from .filestore import FileStore, StoredFile, prepare_image
from .images import get_image, rejected_file_problem
from .taxonomy import (
    ENGINE_ACTOR_PREFIX,
    MASTER_ROLES,
    MASTER_STATUSES,
    MASTER_TRANSITIONS,
    MOCK_GENERATOR_PREFIX,
    PROMPT_REFERENCE_ROLES,
    REFERENCE_ROLES,
    REFERENCE_STATUSES,
    REFERENCE_TRANSITIONS,
    transition_problem,
)

#: De vorm van een sleutel (zoals ``ref_scope`` in ontwerp §4.6): eerst een hoofdletter, dan hoofdletters,
#: cijfers en '-', hooguit 64 tekens.
KEY_PATTERN = re.compile(r"[A-Z][A-Z0-9-]{0,63}")

#: De merkmasters van het merk en hun rol. S02 en L02 gelden sinds Standaard V2 (de Noah-platen zonder tekst);
#: S01 en L01 (spec 03 §4.3) blijven bekend als geschiedenis.
KNOWN_MASTER_ROLES: dict[str, str] = {
    "VIS-S01": "style_master",
    "VIS-L01": "layout_master",
    "VIS-S02": "style_master",
    "VIS-L02": "layout_master",
}

#: De vaste sleutel van het gezinsportret van een project (ontwerp §17.5). Alleen een mens beslist erover.
FAMILY_PORTRAIT_KEY = "FAMILY-PORTRAIT"

#: Een sleutel die hiermee begint, is een proefstand-in: nooit een merkmaster (database: ``NOT LIKE 'MOCK%'``).
MOCK_KEY_PREFIX = "MOCK"
#: Een stijl- of layoutreferentie in een project heeft een sleutel die hiermee begint.
MOCK_REFERENCE_PREFIX = "MOCK-"
#: Een sleutel die hiermee begint, hoort bij een merkmaster: nooit een projectreferentie.
MASTER_KEY_PREFIX = "VIS-"

#: Wie een overgang van een projectreferentie maakt (ontwerp §3.5).
_ENGINE, _HUMAN = "engine", "human"
REFERENCE_DECIDERS: dict[tuple[str, str], frozenset[str]] = {
    ("candidate", "provisional"): frozenset({_ENGINE}),
    ("candidate", "approved"): frozenset({_HUMAN}),
    ("candidate", "rejected"): frozenset({_ENGINE, _HUMAN}),
    ("provisional", "approved"): frozenset({_HUMAN}),
    ("provisional", "rejected"): frozenset({_ENGINE, _HUMAN}),  # de engine alleen met een reden
    ("approved", "rejected"): frozenset({_HUMAN}),
}

#: De volgorde van de rollen, zoals in een promptmanifest (``PROMPT_REFERENCE_ROLES``).
_ROLE_ORDER: dict[str, int] = {role.lower(): position for position, role in enumerate(PROMPT_REFERENCE_ROLES)}

_MAX_FILENAME = 255


@dataclass(frozen=True)
class BrandMaster:
    """Eén versie van een merkmaster."""

    id: int
    master_key: str
    role: str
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


@dataclass(frozen=True)
class ProjectReference:
    """Eén versie van een referentiebeeld van een project."""

    id: int
    project_id: int
    ref_key: str
    role: str
    version_no: int
    image_id: int
    entity_id: int | None
    status: str
    is_mock: bool
    usage_note: str
    decided_by: str
    decided_at: str | None
    decision_note: str
    is_archived: bool
    created_by: str
    created_at: str


class ReferenceService:
    def __init__(self, db: Database, files: FileStore) -> None:
        self._db = db
        self._files = files

    # ------------------------------------------------------------------ merkmasters

    def import_master(
        self,
        master_key: str,
        role: str,
        data: bytes,
        filename: str = "",
        *,
        source_note: str,
        imported_by: str,
        rights_note: str = "",
        note: str = "",
    ) -> BrandMaster:
        """Importeer een nieuwe versie van een merkmaster (status 'geïmporteerd'; vrijgeven is een aparte stap).

        Een mens wijst het bestand aan (``imported_by``, verplicht, nooit de engine) en zegt waar het
        vandaan komt (``source_note``, verplicht). Vastgelegd worden de hash, de pixelmaat en
        ``properties = {"color_mode", "has_icc", "dpi"?}``, gemeten met Pillow.

        Staat precies dit bestand al als (niet ingetrokken) versie van deze master, dan komt er geen
        nieuwe versie: dat is een vergissing (``ValidationError``), behalve als het opgeslagen bestand
        beschadigd was of ontbrak. Dan herstelt deze import het bestand (logregel ``file.repaired``) en
        komt de bestaande versie terug.
        """
        master_key = _master_key(master_key)
        _choice(role, MASTER_ROLES, "de rol van de master")
        known_role = KNOWN_MASTER_ROLES.get(master_key)
        if known_role is not None and role != known_role:
            raise ValidationError(
                f"Master {master_key} is de {MASTER_ROLES[known_role].lower()} van het merk; hij kan niet als "
                f"{MASTER_ROLES[role].lower()} worden geïmporteerd."
            )
        imported_by = _human(imported_by, "Wie de master importeert")
        source_note = _text(source_note, "De herkomst van het bestand", required=True)
        rights_note = _text(rights_note, "De rechten")
        note = _text(note, "De notitie")
        original_filename = _filename(filename)
        if not isinstance(data, bytes):
            raise ValidationError("Het bestand van de master moet uit bytes bestaan.")
        # Het bestand eerst controleren en meten (dat kan even duren), buiten de transactie.
        checked = prepare_image(data)
        properties = _measure_properties(data)

        with _database_refusals(), self._db.write() as conn:
            versions = _masters(conn, master_key=master_key)
            if versions and versions[-1].role != role:
                raise ValidationError(
                    f"Master {master_key} heeft de rol '{MASTER_ROLES[versions[-1].role]}'; een nieuwe versie "
                    "houdt dezelfde rol."
                )
            duplicate = next(
                (v for v in versions if v.sha256 == checked.sha256 and v.status != "retired"), None
            )
            if duplicate is None:
                # Alleen een nieuwe versie wordt getoetst: precies het bestand van een bestaande versie (een
                # herstel) maakt niets nieuws, ook niet als het beeld inmiddels als proefstand-in dient.
                _check_master_file(conn, master_key, checked.sha256)
            users_before = _file_users(conn, checked.sha256, checked.ext)
            # Pas nu het bestand: na dit punt kan de import niet meer op de invoer stuklopen.
            stored = self._files.put_image(checked)
            problem = stored.repaired_from or ("missing" if stored.is_new and any(users_before.values()) else "")
            if duplicate is not None:
                if not problem:
                    raise ValidationError(
                        f"Precies dit bestand is al versie {duplicate.version_no} van master {master_key} "
                        f"({MASTER_STATUSES[duplicate.status].lower()}). Er is niets veranderd."
                    )
                _record_repairs(
                    conn,
                    stored,
                    problem,
                    subject=("brand_master", duplicate.id),
                    users_before=users_before,
                    actor=imported_by,
                )
                return duplicate
            version_no = (versions[-1].version_no if versions else 0) + 1
            cursor = conn.execute(
                "INSERT INTO brand_masters"
                " (master_key, role, version_no, sha256, file_ext, mime_type, byte_size, width, height,"
                "  original_filename, properties, source_note, rights_note, imported_by, imported_at, note)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    master_key,
                    role,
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
            master_id = int(cursor.lastrowid)
            if problem:
                _record_repairs(
                    conn,
                    stored,
                    problem,
                    subject=("brand_master", master_id),
                    users_before=users_before,
                    actor=imported_by,
                )
            record_event(
                conn,
                project_id=None,
                action="master.imported",
                subject_type="brand_master",
                subject_id=master_id,
                details={
                    "master_key": master_key,
                    "role": role,
                    "version_no": version_no,
                    "sha256": stored.sha256,
                    "width": stored.width,
                    "height": stored.height,
                    "note": note,
                },
                actor=imported_by,
            )
            return _get_master(conn, master_id)

    def release_master(self, master_id: int, *, released_by: str, note: str = "") -> BrandMaster:
        """Geef een geïmporteerde versie vrij (alleen een mens). Een eerder vrijgegeven versie van dezelfde
        sleutel wordt in dezelfde transactie ingetrokken. Al vrijgegeven: er verandert niets.

        Alleen een master waarvan het bestand er nog precies is, kan worden vrijgegeven.
        """
        master_id = _required_id(master_id, "De master")
        released_by = _human(released_by, "Wie de master vrijgeeft")
        note = _text(note, "De toelichting")
        with _database_refusals(), self._db.write() as conn:
            master = _get_master(conn, master_id)
            if master.status == "released":
                return master
            problem = transition_problem(MASTER_TRANSITIONS, MASTER_STATUSES, master.status, "released", "Een master")
            if problem:
                raise ValidationError(problem)
            state = _file_state(self._files, master.sha256, master.file_ext)
            if state != "ok":
                raise ValidationError(
                    f"Het bestand van master {master.master_key} versie {master.version_no} "
                    f"{'ontbreekt' if state == 'missing' else 'is beschadigd'}. Importeer precies het "
                    "oorspronkelijke bestand opnieuw voordat je deze versie vrijgeeft."
                )
            now = utc_now()
            previous = conn.execute(
                "SELECT * FROM brand_masters WHERE master_key = ? AND status = 'released' AND id <> ?",
                (master.master_key, master.id),
            ).fetchone()
            if previous is not None:
                # Eerst de oude versie intrekken: de database staat nooit twee vrijgegeven versies toe.
                conn.execute(
                    "UPDATE brand_masters SET status = 'retired', retired_by = ?, retired_at = ? WHERE id = ?",
                    (released_by, now, previous["id"]),
                )
                record_event(
                    conn,
                    project_id=None,
                    action="master.retired",
                    subject_type="brand_master",
                    subject_id=int(previous["id"]),
                    details={
                        "master_key": master.master_key,
                        "version_no": int(previous["version_no"]),
                        "replaced_by_master_id": master.id,
                        "note": f"Vervangen door versie {master.version_no}.",
                    },
                    actor=released_by,
                )
            conn.execute(
                "UPDATE brand_masters SET status = 'released', released_by = ?, released_at = ?, note = ? WHERE id = ?",
                (released_by, now, note or master.note, master.id),
            )
            record_event(
                conn,
                project_id=None,
                action="master.released",
                subject_type="brand_master",
                subject_id=master.id,
                details={
                    "master_key": master.master_key,
                    "version_no": master.version_no,
                    "sha256": master.sha256,
                    "replaces_master_id": None if previous is None else int(previous["id"]),
                    "note": note,
                },
                actor=released_by,
            )
            return _get_master(conn, master.id)

    def retire_master(self, master_id: int, *, retired_by: str, note: str = "") -> BrandMaster:
        """Trek een versie in (alleen een mens). Al ingetrokken: er verandert niets."""
        master_id = _required_id(master_id, "De master")
        retired_by = _human(retired_by, "Wie de master intrekt")
        note = _text(note, "De toelichting")
        with _database_refusals(), self._db.write() as conn:
            master = _get_master(conn, master_id)
            if master.status == "retired":
                return master
            problem = transition_problem(MASTER_TRANSITIONS, MASTER_STATUSES, master.status, "retired", "Een master")
            if problem:  # pragma: no cover - vanuit elke andere status kan intrekken altijd
                raise ValidationError(problem)
            conn.execute(
                "UPDATE brand_masters SET status = 'retired', retired_by = ?, retired_at = ?, note = ? WHERE id = ?",
                (retired_by, utc_now(), note or master.note, master.id),
            )
            record_event(
                conn,
                project_id=None,
                action="master.retired",
                subject_type="brand_master",
                subject_id=master.id,
                details={"master_key": master.master_key, "version_no": master.version_no, "note": note},
                actor=retired_by,
            )
            return _get_master(conn, master.id)

    def get_master(self, master_id: int) -> BrandMaster:
        master_id = _required_id(master_id, "De master")
        with self._db.read() as conn:
            return _get_master(conn, master_id)

    def masters(self, *, master_key: str | None = None) -> list[BrandMaster]:
        """Alle versies van alle masters (of van één sleutel), op sleutel en versie."""
        if master_key is not None:
            master_key = _key(master_key, "De sleutel van de master")
        with self._db.read() as conn:
            return _masters(conn, master_key=master_key)

    def released_master(self, master_key: str) -> BrandMaster | None:
        """De vrijgegeven versie van een master, of ``None`` als er geen is."""
        master_key = _key(master_key, "De sleutel van de master")
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT * FROM brand_masters WHERE master_key = ? AND status = 'released'", (master_key,)
            ).fetchone()
            return None if row is None else master_from_row(row)

    def master_bytes(self, master: BrandMaster) -> bytes:
        """Het bestand van een master, nagerekend: precies het bestand dat is vastgelegd, of een fout.

        ``master`` moet een vastgelegde versie zijn zoals de database hem kent (sleutel, versie, hash);
        een zelfgemaakte ``BrandMaster`` met een andere hash levert dus nooit een bestand op.
        """
        if not isinstance(master, BrandMaster):
            raise ValidationError("Geef een master zoals de bestandsopslag hem kent (BrandMaster).")
        with self._db.read() as conn:
            stored = _get_master(conn, master.id)
        if (stored.master_key, stored.version_no, stored.sha256, stored.file_ext) != (
            master.master_key,
            master.version_no,
            master.sha256,
            master.file_ext,
        ):
            raise ValidationError(
                f"Deze master klopt niet met wat er is vastgelegd onder #{master.id} "
                f"({stored.master_key} versie {stored.version_no}). Er wordt geen bestand geleverd."
            )
        try:
            data = self._files.read(stored.sha256, stored.file_ext)
        except OSError:
            raise NotFoundError(
                f"Het bestand van master {stored.master_key} versie {stored.version_no} ontbreekt in de opslag. "
                "Importeer precies het oorspronkelijke bestand opnieuw."
            ) from None
        if sha256_bytes(data) != stored.sha256:
            raise ValidationError(
                f"Het bestand van master {stored.master_key} versie {stored.version_no} is beschadigd: het is niet "
                "meer het bestand dat is vastgelegd. Importeer precies het oorspronkelijke bestand opnieuw."
            )
        return data

    # ------------------------------------------------------------- projectreferenties

    def add_reference(
        self,
        project_id: int,
        ref_key: str,
        role: str,
        image_id: int,
        *,
        is_mock: bool,
        entity_id: int | None = None,
        usage_note: str = "",
        actor: str = "",
    ) -> ProjectReference:
        """Voeg een nieuwe versie van een referentie van een project toe (status 'kandidaat').

        ``image_id`` is een referentiebeeld van hetzelfde project (``images.kind = 'reference'``, niet
        gearchiveerd, niet het bestand van een afgekeurd beeld of van een afgekeurde referentie van dit
        project, onder welke sleutel ook). Een bestand dat als nepbeeld bekend is, wordt alleen een
        nepreferentie (``is_mock=True``). Is dit beeld al de nieuwste versie van deze sleutel met precies
        dezelfde gegevens, dan komt er geen nieuwe versie: de bestaande komt terug. Het gezinsportret
        (``FAMILY_PORTRAIT_KEY``) heeft altijd de rol 'personage'.
        """
        project_id = _required_id(project_id, "Het project")
        ref_key = _reference_key(ref_key)
        _choice(role, REFERENCE_ROLES, "de rol van de referentie")
        is_mock = require_bool(is_mock, "Of de referentie nep is (is_mock)")
        if role in MASTER_ROLES and not (is_mock and ref_key.startswith(MOCK_REFERENCE_PREFIX)):
            raise ValidationError(
                "Een stijl- of layoutreferentie in een project is altijd een herkenbare proefstand-in: een sleutel "
                f"die met '{MOCK_REFERENCE_PREFIX}' begint en is_mock=True. De echte merkmaster staat alleen bij de "
                "merkmasters."
            )
        if ref_key.startswith(MOCK_REFERENCE_PREFIX) and not is_mock:
            raise ValidationError(
                f"Een sleutel die met '{MOCK_REFERENCE_PREFIX}' begint, is een proefstand-in: is_mock=True."
            )
        if ref_key == FAMILY_PORTRAIT_KEY and role != "character":
            raise ValidationError(
                f"Referentie {FAMILY_PORTRAIT_KEY} is het gezinsportret; de rol daarvan is altijd "
                f"'{REFERENCE_ROLES['character']}', niet '{REFERENCE_ROLES[role]}'."
            )
        entity_id = _optional_id(entity_id, "Het Story Bible-onderdeel")
        if role in MASTER_ROLES and entity_id is not None:
            raise ValidationError("Een stijl- of layoutreferentie hoort niet bij een Story Bible-onderdeel.")
        image_id = _required_id(image_id, "Het beeld")
        usage_note = _text(usage_note, "De gebruiksnotitie")
        actor = _text(actor, "Wie de referentie toevoegt")

        with _database_refusals(), self._db.write() as conn:
            require_editable(conn, project_id)
            image = get_image(conn, image_id)
            if image.project_id != project_id:
                raise ValidationError("Het beeld hoort bij een ander project.")
            if image.kind != "reference":
                raise ValidationError(
                    "Een referentie is altijd een referentiebeeld (geïmporteerd als referentie), "
                    "geen gegenereerde illustratie."
                )
            if image.is_archived:
                raise ValidationError("Een gearchiveerd beeld kan geen referentie worden. Zet het eerst terug.")
            if image.generator.lower().startswith(MOCK_GENERATOR_PREFIX) and not is_mock:
                raise ValidationError(
                    "Dit beeld is door een nepdienst gemaakt; een referentie ervan is altijd nep (is_mock=True)."
                )
            if not is_mock and (_mock_image(conn, image.sha256) or _stand_in(conn, image.sha256)):
                # Dezelfde bytes, opnieuw geïmporteerd zonder generator, blijven een nepbeeld.
                raise ValidationError(
                    "Precies dit bestand is als nepbeeld bekend (gemaakt door een nepdienst of al gebruikt als "
                    "proefstand-in); een referentie ervan is altijd nep (is_mock=True)."
                )
            problem = rejected_file_problem(
                conn, project_id, image.sha256, image_id=image.id, use="als referentie dienen"
            )
            if problem:
                raise ValidationError(problem)
            refused = _rejected_file(conn, project_id, image.sha256)
            if refused is not None:
                raise ValidationError(
                    f"Precies dit bestand is in dit project als referentie {refused['ref_key']} afgekeurd (versie "
                    f"{refused['version_no']}); het komt niet terug als referentie, ook niet onder een andere "
                    "sleutel of als kopie. Gebruik een ander beeld."
                )
            if entity_id is not None:
                _check_entity(conn, project_id, entity_id, role)

            versions = _references(conn, project_id, ref_key=ref_key, include_archived=True)
            if versions and versions[-1].role != role:
                raise ValidationError(
                    f"Referentie {ref_key} heeft de rol '{REFERENCE_ROLES[versions[-1].role]}'; een nieuwe versie "
                    "houdt dezelfde rol."
                )
            if versions and versions[-1].image_id == image_id:
                latest = versions[-1]
                same = (latest.entity_id, latest.is_mock, latest.usage_note, latest.is_archived) == (
                    entity_id,
                    is_mock,
                    usage_note,
                    False,
                )
                if same:
                    return latest
                raise ValidationError(
                    f"Dit beeld is al versie {latest.version_no} van referentie {ref_key}. Een nieuwe versie heeft "
                    "een ander beeld nodig; status en archiveren wijzig je op de bestaande versie."
                )
            version_no = (versions[-1].version_no if versions else 0) + 1
            cursor = conn.execute(
                "INSERT INTO project_references"
                " (project_id, ref_key, role, version_no, image_id, entity_id, is_mock, usage_note, created_by,"
                "  created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    project_id,
                    ref_key,
                    role,
                    version_no,
                    image_id,
                    entity_id,
                    int(is_mock),
                    usage_note,
                    actor,
                    utc_now(),
                ),
            )
            reference_id = int(cursor.lastrowid)
            record_event(
                conn,
                project_id=project_id,
                action="reference.added",
                subject_type="reference",
                subject_id=reference_id,
                details={
                    "ref_key": ref_key,
                    "role": role,
                    "version_no": version_no,
                    "image_id": image_id,
                    "entity_id": entity_id,
                    "is_mock": is_mock,
                },
                actor=actor,
            )
            return _get_reference(conn, reference_id)

    def set_reference_status(
        self, reference_id: int, status: str, *, decided_by: str, note: str = ""
    ) -> ProjectReference:
        """Leg een besluit over een referentie vast, in een eigen transactie (zie ``set_reference_status_in``)."""
        with _database_refusals(), self._db.write() as conn:
            return set_reference_status_in(conn, reference_id, status, decided_by=decided_by, note=note)

    def set_reference_archived(self, reference_id: int, archived: bool, *, actor: str = "") -> ProjectReference:
        """Archiveer een versie van een referentie (``True``) of zet haar terug (``False``)."""
        reference_id = _required_id(reference_id, "De referentie")
        archived = archive_choice(archived)
        actor = _text(actor, "Wie archiveert")
        with _database_refusals(), self._db.write() as conn:
            reference = _get_reference(conn, reference_id)
            require_editable(conn, reference.project_id)
            if reference.is_archived == archived:
                return reference
            conn.execute("UPDATE project_references SET is_archived = ? WHERE id = ?", (int(archived), reference.id))
            record_event(
                conn,
                project_id=reference.project_id,
                # Zoals bij de andere onderdelen: "...archived" en "...unarchived" (ontwerp §4.3 noemt alleen
                # de eerste).
                action="reference.archived" if archived else "reference.unarchived",
                subject_type="reference",
                subject_id=reference.id,
                details={"ref_key": reference.ref_key, "version_no": reference.version_no, "archived": archived},
                actor=actor,
            )
            return _get_reference(conn, reference.id)

    def get_reference(self, reference_id: int) -> ProjectReference:
        reference_id = _required_id(reference_id, "De referentie")
        with self._db.read() as conn:
            return _get_reference(conn, reference_id)

    def references(
        self,
        project_id: int,
        *,
        role: str | None = None,
        status: str | None = None,
        include_archived: bool = False,
    ) -> list[ProjectReference]:
        """De referenties van een project: op rol (volgorde van een promptmanifest), sleutel en versie."""
        project_id = _required_id(project_id, "Het project")
        if role is not None:
            _choice(role, REFERENCE_ROLES, "de rol van de referentie")
        if status is not None:
            _choice(status, REFERENCE_STATUSES, "de status van de referentie")
        include_archived = require_bool(include_archived, "Ook gearchiveerde referenties tonen")
        with self._db.read() as conn:
            require_project(conn, project_id)
            found = _references(conn, project_id, include_archived=include_archived)
        return [ref for ref in found if (role is None or ref.role == role) and (status is None or ref.status == status)]

    def current_references(self, project_id: int) -> dict[str, ProjectReference]:
        """Per sleutel de geldende versie: de hoogste versie die niet gearchiveerd en niet afgekeurd is, en
        waarvan het bestand in dit project nergens als referentie is afgekeurd.

        Een sleutel zonder zo'n versie ontbreekt. De volgorde is die van ``references`` (rol, dan sleutel).
        """
        project_id = _required_id(project_id, "Het project")
        with self._db.read() as conn:
            require_project(conn, project_id)
            found = _references(conn, project_id, include_archived=False)
            file_of = {
                int(row["id"]): row["sha256"]
                for row in conn.execute(
                    "SELECT i.id, i.sha256 FROM images AS i JOIN project_references AS r ON r.image_id = i.id"
                    " WHERE r.project_id = ?",
                    (project_id,),
                )
            }
            rejected_files = {
                row[0]
                for row in conn.execute(
                    "SELECT DISTINCT i.sha256 FROM project_references AS r JOIN images AS i ON i.id = r.image_id"
                    " WHERE r.project_id = ? AND r.status = 'rejected'",
                    (project_id,),
                )
            }
        current: dict[str, ProjectReference] = {}
        for reference in found:  # oplopend per sleutel: de laatste die telt, wint
            if reference.status != "rejected" and file_of[reference.image_id] not in rejected_files:
                current[reference.ref_key] = reference
        return {ref.ref_key: ref for ref in sorted(current.values(), key=_reference_order)}


# ----------------------------------------------------------------------------
# Een besluit over een referentie, binnen een lopende transactie
# ----------------------------------------------------------------------------


def set_reference_status_in(
    conn: sqlite3.Connection, reference_id: int, status: str, *, decided_by: str, note: str = ""
) -> ProjectReference:
    """Leg een besluit over een referentie vast, binnen de transactie van de aanroeper (ontwerp §3.5 en §4.12).

    Voor wie het besluit en iets anders in één transactie vastlegt: het ja of nee op het gezinsportret samen met
    de status van de productie (ronde 5). ``ReferenceService.set_reference_status`` is deze functie in een eigen
    transactie. Wordt de transactie teruggedraaid, dan zijn het besluit én de logregel weg. Wat de database weigert,
    is ook hier een ``ValidationError``.

    'Voorlopig' zet alleen de engine (``decided_by`` begint met ``engine:``), na een geslaagde controle;
    'goedgekeurd' alleen een mens. Een goedgekeurde referentie afkeuren kan alleen een mens; een voorlopige
    afkeuren mag de engine alleen met een reden (``note``). Is precies het bestand van deze versie in dit project
    als referentie afgekeurd (onder een andere sleutel of versie), dan kan ze alleen nog worden afgekeurd. Heeft
    een mens precies dat bestand in dit project als referentie goedgekeurd, dan keurt alleen een mens het af (een
    afkeuring geldt voor het bestand). Dezelfde status nog eens: er verandert niets.

    Over het gezinsportret (``FAMILY_PORTRAIT_KEY``) beslist alleen een mens: het wordt nooit 'voorlopig', en de
    engine keurt het niet goed en niet af. Ook niet langs een omweg: een andere referentie met precies hetzelfde
    bestand keurt de engine dan evenmin af.
    """
    reference_id = _required_id(reference_id, "De referentie")
    _choice(status, REFERENCE_STATUSES, "de status van de referentie")
    decided_by = _text(decided_by, "Wie besluit", required=True)
    note = _text(note, "De toelichting")
    decider = _ENGINE if _is_engine(decided_by) else _HUMAN
    reference = _get_reference(conn, reference_id)
    require_editable(conn, reference.project_id)
    if reference.ref_key == FAMILY_PORTRAIT_KEY:
        problem = _family_portrait_problem(status, decider)
        if problem:
            raise ValidationError(problem)
    if reference.status == status:
        return reference
    problem = transition_problem(REFERENCE_TRANSITIONS, REFERENCE_STATUSES, reference.status, status, "Een referentie")
    if problem:
        raise ValidationError(problem)
    problem = _decider_problem(reference.status, status, decider, note)
    if problem:
        raise ValidationError(problem)
    sha256 = get_image(conn, reference.image_id).sha256
    if status != "rejected":
        refused = _rejected_file(conn, reference.project_id, sha256)
        if refused is not None:
            raise ValidationError(
                f"Precies het bestand van deze referentie is in dit project als referentie "
                f"{refused['ref_key']} afgekeurd (versie {refused['version_no']}); het wordt niet meer "
                f"'{REFERENCE_STATUSES[status].lower()}'. Keur deze versie af of gebruik een ander beeld."
            )
    elif decider == _ENGINE:
        # Een afkeuring geldt voor het bestand (zie ``current_references``): de engine zou zo een
        # goedkeuring door een mens ongedaan maken, en dat kan alleen een mens.
        approved = _approved_file(conn, reference.project_id, sha256)
        if approved is not None:
            raise ValidationError(
                f"Precies het bestand van deze referentie is in dit project als referentie "
                f"{approved['ref_key']} goedgekeurd (versie {approved['version_no']}); afkeuren zou die "
                "goedkeuring ongedaan maken. Dat besluit is aan een mens."
            )
        # Om dezelfde reden: het gezinsportret zou zo toch door de engine zijn afgekeurd.
        portrait = _portrait_file(conn, reference.project_id, sha256)
        if portrait is not None:
            raise ValidationError(
                f"Precies het bestand van deze referentie is in dit project het gezinsportret (versie "
                f"{portrait['version_no']}); afkeuren zou ook dat portret afkeuren. Dat besluit is aan een mens."
            )
    with _database_refusals():
        conn.execute(
            "UPDATE project_references SET status = ?, decided_by = ?, decided_at = ?, decision_note = ? WHERE id = ?",
            (status, decided_by, utc_now(), note, reference.id),
        )
        record_event(
            conn,
            project_id=reference.project_id,
            action="reference.status_changed",
            subject_type="reference",
            subject_id=reference.id,
            details={
                "ref_key": reference.ref_key,
                "version_no": reference.version_no,
                "old": reference.status,
                "new": status,
                "note": note,
            },
            actor=decided_by,
        )
    return _get_reference(conn, reference.id)


# ----------------------------------------------------------------------------
# Rijen
# ----------------------------------------------------------------------------


def master_from_row(row: sqlite3.Row) -> BrandMaster:
    return BrandMaster(
        id=row["id"],
        master_key=row["master_key"],
        role=row["role"],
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


def reference_from_row(row: sqlite3.Row) -> ProjectReference:
    return ProjectReference(
        id=row["id"],
        project_id=row["project_id"],
        ref_key=row["ref_key"],
        role=row["role"],
        version_no=row["version_no"],
        image_id=row["image_id"],
        entity_id=row["entity_id"],
        status=row["status"],
        is_mock=bool(row["is_mock"]),
        usage_note=row["usage_note"],
        decided_by=row["decided_by"],
        decided_at=row["decided_at"],
        decision_note=row["decision_note"],
        is_archived=bool(row["is_archived"]),
        created_by=row["created_by"],
        created_at=row["created_at"],
    )


def _get_master(conn: sqlite3.Connection, master_id: int) -> BrandMaster:
    row = conn.execute("SELECT * FROM brand_masters WHERE id = ?", (master_id,)).fetchone()
    return master_from_row(require_row(row, f"Master {master_id}"))


def _masters(conn: sqlite3.Connection, *, master_key: str | None) -> list[BrandMaster]:
    if master_key is None:
        rows = conn.execute("SELECT * FROM brand_masters ORDER BY master_key, version_no")
    else:
        rows = conn.execute("SELECT * FROM brand_masters WHERE master_key = ? ORDER BY version_no", (master_key,))
    return [master_from_row(row) for row in rows]


def _get_reference(conn: sqlite3.Connection, reference_id: int) -> ProjectReference:
    row = conn.execute("SELECT * FROM project_references WHERE id = ?", (reference_id,)).fetchone()
    return reference_from_row(require_row(row, f"Referentie {reference_id}"))


def _references(
    conn: sqlite3.Connection, project_id: int, *, ref_key: str | None = None, include_archived: bool
) -> list[ProjectReference]:
    query = "SELECT * FROM project_references WHERE project_id = ?"
    params: list[object] = [project_id]
    if ref_key is not None:
        query += " AND ref_key = ?"
        params.append(ref_key)
    if not include_archived:
        query += " AND is_archived = 0"
    rows = conn.execute(query + " ORDER BY ref_key, version_no", params)
    return sorted((reference_from_row(row) for row in rows), key=_reference_order)


def _reference_order(reference: ProjectReference) -> tuple[int, str, int]:
    return (_ROLE_ORDER.get(reference.role, len(_ROLE_ORDER)), reference.ref_key, reference.version_no)


# ----------------------------------------------------------------------------
# Controles (een deel daarvan gebruikt core/rooms.py ook: een kamerplaat volgt de regels van een master)
# ----------------------------------------------------------------------------


@contextmanager
def _database_refusals() -> Iterator[None]:
    """Een weigering van de database (CHECK of trigger) als nette ``ValidationError``.

    De controles van deze module vangen wat de database weigert al eerder af, met een eigen melding.
    Weigert de database toch, dan is de transactie al teruggedraaid: er is niets opgeslagen.
    """
    try:
        yield
    except sqlite3.IntegrityError as exc:
        raise ValidationError(f"De database weigert dit: {exc}. Er is niets opgeslagen.") from exc


def _storable(text: str) -> bool:
    """Kan deze tekst precies zo worden opgeslagen? Nee bij een NUL-teken of een half teken (los surrogaat)."""
    if "\x00" in text:
        return False
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _choice(value: Any, choices: dict[str, str], what: str) -> str:
    """Zoals ``taxonomy.require_choice``, maar ook iets wat geen tekst is (een lijst, ``None``) is een nette fout."""
    if not isinstance(value, str) or value not in choices:
        raise ValidationError(f"Ongeldige waarde voor {what}: {_shown(value)}.")
    return value


def _shown(value: Any, limit: int = 80) -> str:
    """Een ongeldige waarde voor in een melding: kort, en nooit een technische fout (een getal met duizenden
    cijfers of lijsten die heel diep in elkaar zitten, kan Python niet als tekst schrijven)."""
    try:
        text = repr(value)
    except (ValueError, RecursionError):
        return f"iets van de soort {type(value).__name__}"
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _text(value: Any, what: str, *, required: bool = False) -> str:
    """Vrije tekst: ``None`` is leeg, anders alleen tekst; zonder witruimte aan begin en eind.

    Verplicht (``required``) betekent: met minstens één teken dat je kunt zien.
    """
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValidationError(f"{what} moet tekst zijn.")
    text = clean_text(value)
    if not _storable(text):
        raise ValidationError(f"{what} bevat een teken dat niet kan worden opgeslagen. Er is niets opgeslagen.")
    if required and not _visible(text):
        raise ValidationError(f"{what} mag niet leeg zijn{': er staan alleen onzichtbare tekens in' if text else ''}.")
    return text


def _visible(text: str) -> str:
    """De tekst zonder spaties, onzichtbare tekens en losse accenten: letters, cijfers, leestekens en symbolen."""
    return "".join(char for char in text if unicodedata.category(char)[0] in "LNPS")


def _is_engine(name: str) -> bool:
    """Is dit de engine? De database vergelijkt met ``LIKE 'engine:%'``: zonder onderscheid tussen hoofd- en
    kleine letters. Hier tellen ook onzichtbare tekens niet mee: wie eruitziet als de engine, is geen mens."""
    return _visible(name).lower().startswith(ENGINE_ACTOR_PREFIX)


def _human(value: Any, what: str) -> str:
    """Een naam van een mens: verplicht, en nooit de engine."""
    name = _text(value, what, required=True)
    if _is_engine(name):
        raise ValidationError(f"{what} moet een mens zijn, met naam; de engine ({name}) mag dit niet.")
    return name


def _filename(value: Any) -> str:
    # Alleen de naam bewaren, nooit een pad van de computer van de gebruiker (zoals bij beelden).
    return _text(value, "De bestandsnaam").replace("\\", "/").rsplit("/", 1)[-1][:_MAX_FILENAME]


def _key(value: Any, what: str, example: str = "VIS-S02 of CHILD-MAIN") -> str:
    if not isinstance(value, str) or not KEY_PATTERN.fullmatch(value):
        raise ValidationError(
            f"{what} {_shown(value)} heeft niet de vorm van een sleutel: eerst een hoofdletter, dan hoofdletters, "
            f"cijfers en '-', hooguit 64 tekens (bijvoorbeeld {example})."
        )
    return value


def _master_key(value: Any) -> str:
    key = _key(value, "De sleutel van de master")
    if key.upper().startswith(MOCK_KEY_PREFIX):
        raise ValidationError(
            f"Een sleutel die met '{MOCK_KEY_PREFIX}' begint ({key}), is een proefstand-in en kan nooit een "
            "merkmaster zijn."
        )
    return key


def _reference_key(value: Any) -> str:
    key = _key(value, "De sleutel van de referentie")
    if key.upper().startswith(MASTER_KEY_PREFIX):
        raise ValidationError(
            f"Een sleutel die met '{MASTER_KEY_PREFIX}' begint ({key}), hoort bij een merkmaster. Een referentie "
            "van een project kan nooit voor een merkmaster doorgaan; gebruik een duidelijk ander nummer."
        )
    return key


def _required_id(value: Any, what: str) -> int:
    """Een nummer (id): een geheel getal, geen ``True``/``False`` en geen tekst. Een getal dat SQLite niet
    kan bewaren, bestaat nergens (``NotFoundError``, in plaats van een ruwe ``OverflowError``)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{what} moet een nummer (id) zijn.")
    if not is_sqlite_integer(value):  # het nummer niet noemen: het kan duizenden cijfers lang zijn
        raise NotFoundError(f"{what} met dit nummer bestaat niet.")
    return value


def _optional_id(value: Any, what: str) -> int | None:
    return None if value is None else _required_id(value, what)


def _check_entity(conn: sqlite3.Connection, project_id: int, entity_id: int, role: str) -> None:
    row = conn.execute("SELECT project_id, kind, is_archived FROM bible_entities WHERE id = ?", (entity_id,)).fetchone()
    if row is None:
        raise ValidationError(f"Story Bible-onderdeel {entity_id} bestaat niet.")
    if row["project_id"] != project_id:
        raise ValidationError("Het gekozen Story Bible-onderdeel hoort bij een ander project.")
    if row["is_archived"]:
        raise ValidationError("Het gekozen Story Bible-onderdeel is gearchiveerd. Zet het eerst terug.")
    if row["kind"] != role:
        raise ValidationError(
            f"Een referentie met de rol '{REFERENCE_ROLES[role]}' hoort bij een onderdeel van die soort, "
            f"niet bij een onderdeel van de soort {row['kind']!r}."
        )


def _decider_problem(old: str, new: str, decider: str, note: str) -> str:
    """Leeg als deze beslisser (engine of mens) deze overgang mag maken (ontwerp §3.5); anders de reden."""
    allowed = REFERENCE_DECIDERS.get((old, new), frozenset())
    if decider not in allowed:
        if new == "approved":
            return "Alleen een mens kan een referentie goedkeuren; de engine nooit."
        if new == "provisional":
            return (
                "'Voorlopig' zet alleen de engine, na een geslaagde controle. Een mens keurt een referentie "
                "goed of af."
            )
        return "Een goedgekeurde referentie kan alleen een mens afkeuren."
    if decider == _ENGINE and (old, new) == ("provisional", "rejected") and not note:
        return "De engine keurt een voorlopige referentie alleen af met een reden (toelichting)."
    return ""


def _family_portrait_problem(status: str, decider: str) -> str:
    """Leeg als dit besluit over het gezinsportret mag; anders de reden (ontwerp §17.5)."""
    if status == "provisional":
        return (
            "Het gezinsportret wordt nooit 'voorlopig'. De ouder (in deze fase: de eigenaar) geeft het laatste ja: "
            "het blijft kandidaat tot een mens het goedkeurt of afkeurt."
        )
    if decider == _ENGINE:
        return (
            "Over het gezinsportret beslist alleen een mens: de engine keurt het niet goed en niet af. Is het niet "
            "goed genoeg, dan maakt de engine een nieuwe versie."
        )
    return ""


def _check_real_file(conn: sqlite3.Connection, sha256: str, what: str) -> None:
    """Een nepbeeld gaat nooit door voor het echte beeld (``what``: "merkmaster" of "kamerplaat")."""
    mock = _mock_image(conn, sha256)
    if mock is not None:
        raise ValidationError(
            f"Precies dit bestand is een nepbeeld (afbeelding #{mock['id']} van project {mock['project_id']} is "
            f"door een nepdienst gemaakt). Een nepbeeld kan nooit een {what} zijn."
        )
    stand_in = _stand_in(conn, sha256)
    if stand_in is not None:
        raise ValidationError(
            f"Precies dit bestand is de proefstand-in {stand_in['ref_key']} van project {stand_in['project_id']} "
            f"(een nepreferentie). Een proefstand-in kan nooit een {what} zijn."
        )


def _check_master_file(conn: sqlite3.Connection, master_key: str, sha256: str) -> None:
    """Een vervangend of nagemaakt beeld gaat nooit door voor een merkmaster, en één beeld heeft één betekenis."""
    _check_real_file(conn, sha256, "merkmaster")
    plate = conn.execute(
        "SELECT plate_key, version_no FROM room_plates WHERE sha256 = ? ORDER BY id LIMIT 1", (sha256,)
    ).fetchone()
    if plate is not None:
        raise ValidationError(
            f"Precies dit bestand is al kamerplaat {plate['plate_key']} (versie {plate['version_no']}). Een "
            "kamerplaat kan nooit ook een merkmaster zijn."
        )
    other = conn.execute(
        "SELECT master_key, version_no FROM brand_masters WHERE sha256 = ? AND master_key <> ? ORDER BY id LIMIT 1",
        (sha256, master_key),
    ).fetchone()
    if other is not None:
        raise ValidationError(
            f"Precies dit bestand is al master {other['master_key']} (versie {other['version_no']}). Eén beeld kan "
            "geen twee merkmasters zijn."
        )


def _mock_image(conn: sqlite3.Connection, sha256: str) -> sqlite3.Row | None:
    """Een beeld (in welk project ook) met precies dit bestand dat een nepdienst maakte (``mock:...``)."""
    return conn.execute(
        "SELECT id, project_id FROM images WHERE sha256 = ? AND lower(generator) LIKE ? ORDER BY id LIMIT 1",
        (sha256, MOCK_GENERATOR_PREFIX + "%"),
    ).fetchone()


def _stand_in(conn: sqlite3.Connection, sha256: str) -> sqlite3.Row | None:
    """Een nepreferentie (proefstand-in, in welk project ook) met precies dit bestand."""
    return conn.execute(
        "SELECT r.ref_key, r.project_id FROM project_references AS r JOIN images AS i ON i.id = r.image_id"
        " WHERE i.sha256 = ? AND r.is_mock = 1 ORDER BY r.id LIMIT 1",
        (sha256,),
    ).fetchone()


def _rejected_file(conn: sqlite3.Connection, project_id: int, sha256: str) -> sqlite3.Row | None:
    """De eerste afgekeurde referentie van dit project met precies dit bestand (``ref_key``, ``version_no``).

    Ook een gearchiveerde afkeuring telt: archiveren verbergt een versie, het besluit blijft staan. Een
    afgekeurde referentie komt niet terug (``REFERENCE_TRANSITIONS``), en haar bestand dus ook niet.
    """
    return conn.execute(
        "SELECT r.ref_key, r.version_no FROM project_references AS r JOIN images AS i ON i.id = r.image_id"
        " WHERE r.project_id = ? AND r.status = 'rejected' AND i.sha256 = ? ORDER BY r.id LIMIT 1",
        (project_id, sha256),
    ).fetchone()


def _approved_file(conn: sqlite3.Connection, project_id: int, sha256: str) -> sqlite3.Row | None:
    """De eerste goedgekeurde referentie van dit project met precies dit bestand (``ref_key``, ``version_no``).

    Ook een gearchiveerde goedkeuring telt: wordt die versie teruggezet, dan geldt het besluit van de mens weer.
    """
    return conn.execute(
        "SELECT r.ref_key, r.version_no FROM project_references AS r JOIN images AS i ON i.id = r.image_id"
        " WHERE r.project_id = ? AND r.status = 'approved' AND i.sha256 = ? ORDER BY r.id LIMIT 1",
        (project_id, sha256),
    ).fetchone()


def _portrait_file(conn: sqlite3.Connection, project_id: int, sha256: str) -> sqlite3.Row | None:
    """Het gezinsportret van dit project met precies dit bestand (``version_no``), als dat niet is afgekeurd.

    Ook een gearchiveerde versie telt, zoals bij ``_approved_file``.
    """
    return conn.execute(
        "SELECT r.version_no FROM project_references AS r JOIN images AS i ON i.id = r.image_id"
        " WHERE r.project_id = ? AND r.ref_key = ? AND r.status <> 'rejected' AND i.sha256 = ? ORDER BY r.id LIMIT 1",
        (project_id, FAMILY_PORTRAIT_KEY, sha256),
    ).fetchone()


def _measure_properties(data: bytes) -> dict:
    """``{"color_mode", "has_icc", "dpi"?}`` van een (al gecontroleerd) beeld, gemeten met Pillow."""
    with Image.open(io.BytesIO(data)) as image:
        properties: dict = {"color_mode": image.mode, "has_icc": bool(image.info.get("icc_profile"))}
        dpi = image.info.get("dpi")
    if isinstance(dpi, tuple) and len(dpi) == 2:
        try:
            values = [round(float(value), 2) for value in dpi]
        except (TypeError, ValueError, ZeroDivisionError):
            values = []
        if values and all(math.isfinite(value) and value > 0 for value in values):
            properties["dpi"] = values
    return properties


def _file_state(files: FileStore, sha256: str, file_ext: str) -> str:
    try:
        return files.check(sha256, file_ext)
    except (OSError, ValidationError):
        return "corrupt"


def _file_users(conn: sqlite3.Connection, sha256: str, file_ext: str) -> dict[str, Any]:
    """Wie dit bestand al gebruikt: beelden per project, versies van masters en versies van kamerplaten."""
    images: dict[int, list[int]] = {}
    for row in conn.execute(
        "SELECT project_id, id FROM images WHERE sha256 = ? AND file_ext = ? ORDER BY project_id, id",
        (sha256, file_ext),
    ):
        images.setdefault(int(row["project_id"]), []).append(int(row["id"]))
    masters = [
        int(row[0])
        for row in conn.execute(
            "SELECT id FROM brand_masters WHERE sha256 = ? AND file_ext = ? ORDER BY id", (sha256, file_ext)
        )
    ]
    plates = [
        int(row[0])
        for row in conn.execute(
            "SELECT id FROM room_plates WHERE sha256 = ? AND file_ext = ? ORDER BY id", (sha256, file_ext)
        )
    ]
    return {"images": images, "masters": masters, "plates": plates}


def _record_repairs(
    conn: sqlite3.Connection,
    stored: StoredFile,
    problem: str,
    *,
    subject: tuple[str, int],
    users_before: dict[str, Any],
    actor: str,
) -> None:
    """Een hersteld bestand komt in het logboek van elk project waarvan beelden het gebruikten, en (zonder
    project) bij de masters of kamerplaten die het al gebruikten. Zoals bij beelden: wie het bestand nog niet
    gebruikte, krijgt geen regel.

    ``subject`` zegt met welke import het bestand is hersteld: ``("brand_master", id)`` of ``("room_plate", id)``.
    """
    kind, subject_id = subject
    for project_id, image_ids in sorted(users_before["images"].items()):
        record_file_repair(
            conn,
            project_id=project_id,
            sha256=stored.sha256,
            file_ext=stored.ext,
            problem=problem,
            subject_type="image",
            subject_id=image_ids[0],
            details={"image_ids": image_ids, f"{kind}_id": subject_id},
            actor=actor,
        )
    for user_kind, ids in (("brand_master", users_before["masters"]), ("room_plate", users_before["plates"])):
        if ids:
            record_event(
                conn,
                project_id=None,
                action="file.repaired",
                subject_type=user_kind,
                subject_id=subject_id if user_kind == kind else ids[0],
                details={
                    f"{user_kind}_ids": ids,
                    "sha256": stored.sha256,
                    "file_ext": stored.ext,
                    "problem": problem,
                },
                actor=actor,
            )
