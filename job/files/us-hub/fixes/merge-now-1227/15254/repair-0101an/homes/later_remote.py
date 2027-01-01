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
    def add(kind, group, records, sets, want, truth=None, first=False, readback=None, beside=None, chart=None):
        out.append(dict(id=len(out), kind=kind, group=group, records=records, sets=sets, want=want, truth=truth, first=first, readback=readback, beside=beside, chart=chart))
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
            for row, v in zip(rows, values): row.setdefault(name, {})[period] = v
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
    amount = lambda sim, c: [round(float(x), 2) for x in np.asarray(sim.calculate(*c["want"]))]
    res = {}; t = time.time()
    for c in cases():
        r = {}
        for mode in ("records", "later"):
            try:
                if mode == "records": sim = build(c, [] if c["truth"] in ("without", "chart") else [(n, p, v) for n, p, v, _ in c["sets"]], points=bool(c["chart"]))
                else:
                    sim = build(c)
                    if c["first"] and c["sets"]: sim.calculate(c["sets"][0][0], Y)
                    if c["readback"]:
                        name, when = c["readback"] if isinstance(c["readback"], tuple) else (c["readback"], Y)
                        read = sim.calculate(name, Y if when == "2026-01-01" else when); sim.set_input(name, when, read.copy() if c["first"] else read)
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
