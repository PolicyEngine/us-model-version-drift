"""worker.py <core folder> <tree> <drawn homes> <answers>: the scholarship of every home for each month, and the home's net income, at one version."""
import json, os, sys

core, tree, source, target, everywhere = sys.argv[1:6]
sys.path[:0] = [core, tree]
os.chdir(tree)
from policyengine_us import Simulation  # noqa: E402
import policyengine_us  # noqa: E402

assert policyengine_us.__file__.startswith(tree + "/"), policyengine_us.__file__
system = Simulation.default_tax_benefit_system_instance
homes = json.load(open(source))
UNIT = {"bill": "spm_unit_pre_subsidy_childcare_expenses", "new": "sc_ccap_is_new_applicant", "category": "sc_ccap_protective_category"}
skipped = set()


def known(name):
    if name in system.variables:
        return True
    skipped.add(name)  # the two new entries don't exist on main
    return False


def calculated(name):
    variable = system.variables[name]
    return bool(variable.formulas) or bool(getattr(variable, "adds", None)) or bool(getattr(variable, "subtracts", None))


def key(home):
    names = {n for person in home["people"].values() for n in person if known(n) and calculated(n)}
    return (home["year"], *sorted(names))


groups = {}
for number, home in enumerate(homes):
    if home.get("state") and everywhere != "yes":
        continue
    groups.setdefault(key(home), []).append(number)
answers = [None] * len(homes)
for group, numbers in sorted(groups.items(), key=str):
    year, names = group[0], group[1:]
    for start in range(0, len(numbers), 400):
        part = numbers[start:start + 400]
        situation = {k: {} for k in ("people", "tax_units", "spm_units", "families", "households")}
        for number in part:
            home, tag = homes[number], f"h{number}_"
            members = [tag + n for n in home["people"]]
            for name, person in home["people"].items():
                entry = {}
                for variable, value in person.items():
                    if not known(variable):
                        continue
                    if value in ("all year", "from October"):
                        entry[variable] = {f"{year}-{m:02d}": True for m in range(1 if value == "all year" else 10, 13)}
                    else:
                        entry[variable] = {year: value}
                for variable in names:  # nobody in the group is left to the engine's stored 0
                    if variable not in entry:
                        entry[variable] = {year: False if system.variables[variable].value_type is bool else 0}
                situation["people"][tag + name] = entry
            for i, unit in enumerate(home["tax_units"]):
                situation["tax_units"][f"{tag}t{i}"] = {"members": [tag + n for n in unit]}
            spm = {"members": members, UNIT["bill"]: {year: home["bill"]}}
            if home.get("new") or home.get("typed"):
                spm[UNIT["new"]] = {f"{year}-{m:02d}": bool(home.get("new")) for m in range(10, 13)}
            if (home.get("category") or home.get("typed")) and known(UNIT["category"]):
                spm[UNIT["category"]] = {year: home.get("category") or "NOT_ENTERED"}
            situation["spm_units"][tag + "s"] = spm
            situation["families"][tag + "f"] = {"members": members}
            situation["households"][tag + "h"] = {"members": members, "state_code": {year: home.get("state", "SC")}, **({} if home.get("state") else {"county": {year: "RICHLAND_COUNTY_SC"}})}
        simulation = Simulation(situation=situation)
        order = {name: i for i, name in enumerate(simulation.populations["spm_unit"].ids)}
        house = {name: i for i, name in enumerate(simulation.populations["household"].ids)}
        months = [simulation.calculate("sc_ccap", f"{year}-{m:02d}") for m in range(1, 13)]
        net = simulation.calculate("household_net_income", year)
        for number in part:
            row, line = order[f"h{number}_s"], house[f"h{number}_h"]
            answers[number] = [[round(float(month[row]), 4) for month in months], round(float(net[line]), 2)]
    print(len(numbers), "homes", year, *names, flush=True)
print("not known here:", *sorted(skipped))
json.dump(answers, open(target, "w"))
