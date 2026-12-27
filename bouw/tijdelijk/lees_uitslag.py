"""De uitslag van een pakketworkflow leesbaar maken. Gebruik: python3 -I lees_uitslag.py <task .output of journal.jsonl>"""
import json, sys
p = sys.argv[1]; t = open(p, encoding="utf-8").read()
if p.endswith(".jsonl"):
    rijen = [json.loads(r) for r in t.splitlines() if r.strip()]
    uit = [r for r in rijen if r.get("type") == "result"]
    d = uit[-1].get("result", uit[-1]) if uit else {}
    if isinstance(d, str): d = json.loads(d)
    v = d
else:
    d = json.loads(t[t.index("{"):]); d = d.get("result", d); v = d["verdict"]
    print("unit", d.get("unit"), "| approved", d.get("approved"), "| rounds", d.get("rounds"))
print("verdict:", v.get("verdict"), "| commit:", v.get("commit"))
for k in ("findings", "could_not_verify", "suite_results", "test_changes_review", "verified_ok"):
    x = v.get(k)
    print("\n==", k); print(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=1))
