"""Like rows_variable_ms.py, for a state with several cash grants ("also": more grants that make a unit worth keeping). The files are compressed.

One extra variable for a measurement run. It saves the rows of the state that is being worked out, and returns zeros.

SETTINGS is filled in by make_file_patch.py: the grant's name, the two months, and the entries to keep.
A unit's row holds its id, its weight, the grant for each month and the unit entries. People are kept only for units
that could move: somebody pays or gets support, gets SSI, no adult is there, or the unit has a grant."""
import os
import re
import sys

import pandas as pd

from policyengine_us.model_api import *

SETTINGS = {}


def _table(sim, population, names_by_year, names_by_month, year, months):
    known, rows = sim.tax_benefit_system.variables, {}
    for name in names_by_year:
        if name in known:
            rows[name] = np.asarray(sim.calculate(name, year))
    for name in names_by_month:
        if name in known:
            for month in months:
                rows[f"{name}@{month}"] = np.asarray(sim.calculate(name, f"{year}-{month:02d}"))
    table = pd.DataFrame(rows)
    for column in table:
        if table[column].dtype.kind == "f":
            table[column] = table[column].astype(float).round(4)
        elif table[column].dtype.kind == "b":
            table[column] = table[column].astype(int)
    return table


class count_rows(Variable):
    value_type = float
    entity = SPMUnit
    label = "Rows saved for a count"
    definition_period = YEAR

    def formula(spm_unit, period, parameters):
        sim, s, year = spm_unit.simulation, SETTINGS, period.start.year
        folder = os.environ.get("COUNT_OUT", "out")
        # Which entries come from the file: those that hold an array before anything here is worked out.
        held = [n for n in [*s["person_year"], *s["person_month"], *s["unit_year"], *s["unit_month"], "ssi", "person_id", "marital_unit_id"] if n in sim.tax_benefit_system.variables and sim.get_holder(n).get_known_periods()]
        with open(f"{folder}/count_held.txt", "w") as f:
            f.write("\n".join(held))
        # What the survey says about each parent id: a parent by birth, by marriage or by adoption, if the file kept it. Only read, never used in a formula.
        survey, trial = None, sys.modules.get("trial")
        try:
            file = trial.File(sys.argv[1])
            kept = [c for c in file.columns("person") if re.search("PAR|FAMREL|RRP|COHAB|SPOUS|MARITL", c)]
            print("survey columns:", ", ".join(kept), flush=True)
            if kept:
                ids = np.asarray(sim.calculate("person_id", year))
                survey = file.read("person", ["person_id", *kept], keep=np.isin(file.read("person", ["person_id"]).person_id.to_numpy(), ids))
        except Exception as error:
            print("survey columns not read:", type(error).__name__, flush=True)
        units = _table(sim, spm_unit, ["spm_unit_id", *s["unit_year"]], [s["grant"], *s["also"], *s["unit_month"]], year, s["months"])
        units.insert(1, "weight", np.asarray(sim.get_weights("spm_unit_id", year), float).round(4))  # only saved, never used in a formula
        people = _table(sim, spm_unit.members, ["person_id", *s["person_year"]], s["person_month"], year, s["months"])
        at = np.asarray(spm_unit.members_entity_id)
        people.insert(0, "spm_unit_id", units.spm_unit_id.to_numpy()[at])
        for key in ("tax_unit", "marital_unit", "household"):
            people.insert(1, f"{key}_row", np.asarray(sim.populations[key].members_entity_id))
        could = np.zeros(len(units), bool)
        for column in units:
            if column.split("@")[0] in [s["grant"], *s["also"]]:
                could |= units[column].to_numpy() != 0
        for column in people:
            if column.split("@")[0] in s["movers"]:
                could |= np.bincount(at, people[column].to_numpy(float) != 0, len(units)) > 0
        if s["movers"]:
            could |= np.bincount(at, people.age.to_numpy(float) >= 18, len(units)) == 0
        units["people_kept"] = could.astype(int)
        if survey is not None and survey.person_id.is_unique:
            people = people.merge(survey, on="person_id", how="left")
            at = np.asarray(spm_unit.members_entity_id)
        # A run over all states has one process for each, so each saves files of its own, and only the units with a grant.
        tail = f"_{int(np.asarray(sim.calculate('state_fips', year))[0])}" if s["every_state"] else ""
        (units[could] if s["every_state"] else units).to_csv(f"{folder}/count_units{tail}.csv.gz", index=False)
        people[could[at]].to_csv(f"{folder}/count_people{tail}.csv.gz", index=False)
        print("units", len(units), "weighted", round(float(units.weight.sum())), "kept", int(could.sum()), flush=True)
        return np.zeros(len(units))
