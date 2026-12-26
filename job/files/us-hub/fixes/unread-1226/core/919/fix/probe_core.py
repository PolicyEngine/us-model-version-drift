"""Independent cases for periods given as the start or stop of Parameter.update."""

import inspect
import warnings

import numpy as np
import pytest

from policyengine_core.country_template import CountryTaxBenefitSystem
from policyengine_core.parameters import Parameter
from policyengine_core.periods import Instant, period
from policyengine_core.reforms import Reform, set_parameter
from policyengine_core.simulations import SimulationBuilder


def _rate():
    return Parameter("tax.rate", {"2015-01-01": 1, "2016-01-01": 2, "2017-01-01": 3})


def _history(parameter):
    return [(value.instant_str, value.value) for value in parameter.values_list]


def _quiet(parameter, **arguments):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        parameter.update(**arguments)
    return [w for w in caught if w.category is UserWarning]


# (arguments, dates to read, the values that the first or last day of the period gives)
CASES = {
    "start one year": (
        {"start": period("2026")},
        {"2025-12-31": 3, "2026-01-01": 5, "2030-01-01": 5},
    ),
    "start one month": (
        {"start": period("2026-03")},
        {"2026-02-28": 3, "2026-03-01": 5, "2030-01-01": 5},
    ),
    "start one day": (
        {"start": period("2026-03-15")},
        {"2026-03-14": 3, "2026-03-15": 5},
    ),
    "start two years": (
        {"start": period("year:2026:2")},
        {"2025-12-31": 3, "2026-01-01": 5, "2029-01-01": 5},
    ),
    "start rolling year": (
        {"start": period("year:2026-03")},
        {"2026-02-28": 3, "2026-03-01": 5},
    ),
    "start three months": (
        {"start": period("month:2026-03:3")},
        {"2026-02-28": 3, "2026-03-01": 5, "2027-01-01": 5},
    ),
    "start eternity": (
        {"start": period("ETERNITY")},
        {"2014-01-01": 5, "2016-06-01": 5, "2030-01-01": 5},
    ),
    "stop one year": (
        {"start": "2026-01-01", "stop": period("2026")},
        {"2025-12-31": 3, "2026-01-01": 5, "2026-12-31": 5, "2027-01-01": 3},
    ),
    "stop one month": (
        {"start": "2026-01-01", "stop": period("2026-03")},
        {"2026-01-01": 5, "2026-03-31": 5, "2026-04-01": 3},
    ),
    "stop one day": (
        {"start": "2026-01-01", "stop": period("2026-03-31")},
        {"2026-01-01": 5, "2026-03-31": 5, "2026-04-01": 3},
    ),
    "stop two years": (
        {"start": "2026-01-01", "stop": period("year:2026:2")},
        {"2026-01-01": 5, "2027-12-31": 5, "2028-01-01": 3},
    ),
    "stop last year there is": (
        {"start": "2026-01-01", "stop": period("9999")},
        {"2026-01-01": 5, "9999-06-01": 5},
    ),
    "stop eternity": (
        {"start": "2026-01-01", "stop": period("ETERNITY")},
        {"2025-12-31": 3, "2026-01-01": 5, "2090-01-01": 5},
    ),
    "both one year": (
        {"start": period("2026"), "stop": period("2026")},
        {"2025-12-31": 3, "2026-01-01": 5, "2026-12-31": 5, "2027-01-01": 3},
    ),
    "start one year, stop eternity": (
        {"start": period("2026"), "stop": period("ETERNITY")},
        {"2025-12-31": 3, "2026-01-01": 5, "2090-01-01": 5},
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_values(name):
    arguments, expected = CASES[name]
    parameter = _rate()
    _quiet(parameter, value=5, **arguments)
    assert {day: parameter(day) for day in expected} == expected


@pytest.mark.parametrize("name", CASES)
def test_the_history_holds_only_dates(name):
    arguments, _ = CASES[name]
    parameter = _rate()
    _quiet(parameter, value=5, **arguments)
    assert all(len(day) == 10 and day[4] == "-" for day, _ in _history(parameter))


@pytest.mark.parametrize("name", CASES)
def test_one_warning_for_each_period(name):
    arguments, _ = CASES[name]
    caught = _quiet(_rate(), value=5, **arguments)
    expected = sum(type(value).__name__ == "Period" for value in arguments.values())
    assert len(caught) == expected


def test_the_warning_points_to_the_caller():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        line = inspect.currentframe().f_lineno + 1
        _rate().update(value=5, start=period("2026"))
    assert [(w.filename, w.lineno) for w in caught] == [(__file__, line)]


@pytest.mark.parametrize(
    "arguments",
    [
        {"period": "2026"},
        {"period": period("year:2026:2")},
        {"start": "2026"},
        {"start": "2026-03"},
        {"start": Instant((2026, 1, 1)), "stop": Instant((2026, 12, 31))},
        {"start": period("2026").start, "stop": period("2026").stop},
        {},
    ],
)
def test_right_arguments_give_no_warning(arguments):
    assert _quiet(_rate(), value=5, **arguments) == []


def test_period_with_a_period_start_is_still_refused():
    with pytest.raises(TypeError):
        _rate().update(value=5, period="2026", start=period("2026"))


def _two_people(system):
    # Only Ann enters a salary, in January 2018 and in January 2019.
    return SimulationBuilder().build_from_entities(
        system,
        {
            "persons": {
                "Ann": {"salary": {"2018-01": 1000, "2019-01": 1000}},
                "Bob": {},
            },
            "households": {"home": {"parents": ["Ann", "Bob"]}},
        },
    )


@pytest.mark.parametrize("start", ["2018", "year:2018:2"])
def test_reform_that_passes_a_period_as_start(start):
    class raise_rate(Reform):
        def apply(self):
            _quiet(
                self.parameters.taxes.income_tax_rate, value=0.3, start=period(start)
            )

    baseline = CountryTaxBenefitSystem()
    before = _two_people(baseline)
    after = _two_people(raise_rate(baseline))
    for month in ("2018-01", "2019-01"):
        np.testing.assert_allclose(before.calculate("income_tax", month), [150, 0])
        np.testing.assert_allclose(after.calculate("income_tax", month), [300, 0])


def test_reform_that_passes_a_period_as_stop():
    class raise_rate(Reform):
        def apply(self):
            _quiet(
                self.parameters.taxes.income_tax_rate,
                value=0.3,
                start="2018-01-01",
                stop=period("2018"),
            )

    after = _two_people(raise_rate(CountryTaxBenefitSystem()))
    np.testing.assert_allclose(after.calculate("income_tax", "2018-01"), [300, 0])
    np.testing.assert_allclose(after.calculate("income_tax", "2019-01"), [150, 0])


def test_yearly_variable_after_a_period_start():
    class raise_minimum(Reform):
        def apply(self):
            _quiet(
                self.parameters.taxes.housing_tax.minimal_amount,
                value=900,
                start=period("year:2018:2"),
            )

    simulation = SimulationBuilder().build_from_entities(
        raise_minimum(CountryTaxBenefitSystem()),
        {
            "persons": {"Ann": {}, "Bob": {}},
            "households": {
                "one": {"parents": ["Ann"], "accommodation_size": {"2018-01": 10}},
                "two": {"parents": ["Bob"]},
            },
        },
    )
    np.testing.assert_allclose(simulation.calculate("housing_tax", "2018"), [900, 900])


def test_now_set_parameter_reads_a_period_stop_as_its_first_day():
    # Not touched by the change: recorded for the note.
    reform = set_parameter(
        "taxes.income_tax_rate", 0.3, start="2018-01-01", stop=period("2018")
    )
    rate = reform(CountryTaxBenefitSystem()).parameters.taxes.income_tax_rate
    assert (rate("2018-01-01"), rate("2018-01-02")) == (0.3, 0.15)


# With the one-line repair that the review asks for.
OLD = "if stop == Instant((9999, 12, 31)) and isinstance(stop, Instant):"
NEW = "if isinstance(stop, Instant) and stop >= Instant((9999, 12, 31)):"


@pytest.fixture
def repaired(monkeypatch):
    from policyengine_core.parameters import parameter as module

    source = inspect.getsource(module._update_bounds)
    assert source.count(OLD) == 1
    namespace = dict(vars(module))
    exec(source.replace(OLD, NEW), namespace)
    monkeypatch.setattr(module, "_update_bounds", namespace["_update_bounds"])


FOR_EVER = [
    ({"start": "2026-01-01", "stop": period("ETERNITY")}, 1),
    ({"start": "2026-01-01", "stop": period("ETERNITY").stop}, 0),
    ({"period": "ETERNITY"}, 0),
]


@pytest.mark.parametrize(("arguments", "warned"), FOR_EVER)
def test_now_an_eternity_raises(arguments, warned):
    with pytest.raises(ValueError, match="bad month number inf"):
        _quiet(_rate(), value=5, **arguments)


@pytest.mark.parametrize(("arguments", "warned"), FOR_EVER)
def test_repaired_an_eternity_has_no_end(repaired, arguments, warned):
    parameter = _rate()
    assert len(_quiet(parameter, value=5, **arguments)) == warned
    before = 5 if "period" in arguments else 3
    assert parameter("2025-12-31") == before
    assert parameter("2026-01-01") == parameter("2090-01-01") == 5
    assert all(len(day) == 10 for day, _ in _history(parameter))


@pytest.mark.parametrize("name", CASES)
def test_repaired_values(repaired, name):
    arguments, expected = CASES[name]
    parameter = _rate()
    caught = _quiet(parameter, value=5, **arguments)
    assert {day: parameter(day) for day in expected} == expected
    assert len(caught) == sum(type(v).__name__ == "Period" for v in arguments.values())
