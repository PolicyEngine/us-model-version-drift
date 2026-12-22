import subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
HEAD = HERE.parents[1] / "repo"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
MAIN = Path("/w/tmp/trees/main")
MAIN.parent.mkdir(parents=True, exist_ok=True)
subprocess.run(["git", "-C", HEAD, "worktree", "add", "-q", "--detach", MAIN, "HEAD"], check=True)
RUN = "import sys,runpy; sys.path[:0]=[%r,%r]; sys.argv=%r; runpy.run_path(sys.argv[0], run_name='__main__')"
for name, path in (("main", MAIN), ("change", HEAD)):
    print("=====", name, flush=True)
    done = subprocess.run([sys.executable, "-I", "-B", "-c", RUN % (CORE, str(path), [str(HERE / "more_cases.py"), str(path), str(HERE / f"more_{name}.json")])], cwd=HERE)
    print("rc", done.returncode, flush=True)
