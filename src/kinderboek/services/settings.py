"""Instellingen uit de omgeving: de schakelaar voor betaalde aanroepen, de sleutels en wat een adapter tegenhoudt.

Regels (spec 04 §6.3, ontwerp §4.5):

- **Betaalde aanroepen staan standaard uit.** Alleen ``KINDERBOEK_PAID_CALLS`` met precies de waarde ``1`` zet ze
  aan; ``true``, ``yes``, ``" 1"``, ``01`` of ``"1\\n"`` niet. Een sleutel in de omgeving is nooit genoeg.
- **Sleutels** komen alleen uit de omgeving (of een ``.env``-bestand): ``ANTHROPIC_API_KEY``, ``GEMINI_API_KEY`` en
  ``OPENAI_API_KEY``, alle drie met dezelfde regels. Een sleutel moet bestaan, niet leeg zijn en alleen zichtbare gewone
  tekens bevatten (geen spaties, regeleinden of letters met accenten). Geen melding, foutmelding of weergave toont ooit
  (een deel van) een sleutel; meldingen noemen alleen de naam van de variabele.
- **Variabelen die een echte adapter tegenhouden** (``refusals``): ``ANTHROPIC_CUSTOM_HEADERS`` of
  ``OPENAI_CUSTOM_HEADERS`` gezet; ``GOOGLE_GENAI_HTTP_CLIENT`` met een andere waarde dan leeg, ``auto`` of ``httpx2``.
- **Waarschuwingen** (``warnings``): een ander adres in ``ANTHROPIC_BASE_URL``, ``GOOGLE_GEMINI_BASE_URL`` of
  ``OPENAI_BASE_URL`` (de adapter gebruikt toch het officiële adres); ``GOOGLE_API_KEY`` naast of in plaats van
  ``GEMINI_API_KEY``; ``ANTHROPIC_LOG`` of ``OPENAI_LOG`` aan (schrijft gegevens van opdrachten in het logboek);
  ``OPENAI_ORG_ID`` of ``OPENAI_PROJECT_ID`` gezet (bepaalt wie de rekening krijgt); een sleutel met een ongeldige vorm;
  de schakelaar met een andere waarde dan ``1``.

De andere variabelen uit spec 04 §6.3 zet de adapter zelf buiten werking; de proxyvariabelen blijven met rust.

Welke variabelen OpenAI kent, is op 26-12-2026 nagelezen in het pakket ``openai`` 3.76.1 (alleen gelezen, niet
geïnstalleerd). De gewone client neemt daar ook ``OPENAI_ADMIN_KEY``, ``OPENAI_ORG_ID``, ``OPENAI_PROJECT_ID`` en
``OPENAI_WEBHOOK_SECRET`` uit de omgeving over als de aanroep ze niet zelf meegeeft; de adapter (SV2) geeft daarom sleutel,
adres, organisatie en project altijd uitdrukkelijk mee. Gebruikt SV2 een andere versie, dan hoort deze lijst opnieuw te
worden nagelezen.

``.env`` lezen gebeurt hier met een eigen kleine lezer (O-9): ``NAAM=waarde`` per regel, ``#`` voor commentaar,
eventueel ``export`` ervoor en aanhalingstekens om de waarde. De echte omgeving gaat altijd voor.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

PAID_CALLS_ENV = "KINDERBOEK_PAID_CALLS"  # alleen exact "1"
KEY_ENVS = {"anthropic": "ANTHROPIC_API_KEY", "google": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY"}

#: De officiële adressen; staat er iets anders in de variabele, dan meldt de controle het.
OFFICIAL_BASE_URLS: Mapping[str, str] = {
    "ANTHROPIC_BASE_URL": "https://api.anthropic.com",
    "GOOGLE_GEMINI_BASE_URL": "https://generativelanguage.googleapis.com",
    "OPENAI_BASE_URL": "https://api.openai.com/v1",
}
_ALLOWED_HTTP_CLIENTS = ("", "auto", "httpx2")
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_COMMENT = re.compile(r"\s#")


@dataclass(frozen=True)
class EnvironmentCheck:
    """Wat de omgeving toestaat; bevat nooit een sleutel, alleen of hij er (geldig) is."""

    paid_calls_enabled: bool
    credentials: Mapping[str, bool]  # provider -> sleutel aanwezig en geldig van vorm
    refusals: tuple[str, ...]  # NL: variabelen waardoor een echte adapter niet start (spec 04 §6.3)
    warnings: tuple[str, ...]


class _Environment(dict):
    """De omgeving als woordenboek; laat bij weergave alleen de namen zien, nooit een waarde (sleutels!)."""

    def __repr__(self) -> str:
        return f"<omgeving: {len(self)} variabelen, waarden verborgen>"

    __str__ = __repr__


def _key_problem(value: str | None) -> str:
    """Wat er mis is met een sleutel, als Nederlandse zin zonder de sleutel zelf; leeg = in orde."""
    if value is None:
        return "ontbreekt"
    if value == "":
        return "is leeg"
    if any(not 0x21 <= ord(char) <= 0x7E for char in value):
        return "bevat tekens die niet in een sleutel horen (spaties, regeleinden of letters met accenten)"
    return ""


def api_key(provider: str, env: Mapping[str, str]) -> str:  # ValueError (NL); toont hem nooit
    """De sleutel van een provider uit ``env``, na de controle van de vorm.

    ``ValueError`` met de naam van de variabele (nooit de waarde) als hij ontbreekt, leeg is of verkeerde tekens
    bevat, en bij een onbekende provider.
    """
    if provider not in KEY_ENVS:
        raise ValueError(f"Onbekende provider {provider!r}: sleutels bestaan alleen voor "
                         + ", ".join(sorted(KEY_ENVS)) + ".")
    if not isinstance(env, Mapping):
        raise TypeError("api_key verwacht de omgeving als woordenboek.")
    name = KEY_ENVS[provider]
    value = env.get(name)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{name} is geen tekst.")
    problem = _key_problem(value)
    if problem:
        raise ValueError(f"De sleutel {name} {problem}. Zet hem in de omgeving of in .env (nooit in de code).")
    return value  # type: ignore[return-value]


def check_environment(env: Mapping[str, str]) -> EnvironmentCheck:
    """Lees uit ``env`` wat een echte aanroep toestaat. Doet zelf niets met het netwerk."""
    if not isinstance(env, Mapping):
        raise TypeError("check_environment verwacht de omgeving als woordenboek.")

    def get(name: str) -> str | None:
        value = env.get(name)
        return value if isinstance(value, str) else None

    refusals: list[str] = []
    warnings: list[str] = []

    if get("ANTHROPIC_CUSTOM_HEADERS") is not None:
        refusals.append(
            "ANTHROPIC_CUSTOM_HEADERS is gezet: die voegt koppen toe aan elk verzoek en is via de aanroep niet uit "
            "te zetten. Haal de variabele weg voordat de Claude-adapter mag starten."
        )
    if get("OPENAI_CUSTOM_HEADERS") is not None:
        refusals.append(
            "OPENAI_CUSTOM_HEADERS is gezet: die voegt koppen toe aan elk verzoek en is via de aanroep niet uit te "
            "zetten. Haal de variabele weg voordat de OpenAI-adapter mag starten."
        )
    client = get("GOOGLE_GENAI_HTTP_CLIENT")
    if client is not None and client not in _ALLOWED_HTTP_CLIENTS:
        refusals.append(
            "GOOGLE_GENAI_HTTP_CLIENT kiest een andere HTTP-onderlaag dan httpx2; de Google-adapter start pas als de "
            "variabele leeg is of 'auto' of 'httpx2' zegt."
        )

    for name, official in OFFICIAL_BASE_URLS.items():
        value = get(name)
        if value and value.rstrip("/") != official:
            warnings.append(f"{name} wijst naar een ander adres; de adapter gebruikt toch het officiële adres.")
    if get("GOOGLE_API_KEY") is not None:
        if get("GEMINI_API_KEY") is not None:
            warnings.append("GOOGLE_API_KEY en GEMINI_API_KEY zijn allebei gezet; de adapter gebruikt alleen "
                            "GEMINI_API_KEY.")
        else:
            warnings.append("GOOGLE_API_KEY is gezet, maar de adapter gebruikt alleen GEMINI_API_KEY.")
    if get("ANTHROPIC_LOG"):
        warnings.append("ANTHROPIC_LOG staat aan: het pakket kan opdrachten volledig in het logboek schrijven. "
                        "Nooit aan met echte klantgegevens.")
    if get("OPENAI_LOG"):
        warnings.append("OPENAI_LOG staat aan: het pakket kan gegevens van opdrachten in het logboek schrijven. "
                        "Nooit aan met echte klantgegevens.")
    for name in ("OPENAI_ORG_ID", "OPENAI_PROJECT_ID"):
        if get(name):
            warnings.append(f"{name} is gezet: dat bepaalt bij welke organisatie of welk project van OpenAI de kosten "
                            "komen. De adapter gebruikt alleen wat bij de sleutel zelf hoort.")
    paid = get(PAID_CALLS_ENV)
    if paid not in (None, "", "1"):
        warnings.append(f"{PAID_CALLS_ENV} staat niet op precies 1; betaalde aanroepen blijven uit.")

    credentials: dict[str, bool] = {}
    for provider, name in KEY_ENVS.items():
        value = env.get(name)
        problem = _key_problem(value) if (value is None or isinstance(value, str)) else "is geen tekst"
        credentials[provider] = not problem
        if value is not None and problem:
            warnings.append(f"De sleutel {name} {problem}.")

    return EnvironmentCheck(
        paid_calls_enabled=paid == "1",
        credentials=credentials,
        refusals=tuple(refusals),
        warnings=tuple(warnings),
    )


def _parse_dotenv(path: Path) -> dict[str, str]:
    """``NAAM=waarde`` per regel. Witruimte om een waarde zonder aanhalingstekens hoort er niet bij (zoals in elke
    ``.env``-lezer); tussen aanhalingstekens blijft de waarde letterlijk (dus ``" 1"`` blijft ``" 1"``)."""
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(".env is geen geldige UTF-8-tekst.") from None  # zonder de bytes zelf (sleutels!)
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export ") or line.startswith("export\t"):
            line = line[len("export"):].lstrip()
        if "=" not in line:
            raise ValueError(f".env regel {number}: geen '=' (verwacht NAAM=waarde).")
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip()
        if not _NAME.fullmatch(name):
            raise ValueError(f".env regel {number}: ongeldige naam van een variabele.")
        if value[:1] in ("'", '"'):
            quote = value[0]
            end = value.find(quote, 1)
            rest = value[end + 1:].strip() if end != -1 else ""
            if end == -1:
                raise ValueError(f".env regel {number}: aanhalingsteken niet gesloten.")
            if rest and not rest.startswith("#"):
                raise ValueError(f".env regel {number}: na het sluitende aanhalingsteken mag alleen commentaar staan.")
            value = value[1:end]
        else:
            comment = _COMMENT.search(value)  # " # ..." of "\t# ..." achter de waarde is commentaar
            if comment is not None:
                value = value[:comment.start()].rstrip()
        values[name] = value
    return values


def read_environment(env: Mapping[str, str] | None = None, *, dotenv_path: Path | None = None) -> dict[str, str]:  # echte omgeving gaat vóór .env
    """De omgeving plus wat in ``dotenv_path`` staat; een variabele uit de echte omgeving wint altijd.

    ``env=None`` = ``os.environ``. Zonder ``dotenv_path`` wordt geen bestand gelezen; bestaat het bestand niet, dan
    alleen de omgeving. Een fout in het bestand geeft een ``ValueError`` met het regelnummer, nooit de inhoud.
    Het resultaat laat bij weergave (``repr``) geen waarden zien.
    """
    base = dict(os.environ if env is None else env)
    merged = _Environment()
    if dotenv_path is not None:
        path = Path(dotenv_path)
        if path.is_file():
            for name, value in _parse_dotenv(path).items():
                if name not in base:
                    merged[name] = value
    merged.update(base)
    return merged
