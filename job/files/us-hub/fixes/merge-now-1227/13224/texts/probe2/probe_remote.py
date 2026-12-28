"""On a GitHub runner: work out the homes of homes.py at a main commit and at a local commit whose tree is proven, and print both."""
import json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")


def run(name):
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['homes', '/tmp/{name}.json']\nrunpy.run_path({str(F / 'homes.py')!r}, run_name='__main__')"
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code])
    if done.returncode:
        sys.exit(f"the homes didn't run at {name}")
    return json.load(open(f"/tmp/{name}.json"))


print("main at", word("base"), flush=True)
main = run("main")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
print("now at", word("head"), flush=True)
now = run("now")
bad = 0
print("home | April main (size) | April now (size) | year main | year now")
for key in main:
    a, b = main[key], now[key]
    if len(a) == 1 and len(b) > 1 and "fl_tca_is_in_filing_unit" in a[0]:
        print(f"{key} | main has no such entry | {b[0]} ({b[1]}) | | {b[2]:g}")
        continue
    if len(a) == 1 or len(b) == 1:
        bad += 1
        print("ERROR", key, a, b)
        continue
    print(f"{key} | {a[0]} ({a[1]}) | {b[0]} ({b[1]}) | {a[2]:g} | {b[2]:g}")
print("SUMMARY:", len(main), "homes,", bad, "errors")
sys.exit(1 if bad else 0)
