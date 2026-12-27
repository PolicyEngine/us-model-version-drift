"""On a GitHub runner: draw Kentucky couples, work out the lawful payment from the rules, and compare two commits of policyengine-us. Prints counts and at most 200 rows."""
import json, os, pathlib, random, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
COMMITS = {"main": "1e575048df518cccbf4827d6f86fe88c93771a2a", "now": "16966ba6c7e4306f453eb4936af566338ba45191", "trial": "16966ba6c7e4306f453eb4936af566338ba45191"}
TRIAL = [("    trusted = person.household.count == 1 or period.start.month > 1\n    return earlier, either | (entered and trusted)\n", "    return earlier, either | entered\n"),
         ("        same_care = in_care & (category == category[partner])\n", "        same_care = in_care & (category == category[partner])\n        same_care = same_care & (category != category.possible_values.FCH)\n")]
ONE, TWO = 994.0, 1491.0
STD = {"PCH": 1610.0, "FCH": 1166.0, "CIS": 1514.0}
HOMES = {"PCH", "FCH"}
CARE = {"PCH", "FCH", "CIS"}


def fed(e, u):
    general = max(u - 20, 0)
    return general + max(e - max(20 - u, 0) - 65, 0) / 2


def state(e, u):
    return u + max(e - 65, 0) / 2


def shared(cats):
    return not (set(cats) & HOMES) or cats == ["FCH", "FCH"]


def lawful_ssi(c, together=None):
    if together is None:
        together = shared(c["before"])
    e, u, take = c["wages"], c["ss"], c["take"]
    alone = [max(ONE - fed(e[i], u[i]), 0) for i in (0, 1)]
    out = []
    for i in (0, 1):
        j = 1 - i
        if not take[i]:
            out.append(0.0)
        elif not together:
            out.append(alone[i])
        elif take[j]:
            out.append(max(TWO - fed(sum(e), sum(u)), 0) / 2)
        else:
            allowance = 497.0 * c["kids"]
            left_u = max(u[j] - allowance, 0)
            left_e = max(e[j] - max(allowance - u[j], 0), 0)
            if left_u + left_e > TWO - ONE:
                out.append(max(min(alone[i], TWO - fed(e[i] + left_e, u[i] + left_u)), 0))
            else:
                out.append(alone[i])
    return out


def payment(c, ssi, own_home=False):
    """own_home: the two spouses live in two homes although the arrangement is the same."""
    cat, before, e, u = c["cat"], c["before"], c["wages"], c["ss"]
    both = state(sum(e), sum(u)) + sum(ssi)
    own = [state(e[i], u[i]) + ssi[i] for i in (0, 1)]
    if cat == ["CARETAKER"] * 2:
        return [max(1606 - both, 0) / 2] * 2
    out = [0.0, 0.0]
    same = cat[0] == cat[1] and not own_home
    in_care = [b in CARE for b in before]
    for i in (0, 1):
        j = 1 - i
        if cat[i] == "CARETAKER":
            out[i] = max(1552 - both, 0)
        elif cat[i] in CARE:
            if same:
                first = not all(in_care)
            elif cat[i] in HOMES:
                first = before[i] not in HOMES and before[j] not in HOMES
            else:
                first = before[i] != "CIS"
            out[i] = STD[cat[i]] - (both / 2 if first else own[i])
    if same and cat[0] in CARE and min(out) <= 0:
        out = [STD[cat[0]] - both / 2] * 2
    return [max(x, 0.0) for x in out]


def draw(rng, cats, before=None, kids=True):
    def ss():
        kind = rng.random()
        if kind < 0.2:
            return 0
        return rng.choice([rng.randrange(1, 1100), rng.randrange(700, 1800), rng.randrange(1500, 3200)])
    def wage():
        return 0 if rng.random() < 0.75 else rng.randrange(50, 4000)
    return dict(cat=list(cats), before=list(before or cats), ss=[ss(), ss()], wages=[wage(), wage()],
                take=[rng.random() > 0.12, rng.random() > 0.12], kids=rng.choice([0, 0, 0, 1, 2, 3]) if kids else 0)


def situation(couples, month, entry=None, prior=True):
    s = {k: {} for k in ("people", "households", "marital_units", "tax_units", "spm_units", "families")}
    for n, c in enumerate(couples):
        names = []
        for i in (0, 1):
            p = {"age": {"2026": 70}, "social_security_retirement": {"2026": 12 * c["ss"][i]}, "employment_income": {"2026": 12 * c["wages"][i]},
                 "takes_up_ssi_if_eligible": {"2026": c["take"][i]}}
            if prior == "year":
                p["ky_ssp_category"] = {f"2026-{m:02d}": c["cat"][i] for m in range(1, 13)}
            elif prior == "december":
                p["age"]["2025"] = 70
                p["ky_ssp_category"] = {"2025-12": c["before"][i], month: c["cat"][i]}
            elif prior:
                p["ky_ssp_category"] = {f"2026-{int(month[-2:]) - 1:02d}": c["before"][i], month: c["cat"][i]}
            else:
                p["ky_ssp_category"] = {month: c["cat"][i]}
            if entry:
                p["ssi"] = {month: entry[n][i]}
            s["people"][f"p{n}_{i}"] = p
            names.append(f"p{n}_{i}")
        s["marital_units"][f"m{n}"] = {"members": list(names)}
        for k in range(c["kids"]):
            s["people"][f"k{n}_{k}"] = {"age": {"2026": 10}}
            s["marital_units"][f"mk{n}_{k}"] = {"members": [f"k{n}_{k}"]}
            names.append(f"k{n}_{k}")
        s["households"][f"h{n}"] = {"members": names, "state_code": {"2025": "KY", "2026": "KY"}}
        for unit in ("tax_units", "spm_units", "families"):
            s[unit][f"u{n}"] = {"members": names}
    return s


def groups():
    rng = random.Random(20261227)
    kinds = ["PCH", "FCH", "CIS", "CARETAKER", "NONE"]
    out = {}
    pairs = [(a, b) for a in kinds for b in kinds if (a, b) != ("NONE", "NONE")]
    out["A lived there before (January, arrangement by year)"] = ([draw(rng, rng.choice(pairs)) for _ in range(2400)], "2026-01", "year", None, False)
    moved = [draw(rng, rng.choice(pairs), (rng.choice(kinds), rng.choice(kinds))) for _ in range(2400)]
    out["B October entered, November paid"] = (moved, "2026-11", True, None, False)
    same = []
    while len(same) < 3000:
        k = rng.choice(["PCH", "FCH", "CIS"])
        c = draw(rng, (k, k), kids=False)
        x = lawful_ssi(c)
        if x[0] > 0:
            same.append(c)
    fact = [c for c in same if lawful_ssi(c)[1] == 0]
    missing = [c for c in same if lawful_ssi(c)[1] > 0]
    out["C1 SSI entered for one spouse, the other has none by law"] = (fact, "2026-01", "year", [lawful_ssi(c) for c in fact], False)
    out["C2 SSI entered for one spouse, the other's is left out"] = (missing, "2026-01", "year", [[lawful_ssi(c)[0], 0] for c in missing], False)
    care = [p for p in pairs if set(p) & CARE]
    arrive = [draw(rng, rng.choice(care), rng.choice([("NONE", "NONE"), ("CARETAKER", "NONE"), ("CARETAKER", "CARETAKER")])) for _ in range(1200)]
    out["D1 January arrival, December not entered"] = (arrive, "2026-01", False, None, False)
    stay = [draw(rng, rng.choice(care)) for _ in range(1200)]
    out["D2 there since before January, December not entered"] = (stay, "2026-01", False, None, False)
    out["D3 January arrival, December entered for every household in the run"] = (arrive, "2026-01", "december", None, False)
    for k in ("PCH", "FCH"):
        cs = [draw(rng, (k, k), kids=False) for _ in range(900)]
        out[f"E1 {k}: one home"] = (cs, "2026-01", "year", None, False)
        out[f"E2 {k}: two homes in one household entry"] = (cs, "2026-01", "year", None, True)
    high = []
    while len(high) < 400:
        c = draw(rng, ("PCH", "PCH"), kids=False)
        c["ss"], c["wages"], c["take"] = [rng.randrange(2150, 3230), rng.randrange(0, 1010)], [0, 0], [True, True]
        high.append(c)
    out["F same personal care home, one income above the standard"] = (high, "2026-01", "year", None, False)
    return out


if len(sys.argv) > 1 and sys.argv[1] == "work":
    import policyengine_us
    from policyengine_us import Simulation
    result = {}
    for name, (couples, month, prior, entry, _) in groups().items():
        if not name.startswith(("A", "B", "C", "D")):
            continue
        sim = Simulation(situation=situation(couples, month, entry, prior))
        rows = []
        order, at = [], 0
        for c in couples:
            order.append(at)
            at += 2 + c["kids"]
        values = {v: sim.calculate(v, month) for v in ("ssi", "ky_ssp", "ky_ssp_eligible")}
        result[name] = {v: [[float(values[v][k]), float(values[v][k + 1])] for k in order] for v in values}
        print(name, len(couples), flush=True)
    pathlib.Path(sys.argv[2]).write_text(json.dumps(result))
    two = [dict(cat=["PCH", "NONE"], before=["NONE", "NONE"], ss=[0, 3100], wages=[0, 0], take=[True, True], kids=0), dict(cat=["PCH", "PCH"], before=["NONE", "NONE"], ss=[1500, 300], wages=[0, 0], take=[True, True], kids=0)]
    for label, group in (("first couple alone", two[:1]), ("second couple alone", two[1:]), ("both in one run", two)):
        sim = Simulation(situation=situation(group, "2026-01", None, "december"))
        print("EXAMPLE, December entered as NONE for all:", label, [round(float(x), 2) for x in sim.calculate("ky_ssp", "2026-01")], flush=True)
    sys.exit(0)

answers = {}
for label, sha in COMMITS.items():
    tree = f"/w/tree-{label}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    print(label, subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    if label == "trial":
        target = pathlib.Path(tree) / "policyengine_us/variables/gov/states/ky/dcbs/ssp/ky_ssp_countable_income.py"
        text = target.read_text()
        for old, new in TRIAL:
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        target.write_text(text)
    here = str(pathlib.Path(__file__).resolve())
    code = f"import sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nsys.argv = [{here!r}, 'work', '/w/{label}.json']\nexec(compile(open({here!r}).read(), {here!r}, 'exec'))"
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
    subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\nimport pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={tree}', '-k', 'test_population_formulas_are_guarded_or_listed', 'policyengine_us/tests/core/test_calculate_chunked_validation.py']))"])
    if label == "trial":
        code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {tree!r}]
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, 'policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ssp')], {{'verbose': False}}))"""
        subprocess.run([sys.executable, "-I", "-B", "-c", code])
    answers[label] = json.loads(pathlib.Path(f"/w/{label}.json").read_text())

NEAR = 0.02
printed = 0
for version in ("now", "trial"):
    for name, (couples, month, prior, entry, two_homes) in groups().items():
        if not name.startswith(("A", "B", "C", "D")):
            continue
        counts = dict.fromkeys(["right in both", "right only now", "right only on main", "wrong in both", "further by spouse", "nearer by spouse", "further in total", "nearer in total", "now follows the larger SSI", "eligible right only on main", "eligible right only now"], 0)
        most = {"spouse": 0.0, "total": 0.0}
        rows, kinds = [], {}
        for n, c in enumerate(couples):
            ssi = lawful_ssi(c, together=False if two_homes else None)
            law = payment(c, ssi, own_home=two_homes)
            a, b = (answers[k][name]["ky_ssp"][n] for k in ("main", version))
            gap = lambda x: abs(x[0] - law[0]) + abs(x[1] - law[1])
            whole = lambda x: abs(sum(x) - sum(law))
            ok_a, ok_b = gap(a) < NEAR, gap(b) < NEAR
            counts[["wrong in both", "right only now", "right only on main", "right in both"][2 * ok_a + ok_b]] += 1
            for key, f in (("spouse", gap), ("total", whole)):
                word = "by spouse" if key == "spouse" else "in total"
                if f(b) > f(a) + NEAR:
                    counts["further " + word] += 1
                    most[key] = max(most[key], f(b) - f(a))
                elif f(b) < f(a) - NEAR:
                    counts["nearer " + word] += 1
            model = answers[version][name]["ssi"][n]
            larger = [max(x, y) if all(c["take"]) else x for x, y in zip(ssi, model)]
            if not ok_b and sum(abs(x - y) for x, y in zip(payment(c, larger, own_home=two_homes), b)) < NEAR:
                counts["now follows the larger SSI"] += 1
            ea, eb = (answers[k][name]["ky_ssp_eligible"][n] for k in ("main", version))
            el = [float(x > 0.001) for x in law]
            counts["eligible right only on main"] += ea == el and eb != el
            counts["eligible right only now"] += eb == el and ea != el
            k = "/".join(c["cat"])
            row = kinds.setdefault(k, [0, 0, 0, 0, 0.0, 0, 0])
            row[5] += ok_b and not ok_a
            row[6] += ok_a and not ok_b
            row[0] += 1
            row[1] += ok_b
            row[2] += gap(b) > gap(a) + NEAR
            row[3] += whole(b) > whole(a) + NEAR
            row[4] = max(row[4], gap(b) - gap(a))
            if gap(b) > gap(a) + NEAR or whole(b) > whole(a) + NEAR or (ok_a and not ok_b):
                rows.append((gap(b) - gap(a), c, [round(x, 2) for x in ssi], [round(x, 2) for x in law], [round(x, 2) for x in a], [round(x, 2) for x in b]))
        print("\n##", version, "|", name, len(couples), {k: v for k, v in counts.items()}, "most further a month:", {k: round(v, 2) for k, v in most.items()})
        for k, r in sorted(kinds.items()):
            if r[2] or r[3] or name.startswith("C"):
                print("   ", k, "homes", r[0], "right only now", r[5], "right only on main", r[6], "right now", r[1], "further by spouse", r[2], "in total", r[3], "most", round(r[4], 2))
        for r in sorted(rows, key=lambda r: -r[0])[:4]:
            if printed < 150:
                print("  ", round(r[0], 2), {k: v for k, v in r[1].items()}, "ssi", r[2], "law", r[3], "main", r[4], "now", r[5])
                printed += 1
print("SUMMARY done")
