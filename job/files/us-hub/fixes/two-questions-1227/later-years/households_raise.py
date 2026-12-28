"""On a GitHub runner: fetch one main commit of policyengine-us and calculate ordinary homes with today's benefits and with 5 percent more, one at a time."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
TREE, BASE = "/w/change-tree", "d723118ecba88929b1822c729e1f083ddef64d4d"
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
row("COLA index / 2026", lambda y: cola(y) / cola(2026))
row("poverty line, 1 person", fpg1, "{:.2f}")
row("poverty line / 2026", lambda y: fpg1(y) / fpg1(2026))
row("COLA over poverty line growth", lambda y: cola(y) / cola(2026) / (fpg1(y) / fpg1(2026)), "{:.4f}")
SOI = system.variables["social_security_retirement_reported"].uprating
print("reported Social Security grows with", SOI)
soi = lambda y: at(SOI if isinstance(SOI, str) else SOI["parameter"], y)
row("reported Social Security index / 2026", lambda y: soi(y) / soi(2026), "{:.4f}")
row("  same over COLA", lambda y: soi(y) / soi(2026) / (cola(y) / cola(2026)), "{:.4f}")
for name, path, md, fmt in [
    ("SSI individual, month", "gov.ssa.ssi.amount.individual", "01-01", "{:.0f}"),
    ("Part B premium", "gov.hhs.medicare.part_b.base_premium", "01-01", "{:.1f}"),
    ("Part A deductible", "gov.hhs.medicare.part_a.deductible", "01-01", "{:.0f}"),
    ("Extra Help per person", "calibration.gov.hhs.medicare.part_d.low_income_subsidy_per_recipient", "01-01", "{:.0f}"),
    ("Extra Help resource limit, 1", "gov.hhs.medicare.part_d.low_income_subsidy.eligibility.resources.limit.individual", "01-01", "{:.0f}"),
    ("MSP resource limit, 1", "gov.hhs.medicare.savings_programs.eligibility.asset.individual", "01-01", "{:.0f}"),
    ("ESI affordability", "gov.aca.esi_affordability_percentage", "01-01", "{:.4f}"),
    ("benchmark premium index", "gov.aca.benchmark_premium_uprating", "01-01", "{:.1f}"),
    ("SGA", "gov.ssa.sga.non_blind", "01-01", "{:.0f}"),
    ("Medicare per capita", "calibration.gov.hhs.medicare.per_capita_cost", "01-01", "{:.0f}"),
]:
    row(name, lambda y, path=path, md=md: at(path, y, md), fmt)
row("required contribution, top rate", lambda y: list(P.gov.aca.required_contribution_percentage.final(f"{y}-01-01"))[-1], "{:.4f}")
row("SNAP max, 1 person, October", lambda y: P.gov.usda.snap.max_allotment(f"{y}-10-01").main.CONTIGUOUS_US["1"], "{:.0f}")
row("SNAP max, 4 persons, October", lambda y: P.gov.usda.snap.max_allotment(f"{y}-10-01").main.CONTIGUOUS_US["4"], "{:.0f}")
row("SNAP standard deduction, October", lambda y: P.gov.usda.snap.income.deductions.standard(f"{y}-10-01").CONTIGUOUS_US["1"], "{:.0f}")
row("SNAP shelter cap, October", lambda y: P.gov.usda.snap.income.deductions.excess_shelter_expense.cap(f"{y}-10-01").CONTIGUOUS_US, "{:.0f}")
row("SNAP utility allowance TX, October", lambda y: P.gov.usda.snap.income.deductions.utility.standard.main(f"{y}-10-01").TX, "{:.0f}")
row("lunch, free, July", lambda y: P.gov.usda.school_meals.amount.nslp(f"{y}-07-01").CONTIGUOUS_US.FREE, "{:.2f}")
row("breakfast, free, July", lambda y: P.gov.usda.school_meals.amount.sbp(f"{y}-07-01").CONTIGUOUS_US.FREE, "{:.2f}")
row("CHIP spending per child PA", lambda y: P.calibration.gov.hhs.cms.chip.spending.separate_chip.total(f"{y}-01-01").PA / P.calibration.gov.hhs.cms.chip.enrollment.separate_chip(f"{y}-01-01").PA, "{:.0f}")
row("Medicaid per child PA", lambda y: P.calibration.gov.hhs.medicaid.per_enrollee.child(f"{y}-01-01").PA, "{:.0f}")
row("Medicaid parent limit FL, share", lambda y: P.gov.hhs.medicaid.eligibility.categories.parent.income_limit(f"{y}-01-01").FL, "{:.4f}")
row("CT senior disregard, 1", lambda y: P.gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income.disregard.individual(f"{y}-01-01").CT, "{:.0f}")
row("NY senior asset limit, 1", lambda y: P.gov.hhs.medicaid.eligibility.categories.senior_or_disabled.assets.limit.individual(f"{y}-01-01").NY, "{:.0f}")
row("MO senior asset limit, 1", lambda y: P.gov.hhs.medicaid.eligibility.categories.senior_or_disabled.assets.limit.individual(f"{y}-01-01").MO, "{:.0f}")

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
YEARS = [2026, 2031, 2036]
KINDS = {
    "A TX, 70, $21,000 in 2026, COLA": lambda k: pensioner(21000 * k),
    "B TX, 70, $21,000 in 2026, as the data file": lambda k: pensioner(21000 * k, "data"),
    "C TX, 70, $23,400 in 2026, COLA": lambda k: pensioner(23400 * k),
    "D TX, 70, $23,400 in 2026, as the data file": lambda k: pensioner(23400 * k, "data"),
    "E PA, 50, disability benefit at 135% of the line, 12 months": lambda k: by_line(1.35, k, "PA", 50, "social_security_disability", 12),
    "F PA, 50, disability benefit at 135% of the line, 30 months": lambda k: by_line(1.35, k, "PA", 50, "social_security_disability", 30),
    "G NY, 70, benefit at 134% of the line": lambda k: by_line(1.34, k, "NY", 70),
    "H PA family of four, disability benefits at 135% of the line": lambda k: household_of_four(1.35, k),
}
CASES = {f"{t} | benefits x {k}": f(k) for t, f in KINDS.items() for k in (1.0, 1.05)}
SHOW = ["social_security", "ssi", "snap", "medicaid", "chip", "msp", "msp_category", "qmb_cost_sharing", "part_d_lis", "medicare_part_b_premium", "aca_ptc", "basic_health_program", "school_meal_net_subsidy", "aca_magi"]
from policyengine_core.enums import EnumArray
for title, situation in CASES.items():
    t0 = time.time()
    sim = Simulation(situation=situation)
    print("\nCASE", title)
    for name in SHOW:
        got = []
        for y in YEARS:
            try:
                v = sim.calculate(name, y)
                if hasattr(v, "decode_to_str"):
                    v = v.decode_to_str()
                got.append(str(v[0])[:9] if v.dtype.kind in "OSU" else f"{float(v.sum()):.0f}")
            except Exception as e:
                got.append("ERR"); err = f"{type(e).__name__}: {str(e)[:160]}"
        if any(g not in ("0", "NONE", "-0") for g in got):
            print("  ", name.ljust(26), " ".join(g.rjust(9) for g in got))
        if "ERR" in got:
            print("     ", err)
    print(f"   {time.time() - t0:.0f} s", flush=True)
'''
code = CODE.replace("CORE_", repr(CORE)).replace("TREE_", repr(TREE))
sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)
