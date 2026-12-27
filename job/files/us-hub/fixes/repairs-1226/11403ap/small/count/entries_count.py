"""On a GitHub runner, one calculation at a time: the homes of entry_homes.py for a year on main, at the public commit, at the commit before and at the new one, against the
lawful grant worked out apart from the model. Prints counts and at most 200 losers. YEARDIR: main, live, last.patch, now.patch, tree.txt."""
import collections, json, os, pathlib, subprocess, sys, tempfile, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); os.environ["COUNT_STATE"] = "nd"; os.environ["LASTCHILD"] = "manual"
from law_nd import by_law
from entry_homes import entry_homes
D = pathlib.Path(os.environ["YEARDIR"]); word = lambda n: (D / n).read_text().split()[0]; Y = os.environ.get("YEAR", "2026"); SIZE, SEED = int(os.environ.get("SIZE", "1000")), int(os.environ.get("SEED", "271226"))
TREES = ["main", "public", "last", "now"]
if __name__ == "__main__":
    OUT = pathlib.Path(tempfile.mkdtemp()); trees = {}
    for name in TREES:
        trees[name] = where = f"/w/year-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
        for tried in range(3):
            if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("main" if name == "main" else "live")]).returncode: break
            time.sleep(20)
        subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
        if name in ("last", "now"): subprocess.run([*git, "apply", "--index", str(D / f"{name}.patch")], check=True)
        if name == "now": print("tree of the new commit", subprocess.run([*git, "write-tree"], check=True, capture_output=True, text=True).stdout.strip(), "wanted", word("tree.txt"))
        print(name, word("main" if name == "main" else "live"), flush=True)
    homes = entry_homes(SIZE, SEED); rows, n = [], 1
    for h, e in homes:
        for q in e["people"]:
            for x in ("person_id", "parent_1_id", "parent_2_id"):
                v = q[x][Y]; q[x] = {Y: v and v + n}
        n += len(e["people"]); rows.append(e)
    (OUT / "rows.json").write_text(json.dumps({"homes": rows})); got = {}
    for name, tree in trees.items():
        t0 = time.time(); code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'rows.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'year_child.py')!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, "code", done.returncode, round(time.time() - t0), "s", done.stderr[-2500:] if done.returncode else "", flush=True)
        if done.returncode: sys.exit(1)
        got[name] = json.load(open(OUT / f"{name}.json"))["homes"]
    t = collections.defaultdict(collections.Counter); worst = collections.Counter(); losers = collections.defaultdict(list)
    for i, (h, e) in enumerate(homes):
        a = got["main"][i]
        for truth, months in h["truths"].items():
            law = [float(by_law(x, (int(Y), m))[0]) for m, x in enumerate(months, 1)]
            for name in TREES[1:]:
                v = got[name][i]
                for when, g in (("April", lambda w: abs(w[3] - law[3])), ("year", lambda w: abs(sum(w) - sum(law)))):
                    x, y = g(a), g(v); r = (lambda w: abs(w[3] - law[3]) < .5) if when == "April" else (lambda w: sum(abs(p - q) for p, q in zip(w, law)) < .5)
                    for key in ((h["kind"], truth, when, name), (h["kind"].split(",")[0], "all", when, name)):
                        c = t[key]; c["homes"] += 1; c["both" if r(a) and r(v) else "only now" if r(v) else "only main" if r(a) else "neither"] += 1; c["nearer"] += y < x - .5; c["further"] += y > x + .5
                        if y > x + .5: worst[key] = max(worst[key], round(y - x))
                    if when == "year" and name == "now" and (y > x + .5 or r(a) and not r(v)): losers[h["kind"], truth].append((round(y - x), h["n"], [{k: z for k, z in q.items() if k != "parents"} | {"p": "".join(q.get("parents") or [])} for q in months[3]["people"]], "TANF" if months[3].get("enrolled") else "", "main", a[0], a[3], a[7], "last", got["last"][i][3], "now", v[0], v[3], v[7], "law", law[0], law[3], law[7]))
    print("== entries", Y, "seed", SEED)
    for key, c in sorted(t.items()): print("  ", " | ".join(key), {k: z for k, z in c.items() if z}, "largest further", worst.get(key, 0))
    left = 200; print("== further than main over the year, or right only on main", {" | ".join(k): len(v) for k, v in sorted(losers.items())})
    for key, v in sorted(losers.items()):
        for x in sorted(v, key=lambda r: -r[0])[:min(8, left)]: left -= 1; print("  ", " | ".join(key), *x)
