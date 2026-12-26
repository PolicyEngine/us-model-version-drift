"""On a GitHub runner: the same made-up homes on main and on main with a local change. Environment: COUNTDIR (holds base and change.patch), COUNT."""
import gzip, importlib, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from sweep_homes_wa import draw, draw_search

D, COUNT = pathlib.Path(os.environ["COUNTDIR"]), int(os.environ.get("COUNT", "12000")); SEARCH = int(os.environ.get("SEARCH", "48000"))
OUT = pathlib.Path("out/count-sweep-wa").resolve(); OUT.mkdir(parents=True, exist_ok=True); base = (D / "base").read_text().split()[0]; trees = {}
for name in ("main", "repair"):
    trees[name] = where = f"/w/count-wa-{name}"; git = ["git", "-C", where]
    subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode:
            break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
subprocess.run(["git", "-C", trees["repair"], "apply", str(D / "change.patch")], check=True)
anchors = importlib.import_module("anchors_wa").homes()
homes = [h for h, _ in anchors] + draw(COUNT) + draw_search(SEARCH)
(OUT / "homes.json").write_text(json.dumps(homes, separators=(",", ":")))
running = {}
for name, tree in trees.items():
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'sweep_child_wa.py')!r}, run_name='__main__')"
    running[name] = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)
codes = {name: p.wait() for name, p in running.items()}
for name in codes:
    print(name, "code", codes[name], (OUT / f"{name}.log").read_text()[-1500:] if codes[name] else "")
if any(codes.values()):
    sys.exit(1)
got = {name: json.load(open(OUT / f"{name}.json")) for name in trees}; missed = 0
for i, (h, amounts) in enumerate(anchors):
    for month, before, after in amounts:
        have = tuple(round(sum(got[v][i][g][month - 1] for g in ("tanf", "sfa", "rca")), 2) for v in ("main", "repair"))
        if have[1] != after or before is not None and abs(have[0] - before) > .006:  # None: the text gives no amount for main
            missed += 1; print("NOT AS DESCRIBED", h["n"], "month", month, "have", have, "text", (before, after))
cut = len(homes) - SEARCH; moved = [i for i in range(cut, len(homes)) if any(abs(a - b) >= .995 for a, b in zip(got["main"][i]["tanf"], got["repair"][i]["tanf"]))]
for name, rows in dict(homes=homes, **got).items():  # small files to send back; of the search only the homes that move by $1 or more
    for tail, part in (("", rows[:cut]), ("search-", [rows[i] for i in moved])):
        (OUT / f"{tail}{name}.json.gz").write_bytes(gzip.compress(json.dumps(part, separators=(",", ":")).encode(), 9, mtime=0))
    (OUT / f"{name}.json").unlink()
print(len(anchors), "families of the description,", missed, "amounts differ;", cut - len(anchors), "made-up homes; search:", SEARCH, "more,", len(moved), "of them move by $1 or more; base", base, "core", CORE.split("core-")[1])
