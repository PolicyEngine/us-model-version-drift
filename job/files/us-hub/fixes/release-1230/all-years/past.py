"""Stage A of the all-years check, on a GitHub runner: made-up homes of 2005 to 2025 on two versions, and every variable once for each state and year.
SHARD of SHARDS; BASE, HEAD, TAG. ONLY (a pattern on the jobs' names) and LIMIT (jobs for each shard) are for small tests. Uses compare.py's checkout, results and homes; changes nothing there."""
import collections, json, os, pathlib, queue, random, re, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent)); sys.path.insert(1, str(HERE))
import compare as C  # noqa: E402
import households as H  # noqa: E402

BASE, HEAD = os.environ.get("BASE", ""), os.environ.get("HEAD", "")
SHARD, SHARDS = int(os.environ.get("SHARD", "0")), int(os.environ.get("SHARDS", "1"))
HALF = [int(x) for x in os.environ.get("HALF", "0 1").split()]  # "1 2": the second of two halves of this part, written as part 100 + SHARD, for a part that was too much for one runner
ONLY, LIMIT = os.environ.get("ONLY", ""), int(os.environ.get("LIMIT", "0"))
OUT = pathlib.Path("out", os.environ.get("TAG", "all-years")); OUT.mkdir(parents=True, exist_ok=True)
LATER, EARLIER = range(2015, 2026), range(2005, 2015)
SWEEP = (2008, 2010, 2012, 2013, 2014, 2015, 2017, 2020, 2022, 2024)
CALC = (1996, 2009, 2012, 2014, 2015)  # a calculated variable entered by hand, one run for each
EXTRA = "cdcc eitc ctc fcc_fpg_ratio ebb acp ccdf child_care_subsidies head_start early_head_start csfp".split()
MONTHS = {True: ("01", "04", "07", "10", "12"), False: ("01", "07", "10")}
say = C.say


class Child(C.Child):
    def __init__(self, repo):
        code = f"import sys,runpy; sys.path[:0]=[{C.CORE!r},{repo!r}]; sys.argv=['child',{repo!r}]; runpy.run_path({str(HERE / 'pchild.py')!r}, run_name='__main__')"
        self.p = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ))


def ask(pair, homes, year, keys, **more):
    for c in pair:
        c.ask(do="run", homes=homes, year=year, keys=keys, **more)
    got = [c.get() for c in pair]
    return [r["ok"] if "ok" in r else {k: "ERROR run " + r["error"][:300] for k in keys} for r in got]


bad = lambda v: isinstance(v, str)
def sign(text):
    """The same cause gives the same text: no home numbers, no dates."""
    text = re.sub(r"\bh\d+\w*", "#", text)
    return re.sub(r"\d{4}-\d\d(-\d\d)?|(?<=:)\d+$", "", text)


def linked(home, number):
    """Everybody's own id, and each child's parents by id."""
    for i, person in enumerate(home["people"]):
        person["person_id"] = 1000 * number + i + 1
    adults = home["marital_unit"][0]
    for i, person in enumerate(home["people"]):
        if i not in adults and person["age"] < 19:
            for n, a in enumerate(adults[:2]):
                person[f"parent_{n + 1}_id"] = 1000 * number + a + 1
    return home


def main():
    trees = {"old": "/w/base-tree", "new": "/w/head-tree"}
    C.fetch(trees["old"], BASE); C.fetch(trees["new"], HEAD)
    pairs = [(Child(trees["old"]), Child(trees["new"])) for _ in range(2)]
    for c in pairs[0]:
        c.ask(do="meta")
    A, B = (c.get() for c in pairs[0])
    if "error" in A or "error" in B:
        sys.exit(str(A.get("error")) + str(B.get("error")))
    A, B = A["ok"], B["ok"]; M0, M1 = A["variables"], B["variables"]
    say("loaded", len(M0), len(M1), "variables")
    for M in (M0, M1):
        for name in ("state_supplement", "snap_in_year", "ssi_in_year", "msp_in_year", "state_unemployment_insurance"):
            M[name] = dict(entity="household", type="float", period="year", unit="currency-USD", file="", adds=[], input=False, options=None, default=0.0)
    known = lambda n: n in M0 and n in M1 and M0[n]["entity"] == M1[n]["entity"]
    comparable = lambda n: known(n) and M1[n]["type"] in ("bool", "int", "float", "Enum") and M0[n]["period"] == M1[n]["period"] and M1[n]["period"] in ("year", "month", "eternity")
    plain = lambda n: known(n) and M0[n]["input"] and M1[n]["input"] and M1[n]["type"] in ("bool", "int", "float", "Enum") and M1[n]["entity"] != "marital_unit" and M1[n]["period"] != "day" and not H.SKIP.match(n)
    T = {k: {x.split("\t")[1]: x.split()[2] for x in subprocess.run(["git", "-C", w, "ls-tree", "-r", "HEAD"], check=True, capture_output=True, text=True).stdout.splitlines()} for k, w in trees.items()}
    changed = {f for f in T["old"].keys() | T["new"].keys() if T["old"].get(f) != T["new"].get(f) and f.startswith("policyengine_us/") and "/tests/" not in f}
    read = {f: pathlib.Path(trees["new"], f).read_text(errors="replace") for f in {m["file"] for m in M1.values()} if f and pathlib.Path(trees["new"], f).is_file()}
    words = lambda n: {w for w in re.findall(r"[\"']([a-z]\w+)[\"']", read.get(M1[n]["file"], "")) if w in M1}
    main_out = [n for n in dict.fromkeys(C.MAIN + EXTRA) if comparable(n)]
    detail = sorted(({n for M in (A, B) for l in M["lists"].values() for n in l} | {n for n in M1 if M1[n]["file"] in changed} | {x for n in ("state_income_tax", "tanf", "child_care_subsidies", "liheap", "income_tax", "total_unemployment_compensation") for x in M1.get(n, {}).get("adds", [])} | set(C.SUPPLEMENTS)))
    detail = [n for n in detail if comparable(n) and not (M0[n]["input"] and M1[n]["input"]) and n not in main_out]
    level = {n for n in M1 if M1[n]["file"] in changed}
    for f in changed:
        if "/parameters/gov/" in f and f.endswith(".yaml"):
            stem = f.replace("policyengine_us/parameters/", "").replace("/", ".").rsplit(".", 2)[0]
            level |= {n for n in M1 if stem in read.get(M1[n]["file"], "")}
    first = set(level); seen, inputs, calculated = set(level), [], set()
    for step in range(4):
        inputs += sorted(n for n in level if M1[n]["input"])
        level = {w for n in level if not M1[n]["input"] for w in words(n)} - seen
        if step == 0:  # what a changed rule reads directly and works out: somebody may enter it, and then the rule above it is reached with nothing below
            calculated = {n for n in level | first if comparable(n) and not M1[n]["input"] and not M0[n]["input"] and M1[n]["entity"] != "marital_unit" and not H.SKIP.match(n)}
        seen |= level
    inputs = [n for n in dict.fromkeys(inputs) if plain(n)]; everything = sorted(n for n in M1 if plain(n)); calculated = sorted(calculated)
    supplement, level = collections.defaultdict(set), {n: n[:2].upper() for n in C.SUPPLEMENTS if n in M1}
    done = dict(level)
    for _ in range(6):
        for n, s in level.items():
            if plain(n):
                supplement[s].add(n)
        level = {w: s for n, s in level.items() for w in words(n) if w not in done and w[:3] == s.lower() + "_"}
        done.update(level)
    supplement = {s: sorted(v) for s, v in supplement.items()}
    own = {s: [n for n in inputs if n.startswith(s.lower() + "_")] for s in H.STATES}
    say(len(changed), "files differ;", len(main_out), "main results,", len(detail), "more;", len(inputs), "inputs,", len(calculated), "calculated variables read by changed rules;", len(everything), "plain inputs")

    def keys_of(names, early, year):
        months = MONTHS[early]
        return [k for n in names for k in ([f"{n}@{m}" for m in months] if M1[n]["period"] == "month" else [n])]

    # ---- the homes of one year
    def homes_of(year):
        early = year < 2015; ps = 2 if year >= 2020 else 1; out = []
        def add(kind, homes):
            out.extend((f"{kind}|{year}|{i}", C.settle(h, M1)) for i, h in enumerate(homes))
        for kind in H.KINDS:
            add(kind, H.make(kind, year, ps, known))
        for name in H.ENTERED:
            if known(name):
                add(f"entered:{name}", H.make(f"entered:{name}", year, 1, known))
        add("every_input", H.every_input(year, everything, M1, copies=1))
        add("changed_states", H.changed_states(year, H.STATES, 51 * (4 if early else 10), inputs, M1, lambda n: known(n) and M0[n]["input"] and M1[n]["input"]))
        add("state_supplement_settings", H.supplement_homes(year, 1 if early else 2, supplement, M1))
        add("unemployment_claims", H.unemployment_claims(year, 1 if early else 2, everything, M1))
        add("changed_inputs", H.changed_inputs(year, 1, inputs, M1))
        r = random.Random(f"release links {year}")
        add("parent_links", [linked(H.build(r, s, r.choice(H.FAMILY + ["three_gen", "grown_child"]), 0.8)[0], n + 1) for n, s in enumerate(H.STATES * ps)])
        return out

    def group(h):
        names = {n for p in h["people"] for n in p} | {n for d in h["given"].values() for n in d}
        return " ".join(sorted(n for n in names if n not in ("age", "state_code") and not (M0[n]["input"] and M1[n]["input"])))
    state = lambda h: h["given"]["household"]["state_code"]

    # ---- six homes of a state for "every variable once": plain ones, then with that state's own entries and parents' ids
    def sweep_homes(s, year, entries):
        r = random.Random(f"release sweep {s} {year} {entries}"); homes = []
        for n, shape in enumerate(["single_parent", "couple_kids", "single_elder", "three_gen", "couple", "grown_child"]):
            home, _ = H.build(r, s, shape, 1 if n in (0, 1, 4) else 0.4)
            if home["people"][0].get(H.W, 0) > 30000 and n < 2:
                home["people"][0][H.W] = H.money(r, 3000, 14000)
            if entries:
                if n in (0, 1, 3):
                    linked(home, n + 1)
                for name in r.sample(own[s], min(len(own[s]), 6)) + r.sample(inputs, 4):
                    if name[:2].upper() not in H.STATES or name[2:3] != "_" or name in own[s]:
                        H.put(r, home, name, M1[name])
                if n == 3:
                    home["people"][-1]["is_disabled"] = True
            homes.append(C.settle(home, M1))
        return homes

    jobs = []  # (name, year, members, keys, early, kind of job)
    for year in (*EARLIER, *LATER):
        early = year < 2015; groups = collections.defaultdict(list)
        for ident, h in homes_of(year):
            g = group(h); kind = ident.split("|")[0]
            groups[(state(h) if early and not g else "" if early else kind, g)].append((ident, h))
        for (what, g), members in groups.items():
            size = 120 if early else 500
            for a in range(0, len(members), size):
                near = [k for n in detail if early and not g and n[:2].upper() == what and n[2:3] == "_" for k in ([f"{n}@{m}" for m in ("01", "07", "12")] if M1[n]["period"] == "month" else [n])]  # before 2015 a sum over all programs often stops on both sides, so the state's own results are asked as well
                jobs.append((f"homes {year} {what} {g}", year, members[a:a + size], keys_of(main_out, early, year) + near, early, "homes", g))
    for year in CALC:
        for name in calculated if year > 1996 else [n for n in calculated if n.startswith("wi_works")]:  # 1996 only for Wisconsin Works, a known stop
            r = random.Random(f"release calculated {name} {year}"); homes = []; mine = name[:2].upper() if name[:2].upper() in H.STATES and name[2:3] == "_" else None
            for n in range(3):
                home, _ = H.build(r, mine or r.choice(H.STATES), r.choice(H.FAMILY + ["single", "single_elder"] if n else H.FAMILY), 0.8)
                H.put(r, home, name, M1[name] if M1[name]["type"] != "bool" else dict(M1[name], default=n == 1), 0.6); homes.append((f"calc:{name}|{year}|{n}", C.settle(home, M1)))
            near = [n for n in detail if n[:2].upper() not in H.STATES or n[2:3] != "_" or n[:2].upper() == mine]
            jobs.append((f"calc {year} {name}", year, homes, keys_of(main_out + near, year < 2015, year), year < 2015, "calc", name))
    names = [n for n in M1 if comparable(n)]
    for year in SWEEP:
        keys = [k for n in names for k in ([f"{n}@{m}" for m in (("01", "07", "12") if year < 2015 else ("01", "07"))] if M1[n]["period"] == "month" else [n])]
        for s in H.STATES:
            for entries in ((0, 1) if year < 2015 else (1,)):
                jobs.append((f"sweep {year} {s} {'entries' if entries else 'plain'}", year, [(f"sweep{entries}:{s}|{year}|{i}", h) for i, h in enumerate(sweep_homes(s, year, entries))], keys, year < 2015, "sweep", ""))
    for year, some in ((1985, "CA NY WI DC"), (1996, "CA NY WI DC"), (1997, "WI")):  # older than the homes: only a look at whether the check would see such years
        keys = [k for n in names for k in ([f"{n}@{m}" for m in ("01", "07", "12")] if M1[n]["period"] == "month" else [n])]
        for s in some.split():
            jobs += [(f"sweep {year} {s} {'entries' if e else 'plain'}", year, [(f"sweep{e}:{s}|{year}|{i}", h) for i, h in enumerate(sweep_homes(s, year, e))], keys, True, "sweep", "") for e in (0, 1)]
    counts, sizes = collections.Counter(), collections.Counter()
    for j in jobs:
        sizes[j[5]] += 1
        if j[5] == "homes":
            for ident, _ in j[2]:
                counts["|".join(ident.split("|")[:2])] += 1
    if ONLY:
        jobs = [j for j in jobs if re.search(ONLY, j[0])]
    # each runner gets neighbouring years with about the same work (seconds measured on 28 December), so a version holds the amounts of one or two years at a time
    sweeps = {2015: 266, 2017: 304, 2020: 402, 2022: 320, 2024: 365}
    load = lambda j: {"sweep": sweeps.get(j[1], 172), "calc": 8 if j[4] else 3, "homes": 26 if j[4] else 15 + 0.4 * len(j[2])}[j[5]]
    jobs.sort(key=lambda j: (j[1], -load(j), j[0])); whole, passed, mine = sum(map(load, jobs)), 0.0, []
    for j in jobs:
        if min(SHARDS - 1, int(passed * SHARDS / whole)) == SHARD:
            mine.append(j)
        passed += load(j)
    mine = mine[HALF[0]::HALF[1]]; todo = queue.Queue()
    for j in mine[:LIMIT or None]:
        todo.put(j)
    say("jobs in all", dict(sizes), "homes", sum(counts.values()), "; here", todo.qsize(), "of", sorted({j[1] for j in mine}), "expected", round(sum(map(load, mine)) / 2), "s")

    report = dict(base=BASE, head=HEAD, shard=SHARD, shards=SHARDS, years=[*EARLIER, *LATER], counts=collections.Counter(), alive={}, movers=[], stops=[], failures=[], refused=collections.Counter(), claims={}, absent=[], signs=[], rows=[], examples={}, sweep_rows=[], sweep_counts=[],
                  company=collections.Counter(), moves_early=collections.Counter(), answers=collections.Counter(), results_absent=[n for n in C.MAIN + EXTRA if not known(n)])
    if SHARD == 0:
        report["interface"] = dict(variables_gone=sorted(set(M0) - set(M1)), variables_new=sorted(set(M1) - set(M0)), parameters_gone=sorted(set(A["parameters"]) - set(B["parameters"])), changed=[])
    lock, signs, spent, sims = threading.Lock(), {}, collections.Counter(), collections.Counter()

    def number(text):
        s = sign(text)
        if s not in signs:
            signs[s] = len(signs); report["signs"].append(text[:420])
        return signs[s]

    def stop(ident, h, year, key, x, y, kind):
        """One result of one home that answers on one side and stops on the other, seen with the home by itself."""
        side = "new" if bad(y) else "old"; n = number(y if side == "new" else x)
        report["rows"].append([ident, state(h), key, side, n])
        if (n, side) not in report["examples"] or len(report["examples"][n, side]) < 3:
            report["examples"].setdefault((n, side), []).append(dict(id=ident, year=year, key=key, home=h, group=kind))

    def alone(pair, members, year, keys, kind, compare=None):
        """Each home by itself, for the results that failed in company."""
        for ident, h in members:
            x, y = ask(pair, [h], year, keys); sims[kind] += 1
            with lock:
                for k in keys:
                    p, q = x.get(k, "ABSENT"), y.get(k, "ABSENT")
                    if bad(p) != bad(q):
                        stop(ident, h, year, k, p, q, kind)
                    elif bad(p):
                        report["refused"][number(p) if sign(p) == sign(q) else -1] += 1
                    elif compare:
                        compare(ident, h, k, p[0], q[0])

    def one(pair, job):
        name, year, members, keys, early, what, g = job
        x, y = ask(pair, [h for _, h in members], year, keys, **({"status": True} if what == "sweep" else {})); sims[what] += 1
        failed = [k for k in keys if bad(x.get(k, "ABSENT")) or bad(y.get(k, "ABSENT"))]
        if what == "sweep":
            differ = [k for k in failed if bad(x[k]) != bad(y[k])]
            other = [k for k in failed if bad(x[k]) and bad(y[k]) and sign(x[k]) != sign(y[k])]
            with lock:
                report["sweep_counts"].append([year, state(members[0][1]), g or name.split()[-1], len(keys), len(failed) - len(differ), len(differ), len(other)])
                for k in differ:
                    side = "new" if bad(y[k]) else "old"; n = number(y[k] if side == "new" else x[k])
                    report["sweep_rows"].append([year, state(members[0][1]), k, side, n])
                    if (n, side) not in report["examples"]:
                        report["examples"][n, side] = [dict(id=members[0][0], year=year, key=k, home=[h for _, h in members], group="sweep")]
            if other:  # both stop, at different places: one home by itself may answer on one side
                alone(pair, members, year, other, "sweep-other")
            return
        found = collections.defaultdict(dict)

        def compare(ident, h, k, p, q):
            tally = report["alive"].setdefault(k, [0, 0, 0]) if not early else [0, 0, 0]; some = lambda r: any(v not in (0, 0.0, False, "NONE", "") for v in r)
            report["answers"][f"{year} {k.split('@')[0]}"] += 1
            tally[0] += some(p); tally[1] += some(q)
            if C.moved(p, q):
                tally[2] += 1; found[ident][k] = [p, q]
        with lock:
            for k in keys:
                if k not in failed:
                    for (ident, h), p, q in zip(members, x[k], y[k]):
                        compare(ident, h, k, p, q)
            if what == "homes":
                for ident, _ in members:
                    report["counts"]["|".join(ident.split("|")[:2])] += 1
        if failed:
            same = [k for k in failed if bad(x[k]) and bad(y[k]) and sign(x[k]) == sign(y[k])]; rest = [k for k in failed if k not in same]
            if same and len(members) > 6:  # refused by both at the same place: seven homes by themselves; if one of them answers anywhere, all of them
                r = random.Random(name); some = r.sample(members, 6); answered = set(); refused = 0
                for ident, h in some:
                    p, q = ask(pair, [h], year, same); sims[what] += 1
                    answered |= {k for k in same if not (bad(p[k]) and bad(q[k]) and sign(p[k]) == sign(q[k]))}
                rest += sorted(answered)
                with lock:
                    for k in same:
                        if k not in answered:
                            report["refused"][number(x[k])] += len(members)
            elif same:
                rest += same
            if rest:
                before = len(report["rows"])
                alone(pair, members, year, rest, what, compare)
                with lock:
                    if len(report["rows"]) == before:
                        for k in rest:
                            if bad(x[k]) != bad(y[k]):
                                report["company"][f"{year} {k} " + sign(x[k] if bad(x[k]) else y[k])[:200]] += 1
        if early:
            with lock:
                for ident, ks in found.items():
                    report["moves_early"].update({f"{year} {k.split('@')[0]}" for k in ks})
            return
        if what == "homes" and found:
            homes = dict(members); order = sorted(found)
            p, q = ask(pair, [homes[i] for i in order], year, keys_of([n for n in detail if n[:2].upper() not in H.STATES or n[2:3] != "_" or n[:2].upper() in {state(homes[i]) for i in order}], False, year)); sims["detail"] += 1
            for j, i in enumerate(order):
                more = {k: [p[k][j], q[k][j]] for k in p if k in q and not bad(p[k]) and not bad(q[k]) and C.moved(p[k][j], q[k][j])}
                with lock:
                    report["movers"].append(dict(id=i, year=year, group=g, home=homes[i], moved=found[i], detail=dict(sorted(more.items())[:40])))

    def work(pair):
        while True:
            try:
                job = todo.get_nowait()
            except queue.Empty:
                return
            began = time.time()
            try:
                one(pair, job)
            except Exception as error:
                with lock:
                    report["failures"].append(f"the check itself: {job[0]}: {type(error).__name__} {str(error)[:300]}")
            took = time.time() - began
            with lock:
                spent[job[5] + (' early' if job[4] else '')] += took
            if took > 90 or ONLY:
                say(job[0][:90], len(job[2]), "homes", round(took), "s")
    threads = [threading.Thread(target=work, args=(p,)) for p in pairs]
    [t.start() for t in threads]; [t.join() for t in threads]
    report["files"] = {n: M1[n]["file"] for n in {k.split("@")[0] for m in report["movers"] for k in (*m["moved"], *m["detail"])} | {r[2].split("@")[0] for r in report["rows"] + report["sweep_rows"]} if n in M1}
    report["examples"] = [dict(sign=n, side=side, homes=v) for (n, side), v in report["examples"].items()]
    report["seconds"] = round(time.time() - C.start); report["spent"] = {k: round(v) for k, v in spent.items()}; report["sims"] = dict(sims)
    (OUT / f"A{100 * HALF[0] + SHARD}.json").write_text(json.dumps(report, separators=(",", ":")))
    say("time by kind of job", report["spent"], "runs", report["sims"])
    by = collections.Counter((r[0].split("|")[1], r[1], r[2].split("@")[0], r[3], r[4]) for r in report["rows"])
    say(sum(report["counts"].values()), "homes,", len(report["movers"]), "of 2015 to 2025 move;", len({r[0] for r in report["rows"]}), "homes stop on one side only;", len(report["sweep_rows"]), "stops in the sweep;", len(report["company"]), "only in company;", len(report["failures"]), "failures of the check")
    for (y, s, k, side, n), c in by.most_common(40):
        say(f"STOP {side} {y} {s} {k} x{c}: {report['signs'][n][:230]}")
    for (y, s, side, n), c in collections.Counter((r[0], r[1], r[3], r[4]) for r in report["sweep_rows"]).most_common(30):
        say(f"SWEEP {side} {y} {s} x{c}: {report['signs'][n][:230]}")
    for x in report["failures"][:5]:
        say(x)


if __name__ == "__main__":
    main()
