"""The repository's own YAML cases as aimed households: each alone, blank and filled, compared on the outputs the case names."""
import collections, json, os, pathlib, random, sys, time
import numpy as np, yaml
sys.path.insert(0, sys.argv[2])
import fz
from fz import V, PLURAL, ALL, Simulation, ASKERS, TREE, calc, compare, explain

BASE = pathlib.Path(TREE) / "policyengine_us/tests/policy/baseline"
SPM = {p: k for k, p in PLURAL.items()}


def files():
    found = {}
    names = {n for a in ASKERS for n in a["defines"]}
    for a in ASKERS:
        rel = pathlib.Path(a["file"]).parent.relative_to("variables") if a["file"].startswith("variables/") else None
        if rel is not None and len(rel.parts) >= 3 and (BASE / rel).is_dir():
            for f in (BASE / rel).rglob("*.yaml"):
                found[f] = a["file"]
    for f in BASE.rglob("*.yaml"):
        if f.stem in names:
            found.setdefault(f, "by name")
    out = sorted(found)
    if os.environ.get("ONLYFILES"):
        out = [f for f in out if f.stem in os.environ["ONLYFILES"].split(",")]
    random.Random(7).shuffle(out)
    return out


def key(name, period):
    period = str(period)
    return period[:4] if V[name].definition_period in ("year", "eternity") and len(period) == 7 else period


def entries(d, period):
    return {n: ({str(k): x for k, x in v.items()} if isinstance(v, dict) else {key(n, period): v}) for n, v in d.items()}


def convert(case):
    period = str(case["period"])
    given = case.get("input") or {}
    s = {p: {} for p in PLURAL.values()}
    if any(p in given for p in PLURAL.values()):
        for plural, group in given.items():
            for who, d in group.items():
                d = dict(d or {})
                members = d.pop("members", None)
                bad = [n for n in d if n not in V]
                if bad:
                    raise ValueError(f"unknown {bad[:3]}")
                s[plural][who] = {**({"members": members} if members is not None else {}), **entries(d, period)}
    else:
        s["people"]["person"] = {}
        for n, v in given.items():
            plural = PLURAL[V[n].entity.key]
            s[plural].setdefault("person" if plural == "people" else plural, {}).update(entries({n: v}, period))
    people = list(s["people"])
    for plural in s:
        if plural != "people":
            if not s[plural]:
                s[plural][plural] = {"members": people}
            for d in s[plural].values():
                d.setdefault("members", people)
                if isinstance(d["members"], str):
                    d["members"] = [d["members"]]
    return s, period


def filled(s, year, fill):
    out = {p: {w: dict(d) for w, d in g.items()} for p, g in s.items()}
    for plural, group in out.items():
        wanted = [(n, d) for n, d in fz.FILL[plural].items() if n in fill]
        for d in group.values():
            for n, x in wanted:
                if n not in d:
                    d[n] = {year: x}
    return out


def flat_outputs(case, s, period):
    want = []
    def add(n, v):
        if n in V:
            want.extend([(n, str(k)) for k in v] if isinstance(v, dict) and all(str(k)[:4].isdigit() for k in v) else [(n, period)])
    for n, v in (case.get("output") or {}).items():
        if n in PLURAL.values():
            for d in (v or {}).values():
                for m, x in (d or {}).items():
                    add(m, x)
        else:
            add(n, v)
    return list(dict.fromkeys(want))


def result(s, want, year=None, fill=frozenset()):
    sim = Simulation(situation=filled(s, year, fill) if fill else s)
    return {f"{n}@{p}": calc(sim, n, p) for n, p in want}


def expected_ok(case, got, s, period):
    """The blank run gives what the case expects, for the outputs that are easy to read."""
    for n, v in (case.get("output") or {}).items():
        if n in V and not isinstance(v, dict):
            x = got[f"{n}@{period}"]
            if isinstance(x, str):
                return False
            try:
                w = np.atleast_1d(np.asarray(v)).astype(float); y = x.astype(float)
                if not np.all(np.abs(y - w) <= max(2, float(case.get("absolute_error_margin") or 0))):
                    return False
            except (ValueError, TypeError):
                if not np.all(x.astype(str) == np.atleast_1d(np.asarray(v)).astype(str)):
                    return False
    return True


stats, by_cause, examples = collections.Counter(), collections.defaultdict(list), {}
todo = files()[fz.SHARD::fz.SHARDS]
print("test files in this part:", len(todo), flush=True)
Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
for number, f in enumerate(todo):
    if time.time() - fz.T0 > fz.BUDGET or number >= fz.LIMIT:
        print("BUDGET reached, files left out:", len(todo) - number); break
    rel = str(f).split("baseline/")[-1]
    try:
        cases = yaml.load(f.read_text(), Loader)
    except Exception as e:
        stats["files not read"] += 1; continue
    per_file = 0
    for case in cases if isinstance(cases, list) else [cases]:
        stats["cases"] += 1
        if case.get("reforms") or (case.get("input") or {}).get("axes"):
            stats["left out: reform or axes"] += 1; continue
        if per_file >= 25:
            stats["left out: over 25 in one file"] += 1; continue
        try:
            s, period = convert(case); want = flat_outputs(case, s, period); year = period[:4]
            a = result(s, want)
        except Exception as e:
            stats["left out: not converted"] += 1; continue
        if not want or not expected_ok(case, a, s, period):
            stats["left out: blank run is not the case's result"] += 1; continue
        per_file += 1
        try:
            b = result(s, want, year, ALL)
        except Exception as e:
            stats["filled run fails"] += 1
            print(f"FILLED RUN FAILS {rel} :: {case.get('name')}: {type(e).__name__}: {str(e)[:300]}", flush=True)
            b = {n: f"{type(e).__name__}" for n in a}
        stats["compared"] += 1
        diff = compare(a, b)
        if not diff:
            continue
        stats["differ"] += 1
        target = sorted(diff)[0]; one = [tuple(target.rsplit("@", 1))]
        base = {target: a[target]}
        def differs(fill):
            try:
                return bool(compare(base, result(s, one, year, fill)))
            except Exception:
                return True
        cause = next((c for c in by_cause if differs(frozenset(c))), None)
        if cause is None:
            if not differs(ALL):
                stats["unstable"] += 1; print("UNSTABLE", rel, case.get("name"), target); continue
            cause = tuple(sorted(explain(differs, sorted(ALL))[0]))
            before = fz.ASKED.copy(); fz.WHO.clear(); fz.WHO.update(cause)
            r = result(s, want, year, frozenset(cause))
            asked = sorted(f"{x}:{l} asks {n}" for x, l, n in (fz.ASKED - before) if n in cause)[:8]; fz.WHO.clear()
            examples[cause] = dict(cause=cause, file=rel, case=str(case.get("name"))[:200], period=period, asked=asked, differ={n: [a[n] if isinstance(a[n], str) else a[n].tolist(), b[n] if isinstance(b[n], str) else b[n].tolist()] for n in list(diff)[:6]}, input=case.get("input"))
            print("CAUSE " + json.dumps(examples[cause], default=str, separators=(",", ":"))[:3500], flush=True)
        by_cause[cause].append(f"{rel} :: {str(case.get('name'))[:120]}")
    if number % 25 == 0:
        print(f"{number + 1} files, {stats['compared']} compared, {stats['differ']} differ, {time.time() - fz.T0:.0f} s", flush=True)
print("STATS " + json.dumps(stats))
for c, names in sorted(by_cause.items(), key=lambda kv: -len(kv[1])):
    print(f"BY {'+'.join(c)}: {len(names)} cases; " + " | ".join(names[:6]))
for (x, l, n), k in sorted(fz.ASKED.items()):
    v = V[n]
    print(f"ASKED {x} {n} {'plain' if n in ALL else 'plain-not-filled' if v.is_input_variable() else 'formula'} {getattr(v.default_value, 'name', v.default_value)} {k}")
