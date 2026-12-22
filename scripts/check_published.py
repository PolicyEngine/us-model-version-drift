"""Does the stored arm repeat the published figures, and did only the withdrawals move? Reads a trial.py result and its spec. No model.

    python -B check_published.py SPEC OUT.json [--report]        --report prints and never fails: use it for a run on a newer model

Fails when the stored arm is more than 0.01% from the published state revenue change or the state income tax before it, when the sample isn't the
published one, or when tax units with no copied withdrawal changed between the arms.
"""
import importlib.util, json, sys

NEAR = 1e-4
MUST = ("state_revenue_change", "state_income_tax_before", "sample_households")
spec, out, report = sys.argv[1], sys.argv[2], "--report" in sys.argv
s = importlib.util.spec_from_file_location("spec", spec); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
j = json.load(open(out)); cases = {c["name"]: c for c in m.CASES}; bad = [] if j["complete"] else ["the run isn't complete"]
print(j["stamp"]["model"], "|", j["stamp"]["dataset"], "| copies multiplied by", j["stamp"]["cut"]["copies_multiplied_by"])
for name, c in j["cases"].items():
    arms = c["arms"]; stored = arms.get("stored"); print(f"\n{name}, {c['period']}")
    if not stored: bad.append(f"{name}: no stored arm"); continue
    print(f"  {'figure':<48}{'published':>22}{'stored':>22}{'apart':>12}")
    for k, p in cases[name]["published"].items():
        got, want = stored["figures"].get(k), p["value"]
        if got is None: continue
        apart = abs(got - want) / abs(want) if want else abs(got); ok = apart <= NEAR; print(f"  {k:<48}{want:>22,.4f}{got:>22,.4f}{100 * apart:>11.4f}%{'' if ok else '  APART'}")
        if not ok and k in MUST: bad.append(f"{name}: {k} is {100 * apart:.4f}% from the published figure")
    later = arms.get("later_level")
    if later:
        a, b = (x["figures"]["change_from_everybody_else"] for x in (stored, later)); size = max(abs(stored["figures"]["state_revenue_change"]), 1.0)
        print(f"  tax units with no copied withdrawal: {a:,.2f} stored, {b:,.2f} later_level")
        if abs(a - b) > 1e-6 * size: bad.append(f"{name}: people without a copied withdrawal moved too")
print("\n" + ("\n".join(bad) if bad else "everything matches")); sys.exit(1 if bad and not report else 0)
