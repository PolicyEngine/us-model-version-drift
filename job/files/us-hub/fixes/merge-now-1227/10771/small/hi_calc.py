"""hi_calc.py <core folder> <tree> <out.json> <main|old|new> <alone|beside|named> <here>: the model's contribution of the made-up homes, one simulation for each home.

beside: a neighbour before the home, and for homes with last year's entries also one after it. main has no coverage entry, so there it stays out.
"""
import json
import sys

core, tree, out, which, mode, here = sys.argv[1:7]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import hi_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

TDI = "hi_employee_temporary_disability_insurance_contribution"
COVER = "hi_temporary_disability_insurance_covered_employment"
KNOWN = CountryTaxBenefitSystem().variables


def situation(homes, defaults=False, axis=None):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        now, before, tag = str(h["year"]), str(h["year"] - 1), f"h{n}_"
        adults, everyone = [], []
        for i, w in enumerate(h["workers"]):
            p = {"age": {now: w["age"]}, "employment_income": {now: w["pay"]}}
            for name, value in (("weeks_worked", w["weeks"]), ("weekly_hours_worked_before_lsr", w["hours"])):
                if value is not None:
                    p[name] = {now: value}
            if w["last"] is not None:
                pay, weeks, hours = w["last"]
                p["employment_income"][before] = pay
                p.setdefault("weeks_worked", {})[before] = weeks
                p.setdefault("weekly_hours_worked_before_lsr", {})[before] = hours
            if w["deferral"] or w["last_deferral"]:
                p["traditional_401k_contributions_desired"] = {now: w["deferral"], **({before: w["last_deferral"]} if w["last_deferral"] else {})}
            if w.get("actual_last") is not None:
                p["traditional_401k_contributions"] = {before: w["actual_last"], now: 0}
            if w["covered"] and COVER in KNOWN:
                p[COVER] = {before: w["covered"]}
            if defaults:  # as the website stores blank plain entries, for this year only
                for name in (COVER, "weeks_worked", "weekly_hours_worked_before_lsr", "military_basic_pay", "dependent_care_employer_benefits"):
                    p.setdefault(name, {}).setdefault(now, getattr(KNOWN[name].default_value, "name", KNOWN[name].default_value))
            s["people"][f"{tag}w{i}"] = p
            adults.append(f"{tag}w{i}")
        for c in range(h["children"]):
            s["people"][f"{tag}c{c}"] = {"age": {now: 3 + 4 * c}}
        everyone = adults + [f"{tag}c{c}" for c in range(h["children"])]
        for unit in ("families", "tax_units", "spm_units"):
            s[unit][tag] = {"members": everyone}
        for i, members in enumerate([adults, *[[p] for p in everyone[len(adults):]]]):
            s["marital_units"][f"{tag}m{i}"] = {"members": members}
        named = K.FORMS[h["form"]]
        state = {now: named(h["state"])}
        if h["last_state"]:
            state[before] = named(h["last_state"])
        s["households"][tag] = {"members": everyone, h["form"]: state}
        if defaults:
            s["households"][tag]["state_was_entered"] = {now: True}
    if axis:
        s["axes"] = [[axis]]
    return s


def run(homes, take, **more):
    try:
        sim = Simulation(situation=situation(homes, **more))
        got = np.asarray(sim.calculate(TDI, homes[0]["year"])).astype(float)
        starts = np.cumsum([0, *[len(h["workers"]) + h["children"] for h in homes]])
        assert len(got) == starts[-1]
        return [round(float(got[starts[i] : starts[i + 1]].sum()), 4) for i in take]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:300]}"] * len(take)


found = {}
if mode == "named":
    # Everything else of two homes in any state, of which only one enters last year's state: no result may move.
    import random

    r = random.Random(10771)
    for i in range(24):
        y, states = r.choice([2025, 2026]), r.sample(["CA", "NY", "TX", "WA", "HI", "NJ", "CO", "PA"], 3)
        pair = [K.home("", y, [K.worker(r.randint(8000, 90000), 52, 40, (30000, 52, 40), age=r.randint(20, 70))], state=states[n], last_state=states[2] if n else None, children=r.randint(0, 3), form=r.choice(["state_name", "state_code", "state_code_str"])) for n in (0, 1)]
        sim = Simulation(situation=situation(pair))
        found[f"NET {i} {y} {states}"] = {v: [round(float(x), 2) for x in sim.calculate(v, y)] for v in ("household_net_income", "state_income_tax", "income_tax", "snap", "employee_state_payroll_tax", "state_was_entered") if v in KNOWN}
    # Axes over pay, and over the state of last year.
    for y in (2004, 2026):
        blank, entered = K.home("", y, [K.worker(600, 1, 40, (39000, 52, 40))]), K.home("", y, [K.worker(600, 1, 40, (39000, 52, 40))], last_state="HI")
        for title, pair, axis in (
            ("pay of the blank home from $600 to $1,200, HI home second", [blank, entered], {"name": "employment_income", "min": 600, "max": 1200, "count": 3, "period": str(y), "index": 0}),
            ("pay of the blank home from $600 to $1,200, HI home first", [entered, blank], {"name": "employment_income", "min": 600, "max": 1200, "count": 3, "period": str(y), "index": 1}),
            ("last year's state_fips from 6 to 48 for the blank home, entered home second", [{**blank, "form": "state_fips"}, {**entered, "form": "state_fips"}], {"name": "state_fips", "min": 6, "max": 48, "count": 2, "period": str(y - 1), "index": 0}),
        ):
            try:
                found[f"{y} axes, {title}"] = np.asarray(Simulation(situation=situation(pair, axis=axis)).calculate(TDI, y)).round(4).tolist()
            except Exception as error:
                found[f"{y} axes, {title}"] = f"STOP {type(error).__name__}: {str(error)[:300]}"
        blank, entered = {**blank, "form": "state_name"}, {**entered, "form": "state_name"}
        found[f"{y} the website's stored defaults for this year: blank home beside HI; reversed"] = [run([blank, entered], [0, 1], defaults=True), run([entered, blank], [0, 1], defaults=True)]
        full = K.home("", y, [K.worker(20000, 52, 40)], form="state_fips")
        found[f"{y} $20,000 a full year, state by state_fips: alone; beside a home with state_name"] = [run([full], [0]), run([entered, full], [1])]
        weeks = K.home("", y, [K.worker(23244, None, None, (61735, 10, 15))])
        found[f"{y} $23,244, this year's weeks and hours blank, 10 weeks of 15 hours last year: alone; beside a home that enters this year's"] = [run([weeks], [0]), run([entered, weeks], [1])]
    for y in (2004, 2026):
        for form in K.FORMS:
            blank = K.home("", y, [K.worker(600, 1, 40, (39000, 52, 40))], form=form)
            for title, entered in (("HI", "HI"), ("CA", "CA")):
                other = {**blank, "last_state": entered}
                found[f"{y} {form}: without a state for last year alone; with {title} alone; both; reversed"] = [run([blank], [0]), run([other], [0]), run([blank, other], [0, 1]), run([other, blank], [0, 1])]
        beside = K.home("", y, [K.worker(39000, 52, 40, (39000, 52, 40))], last_state="HI")
        for title, w in (("10 weeks, $12,000 now", K.worker(12000, 10, 40, (60000, 52, 40))), ("13 weeks at the cap", K.worker(60000, 13, 40, (60000, 52, 40)))):
            for last_state in (None, "CA", "TX", "HI"):
                h = K.home("", y, [w], last_state=last_state)
                found[f"{y} {title}, last year {last_state}: alone; beside a home that enters HI"] = [run([h], [0]), run([beside, h], [1])]
        a = K.home("", y, [{**K.worker(600, 1, 40, (10000, 52, 40)), "last_deferral": 9700}])
        b = K.home("", y, [{**K.worker(39000, 52, 40, (39000, 52, 40)), "actual_last": 1000}])
        found[f"{y} a 401(k) request of $9,700 out of $10,000 last year: alone; beside a home that enters an actual 401(k) contribution for last year"] = [run([a], [0]), run([b, a], [1])]
        for cover in ("UNKNOWN", "COVERED", "NOT_COVERED"):  # another person's coverage entry
            other = K.home("", y, [K.worker(600, 1, 40, (39000, 52, 40), covered=cover)])
            blank = K.home("", y, [K.worker(600, 1, 40, (39000, 52, 40))])
            found[f"{y} no entries for last year's state, beside {cover}: blank home; the other"] = [run([other, blank], [1]), run([other, blank], [0])]
        # The next year's entries of weeks, hours and pay belong to one home only.
        plain = K.home("", y, [K.worker(600, 1, 40)])
        found[f"{y} one week, nothing entered for last year: alone; beside a home with a full history"] = [run([plain], [0]), run([beside, plain], [1])]
else:
    homes = K.all_homes()
    for h in homes:
        if mode == "alone":
            found[h["id"]] = {"alone": run([h], [0])[0]}
            if which == "new" and h["id"] % 9 == 0:
                found[h["id"]]["defaults"] = run([h], [0], defaults=True)[0]
        else:
            other = K.neighbour(h["id"], h["year"], h["form"])
            found[h["id"]] = {"beside": run([other, h], [1])[0]}
            if any(w["last"] for w in h["workers"]):
                found[h["id"]]["after"] = run([h, other], [0])[0]
            if which == "new" and (h["id"] % 9 == 0 or h["kind"].startswith(("last year's work", "moved", "10 weeks"))):
                found[h["id"]]["defaults"] = run([other, h], [1], defaults=True)[0]
json.dump(found, open(out, "w"))
print(which, mode, len(found), "homes or cases", flush=True)
