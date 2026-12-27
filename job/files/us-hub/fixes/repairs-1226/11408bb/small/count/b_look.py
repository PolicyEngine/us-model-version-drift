"""On a GitHub runner: round bb's homes on main, at the commit before and now, one version at a time. Prints counts and at most 200 homes."""
import collections, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from b_homes import series, part_time
from law_wa import by_law
D = pathlib.Path(os.environ["COUNTDIR"]); OUT = pathlib.Path("/w/b-out"); OUT.mkdir(parents=True, exist_ok=True); base = (D / "base").read_text().split()[0]
homes = series() + part_time(1000) + [dict(h, n="q" + h["n"]) for h in part_time(3000, seed=20261602)]; (OUT / "homes.json").write_text(json.dumps(homes)); got = {}
for name in ("main", "before", "now"):
    where = f"/w/b-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    if name != "main": subprocess.run([*git, "apply", str(D / f"{name}.patch")], check=True)
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{where!r}]; sys.argv=['child',{where!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'b_child.py')!r}, run_name='__main__')"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, "code", r.returncode, r.stdout[-300:].replace("\n", "; "), r.stderr[-2500:] if r.returncode else "", flush=True)
    if r.returncode: sys.exit(1)
    got[name] = json.load(open(OUT / f"{name}.json"))
cent = lambda x, y: abs(x - y) < .995; T = collections.defaultdict(collections.Counter); rows = []; most = collections.defaultdict(float)
for h, x0, p0, z0 in zip(homes, got["main"], got["before"], got["now"]):
    big = h["n"].startswith("q")
    for m in (1, 11):
        x, p, z = x0[str(m)], p0[str(m)], z0[str(m)]
        for limit in ("unit", "wide") if "true" in h else ("",):
            y = h["law"] if "law" in h else sum(t[4] for t in by_law(h["true"], (2026, m), dict(limit=limit))[1] if t[3] != "RCA")
            gap = abs(z - y) - abs(x - y); keys = [(h["group"] + (" (3,000 more)" if big else ""), m, limit)]
            if "law" in h: keys.append((h["group"], m, h["kind"]))
            else: keys.append((h["group"] + (" (3,000 more)" if big else ""), m, limit, "counts" if z0["size"] >= len(h["rows"]) - sum(bool(r.get("receives_ssi")) for r in h["rows"]) else "not in the unit"))
            for k in keys:
                c = T[k]; c["homes"] += 1; c["right on both"] += cent(x, y) and cent(z, y); c["right only now"] += not cent(x, y) and cent(z, y); c["right only on main"] += cent(x, y) and not cent(z, y); c["right in neither"] += not cent(x, y) and not cent(z, y)
                c["nearer"] += gap < -.005; c["further"] += gap > .005; c["equal"] += abs(gap) <= .005; c["further by $1"] += gap > .995; c["now is main's grant"] += abs(x - z) < .006; c["before: right"] += cent(p, y); c["before: further than main by $1"] += abs(p - y) - abs(x - y) > .995; c["further than before by $1"] += abs(z - y) - abs(p - y) > .995
                most[k] = max(most[k], 12 * gap)
            if limit != "wide" and (gap > .995 or "law" not in h and cent(x, y) and not cent(z, y)): rows.append((h["group"], h["n"], h["kind"], m, limit, "main", x, "before", p, "now", z, "law", y, "further a year", round(12 * gap), h.get("care"), "told" if h.get("told") else "", {a: b for a, b in h.get("how", {}).items() if a != "cash"}, [{a: b for a, b in q.items() if (b or a == "pupil") and a not in ("hours", "paid_for", "incapacitated")} for q in h["true"]["people"]] if "true" in h else [r["employment_income_before_lsr"] / 12 for r in h["rows"]]))
print("base", base, len(homes), "homes")
for k, c in sorted(T.items(), key=str): print("COUNT", *k, {a: b for a, b in c.items() if b}, "most further a year", round(most[k]))
print("FURTHER BY $1 OR MORE, or right only on main:", len(rows)); seen = collections.Counter(); home = set()
rows.sort(key=lambda r: abs(r[8] - r[12]) - abs(r[10] - r[12])); print("worse than before by $1 or more:", len({r[1] for r in rows if abs(r[10] - r[12]) - abs(r[8] - r[12]) > .995}), "homes;", len({r[1] for r in rows}), "homes in all")
for r in rows:
    if r[1] in home or len(home) >= 110: continue
    home.add(r[1])
    seen[(r[0], r[4], r[3])] += 1
    if seen[(r[0], r[4], r[3])] <= 70: print("ROW", *r)
