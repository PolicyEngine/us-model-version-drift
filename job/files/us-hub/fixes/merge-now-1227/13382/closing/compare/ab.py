"""On a GitHub runner: households with married dependents on main and on the change, against a hand rule for 26 U.S.C. 6012(f)(2) with the benefits that a joint return would tax."""
import json, os, pathlib, random, subprocess, sys, time

F = pathlib.Path(os.environ["PROBEDIR"])
CORE = next((p for p in sys.path if "/runtime/core-" in p), os.environ.get("COREPATH", ""))
YEAR = "2025"
SS = "social_security_retirement"
WORK = pathlib.Path("/w/ab-work")


def home(kind, child, a, b, units=None, state="OH", year=YEAR, extra=None):
    return dict(kind=kind, child=child, a=a, b=b, units=units, state=state, year=year, extra=extra or {})


def named():
    old = lambda age, ss=0, i=0, w=0: dict(age=age, ss=ss, i=i, w=w)
    one = dict(age=45, w=30_000, status="SINGLE")
    rows = [
        home("E1 parents 70 and 68, benefits 14,400 and 6,000", one, old(70, 14_400), old(68, 6_000)),
        home("E2 parents 70 and 68, one benefit 14,400, the other 500 interest", one, old(70, 14_400), old(68, 0, 500)),
        home("E3 parents 70 and 68, benefits 6,000 each", one, old(70, 6_000), old(68, 6_000)),
        home("E4 parents 70 and 62, benefit 14,400, the other 4,000 wages", one, old(70, 14_400), old(62, 0, 0, 4_000)),
        home("E5 parents 70 and 68, benefits 14,400 each", one, old(70, 14_400), old(68, 14_400)),
        home("E6 couple of 18 and 17, 800 wages each (Pub. 501)", one, old(18, w=800), old(17, w=800)),
        home("E7 couple of 19, wages 6,000 and 5,000", one, old(19, w=6_000), old(19, w=5_000)),
        home("E8 couple of 19, wages 6,000 and 5,000, interest 300 and 200", one, old(19, w=6_000, i=300), old(19, w=5_000, i=200)),
        home("E9 parents 70 and 68, benefits 6,000 each, defaults entered", one, old(70, 6_000), old(68, 6_000), extra="defaults"),
        home("E10 couple of 19, as E8, defaults entered", one, old(19, w=6_000, i=300), old(19, w=5_000, i=200), extra="defaults"),
        home("E11 parents 60 and 58, disability benefits 3,600, the other 1,000 wages", one, old(60, 3_600), old(58, w=1_000)),
        home("E12 parents 70 and 68, benefits 6,000 each, 2026", one, old(70, 6_000), old(68, 6_000), year="2026"),
        home("E13 parents 70 and 68, wages 15,000 each, benefit 4,100", one, old(70, 4_100, 0, 15_000), old(68, 0, 0, 15_000)),
        home("E14 parents 70 and 68, wages 15,000 each, benefit 12,000", one, old(70, 12_000, 0, 15_000), old(68, 0, 0, 15_000)),
        home("E15 couple of 21, wages 16,000 and 0", one, old(21, w=16_000), old(21)),
    ]
    return rows


def drawn(n, seed):
    r = random.Random(seed)
    rows = []
    for k in range(n):
        st = r.choice(["OH", "TX", "CA", "NY", "FL", "PA"])
        child = dict(age=r.randint(32, 60), w=r.randrange(18_000, 90_000, 500), status="SINGLE")
        if k % 2:
            p = [dict(age=r.randint(62, 85), ss=r.randrange(4_000, 20_000, 100), i=0, w=0),
                 dict(age=r.randint(62, 85), ss=0 if r.random() < 0.25 else r.randrange(3_000, 14_000, 100), i=0, w=0)]
            for q in p:
                if r.random() < 0.4:
                    q["i"] = r.randrange(10, 1_500, 10)
                if q["age"] < 68 and r.random() < 0.2:
                    q["w"] = r.randrange(1_000, 12_000, 100)
            rows.append(home("older couple", child, *p, state=st))
        else:
            p = [dict(age=r.randint(18, 23), ss=0, i=0, w=0 if r.random() < 0.2 else r.randrange(500, 14_000, 100)) for _ in range(2)]
            for q in p:
                x = r.random()
                if x < 0.05:
                    q["i"] = r.randrange(300, 3_000, 10)
                elif x < 0.4:
                    q["i"] = r.randrange(5, 300, 5)
            rows.append(home("young couple", child, *p, state=st))
    return rows


def drawn_wider(n, seed):
    """Higher wages and benefits, so that a joint return can tax some of them."""
    r = random.Random(seed)
    rows = []
    for k in range(n):
        st = r.choice(["OH", "TX", "CA", "NY", "FL", "PA"])
        child = dict(age=r.randint(40, 62), w=r.randrange(18_000, 120_000, 500), status="SINGLE")
        if k % 2:
            p = [dict(age=r.randint(58, 80), ss=r.randrange(2_000, 42_000, 100), i=0, w=0 if r.random() < 0.3 else r.randrange(1_000, 26_000, 100)),
                 dict(age=r.randint(58, 80), ss=0 if r.random() < 0.3 else r.randrange(2_000, 30_000, 100), i=0, w=0 if r.random() < 0.3 else r.randrange(1_000, 26_000, 100))]
            kind = "older couple, wider"
        else:
            p = [dict(age=r.randint(18, 23), ss=0, i=0, w=0 if r.random() < 0.3 else r.randrange(500, 26_000, 100)) for _ in range(2)]
            kind = "young couple, wider"
        for q in p:
            if r.random() < 0.3:
                q["i"] = r.randrange(5, 1_700, 5)
        rows.append(home(kind, child, *p, state=st))
    return rows


def joint_benefits(p):
    """Section 86 on a joint return: bases of $32,000 and $44,000."""
    ss = sum(q["ss"] for q in p)
    over = sum(q["w"] + q["i"] for q in p) + ss / 2 - 32_000
    if over <= 0:
        return 0.0
    first = min(ss / 2, over / 2)
    return first if over <= 12_000 else min(0.85 * (over - 12_000) + min(first, 6_000), 0.85 * ss)


def table_2(h):
    """Publication 501, Table 2: whether either spouse alone must file in 2025, with the same joint-return benefits."""
    p, out = [h["a"], h["b"]], []
    ss = sum(q["ss"] for q in p)
    for q in p:
        t = joint_benefits(p) * (q["ss"] / ss if ss else 0)
        add = 1_600 * (q["age"] >= 65)
        out.append(q["i"] + t > 1_350 + add or q["w"] > 15_750 + add or q["w"] + q["i"] + t > max(1_350, min(q["w"], 15_300) + 450) + add)
    return out


def law(h):
    """MAGI of the child's return in 2025, or None for another year. Section 6012(f)(2), the joint worksheet for dependents and section 86's joint base."""
    if h["year"] != "2025":
        return None
    p = [h["a"], h["b"]]
    other = [q["w"] + q["i"] for q in p]
    ss = sum(q["ss"] for q in p)
    taxed = joint_benefits(p)
    earned = sum(q["w"] for q in p)
    deduction = min(31_500, max(1_350, earned + 450)) + 1_600 * sum(q["age"] >= 65 for q in p)
    fails = round(sum(other) + taxed - deduction, 2) > 0 or any(round(q["i"] + (taxed * q["ss"] / ss if ss else 0) - 1_350, 2) > 0 for q in p)
    return h["child"]["w"] + (sum(other) + ss if fails else 0)


def situation(rows, required=None):
    s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for n, h in enumerate(rows):
        y, ids = h["year"], [f"{n}c", f"{n}a", f"{n}b"]
        c = h["child"]
        s["people"][ids[0]] = {"age": {y: c["age"]}, "employment_income": {y: c["w"]}, "tax_unit_role_input": {y: "HEAD"}}
        for i, q in zip(ids[1:], (h["a"], h["b"])):
            s["people"][i] = {"age": {y: q["age"]}, "employment_income": {y: q["w"]}, "taxable_interest_income": {y: q["i"]},
                              SS if q["age"] >= 62 else "social_security_disability": {y: q["ss"]}, "tax_unit_role_input": {y: "DEPENDENT"}}
        if h["extra"] == "defaults":
            for i in ids:
                for v in ("is_blind", "is_separated", "claimed_as_dependent_on_another_return"):
                    s["people"][i][v] = {y: False}
                for v in ("self_employment_income", "taxable_private_pension_income", "tax_exempt_interest_income"):
                    s["people"][i][v] = {y: 0}
        if required is not None:
            for i, v in zip(ids, required[n]):
                s["people"][i]["medicaid_person_is_required_to_file"] = {y: bool(v)}
        s["tax_units"][f"{n}t"] = {"members": ids}
        s["marital_units"][f"{n}m1"] = {"members": ids[:1]}
        s["marital_units"][f"{n}m2"] = {"members": ids[1:]}
        s["families"][f"{n}f"] = {"members": ids}
        s["spm_units"][f"{n}s"] = {"members": ids}
        s["households"][f"{n}h"] = {"members": ids, "state_name": {y: h["state"]}, "household_vehicles_value": {y: 0}}
    return s


def calculate(rows, out, lawful):
    from policyengine_us import Simulation
    result = [None] * len(rows)
    for year in sorted({h["year"] for h in rows}):
        at = [k for k, h in enumerate(rows) if h["year"] == year]
        part = [rows[k] for k in at]
        req = None
        if lawful:
            req = []
            for h in part:
                fails = law(h) is not None and law(h) > h["child"]["w"]
                req.append([True, *(fails and q["w"] + q["i"] + q["ss"] > 0 for q in (h["a"], h["b"]))])
        sim = Simulation(situation=situation(part, req))
        get = lambda v: [float(x) for x in sim.calculate(v, int(year))]
        f, m, aca, net = get("medicaid_person_is_required_to_file"), get("medicaid_magi"), get("aca_magi"), get("household_net_income")
        ptc, med = get("aca_ptc"), get("medicaid")
        for j, k in enumerate(at):
            result[k] = dict(file=[int(x) for x in f[3 * j:3 * j + 3]], magi=m[j], aca=aca[j], net=net[j], ptc=ptc[j], medicaid=sum(med[3 * j:3 * j + 3]))
    pathlib.Path(out).write_text(json.dumps(result))


if len(sys.argv) > 2 and sys.argv[1] == "calc":
    calculate(json.loads(pathlib.Path(sys.argv[2]).read_text()), sys.argv[3], sys.argv[4] == "law")
    sys.exit()

WORK.mkdir(parents=True, exist_ok=True)
base, head = (F / "base").read_text().split()[0], (F / "head").read_text().split()[0]
trees = {}
for name in ("main", "change"):
    t = WORK / name
    subprocess.run(["git", "init", "-q", t], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", t, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", t, "checkout", "-q", "FETCH_HEAD"], check=True)
    trees[name] = t
subprocess.run(["git", "-C", trees["change"], "apply", "--index", F / "change.patch"], check=True)
have = subprocess.run(["git", "-C", trees["change"], "write-tree"], check=True, capture_output=True, text=True).stdout.strip()
print("base", base, "change", head, "tree is the commit's:", have == (F / "tree.txt").read_text().split()[0], flush=True)
rows = named() + drawn(600, 13382) + drawn_wider(600, 1227)
(WORK / "rows.json").write_text(json.dumps(rows))
got = {}
for name, tree, lawful in (("main", "main", "no"), ("change", "change", "no"), ("law", "change", "law")):
    code = f"import sys, runpy\nsys.path[:0]=[{CORE!r}, {str(trees[tree])!r}]\nsys.argv=['ab.py','calc',{str(WORK / 'rows.json')!r},{str(WORK / (name + '.json'))!r},{lawful!r}]\nrunpy.run_path({str(F / 'ab.py')!r}, run_name='__main__')"
    t0 = time.time()
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True, cwd=WORK, env={**os.environ, "PROBEDIR": str(F)})
    got[name] = json.loads((WORK / (name + ".json")).read_text())
    print(name, "done in", round(time.time() - t0), "s", flush=True)
print("== named")
for k, h in enumerate(rows[:15]):
    m, c, l = got["main"][k], got["change"][k], got["law"][k]
    want = law(h)
    print(h["kind"], "| MAGI", m["magi"], c["magi"], want, "| aca", m["aca"], c["aca"], "| file", m["file"], c["file"], "| net", round(m["net"], 2), round(c["net"], 2), round(l["net"], 2) if want is not None else "-",
          "| ptc", round(m["ptc"], 2), round(c["ptc"], 2), round(l["ptc"], 2), "| medicaid", round(m["medicaid"], 2), round(c["medicaid"], 2), round(l["medicaid"], 2))
for kind in ("older couple", "young couple", "older couple, wider", "young couple, wider"):
    n = dict(run=0, moved=0, nearer=0, further=0, main_right=0, change_right=0, main_right_change_wrong=0, main_wrong_change_right=0, moved_against_table_2=0, net_nearer=0, net_further=0)
    top = dict(nearer=(0, None), further=(0, None), net_nearer=(0, None), net_further=(0, None))
    total = dict(nearer=0.0, further=0.0, net_nearer=0.0, net_further=0.0)
    for k, h in enumerate(rows):
        if h["kind"] != kind:
            continue
        want, m, c, l = law(h), got["main"][k], got["change"][k], got["law"][k]
        assert abs(l["magi"] - want) < 0.05, (h, l, want)
        a, b = abs(m["magi"] - want), abs(c["magi"] - want)
        n["run"] += 1; n["main_right"] += a < 0.05; n["change_right"] += b < 0.05
        n["main_right_change_wrong"] += a < 0.05 <= b; n["main_wrong_change_right"] += b < 0.05 <= a
        if abs(m["magi"] - c["magi"]) > 0.05:
            n["moved"] += 1
            t2 = h["child"]["w"] + sum(q["w"] + q["i"] + q["ss"] for q, f in zip((h["a"], h["b"]), table_2(h)) if f)
            n["moved_against_table_2"] += abs(c["magi"] - t2) > abs(m["magi"] - t2) + 0.05
            if c["magi"] < m["magi"] and any(q["w"] > 15_750 + 1_600 * (q["age"] >= 65) for q in (h["a"], h["b"])):
                n["excused_with_high_wages"] = n.get("excused_with_high_wages", 0) + 1
            word, by = ("nearer", a - b) if b < a else ("further", b - a)
            n[word] += 1; total[word] += by
            if word == "further" and n[word] <= 20:
                print("  FURTHER", json.dumps(h), "MAGI", m["magi"], c["magi"], want)
            if by > top[word][0]:
                top[word] = (by, k)
        x, z = abs(m["net"] - l["net"]), abs(c["net"] - l["net"])
        if abs(x - z) > 1:
            word, by = ("net_nearer", x - z) if z < x else ("net_further", z - x)
            n[word] += 1; total[word] += by
            if by > top[word][0]:
                top[word] = (by, k)
    print("==", kind, n, "totals", {k: round(v) for k, v in total.items()})
    for word, (by, k) in top.items():
        if k is not None:
            print("  largest", word, round(by, 2), json.dumps(rows[k]), "MAGI", got["main"][k]["magi"], got["change"][k]["magi"], law(rows[k]), "net", *(round(got[v][k]["net"], 2) for v in ("main", "change", "law")))
CHECK = f"import sys\nsys.path[:0]=[{CORE!r}, {str(trees['change'])!r}]\nsys.argv=['policyengine-core','check-formulas','--base-ref',{base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
print("== check-formulas", flush=True)
done = subprocess.run([sys.executable, "-I", "-B", "-c", CHECK], cwd=trees["change"], capture_output=True, text=True)
print("rc", done.returncode, (done.stdout + done.stderr)[-1500:])
print("SUMMARY: done")
