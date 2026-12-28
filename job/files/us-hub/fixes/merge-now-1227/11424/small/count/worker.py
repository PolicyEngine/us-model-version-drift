"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <this folder>. Yearly ut_fep and tanf of every made-up home: in its set, behind a second household, with default entries, and the named ones alone."""
import json, sys, time
from collections import defaultdict

sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H  # noqa: E402
import numpy as np  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_us.system import system  # noqa: E402

start = time.time()
say = lambda *a: print(LABEL, *a, f"{time.time() - start:.0f} s", flush=True)
CALCULATED = lambda n: any(getattr(system.variables[n], a, None) for a in ("formulas", "adds", "subtracts"))
RECEIPT, ANSWER = "ut_fep_received_cash_assistance", "ut_fep_school_completion_verified"
HAS = RECEIPT in system.variables; ENUM = HAS and system.variables[RECEIPT].value_type.__name__ == "Enum"
paid = lambda b: ("RECEIVED" if b else "NOT_RECEIVED") if ENUM else b
answer = lambda a: a if ENUM else a == "VERIFIED"
GROUPS = ("people", "tax_units", "families", "spm_units", "marital_units", "households")
LAND = "ut_fep_available_real_estate_equity"


def place(s, name, h, defaults=False):
    y = h["year"]; ys = str(y); keys = []; label = lambda m: f"{y}-{m:02d}" if m > 0 else f"{y - 1}-{m + 12:02d}"
    for i, p in enumerate(h["people"]):
        k = f"{name}_{i}"; keys.append(k); e = {"age": {ys: p["age"]}}
        if isinstance(p["wages"], list): e["tanf_gross_earned_income"] = {label(m + 1): w for m, w in enumerate(p["wages"])}
        elif p["wages"]: e["employment_income"] = {ys: round(p["wages"] * 12, 2)}
        if p["pension"]: e["pension_income"] = {ys: p["pension"] * 12}
        if p["support"]: e["child_support_expense"] = {ys: p["support"] * 12}
        if p["school"]: e["is_in_secondary_school"] = {ys: True}
        if p["full_time"] is not None: e["is_full_time_student"] = {ys: p["full_time"]}
        if p["pregnant"]: e["is_pregnant"] = {ys: True}
        if not i and h["cash"]: e["bank_account_assets"] = {ys: h["cash"]}
        if HAS:
            if p["answer"]: e[ANSWER] = {ys: answer(p["answer"])}
            if p["receipt"]: e[RECEIPT] = {label(m): paid(b) for m, b in p["receipt"].items()}
            if p["due"]: e["ut_fep_verified_due_date"] = {label(m): p["due"] for m in p["due_months"]}
        if defaults:
            for v, d in (("is_pregnant", False), ("is_in_secondary_school", False), ("child_support_expense", 0), ("pension_income", 0)):
                if not CALCULATED(v): e.setdefault(v, {ys: d})
            if ENUM: e.setdefault(ANSWER, {ys: "NOT_STATED"}); e.setdefault(RECEIPT, {str(y - 1): "NOT_STATED", ys: "NOT_STATED"})
        s["people"][k] = e
    unit = {"members": keys}
    if HAS and h["land"]: unit[LAND] = {ys: h["land"]}
    if defaults: unit["receives_tanf"] = {label(m): False for m in range(1, 13)}
    s["spm_units"][name] = unit; s["families"][name] = {"members": keys}; s["tax_units"][name] = {"members": keys}
    adults = [k for k, p in zip(keys, h["people"]) if p["role"] == "adult" and p["member"]]
    s["marital_units"][name] = {"members": adults}
    for k in keys:
        if k not in adults: s["marital_units"][k] = {"members": [k]}
    s["households"][name] = {"members": keys, "state_code": {ys: "UT"}}


def entered(h, without=()):
    s = {g: {} for g in GROUPS}; place(s, "x", h)
    return frozenset(v for g in GROUPS for e in s[g].values() for v in e if v != "members" and v not in without and CALCULATED(v))


def neighbour(y, names, i):
    """A second family that enters the two answers in every month; it uses only calculated variables that the homes of its group enter too."""
    wages = [700] * 12 if "tanf_gross_earned_income" in names else 700 if "employment_income" in names else 0
    full = {"full_time": True} if "is_full_time_student" in names else {}
    yes = i % 2 == 0
    return H.home(y, "", [H.P(wages=wages, receipt={m: yes for m in range(-3, 13)}), H.person("child", 18, school=True, answer="VERIFIED" if yes else "NOT_VERIFIED", **full), H.K(6)])


def run(rows, behind=False, defaults=False):
    out = [None] * len(rows); groups = defaultdict(list)
    for i, h in enumerate(rows): groups[h["year"], entered(h, (RECEIPT, ANSWER) if behind else ())].append(i)
    for (y, names), which in groups.items():
        s = {k: {} for k in GROUPS}
        for i in which:
            if behind: place(s, f"n{i}", neighbour(y, names, i))
            place(s, f"h{i}", rows[i], defaults)
        sim = policyengine_us.Simulation(situation=s); order = {k: j for j, k in enumerate(s["spm_units"])}
        fep, tanf = (np.asarray(sim.calculate(v, y), dtype=float) for v in ("ut_fep", "tanf"))
        for i in which: out[i] = [round(float(a[order[f"h{i}"]]), 2) for a in (fep, tanf)]
    run.groups = len(groups); return out


result = {}; say("ready", "entries:", "three answers" if ENUM else "yes or no" if HAS else "none")
for name, rows in {**H.sets(), "named": [n[1] for n in H.named()], "pairs": [p[1] for p in H.pairs()]}.items():
    result[name] = run(rows); say(name, len(rows), "homes in", run.groups, "groups by the calculated variables that they enter")
    result[name + " | behind"] = run(rows, behind=True); say(name, "behind a second household")
    result[name + " | defaults"] = run(rows, defaults=True)
result["named | alone"] = [run([n[1]])[0] for n in H.named()]
some = H.sets()["ordinary 2026"][:60]; result["first 60 | alone"] = [run([h])[0] for h in some]
json.dump(result, open(OUT, "w")); say("done")
