import re,sys
t=open('docs/STANDAARD-V2.md',encoding='utf-8').read().split('\n')
pat=re.compile(r"[0-9A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’\-][0-9A-Za-zÀ-ÖØ-öø-ÿ]+)*")
def blok(start,end):
    out={};cur=None
    for l in t[start-1:end]:
        m=re.match(r"\*\*(\d)\*\* (.*)",l)
        if m: cur=int(m.group(1)); out[cur]=[m.group(2).rstrip('\\')]; continue
        if cur and l.strip()=='' : cur=None; continue
        if cur: out[cur].append(l.rstrip('\\'))
    return {k:' '.join(v) for k,v in out.items()}
import itertools
for naam,(a,b) in {'lucas':(387,455),'noah':(466,530)}.items():
    d=blok(a,b)
    n={k:len(pat.findall(v)) for k,v in d.items()}
    zinnen=[z for v in d.values() for z in re.split(r"(?<=[.!?…])[’']?\s+",v)]
    langst=max(zinnen,key=lambda z:len(pat.findall(z)))
    print(naam,n,sum(n.values()),'langste zin',len(pat.findall(langst)),langst)
