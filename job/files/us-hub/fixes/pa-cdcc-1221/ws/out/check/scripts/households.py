"""Compare Pennsylvania's care credit before and after the change on households worked by hand, then on random ones."""
import pathlib, subprocess, sys
import numpy as np
from policyengine_core.reforms import Reform
from policyengine_us import CountryTaxBenefitSystem, Simulation

WS = pathlib.Path(__file__).resolve().parents[3]
REPO = WS / "repo"
FILE = "policyengine_us/variables/gov/states/pa/tax/income/credits/pa_cdcc.py"
source = subprocess.run(["git", "-C", REPO, "show", f"HEAD:{FILE}"], check=True, capture_output=True, text=True).stdout
now = (REPO / FILE).read_text()
assert "receives_federal_credit" in now and "receives_federal_credit" not in source, "the two formulas are not what this script expects"
space = {}
exec(source, space)


class before(Reform):
    def apply(self):
        self.update_variable(space["pa_cdcc"])


def build(year, adults, kids, unit=None, state="PA", expenses=6_500, head=None):
    people = {}
    for i, wages in enumerate(adults):
        people[f"a{i}"] = {"age": {year: 35}, "employment_income": {year: wages}, "is_tax_unit_head": {year: i == 0}, "is_tax_unit_spouse": {year: i == 1}, "is_tax_unit_dependent": {year: False}}
    people["a0"].update({k: {year: v} for k, v in (head or {}).items()})
    for i, kid in enumerate(kids):
        kid = kid if isinstance(kid, dict) else {"age": kid}
        people[f"k{i}"] = {"is_tax_unit_dependent": {year: True}, "is_tax_unit_head": {year: False}, "is_tax_unit_spouse": {year: False}, **{k: {year: v} for k, v in kid.items()}}
    members = list(people)
    group = {"u": {"members": members}}
    tax = {"members": members, "tax_unit_childcare_expenses": {year: expenses}, "pa_use_tax": {year: 0}, **{k: {year: v} for k, v in (unit or {}).items()}}
    marital = {"adults": {"members": [m for m in members if m[0] == "a"]}, **{m: {"members": [m]} for m in members if m[0] == "k"}}
    return {"people": people, "families": group, "spm_units": group, "marital_units": marital, "tax_units": {"u": tax}, "households": {"u": {"members": members, "state_code": {year: state}}}}


HOH, JOINT, SEP = ({"filing_status": s} for s in ("HEAD_OF_HOUSEHOLD", "JOINT", "SEPARATE"))
# name, year, situation, then what each should be by hand: federal tax before credits, federal credit after its limit, state credit before, state credit after
CASES = [
    ("2024 wages equal the standard deduction", 2024, dict(adults=[21_900], kids=[7], unit=HOH), 0, 0, 930, 0),
    ("2024 one dollar over it", 2024, dict(adults=[21_901], kids=[7], unit=HOH), 0.10, 0.10, 930, 930),
    ("2024 couple at the standard deduction, two children", 2024, dict(adults=[20_000, 9_200], kids=[3, 12], unit=JOINT), 0, 0, 1_620, 0),
    ("2024 couple ten dollars over it", 2024, dict(adults=[20_000, 9_210], kids=[3, 12], unit=JOINT), 1, 1, 1_620, 1_620),
    ("2024 child aged 12", 2024, dict(adults=[40_000], kids=[12], unit=HOH), 1_841, 660, 660, 660),
    ("2024 child aged 13", 2024, dict(adults=[40_000], kids=[13], unit=HOH), 1_841, 0, 0, 0),
    ("2024 self-employed, self-employment tax but no income tax", 2024, dict(adults=[0], kids=[7], unit=HOH, head={"self_employment_income": 23_000}), 0, 0, 930, 0),
    ("2024 foreign tax credit uses all the tax", 2024, dict(adults=[25_000], kids=[7], unit={**HOH, "foreign_tax_credit": 310}), 310, 0, 900, 0),
    ("2024 foreign tax credit leaves one dollar", 2024, dict(adults=[25_000], kids=[7], unit={**HOH, "foreign_tax_credit": 309}), 310, 1, 900, 900),
    ("2024 gains taxed at 0%", 2024, dict(adults=[5_000], kids=[7], unit=HOH, head={"long_term_capital_gains": 30_000}), 0, 0, 750, 0),
    ("2024 couple with $500,000", 2024, dict(adults=[250_000, 250_000], kids=[3, 5], unit=JOINT), None, 1_200, 1_200, 1_200),
    ("2024 $500 of care costs", 2024, dict(adults=[22_000], kids=[7], unit=HOH, expenses=500), 10, 10, 155, 155),
    ("2024 disabled adult dependent", 2024, dict(adults=[40_000], kids=[{"age": 30, "is_incapable_of_self_care": True}], unit=HOH), 1_841, 660, 660, 660),
    ("2024 New Jersey resident", 2024, dict(adults=[40_000], kids=[7], unit=HOH, state="NJ"), 1_841, 660, 0, 0),
    ("2023 married, living apart, no federal tax", 2023, dict(adults=[13_000], kids=[5], unit=SEP, head={"is_separated": True}), 0, 0, 1_050, 0),
    ("2023 married, living apart, $15 of federal tax", 2023, dict(adults=[14_000], kids=[5], unit=SEP, head={"is_separated": True}), 15, 15, 1_050, 1_050),
    ("2023 married filing separately", 2023, dict(adults=[45_000], kids=[5], unit=SEP), None, 0, 0, 0),
    ("2022 couple at the standard deduction, two children", 2022, dict(adults=[15_000, 10_900], kids=[3, 5], unit=JOINT), 0, 0, 522, 0),
    ("2022 couple twenty dollars over it", 2022, dict(adults=[15_000, 10_920], kids=[3, 5], unit=JOINT), 2, 2, 522, 522),
    ("2025 wages equal the standard deduction", 2025, dict(adults=[23_625], kids=[7], unit=HOH), 0, 0, 900, 0),
    ("2025 $75 over it", 2025, dict(adults=[23_700], kids=[7], unit=HOH), 7.50, 7.50, 900, 900),
    ("2026 wages equal the standard deduction", 2026, dict(adults=[24_150], kids=[7], unit=HOH), 0, 0, 900, 0),
    ("2026 $50 over it", 2026, dict(adults=[24_200], kids=[7], unit=HOH), 5, 5, 900, 900),
]
failed = 0
print("household | federal tax, federal credit | state credit before, after | state tax before, after | net income change")
for name, year, spec, tax, credit, old, new in CASES:
    got = {}
    for label, reform in (("before", before), ("after", None)):
        sim = Simulation(situation=build(year, **spec), **({"reform": reform} if reform else {}))
        got[label] = {v: float(sim.calculate(v, year)[0]) for v in ("income_tax_before_credits", "cdcc", "pa_cdcc", "pa_income_tax", "household_net_income")}
    b, a = got["before"], got["after"]
    ok = all(want is None or abs(have - want) < 0.011 for have, want in ((a["income_tax_before_credits"], tax), (a["cdcc"], credit), (b["pa_cdcc"], old), (a["pa_cdcc"], new)))
    ok &= abs((a["pa_income_tax"] - b["pa_income_tax"]) - (old - new if spec.get("state", "PA") == "PA" else 0)) < 0.02
    ok &= abs((b["household_net_income"] - a["household_net_income"]) - (old - new if spec.get("state", "PA") == "PA" else 0)) < 0.02
    failed += not ok
    print("ok  " if ok else "DIFF", name, "|", round(a["income_tax_before_credits"], 2), round(a["cdcc"], 2), "|", round(b["pa_cdcc"], 2), round(a["pa_cdcc"], 2), "|", round(b["pa_income_tax"], 2), round(a["pa_income_tax"], 2), "|", round(a["household_net_income"] - b["household_net_income"], 2), flush=True)

for label, reform in (("before", before), ("after", None)):
    sim = Simulation(situation=build(2021, adults=[15_000], kids=[7], unit=HOH), **({"reform": reform} if reform else {}))
    print("2021", label, {v: round(float(sim.calculate(v, 2021)[0]), 2) for v in ("cdcc", "pa_cdcc", "pa_refundable_tax_credits", "taxsim_state_cdcc", "pa_income_tax")}, flush=True)

# Random households: the change should only ever remove the state credit where the federal one is zero.
rng = np.random.default_rng(12742)
for year in (2022, 2023, 2024, 2025, 2026):
    parts = {k: {} for k in ("people", "families", "spm_units", "marital_units", "tax_units", "households")}
    count = 250
    for n in range(count):
        couple = rng.random() < 0.4
        adults = [int(rng.choice([rng.integers(5_000, 45_000), rng.integers(20_000, 150_000)]))]
        if couple:
            adults.append(int(rng.integers(3_000, 60_000)))
        head = {}
        if rng.random() < 0.25:
            head["self_employment_income"] = int(rng.integers(1_000, 40_000))
        if rng.random() < 0.15:
            head["long_term_capital_gains"] = int(rng.integers(1_000, 60_000))
        if rng.random() < 0.15:
            head.update({"real_estate_taxes": 9_000, "deductible_interest_expense": 20_000})
        if rng.random() < 0.3:
            head["weekly_hours_worked"] = 40
        one = build(year, adults, [int(a) for a in rng.integers(0, 16, rng.integers(1, 4))], expenses=int(rng.integers(0, 12_000)), head=head)
        one["tax_units"]["u"].pop("pa_use_tax")
        for part, entries in one.items():
            for key, entry in entries.items():
                entry = dict(entry)
                if part != "people":
                    entry["members"] = [f"{m}_{n}" for m in entry["members"]]
                parts[part][f"{key}_{n}"] = entry
    out = {}
    for label, reform in (("before", before), ("after", None)):
        sim = Simulation(situation=parts, **({"reform": reform} if reform else {}))
        out[label] = {v: np.array(sim.calculate(v, year)) for v in ("cdcc", "cdcc_potential", "income_tax", "pa_cdcc", "pa_income_tax", "household_net_income")}
    b, a = out["before"], out["after"]
    want = np.where(b["cdcc"] > 0, b["pa_cdcc"], 0)
    checks = {
        "federal credit and tax unchanged": np.allclose(a["cdcc"], b["cdcc"]) and np.allclose(a["income_tax"], b["income_tax"]),
        "state credit is the old one, or 0 with no federal credit": np.allclose(a["pa_cdcc"], want, atol=0.01),
        "state tax moves by the credit": np.allclose(a["pa_income_tax"] - b["pa_income_tax"], b["pa_cdcc"] - a["pa_cdcc"], atol=0.05),
        "net income moves by the credit": np.allclose(b["household_net_income"] - a["household_net_income"], b["pa_cdcc"] - a["pa_cdcc"], atol=0.1),
    }
    failed += sum(not v for v in checks.values())
    print(year, f"{count} random households, {int((b['pa_cdcc'] > 0).sum())} with a state credit before, {int((b['pa_cdcc'] > a['pa_cdcc'] + .01).sum())} lose it;", checks, flush=True)

# Every yearly variable that moves for the issue's household.
system = CountryTaxBenefitSystem()
values = {}
for label, reform in (("before", before), ("after", None)):
    sim = Simulation(situation=build(2024, adults=[20_200], kids=[7], unit=HOH), **({"reform": reform} if reform else {}))
    values[label], errors = {}, 0
    for name in sorted(system.variables):
        try:
            values[label][name] = np.array(sim.calculate(name, 2024))
        except Exception:
            errors += 1
    print(label, len(values[label]), "variables computed,", errors, "raised an error", flush=True)
for name, old in values["before"].items():
    new = values["after"].get(name)
    if new is None:
        print("missing after:", name)
    elif old.dtype.kind in "fiub" and new.shape == old.shape and not np.allclose(old.astype(float), new.astype(float), atol=0.005, equal_nan=True):
        print("moves:", name, np.round(old.astype(float), 4).tolist(), "->", np.round(new.astype(float), 4).tolist())
print("households or checks that differ from the hand result:", failed)
sys.exit(bool(failed))
