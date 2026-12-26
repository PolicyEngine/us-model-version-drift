"""Independent checks of what the parameter guide says about reading values."""

import datetime
import doctest
from pathlib import Path

import numpy as np
import pytest

import policyengine_core
from policyengine_core.country_template import CountryTaxBenefitSystem
from policyengine_core.errors import ParameterNotFoundError
from policyengine_core.parameters.operations import get_parameter
from policyengine_core.periods import period
from policyengine_core.reforms import Reform
from policyengine_core.simulations import SimulationBuilder

# The new section, as the change has it, so that it can run on another commit too.
SECTION = r'''
## Reading parameter values

Run these examples in order in one Python session. The country template comes with Core. Call a parameter with a date to get the most recent value set on or before that day.

```pycon
>>> from policyengine_core.country_template import CountryTaxBenefitSystem
>>> parameters = CountryTaxBenefitSystem().parameters
>>> rate = parameters.taxes.income_tax_rate
>>> print(rate("2012-01-01"))
0.16
```

To read several values for the same day, call the `taxes` node once. Read its children by name, or use a key if the name comes from a string.

```pycon
>>> day = "2017-01-01"
>>> taxes = parameters.taxes(day)
>>> print(taxes.income_tax_rate)
0.15
>>> print(taxes.housing_tax.rate)
10
>>> key = "income_tax_rate"
>>> print(taxes[key])
0.15
```

The social security contribution is a marginal scale. Pass an array of incomes to `calc` to get one contribution per income. On this date the first 6,000 euros are charged at 2% and the next 4,000 at 6%, giving 360 euros on 10,000. Brackets start at index zero, so `rates[1]` gives the second rate.

```pycon
>>> import numpy as np
>>> scale = taxes.social_security_contribution
>>> print(scale.calc(np.array([3000, 10000])).round(2).tolist())
[60.0, 360.0]
>>> print(scale.rates[1])
0.06
```

For the full history, read `values_list` on the original parameter. It lists effective dates newest first. The template's `expected` placeholder for 2016 sets no value, so the 2015 rate still applies in 2017.

```pycon
>>> for entry in rate.values_list:
...     print(entry.instant_str, entry.value)
2015-01-01 0.15
2014-01-01 0.14
2013-01-01 0.13
2012-01-01 0.16
```

If you have a dotted path, pass it to `get_parameter` with the original tree. Call the returned parameter with the date you want.

```pycon
>>> from policyengine_core.parameters.operations import get_parameter
>>> by_path = get_parameter(parameters, "taxes.income_tax_rate")
>>> print(by_path(day))
0.15
```

Before the first effective date, calling the parameter returns `None`. A node for that date omits the parameter, so reading it as an attribute raises `ParameterNotFoundError`, just like an unknown name.

```pycon
>>> from policyengine_core.errors import ParameterNotFoundError
>>> early = "2011-12-31"
>>> print(rate(early))
None
>>> try:
...     print(parameters.taxes(early).income_tax_rate)
... except ParameterNotFoundError:
...     print("No rate on this date")
No rate on this date
```

A missing key raises `KeyError`. A dotted path that cannot be found raises `ValueError`.

```pycon
>>> try:
...     print(taxes["unknown"])
... except KeyError:
...     print("Unknown key")
Unknown key
>>> try:
...     get_parameter(parameters, "taxes.unknown")
... except ValueError:
...     print("Unknown path")
Unknown path
```

'''
GUIDE = Path(__file__).resolve().parents[2] / "docs/usage/parameters.md"


def _run(text):
    test = doctest.DocTestParser().get_doctest(
        text.replace("```pycon", "").replace("```", ""), {}, "section", "guide", 0
    )
    return doctest.DocTestRunner(verbose=False).run(test)


@pytest.fixture(scope="module")
def parameters():
    return CountryTaxBenefitSystem().parameters


def test_section_runs():
    result = _run(SECTION)
    assert (result.failed, result.attempted > 20) == (0, True)


def test_section_runs_with_the_public_names():
    if not hasattr(policyengine_core, "get_parameter"):
        pytest.skip("this commit has no public get_parameter")
    text = SECTION.replace(
        "from policyengine_core.parameters.operations import get_parameter",
        "from policyengine_core import get_parameter",
    ).replace(
        "from policyengine_core.errors import ParameterNotFoundError",
        "from policyengine_core import ParameterNotFoundError",
    )
    assert text.count("from policyengine_core import") == 2
    assert _run(text).failed == 0


@pytest.mark.parametrize(
    ("right", "wrong"),
    [
        ("0.16\n```", "0.17\n```"),
        ("[60.0, 360.0]", "[60.0, 361.0]"),
        ("Unknown path\n```", "No path\n```"),
        ("2015-01-01 0.15", "2016-01-01 0.15"),
    ],
)
def test_a_wrong_printed_value_is_caught(right, wrong):
    assert SECTION.count(right) >= 1
    assert _run(SECTION.replace(right, wrong, 1)).failed >= 1


def test_the_guide_holds_the_section_and_its_fences_close():
    page = GUIDE.read_text(encoding="utf-8")
    if "## Reading parameter values" not in page:
        pytest.skip("the guide of this commit has no such section")
    assert SECTION.strip() in page
    assert page.count("```") % 2 == 0


@pytest.mark.parametrize(
    ("day", "value"),
    [
        ("2011-12-31", None),
        ("2012-01-01", 0.16),
        ("2012-12-31", 0.16),
        ("2013-01-01", 0.13),
        ("2014-12-31", 0.14),
        ("2015-01-01", 0.15),
        ("2016-01-01", 0.15),
        ("2030-01-01", 0.15),
    ],
)
def test_the_value_is_the_last_one_set_on_or_before_the_day(parameters, day, value):
    assert parameters.taxes.income_tax_rate(day) == value


@pytest.mark.parametrize(
    "day",
    ["2017-01-01", "2017-01", 2017, datetime.date(2017, 1, 1), period("2017-01")],
)
def test_other_ways_to_write_the_day(parameters, day):
    assert parameters.taxes(day).income_tax_rate == 0.15
    assert parameters.taxes.income_tax_rate(day) == 0.15


def test_the_contribution_is_marginal(parameters):
    scale = parameters.taxes("2017-01-01").social_security_contribution
    # 2% to 6,000, 6% to 12,400, 12% above.
    incomes = np.array([0, 6000, 12400, 20000])
    expected = [0, 120, 120 + 384, 120 + 384 + 912]
    np.testing.assert_allclose(scale.calc(incomes), expected)
    assert list(scale.thresholds) == [0, 6000, 12400]


def test_a_node_leaves_out_a_parameter_with_no_value(parameters):
    early = parameters.taxes("2011-12-31")
    assert "income_tax_rate" not in list(early)
    assert "housing_tax" in list(early)
    for name in ("income_tax_rate", "unknown"):
        with pytest.raises(ParameterNotFoundError):
            getattr(early, name)
        with pytest.raises(KeyError):
            early[name]


def test_a_path_that_cannot_be_found(parameters):
    for path in ("taxes.unknown", "unknown", "taxes.income_tax_rate.more"):
        with pytest.raises(ValueError, match="Could not find the parameter"):
            get_parameter(parameters, path)


def test_two_people_and_a_reform_get_the_rate_that_the_guide_reads():
    class raise_rate(Reform):
        def apply(self):
            self.parameters.taxes.income_tax_rate.update(period="2017", value=0.3)

    situation = {
        "persons": {"Ann": {"salary": {"2017-01": 1000, "2018-01": 1000}}, "Bob": {}},
        "households": {"home": {"parents": ["Ann", "Bob"]}},
    }
    baseline = CountryTaxBenefitSystem()
    for system, rates in ((baseline, (0.15, 0.15)), (raise_rate(baseline), (0.3, 0.15))):
        simulation = SimulationBuilder().build_from_entities(system, situation)
        for month, rate in zip(("2017-01", "2018-01"), rates, strict=True):
            assert system.parameters.taxes(month).income_tax_rate == rate
            np.testing.assert_allclose(
                simulation.calculate("income_tax", month), [1000 * rate, 0]
            )
