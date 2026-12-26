"""Gedeelde bouwstenen voor de schermen van het Production Lab.

Hier staat alles wat meerdere schermen nodig hebben: toegang tot de backend, het actieve
project, meldingen, opmaak van datums en statussen, en een paar samengestelde onderdelen
(formulier voor een Story Bible-onderdeel, versiegeschiedenis, afbeeldingstegel).

Regel: dit bestand en de schermen bevatten geen bedrijfsregels en geen SQL. Ze vragen en
tonen alleen wat ``kinderboek.core`` teruggeeft.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import streamlit as st

from kinderboek.config import default_data_dir
from kinderboek.core import Backend, KinderboekError, ValidationError, diffing, taxonomy
from kinderboek.core.filestore import PREVIEW_PX, THUMBNAIL_PX
from kinderboek.core.models import Entity, Event, ImageRecord, Issue, Project, PromptVersion, Scene

from . import nav

#: Sleutel in de sessie waaronder het actieve project wordt onthouden.
ACTIVE_PROJECT = nav.ACTIVE_PROJECT

#: Toegestane bestandstypen bij het uploaden (de inhoud wordt in de kern nogmaals gecontroleerd).
UPLOAD_TYPES = ["png", "jpg", "jpeg", "webp"]


# ----------------------------------------------------------------------------
# Backend en sessie
# ----------------------------------------------------------------------------


@st.cache_resource(show_spinner=False)
def _backend_for(data_dir: str) -> Backend:
    return Backend(data_dir)


def backend() -> Backend:
    """De ene centrale backend. Alle schermen gebruiken deze; er is geen andere weg naar de data."""
    return _backend_for(str(default_data_dir()))


def actor() -> str:
    """De naam van wie er nu werkt (zijbalk). Wordt vastgelegd bij wijzigingen en beoordelingen."""
    return st.session_state.get("actor_name", "")


def set_active_project(project_id: int | None) -> None:
    """Maak een project actief en onthoud het voor de volgende keer dat de applicatie start."""
    st.session_state[ACTIVE_PROJECT] = project_id
    if project_id is not None:
        backend().settings.set("last_project_id", str(project_id))


def current_project() -> Project | None:
    project_id = st.session_state.get(ACTIVE_PROJECT)
    if project_id is None:
        return None
    project = backend().projects.find(project_id)
    return project if project is not None and not project.is_archived else None


def require_project() -> Project:
    """Het actieve project. Is er geen, dan toont het scherm een verwijzing en stopt het."""
    project = current_project()
    if project is None:
        st.info("Kies eerst een project in de zijbalk, of maak er een aan.", icon=":material/info:")
        nav.link("projects", label="Naar projecten")
        st.stop()
    return project


# ----------------------------------------------------------------------------
# Meldingen en foutafhandeling
# ----------------------------------------------------------------------------


def flash(message: str, icon: str = ":material/check_circle:", *, error: bool = False) -> None:
    """Bewaar een melding die ná de eerstvolgende herlaadbeurt wordt getoond.

    Gewone meldingen verschijnen kort rechtsonder; een foutmelding blijft bovenaan staan.
    """
    st.session_state.setdefault("_flash", []).append((message, icon, error))


def show_flash() -> None:
    for message, icon, error in st.session_state.pop("_flash", []):
        if error:
            st.error(esc(message), icon=":material/error:")
        else:
            st.toast(message, icon=icon)


@contextmanager
def error_box() -> Iterator[None]:
    """Toon een fout uit de kern (bijv. ongeldige invoer) als nette melding in het scherm.

    Gebruik::

        with ui.error_box():
            backend.projects.create(title)
            ui.flash("Project aangemaakt.")
            st.rerun()
    """
    try:
        yield
    except KinderboekError as exc:
        st.error(esc(exc), icon=":material/error:")


def form_key(name: str) -> str:
    """Sleutel voor een formulier dat na een geslaagde actie leeg moet worden.

    ``reset_form(name)`` verhoogt een teller in de sleutel; Streamlit ziet dan een nieuw,
    leeg formulier. Bij een invoerfout blijft de teller gelijk en blijft de invoer dus staan.
    """
    return f"{name}__{st.session_state.get(f'_gen_{name}', 0)}"


def reset_form(name: str) -> None:
    st.session_state[f"_gen_{name}"] = st.session_state.get(f"_gen_{name}", 0) + 1


# ----------------------------------------------------------------------------
# Opmaak
# ----------------------------------------------------------------------------

_MONTHS = ("jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec")
_MARKDOWN_SPECIALS = re.compile(r"([\\`*_{}\[\]()#+\-!$~>|:<])")

STATUS_COLORS: dict[str, str] = {
    # project
    "draft": "gray",
    "in_production": "blue",
    "in_review": "orange",
    "completed": "green",
    # promptversie / beoordeling
    "experimental": "orange",
    "approved": "green",
    "superseded": "gray",
    "rejected": "red",
    "needs_changes": "orange",
    # afbeelding
    "candidate": "blue",
    "selected": "green",
    # fout
    "open": "red",
    "resolved": "green",
    "wont_fix": "gray",
    "withdrawn": "gray",
    "low": "gray",
    "medium": "orange",
    "high": "red",
}


def esc(text: object) -> str:
    """Maak door gebruikers ingevoerde tekst veilig voor gebruik in Markdown (titels, labels)."""
    return _MARKDOWN_SPECIALS.sub(r"\\\1", str(text)).replace("\n", " ")


def fmt_dt(iso_utc: str | None) -> str:
    """Tijdstempel uit de database (UTC) als lokale tijd, bijvoorbeeld '14 dec 2026 18:44'."""
    if not iso_utc:
        return ""
    try:
        moment = datetime.fromisoformat(iso_utc.replace("Z", "+00:00")).astimezone()
    except ValueError:
        return iso_utc
    return f"{moment.day} {_MONTHS[moment.month - 1]} {moment.year} {moment:%H:%M}"


def fmt_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.0f} kB"
    return f"{size / (1024 * 1024):.1f} MB"


def plural(count: int, singular: str, plural_form: str) -> str:
    return f"{count} {singular if count == 1 else plural_form}"


def badge(label: str, color: str = "gray") -> str:
    """Een gekleurd label als Markdown-tekst (te gebruiken in st.markdown)."""
    return f":{color}-badge[{esc(label)}]"


def status_badge(key: str | None, labels: dict[str, str]) -> str:
    if key is None:
        return ""
    return badge(labels.get(key, key), STATUS_COLORS.get(key, "gray"))


def page_header(title: str, intro: str = "", *, project: Project | None = None) -> None:
    if project is not None:
        st.caption(f":material/menu_book: {esc(project.title)}")
    st.title(title, anchor=False)
    if intro:
        st.caption(intro)
    if project is not None:
        lock_notice(project)


def lock_notice(project: Project) -> str:
    """Zeg het als de inhoud van dit project alleen-lezen is (afgerond of gearchiveerd).

    De reden komt uit de backend (dezelfde regel die het opslaan weigert). Geeft de reden terug;
    leeg betekent: het project is te bewerken.
    """
    reason = backend().projects.edit_lock(project.id)
    if reason:
        st.warning(esc(reason), icon=":material/lock:")
    return reason


def labels_for(items: Iterable[tuple[int, str]]) -> dict[int, str]:
    """Labels voor een keuzelijst; dubbele namen krijgen hun nummer erbij zodat ze uniek zijn."""
    pairs = list(items)
    counts = Counter(label for _, label in pairs)
    return {key: (label if counts[label] == 1 else f"{label} (#{key})") for key, label in pairs}


def grid(items: Sequence[Any], columns: int) -> Iterator[tuple[Any, Any]]:
    """Verdeel ``items`` over rijen van ``columns`` kolommen: geeft steeds (kolom, item)."""
    for start in range(0, len(items), columns):
        for column, item in zip(st.columns(columns), items[start : start + columns], strict=False):
            yield column, item


def keep_choice(key: str, options: Sequence[Any], default: Any = None) -> Any:
    """Houd de keuze van een keuzelijst vast, ook als de teksten van de opties veranderen.

    Aanroepen vlak vóór de keuzelijst met dezelfde ``key``. Streamlit onthoudt een keuze als de
    *tekst* van de optie. Verandert die tekst (een scène krijgt een andere titel of plaats, een
    versie is niet langer de huidige), dan zou de keuze zoekraken en zou de browser een oud label
    tonen. Door de keuze hier zelf terug te schrijven is het programma de baas: de keuze blijft
    staan en de browser krijgt altijd het actuele label. Een keuze die niet meer bestaat valt
    terug op ``default``.
    """
    value = st.session_state.get(key, default)
    if value not in options:
        value = default
    st.session_state[key] = value
    return value


def keep_choices(key: str, options: Sequence[Any]) -> list[Any]:
    """Als ``keep_choice``, voor een lijst waarin je meerdere opties kunt kiezen."""
    values = [value for value in (st.session_state.get(key) or []) if value in options]
    st.session_state[key] = values
    return values


def select(
    label: str,
    options: Sequence[Any],
    *,
    key: str,
    format_func: Callable[[Any], str] = str,
    help: str | None = None,
) -> Any:
    """Een keuzelijst waarvan de keuze bewaard blijft, ook als je even naar een ander scherm gaat.

    Zonder eerdere (of nog geldige) keuze is de eerste optie gekozen.
    """
    options = list(options)
    keep_choice(key, options, options[0] if options else None)
    return st.selectbox(label, options, format_func=format_func, key=key, help=help, persist_state="session")


def switch(label: str, options: dict[str, str], key: str) -> str:
    """Een rij keuzeknoppen waarvan er altijd precies één gekozen is; de keuze wordt onthouden."""
    keys = list(options)
    keep_choice(key, keys, keys[0])
    choice = st.segmented_control(
        label,
        keys,
        format_func=lambda option: options[option],
        key=key,
        required=True,
        label_visibility="collapsed",
        persist_state="session",
    )
    return choice if choice in keys else keys[0]


# ----------------------------------------------------------------------------
# Keuzelijsten
# ----------------------------------------------------------------------------


def master_list(
    key: str,
    ids: Sequence[int],
    label_of: Callable[[int], str],
    *,
    new_label: str,
    empty_text: str,
    captions: Sequence[str] | None = None,
) -> int | None:
    """De lijst links in een scherm waaruit je één onderdeel kiest.

    Geeft het gekozen id terug, of ``None`` als de gebruiker iets nieuws wil aanmaken
    (of als de lijst leeg is). De keuze blijft bewaard als je naar een ander scherm gaat.
    """
    new_key = f"{key}_new"
    pending = st.session_state.pop(f"{key}_pending", None)
    if pending in ids:
        st.session_state[key] = pending
        st.session_state[new_key] = False

    if st.button(new_label, key=f"{key}_add", icon=":material/add:", width="stretch"):
        st.session_state[new_key] = True
    if not ids:
        st.caption(empty_text)
        return None

    creating = bool(st.session_state.get(new_key))
    if creating:
        st.session_state[key] = None  # niets gekozen: elke klik in de lijst verlaat de aanmaakstand
    else:
        keep_choice(key, ids, ids[0])
    chosen = st.radio(
        new_label,
        ids,
        index=None,
        format_func=lambda item_id: esc(label_of(item_id)),
        key=key,
        captions=captions,
        label_visibility="collapsed",
        on_change=_leave_create_mode,
        args=(new_key,),
        persist_state="session",
    )
    return None if creating else chosen


def _leave_create_mode(new_key: str) -> None:
    st.session_state[new_key] = False


def select_in_master_list(key: str, item_id: int) -> None:
    """Kies bij de volgende herlaadbeurt dit onderdeel in de lijst (bijv. na het aanmaken)."""
    st.session_state[f"{key}_pending"] = item_id


def cancel_create(key: str) -> None:
    st.session_state[f"{key}_new"] = False


def entity_choices(
    project_id: int,
    kinds: Sequence[str] = taxonomy.CAST_KINDS,
    *,
    keep_ids: Iterable[int] = (),
) -> tuple[list[int], Callable[[int], str]]:
    """Keuzelijst van Story Bible-onderdelen: ``(ids, labelfunctie)``.

    ``keep_ids`` zijn onderdelen die al gekoppeld zijn; die blijven in de lijst staan, ook als
    ze inmiddels gearchiveerd zijn (anders zou de bestaande koppeling stilletjes verdwijnen).
    """
    keep = set(keep_ids)
    entities = [
        entity
        for entity in backend().bible.list_entities(project_id, include_archived=True)
        if entity.kind in kinds and (not entity.is_archived or entity.id in keep)
    ]
    labels = labels_for(
        (
            entity.id,
            f"{taxonomy.ENTITY_KINDS[entity.kind].label}: {entity.name}"
            + (" (gearchiveerd)" if entity.is_archived else ""),
        )
        for entity in entities
    )
    return [entity.id for entity in entities], lambda entity_id: labels.get(entity_id, f"Onderdeel #{entity_id}")


def scene_label(scene: Scene) -> str:
    return f"{scene.position}. {scene.title}" if not scene.is_archived else f"{scene.title} (gearchiveerd)"


def scene_choices(project_id: int, *, keep_id: int | None = None) -> tuple[list[int], Callable[[int], str]]:
    """Keuzelijst van scènes in boekvolgorde: ``(ids, labelfunctie)``."""
    scenes = [
        scene
        for scene in backend().scenes.list(project_id, include_archived=True)
        if not scene.is_archived or scene.id == keep_id
    ]
    labels = labels_for((scene.id, scene_label(scene)) for scene in scenes)
    return [scene.id for scene in scenes], lambda scene_id: labels.get(scene_id, f"Scène #{scene_id}")


def prompt_version_choices(
    project_id: int, *, keep_id: int | None = None
) -> tuple[list[int], Callable[[int], str], dict[int, PromptVersion]]:
    """Keuzelijst van promptversies: ``(ids, labelfunctie, versies per id)``."""
    b = backend()
    names = {prompt.id: prompt.name for prompt in b.prompts.list(project_id, include_archived=True)}
    versions = b.prompts.project_versions(project_id)
    if keep_id is not None and keep_id not in {version.id for version in versions}:
        versions.append(b.prompts.get_version(keep_id))  # hoort bij een gearchiveerde prompt
    by_id = {version.id: version for version in versions}

    def label(version_id: int) -> str:
        version = by_id.get(version_id)
        if version is None:
            return f"Promptversie #{version_id}"
        status = taxonomy.PROMPT_STATUSES.get(version.status, version.status)
        return f"{names.get(version.prompt_id, 'Prompt')} · v{version.version_no} · {status}"

    return list(by_id), label, by_id


def image_label(image: ImageRecord, scene_labels: Callable[[int], str] | None = None) -> str:
    """Korte omschrijving van een beeld voor keuzelijsten en bijschriften."""
    parts = [f"#{image.id}"]
    if image.kind == "reference":
        parts.append("Referentie")
    elif image.scene_id is not None and scene_labels is not None:
        parts.append(scene_labels(image.scene_id))
    name = image.title or image.original_filename
    if name:
        parts.append(name)
    return " · ".join(parts)


# ----------------------------------------------------------------------------
# Instellingen (naam = waarde)
# ----------------------------------------------------------------------------


def settings_to_text(settings: dict[str, str]) -> str:
    return "\n".join(f"{name} = {value}" for name, value in settings.items())


def parse_settings(text: str) -> dict[str, str]:
    """Lees instellingen uit tekst met één ``naam = waarde`` per regel."""
    settings: dict[str, str] = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        name, separator, value = line.partition("=")
        if not separator or not name.strip() or not value.strip():
            raise ValidationError(f"Instelling niet begrepen: “{line}”. Schrijf elke regel als naam = waarde.")
        settings[name.strip()] = value.strip()
    return settings


def settings_input(label: str, settings: dict[str, str], key: str) -> str:
    return st.text_area(
        label,
        value=settings_to_text(settings),
        key=key,
        height=100,
        placeholder="seed = 1234\naspect ratio = 1:1",
        help="Eén instelling per regel, geschreven als naam = waarde.",
    )


# ----------------------------------------------------------------------------
# Story Bible-onderdelen: formulier, geschiedenis
# ----------------------------------------------------------------------------


def entity_fields(spec: taxonomy.EntityKind, data: dict, key_prefix: str) -> dict:
    """Teken de invulvelden van een Story Bible-onderdeel (binnen een ``st.form``).

    Welke velden er zijn staat in ``taxonomy.py``; dit formulier past zich daar vanzelf op aan.
    Korte velden staan twee aan twee, lange velden krijgen de volle breedte.
    """
    values: dict = {}
    pending: list[taxonomy.Field] = []

    def flush() -> None:
        for start in range(0, len(pending), 2):
            for column, field in zip(st.columns(2), pending[start : start + 2], strict=False):
                with column:
                    values[field.key] = _field_widget(field, data.get(field.key), key_prefix)
        pending.clear()

    group = None
    for field in spec.fields:
        if field.group != group:
            flush()
            group = field.group
            if group:
                st.markdown(f"**{group}**")
        if field.type == "long":
            flush()
            values[field.key] = _field_widget(field, data.get(field.key), key_prefix)
        else:
            pending.append(field)
    flush()
    return values


def _field_widget(field: taxonomy.Field, value: Any, key_prefix: str) -> Any:
    key = f"{key_prefix}__{field.key}"
    help_text = field.help or None
    if field.type == "long":
        return st.text_area(field.label, value=str(value or ""), key=key, help=help_text, height="content")
    if field.type == "integer":
        # Bewust een gewoon tekstveld en geen getalveld: het getalveld van de browser maakt van "3,5"
        # stilletjes 35, van "3.9" een 3 en van "1,0" een 10, en meldt grenzen in het Engels. Hier gaat
        # de getypte tekst via taxonomy.number_from_form ongewijzigd naar de kern; die weigert een
        # kommagetal, tekst of een getal buiten de grenzen met een Nederlandse melding.
        try:
            taxonomy.clean_field_value(field, value)
        except ValidationError as exc:
            # Een oude waarde die niet meer geldig is (bijv. 6,5 of 0). Die blijft in het veld staan:
            # opslaan lukt pas als het veld klopt of leeg is, zodat de waarde nooit stilletjes verdwijnt.
            st.warning(esc(f"De opgeslagen waarde is niet meer geldig. {exc} Pas het veld aan of maak het leeg."))
        typed = st.text_input(
            field.label,
            value=_number_text(value),
            key=key,
            help=help_text,
            placeholder="Niet ingevuld",
        )
        return taxonomy.number_from_form(typed)
    if field.type == "choice":
        options = list(field.options)
        if value and value not in options:
            options.append(value)  # een oude waarde die niet meer in de woordenlijst staat
        return st.selectbox(
            field.label,
            options,
            index=options.index(value) if value in options else None,
            key=key,
            help=help_text,
            placeholder="Maak een keuze",
        )
    return st.text_input(field.label, value=str(value or ""), key=key, help=help_text)


def _number_text(value: Any) -> str:
    """Een opgeslagen waarde van een getalveld zoals die in het tekstveld komt te staan.

    Precies wat er is opgeslagen, in gewone schrijfwijze: 6 als "6", 6.5 als "6,5". Ook een oude,
    ongeldige waarde (tekst, ja/nee, een lijst) staat er letterlijk, zodat je ziet wat je aanpast.
    """
    if value is None:
        return ""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value).replace(".", ",")
    return str(value)


def change_note_input(key: str) -> str:
    return st.text_input(
        "Wat heb je gewijzigd? (optioneel)",
        key=key,
        placeholder="Bijv. kleur van de sjaal aangepast na feedback",
        help="Deze toelichting komt in de versiegeschiedenis te staan.",
    )


def report_saved(what: str, old_version_no: int | None, new_version_no: int) -> None:
    """Meld het resultaat van opslaan: een nieuwe versie, of 'niets gewijzigd'."""
    if old_version_no is not None and new_version_no == old_version_no:
        flash("Er is niets gewijzigd; er is geen nieuwe versie gemaakt.", ":material/info:")
    else:
        flash(f"{what} opgeslagen als versie {new_version_no}.")


def singleton_editor(project: Project, kind_key: str) -> Entity | None:
    """Formulier + geschiedenis voor een onderdeel waarvan er één per project is."""
    b = backend()
    spec = taxonomy.entity_kind(kind_key)
    entity = b.bible.get_singleton(project.id, kind_key)
    version_no = entity.version_no if entity else None
    prefix = f"{kind_key}_{project.id}_v{version_no or 0}"

    if entity is None:
        st.caption("Nog niet ingevuld.")
    else:
        st.caption(version_caption(entity.version_no, entity.updated_at, entity.updated_by))
    with st.form(f"form_{prefix}"):
        values = entity_fields(spec, entity.data if entity else {}, prefix)
        note = change_note_input(f"{prefix}__note")
        submitted = st.form_submit_button("Opslaan", type="primary", icon=":material/save:")
    if submitted:
        with error_box():
            saved = b.bible.save_singleton(project.id, kind_key, values, change_note=note, actor=actor())
            report_saved(spec.label, version_no, saved.version_no)
            st.rerun()
    if entity is not None:
        entity_history(entity)
    return entity


def version_caption(version_no: int, when: str, who: str) -> str:
    text = f"Versie {version_no} · laatst gewijzigd {fmt_dt(when)}"
    return f"{text} door {esc(who)}" if who else text


def entity_history(entity: Entity) -> None:
    b = backend()
    history_panel(
        b.bible.history(entity.id),
        to_text=lambda version: diffing.entity_text(entity.kind, version.name, version.data),
        restore=lambda version_no: b.bible.restore(entity.id, version_no, actor=actor()),
        current_no=entity.version_no,
        key=f"entity_{entity.id}",
    )


def history_panel(
    versions: Sequence[Any],
    *,
    to_text: Callable[[Any], str],
    restore: Callable[[int], Any],
    current_no: int,
    key: str,
) -> None:
    """Versiegeschiedenis: oude versies bekijken, verschillen zien en een versie herstellen.

    ``versions`` zijn objecten met ``version_no``, ``change_note``, ``created_by`` en ``created_at``.
    """
    if not versions:
        return
    by_no = {version.version_no: version for version in versions}
    numbers = sorted(by_no, reverse=True)
    title = f"Versiegeschiedenis · {plural(len(numbers), 'versie', 'versies')}"
    with st.expander(title, icon=":material/history:"):

        def label(number: int) -> str:
            version = by_no[number]
            parts = [f"v{number}" + (" (huidig)" if number == current_no else ""), fmt_dt(version.created_at)]
            if version.created_by:
                parts.append(version.created_by)
            if version.change_note:
                parts.append(version.change_note)
            return " · ".join(parts)

        # De huidige versie zit in de sleutel: na opslaan begint de lijst weer bij de nieuwste versie.
        chosen = st.selectbox("Versie", numbers, format_func=label, key=f"{key}_hist_v{current_no}")
        if chosen not in by_no:
            chosen = numbers[0]
        version = by_no[chosen]
        previous = by_no.get(chosen - 1)

        modes: dict[str, str] = {}
        if previous is not None:
            modes["changes"] = f"Wat veranderde in v{chosen}"
        if chosen != current_no:
            modes["current"] = f"Verschil met de huidige versie (v{current_no})"
        modes["full"] = "Volledige inhoud"
        mode = switch("Weergave", modes, f"{key}_hist_mode_{chosen}")

        if mode == "changes" and previous is not None:
            _show_diff(to_text(previous), to_text(version), f"v{chosen - 1}", f"v{chosen}")
        elif mode == "current":
            _show_diff(to_text(version), to_text(by_no[current_no]), f"v{chosen}", f"v{current_no} (huidig)")
        else:
            st.code(to_text(version), language=None, wrap_lines=True)

        if chosen != current_no:
            if st.button(f"Versie {chosen} herstellen", key=f"{key}_restore_{chosen}", icon=":material/restore:"):
                with error_box():
                    restore(chosen)
                    flash(f"Versie {chosen} is hersteld als nieuwe versie.")
                    st.rerun()
            st.caption("Herstellen voegt een kopie toe als nieuwe versie. Er gaat niets verloren.")


def _show_diff(old_text: str, new_text: str, old_label: str, new_label: str) -> None:
    diff = diffing.unified_diff(old_text, new_text, old_label, new_label)
    if diff:
        st.code(diff, language="diff", wrap_lines=True)
    else:
        st.caption("Geen inhoudelijke verschillen.")


# ----------------------------------------------------------------------------
# Afbeeldingen
# ----------------------------------------------------------------------------


def show_image(image: ImageRecord, *, large: bool = False, original: bool = False, caption: str | None = None) -> None:
    """Toon een beeld: standaard een verkleinde kopie, op verzoek groot of het origineel."""
    b = backend()
    if not b.images.file_exists(image):
        st.warning(f"Het bestand van beeld #{image.id} ontbreekt.", icon=":material/broken_image:")
        return
    if original:
        path = b.images.path(image)
    else:
        path = b.images.preview(image, PREVIEW_PX if large else THUMBNAIL_PX)
    try:
        st.image(str(path), caption=caption, width="stretch")
    except (OSError, SyntaxError, ValueError):  # wat Pillow meldt bij een beschadigd of afgekapt bestand
        damaged_image(image)


def damaged_image(image: ImageRecord) -> None:
    """In plaats van een beeld dat niet te lezen is: een melding, zodat de rest van het scherm blijft werken."""
    st.warning(f"Het bestand van beeld #{image.id} is beschadigd.", icon=":material/broken_image:")


def image_badges(image: ImageRecord, *, verdict: str | None = None, open_issues: int = 0) -> str:
    """De statuslabels van een beeld als Markdown."""
    parts = []
    if image.kind == "reference":
        parts.append(badge("Referentie", "violet"))
    else:
        parts.append(status_badge(image.status, taxonomy.IMAGE_STATUSES))
    if verdict:
        parts.append(status_badge(verdict, {key: f"Oordeel: {label}" for key, label in taxonomy.REVIEW_VERDICTS.items()}))
    if open_issues:
        parts.append(badge(plural(open_issues, "open fout", "open fouten"), "red"))
    if image.is_archived:
        parts.append(badge("Gearchiveerd", "gray"))
    return " ".join(part for part in parts if part)


def open_review(image_id: int) -> None:
    """Open het beoordelingsscherm met dit beeld."""
    st.session_state["review_request"] = image_id
    nav.go("review")


#: Hoe de knop voor een nieuwe status van een gegenereerd beeld eruitziet: tekst, pictogram en de
#: melding na afloop. Welke knoppen er staan, beslist de backend (``images.status_choices``).
IMAGE_STATUS_BUTTONS: dict[str, tuple[str, str, str]] = {
    "selected": ("Kiezen voor het boek", ":material/check:", "Beeld #{id} is gekozen voor het boek."),
    "rejected": ("Afkeuren", ":material/close:", "Beeld #{id} is afgekeurd. Het blijft bewaard."),
    "candidate": ("Weer kandidaat", ":material/undo:", "Beeld #{id} is weer kandidaat."),
}

_IMAGE_STATUS_HELP = {
    "selected": "Per scène is er één gekozen beeld. "
    "Een eerder gekozen beeld van dezelfde scène wordt weer kandidaat.",
}


def image_status_buttons(
    image: ImageRecord, *, key: str, labels: dict[str, str] | None = None, primary: str | None = None
) -> list[str]:
    """Teken een knop voor elke statusstap die dit beeld nu mag zetten; geef de redenen van de rest.

    Welke stap mag, beslist de backend (``images.status_choices``: dezelfde regels als bij het
    opslaan). Een stap die nu niet mag, krijgt geen knop. De aanroeper toont de teruggegeven
    redenen, bijvoorbeeld dat een afgekeurd beeld eerst opnieuw beoordeeld moet worden. Weigert de
    backend de stap toch (iemand anders was net eerder), dan verschijnt zijn melding.

    Niet gebruiken als het project op slot zit (``lock_notice``): dan heeft elke stap dezelfde reden.
    """
    b = backend()
    blocked: list[str] = []
    for choice in b.images.status_choices(image.id):
        if not choice.allowed:
            if choice.reason and choice.reason not in blocked:
                blocked.append(choice.reason)
            continue
        label, icon, message = IMAGE_STATUS_BUTTONS.get(
            choice.status, (taxonomy.IMAGE_STATUSES.get(choice.status, choice.status), "", "Beeld #{id} is bijgewerkt.")
        )
        if st.button(
            (labels or {}).get(choice.status, label),
            key=f"{key}_{choice.status}_{image.id}",
            icon=icon or None,
            type="primary" if choice.status == primary else "secondary",
            help=_IMAGE_STATUS_HELP.get(choice.status),
        ):
            with error_box():
                b.images.set_status(image.id, choice.status, actor=actor())
                flash(message.format(id=image.id))
                st.rerun()
    return blocked


def blocked_reasons(reasons: Iterable[str]) -> None:
    """Zeg kort waarom een stap nu niet kan (de redenen komen uit de backend)."""
    for reason in reasons:
        st.caption(f":material/info: {esc(reason)}")


def import_uploads(
    files: Sequence[Any] | None, importer: Callable[[bytes, str], Any], *, project_id: int | None = None
) -> bool:
    """Importeer geüploade bestanden één voor één en meld per bestand wat er misging.

    Geeft ``True`` terug als er minstens één bestand is geïmporteerd of hersteld (de aanroeper
    herlaadt dan). Met ``project_id`` meldt het ook een herstel: krijgt een import een beeld terug dat
    er al was, dan heeft die import (volgens de backend) alleen het beschadigde bestand hersteld.
    """
    if not files:
        st.error("Kies eerst één of meer afbeeldingen.", icon=":material/error:")
        return False
    known = (
        {image.id for image in backend().images.list(project_id, include_archived=True)}
        if project_id is not None
        else set()
    )
    done = 0
    repaired: list[str] = []
    errors: list[str] = []
    for file in files:
        try:
            result = importer(file.getvalue(), file.name)
        except KinderboekError as exc:
            errors.append(f"{file.name}: {exc}")
            continue
        if getattr(result, "id", None) in known:
            repaired.append(
                f"Het bestand van afbeelding #{result.id} was beschadigd of weg en is hersteld ({file.name})."
            )
        else:
            done += 1
    if done:
        flash(f"{plural(done, 'afbeelding', 'afbeeldingen')} geïmporteerd.")
    for message in repaired:
        flash(message, ":material/build:")
    for message in errors:
        if done or repaired:
            flash(message, error=True)  # zichtbaar na het herladen
        else:
            st.error(esc(message), icon=":material/error:")
    return bool(done or repaired)


# ----------------------------------------------------------------------------
# Fouten
# ----------------------------------------------------------------------------


def issue_form(
    project_id: int,
    *,
    form_name: str,
    choices: Sequence[ImageRecord],
    label_of: Callable[[ImageRecord], str],
    image: ImageRecord | None = None,
    default_entity_id: int | None = None,
) -> None:
    """Formulier om een geconstateerde fout vast te leggen.

    Met ``image`` gaat het om dat ene beeld; anders kiest de gebruiker het beeld uit ``choices``.
    Uit ``choices`` komt ook het beeld waarmee is vergeleken.
    """
    b = backend()
    by_id = {item.id: item for item in choices}
    prefix = form_key(form_name)
    entity_ids, entity_label = entity_choices(project_id)

    def image_option(image_id: int) -> str:
        return label_of(by_id[image_id])

    with st.form(prefix, border=False):
        if image is None:
            image_id = st.selectbox(
                "In welk beeld zit de afwijking?",
                list(by_id),
                index=None,
                format_func=image_option,
                placeholder="Kies een beeld",
                key=f"{prefix}__image",
            )
        else:
            image_id = image.id
        compared_id = st.selectbox(
            "Vergeleken met (optioneel)",
            [other_id for other_id in by_id if image is None or other_id != image.id],
            index=None,
            format_func=image_option,
            placeholder="Bijv. het referentiebeeld of het beeld van een eerdere scène",
            key=f"{prefix}__compared",
        )
        columns = st.columns(3)
        category = columns[0].selectbox(
            "Categorie",
            list(taxonomy.ISSUE_CATEGORIES),
            format_func=lambda key: taxonomy.ISSUE_CATEGORIES[key],
            key=f"{prefix}__category",
        )
        severity = columns[1].selectbox(
            "Ernst",
            list(taxonomy.ISSUE_SEVERITIES),
            index=1,
            format_func=lambda key: taxonomy.ISSUE_SEVERITIES[key],
            key=f"{prefix}__severity",
        )
        entity_id = columns[2].selectbox(
            "Betreft (optioneel)",
            entity_ids,
            index=entity_ids.index(default_entity_id) if default_entity_id in entity_ids else None,
            format_func=entity_label,
            placeholder="Personage, locatie of object",
            key=f"{prefix}__entity",
        )
        description = st.text_area(
            "Wat wijkt er af?",
            height=80,
            placeholder="Bijv. de sjaal is blauw in plaats van rood",
            key=f"{prefix}__description",
        )
        submitted = st.form_submit_button("Fout vastleggen", type="primary", icon=":material/bug_report:")
    if submitted:
        if image_id is None:
            st.error("Kies het beeld waarin de afwijking zit.", icon=":material/error:")
            return
        with error_box():
            issue = b.reviews.add_issue(
                image_id,
                category,
                severity,
                description,
                entity_id=entity_id,
                compared_image_id=compared_id,
                reported_by=actor(),
            )
            reset_form(form_name)
            flash(f"Fout #{issue.id} is vastgelegd.")
            st.rerun()


def issue_card(
    issue: Issue,
    *,
    entity_label: Callable[[int], str],
    image_ids: Sequence[int],
    image_option: Callable[[int], str],
    thumbnail: ImageRecord | None = None,
) -> None:
    """Eén geconstateerde fout: de bevinding (onveranderlijk) en de afhandeling (aanpasbaar)."""
    b = backend()
    with st.container(border=True):
        body = st.container()
        if thumbnail is not None:
            picture, body = st.columns([1, 5])
            with picture:
                show_image(thumbnail)
        with body:
            st.markdown(
                " ".join(
                    (
                        f"**Fout #{issue.id}**",
                        status_badge(issue.status, taxonomy.ISSUE_STATUSES),
                        badge(taxonomy.ISSUE_CATEGORIES.get(issue.category, issue.category), "blue"),
                        badge(
                            f"Ernst: {taxonomy.ISSUE_SEVERITIES.get(issue.severity, issue.severity)}",
                            STATUS_COLORS.get(issue.severity, "gray"),
                        ),
                    )
                )
            )
            st.text(issue.description)
            facts = [f"beeld #{issue.image_id}"]
            if issue.entity_id is not None:
                facts.append(f"betreft {entity_label(issue.entity_id)}")
            if issue.compared_image_id is not None:
                facts.append(f"vergeleken met beeld #{issue.compared_image_id}")
            facts.append(f"gevonden door: {taxonomy.ISSUE_DETECTORS.get(issue.detected_by, issue.detected_by).lower()}")
            facts.append(f"gemeld {fmt_dt(issue.created_at)}" + (f" door {issue.reported_by}" if issue.reported_by else ""))
            st.caption(esc(" · ".join(facts)))
            if issue.status != "open":
                outcome = taxonomy.ISSUE_STATUSES.get(issue.status, issue.status)
                if issue.resolved_in_image_id is not None:
                    outcome += f" in beeld #{issue.resolved_in_image_id}"
                if issue.resolution_note:
                    outcome += f": {issue.resolution_note}"
                st.caption(esc(f"{outcome} ({fmt_dt(issue.updated_at)})"))

            with st.expander("Afhandeling wijzigen", icon=":material/task_alt:"):
                statuses = list(taxonomy.ISSUE_STATUSES)
                options = list(image_ids)
                if issue.resolved_in_image_id is not None and issue.resolved_in_image_id not in options:
                    options.append(issue.resolved_in_image_id)
                with st.form(f"issue_{issue.id}_{issue.updated_at}", border=False):
                    columns = st.columns(2)
                    status = columns[0].selectbox(
                        "Status",
                        statuses,
                        index=statuses.index(issue.status) if issue.status in statuses else 0,
                        format_func=lambda key: taxonomy.ISSUE_STATUSES[key],
                    )
                    fixed_id = columns[1].selectbox(
                        "Opgelost in beeld (optioneel)",
                        options,
                        index=options.index(issue.resolved_in_image_id)
                        if issue.resolved_in_image_id in options
                        else None,
                        format_func=image_option,
                        placeholder="Het beeld waarin de fout niet meer voorkomt",
                        help="Alleen van toepassing bij de status Opgelost. Zo ligt vast waarmee de verbetering is aangetoond.",
                    )
                    note = st.text_input("Toelichting", value=issue.resolution_note)
                    submitted = st.form_submit_button("Opslaan", icon=":material/save:")
                if submitted:
                    with error_box():
                        b.reviews.set_issue_status(
                            issue.id,
                            status,
                            resolution_note=note,
                            resolved_in_image_id=fixed_id if status == "resolved" else None,
                            actor=actor(),
                        )
                        flash(f"De afhandeling van fout #{issue.id} is bijgewerkt.")
                        st.rerun()


# ----------------------------------------------------------------------------
# Logboek
# ----------------------------------------------------------------------------

_EVENT_STATUS_LABELS = {
    "project": taxonomy.PROJECT_STATUSES,
    "image": taxonomy.IMAGE_STATUSES,
    "prompt_version": taxonomy.PROMPT_STATUSES,
    "issue": taxonomy.ISSUE_STATUSES,
}


def describe_event(event: Event) -> str:
    """Eén regel uit het logboek in gewone taal."""
    text = taxonomy.EVENT_LABELS.get(event.action, event.action)
    details = event.details or {}
    # Bij 'gegevens gewijzigd' staat onder "name"/"title" een {oud, nieuw}-paar; dat is geen naam.
    name = next(
        (details[key] for key in ("name", "title", "prompt", "label") if isinstance(details.get(key), str) and details[key]),
        None,
    )
    if name:
        text += f": {name}"
    elif event.subject_type in ("image", "issue", "review") and event.subject_id is not None:
        text += f" (#{event.subject_id})"
    if "version_no" in details:
        text += f" · versie {details['version_no']}"
    if event.subject_type in ("issue", "review") and "image_id" in details:
        text += f" · beeld #{details['image_id']}"
    if "verdict" in details:
        text += f" · {taxonomy.REVIEW_VERDICTS.get(details['verdict'], details['verdict'])}"
    labels = _EVENT_STATUS_LABELS.get(event.subject_type)
    old, new = details.get("old"), details.get("new")
    if labels and isinstance(new, str) and (old is None or isinstance(old, str)):
        text += f" · {labels.get(old, old or '–')} → {labels.get(new, new)}"
    if isinstance(details.get("problem"), str):
        text += f" · {taxonomy.FILE_PROBLEMS.get(details['problem'], details['problem'])}"
    if isinstance(details.get("reason"), str) and details["reason"]:
        text += f" · reden: {details['reason']}"
    return text
