import sys, time, collections
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import lib
lib.system()
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()

def report(label, households):
    sit = lib.situation(households)
    t = time.time()
    c = lib.count(sit)
    print("==", label, len(sit["people"]), "people", sum(c.calls.values()), "calls",
          sum(c.formulas.values()), "formulas", sum(c.branches.values()), "branches",
          f"{time.time()-t:.1f}s", flush=True)
    for path, n in c.by_path().most_common(40):
        print("   ", n, path)
    variables = collections.Counter()
    for (_, v), n in c.calls.items():
        variables[v] += n
    print("   ", variables.most_common(25), flush=True)

#report("workers", [(s, lib.single_worker()) for s in STATES])
report("disabled child only", [(s, lib.disabled_child()) for s in STATES])
report("no students", [(s, lib.TYPES[k]()) for s in STATES for k in lib.TYPES if k not in ("working_student", "student_parent", "three_generations", "large")])
report("all", [(s, f()) for s in STATES for f in lib.TYPES.values()])
