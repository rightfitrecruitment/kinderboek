"""Scherm: referentiebeelden importeren en koppelen aan de Story Bible."""

from __future__ import annotations

from pathlib import PurePath

import streamlit as st

from kinderboek.core import Backend
from kinderboek.core.images import REFERENCE_TARGET_KINDS
from kinderboek.core.models import ImageRecord, Project

from .. import ui


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Referentiebeelden",
        "Voorbeelden die vastleggen hoe een personage, locatie, object of de stijl eruit hoort te zien.",
        project=project,
    )
    images = b.images.list(project.id, kind="reference")
    _import_form(b, project, expanded=not images)
    if images:
        _editor(b, project, images)
        _gallery(b, project, images)
    _archived(b, project)


def _import_form(b: Backend, project: Project, *, expanded: bool) -> None:
    form_name = f"import_references_{project.id}"
    prefix = ui.form_key(form_name)
    with st.expander("Referentiebeelden importeren", expanded=expanded, icon=":material/upload:"):
        entity_ids, entity_label = ui.entity_choices(project.id, REFERENCE_TARGET_KINDS)
        with st.form(prefix, border=False):
            files = st.file_uploader(
                "Afbeeldingen (PNG, JPEG of WEBP)",
                type=ui.UPLOAD_TYPES,
                accept_multiple_files=True,
                key=f"{prefix}__files",
            )
            linked = st.multiselect(
                "Hoort bij",
                entity_ids,
                format_func=entity_label,
                key=f"{prefix}__entities",
                placeholder="Kies een personage, locatie, object of de stijl",
                help="De illustratiestijl staat in deze lijst zodra die is ingevuld.",
            )
            columns = st.columns(2)
            source = columns[0].text_input(
                "Bron (optioneel)", key=f"{prefix}__source", placeholder="Bijv. eigen schets of moodboard"
            )
            notes = columns[1].text_input("Notitie (optioneel)", key=f"{prefix}__notes")
            submitted = st.form_submit_button("Importeren", type="primary", icon=":material/upload:")
        if submitted:
            imported = ui.import_uploads(
                files,
                lambda data, filename: b.images.import_reference(
                    project.id,
                    data,
                    filename,
                    title=PurePath(filename).stem,
                    notes=notes,
                    entity_ids=linked,
                    generator=source,
                    actor=ui.actor(),
                ),
                project_id=project.id,
            )
            if imported:
                ui.reset_form(form_name)
                st.rerun()


def _gallery(b: Backend, project: Project, images: list[ImageRecord]) -> None:
    entity_ids, entity_label = ui.entity_choices(
        project.id, REFERENCE_TARGET_KINDS, keep_ids={entity_id for image in images for entity_id in image.entity_ids}
    )
    options: list = ["all", "unlinked", *entity_ids]

    def option_label(option: object) -> str:
        if option == "all":
            return "Alle referentiebeelden"
        if option == "unlinked":
            return "Nog nergens aan gekoppeld"
        return entity_label(option)

    chosen = ui.select("Toon", options, format_func=option_label, key=f"references_filter_{project.id}")
    if chosen == "unlinked":
        shown = [image for image in images if not image.entity_ids]
    elif chosen in entity_ids:
        shown = [image for image in images if chosen in image.entity_ids]
    else:
        shown = images
    if not shown:
        st.caption("Geen referentiebeelden voor deze keuze.")

    for column, image in ui.grid(shown, 4):
        with column, st.container(border=True):
            ui.show_image(image)
            st.markdown(f"**#{image.id}** {ui.esc(image.title or image.original_filename)}")
            names = ", ".join(entity_label(entity_id) for entity_id in image.entity_ids)
            st.caption(ui.esc(names) if names else "Nog nergens aan gekoppeld")
            if st.button("Bewerken", key=f"reference_edit_{image.id}", icon=":material/edit:"):
                st.session_state[f"reference_editing_{project.id}"] = image.id
                st.rerun()


def _editor(b: Backend, project: Project, images: list[ImageRecord]) -> None:
    """Bewerkpaneel voor het beeld waarbij op 'Bewerken' is geklikt."""
    state_key = f"reference_editing_{project.id}"
    image = next((item for item in images if item.id == st.session_state.get(state_key)), None)
    if image is None:
        return
    entity_ids, entity_label = ui.entity_choices(project.id, REFERENCE_TARGET_KINDS, keep_ids=image.entity_ids)
    with st.container(border=True):
        picture, details = st.columns([1, 2], gap="large")
        with picture:
            ui.show_image(image, large=True)
            st.caption(
                ui.esc(
                    f"{image.width} × {image.height} px · {ui.fmt_bytes(image.byte_size)} · "
                    f"geïmporteerd {ui.fmt_dt(image.created_at)}"
                    + (f" · bron: {image.generator}" if image.generator else "")
                )
            )
        with details:
            st.markdown(f"**Referentiebeeld #{image.id} bewerken**")
            with st.form(f"reference_form_{image.id}", border=False):
                title = st.text_input("Titel", value=image.title)
                notes = st.text_area("Notities", value=image.notes, height=80)
                linked = st.multiselect(
                    "Hoort bij",
                    entity_ids,
                    default=[entity_id for entity_id in image.entity_ids if entity_id in entity_ids],
                    format_func=entity_label,
                    placeholder="Kies een personage, locatie, object of de stijl",
                )
                submitted = st.form_submit_button("Opslaan", type="primary", icon=":material/save:")
            if submitted:
                with ui.error_box():
                    b.images.update_details(image.id, title=title, notes=notes, actor=ui.actor())
                    b.images.set_entities(image.id, linked, actor=ui.actor())
                    st.session_state.pop(state_key, None)
                    ui.flash(f"Referentiebeeld #{image.id} is bijgewerkt.")
                    st.rerun()
            with st.container(horizontal=True):
                if st.button("Sluiten", key=f"reference_close_{image.id}"):
                    st.session_state.pop(state_key, None)
                    st.rerun()
                if st.button("Archiveren", key=f"reference_archive_{image.id}", icon=":material/archive:"):
                    with ui.error_box():
                        b.images.set_archived(image.id, True, actor=ui.actor())
                        st.session_state.pop(state_key, None)
                        ui.flash(f"Referentiebeeld #{image.id} is gearchiveerd.")
                        st.rerun()


def _archived(b: Backend, project: Project) -> None:
    archived = [
        image for image in b.images.list(project.id, kind="reference", include_archived=True) if image.is_archived
    ]
    if not archived:
        return
    with st.expander(f"Gearchiveerde referentiebeelden ({len(archived)})", icon=":material/inventory_2:"):
        for column, image in ui.grid(archived, 6):
            with column:
                ui.show_image(image)
                if st.button("Terugzetten", key=f"reference_unarchive_{image.id}", icon=":material/unarchive:"):
                    with ui.error_box():
                        b.images.set_archived(image.id, False, actor=ui.actor())
                        ui.flash(f"Referentiebeeld #{image.id} is teruggezet.")
                        st.rerun()
