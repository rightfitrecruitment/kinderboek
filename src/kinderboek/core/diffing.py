"""Verschillen tussen versies zichtbaar maken.

Alles hier is "gewone code": voorspelbaar en zonder AI. Een versie wordt eerst omgezet naar
leesbare tekst, en twee teksten worden regel voor regel vergeleken (hetzelfde principe als
een diff in git).
"""

from __future__ import annotations

import difflib
import json

from .models import PromptVersion
from .taxonomy import ENTITY_KINDS, PROMPT_STATUSES


def unified_diff(old_text: str, new_text: str, old_label: str = "oud", new_label: str = "nieuw") -> str:
    """Een diff in het bekende +/- formaat. Lege tekst betekent: geen verschillen."""
    lines = difflib.unified_diff(
        old_text.splitlines(),
        new_text.splitlines(),
        fromfile=old_label,
        tofile=new_label,
        lineterm="",
        n=2,
    )
    return "\n".join(lines)


def entity_text(kind: str, name: str, data: dict) -> str:
    """Een Story Bible-onderdeel als leesbare tekst, met de velden in vaste volgorde."""
    lines = [f"Naam: {name}"]
    spec = ENTITY_KINDS.get(kind)
    known_keys = [field.key for field in spec.fields] if spec else []
    for key in known_keys:
        if key in data:
            lines.extend(_field_lines(spec.field(key).label, data[key]))
    for key in sorted(set(data) - set(known_keys)):  # velden die inmiddels uit de woordenlijst zijn verdwenen
        lines.extend(_field_lines(key, data[key]))
    return "\n".join(lines)


def scene_text(title: str, story_text: str, illustration_brief: str, entity_names: list[str]) -> str:
    """Een scèneversie als leesbare tekst."""
    lines = [f"Titel: {title}"]
    lines.extend(_field_lines("Verhaaltekst", story_text))
    lines.extend(_field_lines("Illustratie", illustration_brief))
    lines.append("Komt voor: " + (", ".join(sorted(entity_names, key=str.casefold)) or "-"))
    return "\n".join(lines)


def prompt_text(version: PromptVersion) -> str:
    """Een promptversie als leesbare tekst."""
    lines = [f"Status: {PROMPT_STATUSES.get(version.status, version.status)}"]
    lines.extend(_field_lines("Prompt", version.text))
    lines.extend(_field_lines("Negatieve prompt", version.negative_text))
    lines.append(f"Model: {version.model or '-'}")
    for key in sorted(version.settings):
        lines.append(f"Instelling {key}: {version.settings[key]}")
    return "\n".join(lines)


def pretty_json(value: object) -> str:
    """JSON op meerdere regels met gesorteerde sleutels, geschikt om te vergelijken."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)


def _field_lines(label: str, value: object) -> list[str]:
    text = str(value).strip()
    if "\n" not in text:
        return [f"{label}: {text or '-'}"]
    return [f"{label}:"] + [f"  {line}" for line in text.splitlines()]
