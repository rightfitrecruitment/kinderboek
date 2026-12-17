"""De aanleverspecificatie van de drukker, als gegevens.

Product: Print API, "Boek Hardcover 21 x 21 cm" (productcode ``boek_hc_21x21``).

Elke waarde in dit bestand is één van drie soorten, en dat staat er steeds bij:

* **geverifieerd**   letterlijk terug te vinden op de openbare pagina's van Print API
                     (``/drukwerk/hardcover-boeken``, ``/faq`` en ``/rugdiktes``; gelezen op 14-12-2026);
* **uit de portal**  niet openbaar: de maten van de twee PDF-bestanden staan op de productpagina achter
                     de login van ``portal.printapi.nl``. De eigenaar heeft ze daar op 17-12-2026
                     overgenomen (``PORTAL_DIMENSIONS``). Omdat ze niet openbaar na te lezen zijn,
                     bevestigt een mens ze in het Production Lab; tot die tijd is een definitieve export
                     geblokkeerd;
* **eigen keuze**    een veiligheidsmarge die wij zelf kiezen.

De bevestigde maten worden niet hier in de code gezet, maar via de centrale backend vastgelegd
(``backend.books.save_print_spec``). ``load_spec`` legt die over de standaardwaarden heen.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, fields, replace
from typing import TYPE_CHECKING

from ..core.taxonomy import PRINT_SPEC_FIELDS, PRINT_SPEC_PRINTER_FIELDS

if TYPE_CHECKING:  # alleen voor typecontrole; de engine gebruikt de backend, niet andersom
    from ..core import Backend

#: PDF-punten per millimeter (1 punt = 1/72 inch, 1 inch = 25,4 mm).
MM = 72.0 / 25.4

SOURCE_PRODUCT = "printapi.nl/drukwerk/hardcover-boeken"
SOURCE_FAQ = "printapi.nl/faq"
SOURCE_SPINE = "printapi.nl/rugdiktes"
SOURCE_PORTAL = "portal.printapi.nl → Producten → Boek Hardcover 21 x 21 cm (alleen na inloggen)"
SOURCE_OWN = "eigen keuze"

#: Wanneer de maten uit de portal zijn overgenomen.
PORTAL_READ_ON = "17-12-2026"

#: De maten van de twee PDF-bestanden zoals ze op de productpagina in de portal staan.
#: Binnenwerk: "Breedte 216,00 mm (incl. bleed)", "Hoogte 216,00 mm (incl. bleed)", "Bleed 3,00 mm".
#: Omslag: "Breedte 478,00 mm + extra rugdikte (incl. bleed)", "Hoogte 254,00 mm (incl. bleed)",
#: "Bleed 19,00 mm" (bij een hardcover is dat de rand die om het karton wordt gevouwen).
PORTAL_DIMENSIONS: dict[str, float] = {
    "page_width_mm": 216.0,
    "page_height_mm": 216.0,
    "cover_base_width_mm": 478.0,
    "cover_height_mm": 254.0,
    "cover_wrap_mm": 19.0,
}

#: Rugdikte van een hardcover per aantal pagina's: (vanaf, tot en met, millimeters).
#: Geverifieerd: de controletabel "Hardcover" op printapi.nl/rugdiktes.
HARDCOVER_SPINE_TABLE: tuple[tuple[int, int, float], ...] = (
    (24, 36, 6.0),
    (38, 50, 7.0),
    (52, 64, 8.0),
    (66, 78, 9.0),
    (80, 92, 10.0),
    (94, 106, 11.0),
    (108, 120, 12.0),
    (122, 134, 13.0),
    (136, 148, 14.0),
    (150, 162, 15.0),
    (164, 176, 16.0),
    (178, 190, 17.0),
    (192, 200, 18.0),
)


@dataclass(frozen=True)
class SpecFact:
    """Eén regel uit de specificatie, voor het overzicht in het Production Lab."""

    label: str
    value: str
    verified: bool
    source: str
    #: Een maat die alleen in de besloten specificatie van de drukker staat en die een mens moet bevestigen.
    needs_confirmation: bool = False

    @property
    def status(self) -> str:
        """Hoe zeker is deze regel: ``own``, ``verified``, ``confirmed`` of ``provisional``."""
        if self.source == SOURCE_OWN:
            return "own"
        if self.needs_confirmation:
            return "confirmed" if self.verified else "provisional"
        return "verified" if self.verified else "provisional"


@dataclass(frozen=True)
class PrintSpec:
    """Alle maten en eisen waaraan de twee PDF-bestanden moeten voldoen."""

    product_id: str = "boek_hc_21x21"
    product_name: str = "Boek Hardcover 21 x 21 cm (Print API)"

    # --- geverifieerd ---------------------------------------------------------------------
    trim_width_mm: float = 210.0  # het boek zelf: 21 x 21 cm
    trim_height_mm: float = 210.0
    min_pages: int = 24
    max_pages: int = 200
    page_step: int = 2  # het aantal pagina's gaat per 2 omhoog
    spine_table: tuple[tuple[int, int, float], ...] = HARDCOVER_SPINE_TABLE
    hinge_mm: float = 10.0  # de kneep: de gleuf tussen rug en voor-/achterplat
    cover_width_tolerance_mm: float = 1.5  # zoveel mag de breedte van de omslag-PDF afwijken
    dpi_min: int = 150  # ondergrens van het advies "150-300 DPI"
    dpi_target: int = 300
    max_file_mb: int = 500
    color_space: str = "sRGB"

    # --- uit de portal: een mens bevestigt ze in het Production Lab ---------------------------
    page_width_mm: float = PORTAL_DIMENSIONS["page_width_mm"]  # binnenwerk: één PDF-pagina, inclusief afloop
    page_height_mm: float = PORTAL_DIMENSIONS["page_height_mm"]
    cover_base_width_mm: float = PORTAL_DIMENSIONS["cover_base_width_mm"]  # omslag bij de dunste rug (24-36 pagina's)
    cover_height_mm: float = PORTAL_DIMENSIONS["cover_height_mm"]
    cover_wrap_mm: float = PORTAL_DIMENSIONS["cover_wrap_mm"]  # de rand die om het karton wordt gevouwen

    # --- eigen keuze -----------------------------------------------------------------------
    safe_margin_mm: float = 12.0  # tekst blijft zo ver van de snijlijn
    gutter_extra_mm: float = 4.0  # extra ruimte aan de rugkant: daar buigt het papier weg
    cover_safe_margin_mm: float = 10.0  # tekst op het omslag: afstand tot rand en kneep

    # --- status ----------------------------------------------------------------------------
    dimensions_confirmed: bool = False
    source_note: str = ""
    version_id: int | None = None  # de vastgelegde versie in de backend, als die er is
    version_no: int | None = None

    # ------------------------------------------------------------ afgeleide maten

    @property
    def bleed_x_mm(self) -> float:
        """Afloop links en rechts van een binnenwerkpagina (wordt afgesneden).

        Aanname: het boek staat midden op de PDF-pagina, dus de afloop is links en rechts gelijk
        (en boven en onder gelijk). Een drukker die de afloop ongelijk verdeelt, past hier niet in.
        """
        return (self.page_width_mm - self.trim_width_mm) / 2

    @property
    def bleed_y_mm(self) -> float:
        """Afloop boven en onder."""
        return (self.page_height_mm - self.trim_height_mm) / 2

    @property
    def has_portal_values(self) -> bool:
        """Zijn de maten van de drukker nog precies de waarden die uit de portal zijn overgenomen?"""
        return all(getattr(self, key) == value for key, value in PORTAL_DIMENSIONS.items())

    @property
    def spread_width_mm(self) -> float:
        """Breedte van een illustratie over twee pagina's: twee bladzijden plus afloop aan de buitenkanten."""
        return 2 * self.trim_width_mm + 2 * self.bleed_x_mm

    def valid_page_count(self, page_count: int) -> bool:
        in_range = self.min_pages <= page_count <= self.max_pages
        return in_range and (page_count - self.min_pages) % self.page_step == 0

    def spine_mm(self, page_count: int) -> float:
        """De rugdikte bij dit aantal pagina's (bij een ongeldig aantal: de dichtstbijzijnde)."""
        for first, last, width in self.spine_table:
            if page_count <= last:
                return width
        return self.spine_table[-1][2]

    def cover_width_mm(self, page_count: int) -> float:
        """Breedte van de omslag-PDF: de basisbreedte plus wat de rug dikker is dan de dunste rug."""
        return self.cover_base_width_mm + (self.spine_mm(page_count) - self.spine_table[0][2])

    # ------------------------------------------------------------------ controle

    def problems(self) -> list[str]:
        """Maten die niet kunnen kloppen. Een lege lijst betekent: de specificatie is bruikbaar."""
        found: list[str] = []
        if self.page_width_mm < self.trim_width_mm or self.page_height_mm < self.trim_height_mm:
            found.append(
                "De PDF-pagina van het binnenwerk is kleiner dan het boek zelf "
                f"({_mm(self.trim_width_mm)} × {_mm(self.trim_height_mm)} mm)."
            )
        elif max(self.bleed_x_mm, self.bleed_y_mm) > 10:
            found.append("De afloop van het binnenwerk is groter dan 10 mm per kant; dat is ongebruikelijk.")
        if self.cover_height_mm < self.trim_height_mm + 2 * self.cover_wrap_mm:
            found.append("Het omslag is te laag voor het boek plus de omgevouwen rand boven en onder.")
        if self.cover_base_width_mm < 2 * (self.trim_width_mm + self.cover_wrap_mm) + self.spine_table[0][2]:
            found.append("Het omslag is te smal voor twee platten, de rug en de omgevouwen randen.")
        if min(self.safe_margin_mm, self.cover_safe_margin_mm) < 3:
            found.append("De veilige marge voor tekst is kleiner dan 3 mm.")
        if self.safe_margin_mm * 2 + self.gutter_extra_mm > self.trim_width_mm / 2:
            found.append("De veilige marges laten te weinig ruimte over voor tekst.")
        return found

    # --------------------------------------------------------------- weergave

    def facts(self) -> list[SpecFact]:
        """De specificatie als leesbaar overzicht: wat is het, klopt het zeker, en waar staat het."""
        confirmed = self.dimensions_confirmed
        if confirmed:
            portal_source = f"bevestigd: {self.source_note}"
        elif self.has_portal_values:
            portal_source = f"{SOURCE_PORTAL}, overgenomen op {PORTAL_READ_ON}; nog door jou te bevestigen"
        else:  # met de hand andere maten ingevuld en nog niet bevestigd: dan niet "uit de portal" noemen
            portal_source = f"ingevuld bij Drukspecificatie, nog niet bevestigd; officieel: {SOURCE_PORTAL}"
        first, last, _ = self.spine_table[0]
        return [
            SpecFact("Product", f"{self.product_name} · code {self.product_id}", True, SOURCE_PRODUCT),
            SpecFact("Formaat van het boek", f"{_mm(self.trim_width_mm)} × {_mm(self.trim_height_mm)} mm", True, SOURCE_PRODUCT),
            SpecFact(
                "Aantal pagina's binnenwerk",
                f"{self.min_pages} t/m {self.max_pages}, in stappen van {self.page_step}",
                True,
                SOURCE_PRODUCT,
            ),
            SpecFact("Aanleveren", "twee losse PDF-bestanden: omslag en binnenwerk", True, SOURCE_FAQ),
            SpecFact("Binnenwerk", "losse pagina's (geen dubbele pagina's naast elkaar)", True, SOURCE_FAQ),
            SpecFact("Snijtekens", "niet zelf plaatsen: dat doet de drukker", True, SOURCE_FAQ),
            SpecFact("Kleur", f"{self.color_space} (RGB)", True, SOURCE_FAQ),
            SpecFact("Resolutie", f"advies {self.dpi_min}–{self.dpi_target} DPI", True, SOURCE_FAQ),
            SpecFact("Bestandsgrootte", f"richtlijn: hooguit {self.max_file_mb} MB", True, SOURCE_FAQ),
            SpecFact("Rugdikte", f"{_mm(self.spine_table[0][2])} mm bij {first}–{last} pagina's, daarna oplopend", True, SOURCE_SPINE),
            SpecFact("Kneep", f"{_mm(self.hinge_mm)} mm aan weerszijden van de rug", True, SOURCE_FAQ),
            SpecFact(
                "Toegestane afwijking omslagbreedte",
                f"{_mm(self.cover_width_tolerance_mm)} mm",
                True,
                SOURCE_SPINE,
            ),
            SpecFact(
                "Binnenwerk: PDF-pagina",
                f"{_mm(self.page_width_mm)} × {_mm(self.page_height_mm)} mm",
                confirmed,
                portal_source,
                needs_confirmation=True,
            ),
            SpecFact(
                "Binnenwerk: afloop",
                f"{_mm(self.bleed_x_mm)} mm links en rechts, {_mm(self.bleed_y_mm)} mm boven en onder "
                "(berekend: de PDF-pagina min het boek, gelijk verdeeld over beide kanten)",
                confirmed,
                portal_source,
                needs_confirmation=True,
            ),
            SpecFact(
                "Omslag: PDF bij de dunste rug",
                f"{_mm(self.cover_base_width_mm)} × {_mm(self.cover_height_mm)} mm",
                confirmed,
                portal_source,
                needs_confirmation=True,
            ),
            SpecFact(
                "Omslag: omgevouwen rand",
                f"{_mm(self.cover_wrap_mm)} mm rondom",
                confirmed,
                portal_source,
                needs_confirmation=True,
            ),
            SpecFact(
                "Veilige zone voor tekst (binnenwerk)",
                f"{_mm(self.safe_margin_mm)} mm vanaf de snijlijn, {_mm(self.safe_margin_mm + self.gutter_extra_mm)} mm aan de rugkant",
                True,
                SOURCE_OWN,
            ),
            SpecFact(
                "Veilige zone voor tekst (omslag)",
                f"{_mm(self.cover_safe_margin_mm)} mm vanaf rand, omvouw en kneep",
                True,
                SOURCE_OWN,
            ),
        ]

    def to_dict(self) -> dict:
        """Alle waarden, voor de verantwoording van een export en voor de vingerafdruk."""
        data = asdict(self)
        data["spine_table"] = [list(row) for row in self.spine_table]
        return data


#: De standaardspecificatie: de geverifieerde waarden plus de maten uit de portal (nog te bevestigen).
DEFAULT_SPEC = PrintSpec()


def with_dimensions(spec: PrintSpec, data: dict, *, confirmed: bool, source_note: str = "") -> PrintSpec:
    """De specificatie met andere maten (sleutels uit ``taxonomy.PRINT_SPEC_FIELDS``)."""
    known = {field.name for field in fields(PrintSpec)}
    values = {key: float(value) for key, value in data.items() if key in PRINT_SPEC_FIELDS and key in known}
    return replace(spec, **values, dimensions_confirmed=bool(confirmed), source_note=source_note)


def load_spec(backend: Backend) -> PrintSpec:
    """De geldende specificatie: de standaard, met daaroverheen wat in de backend is vastgelegd."""
    stored = backend.books.get_print_spec(DEFAULT_SPEC.product_id)
    if stored is None:
        return DEFAULT_SPEC
    # "Bevestigd" geldt alleen voor een volledige set: elke maat van de drukker moet zelf zijn vastgelegd.
    complete = all(key in stored.data for key in PRINT_SPEC_PRINTER_FIELDS)
    spec = with_dimensions(
        DEFAULT_SPEC, stored.data, confirmed=stored.is_confirmed and complete, source_note=stored.source_note
    )
    return replace(spec, version_id=stored.id, version_no=stored.version_no)


def pixels_for(length_mm: float, dpi: float) -> int:
    """Het kleinste hele aantal pixels dat ``length_mm`` vult op ``dpi`` (naar boven afgerond).

    Eén regel voor het advies in de controle, het voorbeeldboek en het verkleinen bij de export: een
    beeld van precies de geadviseerde maat blijft daardoor onaangeroerd. De kleine marge vangt
    rekenruis op (1500,0000000001 telt als 1500).
    """
    return math.ceil(length_mm / 25.4 * dpi - 1e-6)


def _mm(value: float) -> str:
    """Een maat zonder overbodige nullen en met een komma: 216 of 1,5."""
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")
