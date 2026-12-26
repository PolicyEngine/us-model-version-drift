"""Print what the cases give at this commit."""

from datetime import date

import numpy as np
import pytest

from policyengine_core.country_template import CountryTaxBenefitSystem, entities
from policyengine_core.holders import (
    set_input_dispatch_by_period,
    set_input_divide_by_period,
)
from policyengine_core.periods import ETERNITY, MONTH, YEAR, period
from policyengine_core.reforms import Reform
from policyengine_core.simulations import SimulationBuilder
from policyengine_core.simulations.simulation_builder import group_positions
from policyengine_core.variables import Variable


def _variable(name, value_type, when, **attributes):
    return type(
        name,
        (Variable,),
        {
            "value_type": value_type,
            "entity": entities.Household,
            "definition_period": when,
            "label": name,
            **attributes,
        },
    )


@pytest.fixture
def system():
    made = CountryTaxBenefitSystem()
    made.add_variables(
        _variable("gets_help", bool, YEAR),
        _variable("pays_rent", bool, YEAR, default_value=True),
        _variable("moved_in", date, YEAR, default_value=date(1980, 1, 1)),
        _variable("rooms", int, ETERNITY),
        _variable("amount", float, MONTH, set_input=set_input_divide_by_period),
        _variable("spread", float, MONTH, set_input=set_input_dispatch_by_period),
        _variable(
            "bill", float, MONTH, default_value=7, set_input=set_input_divide_by_period
        ),
        _variable(
            "yearly", float, YEAR, default_value=5, set_input=set_input_divide_by_period
        ),
    )
    return made


def _build(system, households, people="ab", builder=None, **extra):
    return (builder or SimulationBuilder()).build_from_dict(
        system, {"persons": {p: {} for p in people}, "households": households, **extra}
    )


def _read(simulation, name, when):
    return np.asarray(simulation.calculate(name, period(when))).tolist()


def _said(run):
    try:
        return run()
    except Exception as error:  # the message is the result
        return f"{type(error).__name__}: {str(error)[:150]}"


def test_print_every_case(system, capsys):
    lines = []

    def case(label, run):
        lines.append(f"CASE {label} | {_said(run)}")

    def one(given, reads, people="ab", households=None, **extra):
        homes = households or {"home": {"parents": ["a"], **given}}
        simulation = _build(system, homes, people, **extra)
        return [_said(lambda n=n, w=w: _read(simulation, n, w)) for n, w in reads]

    jan, feb = "2017-01", "2017-02"
    case("rent jan feb", lambda: one({"rent": {jan: 1000}}, [("rent", jan), ("rent", feb)]))
    case("eternal", lambda: one({"rooms": {"ETERNITY": 3}}, [("rooms", jan)]))
    case("dispatched", lambda: one({"spread": {"2017": 4}}, [("spread", "2017-05")]))
    case("empty group", lambda: one({}, [("rent", jan)], households={"h": {"parents": ["a"], "rent": {jan: 1000}}, "empty": {}}))
    case("tax", lambda: one({"accommodation_size": {jan: 100}}, [("housing_tax", "2017"), ("accommodation_size", jan)]))
    axis = {"name": "rent", "period": jan, "min": 100, "max": 200, "count": 2}
    case("axis", lambda: one({"rent": {jan: 300}}, [("rent", jan)], axes=[[axis]]))
    case("flag", lambda: one({"gets_help": {"2017": True}}, [("gets_help", "2017")]))
    case("flag true by default", lambda: one({"pays_rent": {"2017": False}}, [("pays_rent", "2017")]))
    case("date", lambda: one({"moved_in": {"2017": "2001-01-01"}}, [("moved_in", "2017")]))
    for name, given in (("gets_help", True), ("yearly", 9)):
        homes = {"h": {"parents": ["a"], name: {"2017": given}}, "i": {"parents": ["b"]}}
        case(f"two listed {name}", lambda: one({}, [(name, "2017")], "abc", homes))
    for name in ("amount", "bill"):
        homes = {"h": {"parents": ["a"], name: {"2017": 120}}, "i": {"parents": ["b"], name: {jan: 10}}}
        for people in ("ab", "abc"):
            case(f"year beside month {name} {people}", lambda: one({}, [(name, jan), (name, feb)], people, homes))
    homes = {"h": {"parents": ["a"], "bill": {"2017": 120}}, "i": {"parents": ["b"]}}
    case("listed household without a bill", lambda: one({}, [("bill", jan), ("bill", feb)], "ab", homes))
    homes = {"h": {"parents": ["a"], "bill": {jan: 10}}, "i": {"parents": ["b"]}}
    case("the same, bill for a month", lambda: one({}, [("bill", jan), ("bill", feb)], "ab", homes))

    class double_rate(Reform):
        def apply(self):
            def change(parameters):
                parameters.taxes.housing_tax.rate.update(period="2017", value=20)
                return parameters

            self.modify_parameters(change)

    home = {"home": {"parents": ["a"], "accommodation_size": {jan: 100}}}
    case("tax with reform", lambda: _read(_build(double_rate(system), home), "housing_tax", "2017"))
    case("branch", lambda: _read(_build(system, home).get_branch("other"), "accommodation_size", jan))
    builder = SimulationBuilder()
    rents = {"home": {"parents": ["a"], "rent": {jan: 1000}}}
    for turn in (1, 2):
        case(f"builder use {turn}", lambda: _read(_build(system, rents, builder=builder), "rent", jan))
    for label, missing in (("nan", float("nan")), ("none", None)):
        ids = np.array([missing, 1], dtype=object)
        case(f"missing id {label}", lambda: group_positions(ids, ids.copy()).tolist())
    with capsys.disabled():
        print("\n" + "\n".join(lines), flush=True)
