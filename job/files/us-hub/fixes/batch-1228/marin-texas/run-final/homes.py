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
    ("single adult of 30", {"a": CIT(30)}, None, None),
    ("couple of 31 (DACA) and 37", {"a": {"age": 31, "immigration_status": "DACA"}, "b": CIT(37)}, ab, ab),
    ("disabled adult of 50", {"a": CIT(50, is_disabled=True)}, None, None),
    ("adult of 43, unmarried partner of 68 on CAPI", {"a": CIT(43), "b": LPR(68)}, None, None),
    ("unmarried partners of 40 and 38, both able to work", {"a": CIT(40), "b": CIT(38)}, None, None),
    ("unmarried partners of 40 and 38, the second disabled", {"a": CIT(40), "b": CIT(38, is_disabled=True)}, None, None),
    ("couple of 45 and 50, the second disabled", {"a": CIT(45), "b": CIT(50, is_disabled=True)}, ab, ab),
    ("adult of 25 beside a couple of 45 (citizen) and 43 (undocumented)", {"a": CIT(45), "b": {"age": 43, "immigration_status": "UNDOCUMENTED"}, "c": CIT(25)}, [["a", "b"], ["c"]], [["a", "b"], ["c"]]),
    ("couple of 35 and 34 with a housemate of 68 on CAPI", {"a": CIT(35), "b": CIT(34), "c": LPR(68)}, [["a", "b"], ["c"]], [["a", "b"], ["c"]]),
    ("adult of 67, CAPI from September", {"a": LPR(67, ca_capi_person=FROM_SEP)}, None, None),
    ("disabled adult of 50, SSI from September", {"a": CIT(50, is_disabled=True, ssi=SSI_SEP)}, None, None),
    ("adult of 40, eligible from October", {"a": CIT(40, ca_marin_general_relief_eligible_person=months(2026, 10))}, None, None),
    ("adult of 40, eligible July to December", {"a": CIT(40, ca_marin_general_relief_eligible_person=months(2026, 7))}, None, None),
    ("adult of 40 beside a partner of 38 who earns $4,000 a month", {"a": CIT(40), "b": CIT(38, employment_income_before_lsr=48_000)}, None, None),
    ("adult of 43 beside a partner of 68 on CAPI with $200 a month of other income", {"a": CIT(43), "b": LPR(68, veterans_benefits=2_400)}, None, None),
]
DEP = {"is_tax_unit_dependent": True, "is_tax_unit_spouse": False}
MARIN_HOMES += [
    ("disabled parent of 45, dependent of 19", {"a": CIT(45, is_disabled=True), "b": CIT(19, **DEP)}, ab, None),
    ("parent of 45, dependent of 19", {"a": CIT(45), "b": CIT(19, **DEP)}, ab, None),
    ("parent of 45, blind dependent of 20 on CAPI", {"a": CIT(45), "b": LPR(20, is_blind=True, **DEP)}, ab, None),
    ("couple of 45 and 44, dependent of 19", {"a": CIT(45), "b": CIT(44), "c": CIT(19, **DEP)}, [["a", "b", "c"]], [["a", "b"], ["c"]]),
    ("adult of 43 and partner of 68 on CAPI, one marital unit", {"a": CIT(43), "b": LPR(68)}, None, ab),
    ("adult of 40 with a condition, not entered", {"a": CIT(40)}, None, None),
    ("unmarried partners of 40 and 38, the second with $500 a month", {"a": CIT(40), "b": CIT(38, veterans_benefits=6_000)}, None, None),
    ("unmarried partners of 40 and 38, the second with $200 a month", {"a": CIT(40), "b": CIT(38, veterans_benefits=2_400)}, None, None),
]
# --- Texas ---
UP = {"takes_up_csfp_if_eligible": True}
SNAP = {"takes_up_snap_if_eligible": True}
NOSNAP = {"takes_up_snap_if_eligible": False}
W = "employment_income_before_lsr"
TX = {"state_code": "TX"}
ALIMONY = {"age": 61, W: 19_000, "alimony_income": 2_400, "rent": 14_400, **UP}
P = lambda age, wages, **k: {"a": {"age": age, W: wages, **k}}
TEXAS_HOMES = [
    ("2026", "61, $19,000 wages, $2,400 alimony, SNAP all year", {"a": ALIMONY}, SNAP, None),
    ("2025", "61, $19,000 wages, $2,400 alimony, SNAP all year", {"a": ALIMONY}, SNAP, None),
    ("2026", "62, $22,000 wages, nothing about SNAP (partner case)", P(62, 22_000, is_disabled=False), None, None),
    ("2026", "62, $22,000 wages, no SNAP", P(62, 22_000, is_disabled=False), NOSNAP, None),
    ("2026", "62, $20,700 wages, nothing about SNAP (partner case)", P(62, 20_700, is_disabled=False), None, None),
    ("2026", "62, $20,748 wages, no SNAP", P(62, 20_748), NOSNAP, None),
    ("2026", "62, $20,749 wages, no SNAP", P(62, 20_749), NOSNAP, None),
    ("2026", "62, $23,900 wages, nothing about SNAP", P(62, 23_900), None, None),
    ("2026", "62, $24,000 wages, nothing about SNAP", P(62, 24_000), None, None),
    ("2026", "62, $26,000 wages, nothing about SNAP", P(62, 26_000), None, None),
    ("2026", "73, $26,157 wages, SNAP from October", P(73, 26_157, **UP), SNAP, None),
    ("2026", "61, $30,000 wages, SSI from December", P(61, 30_000, receives_ssi=months(2026, 12), **UP), None, None),
    ("2026", "61, $30,000 wages, SSI until November", P(61, 30_000, receives_ssi=months(2026, 1, 11), **UP), None, None),
    ("2026", "59, $19,000 wages, SNAP all year", P(59, 19_000, **UP), SNAP, None),
    ("2026", "couple 68 and 66, $33,290 wages, SSI all year for one, SNAP from October",
     {"a": {"age": 68, "receives_ssi": True, **UP}, "b": {"age": 66, W: 33_290, **UP}}, {"receives_snap": months(2026, 10)}, ab),
]


THREE = lambda wages: {"a": {"age": 62, "is_disabled": False}, "b": {"age": 34, W: wages}, "c": {"age": 32}}
TEXAS_HOMES += [
    ("2026", "62 with adults of 34 and 32, $40,000 wages", THREE(40_000), None, None),
    ("2026", "62 with adults of 34 and 32, $43,000 wages", THREE(43_000), None, None),
    ("2026", "couple 68 and 66, $33,290 wages, no SNAP before October", {"a": {"age": 68, "receives_ssi": True, "ssi": 0, **UP}, "b": {"age": 66, W: 33_290, "ssi": 0, **UP}}, {"receives_snap": months(2026, 10), "snap": 0}, ab),
]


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
    return row


def texas(s, year, how):
    row = [round(float(x), 2) for x in s.calculate("commodity_supplemental_food_program", year)]
    return row if how != "as entered" else row + ["snap", [round(float(s.calculate("snap", f"{year}-{m:02d}").sum()), 2) for m in (1, 9, 10, 12)]]


for label, people, tax, marital in MARIN_HOMES:
    show("MARIN", Y, label, lambda: home(Y, people, MARIN, None, tax, marital), marin)
for year, label, people, unit, pair in TEXAS_HOMES:
    show("TEXAS", year, label, lambda: home(year, people, TX, unit, [list(people)], pair), texas)
