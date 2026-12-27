"""On a GitHub runner: made-up homes on main and with the change, one version at a time, against the lawful grant worked out apart from the model. Prints counts and at most 200 homes. Then main's own two checks of the change's formulas."""
import collections, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from homes import random_homes, student_homes, part_time_homes
from sweep_homes_wa import true_home
from law_wa import by_law
D = pathlib.Path(os.environ["COUNTDIR"]); OUT = pathlib.Path("/w/c-out"); OUT.mkdir(parents=True, exist_ok=True); base = (D / "base").read_text().split()[0]
pupils, drawn = student_homes(); homes = random_homes() + pupils + part_time_homes(); (OUT / "homes.json").write_text(json.dumps(homes)); named = json.loads((D / "named.json").read_text()); got = {}
for name in ("main", "now"):
    where = f"/w/c-{name}"; git = ["git", "-C", where, "-c", "user.name=check", "-c", "user.email=check@example.com"]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    if name == "now":
        subprocess.run([*git, "apply", "--index", str(D / "now.patch")], check=True); tree = subprocess.run([*git, "write-tree"], check=True, capture_output=True, text=True).stdout.strip(); print("tree", tree, "is the commit's tree:", tree == (D / "tree").read_text().split()[0]); subprocess.run([*git, "commit", "-q", "-m", "the change on main"], check=True)
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{where!r}]; sys.argv=['child',{where!r},{str(OUT / 'homes.json')!r},{str(D / 'named.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(HERE / 'child.py')!r}, run_name='__main__')"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, "code", r.returncode, r.stdout[-600:].replace("\n", "; "), r.stderr[-2500:] if r.returncode else "", flush=True)
    if r.returncode: sys.exit(1)
    got[name] = json.load(open(OUT / f"{name}.json"))
print("base", base, "commit", (D / "commit").read_text().split()[0], "|", len(homes), "homes;", drawn, "drawn for the", len(pupils), "with a student of 18 to 20"); bad = 0
for c, x, z in zip(named, got["main"]["named"], got["now"]["named"]):
    fits = lambda have, want: all(abs(have[v][m] - want[v][m]) <= .011 for v in want for m in want[v]); ok = fits(x, c["main"]), fits(z, c["now"]); bad += not all(ok); print("NAMED", "ok  " if all(ok) else "LOOK", c["name"], "| main", x, "" if ok[0] else f"WANTED {c['main']}", "| now", z, "" if ok[1] else f"WANTED {c['now']}")
print("NAMED HOMES", len(named), "of which", bad, "not as by hand")
cent = lambda x, y: abs(x - y) < .995; T = collections.defaultdict(collections.Counter); rows = []; most = collections.defaultdict(lambda: [0, 0, 0]); moved = collections.defaultdict(set)
for h, m0, n0 in zip(homes, got["main"]["homes"], got["now"]["homes"]):
    true = h["true"] if "true" in h else true_home(h, [[s["1"]] * 6 + [s["11"]] * 6 for s in m0["ssi"]] if h["entered"]["ssi"] == "worked out" else None)
    student = next((q for q in true["people"] if q["age"] == 18 and q.get("student") == "part"), None)
    for m in (1, 11):
        x, z = m0[str(m)], n0[str(m)]
        for limit in ("wide", "unit"):
            y = float(sum(t[4] for t in by_law(true, (2026, m), dict(limit=limit))[1] if t[3] != "RCA")); gap = abs(z - y) - abs(x - y); out = n0["size"] < m0["size"]; keys = [(h["group"], m, limit), ("ALL", m, limit)]
            if student: keys.append((h["group"], m, limit, "the student leaves the unit" if out else "the student still counts"))
            for k in keys:
                c = T[k]; c["homes"] += 1; c["right on main"] += cent(x, y); c["right now"] += cent(z, y); c["right only on main"] += cent(x, y) and not cent(z, y); c["right only now"] += not cent(x, y) and cent(z, y); c["moves"] += abs(x - z) >= .006
                c["nearer"] += gap < -.005; c["further"] += gap > .005; c["nearer by $1"] += gap < -.995; c["further by $1"] += gap > .995; c["$ nearer a month"] += max(-gap, 0); c["$ further a month"] += max(gap, 0); c["$ off on main"] += abs(x - y); c["$ off now"] += abs(z - y); c["too high now"] += z > y + .995; c["too low now"] += z < y - .995
                most[k][0] = max(most[k][0], 12 * -gap); most[k][1] = max(most[k][1], 12 * gap); most[k][2] = max(most[k][2], abs(12 * (z - x)))
            if limit == "wide" and gap > .005: rows.append((round(12 * gap), h["group"], h["n"], h["kind"], m, "main", x, "now", z, "law", y, "size", m0["size"], n0["size"], h.get("care"), "told" if h.get("told") else "", {a: b for a, b in (h.get("how") or h.get("entered")).items() if a != "cash"}, [{a: b for a, b in q.items() if (b or a == "pupil") and a not in ("hours", "paid_for", "incapacitated", "savings")} for q in true["people"]]))
            if abs(x - z) >= .006: moved[h["group"]].add(h["n"])
for k, c in sorted(T.items(), key=str): print("COUNT", *k, {a: round(b, 2) for a, b in c.items() if b}, "| most a year: nearer", round(most[k][0]), "further", round(most[k][1]), "any move", round(most[k][2]))
print("HOMES THAT MOVE", {k: len(v) for k, v in moved.items()}); kinds = collections.Counter((r[1], r[3], r[4]) for r in rows); print("FURTHER", len(rows), "home-months"); [print("KIND", *k, n) for k, n in sorted(kinds.items(), key=str)]
seen = set(); rows.sort(key=lambda r: -r[0])
for r in rows:
    if r[2] not in seen and len(seen) < 120: seen.add(r[2]); print("ROW", *r)
where = "/w/c-now"; code = lambda words: f"import sys, os; sys.path[:0] = [{CORE!r}, {where!r}]; os.chdir({where!r}); sys.argv = ['policyengine-core', *{words!r}, '--base-ref', 'HEAD^1']\nfrom importlib.metadata import distribution\nd = distribution('policyengine-core'); print('core', d.version, 'base', {base!r}, flush=True)\nsys.exit(next(e for e in d.entry_points if e.name == 'policyengine-core').load()())"
checks = 0
for words in (["rules", "guard"], ["check-formulas"]):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code(words)], capture_output=True, text=True); print("#####", *words, "code", r.returncode); print((r.stdout + r.stderr)[-3500:], flush=True); checks |= bool(r.returncode)
print("SUMMARY: named homes", "LOOK" if bad else "as by hand", "| formula checks", "FAILED" if checks else "passed")
