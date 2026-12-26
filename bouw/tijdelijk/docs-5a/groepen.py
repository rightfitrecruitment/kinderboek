"""Tel de tests per groep, zoals de README ze noemt. Gebruik: python3 -I groepen.py <boom> [uitvoer.json]"""
import json, re, subprocess, sys, collections, os
boom = sys.argv[1]
uit = subprocess.run([f"{boom}/.venv/bin/python", "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "--ignore=tests/adversarial"],
                     cwd=boom, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": "src"}).stdout
per = collections.Counter(re.match(r"tests/([^:]+)::", r).group(1) for r in uit.splitlines() if "::" in r)
groepen = {
    "beveiliging": r"test_integrity_.*|test_schema_production\.py",
    "opslag": r"test_(backend_files|bible|book_reviews|books|db|images|persistence|prompts|reviews|scenes)\.py",
    "opmaak": r"test_engine_.*",
    "schermen": r"test_ui.*",
    "ronde4": r"test_(production|production_recovery|intake|references|qa|artifacts|context|pipeline)\.py",
    "standaarden": r"test_(standards|profiles)\.py",
    "diensten": r"test_services_.*",
    "bouwregels": r"test_(layers|interfaces|coherence_round4)\.py",
    "v2": r"test_(plates|rooms|rooms_core|profiles_v2|standards_v2|v2_.*|coherence_round5a)\.py",
}
som, gebruikt = {}, set()
for naam, patroon in groepen.items():
    leden = [f for f in per if re.fullmatch(patroon, f)]
    dubbel = gebruikt & set(leden)
    assert not dubbel, dubbel
    gebruikt |= set(leden); som[naam] = sum(per[f] for f in leden)
rest = set(per) - gebruikt
som["totaal"] = sum(per.values()); som["integrity"] = sum(n for f, n in per.items() if f.startswith("test_integrity_"))
print(json.dumps({"som": som, "zonder groep": sorted(rest)}, indent=1))
assert sum(v for k, v in som.items() if k not in ("totaal", "integrity")) + sum(per[f] for f in rest) == som["totaal"]
if len(sys.argv) > 2: json.dump({"som": som, "per": per}, open(sys.argv[2], "w"), indent=1)
