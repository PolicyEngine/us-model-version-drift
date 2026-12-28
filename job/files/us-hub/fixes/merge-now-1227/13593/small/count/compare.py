"""Prints the comparison: compare.py <folder with main.json, earlier.json, new.json> <this folder>."""
import json, pathlib, sys
from collections import defaultdict

sys.dont_write_bytecode = True
F, HERE = pathlib.Path(sys.argv[1]), sys.argv[2]
sys.path.insert(0, HERE)
import homes as H  # noqa: E402

M, E, N = (json.loads((F / f"{x}.json").read_text()) for x in ("main", "earlier", "new"))
problems = []
couple = lambda r: sum(sum(x) for x in r["ct_ssp_person"][:r["pair"]])
months = lambda r: [round(sum(x[m] for x in r["ct_ssp_person"][:r["pair"]]), 2) for m in range(12)]
rest = lambda r: sum(sum(x) for x in r["ct_ssp_person"][r["pair"]:])
same = lambda a, b, name="ct_ssp_person": all(abs(x - y) <= 0.0051 for p, q in zip(a[name], b[name]) for x, y in zip(p, q))
far = []
def short(h):
    say = lambda p: ", ".join([f"{p['age']}", *([f"disabled"] if p["disabled"] else []), *([p["kin"]] if p["kin"] != "self" else []), *([f"SS {p['ss']:.0f}"] if p["ss"] else []), *([f"wages {p['wages']:.0f}"] if p["wages"] else []), *([f"rent {p['rent']:.0f}"] if p["rent"] else []), *([f"care {p['care'][0]}-{p['care'][-1]}"] if p["care"] else []), *(["boards"] if p["boards"] else [])])
    return f"{h['kind']}: " + " / ".join(say(p) for p in H.members(h)) + (f" / mortgage {h['mortgage']:.0f} {h['owner']} {h['mode']}" if h["mortgage"] else "") + (" / known" if h["known"] else "") + (" / joint rent" if h["rent_joint"] else "") + ("" if h["one_unit"] else " / own unit") + ("" if h["unrelated_entered"] else " / not entered")
def check(ok, text):
    if not ok: problems.append(text); print("PROBLEM", text)

print("## Named homes of 2026, a year: main, earlier commit, new commit, by law")
for (title, h, was, now, lawful), m, e, n in zip(H.named(), M["named"], E["named"], N["named"]):
    by = H.law(h) if lawful is None else lawful
    print(f"{title} | {couple(m):.2f} | {couple(e):.2f} | {couple(n):.2f} | {H.law(h):.2f}{'' if lawful is None or abs(H.law(h) - lawful) < 0.02 else f' (reading {lawful:.2f})'} | {H.told(h)}")
    if was is not None: check(abs(couple(m) - was) < 0.02, f"main isn't {was}: {title}")
    check(abs(couple(n) - now) < 0.02, f"new isn't {now}: {title}")
for i in (7, 10): print("   by month, January to December:", H.named()[i][0], "| main", months(M["named"][i]), "| new", months(N["named"][i]), "| by law", [round(x, 2) for x in H.by_month(H.named()[i][1])])

print("\n## Named homes before July 2022: main, earlier commit, new commit, by law (the reading's)")
for (title, h, was, old, lawful), m, e, n in zip(H.old_named(), M["old named"], E["old named"], N["old named"]):
    print(f"{title} | {couple(m):.2f} | {couple(e):.2f} | {couple(n):.2f} | {lawful:.2f}")
    check(abs(couple(m) - was) < 0.02 and abs(couple(n) - was) < 0.02, f"new or main isn't {was}: {title}"); check(abs(couple(e) - old) < 0.02, f"earlier isn't {old}: {title}")
print("   April to August 2022, couple on SSI: main", months(M["old named"][5])[3:8], "| earlier", months(E["old named"][5])[3:8], "| new", months(N["old named"][5])[3:8])

print("\n## Named homes of other years: main, earlier commit, new commit, by law")
for (title, h, was, now, lawful), m, e, n in zip(H.other_years(), M["other years"], E["other years"], N["other years"]):
    print(f"{title} | {couple(m):.2f} | {couple(e):.2f} | {couple(n):.2f} | {H.law(h):.2f} | by the rule with main's amounts {H.law(h, 'main'):.2f}")
    if was is not None: check(abs(couple(m) - was) < 0.02, f"main isn't {was}: {title}")
    if now is not None: check(abs(couple(n) - now) < 0.02, f"new isn't {now}: {title}")

print("\n## 2015 to 2022: does the needs amount move anybody?")
total, sides = defaultdict(int), defaultdict(lambda: defaultdict(float))
for year in H.HISTORY:
    rows, line = H.history(year), defaultdict(int)
    for h, m, e, n in zip(rows, M[f"history {year}"], E[f"history {year}"], N[f"history {year}"]):
        away = any(p["care"] or p["boards"] for p in H.members(h))
        k = "somebody away" if away else "ordinary"
        line[k + " homes"] += 1
        line["needs differ, new"] += not same(m, n, "ct_ssp_personal_needs_allowance"); line["needs differ, earlier"] += not same(m, e, "ct_ssp_personal_needs_allowance")
        if not same(m, n):
            line[k + " moved, new"] += 1
            line["moved without another shelter amount in that month"] += any(abs(a - b) > 0.0051 and abs(c - d) <= 0.0051 for w, x, y, z in zip(m["ct_ssp_person"], n["ct_ssp_person"], m["ct_ssp_shelter_allowance"], n["ct_ssp_shelter_allowance"]) for a, b, c, d in zip(w, x, y, z))
        if not same(m, e):
            line[k + " moved, earlier"] += 1
        low = couple(e) - couple(m)
        for which in ("law", "main"):
            lawful, a, b = H.law(h, which), couple(m), couple(n)
            t = sides[(which, year)]; t["homes"] += 1; t["main error"] += abs(a - lawful); t["new error"] += abs(b - lawful)
            if H.told(h) == "full": t["full"] += 1; t["full off"] += abs(b - lawful) > 1
            if abs(a - b) > 0.02:
                gain = abs(a - lawful) - abs(b - lawful); side = "nearer" if gain > .5 else "further" if gain < -.5 else "even"
                t[side] += 1; t[side + " $"] += abs(gain); t[side + " max"] = max(t[side + " max"], abs(gain))
                if side == "further" and which == "law": far.append((year, h, a, b, lawful))
        if not away and low < 0: line["$ lost by ordinary homes, earlier"] += round(-low)
    for a, b in line.items(): total[a] += b
    print(year, dict(line))
print("all years", dict(total))
check(total["needs differ, new"] == 0, "a needs amount before 2023 differs from main's"); check(total["ordinary moved, new"] == 0, "an ordinary home of 2015 to 2022 moves"); check(total["moved without another shelter amount in that month"] == 0, "a move without another shelter amount")

for (which, year), t in sorted(sides.items()):
    print(f"{year} | {'by law' if which == 'law' else 'by the rule with the amounts stored on main'} | {t['homes']:.0f} homes | nearer {t['nearer']:.0f} (${t['nearer $']:,.0f}, largest ${t['nearer max']:,.2f}) | further {t['further']:.0f} (${t['further $']:,.0f}, largest ${t['further max']:,.2f}) | even {t['even']:.0f} | average error main ${t['main error'] / t['homes']:,.2f}, new ${t['new error'] / t['homes']:,.2f} | every fact entered {t['full']:.0f}, of them off by over $1: {t['full off']:.0f}")
print("homes of 2015 to 2022 that end further from the law:", len(far))
for year, h, a, b, lawful in far[:60]: print(f"  FURTHER {year} | {a:.2f} | {b:.2f} | {lawful:.2f} | {H.told(h)} | {short(h)}")

print("\n## 2025 and 2026: earlier commit against new commit")
off = sum(not same(e, n) for k in N if k[:4] in ("2025", "2026") and "defaults" not in k for e, n in zip(E[k], N[k]))
print("homes whose amount differs in any month:", off); check(off == 0, "earlier and new differ in 2025 or 2026")

print("\n## Other households in the same calculation, homes alone, and the website's defaults: homes that differ in any month")
for label, r in (("main", M), ("earlier", E), ("new", N)):
    pairs = [(k, r[k], r[k + " beside"]) for k in r if k + " beside" in r]
    b = sum(not same(x, y) for _, p, q in pairs for x, y in zip(p, q)); t = sum(len(p) for _, p, _ in pairs)
    a = sum(not same(x, y) for x, y in zip(*r["alone"]))
    d, c = 0, 0
    for y in H.YEARS:
        which, got = r[f"{y} defaults"]; c += len(which); d += sum(not same(r[f"{y} ordinary"][i], g) for i, g in zip(which, got))
    print(f"{label}: beside another home {b} of {t}; alone {a} of {len(r['alone'][0])}; defaults entered {d} of {c}")
    if label == "new": check(b + a + d == 0, "another household or a default changes a result")

print("\n## Against the law. Nearer or further by more than $0.50 a year; $ a year")
losers, wrong = [], []
for which, note in (("law", "2025 with $535 off the income from January"), ("main", "2025 with the model's $409 to September")):
    table = defaultdict(lambda: defaultdict(float))
    for y in H.YEARS:
        for part, rows in (("ordinary", H.ordinary(y)), ("in care", H.in_care(y))):
            for i, (h, m, n) in enumerate(zip(rows, M[f"{y} {part}"], N[f"{y} {part}"])):
                lawful, a, b, told = H.law(h, which), couple(m), couple(n), H.told(h)
                for key in ((str(y), "ALL " + part), (str(y), h["kind"]), (str(y), "ALL"), ("both", "ALL " + part), ("both", "ALL"), ("both", "entries " + ("full" if told == "full" else "with a fact missing"))):
                    t = table[key]; t["homes"] += 1; t["main error"] += abs(a - lawful); t["new error"] += abs(b - lawful)
                    t["main off"] += abs(a - lawful) > 1; t["new off"] += abs(b - lawful) > 1
                    if abs(a - b) > 0.02:
                        gain = abs(a - lawful) - abs(b - lawful); side = "nearer" if gain > 0.5 else "further" if gain < -0.5 else "even"
                        t[side] += 1; t[side + " $"] += abs(gain); t[side + " max"] = max(t[side + " max"], abs(gain)); t["up"] += b > a; t["down"] += b < a
                if abs(a - b) > 0.02 and abs(b - lawful) > abs(a - lawful) + 0.5 and which == "law": losers.append((y, i, h, a, b, lawful, told))
                if told == "full" and abs(b - lawful) > 1 and (which == "main" or y == 2026) and which == ("law" if y == 2026 else "main"): wrong.append((y, i, h, a, b, lawful))
                if which == "law":
                    check(abs(rest(m) - rest(n)) < 0.02, f"a third person's own amount moves: {y} {part} {i}")
                    if part == "ordinary": check(abs(a - b) <= 0.02, f"an ordinary home moves: {y} {i} {h['kind']} {a} {b}")
    print(f"\n### {note}")
    for (y, kind), t in sorted(table.items(), key=lambda x: (x[0][0] != "both", x[0][0], not x[0][1].startswith("ALL"), x[0][1])):
        side = lambda w: f"{w} {t[w]:.0f} (${t[w + ' $']:,.0f}, largest ${t[w + ' max']:,.2f})"
        print(f"{y} | {kind} | {t['homes']:.0f} homes | {side('nearer')} | {side('further')} | even {t['even']:.0f} | up {t['up']:.0f} down {t['down']:.0f} | off the law by over $1: main {t['main off']:.0f}, new {t['new off']:.0f} | average error main ${t['main error'] / t['homes']:,.2f}, new ${t['new error'] / t['homes']:,.2f}")
print("\nhomes that end further from the law:", len(losers))
why = defaultdict(int)
for x in losers: why[x[6]] += 1
print("by the entries:", dict(why))
for y, i, h, a, b, lawful, told in losers[:200]: print(f"  FURTHER {y} {i} | {a:.2f} | {b:.2f} | {lawful:.2f} | {told} | {short(h)}")
print("homes with every fact entered whose new amount isn't the lawful one (2025 with the model's own amounts):", len(wrong))
for y, i, h, a, b, lawful in wrong[:40]: print(f"  OFF {y} {i} | {a:.2f} | {b:.2f} | {lawful:.2f} | {short(h)}")

print("\n## SNAP in 2026")
count = defaultdict(int)
for part in ("ordinary", "in care"):
    for m, n in zip(M[f"2026 {part}"], N[f"2026 {part}"]):
        s, c = n["snap"] - m["snap"], couple(n) - couple(m)
        count[f"{part}: supplement {'up' if c > .02 else 'down' if c < -.02 else 'same'}, SNAP {'up' if s > .5 else 'down' if s < -.5 else 'same'}"] += 1
print(dict(count))
print("\nSUMMARY: count", "with", len(problems), "problem(s): " + "; ".join(problems[:12]) if problems else "problems")
sys.exit(1 if problems else 0)
