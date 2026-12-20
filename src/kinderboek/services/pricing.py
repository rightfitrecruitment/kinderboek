"""Prijzen en schattingen in micro-dollars (1 USD = 1.000.000 micro).

De prijzen zelf staan in de standaard ``pricing`` (``engine/standards/data/pricing@<versie>.json``, pakket ST), met per
provider en model een status (``verified``/``unverified``), een bron en een datum. Deze module leest die tabel en
rekent; ze bevat zelf geen prijzen. ``PriceTable.from_dict`` krijgt het **hele bestand** van de standaard
(``{"key", "version", "status", "source", "data"}``; met een ``Standard`` ``s`` van ST dus
``{"key": s.key, "version": s.version, "status": s.status, "source": s.source, "data": s.data}``), niet
``{"version": s.version, **s.data}``: die vorm weigert de lader (bevinding ST-M8). Een vaste rekenregel staat
wel hier: wat een token uit de prompt-cache kost ten opzichte van de invoerprijs (spec 04 §3.1, VERIFIED).

Een schatting (``estimate_*_micros``) is een **bovengrens**: de gateway reserveert hem vóór de aanroep tegen het
budget. Ontbreekt een prijs die nodig is, dan weigert de schatting (``ValueError``) in plaats van te raden; de
gateway gebruikt dan het plafond van een mens (``max_price_micros``) of stopt (ontwerp §6.3, ``PriceUnknown``).

Hoe de bovengrens is opgebouwd:

- invoer: (UTF-8-bytes van alle tekst) / 3, naar boven afgerond, plus een vaste ruimte voor de verpakking van de
  vraag, plus per beeld het maximum van 4.784 visuele tokens (spec 04 §3.5). Elk invoertoken telt tegen het
  hoogste tarief dat een invoertoken kan kosten: cache schrijven voor een uur (2× de invoerprijs);
- uitvoer: ``max_tokens`` (tekst), ``VISION_OUTPUT_TOKENS`` (beoordeling), of de prijs per beeld (beelden).

``actual_micros`` rekent de kosten uit het werkelijke verbruik (spec 04 §3.4), naar boven afgerond.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from kinderboek.services.types import (
    IMAGE_SIZE_NAMES,
    ImageRequest,
    TextRequest,
    Usage,
    VisionRequest,
    canonical_json,
)

PRICE_STATUSES: tuple[str, ...] = ("verified", "unverified")
MICROS_PER_USD = 1_000_000
TOKENS_PER_MTOK = 1_000_000

#: Hooguit zoveel tekens per token in de schatting (ontwerp §4.5: invoer = tekens / 3); geteld in UTF-8-bytes, zodat
#: tekst met veel bijzondere tekens niet te laag uitkomt.
BYTES_PER_TOKEN_BOUND = 3
#: Vaste ruimte voor de verpakking van een vraag (rollen, schema, instellingen) en per bericht.
REQUEST_OVERHEAD_TOKENS = 1024
MESSAGE_OVERHEAD_TOKENS = 16
#: Een beeld kost Claude hooguit 4.784 visuele tokens (spec 04 §3.5, VERIFIED). Voor de invoer van Google is de
#: telling van beelden niet bevestigd; daar is ook de invoerprijs onbekend (spec 04 §2.4), dus de schatting weigert.
IMAGE_TOKENS_BOUND = 4784
#: De uitvoer van een beoordeling van beelden is begrensd op zoveel tokens (de ``max_tokens`` die de adapter voor
#: ``vision`` gebruikt, gelijk aan de standaard ``RoleConfig.max_tokens``). Stuurt de adapter er meer, dan telt hij
#: het verschil zelf bij.
VISION_OUTPUT_TOKENS = 4096

#: Prompt-cache ten opzichte van de invoerprijs, in tienden (spec 04 §3.1, VERIFIED): schrijven 1,25× (5 minuten) of
#: 2× (1 uur); lezen 0,05× bij Opus 5.5 en Sonnet 5.5. De prijstabel heeft per model geen cachetarief, dus deze
#: module rekent voorzichtig: schrijven 2× en lezen 0,1× (nooit lager dan wat de provider rekent).
CACHE_WRITE_TENTHS = 20
CACHE_READ_TENTHS = 1


def _ceil_div(numerator: int, denominator: int) -> int:
    return -(-numerator // denominator)


def _optional_micros(value: Any, what: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{what} moet een heel getal van 0 of meer micro-dollars zijn (of leeg).")
    return value


@dataclass(frozen=True)
class Price:
    """De prijs van één model bij één provider."""

    provider: str
    model: str
    status: str  # verified | unverified
    input_micros_per_mtok: int | None
    output_micros_per_mtok: int | None
    image_micros: Mapping[str, int]  # per image_size
    source: str
    price_ref: str  # bijv. "pricing@0.1:google:gemini-nano-banana-3"

    def __post_init__(self) -> None:
        for name in ("provider", "model", "source", "price_ref"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Een prijs heeft een {name} nodig.")
        if self.status not in PRICE_STATUSES:
            raise ValueError("De status van een prijs is 'verified' of 'unverified'.")
        _optional_micros(self.input_micros_per_mtok, "input_micros_per_mtok")
        _optional_micros(self.output_micros_per_mtok, "output_micros_per_mtok")
        if not isinstance(self.image_micros, Mapping):
            raise ValueError("image_micros moet een woordenboek van beeldformaat naar micro-dollars zijn.")
        images: dict[str, int] = {}
        for size, micros in self.image_micros.items():
            if size not in IMAGE_SIZE_NAMES:
                raise ValueError(f"Onbekend beeldformaat in de prijs: '{size}'.")
            images[size] = _optional_micros(micros, f"image_micros['{size}']")  # type: ignore[assignment]
            if images[size] is None:
                raise ValueError(f"image_micros['{size}'] mag niet leeg zijn.")
        object.__setattr__(self, "image_micros", images)

    @property
    def is_verified(self) -> bool:
        return self.status == "verified"


_ENTRY_KEYS = frozenset({"provider", "model", "status", "input_micros_per_mtok", "output_micros_per_mtok",
                         "image_micros", "source", "date", "checked_on", "notes"})
_STANDARD_KEYS = frozenset({"key", "version", "status", "source", "data"})
#: Toelichtende sleutels naast ``prices`` in de data van de standaard. ``currency`` en ``unit`` tellen wel: staat er
#: iets anders dan dollars in micro-dollars, dan weigert de lader (anders klopt elk bedrag niet).
_DATA_KEYS = frozenset({"prices", "currency", "unit", "unit_note", "price_ref_format", "not_priced", "not_included"})
_TEXT_KEYS = ("date", "checked_on", "notes")


@dataclass(frozen=True)
class PriceTable:
    """Alle prijzen van één versie van de standaard ``pricing``."""

    version: str
    prices: Mapping[tuple[str, str], Price]

    def __post_init__(self) -> None:
        if not isinstance(self.version, str) or not self.version.strip():
            raise ValueError("Een prijstabel heeft een versie nodig.")
        if not isinstance(self.prices, Mapping):
            raise ValueError("prices moet een woordenboek van (provider, model) naar Price zijn.")
        copy: dict[tuple[str, str], Price] = {}
        for key, price in self.prices.items():
            if not isinstance(price, Price) or key != (price.provider, price.model):
                raise ValueError("Elke prijs staat onder zijn eigen (provider, model).")
            copy[key] = price
        object.__setattr__(self, "prices", copy)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> PriceTable:
        """Lees de standaard ``pricing``: het hele bestand of ``{"version", "prices"}``.

        Vorm van het bestand (ontwerp §7.1, de standaard van pakket ST)::

            {"key": "pricing", "version": "0.1", "status": "provisional", "source": "...",
             "data": {"currency": "USD", "unit": "micro_usd", "prices": [
                {"provider": "anthropic", "model": "claude-opus-5-5", "status": "verified",
                 "input_micros_per_mtok": 4000000, "output_micros_per_mtok": 20000000, "image_micros": {},
                 "source": "docs/specs/04-externe-diensten.md §3.1", "checked_on": "2026-12-18"}, ...],
              "not_priced": [{"provider": "...", "model": "...", "reason": "..."}], "not_included": ["..."]}}

        Bedragen in hele micro-dollars per miljoen tokens (``image_micros``: per beeld, per formaat); een onbekende
        prijs is ``null``. Een model onder ``not_priced`` heeft bewust geen prijs: ``get`` geeft dan ``None`` en een
        echte aanroep weigert. ``price_ref`` wordt ``pricing@<versie>:<provider>:<model>``. Streng: een onbekende
        sleutel, een andere munt of eenheid, een dubbele (provider, model), een model met én zonder prijs of een
        prijs zonder bron geeft een ``ValueError``.
        """
        if not isinstance(data, Mapping):
            raise ValueError("De prijstabel moet een woordenboek zijn.")
        not_priced: Any = []
        if "data" in data:
            unknown = sorted(str(key) for key in data if key not in _STANDARD_KEYS)
            if unknown:
                raise ValueError("Onbekende sleutel(s) in de standaard pricing: " + ", ".join(unknown) + ".")
            if data.get("key", "pricing") != "pricing":
                raise ValueError("Dit is niet de standaard 'pricing'.")
            body = data["data"]
            if not isinstance(body, Mapping) or "prices" not in body:
                raise ValueError("De data van de standaard pricing heeft een lijst 'prices' nodig.")
            unknown = sorted(str(key) for key in body if key not in _DATA_KEYS)
            if unknown:
                raise ValueError("Onbekende sleutel(s) in de data van de standaard pricing: " + ", ".join(unknown) + ".")
            if body.get("currency", "USD") != "USD":
                raise ValueError("De prijzen moeten in dollars staan (currency 'USD').")
            if body.get("unit", "micro_usd") != "micro_usd":
                raise ValueError("De bedragen moeten in micro-dollars staan (unit 'micro_usd').")
            for key in ("unit_note", "price_ref_format"):
                if key in body and not isinstance(body[key], str):
                    raise ValueError(f"'{key}' moet tekst zijn.")
            if "not_included" in body and (not isinstance(body["not_included"], list)
                                           or not all(isinstance(item, str) for item in body["not_included"])):
                raise ValueError("'not_included' moet een lijst met tekst zijn.")
            not_priced = body.get("not_priced", [])
            version, entries = data.get("version"), body["prices"]
        else:
            unknown = sorted(str(key) for key in data if key not in ("version", "prices"))
            if unknown:
                raise ValueError("Onbekende sleutel(s) in de prijstabel: " + ", ".join(unknown) + ".")
            version, entries = data.get("version"), data.get("prices")
        if not isinstance(version, str) or not version.strip():
            raise ValueError("De prijstabel heeft een versie nodig (bijvoorbeeld '0.1').")
        if not isinstance(entries, list):
            raise ValueError("'prices' moet een lijst zijn.")
        prices: dict[tuple[str, str], Price] = {}
        for number, entry in enumerate(entries, start=1):
            if not isinstance(entry, Mapping):
                raise ValueError(f"Prijs {number} is geen woordenboek.")
            unknown = sorted(str(key) for key in entry if key not in _ENTRY_KEYS)
            if unknown:
                raise ValueError(f"Prijs {number}: onbekende sleutel(s) {', '.join(unknown)}.")
            missing = sorted(key for key in ("provider", "model", "status", "source") if key not in entry)
            if missing:
                raise ValueError(f"Prijs {number}: verplicht veld ontbreekt: {', '.join(missing)}.")
            for key in _TEXT_KEYS:
                if key in entry and not isinstance(entry[key], str):
                    raise ValueError(f"Prijs {number}: '{key}' moet tekst zijn.")
            provider, model = entry["provider"], entry["model"]
            try:
                price = Price(
                    provider=provider,
                    model=model,
                    status=entry["status"],
                    input_micros_per_mtok=entry.get("input_micros_per_mtok"),
                    output_micros_per_mtok=entry.get("output_micros_per_mtok"),
                    image_micros=entry.get("image_micros", {}),
                    source=entry["source"],
                    price_ref=f"pricing@{version}:{provider}:{model}",
                )
            except ValueError as exc:
                raise ValueError(f"Prijs {number}: {exc}") from exc
            if (provider, model) in prices:
                raise ValueError(f"Prijs {number}: {provider}/{model} staat er twee keer in.")
            prices[(provider, model)] = price
        if not isinstance(not_priced, list):
            raise ValueError("'not_priced' moet een lijst zijn.")
        for number, entry in enumerate(not_priced, start=1):
            if (not isinstance(entry, Mapping) or not isinstance(entry.get("provider"), str)
                    or not isinstance(entry.get("model"), str)):
                raise ValueError(f"Model zonder prijs {number}: provider en model (tekst) zijn verplicht.")
            if (entry["provider"], entry["model"]) in prices:
                raise ValueError(f"Model zonder prijs {number}: {entry['provider']}/{entry['model']} staat ook bij "
                                 "de prijzen; een model heeft een prijs of bewust niet, niet allebei.")
        return cls(version=version, prices=prices)

    def get(self, provider: str, model: str) -> Price | None:
        """De prijs van dit model, of ``None`` als de tabel hem niet kent."""
        return self.prices.get((provider, model))

    def to_dict(self) -> dict:
        """De vorm ``{"version", "prices"}`` die ``from_dict`` leest."""
        return {
            "version": self.version,
            "prices": [
                {
                    "provider": price.provider,
                    "model": price.model,
                    "status": price.status,
                    "input_micros_per_mtok": price.input_micros_per_mtok,
                    "output_micros_per_mtok": price.output_micros_per_mtok,
                    "image_micros": dict(price.image_micros),
                    "source": price.source,
                }
                for price in self.prices.values()
            ],
        }


# ---------------------------------------------------------------------------------------------------------------
# Schattingen (bovengrenzen)
# ---------------------------------------------------------------------------------------------------------------


def _rate(value: int | None, price: Price, what: str) -> int:
    if value is None:
        raise ValueError(
            f"Geen {what} voor {price.provider}/{price.model} in de prijstabel; zonder prijs geen schatting "
            "(een mens kan een plafond per aanroep zetten)."
        )
    return value


def _text_tokens(*texts: str) -> int:
    return _ceil_div(sum(len(text.encode("utf-8")) for text in texts), BYTES_PER_TOKEN_BOUND)


def _input_bound_micros(price: Price, tokens: int) -> int:
    """De invoer tegen het hoogste tarief dat een invoertoken kan kosten (cache schrijven, 1 uur)."""
    rate = _rate(price.input_micros_per_mtok, price, "invoerprijs")
    return _ceil_div(tokens * rate * CACHE_WRITE_TENTHS, TOKENS_PER_MTOK * 10)


def estimate_text_micros(price: Price, request: TextRequest) -> int:  # bovengrens: invoer (tekens / 3) + max_tokens
    """Bovengrens van de kosten van een tekstvraag."""
    if not isinstance(price, Price) or not isinstance(request, TextRequest):
        raise TypeError("estimate_text_micros verwacht een Price en een TextRequest.")
    schema = canonical_json(request.json_schema) if request.json_schema is not None else ""
    texts = [request.system, schema, *(message.text for message in request.messages)]
    images = sum(len(message.images) for message in request.messages)
    tokens = (_text_tokens(*texts) + REQUEST_OVERHEAD_TOKENS + MESSAGE_OVERHEAD_TOKENS * len(request.messages)
              + IMAGE_TOKENS_BOUND * images)
    output = _ceil_div(request.max_tokens * _rate(price.output_micros_per_mtok, price, "uitvoerprijs"),
                       TOKENS_PER_MTOK)
    return _input_bound_micros(price, tokens) + output


def estimate_vision_micros(price: Price, request: VisionRequest) -> int:
    """Bovengrens van de kosten van een beoordeling (uitvoer begrensd op ``VISION_OUTPUT_TOKENS``)."""
    if not isinstance(price, Price) or not isinstance(request, VisionRequest):
        raise TypeError("estimate_vision_micros verwacht een Price en een VisionRequest.")
    texts = [request.context]
    for check in request.checks:
        texts.extend((check.check_id, check.version, check.question, check.severity_on_fail))
    texts.extend(image.label for image in request.images)
    tokens = (_text_tokens(*texts) + REQUEST_OVERHEAD_TOKENS + MESSAGE_OVERHEAD_TOKENS * (1 + len(request.images))
              + IMAGE_TOKENS_BOUND * len(request.images))
    output = _ceil_div(VISION_OUTPUT_TOKENS * _rate(price.output_micros_per_mtok, price, "uitvoerprijs"),
                       TOKENS_PER_MTOK)
    return _input_bound_micros(price, tokens) + output


def estimate_image_micros(price: Price, request: ImageRequest) -> int:
    """Bovengrens van de kosten van één beeld: de prijs per beeld van dit formaat plus de invoer.

    Of Google naast het beeld ook denktokens afrekent, is niet bevestigd (spec 04 §2.4); zolang de prijs van Google
    ``unverified`` is, gebruikt de gateway daarom het plafond van een mens in plaats van deze schatting.
    """
    if not isinstance(price, Price) or not isinstance(request, ImageRequest):
        raise TypeError("estimate_image_micros verwacht een Price en een ImageRequest.")
    if request.image_size not in price.image_micros:
        raise ValueError(
            f"Geen prijs per beeld voor formaat {request.image_size} bij {price.provider}/{price.model}; zonder prijs "
            "geen schatting."
        )
    texts = [request.prompt, *(reference.label for reference in request.references)]
    tokens = (_text_tokens(*texts) + REQUEST_OVERHEAD_TOKENS + MESSAGE_OVERHEAD_TOKENS
              + IMAGE_TOKENS_BOUND * len(request.references))
    return price.image_micros[request.image_size] + _input_bound_micros(price, tokens)


def actual_micros(price: Price, usage: Usage, *, image_size: str = "") -> int:
    """De kosten van een aanroep uit het werkelijke verbruik, naar boven afgerond (spec 04 §3.4).

    invoer × invoerprijs + cache schrijven × 2 × invoerprijs + cache lezen × 0,1 × invoerprijs + uitvoer ×
    uitvoerprijs. Bij een beeld (``image_size`` gezet) telt de uitvoer als het hoogste van: aantal beelden × prijs
    per beeld, en uitvoertokens × uitvoerprijs (de beeldtokens zitten in de prijs per beeld; meer uitvoertokens,
    bijvoorbeeld denken, tellen dan ook). ``ValueError`` als er verbruik is waarvoor de tabel geen prijs heeft.
    """
    if not isinstance(price, Price) or not isinstance(usage, Usage):
        raise TypeError("actual_micros verwacht een Price en een Usage.")
    input_micros = 0
    if usage.input_tokens or usage.cache_write_tokens or usage.cache_read_tokens:
        rate = _rate(price.input_micros_per_mtok, price, "invoerprijs")
        tenths = (10 * usage.input_tokens + CACHE_WRITE_TENTHS * usage.cache_write_tokens
                  + CACHE_READ_TENTHS * usage.cache_read_tokens)
        input_micros = _ceil_div(tenths * rate, 10 * TOKENS_PER_MTOK)
    token_micros = 0
    if usage.output_tokens and (price.output_micros_per_mtok is not None or not usage.images_out):
        token_micros = _ceil_div(usage.output_tokens * _rate(price.output_micros_per_mtok, price, "uitvoerprijs"),
                                 TOKENS_PER_MTOK)
    if not image_size:
        if usage.images_out:
            raise ValueError("Een aanroep met beelden in de uitvoer heeft een beeldformaat nodig (image_size).")
        return input_micros + token_micros
    if image_size not in IMAGE_SIZE_NAMES:
        raise ValueError(f"Onbekend beeldformaat: '{image_size}'.")
    image_micros = 0
    if usage.images_out:
        if image_size not in price.image_micros:
            raise ValueError(f"Geen prijs per beeld voor formaat {image_size} bij {price.provider}/{price.model}.")
        image_micros = usage.images_out * price.image_micros[image_size]
    return input_micros + max(image_micros, token_micros)
