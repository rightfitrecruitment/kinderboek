"""Hulpmiddelen voor tests: een slot op het netwerk en een nep-gateway voor stap-tests.

``no_network()`` laat elke poging tot een netwerkverbinding mislukken met ``NetworkBlocked`` (ook via ``urllib``,
``http.client`` of een SDK, en ook het opzoeken van een naam). Werd het slot geraakt, dan faalt het blok bij het
verlaten óók als de code de fout zelf heeft weggevangen (spec 04 §6.4, regel 1): een adapter kan een geblokkeerde
verbinding zo niet als "storing" wegwerken.

``ScriptedGateway`` is een nep-gateway zonder grootboek (ontwerp §4.5, §9.4): tekst en beoordelingen komen van de
responder van ``request.task``, beelden van de mockschilder. Hij volgt de regels van de echte gateway waar dat zonder
database kan (ontwerp §6.3): herhalen bij een tijdelijke storing (hooguit 2 keer, zonder te wachten), opnieuw bij
een mislukte uitvoer (hooguit 3 mislukte uitvoeringen), nooit opnieuw na een weigering of blokkade, en hetzelfde
antwoord terug (``reused=True``) voor dezelfde vraag onder dezelfde sleutel. Waar de echte gateway een
``GatewayError`` uit ``engine/context.py`` gooit, gooit deze ``ScriptedGatewayError`` met dezelfde ``block_reason``
(de providerlaag mag de engine niet importeren). Een fout die een responder zelf gooit, gaat ongewijzigd door: zo
kan een stap-test ook een ``GatewayError`` van de engine laten optreden.
"""

from __future__ import annotations

import socket
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import replace
from typing import Any

from kinderboek.services.faults import FaultScript, SimulatedCrash
from kinderboek.services.mock import MockImageProvider, MockTextProvider, MockVisionProvider, Responder
from kinderboek.services.types import (
    CallContext,
    GatewayResult,
    ImageRequest,
    ProviderError,
    ProviderResponse,
    TextRequest,
    VisionRequest,
    request_hash,
    sha256_text,
    vision_shape_problems,
)

# ---------------------------------------------------------------------------------------------------------------
# Het slot op het netwerk
# ---------------------------------------------------------------------------------------------------------------


class NetworkBlocked(RuntimeError):
    """Een test probeerde een netwerkverbinding te maken terwijl het slot erop zat."""


_LOCK = threading.RLock()
_depth = 0
_hits = 0
_originals: dict[tuple[Any, str], tuple[bool, Any]] = {}  # (eigenaar, naam) -> (stond zelf in de klasse, origineel)

#: Verbinden en versturen met een adres: altijd geblokkeerd. Versturen over een bestaande verbinding
#: (``send``, ``sendall``, ``sendmsg`` zonder adres): geblokkeerd, behalve bij een lokale socket (``AF_UNIX``, zoals de
#: socketpair waarmee asyncio zichzelf wekt).
_SOCKET_METHODS = ("connect", "connect_ex", "sendto", "sendmsg", "send", "sendall")
_RESOLVERS = ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr")
_LOCAL_FAMILIES = frozenset({socket.AF_UNIX}) if hasattr(socket, "AF_UNIX") else frozenset()


def _record_hit(what: str) -> NetworkBlocked:
    global _hits
    with _LOCK:
        _hits += 1
    return NetworkBlocked(f"Netwerk geblokkeerd in een test: {what}. Tests maken nooit een echte verbinding.")


def _describe(address: Any) -> str:
    if isinstance(address, tuple) and len(address) >= 2:
        return f"{address[0]}:{address[1]}"
    if isinstance(address, (str, bytes)):
        return "een lokale socket"
    return "een bestaande verbinding"


def _blocked_method(name: str, original: Callable[..., Any]) -> Callable[..., Any]:
    def blocked(self: socket.socket, *args: Any, **kwargs: Any) -> Any:
        has_address = name in ("connect", "connect_ex", "sendto") or (name == "sendmsg" and len(args) >= 4)
        if not has_address and self.family in _LOCAL_FAMILIES:
            return original(self, *args, **kwargs)
        if name in ("connect", "connect_ex"):
            address = args[0] if args else kwargs.get("address")
        elif has_address:
            address = args[-1]
        else:
            address = None
        raise _record_hit(f"{name} naar {_describe(address)}")

    blocked.__name__ = name
    return blocked


def _blocked_resolver(name: str) -> Callable[..., Any]:
    def blocked(*args: Any, **kwargs: Any) -> Any:
        host = args[0] if args else kwargs.get("host", "?")
        raise _record_hit(f"{name}({host!r})")

    blocked.__name__ = name
    return blocked


def _activate() -> int:
    global _depth
    with _LOCK:
        if _depth == 0:
            for name in _SOCKET_METHODS:
                original = getattr(socket.socket, name)
                _originals[(socket.socket, name)] = (name in vars(socket.socket), original)
                setattr(socket.socket, name, _blocked_method(name, original))
            for name in _RESOLVERS:
                _originals[(socket, name)] = (True, getattr(socket, name))
                setattr(socket, name, _blocked_resolver(name))
        _depth += 1
        return _hits


def _deactivate() -> None:
    global _depth
    with _LOCK:
        _depth -= 1
        if _depth == 0:
            for (owner, name), (own, original) in _originals.items():
                if own:
                    setattr(owner, name, original)
                else:  # geërfd van _socket.socket: de eigen kopie weer weghalen, zodat alles is zoals het was
                    delattr(owner, name)
            _originals.clear()


@contextmanager
def no_network() -> Iterator[None]:  # socket-verbindingen geven NetworkBlocked
    """Zet een slot op het netwerk zolang het blok loopt (ook genest; het buitenste blok haalt het weg).

    Binnen het blok geeft elke verbinding (``connect``, ``connect_ex``, ``sendto``, ``sendmsg``) en elk opzoeken van
    een naam (``getaddrinfo`` en verwanten) ``NetworkBlocked``. Is het slot in het blok geraakt, dan gooit het
    verlaten van het blok ``NetworkBlocked``, ook als de fout onderweg is weggevangen of door een andere fout is
    vervangen.
    """
    hits_before = _activate()
    try:
        yield
    except NetworkBlocked:
        raise
    except (KeyboardInterrupt, SystemExit, GeneratorExit):
        raise
    except BaseException as exc:
        if _hits > hits_before:
            raise NetworkBlocked(
                "Het netwerkslot is geraakt; de fout werd daarna vervangen door: " + type(exc).__name__
            ) from exc
        raise
    else:
        if _hits > hits_before:
            raise NetworkBlocked(
                f"Het netwerkslot is {_hits - hits_before} keer geraakt in dit blok, ook al werd de fout opgevangen."
            )
    finally:
        _deactivate()


# ---------------------------------------------------------------------------------------------------------------
# De nep-gateway
# ---------------------------------------------------------------------------------------------------------------

#: Zoveel herhalingen na een tijdelijke storing (gelijk aan ``temporary_retries["mock"]``) en zoveel mislukte
#: uitvoeringen per vraag (``failed_output_attempts``), zoals de standaard van ``JobConfig``.
SCRIPTED_TEMPORARY_RETRIES = 2
SCRIPTED_FAILED_OUTPUT_ATTEMPTS = 3
_TEMPORARY = ("temporary", "temporary_not_sent", "temporary_outcome_unknown")


class ScriptedGatewayError(RuntimeError):
    """De nep-gateway stopt zoals de echte gateway: ``block_reason`` is dezelfde reden (``JOB_STATUS_REASONS``)."""

    def __init__(self, block_reason: str, message: str, *, call_id: int | None = None,
                 detail: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.block_reason = block_reason
        self.cause = ""
        self.call_id = call_id
        self.detail = dict(detail or {})


def _fake_call_id(kind: str, key: str, digest: str, attempt_no: int) -> int:
    """Een vast positief nummer per aanroep (48 bits), zonder rij in ``provider_calls``."""
    return int(sha256_text(f"{kind}|{key}|{digest}|{attempt_no}")[:12], 16) or 1


class ScriptedGateway:  # nep-gateway voor stap-tests: geen grootboek
    """Een gateway voor stap-tests zonder database (ontwerp §4.5).

    ``calls`` bevat elke vraag als ``(soort, purpose, sequence, request)``, in volgorde. ``call_id`` van een resultaat
    is een vast nep-nummer zonder rij in ``provider_calls``: zet het niet in een kolom die naar ``provider_calls``
    verwijst (``qa_results.provider_call_id``), of geef ``call_id_for`` een functie die een echte rij maakt
    (bijvoorbeeld met ``tests/schema_rows.py``) en het nummer daarvan teruggeeft.
    """

    def __init__(self, responders: Mapping[str, Responder], *, model: str = "mock-test-1",
                 faults: FaultScript | None = None) -> None:  # beelden: paint(); vision/tekst: de responder van request.task
        self.model = model
        self.faults = faults
        self.calls: list[tuple[str, str, int, Any]] = []
        #: Optioneel: ``(soort, request, context, response) -> call_id`` voor een echte grootboekrij in een test.
        self.call_id_for: Callable[[str, Any, CallContext, ProviderResponse], int] | None = None
        #: Optioneel: de fout per ``block_reason``, aangeroepen als ``cls(melding, call_id=..., detail=...)``; zo kan
        #: een stap-test de ``GatewayError``-klassen van ``engine/context.py`` laten gooien (die deze laag niet mag
        #: importeren). Zonder een klasse voor een reden: ``ScriptedGatewayError``.
        self.error_types: Mapping[str, Callable[..., BaseException]] = {}
        self._providers = {
            "text": MockTextProvider(model=model, responders=responders, faults=faults),
            "vision": MockVisionProvider(model=model, responders=responders, faults=faults),
            "image": MockImageProvider(model=model, faults=faults),
        }
        self._done: dict[tuple[str, str, str], GatewayResult] = {}
        self._attempts: dict[tuple[str, str, str], int] = {}
        self._rejected: set[str] = set()

    def text(self, request: TextRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult:
        if not isinstance(request, TextRequest):
            raise TypeError("text() verwacht een TextRequest.")
        return self._call("text", request, role, purpose, sequence)

    def image(self, request: ImageRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult:
        if not isinstance(request, ImageRequest):
            raise TypeError("image() verwacht een ImageRequest.")
        return self._call("image", request, role, purpose, sequence)

    def vision(self, request: VisionRequest, *, role: str, purpose: str, sequence: int = 0) -> GatewayResult:
        if not isinstance(request, VisionRequest):
            raise TypeError("vision() verwacht een VisionRequest.")
        return self._call("vision", request, role, purpose, sequence)

    def _send(self, kind: str, request: Any, context: CallContext) -> ProviderResponse:
        provider = self._providers[kind]
        if kind == "text":
            return provider.complete(request, context)
        if kind == "vision":
            return provider.judge(request, context)
        return provider.generate(request, context)

    @staticmethod
    def _shape_problem(kind: str, request: Any, response: ProviderResponse) -> str:
        if kind == "text" and request.json_schema is not None and response.data is None:
            return "Het antwoord is geen JSON."
        if kind == "vision":
            problems = vision_shape_problems(response.data, request)
            if problems:
                return " ".join(problems)
        return ""

    def _error(self, reason: str, message: str, *, call_id: int | None = None,
               detail: Mapping[str, Any] | None = None) -> BaseException:
        factory = self.error_types.get(reason)
        if factory is None:
            return ScriptedGatewayError(reason, message, call_id=call_id, detail=detail)
        return factory(message, call_id=call_id, detail=dict(detail or {}))

    def _call(self, kind: str, request: Any, role: str, purpose: str, sequence: int) -> GatewayResult:
        if not isinstance(role, str) or not role.strip() or not isinstance(purpose, str) or not purpose.strip():
            raise ValueError("role en purpose mogen niet leeg zijn.")
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
            raise ValueError("sequence moet een heel getal van 0 of meer zijn.")
        self.calls.append((kind, purpose, sequence, request))
        key = f"scripted/{request.metadata.get('target') or '-'}/{purpose}/{sequence}"
        digest = request_hash(request)
        if digest in self._rejected:
            raise self._error("provider_rejected", "Deze vraag is eerder geweigerd; hij gaat niet opnieuw.")
        done = self._done.get((kind, key, digest))
        if done is not None:
            return replace(done, reused=True)
        temporary_left = SCRIPTED_TEMPORARY_RETRIES
        failed = 0
        while True:
            attempt_no = self._attempts.get((kind, key, digest), 0) + 1
            self._attempts[(kind, key, digest)] = attempt_no
            context = CallContext(key, purpose, attempt_no, role, digest)
            faults = self.faults
            if faults is not None and faults.match("crash_before_send", request.task, request.metadata, context):
                raise SimulatedCrash("crash_before_send")
            try:
                response = self._send(kind, request, context)
            except ProviderError as exc:
                if exc.kind in _TEMPORARY and temporary_left > 0:
                    temporary_left -= 1
                    continue
                reason = "provider_unavailable" if exc.kind in _TEMPORARY else "provider_needs_human"
                raise self._error(reason, f"De (mock)provider gaf een fout: {exc}",
                                  detail={"failure_kind": exc.kind}) from None
            if faults is not None and faults.match("crash_after_send", request.task, request.metadata, context):
                raise SimulatedCrash("crash_after_send")
            if response.outcome in ("refusal", "blocked"):
                self._rejected.add(digest)
                raise self._error("provider_rejected", f"De (mock)provider weigerde ({response.outcome}).",
                                  detail={"outcome": response.outcome})
            problem = "" if response.outcome in ("ok", "image") else f"uitkomst {response.outcome}"
            if not problem:
                problem = self._shape_problem(kind, request, response)
            if problem:
                failed += 1
                if failed < SCRIPTED_FAILED_OUTPUT_ATTEMPTS:
                    continue
                raise self._error("provider_needs_human",
                                  f"{failed} mislukte uitvoeringen voor dezelfde vraag: {problem}",
                                  detail={"outcome": response.outcome})
            call_id = (self.call_id_for(kind, request, context, response) if self.call_id_for is not None
                       else _fake_call_id(kind, key, digest, attempt_no))
            result = GatewayResult(
                response=response,
                call_id=call_id,
                reused=False,
                is_mock=True,
                requested_model=self.model,
                served_model=response.served_model,
                fallback_used=False,
                attempt_no=attempt_no,
            )
            self._done[(kind, key, digest)] = result
            return result
