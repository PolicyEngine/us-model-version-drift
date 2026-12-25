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



import copy
NEWFILES = json.loads('{"policyengine_us/variables/gov/states/co/ssa/co_adult_financial_medicaid_enrolled.py": "from policyengine_us.model_api import *\\n\\n\\nclass co_adult_financial_medicaid_enrolled(Variable):\\n    value_type = bool\\n    entity = Person\\n    label = \\"Medicaid enrollment for the Colorado Adult Financial deeming exemptions\\"\\n    documentation = (\\n        \\"Medicaid enrollment of the spouse or parent of a Colorado Old Age \\"\\n        \\"Pension or AND-CS client, for the 9 CCR 2503-5 3.534(C) and 3.549(F) \\"\\n        \\"deeming exemptions. Under the Medicaid community engagement \\"\\n        \\"requirement, enrollment can turn on membership of a household \\"\\n        \\"receiving SNAP (42 CFR 435.554(c)(7)), and SNAP counts both grants \\"\\n        \\"as income, so enrollment is computed in one private branch shared \\"\\n        \\"by both programs.\\"\\n    )\\n    definition_period = YEAR\\n    reference = (\\n        # 9 CCR 2503-5 3.534(C), PDF page 78\\n        \\"https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=78\\",\\n        # 9 CCR 2503-5 3.549(F), PDF page 95\\n        \\"https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=95\\",\\n        \\"https://www.ecfr.gov/current/title-42/section-435.554#p-435.554(c)(7)\\",\\n    )\\n\\n    def formula(person, period, parameters):\\n        # Reported current coverage counts as \\"receiving ... Medicaid\\"\\n        # (3.534(C), 3.549(F)) whatever projected eligibility and take-up say.\\n        reported = person(\\"receives_medicaid\\", period)\\n        # Nebraska, Montana and Iowa apply the community engagement requirement\\n        # to some applications and renewals in 2026, before the nationwide\\n        # start. is_medicaid_eligible then reads the requirement, and with it\\n        # SNAP, for everyone in the simulation, in every state.\\n        if not person(\\"is_medicaid_work_requirement_in_effect\\", period).any():\\n            return person(\\"medicaid_enrolled\\", period) | reported\\n\\n        # SNAP counts OAP and AND-CS as income, and Medicaid\'s SNAP\\n        # pass-through from the community engagement requirement\\n        # (42 CFR 435.554(c)(7)) reads SNAP receipt, so both grants, a\\n        # spouse\'s or parent\'s Medicaid enrollment and SNAP depend on each\\n        # other. Medicaid is computed in a private branch where only reported\\n        # coverage exempts income from OAP or AND-CS deeming: enrollment is\\n        # decided on the SNAP the household receives while the other spouses\'\\n        # and parents\' income is still deemed, before an exemption raises\\n        # either grant. One variable serves both programs, so neither opens a\\n        # branch inside the other\'s. The spouse keeps every Medicaid route,\\n        # supplied inputs included, and the result does not depend on\\n        # calculation order. Where a single unresolved exemption is all that\\n        # links a group of households through SNAP units and marriages, a\\n        # higher grant can only lower SNAP, so at most one outcome is\\n        # self-consistent, and this finds it when it exists; when none exists\\n        # (the exemption\'s higher grant would end the SNAP receipt that gave\\n        # the spouse Medicaid), it treats the spouse as enrolled. With several\\n        # unresolved exemptions linked that way, enrollment is decided with\\n        # all of their income deemed, which need not be self-consistent.\\n        simulation = person.simulation\\n        branch_name = f\\"{simulation.branch_name}_co_adult_financial_medicaid_{period}\\"\\n        with temporary_override_branch(\\n            simulation,\\n            branch_name,\\n            period,\\n            {\\"co_adult_financial_medicaid_enrolled\\": np.asarray(reported, dtype=bool)},\\n        ) as branch:\\n            return branch.calculate(\\"medicaid_enrolled\\", period) | reported\\n", "policyengine_us/variables/gov/hhs/medicaid/medicaid_enrolled_for_ssi_state_supplement.py": "from policyengine_us.model_api import *\\n\\n\\nclass medicaid_enrolled_for_ssi_state_supplement(Variable):\\n    value_type = bool\\n    entity = Person\\n    label = \\"Medicaid enrollment for SSI state supplement eligibility\\"\\n    definition_period = YEAR\\n    reference = (\\n        \\"https://www.in.gov/fssa/ompp/files/Medicaid_PM_5000.pdf#page=2\\",\\n        \\"https://www.in.gov/fssa/ddars/bba/provider-resources/residential-care-assistance-program/\\",\\n        \\"https://khap.kdhe.ks.gov/kfmam/policydocs/state%20supplemental%20payment%20program%20policy%20memo.pdf#page=2\\",\\n        \\"https://www.ecfr.gov/current/title-42/section-435.554\\",\\n    )\\n    documentation = (\\n        \\"Medicaid enrollment condition for SSI/aged/blind/disabled state \\"\\n        \\"supplement candidates that require Medicaid enrollment. \\"\\n        \\"Uses supplied enrollment or the supplied SNAP/TANF community \\"\\n        \\"engagement exclusion when available. Otherwise it calculates \\"\\n        \\"enrollment without the exclusion to avoid the dependency on SNAP. \\"\\n        \\"SSI-recipient Medicaid coverage and RCAP age, blindness, and \\"\\n        \\"disability exemptions do not rely on that exclusion. Other \\"\\n        \\"consumers must use medicaid_enrolled, which retains the exclusion.\\"\\n    )\\n\\n    def formula(person, period, parameters):\\n        # Nebraska, Montana and Iowa apply the community engagement requirement\\n        # to some applications and renewals in 2026, before the nationwide\\n        # start. is_medicaid_eligible then reads the requirement, and with it\\n        # SNAP, for everyone in the simulation, in every state.\\n        if not person(\\"is_medicaid_work_requirement_in_effect\\", period).any():\\n            return person(\\"medicaid_enrolled\\", period)\\n\\n        simulation = person.simulation\\n        holder = simulation.get_holder(\\"medicaid_enrolled\\")\\n        branch_name = simulation.branch_name\\n        if period in holder.get_input_periods(branch_name):\\n            return holder.get_array(period, branch_name)\\n\\n        # A supplied exclusion breaks the dependency on SNAP, so use ordinary\\n        # enrollment whether or not it was calculated first.\\n        pass_through = \\"medicaid_community_engagement_pass_through_eligible\\"\\n        january = period.first_month\\n        if january in simulation.get_holder(pass_through).get_input_periods(\\n            branch_name\\n        ):\\n            return person(\\"medicaid_enrolled\\", period)\\n\\n        # SNAP counts these supplements as income. Calculate Medicaid without\\n        # the SNAP/TANF exclusion to avoid recursing into SNAP.\\n        branch_name = f\\"{simulation.branch_name}_ssi_state_supplement_medicaid_{period}\\"\\n        with temporary_override_branch(\\n            simulation,\\n            branch_name,\\n            period,\\n            {pass_through: (january, np.zeros(person.count, dtype=bool))},\\n        ) as branch:\\n            return branch.calculate(\\"medicaid_enrolled\\", period)\\n"}')
GROUPS = json.loads('{"37": [{"people": [{"age": 66}, {"age": 62}, {"age": 22, "medicaid_community_engagement_review": "APPLICATION"}], "tax_unit": [[0, 1, 2]], "marital_unit": [[0, 1], [2]], "given": {"household": {"state_code": "NE"}}}, {"people": [{"age": 30}, {"age": 20}, {"age": 5, "meets_ssi_disability_criteria": true}], "tax_unit": [[0, 1, 2]], "marital_unit": [[0], [1], [2]], "given": {"household": {"state_code": "CO"}}}], "881": [{"people": [{"age": 35, "medicaid_community_engagement_review": "RENEWAL"}], "tax_unit": [[0]], "marital_unit": [[0]], "given": {"household": {"state_code": "NE"}}}, {"people": [{"age": 35}, {"age": 59}, {"age": 59}, {"age": 13, "is_blind": true}, {"age": 15}, {"age": 16}], "tax_unit": [[0, 3, 4, 5], [1], [2]], "marital_unit": [[0], [1], [2], [3], [4], [5]], "given": {"household": {"state_code": "CO"}}}], "675": [{"people": [{"age": 30, "is_blind": true}, {"age": 50}, {"age": 45}], "tax_unit": [[0], [1], [2]], "marital_unit": [[0], [1], [2]], "given": {"household": {"state_code": "CO"}}}, {"people": [{"age": 64}, {"age": 65, "medicaid_community_engagement_review": "RENEWAL"}, {"age": 17}, {"age": 12}], "tax_unit": [[0, 2, 3], [1]], "marital_unit": [[0], [1], [2], [3]], "given": {"household": {"state_code": "MT"}}}]}')
VERSIONS = {"with-11896": "671ec2e1120eb2a906ae9896fdd3ee0f89b34afb", "before-11896": "328afd93074a12fb33c62e967d63f0fea6f4dc8e", "main": BASE, "repaired": BASE}
W = ["medicaid_enrolled", "snap", "aca_ptc", "household_net_income", "state_supplement", "co_state_supplement", "co_oap", "in_ssp", "ks_sspp", "oh_rss", "ut_dhhs_ssp", "ssi", "wic"]
W = [w for w in W if w in M0]; say("results", W)
kids = {}
for label, sha in VERSIONS.items(): fetch("/w/v-" + label, sha)
for f, text in NEWFILES.items(): pathlib.Path("/w/v-repaired", f).write_text(text)
for label in VERSIONS: kids[label] = Child("/w/v-" + label)
def ask(label, homes, year, names=W): kids[label].ask(do="run", households=homes, year=year, outputs=names)
def errors(r): return sorted({f"{k}: {v[:60]}" for k, v in r.items() if isinstance(v, str)})
def everybody(homes, year, names=W):
    for label in VERSIONS: ask(label, homes, year, names)
    return {label: kids[label].get() for label in VERSIONS}
for n, group in GROUPS.items():
    for year in (2025, 2026, 2027):
        r = everybody(group, year); say("group", n, year, {k: "works" if not errors(v) else f"FAILS {len(errors(v))}" for k, v in r.items()})

one = lambda state, people, tax=None, marital=None, **more: {"people": people, "tax_unit": tax or [[i] for i in range(len(people))], "marital_unit": marital or [[i] for i in range(len(people))], "given": {"household": {"state_code": state}, **more}}
care = {"meets_ssi_disability_criteria": True, "ssi_lives_in_medical_treatment_facility": True, "ssi_medicaid_pays_majority_of_care": True}
first = {f"{s} {r.lower()} {w}": one(s, [{"age": 40, "employment_income_before_lsr": 5000 if w == "5000" else 0, "is_snap_workfare_participant": True, "medicaid_community_engagement_review": r}])
         for s in ("NE", "MT", "IA") for r in ("APPLICATION", "RENEWAL") for w in ("0", "5000")}
second = {
    "CO and-cs couple": one("CO", [{"age": 45, "is_disabled": True, "meets_ssi_disability_criteria": True}, {"age": 40, "taxable_private_pension_income": 9600, "is_snap_workfare_participant": True}], [[0, 1]], [[0, 1]]),
    "CO oap couple": one("CO", [{"age": 66, "social_security_retirement": 6000}, {"age": 45, "taxable_private_pension_income": 9600, "is_snap_workfare_participant": True}], [[0, 1]], [[0, 1]]),
    "CO oap couple, poor": one("CO", [{"age": 66}, {"age": 45, "employment_income_before_lsr": 3000}], [[0, 1]], [[0, 1]]),
    "IN facility": one("IN", [{"age": 45, **care}]),
    "IN residential": one("IN", [{"age": 70, "in_ssp_living_arrangement": "LICENSED_RESIDENTIAL", "social_security_retirement": 13000}]),
    "KS facility": one("KS", [{"age": 45, **care}, {"age": 40, "employment_income_before_lsr": 5000, "is_snap_workfare_participant": True}]),
    "OH certified": one("OH", [{"age": 70, "oh_rss_certified": True, "social_security_retirement": 6000}]),
    "UT facility": one("UT", [{"age": 45, **care}]),
}
def rows(r, h): return {k: (v if isinstance(v, str) else v[h]) for k, v in r.items()}
def gap(a, b): return [k for k in a if isinstance(a[k], str) or isinstance(b[k], str) or any(differs(x, y) for x, y in zip(a[k], b[k]))]
year = 2026
alone = {n: everybody([h], year) for n, h in {**first, **second}.items()}
for n in alone: say("alone", n, {k: (errors(v)[:1] or "works") for k, v in alone[n].items() if errors(v)} or "works everywhere", "| repaired = main:", not gap(rows(alone[n]["repaired"], 0), rows(alone[n]["main"], 0)))
for n in second: print("   ", n, json.dumps({k: v for k, v in rows(alone[n]["repaired"], 0).items() if any(v)}))
count = collections.Counter(); wrong = []
for a, x in first.items():
    for b, y in second.items():
        for homes, names in (([x, y], W), ([y, x], W[::-1])):
            r = everybody(homes, year, names); where = (0, 1) if homes[0] is x else (1, 0)
            for label, got in r.items():
                count[label, "pairs"] += 1; count[label, "fail"] += bool(errors(got))
                d = [f"{who}: {k}" for who, h in ((a, where[0]), (b, where[1])) for k in gap(rows(alone[who][label], 0), rows(got, h))] if not errors(got) else []
                count[label, "together differs from alone"] += bool(d)
                if d and label == "repaired": wrong.append((a, b, names[0], d))
for k, v in sorted(count.items()): say(*k, v)
print("repaired, together differs from alone:", json.dumps(wrong)[:3000], flush=True)

# random households: 1,200 a year in groups of 60, then the same ones in other company
for year in (2026, 2027):
    homes = [home() for _ in range(1200)]; order = list(range(1200)); random.Random(7).shuffle(order)
    def groups(idx):
        out = {}; bad = collections.Counter(); kinds = collections.Counter()
        for a in range(0, 1200, 60):
            part = idx[a:a + 60]
            for label in ("main", "repaired"): ask(label, [homes[h] for h in part], year)
            for label in ("main", "repaired"):
                r = kids[label].get(); bad[label] += bool(errors(r))
                for e in errors(r): kinds[label, re.sub(r"@.*?: ERROR ", " ", e)[:70]] += 1
                for j, h in enumerate(part): out[label, h] = rows(r, j)
        return out, bad, kinds
    A, bad_a, kinds = groups(list(range(1200))); B, bad_b, kinds_b = groups(order)
    say(year, "groups of 60 that fail, of 20:", dict(bad_a), "in other company:", dict(bad_b)); print("   ", dict((kinds + kinds_b).most_common(12)))
    ok = lambda r: not any(isinstance(v, str) for v in r.values())
    say(year, "repaired against main, households that move:", sum(bool(gap(A["main", h], A["repaired", h])) for h in range(1200) if ok(A["main", h]) and ok(A["repaired", h])), "of", sum(ok(A["main", h]) and ok(A["repaired", h]) for h in range(1200)))
    d = [h for h in range(1200) if ok(A["repaired", h]) and ok(B["repaired", h]) and gap(A["repaired", h], B["repaired", h])]
    say(year, "repaired, other company moves:", len(d), [(h, gap(A["repaired", h], B["repaired", h])[:4]) for h in d[:6]])
