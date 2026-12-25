"""Before and after on households that weren't written for the change.

Runs on a GitHub runner. BASE is main's commit, the checkout is the change. Random households with a fixed seed are worked out by both.
Every household that moves is then cut down to the inputs that make it move, so the report says which kinds of households, years and
options move. Environment: BASE, YEARS (default 2022 2024 2025 2026 2027), COUNT (households a year, default 600), STATES, EXTRA (more outputs)."""
import collections, json, os, pathlib, random, re, subprocess, sys, time

REPO = next(p for p in sys.path if (pathlib.Path(p) / "policyengine_us").is_dir())
CORE = next(p for p in sys.path if "/runtime/core-" in p)
OUT = pathlib.Path("out", os.environ.get("PANEL", "trial")); OUT.mkdir(parents=True, exist_ok=True)
BASE = os.environ.get("BASE", "")
YEARS = [int(y) for y in os.environ.get("YEARS", "2022 2024 2025 2026 2027").split()]
COUNT = int(os.environ.get("COUNT", "600"))
STATES = os.environ.get("STATES", "").split()
EXTRA = os.environ.get("EXTRA", "").split()
HERE = pathlib.Path(__file__).resolve().parent
OLD = "/w/base-tree"
start = time.time()
say = lambda *a: print(f"[{time.time() - start:5.0f} s]", *a, flush=True)


def fetch(where, sha):
    """A version in a store of its own: a second shallow fetch into the checkout sometimes fails."""
    subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", where, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", where, "checkout", "-q", "FETCH_HEAD"], check=True)


fetch(OLD, BASE)
if os.environ.get("CHANGE"):  # the change is on GitHub, so one checkout here can carry the run for any pull request
    REPO = "/w/change-tree"
    fetch(REPO, os.environ["CHANGE"])


def tree(where):
    lines = subprocess.run(["git", "-C", where, "ls-tree", "-r", "HEAD"], check=True, capture_output=True, text=True).stdout.splitlines()
    return {x.split("\t")[1]: x.split()[2] for x in lines}


T0, T1 = tree(OLD), tree(REPO)


class Child:
    def __init__(self, repo):
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{repo!r}]; sys.argv=['child',{repo!r}]; runpy.run_path({str(HERE / 'hunt_child.py')!r}, run_name='__main__')"
        self.p = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ))

    def ask(self, **what):
        self.p.stdin.write(json.dumps(what) + "\n"); self.p.stdin.flush()

    def get(self):
        line = self.p.stdout.readline()
        if not line:
            sys.exit(f"a version stopped with code {self.p.wait()}")
        reply = json.loads(line)
        if "error" in reply:
            sys.exit(reply["error"])
        return reply["ok"]


old, new = Child(OLD), Child(REPO)
old.ask(do="meta"); new.ask(do="meta")
M0, M1 = old.get(), new.get()
say("both versions loaded:", len(M0), "and", len(M1), "variables")

# Which variables does the change touch, and which inputs do they read?
changed = [f for f in sorted({f for f in T0.keys() | T1.keys() if T0.get(f) != T1.get(f)}) if f.startswith("policyengine_us/") and "/tests/" not in f]
by_file = collections.defaultdict(list)
read = lambda f, root=REPO: (pathlib.Path(root) / f).read_text(errors="replace") if (pathlib.Path(root) / f).is_file() else ""
sources = {str(p.relative_to(REPO)): p.read_text(errors="replace") for p in sorted(pathlib.Path(REPO, "policyengine_us/variables").rglob("*.py"))}
for f, text in sources.items():
    for name in re.findall(r"^class (\w+)\(", text, re.M):
        if name in M1:
            by_file[f].append(name)
            M1[name]["file"] = f
        for M, t in ((M1, text), (M0, read(f, OLD))):  # a fact that the model stores behind a formula with one fixed value
            body = re.search(rf"^class {name}\(.*?(?=^class |\Z)", t, re.M | re.S)
            rules = re.findall(r"def formula\w*\([^)]*\):\n((?:\s*#.*\n|\s*\n)*)(.*)", body[0]) if body else []
            if name in M and len(rules) == 1 and re.fullmatch(r"\s*return (\w+\.empty_array\(\)|-?\d+(\.\d+)?|False)\s*", rules[0][1]):
                M[name]["input"] = True
touched = {n for f in changed for n in by_file.get(f, [])}
lists = set()
for f in [f for f in changed if "/parameters/" in f and f.endswith(".yaml")]:
    parts = pathlib.PurePosixPath(f.replace("policyengine_us/parameters/", "")).with_suffix("").parts
    leaf = parts[-1] if parts[-1] != "index" else parts[-2]
    lists |= set(re.findall(r"^\s*- ([a-z]\w+)\s*$", read(f) + read(f, OLD), re.M)) & set(M1)
    for g, text in sources.items():
        for depth in range(len(parts), min(5 if parts[1] == "states" else 3, len(parts)) - 1, -1):
            if ".".join(parts[:depth]) in text:  # the formula may take the rest of the path in later steps
                if all(re.search(rf"\b{re.escape(x)}\b", text) for x in {*parts[depth:], leaf} - {"index"}):
                    touched |= set(by_file[g])
                break


def names_in(text):
    found = {w for w in re.findall(r"[\"']([a-z]\w+)[\"']", text) if w in M1}
    for path in re.findall(r"gov(?:\.\w+){2,}", text):
        found |= set(re.findall(r"^\s*- ([a-z]\w+)\s*$", read("policyengine_us/parameters/" + path.replace(".", "/") + ".yaml"), re.M)) & set(M1)
    return found


level, seen, order = set(touched) | lists, set(touched) | lists, []
for depth in range(4):
    order += sorted(n for n in level if M1[n]["input"])
    level = {w for n in level if not M1[n]["input"] for w in names_in(sources.get(M1[n]["file"], ""))} - seen
    seen |= level
strict = lambda n: n in M0 and n in M1 and M0[n]["input"] and M1[n]["input"] and M1[n]["type"] in ("bool", "int", "float", "Enum") and M1[n]["entity"] in ("person", "tax_unit", "spm_unit", "household", "family")
SKIP = re.compile(r"^(age|state_\w+|.*_id|person_\w+|.*weight.*|.*_fips|in_\w+|snap_\w*unrounded|.*reported.*|ss_calculator_.*|.*_is_\w*input.*|county\w*|birth_year|.*_role_\w*|marital_unit\w*)$")
target = [n for n in dict.fromkeys(order) if strict(n) and not SKIP.match(n)][:220]
CORE_INPUTS = [n for n in """employment_income_before_lsr self_employment_income_before_lsr social_security_retirement social_security_disability social_security_survivors
taxable_private_pension_income taxable_interest_income tax_exempt_interest_income qualified_dividend_income non_qualified_dividend_income long_term_capital_gains_before_response short_term_capital_gains
rental_income unemployment_compensation child_support_received child_support_expense alimony_income is_disabled is_blind is_pregnant is_full_time_student is_veteran
weekly_hours_worked_before_lsr pre_subsidy_rent pre_subsidy_childcare_expenses real_estate_taxes home_mortgage_interest charitable_cash_donations
other_medical_expenses health_insurance_premiums_without_medicare_part_b spm_unit_cash_assets immigration_status has_esi meets_ssi_disability_criteria""".split() if n in M1 and strict(n)]
if not STATES:
    found = {m[1].upper() for f in changed for m in [re.search(r"/states/([a-z]{2})/", f)] if m}
    federal = [f for f in changed if not re.search(r"/states/[a-z]{2}/", f)]
    STATES = sorted(found) if found and not federal else [s for s in M1["state_code"]["options"] if s not in ("AA", "AE", "AP", "GU", "PR", "VI", "MP", "PW", "FM", "MH", "AS")]
    if found and not federal:
        STATES = STATES * 9 + ["TX", "NY", "CA"][: max(1, len(found))]
    elif found:
        STATES += sorted(found) * 6
say(len(changed), "changed files,", len(touched), "variables touched,", len(target), "inputs read by them, states:", " ".join(sorted(set(STATES)))[:200])

seed = random.Random(20261225)
AGES = [0, 1, 3, 5, 6, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 24]


def value(name):
    m = M1[name]; r = seed.random()
    if m["type"] == "bool":
        return not m["default"]
    if m["type"] == "Enum":
        return seed.choice([o for o in m["options"] if o != m["default"]] or m["options"])
    if m["type"] == "int" and "currency" not in m["unit"]:
        return seed.choice([1, 1, 2, 3, 4, 6, 12])
    if "currency" in m["unit"]:
        amount = seed.lognormvariate(8.6, 1.3) if "asset" in name or "value" in name else seed.lognormvariate(8.9, 1.2)
        amount = round(amount, 2) if r < 0.15 else float(round(amount, -2) if r < 0.6 else round(amount))
        return -amount if r > 0.93 and re.search("self_employment|capital_gain|rental|partnership|farm", name) else amount
    if "hour" in m["unit"] or "hours" in name:
        return float(seed.choice([5, 10, 19, 20, 30, 35, 40]))
    if "years" in name:
        return float(seed.choice([0, 1, 4, 5, 10]))
    if m["unit"] == "/1" or re.search("share|rate|fraction|percent", name):
        return round(seed.random(), 2)
    return float(seed.choice([1, 2, 3, 6, 12]))


def home():
    adults = seed.choice([1, 1, 2, 2, 2, 3]); children = seed.choice([0, 0, 1, 1, 2, 3])
    ages = [seed.choice([18, 19, 20, 21, 25, 30, 35, 40, 45, 50, 55, 59, 60, 62, 64, 65, 66, 67, 70, 75, 80]) for _ in range(adults)]
    ages += [seed.choice(AGES) for _ in range(children)]
    married = adults >= 2 and seed.random() < 0.6
    people = [{"age": a} for a in ages]
    units = [[0, 1] + list(range(adults, len(ages)))] if married else [[0] + list(range(adults, len(ages)))]
    units += [[i] for i in range(2 if married else 1, adults)]
    marital = [[0, 1]] if married else [[0]]
    marital += [[i] for i in range(2 if married else 1, len(ages))]
    given = {"household": {"state_code": seed.choice(STATES)}}
    chance = min(0.4, 9 / max(1, len(target)))
    for names, p in ((CORE_INPUTS, 0.13), (target, chance)):
        for n in names:
            entity = M1[n]["entity"]
            if entity == "person":
                for i, person in enumerate(people):
                    money = "currency" in M1[n]["unit"]
                    q = 0.55 if n == "employment_income_before_lsr" and i < adults else p * (0.25 if money and ages[i] < 15 else 1)
                    if n == "is_pregnant" and not 14 <= ages[i] <= 50:
                        continue
                    if seed.random() < q:
                        person[n] = value(n)
            elif seed.random() < p:
                given.setdefault(entity, {})[n] = value(n)
    return {"people": people, "tax_unit": units, "marital_unit": marital, "given": given}


FINAL = """household_net_income income_tax state_income_tax employee_payroll_tax self_employment_tax snap tanf ssi state_supplement wic medicaid medicaid_enrolled chip aca_ptc
free_school_meals child_care_subsidies spm_unit_benefits spm_unit_taxes household_benefits household_tax""".split()
readers = {n for f, text in sources.items() if "/variables/" in f and any(f"\"{t}\"" in text for t in list(touched)[:60]) for n in by_file[f]}
fits = lambda n: n in M0 and n in M1 and not (M0[n]["input"] and M1[n]["input"]) and M1[n]["type"] in ("bool", "int", "float", "Enum") and M0[n]["entity"] == M1[n]["entity"] and M0[n]["period"] == M1[n]["period"]
outputs = [n for n in dict.fromkeys([*FINAL, *EXTRA, *sorted(touched), *sorted(readers)[:40]]) if fits(n)][:130]
say(len(outputs), "results compared, of them", len([n for n in touched if n in M1 and n not in M0]), "new variables only in the change")


def both(homes, year, names):
    old.ask(do="run", households=homes, year=year, outputs=names); new.ask(do="run", households=homes, year=year, outputs=names)
    return old.get(), new.get()


def differs(a, b):
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) > max(0.011, 1e-6 * abs(float(a)))
        except (TypeError, ValueError):
            return True
    return a != b


def moves(a, b, keys=None):
    """household -> list of results that moved"""
    found = collections.defaultdict(list)
    for key in keys or a:
        x, y = a[key], b[key]
        if isinstance(x, str) or isinstance(y, str):
            if x != y:
                found[-1].append(f"{key}: before {x if isinstance(x, str) else 'fine'}; after {y if isinstance(y, str) else 'fine'}")
            continue
        for h, (p, q) in enumerate(zip(x, y)):
            if any(differs(i, j) for i, j in zip(p, q)):
                found[h].append(key)
    return found


def parts(homestead):
    """every input that can be left out, as (place, name)"""
    out = [(("person", i), n) for i, p in enumerate(homestead["people"]) for n in p if n != "age"]
    return out + [((e, 0), n) for e, d in homestead["given"].items() for n in d if n != "state_code"]


def without(homestead, gone):
    copy = json.loads(json.dumps(homestead))
    for (entity, i), n in gone:
        (copy["people"][i] if entity == "person" else copy["given"][entity]).pop(n, None)
    return copy


def only_new(homes, year, names):
    """The change alone: without its new inputs, and with them."""
    bare = [without(h, [p for p in parts(h) if p[1] in NEW]) for h in homes]
    new.ask(do="run", households=bare, year=year, outputs=names); a = new.get()
    new.ask(do="run", households=homes, year=year, outputs=names)
    return a, new.get()


refused, given_names = set(), set(target) | set(CORE_INPUTS)



VERSIONS = {"before-13033": "acca4c17a8865b74101c7088ee40b358ffe03331", "with-13033": "f096006950db2728dade37da682528339fd487f8", "main-24d70ed8": "24d70ed83a3f7a50c03bd0d285068f31964d314f"}
kids = {}
for label, sha in VERSIONS.items():
    fetch("/w/v-" + label, sha); kids[label] = Child("/w/v-" + label)
W = ["medicaid_enrolled", "snap", "aca_ptc", "household_net_income"]
def bad(kid, homes, year, names=W):
    kid.ask(do="run", households=homes, year=year, outputs=names); r = kid.get()
    return {k: v for k, v in r.items() if isinstance(v, str) and "CycleError" in v}
main = kids["main-24d70ed8"]; import copy
total = collections.Counter(); shown = 0
for year in (2026, 2027):
    homes = [home() for _ in range(COUNT)]
    found = []
    def split(hs):
        if not bad(main, [homes[h] for h in hs], year): return
        if len(hs) == 1: found.append(hs[0]); return
        m = len(hs) // 2; before = len(found); split(hs[:m]); split(hs[m:])
        if len(found) == before: say(year, "only together:", hs[:8], len(hs))
    for a in range(0, COUNT, 150): split(list(range(a, min(COUNT, a + 150))))
    say(year, len(found), "of", COUNT, "households fail alone on main-24d70ed8")
    for label, kid in kids.items():
        n = sum(bool(bad(kid, [homes[h]], year)) for h in found[:40]); say(year, label, n, "of the first", min(40, len(found)), "fail")
    for h in found[:3]:
        small = copy.deepcopy(homes[h]); go = True
        while go:
            go = False
            for d in [*small["people"], *small["given"].values()]:
                for k in [k for k in d if k not in ("age", "state_code")]:
                    v = d.pop(k)
                    if bad(main, [small], year): go = True
                    else: d[k] = v
        say(year, "SMALL", json.dumps(small)); r = bad(main, [small], year)
        for k, v in list(r.items())[:1]: print(k, v[:6000], flush=True)
        for label, kid in kids.items(): say("   ", label, "fails" if bad(kid, [small], year) else "works")
