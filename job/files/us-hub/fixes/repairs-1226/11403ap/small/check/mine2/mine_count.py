"""On a GitHub runner, one calculation at a time: my homes on main, at the commit before, at the new one and with a trial repair. MINEDIR: main, live, last.patch, now.patch, trial.patch."""
import collections, json, os, pathlib, subprocess, sys, tempfile, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from mine_homes import groups, hand, law
D = pathlib.Path(os.environ["MINEDIR"]); word = lambda n: (D / n).read_text().split()[0]; TREES = ["main", "last", "now", "trial"]
if __name__ == "__main__":
    OUT = pathlib.Path(tempfile.mkdtemp()); H, G = hand(), {}; got = {}
    (OUT / "sets.json").write_text(json.dumps({**H, **{k: [e for _, e in v] for k, v in G.items()}}))
    for name in TREES:
        where = f"/w/mine2-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True); sha = word("main" if name == "main" else "live")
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
