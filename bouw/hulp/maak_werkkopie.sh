#!/usr/bin/env bash
# Maakt een git-worktree met een eigen virtualenv voor één pakket, en past zo nodig het halve werk toe.
#
# Gebruik (in Git Bash op Windows, of in een terminal op Mac/Linux), vanuit de hoofdmap van de repository:
#   bash bouw/hulp/maak_werkkopie.sh <werkmap> <naam> <tak> <basis-commit> [patch]
# Voorbeeld:
#   bash bouw/hulp/maak_werkkopie.sh C:/kb/werk r5-ef wt/r5-ef HEAD bouw/rondes/r5/half-werk/EF.patch
#
# De werkkopie komt in <werkmap>/wt/<naam>. Het halve werk (patch) blijft ongecommit: de bouwer leest het eerst.
# De patch: een pad vanaf de hoofdmap van de repository, of een absoluut pad.
# Python: zet PYTHON (bijvoorbeeld PYTHON="py -3.13", of het volledige pad naar python.exe, ook met spaties)
# als de juiste versie niet vanzelf wordt gevonden.
set -euo pipefail
if [ $# -lt 4 ]; then
  echo "Gebruik: bash bouw/hulp/maak_werkkopie.sh <werkmap> <naam> <tak> <basis-commit> [patch]" >&2
  exit 2
fi
WERKMAP=$1; NAAM=$2; TAK=$3; BASIS=$4; PATCH=${5:-}
REPO=$(git rev-parse --show-toplevel)
cd "$REPO"
# Een relatieve werkmap geldt vanaf de hoofdmap; daarna rekent alles met absolute paden (ook na 'cd' naar de werkkopie).
case "$WERKMAP" in /*|[A-Za-z]:[\\/]*) ;; *) WERKMAP=$PWD/$WERKMAP ;; esac
WT="$WERKMAP/wt/$NAAM"
LOG="$WERKMAP/wt/$NAAM-pip.log"
PATCHFILE=
if [ -n "$PATCH" ]; then
  case "$PATCH" in /*|[A-Za-z]:[\\/]*) PATCHFILE=$PATCH ;; *) PATCHFILE=$REPO/$PATCH ;; esac
fi
if [ -e "$WT" ]; then echo "BESTAAT AL: $WT" >&2; exit 1; fi
if [ -n "$PATCHFILE" ] && [ ! -f "$PATCHFILE" ]; then echo "PATCH NIET GEVONDEN: $PATCHFILE" >&2; exit 1; fi
mkdir -p "$WERKMAP/wt"

# Een Python van minstens 3.11 zoeken (op Windows is "python3" soms alleen een verwijzing naar de Store).
# PY is een lijst woorden: "py -3" blijft twee woorden, een pad met spaties blijft één woord.
# Op Windows eerst 3.13 via de py-launcher (daarmee is alles getest), anders de nieuwste 3.x.
if [ -n "${PYTHON:-}" ]; then
  if [ -f "$PYTHON" ]; then PY=("$PYTHON"); else read -r -a PY <<< "$PYTHON"; fi
elif command -v py >/dev/null 2>&1 && py -3.13 -c "import sys" >/dev/null 2>&1; then
  PY=(py -3.13)
elif command -v py >/dev/null 2>&1 && py -3 -c "import sys; assert sys.version_info >= (3, 11)" >/dev/null 2>&1; then
  PY=(py -3)
elif command -v python3 >/dev/null 2>&1 && python3 -c "import sys; assert sys.version_info >= (3, 11)" >/dev/null 2>&1; then
  PY=(python3)
else
  PY=(python)
fi
"${PY[@]}" -c "import sys; assert sys.version_info >= (3, 11), sys.version" || { echo "Python 3.11 of nieuwer niet gevonden (zet PYTHON)" >&2; exit 1; }

git -C "$REPO" worktree add -q -b "$TAK" "$WT" "$BASIS"
cd "$WT"
# Eerst de patch (snel), dan pas de virtualenv (traag): past de patch niet, dan stopt het meteen.
if [ -n "$PATCHFILE" ]; then
  git apply --whitespace=nowarn "$PATCHFILE" || {
    echo "PATCH PAST NIET op $BASIS: $PATCHFILE. Opruimen: git worktree remove --force \"$WT\" && git branch -D \"$TAK\"" >&2
    exit 1
  }
fi
"${PY[@]}" -m venv .venv
if [ -x .venv/Scripts/python.exe ]; then VPY=.venv/Scripts/python.exe; else VPY=.venv/bin/python; fi
"$VPY" -m pip install -q -e ".[dev]" > "$LOG" 2>&1 || { echo "PIP MISLUKT: zie $LOG" >&2; exit 1; }
echo "$NAAM $TAK $(git rev-parse --short HEAD) venv=$VPY kinderboek=$("$VPY" -c 'import kinderboek; print(kinderboek.__file__)')"
git status --short
