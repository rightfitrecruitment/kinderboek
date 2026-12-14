"""Navigatie tussen de schermen.

``app.py`` vult bij elke run het register ``PAGES``. Schermen gebruiken ``go()`` om naar een
ander scherm te springen, of ``request()`` vanuit een callback of test (daar kan Streamlit
niet direct van pagina wisselen).

Het actieve project staat in de sessie én als ``?project=<id>`` in de URL. Daardoor blijft
het na het verversen van de browser gekozen en kun je een link naar een project bewaren.
"""

from __future__ import annotations

import streamlit as st

#: Alle schermen: sleutel -> st.Page. Wordt gevuld door ``kinderboek.lab.app``.
PAGES: dict[str, object] = {}

#: Sleutel in de sessie waaronder het actieve project wordt onthouden.
ACTIVE_PROJECT = "active_project_id"

#: Naam van de URL-parameter met het actieve project.
PROJECT_PARAM = "project"

_REQUEST_KEY = "_nav_request"


def go(page_key: str) -> None:
    """Spring direct naar een ander scherm. Het actieve project blijft in de URL staan."""
    st.switch_page(PAGES[page_key], query_params=project_params())


def request(page_key: str) -> None:
    """Vraag een paginawissel aan voor de volgende run."""
    st.session_state[_REQUEST_KEY] = page_key


def handle_request() -> None:
    """Voer een aangevraagde paginawissel uit. Wordt aan het begin van elke run aangeroepen."""
    page_key = st.session_state.pop(_REQUEST_KEY, None)
    if page_key in PAGES:
        go(page_key)


def link(page_key: str, *, label: str | None = None, icon: str | None = None, disabled: bool = False) -> None:
    """Een link naar een scherm (in het menu of in een tekst)."""
    st.page_link(PAGES[page_key], label=label, icon=icon, disabled=disabled, query_params=project_params())


def project_params() -> dict[str, str]:
    project_id = st.session_state.get(ACTIVE_PROJECT)
    return {PROJECT_PARAM: str(project_id)} if project_id is not None else {}
