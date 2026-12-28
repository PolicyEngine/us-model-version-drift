"""Runs in one version of the model: reads homes.json, writes each home's amounts. sys.argv: tree, core folder, homes.json, out.json, whether the version knows the new entries."""
import json, sys
TREE, CORE, HOMES, OUT, NEW = sys.argv[1:6]
sys.path[:0] = [CORE, TREE]
from collections import defaultdict
from policyengine_us import Simulation

homes, NEW = json.load(open(HOMES)), NEW == "yes"
READ = ["ca_income_tax", "ca_eitc", "ca_yctc", "ca_foster_youth_tax_credit", "ca_eitc_eligible", "eitc", "ca_renter_credit", "ca_exemptions", "ca_cdcc"]
APART = "eitc_spouses_lived_apart_last_six_months"
# what a website stores for plain entries that nobody filled in; an entry with a formula stays null
DEFAULTS = {"ca_separate_return": "NOT_ENTERED", "ca_federal_agi_adjustment": 0, "ca_schedule_e_investment_interest_adjustment": 0} if NEW else {}


def situation(some, y, first=None, defaults=False):
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    def put(n, h):
        ids = []
        for i, p in enumerate(h["people"]):
            q = f"{n}_{i}"; ids.append(q)
            s["people"][q] = {k: {y: v} for k, v in p.items() if k not in ("spouse", "child")}
            for k in ("employment_income", "rent"): s["people"][q].setdefault(k, {y: 0})   # rent has a formula, so everybody enters it
            if defaults: s["people"][q]["is_separated"] = {y: False}
        entries = {**(dict(DEFAULTS, eitc_legal_separation_and_apart_at_year_end=False, **{APART: None}) if defaults else {}), **h["tu"], **(h["new"] if NEW else {})}
        s["tax_units"][n] = {"members": ids, **{k: {y: v} for k, v in entries.items()}}
        for e in ("spm_units", "families"): s[e][n] = {"members": ids}
        couple = [q for q, p in zip(ids, h["people"]) if not p.get("child")]
        s["marital_units"][n] = {"members": couple}
        for q in ids:
            if q not in couple: s["marital_units"][q] = {"members": [q]}
        s["households"][n] = {"members": ids, "state_code": {y: "CA"}}
    for h in some:
        if first: put(f"b{h['id']}", first)
        put(f"h{h['id']}", h)
    return s


def amounts(some, y, **how):
    s = situation(some, y, **how); sim = Simulation(situation=s); names = list(s["tax_units"]); out = {}
    got = {v: [float(x) for x in sim.calculate(v, y)] for v in READ}
    status = [str(getattr(x, "name", x)) for x in sim.calculate("filing_status", y, decode_enums=True)]
    for i, n in enumerate(names):
        if n[0] == "h": out[n[1:]] = {**{v: got[v][i] for v in READ}, "filing_status": status[i]}
    return out


parent = lambda apart: dict(people=[dict(age=45, employment_income=9000, real_estate_taxes=9000), dict(age=4, child=True)], tu={APART: apart}, new={"ca_separate_return": "PARTNER_ITEMIZES", "ca_federal_agi_adjustment": 1500})
groups = defaultdict(list)
for h in homes:   # one simulation for each year and each set of entries (policyengine-core#810)
    keys = {k for p in h["people"] for k in p} | set(h["tu"]) | (set(h["new"]) if NEW else set())
    groups[h["year"], tuple(sorted(keys - {"age", "employment_income", "spouse", "child", "rent", "real_estate_taxes"}))].append(h)
result = defaultdict(dict)
print(len(groups), "groups", flush=True)
for (y, keys), some in groups.items():
    result["together"].update(amounts(some, y))
    result["a parent who entered no first"].update(amounts(some, y, first=parent(False)))
    result["a parent who entered yes first"].update(amounts(some, y, first=parent(True)))
    result["defaults stored"].update(amounts(some, y, defaults=True))
for y in (2025, 2026):   # everybody in one calculation, blank and entered side by side
    result["all in one calculation"].update(amounts([h for h in homes if h["year"] == y and "filing_status" not in h["tu"] and h["kind"] != "fixed"], y))
for h in homes[::20]: result["alone"].update(amounts([h], h["year"]))

json.dump(result, open(OUT, "w"))
if NEW:   # other ways to build and use a calculation
    def tell(name, do, want):
        try: got = [bool(x) for x in do()]
        except Exception as e: got = f"{type(e).__name__}: {str(e)[:200]}"
        print("ENGINE", "ok " if got == want else "!! ", name, got, "expected", want, flush=True)
    child = lambda: dict(age={2025: 3, 2026: 4})
    def three(**more):
        people, units, houses = {}, {}, {}
        for n, answer in (("blank", None), ("no", False), ("yes", True)):
            people |= {n: dict(age={2025: 30, 2026: 31}, employment_income={2025: 10000, 2026: 10000}), n + "_child": child()}
            units[n] = dict(members=[n, n + "_child"], filing_status={2025: "SINGLE", 2026: "SINGLE"}, ca_separate_return={2025: "PARTNER_METHOD_UNKNOWN", 2026: "PARTNER_METHOD_UNKNOWN"}, **({} if answer is None else {APART: {2025: answer}}))
            houses[n] = dict(members=[n, n + "_child"], state_code={2025: "CA", 2026: "CA"})
        return {**dict(people=people, tax_units=units, households=houses), **more}
    READS = "ca_eitc_eligible"
    tell("three returns: blank, no, yes", lambda: Simulation(situation=three()).calculate(READS, 2025), [True, False, True])
    tell("the next year, for which nobody answered", lambda: Simulation(situation=three()).calculate(READS, 2026), [True, True, True])
    tell("in a branch", lambda: Simulation(situation=three()).get_branch("other").calculate(READS, 2025), [True, False, True])
    chart = three(axes=[[dict(name="employment_income", count=3, min=5000, max=15000, period=2025, index=2)]])
    tell("a chart with three points", lambda: Simulation(situation=chart).calculate(READS, 2025), [True, False, True] * 3)
    def single(answer):
        s = three(); unit = dict(s["tax_units"]["blank"], members=["blank", "blank_child"], **({} if answer is None else {APART: {2025: answer}}))
        return dict(people={k: s["people"][k] for k in unit["members"]}, tax_units={"only": unit}, households={"only": s["households"]["blank"]})
    for answer, want in ((None, True), (False, False), (True, True)): tell(f"one return alone, answer {answer}", lambda: Simulation(situation=single(answer)).calculate(READS, 2025), [want])
    def late():   # the federal credit first, so that the engine already holds a calculated value
        sim = Simulation(situation=single(None)); sim.calculate("eitc", 2025); return sim.calculate(READS, 2025)
    tell("a blank after the federal credit was calculated", late, [True])
    def array():
        import numpy as np
        plain = three()
        for u in plain["tax_units"].values(): u.pop(APART, None)
        sim = Simulation(situation=plain); sim.set_input(APART, 2025, np.array([False, False, True])); return sim.calculate(READS, 2025)
    tell("an array set for every return", array, [False, False, True])
    keys = three(); keys["tax_units"]["no"][APART] = {"2025": False}; keys["tax_units"]["blank"][APART] = {"2025": None, "2026": False}
    tell("years as text, a null, an answer for another year", lambda: Simulation(situation=keys).calculate(READS, 2025), [True, False, True])
    tell("the other year", lambda: Simulation(situation=keys).calculate(READS, 2026), [False, True, True])
