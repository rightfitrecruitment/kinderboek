#!/usr/bin/env bash
# Ronde 6: vijf werkkopieën maken vanaf <BASIS>. E-ART komt later, vanaf de goedgekeurde tak van E-REF.
# Gebruik: bash start_werkkopieen.sh <BASIS>        (de eerste vijf)
#          bash start_werkkopieen.sh --art           (E-ART, als wt/r6-e-ref is goedgekeurd)
set -euo pipefail
REPO=/home/user/kinderboek; WERK=/tmp/claude-0/s/145802736819/scratchpad/werk
cd "$REPO"
if [ "$1" = "--art" ]; then BASIS=wt/r6-e-ref; NAMEN="r6-e-art"; else BASIS=$1; NAMEN="r6-e-brief r6-e-story2 r6-e-ref r6-e-book r6-e-fb"; fi
for NAAM in $NAMEN; do
  bash bouw/hulp/maak_werkkopie.sh "$WERK" "$NAAM" "wt/$NAAM" "$BASIS"
  "$WERK/wt/$NAAM/.venv/bin/python" -m pip install -q pytest-xdist
done
