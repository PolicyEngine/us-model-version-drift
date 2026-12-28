"""Calculate the homes of homes.py on one checkout: gap.py TREE LABEL PROGRAMS OUT [compare]. December 2026, one month."""
import collections, json, os, pathlib, random, sys, time
import numpy as np
import homes as H
TREE, LABEL, PROGS, OUT = sys.argv[1:5]
from policyengine_core.enums import Enum
import policyengine_us
from policyengine_us import Simulation
from policyengine_us.system import system
V = system.variables
YEAR, MONTH = "2026", "2026-12"
PLURAL = {e.key: e.plural for e in system.entities}
LEFT_OUT = {"social_security_retirement_data_year", "social_security_retirement_data_year_reported", "social_security_retirement_data_year_age"}
FILL = collections.defaultdict(dict)
for name, v in V.items():
    if v.is_input_variable() and v.definition_period in ("year", "month", "eternity") and name not in LEFT_OUT:
        if v.value_type is Enum:
            FILL[PLURAL[v.entity.key]][name] = v.default_value.name
        elif isinstance(v.default_value, (int, float, bool)):
            FILL[PLURAL[v.entity.key]][name] = v.default_value
print(LABEL, policyengine_us.__file__, len(V), "variables; defaults stored for", sum(map(len, FILL.values())), flush=True)


def situation(prog, hs, fill):
    s = {p: {} for p in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for i, h in enumerate(hs):
        n = lambda p: f"h{i}_{p}"
        for p, d in h["people"].items():
            e = {}
            for k, x in d.items():
                if k not in V:                      # an older version without this entry
                    continue
                if k in ("person_id", "parent_1_id", "parent_2_id"):
                    x = x + 1000 * (i + 1)
                e[k] = {YEAR: x}
            s["people"][n(p)] = e
        everybody = [n(p) for p in h["people"]]
        s["households"][f"h{i}"] = {"members": everybody, "state_code": {YEAR: H.STATE[prog]}}
        s["families"][f"h{i}"] = {"members": everybody}
        for j, g in enumerate(h["tax"]):
            s["tax_units"][f"h{i}_{j}"] = {"members": [n(p) for p in g], **{k: {YEAR: x} for k, x in h["taxd"].items()}}
        for j, g in enumerate(h["spm"]):
            s["spm_units"][f"h{i}_{j}"] = {"members": [n(p) for p in g]}
            if prog == "dc_ccsp":                       # the bill is an entry of the SPM unit
                s["spm_units"][f"h{i}_{j}"]["spm_unit_pre_subsidy_childcare_expenses"] = {YEAR: 14400 * sum("childcare_attending_days_per_month" in h["people"][p] for p in g)}
        for j, g in enumerate(h["mar"] or []):
            s["marital_units"][f"h{i}_{j}"] = {"members": [n(p) for p in g]}
    if hs[0]["mar"] is None:
        del s["marital_units"]
    if fill:
        for plural, group in s.items():
            for entries in group.values():
                for k, d in FILL[plural].items():
                    entries.setdefault(k, {YEAR: d})
    return s


def amounts(prog, hs, fill=False, period=MONTH, extra=()):
    sim = Simulation(situation=situation(prog, hs, fill))
    def per_home(name):
        x = np.asarray(sim.calculate(name, period), dtype=float)
        size = [len(h["people"]) if V[name].entity.key == "person" else len(h["spm"]) for h in hs]
        assert len(x) == sum(size), (name, len(x), sum(size))
        return [float(part.sum()) for part in np.split(x, np.cumsum(size)[:-1])]
    out = per_home(prog)
    return (out, *[per_home(n) for n in extra]) if extra else out


def safe(prog, hs, fill):
    try:
        return amounts(prog, hs, fill)
    except Exception as x:
        if len(hs) == 1:
            return [f"{type(x).__name__}: {str(x)[:200]}"]
        half = len(hs) // 2
        print("a pool of", len(hs), "failed:", type(x).__name__, str(x)[:200], flush=True) if len(hs) > 60 else None
        if len(hs) <= 4 or safe.failed > 40:
            safe.failed += 1
            return [f"{type(x).__name__}: {str(x)[:200]}"] * len(hs)
        return safe(prog, hs[:half], fill) + safe(prog, hs[half:], fill)
safe.failed = 0
FILLS = PROGS.split(",") if LABEL in ("main", "patched") else []


def alone():
    """The homes that compare.py chose, one by one, month by month over the year."""
    for prog in PROGS.split(","):
        chosen = json.load(open(f"{OUT}/alone-{prog}.json"))
        out = []
        for name, h in chosen:
            total = 0.0
            try:
                sim = Simulation(situation=situation(prog, [h], False))
                for m in range(1, 13):
                    total += float(np.asarray(sim.calculate(prog, f"2026-{m:02d}"), dtype=float).sum())
            except Exception as x:
                total = f"{type(x).__name__}: {str(x)[:150]}"
            out.append((name, total))
        json.dump(out, open(f"{OUT}/alone-{prog}-{LABEL}.json", "w"))


def main():
    for prog in PROGS.split(","):
        began = time.time()
        E = list(H.indiana() if prog == "in_ssp_rcap" else H.entries(prog))
        todo = {}      # canon -> home
        for e in E:
            todo[e["key"]] = e["home"]
            k = e["kernel"] if "kernel" in e else H.kernel(prog, e["fam"], e["inc"])
            for one in k if isinstance(k, list) else [k]:
                if one:
                    todo.setdefault(H.canon(one), one)
        filled = {e["key"] for e in E if e["mar"] != "omit" and (prog == "in_ssp_rcap" or e["inc"] in ("15" if prog == "va_tanf" else "12"))}
        result = {}
        for fill in (False, True) if prog in FILLS else (False,):
            pools = collections.defaultdict(list)
            for key, h in todo.items():
                if not fill or key in filled:
                    pools[H.signature(h)].append((key, h))
            count, start = 0, time.time()
            for pool in pools.values():
                for at in range(0, len(pool), 400 if not fill else 120):
                    part = pool[at:at + (400 if not fill else 120)]
                    count += 1
                    for (key, _), x in zip(part, safe(prog, [h for _, h in part], fill)):
                        result.setdefault(key, [None, None])[fill] = x
            print(LABEL, prog, "filled" if fill else "plain", count, "pools,", sum(map(len, pools.values())), "homes,", round(time.time() - start), "s", flush=True)
        r = random.Random(7)
        off = []
        for key in r.sample(sorted(todo), 8):
            x = safe(prog, [todo[key]], False)[0]
            if isinstance(x, str) or isinstance(result[key][0], str) or abs(x - result[key][0]) > 0.02:
                off.append((key[:300], result[key][0], x))
        print(LABEL, prog, "8 homes alone, other than in their pool:", len(off), off[:3], flush=True)
        json.dump(result, open(f"{OUT}/{LABEL}-{prog}.json", "w"))
        print(LABEL, prog, "done in", round(time.time() - began), "s", flush=True)


if __name__ == "__main__":
    alone() if len(sys.argv) > 5 else main()
