"""compare.py <folder with main.json before.json now.json> <folder with homes.py>: dollars of SNAP a year against the hand rule."""
import collections, json, sys
sys.path.insert(0, sys.argv[2]); sys.dont_write_bytecode = True
import homes as H
N = ("main", "before", "now"); R = {n: json.load(open(f"{sys.argv[1]}/{n}.json")) for n in N}
T = 1.0      # a dollar a year counts as a difference
text = lambda h: h["state"] + (" no aid " if not h["aid"] else " ") + "; ".join(f"{p['role']} {p['age']}" + f" return {p['ret']}" * (p["ret"] > 0) + f" wages {p['wages']}" * bool(p["wages"]) + " noncompliant" * p["nc"] + "".join(f" {k}={v}" for k, v in p["more"].items() if k not in ("person_id", "parent_1_id", "parent_2_id")) for p in h["people"])
rows, moved = [], 0
SETS = lambda y: {"ordinary": H.ordinary(y, 700, 13285), "defaults": H.ordinary(y, 700, 13285)[:200], "ids": H.with_ids(H.ordinary(y, 700, 13285)[:250]), "named": H.named(y), "grant entered": H.tanf_entered(y), "aunts": H.aunts(y), "aunts, year as text": H.aunts(y), "fresh": H.ordinary(y, 500, "fresh"), "fresh, year as text": H.ordinary(y, 500, "fresh")[:100], "check": H.ordinary(y, 400, "check of 28 December")}
for y in (2025, 2026):
    for name, homes in SETS(y).items():
        r = {n: R[n][f"{y} {name}"] for n in N}; b = {n: R[n][f"{y} {name} | beside"] for n in N}
        stop = [n for n in N if isinstance(r[n]["snap"], str) or isinstance(b[n]["snap"], str)]
        if stop: print("STOP in", y, name, stop); continue
        for i, h in enumerate(homes):
            grants = [r[n]["tanf"][i] for n in N]
            if max(grants) - min(grants) > 0.01: print("GRANT DIFFERS", y, name, h["id"], grants)
            by = H.law_size(h["size"], y, grants[0]) if "size" in h else H.law(h, y, grants[0])
            rows.append({"y": y, "set": name, "h": h, "grant": grants[0], "law": by, **{n: r[n]["snap"][i] for n in N}, "beside": {n: b[n]["snap"][i] for n in N}})
print(len(rows), "homes and years;", sum(r["set"] in ("ordinary", "fresh", "check") for r in rows), "drawn ones;", sum(r["law"] is None for r in rows), "without a hand amount")


def table(title, key, some):
    print(f"\n## {title}\nkind | number | right on main, before, now | main -> before: nearer, further | main -> now | before -> now")
    groups = collections.OrderedDict((k, [r for r in some if key(r) == k]) for k in sorted({key(r) for r in some})); groups["all"] = some
    for k, g in groups.items():
        g = [r for r in g if r["law"] is not None]; cells = []
        for a, b in (("main", "before"), ("main", "now"), ("before", "now")):
            d = [abs(r[a] - r["law"]) - abs(r[b] - r["law"]) for r in g]; n, f = [x for x in d if x > T], [-x for x in d if x < -T]
            cells.append(f"nearer {len(n)} (most {max(n, default=0):,.0f}), further {len(f)} (most {max(f, default=0):,.0f})")
        print(k, "|", len(g), "|", *(sum(abs(r[n] - r["law"]) <= 12 for r in g) for n in N), "|", " | ".join(cells))


drawn = [r for r in rows if r["set"] in ("ordinary", "fresh", "check")]
table("The three draws", lambda r: r["set"], drawn)
table("Drawn homes, 2025 and 2026, by kind", lambda r: r["h"]["kind"], drawn)
table("Drawn homes by year", lambda r: r["y"], drawn)
table("Drawn homes on cash aid by age of the youngest child", lambda r: min(p["age"] for p in r["h"]["people"]), [r for r in drawn if r["h"]["kind"].startswith("cash aid") and r["grant"] > 0])
table("Drawn homes by state", lambda r: r["h"]["state"], drawn)
table("The other sets", lambda r: r["set"], [r for r in rows if r["set"] not in ("ordinary", "fresh", "check")])
print("\n## Homes that must not move from before to now (no cash aid, adult alone, noncompliance entered, child under 14, no grant)")
still = [r for r in rows if (r["h"]["kind"] in ("no cash aid", "adult alone", "cash aid, noncompliance entered") and not (r["h"]["kind"].endswith("entered") and sum(p["role"] == "parent" for p in r["h"]["people"]) > 1)) or (not r["set"].startswith("aunts") and (r["grant"] <= 0 or min(p["age"] for p in r["h"]["people"]) < 14))]
bad = [r for r in still if abs(r["now"] - r["before"]) > 0.01]; print(len(still), "homes,", len(bad), "moved")
for r in bad[:20]: print("MOVED", r["y"], r["set"], r["h"]["id"], text(r["h"]), r["before"], r["now"], r["law"])
print("\n## Defaults of the website entered: differ from the same homes without them")
for n in N: print(n, sum(abs(a - b) > 0.01 for y in (2025, 2026) for a, b in zip(R[n][f"{y} ordinary"]["snap"][:200], R[n][f"{y} defaults"]["snap"])), "of 400")
print("\n## Does another household in the calculation change a result?")
for n in N:
    d = [r for r in rows if abs(r[n] - r["beside"][n]) > 0.01]; print(n, len(d), "of", len(rows))
    for r in d[:8]: print("   ", r["y"], r["set"], r["h"]["id"], text(r["h"]), r[n], r["beside"][n], "law", r["law"])
for y in (2025, 2026):
    for n in N:
        a = R[n][f"{y} named | alone"]["snap"]; d = [(h["id"], x, z) for h, x, z in zip(H.named(y), a, R[n][f"{y} named"]["snap"]) if abs(x - z) > 0.01]; print("alone and together differ", y, n, d)
print("\n## Further from the law now than on main")
far = [r for r in rows if r["law"] is not None and abs(r["now"] - r["law"]) > abs(r["main"] - r["law"]) + T]; print(len(far))
for r in far[:60]: print("FAR", r["y"], r["set"], r["h"]["kind"], "|", text(r["h"]), f"| grant {r['grant']:.0f} | main {r['main']:,.0f} before {r['before']:,.0f} now {r['now']:,.0f} law {r['law']:,.0f}")
print("\n## Not right now (more than $12 off), by set and kind")
off = [r for r in rows if r["law"] is not None and abs(r["now"] - r["law"]) > 12]; print(len(off), collections.Counter((r["set"], r["h"]["kind"], r["h"]["state"]) for r in off).most_common(40))
seen = collections.Counter()
for r in off:
    k = (r["set"], r["h"]["kind"], r["h"]["state"]); seen[k] += 1
    if seen[k] <= 2: print("OFF", r["y"], r["set"], r["h"]["kind"], "|", text(r["h"]), f"| grant {r['grant']:.0f} | main {r['main']:,.0f} before {r['before']:,.0f} now {r['now']:,.0f} law {r['law']:,.0f}")
print("\n## Named homes, grants entered and aunts: main, before, now, law")
for r in rows:
    if r["set"] in ("named", "aunts", "aunts, year as text") or (r["set"] == "grant entered" and r["y"] == 2026): print(r["y"], r["set"], "|", r["h"]["id"], "|", f"grant {r['grant']:.2f} |", *(f"{r[n]:,.0f}" for n in N), "|", "no hand amount" if r["law"] is None else f"{r['law']:,.0f}")
print("\n## Every state: snap before and now, and Medicaid")
for y in (2026, 2027):
    a, b = R["before"][f"{y} states"], R["now"][f"{y} states"]; m = R["main"][f"{y} states"]
    if any(isinstance(x[k], str) for x in (a, b, m) for k in x): print(y, "STOP", {k: x[k] for x in (a, b, m) for k in x if isinstance(x[k], str)}); continue
    print(y, "homes whose SNAP rises:", sum(q > p + 0.01 for p, q in zip(a["snap"], b["snap"])), "falls:", sum(q < p - 0.01 for p, q in zip(a["snap"], b["snap"])), "of", len(b["snap"]), "| on cash aid:", sum(t > 0 for t in b["tanf"]), "| people whose Medicaid eligibility differs, before and now:", sum(p != q for p, q in zip(a["is_medicaid_eligible"], b["is_medicaid_eligible"])), "main and now:", sum(p != q for p, q in zip(m["is_medicaid_eligible"], b["is_medicaid_eligible"])), "of", len(b["is_medicaid_eligible"]))
for s in ("NE", "CA", "IA", "NY"): print("alone", s, *(f"{n} {R[n][f'2026 alone {s}']}" for n in N), sep=" | ")
print("\n## Charts: points on the chart, the same as single results")
for y in (2025, 2026):
    for k in R["now"][f"{y} charts"]: print(y, k, *(f"{n} {R[n][f'{y} charts'][k]}" for n in N), sep=" | ")
print("\n## Time:", {n: {k: round(v, 1) for k, v in json.load(open(f"{sys.argv[1]}/{n}-clock.json")).items()} for n in N})
