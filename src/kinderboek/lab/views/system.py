"""Scherm: waar staan de gegevens, zijn ze intact, en hoe maak je een reservekopie?"""

from __future__ import annotations

import streamlit as st

from .. import ui


def render() -> None:
    b = ui.backend()
    info = b.info()
    ui.page_header("Systeem", "Waar de gegevens staan, of ze intact zijn en hoe je een reservekopie maakt.")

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
            "altijd weg."
        )
        st.code(str(info.data_dir), language=None)
        st.caption(
            "Een andere map gebruiken? Zet de omgevingsvariabele KINDERBOEK_DATA_DIR voordat je de applicatie start."
        )

        st.subheader("Reservekopie", anchor=False)
        st.caption(
            "Maakt een veilige kopie van de database in de submap backups. De afbeeldingen en PDF-bestanden zitten "
            "daar niet in: kopieer voor een volledige back-up de hele gegevensmap."
        )
        if st.button("Reservekopie van de database maken", icon=":material/backup:"):
            with ui.error_box():
                path = b.backup_database()
                st.success(f"Reservekopie gemaakt: {path}", icon=":material/task_alt:")

        st.subheader("Controle", anchor=False)
        st.caption(
            "Controleert de database en rekent van elke afbeelding en elke geëxporteerde PDF na of het bestand nog "
            "aanwezig en ongewijzigd is."
        )
        if st.button("Gegevens controleren", icon=":material/fact_check:"):
            with st.spinner("Bezig met controleren"):
                problems = b.check_integrity()
            if problems:
                st.error(f"{len(problems)} probleem/problemen gevonden:", icon=":material/error:")
                for problem in problems:
                    st.text(problem)
            else:
                st.success("Alles in orde: de database is intact en alle bestanden kloppen.", icon=":material/task_alt:")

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
