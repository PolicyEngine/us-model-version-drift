"""On a GitHub runner: fetch one commit of policyengine-us and run made-up households against it, each in a simulation of its own."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
FOLDER = pathlib.Path(os.environ["PROBEDIR"])
worst = 0
for number, change in enumerate(os.environ["CHANGE"].split(",")):
    TREE = f"/w/change-tree{number}"
    subprocess.run(["git", "init", "-q", TREE], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", change]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", TREE, "checkout", "-q", "FETCH_HEAD"], check=True)
    print("##### commit", subprocess.run(["git", "-C", TREE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    code = f"import sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nexec(compile(open({str(FOLDER / 'homes_check.py')!r}).read(), 'homes_check.py', 'exec'))"
    worst |= subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
sys.exit(worst)
