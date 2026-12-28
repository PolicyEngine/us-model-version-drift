"""On a GitHub runner: fetch one commit of policyengine-us and run made-up households against it, each in a simulation of its own."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
CHANGE, FOLDER = os.environ["CHANGE"], pathlib.Path(os.environ["PROBEDIR"])
TREE = "/w/change-tree"
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", CHANGE]).returncode:
        break
    time.sleep(20)
subprocess.run(["git", "-C", TREE, "checkout", "-q", "FETCH_HEAD"], check=True)
print("commit", subprocess.run(["git", "-C", TREE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
print("version", [l for l in open(f"{TREE}/pyproject.toml") if l.startswith("version")][0].strip(), "core folder", CORE, flush=True)
code = f"import sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nexec(compile(open({str(FOLDER / 'homes_code.py')!r}).read(), 'homes_code.py', 'exec'))"
sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)
