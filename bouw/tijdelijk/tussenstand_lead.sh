#!/bin/bash
# Reservekopie van de voorbereiding van de hoofdsessie (scripts en teksten uit de werkmap) op een eigen tak.
set -euo pipefail
S=/tmp/claude-0/s/145802736819/scratchpad; H=/home/user/kinderboek; N=hoofdsessie; cd "$H"
IDX=$(mktemp -u "$S/tussenindex.XXXX"); export GIT_INDEX_FILE=$IDX; git read-tree HEAD
cd "$S"; find docs-5a r5 r6 r7 h18 integratie-r5a keten lezer-r6 lezer-r7 -maxdepth 2 -type f \( -name '*.py' -o -name '*.md' -o -name '*.txt' -o -name '*.json' -o -name '*.js' -o -name '*.sh' \) -size -300k ! -path '*/patches/*' ! -path '*/tijd/*' ! -path '*/uit*/*' ! -path '*/probes/*' 2>/dev/null > logs/lead-lijst.txt || true
ls *.sh *.py 2>/dev/null >> logs/lead-lijst.txt || true
while read -r f; do B=$(git -C "$H" hash-object -w "$S/$f"); git -C "$H" update-index --add --cacheinfo "100644,$B,bouw/tijdelijk/$f"; done < logs/lead-lijst.txt
cd "$H"; T=$(git write-tree); unset GIT_INDEX_FILE; rm -f "$IDX"
OUD=$(git rev-parse -q --verify refs/tussenstand/$N || git rev-parse HEAD)
[ "$T" = "$(git rev-parse "$OUD^{tree}")" ] && { echo "niets nieuws"; exit 0; }
printf '%s\n\n%s\n\n%s\n%s\n' "TUSSENSTAND hoofdsessie: reservekopie van scripts en teksten, niet samenvoegen" "Alleen bewaard zodat er niets verloren gaat als deze sessie stopt." "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>" "Claude-Session: https://claude.ai/code/session_01Hp8T5Fvu77jrmJcLtexGox" > "$S/logs/msg-lead.txt"
C=$(git commit-tree "$T" -p "$OUD" -F "$S/logs/msg-lead.txt"); wc -l < "$S/logs/lead-lijst.txt"
git push -q origin "$C:refs/heads/wt/$N-tussenstand" 2>&1 | grep -v "^remote:" || true; git update-ref refs/tussenstand/$N "$C"; echo "gepusht $C"
