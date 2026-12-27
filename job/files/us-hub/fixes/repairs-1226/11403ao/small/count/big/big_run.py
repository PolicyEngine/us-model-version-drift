"""On a GitHub runner, one calculation at a time: the description's made-up homes for a whole year on main and on the new commit, against the lawful grant
worked out apart from the model. Prints counts and at most 200 losers. Environment: BIGDIR (main, live, change.patch, tree.txt), YEAR, COUNT."""
import collections, json, os, pathlib, subprocess, sys, tempfile, time
from multiprocessing import Pool
CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); os.environ["COUNT_STATE"] = "nd"
import law_nd
from care_homes import draws as care_draws, readings
from kinds_nd import kinds
from sweep_homes import Draw, draw, draw_stepfamilies, settled
from twin_nd import U, new
D = pathlib.Path(os.environ["BIGDIR"]); Y = int(os.environ.get("YEAR", "2026")); COUNT = int(os.environ.get("COUNT", "12000")); word = lambda n: (D / n).read_text().split()[0]
PART = {"s": "3,000 stepfamilies with every id", "e": "3,000 of the 12,000, every fact entered", "f": "6,000 random homes, every id", "o": "3,000 homes, one child's second id is empty"}


def one(item):
    h, a, b = item; n = str(h["n"]); out = []; care = h.get("sort") == "care"; law_nd.Home.LAST = "manual" if care else "code"
    for payer, g in readings(h) if care else [("", h)]:
        law = [float(law_nd.by_law(g, (Y, m))[0]) for m in range(1, 13)]; allowed = bool(h["entered"].get("settle") and h["good_cause"])
        copies = [new(U(h, (Y, m)), allowed=allowed) for m in range(1, 13)] if n[0] != "v" else b
        got = {m: [k for k in kinds(h, m, Y) if k[0] != "-"] for m in (1, 4, 8, 11)} if n[0] != "v" else {}
        out.append((payer, law, sum(abs(x - y) > .5 for x, y in zip(copies, b)), got))
    return out


if __name__ == "__main__":
    OUT = pathlib.Path(tempfile.mkdtemp()); trees = {}
    for name, sha in (("main", word("main")), ("now", word("live"))):
        trees[name] = where = f"/w/big-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
        for tried in range(3):
            if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    subprocess.run(["git", "-C", trees["now"], "apply", "--index", str(D / "change.patch")], check=True)
    print("tree of the new commit", subprocess.run(["git", "-C", trees["now"], "write-tree"], check=True, capture_output=True, text=True).stdout.strip(), "wanted", word("tree.txt"), "year", Y, "core", CORE.split("core-")[1])
    homes = draw(COUNT) + draw_stepfamilies(COUNT // 4) + settled(draw(COUNT // 4))
    import fuzz_new, kinds_new, open_homes
    for key in kinds_new.SENT:
        d = Draw(777); homes += [{**kinds_new.KINDS[key][1](d), "n": f"k{key}-{i}", "kind": key} for i in range(kinds_new.SIZE)]
    d = Draw(55); homes += [{**fuzz_new.one(d), "n": f"f{i}", "kind": "random home, every id"} for i in range(COUNT // 2)]
    homes += open_homes.homes(); homes += [{**h, "sort": "care"} for h in care_draws(3000)]
    (OUT / "homes.json").write_text(json.dumps(homes)); got = {}
    for name, tree in trees.items():
        t0 = time.time(); code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'big_child.py')!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, "code", done.returncode, round(time.time() - t0), "s", done.stderr[-2500:] if done.returncode else done.stdout.strip(), flush=True)
        if done.returncode: sys.exit(1)
        got[name] = json.load(open(OUT / f"{name}.json"))
    t = collections.defaultdict(collections.Counter); kin = collections.defaultdict(collections.Counter); worst = collections.defaultdict(int); losers = collections.defaultdict(list); off = collections.Counter(); gaps = collections.Counter(); none = collections.Counter()
    def count(c, x, y):
        c["homes"] += 1; c["both" if x < .5 and y < .5 else "now" if y < .5 else "main" if x < .5 else "neither"] += 1; c["nearer"] += y < x - .5; c["further"] += y > x + .5
    rows = list(zip(homes, got["main"], got["now"]))
    with Pool(4) as pool:
        for (h, a, b), found in zip(rows, pool.imap(one, rows, chunksize=200)):
            n = str(h["n"]); care = h.get("sort") == "care"; part = ("care | " + h["kind"]) if care else "12,000 families" if n.isdigit() else PART.get(n[0]) or ("kind | " + h["kind"])
            off["family-months"] += 12; off["copy differs"] += found[0][2] if found else 0; off["homes that move"] += any(abs(x - y) > .5 for x, y in zip(a, b))
            for payer, law, _, names in found:
                p = part + (f" | {payer} pays" if care else "")
                for m in (1, 4, 8, 11): x, y = abs(a[m - 1] - law[m - 1]), abs(b[m - 1] - law[m - 1]); count(t[p, f"{m:02d}"], x, y); gaps[p, f"{m:02d}", "main"] += x; gaps[p, f"{m:02d}", "now"] += y
                x, y = abs(sum(a) - sum(law)), abs(sum(b) - sum(law)); count(t[p, "year total"], x, y); gaps[p, "year total", "main"] += x; gaps[p, "year total", "now"] += y
                x2, y2 = (sum(abs(u - v) for u, v in zip(w, law)) for w in (a, b)); count(t[p, "year by months"], x2, y2)
                every = {k for v in names.values() for k in v}
                for m, ks in names.items():
                    u, v = abs(a[m - 1] - law[m - 1]), abs(b[m - 1] - law[m - 1])
                    for k in ks: count(kin[part, k, f"{m:02d}"], u, v)
                    if v > u + .5: none[part, f"{m:02d}", "; ".join(ks) or "NO KIND"] += 1
                for k in every: count(kin[part, k, "year total"], x, y); worst[part, k] = max(worst[part, k], round(y - x))
                if y > x + .5: none[part, "year total", "; ".join(sorted(every)) or "NO KIND"] += 1; losers[p, "; ".join(sorted(every)) or "NO KIND"].append((n, h["kind"], round(y - x), a, b, law, [(q["id"], q["age"], q.get("wages", 0), [g["amount"] for g in q.get("gets") or []], [g["amount"] for g in q.get("pays") or []]) for q in h["people"]], (h.get("care") or {}).get("amount", 0)))
    print("the copy:", dict(off))
    for name, table in (("counts", t), ("kinds", kin)): print("==", name); [print("  ", " | ".join(k), dict(c), *([f"gap main {round(gaps[(*k, 'main')])} now {round(gaps[(*k, 'now')])}"] if name == "counts" and (*k, "main") in gaps else [])) for k, c in sorted(table.items())]
    print("== largest yearly amount further, by kind"); [print("  ", " | ".join(k), v) for k, v in sorted(worst.items()) if v > 0]
    print("== further from the law, by the kinds that fit"); [print("  ", v, " | ".join(k)) for k, v in sorted(none.items())]
    left = 200; print("== families further over the year", {" | ".join(k): len(v) for k, v in losers.items()})
    for k, v in sorted(losers.items(), key=lambda kv: (kv[0][1] != "NO KIND", kv[0])):
        for x in sorted(v, key=lambda r: -r[2])[:max(0, min(12 if k[1] == "NO KIND" else 2, left))]: left -= 1; print("  ", " | ".join(k), *x)
