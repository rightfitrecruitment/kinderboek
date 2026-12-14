"""Scherm: alle geconstateerde fouten van een project, met filters en afhandeling.

De categorieën zijn dezelfde als die van de latere automatische vergelijkende analyse. Dit
overzicht is daarmee ook de meetlat: welke fouten vond een mens, en welke vindt straks de controle?
"""

from __future__ import annotations

import csv
import io

import streamlit as st

from kinderboek.core import Backend, taxonomy
from kinderboek.core.models import ImageRecord, Issue, Project

from .. import nav, ui


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Fouten",
        "Alle afwijkingen die bij het vergelijken en beoordelen zijn gevonden, met hun afhandeling.",
        project=project,
    )
    issues = b.reviews.list_issues(project.id)
    if not issues:
        st.info(
            "Er zijn nog geen fouten vastgelegd. Dat doe je bij Vergelijken of Beoordelen.",
            icon=":material/info:",
        )
        nav.link("compare", label="Naar Vergelijken", icon=":material/compare:")
        return

    images = {image.id: image for image in b.images.list(project.id, include_archived=True)}
    _scene_ids, scene_label = ui.scene_choices(project.id)
    entity_ids, entity_label = ui.entity_choices(
        project.id, keep_ids={issue.entity_id for issue in issues if issue.entity_id is not None}
    )

    _summary(issues)
    shown = _filter(project, issues, entity_ids, entity_label)
    st.caption(f"{len(shown)} van {ui.plural(len(issues), 'fout', 'fouten')}")

    def image_option(image_id: int) -> str:
        image = images.get(image_id)
        return ui.image_label(image, scene_label) if image else f"#{image_id}"

    fix_candidates = [image.id for image in images.values() if image.kind == "generated" and not image.is_archived]
    for issue in shown:
        ui.issue_card(
            issue,
            entity_label=entity_label,
            image_ids=[image_id for image_id in fix_candidates if image_id != issue.image_id],
            image_option=image_option,
            thumbnail=images.get(issue.image_id),
        )

    st.download_button(
        "Download als CSV",
        data=_csv(issues, images, entity_label),
        file_name=f"fouten-project-{project.id}.csv",
        mime="text/csv",
        icon=":material/download:",
        on_click="ignore",
        help="Alle fouten van dit project, bijvoorbeeld voor analyse in een spreadsheet.",
    )


def _summary(issues: list[Issue]) -> None:
    statuses = list(taxonomy.ISSUE_STATUSES)
    columns = st.columns(len(statuses))
    for column, status in zip(columns, statuses, strict=True):
        column.metric(
            taxonomy.ISSUE_STATUSES[status], sum(1 for issue in issues if issue.status == status), border=True
        )
    rows = []
    for category, label in taxonomy.ISSUE_CATEGORIES.items():
        in_category = [issue for issue in issues if issue.category == category]
        if in_category:
            rows.append(
                {
                    "Categorie": label,
                    "Open": sum(1 for issue in in_category if issue.status == "open"),
                    "Waarvan ernstig": sum(
                        1 for issue in in_category if issue.status == "open" and issue.severity == "high"
                    ),
                    "Totaal": len(in_category),
                }
            )
    with st.expander("Verdeling per categorie", icon=":material/bar_chart:"):
        st.dataframe(rows, hide_index=True, width="stretch")


def _filter(project: Project, issues: list[Issue], entity_ids: list[int], entity_label) -> list[Issue]:
    status_options = ["open", "all", *[status for status in taxonomy.ISSUE_STATUSES if status != "open"]]
    category_options = ["all", *taxonomy.ISSUE_CATEGORIES]
    entity_options: list = ["all", *entity_ids]
    columns = st.columns(3)
    with columns[0]:
        status = ui.select(
            "Status",
            status_options,
            format_func=lambda option: "Alle statussen" if option == "all" else taxonomy.ISSUE_STATUSES[option],
            key=f"issues_status_{project.id}",
        )
    with columns[1]:
        category = ui.select(
            "Categorie",
            category_options,
            format_func=lambda option: "Alle categorieën" if option == "all" else taxonomy.ISSUE_CATEGORIES[option],
            key=f"issues_category_{project.id}",
        )
    with columns[2]:
        entity = ui.select(
            "Betreft",
            entity_options,
            format_func=lambda option: "Alles" if option == "all" else entity_label(option),
            key=f"issues_entity_{project.id}",
        )
    return [
        issue
        for issue in issues
        if (status == "all" or issue.status == status)
        and (category == "all" or issue.category == category)
        and (entity == "all" or issue.entity_id == entity)
    ]


def _csv(issues: list[Issue], images: dict[int, ImageRecord], entity_label) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(
        [
            "fout",
            "beeld",
            "scene_id",
            "categorie",
            "ernst",
            "status",
            "beschrijving",
            "betreft",
            "vergeleken_met_beeld",
            "gevonden_door",
            "gemeld_door",
            "gemeld_op",
            "opgelost_in_beeld",
            "toelichting_afhandeling",
            "bijgewerkt_op",
        ]
    )
    for issue in issues:
        image = images.get(issue.image_id)
        writer.writerow(
            [
                issue.id,
                issue.image_id,
                image.scene_id if image and image.scene_id is not None else "",
                taxonomy.ISSUE_CATEGORIES.get(issue.category, issue.category),
                taxonomy.ISSUE_SEVERITIES.get(issue.severity, issue.severity),
                taxonomy.ISSUE_STATUSES.get(issue.status, issue.status),
                _csv_text(issue.description),
                _csv_text(entity_label(issue.entity_id)) if issue.entity_id is not None else "",
                issue.compared_image_id or "",
                taxonomy.ISSUE_DETECTORS.get(issue.detected_by, issue.detected_by),
                _csv_text(issue.reported_by),
                issue.created_at,
                issue.resolved_in_image_id or "",
                _csv_text(issue.resolution_note),
                issue.updated_at,
            ]
        )
    return ("﻿" + buffer.getvalue()).encode("utf-8")  # BOM: Excel herkent dan de lettertekens


def _csv_text(value: str) -> str:
    """Voorkom dat een spreadsheet tekst die met =, +, - of @ begint als formule uitvoert."""
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value
