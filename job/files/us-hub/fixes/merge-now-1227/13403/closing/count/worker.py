"""One version of the model: made-up homes in each year from 1991 to 2016, with different sets of entries. Arguments: tree, core folder, output file, probe or not."""
import json, os, random, sys, time

TREE, CORE, OUT, PROBE = sys.argv[1:5]
sys.path[:0] = [CORE, TREE]
os.chdir(TREE)
import numpy as np
import policyengine_us, yaml
from policyengine_us import Simulation

assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
with open(TREE + "/policyengine_us/parameters/gov/irs/gross_income/sources.yaml") as f:
    SOURCES = next(iter(yaml.safe_load(f)["values"].values()))
PARTS = SOURCES + ["dependent_taxable_social_security", "total_unemployment_compensation", "excluded_medicaid_waiver_payments", "long_term_capital_gains", "short_term_capital_gains"]
SEED, YEARS = 13403, range(1991, 2017)


def taxed(income, ss):
    c = income + ss / 2
    first = min(ss / 2, max(0, c - 25_000) / 2)
    return round(first if c < 34_000 else min(0.85 * (c - 34_000) + min(first, 4_500), 0.85 * ss), 2)


def home(rng, number, alaska=True):
    if number < 0:
        return FIXED[-number - 1]
    adults = rng.choice([1, 1, 2])
    people = [dict(age=rng.randint(25, 75), wages=rng.choice([0, round(rng.uniform(2_000, 60_000), 2)]), interest=rng.choice([0, 0, round(rng.uniform(1, 3_000), 2)]), ss=0, dep=False) for _ in range(adults)]
    for _ in range(rng.choice([0, 1, 1, 2, 3])):
        age = rng.randint(0, 24)
        people.append(dict(age=age, wages=round(rng.uniform(100, 9_000), 2) if age >= 14 and rng.random() < 0.7 else 0, interest=rng.choice([0, 0, 0, round(rng.uniform(1, 28_000), 2)]),
                           ss=rng.choice([0, 0, 0, rng.randint(1_000, 9_000)]), dep=True))
    return dict(state=rng.choice(STATES if alaska else [x for x in STATES if x != 'AK']), people=people)


STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
person = lambda age, wages=0, interest=0, ss=0, dep=False: dict(age=age, wages=wages, interest=interest, ss=ss, dep=dep)
FIXED = [dict(state="FL", people=[person(40, 16_140), person(16, 5_400, dep=True)]), dict(state="NV", people=[person(40, 20_000), person(16, 0, 26_000, 4_000, True)]), dict(state="CA", people=[person(35, 12_000)])]
# (entered gross income, entered parts): all = everybody's own; filers = the dependents' is left blank
PATTERNS = [("none", "none"), ("all", "none"), ("filers", "none"), ("none", "all"), ("filers", "all"), ("all", "all"), ("none", "no jobless pay"), ("filers", "no jobless pay"), ("none", "no waiver pay"), ("filers", "no waiver pay")]
r = random.Random(SEED)
while len(PATTERNS) < 30:
    PATTERNS.append((r.choice(["none", "filers", "all"]), sorted(r.sample(PARTS, r.randint(len(PARTS) - 6, len(PARTS) - 1)))))
HOMES = []
r = random.Random(SEED + 1)
for b in range(30):
    HOMES.append([home(r, n, b >= 20) for n in ([-1, -2, -3] if b < 10 else []) + list(range(47 if b < 10 else 50))])


def situation(homes, pattern, year):
    gross, parts = pattern
    d = {k: {} for k in ("people", "households", "tax_units", "families", "spm_units", "marital_units")}
    for h, one in enumerate(homes):
        names = []
        for i, p in enumerate(one["people"]):
            name = f"h{h}p{i}"
            names.append(name)
            ss = taxed(p["wages"] + p["interest"], p["ss"]) if p["dep"] else 0
            true = {part: 0 for part in PARTS}
            true.update(irs_employment_income=p["wages"], taxable_interest_income=p["interest"], taxable_social_security=ss, dependent_taxable_social_security=ss)
            x = dict(age=p["age"], employment_income=p["wages"], taxable_interest_income=p["interest"], social_security_survivors=p["ss"], is_tax_unit_dependent=p["dep"])
            chosen = PARTS if parts == "all" else [] if parts == "none" else [q for q in PARTS if q != {"no jobless pay": "total_unemployment_compensation", "no waiver pay": "excluded_medicaid_waiver_payments"}.get(parts)] if isinstance(parts, str) else parts
            x.update({q: true[q] for q in chosen})
            if gross == "all" or gross == "filers" and not p["dep"]:
                x["irs_gross_income"] = round(p["wages"] + p["interest"] + ss, 2)
            d["people"][name] = {k: {str(year): v} for k, v in x.items()}
        adults = [n for n, p in zip(names, one["people"]) if not p["dep"]]
        d["marital_units"][f"m{h}"] = {"members": adults}
        for n in names[len(adults):]:
            d["marital_units"]["m" + n] = {"members": [n]}
        d["households"][f"h{h}"] = {"members": names, "state_code": {str(year): one["state"]}}
        d["tax_units"][f"t{h}"] = {"members": names}
        d["families"][f"f{h}"] = {"members": names}
        d["spm_units"][f"s{h}"] = {"members": names, "phone_cost": {str(year): 360}}
    return d


def value(sim, name, year):
    try:
        return [round(float(v), 6) for v in np.asarray(sim.calculate(name, year))]
    except Exception as e:
        return f"{type(e).__name__}: {str(e).splitlines()[0][:200]}"


def spans(years):
    out = []
    for y in years:
        if out and out[-1][1] == y - 1:
            out[-1][1] = y
        else:
            out.append([y, y])
    return ", ".join(f"{a}-{b}" if a != b else str(a) for a, b in out)


def probe():
    print("## Each state and year, one parent and a working teenager, everybody's gross income entered and nothing else but wages (main): why it stops")
    why = {}
    for y in range(1991, 2015):
        for st in STATES:
            for who, one in (("with a dependent", FIXED[0]), ("adult alone", FIXED[2])):
                got = value(Simulation(situation=situation([dict(one, state=st)], ("all", "none"), y)), "fcc_gross_income_person", y)
                why.setdefault((who, got.replace(f"{y}-01-01", "YEAR") if isinstance(got, str) else "gives"), []).append((st, y))
    for (who, text), rows in why.items():
        print(who, "|", text, "|", len(rows), "| years", spans(sorted({y for _, y in rows})), "| states", len({st for st, _ in rows}) if len({st for st, _ in rows}) > 3 else sorted({st for st, _ in rows}))
    print("## Which part stops, with only wages and interest entered (main)")
    stops = {}
    for y in range(1991, 2016):
        sim = Simulation(situation=situation([FIXED[0]], ("none", "none"), y))
        for name in ["is_tax_unit_dependent", *PARTS, "irs_gross_income", "fcc_gross_income_person", "spm_unit_fpg"]:
            got = value(sim, name, y)
            if isinstance(got, str):
                stops.setdefault((name, got.replace(f"{y}-01-01", "YEAR")), []).append(y)
    for (name, text), years in stops.items():
        print(f"{name} | {spans(years)} | {text}")
    print("## Which entry main needs before it can rebuild a dependent's income: everything entered but one")
    for y in (2010, 2011, 2012, 2013, 2014):
        need = []
        for part in PARTS:
            got = value(Simulation(situation=situation([FIXED[0]], ("none", [q for q in PARTS if q != part]), y)), "fcc_gross_income_person", y)
            if isinstance(got, str):
                need.append((part, got.replace(f"{y}-01-01", "YEAR")))
        only = value(Simulation(situation=situation([FIXED[0]], ("none", [n for n, _ in need]), y)), "fcc_gross_income_person", y)
        print(y, "needed:", [n for n, _ in need], "| with only these entered:", only)
        if y in (2012, 2014):
            for n, text in need:
                print("   without", n, "->", text)


start = time.time()
if PROBE != "probe":
    bad, count = [], 0
    for y in range(1991, 2015):
        for st in STATES:
            got = value(Simulation(situation=situation([dict(FIXED[0], state=st)], ("all", "none"), y)), "fcc_gross_income_person", y)
            count += 1
            if got != [16140.0, 5400.0]:
                bad.append((st, y, got))
    print("sweep: states x years 1991-2014", count, "not [16140, 5400]:", len(bad), bad[:10], flush=True)
if PROBE == "probe":
    probe()
    print("probe took", round(time.time() - start), "s", flush=True)
with open(OUT, "w") as f:
    for y in YEARS:
        for b, pattern in enumerate(PATTERNS):
            sim = Simulation(situation=situation(HOMES[b], pattern, y))
            names = ["fcc_gross_income_person", "fcc_fpg_ratio", "lifeline", "broadband_cost_after_lifeline"] + (["household_net_income"] if y > 2014 and b < 10 else [])
            f.write(json.dumps([y, b, {n: value(sim, n, y) for n in names}]) + "\n")
        print(y, round(time.time() - start), "s", flush=True)
json.dump([PATTERNS, HOMES], open(OUT + ".homes", "w"))
