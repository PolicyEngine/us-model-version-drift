"""homes.py SIDE OUT : made-up homes for two rules, calculated with the package on the path (SIDE is OLD or NEW), next to an own reckoning of the law."""
import json, math, random, sys
from policyengine_us import Simulation

SIDE, OUT = sys.argv[1:3]
GROUPS = ("people", "households", "tax_units", "spm_units", "families", "marital_units")


def build(homes, year):
    dated = lambda entries: {k: {str(year): v} for k, v in entries.items()}  # a plain value would only hold for the default year
    s = {g: {} for g in GROUPS}
    for i, h in enumerate(homes):
        names = [f"p{i}_{j}" for j in range(len(h["people"]))]
        s["people"].update(zip(names, map(dated, h["people"])))
        for g in ("households", "tax_units", "spm_units", "families"):
            s[g][f"{g}{i}"] = {"members": names, **dated(h.get(g, {}))}
        couple = h.get("couple", False)
        for k, u in enumerate([names[:2], *[[n] for n in names[2:]]] if couple else [[n] for n in names]):
            s["marital_units"][f"m{i}_{k}"] = {"members": u}
    return s


# ---------------------------------------------------------------- tips
ELEVEN = [102, 105, 107, 108, 109, 110, 301, 303, 806, 809, 810]
OTHERS = [101, 103, 104, 106, 302, 304, 401, 405, 501, 603, 803, 805, 206]


def tip_person(r):
    cents = lambda a, b: round(r.uniform(a, b), 2)
    p = {"code": r.choice(ELEVEN) if r.random() < .75 else 0 if r.random() < .15 else r.choice(OTHERS)}
    p["wages"] = cents(12_000, 95_000) if r.random() < .8 else cents(120_000, 150_000)
    p["excluded"] = r.random() < .4
    p["job"] = 0 if r.random() < .12 else round(min(p["wages"], r.choice([cents(200, 4_000), cents(2_000, 14_000), cents(12_000, 40_000)])), 2)
    own = r.random() < .4
    p["profit"] = cents(500, 20_000) if own else 0
    p["business"] = round(p["profit"] * r.choice([.2, .6, .9, 1, 1.4]), 2) if own and r.random() < .7 else 0
    p["consulting"] = cents(500, 15_000) if r.random() < .4 else 0
    net = (p["profit"] + p["consulting"]) * .9235
    p["half"] = net * .153 / 2 if net >= 400 else 0
    share = p["profit"] / (p["profit"] + p["consulting"]) if p["profit"] else 0
    p["limited"] = max(0, min(p["business"], p["profit"] - p["half"] * share))
    return p


def tip_entries(p, entry):
    e = {"age": 40, "employment_income": p["wages"], "self_employment_income": p["profit"], "sstb_self_employment_income": p["consulting"], "treasury_tipped_occupation_code": p["code"],
         "tip_income": round(p["job"] + p["business"], 2), "self_employment_tip_income": p["business"]}
    if p["consulting"] and p["business"]: e["reported_qualified_business_tips"] = round(p["limited"], 2)
    if entry == "true" and p["excluded"]: e["tipped_employer_is_sstb"] = True
    if entry == "false": e["tipped_employer_is_sstb"] = False
    return e


def tip_law(ps):
    ok = sum(((0 if p["excluded"] else p["job"]) + p["limited"]) if p["code"] else 0 for p in ps)
    magi = sum(p["wages"] + p["profit"] + p["consulting"] - p["half"] for p in ps)
    return max(0, min(25_000, ok) - 100 * math.floor(max(0, magi - (300_000 if len(ps) == 2 else 150_000)) / 1_000))


def tip_kind(ps):
    out = [p for p in ps if p["excluded"] and p["job"] and p["code"]]
    far = [p for p in ps if p["consulting"] and p["job"] and not p["excluded"] and p["code"] and p["code"] not in ELEVEN]
    k = "no excluded employer" if not out else ("couple, " if len(ps) == 2 else "single, ") + ("excluded employer and own business tips" if any(p["business"] for p in out) else "excluded employer with own consulting" if any(p["consulting"] for p in out) else "excluded employer alone")
    return k + (", allowed employer outside the 11 occupations beside own consulting" if far else "")


def tips(seed=1228, n=1_000):
    r = random.Random(seed); homes = []
    for i in range(n):
        ps = [tip_person(r) for _ in range(2 if r.random() < .4 else 1)]
        homes.append((2025 + i % 4, ps))
    return homes


def tip_run(homes, entry, extra=None):
    got = [None] * len(homes)
    for year in range(2025, 2029):
        some = [i for i, h in enumerate(homes) if h[0] == year]
        if not some: continue
        built = [{"people": [{**tip_entries(p, entry), **(extra(i, j) if extra else {})} for j, p in enumerate(homes[i][1])], "households": {"state_code": "TX"},
                  "tax_units": {"filing_status": "JOINT" if len(homes[i][1]) == 2 else "SINGLE"}, "couple": len(homes[i][1]) == 2} for i in some]
        sim = Simulation(situation=build(built, year))
        a, b = sim.calculate("tip_income_deduction", year), sim.calculate("income_tax", year)
        for k, i in enumerate(some): got[i] = (round(float(a[k]), 2), round(float(b[k]), 2))
    return got


# ---------------------------------------------------------------- Illinois
def il_home(r):
    while True:
        couple = r.random() < .35
        adults = [r.randint(24, 48) for _ in range(2 if couple else 1)]
        kids = sorted(r.sample(range(0, 18), r.choice([1, 2, 2, 3, 3, 4])))
        if kids[0] > 5: continue
        whose = [frozenset() if r.random() < .12 else frozenset([0]) if not couple else r.choice([frozenset([0]), frozenset([1]), frozenset([0, 1]), frozenset([0, 1])]) for _ in kids]
        if all(adults[a] - k >= 15 for k, w in zip(kids, whose) for a in w): break
    style = r.choice(["none", "none", "full"])
    count, reported = r.random() < .55, r.random() < .08
    ids = []
    for w in whose:
        away = 900 + r.randint(1, 5)
        if len(w) < 2 and r.random() < .5: ids.append((away, 0) if r.random() < .5 else (0, away))
        elif style == "none": ids.append((0, 0))
        elif len(w) == 2: ids.append((1, 2))
        elif len(w) == 1: ids.append((min(w) + 1, away))
        else: ids.append((away, away + 50))
    own = [[k for k, w in zip(kids, whose) if a in w] for a in range(len(adults))]
    first = [adults[a] - max(o) if o else None for a, o in enumerate(own)]
    return {"adults": adults, "kids": kids, "whose": whose, "ids": ids, "count": count, "own": own, "first": first, "reported": reported,
            "wages": round(r.choice([r.uniform(6_000, 40_000), r.uniform(20_000, 90_000)]), 2), "low": r.random() < .5}


def il_entries(h, number):
    base = 1_000 * (number + 1)
    name = lambda x: base + x if x else 0
    people = []
    for a, age in enumerate(h["adults"]):
        e = {"age": age, "person_id": base + a + 1, "is_tax_unit_head": a == 0, "is_tax_unit_spouse": a == 1, "employment_income": h["wages"] if a == 0 else 0}
        if h["count"]: e["own_children_in_household"] = len(h["own"][a])
        if h["reported"] and h["first"][a] is not None: e["il_isbe_reported_age_at_first_birth"] = h["first"][a]
        people.append(e)
    for k, (age, (x, y)) in enumerate(zip(h["kids"], h["ids"])):
        people.append({"age": age, "person_id": base + 10 + k, "parent_1_id": name(x), "parent_2_id": name(y)})
    return {"people": people, "households": {"state_code": "IL", "parent_has_less_than_high_school_education": h["low"]}, "spm_units": {"il_tanf": 0, "takes_up_tanf_if_eligible": False},
            "tax_units": {"filing_status": "JOINT" if len(h["adults"]) == 2 else "HEAD_OF_HOUSEHOLD"}, "couple": len(h["adults"]) == 2}


def il_law(h):
    teen = any(f is not None and f < 20 for f in h["first"])
    n = len(h["adults"]) + len(h["kids"]); line = 15_960 + 5_680 * (n - 1); w = h["wages"]
    points = 50 * (w <= line / 2) + 25 * (w <= line) + 10 * (w <= 2 * line) + 10 * (len(h["adults"]) == 1) + 25 * h["low"] + 10 * teen
    factors = (w <= line) + h["low"] + teen
    money = sum(13_379 * (k < 3 and points >= 50) + 8_500 * (3 <= k < 6 and (factors >= 2 or w <= line / 2)) for k in h["kids"]) * (w <= 4 * line)
    return teen, money


def il_kind(h):
    adult = "couple" if len(h["adults"]) == 2 else "one adult"
    oldest = h["ids"][-1]; w = h["whose"][-1]
    ids = "has no ids" if oldest == (0, 0) else "names only an absent parent" if 0 in oldest else "names two absent parents" if min(oldest) > 900 else "names a parent at home"
    linked = any(0 < x < 900 for pair in h["ids"][:-1] for x in pair)
    return f"{adult}, oldest child {'is nobody' + chr(39) + 's own here' if not w else 'own'}, {ids}, {'counts entered' if h['count'] else 'no counts'}{', a younger child is linked' if linked else ''}{', age reported' if h['reported'] else ''}"


def il_run(homes):
    sim = Simulation(situation=build([il_entries(h, i) for i, h in enumerate(homes)], 2026))
    flag = sim.calculate("il_isbe_was_teen_parent_at_first_birth", 2026)
    a, b = sim.calculate("il_pi", 2026, map_to="spm_unit"), sim.calculate("il_pfae", 2026, map_to="spm_unit")
    return [(bool(flag[i]), round(float(a[i]) + float(b[i]), 2)) for i in range(len(homes))]


def both_ways(seed=11416, n=1_000):
    """One adult, an oldest child of 8 to 17 whose ids name one absent parent only, no counts, no links.
    Census table CH-1 for 2026: 18.50 million children live with one parent, 2.70 million with neither."""
    r = random.Random(seed); homes = []
    while len(homes) < n:
        kid = r.randint(8, 17); own = r.random() < 18_500 / 21_200; grand = r.random() < .5
        gap = round(min(42, max(15, r.gauss(25, 5.5)))) if own else r.randint(38, 65) if grand else r.randint(5, 45)
        adult = kid + gap
        if adult < 18: continue
        kids = [kid]; whose = [frozenset([0]) if own else frozenset()]
        if r.random() < .5 and adult < 60:
            small = r.randint(0, 6)
            if adult - small >= 16: kids.insert(0, small); whose.insert(0, frozenset([0]))
        mine = [k for k, w in zip(kids, whose) if w]
        homes.append({"adults": [adult], "kids": kids, "whose": whose, "ids": [(0, 0)] * (len(kids) - 1) + [(901, 0)], "count": False, "own": [mine], "first": [adult - max(mine) if mine else None],
                      "reported": False, "wages": round(r.uniform(6_000, 60_000), 2), "low": r.random() < .3})
    return homes


out = {}
drawn = tips()
new = SIDE == "NEW"
out["tips"] = [{"kind": tip_kind(ps), "got": g[0], "tax": g[1], "law": round(tip_law(ps), 2)} for (y, ps), g in zip(drawn, tip_run(drawn, "true" if new else "blank"))]
out["blank"] = tip_run(drawn, "blank")
out["false"] = tip_run(drawn, "false" if new else "blank")
claim = lambda i, j: {"tip_income_deduction_occupation_requirement_met": (i + j) % 3 != 0}
out["entered"] = tip_run(drawn[:300], "blank" if not new else "true", claim)
out["excluded"] = [[p["excluded"] for p in ps] for y, ps in drawn[:300]]
sets = {"illinois": [il_home(random.Random(5_000 + i)) for i in range(1_200)], "both ways": both_ways()}
shown = {"adults": [35], "kids": [1, 4, 17], "whose": [frozenset([0])] * 3, "ids": [(0, 0), (0, 0), (901, 0)], "count": True, "own": [[1, 4, 17]], "first": [18], "reported": False, "wages": 19_000, "low": False}
sets["example"] = [shown, {**shown, "count": False}, {**shown, "ids": [(1, 0), (1, 0), (901, 0)]}, {**shown, "ids": [(1, 0), (1, 0), (901, 0)], "count": False}, {**shown, "ids": [(1, 0), (1, 0), (0, 0)], "count": False}]
for name, homes in sets.items():
    got = il_run(homes)
    out[name] = [{"kind": il_kind(h), "flag": g[0], "got": g[1], "law flag": il_law(h)[0], "law": il_law(h)[1], "own": bool(h["whose"][-1])} for h, g in zip(homes, got)]
json.dump(out, open(OUT, "w"))
