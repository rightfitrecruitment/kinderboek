"""Scherm: de verhaallijn en de scènes (tekst per pagina en beschrijving van de illustratie)."""

from __future__ import annotations

import streamlit as st

from kinderboek.core import Backend, diffing, taxonomy
from kinderboek.core.models import Project, Scene

from .. import nav, ui


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Verhaal en scènes",
        "De grote lijn van het verhaal, en per scène de tekst en de gewenste illustratie.",
        project=project,
    )
    section = ui.switch("Onderdeel", {"scenes": "Scènes", "story": "Verhaallijn"}, f"story_section_{project.id}")
    if section == "story":
        st.caption(taxonomy.STORY.intro)
        ui.singleton_editor(project, "story")
    else:
        _scenes(b, project)


def _scenes(b: Backend, project: Project) -> None:
    scenes = b.scenes.list(project.id)
    by_id = {scene.id: scene for scene in scenes}
    labels = ui.labels_for((scene.id, ui.scene_label(scene)) for scene in scenes)
    list_key = f"scenes_{project.id}"

    left, right = st.columns([1, 3], gap="large")
    with left:
        selected_id = ui.master_list(
            list_key,
            list(by_id),
            lambda scene_id: labels[scene_id],
            new_label="Nieuwe scène",
            empty_text="Nog geen scènes.",
        )
        _archived(b, project)
    with right:
        if selected_id is None:
            _create(b, project, list_key, can_cancel=bool(scenes))
        else:
            _detail(b, project, by_id[selected_id], total=len(scenes))


def _inputs(project_id: int, scene: Scene | None, prefix: str) -> tuple[str, str, str, list[int]]:
    """De invulvelden van een scène (binnen een formulier)."""
    linked = scene.entity_ids if scene else ()
    title = st.text_input(
        "Titel",
        value=scene.title if scene else "",
        key=f"{prefix}__title",
        placeholder="Bijv. Mila vindt de sleutel",
    )
    story_text = st.text_area(
        "Verhaaltekst op deze pagina",
        value=scene.story_text if scene else "",
        key=f"{prefix}__text",
        height=170,
    )
    brief = st.text_area(
        "Wat moet er op de illustratie te zien zijn?",
        value=scene.illustration_brief if scene else "",
        key=f"{prefix}__brief",
        height=130,
        help="Beschrijf handeling, compositie, emotie en belangrijke details. Dit is de basis voor de prompt "
        "en voor de latere controle of het beeld bij het verhaal past.",
    )
    ids, label = ui.entity_choices(project_id, keep_ids=linked)
    entity_ids = st.multiselect(
        "Wie en wat komt erin voor?",
        ids,
        default=[entity_id for entity_id in linked if entity_id in ids],
        format_func=label,
        key=f"{prefix}__entities",
        placeholder="Kies personages, locaties en objecten",
        help="Deze koppeling maakt het mogelijk om één personage of object door het hele boek heen te vergelijken.",
    )
    return title, story_text, brief, entity_ids


def _create(b: Backend, project: Project, list_key: str, *, can_cancel: bool) -> None:
    st.subheader("Nieuwe scène", anchor=False)
    st.caption("De scène komt achteraan in het boek. Je kunt hem daarna verplaatsen.")
    form_name = f"new_scene_{project.id}"
    prefix = ui.form_key(form_name)
    with st.form(prefix):
        title, story_text, brief, entity_ids = _inputs(project.id, None, prefix)
        submitted = st.form_submit_button("Toevoegen", type="primary", icon=":material/add:")
    if submitted:
        with ui.error_box():
            scene = b.scenes.create(project.id, title, story_text, brief, entity_ids, actor=ui.actor())
            ui.reset_form(form_name)
            ui.select_in_master_list(list_key, scene.id)
            ui.flash(f"Scène “{scene.title}” is toegevoegd.")
            st.rerun()
    if can_cancel and st.button("Annuleren", key=f"{list_key}_cancel"):
        ui.cancel_create(list_key)
        st.rerun()


def _detail(b: Backend, project: Project, scene: Scene, *, total: int) -> None:
    head = st.columns([4, 3], vertical_alignment="bottom")
    head[0].subheader(f"Scène {scene.position} · {ui.esc(scene.title)}", anchor=False)
    with head[1], st.container(horizontal=True, horizontal_alignment="right"):
        earlier = st.button(
            "Eerder", key=f"scene_up_{scene.id}", icon=":material/arrow_upward:", disabled=scene.position <= 1
        )
        later = st.button(
            "Later", key=f"scene_down_{scene.id}", icon=":material/arrow_downward:", disabled=scene.position >= total
        )
        archive = st.button("Archiveren", key=f"scene_archive_{scene.id}", icon=":material/archive:")
    if earlier or later:
        with ui.error_box():
            b.scenes.move(scene.id, -1 if earlier else 1, actor=ui.actor())
            st.rerun()
    if archive:
        with ui.error_box():
            b.scenes.set_archived(scene.id, True, actor=ui.actor())
            ui.flash(f"Scène “{scene.title}” is gearchiveerd.")
            st.rerun()
    st.caption(ui.version_caption(scene.version_no, scene.updated_at, scene.updated_by))

    prefix = f"scene_{scene.id}_v{scene.version_no}"
    with st.form(f"form_{prefix}"):
        title, story_text, brief, entity_ids = _inputs(project.id, scene, prefix)
        note = ui.change_note_input(f"{prefix}__note")
        submitted = st.form_submit_button("Opslaan", type="primary", icon=":material/save:")
    if submitted:
        with ui.error_box():
            saved = b.scenes.update(
                scene.id, title, story_text, brief, entity_ids, change_note=note, actor=ui.actor()
            )
            ui.report_saved("Scène", scene.version_no, saved.version_no)
            st.rerun()

    _production(b, project, scene)

    names = {entity.id: entity.name for entity in b.bible.list_entities(project.id, include_archived=True)}
    ui.history_panel(
        b.scenes.history(scene.id),
        to_text=lambda version: diffing.scene_text(
            version.title,
            version.story_text,
            version.illustration_brief,
            [names.get(entity_id, f"#{entity_id}") for entity_id in version.entity_ids],
        ),
        restore=lambda version_no: b.scenes.restore(scene.id, version_no, actor=ui.actor()),
        current_no=scene.version_no,
        key=f"scene_{scene.id}",
    )


def _production(b: Backend, project: Project, scene: Scene) -> None:
    """Welke prompts en beelden horen al bij deze scène?"""
    images = b.images.list(project.id, kind="generated", scene_id=scene.id)
    prompts = [prompt for prompt in b.prompts.list(project.id) if prompt.scene_id == scene.id]
    selected = next((image for image in images if image.status == "selected"), None)
    with st.container(border=True):
        st.markdown("**Productie van deze scène**")
        summary = ui.plural(len(images), "gegenereerd beeld", "gegenereerde beelden")
        summary += f" · beeld #{selected.id} is gekozen voor het boek" if selected else " · nog geen beeld gekozen"
        summary += " · " + ui.plural(len(prompts), "prompt", "prompts")
        st.caption(summary)
        for column, image in ui.grid(images[:6], 6):
            with column:
                ui.show_image(image)
        with st.container(horizontal=True):
            if st.button("Beelden van deze scène", key=f"scene_images_{scene.id}", icon=":material/image:"):
                st.session_state["images_request"] = {"scene_id": scene.id}
                nav.go("images")
            nav.link("prompts", label="Prompts", icon=":material/edit_note:")


def _archived(b: Backend, project: Project) -> None:
    archived = [scene for scene in b.scenes.list(project.id, include_archived=True) if scene.is_archived]
    if not archived:
        return
    with st.expander(f"Gearchiveerd ({len(archived)})", icon=":material/inventory_2:"):
        for scene in archived:
            st.text(scene.title)
            if st.button("Terugzetten", key=f"unarchive_scene_{scene.id}", icon=":material/unarchive:"):
                with ui.error_box():
                    b.scenes.set_archived(scene.id, False, actor=ui.actor())
                    ui.flash(f"Scène “{scene.title}” staat weer achteraan in het boek.")
                    st.rerun()
