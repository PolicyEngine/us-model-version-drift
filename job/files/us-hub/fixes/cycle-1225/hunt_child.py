"""Keeps one version of policyengine-us loaded and answers questions about households, one JSON line in, one JSON line out."""
import json, re, sys, traceback, warnings

warnings.filterwarnings("ignore")
repo = sys.argv[1]
talk = sys.stdout
sys.stdout = sys.stderr
import numpy as np  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
SYSTEM = Simulation.default_tax_benefit_system_instance
PLURAL = {"person": "people", "tax_unit": "tax_units", "spm_unit": "spm_units", "family": "families", "marital_unit": "marital_units", "household": "households"}


def meta():
    found = {}
    for name, v in SYSTEM.variables.items():
        kind = v.value_type.__name__ if v.value_type.__name__ in ("bool", "int", "float", "str", "date") else "Enum"
        found[name] = dict(entity=v.entity.key, type=kind, period=v.definition_period, unit=str(v.unit), label=v.label,
                           input=not v.formulas and not v.adds and not v.subtracts,
                           options=[o.name for o in v.possible_values] if kind == "Enum" else None,
                           default=v.default_value.name if kind == "Enum" else (v.default_value if kind != "date" else None))
    return found


def situation(households, year):
    s = {p: {} for p in PLURAL.values()}
    for h, home in enumerate(households):
        names = [f"h{h}p{i}" for i in range(len(home["people"]))]
        for name, person in zip(names, home["people"]):
            s["people"][name] = {k: {year: v} for k, v in person.items()}
        for entity in ("tax_unit", "marital_unit"):
            for u, members in enumerate(home[entity]):
                s[PLURAL[entity]][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members], **{k: {year: v} for k, v in home["given"].get(entity, {}).items()}}
        for entity in ("spm_unit", "family", "household"):
            s[PLURAL[entity]][f"h{h}{entity}"] = {"members": names, **{k: {year: v} for k, v in home["given"].get(entity, {}).items()}}
    return s


def answer(households, year, outputs):
    sim = Simulation(situation=situation(households, year), start_instant=f"{min(year, 2024)}-01-01")
    count = len(households)
    owner = {}
    for key, population in sim.populations.items():
        owner[key] = np.array([int(re.match(r"h(\d+)", str(i))[1]) for i in population.ids])
    result = {}
    for name in outputs:
        v = sim.tax_benefit_system.variables[name]
        periods = [str(year)] if v.definition_period != "month" else [f"{year}-01", f"{year}-07"]
        if v.definition_period == "eternity":
            periods = [str(year)]
        for period in periods:
            try:
                values = sim.calculate(name, period, decode_enums=True)
                values = np.asarray(values)
                rows = [[] for _ in range(count)]
                for o, x in zip(owner[v.entity.key], values.tolist()):
                    rows[o].append(round(x, 4) if isinstance(x, float) else x)
                result[f"{name}@{period}"] = rows
            except Exception as error:  # an error on one side only counts as a difference
                result[f"{name}@{period}"] = "ERROR " + type(error).__name__ + ": " + str(error)[:7000]
    return result


for line in sys.stdin:
    ask = json.loads(line)
    try:
        got = meta() if ask["do"] == "meta" else answer(ask["households"], ask["year"], ask["outputs"])
        reply = {"ok": got}
    except Exception:
        reply = {"error": traceback.format_exc()[-3000:]}
    talk.write(json.dumps(reply) + "\n")
    talk.flush()
