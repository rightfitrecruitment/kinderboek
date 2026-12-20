"""Eén vaste schrijfwijze voor JSON, en de sha256 daarvan.

Een vingerafdruk (van een vraag aan een model, van de invoer van een stap, van een document) moet
voor dezelfde inhoud altijd hetzelfde zijn, op elke computer en in elke versie van Python. Daarom
schrijft ``canonical_json`` JSON altijd op dezelfde manier: sleutels gesorteerd (tekst op de volgorde
van Unicode: ``"Z"`` vóór ``"a"`` vóór ``"é"``), geen spaties, tekst als UTF-8 (geen ``\\u00e9`` voor é),
en geen NaN of oneindig (dat is geen JSON en geeft een ``ValueError``). Wat ``json`` daarbij zonder
melding omzet, staat bij ``canonical_json``.

Alleen de standaardbibliotheek; geen SQL en geen bestanden.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_json(value: Any) -> str:
    """``value`` als JSON in de vaste schrijfwijze (ontwerp §4.1).

    ``dict``, ``list``, ``str``, ``int``, ``float``, ``True``, ``False`` en ``None`` gaan erin zoals ze zijn.
    Drie dingen zet ``json`` zonder melding om; wie dat niet wil, moet ze vooraf zelf omzetten of weigeren:

    - Een sleutel die geen tekst is (``int``, ``float``, ``bool`` of ``None``), wordt tekst: ``{1: "x"}`` en
      ``{"1": "x"}`` geven dezelfde JSON en dus dezelfde hash. Gesorteerd wordt op de sleutels zoals ze
      waren (getallen op grootte), dus ``{10: "a", 9: "b"}`` en ``{"10": "a", "9": "b"}`` geven elk een
      andere JSON. Gebruik in een vingerafdruk daarom alleen tekst als sleutel.
    - Een ``tuple`` wordt een lijst: ``(1, 2)`` geeft hetzelfde als ``[1, 2]``. Ook een ``NamedTuple``
      wordt een lijst; de namen van de velden vallen weg.
    - Een subklasse van ``str``, ``int`` of ``float`` (zoals een ``StrEnum`` of een ``IntEnum``) wordt de
      gewone waarde; een eigen ``__str__`` of ``__repr__`` telt niet. Van een subklasse van ``dict``, ``list``
      of ``tuple`` schrijft ``json`` wat haar eigen ``items()`` of ``__iter__`` oplevert; zonder eigen versie
      daarvan is dat de gewone waarde.

    Een ``TypeError`` geeft: wat ``json`` niet kan schrijven (een set, bytes, een datum, een ``Decimal``,
    een eigen object, een ``tuple`` als sleutel) en sleutels die niet met elkaar te vergelijken zijn (tekst,
    getallen en ``None`` door elkaar). Een ``ValueError`` geeft: NaN en oneindig (ook als sleutel), een
    lijst of dict die zichzelf bevat, en een geheel getal met meer cijfers dan Python als tekst wil
    schrijven (ook als sleutel; standaard meer dan 4300 cijfers, in te stellen met
    ``sys.set_int_max_str_digits``). Een ``RecursionError`` geeft: lijsten of dicts die dieper in elkaar
    zitten dan Python aankan. Tekst gaat erin zoals hij is, ook een losse surrogaat (``"\\ud800"``, geen
    geldig Unicode); daarvan maken ``sha256_text`` en ``sha256_json`` geen hash, maar een
    ``UnicodeEncodeError`` (ook een ``ValueError``), omdat zo'n tekst niet als UTF-8 te schrijven is.

    >>> canonical_json({"b": 1, "a": [1.5, None, True]})
    '{"a":[1.5,null,true],"b":1}'
    >>> canonical_json({1: "x"}) == canonical_json({"1": "x"}) == '{"1":"x"}'
    True
    >>> canonical_json({10: "a", 9: "b"}), canonical_json({"10": "a", "9": "b"})
    ('{"9":"b","10":"a"}', '{"10":"a","9":"b"}')
    >>> canonical_json((1, 2)) == canonical_json([1, 2]) == "[1,2]"
    True
    >>> canonical_json({1: "a", "b": 2})
    Traceback (most recent call last):
    TypeError: '<' not supported between instances of 'str' and 'int'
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
