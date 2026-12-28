"""run.py <tree> <folder> <label> <programs>: calculate the drawn homes on one commit, in pools with the same entries, and store the amounts beside the job (not copied back)."""
import collections, json, os, pathlib, random, sys, time, traceback
import numpy as np

TREE, F, LABEL, PROGS = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3], set(sys.argv[4].split(","))
sys.path.insert(0, str(F))
import gen
from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_core.enums import Enum, EnumArray

T0 = time.time()
BUDGET = float(os.environ.get("BUDGET", "540"))
SYSTEM = CountryTaxBenefitSystem()
V = SYSTEM.variables
PLURAL = {e.key: e.plural for e in SYSTEM.entities}
FILL = collections.defaultdict(dict)  # what the website's API fills (add_yearly_variables): plain inputs with a number, a truth value or an enum default
for name, v in V.items():
    if v.is_input_variable() and v.definition_period in ("year", "month", "eternity"):
        if v.value_type is Enum:
            FILL[v.entity.key][name] = v.default_value.name
        elif isinstance(v.default_value, (int, float, bool)):
            FILL[v.entity.key][name] = v.default_value
STOPPERS = {"social_security_retirement_data_year", "social_security_retirement_data_year_reported", "social_security_retirement_data_year_age"}
DROPPED, FAILED = collections.Counter(), collections.Counter()


def names_of(home):
    out = {n for d in home["people"].values() for n in d}
    for groups in home["groups"].values():
        out |= {n for d, _ in groups for n in d}
    return out


def situation(pool):
    s = {"people": {}}
    for k, h in enumerate(pool):
        y = str(h["year"])
        for p, d in h["home"]["people"].items():
            e = {}
            for n, x in d.items():
                if n not in V:
                    DROPPED[n] += 1
                    continue
                e[n] = {y: x + 10 * k if n in ("person_id", "parent_1_id", "parent_2_id") else x}
            s["people"][f"h{k}{p}"] = e
        for plural, groups in h["home"]["groups"].items():
            for i, (d, who) in enumerate(groups):
                e = {"members": [f"h{k}{p}" for p in who]}
                for n, x in d.items():
                    if n in V:
                        e[n] = {y: x}
                    else:
                        DROPPED[n] += 1
                s.setdefault(plural, {})[f"h{k}{plural}{i}"] = e
    return s


def fill(sim, year):
    done = 0
    for key, wanted in FILL.items():
        count = sim.populations[key].count
        for n, d in wanted.items():
            if n in STOPPERS:
                continue
            try:
                if sim.get_holder(n).get_known_periods():
                    continue
                sim.set_input(n, str(year), np.full(count, d))
                done += 1
            except Exception as e:
                FAILED[f"{n}: {type(e).__name__} {str(e)[:80]}"] += 1
    return done


def calculate(pool):
    prog, year = pool[0]["prog"], pool[0]["year"]
    sim = Simulation(situation=situation(pool))
    if pool[0]["site"]:
        fill(sim, year)
    results = [dict() for _ in pool]
    rows, start = [], 0
    for h in pool:
        who = list(h["home"]["people"])
        rows.append({p: start + i for i, p in enumerate(who)})
        start += len(who)
    for n in gen.OUTPUTS[prog] + (["wic_category", "wic_category|10"] if prog == "WIC" else []):
        month = "10" if n.endswith("|10") else "02"
        label, n = n.replace("|", "_"), n.split("|")[0]
        if n not in V:
            DROPPED[n] += 1
            continue
        x = sim.calculate(n, f"{year}-{month}" if n == "wic_category" else str(year))
        x = x.decode_to_str() if isinstance(x, EnumArray) else np.asarray(x)
        key = V[n].entity.key
        index = np.arange(start) if key == "person" else sim.populations[key].members_entity_id
        for r, row in zip(results, rows):
            if key == "person":
                for p, i in row.items():
                    r[f"{label}_{p}"] = str(x[i]) if x.dtype.kind in "OSU" else round(float(x[i]), 2)
            else:
                groups = {int(index[i]) for i in row.values()}
                r[n] = round(float(x[int(index[row["a"]])]), 6)
                r[n + "_home"] = round(float(sum(x[g] for g in groups)), 6)
    return results


HOMES = [h for h in gen.homes(PROGS) if not h.get("drop")]
FORMULA = {n for n, v in V.items() if not v.is_input_variable()}
pools = collections.defaultdict(list)
for h in HOMES:
    pools[(h["prog"], h["year"], h["omit"], h["site"], tuple(sorted(names_of(h["home"]) & FORMULA)))].append(h)
work = []
for key, hs in pools.items():
    random.Random(1).shuffle(hs)
    hs.sort(key=lambda h: not h["isref"])  # the clean homes come first
    size = 150 if key[3] else 300
    work += [hs[i:i + size] for i in range(0, len(hs), size)]
random.Random(2).shuffle(work)
work.sort(key=lambda p: (p[0]["prog"], not p[0]["isref"]))
print(f"RUN {LABEL} {sorted(PROGS)}: {len(HOMES)} homes, {len(work)} pools, model ready after {time.time() - T0:.0f} s", flush=True)
RESULT, errors, spent, late = {}, 0, collections.Counter(), collections.Counter()
for number, pool in enumerate(work):
    t = time.time()
    if spent[pool[0]["prog"]] > BUDGET:
        late[pool[0]["prog"]] += 1
        continue
    try:
        for h, r in zip(pool, calculate(pool)):
            RESULT[h["id"]] = r
    except Exception as e:
        errors += 1
        if errors <= 6:
            print("POOL FAILED", pool[0]["prog"], pool[0]["year"], "site", pool[0]["site"], "omit", pool[0]["omit"], len(pool), type(e).__name__, str(e)[:400], flush=True)
            traceback.print_exc(limit=-3)
    spent[pool[0]["prog"]] += time.time() - t
# A few homes alone, to show that a pool gives what a home alone gives.
same, checked, seen = 0, 0, []
for h in random.Random(3).sample(HOMES, min(len(HOMES), int(os.environ.get("ALONE", "24")))):
    if h["id"] not in RESULT:
        continue
    alone, checked = calculate([h])[0], checked + 1
    ok = all(a == RESULT[h["id"]][n] or (not isinstance(a, str) and abs(a - RESULT[h["id"]][n]) < 0.02) for n, a in alone.items())
    same += ok
    if not ok and len(seen) < 3:
        seen.append((h["ref"], h["form"], alone, RESULT[h["id"]]))
print(f"DONE {LABEL}: {len(RESULT)} homes, {errors} pools failed, alone = pool in {same} of {checked}, {time.time() - T0:.0f} s, by program {({k: round(x) for k, x in spent.items()})}", "pools left out for time", dict(late), flush=True)
for x in seen:
    print("ALONE DIFFERS", *x, flush=True)
if DROPPED:
    print("names not in this version:", dict(DROPPED), flush=True)
if FAILED:
    print("not filled:", len(FAILED), list(FAILED.items())[:5], flush=True)
json.dump(RESULT, open(f"/w/gap-{LABEL}.json", "w"))
