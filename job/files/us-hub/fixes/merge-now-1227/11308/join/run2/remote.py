"""On a GitHub runner: the same homes on main, at the joined commit and at the draft's commit. Counts, differences and the named homes go into the log."""
import json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]
out = {}
for name in ("main", "joined", "draft"):
    tree = f"/w/tree-{name}"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("draft" if name == "draft" else "base")]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if name == "joined":
        git("apply", "--index", str(F / "change.patch"))
        assert git("write-tree") == word("tree.txt"), "another tree"
        print("the joined tree is the commit's tree: True")
    print("ran at", name, word({"main": "base", "joined": "head", "draft": "draft"}[name]), flush=True)
    subprocess.run([sys.executable, "-I", "-B", str(F / "homes.py"), tree, CORE, f"/w/{name}.json"], check=True)
    out[name] = json.load(open(f"/w/{name}.json"))


def moved(a, b):
    return {h: {k: (a[h][k], b[h][k]) for k in a[h] if abs(a[h][k] - b[h][k]) > 0.01} for h in a if any(abs(a[h][k] - b[h][k]) > 0.01 for k in a[h])}


print("homes", len(out["main"]), "in Pennsylvania", sum(" PA " in h for h in out["main"]))
same = moved(out["draft"], out["joined"])
print("DRAFT AND JOINED DIFFER:", len(same))
for h, d in list(same.items())[:40]:
    print("  ", h, d)
now = moved(out["main"], out["joined"])
print("MAIN AND JOINED DIFFER:", len(now), "of them outside Pennsylvania", sum(" PA " not in h for h in now))
for k in out["main"][next(iter(out["main"]))]:
    ups = [d[k][1] - d[k][0] for d in now.values() if k in d]
    print("  ", k, "up", sum(x > 0 for x in ups), "down", sum(x < 0 for x in ups), "sum", round(sum(ups), 2))
for h, r in out["joined"].items():
    if "drawn" not in h or (h in now and " PA " not in h):
        m = out["main"][h]
        print("  ", h, "| main", m["pa_tanf 1"], "joined", r["pa_tanf 1"], "eligible", r["pa_tanf_eligible 1"], "SNAP counts", m["snap_unearned_income 1"], r["snap_unearned_income 1"], "categorical", m["meets_snap_categorical_eligibility 1"], r["meets_snap_categorical_eligibility 1"], "snap", m["snap 1"], r["snap 1"])
print("SUMMARY: compared")
