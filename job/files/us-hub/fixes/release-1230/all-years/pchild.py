"""One version of policyengine-us, kept loaded, for the check of all years. The first part is child.py's own (same households, same sums);
the answers here name the place where a result stops. One JSON line in, one out."""
import json, os, pathlib, re, sys, time, traceback

_up = pathlib.Path(__file__).resolve().parent.parent / "child.py"
exec(compile(_up.read_text().split("\ndef main():")[0], "child.py", "exec"))


_yearly = situation


def situation(homes, year):
    """As in child.py; an entry named "variable@1984-11" counts for that month only, also one of the year before."""
    s = _yearly(homes, year)
    for members in s.values():
        for entries in members.values():
            for key in [k for k in entries if "@" in k]:
                name, _, when = key.partition("@")
                entries.setdefault(name, {})[when] = next(iter(entries.pop(key).values()))
    return s


def told(error):
    """First line of an error, and the last place inside the model's own files where it happened."""
    frames = [f for f in traceback.extract_tb(error.__traceback__) if f.filename.startswith(repo + "/policyengine_us/")]
    inside = [f for f in frames if "/variables/" in f.filename or "/tools/" in f.filename or "/reforms/" in f.filename] or frames
    where = f"{inside[-1].filename.replace(repo + '/', '')}:{inside[-1].lineno}" if inside else "?"
    if os.environ.get("TRACE"):  # still.py: also the last rule on the way, when the place is a helper that wraps the engine
        where += "".join(f" < {f.filename.replace(repo + '/', '')}:{f.lineno} {(f.line or '')[:90]}" for f in [f for f in frames if "/variables/" in f.filename][-2:])
    first = next((l.strip() for l in str(error).splitlines() if l.strip()), "")
    return f"ERROR {type(error).__name__}: {first[:260]} @@ {where}"


def keyed(homes, year, keys, only_status=False):
    """keys: "tanf", or "snap@07" for one month. Rows for each home, or None/an error for each key."""
    # a simulation that starts before 2015 is refused by both versions (reform switches begin in 2015), so an earlier year is asked of a default one, as a test or a user does
    sim = Simulation(situation=situation(homes, year), **(dict(start_instant=f"{min(year, 2024)}-01-01") if year >= 2015 else {}))
    owner = {k: np.array([int(re.match(r"h(\d+)", str(i))[1]) for i in population.ids]) for k, population in sim.populations.items()}
    out = {}
    for number, key in enumerate(keys):
        if number % 400 == 399 and dates_held() > 30:
            forget()
        name, _, month = key.partition("@")
        try:
            if name in TOTALS:
                entity, values = "household", np.asarray(add(sim.populations["household"], periods.period(str(year)), [n for n in TOTALS[name] if n in SYSTEM.variables]))
            else:
                v = sim.tax_benefit_system.variables.get(name)
                if v is None:
                    out[key] = "ABSENT"; continue
                entity, values = v.entity.key, np.asarray(sim.calculate(name, f"{year}-{month}" if month else str(year), decode_enums=True))
            if only_status:
                out[key] = None; continue
            rows = [[] for _ in homes]
            for o, x in zip(owner[entity], values.tolist()):
                rows[o].append(round(x, 3) if isinstance(x, float) else x)
            out[key] = rows
        except Exception as error:
            out[key] = told(error)
    return out


import gc, resource
TREE = SYSTEM.__dict__.get("shared_parameters")
TREE = SYSTEM.parameters if TREE is None else TREE
NODES = [TREE, *TREE.get_descendants()]
dates_held = lambda: max(len(getattr(n, "_at_instant_cache", None) or ()) for n in NODES[:400])


def forget():
    """Drop the amounts of every date that was asked for: each part of the tree keeps its own, and they take gigabytes (a runner was stopped at 15 GB). They are only copies, worked out again when needed."""
    getattr(SYSTEM, "_parameters_at_instant_cache", {}).clear()
    for n in NODES:
        held_ = getattr(n, "_at_instant_cache", None)
        if held_:
            held_.clear()


gc.collect(); gc.freeze()  # what is loaded stays; then each finished simulation can be cleared away quickly
held = None
for line in sys.stdin:
    ask = json.loads(line)
    try:
        began = time.time()
        if ask.get("year") != held:  # drop another year's amounts, so that memory stays small
            held = ask.get("year"); forget()
        got = meta() if ask["do"] == "meta" else keyed(ask["homes"], ask["year"], ask["keys"], ask.get("status", False))
        reply = {"ok": got, "seconds": round(time.time() - began, 1)}
    except Exception as error:
        reply = {"error": told(error)}
    talk.write(json.dumps(reply) + "\n"); talk.flush()
    ask = got = reply = None; dates = dates_held()
    if dates > 40:
        forget()
    gc.collect()
    if dates > 40:
        print(f"memory: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.1f} GB at most so far, {dates} dates were held", file=sys.stderr, flush=True)
