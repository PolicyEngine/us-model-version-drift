import sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import lib
t = time.time(); lib.system(); print("system built", round(time.time() - t, 1), flush=True)
for state in ("TX", "VA"):
    for name, make in lib.TYPES.items():
        t = time.time()
        c = lib.count(lib.situation([(state, make())]))
        print(state, f"{name:26s}", sum(c.calls.values()), "formulas", sum(c.formulas.values()),
              "branches", sum(c.branches.values()), f"{time.time()-t:.1f}s", flush=True)
