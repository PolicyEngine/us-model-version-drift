"""On a GitHub runner: the 12,000 families and the 10,000 mixed homes on main, at the commit before and now. Every home that is further from the law than on main by $1 a month or more, with the reason. Prints counts and at most 200 rows."""
import collections, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from sweep_homes_wa import true_home, draw
from n_mix import mixed, old_mix, kept, kept_before
from n_pupil import eighteen, minors, one_unit
from law_wa import by_law
D = pathlib.Path(os.environ["COUNTDIR"]); OUT = pathlib.Path("/w/n-out"); OUT.mkdir(parents=True, exist_ok=True); base = (D / "base").read_text().split()[0]; trees = {}
for name in ("main", "before", "now"):
    trees[name] = where = f"/w/n-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    if name != "main": subprocess.run([*git, "apply", str(D / f"{name}.patch")], check=True)
mix = mixed(4000) + [dict(h, n="n" + h["n"]) for h in mixed(6000, seed=20261403)]
homes = mix + [dict(h, part="sweep", year=2026, told=False) for h in draw(12000)]; plain = len(homes); homes += eighteen(2000) + minors(1000); (OUT / "homes.json").write_text(json.dumps(homes, separators=(",", ":"))); ps = []
for name, tree in trees.items():
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'n_child.py')!r}, run_name='__main__')"
    ps.append((name, subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)))
    ps[-1][1].wait()  # one calculation at a time
for name, p in ps:
    if p.wait(): print(name, (OUT / f"{name}.log").read_text()[-2500:]); sys.exit(1)
got = {n: json.load(open(OUT / f"{n}.json")) for n in trees}; C = lambda: collections.defaultdict(collections.Counter)
reasons, table, price = C(), C(), C(); rows = []; most = collections.defaultdict(lambda: [0, None]); dear = collections.defaultdict(lambda: [0, None]); groups = C()
cent = lambda x, y: abs(x - y) < .995
def grown_counts(h):  # the older rules with a grown child on SSI in the household size
    return dict(h, people=[dict(q, age=17, student=None, other=0) if q["id"] == "s" else q for q in h["people"]])
READ = [("support that the state keeps", dict(support="counts")), ("somebody on SSI who wouldn't be in the unit: the deduction", dict(ssi_size="anyone")), ("both of these", dict(support="counts", ssi_size="anyone")), ("the income of a child on SSI", dict(ssi_child="manual")), ("care costs before approval", dict(phase="enrolled", support="counts")),
        ("the family's choice who is in the unit", dict(choice="all")), ("the choice and the support", dict(choice="all", support="counts")), ("the choice and the deduction", dict(choice="all", ssi_size="anyone")), ("an adult's difference", dict(difference="spouses"))]
def by_entries(h, x, z, loss, keeps):
    """The kind of a family by its entries alone, so that families with the same entries stand together."""
    q = h["people"]; inside = {p["id"] for p in q}; own = lambda p: (p.get("other") or 0) + (p.get("alimony_in") or 0) > 0 or p.get("gets")
    if keeps: return "0 keeps main's grant"
    runs = next((p["id"] for p in q if p["id"] == "a"), q[0]["id"]); top = max(p["age"] for p in q); head = runs if h["entered"]["head"] else next(p["id"] for p in q if p["age"] == top); pair = {head} | {p["id"] for p in q if p.get("spouse") == head}
    grown = any(p["id"] not in pair and (p["age"] >= 19 or p["age"] == 18 and not p.get("student")) for p in q)
    if loss: return "1 a loss that goes, support received" if any(p.get("gets") for p in q) else "2 a loss that goes, another adult without income" if grown else "3 a loss that goes, one adult or a couple"
    if any(p.get("ssi") for p in q) and h["entered"]["ssi"] == "entered": return "4 somebody on SSI, a child with income or support" if any(own(p) and p["id"] not in pair and p["age"] < 18 for p in q) else "5 somebody on SSI"
    return "6 a grant below $10 that stops" if 0 < x < 10 and z == 0 else "7 support paid" if any(p.get("paid") for p in q) else "8 other"
news = C(); worst = collections.defaultdict(lambda: [0]); kinds = C(); far = collections.defaultdict(lambda: [0, None])
for h, m0, p0, n0 in zip(homes, got["main"], got["before"], got["now"]):
    sweep = h["part"] == "sweep"; ssi = [[s["1"]] * 6 + [s["11"]] * 6 for s in m0["ssi"]] if h["entered"]["ssi"] == "worked out" else None; t = true_home(h, ssi); other = one_unit(t); q = h["people"]; loss = any((p.get("business") or 0) < 0 and (p.get("wages") or 0) > 0 for p in q); keeps = kept(h)
    for m in {2026: (1, 11), 2024: (7, 8), 2023: (11,)}[h["year"]]:
        early = (h["year"], m) in ((2024, 7), (2023, 11)); law = lambda **how: old_mix(grown_counts(h) if how.get("ssi_size") else h) if early else sum(x[4] for x in by_law(t, (2026, m), how)[1] if x[3] != "RCA")
        x, p, z = (round(sum(r[g][str(m)] for g in ("tanf", "sfa")), 2) for r in (m0, p0, n0)); y = law(); gap = abs(z - y) - abs(x - y); k = (h["part"], f"{h['year']}-{m:02d}")
        c = table[k]; c["families"] += 1; c["right on both"] += cent(x, y) and cent(z, y); c["right only now"] += not cent(x, y) and cent(z, y); c["right only on main"] += cent(x, y) and not cent(z, y); c["right in neither"] += not cent(x, y) and not cent(z, y); c["nearer by $1"] += gap < -.995; c["further by $1"] += gap > .995; c["further, with a loss"] += gap > .995 and loss
        c["keeps main's grant next to a loss"] += bool(keeps); c["keeps, not main's amount"] += bool(keeps) and abs(x - z) > .006; c["kept only now"] += bool(keeps) and not kept_before(h); c["right before, not now"] += cent(p, y) and not cent(z, y); c["right now, not before"] += not cent(p, y) and cent(z, y); c["further than main before, not now"] += abs(p - y) > abs(x - y) + .995 and gap <= .995; c["right on main, wrong before, right now"] += cent(x, y) and cent(z, y) and not cent(p, y)
        if h["part"] in ("eighteen", "minors"):
            one = sum(x[4] for x in by_law(other, (2026, m))[1]) if other else y; near = lambda v: min(abs(v - y), abs(v - one)); new = news[(*k, h["kind"], "keeps main's" if keeps else "the loss goes")]; new["families"] += 1; new["moves by $1"] += abs(x - z) >= .995; new["right on both"] += cent(x, y) and cent(z, y); new["right only now"] += not cent(x, y) and cent(z, y); new["right only on main"] += cent(x, y) and not cent(z, y); new["further by $1"] += gap > .995
            new["one unit: right only now"] += other is not None and not cent(x, one) and cent(z, one); new["one unit: right only on main"] += other is not None and cent(x, one) and not cent(z, one); new["one unit: further by $1"] += other is not None and abs(z - one) - abs(x - one) > .995; new["further by $1, both readings"] += gap > .995 and abs(z - one) - abs(x - one) > .995
            new["before: right only on main"] += cent(x, y) and not cent(p, y); new["before: further by $1"] += abs(p - y) - abs(x - y) > .995; new["right before, not now"] += cent(p, y) and not cent(z, y); new["keeps, not main's amount"] += bool(keeps) and abs(x - z) > .006
            if gap > .995 and 12 * gap > worst[(h["part"], h["kind"])][0]: worst[(h["part"], h["kind"])][:] = [round(12 * gap), h["n"], k[1], "main", x, "before", p, "now", z, "law", y, "one unit", one, {a: b for a, b in h["entered"].items() if a in ("ids", "own", "head", "school")}, [{a: b for a, b in g.items() if (b or a == "pupil") and a != "hours"} for g in q]]
        if keeps:
            pr = price[(*k, keeps)]; pr["families"] += 1; pr["moves from the commit before"] += abs(p - z) > .006; pr["right before, not now"] += cent(p, y) and not cent(z, y); pr["right now, not before"] += not cent(p, y) and cent(z, y); pr["further than before by $1"] += abs(z - y) > abs(p - y) + .995; pr["nearer than before by $1"] += abs(z - y) < abs(p - y) - .995
            if cent(p, y) and 12 * abs(z - y) > dear[(k[0], keeps)][0]: dear[(k[0], keeps)][:] = [round(12 * abs(z - y)), h["n"], k[1], "main", x, "before", p, "now", z, "law", y, [{a: b for a, b in g.items() if b and a not in ("hours", "parents", "paid_for", "incapacitated")} for g in q]]
        kk = (*k, by_entries(h, x, z, loss, keeps)); c = kinds[kk]; c["families"] += 1; c["moves by $1"] += abs(x - z) >= .995; c["right on both"] += cent(x, y) and cent(z, y); c["right only now"] += not cent(x, y) and cent(z, y); c["right only on main"] += cent(x, y) and not cent(z, y); c["nearer by $1"] += gap < -.995; c["further by $1"] += gap > .995
        if 12 * gap > far[kk][0]: far[kk][:] = [round(12 * gap), h["n"]]
        why = None
        if gap > .995:
            for name, how in READ:
                v = law(**how) if not early or how == dict(ssi_size="anyone") else None
                if v is not None and abs(z - v) - abs(x - v) <= .995: why = name; break
            why = why or "OTHER"
            if loss and not keeps: why += " [a loss that goes]"
            reasons[(k[0], why)]["right on main" if cent(x, y) else "wrong on main"] += 1; year = round(12 * gap)
            if year > most[(k[0], why)][0]: most[(k[0], why)][:] = [year, h["n"], k[1]]
            rows.append((k[0], why, year, h["n"], k[1], h["kind"], "main", x, "before", p, "now", z, "law", y, h.get("care"), "told" if h.get("told") else "", {a: b for a, b in h["entered"].items() if a in ("ssi", "ids", "head", "school")}, [{a: b for a, b in g.items() if (b or a == "pupil") and a not in ("hours", "paid_for", "incapacitated")} for g in q]))
        # every home with a loss that goes and doesn't stay: how often is it right now, by kind
        if loss and not keeps:
            g = groups[(*k, h["kind"])]; g["families"] += 1; g["moves by $1"] += abs(x - z) >= .995; g["right on both"] += cent(x, y) and cent(z, y); g["right only now"] += not cent(x, y) and cent(z, y); g["right only on main"] += cent(x, y) and not cent(z, y); g["nearer by $1"] += gap < -.995; g["further by $1"] += gap > .995
show = lambda d: {a: b for a, b in d.items() if b}
print(len(mix), "mixed homes,", plain - len(mix), "families and", len(homes) - plain, "new ones"); [print("LOOK", *k, show(v)) for k, v in sorted(table.items())]; [print("PRICE", *k, show(v)) for k, v in sorted(price.items())]; [print("DEAREST", *k, *v) for k, v in sorted(dear.items())]
[print("GROUP", *k, show(v), "most a year", *far[k]) for k, v in sorted(kinds.items())]
[print("NEW", *k, show(v)) for k, v in sorted(news.items())]; [print("WORST", *k, *v) for k, v in sorted(worst.items())]
[print("LOSS THAT GOES", *k, show(v)) for k, v in sorted(groups.items())]; [print("REASON", *k, show(v), "most a year", *most[k]) for k, v in sorted(reasons.items())]
rows = [r for r in rows if r[0] in ("sweep", "mix")]; rows.sort(key=lambda r: (r[0], r[1], -r[2])); per = collections.Counter(); left = 120
for r in rows:
    per[r[:2]] += 1; right = abs(r[7] - r[13]) < .995
    if left and (right or per[r[:2]] <= (40 if "[a loss" in r[1] or r[1] == "OTHER" else 6)): left -= 1; print("ROW", *r)
