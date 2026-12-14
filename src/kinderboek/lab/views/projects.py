"""Scherm: boekprojecten aanmaken, openen en archiveren."""

from __future__ import annotations

import streamlit as st

from kinderboek import demo
from kinderboek.core import Backend, taxonomy
from kinderboek.core.models import Project

from .. import nav, ui


def render() -> None:
    b = ui.backend()
    ui.page_header("Projecten", "Elk boek is een project met één centrale Story Bible.")

    projects = b.projects.list(include_archived=True)
    active = [project for project in projects if not project.is_archived]
    archived = [project for project in projects if project.is_archived]
    current_id = st.session_state.get(ui.ACTIVE_PROJECT)

    left, right = st.columns([3, 2], gap="large")
    with right:
        _new_project(b)
        _demo_project(b)
    with left:
        if not active:
            st.info(
                "Er zijn nog geen projecten. Maak rechts je eerste boekproject aan, of begin met het "
                "fictieve voorbeeldproject om het systeem te verkennen.",
                icon=":material/waving_hand:",
            )
        for project in active:
            _project_card(b, project, is_current=project.id == current_id)
        if archived:
            with st.expander(f"Gearchiveerde projecten ({len(archived)})", icon=":material/inventory_2:"):
                st.caption("Archiveren verbergt een project; er wordt niets verwijderd.")
                for project in archived:
                    columns = st.columns([4, 1], vertical_alignment="center")
                    columns[0].markdown(f"**{ui.esc(project.title)}** · gewijzigd {ui.fmt_dt(project.updated_at)}")
                    if columns[1].button("Terugzetten", key=f"unarchive_{project.id}", icon=":material/unarchive:"):
                        with ui.error_box():
                            b.projects.set_archived(project.id, False, actor=ui.actor())
                            ui.flash(f"Project “{project.title}” is teruggezet.")
                            st.rerun()


def _project_card(b: Backend, project: Project, *, is_current: bool) -> None:
    stats = b.projects.stats(project.id)
    cast = sum(stats.entities.get(kind, 0) for kind in taxonomy.CAST_KINDS)
    with st.container(border=True):
        badges = ui.status_badge(project.status, taxonomy.PROJECT_STATUSES)
        if is_current:
            badges += " " + ui.badge("Nu geopend", "primary")
        st.markdown(f"#### {ui.esc(project.title)}\n{badges}")
        if project.description:
            st.text(project.description)
        st.caption(
            " · ".join(
                (
                    ui.plural(stats.scenes, "scène", "scènes"),
                    ui.plural(cast, "personage/locatie/object", "personages, locaties en objecten"),
                    ui.plural(stats.generated_images, "gegenereerd beeld", "gegenereerde beelden"),
                    ui.plural(stats.open_issues, "open fout", "open fouten"),
                    f"gewijzigd {ui.fmt_dt(project.updated_at)}",
                )
            )
        )
        with st.container(horizontal=True):
            if st.button("Openen", key=f"open_{project.id}", type="primary", icon=":material/folder_open:"):
                ui.set_active_project(project.id)
                nav.go("overview")
            if st.button("Archiveren", key=f"archive_{project.id}", icon=":material/archive:"):
                with ui.error_box():
                    b.projects.set_archived(project.id, True, actor=ui.actor())
                    ui.flash(f"Project “{project.title}” is gearchiveerd. Je vindt het onderaan deze pagina terug.")
                    st.rerun()


def _new_project(b: Backend) -> None:
    with st.container(border=True):
        st.markdown("**Nieuw boekproject**")
        with st.form("new_project", border=False):
            title = st.text_input("Titel", placeholder="Bijv. Mila en de verdwenen ster")
            description = st.text_area("Omschrijving (optioneel)", height=80)
            submitted = st.form_submit_button("Project aanmaken", type="primary", icon=":material/add:")
        if submitted:
            with ui.error_box():
                project = b.projects.create(title, description, actor=ui.actor())
                ui.set_active_project(project.id)
                ui.flash(f"Project “{project.title}” is aangemaakt.")
                nav.go("overview")


def _demo_project(b: Backend) -> None:
    with st.container(border=True):
        st.markdown("**Voorbeeldproject**")
        st.caption(
            "Een volledig ingevuld, fictief project om het systeem te verkennen. De beelden zijn getekende "
            "placeholders en géén AI-uitvoer; er zitten met opzet een paar afwijkingen in om te vinden."
        )
        if st.button("Voorbeeldproject aanmaken", key="create_demo", icon=":material/science:"):
            with ui.error_box():
                project = demo.create_demo_project(b, actor=ui.actor())
                ui.set_active_project(project.id)
                ui.flash("Het voorbeeldproject is aangemaakt.")
                nav.go("overview")
