"""Scherm: prompts en hun versies.

Experimentele versies en de goedgekeurde productieversie staan hier naast elkaar, maar zijn
altijd duidelijk van elkaar te onderscheiden.
"""

from __future__ import annotations

from collections import Counter

import streamlit as st

from kinderboek.core import Backend, diffing, taxonomy
from kinderboek.core.models import Project, Prompt, PromptVersion

from .. import ui

STATUS_ICONS = {
    "experimental": ":material/science:",
    "approved": ":material/verified:",
    "superseded": ":material/history:",
    "rejected": ":material/block:",
}

#: Hoe de knop voor een nieuwe status eruitziet (knoptekst, icoon, knoptype). Welke knoppen er
#: staan, beslist de backend (``prompts.allowed_statuses``); dit scherm tekent ze alleen.
STATUS_BUTTONS = {
    "approved": ("Goedkeuren voor productie", ":material/verified:", "primary"),
    "rejected": ("Afkeuren", ":material/block:", "secondary"),
}


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Prompts",
        "Elke aanpassing is een nieuwe versie. Alleen een goedgekeurde versie geldt als productieconfiguratie; "
        "experimenten blijven daarnaast bewaard.",
        project=project,
    )
    st.caption(
        ":material/info: Dit systeem stuurt nog geen prompts naar een beeldmodel. Kopieer de prompt naar je eigen "
        "generator en importeer het resultaat bij Gegenereerde beelden."
    )

    prompts = b.prompts.list(project.id)
    by_id = {prompt.id: prompt for prompt in prompts}
    labels = ui.labels_for((prompt.id, prompt.name) for prompt in prompts)
    list_key = f"prompts_{project.id}"

    left, right = st.columns([1, 3], gap="large")
    with left:
        selected_id = ui.master_list(
            list_key,
            list(by_id),
            lambda prompt_id: labels[prompt_id],
            new_label="Nieuwe prompt",
            empty_text="Nog geen prompts.",
            captions=[_production_caption(prompt) for prompt in prompts],
        )
        _archived(b, project)
    with right:
        if selected_id is None:
            _create(b, project, list_key, can_cancel=bool(prompts))
        else:
            _detail(b, project, by_id[selected_id])


def _production_caption(prompt: Prompt) -> str:
    production = (
        f"productie: v{prompt.approved_version_no}" if prompt.approved_version_no else "nog geen productieversie"
    )
    return f"{ui.plural(prompt.version_count, 'versie', 'versies')} · {production}"


def _content_inputs(prefix: str, base: PromptVersion | None) -> tuple[str, str, str, str]:
    """De invulvelden voor de inhoud van een promptversie (binnen een formulier)."""
    text = st.text_area("Prompt", value=base.text if base else "", key=f"{prefix}__text", height=220)
    negative = st.text_area(
        "Negatieve prompt (optioneel)",
        value=base.negative_text if base else "",
        key=f"{prefix}__negative",
        height=80,
        help="Wat het model moet vermijden, als je generator dat ondersteunt.",
    )
    columns = st.columns(2)
    with columns[0]:
        model = st.text_input(
            "Bedoeld voor model (optioneel)",
            value=base.model if base else "",
            key=f"{prefix}__model",
            placeholder="Naam en versie van het beeldmodel",
        )
    with columns[1]:
        settings_text = ui.settings_input("Instellingen (optioneel)", base.settings if base else {}, f"{prefix}__settings")
    return text, negative, model, settings_text


def _create(b: Backend, project: Project, list_key: str, *, can_cancel: bool) -> None:
    st.subheader("Nieuwe prompt", anchor=False)
    form_name = f"new_prompt_{project.id}"
    prefix = ui.form_key(form_name)
    scene_ids, scene_label = ui.scene_choices(project.id)
    purposes = list(taxonomy.PROMPT_PURPOSES)
    with st.form(prefix):
        name = st.text_input("Naam", key=f"{prefix}__name", placeholder="Bijv. Scène 3: Mila in het bos")
        columns = st.columns(2)
        purpose = columns[0].selectbox(
            "Doel", purposes, format_func=lambda key: taxonomy.PROMPT_PURPOSES[key], key=f"{prefix}__purpose"
        )
        scene_id = columns[1].selectbox(
            "Hoort bij scène (optioneel)",
            scene_ids,
            index=None,
            format_func=scene_label,
            key=f"{prefix}__scene",
            placeholder="Algemene prompt, niet voor één scène",
        )
        text, negative, model, settings_text = _content_inputs(prefix, None)
        note = st.text_input("Toelichting (optioneel)", key=f"{prefix}__note")
        submitted = st.form_submit_button("Prompt aanmaken", type="primary", icon=":material/add:")
    if submitted:
        with ui.error_box():
            prompt = b.prompts.create(
                project.id,
                name,
                text,
                purpose=purpose,
                scene_id=scene_id,
                negative_text=negative,
                model=model,
                settings=ui.parse_settings(settings_text),
                change_note=note,
                actor=ui.actor(),
            )
            ui.reset_form(form_name)
            ui.select_in_master_list(list_key, prompt.id)
            ui.flash(f"Prompt “{prompt.name}” is aangemaakt met versie 1 (experimenteel).")
            st.rerun()
    if can_cancel and st.button("Annuleren", key=f"{list_key}_cancel"):
        ui.cancel_create(list_key)
        st.rerun()


def _detail(b: Backend, project: Project, prompt: Prompt) -> None:
    versions = b.prompts.versions(prompt.id)  # nieuwste eerst
    scene_ids, scene_label = ui.scene_choices(project.id, keep_id=prompt.scene_id)

    head = st.columns([5, 2], vertical_alignment="bottom")
    head[0].subheader(ui.esc(prompt.name), anchor=False)
    with head[1], st.container(horizontal=True, horizontal_alignment="right"):
        archive = st.button("Archiveren", key=f"prompt_archive_{prompt.id}", icon=":material/archive:")
    if archive:
        with ui.error_box():
            b.prompts.set_archived(prompt.id, True, actor=ui.actor())
            ui.flash(f"Prompt “{prompt.name}” is gearchiveerd.")
            st.rerun()

    if prompt.approved_version_no is not None:
        production = ui.badge(f"Productieversie: v{prompt.approved_version_no}", "green")
    else:
        production = ui.badge("Nog geen goedgekeurde productieversie", "orange")
    facts = [taxonomy.PROMPT_PURPOSES.get(prompt.purpose, prompt.purpose)]
    if prompt.scene_id is not None:
        facts.append(scene_label(prompt.scene_id))
    st.markdown(f"{production} :gray[{ui.esc(' · '.join(facts))}]")

    with st.expander("Naam, doel en scène wijzigen", icon=":material/edit:"):
        purposes = list(taxonomy.PROMPT_PURPOSES)
        with st.form(f"prompt_details_{prompt.id}", border=False):
            name = st.text_input("Naam", value=prompt.name)
            columns = st.columns(2)
            purpose = columns[0].selectbox(
                "Doel",
                purposes,
                index=purposes.index(prompt.purpose) if prompt.purpose in purposes else 0,
                format_func=lambda key: taxonomy.PROMPT_PURPOSES[key],
            )
            scene_id = columns[1].selectbox(
                "Hoort bij scène (optioneel)",
                scene_ids,
                index=scene_ids.index(prompt.scene_id) if prompt.scene_id in scene_ids else None,
                format_func=scene_label,
                placeholder="Algemene prompt, niet voor één scène",
            )
            submitted = st.form_submit_button("Opslaan", icon=":material/save:")
        if submitted:
            with ui.error_box():
                b.prompts.update_details(prompt.id, name=name, purpose=purpose, scene_id=scene_id, actor=ui.actor())
                ui.flash("De promptgegevens zijn opgeslagen.")
                st.rerun()

    _new_version(b, prompt, versions)
    _versions(b, project, versions)
    _compare(prompt, versions)


def _new_version(b: Backend, prompt: Prompt, versions: list[PromptVersion]) -> None:
    form_name = f"new_version_{prompt.id}"
    by_id = {version.id: version for version in versions}
    with st.expander("Nieuwe versie maken", icon=":material/add:"):
        # Het aantal versies zit in de sleutel: na een nieuwe versie is die weer het uitgangspunt.
        base_id = ui.select(
            "Uitgaan van",
            list(by_id),
            format_func=lambda version_id: _version_title(by_id[version_id]),
            key=f"{form_name}_base_{len(versions)}",
            help="De nieuwe versie begint als kopie van deze versie en onthoudt waar hij vandaan komt.",
        )
        base = by_id.get(base_id, versions[0])
        prefix = f"{ui.form_key(form_name)}_from{base.id}"
        with st.form(prefix, border=False):
            text, negative, model, settings_text = _content_inputs(prefix, base)
            note = st.text_input(
                "Wat heb je veranderd en waarom?",
                key=f"{prefix}__note",
                placeholder="Bijv. kleur van de sjaal expliciet benoemd, omdat die steeds blauw werd",
            )
            submitted = st.form_submit_button("Opslaan als nieuwe versie", type="primary", icon=":material/save:")
        if submitted:
            with ui.error_box():
                version = b.prompts.add_version(
                    prompt.id,
                    text,
                    negative_text=negative,
                    model=model,
                    settings=ui.parse_settings(settings_text),
                    change_note=note,
                    based_on_version_id=base.id,
                    actor=ui.actor(),
                )
                ui.reset_form(form_name)
                ui.flash(f"Versie {version.version_no} is toegevoegd als experiment.")
                st.rerun()
        st.caption("Een nieuwe versie begint altijd als experiment. Bestaande versies veranderen nooit.")


def _version_title(version: PromptVersion) -> str:
    status = taxonomy.PROMPT_STATUSES.get(version.status, version.status)
    return f"v{version.version_no} · {status} · {ui.fmt_dt(version.created_at)}"


def _versions(b: Backend, project: Project, versions: list[PromptVersion]) -> None:
    locked = bool(b.projects.edit_lock(project.id))  # de reden staat al bovenaan (page_header)
    usage = Counter(
        image.prompt_version_id
        for image in b.images.list(project.id, include_archived=True)
        if image.prompt_version_id is not None
    )
    st.markdown("#### Versies")
    for version in versions:
        expanded = version.status == "approved" or version is versions[0]
        with st.expander(_version_title(version), expanded=expanded, icon=STATUS_ICONS.get(version.status)):
            facts = []
            if version.created_by:
                facts.append(f"door {version.created_by}")
            if version.based_on_version_no is not None:
                facts.append(f"gebaseerd op v{version.based_on_version_no}")
            facts.append(ui.plural(usage.get(version.id, 0), "geïmporteerd beeld", "geïmporteerde beelden"))
            st.markdown(
                ui.status_badge(version.status, taxonomy.PROMPT_STATUSES) + f" :gray[{ui.esc(' · '.join(facts))}]"
            )
            if version.change_note:
                st.caption(ui.esc(f"Toelichting: {version.change_note}"))
            st.code(version.text, language=None, wrap_lines=True)
            if version.negative_text:
                st.caption("Negatieve prompt")
                st.code(version.negative_text, language=None, wrap_lines=True)
            details = [f"model: {version.model}"] if version.model else []
            details += [f"{name} = {value}" for name, value in version.settings.items()]
            if details:
                st.caption(ui.esc(" · ".join(details)))
            if locked:
                continue
            # Welke stappen er zijn en waarom er soms geen is, zegt de backend: dit scherm kent de regels niet.
            allowed = b.prompts.allowed_statuses(version.id)
            note = b.prompts.status_note(version.id)
            if note:
                st.caption(f":material/info: {ui.esc(note)}")
            with st.container(horizontal=True):
                for status in allowed:
                    label, icon, button_type = STATUS_BUTTONS.get(
                        status, (taxonomy.PROMPT_STATUSES.get(status, status), None, "secondary")
                    )
                    if st.button(label, key=f"version_{version.id}_{status}", icon=icon, type=button_type):
                        _set_status(b, version, status)


def _set_status(b: Backend, version: PromptVersion, status: str) -> None:
    with ui.error_box():
        b.prompts.set_status(version.id, status, actor=ui.actor())
        if status == "approved":
            ui.flash(f"Versie {version.version_no} is nu de productieversie van deze prompt.")
        else:
            label = taxonomy.PROMPT_STATUSES[status].lower()
            ui.flash(f"Versie {version.version_no} heeft nu de status: {label}.", ":material/info:")
        st.rerun()


def _compare(prompt: Prompt, versions: list[PromptVersion]) -> None:
    if len(versions) < 2:
        return
    by_no = {version.version_no: version for version in versions}
    numbers = list(by_no)  # nieuwste eerst
    with st.expander("Twee versies vergelijken", icon=":material/difference:"):
        columns = st.columns(2)
        old_no = columns[0].selectbox(
            "Oud",
            numbers,
            index=1,
            format_func=lambda number: f"v{number}",
            key=f"prompt_compare_old_{prompt.id}_{len(numbers)}",
        )
        new_no = columns[1].selectbox(
            "Nieuw",
            numbers,
            index=0,
            format_func=lambda number: f"v{number}",
            key=f"prompt_compare_new_{prompt.id}_{len(numbers)}",
        )
        old, new = by_no.get(old_no), by_no.get(new_no)
        if old is None or new is None:
            return
        diff = diffing.unified_diff(
            diffing.prompt_text(old), diffing.prompt_text(new), f"v{old.version_no}", f"v{new.version_no}"
        )
        if diff:
            st.code(diff, language="diff", wrap_lines=True)
        else:
            st.caption("Geen verschillen.")


def _archived(b: Backend, project: Project) -> None:
    archived = [prompt for prompt in b.prompts.list(project.id, include_archived=True) if prompt.is_archived]
    if not archived:
        return
    with st.expander(f"Gearchiveerd ({len(archived)})", icon=":material/inventory_2:"):
        for prompt in archived:
            st.text(prompt.name)
            if st.button("Terugzetten", key=f"prompt_unarchive_{prompt.id}", icon=":material/unarchive:"):
                with ui.error_box():
                    b.prompts.set_archived(prompt.id, False, actor=ui.actor())
                    ui.flash(f"Prompt “{prompt.name}” is teruggezet.")
                    st.rerun()
