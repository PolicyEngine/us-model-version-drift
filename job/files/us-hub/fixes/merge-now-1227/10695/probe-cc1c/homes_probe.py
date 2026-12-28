"""Hand-computed state payroll contributions, at two commits that are on GitHub: main's merge base and the branch."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HEADS = {"main": "742e2192183768ccc6939d86a5572588c026eb6a", "now": "cc1c9de4b5556ccb433a289762008d6ddd108656"}
CODE = r'''
import traceback, copy
from policyengine_us import Simulation
from policyengine_core.reforms import set_parameter, Reform

def sim(people, state, year, reform=None, axes=None, extra=None):
    s = {"people": {k: {a: {year: b} for a, b in v.items()} for k, v in people.items()},
         "households": {}}
    for k in people:
        st = state[k] if isinstance(state, dict) else state
        s["households"].setdefault("h" + st, {"members": [], "state_code": {year: st}})["members"].append(k)
    if axes is not None:
        s["axes"] = axes
    return Simulation(situation=s, reform=reform) if reform is not None else Simulation(situation=s)

def show(label, by_law, f):
    try:
        got = f()
        got = [round(float(x), 2) for x in got]
        good = len(got) == len(by_law) and all(abs(a - b) < 0.0151 for a, b in zip(got, by_law))
        print(f"{'OK  ' if good else 'DIFF'} | {label} | model {got} | by law {by_law}", flush=True)
    except Exception as e:
        print(f"STOP | {label} | {type(e).__name__}: {str(e)[:160]} | by law {by_law}", flush=True)

W = lambda *w, **k: {f"p{i}": {"employment_income": x, **k} for i, x in enumerate(w)}
def two(s, y, a, b): return s.calculate(a, y) + s.calculate(b, y)
TDI, FLI = "nj_employee_temporary_disability_insurance_contribution", "nj_employee_family_leave_insurance_contribution"
RI = "ri_employee_temporary_disability_insurance_contribution"
NY = "ny_employee_paid_family_leave_contribution"
MAW, MAE = "ma_employee_paid_leave_contribution", "ma_employer_paid_leave_contribution"
ORT = "or_employee_statewide_transit_tax"
TOT = "employer_total_additional_state_payroll_tax"

NJLAW = {2015: (51, 108.80), 2016: (42, 91.28), 2017: (51, 113.90), 2018: (42, 94.36), 2019: (37.5, 86), 2020: (63, 420), 2021: (112.5, 750), 2022: (42, 280), 2023: (9, 60)}
for y, l in NJLAW.items():
    show(f"NJ {y} $15,000 and $100,000", list(l), lambda: two(sim(W(15000, 100000), "NJ", y), y, TDI, FLI))
RILAW = {2015: (180, 770.40), 2016: (180, 795.60), 2017: (180, 817.20), 2018: (165, 762.30), 2019: (165, 781), 2020: (195, 939.90), 2021: (195, 962), 2022: (165, 896.50), 2023: (165, 924)}
for y, l in RILAW.items():
    show(f"RI {y} $15,000 and $100,000", list(l), lambda: sim(W(15000, 100000), "RI", y).calculate(RI, y))
for y in (2012, 2013, 2014):
    show(f"NJ {y} $50,000 (0 as on main)", [0], lambda: two(sim(W(50000), "NJ", y), y, TDI, FLI))
    show(f"RI {y} $50,000 (0 as on main)", [0], lambda: sim(W(50000), "RI", y).calculate(RI, y))
for base, r, y in ((32000, .0034, 2015), (32600, .0028, 2016), (33500, .0034, 2017)):
    show(f"NJ {y} base and one cent on either side", [round((base - .01) * r, 2), round(base * r, 2), round(base * r, 2)], lambda: two(sim(W(base - .01, base, base + .01), "NJ", y), y, TDI, FLI))
for base, r, y in ((64200, .012, 2015), (66300, .012, 2016), (68100, .012, 2017)):
    show(f"RI {y} base and one cent on either side", [round((base - .01) * r, 2), round(base * r, 2), round(base * r, 2)], lambda: sim(W(base - .01, base, base + .01), "RI", y).calculate(RI, y))
ages = {f"a{i}": {"age": a, "employment_income": 10000} for i, a in enumerate((13, 13.99, 14, 15.99, 16, 40))}
show("RI 2018 ages 13, 13.99, 14, 15.99, 16, 40, $10,000", [110, 110, 0, 0, 110, 110], lambda: sim(ages, "RI", 2018).calculate(RI, 2018))
show("RI 2026 ages 13, 13.99, 14, 15.99, 16, 40, $10,000", [110, 110, 0, 0, 110, 110], lambda: sim(ages, "RI", 2026).calculate(RI, 2026))
show("NY 2018 $60,000, $100,000", [75.60, 85.56], lambda: sim(W(60000, 100000), "NY", 2018).calculate(NY, 2018))
show("NY 2022 $60,000, $100,000", [306.60, 423.71], lambda: sim(W(60000, 100000), "NY", 2022).calculate(NY, 2022))
show("NY 2017 $60,000", [0], lambda: sim(W(60000), "NY", 2017).calculate(NY, 2017))
show("MA 2019 worker $60,000, $600,000", [56.70, 502.36], lambda: sim(W(60000, 600000), "MA", 2019).calculate(MAW, 2019))
show("MA 2022 worker $60,000", [206.40], lambda: sim(W(60000), "MA", 2022).calculate(MAW, 2022))
show("MA 2022 employer's own share, 24, 25, 26 workers, $60,000", [0, 201.60, 201.60], lambda: sim({f"p{n}": {"employment_income": 60000, "employer_headcount": n} for n in (24, 25, 26)}, "MA", 2022).calculate(MAE, 2022))
show("MA 2019 gross payroll only: $4m no headcount; $15m 25; $960,000 24", [3720, 12359.70, 0], lambda: sim({"a": {"employer_total_payroll_tax_gross_wages": 4e6}, "b": {"employer_total_payroll_tax_gross_wages": 15e6, "employer_headcount": 25}, "c": {"employer_total_payroll_tax_gross_wages": 960000, "employer_headcount": 24}}, "MA", 2019).calculate(TOT, 2019))
show("CT 2015, $100,000", [0], lambda: sim(W(100000), "CT", 2015).calculate("ct_employee_paid_leave_contribution", 2015))
show("CT 2020, 2021 $100,000", [0, 500], lambda: [sim(W(100000), "CT", y).calculate("ct_employee_paid_leave_contribution", y)[0] for y in (2020, 2021)])
show("OR 2017, 2018, 2019 $48,000", [0, 24, 48], lambda: [sim(W(48000), "OR", y).calculate(ORT, y)[0] for y in (2017, 2018, 2019)])
show("VT 2023, 2024, 2025 $48,000", [0, 26.40, 52.80], lambda: [sim(W(48000), "VT", y).calculate("vt_employee_child_care_contribution", y)[0] for y in (2023, 2024, 2025)])
# every blank input's default entered, as the website does
D = dict(age=40, weeks_worked=0, employer_headcount=100, employer_state_payroll_premium_deduction_share=1, employer_total_payroll_tax_gross_wages=0, employer_total_taxable_earnings_for_social_security=0)
show("defaults entered: NJ 2016 $100,000", [91.28], lambda: two(sim(W(100000, **D), "NJ", 2016), 2016, TDI, FLI))
show("defaults entered: RI 2017 $100,000", [817.20], lambda: sim(W(100000, **D), "RI", 2017).calculate(RI, 2017))
show("defaults entered: MA 2019 $60,000", [56.70], lambda: sim(W(60000, **D), "MA", 2019).calculate(MAW, 2019))
show("defaults entered: NY 2018 $100,000", [85.56], lambda: sim(W(100000, ny_paid_family_leave_2018_osc_annual_cap_applies=False, **D), "NY", 2018).calculate(NY, 2018))
def nulls():
    s = sim(W(48000, or_statewide_transit_taxable_wages=None, _or_statewide_transit_taxable_wages_override=None, or_employee_statewide_transit_tax_rate=None), "OR", 2018)
    return s.calculate(ORT, 2018)
show("null entries as the website sends them for calculated variables: OR 2018 $48,000", [24], nulls)
# one household's entry beside another's
show("OR 2018 two homes, one enters $48,000 after June, one enters nothing", [48, 24], lambda: sim({"a": {"employment_income": 48000, "or_statewide_transit_taxable_wages": 48000}, "b": {"employment_income": 48000}}, "OR", 2018).calculate(ORT, 2018))
show("RI 2016 beside MA 2016 and NJ 2016 in one run", [795.60, 0, 0], lambda: sim(W(100000, 100000, 100000), {"p0": "RI", "p1": "MA", "p2": "NJ"}, 2016).calculate(RI, 2016))
def list_axes(kind):
    ax = [[{"name": "employment_income", "min": 13436, "max": 13437, "count": 2, "index": 0, "period": "2019"}]]
    if kind == "tuple": ax = tuple(tuple(x) for x in ax)
    s = sim({"a": {"employment_income": 13436}, "b": {"employment_income": 13436, "or_statewide_transit_taxable_wages": 13436}}, "OR", 2019, axes=ax)
    return s.calculate(ORT, 2019)
show("OR 2019 chart axes as a list, second worker enters $13,436", [13.44] * 4, lambda: list_axes("list"))
show("OR 2019 chart axes as a tuple, second worker enters $13,436", [13.44] * 4, lambda: list_axes("tuple"))
# reforms that move a start or an end date
PRE = "gov.states.ma.tax.payroll.paid_leave."
def ma_start_july():
    class r(Reform):
        def apply(self):
            def m(p):
                q = p.gov.states.ma.tax.payroll.paid_leave
                for n, v in (("family_rate", .0013), ("medical_rate", .0062), ("family_employee_share", 1), ("medical_employee_share", .4), ("employer_headcount_threshold", 25)):
                    getattr(q, n).update(start=__import__("policyengine_core").periods.instant("2019-07-01"), stop=__import__("policyengine_core").periods.instant("2019-09-30"), value=v)
                return p
            self.modify_parameters(m)
    return sim(W(60000, 600000), "MA", 2019, reform=r).calculate(MAW, 2019)
show("reform: MA from July 1, 2019, $60,000 and $600,000 (cap 132,900)", [113.40, 502.36], ma_start_july)
def ma_stop(y, d):
    class r(Reform):
        def apply(self):
            def m(p):
                q = p.gov.states.ma.tax.payroll.paid_leave
                per = __import__("policyengine_core").periods
                for n in ("family_rate", "medical_rate"):
                    getattr(q, n).update(start=per.instant(f"{y}-{d}"), stop=per.instant(f"{y}-12-31"), value=0)
                return p
            self.modify_parameters(m)
    return sim(W(60000), "MA", y, reform=r).calculate(MAW, y)
show("reform: MA stops on July 1, 2026, $60,000", [138], lambda: ma_stop(2026, "07-01"))
show("reform: MA stops on October 1, 2026, $60,000", [207], lambda: ma_stop(2026, "10-01"))
def or_oct():
    class r(Reform):
        def apply(self):
            def m(p):
                per = __import__("policyengine_core").periods
                getattr(p.gov.states, "or").tax.payroll.statewide_transit.employee_rate.update(start=per.instant("2018-07-01"), stop=per.instant("2018-09-30"), value=0)
                return p
            self.modify_parameters(m)
    return sim({"a": {"employment_income": 48000, "or_statewide_transit_taxable_wages": 12000}}, "OR", 2018, reform=r).calculate(ORT, 2018)
show("reform: OR from October 1, 2018, $12,000 of covered wages entered", [12], or_oct)
def vt_oct():
    class r(Reform):
        def apply(self):
            def m(p):
                per = __import__("policyengine_core").periods
                q = p.gov.states.vt.tax.payroll.child_care
                for n in ("employee_rate", "employer_rate"):
                    getattr(q, n).update(start=per.instant("2024-07-01"), stop=per.instant("2024-09-30"), value=0)
                return p
            self.modify_parameters(m)
    return sim(W(48000), "VT", 2024, reform=r).calculate("vt_employee_child_care_contribution", 2024)
show("reform: VT from October 1, 2024, $48,000 even pay", [13.20], vt_oct)
# the whole employee total in every changed state, 2015 to 2027: does anything stop
for st in ("CT", "MA", "NJ", "NY", "OR", "RI", "VT", "CA", "WA", "TX"):
    got = []
    for y in range(2013, 2028):
        try:
            s = sim(W(60000), st, y); got.append((y, round(float(s.calculate("employee_state_payroll_tax", y)[0]), 2), round(float(s.calculate("employer_additional_state_payroll_tax", y)[0]), 2)))
        except Exception as e:
            got.append((y, "STOP", type(e).__name__))
    print("ALL ", st, got, flush=True)
import policyengine_us, importlib.metadata as im
print("core", im.version("policyengine-core") if True else "")
'''
for at, sha in HEADS.items():
    tree = f"/w/tree-{at}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    have = subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    print("=====", at, have, have == sha, flush=True)
    subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + CODE])
