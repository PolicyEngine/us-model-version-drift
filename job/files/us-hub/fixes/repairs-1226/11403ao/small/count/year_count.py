"""On a GitHub runner, one calculation at a time: made-up homes over a whole year on main, on the public commit before and on the new commit, against the lawful
grant worked out apart from the model. Prints counts, hand homes and at most 200 losers. YEARDIR holds main, live, now.patch and tree.txt."""
import collections, json, os, pathlib, shutil, subprocess, sys, tempfile, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); os.environ["COUNT_STATE"] = "nd"; os.environ.setdefault("LASTCHILD", "manual")
from law_nd import by_law
from year_homes import draws, rows_of
from month_homes import month_homes, pays_and_gets, payer_entered
D = pathlib.Path(os.environ["YEARDIR"]); FORMS = ["now"]; word = lambda n: (D / n).read_text().split()[0]
FILE = "policyengine_us/variables/gov/states/nd/dhs/tanf/eligibility/nd_tanf_budgets_stepfamily.py"; TEST = "policyengine_us/tests/policy/baseline/gov/states/nd/dhs/tanf"
Y = os.environ.get("YEAR", "2026"); MONTHS = [f"{Y}-{m:02d}" for m in range(1, 13)]


def hand():
    """The reader's families, the cases of the test file in which the payer is open, and the entries that settle it."""
    def home(hers, his, care, months, extra=(), pays=0, left=None, parent=False):
        r = []
        for i, (age, ids) in enumerate([(30, (0, 0)), (32, (0, 0)), (8, (1, 99)), *extra]):
            q = {"age": {Y: age}, "person_id": {Y: i + 1}, "parent_1_id": {Y: ids[0]}, "parent_2_id": {Y: ids[1]}, "is_tax_unit_dependent": {Y: i > 1}, "employment_income_before_lsr": {Y: [hers, his][i] if i < 2 else 0}, "child_support_expense": {Y: pays if i == 0 else 0}}
            if parent: q["nd_tanf_is_stepparent"] = {m: i == 1 for m in MONTHS}; q["nd_tanf_is_left_out_child"] = {m: ids == (1, 2) for m in MONTHS}
            if left is not None: q["nd_tanf_stepparent_income"] = {m: (left[m in months] if i == 1 else 0) for m in MONTHS}
            r.append(q)
        return dict(people=r, tax_unit=[list(range(len(r)))], marital_unit=[[0, 1], *[[i] for i in range(2, len(r))]], spm_unit={"nd_tanf_work_child_care_expenses": {m: care if m in months and left is None else 0 for m in MONTHS}, "nd_ccap": {m: 0 for m in MONTHS}})
    A = set(MONTHS[3:]); T = {MONTHS[i] for i in (3, 7, 10)}; ALL = set(MONTHS)
    facts = {"A": (6000, 9360, 415, A, (), 2880), "B": (7200, 12000, 450, A), "B second": (9600, 15600, 270, A), "C": (9600, 12000, 207.25, A), "minimum": (12000, 18000, 200, A), "180, 1758, care 380 in three months": (2160, 21096, 380, T), "180, 1730, 700": (2160, 20760, 700, T), "600, 1200, 200": (7200, 14400, 200, T),
             "600, 1200, 200 all year": (7200, 14400, 200, ALL), "600, 1200, 200 in January to March": (7200, 14400, 200, ALL - A), "she 0, he 1758, care 380 all year": (0, 21096, 380, ALL)}
    left = lambda f, care: max(f[1] / 12 - max(f[1] / 12 * .27, 180) - 523 - (f[2] if care else 0), 0)
    return {"nothing entered": {k: home(*f) for k, f in facts.items()}, "she pays, entered": {k: home(*f, parent=True) for k, f in facts.items()}, "he pays, entered": {k: home(*f, left={True: left(f, True), False: left(f, False)}) for k, f in facts.items()}}


if __name__ == "__main__":
    OUT = pathlib.Path(tempfile.mkdtemp()); trees = {}
    for name in ("main", "before", *FORMS):
        trees[name] = where = f"/w/year-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
        for tried in range(3):
            if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("main" if name == "main" else "live")]).returncode: break
            time.sleep(20)
        subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
        if name == "now": subprocess.run([*git, "apply", "--index", str(D / "now.patch")], check=True); print("tree of the new commit", subprocess.run([*git, "write-tree"], check=True, capture_output=True, text=True).stdout.strip(), "wanted", word("tree.txt"))
        print(name, word("main" if name == "main" else "live"), flush=True)
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys,runpy; sys.path[:0]=[{CORE!r},{trees['now']!r}]; runpy.run_path({str(HERE / 'cents_check.py')!r}, run_name='__main__')"], capture_output=True, text=True); print("== cents", done.returncode, done.stdout, done.stderr[-1500:], flush=True)
    homes = draws(int(os.environ.get("SIZE", "1000"))) + month_homes(int(os.environ.get("NEW", "600"))) + (pays_and_gets() if Y == "2026" else []); sets = {"whole year": [], "by month": []}; place = []; n = {k: 1 for k in sets}
    for h in homes:
        k = "by month" if h["monthly"] else "whole year"; e = rows_of(h, n[k]); n[k] += len(e["people"]); place.append((k, len(sets[k]))); sets[k].append(e)
        if h["monthly"]:
            for q in e["people"]: q["child_support_received"] = {Y: 0}
    for payer, rows in payer_entered(int(os.environ.get("NEW", "600")) * 2).items():
        sets["payer " + payer] = [e for _, e in rows]; first = 0
        for i, (h, e) in enumerate(rows):
            homes.append(h); place.append(("payer " + payer, i))
            for q in e["people"]:
                for x in ("person_id", "parent_1_id", "parent_2_id"): q[x] = {Y: q[x][Y] and q[x][Y] + first}
            first += len(e["people"])
    H = hand()
    for k, v in H.items():
        rows = list(v.values()); first = 0
        for e in rows:
            for q in e["people"]:
                for x in ("person_id", "parent_1_id", "parent_2_id"):
                    i = q[x][Y]; q[x][Y] = 0 if i == 0 else 900000 + first if i == 99 else first + i
            first += len(e["people"])
        sets["hand, " + k] = rows
    (OUT / "rows.json").write_text(json.dumps(sets)); got = {}
    for name, tree in trees.items():
        t0 = time.time(); code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'rows.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'year_child.py')!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, "code", done.returncode, round(time.time() - t0), "s", done.stderr[-2500:] if done.returncode else "", flush=True)
        if done.returncode: sys.exit(1)
        got[name] = json.load(open(OUT / f"{name}.json"))
    print("== hand homes, twelve months and the year")
    for k, v in H.items():
        for i, x in enumerate(v): print("  ", k, "|", x); [print("       ", name, "|", *(int(a) if a == int(a) else a for a in got[name]["hand, " + k][i]), "|", round(sum(got[name]["hand, " + k][i]), 2)) for name in trees]
    t = collections.defaultdict(collections.Counter); worst = collections.defaultdict(int); losers = collections.defaultdict(list)
    for h, (k, i) in zip(homes, place):
        a = got["main"][k][i]
        for truth, months in h["truths"].items():
            law = [float(by_law(x, (int(Y), m))[0]) for m, x in enumerate(months, 1)]; total = lambda v: abs(sum(v) - sum(law)); gap = lambda v: sum(abs(x - y) for x, y in zip(v, law)); right = lambda v: gap(v) < .5
            for name in trees:
                if name == "main": continue
                v = got[name][k][i]
                for key in ((h["kind"], truth, name), (h["kind"].split(",")[0], "all", name), *([("couple, " + h["kind"].split(", ")[1], "all", name)] if h["kind"].startswith("couple, ") else [])):
                    c = t[key]; c["homes"] += 1; c["right in both" if right(a) and right(v) else "only now" if right(v) else "only on main" if right(a) else "in neither"] += 1
                    c["nearer"] += total(v) < total(a) - .5; c["further"] += total(v) > total(a) + .5; c["nearer by months"] += gap(v) < gap(a) - .5; c["further by months"] += gap(v) > gap(a) + .5
                    c["as main all year"] += all(abs(x - y) < .5 for x, y in zip(a, v)); c["mixed"] += any(abs(x - y) >= .5 for x, y in zip(a, v)) and any(abs(x - y) < .5 for x, y in zip(a, v))
                if total(v) > total(a) + .5:
                    more = round(total(v) - total(a)); worst[h["kind"], truth, name] = max(worst[h["kind"], truth, name], more); losers[h["kind"], truth, name].append((h["n"], more, [(q["id"], q["age"], q.get("wages", 0)) for q in months[-1]["people"]], a, v, law))
    print("== over the year", Y, " a home counts once for each truth that fits its entries")
    for key, c in sorted(t.items()): print("  ", " | ".join(key), {a: b for a, b in c.items() if b}, "largest further", worst.get(key, 0))
    left = 200; print("== further from the law over the year than on main", {" | ".join(k): len(v) for k, v in sorted(losers.items())})
    for key, rows in sorted(losers.items()):
        for x in sorted(rows, key=lambda r: -r[1])[:min(3 if key[2] == "now" else 1, left)]: left -= 1; print("  ", " | ".join(key), *x)
    print("== the first months in which the new commit isn't main's, couples without ids"); k = 0
    for h, (p, i) in zip(homes, place):
        if h["kind"].startswith("couple, no id") and any(abs(x - y) >= .5 for x, y in zip(got["main"][p][i], got["now"][p][i])) and k < 20: k += 1; print("  ", h["n"], h["kind"], got["main"][p][i], got["now"][p][i])
    print(k, "shown")
