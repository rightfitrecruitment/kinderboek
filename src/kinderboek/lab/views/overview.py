"""Scherm: het overzicht van één boekproject (waar staan we?)."""

from __future__ import annotations

import streamlit as st

from kinderboek.core import Backend, taxonomy
from kinderboek.core.models import Project, ProjectStats

from .. import nav, ui


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    stats = b.projects.stats(project.id)

    st.caption(":material/dashboard: Overzicht")
    st.title(ui.esc(project.title), anchor=False)
    st.markdown(
        ui.status_badge(project.status, taxonomy.PROJECT_STATUSES)
        + f" :gray[laatst gewijzigd {ui.fmt_dt(project.updated_at)}]"
    )
    if project.description:
        st.text(project.description)
    ui.lock_notice(project)

    _metrics(stats)

    st.subheader("Voortgang per scène", anchor=False)
    _scene_progress(b, project)

    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Story Bible", anchor=False)
        _bible_checklist(b, project, stats)
        can_reopen = b.projects.can_reopen(project.id)
        with st.expander("Projectgegevens wijzigen", icon=":material/edit:"):
            _project_form(b, project, can_reopen=can_reopen)
        if can_reopen:
            with st.expander("Project heropenen", icon=":material/lock_open:"):
                _reopen_form(b, project)
    with right:
        st.subheader("Laatste activiteit", anchor=False)
        _recent_activity(b, project)


def _metrics(stats: ProjectStats) -> None:
    columns = st.columns(6)
    columns[0].metric("Scènes", stats.scenes, border=True)
    columns[1].metric("Personages", stats.entities.get("character", 0), border=True)
    locations = stats.entities.get("location", 0)
    objects = stats.entities.get("object", 0)
    columns[2].metric(
        "Wereld",
        locations + objects,
        border=True,
        help=f"{ui.plural(locations, 'locatie', 'locaties')} en {ui.plural(objects, 'object', 'objecten')}.",
    )
    columns[3].metric(
        "Prompts",
        stats.prompts,
        border=True,
        help=f"{stats.prompt_versions} versies in totaal, waarvan {stats.approved_prompts} goedgekeurd voor productie.",
    )
    columns[4].metric(
        "Beelden",
        stats.generated_images,
        border=True,
        help=f"Geïmporteerde generaties. {stats.scenes_with_selected_image} van de {stats.scenes} scènes "
        f"hebben een gekozen beeld. Daarnaast {stats.reference_images} referentiebeelden.",
    )
    columns[5].metric("Open fouten", stats.open_issues, border=True, help=f"{stats.reviews} beoordelingen vastgelegd.")


def _scene_progress(b: Backend, project: Project) -> None:
    scenes = b.scenes.list(project.id)
    if not scenes:
        st.caption("Dit boek heeft nog geen scènes.")
        nav.link("story", label="Scènes toevoegen", icon=":material/add:")
        return
    latest = b.reviews.latest_reviews(project.id)
    open_counts = b.reviews.open_issue_counts(project.id)
    by_scene: dict[int, list] = {}
    for image in b.images.list(project.id, kind="generated"):
        if image.scene_id is not None:
            by_scene.setdefault(image.scene_id, []).append(image)

    rows = []
    for scene in scenes:
        images = by_scene.get(scene.id, [])
        selected = next((image for image in images if image.status == "selected"), None)
        review = latest.get(selected.id) if selected else None
        rows.append(
            {
                "Nr.": scene.position,
                "Scène": scene.title,
                "Tekst": "ja" if scene.story_text else "–",
                "Beelden": len(images),
                "Gekozen beeld": f"#{selected.id}" if selected else "–",
                "Laatste oordeel": taxonomy.REVIEW_VERDICTS.get(review.verdict, review.verdict) if review else "–",
                "Open fouten": sum(open_counts.get(image.id, 0) for image in images),
            }
        )
    st.dataframe(rows, hide_index=True, width="stretch")


def _bible_checklist(b: Backend, project: Project, stats: ProjectStats) -> None:
    pages = {"personalization": "personalization", "story": "story", "style": "world"}
    for kind, page in pages.items():
        entity = b.bible.get_singleton(project.id, kind)
        label = taxonomy.ENTITY_KINDS[kind].label
        if entity is not None and entity.data:
            nav.link(page, label=f"{label} · versie {entity.version_no}", icon=":material/check_circle:")
        else:
            nav.link(page, label=f"{label} · nog niet ingevuld", icon=":material/radio_button_unchecked:")
    nav.link(
        "world",
        label=" · ".join(
            ui.plural(stats.entities.get(kind, 0), spec.label.lower(), spec.label_plural.lower())
            for kind, spec in ((kind, taxonomy.ENTITY_KINDS[kind]) for kind in taxonomy.CAST_KINDS)
        ),
        icon=":material/groups:",
    )

    snapshots = b.snapshots.list(project.id)
    if not snapshots:
        text = "Nog geen snapshot van de Story Bible gemaakt"
    elif b.snapshots.changed_since_latest(project.id):
        text = f"Gewijzigd sinds snapshot v{snapshots[0].version_no}"
    else:
        text = f"Snapshot v{snapshots[0].version_no} is actueel"
    nav.link("history", label=text, icon=":material/history:")


def _recent_activity(b: Backend, project: Project) -> None:
    events = b.projects.events(project.id, limit=8)
    for event in events:
        who = f" · {ui.esc(event.actor)}" if event.actor else ""
        st.markdown(f"{ui.esc(ui.describe_event(event))}  \n:gray[{ui.fmt_dt(event.occurred_at)}{who}]")
    nav.link("history", label="Volledig logboek", icon=":material/arrow_forward:")


def _project_form(b: Backend, project: Project, *, can_reopen: bool) -> None:
    # Alleen de huidige status en de stappen die de backend nu toestaat (heropenen gaat apart, met een reden).
    statuses = [project.status, *b.projects.allowed_statuses(project.id)]
    if can_reopen:
        status_help = "Een afgerond project gaat alleen terug naar productie via Project heropenen, met een reden."
    elif len(statuses) == 1:
        status_help = "De status kan nu niet veranderen; bovenaan staat waarom."
    else:
        status_help = "Je ziet alleen de stappen die vanaf de huidige status mogen."
    with st.form(f"project_details_{project.id}", border=False):
        title = st.text_input("Titel", value=project.title)
        description = st.text_area("Omschrijving", value=project.description, height=80)
        status = st.selectbox(
            "Status",
            statuses,
            index=0,
            format_func=lambda key: taxonomy.PROJECT_STATUSES.get(key, key),
            disabled=len(statuses) == 1,
            help=status_help,
        )
        submitted = st.form_submit_button("Opslaan", type="primary", icon=":material/save:")
    if submitted:
        with ui.error_box():
            b.projects.update(project.id, title=title, description=description, status=status, actor=ui.actor())
            ui.flash("De projectgegevens zijn opgeslagen.")
            st.rerun()


def _reopen_form(b: Backend, project: Project) -> None:
    st.caption(
        "Een afgerond project is alleen-lezen. Heropenen zet het terug naar In productie, zodat je de inhoud weer "
        "kunt aanpassen. De reden komt in het logboek."
    )
    form_name = f"project_reopen_{project.id}"
    prefix = ui.form_key(form_name)
    with st.form(prefix, border=False):
        reason = st.text_area(
            "Waarom heropen je dit project?",
            key=f"{prefix}__reason",
            height=80,
            placeholder="Bijv. de klant wil de naam van de knuffel nog aanpassen",
        )
        submitted = st.form_submit_button("Heropenen", icon=":material/lock_open:")
    if submitted:
        with ui.error_box():
            b.projects.reopen(project.id, reason, actor=ui.actor())
            ui.reset_form(form_name)
            ui.flash("Het project is heropend en staat weer op In productie.")
            st.rerun()
