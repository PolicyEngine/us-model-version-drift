"""On a GitHub runner: draw made-up California homes, work out the lawful Medi-Cal result apart from the model, run the model on a base commit and on a new commit,
one calculation at a time, and print only counts and at most 200 people who are right on the base and wrong now. Also runs the formula check for the new commit."""
import collections, json, os, pathlib, shutil, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
F = pathlib.Path(os.environ.get("PROBEDIR", HERE))
RANDOM, SECOND, EACH = (int(x) for x in os.environ.get("SIZES", "9000,9000,700").split(","))
YEARS = (2022, 2023, 2024, 2025, 2026)
TMP = "/w/tmp"


def homes():
    import homes as H
    import homes2 as H2
    import kinds as K
    import hand
    out = []
    for n, a, b in (("first", 4711, 77), ("fresh", 9101, 9102)):
        for h in H.draw(RANDOM, a): h.roles = True; h.set = f"random homes of all kinds, {n} draw"; h.group = h.set; out.append(h)
        for h in H2.draw(SECOND, b): h.set = f"random homes with more young spouses and two homes, {n} draw"; h.group = h.set; out.append(h)
    for k in K.NAMES:
        for h in K.draw(EACH, 2027, k): h.set = "kinds drawn on purpose"; h.group = k; out.append(h)
    return out + hand.homes()


def situation(hs):
    """One situation for many homes. Every entry that a user would type, and no other."""
    y = str(hs[0].y); people, units, wed, homes_, base, ids = {}, {}, {}, {}, 0, []
    at = lambda **k: {a: {y: v} for a, v in k.items()}
    for h in hs:
        for i, q in enumerate(h.p):
            v = dict(person_id=base + i + 1, age=q.age)
            if q.student: v["is_full_time_student"] = True
            if q.preg: v["current_pregnancies"] = q.preg; v["is_pregnant"] = True
            if h.roles or q.role == "dep": v["is_tax_unit_dependent"] = q.role == "dep"
            if q.own: v["own_children_in_household"] = q.own
            for a, x in (("employment_income", q.wages), ("social_security_retirement", q.ss), ("taxable_interest_income", q.interest)):
                if x: v[a] = x / 100
            if q.parents and q.linked:
                for a, j in enumerate(q.parents, 1): v[f"parent_{a}_id"] = base + j + 1 if j is not None else 90000000 + base * 10 + (q.absent or 0) + a
            people[f"p{base + i}"] = at(**v); ids.append((h, i))
        for u in sorted(h.files):
            units[f"t{base}_{u}"] = {"members": [f"p{base + j}" for j in h.unit(u)], **at(medicaid_expects_to_file=h.files[u]), **(at(cohabitating_spouses=True) if h.flag[u] else {})}
        done = set()
        for i, q in enumerate(h.p):
            if i in done: continue
            m = [i] if q.spouse is None else [i, q.spouse]; done |= set(m)
            wed[f"m{base + i}"] = {"members": [f"p{base + j}" for j in m]}
        for g in sorted({q.home for q in h.p}): homes_[f"h{base}_{g}"] = [f"p{base + j}" for j, q in enumerate(h.p) if q.home == g]
        base += len(h.p)
    return dict(people=people, tax_units=units, marital_units=wed, families={k: {"members": m} for k, m in homes_.items()},
                households={k: {"members": m, "state_code": {y: "CA"}} for k, m in homes_.items()}), ids


def batches(hs):
    for y in YEARS:
        mine = [h for h in hs if h.y == y]; n = -(-sum(len(h.p) for h in mine) // 3000)
        for j in range(n): yield mine[j::n]


def model(tree, forced, name):
    """In a process of its own: the model's results for every person, in the order of the batches."""
    import numpy as np
    from policyengine_us import Simulation
    out = collections.defaultdict(list); start = time.time()
    for g in batches(homes()):
        s, ids = situation(g); y = g[0].y; sim = Simulation(situation=s)
        order = list(sim.populations["person"].ids); assert order == [f"p{i}" for i in range(len(ids))], order[:5]
        if forced: sim.set_input("medicaid_household_is_settled", y, np.ones(len(ids), dtype=bool))
        out["eligible"] += [bool(x) for x in sim.calculate("is_medicaid_eligible", y)]
        out["size"] += [int(x) for x in sim.calculate("medicaid_household_size", y)]
        out["income"] += [round(float(x), 2) for x in sim.calculate("medicaid_household_income", y)]
        if name != "base": out["settled"] += [bool(x) for x in sim.calculate("medicaid_household_is_settled", y)]
        if forced: out["amount"] += [round(float(x), 2) for x in sim.calculate("medicaid", y)]
    json.dump(out, open(f"{TMP}/{name}.json", "w"))
    print(f"{name}: {len(out['eligible'])} people, {time.time() - start:.0f} s", flush=True)


def compare():
    import homes as H
    hs = homes(); ppl = [(h, i) for g in batches(hs) for h in g for i in range(len(h.p))]
    base, new, full = (json.load(open(f"{TMP}/{n}.json")) for n in ("base", "new", "forced"))
    assert len(ppl) == len(base["eligible"]) == len(new["eligible"]) == len(full["eligible"])
    t, by, losers = collections.Counter(), collections.defaultdict(collections.Counter), []
    kept, moved, gone = collections.defaultdict(lambda: [0, 0, 0.0]), 0, 0
    for q, (h, i) in enumerate(ppl):
        l, m, n, f = h.law(i), base["eligible"][q], new["eligible"][q], full["eligible"][q]
        if h.set == "by hand":
            if i == 0: print("HAND", h.kind)
            print(f"  p{i} of {h.p[i].age}: law {l} base {m} now {n} settled {new['settled'][q]} size {new['size'][q]} income {new['income'][q]} published limit for all {f} amount {full['amount'][q]}")
            continue
        c = "right in both" if l == m == n else "right only now" if l == n else "right only on base" if l == m else "right in neither"
        t[c] += 1; by[h.set][c] += 1; by["  " + h.group][c] += 1
        if m != n and not new["settled"][q]: moved += 1
        if m and not n: gone += 1
        if c == "right only on base": losers.append((h, i, l, m, n, q))
        if f and not n:                                             # between the two limits, and the entries don't settle it
            s = h.p[h.p[i].spouse] if h.p[i].spouse is not None else None
            who = "filer" if h.p[i].role != "dep" and h.files[h.p[i].unit] else "claimed" if h.files[h.p[i].unit] else "no return"
            other = s and s.unit != h.p[i].unit
            k = kept[h.group, who, "spouse has income" if s and s.magi else "spouse without income" if s else "no spouse",
                     ("entered as living together" if h.flag[h.p[i].unit] else "not entered as living together") if other else "spouse is a dependent" if s and s.role == "dep" else "-"]
            k[0 if l else 1] += 1; k[2] = max(k[2], full["amount"][q])
    print("homes", sum(h.set != "by hand" for h in hs), "people", sum(t.values()), dict(t))
    for k, v in by.items(): print("COUNT", k, {c: v[c] for c in ("right in both", "right only now", "right only on base", "right in neither")})
    print("result moved for", moved, "people who aren't settled;", gone, "people lost Medi-Cal")
    for k, (r, w, x) in sorted(kept.items()): print("KEPT", " | ".join(k), "| published limit right", r, "| earlier limit right", w, "| largest yearly amount", x)
    print("KEPT ALL", sum(v[0] for v in kept.values()), sum(v[1] for v in kept.values()))
    print("LOSERS", len(losers))
    for h, i, l, m, n, q in losers[:200]: print("LOSER", f"p{i} law {l} base {m} now {n} size {new['size'][q]} income {new['income'][q]} law {h.law_parts(i)}", h.group, H.show(h))


def main():
    core = next(p for p in sys.path if "/runtime/core-" in p); word = lambda n: (F / n).read_text().split()[0]
    os.makedirs(TMP, exist_ok=True); trees = {n: f"/w/count-{n}" for n in ("base", "new")}
    for n, tree in trees.items():
        git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
        subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
            time.sleep(20)
        git("checkout", "-q", "FETCH_HEAD")
        if n == "new":
            git("apply", "--index", str(F / "change.patch")); have = git("write-tree"); print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
            if have != word("tree.txt"): sys.exit("another tree")
    print("base", word("base"), "new", word("head"), "core", core.split("core-")[1], flush=True)
    run = lambda tree, code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{core!r}, {tree!r}, {str(HERE)!r}]\nos.chdir({tree!r})\n" + code]).returncode
    guard = "/w/tmp/core-guard"; bad = 0                                  # the core that the repository's lock names; its checks aren't in older ones
    lock = next(x for x in (pathlib.Path(trees["new"]) / "uv.lock").read_text().split("[[package]]") if 'name = "policyengine-core"' in x.split("source")[0]).split('version = "')[1].split('"')[0]
    subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", guard, f"policyengine-core=={lock}"], check=True)
    for words in (["check-formulas"], ["rules", "guard"]):
        code = f"""from importlib.metadata import entry_points
e = next(e for e in entry_points(group='console_scripts') if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{words!r}, '--base-ref', {word("base")!r}]
print('#####', *sys.argv, 'core', {lock!r}, flush=True); sys.exit(e.load()())"""
        r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{guard!r}, {trees['new']!r}]\nos.chdir({trees['new']!r})\n" + code]).returncode
        print(words[0], "exit", r, flush=True); bad |= bool(r)
    env = os.environ.get("SIZES", "")
    for n, tree, forced in (("base", trees["base"], False), ("new", trees["new"], False), ("forced", trees["new"], True)):
        r = run(tree, f"os.environ['SIZES'] = {env or '9000,9000,700'!r}\nimport count_remote as c\nc.model({tree!r}, {forced}, {n!r})")
        if r: sys.exit(f"{n} failed: {r}")
    compare(); print("SUMMARY: count done, check-formulas and rules guard", "FAILED" if bad else "passed", flush=True)
    if (F / "tests.txt").exists():                                       # then the test files, as in the runs without a count, on each core
        tests = str(HERE.parents[4] / "scripts/gh_run/local_remote.py"); second = os.environ.get("COREV2")
        if second:
            subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", f"/w/us-hub/runtime/core-{second}", f"policyengine-core=={second}"], check=True)
        for c in [core] + ([f"/w/us-hub/runtime/core-{second}"] if second else []):
            shutil.rmtree("/w/change-tree", ignore_errors=True); print("##### tests with", c.split("runtime/")[1], flush=True)
            r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy\nsys.path[:0] = [{c!r}]\nrunpy.run_path({tests!r}, run_name='__main__')"]).returncode
            print("##### tests with", c.split("runtime/")[1], "exit", r, flush=True); bad |= bool(r)
    sys.exit(1 if bad else 0)


if __name__ == "__main__": main()
