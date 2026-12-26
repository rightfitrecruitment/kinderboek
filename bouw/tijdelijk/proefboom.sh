#!/bin/bash
# Maakt een wegwerpkopie waarin de huidige stand van de vier pakketten van ronde 5a samen zit (zonder de werkkopieën aan te raken).
set -e
S=/tmp/claude-0/s/145802736819/scratchpad; W=$S/werk/wt; H=/home/user/kinderboek; DOEL=$S/$1
git -C $H worktree remove --force $DOEL 2>/dev/null || rm -rf $DOEL
git -C $H worktree add --detach $DOEL claude/relaxed-bohr-f9c2vn >/dev/null 2>&1
git -C $H diff HEAD > $S/proef-lead.patch
if [ -s $S/proef-lead.patch ]; then git -C $DOEL apply --3way $S/proef-lead.patch >/dev/null 2>&1; git -C $DOEL add -A; git -C $DOEL -c user.name=proef -c user.email=proef@example.invalid commit -qm "proef: stand van de lead"; fi
for n in std kern beeld opm; do
  IDX=$(mktemp -u $S/proefindex.XXXX); GIT_INDEX_FILE=$IDX git -C $W/r5a-$n read-tree HEAD
  GIT_INDEX_FILE=$IDX git -C $W/r5a-$n add -A . ; T=$(GIT_INDEX_FILE=$IDX git -C $W/r5a-$n write-tree); rm -f $IDX
  C=$(git -C $W/r5a-$n -c user.name=proef -c user.email=proef@example.invalid commit-tree $T -p $(git -C $W/r5a-$n rev-parse HEAD) -m "proef: $n")
  if git -C $DOEL -c user.name=proef -c user.email=proef@example.invalid merge -q --no-ff -m "proef: $n" $C >/tmp/merge.$$ 2>&1; then echo "$n samengevoegd"; else echo "$n CONFLICT"; git -C $DOEL diff --name-only --diff-filter=U; cat /tmp/merge.$$ | tail -5; exit 1; fi
done
ln -sfn $H/.venv $DOEL/.venv
