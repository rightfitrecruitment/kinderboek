"""De startcommit van ronde 6 (door de hoofdsessie): kleine wijzigingen in gedeelde bestanden, vóór de bouwers.

Gebruik: python3 -I basiscommit.py <map van de code> [--schrijf]
Pas uitvoeren als ronde 5 is samengevoegd. Elke vervanging moet precies één keer passen.
"""
import sys
from pathlib import Path

WORTEL = Path(sys.argv[1])
V = []


def v(bestand, oud, nieuw):
    V.append((bestand, oud, nieuw))


# De route 'portrait' (ontwerp §18.12). De lijst loopt van zwaar naar licht en bij twijfel geldt de eerste. Deze route is de
# duurste (ze schildert het hele boek opnieuw) en mag bij twijfel juist nooit worden gekozen: daarom staat ze achteraan.
v("src/kinderboek/core/taxonomy.py", '''    "cover_choice": "Andere kaft kiezen",
    "system": "Over de werkwijze (verbeterkandidaat)",
''', '''    "cover_choice": "Andere kaft kiezen",
    # De duurste weg: het hele boek wordt opnieuw geschilderd. Daarom achteraan: bij twijfel geldt nooit deze (§18.12).
    "portrait": "Gezinsportret of voorbeeld opnieuw maken",
    "system": "Over de werkwijze (verbeterkandidaat)",
''')
v("tests/test_schema_production.py", '''    # Van zwaar naar licht (ontwerp §5.9): bij twijfel geldt de eerste.
    assert list(t.FEEDBACK_ROUTES) == [
        "text",
        "brief_change",
        "cover_image",
        "image_only",
        "layout",
        "cover_choice",
        "system",
    ]
''', '''    # Van zwaar naar licht (ontwerp §5.9): bij twijfel geldt de eerste. 'portrait' (§18.12) staat achteraan: die is het
    # duurst en wordt bij twijfel nooit gekozen.
    assert list(t.FEEDBACK_ROUTES) == [
        "text",
        "brief_change",
        "cover_image",
        "image_only",
        "layout",
        "cover_choice",
        "portrait",
        "system",
    ]
''')

fout = 0
teksten = {}
for bestand, oud, nieuw in V:
    tekst = teksten.setdefault(bestand, (WORTEL / bestand).read_text(encoding="utf-8"))
    n = tekst.count(oud)
    if n != 1:
        fout += 1
        print(f"PAST NIET ({n}x) {bestand}: {oud[:90]!r}")
        continue
    teksten[bestand] = tekst.replace(oud, nieuw)
print(len(V), "vervangingen,", fout, "fout")
if "--schrijf" in sys.argv and not fout:
    for bestand, tekst in teksten.items():
        (WORTEL / bestand).write_text(tekst, encoding="utf-8")
    print("geschreven:", ", ".join(teksten))
