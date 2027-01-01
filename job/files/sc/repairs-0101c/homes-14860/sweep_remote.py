"""On a GitHub runner: Arkansas homes beside a home that enters one calculated variable, one variable at a time, at main and with one or two changes joined.
PROBEDIR holds base, sweep.json and for each change NAME: NAME.patch, NAME.tree. sweep.json: {"homes":[{id,year,law,situation}],"entries":[{"id","year","entity","name","value","whole"}],"sides":["live",...]}"""
import collections, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); W = pathlib.Path("/w/sweep"); W.mkdir(exist_ok=True)
WANT = "ar_income_tax"


def join(homes, extra=None, last=False):
    S = collections.defaultdict(dict); parts = [(h["id"], h["situation"]) for h in homes]
    if extra: parts = parts + [("X", extra)] if last else [("X", extra)] + parts
    for tag, s in parts:
        for p, v in s["people"].items(): S["people"][f"{tag}_{p}"] = v
        for k, units in s.items():
            if k == "people": continue
            for u, v in units.items(): S[k][f"{tag}_{u}"] = {a: ([f"{tag}_{m}" for m in b] if a == "members" else b) for a, b in v.items()}
    return dict(S), [t for t, _ in parts]


def child(tree, out):
    sys.path[:0] = [CORE, tree]
    from policyengine_us import Simulation
    D = json.loads((F / "sweep.json").read_text()); res = {}; t0 = time.time()
    def run(homes, year, extra=None, last=False):
        s, tags = join(homes, extra, last)
        try:
            sim = Simulation(situation=s); x = sim.calculate(WANT, year)
            return {t: float(x[i]) for i, t in enumerate(tags)}
        except Exception as e: return {t: f"STOP {type(e).__name__}: {str(e)[:150]}" for t in tags}
    for year in sorted({h["year"] for h in D["homes"]}):
        H = [h for h in D["homes"] if h["year"] == year]
        for h in H: res[f"{year}|alone|{h['id']}"] = run([h], year)[h["id"]]
        for e in D["entries"]:
            if e["year"] != year: continue
            for last in (False, True):
                r = run(H, year, e["situation"], last)
                for h in H: res[f"{year}|{e['id']}{' after' if last else ' before'}|{h['id']}"] = r[h["id"]]
        for h in D.get("own", []):
            if h["year"] == year: res[f"{year}|own|{h['id']}"] = run([h], year)[h["id"]]
        print(tree, year, round(time.time() - t0), "s", flush=True)
    json.dump(res, open(out, "w"))


if __name__ == "__main__":
    if os.environ.get("CHILD"): child(*os.environ["CHILD"].split("|")); sys.exit()
    git = lambda tree, *a: subprocess.run(["git", "-C", str(tree), *a], check=True, capture_output=True, text=True).stdout.strip()
    D = json.loads((F / "sweep.json").read_text()); data = {}; FC = []; base = (F / "base").read_text().split()[0]
    for side in ["main", *D["sides"]]:
        tree = W / side; tree.mkdir(exist_ok=True); git(tree, "init", "-q")
        if side == "main":
            for tried in range(3):
                if not subprocess.run(["git", "-C", str(tree), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
                time.sleep(20)
        else: git(tree, "fetch", "-q", "--update-shallow", str(W / "main"), "HEAD")
        git(tree, "checkout", "-q", "FETCH_HEAD")
        if side != "main":
            git(tree, "apply", "--index", str(F / f"{side}.patch")); have = git(tree, "write-tree"); want = (F / f"{side}.tree").read_text().split()[0]
            print(side, "tree", have, "as built here:", have == want, flush=True)
            if have != want: sys.exit("another tree")
            git(tree, "-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-q", "-m", side)
            r = subprocess.run([sys.executable, "-B", "-m", "policyengine_core.scripts.policyengine_command", "check-formulas", "--base-ref", "HEAD^1"], cwd=tree, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, str(tree)])})
            FC.append(("FORMULA CHECK", side, "rc", r.returncode, (r.stdout + r.stderr)[-1500:]))
    procs = {s: subprocess.Popen([sys.executable, "-B", str(pathlib.Path(__file__).resolve())], env={**os.environ, "CHILD": f"{W / s}|{W}/{s}.json", "PYTHONPATH": os.pathsep.join([CORE, str(W / s)])}) for s in ["main", *D["sides"]]}
    for s, p in procs.items():
        if p.wait(): sys.exit(f"{s} stopped")
        data[s] = json.load(open(W / f"{s}.json"))
    law = {(h["year"], h["id"]): h.get("law") for h in D["homes"] + D.get("own", [])}; out = []
    for k in data["main"]:
        y, e, i = k.split("|"); y = int(y); out.append([k, law[y, i], *[data[s][k] if isinstance(data[s][k], str) else round(data[s][k], 2) for s in data]])
    o = pathlib.Path(os.environ["OUT"]); o.parent.mkdir(parents=True, exist_ok=True); o.write_text(json.dumps(dict(sides=["main", *D["sides"]], rows=out), separators=(",", ":")))
    off = lambda v, l: 1e9 if isinstance(v, str) or v != v else abs(v - l)
    for j, s in enumerate(D["sides"]):
        worse = [r for r in out if r[1] is not None and off(r[3 + j], r[1]) > off(r[2], r[1]) + .5]; near = [r for r in out if r[1] is not None and off(r[3 + j], r[1]) < off(r[2], r[1]) - .5]
        print(f"\n##### {s}: {len(near)} nearer, {len(worse)} further than main of {len(out)}. Rows: place, law, main, {', '.join(D['sides'])}")
        for r in worse[:220]: print(r)
    print("\n##### alone and own"); [print(r) for r in out if r[0].split("|")[1] in ("alone", "own")]
    [print(*x) for x in FC]
    print("SWEEP DONE", len(out))
