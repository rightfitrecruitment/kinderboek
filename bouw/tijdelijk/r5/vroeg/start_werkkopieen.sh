#!/usr/bin/env bash
# Ronde 5: werkkopieën maken vanaf <BASIS>, met het halve werk erin voor zover het past.
# Gebruik: bash start_werkkopieen.sh <BASIS> [--proef] [pakketten]    (--proef: alleen nakijken wat past)
# Zonder pakketten: alle zes. EF, E-IN, E-VIS1 en O1 hebben V2-OPM niet nodig en kunnen eerder beginnen:
#   bash start_werkkopieen.sh wt/r5-basis EF E-IN E-VIS1 O1
set -euo pipefail
BASIS=$1; shift; PROEF=; if [ "${1:-}" = "--proef" ]; then PROEF=$1; shift; fi
PAKKETTEN=("$@"); [ $# -gt 0 ] || PAKKETTEN=(EF E-IN E-STORY1 E-VQA E-VIS1 O1)
REPO=/home/user/kinderboek; WERK=/tmp/claude-0/s/145802736819/scratchpad/werk; HALF=$REPO/bouw/rondes/r5/half-werk
UIT=/tmp/claude-0/s/145802736819/scratchpad/r5/patches; mkdir -p "$UIT"
PROEFWT=$WERK/wt/r5-proef
git -C "$REPO" worktree add -q --detach "$PROEFWT" "$BASIS"
trap 'git -C "$REPO" worktree remove --force "$PROEFWT"' EXIT
declare -A NAAM=([EF]=r5-ef [E-IN]=r5-e-in [E-STORY1]=r5-e-story1 [E-VQA]=r5-e-vqa [E-VIS1]=r5-e-vis1 [O1]=r5-o1)
for ID in "${PAKKETTEN[@]}"; do
  python3 - "$HALF/$ID.patch" "$PROEFWT" "$UIT/$ID.patch" <<'P'
import subprocess, sys, tempfile, pathlib, re
bron, wt, uit = sys.argv[1:4]
tekst = pathlib.Path(bron).read_text(encoding="utf-8")
delen = re.split(r"(?m)^(?=diff --git )", tekst)
kop, delen = delen[0], delen[1:]
goed, weg = [], []
for d in delen:
    naam = re.match(r"diff --git a/(\S+) b/", d).group(1)
    r = subprocess.run(["git", "-C", wt, "apply", "--check", "--whitespace=nowarn", "-"], input=d.encode(), capture_output=True)
    (goed if r.returncode == 0 else weg).append((naam, d))
pathlib.Path(uit).write_text(kop + "".join(d for _, d in goed), encoding="utf-8")
print(pathlib.Path(bron).stem, "past:", len(goed), "bestanden | past niet:", [n for n, _ in weg] or "geen")
P
done
[ "$PROEF" = "--proef" ] && exit 0
for ID in "${PAKKETTEN[@]}"; do [ -n "${NAAM[$ID]:-}" ] || { echo "ONBEKEND PAKKET: $ID" >&2; exit 2; }; done
cd "$REPO"
for ID in "${PAKKETTEN[@]}"; do
  bash bouw/hulp/maak_werkkopie.sh "$WERK" "${NAAM[$ID]}" "wt/${NAAM[$ID]}" "$BASIS" "$UIT/$ID.patch"
  "$WERK/wt/${NAAM[$ID]}/.venv/bin/python" -m pip install -q pytest-xdist
done
