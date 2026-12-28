"""cc_calc.py <core folder> <tree> <out.json> <plain|pairs|blanks|single|mixed> <here>: the model's Illinois child care aid, month by month, for the made-up homes.
plain: homes that enter the same calculated variables share a run. pairs: the same with another household before each home. blanks: plain, with every other plain input filled in as 0.
single: homes alone in a run. mixed: one household before it that enters a pension total or months of income, which the home itself does not."""
import collections, json, sys
core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402
import cc_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
MONEY = ["self_employment_income", "rental_income", "unemployment_compensation", "child_support_expense", "pension_income", "taxable_private_pension_income", "taxable_public_pension_income",
         "tax_exempt_private_pension_income", "taxable_interest_income", "tax_exempt_interest_income", "qualified_dividend_income", "non_qualified_dividend_income"]
calculated = lambda n: bool(SYSTEM.variables[n].formulas or getattr(SYSTEM.variables[n], "adds", None) or getattr(SYSTEM.variables[n], "subtracts", None))
PLAIN = [n for n in MONEY if not calculated(n)]


def key(h):
    return (h["year"], tuple(sorted({n for p in h["people"] for n in MONEY if n in p and calculated(n)} | ({"il_ccap_countable_income"} if "month_cents" in h["unit"] else set()))))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        y, tag, names, months = str(h["year"]), f"h{n}_", [], [f"{h['year']}-{m:02d}" for m in range(1, 13)]
        entered = [v for v in MONEY if any(v in p for p in h["people"])]
        for i, p in enumerate(h["people"]):
            is_kid = p["role"] == "kid"
            e = {"age": p["age"], "employment_income": p.get("employment_income", 0) / 100, "is_tax_unit_head_or_spouse": not is_kid, "is_tax_unit_dependent": is_kid,
                 "is_in_k12_school": is_kid and p["age"] >= 5, "childcare_hours_per_day": p.get("hours", 0), "childcare_attending_days_per_month": 20 if p.get("hours") else 0,
                 "pre_subsidy_childcare_expenses": p.get("charge", 0) / 100}
            if is_kid:
                e["childcare_provider_type_group"] = "DCC_SACC"
            for v in entered + (PLAIN if mode == "blanks" else []):
                e[v] = p.get(v, 0) / 100
            s["people"][f"{tag}p{i}"] = {k: {y: v} for k, v in e.items()}
            if p.get("worker") and "il_ccap_works_in_child_care" in SYSTEM.variables:   # not in the earlier commit
                s["people"][f"{tag}p{i}"]["il_ccap_works_in_child_care"] = {m: True for m in months}
            names.append(f"{tag}p{i}")
        s["families"][tag] = {"members": names}
        s["households"][tag] = {"members": names, "state_code": {y: "IL"}, "county_str": {y: "COOK_COUNTY_IL"}}
        s["spm_units"][tag] = {"members": names, "il_ccap_enrolled": {m: h["enrolled"] for m in months}}
        if "month_cents" in h["unit"]:
            s["spm_units"][tag]["il_ccap_countable_income"] = {m: h["unit"]["month_cents"] / 100 for m in months}
        alone = [a for a, p in zip(names, h["people"]) if p.get("partner")]
        together = [a for a in names if a not in alone]
        s["tax_units"][tag] = {"members": together}
        couple = [a for a, p in zip(names, h["people"]) if p["role"] == "adult" and a not in alone]
        s["marital_units"][tag] = {"members": couple}
        for a in alone:
            s["tax_units"][a] = {"members": [a]}
        for a in names:
            if a not in couple:
                s["marital_units"][a] = {"members": [a]}
    return s


def run(homes, take):
    try:
        sim, year = Simulation(situation=situation(homes)), homes[0]["year"]
        values = np.stack([np.asarray(sim.calculate("il_ccap", f"{year}-{m:02d}"), dtype=float) for m in range(1, 13)], axis=1)
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:200]}"] * len(take)
    assert len(values) == len(homes)
    return [[round(float(x), 2) for x in values[i]] for i in take]


homes, found, count = K.all_homes(), {}, 0
if mode == "single":
    seen = collections.Counter()
    for h in homes:
        seen[h["kind"]] += 1
        if seen[h["kind"]] % (40 if h["kind"] == "ordinary" else 13) == 1:
            found[h["id"]] = run([h], [0])[0]; count += 1
elif mode == "mixed":
    for h in [h for h in homes if h["kind"] in ("two pensions", "limit, new", "ordinary")][::120]:
        found[h["id"]] = {o["kind"]: run([o, h], [1])[0] for o in K.neighbours(h["year"])[2:]}; count += 2
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            batch = [x for i, h in enumerate(groups[k]) for x in (K.neighbours(h["year"])[i % 2], h)]
            take = range(1, len(batch), 2)
        if k[1] == ("il_ccap_countable_income",) and mode == "pairs":
            batch = [x for h in groups[k] for x in (K.neighbours(h["year"])[3], h)]
        found.update((h["id"], v) for h, v in zip(groups[k], run(batch, take), strict=True)); count += 1
        if mode == "plain":
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(found), "homes in", count, "runs; plain inputs filled in blanks:", ", ".join(PLAIN), flush=True)
