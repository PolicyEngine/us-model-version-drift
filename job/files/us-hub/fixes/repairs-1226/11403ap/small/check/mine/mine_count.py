"""On a GitHub runner, one calculation at a time: my homes on main, at the commit before, at the new one and with a trial repair. MINEDIR: main, live, last.patch, now.patch, trial.patch."""
import collections, json, os, pathlib, subprocess, sys, tempfile, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from mine_homes import groups, hand, law
D = pathlib.Path(os.environ["MINEDIR"]); word = lambda n: (D / n).read_text().split()[0]; TREES = ["main", "last", "now", "trial"]
if __name__ == "__main__":
    OUT = pathlib.Path(tempfile.mkdtemp()); H, G = hand(), groups(); got = {}
    (OUT / "sets.json").write_text(json.dumps({**H, **{k: [e for _, e in v] for k, v in G.items()}}))
    for name in TREES:
        where = f"/w/mine-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True); sha = word("main" if name == "main" else "live")
        for tried in range(3):
            if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
        if name != "main":
            subprocess.run([*git, "apply", "--index", str(D / f"{name}.patch")], check=True)
            print(name, "tree", subprocess.run([*git, "write-tree"], check=True, capture_output=True, text=True).stdout.strip(), "wanted", word(f"{name}.tree"), flush=True)
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{where!r}]; sys.argv=['child',{where!r},{str(OUT / 'sets.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'mine_child.py')!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, sha[:10], "code", done.returncode, done.stderr[-2500:] if done.returncode else "", flush=True)
        if done.returncode: sys.exit(1)
        got[name] = json.loads((OUT / f"{name}.json").read_text())
    print("== by hand: January, March, April, August, November, year")
    for name in H:
        for i in range(len(H[name])):
            print("  ", name, "| home", i + 1)
            for t in TREES: v = got[t][name][i]; print("       ", f"{t:6}", v[0], v[2], v[3], v[7], v[10], round(sum(v), 2))
    print("== groups, the year 2026"); left = 40
    for kind, truths in (("Q1", ("hers", "his", "theirs")), ("Q2", ("theirs", "hers"))):
        for truth in truths:
            for t in TREES[1:]:
                c, worst, bad = collections.Counter(), {}, []
                for i, (h, e) in enumerate(G[kind]):
                    l = [law(kind, truth, h, m) for m in range(1, 13)]; a, v = got["main"][kind][i], got[t][kind][i]
                    x, y = abs(sum(a) - sum(l)), abs(sum(v) - sum(l)); r = lambda w: max(abs(q - z) for q, z in zip(w, l)) < .5
                    c["homes"] += 1; c["both" if r(a) and r(v) else "only now" if r(v) else "only main" if r(a) else "neither"] += 1; c["nearer"] += y < x - .5; c["further"] += y > x + .5
                    if y > x + .5: worst[h["n"] + h["k"]] = max(worst.get(h["n"] + h["k"], 0), round(y - x)); bad.append((round(y - x), h, "main", sum(a), a[3], "now", sum(v), v[3], "law", sum(l), l[3]))
                print("  ", kind, truth, t, dict(c), "largest further by children at home", worst)
                if t == "now":
                    for b in sorted(bad, key=lambda q: -q[0])[:4]: print("       ", *b)
