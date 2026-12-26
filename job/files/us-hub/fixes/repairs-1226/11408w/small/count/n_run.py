"""On a GitHub runner: the same made-up homes on main, at the commit before and now, with the lawful grant worked out apart. Only counts and at most 200 homes are printed; nothing else comes back."""
import collections, json, math, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from x_homes import families, refugees, no_status, true_home
from sweep_homes_wa import draw, DrawWa
from n_homes import near
from law_wa import by_law
D = pathlib.Path(os.environ["COUNTDIR"]); OUT = pathlib.Path("/w/n-out"); OUT.mkdir(parents=True, exist_ok=True); base = (D / "base").read_text().split()[0]; trees = {}
for name in ("main", "before", "now"):
    trees[name] = where = f"/w/n-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    if name != "main": subprocess.run([*git, "apply", str(D / f"{name}.patch")], check=True)
sweep = [dict(h, part="sweep", year=2026, told=False) for h in draw(12000)]; fam, drawn = families(3000)
def pupils(count, most=900000, seed=20261229):
    """From the ordinary draw: only families in which one adult pays support and somebody of 18 is in school, nobody on SSI, everybody with a status."""
    d = DrawWa(seed); out = []; n = 0
    while len(out) < count and n < most:
        h = d.home(f"p{n}"); n += 1; ps = h["people"]
        if h["kind"] == "parent and grown child" and h["entered"]["ssi"] == "entered" and any(q["age"] == 18 and q.get("student") for q in ps) and any(q.get("paid") for q in ps) and not any(q.get("ssi") or q.get("alien") or q.get("rental") for q in ps): out.append(dict(h, part="sweep", group="pupils", year=2026, told=False))
    return out, n
pup, many = pupils(1000)
homes = sweep + fam + refugees(2000) + no_status(600) + near(2000) + pup; (OUT / "homes.json").write_text(json.dumps(homes, separators=(",", ":")))
def start(name):
    tree = trees[name]; code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'n_child.py')!r}, run_name='__main__')"
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)
a, b = start("main"), start("now"); codes = {"main": a.wait()}; c = start("before"); codes["now"] = b.wait(); codes["before"] = c.wait()
for name, code in codes.items():
    if code: print(name, "code", code, (OUT / f"{name}.log").read_text()[-2500:])
if any(codes.values()): sys.exit(1)
got = {n: json.load(open(OUT / f"{n}.json")) for n in trees}; cent = lambda x, y: abs(x - y) < .995
STD = {2023: (417, 528), 2024: (450, 570)}; LIM = {2023: (834, 1056), 2024: (900, 1140)}; NEED = {2023: 3258, 2024: 3732}
def old(h):  # RCA before August 2024: WAC 388-450-0130(2) then, and 0106 and 0116 for a spouse without a status
    y = h["year"]; ps = h["people"]; n = len(ps); gross = sum(max(q.get("wages") or 0, 0) + max(q.get("business") or 0, 0) for q in ps); S = sum(min(q.get("paid") or 0, NEED[y]) for q in ps)
    rec = [q for q in ps if q.get("refugee") and not q.get("ssi")]
    if not rec or gross - S >= LIM[y][n - 1]: return 0
    I = gross / 2 + sum(q.get("other") or 0 for q in ps); alien = any(q.get("alien") for q in ps); less = STD[y][1] - STD[y][0] if alien else STD[y][0] if len(rec) < n else 0
    g = math.floor(STD[y][len(rec) - 1] - max(I - less - (S if not less or alien else 0), 0) + 1e-9); return g if g >= 10 else 0
def kind(h, x, z, ssi_now):
    ps = h["people"]; paid = any(q.get("paid") for q in ps); unmarried = len([q for q in ps if q["age"] >= 18 and not q.get("student")]) - (2 if any(q.get("spouse") for q in ps) else 1) > 0
    if ssi_now: return "somebody on SSI"
    if 0 < x < 10 and z == 0: return "a grant below $10 that stops"
    if paid and (unmarried or any(q.get("alien") or q.get("rental") for q in ps)): return "support paid, unit not clear"
    if paid: return "support paid by one adult or a couple"
    if any((q.get("business") or 0) < 0 for q in ps): return "business loss"
    return "care costs" if h.get("care") else "other"
table = collections.defaultdict(collections.Counter); worst = collections.defaultdict(lambda: [0, 0, ""]); lost, small, changed, newly = [], collections.Counter(), collections.defaultdict(collections.Counter), []; low = []; group = collections.Counter(); most = [0, ""]; cents = collections.defaultdict(list)
for h, m0, p0, n0 in zip(homes, got["main"], got["before"], got["now"]):
    ssi = [[s["1"]] * 6 + [s["11"]] * 6 for s in m0["ssi"]] if h["entered"]["ssi"] == "worked out" else None; t = true_home(h, ssi); rca = any(q.get("refugee") for q in h["people"]); on = any(any(q["ssi"]) if isinstance(q.get("ssi"), list) else q.get("ssi") for q in t["people"])
    months = {2026: (1, 11), 2024: (7, 8), 2023: (11,)}[h["year"]]; progs = ("rca",) if rca else ("tanf", "sfa")
    for m in months:
        law = old(h) if (h["year"], m) in ((2024, 7), (2023, 11)) else sum(x[4] for x in by_law(t, (2026, m))[1] if (x[3] == "RCA") == rca)
        x, p, z = (round(sum(r[g][str(m)] for g in progs), 2) for r in (m0, p0, n0)); part = "refugees" if h["part"] == "refugee" else h.get("group") or h["part"]; k = (part, f"{h['year']}-{m:02d}")
        for key in (k, *([(*k, h["kind"])] if part == "near" else [])):
            c = table[key]; c["right on both"] += cent(x, law) and cent(z, law); c["right only now"] += not cent(x, law) and cent(z, law); c["right only on main"] += cent(x, law) and not cent(z, law); c["right in neither"] += not cent(x, law) and not cent(z, law)
            if not cent(x, z): c["moves"] += 1; c["nearer"] += abs(z - law) < abs(x - law) - .005; c["further"] += abs(z - law) > abs(x - law) + .005
            c["further by $1 or more"] += abs(z - law) > abs(x - law) + .995; c["further than main, cents counted"] += abs(z - law) > abs(x - law) + .005
        row = (h["n"], k[1], h["kind"], "main", x, "before", p, "now", z, "law", law, h.get("care"), "told" if h.get("told") else "", [{a: b for a, b in q.items() if (b or a == "pupil") and a not in ("hours", "savings", "parents", "paid_for")} for q in h["people"]])
        if cent(x, law) and not cent(z, law) and part != "pupils": lost.append(row)
        gap = 12 * (abs(z - law) - abs(x - law)); st = [q["student"] for q in h["people"] if q["age"] == 18 and q.get("student")]
        if part in ("pupils", "near") and st and not cent(x, z): group[(part, k[1], "with a younger child" if any(q["age"] < 18 for q in h["people"]) else "only child", st[0], ("right" if cent(x, law) else "wrong") + " on main, " + ("right" if cent(z, law) else "wrong") + " now")] += 1
        if part == "pupils" and gap > most[0]: most[:] = [round(gap), row]
        if not cent(x, z) and .06 < gap < 11.9: cents[(part, k[1])].append((h["n"], x, z, law, round(gap, 2)))
        if gap > 11.9:
            w = worst[(part, kind(h, x, z, on))]; w[0] += 1
            if gap > w[1]: w[1:] = [round(gap), row]
            if part == "near": newly.append(row)
        if not abs(p - z) < .005: c = changed[k]; c["differs from the commit before"] += 1; c["nearer than before"] += abs(z - law) < abs(p - law) - .005; c["further than before"] += abs(z - law) > abs(p - law) + .005; c["right before, wrong now"] += cent(p, law) and not cent(z, law)
        if 0 < z < 9.995: small[(part, "main pays the same" if abs(x - z) < .006 else "main pays 0" if x < .005 else "main pays another amount")] += 1; (low.append(row) if abs(x - z) >= .006 else None)
        if 0 < p < 9.995: small[(part, "at the commit before", "main pays 0" if x < .005 else "main pays something")] += 1
print(len(sweep), "families of the sweep;", len(fam), "more out of", drawn, "drawn; 2600 refugee homes;", 2000, "who pay support and care near the limit; base", base)
for k in sorted(table): print("COUNT", *k, dict(table[k]))
for k in sorted(changed): print("CHANGED", *k, dict(changed[k]))
for k in sorted(small): print("BELOW $10", k, small[k])
for k in sorted(worst): print("FURTHER, home months and most a year", k, worst[k][0], worst[k][1])
print(len(pup), "families with a student of 18 whose parent pays support, out of", many, "drawn")
for k in sorted(group): print("STUDENT OF 18", *k, group[k])
print("STUDENT OF 18, largest step away", *most)
for k in sorted(cents): print("MOVES BY $1 OR MORE, FURTHER BY CENTS", k, len(cents[k]), cents[k][:4])
print("RIGHT ONLY ON MAIN", len(lost)); [print(*r) for r in lost[:12]]; print("their kinds", collections.Counter((r[2], "student " + str(next((q.get("student") for q in r[-1] if q.get("student")), None)), r[1]) for r in lost))
print("NOW BELOW $10 AND NOT MAIN'S AMOUNT", len(low)); [print(*r) for r in low[:20]]
print("FURTHER among the families near the limit, without a part-time student", len(newly)); [print(*r) for r in newly if not any(q.get("student") == "part" for q in r[-1])][:40]
print("WORST OF EACH KIND"); [print(k, *worst[k][2]) for k in sorted(worst)]
