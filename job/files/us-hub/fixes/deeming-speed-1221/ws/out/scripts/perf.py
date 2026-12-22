"""Time each case on both checkouts, one fresh process at a time, base and new in turn. Resumable: finished runs are kept."""
import json, os, subprocess, sys, time
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
CORE = sys.path[0] if "core-" in sys.path[0] else next(p for p in sys.path if "/runtime/core-" in p)
TREES = {"base": f"{W}/deeming-speed-1221-base/ws/repo", "new": f"{W}/repo"}
FILE = f"{W}/out/" + os.environ.get("PERF_NAME", "perf") + ".jsonl"
RUNS = [run.split("/") for run in os.environ["RUNS"].split(";")]  # case/label/number of runs wanted
stop = time.time() + float(os.environ.get("MINUTES", "100")) * 60
for case, label, wanted in RUNS:
    done = [json.loads(line) for line in open(FILE)] if os.path.exists(FILE) else []
    if sum(d["case"] == case and d["label"] == label and d["core"] == os.path.basename(CORE) and d["machine"] == sys.platform for d in done) >= int(wanted):
        continue
    if time.time() > stop:
        print("OUT OF TIME before", case, label, flush=True)
        break
    out = f"{os.environ['TMPDIR']}/one.json"
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{TREES[label]!r}]; runpy.run_path({W + '/out/scripts/perf_one.py'!r}, run_name='__main__')"
    env = dict(os.environ, PERF_CASE=case, LABEL=label, PERF_OUT=out)
    start = time.time()
    run = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=env, capture_output=True, text=True)
    if run.returncode or not os.path.exists(out):
        print("FAILED", case, label, run.returncode, run.stderr[-1500:], flush=True)
        continue
    line = json.dumps(json.load(open(out)))
    os.remove(out)
    with open(FILE, "a") as f:
        f.write(line + "\n")
    print(line, f"{time.time() - start:.0f}s in all", flush=True)
else:
    print("PERF DONE", flush=True)
