"""Bestandsopslag voor afbeeldingen (en voor de PDF-bestanden van een export).

Kernidee: *inhoud-geadresseerd* opslaan. De bestandsnaam is de SHA-256-hash van de inhoud:

    <datamap>/files/ab/abcdef…1234.png

Dat levert drie dingen op die we voor dit systeem nodig hebben:

- **Onveranderlijk**: een bestand wordt nooit overschreven; een andere inhoud heeft een andere naam.
  Alleen een beschadigd bestand wordt vervangen, en dan door precies de inhoud die bij de naam hoort.
- **Ontdubbeld**: twee keer hetzelfde bestand importeren kost één keer schijfruimte.
- **Controleerbaar**: we kunnen altijd narekenen of een bestand nog intact is.

De database bewaart de metadata (hash, formaat, afmetingen); dit bestand weet niets van de database.
Verkleinde kopieën (previews) staan in een aparte cachemap die altijd weggegooid mag worden.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from .errors import KinderboekError, ValidationError

#: Maximale grootte van één afbeelding.
MAX_IMAGE_BYTES = 100 * 1024 * 1024

#: Pillow-formaat -> (extensie, mime-type). De extensie komt dus uit de *inhoud* van het
#: bestand en nooit uit de bestandsnaam van de gebruiker.
ALLOWED_FORMATS: dict[str, tuple[str, str]] = {
    "PNG": ("png", "image/png"),
    "JPEG": ("jpg", "image/jpeg"),
    "MPO": ("jpg", "image/jpeg"),  # JPEG-variant van o.a. telefooncamera's
    "WEBP": ("webp", "image/webp"),
}
ALLOWED_EXTENSIONS = frozenset(ext for ext, _ in ALLOWED_FORMATS.values())

#: Drukklare PDF-bestanden van een export staan in dezelfde opslag, met dezelfde garanties.
PDF_EXTENSION = "pdf"
MAX_PDF_BYTES = 500 * 1024 * 1024
STORED_EXTENSIONS = ALLOWED_EXTENSIONS | {PDF_EXTENSION}

#: Standaardmaten (langste zijde in pixels) voor verkleinde kopieën.
THUMBNAIL_PX = 480
PREVIEW_PX = 1600

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


#: Wat er mis kan zijn met een bestand dat al in de opslag stond en bij opnieuw opslaan is vervangen.
DAMAGE_STATES = ("corrupt", "unreadable")


@dataclass(frozen=True)
class CheckedImage:
    """Een gecontroleerde afbeelding die nog niet is opgeslagen (zie ``prepare_image``).

    Zo kan een service het (soms trage) controleren doen vóór de transactie, en het opslaan pas
    als vaststaat dat de rest van de bewerking doorgaat.
    """

    data: bytes
    sha256: str
    ext: str
    mime_type: str
    width: int
    height: int


@dataclass(frozen=True)
class StoredFile:
    """Wat we weten over een opgeslagen afbeeldingsbestand."""

    sha256: str
    ext: str
    mime_type: str
    byte_size: int
    width: int
    height: int
    is_new: bool  # False als exact dit bestand al (onbeschadigd) in de opslag stond
    #: "" of wat er mis was met het bestand dat er al stond: "corrupt" (de inhoud klopte niet met de
    #: hash, ook bij dezelfde grootte) of "unreadable" (niet te lezen). Het is dan vervangen door de
    #: juiste inhoud. De service die opslaat legt dat vast in het logboek.
    repaired_from: str = ""

    @property
    def repaired(self) -> bool:
        return bool(self.repaired_from)


@dataclass(frozen=True)
class StoredPdf:
    """Wat we weten over een opgeslagen PDF-bestand (zie ``FileStore.store_pdf``)."""

    sha256: str
    byte_size: int
    is_new: bool  # False als exact dit bestand al (onbeschadigd) in de opslag stond
    repaired_from: str = ""  # zoals bij StoredFile

    @property
    def repaired(self) -> bool:
        return bool(self.repaired_from)


def inspect_image(data: bytes) -> tuple[str, int, int]:
    """Controleer dat ``data`` een echte, leesbare afbeelding is.

    Geeft ``(pillow_formaat, breedte, hoogte)`` terug of gooit een ``ValidationError``.
    """
    if not data:
        raise ValidationError("Het bestand is leeg.")
    if len(data) > MAX_IMAGE_BYTES:
        limit_mb = MAX_IMAGE_BYTES // (1024 * 1024)
        raise ValidationError(f"Het bestand is groter dan {limit_mb} MB.")
    try:
        # verify() controleert de bestandsstructuur, load() decodeert de pixels echt.
        # Na verify() is het object onbruikbaar, daarom openen we twee keer.
        with Image.open(io.BytesIO(data)) as img:
            image_format = img.format or ""
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            img.load()
            # Houd rekening met de EXIF-draaiing: dit zijn de afmetingen zoals je het beeld ziet.
            width, height = ImageOps.exif_transpose(img).size
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as exc:
        raise ValidationError("Dit bestand is geen geldige afbeelding (PNG, JPEG of WEBP).") from exc
    if image_format not in ALLOWED_FORMATS:
        raise ValidationError(
            f"Bestandstype {image_format or 'onbekend'} wordt niet ondersteund. Gebruik PNG, JPEG of WEBP."
        )
    return image_format, width, height


def prepare_image(data: bytes) -> CheckedImage:
    """Controleer een afbeelding en bereken de hash, zonder iets op te slaan."""
    image_format, width, height = inspect_image(data)
    ext, mime_type = ALLOWED_FORMATS[image_format]
    return CheckedImage(
        data=data,
        sha256=hashlib.sha256(data).hexdigest(),
        ext=ext,
        mime_type=mime_type,
        width=width,
        height=height,
    )


def _sha256_of_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_atomically(target: Path, data: bytes) -> None:
    """Schrijf ``data`` zo weg dat er nooit een half bestand op ``target`` kan staan.

    Eerst naar een tijdelijk bestand in dezelfde map, daarna in één stap hernoemen.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".tmp-", suffix=".part")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise


class FileStore:
    """Inhoud-geadresseerde opslag van afbeeldingen onder één datamap."""

    def __init__(self, data_dir: Path) -> None:
        self.files_dir = Path(data_dir) / "files"
        self.cache_dir = Path(data_dir) / "cache"

    # ------------------------------------------------------------------ opslaan

    def put_image(self, data: bytes | CheckedImage) -> StoredFile:
        """Valideer en bewaar een afbeelding (``data`` mag al gecontroleerd zijn met ``prepare_image``).

        Staat exact dit bestand er al, dan rekenen we na of het nog klopt (de hash, niet alleen de
        grootte). Klopt het, dan wordt het nooit opnieuw geschreven. Is het beschadigd, dan wordt het
        in één stap vervangen door de juiste inhoud; ``repaired_from`` zegt dan wat er mis was.
        """
        image = data if isinstance(data, CheckedImage) else prepare_image(data)
        state = self._store(self.path(image.sha256, image.ext), image.sha256, image.data)
        if state != "ok":
            # Een verkleinde kopie kan nog van het beschadigde bestand zijn gemaakt. De cache mag
            # altijd weg; de kopie wordt bij de volgende keer kijken opnieuw gemaakt van het goede bestand.
            self._drop_previews(image.sha256)
        return StoredFile(
            sha256=image.sha256,
            ext=image.ext,
            mime_type=image.mime_type,
            byte_size=len(image.data),
            width=image.width,
            height=image.height,
            is_new=state != "ok",
            repaired_from=state if state in DAMAGE_STATES else "",
        )

    def store_pdf(self, data: bytes) -> StoredPdf:
        """Bewaar een PDF-bestand. Werkt als ``put_image``: dezelfde inhoud staat er maar één keer, een
        onbeschadigd bestand wordt nooit opnieuw geschreven en een beschadigd bestand wordt hersteld.

        Wie dit aanroept, legt een herstel (``repaired``) vast in het logboek
        (``_shared.record_file_repair``).
        """
        if not isinstance(data, bytes) or not data.startswith(b"%PDF-"):
            raise ValidationError("Dit is geen PDF-bestand.")
        if len(data) > MAX_PDF_BYTES:
            limit_mb = MAX_PDF_BYTES // (1024 * 1024)
            raise ValidationError(f"Het PDF-bestand is groter dan {limit_mb} MB.")
        sha256 = hashlib.sha256(data).hexdigest()
        state = self._store(self.path(sha256, PDF_EXTENSION), sha256, data)
        return StoredPdf(
            sha256=sha256,
            byte_size=len(data),
            is_new=state != "ok",
            repaired_from=state if state in DAMAGE_STATES else "",
        )

    def put_pdf(self, data: bytes) -> tuple[str, int]:
        """Bewaar een PDF-bestand en geef ``(sha256, grootte in bytes)`` terug.

        Zoals ``store_pdf``, maar zonder te melden of er iets is hersteld. Bestaat nog voor de
        bestaande aanroepers; nieuwe code gebruikt ``store_pdf``, zodat een herstel in het logboek komt.
        """
        stored = self.store_pdf(data)
        return stored.sha256, stored.byte_size

    def _drop_previews(self, sha256: str) -> None:
        for preview in (self.cache_dir / "previews").glob(f"*/{sha256[:2]}/{sha256}.jpg"):
            with contextlib.suppress(OSError):
                preview.unlink()

    def _store(self, target: Path, sha256: str, data: bytes) -> str:
        """Zorg dat op ``target`` precies ``data`` staat. Geeft terug wat er vooraf stond:
        ``"ok"`` (niets gedaan), ``"missing"``, ``"corrupt"`` of ``"unreadable"`` (in die drie
        gevallen is het bestand nu in één stap geschreven)."""
        if not target.exists():  # ook een verwijzing (symlink) naar niets
            state = "missing"
        elif not target.is_file():
            # Een map of iets anders op de plek van het bestand: dat hoort hier nooit. Niet zelf
            # opruimen, want we weten niet wat het is; wel duidelijk melden.
            raise KinderboekError(
                f"Het bestand kan niet worden opgeslagen: in de bestandsopslag staat op de plek van "
                f"{target.name} iets anders dan een bestand. Laat de map 'files' in de datamap nakijken. "
                "Er is niets opgeslagen."
            )
        else:
            try:
                state = "ok" if _sha256_of_file(target) == sha256 else "corrupt"
            except OSError:
                state = "unreadable"
        if state != "ok":
            _write_atomically(target, data)
        return state

    # ------------------------------------------------------------------- lezen

    def path(self, sha256: str, ext: str) -> Path:
        """Het pad van een opgeslagen bestand. Controleert de invoer, zodat een pad
        nooit buiten de opslagmap kan wijzen."""
        if not _SHA256_RE.match(sha256) or ext not in STORED_EXTENSIONS:
            raise ValidationError("Ongeldige bestandsverwijzing.")
        return self.files_dir / sha256[:2] / f"{sha256}.{ext}"

    def exists(self, sha256: str, ext: str) -> bool:
        return self.path(sha256, ext).is_file()

    def read(self, sha256: str, ext: str) -> bytes:
        return self.path(sha256, ext).read_bytes()

    def preview_path(self, sha256: str, ext: str, max_px: int = PREVIEW_PX) -> Path:
        """Pad naar een verkleinde kopie waarvan de langste zijde hooguit ``max_px`` is.

        De kopie wordt gemaakt als hij nog niet bestaat. Is het origineel al klein genoeg,
        of lukt verkleinen niet, dan krijg je het pad van het origineel terug.
        """
        original = self.path(sha256, ext)
        target = self.cache_dir / "previews" / str(int(max_px)) / sha256[:2] / f"{sha256}.jpg"
        if target.is_file():
            return target
        try:
            with Image.open(original) as opened:
                img = ImageOps.exif_transpose(opened)
                if max(img.size) <= max_px:
                    return original
                icc_profile = img.info.get("icc_profile")
                img.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
                if img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info):
                    # JPEG kent geen transparantie: leg het beeld op een witte achtergrond.
                    rgba = img.convert("RGBA")
                    flattened = Image.new("RGB", rgba.size, "white")
                    flattened.paste(rgba, mask=rgba.getchannel("A"))
                    img = flattened
                else:
                    img = img.convert("RGB")
                buffer = io.BytesIO()
                save_options = {"format": "JPEG", "quality": 90, "optimize": True}
                if icc_profile:
                    # Kleurprofiel behouden, anders verschuiven kleuren in de preview.
                    save_options["icc_profile"] = icc_profile
                img.save(buffer, **save_options)
            _write_atomically(target, buffer.getvalue())
        except (OSError, ValueError, SyntaxError):
            return original
        return target

    # ---------------------------------------------------------------- controle

    def check(self, sha256: str, ext: str) -> str:
        """Controleer één bestand: ``"ok"``, ``"missing"`` of ``"corrupt"`` (hash klopt niet)."""
        path = self.path(sha256, ext)
        if not path.is_file():
            return "missing"
        return "ok" if _sha256_of_file(path) == sha256 else "corrupt"
