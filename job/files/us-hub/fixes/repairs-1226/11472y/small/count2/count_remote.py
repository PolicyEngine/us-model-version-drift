"""On a GitHub runner: made-up homes on main, on the last commit and on the new commit, compared to the grant by law. Only counts and at most 200 homes come back.
COUNTDIR holds main and before (commits on GitHub), last.patch and new.patch (before -> each of the two, code only)."""
import collections, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); D = pathlib.Path(os.environ["COUNTDIR"]); S = pathlib.Path("/w/us-hub/scripts/count")
sys.path[:0] = [str(D), str(S)]; OUT = pathlib.Path("/w/count-made"); OUT.mkdir(exist_ok=True); trees = {}
for name, at in (("main", "main"), ("last", "before"), ("new", "before")):
    trees[name] = where = f"/w/count-tree-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", (D / at).read_text().split()[0]]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
for n in ("last", "new"): subprocess.run(["git", "-C", trees[n], "apply", str(D / f"{n}.patch")], check=True)
running = {}
for name, tree in trees.items():
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r},{str(D)!r},{str(S)!r}]; sys.argv=['child',{tree!r},{str(OUT / (name + '.json'))!r},{'no' if name == 'main' else 'yes'!r}]; runpy.run_path({str(D / 'count_child.py')!r}, run_name='__main__')"
    running[name] = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)
codes = {n: p.wait() for n, p in running.items()}
for n, c in codes.items(): print(n, "code", c, (OUT / f"{n}.log").read_text()[-1800:] if c else "")
if any(codes.values()): sys.exit(1)
law = (S / "law_ms.py").read_text()  # two rules that the shared copy leaves out
for old, new in (("any(self.minor(k) for k in self.kids_of(x))", "any(self.minor(k) and self.deprived(k) for k in self.kids_of(x))"),  # page 264: her needs aren't in another budget
                 ("            best = self.case(parents, kids, deemed, savings, label=\"parents\")", """            for k in kids:  # page 473: the father of a minor mother's child who isn't deprived
                for y in self.kids_of(k):
                    for x in self.parents(y):
                        if x != k and x not in parents and x not in kids and not self.deprived(y): deemed += self.deem([x], [y])
            best = self.case(parents, kids, deemed, savings, label="parents")"""),
                 ("main = max(two, key=lambda x: money(self.get(x, \"wages\")))", "main = max(two, key=lambda x: money(self.p[x].get(\"before\", self.get(x, \"wages\"))))")):  # page 228: the 24 months before
    assert law.count(old) == 1, old; law = law.replace(old, new)
(OUT / "law").mkdir(exist_ok=True); (OUT / "law/law_ms.py").write_text(law); sys.path.insert(0, str(OUT / "law"))
from law_ms import by_law, Home
from sweep_homes_ms import true_home
from made_homes import everything
text = (S / "tally_sweep_ms.py").read_text().split("rows = []")[0]; space = {"__file__": str(S / "tally_sweep_ms.py")}
exec("\n".join(x for x in text.splitlines() if not x.startswith("D = pathlib")), space); kinds = space["kinds"]
homes = everything(); got = {n: json.load(open(OUT / f"{n}.json")) for n in trees}
WAYS = ("both", "only now", "only main", "nearer", "further", "neither, the same")
def way(a, c, l): x, y = abs(a - l) < .5, abs(c - l) < .5; return "both" if x and y else "only main" if x else "only now" if y else "further" if abs(c - l) > abs(a - l) + .5 else "nearer" if abs(c - l) < abs(a - l) - .5 else "neither, the same"
def hours_of(h):
    """Which of two able parents of a child here work 100 hours a month or more."""
    p = {q["id"]: q for q in h["people"]}
    for q in h["people"]:
        up = [p[x] for x in q.get("parents") or [] if x in p]
        if q["age"] < 18 and len(up) == 2 and not any(u.get("ssi") or u.get("incapacitated") for u in up): return ("both under 100 hours", "one parent 100 hours or more", "both 100 hours or more")[sum((u.get("hours") or 0) >= 100 for u in up)]
    return "not two able parents"
now = lambda h: dict(h, people=[{k: v for k, v in q.items() if k != "before"} for q in h["people"]])
T = {r: collections.defaultdict(collections.Counter) for r in ("history", "as now")}; worst = {r: collections.Counter() for r in T}; stays = {r: collections.Counter() for r in T}
three = {r: collections.defaultdict(collections.Counter) for r in T}; losers = {r: [] for r in T}; lost = []; differ = collections.Counter(); before = {r: collections.Counter() for r in T}
for i, h in enumerate(homes):
    m, b, n = (got[k][i] for k in ("main", "last", "new")); ssi = m["ssi"] and [[x[0]] * 9 + [x[1]] * 3 for x in m["ssi"]]; full = true_home(h, ssi); H = hours_of(h); set_ = h["set"]
    for r, t in (("history", full), ("as now", now(full))):
        for k, month in enumerate((1, 10)):
            l = by_law(t, (2026, month))[0]; a, e, c = m["g"][k], b["g"][k], n["g"][k]; w = way(a, c, l); entered = "hours entered" if h["entered"].get("hours") else "no hours entered"
            group = (set_, "January" if month == 1 else "October", h["kind"] if set_ in ("mine", "more") else "all", "" if set_ in ("sweep", "focus") else H, "" if set_ in ("sweep", "focus") else entered)
            T[r][group][w] += 1; T[r][group]["open"] += n["open"][k]; T[r][group]["move"] += abs(a - c) > .5
            if n["open"][k]: stays[r][group] = max(stays[r][group], round(12 * abs(c - l)))
            if month == 1:
                x3 = tuple("right" if abs(v - l) < .5 else "wrong" for v in (a, e, c)); three[r][(set_, H if set_ not in ("sweep", "focus") else "")][x3 + (("closer than the last commit" if abs(c - l) < abs(e - l) - .5 else "further than the last commit" if abs(c - l) > abs(e - l) + .5 else "the same as the last commit"),)] += 1
                if abs(a - e) > .5: before[r][(set_, H if set_ not in ("sweep", "focus") else "", "moves with the new commit" if abs(a - c) > .5 else "stays with the new commit", way(a, e, l))] += 1
                if r == "history" and abs(c - e) > .5: differ[(set_, H)] += 1
                if x3 == ("wrong", "right", "wrong") and r == "history": lost.append((round(12 * abs(c - l)), h["kind"] if set_ in ("mine", "more") else set_))
            if w in ("further", "only main"):
                worst[r][group] = max(worst[r][group], round(12 * (abs(c - l) - abs(a - l))))
                if month == 1: losers[r].append((w, round(12 * (abs(c - l) - abs(a - l))), group, sorted(kinds(h, t, month)), dict(main=a, last=e, now=c, law=l, open=n["open"][k]), {x: h["entered"][x] for x in ("ids", "support", "related", "step", "own", "cut") if x in h["entered"]} | dict(hours=h["entered"].get("hours"), absent=h["entered"].get("absent")), [{x: y for x, y in q.items() if y not in (None, False, [], 0) and x != "history"} for q in h["people"]]))
for r, name in (("history", "the main earner by the pay of the 24 months before"), ("as now", "the main earner by the pay of now")):
    print(f"##### {r} = {name}: both | only now | only main | nearer | further | neither, the same | open | move | most a year further | most a year that stays open")
    for g in sorted(T[r]): c = T[r][g]; print(r, "/", " / ".join(x for x in g if x), "|", sum(c[x] for x in WAYS), ":", *(c[x] for x in (*WAYS, "open", "move")), "| $%d | $%d" % (worst[r][g], stays[r][g]))
    print(f"##### {r}, January: main, last commit, new commit"); [print(r, k, *x, v) for k in sorted(three[r]) for x, v in sorted(three[r][k].items())]
    print(f"##### {r}: why further, January (kinds of the older gaps)"); K = collections.Counter((x[0], x[2][0], x[2][2], x[2][3], x[2][4], "; ".join(x[3])) for x in losers[r]); [print(v, k) for k, v in K.most_common(50)]
for r in T: print(f"##### {r}: grants that the last commit moved, January, main against the last commit"); [print(r, *k, v) for k, v in sorted(before[r].items())]
print("##### grants that differ from the last commit, January", sum(differ.values())); [print(k, v) for k, v in sorted(differ.items())]
print("##### right only at the last commit, main wrong, now wrong:", len(lost), "most a year", max(lost, default=0)); K = collections.Counter(x[1] for x in lost); [print(v, k) for k, v in K.most_common()]
seen = collections.Counter(); shown = 0; print("##### homes, at most 200")
for r in T:
    for x in sorted(losers[r], key=lambda x: -x[1]):
        key = (r, x[0], x[2]); seen[key] += 1
        if x[2][0] not in ("sweep", "sweep with hours") and seen[key] <= 6 and shown < 200: shown += 1; print(json.dumps((r, *x)))
print("COUNT DONE", len(homes), "homes, core", CORE.split("core-")[1])
