#!/bin/bash
# Maakt wt/r5-basis van de gecontroleerde commits op wt/r5a-lead, met de opdrachten voor de vroege start erbij.
# Gebruik: basis.sh <commit van de basiscommit> <map met waarden.json>
set -euo pipefail
S=/tmp/claude-0/s/145802736819/scratchpad; REPO=/home/user/kinderboek; WT=$S/werk/wt/r5-basis; B=$1; W=$2
cd "$REPO"; git branch wt/r5-basis "$B"; git worktree add -q "$WT" wt/r5-basis; cd "$WT"; ln -s "$REPO/.venv" .venv
R=bouw/rondes/r5
cp $S/r5/vroeg/start_werkkopieen.sh $R/start_werkkopieen.sh
cp $S/r5/vroeg/integratie.txt $R/integratie.txt
cp $S/r5/vroeg/stand-concept.txt $R/stand-concept.txt
python3 -I $S/r5/samenvatting_5a.py "$WT" "$W" $S/r5/vroeg/stand-vroeg-concept.txt "$WT/$R/stand-vroeg.txt" --schrijf | tail -3
git status --short
