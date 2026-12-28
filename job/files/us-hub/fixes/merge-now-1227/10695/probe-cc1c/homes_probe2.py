"""Hand-computed state payroll contributions, at two commits that are on GitHub: main's merge base and the branch."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HEADS = {"main": "742e2192183768ccc6939d86a5572588c026eb6a", "earlier": "e7ebd4baf9d9572022fcb382d8e339ed5bb29af3", "now": "cc1c9de4b5556ccb433a289762008d6ddd108656"}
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


def axis(kind):
    ax = [[{"name": "or_statewide_transit_taxable_wages", "min": 13436, "max": 13437, "count": 2, "index": 0, "period": "2019"}]]
    if kind == "tuple": ax = tuple(tuple(x) for x in ax)
    s = sim({"a": {"employment_income": 13436}, "b": {"employment_income": 13436, "or_statewide_transit_taxable_wages": 13436}}, "OR", 2019, axes=ax)
    return s.calculate(ORT, 2019)
show("OR 2019 axis over the covered wages as a list, second worker enters $13,436", [13.44] * 4, lambda: axis("list"))
show("OR 2019 axis over the covered wages as a tuple, second worker enters $13,436", [13.44] * 4, lambda: axis("tuple"))
show("NY 2018 $96,000 in one paid week", [1.65], lambda: sim(W(96000), "NY", 2018).calculate(NY, 2018))
show("NY 2018 $96,000 in one paid week, weeks_worked 1", [1.65], lambda: sim(W(96000, weeks_worked=1), "NY", 2018).calculate(NY, 2018))
show("MA 2019 $48,000 all before October, no entry", [0], lambda: sim(W(48000), "MA", 2019).calculate(MAW, 2019))
show("VT 2024 employer payroll $1.2 million, all before July, no entry", [0], lambda: sim({"a": {"employer_total_payroll_tax_gross_wages": 1.2e6}}, "VT", 2024).calculate(TOT, 2024) - sim({"a": {"employer_total_payroll_tax_gross_wages": 0}}, "VT", 2024).calculate(TOT, 2024))
show("RI 2025 age 15 $6,000", [0], lambda: sim(W(6000, age=15), "RI", 2025).calculate(RI, 2025))
show("RI 2016 couple $60,000 and $30,000", [720, 360], lambda: sim(W(60000, 30000), "RI", 2016).calculate(RI, 2016))
show("NJ 2021 $150,000", [1036.50], lambda: two(sim(W(150000), "NJ", 2021), 2021, TDI, FLI))
PRE = "gov.states.ma.tax.payroll.paid_leave."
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
def ma_stop2():
    class r(Reform):
        def apply(self):
            def m(p):
                q = p.gov.states.ma.tax.payroll.paid_leave
                per = __import__("policyengine_core").periods
                for n in ("family_rate", "medical_rate"):
                    getattr(q, n).update(start=per.instant("2019-11-01"), stop=per.instant("2019-12-31"), value=0)
                return p
            self.modify_parameters(m)
    return sim(W(48000), "MA", 2019, reform=r).calculate(MAW, 2019)
show("reform: MA stops on July 1, 2026, $60,000", [138], lambda: ma_stop(2026, "07-01"))
show("reform: MA stops on October 1, 2026, $60,000", [207], lambda: ma_stop(2026, "10-01"))
show("reform: MA stops on November 1, 2019, $48,000 even pay", [15.12], lambda: ma_stop2())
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
