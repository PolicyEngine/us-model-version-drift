import sys, time, collections
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import lib
lib.system()
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
for state in STATES:
    t = time.time()
    c = lib.count(lib.situation([(state, make()) for make in lib.TYPES.values()]))
    paths = c.by_path()
    print(state, sum(c.calls.values()), "formulas", sum(c.formulas.values()),
          "branches", sum(c.branches.values()), "depth", max(k.count(">") for k in paths),
          f"{time.time()-t:.1f}s", flush=True)
