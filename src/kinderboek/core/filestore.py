"""Bestandsopslag voor afbeeldingen (en voor de PDF-bestanden van een export).

Kernidee: *inhoud-geadresseerd* opslaan. De bestandsnaam is de SHA-256-hash van de inhoud:

    <datamap>/files/ab/abcdef…1234.png

Dat levert drie dingen op die we voor dit systeem nodig hebben:

- **Onveranderlijk**: een bestand wordt nooit overschreven; een andere inhoud heeft een andere naam.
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

from .errors import ValidationError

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


@dataclass(frozen=True)
class StoredFile:
    """Wat we weten over een opgeslagen afbeeldingsbestand."""

    sha256: str
    ext: str
    mime_type: str
    byte_size: int
    width: int
    height: int
    is_new: bool  # False als exact dit bestand al in de opslag stond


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

    def put_image(self, data: bytes) -> StoredFile:
        """Valideer en bewaar een afbeelding. Bestaat exact dit bestand al, dan gebeurt er niets."""
        image_format, width, height = inspect_image(data)
        ext, mime_type = ALLOWED_FORMATS[image_format]
        sha256 = hashlib.sha256(data).hexdigest()
        target = self.path(sha256, ext)
        already_stored = target.is_file() and target.stat().st_size == len(data)
        if not already_stored:
            _write_atomically(target, data)
        return StoredFile(
            sha256=sha256,
            ext=ext,
            mime_type=mime_type,
            byte_size=len(data),
            width=width,
            height=height,
            is_new=not already_stored,
        )

    def put_pdf(self, data: bytes) -> tuple[str, int]:
        """Bewaar een PDF-bestand en geef ``(sha256, grootte in bytes)`` terug.

        Net als bij afbeeldingen wordt dezelfde inhoud maar één keer opgeslagen. Staat het bestand
        er al, dan rekenen we na of het nog klopt: een beschadigd bestand wordt hersteld, zodat een
        nieuwe export nooit naar een kapotte PDF verwijst.
        """
        if not isinstance(data, bytes) or not data.startswith(b"%PDF-"):
            raise ValidationError("Dit is geen PDF-bestand.")
        if len(data) > MAX_PDF_BYTES:
            limit_mb = MAX_PDF_BYTES // (1024 * 1024)
            raise ValidationError(f"Het PDF-bestand is groter dan {limit_mb} MB.")
        sha256 = hashlib.sha256(data).hexdigest()
        if self.check(sha256, PDF_EXTENSION) != "ok":
            _write_atomically(self.path(sha256, PDF_EXTENSION), data)
        return sha256, len(data)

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
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return "ok" if digest.hexdigest() == sha256 else "corrupt"
