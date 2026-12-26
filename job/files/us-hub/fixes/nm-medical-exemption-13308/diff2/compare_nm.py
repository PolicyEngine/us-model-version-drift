"""On a GitHub runner: the New Mexico 65+ medical exemption at two commits of policyengine-us, on the same made-up households."""
import json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
BASE, CHANGE = "80e6164a162e9a8f0d72f28d5ae764e688e62395", "b3e97b7823afdcf3f0cab08da177321839707bd1"
OUT = pathlib.Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)

POP = '''
import json, sys
import numpy as np
from policyengine_us import Simulation
from policyengine_us.system import system
Y = 2025
N = 1500
CAP = lambda age: [480, 900, 1800, 4810, 6020][sum(age > b for b in (40, 50, 60, 70))]
def draw(rng):
    joint = rng.random() < 0.7
    def paid(scale):
        kind = rng.integers(5)
        if kind == 0: return 0
        if kind == 1: return int(rng.choice([27999, 28000, 28001, 15000, 14000, 14001]))
        return int(rng.integers(0, scale))
    adults = []
    for _ in range(2 if joint else 1):
        total = paid(60000)
        prem = int(rng.integers(0, 12000)) if rng.random() < 0.5 else 0
        ltc = int(rng.integers(0, 7000)) if rng.random() < 0.3 else 0
        adults.append(dict(age=int(rng.choice([45, 63, 64, 65, 66, 70, 71, 85])), prem=min(prem, total), ltc=ltc, other=max(0, total - min(prem, total)),
                           wages=int(rng.integers(0, 90000)), pension=int(rng.integers(0, 60000))))
    kids = [dict(age=int(rng.choice([4, 12, 17, 70, 88])), prem=int(rng.integers(0, 3000)), ltc=int(rng.integers(0, 2000)) if rng.random() < 0.3 else 0,
                 other=int(rng.integers(0, 40000)) if rng.random() < 0.3 else 0) for _ in range(int(rng.choice([0, 0, 0, 1, 2])))]
    status = "JOINT" if joint else str(rng.choice(["SINGLE", "SEPARATE", "HEAD_OF_HOUSEHOLD"] if kids else ["SINGLE", "SEPARATE"]))
    return dict(adults=adults, kids=kids, status=status, ald=int(rng.integers(0, 15000)) if rng.random() < 0.3 else 0, sub=paid(90000),
                rep=[paid(60000) if rng.random() < 0.7 else None for _ in adults])
def sim(units, mode):
    people, tus, hhs, mus = {}, {}, {}, {}
    for i, u in enumerate(units):
        names = []
        for j, a in enumerate(u["adults"]):
            n = f"a{i}_{j}"; names.append(n)
            people[n] = {"age": {Y: a["age"]}, "is_tax_unit_head": {Y: j == 0}, "is_tax_unit_spouse": {Y: j == 1}, "is_tax_unit_dependent": {Y: False}, "medicare_enrolled": {Y: False},
                "employment_income": {Y: a["wages"]}, "taxable_private_pension_income": {Y: a["pension"]}, "health_insurance_premiums": {Y: a["prem"]}, "long_term_health_insurance_premiums": {Y: a["ltc"]}, "other_medical_expenses": {Y: a["other"]}}
            if mode == "reports" and u["rep"][j] is not None: people[n]["nm_qualifying_medical_expenses_paid"] = {Y: u["rep"][j]}
        mus[f"m{i}"] = {"members": list(names)}
        for j, k in enumerate(u["kids"]):
            n = f"k{i}_{j}"; names.append(n); mus[f"m{i}_{j}"] = {"members": [n]}
            people[n] = {"age": {Y: k["age"]}, "is_tax_unit_head": {Y: False}, "is_tax_unit_spouse": {Y: False}, "is_tax_unit_dependent": {Y: True}, "medicare_enrolled": {Y: False}, "health_insurance_premiums": {Y: k["prem"]}, "long_term_health_insurance_premiums": {Y: k["ltc"]}, "other_medical_expenses": {Y: k["other"]}}
        tus[f"t{i}"] = {"members": names, "filing_status": {Y: u["status"]}, "self_employed_health_insurance_ald": {Y: u["ald"]}}
        if mode == "subtotal": tus[f"t{i}"]["itemized_medical_expenses"] = {Y: u["sub"]}
        hhs[f"h{i}"] = {"members": names, "state_code": {Y: "NM"}}
    return Simulation(tax_benefit_system=system, situation={"people": people, "tax_units": tus, "households": hhs, "marital_units": mus})
def law(u, mode):
    """Payments in half dollars, from the inputs alone."""
    care = sum(k["other"] + min(k["ltc"], CAP(k["age"])) for k in u["kids"])
    n = len(u["adults"])
    own = [2 * (a["prem"] + min(a["ltc"], CAP(a["age"])) + a["other"]) + 2 * care / n for a in u["adults"]]
    old = [a["age"] >= 65 for a in u["adults"]]
    count = lambda amounts: sum(o and p > 56000 for o, p in zip(old, amounts))
    if mode == "subtotal":
        total = 2 * u["sub"]; balance = max(0, total - sum(own))
        best = max(count([p + balance * (i == j) for i, p in enumerate(own)]) for j in range(n))
        return 3000 * min(best, (total > 56000) + (total > 112000))
    if mode == "reports" and any(r is not None for r in u["rep"]):
        rest = sum(own) - sum(2 * r for r in u["rep"] if r is not None)
        own = [max(2 * a["prem"], rest) if r is None else 2 * r for a, r in zip(u["adults"], u["rep"])]
    return 3000 * count(own)
result = {}
for mode, seed in (("inputs", 11), ("subtotal", 12), ("reports", 13)):
    rng = np.random.default_rng(seed); units = [draw(rng) for _ in range(N)]; s = sim(units, mode)
    result[mode] = {"units": units, "law": [int(law(u, mode)) for u in units], **{v: [round(float(x), 2) for x in s.calculate(v, Y)] for v in ("nm_medical_expense_exemption", "nm_taxable_income", "nm_income_tax_before_refundable_credits", "nm_medical_expense_credit", "itemized_medical_expenses", "income_tax")}}
json.dump(result, open(sys.argv[1], "w"))
'''
got = {}
procs = []
for name, sha in (("main", BASE), ("change", CHANGE)):
    tree = f"/w/tree-{name}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    print(name, subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    code = f"import sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nsys.argv = ['pop', '/w/{name}.json']\n" + POP
    procs.append((name, subprocess.Popen([sys.executable, "-I", "-B", "-c", code])))
bad = [name for name, p in procs if p.wait()]
if bad:
    sys.exit(f"failed: {bad}")
got = {name: json.loads(pathlib.Path(f"/w/{name}.json").read_text()) for name, _ in procs}
E = "nm_medical_expense_exemption"
summary = {}
for mode in ("inputs", "subtotal", "reports"):
    m, c = got["main"][mode], got["change"][mode]
    assert m["units"] == c["units"]
    rows = list(zip(m["units"], m["law"], m[E], c[E], m["nm_income_tax_before_refundable_credits"], c["nm_income_tax_before_refundable_credits"]))
    single = [r for r in rows if len(r[0]["adults"]) == 1]
    moved = {}
    for u, l, a, b, *_ in rows:
        if a != b:
            moved[f"{a:.0f} -> {b:.0f}"] = moved.get(f"{a:.0f} -> {b:.0f}", 0) + 1
    summary[mode] = {"households": len(rows), "right on main": sum(l == a for _, l, a, *_ in rows), "right with change": sum(l == b for _, l, _, b, *_ in rows), "moved": moved,
        "moved away from law": sum(l == a != b for _, l, a, b, *_ in rows), "singles moved": sum(a != b for _, _, a, b, *_ in single), "singles": len(single),
        "tax up": sum(y > x + 0.005 for *_, x, y in rows), "tax down": sum(y < x - 0.005 for *_, x, y in rows), "largest tax rise": round(max(y - x for *_, x, y in rows), 2), "largest tax fall": round(max(x - y for *_, x, y in rows), 2),
        "other amounts moved": {v: sum(abs(x - y) > 0.005 for x, y in zip(m[v], c[v])) for v in ("nm_medical_expense_credit", "itemized_medical_expenses", "income_tax")}}
    wrong = [(u, l, a, b) for u, l, a, b, *_ in rows if l != b][:5]
    if wrong:
        print("NOT AS THE LAW ORACLE:", mode, json.dumps(wrong))
print(json.dumps(summary, indent=1))
(OUT / "summary.json").write_text(json.dumps(summary, indent=1))
