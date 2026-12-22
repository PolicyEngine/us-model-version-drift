"""Python tests, one file or one test (file::test) at a time, each in a fresh process so memory can't build up. SLICE=0/4 takes every fourth. TREE=base runs the unedited code."""
import json, os, re, subprocess, sys, tempfile, time
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
REPO = {"base": f"{W}/deeming-speed-1221-base/ws/repo", "new": f"{W}/repo"}[os.environ.get("TREE", "new")]
TESTS = f"{REPO}/policyengine_us/tests"
CORE = sys.path[0] if "core-" in sys.path[0] else next(p for p in sys.path if "/runtime/core-" in p)
ONLY = os.environ["ONLY_FILES"].split(",")
part, parts = map(int, os.environ.get("SLICE", "0/1").split("/"))
OUT = f"{W}/out/regress-" + os.environ.get("REST_NAME", f"rest-{part}") + ".json"
done = {}
for name in ONLY[part::parts]:
    file, _, test = name.partition("::")
    path = f"{TESTS}/{file}.py"
    assert os.path.exists(path), path
    path += f"::{test}" if test else ""
    code = (f"import sys,pytest; sys.path[:0]=[{CORE!r},{REPO!r}]; import policyengine_us; assert policyengine_us.__file__.startswith({REPO!r}); "
            f"sys.exit(pytest.main(['-q','-p','no:cacheprovider','--rootdir={REPO}',{path!r}]))")
    start = time.time()
    with tempfile.TemporaryFile("w+") as log:
        child = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=log, stderr=subprocess.STDOUT)
        _, status, used = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
        log.seek(0)
        text = log.read()
    summary = re.findall(r"((?:\d+ (?:passed|failed|skipped|errors?|xfailed|warnings?|deselected)(?:, )?)+)", text)[-1:] or [text[-300:]]
    peak = used.ru_maxrss // 1024
    done[name] = dict(code=child.returncode, summary=summary, seconds=round(time.time() - start), peak_mb=peak)
    json.dump(done, open(OUT, "w"), indent=1)
    print(name, child.returncode, summary, f"{done[name]['seconds']}s peak {peak} MB", flush=True)
    if child.returncode:
        print(text[-3500:], flush=True)
print("SLICE DONE", part, len(done), "files, failing", [n for n, d in done.items() if d["code"]], flush=True)
