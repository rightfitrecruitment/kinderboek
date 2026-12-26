"""De wijzigingen van de hoofdsessie op ronde 5a, op de boom waarin alle vier de pakketten zijn samengevoegd.

Gebruik: python3 -I lead_wijzigingen.py <map van de code> [--schrijf]
Elke vervanging moet precies één keer passen. Zonder --schrijf verandert er niets.

(a) het bedje: rooms@0.1 krijgt in de babykamer een vlak voor een slapende baby; RoomZone krijgt het veld fits.
(b) de vragenlijst: hoe elk gezinslid en huisdier eruitziet is verplicht, wat de ouders verwachten telt mee bij het
    minimum voor een verhaal, en twee dieren verliezen het woord 'small' (de grootte is een eigen vraag).
(c) twee stijlvoorbeelden: VIS-S02 voor een hele kamer, VIS-S03 voor dichterbij.

Deze standaarden zijn nog niet gepubliceerd (de ronde is nog niet samengevoegd): daarom mogen ze nog veranderen.
Daarna nooit meer.
"""
import hashlib
import json
import sys
from pathlib import Path

WORTEL = Path(sys.argv[1])
SCHRIJF = "--schrijf" in sys.argv
STD = "src/kinderboek/engine/standards/data/"
PROF = "src/kinderboek/profiles/data/1.2/"
ONTWERP = "docs/ONTWERP-PRODUCTIE-ENGINE.md"
teksten: dict[str, str] = {}
oud_van: dict[str, str] = {}
fouten: list[str] = []


def lees(bestand: str) -> str:
    if bestand not in teksten:
        teksten[bestand] = oud_van[bestand] = (WORTEL / bestand).read_text(encoding="utf-8")
    return teksten[bestand]


def r(bestand: str, oud: str, nieuw: str, aantal: int = 1) -> None:
    tekst = lees(bestand)
    gevonden = tekst.count(oud)
    if gevonden != aantal:
        fouten.append(f"PAST NIET ({gevonden}x) {bestand}: {oud[:110]!r}")
        return
    teksten[bestand] = tekst.replace(oud, nieuw)


# ---------------------------------------------------------------------------- (a) het bedje
R = STD + "rooms@0.1.json"
r(R, '"two_people": "plek voor twee mensen of meer"}', '"two_people": "plek voor twee mensen of meer", "baby": "plek voor een slapende baby"}')
r(R, '''"words": "in the open doorway of the nursery", "fits": "child"}
''', '''"words": "in the open doorway of the nursery", "fits": "child"},
       {"key": "cot", "label": "In het bedje", "box": [0.33, 0.50, 0.45, 0.82], "words": "in the wooden cot in the nursery, seen through the open doorway", "fits": "baby"}
''')
r(R, "with a soft green wall, an empty wooden cot and a hanging mobile", "with a soft green wall, a wooden cot and a hanging mobile")
r(R, '''   "zones_and_spots": "voorstel van de lead; opmeten zodra de kamerplaten er zijn"
''', '''   "zones_and_spots": "voorstel van de lead; opmeten zodra de kamerplaten er zijn",
   "cot": "het enige vlak waar een baby mag slapen: alleen, op de rug, in een slaapzak, in het eigen bedje (docs/STANDAARD-V2.md deel 4 punt 7). Het ligt achter de deuropening: op dezelfde plaat staat daar dus niemand"
''')
C = "src/kinderboek/engine/rooms.py"
r(C, '_FITS = ("child", "two_people")', '_FITS = ("child", "two_people", "baby")')
r(C, '''    words: str = ""  # Engels, voor de beeldopdracht


@dataclass(frozen=True)
class RoomView:''', '''    words: str = ""  # Engels, voor de beeldopdracht
    fits: str = ""  # "child" | "two_people" | "baby" (een slapende baby); "" bij een vaste plek


@dataclass(frozen=True)
class RoomView:''')
r(C, '''        return RoomZone(key, text(value, "label", where), box, text(value, "words", where))
''', '''        fits = value.get("fits", "")  # of het een bekende maat is, controleert de kijkhoek hieronder
        return RoomZone(
            key, text(value, "label", where), box, text(value, "words", where), fits if isinstance(fits, str) else ""
        )
''')
T = "tests/test_rooms.py"
r(T, 'RoomZone("sofa", "Op de bank", (0.31, 0.13, 0.69, 0.66), "on the sage-green sofa")',
  'RoomZone("sofa", "Op de bank", (0.31, 0.13, 0.69, 0.66), "on the sage-green sofa", "two_people")')
r(T, '''def test_spots_only_where_the_room_can_have_them() -> None:
''', '''def test_one_place_for_a_sleeping_baby() -> None:
    """Een baby slaapt alleen in het eigen bedje (Standaard V2 deel 4 punt 7): precies één vlak in het hele huis."""
    beds = {(view.plate_key, zone.key): zone for view in VIEWS.values() for zone in view.paint_zones if zone.fits == "baby"}
    assert list(beds) == [("HALL-NURSERY-DOOR-OPEN-DAY", "cot")]
    view, cot = VIEWS["HALL-NURSERY-DOOR-OPEN-DAY"], beds[("HALL-NURSERY-DOOR-OPEN-DAY", "cot")]
    doorway = next(zone for zone in view.paint_zones if zone.key == "doorway")
    # Het bedje staat achter de deuropening (wie daar staat, staat ervoor) en blijft vrij van de vouw (46 tot 54 %).
    assert doorway.box[0] <= cot.box[0] < cot.box[2] <= doorway.box[2] and cot.box[2] <= 0.46
    assert "cot" in cot.words and "cot" in view.description and "empty" not in view.description
    # Elk vlak zegt voor wie het is, een vaste plek niet.
    assert {zone.fits for item in VIEWS.values() for zone in item.paint_zones} == set(ROOMS.data["fits"])
    assert {spot.fits for item in VIEWS.values() for spot in item.spots} == {""}


def test_spots_only_where_the_room_can_have_them() -> None:
''')
r(ONTWERP, '''    words: str = ""             # Engels, voor de beeldopdracht

@dataclass(frozen=True)
class RoomView: ''', '''    words: str = ""             # Engels, voor de beeldopdracht
    fits: str = ""              # "child" | "two_people" | "baby" (een slapende baby); "" bij een vaste plek

@dataclass(frozen=True)
class RoomView: ''')
r(ONTWERP, "de kijkhoeken uit deel 3, de stand (`day`, `evening`), per kijkhoek de vlakken waar mensen mogen staan of zitten\n  (`paint_zones`), de vaste plekken",
  "de kijkhoeken uit deel 3, de stand (`day`, `evening`), per kijkhoek de vlakken waar mensen mogen staan of zitten\n"
  "  (`paint_zones`, met `fits`: een kind, twee mensen, of een slapende baby; dat laatste is er één in het hele huis, het bedje\n"
  "  `cot` achter de deuropening van de babykamer), de vaste plekken")

# ---------------------------------------------------------------------------- (b) de vragenlijst
K = STD + "intake_contract@1.2.json"
OUDE_NOTITIE = ("Hoort op een kaart. De standaard vraagt hoe iedereen eruitziet; ontbreekt het, dan beslist de stap "
                "intake_validate wat er gebeurt. Nooit zelf invullen.")
VERPLICHT = ("Hoort op een kaart. Verplicht voor wie in het boek komt: de standaard vraagt hoe iedereen eruitziet, en wat niet "
             "klopt ziet het kind meteen. Ontbreekt het, dan vraagt de stap intake_validate het na. Nooit zelf invullen.")
HAAR = VERPLICHT.replace("Nooit zelf invullen.", "Niet nodig bij ‘kaal’ of ‘hoofddoek’. Nooit zelf invullen.")
MAG_LEEG = ("Hoort op een kaart. Mag leeg blijven: dan kiest de stap intake_validate ‘geen’, vastgelegd als keuze van het "
            "systeem; de ouder ziet het op het gezinsportret.")
VERPLICHTE_KAARTVELDEN = ("person.hair_color", "person.hair_style", "person.skin_tone", "pet.coat", "pet.size")
contract = json.loads(lees(K))
if json.dumps(contract, indent=1, ensure_ascii=False) + "\n" != lees(K):
    fouten.append(f"{K}: de schrijfwijze is anders dan verwacht")
velden = contract["data"]["fields"]
for naam in (*VERPLICHTE_KAARTVELDEN, "person.glasses", "person.facial_hair"):
    veld = velden[naam]
    if (veld["code"], veld["required"], veld["note"]) != ("O", False, OUDE_NOTITIE):
        fouten.append(f"{K}: {naam} is anders dan verwacht")
    if naam in VERPLICHTE_KAARTVELDEN:
        veld["code"], veld["required"], veld["note"] = "R", True, HAAR if naam == "person.hair_color" else VERPLICHT
    else:
        veld["note"] = MAG_LEEG
minimum = contract["data"]["minimum_for_story"]
if minimum["any_of"] != ["laughs_about", "catchphrase", "feelings_observation"]:
    fouten.append(f"{K}: minimum_for_story is anders dan verwacht")
minimum["any_of"].append("parent_expected_reaction")
for keuze in contract["data"]["picture_lists"]["pet_species"]["choices"]:
    if keuze["key"] == "bird":
        assert keuze["image_words"] == "a small bird"
        keuze["image_words"] = "a pet bird"
    if keuze["key"] == "other":
        assert keuze["image_words"] == "a small pet animal"
        keuze["image_words"] = "a pet animal"
teksten[K] = json.dumps(contract, indent=1, ensure_ascii=False) + "\n"

S = "tests/test_standards_v2.py"
r(S, '''"any_of": ["laughs_about", "catchphrase", "feelings_observation"],
    }''', '''"any_of": ["laughs_about", "catchphrase", "feelings_observation", "parent_expected_reaction"],
    }''')
r(S, '''    assert [fields[key]["group"] for key in data["minimum_for_story"]["any_of"]] == [11, 12, 14]
''', '''    # Vraag 14 heeft twee antwoorden: wat het kind zegt, of (weet het nog niets) wat de ouders verwachten. Een knop alleen
    # telt niet: daar komt geen scène uit.
    assert [fields[key]["group"] for key in data["minimum_for_story"]["any_of"]] == [11, 12, 14, 14]
''')
r(S, '''    required_parts = {name for name, spec in shapes["person_card"]["properties"].items() if spec.get("required")}
''', '''    # Hoe iemand eruitziet, is verplicht voor wie in het boek komt; bril en gezichtshaar mogen leeg blijven.
    looks = part(DESIGN, "- De velden van een kaart", "- `picture_lists`")
    asked = coded(looks[looks.index("Verplicht") : looks.index("Mag leeg blijven")])
    assert asked == [key for key in CARD_ONLY if fields[key]["required"] and key not in ("person.relation", "pet.species")]
    assert {key for key in CARD_ONLY if not fields[key]["required"]} == {"person.glasses", "person.facial_hair"}
    required_parts = {name for name, spec in shapes["person_card"]["properties"].items() if spec.get("required")}
''')
r(ONTWERP, '''- De velden van een kaart (`person.*`, `pet.*`) staan als veld in het contract met `card_only: true`. De vormcontrole
  weigert ze los in de inzending.
''', '''- De velden van een kaart (`person.*`, `pet.*`) staan als veld in het contract met `card_only: true`. De vormcontrole
  weigert ze los in de inzending. Verplicht voor wie in het boek komt: `person.hair_color`, `person.hair_style`,
  `person.skin_tone`, `pet.coat` en `pet.size` (de haarkleur niet bij ‘kaal’ of ‘hoofddoek’). Mag leeg blijven: bril en
  gezichtshaar.
''')
r(ONTWERP, '''- `minimum_for_story` staat als gegeven in het contract: `special_moment`, `interests` en minstens één van
  `laughs_about`, `catchphrase`, `feelings_observation`. De regel zelf (één vriendelijke vraag terug) is van E-IN.
''', '''- `minimum_for_story` staat als gegeven in het contract: `special_moment`, `interests` en minstens één van
  `laughs_about`, `catchphrase`, `feelings_observation`, `parent_expected_reaction` (vraag 14, als het kind het nog niet
  weet). De regel zelf (één vriendelijke vraag terug) is van E-IN.
''')

# de gezinnen: wat er bij 'original' openstaat, volgt opnieuw uit het contract
P = "tests/test_profiles_v2.py"
UIT = {"person": "family_members", "pet": "pet"}


def geldt(ask_when, antwoorden):
    if ask_when is None:
        return True
    if "any_of" in ask_when:
        return any(geldt(geval, antwoorden) for geval in ask_when["any_of"])
    return all(antwoorden.get(sleutel, {}).get("value") in waarden for sleutel, waarden in ask_when.items())


def telt(sleutel, antwoord):
    toestand = (antwoord or {"state": "not_answered"})["state"]
    if toestand == "unknown":
        return velden[sleutel].get("unknown_counts", False)
    return contract["data"]["answer_states"][toestand]["counts_as_answer"]


def open_velden(antwoorden):
    gevonden = []
    for sleutel, veld in velden.items():
        if not (veld["required"] or sleutel in minimum["all_of"]) or not geldt(veld.get("ask_when"), antwoorden):
            continue
        if not veld.get("card_only"):
            if not telt(sleutel, antwoorden.get(sleutel)):
                gevonden.append(sleutel)
            continue
        soort, onderdeel = sleutel.split(".")
        kaarten = antwoorden.get(UIT[soort], {}).get("value") or []
        for kaart in kaarten if isinstance(kaarten, list) else [kaarten]:
            uiterlijk = kaart.get("appearance", {})
            if onderdeel in ("relation", "species"):
                goed = bool(kaart.get(onderdeel))
            else:
                kapsel = uiterlijk.get("hair_style", {}).get("value")
                goed = telt(sleutel, uiterlijk.get(onderdeel)) or (sleutel == "person.hair_color" and kapsel in ("bald", "headscarf"))
            if not goed:
                gevonden.append(sleutel)
                break
    if not any(telt(sleutel, antwoorden.get(sleutel)) for sleutel in minimum["any_of"]):
        gevonden.append("|".join(minimum["any_of"]))
    return gevonden


REDENEN = {
    "emma": ("waar het boek over gaat en met wie Emma boekjes leest.",
             "waar het boek over gaat, hoe mama en papa eruitzien en met wie Emma boekjes leest."),
    "lucas": ("waar het boek over gaat en met wie Lucas buiten speelt.",
              "waar het boek over gaat, hoe mama en mami eruitzien en met wie Lucas buiten speelt."),
    "mila": ("waar het boek over gaat en met wie Mila bakt.",
             "waar het boek over gaat, hoe mama, papa en oma eruitzien en met wie Mila bakt."),
    "noah": ("waar het boek over gaat en het kleine moment.",
             "waar het boek over gaat, hoe mama en papa eruitzien en het kleine moment."),
    "sophie": ("kapsel, huid, de vorm van de bril en hoe oud de baby is.",
               "kapsel, huid, de vorm van de bril, hoe oud de baby is en hoe mama, papa en hond Bo eruitzien."),
}
for gezin in ("sophie", "noah", "emma", "lucas", "levi", "mila"):
    bestand = f"{PROF}{gezin}.json"
    inhoud = json.loads(lees(bestand))
    verwacht = inhoud["expected"]["original"]["open_fields"]
    nieuw = open_velden(inhoud["original"]["answers"])
    r(bestand, f'"open_fields": {json.dumps(verwacht, ensure_ascii=False)}', f'"open_fields": {json.dumps(nieuw, ensure_ascii=False)}')
    if gezin in REDENEN:
        r(bestand, *REDENEN[gezin])
    samen = {**inhoud["original"]["answers"], **inhoud["confirmed_additions"]["answers"]}
    if open_velden(samen):
        fouten.append(f"{gezin}: bij 'confirmed' staat nog open: {open_velden(samen)}")
r("src/kinderboek/profiles/__init__.py", '''  noemt de verplichte vragen die gesteld worden en geen antwoord hebben, in de volgorde van het contract. Ontbreekt
  ook het ene persoonlijke antwoord dat een verhaal nodig heeft, dan staat daarachter één tekst met de vragen
  waaruit te kiezen is: ``"laughs_about|catchphrase|feelings_observation"``. De ontbrekende bevestiging (vraag 19)
  staat er niet bij: dat is geen antwoord.
''', '''  noemt de verplichte vragen die gesteld worden en geen antwoord hebben, in de volgorde van het contract. Een veld van
  een kaart (``person.hair_color``) staat er één keer, ook als het bij meer kaarten ontbreekt. Ontbreekt ook het ene
  persoonlijke antwoord dat een verhaal nodig heeft, dan staat daarachter één tekst met de vragen waaruit te kiezen
  is: ``"laughs_about|catchphrase|feelings_observation|parent_expected_reaction"``. De ontbrekende bevestiging
  (vraag 19) staat er niet bij: dat is geen antwoord.
''')
r(P, '''#: Eén van deze drie heeft een verhaal nodig (minimum_for_story); zo staat dat in ``open_fields``.
ONE_OF = "laughs_about|catchphrase|feelings_observation"
''', '''#: Eén van deze vier heeft een verhaal nodig (minimum_for_story); zo staat dat in ``open_fields``.
ONE_OF = "laughs_about|catchphrase|feelings_observation|parent_expected_reaction"
''')
r(P, '''def counts(key: str, answers: dict) -> bool:
    """Heeft deze vraag een antwoord? 'Weten we nog niet' telt alleen waar de standaard het goedvindt."""
    state = answers.get(key, {"state": "not_answered"})["state"]
''', '''def on_cards(key: str, answers: dict) -> list[dict]:
    """De antwoorden op een veld van een kaart (``person.*``, ``pet.*``), één per kaart. Bij 'kaal' en 'hoofddoek' is de
    haarkleur niet nodig."""
    kind, part_name = key.split(".")
    value = answers.get({"person": "family_members", "pet": "pet"}[kind], {}).get("value") or []
    found = []
    for card in value if isinstance(value, list) else [value]:
        looks = card.get("appearance", {})
        if key == "person.hair_color" and looks.get("hair_style", {}).get("value") in ("bald", "headscarf"):
            continue
        if part_name in ("relation", "species"):  # een onderdeel van de kaart zelf: de vormcontrole eist het al
            found.append({"state": "answered" if card.get(part_name) else "not_answered"})
        else:
            found.append(looks.get(part_name, {"state": "not_answered"}))
    return found


def counts(key: str, answers: dict) -> bool:
    """Heeft deze vraag een antwoord? 'Weten we nog niet' telt alleen waar de standaard het goedvindt."""
    if CONTRACT["fields"][key].get("card_only"):
        return all(counts_as_answer(key, answer["state"]) for answer in on_cards(key, answers))
    return counts_as_answer(key, answers.get(key, {"state": "not_answered"})["state"])


def counts_as_answer(key: str, state: str) -> bool:
''')
r(P, '''        if (field["required"] or key in minimum["all_of"])
        and not field.get("card_only")
        and asked(''', '''        if (field["required"] or key in minimum["all_of"])
        and asked(''')
r(P, '''            if field["required"] and not field.get("card_only") and asked(field.get("ask_when"), answers):
''', '''            if field["required"] and asked(field.get("ask_when"), answers):
''')
r(P, '''    assert open_fields(answers) == [ONE_OF]


def test_routes_match_the_standard() -> None:
''', '''    assert open_fields(answers) == [ONE_OF]
    # Eén kaart zonder kapsel is genoeg; bij een kaal hoofd is de haarkleur niet nodig, bij de rest wel.
    answers = json.loads(json.dumps(answers_of("levi")))
    papa, opa = answers["family_members"]["value"][1:]
    del papa["appearance"]["hair_style"], papa["appearance"]["hair_color"], opa["appearance"]["hair_color"]
    opa["appearance"]["hair_style"] = {"state": "answered", "value": "bald"}
    assert open_fields(answers) == ["person.hair_color", "person.hair_style"]
    papa["appearance"].update(hair_style={"state": "answered", "value": "headscarf"})
    assert open_fields(answers) == []
    pet = json.loads(json.dumps(answers_of("sophie")))
    del pet["pet"]["value"]["appearance"]["size"]
    assert open_fields(pet) == ["pet.size"]


def test_routes_match_the_standard() -> None:
''')

# ---------------------------------------------------------------------------- (c) twee stijlvoorbeelden
Y = STD + "style_profile@0.1.json"
r(Y, '''   "style_master": "VIS-S02",
''', '''   "style_master": "VIS-S02",
   "style_master_close": "VIS-S03",
''')
r(Y, '''    "use": "whole_room",
''', '''    "use": "whole_room",
    "master": "VIS-S02",
''')
r(Y, '''    "use": "closer",
''', '''    "use": "closer",
    "master": "VIS-S03",
''')
r(S, '''    assert [(item["example"], item["use"]) for item in data["examples"]] == [
        ("Noah, pagina 1", "whole_room"), ("Noah, pagina 3", "closer"),
    ]
''', '''    assert [(item["example"], item["use"], item["master"]) for item in data["examples"]] == [
        ("Noah, pagina 1", "whole_room", "VIS-S02"), ("Noah, pagina 3", "closer", "VIS-S03"),
    ]
''')
r(S, '''    assert data["masters"] == {"style_master": "VIS-S02", "layout_master": "VIS-L02"}
    assert "nieuwe sleutels VIS-S02 en VIS-L02" in STANDARD
''', '''    # Eén merkmaster is één bestand. De standaard noemt twee voorbeeldplaten (pagina 1 en 3), dus er is een derde sleutel bij.
    assert data["masters"] == {
        "style_master": "VIS-S02", "style_master_close": "VIS-S03", "layout_master": "VIS-L02",
    }
    assert "nieuwe sleutels VIS-S02 en VIS-L02" in STANDARD
''')
F = "src/kinderboek/core/references.py"
r(F, "één versie vrijgegeven: een nieuwe vrijgave trekt de vorige in, in dezelfde transactie. Er zijn vier bekende\nsleutels:\n",
  "één versie vrijgegeven: een nieuwe vrijgave trekt de vorige in, in dezelfde transactie. Er zijn vijf bekende\nsleutels:\n")
r(F, '''- VIS-S02 (stijl) en VIS-L02 (layout) gelden sinds Standaard V2. Het zijn de Noah-platen **zonder tekst**. De
  beeld-AI tekent nooit letters, want de code zet de tekst; een voorbeeld waar al letters in staan, lokt dat
  juist uit.
''', '''- VIS-S02 (stijl van een hele kamer), VIS-S03 (stijl van dichterbij) en VIS-L02 (layout) gelden sinds Standaard V2.
  Het zijn de Noah-platen **zonder tekst**. De beeld-AI tekent nooit letters, want de code zet de tekst; een
  voorbeeld waar al letters in staan, lokt dat juist uit. De standaard noemt twee stijlvoorbeelden (pagina 1 en
  pagina 3), en één sleutel is altijd één bestand: vandaar S02 en S03.
''')
r(F, "klopt. Een S02 of L02 wordt nooit als S01 of L01 uitgegeven, en andersom ook niet.", "klopt. Een S02, S03 of L02 wordt nooit als S01 of L01 uitgegeven, en andersom ook niet.")
r(F, "- een bekende sleutel heeft een vaste rol (VIS-S01 en VIS-S02 stijl, VIS-L01 en VIS-L02 layout);",
  "- een bekende sleutel heeft een vaste rol (VIS-S01, VIS-S02 en VIS-S03 stijl, VIS-L01 en VIS-L02 layout);")
r(F, '''#: De merkmasters van het merk en hun rol. S02 en L02 gelden sinds Standaard V2 (de Noah-platen zonder tekst);
#: S01 en L01 (spec 03 §4.3) blijven bekend als geschiedenis.
''', '''#: De merkmasters van het merk en hun rol. S02 (een hele kamer), S03 (dichterbij) en L02 gelden sinds Standaard V2
#: (de Noah-platen zonder tekst); S01 en L01 (spec 03 §4.3) blijven bekend als geschiedenis.
''')
r(F, '''    "VIS-S02": "style_master",
''', '''    "VIS-S02": "style_master",
    "VIS-S03": "style_master",
''')
G = "tests/test_references.py"
r(G, '''    """VIS-S02 en VIS-L02 (Standaard V2) komen naast S01 en L01: een eigen sleutel, een vaste rol, een eigen bestand."""
''', '''    """VIS-S02, VIS-S03 en VIS-L02 (Standaard V2) komen naast S01 en L01: eigen sleutel, vaste rol, eigen bestand."""
''')
r(G, '''        "VIS-S02": "style_master",
        "VIS-L02": "layout_master",
''', '''        "VIS-S02": "style_master",
        "VIS-S03": "style_master",
        "VIS-L02": "layout_master",
''')
r(G, 'zip(("navy", "teal", "olive", "maroon"), KNOWN_MASTER_ROLES.items(), strict=True)',
  'zip(("navy", "teal", "olive", "purple", "maroon"), KNOWN_MASTER_ROLES.items(), strict=True)')
r(G, '''    for color, new, old in (("olive", "VIS-S02", "VIS-S01"), ("maroon", "VIS-L02", "VIS-L01")):
''', '''    for color, new, old in (
        ("olive", "VIS-S02", "VIS-S01"), ("maroon", "VIS-L02", "VIS-L01"), ("olive", "VIS-S02", "VIS-S03"),
        ("purple", "VIS-S03", "VIS-S02"),
    ):
''')
r(G, '''    assert len(refs.masters()) == 4
    assert backend.check_integrity() == []


def test_family_portrait_is_always_a_character_reference(''', '''    assert len(refs.masters()) == 5
    assert backend.check_integrity() == []


def test_family_portrait_is_always_a_character_reference(''')
X = "src/kinderboek/engine/context.py"
r(X, '''_MASTER_KEYS = ("style_master", "layout_master")
''', '''_MASTER_KEYS = ("style_master", "style_master_close", "layout_master")
#: Kwam er in ronde 5a bij: de instellingen van een oudere productie hebben haar niet, en blijven zoals ze zijn.
_LATER_MASTER_KEYS = ("style_master_close",)
''')
r(X, '''    masters: Mapping[str, str] = field(default_factory=lambda: {"style_master": "VIS-S02", "layout_master": "VIS-L02"})
''', '''    masters: Mapping[str, str] = field(
        default_factory=lambda: {"style_master": "VIS-S02", "style_master_close": "VIS-S03", "layout_master": "VIS-L02"}
    )
''')
r(X, '''    if not isinstance(masters, Mapping) or set(masters) != set(_MASTER_KEYS):
        raise ValidationError(f"masters in de instellingen heeft precies de sleutels {', '.join(_MASTER_KEYS)}.")
    return {key: _require_name(masters[key], f"masters[{key!r}]") for key in _MASTER_KEYS}
''', '''    known = set(_MASTER_KEYS)
    if not isinstance(masters, Mapping) or not known - set(_LATER_MASTER_KEYS) <= set(masters) <= known:
        raise ValidationError(f"masters in de instellingen heeft precies de sleutels {', '.join(_MASTER_KEYS)}.")
    return {key: _require_name(masters[key], f"masters[{key!r}]") for key in _MASTER_KEYS if key in masters}
''')
Z = "tests/test_context.py"
r(Z, '''        assert dict(config.masters) == {"style_master": "VIS-S02", "layout_master": "VIS-L02"}
''', '''        assert dict(config.masters) == {
            "style_master": "VIS-S02", "style_master_close": "VIS-S03", "layout_master": "VIS-L02",
        }
''')
r(Z, '''        ({**data, "masters": {"style_master": "VIS-S01"}}, "masters"),
''', '''        ({**data, "masters": {"style_master": "VIS-S01"}}, "masters"),
        ({**data, "masters": {**data["masters"], "style_master_far": "VIS-S04"}}, "masters"),
        ({**data, "masters": {"style_master_close": "VIS-S03", "layout_master": "VIS-L02"}}, "masters"),
''')
r(ONTWERP, '''    masters: Mapping[str, str] = field(default_factory=lambda: {"style_master": "VIS-S02", "layout_master": "VIS-L02"})
''', '''    masters: Mapping[str, str] = field(default_factory=lambda: {
        "style_master": "VIS-S02", "style_master_close": "VIS-S03", "layout_master": "VIS-L02"})   # S02 hele kamer, S03 dichterbij
''')
r(ONTWERP, '''  de masters `VIS-S02` en `VIS-L02`, en waar elk voorbeeld voor dient: Noah pagina 1 voor een hele kamer, pagina 3 voor dichterbij.
''', '''  de masters, en waar elk voorbeeld voor dient: Noah pagina 1 voor een hele kamer (`VIS-S02`), pagina 3 voor dichterbij
  (`VIS-S03`), en `VIS-L02` voor de opmaak.
''')
r(ONTWERP, '''- **Masters:** `KNOWN_MASTER_ROLES` krijgt `VIS-S02` (stijl) en `VIS-L02` (opmaak) erbij. Er is één verschil met S01 en L01: het
  zijn de Noah-platen zonder tekst. Een bestand van S01 of L01 kan geen S02 of L02 zijn, en omgekeerd (dat regelt
''', '''- **Masters:** `KNOWN_MASTER_ROLES` krijgt `VIS-S02` (stijl van een hele kamer), `VIS-S03` (stijl van dichterbij) en `VIS-L02`
  (opmaak) erbij. De standaard noemt twee stijlvoorbeelden en één sleutel is één bestand; daarom zijn het er twee. Het
  zijn de Noah-platen zonder tekst. Een bestand van S01 of L01 kan geen S02, S03 of L02 zijn, en omgekeerd (dat regelt
''')
r(ONTWERP, '''masters `VIS-S02` en
  `VIS-L02`; `aspect_ratio` 2:1.''', '''masters `VIS-S02`,
  `VIS-S03` en `VIS-L02`; `aspect_ratio` 2:1.''')

# ---------------------------------------------------------------------------- de vastgelegde hashes
def canoniek(waarde) -> str:
    return json.dumps(waarde, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def vervang_hash(testbestand: str, naam: str, databestand: str, *, met_standaard: bool) -> None:
    """Zet de nieuwe sha256 in de test. ``Standard.sha256`` gaat over de inhoud, de tweede over de bytes."""
    oude_bytes = hashlib.sha256(oud_van[databestand].encode("utf-8")).hexdigest()
    nieuwe_bytes = hashlib.sha256(teksten[databestand].encode("utf-8")).hexdigest()
    r(testbestand, f'"{oude_bytes}"', f'"{nieuwe_bytes}"')
    if met_standaard:  # sha256_json van het hele bestand (core/canonical.py)
        oude, nieuwe = (hashlib.sha256(canoniek(json.loads(van[databestand])).encode("utf-8")).hexdigest()
                        for van in (oud_van, teksten))
        r(testbestand, f'"{oude}"', f'"{nieuwe}"')


vervang_hash(S, "intake_contract@1.2", K, met_standaard=True)
vervang_hash(S, "style_profile@0.1", Y, met_standaard=True)
vervang_hash(T, "rooms@0.1", R, met_standaard=True)
for gezin in ("sophie", "noah", "emma", "lucas", "levi", "mila"):
    if teksten[f"{PROF}{gezin}.json"] != oud_van[f"{PROF}{gezin}.json"]:
        vervang_hash(P, gezin, f"{PROF}{gezin}.json", met_standaard=False)

print(f"{len(teksten)} bestanden, {len(fouten)} fout")
for regel in fouten:
    print(" -", regel)
if SCHRIJF and not fouten:
    for bestand, tekst in teksten.items():
        if tekst != oud_van[bestand]:
            (WORTEL / bestand).write_text(tekst, encoding="utf-8")
            print("geschreven:", bestand)
raise SystemExit(1 if fouten else 0)
