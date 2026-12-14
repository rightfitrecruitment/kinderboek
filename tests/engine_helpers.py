"""Hulpfuncties voor de tests van de opmaak en de PDF-export (geen fixtures).

De maten hieronder horen bij de standaardspecificatie: een hele pagina is 218 × 216 mm, een
illustratie over twee pagina's 428 × 216 mm.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from functools import lru_cache

from PIL import Image, ImageDraw

from kinderboek.core import Backend, ImageRecord, Project, Scene
from kinderboek.engine import DEFAULT_SPEC

#: Pixelmaten die bij 150 DPI (het minimum) precies een pagina of een dubbele pagina vullen.
PAGE_150 = (1288, 1276)
SPREAD_150 = (2528, 1276)
COVER_150 = (1366, 1506)  # een beeld op alleen de voorkant van het omslag
#: Idem bij 300 DPI (de aanbevolen resolutie).
PAGE_300 = (2575, 2552)
SPREAD_300 = (5056, 2552)
COVER_300 = (2732, 3012)

STORY = "Mila loopt door de tuin. Pip, haar knuffelvos, gaat mee onder haar arm."

_COLORS = ("#2F5D3A", "#1F3B73", "#8A4B2A", "#5B3A7A", "#2C6E7F", "#7A2C3B")


@lru_cache(maxsize=None)
def picture(size: tuple[int, int], color: str = "#2F5D3A", *, pattern: bool = False) -> bytes:
    """Een PNG van de gevraagde maat. Met ``pattern`` staan er verticale strepen in (elke kolom anders)."""
    image = Image.new("RGB", size, color)
    if pattern:
        draw = ImageDraw.Draw(image)
        for x in range(0, size[0], 16):
            shade = (x * 37) % 256
            draw.rectangle((x, 0, x + 7, size[1]), fill=(shade, 255 - shade, (x * 11) % 256))
    buffer = io.BytesIO()
    image.save(buffer, "PNG", compress_level=1)
    return buffer.getvalue()


def add_scene(
    backend: Backend,
    project: Project,
    title: str = "Scène",
    text: str = STORY,
    *,
    size: tuple[int, int] | None = SPREAD_150,
    color: str = "#2F5D3A",
    data: bytes | None = None,
) -> tuple[Scene, ImageRecord | None]:
    """Voeg een scène toe met (tenzij ``size=None``) een gekozen illustratie van de gevraagde maat."""
    scene = backend.scenes.create(project.id, title, text)
    if size is None and data is None:
        return scene, None
    image = backend.images.import_generated(
        project.id,
        data if data is not None else picture(size, color),
        "beeld.png",
        scene_id=scene.id,
        status="selected",
    )
    return scene, image


def set_layout(backend: Backend, project: Project, scenes: dict[int, dict] | None = None, **settings) -> None:
    """Sla de opmaak op; ``scenes`` is {scene_id: {"template": ...}}."""
    backend.books.save_layout(project.id, {**settings, "scenes": scenes or {}})


def make_book(
    backend: Backend,
    project: Project,
    templates: Sequence[str] = ("spread",),
    *,
    dpi: int = 150,
    confirm: bool = True,
    text: str = STORY,
    **settings,
) -> list[Scene]:
    """Een compleet boekje zonder blokkerende fouten.

    Per indeling een scène met een illustratie van precies de goede maat, een apart omslagbeeld en
    (tenzij ``confirm=False``) bevestigde maten van de drukker.
    """
    sizes = {150: (PAGE_150, SPREAD_150, COVER_150), 300: (PAGE_300, SPREAD_300, COVER_300)}[dpi]
    scenes: list[Scene] = []
    layouts: dict[int, dict] = {}
    for index, template in enumerate(templates, start=1):
        size = sizes[1] if template == "spread" else sizes[0]
        color = _COLORS[(index - 1) % len(_COLORS)]  # elke scène een eigen kleur, dus een eigen bestand
        scene, _image = add_scene(backend, project, f"Scène {index}", text, size=size, color=color)
        scenes.append(scene)
        layouts[scene.id] = {"template": template}
    cover = backend.images.import_generated(project.id, picture(sizes[2], "#1B2A4E"), "omslag.png")
    set_layout(backend, project, layouts, cover={"image_id": cover.id}, **settings)
    if confirm:
        confirm_spec(backend)
    return scenes


def confirm_spec(backend: Backend, **dimensions: float) -> None:
    """Bevestig de maten van de drukker (in tests: de standaardmaten, tenzij anders opgegeven)."""
    data = {
        "page_width_mm": DEFAULT_SPEC.page_width_mm,
        "page_height_mm": DEFAULT_SPEC.page_height_mm,
        "cover_base_width_mm": DEFAULT_SPEC.cover_base_width_mm,
        "cover_height_mm": DEFAULT_SPEC.cover_height_mm,
        "cover_wrap_mm": DEFAULT_SPEC.cover_wrap_mm,
        **dimensions,
    }
    backend.books.save_print_spec(DEFAULT_SPEC.product_id, data, confirmed=True, source_note="test: maten uit de portal")


def codes(findings) -> list[str]:
    return [finding.code for finding in findings]
