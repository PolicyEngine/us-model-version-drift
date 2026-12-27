"""On a GitHub runner: fetch the old commit, apply the new one's patch in a second tree, and run alone.py in both."""
import os
import pathlib
import subprocess
import sys
import time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
bad = 0
for name in os.environ["AT_LIST"].split():
    tree = f"/w/tree-{name}"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", (F / ("base" if name == "head" else name)).read_text().split()[0]]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if name == "head":
        git("apply", "--index", str(F / "change.patch"))
    print("#####", name, "core", CORE.rsplit("core-")[-1], flush=True)
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\nsys.argv = ['alone.py', {name!r}]\nrunpy.run_path({str(F / 'alone.py')!r}, run_name='__main__')"
    bad |= subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode != 0
sys.exit(bad)
