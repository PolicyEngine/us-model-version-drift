"""On a GitHub runner, one calculation at a time: formula checks, tests on both cores, both counts and the single households, for the final commit. Prints counts and at most 200 people."""
import os, pathlib, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent; F = pathlib.Path(os.environ.get("PROBEDIR", HERE)); C3 = HERE.parents[2] / "13167c/small"; HUB = HERE.parents[4]
PATHS = [str(HERE), str(C3 / "count"), str(C3 / "check/count")]; TMP = "/w/tmp"; SECOND = os.environ.get("COREV2", "3.49.41"); word = lambda n: (F / n).read_text().split()[0]


def main():
    core = next(p for p in sys.path if "/runtime/core-" in p); os.makedirs(TMP, exist_ok=True); trees = {n: f"/w/d-{n}" for n in ("main", "new")}; bad = []; begun = time.time()
    for n, tree in trees.items():
        git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip(); subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
            time.sleep(20)
        git("checkout", "-q", "FETCH_HEAD")
        if n == "new":
            git("apply", "--index", str(F / "change.patch")); have = git("write-tree"); print(n, "tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
            if have != word("tree.txt"): sys.exit("another tree")
    print("base", word("base"), "new", word("head"), "core", core.split("core-")[1], flush=True)
    def run(tree, code, env): return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = {[core, tree, *PATHS]!r}\nos.environ.update({env!r})\nos.chdir({tree!r})\n" + code]).returncode
    def count(part, scale):
        names = ["main", "new"] + (["forced"] if part == "first" else []); env = dict(PART=part, SCALE=str(scale), NAMES=",".join(names), PROBEDIR=str(F)); print("##### count", part, "scale", scale, flush=True)
        for n, tree, code in [("draw", trees["main"], "import count_e as c, pickle\npickle.dump(c.homes(), open(c.TMP + '/homes.pkl', 'wb'))")] + [(n, trees.get(n, trees["new"]), f"import count_e as c\nc.model({n!r})") for n in names] + [("compare", trees["main"], "import count_e as c\nc.compare()")]:
            start = time.time()
            if run(tree, code, env): bad.append(f"count {part}: {n}"); print("FAILED", part, n, flush=True); return
            print(n, "done in", round(time.time() - start), "s", flush=True)
    def tests(c):
        subprocess.run(["rm", "-rf", "/w/change-tree"]); print("##### tests with", c.split("runtime/")[1], flush=True)
        r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy\nsys.path[:0] = [{c!r}]\nrunpy.run_path({str(HUB / 'scripts/gh_run/local_remote.py')!r}, run_name='__main__')"]).returncode
        print("##### tests with", c.split("runtime/")[1], "exit", r, flush=True); bad.extend(["tests " + c] if r else [])
    for part in ("first", "second"): count(part, 0.004)              # an error in the scripts shows after a few minutes
    if bad: sys.exit(1)
    for n, tree in trees.items():
        if run(tree, f"import hand_e as c\nc.model({n!r})", {}): bad.append("households " + n)
    print("SUMMARY: households", "FAILED" if bad else "done", flush=True)
    guard = f"{TMP}/core-guard"; lock = next(x for x in (pathlib.Path(trees["new"]) / "uv.lock").read_text().split("[[package]]") if 'name = "policyengine-core"' in x.split("source")[0]).split('version = "')[1].split('"')[0]
    subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", guard, f"policyengine-core=={lock}"], check=True)
    for words in (["check-formulas"], ["rules", "guard"]):
        code = f"""from importlib.metadata import entry_points
e = next(e for e in entry_points(group='console_scripts') if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{words!r}, '--base-ref', {word("base")!r}]
print('#####', *sys.argv, 'core', {lock!r}, flush=True); sys.exit(e.load()())"""
        r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{guard!r}, {trees['new']!r}]\nos.chdir({trees['new']!r})\n" + code]).returncode; print(words[0], "exit", r, flush=True); bad.extend([words[0]] if r else [])
    tests(core); count("second", 1); count("first", 1)
    other = f"/w/us-hub/runtime/core-{SECOND}"; subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", other, f"policyengine-core=={SECOND}"], check=True)
    tests(other); print("SUMMARY: all parts done in", round((time.time() - begun) / 60), "minutes, failed:", bad or "none", flush=True); sys.exit(1 if bad else 0)


if __name__ == "__main__": main()
