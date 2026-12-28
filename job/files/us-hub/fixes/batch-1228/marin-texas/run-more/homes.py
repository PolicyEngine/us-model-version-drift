"""Work out made-up homes in Marin County and in Texas, once as entered and once with every blank entry filled the way the web service does."""
import json, sys
from enum import Enum
from policyengine_us import Simulation, CountryTaxBenefitSystem
SYS = CountryTaxBenefitSystem()
PLURAL = {e.key: e.plural for e in SYS.entities}
Y = "2026"


def fill(home, year):
    for v in SYS.variables.values():
        if v.definition_period not in ("year", "month", "eternity") or not v.is_input_variable() or "_data_year" in v.name:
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


def months(year, first, last=12, value=True, other=False):
    return {f"{year}-{m:02d}": value if first <= m <= last else other for m in range(1, 13)}


when = lambda x, y: x if isinstance(x, dict) else {y: x}


def home(year, people, house, unit=None, tax=None, marital=None):
    """tax and marital: lists of lists of names; by default everybody on their own."""
    names = list(people)
    alone = [[n] for n in names]
    group = lambda lists, k: {f"{k}{i}": {"members": list(g)} for i, g in enumerate(lists or alone)}
    return {
        "people": {n: {k: when(x, year) for k, x in p.items()} for n, p in people.items()},
        "families": {"f": {"members": names}},
        "marital_units": group(marital, "m"),
        "tax_units": group(tax, "t"),
        "spm_units": {"u": {"members": names, **{k: when(x, year) for k, x in (unit or {}).items()}}},
        "households": {"h": {"members": names, **{k: when(x, year) for k, x in house.items()}}},
    }


# --- Marin County ---
MARIN = {"county_str": "MARIN_COUNTY_CA", "state_code_str": "CA", "household_vehicles_owned": 0, "household_vehicles_value": 0}
CIT = lambda age, **k: {"age": age, "immigration_status": "CITIZEN", **k}
LPR = lambda age, **k: {"age": age, "immigration_status": "LEGAL_PERMANENT_RESIDENT", "ssi_qualifying_quarters_earnings": 0, **k}
FROM_SEP = {f"2026-{m:02d}": 1_233.94 if m >= 9 else 0 for m in range(1, 13)}
SSI_SEP = {f"2026-{m:02d}": 994 if m >= 9 else 0 for m in range(1, 13)}
ab = [["a", "b"]]
MARIN_HOMES = [
    ("parent of 45, dependent of 19", {"a": CIT(45), "b": CIT(19)}, ab, None),
    ("disabled parent of 45, dependent of 19", {"a": CIT(45, is_disabled=True), "b": CIT(19)}, ab, None),
    ("parent of 66, dependent of 19", {"a": CIT(66, ssi=0), "b": CIT(19)}, ab, None),
    ("couple of 45 and 44, dependent of 19", {"a": CIT(45), "b": CIT(44), "c": CIT(19)}, [["a", "b", "c"]], [["a", "b"], ["c"]]),
    ("parent of 45, disabled dependent of 20 on CAPI", {"a": CIT(45), "b": LPR(20, is_disabled=True, ca_capi_person={f"2026-{m:02d}": 1_233.94 for m in range(1, 13)})}, ab, None),
    ("disabled adult of 40, partner of 68 on CAPI (also: registered domestic partners)", {"a": CIT(40, is_disabled=True), "b": LPR(68)}, None, None),
    ("the same two with one marital unit", {"a": CIT(40, is_disabled=True), "b": LPR(68)}, None, ab),
    ("unmarried partners of 40 and 38, the second with $500 a month", {"a": CIT(40), "b": CIT(38, veterans_benefits=6_000)}, None, None),
    ("parent of 45, dependent of 23", {"a": CIT(45), "b": CIT(23, is_tax_unit_dependent=True)}, ab, None),
]
# --- Texas ---
UP = {"takes_up_csfp_if_eligible": True}
SNAP = {"takes_up_snap_if_eligible": True}
NOSNAP = {"takes_up_snap_if_eligible": False}
W = "employment_income_before_lsr"
TX = {"state_code": "TX"}
ALIMONY = {"age": 61, W: 19_000, "alimony_income": 2_400, "rent": 14_400, **UP}
P = lambda age, wages, **k: {"a": {"age": age, W: wages, **k}}
TEXAS_HOMES = []


def show(place, year, label, build, out):
    row = {}
    for how in ("as entered", "blanks filled"):
        h = build()
        if how == "blanks filled":
            fill(h, year)
        try:
            row[how] = out(Simulation(situation=h), year, how)
        except Exception as error:
            row[how] = f"STOPS {type(error).__name__}: {str(error)[-160:]}"
    print("ROW", sys.argv[1], place, year, label, json.dumps(row), flush=True)


def marin(s, year, how):
    v = lambda name: [round(float(s.calculate(name, f"{year}-{m:02d}").sum()), 2) for m in range(1, 13)]
    relief = v("ca_marin_general_relief")
    row = {"year": round(sum(relief), 2), "months": relief}
    if how == "as entered":
        row["snap"] = round(sum(v("snap")), 2)
        row["dependent"] = [bool(x) for x in s.calculate("is_tax_unit_dependent", year)]
    return row


def texas(s, year, how):
    return [round(float(x), 2) for x in s.calculate("commodity_supplemental_food_program", year)]


for label, people, tax, marital in MARIN_HOMES:
    show("MARIN", Y, label, lambda: home(Y, people, MARIN, None, tax, marital), marin)
for year, label, people, unit, pair in TEXAS_HOMES:
    show("TEXAS", year, label, lambda: home(year, people, TX, unit, [list(people)], pair), texas)
