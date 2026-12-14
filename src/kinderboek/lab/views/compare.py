"""Scherm: beelden naast elkaar vergelijken en afwijkingen vastleggen.

Dit is het handmatige voorwerk voor de latere automatische vergelijkende analyse: dezelfde
vragen (klopt het personage, de kleding, de kamer, de stijl?) en dezelfde foutcategorieën.
"""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from kinderboek.core import Backend, diffing
from kinderboek.core.models import ImageRecord, Project

from .. import ui

MODES = {
    "entity": "Eén personage, locatie of object",
    "scene": "Eén scène",
    "book": "Het hele boek",
    "free": "Vrije keuze",
}
PER_ROW = {"2": "2 per rij", "3": "3 per rij", "4": "4 per rij", "6": "6 per rij"}


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Vergelijken",
        "Leg beelden naast elkaar om afwijkingen op te sporen: hetzelfde personage, dezelfde kleding, dezelfde kamer?",
        project=project,
    )

    mode_key = f"compare_mode_{project.id}"
    request = st.session_state.pop("compare_request", None)
    if request:
        st.session_state[mode_key] = request.get("mode", "entity")
        if request.get("entity_id") is not None:
            st.session_state[f"compare_entity_{project.id}"] = request["entity_id"]
    mode = ui.switch("Vergelijking", MODES, mode_key)

    _scene_ids, scene_label = ui.scene_choices(project.id)
    entity_id = None
    if mode == "entity":
        images, entity_id = _by_entity(b, project)
    elif mode == "scene":
        images = _by_scene(b, project)
    elif mode == "book":
        images = _whole_book(b, project)
    else:
        images = _free_choice(b, project, scene_label)

    if not images:
        return
    _show(b, project, images, scene_label)
    with st.expander("Afwijking vastleggen", icon=":material/bug_report:"):
        ui.issue_form(
            project.id,
            form_name=f"compare_issue_{project.id}",
            choices=images,
            label_of=lambda image: ui.image_label(image, scene_label),
            default_entity_id=entity_id,
        )


def _by_entity(b: Backend, project: Project) -> tuple[list[ImageRecord], int | None]:
    entity_ids, entity_label = ui.entity_choices(project.id)
    if not entity_ids:
        st.caption("Er zijn nog geen personages, locaties of objecten om te volgen.")
        return [], None
    entity_id = ui.select(
        "Welk onderdeel wil je door het boek heen volgen?",
        entity_ids,
        format_func=entity_label,
        key=f"compare_entity_{project.id}",
    )
    if entity_id not in entity_ids:
        entity_id = entity_ids[0]
    entity = b.bible.get_entity(entity_id)
    with st.expander("Beschrijving in de Story Bible", icon=":material/menu_book:"):
        st.code(diffing.entity_text(entity.kind, entity.name, entity.data), language=None, wrap_lines=True)
    images = _without_rejected(b.images.for_entity(entity_id), f"compare_rejected_entity_{project.id}")
    if not images:
        st.caption(
            "Nog geen beelden voor dit onderdeel. Koppel een referentiebeeld, of koppel het onderdeel aan een scène "
            "waarvoor beelden zijn geïmporteerd."
        )
    return images, entity_id


def _by_scene(b: Backend, project: Project) -> list[ImageRecord]:
    scene_ids, scene_label = ui.scene_choices(project.id)
    if not scene_ids:
        st.caption("Dit boek heeft nog geen scènes.")
        return []
    scene_id = ui.select("Scène", scene_ids, format_func=scene_label, key=f"compare_scene_{project.id}")
    if scene_id not in scene_ids:
        scene_id = scene_ids[0]
    scene = b.scenes.get(scene_id)
    with st.expander("Tekst en gewenste illustratie", icon=":material/menu_book:"):
        st.caption("Verhaaltekst")
        st.text(scene.story_text or "–")
        st.caption("Gewenste illustratie")
        st.text(scene.illustration_brief or "–")
    with_references = st.toggle(
        "Toon ook de referentiebeelden van wie en wat erin voorkomt",
        value=True,
        key=f"compare_scene_references_{project.id}",
    )
    generated = list(reversed(b.images.list(project.id, kind="generated", scene_id=scene_id)))
    generated = _without_rejected(generated, f"compare_rejected_scene_{project.id}")
    references: dict[int, ImageRecord] = {}
    if with_references:
        for entity_id in scene.entity_ids:
            for image in b.images.for_entity(entity_id):
                if image.kind == "reference":
                    references.setdefault(image.id, image)
    images = [*references.values(), *generated]
    if not images:
        st.caption("Voor deze scène zijn nog geen beelden geïmporteerd.")
    return images


def _whole_book(b: Backend, project: Project) -> list[ImageRecord]:
    only_selected = st.toggle(
        "Alleen beelden die voor het boek zijn gekozen",
        key=f"compare_book_selected_{project.id}",
        help="Staat dit uit, dan zie je voor scènes zonder gekozen beeld de nieuwste kandidaat.",
    )
    by_scene: dict[int, list[ImageRecord]] = {}
    for image in b.images.list(project.id, kind="generated"):  # nieuwste eerst
        if image.scene_id is not None:
            by_scene.setdefault(image.scene_id, []).append(image)
    images, missing = [], []
    for scene in b.scenes.list(project.id):
        candidates = by_scene.get(scene.id, [])
        pick = next((image for image in candidates if image.status == "selected"), None)
        if pick is None and not only_selected:
            pick = next((image for image in candidates if image.status == "candidate"), None)
        if pick is None:
            missing.append(ui.scene_label(scene))
        else:
            images.append(pick)
    if missing:
        st.caption(ui.esc("Nog geen beeld voor: " + ", ".join(missing)))
    return images


def _free_choice(b: Backend, project: Project, scene_label: Callable[[int], str]) -> list[ImageRecord]:
    by_id = {image.id: image for image in b.images.list(project.id)}
    if not by_id:
        st.caption("Er zijn nog geen beelden geïmporteerd.")
        return []
    ui.keep_choices(f"compare_free_{project.id}", list(by_id))
    chosen = st.multiselect(
        "Welke beelden wil je naast elkaar zien?",
        list(by_id),
        format_func=lambda image_id: ui.image_label(by_id[image_id], scene_label),
        key=f"compare_free_{project.id}",
        placeholder="Kies twee of meer beelden",
        persist_state="session",
    )
    return [by_id[image_id] for image_id in chosen if image_id in by_id]


def _without_rejected(images: list[ImageRecord], key: str) -> list[ImageRecord]:
    rejected = [image for image in images if image.status == "rejected"]
    if not rejected:
        return images
    if st.toggle(f"Toon ook afgekeurde beelden ({len(rejected)})", key=key):
        return images
    return [image for image in images if image.status != "rejected"]


def _show(b: Backend, project: Project, images: list[ImageRecord], scene_label: Callable[[int], str]) -> None:
    latest = b.reviews.latest_reviews(project.id)
    open_counts = b.reviews.open_issue_counts(project.id)
    controls = st.columns([3, 2], vertical_alignment="center")
    with controls[0]:
        per_row = int(ui.switch("Beelden per rij", PER_ROW, f"compare_per_row_{project.id}"))
    original = controls[1].toggle(
        "Originele resolutie",
        key=f"compare_original_{project.id}",
        help="Toont de originele bestanden in plaats van verkleinde kopieën. Handig voor details, maar trager.",
    )
    for column, image in ui.grid(images, per_row):
        with column:
            ui.show_image(image, large=per_row <= 3, original=original)
            review = latest.get(image.id)
            st.markdown(
                f"**{ui.esc(ui.image_label(image, scene_label))}**  \n"
                + ui.image_badges(
                    image, verdict=review.verdict if review else None, open_issues=open_counts.get(image.id, 0)
                )
            )
            if st.button("Beoordelen", key=f"compare_open_{image.id}", icon=":material/rate_review:", type="tertiary"):
                ui.open_review(image.id)

