import sys, tempfile, time, shutil
sys.path.insert(0,"src")
from pathlib import Path
from kinderboek.core import Backend
basis = Path(tempfile.mkdtemp(dir=sys.argv[1]))
def meet(naam, f, n=20):
    t=time.perf_counter(); c=time.process_time()
    for i in range(n): f(i)
    print(f"{naam:34s} {1000*(time.perf_counter()-t)/n:7.1f} ms wand, {1000*(time.process_time()-c)/n:7.1f} ms rekentijd per keer")
def nieuw(i): Backend(basis/f"a{i}").projects.create("X")
sjabloon = basis/"sjabloon"; b=Backend(sjabloon); del b
print([p.name for p in sjabloon.rglob("*")])
def kopie(i): shutil.copytree(sjabloon, basis/f"b{i}"); Backend(basis/f"b{i}").projects.create("X")
meet("vanaf nul", nieuw); meet("kopie van een sjabloon", kopie)
