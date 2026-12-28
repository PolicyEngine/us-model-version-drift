"""calc.py <core folder> <tree> <out.json> <main|old|new> <here>: the model's answers for the homes of homes.py, alone and with another household before each home.

Homes share a run only if they enter the same calculated amounts, because one entry of a calculated amount empties it for the others. Homes with an entered zero run one by one."""
import collections, json, sys, time

core, tree, out, name, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np
import homes as K
from policyengine_us import CountryTaxBenefitSystem, Simulation

SYSTEM = CountryTaxBenefitSystem()
READ = {"CO": ["co_modified_agi", "co_additions", "co_sales_tax_refund"], "ME": ["me_sales_and_property_tax_fairness_credit_income", "me_sales_tax_fairness_credit", "me_property_tax_fairness_credit"],
        "TX": ["state_sales_tax_income_bracket"], "WA": ["wa_pte_tax_exempt_social_security"]}
WATCA = "watca_alternative_tax_magi"
FILL = {"social_security_retirement": 0, "social_security_survivors": 0, "tax_exempt_interest_income": 0, "taxable_private_pension_income": 0, "employment_income": 0, "rent": 0, "real_estate_taxes": 0}
LIVED = {"head": "is_tax_unit_head", "spouse": "is_tax_unit_spouse", "dependent": "is_tax_unit_dependent"}


def entries_of(h):
    e = dict(h["entries"])
    if name == "main" and K.BOND in e:  # main has no entry for the bond interest: its line 9 takes it
        bond = e.pop(K.BOND)
        e.setdefault(K.LINE9, bond)
    return e


def situation(homes, fill):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        y, tag = str(h["year"]), f"h{n}_"
        ids = []
        for i, p in enumerate(h["people"]):
            values = {k: v for k, v in p.items() if k != "role"}
            if fill:
                values = {**{k: v for k, v in FILL.items() if k in SYSTEM.variables}, **values}
            for role, flag in LIVED.items():
                values[flag] = p["role"] == role
            s["people"][f"{tag}{i}"] = {k: {y: v} for k, v in values.items()}
            ids.append(f"{tag}{i}")
        unit = {"members": ids, "filing_status": {y: h["status"]}, **{k: {y: v} for k, v in entries_of(h).items()}}
        if fill and name != "main":
            unit.setdefault(K.BOND, {y: 0.0})
        s["tax_units"][tag] = unit
        for group in ("families", "spm_units"):
            s[group][tag] = {"members": ids}
        s["households"][tag] = {"members": ids, "state_code": {y: h["state"]}}
        adults = [i for i, p in zip(ids, h["people"]) if p["role"] != "dependent"]
        for j, members in enumerate([adults, *[[i] for i in ids if i not in adults]]):
            s["marital_units"][f"{tag}m{j}"] = {"members": members}
    return s


def run(homes, other=None, fill=False, reform=None):
    """The answers for each home; `other` puts another household with these entries before each home."""
    line = []
    for h in homes:
        if other is not None:
            line.append({"year": h["year"], "state": h["state"], "status": "SINGLE", "people": [{"role": "head", "age": 64, "employment_income": 30_000.0}], "entries": other})
        line.append(h)
    sim = Simulation(situation=situation(line, fill), **({"reform": reform} if reform else {}))
    step, start, year = (1, 0, homes[0]["year"]) if other is None else (2, 1, homes[0]["year"])
    states, answers = {h["state"] for h in homes}, [{} for _ in homes]
    for state in sorted(states):
        for v in [WATCA] if reform else READ[state]:
            values = np.asarray(sim.calculate(v, year), dtype=float)
            for i, h in enumerate(homes):
                if h["state"] == state:
                    answers[i][v] = round(float(values[start + step * i]), 4)
    return answers


def groups(homes, numbers):
    g = collections.defaultdict(list)
    for i in numbers:
        h = homes[i]
        g[h["year"], tuple(sorted(set(entries_of(h)) - {K.BOND}))].append(i)
    return g


H, began = K.all_homes(), time.time()
zero = [i for i, h in enumerate(H) if 0.0 in h["entries"].values()]
result = {}


def collect(mode, numbers, reform=None, single=(), **x):
    r = result.setdefault(mode, {})
    for i in single:
        r.setdefault(i, {}).update(run([H[i]], reform=reform, **x)[0])
    for numbers in groups(H, [i for i in numbers if i not in single]).values():
        for i, a in zip(numbers, run([H[i] for i in numbers], reform=reform, **x)):
            r.setdefault(i, {}).update(a)
    print(mode, "reform" if reform else "", len(r), "homes", round(time.time() - began), "s", flush=True)


collect("alone", range(len(H)), single=zero)
for label, other in K.OTHERS.items():
    if name == "main" and K.BOND in other:
        other = {K.LINE9: other[K.LINE9]}
    collect(label, range(len(H)), other=other)
if name == "new":
    collect("defaults", [i for i in range(len(H)) if i not in zero], fill=True)
result["limits"] = {label: [run([h])[0], run([h], other=K.OTHERS["beside filer"])[0]] for label, h in K.limits()} if name != "main" else {label: [run([h])[0]] for label, h in K.limits()}
print("limits", round(time.time() - began), "s", flush=True)

# Colorado's refund income for other years: does a home that main finishes still finish, alone and after another home?
YEARS = (2000, 2005, 2009, 2010, 2012, 2013, 2014, 2015, 2018, 2020, 2021, 2022, 2023, 2024, 2027)
CASES = {"AGI 50,000, total 5,000": ({}, {"adjusted_gross_income": 50_000.0, K.TOTAL: 5_000.0}), "AGI 50,000, total 0": ({}, {"adjusted_gross_income": 50_000.0, K.TOTAL: 0.0}),
         "AGI 50,000, filer amount 5,000": ({}, {"adjusted_gross_income": 50_000.0, K.FILER: 5_000.0}), "AGI 50,000, filer amount 0": ({}, {"adjusted_gross_income": 50_000.0, K.FILER: 0.0}),
         "wages 33,000, benefits 20,000": ({"employment_income": 33_000.0, "social_security_retirement": 20_000.0}, {})}


def one_year(year, case, beside):
    person, entries = CASES[case]
    line = ([{"year": year, "state": "CO", "status": "SINGLE", "people": [{"role": "head", "age": 64}], "entries": {**({"adjusted_gross_income": 30_000.0} if entries else {}), beside: 7_500.0}}] if beside else []) + [{"year": year, "state": "CO", "status": "SINGLE", "people": [{"role": "head", "age": 64, **person}], "entries": entries}]
    try:
        return round(float(Simulation(situation=situation(line, False)).calculate("co_modified_agi", year)[-1]), 2)
    except Exception as error:
        return "stops: " + type(error).__name__


result["years"] = {f"{case} | {year}": [one_year(year, case, b) for b in (None, K.FILER, K.TOTAL)] for case in CASES for year in YEARS}
print("years", round(time.time() - began), "s", flush=True)

from policyengine_us.reforms.congress.watca.working_americans_tax_cut_act import watca_reform_object

late = [i for i, h in enumerate(H) if h["year"] == 2026 and h["state"] in ("CO", "TX")]
alone_zero = [i for i in late if i in zero][:8]
rest = [i for i in late if i not in zero]
collect("alone", rest + alone_zero, reform=watca_reform_object, single=alone_zero)
collect("beside filer", rest + alone_zero, reform=watca_reform_object, other=K.OTHERS["beside filer"])
json.dump(result, open(out, "w"))
