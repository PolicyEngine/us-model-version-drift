"""On a GitHub runner, plain copies only: which rule for a stepfamily with care costs is nearer to the law than main."""
import collections, os, pathlib, sys
from multiprocessing import Pool
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); os.environ["COUNT_STATE"] = "nd"
from care_homes import MONTHS, draws, grid, readings
from law_nd import by_law
from twin_nd import U, matters, new
PARTS = {"Apr-Dec 2026": [i for i, m in enumerate(MONTHS) if m[0] == 2026], "2027": [i for i, m in enumerate(MONTHS) if m[0] == 2027]}
RULES = ("step", "main", "split", "form")


def one(h):
    us = [U(h, m) for m in MONTHS]; main = [u.main() for u in us]; got = {r: [new(u, care=r) for u in us] for r in ("step", "main")}; form = []; open_ = any(u.open_payer for u in us); he = []; types = set()
    for i, u in enumerate(us):
        now = new(u, care="step"); fits = u.open_payer and u.T is not None and u.T < u.S - 1e-6; form.append(main[i] if matters(u) else now); other = new(u, care="he")
        if u.open_payer: types.add("same" if abs(now - other) <= .5 else "his income is below the cost" if fits else "test passed only if he pays")
        he.append(main[i] if u.open_payer and abs(now - other) > .5 else now)
    got["split"] = he; got["form"] = form
    return h["n"], h["kind"], h["care"]["amount"], sum(q["age"] < 18 for q in h["people"]), h["people"][0].get("wages", 0), h["people"][1].get("wages", 0), open_, any(q.get("wages") for q in h["people"][2:]), sorted(types), main, got, {x: [float(by_law(g, m)[0]) for m in MONTHS] for x, g in readings(h)}


def add(c, main, now, law, months, pay):
    x = sum(abs(main[i] - law[i]) for i in months); y = sum(abs(now[i] - law[i]) for i in months)
    c["homes"] += 1; c["both" if x < .5 and y < .5 else "now" if y < .5 else "main" if x < .5 else "neither"] += 1; c["nearer"] += y < x - .5; c["further"] += y > x + .5
    s = lambda v: sum(v[i] for i in months); p, q = abs(s(main) - s(law)), abs(s(now) - s(law)); c["total nearer"] += q < p - .5; c["total further"] += q > p + .5
    return y - x, q - p


if __name__ == "__main__":
    t = collections.defaultdict(collections.Counter); worst = {}; losers = []
    with Pool(4) as pool:
        for n, kind, care, kids, hers, his, open_, pupil, types, main, got, laws in pool.imap(one, draws(int(os.environ.get("SIZE", "3000"))), chunksize=100):
            for payer, law in laws.items():
                for rule in RULES:
                    for part, months in PARTS.items():
                        keys = [(kind, "all"), (kind.split(",")[0], "all")]
                        if open_: keys += [("open payer", "all"), ("open payer", f"payer {payer}"), ("open payer", f"care {'under 200' if care < 200 else '200-399' if care < 400 else '400 and more'}"), ("open payer", f"children {kids}"), ("open payer", f"she earns {'under 300' if hers < 300 else '300-899' if hers < 900 else '900 and more'}"), ("open payer", f"he earns {'under 1000' if his < 1000 else '1000-1999' if his < 2000 else '2000 and more'}")]
                        if pupil: keys.append(("a pupil earns", "all"))
                        if open_: keys.append(("open payer, by month type", " + ".join(types)))
                        if open_ and kind.startswith("he"): keys.append(("open payer because of a pupil", "all"))
                        for k in keys: harm = add(t[k, rule, part], main, got[rule], law, months, payer)
                        if harm[0] > .5 and (rule in ("main", "split", "form") or not open_) and len(losers) < 100: losers.append((rule, part, n, kind, payer, care, kids, hers, his, [main[i] for i in months], [got[rule][i] for i in months], [law[i] for i in months]))
    for k, c in sorted(t.items(), key=str): print("  ", *k[0], "|", k[1], "|", k[2], "|", dict(c), "ratio", round(c["nearer"] / max(1, c["further"]), 2), "by totals", round(c["total nearer"] / max(1, c["total further"]), 2))
    print("== further where the rule should have none", len(losers)); [print("  ", x) for x in losers[:60]]
    g = {}; gc = collections.defaultdict(collections.Counter)
    with Pool(4) as pool:
        items = list(grid())
        for (key, h), (n, kind, care, kids, hers, his, open_, pupil, types, main, got, laws) in zip(items, pool.imap(one, [h for _, h in items], chunksize=100)):
            for payer, law in laws.items():
                for rule in RULES:
                    for part, months in {**PARTS, "a year from April 2026": list(range(12))}.items():
                        harm = add(gc[key, payer, rule, part], main, got[rule], law, months, payer); k = (key, payer, rule, part)
                        if k not in g or harm[0] > g[k][0]: g[k] = (harm[0], harm[1], his, [main[i] for i in months], [got[rule][i] for i in months], [law[i] for i in months])
                        k = (key, payer, rule, part, "totals")
                        if k not in g or harm[1] > g[k][1]: g[k] = (harm[0], harm[1], his)
    print("== grid"); [print("  ", k, dict(c)) for k, c in gc.items() if k[2] != "step"]
    print("== grid, largest harm (sum of monthly gaps, gap of the totals, his wages)"); [print("  ", k, v) for k, v in g.items()]
