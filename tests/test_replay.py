"""Tests of the defect replay (scripts/replay.py, .github/workflows/replay.yml).

On synthetic data only:

- The column reader gives what pandas gives, column for column, on fixed- and
  table-format files with mixed dtypes and missing values, whatever the slab
  size and row selection; an object block's size read from metadata is its
  pickle's length, and the reader refuses a block over the limit unread. The
  reader check reads only the requested columns through pandas and records
  no row position, and ``write`` refuses a payload that could carry one.
- The composition rule matches a direct per-unit loop (a hypothesis
  property), and the subset closure splits no group. With no failing unit,
  the SPM refusal builds no failing subset and still builds the control.
- The combine turns part files into three defect tables of five rows each,
  and each answer follows from the counts it quotes. A crash in measure.py
  or in the national model reaches the table as a crash, not a refusal.

On the committed files:

- Every locked version is the sim-api executor lock's, except policyengine
  6.2.5 in the control; the environment files pin the shipped runtime; the
  two policyengine locks differ in policyengine only.
- The workflow runs the jobs JOBS names, one per file, at the Microcosm
  commit replay.py pins, and the replay's code list covers its environments
  and workflow.

Result tests (``test_recorded_*``) fail until someone records a Replay run
with ``python scripts/provenance.py record replay --run <id>``.
"""

import ast
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import provenance  # noqa: E402
import replay  # noqa: E402
from rules import stamped_by_one_run  # noqa: E402

ENV_DIR = ROOT / "envs" / "replay"
WORKFLOW = (ROOT / ".github" / "workflows" / "replay.yml").read_text()
RESULTS = ROOT / "results" / "replay"


# ---------------------------------------------------------------------------
# Synthetic files


def synthetic_frames(n: int, seed: int) -> dict[str, pd.DataFrame]:
    """A small US-shaped H5's tables, every value random."""
    rng = np.random.default_rng(seed)
    age = rng.integers(0, 90, n).astype(float)
    age[rng.random(n) < 0.1] = np.nan
    channel = rng.choice(["acs_2024_1yr", "cps_asec_2024", "puf_2024"], n).astype(object)
    channel[rng.random(n) < 0.1] = None
    county = rng.choice(["06037", "36061"], n).astype(object)
    county[rng.random(n) < 0.2] = None
    wic = pd.Series(rng.random(n) < 0.3, dtype=object)
    wic[rng.random(n) < 0.3] = pd.NA
    person = pd.DataFrame(
        {
            "person_id": np.arange(1, n + 1, dtype=np.int64),
            "person_household_id": rng.integers(1, max(2, n // 2), n).astype(np.int64),
            "person_spm_unit_id": rng.integers(1, max(2, n // 2), n).astype(np.int64),
            "age": age,
            "employment_income": rng.uniform(0, 1e5, n),
            "hours_worked": rng.integers(0, 60, n).astype(np.int32),
            "is_household_head": rng.random(n) < 0.4,
            "is_disabled": rng.random(n) < 0.1,
            # A pandas 3 ``str`` column: a 1-D block with value_type "str".
            "person_support_channel": pd.array(channel, dtype="str"),
            # Strings in an object block: pandas infers the dtype on read.
            "county_label": pd.Series(county, dtype=object),
            # Booleans and missing values: an object block, no value_type.
            "would_claim_wic": wic,
        }
    )
    household = pd.DataFrame(
        {
            "household_id": np.arange(1, n + 1, dtype=np.int64),
            "household_weight": rng.uniform(1, 100, n),
            "state_code": pd.array(rng.choice(["CA", "NY"], n), dtype="str"),
        }
    )
    return {"person": person, "household": household}


def write_h5(path: Path, frames: dict, fmt: str) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pd.HDFStore(str(path), "w") as store:
            for key, frame in frames.items():
                if fmt == "table":
                    frame = frame.copy()
                    # Table format cannot store Booleans mixed with missing
                    # values, or strings in an object block.
                    if "would_claim_wic" in frame:
                        frame["would_claim_wic"] = frame["would_claim_wic"].fillna(False).astype(bool)
                    if "county_label" in frame:
                        frame["county_label"] = frame["county_label"].astype("str")
                    store.put(key, frame, format="table", data_columns=True)
                else:
                    store.put(key, frame, format="fixed")
            store.put("_time_period", pd.Series([2024]), format="table")


def stored(path: Path, key: str) -> pd.DataFrame:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pd.read_hdf(str(path), key).reset_index(drop=True)


def assert_same(mine: pd.DataFrame, theirs: pd.DataFrame, columns) -> None:
    assert list(mine.columns) == list(columns)
    for column in columns:
        pd.testing.assert_series_equal(mine[column], theirs[column].reset_index(drop=True), check_names=False)


def us_frames(n_households: int, failing_every: int, seed: int = 0) -> dict[str, pd.DataFrame]:
    """Six consistent entity tables; every ``failing_every``-th household's
    SPM unit has no classified adult (no one 18 or over, no head aged 15+)."""
    rng = np.random.default_rng(seed)
    persons = []
    for h in range(1, n_households + 1):
        fails = h % failing_every == 0
        for k in range(int(rng.integers(1, 4))):
            age = float(rng.integers(0, 15)) if fails else float(40 if k == 0 else rng.integers(0, 80))
            persons.append(
                {
                    "person_household_id": h,
                    "person_tax_unit_id": h,
                    "person_spm_unit_id": h,
                    "person_family_id": h,
                    "age": age,
                    "is_household_head": k == 0,
                }
            )
    person = pd.DataFrame(persons)
    person.insert(0, "person_id", np.arange(1, len(person) + 1))
    person["person_marital_unit_id"] = person["person_id"]
    person["person_support_channel"] = pd.array(np.where(np.arange(len(person)) % 2, "acs_2024_1yr", "cps_asec_2024"), dtype="str")
    ids = np.arange(1, n_households + 1)
    return {
        "person": person,
        "household": pd.DataFrame({"household_id": ids, "household_weight": rng.uniform(1, 100, n_households)}),
        "tax_unit": pd.DataFrame({"tax_unit_id": ids}),
        "spm_unit": pd.DataFrame({"spm_unit_id": ids}),
        "family": pd.DataFrame({"family_id": ids}),
        "marital_unit": pd.DataFrame({"marital_unit_id": person["person_id"].to_numpy()}),
    }


@pytest.fixture(scope="module", params=["fixed", "table"])
def synthetic(request, tmp_path_factory):
    path = tmp_path_factory.mktemp(request.param) / f"{request.param}.h5"
    write_h5(path, synthetic_frames(37, seed=3), request.param)
    return request.param, path


# ---------------------------------------------------------------------------
# HDF layout and the column reader


def test_layout_names_each_block_kind(synthetic):
    fmt, path = synthetic
    layout = replay.h5_layout(path)
    assert layout["person"]["format"] == fmt
    assert layout["person"]["rows"] == 37
    assert layout["_time_period"]["format"] == "series_table"
    kinds = replay.column_kinds(layout["person"])
    if fmt == "fixed":
        assert kinds["would_claim_wic"] == "object:object"
        assert kinds["county_label"] == "object:object"
        assert kinds["person_support_channel"] == "object:str"
        assert kinds["is_household_head"] == "bool"
        assert kinds["age"] == "float64"
        assert kinds["hours_worked"] == "int32"
    else:
        assert kinds["would_claim_wic"] == "bool"
        assert kinds["age"] == "float64"


def test_reader_gives_what_pandas_gives(synthetic):
    _, path = synthetic
    layout = replay.h5_layout(path)
    for key in ("person", "household"):
        columns = layout[key]["columns"]
        theirs = stored(path, key)
        for slab in (8, 64, replay.SLAB_BYTES):
            assert_same(replay.read_columns(path, key, columns, layout=layout[key], slab_bytes=slab), theirs, columns)
        rows = np.array([0, 1, 5, 17, len(theirs) - 1])
        assert_same(
            replay.read_columns(path, key, columns, rows=rows, layout=layout[key], slab_bytes=40),
            theirs.iloc[rows],
            columns,
        )


def test_reader_reads_only_the_columns_asked_for(synthetic):
    _, path = synthetic
    frame = replay.read_columns(path, "person", ["would_claim_wic", "person_support_channel"])
    theirs = stored(path, "person")
    assert_same(frame, theirs, ["would_claim_wic", "person_support_channel"])
    with pytest.raises(replay.StoredLayoutError, match="not stored"):
        replay.read_columns(path, "person", ["no_such_column"])


def test_reader_index_is_the_stored_index(synthetic):
    _, path = synthetic
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        index = pd.read_hdf(str(path), "person").index.to_numpy()
    assert (replay.read_index(path, "person") == index).all()
    assert (replay.read_index(path, "person", rows=[2, 4]) == index[[2, 4]]).all()


@settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(
    n=st.integers(1, 60),
    seed=st.integers(0, 10_000),
    fmt=st.sampled_from(["fixed", "table"]),
    slab=st.integers(1, 4096),
    data=st.data(),
)
def test_reader_property(n, seed, fmt, slab, data):
    frames = synthetic_frames(n, seed)
    columns = data.draw(st.lists(st.sampled_from(list(frames["person"].columns)), min_size=1, unique=True))
    rows = data.draw(st.none() | st.lists(st.integers(0, n - 1), min_size=1, unique=True).map(sorted))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "f.h5"
        write_h5(path, frames, fmt)
        theirs = stored(path, "person")
        mine = replay.read_columns(path, "person", columns, rows=rows, slab_bytes=slab)
        assert_same(mine, theirs if rows is None else theirs.iloc[rows], columns)


def test_object_block_size_is_its_pickles_length(tmp_path):
    import h5py

    path = tmp_path / "f.h5"
    write_h5(path, synthetic_frames(50, seed=1), "fixed")
    layout = replay.h5_layout(path)["person"]
    objects = [block for block in layout["blocks"] if block["kind"] == "object"]
    assert objects
    with h5py.File(path, "r") as h5:
        for block in objects:
            assert block["pickle_bytes"] == len(h5["person"][f"block{block['block']}_values"][0])
    smallest = min(block["pickle_bytes"] for block in objects)
    with pytest.raises(replay.StoredLayoutError, match="over the"):
        replay.read_columns(path, "person", ["would_claim_wic"], layout=layout, max_object_bytes=smallest - 1)


def test_reader_check_reads_only_the_columns_asked_for(synthetic, monkeypatch):
    # pandas reads the two columns' blocks (fixed) or fields (table), never
    # the whole table, and the check agrees column for column.
    fmt, path = synthetic
    layout = replay.h5_layout(path)["person"]
    columns = ["would_claim_wic", "person_support_channel"]
    frame = replay.read_columns(path, "person", columns, layout=layout)
    reads = []
    import tables

    real_read = tables.Table.read

    def counting_read(self, start=None, stop=None, *args, **kwargs):
        reads.append((start, stop))
        return real_read(self, start, stop, *args, **kwargs)

    monkeypatch.setattr(tables.Table, "read", counting_read)
    for slab in (8 * layout.get("row_bytes", 8), replay.SLAB_BYTES):
        reads.clear()
        check = replay.reader_check(path, "person", layout, columns, frame, slab_bytes=slab)
        assert check["equal"], check
        assert set(check["columns"]) == set(columns)
        assert all(entry["rows_compared"] == layout["rows"] for entry in check["columns"].values())
        assert replay.record_level_paths(check) == []
        if fmt == "table":
            # PyTables reads whole rows, one slab at a time: never more rows
            # than a slab holds.
            step = replay._slab_rows(layout["row_bytes"], slab)
            assert reads and all(stop - start <= step for start, stop in reads), (step, reads)
    if fmt == "fixed":
        blocks = {replay.column_locations(layout, [c])[c]["block"] for c in columns}
        assert {entry["pandas_read"].split(" (")[0] for entry in check["columns"].values()} == {f"read_array of block {b}" for b in blocks}


def test_reader_check_finds_a_difference(synthetic):
    _, path = synthetic
    layout = replay.h5_layout(path)["person"]
    columns = ["age", "would_claim_wic"]
    frame = replay.read_columns(path, "person", columns, layout=layout)
    frame.loc[3, "age"] = 1234.5
    check = replay.reader_check(path, "person", layout, columns, frame, slab_bytes=64)
    assert not check["equal"]
    assert not check["columns"]["age"]["equal"] and check["columns"]["would_claim_wic"]["equal"]


def test_record_level_paths_flag_row_positions_and_long_number_lists():
    clean = {"rows": 10, "shape": [10, 3], "names": ["a"] * 40, "where": {"x": {"block": 1, "position": 2}}}
    assert replay.record_level_paths(clean) == []
    # The old reader check's windows placed the first missing value.
    windows = {"reader_check": {"windows": [{"start": 10123, "stop": 110123}]}}
    assert replay.record_level_paths(windows) == ["$.reader_check.windows[0].start", "$.reader_check.windows[0].stop"]
    ids = {"failing": list(range(17))}
    assert replay.record_level_paths(ids) == ["$.failing (17 numbers)"]
    assert replay.record_level_paths({"flags": [True] * 40}) == []


def test_write_refuses_record_level_values(tmp_path):
    with pytest.raises(SystemExit, match="record-level"):
        replay.write(tmp_path / "x.json", {"ids": list(range(100))})
    assert not (tmp_path / "x.json").exists()
    replay.write(tmp_path / "y.json", {"rows": 100})
    assert json.loads((tmp_path / "y.json").read_text()) == {"rows": 100}


def test_layout_summary_lists_no_wide_block(tmp_path):
    path = tmp_path / "f.h5"
    write_h5(path, synthetic_frames(20, seed=2), "fixed")
    summary = replay.layout_summary(replay.h5_layout(path))
    person = summary["person"]
    assert person["format"] == "fixed" and person["rows"] == 20
    for block in person["blocks"]:
        assert ("only_item" in block) == (block["items"] == 1)
    assert json.dumps(summary)


def test_nulls_by_label_counts_rows_and_nulls():
    isna = [True, False, True, True, False]
    labels = pd.Series(["a", "b", None, "a", "a"], dtype=object)
    assert replay.nulls_by_label(isna, labels) == {
        "<missing>": {"rows": 1, "nulls": 1},
        "a": {"rows": 3, "nulls": 2},
        "b": {"rows": 1, "nulls": 0},
    }


def test_value_types_split_present_and_missing():
    series = pd.Series([True, pd.NA, False, None], dtype=object)
    assert replay.value_types(series) == {
        "present": {"bool": 2},
        "missing": {"NAType": 1, "NoneType": 1},
    }


# ---------------------------------------------------------------------------
# The composition rule


def test_adult_test_follows_spm_calculator():
    age = [14.9, 15, 17, 18, 18, np.nan, 40]
    role = [True, True, False, False, True, True, False]
    assert replay.classified_adults(age, role).tolist() == [False, True, False, True, True, False, True]
    assert replay.fallback_role([True, False, False], [False, True, False]).tolist() == [True, True, False]
    assert replay.fallback_role([True, False]).tolist() == [True, False]


def test_known_composition_counts():
    #        unit 1: two children under 15     -> no adult, oldest under 15
    #        unit 2: a 16-year-old head        -> adult
    #        unit 3: a 16-year-old, no role    -> no adult, oldest 16
    #        unit 4: an adult and a child      -> adult
    #        unit 5: one person, age missing   -> no adult, all ages missing
    units = [1, 1, 2, 3, 4, 4, 5]
    age = [4, 9, 16, 16, 40, 3, np.nan]
    role = [False, False, True, False, False, False, False]
    counts = replay.composition_counts(units, age, role)
    assert counts["units"] == 5
    assert counts["units_without_adult"] == 3
    assert counts["units_without_adult_oldest_under_15"] == 1
    assert counts["units_without_adult_with_a_member_aged_15_to_17"] == 1
    assert counts["units_without_adult_all_ages_missing"] == 1
    assert counts["units_oldest_under_15"] == 1
    assert counts["units_without_adult_by_size"] == {"1": 2, "2": 1}
    assert replay.failing_unit_ids(units, age, role).tolist() == [1, 3, 5]


people = st.lists(
    st.tuples(
        st.integers(0, 12),
        st.one_of(st.floats(0, 90, allow_nan=False), st.just(float("nan")), st.sampled_from([14.999, 15.0, 17.999, 18.0])),
        st.booleans(),
    ),
    min_size=1,
    max_size=80,
)


@settings(max_examples=300, deadline=None)
@given(people)
def test_composition_matches_a_per_unit_loop(rows):
    units, age, role = (list(column) for column in zip(*rows))
    by_unit: dict[int, list] = {}
    for unit, a, r in rows:
        by_unit.setdefault(unit, []).append((a, r))
    expected_failing = []
    under_15 = 0
    oldest_under_15 = 0
    for unit in sorted(by_unit):
        adults = sum(1 for a, r in by_unit[unit] if a == a and (a >= 18 or (a >= 15 and r)))
        known = [a for a, _ in by_unit[unit] if a == a]
        oldest = max(known) if known else None
        if oldest is not None and oldest < 15:
            oldest_under_15 += 1
        if adults == 0:
            expected_failing.append(unit)
            if oldest is not None and oldest < 15:
                under_15 += 1
    counts = replay.composition_counts(units, age, role)
    assert counts["units"] == len(by_unit)
    assert counts["units_without_adult"] == len(expected_failing)
    assert counts["units_without_adult_oldest_under_15"] == under_15
    assert counts["units_oldest_under_15"] == oldest_under_15
    assert replay.failing_unit_ids(units, age, role).tolist() == expected_failing


def test_rule_is_the_installed_spm_calculators():
    pytest.importorskip("spm_calculator")
    check = replay.spm_source_check()
    assert all(check["found"].values()), check["found"]
    # spm-calculator 1.0.0's bytes, and the lines the brief cites
    # (policyengine_adapter.py:353-362).
    assert check["file_sha256"] == replay.SPM_ADAPTER_SHA256 and check["file_is_pinned"]
    assert check["lines"]["spm_measurement_adults"] == 353
    assert check["lines"]["adults_formula"] == 362
    assert replay.source_check_failures(check) == []


def test_source_check_failures_name_each_problem():
    check = {
        "file": "spm_calculator/policyengine_adapter.py",
        "file_sha256": "0" * 64,
        "file_is_pinned": False,
        "found": {"adults": True, "role_fallback": False, "refusal": True},
        "lines": {"spm_measurement_adults": 353, "adults_formula": 400},
    }
    failures = replay.source_check_failures(check)
    assert len(failures) == 3
    assert "expected " + replay.SPM_ADAPTER_SHA256 in failures[0]
    assert "role_fallback" in failures[1]
    assert "'adults_formula': 400" in failures[2]
    pinned = {**check, "file_is_pinned": True, "found": dict.fromkeys(check["found"], True), "lines": dict(replay.SPM_RULE_LINES)}
    assert replay.source_check_failures(pinned) == []


# ---------------------------------------------------------------------------
# Subsets


@settings(max_examples=200, deadline=None)
@given(
    st.lists(st.tuples(st.integers(1, 15), st.integers(1, 10), st.integers(1, 10)), min_size=1, max_size=60),
    st.data(),
)
def test_closure_splits_no_group(persons, data):
    household = np.array([p[0] for p in persons])
    groups = {"spm_unit": np.array([p[1] for p in persons]), "tax_unit": np.array([p[2] for p in persons])}
    start = data.draw(st.lists(st.sampled_from(sorted(set(household.tolist()))), min_size=1, unique=True))
    selected, rounds = replay.household_closure(household, groups, start)
    assert set(start) <= set(selected.tolist())
    members = np.isin(household, selected)
    for ids in groups.values():
        touched = np.isin(ids, ids[members])
        assert members[touched].all(), "a group is split"
    again, _ = replay.household_closure(household, groups, selected)
    assert again.tolist() == selected.tolist()
    assert rounds >= 1


def test_spread_takes_evenly_spaced_values():
    values = np.arange(100, 200)
    assert replay.spread(values, 5).tolist() == [100, 125, 150, 174, 199]
    assert replay.spread(values[:3], 5).tolist() == [100, 101, 102]


def test_subset_pools_draw_a_control_with_no_failing_household():
    many, few, none = np.arange(1000), np.arange(7), np.arange(0)
    sizes = lambda pools: {name: k for name, (_, k, _) in pools.items()}  # noqa: E731
    assert sizes(replay.subset_pools(many, many)) == {"failing": replay.SUBSET_HOUSEHOLDS, "control": replay.SUBSET_HOUSEHOLDS}
    # The control matches a smaller failing subset's size.
    assert sizes(replay.subset_pools(few, many)) == {"failing": 7, "control": 7}
    # With no failing household the control still draws SUBSET_HOUSEHOLDS.
    assert sizes(replay.subset_pools(none, many)) == {"failing": 0, "control": replay.SUBSET_HOUSEHOLDS}
    assert sizes(replay.subset_pools(many, none)) == {"failing": replay.SUBSET_HOUSEHOLDS, "control": 0}


def fake_model(path, years=(replay.SPM_PERIOD, 2024)):
    """run_model's shape, without the model: what a test may run locally."""
    return {"threshold": {str(year): {"raised": False, "units": 1, "finite": 1} for year in years}, "model_units_without_adult": {}}


@pytest.mark.parametrize("failing_every, failing", [(10**6, False), (4, True)])
def test_spm_refusal_builds_whole_household_subsets(tmp_path, monkeypatch, failing_every, failing):
    path = tmp_path / "regional.h5"
    write_h5(path, us_frames(40, failing_every), "fixed")
    monkeypatch.setattr(replay, "run_model", fake_model)
    result = replay.part_spm_refusal(path, "regional", tmp_path / "work")
    assert result["subset_files_deleted"] and not (tmp_path / "work").exists()
    assert result["units_without_adult_in_file"] == (10 if failing else 0)
    control = result["subsets"]["control"]
    assert control["units_without_adult_by_rule"] == 0
    assert control["written"]["same_columns_in_same_order"] and not control["written"]["columns_stored_differently"]
    if failing:
        assert result["subsets"]["failing"]["units_without_adult_by_rule"] == 10
        assert result["subset_households"] == {"failing": 10, "control": 10}
        assert result["subsets_not_built"] == {}
    else:
        # No failing unit: the failing subset is not built, the control is.
        assert result["subsets"]["failing"] is None
        assert result["subsets_not_built"] == {"failing": "no SPM unit lacks a classified adult"}
        assert result["subset_households"] == {"failing": 0, "control": 40}
        assert control["households"] == 40
    assert replay.record_level_paths(result) == []


def test_national_model_is_skipped_when_memory_is_short(tmp_path, monkeypatch):
    monkeypatch.setattr(replay, "available_memory_kb", lambda: 1 << 20)
    result = replay.national_model(tmp_path / "national.h5", tmp_path / "work")
    assert result["ran"] is False and "MemAvailable is 1,048,576 kB" in result["skipped"]
    assert result["memory"] == {"available_kb": 1 << 20, "required_kb": replay.NATIONAL_MODEL_MIN_AVAILABLE_KB}


def test_a_killed_model_child_is_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(
        replay.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a[0], -9, stdout="", stderr="")
    )
    result = replay.run_model_in_child(tmp_path / "national.h5", tmp_path / "work")
    assert result == {
        "ran": False,
        "returncode": -9,
        "killed_by_signal": 9,
        "stderr_last_line": "(no stderr; exit -9)",
        "seconds": result["seconds"],
    }


def test_available_memory_reads_meminfo(tmp_path):
    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemTotal:       16384000 kB\nMemFree:         1000 kB\nMemAvailable:   12345678 kB\n")
    assert replay.available_memory_kb(meminfo) == 12345678
    assert replay.available_memory_kb(tmp_path / "absent") is None


def test_wic_pair_records_a_killed_and_a_refusing_measure(tmp_path, monkeypatch):
    # A stand-in measure.py: wic_loaded kills itself (as the kernel does for
    # memory), wic_stored refuses as measure.py does, through SystemExit.
    scripts = tmp_path / "root" / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "measure.py").write_text(
        "import os, signal, sys\n"
        "if sys.argv[sys.argv.index('--part') + 1] == 'wic_loaded':\n"
        "    os.kill(os.getpid(), signal.SIGKILL)\n"
        "raise SystemExit('this release has no takes_up_wic_if_eligible input')\n"
    )
    monkeypatch.setattr(replay, "ROOT", tmp_path / "root")
    result = replay.part_wic_pair(tmp_path / "national.h5", "national", tmp_path / "out" / "parts")
    loaded, stored = result["parts"]["wic_loaded"], result["parts"]["wic_stored"]
    assert (loaded["returncode"], loaded["outcome"], loaded["reason"]) == (-9, "crashed", "(no stderr; exit -9)")
    assert (stored["returncode"], stored["outcome"], stored["reason"]) == (1, "refused", "this release has no takes_up_wic_if_eligible input")
    assert "difference" not in result


def test_exit_outcomes_tell_a_refusal_from_a_crash():
    assert replay.exit_outcome(0, "") == "ran"
    assert replay.exit_outcome(1, "warning: x\nthis release has no takes_up_wic_if_eligible input\n") == "refused"
    assert replay.exit_outcome(1, "Traceback (most recent call last):\n  ...\nMemoryError: Unable to allocate 1.2 GiB\n") == "crashed"
    assert replay.exit_outcome(-9, "") == "crashed"
    assert replay.exit_outcome(1, "") == "crashed"
    assert replay.last_line("a\nb\n\n", 1) == "b"
    assert replay.last_line("", -9) == "(no stderr; exit -9)"
    assert replay.last_line(None, 137) == "(no stderr; exit 137)"


# ---------------------------------------------------------------------------
# Loading the register


def test_register_is_loaded_by_path_only_with_the_pinned_bytes(tmp_path, monkeypatch):
    source = b"from dataclasses import dataclass\n\n@dataclass(frozen=True)\nclass Engine:\n    label: str\n"
    path = tmp_path / replay.REGISTER_PATH
    path.parent.mkdir(parents=True)
    path.write_bytes(source)
    with pytest.raises(SystemExit, match="expected"):
        replay.load_register(tmp_path)
    # With its own hash pinned, the module loads: @dataclass finds it in
    # sys.modules.
    monkeypatch.setattr(replay, "REGISTER_FILE_SHA256", hashlib.sha256(source).hexdigest())
    module = replay.load_register(tmp_path)
    assert module.Engine("x").label == "x"
    assert sys.modules[module.__name__] is module


def test_inventory_is_read_only_with_the_pinned_bytes(tmp_path, monkeypatch):
    source = json.dumps({"files": {"x": {"tables": {"person": ["age"]}}}}).encode()
    path = tmp_path / replay.INVENTORY_PATH
    path.parent.mkdir(parents=True)
    path.write_bytes(source)
    with pytest.raises(SystemExit, match="expected " + replay.INVENTORY_SHA256):
        replay.load_inventory(tmp_path)
    monkeypatch.setattr(replay, "INVENTORY_SHA256", hashlib.sha256(source).hexdigest())
    assert replay.load_inventory(tmp_path)["files"]["x"]["tables"] == {"person": ["age"]}


# ---------------------------------------------------------------------------
# The combine


CODE = {"scripts/replay.py": "0" * 64}
RUN = {"github_repository": provenance.REPOSITORY, "github_run_id": "1", "github_sha": "f" * 40}


def raised(message, code=None, kind="ValueError"):
    return {"raised": True, "exception_type": kind, "exception_module": "builtins", "code": code, "message": message}


def fake_parts(code=CODE) -> dict:
    """Part payloads in the shape each part writes, every value made up."""
    layout = {table: {"format": "table"} for table in replay.ENTITY_TABLES}
    register = {"microcosm_sha": replay.MICROCOSM_SHA, "file_sha256": replay.REGISTER_FILE_SHA256, "register_sha256": "e" * 64}
    out = {}
    for file_key, missing in (("national", []), ("regional", ["is_spm_independent_minor_role"])):
        out[("register", file_key, "engine-shipped")] = {
            "register": register,
            "verdict": {"passed": False, "refused": ["medicare_part_b_premiums", "would_claim_wic"]},
            "reverse_source_input_check": {
                "declared": ["is_spm_independent_minor_role"],
                "missing_from_person_table": missing,
                "passed": not missing,
            },
            "wic_under_its_live_name": {"refused": ["medicare_part_b_premiums"]},
            "engine_defines": {"would_claim_wic": False, "takes_up_wic_if_eligible": True},
            "layout": layout if file_key == "national" else {t: {"format": "fixed"} for t in replay.ENTITY_TABLES},
        }
        out[("wic_nulls", file_key, "engine-shipped")] = {
            "rows": 100,
            "nulls": 0 if file_key == "national" else 12,
            "nulls_on_acs_2024_1yr": 0 if file_key == "national" else 12,
            "nulls_elsewhere": 0,
        }
        regional = file_key == "regional"
        out[("spm_composition", file_key, "engine-shipped")] = {
            "units_without_adult": 7 if regional else 0,
            "units_without_adult_oldest_under_15": 3 if regional else 0,
            "units_without_adult_with_a_member_aged_15_to_17": 4 if regional else 0,
            "units_without_adult_all_ages_missing": 0,
        }
        for env in ("py-6.2.3", "py-6.2.5"):
            fails = file_key == "regional" and env == "py-6.2.3"
            out[("wic_mapping", file_key, env)] = {
                "outcome": raised(replay.CLAIMS["wic_message_6_2_3"])
                if fails
                else {
                    "raised": False,
                    "temporary_acs_wic_values": [{"cells_filled": 12}] if file_key == "regional" else [],
                }
            }
    computes = {"raised": False, "units": 9, "finite": 9}
    refusal = raised("SPM unit has no classified adult", code="SPM_COMPOSITION_REQUIRED", kind="SPMInputError")
    out[("spm_refusal", "regional", "engine-shipped")] = {
        "subsets": {
            "failing": {"households": 5, "model": {"threshold": {"2026": refusal}}},
            "control": {"households": 5, "model": {"threshold": {"2026": computes}}},
        },
        "subsets_not_built": {},
    }
    out[("spm_refusal", "national", "engine-shipped")] = {"subsets": None, "whole_file": {"ran": True, "threshold": {"2026": computes}}}
    out[("wic_pair", "national", "engine-shipped")] = {
        "parts": {
            "wic_loaded": {"returncode": 0, "outcome": "ran", "reason": None, "payload": {"wic_as_loaded": 4.0e9, "take_up_share_as_loaded": 0.05}, "stderr_tail": None},
            "wic_stored": {"returncode": 0, "outcome": "ran", "reason": None, "payload": {"wic_with_stored_draw": 5.0e9}, "stderr_tail": None},
        },
        "difference": -1.0e9,
    }
    for payload in out.values():
        payload.update({"run": RUN, "code_sha256": dict(code)})
    return out


def lay_out(folder: Path, parts: dict, prefix: str = "") -> None:
    for (part, file_key, env), payload in parts.items():
        path = folder / f"{prefix}{replay.job_name(file_key)}" / "parts" / replay.part_file(part, file_key, env)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload))


def answers(parts) -> dict[str, dict]:
    return {d["id"]: d for d in replay.summarize(parts)["defects"]}


def test_fake_parts_cover_every_expected_file():
    names = {f"{replay.job_name(f)}/parts/{replay.part_file(part, f, env)}" for (part, f, env) in fake_parts()}
    assert names == set(replay.expected_part_files())


def test_combine_writes_three_tables_of_five_rows(tmp_path):
    lay_out(tmp_path, fake_parts())
    log = tmp_path / "regional" / "logs" / replay.time_log_name("register", "engine-shipped")
    log.parent.mkdir(parents=True)
    log.write_text(
        "\tMaximum resident set size (kbytes): 204800\n"
        "\tElapsed (wall clock) time (h:mm:ss or m:ss): 1:02.50\n\tExit status: 0\n"
    )
    summary, markdown = replay.render(tmp_path)
    assert [d["id"] for d in summary["defects"]] == ["wic-pair", "regional-wic-nulls", "regional-spm-composition"]
    sections = markdown.split("\n## ")
    for defect in summary["defects"]:
        section = next(s for s in sections if s.startswith(defect["title"]))
        rows = [line for line in section.splitlines() if line.startswith("| ") and not line.startswith("| Check")]
        assert [row.split(" | ")[0].lstrip("| ") for row in rows] == [label for _, label in replay.ASPECTS]
    answer = {d["id"]: d["answer"] for d in summary["defects"]}
    assert answer["wic-pair"] == "The name rule catches it: it refuses `would_claim_wic` under 2.2.1."
    assert "retired name" in answer["regional-wic-nulls"] and "12 stored values are missing" in answer["regional-wic-nulls"]
    assert answer["regional-spm-composition"].startswith("The name rule misses it.")
    assert "`is_spm_independent_minor_role`" in answer["regional-spm-composition"]
    assert "of 7 units with no classified adult, 3 have no member aged 15 or over" in answer["regional-spm-composition"]
    assert answer["regional-spm-composition"].endswith("so supplying the role alone cannot clear those.")
    assert "SPM_COMPOSITION_REQUIRED" in summary["defects"][2]["real_code"]
    held = {claim["claim"]: claim["holds"] for claim in summary["claims"]}
    assert held["Regional file: SPM units with no classified adult"] is False  # 7, not 5,274
    assert held["policyengine 6.2.3 raises the quoted ValueError on the regional file"] is True
    assert summary["runner"] == [
        {"job": "regional", "env": "engine-shipped", "part": "register", "peak_rss_kb": 204800, "wall": "1:02.50", "exit_status": 0}
    ]
    assert "| regional | engine-shipped | register | 200 | 1:02.50 | 0 |" in markdown


def test_answer_when_the_role_could_clear_every_unit():
    parts = fake_parts()
    parts[("spm_composition", "regional", "engine-shipped")].update(
        units_without_adult=7,
        units_without_adult_oldest_under_15=0,
        units_without_adult_with_a_member_aged_15_to_17=7,
        units_without_adult_all_ages_missing=0,
    )
    answer = answers(parts)["regional-spm-composition"]["answer"]
    assert "cannot clear" not in answer
    assert answer.endswith(
        "The composition count finds 7 units with no classified adult, each with a member aged 15 to 17, "
        "so supplying the role could clear every one of them, and the reverse check names that column."
    )


def test_answer_counts_units_with_no_recorded_age():
    parts = fake_parts()
    parts[("spm_composition", "regional", "engine-shipped")].update(
        units_without_adult=7,
        units_without_adult_oldest_under_15=0,
        units_without_adult_with_a_member_aged_15_to_17=5,
        units_without_adult_all_ages_missing=2,
    )
    answer = answers(parts)["regional-spm-composition"]["answer"]
    assert "of 7 units with no classified adult, 2 have no recorded age, so supplying the role alone cannot clear those." in answer


def test_answer_when_no_unit_lacks_an_adult():
    parts = fake_parts()
    parts[("spm_composition", "regional", "engine-shipped")].update(
        units_without_adult=0,
        units_without_adult_oldest_under_15=0,
        units_without_adult_with_a_member_aged_15_to_17=0,
    )
    refusal = parts[("spm_refusal", "regional", "engine-shipped")]
    refusal["subsets"]["failing"] = None
    refusal["subsets_not_built"] = {"failing": "no SPM unit lacks a classified adult"}
    summary = replay.summarize(parts)
    defect = {d["id"]: d for d in summary["defects"]}["regional-spm-composition"]
    assert defect["answer"].endswith("Not reproduced: every SPM unit has a classified adult.")
    assert defect["real_code"].startswith("Failing subset: none, since no SPM unit lacks a classified adult. Control subset (5 households): computes")
    held = {claim["claim"]: (claim["measured"], claim["holds"]) for claim in summary["claims"]}
    assert held[f"2.2.1 refuses spm_unit_spm_threshold for {replay.SPM_PERIOD} with SPM_COMPOSITION_REQUIRED on the failing subset"] == (None, False)
    assert replay.render_markdown(summary)


def test_answer_when_the_name_rule_passes_the_wic_column():
    parts = fake_parts()
    parts[("register", "national", "engine-shipped")]["verdict"] = {"passed": True, "refused": []}
    assert answers(parts)["wic-pair"]["answer"] == (
        "The name rule misses it. Comparing WIC as loaded with WIC under the stored draw catches it: they differ by $1.00bn."
    )
    parts[("wic_pair", "national", "engine-shipped")]["difference"] = 0.0
    assert "leaves WIC unchanged" in answers(parts)["wic-pair"]["answer"]
    parts[("register", "national", "engine-shipped")]["engine_defines"]["would_claim_wic"] = True
    assert answers(parts)["wic-pair"]["answer"].startswith("Not reproduced")


@pytest.mark.parametrize(
    "returncode, stderr, outcome, text",
    [
        (-9, "", "crashed", "measure.py crashed in wic_loaded (exit -9): (no stderr; exit -9)"),
        (1, "Traceback (most recent call last):\nMemoryError: Unable to allocate 1.2 GiB\n", "crashed", "measure.py crashed in wic_loaded (exit 1): MemoryError: Unable to allocate 1.2 GiB"),
        (1, "this release has no takes_up_wic_if_eligible input\n", "refused", "measure.py refused 2.2.1 in wic_loaded: this release has no takes_up_wic_if_eligible input"),
    ],
)
def test_combine_reports_how_measure_ended(returncode, stderr, outcome, text):
    parts = fake_parts()
    pair = parts[("wic_pair", "national", "engine-shipped")]
    assert replay.exit_outcome(returncode, stderr) == outcome
    pair["parts"]["wic_loaded"] = {
        "returncode": returncode,
        "outcome": outcome,
        "reason": replay.last_line(stderr, returncode),
        "payload": None,
        "stderr_tail": stderr,
    }
    del pair["difference"]
    defect = answers(parts)["wic-pair"]
    assert defect["real_code"] == text
    assert "nothing here catches it" not in defect["answer"]  # the name rule still refuses the column


def test_combine_reports_a_national_model_that_did_not_finish():
    parts = fake_parts()
    national = parts[("spm_refusal", "national", "engine-shipped")]
    national["whole_file"] = {"ran": False, "skipped": "MemAvailable is 1 kB, under the 8 kB this part requires"}
    assert answers(parts)["regional-spm-composition"]["real_code"].endswith("National whole file: skipped: MemAvailable is 1 kB, under the 8 kB this part requires")
    national["whole_file"] = {"ran": False, "returncode": -9, "killed_by_signal": 9, "stderr_last_line": "(no stderr; exit -9)"}
    assert answers(parts)["regional-spm-composition"]["real_code"].endswith("National whole file: did not finish (killed by signal 9): (no stderr; exit -9)")


def test_combine_gathers_the_artifacts_and_stamps_the_summary(tmp_path):
    lay_out(tmp_path / "downloads", fake_parts(), prefix="replay-")
    replay.part_combine(tmp_path / "downloads", tmp_path / "out")
    written = json.loads((tmp_path / "out" / "replay.json").read_text())
    assert written["code_sha256"] == provenance.code_hashes("replay")
    assert written["summary"] == json.loads(json.dumps(replay.render(tmp_path / "out")[0]))
    assert (tmp_path / "out" / "replay.md").read_text() == replay.render(tmp_path / "out")[1]


def test_combine_refuses_parts_made_by_different_code(tmp_path):
    parts = fake_parts()
    parts[("wic_nulls", "national", "engine-shipped")]["code_sha256"] = {"scripts/replay.py": "1" * 64}
    lay_out(tmp_path / "downloads", parts, prefix="replay-")
    with pytest.raises(SystemExit, match="different code"):
        replay.part_combine(tmp_path / "downloads", tmp_path / "out")


def test_combine_refuses_a_missing_part(tmp_path):
    parts = fake_parts()
    del parts[("spm_refusal", "regional", "engine-shipped")]
    lay_out(tmp_path, parts)
    with pytest.raises(ValueError, match="missing part files"):
        replay.render(tmp_path)


# ---------------------------------------------------------------------------
# Environments


SHIPPED = {
    "policyengine-us": "2.2.1",
    "policyengine-core": "3.32.10",
    "spm-calculator": "1.0.0",
    "pandas": "3.0.2",
    "numpy": "2.4.4",
    "h5py": "3.16.0",
    "tables": "3.11.1",
    "microdf-python": "1.3.0",
    "huggingface-hub": "1.11.0",
}
POLICYENGINE = {"engine-shipped": None, "py-6.2.3": "6.2.3", "py-6.2.5": "6.2.5"}


def requirements(env: str) -> dict[str, str]:
    out = {}
    for line in (ENV_DIR / f"{env}.txt").read_text().splitlines():
        if line and not line.startswith("#"):
            name, version = line.split("==")
            out[re.sub(r"\[.*\]", "", name)] = version
    return out


def lock(env: str) -> dict[str, str]:
    return replay.read_pins(ENV_DIR / f"{env}.lock.txt")


def test_environment_files_pin_the_shipped_runtime():
    for env, version in POLICYENGINE.items():
        assert requirements(env) == {**SHIPPED, **({"policyengine": version} if version else {})}, env


def test_every_locked_version_is_the_simapi_locks():
    pins = replay.read_pins(ROOT / replay.SIMAPI_PINS)
    for env in replay.ENVS:
        for name, version in lock(env).items():
            if env == "py-6.2.5" and name == "policyengine":
                assert version == "6.2.5"
            else:
                assert pins.get(name) == version, (env, name, version, pins.get(name))


def test_each_lock_holds_its_environment_files_pins():
    for env in replay.ENVS:
        locked = lock(env)
        for name, version in requirements(env).items():
            assert locked.get(name) == version, (env, name)


def test_the_policyengine_locks_differ_in_policyengine_only():
    a, b = lock("py-6.2.3"), lock("py-6.2.5")
    assert set(a) == set(b)
    assert {name for name in a if a[name] != b[name]} == {"policyengine"}
    engine = lock("engine-shipped")
    assert "policyengine" not in engine
    assert all(a.get(name) == version for name, version in engine.items())


def test_pins_file_is_sorted_under_its_header():
    lines = (ROOT / replay.SIMAPI_PINS).read_text().splitlines()
    assert all(line.startswith("# ") for line in lines[:5])
    assert replay.SIMAPI_LOCK["sha256"] in lines[3] and replay.SIMAPI_LOCK["commit"] in lines[1]
    names = [line.split("==")[0] for line in lines[5:]]
    assert names == sorted(names) and len(names) == len(set(names))


def test_pins_come_from_a_lock_with_the_pinned_hash(monkeypatch):
    raw = (
        b'version = 1\n\n[[package]]\nname = "b-pkg"\nversion = "2.0"\nsource = { registry = "https://pypi.org/simple" }\n\n'
        b'[[package]]\nname = "a-pkg"\nversion = "1.0"\nsource = { registry = "https://pypi.org/simple" }\n\n'
        b'[[package]]\nname = "local"\nversion = "0.1"\nsource = { editable = "." }\n'
    )
    with pytest.raises(ValueError, match="sha256"):
        replay.simapi_pins_text(raw)
    monkeypatch.setitem(replay.SIMAPI_LOCK, "sha256", hashlib.sha256(raw).hexdigest())
    text = replay.simapi_pins_text(raw)
    assert text.splitlines()[5:] == ["a-pkg==1.0", "b-pkg==2.0"]


# ---------------------------------------------------------------------------
# The workflow and the code list


# The brief's parts: what each environment runs on each file.
BRIEF_PARTS = {
    ("engine-shipped", "national"): {"register", "wic_nulls", "spm_composition", "spm_refusal", "wic_pair"},
    ("engine-shipped", "regional"): {"register", "wic_nulls", "spm_composition", "spm_refusal"},
    ("py-6.2.3", "national"): {"wic_mapping"},
    ("py-6.2.3", "regional"): {"wic_mapping"},
    ("py-6.2.5", "national"): {"wic_mapping"},
    ("py-6.2.5", "regional"): {"wic_mapping"},
}


def test_workflow_runs_the_jobs_the_script_names():
    matrix = re.search(r"matrix:\n\s+file: \[([^\]]+)\]", WORKFLOW).group(1)
    assert [f.strip() for f in matrix.split(",")] == list(replay.JOBS) == list(replay.FILES)
    found: dict = {}
    for file_key, pairs in replay.JOBS.items():
        assert len(pairs) == len(set(pairs)), file_key
        for env, part in pairs:
            found.setdefault((env, file_key), set()).add(part)
        assert replay.job_envs(file_key) == list(replay.ENVS)
    assert found == BRIEF_PARTS
    # The whole-file national model, the part most likely to run out of
    # memory, runs last; the WIC pair before it.
    national = [part for _, part in replay.JOBS["national"]]
    assert national[-1] == "spm_refusal" and national.index("wic_pair") < national.index("spm_refusal")


def test_parts_for_prints_the_pairs_the_workflow_splits():
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "replay.py"), "--parts-for", "regional"], capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    assert [tuple(item.split(":")) for item in done.stdout.split()] == list(replay.JOBS["regional"])
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "replay.py"), "--envs-for", "national"], capture_output=True, text=True
    )
    assert done.stdout.split() == list(replay.ENVS)


def test_workflow_checks_out_the_pinned_microcosm():
    for name in ("replay.yml", "score.yml"):
        text = (ROOT / ".github" / "workflows" / name).read_text()
        assert re.findall(r"MICROCOSM_SHA: (\w+)", text) == [replay.MICROCOSM_SHA], name


def test_workflow_shape():
    assert "group: replay-${{ github.ref }}" in WORKFLOW
    assert re.search(r"shell: bash\n\s+run: python3 scripts/provenance.py check replay \| tee -a \"\$GITHUB_OUTPUT\"", WORKFLOW)
    assert "/usr/bin/time -v -o" in WORKFLOW
    assert WORKFLOW.count("df -h") >= 2 and WORKFLOW.count("free -m") >= 2
    assert "sha256sum -c" in WORKFLOW and "curl -sSfL" in WORKFLOW
    assert "--check-pins" in WORKFLOW
    assert 'diff "envs/replay/$env.lock.txt" "$OUT/freeze-$env.txt"' in WORKFLOW
    assert '--parts-for "$FILE_KEY"' in WORKFLOW and '--envs-for "$FILE_KEY"' in WORKFLOW
    assert '"$OUT/logs/time-$part.$env.txt"' in WORKFLOW
    # The regional file downloads in one job only.
    assert WORKFLOW.count("--source regional") == 1
    assert "name: results-replay" in WORKFLOW


def test_code_list_covers_the_environments_and_the_workflow():
    listed = {path for path in replay.REPLAY_CODE if path.startswith("envs/replay/")}
    assert listed == {f"envs/replay/{p.name}" for p in ENV_DIR.iterdir()}
    for path in ("scripts/replay.py", "scripts/rules.py", "scripts/measure.py", ".github/workflows/replay.yml"):
        assert path in replay.REPLAY_CODE
    assert provenance.KINDS["replay"]["code"] == replay.REPLAY_CODE
    assert set(provenance.KINDS["replay"]["stamped"]) == {
        *(f"results/replay/{name}" for name in replay.expected_part_files()),
        "results/replay/replay.json",
    }


def test_replay_imports_only_the_standard_library_at_module_level():
    tree = ast.parse((ROOT / "scripts" / "replay.py").read_text())
    names = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names.add(node.module.split(".")[0])
    assert names - set(sys.stdlib_module_names) == {"measure", "rules"}


def test_check_replay_runs_without_packages():
    done = subprocess.run(
        [sys.executable, "-I", "-S", str(ROOT / "scripts" / "provenance.py"), "check", "replay"],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() in ("stale=true", "stale=false")


# ---------------------------------------------------------------------------
# Result tests: these fail until a Replay run is recorded.


def recorded_parts() -> dict:
    assert provenance.recorded("replay") is not None, "no replay is recorded: run Replay, then provenance.py record replay"
    return replay.load_parts(RESULTS)


def test_recorded_replay_comes_from_this_code():
    assert not provenance.is_stale("replay"), "the replay code changed since the recorded replay: run Replay again"
    record = provenance.recorded("replay")
    assert record["workflow"] == "Replay"
    assert record["artifacts"] == ["results-replay"]


def test_recorded_files_are_the_runs_artifacts():
    assert provenance.recorded("replay") is not None, "no replay is recorded"
    assert provenance.files_differ_from_record("replay") == []


def test_recorded_parts_name_the_run_and_code():
    record = provenance.recorded("replay")
    assert record is not None, "no replay is recorded"
    hashes = stamped_by_one_run(provenance.stamps("replay"), provenance.REPOSITORY, record["workflow_run"])
    assert hashes == record["code_sha256"] == provenance.code_hashes("replay")


def test_recorded_summary_regenerates():
    recorded_parts()
    summary, markdown = replay.render(RESULTS)
    assert (RESULTS / "replay.md").read_text() == markdown
    assert json.loads((RESULTS / "replay.json").read_text())["summary"] == json.loads(json.dumps(summary))


def test_recorded_jobs_installed_their_locks():
    recorded_parts()
    for file_key in replay.JOBS:
        for env in replay.job_envs(file_key):
            freeze = (RESULTS / replay.job_name(file_key) / f"freeze-{env}.txt").read_text()
            assert freeze == (ENV_DIR / f"{env}.lock.txt").read_text(), (env, file_key)


def test_recorded_parts_read_the_named_files_with_the_named_packages():
    for (part, file_key, env), payload in recorded_parts().items():
        expected = {key: replay.FILES[file_key][key] for key in ("repo", "file", "revision", "sha256", "bytes")}
        assert payload["dataset"] == {**expected, "sha256_checked_in_this_part": True}, (part, file_key, env)
        assert payload["packages"] == {**SHIPPED, "policyengine": POLICYENGINE[env]}, (part, file_key, env)
        assert (payload["part"], payload["file"], payload["env"]) == (part, file_key, env)


def test_recorded_register_is_the_pinned_one():
    parts = recorded_parts()
    for file_key in replay.FILES:
        register = parts[("register", file_key, "engine-shipped")]["register"]
        assert register["microcosm_sha"] == replay.MICROCOSM_SHA
        assert register["file_sha256"] == replay.REGISTER_FILE_SHA256
        assert register["loading"] == replay.REGISTER_LOADING
        inventory = parts[("register", file_key, "engine-shipped")]["inventory"]
        assert inventory["sha256"] == replay.INVENTORY_SHA256 and inventory["listed"]


def test_recorded_composition_rule_is_the_installed_spm_calculators():
    parts = recorded_parts()
    for file_key in replay.FILES:
        check = parts[("spm_composition", file_key, "engine-shipped")]["source_check"]
        assert all(check["found"].values()), (file_key, check["found"])
        assert check["file_sha256"] == replay.SPM_ADAPTER_SHA256, file_key
        assert {name: check["lines"][name] for name in replay.SPM_RULE_LINES} == replay.SPM_RULE_LINES, file_key


def test_recorded_parts_hold_no_record_level_values():
    recorded_parts()
    for path in sorted(RESULTS.rglob("*.json")):
        assert replay.record_level_paths(json.loads(path.read_text())) == [], path.relative_to(RESULTS).as_posix()


def test_recorded_reader_agreed_with_pandas():
    parts = recorded_parts()
    for file_key in replay.FILES:
        assert parts[("wic_nulls", file_key, "engine-shipped")]["reader_check"]["equal"], file_key


def test_recorded_spm_selection_is_the_shipped_bundles():
    parts = recorded_parts()
    for file_key in replay.FILES:
        mapping = parts[("wic_mapping", file_key, "py-6.2.3")]
        assert mapping["spm_selection"] == replay.SPM_CONFIG
        assert mapping["spm_selection_equals_replay_config"] is True


def test_recorded_model_counts_equal_the_rules():
    parts = recorded_parts()
    refusal = parts[("spm_refusal", "regional", "engine-shipped")]
    assert refusal["subset_files_deleted"] is True
    for name in ("failing", "control"):
        subset = refusal["subsets"][name]
        if subset is None:
            # A subset with no household to draw records why.
            assert refusal["subsets_not_built"][name], name
            continue
        assert subset["written"]["same_columns_in_same_order"] and not subset["written"]["columns_stored_differently"]
        assert subset["model"]["model_units_without_adult"][str(replay.SPM_PERIOD)] == subset["units_without_adult_by_rule"]
    national = parts[("spm_refusal", "national", "engine-shipped")]
    assert national["work_folder_deleted"] is True
    whole = national["whole_file"]
    if not whole["ran"]:
        # Skipped for memory, or killed: the part says which.
        assert whole.get("skipped") or whole.get("returncode"), whole
        return
    assert whole["model_units_without_adult"][str(replay.SPM_PERIOD)] == (
        parts[("spm_composition", "national", "engine-shipped")]["units_without_adult"]
    )


def test_the_shipped_runtime_is_the_one_policyengine_pinned():
    """envs/replay/engine-shipped.txt holds the engine that policyengine's us
    extra pinned from 6.2.2 to 6.2.5, and the README and the comments say
    where the pins moved: PyPI's metadata, committed in
    envs/policyengine-pins.json."""
    releases = json.loads((ROOT / "envs" / "policyengine-pins.json").read_text())["releases"]
    order = sorted(releases, key=lambda v: tuple(int(part) for part in v.split(".")))
    shipped = {
        name: version
        for name, _, version in (
            line.partition("==")
            for line in (ROOT / "envs" / "replay" / "engine-shipped.txt").read_text().splitlines()
            if not line.startswith("#")
        )
        if name in ("policyengine-us", "policyengine-core", "spm-calculator")
    }
    same = [v for v in order if releases[v]["us_extra"] == shipped]
    later = [v for v in order if v not in same]
    # The releases that pin the replayed engine come first and run unbroken.
    assert same == order[: len(same)] and len(same) >= 2 and later
    # Every later release keeps the country package and spm-calculator and
    # moves only core, all to the same version.
    (core,) = {releases[v]["us_extra"]["policyengine-core"] for v in later}
    assert all(
        {k: x for k, x in releases[v]["us_extra"].items() if k != "policyengine-core"}
        == {k: x for k, x in shipped.items() if k != "policyengine-core"}
        for v in later
    )
    readme = " ".join((ROOT / "README.md").read_text().split())
    assert (
        f"the runtime policyengine {same[0]} to {same[-1]} pin ({later[0]} to {later[-1]} moved to core {core})"
        in readme
    )
    comment = " ".join(
        line.lstrip("# ") for line in (ROOT / "envs" / "replay" / "engine-shipped.txt").read_text().splitlines()
        if line.startswith("#")
    )
    assert f"The US runtime policyengine {same[0]} to {same[-1]} pin" in comment
    assert f"{later[0]} to {later[-1]} kept policyengine-us" in comment and f"policyengine-core {core}" in comment


def test_the_readme_quotes_the_recorded_replay():
    """The README's replay findings come from the recorded run: its date and
    link, each defect's answer, the WIC pair's value checks, the regional
    mapping outcomes and the count of claims that hold."""
    readme = " ".join((ROOT / "README.md").read_text().split())
    record = json.loads((ROOT / "results" / "replay" / "provenance.json").read_text())
    summary = json.loads((ROOT / "results" / "replay" / "replay.json").read_text())["summary"]
    defects = {defect["id"]: defect for defect in summary["defects"]}
    claims = {claim["claim"]: claim for claim in summary["claims"]}
    assert f"Replayed on {record['started'][:10]}: [workflow run {record['workflow_run']}]({record['url']})." in readme
    assert list(defects) == ["wic-pair", "regional-wic-nulls", "regional-spm-composition"]
    for defect in defects.values():
        assert f"**{defect['title']}.** {defect['answer']}" in readme, defect["id"]
    # The summary sentence follows each answer's verdict on the name rule.
    assert defects["wic-pair"]["answer"].startswith("The name rule catches it")
    assert defects["regional-wic-nulls"]["answer"].startswith("The name rule flags the column only by its retired name")
    assert defects["regional-spm-composition"]["answer"].startswith("The name rule misses it")
    assert (
        "The name rule catches the WIC pair, flags the regional file's WIC column only by its retired name, and "
        "misses the SPM units with no classified adult:" in readme
    )
    assert f"Value checks: {defects['wic-pair']['values']}." in readme
    assert claims["policyengine 6.2.3 raises the quoted ValueError on the regional file"]["holds"]
    assert claims["policyengine 6.2.5 maps the regional file's WIC column"]["holds"]
    assert "policyengine 6.2.3 raises on them, and 6.2.5 fills them." in readme
    assert claims["2.2.1 refuses spm_unit_spm_threshold for 2026 with SPM_COMPOSITION_REQUIRED on the failing subset"]["holds"]
    assert claims["The control subset computes the threshold"]["holds"]
    assert all(claim["holds"] for claim in claims.values())
    assert (
        f"All {len(claims)} claims the replay checks hold (`results/replay/replay.json`), among them that 2.2.1 "
        "refuses the SPM threshold for 2026 with `SPM_COMPOSITION_REQUIRED` on a failing subset and computes it on a "
        "control subset." in readme
    )
