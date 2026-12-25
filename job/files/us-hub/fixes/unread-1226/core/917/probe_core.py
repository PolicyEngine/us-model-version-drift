"""Cases worked out by hand for propagate_metadata_exclude and the metadata check."""

import pytest

from policyengine_core import parameters
from policyengine_core.errors import ParameterParsingError
from policyengine_core.parameters import ParameterNode
from policyengine_core.taxbenefitsystems import TaxBenefitSystem

check = getattr(parameters, "validate_parameter_metadata", None)
needs = pytest.mark.skipif(check is None, reason="master has no such function")
FLAG = "propagate_metadata_to_children"
LIST = "propagate_metadata_exclude"
INDEX = {"values": {"2024-01-01": 100, "2025-01-01": 110}}
WAGES = {"values": {"2024-01-01": 100, "2025-01-01": 120}}


def built(data):
    """The tree after the steps a tax-benefit system runs on its parameters."""
    root = ParameterNode("", data={"index": INDEX, "wages": WAGES, **data})
    root.add_child("baseline", root.clone())
    parameters.homogenize_parameter_structures(root, {})
    parameters.propagate_parameter_metadata(root)
    parameters.interpolate_parameters(root)
    parameters.uprate_parameters(root)
    parameters.propagate_parameter_metadata(root)
    return root


def limit(metadata, group=None):
    return {
        "limit": {
            "metadata": {
                "unit": "currency-USD",
                "period": "year",
                "uprating": "index",
                **metadata,
            },
            "group": {
                **({"metadata": group} if group else {}),
                "amount": {"values": {"2024-01-01": 2500}},
            },
        }
    }


def amount(root, date="2025-01-01"):
    return parameters.get_parameter(root, "limit.group.amount")(date)


def test_without_the_list_nothing_changes():
    root = built(limit({FLAG: True, "label": "Limit"}))
    leaf = parameters.get_parameter(root, "limit.group.amount")
    assert leaf.metadata == {
        "unit": "currency-USD",
        "period": "year",
        "uprating": "index",
        FLAG: True,
    }
    assert amount(root) == pytest.approx(2750)


@needs
def test_with_the_list_the_amount_stays():
    root = built(limit({FLAG: True, LIST: ["uprating"]}))
    leaf = parameters.get_parameter(root, "limit.group.amount")
    assert leaf.metadata == {"unit": "currency-USD", "period": "year", FLAG: True}
    assert amount(root) == 2500
    copied = parameters.get_parameter(root, "baseline.limit.group.amount")
    assert copied("2025-01-01") == 2500
    assert check(root) is None


@needs
def test_two_containers_only_one_has_the_list():
    data = limit({FLAG: True, LIST: ["uprating"]})
    data["other"] = {
        "metadata": {"uprating": "index", FLAG: True},
        "amount": {"values": {"2024-01-01": 1000}},
    }
    root = built(data)
    assert amount(root) == 2500
    assert root.other.amount("2025-01-01") == pytest.approx(1100)


@needs
def test_breakdown_children_get_the_fields_but_no_index():
    root = built(
        {
            "limit": {
                "metadata": {
                    "breakdown": [["A", "B"]],
                    "unit": "currency-USD",
                    "uprating": "index",
                    FLAG: True,
                    LIST: ["uprating"],
                },
                "A": {"values": {"2024-01-01": 10}},
            }
        }
    )
    children = root.limit.children
    assert children["A"]("2025-01-01") == 10
    assert children["B"]("2025-01-01") == 0
    assert children["B"].metadata["unit"] == "currency-USD"
    assert "uprating" not in children["B"].metadata


def scale(metadata):
    return built(
        {
            "scale": {
                "metadata": {"uprating": "index", FLAG: True, **metadata},
                "brackets": [
                    {
                        "threshold": {"values": {"2024-01-01": 1000}},
                        "amount": {"values": {"2024-01-01": 2500}},
                    }
                ],
            }
        }
    ).scale.brackets[0]


def test_a_scale_without_the_list_raises_both():
    bracket = scale({})
    assert bracket.amount("2025-01-01") == pytest.approx(2750)
    assert bracket.threshold("2025-01-01") == pytest.approx(1100)


@needs
def test_a_scale_with_the_list_keeps_its_threshold():
    assert scale({LIST: ["uprating"]}).threshold("2025-01-01") == 1000


@needs
def test_a_scale_with_the_list_keeps_its_amount():
    """What the docs say about a container: no index for its children."""
    assert scale({LIST: ["uprating"]}).amount("2025-01-01") == 2500


@needs
@pytest.mark.parametrize("flag", [None, False])
def test_an_inner_container_passes_its_own_index(flag):
    """Record: 3,000 through wages, although only the outer container has the flag."""
    group = {"uprating": "wages"}
    if flag is not None:
        group[FLAG] = flag
    root = built(limit({FLAG: True, LIST: ["uprating"]}, group))
    assert amount(root) == pytest.approx(3000)


def test_an_inner_container_does_so_already_when_the_outer_has_no_index():
    data = limit({FLAG: True}, {"uprating": "wages", FLAG: False})
    del data["limit"]["metadata"]["uprating"]
    assert amount(built(data)) == pytest.approx(3000)


@needs
def test_the_flag_itself_can_be_on_the_list():
    root = built(limit({FLAG: True, LIST: ["uprating", FLAG]}, {"uprating": "wages"}))
    assert amount(root) == 2500


@needs
def test_a_childs_own_index_stays():
    data = limit({FLAG: True, LIST: ["uprating"]})
    data["limit"]["group"]["amount"]["metadata"] = {"uprating": "wages"}
    assert amount(built(data)) == pytest.approx(3000)


@needs
def test_the_check_passes_on_a_built_system():
    from policyengine_core.country_template import CountryTaxBenefitSystem

    system = CountryTaxBenefitSystem()
    assert isinstance(system, TaxBenefitSystem)
    assert check(system.parameters) is None


@needs
def test_the_check_names_the_container_and_the_leaf():
    root = built(limit({}))
    with pytest.raises(ParameterParsingError) as error:
        check(root)
    message = str(error.value)
    print(message)
    assert "limit" in message
    assert "unit on limit.group.amount" in message
    assert "period on limit.group.amount" in message
    assert "uprating" not in message


@needs
def test_a_list_changed_in_python_after_loading():
    """Record: a plain word is read letter by letter, so the index is passed on."""
    root = ParameterNode("", data={"index": INDEX, **limit({FLAG: True})})
    root.limit.metadata[LIST] = "uprating"
    parameters.propagate_parameter_metadata(root)
    leaf = parameters.get_parameter(root, "limit.group.amount")
    assert leaf.metadata["uprating"] == "index"
