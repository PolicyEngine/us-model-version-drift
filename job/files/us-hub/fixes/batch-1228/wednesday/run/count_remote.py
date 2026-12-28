"""On a GitHub runner: 3,000 made-up homes for each of three rules, calculated at main and at the repaired commit, and compared with an own reckoning of the rule."""
import json, math, os, pathlib, random, subprocess, sys, time

CORE = os.environ.get("CORE_DIR") or next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]
TREES = {"main": "/w/count-main", "now": "/w/count-now"}
OUT = pathlib.Path("/w/count-out"); OUT.mkdir(exist_ok=True)
MONTHS = range(1, 13)
L = {}  # county levels from July 2024: Table 7 of the state's annual report, with children under 12
T7 = """Adams 225 32470;Alamosa 185 1356;Arapahoe 225 31151;Archuleta 185 653;Baca 185 314;Bent 185 370;Boulder 265 10116;Broomfield 265 1714;Chaffee 185 546;Cheyenne 185 115;Clear Creek 185 202;Conejos 185 785;Costilla 185 288;Crowley 185 150;Custer 185 82;Delta 225 1910;Denver 225 30916;Dolores 185 89;Douglas 265 7663;Eagle 270 3169;Elbert 185 322;El Paso 185 31309;Fremont 185 2006;Garfield 225 3937;Gilpin 225 260;Grand 225 325;Gunnison 185 270;Hinsdale 185 28;Huerfano 225 248;Jackson 225 77;Jefferson 225 15111;Kiowa 185 56;Kit Carson 185 361;Lake 225 153;La Plata 185 2074;Larimer 225 11529;Las Animas 185 644;Lincoln 185 259;Logan 185 1197;Mesa 185 6719;Mineral 185 20;Moffat 185 711;Montezuma 185 1588;Montrose 185 2044;Morgan 185 1773;Otero 185 1399;Ouray 185 55;Park 225 249;Phillips 185 297;Pitkin 300 477;Prowers 185 909;Pueblo 185 10371;Rio Blanco 185 340;Rio Grande 185 353;Routt 265 842;Saguache 185 467;San Juan 225 12;San Miguel 225 313;Sedgwick 185 134;Summit 265 988;Teller 185 468;Washington 185 169;Weld 185 14203;Yuma 185 496"""
KIDS = {}
for row in T7.split(";"):
    *name, level, kids = row.split(); key = "_".join(name).upper() + "_COUNTY_CO"; L[key] = int(level); KIDS[key] = int(kids)
assert len(L) == 64
mk = lambda y, m: f"{y}-{m:02d}"


def situation(homes, year):
    s = {g: {} for g in ("people", "households", "tax_units", "spm_units", "families", "marital_units")}
    for i, h in enumerate(homes):
        names = []
        for j, p in enumerate(h["people"]):
            n = f"p{i}_{j}"; names.append(n); s["people"][n] = p
        for g in ("households", "tax_units", "spm_units", "families"):
            s[g][f"{g}{i}"] = {"members": names}
        s["households"][f"households{i}"] |= h["household"]
        units = [[names[k] for k in u] for u in h["marital"]]
        for k, u in enumerate(units):
            s["marital_units"][f"m{i}_{k}"] = {"members": u}
    return s


# ---------------------------------------------------------------- SSI
RATE = {2022: (841, 1261), 2023: (914, 1371), 2025: (967, 1450), 2026: (994, 1491)}
def ssi_homes():
    r = random.Random(13297); homes = []
    for i in range(3000):
        year = 2023 if i % 10 < 3 else 2026
        monthly = i % 10 in (2, 7, 8, 9)      # incomes entered by the month
        blank = i % 10 == 3                      # last November and December left out
        pair = r.random() < 0.45
        how = r.choice(["married", "married", "own marital units"]) if pair else "single"
        level = lambda: r.choice([0, 0, round(r.uniform(100, 900), 2), round(r.uniform(900, 1800), 2), round(r.uniform(1800, 3400), 2)])
        a, b = level(), level()
        pattern = r.choice(["steady", "last year only", "two levels"]) if not monthly else r.choice(["stops", "starts", "season", "ended in summer"])
        last, this = [a] * 12, [b] * 12
        if pattern == "steady": this = [a] * 12
        if pattern == "last year only": this = [0] * 12
        if pattern == "stops": k = r.randint(1, 11); last = [b] * 12; this = [b] * k + [0] * (12 - k)
        if pattern == "starts": k = r.randint(1, 11); last = [0] * 12; this = [0] * k + [b] * (12 - k)
        if pattern == "season": k = r.randint(1, 8); n = r.randint(2, 4); last = [0] * 12; this = [b if k <= m < k + n else 0 for m in range(1, 13)]
        if pattern == "ended in summer": last = [a] * 8 + [0] * 4; this = [0] * 12
        pension = [r.choice([0, 0, round(r.uniform(100, 950), 2)]) for _ in range(2)]
        ages = r.sample(range(67, 90), 2)
        start = r.choice([-1, -1, 1, r.randint(2, 12)]); stop = r.choice([12, 12, r.randint(max(start, 1), 12)])
        helped = {m: start <= m <= stop for m in range(-1, 13)}  # -1, 0: last November, December
        kind = r.choice(["ssi_receives_outside_shelter_support", "ssi_receives_food_from_others"]) if year == 2023 else "ssi_receives_outside_shelter_support"
        value = r.choice([0, round(r.uniform(60, 700), 2)]) if "shelter" in kind else 0
        cents = lambda xs: round(sum(xs), 2)
        people = []
        for j in range(2 if pair else 1):
            w = (last, this) if j == 0 else ([0] * 12, [0] * 12)
            p = {"age": {year - 1: ages[j], year: ages[j] + 1}, "employment_income": {year - 1: cents(w[0]), year: cents(w[1])},
                 "social_security": {year - 1: round(pension[j] * 12, 2), year: round(pension[j] * 12, 2)}}
            for name in ("ssi_receives_outside_shelter_support", "ssi_receives_food_from_others"):
                on = {mk(year, m): bool(helped[m] and j == 0 and name == kind) for m in MONTHS}
                if not blank: on |= {mk(year - 1, 11): bool(helped[-1] and j == 0 and name == kind), mk(year - 1, 12): bool(helped[0] and j == 0 and name == kind)}
                p[name] = on
            v = {mk(year, m): value if j == 0 and helped[m] else 0 for m in MONTHS}
            if not blank: v |= {mk(year - 1, 11): value if j == 0 and helped[-1] else 0, mk(year - 1, 12): value if j == 0 and helped[0] else 0}
            p["ssi_shelter_support_value"] = v
            if monthly:
                own = how != "married" and j == 1
                p["ssi_marital_earned_income"] = {mk(year, m): 0 if own else this[m - 1] for m in MONTHS} | {mk(year - 1, m): 0 if own else last[m - 1] for m in (11, 12)}
            people.append(p)
        homes.append({"group": f"{year}{' monthly' if monthly else ''}{' blank' if blank else ''}", "kind": f"{pattern}, {'no last-year entry' if blank else 'entered'}", "how": how, "year": year,
                      "people": people, "household": {"state_code": {year - 1: "AL", year: "AL"}}, "marital": [[0], [1]] if how == "own marital units" else [list(range(len(people)))],
                      "truth": {"last": last, "this": this, "pension": pension[:len(people)], "helped": {str(k): v for k, v in helped.items()}, "value": value, "food": "food" in kind, "blank": blank}})
    return homes


def ssi_law(h):
    """20 CFR 416.420, with wages counted in their own month, as the model does everywhere."""
    t, y = h["truth"], h["year"]; total = 0
    units = [(0, 1)] if h["how"] == "married" else [(j,) for j in range(len(h["people"]))]
    for u in units:
        couple = len(u) == 2; rate = lambda yr: RATE[yr][couple]
        wage = lambda m: (t["this"][m - 1] if m > 0 else t["last"][m + 11]) if 0 in u else 0
        un = sum(t["pension"][j] for j in u)
        support = lambda m, yr: 0 if 0 not in u or not t["helped"][str(m)] else min(t["value"] or 1e9, rate(yr) / 3 + 20)
        def countable(m, s):
            x = un + s; g = min(20, x); return x - g + max(wage(m) - 65 - (20 - g), 0) / 2
        stop = {m: round(countable(m, support(m, y if m > 0 else y - 1)), 4) > rate(y if m > 0 else y - 1) for m in range(-1, 13)}
        for m in MONTHS:
            if stop[m]: continue
            source = m if stop[m - 1] else m - 1 if stop[m - 2] else m - 2
            total += max(rate(y) - countable(m, support(source, y)), 0)
    return total


# ---------------------------------------------------------------- Indiana
STANDARD = {"licensed": 49.35 * 365 / 12, "county": 37 * 365 / 12}
CEILING = {"licensed": 1501.06, "county": 1125.41}
def in_homes():
    r = random.Random(11636); homes = []
    for i in range(3000):
        monthly = i % 10 < 4
        how = r.choice(["single"] * 4 + ["spouse at home"] * 3 + ["both in the same kind"] * 2 + ["two kinds", "own marital units, same kind"])
        n = 1 if how == "single" else 2
        first = r.choice(["licensed", "licensed", "county"]); other = {"licensed": "county", "county": "licensed"}[first]
        places = [first] + ([] if n == 1 else [None if how == "spouse at home" else other if how == "two kinds" else first])
        people, truth = [], []
        for j in range(n):
            source = r.choice(["none", "pension", "wages"]) if j == 0 or how != "spouse at home" else r.choice(["none", "none", "pension"])
            x = round(r.uniform(200, 2600), 2); z = round(r.uniform(200, 4200), 2); k = r.randint(1, 11)
            change = monthly and r.random() < 0.7 and source != "none"
            series = [0] * 12 if source == "none" else [x if m <= k else z for m in MONTHS] if change else [x] * 12
            savings = r.choice([0, round(r.uniform(0, 1500), 2), round(r.uniform(1000, 2000), 2), round(r.uniform(1900, 2100), 2), round(r.uniform(2000, 6000), 2), 1500, 2000, 2000.01])
            expenses = r.choice([0, 0, round(r.uniform(50, 1500), 2)]) if source == "wages" else 0
            truth.append({"place": places[j], "wages": series if source == "wages" else [0] * 12, "other": series if source == "pension" else [0] * 12, "savings": savings, "expenses": expenses, "change": change})
        for j in range(n):
            q = truth[j]
            p = {"age": {2026: 70 + j}, "medicaid_enrolled": {2026: q["place"] is not None}, "ssi": {mk(2026, m): 0 for m in MONTHS},
                 "in_resides_in_licensed_residential_facility": {mk(2026, m): q["place"] == "licensed" for m in MONTHS},
                 "in_resides_in_unlicensed_residential_facility": {mk(2026, m): q["place"] == "county" for m in MONTHS},
                 "in_ssp_rcap_countable_resources": {mk(2026, m): q["savings"] for m in MONTHS}, "in_ssp_rcap_work_expenses": {mk(2026, m): q["expenses"] for m in MONTHS},
                 "employment_income": {2026: round(sum(q["wages"]), 2)}, "pension_income": {2026: round(sum(q["other"]), 2)}}
            if monthly:
                both = range(n) if n == 2 and "own marital" not in how else [j]
                for name, key in (("ssi_marital_earned_income", "wages"), ("ssi_marital_unearned_income", "other")):
                    p[name] = {mk(2026, m): round(sum(truth[k][key][m - 1] for k in both), 2) for m in MONTHS}
            people.append(p)
        changed = any(q["change"] for q in truth)
        homes.append({"group": "monthly" if monthly else "yearly", "kind": f"{how}, {'income changes' if changed else 'steady income'}", "how": how, "year": 2026, "people": people, "household": {"state_code": {2026: "IN"}},
                      "marital": [[0], [1]] if "own marital" in how else [list(range(n))], "truth": truth})
    return homes


def in_law(h, countable):
    total = 0
    t = h["truth"]
    for j, q in enumerate(t):
        if not q["place"]: continue
        together = len(t) == 2 and h["how"] == "both in the same kind"
        saved = q["savings"] + (t[1 - j]["savings"] if together else 0)
        if round(saved, 2) > (3000 if together else 2000): continue
        for m in MONTHS:
            w, o = q["wages"][m - 1], q["other"][m - 1]
            counted = w + o - 52 - max(w - 16 - q["expenses"], 0) / 2
            if counted > CEILING[q["place"]] + 0.0011: continue
            total += max(STANDARD[q["place"]] - countable[j][m - 1], 0)
    return total


# ---------------------------------------------------------------- Colorado
def co_homes():
    r = random.Random(11444); homes = []; names = list(L)
    for i in range(3000):
        none = i % 10 == 9
        true = r.choices(names, [KIDS[n] for n in names])[0] if none or i % 2 else r.choice(names)
        adults = r.choice([1, 1, 2]); children = r.choice([1, 1, 2, 3]); size = adults + children
        how = "one parent" if adults == 1 else r.choice(["married", "own marital units"])
        guide = (15650 + 5500 * (size - 1)) / 12
        income = guide * r.uniform(1.5, 3.2); support = r.choice([0, 0, 0, round(r.uniform(50, 600), 2)])
        split = 1 if adults == 1 else r.uniform(0.3, 1)
        count = r.choice(["nobody", "one adult", "both"])
        auth = r.random() < 0.15
        people = [{"age": {2026: r.randint(22, 45)}, "employment_income": {2026: round(12 * income * (split if j == 0 else 1 - split), 2)}, "is_tax_unit_dependent": {2026: False},
                   "co_ccap_qualifying_child_support_paid": {mk(2026, m): support if j == 0 else 0 for m in MONTHS}} for j in range(adults)]
        for j, p in enumerate(people):
            p["own_children_in_household"] = {2026: children if count == "both" or (count == "one adult" and j == 0) else 0}
        people += [{"age": {2026: r.randint(0, 11)}, "is_tax_unit_dependent": {2026: True}, "childcare_hours_per_day": {2026: 8}, "pre_subsidy_childcare_expenses": {2026: 12 * r.choice([600, 900, 1200])},
                    "co_ccap_child_has_authorized_care": {mk(2026, m): auth for m in MONTHS}} for _ in range(children)]
        household = {"state_code": {2026: "CO"}} | ({} if none else {"county_str": {2026: true}})
        homes.append({"group": "no county" if none else "county", "kind": ("no county entered, " if none else "") + ("enrolled" if auth else "new") + f", {how}", "how": f"{how}, child count for {count}", "year": 2026, "people": people, "household": household,
                      "marital": ([[0, 1]] if how == "married" else [[k] for k in range(adults)]) + [[k] for k in range(adults, size)], "truth": {"county": true, "size": size, "auth": auth}})
    return homes


def co_law(h, enrolled, countable, smi):
    t = h["truth"]; total = 0
    for m in MONTHS:
        yearly = 15650 + 5500 * (t["size"] - 1) if m < 10 else 15960 + 5680 * (t["size"] - 1)
        limit = math.floor(yearly * L[t["county"]] / 12 + 0.5)  # cents: the level is in percent
        if t["auth"] or (round(countable[m - 1] * 100) <= limit and smi[m - 1]): total += enrolled[m - 1]
    return total


# ---------------------------------------------------------------- one tree
def child(tree, out):
    sys.path[:0] = [CORE, tree]; os.chdir(tree)
    import numpy as np
    from policyengine_us import Simulation
    done = {}
    for name, make in (("ssi", ssi_homes), ("in", in_homes), ("co", co_homes)):
        homes = make(); rows = [None] * len(homes)
        for group in sorted({h["group"] for h in homes}):
            index = [i for i, h in enumerate(homes) if h["group"] == group]
            batches = [index[k:k + 250] for k in range(0, len(index), 250)]
            for batch in batches:
                part = [homes[i] for i in batch]; year = part[0]["year"]; start = time.time()
                sim = Simulation(situation=situation(part, year))
                sizes = [len(h["people"]) for h in part]; edges = np.cumsum([0] + sizes)
                people = lambda v: np.array([sim.calculate(v, mk(year, m)) for m in MONTHS], dtype=float)
                if name == "ssi":
                    v = people("ssi").sum(axis=0)
                    for a, i in enumerate(batch): rows[i] = {"v": float(v[edges[a]:edges[a + 1]].sum())}
                if name == "in":
                    v, c = people("in_ssp_rcap"), people("ssi_countable_income_monthly")
                    for a, i in enumerate(batch): rows[i] = {"v": float(v[:, edges[a]:edges[a + 1]].sum()), "c": c[:, edges[a]:edges[a + 1]].T.round(4).tolist()}
                if name == "co":
                    v, c, s = people("co_ccap_subsidy"), people("co_ccap_countable_income"), people("co_ccap_smi_eligible")
                    for h in part:
                        for p in h["people"]:
                            if "co_ccap_child_has_authorized_care" in p: p["co_ccap_child_has_authorized_care"] = {mk(2026, m): True for m in MONTHS}
                    sim = Simulation(situation=situation(part, year)); e = people("co_ccap_subsidy")
                    for a, i in enumerate(batch): rows[i] = {"v": float(v[:, a].sum()), "c": c[:, a].tolist(), "s": s[:, a].tolist(), "e": e[:, a].tolist()}
                print(name, group, len(batch), f"{time.time() - start:.0f} s", flush=True)
        done[name] = rows
    pathlib.Path(out).write_text(json.dumps(done))


def main():
    base = word("base"); git = lambda t, *a: subprocess.run(["git", "-C", t, *a], check=True, capture_output=True, text=True).stdout.strip()
    for name, tree in TREES.items():
        subprocess.run(["git", "init", "-q", tree], check=True)
        for _ in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
            time.sleep(20)
        git(tree, "checkout", "-q", "FETCH_HEAD")
    now = TREES["now"]
    git(now, "apply", "--index", str(F / "change.patch")); have = git(now, "write-tree")
    print("main", base, "| now", word("head"), "| the commit's tree:", have == word("tree.txt"), flush=True)
    if have != word("tree.txt"): sys.exit("another tree")
    git(now, "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "state")
    code = f"import sys, os\nsys.path[:0] = [{CORE!r}, {now!r}]\nos.chdir({now!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
    print("##### check-formulas exit", subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode, flush=True)
    jobs = [subprocess.Popen([sys.executable, "-B", __file__, "child", tree, str(OUT / f"{name}.json")], env={**os.environ, "CORE_DIR": CORE}) for name, tree in TREES.items()]
    if any([j.wait() for j in jobs]): sys.exit("a calculation failed")
    got = {n: json.loads((OUT / f"{n}.json").read_text()) for n in TREES}
    from collections import defaultdict
    for name, make in (("ssi", ssi_homes), ("in", in_homes), ("co", co_homes)):
        homes = make(); table = defaultdict(lambda: [0, 0, 0, 0, 0, 0.0, 0.0]); losers = []; off = []; still = []
        hows = defaultdict(lambda: [0, 0, 0])
        for i, h in enumerate(homes):
            a, b = got["main"][name][i], got["now"][name][i]
            law = ssi_law(h) if name == "ssi" else in_law(h, b["c"]) if name == "in" else co_law(h, b["e"], b["c"], b["s"])
            x, y = abs(a["v"] - law), abs(b["v"] - law); tol = 0.06
            for key in (h["kind"], "ALL"):
                row = table[key]; row[0] += 1; row[1] += abs(a["v"] - b["v"]) > tol; row[2] += y < x - tol; row[3] += y > x + tol; row[4] += y <= tol; row[5] += x; row[6] += y
            hows[h["how"]][0] += 1; hows[h["how"]][1] += y < x - tol; hows[h["how"]][2] += y > x + tol
            line = f"{i} {h['kind']} | {h['how']} | main {a['v']:.2f} now {b['v']:.2f} law {law:.2f} | " + (h["truth"]["county"] if name == "co" else json.dumps(h["truth"])[:330])
            if y > x + tol: losers.append((x - y, line))
            elif y > tol and abs(a["v"] - b["v"]) > tol: off.append((-y, line))
            elif y > tol and "no last-year" not in h["kind"] and "no county" not in h["kind"]: still.append((-y, line))
        print(f"\n===== {name}: kind | homes | moved | nearer | further | exactly the law now | error main | error now")
        for key in sorted(table, key=lambda k: (k == "ALL", k)): print(f"{key} | " + " | ".join(str(int(v)) for v in table[key][:5]) + f" | {table[key][5]:,.2f} | {table[key][6]:,.2f}")
        for key in sorted(hows): print("  entered as", key, "| homes, nearer, further:", *hows[key])
        print(f"further: {len(losers)}"); [print("  ", l) for _, l in sorted(losers)[:35]]
        print(f"moved and still off the law: {len(off)}"); [print("  ", l) for _, l in sorted(off)[:12]]
        print(f"not moved and off the law, all entries made: {len(still)}"); [print("  ", l) for _, l in sorted(still)[:10]]


if len(sys.argv) > 1 and sys.argv[1] == "child": child(sys.argv[2], sys.argv[3])
else: main()
