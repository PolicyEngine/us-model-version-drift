"""Calls, wall time and peak memory for the slowest hand-built situations. LABEL names the checkout."""
import collections, os, sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import lib
lib.system()
LABEL = os.environ["LABEL"]
SIX = ["CO", "IN", "KS", "OH", "UT", "VA"]


def caretaker():
    """A Missouri grandparent raising a grandchild whose parents live elsewhere."""
    return [lib.p(58, employment_income=6_000, mo_tanf_is_non_parent_caretaker=True), lib.p(9, parents=(-1,))]


def build(states, copies=1):
    return lib.situation([(s, f()) for _ in range(copies) for s in states for f in lib.TYPES.values()])


MO = lib.situation([("MO", caretaker())] + [(s, f()) for s in ("UT", "VA") for f in lib.TYPES.values()])
ONLY = os.environ.get("ONLY", "").split(",") if os.environ.get("ONLY") else None
for name, sit, parts in (
    ("UT+VA", build(["UT", "VA"]), os.environ.get("PARTS", "cw")),
    ("MO+UT+VA", MO, "cw"),
    ("six", build(SIX), "cw"),
    ("UT+VT+VAx20", build(["UT", "VT", "VA"], 20), "w"),
):
    if ONLY and name not in ONLY:
        continue
    if "c" in parts:
        c = lib.count(sit)
        print(LABEL, name, len(sit["people"]), "people", sum(c.calls.values()), "_calculate calls",
              sum(c.formulas.values()), "formulas", sum(c.branches.values()), "branches", flush=True)
        wall, stats = lib.profile(sit)
        for key, (calls, own, cumulative) in sorted(stats.items()):
            print(f"    {key:40s} {calls:9d} calls {own:8.2f} s own {cumulative:8.2f} s cumulative", flush=True)
    if "w" in parts:
        cpu = time.process_time()
        wall = lib.timed(sit)
        print(LABEL, name, len(sit["people"]), "people", f"wall {wall:.1f} s, cpu {time.process_time()-cpu:.1f} s", flush=True)
    if "m" in parts:
        print(LABEL, name, f"peak {lib.peak(sit)/1e6:.1f} MB", flush=True)
