"""De interface van een provider (ontwerp §4.5): wat de gateway van een mock en van een echte adapter verwacht.

Een provider doet precies één aanroep per ``complete``/``generate``/``judge``. Herhalen, wachten, een reservemodel,
budget en het grootboek horen bij de gateway (``engine/gateway.py``), niet hier. Een provider geeft een
``ProviderResponse`` terug (ook bij een weigering of een onbruikbaar antwoord) of gooit een ``ProviderError`` met de
soort storing; elke andere fout is een programmeerfout.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from kinderboek.services.types import (
    CallContext,
    ImageRequest,
    ProviderResponse,
    TextRequest,
    VisionRequest,
)


@runtime_checkable
class TextProvider(Protocol):
    """Een taalmodel: schrijven, redactie, storyboard, indelen."""

    name: str
    model: str
    endpoint: str
    is_mock: bool

    def estimate_cost_micros(self, request: TextRequest) -> int: ...

    def complete(self, request: TextRequest, context: CallContext) -> ProviderResponse: ...


@runtime_checkable
class ImageProvider(Protocol):
    """Een beeldmodel: één illustratie per aanroep."""

    name: str
    model: str
    endpoint: str
    is_mock: bool

    def estimate_cost_micros(self, request: ImageRequest) -> int: ...

    def generate(self, request: ImageRequest, context: CallContext) -> ProviderResponse: ...


@runtime_checkable
class VisionProvider(Protocol):
    """Een model dat beelden beoordeelt aan de hand van controles."""

    name: str
    model: str
    endpoint: str
    is_mock: bool

    def estimate_cost_micros(self, request: VisionRequest) -> int: ...

    def judge(self, request: VisionRequest, context: CallContext) -> ProviderResponse: ...
