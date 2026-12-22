"""Count calls when states whose formulas open branches share one simulation."""
import sys, time, collections
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import lib
lib.system()
import policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses as spouses


def report(label, states, verbose=False):
    sit = lib.situation([(s, f()) for s in states for f in lib.TYPES.values()])
    t = time.time()
    c = lib.count(sit)
    paths = c.by_path()
    print("==", label, len(sit["people"]), "people", sum(c.calls.values()), "calls",
          sum(c.formulas.values()), "formulas", sum(c.branches.values()), "branches",
          "depth", max(k.count(">") for k in paths), f"{time.time()-t:.1f}s", flush=True)
    if verbose:
        for path, n in paths.most_common(60):
            print("   ", n, path)
        variables = collections.Counter()
        for (_, v), n in c.calls.items():
            variables[v] += n
        print("   ", variables.most_common(30), flush=True)


for label, states in (
    ("UT+VT+VA", ["UT", "VT", "VA"]),
    ("IL+IN+IA+KS", ["IL", "IN", "IA", "KS"]),
    ("OH+OK+OR", ["OH", "OK", "OR"]),
    ("IN+KS", ["IN", "KS"]),
    ("UT+VA", ["UT", "VA"]),
    ("CO+KS", ["CO", "KS"]),
    ("CO+VA", ["CO", "VA"]),
    ("six", ["CO", "IN", "KS", "OH", "UT", "VA"]),
):
    report(label, states, verbose=label in ("UT+VA", "CO+VA", "six", "IN+KS"))
