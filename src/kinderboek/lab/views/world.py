"""Scherm: personages, locaties, objecten en de illustratiestijl."""

from __future__ import annotations

import streamlit as st

from kinderboek.core import Backend, taxonomy
from kinderboek.core.models import Entity, Project

from .. import nav, ui

NEW_LABELS = {"character": "Nieuw personage", "location": "Nieuwe locatie", "object": "Nieuw object"}


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Personages en wereld",
        "Alles wat in het boek terugkomt en er dus op elke pagina hetzelfde uit moet zien.",
        project=project,
    )
    sections = {kind: taxonomy.ENTITY_KINDS[kind].label_plural for kind in taxonomy.CAST_KINDS}
    sections["style"] = taxonomy.STYLE.label
    section = ui.switch("Onderdeel", sections, f"world_section_{project.id}")
    st.caption(taxonomy.ENTITY_KINDS[section].intro)

    if section == "style":
        style = ui.singleton_editor(project, "style")
        if style is not None:
            _usage(b, style)
    else:
        _cast(b, project, section)


def _cast(b: Backend, project: Project, kind: str) -> None:
    spec = taxonomy.ENTITY_KINDS[kind]
    entities = b.bible.list_entities(project.id, kind)
    by_id = {entity.id: entity for entity in entities}
    labels = ui.labels_for((entity.id, entity.name) for entity in entities)
    list_key = f"world_{kind}_{project.id}"

    left, right = st.columns([1, 3], gap="large")
    with left:
        selected_id = ui.master_list(
            list_key,
            list(by_id),
            lambda entity_id: labels[entity_id],
            new_label=NEW_LABELS[kind],
            empty_text=f"Nog geen {spec.label_plural.lower()}.",
        )
        _archived(b, project, kind)
    with right:
        if selected_id is None:
            _create(b, project, spec, list_key, can_cancel=bool(entities))
        else:
            _detail(b, by_id[selected_id], spec)


def _create(b: Backend, project: Project, spec: taxonomy.EntityKind, list_key: str, *, can_cancel: bool) -> None:
    st.subheader(NEW_LABELS[spec.key], anchor=False)
    form_name = f"new_{spec.key}_{project.id}"
    prefix = ui.form_key(form_name)
    with st.form(prefix):
        name = st.text_input("Naam", key=f"{prefix}__name")
        values = ui.entity_fields(spec, {}, prefix)
        submitted = st.form_submit_button("Toevoegen", type="primary", icon=":material/add:")
    if submitted:
        with ui.error_box():
            entity = b.bible.create_entity(project.id, spec.key, name, values, actor=ui.actor())
            ui.reset_form(form_name)
            ui.select_in_master_list(list_key, entity.id)
            ui.flash(f"{spec.label} “{entity.name}” is toegevoegd.")
            st.rerun()
    if can_cancel and st.button("Annuleren", key=f"{list_key}_cancel"):
        ui.cancel_create(list_key)
        st.rerun()


def _detail(b: Backend, entity: Entity, spec: taxonomy.EntityKind) -> None:
    head = st.columns([5, 2], vertical_alignment="bottom")
    head[0].subheader(ui.esc(entity.name), anchor=False)
    with head[1], st.container(horizontal=True, horizontal_alignment="right"):
        archive = st.button("Archiveren", key=f"archive_entity_{entity.id}", icon=":material/archive:")
    if archive:
        with ui.error_box():
            b.bible.set_archived(entity.id, True, actor=ui.actor())
            ui.flash(f"{spec.label} “{entity.name}” is gearchiveerd.")
            st.rerun()
    st.caption(ui.version_caption(entity.version_no, entity.updated_at, entity.updated_by))

    prefix = f"entity_{entity.id}_v{entity.version_no}"
    with st.form(f"form_{prefix}"):
        name = st.text_input("Naam", value=entity.name, key=f"{prefix}__name")
        values = ui.entity_fields(spec, entity.data, prefix)
        note = ui.change_note_input(f"{prefix}__note")
        submitted = st.form_submit_button("Opslaan", type="primary", icon=":material/save:")
    if submitted:
        with ui.error_box():
            saved = b.bible.update_entity(entity.id, name, values, change_note=note, actor=ui.actor())
            ui.report_saved(spec.label, entity.version_no, saved.version_no)
            st.rerun()

    _usage(b, entity)
    ui.entity_history(entity)


def _usage(b: Backend, entity: Entity) -> None:
    """Waar komt dit onderdeel voor, en welke beelden horen erbij?"""
    images = b.images.for_entity(entity.id)
    references = [image for image in images if image.kind == "reference"]
    generated = [image for image in images if image.kind == "generated"]
    with st.container(border=True):
        st.markdown("**Gebruik en beelden**")
        if entity.kind in taxonomy.CAST_KINDS:
            scenes = b.scenes.featuring(entity.id)
            if scenes:
                st.markdown("Komt voor in: " + ", ".join(ui.esc(ui.scene_label(scene)) for scene in scenes))
            else:
                st.caption("Nog aan geen enkele scène gekoppeld. Koppelen doe je bij de scène zelf.")
        st.caption(
            ui.plural(len(references), "referentiebeeld", "referentiebeelden")
            + (
                f" · {ui.plural(len(generated), 'gegenereerd beeld', 'gegenereerde beelden')} van scènes met dit onderdeel"
                if entity.kind in taxonomy.CAST_KINDS
                else ""
            )
        )
        for column, image in ui.grid(references[:6], 6):
            with column:
                ui.show_image(image)
        with st.container(horizontal=True):
            nav.link("references", label="Referentiebeelden beheren", icon=":material/photo_library:")
            if len(images) >= 2 and st.button(
                "Vergelijk door het boek heen", key=f"compare_entity_{entity.id}", icon=":material/compare:"
            ):
                st.session_state["compare_request"] = {"mode": "entity", "entity_id": entity.id}
                nav.go("compare")


def _archived(b: Backend, project: Project, kind: str) -> None:
    archived = [
        entity for entity in b.bible.list_entities(project.id, kind, include_archived=True) if entity.is_archived
    ]
    if not archived:
        return
    with st.expander(f"Gearchiveerd ({len(archived)})", icon=":material/inventory_2:"):
        for entity in archived:
            st.text(entity.name)
            if st.button("Terugzetten", key=f"unarchive_entity_{entity.id}", icon=":material/unarchive:"):
                with ui.error_box():
                    b.bible.set_archived(entity.id, False, actor=ui.actor())
                    ui.flash(f"“{entity.name}” is teruggezet.")
                    st.rerun()
