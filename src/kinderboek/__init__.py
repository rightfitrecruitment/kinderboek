"""Kinderboek: productiesysteem voor gepersonaliseerde kinderboeken.

Onderdelen in deze fase:

- ``kinderboek.core``  de centrale backend: opslag, versiebeheer, Story Bible.
                       Importeert nooit een interface-bibliotheek.
- ``kinderboek.lab``   het interne Production Lab (Streamlit). Roept alleen ``core`` aan.
"""

__version__ = "0.1.0"
