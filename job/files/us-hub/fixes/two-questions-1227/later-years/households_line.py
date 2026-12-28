"""On a GitHub runner: fetch one main commit of policyengine-us and calculate ordinary homes with the poverty line as it is and with a line twice as high from 2030, one at a time."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
TREE, BASE = "/w/change-tree", "c1ef40bfdf77574db6c678944ed5b538a006ccf1"
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", BASE]).returncode:
        break
    time.sleep(20)
subprocess.run(["git", "-C", TREE, "checkout", "-q", "FETCH_HEAD"], check=True)
print("ran at", subprocess.run(["git", "-C", TREE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
CODE = r'''
import os, sys, time
sys.path[:0] = [CORE_, TREE_]
os.chdir(TREE_)
from policyengine_us import Simulation, CountryTaxBenefitSystem
YEARS = list(range(2026, 2037)); ALL = list(range(2024, 2037))
system = CountryTaxBenefitSystem()
P = system.parameters
def at(path, year, md="01-01"):
    node = P
    for part in path.split("."):
        node = node[part] if hasattr(node, "__getitem__") and not hasattr(node, part) else getattr(node, part)
    v = node(f"{year}-{md}")
    return v
def row(name, f, fmt="{:.4g}"):
    out = []
    for y in YEARS:
        try:
            v = f(y); out.append(fmt.format(float(v)))
        except Exception as e:
            out.append("ERR " + str(e)[:40])
    print("PAR", name.ljust(44), " ".join(o.rjust(9) for o in out), flush=True)
print("YEARS".ljust(48), " ".join(str(y).rjust(9) for y in YEARS))
cola = lambda y: at("gov.ssa.uprating", y)
fpg1 = lambda y: P.gov.hhs.fpg(f"{y}-01-01").first_person.CONTIGUOUS_US
fpga = lambda y: P.gov.hhs.fpg(f"{y}-01-01").additional_person.CONTIGUOUS_US
fpg = lambda n, y: fpg1(y) + (n - 1) * fpga(y)
SOI = system.variables["social_security_retirement_reported"].uprating
print("reported Social Security grows with", SOI)
soi = lambda y: at(SOI if isinstance(SOI, str) else SOI["parameter"], y)

from policyengine_core.reforms import Reform
FACTOR = 2.0
changes = {}
for kind in ("first_person", "additional_person"):
    for region in ("CONTIGUOUS_US", "AK", "HI"):
        node = getattr(getattr(P.gov.hhs.fpg, kind), region)
        changes[f"gov.hhs.fpg.{kind}.{region}"] = {f"{y}-01-01.{y}-12-31" if y < 2036 else f"{y}-01-01.2100-12-31": FACTOR * float(node(f"{y}-01-01")) for y in range(2030, 2037)}
DOUBLE = Reform.from_dict(changes, country_id="us")
grow = {"cola": lambda y: cola(max(y, 2024)) / cola(2026), "data": lambda y: soi(max(y, 2024)) / soi(2026)}
def yearly(f):
    return {str(y): f(y) for y in ALL}
def constant(v):
    return {str(y): v for y in ALL}
def pensioner(base, path="cola", state="TX", rent=0, assets=5000, months=0, age=70, kind="social_security_retirement", hours=0):
    person = {"age": constant(age), kind: yearly(lambda y: round(base * grow[path](y), 2)), "bank_account_assets": constant(assets)}
    if months:
        person["months_receiving_social_security_disability"] = constant(months)
        person["is_disabled"] = constant(True)
    spm = {"members": ["p"]}
    if rent:
        person["pre_subsidy_rent"] = yearly(lambda y: round(rent * grow["cola"](y), 2))
    return {"people": {"p": person}, "tax_units": {"t": {"members": ["p"]}}, "spm_units": {"s": spm}, "families": {"f": {"members": ["p"]}},
            "marital_units": {"m": {"members": ["p"]}}, "households": {"h": {"members": ["p"], "state_code": constant(state)}}}
def family(share, state="PA"):
    adults = {n: {"age": constant(35)} for n in ("a", "b")}
    adults["a"]["employment_income"] = yearly(lambda y: round(share * fpg(4, y), 2))
    adults["a"]["weekly_hours_worked_before_lsr"] = constant(40)
    adults["b"]["weekly_hours_worked_before_lsr"] = constant(0)
    kids = {"c": {"age": constant(8)}, "d": {"age": constant(5)}}
    who = ["a", "b", "c", "d"]
    return {"people": {**adults, **kids}, "tax_units": {"t": {"members": who}}, "spm_units": {"s": {"members": who}}, "families": {"f": {"members": who}},
            "marital_units": {"m": {"members": ["a", "b"]}, "n": {"members": ["c"]}, "o": {"members": ["d"]}}, "households": {"h": {"members": who, "state_code": constant(state)}}}
def single(share, state, hours=0, age=40):
    s = pensioner(0, state=state, age=age, kind="social_security_retirement", assets=0)
    s["people"]["p"]["employment_income"] = yearly(lambda y: round(share * fpg(1, y), 2))
    s["people"]["p"]["weekly_hours_worked_before_lsr"] = constant(hours)
    return s
def scaled(f, k):
    s = f(k); return s
def by_line(share, k, state, age, kind="social_security_retirement", months=0, assets=1000, n=1):
    s = pensioner(0, state=state, age=age, kind=kind, months=months, assets=assets)
    s["people"]["p"][kind] = yearly(lambda y: round(share * k * fpg(n, y), 2))
    return s
def household_of_four(share, k):
    s = by_line(share, k, "PA", 45, "social_security_disability", 30, 1000, 4)
    s["people"]["b"] = {"age": constant(44)}; s["people"]["c"] = {"age": constant(8)}; s["people"]["d"] = {"age": constant(10)}
    who = ["p", "b", "c", "d"]
    for g, u in (("tax_units", "t"), ("spm_units", "s"), ("families", "f")):
        s[g][u]["members"] = who
    s["households"]["h"]["members"] = who
    s["marital_units"] = {"m": {"members": ["p", "b"]}, "n": {"members": ["c"]}, "o": {"members": ["d"]}}
    return s

YEARS = [2030, 2031, 2036]
print("YEARS".ljust(30), YEARS)
def parent(share, state):
    s = by_line(0, 1, state, 35, "employment_income", 0, 0, 2)
    s["people"]["p"]["employment_income"] = yearly(lambda y: round(share * fpg(2, y), 2))
    s["people"]["p"]["weekly_hours_worked_before_lsr"] = constant(30)
    s["people"]["c"] = {"age": constant(8)}
    for g, u in (("tax_units", "t"), ("spm_units", "s"), ("families", "f"), ("households", "h")):
        s[g][u]["members"] = ["p", "c"]
    s["marital_units"] = {"m": {"members": ["p"]}, "n": {"members": ["c"]}}
    return s
CASES = {
    "1 PA, 50, disability benefit at 160% of the line, no months entered": by_line(1.6, 1, "PA", 50, "social_security_disability", 0),
    "2 PA, 50, disability benefit at 160% of the line, 30 months": by_line(1.6, 1, "PA", 50, "social_security_disability", 30),
    "3 TX, 70, benefit at 160% of the line": by_line(1.6, 1, "TX", 70),
    "4 NY, 70, benefit at 170% of the line": by_line(1.7, 1, "NY", 70),
    "5 ME, 70, benefit at 230% of the line": by_line(2.3, 1, "ME", 70),
    "6 TX, 70, $36,000 in 2026, grown by the COLA": pensioner(36000),
    "7 TX, 70, $36,000 in 2026, grown as the data file": pensioner(36000, "data"),
    "8 PA family of four, wages at 200% of the line": family(2.0),
    "9 GA parent and child, wages at 45% of the line": parent(0.45, "GA"),
    "10 IA parent and child, wages at 75% of the line": parent(0.75, "IA"),
    "11 PA, 40, wages at 300% of the line": single(3.0, "PA", 40),
    "12 MN, 40, wages at 300% of the line": single(3.0, "MN", 40),
    "13 CT, 70, benefit at 130% of the line": by_line(1.3, 1, "CT", 70),
}
SHOW = ["social_security", "snap", "medicaid", "medicaid_federal_cost", "chip", "msp", "msp_category", "qmb_cost_sharing", "msp_cost", "msp_federal_cost", "part_d_lis", "medicare_part_b_premium", "aca_ptc", "basic_health_program", "school_meal_net_subsidy"]
for title, situation in CASES.items():
    print("\nCASE", title)
    got = {}
    for label, reform in (("now", None), ("x2", DOUBLE)):
        t0 = time.time()
        sim = Simulation(situation=situation, reform=reform) if reform is not None else Simulation(situation=situation)
        for name in SHOW:
            cells = []
            for y in YEARS:
                try:
                    v = sim.calculate(name, y)
                    if hasattr(v, "decode_to_str"):
                        v = v.decode_to_str()
                    cells.append(str(v[0])[:9] if v.dtype.kind in "OSU" else f"{float(v.sum()):.0f}")
                except Exception as e:
                    cells.append("ERR"); print("      ", name, y, type(e).__name__, str(e)[:160])
            got[label, name] = cells
        got[label, "s"] = time.time() - t0
    for name in SHOW:
        a, b = got["now", name], got["x2", name]
        if any(c not in ("0", "NONE", "-0") for c in a + b):
            print("  ", name.ljust(26), "now", " ".join(c.rjust(8) for c in a), "| x2", " ".join(c.rjust(8) for c in b))
    print(f"   {got['now', 's']:.0f} s, {got['x2', 's']:.0f} s", flush=True)
'''
code = CODE.replace("CORE_", repr(CORE)).replace("TREE_", repr(TREE))
sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)
