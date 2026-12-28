"""On a GitHub runner: the grant of the made-up homes on main, before the repair and now, against the lawful amount."""
import collections, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
sys.path.insert(0, str(F))
import homes_draw

word = lambda n: (F / n).read_text().split()[0]
ROOT = "/w/count-main"
run = lambda *a, **k: subprocess.run(a, check=True, capture_output=True, text=True, **k).stdout.strip()
run("git", "init", "-q", ROOT)
for tried in range(3):
    if not subprocess.run(["git", "-C", ROOT, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
run("git", "-C", ROOT, "checkout", "-q", "FETCH_HEAD")
trees = {"main": ROOT}
for name, patch, tree in (("before", "before.patch", "before.tree"), ("now", "change.patch", "tree.txt")):
    path = f"/w/count-{name}"
    run("git", "-C", ROOT, "worktree", "add", "-q", "--detach", path, "HEAD")
    run("git", "-C", path, "apply", "--index", str(F / patch))
    print(name, "is the commit's tree:", run("git", "-C", path, "write-tree") == word(tree), flush=True)
    trees[name] = path
grants = {}
for name, path in trees.items():
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {path!r}]\nos.chdir({path!r})\nsys.argv = ['calc_one.py', '/tmp/{name}.json', {str(F)!r}]\nrunpy.run_path({str(F / 'calc_one.py')!r}, run_name='__main__')"
    began = time.time()
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
    grants[name] = json.load(open(f"/tmp/{name}.json"))
    print(name, f"{time.time() - began:.0f} s", flush=True)
homes = homes_draw.all_homes()
false_moves = [k for k in grants["main"] if k.split("|")[1] == "0" and abs(grants["main"][k] - grants["now"][k]) > 0.005]
print("both entries stored as false: grants that differ from main:", len(false_moves), "of", sum(k.split("|")[1] == "0" for k in grants["main"]))


def label(home):
    owner = "" if "car" not in home else f", {home['owner']}'s car" + ("" if home["named"] else ", owner not named")
    return home["kind"] + owner


for year in (2026, 2022):
    print(f"##### {year}: 1,500 random homes that use the entry; steps in dollars a year")
    for old, new in (("main", "before"), ("main", "now"), ("before", "now")):
        table = collections.defaultdict(lambda: [0, 0, 0, 0.0, 0.0, 0.0, 0])
        for home in homes:
            if "name" in home:
                continue
            key, law = f"{year}|1|{home['id']}", homes_draw.lawful(home, year) * 12 / 100
            a, b = abs(grants[old][key] - law), abs(grants[new][key] - law)
            for row in (table[label(home)], table["ALL"]):
                row[0] += 1
                if b < a - 0.5:
                    row[1] += 1; row[3] += a - b
                elif b > a + 0.5:
                    row[2] += 1; row[4] += b - a
                row[5] = max(row[5], abs(grants[new][key] - grants[old][key]))
                row[6] += b <= 0.5
        print(f"--- {old} -> {new}: homes, nearer, further, $ nearer, $ further, largest step, lawful in {new}")
        for name in sorted(table):
            r = table[name]
            print(f"{name:45s} {r[0]:5d} {r[1]:5d} {r[2]:5d} {r[3]:12,.0f} {r[4]:12,.0f} {r[5]:8,.0f} {r[6]:5d}")
    print("--- homes that aren't lawful now (at most 60)")
    shown = 0
    for home in homes:
        key, law = f"{year}|1|{home['id']}", homes_draw.lawful(home, year) * 12 / 100
        if "name" not in home and abs(grants["now"][key] - law) > 0.5 and shown < 60:
            shown += 1
            print(label(home), "| main", grants["main"][key], "before", grants["before"][key], "now", grants["now"][key], "law", round(law, 2), json.dumps({k: v for k, v in home.items() if k not in ("kind",)}))
    print("--- named homes: main, before, now, law")
    for home in homes:
        if "name" in home:
            key = f"{year}|1|{home['id']}"
            print(f"{home['name']:85s}", grants["main"][key], grants["before"][key], grants["now"][key], homes_draw.lawful(home, year) * 12 / 100)
print("SUMMARY: count done")
