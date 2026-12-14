"""Het Production Lab: navigatie, zijbalk en het actieve project.

Gestart via ``streamlit run app.py`` (het bestand in de hoofdmap van het project).
Dit bestand regelt alleen het raamwerk; elk scherm staat in ``views/``.
"""

from __future__ import annotations

import streamlit as st

from kinderboek import __version__
from kinderboek.core import KinderboekError
from kinderboek.core.models import Project

from . import nav, ui
from .views import (
    book,
    compare,
    history,
    images,
    issues,
    overview,
    personalization,
    projects,
    prompts,
    references,
    review,
    story,
    system,
    world,
)

#: Het menu: (kop, ((sleutel, titel, icoon, scherm, heeft een actief project nodig), ...)).
MENU = (
    ("", (("projects", "Projecten", ":material/library_books:", projects.render, False),)),
    ("Project", (("overview", "Overzicht", ":material/dashboard:", overview.render, True),)),
    (
        "Story Bible",
        (
            ("personalization", "Personalisatie", ":material/face:", personalization.render, True),
            ("story", "Verhaal en scènes", ":material/auto_stories:", story.render, True),
            ("world", "Personages en wereld", ":material/groups:", world.render, True),
            ("references", "Referentiebeelden", ":material/photo_library:", references.render, True),
        ),
    ),
    (
        "Productie",
        (
            ("prompts", "Prompts", ":material/edit_note:", prompts.render, True),
            ("images", "Gegenereerde beelden", ":material/image:", images.render, True),
        ),
    ),
    (
        "Kwaliteit",
        (
            ("compare", "Vergelijken", ":material/compare:", compare.render, True),
            ("review", "Beoordelen", ":material/rate_review:", review.render, True),
            ("issues", "Fouten", ":material/bug_report:", issues.render, True),
        ),
    ),
    ("Boek", (("book", "Opmaak en export", ":material/menu_book:", book.render, True),)),
    (
        "Beheer",
        (
            ("history", "Versies en logboek", ":material/history:", history.render, True),
            ("system", "Systeem", ":material/settings:", system.render, False),
        ),
    ),
)

DEFAULT_PAGE = "projects"


def main() -> None:
    st.set_page_config(
        page_title="Kinderboek · Production Lab",
        page_icon=":material/auto_stories:",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    pages = {
        key: st.Page(render, title=title, icon=icon, url_path=key, default=(key == DEFAULT_PAGE))
        for _section, entries in MENU
        for key, title, icon, render, _needs_project in entries
    }
    nav.PAGES = pages
    current = st.navigation(list(pages.values()), position="hidden")

    try:
        ui.backend()
    except KinderboekError as exc:
        st.error(f"De gegevensopslag kon niet worden geopend: {exc}", icon=":material/error:")
        st.stop()

    # Eerst het actieve project bepalen: een paginawissel neemt het mee in de URL.
    project = _sync_active_project()
    nav.handle_request()
    _sidebar(project)
    ui.show_flash()
    current.run()


# ----------------------------------------------------------------------------
# Actief project
# ----------------------------------------------------------------------------


def _sync_active_project() -> Project | None:
    """Bepaal het actieve project en houd sessie en URL daarmee in de pas."""
    if ui.ACTIVE_PROJECT not in st.session_state:
        # Nieuwe browsersessie (start of verversen): neem het project over uit de URL,
        # of anders het project waaraan het laatst is gewerkt.
        st.session_state[ui.ACTIVE_PROJECT] = _initial_project_id()
    project = ui.current_project()  # None als het niet (meer) bestaat of gearchiveerd is
    st.session_state[ui.ACTIVE_PROJECT] = project.id if project else None

    wanted = str(project.id) if project else None
    if st.query_params.get(nav.PROJECT_PARAM) != wanted:
        if wanted is None:
            st.query_params.pop(nav.PROJECT_PARAM, None)
        else:
            st.query_params[nav.PROJECT_PARAM] = wanted
    return project


def _initial_project_id() -> int | None:
    b = ui.backend()
    for candidate in (st.query_params.get(nav.PROJECT_PARAM), b.settings.get("last_project_id")):
        try:
            project = b.projects.find(int(candidate)) if candidate else None
        except ValueError:
            project = None
        if project is not None and not project.is_archived:
            return project.id
    return None


# ----------------------------------------------------------------------------
# Zijbalk
# ----------------------------------------------------------------------------


def _sidebar(project: Project | None) -> None:
    b = ui.backend()
    with st.sidebar:
        st.markdown("## :material/auto_stories: Kinderboek")
        st.caption("Production Lab · interne werkomgeving")

        projects_list = b.projects.list()
        if projects_list:
            ids = [item.id for item in projects_list]
            labels = ui.labels_for((item.id, item.title) for item in projects_list)
            st.session_state["_project_select"] = project.id if project else None
            st.selectbox(
                "Actief project",
                ids,
                index=None,
                format_func=lambda project_id: labels.get(project_id, f"Project #{project_id}"),
                key="_project_select",
                placeholder="Kies een project",
                on_change=_on_project_selected,
            )

        for section, entries in MENU:
            if section:
                st.caption(section.upper())
            for key, _title, _icon, _render, needs_project in entries:
                nav.link(key, disabled=needs_project and project is None)

        st.divider()
        if "actor_name" not in st.session_state:
            st.session_state["actor_name"] = b.settings.get("actor_name")
        st.session_state["_actor_input"] = st.session_state["actor_name"]
        st.text_input(
            "Je naam",
            key="_actor_input",
            placeholder="Bijv. Sanne",
            on_change=_on_actor_changed,
            help="Wordt vastgelegd bij wijzigingen, beoordelingen en geconstateerde fouten.",
        )
        st.caption(f"Versie {__version__} · lokale opslag · nog geen AI-koppelingen")


def _on_project_selected() -> None:
    ui.set_active_project(st.session_state.get("_project_select"))


def _on_actor_changed() -> None:
    name = (st.session_state.get("_actor_input") or "").strip()
    st.session_state["actor_name"] = name
    ui.backend().settings.set("actor_name", name)
