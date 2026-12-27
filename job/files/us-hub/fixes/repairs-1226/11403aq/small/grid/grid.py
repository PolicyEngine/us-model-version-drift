"""On a GitHub runner: every pattern of parent ids for one or two children beside two adults, with every family that fits them, on main, at the new commit and with the trial repair."""
import collections, itertools, json, os, pathlib, subprocess, sys, tempfile, time
CORE = next(p for p in sys.path if "/runtime/core-" in p) if __name__ == "__main__" else ""; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from mine_homes import AWAY, AWAY2, S, home, left, p, share
D = pathlib.Path(os.environ.get("MINEDIR", ".")); word = lambda n: (D / n).read_text().split()[0]; TREES = ["main", "last", "now"]
SHOWN = {"both": ((1, 2), "c"), "hers alone": ((1, 0), "ca"), "his alone": ((2, 0), "cb"), "hers+away": ((1, AWAY), "a"), "his+away": ((2, AWAY), "b"), "none": ((0, 0), "cab"), "away+away": ((AWAY, AWAY2), "g"), "away alone": ((AWAY, 0), "abg")}
WAGES = [(0, 0, 0), (0, 700, 0), (0, 1000, 0), (0, 1500, 0), (0, 2000, 0), (0, 2600, 0), (800, 0, 0), (1500, 0, 0), (800, 1000, 0), (1500, 600, 0), (800, 0, 218), (800, 1000, 218), (0, 1200, 218)]


def grant(need, test, comes_off=0):
    if test >= need: return 0
    a = int(need - max(test - comes_off, 0) + 1e-6); return a if a >= 10 else 0


def law(truth, wed, a, b, pays, m):
    """truth: one letter a child: a or b (that adult's with somebody elsewhere), c (both adults'), g (a relative's child, whose parents live elsewhere). She (a) pays the support."""
    n = collections.Counter(truth); ia, ib = left(a) * share(m), left(b) * share(m); off = pays
    if not n["a"] + n["b"] + n["g"]: return 0
    if wed:
        if n["a"] and n["b"]: return grant(S[2][n["a"] + n["b"] + n["g"]], ia + ib, off)
        if n["a"]: return grant(S[1][n["a"] + n["g"]], ia + max(left(b) - S[1][n["c"]], 0), off)
        if n["b"]: return grant(S[1][n["b"] + n["g"]], ib + max(left(a) - S[1][n["c"]] - pays, 0))
        return S[0][n["g"]]
    return (grant(S[1][n["a"]], ia, off) if n["a"] else 0) + (grant(S[1][n["b"]], ib) if n["b"] else 0)


def homes():
    out = []
    for wed in (True, False):
        names = [x for x in SHOWN if wed or "away" != x[:4]]
        for pattern in [(x,) for x in names] + list(itertools.combinations_with_replacement(names, 2)):
            for a, b, pays in WAGES:
                old = any(x.startswith("away") for x in pattern); ages = (50, 52) if old else (32, 34)
                people = [p(1, ages[0], wages=a, pays=pays), p(2, ages[1], wages=b)] + [p(3 + j, (8, 4)[j], SHOWN[x][0], dep=True) for j, x in enumerate(pattern)]
                kids = list(range(2, len(people))); e = home(people) if wed else home(people, returns=[[0, *kids], [1]], wed=())
                out.append((wed, pattern, (a, b, pays), e))
    return out


if __name__ == "__main__":
    OUT = pathlib.Path(tempfile.mkdtemp()); H = homes(); got = {}; (OUT / "sets.json").write_text(json.dumps({"grid": [h[3] for h in H]})); print("homes", len(H), flush=True)
    for name in TREES:
        where = f"/w/grid-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True); sha = word("main" if name == "main" else "live")
        for tried in range(3):
            if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
        if name != "main":
            subprocess.run([*git, "apply", "--index", str(D / f"{name}.patch")], check=True); print(name, "tree", subprocess.run([*git, "write-tree"], check=True, capture_output=True, text=True).stdout.strip(), "wanted", word(f"{name}.tree"), flush=True)
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{where!r}]; sys.argv=['child',{where!r},{str(OUT / 'sets.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'mine_child.py')!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, "code", done.returncode, done.stderr[-2500:] if done.returncode else "", flush=True)
        if done.returncode: sys.exit(1)
        got[name] = json.loads((OUT / f"{name}.json").read_text())["grid"]
    whole = collections.defaultdict(collections.Counter); most = collections.Counter()
    print("== the year 2026: adults | ids | who the children are | tree {counts of", len(WAGES), "incomes}, largest further, an example: wages a, wages b, she pays, April and year on main, now, by law")
    for i in range(0, len(H), len(WAGES)):
        wed, pattern = H[i][:2]
        for truth in sorted(set(itertools.product(*(SHOWN[x][1] for x in pattern)))):
            if not wed and "g" in truth: continue
            for t in ("last", "now"):
                c, worst = collections.Counter(), (0,)
                for j in range(i, i + len(WAGES)):
                    a, b, pays = H[j][2]; l = [law(truth, wed, a, b, pays, m) for m in range(1, 13)]; x, y = got["main"][j], got[t][j]
                    gx, gy = abs(sum(x) - sum(l)), abs(sum(y) - sum(l)); r = lambda w: max(abs(q - z) for q, z in zip(w, l)) < .5
                    c["both right" if r(x) and r(y) else "only now" if r(y) else "ONLY MAIN" if r(x) else "neither"] += 1; c["nearer"] += gy < gx - .5; c["further"] += gy > gx + .5; c["as main"] += x == y
                    if gy > gx + .5: worst = max(worst, (round(gy - gx), H[j][2], (x[3], y[3], l[3]), (round(sum(x)), round(sum(y)), round(sum(l)))))
                ids = [x for x in pattern]; few = "no child has an id" if set(ids) == {"none"} else "one child has none" if "none" in ids else "a child names one parent" if any("alone" in x for x in ids) else "every id"
                key = (t, "married" if wed else "partner", few); whole[key].update({**c, "readings": len(WAGES)}); most[key] = max(most[key], worst[0])
                if c["further"] or c["ONLY MAIN"]: print("  ", "married" if wed else "partner", "|", " & ".join(pattern), "|", "".join(truth), "|", t, {k: v for k, v in c.items() if v}, *(worst if worst[0] else ()))
    print("== all patterns together; a home counts once for each family that fits its ids")
    for key, c in sorted(whole.items()): print("  ", " | ".join(key), {k: v for k, v in c.items() if v}, "largest further", most[key])
