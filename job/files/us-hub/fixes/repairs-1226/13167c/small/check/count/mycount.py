"""On a GitHub runner: my own households and draws on main, on the commit before, on the new commit and on a trial. One calculation at a time; prints counts and at most 200 people."""
import collections, json, os, pathlib, shutil, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent; F = pathlib.Path(os.environ.get("PROBEDIR", HERE)); THEIRS = HERE.parents[1] / "count"
sys.path[:0] = [str(HERE), str(THEIRS)]; sys.dont_write_bytecode = True
MINE, OLD, EACH = (int(x) for x in os.environ.get("MYSIZES", "4000,3000,300").split(","))
TMP = "/w/tmp"; TREES = os.environ.get("TREENAMES", "main,before,new,trial").split(",")


def homes():
    import homes as H, homes2 as H2, kinds as K, kinds2 as K2
    out = [h for k in range(len(K2.NAMES)) for h in K2.draw(MINE, 612, k)]
    for h in H.draw(OLD, 88001): h.roles = True; h.set = h.group = "first generator, new seed"; out.append(h)
    for h in H2.draw(OLD, 88002): h.set = h.group = "second generator, new seed"; out.append(h)
    for k in K.NAMES:
        for h in K.draw(EACH, 88003, k): h.set = "the ten kinds, new seed"; h.group = k; out.append(h)
    return out


def model(name):
    from policyengine_us import Simulation
    import count_remote as C, hand2
    out = collections.defaultdict(list); start = time.time(); get = lambda sim, v, y, t: [t(x) for x in sim.calculate(v, y)]; hand = []
    for c in hand2.cases():
        sim = Simulation(situation=c["situation"]); y = c["y"]; e = get(sim, "is_medicaid_eligible", y, bool)
        hand.append([e, get(sim, "medicaid_household_size", y, int), [round(x, 2) for x in get(sim, "medicaid_household_income", y, float)],
                     get(sim, "medicaid_household_is_settled", y, bool) if name != "main" else None, [round(x, 2) for x in get(sim, "medicaid", y, float)]])
    for g in C.batches(homes()):
        s, ids = C.situation(g); y = g[0].y; sim = Simulation(situation=s)
        assert list(sim.populations["person"].ids) == [f"p{i}" for i in range(len(ids))]
        out["eligible"] += get(sim, "is_medicaid_eligible", y, bool)
        if name == "new":
            out["settled"] += get(sim, "medicaid_household_is_settled", y, bool); out["size"] += get(sim, "medicaid_household_size", y, int)
            out["income"] += [round(x, 2) for x in get(sim, "medicaid_household_income", y, float)]
    json.dump(dict(out, hand=hand), open(f"{TMP}/{name}.json", "w")); print(f"{name}: {len(out['eligible'])} people, {time.time() - start:.0f} s", flush=True)


def earlier(h, i):
    """The result, household and income by the program of the earlier counts, also for homes that use my own reading."""
    import homes as H
    c = h.__class__; h.__class__ = H.Home
    try: return h.law(i), sorted(h.household(i)), h.law_parts(i)
    finally: h.__class__ = c


def compare():
    import homes as H, count_remote as C, hand2, law2 as L
    d = {n: json.load(open(f"{TMP}/{n}.json")) for n in TREES}
    word = lambda e: " ".join("yes" if x else "no" for x in e)
    for k, c in enumerate(hand2.cases()):
        print("HAND", c["title"], "| by hand:", c["by_hand"]); print("    ", c["names"])
        for n in TREES: e, s, m, t, a = d[n]["hand"][k]; print(f"    {n:7}{word(e)} | size {s} income {m} settled {t and word(t)} amount {a}")
    ppl = [(h, i) for g in C.batches(homes()) for h in g for i in range(len(h.p))]; count = collections.defaultdict(collections.Counter); lose = {n: [] for n in TREES[1:]}; apart = collections.Counter(); show = []
    less = collections.Counter(); down = collections.Counter()
    for q, (h, i) in enumerate(ppl):
        law, loose, theirs = L.covers(h, i), L.covers(h, i, True), earlier(h, i)[0]; m = d["main"]["eligible"][q]
        apart["people"] += 1; apart["loose reading differs"] += law != loose; apart["earlier program differs from my strict reading"] += law != theirs; apart["earlier program differs from both my readings"] += theirs not in (law, loose)
        if theirs not in (law, loose) and len(show) < 12: show.append(f"p{i} mine {law} {sorted(L.household(h, i))} {L.income(h, i)} theirs {earlier(h, i)} {h.group} {H.show(h)}")
        for n in TREES[1:]:
            e = d[n]["eligible"][q]; c = "right in both" if law == m == e else "right only now" if law == e else "right only on main" if law == m else "right in neither"
            count[n, h.set][c] += 1; count[n, h.set + ": " + h.group][c] += 1; down[n] += m and not e
            if c == "right only on main": lose[n].append((h, i, loose, q))
        if "trial" in d and d["new"]["eligible"][q] and not d["trial"]["eligible"][q]: less["right" if law else "wrong", h.group] += 1
    print("homes", len({id(h) for h, _ in ppl}), dict(apart)); print("lost Medi-Cal against main", dict(down))
    for s in show: print("LAWS", s)
    for k, v in count.items(): print("COUNT", *k, {c: v[c] for c in ("right in both", "right only now", "right only on main", "right in neither")})
    print("the trial takes back from new:", dict(less))
    for n, l in lose.items():
        print("LOSERS", n, len(l), "wrong in both readings", sum(not x[2] for x in l), dict(collections.Counter(x[0].group for x in l)))
    for h, i, loose, q in lose["new"][:120]: print("LOSER new", f"p{i} loose {loose} size {d['new']['size'][q]} income {d['new']['income'][q]} law {sorted(L.household(h, i))} {L.income(h, i)}", h.group, H.show(h))
    for h, i, loose, q in lose.get("trial", [])[:40]: print("LOSER trial", f"p{i} loose {loose} law {sorted(L.household(h, i))} {L.income(h, i)}", h.group, H.show(h))


def main():
    core = next(p for p in sys.path if "/runtime/core-" in p); word = lambda n: (F / n).read_text().split()[0]; os.makedirs(TMP, exist_ok=True)
    trees = {n: f"/w/my-{n}" for n in TREES}
    for n, tree in trees.items():
        git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
        subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
            time.sleep(20)
        git("checkout", "-q", "FETCH_HEAD")
        if n != "main":
            git("apply", "--index", str(F / f"{n}.patch")); have = git("write-tree"); print(n, "tree", have, "is the commit's tree:", have == word(f"{n}-tree.txt"), flush=True)
            if have != word(f"{n}-tree.txt"): sys.exit("another tree")
    print("base", word("base"), "new", word("head"), "core", core.split("core-")[1], flush=True)
    paths = [core, "TREE", str(HERE), str(THEIRS)]; env = os.environ.get("MYSIZES", "4000,3000,300")
    run = lambda tree, code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = {[tree if p == 'TREE' else p for p in paths]!r}\nos.environ['MYSIZES'] = {env!r}\nos.chdir({tree!r})\n" + code]).returncode
    for n, tree in trees.items():
        r = run(tree, f"import mycount as c\nc.model({n!r})")
        if r: sys.exit(f"{n} failed: {r}")
    compare(); print("SUMMARY: count done", flush=True)
    if "before" in trees:                                           # the new test file on the commit before: which cases fail there?
        t = "policyengine_us/tests/policy/baseline/gov/hhs/medicaid/income/medicaid_household_is_settled.yaml"; shutil.copy(f"{trees['new']}/{t}", f"{trees['before']}/{t}")
        print("##### the new test file on the commit before", flush=True)
        run(trees["before"], f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({trees['before']!r}, {t!r})], {{'verbose': False}}))""")


if __name__ == "__main__": main()
