import cProfile, pstats, sys, tempfile, time, os
sys.path.insert(0, "tests"); sys.path.insert(0, "src")
from pathlib import Path
from kinderboek.core import Backend
import engine_helpers as eh
for ronde in range(2):
    d = Path(tempfile.mkdtemp(dir=sys.argv[1]))
    t = time.perf_counter(); b = Backend(d); t1 = time.perf_counter()
    r = eh.make_v2_book(b, b.projects.create("Proef")); t2 = time.perf_counter()
    print("Backend", round(t1 - t, 2), "make_v2_book", round(t2 - t1, 2))
d = Path(tempfile.mkdtemp(dir=sys.argv[1])); b = Backend(d)
p = cProfile.Profile(); p.enable(); eh.make_v2_book(b, b.projects.create("Proef")); p.disable()
pstats.Stats(p).sort_stats("tottime").print_stats(14)
