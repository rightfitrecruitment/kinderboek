"""Scherm: het boek opmaken, bekijken en als drukklare PDF exporteren.

Dit scherm rekent zelf niets uit. De opmaak, de controle en de PDF's komen uit de Production
Engine (``kinderboek.engine``); opslaan en vastleggen gaat via de centrale backend. Een latere
webshop gebruikt precies dezelfde functies.
"""

from __future__ import annotations

import errno
import io

import streamlit as st

from kinderboek import engine
from kinderboek.core import Backend, KinderboekError, taxonomy
from kinderboek.core.books import confirmed_by_name
from kinderboek.core.models import BookExport, ExportAttempt, Project
from kinderboek.engine import BookPlan, Finding, preview
from kinderboek.engine.printspec import PORTAL_READ_ON, SOURCE_PORTAL

from .. import ui

_SECTIONS = {
    "preview": "Preview",
    "layout": "Opmaak",
    "spec": "Drukspecificatie",
    "export": "Export",
}

#: Hoe zeker een regel van de drukspecificatie is: (label, kleur).
_FACT_STATUS = {
    "verified": ("Geverifieerd", "green"),
    "confirmed": ("Door jou bevestigd", "green"),
    "provisional": ("Nog bevestigen", "orange"),
    "own": ("Eigen keuze", "gray"),
}

#: De marges die we zelf kiezen; de maten die de drukker bepaalt staan in taxonomy.PRINT_SPEC_PRINTER_FIELDS.
_OWN_FIELDS = tuple(key for key in taxonomy.PRINT_SPEC_FIELDS if key not in taxonomy.PRINT_SPEC_PRINTER_FIELDS)

#: Kleur per status van een exportpoging; de labels staan in taxonomy.EXPORT_ATTEMPT_STATUSES.
_ATTEMPT_COLORS = {"completed": "green", "blocked": "red", "failed": "red", "open": "gray"}

#: Veelvoorkomende fouten van het besturingssysteem bij het opslaan, in gewone taal.
_OS_PROBLEMS = {
    errno.ENOSPC: "de schijf is vol",
    errno.EACCES: "er is geen toestemming om in de datamap te schrijven",
    errno.EPERM: "er is geen toestemming om in de datamap te schrijven",
    errno.EROFS: "de datamap kan alleen gelezen worden",
}


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Opmaak en export",
        "Van scènes en gekozen illustraties naar een drukklaar boek: een PDF voor het binnenwerk en een voor het omslag.",
        project=project,
    )
    plan = engine.build_plan(b, project.id)
    _summary(plan)

    section = ui.switch("Onderdeel", _SECTIONS, f"book_section_{project.id}")
    if section == "layout":
        _layout(b, project, plan)
    elif section == "spec":
        _spec(b, plan)
    elif section == "export":
        _export(b, project, plan)
    else:
        _preview(b, project, plan)


# ----------------------------------------------------------------------------
# Wie doet het
# ----------------------------------------------------------------------------


def _name_input(label: str, key: str, *, doing: str, disabled: bool = False) -> str:
    """De naam van wie dit doet: uit de zijbalk (“Je naam”), of hier gevraagd als die nog leeg is.

    Bij het bevestigen van de maten en bij een export legt de backend vast wie dat deed, en zonder
    naam weigert hij (bevinding O2). Dit scherm vraagt de naam daarom vooraf.
    """
    name = ui.actor().strip()
    if name:
        return name
    value = st.text_input(
        label,
        key=key,
        placeholder="Bijv. Sanne",
        disabled=disabled,
        help=f"Bij {doing} wordt vastgelegd wie dat deed. Je naam wordt daarna ook onthouden, links bij “Je naam”.",
    )
    return (value or "").strip()


def _remember_name(b: Backend, name: str) -> None:
    """Onthoud een hier ingevulde naam, net als het veld “Je naam” in de zijbalk."""
    if name and name != ui.actor():
        st.session_state["actor_name"] = name
        b.settings.set("actor_name", name)


# ----------------------------------------------------------------------------
# Controle
# ----------------------------------------------------------------------------


def _finding_line(finding: Finding) -> str:
    label = ui.badge("Blokkerend", "red") if finding.blocking else ui.badge("Waarschuwing", "orange")
    return f"{label} **{ui.esc(finding.where)}** · {ui.esc(finding.message)}"


def _summary(plan: BookPlan) -> None:
    errors, warnings = plan.errors, plan.warnings
    confirmed = plan.book.spec.dimensions_confirmed
    parts = [
        ui.badge(f"{plan.page_count} pagina's binnenwerk", "blue"),
        ui.badge(ui.plural(len(errors), "blokkerende fout", "blokkerende fouten"), "red")
        if errors
        else ui.badge("Geen blokkerende fouten", "green"),
    ]
    if warnings:
        parts.append(ui.badge(ui.plural(len(warnings), "waarschuwing", "waarschuwingen"), "orange"))
    parts.append(
        ui.badge("Maten van de drukker bevestigd", "green")
        if confirmed
        else ui.badge("Maten van de drukker nog niet bevestigd", "orange")
    )
    st.markdown(" ".join(parts))

    if not plan.findings:
        st.caption("De controle vindt niets: dit boek kan als drukklare PDF worden geëxporteerd.")
        return
    title = "Controle: wat moet er nog gebeuren?" if errors else "Controle: waarschuwingen om na te kijken"
    with st.expander(title, expanded=bool(errors), icon=":material/fact_check:"):
        st.caption(
            "Een blokkerende fout houdt de definitieve export tegen. Een waarschuwing niet: kijk ernaar en beslis zelf. "
            "Dit zijn technische controles (beeld aanwezig, resolutie, tekst past, maten); of een illustratie "
            "inhoudelijk goed is, beoordeel je bij Beoordelen."
        )
        for finding in plan.findings:
            st.markdown(_finding_line(finding))


# ----------------------------------------------------------------------------
# Preview
# ----------------------------------------------------------------------------


@st.cache_data(show_spinner="De preview wordt gemaakt …", max_entries=8)
def _preview_items(
    data_dir: str, project_id: int, fingerprint: str, guides: bool
) -> list[tuple[str, tuple[int, ...], bytes]]:
    """De plaatjes van de preview: eerst het omslag, dan de dubbele pagina's.

    ``data_dir`` en ``fingerprint`` doen in de functie zelf niets, maar bepalen wanneer de bewaarde
    plaatjes nog geldig zijn: verandert er iets aan het boek, dan verandert de vingerafdruk.
    """
    b = ui.backend()
    plan = engine.build_plan(b, project_id)
    interior = preview.rasterize(engine.render_interior(b, plan, quality="preview"))
    cover = preview.rasterize(engine.render_cover(b, plan, quality="preview"))[0]
    items = [preview.cover_view(plan.cover, cover, guides=guides)]
    items += preview.book_view(plan.interior.pages, interior, guides=guides)

    encoded: list[tuple[str, tuple[int, ...], bytes]] = []
    for item in items:
        buffer = io.BytesIO()
        item.image.save(buffer, "JPEG", quality=90)
        encoded.append((item.label, item.pages, buffer.getvalue()))
    return encoded


def _preview(b: Backend, project: Project, plan: BookPlan) -> None:
    left, right = st.columns([3, 2])
    with left:
        mode = ui.switch(
            "Weergave",
            {"book": "Als boek", "print": "Als drukbestand met hulplijnen"},
            f"book_preview_mode_{project.id}",
        )
    with right:
        size = ui.switch("Grootte", {"overview": "Overzicht", "large": "Groot"}, f"book_preview_size_{project.id}")
    if mode == "print":
        st.caption(
            "De volledige PDF-pagina's, inclusief de rand die wordt afgesneden. Rood: de snijlijn (bij het omslag: het "
            "deel dat je van buiten ziet). Groen: de veilige zone voor tekst. Blauw: de vouwen van rug en kneep. "
            "De hulplijnen staan alleen in deze preview, nooit in de PDF."
        )
    else:
        st.caption(
            "Zo komt het gebonden boek eruit te zien: linker- en rechterpagina naast elkaar, afgesneden op de "
            "snijlijn. De preview wordt gemaakt met dezelfde code als de drukklare PDF, alleen met verkleinde beelden."
        )

    try:
        items = _preview_items(str(b.data_dir), project.id, plan.fingerprint, mode == "print")
    except KinderboekError as exc:  # bijvoorbeeld een bronbestand dat niet meer te lezen is
        st.error(ui.esc(exc), icon=":material/error:")
        return
    (cover_label, cover_pages, cover_image), spreads = items[0], items[1:]
    with st.container(border=True):
        st.image(cover_image, caption=cover_label, width="stretch")
        for finding in plan.findings_for(cover_pages):
            st.caption(_finding_line(finding))
    for column, (label, pages, image) in ui.grid(spreads, 1 if size == "large" else 2):
        with column, st.container(border=True):
            st.image(image, caption=label, width="stretch")
            for finding in plan.findings_for(pages):
                st.caption(_finding_line(finding))


# ----------------------------------------------------------------------------
# Opmaak
# ----------------------------------------------------------------------------


def _choice(label: str, options: dict[str, str], current: str, key: str) -> str:
    """Een keuzelijst met vaste opties uit de woordenlijsten van de kern."""
    keys = list(options)
    return st.selectbox(
        label,
        keys,
        index=keys.index(current) if current in keys else 0,
        format_func=lambda option: options[option],
        key=key,
    )


def _scene_status(plan: BookPlan, scene_id: int) -> str:
    """Waar een scène in het boek staat, hoe scherp de illustratie wordt en of de controle iets vindt."""
    placement = next((item for item in plan.interior.placements if item.scene_id == scene_id), None)
    if placement is None:
        return ui.badge("Past niet meer in het boek", "red")
    first, last = placement.pages[0], placement.pages[-1]
    pages = f"pagina {first}" if first == last else f"pagina {first}–{last}"
    images = [page.images[0] for page in plan.interior.pages if page.scene_id == scene_id and page.images]
    quality = f"{images[0].dpi:.0f} DPI" if images else "geen illustratie"
    parts = [f":gray[{pages} · {quality}]"]
    found = [finding for finding in plan.findings if finding.scene_id == scene_id]
    errors = sum(1 for finding in found if finding.blocking)
    if errors:
        parts.append(ui.badge(ui.plural(errors, "blokkerende fout", "blokkerende fouten"), "red"))
    if len(found) > errors:
        parts.append(ui.badge(ui.plural(len(found) - errors, "waarschuwing", "waarschuwingen"), "orange"))
    return " ".join(parts)


def _layout(b: Backend, project: Project, plan: BookPlan) -> None:
    settings, saved = engine.current_settings(b, project.id)
    spec = plan.book.spec
    cover = settings["cover"]
    scenes = [item.scene for item in plan.book.scenes]
    version_no = saved.version_no if saved else 0
    prefix = f"book_{project.id}_v{version_no}"
    # Een afgerond of gearchiveerd project: de opmaak ligt vast (de reden staat al bovenaan, page_header).
    # Exporteren kan nog wel.
    locked = bool(b.projects.edit_lock(project.id))

    if saved is None:
        st.info(
            "Er is nog geen opmaak opgeslagen. Hieronder staat een voorstel: liggende illustraties over twee "
            "pagina's, andere illustraties op de rechterpagina met de tekst links. Pas aan wat je wilt en sla op.",
            icon=":material/info:",
        )
    else:
        st.caption(ui.version_caption(saved.version_no, saved.created_at, saved.created_by))

    with st.form(f"form_{prefix}"):
        st.markdown("**Het boek**")
        columns = st.columns(2)
        page_count = columns[0].number_input(
            "Aantal pagina's binnenwerk",
            min_value=spec.min_pages,
            max_value=spec.max_pages,
            step=spec.page_step,
            value=min(max(int(settings["page_count"]), spec.min_pages), spec.max_pages),
            key=f"{prefix}__pages",
            help=f"Dit product heeft {spec.min_pages} t/m {spec.max_pages} pagina's, in stappen van {spec.page_step}. "
            "Pagina 1 is de titelpagina, daarna volgen de scènes.",
        )
        sizes = list(taxonomy.LAYOUT_FONT_SIZES)
        font_size = columns[1].selectbox(
            "Lettergrootte van de verhaaltekst",
            sizes,
            index=sizes.index(settings["font_size"]) if settings["font_size"] in sizes else 1,
            format_func=lambda size: f"{size} punten",
            key=f"{prefix}__font",
            help="Eén grootte voor het hele boek. Past een tekst niet, dan meldt de controle dat; de tekst wordt "
            "nooit stilletjes verkleind.",
        )
        columns = st.columns(2)
        title = columns[0].text_input(
            "Titel",
            value=settings["title"],
            key=f"{prefix}__title",
            placeholder=plan.book.title,
            help="Leeg laten = de titel uit de Story Bible (Verhaal), of anders de naam van het project.",
        )
        subtitle = columns[1].text_input("Ondertitel", value=settings["subtitle"], key=f"{prefix}__subtitle")
        columns = st.columns(2)
        dedication = columns[0].text_area(
            "Opdracht op de titelpagina",
            value=settings["dedication"],
            key=f"{prefix}__dedication",
            height=100,
            placeholder=plan.book.dedication,
            help="Leeg laten = de opdracht uit de Story Bible (Personalisatie).",
        )
        closing_text = columns[1].text_area(
            "Slottekst op de laatste pagina",
            value=settings["closing_text"],
            key=f"{prefix}__closing",
            height=100,
        )

        st.markdown("**Het omslag**")
        images = [image for image in b.images.list(project.id, kind="generated") if image.status != "rejected"]
        _scene_ids, scene_name = ui.scene_choices(project.id)
        image_labels = {image.id: ui.image_label(image, scene_name) for image in images}
        image_options = [None, *image_labels]
        image_key = f"{prefix}__cover_image"
        ui.keep_choice(image_key, image_options, cover["image_id"] if cover["image_id"] in image_labels else None)
        if cover["image_id"] is not None and cover["image_id"] not in image_labels:
            st.warning(
                "Het beeld dat voor het omslag was gekozen, is afgekeurd of gearchiveerd. Er wordt niet stilletjes "
                "een ander beeld gebruikt: kies hieronder een ander beeld (of “Automatisch”) en sla de opmaak op.",
                icon=":material/image_not_supported:",
            )
        columns = st.columns(2)
        # "Geen keuze" (None) betekent hier: automatisch. Streamlit toont bij None de tekst van
        # ``placeholder`` (standaard Engels), daarom staat dezelfde tekst er twee keer.
        automatic = "Automatisch: de illustratie van de eerste scène"
        cover_image_id = columns[0].selectbox(
            "Illustratie op het omslag",
            image_options,
            format_func=lambda image_id: image_labels.get(image_id, automatic),
            placeholder=automatic,
            key=image_key,
            help="Importeer een apart omslagbeeld bij Gegenereerde beelden (zonder scène) en kies het hier. "
            "Voor alleen de voorkant is een staand beeld het mooist.",
        )
        cover_layout = _choice(
            "Indeling van het omslag", taxonomy.COVER_LAYOUTS, cover["layout"], f"{prefix}__cover_layout"
        )
        columns = st.columns([1, 2, 2])
        cover_color = columns[0].color_picker(
            "Kleur",
            value=cover["color"],
            key=f"{prefix}__cover_color",
            help="De kleur van achterkant, rug en kneep als de illustratie alleen op de voorkant staat.",
        )
        with columns[1]:
            title_place = _choice(
                "Plaats van de titel", taxonomy.LAYOUT_TEXT_PLACES, cover["title_place"], f"{prefix}__title_place"
            )
        with columns[2]:
            title_style = _choice(
                "Stijl van de titel", taxonomy.LAYOUT_TEXT_STYLES, cover["title_style"], f"{prefix}__title_style"
            )
        back_text = st.text_area(
            "Tekst op de achterkant", value=settings["back_text"], key=f"{prefix}__back", height=100
        )

        st.markdown("**De scènes**")
        st.caption(
            "“Tekst op” geldt alleen voor een illustratie over twee pagina's. “Plaats” en “Stijl” gelden als de tekst "
            "in het beeld staat. De tekst is altijd een aparte laag: er wordt niets in de illustratie gebakken."
        )
        scene_settings: dict[str, dict] = {}
        if not scenes:
            st.caption("Dit boek heeft nog geen scènes. Voeg ze toe bij Verhaal en scènes.")
        for scene in scenes:
            current = settings["scenes"][str(scene.id)]
            key = f"{prefix}__scene_{scene.id}"
            with st.container(border=True):
                st.markdown(f"**{ui.esc(ui.scene_label(scene))}** {_scene_status(plan, scene.id)}")
                row = st.columns([4, 2.2, 1.8, 3])
                with row[0]:
                    template = _choice("Indeling", taxonomy.LAYOUT_TEMPLATES, current["template"], f"{key}_template")
                with row[1]:
                    text_page = _choice("Tekst op", taxonomy.LAYOUT_TEXT_PAGES, current["text_page"], f"{key}_page")
                with row[2]:
                    text_place = _choice("Plaats", taxonomy.LAYOUT_TEXT_PLACES, current["text_place"], f"{key}_place")
                with row[3]:
                    text_style = _choice("Stijl", taxonomy.LAYOUT_TEXT_STYLES, current["text_style"], f"{key}_style")
            scene_settings[str(scene.id)] = {
                **current,  # wat hier niet te kiezen is (zoals een eigen tekstvak) blijft zoals het was
                "template": template,
                "text_page": text_page,
                "text_place": text_place,
                "text_style": text_style,
            }

        note = ui.change_note_input(f"{prefix}__note")
        submitted = st.form_submit_button("Opmaak opslaan", type="primary", icon=":material/save:", disabled=locked)

    if submitted:
        # Wat dit formulier (nog) niet laat kiezen, zoals de typografie, gaat ongewijzigd mee:
        # opslaan mag niets stilletjes terugzetten.
        data = {
            **settings,
            "page_count": page_count,
            "font_size": font_size,
            "title": title,
            "subtitle": subtitle,
            "dedication": dedication,
            "closing_text": closing_text,
            "back_text": back_text,
            "cover": {
                **cover,
                "image_id": cover_image_id,
                "layout": cover_layout,
                "color": cover_color,
                "title_place": title_place,
                "title_style": title_style,
            },
            "scenes": scene_settings,
        }
        with ui.error_box():
            stored = b.books.save_layout(project.id, data, change_note=note, actor=ui.actor())
            ui.report_saved("Opmaak", saved.version_no if saved else None, stored.version_no)
            st.rerun()

    _layout_history(b, project, current_no=version_no, locked=locked)


def _layout_history(b: Backend, project: Project, *, current_no: int, locked: bool) -> None:
    history = b.books.layout_history(project.id)
    if len(history) < 2:
        return
    with st.expander(f"Eerdere versies van de opmaak ({len(history) - 1})", icon=":material/history:"):
        st.caption("Terugzetten maakt een nieuwe versie met de inhoud van de oude. Er gaat niets verloren.")
        for version in history:
            if version.version_no == current_no:
                continue
            columns = st.columns([5, 1], vertical_alignment="center")
            line = ui.version_caption(version.version_no, version.created_at, version.created_by)
            if version.change_note:
                line += f" · {ui.esc(version.change_note)}"
            columns[0].caption(line)
            if columns[1].button(
                "Terugzetten", key=f"book_restore_{version.id}", icon=":material/restore:", disabled=locked
            ):
                with ui.error_box():
                    restored = b.books.save_layout(
                        project.id,
                        version.data,
                        change_note=f"Versie {version.version_no} teruggezet",
                        actor=ui.actor(),
                    )
                    ui.report_saved("Opmaak", current_no, restored.version_no)
                    st.rerun()


# ----------------------------------------------------------------------------
# Drukspecificatie
# ----------------------------------------------------------------------------


def _spec(b: Backend, plan: BookPlan) -> None:
    spec = plan.book.spec
    st.subheader("Aanleverspecificatie van de drukker", anchor=False)
    st.caption(
        "Aan deze eisen moeten de twee PDF-bestanden voldoen. “Geverifieerd” staat letterlijk op de openbare "
        "pagina's van de drukker. “Nog bevestigen” staat alleen op de productpagina achter de login van de drukker: "
        "vergelijk het daarmee en bevestig het hieronder."
    )

    rows = ["| Onderdeel | Waarde | Status | Bron |", "|---|---|---|---|"]
    for fact in spec.facts():
        label, color = _FACT_STATUS[fact.status]
        rows.append(f"| {ui.esc(fact.label)} | {ui.esc(fact.value)} | {ui.badge(label, color)} | {ui.esc(fact.source)} |")
    st.markdown("\n".join(rows))

    stored = b.books.get_print_spec(spec.product_id)
    st.subheader("Maten bevestigen", anchor=False)
    if spec.dimensions_confirmed:
        who = f" door {ui.esc(stored.created_by)}" if stored is not None and stored.created_by else ""
        st.success(f"De maten zijn bevestigd{who}. Bron: {ui.esc(spec.source_note)}", icon=":material/verified:")
    else:
        if stored is not None and stored.is_confirmed and not confirmed_by_name(stored):
            # Van vóór de regel dat een bevestiging een naam vraagt (bevinding O2): die telt niet.
            st.warning(
                "Deze maten zijn eerder als bevestigd vastgelegd, maar zonder naam. Een bevestiging telt alleen met "
                "de naam van wie bevestigde: bevestig ze hieronder opnieuw.",
                icon=":material/person:",
            )
        if spec.has_portal_values:
            where = (
                f"De maten hieronder zijn op {PORTAL_READ_ON} overgenomen uit {SOURCE_PORTAL}. Vergelijk ze met "
                "die pagina, vul de bron in en vink de bevestiging aan."
            )
        else:
            where = f"Vergelijk de maten hieronder met {SOURCE_PORTAL}, vul de bron in en vink de bevestiging aan."
        st.warning(
            f"De maten van de drukker staan niet op een openbare pagina, dus jij bevestigt ze. {where} Tot die tijd "
            "kun je wel een preview en een proef maken, maar geen definitieve export.",
            icon=":material/straighten:",
        )

    st.caption(
        "Let op bij het bevestigen: de opmaak gaat ervan uit dat het boek midden op de PDF-pagina van het binnenwerk "
        "staat, dus dat de afloop links en rechts gelijk is, en boven en onder ook. Verdeelt de drukker de afloop "
        "anders (bijvoorbeeld geen afloop aan de rugkant), bevestig dan niet: dat vraagt eerst een aanpassing van "
        "de opmaak. Bevestigen kan alleen met alle vijf de maten van de drukker."
    )

    prefix = f"book_spec_v{stored.version_no if stored else 0}"
    values: dict[str, float] = {}
    lowest, highest = 0.1, taxonomy.MAX_PRINT_SPEC_MM
    sections = (
        ("Maten van de drukker (in millimeters)", taxonomy.PRINT_SPEC_PRINTER_FIELDS),
        ("Eigen veiligheidsmarges voor tekst", _OWN_FIELDS),
    )
    with st.form(f"form_{prefix}"):
        for heading, keys in sections:
            st.markdown(f"**{heading}**")
            for column, key in ui.grid(keys, 3):
                values[key] = column.number_input(
                    taxonomy.PRINT_SPEC_FIELDS[key],
                    min_value=lowest,
                    max_value=highest,
                    value=min(max(float(getattr(spec, key)), lowest), highest),
                    step=0.5,
                    format="%.2f",
                    key=f"{prefix}__{key}",
                )
        source_note = st.text_input(
            "Waar komen deze maten vandaan?",
            value=spec.source_note,
            key=f"{prefix}__source",
            placeholder="Bijv. productpagina Boek Hardcover 21 x 21 cm in de portal van Print API, gelezen op 17-12-2026",
        )
        confirmed = st.checkbox(
            "Ik heb deze maten overgenomen uit de officiële aanleverspecificatie van de drukker",
            value=spec.dimensions_confirmed,
            key=f"{prefix}__confirmed",
        )
        actor = _name_input("Wie bevestigt deze maten?", f"{prefix}__actor", doing="het bevestigen van de maten")
        submitted = st.form_submit_button("Maten vastleggen", type="primary", icon=":material/save:")
    if submitted and confirmed and not actor:
        # Geen lege naam naar de backend sturen (die zou weigeren): eerst om de naam vragen.
        st.error(
            "Vul eerst je naam in bij “Wie bevestigt deze maten?”: bij het bevestigen wordt vastgelegd wie dat "
            "deed. Er is niets vastgelegd.",
            icon=":material/person:",
        )
    elif submitted:
        with ui.error_box():
            version = b.books.save_print_spec(
                spec.product_id, values, confirmed=confirmed, source_note=source_note, actor=actor
            )
            if version.is_confirmed:
                _remember_name(b, actor)
            state = "bevestigd" if version.is_confirmed else "nog niet bevestigd"
            ui.flash(f"Maten vastgelegd als versie {version.version_no} ({state}).")
            st.rerun()

    history = b.books.print_spec_history(spec.product_id)
    if history:
        with st.expander(f"Vastgelegde versies ({len(history)})", icon=":material/history:"):
            for version in history:
                if confirmed_by_name(version):
                    state = "bevestigd"
                elif version.is_confirmed:
                    state = "bevestigd zonder naam (telt niet)"
                else:
                    state = "niet bevestigd"
                line = f"{ui.version_caption(version.version_no, version.created_at, version.created_by)} · {state}"
                if version.source_note:
                    line += f" · {ui.esc(version.source_note)}"
                st.caption(line)


# ----------------------------------------------------------------------------
# Export
# ----------------------------------------------------------------------------


@st.cache_data(show_spinner="De proef wordt gemaakt …", max_entries=4)
def _proof_pdfs(data_dir: str, project_id: int, fingerprint: str) -> tuple[bytes, bytes]:
    """Proefbestanden (binnenwerk, omslag); bewaard zolang het boek niet verandert."""
    b = ui.backend()
    plan = engine.build_plan(b, project_id)
    return (
        engine.render_interior(b, plan, quality="preview", proof=True),
        engine.render_cover(b, plan, quality="preview", proof=True),
    )


def _export(b: Backend, project: Project, plan: BookPlan) -> None:
    title = plan.book.title or project.title
    left, right = st.columns(2, gap="large")

    with left:
        st.subheader("Proef", anchor=False)
        st.caption(
            "Om na te lezen en te laten zien. Een proef heeft verkleinde beelden en op elke pagina een gele balk "
            "“PROEF · niet voor de drukker”. Een proef maken kan altijd, ook als er nog blokkerende fouten zijn."
        )
        proof_key = f"book_proof_{project.id}"
        if st.button("Proef maken", key=f"{proof_key}_make", icon=":material/draft:"):
            st.session_state[proof_key] = plan.fingerprint
        proof = None
        if st.session_state.get(proof_key) == plan.fingerprint:
            with ui.error_box():  # bijvoorbeeld een bronbestand dat niet meer te lezen is
                proof = _proof_pdfs(str(b.data_dir), project.id, plan.fingerprint)
        if proof is not None:
            interior, cover = proof
            with st.container(horizontal=True):
                st.download_button(
                    f"Binnenwerk ({ui.fmt_bytes(len(interior))})",
                    interior,
                    file_name=engine.export_filename(title, "interior", proof=True),
                    mime="application/pdf",
                    key=f"{proof_key}_interior",
                    icon=":material/download:",
                )
                st.download_button(
                    f"Omslag ({ui.fmt_bytes(len(cover))})",
                    cover,
                    file_name=engine.export_filename(title, "cover", proof=True),
                    mime="application/pdf",
                    key=f"{proof_key}_cover",
                    icon=":material/download:",
                )

    with right:
        st.subheader("Definitieve export", anchor=False)
        st.caption(
            "Maakt de twee drukklare PDF-bestanden op volle resolutie, meet ze na (paginamaten, aantal pagina's, "
            "ingesloten lettertypen, kleur) en legt ze vast, samen met waarmee ze precies zijn gemaakt."
        )
        blocked = len(plan.errors)
        if blocked:
            st.warning(
                f"De definitieve export is geblokkeerd: {ui.plural(blocked, 'blokkerende fout', 'blokkerende fouten')}. "
                "Los die eerst op; ze staan bovenaan dit scherm bij Controle.",
                icon=":material/block:",
            )
        actor = _name_input(
            "Wie exporteert?", f"book_export_actor_{project.id}", doing="een export", disabled=bool(blocked)
        )
        note = st.text_input(
            "Notitie bij deze export (optioneel)",
            key=ui.form_key(f"book_export_note_{project.id}"),
            placeholder="Bijv. eerste proefdruk",
            disabled=bool(blocked),
        )
        if st.button(
            "Drukklare PDF's maken",
            type="primary",
            icon=":material/print:",
            disabled=bool(blocked),
            key=f"book_export_{project.id}",
        ):
            if actor:
                _remember_name(b, actor)
                _make_export(b, project, note=note, actor=actor)
            else:
                # Geen lege naam naar de backend sturen (die zou weigeren): eerst om de naam vragen.
                st.error(
                    "Vul eerst je naam in bij “Wie exporteert?”: bij een export wordt vastgelegd wie die maakte. "
                    "Er is niets vastgelegd.",
                    icon=":material/person:",
                )

    _exports(b, project, plan, title)
    _attempts(b, project)


def _make_export(b: Backend, project: Project, *, note: str, actor: str) -> None:
    """Maak de definitieve export. Elke afloop geeft een gewone melding, nooit een kale foutmelding.

    Gaat het mis, dan is er geen export vastgelegd; de poging staat dan met de reden in het logboek
    en bij “Eerdere pogingen”.
    """
    try:
        with st.spinner("De drukklare PDF's worden gemaakt en nagemeten …"):
            export = engine.export_final(b, project.id, note=note, actor=actor)
    except engine.ExportBlocked as exc:
        # Tegengehouden door de controle, bij het narekenen van de bronbestanden, bij het nameten van
        # de PDF's of door de kern zelf.
        st.error(ui.esc(exc), icon=":material/error:")
        for finding in exc.findings:
            st.markdown(_finding_line(finding))
    except KinderboekError as exc:
        st.error(ui.esc(exc), icon=":material/error:")
    except OSError as exc:  # bevinding O15: bijvoorbeeld een volle schijf
        st.error(
            f"Het maken of opslaan van de bestanden is mislukt: {ui.esc(_os_problem(exc))}. Er is geen export "
            "vastgelegd; de mislukte poging staat in het logboek. Los het probleem op (maak bijvoorbeeld ruimte vrij "
            "op de schijf) en probeer het daarna opnieuw.",
            icon=":material/error:",
        )
    else:
        ui.reset_form(f"book_export_note_{project.id}")
        ui.flash(f"Export #{export.id} is gemaakt en vastgelegd.")
        st.rerun()


def _os_problem(exc: OSError) -> str:
    """Wat het besturingssysteem meldde, zo veel mogelijk in gewone taal."""
    if exc.errno in _OS_PROBLEMS:
        return _OS_PROBLEMS[exc.errno]
    detail = exc.strerror or str(exc) or type(exc).__name__
    return f"het besturingssysteem meldde “{detail}”"


def _exports(b: Backend, project: Project, plan: BookPlan, title: str) -> None:
    exports = b.books.list_exports(project.id)
    st.subheader(f"Gemaakte exports ({len(exports)})", anchor=False)
    if not exports:
        st.caption("Er is nog geen definitieve export gemaakt.")
        return
    for export in exports:
        with st.container(border=True):
            current = export.fingerprint == plan.fingerprint
            state = (
                ui.badge("Gelijk aan het boek van nu", "green")
                if current
                else ui.badge("Het boek is sindsdien gewijzigd", "orange")
            )
            who = f" · {ui.esc(export.created_by)}" if export.created_by else ""
            st.markdown(f"**Export #{export.id}** · {ui.fmt_dt(export.created_at)}{who} · {export.page_count} pagina's {state}")
            if export.note:
                st.caption(ui.esc(export.note))
            cover = export.manifest.get("cover", {})
            st.caption(
                f"Binnenwerk {ui.fmt_bytes(export.interior_bytes)} · omslag {ui.fmt_bytes(export.cover_bytes)}"
                + (f" · rug {cover['spine_mm']:g} mm" if "spine_mm" in cover else "")
            )
            warnings = export.manifest.get("warnings", [])
            if warnings:
                st.caption(f"Gemaakt met {ui.plural(len(warnings), 'waarschuwing', 'waarschuwingen')}:")
                for warning in warnings:
                    st.caption(f"- {ui.esc(warning.get('where', ''))}: {ui.esc(warning.get('message', ''))}")
            # De bestanden kunnen groot zijn: pas inlezen als erom gevraagd wordt.
            if st.toggle("Bestanden klaarzetten om te downloaden", key=f"book_export_files_{export.id}"):
                _export_downloads(b, export, export.manifest.get("title") or title)


def _attempts(b: Backend, project: Project) -> None:
    """Alle exportpogingen, ook de tegengehouden en mislukte (bevinding O12): er verdwijnt er geen."""
    attempts = b.books.list_export_attempts(project.id)
    if not attempts:
        return
    with st.expander(f"Eerdere pogingen ({len(attempts)})", icon=":material/history:"):
        st.caption(
            "Elke definitieve export begint als poging. Ook een poging die werd tegengehouden of mislukte, blijft "
            "bewaard, met de reden. Je vindt ze ook in het logboek."
        )
        for attempt in attempts:
            _attempt_line(attempt)


def _attempt_line(attempt: ExportAttempt) -> None:
    label = taxonomy.EXPORT_ATTEMPT_STATUSES.get(attempt.status, attempt.status)
    line = f"{ui.badge(label, _ATTEMPT_COLORS.get(attempt.status, 'gray'))} **Poging #{attempt.id}**"
    line += f" · {ui.fmt_dt(attempt.created_at)} · {ui.esc(attempt.created_by)}"
    if attempt.export_id is not None:
        line += f" · werd export #{attempt.export_id}"
    st.markdown(line)
    if attempt.status == "open":
        st.caption(
            "Nog bezig, of niet afgerond (bijvoorbeeld omdat het programma tijdens het maken stopte). Er is van deze "
            "poging geen export vastgelegd."
        )
    for reason in attempt.reasons:
        st.caption(f"- {ui.esc(reason.get('where', ''))}: {ui.esc(reason.get('message', ''))}")


def _export_downloads(b: Backend, export: BookExport, title: str) -> None:
    """Zet de twee bestanden klaar. De backend rekent ze na: wat je downloadt is de vastgelegde export."""
    try:
        files = {part: b.books.read_export(export, part) for part in ("interior", "cover")}
    except KinderboekError as exc:
        st.warning(
            f"{ui.esc(exc)} Kijk ook bij Systeem (controle van de opslag).",
            icon=":material/broken_image:",
        )
        return
    with st.container(horizontal=True):
        for part, label in (("interior", "Binnenwerk"), ("cover", "Omslag")):
            st.download_button(
                f"{label} (PDF)",
                files[part],
                file_name=engine.export_filename(title, part),
                mime="application/pdf",
                key=f"book_export_{export.id}_{part}",
                icon=":material/download:",
            )
