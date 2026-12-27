"""On a GitHub runner: Basic Health for made-up homes and for named households, on several commits, against the lawful answer. MODE: count, named or variants."""
import collections, json, os, pathlib, subprocess, sys, time

F = pathlib.Path(os.environ["PROBEDIR"]); MODE = os.environ["MODE"]; SEED = int(os.environ.get("SEED", "13325"))
CORE = next(p for p in sys.path if "/runtime/core-" in p)
sys.path.insert(0, str(F / "count"))
import homes as made, named  # noqa: E402

word = lambda n: (F / n).read_text().split()[0]
MAIN, OLD, BEFORE = word("count/main"), "661359791d8e2a88916c1169cde37907af17466b", "2f217d579bc1e607d6059068f35233ffb791c384"
INC = "policyengine_us/variables/gov/hhs/basic_health_program/_income.py"
FOLDER = "policyengine_us/tests/policy/baseline/gov/hhs/basic_health_program"


def tree(name, sha, patch=None):
    path = f"/w/t-{name}"
    if os.path.exists(path): return path
    git = lambda *a: subprocess.run(["git", "-C", path, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", path], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", path, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch:
        git("apply", "--index", str(patch)); have = git("write-tree")
        print("tree of the change", have, "is the commit's:", have == word("tree.txt"), flush=True); assert have == word("tree.txt")
    return path


def situation(items):
    s = {k: {} for k in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}
    for key, state, more, people, units, couples in items:
        names = [f"{key}_{n}" for n in people]
        s["people"].update(zip(names, people.values()))
        for u, e in units.items(): s["tax_units"][f"{key}_{u}"] = {**e, "members": [f"{key}_{m}" for m in e["members"]]}
        paired = {m for c in couples for m in c}
        for c in [*couples, *([n] for n in people if n not in paired)]: s["marital_units"][f"{key}_{c[0]}_m"] = {"members": [f"{key}_{m}" for m in c]}
        for g in ("spm_units", "families", "households"): s[g][f"{key}_{g}"] = {"members": names, **({"state_code": state, **more} if g == "households" else {})}
    return s


WORK = """
import json, sys, time
import numpy as np
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.simulations import SimulationBuilder
jobs = json.load(open(sys.argv[1])); out = []; reform = None
system = CountryTaxBenefitSystem()
for job in jobs:
    use = system
    if job.get("sources"):
        from policyengine_core.reforms import Reform
        from policyengine_core.periods import instant
        class change(Reform):
            def apply(self):
                def modify(p):
                    p.gov.irs.gross_income.sources.update(start=instant("2020-01-01"), stop=instant("2030-12-31"), value=job["sources"]); return p
                self.modify_parameters(modify)
        use = change(system)
    b = SimulationBuilder(); b.set_default_period(job["year"])
    sim = b.build_from_dict(use, job["situation"]); sim.default_calculation_period = str(job["year"])
    get = lambda v: np.asarray(sim.calculate(v, job["year"]))
    r = {"people": list(job["situation"]["people"]), "units": list(job["situation"]["tax_units"])}
    r["eligible"] = get("is_basic_health_program_eligible").tolist()
    r["other"] = (get("is_medicaid_eligible") | get("is_chip_eligible") | get("is_aca_eshi_eligible") | get("is_medicare_eligible") | get("or_healthier_oregon_eligible")).tolist()
    r["status"] = get("is_basic_health_program_immigration_status_eligible").tolist()
    r["medicaid_status"] = get("is_medicaid_immigration_status_eligible").tolist()
    r["files"] = get("medicaid_expects_to_file").tolist()
    r["bhp"] = get("basic_health_program").astype(float).tolist()
    r["ptc"] = get("aca_ptc").astype(float).tolist()
    r["tax"] = get("state_income_tax").astype(float).tolist()
    out.append(r); print("job", len(out), len(r["people"]), "people", round(time.process_time()), "s", flush=True)
json.dump(out, open(sys.argv[2], "w"))
"""


def work(path, jobs, label):
    a, b = f"/w/in-{label}.json", f"/w/out-{label}.json"; json.dump(jobs, open(a, "w"))
    print("#####", label, flush=True)
    subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {path!r}]\nos.chdir({path!r})\nsys.argv = ['x', {a!r}, {b!r}]\n" + WORK], check=True)
    return json.load(open(b))


print("core", CORE.split("core-")[-1], "| main", MAIN, "| change", word("head"), "| before #13129", BEFORE, "| before #13325", OLD, flush=True)
head = lambda: tree("head", MAIN, F / "count/main.patch")


def before(sha=BEFORE, label="before #13129", folder="mainbefore"):
    """Main with the eligibility formula of an earlier commit."""
    name = "policyengine_us/variables/gov/hhs/basic_health_program/is_basic_health_program_eligible.py"
    path = tree(folder, MAIN); get = lambda *a: subprocess.run(["git", "-C", path, *a], check=True, capture_output=True, text=True).stdout
    get("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha)
    pathlib.Path(path, name).write_text(get("show", f"{sha}:{name}")); print(label + ": main with", get("diff", "--stat").split("\n")[0], flush=True)
    return path


old = lambda: before(OLD, "before #13325", "mainold")

if MODE == "count":
    n = tuple(int(x) for x in os.environ.get("CELLS", "100,40,200,300").split(","))
    all_homes = made.draw(SEED, n)
    print("seed", SEED, "homes", len(all_homes), "with a dependent who has gains or losses", sum(h["kind"] in made.KINDS_LOSS for h in all_homes))
    groups = collections.OrderedDict()
    for h in all_homes: groups.setdefault((h["coverage"], h["separate"], "claimable" if h["kind"].startswith("joint") else ""), []).append(h)
    jobs = [dict(year=2026, situation=situation([(f"h{h['number']}", h["state"], {}, h["people"], h["units"], h["couples"]) for h in g])) for g in groups.values()]

    def read(results):
        """For each home: eligible people, flags, and the sums of its tax units."""
        out = {}
        for r in results:
            for i, p in enumerate(r["people"]):
                k, name = p.split("_", 1); d = out.setdefault(int(k[1:]), dict(eligible={}, flags={}, bhp=0.0, ptc=0.0, tax=0.0, files={}))
                d["eligible"][name] = r["eligible"][i]; d["flags"][name] = {f: r[f][i] for f in ("other", "status", "medicaid_status")}
            for i, u in enumerate(r["units"]):
                k, name = u.split("_", 1); d = out[int(k[1:])]; d["bhp"] += r["bhp"][i]; d["ptc"] += r["ptc"][i]; d["tax"] += r["tax"][i]; d["files"][name] = r["files"][i]
        return out

    res = {"main": read(work(tree("main", MAIN), jobs, "main")), "now": read(work(head(), jobs, "now"))}
    law, odd = {}, collections.Counter()
    for h in all_homes:
        a, b = res["main"][h["number"]], res["now"][h["number"]]
        odd["other flags than on main"] += a["flags"] != b["flags"] or a["files"] != b["files"]
        if h["kind"] == "low wage, a parent, no return" and b["files"]["return"]:
            c = round(h["people"]["head"]["employment_income"] * 100); h["fams"] = [(["head", "mother"], 2, c)]; h["kind"] = "worker who claims a parent"
        elif h["kind"] != "low wage, a parent, no return": odd["no return where one is expected"] += not all(b["files"].values())
        law[h["number"]] = made.lawful(h, b["flags"])
    for job in jobs:
        for p, e in job["situation"]["people"].items():
            k, name = p.split("_", 1); e["is_basic_health_program_eligible"] = law[int(k[1:])].get(name, False)
    res["law"] = read(work(head(), jobs, "law"))
    for job in jobs:
        for e in job["situation"]["people"].values(): del e["is_basic_health_program_eligible"]
    res["old"] = read(work(old(), jobs, "old")); res["before"] = read(work(before(), jobs, "before"))
    print("checks", dict(odd))
    right = lambda who, h, answer=law: all(res[who][h["number"]]["eligible"][n] == a for n, a in answer[h["number"]].items())
    special = [h for h in all_homes if h["kind"] in made.SPECIAL]
    unrounded = {h["number"]: made.lawful(h, res["now"][h["number"]]["flags"], "unrounded") for h in special if "unrounded" in h}
    apart = [h for h in special if "unrounded" in h and unrounded[h["number"]] != law[h["number"]]]
    print("self-employed: the two readings differ in", len(apart), "| by cents: main right", sum(right("main", h) for h in apart), "now right", sum(right("now", h) for h in apart),
          "| by the unrounded income: main right", sum(right("main", h, unrounded) for h in apart), "now right", sum(right("now", h, unrounded) for h in apart), "before right", sum(right("before", h, unrounded) for h in apart),
          "| now other than on main", sum(res["now"][h["number"]]["eligible"] != res["main"][h["number"]]["eligible"] for h in apart),
          "| largest BHP at stake", max([round(abs(res["now"][h["number"]]["bhp"] - res["law"][h["number"]]["bhp"]), 2) for h in apart] or [0]))
    table = collections.defaultdict(collections.Counter); moves = collections.defaultdict(list); losers = []
    for h in all_homes:
        for group in (h["kind"], *(() if h["kind"] in made.SPECIAL else ("ALL",)), *(() if h["kind"] in made.SPECIAL else ("with such a dependent" if h["kind"] in made.KINDS_LOSS else "others", "state " + h["state"], h["kind"] + " " + h["state"])), "special" if h["kind"] in made.SPECIAL else "ALL outside MN" if h["state"] != "MN" else "MN: " + ("such a dependent" if h["kind"] in made.KINDS_LOSS else "others")):
            t = table[group]; m, now, live, before = (right(w, h) for w in ("main", "now", "old", "before"))
            t["n"] += 1; t[("both" if now else "only main") if m else ("only now" if now else "neither")] += 1
            t["before right, now wrong"] += before and not now; t["before right, main wrong"] += before and not m; t["both people counts"] += 0; t["right before #13325, now wrong"] += live and not now; t["right before #13325, main wrong"] += live and not m
            s = {w: res[w][h["number"]]["bhp"] + res[w][h["number"]]["ptc"] for w in res}
            t["sum lawful on main"] += abs(s["main"] - s["law"]) < .02; t["sum lawful now"] += abs(s["now"] - s["law"]) < .02
            t["sum further from the law than main"] += abs(s["now"] - s["law"]) > abs(s["main"] - s["law"]) + .02; t["sum further than before #13325"] += abs(s["now"] - s["law"]) > abs(s["old"] - s["law"]) + .02
            a, b = res["main"][h["number"]], res["now"][h["number"]]
            if a["eligible"] != b["eligible"] or abs(a["bhp"] - b["bhp"]) > .02 or abs(a["ptc"] - b["ptc"]) > .02: t["moves"] += 1; moves[group].append((b["bhp"] - a["bhp"], b["ptc"] - a["ptc"], s["now"] - s["main"], b["tax"] - a["tax"]))
            if not now: t["largest sum off now"] = max(t["largest sum off now"], round(abs(s["now"] - s["law"]), 2)); t["largest BHP off now"] = max(t["largest BHP off now"], round(abs(b["bhp"] - res["law"][h["number"]]["bhp"]), 2))
    for g, t in table.items():
        mv = moves[g]; span = " BHP %.2f..%.2f PTC %.2f..%.2f sum %.2f..%.2f state tax %.2f..%.2f" % tuple(f(x[i] for x in mv) for i in range(4) for f in (min, max)) if mv else ""
        print(f"{g} | n {t['n']} both {t['both']} only-now {t['only now']} only-main {t['only main']} neither {t['neither']} |", {k: v for k, v in t.items() if k not in ("n", "both", "only now", "only main", "neither") and v}, span)
    shown = 0
    for title, test in (("RIGHT ON MAIN, WRONG NOW", lambda h: right("main", h) and not right("now", h)), ("RIGHT BEFORE #13325, WRONG NOW", lambda h: right("old", h) and not right("now", h)), ("RIGHT BEFORE #13129, WRONG NOW", lambda h: right("before", h) and not right("now", h)),
                        ("FURTHER THAN ON MAIN", lambda h: abs(sum(res["now"][h["number"]][x] - res["law"][h["number"]][x] for x in ("bhp", "ptc"))) > abs(sum(res["main"][h["number"]][x] - res["law"][h["number"]][x] for x in ("bhp", "ptc"))) + .02), ("NEITHER, outside Minnesota, no special kind", lambda h: h["state"] != "MN" and h["kind"] not in made.SPECIAL and not right("main", h) and not right("now", h)), ("RIGHT BEFORE #13325, WRONG ON MAIN", lambda h: right("old", h) and not right("main", h))):
        found = [h for h in all_homes if test(h)]; print("#####", title, len(found))
        for h in found[:25]:
            if shown > 150: break
            shown += 1; k = h["number"]
            print(h["kind"], h["state"], h["coverage"], [(n, t / 100, [x / 100 for x in made.limits(h["state"], n)]) for _, n, t in h["fams"]], {w: "".join("y" if v else "n" for v in res[w][k]["eligible"].values()) for w in res},
                  {w: (round(res[w][k]["bhp"], 2), round(res[w][k]["ptc"], 2)) for w in ("old", "main", "now", "law")}, json.dumps({n: {a: b for a, b in p.items() if a not in ("takes_up_medicaid_if_eligible", "takes_up_chip_if_eligible") and b not in (0, False)} for n, p in h["people"].items()})[:420])

if MODE == "named":
    groups = collections.OrderedDict()
    for i, (label, state, year, more, people, units, couples) in enumerate(named.HOMES):
        key = (year, "reform" in label, tuple(sorted(more)), tuple(sorted({v for e in people.values() for v in e})), tuple(sorted({v for e in units.values() for v in e})), len(units) if "own return" in label else 0, i if "own return" in label else 0)
        groups.setdefault(key, []).append((i, (f"h{i}", state, more, people, units, couples)))
    jobs = [dict(year=k[0], sources=["irs_employment_income", "taxable_interest_income", "dividend_income"] if k[1] else None, situation=situation([x for _, x in g])) for k, g in groups.items()]
    got = collections.defaultdict(dict)
    for who, path in (("before #13129", before()), ("before #13325", old()), ("main", tree("main", MAIN)), ("now", head())):
        for r in work(path, jobs, who):
            for i, u in enumerate(r["units"]): d = got[int(u.split("_")[0][1:])].setdefault(who, {"who": [], "bhp": [], "ptc": [], "tax": []}); d["tax"].append(round(r["tax"][i], 2)); d["bhp"].append(round(r["bhp"][i], 2)); d["ptc"].append(round(r["ptc"][i], 2))
            for i, p in enumerate(r["people"]):
                if r["eligible"][i]: got[int(p.split("_")[0][1:])][who]["who"].append(p.split("_", 1)[1])
    if CORE.endswith("3.54.0"):  # main's formula check, on the change as it stands
        check = next(e for e in json.loads((F / "formula/edits.json").read_text()) if e["path"].endswith(".py")); path = pathlib.Path(head(), check["path"]); path.parent.mkdir(exist_ok=True); path.write_text(check["new"])
        r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {head()!r}]\nos.chdir({head()!r})\nimport pytest\nsys.exit(pytest.main(['-q', '-s', '-p', 'no:cacheprovider', {str(path)!r}]))"], capture_output=True, text=True)
        print("FORMULA CHECK rc", r.returncode, "\n" + "\n".join(l[:300] for l in (r.stdout + r.stderr).splitlines() if l.strip())[-6000:], flush=True)
    for i, x in enumerate(named.HOMES): print("HOME", x[0], "|", " | ".join(f"{w}: {','.join(g['who']) or 'nobody'} BHP {g['bhp']} PTC {g['ptc']} TAX {g['tax']}" for w, g in got[i].items()))

if MODE == "variants":
    base = head(); code = pathlib.Path(base, INC); text = code.read_text()
    def swap(*pairs):
        t = text
        for a, b in pairs: assert t.count(a) == 1, (t.count(a), a); t = t.replace(a, b)
        return t
    eligible = pathlib.Path(base, "policyengine_us/variables/gov/hhs/basic_health_program/is_basic_health_program_eligible.py")
    kept = eligible.read_text(); old_text = pathlib.Path(old(), eligible.relative_to(base)).read_text()
    main_text = pathlib.Path(tree("main", MAIN), INC).read_text()
    runs = [("the change", text, kept), ("before #13325", text, old_text), ("main", main_text, kept),
            ("each return stops at zero", swap(("    return where(matches, total, side * UNSETTLED)", "    return where(matches, max_(total, 0), side * UNSETTLED)")), kept),
            ("compared with aca_magi alone", swap(("    stored = where(stored > 0, stored, min_(signed, 0))\n", "")), kept),
            ("a dependent's capital loss is cut", swap(("    own = own + where(filer, 0, max_(gains - losses, -limit) - gains)\n", "")), kept),
            ("a dependent's capital loss leaves it to the ratio", swap(("    return where(matches, total, side * UNSETTLED)", "    return where(matches & ~tax_unit.any(files & (losses > 0)), total, side * UNSETTLED)")), kept),
            ("the whole tax unit's income comes along", swap(("        brought = files * where(others, cents(own, side), income)\n", "        brought = files * income\n")), kept),
            ("somebody else's income in the tax unit leaves it to the ratio", swap(("        brought = files * where(others, cents(own, side), income)\n", "        brought = files * where(others, side * UNSETTLED, income)\n")), kept),
            ("under ten cents of others' income counts as none", swap(("tax_unit.project(tax_unit.sum(own != 0)) > (own != 0)", "np.abs(tax_unit.project(tax_unit.sum(own)) - own) >= STORED_ERROR")), kept),
            ("no sign: main's way", swap(("    total = total + tax_unit.sum(files * (own - own_deductions))\n", "    total = max_(total + tax_unit.sum(files * (own - own_deductions)), 0)\n"), ("    stored = where(stored > 0, stored, min_(signed, 0))\n", ""), ("        brought = files * where(others, cents(own, side), income)\n", "        brought = files * income\n")), kept),
            ("no net capital loss", swap(("    return against_gains + beyond_gains", "    return 0 * (against_gains + beyond_gains)")), kept),
            ("no section 911 amount", swap(('        + cents(tax_unit("section_911_excluded_income", period), side)\n', "")), kept),
            ("no pickup", swap(("max_(wages - deducted, 0) + pickup", "max_(wages - deducted, 0)")), kept),
            ("capital losses in a reform without gains", swap(('    if "capital_gains" not in irs.gross_income.sources:\n        return 0\n', "")), kept),
            ("no return needed", swap(("    settled = settled & (on_return | same_people)\n", "")), kept),
            ("Minnesota: the line always rose", swap(("(at_floor & (last_year < this_year) & ~in_bigger_family)", "(at_floor & ~in_bigger_family)")), kept),
            ("Minnesota: claimed relatives count", swap(("(at_floor & (last_year < this_year) & ~in_bigger_family)", "(at_floor & (last_year < this_year))")), kept)]
    for name, a, b in runs:
        code.write_text(a); eligible.write_text(b)
        r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {base!r}]\nos.chdir({base!r})\nimport policyengine_us\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({base!r}, {FOLDER!r})], {{'verbose': False}}))"], capture_output=True, text=True)
        lines = r.stdout.splitlines(); print("VARIANT", name, "| rc", r.returncode, "|", next((l for l in reversed(lines) if " passed" in l or " failed" in l), lines[-1:]), flush=True)
        for l in lines:
            if l.startswith("FAILED") or "@2" in l and "E " in l[:4]: print("   ", l[:200])
