"""Welke namen uit de opdrachten bestaan niet in de proefsamenvoeging? Gebruik: python3 -I namen.py <map met opdrachten> <boom> [<extra boom of patchmap> ...]"""
import re, sys, collections
from pathlib import Path
opdr, boom, extra = Path(sys.argv[1]), Path(sys.argv[2]), [Path(p) for p in sys.argv[3:]]
bron = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for m in ("src", "tests") for p in (boom / m).rglob("*") if p.suffix in (".py", ".json", ".sql"))
elders = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for e in extra for p in ([e] if e.is_file() else e.rglob("*")) if p.is_file() and p.suffix in (".patch", ".json", ".txt", ".md", ".py"))
woorden_bron, woorden_elders = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]+", bron)), set(re.findall(r"[A-Za-z_][A-Za-z0-9_]+", elders))
waar = collections.defaultdict(set)
for p in sorted(opdr.glob("*")):
    if p.suffix not in (".txt", ".json") or p.name.startswith(("launch", "stand")): continue
    for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]*_[A-Za-z0-9_]+", p.read_text(encoding="utf-8")):
        if w not in woorden_bron and not w.startswith("test_"): waar[w].add(p.stem)
for w, ps in sorted(waar.items(), key=lambda t: (sorted(t[1]), t[0])):
    print(f"{w:42s} {'(elders genoemd)' if w in woorden_elders else 'NERGENS':17s} {', '.join(sorted(ps))}")
print(len(waar))
