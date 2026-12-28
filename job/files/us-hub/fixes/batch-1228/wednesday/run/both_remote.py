"""On a GitHub runner: the count of made-up homes, then the listed tests, both at the commit in head."""
import os, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
D = os.environ["PROBEDIR"]
a = subprocess.run([sys.executable, "-B", f"{D}/count_remote.py"], env={**os.environ, "CORE_DIR": CORE}).returncode
print("##### count exit", a, flush=True)
local = "/w/us-hub/scripts/gh_run/local_remote.py"
code = f"import sys\nsys.path.insert(0, {CORE!r})\nsys.argv = [{local!r}]\nexec(compile(open({local!r}).read(), {local!r}, 'exec'))"
b = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
print("##### tests exit", b, flush=True)
sys.exit(a or b)
