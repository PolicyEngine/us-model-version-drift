"""On a GitHub runner: each change at the commit before it and on main, one calculation at a time, then the comparison with the amounts worked out by hand."""
import collections, os, pathlib, subprocess, sys, time
import numpy as np
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(__file__).resolve().parent, "/w/gap-tree"
sys.path.insert(0, str(F))
import homes as H
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], capture_output=True, text=True)
subprocess.run(["git", "init", "-q", TREE], check=True)


def checkout(sha):
    if git("cat-file", "-e", sha + "^{commit}").returncode:
        for tried in range(4):
            if not git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha).returncode:
                break
            time.sleep(20)
    done = git("checkout", "-q", "-f", sha)
    have = git("rev-parse", "HEAD").stdout.strip()
    assert have == sha, (have, sha, done.stderr[-300:])


def run(script, *args, **env):
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = {[str(F / script), *map(str, args)]!r}\nrunpy.run_path(sys.argv[0], run_name='__main__')"
    t = time.time()
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], env={**os.environ, **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = done.stdout.splitlines()
    for x in lines if len(lines) < 60 else lines[:12] + ["..."] + lines[-45:]:
        print("   ", x[:400])
    print("  rc", done.returncode, round(time.time() - t), "s", flush=True)
    return done.returncode


def compare(pr, before, main):
    rows = list(H.entries(pr))
    limit = int(os.environ.get("LIMIT", "0"))
    if limit:
        rows = rows[::max(len(rows) // limit, 1)]
    law = np.array([f["law"] for f, _ in rows])
    b, m = np.load(before), np.load(main)
    known = ~np.isnan(b) & ~np.isnan(m)
    rb, rm = np.abs(b - law) <= 1, np.abs(m - law) <= 1
    print(f"##### {pr} {H.PR[pr][0]}: entries {len(rows)}, combinations with blanks and with defaults stored {known.size}, calculated {int(known.sum())}")
    for name, mask in (("right in both", rb & rm), ("right before, wrong now", rb & ~rm), ("right only now", ~rb & rm), ("wrong in both", ~rb & ~rm)):
        mask = mask & known
        print(f"  {name}: {int(mask.sum())} (blank {int(mask[0].sum())}, defaults stored {int(mask[1].sum())})")
    print(f"  the amount moved: {int((known & (np.abs(b - m) > 1)).sum())}; nearer {int((known & (np.abs(m - law) < np.abs(b - law) - 1)).sum())}, further {int((known & (np.abs(m - law) > np.abs(b - law) + 1)).sum())}")
    print(f"  defaults stored give another amount than blanks: before {int((known.all(0) & (np.abs(b[0] - b[1]) > 1)).sum())}, main {int((known.all(0) & (np.abs(m[0] - m[1]) > 1)).sum())}")
    by = collections.defaultdict(list)
    for i, (f, e) in enumerate(rows):
        by[f["label"]].append(i)
    print("  FAMILIES: law | right both, lost, gained, wrong both | different amounts on main, the most common ones")
    for label, idx in by.items():
        k = known[:, idx]
        n = [int((x[:, idx] & k).sum()) for x in (rb & rm, rb & ~rm, ~rb & rm, ~rb & ~rm)]
        common = collections.Counter(np.round(m[:, idx][k]).tolist()).most_common(4)
        print(f"   {law[idx[0]]:.0f} | {n} | {common} | {label}")
    groups = collections.defaultdict(list)
    for i, (f, e) in enumerate(rows):
        for d in (0, 1):
            if known[d, i] and rb[d, i] and not rm[d, i]:
                groups[f["label"], round(b[d, i], 2), round(m[d, i], 2), round(law[i], 2)].append((d, e))
    print(f"  LOST GROUPS: {len(groups)}")
    for (label, x, y, z), es in sorted(groups.items(), key=lambda g: -abs(g[0][2] - g[0][3]))[:26]:
        forms = collections.Counter((e["returns"], e["units"], e["counts"], e["ids"], e["roles"], e["related"], e["ssi"]) for _, e in es)
        print(f"   LOST {len(es)} | before {x} | now {y} | law {z} | {label}")
        merged = collections.defaultdict(list)
        for form in forms:
            merged[form[0], form[1], form[2], form[3]].append("/".join(form[4:]))
        for (r, u, c, i), rest in list(merged.items())[:9]:
            print(f"        {r}; units {u}; counts {c}; ids {i}; places/related/ssi: {', '.join(sorted(rest))}")
        if len(merged) > 9:
            print(f"        and {len(merged) - 9} more: returns {sorted({k[0] for k in merged})}, units {sorted({k[1] for k in merged})}, counts {sorted({k[2] for k in merged})}, ids {sorted({k[3] for k in merged})}")
    sys.stdout.flush()


if __name__ == "__main__":
    print("core", CORE.rsplit("-", 1)[-1], "main", H.MAIN, flush=True)
    start = time.time()
    for pr in [int(x) for x in os.environ.get("ONLY", "11529,11624,11609,13192,13248,13211").split(",")]:
        files = {}
        for which, sha in (("before", H.PR[pr][2]), ("main", H.MAIN)):
            checkout(sha)
            version = [x for x in (pathlib.Path(TREE) / "pyproject.toml").read_text().splitlines() if x.startswith("version")]
            print(f"== {pr} {which} {sha} {version}", flush=True)
            files[which] = f"/w/gap-{pr}-{which}.npy"
            run("worker.py", F, pr, files[which], TREE)
        try:
            compare(pr, files["before"], files["main"])
        except Exception as x:
            print("COMPARISON FAILED", pr, type(x).__name__, x, flush=True)
        print("minutes so far", round((time.time() - start) / 60, 1), flush=True)
