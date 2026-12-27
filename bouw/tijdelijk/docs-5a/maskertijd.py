import time, hashlib
from kinderboek.engine import plates, rooms
from kinderboek.engine.standards import load
std = load("rooms", "0.1")
views = rooms.room_views(std)
v = next(iter(views.values())) if isinstance(views, dict) else views[0]
zones = tuple(v.paint_zones)
for size in ((1152, 576), (2048, 1024), (3840, 1920)):
    t = time.perf_counter(); m = plates.build_mask(zones, size); a = time.perf_counter() - t
    t = time.perf_counter(); h = hashlib.sha256(m).hexdigest(); b = time.perf_counter() - t
    print(size, "maken %.0f ms" % (a * 1000), "hash %.2f ms" % (b * 1000), len(m), "bytes", h[:8])
