"""Stage B on a GitHub runner: the households that moved, worked out after every merge in between. PART of PARTS; the merges are in commits.txt, the households in movers.json."""
import collections, json, os, pathlib, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(1, str(HERE))
import versions  # noqa: E402
CORE = next(p for p in sys.path if "/runtime/core-" in p)
PART, PARTS = int(os.environ.get("PART", "0")), int(os.environ.get("PARTS", "1"))
WORKERS = int(os.environ.get("WORKERS", "4"))
OUT = pathlib.Path("out", os.environ.get("TAG", "release")); OUT.mkdir(parents=True, exist_ok=True)
commits = (HERE / "commits.txt").read_text().split()
homes = json.loads((HERE / "movers.json").read_text())
start = time.time()
say = lambda *a: print(f"[{time.time() - start:5.0f} s]", *a, flush=True)

STORE = "/w/history"
subprocess.run(["git", "init", "-q", STORE], check=True)
public = {versions.LOCAL[c]["on"] if c in versions.LOCAL else c for c in commits}
versions.fetch(STORE, sorted(public) if len(public) <= 3 else [commits[0], commits[-1]], 1 if len(public) <= 3 else 900)
built = {c: versions.commit(STORE, c) for c in commits}
say("the versions are there")

batches = collections.defaultdict(list)
for h in homes:
    batches[(h["year"], h["group"])].append(h)
batches = [(year, members[a:a + 700]) for (year, _), members in batches.items() for a in range(0, len(members), 700)]
segments = PARTS * WORKERS
mine = lambda s: commits[s * len(commits) // segments: (s + 1) * len(commits) // segments]
series, lock = {}, threading.Lock()


def one(sha, where):
    subprocess.run(["git", "-C", where, "checkout", "-q", "--detach", built[sha]], check=True)
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{where!r}]; sys.argv=['child',{where!r}]; runpy.run_path({str(HERE / 'child.py')!r}, run_name='__main__')"
    child = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ))
    got = {}
    for year, members in batches:
        names = sorted({k.split("@")[0] for m in members for k in m["keys"]})
        child.stdin.write(json.dumps(dict(do="run", homes=[m["home"] for m in members], year=year, outputs=names)) + "\n"); child.stdin.flush()
        line = child.stdout.readline()
        reply = json.loads(line) if line else {"error": "stopped"}
        for i, m in enumerate(members):
            if "ok" in reply:
                got[m["id"]] = {k: reply["ok"][k][i] if not isinstance(reply["ok"].get(k, "ABSENT"), str) else reply["ok"].get(k, "ABSENT")[:200] for k in m["keys"]}
            else:
                got[m["id"]] = {k: "ERROR " + reply["error"][-200:] for k in m["keys"]}
    child.stdin.close(); child.wait()
    return got


def work(number):
    todo = mine(PART * WORKERS + number); where = f"/w/tree{number}"
    if not todo:
        return
    with lock:
        subprocess.run(["git", "-C", STORE, "worktree", "add", "-q", "--detach", "--no-checkout", where, built[todo[0]]], check=True)
        subprocess.run(["git", "-C", where, "sparse-checkout", "set", "--no-cone", "/*", "!/policyengine_us/tests/", "!/sources/"], check=True)
    last = None
    for sha in todo:
        began = time.time(); got = one(sha, where)
        with lock:
            series[sha] = got if last is None else {i: {k: v for k, v in ks.items() if last[i][k] != v} for i, ks in got.items() if ks != last[i]}
        last = got
        say(sha[:10], len(series[sha]), "of", len(homes), "homes differ from the merge before" if len(series[sha]) != len(homes) else "homes, start of a stretch", round(time.time() - began), "s")
    with lock:
        series["last " + todo[-1]] = last


threads = [threading.Thread(target=work, args=(n,)) for n in range(WORKERS)]
[t.start() for t in threads]; [t.join() for t in threads]
(OUT / f"B{PART}.json").write_text(json.dumps(dict(commits=[c for n in range(WORKERS) for c in mine(PART * WORKERS + n)], series=series)))
say("done")
