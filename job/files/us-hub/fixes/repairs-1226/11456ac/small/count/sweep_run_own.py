"""On a GitHub runner: the made-up homes with several versions of the model. Environment: COUNTDIR (holds base and one patch for each version), VERSIONS (names; main has no patch), SET, OUTNAME."""
import json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from own_homes import draw
D = pathlib.Path(os.environ["COUNTDIR"]); OUT = pathlib.Path("out/" + os.environ["OUTNAME"]).resolve(); OUT.mkdir(parents=True, exist_ok=True); base = (D / "base").read_text().split()[0]; trees = {}
for name in os.environ["VERSIONS"].split():
    at = (D / f"{name}.base").read_text().split()[0] if (D / f"{name}.base").exists() else base  # a version that is a commit on GitHub, without a patch
    trees[name] = where = f"/w/own-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", at]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    if (D / f"{name}.patch").exists(): subprocess.run([*git, "apply", str(D / f"{name}.patch")], check=True)
homes = draw(int(os.environ.get("COUNT", "0"))); (OUT / "homes.json").write_text(json.dumps(homes, separators=(",", ":"))); running = {}
for name, tree in trees.items():
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'sweep_child_own.py')!r}, run_name='__main__')"
    running[name] = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)
codes = {name: p.wait() for name, p in running.items()}
for name in codes: print(name, "code", codes[name], (OUT / f"{name}.log").read_text()[-1500:] if codes[name] else "")
print(len(homes), "homes; base", base, "core", CORE.split("core-")[1]); sys.exit(1 if any(codes.values()) else 0)
