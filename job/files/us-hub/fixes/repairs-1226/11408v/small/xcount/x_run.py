"""On a GitHub runner: the same made-up homes on main and on main with the change."""
import gzip, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from x_homes import families, refugees, no_status
D = pathlib.Path(os.environ["COUNTDIR"]); OUT = pathlib.Path("out/count-x-wa").resolve(); OUT.mkdir(parents=True, exist_ok=True); base = (D / "base").read_text().split()[0]; trees = {}
for name in ("main", "repair"):
    trees[name] = where = f"/w/count-x-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
subprocess.run(["git", "-C", trees["repair"], "apply", str(D / "change.patch")], check=True)
fam, drawn = families(int(os.environ.get("FAMILIES", "3000"))); homes = fam + refugees(int(os.environ.get("REFUGEES", "2000"))) + no_status(600); (OUT / "homes.json").write_text(json.dumps(homes, separators=(",", ":"))); running = {}
for name, tree in trees.items():
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'x_child.py')!r}, run_name='__main__')"
    running[name] = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)
codes = {name: p.wait() for name, p in running.items()}
for name in codes: print(name, "code", codes[name], (OUT / f"{name}.log").read_text()[-2500:] if codes[name] else "")
if any(codes.values()): sys.exit(1)
for name in ("homes", "main", "repair"):
    f = OUT / f"{name}.json"; (OUT / f"{name}.json.gz").write_bytes(gzip.compress(f.read_bytes(), 9, mtime=0)); f.unlink()
print(len(fam), "families out of", drawn, "drawn,", len(homes) - len(fam), "refugee homes; base", base)
