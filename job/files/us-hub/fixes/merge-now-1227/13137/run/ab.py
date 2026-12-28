"""On a GitHub runner: homes with married dependents on main, on main joined with the change, and on main joined with the other open change for the same rule, against a hand rule for 26 U.S.C. 6012(a)(1) and (f)(2)."""
import collections, json, os, pathlib, random, subprocess, sys, time

F = pathlib.Path(os.environ["PROBEDIR"])
CORE = next((p for p in sys.path if "/runtime/core-" in p), os.environ.get("COREPATH", ""))
WORK = pathlib.Path("/w/ab-work")
#        joint  own   floor plus  add(married) add(unmarried)
LAW = {2018: (24_000, 12_000, 1_050, 350, 1_300, 1_600), 2019: (24_400, 12_200, 1_100, 350, 1_300, 1_650), 2025: (31_500, 15_750, 1_350, 450, 1_600, 2_000),
       2026: (32_200, 16_100, 1_350, 450, 1_650, 2_050), 2027: (33_200, 16_600, 1_400, 500, 1_700, 2_100)}


def P(role, unit=0, home=0, age=45, w=0, i=0, ss=0, se=0, blind=False, elsewhere=False):
    return dict(role=role, unit=unit, home=home, age=age, w=w, i=i, ss=ss, se=se, blind=blind, elsewhere=elsewhere)


def H(kind, year, people, pairs=(), units=None, marital=None, sep=(), state="TX", drawn=False, extra=None):
    """units: per tax unit (entered filing status or None, entered itemizing flag or None). pairs: true marriages. sep: who really files a separate return."""
    n = max(p["unit"] for p in people) + 1
    units = [list(u) for u in units] if units else [[None, None] for _ in range(n)]
    if marital is None:
        inside = {x for a in pairs for x in a}
        marital = [list(a) for a in pairs] + [[k] for k in range(len(people)) if k not in inside]
    return dict(kind=kind, year=year, people=people, pairs=[list(a) for a in pairs], units=units, marital=marital, sep=list(sep), state=state, drawn=drawn, extra=extra)


def taxed(ss, other, b1, b2):
    c = other + ss / 2
    one = min(ss / 2, max(0, c - b1) / 2)
    return 0.0 if c < b1 else one if c < b2 else min(0.85 * (c - b2) + min(one, (b2 - b1) / 2), 0.85 * ss)


def law(h, reading="J1"):
    """Who among the dependents must file. J1 and J2: the couple's benefits taxed as on a joint return; under J2 a spouse whose benefits stay untaxed has no gross income. Z: section 86(c)(1)(C) by the letter, base zero."""
    y, ps = h["year"], h["people"]
    if y not in LAW:
        return None
    joint, own, floor, plus, am, au = LAW[y]
    out = []
    for k, p in enumerate(ps):
        if p["role"] != "D":
            out.append(None); continue
        s = next((ps[b if a == k else a] for a, b in h["pairs"] if k in (a, b)), None)
        sk = next((b if a == k else a for a, b in h["pairs"] if k in (a, b)), None)
        couple = [p] if s is None else [p, s]
        other = [q["w"] + q["i"] + max(0, q["se"]) for q in couple]
        if s is None:
            t = [taxed(p["ss"], other[0], 25_000, 34_000)]
        elif reading == "Z" or p["home"] != s["home"]:
            t = [taxed(q["ss"], o, 0, 0) for q, o in zip(couple, other)]
        else:
            whole, ss = taxed(p["ss"] + s["ss"], sum(other), 32_000, 44_000), p["ss"] + s["ss"]
            t = [whole * q["ss"] / ss if ss else 0 for q in couple]
        gross, earned, unearned = [o + x for o, x in zip(other, t)], [q["w"] + q["se"] for q in couple], [q["i"] + x for q, x in zip(couple, t)]
        aged, blind = [q["age"] >= 65 for q in couple], [q["blind"] for q in couple]
        if s is None:
            basic = min(own, max(floor, max(0, earned[0]) + plus))
            if y < 2026:
                out.append(round(gross[0] - basic - au * (aged[0] + blind[0]), 2) > 0)
            else:
                out.append(round(gross[0] - basic - au * aged[0], 2) >= 0 or round(unearned[0] - floor - au * (aged[0] + blind[0]), 2) > 0 or round(gross[0] - basic - au * (aged[0] + blind[0]), 2) > 0)
            continue
        basic = min(joint, max(floor, sum(earned) + plus))
        together, claimed = p["home"] == s["home"], [q["role"] == "D" or q["elsewhere"] for q in couple]
        if y < 2026:
            excused = together and sk not in h["sep"] and round(sum(gross) - basic - am * (sum(aged) + sum(blind)), 2) <= 0 and not any(c and round(u - floor, 2) > 0 for c, u in zip(claimed, unearned))
            has = gross[0] > 0 if reading != "J1" else other[0] + p["ss"] > 0
            out.append(has and not excused)
        else:
            excused = together and sk not in h["sep"] and not claimed[1] and round(sum(gross) - basic - am * sum(aged), 2) < 0
            add = am * (aged[0] + blind[0])
            limits = round(unearned[0] - floor - add, 2) > 0 or round(gross[0] - min(own, max(floor, max(0, earned[0]) + plus)) - add, 2) > 0
            out.append(not excused or limits)
    return out


def money(p):
    return p["w"] + p["i"] + p["ss"] + p["se"]


def counted(h, required):
    total = [0.0] * len(h["units"])
    for p, r in zip(h["people"], required):
        if p["role"] != "D" or r:
            total[p["unit"]] += money(p)
    return total


def named():
    rows = []
    for y in (2017, 2018, 2019, 2025, 2026, 2027):
        joint, own, floor, plus, am, au = LAW.get(y, (12_700, 6_350, 1_050, 350, 1_250, 1_550))
        head = lambda w=40_000, unit=0, home=0: P("H", unit, home, 45, w)
        both = lambda a, b, name, **k: H(name, y, [head(), dict(a, role="D"), dict(b, role="D")], [(1, 2)], **k)
        kid = lambda **k: P("D", age=k.pop("age", 20), **k)
        own_unit = lambda a, b, name, status=None, sep=(), hb=0, **k: H(name, y, [head(), dict(a, role="D"), dict(b, role="H", unit=1, home=hb)], [(1, 2)], units=[[None, None], [status, None]], sep=sep, **k)
        for c, word in ((-0.01, "a cent below"), (0, "exactly at"), (0.01, "a cent above")):
            rows.append(both(kid(w=3_200), kid(i=round(plus + c, 2)), f"N1 both claimed, wages 3,200 and interest, joint limit {word}"))
            rows.append(both(kid(w=1_000), kid(i=round(floor + c, 2), blind=True), f"N2 both claimed, interest of the blind spouse at the dependents' floor {word}"))
            rows.append(own_unit(kid(w=1_000), P("H", age=20, w=round(joint - 1_000 + c, 2)), f"N3 one claimed, joint wages at the cap {word}"))
            rows.append(own_unit(kid(w=3_000, i=100), P("H", age=20, w=2_000, i=round(plus - 100 + c, 2)), f"N4 one claimed, small incomes at the joint limit {word}"))
            rows.append(own_unit(kid(w=1_000, age=66), P("H", age=67, w=joint + 2 * am - 1_000 + c), f"N5 one claimed, both 65 or more, wages at the cap {word}"))
        rows += [
            own_unit(kid(w=1_000), P("H", age=20, w=40_000), "N6 one claimed, spouse earns 40,000, same home"),
            own_unit(kid(w=1_000), P("H", age=20, w=40_000), "N7 as N6, spouse files a separate return, entered", status="SEPARATE", sep=[2]),
            own_unit(kid(w=1_000), P("H", age=20, w=40_000), "N7b as N6, spouse files a separate return, status left out", sep=[2]),
            own_unit(kid(w=1_000), P("H", age=20, w=5_000), "N8 one claimed, spouse earns 5,000, same home"),
            own_unit(kid(w=1_000), P("H", age=20, w=5_000), "N8b as N8, spouse files for a refund, status left out", sep=[2]),
            own_unit(kid(w=1_000), P("H", age=20, w=5_000), "N9 one claimed, spouse earns 5,000, other home", hb=1),
            own_unit(kid(w=17_000), P("H", age=20), "N10 one claimed with wages of 17,000, spouse without income"),
            both(kid(w=17_000), kid(), "N11 both claimed, wages of 17,000 and none"),
            own_unit(kid(w=1_000, i=500, blind=True), P("H", age=20, w=2_000), "N12 one claimed, blind, wages 1,000 and interest 500"),
            own_unit(kid(w=1_000, i=500, blind=True), P("H", age=66, w=2_000), "N12b as N12, spouse of 66"),
            both(kid(w=15_100.05, i=1_350, blind=True), kid(), "N33 both claimed, one blind with wages 15,100.05 and interest exactly 1,350"),
            both(kid(w=10_000), kid(se=-4_000), "N13 both claimed, wages 10,000 and a business loss of 4,000"),
            both(kid(w=6_000, i=300), kid(w=5_000, i=200), "N14 both claimed, wages 6,000 and 5,000, interest 300 and 200"),
            both(kid(w=6_000, i=300), kid(w=5_000, i=200), "N15 as N14, blanks entered at their defaults", extra="defaults"),
            both(kid(w=800, age=18), kid(w=800, age=17), "N16 both claimed, wages 800 each (Publication 501)"),
            both(kid(w=1_000), kid(), "N17 both claimed, wages 1,000 and none"),
            both(kid(ss=6_000, age=70), kid(ss=6_000, age=68), "N18 parents of 70 and 68 claimed, benefits 6,000 each"),
            both(kid(ss=6_000, age=70), kid(ss=6_000, age=68), "N19 as N18, blanks entered at their defaults", extra="defaults"),
            both(kid(ss=14_400, age=70), kid(ss=6_000, age=68), "N20 parents claimed, benefits 14,400 and 6,000"),
            both(kid(ss=14_400, age=70), kid(age=62), "N21 parents claimed, benefits 14,400 and none"),
            both(kid(ss=3_600, age=60), kid(w=1_000, age=58), "N22 parents of 60 and 58 claimed, benefits 3,600, wages 1,000"),
            H("N23 two homes, each spouse claimed by a parent, wages 1,000 each", y, [head(), kid(w=1_000), head(unit=1, home=1), kid(w=1_000, unit=1, home=1)], [(1, 3)]),
            H("N24 two homes, each claimed, wages 17,000 and none", y, [head(), kid(w=17_000), head(unit=1, home=1), kid(unit=1, home=1)], [(1, 3)]),
            H("N25 as N23 in one home", y, [head(), kid(w=1_000), head(unit=1), kid(w=1_000, unit=1)], [(1, 3)]),
            H("N26 parent files separately, the parent's spouse itemizes, claimed couple with wages 1,000 and none", y, [head(), kid(w=1_000), kid()], [(1, 2)], units=[["SEPARATE", True]], sep=[0]),
            H("N27 as N26, unmarried child, marital units as on the website", y, [head(), kid(w=1_000, age=17)], [], units=[["SEPARATE", True]], sep=[0]),
            H("N28 as N27, parent and child share the default marital unit", y, [head(), kid(w=1_000, age=17)], [], units=[["SEPARATE", True]], marital=[[0, 1]], sep=[0]),
            H("N29 as N28, blanks entered at their defaults, no itemizing", y, [head(), kid(w=1_000, age=17)], [], units=[["SEPARATE", False]], marital=[[0, 1]], sep=[0], extra="defaults"),
            H("N30 spouse in a unit of their own, claimed elsewhere", y, [head(), kid(w=3_200), P("H", 1, 0, 20, 0, 500, elsewhere=True)], [(1, 2)]),
            H("N31 as N30, both listed on the parent's return", y, [head(), kid(w=3_200), kid(i=500)], [(1, 2)]),
            H("N32 the same two children entered as unmarried", y, [head(), kid(w=3_200), kid(i=500)], []),
            H("S1 single, 35, wages", y, [head(30_000)]), H("S2 couple, one earner", y, [head(), P("S")], [(0, 1)]), H("S3 couple, two earners", y, [head(), P("S", w=20_000)], [(0, 1)]),
            H("S4 lone parent, children of 4 and 9", y, [head(25_000), kid(age=4), kid(age=9)]), H("S5 aged 70 with benefits", y, [P("H", age=70, ss=18_000)]),
            H("S6 aged 70 with benefits, spouse of 60", y, [P("H", age=70, ss=18_000), P("S", age=60)], [(0, 1)]), H("S7 widow of 62 with benefits and a child", y, [P("H", age=62, ss=15_000), kid(age=15, ss=5_000)]),
            H("S8 family with a grown child of 20 in a unit of their own", y, [head(), P("S"), P("H", 1, 0, 20, 12_000)], [(0, 1)]), H("S9 child of 16 with an aunt, wages 5,000", y, [head(), kid(age=16, w=5_000)]),
        ]
    return rows


def drawn(r, y):
    st = r.choice(["OH", "TX", "CA", "NY", "FL", "PA"])
    some = lambda q, a, b, step: r.randrange(a, b, step) if r.random() < q else 0
    parent = lambda unit=0, home=0, role="H": P(role, unit, home, r.randint(40, 62), r.randrange(18_000, 120_000, 500))
    young = lambda role="D", unit=0, home=0: P(role, unit, home, r.randint(18, 23), some(0.75, 500, 20_000, 100), some(0.35, 5, 400, 5) + some(0.06, 400, 2_600, 10), blind=r.random() < 0.02)

    def older(role="D", unit=0, home=0):
        w = some(0.15, 500, 3_000, 100)
        return P(role, unit, home, r.randint(60, 85), w, some(0.35, 10, 1_500, 10), some(0.8, 3_000, 24_000, 100), blind=r.random() < 0.03)

    x = r.random()
    if x < 0.20:
        people, pairs = [parent()], [(1, 2)]
        people += [young(), young()]
        if r.random() < 0.4:
            people.append(P("S", 0, 0, r.randint(40, 62), some(0.6, 5_000, 60_000, 500))); pairs.append((0, 3))
        return H("young couple, both claimed on one return", y, people, pairs, state=st, drawn=True)
    if x < 0.40:
        c = P("H", 0, 0, r.randint(32, 60), r.randrange(18_000, 90_000, 500))
        return H("older couple, both claimed by a child", y, [c, older(), older()], [(1, 2)], state=st, drawn=True)
    if x < 0.50:
        flag = r.random() < 0.3
        return H("young couple, each claimed by one of two parents who file separately", y, [parent(), young(), parent(1), young(unit=1)], [(0, 2), (1, 3)], units=[["SEPARATE", flag], ["SEPARATE", flag]], sep=[0, 2], state=st, drawn=True)
    if x < 0.70:
        home, old = (1 if x >= 0.65 else 0), x >= 0.60 and x < 0.65
        sep = r.random() < 0.4
        p = older() if old else young()
        s = older("H", 1, home) if old else young("H", 1, home)
        s["w"] = some(0.75, 500, 45_000, 100)
        name = "older dependent, spouse not claimed" if old else "young dependent, spouse not claimed, " + ("other home" if home else "same home")
        return H(name, y, [parent(), p, s], [(1, 2)], units=[[None, None], ["SEPARATE" if sep else None, None]], sep=[2] if sep else [], state=st, drawn=True)
    if x < 0.80:
        return H("young couple in two homes, each claimed by a parent", y, [parent(), young(), parent(1, 1), young(unit=1, home=1)], [(1, 3)], state=st, drawn=True)
    if x < 0.96:
        z = r.random()
        if z < 0.35:
            return H("no married dependent", y, [parent(), P("S", 0, 0, 44, some(0.6, 5_000, 60_000, 500)), young()], [(0, 1)], state=st, drawn=True)
        if z < 0.7:
            return H("no married dependent", y, [parent(), young(), P("D", 0, 0, r.randint(3, 17), some(0.2, 300, 6_000, 100), some(0.2, 10, 2_500, 10))], state=st, drawn=True)
        return H("no married dependent", y, [parent(), older()], state=st, drawn=True)
    flag = r.random() < 0.6
    c = P("D", 0, 0, r.randint(14, 20), some(0.7, 300, 6_000, 100), some(0.4, 10, 1_400, 10))
    return H("unmarried child in one marital unit with a parent", y, [parent(), c], [], units=[["SEPARATE", flag]], marital=[[0, 1]], sep=[0], state=st, drawn=True)


def situation(rows, required=None):
    s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for n, h in enumerate(rows):
        y, ids = str(h["year"]), [f"{n}p{k}" for k in range(len(h["people"]))]
        for k, (i, p) in enumerate(zip(ids, h["people"])):
            e = {"age": p["age"], "employment_income": p["w"], "taxable_interest_income": p["i"], "social_security_retirement" if p["age"] >= 62 else "social_security_disability": p["ss"],
                 "tax_unit_role_input": {"H": "HEAD", "S": "SPOUSE", "D": "DEPENDENT"}[p["role"]]}
            if p["se"]: e["self_employment_income"] = p["se"]
            if p["blind"]: e["is_blind"] = True
            if p["elsewhere"]: e["claimed_as_dependent_on_another_return"] = True
            if h["extra"] == "defaults":
                for v in ("is_blind", "is_separated", "claimed_as_dependent_on_another_return"): e.setdefault(v, False)
                for v in ("self_employment_income", "taxable_private_pension_income", "tax_exempt_interest_income"): e.setdefault(v, 0)
            if required is not None:
                e["medicaid_person_is_required_to_file"] = bool(required[n][k])
            s["people"][i] = {v: {y: x} for v, x in e.items()}
        for u, (status, flag) in enumerate(h["units"]):
            t = {"members": [i for i, p in zip(ids, h["people"]) if p["unit"] == u]}
            if status: t["filing_status"] = {y: status}
            if flag is not None: t["separate_filer_itemizes"] = {y: bool(flag)}
            s["tax_units"][f"{n}t{u}"] = t
        for m, group in enumerate(h["marital"]):
            s["marital_units"][f"{n}m{m}"] = {"members": [ids[k] for k in group]}
        for g in sorted({p["home"] for p in h["people"]}):
            m = [i for i, p in zip(ids, h["people"]) if p["home"] == g]
            s["families"][f"{n}f{g}"] = {"members": m}; s["spm_units"][f"{n}s{g}"] = {"members": m}
            s["households"][f"{n}h{g}"] = {"members": m, "state_name": {y: h["state"]}, "household_vehicles_value": {y: 0}}
    return s


def split(values, sizes):
    out, at = [], 0
    for z in sizes:
        out.append([float(v) for v in values[at:at + z]]); at += z
    return out


def calculate(rows, out, lawful):
    from policyengine_us import Simulation
    after = json.loads(pathlib.Path(lawful).read_text()) if lawful != "no" else None
    result = [None] * len(rows)
    entered = lambda h: any(u[0] or u[1] is not None for u in h["units"])
    for year in sorted({h["year"] for h in rows}):
        for with_status in (False, True):  # an entered filing status would read as "single" for everybody else in the run
            at = [k for k, h in enumerate(rows) if h["year"] == year and entered(h) == with_status]
            if not at: continue
            part = []
            for k in at:
                h = json.loads(json.dumps(rows[k]))
                if with_status:
                    for u, x in enumerate(h["units"]):
                        if x[0] is None:
                            roles = [p["role"] for p in h["people"] if p["unit"] == u]
                            x[0] = "JOINT" if "S" in roles else "HEAD_OF_HOUSEHOLD" if "D" in roles else "SINGLE"
                        if x[1] is None: x[1] = False
                part.append(h)
            req = None
            if after is not None:
                req = [[after[k]["file"][j] if v is None else v for j, v in enumerate(law(rows[k]) or after[k]["file"])] for k in at]
            sim = Simulation(situation=situation(part, req))
            people, units = [len(h["people"]) for h in part], [len(h["units"]) for h in part]
            homes = [len({p["home"] for p in h["people"]}) for h in part]
            get = lambda v, size: split(sim.calculate(v, year), size)
            f, m, aca = get("medicaid_person_is_required_to_file", people), get("medicaid_magi", units), get("aca_magi", units)
            try:
                net, ptc, med, chip = get("household_net_income", homes), get("aca_ptc", units), get("medicaid", people), get("chip", people)
            except Exception as error:
                print("no net income for", year, type(error).__name__, str(error)[:200], flush=True)
                net = ptc = med = chip = [[0.0]] * len(at)
            for j, k in enumerate(at):
                result[k] = dict(file=[int(x) for x in f[j]], magi=m[j], aca=aca[j], net=sum(net[j]), ptc=sum(ptc[j]), medicaid=sum(med[j]), chip=sum(chip[j]))
    pathlib.Path(out).write_text(json.dumps(result))


if len(sys.argv) > 2 and sys.argv[1] == "calc":
    calculate(json.loads(pathlib.Path(sys.argv[2]).read_text()), sys.argv[3], sys.argv[4])
    sys.exit()
if __name__ != "__main__" and os.environ.get("ONLYLAW"):
    raise SystemExit

word = lambda n: (F / n).read_text().split()[0]
WORK.mkdir(parents=True, exist_ok=True)
trees = {}
for name, patch, tree in (("main", None, None), ("change", "change.patch", "tree.txt"), ("other", "other.patch", "other-tree.txt")):
    t = WORK / name
    subprocess.run(["git", "init", "-q", t], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", t, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
        time.sleep(20)
    subprocess.run(["git", "-C", t, "checkout", "-q", "FETCH_HEAD"], check=True)
    if patch:
        subprocess.run(["git", "-C", t, "apply", "--index", F / patch], check=True)
        have = subprocess.run(["git", "-C", t, "write-tree"], check=True, capture_output=True, text=True).stdout.strip()
        print(name, "is the commit's tree:", have == word(tree), flush=True)
    trees[name] = t
print("base", word("base"), "change joined", word("head"), "other joined", word("other"), flush=True)
r = random.Random(13137)
first = named()
rows = first + [drawn(r, y) for y, n in ((2017, 200), (2018, 200), (2019, 200), (2025, 800), (2026, 400), (2027, 200)) for _ in range(n)]
(WORK / "rows.json").write_text(json.dumps(rows))
got = {}
for name, tree, lawful in (("main", "main", "no"), ("change", "change", "no"), ("other", "other", "no"), ("law", "change", str(WORK / "change.json"))):
    code = f"import sys, runpy\nsys.path[:0]=[{CORE!r}, {str(trees[tree])!r}]\nsys.argv=['ab.py','calc',{str(WORK / 'rows.json')!r},{str(WORK / (name + '.json'))!r},{lawful!r}]\nrunpy.run_path({str(F / 'ab.py')!r}, run_name='__main__')"
    t0 = time.time()
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True, cwd=WORK, env={**os.environ, "PROBEDIR": str(F)})
    got[name] = json.loads((WORK / (name + ".json")).read_text())
    print(name, "done in", round(time.time() - t0), "s", flush=True)


def far(magi, want): return sum(abs(a - b) for a, b in zip(magi, want))
def short(h): return " ".join(f"{p['role']}{p['unit']}{'' if not p['home'] else 'h' + str(p['home'])}:{p['age']}" + "".join(f",{v}{p[v]}" for v in ("w", "i", "ss", "se") if p[v]) + (",blind" if p["blind"] else "") + (",elsewhere" if p["elsewhere"] else "") for p in h["people"]) + (f" units{h['units']}" if any(u[0] or u[1] is not None for u in h["units"]) else "") + (" " + h["state"])
def turn(k, a, b, reading="J1"):
    """How version b moves home k against version a: word and amount."""
    x, z = got[a][k]["magi"], got[b][k]["magi"]
    if far(x, z) <= 0.05: return "same", 0.0
    need = law(rows[k], reading)
    if need is None: return "nolaw", far(x, z)
    want = counted(rows[k], need)
    d = far(x, want) - far(z, want)
    return ("nearer" if d > 0.05 else "further" if d < -0.05 else "samedistance"), abs(d)


print("== the hand rule against the version forced to it: counted income off in", sum(law(h) is not None and far(got["law"][k]["magi"], counted(h, law(h))) > 0.5 for k, h in enumerate(rows)), "homes")
for k, h in enumerate(rows):
    if law(h) is not None and far(got["law"][k]["magi"], counted(h, law(h))) > 0.5:
        print("  OFF", h["kind"], h["year"], short(h), got["law"][k]["magi"], counted(h, law(h))); break
print("== medicaid_magi and aca_magi differ in", {v: sum(far(g["magi"], g["aca"]) > 0.5 for g in got[v]) for v in got})
print("== no married dependent: main off the hand rule in", sum(law(h) is not None and far(got["main"][k]["magi"], counted(h, law(h))) > 0.5 for k, h in enumerate(rows) if h["kind"] == "no married dependent"), "of", sum(h["kind"] == "no married dependent" and law(h) is not None for h in rows))
print("== named homes: year | home | counted income main / change / other / law | nets main / change / other / law | turn of the change | of the other")
for k in range(len(first)):
    h = rows[k]; need = law(h)
    a, b = turn(k, "main", "change"), turn(k, "main", "other")
    if a[0] == b[0] == "same" and h["kind"][0] == "S" : continue
    if h["year"] in (2017, 2019, 2027) and a[0] == "same" and (need is None or far(got["change"][k]["magi"], counted(h, need)) < 0.5): continue
    print(h["year"], "|", h["kind"], "|", got["main"][k]["magi"], got["change"][k]["magi"], got["other"][k]["magi"], counted(h, need) if need else None, "|", *(round(got[v][k]["net"], 2) for v in ("main", "change", "other", "law")), "|", *a, "|", *b)
print("== standard homes that move:", [rows[k]["kind"] for k in range(len(first)) if rows[k]["kind"][0] == "S" and turn(k, "main", "change")[0] != "same"])
print("== homes of 2017 that move:", sum(turn(k, "main", "change")[0] != "same" for k, h in enumerate(rows) if h["year"] == 2017), "of", sum(h["year"] == 2017 for h in rows))
for who, a, b in (("CHANGE AGAINST MAIN", "main", "change"), ("OTHER AGAINST MAIN", "main", "other"), ("CHANGE AGAINST OTHER", "other", "change")):
    for reading in ("J1", "J2", "Z"):
        c, top, total = collections.Counter(), {}, collections.Counter()
        for k, h in enumerate(rows):
            w, d = turn(k, a, b, reading)
            for scope in ("all",) + (("random",) if h["drawn"] else ()):
                c[scope, w] += 1; total[scope, w] += d
                if d > top.get((scope, w), (0,))[0]: top[scope, w] = (d, k)
        print("==", who, "reading", reading, {f"{s} {w}": (n, round(total[s, w]), round(top.get((s, w), (0,))[0], 2)) for (s, w), n in sorted(c.items())})
print("== by kind and year, change against main and other against main (reading J1), random homes: run, change nearer, further, other nearer, further, main right, change right, other right")
table = collections.defaultdict(collections.Counter)
for k, h in enumerate(rows):
    if not h["drawn"]: continue
    c = table[h["kind"], h["year"]]; c["run"] += 1
    c["cn" if turn(k, "main", "change")[0] == "nearer" else "cf" if turn(k, "main", "change")[0] == "further" else "x"] += 1
    c["on" if turn(k, "main", "other")[0] == "nearer" else "of" if turn(k, "main", "other")[0] == "further" else "x"] += 1
    need = law(h)
    if need is not None:
        for v, n in (("main", "mr"), ("change", "cr"), ("other", "or")): c[n] += far(got[v][k]["magi"], counted(h, need)) < 0.5
for (kind, y), c in sorted(table.items()):
    print(kind, "|", y, "|", *(c[n] for n in ("run", "cn", "cf", "on", "of", "mr", "cr", "or")))
print("== net income against the lawful one, random homes")
for who, a, b in (("change", "main", "change"), ("other", "main", "other")):
    c, top = collections.Counter(), {}
    for k, h in enumerate(rows):
        if not h["drawn"] or law(h) is None: continue
        x, z = abs(got[a][k]["net"] - got["law"][k]["net"]), abs(got[b][k]["net"] - got["law"][k]["net"])
        w = "nearer" if x - z > 1 else "further" if z - x > 1 else "same"
        c[w] += 1; c[w + " total"] += round(abs(x - z))
        if abs(x - z) > top.get(w, (0,))[0]: top[w] = (abs(x - z), k)
    print(who, dict(c))
    for w, (d, k) in top.items():
        if w != "same": print("  largest", w, round(d, 2), rows[k]["kind"], rows[k]["year"], short(rows[k]), "net", *(round(got[v][k]["net"], 2) for v in ("main", "change", "other", "law")), "magi", *(got[v][k]["magi"] for v in ("main", "change", "other", "law")))
print("== largest move of each kind (change against main)")
best = {}
for k, h in enumerate(rows):
    w, d = turn(k, "main", "change")
    if w == "same" or not h["drawn"]: continue
    key = (h["kind"], h["year"], w)
    if d > best.get(key, (0,))[0]: best[key] = (d, k)
for (kind, y, w), (d, k) in sorted(best.items()):
    need = law(rows[k])
    print(w, round(d, 2), "|", kind, "|", y, "|", short(rows[k]), "| magi", *(got[v][k]["magi"] for v in ("main", "change", "other")), counted(rows[k], need) if need else None, "| net", *(round(got[v][k]["net"], 2) for v in ("main", "change", "other", "law")))
shown = collections.Counter()
print("== homes that end further with the change (at most eight a kind)")
for k, h in enumerate(rows):
    if turn(k, "main", "change")[0] in ("further", "samedistance") and h["drawn"]:
        shown[h["kind"]] += 1
        if shown[h["kind"]] <= 8:
            print(turn(k, "main", "change"), h["kind"], h["year"], short(h), "| magi", *(got[v][k]["magi"] for v in ("main", "change", "other")), counted(h, law(h)), "| Z", counted(h, law(h, "Z")), "| net", *(round(got[v][k]["net"], 2) for v in ("main", "change", "other", "law")))
print("further or same distance by kind", dict(shown))
print("== spouse not claimed, status left out: if that spouse really files a separate return, the change is")
c = collections.Counter()
for k, h in enumerate(rows):
    if h["drawn"] and "spouse not claimed" in h["kind"] and not h["sep"] and h["year"] in LAW and turn(k, "main", "change")[0] != "same":
        twin = counted(h, law({**h, "sep": [2]}))
        x, z = far(got["main"][k]["magi"], twin), far(got["change"][k]["magi"], twin)
        c[turn(k, "main", "change")[0], "twin nearer" if z < x - 0.05 else "twin further" if z > x + 0.05 else "twin same"] += 1
print(dict(c))
CHECK = f"import sys\nsys.path[:0]=[{CORE!r}, {str(trees['change'])!r}]\nsys.argv=['policyengine-core','check-formulas','--base-ref',{word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
done = subprocess.run([sys.executable, "-I", "-B", "-c", CHECK], cwd=trees["change"], capture_output=True, text=True)
print("== check-formulas rc", done.returncode, (done.stdout + done.stderr)[-1600:])
T = str(trees["change"]); folder = "policyengine_us/tests/policy/baseline/gov/hhs/medicaid/income"
code = f"import os, sys\nsys.path[:0]=[{CORE!r}, {T!r}]\nos.chdir({T!r})\nimport policyengine_us\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({T!r}, {folder!r})], {{'verbose': False}}))"
done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
print("== test folder", folder, "rc", done.returncode, (done.stdout + done.stderr)[-700:])
print("SUMMARY: done")
