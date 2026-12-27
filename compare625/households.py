"""Ordinary made-up households through the public API's own code, for one year.
    python households.py OUT.json YEAR GROUP
GROUP watch: the eight households of our release check, each in its own year (YEAR is ignored). more: ten others, for YEAR.
Each one twice: as entered, and with every missing variable added the way the API does it for a full calculation."""
import json, sys, time
from importlib.metadata import version
from policyengine_api.country import COUNTRIES
from policyengine_api.services.household_calculation_service import add_yearly_variables, drop_deprecated_inputs

out, year, group = sys.argv[1:4]


def home(state, adults, children=(), **unit):
    who = {("you" if i == 0 else f"partner{i}"): {"age": a, "employment_income": w, "is_medicaid_eligible": None, **more} for i, (a, w, more) in enumerate(adults)}
    who |= {f"child{i + 1}": {"age": a, "is_tax_unit_dependent": True} for i, a in enumerate(children)}
    m = lambda *v: {"members": list(who), **{x: None for x in v}}
    return {"people": who, "families": {"f": m()}, "marital_units": {"m": {"members": [n for n in who if n[:5] != "child"]}},
            "tax_units": {"t": m("income_tax", "state_income_tax", "aca_ptc", "eitc", "ctc")}, "spm_units": {"s": {**m("snap", "spm_unit_net_income"), **unit}},
            "households": {"h": {**m("household_net_income"), "state_name": state}}}


MORE = {
    "us/single_IN_8000": home("IN", [(35, 8000, {})]), "us/single_NY_16000": home("NY", [(45, 16000, {})]), "us/single_GA_9000": home("GA", [(35, 9000, {})]),
    "us/single_works_enough_PA": home("PA", [(35, 15500, {})]), "us/parent_child4_OH_5000": home("OH", [(28, 5000, {})], [4]),
    "us/couple_AZ_90000": home("AZ", [(50, 60000, {}), (48, 30000, {})], [15]), "us/couple_pension_CO": home("CO", [(68, 0, {"social_security_retirement": 9000}), (67, 0, {})]),
    "us/single_AR_22000": home("AR", [(30, 22000, {})]), "us/single_assets_FL": home("FL", [(62, 0, {})], snap_assets=3500), "us/couple_child_TX_52000": home("TX", [(33, 52000, {}), (31, 0, {})], [2]),
}
cases = json.load(open(sys.argv[0].replace("households.py", "watch_cases.json"))) if group == "watch" else {k: {"year": year, "household": h} for k, h in MORE.items()}
res = {}
for name, case in cases.items():
    c, y = name[:2], case["year"]
    dated = {g: {r: {k: v if k == "members" else {y: v} for k, v in rec.items()} for r, rec in rs.items()} for g, rs in case["household"].items()}
    for way in ("entered", "full"):
        t = time.time(); h = json.loads(json.dumps(dated))
        if way == "full": h = drop_deprecated_inputs(add_yearly_variables(h, c, COUNTRIES)).household
        r = COUNTRIES.get(c).calculate(h, None)
        res[f"{way}/{name}/{y}"] = {"household": r.household, "warnings": list(r.warnings)}
        print(way, name, y, round(time.time() - t), "s", flush=True)
json.dump({"versions": {p: version(p) for p in ("policyengine", "policyengine-us", "policyengine-uk", "policyengine-core")}, "results": res}, open(out, "w"), sort_keys=True, default=lambda v: f"{type(v).__name__} {v}")  # a few inputs are dates
