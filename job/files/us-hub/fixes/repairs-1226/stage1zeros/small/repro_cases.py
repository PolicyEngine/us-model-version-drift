"""Ordinary homes with their entries only, and with every blank plain input stored at its default as the website's API stores it. Prints counts and texts only."""
import gc, os, sys, time
import numpy as np
from policyengine_core.enums import Enum
from policyengine_core.holders import Holder
from policyengine_core.reforms import Reform
from policyengine_us import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_us.system import system

LABEL, WITH_SWITCH = sys.argv[1], True
V = system.variables
THREE = ("social_security_retirement_data_year", "social_security_retirement_data_year_reported", "social_security_retirement_data_year_age")
OUT = ["household_net_income", "household_net_income_including_health_benefits", "household_tax", "household_benefits", "income_tax", "state_income_tax", "employee_payroll_tax", "social_security",
       "social_security_retirement", "social_security_disability", "social_security_survivors", "ssi", "snap", "tanf", "eitc", "ctc", "aca_ptc", "medicaid", "spm_unit_net_income"]
OUT = [n for n in OUT if n in V]
PLURAL = {e.key: e.plural for e in system.entities}
FILL = {}
for name, v in V.items():
    d = v.default_value
    if v.is_input_variable() and v.definition_period in ("year", "month", "eternity"):
        d = d.name if isinstance(d, Enum) else d
        if isinstance(d, (bool, int, float)) or v.value_type is Enum:
            FILL.setdefault(PLURAL[v.entity.key], {})[name] = d
print(LABEL, "inputs filled", sum(map(len, FILL.values())), "| birth_year filled:", "birth_year" in FILL["people"], "| age:", "age" in FILL["people"], flush=True)

def home(people, state, year, **groups):
    names = list(people)
    s = {"people": {p: {k: {year: x} for k, x in e.items()} for p, e in people.items()}}
    adults = [p for p in names if not p.startswith("child")]
    for plural in ("families", "tax_units", "spm_units", "households"):
        s[plural] = {plural: {"members": names, **{k: {year: x} for k, x in groups.get(plural, {}).items()}}}
    s["marital_units"] = {"m0": {"members": adults}, **{f"m{i}": {"members": [c]} for i, c in enumerate(names) if c not in adults}}
    s["households"]["households"]["state_name"] = {year: state}
    return s

def filled(s, year, leave=()):
    s = {p: {n: dict(e) for n, e in g.items()} for p, g in s.items()}
    for plural, g in s.items():
        for entries in g.values():
            for n, d in FILL.get(plural, {}).items():
                if n not in leave:
                    entries.setdefault(n, {year: d})
    return s

HOMES = {
    "one adult with wages": (dict(you=dict(age=40, employment_income=50_000)), "TX", {}),
    "low wages": (dict(you=dict(age=30, employment_income=14_000)), "CA", {}),
    "couple, two children": (dict(you=dict(age=38, employment_income=42_000), spouse=dict(age=36, employment_income=18_000), child1=dict(age=8, is_tax_unit_dependent=True), child2=dict(age=3, is_tax_unit_dependent=True)), "NY", {}),
    "single parent": (dict(you=dict(age=29, employment_income=21_000), child1=dict(age=5, is_tax_unit_dependent=True)), "OH", {}),
    "retired, benefit entered": (dict(you=dict(age=70, social_security_retirement=20_000)), "FL", {}),
    "retired couple with pension": (dict(you=dict(age=72, social_security_retirement=26_000, taxable_private_pension_income=15_000), spouse=dict(age=68, social_security_retirement=12_000)), "PA", {}),
    "disability benefit": (dict(you=dict(age=55, social_security_disability=16_000, is_disabled=True)), "GA", {}),
    "survivor": (dict(you=dict(age=62, social_security_survivors=14_000)), "IL", {}),
    "retired, small benefit": (dict(you=dict(age=67, social_security_retirement=7_000)), "MA", {}),
    "no income": (dict(you=dict(age=45)), "WA", {}),
    "self-employed": (dict(you=dict(age=50, self_employment_income=65_000)), "CO", {}),
    "high wages": (dict(you=dict(age=52, employment_income=240_000), spouse=dict(age=50, taxable_interest_income=4_000)), "NJ", {}),
}

def amounts(s, year, names=OUT, **k):
    sim, got = Simulation(situation=s, **k), {}
    for n in names:
        try:
            got[n] = np.asarray(sim.calculate(n, year)).astype(float)
        except Exception as e:
            got[n] = f"{type(e).__name__}: {e}"
    del sim; gc.collect()
    return got

def cause(s, year, target, expected):
    """One filled input that alone gives the difference, by halving, or the smallest half that still does."""
    names = sorted({n for g in FILL.values() for n in g})
    everything = set(names)
    def differs(keep):
        x = amounts(filled(s, year, everything - set(keep)), year, [target])[target]
        return isinstance(x, str) or not np.array_equal(x, expected)
    while len(names) > 1:
        half = names[:len(names) // 2], names[len(names) // 2:]
        part = next((h for h in half if differs(h)), None)
        if part is None:
            break
        names = part
    return names[:12]

SEEN = set()
total = same = stopped = other = 0
for name, (people, state, groups) in HOMES.items():
    for year in (2026, 2027):
        s = home(people, state, year, **groups)
        a, b = amounts(s, year), amounts(filled(s, year), year)
        total += 1
        errors = {n: x for n, x in b.items() if isinstance(x, str)}
        for x in {x for x in [*errors.values(), *(x for x in a.values() if isinstance(x, str))]} - SEEN:
            SEEN.add(x); print(LABEL, "TEXT", x, flush=True)
        if errors:
            stopped += 1
        bad = [n for n in OUT if n not in errors and not isinstance(a[n], str) and not np.array_equal(a[n], b[n])]
        if bad:
            other += 1
            for n in bad[:3]:
                print(LABEL, name, year, "DIFFERS", n, a[n], b[n], "cause", cause(s, year, n, a[n]) if other <= 4 else "-", flush=True)
        if not errors and not bad:
            same += 1
        c = amounts(filled(s, year, THREE), year)
        without_three = all(not isinstance(c[n], str) and np.array_equal(a[n], c[n]) for n in OUT)
        print(LABEL, f"{name} {year}: net income without the fill {a['household_net_income']}, with it {'STOPS' if 'household_net_income' in errors else b['household_net_income']}; amounts that stop {len(errors)} of {len(OUT)}: {', '.join(errors)}; filled except the three gives the same: {without_three}", flush=True)
print(LABEL, f"COUNT homes and years {total}, the same {same}, stopped {stopped}, another amount {other}", flush=True)

# The switch on, as a reform sets it.
switch = Reform.from_dict({"gov.simulation.project_reported_social_security_retirement": {"2024-01-01.2100-12-31": True}}, country_id="us")
for name in ("one adult with wages", "retired, benefit entered"):
    people, state, groups = HOMES[name]
    s = home(people, state, 2026)
    for how, x in (("entries only", s), ("every blank entry stored", filled(s, 2026)), ("every blank entry but the three", filled(s, 2026, THREE))):
        got = amounts(x, 2026, ["household_net_income"], reform=switch)["household_net_income"]
        print(LABEL, "SWITCH ON", name, "|", how, "|", got if isinstance(got, str) else got.tolist(), flush=True)

# What the check reads: a national-style file without the three inputs, and with them at zero.
from policyengine_us.tests.microsimulation.stage1_switch_off_cases import PUBLIC, single_year
from policyengine_us.tools.social_security import stage1_gate
real = Holder.get_array
for how, extra in (("without the three", {}), ("the three at zero", {n: [0.0] * 3 for n in THREE})):
    sim = Microsimulation(dataset=single_year(2026, {**PUBLIC, **extra}), dataset_end_year=2026)
    read = []
    def get_array(holder, *a, **k):
        if holder.variable.name in THREE:
            read.append(holder.variable.name)
        return real(holder, *a, **k)
    Holder.get_array = get_array
    try:
        answer = stage1_gate.stores_data_year_input(sim)
        direct = len(read)
    finally:
        Holder.get_array = real
    t = time.perf_counter()
    for _ in range(1000):
        stage1_gate.stores_data_year_input(sim)
    print(LABEL, "FILE", how, "| asked:", answer, "| arrays read by one call:", direct, "| microseconds a call:", round((time.perf_counter() - t) * 1000, 1), "| paid:", np.asarray(sim.calculate("social_security_retirement", 2026, use_weights=False)).tolist(), flush=True)
    del sim; gc.collect()
print(LABEL, "DONE", flush=True)
