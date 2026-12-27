"""One step in one tree: argv = tree, folder, step (draw | calc | tell), name, shard, shards."""
import json, os, pickle, sys, time
import numpy as np

TREE, F, STEP, NAME, SHARD, SHARDS = *sys.argv[1:5], int(sys.argv[5]), int(sys.argv[6])
sys.path.insert(0, F)
import fz
from policyengine_us import Simulation

for n in ("section_911_excluded_income", "foreign_earned_income_exclusion", "medicaid_magi", "mt_tanf_immigration_status_eligible_person"):
    if n not in fz.OUT:
        fz.OUT.append(n)
FOUND = [f"mt-{i}" for i in range(5)] + ["aim-456", "aim-458"]
OTHERS = [f"common-{i}" for i in range(24)] + [f"aim-{i}" for i in (3, 36, 69, 102, 150, 201, 252, 300, 351, 402)] + ["oh-0", "oh-1", "ltss-0", "ltss-1", "ltss-2", "ltss-3"]
EXAMPLES = {
    f"Montana, parent granted asylum, arrived {y}, wages {w}{'' if n is None else f', reported {n} years'}": ("2026", {
        "people": {"parent": {"age": 28, "employment_income": w, "immigration_status": "ASYLEE", "mt_tanf_us_entry_date": f"{y}-01-01", "weekly_hours_worked_before_lsr": 40.0, **({} if n is None else {"years_since_us_entry": n})},
                   "child": {"age": 10, "employment_income": 0, "is_tax_unit_dependent": True}},
        "tax_units": [(["parent", "child"], {})], "state": "MT"})
    for y, w, n in ((2014, 0, None), (2014, 3400, None), (2014, 6000, None), (2021, 3400, None), (2014, 3400, 2), (2014, 3400, 8), (2014, 3400, 5))}
def abroad(state, wages, children, total, name="foreign_earned_income_exclusion", other=None):
    people = {"parent": {"age": 40, "employment_income": wages}, **{f"child{i}": {"age": 6 + i, "employment_income": 0, "is_tax_unit_dependent": True} for i in range(children)}}
    units = [(list(people), {name: total})]
    if other is not None:
        people["brother"] = {"age": 35, "employment_income": other}
        units.append((["brother"], {}))
    return "2026", {"people": people, "tax_units": units, "state": state}
EXAMPLES |= {
    "Texas, wages 30,000, exclusion 60,000, one child": abroad("TX", 30000, 1, 60000),
    "Florida, wages 9,000, exclusion 60,000, one child": abroad("FL", 9000, 1, 60000),
    "California, wages 90,000, exclusion 60,000, two children": abroad("CA", 90000, 2, 60000),
    "Texas, the same with Form 2555 lines 45 and 50 entered": abroad("TX", 30000, 1, 60000, "section_911_excluded_income"),
    "Texas, the same with a brother on his own return": abroad("TX", 30000, 1, 60000, other=20000),
}
SEE = ["household_net_income", "mt_tanf", "snap", "section_911_excluded_income", "medicaid_magi", "refundable_ctc", "aca_ptc", "income_tax"]


def example(year, home, fill):
    everyone = list(home["people"])
    s = {"people": {p: {k: {year: x} for k, x in d.items()} for p, d in home["people"].items()},
         "tax_units": {f"unit{i}": {"members": m, **{k: {year: x} for k, x in d.items()}} for i, (m, d) in enumerate(home["tax_units"])},
         "households": {"household": {"members": everyone, "state_name": {year: home["state"]}}}, "spm_units": {"spm": {"members": everyone}}, "families": {"family": {"members": everyone}},
         "marital_units": {f"marital{i}": {"members": [p]} for i, p in enumerate(everyone)}}
    if fill:
        for plural, group in s.items():
            for entries in group.values():
                for n, x in fz.FILL[plural].items():
                    if n in fz.ALL and n not in entries:
                        entries[n] = {year: x}
    try:
        sim = Simulation(situation=s)
    except Exception as e:
        return f"REFUSED {type(e).__name__}: {str(e)[:90]}"
    return {n: (lambda x: x if isinstance(x, str) else [round(float(y), 2) for y in x])(fz.calc(sim, n, year)) for n in SEE}


if STEP == "draw":
    out = []
    for tag in FOUND + OTHERS:
        kind, number = tag.rsplit("-", 1)
        label, year, homes, names = fz.pool(kind, int(number))
        out.append(dict(tag=tag, label=label, year=year, homes=homes, names=names))
    assert all(p["label"] == "tools/section_911.py" for p in out if p["tag"] in ("aim-456", "aim-458")), [(p["tag"], p["label"]) for p in out]
    print("drawn:", len(out), "pools,", sum(len(p["homes"]) for p in out), "homes", {p["tag"]: p["label"].split("/")[-1] for p in out if p["tag"].startswith("aim")}, flush=True)
    json.dump(out, open("/w/homes.json", "w"))
elif STEP == "calc":
    pools, t, results = json.load(open("/w/homes.json")), time.time(), {}
    for p in pools[SHARD::SHARDS]:
        homes = [(tag, home) for tag, home in p["homes"]]
        results[p["tag"]] = [fz.run(homes, p["year"], fill)[0] for fill in (frozenset(), fz.ALL)]
        print(NAME, SHARD, p["tag"], round(time.time() - t), "s", flush=True)
    if SHARD == 0:
        results["examples"] = {n: [example(y, h, fill) for fill in (False, True)] for n, (y, h) in EXAMPLES.items()}
    pickle.dump(results, open(f"/w/{NAME}-{SHARD}.pkl", "wb"))
else:
    pools = {p["tag"]: p for p in json.load(open("/w/homes.json"))}
    R = {}
    for at in ("main", "now"):
        R[at] = {}
        for i in range(SHARDS):
            R[at] |= pickle.load(open(f"/w/{at}-{i}.pkl", "rb"))
    def homes_that_differ(a, b, homes, only=None):
        d = fz.compare(a, b)
        return {fz.owner(None, n, homes, int(i)) if not isinstance(x, str) else -1 for n, x in d.items() if only is None or n in only for i in (x if not isinstance(x, str) else [0])}
    def add(kind, tags):
        n = dict.fromkeys(("homes", "main: another amount once filled", "now: another amount once filled", "moved, entries only (any output)", "moved, filled (amounts)", "moved, filled (any output)"), 0)
        for tag in tags:
            p = pools[tag]; homes = p["homes"]
            (mb, mf), (nb, nf) = R["main"][tag], R["now"][tag]
            n["homes"] += len(homes)
            for key, a, b, only in (("main: another amount once filled", mb, mf, fz.PAID), ("now: another amount once filled", nb, nf, fz.PAID), ("moved, entries only (any output)", mb, nb, None), ("moved, filled (amounts)", mf, nf, fz.PAID), ("moved, filled (any output)", mf, nf, None)):
                n[key] += len(homes_that_differ(a, b, homes, only))
        print("COUNT", kind, json.dumps(n), flush=True)
    add("Montana pools", FOUND[:5]); add("foreign income pools", FOUND[5:]); add("other homes", OTHERS)
    # the law, worked out here from the entries alone
    import datetime
    def later(day, years):
        return day.replace(year=day.year + years)
    tally = {}
    for tag in FOUND[:5]:
        p = pools[tag]; dec = datetime.date(int(p["year"]), 12, 1); want = []
        for _, h in p["homes"]:
            for x in h["people"].values():
                entry = datetime.date.fromisoformat(x["mt_tanf_us_entry_date"])
                want.append(entry <= dec and (dec >= later(entry, 5) if x["immigration_status"] == "LEGAL_PERMANENT_RESIDENT" else dec < later(entry, 7)))
        for at in ("main", "now"):
            for fill in (0, 1):
                got = np.asarray(R[at][tag][fill]["mt_tanf_immigration_status_eligible_person"]).astype(bool)
                k = (at, "filled" if fill else "entries only")
                a, b = tally.get(k, (0, 0)); tally[k] = (a + int((got == np.array(want)).sum()), b + len(want))
    print("LAW Montana, people whose December eligibility is that of their dates:", {f"{a}, {f}": f"{x} of {y}" for (a, f), (x, y) in tally.items()}, flush=True)
    tally = {}
    for tag in FOUND[5:]:
        p = pools[tag]
        ent = [h.get("tax_units", {}) for _, h in p["homes"]]
        total = np.array([e.get("section_911_excluded_income", e.get("foreign_earned_income_exclusion", 0)) for e in ent], float)
        anyx = np.array([max(e.get("section_911_excluded_income", 0), e.get("foreign_earned_income_exclusion", 0)) > 0 for e in ent])
        print("foreign", tag, p["year"], "entered", sorted({k for e in ent for k in e}), "homes with an amount", int(anyx.sum()))
        for at in ("main", "now"):
            for fill in (0, 1):
                r = R[at][tag][fill]
                ok = (np.abs(r["section_911_excluded_income"] - total) < .01 if "section_911_excluded_income" in r else True) & ((r["refundable_ctc"] == 0) | ~anyx)
                k = (at, "filled" if fill else "entries only")
                a, b = tally.get(k, (0, 0)); tally[k] = (a + int(np.sum(ok & np.ones(len(ent), bool))), b + len(ent))
    print("LAW foreign income, homes with no refund where an amount is entered (and the entered total, if compared):", {f"{a}, {f}": f"{x} of {y}" for (a, f), (x, y) in tally.items()}, flush=True)
    # the homes of the two kinds, one by one
    rows = []
    for tag in FOUND:
        p = pools[tag]; (mb, mf), (nb, nf) = R["main"][tag], R["now"][tag]
        for i in sorted(homes_that_differ(mb, mf, p["homes"], fz.PAID) - {-1}):
            v = [float(x["household_net_income"][i]) for x in (mb, mf, nb, nf)]
            same_now = i not in homes_that_differ(nb, nf, p["homes"], fz.PAID); same_blank = i not in homes_that_differ(mb, nb, p["homes"])
            rows.append((tag, i, same_now, same_blank, *v))
    for kind, tags in (("Montana", FOUND[:5]), ("foreign income", FOUND[5:])):
        s = [r for r in rows if r[0] in tags]
        gap = [r[5] - r[4] for r in s]
        print("KIND", kind, "homes that the filled blanks move on main:", len(s), "| right now with the blanks filled:", sum(r[2] for r in s), "| unchanged without them:", sum(r[3] for r in s),
              "| net income on main, filled minus entries only: from", round(min(gap), 2), "to", round(max(gap), 2), "sum", round(sum(gap), 2), "| too much", sum(g > .01 for g in gap), "too little", sum(g < -.01 for g in gap),
              "| now, filled minus entries only: largest", round(max(abs(r[7] - r[6]) for r in s), 4), flush=True)
    for r in rows:
        print("ROW", r[0], r[1], "main", round(r[4], 2), "->", round(r[5], 2), "now", round(r[6], 2), "->", round(r[7], 2))
    for n in EXAMPLES:
        for at in ("main", "now"):
            a, b = R[at]["examples"][n]
            print("EX", n, "|", at, "| entries only", json.dumps(a), "| filled", json.dumps(b) if b != a else "the same", flush=True)
    others = [n for tag in FOUND + OTHERS for n, x in R["now"][tag][1].items() if isinstance(x, str) and not isinstance(R["main"][tag][1][n], str)]
    print("outputs that fail now and not on main:", sorted(set(others))[:10])
