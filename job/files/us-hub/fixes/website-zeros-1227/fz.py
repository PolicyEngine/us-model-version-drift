"""Blank against filled. Draws households as a visitor enters them, calculates each with the entries only and with every blank plain
input filled as the website's API does (add_yearly_variables), and finds by halving which filled variable causes a difference."""
import collections, json, os, pathlib, random, sys, time, traceback
import numpy as np

TREE, F = sys.argv[1], pathlib.Path(sys.argv[2])
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_core.enums import Enum, EnumArray
from policyengine_core.holders import Holder
import policyengine_core.simulations.simulation as core_sim

T0 = time.time()
SHARD, SHARDS = int(os.environ.get("SHARD", "0")), int(os.environ.get("SHARDS", "1"))
MODE, LIMIT = os.environ.get("MODE", "draw"), int(os.environ.get("LIMIT", "100000"))
BUDGET = float(os.environ.get("BUDGET", "6000"))
SIZE = int(os.environ.get("SIZE", "25"))
SYSTEM = CountryTaxBenefitSystem()
V = SYSTEM.variables
PLURAL = {e.key: e.plural for e in SYSTEM.entities}
print("model", policyengine_us.__file__, "variables", len(V), flush=True)

# What the API fills: no formula, adds or subtracts; period year, month or eternity; default a number, a truth value or an enum member.
FILL = collections.defaultdict(dict)
for name, v in V.items():
    if v.is_input_variable() and v.definition_period in ("year", "month", "eternity"):
        if v.value_type is Enum:
            FILL[PLURAL[v.entity.key]][name] = v.default_value.name
        elif isinstance(v.default_value, (int, float, bool)):
            FILL[PLURAL[v.entity.key]][name] = v.default_value
EVERY = frozenset(n for d in FILL.values() for n in d)
# These three make every filled run fail (Stage1InputError), which would hide every other difference. They are tested once for each pool and left out of the rest.
STOPPERS = frozenset(x for x in os.environ.get("STOPPERS", "social_security_retirement_data_year,social_security_retirement_data_year_reported,social_security_retirement_data_year_age").split(",") if x)
# ALT=1 is the other half of that pair: the three are filled, and the calendar-year Social Security inputs they clash with are left out.
SS_YEAR = frozenset(n for n in EVERY if n not in STOPPERS and (n.startswith(("social_security_", "ss_calculator_")) or n == "birth_year"))
ALL = EVERY - SS_YEAR if os.environ.get("ALT") else EVERY - STOPPERS
if os.environ.get("ALT"):
    print("ALT: left out", len(SS_YEAR), "calendar-year Social Security inputs", flush=True)
print("filled by the API:", len(EVERY), "| left out of the main comparison:", sorted(STOPPERS), flush=True)


def expand(name, seen):
    if name in seen or name not in V:
        return
    seen.append(name)
    for part in (V[name].adds, V[name].subtracts):
        if isinstance(part, str):
            node = SYSTEM.parameters("2026-01-01")
            for word in part.split("."):
                node = getattr(node, word)
            part = list(node)
        for child in part or []:
            expand(child, seen)


def read_back():
    """The filled inputs whose default is not what the model reads after the API stored it under the year's key."""
    s = {"people": {"you": {"age": {"2026": 40}}}, "households": {"household": {"members": ["you"], "state_name": {"2026": "TX"}}}}
    for plural in PLURAL.values():
        s.setdefault(plural, {plural: {"members": ["you"]}})
        for d in s[plural].values():
            for n, x in FILL[plural].items():
                if n in ALL and n not in d:
                    d[n] = {"2026": x}
    sim, out = Simulation(situation=s), {}
    for plural in PLURAL.values():
        for n, x in FILL[plural].items():
            if n not in ALL or n in ("age", "state_name"):
                continue
            v = V[n]
            try:
                got = sim.calculate(n, "2026-03" if v.definition_period == "month" else "2026")
                got = got.decode_to_str()[0] if isinstance(got, EnumArray) else np.asarray(got)[0]
            except Exception as e:
                got = f"{type(e).__name__}: {str(e)[:120]}"
            same = str(got) == str(x) if isinstance(got, str) or isinstance(x, str) else abs(float(got) - float(x)) < 1e-9
            if not same:
                out[n] = (x, got if isinstance(got, str) else float(got), str(v.definition_period), getattr(v.set_input, "__name__", None))
    return out


try:
    CHANGED = read_back()
except Exception as e:
    CHANGED = {}
    print("READBACK failed", type(e).__name__, str(e)[:300], flush=True)
print("filled defaults that read back as something else:", len(CHANGED), flush=True)
for n, x in sorted(CHANGED.items()):
    print("READBACK", n, *x, flush=True)

MONEY = []
for top in ("household_net_income", "household_net_income_including_health_benefits", "household_tax", "household_benefits", "household_refundable_tax_credits",
            "household_health_benefits", "spm_unit_net_income", "income_tax", "state_income_tax"):
    expand(top, MONEY)
MONEY = [n for n in MONEY if not V[n].is_input_variable()]
import yaml
PROGRAMS = []
def walk(node):
    if isinstance(node, dict):
        for k, x in node.items():
            if k == "variable" and isinstance(x, str) and x in V and not V[x].is_input_variable():
                PROGRAMS.append(x)
            walk(x)
    elif isinstance(node, list):
        for x in node:
            walk(x)
walk(yaml.safe_load(open(f"{TREE}/policyengine_us/programs.yaml")))
ASKERS = json.load(open(F / "askers.json"))
import re, subprocess
have, extra, left = {a["file"] for a in ASKERS}, {}, []
for n in sorted(CHANGED, key=lambda n: ("ltss" in n, n)):
    files = subprocess.run(["grep", "-rlwF", "--include=*.py", n, f"{TREE}/policyengine_us/variables"], capture_output=True, text=True).stdout.split()
    files = sorted(f.split("policyengine_us/")[-1] for f in files if not f.endswith(f"/{n}.py"))
    for f in files[:4]:
        if f in have or f in extra:
            continue
        if len(extra) >= int(os.environ.get("EXTRAS", "80")):
            left.append(f); continue
        text = (pathlib.Path(TREE) / "policyengine_us" / f).read_text()
        words = sorted(set(re.findall(r"\b[a-z][a-z0-9_]{3,}\b", text)) & set(V))
        state = re.search(r"gov/states/([a-z]{2})/", f)
        extra[f] = {"file": f, "state": state.group(1).upper() if state else None, "defines": re.findall(r"^class (\w+)\(Variable\)", text, re.M), "named": words, "near": []}
print("aimed at these too:", len(extra), "| over the limit:", len(set(left)), sorted(set(left))[:20], flush=True)
ASKERS += list(extra.values())
if os.environ.get("FORMULAS"):  # the fourth way to ask: _get_exportable_input_periods in tools/section_911.py
    ASKERS.append({"file": "tools/section_911.py", "state": None, "defines": [], "named": ["foreign_earned_income_exclusion", "section_911_excluded_income"], "near": []})
DEFINED = [n for a in ASKERS for n in a["defines"] if n in V and not V[n].is_input_variable()]
OUT = list(dict.fromkeys(MONEY + PROGRAMS + DEFINED))
PAID = set(MONEY) | set(PROGRAMS)
print("outputs compared:", len(OUT), "of them amounts and programs", len(PAID), flush=True)

# Who asks whether something was entered, and about what.
ASKED, NOTE, WHO = collections.Counter(), {"on": True}, set()
def watch(name):
    real = getattr(Holder, name)
    def asked(self, *a, **k):
        if NOTE["on"]:
            frame = sys._getframe(1)
            for _ in range(3):
                f = frame.f_code.co_filename
                if f.endswith("tools/general.py") and frame.f_back is not None:
                    frame = frame.f_back
                    continue
                break
            if "policyengine_us/" in f:
                f = f.split("policyengine_us/")[-1]
                name = self.variable.name
                if f != "system.py" or name in WHO:
                    ASKED[(f, frame.f_lineno if name in WHO else 0, name)] += 1
        return real(self, *a, **k)
    setattr(Holder, name, asked)
for name in ("get_input_periods", "get_known_periods", "get_known_branch_periods"):
    if hasattr(Holder, name):
        watch(name)


def situation(homes, year, fill=frozenset()):
    """One situation for the homes, blank entries of the named variables filled as add_yearly_variables does."""
    s = {p: {} for p in PLURAL.values()}
    for tag, home in homes:
        names = [f"{tag}{p}" for p in home["people"]]
        for p, entries in home["people"].items():
            s["people"][f"{tag}{p}"] = {k: {year: x} for k, x in entries.items()}
        for plural in PLURAL.values():
            if plural == "people":
                continue
            groups = [names]
            if plural == "marital_units":
                adults = [n for n in names if "child" not in n]
                groups = [adults] + [[n] for n in names if "child" in n]
            for i, g in enumerate(groups):
                s[plural][f"{tag}{plural}{i}"] = {"members": g, **({k: {year: x} for k, x in home.get(plural, {}).items()} if i == 0 else {})}
    if fill:
        for plural, group in s.items():
            wanted = [(n, d) for n, d in FILL[plural].items() if n in fill]
            for entries in group.values():
                for n, d in wanted:
                    if n not in entries:
                        entries[n] = {year: d}
    return s


def calc(sim, name, year):
    try:
        x = sim.calculate(name, year)
        if isinstance(x, EnumArray):
            x = x.decode_to_str()
        x = np.asarray(x)
        return x.astype(np.float64) if x.dtype.kind in "biuf" else x.astype(str)
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:300]}"


def run(homes, year, fill=frozenset(), wanted=None):
    sim = Simulation(situation=situation(homes, year, fill))
    out = {}
    for name in wanted or OUT:
        out[name] = calc(sim, name, year)
    return out, sim


def owner(sim_or_none, name, homes, index):
    """Which home an entry of the array belongs to."""
    key = V[name].entity.key
    if key == "person":
        n = 0
        for i, (_, h) in enumerate(homes):
            n += len(h["people"])
            if index < n:
                return i
    if key == "marital_unit":
        n = 0
        for i, (_, h) in enumerate(homes):
            n += 1 + sum("child" in p for p in h["people"])
            if index < n:
                return i
    return index


def compare(a, b):
    """{variable: differing indexes, or 'error'}"""
    found = {}
    for name in a:
        if name not in b:
            continue
        x, y = a[name], b[name]
        if isinstance(x, str) or isinstance(y, str):
            if not (isinstance(x, str) and isinstance(y, str)):
                found[name] = "error"
            continue
        if x.shape != y.shape:
            found[name] = "error"; continue
        bad = (np.abs(np.nan_to_num(x) - np.nan_to_num(y)) > 0.01) | (np.isnan(x) != np.isnan(y)) if x.dtype.kind == "f" else x != y
        if bad.any():
            found[name] = np.flatnonzero(bad)
    return found


def explain(differs, names):
    """A smallest set of the filled names that still gives the difference (QuickXplain: leave out half again and again)."""
    tests = [0]
    def test(fill):
        tests[0] += 1
        return differs(frozenset(fill))
    def step(background, changed, names):
        if changed and test(background):
            return []
        if len(names) == 1:
            return list(names)
        half = len(names) // 2
        first, second = names[:half], names[half:]
        b = step(background + first, bool(first), second)
        a = step(background + b, bool(b), first)
        return a + b
    # Plain halving first: it is quick when one variable is enough.
    while len(names) > 1:
        half = len(names) // 2
        if test(names[:half]):
            names = names[:half]
        elif test(names[half:]):
            names = names[half:]
        else:
            return step([], False, names), tests[0]
    return names, tests[0]


ORDER = {"list": None}
real_calculate = core_sim.Simulation.calculate
def calculate(self, variable_name, period=None, *a, **k):
    x = real_calculate(self, variable_name, period, *a, **k)
    if ORDER["list"] is not None and self.branch_name == "default":
        key = (variable_name, str(period))
        if key not in ORDER["seen"]:
            ORDER["seen"].add(key); ORDER["list"].append((key, np.array(np.asarray(x))))
    return x
core_sim.Simulation.calculate = calculate


def first_difference(homes, year, cause, target):
    """The first formulas to finish with another value, and who asked about the cause."""
    lists = []
    WHO.clear(); WHO.update(cause)
    for fill in (frozenset(), frozenset(cause)):
        ORDER["list"], ORDER["seen"] = [], set()
        ASKED_BEFORE = ASKED.copy()
        run(homes, year, fill, [target])
        lists.append(ORDER["list"])
        asked = {k: n for k, n in (ASKED - ASKED_BEFORE).items() if k[2] in cause}
    ORDER["list"] = None
    WHO.clear()
    blank = dict(lists[0])
    chain = []
    for key, x in lists[1]:
        if key[0] in cause:
            continue
        y = blank.get(key)
        if y is not None and (y.shape != x.shape or (y != x).any()):
            chain.append(f"{key[0]}@{key[1]}")
    return chain[:6], sorted(f"{f}:{l} asks {v}" for f, l, v in asked)[:8]


# ---------- the draws ----------
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
def amount(r, lo, hi):
    return float(round(r.uniform(lo, hi), -2 if hi > 5000 else -1))
COMMON = {  # name: (who, draw)
    "self_employment_income": ("adults", lambda r: r.choice([0, amount(r, 500, 60000)])),
    "social_security_retirement": ("old", lambda r: amount(r, 6000, 40000)),
    "social_security_disability": ("one", lambda r: amount(r, 6000, 30000)),
    "social_security": ("one", lambda r: amount(r, 6000, 36000)),
    "unemployment_compensation": ("one", lambda r: amount(r, 1000, 20000)),
    "taxable_interest_income": ("one", lambda r: amount(r, 10, 9000)),
    "qualified_dividend_income": ("one", lambda r: amount(r, 10, 20000)),
    "long_term_capital_gains": ("one", lambda r: amount(r, 100, 60000)),
    "taxable_private_pension_income": ("one", lambda r: amount(r, 1000, 50000)),
    "alimony_income": ("one", lambda r: amount(r, 500, 15000)),
    "child_support_received": ("one", lambda r: amount(r, 500, 12000)),
    "rental_income": ("one", lambda r: amount(r, 500, 20000)),
    "tip_income": ("one", lambda r: amount(r, 500, 12000)),
    "veterans_benefits": ("one", lambda r: amount(r, 1000, 30000)),
    "workers_compensation": ("one", lambda r: amount(r, 1000, 30000)),
    "is_disabled": ("some", lambda r: r.random() < .6),
    "is_blind": ("some", lambda r: r.random() < .5),
    "is_pregnant": ("one", lambda r: True),
    "is_full_time_student": ("one", lambda r: True),
    "is_veteran": ("one", lambda r: True),
    "weekly_hours_worked": ("adults", lambda r: float(r.choice([0, 10, 20, 30, 40]))),
    "other_medical_expenses": ("one", lambda r: amount(r, 100, 15000)),
    "health_insurance_premiums": ("one", lambda r: amount(r, 100, 12000)),
    "pre_subsidy_childcare_expenses": ("children", lambda r: amount(r, 500, 18000)),
    "pre_subsidy_rent": ("one", lambda r: amount(r, 3000, 36000)),
    "rent": ("one", lambda r: amount(r, 3000, 36000)),
    "real_estate_taxes": ("one", lambda r: amount(r, 300, 15000)),
    "home_mortgage_interest": ("one", lambda r: amount(r, 500, 25000)),
    "charitable_cash_donations": ("one", lambda r: amount(r, 100, 15000)),
    "student_loan_interest": ("one", lambda r: amount(r, 100, 2500)),
    "traditional_401k_contributions": ("one", lambda r: amount(r, 500, 23000)),
    "traditional_ira_contributions": ("one", lambda r: amount(r, 500, 7000)),
    "bank_account_assets": ("one", lambda r: amount(r, 0, 30000)),
    "has_esi": ("one", lambda r: True),
    "offered_esi": ("one", lambda r: True),
    "railroad_benefits": ("one", lambda r: amount(r, 3000, 30000)),
    "receives_ssi": ("one", lambda r: True),
    "spm_unit_pre_subsidy_childcare_expenses": ("spm_units", lambda r: amount(r, 500, 24000)),
    "childcare_expenses": ("spm_units", lambda r: amount(r, 500, 24000)),
    "electricity_expense": ("spm_units", lambda r: amount(r, 200, 3000)),
    "gas_expense": ("spm_units", lambda r: amount(r, 200, 2500)),
    "heating_cooling_expense": ("spm_units", lambda r: amount(r, 200, 3500)),
    "heating_type": ("spm_units", lambda r: r.choice(["NATURAL_GAS", "ELECTRICITY", "FUEL_OIL", "PROPANE", "WOOD"])),
    "snap_assets": ("spm_units", lambda r: amount(r, 0, 9000)),
    "spm_unit_cash_assets": ("spm_units", lambda r: amount(r, 0, 9000)),
    "receives_housing_assistance": ("spm_units", lambda r: True),
    "receives_tanf": ("spm_units", lambda r: True),
    "household_vehicles_value": ("households", lambda r: amount(r, 0, 30000)),
}


def legal(name, value):
    v = V[name]
    if v.value_type is Enum:
        return value in v.possible_values.__members__
    return True


def draw_any(r, name):
    """An entry for an input that no list above covers."""
    v = V[name]
    if v.value_type is Enum:
        return r.choice([m.name for m in v.possible_values])
    if v.value_type is bool:
        return r.random() < .5
    if v.value_type is int:
        return r.choice([0, 1, 1, 2, 3, 10, 26])
    if v.value_type is float:
        return float(r.choice([0, 1, 5, 20, 300, 1500, 6000, 20000]))
    return None


def base_home(r, profile, state, low):
    people = {}
    adults = 2 if r.random() < .45 else 1
    lo, hi = {"young": (19, 45), "old": (65, 90), "mixed": (22, 70), "disabled": (25, 63)}[profile]
    for i in range(adults):
        people[["you", "partner"][i]] = {"age": r.randint(lo, hi)}
    kids = 0 if profile == "old" else r.choice([0, 1, 1, 2, 2, 3])
    for i in range(kids):
        people[f"child{i}"] = {"age": r.randint(0, 17)}
    for p in list(people):
        if "child" not in p:
            top = 32000 if low else 160000
            people[p]["employment_income"] = r.choice([0, amount(r, 1000, top), amount(r, 1000, top)]) if profile != "old" else r.choice([0, 0, amount(r, 500, 30000)])
        else:
            people[p]["employment_income"] = 0
    if profile == "disabled":
        people["you"]["is_disabled"] = True
    return {"people": people, "households": {"state_name": state}}


def enter(r, home, name, who, value):
    people = home["people"]
    adults, kids = [p for p in people if "child" not in p], [p for p in people if "child" in p]
    if who in ("spm_units", "households", "tax_units", "families", "marital_units"):
        home.setdefault(who, {})[name] = value(r)
        return
    who = {"one": [r.choice(adults)], "adults": adults, "old": adults, "children": kids or adults[:1], "some": list(people), "all": list(people)}[who]
    for p in who:
        if name in ("is_disabled", "is_blind") and p == "you" and home["people"][p].get(name):
            continue
        people[p][name] = value(r)


COUNTY = collections.defaultdict(list)
for m in V["county"].possible_values:
    COUNTY[m.name[-2:]].append(m.name)
# RICH=1: facts that many state programs need before they pay anything, entered in most pools beside the rest.
RICH = {"weekly_hours_worked_before_lsr": ("adults", lambda r: float(r.choice([20, 30, 35, 40]))), "childcare_hours_per_week": ("children", lambda r: float(r.choice([20, 35, 45]))),
        "childcare_days_per_week": ("children", lambda r: 5.0), "childcare_hours_per_day": ("children", lambda r: float(r.choice([4, 9]))), "childcare_attending_days_per_month": ("children", lambda r: 21.0),
        "pre_subsidy_childcare_expenses": ("children", lambda r: amount(r, 3000, 18000)), "heating_expense": ("spm_units", lambda r: amount(r, 200, 2500)),
        "electricity_expense": ("spm_units", lambda r: amount(r, 200, 2500)), "heating_type": ("spm_units", lambda r: r.choice(["NATURAL_GAS", "ELECTRICITY", "FUEL_OIL", "PROPANE", "WOOD"])),
        "pre_subsidy_rent": ("one", lambda r: amount(r, 6000, 24000)), "is_disabled": ("some", lambda r: r.random() < .4)}
NONZERO = collections.Counter()
def of(*x):
    return lambda r: r.choice(x)
def ohio(r):
    plan = [("county", "households", of(*COUNTY["OH"])), ("heating_expense", "spm_units", lambda r: amount(r, 200, 2500)), ("heating_type", "spm_units", of("NATURAL_GAS", "ELECTRICITY", "FUEL_OIL", "PROPANE", "WOOD")), ("is_disabled", "one", lambda r: r.random() < .7)]
    return r.choice(["young", "mixed", "disabled"]), "OH", True, plan
def montana(r):
    plan = [("immigration_status", "all", of("ASYLEE", "REFUGEE", "LEGAL_PERMANENT_RESIDENT", "CUBAN_HAITIAN_ENTRANT", "DEPORTATION_WITHHELD")),
            ("mt_tanf_us_entry_date", "all", lambda r: f"{r.randint(2012, 2025)}-0{r.randint(1, 9)}-01")]
    plan += [("weekly_hours_worked_before_lsr", "adults", of(35.0, 40.0)), ("employment_income", "adults", lambda r: amount(r, 0, 6000))]
    return "young", "MT", True, plan
def care(r):
    plan = [("medicaid_ltss_setting", "one", of("INSTITUTIONAL", "INSTITUTIONAL", "HCBS")), ("social_security_retirement", "adults", lambda r: amount(r, 9000, 60000)),
            ("taxable_private_pension_income", "one", lambda r: amount(r, 0, 40000)), ("taxable_interest_income", "one", lambda r: amount(r, 0, 9000)), ("bank_account_assets", "one", lambda r: amount(r, 0, 5000))]
    return "old", None, True, plan
SPECIAL = {"oh": ohio, "mt": montana, "ltss": care}


def pool(kind, number):
    """Homes that share a run: the same variables are entered in every one."""
    r = random.Random(f"{kind}-{number}")
    year = r.choice(["2026", "2026", "2027"])
    with_children = r.random() < .5  # as on the website: each child is entered as a dependent, so every home of the pool has one
    homes = []
    if kind == "common":
        names = r.sample(sorted(n for n in COMMON if n in V), r.randint(2, 9))
        profile, state, low, label = r.choice(["young", "young", "mixed", "old", "disabled"]), None, r.random() < .6, "common"
        if profile != "old":
            names = [n for n in names if COMMON[n][0] != "old"]
        plan = [(n, *COMMON[n]) for n in names]
    elif kind in SPECIAL:
        profile, state, low, plan = SPECIAL[kind](r)
        label = kind
    else:
        a = ASKERS[number // 3 % len(ASKERS)]
        label, state, low = a["file"], a["state"], r.random() < .8
        profile = r.choice(["young", "young", "mixed", "old", "disabled"]) if "long_term_care" not in a["file"] and "ltss" not in a["file"] else r.choice(["old", "old", "disabled", "mixed"])
        named = [n for n in a["named"] if n in V and n in ALL and n not in ("age", "state_fips")]
        if os.environ.get("FORMULAS"):  # totals with a formula, as a caller of the API can send them; not offered by the website's form
            totals = [n for n in a["named"] if n in V and n not in ALL and not V[n].is_input_variable() and V[n].value_type in (int, float, bool) and V[n].definition_period == "year"
                      and not n.startswith(("in_", "is_tax_unit", "household_", "spm_unit_net", "person_"))]
            named = r.sample(totals, min(len(totals), r.randint(1, 2))) if totals else named
        near = [n for n in a["near"] if n in V and n in ALL]
        names = (named if os.environ.get("FORMULAS") else r.sample(named, r.randint(0, min(len(named), 5)))) + r.sample(near, r.randint(0, min(len(near), 4)))
        plan = [(n, "one" if PLURAL[V[n].entity.key] == "people" and r.random() < .5 else "all" if PLURAL[V[n].entity.key] == "people" else PLURAL[V[n].entity.key], (lambda n: COMMON[n][1] if n in COMMON else lambda r: draw_any(r, n))(n)) for n in names]
        for n in r.sample(["pre_subsidy_childcare_expenses", "spm_unit_pre_subsidy_childcare_expenses", "rent", "unemployment_compensation", "other_medical_expenses", "is_disabled", "electricity_expense", "heating_type"], r.randint(0, 3)):
            if n not in names and n in V:
                plan.append((n, *COMMON[n]))
    county = False
    if os.environ.get("RICH") and kind not in SPECIAL:
        low, county = low or r.random() < .8, r.random() < .7
        plan += [(n, who, f) for n, (who, f) in RICH.items() if n in V and n not in {x[0] for x in plan} and r.random() < .7]
        if r.random() < .5:
            plan = [x for x in plan if x[0] != "employment_income"] + [("employment_income", "adults", lambda r: r.choice([0, amount(r, 500, 9000), amount(r, 500, 25000)]))]
    for i in range(SIZE):
        home = base_home(r, profile, state or r.choice(STATES), low)
        if county:
            home["households"]["county"] = r.choice(COUNTY[home["households"]["state_name"]])
        if with_children and profile != "old":
            if "child0" not in home["people"]:
                home["people"]["child0"] = {"age": r.randint(0, 17), "employment_income": 0}
            for p in home["people"]:
                if "child" in p:
                    home["people"][p]["is_tax_unit_dependent"] = True
        for n, who, value in plan:
            enter(r, home, n, who, value)
        homes.append((f"h{i}_", home))
    return label, year, homes, [n for n, *_ in plan]


def show(home):
    return json.dumps(home, separators=(",", ":"))


KNOWN = {}   # cause (tuple of variables) -> record
FAILS = {}
stats = collections.Counter()
EXTRA = [tuple(x.split("+")) for x in os.environ.get("CAUSES", "").split(",") if x]
for c in EXTRA:
    KNOWN[c] = None


def study(label, tag, year, homes, wanted=None):
    """Compare a pool, and name the cause of every difference."""
    blank, _ = run(homes, year, wanted=wanted)
    full, _ = run(homes, year, ALL, wanted)
    if STOPPERS:
        whole = run(homes, year, EVERY, ["household_net_income"])[0]["household_net_income"]
        stats["homes whose net income fails when everything is filled" if isinstance(whole, str) and not isinstance(blank.get("household_net_income"), str) else "homes whose net income works when everything is filled"] += len(homes)
        if isinstance(whole, str) and not stats["shown"]:
            stats["shown"] = 1; print("ALL FILLED:", whole, flush=True)
    diff = compare(blank, full)
    stats["outputs that fail blank and filled"] += sum(isinstance(x, str) and isinstance(full[n], str) for n, x in blank.items())
    for n, x in blank.items():
        if not isinstance(x, str) and x.dtype.kind == "f":
            NONZERO[n] += int((x != 0).sum())
        if isinstance(x, str) and isinstance(full[n], str) and n not in FAILS:
            FAILS[n] = x; print("FAILS BOTH WAYS", n, x[:200], flush=True)
    stats["pools"] += 1; stats["homes"] += len(homes)
    homes_diff = lambda d, only=None: {owner(None, n, homes, int(i)) for n, x in d.items() if (only is None or n in only) and not isinstance(x, str) for i in x} | ({-1} if any(isinstance(x, str) and (only is None or n in only) for n, x in d.items()) else set())
    if not diff:
        return blank, full, set(), {}
    paid, anyd = homes_diff(diff, PAID), homes_diff(diff)
    stats["homes with another amount"] += len(paid - {-1}); stats["homes with any other output"] += len(anyd - {-1}); stats["pools that differ"] += 1
    print(f"DIFF {tag} {label} {year}: {len(paid - {-1})} homes by amount, {len(anyd - {-1})} by any output; " + ", ".join(f"{n}({'error' if isinstance(x, str) else len(x)})" for n, x in list(diff.items())[:14]), flush=True)
    used = set()
    seen_here = {}
    for c in list(KNOWN):  # causes found before, one at a time
        d = compare(blank, run(homes, year, frozenset(c), list(diff))[0]) if set(c) <= ALL else {}
        d = {n: x for n, x in d.items() if n in diff}
        if d:
            used |= set(c); seen_here[c] = d
    for attempt in range(8):
        rest = ALL - used
        d = compare({n: blank[n] for n in diff}, run(homes, year, rest, list(diff))[0]) if used else diff
        if not d:
            break
        ranked = sorted(d, key=lambda n: (n not in PAID, isinstance(d[n], str), OUT.index(n) if n in OUT else 0))
        target = ranked[0]
        if isinstance(d[target], str):
            chosen, sub = 0, homes
        else:
            chosen = owner(None, target, homes, int(d[target][0])); sub = [homes[chosen]]
        def differs(fill, sub=sub, target=target):
            return target in compare(run(sub, year, fill, [target])[0], base)
        alone = True
        base = run(sub, year, wanted=[target])[0]
        if not differs(rest):
            alone, sub = False, homes
            base = run(sub, year, wanted=[target])[0]
            differs = lambda fill, sub=homes: target in compare(run(sub, year, fill, [target])[0], base)
            if not differs(rest):
                print(f"  UNSTABLE {target}: differs only when other outputs are calculated first", flush=True)
                stats["unstable"] += 1
                break
        cause, tests = explain(differs, sorted(rest))
        cause = tuple(sorted(cause))
        chain, asked = first_difference(sub, year, cause, target)
        one = [homes[chosen]]
        a, b, c = run(one, year)[0], run(one, year, ALL)[0], run(one, year, frozenset(cause))[0]
        def sums(d1, d2):
            out = {}
            for n, x in compare(d1, d2).items():
                out[n] = [d1[n] if isinstance(d1[n], str) else d1[n].tolist(), d2[n] if isinstance(d2[n], str) else d2[n].tolist()]
            return dict(sorted(out.items(), key=lambda kv: kv[0] not in PAID)[:12])
        record = dict(cause=cause, target=target, alone=alone, tests=tests, label=label, tag=tag, year=year, first=chain, asked=asked, home=homes[chosen][1], cause_only=sums(a, c), all_filled=sums(a, b))
        KNOWN[cause] = record
        print("CAUSE " + json.dumps(record, separators=(",", ":"), default=str)[:30000], flush=True)
        used |= set(cause)
        dd = compare(blank, run(homes, year, frozenset(cause), list(diff))[0])
        seen_here[cause] = {n: x for n, x in dd.items() if n in diff}
    for c, d in seen_here.items():
        stats["cause " + "+".join(c) + " | homes by amount"] += len(homes_diff(d, PAID) - {-1})
        stats["cause " + "+".join(c) + " | homes by any output"] += len(homes_diff(d) - {-1})
        print(f"  by {'+'.join(c)}: {len(homes_diff(d, PAID) - {-1})} homes by amount, outputs {', '.join(list(d)[:8])}", flush=True)
    return blank, full, anyd, diff


if __name__ == "__main__":
    kinds = [("common", i) for i in range(int(os.environ.get("COMMONPOOLS", "160")))] + [("aim", i) for i in range(3 * len(ASKERS))]
    if os.environ.get("KINDS"):  # e.g. oh:4,mt:3,ltss:8
        kinds = [(k.split(":")[0], i) for k in os.environ["KINDS"].split(",") for i in range(int(k.split(":")[1]))]
    kinds = [k for i, k in enumerate(kinds) if i % SHARDS == SHARD][:LIMIT]
    if os.environ.get("ONLY"):
        kinds = [(k.rsplit("-", 1)[0], int(k.rsplit("-", 1)[1])) for k in os.environ["ONLY"].split(",")][SHARD::SHARDS]
    checked = random.Random(f"alone-{SHARD}")
    done = []
    for kind, number in kinds:
        if time.time() - T0 > BUDGET:
            print("BUDGET reached; pools left out:", len(kinds) - len(done), kinds[len(done):][:3], flush=True)
            break
        t = time.time()
        label, year, homes, names = pool(kind, number)
        try:
            blank, full, differ, diff = study(label, f"{kind}-{number}", year, homes)
        except Exception as e:
            stats["pools that failed"] += 1
            print(f"FAILED {kind}-{number} {label} {names}: {type(e).__name__}: {str(e)[:300]}", flush=True)
            if stats["pools that failed"] < 4:
                traceback.print_exc()
            done.append(kind); continue
        if len(done) % 3 == 0:  # one home of the pool alone, both ways: does the pool give each home what it gets alone?
            i = checked.randrange(len(homes))
            a, b = run([homes[i]], year)[0], run([homes[i]], year, ALL)[0]
            stats["homes also alone"] += 1
            alone_diff = bool(compare(a, b))
            stats["alone and pool agree on differing" if alone_diff == (i in differ) else "ALONE AND POOL DISAGREE ON DIFFERING"] += 1
            if alone_diff != (i in differ):
                print(f"DISAGREE {kind}-{number} home {i}: alone {list(compare(a, b))[:8]}, pool says {i in differ}", flush=True)
        done.append(kind)
        if len(done) <= 5 or len(done) % 20 == 0:
            print(f"{len(done)} pools, last {time.time() - t:.0f} s, {time.time() - T0:.0f} s in all", flush=True)
    print("STATS " + json.dumps(stats), flush=True)
    print("NONZERO " + json.dumps({n: NONZERO[n] for n in OUT}), flush=True)
    for (f, line, name), n in sorted(ASKED.items()):
        v = V[name]
        print(f"ASKED {f} {name} {'plain' if name in ALL else 'plain-not-filled' if v.is_input_variable() else 'formula'} {getattr(v.default_value, 'name', v.default_value)} {n}")
