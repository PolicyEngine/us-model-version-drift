"""On a GitHub runner: amounts that a script sets after the build, at main and at main with the change. PROBEDIR holds base, head, change.patch, tree.txt.
Each home is calculated three ways: the amounts in the household records (the measure, at main), set by a script afterwards at main, and the same with the change."""
import collections, json, os, pathlib, random, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); W = pathlib.Path("/w/later"); W.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
Y = 2026; JAN, OCT = "2026-01", "2026-10"; MONTHS = [f"2026-{m:02}" for m in range(1, 13)]
SCHOOL, WAGES, CHARGE = "is_in_k12_school", "employment_income", "pre_subsidy_childcare_expenses"


def cases():
    R = random.Random(20270103); out = []
    def add(kind, group, records, sets, want, truth=None, first=False, readback=None, beside=None, chart=None, copy=None):
        out.append(dict(id=len(out), kind=kind, group=group, records=records, sets=sets, want=want, truth=truth, first=first, readback=readback, beside=beside, chart=chart, copy=copy))
    yes = ("list", "array", "text", "bytes", "objects")
    num = ("list", "array", "objects", "text", "single")
    # Delaware, whether a teenager is in school
    def teen(age, pay, parent): return dict(state="DE", people=[{"age": 35, WAGES: parent}, {"age": age, WAGES: pay}])
    named = [(15, 12_000, 0), (17, 20_000, 36_000), (12, 2_400, 18_000), (18, 9_000, 24_000)]
    for age, pay, parent in named:
        for how in yes:
            for a in (False, True): add(f"DE teen of {age}, pay {pay}, in school {a}, set as {how}", "named", teen(age, pay, parent), [(SCHOOL, Y, [False, a], how)], ("de_poc_countable_income", JAN))
        for how in ("list", "array"): add(f"DE teen of {age}, pay {pay}, not in school, set as {how} after the model had worked the answers out", "named", teen(age, pay, parent), [(SCHOOL, Y, [False, False], how)], ("de_poc_countable_income", JAN), first=True)
        add(f"DE teen of {age}, pay {pay}, answers read and set again", "named", teen(age, pay, parent), [], ("de_poc_countable_income", JAN), readback=SCHOOL)
    for i in range(110):
        add("random: DE teen", "random", teen(R.randint(5, 18), 12 * R.randint(20, 2_000), 12 * R.randint(0, 3_500)), [(SCHOOL, Y, [False, R.random() < .5], R.choice(yes))], ("de_poc_countable_income", JAN))
    for i in range(30):
        add("random: DE teen, answers read and set again", "random", teen(R.randint(5, 18), 12 * R.randint(20, 2_000), 12 * R.randint(0, 3_500)), [], ("de_poc_countable_income", JAN), readback=SCHOOL)
    # Texas, SNAP in every month
    def retiree(age, ss, bill): return dict(state="TX", people=[{"age": age, "social_security_retirement": ss}], unit={"electricity_expense": bill})
    for how in yes + ("text with spaces",):
        for a in (True, False): add(f"TX retiree of 70, $30,000, bill $960, SNAP {a}, set as {how}", "named", retiree(70, 30_000, 960), [("receives_snap", m, [a], how) for m in MONTHS], ("tx_ceap", Y))
    for i in range(40):
        a = R.random() < .6; how = R.choice(yes + ("text with spaces",)); add("random: TX retiree", "random", retiree(R.randint(60, 88), 1_000 * R.randint(9, 60), 12 * R.randint(20, 120)), [("receives_snap", m, [a], how) for m in MONTHS], ("tx_ceap", Y))
    # Delaware, the bill of a child in care
    def care(age, parent): return dict(state="DE", people=[{"age": 30, WAGES: parent, "is_tax_unit_dependent": False}, {"age": age, "is_tax_unit_dependent": True, "childcare_hours_per_day": 8}])
    for how in num:
        for age, parent, bill in ((0, 20_000, 25_000), (4, 36_000, 12_000), (4, 36_000, 0)): add(f"DE child of {age}, parent {parent}, bill {bill}, set as {how}", "named", care(age, parent), [(CHARGE, Y, [0, bill], how)], ("de_poc", JAN))
    for i in range(60): add("random: DE child in care", "random", care(R.randint(0, 11), 1_000 * R.randint(0, 55)), [(CHARGE, Y, [0, R.choice([0, 3_000, 9_999.99, 16_000, 25_000])], R.choice(num))], ("de_poc", JAN))
    # Kentucky, cash aid earnings of one month
    def ky(parent): return dict(state="KY", people=[{"age": 35, WAGES: parent}, {"age": 5}])
    for how in num: add(f"KY parent, $12,000 a year, January entered as 0, set as {how}", "named", ky(12_000), [("tanf_gross_earned_income", JAN, [0, 0], how)], ("ky_ktap_gross_earned_income", JAN))
    for i in range(50): add("random: KY parent", "random", ky(1_000 * R.randint(0, 40)), [("tanf_gross_earned_income", JAN, [R.choice([0, 250.5, 900, 1_733.33]), 0], R.choice(num))], ("ky_ktap_gross_earned_income", JAN))
    # Delaware, an enrollment month before the model begins, and an earlier one that caps the fee
    def enrolled(parent): return dict(state="DE", people=[{"age": 30, WAGES: parent}, {"age": 4}], unit={"de_poc_enrolled": {OCT: True}})
    for parent in (24_000, 36_000, 42_000): add(f"DE parent {parent}, enrollment set as false for December 2014", "named", enrolled(parent), [("de_poc_enrolled", "2014-12", [False], "array")], ("de_poc_copay", OCT), truth="without")
    for i in range(20): add("random: DE, enrollment set as false for a month of 2012 to 2014", "random", enrolled(1_000 * R.randint(15, 50)), [("de_poc_enrolled", f"{R.randint(2012, 2014)}-{R.randint(1, 12):02}", [False], R.choice(("list", "array")))], ("de_poc_copay", OCT), truth="without")
    # the two families of main's own case
    fam = lambda t: [{"age": 35, WAGES: 36_000, "is_tax_unit_dependent": False}, {"age": 4, "is_tax_unit_dependent": True, "childcare_hours_per_day": 8}, {"age": 17, "is_tax_unit_dependent": True, WAGES: 20_000, **t}]
    bill = {"spm_unit_pre_subsidy_childcare_expenses": 12_000}
    two = dict(state="DE", people=fam({}), unit=bill, other=dict(people=fam({SCHOOL: False, "is_full_time_student": False}), unit=bill))
    for n in (SCHOOL, "is_full_time_student", WAGES): add(f"DE, two families, {n} read and set again", "named", two, [], ("de_poc", JAN), readback=n)
    add("DE, two families, a copy of the school answers set again (known limit)", "named", two, [], ("de_poc", JAN), readback=SCHOOL, first=True)
    # A chart, and an array that the script sets afterwards. The measure: one home for each point with the entries in its records
    EARNED = "tanf_gross_earned_income"
    def chart(name, period, low, high, index=0): return dict(name=name, period=str(period), min=low, max=high, count=2, index=index)
    az = lambda parent: dict(state="AZ", people=[{"age": 35, WAGES: parent}, {"age": 5}])
    for how in num:
        for state, home_of, want in (("KY", ky, "ky_ktap_gross_earned_income"), ("AZ", az, "az_tanf")):
            add(f"{state} chart of the parent's monthly pay from 0 to 2,000, January set as {how}", "named", home_of(0), [(EARNED, JAN, [300, 0, 900, 0], how)], (want, JAN), chart=chart(EARNED, Y, 0, 24_000))
            add(f"{state} the same, February", "named", home_of(0), [(EARNED, JAN, [300, 0, 900, 0], how)], (want, "2026-02"), chart=chart(EARNED, Y, 0, 24_000), truth="chart")
    for n, home_of, want in ((EARNED, ky, "ky_ktap_gross_earned_income"), (EARNED, az, "az_tanf")): add(f"{want}: a chart's array read and set again", "named", home_of(0), [], (want, JAN), chart=chart(n, Y, 0, 24_000), readback=(n, JAN), truth="chart")
    add("DE chart of the teenager's school answer, then the script's own answers", "named", teen(15, 12_000, 0), [(SCHOOL, Y, [False, True, False, False], "array")], ("de_poc_countable_income", JAN), chart=chart(SCHOOL, Y, False, True, 1))
    add("DE chart of the teenager's pay, then the script's own pay", "named", teen(15, 0, 0), [(WAGES, Y, [0, 2_400, 0, 12_000], "array"), (SCHOOL, Y, [False, False, False, False], "array")], ("de_poc_countable_income", JAN), chart=chart(WAGES, Y, 0, 24_000, 1))
    for i in range(40):
        low = [R.choice([0, 250.5, 900, 1_733.33]), 0]; high = [R.choice([0, 480, 1_100.01]), R.choice([0, 0, 75])]; state = R.choice(("KY", "AZ")); home_of = ky if state == "KY" else az
        add(f"random: {state} chart, then a script's own month", "random", home_of(1_000 * R.randint(0, 20)), [(EARNED, JAN, low + high, R.choice(num))], ("ky_ktap_gross_earned_income" if state == "KY" else "az_tanf", JAN), chart=chart(EARNED, Y, 0, 12 * R.randint(100, 2_500)))
    for how in num:
        for v in (0, 300): add(f"AZ parent, $12,000 a year, January entered as {v}, set as {how}", "named", az(12_000), [(EARNED, JAN, [v, 0], how)], ("az_tanf", JAN))
    for i in range(20): add("random: AZ parent", "random", az(1_000 * R.randint(0, 20)), [(EARNED, JAN, [R.choice([0, 250.5, 900]), 0], R.choice(num))], ("az_tanf", JAN))
    # A date for its month or year
    hbwd = dict(state="IL", people=[{"age": 40, "il_hbwd_eligible": {JAN: True}, "il_hbwd_countable_unearned_income": {JAN: 0}}])
    for when in ("2026-01", "2026-1", "2026-01-01", "day:2026-01-01"):
        for v in (250.99, 250.999, 251.0, 900): add(f"IL worker, January earnings {v}, written {when}", "named", hbwd, [("il_hbwd_countable_earned_income", when, [v], "array")], ("il_hbwd_premium", JAN))
        add(f"KY parent, $12,000 a year, January entered as 0, written {when}", "named", ky(12_000), [(EARNED, when, [0, 0], "array")], ("ky_ktap_gross_earned_income", JAN))
    for a in (False, True): add(f"DE teen of 15, in school {a}, written 2026-01-01", "named", teen(15, 12_000, 0), [(SCHOOL, "2026-01-01", [False, a], "array")], ("de_poc_countable_income", JAN))
    add("DE teen of 15, answers read and set again, written 2026-01-01", "named", teen(15, 12_000, 0), [], ("de_poc_countable_income", JAN), readback=(SCHOOL, "2026-01-01"))
    for i in range(20): add("random: IL worker, written with a date", "random", hbwd, [("il_hbwd_countable_earned_income", "2026-01-01", [R.choice([R.randint(0, 3_000), round(R.uniform(0, 3_000), 2), round(R.uniform(200, 300), 3)])], R.choice(num))], ("il_hbwd_premium", JAN))
    # A copy of what the script read, with some values changed (copy = name, period, {row: value}). The measure: only the changed rows have a new entry in the records
    def both(state, a, b, unit=None): return dict(state=state, people=a, unit=dict(unit or {}), other=dict(people=b, unit=dict(unit or {})))
    def T(age, pay, parent, p=None, t=None): return [{"age": 35, WAGES: parent, **({} if p is None else {SCHOOL: p})}, {"age": age, WAGES: pay, **({} if t is None else {SCHOOL: t})}]
    def copies(kind, group, state, a, b, name, when, change, want, unit=None):
        """The home alone, and beside another one in both orders. change: rows of a, or ("other", row) for b."""
        rows = lambda at_a, at_b: {(at_b if isinstance(k, tuple) else at_a) + (k[1] if isinstance(k, tuple) else k): v for k, v in change.items()}
        if not any(isinstance(k, tuple) for k in change): add(f"{kind}, alone", group, dict(state=state, people=a, unit=dict(unit or {})), [], want, copy=(name, when, rows(0, 0)))
        add(f"{kind}, another home after it", group, both(state, a, b, unit), [], want, copy=(name, when, rows(0, len(a)))); add(f"{kind}, another home before it", group, both(state, b, a, unit), [], want, copy=(name, when, rows(len(b), 0)))
    DEI = ("de_poc_countable_income", JAN); said = T(15, 9_600, 24_000, False, False)
    for p in (None, False, True):
        for change in ({}, {0: True}, {0: False}, {1: True}, {("other", 1): True}, {("other", 0): True}): copies(f"DE, the reader's home (child of 15, $12,000, parent's answer {p}), copied, changed {change}", "named", "DE", T(15, 12_000, 0, p), said, SCHOOL, Y, change, DEI)
    for n in (SCHOOL, "is_full_time_student", WAGES): add(f"DE, two families, a copy of {n} set again", "named", two, [], ("de_poc", JAN), copy=(n, Y, {}))
    for row in (2, 5): add(f"DE, two families, a copy of the school answers, person {row} now in school", "named", two, [], ("de_poc", JAN), copy=(SCHOOL, Y, {row: True}))
    add("DE, two families, a copy of the wages, the second parent's raised", "named", two, [], ("de_poc", JAN), copy=(WAGES, Y, {3: 30_000}))
    for when, v in ((JAN, 300), (JAN, 0), (Y, 3_600)):
        for change in ({0: v}, {("other", 0): v}, {}): 
            copies(f"KY, $12,000 a year, a copy of the monthly pay read for {when}, changed {change}", "named", "KY", ky(12_000)["people"], ky(9_000)["people"], EARNED, when, change, ("ky_ktap_gross_earned_income", JAN))
            copies(f"KY, January's pay of $500 in the records, a copy read for {when}, changed {change}", "named", "KY", [{"age": 35, WAGES: 12_000, EARNED: {JAN: 500}}, {"age": 5}], ky(9_000)["people"], EARNED, when, change, ("ky_ktap_gross_earned_income", JAN))
            copies(f"AZ, $12,000 a year, a copy of the monthly pay read for {when}, changed {change}", "named", "AZ", az(12_000)["people"], az(6_000)["people"], EARNED, when, change, ("az_tanf", JAN))
    care2 = lambda parent, age, bill: [{"age": 30, WAGES: parent, "is_tax_unit_dependent": False}, {"age": age, "is_tax_unit_dependent": True, "childcare_hours_per_day": 8, **({} if bill is None else {CHARGE: bill})}]
    for bill in (None, 15_000):
        for change in ({}, {1: 12_000}, {1: 0}, {("other", 1): 9_000}): copies(f"DE child of 4, bill {bill}, a copy of the bills, changed {change}", "named", "DE", care2(30_000, 4, bill), care2(20_000, 1, 18_000), CHARGE, Y, change, ("de_poc", JAN))
    work = lambda e: [{"age": 40, "il_hbwd_eligible": {JAN: True}, "il_hbwd_countable_unearned_income": {JAN: 0}, **e}]
    HB = "il_hbwd_countable_earned_income"
    for e in ({}, {HB: 3_011.99}, {HB: {JAN: 250.99}}, {HB: {JAN: 251}}):
        for change in ({}, {0: 260}, {("other", 0): 400}): copies(f"IL worker, entry {e}, a copy of January's earnings, changed {change}", "named", "IL", work(e), work({HB: {JAN: 100}}), HB, JAN, change, ("il_hbwd_premium", JAN))
    for i in range(70):
        some = lambda: R.choice((None, None, False, True)); a = T(R.randint(5, 18), 12 * R.randint(20, 2_000), 12 * R.randint(0, 3_500), some(), some()); b = T(R.randint(5, 18), 12 * R.randint(20, 2_000), 12 * R.randint(0, 3_500), some(), some())
        change = {k: R.random() < .5 for k in R.sample((0, 1, ("other", 0), ("other", 1)), R.choice((0, 1, 1, 2)))}; copies(f"random: DE, a copy of the school answers, changed {change}", "random", "DE", a, b, SCHOOL, Y, change, DEI)
    for i in range(40):
        state = R.choice(("KY", "AZ")); fam1 = lambda: [{"age": 35, WAGES: 1_000 * R.randint(0, 20), **({} if R.random() < .6 else {EARNED: {JAN: R.choice((0, 250.5, 900))}})}, {"age": R.randint(1, 12)}]
        when = R.choice((JAN, JAN, Y)); change = {k: R.choice((0, 300, 1_200)) for k in R.sample((0, ("other", 0)), R.choice((0, 1, 1)))}
        copies(f"random: {state}, a copy of the monthly pay read for {when}, changed {change}", "random", state, fam1(), fam1(), EARNED, when, change, ("ky_ktap_gross_earned_income" if state == "KY" else "az_tanf", JAN))
    out.clear()
    def limit(kind, records, want, steps, measure=()): add(kind, "named", records, [(n, p, v, "array") for n, p, v in measure], want, readback=steps)
    pair = lambda e, f: dict(state="IL", people=work(e), other=dict(people=work(f)))
    limit("KY, $12,000 a year: January's pay read from a second simulation of the same home and set here", ky(12_000), ("ky_ktap_gross_earned_income", JAN), dict(name=EARNED, when=JAN, foreign=True))
    limit("the same, read here first", ky(12_000), ("ky_ktap_gross_earned_income", JAN), dict(name=EARNED, when=JAN, foreign=True, first=True))
    limit("DE, two families: the school answers read from a second simulation of both homes and set here", two, ("de_poc", JAN), dict(name=SCHOOL, when=Y, foreign=True))
    limit("DE, two families: the second teenager's answer changed in place", two, ("de_poc", JAN), dict(name=SCHOOL, when=Y, inplace={5: True}), [(SCHOOL, Y, [None] * 5 + [True])])
    limit("DE, two families: a new yes/no array of six times no", two, ("de_poc", JAN), dict(name=SCHOOL, when=Y, fresh=[False] * 6, dtype="bool"), [(SCHOOL, Y, [False] * 6)])
    limit("DE, two families: a list of six times no", two, ("de_poc", JAN), dict(name=SCHOOL, when=Y, fresh=[False] * 6), [(SCHOOL, Y, [False] * 6)])
    for d in ("float32", "float64", None): limit(f"KY, $12,000 a year: January's pay of 0 as a new array ({d or 'list'}) after the model had read it", ky(12_000), ("ky_ktap_gross_earned_income", JAN), dict(name=EARNED, when=JAN, fresh=[0, 0], dtype=d, first=True), [(EARNED, JAN, [0, 0])])
    limit("IL, $3,011.99 set for the year, January read and set again", dict(state="IL", people=work({})), ("il_hbwd_premium", JAN), dict(name=HB, when=JAN, before=(Y, [3_011.99]), again=True), [(HB, Y, [3_011.99])])
    for order in (1, -1):
        a, b = ({HB: 3_011.99}, {})[::order]; k = 1 if order == 1 else 0
        add(f"IL, $3,011.99 for the year in one worker's records, a copy of January with $400 for the other, order {order}", "named", pair(a, b), [], ("il_hbwd_premium", JAN), copy=(HB, JAN, {k: 400}))
    return out


def child(tree, out):
    sys.path[:0] = [CORE, tree]
    import numpy as np
    from policyengine_us import Simulation
    def build(c, extra=(), points=False):
        people, units, tax, homes = {}, {}, {}, {}
        for k, h in enumerate([c["records"]] * (2 if points else 1) + ([c["records"]["other"]] if c["records"].get("other") else [])):
            names = [f"p{k}_{i}" for i in range(len(h["people"]))]
            for n, e in zip(names, h["people"]): people[n] = {a: (dict(v) if isinstance(v, dict) else {Y: v}) for a, v in e.items()}
            units[f"u{k}"] = {"members": names, **{a: (dict(v) if isinstance(v, dict) else {Y: v}) for a, v in h.get("unit", {}).items()}}
            tax[f"t{k}"] = {"members": names}; homes[f"h{k}"] = {"members": names, "state_code": {Y: c["records"]["state"]}}
        for name, period, values in extra:
            rows = list(people.values()) if len(values) > 1 or len(people) == 1 and name.startswith("il_hbwd") else [units["u0"]]
            for row, v in zip(rows, values):
                if v is not None: row.setdefault(name, {})[period] = v
        situation = {"people": people, "spm_units": units, "tax_units": tax, "households": homes}
        if c["chart"] and points:   # the chart's own amounts in the records, where the script sets nothing for the month that is asked
            x = c["chart"]; n = len(c["records"]["people"]); asked = c["want"][1]
            if c["truth"] == "chart":
                for k, v in enumerate((x["min"], x["max"])): list(people.values())[k * n + x["index"]].setdefault(x["name"], {})[Y] = v
        elif c["chart"]: situation["axes"] = [[c["chart"]]]
        return Simulation(situation=situation)
    def shape(values, how):
        if how == "list": return list(values)
        if how == "array": return np.array(values)
        if how == "objects": return np.array(values, dtype=object)
        if how == "single": return np.array(values, dtype=np.float32)
        if how == "text": return np.array([str(v) for v in values])
        if how == "text with spaces": return np.array([f" {str(v).lower()} " for v in values])
        if how == "bytes": return np.array([str(v).encode() for v in values])
    def changed(c):
        """The entries that the records would hold if only the changed rows were entered. A year's pay leaves a month that the records have as it is, so the others share the rest."""
        name, when, change = c["copy"]; n = sum(len(h["people"]) for h in [c["records"]] + ([c["records"]["other"]] if c["records"].get("other") else []))
        return [(name, when, [change.get(k) for k in range(n)])]
    amount = lambda sim, c: [round(float(x), 2) for x in np.asarray(sim.calculate(*c["want"]))]
    res = {}; t = time.time()
    for c in cases():
        r = {}
        for mode in ("records", "later"):
            try:
                if mode == "records": sim = build(c, [] if c["truth"] in ("without", "chart") else changed(c) if c["copy"] else [(n, p, v) for n, p, v, _ in c["sets"]], points=bool(c["chart"]))
                else:
                    sim = build(c)
                    if c["first"] and c["sets"]: sim.calculate(c["sets"][0][0], Y)
                    if isinstance(c["readback"], dict):
                        q = c["readback"]; name, when = q["name"], q["when"]
                        if q.get("before"): sim.set_input(name, q["before"][0], np.array(q["before"][1]))
                        if q.get("first"): sim.calculate(name, when)
                        if q.get("foreign"): sim.set_input(name, when, build(c).calculate(name, when))
                        elif q.get("again"): sim.set_input(name, when, sim.calculate(name, when))
                        elif q.get("inplace"):
                            x = sim.calculate(name, when)
                            for k, v in q["inplace"].items(): x[k] = v
                            sim.set_input(name, when, x)
                        else: sim.set_input(name, when, np.array(q["fresh"], dtype=q["dtype"]) if q.get("dtype") else list(q["fresh"]))
                        r[mode] = amount(sim, c); continue
                    if c["readback"]:
                        name, when = c["readback"] if isinstance(c["readback"], tuple) else (c["readback"], Y)
                        read = sim.calculate(name, Y if when == "2026-01-01" else when); sim.set_input(name, when, read.copy() if c["first"] else read)
                    if c["copy"]:
                        name, when, change = c["copy"]; copied = sim.calculate(name, when).copy()
                        for k, v in change.items(): copied[k] = v
                        sim.set_input(name, when, copied)
                    for n, p, v, how in c["sets"]: sim.set_input(n, p, shape(v, how))
                r[mode] = amount(sim, c)
            except Exception as e: r[mode] = f"STOP {type(e).__name__}: {str(e)[:160]}"
        res[c["id"]] = r
    json.dump(res, open(out, "w")); print(tree, len(res), "homes after", round(time.time() - t), "s", flush=True)


if __name__ == "__main__":
    if os.environ.get("CHILD"): child(*os.environ["CHILD"].split("|")); sys.exit()
    git = lambda tree, *a: subprocess.run(["git", "-C", str(tree), *a], check=True, capture_output=True, text=True).stdout.strip()
    data = {}
    for side in ("main", "now"):
        tree = W / side; tree.mkdir(exist_ok=True); git(tree, "init", "-q")
        if side == "main":
            for tried in range(3):
                if not subprocess.run(["git", "-C", str(tree), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
                time.sleep(20)
        else: git(tree, "fetch", "-q", "--update-shallow", str(W / "main"), "HEAD")
        git(tree, "checkout", "-q", "FETCH_HEAD")
        if side == "now":
            git(tree, "apply", "--index", str(F / "change.patch")); have = git(tree, "write-tree"); print("tree", have, "is main with the change joined:", have == word("tree.txt"), flush=True)
            if have != word("tree.txt"): sys.exit("another tree")
        r = subprocess.run([sys.executable, "-B", str(pathlib.Path(__file__).resolve())], env={**os.environ, "CHILD": f"{tree}|{W}/{side}.json", "PYTHONPATH": os.pathsep.join([CORE, str(tree)])})
        if r.returncode: sys.exit(f"{side} stopped: {r.returncode}")
        data[side] = json.load(open(W / f"{side}.json"))
    print("MAIN", word("base"), "CHANGE", word("head")); counts = collections.Counter(); rows = []
    for c in cases():
        a, b = data["main"][str(c["id"])], data["now"][str(c["id"])]; law = a["records"]
        if a["records"] != b["records"]: counts[c["group"], "RECORDS MOVED"] += 1; rows.append(("RECORDS MOVED", c, a["records"], b["records"], law))
        x, y = a["later"], b["later"]; stop = lambda v: isinstance(v, str)
        if stop(law): v = "MEASURE STOPS"
        elif stop(y): v = "STOPS ON BOTH" if stop(x) else "STOPS NOW"
        elif stop(x): v = "NO LONGER STOPS" + (", RIGHT" if y == law else ", OFF")
        else:
            d = lambda z: sum(abs(p - q) for p, q in zip(z, law)); v = ("NEARER" if d(y) < d(x) - .02 else "FURTHER" if d(y) > d(x) + .02 else "SAME") + (", RIGHT NOW" if d(y) <= .02 else ", STILL OFF")
        counts[c["group"], v] += 1; rows.append((v, c, x, y, law))
    for k, n in sorted(counts.items()): print("COUNT", *k, n)
    for v, c, x, y, law in rows:
        if c["group"] == "named" or not v.startswith(("SAME, RIGHT", "NEARER, RIGHT")): print(v, "|", c["kind"], "|", [s[2:] for s in c["sets"]][:1], "| main", x, "| now", y, "| records", law)
    print("LATER DONE", len(rows))
