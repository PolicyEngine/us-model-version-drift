"""Missouri's caretaker branches (two a month), alone and inside other states' branches."""
import collections, sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import lib
lib.system()


def caretaker():
    """A grandparent raising a grandchild whose parents live elsewhere."""
    return [
        lib.p(58, employment_income=6_000, mo_tanf_is_non_parent_caretaker=True),
        lib.p(9, parents=(-1,)),
    ]


def report(label, households, verbose=False):
    t = time.time()
    c = lib.count(lib.situation(households))
    variables = collections.Counter()
    formulas = collections.Counter()
    for (path, v), n in c.calls.items():
        variables[v] += n
    for (path, v), n in c.formulas.items():
        formulas[v] += n
    print("==", label, sum(c.calls.values()), "calls", sum(c.formulas.values()), "formulas",
          sum(c.branches.values()), "branches", "deemed", formulas["medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly"],
          "months", f"{time.time()-t:.1f}s", flush=True)
    if verbose:
        groups = collections.Counter()
        for path, n in c.by_path().items():
            groups[path] += n
        for path, n in groups.most_common(30):
            print("   ", n, path)
        print("   ", variables.most_common(20))
        print("   ", formulas.most_common(20), flush=True)


report("MO caretaker", [("MO", caretaker())], True)
report("MO caretaker + VA types", [("MO", caretaker())] + [("VA", f()) for f in lib.TYPES.values()], True)
report("MO caretaker + UT + VA types", [("MO", caretaker())] + [(s, f()) for s in ("UT", "VA") for f in lib.TYPES.values()], True)
