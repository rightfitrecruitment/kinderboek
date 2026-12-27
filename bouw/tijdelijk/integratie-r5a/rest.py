"""Maakt van de volledige opdracht (vier merges) de opdracht voor het laatste stuk: alleen V2-OPM. Gebruik: rest.py <waarden.json> [--schrijf]"""
import json, sys
from pathlib import Path
S=Path("/tmp/claude-0/s/145802736819/scratchpad/integratie-r5a"); R=Path("/home/user/kinderboek/bouw/rondes/r5a/integratie.txt")
W=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")); t=R.read_text(encoding="utf-8")
def v(oud,nieuw):
    global t
    assert t.count(oud)==1,(t.count(oud),oud[:90]); t=t.replace(oud,nieuw)
v("The four packages, in merge order:\n",f"""WHERE THIS INTEGRATION STARTS. Three of the four packages were approved earlier than the fourth, so the lead merged them already, one by one in the order below, each time followed by the full suite: V2-STD (merge {W['M1']}, {W['S1']}), V2-KERN (merge {W['M2']}, {W['S2']}), V2-BEELD (merge {W['M3']}, {W['S3']}). There were no conflicts. The changes of the lead are in two commits after that: (a)-(c) in 619d81f and the repairs (d) in {W['L']}; an independent verifier (not the lead) judged and committed them, with the full suite {W['SL']}; the report is in the file with reports. ONLY V2-OPM IS LEFT FOR YOU TO MERGE; after that come the integration edits below. Round 5 has already started on a branch of its own (wt/r5-basis and wt/r5-*): that is not part of this integration, do not merge or change it. For the coherence checker nothing changes: the subject is the WHOLE of round 5a, also what was merged earlier.

The four packages, in merge order:
""")
open_=[k for k in ("four merges",) if k in t]
print("nog te bekijken:",open_, "| woorden", len(t.split()))
L=json.loads((S/"launch.json").read_text(encoding="utf-8"))
L["branches"]=[b for b in L["branches"] if b["id"]=="V2-OPM"]
L["stand"]="READ FIRST, COMPLETELY: /tmp/claude-0/s/145802736819/scratchpad/integratie-r5a/stand-rest.txt (the full order for this integration: what is already merged, what you still merge, what the coherence checker has to look at, how to run the suites in parallel and the exact attribution lines for commit messages). After that docs/STANDAARD-V2.md (it takes precedence over everything older) and chapter 17 of docs/ONTWERP-PRODUCTIE-ENGINE.md."
if "--schrijf" in sys.argv:
    (S/"stand-rest.txt").write_text(t,encoding="utf-8"); (S/"launch-rest.json").write_text(json.dumps(L,ensure_ascii=False,indent=1),encoding="utf-8"); print("geschreven")
