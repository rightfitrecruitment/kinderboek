"""Scherm: gegenereerde beelden handmatig importeren en beheren.

Het systeem genereert zelf (nog) geen beelden. Je maakt ze in je eigen generator en importeert
ze hier, met de herkomst erbij: voor welke scène, met welke promptversie en welke instellingen.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import PurePath

import streamlit as st

from kinderboek.core import Backend, taxonomy
from kinderboek.core.models import ImageRecord, Project

from .. import ui

IMPORT_STATUSES = {
    "candidate": "Kandidaat",
    "rejected": "Afgekeurd (mislukte generatie, wel bewaren)",
}


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Gegenereerde beelden",
        "Alle geïmporteerde generaties, ook de mislukte: die zijn leermateriaal.",
        project=project,
    )
    st.caption(
        ":material/info: Dit systeem genereert zelf nog geen beelden. Maak ze in je eigen generator en importeer "
        "ze hier, met de herkomst erbij."
    )
    scene_ids, scene_label = ui.scene_choices(project.id)
    has_images = bool(b.images.list(project.id, kind="generated", include_archived=True))
    _import_form(b, project, scene_ids, scene_label, expanded=not has_images)
    if has_images:
        _gallery(b, project, scene_ids, scene_label)


def _import_form(
    b: Backend,
    project: Project,
    scene_ids: list[int],
    scene_label: Callable[[int], str],
    *,
    expanded: bool,
) -> None:
    form_name = f"import_generated_{project.id}"
    prefix = ui.form_key(form_name)
    version_ids, version_label, _versions = ui.prompt_version_choices(project.id)
    with st.expander("Beelden importeren", expanded=expanded, icon=":material/upload:"):
        with st.form(prefix, border=False):
            files = st.file_uploader(
                "Afbeeldingen (PNG, JPEG of WEBP)",
                type=ui.UPLOAD_TYPES,
                accept_multiple_files=True,
                key=f"{prefix}__files",
            )
            columns = st.columns(2)
            scene_id = columns[0].selectbox(
                "Scène",
                scene_ids,
                index=None,
                format_func=scene_label,
                key=f"{prefix}__scene",
                placeholder="Nog niet aan een scène gekoppeld",
            )
            version_id = columns[1].selectbox(
                "Gemaakt met promptversie",
                version_ids,
                index=None,
                format_func=version_label,
                key=f"{prefix}__version",
                placeholder="Onbekend of niet van toepassing",
            )
            columns = st.columns(2)
            generator = columns[0].text_input(
                "Generator",
                key=f"{prefix}__generator",
                placeholder="Naam en versie van het beeldmodel of programma",
                help="Waarmee is het beeld gemaakt? Dit wordt vastgelegd als herkomst.",
            )
            status = columns[1].selectbox(
                "Status bij importeren",
                list(IMPORT_STATUSES),
                format_func=lambda key: IMPORT_STATUSES[key],
                key=f"{prefix}__status",
            )
            settings_text = ui.settings_input("Instellingen van de generatie (optioneel)", {}, f"{prefix}__settings")
            notes = st.text_input("Notitie (optioneel)", key=f"{prefix}__notes")
            submitted = st.form_submit_button("Importeren", type="primary", icon=":material/upload:")
        if submitted:
            with ui.error_box():
                settings = ui.parse_settings(settings_text)
                imported = ui.import_uploads(
                    files,
                    lambda data, filename: b.images.import_generated(
                        project.id,
                        data,
                        filename,
                        scene_id=scene_id,
                        prompt_version_id=version_id,
                        generator=generator,
                        generation_settings=settings,
                        title=PurePath(filename).stem,
                        notes=notes,
                        status=status,
                        actor=ui.actor(),
                    ),
                )
                if imported:
                    ui.reset_form(form_name)
                    st.rerun()


def _gallery(b: Backend, project: Project, scene_ids: list[int], scene_label: Callable[[int], str]) -> None:
    scene_key = f"images_scene_{project.id}"
    request = st.session_state.pop("images_request", None)
    if request and request.get("scene_id") in scene_ids:
        st.session_state[scene_key] = request["scene_id"]

    scene_options: list = ["all", "none", *scene_ids]
    status_options = ["all", *taxonomy.IMAGE_STATUSES]
    columns = st.columns([3, 2, 2], vertical_alignment="bottom")
    with columns[0]:
        scene_filter = ui.select(
            "Scène",
            scene_options,
            format_func=lambda option: {"all": "Alle scènes", "none": "Zonder scène"}.get(option) or scene_label(option),
            key=scene_key,
        )
    with columns[1]:
        status_filter = ui.select(
            "Status",
            status_options,
            format_func=lambda option: "Alle statussen" if option == "all" else taxonomy.IMAGE_STATUSES[option],
            key=f"images_status_{project.id}",
        )
    show_archived = columns[2].toggle("Toon gearchiveerde", key=f"images_archived_{project.id}")

    images = b.images.list(
        project.id,
        kind="generated",
        status=None if status_filter == "all" else status_filter,
        include_archived=show_archived,
    )
    if scene_filter == "none":
        images = [image for image in images if image.scene_id is None]
    elif scene_filter != "all":
        images = [image for image in images if image.scene_id == scene_filter]
    if not images:
        st.caption("Geen beelden voor deze keuze.")
        return

    latest = b.reviews.latest_reviews(project.id)
    open_counts = b.reviews.open_issue_counts(project.id)
    _version_ids, version_label, _versions = ui.prompt_version_choices(project.id)
    st.caption(ui.plural(len(images), "beeld", "beelden"))
    for column, image in ui.grid(images, 4):
        with column, st.container(border=True):
            ui.show_image(image)
            where = scene_label(image.scene_id) if image.scene_id is not None else "geen scène"
            st.markdown(f"**#{image.id}** {ui.esc(where)}")
            review = latest.get(image.id)
            st.markdown(
                ui.image_badges(
                    image, verdict=review.verdict if review else None, open_issues=open_counts.get(image.id, 0)
                )
            )
            facts = []
            if image.prompt_version_id is not None:
                facts.append(version_label(image.prompt_version_id))
            if image.generator:
                facts.append(image.generator)
            facts.append(ui.fmt_dt(image.created_at))
            st.caption(ui.esc(" · ".join(facts)))
            _actions(b, image)


def _actions(b: Backend, image: ImageRecord) -> None:
    with st.container(horizontal=True):
        if image.is_archived:
            if st.button("Terugzetten", key=f"image_unarchive_{image.id}", icon=":material/unarchive:"):
                _apply(lambda: b.images.set_archived(image.id, False, actor=ui.actor()), f"Beeld #{image.id} is teruggezet.")
            return
        if image.status == "candidate":
            if st.button(
                "Kiezen",
                key=f"image_select_{image.id}",
                icon=":material/check:",
                help="Kies dit beeld voor het boek. Een eerder gekozen beeld van dezelfde scène wordt weer kandidaat.",
                disabled=image.scene_id is None,
            ):
                _apply(
                    lambda: b.images.set_status(image.id, "selected", actor=ui.actor()),
                    f"Beeld #{image.id} is gekozen voor het boek.",
                )
            if st.button("Afkeuren", key=f"image_reject_{image.id}", icon=":material/close:"):
                _apply(
                    lambda: b.images.set_status(image.id, "rejected", actor=ui.actor()),
                    f"Beeld #{image.id} is afgekeurd. Het blijft bewaard.",
                )
        else:
            label = "Niet meer gekozen" if image.status == "selected" else "Toch kandidaat"
            if st.button(label, key=f"image_candidate_{image.id}", icon=":material/undo:"):
                _apply(
                    lambda: b.images.set_status(image.id, "candidate", actor=ui.actor()),
                    f"Beeld #{image.id} is weer kandidaat.",
                )
        if st.button("Beoordelen", key=f"image_review_{image.id}", icon=":material/rate_review:"):
            ui.open_review(image.id)


def _apply(action: Callable[[], object], message: str) -> None:
    with ui.error_box():
        action()
        ui.flash(message)
        st.rerun()
