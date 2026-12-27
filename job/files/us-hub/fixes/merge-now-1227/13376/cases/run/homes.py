"""Work out the Texas food packages of a few made-up homes, once as entered and once with every blank entry filled the way the web service does."""
import json, sys
from enum import Enum
from policyengine_us import Simulation, CountryTaxBenefitSystem
SYS = CountryTaxBenefitSystem()
PLURAL = {e.key: e.plural for e in SYS.entities}


def fill(home, year):
    n = 0
    for v in SYS.variables.values():
        if v.definition_period not in ("year", "month", "eternity") or not v.is_input_variable():
            continue
        if "_data_year" in v.name:
            continue
        if v.value_type is Enum:
            d = v.default_value.name
        elif isinstance(v.default_value, (int, float, bool)):
            d = v.default_value
        else:
            continue
        for ent in home.get(PLURAL[v.entity.key], {}).values():
            if v.name not in ent:
                ent[v.name] = {year: d}
                n += 1
    return n


def home(year, people, unit=None, couple=False, state="TX"):
    names = list(people)
    when = lambda x: x if isinstance(x, dict) else {year: x}
    marital = {"m": {"members": names}} if couple else {f"s{n}": {"members": [n]} for n in names}
    return {
        "people": {n: {k: when(x) for k, x in p.items()} for n, p in people.items()},
        "families": {"f": {"members": names}},
        "marital_units": marital,
        "tax_units": {"t": {"members": names}},
        "spm_units": {"u": {"members": names, **{k: when(x) for k, x in (unit or {}).items()}}},
        "households": {"h": {"members": names, "state_code": {year: state}}},
    }


def months(year, first, last=12):
    return {f"{year}-{m:02d}": first <= m <= last for m in range(1, 13)}


UP = {"takes_up_csfp_if_eligible": True}
SNAP = {"takes_up_snap_if_eligible": True}
WAGES = "employment_income_before_lsr"
FIXED = {"csfp_countable_income": 14_000, "tx_dta_csfp_countable_income": 14_000, "spm_unit_fpg": 10_000}
ALIMONY = {"age": 61, WAGES: 19_000, "alimony_income": 2_400, "rent": 14_400, **UP}
HOMES = [
    ("2026", "61, $19,000 wages, $2,400 alimony, SNAP all year", {"a": ALIMONY}, SNAP, False),
    ("2025", "61, $19,000 wages, $2,400 alimony, SNAP all year", {"a": ALIMONY}, SNAP, False),
    ("2024", "61, $19,000 wages, $2,400 alimony, SNAP all year", {"a": ALIMONY}, SNAP, False),
    ("2026", "73, $26,157 wages, SNAP from October", {"a": {"age": 73, WAGES: 26_157, **UP}}, SNAP, False),
    ("2026", "61, $30,000 wages, SSI from December", {"a": {"age": 61, WAGES: 30_000, "receives_ssi": months(2026, 12), **UP}}, None, False),
    ("2026", "61, $30,000 wages, SSI until November", {"a": {"age": 61, WAGES: 30_000, "receives_ssi": months(2026, 1, 11), **UP}}, None, False),
    ("2026", "67, $20,000 wages, no help", {"a": {"age": 67, WAGES: 20_000, **UP}}, None, False),
    ("2026", "67, $30,000 wages, no help", {"a": {"age": 67, WAGES: 30_000, **UP}}, None, False),
    ("2026", "couple 68 and 66, $33,290 wages, SSI all year for one, SNAP from October",
     {"a": {"age": 68, "receives_ssi": True, **UP}, "b": {"age": 66, WAGES: 33_290, **UP}}, {"receives_snap": months(2026, 10)}, True),
    ("2025", "older case: 65, no income, income figures set to 14,000 and guideline 10,000", {"a": {"age": 65}}, FIXED, False),
    ("2025", "the same with SNAP and SSI set to zero", {"a": {"age": 65, "ssi": 0}}, {**FIXED, "snap": 0}, False),
    ("2026", "partner case: 62, $22,000 wages, nothing else entered", {"a": {"age": 62, "is_disabled": False, WAGES: 22_000}}, None, False),
    ("2026", "the same without taking up SNAP", {"a": {"age": 62, "is_disabled": False, WAGES: 22_000}}, {"takes_up_snap_if_eligible": False}, False),
    ("2026", "62, $20,700 wages, without SNAP", {"a": {"age": 62, WAGES: 20_700}}, {"takes_up_snap_if_eligible": False}, False),
    ("2026", "62, $20,748 wages, without SNAP", {"a": {"age": 62, WAGES: 20_748}}, {"takes_up_snap_if_eligible": False}, False),
    ("2026", "62, $20,749 wages, without SNAP", {"a": {"age": 62, WAGES: 20_749}}, {"takes_up_snap_if_eligible": False}, False),
    ("2027", "61, $30,000 wages, SSI from December", {"a": {"age": 61, WAGES: 30_000, "receives_ssi": months(2027, 12), **UP}}, None, False),
]
for year, label, people, unit, couple in HOMES:
    row = {}
    for how in ("as entered", "blanks filled"):
        h = home(year, people, unit, couple)
        if how == "blanks filled":
            count = fill(h, year)
        try:
            s = Simulation(situation=h)
            row[how] = [round(float(x), 2) for x in s.calculate("commodity_supplemental_food_program", year)]
            if how == "as entered":
                row["within the limit"] = [bool(x) for x in s.calculate("tx_dta_csfp_income_eligible", year)]
                row["eligible"] = [bool(x) for x in s.calculate("commodity_supplemental_food_program_eligible", year)]
                row["ssi by month"] = [round(float(s.calculate("ssi", f"{year}-{m:02d}")[0]), 1) for m in (1, 9, 10, 12)]
                row["snap by month"] = [round(float(s.calculate("snap", f"{year}-{m:02d}")[0]), 1) for m in (1, 9, 10, 12)]
        except Exception as error:
            row[how] = f"STOPS {type(error).__name__}: {str(error)[-160:]}"
    print("ROW", sys.argv[1], year, label, json.dumps(row), flush=True)
print("filled entries in the last home:", count)

s = Simulation(situation=home("2026", {"a": {"age": 62, "is_disabled": False, WAGES: 22_000}}, None, False))
for m in range(1, 13):
    row = {v: round(float(s.calculate(v, f"2026-{m:02d}")[0]), 2) for v in ("snap_gross_income", "snap_net_income", "snap_expected_contribution", "snap_max_allotment", "snap_min_allotment", "snap")}
    print("PARTNER", sys.argv[1], m, json.dumps(row), flush=True)
