"""Made-up homes on one tree. 'draw' writes what the model gives into a file on the runner; 'compare' reads the two files and prints counts and at most 200 rows. One calculation at a time."""
import collections, gc, json, random, sys, time
import numpy as np

MODE = sys.argv[1]
THREE = ("social_security_retirement_data_year", "social_security_retirement_data_year_reported", "social_security_retirement_data_year_age")
OUT = ("household_net_income", "social_security_retirement", "social_security", "income_tax", "household_benefits")
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
POOLS, SIZE, SINGLES = 120, 20, 600


def draw_home(r):
    """People, their entries and the state. Every amount is entered for the scoring year itself."""
    kind = r.choice(["wages", "family", "retired", "retired couple", "disabled", "survivor", "mixed"])
    money = lambda lo, hi: float(round(r.uniform(lo, hi), -1))
    adult = lambda lo, hi: {"age": r.randint(lo, hi)}
    people = {}
    if kind == "wages":
        people["a"] = {**adult(19, 64), "employment_income": money(0, 150_000)}
    elif kind == "family":
        people["a"] = {**adult(22, 55), "employment_income": money(5_000, 120_000)}
        if r.random() < 0.6:
            people["b"] = {**adult(22, 55), "employment_income": money(0, 60_000)}
        for i in range(r.randint(1, 3)):
            people[f"child{i}"] = {"age": r.randint(0, 17), "is_tax_unit_dependent": True}
    elif kind == "retired":
        people["a"] = {**adult(62, 90), "social_security_retirement": money(3_000, 45_000)}
    elif kind == "retired couple":
        people["a"] = {**adult(62, 90), "social_security_retirement": money(3_000, 45_000), "taxable_private_pension_income": money(0, 40_000)}
        people["b"] = {**adult(62, 90), "social_security_retirement": money(0, 30_000)}
    elif kind == "disabled":
        people["a"] = {**adult(30, 64), "is_disabled": True, "social_security_disability": money(4_000, 30_000)}
    elif kind == "survivor":
        people["a"] = {**adult(60, 85), "social_security_survivors": money(4_000, 30_000), "taxable_interest_income": money(0, 5_000)}
    else:
        people["a"] = {**adult(62, 75), "social_security_retirement": money(3_000, 40_000), "employment_income": money(0, 60_000)}
        people["b"] = {**adult(40, 70), "self_employment_income": money(0, 50_000)}
    return kind, people, r.choice(STATES)


def situation(homes, year, fill=None):
    s = {k: {} for k in ("people", "families", "tax_units", "spm_units", "households", "marital_units")}
    for i, (_, people, state) in enumerate(homes):
        names = {p: f"h{i}{p}" for p in people}
        for p, entries in people.items():
            s["people"][names[p]] = {k: {year: x} for k, x in entries.items()}
        for plural in ("families", "tax_units", "spm_units", "households"):
            s[plural][f"h{i}{plural}"] = {"members": list(names.values())}
        s["households"][f"h{i}households"]["state_name"] = {year: state}
        s["marital_units"][f"h{i}m"] = {"members": [names[p] for p in people if not p.startswith("child")]}
        for p in people:
            if p.startswith("child"):
                s["marital_units"][f"h{i}m{p}"] = {"members": [names[p]]}
    for plural, wanted in (fill or {}).items():
        for entries in s[plural].values():
            for n, d in wanted.items():
                entries.setdefault(n, {year: d})
    return s


def singles(r):
    """One home each: what a home that uses the data-year inputs stores, and by the contract's own words what has to happen."""
    for number in range(SINGLES):
        year = r.choice([2026, 2027])
        benefit = float(round(r.uniform(3_000, 40_000), -1))
        people = {"a": {"age": r.randint(62, 90), "social_security_retirement": benefit}}
        if r.random() < 0.5:
            people["b"] = {"age": r.randint(62, 90), "social_security_retirement": float(round(r.uniform(3_000, 30_000), -1))}
        entry = r.choice(["zeros", "zeros", "data year and amount", "data year only", "amount without a data year", "age without a data year", "amount without a public amount", "a data year for another year"])
        beside = r.choice([None, "birth_year", "social_security_retirement_worker_eligibility_year"])
        who = people["a"]
        stored = {n: {year: 0.0} for n in THREE}
        if entry == "data year and amount":
            stored = {THREE[0]: {year: 2024.0}, THREE[1]: {year: benefit}, THREE[2]: {year: 0.0}}
        elif entry == "data year only":
            stored = {THREE[0]: {year: 2024.0}}
        elif entry == "amount without a data year":
            stored = {THREE[0]: {year: 0.0}, THREE[1]: {year: benefit}}
        elif entry == "age without a data year":
            stored = {THREE[2]: {year: 60.0}}
        elif entry == "amount without a public amount":
            who["social_security_retirement"] = 0.0
            stored = {THREE[0]: {year: 2024.0}, THREE[1]: {year: benefit}}
        elif entry == "a data year for another year":
            stored = {THREE[0]: {year - 1: 2024.0, year: 0.0}, THREE[1]: {year: 0.0}}
        uses = entry != "zeros"
        stops = uses and (beside is not None or entry in ("amount without a data year", "age without a data year", "amount without a public amount"))
        expected = "stops" if stops else [p["social_security_retirement"] for p in people.values()]
        s = situation([("x", people, "TX")], year)
        s["people"]["h0a"].update(stored)
        if "b" in people and r.random() < 0.5:  # the other person's blank entries at zero
            s["people"]["h0b"].update({n: {year: 0.0} for n in THREE if n in stored})
        if beside:
            last = s["people"]["h0b" if "b" in people else "h0a"]
            last[beside] = {year: year - 70 if beside == "birth_year" else year - 8}
        yield number, entry, beside, year, s, expected


def model():
    from policyengine_core.enums import Enum
    from policyengine_us import Simulation
    from policyengine_us.system import system
    fill, plural = {}, {e.key: e.plural for e in system.entities}
    for name, v in system.variables.items():
        if v.is_input_variable() and v.definition_period in ("year", "month", "eternity"):
            d = v.default_value.name if isinstance(v.default_value, Enum) else v.default_value
            if isinstance(d, (bool, int, float)) or v.value_type is Enum:
                fill.setdefault(plural[v.entity.key], {})[name] = d
    return Simulation, fill


def calc(Simulation, s, year, names):
    sim, out = Simulation(situation=s), {}
    for n in names:
        try:
            x = np.asarray(sim.calculate(n, year)).astype(float)
            out[n] = [float(y) for y in x]
        except Exception as e:
            out[n] = f"{type(e).__name__}: {e}"[:400]
            break  # the other amounts read this one
    del sim; gc.collect()
    return out


if MODE == "draw":
    Simulation, fill = model()
    r, t, rows = random.Random(20261227), time.time(), []
    for pool in range(POOLS):
        year = (2026, 2027)[pool % 2]
        homes = [draw_home(r) for _ in range(SIZE)]
        rows.append({"year": year, "kinds": [k for k, _, _ in homes], "people": [list(p) for _, p, _ in homes],
                     "entered": [x.get("social_security_retirement", 0.0) for _, p, _ in homes for x in p.values()],
                     "blank": calc(Simulation, situation(homes, year), year, OUT), "stored": calc(Simulation, situation(homes, year, fill), year, OUT)})
        if pool % 20 == 0:
            print("pool", pool, round(time.time() - t), "s", flush=True)
    one = [{"entry": e, "beside": b, "year": y, "expected": x, "got": calc(Simulation, s, y, ("social_security_retirement",))["social_security_retirement"]} for _, e, b, y, s, x in singles(random.Random(7))]
    json.dump({"pools": rows, "one": one}, open(sys.argv[2], "w"))
    print("drawn", POOLS * SIZE, "homes and", len(one), "single homes in", round(time.time() - t), "s", flush=True)
else:
    main, now = (json.load(open(p)) for p in sys.argv[2:4])
    count, losers = collections.Counter(), []
    level = {"household_net_income": "home", "income_tax": "home", "household_benefits": "home"}
    for m, n in zip(main["pools"], now["pools"]):
        assert m["kinds"] == n["kinds"] and m["entered"] == n["entered"]
        start = 0
        for i, kind in enumerate(m["kinds"]):
            size = len(m["people"][i]); span = slice(start, start + size); start += size
            def part(run, name):
                x = run.get(name)
                return "stops" if x is None or isinstance(x, str) else [x[i]] if name in level else x[span]
            for how in ("blank", "stored"):
                right = [part(n["blank"], o) for o in OUT]
                assert "stops" not in right, right
                entered = m["entered"][span]
                a, b = [part(m[how], o) for o in OUT], [part(n[how], o) for o in OUT]
                # The retirement benefit has to be the amount entered for the year; the other amounts have to be those of the same home on main without the blank entries.
                reference = [part(m["blank"], o) for o in OUT]
                ok = lambda x: x == reference and max(abs(p - q) for p, q in zip(x[1], entered)) <= 0.01
                a_ok, b_ok = ok(a), ok(b)
                count[how, "right in both" if a_ok and b_ok else "right only now" if b_ok else "right only on main" if a_ok else "right in neither"] += 1
                if a[0] == "stops":
                    count[how, "stops on main"] += 1
                if b[0] == "stops":
                    count[how, "stops now"] += 1
                if not b_ok and len(losers) < 200:
                    losers.append((how, kind, m["year"], reference, a, b))
    for key in sorted(count):
        print("HOMES", *key, count[key], flush=True)
    single, moved = collections.Counter(), []
    for m, n in zip(main["one"], now["one"]):
        assert (m["entry"], m["beside"], m["expected"]) == (n["entry"], n["beside"], n["expected"])
        def right(x):
            return isinstance(x, str) and "Stage1InputError" in x if m["expected"] == "stops" else not isinstance(x, str) and max(abs(p - q) for p, q in zip(x, m["expected"])) <= 0.01
        a, b = right(m["got"]), right(n["got"])
        what = "right in both" if a and b else "right only now" if b else "right only on main" if a else "right in neither"
        single[m["entry"], m["beside"] or "nothing beside", "has to stop" if m["expected"] == "stops" else "has to pay the amount entered", what, "same text or amounts" if m["got"] == n["got"] else "another text or amount"] += 1
        if not b and len(losers) < 200:
            losers.append((m["entry"], m["beside"], m["year"], m["expected"], m["got"], n["got"]))
    for key in sorted(single):
        print("SINGLE", " | ".join(key), "|", single[key], flush=True)
    print("LOSERS", len(losers))
    for x in losers:
        print("LOSER", str(x)[:600])
