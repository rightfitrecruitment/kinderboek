import tempfile, sys
from pathlib import Path
sys.path.insert(0, "tests")
import engine_helpers as h
from kinderboek import engine
from kinderboek.core import Backend
from kinderboek.engine import checks
with tempfile.TemporaryDirectory() as d:
    b = Backend(Path(d)); p = b.projects.create("proef") if hasattr(b.projects, "create") else None
    h.make_v2_book(b, p)
    plan = engine.build_plan(b, p.id)
    spec = plan.book.spec
    seen = set()
    for page in (plan.cover, *plan.interior.pages):
        for placed in page.images:
            key = (page.kind, page.template, placed.image.width, placed.image.height)
            if key in seen: continue
            seen.add(key)
            print(key, round(placed.dpi, 1), "150:", checks._needed_pixels(placed, 150, page.template), "300:", checks._needed_pixels(placed, 300, page.template))
