"""On a GitHub runner: every home of the mixed draw that is further from the law than on main by $1 a month or more, with the reason. Prints counts and at most 200 rows."""
import collections, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from sweep_homes_wa import true_home
from n_mix import mixed, old_mix, kept
from law_wa import by_law
D = pathlib.Path(os.environ["COUNTDIR"]); OUT = pathlib.Path("/w/n-out"); OUT.mkdir(parents=True, exist_ok=True); base = (D / "base").read_text().split()[0]; trees = {}
for name in ("main", "now"):
    trees[name] = where = f"/w/n-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    if name != "main": subprocess.run([*git, "apply", str(D / f"{name}.patch")], check=True)
homes = mixed(4000) + [dict(h, n="n" + h["n"]) for h in mixed(6000, seed=20261403)]; (OUT / "homes.json").write_text(json.dumps(homes, separators=(",", ":"))); ps = []
for name, tree in trees.items():
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'n_child.py')!r}, run_name='__main__')"
    ps.append((name, subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)))
for name, p in ps:
    if p.wait(): print(name, (OUT / f"{name}.log").read_text()[-2500:]); sys.exit(1)
got = {n: json.load(open(OUT / f"{n}.json")) for n in trees}; reasons = collections.Counter(); rows = []; total = collections.Counter(); most = collections.defaultdict(lambda: [0, None]); by_month = collections.defaultdict(collections.Counter)
def grown_counts(h):  # the older rules with a grown child on SSI in the household size
    ps = [dict(q, age=17, student=None, other=0) if q["id"] == "s" else q for q in h["people"]]; return dict(h, people=ps)
for h, a, b in zip(homes, got["main"], got["now"]):
    t = true_home(h)
    for m in {2026: (1, 11), 2024: (7, 8), 2023: (11,)}[h["year"]]:
        early = (h["year"], m) in ((2024, 7), (2023, 11)); law = lambda **how: old_mix(grown_counts(h) if how.get("ssi_size") else h) if early else sum(x[4] for x in by_law(t, (2026, m), how)[1] if x[3] != "RCA")
        x, z = (round(sum(r[g][str(m)] for g in ("tanf", "sfa")), 2) for r in (a, b)); y = law(); gap = abs(z - y) - abs(x - y); total["family months"] += 1; total["right on main and now"] += abs(x - y) < .995 and abs(z - y) < .995; total["right only now"] += abs(x - y) >= .995 and abs(z - y) < .995; total["right only on main"] += abs(x - y) < .995 and abs(z - y) >= .995
        total["nearer by $1"] += gap < -.995; total["further by $1"] += gap > .995; total["kept"] += bool(kept(h)); total["kept and further by a cent"] += bool(kept(h)) and gap > .006
        c = by_month[f"{h['year']}-{m:02d}"]; c["families"] += 1; c["both"] += abs(x - y) < .995 and abs(z - y) < .995; c["now"] += abs(x - y) >= .995 and abs(z - y) < .995; c["main"] += abs(x - y) < .995 and abs(z - y) >= .995; c["neither"] += abs(x - y) >= .995 and abs(z - y) >= .995; c["nearer"] += gap < -.995; c["far"] += gap > .995; c["kept"] += bool(kept(h)); c["kept, not main's amount"] += bool(kept(h)) and abs(x - z) > .006
        if gap <= .995: continue
        fine = lambda v: abs(z - v) - abs(x - v) <= .995; q = h["people"]; loss = any((p.get("business") or 0) < 0 for p in q); care = h.get("care"); s = any(p["id"] == "s" for p in q)
        why = "a grown child on SSI: the deduction" if s and fine(law(ssi_size="anyone")) else "support that the state keeps" if not early and any(p.get("gets") for p in q) and fine(law(support="counts")) else "income of a child on SSI" if not s and any(p.get("ssi") and p["age"] < 18 and p.get("other") for p in q) else "both of these" if s and not early and fine(law(ssi_size="anyone", support="counts")) else "savings of somebody on SSI" if any(p.get("savings") for p in q) else None
        if not why and loss: why = "a loss left out next to " + ("a part-time student who works" if any(p.get("student") == "part" and p.get("wages") for p in q) else "a part-time student" if any(p.get("student") == "part" for p in q) else "care costs in January" if care and m == 1 else "somebody without a status" if any(p.get("alien") for p in q) else "an unmarried partner" if h["kind"].endswith("unmarried parents") else "something else")
        why = why or "OTHER"; reasons[(why, "right on main" if abs(x - y) < .995 else "wrong on main")] += 1; year = round(12 * gap)
        if year > most[why][0]: most[why][:] = [year, h["n"]]
        rows.append((why, year, h["n"], f"{h['year']}-{m:02d}", h["kind"], "main", x, "now", z, "law", y, care, "told" if h.get("told") else "", [{k: v for k, v in p.items() if v and k not in ("hours", "parents", "paid_for", "incapacitated")} for p in q]))
print(len(homes), "homes", dict(total)); [print("LOOK", k, dict(v)) for k, v in sorted(by_month.items())]; print("KEPT FAMILIES", sum(bool(kept(h)) for h in homes)); [print("REASON", *k, n) for k, n in sorted(reasons.items())]; [print("MOST", k, *v) for k, v in sorted(most.items())]
rows.sort(key=lambda r: (r[0], -r[1])); per = collections.Counter()
for r in rows:
    per[r[0]] += 1
    if r[0].endswith("something else") or r[0] in ("OTHER",) or r[8] and abs(r[6] - r[10]) < .995 or per[r[0]] <= 12: print("ROW", *r)
