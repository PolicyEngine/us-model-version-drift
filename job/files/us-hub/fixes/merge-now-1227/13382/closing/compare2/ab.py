"""On a GitHub runner: households with claimed married couples on main, on the change before its repair and on the repaired change, against a hand rule for 26 U.S.C. 6012(f)(2) in 2025."""
import json, os, pathlib, random, subprocess, sys, time

F = pathlib.Path(os.environ["PROBEDIR"])
CORE = next((p for p in sys.path if "/runtime/core-" in p), os.environ.get("COREPATH", ""))
WORK = pathlib.Path("/w/ab-work")
STATES = ["OH", "TX", "CA", "NY", "FL", "PA"]


def one(age=19, w=0, i=0, ss=0, ex=0, bus=0, farm=0, cap=0):
    return dict(age=age, w=w, i=i, ss=ss, ex=ex, bus=bus, farm=farm, cap=cap)


def home(kind, wages, a, b, two_homes=False, state="OH", year="2025", ages=(45, 47), entry=None):
    """wages: the claimants' wages, one or two of them. entry: is_separated, apart (dependent_lives_with_spouse false) or defaults."""
    return dict(kind=kind, wages=list(wages), ages=list(ages), a=a, b=b, two_homes=two_homes, state=state, year=year, entry=entry)


def named():
    c, two = [30_000], [28_100, 34_400]
    return [
        home("E1 parents 70 and 68, benefits 14,400 and 6,000", c, one(70, ss=14_400), one(68, ss=6_000)),
        home("E3 parents 70 and 68, benefits 6,000 each", c, one(70, ss=6_000), one(68, ss=6_000)),
        home("E8 couple of 19, wages 6,000 and 5,000, interest 300 and 200", c, one(19, 6_000, 300), one(19, 5_000, 200)),
        home("E8 with the defaults entered", c, one(19, 6_000, 300), one(19, 5_000, 200), entry="defaults"),
        home("E12 parents 70 and 68, benefits 6,000 each, 2026", c, one(70, ss=6_000), one(68, ss=6_000), year="2026"),
        home("E15 couple of 21, wages 16,000 and 0", c, one(21, 16_000), one(21)),
        home("L1 wages 31,400, spouse's business loss 1,800", two, one(18, 31_400), one(18, bus=-1_800)),
        home("L2 wages 16,775, spouse's farm loss 450.01", two, one(18, 16_775), one(18, farm=-450.01)),
        home("L3 wages 16,775, spouse's farm loss 450", two, one(18, 16_775), one(18, farm=-450)),
        home("L4 wages 16,000, spouse's business loss 1,000 and interest 75", two, one(18, 16_000), one(18, i=75, bus=-1_000)),
        home("L5 wages 5,000, spouse's business loss 300", two, one(18, 5_000), one(18, bus=-300)),
        home("L6 one claimant, wages 18,000, spouse's business loss 1,200", c, one(18, 18_000), one(18, bus=-1_200)),
        home("H1 two homes, wages 17,000 and 0", [40_000, 40_000], one(19, 17_000), one(19), True),
        home("H2 two homes, wages 1,000 each", [40_000, 40_000], one(19, 1_000), one(19, 1_000), True),
        home("H3 one home, wages 17,000 and 0", [40_000, 40_000], one(19, 17_000), one(19)),
        home("H4 one household, entered as living apart, wages 17,000 and 0", [40_000, 40_000], one(19, 17_000), one(19), entry="apart"),
        home("H5 two homes, benefits 6,000 each", [40_000, 40_000], one(70, ss=6_000), one(68, ss=6_000), True),
        home("H6 two homes, benefits 14,400 and 6,000", [40_000, 40_000], one(70, ss=14_400), one(68, ss=6_000), True),
        home("H7 two homes, wages 17,000 and 0, 2026", [40_000, 40_000], one(19, 17_000), one(19), True, year="2026"),
        home("S1 separated, wages 18,000 and 0", c, one(18, 18_000), one(18), entry="is_separated"),
        home("S2 separated, wages 4,000, interest 700", c, one(18, 4_000), one(18, i=700), entry="is_separated"),
        home("C1 benefits 2,000; wages 2,000, exempt interest 32,000, capital loss 3,000", c, one(63, ss=2_000), one(62, 2_000, ex=32_000, cap=-3_000)),
        home("C2 the same, exempt interest 32,800, a capital loss of 1,000 for the first spouse too", c, one(63, ss=2_000, cap=-1_000), one(62, 2_000, ex=32_800, cap=-3_000)),
        home("C3 the same as C1, exempt interest 33,000, capital loss 5,000", c, one(63, ss=2_000), one(62, 2_000, ex=33_000, cap=-5_000)),
    ]


def older_runs():
    """The 1,200 homes of the run before: one claimant, one home, no losses."""
    rows = []
    r = random.Random(13382)
    for k in range(600):
        st = r.choice(STATES)
        age, w = r.randint(32, 60), r.randrange(18_000, 90_000, 500)
        if k % 2:
            p = [dict(age=r.randint(62, 85), ss=r.randrange(4_000, 20_000, 100), i=0, w=0),
                 dict(age=r.randint(62, 85), ss=0 if r.random() < 0.25 else r.randrange(3_000, 14_000, 100), i=0, w=0)]
            for q in p:
                if r.random() < 0.4:
                    q["i"] = r.randrange(10, 1_500, 10)
                if q["age"] < 68 and r.random() < 0.2:
                    q["w"] = r.randrange(1_000, 12_000, 100)
            kind = "older couple, earlier run"
        else:
            p = [dict(age=r.randint(18, 23), ss=0, i=0, w=0 if r.random() < 0.2 else r.randrange(500, 14_000, 100)) for _ in range(2)]
            for q in p:
                x = r.random()
                if x < 0.05:
                    q["i"] = r.randrange(300, 3_000, 10)
                elif x < 0.4:
                    q["i"] = r.randrange(5, 300, 5)
            kind = "young couple, earlier run"
        rows.append(home(kind, [w], one(**p[0]), one(**p[1]), state=st, ages=(age, 47)))
    r = random.Random(1227)
    for k in range(600):
        st = r.choice(STATES)
        age, w = r.randint(40, 62), r.randrange(18_000, 120_000, 500)
        if k % 2:
            p = [dict(age=r.randint(58, 80), ss=r.randrange(2_000, 42_000, 100), i=0, w=0 if r.random() < 0.3 else r.randrange(1_000, 26_000, 100)),
                 dict(age=r.randint(58, 80), ss=0 if r.random() < 0.3 else r.randrange(2_000, 30_000, 100), i=0, w=0 if r.random() < 0.3 else r.randrange(1_000, 26_000, 100))]
            kind = "older couple, wider, earlier run"
        else:
            p = [dict(age=r.randint(18, 23), ss=0, i=0, w=0 if r.random() < 0.3 else r.randrange(500, 26_000, 100)) for _ in range(2)]
            kind = "young couple, wider, earlier run"
        for q in p:
            if r.random() < 0.3:
                q["i"] = r.randrange(5, 1_700, 5)
        rows.append(home(kind, [w], one(**p[0]), one(**p[1]), state=st, ages=(age, 47)))
    return rows


def person(r, old):
    if old:
        q = one(r.randint(58, 82), ss=0 if r.random() < 0.2 else r.randrange(2_000, 24_000, 100))
        if r.random() < 0.35:
            q["w"] = r.randrange(500, 22_000, 100)
    else:
        q = one(r.randint(18, 23), 0 if r.random() < 0.25 else r.randrange(500, 24_000, 100))
    if r.random() < 0.35:
        q["i"] = r.randrange(5, 1_700, 5)
    return q


def drawn(n, seed):
    """A third with a loss, a third in two homes, a third with neither. Half of the couples are young, half older."""
    r = random.Random(seed)
    rows = []
    for k in range(n):
        third, old = ("a loss", "two homes", "neither")[k % 3], (k // 3) % 2 == 1
        a, b = person(r, old), person(r, old)
        kind, two_homes = third, third == "two homes"
        if third == "a loss":
            q = r.choice([a, b])
            if old and r.random() < 0.5:
                kind = "a loss, capital"
                q["cap"] = -r.randrange(200, 9_000, 100)
                if r.random() < 0.4:
                    (b if q is a else a)["cap"] = r.choice([-1, 1]) * r.randrange(100, 4_000, 100)
                if r.random() < 0.5:
                    r.choice([a, b])["ex"] = r.randrange(1_000, 40_000, 500)
            else:
                kind = "a loss, business or farm"
                q[r.choice(["bus", "bus", "farm"])] = -r.randrange(50, 6_000, 50)
                if r.random() < 0.5:
                    q["w"] = 0
        claimants = 2 if two_homes and r.random() < 0.8 or not two_homes and r.random() < 0.4 else 1
        wages = [r.randrange(18_000, 90_000, 500) for _ in range(claimants)]
        rows.append(home(kind, wages, a, b, two_homes, r.choice(STATES), ages=(r.randint(38, 62), r.randint(38, 62))))
    return rows


def joint_benefits(p):
    """Section 86 on a joint return: bases of $32,000 and $44,000, and one capital loss limit of $3,000."""
    ss = sum(q["ss"] for q in p)
    over = sum(q["w"] + q["i"] + q["ex"] + q["bus"] + q["farm"] for q in p) + max(sum(q["cap"] for q in p), -3_000) + ss / 2 - 32_000
    if over <= 0:
        return 0.0
    first = min(ss / 2, over / 2)
    return first if over <= 12_000 else min(0.85 * (over - 12_000) + min(first, 6_000), 0.85 * ss)


def own_income(q):
    """A dependent's own adjusted gross income without benefits, with $1,500 of capital losses, plus exempt interest."""
    return q["w"] + q["i"] + q["ex"] + q["bus"] + q["farm"] + max(q["cap"], -1_500)


def own_gross(q, two_homes):
    """Gross income on the dependent's own return. Benefits: zero base if the couple shares a home, $25,000 if it lives apart."""
    over = own_income(q) + q["ss"] / 2 - (25_000 if two_homes else 0)
    if over <= 0:
        t = 0
    elif two_homes:
        first = min(q["ss"] / 2, over / 2)
        t = first if over <= 9_000 else min(0.85 * (over - 9_000) + min(first, 4_500), 0.85 * q["ss"])
    else:
        t = min(0.85 * over, 0.85 * q["ss"])
    return q["w"] + q["i"] + max(q["cap"], 0) + t


def files(h):
    """Which of the two spouses must file in 2025."""
    p = [h["a"], h["b"]]
    if h["entry"] == "is_separated":  # unmarried: each one's own limits, no benefits in these homes
        return [q["w"] + q["i"] > max(1_350, min(q["w"], 15_300) + 450) or q["i"] > 1_350 or q["w"] > 15_750 for q in p]
    apart = h["two_homes"] or h["entry"] == "apart"
    taxed, ss = joint_benefits(p), sum(q["ss"] for q in p)
    gross = sum(q["w"] + q["i"] + max(q["cap"], 0) for q in p) + taxed
    earned = sum(q["w"] + q["bus"] + q["farm"] for q in p)
    deduction = min(31_500, max(1_350, earned + 450)) + 1_600 * sum(q["age"] >= 65 for q in p)
    unearned = [q["i"] + max(q["cap"], 0) + (taxed * q["ss"] / ss if ss else 0) for q in p]
    fails = apart or round(gross - deduction, 2) > 0 or any(round(u - 1_350, 2) > 0 for u in unearned)
    return [bool(fails and round(own_gross(q, apart), 2) > 0) for q in p]


def law(h):
    """Income that counts on each claimant's return in 2025, or None for another year."""
    if h["year"] != "2025":
        return None
    add = [f * (own_income(q) + q["ss"]) for f, q in zip(files(h), (h["a"], h["b"]))]
    return [h["wages"][0] + sum(add)] if len(h["wages"]) == 1 else [h["wages"][0] + add[0], h["wages"][1] + add[1]]


def table_2(h):
    """Publication 501, Table 2: whether either spouse alone must file, with the same joint-return benefits. For homes without losses."""
    p, out = [h["a"], h["b"]], []
    ss = sum(q["ss"] for q in p)
    for q in p:
        t = joint_benefits(p) * (q["ss"] / ss if ss else 0)
        add = 1_600 * (q["age"] >= 65)
        out.append(q["i"] + t > 1_350 + add or q["w"] > 15_750 + add or q["w"] + q["i"] + t > max(1_350, min(q["w"], 15_300) + 450) + add)
    return out


def situation(rows, required=None):
    s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for n, h in enumerate(rows):
        y, a, b = h["year"], f"{n}a", f"{n}b"
        heads = [f"{n}c{j}" for j in range(len(h["wages"]))]
        for j, i in enumerate(heads):
            s["people"][i] = {"age": {y: h["ages"][j]}, "employment_income": {y: h["wages"][j]}, "tax_unit_role_input": {y: "HEAD"}}
        for i, q in ((a, h["a"]), (b, h["b"])):
            s["people"][i] = {"age": {y: q["age"]}, "employment_income": {y: q["w"]}, "taxable_interest_income": {y: q["i"]}, "tax_exempt_interest_income": {y: q["ex"]},
                              "social_security_retirement" if q["age"] >= 62 else "social_security_disability": {y: q["ss"]},
                              "self_employment_income": {y: q["bus"]}, "farm_operations_income": {y: q["farm"]}, "short_term_capital_gains": {y: q["cap"]}, "tax_unit_role_input": {y: "DEPENDENT"}}
            if h["entry"] == "is_separated":
                s["people"][i]["is_separated"] = {y: True}
            if h["entry"] == "defaults":
                for v in ("is_blind", "is_separated", "claimed_as_dependent_on_another_return"):
                    s["people"][i][v] = {y: False}
        if required is not None:
            for i, v in ((a, required[n][0]), (b, required[n][1]), *((i, True) for i in heads)):
                s["people"][i]["medicaid_person_is_required_to_file"] = {y: bool(v)}
        groups = [[heads[0], a, b]] if len(heads) == 1 else [[heads[0], a], [heads[1], b]]
        for j, g in enumerate(groups):
            s["tax_units"][f"{n}t{j}"] = {"members": g}
        for j, i in enumerate(heads):
            s["marital_units"][f"{n}m{j}"] = {"members": [i]}
        s["marital_units"][f"{n}mc"] = {"members": [a, b]}
        homes = [[*heads, a, b]] if not h["two_homes"] else ([[heads[0], a], [heads[1], b]] if len(heads) == 2 else [[heads[0], a], [b]])
        for j, g in enumerate(homes):
            s["families"][f"{n}f{j}"] = {"members": g}
            s["spm_units"][f"{n}s{j}"] = {"members": g}
            s["households"][f"{n}h{j}"] = {"members": g, "state_name": {y: h["state"]}, "household_vehicles_value": {y: 0}}
    return s


def calculate(rows, out, lawful):
    from policyengine_us import Simulation
    result = [None] * len(rows)
    # An entry of dependent_lives_with_spouse sets everybody else to false, so those homes run alone.
    groups = {}
    for k, h in enumerate(rows):
        groups.setdefault((h["year"], h["entry"] == "apart"), []).append(k)
    for (year, apart), at in groups.items():
        part = [rows[k] for k in at]
        s = situation(part, [files(h) if h["year"] == "2025" else [True, True] for h in part] if lawful else None)
        if apart:
            for i in s["people"]:
                if i[-1] in "ab":
                    s["people"][i]["dependent_lives_with_spouse"] = {year: False}
        sim = Simulation(situation=s)
        order = {k: {i: j for j, i in enumerate(s[k])} for k in ("people", "tax_units", "households")}
        get = lambda v: [float(x) for x in sim.calculate(v, int(year))]
        f, m, aca, net, ptc, med = (get(v) for v in ("medicaid_person_is_required_to_file", "medicaid_magi", "aca_magi", "household_net_income", "aca_ptc", "medicaid"))
        for n, k in enumerate(at):
            t = [order["tax_units"][i] for i in (f"{n}t0", f"{n}t1") if i in order["tax_units"]]
            hh = [order["households"][i] for i in (f"{n}h0", f"{n}h1") if i in order["households"]]
            people = [order["people"][i] for i in (f"{n}a", f"{n}b", f"{n}c0", f"{n}c1") if i in order["people"]]
            result[k] = dict(file=[int(f[i]) for i in people[:2]], magi=[m[i] for i in t], aca=[aca[i] for i in t], net=sum(net[i] for i in hh), ptc=[ptc[i] for i in t], medicaid=sum(med[i] for i in people))
    pathlib.Path(out).write_text(json.dumps(result))


if len(sys.argv) > 2 and sys.argv[1] == "calc":
    calculate(json.loads(pathlib.Path(sys.argv[2]).read_text()), sys.argv[3], sys.argv[4] == "law")
    sys.exit()
if os.environ.get("HAND"):  # the hand rule alone, without the model
    for h in named():
        print(h["kind"], files(h) if h["year"] == "2025" else "", law(h))
    sys.exit()

WORK.mkdir(parents=True, exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
trees = {}
for name, patch in (("main", None), ("before", "before"), ("now", "now")):
    t = WORK / name
    subprocess.run(["git", "init", "-q", t], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", t, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", t, "checkout", "-q", "FETCH_HEAD"], check=True)
    trees[name] = t
    if patch:
        subprocess.run(["git", "-C", t, "apply", "--index", F / f"{patch}.patch"], check=True)
        have = subprocess.run(["git", "-C", t, "write-tree"], check=True, capture_output=True, text=True).stdout.strip()
        print(name, word(f"{patch}.commit"), "tree is the commit's:", have == word(f"{patch}.tree"), flush=True)
print("main", word("base"), flush=True)
NAMED = named()
rows = NAMED + drawn(1_500, 131337) + older_runs()
(WORK / "rows.json").write_text(json.dumps(rows))
got = {}
for name, tree, lawful in (("main", "main", "no"), ("before", "before", "no"), ("now", "now", "no"), ("law", "now", "law")):
    code = f"import sys, runpy\nsys.path[:0]=[{CORE!r}, {str(trees[tree])!r}]\nsys.argv=['ab.py','calc',{str(WORK / 'rows.json')!r},{str(WORK / (name + '.json'))!r},{lawful!r}]\nrunpy.run_path({str(F / 'ab.py')!r}, run_name='__main__')"
    t0 = time.time()
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True, cwd=WORK, env={**os.environ, "PROBEDIR": str(F)})
    got[name] = json.loads((WORK / (name + ".json")).read_text())
    print(name, "done in", round(time.time() - t0), "s", flush=True)
short = lambda x: [round(v, 2) for v in x]
print("== named")
for k, h in enumerate(NAMED):
    m, b, c, l, want = got["main"][k], got["before"][k], got["now"][k], got["law"][k], law(h)
    print(h["kind"], "| MAGI main", short(m["magi"]), "before", short(b["magi"]), "now", short(c["magi"]), "law", want and short(want), "" if want is None or max(abs(x - y) for x, y in zip(c["magi"], want)) < 0.05 else "WRONG", "| aca now", short(c["aca"]),
          "| file", m["file"], b["file"], c["file"], "| net", *(round(x["net"], 2) for x in (m, b, c, l)), "| ptc", short(m["ptc"]), short(c["ptc"]), short(l["ptc"]), "| medicaid", *(round(x["medicaid"], 2) for x in (m, c, l)))
far = lambda x, want: sum(abs(u - v) for u, v in zip(x["magi"], want))
kinds = []
for h in rows[len(NAMED):]:
    if h["kind"] not in kinds:
        kinds.append(h["kind"])
sets = [("A LOSS, ALL", ["a loss, business or farm", "a loss, capital"]), ("TWO HOMES", ["two homes"]), ("NEITHER", ["neither"]), ("ALL 1,500", ["a loss, business or farm", "a loss, capital", "two homes", "neither"])] + [(k, [k]) for k in kinds if k not in ("two homes", "neither")]
off = 0
for title, ks in sets:
    at = [k for k in range(len(NAMED), len(rows)) if rows[k]["kind"] in ks]
    print("==", title, len(at), "homes")
    for x, y in (("main", "before"), ("main", "now"), ("before", "now")):
        n = dict(moved=0, nearer=0, further=0, right_to_wrong=0, wrong_to_right=0, net_nearer=0, net_further=0)
        total, top, table = dict(nearer=0.0, further=0.0), dict(nearer=(0, None), further=(0, None)), 0
        shown = 0
        for k in at:
            h, want, l = rows[k], law(rows[k]), got["law"][k]
            u, v = far(got[x][k], want), far(got[y][k], want)
            n["right_to_wrong"] += u < 0.05 <= v; n["wrong_to_right"] += v < 0.05 <= u
            if max(abs(s - t) for s, t in zip(got[x][k]["magi"], got[y][k]["magi"])) > 0.05:
                n["moved"] += 1
                if len(h["wages"]) == 1 and "earlier" in h["kind"]:
                    t2 = h["wages"][0] + sum(own_income(q) + q["ss"] for q, f in zip((h["a"], h["b"]), table_2(h)) if f)
                    table += abs(got[y][k]["magi"][0] - t2) > abs(got[x][k]["magi"][0] - t2) + 0.05
                if abs(u - v) > 0.05:
                    w, by = ("nearer", u - v) if v < u else ("further", v - u)
                    n[w] += 1; total[w] += by
                    if by > top[w][0]:
                        top[w] = (by, k)
                    if w == "further" and shown < 12 and title != "ALL 1,500":
                        shown += 1
                        print("  FURTHER", x, "->", y, json.dumps(h), short(got[x][k]["magi"]), short(got[y][k]["magi"]), "law", short(want), "file", got[y][k]["file"], files(h))
            s, t = abs(got[x][k]["net"] - l["net"]), abs(got[y][k]["net"] - l["net"])
            if abs(s - t) > 1:
                n["net_nearer" if t < s else "net_further"] += 1
        print(" ", x, "->", y, n, "totals", {a: round(v) for a, v in total.items()}, *([f"further by Table 2: {table}"] if "earlier" in title else []))
        for w, (by, k) in top.items():
            if k is not None and y == "now":
                print("    largest", w, round(by, 2), json.dumps(rows[k]), short(got[x][k]["magi"]), short(got[y][k]["magi"]), "law", short(law(rows[k])))
    right = {v: sum(far(got[v][k], law(rows[k])) < 0.05 for k in at) for v in ("main", "before", "now")}
    bad = [k for k in at if max(abs(s - t) for s, t in zip(got["law"][k]["magi"], law(rows[k]))) >= 0.05]
    off += len(bad)
    print("  right:", right, "| hand amount differs from the model with the lawful filers entered:", len(bad))
    for k in bad[:3]:
        print("   ", json.dumps(rows[k]), short(got["law"][k]["magi"]), short(law(rows[k])))
CHECK = f"import sys\nsys.path[:0]=[{CORE!r}, {str(trees['now'])!r}]\nsys.argv=['policyengine-core','check-formulas','--base-ref',{word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
print("== check-formulas", flush=True)
done = subprocess.run([sys.executable, "-I", "-B", "-c", CHECK], cwd=trees["now"], capture_output=True, text=True)
print("rc", done.returncode, (done.stdout + done.stderr)[-1800:])
print("SUMMARY: done")
