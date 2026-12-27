"""On a GitHub runner: made-up California homes on main, on the commit before and on the new commit, one calculation at a time. PART=first: the 66,000 homes of the round before,
with the old and with new seeds. PART=second: the check's 25,000 homes with the old and with new seeds, and the kinds of this round. Prints counts and at most 200 people."""
import collections, json, os, pathlib, pickle, shutil, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent; F = pathlib.Path(os.environ.get("PROBEDIR", HERE)); C3 = HERE.parents[2] / "13167c/small"
PATHS = [str(HERE), str(C3 / "count"), str(C3 / "check/count")]; sys.path[:0] = PATHS; sys.dont_write_bytecode = True
PART = os.environ.get("PART", "second"); SCALE = float(os.environ.get("SCALE", "1")); TMP = "/w/tmp"; YEARS = (2022, 2023, 2024, 2025, 2026)
GROUPS = ("right in both", "right only now", "right only on main", "right in neither")


def homes():
    import homes as H, homes2 as H2, kinds as K, kinds2 as K2, kinds3 as K3, hand
    out = []; n = lambda x: max(5, round(x * SCALE))
    def take(hs, set_, group, law, seed):
        for h in hs: h.set, h.group, h.reading, h.seed = set_, group, law, seed; out.append(h)
    if PART == "first":
        for seed, a, b, c, d, k in (("old seeds", 4711, 77, 9101, 9102, 2027), ("new seeds", 51271, 51272, 51273, 51274, 51275)):
            for x in (a, c):
                hs = H.draw(n(9000), x)
                for h in hs: h.roles = True
                take(hs, f"66,000 homes, {seed}, random", "random homes of all kinds", "first", seed)
            for x in (b, d): take(H2.draw(n(9000), x), f"66,000 homes, {seed}, random", "random homes with more young spouses and two homes", "first", seed)
            for name in K.NAMES: take(K.draw(n(3000), k, name), f"66,000 homes, {seed}, on purpose", name, "first", seed)
        take(hand.homes(), "by hand", "by hand", "first", "")
    else:
        for seed, a, b, c, d in (("old seeds", 612, 88001, 88002, 88003), ("new seeds", 51281, 51282, 51283, 51284)):
            for k, name in enumerate(K2.NAMES): take(K2.draw(n(4000), a, k), f"25,000 homes, {seed}, the check's kinds", name, "second", seed)
            hs = H.draw(n(3000), b)
            for h in hs: h.roles = True
            take(hs, f"25,000 homes, {seed}, earlier programs", "first generator", "second", seed)
            take(H2.draw(n(3000), c), f"25,000 homes, {seed}, earlier programs", "second generator", "second", seed)
            for name in K.NAMES: take(K.draw(n(300), d, name), f"25,000 homes, {seed}, earlier programs", name, "second", seed)
        for k, name in enumerate(K3.NAMES): take(K3.draw(n(2500), 51291, k), "kinds of this round", name, "second", "new")
    return out


def batches(hs):
    for own in (False, True):
        for y in YEARS:
            mine = [h for h in hs if h.y == y and hasattr(h, "efiles") == own]; k = -(-sum(len(h.p) for h in mine) // 3000)
            for j in range(k): yield mine[j::k], own


def load(): return pickle.load(open(f"{TMP}/homes.pkl", "rb"))


def model(name):
    import numpy as np, count_remote as C, hand2, kinds3 as K3
    from policyengine_us import Simulation
    out = collections.defaultdict(list); start = time.time(); get = lambda sim, v, y, t: [t(x) for x in sim.calculate(v, y)]; money = lambda x: round(float(x), 2); hs = load(); forced = name == "forced"
    if forced: hs = [h for h in hs if h.seed != "new seeds"]
    hand = []
    for c in hand2.cases() if PART == "second" and not forced else ():
        sim = Simulation(situation=c["situation"]); y = c["y"]
        hand.append([get(sim, "is_medicaid_eligible", y, bool), get(sim, "medicaid_household_size", y, int), get(sim, "medicaid_household_income", y, money), None if name == "main" else get(sim, "medicaid_household_is_settled", y, bool), get(sim, "medicaid", y, money)])
    for g, own in batches(hs):
        s, ids = (K3 if own else C).situation(g); y = g[0].y; sim = Simulation(situation=s); assert list(sim.populations["person"].ids) == [f"p{i}" for i in range(len(ids))]
        if forced: sim.set_input("medicaid_household_is_settled", y, np.ones(len(ids), dtype=bool)); out["amount"] += get(sim, "medicaid", y, money)
        out["eligible"] += get(sim, "is_medicaid_eligible", y, bool)
        if name == "new": out["settled"] += get(sim, "medicaid_household_is_settled", y, bool); out["size"] += get(sim, "medicaid_household_size", y, int); out["income"] += get(sim, "medicaid_household_income", y, money)
    json.dump(dict(out, hand=hand), open(f"{TMP}/{name}.json", "w")); print(f"{name}: {len(out['eligible'])} people, {time.time() - start:.0f} s", flush=True)


def people(hs): return [(h, i) for g, _ in batches(hs) for h in g for i in range(len(h.p))]


def compare():
    import homes as H, hand2, law2 as L, kinds3 as K3
    d = {n: json.load(open(f"{TMP}/{n}.json")) for n in ("main", "before", "new", "forced")}; hs = load(); ppl = people(hs); word = lambda e: " ".join("yes" if x else "no" for x in e)
    assert len(ppl) == len(d["main"]["eligible"]) == len(d["new"]["eligible"]) == len(d["before"]["eligible"])
    where = {(id(h), i): q for q, (h, i) in enumerate(people([h for h in hs if h.seed != "new seeds"]))}; show = lambda h: K3.show(h) if hasattr(h, "efiles") else H.show(h)
    for k, c in enumerate(hand2.cases() if PART == "second" else ()):
        print("HAND", c["title"], "| by hand:", c["by_hand"], "|", c["names"])
        for n in ("main", "before", "new"): e, s, m, t, a = d[n]["hand"][k]; print(f"    {n:7}{word(e)} | size {s} income {m} settled {t and word(t)} amount {a}")
    count = {n: collections.defaultdict(collections.Counter) for n in ("before", "new")}; losers = {n: [] for n in count}; other = collections.Counter(); down = collections.Counter(); back = collections.Counter(); up = collections.Counter(); moved = 0; kept = collections.defaultdict(lambda: [0, 0, 0.0])
    def second(h, i): return L.covers(h, i)
    def first(h, i):
        c = h.__class__; h.__class__ = H.Home
        try: return h.law(i)
        finally: h.__class__ = c
    for q, (h, i) in enumerate(ppl):
        law = (first if h.reading == "first" else second)(h, i); m, b, e = (d[n]["eligible"][q] for n in ("main", "before", "new"))
        if h.set == "by hand":
            if i == 0: print("HAND", h.kind)
            print(f"  p{i} of {h.p[i].age}: law {law} main {m} before {b} now {e} settled {d['new']['settled'][q]} size {d['new']['size'][q]} income {d['new']['income'][q]}"); continue
        alt = law if hasattr(h, "efiles") else (second if h.reading == "first" else first)(h, i); other[h.set, "the other reading differs"] += alt != law
        for n, x in (("before", b), ("new", e)):
            c = GROUPS[0] if law == m == x else GROUPS[1] if law == x else GROUPS[2] if law == m else GROUPS[3]
            count[n][h.set][c] += 1; count[n]["  " + h.set + ": " + h.group][c] += 1; count[n]["ALL"][c] += 1; down[n] += m and not x
            if c == GROUPS[2]: losers[n].append((h, i, q))
            if alt != law and alt == m != x: other[h.set, n + ": right only on main by the other reading"] += 1
        if b and not e: back["right" if law else "wrong", h.group] += 1
        if e and not b: up[h.group] += 1
        moved += m != e and not d["new"]["settled"][q]
        if (id(h), i) in where and not e:
            f = where[id(h), i]
            if d["forced"]["eligible"][f]:
                s = h.p[h.p[i].spouse] if h.p[i].spouse is not None else None; role = getattr(h.p[i], "er", h.p[i].role); files = h.efiles[h.p[i].eu] if hasattr(h, "efiles") else h.files[h.p[i].unit]; flag = h.eflag[h.p[i].eu] if hasattr(h, "efiles") else h.flag[h.p[i].unit]
                who = "filer" if role != "dep" and files else "claimed" if files else "no return"; away = s and s.unit != h.p[i].unit
                k = kept[h.group, who, "spouse has income" if s and s.magi else "spouse without income" if s else "no spouse", ("entered as living together" if flag else "not entered as living together") if away else "spouse is a dependent" if s and s.role == "dep" else "-"]
                k[0 if law else 1] += 1; k[2] = max(k[2], d["forced"]["amount"][f])
    print("homes", sum(h.set != "by hand" for h in hs), "people", sum(count["new"]["ALL"].values()))
    for n in count:
        for k, v in count[n].items(): print("COUNT", n, "|", k, "|", {c: v[c] for c in GROUPS})
    print("lost Medi-Cal against main", dict(down), "| moved against main without being settled", moved, "| more than on the commit before", dict(up))
    print("BACK to main's result since the commit before", dict(back)); print("OTHER READING", dict(other))
    for k, (r, w, x) in sorted(kept.items()): print("KEPT", " | ".join(k), "| published limit right", r, "| earlier limit right", w, "| largest yearly amount", x)
    for n in ("new", "before"):
        print("LOSERS", n, len(losers[n]), dict(collections.Counter(h.group for h, _, _ in losers[n])))
        for h, i, q in losers[n][:160 if n == "new" else 25]: print("LOSER", n, f"p{i} size {d['new']['size'][q]} income {d['new']['income'][q]} settled {d['new']['settled'][q]} law {sorted(h.household(i))} {h.law_parts(i)}", h.group, show(h))


def main():
    core = next(p for p in sys.path if "/runtime/core-" in p); word = lambda n: (F / n).read_text().split()[0]; os.makedirs(TMP, exist_ok=True); trees = {n: f"/w/d-{n}" for n in ("main", "before", "new")}
    for n, tree in trees.items():
        git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip(); subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
            time.sleep(20)
        git("checkout", "-q", "FETCH_HEAD")
        if n != "main":
            git("apply", "--index", str(F / f"{n}.patch")); have = git("write-tree"); print(n, "tree", have, "is the commit's tree:", have == word(f"{n}-tree.txt"), flush=True)
            if have != word(f"{n}-tree.txt"): sys.exit("another tree")
    print("base", word("base"), "new", word("head"), "core", core.split("core-")[1], flush=True); bad = 0
    run = lambda tree, code, scale=SCALE: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = {[core, tree, *PATHS]!r}\nos.environ.update(PART={PART!r}, SCALE='{scale}', PROBEDIR={str(F)!r})\nos.chdir({tree!r})\n" + code]).returncode
    for scale in (0.004, SCALE):                                    # a small round first: an error in the scripts shows after a few minutes
        steps = [("draw", trees["main"], "import count_d as c, pickle\npickle.dump(c.homes(), open(c.TMP + '/homes.pkl', 'wb'))")] + [(n, trees.get(n, trees["new"]), f"import count_d as c\nc.model({n!r})") for n in ("main", "before", "new", "forced")] + [("compare", trees["main"], "import count_d as c\nc.compare()")]
        print("##### round with scale", scale, flush=True)
        for n, tree, code in steps:
            start = time.time()
            if run(tree, code, scale): sys.exit(f"{n} failed")
            print(n, "done in", round(time.time() - start), "s", flush=True)
    print("SUMMARY: count done", flush=True)
    if PART == "first":                                             # the formula checks of the core that the repository's lock names
        guard = "/w/tmp/core-guard"; lock = next(x for x in (pathlib.Path(trees["new"]) / "uv.lock").read_text().split("[[package]]") if 'name = "policyengine-core"' in x.split("source")[0]).split('version = "')[1].split('"')[0]
        subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", guard, f"policyengine-core=={lock}"], check=True)
        for words in (["check-formulas"], ["rules", "guard"]):
            code = f"""from importlib.metadata import entry_points
e = next(e for e in entry_points(group='console_scripts') if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{words!r}, '--base-ref', {word("base")!r}]
print('#####', *sys.argv, 'core', {lock!r}, flush=True); sys.exit(e.load()())"""
            r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{guard!r}, {trees['new']!r}]\nos.chdir({trees['new']!r})\n" + code]).returncode
            print(words[0], "exit", r, flush=True); bad |= bool(r)
        print("SUMMARY: check-formulas and rules guard", "FAILED" if bad else "passed", flush=True)
    else:
        t = "policyengine_us/tests/policy/baseline/gov/hhs/medicaid/income/medicaid_household_is_settled.yaml"; shutil.copy(f"{trees['new']}/{t}", f"{trees['before']}/{t}"); print("##### the new test file on the commit before (failures are expected)", flush=True)
        run(trees["before"], f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({trees['before']!r}, {t!r})], {{'verbose': False}}))""")
    sys.exit(1 if bad else 0)


if __name__ == "__main__": main()
