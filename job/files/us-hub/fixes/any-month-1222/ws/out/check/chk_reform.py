"""Reforms: one works out SSI receipt month by month, one adds a new monthly yes/no program to the Lifeline list."""
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
if len(sys.argv) < 2:
    from chk_lib import BASE, HERE, OUT, REPO, run_all, worktree

    worktree(BASE)
    run_all([("reform-main", BASE, HERE / "chk_reform.py", ["main"]), ("reform-new", REPO, HERE / "chk_reform.py", ["new"])], 2)
    for x in ("main", "new"):
        print((OUT / f"reform-{x}.log").read_text()[-3500:])
    sys.exit()
from policyengine_core.reforms import Reform
from policyengine_us import Simulation
from policyengine_us.model_api import *

print("##", sys.argv[1])


def situation(**person):
    return dict(people={"a": {"age": {"2026": 40}, "employment_income": {"2026": 90_000}, **person}}, spm_units={"s": {"members": ["a"], "phone_cost": {"2026": 600}}},
                households={"h": {"members": ["a"], "state_code": {"2026": "TX"}}})


class receives_ssi(Variable):
    value_type = bool
    entity = Person
    label = "SSI receipt a reform works out, in June only"
    definition_period = MONTH

    def formula(person, period, parameters):
        return (person("age", period.this_year) >= 40) & (period.start.month == 6)


class new_program(Variable):
    value_type = bool
    entity = Person
    label = "A program a reform adds, in June only"
    definition_period = MONTH

    def formula(person, period, parameters):
        return (person("age", period.this_year) >= 40) & (period.start.month == 6)


class works_out(Reform):
    def apply(self):
        self.update_variable(receives_ssi)


def longer(parameters):
    node = parameters.gov.fcc.lifeline.categorical_eligibility
    node.update(start=instant("2026-01-01"), value=[*dict.fromkeys([*node("2026-01-01"), "new_program"])])
    return parameters


class adds_one(Reform):
    def apply(self):
        self.update_variable(new_program) if "new_program" in self.variables else self.add_variable(new_program)
        self.modify_parameters(longer)


from policyengine_core.periods import instant

for title, extra in (("no reform", {}), ("works out SSI receipt", dict(reform=works_out)), ("adds a program", dict(reform=adds_one))):
    try:
        sim = Simulation(situation=situation(), **extra)
        print(title, "|", [(n, float(sim.calculate(n, 2026)[0])) for n in ("is_lifeline_eligible", "lifeline", "is_acp_eligible")], "| SSI in June", bool(sim.calculate("receives_ssi", "2026-06")[0]), flush=True)
    except Exception as error:
        print(title, "|", type(error).__name__, str(error)[:300], flush=True)
