"""One version of policyengine-us: which states stop when pay is entered by month? argv: repo. Lines in: {"kind","year"}; lines out: answers. US + core hub, 30 December 2026."""
import json, re, sys, time, warnings
warnings.filterwarnings("ignore")
repo = sys.argv[1]; talk = sys.stdout; sys.stdout = sys.stderr
import numpy as np  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_us import Simulation  # noqa: E402
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
OUT = ["snap", "household_net_income", "household_benefits", "spm_unit_benefits", "tanf"]


def months(year, values):
    return {f"{year}-{m + 1:02d}": v for m, v in enumerate(values)}


def home(kind, year):
    high = [2200] * 6 + [1400] * 6
    if kind == "yearly pay":
        return [{"age": {year: 34}, "employment_income": {year: 21600}}, {"age": {year: 8}}]
    if kind == "pay by month, parent and child":
        return [{"age": {year: 34}, "monthly_employment_income": months(year, high)}, {"age": {year: 8}}]
    if kind == "pay by month and for the year, parent and child":
        return [{"age": {year: 34}, "employment_income": {year: 21600}, "monthly_employment_income": months(year, high)}, {"age": {year: 8}}]
    if kind == "pay, then unemployment, by month":
        return [{"age": {year: 34}, "employment_income": {year: 17600}, "unemployment_compensation": {year: 6000}, "monthly_employment_income": months(year, [2200] * 8 + [0] * 4), "monthly_unemployment_compensation": months(year, [0] * 8 + [1500] * 4)}, {"age": {year: 10}}]
    if kind == "pay by month, single adult":
        return [{"age": {year: 30}, "employment_income": {year: 14400}, "monthly_employment_income": months(year, [1500] * 6 + [900] * 6)}]
    raise ValueError(kind)


def run(kind, year, states):
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    for st in states:
        people = home(kind, year); names = [f"{st}{i}" for i in range(len(people))]
        s["people"].update(dict(zip(names, people)))
        for e in ("tax_units", "spm_units", "families"):
            s[e][st + e] = {"members": names}
        for n in names:
            s["marital_units"]["m" + n] = {"members": [n]}
        s["households"][st] = {"members": names, "state_code": {year: st}}
    sim = Simulation(situation=s)
    return {o: np.asarray(sim.calculate(o, str(year), map_to="household")).round(2).tolist() for o in OUT}


def find(kind, year, states, found, bad):
    try:
        got = run(kind, year, states)
        for i, st in enumerate(states):
            found[st] = [got[o][i] for o in OUT]
    except Exception as error:
        if len(states) == 1:
            bad[states[0]] = type(error).__name__ + ": " + re.sub(r"\s+", " ", str(error))[:260]
            return
        cut = len(states) // 2
        find(kind, year, states[:cut], found, bad); find(kind, year, states[cut:], found, bad)


for line in sys.stdin:
    q = json.loads(line); start = time.time(); found, bad = {}, {}
    find(q["kind"], q["year"], STATES, found, bad)
    print(json.dumps({**q, "found": found, "stops": bad, "seconds": round(time.time() - start)}), file=talk, flush=True)
