"""Scherm: waar staan de gegevens, zijn ze intact, en hoe maak je een back-up?"""

from __future__ import annotations

import streamlit as st

from kinderboek.core.backend import BackupReport

from .. import ui


def render() -> None:
    b = ui.backend()
    info = b.info()
    ui.page_header("Systeem", "Waar de gegevens staan, of ze intact zijn en hoe je een back-up maakt.")

    columns = st.columns(4)
    columns[0].metric("Projecten", info.project_count, border=True)
    columns[1].metric("Afbeeldingen", info.image_count, border=True)
    columns[2].metric("Database", ui.fmt_bytes(info.database_bytes), border=True)
    columns[3].metric(
        "Schemaversie",
        info.schema_version,
        border=True,
        help=f"Aantal toegepaste databasemigraties. SQLite {info.sqlite_version}.",
    )

    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Opslag", anchor=False)
        st.caption(
            "Alles staat lokaal in één map: de database met alle gegevens en versies, en de map files met de "
            "afbeeldingen en de geëxporteerde PDF-bestanden. De map cache bevat alleen verkleinde kopieën en mag "
            "altijd weg. In de map backups staan de back-ups die je hieronder maakt."
        )
        st.code(str(info.data_dir), language=None)
        st.caption(
            "Een andere map gebruiken? Zet de omgevingsvariabele KINDERBOEK_DATA_DIR voordat je de applicatie start."
        )

        st.subheader("Back-up", anchor=False)
        st.caption(
            "Maakt een volledige back-up in de submap backups: de database én alle afbeeldingen en PDF-bestanden "
            "die erbij horen. Elk bestand wordt tijdens het kopiëren nagerekend. Daarna wordt de hele back-up "
            "gecontroleerd, zodat je weet dat hij terug te zetten is."
        )
        if st.button("Volledige back-up maken", icon=":material/backup:"):
            with ui.error_box():
                with st.spinner("Bezig met de back-up"):
                    report = b.create_backup()
                _show_backup(report)
        st.caption(
            "Een back-up terugzetten kan nog niet met een knop in dit scherm. Het gaat nu met één opdracht in de "
            "code (Backend.restore_backup), en alleen in een nieuwe, lege map buiten de gegevensmap: bestaande "
            "gegevens worden nooit overschreven."
        )

        st.subheader("Controle", anchor=False)
        st.caption(
            "Controleert de database en rekent van elke afbeelding en elke geëxporteerde PDF na of het bestand nog "
            "aanwezig en ongewijzigd is. Kijkt ook of de bewaking in de database nog compleet is: de regels die "
            "tegenhouden dat geschiedenis wordt overschreven. Meldt verder resten van een afgebroken opslag en "
            "verwijzingen tussen twee projecten."
        )
        if st.button("Gegevens controleren", icon=":material/fact_check:"):
            with st.spinner("Bezig met controleren"):
                problems = b.check_integrity()
            if problems:
                st.error(f"{ui.plural(len(problems), 'probleem', 'problemen')} gevonden:", icon=":material/error:")
                for problem in problems:
                    st.text(problem)
            else:
                st.success(
                    "Alles in orde: de database is intact, de bewaking is compleet en alle bestanden kloppen.",
                    icon=":material/task_alt:",
                )

    with right:
        st.subheader("Wat dit systeem nu doet", anchor=False)
        st.markdown(
            "- Boekprojecten met één centrale, versieerbare Story Bible\n"
            "- Verhaal, scènes, personages, locaties, objecten en stijl, elk met versiegeschiedenis\n"
            "- Prompts met versies: experimenteel en goedgekeurd voor productie zijn gescheiden\n"
            "- Referentiebeelden en handmatig geïmporteerde generaties, met herkomst\n"
            "- Vergelijken, beoordelen en fouten vastleggen\n"
            "- Snapshots van de hele Story Bible en een onveranderlijk logboek\n"
            "- Het boek opmaken, als preview bekijken en exporteren als drukklare PDF (binnenwerk en omslag), "
            "met een controle die de export tegenhoudt bij blokkerende fouten"
        )
        st.subheader("Wat nog niet is gebouwd", anchor=False)
        st.markdown(
            "- Koppelingen met taalmodellen en beeldmodellen (genereren gebeurt nu buiten dit systeem)\n"
            "- Automatische vergelijkende kwaliteitscontrole van de illustraties\n"
            "- Webshop, betalingen en automatisch bestellen bij de drukker (de PDF's lever je nu zelf aan)"
        )
        st.caption(
            "Het Production Lab en de latere webshop gebruiken dezelfde backend (kinderboek.core) en dezelfde "
            "Production Engine (kinderboek.engine). Het Lab heeft geen eigen opslag of productielogica."
        )


def _show_backup(report: BackupReport) -> None:
    """Zeg in gewone taal wat er is bewaard en of de controle is geslaagd."""
    saved = (
        f"de database ({ui.fmt_bytes(report.database_bytes)}) en "
        f"{ui.plural(report.file_count, 'bestand', 'bestanden')} met afbeeldingen en PDF's "
        f"({ui.fmt_bytes(report.file_bytes)})"
    )
    if report.ok:
        st.success(
            f"Back-up gemaakt. Bewaard: {saved}. De controle is geslaagd: de back-up is compleet en terug te zetten.",
            icon=":material/task_alt:",
        )
    else:
        st.warning(
            f"Back-up gemaakt, maar de controle is niet geslaagd. Bewaard: {saved}. "
            f"De controle vond {ui.plural(len(report.problems), 'probleem', 'problemen')}:",
            icon=":material/warning:",
        )
        for problem in report.problems:
            st.text(problem)
    st.code(str(report.path), language=None)
    st.caption(
        "De back-up staat op dezelfde schijf als de gegevens. Kopieer deze map naar een andere schijf of naar een "
        "cloudmap: pas dan ben je ook beschermd als de schijf stukgaat."
    )
