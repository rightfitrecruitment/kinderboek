#!/bin/bash
# Momentopname van het nog niet vastgelegde werk in de werkkopieën, als reservekopie op GitHub. De werkkopie zelf verandert niet.
# Gebruik: bash tussenstand.sh [--push] naam...      (bijvoorbeeld r5a-kern)
set -euo pipefail
S=/tmp/claude-0/s/145802736819/scratchpad; W=$S/werk/wt; PUSH=0
[ "${1:-}" = "--push" ] && { PUSH=1; shift; }
for n in "$@"; do
  cd "$W/$n"; IDX=$(mktemp -u "$S/tussenindex.XXXX")
  GIT_INDEX_FILE=$IDX git read-tree HEAD; GIT_INDEX_FILE=$IDX git add -A .; T=$(GIT_INDEX_FILE=$IDX git write-tree); rm -f "$IDX"
  if [ "$T" = "$(git rev-parse 'HEAD^{tree}')" ]; then echo "$n: niets nieuws"; continue; fi
  printf '%s\n\n%s\n\n%s\n%s\n' "TUSSENSTAND $n: reservekopie, niet gecontroleerd en niet samenvoegen" "Momentopname van het werk van de bouwer, zodat er niets verloren gaat als deze sessie stopt. De echte versie komt na goedkeuring op wt/$n." "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>" "Claude-Session: https://claude.ai/code/session_01Hp8T5Fvu77jrmJcLtexGox" > "$S/logs/msg-tussenstand.txt"
  # Nooit een force-push: een nieuwe momentopname volgt op de vorige.
  OUD=$(git rev-parse -q --verify "refs/tussenstand/$n" || git rev-parse HEAD)
  if [ "$T" = "$(git rev-parse "$OUD^{tree}")" ]; then echo "$n: gelijk aan de vorige momentopname"; continue; fi
  C=$(git commit-tree "$T" -p "$OUD" -F "$S/logs/msg-tussenstand.txt")
  echo "== $n $C"; git diff --stat HEAD "$C" | tail -1; git diff --name-only HEAD "$C" | grep -v -E '^(src|tests|docs)/' || true
  if [ $PUSH = 1 ]; then git push -q origin "$C:refs/heads/wt/$n-tussenstand" && git update-ref "refs/tussenstand/$n" "$C" && echo "gepusht naar wt/$n-tussenstand"; fi
done
