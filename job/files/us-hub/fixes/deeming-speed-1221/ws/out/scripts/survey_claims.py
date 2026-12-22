"""Add Virginia filers who choose between a low-income credit and an aged or blind exemption."""
import collections, sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import lib
lib.system()


def report(label, households, paths=0):
    t = time.time()
    c = lib.count(lib.situation(households))
    deemed = collections.Counter()
    for (path, v), n in c.formulas.items():
        deemed[v] += n
    print("==", label, sum(c.calls.values()), "calls", sum(c.formulas.values()), "formulas",
          sum(c.branches.values()), "branches", "depth", max(k.count(">") for k in c.by_path()),
          "Medicaid parental deeming formula", deemed["medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly"],
          f"{time.time()-t:.1f}s", flush=True)
    names = collections.Counter()
    for path, n in c.branches.items():
        names[path.split(" > ")[-1]] += n
    print("    branches by kind", names.most_common(), flush=True)


types = list(lib.TYPES.values())
claimer = lib.claimer
report("VA types + claimer", [("VA", f()) for f in types] + [("VA", claimer())])
report("UT + VA types + claimer", [(s, f()) for s in ("UT", "VA") for f in types] + [("VA", claimer())])
report("six + claimer", [(s, f()) for s in ("CO", "IN", "KS", "OH", "UT", "VA") for f in types] + [("VA", claimer())])
