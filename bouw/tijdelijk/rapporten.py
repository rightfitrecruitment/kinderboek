"""Rapporten van bouwers en controleurs in één leesbaar bestand voor de samenvoeger.
Gebruik: python3 -I rapporten.py <uit.txt> <ID>=<taak-uitvoer.output> ..."""
import json, sys
from pathlib import Path
def plat(w, diep=0):
    s="  "*diep
    if isinstance(w,dict): return "".join(f"{s}{k}:" + (f" {v}\n" if not isinstance(v,(dict,list)) else "\n"+plat(v,diep+1)) for k,v in w.items() if v not in (None,"",[],{}))
    if isinstance(w,list): return "".join((f"{s}- {v}\n" if not isinstance(v,(dict,list)) else f"{s}-\n"+plat(v,diep+1)) for v in w)
    return f"{s}{w}\n"
uit=[]
for paar in sys.argv[2:]:
    ident, pad = paar.split("=",1)
    d=json.loads(Path(pad).read_text(encoding="utf-8")); r=d.get("result",d)
    if isinstance(r,str): r=json.loads(r)
    uit.append(f"######## {ident} ########\n"+plat(r))
Path(sys.argv[1]).write_text("\n".join(uit),encoding="utf-8")
print(sys.argv[1], sum(map(len,uit)), "tekens")
