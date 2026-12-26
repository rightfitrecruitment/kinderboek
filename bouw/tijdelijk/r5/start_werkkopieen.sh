#!/usr/bin/env bash
# Ronde 5: zes werkkopieën maken vanaf <BASIS>, met het halve werk erin voor zover het past.
# Gebruik: bash start_werkkopieen.sh <BASIS> [--proef]    (--proef: alleen nakijken wat past)
set -euo pipefail
BASIS=$1; PROEF=${2:-}
REPO=/home/user/kinderboek; WERK=/tmp/claude-0/s/145802736819/scratchpad/werk; HALF=$REPO/bouw/rondes/r5/half-werk
UIT=/tmp/claude-0/s/145802736819/scratchpad/r5/patches; mkdir -p "$UIT"
PROEFWT=$WERK/wt/r5-proef
git -C "$REPO" worktree add -q --detach "$PROEFWT" "$BASIS"
trap 'git -C "$REPO" worktree remove --force "$PROEFWT"' EXIT
declare -A NAAM=([EF]=r5-ef [E-IN]=r5-e-in [E-STORY1]=r5-e-story1 [E-VQA]=r5-e-vqa [E-VIS1]=r5-e-vis1 [O1]=r5-o1)
for ID in EF E-IN E-STORY1 E-VQA E-VIS1 O1; do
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
cd "$REPO"
for ID in EF E-IN E-STORY1 E-VQA E-VIS1 O1; do
  bash bouw/hulp/maak_werkkopie.sh "$WERK" "${NAAM[$ID]}" "wt/${NAAM[$ID]}" "$BASIS" "$UIT/$ID.patch"
  "$WERK/wt/${NAAM[$ID]}/.venv/bin/python" -m pip install -q pytest-xdist
done
