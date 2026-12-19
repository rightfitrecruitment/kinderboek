"""Eén vaste schrijfwijze voor JSON, en de sha256 daarvan.

Een vingerafdruk (van een vraag aan een model, van de invoer van een stap, van een document) moet
voor dezelfde inhoud altijd hetzelfde zijn, op elke computer en in elke versie van Python. Daarom
schrijft ``canonical_json`` JSON altijd op dezelfde manier: sleutels op alfabet, geen spaties, tekst
als UTF-8 (geen ``\\u00e9`` voor é), en geen NaN of oneindig (dat is geen JSON en geeft een
``ValueError``).

Alleen de standaardbibliotheek; geen SQL en geen bestanden.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_json(value: Any) -> str:
    """``value`` als JSON in de vaste schrijfwijze.

    Wat ``json`` niet kan schrijven (een set, een datum, een eigen object) geeft een ``TypeError``,
    NaN en oneindig een ``ValueError``: er wordt niets stilletjes omgezet.
    """
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def sha256_text(text: str) -> str:
    """De sha256 van een tekst (als UTF-8), als 64 kleine hexadecimale tekens."""
    return sha256_bytes(text.encode("utf-8"))


def sha256_bytes(data: bytes) -> str:
    """De sha256 van bytes, als 64 kleine hexadecimale tekens."""
    return hashlib.sha256(data).hexdigest()


def sha256_json(value: Any) -> str:
    """De sha256 van ``value`` in de vaste schrijfwijze (``canonical_json``)."""
    return sha256_text(canonical_json(value))
