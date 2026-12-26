import sys
from kinderboek import engine
from kinderboek.engine import printspec, layout
from kinderboek.engine.printspec import DEFAULT_SPEC, pixels_for
print(engine.ENGINE_VERSION)
for a, b in engine.v2_fixed_sizes(DEFAULT_SPEC): print("-", a, "|", b)
for dpi in (150, 300): print(dpi, pixels_for(432, 216, dpi) if pixels_for.__code__.co_argcount == 3 else pixels_for.__doc__)
