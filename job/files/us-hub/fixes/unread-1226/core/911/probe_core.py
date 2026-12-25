"""Cases worked out by hand for extend_parameter_values."""

import copy

import pytest

from policyengine_core import parameters
from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.periods import instant

extend = getattr(parameters, "extend_parameter_values", None)
needs = pytest.mark.skipif(extend is None, reason="master has no such function")


def reference(parameter, last_projected_year, end_year, month=1, day=1):
    """The loop policyengine-us runs today, without its two extra options."""
    date = f"-{month:02d}-{day:02d}"
    rate = parameter(f"{last_projected_year}{date}") / parameter(
        f"{last_projected_year - 1}{date}"
    )
    for year in range(last_projected_year + 1, end_year + 1):
        value = parameter(f"{year - 1}{date}") * rate
        parameter.update(period=f"year:{year}{date}:1", value=value)
    parameter.update(
        start=instant(f"{end_year}{date}"), value=parameter(f"{end_year}{date}")
    )


def history(parameter):
    return [(v.instant_str, v.value) for v in parameter.values_list]


@needs
@pytest.mark.parametrize(
    ("data", "last", "end", "month", "day"),
    [
        ({"2033-10-01": 100, "2034-10-01": 110}, 2034, 2100, 10, 1),
        ({"2035-02-01": 317.4, "2036-02-01": 324.7}, 2036, 2100, 2, 1),
        ({"2033-01-01": 80, "2034-01-01": 60, "2035-06-01": 70}, 2034, 2040, 1, 1),
        ({"2033-01-01": 80, "2034-01-01": 60, "2039-01-01": 7}, 2034, 2036, 1, 1),
    ],
)
def test_same_values_as_the_us_loop(data, last, end, month, day):
    ours, theirs = Parameter("index", dict(data)), Parameter("index", dict(data))
    extend(ours, last, end, month, day)
    reference(theirs, last, end, month, day)
    assert history(ours) == history(theirs)


@needs
def test_only_the_extended_index_changes_and_the_tree_reads_it():
    root = ParameterNode(
        "",
        data={
            "a": {"values": {"2033-01-01": 100, "2034-01-01": 110}},
            "b": {"values": {"2033-01-01": 200, "2034-01-01": 210}},
        },
    )
    assert root("2035-01-01").a == 110  # fills the tree's cache
    extend(root.a, 2034, 2036)
    assert root("2035-01-01").a == pytest.approx(121)
    assert root("2035-01-01").b == 210
    assert history(root.b) == [("2034-01-01", 210), ("2033-01-01", 200)]


@needs
def test_a_clone_keeps_its_own_history():
    index = Parameter("index", {"2033-01-01": 100, "2034-01-01": 110})
    other = index.clone()
    extend(index, 2034, 2036)
    assert history(other) == [("2034-01-01", 110), ("2033-01-01", 100)]


def tree():
    return ParameterNode(
        "",
        data={
            "index": {"values": {"2033-01-01": 100, "2034-01-01": 110}},
            "benefit": {
                "metadata": {"uprating": "index"},
                "values": {"2033-01-01": 1000},
            },
        },
    )


@needs
def test_extending_before_uprating_reaches_the_benefit():
    root = tree()
    extend(root.index, 2034, 2036)
    parameters.uprate_parameters(root)
    assert root.benefit("2034-01-01") == pytest.approx(1100)
    assert root.benefit("2036-01-01") == pytest.approx(1331)


@needs
def test_extending_after_uprating_leaves_the_benefit_flat():
    """Record: the docs don't say that the extension must come first."""
    root = tree()
    parameters.uprate_parameters(root)
    extend(root.index, 2034, 2036)
    assert root.index("2036-01-01") == pytest.approx(133.1)
    assert root.benefit("2036-01-01") == pytest.approx(1100)


@needs
def test_a_published_later_value_is_replaced():
    """Record: a real 2035 value of 150 is lost when 2034 is named as the last."""
    index = Parameter("index", {"2033-01-01": 100, "2034-01-01": 110, "2035-01-01": 150})
    extend(index, 2034, 2036)
    assert index("2035-01-01") == pytest.approx(121)
    assert index("2036-01-01") == pytest.approx(133.1)


@needs
def test_a_year_past_the_data_gives_no_growth():
    """Record: no error when the named year has no value of its own."""
    index = Parameter("index", {"2033-01-01": 100, "2034-01-01": 110})
    extend(index, 2036, 2040)
    assert index("2040-01-01") == 110


@needs
@pytest.mark.parametrize(
    "data",
    [
        {"2034-01-01": 110},
        {"2033-01-01": 100, "2034-01-01": None},
    ],
)
def test_a_missing_value_gives_a_named_error(data):
    """Wanted: an error that names the parameter, as for a zero."""
    index = Parameter("gov.index", data)
    before = copy.copy(index.values_list)
    with pytest.raises(ValueError, match=r"gov\.index"):
        extend(index, 2034, 2036)
    assert index.values_list == before


@needs
def test_a_missing_value_error_today():
    index = Parameter("gov.index", {"2034-01-01": 110})
    with pytest.raises(TypeError) as error:
        extend(index, 2034, 2036)
    print("MESSAGE", error.value)
    assert "gov.index" not in str(error.value)


@needs
def test_a_bracket_amount_can_be_extended():
    root = ParameterNode(
        "",
        data={
            "scale": {
                "brackets": [
                    {
                        "threshold": {"2033-01-01": 0},
                        "amount": {"2033-01-01": 10, "2034-01-01": 20},
                    }
                ]
            }
        },
    )
    assert root("2035-01-01").scale.calc(1)[()] == 20
    extend(root.scale.brackets[0].amount, 2034, 2035)
    assert root("2035-01-01").scale.calc(1)[()] == 40
