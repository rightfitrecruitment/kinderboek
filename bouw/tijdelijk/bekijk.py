"""Een PDF als contactbladen van dubbele bladzijden. Gebruik: python -I bekijk.py <pdf> <uitmap> [breedte]"""
import sys
from pathlib import Path
import pypdfium2 as pdfium
from PIL import Image, ImageDraw
pdf, uit = Path(sys.argv[1]), Path(sys.argv[2]); br = int(sys.argv[3]) if len(sys.argv) > 3 else 520
uit.mkdir(parents=True, exist_ok=True)
doc = pdfium.PdfDocument(str(pdf)); n = len(doc); bladen = []
for i in range(n):
    p = doc[i]; w, h = p.get_size(); bladen.append(p.render(scale=br / w).to_pil().convert("RGB"))
print(n, "pagina's", [tuple(round(x) for x in doc[i].get_size()) for i in (0, 1, n - 1)])
s = n % 2  # oneven aantal: de kaft staat voorop
paren = ([(None, 0)] if s else []) + [(None, s)] + [(i, i + 1 if i + 1 < n else None) for i in range(s + 1, n, 2)]
h = max(b.height for b in bladen)
for k in range(0, len(paren), 4):
    groep = paren[k:k + 4]
    vel = Image.new("RGB", (2 * (2 * br + 30), 2 * (h + 40)), "#808080"); d = ImageDraw.Draw(vel)
    for j, (l, r) in enumerate(groep):
        x0, y0 = (j % 2) * (2 * br + 30) + 10, (j // 2) * (h + 40) + 25
        for m, pag in enumerate((l, r)):
            if pag is not None: vel.paste(bladen[pag], (x0 + m * br, y0)); d.text((x0 + m * br + 5, y0 - 15), f"PDF {pag + 1}", fill="white")
    vel.save(uit / f"blad-{k // 4 + 1}.png"); print(uit / f"blad-{k // 4 + 1}.png", vel.size)
