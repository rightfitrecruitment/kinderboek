"""De lagen van het systeem: wie mag wat importeren (ontwerp §1.2, CLAUDE.md), gecontroleerd op de broncode.

De test leest elke module onder ``src/kinderboek`` met ``ast`` (zonder hem uit te voeren) en vindt elke
import: bovenaan, in een functie (lui), onder ``TYPE_CHECKING``, relatief (``from ..core import x``) en met
een vaste tekst via ``importlib.import_module("...")`` of ``__import__("...")``. Elke import moet passen bij
de regels van zijn laag:

| laag          | mag (kinderboek)                                  | mag (buiten)                                   |
|---------------|---------------------------------------------------|------------------------------------------------|
| core          | core                                              | stdlib, Pillow                                 |
| services      | services                                          | stdlib, Pillow; lui anthropic/google.genai/httpx2 in claude.py, google_image.py, classify.py |
| engine        | core, services, engine, profiles                  | stdlib zonder sqlite3, Pillow, reportlab, pypdf, pypdfium2 |
| orchestrator  | engine, core, services, profiles, orchestrator    | stdlib zonder sqlite3                          |
| lab           | orchestrator, engine, core, profiles, lab, demo, services.types | stdlib zonder sqlite3, streamlit |
| profiles      | profiles                                          | stdlib                                         |

Daarnaast: ``kinderboek.config`` en ``kinderboek`` zelf (``__version__``) zijn de neutrale basis die elke laag
behalve profiles mag gebruiken; zij importeren zelf alleen de standaardbibliotheek. De demo-modules
(``kinderboek.demo*``) gebruiken geen Lab, geen Streamlit en geen ``sqlite3``. En ``engine/context.py`` gebruikt
uit core tijdens het draaien alleen ``taxonomy``, ``canonical`` en ``errors``; de rest alleen onder
``TYPE_CHECKING`` (§1.2, §4.6).

``pypdfium2`` staat niet in §1.2, maar hoort al van vóór dit ontwerp bij de PDF-voorbeelden van de engine
(``engine/preview.py``; ``pyproject.toml`` noemt hem bij de engine). Een import die niet past, faalt met de
module, de regel en de reden.
"""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
PACKAGE = SRC / "kinderboek"

#: Welke lagen van kinderboek een laag mag gebruiken (buiten de neutrale basis).
INTERNAL: dict[str, frozenset[str]] = {
    "core": frozenset({"core"}),
    "services": frozenset({"services"}),
    "engine": frozenset({"core", "services", "engine", "profiles"}),
    "orchestrator": frozenset({"engine", "core", "services", "profiles", "orchestrator"}),
    # De demo-modules maken fictieve voorbeelden via de publieke API; het Lab heeft al van vóór dit ontwerp
    # een knop "voorbeeldproject" (lab/views/projects.py). Zij gebruiken zelf geen Lab (regel "demo").
    "lab": frozenset({"orchestrator", "engine", "core", "profiles", "lab", "demo"}),
    "profiles": frozenset({"profiles"}),
    "demo": frozenset({"core", "services", "engine", "orchestrator", "profiles", "demo"}),
    "base": frozenset(),
}
#: Welke pakketten van buiten (geen standaardbibliotheek) een laag mag gebruiken.
EXTERNAL: dict[str, frozenset[str]] = {
    "core": frozenset({"PIL"}),
    "services": frozenset({"PIL"}),
    "engine": frozenset({"PIL", "reportlab", "pypdf", "pypdfium2"}),
    "orchestrator": frozenset(),
    "lab": frozenset({"streamlit"}),
    "profiles": frozenset(),
    "demo": frozenset({"PIL"}),
    "base": frozenset(),
}
#: Lagen die geen ``sqlite3`` gebruiken: alle SQL staat in core.
NO_SQLITE = frozenset({"engine", "orchestrator", "lab", "demo"})
#: De SDK's van de echte diensten: alleen lui, en alleen in deze drie modules van services.
PROVIDER_SDKS = ("anthropic", "google.genai", "httpx2")
SDK_MODULES = frozenset({"kinderboek.services.claude", "kinderboek.services.google_image", "kinderboek.services.classify"})
#: Wat ``engine/context.py`` tijdens het draaien uit core mag gebruiken (§4.6).
CONTEXT_RUNTIME_CORE = ("kinderboek.core.taxonomy", "kinderboek.core.canonical", "kinderboek.core.errors")


@dataclass(frozen=True)
class Use:
    """Eén import in een module."""

    name: str  # volledige naam, bijv. "kinderboek.core.taxonomy" of "PIL.Image"
    line: int
    lazy: bool  # in een functie
    type_checking: bool  # onder ``if TYPE_CHECKING:``


def module_name(path: Path) -> tuple[str, bool]:
    """(volledige modulenaam, is een pakket) van een bestand onder ``src``."""
    parts = list(path.relative_to(SRC).with_suffix("").parts)
    if parts[-1] == "__init__":
        return ".".join(parts[:-1]), True
    return ".".join(parts), False


def _is_type_checking(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


def uses_in(source: str, module: str, *, is_package: bool = False) -> list[Use]:
    """Alle imports in de broncode van ``module`` (relatieve imports omgezet naar volledige namen)."""
    found: list[Use] = []

    def absolute(level: int, name: str | None) -> str:
        if level == 0:
            return name or ""
        parts = module.split(".") if is_package else module.split(".")[:-1]
        base = parts[: len(parts) - (level - 1)] if level > 1 else parts
        return ".".join([*base, *([name] if name else [])])

    def visit(node: ast.AST, *, lazy: bool, type_checking: bool) -> None:
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append(Use(alias.name, node.lineno, lazy, type_checking))
        elif isinstance(node, ast.ImportFrom):
            base = absolute(node.level, node.module)
            for alias in node.names:
                full = base if alias.name == "*" else f"{base}.{alias.name}"
                found.append(Use(full, node.lineno, lazy, type_checking))
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
            target = node.func
            dynamic = (isinstance(target, ast.Attribute) and target.attr == "import_module") or (
                isinstance(target, ast.Name) and target.id in ("__import__", "import_module")
            )
            if dynamic and isinstance(node.args[0].value, str):
                found.append(Use(node.args[0].value, node.lineno, True, type_checking))
        if isinstance(node, ast.If) and _is_type_checking(node.test):
            for child in node.body:
                visit(child, lazy=lazy, type_checking=True)
            for child in node.orelse:
                visit(child, lazy=lazy, type_checking=type_checking)
            return
        inner_lazy = lazy or isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda)
        for child in ast.iter_child_nodes(node):
            visit(child, lazy=inner_lazy, type_checking=type_checking)

    visit(ast.parse(source), lazy=False, type_checking=False)
    return found


def layer_of(module: str) -> str:
    """De laag van een module van kinderboek."""
    parts = module.split(".")
    if len(parts) == 1 or parts[1] in ("config", "__version__"):
        return "base"
    if parts[1] in INTERNAL:
        return parts[1]
    if parts[1].startswith("demo"):
        return "demo"
    return parts[1]  # een laag die (nog) geen regels heeft: valt op in test_every_module_has_a_layer


def problems_in(source: str, module: str, *, is_package: bool = False) -> list[str]:
    """Wat er niet klopt aan de imports van ``module`` (leeg = alles klopt)."""
    layer = layer_of(module)
    problems: list[str] = []
    for use in uses_in(source, module, is_package=is_package):
        where = f"{module}:{use.line} importeert {use.name}"
        top = use.name.split(".")[0]
        if top == "kinderboek":
            target = layer_of(use.name)
            if target == "base":
                if layer in ("profiles", "base") and module.split(".")[:2] != use.name.split(".")[:2]:
                    problems.append(f"{where}: {layer} gebruikt niets van kinderboek")
            elif layer == "lab" and target == "services":
                if not (use.name == "kinderboek.services.types" or use.name.startswith("kinderboek.services.types.")):
                    problems.append(f"{where}: het Lab gebruikt van services alleen services.types")
            elif target not in INTERNAL.get(layer, frozenset()):
                problems.append(f"{where}: {layer} mag {target} niet gebruiken (§1.2)")
            if (
                module == "kinderboek.engine.context"
                and target == "core"
                and not use.type_checking
                and not any(use.name == allowed or use.name.startswith(allowed + ".") for allowed in CONTEXT_RUNTIME_CORE)
            ):
                problems.append(f"{where}: context.py gebruikt core-typen alleen onder TYPE_CHECKING (§4.6)")
            continue
        if top in sys.stdlib_module_names:
            if top == "sqlite3" and layer in NO_SQLITE:
                problems.append(f"{where}: alle SQL staat in core; {layer} gebruikt geen sqlite3")
            continue
        sdk = next((sdk for sdk in PROVIDER_SDKS if use.name == sdk or use.name.startswith(sdk + ".")), None)
        if sdk is not None and layer == "services":
            if module not in SDK_MODULES:
                problems.append(f"{where}: de SDK {sdk} hoort alleen in claude.py, google_image.py of classify.py")
            elif not use.lazy:
                problems.append(f"{where}: de SDK {sdk} wordt lui geïmporteerd (in een functie)")
            continue
        if top not in EXTERNAL.get(layer, frozenset()):
            problems.append(f"{where}: {layer} mag {top} niet gebruiken (§1.2, CLAUDE.md)")
    return problems


def source_modules() -> list[tuple[Path, str, bool]]:
    modules = [(path, *module_name(path)) for path in sorted(PACKAGE.rglob("*.py"))]
    assert len(modules) > 40, "de broncode is niet gevonden"
    return modules


# ----------------------------------------------------------------------------
# Acceptatietest (ontwerp §9, CTX)
# ----------------------------------------------------------------------------


def test_import_rules() -> None:
    problems = []
    for path, module, is_package in source_modules():
        problems += problems_in(path.read_text(encoding="utf-8"), module, is_package=is_package)
    assert problems == [], "\n".join(problems)


# ----------------------------------------------------------------------------
# De controle zelf: vindt hij een verkeerde import echt?
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("kinderboek.core.bible", "import streamlit"),
        ("kinderboek.core.bible", "from reportlab.pdfgen import canvas"),
        ("kinderboek.core.bible", "import pypdf"),
        ("kinderboek.core.bible", "from kinderboek.engine import layout"),
        ("kinderboek.core.bible", "from ..engine import layout"),
        ("kinderboek.core.bible", "def f():\n    from kinderboek.orchestrator import pipeline"),
        ("kinderboek.core.bible", "from kinderboek.services import types"),
        ("kinderboek.engine.layout", "import sqlite3"),
        ("kinderboek.engine.layout", "from sqlite3 import Connection"),
        ("kinderboek.engine.layout", "import streamlit as st"),
        ("kinderboek.engine.layout", "from kinderboek.orchestrator import pipeline"),
        ("kinderboek.engine.layout", "from ..lab import ui"),
        ("kinderboek.engine.layout", "import importlib\nimportlib.import_module('streamlit')"),
        ("kinderboek.engine.layout", "import requests"),
        ("kinderboek.engine.context", "from kinderboek.core.backend import Backend"),
        ("kinderboek.engine.context", "from kinderboek.core import Backend"),
        ("kinderboek.orchestrator.pipeline", "import sqlite3"),
        ("kinderboek.orchestrator.pipeline", "from kinderboek.lab import ui"),
        ("kinderboek.orchestrator.pipeline", "import streamlit"),
        ("kinderboek.orchestrator.pipeline", "from PIL import Image"),
        ("kinderboek.lab.views.book", "import sqlite3"),
        ("kinderboek.lab.views.book", "from kinderboek.services import mock"),
        ("kinderboek.lab.views.book", "from kinderboek.services.claude import ClaudeProvider"),
        ("kinderboek.services.mock", "from kinderboek.core import Backend"),
        ("kinderboek.services.mock", "from kinderboek.engine import context"),
        ("kinderboek.services.mock", "def f():\n    import anthropic"),
        ("kinderboek.services.claude", "import anthropic"),
        ("kinderboek.services.google_image", "from google import genai"),
        ("kinderboek.services.google_image", "from google.genai import types"),
        ("kinderboek.profiles", "from kinderboek.config import default_data_dir"),
        ("kinderboek.profiles", "from kinderboek.core import taxonomy"),
        ("kinderboek.profiles", "import PIL"),
        ("kinderboek.config", "from kinderboek.core import Backend"),
        ("kinderboek.demo_production", "from kinderboek.lab import ui"),
        ("kinderboek.demo_production", "import sqlite3"),
    ],
)
def test_a_wrong_import_is_found(module: str, source: str) -> None:
    is_package = module == "kinderboek.profiles"
    assert problems_in(source, module, is_package=is_package), f"niet gevonden: {source!r} in {module}"


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("kinderboek.core.bible", "from PIL import Image\nimport sqlite3\nfrom ..config import default_data_dir"),
        ("kinderboek.engine.layout", "from kinderboek.core import Backend\nimport pypdfium2\nfrom kinderboek.services import types"),
        ("kinderboek.engine.layout", "from kinderboek.profiles import load_profile"),
        ("kinderboek.engine.context", "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from kinderboek.core import Backend"),
        ("kinderboek.engine.context", "from kinderboek.core.canonical import sha256_json\nfrom kinderboek.core import taxonomy"),
        ("kinderboek.orchestrator.runner", "from kinderboek.engine import context\nfrom kinderboek.core.errors import ValidationError"),
        ("kinderboek.lab.views.production", "import streamlit as st\nfrom kinderboek.orchestrator import api\nfrom kinderboek.services.types import GatewayResult"),
        ("kinderboek.lab.app", "from kinderboek import __version__\nfrom . import nav"),
        ("kinderboek.services.claude", "def call():\n    import anthropic\n    return anthropic"),
        ("kinderboek.services.google_image", "def call():\n    from google import genai\n    from google.genai import types"),
        ("kinderboek.services.classify", "def call():\n    import httpx2"),
        ("kinderboek.profiles", "import json\nfrom pathlib import Path\nfrom . import data"),
    ],
)
def test_a_right_import_passes(module: str, source: str) -> None:
    is_package = module == "kinderboek.profiles"
    assert problems_in(source, module, is_package=is_package) == []


def test_relative_imports_are_resolved() -> None:
    names = [use.name for use in uses_in("from ..config import x\nfrom . import nav\nfrom .views import book", "kinderboek.lab.app")]
    assert names == ["kinderboek.config.x", "kinderboek.lab.nav", "kinderboek.lab.views.book"]
    package = [use.name for use in uses_in("from .canonical import sha256_json", "kinderboek.core", is_package=True)]
    assert package == ["kinderboek.core.canonical.sha256_json"]
    lazy = uses_in("def f():\n    import json\nimport os", "kinderboek.core.bible")
    assert [(use.name, use.lazy) for use in lazy] == [("json", True), ("os", False)]


def test_every_module_has_a_layer() -> None:
    """Een nieuwe map onder kinderboek krijgt eerst een regel hier (en in §1.2), anders faalt deze test."""
    for _path, module, _is_package in source_modules():
        assert layer_of(module) in INTERNAL, module
