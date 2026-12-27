"""Only for a test run: made-up Arkansas homes on main and here, against amounts worked out apart from the model."""
import collections, json, os, pathlib, subprocess, sys, tempfile, time, traceback

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; TREE = "/w/change-tree"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
MAIN = "8aa0d397bde83a57b9c74fafeb4eab9cdb8e19ad"
sys.path.insert(0, str(HERE))
M = range(12); near = lambda a, b: abs(a - b) < .5


def fetch_main(folder):
    git = lambda *a: subprocess.run(["git", "-C", folder, *a], check=True, capture_output=True, text=True)
    subprocess.run(["git", "init", "-q", folder], check=True)
    git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN); git("checkout", "-q", "FETCH_HEAD")


def start(script, tree, *args):
    code = f"import sys, runpy\nsys.argv = {[str(HERE / script), CORE, tree, *args]!r}\nrunpy.run_path(sys.argv[0], run_name='__main__')"
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd="/")


def both(script, main, tmp, *before):
    for tree, name in ((main, "main"), (TREE, "new")):  # one at a time
        job = start(script, tree, *before, f"{tmp}/{script}-{name}"); text = job.communicate()[0]
        if job.returncode: raise RuntimeError(f"{script} {name}: " + text[-2500:])


def table(say, title, fams, law, main, new, flag, rows, limit=25):
    """law, main and new: (tea or snap, home, month)."""
    count = collections.Counter(); kinds = collections.defaultdict(collections.Counter); far = collections.Counter(); shown = 0; worst = collections.defaultdict(float); by_kind = collections.defaultdict(lambda: [0, 0]); lost = []; off = {"tea": (0, 0), "snap": (0, 0)}
    for i, f in enumerate(fams):
        for v, prog in enumerate(("tea", "snap")):
            l, a, b = law[v, i], main[v, i], new[v, i]
            x, y = all(near(p, q) for p, q in zip(a, l)), all(near(p, q) for p, q in zip(b, l))
            key = "both" if x and y else "only now" if y else "ONLY MAIN" if x else "neither"
            count[prog, key] += 1; kinds[prog, f["kind"]][key] += 1
            months = [m + 1 for m in M if abs(b[m] - l[m]) > abs(a[m] - l[m]) + .5]
            if months: o, d = off[prog]; off[prog] = (max(o, abs(b - l).sum()), max(d, abs(b - l).sum() - abs(a - l).sum()))
            if months: far[prog, "homes"] += 1; far[prog, "months"] += len(months); kinds[prog, f["kind"]]["FURTHER"] += 1
            if abs(b - l).sum() > abs(a - l).sum() + .5: far[prog, "homes over the year"] += 1
            if key in ("neither", "ONLY MAIN"): worst[prog, key] = max(worst[prog, key], abs((b - l).sum()))
            if key == "neither": d = (b - l).sum(); k = by_kind[prog, f["kind"]]; k[0] = min(k[0], d); k[1] = max(k[1], d)
            if key == "only now": worst[prog, "main's"] = max(worst[prog, "main's"], abs((a - l).sum()))
            if months or key == "ONLY MAIN": lost.append((prog, i, months))
    say(f"== {title}: {len(fams)} homes")
    for prog in ("tea", "snap"): say(f"   {prog}: " + ", ".join(f"{k} {count[prog, k]}" for k in ("both", "only now", "ONLY MAIN", "neither")) + f" | further than on main: {dict((k[1], n) for k, n in far.items() if k[0] == prog)} | largest a year: {dict((k[1], round(n)) for k, n in worst.items() if k[0] == prog)}" + (f" | homes that are further: up to {off[prog][0]:.0f} a year from the law, up to {off[prog][1]:.0f} more than on main" if far[prog, "homes"] else ""))
    if rows:
        for (prog, kind), c in sorted(kinds.items(), key=lambda x: (-x[1]["FURTHER"], -x[1]["ONLY MAIN"], x[0]))[:limit]:
            if c["FURTHER"] or c["ONLY MAIN"] or c["only now"] or c["neither"]: say(f"   {prog} | {kind} | {dict(c)}" + (f" | neither: {by_kind[prog, kind][0]:.0f} to +{by_kind[prog, kind][1]:.0f} a year" if c["neither"] else ""))
    for prog, i, months in lost[:rows]:
        v = 0 if prog == "tea" else 1; f = fams[i]; m = (months or [1])[0] - 1
        say(f"   LOSER {prog} #{i} {f['kind']} {f['year']} months {months} | month {m + 1}: law {law[0, i, m]:.0f}/{law[1, i, m]:.0f} main {main[0, i, m]:.0f}/{main[1, i, m]:.0f} now {new[0, i, m]:.0f}/{new[1, i, m]:.0f} | over the year from the law: main {abs(main[v, i] - law[v, i]).sum():.0f}, here {abs(new[v, i] - law[v, i]).sum():.0f}, largest month here {abs(new[v, i] - law[v, i]).max():.0f} | returns {f['taxes']} marital {[x for x in f['marital'] if len(x) > 1]}")
        say("         " + " ; ".join(f"{j + 1}: " + ",".join(f"{k}={str(x).replace(' ', '')}" for k, x in p.items() if x and k not in ("k12",)) + ("" if p.get("k12", True) else ",out-of-school") for j, p in enumerate(f["people"])))
    return count, far


def test_count(capsys):
    began = time.time()

    def say(*a):
        with capsys.disabled(): print("COUNT", *a, flush=True)

    say("start"); failures = []

    def part(name, work):
        try: work()
        except Exception: failures.append(name); say("PART FAILED", name, traceback.format_exc()[-1800:])
        say(f"-- {name}: {time.time() - began:.0f} s")

    with tempfile.TemporaryDirectory() as tmp:
        main = f"{tmp}/main-tree"; fetch_main(main)

        def early():
            both("early.py", main, tmp)
            a, b = (json.load(open(f"{tmp}/early.py-{n}")) for n in ("main", "new")); same = 0; groups = collections.defaultdict(list)
            for k, x in a.items():
                home, year, var = k.split(" | "); y = b[k]
                if isinstance(x, str): groups["main stops, here " + (("too, with the same message" if x == y else "too, with another message") if isinstance(y, str) else "an answer") + ": " + x[:110]].append((home, year, var)); continue
                if x == y: same += 1; continue
                groups["STOPS HERE: " + y if isinstance(y, str) else f"differs: main {x}, here {y}"].append((home, year, var))
            say("== years 1996 to 2012: same answer", same)
            for k, rows in sorted(groups.items()):
                homes = collections.defaultdict(set)
                for home, year, var in rows: homes[home, var].add(int(year))
                say("  ", k, len(rows))
                if not k.startswith("main stops") or "another" in k:
                    for (home, var), years in list(homes.items())[:14]: say("      ", home, var, f"{min(years)}-{max(years)}")

        part("early years", early)
        import homes, named

        def run(sets, name):
            fams = [f for s in sets.values() for f in s]; json.dump(fams, open(f"{tmp}/{name}.json", "w"))
            for tree, n in ((main, "main"), (TREE, "new")):  # one at a time
                job = start("sim.py", tree, f"{tmp}/{name}.json", f"{tmp}/{name}-{n}.npz"); text = job.communicate()[0]
                if job.returncode: raise RuntimeError(n + ": " + text[-2500:])
            return [np.load(f"{tmp}/{name}-{n}.npz")["amounts"] for n in ("main", "new")]

        def single():
            a, b = run(dict(all=named.ALL), "named"); say("== single households, TEA and SNAP: main / here / by hand")
            for i, f in enumerate(named.ALL):
                cells = []
                for k, x in f["hand"].items():
                    v = 0 if k[0] == "t" else 1; get = (lambda r: r[v, i].sum()) if k[1:] == "y" else (lambda r: r[v, i, int(k[1:]) - 1])
                    cells.append(f"{k} {get(a):.0f} / {get(b):.0f} / {x}" + ("" if near(get(b), x) else " *" if near(get(a), get(b)) else " **" if abs(get(b) - x) > abs(get(a) - x) + .5 else " *closer"))
                say(f"   {f['kind']} | " + "; ".join(cells) + f" | year tea {a[0, i].sum():.0f} / {b[0, i].sum():.0f}, snap {a[1, i].sum():.0f} / {b[1, i].sum():.0f}, two families {b[2, i].max():.0f}")

        part("single households", single)

        def drawn():
            sets = dict(first=homes.first(), **homes.new()); a, b = run(sets, "drawn"); at = 0
            for name, fams in sets.items():
                n = len(fams); x, y = a[:, at:at + n], b[:, at:at + n]; at += n
                law = np.array([homes.law(f) for f in fams]).transpose(1, 0, 2)
                flagged = y[2].max(1) > 0; moved = np.abs(x[:2] - y[:2]).max((0, 2)) > .5
                if name == "first":
                    old = np.array([[[homes.gen2.law(f, f["year"], (m,))[k + str(m)] for m in (1, 7)] for k in ("tea", "snap")] for f in fams]).transpose(1, 0, 2)
                    ok = lambda r, v: (np.abs(r[v][:, [0, 6]] - old[v]) < .5).all(1)
                    say("   one unit for each home, January and July: " + "; ".join(f"{p} both {(ok(x, v) & ok(y, v)).sum()}, only now {(~ok(x, v) & ok(y, v)).sum()}, only main {(ok(x, v) & ~ok(y, v)).sum()}, neither {(~ok(x, v) & ~ok(y, v)).sum()}" for v, p in enumerate(("tea", "snap"))))
                    far = np.array([(np.abs(y[v][:, [0, 6]] - old[v]) > np.abs(x[v][:, [0, 6]] - old[v]) + .5).any(1) for v in (0, 1)]).any(0); say("   further by that measure:", far.sum())
                    split = [i for i, f in enumerate(fams) if len(homes.groups(f)) > 1]; part_of = [i for i in split if not any(p["cofa"] or p["ssi"] and p["support"] for p in fams[i]["people"])]
                    table(say, "homes with two families among the first 10,000, as in the check", [fams[i] for i in part_of], law[:, part_of], x[:, part_of], y[:, part_of], y[2][part_of], 12)
                    table(say, "all homes with two families among the first 10,000", [fams[i] for i in split], law[:, split], x[:, split], y[:, split], y[2][split], 12)
                table(say, name, fams, law, x, y, y[2], {"first": 24, "mixed": 24}.get(name, 6), 90 if name == "first" else 12)
                say(f"   homes that the entries show as two families: {flagged.sum()}, of those moved from main: {(flagged & moved).sum()}; other homes moved: {(~flagged & moved).sum()}; largest move a year: tea {np.abs((y - x)[0].sum(1)).max():.0f}, snap down {(y - x)[1].sum(1).min():.0f}, up {(y - x)[1].sum(1).max():.0f}")
                for what, has in (("with a Compact resident in 2024", lambda f: f["year"] == 2024 and any(p["cofa"] for p in f["people"])), ("with support on an adult on SSI in 2022", lambda f: f["year"] == 2022 and any(p["ssi"] and p["age"] >= 18 and p["support"] for p in f["people"])), ("with support on an adult on SSI in 2024", lambda f: f["year"] == 2024 and any(p["ssi"] and p["age"] >= 18 and p["support"] for p in f["people"]))):
                    of = [i for i, f in enumerate(fams) if has(f)]
                    if of:
                        dt, ds = ((y - x)[v][of].sum(1) for v in (0, 1)); say(f"   {what}: {len(of)} homes, move a year: tea {dt.min():.0f} to +{dt.max():.0f}, snap {ds.min():.0f} to +{ds.max():.0f}; " + ", ".join(f"{pr}: {sum((np.abs(x[v][i] - law[v][i]) > .5).any() and (np.abs(y[v][i] - law[v][i]) < .5).all() for i in of)} right only here, {sum((np.abs(y[v][i] - law[v][i]) > np.abs(x[v][i] - law[v][i]) + .5).any() for i in of)} further" for v, pr in enumerate(("tea", "snap"))))
                cofa = [i for i, f in enumerate(fams) if f["year"] == 2024 and any(p["cofa"] for p in f["people"])]
                if cofa:
                    full = np.array([homes.law(fams[i], True) for i in cofa]).transpose(1, 0, 2)[1]; dx, dy = (np.abs(r[1][cofa] - full).sum(1) for r in (x, y))
                    say(f"   Compact residents as SNAP members from March 2024: {len(cofa)} homes, SNAP further over the year {(dy > dx + .5).sum()}, closer {(dy < dx - .5).sum()}, largest distance on main {dx.max():.0f}, here {dy.max():.0f}, largest extra distance {(dy - dx).max():.0f}")
                if cofa and name in ("first", "mixed", "compact_second_family"):
                    row = lambda r: ",".join(f"{v:.0f}" for v in r)
                    for k in np.argsort(dx - dy)[:6]:
                        i = cofa[k]; f = fams[i]
                        say(f"   COMPACT IN SNAP {name} #{i} {f['kind']}: distance main {dx[k]:.0f}, here {dy[k]:.0f} | SNAP by the full rule {row(full[k])} | by hand with the model's list {row(law[1, i])} | main {row(x[1, i])} | here {row(y[1, i])} | TEA by hand {row(law[0, i])} | main {row(x[0, i])} | here {row(y[0, i])} | returns {f['taxes']}")
                        say("         " + " ; ".join(f"{j + 1}: " + ",".join(f"{q}={str(z).replace(' ', '')}" for q, z in p.items() if z and q != "k12") for j, p in enumerate(f["people"])))
                if name == "by_age_gap":
                    for older in (True, False):
                        for step in (False, True):
                            c = collections.Counter()
                            for i, f in enumerate(fams):
                                if ("stepparent" in f["kind"]) == step and ("not older" not in f["kind"]) == older: c[bool((np.abs(x[0, i] - law[0, i]) < .5).all()), bool((np.abs(y[0, i] - law[0, i]) < .5).all())] += 1
                            say(f"   TEA, {'older' if older else 'not older'}, {'stepparent' if step else 'second parent'}: both {c[True, True]}, only now {c[False, True]}, only main {c[True, False]}, neither {c[False, False]}")

        part("drawn homes", drawn)
    assert not failures
