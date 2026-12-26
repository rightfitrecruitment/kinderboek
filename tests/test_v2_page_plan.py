"""Het paginaplan van Standaard V2: ``engine/standards/data/page_plan@0.2.json`` (pakket V2-OPM, ontwerp §17.7).

De standaard beschrijft de vaste pagina's; de engine bouwt ze. Deze tests houden die twee gelijk.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from kinderboek.core.books import v2_missing_parts, v2_page_kinds
from kinderboek.core.taxonomy import V2_BOOK_LAYOUT, V2_PAGE_COUNT, V2_SCENE_COUNT, V2_SEARCH_COUNT
from kinderboek.engine.standards import default_pins, load
from kinderboek.engine.standards import __file__ as standards_file

ROOT = Path(__file__).parents[1]
DATA = Path(standards_file).parent / "data"
#: (``Standard.sha256``, sha256 van de bytes). Een gepubliceerde standaard verandert nooit: iets wijzigen is een nieuwe versie.
PINNED = {
    "0.1": (
        "57fd911a5012e9bfa7cc999e6c22a4aad31707995db7b02b1bf85421a1480a7c",
        "1a2bf92ed863b4ffe56b981367c5ba073fb7f6874037e69b615324a01b788aae",
    ),
    "0.2": (
        "e23878912ac2e52666edb82cd6e4617db8822c475e86d9c70bd7210e1fc5b0c9",
        "c7e3db8b5152e611e0392f9075368a52f74806310cbc8c7808ba8ad68762115a",
    ),
}


def test_both_versions_are_exactly_what_was_published() -> None:
    for version, (canonical, raw) in PINNED.items():
        assert load("page_plan", version).sha256 == canonical
        assert hashlib.sha256((DATA / f"page_plan@{version}.json").read_bytes()).hexdigest() == raw
    # Een nieuwe productie legt de hoogste versie vast; een oude houdt de hare.
    assert default_pins()["page_plan"] == {"version": "0.2", "sha256": PINNED["0.2"][0]}


def test_the_plan_is_an_honest_proposal() -> None:
    standard = load("page_plan", "0.2")
    raw = (DATA / "page_plan@0.2.json").read_bytes()
    assert standard.status == "provisional"
    assert b"\r" not in raw and raw.endswith(b"}\n")
    text = raw.decode("utf-8")
    assert not re.search(r"https?:|www\.|@[a-z]+\.", text) and "approved" not in text.lower()
    assert len(standard.data["open_decisions"]) == 4 and "version" not in standard.data
    for path in re.findall(r"docs/[\w./-]+\.md", standard.source):
        assert (ROOT / path).is_file(), path
    # De regel over opvullen is een letterlijk citaat uit de opdracht.
    task = (ROOT / "docs" / "OPDRACHT-AUTONOME-PRODUCTIE-ENGINE.md").read_text(encoding="utf-8")
    assert standard.data["fill_rule"] in " ".join(task.split())


def test_the_plan_describes_the_pages_the_engine_builds() -> None:
    data = load("page_plan", "0.2").data
    kinds: list[str] = []
    for part in data["sequence"]:
        assert part["first_page"] == len(kinds) + 1
        assert part["side"] == ("right" if part["first_page"] % 2 else "left")  # pagina 1 ligt rechts
        assert set(part["from_layout"]) <= set(V2_BOOK_LAYOUT)
        kinds += [part["kind"]] * part["pages"]
    assert tuple(kinds) == v2_page_kinds(V2_SCENE_COUNT)
    assert len(kinds) == data["page_target"] == V2_PAGE_COUNT == V2_BOOK_LAYOUT["page_count"]
    assert list(dict.fromkeys(kinds)) == data["page_kinds"]
    assert (data["format"], data["even_page_count"]) == ("v2", len(kinds) % 2 == 0)
    assert set(data["texts_outside_story"]) <= set(V2_BOOK_LAYOUT)


def test_the_plan_counts_the_pictures_and_the_missing_parts() -> None:
    data = load("page_plan", "0.2").data
    pictures = data["pictures"]
    assert (pictures["plates"], pictures["cover"], pictures["portrait"]) == (V2_SCENE_COUNT, 1, 1)
    assert pictures["per_book"] == pictures["plates"] + pictures["cover"] + pictures["portrait"] == 10
    assert f"{V2_SEARCH_COUNT} dingen" in next(part["text"] for part in data["sequence"] if part["kind"] == "search")
    # Wat volgens de standaard leeg mag blijven, houdt een compleet boek ook niet tegen, en de rest wel.
    where = {place for _code, place, _text in v2_missing_parts({**V2_BOOK_LAYOUT, "colophon": ""}, [])}
    assert where == {"Gezinsportret", "Zoek mee", "Samen praten", "Tekenpagina", "Colofon"}
    assert data["missing_parts"]["may_stay_empty"] == ["subtitle", "dedication", "back_text"]
    assert data["missing_parts"]["blocks"] == ["released", "final"]
    assert (data["below_target"], data["above_target"]) == ("block", "block")


def test_the_plan_never_fills_pages() -> None:
    data = load("page_plan", "0.2").data
    for key in ("fill_to_target", "fill_to_printer_minimum", "story_stretched_to_fill"):
        assert data[key] is False
    assert data["empty_pages"] == {"only_for": [], "reported_in": "empty_pages", "silently_filled": False}
    assert data["engine_texts"]["decided_by"].startswith("een mens")
    assert json.loads((DATA / "page_plan@0.1.json").read_text(encoding="utf-8"))["data"] != data
