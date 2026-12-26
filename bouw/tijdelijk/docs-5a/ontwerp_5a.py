"""Kleine wijzigingen in ontwerp en specificatie 04 na ronde 5a (bouwverslag V2-BEELD). Gebruik: python3 -I ontwerp_5a.py <map> [--schrijf]"""
import sys
from pathlib import Path
W=Path(sys.argv[1]); V=[]
O="docs/ONTWERP-PRODUCTIE-ENGINE.md"; S="docs/specs/04-externe-diensten.md"
def v(b,o,n): V.append((b,o,n))
v(S,"""### 2.3 Beeldverhoudingen en pixels: is 2:1 mogelijk? (A3)

""","""### 2.3 Beeldverhoudingen en pixels: is 2:1 mogelijk? (A3)

> **Sinds ronde 5a (Standaard V2)** werkt de software met platen van precies 2:1: 1152 × 576, 2048 × 1024 en
> 3840 × 1920 (`services.painter.IMAGE_SIZES`). Google kent geen 2:1: de adapter vraagt daar 16:9 en snijdt boven en onder
> bij. OpenAI kan 2:1 rechtstreeks maken (§10). Wat hieronder staat, gaat over Google zelf en blijft gelden.

""")
v(O,"""Mockmasters in mockmodus: `MOCK-VIS-S01` en `MOCK-VIS-L01`, taak `mock_master`, met "MOCK – geen echte master".
""","""Mockmasters in mockmodus: `MOCK-VIS-S01` en `MOCK-VIS-L01`, taak `mock_master`, met "MOCK – geen echte master".

**Sinds ronde 5a (Standaard V2, §17.6):** heeft de vraag een vaste plaat en een masker, dan schildert
`painter.paint_on_base(base, mask, spec)` figuren in het witte deel. Net als een echt model is dat niet precies: het verft ook
een beetje buiten het vlak, en `engine/plates.paste_back` legt daar de plaat terug. De lege zone links is dan 30 % van de
breedte. De mockmasters heten `MOCK-VIS-S02`, `MOCK-VIS-S03` en `MOCK-VIS-L02`.
""")
v(O,"""| `busy_text_zone` / `low_contrast` / `letters` | schilder | defect in het beeld | `succeeded` | idem (`letters` via de mock-vision) |
""","""| `busy_text_zone` / `low_contrast` / `letters` | schilder | defect in het beeld | `succeeded` | idem (`letters` via de mock-vision) |
| `paint_outside_mask` (ronde 5a) | schilder, alleen op een vaste plaat | een figuur loopt over de rand van het schildervlak | `succeeded` | `paste_back` legt de plaat terug (0 beeldpunten anders), dus de figuur is afgesneden: vraag 9 en 16 vinden dat; hoeveel het model ernaast verfde, staat in `model_changed_outside` |
""")
v(O,"en alles wat lijkt op `sk-ant-…` of `AIza…` →","en alles wat lijkt op `sk-ant-…`, een andere sleutel met `sk-…` (OpenAI) of `AIza…` →")
fout=0; T={}
for b,o,n in V:
    t=T.setdefault(b,(W/b).read_text(encoding="utf-8")); k=t.count(o)
    if k!=1: fout+=1; print(f"PAST NIET ({k}x) {b}: {o[:80]!r}"); continue
    T[b]=t.replace(o,n)
print(len(V),"vervangingen,",fout,"fout")
if "--schrijf" in sys.argv and not fout:
    for b,t in T.items(): (W/b).write_text(t,encoding="utf-8")
    print("geschreven:",", ".join(T))
