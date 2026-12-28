"""ey_calc.py <core folder> <tree> <out.json> <sweep|cases> <years, comma> <names.json> <seconds>: asks each variable by itself and notes an answer or the error."""
import gc, json, sys, time, traceback

core, tree, out, mode, years, names_file, seconds = sys.argv[1:8]
began = time.time()
sys.path[:0] = [core, tree]
import numpy as np  # noqa: E402

from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
VARS = SYSTEM.variables


def calculated(name):
    v = VARS[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def build(people, state, year, units=None, couples=(), entries=None):
    """people: {name: {input: value}}. units: lists of tax unit members. Yearly inputs unless a value is a dict of periods."""
    dated = lambda d: {k: (v if isinstance(v, dict) else {str(year): v}) for k, v in d.items() if k in VARS}
    names = list(people)
    paired = {n for c in couples for n in c}
    return {
        "people": {n: dated(p) for n, p in people.items()},
        "families": {"f": {"members": names}},
        "spm_units": {"s": {"members": names}},
        "households": {"h": {"members": names, "state_code": {str(year): state}}},
        "tax_units": {f"t{i}": {"members": u} for i, u in enumerate(units or [names])},
        "marital_units": {f"m{i}": {"members": list(c)} for i, c in enumerate([*couples, *([n] for n in names if n not in paired)])},
    }


def homes(state, year):
    a = {"parent": {"person_id": 1, "age": 35, "employment_income": 12_000}, "small": {"person_id": 2, "age": 4, "parent_1_id": 1}, "big": {"person_id": 3, "age": 16, "parent_1_id": 1}}
    b = {"one": {"person_id": 1, "age": 70, "social_security_retirement": 3_000}, "two": {"person_id": 2, "age": 68, "social_security_retirement": 1_200}}
    c = {"mother": {"person_id": 1, "age": 29, "employment_income": 9_000, "unemployment_compensation": 2_000, "current_pregnancies": 1}, "father": {"person_id": 2, "age": 41, "is_disabled": True, "social_security_disability": 6_000},
         "baby": {"person_id": 3, "age": 0, "parent_1_id": 1, "parent_2_id": 2}, "child": {"person_id": 4, "age": 8, "parent_1_id": 1, "is_disabled": True, "is_under_court_supervision": True}, "grown": {"person_id": 5, "age": 20, "parent_1_id": 1, "is_full_time_student": True}}
    for h in (a, b, c):
        for p in h.values():
            for k in [k for k in p if k in VARS and calculated(k) and not k.startswith('social_security')]:
                del p[k]  # only the two Social Security amounts are entered over a formula, and each home is a simulation of its own
                LEFT_OUT.add(k)
    return {"A": build(a, state, year), "B": build(b, state, year, couples=[("one", "two")]), "C": build(c, state, year, units=[["mother", "baby", "child", "grown"], ["father"]])}


def held():
    """Gigabytes of memory in use now. Above 3.2 the parameter caches go first."""
    size = lambda: int(open("/proc/self/statm").read().split()[1]) * 4096 / 1e9
    if size() > 3.2:
        SYSTEM._parameters_at_instant_cache = {}
        gc.collect()
    return size()


def ask(sim, name, period):
    try:
        x = np.asarray(sim.calculate(name, period))
        if x.dtype.kind in "biuf":
            return ["ok", round(float(np.nansum(x.astype(float))), 2)]
        return ["ok", "/".join(map(str, x.tolist()))[:120]]
    except Exception as e:  # noqa: BLE001
        frames = [f for f in traceback.extract_tb(e.__traceback__) if tree in f.filename and "/variables/" in f.filename]
        last = f"{frames[-1].filename.split('/variables/')[1]}:{frames[-1].lineno}" if frames else "?"
        first = f"{frames[0].filename.split('/variables/')[1]}:{frames[0].lineno}" if frames else "?"
        return ["stop", f"{type(e).__name__}: {' '.join(str(e).split())[:190]}", last, first]


found, done, left = {}, 0, 0
LEFT_OUT = set()
if mode == "sweep":
    spec = json.load(open(names_file))
    for stage in spec["stages"]:  # [homes, {state: [names]}]
        for year in map(int, years.split(",")):
            for state, names in stage["names"].items():
                if time.time() - began > float(seconds) or held() > 3.4:
                    left += len(names)
                    continue
                for label in stage["homes"]:
                    try:
                        sim = Simulation(tax_benefit_system=SYSTEM, situation=homes(state, year)[label])
                    except Exception as e:  # noqa: BLE001
                        found[f"BUILD|{state}|{label}|{year}"] = ["stop", repr(e)[:200], "?", "?"]
                        continue
                    for name in names:
                        if name not in VARS or not calculated(name):
                            continue
                        unit = VARS[name].definition_period
                        for period in [f"{year}-{m:02d}" for m in (1, 7, 11)] if unit == "month" else [str(year)] if unit == "year" else []:
                            found[f"{name}|{state}|{label}|{period}"] = ask(sim, name, period)
                            done += 1
            gc.collect()
        print("stage", stage["title"], "ended after", round(time.time() - began), "s,", done, "asked,", left, "left out for time or memory,", round(held(), 1), "GB", flush=True)
else:
    def months(first, last):
        y, m = map(int, first.split("-"))
        while f"{y}-{m:02d}" <= last:
            yield f"{y}-{m:02d}"
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)

    def over(first, last, value):
        return {p: value for p in months(first, last)}

    def show(title, make, name, periods):
        line, before = [], None
        sims = {}
        for p in periods:
            y = int(p[:4])
            if y not in sims:
                try:
                    sims[y] = Simulation(tax_benefit_system=SYSTEM, situation=make(y))
                except Exception as e:  # noqa: BLE001
                    sims[y] = repr(e)[:150]
            r = ["stop", sims[y], "", ""] if isinstance(sims[y], str) else ask(sims[y], name, p)
            text = f"{r[1]}" if r[0] == "ok" else "STOP " + " ".join(w for w in r[1].split() if w.startswith("'gov"))[:90] + f" at {r[2].split('/')[-1]}"
            found[f"{title}|{name}|{p}"] = r
            if text != before:
                line.append(f"{p}: {text}")
                before = text
        print(f"  {title} | {name} | " + " ; ".join(line) + f" (to {periods[-1]})", flush=True)

    kid = lambda i, age, **k: {"person_id": i, "age": age, "parent_1_id": 1, **k}
    d1 = lambda y: build({"p": {"person_id": 1, "age": 35, "employment_income": 30_000}, "a": kid(2, 1), "b": kid(3, 8)}, "DC", y)
    d2 = lambda y: build({"p": {"person_id": 1, "age": 45, "employment_income": 30_000}, "g": kid(2, 22), "b": kid(3, 2)}, "DC", y, units=[["p", "b"], ["g"]])
    d3 = lambda y: build({"p": {"person_id": 1, "age": 35}, "a": kid(2, 1)}, "DC", y)
    for t, h in (("DC worker, children 1 and 8, ids", d1), ("DC worker, jobless child of 22 with own return, toddler, ids", d2), ("DC jobless parent, child 1, ids", d3)):
        for v in ("dc_ccsp_qualified_activity_eligible", "dc_ccsp_qualified_activity_or_need_eligible"):
            show(t, h, v, list(months("2012-01", "2020-12")))
    T = {
        "TN parent 35, child 4": lambda y: build({"p": {"person_id": 1, "age": 35}, "a": kid(2, 4)}, "TN", y),
        "TN parent 35, child 4, no ids": lambda y: build({"p": {"age": 35}, "a": {"age": 4}}, "TN", y),
        "TN grandparent 66, child 4": lambda y: build({"p": {"age": 66}, "a": {"age": 4}}, "TN", y),
        "TN parent 66, child 10, ids": lambda y: build({"p": {"person_id": 1, "age": 66}, "a": kid(2, 10)}, "TN", y),
        "TN parent 40 on SSI, child 10, ids": lambda y: build({"p": {"person_id": 1, "age": 40, "receives_ssi": over(f"{y}-01", f"{y}-12", True)}, "a": kid(2, 10)}, "TN", y),
        "TN parent 40 undocumented, child 10, ids": lambda y: build({"p": {"person_id": 1, "age": 40, "immigration_status": "UNDOCUMENTED"}, "a": kid(2, 10)}, "TN", y),
        "TN grandparent 66, grandchild 18 in school": lambda y: build({"p": {"age": 66}, "a": {"age": 18, "is_in_secondary_school": True}}, "TN", y),
    }
    for t, h in T.items():
        show(t, h, "tn_ff_payment_standard", list(months("2008-10", "2011-02")) + ["2014-12", "2015-01", "2026-01"])
    show("TN parent 35, child 4", T["TN parent 35, child 4"], "tn_ff", list(months("2008-10", "2011-02")))

    def wi(hours, demographic=True, ssi=True, ids=True, two=None, custody=True):
        def make(y):
            year = lambda v: over(f"{y}-01", f"{y}-12", v)
            grown = lambda i, h: {"person_id": i, "age": 35 + i, "weekly_hours_worked_before_lsr": h, "employment_income": 520 * h, **({"wi_works_custodial_parent": year(True)} if custody else {}), **({"is_person_demographic_tanf_eligible": year(False)} if demographic else {}), **({"ssi": year(0)} if ssi else {})}
            people = {"p": grown(1, hours), "a": {"person_id": 3, "age": 6, **({"parent_1_id": 1} if ids else {}), **({"wi_works_custodial_parent": year(False)} if custody else {}), **({"is_person_demographic_tanf_eligible": year(True)} if demographic else {}), **({"ssi": year(0)} if ssi else {})}}
            if two is not None:
                people["q"] = grown(2, two)
                if ids:
                    people["a"]["parent_2_id"] = 2
            return build(people, "WI", y, couples=[("p", "q")] if two is not None else ())
        return make

    for t, h in (("WI parent 5 hours, custody, demographic and SSI entered", wi(5)), ("WI same without the SSI entry", wi(5, ssi=False)), ("WI same without the demographic entry", wi(5, demographic=False)), ("WI same without ids", wi(5, ids=False)),
                 ("WI married parents 40 and 20 hours", wi(40, two=20)), ("WI no custody entry, demographic entered", wi(5, custody=False)), ("WI only hours and ids", wi(5, custody=False, demographic=False, ssi=False))):
        show(t, h, "wi_works_unsubsidized_hours", [f"{y}-{m:02d}" for y in (1995, 1996) for m in (1, 12)] + list(months("1997-01", "1997-12")) + ["1998-01", "2009-12", "2010-07", "2014-12", "2015-01", "2026-01"])

    for hours in (10, 30):
        show(f"NM child with {hours} hours of care", lambda y, h=hours: build({"p": {"person_id": 1, "age": 35, "employment_income": 12_000}, "a": kid(2, 4, childcare_hours_per_week=h)}, "NM", y), "nm_ccap_service_unit", ["2005-01", "2010-06", "2014-12", "2015-01", "2024-01", "2025-11", "2026-01"])
    SUPPORT = ("ssi_receives_outside_shelter_support", "ssi_receives_shelter_from_others_in_household", "ssi_receives_food_from_others", "ssi_shelter_support_value")

    def ssi(entered, value=60, couple=False):
        def make(y):
            before = [f"{y - 1}-11", f"{y - 1}-12"]
            p = {"person_id": 1, "age": {str(y - 1): 69, str(y): 70}}
            for name in SUPPORT:
                zero = 0 if name.endswith("value") else False
                if entered:
                    p[name] = {m: zero for m in before}
            late = [f"{y}-11", f"{y}-12"]
            for name, v in ((SUPPORT[0], True), (SUPPORT[3], value)):
                p.setdefault(name, {}).update({m: v for m in late})
            s = build({"p": p}, "AL", y)
            s["households"]["h"]["state_code"] = {str(y - 1): "AL", str(y): "AL"}
            return s
        return make

    for t, h in (("SSI alone, 70, $60 of shelter help in Nov and Dec, last year's entered", ssi(True)), ("SSI same, last year's not entered", ssi(False))):
        show(t, h, "ssi", [f"{y}" for y in range(1974, 1992)] + ["2014", "2015", "2026"])
json.dump(found, open(out, "w"))
print(mode, years, "asked", done or len(found), "in", round(time.time() - began), "s; left out for time:", left, "| entries left out because they have a formula:", sorted(LEFT_OUT), flush=True)
