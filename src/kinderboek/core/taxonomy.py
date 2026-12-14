"""De vaste woordenlijsten van het domein.

Hier staat op één plek *welke soorten dingen* het systeem kent: de onderdelen van de
Story Bible met hun velden, de statussen en de foutcategorieën.

Waarom in code en niet in de database? Dit zijn afspraken over de *betekenis* van data.
Die wil je kunnen lezen, bespreken en via git kunnen terugvinden. Een nieuw veld of een
nieuwe soort toevoegen is een wijziging in dit bestand; het databaseschema hoeft daarvoor
niet te veranderen.

De sleutels (``"character"``, ``"approved"`` …) zijn Engels en veranderen nooit meer:
ze staan in de database. De labels zijn Nederlands en mogen altijd worden aangepast.
"""

from __future__ import annotations

from dataclasses import dataclass

from .errors import ValidationError


# ----------------------------------------------------------------------------
# Onderdelen van de Story Bible
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Field:
    """Eén invulveld van een Story Bible-onderdeel."""

    key: str
    label: str
    type: str = "text"  # "text" | "long" | "number" | "choice"
    help: str = ""
    options: tuple[str, ...] = ()
    group: str = ""


@dataclass(frozen=True)
class EntityKind:
    """Een soort Story Bible-onderdeel, bijvoorbeeld 'personage' of 'locatie'."""

    key: str
    label: str
    label_plural: str
    singleton: bool  # True: precies één per project (bijv. de illustratiestijl)
    intro: str
    fields: tuple[Field, ...]

    def field(self, key: str) -> Field | None:
        return next((field for field in self.fields if field.key == key), None)


PERSONALIZATION = EntityKind(
    key="personalization",
    label="Personalisatie",
    label_plural="Personalisatie",
    singleton=True,
    intro="De gegevens van het kind voor wie het boek wordt gemaakt. Gebruik voorlopig uitsluitend fictieve gegevens.",
    fields=(
        Field("child_first_name", "Voornaam", group="Het kind"),
        Field("child_nickname", "Roepnaam (indien anders)", group="Het kind"),
        Field("child_age", "Leeftijd", type="number", group="Het kind"),
        Field(
            "child_pronouns",
            "Aanspreekvorm in het verhaal",
            type="choice",
            options=("zij / haar", "hij / hem", "hen / hun"),
            group="Het kind",
        ),
        Field("child_birthday", "Verjaardag", help="Bijvoorbeeld: 12 mei", group="Het kind"),
        Field("hair", "Haar (kleur en model)", group="Uiterlijk"),
        Field("eyes", "Oogkleur", group="Uiterlijk"),
        Field("skin_tone", "Huidskleur", group="Uiterlijk"),
        Field(
            "distinguishing_features",
            "Herkenningspunten",
            type="long",
            help="Bril, sproeten, een moedervlek, een beugel …",
            group="Uiterlijk",
        ),
        Field("favourite_color", "Lievelingskleur", group="Voorkeuren"),
        Field("favourite_animal", "Lievelingsdier", group="Voorkeuren"),
        Field("favourite_toy", "Lievelingsknuffel of -speelgoed", group="Voorkeuren"),
        Field("interests", "Hobby's en interesses", type="long", group="Voorkeuren"),
        Field("hometown", "Woonplaats", group="Omgeving"),
        Field(
            "companions",
            "Familie, vrienden en huisdieren in het verhaal",
            type="long",
            help="Eén per regel: naam – relatie – korte omschrijving.",
            group="Omgeving",
        ),
        Field("occasion", "Aanleiding", help="Bijvoorbeeld: zesde verjaardag", group="Het boek"),
        Field("giver", "Gegeven door", group="Het boek"),
        Field("dedication", "Opdracht voorin het boek", type="long", group="Het boek"),
        Field("wishes", "Bijzondere wensen", type="long", group="Het boek"),
    ),
)

STORY = EntityKind(
    key="story",
    label="Verhaal",
    label_plural="Verhaal",
    singleton=True,
    intro="De grote lijn van het verhaal. De tekst per pagina staat bij de scènes.",
    fields=(
        Field("book_title", "Titel van het boek"),
        Field("target_age", "Leeftijdsgroep", help="Bijvoorbeeld: 4–6 jaar"),
        Field("language", "Taal", help="Bijvoorbeeld: Nederlands"),
        Field("theme", "Thema of boodschap"),
        Field("tone", "Toon en sfeer"),
        Field("synopsis", "Samenvatting", type="long"),
        Field("structure", "Opbouw", type="long", help="Begin, midden en einde in een paar zinnen."),
        Field(
            "full_text",
            "Volledige verhaaltekst (concept)",
            type="long",
            help="Werkversie van het hele verhaal. De definitieve tekst per pagina staat bij de scènes.",
        ),
        Field("notes", "Notities", type="long"),
    ),
)

STYLE = EntityKind(
    key="style",
    label="Illustratiestijl",
    label_plural="Illustratiestijl",
    singleton=True,
    intro="De stijlafspraken die voor álle illustraties in dit boek gelden.",
    fields=(
        Field("medium", "Techniek / medium", help="Bijvoorbeeld: zachte aquarel met potloodlijnen"),
        Field("palette", "Kleurenpalet", type="long"),
        Field("linework", "Lijnvoering"),
        Field("lighting", "Licht en sfeer"),
        Field("composition", "Compositie en kadrering", type="long"),
        Field("character_rendering", "Weergave van personages", type="long", help="Proporties, gezichten, mate van detail."),
        Field("format", "Formaat / beeldverhouding", help="Bijvoorbeeld: vierkant 1:1, 21 × 21 cm"),
        Field("avoid", "Vermijden", type="long"),
        Field("notes", "Notities", type="long"),
    ),
)

CHARACTER = EntityKind(
    key="character",
    label="Personage",
    label_plural="Personages",
    singleton=False,
    intro="Iedereen die in het boek voorkomt. Hoe preciezer de beschrijving, hoe beter afwijkingen op te sporen zijn.",
    fields=(
        Field("role", "Rol", type="choice", options=("Hoofdpersoon", "Bijfiguur", "Dier", "Fantasiefiguur")),
        Field("age", "Leeftijd", help="Bijvoorbeeld: 6 jaar, volwassen"),
        Field("build", "Lichaamsbouw en lengte"),
        Field("face", "Gezicht"),
        Field("hair", "Haar"),
        Field("eyes", "Ogen"),
        Field("skin_tone", "Huidskleur of vacht"),
        Field("clothing", "Vaste kleding", type="long", help="Beschrijf precies: kledingstuk, kleur, details."),
        Field("accessories", "Vaste attributen", type="long"),
        Field("distinguishing_features", "Herkenningspunten", type="long"),
        Field("personality", "Karakter en lichaamstaal", type="long"),
        Field("notes", "Notities", type="long"),
    ),
)

LOCATION = EntityKind(
    key="location",
    label="Locatie",
    label_plural="Locaties",
    singleton=False,
    intro="De plekken waar het verhaal zich afspeelt, inclusief meubels en indeling.",
    fields=(
        Field("setting", "Soort", type="choice", options=("Binnen", "Buiten")),
        Field("description", "Beschrijving", type="long"),
        Field(
            "layout",
            "Ruimtelijke indeling",
            type="long",
            help="Waar staan deur, raam en bed? Vanuit welk standpunt kijken we?",
        ),
        Field("furniture", "Meubels en vaste elementen", type="long"),
        Field("colors_materials", "Kleuren en materialen", type="long"),
        Field("lighting", "Licht en tijdstip"),
        Field("notes", "Notities", type="long"),
    ),
)

OBJECT = EntityKind(
    key="object",
    label="Object",
    label_plural="Objecten",
    singleton=False,
    intro="Voorwerpen die vaker terugkomen en er dus steeds hetzelfde uit moeten zien.",
    fields=(
        Field("description", "Beschrijving", type="long"),
        Field("colors_materials", "Kleur en materiaal"),
        Field("size", "Grootte en verhouding", help="Bijvoorbeeld: past in één hand van het kind"),
        Field("distinguishing_features", "Herkenningspunten", type="long"),
        Field("owner_place", "Hoort bij / vaste plek"),
        Field("notes", "Notities", type="long"),
    ),
)

ENTITY_KINDS: dict[str, EntityKind] = {
    kind.key: kind for kind in (PERSONALIZATION, STORY, STYLE, CHARACTER, LOCATION, OBJECT)
}

#: De soorten waarvan er meerdere per project bestaan en die in scènes kunnen voorkomen.
CAST_KINDS: tuple[str, ...] = ("character", "location", "object")


def entity_kind(key: str) -> EntityKind:
    try:
        return ENTITY_KINDS[key]
    except KeyError:
        raise ValidationError(f"Onbekend soort Story Bible-onderdeel: {key!r}.") from None


def normalize_entity_data(kind_key: str, data: dict) -> dict:
    """Maak de ingevulde velden schoon en controleer ze.

    - alleen velden die bij deze soort horen zijn toegestaan;
    - tekst wordt ontdaan van spaties aan begin en eind, lege velden vervallen;
    - getallen moeten getallen zijn, keuzes moeten een bestaande optie zijn.

    Het resultaat heeft een vaste vorm, zodat "is er iets veranderd?" een simpele vergelijking is.
    """
    kind = entity_kind(kind_key)
    unknown = [key for key in data if kind.field(key) is None]
    if unknown:
        raise ValidationError(f"Onbekende velden voor {kind.label.lower()}: {', '.join(sorted(unknown))}.")

    clean: dict = {}
    for field in kind.fields:
        value = data.get(field.key)
        if value is None:
            continue
        if field.type == "number":
            if isinstance(value, bool) or (isinstance(value, str) and not value.strip()):
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                raise ValidationError(f"'{field.label}' moet een getal zijn.") from None
            clean[field.key] = int(number) if number.is_integer() else number
            continue
        text = str(value).strip()
        if not text:
            continue
        if field.type == "choice" and text not in field.options:
            raise ValidationError(f"'{text}' is geen geldige keuze voor '{field.label}'.")
        clean[field.key] = text
    return clean


# ----------------------------------------------------------------------------
# Statussen
# ----------------------------------------------------------------------------

PROJECT_STATUSES: dict[str, str] = {
    "draft": "Concept",
    "in_production": "In productie",
    "in_review": "Ter beoordeling",
    "completed": "Afgerond",
}

#: Promptversies. Alleen 'approved' geldt als goedgekeurde productieconfiguratie;
#: per prompt kan er hooguit één versie goedgekeurd zijn.
PROMPT_STATUSES: dict[str, str] = {
    "experimental": "Experimenteel",
    "approved": "Goedgekeurd voor productie",
    "superseded": "Vervangen",
    "rejected": "Afgekeurd",
}

PROMPT_PURPOSES: dict[str, str] = {
    "illustration": "Scène-illustratie",
    "character_sheet": "Referentieblad (personage, locatie of object)",
    "style": "Stijl",
    "story_text": "Verhaaltekst",
    "other": "Overig",
}

IMAGE_KINDS: dict[str, str] = {
    "reference": "Referentie",
    "generated": "Gegenereerd",
}

#: Gegenereerde afbeeldingen. Per scène kan er hooguit één 'selected' zijn.
#: 'rejected' beelden blijven bewaard: mislukte generaties zijn leermateriaal.
IMAGE_STATUSES: dict[str, str] = {
    "candidate": "Kandidaat",
    "selected": "Gekozen voor het boek",
    "rejected": "Afgekeurd",
}

REVIEW_VERDICTS: dict[str, str] = {
    "approved": "Goedgekeurd",
    "needs_changes": "Aanpassen",
    "rejected": "Afgekeurd",
}

ISSUE_SEVERITIES: dict[str, str] = {
    "low": "Klein",
    "medium": "Middel",
    "high": "Ernstig",
}

#: Afhandeling van een geconstateerde fout. 'wont_fix' = bewust zo gelaten; 'withdrawn' = de
#: melding bleek achteraf onterecht. Dat onderscheid is nodig om straks eerlijk te kunnen
#: meten wat een automatische controle heeft gemist.
ISSUE_STATUSES: dict[str, str] = {
    "open": "Open",
    "resolved": "Opgelost",
    "wont_fix": "Geaccepteerd",
    "withdrawn": "Ingetrokken",
}

# ----------------------------------------------------------------------------
# Kwaliteitscategorieën
# ----------------------------------------------------------------------------

#: De categorieën waarop we illustraties beoordelen. Dezelfde sleutels worden gebruikt voor
#: de scores in een beoordeling én voor geconstateerde fouten. De latere automatische
#: vergelijkende analyse gaat exact deze indeling gebruiken, zodat menselijke en
#: automatische bevindingen straks naast elkaar gelegd kunnen worden.
QC_CATEGORIES: dict[str, str] = {
    "character": "Personages",
    "clothing": "Kleding",
    "furniture": "Meubels",
    "spatial_layout": "Ruimtelijke indeling",
    "recurring_object": "Terugkerende objecten",
    "style": "Illustratiestijl",
    "story_fidelity": "Verhaalgetrouwheid",
}

#: Foutcategorieën = de kwaliteitscategorieën plus twee die alleen voor fouten zinvol zijn.
ISSUE_CATEGORIES: dict[str, str] = {
    **QC_CATEGORIES,
    "artifact": "Technische fout / AI-artefact",
    "other": "Overig",
}

#: Wie een fout heeft gevonden. Nu altijd een mens; de automatische controle komt later.
ISSUE_DETECTORS: dict[str, str] = {
    "human": "Mens",
    "automatic": "Automatische controle",
}

SCORE_MIN = 1
SCORE_MAX = 5

# ----------------------------------------------------------------------------
# Opmaak van het boek
# ----------------------------------------------------------------------------

#: Indeling van één scène in het boek. Wat een indeling precies doet (aantal pagina's,
#: plaats van beeld en tekst) staat in ``kinderboek.engine.layout``.
LAYOUT_TEMPLATES: dict[str, str] = {
    "spread": "Twee pagina's, tekst in het beeld",
    "image_left": "Illustratie links, tekst rechts",
    "image_right": "Tekst links, illustratie rechts",
    "page": "Eén pagina, tekst in het beeld",
}

#: Op welke pagina van een dubbele pagina de tekst staat (alleen bij "spread").
LAYOUT_TEXT_PAGES: dict[str, str] = {
    "left": "Linkerpagina",
    "right": "Rechterpagina",
}

#: Waar de tekst in het beeld staat (bij "spread" en "page", en voor de titel op het omslag).
LAYOUT_TEXT_PLACES: dict[str, str] = {
    "top": "Boven",
    "bottom": "Onder",
}

#: Hoe tekst in een beeld leesbaar blijft. Er wordt nooit iets in de illustratie zelf gebakken.
LAYOUT_TEXT_STYLES: dict[str, str] = {
    "panel": "Licht vlak, donkere tekst",
    "dark": "Donkere tekst op het beeld",
    "light": "Witte tekst op het beeld",
}

COVER_LAYOUTS: dict[str, str] = {
    "front": "Illustratie op de voorkant, effen achterkant",
    "wrap": "Eén illustratie over voor- en achterkant",
}

#: Lettergrootte van de verhaaltekst in punten. Eén grootte voor het hele boek.
LAYOUT_FONT_SIZES: tuple[int, ...] = (14, 16, 18, 20)

#: De opmaak van een scène waarvoor nog niets is gekozen.
DEFAULT_SCENE_LAYOUT: dict[str, str] = {
    "template": "spread",
    "text_page": "right",
    "text_place": "bottom",
    "text_style": "panel",
}

#: De opmaak van een boek waarvoor nog niets is opgeslagen. Lege teksten betekenen:
#: neem de titel en de opdracht over uit de Story Bible.
DEFAULT_BOOK_LAYOUT: dict = {
    "page_count": 24,
    "font_size": 16,
    "title": "",
    "subtitle": "",
    "dedication": "",
    "closing_text": "",
    "back_text": "",
    "cover": {
        "image_id": None,
        "layout": "front",
        "color": "#22304A",
        "title_place": "top",
        "title_style": "light",
    },
    "scenes": {},
}

#: De maten uit de aanleverspecificatie van de drukker die per product vastgelegd kunnen worden
#: (alles in millimeters). De betekenis en de standaardwaarden staan in ``kinderboek.engine.printspec``.
PRINT_SPEC_FIELDS: dict[str, str] = {
    "page_width_mm": "Binnenwerk: breedte van één PDF-pagina",
    "page_height_mm": "Binnenwerk: hoogte van één PDF-pagina",
    "cover_base_width_mm": "Omslag: breedte van de PDF bij de dunste rug",
    "cover_height_mm": "Omslag: hoogte van de PDF",
    "cover_wrap_mm": "Omslag: rand die wordt omgevouwen (afloop)",
    "safe_margin_mm": "Binnenwerk: veilige marge voor tekst vanaf de snijlijn",
    "cover_safe_margin_mm": "Omslag: veilige marge voor tekst",
}

#: De maten die de drukker bepaalt. Bevestigen kan alleen als ze er alle vijf bij staan: anders zou
#: iemand "bevestigd" kunnen zetten op maten die niemand heeft overgenomen. De andere twee velden
#: zijn onze eigen veiligheidsmarges.
PRINT_SPEC_PRINTER_FIELDS: tuple[str, ...] = (
    "page_width_mm",
    "page_height_mm",
    "cover_base_width_mm",
    "cover_height_mm",
    "cover_wrap_mm",
)

#: Ruime bovengrens voor één maat van een drukproduct, om tikfouten (2180 in plaats van 218) te weigeren.
MAX_PRINT_SPEC_MM = 2000.0

# ----------------------------------------------------------------------------
# Logboek
# ----------------------------------------------------------------------------

#: Leesbare omschrijving per soort gebeurtenis in het logboek (tabel ``events``).
EVENT_LABELS: dict[str, str] = {
    "project.created": "Project aangemaakt",
    "project.updated": "Projectgegevens gewijzigd",
    "project.archived": "Project gearchiveerd",
    "project.unarchived": "Project teruggezet",
    "entity.created": "Story Bible-onderdeel toegevoegd",
    "entity.version_added": "Story Bible-onderdeel gewijzigd",
    "entity.restored": "Oude versie hersteld",
    "entity.archived": "Story Bible-onderdeel gearchiveerd",
    "entity.unarchived": "Story Bible-onderdeel teruggezet",
    "scene.created": "Scène toegevoegd",
    "scene.version_added": "Scène gewijzigd",
    "scene.restored": "Oude scèneversie hersteld",
    "scene.reordered": "Volgorde van scènes gewijzigd",
    "scene.archived": "Scène gearchiveerd",
    "scene.unarchived": "Scène teruggezet",
    "prompt.created": "Prompt aangemaakt",
    "prompt.updated": "Promptgegevens gewijzigd",
    "prompt.version_added": "Promptversie toegevoegd",
    "prompt_version.status_changed": "Status van promptversie gewijzigd",
    "prompt.archived": "Prompt gearchiveerd",
    "prompt.unarchived": "Prompt teruggezet",
    "image.imported": "Afbeelding geïmporteerd",
    "image.updated": "Gegevens van afbeelding gewijzigd",
    "image.status_changed": "Status van afbeelding gewijzigd",
    "image.archived": "Afbeelding gearchiveerd",
    "image.unarchived": "Afbeelding teruggezet",
    "review.added": "Beoordeling vastgelegd",
    "issue.added": "Fout vastgelegd",
    "issue.status_changed": "Afhandeling van fout gewijzigd",
    "snapshot.created": "Snapshot van de Story Bible gemaakt",
    "book.layout_saved": "Opmaak van het boek opgeslagen",
    "book.exported": "Drukklare PDF's geëxporteerd",
    "print_spec.saved": "Drukspecificatie vastgelegd",
}


def require_choice(value: str, choices: dict[str, str], what: str) -> str:
    """Controleer dat ``value`` een geldige sleutel is uit een van de woordenlijsten hierboven."""
    if value not in choices:
        raise ValidationError(f"Ongeldige waarde voor {what}: {value!r}.")
    return value
