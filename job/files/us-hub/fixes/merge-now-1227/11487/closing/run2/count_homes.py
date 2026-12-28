"""On a GitHub runner: the Connecticut supplement of the made-up homes on main, before the repairs and now, against the lawful amount."""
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
law = {h["id"]: homes_draw.lawful(h) / 100 for h in homes}
drawn = [h for h in homes if "name" not in h]
moved = [h for h in homes if abs(grants["now"][f"0|{h['id']}"] - grants["now"][f"1|{h['id']}"]) > 0.02]
print("defaults stored for the year: amounts that differ from blank entries:", len(moved), "of", len(homes))


def label(h):
    kind = h["kind"]
    if kind.endswith("relative"):
        kind += ": " + next(r for r in ("grown", "sibling") if r in h["people"])
    if kind.endswith("roommate"):
        kind += ", entry" if h["entry"] else ", no entry"
    return kind + (" | own" if h["own"] else " | rent")


for old, new in (("main", "before"), ("main", "now"), ("before", "now")):
    table = collections.defaultdict(lambda: [0, 0, 0, 0.0, 0.0, 0.0, 0])
    for h in drawn:
        x, y, z = grants[old][f"0|{h['id']}"], grants[new][f"0|{h['id']}"], law[h["id"]]
        a, b = abs(x - z), abs(y - z)
        for row in (table[label(h)], table["ALL"]):
            row[0] += 1
            if b < a - 0.5:
                row[1] += 1; row[3] += a - b
            elif b > a + 0.5:
                row[2] += 1; row[4] += b - a
            row[5] = max(row[5], abs(y - x))
            row[6] += b <= 0.5
    print(f"--- {old} -> {new}, 2026: homes, nearer, further, $ nearer, $ further, largest step, lawful in {new}")
    for name in sorted(table):
        r = table[name]
        print(f"{name:45s} {r[0]:5d} {r[1]:5d} {r[2]:5d} {r[3]:12,.0f} {r[4]:12,.0f} {r[5]:8,.0f} {r[6]:5d}")
print("lawful on main:", sum(abs(grants["main"][f"0|{h['id']}"] - law[h["id"]]) <= 0.5 for h in drawn), "of", len(drawn))
short = lambda h: json.dumps({"own": h["own"], "mortgage": h["mortgage"], "joint": h["joint"], "people": h["people"]}).replace('"', "")
print("--- further than main (at most 200)")
rows = [h for h in drawn if abs(grants["now"][f"0|{h['id']}"] - law[h["id"]]) > abs(grants["main"][f"0|{h['id']}"] - law[h["id"]]) + 0.5]
for h in rows[:200]:
    print(label(h), "| main", grants["main"][f"0|{h['id']}"], "before", grants["before"][f"0|{h['id']}"], "now", grants["now"][f"0|{h['id']}"], "law", round(law[h["id"]], 2), short(h))
print("--- not lawful now, by kind, with three examples each")
kinds = collections.defaultdict(list)
for h in drawn:
    if abs(grants["now"][f"0|{h['id']}"] - law[h["id"]]) > 0.5:
        kinds[label(h)].append(h)
for name in sorted(kinds):
    print(name, len(kinds[name]))
    for h in kinds[name][:3]:
        print("     main", grants["main"][f"0|{h['id']}"], "before", grants["before"][f"0|{h['id']}"], "now", grants["now"][f"0|{h['id']}"], "law", round(law[h["id"]], 2), short(h))
print("--- named homes: main, before, now, law")
for h in homes:
    if "name" in h:
        print(f"{h['name']:75s}", *(grants[t][f"0|{h['id']}"] for t in ("main", "before", "now")), round(law[h["id"]], 2))
print("SUMMARY: count done")
