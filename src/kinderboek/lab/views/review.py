"""Scherm: één beeld beoordelen, met alle context erbij.

Links het beeld, rechts wat het had moeten worden (scène, beschrijvingen, referenties, prompt).
Daaronder leg je het oordeel en de gevonden afwijkingen vast.
"""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from kinderboek.core import Backend, NotFoundError, diffing, taxonomy
from kinderboek.core.images import REFERENCE_TARGET_KINDS
from kinderboek.core.models import ImageRecord, Project, Review, Scene

from .. import nav, ui

QUEUES = {"all": "Alle beelden", "todo": "Nog niet beoordeeld", "issues": "Met open fouten"}


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Beoordelen",
        "Bekijk een beeld naast de scène, de beschrijvingen en de referenties. Leg je oordeel en de gevonden "
        "afwijkingen vast.",
        project=project,
    )
    select_key = f"review_image_{project.id}"
    extra_key = f"review_extra_{project.id}"
    queue_key = f"review_queue_{project.id}"

    request = st.session_state.pop("review_request", None)
    if request is not None:  # een ander scherm vroeg om dit beeld
        st.session_state[extra_key] = request
        st.session_state[queue_key] = "all"
        st.session_state[select_key] = request

    scenes = {scene.id: scene for scene in b.scenes.list(project.id, include_archived=True)}
    latest = b.reviews.latest_reviews(project.id)
    open_counts = b.reviews.open_issue_counts(project.id)

    def scene_label(scene_id: int) -> str:
        scene = scenes.get(scene_id)
        return ui.scene_label(scene) if scene else f"Scène #{scene_id}"

    def book_order(image: ImageRecord) -> tuple[int, int]:
        scene = scenes.get(image.scene_id) if image.scene_id is not None else None
        return (scene.position if scene and not scene.is_archived else 10**6, image.id)

    generated = sorted(b.images.list(project.id, kind="generated"), key=book_order)
    queue = ui.switch("Wachtrij", QUEUES, queue_key)
    if queue == "todo":
        images = [image for image in generated if image.id not in latest]
    elif queue == "issues":
        images = [image for image in generated if open_counts.get(image.id)]
    else:
        images = list(generated)

    # Alleen bij "Alle beelden": in een gefilterde wachtrij hoort geen beeld dat niet aan het filter voldoet.
    extra_id = st.session_state.get(extra_key) if queue == "all" else None
    if extra_id is not None and extra_id not in {image.id for image in images}:
        extra = _find_image(b, project, extra_id)  # bijv. een referentiebeeld of gearchiveerd beeld
        if extra is not None:
            images.insert(0, extra)

    if not images:
        if generated:
            st.success("Deze wachtrij is leeg.", icon=":material/task_alt:")
        else:
            st.info("Er zijn nog geen gegenereerde beelden om te beoordelen.", icon=":material/info:")
            nav.link("images", label="Beelden importeren", icon=":material/upload:")
        return

    by_id = {image.id: image for image in images}
    ids = list(by_id)
    index = ids.index(ui.keep_choice(select_key, ids, ids[0]))

    def option_label(image_id: int) -> str:
        suffix = "" if image_id in latest else " · nog niet beoordeeld"
        return ui.image_label(by_id[image_id], scene_label) + suffix

    previous_column, select_column, next_column = st.columns([1, 6, 1], vertical_alignment="bottom")
    previous_column.button(
        "Vorige",
        key=f"review_previous_{project.id}",
        icon=":material/chevron_left:",
        disabled=index == 0,
        width="stretch",
        on_click=_show,
        args=(select_key, ids[max(index - 1, 0)]),
    )
    next_column.button(
        "Volgende",
        key=f"review_next_{project.id}",
        icon=":material/chevron_right:",
        icon_position="right",
        disabled=index == len(ids) - 1,
        width="stretch",
        on_click=_show,
        args=(select_key, ids[min(index + 1, len(ids) - 1)]),
    )
    image_id = select_column.selectbox(
        f"Beeld ({index + 1} van {len(ids)})" if len(ids) > 1 else "Beeld",
        ids,
        format_func=option_label,
        key=select_key,
        persist_state="session",
    )
    image = by_id.get(image_id, images[0])

    left, right = st.columns([3, 2], gap="large")
    with left:
        original = st.toggle("Originele resolutie", key=f"review_original_{project.id}")
        ui.show_image(image, large=True, original=original)
        st.caption(
            ui.esc(
                f"{image.width} × {image.height} px · {ui.fmt_bytes(image.byte_size)} · "
                f"{image.original_filename or 'naamloos'} · geïmporteerd {ui.fmt_dt(image.created_at)}"
                + (f" door {image.created_by}" if image.created_by else "")
            )
        )
    with right:
        _status(b, image, latest.get(image.id), open_counts.get(image.id, 0))
        _context(b, project, image, scenes)

    st.divider()
    form_column, issues_column = st.columns(2, gap="large")
    with form_column:
        _review_form(b, image)
        _previous_reviews(b, image)
    with issues_column:
        _issues(b, project, image, scene_label)
    _provenance(b, project, image)


def _show(select_key: str, image_id: int) -> None:
    """Knop Vorige/Volgende: kies een ander beeld (loopt vóór het opnieuw tekenen van het scherm)."""
    st.session_state[select_key] = image_id


def _find_image(b: Backend, project: Project, image_id: int) -> ImageRecord | None:
    try:
        image = b.images.get(image_id)
    except NotFoundError:
        return None
    return image if image.project_id == project.id else None


# ----------------------------------------------------------------------------
# Status en context
# ----------------------------------------------------------------------------


def _status(b: Backend, image: ImageRecord, review: Review | None, open_issues: int) -> None:
    st.markdown(
        f"**Beeld #{image.id}** "
        + ui.image_badges(image, verdict=review.verdict if review else None, open_issues=open_issues)
    )
    with st.container(horizontal=True):
        if image.is_archived:
            if st.button("Terugzetten", key=f"review_unarchive_{image.id}", icon=":material/unarchive:"):
                _apply(lambda: b.images.set_archived(image.id, False, actor=ui.actor()), "Het beeld is teruggezet.")
            return
        if image.kind == "generated":
            if image.status != "selected" and st.button(
                "Kiezen voor het boek",
                key=f"review_select_{image.id}",
                icon=":material/check:",
                type="primary",
                disabled=image.scene_id is None,
                help="Per scène is er één gekozen beeld. Een eerder gekozen beeld wordt weer kandidaat.",
            ):
                _apply(
                    lambda: b.images.set_status(image.id, "selected", actor=ui.actor()),
                    f"Beeld #{image.id} is gekozen voor het boek.",
                )
            if image.status != "rejected" and st.button(
                "Afkeuren", key=f"review_reject_{image.id}", icon=":material/close:"
            ):
                _apply(
                    lambda: b.images.set_status(image.id, "rejected", actor=ui.actor()),
                    f"Beeld #{image.id} is afgekeurd. Het blijft bewaard.",
                )
            if image.status != "candidate" and st.button(
                "Weer kandidaat", key=f"review_candidate_{image.id}", icon=":material/undo:"
            ):
                _apply(
                    lambda: b.images.set_status(image.id, "candidate", actor=ui.actor()),
                    f"Beeld #{image.id} is weer kandidaat.",
                )
        if st.button("Archiveren", key=f"review_archive_{image.id}", icon=":material/archive:"):
            _apply(lambda: b.images.set_archived(image.id, True, actor=ui.actor()), "Het beeld is gearchiveerd.")


def _apply(action: Callable[[], object], message: str) -> None:
    with ui.error_box():
        action()
        ui.flash(message)
        st.rerun()


def _context(b: Backend, project: Project, image: ImageRecord, scenes: dict[int, Scene]) -> None:
    """Wat had dit beeld moeten worden? Scène, beschrijvingen, referenties en prompt."""
    entities = {entity.id: entity for entity in b.bible.list_entities(project.id, include_archived=True)}
    if image.kind == "reference":
        names = [entities[entity_id].name for entity_id in image.entity_ids if entity_id in entities]
        st.markdown("**Referentiebeeld**")
        st.caption(ui.esc("Hoort bij: " + ", ".join(names)) if names else "Nog nergens aan gekoppeld.")
        shown_entity_ids: tuple[int, ...] = image.entity_ids
    else:
        scene = scenes.get(image.scene_id) if image.scene_id is not None else None
        if scene is None:
            st.caption("Dit beeld is nog niet aan een scène gekoppeld. Dat kan onderaan bij Herkomst en gegevens.")
            shown_entity_ids = ()
        else:
            st.markdown(f"**{ui.esc(ui.scene_label(scene))}**")
            if image.scene_version_id is not None and image.scene_version_id != scene.version_id:
                version_numbers = {version.id: version.version_no for version in b.scenes.history(scene.id)}
                st.warning(
                    "De scène is gewijzigd nadat dit beeld is geïmporteerd "
                    f"(toen versie {version_numbers.get(image.scene_version_id, '?')}, nu versie {scene.version_no}).",
                    icon=":material/warning:",
                )
            st.caption("Verhaaltekst")
            st.text(scene.story_text or "–")
            st.caption("Gewenste illustratie")
            st.text(scene.illustration_brief or "–")
            shown_entity_ids = scene.entity_ids

    for entity_id in shown_entity_ids:
        entity = entities.get(entity_id)
        if entity is None:
            continue
        kind_label = taxonomy.ENTITY_KINDS[entity.kind].label
        with st.expander(f"{kind_label}: {ui.esc(entity.name)}", icon=":material/menu_book:"):
            st.code(diffing.entity_text(entity.kind, entity.name, entity.data), language=None, wrap_lines=True)
            references = [
                other for other in b.images.for_entity(entity_id) if other.kind == "reference" and other.id != image.id
            ]
            for column, reference in ui.grid(references[:3], 3):
                with column:
                    ui.show_image(reference, caption=f"Referentie #{reference.id}")

    if image.prompt_version_id is not None:
        version = b.prompts.get_version(image.prompt_version_id)
        prompt = b.prompts.get(version.prompt_id)
        with st.expander(f"Prompt: {ui.esc(prompt.name)} · v{version.version_no}", icon=":material/edit_note:"):
            st.markdown(ui.status_badge(version.status, taxonomy.PROMPT_STATUSES))
            st.code(version.text, language=None, wrap_lines=True)
            if version.negative_text:
                st.caption("Negatieve prompt")
                st.code(version.negative_text, language=None, wrap_lines=True)
    details = [f"generator: {image.generator}"] if image.generator else []
    details += [f"{name} = {value}" for name, value in image.generation_settings.items()]
    if details:
        st.caption(ui.esc(" · ".join(details)))


# ----------------------------------------------------------------------------
# Beoordeling en fouten
# ----------------------------------------------------------------------------


def _review_form(b: Backend, image: ImageRecord) -> None:
    st.subheader("Beoordeling vastleggen", anchor=False)
    form_name = f"review_form_{image.id}"
    prefix = ui.form_key(form_name)
    verdicts = list(taxonomy.REVIEW_VERDICTS)
    with st.form(prefix):
        verdict = st.radio(
            "Eindoordeel",
            verdicts,
            index=None,
            format_func=lambda key: taxonomy.REVIEW_VERDICTS[key],
            horizontal=True,
            key=f"{prefix}__verdict",
        )
        st.caption(
            f"Scores per onderdeel (optioneel): {taxonomy.SCORE_MIN} is slecht, {taxonomy.SCORE_MAX} is uitstekend. "
            "Sla over wat niet van toepassing is."
        )
        scores: dict[str, int | None] = {}
        for category, label in taxonomy.QC_CATEGORIES.items():
            row = st.columns([2, 3], vertical_alignment="center")
            row[0].markdown(label)
            with row[1]:
                stars = st.feedback("stars", key=f"{prefix}__score_{category}")
            scores[category] = None if stars is None else stars + taxonomy.SCORE_MIN
        notes = st.text_area(
            "Toelichting", key=f"{prefix}__notes", height=100, placeholder="Wat is goed, wat moet anders?"
        )
        submitted = st.form_submit_button("Beoordeling vastleggen", type="primary", icon=":material/rate_review:")
    if submitted:
        if verdict is None:
            st.error("Kies een eindoordeel.", icon=":material/error:")
        else:
            with ui.error_box():
                b.reviews.add_review(image.id, verdict, scores=scores, notes=notes, reviewer=ui.actor())
                ui.reset_form(form_name)
                ui.flash("De beoordeling is vastgelegd.")
                st.rerun()
    st.caption(
        "Een beoordeling wordt nooit aangepast: een nieuw inzicht leg je vast als nieuwe beoordeling. "
        "De status van het beeld verandert hier niet door."
    )


def _previous_reviews(b: Backend, image: ImageRecord) -> None:
    reviews = b.reviews.list_reviews(image.id)
    with st.expander(f"Eerdere beoordelingen ({len(reviews)})", icon=":material/history:"):
        if not reviews:
            st.caption("Dit beeld is nog niet beoordeeld.")
        for review in reviews:
            who = f" · {ui.esc(review.reviewer)}" if review.reviewer else ""
            st.markdown(
                ui.status_badge(review.verdict, taxonomy.REVIEW_VERDICTS)
                + f" :gray[{ui.fmt_dt(review.created_at)}{who}]"
            )
            if review.scores:
                st.caption(
                    " · ".join(
                        f"{taxonomy.QC_CATEGORIES.get(category, category)}: {score}/{taxonomy.SCORE_MAX}"
                        for category, score in review.scores.items()
                    )
                )
            if review.notes:
                st.text(review.notes)


def _issues(b: Backend, project: Project, image: ImageRecord, scene_label: Callable[[int], str]) -> None:
    issues = sorted(b.reviews.list_issues(project.id, image_id=image.id), key=lambda issue: issue.status != "open")
    st.subheader(f"Geconstateerde fouten ({len(issues)})", anchor=False)
    others = [other for other in b.images.list(project.id) if other.id != image.id]
    by_id = {other.id: other for other in others}

    def image_option(image_id: int) -> str:
        other = by_id.get(image_id)
        return ui.image_label(other, scene_label) if other else f"#{image_id}"

    with st.expander("Fout vastleggen", expanded=not issues, icon=":material/add:"):
        ui.issue_form(
            project.id,
            form_name=f"review_issue_{image.id}",
            image=image,
            choices=others,
            label_of=lambda other: ui.image_label(other, scene_label),
        )
    _entity_ids, entity_label = ui.entity_choices(
        project.id, keep_ids={issue.entity_id for issue in issues if issue.entity_id is not None}
    )
    fix_candidates = [other.id for other in others if other.kind == "generated"]
    for issue in issues:
        ui.issue_card(issue, entity_label=entity_label, image_ids=fix_candidates, image_option=image_option)


# ----------------------------------------------------------------------------
# Herkomst en gegevens
# ----------------------------------------------------------------------------


def _provenance(b: Backend, project: Project, image: ImageRecord) -> None:
    with st.expander("Herkomst en gegevens", icon=":material/fingerprint:"):
        st.caption(
            ui.esc(
                f"Bestand {image.sha256[:12]}… ({image.mime_type}) · het bestand zelf ligt vast en kan niet wijzigen. "
                "Wijzigingen in onderstaande gegevens komen in het logboek."
            )
        )
        is_generated = image.kind == "generated"
        scene_ids, scene_label = ui.scene_choices(project.id, keep_id=image.scene_id)
        version_ids, version_label, _versions = ui.prompt_version_choices(project.id, keep_id=image.prompt_version_id)
        with st.form(f"provenance_{image.id}", border=False):
            title = st.text_input("Titel", value=image.title)
            notes = st.text_area("Notities", value=image.notes, height=80)
            columns = st.columns(2)
            scene_id = image.scene_id
            if is_generated:
                scene_id = columns[0].selectbox(
                    "Scène",
                    scene_ids,
                    index=scene_ids.index(image.scene_id) if image.scene_id in scene_ids else None,
                    format_func=scene_label,
                    placeholder="Nog niet aan een scène gekoppeld",
                )
            version_id = columns[1].selectbox(
                "Gemaakt met promptversie",
                version_ids,
                index=version_ids.index(image.prompt_version_id) if image.prompt_version_id in version_ids else None,
                format_func=version_label,
                placeholder="Onbekend of niet van toepassing",
            )
            generator = st.text_input("Generator of bron", value=image.generator)
            settings_text = ui.settings_input(
                "Instellingen van de generatie", image.generation_settings, f"provenance_settings_{image.id}"
            )
            submitted = st.form_submit_button("Opslaan", icon=":material/save:")
        if submitted:
            with ui.error_box():
                settings = ui.parse_settings(settings_text)
                b.images.update_details(image.id, title=title, notes=notes, actor=ui.actor())
                b.images.update_provenance(
                    image.id,
                    scene_id=scene_id,
                    prompt_version_id=version_id,
                    generator=generator,
                    generation_settings=settings,
                    actor=ui.actor(),
                )
                ui.flash("De gegevens van het beeld zijn opgeslagen.")
                st.rerun()

        if is_generated:
            st.markdown("**Ook gebruiken als referentiebeeld**")
            st.caption("Een goed gelukt beeld kan als voorbeeld dienen voor volgende generaties. Het bestand wordt niet gekopieerd.")
            entity_ids, entity_label = ui.entity_choices(project.id, REFERENCE_TARGET_KINDS)
            form_name = f"as_reference_{image.id}"
            with st.form(ui.form_key(form_name), border=False):
                targets = st.multiselect(
                    "Referentie voor",
                    entity_ids,
                    format_func=entity_label,
                    placeholder="Kies een personage, locatie, object of de stijl",
                )
                make_reference = st.form_submit_button("Als referentie toevoegen", icon=":material/photo_library:")
            if make_reference:
                if not targets:
                    st.error("Kies waarvoor dit beeld een referentie is.", icon=":material/error:")
                else:
                    with ui.error_box():
                        reference = b.images.add_reference_from(image.id, targets, actor=ui.actor())
                        ui.reset_form(form_name)
                        ui.flash(f"Toegevoegd als referentiebeeld #{reference.id}.")
                        st.rerun()
