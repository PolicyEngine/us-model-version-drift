"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <this folder>. Yearly aid of every made-up home, alone in its set and behind a second household."""
import json, sys, time
from collections import defaultdict

sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_us.system import system  # noqa: E402

start = time.time()
say = lambda *a: print(LABEL, *a, f"{time.time() - start:.0f} s", flush=True)
CALCULATED = lambda n: bool(getattr(system.variables[n], "formulas", None) or getattr(system.variables[n], "adds", None) or getattr(system.variables[n], "subtracts", None))
text = lambda d: f"{d[0]}-{d[1]:02d}-{d[2]:02d}"


def place(s, name, h, defaults=False):
    y = h["year"]; before, now = str(y - 1), str(y)
    both = lambda a, b=None: {before: a, now: a if b is None else b} if y > 2015 else {now: a if b is None else b}
    first = len(s["people"]) + 1; keys, tax, alone = [], [], []
    def person(role, a, b, **more):
        k = f"{name}_{role}"; keys.append(k)
        s["people"][k] = {"person_id": both(first + len(keys) - 1), "age": both(a, b), **more}
        if defaults:
            for v in ("parent_1_id", "parent_2_id"): s["people"][k].setdefault(v, both(0))
        return k
    wage = h.get("wages") or [h["pay"] * 12] * 2
    share = h["parents"]
    parents = [person(f"parent{j}", 38, 39, employment_income=both(wage[0] / share, wage[1] / share)) for j in range(share)]
    linked = bool(h["relative"] or h.get("older"))
    ids = {f"parent_{j + 1}_id": both(first + j) for j in range(share)} if linked else {}
    kids = [person(f"child{j}", max(a - 1, 0), a, ak_ccap_provider_type={now: "LICENSED_CENTER"}, ak_ccap_care_schedule={now: "FT_MONTH"}, **ids) for j, a in enumerate(h["kids"])]
    if h["relative"]: alone.append(person("grandparent", 66, 67, social_security_retirement=both(12_000)))
    if h.get("older"): alone.append(person("older", 17, h["older_age"], employment_income=both(0, h["older_wage"])))
    s["tax_units"][name] = {"members": parents + kids}
    s["marital_units"][name] = {"members": parents}
    for k in kids + alone: s["marital_units"][k] = {"members": [k]}
    for k in alone: s["tax_units"][k] = {"members": [k]}
    unit = {"members": keys, "spm_unit_pre_subsidy_childcare_expenses": both(h["bill"] * 12)}
    if h["date"]: unit["ak_ccap_certification_start_date"] = {now: text(h["date"])}
    elif defaults: unit["ak_ccap_certification_start_date"] = {now: "9999-12-31"}
    if h.get("months") is not None:
        unit["ak_ccap_countable_income"] = {f"{t}-{m:02d}": h["months"].get(H.idx(t, m), h["pay"]) for t in ((y - 1, y) if y > 2015 else (y,)) for m in range(1, 13)}
    s["spm_units"][name] = unit
    s["families"][name] = {"members": keys}
    s["households"][name] = {"members": keys, "state_code": both("AK"), "county_str": both("ANCHORAGE_MUNICIPALITY_AK")}


def second(y):
    """The household that stands before each home: an old date, a fall in pay and a child who turned 18."""
    return {"year": y, "parents": 1, "kids": [4], "bill": 800, "pay": 4000, "wages": None, "months": {H.idx(y, m): 900 for m in (3, 4)}, "relative": None,
            "date": (max(y - 2, 2015), 12, 15), "older": "child", "older_age": 18, "older_wage": 6000}


def run(rows, behind=False, defaults=False):
    out = [None] * len(rows); groups = defaultdict(list)
    for i, h in enumerate(rows): groups[h["year"], h.get("months") is not None].append(i)
    for (y, _), which in groups.items():
        s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
        for i in which:
            if behind:
                other = second(y)
                if rows[i].get("months") is None: other = {**other, "months": None, "wages": [48000, 60000]}
                place(s, f"n{i}", other)
            place(s, f"h{i}", rows[i], defaults)
        entered = {v for g in ("people", "spm_units", "households") for e in s[g].values() for v in e if v != "members"}
        calculated = sorted(v for v in entered if CALCULATED(v))
        aid = policyengine_us.Simulation(situation=s).calculate("ak_child_care_subsidies", y)
        order = {k: j for j, k in enumerate(s["spm_units"])}
        for i in which: out[i] = round(float(aid[order[f"h{i}"]]), 2)
        run.calculated = calculated
    return out


result = {}
say("ready")
for name, rows in H.sets().items():
    result[name] = run(rows); result[name + " | behind"] = run(rows, behind=True)
    if name.endswith("ordinary"): result[name + " | defaults"] = run(rows, defaults=True)
    say(name, len(rows), "calculated variables entered by every home of the last run:", run.calculated)
named = [h for _, h, *_ in H.named()]
result["named"], result["named | behind"], result["named | alone"] = run(named), run(named, behind=True), [run([h])[0] for h in named]
json.dump(result, open(OUT, "w"))
say("done")
