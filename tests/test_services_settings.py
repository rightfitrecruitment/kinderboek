"""Omgeving, sleutels, prijzen en het netwerkslot (pakket SV1; spec 04 §3.1, §6.3, §6.4; ontwerp §4.5).

Alle sleutels hier zijn verzonnen en hebben alleen de vorm van een sleutel. Deze tests maken geen enkele verbinding:
``test_no_network_blocks_sockets`` laat juist zien dat elke poging daartoe faalt.
"""

from __future__ import annotations

import http.client
import importlib
import importlib.util
import json
import os
import random
import socket
import urllib.request
from pathlib import Path

import pytest

from kinderboek.services.mock import MockImageProvider, MockTextProvider, MockVisionProvider
from kinderboek.services.pricing import (
    IMAGE_TOKENS_BOUND,
    REQUEST_OVERHEAD_TOKENS,
    VISION_OUTPUT_TOKENS,
    Price,
    PriceTable,
    actual_micros,
    estimate_image_micros,
    estimate_text_micros,
    estimate_vision_micros,
)
from kinderboek.services.settings import (
    KEY_ENVS,
    OFFICIAL_BASE_URLS,
    PAID_CALLS_ENV,
    api_key,
    check_environment,
    read_environment,
)
from kinderboek.services.testing import NetworkBlocked, no_network
from kinderboek.services.types import (
    CallContext,
    ImageInput,
    ImageRequest,
    Message,
    ProviderError,
    TextRequest,
    Usage,
    VisionCheck,
    VisionRequest,
    encode_input,
    request_hash,
    scrub_secrets,
)

#: Verzonnen sleutels met de vorm van een echte (nooit een echte sleutel).
FAKE_ANTHROPIC = "sk-ant-test0-" + "Zq" * 20
FAKE_GOOGLE = "AIza" + "Yw" * 17 + "X"
FAKE_OPENAI = "sk-proj-test0-" + "Kv" * 20

#: Een kopie van de vorm van de standaard ``pricing@0.1`` (pakket ST), met de bedragen van spec 04 §2.4 en §3.1.
PRICING_STANDARD = {
    "key": "pricing",
    "version": "0.1",
    "status": "provisional",
    "source": "docs/specs/04-externe-diensten.md §2.4 en §3.1",
    "data": {
        "currency": "USD",
        "unit": "micro_usd",
        "unit_note": "Bedragen in miljoenste dollars.",
        "price_ref_format": "pricing@<versie van dit bestand>:<provider>:<model>",
        "prices": [
            {"provider": "anthropic", "model": "claude-opus-5-5", "status": "verified",
             "input_micros_per_mtok": 4_000_000, "output_micros_per_mtok": 20_000_000, "image_micros": {},
             "source": "spec 04 §3.1", "checked_on": "2026-12-18"},
            {"provider": "anthropic", "model": "claude-sonnet-5-5", "status": "verified",
             "input_micros_per_mtok": 2_000_000, "output_micros_per_mtok": 10_000_000, "image_micros": {},
             "source": "spec 04 §3.1", "checked_on": "2026-12-18"},
            {"provider": "anthropic", "model": "claude-fable-5-2", "status": "verified",
             "input_micros_per_mtok": 8_000_000, "output_micros_per_mtok": 40_000_000, "image_micros": {},
             "source": "spec 04 §3.1", "checked_on": "2026-12-18"},
            {"provider": "google", "model": "gemini-nano-banana-3", "status": "unverified",
             "input_micros_per_mtok": None, "output_micros_per_mtok": 30_000_000,
             "image_micros": {"1K": 33_600, "2K": 50_400, "4K": 113_400, "8K": 340_200},
             "source": "spec 04 §2.4 (niet bevestigd)", "checked_on": "2026-12-18"},
        ],
        "not_priced": [{"provider": "anthropic", "model": "claude-haiku-5-5", "reason": "prijs per staffel",
                        "source": "spec 04 §3.1", "checked_on": "2026-12-18"}],
        "not_included": ["Korting voor batch en cache: een schatting zonder korting is een bovengrens."],
    },
}
#: Een verzonnen beeldmodel mét invoerprijs, om de schatting van een beeld door te rekenen (geen echt model).
FICTIONAL_IMAGE_PRICE = Price(provider="google", model="fictief-beeldmodel", status="unverified",
                              input_micros_per_mtok=2_000_000, output_micros_per_mtok=30_000_000,
                              image_micros={"1K": 33_600, "2K": 50_400, "4K": 113_400},
                              source="verzonnen voor deze test", price_ref="test:google:fictief-beeldmodel")
#: Zoveel beeldtokens per formaat (spec 04 §2.4): de prijs per beeld is precies dit maal de uitvoerprijs.
IMAGE_OUTPUT_TOKENS = {"1K": 1120, "2K": 1680, "4K": 3780}


def _png() -> bytes:
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (200, 120, 40)).save(buffer, format="PNG")
    return buffer.getvalue()


def _image_input(label="SPREAD:3") -> ImageInput:
    return ImageInput.from_bytes(_png(), mime_type="image/png", label=label)


# ---------------------------------------------------------------------------------------------------------------
# Acceptatie (ontwerp §9.3, pakket SV1)
# ---------------------------------------------------------------------------------------------------------------


def test_paid_calls_only_exact_1(monkeypatch):
    assert check_environment({}).paid_calls_enabled is False  # standaard uit
    assert check_environment({PAID_CALLS_ENV: "1"}).paid_calls_enabled is True
    for value in ("true", "True", "yes", "on", "aan", " 1", "1 ", "01", "1\n", "\t1", "1.0", "+1", "１", "١",
                  "0", "2", "-1", "1\x00", "false", ""):
        check = check_environment({PAID_CALLS_ENV: value})
        assert check.paid_calls_enabled is False, repr(value)
        if value:  # wie iets anders dan 1 zet, krijgt te horen dat betaalde aanroepen uit blijven
            assert any(PAID_CALLS_ENV in warning for warning in check.warnings), repr(value)
    assert check_environment({PAID_CALLS_ENV: 1}).paid_calls_enabled is False  # geen tekst: uit
    # een sleutel is nooit genoeg
    keys = {"ANTHROPIC_API_KEY": FAKE_ANTHROPIC, "GEMINI_API_KEY": FAKE_GOOGLE}
    check = check_environment(keys)
    # V2-BEELD (ronde 5a): OpenAI is de derde dienst met een sleutel (ontwerp §17.6); zonder sleutel staat er False.
    assert check.paid_calls_enabled is False
    assert dict(check.credentials) == {"anthropic": True, "google": True, "openai": False}
    assert check_environment({**keys, PAID_CALLS_ENV: "1"}).paid_calls_enabled is True
    # ook via de echte omgeving (os.environ)
    for value, expected in (("1", True), ("true", False), (" 1", False), ("01", False), ("1\n", False)):
        monkeypatch.setenv(PAID_CALLS_ENV, value)
        assert check_environment(read_environment()).paid_calls_enabled is expected, repr(value)
    monkeypatch.delenv(PAID_CALLS_ENV)
    assert check_environment(read_environment()).paid_calls_enabled is False
    # de mocks kosten niets en vragen geen schakelaar
    request = TextRequest(task="story_concept", system="Fictief.", messages=(Message("user", "Hallo"),))
    provider = MockTextProvider(model="mock-writer-1", responders={"story_concept": lambda r, c: {"ok": True}})
    context = CallContext("p1/story_concept/-/concept/0", "concept", 1, "writer", request_hash(request))
    assert provider.estimate_cost_micros(request) == 0 and provider.complete(request, context).cost_micros == 0


def test_key_format_checked_never_shown(capsys):
    env = {"ANTHROPIC_API_KEY": FAKE_ANTHROPIC, "GEMINI_API_KEY": FAKE_GOOGLE}
    assert api_key("anthropic", env) == FAKE_ANTHROPIC
    assert api_key("google", env) == FAKE_GOOGLE
    # V2-BEELD (ronde 5a): OPENAI_API_KEY erbij, letterlijk uit ontwerp §4.5; de twee andere namen veranderen nooit
    assert KEY_ENVS == {"anthropic": "ANTHROPIC_API_KEY", "google": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY"}

    shown: list[str] = []
    bad_keys = [FAKE_ANTHROPIC + "\n", " " + FAKE_ANTHROPIC, FAKE_ANTHROPIC + " ", FAKE_ANTHROPIC[:20] + "é" + "Zq" * 5,
                FAKE_ANTHROPIC[:20] + "\t" + "Zq" * 5, FAKE_ANTHROPIC + "\u200b", FAKE_ANTHROPIC + "\x00", ""]
    for bad in bad_keys:
        bad_env = {"ANTHROPIC_API_KEY": bad, "GEMINI_API_KEY": FAKE_GOOGLE}
        with pytest.raises(ValueError) as info:
            api_key("anthropic", bad_env)
        assert "ANTHROPIC_API_KEY" in str(info.value)
        check = check_environment(bad_env)
        assert check.credentials["anthropic"] is False and check.credentials["google"] is True
        assert any("ANTHROPIC_API_KEY" in warning for warning in check.warnings)
        shown += [str(info.value), repr(info.value), repr(check), *check.warnings]
    for missing_env in ({}, {"GEMINI_API_KEY": FAKE_GOOGLE}):
        with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
            api_key("anthropic", missing_env)
        assert check_environment(missing_env).credentials["anthropic"] is False
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        api_key("google", {"GEMINI_API_KEY": FAKE_GOOGLE + "\n"})
    # V2-BEELD (ronde 5a): "openai" was hier het voorbeeld van een onbekende dienst; die bestaat nu wel
    for unknown in ("onbekend", "OpenAI", "", "mock", "\ud800"):
        with pytest.raises(ValueError, match="Onbekende provider") as info:
            api_key(unknown, env)
        shown.append(str(info.value))
        assert str(info.value).encode("utf-8")

    # nergens de sleutel: niet in meldingen, niet in weergaven van de omgeving of de controle
    environment = read_environment(env)
    shown += [repr(environment), str(environment), f"{environment}", "%r" % (environment,), repr(check_environment(env))]
    # een fout van een provider waarin de sleutel stond, wordt opgeschoond (spec 04 §5.7)
    error = ProviderError("stop_and_ask_human", {"type": "authentication_error", "status": 401,
                                                 "message": f"invalid x-api-key: {FAKE_ANTHROPIC}; key={FAKE_GOOGLE}"},
                          possibly_paid=False)
    shown += [str(error), repr(error), json.dumps(error.error)]
    # een sleutel zonder herkenbare vorm verdwijnt als de adapter hem meegeeft
    shown.append(scrub_secrets("mislukt: geheim-zonder-vorm-123", secrets=("geheim-zonder-vorm-123",)))
    captured = capsys.readouterr()
    shown += [captured.out, captured.err]
    everything = "\n".join(shown)
    for secret in (FAKE_ANTHROPIC, FAKE_GOOGLE, FAKE_ANTHROPIC[:20], "Zq" * 5, "Yw" * 5, "geheim-zonder-vorm"):
        assert secret not in everything, secret


def test_openai_key_follows_the_same_rules(capsys):
    """Voor de drie sleutels gelden letterlijk dezelfde regels en meldingen; alleen de naam van de variabele verschilt."""
    good = {"anthropic": FAKE_ANTHROPIC, "google": FAKE_GOOGLE, "openai": FAKE_OPENAI}
    assert set(good) == set(KEY_ENVS)
    env = {KEY_ENVS[provider]: key for provider, key in good.items()}
    assert {provider: api_key(provider, env) for provider in good} == good
    assert dict(check_environment(env).credentials) == dict.fromkeys(good, True)
    assert check_environment(env).warnings == () and check_environment(env).paid_calls_enabled is False

    shown: list[str] = [repr(check_environment(env)), repr(read_environment(env))]
    cases = {
        "spatie ervoor": lambda key: " " + key, "spatie erachter": lambda key: key + " ",
        "regeleinde": lambda key: key + "\n", "Windows-regeleinde": lambda key: key + "\r\n",
        "tab": lambda key: key[:20] + "\t" + key[20:], "accent": lambda key: key[:20] + "é" + key[20:],
        "onzichtbaar": lambda key: key + "\u200b", "nul": lambda key: key + "\x00", "half teken": lambda key: key + "\ud800",
        "leeg": lambda key: "", "ontbreekt": None, "geen tekst": lambda key: 12345,
    }
    for name, damage in cases.items():
        told = {}
        for provider, key in good.items():
            variable = KEY_ENVS[provider]
            broken = {k: v for k, v in env.items() if k != variable}
            if damage is not None:
                broken[variable] = damage(key)
            with pytest.raises(ValueError) as info:
                api_key(provider, broken)
            check = check_environment(broken)
            assert dict(check.credentials) == {other: other != provider for other in good}, (name, provider)
            assert check.refusals == ()
            told[provider] = tuple(line.replace(variable, "SLEUTEL") for line in (str(info.value), *check.warnings))
            assert all("SLEUTEL" in line for line in told[provider])
            shown += [str(info.value), repr(info.value), repr(check), *check.warnings]
        assert told["openai"] == told["anthropic"] == told["google"], name

    # niets toont (een deel van) een sleutel, ook geen fout van de dienst zelf waarin hij stond
    error = ProviderError("stop_and_ask_human", {"type": "invalid_api_key", "status": 401,
                                                 "message": f"Incorrect API key provided: {FAKE_OPENAI}."},
                          possibly_paid=False)
    shown += [str(error), repr(error), json.dumps(error.error)]
    captured = capsys.readouterr()
    everything = "\n".join([*shown, captured.out, captured.err])
    for secret in (*good.values(), "Kv" * 4, "Zq" * 4, "Yw" * 4, FAKE_OPENAI[:14], "12345"):
        assert secret not in everything, secret


def test_openai_variables_are_checked_too():
    """De variabelen die het pakket openai 3.76.1 zelf uit de omgeving leest (nagelezen op 26-12-2026)."""
    assert OFFICIAL_BASE_URLS["OPENAI_BASE_URL"] == "https://api.openai.com/v1"
    # een ander adres: melden, zoals bij de twee andere diensten, zonder het adres te herhalen
    for other in ("https://api.openai.com", "https://api.openai.com/v2", "http://127.0.0.1:9/nep-adres"):
        check = check_environment({"OPENAI_BASE_URL": other})
        assert check.refusals == () and len(check.warnings) == 1
        assert "OPENAI_BASE_URL" in check.warnings[0] and "nep-adres" not in check.warnings[0]
    # extra koppen: weigeren (ook leeg), zoals bij ANTHROPIC_CUSTOM_HEADERS; de inhoud wordt nooit herhaald
    for value in ("X-Test: 1", "", "Authorization: Bearer geheim-123"):
        check = check_environment({"OPENAI_CUSTOM_HEADERS": value})
        assert len(check.refusals) == 1 and "OPENAI_CUSTOM_HEADERS" in check.refusals[0]
        assert "geheim-123" not in repr(check) and check.warnings == ()
    # het logboek van het pakket en wie de rekening krijgt: melden
    for name in ("OPENAI_LOG", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID"):
        check = check_environment({name: "waarde-123"})
        assert check.refusals == () and len(check.warnings) == 1
        assert name in check.warnings[0] and "waarde-123" not in check.warnings[0]
        assert check_environment({name: ""}).warnings == ()
    # wat niets met beelden te maken heeft, geeft geen melding
    quiet = check_environment({"OPENAI_ADMIN_KEY": "x", "OPENAI_WEBHOOK_SECRET": "x"})
    assert quiet.refusals == () and quiet.warnings == ()


def test_refusals():
    assert check_environment({}) == check_environment({"PATH": "/usr/bin"})
    assert check_environment({}).refusals == () and check_environment({}).warnings == ()
    # ANTHROPIC_CUSTOM_HEADERS: gezet (ook leeg) = weigeren; de inhoud wordt nooit herhaald
    for value in ("X-Test: 1", "", "Authorization: Bearer geheim-123"):
        check = check_environment({"ANTHROPIC_CUSTOM_HEADERS": value})
        assert len(check.refusals) == 1 and "ANTHROPIC_CUSTOM_HEADERS" in check.refusals[0]
        assert "geheim-123" not in repr(check)
    # GOOGLE_GENAI_HTTP_CLIENT: alleen leeg, auto of httpx2
    for allowed in ("", "auto", "httpx2"):
        assert check_environment({"GOOGLE_GENAI_HTTP_CLIENT": allowed}).refusals == ()
    for refused in ("httpx", "aiohttp", "requests", "AUTO", " auto", "httpx2 "):
        check = check_environment({"GOOGLE_GENAI_HTTP_CLIENT": refused})
        assert len(check.refusals) == 1 and "GOOGLE_GENAI_HTTP_CLIENT" in check.refusals[0], refused
    both = check_environment({"ANTHROPIC_CUSTOM_HEADERS": "x", "GOOGLE_GENAI_HTTP_CLIENT": "httpx"})
    assert len(both.refusals) == 2

    # een ander adres: melden (de adapter gebruikt toch het officiële), geen weigering; het adres wordt niet herhaald
    for name, official in OFFICIAL_BASE_URLS.items():
        for same in (official, official + "/", ""):
            assert check_environment({name: same}).warnings == (), (name, same)
        check = check_environment({name: "http://127.0.0.1:9/nep-adres"})
        assert check.refusals == () and len(check.warnings) == 1 and name in check.warnings[0]
        assert "nep-adres" not in check.warnings[0]
    # GOOGLE_API_KEY naast of in plaats van GEMINI_API_KEY: melden
    alone = check_environment({"GOOGLE_API_KEY": FAKE_GOOGLE})
    together = check_environment({"GOOGLE_API_KEY": FAKE_GOOGLE, "GEMINI_API_KEY": FAKE_GOOGLE})
    assert len(alone.warnings) == 1 and "GOOGLE_API_KEY" in alone.warnings[0]
    assert alone.credentials["google"] is False  # de adapter leest alleen GEMINI_API_KEY
    assert len(together.warnings) == 1 and "GEMINI_API_KEY" in together.warnings[0]
    assert FAKE_GOOGLE not in repr(alone) + repr(together)
    # ANTHROPIC_LOG aan: melden
    assert len(check_environment({"ANTHROPIC_LOG": "debug"}).warnings) == 1
    assert check_environment({"ANTHROPIC_LOG": ""}).warnings == ()
    # wat de adapter zelf buiten werking zet of met rust laat, geeft geen melding (spec 04 §6.3)
    quiet = {name: "x" for name in (
        "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "SSL_CERT_FILE", "SSL_CERT_DIR",
        "GOOGLE_GENAI_CLIENT_MODE", "GOOGLE_GENAI_REPLAYS_DIRECTORY", "GOOGLE_GENAI_REPLAY_ID",
        "GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_CLOUD_PROJECT", "GOOGLE_GENAI_API_VERSION", "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_PROFILE", "ANTHROPIC_CONFIG_DIR")}
    quiet_check = check_environment(quiet)
    assert quiet_check.refusals == () and quiet_check.warnings == ()
    with pytest.raises(TypeError):
        check_environment([("ANTHROPIC_LOG", "debug")])


def test_dotenv_real_env_wins(tmp_path, monkeypatch):
    dotenv = tmp_path / ".env"
    dotenv.write_text("\n".join([
        "# fictieve waarden, nooit echte sleutels",
        "ANTHROPIC_API_KEY=sk-ant-uit-bestand-AAAA",
        "export GEMINI_API_KEY='AIza-uit-bestand-BBBB'",
        'KINDERBOEK_PAID_CALLS="1"  # bewust aangezet',
        "LEEG=",
        "MET_COMMENTAAR=waarde   # uitleg",
        "MET_TAB=waarde\t# uitleg",
        "MET_HEKJE=abc#def",
        '  SPATIES_IN_AANHALING = " 1"  ',
        "WINDOWS=ja\r",
        "",
    ]), encoding="utf-8")
    real = {"ANTHROPIC_API_KEY": "sk-ant-uit-omgeving-CCCC", "KINDERBOEK_PAID_CALLS": ""}
    env = read_environment(real, dotenv_path=dotenv)
    assert env["ANTHROPIC_API_KEY"] == "sk-ant-uit-omgeving-CCCC"  # de echte omgeving gaat voor
    assert env["KINDERBOEK_PAID_CALLS"] == ""  # ook een lege echte waarde gaat voor: uit
    assert check_environment(env).paid_calls_enabled is False
    assert env["GEMINI_API_KEY"] == "AIza-uit-bestand-BBBB"  # alleen in het bestand
    assert (env["LEEG"], env["MET_COMMENTAAR"], env["MET_TAB"], env["MET_HEKJE"]) == ("", "waarde", "waarde",
                                                                                    "abc#def")
    assert env["SPATIES_IN_AANHALING"] == " 1" and env["WINDOWS"] == "ja"
    assert real == {"ANTHROPIC_API_KEY": "sk-ant-uit-omgeving-CCCC", "KINDERBOEK_PAID_CALLS": ""}  # onaangeroerd
    # zonder echte waarde telt het bestand: "1" daar zet betaalde aanroepen bewust aan, " 1" niet
    assert check_environment(read_environment({}, dotenv_path=dotenv)).paid_calls_enabled is True
    assert check_environment({PAID_CALLS_ENV: env["SPATIES_IN_AANHALING"]}).paid_calls_enabled is False
    # de weergave toont geen waarden
    assert "uit-bestand" not in repr(env) and "uit-omgeving" not in str(env)

    # env=None: de echte omgeving (os.environ), die ook dan voorgaat; os.environ zelf verandert niet
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-uit-os-DDDD")
    from_os = read_environment(dotenv_path=dotenv)
    assert from_os["GEMINI_API_KEY"] == "AIza-uit-os-DDDD"
    assert from_os["ANTHROPIC_API_KEY"] == "sk-ant-uit-bestand-AAAA"
    assert "ANTHROPIC_API_KEY" not in os.environ
    # zonder dotenv_path wordt geen bestand gelezen, ook niet .env in de huidige map
    monkeypatch.chdir(tmp_path)
    assert "ANTHROPIC_API_KEY" not in read_environment({})
    # een bestand dat niet bestaat: alleen de omgeving
    assert read_environment({"A": "1"}, dotenv_path=tmp_path / "bestaat-niet.env") == {"A": "1"}

    # fouten noemen het regelnummer, nooit de inhoud
    for lines, line_no in ((["GOED=1", "sk-ant-geheim-zonder-is-teken"], 2),
                           (["1NAAM=geheim-waarde"], 1),
                           (['SLEUTEL="geheim-niet-gesloten'], 1),
                           (['SLEUTEL="geheim" rommel'], 1)):
        bad = tmp_path / "fout.env"
        bad.write_text("\n".join(lines), encoding="utf-8")
        with pytest.raises(ValueError) as info:
            read_environment({}, dotenv_path=bad)
        assert f"regel {line_no}" in str(info.value) and "geheim" not in str(info.value), lines
    binary = tmp_path / "binair.env"
    binary.write_bytes(b"SLEUTEL=geheim\xff\xfe\n")
    with pytest.raises(ValueError) as info:
        read_environment({}, dotenv_path=binary)
    assert "geheim" not in str(info.value) and info.value.__cause__ is None


def test_estimates_are_upper_bounds():
    table = PriceTable.from_dict(PRICING_STANDARD)
    assert table.version == "0.1"
    opus = table.get("anthropic", "claude-opus-5-5")
    assert opus.price_ref == "pricing@0.1:anthropic:claude-opus-5-5" and opus.is_verified
    assert table.get("anthropic", "claude-haiku-5-5") is None  # bewust zonder prijs: geen schatting, geen aanroep
    assert table.get("google", "bestaat-niet") is None
    assert PriceTable.from_dict(table.to_dict()) == table

    schema = {"type": "object", "properties": {"titel": {"type": "string"}}, "required": ["titel"]}
    dutch = "Mila (4) vindt een gloeiende ster onder de appelboom. Ëen, één, über, café – “citaat” 🌟. "
    text_request = TextRequest(
        task="manuscript_write",
        system="Je schrijft een prentenboek voor een fictief kind. " * 20,
        messages=(Message("user", dutch * 40 + encode_input({"naam": "Mila", "leeftijd": 4})),
                  Message("assistant", "Goed."),
                  Message("user", "Kijk ook naar dit beeld.", images=(_image_input(),))),
        json_schema=schema,
        max_tokens=8000,
    )
    vision_request = VisionRequest(
        task="image_qa",
        images=(_image_input("SPREAD:3"), _image_input("STYLE_MASTER")),
        checks=tuple(VisionCheck(f"VS0{n}", "1.1", f"Klopt eis {n} (ë, é)?", "reject") for n in range(1, 6)),
        context="Spread 3 van een fictief boek. " * 30,
    )
    rng = random.Random(20261220)

    def design_bound(texts: list[str], messages: int, images: int) -> int:
        """De bovengrens van ontwerp §4.5 voor de invoer: tekens / 3 plus de verpakking (onafhankelijk geteld)."""
        return -(-sum(len(text) for text in texts) // 3) + REQUEST_OVERHEAD_TOKENS + 16 * messages + \
            IMAGE_TOKENS_BOUND * images

    def usages(input_tokens: int, max_output: int):
        """Verbruik aan de rand: alles gewoon, alles naar de cache schrijven, alles uit de cache, en willekeurig."""
        yield Usage(input_tokens=input_tokens, output_tokens=max_output)
        yield Usage(input_tokens=2 * input_tokens, output_tokens=max_output)  # zelfs twee keer zoveel invoer
        yield Usage(cache_write_tokens=input_tokens, output_tokens=max_output)
        yield Usage(cache_read_tokens=input_tokens, output_tokens=max_output)
        for _ in range(200):
            first = rng.randint(0, input_tokens)
            second = rng.randint(0, input_tokens - first)
            yield Usage(input_tokens=first, cache_write_tokens=second, cache_read_tokens=input_tokens - first - second,
                        output_tokens=rng.randint(0, max_output))

    texts = [text_request.system, json.dumps(schema), *(message.text for message in text_request.messages)]
    vision_texts = [vision_request.context, *(f"{c.check_id}{c.version}{c.question}{c.severity_on_fail}"
                                              for c in vision_request.checks), "SPREAD:3", "STYLE_MASTER"]
    for model in ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"):
        price = table.get("anthropic", model)
        estimate = estimate_text_micros(price, text_request)
        bound = design_bound(texts, len(text_request.messages), 1)
        for usage in usages(bound, text_request.max_tokens):
            assert actual_micros(price, usage) <= estimate, (model, usage)
        vision_estimate = estimate_vision_micros(price, vision_request)
        vision_bound = design_bound(vision_texts, 1 + len(vision_request.images), len(vision_request.images))
        for usage in usages(vision_bound, VISION_OUTPUT_TOKENS):
            assert actual_micros(price, usage) <= vision_estimate, (model, usage)
        # en de schatting is geen ruwe overschatting zonder grond: hooguit 2× invoer + max_tokens aan uitvoer
        assert estimate <= 2 * actual_micros(price, Usage(input_tokens=2 * bound, output_tokens=8000))

    # een beeld (verzonnen model mét invoerprijs): prijs per beeld + invoer is een bovengrens zolang de uitvoer
    # niet meer tokens telt dan het beeld zelf (spec 04 §2.4: of Google ook denktokens rekent, is onbekend)
    for size, tokens in IMAGE_OUTPUT_TOKENS.items():
        request = ImageRequest(task="scene_art", prompt="Een fictief kind plant een boom. " * 30,
                               references=(_image_input("STYLE_MASTER"),), aspect_ratio="16:9", image_size=size)
        estimate = estimate_image_micros(FICTIONAL_IMAGE_PRICE, request)
        bound = design_bound([request.prompt, "STYLE_MASTER"], 1, 1)
        for usage in usages(bound, 0):
            for output in (0, tokens):
                worst = Usage(input_tokens=usage.input_tokens, cache_write_tokens=usage.cache_write_tokens,
                              cache_read_tokens=usage.cache_read_tokens, output_tokens=output, images_out=1)
                assert actual_micros(FICTIONAL_IMAGE_PRICE, worst, image_size=size) <= estimate, (size, worst)

    # een ontbrekende prijs: weigeren, nooit raden
    banana = table.get("google", "gemini-nano-banana-3")
    image_request = ImageRequest(task="scene_art", prompt="Fictief.", aspect_ratio="16:9", image_size="4K")
    with pytest.raises(ValueError, match="invoerprijs"):
        estimate_image_micros(banana, image_request)  # de invoerprijs van Google is onbekend (spec 04 §2.4)
    with pytest.raises(ValueError, match="1K"):
        estimate_image_micros(opus, ImageRequest(task="scene_art", prompt="x", image_size="1K"))
    no_output = Price("anthropic", "zonder-uitvoerprijs", "unverified", 1_000_000, None, {}, "test", "test:a:b")
    with pytest.raises(ValueError, match="uitvoerprijs"):
        estimate_text_micros(no_output, text_request)
    with pytest.raises(ValueError, match="uitvoerprijs"):
        estimate_vision_micros(no_output, vision_request)
    no_input = Price("anthropic", "zonder-invoerprijs", "unverified", None, 1_000_000, {}, "test", "test:a:c")
    with pytest.raises(ValueError, match="invoerprijs"):
        estimate_text_micros(no_input, text_request)
    with pytest.raises(ValueError):
        actual_micros(banana, Usage(input_tokens=10, images_out=1), image_size="4K")  # invoer zonder prijs
    with pytest.raises(ValueError):
        actual_micros(banana, Usage(images_out=1))  # een beeld zonder formaat
    with pytest.raises(ValueError):
        actual_micros(banana, Usage(images_out=1), image_size="16K")
    assert actual_micros(banana, Usage(images_out=1, output_tokens=3780), image_size="4K") == 113_400
    with pytest.raises(TypeError):
        estimate_text_micros(opus, vision_request)

    # de mocks: geen prijs nodig, kosten nul
    mocks = (MockTextProvider(model="mock-writer-1", responders={}), MockVisionProvider(responders={}),
             MockImageProvider())
    for provider, request in zip(mocks, (text_request, vision_request, image_request)):
        assert provider.estimate_cost_micros(request) == 0 and provider.is_mock is True

    # de lader is streng: een andere munt of eenheid, een onbekende sleutel, dubbel, of met en zonder prijs
    def changed(**data_changes):
        data = json.loads(json.dumps(PRICING_STANDARD))
        data["data"].update(data_changes)
        return data

    first_price = PRICING_STANDARD["data"]["prices"][0]
    for broken in (changed(currency="EUR"), changed(unit="cents"), changed(prijzen=[]),
                   changed(prices=[first_price, first_price]),
                   changed(not_priced=[{"provider": "anthropic", "model": "claude-opus-5-5", "reason": "x"}]),
                   changed(prices=[{**first_price, "input_micros_per_mtok": 4.5}]),
                   changed(prices=[{**first_price, "input_micros_per_mtok": -1}]),
                   changed(prices=[{**first_price, "output_micros_per_mtok": True}]),
                   changed(prices=[{**first_price, "image_micros": {"3K": 1}}]),
                   changed(prices=[{**first_price, "status": "geschat"}]),
                   changed(prices=[{**first_price, "korting": 0.5}]),
                   changed(prices=[{key: value for key, value in first_price.items() if key != "source"}]),
                   {**PRICING_STANDARD, "key": "page_plan"}, {**PRICING_STANDARD, "version": ""},
                   {**PRICING_STANDARD, "extra": 1}, {"version": "0.1"}, {"version": "0.1", "prices": [], "x": 1}):
        with pytest.raises(ValueError):
            PriceTable.from_dict(broken)

    # de echte standaard van pakket ST, zodra die in de repository staat
    standard = Path(__file__).resolve().parents[1] / "src/kinderboek/engine/standards/data/pricing@0.1.json"
    if standard.is_file():
        real = PriceTable.from_dict(json.loads(standard.read_text(encoding="utf-8")))
        assert real.get("anthropic", "claude-opus-5-5").price_ref == "pricing@0.1:anthropic:claude-opus-5-5"
        for price in real.prices.values():
            if price.input_micros_per_mtok is None:
                with pytest.raises(ValueError):
                    estimate_text_micros(price, text_request)


def _connect_ipv4():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.connect(("127.0.0.1", 9))


def _connect_ex():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        return sock.connect_ex(("127.0.0.1", 9))


def _udp():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.sendto(b"x", ("127.0.0.1", 9))


def _http_client():
    connection = http.client.HTTPConnection("127.0.0.1", 9, timeout=2)
    try:
        connection.request("GET", "/")
    finally:
        connection.close()


def _https_client():
    connection = http.client.HTTPSConnection("example.invalid", timeout=2)
    try:
        connection.request("POST", "/v1/messages", body=b"{}")
    finally:
        connection.close()


def _urllib(url: str):
    # een nieuwe opener leest de proxy-instellingen van nu (urlopen bewaart de eerste)
    urllib.request.build_opener().open(url, timeout=2)


def test_no_network_blocks_sockets(monkeypatch):
    names = ("connect", "connect_ex", "sendto", "sendmsg", "send", "sendall")
    resolvers = ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr")
    before = ({name: socket.socket.__dict__.get(name) for name in names},
              {name: getattr(socket, name) for name in resolvers})

    attempts = {
        "create_connection": lambda: socket.create_connection(("127.0.0.1", 9), timeout=2),
        "connect": _connect_ipv4,
        "connect_ex": _connect_ex,
        "udp sendto": _udp,
        "getaddrinfo": lambda: socket.getaddrinfo("example.invalid", 443),
        "gethostbyname": lambda: socket.gethostbyname("localhost"),
        "gethostbyaddr": lambda: socket.gethostbyaddr("127.0.0.1"),
        "http.client": _http_client,
        "https via http.client": _https_client,
        "urllib http": lambda: _urllib("http://127.0.0.1:9/"),
        "urllib https": lambda: _urllib("https://example.invalid/v1/messages"),
    }
    if importlib.util.find_spec("requests") is not None:  # het pakket onder google-genai (spec 04 §6.2)
        requests = importlib.import_module("requests")
        attempts["requests"] = lambda: requests.get("http://127.0.0.1:9/", timeout=2)
    for module, call in (("httpx", "get"), ("httpx2", "get")):  # de onderlaag van de SDK's, als die er is
        if importlib.util.find_spec(module) is not None:
            library = importlib.import_module(module)
            attempts[module] = lambda library=library, call=call: getattr(library, call)("http://127.0.0.1:9/")

    for proxy in (None, "http://127.0.0.1:9"):  # ook met een proxy-adres (de volle suite draait er ook zo)
        for name in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            if proxy is None:
                monkeypatch.delenv(name, raising=False)
            else:
                monkeypatch.setenv(name, proxy)
        monkeypatch.delenv("NO_PROXY", raising=False)
        monkeypatch.delenv("no_proxy", raising=False)
        for name, attempt in attempts.items():
            with pytest.raises(NetworkBlocked):
                with no_network():
                    attempt()

    # weggevangen of door een andere fout vervangen: het blok faalt bij het verlaten toch
    with pytest.raises(NetworkBlocked, match="opgevangen"):
        with no_network():
            try:
                socket.create_connection(("127.0.0.1", 9))
            except Exception:
                pass
    with pytest.raises(NetworkBlocked) as info:
        with no_network():
            try:
                socket.getaddrinfo("example.invalid", 80)
            except RuntimeError:
                raise ValueError("de adapter maakte er een storing van") from None
    assert isinstance(info.value.__cause__, ValueError)
    # genest: na het binnenste blok zit het slot er nog op
    with pytest.raises(NetworkBlocked, match="opgevangen"):
        with no_network():
            with no_network():
                pass
            with pytest.raises(NetworkBlocked):
                socket.getaddrinfo("example.invalid", 80)
    # een blok zonder poging slaagt gewoon; een lokale socketpair (zoals asyncio die gebruikt) blijft werken
    with no_network():
        if hasattr(socket, "AF_UNIX"):
            left, right = socket.socketpair()
            with left, right:
                left.sendall(b"ping")
                assert right.recv(4) == b"ping"
    # daarna is alles precies zoals het was
    after = ({name: socket.socket.__dict__.get(name) for name in names},
             {name: getattr(socket, name) for name in resolvers})
    assert after == before
