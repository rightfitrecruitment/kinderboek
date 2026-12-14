"""Scherm: snapshots van de hele Story Bible en het logboek van het project."""

from __future__ import annotations

import streamlit as st

from kinderboek.core import Backend, diffing
from kinderboek.core.models import Project
from kinderboek.core.snapshots import summarize_changes

from .. import ui

CURRENT = "current"


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Versies en logboek",
        "Leg de hele Story Bible vast op een belangrijk moment, vergelijk momentopnamen en zie wie wat wanneer deed.",
        project=project,
    )
    section = ui.switch(
        "Onderdeel",
        {"snapshots": "Snapshots van de Story Bible", "log": "Logboek"},
        f"history_section_{project.id}",
    )
    if section == "log":
        _log(b, project)
    else:
        _snapshots(b, project)


def _snapshots(b: Backend, project: Project) -> None:
    snapshots = b.snapshots.list(project.id)  # nieuwste eerst
    st.caption(
        "Elk onderdeel en elke scène heeft zijn eigen versiegeschiedenis. Een snapshot legt daarbovenop de toestand "
        "van het héle project vast als één document, bijvoorbeeld vóór een feedbackronde of bij een oplevering."
    )
    changed = b.snapshots.changed_since_latest(project.id)
    if not snapshots:
        st.info("Er is nog geen snapshot gemaakt.", icon=":material/info:")
    elif changed:
        st.warning(
            f"De Story Bible is gewijzigd sinds snapshot v{snapshots[0].version_no}.", icon=":material/edit_note:"
        )
    else:
        st.success(f"Snapshot v{snapshots[0].version_no} is nog actueel.", icon=":material/task_alt:")

    form_name = f"new_snapshot_{project.id}"
    with st.form(ui.form_key(form_name)):
        st.markdown("**Nieuwe snapshot**")
        columns = st.columns([1, 2])
        label = columns[0].text_input("Label", placeholder="Bijv. na feedbackronde 1")
        note = columns[1].text_input("Toelichting (optioneel)")
        submitted = st.form_submit_button("Huidige stand vastleggen", type="primary", icon=":material/photo_camera:")
    if submitted:
        with ui.error_box():
            snapshot = b.snapshots.create(project.id, label, note, actor=ui.actor())
            ui.reset_form(form_name)
            ui.flash(f"Snapshot v{snapshot.version_no} is vastgelegd.")
            st.rerun()

    current = b.snapshots.export_current(project.id)
    st.download_button(
        "Download de huidige Story Bible (JSON)",
        data=diffing.pretty_json(current).encode("utf-8"),
        file_name=f"story-bible-project-{project.id}-huidig.json",
        mime="application/json",
        icon=":material/download:",
        on_click="ignore",
    )
    if not snapshots:
        return

    by_id = {snapshot.id: snapshot for snapshot in snapshots}

    def snapshot_label(option: object) -> str:
        if option == CURRENT:
            return "Huidige stand (nog niet vastgelegd)"
        snapshot = by_id[option]
        text = f"v{snapshot.version_no} · {ui.fmt_dt(snapshot.created_at)}"
        return f"{text} · {snapshot.label}" if snapshot.label else text

    st.subheader("Vastgelegde snapshots", anchor=False)
    st.dataframe(
        [
            {
                "Versie": f"v{snapshot.version_no}",
                "Label": snapshot.label,
                "Toelichting": snapshot.note,
                "Vastgelegd": ui.fmt_dt(snapshot.created_at),
                "Door": snapshot.created_by,
                "Controlegetal": snapshot.content_hash[:12],
            }
            for snapshot in snapshots
        ],
        hide_index=True,
        width="stretch",
    )

    st.subheader("Vergelijken", anchor=False)
    columns = st.columns(2)
    old_options = list(by_id)
    new_options: list = [CURRENT, *by_id]
    old_id = columns[0].selectbox(
        "Van", old_options, format_func=snapshot_label, key=f"snapshot_old_{project.id}_{len(snapshots)}"
    )
    new_id = columns[1].selectbox(
        "Naar", new_options, format_func=snapshot_label, key=f"snapshot_new_{project.id}_{len(snapshots)}"
    )
    if old_id not in by_id:
        old_id = old_options[0]
    old_content = b.snapshots.content(old_id)
    new_content = current if new_id not in by_id else b.snapshots.content(new_id)
    if old_id == new_id:
        st.caption("Kies twee verschillende momentopnamen.")
    else:
        changes = summarize_changes(old_content, new_content)
        if changes:
            st.markdown("\n".join(f"- {ui.esc(line)}" for line in changes))
        else:
            st.caption("Geen verschillen.")
        with st.expander("Technisch verschil (JSON)", icon=":material/data_object:"):
            diff = diffing.unified_diff(
                diffing.pretty_json(old_content),
                diffing.pretty_json(new_content),
                snapshot_label(old_id),
                snapshot_label(new_id),
            )
            st.code(diff or "Geen verschillen.", language="diff")
    st.download_button(
        f"Download snapshot v{by_id[old_id].version_no} (JSON)",
        data=diffing.pretty_json(old_content).encode("utf-8"),
        file_name=f"story-bible-project-{project.id}-v{by_id[old_id].version_no}.json",
        mime="application/json",
        icon=":material/download:",
        on_click="ignore",
        key=f"snapshot_download_{old_id}",
    )


def _log(b: Backend, project: Project) -> None:
    st.caption("Elke wijziging in dit project wordt automatisch vastgelegd. Het logboek kan niet worden aangepast.")
    limit = st.selectbox(
        "Aantal regels",
        [50, 200, 1000],
        format_func=lambda count: f"Laatste {count}",
        key=f"log_limit_{project.id}",
    )
    events = b.projects.events(project.id, limit=limit or 50)
    st.dataframe(
        [
            {
                "Wanneer": ui.fmt_dt(event.occurred_at),
                "Wie": event.actor,
                "Wat": ui.describe_event(event),
            }
            for event in events
        ],
        hide_index=True,
        width="stretch",
    )
