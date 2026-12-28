"""On a GitHub runner: does another home change a result, at the earlier and the new commit (each joined with main), and 1,200 drawn homes with a pupil of 19 to 21 against the law."""
import collections, importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
sys.path.insert(0, HERE)
import iso_homes as K  # noqa: E402

TREES = {"main": "/w/main-tree", "old": "/w/old-tree", "new": "/w/new-tree"}
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREES["main"]], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREES["main"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(TREES["main"], "checkout", "-q", "FETCH_HEAD")
for name in ("old", "new"):
    git(TREES["main"], "worktree", "add", "-q", "--detach", TREES[name], word("base"))
    git(TREES[name], "apply", "--index", str(F / f"{name}.patch"))
    have = git(TREES[name], "write-tree")
    print(name, "tree", have, "is main joined with the commit:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
print("ran at", word("new"), "and", word("old"), "against main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)
T = pathlib.Path("/w/iso")
T.mkdir(exist_ok=True)
bad, R = [], {}
for tree, mode in (("main", "families"), ("old", "families"), ("new", "families"), ("old", "isolation"), ("new", "isolation")):
    p = T / f"{tree}-{mode}.json"
    if subprocess.run([sys.executable, "-I", "-B", f"{HERE}/iso_calc.py", CORE, TREES[tree], str(p), mode, HERE], cwd="/w").returncode:
        bad.append(f"{tree} {mode}")
    else:
        R[tree, mode] = json.loads(p.read_text())
if not bad:
    for tree in ("old", "new"):
        r = R[tree, "isolation"]
        print(f"##### {tree}: {r['runs']} runs with two or more homes; home | by hand | alone | alone with the defaults entered | times beside others | times another result", flush=True)
        for n, v in r["alone"].items():
            m = r["moved"].get(n, [])
            print(f"{n} | {K.EXPECT[n]:,} | {v} | {r['filled'][n]} | {r['tried'][n]} | {len(m)}" + (f" | first: {m[0]}" if m else "") + ("" if v == K.EXPECT[n] else " | NOT AS BY HAND"))
        if tree == "new" and (r["moved"] or r["filled"] != r["alone"] or any(v != K.EXPECT[n] for n, v in r["alone"].items())):
            bad.append("isolation")
    homes = K.families(1200, 11581)
    for a, b in (("main", "new"), ("main", "old"), ("old", "new")):
        x, y = R[a, "families"], R[b, "families"]
        rows = collections.defaultdict(collections.Counter)
        worse = []
        for h in homes:
            i = str(h["id"])
            for c in (rows["ALL"], rows[h["note"]]):
                c["homes"] += 1
                if isinstance(x[i], str) or isinstance(y[i], str):
                    c["STOP"] += 1
                    continue
                gain = abs(x[i] - h["law"]) - abs(y[i] - h["law"])
                c["right before"] += abs(x[i] - h["law"]) < 0.5
                c["right after"] += abs(y[i] - h["law"]) < 0.5
                c["nearer"] += gain > 0.5
                c["further"] += gain < -0.5
                c["dollars nearer"] += max(gain, 0)
                c["dollars further"] += max(-gain, 0)
            if gain < -0.5:
                worse.append((gain, x[i], y[i], h))
        print(f"##### homes with a pupil of 19 to 21, {a} to {b}", flush=True)
        for n in sorted(rows):
            print(f"{n}: " + ", ".join(f"{k} {v:,.0f}" for k, v in rows[n].items()))
        kinds = collections.defaultdict(list)
        for w in sorted(worse, key=lambda w: w[0]):
            kinds[w[3]["note"], w[1], w[2], w[3]["law"]].append(w)
        for (note, before, now, law), ws in kinds.items():
            print(f"further x{len(ws)}: {before} -> {now}, law {law} | {note} | {json.dumps(ws[0][3]['people'])} {ws[0][3]['returns']}")
    n = R["new", "families"]
    left = collections.Counter((h["note"], n[str(h["id"])], h["law"], h["says"]) for h in homes if isinstance(n[str(h["id"])], str) or abs(n[str(h["id"])] - h["law"]) >= 0.5)
    print("##### still off at the new commit: count | kind | now | law | parent entered")
    for (note, now, law, says), k in left.most_common(80):
        print(k, "|", note, "|", now, "|", law, "|", says)
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
