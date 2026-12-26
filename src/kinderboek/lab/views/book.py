"""Scherm: het boek opmaken, bekijken, laten beoordelen en uitvoeren.

Er zijn drie soorten uitvoer, elk met eigen voorwaarden (``taxonomy.EXPORT_KINDS``): de review-PDF (om het
boek te lezen en te beoordelen), het vrijgegeven boek (precies de goedgekeurde versie) en de drukklare
bestanden. Dit scherm rekent zelf niets uit en beslist niets: de opmaak, de controle, wat elke soort uitvoer
tegenhoudt (``engine.output_blockers``) en de PDF's komen uit de Production Engine (``kinderboek.engine``);
opslaan en vastleggen gaat via de centrale backend. Een latere webshop gebruikt precies dezelfde functies.

Bij de opmaak hoort een boekvorm (``taxonomy.BOOK_FORMATS``). Een boek in Standaard V2 heeft een vaste letter en
vaste maten: die staan er als tekst, en er is alleen in te vullen wat per boek verschilt.
"""

from __future__ import annotations

import errno
import io
from operator import itemgetter

import streamlit as st

from kinderboek import engine
from kinderboek.core import Backend, KinderboekError, taxonomy
from kinderboek.core.books import confirmed_by_name
from kinderboek.core.models import BookExport, BookLayout, BookReview, ExportAttempt, Project
from kinderboek.engine import BookPlan, Finding, checks, imaging, layout, preview
from kinderboek.engine.printspec import PORTAL_READ_ON, SOURCE_PORTAL

from .. import ui

_SECTIONS = {
    "preview": "Preview",
    "layout": "Opmaak",
    "spec": "Drukspecificatie",
    "export": "Beoordeling en export",
}

#: De drie soorten uitvoer in de volgorde waarin een boek ze doorloopt: wat ze zijn en hoe de knop heet.
#: De labels staan in taxonomy.EXPORT_KINDS; wat elke soort tegenhoudt, bepaalt de engine.
_OUTPUTS: dict[str, dict[str, str]] = {
    "review": {
        "what": "Het hele boek als één PDF om te lezen en te laten beoordelen: eerst de kaft, dan alle pagina's in "
        "leesvolgorde, op het formaat van het boek. Daarvoor hoeven de maten van de drukker niet bevestigd te zijn "
        "en is geen goedkeuring nodig. Er gaat niets naar de drukker.",
        "button": "Review-PDF maken",
        "icon": ":material/menu_book:",
        "spinner": "De review-PDF wordt gemaakt en nagemeten …",
    },
    "released": {
        "what": "Het boek zoals het is goedgekeurd, om te lezen of digitaal te leveren. Kan alleen als elk beeld in het "
        "boek is goedgekeurd, de laatste beoordeling precies deze versie goedkeurt en er een kaft is gekozen. De maten "
        "van de drukker hoeven niet bevestigd te zijn.",
        "button": "Boek vrijgeven",
        "icon": ":material/verified:",
        "spinner": "Het vrijgegeven boek wordt gemaakt en nagemeten …",
    },
    "final": {
        "what": "De twee drukklare PDF-bestanden voor de drukker (binnenwerk en omslag), op volle resolutie en "
        "nagemeten (paginamaten, aantal pagina's, ingesloten lettertypen, kleur). Vraagt alles wat het vrijgegeven "
        "boek vraagt, plus bevestigde maten, een aantal pagina's dat de drukker maakt en alle controles voor het "
        "drukken.",
        "button": "Drukklare PDF's maken",
        "icon": ":material/print:",
        "spinner": "De drukklare PDF's worden gemaakt en nagemeten …",
    },
}

#: Kleur van het label per soort uitvoer.
_KIND_COLORS = {"review": "blue", "released": "violet", "final": "green"}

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

#: Kleur per besluit van een beoordeling; de labels staan in taxonomy.BOOK_REVIEW_DECISIONS.
_DECISION_COLORS = {"approved": "green", "changes_requested": "orange"}

#: Veelvoorkomende fouten van het besturingssysteem bij het opslaan, in gewone taal.
_OS_PROBLEMS = {
    errno.ENOSPC: "de schijf is vol",
    errno.EACCES: "er is geen toestemming om in de datamap te schrijven",
    errno.EPERM: "er is geen toestemming om in de datamap te schrijven",
    errno.EROFS: "de datamap kan alleen gelezen worden",
}

#: Hoe groot de pagina's van een review-PDF in het scherm worden getoond (punten per inch).
_READING_DPI = 40.0

#: Wat elke boekvorm is, in gewone taal.
_FORMAT_NOTES = {
    "v2": f"De vaste vorm van een Dear Chapter-boek: altijd {taxonomy.V2_PAGE_COUNT} pagina's met "
    f"{taxonomy.V2_SCENE_COUNT} platen, een vaste letter en vaste maten. Je vult alleen in wat per boek verschilt.",
    "free": "Elke scène heeft een eigen indeling, en je kiest zelf de letter en de maten. Zo zijn de boeken van vóór "
    "Standaard V2 gemaakt.",
}

#: Wat de extra hulplijnen van een boek in Standaard V2 betekenen.
_V2_GUIDES = (
    "Oranje: het tekstvak. Paars: tot hier is een plaat leeg papier. Blauw in het binnenwerk: de strook om de vouw, "
    f"zonder gezichten of handen. Grijs: {taxonomy.V2_EDGE_MARGIN_MM:g} mm van de rand. "
)

#: De onderdelen van een boek in Standaard V2, in de volgorde van het boek.
_V2_PARTS = ("Titel en kaft", "Gezinsportret", "Platen", "Zoek mee", "Samen praten en colofon")

#: Een regel van "Zoek mee" waar nog niets is ingevuld.
_EMPTY_SEARCH_ITEM = {"text": "", "scene_id": None, "x": None, "y": None}


def render() -> None:
    project = ui.require_project()
    b = ui.backend()
    ui.page_header(
        "Opmaak en export",
        "Van scènes en gekozen illustraties naar een boek: een review-PDF om te lezen en te beoordelen, het "
        "vrijgegeven boek en de drukklare bestanden voor de drukker.",
        project=project,
    )
    plan = engine.build_plan(b, project.id)
    # Wat elke soort uitvoer nu tegenhoudt: dezelfde regel als bij het maken (engine.export_output).
    blockers = {kind: engine.output_blockers(b, plan, kind, is_mock=plan.is_mock) for kind in _OUTPUTS}
    _summary(plan, blockers)

    section = ui.switch("Onderdeel", _SECTIONS, f"book_section_{project.id}")
    if section == "layout":
        _layout(b, project, plan)
    elif section == "spec":
        _spec(b, plan)
    elif section == "export":
        _export(b, project, plan, blockers)
    else:
        _preview(b, project, plan)


# ----------------------------------------------------------------------------
# Wie doet het
# ----------------------------------------------------------------------------


def _name_input(label: str, key: str, *, doing: str, disabled: bool = False) -> str:
    """De naam van wie dit doet: uit de zijbalk (“Je naam”), of hier gevraagd als die nog leeg is.

    Bij het bevestigen van de maten, bij een export en bij een beoordeling legt de backend vast wie dat
    deed, en zonder naam weigert hij (bevinding O2). Dit scherm vraagt de naam daarom vooraf.
    """
    name = ui.actor().strip()
    if name:
        return name
    value = st.text_input(
        label,
        key=key,
        placeholder="Je naam",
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


def _reason_line(finding: Finding) -> str:
    """Wat een soort uitvoer tegenhoudt, als één regel."""
    where = f"**{ui.esc(finding.where)}** · " if finding.where else ""
    return f"- {where}{ui.esc(finding.message)}"


def _output_badge(kind: str, blockers: list[Finding]) -> str:
    label = taxonomy.EXPORT_KINDS[kind]
    if blockers:
        return ui.badge(f"{label}: nog niet", "red" if kind == "review" else "orange")
    return ui.badge(f"{label}: kan", "green")


def _summary(plan: BookPlan, blockers: dict[str, list[Finding]]) -> None:
    errors, warnings = plan.errors, plan.warnings
    pages = engine.page_plan(plan)
    confirmed = plan.book.spec.dimensions_confirmed
    count = f"{plan.page_count} pagina's binnenwerk"
    if pages["page_target"] != pages["natural_page_count"]:
        count += f" (werkdoel {pages['page_target']})"
    parts = [
        ui.badge(f"Boekvorm: {taxonomy.BOOK_FORMATS[pages['format']]}", "violet" if plan.book.is_v2 else "gray"),
        ui.badge(count, "blue"),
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
    if plan.is_mock:
        parts.append(ui.badge("Mockinhoud: gesimuleerd, geen echte productie", "red"))
    st.markdown(" ".join(parts))
    st.markdown(" ".join(_output_badge(kind, blockers[kind]) for kind in _OUTPUTS))

    if not plan.findings:
        st.caption("De controle vindt niets. Wat elke soort uitvoer nog nodig heeft, staat bij Beoordeling en export.")
        return
    title = "Controle: wat moet er nog gebeuren?" if errors else "Controle: waarschuwingen om na te kijken"
    with st.expander(title, expanded=bool(errors), icon=":material/fact_check:"):
        st.caption(
            "Een blokkerende fout houdt de drukklare bestanden tegen, en de meeste ook het vrijgeven. Een review-PDF "
            "om te lezen kan bijna altijd: wat elke soort uitvoer nog nodig heeft, staat bij Beoordeling en export. "
            "Een waarschuwing houdt niets tegen: kijk ernaar en beslis zelf. Dit zijn technische controles (beeld "
            "aanwezig, resolutie, tekst past en is leesbaar, maten). Of een illustratie inhoudelijk goed is, "
            "beoordeel je bij Beoordelen: elk beeld in het boek heeft daar een goedkeuring nodig."
        )
        for finding in plan.findings:
            st.markdown(_finding_line(finding))
        unapproved = [finding for finding in plan.findings if finding.code.startswith("image_review_")]
        # Rechtstreeks naar het beeld zelf: een referentie (het gezinsportret) staat niet in de wachtrij van Beoordelen.
        if unapproved and st.button(
            "Beelden beoordelen",
            key="book_review_images",
            icon=":material/rate_review:",
            help="Opent het eerste beeld in het boek dat nog geen goedkeuring heeft.",
        ):
            ui.open_review(min(unapproved, key=lambda finding: finding.page or 0).image_id)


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
            + (_V2_GUIDES if plan.book.is_v2 else "")
            + "De hulplijnen staan alleen in deze preview, nooit in de PDF."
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


def _choice(label: str, options: dict, current: object, key: str, *, help: str | None = None) -> object:
    """Een keuzelijst met vaste opties uit de woordenlijsten van de kern, die haar keuze onthoudt.

    ``ui.keep_choice`` schrijft de keuze zelf terug in de sessie (begin: ``current``), zodat ze niet
    zoekraakt als een label verandert; daarom krijgt de keuzelijst geen ``index``.
    """
    keys = list(options)
    ui.keep_choice(key, keys, current if current in keys else keys[0])
    return st.selectbox(label, keys, format_func=lambda option: options[option], key=key, help=help)


def _optional_choice(
    label: str, options: dict, current: object, key: str, *, empty: str, help: str | None = None
) -> object:
    """Als ``_choice``, maar niets kiezen (``None``) kan ook; dan staat er ``empty``.

    Streamlit toont bij None de tekst van ``placeholder`` (standaard Engels), daarom gaat dezelfde tekst er twee keer in.
    """
    keys = [None, *options]
    ui.keep_choice(key, keys, current if current in options else None)
    return st.selectbox(
        label, keys, format_func=lambda option: options.get(option, empty), placeholder=empty, key=key, help=help
    )


def _image_labels(b: Backend, project: Project, chosen: int | None, *, references: bool = False) -> dict[int, str]:
    """De beelden waaruit een mens de kaft of het gezinsportret kiest: alles wat niet is afgekeurd of gearchiveerd.

    Referentiebeelden staan er alleen bij als dat gevraagd is (``references``). Wat nu gekozen is (``chosen``), staat er
    altijd bij, ook een referentie: anders zou het scherm een goede keuze stilletjes laten vallen bij het opslaan.
    """
    _scene_ids, scene_name = ui.scene_choices(project.id)
    return {
        image.id: ui.image_label(image, scene_name)
        for image in b.images.list(project.id)
        if image.status != "rejected" and (image.kind == "generated" or references or image.id == chosen)
    }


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


def _typography_keys(prefix: str) -> dict[str, str]:
    """De sleutels van de keuzes voor de typografie (in de sessie), per instelling van de opmaak."""
    return {
        "font_family": f"{prefix}__family",
        "font_size": f"{prefix}__font",
        "text_color": f"{prefix}__text_color",
        "text_align": f"{prefix}__align",
        "line_spacing": f"{prefix}__spacing",
    }


def _fill_master_typography(prefix: str) -> None:
    """Zet de keuzes voor de typografie op die van de Master. Opslaan doet de gebruiker zelf."""
    for setting, key in _typography_keys(prefix).items():
        value = taxonomy.MASTER_TYPOGRAPHY[setting]
        st.session_state[key] = float(value) if setting == "line_spacing" else value
    ui.flash(
        "De typografie van de Master is ingevuld (nog niet opgeslagen). Sla de opmaak op om haar te gebruiken.",
        icon=":material/format_paint:",
    )


def _zone_inputs(key: str, zone: dict, *, disabled: bool = False) -> dict[str, float]:
    """Vier getallen voor een tekstvak, in procenten van de dubbele pagina (de kern controleert ze)."""
    values: dict[str, float] = {}
    for column, (side, label) in zip(st.columns(4), taxonomy.TEXT_ZONE_SIDES.items(), strict=True):
        values[side] = column.number_input(
            f"{label} (%)",
            min_value=0.0,
            max_value=100.0,
            value=float(zone[side]),
            step=0.5,
            format="%.2f",
            key=f"{key}_{side}",
            disabled=disabled,
        )
    return values


def _layout(b: Backend, project: Project, plan: BookPlan) -> None:
    """Eerst de boekvorm; daaronder wat er in die vorm te kiezen of in te vullen is, en de eerdere versies."""
    settings, saved = engine.current_settings(b, project.id)
    version_no = saved.version_no if saved else 0
    # Een afgerond of gearchiveerd project: de opmaak ligt vast (de reden staat al bovenaan, page_header).
    # Exporteren en beoordelen kan nog wel.
    locked = bool(b.projects.edit_lock(project.id))

    if saved is not None:
        st.caption(ui.version_caption(saved.version_no, saved.created_at, saved.created_by))
    if _format_choice(b, project, settings, version_no, locked=locked):
        if settings["format"] == "v2":
            _v2_layout(b, project, plan, settings, version_no, locked=locked)
        else:
            _free_layout(b, project, plan, settings, saved, locked=locked)
    _layout_history(b, project, current_no=version_no, locked=locked)


def _format_choice(b: Backend, project: Project, settings: dict, version_no: int, *, locked: bool) -> bool:
    """De boekvorm kiezen. Geeft terug of de opmaak van de huidige vorm eronder mag staan.

    Een andere vorm kiezen slaat nog niets op: eerst staat er wat er wel en niet meegaat, met een knop om het te doen.
    Dan komt er een nieuwe versie van de opmaak bij; de oude blijft in de geschiedenis.
    """
    current, formats = settings["format"], taxonomy.BOOK_FORMATS
    key = f"book_format_{project.id}_v{version_no}"
    ui.keep_choice(key, list(formats), current)
    st.markdown("**Boekvorm**")
    chosen = ui.switch("Boekvorm", formats, key)
    st.caption(_FORMAT_NOTES[chosen])
    if chosen == current:
        return True
    change = engine.change_format(b, project.id, chosen)
    with st.container(border=True):
        st.markdown(f"**Dit boek overzetten naar “{formats[chosen]}”?**")
        if change.kept:
            st.markdown(f"- Gaat mee: {ui.esc(', '.join(change.kept))}.")
        if change.left_behind:
            st.markdown(f"- Gaat niet mee: {ui.esc(', '.join(change.left_behind))}.")
        st.caption(
            "Er komt een nieuwe versie van de opmaak bij, gemaakt van de opgeslagen opmaak. De opmaak van nu blijft "
            "bewaard en kun je altijd terugzetten."
            if version_no
            else "Er komt een eerste versie van de opmaak."
        )
        if st.button(
            f"Boekvorm “{formats[chosen]}” gebruiken",
            key=f"{key}_apply",
            type="primary",
            icon=":material/swap_horiz:",
            disabled=locked,
        ):
            with ui.error_box():
                stored = b.books.save_layout(
                    project.id, change.layout, change_note=f"Boekvorm: {formats[chosen]}", actor=ui.actor()
                )
                ui.report_saved("Opmaak", version_no or None, stored.version_no)
                st.rerun()
    return False


# --- boekvorm Vrij ----------------------------------------------------------


def _free_layout(
    b: Backend, project: Project, plan: BookPlan, settings: dict, saved: BookLayout | None, *, locked: bool
) -> None:
    spec = plan.book.spec
    scenes = [item.scene for item in plan.book.scenes]
    version_no = saved.version_no if saved else 0
    prefix = f"book_{project.id}_v{version_no}"

    if saved is None:
        st.info(
            "Er is nog geen opmaak opgeslagen. Hieronder staat een voorstel: liggende illustraties over twee "
            "pagina's, andere illustraties op de rechterpagina met de tekst links. Pas aan wat je wilt en sla op.",
            icon=":material/info:",
        )

    # De typografie: begin bij wat is opgeslagen. Geen ``value=`` bij deze keuzes, zodat de knop
    # “Typografie van de Master invullen” ze kan zetten zonder dat Streamlit over twee bronnen klaagt.
    keys = _typography_keys(prefix)
    st.session_state.setdefault(keys["text_color"], settings["text_color"])
    st.session_state.setdefault(keys["line_spacing"], float(settings["line_spacing"]))
    master = taxonomy.MASTER_TYPOGRAPHY
    family = taxonomy.LAYOUT_FONT_FAMILIES[master["font_family"]].split(" (")[0]
    align = taxonomy.LAYOUT_TEXT_ALIGNS[master["text_align"]].lower()
    spacing = f"{master['line_spacing']:g}".replace(".", ",")
    st.button(
        "Typografie van de Master invullen",
        key=f"{prefix}__fill_master",
        icon=":material/format_paint:",
        on_click=_fill_master_typography,
        args=(prefix,),
        disabled=locked,
        help=f"Vult hieronder de typografie van de Master in: {family}, {master['font_size']} punten, kleur "
        f"{master['text_color']}, {align}, regelafstand {spacing}. Daarna nog “Opmaak opslaan”.",
    )

    with st.form(f"form_{prefix}"):
        st.markdown("**Het boek**")
        columns = st.columns(2)
        page_count = columns[0].number_input(
            "Werkdoel: aantal pagina's binnenwerk",
            min_value=spec.min_pages,
            max_value=spec.max_pages,
            step=spec.page_step,
            value=min(max(int(settings["page_count"]), spec.min_pages), spec.max_pages),
            key=f"{prefix}__pages",
            help="Het aantal pagina's waar je naartoe werkt. Het boek volgt de inhoud: titelpagina, scènes en "
            "slotpagina. Er komen nooit lege of betekenisloze pagina's bij om dit aantal te halen; wijkt het boek af, "
            "dan meldt de controle dat als gegeven, niet als fout. De drukker maakt "
            f"{spec.min_pages} t/m {spec.max_pages} pagina's in stappen van {spec.page_step}: dat telt alleen voor "
            "de drukklare bestanden.",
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

        st.markdown("**Typografie**")
        st.caption(
            "Geldt voor alle verhaaltekst en voor de titel, de opdracht, de slottekst en de kaft. Eén lettergrootte "
            "voor het hele boek: past een tekst niet, dan meldt de controle dat; de tekst wordt nooit stilletjes "
            "verkleind."
        )
        row = st.columns([3, 2, 1.2])
        with row[0]:
            font_family = _choice(
                "Lettertype", taxonomy.LAYOUT_FONT_FAMILIES, settings["font_family"], keys["font_family"]
            )
        with row[1]:
            font_size = _choice(
                "Lettergrootte van de verhaaltekst",
                {size: f"{size} punten" for size in taxonomy.LAYOUT_FONT_SIZES},
                settings["font_size"],
                keys["font_size"],
            )
        text_color = row[2].color_picker("Tekstkleur", key=keys["text_color"])
        row = st.columns(2)
        with row[0]:
            text_align = _choice("Uitlijning", taxonomy.LAYOUT_TEXT_ALIGNS, settings["text_align"], keys["text_align"])
        line_spacing = row[1].number_input(
            "Regelafstand",
            min_value=taxonomy.LINE_SPACING_MIN,
            max_value=taxonomy.LINE_SPACING_MAX,
            step=0.05,
            format="%.2f",
            key=keys["line_spacing"],
            help="Als veelvoud van de lettergrootte (de Master: 1,4).",
        )
        st.caption(
            "Tekstvak van de Master-indeling, in procenten van de dubbele pagina zonder afloop: links en rechts vanaf "
            "de linkerrand, boven en onder vanaf de bovenrand (de vouw ligt op 50%). Andere indelingen gebruiken het niet."
        )
        text_zone = _zone_inputs(f"{prefix}__zone", settings["text_zone"])

        st.markdown("**De kaft**")
        cover_settings = _cover_inputs(b, project, settings, prefix)

        st.markdown("**De scènes**")
        st.caption(
            "Per scène staan alleen de keuzes die bij haar indeling iets doen: “Tekst op” bij een illustratie over "
            "twee pagina's, “Plaats” en “Stijl” als de tekst in het beeld staat, een eigen tekstvak bij de Master. "
            "Kies je een andere indeling, sla dan op: daarna staan hier de keuzes van die indeling. De tekst is "
            "altijd een aparte laag: er wordt niets in de illustratie gebakken."
        )
        scene_settings: dict[str, dict] = {}
        if not scenes:
            st.caption("Dit boek heeft nog geen scènes. Voeg ze toe bij Verhaal en scènes.")
        for scene in scenes:
            current = settings["scenes"][str(scene.id)]
            scene_settings[str(scene.id)] = _scene_choices(plan, scene, current, f"{prefix}__scene_{scene.id}", settings)

        note = ui.change_note_input(f"{prefix}__note")
        submitted = st.form_submit_button("Opmaak opslaan", type="primary", icon=":material/save:", disabled=locked)

    if submitted:
        # Alles wat het boek bepaalt, gaat mee; wat dit formulier niet laat kiezen, gaat ongewijzigd mee:
        # opslaan mag niets stilletjes terugzetten.
        data = {
            **settings,
            "page_count": page_count,
            "font_size": font_size,
            "font_family": font_family,
            "text_color": text_color,
            "text_align": text_align,
            "line_spacing": line_spacing,
            "text_zone": text_zone,
            "title": title,
            "subtitle": subtitle,
            "dedication": dedication,
            "closing_text": closing_text,
            **cover_settings,
            "scenes": scene_settings,
        }
        with ui.error_box():
            stored = b.books.save_layout(project.id, data, change_note=note, actor=ui.actor())
            ui.report_saved("Opmaak", saved.version_no if saved else None, stored.version_no)
            st.rerun()


def _cover_inputs(b: Backend, project: Project, settings: dict, prefix: str) -> dict:
    """De keuzes voor de kaft, in elke boekvorm dezelfde: geeft de instellingen ``cover`` en ``back_text``."""
    cover = settings["cover"]
    image_labels = _image_labels(b, project, cover["image_id"])
    if cover["image_id"] is not None and cover["image_id"] not in image_labels:
        st.warning(
            "Het beeld dat als kaft was gekozen, is afgekeurd of gearchiveerd. Er wordt niet stilletjes een ander "
            "beeld gebruikt: kies hieronder een ander kaftbeeld en sla de opmaak op. Tot die tijd kan alleen een "
            f"review-PDF, met de plaatshouder “{taxonomy.NO_COVER_TEXT}”.",
            icon=":material/image_not_supported:",
        )
    columns = st.columns(2)
    with columns[0]:
        cover_image_id = _optional_choice(
            "Kaftbeeld",
            image_labels,
            cover["image_id"],
            f"{prefix}__cover_image",
            empty=taxonomy.NO_COVER_TEXT,
            help="De kaft is een apart ontworpen beeld: importeer het bij Gegenereerde beelden (zonder scène) en "
            "kies het hier. Een illustratie uit het boek wordt nooit vanzelf de kaft. Zonder kaft kan alleen een "
            "review-PDF; vrijgeven en drukklare bestanden wachten op de kaft.",
        )
    with columns[1]:
        cover_layout = _choice(
            "Indeling van het omslag", taxonomy.COVER_LAYOUTS, cover["layout"], f"{prefix}__cover_layout"
        )
    columns = st.columns([1, 2, 2])
    cover_color = columns[0].color_picker(
        "Kleur",
        value=cover["color"],
        key=f"{prefix}__cover_color",
        help="De kleur van achterkant, rug en kneep als het kaftbeeld alleen op de voorkant staat.",
    )
    with columns[1]:
        title_place = _choice(
            "Plaats van de titel", taxonomy.LAYOUT_TEXT_PLACES, cover["title_place"], f"{prefix}__title_place"
        )
    with columns[2]:
        title_style = _choice(
            "Stijl van de titel", taxonomy.LAYOUT_TEXT_STYLES, cover["title_style"], f"{prefix}__title_style"
        )
    back_text = st.text_area("Tekst op de achterkant", value=settings["back_text"], key=f"{prefix}__back", height=100)
    return {
        "cover": {
            **cover,
            "image_id": cover_image_id,
            "layout": cover_layout,
            "color": cover_color,
            "title_place": title_place,
            "title_style": title_style,
        },
        "back_text": back_text,
    }


def _scene_choices(plan: BookPlan, scene, current: dict, key: str, settings: dict) -> dict:
    """De keuzes van één scène: de indeling, en alleen wat bij de opgeslagen indeling iets doet.

    Welke keuzes een indeling gebruikt, zegt de engine (``engine.TEMPLATE_CHOICES``). Wat hier niet
    te kiezen is, blijft zoals het was.
    """
    used = engine.TEMPLATE_CHOICES.get(current["template"], ())
    chosen = dict(current)
    with st.container(border=True):
        st.markdown(f"**{ui.esc(ui.scene_label(scene))}** {_scene_status(plan, scene.id)}")
        row = st.columns([4, 2.2, 1.8, 3])
        with row[0]:
            templates = {name: taxonomy.LAYOUT_TEMPLATES[name] for name in taxonomy.FORMAT_TEMPLATES["free"]}
            chosen["template"] = _choice("Indeling", templates, current["template"], f"{key}_template")
        if "text_page" in used:
            with row[1]:
                chosen["text_page"] = _choice("Tekst op", taxonomy.LAYOUT_TEXT_PAGES, current["text_page"], f"{key}_page")
        if "text_place" in used:
            with row[2]:
                chosen["text_place"] = _choice(
                    "Plaats", taxonomy.LAYOUT_TEXT_PLACES, current["text_place"], f"{key}_place"
                )
        if "text_style" in used:
            with row[3]:
                chosen["text_style"] = _choice("Stijl", taxonomy.LAYOUT_TEXT_STYLES, current["text_style"], f"{key}_style")
        if "text_zone" in used:
            row[1].caption(
                "De tekst staat zonder vlak in het tekstvak, in de typografie van het boek. Het vak van het boek staat "
                "bij Typografie; deze scène kan een eigen vak krijgen."
            )
            own = st.checkbox(
                "Eigen tekstvak voor deze scène", value=current["text_zone"] is not None, key=f"{key}_own_zone"
            )
            zone = _zone_inputs(f"{key}_zone", current["text_zone"] or settings["text_zone"])
            chosen["text_zone"] = zone if own else None
        elif not used:
            row[1].caption("De tekst staat op een eigen pagina naast de illustratie: hier is niets te kiezen.")
    return chosen


# --- boekvorm Standaard V2 --------------------------------------------------


def _v2_layout(
    b: Backend, project: Project, plan: BookPlan, settings: dict, version_no: int, *, locked: bool
) -> None:
    """Een boek in Standaard V2: de vaste maten als tekst, en per onderdeel van het boek wat er in te vullen is.

    Dit is bewust geen formulier: bij “Zoek mee” zie je zo meteen waar de cirkel komt. Er wordt pas iets opgeslagen met
    de knop onderaan, en dan alles tegelijk.
    """
    prefix = f"book_{project.id}_v{version_no}"
    with st.expander("Vaste maten", icon=":material/straighten:"):
        st.caption("Deze maten zijn voor elk boek in Standaard V2 hetzelfde. Daarom zijn ze hier niet te wijzigen.")
        rows = ["| Onderdeel | Maat |", "|---|---|"]
        rows += [f"| {ui.esc(name)} | {ui.esc(size)} |" for name, size in engine.v2_fixed_sizes(plan.book.spec)]
        st.markdown("\n".join(rows))

    data = dict(settings)
    cover, portrait, plates, search, talk = st.tabs(_V2_PARTS, key=f"book_v2_part_{project.id}")
    with cover:
        data.update(_v2_title_and_cover(b, project, plan, settings, prefix))
    with portrait:
        data.update(_v2_portrait(b, project, plan, settings, prefix))
    with plates:
        data["scenes"] = _v2_plates(plan, settings, prefix)
    with search:
        data["search"] = _v2_search(b, project, plan, settings, prefix)
    with talk:
        data.update(_v2_talk(plan, settings, prefix))

    note = ui.change_note_input(f"{prefix}__note")
    if data != settings:
        st.caption("Er zijn wijzigingen die nog niet zijn opgeslagen.")
    if st.button("Opmaak opslaan", key=f"{prefix}__save", type="primary", icon=":material/save:", disabled=locked):
        with ui.error_box():
            stored = b.books.save_layout(project.id, data, change_note=note, actor=ui.actor())
            ui.report_saved("Opmaak", version_no, stored.version_no)
            st.rerun()


def _lines(text: str | None) -> list[str]:
    """Een tekstveld met één ding per regel, als lijst; lege regels tellen niet mee."""
    return [line.strip() for line in (text or "").splitlines() if line.strip()]


def _findings_on(plan: BookPlan, *kinds: str) -> list[Finding]:
    """De bevindingen bij deze soorten pagina's (``"cover"`` = het omslag)."""
    return plan.findings_for(tuple(page.number for page in (plan.cover, *plan.interior.pages) if page.kind in kinds))


def _saved_findings(findings: list[Finding]) -> None:
    """Wat de controle vindt. Dat gaat over de opgeslagen opmaak, niet over wat er net is ingevuld."""
    if findings:
        st.caption("Controle van de opgeslagen opmaak:")
    for finding in findings:
        st.caption(_finding_line(finding))


def _v2_title_and_cover(b: Backend, project: Project, plan: BookPlan, settings: dict, prefix: str) -> dict:
    columns = st.columns(2)
    title = columns[0].text_input(
        "Titel",
        value=settings["title"],
        key=f"{prefix}__title",
        placeholder=plan.book.title,
        help="Leeg laten = de titel uit de Story Bible (Verhaal), of anders de naam van het project.",
    )
    subtitle = columns[1].text_input("Ondertitel", value=settings["subtitle"], key=f"{prefix}__subtitle")
    st.markdown("**De kaft**")
    cover_settings = _cover_inputs(b, project, settings, prefix)
    _saved_findings(_findings_on(plan, "title", "cover"))
    return {"title": title, "subtitle": subtitle, **cover_settings}


def _v2_portrait(b: Backend, project: Project, plan: BookPlan, settings: dict, prefix: str) -> dict:
    portrait = settings["portrait"]
    # Het gezinsportret wordt een referentie van het project (ontwerp §17.5): die staan hier dus ook in de lijst.
    labels = _image_labels(b, project, portrait["image_id"], references=True)
    st.caption(
        "Het gezinsportret staat vooraan in het boek, over twee pagina's. Links, op het lege papier, komen de opdracht en "
        "de namen."
    )
    if portrait["image_id"] is not None and portrait["image_id"] not in labels:
        st.warning(
            "Het beeld dat als gezinsportret was gekozen, is afgekeurd of gearchiveerd. Er wordt niet stilletjes een "
            "ander beeld gebruikt: kies hieronder een ander beeld en sla de opmaak op.",
            icon=":material/image_not_supported:",
        )
    fields, picture = st.columns(2)
    with fields:
        image_id = _optional_choice(
            "Gezinsportret",
            labels,
            portrait["image_id"],
            f"{prefix}__portrait",
            empty="Nog geen gezinsportret gekozen",
            help="Importeer het portret bij Referentiebeelden, of bij Gegenereerde beelden (zonder scène), en kies het "
            "hier. Het heeft dezelfde vorm als de platen: twee keer zo breed als hoog, met links leeg papier.",
        )
        dedication = st.text_area(
            "Opdracht",
            value=settings["dedication"],
            key=f"{prefix}__dedication",
            height=100,
            placeholder=plan.book.dedication,
            help="Leeg laten = de opdracht uit de Story Bible (Personalisatie).",
        )
        names = _lines(
            st.text_area(
                "Namen, van links naar rechts (één per regel)",
                value="\n".join(portrait["names"]),
                key=f"{prefix}__names",
                height=150,
            )
        )
        if names:
            st.caption(f"Zo komt het in het boek: “{ui.esc(layout.names_line(names))}”.")
    with picture:
        if image_id is not None:
            ui.show_image(b.images.get(image_id))
    _saved_findings(_findings_on(plan, "portrait"))
    return {"dedication": dedication, "portrait": {"image_id": image_id, "names": names}}


def _v2_plates(plan: BookPlan, settings: dict, prefix: str) -> dict:
    """Per plaat de woorden die hard of fluisterend klinken; de rest van een plaat ligt vast."""
    st.caption(
        "De tekst van een scène staat links op haar plaat. De eerste zin van het boek is altijd groot. Welke woorden er "
        "verder hard klinken (grote letters) of fluisterend (kleine letters), kies je hier. Neem ze precies over uit de "
        "tekst, met hoofdletters en leestekens."
    )
    if not plan.book.scenes:
        st.caption("Dit boek heeft nog geen scènes. Voeg ze toe bij Verhaal en scènes.")
    _saved_findings([finding for finding in plan.findings if finding.code == "v2_scene_count"])
    chosen: dict[str, dict] = {}
    for item in plan.book.scenes:
        scene, current = item.scene, settings["scenes"][str(item.scene.id)]
        words: list[dict] = []
        with st.container(border=True):
            st.markdown(f"**{ui.esc(ui.scene_label(scene))}** {_scene_status(plan, scene.id)}")
            picture, fields = st.columns(2)
            with picture:
                if item.image is not None:
                    ui.show_image(item.image)
                else:
                    st.caption("Bij deze scène is nog geen bruikbare plaat gekozen.")
            with fields:
                if item.story_text:
                    st.text(item.story_text)
                else:
                    st.caption("Deze scène heeft nog geen verhaaltekst.")
                for column, (kind, label) in zip(st.columns(2), taxonomy.EMPHASIS_KINDS.items(), strict=True):
                    typed = column.text_area(
                        f"{label} (één per regel)",
                        value="\n".join(part["text"] for part in current["emphasis"] if part["kind"] == kind),
                        key=f"{prefix}__scene_{scene.id}_{kind}",
                        height=120,
                    )
                    words += [{"text": line, "kind": kind} for line in _lines(typed)]
            _saved_findings([finding for finding in plan.findings if finding.scene_id == scene.id])
        # Dezelfde woorden in een andere volgorde zijn geen wijziging: dan blijft staan wat er stond.
        order = itemgetter("kind", "text")
        same = sorted(words, key=order) == sorted(current["emphasis"], key=order)
        chosen[str(scene.id)] = {**current, "emphasis": current["emphasis"] if same else words}
    return chosen


def _v2_search(b: Backend, project: Project, plan: BookPlan, settings: dict, prefix: str) -> dict:
    """De dingen om te zoeken, elk met een voorbeeld van de plaat waarop de cirkel meteen meebeweegt."""
    st.caption(
        f"{taxonomy.V2_SEARCH_COUNT} dingen om samen te zoeken. Kies per ding de plaat en wijs de plek aan met de cijfers "
        "langs de rand van het voorbeeld: hoeveel procent van links, en hoeveel van boven. Wat er in de rode cirkel "
        "staat, komt in het boek."
    )
    stored = settings["search"]["items"]
    rows: list[dict] = []
    for index in range(taxonomy.V2_SEARCH_COUNT):
        item, key = stored[index] if index < len(stored) else _EMPTY_SEARCH_ITEM, f"{prefix}__search_{index}"
        with st.container(border=True):
            fields, picture = st.columns([2, 3])
            with fields:
                text = st.text_input(f"{index + 1}. Wat is er te zoeken?", value=item["text"], key=f"{key}_text")
                scene_ids, scene_name = ui.scene_choices(project.id, keep_id=item["scene_id"])
                scene_id = _optional_choice(
                    "Op welke plaat?",
                    {scene_id: scene_name(scene_id) for scene_id in scene_ids},
                    item["scene_id"],
                    f"{key}_scene",
                    empty="Kies een plaat",
                )
                place = {}
                for column, axis, label in zip(st.columns(2), ("x", "y"), ("Van links (%)", "Van boven (%)"), strict=True):
                    percent = column.number_input(
                        label,
                        min_value=0.0,
                        max_value=100.0,
                        value=None if item[axis] is None else round(item[axis] * 100, 2),
                        step=1.0,
                        format="%.1f",
                        key=f"{key}_{axis}",
                        placeholder="Kies",
                    )
                    place[axis] = None if percent is None else round(percent / 100, 4)
            row = {"text": (text or "").strip(), "scene_id": scene_id, **place}
            with picture:
                _search_picture(b, plan, row, index + 1)
        rows.append(row)
    _saved_findings(_findings_on(plan, "search"))
    return {"items": [row for row in rows if row != _EMPTY_SEARCH_ITEM]}


def _search_picture(b: Backend, plan: BookPlan, item: dict, number: int) -> None:
    """De gekozen plaat met de schaal in procenten, en de cirkel zoals de engine hem in het boek zet."""
    cutout = layout.search_cutout(plan.book, item)
    if cutout.problem == "no_scene":
        return
    problem = checks.SEARCH_PROBLEMS.get(cutout.problem)
    if problem:
        st.caption(f"Let op: {ui.esc(problem)}.")
    image = next((scene.image for scene in plan.book.scenes if scene.scene.id == item["scene_id"]), None)
    if image is not None:
        path = str(b.images.preview(image, ui.PREVIEW_PX))
        try:
            st.image(_plate_picture(path, cutout.region if not cutout.problem else None, number), width="stretch")
        except imaging.READ_ERRORS:
            ui.damaged_image(image)


@st.cache_data(show_spinner=False, max_entries=64)
def _plate_picture(path: str, circle: tuple[float, float, float, float] | None, number: int) -> bytes:
    """Een plaat met de schaal en de cirkel als plaatje. ``path`` hangt af van de inhoud van het bestand (sha256)."""
    buffer = io.BytesIO()
    preview.plate_view(path, circle=circle, number=number).save(buffer, "JPEG", quality=90)
    return buffer.getvalue()


def _v2_talk(plan: BookPlan, settings: dict, prefix: str) -> dict:
    talk = settings["talk"]
    questions = _lines(
        st.text_area(
            "Vragen om samen over te praten (één per regel)",
            value="\n".join(talk["questions"]),
            key=f"{prefix}__questions",
            height=160,
        )
    )
    drawing_prompt = st.text_input(
        "Opdracht op de tekenpagina", value=talk["drawing_prompt"], key=f"{prefix}__drawing_prompt"
    )
    colophon = st.text_area(
        "Colofon (de laatste pagina)", value=settings["colophon"], key=f"{prefix}__colophon", height=160
    )
    _saved_findings(_findings_on(plan, "talk", "drawing", "colophon"))
    return {"talk": {"questions": questions, "drawing_prompt": drawing_prompt}, "colophon": colophon}


# --- de eerdere versies ------------------------------------------------------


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
        "Aan deze eisen moeten de twee drukklare PDF-bestanden voldoen. “Geverifieerd” staat letterlijk op de "
        "openbare pagina's van de drukker. “Nog bevestigen” staat alleen op de productpagina achter de login van de "
        "drukker: vergelijk het daarmee en bevestig het hieronder."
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
            "kun je wel de preview bekijken, een review-PDF maken en het boek laten beoordelen en vrijgeven, maar geen "
            "drukklare bestanden maken.",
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
# Beoordeling en export
# ----------------------------------------------------------------------------


def _export(b: Backend, project: Project, plan: BookPlan, blockers: dict[str, list[Finding]]) -> None:
    title = plan.book.title or project.title
    st.caption(
        "Een boek doorloopt drie soorten uitvoer, elk met eigen voorwaarden: eerst de review-PDF om te lezen, dan "
        "de beoordeling door een mens, dan het vrijgegeven boek en de drukklare bestanden. Elke poging wordt "
        "vastgelegd, ook een die wordt tegengehouden; een nieuwe export vervangt nooit een oude."
    )
    if plan.is_mock:
        st.warning(
            "Dit boek bevat mockinhoud (gesimuleerd, geen echte productie). Op elke pagina van een review-PDF of "
            f"vrijgegeven boek staat “{taxonomy.MOCK_BANNER_TEXT}”; drukklare bestanden komen er nooit van.",
            icon=":material/science:",
        )
    columns = st.columns(2)
    with columns[0]:
        actor = _name_input("Wie exporteert?", f"book_export_actor_{project.id}", doing="een export")
    with columns[1]:
        note = st.text_input(
            "Notitie bij deze export (optioneel)",
            key=ui.form_key(f"book_export_note_{project.id}"),
            placeholder="Bijv. eerste leesversie",
        )

    for kind in _OUTPUTS:
        _output(b, project, plan, kind, blockers[kind], actor=actor, note=note, title=title)
        if kind == "review":
            _review(b, project, plan)

    _exports(b, project, plan, title)
    _attempts(b, project)


def _output(
    b: Backend,
    project: Project,
    plan: BookPlan,
    kind: str,
    blockers: list[Finding],
    *,
    actor: str,
    note: str,
    title: str,
) -> None:
    """Eén soort uitvoer: wat het is, wat het nog tegenhoudt (van de engine) en de knop om het te maken."""
    info = _OUTPUTS[kind]
    with st.container(border=True):
        st.subheader(taxonomy.EXPORT_KINDS[kind], anchor=False)
        st.caption(info["what"])
        if blockers:
            st.markdown(f"{ui.badge('Nog niet mogelijk', 'red')} Eerst nodig:")
            for finding in blockers:
                st.markdown(_reason_line(finding))
        else:
            st.markdown(ui.badge("Kan nu", "green"))
        made = engine.latest_output(b, plan, kind)
        if made is not None:
            st.caption(
                f"Van deze versie van het boek is er al een: export #{made.id} ({ui.fmt_dt(made.created_at)}). "
                "Een nieuwe vervangt die niet; beide blijven bewaard."
            )
        if st.button(
            info["button"],
            type="primary" if kind == "final" else "secondary",
            icon=info["icon"],
            disabled=bool(blockers),
            key=f"book_output_{kind}_{project.id}",
        ):
            if actor:
                _remember_name(b, actor)
                _make_output(b, project, kind, note=note, actor=actor, is_mock=plan.is_mock)
            else:
                # Geen lege naam naar de backend sturen (die zou weigeren): eerst om de naam vragen.
                st.error(
                    "Vul eerst je naam in bij “Wie exporteert?”: bij een export wordt vastgelegd wie die maakte. "
                    "Er is niets vastgelegd.",
                    icon=":material/person:",
                )
        if kind != "final" and made is not None and st.toggle(
            "Bekijken en downloaden", key=f"book_output_view_{made.id}"
        ):
            _reading_view(b, made, title)


def _make_output(b: Backend, project: Project, kind: str, *, note: str, actor: str, is_mock: bool) -> None:
    """Maak één soort uitvoer. Elke afloop geeft een gewone melding, nooit een kale foutmelding (EXP-F6).

    Gaat het mis, dan is er geen export vastgelegd. Of de poging met de reden in het logboek staat, wordt
    nagekeken en zo gemeld: lukte zelfs dat vastleggen niet, dan staat ze als “Niet afgerond”.
    """
    known = _attempt_ids(b, project.id)
    try:
        with st.spinner(_OUTPUTS[kind]["spinner"]):
            export = engine.export_output(b, project.id, kind, is_mock=is_mock, note=note, actor=actor)
    except engine.ExportBlocked as exc:
        # Tegengehouden door de regel van deze soort, bij het narekenen van de bronbestanden, bij het
        # nameten van de PDF's, bij de controle van de tekst of door de kern zelf.
        st.error(ui.esc(exc), icon=":material/error:")
        for finding in exc.findings:
            st.markdown(_finding_line(finding))
    except KinderboekError as exc:
        st.error(ui.esc(exc), icon=":material/error:")
    except OSError as exc:  # bevinding O15: bijvoorbeeld een volle schijf
        st.error(
            f"Het maken of opslaan van de bestanden is mislukt: {ui.esc(_os_problem(exc))}. Er is geen export "
            f"vastgelegd; {_attempt_outcome(b, project.id, known)} Los het probleem op (maak bijvoorbeeld ruimte vrij "
            "op de schijf) en probeer het daarna opnieuw.",
            icon=":material/error:",
        )
    except Exception as exc:  # EXP-F6: ook een onverwachte fout (bijv. een database die bezet blijft)
        st.error(
            f"Er ging iets onverwachts mis: {ui.esc(_problem(exc))}. Er is geen export vastgelegd; "
            f"{_attempt_outcome(b, project.id, known)} Probeer het later opnieuw; gaat het weer mis, kijk dan bij "
            "Systeem.",
            icon=":material/error:",
        )
    else:
        ui.reset_form(f"book_export_note_{project.id}")
        ui.flash(f"{taxonomy.EXPORT_KINDS[kind]}: export #{export.id} is gemaakt en vastgelegd.")
        st.rerun()


def _attempt_ids(b: Backend, project_id: int) -> set[int] | None:
    """De nummers van de pogingen van vóór deze klik; ``None`` als ze niet te lezen zijn."""
    try:
        return {attempt.id for attempt in b.books.list_export_attempts(project_id)}
    except Exception:  # de melding over de fout zelf gaat voor
        return None


def _attempt_outcome(b: Backend, project_id: int, known: set[int] | None) -> str:
    """Wat er na een mislukte export met de poging is gebeurd, zoals de backend het nu vastheeft."""
    if known is None:
        return "of de poging in het logboek staat, kon niet worden nagekeken."
    try:
        new = [attempt for attempt in b.books.list_export_attempts(project_id) if attempt.id not in known]
    except Exception:  # de melding over de fout zelf gaat voor
        return "of de poging in het logboek staat, kon niet worden nagekeken."
    if not new:
        return "er is ook geen poging begonnen."
    attempt = max(new, key=lambda item: item.id)
    if attempt.status == "failed":
        return f"de mislukte poging #{attempt.id} staat met de reden in het logboek en bij “Eerdere pogingen”."
    if attempt.status == "open":
        return (
            f"poging #{attempt.id} kon niet als mislukt worden vastgelegd en staat bij “Eerdere pogingen” als "
            "“Niet afgerond”."
        )
    label = taxonomy.EXPORT_ATTEMPT_STATUSES.get(attempt.status, attempt.status)
    return f"poging #{attempt.id} staat bij “Eerdere pogingen” ({label.lower()})."


def _os_problem(exc: OSError) -> str:
    """Wat het besturingssysteem meldde, zo veel mogelijk in gewone taal."""
    if exc.errno in _OS_PROBLEMS:
        return _OS_PROBLEMS[exc.errno]
    detail = exc.strerror or str(exc) or type(exc).__name__
    return f"het besturingssysteem meldde “{detail}”"


def _problem(exc: Exception) -> str:
    detail = str(exc).strip()
    return f"{type(exc).__name__}: {detail[:300]}" if detail else type(exc).__name__


def _review(b: Backend, project: Project, plan: BookPlan) -> None:
    """De beoordeling van precies deze versie van het boek door een mens."""
    with st.container(border=True):
        st.subheader("Beoordeling", anchor=False)
        st.caption(
            "Een mens leest de review-PDF en legt vast: goedgekeurd, of wijzigingen gevraagd (met wat er anders "
            "moet). Vrijgeven en drukklare bestanden kunnen alleen met een goedkeuring van precies deze versie: "
            "verandert het boek daarna, dan is een nieuwe beoordeling nodig."
        )
        approval = b.books.valid_approval(project.id, plan.fingerprint)
        latest = b.books.latest_review(project.id)
        if approval is not None:
            st.success(
                f"Goedgekeurd door {ui.esc(approval.reviewer)} op {ui.fmt_dt(approval.created_at)} (beoordeling "
                f"#{approval.id}): precies deze versie.",
                icon=":material/verified:",
            )
        elif latest is not None and latest.fingerprint == plan.fingerprint:
            st.warning(
                f"{ui.esc(latest.reviewer)} vroeg op {ui.fmt_dt(latest.created_at)} om wijzigingen (beoordeling "
                f"#{latest.id}). Pas het boek aan, maak een nieuwe review-PDF en laat die beoordelen.",
                icon=":material/rate_review:",
            )
        elif latest is not None:
            st.info(
                f"De laatste beoordeling (#{latest.id}) gaat over een eerdere versie van het boek; deze versie is nog "
                "niet beoordeeld.",
                icon=":material/info:",
            )
        if engine.latest_output(b, plan, "review") is None:
            st.caption(
                "Maak eerst de review-PDF van deze versie (hierboven) en lees die: een beoordeling gaat over precies "
                "het boek dat je gelezen hebt."
            )
        else:
            _review_form(b, project, plan)
        _review_history(b, project, plan)


def _review_form(b: Backend, project: Project, plan: BookPlan) -> None:
    name = f"book_review_{project.id}"
    key = ui.form_key(name)
    with st.form(f"form_{key}"):
        decision = st.radio(
            "Besluit",
            list(taxonomy.BOOK_REVIEW_DECISIONS),
            index=None,
            format_func=lambda option: taxonomy.BOOK_REVIEW_DECISIONS[option],
            horizontal=True,
            key=f"{key}__decision",
        )
        columns = st.columns([1, 3])
        with columns[0]:
            target = _choice("Waarover", taxonomy.FEEDBACK_TARGET_TYPES, "general", f"{key}__target")
        comments = columns[1].text_area(
            "Wat moet er anders? (één opmerking per regel)",
            key=f"{key}__comments",
            height=100,
            help="Bij “Wijzigingen gevraagd” is minstens één opmerking nodig. Bij een goedkeuring mag het leeg blijven.",
        )
        note = st.text_input("Notitie (optioneel)", key=f"{key}__note")
        reviewer = _name_input("Wie beoordeelt?", f"{key}__reviewer", doing="een beoordeling")
        submitted = st.form_submit_button("Beoordeling vastleggen", type="primary", icon=":material/rate_review:")
    if not submitted:
        return
    if not reviewer:
        st.error(
            "Vul eerst je naam in bij “Wie beoordeelt?”: bij een beoordeling wordt vastgelegd wie die gaf. Er is "
            "niets vastgelegd.",
            icon=":material/person:",
        )
        return
    feedback = [
        {"target_type": target, "target_id": None, "comment": line.strip()}
        for line in (comments or "").splitlines()
        if line.strip()
    ]
    with ui.error_box():
        review = b.books.record_review(project.id, decision, plan.fingerprint, reviewer, feedback, note)
        _remember_name(b, reviewer)
        ui.reset_form(name)
        ui.flash(f"Beoordeling #{review.id} is vastgelegd: {taxonomy.BOOK_REVIEW_DECISIONS[review.decision]}.")
        st.rerun()


def _review_history(b: Backend, project: Project, plan: BookPlan) -> None:
    reviews = b.books.list_reviews(project.id)
    if not reviews:
        return
    with st.expander(f"Beoordelingen ({len(reviews)})", icon=":material/history:"):
        st.caption("Elke beoordeling blijft bewaard. Alleen de nieuwste telt: een oudere goedkeuring vervalt.")
        for review in reviews:
            _review_line(review, current=review.fingerprint == plan.fingerprint)


def _review_line(review: BookReview, *, current: bool) -> None:
    label = taxonomy.BOOK_REVIEW_DECISIONS.get(review.decision, review.decision)
    line = f"{ui.badge(label, _DECISION_COLORS.get(review.decision, 'gray'))} **Beoordeling #{review.id}**"
    line += f" · {ui.fmt_dt(review.created_at)} · {ui.esc(review.reviewer)}"
    line += " · deze versie" if current else " · een andere versie van het boek"
    st.markdown(line)
    if review.note:
        st.caption(ui.esc(review.note))
    for item in review.feedback:
        target = taxonomy.FEEDBACK_TARGET_TYPES.get(item.target_type, item.target_type)
        number = f" #{item.target_id}" if item.target_id is not None else ""
        st.caption(f"- {ui.esc(target)}{number}: {ui.esc(item.comment)}")


def _exports(b: Backend, project: Project, plan: BookPlan, title: str) -> None:
    exports = b.books.list_exports(project.id)
    st.subheader(f"Gemaakte exports ({len(exports)})", anchor=False)
    if not exports:
        st.caption("Er is nog niets geëxporteerd.")
        return
    for export in exports:
        manifest = export.manifest if isinstance(export.manifest, dict) else {}
        with st.container(border=True):
            current = export.fingerprint == plan.fingerprint
            state = (
                ui.badge("Gelijk aan het boek van nu", "green")
                if current
                else ui.badge("Het boek is sindsdien gewijzigd", "orange")
            )
            kind = ui.badge(taxonomy.EXPORT_KINDS.get(export.kind, export.kind), _KIND_COLORS.get(export.kind, "gray"))
            who = f" · {ui.esc(export.created_by)}" if export.created_by else ""
            mock = f" {ui.badge('MOCK', 'red')}" if manifest.get("is_mock") is True else ""
            st.markdown(
                f"{kind} **Export #{export.id}** · {ui.fmt_dt(export.created_at)}{who} · {export.page_count} "
                f"pagina's {state}{mock}"
            )
            if export.note:
                st.caption(ui.esc(export.note))
            notices = manifest.get("notices")
            if isinstance(notices, list) and notices:
                shown = "; ".join(ui.esc(notice) for notice in notices if isinstance(notice, str))
                st.caption(f"Met de melding op elke pagina: {shown}")
            parts = taxonomy.EXPORT_PART_LABELS.get(export.kind, taxonomy.EXPORT_PART_LABELS["final"])
            cover = manifest.get("cover") if isinstance(manifest.get("cover"), dict) else {}
            st.caption(
                f"{parts['interior']} {ui.fmt_bytes(export.interior_bytes)} · {parts['cover'].lower()} "
                f"{ui.fmt_bytes(export.cover_bytes)}"
                + (f" · rug {cover['spine_mm']:g} mm" if export.kind == "final" and _is_number(cover.get("spine_mm")) else "")
            )
            warnings = manifest.get("warnings")
            if isinstance(warnings, list) and warnings:
                st.caption(f"Gemaakt met {ui.plural(len(warnings), 'waarschuwing', 'waarschuwingen')}:")
                for warning in warnings:
                    st.caption(f"- {_reason_text(warning)}")
            # De bestanden kunnen groot zijn: pas inlezen als erom gevraagd wordt.
            if st.toggle("Bestanden klaarzetten om te downloaden", key=f"book_export_files_{export.id}"):
                _export_downloads(b, export, manifest.get("title") or title)


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _attempts(b: Backend, project: Project) -> None:
    """Alle exportpogingen, ook de tegengehouden en mislukte (bevinding O12): er verdwijnt er geen."""
    attempts = b.books.list_export_attempts(project.id)
    if not attempts:
        return
    with st.expander(f"Eerdere pogingen ({len(attempts)})", icon=":material/history:"):
        st.caption(
            "Elke export begint als poging. Ook een poging die werd tegengehouden of mislukte, blijft bewaard, met de "
            "reden. Je vindt ze ook in het logboek."
        )
        for attempt in attempts:
            _attempt_line(attempt)


def _attempt_line(attempt: ExportAttempt) -> None:
    label = taxonomy.EXPORT_ATTEMPT_STATUSES.get(attempt.status, attempt.status)
    kind = taxonomy.EXPORT_KINDS.get(attempt.kind, attempt.kind)
    line = f"{ui.badge(label, _ATTEMPT_COLORS.get(attempt.status, 'gray'))} **Poging #{attempt.id}** · {ui.esc(kind)}"
    line += f" · {ui.fmt_dt(attempt.created_at)} · {ui.esc(attempt.created_by)}"
    if attempt.export_id is not None:
        line += f" · werd export #{attempt.export_id}"
    st.markdown(line)
    if attempt.status == "open":
        st.caption(
            "Nog bezig, of niet afgerond (bijvoorbeeld omdat het programma tijdens het maken stopte). Er is van deze "
            "poging geen export vastgelegd."
        )
    # EXP-F5: de redenen komen uit de database; ook een reden die geen {where, message} is, breekt het scherm niet.
    reasons = attempt.reasons if isinstance(attempt.reasons, list) else [attempt.reasons]
    for reason in reasons:
        st.caption(f"- {_reason_text(reason)}")


def _reason_text(reason: object) -> str:
    """Een reden of waarschuwing zoals die is vastgelegd, als veilige tekst; ook als het geen object is."""
    if isinstance(reason, dict):
        where, message = reason.get("where", ""), reason.get("message", "")
        if where or message:
            return f"{ui.esc(where)}: {ui.esc(message)}" if where else ui.esc(message)
    return ui.esc(reason if isinstance(reason, str) else repr(reason))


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
    parts = taxonomy.EXPORT_PART_LABELS.get(export.kind, taxonomy.EXPORT_PART_LABELS["final"])
    with st.container(horizontal=True):
        for part in ("interior", "cover"):
            st.download_button(
                f"{parts[part]} (PDF)",
                files[part],
                file_name=engine.export_filename(title, part, kind=export.kind),
                mime="application/pdf",
                key=f"book_export_{export.id}_{part}",
                icon=":material/download:",
            )


@st.cache_data(show_spinner="De pagina's worden klaargezet …", max_entries=4)
def _reading_images(data_dir: str, export_id: int) -> list[bytes]:
    """De pagina's van een vastgelegde review-PDF of vrijgegeven boek als kleine plaatjes.

    ``data_dir`` doet in de functie zelf niets, maar houdt de bewaarde plaatjes per datamap apart. Een
    export verandert nooit, dus de plaatjes blijven geldig.
    """
    b = ui.backend()
    export = b.books.get_export(export_id)
    data = b.books.read_export(export, "interior")  # rekent de hash na
    encoded: list[bytes] = []
    for image in preview.rasterize(data, dpi=_READING_DPI):
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=85)
        encoded.append(buffer.getvalue())
    return encoded


def _reading_view(b: Backend, export: BookExport, title: str) -> None:
    """Een review-PDF of vrijgegeven boek: downloaden, en de pagina's hier bekijken."""
    _export_downloads(b, export, title)
    try:
        pages = _reading_images(str(b.data_dir), export.id)
    except KinderboekError as exc:  # een beschadigd bestand wordt nooit getoond
        st.warning(f"{ui.esc(exc)} Kijk ook bij Systeem (controle van de opslag).", icon=":material/broken_image:")
        return
    st.caption(f"De {len(pages)} pagina's van export #{export.id}, zoals ze in de PDF staan (eerst de kaft).")
    for column, (number, image) in ui.grid(list(enumerate(pages)), 5):
        column.image(image, caption="Kaft" if number == 0 else f"Pagina {number}", width="stretch")
