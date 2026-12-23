"""Record the same households on main and on the change, side by side, then compare every array exactly."""
import os, subprocess, sys, time
W = "/w/us-hub/fixes/deeming-final-1223/ws"
S, REPO, BASE, MAIN = f"{W}/out/scripts", f"{W}/repo", f"{W}/tmp/base/repo", "18e6fa6fa1af43a3c6fb03851f77120ca840d174"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
os.makedirs(BASE, exist_ok=True)
tree = subprocess.Popen(["git", "-C", REPO, "archive", MAIN], stdout=subprocess.PIPE)
subprocess.run(["tar", "-x", "-C", BASE], stdin=tree.stdout, check=True)
assert tree.wait() == 0
print("change", subprocess.run(["git", "-C", REPO, "log", "-1", "--format=%H"], capture_output=True, text=True).stdout.strip(), "main", MAIN, flush=True)
def start(label, script, repo):
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{repo!r}]; sys.argv=['{script}']; runpy.run_path({S + '/' + script!r}, run_name='__main__')"
    log = open(f"{W}/out/{script[:-3]}-{label}.log", "w")
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, LABEL=label, PARTS="record"), stdout=log, stderr=subprocess.STDOUT)
begin = time.time()
runs = {label: start(label, "session.py", repo) for label, repo in (("base", BASE), ("new", REPO))}
codes = {label: run.wait() for label, run in runs.items()}
print("recorded", codes, f"{time.time() - begin:.0f}s", flush=True)
if any(codes.values()):
    for label in runs: print(label, open(f"{W}/out/session-{label}.log").read()[-3000:], flush=True)
    sys.exit(1)
result = start("new", "compare.py", REPO).wait()
print(open(f"{W}/out/compare-new.log").read()[-12000:], flush=True)
print("VALUES RUN DONE", result, flush=True)
sys.exit(result)
