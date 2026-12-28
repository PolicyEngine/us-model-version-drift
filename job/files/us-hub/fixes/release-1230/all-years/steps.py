"""Stage B of the all-years check, on a GitHub runner: the homes of follow.json after every change between the two versions (commits.txt), PART of PARTS.
A home that moved runs with the others of its year and its entered variables, as in ../series.py; a home that stops runs by itself. Written back: only what a change alters, so the files stay small."""
import collections, json, os, pathlib, re, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent)); sys.path.insert(1, str(HERE))
import versions  # noqa: E402
CORE = next(p for p in sys.path if "/runtime/core-" in p)
PART, PARTS = int(os.environ.get("PART", "0")), int(os.environ.get("PARTS", "1"))
WORKERS = int(os.environ.get("WORKERS", "4"))
OUT = pathlib.Path("out", os.environ.get("TAG", "all-years")); OUT.mkdir(parents=True, exist_ok=True)
DATA = pathlib.Path(os.environ.get("VERSIONS", ".")).parent
commits = (DATA / "commits.txt").read_text().split(); homes = json.loads((DATA / "follow.json").read_text())
start = time.time()
say = lambda *a: print(f"[{time.time() - start:5.0f} s]", *a, flush=True)
STORE = "/w/history"
subprocess.run(["git", "init", "-q", STORE], check=True)
versions.fetch(STORE, [commits[0], commits[-1]], 1500)
built = {c: versions.commit(STORE, c) for c in commits}
say("the versions are there:", len(commits), "with", len(homes), "homes")

batches = collections.defaultdict(list)
for h in homes:
    batches[(h["year"], h["group"], h["id"] if h["what"] == "stop" else "")].append(h)
batches = [(key[0], members[a:a + 700]) for key, members in batches.items() for a in range(0, len(members), 700)]
segments = PARTS * WORKERS
cut = lambda s: s * (len(commits) - 1) // segments
stretch = lambda s: commits[cut(s): cut(s + 1) + 1]  # its first one is the last one of the stretch before
series, lock, checks = {}, threading.Lock(), []


def one(sha, where):
    subprocess.run(["git", "-C", where, "checkout", "-q", "--detach", built[sha]], check=True)
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{where!r}]; sys.argv=['child',{where!r}]; runpy.run_path({str(HERE / 'pchild.py')!r}, run_name='__main__')"
    child = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ))
    got = {}
    for year, members in batches:
        keys = sorted({k for m in members for k in m["keys"]})
        child.stdin.write(json.dumps(dict(do="run", homes=[h for m in members for h in m.get("homes") or [m["home"]]], year=year, keys=keys)) + "\n"); child.stdin.flush()
        line = child.stdout.readline(); reply = json.loads(line) if line else {"error": "stopped"}
        for i, m in enumerate(members):
            rows = {}
            for k in m["keys"]:
                v = reply["ok"].get(k, "ABSENT") if "ok" in reply else "ERROR run " + reply["error"][:160]
                rows[k] = v[:260] if isinstance(v, str) else "answers" if m["what"] == "stop" else v[i]
            got[m["id"]] = rows
    child.stdin.close(); child.wait()
    return got


def same(p, q):
    if isinstance(p, str) or isinstance(q, str):
        return p == q
    try:
        return len(p) == len(q) and all(a == b or not isinstance(a, (bool, str)) and abs(a - b) <= max(0.02, 2e-6 * abs(a)) for a, b in zip(p, q))
    except TypeError:
        return p == q


def work(number):
    todo = stretch(PART * WORKERS + number); where = f"/w/tree{number}"
    if len(todo) < 2:
        return
    with lock:
        subprocess.run(["git", "-C", STORE, "worktree", "add", "-q", "--detach", "--no-checkout", where, built[todo[0]]], check=True)
        subprocess.run(["git", "-C", where, "sparse-checkout", "set", "--no-cone", "/*", "!/policyengine_us/tests/", "!/sources/"], check=True)
    last = None
    for sha in todo:
        began = time.time(); got = one(sha, where)
        with lock:
            if last is not None:
                series[sha] = {i: d for i, ks in got.items() for d in [{k: v for k, v in ks.items() if not same(last[i][k], v)}] if d}
            elif sha == commits[0]:
                series["first"] = {i: ks for i, ks in got.items() if i.startswith("stop:")}
        last = got
        say(sha[:10], len(series.get(sha, {})), "homes differ from the change before" if sha in series else "start of a stretch", round(time.time() - began), "s")


threads = [threading.Thread(target=work, args=(n,)) for n in range(WORKERS)]
[t.start() for t in threads]; [t.join() for t in threads]
mine = [c for n in range(WORKERS) for c in stretch(PART * WORKERS + n)[1:]]
if [c for c in mine if c not in series]:
    sys.exit("changes without a result: " + " ".join(c for c in mine if c not in series))
(OUT / f"B{PART}.json").write_text(json.dumps(dict(commits=mine, series=series), separators=(",", ":")))
say("done")
