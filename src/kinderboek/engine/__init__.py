"""De Production Engine: van Story Bible naar boek.

In deze fase bestaat alleen het laatste stuk van de productie: **opmaak en PDF-export**.
Personalisatie, verhaal- en beeldgeneratie en automatische kwaliteitscontrole komen later in
dezelfde map.

Belangrijkste regel: de engine heeft **geen eigen opslag en geen eigen interface**. Hij leest en
schrijft uitsluitend via ``kinderboek.core.Backend`` en importeert nooit Streamlit. Daardoor maakt
het Production Lab precies dezelfde boeken als de latere webshop.

    from kinderboek.core import Backend
    from kinderboek import engine

    backend = Backend()
    plan = engine.build_plan(backend, project_id)       # pagina's + bevindingen
    if plan.can_export:
        export = engine.export_final(backend, project_id, actor="Sanne")   # zonder naam: geen export

Een export gaat altijd door de exportpoort van de kern (``backend.books.begin_export`` en
``complete_export``): de kern controleert zelf nog eens of het boek klaar is en legt elke poging
vast, ook een tegengehouden of mislukte (``backend.books.list_export_attempts``).

Onderdelen:

- ``printspec``  de aanleverspecificatie van de drukker (geverifieerd / uit de portal (bevestigen) / eigen keuze)
- ``layout``     paginering en plaatsing van beeld en tekst, in millimeters; de typografie van het boek,
                 de Master-indeling en het voorstel voor één lettergrootte voor het hele boek
- ``typeset``    regels afbreken en tekstblokken plaatsen
- ``fonts``      de lettertypefamilies (Andika, EB Garamond), tekst meten, kerning
- ``imaging``    beelden bijsnijden, naar sRGB, verkleinen; meten hoe licht en rustig de zone onder de tekst is
- ``checks``     de controle vóór het drukken (blokkerende fouten en waarschuwingen)
- ``pdf``        pagina's tekenen als PDF en het resultaat nameten
- ``preview``    PDF-pagina's als plaatjes naast elkaar leggen
- ``book``       de ingang: plan maken, PDF's maken, definitieve export vastleggen
"""

from .book import (
    ENGINE_VERSION,
    BookPlan,
    ExportBlocked,
    build_plan,
    current_settings,
    export_filename,
    export_final,
    measure,
    render_cover,
    render_interior,
)
from .checks import ERROR, WARNING, Finding
from .imaging import Tone, ZoneTone, measure_text_zones
from .layout import FontSizeAdvice, TextFit, Typography, book_typography, master_layout, propose_font_size, story_fits
from .printspec import DEFAULT_SPEC, PrintSpec, load_spec

__all__ = [
    "DEFAULT_SPEC",
    "ENGINE_VERSION",
    "ERROR",
    "WARNING",
    "BookPlan",
    "ExportBlocked",
    "Finding",
    "PrintSpec",
    "build_plan",
    "current_settings",
    "export_filename",
    "export_final",
    "load_spec",
    "measure",
    "render_cover",
    "render_interior",
]

# De typografie en de Master-indeling (zie ``layout``).
__all__ += [
    "FontSizeAdvice",
    "TextFit",
    "Typography",
    "book_typography",
    "master_layout",
    "propose_font_size",
    "story_fits",
]

# De meting van de geschilderde zone onder de tekst, zonder oordeel (zie ``imaging``).
__all__ += ["Tone", "ZoneTone", "measure_text_zones"]
