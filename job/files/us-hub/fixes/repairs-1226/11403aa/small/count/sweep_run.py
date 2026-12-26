"""On a GitHub runner: the same homes on main, on the pull request's commit and on a local change to it. Environment: COUNTDIR (holds base: a main commit,
head: a commit on GitHub, and, if wanted, change.patch, which goes on top of head), COUNT, COUNT_STATE."""
import importlib, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from sweep_homes import draw, draw_stepfamilies, settled, state_module

D, GRANT, COUNT = pathlib.Path(os.environ["COUNTDIR"]), state_module().GRANT, int(os.environ.get("COUNT", "12000"))
import tempfile
BACK = pathlib.Path("out/count-second-id").resolve(); BACK.mkdir(parents=True, exist_ok=True); OUT = pathlib.Path(tempfile.mkdtemp()); trees = {}
word = lambda n: (D / n).read_text().split()[0]
want = {"main": word("base"), "before": word("head"), **({"repair": word("head")} if (D / "change.patch").exists() else {})}
for name, sha in want.items():
    trees[name] = where = f"/w/count-{name}"; git = ["git", "-C", where]
    subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
if "repair" in trees:
    subprocess.run(["git", "-C", trees["repair"], "apply", "--index", str(D / "change.patch")], check=True)
    print("tree of the change", subprocess.run(["git", "-C", trees["repair"], "write-tree"], check=True, capture_output=True, text=True).stdout.strip())
anchors = importlib.import_module(f"anchors_{os.environ.get('COUNT_STATE', 'nd')}").homes()
homes = [h for h, _ in anchors] + (draw(COUNT) + draw_stepfamilies(COUNT // 4) + settled(draw(COUNT // 4)) if COUNT else [])
from sweep_homes import Draw
import fuzz_new, kinds_new
for key in kinds_new.SENT if COUNT else ():  # the kinds that the 12,000 don't hold
    d = Draw(777); homes += [{**kinds_new.KINDS[key][1](d), "n": f"k{key}-{i}", "kind": key} for i in range(kinds_new.SIZE)]
d = Draw(55); homes += [{**fuzz_new.one(d), "n": f"f{i}", "kind": "random home, every id"} for i in range(COUNT // 2)]
import open_homes
if COUNT: homes += open_homes.homes()
(OUT / "homes.json").write_text(json.dumps(homes))
running = {}
for name, tree in trees.items():
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r},{GRANT!r}]; runpy.run_path({str(HERE / 'sweep_child.py')!r}, run_name='__main__')"
    running[name] = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)
codes = {name: p.wait() for name, p in running.items()}
for name in codes:
    print(name, want[name], "code", codes[name], (OUT / f"{name}.log").read_text()[-1500:] if codes[name] else "")
if any(codes.values()):
    sys.exit(1)
got = {name: json.load(open(OUT / f"{name}.json")) for name in trees}; missed = 0
for i, (h, amounts) in enumerate(anchors):
    for month, expected in amounts:
        have = {name: got[name][i]["months"][month - 1] for name in got}
        wrong = {k: (have[k], v) for k, v in expected.items() if k in have and have[k] != v}
        if wrong:
            missed += 1; print("NOT AS DESCRIBED", h["n"], "month", month, "have, text", wrong)
print(len(anchors), "families of the texts,", missed, "amounts differ;", len(homes) - len(anchors), "made-up homes; core", CORE.split("core-")[1])
sys.exit(subprocess.run([sys.executable, "-I", "-B", str(HERE / "tally.py"), str(OUT), str(BACK)]).returncode)
