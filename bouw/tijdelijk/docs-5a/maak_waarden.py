"""Alle cijfers voor de documentatie na ronde 5a in één keer verzamelen (alleen gemeten waarden).

Gebruik: python3 -I maak_waarden.py <map> <log volledige tests> <log geparkeerde tests> <teksten.json> <waarden.json>
teksten.json: wat een mens schrijft (DATUM_LANG, DATUM_KORT, SAMENHANG, MODELWISSEL, RONDE_5A_STAND, NOOT_OPM, RONDES_*).
"""
import json, re, subprocess, sys, tempfile
from pathlib import Path
HIER = Path(__file__).resolve().parent
boom, log_vol, log_park, teksten, uit = sys.argv[1:6]
git = lambda *a: subprocess.run(["git", "-C", boom, *a], capture_output=True, text=True, check=True).stdout.strip()
def telling(pad):
    regel = [r for r in Path(pad).read_text(encoding="utf-8").splitlines() if re.search(r"\d+ passed", r)][-1]
    return {soort: int(n) for n, soort in re.findall(r"(\d+) (passed|failed|error|errors|xfailed|xpassed|skipped|warnings?)", regel)}, regel
vol, regel_vol = telling(log_vol); park, regel_park = telling(log_park)
for naam, t in (("volledig", vol), ("geparkeerd", park)):
    assert not t.get("failed") and not t.get("error") and not t.get("errors"), (naam, t)
assert not park.get("xpassed"), park
with tempfile.NamedTemporaryFile(suffix=".json") as f:
    subprocess.run([sys.executable, "-I", str(HIER / "groepen.py"), boom, f.name], check=True, stdout=subprocess.DEVNULL)
    som = json.load(open(f.name))["som"]
assert som["totaal"] == vol["passed"] + vol.get("skipped", 0), (som["totaal"], vol)
OUD = 1435  # volledige tests vóór ronde 5a (commit 4c3c3a6, zelf gemeten)
w = {"N_TOTAAL": vol["passed"], "N_NIEUW": vol["passed"] - OUD, "PARK_OK": park["passed"], "PARK_X": park["xfailed"],
     "G_BEVEILIGING": som["beveiliging"], "G_OPSLAG": som["opslag"], "G_OPMAAK": som["opmaak"], "G_SCHERMEN": som["schermen"],
     "G_RONDE4": som["ronde4"], "G_STANDAARDEN": som["standaarden"], "G_V2": som["v2"], "G_DIENSTEN": som["diensten"],
     "G_BOUWREGELS": som["bouwregels"]}
w["ENGINE_VERSION"] = int(re.search(r"^ENGINE_VERSION\s*(?::\s*\w+\s*)?=\s*(\d+)", (Path(boom) / "src/kinderboek/engine/book.py").read_text(encoding="utf-8"), re.M)[1])
kort = lambda ref: git("rev-parse", "--short=7", ref)
for sleutel, tak in (("COMMIT_STD", "wt/r5a-std"), ("COMMIT_KERN", "wt/r5a-kern"), ("COMMIT_BEELD", "wt/r5a-beeld"), ("COMMIT_OPM", "wt/r5a-opm")):
    w[sleutel] = kort(tak); assert subprocess.run(["git", "-C", boom, "merge-base", "--is-ancestor", tak, "HEAD"]).returncode == 0, tak
w["COMMIT_INTEGRATIE"] = f"`{kort('HEAD')}`"
w["NOOT_KERN"] = (HIER / "noot_kern.md").read_text(encoding="utf-8").strip()
mens = json.loads(Path(teksten).read_text(encoding="utf-8"))
nodig = set(json.loads((HIER / "waarden-proef.json").read_text(encoding="utf-8")))
w.update(mens)
if (HIER / "noot_opm.md").exists(): w["NOOT_OPM"] = (HIER / "noot_opm.md").read_text(encoding="utf-8").strip()
print("volledig  :", regel_vol); print("geparkeerd:", regel_park)
print("ontbreekt nog:", sorted(nodig - set(w)), "| onbekend:", sorted(set(w) - nodig))
Path(uit).write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding="utf-8"); print(json.dumps({k: v for k, v in w.items() if not k.startswith("NOOT")}, ensure_ascii=False))
