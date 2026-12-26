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
    review = engine.export_output(backend, project_id, "review", is_mock=plan.is_mock, actor="Lezer (fictief)")
    # ... een mens leest de review-PDF en legt zijn oordeel vast:
    backend.books.record_review(project_id, "approved", review.fingerprint, "Lezer (fictief)")
    export = engine.export_final(backend, project_id, actor="Lezer (fictief)")   # zonder naam: geen export

Er zijn drie soorten uitvoer (``taxonomy.EXPORT_KINDS``): de review-PDF (om het boek te lezen en te
beoordelen), het vrijgegeven boek (precies de goedgekeurde versie) en de drukklare bestanden. Een
export gaat altijd door de exportpoort van de kern (``backend.books.begin_export`` en
``complete_export``): de kern controleert zelf nog eens of het boek klaar is en legt elke poging
vast, ook een tegengehouden of mislukte (``backend.books.list_export_attempts``).

Onderdelen:

- ``printspec``  de aanleverspecificatie van de drukker (geverifieerd / uit de portal (bevestigen) / eigen keuze)
- ``layout``     paginering en plaatsing van beeld en tekst, in millimeters; de typografie van het boek,
                 de Master-indeling en het voorstel voor één lettergrootte voor het hele boek; de vaste
                 24 pagina's van Standaard V2 en de meting van een verhaaltekst (``measure_story``)
- ``typeset``    regels afbreken en tekstblokken plaatsen, ook met harde en fluisterwoorden
- ``fonts``      de lettertypefamilies (Andika, EB Garamond, Liberation Serif), tekst meten, kerning
- ``imaging``    beelden bijsnijden, naar sRGB, verkleinen; meten hoe licht en rustig de zone onder de tekst is,
                 en of het tekstvak van een plaat leeg papier is
- ``checks``     de controle vóór het drukken (blokkerende fouten en waarschuwingen)
- ``pdf``        pagina's tekenen als PDF en het resultaat nameten
- ``preview``    PDF-pagina's als plaatjes naast elkaar leggen
- ``book``       de ingang: plan maken, PDF's maken, de drie soorten uitvoer vastleggen
"""

from .book import (
    ENGINE_VERSION,
    BookPlan,
    ExportBlocked,
    FormatChange,
    build_plan,
    change_format,
    check_exact_text,
    current_settings,
    export_filename,
    export_final,
    export_output,
    latest_output,
    measure,
    measure_reading,
    mock_images,
    output_banners,
    output_blockers,
    page_plan,
    reading_pages,
    render_cover,
    render_interior,
    render_reading,
)
from .checks import ERROR, FINAL_ONLY, REVIEW_BLOCKING, WARNING, Finding, blocks_output
from .imaging import Tone, ZoneTone, measure_text_zones
from .layout import (
    TEMPLATE_CHOICES,
    FontSizeAdvice,
    StoryMeasure,
    TextFit,
    Typography,
    book_typography,
    first_sentence,
    master_layout,
    measure_story,
    propose_font_size,
    story_fits,
    v2_fixed_sizes,
    v2_layout,
)
from .pdf import page_texts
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
    "TEMPLATE_CHOICES",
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

# De drie soorten uitvoer (review-PDF, vrijgegeven boek, drukklaar), het paginaplan en de controle van de tekst.
__all__ += [
    "FINAL_ONLY",
    "REVIEW_BLOCKING",
    "blocks_output",
    "check_exact_text",
    "export_output",
    "latest_output",
    "measure_reading",
    "mock_images",
    "output_banners",
    "output_blockers",
    "page_plan",
    "page_texts",
    "reading_pages",
    "render_reading",
]

# De boekvorm Standaard V2: de opmaak van een boek, en meten of een verhaaltekst past (zonder boek of database).
__all__ += ["StoryMeasure", "first_sentence", "measure_story", "v2_layout"]

# Voor een scherm: een boek overzetten naar een andere boekvorm, en de vaste maten in gewone taal.
__all__ += ["FormatChange", "change_format", "v2_fixed_sizes"]
