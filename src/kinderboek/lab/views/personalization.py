"""Scherm: de personalisatiegegevens van het kind voor wie het boek wordt gemaakt."""

from __future__ import annotations

import streamlit as st

from kinderboek.core import taxonomy

from .. import ui


def render() -> None:
    project = ui.require_project()
    ui.page_header("Personalisatie", taxonomy.PERSONALIZATION.intro, project=project)
    st.warning(
        "Voer in deze fase alleen verzonnen gegevens in, geen gegevens van echte kinderen of klanten.",
        icon=":material/shield_person:",
    )
    ui.singleton_editor(project, "personalization")
