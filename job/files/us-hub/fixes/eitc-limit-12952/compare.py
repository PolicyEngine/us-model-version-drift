"""Compare each amount projected from its 2027 IRS value with the statute's own base, 2013-2100."""
import json
import math
from fractions import Fraction

from policyengine_us.system import system
from policyengine_core.parameters.operations.get_parameter import get_parameter

P = system.parameters
C = get_parameter(P, "gov.irs.indexing.c_cpi_u")
U = get_parameter(P, "gov.irs.uprating")
F = lambda v: Fraction(repr(float(v)))
def near(x, step):
    q = x / step; w = math.floor(q); return (w + (q - w >= Fraction(1, 2))) * step
def down(x, step):
    return math.floor(x / step) * step
def at(name, y):
    return get_parameter(P, name)(f"{y}-01-01")
def ratio(index, y, base):
    return max(F(index(f"{y}-01-01")) / F(index(f"{base}-01-01")), Fraction(1))
E = "gov.irs.credits.eitc.phase_out"
out = {"index": {y: [C(f"{y}-01-01"), U(f"{y}-01-01")] for y in [1996, 2009, 2012, 2018, 2021, 2026, 2027, 2028, 2035, 2036, 2050, 2100]}}
rows = {
    "limit, 10,000 from 2021 on the uprating index": lambda y: (at(E + ".max_investment_income", y), float(down(10000 * ratio(U, y, 2021), 50))),
    "limit, 10,000 from 2021 on c_cpi_u": lambda y: (at(E + ".max_investment_income", y), float(down(10000 * ratio(C, y, 2021), 50))),
    "start no children": lambda y: (at(E + ".start[0].amount", y), float(near(5280 * ratio(C, y, 1996), 10))),
    "start one child": lambda y: (at(E + ".start[1].amount", y), float(near(11610 * ratio(C, y, 1996), 10))),
    "joint start no children": lambda y: (at(E + ".start[0].amount", y) + at(E + ".joint_bonus[0].amount", y), float(near(5280 * ratio(C, y, 1996) + 5000 * ratio(C, y, 2009), 10))),
    "joint start one child": lambda y: (at(E + ".start[1].amount", y) + at(E + ".joint_bonus[1].amount", y), float(near(11610 * ratio(C, y, 1996) + 5000 * ratio(C, y, 2009), 10))),
    "amt 28% threshold": lambda y: (at("gov.irs.income.amt.brackets[1].threshold", y), float(near(175000 * ratio(C, y, 2012), 100))),
}
for name, f in rows.items():
    first = 2022 if "limit" in name else 2015
    d = {}
    for y in range(first, 2101):
        now, law = f(y)
        if abs(now - law) > 1e-6:
            d[y] = [now, law]
    out[name] = d
    print(name, len(d), "years differ")
    for y, v in d.items():
        print("  ", y, v, round(v[0] - v[1], 2))
print(out["index"])
json.dump(out, open("out/compare.json", "w"), indent=1)
