"""On a GitHub runner: eleven families on three versions of the code (this commit, the same without its last step, the earlier commit), compared to the last digit."""
import json, os, pathlib, subprocess, sys, time

core = next(p for p in sys.path if "/runtime/core-" in p)
folder, W = pathlib.Path(os.environ["PROBEDIR"]), os.environ.get("TREEROOT", "/w")
SOURCE = os.environ.get("TREESOURCE", "https://github.com/PolicyEngine/policyengine-us")
word = lambda name: (folder / name).read_text().split()[0]


def git(where, *a):
    done = subprocess.run(["git", "-C", where, *a], capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"git {a[0]} failed: {done.stderr[-600:]}")
    return done.stdout.strip()


def tree(name, start, patches, wanted):
    """A folder with the files of a commit that is on GitHub plus these patches, proved by its tree."""
    where = f"{W}/{name}-tree"
    subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", where, "fetch", "-q", "--depth", "1", SOURCE, start]).returncode:
            break
        time.sleep(20)
    git(where, "checkout", "-q", "FETCH_HEAD")
    for patch in patches:
        git(where, "apply", "--index", str(folder / patch))
    print(name, "tree is right:", git(where, "write-tree") == word(wanted), flush=True)
    if git(where, "write-tree") != word(wanted):
        sys.exit("another tree")
    return where


trees = {
    "now": tree("now", word("base"), ["change.patch"], "tree.txt"),
    "joined": tree("joined", word("base"), ["change.patch", "joined.patch"], "joined.tree"),
    "before": tree("before", word("before.base"), ["before.patch"], "before.tree"),
}
print("now =", word("head"), flush=True)
amounts, bad = {}, 0
for label, where in trees.items():
    out = f"{W}/homes-{label}.json"
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import runpy, sys\nsys.path[:0] = [{core!r}, {where!r}]\nsys.argv = ['calc_homes.py', {out!r}, {str(folder)!r}]\nrunpy.run_path({str(folder / 'calc_homes.py')!r}, run_name='__main__')"])
    print(label, "rc", done.returncode, flush=True)
    bad += bool(done.returncode)
    amounts[label] = json.load(open(out)) if os.path.exists(out) else {}
for name, now in amounts["now"].items():
    print("HOME", name)
    for variable, values in now.items():
        numbers = [float(v) for v in values]
        shown = numbers[0] if len(set(numbers)) == 1 else numbers
        same = {label: amounts[label].get(name, {}).get(variable) == values for label in ("joined", "before")}
        print("   ", variable, shown, "| same as without the last step:", same["joined"], "| same as the earlier commit:", same["before"])
        if not same["before"]:
            print("        earlier commit:", amounts["before"].get(name, {}).get(variable))
        bad += not same["joined"]
        bad += not same["before"] and not name.startswith("11")
bad += any(len(a) != 11 for a in amounts.values())
print("homes calculated:", {k: len(v) for k, v in amounts.items()})
print("SUMMARY: homes", "all equal" if not bad else f"{bad} differ or failed", flush=True)
sys.exit(1 if bad else 0)
