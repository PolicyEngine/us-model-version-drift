"""On a GitHub runner: my own homes and single households on main and on the new commit, one calculation at a time; then the new test file on the commit before. Prints counts and at most 200 people."""
import collections, json, os, pathlib, shutil, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent; F = pathlib.Path(os.environ.get("PROBEDIR", HERE)); sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
SIZE, SEED = (int(x) for x in os.environ.get("OWNSIZE", "3500,1227").split(",")); TMP = "/w/tmp"; TREES = os.environ.get("TREENAMES", "main,before,new").split(",")
GROUPS = ("right in both", "right only now", "right only on main", "right in neither")


def model(name, size):
    import own as O, hand_own
    from policyengine_us import Simulation
    out = collections.defaultdict(list); start = time.time(); get = lambda sim, v, y, t: [t(x) for x in sim.calculate(v, y)]; money = lambda x: round(float(x), 2); hand = []
    for c in hand_own.cases():
        sim = Simulation(situation=c["situation"]); y = c["y"]
        hand.append([get(sim, "is_medicaid_eligible", y, bool), get(sim, "medicaid_household_size", y, int), get(sim, "medicaid_household_income", y, money), get(sim, "medicaid_household_is_settled", y, bool) if name != "main" else None, get(sim, "medicaid", y, money)])
    for g in O.batches(O.draw(size, SEED)):
        s, ids = O.situation(g); y = g[0].y; sim = Simulation(situation=s); assert list(sim.populations["person"].ids) == [f"p{i}" for i in range(len(ids))]
        out["eligible"] += get(sim, "is_medicaid_eligible", y, bool)
        if name == "new":
            out["settled"] += get(sim, "medicaid_household_is_settled", y, bool); out["size"] += get(sim, "medicaid_household_size", y, int); out["income"] += get(sim, "medicaid_household_income", y, money)
            out["category"] += [str(x) for x in sim.calculate("medicaid_category", y, decode_enums=True)]
    json.dump(dict(out, hand=hand), open(f"{TMP}/{name}.json", "w")); print(f"{name}: {len(out['eligible'])} people, {time.time() - start:.0f} s", flush=True)


def tag(h, i):
    """hidden: a filer in another home (or somebody on that return) claims a person, and no entry says so. blind: the return claims a blind person from another tax unit in 2026."""
    k = h.p[i].claim if h.p[i].claim not in (None, "out") else h.p[i].ret; t = []
    c = [(j, v) for j, v in enumerate(h.p) if v.claim == k and v.eu != k]
    if any(v.named is None and all(not h.near(j, f) for f in h.r[k][0]) for j, v in c): t.append("hidden")
    if h.y == 2026 and any(v.blind for j, v in c): t.append("blind")
    return " ".join(t)


def compare(size):
    import own as O, hand_own
    d = {n: json.load(open(f"{TMP}/{n}.json")) for n in TREES}; word = lambda e: " ".join("yes" if x else "no" for x in e)
    for k, c in enumerate(hand_own.cases()):
        print("HAND", c["title"], "| by hand:", c["by"], "|", c["names"])
        for n in TREES: e, s, m, t, a = d[n]["hand"][k]; print(f"    {n:7}{word(e)} | size {s} income {m} settled {t and word(t)} amount {a}")
    ppl = [(h, i) for g in O.batches(O.draw(size, SEED)) for h in g for i in range(len(h.p))]; count = {n: collections.defaultdict(collections.Counter) for n in TREES[1:]}; lose = {n: [] for n in TREES[1:]}; more = collections.Counter(); outside = collections.Counter()
    assert all(len(d[n]["eligible"]) == len(ppl) for n in TREES)
    for q, (h, i) in enumerate(ppl):
        if h.p[i].age >= 65 or h.p[i].blind: more["not counted: 65 or older, or blind"] += 1; continue
        law = h.covers(i); m = d["main"]["eligible"][q]; hidden = tag(h, i)
        for n in TREES[1:]:
            e = d[n]["eligible"][q]; c = GROUPS[0] if law == m == e else GROUPS[1] if law == e else GROUPS[2] if law == m else GROUPS[3]
            count[n]["ALL"][c] += 1; count[n][h.shape][c] += 1; more[n, "lost"] += m and not e
            if n == "new": outside[hidden, c] += 1; more["settled", d["new"]["settled"][q]] += 1
            if c == GROUPS[2]: lose[n].append((h, i, q, hidden))
    print("homes", len({id(h) for h, _ in ppl}), "people", len(ppl), dict(more))
    for n in count:
        for k, v in count[n].items(): print("COUNT", n, "|", k, "|", {c: v[c] for c in GROUPS})
    print("BY TAG", dict(outside))
    for n in ("new", "trial", "before"):
        if n not in lose: continue
        print("LOSERS", n, len(lose[n]), dict(collections.Counter((h.shape, x) for h, _, _, x in lose[n])))
        for h, i, q, x in sorted(lose[n], key=lambda z: z[3])[:140 if n == "new" else 6]: print("LOSER", n, f"p{i} hidden {x} size {d['new']['size'][q]} income {d['new']['income'][q]} {d['new']['category'][q]} law {sorted(h.household(i)[0])} {h.income(i)[1] / 100:.2f} must {[j for j in range(len(h.p)) if h.must(j)]}", h.show())


def main():
    core = next(p for p in sys.path if "/runtime/core-" in p); word = lambda n: (F / n).read_text().split()[0]; os.makedirs(TMP, exist_ok=True); trees = {n: f"/w/own-{n}" for n in TREES}
    for n, tree in trees.items():
        git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip(); subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
            time.sleep(20)
        git("checkout", "-q", "FETCH_HEAD")
        if n != "main":
            git("apply", "--index", str(F / f"{n}.patch")); have = git("write-tree"); print(n, "tree", have, "is the commit's tree:", have == word(f"{n}-tree.txt"), flush=True)
            if have != word(f"{n}-tree.txt"): sys.exit("another tree")
    print("base", word("base"), "new", word("head"), "core", core.split("core-")[1], flush=True)
    run = lambda tree, code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = {[core, tree, str(HERE)]!r}\nos.environ['OWNSIZE'] = {f'{SIZE},{SEED}'!r}\nos.environ['TREENAMES'] = {','.join(TREES)!r}\nos.chdir({tree!r})\n" + code]).returncode
    for size in (20, SIZE):
        for n, tree in trees.items():
            if run(tree, f"import own_run as c\nc.model({n!r}, {size})"): sys.exit(f"{n} failed")
        if run(trees["new"], f"import own_run as c\nc.compare({size})"): sys.exit("compare failed")
    print("SUMMARY: count done", flush=True)
    t = "policyengine_us/tests/policy/baseline/gov/hhs/medicaid/income/medicaid_household_is_settled.yaml"; shutil.copy(f"{trees['new']}/{t}", f"{trees['before']}/{t}"); print("##### the new test file on the commit before", flush=True)
    run(trees["before"], f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({trees['before']!r}, {t!r})], {{'verbose': False}}))")


if __name__ == "__main__": main()
