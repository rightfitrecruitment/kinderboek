"""De orchestrator: de volgorde van de keten, en later de runner en de ingangen (ontwerp §4.10).

Nu gebouwd (ronde 4, CTX): ``kinderboek.orchestrator.pipeline`` met de pijplijn van §5.1 en de
afhankelijkheden van §6.2. De runner (``runner.py``), de ingangen (``api.py``) en de opdrachtregel
(``__main__.py``) komen later (O1, T14); ze bestaan nu nog niet.

Lagen (§1.2): de orchestrator gebruikt engine, core, services en profiles, nooit het Lab of Streamlit,
en schrijft nooit zelf SQL. Dit bestand importeert bewust niets, zodat ``import kinderboek.orchestrator``
geen engine of opmaak laadt.
"""
