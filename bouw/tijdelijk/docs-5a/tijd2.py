import cProfile, pstats, sys, tempfile, time
sys.path.insert(0, "tests"); sys.path.insert(0, "src")
from pathlib import Path
from kinderboek.core import Backend
from kinderboek import engine
import engine_helpers as eh
d = Path(tempfile.mkdtemp(dir=sys.argv[1])); b = Backend(d); pr = b.projects.create("Proef"); eh.make_v2_book(b, pr)
def meet(naam, f):
    p = cProfile.Profile(); t = time.perf_counter(); p.enable(); r = f(); p.disable()
    print("=====", naam, round(time.perf_counter() - t, 2), "s"); pstats.Stats(p).sort_stats("tottime").print_stats(9); return r
plan = meet("build_plan", lambda: engine.build_plan(b, pr.id))
import inspect
print([n for n in dir(engine) if n.startswith(("render", "export", "check"))])
meet("export review", lambda: engine.export_output(b, pr.id, "review", actor=eh.TEST_ACTOR))
