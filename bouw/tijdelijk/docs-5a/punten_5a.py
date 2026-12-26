"""bouw/kleine-punten.json bijwerken na ronde 5a. Gebruik: python3 -I punten_5a.py <map> [--schrijf] ; nieuwe punten in punten-nieuw.json"""
import json, sys
from pathlib import Path
HIER = Path(__file__).resolve().parent
pad = Path(sys.argv[1]) / "bouw/kleine-punten.json"
ruw = pad.read_text(encoding="utf-8")
punten = json.loads(ruw)
OPGELOST = {
    "ST-M1": "opgelost in ronde 5a (V2-STD): een te lange lijst wordt niet meer nagelopen en dubbele verwijzingen worden met een set gevonden",
    "ST-M2": "opgelost in ronde 5a (V2-STD): een half teken is een Nederlandse vormfout",
    "ST-M3": "opgelost bij het samenvoegen van ronde 4 (.gitattributes); ronde 5a voegde profiles/data/1.2 toe",
    "ST-M4": "grotendeels opgelost in ronde 5a (V2-STD): StandardSet.get geeft een eigen kopie; via .standards[key] kan het nog",
    "ST-M5": "opgelost in ronde 5a (V2-STD): een kaart-id kan geen vraagsleutel zijn",
    "ST-M6": "opgelost in ronde 5a (V2-STD): contract_version moet tekst zijn, met een duidelijke melding",
}
gevonden = set()
for punt in punten:
    if punt.get("id") in OPGELOST:
        punt["state_after_gate"] = OPGELOST[punt["id"]]; gevonden.add(punt["id"])
print("bijgewerkt:", sorted(gevonden), "| ontbreekt:", sorted(set(OPGELOST) - gevonden))
nieuw_pad = HIER / "punten-nieuw.json"
nieuw = json.loads(nieuw_pad.read_text(encoding="utf-8")) if nieuw_pad.exists() else []
bestaand = {p.get("id") for p in punten}
dubbel = [p["id"] for p in nieuw if p["id"] in bestaand]
assert not dubbel, dubbel
punten.extend(nieuw)
inspringing = 1 if ruw.startswith("[\n {") else 2
tekst = json.dumps(punten, ensure_ascii=False, indent=inspringing) + ("\n" if ruw.endswith("\n") else "")
print("punten:", len(bestaand), "->", len(punten), "| eerste regels gelijk van vorm:", ruw[:20].split("\n")[:2] == tekst[:20].split("\n")[:2])
if "--schrijf" in sys.argv:
    pad.write_text(tekst, encoding="utf-8"); print("geschreven")
