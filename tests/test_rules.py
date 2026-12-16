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
  refuses ids that are not integers, ids the int64 cast cannot hold exactly
  (a uint64 above the int64 maximum, an integer outside the int64 range, a
  float its type cannot hold exactly), and repeated or unmatched ids. The
  join of the WIC draw also refuses a stored table in another order than the simulation's,
  or a check column whose stored value differs from the simulation's, and
  counts the people for each column. It keys on the ids core carries with
  each loaded row, so a swap whose modeled ids were regenerated from row
  position stops it, and it refuses modeled ids that differ from the
  carried ones. It records the dtype names of the stored and carried ids.
  Its refusals, those of an invalid draw in either WIC part, and any other
  error in the join quote no stored value.
- A part's status tells a refusal from a failure, and no stored value
  reaches stderr from a part's work. A refusal exits 1 with its message, as
  the module's own exits do, and so does a panel row that the module refused
  (a variable the release lacks, a value that is not finite). Any other
  error exits 2: in the simulation build, an HDF read, a calculation or a
  write with its type name only and no traceback; a panel row whose
  calculation raised with its type name only, once every row is written;
  and an error fetching or certifying the dataset, which reads no stored
  value, with its traceback. A loader warning that quotes an input array
  has it withheld, and a release that neutralizes the WIC take-up input,
  whose warning would quote the draw, is refused before the draw is applied.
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
import shutil
import string
import subprocess
import sys
import tempfile
import types
from pathlib import Path

import pytest
from hypothesis import example, given, settings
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


COMPARISON_FILES = {"comparison.json", "comparison.csv", "comparison.md"}


REMOVE = object()
COMPARISON_INPUTS = [
    pytest.param(None, None, None, id="complete"),
    pytest.param("panel-2024.json", "unit", "", id="unknown unit"),
    pytest.param("environment.json", "label", REMOVE, id="no label"),
    pytest.param("environment.json", "packages", REMOVE, id="no packages"),
    pytest.param("environment.json", "label", "\ud800", id="unencodable label"),
    pytest.param("contract.json", "counts", REMOVE, id="no counts"),
    pytest.param("panel-2024.json", "period", REMOVE, id="no period"),
    pytest.param("panel-2024.json", "id", REMOVE, id="no id"),
    pytest.param("panel-2024.json", "value", "", id="string value"),
    pytest.param("panel-2024.json", "value", False, id="boolean value"),
    pytest.param("wic-loaded.json", "wic_as_loaded", False, id="boolean WIC"),
    pytest.param("panel-2024.json", None, REMOVE, id="no panel"),
    pytest.param("environment.json", "extra", math.nan, id="NaN metadata"),
    pytest.param("environment.json", "extra", math.inf, id="infinity metadata"),
]


@pytest.mark.parametrize("filename,field,replacement", COMPARISON_INPUTS)
@settings(max_examples=20, deadline=None, derandomize=True)
@given(finite, finite, st.booleans())
def test_comparison_writes_all_files_or_none(filename, field, replacement, baseline, tested, change_baseline):
    with tempfile.TemporaryDirectory() as tmp:
        a, b, out = (Path(tmp) / name for name in ("a", "b", "out"))
        unit = replacement if field == "unit" else "usd"
        write_run(a, "a", baseline, [], rows=[panel_row(baseline, unit=unit)])
        write_run(b, "b", tested, [], rows=[panel_row(tested, unit=unit)])
        if filename is not None and field != "unit":
            path = (a if change_baseline else b) / filename
            if field is None:
                path.unlink()
            else:
                data = json.loads(path.read_text())
                target = data["rows"][0] if filename.startswith("panel-") else data
                if replacement is REMOVE:
                    del target[field]
                else:
                    target[field] = replacement
                path.write_text(json.dumps(data))

        done = run_compare(a, b, out)
        files = {path.name for path in out.glob("*")}
        if done.returncode:
            assert files.isdisjoint(COMPARISON_FILES)
        else:
            assert files == COMPARISON_FILES
        assert (done.returncode == 0) == (filename is None), done.stderr


@pytest.mark.parametrize("overflow", ["difference", "relative_difference"])
@settings(max_examples=30, deadline=None, derandomize=True)
@given(st.data(), st.booleans())
def test_comparison_json_is_strict_even_when_arithmetic_overflows(overflow, data, negative):
    if overflow == "difference":
        large = st.floats(min_value=1e308, max_value=sys.float_info.max)
        baseline, tested = -data.draw(large), data.draw(large)
    else:
        baseline = data.draw(st.floats(min_value=math.ulp(0.0), max_value=1e-309))
        tested = data.draw(st.floats(min_value=1, max_value=2))
    if negative:
        baseline, tested = -baseline, -tested
    assert math.isinf(compare_values(baseline, tested)[overflow])

    def reject_constant(token):
        pytest.fail(f"comparison.json contains {token}")

    with tempfile.TemporaryDirectory() as tmp:
        a, b, out = (Path(tmp) / name for name in ("a", "b", "out"))
        write_run(a, "a", 1.0, [], rows=[panel_row(baseline)])
        write_run(b, "b", 1.0, [], rows=[panel_row(tested)])
        for filename, key, value in (
            ("wic-loaded.json", "wic_as_loaded", tested),
            ("wic-stored.json", "wic_with_stored_draw", baseline),
        ):
            path = b / filename
            wic = json.loads(path.read_text())
            wic[key] = value
            path.write_text(json.dumps(wic))
        done = run_compare(a, b, out)
        assert done.returncode == 0, done.stderr
        result = json.loads((out / "comparison.json").read_text(), parse_constant=reject_constant)
        for row in (result["panel"][0], result["wic_as_loaded_against_stored_draw"]["tested"]):
            assert (row["baseline"], row["tested"]) == (baseline, tested)
            assert row[overflow] is None


@settings(max_examples=200, derandomize=True)
@given(st.none() | st.floats(), st.none() | st.floats())
@example(math.inf, math.inf)
@example(-sys.float_info.max, sys.float_info.max)
@example(math.ulp(0.0), 1.0)
def test_compare_values_over_all_floats(baseline, tested):
    row = compare_values(baseline, tested)
    if baseline is None or tested is None:
        assert row["difference"] is None
    else:
        difference = tested - baseline
        if math.isnan(difference):
            assert math.isnan(row["difference"])
        else:
            assert row["difference"] == difference
    ratio = row["relative_difference"]
    assert ratio == relative_difference(baseline, tested)
    if baseline in (None, 0) or tested is None or not (math.isfinite(baseline) and math.isfinite(tested)):
        assert ratio is None
    else:
        assert ratio is not None
        assert (ratio > 0, ratio < 0) == (difference > 0, difference < 0)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="Fixing amount changes the committed comparison.md")
@pytest.mark.parametrize("unit", compare.UNIT_NAMES)
@settings(max_examples=50, derandomize=True)
@given(st.floats(min_value=-4999, max_value=0))
def test_amount_rounding_to_zero_has_no_minus_sign(unit, value):
    assert compare.amount(value, unit) == compare.amount(0, unit)


@settings(max_examples=50, derandomize=True)
@given(st.floats(min_value=-0.0000499, max_value=0))
@example(-0.0)
def test_percent_rounding_to_zero_has_no_minus_sign(value):
    assert compare.percent(value) == "+0.00%"


@pytest.mark.parametrize("check", ("markdown rows", "determinism"))
@settings(max_examples=50, deadline=None, derandomize=True)
@given(
    st.lists(st.tuples(finite, finite, st.sampled_from(tuple(compare.UNIT_NAMES))), min_size=1, max_size=5),
    st.sampled_from(("id", "variable")),
    st.sampled_from(("", "\n", "|", "\r\n")),
)
def test_comparison_markdown_rows_and_determinism(check, pairs, field, suffix):
    with tempfile.TemporaryDirectory() as tmp:
        a, b, out = (Path(tmp) / name for name in ("a", "b", "out"))
        for side, label, index in ((a, "a", 0), (b, "b", 1)):
            rows = [
                panel_row(pair[index], unit=pair[2], period=2024 + i % 2, id=f"row_{i}")
                for i, pair in enumerate(pairs)
            ]
            rows[0][field] += suffix
            write_run(side, label, 1.0, [], rows=rows[::2])
            if rows[1::2]:
                (side / "panel-2025.json").write_text(json.dumps({"rows": rows[1::2]}))

        done = run_compare(a, b, out)
        assert done.returncode == 0, done.stderr
        if check == "determinism":
            again = Path(tmp) / "again"
            done = run_compare(a, b, again)
            assert done.returncode == 0, done.stderr
            for name in COMPARISON_FILES:
                assert (out / name).read_bytes() == (again / name).read_bytes(), name
            return

        sections = (out / "comparison.md").read_text().split("\n## Panel, ")[1:]
        assert len(sections) == min(len(pairs), 2)
        for index, section in enumerate(sections):
            lines = section.strip().splitlines()[4:]
            assert len(lines) == len(pairs[index::2])
            for line in lines:
                assert line.startswith("| ") and line.endswith(" |")
                assert line.replace(r"\|", "").count("|") == 8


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


def test_the_uint64_maximum_never_matches_minus_one():
    """``astype("int64")`` wraps the uint64 maximum onto -1, so a stored
    uint64 maximum and a simulated -1 would pass every identity check. The
    join refuses the stored id instead, by count and type."""
    import numpy as np

    stored = np.array([np.iinfo(np.uint64).max, 1], dtype=np.uint64)
    refusal = "^stored ids outside the int64 range: 1, of type uint64$"
    for refuse in (
        lambda: measure.integer_ids(stored, "stored"),
        lambda: measure.join_checks([-1, 1], stored),
        lambda: measure.align_by_id([-1, 1], stored, [True, False]),
        lambda: measure.checked_join([-1, 1], stored, people([3, 4], [0, 0]), people([3, 4], [0, 0])),
    ):
        with pytest.raises(measure.Refusal, match=refusal):
            refuse()
    with pytest.raises(measure.Refusal, match="^the simulation's ids outside the int64 range: 1, of type uint64$"):
        measure.join_checks(stored, [-1, 1])
    # A uint64 array within the int64 range passes, up to the int64 maximum.
    within = np.array([2**63 - 1, 0], dtype=np.uint64)
    assert measure.integer_ids(within, "stored").tolist() == [2**63 - 1, 0]


def test_integers_outside_the_int64_range_are_refused():
    """A Python or numpy integer outside [-2**63, 2**63 - 1] has no exact
    int64. A list is read as Python objects, so numpy cannot first turn
    2**63 and -1 into floats; the message counts the ids and names their
    types."""
    import numpy as np

    for ids, refusal in (
        ([2**63, 1], "stored ids outside the int64 range: 1, of type int"),
        ([-(2**63) - 1, 0], "stored ids outside the int64 range: 1, of type int"),
        ([2**64, -1], "stored ids outside the int64 range: 1, of type int"),
        ([2**63, -1, 2**70], "stored ids outside the int64 range: 2, of type int"),
        (np.array([np.uint64(2**64 - 1), 0], dtype=object), "stored ids outside the int64 range: 1, of type uint64"),
    ):
        with pytest.raises(measure.Refusal) as refused:
            measure.integer_ids(ids, "stored")
        assert str(refused.value) == refusal
    assert measure.integer_ids([2**63 - 1, -(2**63)], "stored").tolist() == [2**63 - 1, -(2**63)]


def test_floats_a_float_type_cannot_hold_exactly_are_refused():
    """A float64 holds every integer below 2**53 and a float32 every one below
    2**24. From there on a whole float may stand for another id than it shows
    (2**53 + 1 rounds to 2**53, and float32 16777217 to 16777216), and beyond
    2**63 the cast gives an arbitrary id."""
    import numpy as np

    beyond = "at or beyond the point where their float type stops holding every integer"
    for ids, refusal in (
        ([2.0**53, 0.0], f"stored ids {beyond}: 1, of type float"),
        ([2.0**53 + 2, 0.0], f"stored ids {beyond}: 1, of type float"),
        (np.array([2.0**63, 1.0]), f"stored ids {beyond}: 1, of type float"),
        (np.array([-(2.0**60), 1.0], dtype=object), f"stored ids {beyond}: 1, of type float"),
        ([np.float64(2.0**64), 3.0], f"stored ids {beyond}: 1, of type float64"),
        (np.array([16777217, 1], dtype="float32"), f"stored ids {beyond}: 1, of type float"),
        (np.array([2049, 1], dtype="float16"), f"stored ids {beyond}: 1, of type float"),
        ([np.float32(2.0**24), np.float32(1.0)], f"stored ids {beyond}: 1, of type float32"),
        (
            [0.5, 2**63, 2.0**60],
            "stored ids that are not integers: 1, of type float; "
            "stored ids outside the int64 range: 1, of type int; "
            f"stored ids {beyond}: 1, of type float",
        ),
    ):
        with pytest.raises(measure.Refusal) as refused:
            measure.integer_ids(ids, "stored")
        assert str(refused.value) == refusal
    assert measure.integer_ids([2.0**53 - 1, -(2.0**53 - 1)], "stored").tolist() == [2**53 - 1, -(2**53 - 1)]
    assert measure.integer_ids(np.array([2.0**24 - 1, 0], dtype="float32"), "stored").tolist() == [2**24 - 1, 0]
    assert measure.integer_ids(np.array([2047, 0], dtype="float16"), "stored").tolist() == [2047, 0]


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
    ``sum`` and ``mean``. ``populations["person"].ids`` holds the ids core
    would carry with each loaded row: ``population_ids`` if given, else the
    ``person_id`` column. ``set_input`` ignores an input to a neutralized
    variable and warns with the input array, as core's
    ``Holder.set_input`` does."""

    def __init__(self, columns, population_ids=None):
        import numpy as np

        self.columns = dict(columns)
        take_up = types.SimpleNamespace(is_neutralized=False)
        self.tax_benefit_system = types.SimpleNamespace(variables={"takes_up_wic_if_eligible": take_up})
        carried = population_ids if population_ids is not None else self.columns.get("person_id", [])
        self.populations = {"person": types.SimpleNamespace(ids=np.asarray(carried))}

    def calculate(self, variable, period):
        import numpy as np
        import pandas as pd

        return pd.Series(np.asarray(self.columns[variable]))

    def set_input(self, variable, period, values):
        import warnings

        if self.tax_benefit_system.variables[variable].is_neutralized:
            warnings.warn(
                f"You cannot set a value for the variable {variable}, as it has been neutralized. "
                f"The value you provided ({values}) will be ignored.",
                Warning,
            )
            return
        self.columns[variable] = values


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


def stand_ins(monkeypatch, stored, simulation_columns, population_ids=None):
    """Point the WIC parts at a synthetic stored person table and simulation."""
    import pandas as pd

    simulation = FakeSimulation(simulation_columns, population_ids)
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


# The reviewer's case: two members of one household, of the same age, whose
# rows a loader swapped. Core carries each row's stored id with it, so the
# population's ids read 1, 0, 2, 3; the modeled person_id, computed from row
# position, reads 0, 1, 2, 3 and so hides the swap. Person 0 draws true and
# person 1 false, so a join on the wrong rows moves the draw.
SWAPPED_STORED = {
    "person_id": [0, 1, 2, 3],
    "would_claim_wic": [True, False, True, False],
    "age": [40.0, 40.0, 9.0, 9.0],
    "person_household_id": [5, 5, 5, 5],
}
SWAPPED_SIMULATION = {
    "person_id": [0, 1, 2, 3],
    "age": [40.0, 40.0, 9.0, 9.0],
    "person_household_id": [5, 5, 5, 5],
}
SWAPPED_POPULATION_IDS = [1, 0, 2, 3]


def test_the_carried_ids_catch_a_swap_whose_modeled_ids_were_regenerated(monkeypatch):
    """Keyed on the regenerated modeled ids, the swap passes every check;
    keyed on the ids core carried with the rows, the order check sees it, and
    the measurement stops before applying any draw."""
    stored = {column: SWAPPED_STORED[column] for column in measure.CHECK_COLUMNS}
    simulated = {column: SWAPPED_SIMULATION[column] for column in measure.CHECK_COLUMNS}
    modeled = SWAPPED_SIMULATION["person_id"]
    assert measure.checked_join(modeled, SWAPPED_STORED["person_id"], stored, simulated)["same_row_order"]
    with pytest.raises(measure.Refusal, match="another order"):
        measure.checked_join(SWAPPED_POPULATION_IDS, SWAPPED_STORED["person_id"], stored, simulated)
    stand_ins(monkeypatch, SWAPPED_STORED, SWAPPED_SIMULATION, SWAPPED_POPULATION_IDS)
    with pytest.raises(SystemExit) as stopped:
        measure.measure_wic_with_stored_draw(Path("data.h5"))
    assert stopped.value.code == (
        "cannot apply the stored draw: the stored table lists the ids in another order than the simulation"
    )


def test_modeled_ids_that_differ_from_the_carried_ids_are_refused():
    """The modeled person_id must equal the carried ids row for row, through
    the same integer checks; a refusal counts the rows."""
    import numpy as np

    assert measure.modeled_ids_rows_that_differ([4, 7, 9], np.array([4.0, 7.0, 9.0])) == 0
    for population, modeled, refusal in (
        ([0, 1, 2, 3], [0, 1, 3, 2], "the modeled person_id differs from the simulation's ids for 2 people"),
        ([0, 1, 2], [0, 1], "the modeled person_id has another length than the simulation's ids"),
        ([0, 1], [0.5, 1], "the simulation's modeled ids that are not integers: 1, of type float"),
        (
            [-1, 1],
            np.array([np.iinfo(np.uint64).max, 1], dtype=np.uint64),
            "the simulation's modeled ids outside the int64 range: 1, of type uint64",
        ),
    ):
        with pytest.raises(measure.Refusal) as refused:
            measure.modeled_ids_rows_that_differ(population, modeled)
        assert str(refused.value) == refusal


def test_a_measurement_whose_modeled_ids_differ_from_the_carried_ids_stops(monkeypatch):
    """The stored table matches the carried ids, row for row and value for
    value, but the modeled person_id puts two people the other way round."""
    stand_ins(
        monkeypatch,
        SWAPPED_STORED,
        {**SWAPPED_SIMULATION, "person_id": [0, 1, 3, 2]},
        population_ids=[0, 1, 2, 3],
    )
    with pytest.raises(SystemExit) as stopped:
        measure.measure_wic_with_stored_draw(Path("data.h5"))
    assert stopped.value.code == (
        "cannot apply the stored draw: the modeled person_id differs from the simulation's ids for 2 people"
    )


def test_a_passing_measurement_records_which_ids_the_join_used(monkeypatch):
    """On a table in the simulation's order whose modeled ids equal the
    carried ones, the draw reaches each person's own row, and the join
    payload names the carried ids, records the dtype names of the stored and
    carried ids, and counts no differing modeled id."""
    import numpy as np

    simulation_columns = {**SWAPPED_SIMULATION, "wic": [10.0, 0.0, 6.0, 0.0], "takes_up_wic_if_eligible": [True] * 4}
    simulation = stand_ins(monkeypatch, SWAPPED_STORED, simulation_columns)
    out = measure.measure_wic_with_stored_draw(Path("data.h5"))
    assert out["join"]["simulation_ids"] == "population"
    assert out["join"]["modeled_person_id_rows_that_differ"] == 0
    assert out["join"]["stored_person_id_dtype"] == out["join"]["simulation_ids_dtype"] == "int64"
    assert out["join"]["same_row_order"] is True
    assert simulation.columns["takes_up_wic_if_eligible"].tolist() == SWAPPED_STORED["would_claim_wic"]
    assert out["stored_draw_true_rows_applied"] == 2 and out["take_up_share_with_stored_draw"] == 0.5
    # Carried ids of another integer dtype pass the same checks, and the
    # payload names each side's dtype as it was.
    stand_ins(monkeypatch, SWAPPED_STORED, simulation_columns, np.array([0, 1, 2, 3], dtype=np.int32))
    join = measure.measure_wic_with_stored_draw(Path("data.h5"))["join"]
    assert (join["stored_person_id_dtype"], join["simulation_ids_dtype"]) == ("int64", "int32")


def test_a_release_that_neutralizes_the_take_up_input_is_refused_before_the_draw(monkeypatch):
    """Core ignores an input to a neutralized variable and warns with the
    input array in the message. The draw's set_input runs after the build,
    outside the capture that withholds such arrays, so the warning would
    print the stored draw. The measurement refuses such a release before it
    applies the draw: nothing is warned and the input keeps its value."""
    import warnings

    simulation = stand_ins(
        monkeypatch,
        SWAPPED_STORED,
        {**SWAPPED_SIMULATION, "wic": [10.0, 0.0, 6.0, 0.0], "takes_up_wic_if_eligible": [True] * 4},
    )
    simulation.tax_benefit_system.variables["takes_up_wic_if_eligible"].is_neutralized = True
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with pytest.raises(SystemExit) as stopped:
            measure.measure_wic_with_stored_draw(Path("data.h5"))
    assert stopped.value.code == (
        "this release neutralizes takes_up_wic_if_eligible, so the stored draw cannot be applied"
    )
    assert [str(w.message) for w in caught] == []
    assert simulation.columns["takes_up_wic_if_eligible"] == [True] * 4


WITHHELD = "with its message withheld because it may quote a stored value"


def test_an_unexpected_error_in_the_join_is_reported_by_type_only(monkeypatch, capsys):
    """An error the join did not write itself may quote a stored value, so
    only its type reaches stderr, the part exits with status 2, and the exit
    carries no chained error."""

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
    assert stopped.value.code == 2
    assert capsys.readouterr().err == f"cannot apply the stored draw: ValueError, {WITHHELD}\n"
    assert stopped.value.__cause__ is None and stopped.value.__suppress_context__
    with pytest.raises(SystemExit) as stopped:
        with measure.log_safe("context"):
            raise measure.Refusal("3 ids")
    assert stopped.value.code == "context: 3 ids"
    assert capsys.readouterr().err == ""


# Runs one error through log_safe in its own interpreter, so the test sees
# the exit status and stderr a workflow step, or a caller that runs a part as
# a subprocess, would see.
LOG_SAFE_PROCESS = """
import sys
sys.path.insert(0, sys.argv[1])
import measure
errors = {
    "refusal": measure.Refusal("stored ids repeat"),
    "value_error": ValueError("Unable to set value \\"[SECRETCELL 41 7]\\" for variable \\"age\\""),
    "system_exit": SystemExit("this release has no takes_up_wic_if_eligible input"),
}
with measure.log_safe("cannot apply the stored draw"):
    raise errors[sys.argv[2]]
"""


def test_log_safe_keeps_a_refusal_apart_from_a_failure():
    """A refusal exits 1 with its message, as the module's own
    ``SystemExit("...")`` does. Any other error exits 2 with its type name
    only: no stored value, no traceback. A dependency's own
    ``SystemExit`` also exits 1, so the exit status alone cannot tell it
    from a refusal; scripts/replay.py (branch replay-register) counts as a
    refusal only a ``raise SystemExit("...")`` the module's own code ran."""
    for error, status, stderr in (
        ("refusal", 1, "cannot apply the stored draw: stored ids repeat\n"),
        ("value_error", 2, f"cannot apply the stored draw: ValueError, {WITHHELD}\n"),
        ("system_exit", 1, "this release has no takes_up_wic_if_eligible input\n"),
    ):
        done = subprocess.run(
            [sys.executable, "-c", LOG_SAFE_PROCESS, str(ROOT / "scripts"), error],
            capture_output=True,
            text=True,
        )
        assert (done.returncode, done.stderr) == (status, stderr), error
        assert "Traceback" not in done.stderr and "SECRETCELL" not in done.stderr + done.stdout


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


def test_a_failed_panel_row_keeps_the_error_type_only(monkeypatch, capsys):
    """A panel row's error reaches the result file and the workflow log, so
    it keeps the exception's type name only. A value that is not finite is
    an aggregate, and its message may quote it."""
    import math

    def weighted(sim, variable, period, kind):
        if variable == "snap":
            raise ValueError("Unable to set value \"[SECRETCELL 41 7]\" for variable \"snap\"")
        return math.inf if variable == "ssi" else 1.0

    monkeypatch.setattr(measure, "weighted", weighted)
    simulation = FakeSimulation({})
    simulation.tax_benefit_system.variables = {variable: None for _, variable, _, _ in measure.PANEL}
    rows = {row["id"]: row for row in measure.measure_panel(simulation, 2024)["rows"]}
    assert rows["snap_total"]["error"] == rows["snap_units"]["error"] == f"ValueError, {WITHHELD}"
    assert rows["ssi_total"]["error"] == "not a finite number: inf"
    assert rows["eitc_total"]["error"] is None and rows["eitc_total"]["value"] == 1.0
    assert "SECRETCELL" not in capsys.readouterr().out


class FailingStore:
    """Stands in for ``pandas.HDFStore`` on a file whose read fails with a
    message that quotes a stored value."""

    def __init__(self, path, mode):
        raise ValueError("cannot convert 'SECRETCELL' to int64")


def failing_calculation(simulation, variable):
    """Make one of ``simulation``'s calculations fail with a message that
    quotes a stored value."""
    calculate = simulation.calculate

    def calculate_or_fail(name, period):
        if name == variable:
            raise ValueError("Unable to set value \"[SECRETCELL 41 7]\" for variable \"age\"")
        return calculate(name, period)

    simulation.calculate = calculate_or_fail


def failing_build():
    raise ValueError("Unable to set value \"[SECRETCELL 41 7]\" for variable \"age\"")


def stub_main(monkeypatch, folder, part, build):
    """Point ``main()`` at one part on synthetic stand-ins, with no download
    and no release, writing into ``folder / "out"``."""
    folder.mkdir(parents=True, exist_ok=True)
    dataset = folder / "data.h5"
    dataset.write_bytes(b"")
    monkeypatch.setattr(measure, "fetch_dataset", lambda: dataset)
    monkeypatch.setattr(measure, "require_measured_default", lambda: {"name": "x", "sha256": measure.DATASET_SHA256})
    monkeypatch.setattr(measure, "build_simulation", build)
    period = ["--period", "2024"] if part == "panel" else []
    monkeypatch.setattr(sys, "argv", ["measure.py", "--label", "t", "--out", str(folder / "out"), "--part", part, *period])


def run_part(monkeypatch, tmp_path, part, build):
    """Run ``main()`` for one part on synthetic stand-ins and return how it
    exited."""
    stub_main(monkeypatch, tmp_path, part, build)
    with pytest.raises(SystemExit) as stopped:
        measure.main()
    return stopped.value


def test_a_panel_row_whose_calculation_raised_exits_2(monkeypatch, tmp_path, capsys):
    """A panel row whose calculation raised is a failure, not a refusal: the
    part writes every row, names the error's type only, and exits 2, as
    measure.py does for every ``Exception`` in a part's own work. Rows the
    module refused, for a variable the release lacks or a value that is not
    finite, exit 1."""

    def weighted(sim, variable, period, kind):
        if variable == "snap":
            raise ValueError("Unable to set value \"[SECRETCELL 41 7]\" for variable \"snap\"")
        return math.inf if variable == "ssi" else 1.0

    def build(defined):
        simulation = FakeSimulation({})
        simulation.tax_benefit_system.variables = {variable: None for variable in defined}
        return lambda captured=None: simulation

    monkeypatch.setattr(measure, "weighted", weighted)
    every = [variable for _, variable, _, _ in measure.PANEL]
    stub_main(monkeypatch, tmp_path / "raised", "panel", build(every))
    assert measure.main() == 2
    captured = capsys.readouterr()
    assert f"\n  snap_total: ValueError, {WITHHELD}\n" in captured.err
    assert "\n  ssi_total: not a finite number: inf" in captured.err
    assert "Traceback" not in captured.err and "SECRETCELL" not in captured.out + captured.err
    written = json.loads((tmp_path / "raised" / "out" / "panel-2024.json").read_text())
    assert [row["id"] for row in written["rows"]] == [row[0] for row in measure.PANEL]
    assert measure.panel_rows_that_raised(written) == ["snap_total", "snap_units"]
    # Without snap, its rows are refused as undefined, and with ssi's value
    # not finite, every failing row is one the module refused.
    stub_main(monkeypatch, tmp_path / "refused", "panel", build([v for v in every if v != "snap"]))
    assert measure.main() == 1
    captured = capsys.readouterr()
    assert "\n  snap_total: variable not defined in this release" in captured.err
    assert "\n  ssi_total: not a finite number: inf" in captured.err
    assert measure.panel_rows_that_raised(json.loads((tmp_path / "refused" / "out" / "panel-2024.json").read_text())) == []


@pytest.mark.parametrize("step", ("the output folder", "fetch_dataset", "require_measured_default"))
def test_an_error_fetching_or_certifying_the_dataset_exits_2_with_its_traceback(monkeypatch, tmp_path, capsys, step):
    """Making the output folder, fetching the dataset and certifying the
    release's default read no stored value, so an error there keeps its
    traceback, and it exits 2, as every error that is not a refusal does.
    The refusals of fetch_dataset and require_measured_default still exit 1
    with their message."""
    stub_main(monkeypatch, tmp_path, "wic_loaded", lambda captured=None: failing_build())
    if step == "the output folder":
        (tmp_path / "out").write_text("")
        error = "FileExistsError: "
    else:

        def fail():
            raise OSError("connection reset while fetching populace_us_2024.h5")

        monkeypatch.setattr(measure, step, fail)
        error = "OSError: connection reset while fetching populace_us_2024.h5\n"
    assert measure.main() == 2
    err = capsys.readouterr().err
    assert err.startswith("Traceback (most recent call last):\n") and error in err
    if step != "the output folder":
        refusal = f"{step} refused: sha256 abc, expected def"

        def refuse():
            raise SystemExit(refusal)

        monkeypatch.setattr(measure, step, refuse)
        with pytest.raises(SystemExit) as stopped:
            measure.main()
        assert stopped.value.code == refusal


@pytest.mark.parametrize("part", measure.PARTS)
def test_a_failed_simulation_build_names_the_error_type_only(monkeypatch, tmp_path, capsys, part):
    """The simulation build runs inside log_safe in every part: core's own
    errors quote the input arrays they fail on."""
    stopped = run_part(monkeypatch, tmp_path, part, lambda captured=None: failing_build())
    assert stopped.code == 2 and stopped.__cause__ is None and stopped.__suppress_context__
    captured = capsys.readouterr()
    assert captured.err == f"cannot measure the {part} part: ValueError, {WITHHELD}\n"
    assert "SECRETCELL" not in captured.out + captured.err


@pytest.mark.parametrize(
    "part, breaks",
    (
        ("wic_loaded", "the HDF read"),
        ("wic_stored", "the HDF read"),
        ("wic_stored", "a check column's calculation"),
        ("wic_stored", "the person_id calculation"),
        ("wic_loaded", "the write"),
    ),
)
def test_a_failed_read_calculation_or_write_names_the_error_type_only(monkeypatch, tmp_path, capsys, part, breaks):
    """The HDF reads, the id and check-column calculations and the writes
    run inside log_safe too."""
    import pandas as pd

    stored = {"person_id": [0, 1], "would_claim_wic": [True, False], "age": [1.0, 2.0], "person_household_id": [3, 3]}
    simulation = stand_ins(
        monkeypatch,
        stored,
        {**stored, "wic": [1.0, 0.0], "takes_up_wic_if_eligible": [True, True]},
    )
    if breaks == "the HDF read":
        monkeypatch.setattr(pd, "HDFStore", FailingStore)
    elif breaks == "a check column's calculation":
        failing_calculation(simulation, "age")
    elif breaks == "the person_id calculation":
        failing_calculation(simulation, "person_id")
    else:

        def failing_write(path, payload):
            raise OSError("SECRETCELL")

        monkeypatch.setattr(measure, "write", failing_write)
    stopped = run_part(monkeypatch, tmp_path, part, lambda captured=None: simulation)
    assert stopped.code == 2
    captured = capsys.readouterr()
    assert captured.err.endswith(f"cannot measure the {part} part: {'OSError' if breaks == 'the write' else 'ValueError'}, {WITHHELD}\n")
    assert "SECRETCELL" not in captured.out + captured.err


def test_a_loader_warning_that_quotes_an_input_array_has_it_withheld(monkeypatch):
    """Core 3.34.10 and 3.37.2 warn about an input to a neutralized variable
    with the input array in the message. The contract keeps loader messages,
    so it withholds that array; messages naming columns and counts stay as
    they are."""
    import logging
    import warnings

    neutralized = (
        "You cannot set a value for the variable snap, as it has been neutralized. "
        "The value you provided ([SECRETCELL 41.   7.  ...\n 2.   0.   3. ]) will be ignored."
    )
    unknown = "The dataset contains 2 column(s) that do not match any variable in the tax-benefit system and were ignored: A_AGE, AGI"

    class Microsimulation:
        def __init__(self):
            warnings.warn(neutralized, Warning)
            logging.getLogger("policyengine_core").warning(neutralized)
            logging.warning(unknown)

    release = types.ModuleType("policyengine_us")
    release.Microsimulation = Microsimulation
    monkeypatch.setitem(sys.modules, "policyengine_us", release)
    captured = measure.Captured()
    measure.build_simulation(captured)
    withheld = neutralized.split("([")[0] + "(withheld) will be ignored."
    assert captured.messages == [
        f"policyengine_core: {withheld}",
        f"root: {unknown}",
        f"warning: Warning: {withheld}",
    ]
    assert measure.loader_message(unknown) == unknown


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


@pytest.mark.parametrize("kind", ("measure", "score"))
def test_provenance_check_reports_fresh_and_stale_results(kind, tmp_path):
    for folder in (".github", "envs", "scripts", "results"):
        shutil.copytree(ROOT / folder, tmp_path / folder)
    command = [sys.executable, "scripts/provenance.py", "check", kind]
    record = tmp_path / provenance.KINDS[kind]["record"]

    fresh = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert fresh.returncode == 0, fresh.stderr
    assert fresh.stdout == "stale=false\n"

    record.unlink()
    stale = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert stale.returncode == 0, stale.stderr
    assert stale.stdout == "stale=true\n"

    record.write_text("{")
    failed = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert failed.returncode != 0
    assert failed.stdout == ""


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


def mark_known_failure(request, reason, failure=pytest.fail.Exception):
    request.applymarker(pytest.mark.xfail(strict=True, reason=reason, raises=failure))


@pytest.mark.parametrize(
    "case",
    (
        "datetime-ns", "datetime-outside-python", "duration", "duration-nat",
        "duration-object", "duration-ns-object", "nullable-float32", "series-float32",
        "scalar-int", "scalar-float", "matrix-int", "empty-matrix-float", "masked-int",
    ),
)
def test_integer_ids_refuses_invalid_row_vectors(case, request):
    import numpy as np
    import pandas as pd

    inputs = {
        "datetime-ns": lambda: np.array([0], dtype="datetime64[ns]"),
        "datetime-outside-python": lambda: np.array(["0000-12-31"], dtype="datetime64[D]"),
        "duration": lambda: np.array([0], dtype="timedelta64[D]"),
        "duration-nat": lambda: np.array(["NaT"], dtype="timedelta64[D]"),
        "duration-object": lambda: np.array([np.timedelta64(0, "D")], dtype=object),
        "duration-ns-object": lambda: [np.timedelta64(0, "ns")],
        "nullable-float32": lambda: pd.array([2**24], dtype="Float32"),
        "series-float32": lambda: pd.Series([2**24], dtype="Float32"),
        "scalar-int": lambda: np.array(0),
        "scalar-float": lambda: np.array(0.0),
        "matrix-int": lambda: np.array([[0]]),
        "empty-matrix-float": lambda: np.empty((0, 1)),
        "masked-int": lambda: np.ma.array([0], mask=[True]),
    }
    ids = inputs[case]()
    failure = TypeError if case in ("duration-object", "scalar-float") else pytest.fail.Exception
    mark_known_failure(request, "integer_ids accepts invalid IDs or leaks a conversion error", failure)
    with pytest.raises(measure.Refusal):
        measure.integer_ids(ids, "stored")


@pytest.mark.parametrize("case", ("fraction", "underflow", "int64-overflow", "int64-underflow"))
def test_longdouble_ids_are_validated_at_their_original_precision(case, request):
    import numpy as np

    zero, one = np.longdouble(0), np.longdouble(1)
    values = {
        "fraction": lambda: np.nextafter(one, zero),
        "underflow": lambda: np.nextafter(zero, one),
        "int64-overflow": lambda: np.longdouble(2**63),
        "int64-underflow": lambda: np.longdouble(str(-(2**63) - 1)),
    }
    ids = np.array([values[case]()])
    if np.finfo(np.longdouble).nmant > 53:
        failure = OverflowError if case.startswith("int64-") else pytest.fail.Exception
        mark_known_failure(request, "ID validation rounds longdouble through float", failure)
    with pytest.raises(measure.Refusal):
        measure.integer_ids(ids, "stored")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="join_checks suppresses set and order flags when IDs repeat")
@pytest.mark.parametrize("simulation, same_order", [([0], False), ([0, 0], True)])
def test_join_flags_report_set_and_order_independently(simulation, same_order):
    assert measure.join_checks(simulation, [0, 0]) == {
        "stored_ids_unique": False,
        "simulation_ids_unique": len(simulation) == 1,
        "same_id_sets": True,
        "same_row_order": same_order,
    }


@pytest.mark.parametrize("helper", ("join_checks", "align_by_id", "checked_join", "modeled_ids_rows_that_differ"))
@pytest.mark.parametrize("case", ("scalar", "matrix"))
@pytest.mark.parametrize("side", ("both", "first", "second"))
def test_join_helpers_refuse_invalid_id_shapes(helper, case, side, request):
    import numpy as np

    if case == "scalar":
        valid, invalid = [0], np.array(0)
        failure = TypeError
    else:
        valid, invalid = [], np.empty((0, 1), dtype="int64")
        failure = pytest.fail.Exception
        if helper in ("align_by_id", "checked_join"):
            failure = ValueError if side == "both" else AssertionError

    first = valid if side == "second" else invalid
    second = valid if side == "first" else invalid
    values = [0] * len(valid)
    extras = {"align_by_id": (values,), "checked_join": ({"age": values}, {"age": values})}
    join = getattr(measure, helper)
    mark_known_failure(request, "the join helpers do not validate the shape of both ID vectors", failure)
    with pytest.raises(measure.Refusal, match="one-dimensional"):
        join(first, second, *extras.get(helper, ()))


def test_modeled_id_comparison_requires_one_id_on_each_row(request):
    import numpy as np

    modeled = np.empty((1, 0), dtype="int64")
    mark_known_failure(request, "empty inner dimensions can compare as if every modeled ID matched")
    with pytest.raises(measure.Refusal):
        measure.modeled_ids_rows_that_differ([0], modeled)


@pytest.mark.parametrize(
    "stored_values, expected, failure",
    [
        ([0, ""], ["", 0], AssertionError),
        ([2**53 + 1, 0.0], [0.0, 2**53 + 1], AssertionError),
        ([[], [0]], [[0], []], ValueError),
    ],
)
def test_alignment_preserves_each_stored_value(stored_values, expected, failure, request):
    mark_known_failure(request, "alignment coerces the source column before selecting rows", failure)
    assert measure.align_by_id([1, 0], [0, 1], stored_values).tolist() == expected


def test_alignment_preserves_a_masked_stored_value(request):
    import numpy as np

    value = np.ma.array([0], mask=[True])
    mark_known_failure(request, "alignment drops the mask from stored values", AssertionError)
    assert measure.align_by_id([0], [0], value)[0] is np.ma.masked


def test_alignment_refuses_a_scalar_value_column(request):
    import numpy as np

    value = np.array(0)
    mark_known_failure(request, "alignment measures the length of a scalar array", TypeError)
    with pytest.raises(measure.Refusal):
        measure.align_by_id([0], [0], value)


@pytest.mark.parametrize(
    "case", ("int-float", "mixed-list", "scalar", "matrix", "no-cells-on-row", "array-cell", "missing", "masked", "duration")
)
@pytest.mark.parametrize("stored_side", (False, True))
def test_checked_join_requires_equal_scalar_values_on_every_row(case, stored_side, request):
    import numpy as np
    import pandas as pd

    def object_column_with_array_cell():
        column = np.empty(1, dtype=object)
        column[0] = np.array([0])
        return column

    cases = {
        "int-float": lambda: (np.array([2**53 + 1], dtype="int64"), np.array([float(2**53)])),
        "mixed-list": lambda: ([0, ""], ["0", ""]),
        "scalar": lambda: (np.array(0), [0]),
        "matrix": lambda: (np.array([[0]]), [0]),
        "no-cells-on-row": lambda: (np.empty((1, 0), dtype="int64"), [0]),
        "array-cell": lambda: (object_column_with_array_cell(), [0]),
        "missing": lambda: ([pd.NA], [0]),
        "masked": lambda: (np.ma.array([0], mask=[True]), [0]),
        "duration": lambda: (np.array([0], dtype="timedelta64[D]"), [0]),
    }
    columns = cases[case]()
    stored, simulated = columns if stored_side else columns[::-1]
    ids = [0, 1] if case == "mixed-list" else [0]
    failure = TypeError if case in ("scalar", "missing") else pytest.fail.Exception
    mark_known_failure(request, "check-column comparison can coerce, broadcast, or raise outside Refusal", failure)
    with pytest.raises(measure.Refusal):
        measure.checked_join(ids, ids, {"age": stored}, {"age": simulated})


def test_checked_join_refuses_pd_na_on_both_sides(request):
    import pandas as pd

    column = {"age": [pd.NA]}
    mark_known_failure(request, "comparing pd.NA check values raises outside Refusal", TypeError)
    with pytest.raises(measure.Refusal):
        measure.checked_join([0], [0], column, column)


@pytest.mark.parametrize("case", ("scalar", "matrix", "array-cell", "ambiguous-cell", "signaling-nan"))
def test_draw_rejects_invalid_values_and_shapes(case, request):
    from decimal import Decimal, InvalidOperation

    import numpy as np

    draws = {
        "scalar": lambda: np.array(0),
        "matrix": lambda: np.array([[0]]),
        "array-cell": lambda: [np.array([0])],
        "ambiguous-cell": lambda: [np.array([0, 0])],
        "signaling-nan": lambda: [Decimal("sNaN")],
    }
    draw = draws[case]()
    errors = {"matrix": ValueError, "ambiguous-cell": ValueError, "signaling-nan": InvalidOperation}
    mark_known_failure(
        request, "draw validation accepts nonscalar cells or raises outside Refusal",
        errors.get(case, pytest.fail.Exception),
    )
    with pytest.raises(measure.Refusal):
        measure.boolean_draw(draw)


@pytest.mark.parametrize("near_one", (False, True))
def test_draw_does_not_round_extended_precision_values(near_one, request):
    import numpy as np

    zero, one = np.longdouble(0), np.longdouble(1)
    value = np.nextafter(one, zero) if near_one else np.nextafter(zero, one)
    if np.finfo(np.longdouble).nmant > 53:
        mark_known_failure(request, "pandas infers float64 from a longdouble list")
    with pytest.raises(measure.Refusal):
        measure.boolean_draw([value])


def test_join_checks_equal_values_across_dtypes_and_refuses_nan_on_both_sides():
    import numpy as np

    ids = [0]
    stored = {"age": np.array([1], dtype="int64")}
    simulated = {"age": np.array([1.0], dtype="float64")}
    assert measure.checked_join(ids, ids, stored, simulated)["check_column_rows_that_differ"] == {"age": 0}
    with pytest.raises(measure.Refusal, match="for 1 people"):
        measure.checked_join(ids, ids, {"age": np.array([np.nan], dtype="float32")}, {"age": [np.nan]})


@pytest.mark.parametrize("bad_column", ([], [0, 0]))
@pytest.mark.parametrize("stored_side", (False, True))
def test_check_columns_must_have_the_same_length_as_the_ids(bad_column, stored_side):
    columns = ({"age": [0]}, {"age": bad_column})
    with pytest.raises(measure.Refusal, match="length"):
        measure.checked_join([0], [0], *(columns[::-1] if stored_side else columns))
