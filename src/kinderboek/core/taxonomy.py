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

import math
import numbers
import re
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Any

from .errors import ValidationError

# ----------------------------------------------------------------------------
# Onderdelen van de Story Bible
# ----------------------------------------------------------------------------

#: De soorten invulvelden. De soort bepaalt welke waarden geldig zijn én hoe het Lab het veld
#: toont. Elk veld noemt zijn soort zelf; er is geen stille standaard.
#:
#: Wat de kern aanneemt (``normalize_entity_data``):
#:
#: - ``text`` en ``long``: alleen tekst. Een getal, ja/nee-waarde of lijst wordt geweigerd, niet
#:   stilletjes omgezet in tekst.
#: - ``integer``: alleen een echt geheel getal (``5``; ``5.0`` of hetzelfde getal in een ander
#:   getaltype, zoals ``Decimal("5")``, telt als 5). Tekst wordt geweigerd, ook als het een getal
#:   lijkt (``"5"``). Een ja/nee-waarde (``True``), een getal met cijfers achter de komma en een
#:   getal buiten de grenzen van het veld worden geweigerd.
#: - ``choice``: alleen een van de opties van het veld.
#:
#: Leeg (``None`` of alleen spaties) betekent bij elke soort: niet ingevuld. Het veld vervalt dan.
#:
#: Getypte getallen: een formulier krijgt tekst binnen, ook in een getalveld. Het formulier zet die
#: tekst om met ``number_from_form`` en geeft het resultaat ongewijzigd door; de kern beslist en meldt
#: wat er mis is. Zo wordt "5" het getal 5, wordt "3,5" geweigerd (geen heel getal) en "250" ook
#: (buiten de grenzen). Het Lab gebruikt daarom een gewoon tekstveld: een getalveld van de browser
#: maakt van "3,5" stilletjes 35 of 3 en daarmee een ander getal dan er stond.
FIELD_TYPES: dict[str, str] = {
    "text": "Korte tekst",
    "long": "Lange tekst",
    "integer": "Geheel getal",
    "choice": "Keuze uit een vaste lijst",
}

#: Geldige leeftijd van het kind, in hele jaren. Dit is een harde grens voor geldige invoer (een
#: leeftijd van 0 of 250 is een tikfout), géén uitspraak over de leeftijden waarvoor het product
#: geschikt is: die keuze hoort bij het product zelf en komt later.
CHILD_AGE_MIN = 1
CHILD_AGE_MAX = 12


@dataclass(frozen=True)
class Field:
    """Eén invulveld van een Story Bible-onderdeel."""

    key: str
    label: str
    type: str  # een sleutel uit FIELD_TYPES; altijd expliciet opgegeven
    help: str = ""
    options: tuple[str, ...] = ()  # alleen bij "choice"
    group: str = ""
    minimum: int | None = None  # alleen bij "integer": de kleinste geldige waarde
    maximum: int | None = None  # alleen bij "integer": de grootste geldige waarde
    unit: str = ""  # alleen bij "integer": de eenheid in meldingen, bijvoorbeeld "jaar"

    def __post_init__(self) -> None:
        # Dit bewaakt de woordenlijst zelf (een programmeerfout), niet de invoer van een gebruiker.
        if self.type not in FIELD_TYPES:
            raise ValueError(f"Veld {self.key!r}: onbekende soort {self.type!r}.")
        if (self.type == "choice") != bool(self.options):
            raise ValueError(f"Veld {self.key!r}: alleen een keuzeveld heeft opties, en een keuzeveld heeft ze altijd.")
        if self.type == "integer" and (self.minimum is None or self.maximum is None or self.minimum > self.maximum):
            # Altijd grenzen: zo wordt elk getal eerst daaraan getoetst en wordt een absurd groot getal
            # nooit uitgeschreven of opgeslagen.
            raise ValueError(f"Veld {self.key!r}: een getalveld heeft altijd een kleinste en een grootste waarde.")
        if self.type != "integer" and (self.minimum is not None or self.maximum is not None or self.unit):
            raise ValueError(f"Veld {self.key!r}: grenzen en een eenheid horen alleen bij een getalveld.")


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
        Field("child_first_name", "Voornaam", type="text", group="Het kind"),
        Field("child_nickname", "Roepnaam (indien anders)", type="text", group="Het kind"),
        Field(
            "child_age",
            "Leeftijd",
            type="integer",
            help=f"In hele jaren, van {CHILD_AGE_MIN} tot en met {CHILD_AGE_MAX}.",
            group="Het kind",
            minimum=CHILD_AGE_MIN,
            maximum=CHILD_AGE_MAX,
            unit="jaar",
        ),
        Field(
            "child_pronouns",
            "Aanspreekvorm in het verhaal",
            type="choice",
            options=("zij / haar", "hij / hem", "hen / hun"),
            group="Het kind",
        ),
        Field("child_birthday", "Verjaardag", type="text", help="Bijvoorbeeld: 12 mei", group="Het kind"),
        Field("hair", "Haar (kleur en model)", type="text", group="Uiterlijk"),
        Field("eyes", "Oogkleur", type="text", group="Uiterlijk"),
        Field("skin_tone", "Huidskleur", type="text", group="Uiterlijk"),
        Field(
            "distinguishing_features",
            "Herkenningspunten",
            type="long",
            help="Bril, sproeten, een moedervlek, een beugel …",
            group="Uiterlijk",
        ),
        Field("favourite_color", "Lievelingskleur", type="text", group="Voorkeuren"),
        Field("favourite_animal", "Lievelingsdier", type="text", group="Voorkeuren"),
        Field("favourite_toy", "Lievelingsknuffel of -speelgoed", type="text", group="Voorkeuren"),
        Field("interests", "Hobby's en interesses", type="long", group="Voorkeuren"),
        Field("hometown", "Woonplaats", type="text", group="Omgeving"),
        Field(
            "companions",
            "Familie, vrienden en huisdieren in het verhaal",
            type="long",
            help="Eén per regel: naam – relatie – korte omschrijving.",
            group="Omgeving",
        ),
        Field("occasion", "Aanleiding", type="text", help="Bijvoorbeeld: zesde verjaardag", group="Het boek"),
        Field("giver", "Gegeven door", type="text", group="Het boek"),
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
        Field("book_title", "Titel van het boek", type="text"),
        Field("target_age", "Leeftijdsgroep", type="text", help="Bijvoorbeeld: 4–6 jaar"),
        Field("language", "Taal", type="text", help="Bijvoorbeeld: Nederlands"),
        Field("theme", "Thema of boodschap", type="text"),
        Field("tone", "Toon en sfeer", type="text"),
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
        Field("medium", "Techniek / medium", type="text", help="Bijvoorbeeld: zachte aquarel met potloodlijnen"),
        Field("palette", "Kleurenpalet", type="long"),
        Field("linework", "Lijnvoering", type="text"),
        Field("lighting", "Licht en sfeer", type="text"),
        Field("composition", "Compositie en kadrering", type="long"),
        Field("character_rendering", "Weergave van personages", type="long", help="Proporties, gezichten, mate van detail."),
        Field("format", "Formaat / beeldverhouding", type="text", help="Bijvoorbeeld: vierkant 1:1, 21 × 21 cm"),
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
        Field("age", "Leeftijd", type="text", help="Bijvoorbeeld: 6 jaar, volwassen"),
        Field("build", "Lichaamsbouw en lengte", type="text"),
        Field("face", "Gezicht", type="text"),
        Field("hair", "Haar", type="text"),
        Field("eyes", "Ogen", type="text"),
        Field("skin_tone", "Huidskleur of vacht", type="text"),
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
        Field("lighting", "Licht en tijdstip", type="text"),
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
        Field("colors_materials", "Kleur en materiaal", type="text"),
        Field("size", "Grootte en verhouding", type="text", help="Bijvoorbeeld: past in één hand van het kind"),
        Field("distinguishing_features", "Herkenningspunten", type="long"),
        Field("owner_place", "Hoort bij / vaste plek", type="text"),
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
    """Maak de ingevulde velden schoon en controleer ze streng (zie ``FIELD_TYPES``).

    - alleen velden die bij deze soort horen zijn toegestaan;
    - tekst wordt ontdaan van spaties aan begin en eind, lege velden vervallen;
    - elke waarde moet bij de soort van het veld passen. Wat niet past, wordt geweigerd met een
      ``ValidationError``; er wordt nooit iets stilletjes weggelaten of omgezet.

    Het resultaat heeft een vaste vorm, zodat "is er iets veranderd?" een simpele vergelijking is.
    """
    kind = entity_kind(kind_key)
    if not isinstance(data, dict):
        raise ValidationError(f"De gegevens van '{kind.label}' moeten uit velden met een waarde bestaan.")
    unknown = [str(key) for key in data if not isinstance(key, str) or kind.field(key) is None]
    if unknown:
        raise ValidationError(f"Onbekende velden voor {kind.label.lower()}: {', '.join(sorted(unknown))}.")

    clean: dict = {}
    for field in kind.fields:
        value = clean_field_value(field, data.get(field.key))
        if value is not None:
            clean[field.key] = value
    return clean


def clean_field_value(field: Field, value: Any) -> str | int | None:
    """Controleer één ingevulde waarde. Geeft ``None`` terug als het veld niet is ingevuld."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if field.type == "integer":
        return _clean_integer(field, value)
    if not isinstance(value, str):
        raise ValidationError(f"'{field.label}' moet tekst zijn, geen {_kind_of_value(value)}.")
    text = value.strip()
    if field.type == "choice" and text not in field.options:
        raise ValidationError(f"'{text}' is geen geldige keuze voor '{field.label}'.")
    return text


#: Getallen vanaf deze grootte noemen we niet in een melding: zo'n getal is altijd een vergissing en
#: kan honderden cijfers lang zijn.
_SHOWN_LIMIT = 10**9


def _clean_integer(field: Field, value: Any) -> int:
    expected = f"'{field.label}' moet een getal zijn"
    if isinstance(value, bool):  # in Python is True ook een getal (1); hier is het een vergissing
        raise ValidationError(f"{expected}, geen ja/nee-waarde.")
    if isinstance(value, str):
        raise ValidationError(f"{expected} (bijvoorbeeld 5), geen tekst: “{value.strip()}”.")
    # Alles hieronder rekent zonder het getal uit te schrijven: Decimal("1E+99999999") omzetten naar
    # een int zou minutenlang duren. Pas als het getal binnen de grenzen ligt, wordt het een int.
    if isinstance(value, float | Decimal):
        if not (value.is_finite() if isinstance(value, Decimal) else math.isfinite(value)):
            raise ValidationError(f"{expected}.")
        whole = value == value.to_integral_value() if isinstance(value, Decimal) else value.is_integer()
    elif isinstance(value, numbers.Integral):
        whole = True
    elif isinstance(value, numbers.Rational):
        # Bijvoorbeeld een breuk (Fraction): hetzelfde soort getal in een ander type. Alleen een heel
        # getal telt.
        whole = value.denominator == 1
    else:
        raise ValidationError(f"{expected}, geen {_kind_of_value(value)}.")
    if not whole:
        raise ValidationError(_not_whole(field, value))
    if not field.minimum <= value <= field.maximum:  # elk getalveld heeft grenzen (zie Field)
        shown = int(value) if -_SHOWN_LIMIT < value < _SHOWN_LIMIT else "zo'n groot getal"
        unit = f" {field.unit}" if field.unit else ""
        raise ValidationError(
            f"'{field.label}' moet tussen {field.minimum} en {field.maximum}{unit} liggen; {shown} kan niet."
        )
    return int(value)


#: Een getal dat langer is dan dit, noemen we niet in een melding.
_SHOWN_CHARACTERS = 40

#: Een teller of noemer van meer bits heeft minstens 49 cijfers (2**160 heeft er 49): zo'n breuk is
#: altijd langer dan een melding toont (``_SHOWN_CHARACTERS``).
_SHOWN_BITS = 4 * _SHOWN_CHARACTERS


def _not_whole(field: Field, value: float | Decimal | numbers.Rational) -> str:
    message = f"'{field.label}' moet een heel getal zijn, zonder cijfers achter de komma"
    shown = _dutch_number(value) if -_SHOWN_LIMIT < value < _SHOWN_LIMIT else ""
    if not shown or len(shown) > _SHOWN_CHARACTERS:
        return f"{message}."
    return f"{message} (niet {shown})."


def _dutch_number(value: float | Decimal | numbers.Rational) -> str:
    """Een getal met een komma, zoals in het Nederlands, zonder cijfers weg te laten.

    Dus 12,000000000000002 en niet 12: een melding moet het getal tonen dat werkelijk is geweigerd.
    """
    if isinstance(value, Decimal):
        text = str(value)
    elif isinstance(value, float):
        text = repr(value)  # de kortste schrijfwijze die precies dit getal is
    elif Fraction(float(value)) == value:
        text = repr(float(value))  # een breuk die precies een kommagetal is, zoals 7/2 = 3,5
    elif max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > _SHOWN_BITS:
        # Regressie (bevinding N1): Python weigert een int van meer dan 4300 cijfers als tekst te schrijven
        # (ValueError) en zo'n getal noemt de melding toch niet (``_SHOWN_CHARACTERS``). De lengte in bits
        # zegt dat zonder het getal uit te schrijven.
        return ""
    else:
        return f"{value.numerator}/{value.denominator}"  # zoals 1/3: als kommagetal gaan er cijfers verloren
    return text.replace(".", ",")


#: Wat een formulier als getal leest (zie ``number_from_form``): alleen de cijfers 0-9, eventueel met
#: een min- of plusteken ervoor, en hooguit één komma of punt met daarna nog cijfers.
_TYPED_NUMBER = re.compile(r"([+-]?)([0-9]+)(?:([,.])([0-9]+))?")

#: Een geheel getal met meer cijfers wordt een Decimal: ``int()`` weigert getallen van duizenden
#: cijfers, en het veld weigert zo'n getal toch (buiten de grenzen).
_TYPED_INT_DIGITS = 18


def number_from_form(text: Any) -> int | Decimal | str | None:
    """Lees wat iemand in een formulier in een getalveld heeft getypt, zonder iets te raden.

    Alleen voor formulieren: de kern zelf neemt geen tekst aan als getal (zie ``FIELD_TYPES``). Het
    resultaat gaat ongewijzigd naar de service; het veld (``clean_field_value``) beslist wat geldig is.

    - leeg of alleen spaties: niet ingevuld (``None``);
    - alleen cijfers, eventueel met een min- of plusteken ervoor (``"5"``, ``" 6 "``, ``"-3"``): dat
      gehele getal. Of het binnen de grenzen ligt, beslist het veld (``"0"`` en ``"250"`` kunnen niet);
    - cijfers met één komma of één punt en daarna cijfers (``"3,5"``, ``"3.5"``, ``"5,0"``): precies
      dat getal, als ``Decimal``. Het veld weigert 3,5 (geen heel getal); 5,0 is gewoon 5;
    - al het andere blijft de getypte tekst (``"vijf"``, ``"5 jaar"``, ``"1.000,5"``), zodat het veld die
      weigert met zijn eigen melding. Ook ``"1.000"`` en ``"1,000"`` blijven tekst: dat kan duizend of
      één betekenen, en raden doen we niet.

    Er verdwijnt dus nooit een cijfer of een komma: "1,0" wordt geen 10 en "3,9" geen 3.
    Wat geen tekst is (al een getal, of ``None``), komt ongewijzigd terug.
    """
    if not isinstance(text, str):
        return text
    clean = text.strip()
    if not clean:
        return None
    match = _TYPED_NUMBER.fullmatch(clean)
    if match is None:
        return clean
    sign, whole, separator, fraction = match.groups()
    if separator is None:
        return int(clean) if len(whole) <= _TYPED_INT_DIGITS else Decimal(clean)
    if len(fraction) == 3:
        return clean  # "1.000": duizend of één? Dat raden we niet.
    return Decimal(f"{sign}{whole}.{fraction}")


def _kind_of_value(value: Any) -> str:
    """Hoe een waarde in een melding heet ("een lijst", "een getal" …)."""
    if isinstance(value, bool):
        return "ja/nee-waarde"
    if isinstance(value, int | float):
        if isinstance(value, int) and not -_SHOWN_LIMIT < value < _SHOWN_LIMIT:
            return "getal"  # een int van duizenden cijfers kan Python niet eens als tekst tonen
        return f"getal ({_dutch_number(value) if isinstance(value, float) else value})"
    if isinstance(value, list | tuple | set | frozenset):
        return "lijst"
    if isinstance(value, dict):
        return "verzameling velden"
    return f"waarde van het soort {type(value).__name__}"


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

#: Het oordeel dat een afgekeurd beeld weer vrijgeeft (zie ``IMAGE_STATUS_TRANSITIONS``).
POSITIVE_REVIEW_VERDICTS: frozenset[str] = frozenset({"approved"})

# ----------------------------------------------------------------------------
# Statusovergangen
# ----------------------------------------------------------------------------
#
# Per status: naar welke statussen het daarna mag. De services weigeren elke andere overgang met
# een Nederlandse uitleg; de database weigert ze ook (migratie 0004). Wie hier een overgang
# toevoegt of weghaalt, past die triggers aan in een nieuwe migratie.

#: Een boekproject. Terug van "ter beoordeling" naar "in productie" is herzien. Een afgerond
#: project gaat alleen terug naar productie via heropenen, met een vastgelegde reden
#: (``PROJECT_REOPEN``; ``ProjectService.reopen``).
PROJECT_STATUS_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("in_production",),
    "in_production": ("in_review",),
    "in_review": ("completed", "in_production"),
    "completed": ("in_production",),
}

#: De overgang die alleen via heropenen mag: (van, naar).
PROJECT_REOPEN: tuple[str, str] = ("completed", "in_production")

#: In deze statussen is de inhoud van een project alleen-lezen: Story Bible, scènes, prompts,
#: beelden (ook welk beeld gekozen is) en de opmaak. Voor een gearchiveerd project geldt hetzelfde.
#: Beoordelen, fouten afhandelen, snapshots, exports teruglezen en back-ups blijven mogelijk.
LOCKED_PROJECT_STATUSES: frozenset[str] = frozenset({"completed"})

#: Een promptversie. Afgekeurd en vervangen zijn eindstatussen. "Vervangen" kies je niet zelf: een
#: goedgekeurde versie wordt vervangen doordat je een andere versie van dezelfde prompt goedkeurt.
#: Wil je een oude versie terug, maak er dan een nieuwe versie van en keur die goed.
PROMPT_STATUS_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "experimental": ("approved", "rejected"),
    "approved": ("superseded",),
    "superseded": (),
    "rejected": (),
}

#: Statussen die alleen volgen uit een andere handeling en dus niet direct te kiezen zijn.
PROMPT_AUTOMATIC_STATUSES: frozenset[str] = frozenset({"superseded"})

#: Een gegenereerd beeld. Een afgekeurd beeld komt alleen terug (kandidaat of gekozen) als het ná het
#: afkeuren opnieuw is beoordeeld en de laatste beoordeling positief is (``POSITIVE_REVIEW_VERDICTS``).
IMAGE_STATUS_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "candidate": ("selected", "rejected"),
    "selected": ("candidate", "rejected"),
    "rejected": ("candidate", "selected"),
}

#: Vanuit deze statussen is een nieuwe, positieve beoordeling nodig om verder te mogen.
IMAGE_STATUSES_NEEDING_NEW_REVIEW: frozenset[str] = frozenset({"rejected"})


def next_statuses(transitions: dict[str, tuple[str, ...]], current: str | None) -> tuple[str, ...]:
    """De statussen die volgens de tabel ná ``current`` mogen (zonder de extra voorwaarden)."""
    return transitions.get(current or "", ())


def transition_problem(
    transitions: dict[str, tuple[str, ...]],
    labels: dict[str, str],
    current: str,
    new: str,
    what: str,
) -> str:
    """Leeg als de tabel de overgang toestaat, anders een uitleg in gewone taal.

    ``what`` is het onderwerp van de zin, bijvoorbeeld "Een project".
    """
    allowed = next_statuses(transitions, current)
    if new in allowed:
        return ""
    old_label, new_label = labels.get(current, current), labels.get(new, new)
    if not allowed:
        return f"{what} met de status '{old_label}' verandert niet meer van status."
    options = ", ".join(f"'{labels.get(status, status)}'" for status in allowed)
    return f"{what} kan niet van '{old_label}' naar '{new_label}'. Vanaf '{old_label}' kan alleen: {options}."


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

#: De boekvormen. ``free``: alles wat er vóór Standaard V2 was, ook de Master; elke scène kiest een indeling.
#: ``v2``: de vaste vorm van Standaard V2 (deel 2), altijd 24 pagina's met vaste maten. Een opmaak die geen
#: boekvorm noemt, is van vóór de keuze en dus ``free``.
BOOK_FORMATS: dict[str, str] = {
    "free": "Vrij",
    "v2": "Standaard V2",
}

#: Indeling van één scène in het boek. Wat een indeling precies doet (aantal pagina's,
#: plaats van beeld en tekst) staat in ``kinderboek.engine.layout``.
LAYOUT_TEMPLATES: dict[str, str] = {
    "spread": "Twee pagina's, tekst in het beeld",
    "image_left": "Illustratie links, tekst rechts",
    "image_right": "Tekst links, illustratie rechts",
    "page": "Eén pagina, tekst in het beeld",
    "master_spread": "Master: één beeld over twee pagina's, tekst in de ivoren zone",
    "v2_spread": "Standaard V2: één plaat over twee pagina's, tekst links",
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
LAYOUT_FONT_SIZES: tuple[int, ...] = (14, 16, 18, 19, 20, 21, 22)

#: De lettertypefamilies waarin een boek gezet kan worden. De bestanden en hun licenties staan bij
#: ``kinderboek.engine.fonts``.
LAYOUT_FONT_FAMILIES: dict[str, str] = {
    "andika": "Andika (schreefloos, zoals de eerste boeken)",
    "eb_garamond": "EB Garamond (klassieke schreefletter, de Master)",
    "liberation_serif": "Liberation Serif (de letter van Standaard V2)",
}

#: Hoe de tekst wordt uitgelijnd.
LAYOUT_TEXT_ALIGNS: dict[str, str] = {
    "center": "Gecentreerd",
    "left": "Links uitgelijnd, rechts vrij",
}

#: De regelafstand als veelvoud van de lettergrootte: wat de opmaak aanneemt.
LINE_SPACING_MIN = 1.0
LINE_SPACING_MAX = 2.0

#: De vier kanten van een tekstvak, in procenten van de afgewerkte dubbele pagina (twee bladzijden
#: naast elkaar, zonder afloop): links en rechts gemeten vanaf de linkerrand, boven en onder vanaf
#: de bovenrand. De vouw ligt op 50%.
TEXT_ZONE_SIDES: dict[str, str] = {
    "left": "Links",
    "right": "Rechts",
    "top": "Boven",
    "bottom": "Onder",
}
#: Een tekstvak is minstens zo breed en zo hoog (in procenten).
TEXT_ZONE_MIN_SIZE = 10.0

# --- De Master (Master Production Standard) -----------------------------------------------------
# Voorlopige werkstandaard van de eigenaar; alles hieronder is omkeerbaar. Waar de Master een
# aanbeveling geeft in plaats van een regel, waarschuwt de controle (``engine.checks``) alleen.

#: De indeling van de Master: één illustratie (2:1) over twee pagina's, met de tekst in de ivoren
#: zone die in de illustratie is geschilderd.
MASTER_TEMPLATE = "master_spread"

#: Het tekstvak van de Master. Links en rechts komen uit de standaard (tekstkader 6-32% van de
#: breedte). Boven en onder zijn een eigen keuze: dezelfde marge als links (25,2 mm bij 21 × 21 cm),
#: zodat het tekstblok midden op de pagina staat.
MASTER_TEXT_ZONE: dict[str, float] = {"left": 6.0, "right": 32.0, "top": 12.0, "bottom": 88.0}

#: Tot hier loopt de rustige ivoren zone van de Master (0-38% van de breedte); daarna begint de
#: geschilderde overgang naar de illustratie.
MASTER_QUIET_ZONE_RIGHT = 38.0

#: De lettergroottes die de Master toelaat (18-22 pt, proefbasis 20 pt) en de aanbevolen regelafstand.
MASTER_FONT_SIZES: tuple[int, ...] = (18, 19, 20, 21, 22)
MASTER_LINE_SPACING: tuple[float, float] = (1.3, 1.5)

#: De typografie van de Master: EB Garamond, 20 pt, donker chocoladebruin, links uitgelijnd.
MASTER_TYPOGRAPHY: dict = {
    "font_family": "eb_garamond",
    "font_size": 20,
    "text_color": "#503C2C",
    "text_align": "left",
    "line_spacing": 1.4,
}

# --- Standaard V2 (docs/STANDAARD-V2.md, deel 2) -------------------------------------------------
# De vaste vorm van een V2-boek. Deze maten liggen vast: een V2-boek met een andere letter, maat, kleur,
# regelafstand of een ander tekstvak wordt geweigerd (``core.books.normalize_layout``).

#: De indeling van een scène in een V2-boek: één plaat van 2:1 over twee pagina's, met links de tekst in de
#: lege zone van de plaat. De enige indeling van een V2-boek, en alleen daar.
V2_TEMPLATE = "v2_spread"

#: Het crème papier van de platen; elke pagina van het binnenwerk heeft deze kleur, tot en met de afloop.
V2_PAPER_COLOR = "#FDEBD4"
V2_TEXT_COLOR = "#452E1E"
V2_FONT_FAMILY = "liberation_serif"

#: De drie lettergroottes in punten: gewone tekst, harde woorden (en de eerste zin van het boek), fluisterwoorden.
V2_FONT_SIZES: dict[str, float] = {"normal": 21.4, "loud": 30.0, "whisper": 19.0}

#: Een regel is zoveel keer de grootste letter op die regel hoog.
V2_LINE_SPACING = 1.22

#: Extra ruimte tussen twee alinea's, in millimeters bij een boek van 21 × 21 cm.
V2_PARAGRAPH_GAP_MM = 7.5

#: Het tekstvak: 28 tot 120 mm van links en 22,5 tot 187,5 mm van boven bij een boek van 21 × 21 cm (dus 92 × 165
#: mm), hier als procenten van de dubbele pagina, zodat een andere maat meeschaalt. Bewust niet afgerond: de
#: meting vooraf (``engine.measure_story``) en de pagina in het boek gebruiken precies dezelfde maten.
V2_TEXT_ZONE: dict[str, float] = {
    "left": 28 / 420 * 100,
    "right": 120 / 420 * 100,
    "top": 22.5 / 210 * 100,
    "bottom": 187.5 / 210 * 100,
}

#: Tot hier (in procenten van de breedte) is een plaat links leeg papier.
V2_QUIET_ZONE_RIGHT = 30.0
#: Rond de vouw (in procenten van de breedte) staat geen gezicht of hand.
V2_FOLD_ZONE: tuple[float, float] = (46.0, 54.0)
#: Zo dicht bij de rand (in millimeters) staat niets belangrijks.
V2_EDGE_MARGIN_MM = 10.0
#: Een plaat is twee keer zo breed als hoog: de verhouding ligt tussen deze twee.
V2_PLATE_RATIO: tuple[float, float] = (1.99, 2.01)

#: Elk V2-boek heeft 8 verhaalplaten, 24 pagina's en 5 dingen om te zoeken.
V2_SCENE_COUNT = 8
V2_PAGE_COUNT = 24
V2_SEARCH_COUNT = 5

#: Hoe een woord in het verhaal extra klinkt (per scène, ``emphasis``): elke soort heeft een eigen maat in
#: ``V2_FONT_SIZES``.
EMPHASIS_KINDS: dict[str, str] = {
    "loud": "Hard",
    "whisper": "Fluisterend",
}

#: Hoeveel er hooguit in de opmaak van een V2-boek past, en hoe lang de korte teksten daarin mogen zijn (in
#: tekens). Eigen keuzes, ruim genoeg voor een echt boek; de controle vóór het drukken meet of het ook past.
V2_MAX_EMPHASIS = 10  # harde en fluisterwoorden per scène
V2_MAX_NAMES = 6  # namen onder het gezinsportret
V2_MAX_QUESTIONS = 6  # vragen bij "Samen praten"
V2_MAX_NAME_LENGTH = 40
V2_MAX_LINE_LENGTH = 200  # een ding om te zoeken, een vraag, de tekenopdracht of een hard of fluisterwoord

#: Welke indelingen bij een boekvorm horen.
FORMAT_TEMPLATES: dict[str, tuple[str, ...]] = {
    "free": tuple(key for key in LAYOUT_TEMPLATES if key != V2_TEMPLATE),
    "v2": (V2_TEMPLATE,),
}

#: De opmaak van een scène waarvoor nog niets is gekozen.
DEFAULT_SCENE_LAYOUT: dict = {
    "template": "spread",
    "text_page": "right",
    "text_place": "bottom",
    "text_style": "panel",
    # Een eigen tekstvak voor deze scène (alleen bij de Master-indeling); None = het tekstvak van het boek.
    "text_zone": None,
    # Harde en fluisterwoorden (alleen bij Standaard V2): [{"text": "BOINK!", "kind": "loud"}, ...].
    "emphasis": [],
}

#: De opmaak van een boek waarvoor nog niets is opgeslagen. Lege teksten betekenen:
#: neem de titel en de opdracht over uit de Story Bible.
DEFAULT_BOOK_LAYOUT: dict = {
    # De boekvorm. Een opmaak zonder deze instelling (van vóór Standaard V2) is altijd "free".
    "format": "free",
    "page_count": 24,
    "font_size": 16,
    # De typografie waarmee de bestaande boeken zijn gezet. Een opmaak zonder deze instellingen
    # (van vóór ze bestonden) krijgt precies deze waarden en ziet er dus uit zoals altijd.
    "font_family": "andika",
    "text_color": "#000000",
    "text_align": "center",
    "line_spacing": 1.5,
    # Het tekstvak voor de Master-indeling (zie MASTER_TEXT_ZONE); andere indelingen gebruiken het niet.
    "text_zone": dict(MASTER_TEXT_ZONE),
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
    # De vaste onderdelen van een V2-boek. In een vrij boek zijn ze leeg.
    "portrait": {"image_id": None, "names": []},
    "search": {"items": []},
    "talk": {"questions": [], "drawing_prompt": ""},
    "colophon": "",
}

#: Hoe de instellingen van de opmaak van een boek in een melding heten (sleutels van ``DEFAULT_BOOK_LAYOUT``).
LAYOUT_SETTING_LABELS: dict[str, str] = {
    "format": "boekvorm",
    "page_count": "werkdoel van het aantal pagina's",
    "font_size": "lettergrootte",
    "font_family": "lettertype",
    "text_color": "tekstkleur",
    "text_align": "uitlijning",
    "line_spacing": "regelafstand",
    "text_zone": "tekstvak",
    "title": "titel",
    "subtitle": "ondertitel",
    "dedication": "opdracht",
    "closing_text": "slottekst",
    "back_text": "tekst op de achterkant",
    "cover": "kaft",
    "scenes": "scènes",
    "portrait": "gezinsportret",
    "search": "Zoek mee",
    "talk": "Samen praten",
    "colophon": "colofon",
}

#: De opmaak van een scène in een Master-boek.
MASTER_SCENE_LAYOUT: dict = {**DEFAULT_SCENE_LAYOUT, "template": MASTER_TEMPLATE}

#: De opmaak van een boek volgens de Master, nog zonder scènes. Boeken uit de productie-engine
#: beginnen hiermee; ``kinderboek.engine.master_layout`` vult de scènes in en geeft een eigen kopie.
MASTER_BOOK_LAYOUT: dict = {
    **DEFAULT_BOOK_LAYOUT,
    **MASTER_TYPOGRAPHY,
    "text_zone": dict(MASTER_TEXT_ZONE),
    "cover": dict(DEFAULT_BOOK_LAYOUT["cover"]),
    "scenes": {},
}

#: De opmaak van een scène in een V2-boek.
V2_SCENE_LAYOUT: dict = {**DEFAULT_SCENE_LAYOUT, "template": V2_TEMPLATE, "emphasis": []}

#: De opmaak van een V2-boek, nog zonder scènes; ``kinderboek.engine.v2_layout`` vult de scènes in en geeft een
#: eigen kopie. De tekst van het colofon en de kleuren van de kaft zijn een VOORSTEL: de eigenaar beslist erover.
V2_BOOK_LAYOUT: dict = {
    **DEFAULT_BOOK_LAYOUT,
    "format": "v2",
    "page_count": V2_PAGE_COUNT,
    "font_size": V2_FONT_SIZES["normal"],
    "font_family": V2_FONT_FAMILY,
    "text_color": V2_TEXT_COLOR,
    "text_align": "left",
    "line_spacing": V2_LINE_SPACING,
    "text_zone": dict(V2_TEXT_ZONE),
    "cover": {**DEFAULT_BOOK_LAYOUT["cover"], "color": V2_PAPER_COLOR, "title_style": "dark"},
    "scenes": {},
    "portrait": {"image_id": None, "names": []},
    "search": {"items": []},
    "talk": {"questions": [], "drawing_prompt": ""},
    "colophon": (
        "Dit boek is gemaakt door Dear Chapter.\n"
        "De tekst en de platen zijn gemaakt met hulp van kunstmatige intelligentie.\n"
        "De letter is Liberation Serif (SIL Open Font License 1.1)."
    ),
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
# Exports
# ----------------------------------------------------------------------------

#: De soorten export. De database kent de soorten ook (trigger export_attempts_known_kind: migratie
#: 0005 met alleen 'final', migratie 0006 met alle drie). Een nieuwe soort komt er dus samen met een
#: nieuwe migratie.
#:
#: - ``final``: het drukklare boek (twee bestanden), met bevestigde maten van de drukker;
#: - ``review``: de digitale review-PDF om het boek te beoordelen; zonder bevestigde maten en zonder
#:   goedkeuring, maar altijd met de versie van het boek (fingerprint);
#: - ``released``: het vrijgegeven boek; alleen als de laatste beoordeling van het project precies
#:   deze versie goedkeurt.
#:
#: Na de eerste beoordeling van een project eist de database ook bij ``final`` de goedgekeurde versie
#: (migratie 0006, deel 8). Welke controles de engine per soort doet, hoort bij pakket L2.
EXPORT_KINDS: dict[str, str] = {
    "final": "Definitieve drukbestanden",
    "review": "Review-PDF",
    "released": "Vrijgegeven boek",
}

#: Wat de twee bestanden van een export zijn, per soort. Bij de drukklare bestanden zijn het het
#: binnenwerk en het omslag voor de drukker; bij de review-PDF en het vrijgegeven boek is het eerste
#: bestand het hele boek om te lezen (kaft en alle pagina's) en het tweede alleen de voorkant.
EXPORT_PART_LABELS: dict[str, dict[str, str]] = {
    "final": {"interior": "Binnenwerk", "cover": "Omslag"},
    "review": {"interior": "Het hele boek", "cover": "Alleen de kaft"},
    "released": {"interior": "Het hele boek", "cover": "Alleen de kaft"},
}

#: Hoe een exportpoging is afgelopen. "open" betekent: nooit afgesloten, bijvoorbeeld omdat de
#: computer uitviel terwijl de bestanden werden gemaakt.
EXPORT_ATTEMPT_STATUSES: dict[str, str] = {
    "open": "Niet afgerond",
    "completed": "Gelukt",
    "blocked": "Tegengehouden",
    "failed": "Mislukt (technische fout)",
}

#: Een open fout van deze ernst bij een beeld dat in het boek komt, houdt de definitieve export
#: tegen. Een open fout die "Klein" of "Middel" is, geeft een waarschuwing.
BLOCKING_ISSUE_SEVERITIES: frozenset[str] = frozenset({"high"})

#: Luidt de laatste beoordeling van een beeld dat in het boek komt zo, dan gaat de definitieve
#: export niet door.
BLOCKING_REVIEW_VERDICTS: frozenset[str] = frozenset({"rejected"})

#: Luidt de laatste beoordeling zo ("Aanpassen"), dan kan het boek niet worden vrijgegeven of gedrukt tot het beeld
#: is goedgekeurd. Dat is Standaard V2, deel 7 ("geen oordeel is stop", ook voor een beeld zonder beoordeling), en
#: het geldt voor elk boek. Een aparte lijst, want het is geen afkeuring: het beeld zelf en een kopie van hetzelfde
#: bestand blijven bruikbaar. Een review-PDF kan altijd: die is er juist om te kunnen oordelen.
WARNING_REVIEW_VERDICTS: frozenset[str] = frozenset({"needs_changes"})

# ----------------------------------------------------------------------------
# Productie-engine (migratie 0006)
# ----------------------------------------------------------------------------
#
# De sleutels hieronder staan ook in de database, als CHECK-lijst of in een trigger (migratie 0006,
# ontwerp bijlage A). tests/test_schema_production.py legt beide naast elkaar: een sleutel die hier
# bijkomt of verdwijnt, vraagt een nieuwe migratie. Een lege waarde ('') in de database betekent
# "nog niet" of "niet van toepassing" en is geen sleutel.

#: Een naam die hiermee begint, is de engine zelf. Waar een mens moet beslissen (budget, betaalde
#: aanroepen, het boek beoordelen, een master importeren of vrijgeven, een referentie goedkeuren, een
#: verbetering vrijgeven), weigeren de services en de database zo'n naam.
ENGINE_ACTOR_PREFIX = "engine:"

#: De generator van een beeld van een nepschilder begint hiermee, bijvoorbeeld "mock:mock-painter-1".
#: Zo'n beeld is nooit drukklaar.
MOCK_GENERATOR_PREFIX = "mock:"

#: Het opschrift op elke pagina van een review-PDF of vrijgegeven boek met mockinhoud (ontwerp N9). Of een boek
#: mock is, volgt uit de inhoud: een beeld in het boek waarvan de generator met ``MOCK_GENERATOR_PREFIX`` begint.
MOCK_BANNER_TEXT = "MOCK - geen echte productie"

#: De plaatshouder op de kaftpagina van een review-PDF zolang er geen kaft is gekozen (ontwerp N3). De kaft is
#: een apart ontworpen beeld; een illustratie uit het boek wordt nooit vanzelf de kaft.
NO_COVER_TEXT = "Nog geen kaft gekozen"

# --- Productie (production_jobs) ------------------------------------------------------------------

#: Een productie gebruikt alleen nepdiensten of alleen echte diensten; dat ligt vast bij het begin.
JOB_MODES: dict[str, str] = {
    "mock": "Proefproductie (nepdiensten)",
    "live": "Echte productie",
}

JOB_STATUSES: dict[str, str] = {
    "queued": "In de wachtrij",
    "running": "Bezig",
    "needs_input": "Wacht op invoer",
    "blocked": "Tegengehouden",
    "awaiting_human_review": "Wacht op beoordeling",
    "revision_requested": "Herziening gevraagd",
    "approved": "Goedgekeurd",
    "completed": "Afgerond",
    "cancelled": "Geannuleerd",
}

#: De redenen per status (elke status staat erin). Alleen "wacht op invoer", "tegengehouden" en
#: "geannuleerd" hebben een reden; bij de andere is de reden leeg ('').
JOB_STATUS_REASONS: dict[str, dict[str, str]] = {
    "queued": {},
    "running": {},
    "needs_input": {
        "clarification_needed": "Er is een vraag aan de klant",
        "brief_open_decision": "De Story Brief heeft een open beslissing",
    },
    "blocked": {
        "paid_calls_disabled": "Betaalde aanroepen staan uit",
        "credentials_missing": "Een sleutel voor een dienst ontbreekt",
        "budget_exceeded": "Het budget is op",
        "provider_unavailable": "Een dienst is niet bereikbaar",
        "provider_rejected": "Een dienst weigerde de vraag",
        "provider_needs_human": "Een dienst vraagt om een mens",
        "editorial_not_passed": "Het manuscript haalde de redactie niet",
        "visual_qa_not_passed": "De beelden haalden de controle niet",
        "master_missing": "Een merkmaster ontbreekt",
        "book_check_failed": "De controle van het boek vond een blokkerende fout",
        "sensitive_content": "Gevoelige inhoud",
        "needs_human_decision": "Een mens moet beslissen",
        "internal_error": "Interne fout",
    },
    "awaiting_human_review": {},
    "revision_requested": {},
    "approved": {},
    "completed": {},
    "cancelled": {
        "superseded": "Vervangen door een nieuwere intakeversie",
        "cancelled_by_human": "Geannuleerd door een mens",
    },
}

#: Waarom een mens moet beslissen (reden "needs_human_decision"; staat in ``status_detail.cause``).
NEEDS_HUMAN_CAUSES: dict[str, str] = {
    "stop_human": "De intake vraagt om een mens (STOP-MENS)",
    "price_unknown": "De prijs van een aanroep is onbekend",
    "provisional_standards": "De standaarden zijn nog voorlopig",
    "theme_doubt": "Twijfel over het thema",
}

#: Een productie. Afgerond en geannuleerd zijn eindtoestanden; daarna kan alleen archiveren nog.
JOB_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "queued": ("running", "cancelled"),
    "running": ("queued", "needs_input", "blocked", "awaiting_human_review", "completed", "cancelled"),
    "needs_input": ("queued", "cancelled"),
    "blocked": ("queued", "cancelled"),
    "awaiting_human_review": ("approved", "revision_requested", "queued", "cancelled"),
    "revision_requested": ("running", "cancelled"),
    "approved": ("running", "cancelled"),
    "completed": (),
    "cancelled": (),
}

#: Wat een mens kan besluiten over een productie (vastgelegd als document "human_decision"). Alleen
#: in Python; de database kent deze lijst niet.
DECISION_KINDS: dict[str, str] = {
    "raise_budget": "Budget van de productie verhogen",
    "set_project_budget": "Budget van het project vastleggen",
    "approve_paid_calls": "Betaalde aanroepen goedkeuren",
    "set_price_cap": "Prijsgrens vastleggen",
    "accept_provisional_standards": "Voorlopige standaarden aanvaarden",
    "retry": "Opnieuw proberen",
    "accept_findings": "Bevindingen aanvaarden",
    "resolve_open_decision": "Open beslissing nemen",
    "choose_cover": "Kaft kiezen",
}

# --- Stappen en uitvoeringen (production_steps, step_runs) ---------------------------------------

#: De stappen van de keten, in de volgorde van de pijplijn (ontwerp §5.1 en ``orchestrator.pipeline.PIPELINE``:
#: ``feedback`` vóór ``release``). Alleen de volgorde is na ronde 4 gelijkgetrokken; de sleutels veranderen nooit.
STEP_KEYS: dict[str, str] = {
    "intake_validate": "Intake controleren",
    "personalization": "Personalisatie",
    "story_brief": "Story Brief",
    "story_bible": "Story Bible",
    "story_concept": "Verhaalidee",
    "manuscript": "Manuscript",
    "manuscript_lock": "Manuscript vergrendelen",
    "storyboard": "Storyboard",
    "references": "Referenties",
    "prompt_compile": "Prompts samenstellen",
    "scene_art": "Illustraties",
    "comparative_qa": "Vergelijkende controle",
    "layout": "Opmaak",
    "book_assemble": "Boek samenstellen",
    "await_review": "Wacht op beoordeling",
    "feedback": "Feedback verwerken",
    "release": "Vrijgeven",
}

STEP_STATUSES: dict[str, str] = {
    "pending": "Nog niet begonnen",
    "running": "Bezig",
    "succeeded": "Gelukt",
    "failed": "Mislukt",
    "blocked": "Tegengehouden",
    "waiting_input": "Wacht op invoer",
    "stale": "Verouderd",
    "skipped": "Overgeslagen",
}

#: Een stap. Een overgeslagen stap wordt nooit vanzelf weer uitvoerbaar: van "overgeslagen" kan alleen
#: terug naar "nog niet begonnen", niet naar "verouderd".
STEP_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "pending": ("running", "skipped"),
    "running": ("succeeded", "failed", "blocked", "waiting_input", "pending"),
    "succeeded": ("stale",),
    "stale": ("running", "pending", "skipped"),
    "failed": ("pending", "stale", "skipped"),
    "blocked": ("pending", "stale", "skipped"),
    "waiting_input": ("pending", "stale", "skipped"),
    "skipped": ("pending",),
}

#: Een uitvoering van een stap begint als "bezig" en wordt één keer afgerond; daarna ligt hij vast.
STEP_RUN_STATUSES: dict[str, str] = {
    "running": "Bezig",
    "succeeded": "Gelukt",
    "failed": "Mislukt",
    "blocked": "Tegengehouden",
    "waiting_input": "Wacht op invoer",
    "interrupted": "Onderbroken",
}

# --- Aanroepen van externe diensten (provider_calls) ---------------------------------------------

CALL_KINDS: dict[str, str] = {
    "text": "Tekst",
    "image": "Beeld maken",
    "vision": "Beeld beoordelen",
}

#: Een aanroep wordt vastgelegd vóór het versturen ("verstuurd") en daarna één keer afgerond.
CALL_STATUSES: dict[str, str] = {
    "started": "Verstuurd",
    "succeeded": "Gelukt",
    "failed": "Mislukt",
    "rejected": "Geweigerd",
    "unknown_outcome": "Afloop onbekend",
}

#: De uitkomst van een afgeronde aanroep. Welke uitkomst bij welke status hoort, bewaakt de database
#: (gelukt: ok of image; geweigerd: refusal of blocked; afloop onbekend: error of interrupted).
CALL_OUTCOMES: dict[str, str] = {
    "ok": "Antwoord ontvangen",
    "image": "Beeld ontvangen",
    "refusal": "Geweigerd door het model",
    "blocked": "Geblokkeerd door de dienst",
    "no_image": "Geen beeld ontvangen",
    "truncated": "Antwoord afgebroken",
    "malformed": "Antwoord onbruikbaar",
    "unexpected": "Onverwacht antwoord",
    "error": "Fout",
    "interrupted": "Onderbroken",
}

#: Wat voor fout het was. Alleen na een tijdelijke storing mag een reservemodel dezelfde vraag krijgen
#: (``FALLBACK_REASON_KINDS``); een weigering of blokkade wordt nooit opnieuw verstuurd.
CALL_FAILURE_KINDS: dict[str, str] = {
    "temporary": "Tijdelijke storing",
    "temporary_not_sent": "Tijdelijke storing, niet verstuurd",
    "temporary_outcome_unknown": "Tijdelijke storing, afloop onbekend",
    "stop_and_ask_human": "Stoppen en een mens vragen",
    "permanent": "Blijvende fout",
    "interrupted": "Onderbroken",
}

#: De soorten fout waarna een reservemodel mag (``fallback_reason.reason_kind``): alleen technische,
#: tijdelijke storingen.
FALLBACK_REASON_KINDS: tuple[str, ...] = ("temporary", "temporary_not_sent", "temporary_outcome_unknown")

# --- Documenten van de keten (artifacts) en bewijs ------------------------------------------------

#: De soorten documenten die de stappen vastleggen (ontwerp §2.3).
ARTIFACT_KINDS: dict[str, str] = {
    "intake_normalized": "Genormaliseerde intake",
    "clarification_request": "Vraag aan de klant",
    "personalization_analysis": "Personalisatieanalyse",
    "story_brief": "Story Brief",
    "story_concept": "Verhaalidee",
    "manuscript": "Manuscript",
    "editorial_review": "Redactieoordeel",
    "manuscript_lock": "Vergrendeld manuscript",
    "storyboard": "Storyboard",
    "scene_brief": "Scènebrief",
    "cover_brief": "Kaftbrief",
    "reference_plan": "Referentieplan",
    "prompt_manifest": "Promptmanifest",
    "image_qa_report": "Controlerapport van een beeld",
    "comparative_qa_report": "Rapport van de vergelijkende controle",
    "page_plan": "Paginaplan",
    "book_qa_report": "Controlerapport van het boek",
    "review_package": "Reviewpakket",
    "feedback_analysis": "Indeling van de feedback",
    "revision_plan": "Herzieningsplan",
    "human_decision": "Besluit van een mens",
}

#: Waarop een document, een uitkomst van een controle of een verbeterkandidaat berust.
EVIDENCE_BASES: dict[str, str] = {
    "deterministic": "Vaste regel in de code",
    "model_judgement": "Oordeel van een model",
    "simulated": "Gesimuleerd (nepdienst)",
    "human": "Besluit van een mens",
}

#: De drie bewijslabels (ontwerp §0.3). Overal dezelfde sleutels en teksten.
EVIDENCE_LABELS: dict[str, str] = {
    "proven": "Aantoonbaar werkend",
    "simulated": "Gesimuleerd",
    "unproven_quality": "Productkwaliteit onbewezen",
}

_LABEL_OF_BASIS: dict[str, str] = {
    "deterministic": "proven",
    "human": "proven",
    "simulated": "simulated",
    "model_judgement": "unproven_quality",
}

#: Wat er bij het label "Aantoonbaar werkend" van een besluit van een mens altijd naast staat.
_HUMAN_NOTE = "Menselijk besluit (zegt niets over kwaliteit)"


def evidence_label(is_mock: bool, basis: str) -> str:
    """De sleutel van het bewijslabel (``EVIDENCE_LABELS``) bij een basis.

    Het label volgt alleen uit de basis: ``simulated`` -> ``simulated``; ``model_judgement`` ->
    ``unproven_quality``; ``deterministic`` en ``human`` -> ``proven``. ``is_mock`` verandert het label
    niet: een vaste controle op een nepbeeld is aantoonbaar werkend, het beeld zelf blijft nep. Schermen
    en rapporten tonen ``is_mock`` daarom ernaast (ontwerp §0.3). Dat gesimuleerd altijd nep is en een
    oordeel van een model nooit, bewaakt de database (CHECK op ``artifacts`` en ``qa_results``); een
    verbeterkandidaat heeft geen ``is_mock``, dus deze functie weigert geen combinatie. Alleen een
    onbekende basis geeft een ``ValidationError``.
    """
    if basis not in _LABEL_OF_BASIS:
        raise ValidationError(f"Onbekende basis van een uitkomst: {basis!r}.")
    return _LABEL_OF_BASIS[basis]


def evidence_note(basis: str) -> str:
    """De toelichting die naast het bewijslabel staat: bij een besluit van een mens dat het niets over de
    kwaliteit zegt, anders niets (een lege tekst)."""
    return _HUMAN_NOTE if basis == "human" else ""


# --- Uitkomsten van controles (qa_results, qa_labels) --------------------------------------------

QA_LEVELS: dict[str, str] = {
    "individual": "Per onderdeel",
    "comparative": "Vergelijkend",
    "integral": "Het hele boek",
}

QA_TARGET_TYPES: dict[str, str] = {
    "manuscript": "Manuscript",
    "storyboard": "Storyboard",
    "scene": "Scène",
    "prompt": "Prompt",
    "image": "Beeld",
    "cover": "Kaft",
    "reference": "Referentie",
    "layout": "Opmaak",
    "book": "Boek",
}

QA_OUTCOMES: dict[str, str] = {
    "pass": "In orde",
    "finding": "Bevinding",
    "not_executable": "Niet uit te voeren",
}

#: De ernst van een bevinding van een controle (alleen bij uitkomst "finding").
QA_SEVERITIES: dict[str, str] = {
    "critical": "Kritiek",
    "reject": "Afkeuren",
    "signal": "Signaal",
}

#: Een bevinding bij een beeld staat ook als fout in ``issues``, met deze ernst (``ISSUE_SEVERITIES``).
QA_SEVERITY_TO_ISSUE: dict[str, str] = {
    "critical": "high",
    "reject": "medium",
    "signal": "low",
}

QA_CERTAINTIES: dict[str, str] = {
    "low": "Laag",
    "medium": "Middel",
    "high": "Hoog",
}

#: Het oordeel van een mens over een uitkomst van een controle. "Gemist" = de controle had iets moeten
#: melden en deed dat niet; "bewust zo gelaten" altijd met de reden erbij.
QA_LABELS: dict[str, str] = {
    "confirmed": "Terecht",
    "false_positive": "Onterecht",
    "missed": "Gemist",
    "accepted": "Bewust zo gelaten",
}

# --- Beoordeling van het boek (book_reviews) en feedback ------------------------------------------

BOOK_REVIEW_DECISIONS: dict[str, str] = {
    "approved": "Goedgekeurd",
    "changes_requested": "Wijzigingen gevraagd",
}

#: Waar een opmerking bij een beoordeling van het boek over gaat.
FEEDBACK_TARGET_TYPES: dict[str, str] = {
    "text": "Tekst",
    "scene": "Scène",
    "image": "Beeld",
    "cover": "Kaft",
    "layout": "Opmaak",
    "general": "Algemeen",
}

#: Hoe een opmerking wordt verwerkt (ontwerp §5.9), van zwaar naar licht: bij twijfel geldt de
#: zwaarste route, dus de eerste in deze volgorde.
FEEDBACK_ROUTES: dict[str, str] = {
    "text": "Tekst herschrijven",
    "brief_change": "Scènebrief aanpassen",
    "cover_image": "Kaftbeeld opnieuw maken",
    "image_only": "Alleen het beeld aanpassen",
    "layout": "Opmaak aanpassen",
    "cover_choice": "Andere kaft kiezen",
    "system": "Over de werkwijze (verbeterkandidaat)",
}

# --- De redactie van het manuscript (spec 02, VR-01) ----------------------------------------------

EDITORIAL_SEVERITIES: dict[str, str] = {
    "blocker": "Blokkerend",
    "major": "Groot",
    "polish": "Bijschaven",
}

#: Een bevinding van de redactie als uitkomst van een controle (``QA_SEVERITIES``).
EDITORIAL_SEVERITY_TO_QA: dict[str, str] = {
    "blocker": "critical",
    "major": "reject",
    "polish": "signal",
}

FINDING_KINDS: dict[str, str] = {
    "error": "Fout",
    "preference": "Voorkeur",
}

EDITORIAL_OUTCOMES: dict[str, str] = {
    "passed": "Goedgekeurd",
    "revise": "Herzien",
    "needs_human": "Een mens moet beslissen",
}

CRITERION_VERDICTS: dict[str, str] = {
    "good": "Goed",
    "sufficient": "Voldoende",
    "insufficient": "Onvoldoende",
}

#: De uitkomst van de themavervangingstest: draagt het thema het verhaal, of is het versiering?
THEME_OUTCOMES: dict[str, str] = {
    "functional": "Functioneel",
    "doubt": "Twijfel",
    "decorative": "Decoratief",
}

#: Wat er aan een spread veranderde; dat bepaalt wat het storyboard opnieuw moet vragen (§5.9).
CHANGE_KINDS: dict[str, str] = {
    "wording": "Alleen de formulering",
    "action": "Handeling, plek of personen",
    "recurring": "Een terugkerend element",
}

# --- Merkmasters en projectreferenties (brand_masters, project_references) ------------------------

#: De merkmasters gelden voor alle boeken. Alleen een mens importeert er een en geeft hem vrij.
MASTER_ROLES: dict[str, str] = {
    "style_master": "Stijlmaster",
    "layout_master": "Layoutmaster",
}

MASTER_STATUSES: dict[str, str] = {
    "imported": "Geïmporteerd",
    "released": "Vrijgegeven",
    "retired": "Ingetrokken",
}

#: Een master. Per master is hooguit één versie vrijgegeven.
MASTER_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "imported": ("released", "retired"),
    "released": ("retired",),
    "retired": (),
}

#: De rollen van een referentiebeeld van één project. Een stijl- of layoutreferentie is daar altijd
#: een herkenbare proefstand-in (sleutel "MOCK-..."), nooit de merkmaster zelf.
REFERENCE_ROLES: dict[str, str] = {
    "character": "Personage",
    "location": "Locatie",
    "object": "Object",
    "style_master": "Stijl (proefstand-in)",
    "layout_master": "Layout (proefstand-in)",
}

#: De rollen van een referentie in een promptmanifest, in deze volgorde (``reference_roles@0.2``). De kamerplaat
#: gaat altijd voorop: zij is de basis waar het model op schildert (Standaard V2, ontwerp §17.6).
PROMPT_REFERENCE_ROLES: dict[str, str] = {
    "ROOM_PLATE": "Kamerplaat",
    "FAMILY_PORTRAIT": "Gezinsportret",
    "STYLE_MASTER": "Stijlmaster",
    "LAYOUT_MASTER": "Layoutmaster",
    "CHARACTER": "Personage",
    "LOCATION": "Locatie",
    "OBJECT": "Object",
    "PREVIOUS_SPREAD": "Eerdere spread",
}

#: "Voorlopig" = door de engine aangenomen; "goedgekeurd" kan alleen een mens.
REFERENCE_STATUSES: dict[str, str] = {
    "candidate": "Kandidaat",
    "provisional": "Voorlopig",
    "approved": "Goedgekeurd",
    "rejected": "Afgekeurd",
}

REFERENCE_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "candidate": ("provisional", "approved", "rejected"),
    "provisional": ("approved", "rejected"),
    "approved": ("rejected",),
    "rejected": (),
}

# --- Verbeterkandidaten (improvement_candidates) -------------------------------------------------

#: Waar een verbeterkandidaat over gaat. Een kandidaat verandert zelf niets.
IMPROVEMENT_TARGETS: dict[str, str] = {
    "standard": "Standaard",
    "prompt_template": "Prompttemplate",
    "check": "Controle",
    "master": "Merkmaster",
    "layout": "Opmaak",
    "pipeline": "Werkwijze van de keten",
    "other": "Overig",
}

IMPROVEMENT_STATUSES: dict[str, str] = {
    "proposed": "Voorgesteld",
    "testing": "In proef",
    "released": "Vrijgegeven",
    "rejected": "Afgewezen",
}

#: Vrijgeven kan alleen een mens, met bewijs van een gecontroleerde proef erbij.
IMPROVEMENT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "proposed": ("testing", "rejected"),
    "testing": ("released", "rejected", "proposed"),
    "released": (),
    "rejected": (),
}

# --- De begintoestand ----------------------------------------------------------------------------

#: Per tabel met een status: de toestand waarin een nieuwe rij altijd begint (ontwerp §3). Elke andere
#: toestand loopt via de overgangen hierboven, met hun voorwaarden. De database weigert een nieuwe rij in
#: een andere toestand (triggers ``<tabel>_initial_status`` van migratie 0006).
INITIAL_STATUSES: dict[str, str] = {
    "production_jobs": "queued",
    "production_steps": "pending",
    "step_runs": "running",
    "provider_calls": "started",
    "brand_masters": "imported",
    "project_references": "candidate",
    "improvement_candidates": "proposed",
}

# ----------------------------------------------------------------------------
# Logboek
# ----------------------------------------------------------------------------

#: Leesbare omschrijving per soort gebeurtenis in het logboek (tabel ``events``).
EVENT_LABELS: dict[str, str] = {
    "project.created": "Project aangemaakt",
    "project.updated": "Projectgegevens gewijzigd",
    "project.archived": "Project gearchiveerd",
    "project.unarchived": "Project teruggezet",
    "project.reopened": "Afgerond project heropend",
    "file.repaired": "Beschadigd bestand hersteld",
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
    "book.export_started": "Export gestart",
    "book.exported": "Drukklare PDF's geëxporteerd",
    "book.export_blocked": "Export tegengehouden",
    "book.export_failed": "Export mislukt (technische fout)",
    "print_spec.saved": "Drukspecificatie vastgelegd",
    # De productie-engine (migratie 0006).
    "job.created": "Productie aangemaakt",
    "job.status_changed": "Status van de productie gewijzigd",
    "job.lease_taken": "Productie gereserveerd door een runner",
    "job.lease_renewed": "Reservering van de productie verlengd",
    "job.config_added": "Instellingen van de productie gewijzigd",
    "job.archived": "Productie gearchiveerd",
    "job.recovered": "Productie na een onderbreking hersteld",
    "project.budget_set": "Budget van het project vastgelegd",
    "decision.recorded": "Besluit vastgelegd",
    "qa.issues_resolved": "Fouten van vervangen beelden afgesloten",
    "step.created": "Stap aangemaakt",
    "step.status_changed": "Status van een stap gewijzigd",
    "run.started": "Uitvoering van een stap begonnen",
    "run.finished": "Uitvoering van een stap afgerond",
    "ledger.call_started": "Aanroep van een dienst vastgelegd",
    "ledger.call_finished": "Aanroep van een dienst afgerond",
    "ledger.call_unknown_outcome": "Afloop van een aanroep onbekend",
    "ledger.model_switched": "Ander model gebruikt",  # reservemodel, ander gediend model of nieuwe instellingen
    "artifact.saved": "Document van de keten opgeslagen",
    "intake.received": "Inzending ontvangen",
    "intake.refused": "Inzending geweigerd",
    "master.imported": "Merkmaster geïmporteerd",
    "master.released": "Merkmaster vrijgegeven",
    "master.retired": "Merkmaster ingetrokken",
    "reference.added": "Referentie toegevoegd",
    "reference.status_changed": "Status van een referentie gewijzigd",
    "reference.archived": "Referentie gearchiveerd",
    "reference.unarchived": "Referentie teruggezet",
    "qa.results_recorded": "Uitkomsten van controles vastgelegd",
    "qa.labelled": "Oordeel over een controle vastgelegd",
    "improvement.proposed": "Verbeterkandidaat voorgesteld",
    "improvement.status_changed": "Status van een verbeterkandidaat gewijzigd",
    "improvement.archived": "Verbeterkandidaat gearchiveerd",
    "book.reviewed": "Boek beoordeeld",
    "book.output_exported": "Uitvoer van het boek gemaakt",
}


#: Wat er mis was met een opgeslagen bestand dat is hersteld (logboekregel "file.repaired").
FILE_PROBLEMS: dict[str, str] = {
    "corrupt": "de inhoud klopte niet meer",
    "unreadable": "het bestand was niet te lezen",
    "missing": "het bestand ontbrak",
}


def require_choice(value: str, choices: dict[str, str], what: str) -> str:
    """Controleer dat ``value`` een geldige sleutel is uit een van de woordenlijsten hierboven."""
    if value not in choices:
        raise ValidationError(f"Ongeldige waarde voor {what}: {value!r}.")
    return value
