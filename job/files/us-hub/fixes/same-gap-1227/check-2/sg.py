"""sg.py STAGE PROGRAM TREE WORK LIMIT : calculate every entered home (before, main, repair) or compare the results."""
import collections, json, os, pathlib, random, sys, time, traceback
import numpy as np
import homes as H

STAGE, PROGRAM, TREE, WORK, LIMIT = sys.argv[1:6]
WORK, LIMIT, Y = pathlib.Path(WORK), int(LIMIT), "2026"
BUDGET, SIZE = float(os.environ.get("BUDGET", "700")), int(os.environ.get("SIZE", "700"))
ROWS = H.build(PROGRAM)
# Homes share a simulation only if the same family, role and overriding entries are made in them: a formula can ask whether anybody entered something.
TIES = {"is_tax_unit_dependent", "is_tax_unit_head", "is_tax_unit_spouse", "own_children_in_household", "parent_1_id", "parent_2_id", "person_id",
        "is_grandparent_raising_grandchild", "is_in_secondary_school", "is_in_foster_care", "pre_subsidy_childcare_expenses", "ssi_federal_living_arrangement",
        "unemployment_insurance_benefit_year_start_day", "is_snap_ineligible_student", "meets_ssi_disability_criteria", "nc_tanf_countable_railroad_benefits", "ny_heap_is_excluded_person"}
OUT = H.PROGRAMS[PROGRAM][1]
if LIMIT:  # a small first run: LIMIT entered homes for each family and fact, and all homes by law
    seen, keep = collections.Counter(), set()
    order = list(range(len(ROWS))); random.Random(7).shuffle(order)
    for i in order:
        r = ROWS[i]
        if r["key"][0] == "LAW" or seen[r["key"]] < LIMIT:
            seen[r["key"]] += 1; keep.add(i)
else:
    keep = set(range(len(ROWS)))


def calculate():
    from policyengine_us import CountryTaxBenefitSystem, Simulation
    import policyengine_us
    from policyengine_core.enums import Enum
    import policyengine_core.simulations.simulation as core_sim
    print("model", policyengine_us.__file__, "homes", len(keep), "of", len(ROWS), flush=True)
    system = CountryTaxBenefitSystem()
    V = system.variables
    plural = {e.key: e.plural for e in system.entities}
    STOPPERS = {"social_security_retirement_data_year", "social_security_retirement_data_year_reported", "social_security_retirement_data_year_age"}
    FILL = collections.defaultdict(dict)  # what the website's API stores for a blank entry
    for name, v in V.items():
        if v.is_input_variable() and v.definition_period in ("year", "month", "eternity") and name not in STOPPERS:
            if v.value_type is Enum:
                FILL[plural[v.entity.key]][name] = v.default_value.name
            elif isinstance(v.default_value, (int, float, bool)):
                FILL[plural[v.entity.key]][name] = v.default_value
    touched, real = set(), core_sim.Simulation.get_holder
    def get_holder(self, name, *a, **k):
        touched.add(name)
        return real(self, name, *a, **k)
    core_sim.Simulation.get_holder = get_holder

    def situation(pool, fill=None):
        s = {p: {} for p in ("people", "tax_units", "spm_units", "families", "households")}
        put = lambda d: {k: (x if isinstance(x, dict) else {Y: x}) for k, x in d.items()}
        for i in pool:
            h, t = ROWS[i]["home"], f"h{i}x"
            for n, d in h["people"].items():
                s["people"][t + n] = put(d)
            for j, u in enumerate(h["tax"]):
                s["tax_units"][f"{t}t{j}"] = {"members": [t + n for n in u]}
            for j, u in enumerate(h["spm"]):
                s["spm_units"][f"{t}s{j}"] = {"members": [t + n for n in u], **put({k: x[j] if isinstance(x, list) else x for k, x in h["spmv"].items()})}
            everybody = [t + n for n in h["people"]]
            s["families"][f"{t}f"] = {"members": everybody}
            s["households"][f"{t}h"] = {"members": everybody, "state_code": {Y: h["state"]}}
            if h["marital"] is not None:
                s.setdefault("marital_units", {}).update({f"{t}m{j}": {"members": [t + n for n in u]} for j, u in enumerate(h["marital"])})
        if fill is not None:
            for p, group in s.items():
                wanted = [(n, d) for n, d in FILL[p].items() if n in fill]
                for entries in group.values():
                    for n, d in wanted:
                        entries.setdefault(n, {Y: d})
        return s

    PER = {}

    def amounts(pool, fill=None):
        sim = Simulation(situation=situation(pool, fill))
        got = {i: 0.0 for i in pool}
        owner = [i for i in pool for _ in ROWS[i]["home"]["people"]]
        names = [n for i in pool for n in ROWS[i]["home"]["people"]]
        for i in pool:
            PER[i] = collections.Counter()
        for name in sorted({v for i in pool for v in OUT[ROWS[i]["home"]["state"]]}):
            v = V[name]
            x = sum(np.asarray(sim.calculate(name, f"{Y}-{m:02}"), dtype=float) for m in range(1, 13)) if v.definition_period == "month" else np.asarray(sim.calculate(name, Y), dtype=float)
            if v.entity.key == "person":
                per = [(i, float(a)) for i, a in zip(owner, x)]
                for i, n, a in zip(owner, names, x):
                    if name in OUT[ROWS[i]['home']['state']]:
                        PER[i][n] += float(a)
            else:
                ids = sim.populations[v.entity.key].members_entity_id
                assert len(ids) == len(owner), (len(ids), len(owner))
                first = {}
                for i, u in zip(owner, ids):
                    first.setdefault(int(u), i)
                per = [(i, float(x[u])) for u, i in first.items()]
            for i, a in per:
                if name in OUT[ROWS[i]["home"]["state"]]:
                    got[i] += a
        return got

    pools = collections.defaultdict(list)
    for i in sorted(keep):
        h = ROWS[i]["home"]
        if STAGE == "before" and ROWS[i]["key"][0] == "LAW" and PROGRAM == "NC":
            continue
        pools[(h["fill"], h["marital"] is None, frozenset(v for d in h["people"].values() for v in d if v in TIES), frozenset(h["spmv"]))].append(i)
    t0, result, errors, checked = time.time(), {}, 0, 0
    todo = [p[k:k + SIZE] for key, p in sorted(pools.items(), key=lambda kv: (kv[0][0], ROWS[kv[1][0]]["key"][0] != "LAW", -len(kv[1]))) for k in range(0, len(p), SIZE)]
    for n, pool in enumerate(todo):
        if time.time() - t0 > BUDGET:
            print("BUDGET used at pool", n, "of", len(todo), flush=True)
            break
        fill = set(touched) if ROWS[pool[0]]["home"]["fill"] else None
        try:
            result.update(amounts(pool, fill))
        except Exception as e:
            errors += 1
            if errors < 4:
                print("POOL failed", len(pool), ROWS[pool[0]]["key"], ROWS[pool[0]]["way"], type(e).__name__, str(e)[:600], flush=True)
                traceback.print_exc(limit=-4)
    print("pools", len(todo), "failed", errors, "homes calculated", len(result), f"{time.time() - t0:.0f} s", flush=True)
    if STAGE == "main":  # the pool must not change a home, and filling only what the program touches must equal filling everything
        rng = random.Random(3)
        some = rng.sample(sorted(i for i in result if not ROWS[i]["home"]["fill"]), int(os.environ.get("ALONE", "12")))
        off = [(ROWS[i]["key"], ROWS[i]["way"], result[i], a) for i in some for a in [amounts([i])[i]] if abs(a - result[i]) > 0.5]
        print("CHECK alone = pool:", len(some) - len(off), "of", len(some), off[:3], flush=True)
        filled = sorted(i for i in result if ROWS[i]["home"]["fill"])
        if filled:
            pool = max((p for p in todo if p[0] in set(filled)), key=len)[:10]
            try:
                full = amounts(pool, {n for d in FILL.values() for n in d})
                off = [(ROWS[i]["key"], ROWS[i]["way"], result[i], full[i]) for i in pool if abs(full[i] - result[i]) > 0.5]
                print("CHECK every blank filled = touched blanks filled:", len(pool) - len(off), "of", len(pool), off[:3], flush=True)
            except Exception as e:
                print("CHECK every blank filled failed:", type(e).__name__, str(e)[:300], flush=True)
    (WORK / f"{PROGRAM}-{STAGE}.json").write_text(json.dumps(result))
    (WORK / f"{PROGRAM}-{STAGE}-per.json").write_text(json.dumps({i: PER[i] for i in result}))


def compare():
    read = lambda s: {int(k): v for k, v in json.loads((WORK / f"{PROGRAM}-{s}.json").read_text()).items()} if (WORK / f"{PROGRAM}-{s}.json").exists() else {}
    before, main, repair = read("before"), read("main"), read("repair")
    of_law = {ROWS[i]["key"][1]: i for i in keep if ROWS[i]["key"][0] == "LAW"}
    def lawful(spec, amounts=main):
        return [amounts.get(of_law[x]) if isinstance(x, tuple) else float(x) for x in spec] if spec else None
    moved = {k: (round(before[i], 2), round(main[i], 2)) for k, i in of_law.items() if i in before and i in main and abs(before[i] - main[i]) > 1}
    print(f"\n######## {PROGRAM} #{H.PRS[PROGRAM]}: homes by law {len(of_law)}, of them another amount on the commit before: {len(moved)}", list(moved.items())[:6])
    table, sample, by_way, better = collections.defaultdict(collections.Counter), collections.defaultdict(list), collections.defaultdict(lambda: collections.defaultdict(collections.Counter)), collections.defaultdict(collections.Counter)
    ok = lambda a, laws: min(abs(a - x) for x in laws) <= 1
    # Two true families with the very same entries: no formula can get both right if the law treats them differently.
    def entries(h):
        # People sorted by age; a zero count says something only beside a positive one, and nothing at all when every blank holds its default.
        people = sorted(h["people"].items(), key=lambda kv: (-kv[1]["age"], kv[0]))
        label = {k: f"p{i}" for i, (k, _) in enumerate(people)}
        who = {d["person_id"]: label[k] for k, d in people if d.get("person_id")}
        said = not h["fill"] and any(d.get("own_children_in_household", 0) > 0 for _, d in people)
        gone, out = {}, []
        for k, d in people:
            e = {}
            for n, x in sorted(d.items()):
                if n == "person_id" or n == "own_children_in_household" and not x and not said or h["fill"] and x in (0, False):
                    continue
                if n in ("parent_1_id", "parent_2_id"):
                    x = who.get(x) or gone.setdefault(x, f"gone{len(gone)}")
                e[n] = x
            out.append(e)
        units = lambda us: us and sorted(sorted(label[x] for x in u) for u in us)
        order = [sorted(label[x] for x in u) for u in h["spm"]]
        spmv = {k: sorted(zip(order, x)) if isinstance(x, list) else x for k, x in h["spmv"].items()}
        return json.dumps([out, units(h["tax"]), units(h["marital"]), units(h["spm"]), spmv, h["state"], h["fill"]], sort_keys=True)
    KEYS = {i: entries(ROWS[i]["home"]) for i in keep if ROWS[i]["key"][0] != "LAW"}
    twins = collections.defaultdict(list)
    for i in keep:
        if ROWS[i]["key"][0] != "LAW" and i in main:
            twins[KEYS[i]].append(i)
    def twin(i, amounts=main):
        """Another family with these entries for whom today's amount is right."""
        for j in twins[KEYS[i]]:
            if ROWS[j]["key"][0] != ROWS[i]["key"][0] or ROWS[j]["key"][1:] != ROWS[i]["key"][1:]:
                laws = [x for x in lawful(ROWS[j]["strict"] or ROWS[j]["law"]) + lawful(ROWS[j]["law"]) if x is not None]
                if laws and ok(amounts[i], laws):
                    return ROWS[j]["key"][0]
        return None
    for i in sorted(keep):
        r = ROWS[i]
        if r["key"][0] == "LAW" or i not in before or i not in main:
            continue
        laws = [x for x in lawful(r["law"]) if x is not None]
        if not laws:
            table[r["key"]]["no law"] += 1; continue
        b, m = before[i], main[i]
        kind = ("R" if ok(b, laws) else "W") + ("R" if ok(m, laws) else "W")
        table[r["key"]][kind] += 1
        if r["strict"]:
            s = lawful(r["strict"])
            both = "strict " + ("R" if ok(b, s) else "W") + ("R" if ok(m, s) else "W")
            table[r["key"]][both] += 1
            if both == "strict RW":
                sample[(r["key"], "strict RW" + (" twin" if twin(i) else " clean"))].append((min(abs(m - x) for x in s), i))
        if kind == "WW":
            d = min(abs(m - x) for x in laws) - min(abs(b - x) for x in laws)
            better[r["key"]]["further" if d > 1 else "nearer" if d < -1 else "same"] += 1
            if d > 1:
                sample[(r["key"], "WW further")].append((abs(d), i))
        if i in repair:
            table[r["key"]]["repair " + ("R" if ok(b, laws) else "W") + ("R" if ok(repair[i], laws) else "W")] += 1
            fixed = ok(repair[i], laws)
            if kind == "RW" and fixed:
                table[r["key"]]["RW clean fixed" if not twin(i) else "RW twin fixed"] += 1
            if kind[1] == "R" and not fixed:
                other = twin(i, repair)
                table[r["key"]]["lost by the repair, the entries fit another family" if other else "lost by the repair, clean"] += 1
                if not other:
                    sample[(r["key"], "lost by the repair, clean")].append((min(abs(repair[i] - x) for x in laws), i))
        if kind == "RW":
            same = twin(i)
            table[r["key"]][f"RW, same entries fit {same}" if same else "RW clean"] += 1
            r["clean"] = not same
            sample[(r["key"], "RW clean" if not same else f"RW, the entries also fit {same}")].append((min(abs(m - x) for x in laws), i))
        if kind in ("RW", "RR"):
            if kind == "RR" or r["clean"]:
                for k, x in r["way"].items():
                    by_way[r["key"]][k][(str(x), kind)] += 1
    total = collections.Counter()
    for c in table.values():
        total.update(c)
    print("TOTAL", dict(total), "| wrong in both:", dict(sum(better.values(), collections.Counter())))
    print("family | fact | shares | counts (R right, W wrong; first letter before, second now) | wrong in both")
    for key, c in table.items():
        print(" | ".join(map(str, key)), "|", dict(sorted(c.items())), "|", dict(better[key]))
    print("WHERE right before and wrong now, no other family fits the entries (value: wrong now of right before)")
    for key in table:
        if table[key]["RW clean"]:
            parts = []
            for k, c in by_way[key].items():
                vals = sorted({v for v, _ in c})
                if len(vals) > 1:
                    parts.append(k + " " + ", ".join(f"{v}: {c[(v, 'RW')]}/{c[(v, 'RW')] + c[(v, 'RR')]}" for v in vals))
            print("  ", " | ".join(map(str, key)), "||", "; ".join(parts))
    by_person(before, main, repair, twin)
    print("ROWS (law; before; now; repair; entries)")
    shown = set()
    left = 31
    for (key, what), rows in sorted(sample.items(), key=lambda kv: (kv[0][1], -max(kv[1])[0])):
        picks, had = [], set()
        for size, i in sorted(rows, key=lambda x: (-round(x[0]), x[1])):
            sig = (round(before[i]), round(main[i]))
            if sig not in had:
                had.add(sig); picks.append(i)
        for i in picks[:2] if 'clean' in what else picks[:1] if 'fit' not in what or f'{what}{key[1]}' not in shown else []:
            if left:
                left -= 1; shown.add(f'{what}{key[1]}')
                r = ROWS[i]
                print(f"  {what} | {' | '.join(map(str, key))} | law {[round(x, 2) for x in lawful(r['law']) if x is not None]}{' strict ' + str([round(x, 2) for x in lawful(r['strict'])]) if r['strict'] else ''} | {before[i]:.2f} | {main[i]:.2f} | {repair.get(i, float('nan')):.2f} | " + " ".join(f"{k}={x}" for k, x in r["way"].items()))
    if of_law:
        print("LAW AMOUNTS", {" ".join(map(str, k)): round(main[i], 2) for k, i in list(of_law.items())[:40] if i in main})
    # The spread of one family's amounts over its entry ways, now.
    print("AMOUNTS now and before for each family and fact (amount: entry ways)")
    for key in table:
        idx = [i for i in keep if ROWS[i]["key"] == key and i in main and i in before]
        show = lambda d: ", ".join(f"{a}: {n}" for a, n in collections.Counter(round(d[i]) for i in idx).most_common(5))
        laws = sorted({round(x) for i in idx for x in lawful(ROWS[i]["law"]) if x is not None})
        print("  ", " | ".join(map(str, key)), "| law", laws[:6], "| before", show(before), "| now", show(main))


def by_person(before, main, repair, twin):
    """Unemployment pay judged person by person, not by the home's sum."""
    for i in sorted(keep):
        if ROWS[i]["key"][0] == "hand":
            print("PP HAND", ROWS[i]["key"][1], "| law", ROWS[i]["law"], "| before, now, repair", [round(x.get(i, -1), 2) for x in (before, main, repair)])
    if PROGRAM != "UI":
        return
    per = {s: {int(k): v for k, v in json.loads((WORK / f"UI-{s}-per.json").read_text()).items()} for s in ("before", "main", "repair")}
    facts = {"U1": (10, 26), "U2": (26, 10), "U3": (10, 10), "U4": (10, 26), "U5": (20, 0), "U6": (0, 20), "U7": (10, 26)}
    count, rows, ex = collections.Counter(), collections.defaultdict(collections.Counter), {}
    short = lambda p: {n: round(x) for n, x in p.items() if x}
    for i in sorted(keep):
        f, fact, _ = ROWS[i]["key"]
        if f == "hand" or i not in main:
            continue
        state, u, law, w = fact[:2], fact[3:5], ROWS[i]["law"][0], ROWS[i]["way"]
        wa, wb = facts[u]
        paid = (lambda x: min(x, 26)) if state == "CT" else (lambda x: max(x - 1, 0))
        rate = 500 if state == "CT" else 400
        if f in "abf":  # a couple's children count for either, so the sum decides
            miss = lambda p: abs(sum(p.values()) - law)
        else:
            want = {"A": rate * paid(wa) + law - rate * (paid(wa) + paid(wb)), "B": rate * paid(wb)}
            miss = lambda p: sum(abs(p.get(n, 0) - x) for n, x in want.items())
        b, m, r = per["before"][i], per["main"][i], per["repair"][i]
        letter = lambda x: "R" if x <= 1 else "W"
        kind = letter(miss(b)) + letter(miss(m))
        total = letter(abs(sum(b.values()) - law)) + letter(abs(sum(m.values()) - law))
        count["person " + kind] += 1
        if total == "RW":
            what = "sum RW, person " + kind + (" now nearer" if miss(m) < miss(b) - 1 else " now further" if miss(m) > miss(b) + 1 else " same distance")
            count[what] += 1
            rows[(f, state + " " + u)][what] += 1
            if f in "ch":
                ex.setdefault((f, state, u, kind, what[-12:]), (w["ret"], w["ids"], short(b), short(m)))
        if kind == "RW":
            t = twin(i)
            count["person RW twin" if t else "person RW clean"] += 1
            if not t:
                count[f"person RW clean, return {w['ret']}, roles {w['role']}, units {w['mu']}"] += 1
                count["person RW clean, " + ("fixed" if miss(r) <= 1 else "not fixed")] += 1
        if kind[1] == "R" and miss(r) > 1:
            count["person LOST by the narrow repair" + (" twin" if twin(i, repair) else " clean")] += 1
            ex.setdefault(("LOST", f, fact[:5], w["ret"], w["ids"]), (w["cnt"], w["mu"], w["role"], short(m), short(r)))
    for k, x in sorted(count.items()):
        print("PP", k, x)
    for k, x in sorted(rows.items()):
        print("PP", k, dict(x))
    for k, x in sorted(ex.items(), key=str)[:45]:
        print("PP example", k, x)


(compare if STAGE == "compare" else calculate)()
