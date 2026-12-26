import cProfile, pstats, sys, tempfile, io, time
sys.path[:0]=["src","tests"]
from pathlib import Path
from kinderboek.core import Backend
from kinderboek import engine
from engine_helpers import make_v2_book
b=Backend(Path(tempfile.mkdtemp(dir=sys.argv[1]))/"data"); p=b.projects.create("X","Y")
def doe(naam,f):
    pr=cProfile.Profile(); t=time.process_time(); pr.enable(); r=f(); pr.disable(); dt=time.process_time()-t
    s=io.StringIO(); pstats.Stats(pr,stream=s).sort_stats("tottime").print_stats(12)
    print("=====",naam,round(dt,2),"s"); print("\n".join(l[:150] for l in s.getvalue().splitlines()[6:22])); return r
doe("boek maken",lambda: make_v2_book(b,p)); plan=doe("plan 1",lambda: engine.build_plan(b,p.id)); doe("plan 2",lambda: engine.build_plan(b,p.id))
