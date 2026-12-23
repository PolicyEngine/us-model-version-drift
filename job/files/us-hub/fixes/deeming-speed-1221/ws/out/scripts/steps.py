"""Run a list of steps, each in a fresh process on one checkout, one at a time. STEPS names the list. Finished steps are kept."""
import json, os, subprocess, sys, time
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
S = f"{W}/out/scripts"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
TREES = {"base": f"{W}/deeming-speed-1221-base/ws/repo", "new": f"{W}/repo"}
CASES = ["MO+UT+VA", "UT+VA", "CO+VA", "MO+CO+VA", "six", "MO+UT", "MO+CO"]
CAPPED = ["/usr/bin/python3", "-I", "/w/uk-hub/tools/run_capped.py", "--rss-gb", "4", "--timeout", "300" if sys.platform == "linux" else "60", "--"]  # GitHub's runner is slower, and the 60 s limit is this Mac's
sys.path.insert(0, S)
from breaks import BREAKS
# name: (checkout, script, environment, prefix)
LISTS = {
    "values": [(label, "session.py", {"PARTS": "record"}, []) for label in ("new", "base")] + [("new", "compare.py", {}, [])],
    "counts": [(label, "session.py", {"PARTS": "count", "CASES": case}, []) for case in CASES for label in ("new", "base")]
    + [(label, "session.py", {"PARTS": "depth"}, []) for label in ("new", "base")],
    "mixed": [(label, "session.py", {"PARTS": "count", "CASES": case, "COUNTS_NAME": "mixed"}, [])
              for case in ("all states", "all states but CO", "all states but VA", "all states but CO and VA") for label in ("base", "new")],
    "breaks": [("new", "run_new.py", {"ONLY_BREAK": "none"}, [])]
    + [("new", "run_new.py", {"ONLY_BREAK": name}, CAPPED) for name in BREAKS],
    "traces": [("new", "survey_pins.py", {}, [])]
    + [(label, "session.py", {"PARTS": "trace", "TRACE": case}, []) for case in ("small", "UT+VA") for label in ("new", "base")],
}
FILE = f"{W}/out/steps-{os.environ['STEPS']}.json"
stop = time.time() + float(os.environ.get("MINUTES", "100")) * 60
for label, script, extra, prefix in LISTS[os.environ["STEPS"]]:
    done = json.load(open(FILE)) if os.path.exists(FILE) else {}
    key = " ".join([label, script, *extra.values()])
    if key in done:
        continue
    if time.time() > stop:
        print("OUT OF TIME before", key, flush=True)
        break
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{TREES[label]!r}]; sys.argv=['{script}']; runpy.run_path({S + '/' + script!r}, run_name='__main__')"
    start = time.time()
    run = subprocess.run([*prefix, sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, LABEL=label, **extra), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(f"== {key}: rc {run.returncode}, {time.time() - start:.0f}s, load {os.getloadavg()[0]:.0f}", flush=True)
    print(run.stdout[-3500:], flush=True)
    if run.returncode == 0:
        done[key] = round(time.time() - start)
        json.dump(done, open(FILE, "w"), indent=1)
else:
    print("STEPS DONE", os.environ["STEPS"], flush=True)
