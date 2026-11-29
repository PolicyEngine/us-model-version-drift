"""Invariants of the pure rules.

- Classification partitions the stored columns: every distinct column lands in
  exactly one class.
- A name the release defines takes its class from the definition, whatever
  its spelling. An undefined name is a missing variable when it follows the
  model's convention and a raw field when it does not. The names are built
  to be inside or outside the convention, so the test does not lean on the
  rule's own pattern.
- A comparison's difference and ratio follow from its two values, and
  swapping the sides flips the sign of the difference.
- Aligning stored values by id puts each value on the row with its id, and
  refuses ids that are not integers and repeated or unmatched ids. The join
  of the WIC draw also refuses a stored table in another order than the
  simulation's, or a check column whose stored value differs from the
  simulation's, and counts the people for each column. Its refusals, those
  of an invalid draw in either WIC part, and any other error in the join
  quote no stored value.
- The comparison refuses runs that are incomplete or not alike.
- Measured results are stale exactly when there is no record or a
  measurement code file's hash differs from the one in the record.
- Recording accepts committed results only when they are exactly the run's
  artifacts, byte for byte, at any depth of each result folder; afterwards any
  change to a committed file, or a file added or removed, shows against the
  record. Only a kind's "outside" folder, such as the earlier scoring runs, is
  left out, and a file anywhere else is not. A symbolic link, dangling or not,
  is refused.
- Result files count as one run's only when each names that run and
  repository and all carry the same code hashes.
"""

import json
import math
import string
import subprocess
import sys
import tempfile
import types
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import compare  # noqa: E402
import measure  # noqa: E402
import provenance  # noqa: E402
from rules import (  # noqa: E402
    CLASSES,
    RUN_KEYS,
    classify_column,
    classify_columns,
    compare_values,
    file_hashes,
    relative_difference,
    run_identity,
    stamped_by_one_run,
)

names = st.text(alphabet="abcXYZ_019", min_size=1, max_size=6)
# Names built to follow the model's convention: a lower-case letter, then
# lower-case letters, digits or underscores.
model_style = st.builds(
    lambda first, rest: first + rest,
    st.sampled_from(string.ascii_lowercase),
    st.text(alphabet=string.ascii_lowercase + string.digits + "_", max_size=8),
)
# Names built to break it: an upper-case letter somewhere, or a first
# character that is not a lower-case letter.
with_upper = st.builds(
    lambda head, upper, tail: head + upper + tail,
    st.text(alphabet=string.ascii_lowercase + string.digits + "_", max_size=4),
    st.sampled_from(string.ascii_uppercase),
    st.text(alphabet=string.ascii_letters + string.digits + "_", max_size=4),
)
bad_start = st.builds(
    lambda first, rest: first + rest,
    st.sampled_from(string.digits + "_"),
    st.text(alphabet=string.ascii_lowercase + string.digits + "_", max_size=6),
)
raw_style = with_upper | bad_start
finite = st.floats(allow_nan=False, allow_infinity=False, min_value=-1e15, max_value=1e15)


@given(st.lists(names, max_size=30), st.dictionaries(names, st.booleans(), max_size=30))
def test_classification_partitions_the_columns(columns, variables):
    result = classify_columns(columns, variables)
    assert set(result) == set(CLASSES)
    flat = [c for cols in result.values() for c in cols]
    assert sorted(flat) == sorted(set(columns))
    assert len(flat) == len(set(flat))


@given(model_style | raw_style, st.booleans(), st.dictionaries(names, st.booleans(), max_size=10))
def test_a_defined_name_takes_its_class_from_the_definition(column, computed, others):
    variables = {**others, column: computed}
    assert classify_column(column, variables) == ("computed_variable" if computed else "input_variable")


@given(model_style, st.dictionaries(raw_style, st.booleans(), max_size=10))
def test_an_undefined_model_style_name_is_a_missing_variable(column, variables):
    assert classify_column(column, variables) == "not_a_variable"


@given(raw_style, st.dictionaries(model_style, st.booleans(), max_size=10))
def test_an_undefined_name_outside_the_convention_is_a_raw_field(column, variables):
    assert classify_column(column, variables) == "raw_field"


def test_known_examples():
    variables = {"employment_income": False, "income_tax": True, "CA_credit": False}
    assert classify_column("A_AGE", variables) == "raw_field"
    assert classify_column("would_claim_wic", variables) == "not_a_variable"
    assert classify_column("income_tax", variables) == "computed_variable"
    assert classify_column("employment_income", variables) == "input_variable"
    assert classify_column("CA_credit", variables) == "input_variable"
    assert classify_column("_private", variables) == "raw_field"
    assert classify_column("2nd_job", variables) == "raw_field"


@given(finite, finite)
def test_comparison_is_consistent(baseline, tested):
    row = compare_values(baseline, tested)
    assert row["difference"] == tested - baseline
    swapped = compare_values(tested, baseline)
    assert swapped["difference"] == -row["difference"]
    ratio = row["relative_difference"]
    if baseline == 0:
        assert ratio is None
    else:
        assert ratio == (tested - baseline) / abs(baseline)
        assert (ratio > 0) == (tested > baseline) or ratio == 0


def test_undefined_ratios():
    assert relative_difference(0.0, 5.0) is None
    assert relative_difference(math.nan, 5.0) is None
    assert relative_difference(1.0, math.inf) is None
    assert compare_values(None, 3.0)["difference"] is None


def environment(label):
    return {
        "label": label,
        "packages": {"policyengine-us": label, "policyengine-core": "c", "spm-calculator": "s"},
        "dataset": {"file": "f.h5", "revision": "r", "sha256": "ab" * 32},
    }


def contract(unknown):
    return {
        "stored_columns": 4,
        "counts": {"input_variable": 1, "computed_variable": 0, "not_a_variable": len(unknown), "raw_field": 1},
        "not_a_variable": unknown,
        "computed_variable": [],
        "required_source_inputs_missing": None,
        "rejected_inputs_stored": None,
    }


def panel_row(value, **changes):
    row = {"period": 2024, "id": "x_total", "variable": "x", "kind": "sum", "unit": "usd", "value": value, "error": None}
    return {**row, **changes}


def write_run(directory, label, value, unknown, rows=None):
    directory.mkdir()
    (directory / "environment.json").write_text(json.dumps(environment(label)))
    (directory / "contract.json").write_text(json.dumps(contract(unknown)))
    (directory / "panel-2024.json").write_text(json.dumps({"rows": [panel_row(value)] if rows is None else rows}))
    (directory / "wic-loaded.json").write_text(
        json.dumps({"wic_as_loaded": value, "take_up_share_as_loaded": 1.0, "would_claim_wic_is_a_variable": False})
    )
    (directory / "wic-stored.json").write_text(
        json.dumps({"wic_with_stored_draw": value / 2, "take_up_share_with_stored_draw": 0.04})
    )


def run_compare(a, b, out):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "compare.py"), str(a), str(b), "--out", str(out)],
        capture_output=True,
        text=True,
    )


def test_compare_end_to_end(tmp_path):
    write_run(tmp_path / "a", "1.0", 100.0, ["old_name"])
    write_run(tmp_path / "b", "2.0", 110.0, ["old_name", "removed_column"])
    out = tmp_path / "out"
    done = run_compare(tmp_path / "a", tmp_path / "b", out)
    assert done.returncode == 0, done.stderr
    result = json.loads((out / "comparison.json").read_text())
    row = result["panel"][0]
    assert row["difference"] == pytest.approx(10.0)
    assert row["relative_difference"] == pytest.approx(0.10)
    assert row["unit"] == "usd"
    assert result["contract"]["not_a_variable_only_in_tested"] == ["removed_column"]
    assert result["contract"]["not_a_variable_in_both"] == ["old_name"]
    assert result["wic"]["tested"]["wic_with_stored_draw"] == pytest.approx(55.0)
    text = (out / "comparison.md").read_text()
    assert "removed_column" in text and "| dollars |" in text


INCOMPLETE = {
    "a row in error": [panel_row(None, error="boom")],
    "a row that is not finite": [panel_row(math.inf)],
    "a row only one run measured": [panel_row(110.0), panel_row(1.0, id="y_total")],
    "a row counted in another unit": [panel_row(110.0, unit="people")],
    "a row from another variable": [panel_row(110.0, variable="z")],
    "a row measured twice": [panel_row(110.0), panel_row(110.0)],
}


@pytest.mark.parametrize("case", sorted(INCOMPLETE))
def test_compare_refuses_runs_that_are_not_alike(tmp_path, case):
    write_run(tmp_path / "a", "1.0", 100.0, [])
    write_run(tmp_path / "b", "2.0", 110.0, [], rows=INCOMPLETE[case])
    assert compare.problems(tmp_path / "a", tmp_path / "b")
    done = run_compare(tmp_path / "a", tmp_path / "b", tmp_path / "out")
    assert done.returncode != 0
    assert not (tmp_path / "out" / "comparison.json").exists()


@pytest.mark.parametrize("missing", compare.RUN_FILES + ("panel-2024.json",))
def test_compare_refuses_a_run_with_a_missing_file(tmp_path, missing):
    write_run(tmp_path / "a", "1.0", 100.0, [])
    write_run(tmp_path / "b", "2.0", 110.0, [])
    (tmp_path / "b" / missing).unlink()
    assert run_compare(tmp_path / "a", tmp_path / "b", tmp_path / "out").returncode != 0


def test_complete_runs_have_no_problems(tmp_path):
    write_run(tmp_path / "a", "1.0", 100.0, [])
    write_run(tmp_path / "b", "2.0", 110.0, [])
    assert compare.problems(tmp_path / "a", tmp_path / "b") == []


# No deadline: the first call imports numpy.
@settings(deadline=None)
@given(st.lists(st.integers(min_value=0, max_value=10**12), min_size=1, max_size=40, unique=True), st.randoms())
def test_alignment_puts_each_value_on_the_row_with_its_id(ids, random):
    stored_ids = list(ids)
    random.shuffle(stored_ids)
    stored_values = [identifier % 7 for identifier in stored_ids]
    aligned = measure.align_by_id(ids, stored_ids, stored_values)
    assert [int(value) for value in aligned] == [identifier % 7 for identifier in ids]


def test_alignment_refuses_ambiguous_or_unmatched_ids():
    with pytest.raises(ValueError):
        measure.align_by_id([1, 2, 3], [1, 2, 2], [True, False, True])
    with pytest.raises(ValueError):
        measure.align_by_id([1, 1, 3], [1, 2, 3], [True, False, True])
    with pytest.raises(ValueError):
        measure.align_by_id([1, 2, 4], [1, 2, 3], [True, False, True])
    with pytest.raises(ValueError):
        measure.align_by_id([1, 2], [1, 2, 3], [True, False, True])
    with pytest.raises(ValueError):
        measure.align_by_id([1, 2, 3], [1, 2, 3], [True, False])


@given(st.lists(st.integers(min_value=0, max_value=50), min_size=1, max_size=30, unique=True), st.randoms())
def test_join_checks_follow_the_ids(ids, random):
    shuffled = list(ids)
    random.shuffle(shuffled)
    checks = measure.join_checks(ids, shuffled)
    assert checks["stored_ids_unique"] and checks["simulation_ids_unique"] and checks["same_id_sets"]
    assert checks["same_row_order"] == (shuffled == ids)
    assert measure.join_checks(ids, ids)["same_row_order"]


def test_join_checks_report_repeats_and_other_sets():
    assert measure.join_checks([1, 2, 3], [1, 2, 2]) == {
        "stored_ids_unique": False,
        "simulation_ids_unique": True,
        "same_id_sets": False,
        "same_row_order": False,
    }
    assert not measure.join_checks([1, 2, 4], [1, 2, 3])["same_id_sets"]
    assert not measure.join_checks([1, 2], [1, 2, 3])["same_id_sets"]


def test_a_missing_or_non_boolean_draw_is_refused():
    import numpy as np

    assert measure.boolean_draw(np.array([True, False, True])).tolist() == [True, False, True]
    assert measure.boolean_draw(np.array([1, 0])).tolist() == [True, False]
    for bad in (np.array([True, None, False], dtype=object), np.array([1.0, np.nan]), np.array([0, 2])):
        with pytest.raises(ValueError):
            measure.boolean_draw(bad)


def test_an_invalid_draw_is_reported_by_count_and_type_only():
    """The refusal reaches the workflow log, so it names how many values are
    invalid and their types, never a stored value."""
    import numpy as np

    secret = "malformed-cell-7f3a"
    with pytest.raises(ValueError) as refused:
        measure.boolean_draw(np.array([True, secret, False, secret, 2], dtype=object))
    message = str(refused.value)
    assert secret not in message and "7f3a" not in message
    assert message == "stored draw values that are neither true nor false: 3, of type int, str"


def people(ages, households):
    """Synthetic check columns, stored or simulated."""
    return {"age": list(ages), "person_household_id": list(households)}


def test_a_join_in_the_simulations_order_with_matching_checks_passes():
    ids = [0, 1, 2, 3]
    checks = measure.checked_join(ids, ids, people([30, 30, 5, 70], [0, 0, 0, 1]), people([30, 30, 5, 70], [0, 0, 0, 1]))
    assert checks["same_row_order"] is True
    assert checks["check_column_rows_that_differ"] == {"age": 0, "person_household_id": 0}


def test_reversed_ids_with_equal_ages_stop_the_join():
    """A stored table listing the same ids in another order is refused, even
    when every checked value would match after the join on id."""
    ids = [0, 1, 2]
    same = people([40, 40, 40], [7, 7, 7])
    assert measure.join_checks(ids, ids[::-1])["same_id_sets"]
    with pytest.raises(ValueError, match="another order"):
        measure.checked_join(ids, ids[::-1], same, same)


def test_a_swap_across_households_stops_the_join():
    """Positional ids in the same order, but two people of the same age from
    different households swapped: the household check catches it and counts
    the people for each column."""
    ids = [0, 1, 2]
    with pytest.raises(ValueError) as refused:
        measure.checked_join(ids, ids, people([40, 40, 9], [1, 2, 2]), people([40, 40, 9], [2, 1, 2]))
    assert str(refused.value) == "stored person_household_id differs from the simulation's for 2 people after the join"


def test_a_reordering_of_people_who_share_age_and_household_passes():
    """What the checks cannot see, as the README says: any reordering of
    people who share every checked value, such as a swap of two, a cycle of
    three, or two swaps at once. The ids keep the simulation's order, so only
    the check columns could see the move, and they hold the same values."""
    ids = list(range(7))
    ages = [40, 40, 40, 7, 30, 30, 30]
    households = [5, 5, 5, 5, 6, 6, 6]
    for order in (
        [1, 0, 2, 3, 4, 5, 6],  # a swap of two
        [1, 2, 0, 3, 4, 5, 6],  # a cycle of three
        [1, 0, 2, 3, 5, 4, 6],  # two swaps in two households
    ):
        moved = people([ages[i] for i in order], [households[i] for i in order])
        checks = measure.checked_join(ids, ids, people(ages, households), moved)
        assert checks["check_column_rows_that_differ"] == {"age": 0, "person_household_id": 0}


@settings(deadline=None)
@given(st.lists(st.integers(min_value=0, max_value=10**6), min_size=1, max_size=30, unique=True), st.randoms())
def test_the_join_passes_exactly_when_the_rows_come_in_the_simulations_order(ids, random):
    """Each stored row carries its own person's values, so every check would
    pass after a join on id: only the order decides."""
    shuffled = list(ids)
    random.shuffle(shuffled)
    stored = people([i % 90 for i in shuffled], [i // 3 for i in shuffled])
    simulated = people([i % 90 for i in ids], [i // 3 for i in ids])
    if shuffled == ids:
        checks = measure.checked_join(ids, shuffled, stored, simulated)
        assert checks["check_column_rows_that_differ"] == {"age": 0, "person_household_id": 0}
    else:
        with pytest.raises(ValueError, match="another order"):
            measure.checked_join(ids, shuffled, stored, simulated)


@settings(deadline=None)
@given(st.lists(st.integers(min_value=0, max_value=5), min_size=1, max_size=20), st.data())
def test_the_join_counts_each_check_columns_differences(households, data):
    ids = list(range(len(households)))
    ages = data.draw(st.lists(st.integers(0, 3), min_size=len(ids), max_size=len(ids)))
    other_ages = data.draw(st.lists(st.integers(0, 3), min_size=len(ids), max_size=len(ids)))
    other_households = data.draw(st.lists(st.integers(0, 5), min_size=len(ids), max_size=len(ids)))
    differ = {
        "age": sum(a != b for a, b in zip(ages, other_ages)),
        "person_household_id": sum(a != b for a, b in zip(households, other_households)),
    }
    stored, simulated = people(ages, households), people(other_ages, other_households)
    if any(differ.values()):
        with pytest.raises(ValueError) as refused:
            measure.checked_join(ids, ids, stored, simulated)
        for column, count in differ.items():
            assert (f"stored {column} differs from the simulation's for {count} people" in str(refused.value)) == (count > 0)
    else:
        assert measure.checked_join(ids, ids, stored, simulated)["check_column_rows_that_differ"] == differ


def test_ids_that_are_not_integers_are_refused_by_count_and_type():
    """A cast to int64 would truncate 0.4 to 0, and numpy's error for a
    malformed string quotes it: the join refuses both, counting the ids and
    naming their types, before any cast."""
    import numpy as np

    secret = "malformed-id-9c1e"
    for stored, refusal in (
        ([0.4, 1.4, 2.4], "stored ids that are not integers: 3, of type float"),
        (["0", "1", secret], "stored ids that are not integers: 3, of type str"),
        (np.array([0, 1, secret], dtype=object), "stored ids that are not integers: 1, of type str"),
        ([b"0", b"1", secret.encode()], "stored ids that are not integers: 3, of type bytes"),
        ([True, False, True], "stored ids that are not integers: 3, of type bool"),
        (np.array([0, None, 2.5], dtype=object), "stored ids that are not integers: 2, of type NoneType, float"),
    ):
        for refuse in (
            lambda: measure.join_checks([0, 1, 2], stored),
            lambda: measure.align_by_id([0, 1, 2], stored, [True, False, True]),
            lambda: measure.checked_join([0, 1, 2], stored, people([1, 2, 3], [0, 0, 1]), people([1, 2, 3], [0, 0, 1])),
        ):
            with pytest.raises(measure.Refusal) as refused:
                refuse()
            assert str(refused.value) == refusal
            assert secret not in str(refused.value) and "9c1e" not in str(refused.value)
    with pytest.raises(measure.Refusal, match="^the simulation's ids that are not integers: 2, of type float$"):
        measure.join_checks([0.5, 1.5], [0, 1])
    for ids in ([0.0, float("nan")], [0.0, float("inf")], np.array([0.0, 1.25])):
        with pytest.raises(measure.Refusal, match="^stored ids that are not integers: 1, of type (float|float64)$"):
            measure.integer_ids(ids, "stored")
    # Integer types pass, whether a numpy integer array or numpy integers in
    # an object array, and so do floats with no fractional part, which an HDF
    # table can hold for integer ids.
    for ids in (
        np.array([3, 1], dtype="int32"),
        np.array([np.int64(3), 1], dtype=object),
        np.array([3.0, 1.0]),
        [3.0, np.float64(1.0)],
    ):
        assert measure.integer_ids(ids, "stored").tolist() == [3, 1]
        assert measure.integer_ids(ids, "stored").dtype == np.int64
    assert measure.join_checks([0, 1, 2], np.array([0.0, 1.0, 2.0]))["same_row_order"] is True


def test_the_join_refuses_repeated_or_unmatched_ids_before_the_checks():
    same = people([1, 2, 3], [0, 0, 1])
    for simulation_ids, stored_ids, refusal in (
        ([0, 1, 2], [0, 1, 1], "stored ids repeat"),
        ([0, 0, 2], [0, 1, 2], "the simulation's ids repeat"),
        ([0, 1, 3], [0, 1, 2], "not the same set"),
    ):
        with pytest.raises(ValueError, match=refusal):
            measure.checked_join(simulation_ids, stored_ids, same, same)


class FakeSimulation:
    """Stands in for ``Microsimulation()``: it holds the given person columns,
    whatever the period, and returns each as a series with ``values``,
    ``sum`` and ``mean``."""

    def __init__(self, columns):
        self.columns = columns
        self.tax_benefit_system = types.SimpleNamespace(variables={"takes_up_wic_if_eligible": None})

    def calculate(self, variable, period):
        import numpy as np
        import pandas as pd

        return pd.Series(np.asarray(self.columns[variable]))


def fake_store(table):
    """Stands in for ``pandas.HDFStore`` on a dataset holding ``table`` as its
    person table."""

    class Store:
        def __init__(self, path, mode):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def select(self, key, columns):
            assert key == "person"
            return table[columns]

    return Store


def test_a_measurement_with_reversed_ids_and_equal_ages_stops(monkeypatch):
    """The WIC measurement on a synthetic dataset whose stored table lists the
    simulation's ids in reverse, every person the same age in one household:
    it exits before applying any draw. In the simulation's order the same
    table reaches the draw, whose invalid value the message counts without
    quoting it."""
    import pandas as pd

    ids = [0, 1, 2, 3]
    stored = pd.DataFrame(
        {
            "person_id": ids[::-1],
            "would_claim_wic": ["secret-cell", True, False, True],
            "age": [33.0] * 4,
            "person_household_id": [9] * 4,
        }
    )
    simulation = FakeSimulation({"person_id": ids, "age": [33.0] * 4, "person_household_id": [9] * 4})
    monkeypatch.setattr(measure, "build_simulation", lambda: simulation)
    monkeypatch.setattr(pd, "HDFStore", fake_store(stored))
    with pytest.raises(SystemExit, match="another order") as stopped:
        measure.measure_wic_with_stored_draw(Path("data.h5"))
    assert "secret-cell" not in str(stopped.value.code)
    monkeypatch.setattr(pd, "HDFStore", fake_store(stored.iloc[::-1].reset_index(drop=True)))
    with pytest.raises(SystemExit, match="neither true nor false: 1, of type str") as stopped:
        measure.measure_wic_with_stored_draw(Path("data.h5"))
    assert "secret-cell" not in str(stopped.value.code)


def stand_ins(monkeypatch, stored, simulation_columns):
    """Point the WIC parts at a synthetic stored person table and simulation."""
    import pandas as pd

    simulation = FakeSimulation(simulation_columns)
    monkeypatch.setattr(measure, "build_simulation", lambda: simulation)
    monkeypatch.setattr(pd, "HDFStore", fake_store(pd.DataFrame(stored)))
    return simulation


def test_a_measurement_whose_simulation_swaps_people_across_households_stops(monkeypatch):
    """Two people of the same age from different households trade places in
    the simulation, with the ids in order: only ``person_household_id`` can
    see it, so the measurement must check that column."""
    stand_ins(
        monkeypatch,
        {
            "person_id": [0, 1, 2, 3],
            "would_claim_wic": [True, False, True, False],
            "age": [40.0, 9.0, 40.0, 9.0],
            "person_household_id": [1, 1, 2, 2],
        },
        {"person_id": [0, 1, 2, 3], "age": [40.0, 9.0, 40.0, 9.0], "person_household_id": [2, 1, 1, 2]},
    )
    assert "person_household_id" in measure.CHECK_COLUMNS
    with pytest.raises(SystemExit) as stopped:
        measure.measure_wic_with_stored_draw(Path("data.h5"))
    assert stopped.value.code == (
        "cannot apply the stored draw: stored person_household_id differs from the simulation's for 2 people after the join"
    )


def test_a_measurement_with_malformed_stored_ids_stops_without_quoting_them(monkeypatch):
    """A stored ``person_id`` that is a malformed string, or a fraction that
    a cast would truncate onto the simulation's id, stops the measurement with
    a count and a type name."""
    simulation = {"person_id": [0, 1, 2, 3], "age": [33.0] * 4, "person_household_id": [9] * 4}
    for stored_ids, refusal in (
        (["0", "1", "SECRETCELL", "3"], "4, of type str"),
        ([0.4, 1.4, 2.4, 3.4], "4, of type float"),
    ):
        stand_ins(
            monkeypatch,
            {"person_id": stored_ids, "would_claim_wic": [True] * 4, "age": [33.0] * 4, "person_household_id": [9] * 4},
            simulation,
        )
        with pytest.raises(SystemExit) as stopped:
            measure.measure_wic_with_stored_draw(Path("data.h5"))
        assert stopped.value.code == f"cannot apply the stored draw: stored ids that are not integers: {refusal}"
        assert "SECRETCELL" not in stopped.value.code


def test_an_unexpected_error_in_the_join_is_reported_by_type_only(monkeypatch):
    """An error the join did not write itself may quote a stored value, so the
    exit names only its type, and carries no chained error."""

    def failing_join(*args):
        raise ValueError("invalid literal for int() with base 10: 'SECRETCELL'")

    stand_ins(
        monkeypatch,
        {"person_id": [0, 1], "would_claim_wic": [True, False], "age": [1.0, 2.0], "person_household_id": [3, 3]},
        {"person_id": [0, 1], "age": [1.0, 2.0], "person_household_id": [3, 3]},
    )
    monkeypatch.setattr(measure, "checked_join", failing_join)
    with pytest.raises(SystemExit) as stopped:
        measure.measure_wic_with_stored_draw(Path("data.h5"))
    assert stopped.value.code == (
        "cannot apply the stored draw: ValueError, with its message withheld because it may quote a stored value"
    )
    assert stopped.value.__cause__ is None and stopped.value.__suppress_context__
    for error, kept in ((TypeError("SECRETCELL"), "TypeError, with its message withheld"), (measure.Refusal("3 ids"), "3 ids")):
        with pytest.raises(SystemExit) as stopped:
            with measure.log_safe("context"):
                raise error
        assert stopped.value.code.startswith(f"context: {kept}")
        assert "SECRETCELL" not in stopped.value.code


def test_wic_as_loaded_reads_the_draw_through_its_checks(monkeypatch):
    """The first WIC part reads the stored draw too. A malformed cell stops it
    with a count and a type name, not a pandas error that quotes the cell; a
    missing value stops it as well; a valid draw gives the unweighted share of
    true rows."""
    import pandas as pd

    simulation = {"wic": [10.0, 0.0, 5.0, 0.0], "takes_up_wic_if_eligible": [True] * 4}
    for draw, refusal in (
        ([True, "SECRETCELL", False, True], "stored draw values that are neither true nor false: 1, of type str"),
        ([True, None, False, True], "the stored draw has 1 missing values"),
    ):
        stand_ins(monkeypatch, {"person_id": [0, 1, 2, 3], "would_claim_wic": draw}, simulation)
        with pytest.raises(SystemExit) as stopped:
            measure.measure_wic_as_loaded(FakeSimulation(simulation), Path("data.h5"))
        assert stopped.value.code == f"cannot read the stored draw: {refusal}"
        assert "SECRETCELL" not in stopped.value.code
    draw = [True, False, True, True]
    stand_ins(monkeypatch, {"person_id": [0, 1, 2, 3], "would_claim_wic": draw}, simulation)
    out = measure.measure_wic_as_loaded(FakeSimulation(simulation), Path("data.h5"))
    assert out["stored_draw_rows"] == 4
    assert out["stored_draw_share_true_unweighted"] == 0.75 == float(pd.Series(draw).mean())
    assert out["wic_as_loaded"] == 15.0 and out["take_up_share_as_loaded"] == 1.0


def test_the_panel_is_well_formed():
    ids = [row[0] for row in measure.PANEL]
    assert len(set(ids)) == len(ids)
    for _, _, kind, unit in measure.PANEL:
        assert kind in ("sum", "count_positive") and unit in measure.UNITS
    assert all(unit != measure.USD for _, _, kind, unit in measure.PANEL if kind == "count_positive")
    counts = [row[0] for row in measure.PANEL if row[3] != measure.USD]
    assert counts == ["snap_units", "medicaid_enrollment", "people_in_spm_poverty"]


def test_a_panel_row_without_a_value_fails_the_part():
    payload = {"rows": [panel_row(1.0), panel_row(None, id="y_total", error="boom")]}
    assert measure.panel_errors(payload) == ["y_total: boom"]
    assert measure.panel_errors({"rows": [panel_row(1.0)]}) == []


def test_a_result_file_is_never_replaced(tmp_path):
    measure.write(tmp_path / "x.json", {"a": 1})
    with pytest.raises(FileExistsError):
        measure.write(tmp_path / "x.json", {"a": 2})
    assert json.loads((tmp_path / "x.json").read_text()) == {"a": 1}


def test_results_are_stale_exactly_when_the_code_differs(tmp_path):
    kind = provenance.KINDS["measure"]
    for path in kind["code"]:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(f"content of {path}\n")
    assert provenance.is_stale("measure", tmp_path), "no record yet"
    record = tmp_path / kind["record"]
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps({"code_sha256": provenance.code_hashes("measure", tmp_path)}))
    assert not provenance.is_stale("measure", tmp_path)
    for path in kind["code"]:
        original = (tmp_path / path).read_text()
        (tmp_path / path).write_text(original + "changed\n")
        assert provenance.is_stale("measure", tmp_path), path
        (tmp_path / path).write_text(original)
    assert not provenance.is_stale("measure", tmp_path)


file_sets = st.dictionaries(
    st.tuples(st.sampled_from(("results-pinned", "results-head")), st.text(string.ascii_lowercase, min_size=1, max_size=6)),
    st.binary(max_size=8),
    min_size=1,
    max_size=6,
)


def lay_out(base: Path, files: dict) -> dict[str, Path]:
    """Write each (artifact, name) file under base/<artifact>; return the folders."""
    folders = {artifact: base / artifact for artifact in provenance.KINDS["measure"]["artifacts"]}
    for folder in folders.values():
        folder.mkdir(parents=True, exist_ok=True)
    for (artifact, name), content in files.items():
        (folders[artifact] / f"{name}.json").write_bytes(content)
    return folders


def commit(root: Path, files: dict) -> None:
    for (artifact, name), content in files.items():
        folder, _ = provenance.KINDS["measure"]["artifacts"][artifact]
        (root / folder).mkdir(parents=True, exist_ok=True)
        (root / folder / f"{name}.json").write_bytes(content)


@settings(deadline=None, max_examples=40)
@given(file_sets, st.data())
def test_recording_takes_exactly_the_artifacts_files(files, data):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        downloaded = lay_out(tmp / "artifacts", files)
        root = tmp / "repo"
        commit(root, files)
        recorded = provenance.match_artifacts("measure", downloaded, root)
        assert len(recorded) == len(files)
        (root / "results").mkdir(exist_ok=True)
        (root / provenance.KINDS["measure"]["record"]).write_text(json.dumps({"files": recorded}))
        assert provenance.files_differ_from_record("measure", root) == []

        artifact, name = data.draw(st.sampled_from(sorted(files)))
        folder, _ = provenance.KINDS["measure"]["artifacts"][artifact]
        path = root / folder / f"{name}.json"
        change = data.draw(st.sampled_from(("edit", "remove", "add", "add-nested", "add-link", "replace-with-link")))
        if change == "edit":
            path.write_bytes(files[(artifact, name)] + b"x")
        elif change == "remove":
            path.unlink()
        elif change == "add":
            (root / folder / "extra-file.txt").write_bytes(b"")
        elif change == "add-nested":
            (root / folder / "sub").mkdir()
            (root / folder / "sub" / "extra-file.json").write_bytes(b"{}")
        elif change == "add-link":
            (root / folder / "sub").mkdir()
            (root / folder / "sub" / "dangling.json").symlink_to(root / "nowhere.json")
        else:
            # A link to identical bytes is still not the file the run uploaded.
            twin = root / "twin.json"
            twin.write_bytes(files[(artifact, name)])
            path.unlink()
            path.symlink_to(twin)
        with pytest.raises(ValueError):
            provenance.match_artifacts("measure", downloaded, root)
        assert provenance.files_differ_from_record("measure", root) != []


def test_only_the_outside_folder_is_left_out_of_the_score_record():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folder, _ = provenance.KINDS["score"]["artifacts"]["results-critical-targets"]
        (outside,) = provenance.KINDS["score"]["outside"]
        for name in (f"{folder}/drift.json", f"{outside}/run-1-rows.json", f"{folder}/sub/extra.json", provenance.KINDS["score"]["record"]):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text("{}")
        assert sorted(provenance.committed("score", root)) == [f"{folder}/drift.json", f"{folder}/sub/extra.json"]


@pytest.mark.parametrize("linked", ("results/pinned", "results"))
def test_a_linked_result_folder_is_refused(linked):
    """A result folder, or the folder above it, that is a link to a copy with
    identical files is still refused: its files are not the folder's own."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        files = {("results-pinned", "a"): b"1", ("results-head", "b"): b"2"}
        downloaded = lay_out(tmp / "artifacts", files)
        root = tmp / "repo"
        commit(root, files)
        recorded = provenance.match_artifacts("measure", downloaded, root)
        (root / provenance.KINDS["measure"]["record"]).write_text(json.dumps({"files": recorded}))
        real = root / f"{linked}-real"
        (root / linked).rename(real)
        (root / linked).symlink_to(real.name if linked == "results/pinned" else real)
        with pytest.raises(ValueError, match="not a folder"):
            provenance.match_artifacts("measure", downloaded, root)
        assert any("not a folder" in line for line in provenance.files_differ_from_record("measure", root))


def stamp(run="7", repository="o/r", code=None):
    return {
        "run": {"github_repository": repository, "github_run_id": run, "github_sha": "c" * 40},
        "code_sha256": {"a.py": "1" * 64} if code is None else code,
    }


def test_result_files_of_one_run_agree():
    assert stamped_by_one_run([stamp(), stamp()], "o/r", 7) == {"a.py": "1" * 64}


@pytest.mark.parametrize(
    "stamps",
    (
        [],
        [stamp(), stamp(run="8")],
        [stamp(run=None)],
        [stamp(repository="someone/else")],
        [stamp(), stamp(code={"a.py": "2" * 64})],
        [stamp(code={})],
        [{"code_sha256": {"a.py": "1" * 64}}],
    ),
)
def test_result_files_from_elsewhere_are_refused(stamps):
    with pytest.raises(ValueError):
        stamped_by_one_run(stamps, "o/r", 7)


@given(st.dictionaries(st.sampled_from(RUN_KEYS + ("HOME", "PATH")), st.text(max_size=8)))
def test_run_identity_reads_only_the_run_variables(environ):
    identity = run_identity(environ)
    assert set(identity) == {key.lower() for key in RUN_KEYS}
    for key in RUN_KEYS:
        assert identity[key.lower()] == environ.get(key)


def test_file_hashes_follow_the_bytes(tmp_path):
    (tmp_path / "a.txt").write_text("one")
    (tmp_path / "b.txt").write_text("one")
    first = file_hashes(tmp_path, ["a.txt", "b.txt"])
    assert first["a.txt"] == first["b.txt"]
    (tmp_path / "b.txt").write_text("two")
    second = file_hashes(tmp_path, ["a.txt", "b.txt"])
    assert second["a.txt"] == first["a.txt"] and second["b.txt"] != first["b.txt"]


def test_the_measurement_stamps_its_own_code():
    assert "scripts/measure.py" in measure.MEASUREMENT_CODE and "scripts/rules.py" in measure.MEASUREMENT_CODE
    assert provenance.KINDS["measure"]["code"] is measure.MEASUREMENT_CODE
    assert all((ROOT / path).is_file() for path in measure.MEASUREMENT_CODE)
