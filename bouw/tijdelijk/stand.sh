#!/bin/bash
# Korte stand: laadt, commits op de pakkettakken, journalen, rapporten van lezers en de laatste stap van elke agent.
S=/tmp/claude-0/s/145802736819/scratchpad; date -u +%H:%M:%S; uptime | sed 's/.*load/load/'
for d in $S/werk/wt/*/; do echo "$(basename $d) $(git -C $d log --oneline -1 | cut -c1-80)"; done
ls $S/lezer-r6 $S/lezer-r7 2>/dev/null
python3 - <<'P'
import json,glob,os,time
os.chdir('/root/.claude/projects/-home-user-kinderboek/bab2db62-0ee3-5b8a-8e2f-4018b55cac07/subagents')
for f in sorted(glob.glob('workflows/*/journal.jsonl'),key=os.path.getmtime)[-8:]:
    print(f.split('/')[-2],[json.loads(l).get('type') for l in open(f)])
bestanden=[f for f in glob.glob('**/agent-*.jsonl',recursive=True) if time.time()-os.path.getmtime(f)<1800]
for n in sorted(bestanden,key=os.path.getmtime):
    f=open(n,'rb'); f.seek(max(0,os.path.getsize(n)-60000)); regels=f.read().decode('utf-8','ignore').splitlines()[1:]
    uit=[]
    for l in regels:
        try: d=json.loads(l)
        except Exception: continue
        m=d.get('message') or {}; c=m.get('content')
        if m.get('role')=='assistant' and isinstance(c,list):
            for x in c:
                if x.get('type')=='text' and x['text'].strip(): uit.append((d.get('timestamp') or '')[11:19]+' T: '+x['text'].strip()[:160].replace('\n',' '))
                if x.get('type')=='tool_use': uit.append((d.get('timestamp') or '')[11:19]+' > '+str((x.get('input') or {}).get('description') or x.get('name'))[:120])
    print('==',n.split('workflows/')[-1]); print('\n'.join(uit[-2:]))
P
