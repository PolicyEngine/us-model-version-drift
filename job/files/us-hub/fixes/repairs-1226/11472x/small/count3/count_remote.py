"""On a GitHub runner: made-up homes on main, on the commit before and on the new commit, compared to the grant by law. Only counts and at most 200 homes come back.
COUNTDIR holds main and before (commits on GitHub) and change.patch (before -> new, code only)."""
import collections, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); D = pathlib.Path(os.environ["COUNTDIR"]); S = pathlib.Path("/w/us-hub/scripts/count")
sys.path[:0] = [str(D), str(S)]; OUT = pathlib.Path("/w/count-made"); OUT.mkdir(exist_ok=True); trees = {}
for name, at in (("main", "main"), ("before", "before"), ("new", "before")):
    trees[name] = where = f"/w/count-tree-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", (D / at).read_text().split()[0]]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
subprocess.run(["git", "-C", trees["new"], "apply", str(D / "change.patch")], check=True)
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
            best = self.case(parents, kids, deemed, savings, label="parents")""")):
    assert law.count(old) == 1, old; law = law.replace(old, new)
(OUT / "law").mkdir(exist_ok=True); (OUT / "law/law_ms.py").write_text(law); sys.path.insert(0, str(OUT / "law"))
from law_ms import by_law, Home
print("only my own families:", os.environ.get("ONLY"))
from sweep_homes_ms import true_home
from made_homes import everything
text = (S / "tally_sweep_ms.py").read_text().split("rows = []")[0]; space = {"__file__": str(S / "tally_sweep_ms.py")}
exec("\n".join(x for x in text.splitlines() if not x.startswith("D = pathlib")), space); kinds = space["kinds"]
homes = everything(); got = {n: json.load(open(OUT / f"{n}.json")) for n in trees}; T = collections.defaultdict(collections.Counter); worst = {}; losers = []; since = collections.Counter(); gone = []
def way(a, c, l): x, y = abs(a - l) < .5, abs(c - l) < .5; return "both" if x and y else "only main" if x else "only now" if y else "further" if abs(c - l) > abs(a - l) + .5 else "nearer" if abs(c - l) < abs(a - l) - .5 else "neither, the same"
def hours_of(h):
    """The hours of the main earner of two able parents of a child here."""
    p = {q["id"]: q for q in h["people"]}
    for q in h["people"]:
        up = [p[x] for x in q.get("parents") or [] if x in p]
        if q["age"] < 18 and len(up) == 2 and not any(u.get("ssi") or u.get("incapacitated") for u in up): return max(up, key=lambda u: u.get("wages") or 0).get("hours") or 0
    return None
for i, h in enumerate(homes):
    m, b, n = (got[k][i] for k in ("main", "before", "new")); ssi = m["ssi"] and [[x[0]] * 9 + [x[1]] * 3 for x in m["ssi"]]; t = true_home(h, ssi); H = hours_of(h); S_ = h["set"]
    for k, month in enumerate((1, 10)):
        l = by_law(t, (2026, month))[0]; a, c, e = m["g"][k], n["g"][k], b["g"][k]; w = way(a, c, l); group = (S_, "January" if month == 1 else "October", h["kind"] if S_ == "mine" else "all", "" if S_ != "mine" else ("two able parents, 100 hours or more, " if H is not None and H >= 100 else "under 100 hours or not both able, ") + ("hours entered" if h["entered"]["hours"] else "no hours entered"))
        T[group][w] += 1; T[group]["open"] += n["open"][k]; T[group]["move"] += abs(a - c) > .5
        if abs(c - e) > .5: since[(S_, "January" if month == 1 else "October", way(e, c, l) + " than the commit before")] += 1
        if S_ in ("sweep", "focus") and abs(c - e) > .5: gone.append(i)
        if w in ("further", "only main"):
            d = 12 * (abs(c - l) - abs(a - l)); worst[group] = max(worst.get(group, 0), d)
            if k == 0: losers.append((w, round(d), group, sorted(kinds(h, t, month)), dict(main=a, before=e, now=c, law=l, open=n["open"][k]), {x: h["entered"][x] for x in ("ids", "support", "related", "step", "own") if x in h["entered"]} | dict(hours=h["entered"].get("hours"), absent=h["entered"].get("absent")), [{x: y for x, y in q.items() if y not in (None, False, [], 0) and x != "history"} for q in h["people"]]))
print("##### counts: both | only now | only main | nearer | further | neither, the same | open | move | most a year further")
for g in sorted(T): c = T[g]; print(" / ".join(x for x in g if x), "|", sum(c[x] for x in ("both", "only now", "only main", "nearer", "further", "neither, the same")), ":", *(c[x] for x in ("both", "only now", "only main", "nearer", "further", "neither, the same", "open", "move")), "| $%d" % worst.get(g, 0))
print("##### against the commit before"); [print(k, v) for k, v in sorted(since.items())]; print("sweep and focus homes that differ from the commit before:", len(set(gone)))
print("##### why further, January (kinds of the older gaps)"); K = collections.Counter((x[0], x[2][0], x[2][2], x[2][3], "; ".join(x[3])) for x in losers); [print(v, k) for k, v in K.most_common(60)]
print("##### homes, at most 200 of", len(losers)); seen = collections.Counter(); shown = 0
for x in sorted(losers, key=lambda x: -x[1]):
    key = (x[0], x[2]); seen[key] += 1
    if seen[key] <= 8 and shown < 200: shown += 1; print(json.dumps(x))
print("COUNT DONE", len(homes), "homes, core", CORE.split("core-")[1])
