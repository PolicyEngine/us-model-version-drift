"""On a GitHub runner: invented homes stored in DATASETS (the county rule runs only there), at main, at the live change, with the row's lines and with the repair.
PROBEDIR holds base (a main commit on GitHub) and, for live, row and repair, NAME.patch (main -> main with that version joined) and NAME.tree. Each home stands alone, beside another home in both orders, and with its state stored as a FIPS code, a code, a name and a string. Writes rows.json."""
import collections, json, os, pathlib, random, subprocess, sys, time, traceback

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); W = pathlib.Path("/w/datasets"); W.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
SIDES = ("main", "live", "repair")
ENT = ("person", "household", "tax_unit", "spm_unit", "family", "marital_unit")
FIPS = {"NY": 36, "NJ": 34, "MS": 28, "CA": 6, "AL": 1, "TX": 48, "IL": 17, "AZ": 4, "FL": 12, "PA": 42, "GU": 66, "PR": 72}
NYC = {"36005": "BRONX_COUNTY_NY", "36047": "KINGS_COUNTY_NY", "36061": "NEW_YORK_COUNTY_NY", "36081": "QUEENS_COUNTY_NY", "36085": "RICHMOND_COUNTY_NY"}
OTHER = {"36059": "NASSAU_COUNTY_NY", "36001": "ALBANY_COUNTY_NY", "34013": "ESSEX_COUNTY_NJ", "34003": "BERGEN_COUNTY_NJ", "28049": "HINDS_COUNTY_MS", "28001": "ADAMS_COUNTY_MS", "28035": "FORREST_COUNTY_MS",
         "06037": "LOS_ANGELES_COUNTY_CA", "06001": "ALAMEDA_COUNTY_CA", "06073": "SAN_DIEGO_COUNTY_CA", "01113": "RUSSELL_COUNTY_AL", "48201": "HARRIS_COUNTY_TX", "17031": "COOK_COUNTY_IL", "04013": "MARICOPA_COUNTY_AZ", "12086": "MIAMI_DADE_COUNTY_FL", "42101": "PHILADELPHIA_COUNTY_PA", "72001": "ADJUNTAS_MUNICIPIO_PR"}
NAME = {**NYC, **OTHER}
STATE = lambda c: NAME[c][-2:]
FORMS = ("state_fips", "state_code", "state_name", "state_code_str")


def home(i, kind, people, county, state, year, truth, group="named", law=None, **more):
    """people: [(age, wages)], two of them file jointly. county: {year: code entered}. state: {year: state entered}. truth: the county where the home really is in the year."""
    agi = sum(w for _, w in people); in_city = truth in NYC
    credit = (125 if len(people) == 2 else 63) * (in_city and agi <= 250_000)   # IT-201, line 69, Table 1
    return dict(id=i, kind=kind, people=people, county=county, state=state, year=year, truth=truth, group=group, law={"nyc_school_tax_credit_fixed_amount": credit, **(law or {})}, **more)


def named():
    q = [(23, 7_800)]; c = [(36, 81_000), (34, 0)]; H = []
    def every(i, kind, people, county, state, year, truth, forms=FORMS, **m):
        for f in forms: H.append(home(f"{i}-{f}", kind, people, county, state, year, truth, form=f, **m))
    every("A1", "Queens in 2024, Mississippi entered only for 2025, 2024", q, {2024: "36081"}, {2025: "MS"}, 2024, "36081", beside="lives in Jackson, Mississippi, both years")
    every("A2", "the same home in 2025, after the move", q, {2024: "36081"}, {2025: "MS"}, 2025, "28049")
    every("A3", "couple in Brooklyn in 2024, New Jersey entered only for 2026, 2025", c, {2024: "36047"}, {2026: "NJ"}, 2025, "36047")
    for y in (2024, 2025, 2026, 2027): every(f"C1-{y}", f"Queens, both county and New York entered only for 2024, {y}", q, {2024: "36081"}, {2024: "NY"}, y, "36081")
    every("C2", "couple in the Bronx, both entered only for 2023, 2027", c, {2023: "36005"}, {2023: "NY"}, 2027, "36005")
    for y in (2024, 2025, 2026): every(f"D1-{y}", f"New Jersey entered for 2023, Queens county for 2024, {y}", q, {2024: "36081"}, {2023: "NJ"}, y, "36081")
    every("D2", "Newark in 2023 with its county, Queens county from 2025, 2025", q, {2023: "34013", 2025: "36081"}, {2023: "NJ"}, 2025, "36081")
    every("E1", "Queens until 2023, Mississippi entered for 2024, no present county, 2024", q, {2023: "36081"}, {2024: "MS"}, 2024, "28049")
    every("E2", "the same with both entered for 2024 (a county left over from before the move)", q, {2024: "36081"}, {2024: "MS"}, 2024, "28049")
    every("E3", "couple, the Bronx until 2024, New Jersey entered for 2025, 2025", c, {2024: "36005"}, {2025: "NJ"}, 2025, "34013")
    every("E4", "the couple of E3 a year later, nothing entered for 2026", c, {2024: "36005"}, {2025: "NJ"}, 2026, "34013")
    every("E5", "Los Angeles until 2023, Mississippi entered for 2024, no present county, 2024", q, {2023: "06037"}, {2024: "MS"}, 2024, "28001")
    every("E6", "Queens until 2023, California entered for 2024, no present county, 2024", q, {2023: "36081"}, {2024: "CA"}, 2024, "06001")
    every("E7", "Queens until 2023, Puerto Rico entered for 2024, no present county, 2024", q, {2023: "36081"}, {2024: "PR"}, 2024, "72001")
    every("E8", "Los Angeles until 2023, New York entered for 2024, no present county (input can't tell), 2024", q, {2023: "06037"}, {2024: "NY"}, 2024, "36061")
    every("G1", "Queens all the time, New York and the county entered for 2024, 2024", q, {2024: "36081"}, {2024: "NY"}, 2024, "36081")
    every("G2", "Queens until 2023, Nassau since, New York entered for both, county only for 2023 (input can't tell), 2024", q, {2023: "36081"}, {2023: "NY", 2024: "NY"}, 2024, "36059")
    every("G3", "Mississippi until 2023, Queens since, New York entered for 2024, no present county (input can't tell), 2024", q, {2023: "28049"}, {2024: "NY"}, 2024, "36081")
    every("G4", "moved within the year's entries: Queens county and Mississippi with the present county for 2025, 2025", q, {2024: "36081", 2025: "28049"}, {2024: "NY", 2025: "MS"}, 2025, "28049")
    H.append(home("N1", "Queens, no state entered anywhere, 2024", q, {2024: "36081"}, {}, 2024, "36081", form="state_fips"))
    H.append(home("N2", "couple in Staten Island, no state entered anywhere, 2026", c, {2024: "36085"}, {}, 2026, "36085", form="state_fips"))
    # A premium credit, by the published county premiums: 12 x 683.97 - 420 in Adams, 12 x 660.69 - 420 in Forrest County
    for t, a in (("28001", 7_787.64), ("28035", 7_508.28)):
        H.append(home(f"P-{t}", f"single, 40, $20,000, {NAME[t]}, last year's Alabama county entered, 2026", [(40, 20_000)], {2025: "01113"}, {2026: "MS"}, 2026, t, form="state_fips", law={"aca_ptc": a}))
        H.append(home(f"Q-{t}", f"the same with the present county entered, 2026", [(40, 20_000)], {2025: "01113", 2026: t}, {2026: "MS"}, 2026, t, form="state_fips", law={"aca_ptc": a}))
    return H


def pairs():
    """Homes in one dataset where one row's entry could move the other. Each row: county, state and string columns as stored, and what is right."""
    q = [(23, 7_800)]; c = [(36, 81_000), (34, 0)]; R = []
    def put(i, kind, year, *homes): R.append(dict(id=i, kind=kind, year=year, homes=homes))
    for people, t in ((q, ""), (c, "-couple")):
        put("B1" + t, "two Queens homes, state text NY on one, blank on the other", 2024, (people, {"county_fips__2024": "36081", "state_code_str__2024": "NY"}, "36081"), (people, {"county_fips__2024": "36081", "state_code_str__2024": ""}, "36081"))
        put("B2" + t, "a mover with state text MS beside a Queens home with a blank", 2024, (people, {"county_fips__2024": "36081", "state_code_str__2024": "MS"}, "28049"), (people, {"county_fips__2024": "36081", "state_code_str__2024": ""}, "36081"))
        put("B3" + t, "a Queens home with state text NY beside a home in Los Angeles with a blank", 2024, (people, {"county_fips__2024": "36081", "state_code_str__2024": "NY"}, "36081"), (people, {"county_fips__2024": "06037", "state_code_str__2024": ""}, "06037"))
        put("B10" + t, "text NY on a home with an old code of Los Angeles (now in Albany), beside a Queens home with a blank", 2024, (people, {"county_fips__2024": "06037", "state_code_str__2024": "NY"}, "36001"), (people, {"county_fips__2024": "36081", "state_code_str__2024": ""}, "36081"))
        put("B4" + t, "text NY on one row, FIPS code 28 on the other's, whose text is blank", 2024, (people, {"county_fips__2024": "36081", "state_code_str__2024": "NY", "state_fips__2024": 36}, "36081"), (people, {"county_fips__2024": "28049", "state_code_str__2024": "", "state_fips__2024": 28}, "28049"))
        put("B5" + t, "a Queens home whose state column holds the filler California, beside a home in Mississippi (input can't tell)", 2024, (people, {"county_fips__2024": "36081", "state_fips__2024": 6}, "36081"), (people, {"county_fips__2024": "28049", "state_fips__2024": 28}, "28049"))
        put("B6" + t, "a Queens home beside a home in Guam (FIPS code 66)", 2024, (people, {"county_fips__2024": "36081", "state_fips__2024": 36}, "36081"), (people, {"county_fips__2024": "66010", "state_fips__2024": 66}, "66010"))
        put("B7" + t, "a home that moved from Queens to Mississippi beside a home in Guam", 2024, (people, {"county_fips__2024": "36081", "state_fips__2024": 28}, "28049"), (people, {"county_fips__2024": "66010", "state_fips__2024": 66}, "66010"))
        put("B8" + t, "a Queens home (New York, 2024) beside a home that enters a new county for 2025", 2025, (people, {"county_fips__2024": "36081", "county_fips__2025": "36081", "state_fips__2024": 36}, "36081"), (people, {"county_fips__2024": "28049", "county_fips__2025": "06037", "state_fips__2024": 28}, "06037"))
        put("B9" + t, "state code NY for 2024 beside a code MS, both with their counties, two years later", 2026, (people, {"county_fips__2024": "36081", "state_code__2024": "NY"}, "36081"), (people, {"county_fips__2024": "28049", "state_code__2024": "MS"}, "28049"))
    return R


def draw():
    """The 120 random homes of the last run and 70 new ones, with a true history; what is entered is true for the year it is entered for."""
    H = []
    for n in range(190):
        if n in (0, 120): rng = random.Random(4207 if n == 0 else 90101)
        where = {}; here = rng.choice(list(NYC)) if rng.random() < .7 else rng.choice(list(OTHER))
        for y in range(2023, 2028):
            if y > 2023 and rng.random() < .45: here = rng.choice(list(NYC)) if rng.random() < .35 else rng.choice(list(OTHER))
            where[y] = here
        year = rng.choice((2024, 2025, 2026, 2027)); people = [(rng.randint(24, 70), rng.choice((7_800, 12_345, 20_000, 48_500, 81_000, 133_114, 249_999, 251_000)))] + ([(rng.randint(24, 70), 0)] if rng.random() < .4 else [])
        county = {y: where[y] for y in range(2023, 2028) if rng.random() < .35} or {2023: where[2023]}; state = {y: STATE(where[y]) for y in range(2023, 2028) if rng.random() < .65}
        H.append(home(f"R{n:03d}", f"{'couple' if len(people) == 2 else 'single'}, ${people[0][1]:,}, county entered {county}, state {state}, really in {NAME[where[year]]}", people, county, state, year, where[year], "random", form="state_fips", where=where))
    return H


def columns(h, form, states=None):
    """The dataset columns of a home: county and state as entered, the state in the given form."""
    out = {f"county_fips__{y}": c for y, c in h["county"].items()}
    for y, s in (h["state"] if states is None else states).items(): out[f"{form}__{y}"] = FIPS[s] if form == "state_fips" else s
    return out


def build(homes):
    """homes: [(people, columns)]. One row a person. A text column that a home doesn't have is blank on its rows."""
    import pandas as pd
    rows = []; p = m = 0; cols = {k for _, c in homes for k in c}
    for i, (people, c) in enumerate(homes, 1):
        for j, (age, wages) in enumerate(people):
            p += 1
            if j == 0: m += 1
            row = dict(person_id=p, household_id=i, tax_unit_id=i, spm_unit_id=i, family_id=i, marital_unit_id=m, age__2024=age, employment_income__2024=float(wages), household_weight__2024=1.0)
            for y in (2023, 2025, 2026, 2027): row[f"employment_income__{y}"] = float(wages); row[f"age__{y}"] = age
            for k in cols:
                if k in c: row[k] = c[k]
                elif k.startswith(("county_fips", "state_code_str")): row[k] = ""
                else: raise ValueError("a number column needs every home's own entry: " + k)
            rows.append(row)
    return pd.DataFrame(rows)


def calc(homes, year, wants):
    from policyengine_core.data import Dataset
    from policyengine_us import Microsimulation
    import numpy as np
    out = [{} for _ in homes]
    try: sim = Microsimulation(dataset=Dataset.from_dataframe(build(homes), time_period=2024))
    except Exception as e: return [{"STOP": f"{type(e).__name__}: {str(e)[:160]}"} for _ in homes]
    for v in wants:
        try: x = np.asarray(sim.calculate(v, year)); x = [float(a) if isinstance(a, (int, float, np.number)) else str(a) for a in x]
        except Exception as e: x = [f"STOP {type(e).__name__}: {str(e)[:120]}"] * len(homes)
        for o, a in zip(out, x): o[v] = a
    return out


CREDIT = "nyc_school_tax_credit_fixed_amount"
READS = ("county_str", "in_nyc", "in_la", "medicaid_rating_area", CREDIT, "household_net_income")


def codes():
    """{id: (kind, year, [homes], place of the home that is read, true county)}: a state code without a state, alone and beside others in both orders, this year's or last year's."""
    q = [(23, 7_800)]; K = {}
    C = lambda county, state, y=2024: (q, {f"county_fips__{y}": county, f"state_fips__{y}": state})
    for code in (3, 7, 14, 43, 52, 0, 57, 60, 66, 69, 78):
        for tag, county in (("Q", "36081"), ("M", "28049")):
            me = C(county, code)
            K[f"K{code}{tag}-alone"] = (f"{NAME[county]}, state code {code}", 2024, [me], 0, county)
            K[f"K{code}{tag}-nextyear"] = (f"{NAME[county]}, state code {code} for 2024, calculated for 2025", 2025, [me], 0, county)
            for other, o, t in (("MS", C("28049", 28), "28049"), ("Queens", C("36081", 36), "36081"), ("mover", C("36081", 28), "28049")):
                for order in ("beside", "after"):
                    g = [me, o] if order == "beside" else [o, me]; a = g.index(me)
                    K[f"K{code}{tag}-{other}-{order}"] = (f"{NAME[county]}, state code {code}, beside {other}", 2024, g, a, county)
                    K[f"K{code}{tag}-{other}-{order}-other"] = (f"the {other} home beside {NAME[county]} with state code {code}", 2024, g, 1 - a, t)
    for i, v in (("month-3", 3), ("month-28", 28)): K[i] = (f"Queens, state code {v} entered for June 2024 only", 2024, [(q, {"county_fips__2024": "36081", "state_fips__2024-06": v})], 0, "36081" if v == 3 else "28049")
    K["mix-name"] = ("Queens, state code 3, state name NY entered for the year too", 2024, [(q, {"county_fips__2024": "36081", "state_fips__2024": 3, "state_name__2024": "NY"})], 0, "36081")
    K["mix-string-mover"] = ("Queens, state code 3, state string MS entered for the year too", 2024, [(q, {"county_fips__2024": "36081", "state_fips__2024": 3, "state_code_str__2024": "MS"})], 0, "28049")
    return K


def child(tree, out):
    sys.path[:0] = [CORE, tree]
    import warnings; warnings.filterwarnings("ignore")
    t0 = time.time(); res = {}; limit = float(os.environ.get("CHILD_SECONDS", "6000")); every = ["county_str", CREDIT]
    N, R = named(), [] if tree.endswith("/row") else draw()   # the row's own lines only need the named homes and the pairs
    for h in N:
        extra = ["aca_ptc"] if "aca_ptc" in h["law"] else []
        res[h["id"]] = {"alone": calc([(h["people"], columns(h, h["form"]))], h["year"], every + extra + ["household_net_income"])[0]}
        # beside a home in Jackson, Mississippi, with entries of its own for the same years
        other = ([(45, 30_000)], {**{f"county_fips__{y}": "28049" for y in h["county"]}, **columns(dict(county={}, state={y: "MS" for y in h["state"]}), h["form"])})
        mine = (h["people"], columns(h, h["form"]))
        res[h["id"]]["beside"] = calc([mine, other], h["year"], every + extra)[0]; res[h["id"]]["after"] = calc([other, mine], h["year"], every + extra)[1]
    print(tree, len(N), "named homes after", round(time.time() - t0), "s", flush=True)
    for p in pairs():
        a = [(h[0], h[1]) for h in p["homes"]]; one = calc(a, p["year"], every + ["household_net_income"]); two = calc(a[::-1], p["year"], every)[::-1]
        for k, h in enumerate(a):
            keep = {c: v for c, v in h[1].items() if v != ""}   # alone: without the blank
            res[f"{p['id']}.{k + 1}"] = {"alone": calc([(h[0], keep)], p["year"], every)[0], "beside": one[k], "after": two[k]}
    print(tree, len(pairs()), "pairs after", round(time.time() - t0), "s", flush=True)
    for i, (_, y, g, a, _) in codes().items(): res[i] = {"codes": calc(g, y, READS)[a]}
    print(tree, len(codes()), "homes with a code without a state after", round(time.time() - t0), "s", flush=True)
    for n, h in enumerate(R):
        if time.time() - t0 > limit: print("TIME ran out at", h["id"], flush=True); break
        g = R[(n + 1) % len(R)]   # the neighbour has its own history, and its state entered for the same years (a number can't be blank)
        for f in FORMS:
            mine = (h["people"], columns(h, f)); other = (g["people"], {**{f"county_fips__{y}": c for y, c in g["county"].items()}, **columns(dict(county={}, state={y: STATE(g["where"][y]) for y in h["state"]}), f)})
            if f == "state_code_str": other = (g["people"], columns(g, f))   # text can be blank: the neighbour's own years
            res[f"{h['id']}-{f}"] = {"alone": calc([mine], h["year"], every)[0], "beside": calc([mine, other], h["year"], every)[0], "after": calc([other, mine], h["year"], every)[1]}
    G = collections.defaultdict(list)   # all together: homes whose state is entered for the same years stand in one dataset
    for h in R: G[h["year"], tuple(sorted(h["state"]))].append(h)
    for (y, _), g in G.items():
        for f in FORMS:
            for h, r in zip(g, calc([(h["people"], columns(h, f)) for h in g], y, every)): res.setdefault(f"{h['id']}-{f}", {})["all"] = r
    json.dump(res, open(out, "w")); print(tree, "done after", round(time.time() - t0), "s", flush=True)


def report(data):
    law = {}; kind = {}; group = {}; truth = {}
    for h in named(): law[h["id"]] = h["law"]; kind[h["id"]] = h["kind"]; group[h["id"]] = "named"; truth[h["id"]] = NAME[h["truth"]]
    for p in pairs():
        for k, (people, _, t) in enumerate(p["homes"], 1):
            i = f"{p['id']}.{k}"; law[i] = home(i, "", people, {}, {}, p["year"], t if t in NAME else "28001")["law"]; kind[i] = f"{p['kind']}, home {k}, {p['year']}"; group[i] = "pair"; truth[i] = NAME.get(t, "GUAM_GU")
    for h in draw():
        for f in FORMS: i = f"{h['id']}-{f}"; law[i] = h["law"]; kind[i] = h["kind"] + f", {h['year']}, {f}"; group[i] = "random"; truth[i] = NAME[h["truth"]]
    rows = []; stop = lambda r: r is None or "STOP" in r or any(isinstance(v, str) and v.startswith("STOP") for k, v in r.items() if k != "household_net_income")
    for i in law:
        for mode in ("alone", "beside", "after", "all"):
            got = {s: data[s].get(i, {}).get(mode) for s in SIDES}
            if all(v is None for v in got.values()): continue
            row = dict(id=i, mode=mode, group=group[i], kind=kind[i], law=law[i], truth=truth[i], **got)
            far = lambda r: sum(abs(r[k] - law[i][k]) for k in law[i])
            for s in SIDES[1:]:
                a, b = got["main"], got[s]
                if b is None: v = "NOT RUN"
                elif stop(a) or stop(b): v = "STOPS NOW" if stop(b) and not stop(a) else "NO LONGER STOPS" if stop(a) and not stop(b) else "STOPS ON BOTH"
                else:
                    da, db = far(a), far(b); v = "NEARER" if db < da - .5 else "FURTHER" if db > da + .5 else "SAME"
                    row[s + "_by"] = round(da - db, 2); v += ", county right now" if b["county_str"] == truth[i] != a["county_str"] else ", county was right" if a["county_str"] == truth[i] != b["county_str"] else ""
                row[s + "_verdict"] = v
            rows.append(row)
    for s in SIDES[1:]:
        for g in ("named", "pair", "random"):
            for mode in ("alone", "beside", "after", "all"):
                c = collections.Counter(r[s + "_verdict"] for r in rows if r["group"] == g and r["mode"] == mode)
                if c: print("COUNT", s, g, mode, dict(c))
    brief = lambda r: "nothing" if r is None else ", ".join(f"{v:,.2f}" if isinstance(v, float) else v[:70] for v in r.values())
    print("\n##### named homes and pairs (main | live | repair | by law, true county)")
    for r in rows:
        if r["group"] != "random" and (r["mode"] == "alone" or r["group"] == "pair" or len({r[s + "_verdict"] for s in SIDES[1:]}) > 1 or "FURTHER" in r["repair_verdict"] or "STOP" in r["repair_verdict"]):
            print(r["id"], r["mode"], "|", r["kind"][:130], "|", " | ".join(brief(r[s]) for s in SIDES), "|", list(r["law"].values()), r["truth"], "|", r["repair_verdict"])
    print("\n##### random homes: every one that the repair leaves further, stops, or where its county was right, at most 60")
    for r in [r for r in rows if r["group"] == "random" and ("FURTHER" in r["repair_verdict"] or "STOPS NOW" in r["repair_verdict"] or "was right" in r["repair_verdict"])][:60]:
        print(r["id"], r["mode"], "|", r["kind"][:230], "|", " | ".join(brief(r[s]) for s in SIDES), "|", list(r["law"].values()), r["truth"], "|", r["repair_verdict"])
    print("\n##### a state code that the model has no state for: each value by side (main | live | repair)"); T = collections.Counter(); show = lambda x: "STOP" if isinstance(x, str) and x.startswith("STOP") else f"{x:,.2f}" if isinstance(x, float) else str(x)
    for i, (k, y, _, _, t) in codes().items():
        got = {s: data[s].get(i, {}).get("codes") or {} for s in SIDES}
        if "STOP" in got["main"]: print(i, "|", k, "| doesn't load:", " | ".join(str(got[s].get("STOP"))[:90] for s in SIDES)); T["home doesn't load on main"] += 1; continue
        for s in SIDES[1:]:
            for v in READS:
                a, b = show(got["main"].get(v)), show(got[s].get(v)); T[s + ", " + v + ": " + ("stops on both" if a == b == "STOP" else "STOPS NOW" if b == "STOP" else "no longer stops" if a == "STOP" else "same" if a == b else "other value")] += 1
        print(i, "|", k, "|", " | ".join(" ".join(show(got[s].get(v)) for v in READS) for s in SIDES), "| true", NAME[t], 63 * (t in NYC))
    for k, n in sorted(T.items()): print("CODES", k, n)
    one = {(r["id"], r["mode"]): r for r in rows}; n = 0; print("\n##### another amount beside other homes than alone, only with the repair")
    for (i, mode), r in one.items():
        a = one.get((i, "alone"))
        if mode == "alone" or not a or any(stop(x) for x in (r["repair"], a["repair"], r["main"], a["main"])): continue
        if abs(r["repair"][CREDIT] - a["repair"][CREDIT]) > .5 and abs(r["main"][CREDIT] - a["main"][CREDIT]) <= .5:
            n += 1
            if n <= 25: print(i, mode, "|", r["kind"][:200], "| alone", brief(a["repair"]), "| now", brief(r["repair"]), "| main", brief(r["main"]), "|", list(r["law"].values()))
    print(n, "homes and modes")
    return rows


if __name__ == "__main__":
    if os.environ.get("CHILD"): child(*os.environ["CHILD"].split("|")); sys.exit()
    git = lambda tree, *a: subprocess.run(["git", "-C", str(tree), *a], check=True, capture_output=True, text=True).stdout.strip()
    jobs = []
    for side in (*SIDES, "both"):
        if side != "main" and not (F / f"{side}.patch").exists(): continue
        tree = W / side; tree.mkdir(exist_ok=True); git(tree, "init", "-q")
        if side == "main":
            for tried in range(3):
                if not subprocess.run(["git", "-C", str(tree), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
                time.sleep(20)
        else: git(tree, "fetch", "-q", "--update-shallow", str(W / "main"), "HEAD")
        git(tree, "checkout", "-q", "FETCH_HEAD")
        if side != "main":
            git(tree, "apply", "--index", str(F / f"{side}.patch")); have = git(tree, "write-tree"); print("tree", have, side, "is the one meant:", have == word(f"{side}.tree"), flush=True)
            if have != word(f"{side}.tree"): sys.exit("another tree")
        if side == "both":   # core's check of changed formulas, as the repository's own checks run it
            git(tree, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "test")
            for what in ("check-formulas", "check-usage"):
                r = subprocess.run([sys.executable, "-B", "-c", f"import sys; sys.path[:0]=[{CORE!r}, {str(tree)!r}]; sys.argv=['policyengine-core', {what!r}, '--base-ref', 'HEAD^1']; from policyengine_core.scripts.policyengine_command import main; sys.exit(main())"], cwd=tree, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, str(tree)])})
                print("#####", what, "rc", r.returncode, "|", (r.stdout + r.stderr)[-1500:], flush=True)
        else: jobs.append(side)
    data = {}; running = {}
    while jobs or running:
        while jobs and len(running) < 2:
            side = jobs.pop(0); tree = W / side
            running[side] = subprocess.Popen([sys.executable, "-B", str(pathlib.Path(__file__).resolve())], env={**os.environ, "CHILD": f"{tree}|{W}/{side}.json", "PYTHONPATH": os.pathsep.join([CORE, str(tree)])})
        for side, q in list(running.items()):
            if q.poll() is not None:
                del running[side]
                if q.returncode: sys.exit(f"{side} stopped: {q.returncode}")
                data[side] = json.load(open(W / f"{side}.json"))
        time.sleep(1)
    print("\nMAIN", word("base"), "| live", word("live"), "| repair", word("repair")); rows = report(data)
    out = pathlib.Path(os.environ["OUT"]); out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(rows, separators=(",", ":"))); print("DATASETS DONE", len(rows), "rows")
