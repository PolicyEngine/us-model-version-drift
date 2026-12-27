"""On a GitHub runner: made-up stepfamilies with care costs on main, on the pull request's commit and with the local change, against the law for each possible payer.
Prints counts and at most 100 losers. Environment: CAREDIR (base: main's commit, head: the pull request's commit, change.patch on top of head), SIZE."""
import collections, json, os, pathlib, subprocess, sys, tempfile, time
from multiprocessing import Pool
CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); os.environ["COUNT_STATE"] = "nd"
from care_count import PARTS, add
from care_homes import MONTHS, draws, grid, readings
from law_nd import by_law
from twin_nd import U, new


def copy_of(h):
    g = {**h, "care": None} if h.get("ccap") else h; us = [U(g, m) for m in MONTHS]
    out = [new(u) for u in us]
    return [u.main() for u in us], out, any(u.open_payer for u in us), {x: [float(by_law({**k, "care": None} if h.get("ccap") else k, m)[0]) for m in MONTHS] for x, k in readings(h)}


def copy_with_before(h):
    m, now, open_, laws = copy_of(h); return m, now, open_, laws, [new(U(h, k), care="old") for k in MONTHS]


if __name__ == "__main__":
    D = pathlib.Path(os.environ["CAREDIR"]); OUT = pathlib.Path(tempfile.mkdtemp()); trees = {}; word = lambda n: (D / n).read_text().split()[0]
    for name, sha in {"main": word("base"), "before": word("head"), "now": word("head")}.items():
        trees[name] = where = f"/w/care-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
        for tried in range(3):
            if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    subprocess.run(["git", "-C", trees["now"], "apply", "--index", str(D / "change.patch")], check=True)
    print("tree of the change", subprocess.run(["git", "-C", trees["now"], "write-tree"], check=True, capture_output=True, text=True).stdout.strip(), "wanted", word("tree.txt"))
    homes = draws(int(os.environ.get("SIZE", "3000"))); own = len(homes)
    homes += [{**h, "n": f"c{i}", "kind": "CCAP pays a part", "ccap": 100} for i, h in enumerate(draws(300, seed=77))]
    for i, h in enumerate(draws(300, seed=78)):  # her grown child has a return of their own: outside the household
        g = dict(id="g", age=20, parents=["a"], **({"wages": 900} if i % 2 else {})); h["people"][0]["age"] = max(h["people"][0]["age"], 40)
        homes.append({**h, "n": f"g{i}", "kind": "beside a grown child outside", "people": [*h["people"], g], "returns": [*h["returns"], [["g"], []]]})
    homes += [h for k, h in grid() if int(h["n"].split("-")[-1]) % 7 == 0]
    (OUT / "homes.json").write_text(json.dumps(homes)); running = {}
    for name, tree in trees.items():
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'care_child.py')!r}, run_name='__main__')"
        running[name] = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)
    codes = {name: p.wait() for name, p in running.items()}
    for name in codes: print(name, "code", codes[name], (OUT / f"{name}.log").read_text()[-2500:] if codes[name] else "")
    if any(codes.values()): sys.exit(1)
    got = {name: json.load(open(OUT / f"{name}.json")) for name in trees}; t = collections.defaultdict(collections.Counter); months_t = collections.defaultdict(collections.Counter)
    off = collections.Counter(); losers = []; examples = []
    with Pool(4) as pool:
        for i, (h, (twin_main, twin_now, open_, laws)) in enumerate(zip(homes, pool.imap(copy_of, homes, chunksize=100))):
            a, b, c = got["main"][i], got["before"][i], got["now"][i]; off["family-months"] += len(a); off["copy of main differs"] += sum(abs(x - y) > .5 for x, y in zip(a, twin_main)); off["copy of now differs"] += sum(abs(x - y) > .5 for x, y in zip(c, twin_now))
            if any(abs(x - y) > .5 for x, y in zip(c, twin_now)) and len(examples) < 10: examples.append((h["n"], h["kind"], h["people"], h["care"], c, twin_now))
            off["now differs from before"] += any(abs(x - y) > .5 for x, y in zip(b, c)); off["now is main where the payer is open"] += open_ and c == a; off["the payer is open"] += open_
            for payer, law in laws.items():
                for part, months in PARTS.items():
                    for keys in [(h["kind"], "now"), ("ALL drawn", "now"), *([("ALL where both earn", "now")] if open_ and i < own else [("ALL with one earner", "now")] if i < own else [])]:
                        if keys[0] == "ALL drawn" and i >= own: continue
                        for name, v in (("before", b), ("now", c)): harm = add(t[keys[0], name, part], a, v, law, months, payer)
                    for name, v in (("before", b), ("now", c)):
                        m = months_t["both earn" if open_ else "one earner", name, part] if i < own else collections.Counter()
                        for k in months: x, y = abs(a[k] - law[k]), abs(v[k] - law[k]); m["both" if x < .5 and y < .5 else "now" if y < .5 else "main" if x < .5 else "neither"] += 1; m["nearer"] += y < x - .5; m["further"] += y > x + .5
                    if harm[0] > .5 and len(losers) < 100: losers.append((h["n"], h["kind"], part, payer, h["care"]["amount"], [q.get("wages", 0) for q in h["people"]], round(harm[0]), [a[k] for k in months], [c[k] for k in months], [law[k] for k in months]))
    print(own, "drawn homes,", len(homes) - own, "more; core", CORE.split("core-")[1]); print(dict(off))
    print("== by home and period"); [print("  ", " | ".join(k), dict(c), "ratio", round(c["nearer"] / max(1, c["further"]), 1)) for k, c in sorted(t.items())]
    print("== by month"); [print("  ", " | ".join(k), dict(c)) for k, c in sorted(months_t.items())]
    print("== the copy and the model differ", len(examples)); [print("  ", x) for x in examples]
    # The largest yearly amounts, dollar by dollar of his wages, with the plain copy: a year from April 2026.
    top = {}
    with Pool(4) as pool:
        for (key, h), (m, now, open_, laws, was) in zip(grid(), pool.imap(copy_with_before, [h for _, h in grid()], chunksize=100)):
            his = h["people"][1]["wages"]
            for payer, law in laws.items():
                gap = lambda v: sum(abs(x - y) for x, y in zip(v[:12], law[:12])); total = lambda v: abs(sum(v[:12]) - sum(law[:12]))
                for name, value in (("main from the law", gap(m)), ("before from the law", gap(was)), ("now from the law", gap(now)), ("before further than main", gap(was) - gap(m)), ("before further than main, by the yearly totals", total(was) - total(m)), ("now further than main", gap(now) - gap(m)), ("now further than main, by the yearly totals", total(now) - total(m)), ("now from the law where the payer decides", gap(now) if now[:12] != was[:12] and open_ else 0)):
                    k = (*key, payer, name); top[k] = max(top.get(k, (-1,)), (round(value), his, m[:12], now[:12], law[:12]), key=lambda v: v[0])
    print("== largest yearly amounts: children, care, her wages, payer"); [print("  ", k, v[:2] if v[0] <= 0 else v) for k, v in sorted(top.items(), key=str)]
    print("== further over the period", len(losers)); [print("  ", x) for x in losers]
