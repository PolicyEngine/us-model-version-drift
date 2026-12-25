"""Cases for a second tax-benefit system that reuses parsed parameter files."""

import copy
import gc
import pickle
import shutil
import threading
import time
import tracemalloc

import numpy as np
import pytest

from policyengine_core.country_template import CountryTaxBenefitSystem, Simulation
from policyengine_core.errors import ParameterParsingError
from policyengine_core.parameters import (
    Parameter,
    ParameterNode,
    ParameterScale,
    config,
    helpers,
    load_parameter_file,
)
from policyengine_core.reforms import Reform

MONTH = "2017-01"
SITUATION = {
    "persons": {"ann": {"salary": {MONTH: 3000}}, "bob": {}},
    "households": {
        "one": {"parents": ["ann"], "accommodation_size": {MONTH: 100}},
        "two": {"parents": ["bob"]},
    },
}


@pytest.fixture
def template_copy(tmp_path, monkeypatch):
    root = shutil.copytree(CountryTaxBenefitSystem.parameters_dir, tmp_path / "params")
    monkeypatch.setattr(CountryTaxBenefitSystem, "parameters_dir", root)
    return root


def _results(system):
    simulation = Simulation(tax_benefit_system=system, situation=SITUATION)
    return {
        name: simulation.calculate(name, period).tolist()
        for name, period in (
            ("basic_income", MONTH),
            ("income_tax", MONTH),
            ("social_security_contribution", MONTH),
            ("housing_tax", 2017),
            ("birth", "ETERNITY"),
        )
    }


def test_month_year_and_eternal_values_agree_in_three_systems(template_copy):
    first, second, third = (_results(CountryTaxBenefitSystem()) for _ in range(3))
    assert first == second == third
    # 600 for each adult; 15% of 3,000; 2% of 3,000; 100 m2 at 10, and 200 at least.
    assert first["basic_income"] == [600, 600]
    np.testing.assert_allclose(first["income_tax"], [450, 0], rtol=1e-6)
    np.testing.assert_allclose(
        first["social_security_contribution"], [60, 0], rtol=1e-6
    )
    assert first["housing_tax"] == [1000, 200]


def test_a_change_in_one_system_stays_there(template_copy):
    first = CountryTaxBenefitSystem()
    first.parameters.taxes.income_tax_rate.update(start="2017-01-01", value=0.5)
    scale = first.parameters.taxes.social_security_contribution
    scale.brackets[0].rate.update(start="2017-01-01", value=0.1)
    second = CountryTaxBenefitSystem()
    assert _results(first)["income_tax"] == [1500, 0]
    np.testing.assert_allclose(_results(second)["income_tax"], [450, 0], rtol=1e-6)
    np.testing.assert_allclose(
        _results(second)["social_security_contribution"], [60, 0], rtol=1e-6
    )


def test_a_reform_builds_on_unchanged_values(template_copy):
    class double(Reform):
        def apply(self):
            self.modify_parameters(self.change)

        @staticmethod
        def change(parameters):
            parameters.benefits.basic_income.update(start="2017-01-01", value=1200)
            return parameters

    baseline = CountryTaxBenefitSystem()
    reformed = double(baseline)
    assert _results(reformed)["basic_income"] == [1200, 1200]
    assert _results(baseline)["basic_income"] == [600, 600]
    assert _results(CountryTaxBenefitSystem())["basic_income"] == [600, 600]


def test_same_relative_path_in_two_folders(tmp_path, monkeypatch):
    for folder, value in (("a", 1), ("b", 2)):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "amount.yaml").write_text(
            f"values: {{2020-01-01: {value}}}\n"
        )
    seen = []
    for folder in ("a", "b", "a"):
        monkeypatch.chdir(tmp_path / folder)
        seen.append(load_parameter_file("amount.yaml", "amount")("2020-01-01"))
    assert seen == [1, 2, 1]


def test_symlink_moved_to_another_folder(tmp_path):
    for folder, value in (("a", 1), ("b", 2)):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "amount.yaml").write_text(
            f"values: {{2020-01-01: {value}}}\n"
        )
    link = tmp_path / "now"
    seen = []
    for folder in ("a", "b"):
        if link.is_symlink():
            link.unlink()
        link.symlink_to(tmp_path / folder, target_is_directory=True)
        seen.append(load_parameter_file(str(link / "amount.yaml"), "x")("2020-01-01"))
    assert seen == [1, 2]


@pytest.mark.parametrize(
    "content",
    [
        b"description: One\r\ndocumentation: |\r\n  a\r\n  b\r\nvalues:\r\n  2020-01-01: 1\r\n",
        b"description: One\rvalues:\r  2020-01-01: 1\r",
        b"\xef\xbb\xbfdescription: One\nvalues:\n  2020-01-01: 1\n",
        "description: Pension attribu\u00e9e \u2014 \u062a\u0642\nvalues: {2020-01-01: .inf}\n".encode(),
        b"base: &b {values: {2020-01-01: [1, 2]}}\nsame: *b\n",
        b"",
    ],
)
def test_same_data_as_reading_the_open_file(tmp_path, content):
    path = tmp_path / "amount.yaml"
    path.write_bytes(content)
    with path.open(encoding="utf-8") as stream:
        expected = config.yaml.load(stream, Loader=config.Loader)
    for _ in range(2):
        assert helpers._load_yaml_file(str(path)) == expected


def test_shared_anchor_is_shared_within_one_load_only(tmp_path):
    path = tmp_path / "amount.yaml"
    path.write_text("base: &b {values: {2020-01-01: [1, 2]}}\nsame: *b\n")
    one, two = helpers._load_yaml_file(str(path)), helpers._load_yaml_file(str(path))
    assert one["base"] is one["same"]
    assert one["base"] is not two["base"]


def test_text_that_is_not_utf8_is_reported_each_time(tmp_path):
    path = tmp_path / "amount.yaml"
    path.write_bytes(b"description: caf\xe9\nvalues: {2020-01-01: 1}\n")
    for _ in range(2):
        with pytest.raises(ParameterParsingError, match="Invalid parameter file"):
            load_parameter_file(str(path), "amount")


def test_valid_then_invalid_then_valid(tmp_path):
    path = tmp_path / "amount.yaml"
    path.write_text("values: {2020-01-01: 1}\n")
    assert load_parameter_file(str(path), "x")("2020-01-01") == 1
    path.write_text("values: [")
    for _ in range(2):
        with pytest.raises(ParameterParsingError):
            load_parameter_file(str(path), "x")
    path.write_text("values: {2020-01-01: 3}\n")
    assert load_parameter_file(str(path), "x")("2020-01-01") == 3


def test_missing_file_after_a_load(tmp_path):
    path = tmp_path / "amount.yaml"
    path.write_text("values: {2020-01-01: 1}\n")
    load_parameter_file(str(path), "x")
    path.unlink()
    with pytest.raises(ValueError, match="does not exist"):
        load_parameter_file(str(path), "x")


def _tree(root, files=1500):
    """Files like a country's: about 1 to 2 KB, a few values, some references."""
    for number in range(files):
        folder = root / f"part{number // 50}"
        folder.mkdir(parents=True, exist_ok=True)
        if number % 10 == 9:
            names = "\n".join(f"    - PLACE_{number}_{i}_COUNTY" for i in range(100))
            body = f"values:\n  2020-01-01:\n{names}\n"
        elif number % 10 == 8:
            rows = "".join(
                f"  - threshold:\n      values:\n        2020-01-01: {i}00\n"
                f"        2024-01-01: {i}50\n    rate:\n      values:\n"
                f"        2020-01-01: 0.0{i}\n"
                for i in range(1, 6)
            )
            body = f"brackets:\n{rows}"
        else:
            body = "values:\n" + "".join(
                f"  {year}-01-01: {number}.{year}\n" for year in range(2018, 2026)
            )
        references = "".join(
            f"    - title: Rule {number}, section {i} of the code of places\n"
            f"      href: https://law.gov.example/rule/{number}/section/{i}#page={i}\n"
            for i in range(4)
        )
        (folder / f"item{number}.yaml").write_text(
            f"description: The place pays this amount number {number} to people.\n"
            f"{body}metadata:\n  unit: currency-USD\n  period: year\n"
            f"  label: Amount {number}\n  reference:\n{references}"
        )


def _values(tree):
    found = {}
    for node in tree.get_descendants():
        if isinstance(node, Parameter):
            found[node.name] = [(v.instant_str, v.value) for v in node.values_list]
        elif isinstance(node, ParameterScale):
            found[node.name] = len(node.brackets)
    return found


def test_time_and_memory_of_a_large_tree(tmp_path, capsys):
    roots = []
    for number in range(3):
        root = tmp_path / f"tree{number}"
        _tree(root)
        roots.append(root)
    size = sum(path.stat().st_size for path in roots[0].rglob("*.yaml"))
    first, again = [], []
    for root in roots:
        for times in (first, again):
            gc.collect()
            start = time.perf_counter()
            tree = ParameterNode("", directory_path=str(root))
            times.append(time.perf_counter() - start)
    measured = tmp_path / "measured"
    _tree(measured)
    del tree
    gc.collect()
    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    tree = ParameterNode("", directory_path=str(measured))
    gc.collect()
    with_tree = tracemalloc.get_traced_memory()[0] - before
    values = _values(tree)
    del tree
    gc.collect()
    kept = tracemalloc.get_traced_memory()[0] - before
    tracemalloc.stop()
    assert _values(ParameterNode("", directory_path=str(measured))) == values

    paths = [str(path) for path in measured.rglob("*.yaml")]
    data = [helpers._load_yaml_file(path) for path in paths]
    start = time.perf_counter()
    for item in data:
        copy.deepcopy(item)
    copied = time.perf_counter() - start
    packed = [pickle.dumps(item, -1) for item in data]
    start = time.perf_counter()
    for item in packed:
        pickle.loads(item)
    unpacked = time.perf_counter() - start
    with capsys.disabled():
        print(
            f"\nMEASURED files {len(paths)} bytes {size}"
            f"\nMEASURED first load s {min(first):.3f} second load s {min(again):.3f}"
            f"\nMEASURED tree MB {with_tree / 1e6:.1f} kept after the tree is gone MB {kept / 1e6:.1f}"
            f" = {kept / size:.1f} times the files"
            f"\nMEASURED deepcopy s {copied:.3f} pickle.loads s {unpacked:.3f}"
            f" pickled MB {sum(map(len, packed)) / 1e6:.1f}"
        )


def test_kept_memory_after_a_file_is_deleted(tmp_path):
    """Files loaded once from a temporary folder: is their data let go?"""
    known = getattr(helpers, "_parameter_file_data", {})
    before = len(known)
    for number in range(20):
        path = tmp_path / f"once{number}.yaml"
        path.write_text(f"values: {{2020-01-01: {number}}}\n")
        load_parameter_file(str(path), "x")
        path.unlink()
    assert len(known) - before == 0


def test_a_yaml_tag_that_loads_another_file(tmp_path):
    """Last: with a lock that isn't re-entrant this never returns."""
    (tmp_path / "part.yaml").write_text("{2020-01-01: 7}\n")
    whole = tmp_path / "whole.yaml"
    whole.write_text("values: !part part.yaml\n")

    class Loader(config.Loader):
        pass

    def part(loader, node):
        return helpers._load_yaml_file(str(tmp_path / node.value))

    config.yaml.add_constructor("!part", part, Loader=Loader)
    original, config.Loader = config.Loader, Loader
    found = []
    try:
        thread = threading.Thread(
            target=lambda: found.append(load_parameter_file(str(whole), "x")),
            daemon=True,
        )
        thread.start()
        thread.join(20)
    finally:
        config.Loader = original
        if hasattr(helpers, "_reset_parameter_file_lock"):
            helpers._reset_parameter_file_lock()
    assert found, "still waiting after 20 seconds"
    assert found[0]("2020-01-01") == 7
