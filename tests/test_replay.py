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
import os
import py_compile
import re
import shutil
import subprocess
import sys
import signal
import tempfile
import textwrap
import time
import types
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
        pd.testing.assert_series_equal(mine[column], theirs[column].reset_index(drop=True), check_names=False, check_exact=True)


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


def test_fixed_reader_selects_only_the_requested_numeric_rows_and_column(tmp_path, monkeypatch):
    import h5py

    path = tmp_path / "fixed.h5"
    write_h5(path, synthetic_frames(10, seed=1), "fixed")
    layout = replay.h5_layout(path)["person"]
    block = replay.column_locations(layout, ["employment_income"])["employment_income"]
    assert layout["blocks"][block["block"]]["items"] == ["age", "employment_income"]
    theirs = stored(path, "person")
    reads = []
    getitem = h5py.Dataset.__getitem__

    def record_read(dataset, selection):
        rows, columns = selection
        rows = np.arange(dataset.shape[0])[rows].tolist()
        columns = np.arange(dataset.shape[1])[columns].tolist()
        reads.append((dataset.name, rows, columns))
        return getitem(dataset, selection)

    monkeypatch.setattr(h5py.Dataset, "__getitem__", record_read)
    column = ["employment_income"]
    rows = [1, 3, 8]
    mine = replay.read_columns(path, "person", column, rows=rows, layout=layout, slab_bytes=16)
    assert_same(mine, theirs.iloc[rows], column)
    name = f"/person/block{block['block']}_values"
    assert reads == [(name, [1, 3], [1]), (name, [8], [1])]
    reads.clear()
    mine = replay.read_columns(path, "person", column, layout=layout, slab_bytes=32)
    assert_same(mine, theirs, column)
    assert reads == [(name, list(range(start, min(start + 4, 10))), [1]) for start in range(0, 10, 4)]


def test_fixed_pandas_comparison_reads_the_entire_selected_block_only(tmp_path, monkeypatch):
    import tables

    path = tmp_path / "fixed.h5"
    write_h5(path, synthetic_frames(5, seed=1), "fixed")
    layout = replay.h5_layout(path)["person"]
    column = ["age"]
    frame = replay.read_columns(path, "person", column, layout=layout)
    block = replay.column_locations(layout, column)["age"]["block"]
    reads = []
    getitem = tables.Array.__getitem__

    def record_read(dataset, selection):
        data = getitem(dataset, selection)
        if dataset._v_name.endswith("_values"):
            reads.append((dataset._v_pathname, selection, data.shape))
        return data

    monkeypatch.setattr(tables.Array, "__getitem__", record_read)
    assert replay.reader_check(path, "person", layout, column, frame, slab_bytes=32)["equal"]
    name = f"/person/block{block}_values"
    assert reads == [(name, slice(0, 2), (2, 2)), (name, slice(2, 4), (2, 2)), (name, slice(4, 5), (1, 2))]


@pytest.mark.parametrize("fmt, values", [
    ("table", pd.date_range("2024-01-01", periods=2)),
    ("table", pd.to_timedelta([0, 1], unit="D")),
    ("table", pd.Categorical(["a", "b"])),
    ("fixed", pd.date_range("2024-01-01", periods=2)),
    ("fixed", pd.to_timedelta([0, 1], unit="D")),
    ("fixed", np.array([1j, 2j])),
])
def test_reader_refuses_unsupported_dtypes(tmp_path, fmt, values):
    path = tmp_path / "unsupported.h5"
    write_h5(path, {"person": pd.DataFrame({"unsupported": values})}, fmt)
    with pytest.raises(replay.StoredLayoutError, match="does not read|is not read"):
        replay.read_columns(path, "person", ["unsupported"])


def test_reader_index_is_the_stored_index(synthetic):
    _, path = synthetic
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        index = pd.read_hdf(str(path), "person").index.to_numpy()
    assert (replay.read_index(path, "person") == index).all()
    assert (replay.read_index(path, "person", rows=[2, 4]) == index[[2, 4]]).all()
    rows = [4, 2, 4, -1]
    assert (replay.read_index(path, "person", rows=rows) == index[rows]).all()
    assert_same(replay.read_columns(path, "person", ["age"], rows=rows), stored(path, "person").iloc[rows], ["age"])


@pytest.mark.parametrize("fmt", ["fixed", "table"])
def test_reader_refuses_datetime_index_instead_of_returning_ticks(tmp_path, fmt):
    path = tmp_path / "datetime-index.h5"
    frame = pd.DataFrame({"age": [25, 40]}, index=pd.date_range("2024-01-01", periods=2))
    write_h5(path, {"person": frame}, fmt)
    with pytest.raises(replay.StoredLayoutError, match="index of kind 'datetime64"):
        replay.read_index(path, "person", rows=[0])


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


@pytest.mark.parametrize("field, value", [
    ("code", "COUNTY_99991"),
    *((field, "No forecast assignment for county 99991") for field in
      ("message", "reason", "stderr_tail", "stderr_last_line", "difference")),
])
def test_write_refuses_unreviewed_exception_text(tmp_path, field, value):
    target = tmp_path / "part.json"
    with pytest.raises(SystemExit, match="record-level") as error:
        replay.write(target, {"outcome": {field: value}})
    assert "99991" not in str(error.value)
    assert not target.exists()


@pytest.mark.parametrize("message", [replay.CLAIMS["wic_message_6_2_3"], replay.SPM_COMPOSITION_MESSAGE])
def test_expected_exception_messages_are_kept_verbatim(tmp_path, message):
    exc = ValueError(message)
    exc.code = "SPM_COMPOSITION_REQUIRED"
    target = tmp_path / "part.json"
    replay.write(target, replay.exception_record(exc))
    assert json.loads(target.read_text()) == {"exception_type": "ValueError", "code": "SPM_COMPOSITION_REQUIRED", "message": message}
    assert replay.exception_record(ValueError(message + "\n")) == {"exception_type": "ValueError"}


def replay_driver(tmp_path, monkeypatch, patches: str = "") -> Path:
    """Run every worker as scripts/replay.py with ``patches`` applied.

    The test process is the supervisor. ``worker_command`` points its worker,
    and that worker's own workers, at a driver that imports replay, applies
    the patches and calls ``replay.main``. Stages go to ``tmp_path/stages``.
    """
    driver = tmp_path / "driver.py"
    driver.write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(ROOT / 'scripts')!r})\n"
        "import replay\n"
        f"replay.worker_command = lambda: [sys.executable, '-u', {str(driver)!r}]\n"
        + textwrap.dedent(patches)
        + "\nraise SystemExit(replay.main(sys.argv[1:]))\n"
    )
    stages = tmp_path / "stages"
    stages.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(stages))
    monkeypatch.setenv("TMPDIR", str(stages))
    monkeypatch.setattr(replay, "worker_command", lambda: [sys.executable, "-u", str(driver)])
    return driver


def part_args(part, file_key, out, *extra):
    return ["--part", part, "--file", file_key, "--env", "engine-shipped" if part != "wic_mapping" else "py-6.2.5",
            "--out", str(out), *extra]


def test_unexpected_part_failure_withholds_its_type_and_code(tmp_path, monkeypatch, capfd):
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.dataset = lambda *args: (Path({str(tmp_path / 'mock.h5')!r}), {{}})
        def fail(*args):
            exc = type("County99991Error", (RuntimeError,), {{}})("cannot initialize simulation for county 99991")
            exc.code = "county 99991"
            raise exc
        replay.part_spm_composition = fail
    """)
    out = tmp_path / "out" / "parts"
    assert replay.main(part_args("spm_composition", "regional", out)) == 1
    captured = capfd.readouterr()
    assert captured.out == ""
    assert json.loads(captured.err) == {
        "exception_type_withheld": True, "code_withheld": True, "diagnostics": replay.stream_counts(),
    }
    assert not out.exists() or not list(out.iterdir())
    assert not list((tmp_path / "stages").iterdir())


def test_supervisor_withholds_an_error_with_keys_it_does_not_write(tmp_path, monkeypatch, capfd):
    # A worker error carries only what exception_record writes; an extra key is withheld whole.
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.dataset = lambda *args: (Path({str(tmp_path / 'mock.h5')!r}), {{}})
        replay.exception_record = lambda exc: {{"exception_type": "ValueError", "detail": "county 99991"}}
        def fail(*args):
            raise ValueError("county 99991")
        replay.part_spm_composition = fail
    """)
    out = tmp_path / "out" / "parts"
    assert replay.main(part_args("spm_composition", "regional", out)) == 1
    captured = capfd.readouterr()
    assert "99991" not in captured.out + captured.err
    assert json.loads(captured.err) == {"exception_type_withheld": True, "diagnostics": replay.stream_counts()}


def test_a_stage_inside_the_job_folder_is_refused(tmp_path, monkeypatch):
    # The failure upload takes the whole job folder, so no worker may stage files there.
    replay_driver(tmp_path, monkeypatch)
    job = tmp_path / "out"
    (job / "tmp").mkdir(parents=True)
    monkeypatch.setattr(tempfile, "tempdir", str(job / "tmp"))
    with pytest.raises(SystemExit, match="the stage lies inside the job folder"):
        replay.main(part_args("wic_nulls", "regional", job / "parts"))
    assert not list((job / "tmp").iterdir())
    assert not list((job / "parts").iterdir())


def test_work_inside_the_job_folder_is_refused(tmp_path, monkeypatch):
    # spm_refusal writes its subset files under --work, so --work stays outside the job folder too.
    replay_driver(tmp_path, monkeypatch)
    job = tmp_path / "out"
    with pytest.raises(SystemExit, match="--work lies inside the job folder"):
        replay.main(part_args("spm_refusal", "regional", job / "parts", "--work", str(job / "work")))
    assert [path.relative_to(job).as_posix() for path in job.rglob("*")] == ["parts"]
    assert not list((tmp_path / "stages").iterdir())


@pytest.mark.parametrize("how", ["symlinked TMPDIR", "relative --work", "symlinked --work", "--work through .."])
def test_a_stage_or_work_that_reaches_the_job_folder_another_way_is_refused(tmp_path, monkeypatch, how):
    replay_driver(tmp_path, monkeypatch)
    job = tmp_path / "out"
    (job / "tmp").mkdir(parents=True)
    extra = []
    if how == "symlinked TMPDIR":
        (tmp_path / "tmp-link").symlink_to(job / "tmp")
        monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp-link"))
        part, message = "wic_nulls", "the stage lies inside the job folder"
    else:
        monkeypatch.chdir(tmp_path)
        (tmp_path / "work-link").symlink_to(job)
        (tmp_path / "elsewhere").mkdir()
        extra = ["--work", {
            "relative --work": "out/work",
            "symlinked --work": str(tmp_path / "work-link" / "work"),
            "--work through ..": str(tmp_path / "elsewhere" / ".." / "out" / "work"),
        }[how]]
        part, message = "spm_refusal", "--work lies inside the job folder"
    with pytest.raises(SystemExit, match=message):
        replay.main(part_args(part, "regional", job / "parts", *extra))
    assert sorted(path.relative_to(job).as_posix() for path in job.rglob("*")) == ["parts", "tmp"]


MARKED_POLICYENGINE = {
    "policyengine/__init__.py": "",
    "policyengine/tax_benefit_models/__init__.py": "",
    "policyengine/tax_benefit_models/us/__init__.py": "",
    # The reviewer's kind of case, for the mapping's own strings: what it
    # returns and the names it passes to set_input carry a county marker.
    "policyengine/tax_benefit_models/us/legacy_inputs.py": """\
import numpy as np

def _live_values(table):
    return table["would_claim_wic"]

def apply_legacy_input_renames(simulation, tables):
    (year, frames), = tables.items()
    values = _live_values(frames["person"]).fillna(True).astype(bool).to_numpy()
    simulation.set_input("takes_up_wic_if_eligible", f"{year}-01", values)
    simulation.set_input("county_99991", "99991", values)
    simulation.set_input("takes_up_wic_if_eligible", f"{year}-02", values.astype(complex))
    return {"would_claim_wic": "county 99991"}

def apply_legacy_input_renames_to_microsimulation(microsim):
    return apply_legacy_input_renames(microsim, {})
""",
    "policyengine/tax_benefit_models/us/spm.py": "def resolve_spm_selection():\n    return {'county': '99991'}\n",
    "policyengine/tax_benefit_models/us/model.py": "def managed_microsimulation():\n    return None\n",
    "policyengine_us/__init__.py": "",
    "policyengine_us/system.py": "system = object()\n",
}


def test_model_strings_are_published_only_when_the_replay_expects_them(tmp_path, monkeypatch, capfd):
    for name, text in MARKED_POLICYENGINE.items():
        (tmp_path / "stand_ins" / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "stand_ins" / name).write_text(text)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "stand_ins"))
    frames = us_frames(6, failing_every=10**6)
    frames["person"]["would_claim_wic"] = pd.Series([True, None] * (len(frames["person"]) // 2) + [False] * (len(frames["person"]) % 2), dtype=object)
    path = tmp_path / "mock.h5"
    write_h5(path, frames, "fixed")
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.dataset = lambda *args: (Path({str(path)!r}), {{}})
    """)
    out = tmp_path / "out" / "parts"
    assert replay.main(part_args("wic_mapping", "national", out)) == 0
    captured = capfd.readouterr()
    text = (out / replay.part_file("wic_mapping", "national", "py-6.2.5")).read_text()
    assert "99991" not in text + captured.out + captured.err
    record = json.loads(text)
    assert record["outcome"]["applied_withheld"] is True and "applied" not in record["outcome"]
    assert [(call["variable"], call["period"], call["dtype"]) for call in record["outcome"]["set_input_calls"]] == [
        ("takes_up_wic_if_eligible", "2024-01", "bool"),
        (replay.WITHHELD_LABEL, replay.WITHHELD_LABEL, "bool"),
        ("takes_up_wic_if_eligible", "2024-02", replay.WITHHELD_LABEL),
    ]
    assert record["spm_selection_withheld"] is True and record["spm_selection_equals_replay_config"] is False
    assert "spm_selection" not in record


MOVED_DRAWS_MAPPING = """\
import numpy as np

HOW = {how!r}

def _live_values(table):
    return table["would_claim_wic"]

def apply_legacy_input_renames(simulation, tables):
    (year, frames), = tables.items()
    person = frames["person"]
    values = person["would_claim_wic"].to_numpy(dtype=bool)
    if HOW != "kept":
        # Every total stays; the draws move to other people.
        values = np.roll(values, 1)
    if HOW == "moved in place":
        person.loc[:, "would_claim_wic"] = values
        values = person["would_claim_wic"].to_numpy(dtype=bool)
    for month in range(1, 13):
        simulation.set_input("takes_up_wic_if_eligible", f"{{year}}-{{month:02d}}", values)
    return {{"would_claim_wic": "takes_up_wic_if_eligible"}}

def apply_legacy_input_renames_to_microsimulation(microsim):
    return apply_legacy_input_renames(microsim, {{}})
"""


@pytest.mark.parametrize("how, differing", [("kept", 0), ("moved", 4), ("moved in place", 4)])
def test_mapping_part_counts_draws_that_reach_other_people(tmp_path, monkeypatch, how, differing):
    # The reviewer's case: eight people, two true draws. The mapping keeps
    # person order and every monthly total but moves both true draws to
    # other people, so four people's inputs differ from their stored draws.
    # "moved in place" also writes the moved draws back into the frame the
    # mapping was given; the part compares with the draws as stored.
    files = {**MARKED_POLICYENGINE, "policyengine/tax_benefit_models/us/legacy_inputs.py": MOVED_DRAWS_MAPPING.format(how=how)}
    for name, text in files.items():
        (tmp_path / "stand_ins" / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "stand_ins" / name).write_text(text)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "stand_ins"))
    frames = us_frames(8, failing_every=10**6)
    frames["person"] = frames["person"].iloc[:8].copy()
    frames["person"]["would_claim_wic"] = [True, False, False, True, False, False, False, False]
    path = tmp_path / "mock.h5"
    write_h5(path, frames, "fixed")
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.dataset = lambda *args: (Path({str(path)!r}), {{}})
    """)
    out = tmp_path / "out" / "parts"
    assert replay.main(part_args("wic_mapping", "national", out)) == 0
    record = json.loads((out / replay.part_file("wic_mapping", "national", "py-6.2.5")).read_text())
    assert (record["rows"], record["stored_nulls"], record["stored_values"]) == (8, 0, {"true": 2, "false": 6})
    calls = record["outcome"]["set_input_calls"]
    assert len(calls) == 12
    assert {(call["true"], call["false"], call["compared_with_stored"], call["differing_from_stored"]) for call in calls} == {(2, 6, 8, differing)}
    assert replay.mapping_values_agree(record, [], 0) is (differing == 0)


def test_a_call_of_another_length_differs_for_every_stored_draw():
    simulation = replay.StoredOrderSimulation(None, np.arange(4), [True, False, False, False], [False, True, True, False])
    simulation.set_input("takes_up_wic_if_eligible", "2024-01", np.array([True, False, False]))
    simulation.set_input("takes_up_wic_if_eligible", "2024-02", np.array([True, False, 2, False]))
    simulation.set_input("takes_up_wic_if_eligible", "2024-03", np.array([1, 0, 0, 1]))
    assert [(call["compared_with_stored"], call["differing_from_stored"]) for call in simulation.calls] == [(3, 3), (3, 1), (3, 0)]


@pytest.mark.parametrize("field, value", [
    ("set_input_calls", [{"variable": "takes_up_wic_if_eligible", "period": "2024-01", "differing_from_stored": "county 99991"}]),
    ("set_input_calls", [{"variable": "takes_up_wic_if_eligible", "period": "2024-01", "compared_with_stored": True}]),
    ("applied", {"would_claim_wic": "county 99991"}),
    ("applied_withheld", "county 99991"),
    ("set_input_calls", [{"variable": "county_99991", "period": "2024-01", "values": 1, "true": 1, "false": 0}]),
    ("set_input_calls", [{"variable": "takes_up_wic_if_eligible", "period": "99991", "values": 1}]),
    ("set_input_calls", [{"variable": "takes_up_wic_if_eligible", "period": "2024-01", "dtype": "[('county_99991', '<i4')]"}]),
    ("set_input_calls", [{"variable": "takes_up_wic_if_eligible", "period": "2024-01", "county": 99991}]),
    ("spm_config", {**replay.SPM_CONFIG, "geography_id": "99991"}),
    ("spm_selection", {"county": "99991"}),
    ("value_types", {"present": {"County99991": 1}}),
    ("value_types", {"dtype": {"str3199712": 1}}),
    ("simulation_ids_dtype", "str3199712"),
])
def test_the_guard_refuses_model_strings_it_does_not_expect(field, value):
    assert replay.record_level_paths({field: value}) == [f"$.{field}"]


def test_model_strings_the_replay_expects_pass_the_guard():
    expected = {
        "applied": dict(replay.LEGACY_RENAMES),
        "set_input_calls": [{"variable": "takes_up_wic_if_eligible", "period": "2024-12", "values": 2, "true": 1, "false": 1, "dtype": "bool"}],
        "spm_config": dict(replay.SPM_CONFIG),
        "spm_selection": dict(replay.SPM_CONFIG),
        "value_types": {"present": {"bool": 2}, "missing": {"float": 1, replay.WITHHELD_LABEL: 1}},
        "simulation_ids_dtype": "int64",
    }
    assert replay.record_level_paths(expected) == []
    assert replay.published("applied", {"would_claim_wic": "takes_up_wic_if_eligible"}, replay.LEGACY_RENAMES) == {"applied": replay.LEGACY_RENAMES}
    assert replay.published("spm_config", {**replay.SPM_CONFIG, "as_of": "99991"}, replay.SPM_CONFIG) == {"spm_config_withheld": True}
    assert replay.published("spm_config", object(), replay.SPM_CONFIG) == {"spm_config_withheld": True}


STAND_IN_MODEL = """\
import os, sys
import numpy as np

def emit():
    print('county 99991 stdout')
    print('county 99991 stderr', file=sys.stderr)
    os.write(1, b'county 99991 native stdout\\n')
    os.write(2, b'county 99991 native stderr\\n')

class Microsimulation:
    spm_config = {}

    def __init__(self, **kwargs):
        emit()

    def calculate(self, variable, year):
        if variable == 'spm_unit_spm_threshold':
            emit()
        return type('Calculation', (), {'values': np.array([1.0]), '__len__': lambda self: 1})()
"""


@pytest.mark.parametrize("in_child", [False, True])
def test_model_output_reaches_neither_the_part_nor_the_log(tmp_path, monkeypatch, capfd, in_child):
    (tmp_path / "policyengine_us.py").write_text(STAND_IN_MODEL)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    national_model = "lambda path, work: replay.run_model(path, (2026,))" if not in_child else "replay.national_model"
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.dataset = lambda *args: (Path({str(tmp_path / 'mock.h5')!r}), {{}})
        replay.available_memory_kb = lambda: None
        replay.national_model = {national_model}
    """)
    out = tmp_path / "out" / "parts"
    assert replay.main(part_args("spm_refusal", "national", out, "--work", str(tmp_path / "work"))) == 0
    captured = capfd.readouterr()
    files = list((tmp_path / "out").rglob("*.json"))
    assert len(files) == 1
    part = files[0].read_text()
    assert "99991" not in part + captured.out + captured.err
    record = json.loads(part)
    assert json.loads(captured.out) == record
    assert captured.err == ""
    emitted = {"stdout lines": 4, "stdout bytes": 2 * (20 + 27), "stderr lines": 4, "stderr bytes": 2 * (20 + 27)}
    if in_child:
        assert record["whole_file"]["diagnostics"] == emitted
        assert record["diagnostics"] == replay.stream_counts()
    else:
        assert record["diagnostics"] == emitted


def test_model_error_with_county_value_leaves_no_trace(tmp_path, monkeypatch, capfd):
    (tmp_path / "policyengine_us.py").write_text(
        "import pandas as pd\n"
        "class SPMInputError(ValueError):\n"
        "    code = 'COUNTY_99991'\n"
        "class County99991Error(ValueError):\n"
        "    pass\n"
        "class Microsimulation:\n"
        f"    spm_config = {replay.SPM_CONFIG!r}\n"
        "    def __init__(self, **kwargs):\n"
        "        pass\n"
        "    def calculate(self, variable, year):\n"
        "        if variable == 'spm_unit_spm_threshold':\n"
        "            raise (SPMInputError if year == 2026 else County99991Error)('No forecast assignment for county 99991')\n"
        "        return pd.Series([1])\n"
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.dataset = lambda *args: (Path({str(tmp_path / 'mock.h5')!r}), {{}})
        replay.national_model = lambda path, work: replay.run_model(path)
    """)
    out = tmp_path / "out" / "parts"
    assert replay.main(part_args("spm_refusal", "national", out, "--work", str(tmp_path / "work"))) == 0
    captured = capfd.readouterr()
    part = (out / replay.part_file("spm_refusal", "national", "engine-shipped")).read_text()
    assert "99991" not in part + captured.out + captured.err
    thresholds = json.loads(part)["whole_file"]["threshold"]
    assert thresholds["2026"] == {"raised": True, "exception_type": "SPMInputError", "code_withheld": True}
    assert thresholds["2024"] == {"raised": True, "exception_type_withheld": True}


def test_exception_types_the_replay_does_not_expect_are_withheld(tmp_path):
    County99991Error = type("County99991Error", (ValueError,), {})
    assert replay.exception_record(County99991Error("x")) == {"exception_type_withheld": True}
    assert replay.record_level_paths({"exception_type": "County99991Error"}) == ["$.exception_type"]
    assert replay.record_level_paths({"exception_type_withheld": "County99991Error"}) == ["$.exception_type_withheld"]
    # A part made before the allowlist, carrying the class name, renders without it and stops the combine.
    parts = fake_parts()
    failing = parts[("spm_refusal", "regional", "engine-shipped")]["subsets"]["failing"]
    failing["model"]["threshold"]["2026"]["exception_type"] = "County99991Error"
    # The same for the 6.2.3 mapping's type, which a claim quotes.
    parts[("wic_mapping", "regional", "py-6.2.3")]["outcome"]["exception_type"] = "County99991Error"
    summary = replay.summarize(parts)
    assert "99991" not in json.dumps(summary) + replay.render_markdown(summary)
    assert summary["claims"][5]["measured"] == {"type_withheld": True, "message": replay.CLAIMS["wic_message_6_2_3"]}
    lay_out(tmp_path / "downloads", parts, prefix="replay-")
    with pytest.raises(SystemExit, match="could carry record-level values: spm-refusal.regional.engine-shipped.json"):
        replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ={})
    assert not (tmp_path / "out" / "replay.json").exists()


class PassesFor(str):
    """A str that compares and hashes as ``target`` while holding other characters."""

    def __new__(cls, text, target):
        made = super().__new__(cls, text)
        made.target = target
        return made

    def __eq__(self, other):
        return other == self.target

    def __hash__(self):
        return hash(self.target)


def test_strings_that_pass_for_expected_ones_are_withheld():
    # A str subclass can equal an allowlisted name in every comparison and
    # lookup while JSON writes its own characters. It is withheld.
    error = type("Error", (ValueError,), {"__str__": lambda self: PassesFor("county 99991", replay.SPM_COMPOSITION_MESSAGE)})
    error.__name__ = PassesFor("County99991Error", "ValueError")
    exc = error()
    exc.code = PassesFor("COUNTY_99991", replay.CLAIMS["spm_code"])
    assert type(exc).__name__ in replay.EXPECTED_EXCEPTION_TYPES and str(exc) in replay.EXPECTED_EXCEPTION_MESSAGES
    assert replay.exception_record(exc) == {"exception_type_withheld": True, "code_withheld": True}
    marked = {"code": exc.code, "message": str(exc), "exception_type": type(exc).__name__,
              "stderr_status": PassesFor("county 99991", "empty")}
    assert replay.record_level_paths(marked) == ["$.code", "$.message", "$.exception_type", "$.stderr_status"]
    assert replay.allowlisted(PassesFor("county_99991", "bool"), replay.DTYPE_NAMES) == replay.WITHHELD_LABEL


def test_exception_parts_that_raise_when_read_are_withheld():
    class Unreadable(ValueError):
        @property
        def code(self):
            raise RuntimeError("county 99991")

        def __str__(self):
            raise RuntimeError("county 99991")

    assert replay.exception_record(Unreadable()) == {"exception_type_withheld": True, "code_withheld": True}


PASSING_MODEL = (
    "import numpy as np\n"
    "class PassesFor(str):\n"
    "    def __new__(cls, text, target):\n"
    "        made = super().__new__(cls, text)\n"
    "        made.target = target\n"
    "        return made\n"
    "    def __eq__(self, other):\n"
    "        return other == self.target\n"
    "    def __hash__(self):\n"
    "        return hash(self.target)\n"
    "class Refusal(ValueError):\n"
    "    code = PassesFor('COUNTY_99991', 'SPM_COMPOSITION_REQUIRED')\n"
    "    def __str__(self):\n"
    f"        return PassesFor('county 99991', {replay.SPM_COMPOSITION_MESSAGE!r})\n"
    "Refusal.__name__ = PassesFor('County99991Error', 'SPMInputError')\n"
    "class Microsimulation:\n"
    f"    spm_config = {replay.SPM_CONFIG!r}\n"
    "    def __init__(self, **kwargs):\n"
    "        pass\n"
    "    def calculate(self, variable, year):\n"
    "        if variable == 'spm_unit_spm_threshold':\n"
    "            raise Refusal()\n"
    "        return type('Calculation', (), {'values': np.array([1.0]), '__len__': lambda self: 1})()\n"
)


@pytest.mark.parametrize("in_child", [False, True])
def test_model_strings_that_pass_for_expected_ones_are_recorded_withheld(tmp_path, monkeypatch, capfd, in_child):
    # The same through the real run_model, in the part's worker or in its
    # own child: the part is written, with fixed labels in place of the strings.
    (tmp_path / "policyengine_us.py").write_text(PASSING_MODEL)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    national_model = "lambda path, work: replay.run_model(path, (2026,))" if not in_child else "replay.national_model"
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.dataset = lambda *args: (Path({str(tmp_path / 'mock.h5')!r}), {{}})
        replay.available_memory_kb = lambda: None
        replay.national_model = {national_model}
    """)
    out = tmp_path / "out" / "parts"
    assert replay.main(part_args("spm_refusal", "national", out, "--work", str(tmp_path / "work"))) == 0
    captured = capfd.readouterr()
    text = (out / replay.part_file("spm_refusal", "national", "engine-shipped")).read_text()
    assert "99991" not in text + captured.out + captured.err
    threshold = json.loads(text)["whole_file"]["threshold"]["2026"]
    assert threshold == {"raised": True, "exception_type_withheld": True, "code_withheld": True}


def test_the_summary_names_only_codes_and_stderr_statuses_the_replay_expects():
    # Parts made before the allowlists: the summary quotes no code and no
    # stderr status the replay does not expect, and the guard refuses both.
    parts = fake_parts()
    parts[("spm_refusal", "regional", "engine-shipped")]["subsets"]["failing"]["model"]["threshold"]["2026"]["code"] = "COUNTY_99991"
    parts[("spm_refusal", "national", "engine-shipped")]["whole_file"] = {
        "ran": False, "returncode": 1, "killed_by_signal": None, "stderr_status": "county 99991",
    }
    pair = parts[("wic_pair", "national", "engine-shipped")]
    pair["parts"]["wic_loaded"] = {"returncode": 1, "outcome": "crashed", "payload": None, "stderr_status": "county 99991"}
    del pair["difference"]
    summary = replay.summarize(parts)
    assert "99991" not in json.dumps(summary) + replay.render_markdown(summary)
    assert summary["claims"][8]["measured"] is None
    real_code = answers(parts)["regional-spm-composition"]["real_code"]
    assert "raises `SPMInputError` (code withheld)" in real_code
    assert real_code.endswith("National whole file: did not finish (exit 1): stderr withheld")
    assert answers(parts)["wic-pair"]["real_code"] == "measure.py crashed in wic_loaded (exit 1): stderr withheld"
    for status in ("county 99991", "traceback"):
        assert replay.record_level_paths({"stderr_status": status}) == ["$.stderr_status"]


def test_a_refusal_the_replay_did_not_raise_is_withheld(tmp_path, monkeypatch, capfd):
    # Model code can raise the replay's own refusal type; only the replay's
    # own refusals reach the log with their message.
    (tmp_path / "stand_in_dependency.py").write_text(
        "import replay\n"
        "def load(*args):\n"
        "    raise replay.ReplayRefusal('cannot load county 99991')\n"
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        import stand_in_dependency
        replay.dataset = lambda *args: (Path({str(tmp_path / 'mock.h5')!r}), {{}})
        replay.part_spm_composition = stand_in_dependency.load
    """)
    out = tmp_path / "out" / "parts"
    assert replay.main(part_args("spm_composition", "regional", out)) == 1
    captured = capfd.readouterr()
    assert "99991" not in captured.out + captured.err
    assert json.loads(captured.err) == {"exception_type_withheld": True, "code_withheld": True, "diagnostics": replay.stream_counts()}
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(SystemExit, match="--work already exists; use a fresh scratch path"):
        replay.main(part_args("spm_refusal", "regional", out, "--work", str(existing)))


@pytest.mark.parametrize("names", [{"warnings": {"County99991Warning": 1}}, {"logging": {"county_99991": {"WARNING": 1}}}])
def test_diagnostics_hold_counts_only(names):
    assert replay.record_level_paths({"diagnostics": replay.stream_counts()}) == []
    assert replay.record_level_paths({"diagnostics": {**replay.stream_counts(), **names}}) == ["$.diagnostics"]
    assert replay.record_level_paths({"diagnostics": {**replay.stream_counts(), "stderr lines": -1}}) == ["$.diagnostics"]


def stand_in_part(tmp_path, monkeypatch, body: str):
    """A wic_mapping part that runs ``body`` in its worker and returns a one-row payload."""
    replay_driver(tmp_path, monkeypatch, "\n".join([
        "import atexit, os, sys",
        "from pathlib import Path",
        f"replay.dataset = lambda *args: (Path({str(tmp_path / 'mock.h5')!r}), {{}})",
        "def part(path, file_key):",
        textwrap.indent(textwrap.dedent(body).strip("\n"), "    "),
        "    return {'rows': 1}",
        "replay.part_wic_mapping = part",
    ]))
    return tmp_path / "out" / "parts"


def test_output_after_the_part_ends_is_counted_not_forwarded(tmp_path, monkeypatch, capfd):
    out = stand_in_part(tmp_path, monkeypatch, """
        atexit.register(lambda: print("county 99991 atexit", file=sys.stderr))
        os.write(1, b"county 99991 native")
    """)
    assert replay.main(part_args("wic_mapping", "national", out)) == 0
    captured = capfd.readouterr()
    text = (out / replay.part_file("wic_mapping", "national", "py-6.2.5")).read_text()
    assert "99991" not in text + captured.out + captured.err
    assert json.loads(text)["diagnostics"] == {
        "stdout lines": 1, "stdout bytes": 19, "stderr lines": 1, "stderr bytes": 20,
    }
    assert not list((tmp_path / "stages").iterdir())


def test_warning_class_and_logger_names_reach_no_output(tmp_path, monkeypatch, capfd):
    # The reviewer's case: a regional model puts a county marker in a warning
    # class and a logger name. The part records counts of the lines they print.
    out = stand_in_part(tmp_path, monkeypatch, """
        import logging, warnings
        warnings.warn("plain message", type("County99991Warning", (UserWarning,), {}))
        logging.getLogger("county_99991").warning("plain message")
    """)
    assert replay.main(part_args("wic_mapping", "regional", out)) == 0
    captured = capfd.readouterr()
    text = (out / replay.part_file("wic_mapping", "regional", "py-6.2.5")).read_text()
    assert "99991" not in text + captured.out + captured.err
    diagnostics = json.loads(text)["diagnostics"]
    assert diagnostics.keys() == replay.stream_counts().keys() and diagnostics["stderr lines"] >= 2


def test_an_interrupted_worker_leaves_only_counts(tmp_path, monkeypatch, capfd):
    out = stand_in_part(tmp_path, monkeypatch, """
        raise KeyboardInterrupt("county 99991")
    """)
    assert replay.main(part_args("wic_mapping", "national", out)) == 1
    captured = capfd.readouterr()
    assert "99991" not in captured.out + captured.err
    failure = json.loads(captured.err)
    assert failure["worker"] == "wrote no result" and failure["returncode"] != 0
    assert failure["diagnostics"]["stderr lines"] > 1  # the worker's traceback, counted
    assert not list(out.glob("*.json"))
    assert not list((tmp_path / "stages").iterdir())


def test_a_worker_gets_none_of_the_files_actions_reads_back(tmp_path, monkeypatch):
    # Code that knows it runs in Actions could write into the step summary,
    # the job's outputs or its environment; the worker gets none of those files.
    files = {name: tmp_path / f"{name.lower()}.txt" for name in replay.ACTIONS_FILE_COMMANDS}
    for name, path in files.items():
        path.touch()
        monkeypatch.setenv(name, str(path))
    monkeypatch.setenv("GITHUB_RUN_ID", "7")
    seen = tmp_path / "seen.json"
    out = stand_in_part(tmp_path, monkeypatch, f"""
        import json
        for name in {list(replay.ACTIONS_FILE_COMMANDS)!r}:
            if name in os.environ:
                Path(os.environ[name]).write_text("county 99991")
        Path({str(seen)!r}).write_text(json.dumps(sorted(os.environ)))
    """)
    assert replay.main(part_args("wic_mapping", "national", out)) == 0
    assert all(path.read_text() == "" for path in files.values())
    assert not set(json.loads(seen.read_text())) & set(replay.ACTIONS_FILE_COMMANDS)
    record = json.loads((out / replay.part_file("wic_mapping", "national", "py-6.2.5")).read_text())
    assert record["run"]["github_run_id"] == "7"


def test_one_deadline_covers_both_streams(tmp_path, monkeypatch):
    # A process the worker started holds both of its streams open after the
    # worker exits: the replay waits once for the two, not once for each.
    pid = tmp_path / "pid"
    monkeypatch.setattr(replay, "STREAM_DRAIN_SECONDS", 1.5)
    monkeypatch.setattr(replay, "worker_command", lambda: [sys.executable, "-c", (
        "import subprocess, sys\n"
        "held = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(8)'])\n"
        f"open({str(pid)!r}, 'w').write(str(held.pid))\n"
    )])
    started = time.monotonic()
    try:
        with pytest.raises(SystemExit, match="stayed open after it exited"):
            replay.run_worker([])
        assert time.monotonic() - started < 2.7
    finally:
        os.kill(int(pid.read_text()), signal.SIGKILL)


def test_worker_warnings_and_logging_behave_as_without_the_replay(tmp_path, monkeypatch):
    observed = tmp_path / "observed.json"
    out = stand_in_part(tmp_path, monkeypatch, f"""
        import json, logging, warnings
        warnings.warn("county 99991 outside")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            warnings.warn("county 99991 inside")
        handled = []
        logger = logging.getLogger("stand_in_consumer")
        logger.addHandler(type("H", (logging.Handler,), {{"emit": lambda self, record: handled.append(record)}})())
        logger.warning("county 99991 logging")
        Path({str(observed)!r}).write_text(json.dumps({{"caught": len(caught), "handled": len(handled)}}))
    """)
    assert replay.main(part_args("wic_mapping", "national", out)) == 0
    assert json.loads(observed.read_text()) == {"caught": 1, "handled": 1}
    diagnostics = json.loads((out / replay.part_file("wic_mapping", "national", "py-6.2.5")).read_text())["diagnostics"]
    # Python prints the warning outside catch_warnings (message and source line); the logger's own handler takes the record.
    assert diagnostics["stderr lines"] == 2


NAMED_MODEL = """\
import logging, warnings
import numpy as np

class Microsimulation:
    spm_config = {'county': '99991'}

    def __init__(self, **kwargs):
        warnings.warn('plain message', type('County99991Warning', (UserWarning,), {}))
        logging.getLogger('county_99991').warning('plain message')

    def calculate(self, variable, year):
        return type('Calculation', (), {'values': np.array([1.0]), '__len__': lambda self: 1})()
"""


@pytest.mark.parametrize("in_child", [False, True])
def test_national_model_names_reach_no_output(tmp_path, monkeypatch, capfd, in_child):
    # The reviewer's case on the national model, in the part's worker or in
    # its own child: a warning class, a logger name and the SPM configuration
    # carry a county marker. The part records counts and a withheld flag.
    (tmp_path / "policyengine_us.py").write_text(NAMED_MODEL)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    national_model = "lambda path, work: replay.run_model(path, (2026,))" if not in_child else "replay.national_model"
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.dataset = lambda *args: (Path({str(tmp_path / 'mock.h5')!r}), {{}})
        replay.available_memory_kb = lambda: None
        replay.national_model = {national_model}
    """)
    out = tmp_path / "out" / "parts"
    assert replay.main(part_args("spm_refusal", "national", out, "--work", str(tmp_path / "work"))) == 0
    captured = capfd.readouterr()
    text = (out / replay.part_file("spm_refusal", "national", "engine-shipped")).read_text()
    assert "99991" not in text + captured.out + captured.err
    record = json.loads(text)
    whole = record["whole_file"]
    assert whole["spm_config_withheld"] is True and "spm_config" not in whole
    diagnostics = whole["diagnostics"] if in_child else record["diagnostics"]
    assert diagnostics.keys() == replay.stream_counts().keys() and diagnostics["stderr lines"] >= 3


CONSUMER = """\
import json, logging, warnings
from pathlib import Path

def consume(observed):
    warnings.warn("county 99991 outside")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        warnings.warn("county 99991 inside")
    handled = []
    logger = logging.getLogger("stand_in_consumer")
    logger.addHandler(type("H", (logging.Handler,), {"emit": lambda self, record: handled.append(record)})())
    logger.warning("county 99991 logging")
    Path(observed).write_text(json.dumps({"caught": len(caught), "handled": len(handled)}))
"""


def test_model_worker_keeps_warnings_and_logging_as_python_does(tmp_path, monkeypatch):
    # The --run-model worker: the model's own warning capture and log handler work as without the replay.
    observed = tmp_path / "observed.json"
    (tmp_path / "stand_in_consumer.py").write_text(CONSUMER)
    (tmp_path / "policyengine_us.py").write_text(
        "import numpy as np\n"
        "import stand_in_consumer\n"
        "class Microsimulation:\n"
        f"    spm_config = {replay.SPM_CONFIG!r}\n"
        "    def __init__(self, **kwargs):\n"
        f"        stand_in_consumer.consume({str(observed)!r})\n"
        "    def calculate(self, variable, year):\n"
        "        return type('Calculation', (), {'values': np.array([1.0]), '__len__': lambda self: 1})()\n"
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    result = replay.run_model_in_child(tmp_path / "national.h5", tmp_path)
    assert result["ran"] is True and result["spm_config"] == replay.SPM_CONFIG
    assert json.loads(observed.read_text()) == {"caught": 1, "handled": 1}
    # Python prints the warning outside catch_warnings: its message and source line.
    assert result["diagnostics"]["stderr lines"] == 2


MEASURE_CONSUMER = """\
import json, logging, sys, warnings
from pathlib import Path

def main():
    out = Path(sys.argv[sys.argv.index("--out") + 1])
    warnings.warn("county 99991 outside")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        warnings.warn("county 99991 inside")
    # Under Python's default filters a script's own DeprecationWarning shows.
    with warnings.catch_warnings(record=True) as deprecated:
        warnings.warn("county 99991 deprecated", DeprecationWarning)
    handled = []
    logger = logging.getLogger("stand_in_consumer")
    logger.addHandler(type("H", (logging.Handler,), {"emit": lambda self, record: handled.append(record)})())
    logger.warning("county 99991 logging")
    (out / "observed.json").write_text(json.dumps({"caught": len(caught), "deprecated": len(deprecated), "handled": len(handled)}))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
"""


def test_measure_worker_keeps_warnings_and_logging_as_python_does(tmp_path):
    # The --run-measure worker against ``python measure.py`` itself.
    script = tmp_path / "measure.py"
    script.write_text(f"DATASET_SHA256 = {hashlib.sha256(b'synthetic').hexdigest()!r}\n" + MEASURE_CONSUMER)
    data = tmp_path / "national.h5"
    data.write_bytes(b"synthetic")
    (tmp_path / "plain").mkdir()
    (tmp_path / "replayed").mkdir()
    plain = subprocess.run(
        [sys.executable, "-u", str(script), "--out", str(tmp_path / "plain")], capture_output=True, stdin=subprocess.DEVNULL,
    )
    assert plain.returncode == 0
    returncode, diagnostics = replay.run_worker([
        "--run-measure", str(script), str(tmp_path / "outcome.json"), str(data), "--out", str(tmp_path / "replayed"),
    ])
    assert returncode == 0 and json.loads((tmp_path / "outcome.json").read_text()) == "ran"
    observed = json.loads((tmp_path / "replayed" / "observed.json").read_text())
    assert observed == json.loads((tmp_path / "plain" / "observed.json").read_text()) == {"caught": 1, "deprecated": 1, "handled": 1}
    assert diagnostics["stderr lines"] == plain.stderr.count(b"\n") == 2
    assert diagnostics["stderr bytes"] == len(plain.stderr)


def test_measure_worker_runs_measures_load_time_code_once_as_python_does(tmp_path, monkeypatch):
    # measure.py beside replay.py warns while it loads. Python shows a
    # script's own DeprecationWarning, runs that code once, and makes the
    # script the __main__ module.
    scripts = tmp_path / "root" / "scripts"
    scripts.mkdir(parents=True)
    shutil.copy(ROOT / "scripts" / "replay.py", scripts)
    shutil.copy(ROOT / "scripts" / "rules.py", scripts)
    (scripts / "measure.py").write_text(
        "import warnings\n"
        "DATASET_REPO, DATASET_FILE, DATASET_REVISION = 'repo', 'file.h5', 'revision'\n"
        f"DATASET_SHA256 = {hashlib.sha256(b'synthetic').hexdigest()!r}\n"
        "ENTITY_TABLES = ('person',)\n"
        "CHECK_COLUMNS = ('age',)\n"
        "warnings.warn('county 99991 deprecated at load', DeprecationWarning)\n"
        "warnings.warn('county 99991 at load')\n"
        "def main():\n"
        "    import sys\n"
        "    return 0 if sys.modules['__main__'].__dict__ is globals() else 3\n"
        "if __name__ == '__main__':\n"
        "    raise SystemExit(main())\n"
    )
    data = tmp_path / "national.h5"
    data.write_bytes(b"synthetic")
    plain = subprocess.run([sys.executable, "-u", str(scripts / "measure.py")], capture_output=True, stdin=subprocess.DEVNULL)
    assert plain.returncode == 0 and plain.stderr.count(b"\n") == 4
    monkeypatch.setattr(replay, "worker_command", lambda: [sys.executable, "-u", str(scripts / "replay.py")])
    returncode, diagnostics = replay.run_worker(
        ["--run-measure", str(scripts / "measure.py"), str(tmp_path / "outcome.json"), str(data)]
    )
    assert returncode == 0 and json.loads((tmp_path / "outcome.json").read_text()) == "ran"
    assert (diagnostics["stderr lines"], diagnostics["stderr bytes"]) == (4, len(plain.stderr))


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
    labels = pd.Series(["a", "b", "<missing>", "a", "a"], dtype=object)
    assert replay.nulls_by_label(isna, labels) == {
        "<missing>": {"rows": 1, "nulls": 1},
        "a": {"rows": 3, "nulls": 2},
        "b": {"rows": 1, "nulls": 0},
    }


def test_wic_and_composition_bucket_unexpected_stored_channels(tmp_path, monkeypatch, capfd):
    frames = us_frames(8, failing_every=1)
    people = frames["person"].drop_duplicates("person_spm_unit_id").copy()
    people["person_support_channel"] = [
        "acs_2024_1yr", "asec", "puf_tax_detail", None, "county 99991", "county 99991", "other", "<missing>",
    ]
    people["would_claim_wic"] = [True, False, True, False, None, True, None, False]
    frames["person"] = people
    path = tmp_path / "mock.h5"
    write_h5(path, frames, "fixed")
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.dataset = lambda *args: (Path({str(path)!r}), {{}})
        replay.spm_source_check = lambda: {{}}
    """)
    monkeypatch.setattr(replay, "source_check_failures", lambda check: [])
    out = tmp_path / "out" / "parts"

    records = {}
    for part in ("wic_nulls", "spm_composition"):
        assert replay.main(part_args(part, "regional", out)) == 0
        captured = capfd.readouterr()
        text = (out / replay.part_file(part, "regional", "engine-shipped")).read_text()
        assert "county 99991" not in text + captured.out + captured.err
        records[part] = json.loads(text)
        assert records[part]["distinct_other_channels"] == 3
    assert records["wic_nulls"]["by_channel"] == {
        "<missing>": {"rows": 1, "nulls": 0},
        "acs_2024_1yr": {"rows": 1, "nulls": 0},
        "asec": {"rows": 1, "nulls": 0},
        "puf_tax_detail": {"rows": 1, "nulls": 0},
        "other": {"rows": 4, "nulls": 2},
    }
    assert records["spm_composition"]["units_without_adult_by_member_channels"] == {
        "<missing>": 1, "acs_2024_1yr": 1, "asec": 1, "puf_tax_detail": 1, "other": 4,
    }


def test_value_types_split_present_and_missing():
    series = pd.Series([True, pd.NA, False, None], dtype=object)
    assert replay.value_types(series) == {
        "present": {"bool": 2},
        "missing": {"NAType": 1, "NoneType": 1},
    }


def test_value_types_name_only_the_types_the_replay_expects():
    # Unpickling a stored object lets the file choose its class, and so the class's name.
    County99991 = type("County99991", (), {})
    series = pd.Series([True, County99991(), np.float64(1.0), float("nan")], dtype=object)
    assert replay.value_types(series) == {
        "present": {"bool": 1, "float64": 1, replay.WITHHELD_LABEL: 1},
        "missing": {"float": 1},
    }
    assert replay.record_level_paths({"value_types": replay.value_types(series)}) == []
    assert replay.value_types(pd.Series(np.zeros(2, dtype="U7"))) == {"dtype": {replay.WITHHELD_LABEL: 2}}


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


@pytest.mark.parametrize("file_key, part", [("national", "national_model"), ("regional", "regional_subsets")])
@pytest.mark.parametrize("fails", [False, True])
def test_spm_part_owns_only_the_scratch_folder_it_creates(tmp_path, monkeypatch, file_key, part, fails):
    monkeypatch.chdir(tmp_path)
    existing = tmp_path / "replay-work"
    existing.mkdir()
    keep = existing / "keep"
    keep.write_text("keep me")
    work_seen = []

    def probe(path, work):
        assert work.is_dir() and work != existing
        work_seen.append(work)
        (work / "scratch").touch()
        if fails:
            raise RuntimeError("synthetic failure")
        return {}

    monkeypatch.setattr(replay, part, probe)
    path = tmp_path / "fixture.h5"
    with pytest.raises(SystemExit, match="--work already exists"):
        replay.part_spm_refusal(path, file_key, existing)
    assert not work_seen
    if fails:
        with pytest.raises(RuntimeError, match="synthetic failure"):
            replay.part_spm_refusal(path, file_key)
    else:
        replay.part_spm_refusal(path, file_key)
    assert len(work_seen) == 1 and not work_seen[0].exists()
    assert keep.read_text() == "keep me"


def test_subset_writer_refuses_to_overwrite_a_file(tmp_path):
    target = tmp_path / "subset.h5"
    target.write_text("keep me")
    with pytest.raises(FileExistsError):
        replay.write_subset(tmp_path / "source.h5", target, {}, {}, 2024)
    assert target.read_text() == "keep me"


def test_spm_control_refuses_a_failing_unit_introduced_by_family_closure(tmp_path, monkeypatch):
    frames = us_frames(2, 2)
    frames["person"]["person_family_id"] = 1
    frames["family"] = frames["family"].iloc[:1]
    path = tmp_path / "regional.h5"
    write_h5(path, frames, "fixed")
    modeled = []
    monkeypatch.setattr(replay, "run_model", lambda path: modeled.append(path.name) or fake_model(path))
    work = tmp_path / "work"
    with pytest.raises(SystemExit, match="closed control contains an SPM unit with no classified adult"):
        replay.part_spm_refusal(path, "regional", work)
    assert modeled == ["subset-failing.h5"]
    assert not work.exists()


def test_national_model_is_skipped_when_memory_is_short(tmp_path, monkeypatch):
    monkeypatch.setattr(replay, "available_memory_kb", lambda: 1 << 20)
    result = replay.national_model(tmp_path / "national.h5", tmp_path / "work")
    assert result["ran"] is False and "MemAvailable is 1,048,576 kB" in result["skipped"]
    assert result["memory"] == {"available_kb": 1 << 20, "required_kb": replay.NATIONAL_MODEL_MIN_AVAILABLE_KB}


@pytest.mark.parametrize("returncode, status", [
    (-9, {"returncode": -9, "killed_by_signal": 9}),
    # SIGUSR1 and an exit status a dependency chose: the replay names neither.
    (-10, {"returncode_withheld": True, "killed_by_signal": None}),
    (57, {"returncode_withheld": True, "killed_by_signal": None}),
])
def test_a_killed_model_child_is_recorded(tmp_path, monkeypatch, returncode, status):
    def kill(command, *, stdin, stdout, stderr, env):
        os.write(stderr, b"county 99991")
        return subprocess.CompletedProcess(command, returncode)

    monkeypatch.setattr(replay.subprocess, "run", kill)
    existing = tmp_path / "model.json"
    existing.write_text("keep me")
    result = replay.run_model_in_child(tmp_path / "national.h5", tmp_path)
    assert list(tmp_path.iterdir()) == [existing]
    assert existing.read_text() == "keep me"
    assert result == {
        "ran": False,
        **status,
        "stderr_status": "withheld",
        "diagnostics": {**replay.stream_counts(), "stderr lines": 1, "stderr bytes": 12},
        "seconds": result["seconds"],
    }
    assert replay.record_level_paths(result) == []


def test_available_memory_reads_meminfo(tmp_path):
    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemTotal:       16384000 kB\nMemFree:         1000 kB\nMemAvailable:   12345678 kB\n")
    assert replay.available_memory_kb(meminfo) == 12345678
    assert replay.available_memory_kb(tmp_path / "absent") is None


def stand_in_measure(tmp_path, main_body: str, extra: str = "") -> Path:
    """A scripts/measure.py whose ``main()`` runs ``main_body``, under ``tmp_path/root``."""
    scripts = tmp_path / "root" / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "measure.py").write_text(
        "import functools, json, os, signal, sys\n"
        "from pathlib import Path\n"
        f"DATASET_SHA256 = {hashlib.sha256(b'synthetic').hexdigest()!r}\n"
        + extra
        + "def main():\n"
        "    part = sys.argv[sys.argv.index('--part') + 1]\n"
        "    out = Path(sys.argv[sys.argv.index('--out') + 1])\n"
        + textwrap.indent(textwrap.dedent(main_body).strip("\n"), "    ")
        + "\n    return 0\n"
    )
    data = tmp_path / "national.h5"
    data.write_bytes(b"synthetic")
    return data


def test_wic_pair_records_a_killed_and_a_refusing_measure(tmp_path, monkeypatch):
    # wic_loaded kills itself (as the kernel does for memory); wic_stored
    # refuses as measure.py does, with its own raise SystemExit("...").
    data = stand_in_measure(tmp_path, """
        if part == 'wic_loaded':
            print('county 99991', file=sys.stderr, flush=True)
            os.kill(os.getpid(), signal.SIGKILL)
        raise SystemExit('this release has no takes_up_wic_if_eligible input')
    """)
    monkeypatch.setattr(replay, "ROOT", tmp_path / "root")
    result = replay.part_wic_pair(data, "national", tmp_path / "stage")
    loaded, stored = result["parts"]["wic_loaded"], result["parts"]["wic_stored"]
    assert (loaded["returncode"], loaded["outcome"], loaded["stderr_status"]) == (-9, "crashed", "withheld")
    assert (stored["returncode"], stored["outcome"], stored["stderr_status"]) == (1, "refused", "withheld")
    assert "99991" not in json.dumps(result)
    assert "this release has no" not in json.dumps(result)
    assert replay.record_level_paths(result) == []
    assert "difference" not in result


def test_a_refusal_whose_process_then_exits_0_is_a_crash(tmp_path, monkeypatch):
    # measure.py refuses, then an atexit callback ends its process with status 0.
    data = stand_in_measure(tmp_path, """
        import atexit
        atexit.register(os._exit, 0)
        raise SystemExit('this release has no takes_up_wic_if_eligible input')
    """)
    monkeypatch.setattr(replay, "ROOT", tmp_path / "root")
    result = replay.part_wic_pair(data, "national", tmp_path / "stage")
    for record in result["parts"].values():
        assert (record["returncode"], record["outcome"]) == (0, "crashed")


DEPENDENCY_EXITS = {
    "exit 1": "raise SystemExit(1)",
    "exit 0": "raise SystemExit(0)",
    "exit with a refusal's text": "raise SystemExit('this release has no takes_up_wic_if_eligible input')",
    # The reviewer's case: no Python frame of its own, called from measure.py's code.
    "partial(sys.exit)": "fatal = functools.partial(sys.exit, 'fatal dependency startup error')",
}


@pytest.mark.parametrize("case", DEPENDENCY_EXITS)
def test_wic_pair_records_dependency_system_exit_as_a_crash(tmp_path, monkeypatch, capfd, case):
    (tmp_path / "root" / "scripts").mkdir(parents=True)
    (tmp_path / "root" / "scripts" / "stand_in_dependency.py").write_text(
        "import functools, logging, sys, warnings\n"
        "print('county 99991 stdout')\n"
        "print('county 99991 stderr', file=sys.stderr)\n"
        "with warnings.catch_warnings(record=True):\n"
        "    warnings.warn('county 99991 warning')\n"
        "logging.getLogger('stand_in_dependency').warning('county 99991 logging')\n"
        "print('this release has no takes_up_wic_if_eligible input', file=sys.stderr)\n"
        + DEPENDENCY_EXITS[case] + "\n"
    )
    shutil.move(tmp_path / "root", tmp_path / "held")
    data = stand_in_measure(tmp_path, """
        import stand_in_dependency
        stand_in_dependency.fatal()
    """)
    shutil.copy(tmp_path / "held" / "scripts" / "stand_in_dependency.py", tmp_path / "root" / "scripts")
    monkeypatch.setattr(replay, "ROOT", tmp_path / "root")
    result = replay.part_wic_pair(data, "national", tmp_path / "stage")
    code = {"exit 0": 0}.get(case, 1)
    for part in result["parts"].values():
        assert (part["returncode"], part["outcome"], part["stderr_status"]) == (code, "crashed", "withheld")
        # Two prints to stderr and the logging module's last-resort line; the
        # recorded warning stays inside the dependency's catch_warnings.
        assert (part["diagnostics"]["stdout lines"], part["diagnostics"]["stderr lines"]) == (1, 3)
    captured = capfd.readouterr()
    assert "99991" not in json.dumps(result) + captured.out + captured.err
    assert "this release has no" not in json.dumps(result) + captured.out + captured.err


MEASURE_ENDINGS = """\
import contextlib, functools, sys

class Refusal(ValueError):
    pass

@contextlib.contextmanager
def log_safe(context):
    try:
        yield
    except Refusal as exc:
        raise SystemExit(f"{context}: {exc}") from None
    except Exception:
        raise SystemExit(2) from None

fatal = functools.partial(sys.exit, "fatal dependency startup error")

def own():
    raise SystemExit("bad hash")

def refusal():
    with log_safe("ctx"):
        raise Refusal("stored ids repeat")

def failure():
    with log_safe("ctx"):
        int("county 99991")

def partial():
    fatal()

def direct():
    sys.exit("measure called sys.exit")

def reraised():
    try:
        fatal()
    except SystemExit:
        raise

# A dependency's own Python frame, raising the text of a refusal.
dependency = {}
exec("def fail():\\n    raise SystemExit('this release has no takes_up_wic_if_eligible input')\\n", dependency)

def reraised_instance():
    try:
        fatal()
    except SystemExit as exc:
        raise exc

def reraised_dependency():
    try:
        dependency["fail"]()
    except SystemExit as exc:
        raise exc from None

# A refusal's raise statement compiled elsewhere and run in this module's
# namespace, as a dependency could with sys._getframe(1).f_globals.
def forged():
    exec("raise SystemExit('this release has no takes_up_wic_if_eligible input')", globals())
"""


@pytest.mark.parametrize("ending, refused", [
    ("own", True), ("refusal", True), ("failure", False), ("partial", False), ("direct", False), ("reraised", False),
    # measure.py raising a dependency's exit again adds its own raise to the
    # traceback, but the exit began elsewhere: the innermost entry decides.
    ("reraised_instance", False), ("reraised_dependency", False), ("forged", False),
])
def test_only_measures_own_raise_statement_is_a_refusal(tmp_path, ending, refused):
    script = tmp_path / "measure.py"
    script.write_text(MEASURE_ENDINGS)
    module = replay.load_measure(script)
    with pytest.raises(SystemExit) as stopped:
        getattr(module, ending)()
    assert replay.measure_refusal(module, stopped.value) is refused
    # The same code loaded twice is another module: its frames are not this one's.
    assert replay.measure_refusal(replay.load_measure(script), stopped.value) is False


def measure_refusing_functions(source: str) -> set[str]:
    """The functions of a script that hold a ``raise SystemExit(...)`` with a non-integer argument."""
    found = set()
    for function in ast.walk(ast.parse(source)):
        if isinstance(function, ast.FunctionDef):
            for node in ast.walk(function):
                if (
                    isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)
                    and getattr(node.exc.func, "id", None) == "SystemExit" and node.exc.args
                    and not (isinstance(node.exc.args[0], ast.Constant) and isinstance(node.exc.args[0].value, int))
                ):
                    found.add(function.name)
    return found


def test_the_real_measures_refusals_count_as_refusals(tmp_path, monkeypatch):
    # Each raise SystemExit("...") the real measure.py holds, reached in place.
    script = ROOT / "scripts" / "measure.py"
    assert measure_refusing_functions(script.read_text()) == {
        "fetch_dataset", "require_measured_default", "log_safe", "measure_wic_with_stored_draw",
    }
    module = replay.load_measure(script)
    other = tmp_path / "other.h5"
    other.write_bytes(b"another file")
    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(hf_hub_download=lambda **kwargs: str(other)))
    module.release_default_dataset = lambda: {"name": "another", "sha256": "0" * 64}

    def refuse():
        with module.log_safe("cannot apply the stored draw"):
            raise module.Refusal("stored ids repeat: 2")

    def fail():
        with module.log_safe("cannot apply the stored draw"):
            int("county 99991")

    def simulation(variables):
        return lambda: types.SimpleNamespace(tax_benefit_system=types.SimpleNamespace(variables=variables))

    cases = {
        "fetch_dataset": (module.fetch_dataset, True),
        "require_measured_default": (module.require_measured_default, True),
        "log_safe refusal": (refuse, True),
        "log_safe failure": (fail, False),
        "no take-up input": (simulation({}), True),
        "neutralized take-up input": (simulation({"takes_up_wic_if_eligible": types.SimpleNamespace(is_neutralized=True)}), True),
    }
    for name, (call, refused) in cases.items():
        if name.endswith("take-up input"):
            module.build_simulation = call
            call = lambda: module.measure_wic_with_stored_draw(other)  # noqa: E731
        with pytest.raises(SystemExit) as stopped:
            call()
        assert replay.measure_refusal(module, stopped.value) is refused, name


@pytest.mark.parametrize("payload", [
    # The reviewer's case: measure.py writes 17 ids into each WIC file.
    "{'ids': list(range(17))}",
    # Fewer numbers than the guard's list limit, and a string, under fields
    # measure.py does not write or that hold no list or string.
    "{'wic_as_loaded': 2.0, 'note': 'county 99991'}",
    "{'wic_as_loaded': list(range(16))}",
    "{'join': {'simulation_ids': 'county 99991'}}",
])
def test_wic_pair_never_replaces_or_publishes_a_rejected_file(tmp_path, monkeypatch, payload):
    data = stand_in_measure(tmp_path, f"""
        out.mkdir(parents=True, exist_ok=True)
        name = {{'wic_loaded': 'wic-loaded.json', 'wic_stored': 'wic-stored.json'}}[part]
        (out / name).write_text(json.dumps({payload}))
    """)
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.ROOT = Path({str(tmp_path / 'root')!r})
        replay.dataset = lambda *args: (Path({str(data)!r}), {{}})
        replay.file_hashes = lambda root, paths: {{path: "0" * 64 for path in paths}}
    """)
    job = tmp_path / "out" / "national"
    with pytest.raises(SystemExit, match="record-level"):
        replay.main(part_args("wic_pair", "national", job / "parts"))
    # Nothing reached the folder the failure upload takes, staged files included.
    assert [path.relative_to(job).as_posix() for path in job.rglob("*")] == ["parts"]
    assert not list((tmp_path / "stages").iterdir())


@pytest.mark.parametrize("payload", [
    {"wic_as_loaded": 2.0, "note": "county 99991"},
    {"stored_draw_rows": "county 99991"},
    {"wic_as_loaded": list(range(16))},
    {"join": {"simulation_ids": "county 99991"}},
    {"join": {"check_column_rows_that_differ": {"county_99991": 0}}},
    {"would_claim_wic_is_a_variable": 1},
    {"stored_draw_rows": 2.5},
])
def test_wic_payloads_hold_only_the_fields_measure_writes(payload):
    assert replay.record_level_paths({"parts": {"wic_loaded": {"payload": payload}}}) == ["$.parts.wic_loaded.payload"]


def test_the_recorded_wic_payloads_hold_only_the_fields_measure_writes():
    for name in ("wic-loaded.json", "wic-stored.json"):
        payload = json.loads((RESULTS / "national" / replay.WIC_FOLDER / name).read_text())
        assert replay.valid_wic_payload(payload) and replay.record_level_paths({"payload": payload}) == []


def test_wic_pair_writes_the_checked_payloads_into_the_job_folder(tmp_path, monkeypatch, capfd):
    data = stand_in_measure(tmp_path, """
        out.mkdir(parents=True, exist_ok=True)
        payload = {'wic_loaded': {'wic_as_loaded': 2.0}, 'wic_stored': {'wic_with_stored_draw': 1.0}}[part]
        name = {'wic_loaded': 'wic-loaded.json', 'wic_stored': 'wic-stored.json'}[part]
        (out / name).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\\n")
        print('county 99991')
    """)
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.ROOT = Path({str(tmp_path / 'root')!r})
        replay.dataset = lambda *args: (Path({str(data)!r}), {{}})
        replay.file_hashes = lambda root, paths: {{path: "0" * 64 for path in paths}}
    """)
    job = tmp_path / "out" / "national"
    assert replay.main(part_args("wic_pair", "national", job / "parts")) == 0
    assert "99991" not in capfd.readouterr().out
    record = json.loads((job / "parts" / replay.part_file("wic_pair", "national", "engine-shipped")).read_text())
    for part, name in replay.WIC_PARTS:
        assert json.loads((job / "wic-pair" / name).read_text()) == record["parts"][part]["payload"]
    assert record["difference"] == 1.0
    assert not list((tmp_path / "stages").iterdir())


def test_wic_pair_reads_the_checked_file_and_keeps_the_certified_default_check(tmp_path, monkeypatch, capfd):
    # The reviewer's case: --h5 supplies the file and the Hub is offline. The
    # real measure.py, with the synthetic file's hash as its pinned one, must
    # read the supplied file and still refuse a release whose certified
    # default is another file.
    data = tmp_path / "national.h5"
    data.write_bytes(b"synthetic")
    scripts = tmp_path / "root" / "scripts"
    scripts.mkdir(parents=True)
    source = (ROOT / "scripts" / "measure.py").read_text()
    pinned = f'DATASET_SHA256 = "{replay.measure.DATASET_SHA256}"'
    assert source.count(pinned) == 1
    (scripts / "measure.py").write_text(source.replace(pinned, f'DATASET_SHA256 = "{hashlib.sha256(b"synthetic").hexdigest()}"'))
    shutil.copy(ROOT / "scripts" / "rules.py", scripts)
    stand_ins = tmp_path / "stand_ins"
    (stand_ins / "policyengine_us").mkdir(parents=True)
    (stand_ins / "policyengine_us" / "__init__.py").write_text("")
    (stand_ins / "policyengine_us" / "system.py").write_text(
        f"DEFAULT_DATASET = 'another'\nDEFAULT_DATASET_SHA256 = {'0' * 64!r}\n"
    )
    hub_called = tmp_path / "hub-called"
    (stand_ins / "huggingface_hub.py").write_text(
        "from pathlib import Path\n"
        "def hf_hub_download(**kwargs):\n"
        f"    Path({str(hub_called)!r}).touch()\n"
        "    raise OSError('offline')\n"
    )
    monkeypatch.setenv("PYTHONPATH", str(stand_ins))
    monkeypatch.setattr(replay, "ROOT", tmp_path / "root")
    result = replay.part_wic_pair(data, "national", tmp_path / "stage")
    for part in result["parts"].values():
        assert (part["returncode"], part["outcome"], part["payload"]) == (1, "refused", None)
    assert not hub_called.exists()
    captured = capfd.readouterr()
    assert "sha256" not in json.dumps(result) + captured.out + captured.err


def offline_system(hub_calls: list):
    """A stand-in for policyengine_us.system: a default on the Hub, which is offline."""

    def resolve(dataset):
        hub_calls.append(dataset)
        raise OSError("the Hub is offline")

    return types.SimpleNamespace(
        DEFAULT_DATASET="hf://datasets/owner/repo/file.h5@tag", _resolve_dataset_path=resolve, _verify_default_dataset=lambda path: None,
    )


def test_the_redirect_resolves_only_the_default_to_the_checked_file(tmp_path):
    data = tmp_path / "national.h5"
    data.write_bytes(b"synthetic")
    hub_calls: list = []
    system = offline_system(hub_calls)
    check = system._verify_default_dataset
    loaded = []

    def build():
        loaded.append(system._resolve_dataset_path(system.DEFAULT_DATASET))
        return "simulation"

    module = types.SimpleNamespace(build_simulation=build, DATASET_SHA256=hashlib.sha256(b"synthetic").hexdigest())
    replay.redirect_default_dataset(module, data, load_system=lambda: system)
    assert module.build_simulation() == module.build_simulation() == "simulation"
    assert loaded == [str(data), str(data)] and hub_calls == []
    # The release's own check of the file stays the release's.
    assert system._verify_default_dataset is check
    with pytest.raises(OSError, match="offline"):
        system._resolve_dataset_path("another.h5")
    assert hub_calls == ["another.h5"]


@pytest.mark.parametrize("case", ["no resolver", "no certified check", "a build that skips the default", "the file changed"])
def test_the_redirect_stops_the_part_rather_than_measure_an_unchecked_file(tmp_path, case):
    data = tmp_path / "national.h5"
    data.write_bytes(b"synthetic")
    system = offline_system([])

    def build():
        if case != "a build that skips the default":
            system._resolve_dataset_path(system.DEFAULT_DATASET)
        return "simulation"

    if case == "no resolver":
        del system._resolve_dataset_path
    elif case == "no certified check":
        del system._verify_default_dataset
    module = types.SimpleNamespace(build_simulation=build, DATASET_SHA256=hashlib.sha256(b"synthetic").hexdigest())
    replay.redirect_default_dataset(module, data, load_system=lambda: system)
    if case == "the file changed":
        data.write_bytes(b"changed after the part checked it")
    with pytest.raises(replay.ReplayRefusal):
        module.build_simulation()


def test_measure_builds_every_simulation_in_build_simulation():
    # The redirect wraps build_simulation, so no other function of the real
    # measure.py may name Microsimulation.
    tree = ast.parse((ROOT / "scripts" / "measure.py").read_text())
    (build,) = (node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "build_simulation")
    named = [
        node.lineno for node in ast.walk(tree)
        if (isinstance(node, ast.Name) and node.id == "Microsimulation")
        or (isinstance(node, ast.Attribute) and node.attr == "Microsimulation")
        or (isinstance(node, ast.alias) and "Microsimulation" in (node.name, node.asname))
    ]
    assert named and all(build.lineno <= line <= build.end_lineno for line in named)


# A policyengine_us shaped as 2.2.1's system.py is (read from its source at
# f88982f25e, not from the wheel): Microsimulation() resolves its default
# through the module-level _resolve_dataset_path, a Hub download, and checks
# the file against DEFAULT_DATASET_SHA256.
SHIPPED_SHAPE_SYSTEM = """\
import hashlib
from pathlib import Path

import pandas as pd

DEFAULT_DATASET = "hf://datasets/policyengine/populace-us/populace_us_2024.h5@a-tag"
DEFAULT_DATASET_SHA256 = {digest!r}


def _resolve_dataset_path(dataset_str):
    from huggingface_hub import hf_hub_download

    return hf_hub_download(repo_id="policyengine/populace-us", filename="populace_us_2024.h5", repo_type="dataset", revision="a-tag")


def _verify_default_dataset(file_path):
    if hashlib.sha256(Path(file_path).read_bytes()).hexdigest() != DEFAULT_DATASET_SHA256:
        raise ValueError("the default dataset is not the certified build")


class Microsimulation:
    default_dataset = DEFAULT_DATASET

    def __init__(self, dataset=None):
        uses_country_default = dataset is None
        dataset = self.default_dataset if dataset is None else dataset
        local_path = _resolve_dataset_path(dataset)
        if uses_country_default and dataset == DEFAULT_DATASET:
            _verify_default_dataset(local_path)
        if not str(local_path).endswith(".h5"):
            raise ValueError("File path must end with '.h5' for USSingleYearDataset.")
        self.rows = len(pd.read_hdf(local_path, "person"))
        self.tax_benefit_system = type("System", (), {{"variables": {{"wic": None}}}})()

    def calculate(self, variable, period):
        return pd.Series([1.0, 2.0, 3.0, 4.0])
"""


def shipped_shape(tmp_path, hub: str):
    """The supplied file, a measure.py pinned to its hash, and stand-ins: the
    2.2.1-shaped policyengine_us and a Hub that is offline or serves other
    bytes, logging each call. Returns the file and the Hub's log."""
    data = tmp_path / "national.h5"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pd.DataFrame({"person_id": [11, 12, 13, 14], "would_claim_wic": [True, False, True, True]}).to_hdf(
            data, key="person", format="table"
        )
    digest = hashlib.sha256(data.read_bytes()).hexdigest()
    scripts = tmp_path / "root" / "scripts"
    scripts.mkdir(parents=True)
    pinned = f'DATASET_SHA256 = "{replay.measure.DATASET_SHA256}"'
    (scripts / "measure.py").write_text((ROOT / "scripts" / "measure.py").read_text().replace(pinned, f'DATASET_SHA256 = "{digest}"'))
    shutil.copy(ROOT / "scripts" / "rules.py", scripts)
    stand_ins = tmp_path / "stand_ins"
    (stand_ins / "policyengine_us").mkdir(parents=True)
    (stand_ins / "policyengine_us" / "__init__.py").write_text("from policyengine_us.system import Microsimulation\n")
    (stand_ins / "policyengine_us" / "system.py").write_text(SHIPPED_SHAPE_SYSTEM.format(digest=digest))
    hub_log = tmp_path / "hub-calls"
    other = tmp_path / "other.h5"
    other.write_bytes(b"other bytes")
    serve = "raise OSError('offline')" if hub == "offline" else f"return {str(other)!r}"
    (stand_ins / "huggingface_hub.py").write_text(
        "from pathlib import Path\n"
        "def hf_hub_download(**kwargs):\n"
        f"    with Path({str(hub_log)!r}).open('a') as log:\n"
        "        log.write('called\\n')\n"
        f"    {serve}\n"
    )
    return data, hub_log


@pytest.mark.parametrize("hub", ["offline", "other bytes"])
def test_the_shipped_shape_reaches_the_hub_on_its_own(tmp_path, hub):
    # The control: built directly, the stand-in model asks the Hub for its
    # default and fails, offline or on the other bytes.
    _, hub_log = shipped_shape(tmp_path, hub)
    done = subprocess.run(
        [sys.executable, "-c", "from policyengine_us import Microsimulation; Microsimulation()"],
        env={**os.environ, "PYTHONPATH": str(tmp_path / "stand_ins")}, capture_output=True, text=True,
    )
    assert done.returncode != 0
    assert hub_log.read_text().count("called") == 1


@pytest.mark.parametrize("hub", ["offline", "other bytes"])
def test_wic_pair_runs_the_real_measure_on_the_supplied_file(tmp_path, monkeypatch, hub):
    # The reviewer's case: the real measure.py and a model that resolves its
    # own default on the Hub, offline or serving other bytes. Both parts
    # load the supplied file and never call the Hub; wic_loaded measures it,
    # and wic_stored refuses a release without the take-up input after the
    # same checks.
    data, hub_log = shipped_shape(tmp_path, hub)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "stand_ins"))
    monkeypatch.setattr(replay, "ROOT", tmp_path / "root")
    result = replay.part_wic_pair(data, "national", tmp_path / "stage")
    loaded, stored = result["parts"]["wic_loaded"], result["parts"]["wic_stored"]
    assert (loaded["returncode"], loaded["outcome"]) == (0, "ran")
    assert loaded["payload"] == {
        "period": 2024, "would_claim_wic_is_a_variable": False, "takes_up_wic_if_eligible_is_a_variable": False,
        "wic_as_loaded": 10.0, "stored_draw_rows": 4, "stored_draw_share_true_unweighted": 0.75,
    }
    assert (stored["returncode"], stored["outcome"], stored["payload"]) == (1, "refused", None)
    assert not hub_log.exists()
    assert replay.record_level_paths(result) == []


def test_wic_pair_keeps_the_hub_copy_named_h5(tmp_path, monkeypatch):
    # The national job's file comes from the Hub cache: snapshots/<commit>/
    # populace_us_2024.h5 links to blobs/<etag>, which has no suffix. The
    # model, like 2.2.1, loads only a path ending in .h5, so the worker must
    # get the link's name, not the blob's.
    data, hub_log = shipped_shape(tmp_path, "offline")
    blob = tmp_path / "hub" / "blobs" / "0f3c9a"
    blob.parent.mkdir(parents=True)
    data.rename(blob)
    link = tmp_path / "hub" / "snapshots" / "c0ffee" / "populace_us_2024.h5"
    link.parent.mkdir(parents=True)
    link.symlink_to(blob)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "stand_ins"))
    monkeypatch.setattr(replay, "ROOT", tmp_path / "root")
    result = replay.part_wic_pair(link, "national", tmp_path / "stage")
    loaded, stored = result["parts"]["wic_loaded"], result["parts"]["wic_stored"]
    assert (loaded["returncode"], loaded["outcome"]) == (0, "ran")
    assert loaded["payload"]["wic_as_loaded"] == 10.0
    assert (stored["returncode"], stored["outcome"]) == (1, "refused")
    assert not hub_log.exists()


def test_named_h5_links_a_checked_file_without_the_suffix(tmp_path, monkeypatch):
    # 2.2.1 loads only a path ending in .h5. A checked file with another
    # name, here a Hub cache blob given by a relative path, is read through
    # a link in the stage named after the published file.
    blob = tmp_path / "blobs" / "0f3c9a"
    blob.parent.mkdir()
    blob.write_bytes(b"synthetic")
    stage = tmp_path / "stage"
    stage.mkdir()
    monkeypatch.chdir(tmp_path)
    link = replay.named_h5(Path("blobs") / "0f3c9a", "national", stage)
    assert link == stage / "data" / "populace_us_2024.h5"
    assert link.is_symlink() and link.resolve() == blob.resolve()
    assert link.read_bytes() == b"synthetic"
    # A name that already ends in .h5 comes back as given; nothing else is made.
    named = tmp_path / "national.h5"
    named.write_bytes(b"synthetic")
    assert replay.named_h5(named, "regional", stage) == named
    assert [path.name for path in stage.iterdir()] == ["data"]
    assert all(Path(spec["file"]).name.endswith(".h5") for spec in replay.FILES.values())


@pytest.mark.parametrize("part", sorted(replay.PARTS))
def test_every_part_reads_the_checked_file_under_an_h5_name(tmp_path, monkeypatch, part):
    blob = tmp_path / "0f3c9a"
    blob.write_bytes(b"synthetic")
    monkeypatch.setattr(replay, "dataset", lambda file_key, h5: (Path(h5), {"sha256_checked_in_this_part": True}))
    seen = []

    def capture(path, *args):
        seen.append(path)
        return {}

    for name in ("part_register", "part_wic_nulls", "part_wic_mapping", "part_spm_composition",
                 "part_spm_refusal", "part_wic_pair"):
        monkeypatch.setattr(replay, name, capture)
    stage = tmp_path / "stage"
    stage.mkdir()
    args = replay.build_parser().parse_args(part_args(part, "national", tmp_path / "out", "--h5", str(blob)))
    replay.measure_part(args, stage)
    (path,) = seen
    assert path.name.endswith(".h5") and path.is_relative_to(stage)
    assert path.read_bytes() == b"synthetic"


@pytest.mark.parametrize("hub", ["offline", "other bytes"])
def test_wic_pair_runs_on_a_checked_file_whose_name_lacks_h5(tmp_path, monkeypatch, hub):
    # Round 4's case, through the supervisor: --h5 names the Hub cache's
    # blob itself, verified but with no .h5 suffix. Both parts read it
    # through the stage's link and never call the Hub; wic_loaded measures
    # it and wic_stored refuses, as with the .h5 name.
    data, hub_log = shipped_shape(tmp_path, hub)
    blob = tmp_path / "hub" / "blobs" / "0f3c9a"
    blob.parent.mkdir(parents=True)
    data.rename(blob)
    before = blob.read_bytes()
    digest = hashlib.sha256(before).hexdigest()
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "stand_ins"))
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.ROOT = Path({str(tmp_path / 'root')!r})
        replay.FILES["national"] = {{**replay.FILES["national"], "bytes": {len(before)}, "sha256": {digest!r}}}
        replay.file_hashes = lambda root, paths: {{path: "0" * 64 for path in paths}}
    """)
    job = tmp_path / "out" / "national"
    assert replay.main(part_args("wic_pair", "national", job / "parts", "--h5", str(blob))) == 0
    record = json.loads((job / "parts" / replay.part_file("wic_pair", "national", "engine-shipped")).read_text())
    loaded, stored = record["parts"]["wic_loaded"], record["parts"]["wic_stored"]
    assert (loaded["returncode"], loaded["outcome"]) == (0, "ran")
    assert loaded["payload"]["wic_as_loaded"] == 10.0
    assert (stored["returncode"], stored["outcome"]) == (1, "refused")
    assert json.loads((job / "wic-pair" / "wic-loaded.json").read_text())["wic_as_loaded"] == 10.0
    assert not hub_log.exists()
    # The stage goes, link and all; the file it pointed at stays as it was.
    assert not list((tmp_path / "stages").glob("replay-stage-*"))
    assert not blob.is_symlink() and blob.read_bytes() == before


def test_wic_pair_crashes_for_a_release_that_resolves_its_default_another_way(tmp_path, monkeypatch):
    # A model with no module-level resolver: the parts stop rather than let
    # it load a file the part did not check.
    data, hub_log = shipped_shape(tmp_path, "offline")
    system = tmp_path / "stand_ins" / "policyengine_us" / "system.py"
    system.write_text(system.read_text().replace("_resolve_dataset_path", "_fetch_default"))
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "stand_ins"))
    monkeypatch.setattr(replay, "ROOT", tmp_path / "root")
    result = replay.part_wic_pair(data, "national", tmp_path / "stage")
    for part in result["parts"].values():
        assert (part["returncode"], part["outcome"], part["payload"]) == (1, "crashed", None)
    assert not hub_log.exists()


def test_wic_pair_crashes_when_the_checked_file_changes(tmp_path, monkeypatch):
    data = stand_in_measure(tmp_path, """
        fetch_dataset()
    """)
    data.write_bytes(b"changed after the part checked it")
    monkeypatch.setattr(replay, "ROOT", tmp_path / "root")
    result = replay.part_wic_pair(data, "national", tmp_path / "stage")
    for part in result["parts"].values():
        assert (part["returncode"], part["outcome"]) == (1, "crashed")


@pytest.mark.parametrize("h5", [True, False])
def test_wic_pair_measures_the_file_the_part_checked(tmp_path, monkeypatch, h5):
    # Through the supervisor: with --h5 the Hub is never called; without it,
    # once, by the part's own check, and measure.py's parts reuse that file.
    data = stand_in_measure(tmp_path, """
        out.mkdir(parents=True, exist_ok=True)
        size = float(len(fetch_dataset().read_bytes()))
        payload = {'wic_loaded': {'wic_as_loaded': size}, 'wic_stored': {'wic_with_stored_draw': 1.0}}[part]
        name = {'wic_loaded': 'wic-loaded.json', 'wic_stored': 'wic-stored.json'}[part]
        (out / name).write_text(json.dumps(payload))
    """)
    calls = tmp_path / "hub-calls"
    (tmp_path / "stand_ins").mkdir()
    (tmp_path / "stand_ins" / "huggingface_hub.py").write_text(
        "from pathlib import Path\n"
        "def hf_hub_download(**kwargs):\n"
        f"    with Path({str(calls)!r}).open('a') as log:\n"
        "        log.write('called\\n')\n"
        f"    return {str(data)!r}\n"
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "stand_ins"))
    digest = hashlib.sha256(b"synthetic").hexdigest()
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.ROOT = Path({str(tmp_path / 'root')!r})
        replay.FILES["national"] = {{**replay.FILES["national"], "bytes": 9, "sha256": {digest!r}}}
        replay.measure.DATASET_SHA256 = {digest!r}
        replay.file_hashes = lambda root, paths: {{path: "0" * 64 for path in paths}}
    """)
    job = tmp_path / "out" / "national"
    extra = ("--h5", str(data)) if h5 else ()
    assert replay.main(part_args("wic_pair", "national", job / "parts", *extra)) == 0
    assert (calls.read_text().count("called") if calls.exists() else 0) == (0 if h5 else 1)
    record = json.loads((job / "parts" / replay.part_file("wic_pair", "national", "engine-shipped")).read_text())
    assert record["dataset"]["sha256_checked_in_this_part"] is True
    assert record["parts"]["wic_loaded"]["payload"] == {"wic_as_loaded": 9.0}
    assert json.loads((job / "wic-pair" / "wic-loaded.json").read_text()) == {"wic_as_loaded": 9.0}


def test_wic_pair_publishes_only_the_named_files_of_parts_that_ran(tmp_path, monkeypatch, capfd):
    # Each measure child leaves other files beside its named one, and
    # wic_stored crashes after writing its own: only wic-loaded.json is published.
    data = stand_in_measure(tmp_path, """
        out.mkdir(parents=True, exist_ok=True)
        name = {'wic_loaded': 'wic-loaded.json', 'wic_stored': 'wic-stored.json'}[part]
        payload = {'wic_loaded': {'wic_as_loaded': 2.0}, 'wic_stored': {'wic_with_stored_draw': 1.0}}[part]
        (out / name).write_text(json.dumps(payload))
        (out / 'ids.json').write_text(json.dumps({'ids': list(range(17))}))
        (out / 'nested').mkdir()
        (out / 'nested' / 'county.json').write_text(json.dumps({'county': '99991'}))
        if part == 'wic_stored':
            raise RuntimeError('county 99991')
    """)
    replay_driver(tmp_path, monkeypatch, f"""
        from pathlib import Path
        replay.ROOT = Path({str(tmp_path / 'root')!r})
        replay.dataset = lambda *args: (Path({str(data)!r}), {{}})
        replay.file_hashes = lambda root, paths: {{path: "0" * 64 for path in paths}}
    """)
    job = tmp_path / "out" / "national"
    assert replay.main(part_args("wic_pair", "national", job / "parts")) == 1  # a crashed child fails the part
    published = sorted(path.relative_to(job).as_posix() for path in job.rglob("*") if path.is_file())
    assert published == ["parts/wic-pair.national.engine-shipped.json", "wic-pair/wic-loaded.json"]
    record = json.loads((job / published[0]).read_text())
    assert (record["parts"]["wic_stored"]["outcome"], record["parts"]["wic_stored"]["payload"]) == ("crashed", None)
    captured = capfd.readouterr()
    assert "99991" not in captured.out + captured.err + "".join((job / name).read_text() for name in published)
    assert not list((tmp_path / "stages").iterdir())


def test_exit_statuses_the_replay_does_not_expect_are_withheld(tmp_path, monkeypatch, capfd):
    # A dependency chooses the status a process exits with.
    assert replay.exit_record(-9) == {"returncode": -9} and replay.exit_record(57) == {"returncode_withheld": True}
    assert replay.record_level_paths({"returncode": 57, "killed_by_signal": 57}) == ["$.returncode", "$.killed_by_signal"]
    assert replay.record_level_paths({"returncode_withheld": "57"}) == ["$.returncode_withheld"]
    data = stand_in_measure(tmp_path, "raise SystemExit(57)")
    monkeypatch.setattr(replay, "ROOT", tmp_path / "root")
    result = replay.part_wic_pair(data, "national", tmp_path / "stage")
    for record in result["parts"].values():
        assert (record["outcome"], record.get("returncode_withheld"), "returncode" in record) == ("crashed", True, False)
    assert replay.record_level_paths(result) == []

    parts = fake_parts()
    parts[("wic_pair", "national", "engine-shipped")] = {"parts": result["parts"]}
    parts[("spm_refusal", "national", "engine-shipped")]["whole_file"] = {
        "ran": False, "returncode_withheld": True, "killed_by_signal": None, "stderr_status": "empty",
    }
    summary = replay.summarize(parts)
    assert "measure.py crashed in wic_loaded (exit status withheld): no stderr" in summary["defects"][0]["real_code"]
    assert summary["defects"][2]["real_code"].endswith("National whole file: did not finish (exit status withheld): no stderr")
    assert "exit 57" not in replay.render_markdown(summary)

    # A worker that exits with no result names no status either.
    (tmp_path / "worker").mkdir()
    out = stand_in_part(tmp_path / "worker", monkeypatch, "os._exit(57)")
    assert replay.main(part_args("wic_mapping", "national", out)) == 1
    failure = json.loads(capfd.readouterr().err)
    assert failure == {"worker": "wrote no result", "returncode_withheld": True, "diagnostics": replay.stream_counts()}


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


def test_register_executes_verified_source_even_with_timestamp_matched_bytecode(tmp_path, monkeypatch):
    source = b"marker = 'source'\n"
    path = tmp_path / replay.REGISTER_PATH
    path.parent.mkdir(parents=True)
    path.write_bytes(b"marker = 'cached'\n")
    mtime = path.stat().st_mtime_ns
    py_compile.compile(str(path), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
    path.write_bytes(source)
    os.utime(path, ns=(mtime, mtime))
    monkeypatch.setattr(replay, "REGISTER_FILE_SHA256", hashlib.sha256(source).hexdigest())
    assert replay.load_register(tmp_path).marker == "source"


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
    return {"raised": True, "exception_type": kind, "message": message, **({"code": code} if code else {})}


def fake_parts(code=None) -> dict:
    """Part payloads in the shape each part writes, every value made up.

    Their code stamp is this tree's replay code unless ``code`` says otherwise.
    """
    code = provenance.code_hashes("replay") if code is None else code
    layout = {table: {"format": "table"} for table in replay.ENTITY_TABLES}
    register = {"microcosm_sha": replay.MICROCOSM_SHA, "file_sha256": replay.REGISTER_FILE_SHA256, "register_sha256": "e" * 64}
    out = {}
    for file_key, missing in (("national", []), ("regional", ["is_spm_independent_minor_role"])):
        out[("register", file_key, "engine-shipped")] = {
            "register": register,
            "verdict": {"passed": False, "engine": "policyengine-us 2.2.1", "refused": ["medicare_part_b_premiums", "would_claim_wic"]},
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
                "packages": {"policyengine": env.removeprefix("py-")},
                "year": 2024,
                "rows": 100,
                "stored_nulls": 12 if regional else 0,
                "stored_values": {"true": 10, "false": 78 if regional else 90},
                "outcome": raised(replay.CLAIMS["wic_message_6_2_3"])
                if fails
                else {
                    "raised": False,
                    "applied": {"would_claim_wic": "takes_up_wic_if_eligible"},
                    "set_input_calls": [
                        {"period": f"2024-{month:02d}", "variable": "takes_up_wic_if_eligible", "values": 100,
                         "true": 22 if regional else 10, "false": 78 if regional else 90,
                         "compared_with_stored": 88 if regional else 100, "differing_from_stored": 0}
                        for month in range(1, 13)
                    ],
                    "temporary_acs_wic_values": [
                        {"cells_filled": 12, "cells_filled_true": 12, "missing_before": 12, "missing_after": 0},
                    ] if regional else [],
                }
            }
    computes = {"raised": False, "units": 9, "finite": 9}
    refusal = raised(replay.SPM_COMPOSITION_MESSAGE, code="SPM_COMPOSITION_REQUIRED", kind="SPMInputError")
    out[("spm_refusal", "regional", "engine-shipped")] = {
        "packages": {"policyengine-us": "2.2.1"},
        "subsets": {
            "failing": {"households": 5, "units": 9, "units_without_adult_by_rule": 5,
                        "model": {"spm_units": 9, "threshold": {"2026": refusal}}},
            "control": {"households": 5, "units": 9, "units_without_adult_by_rule": 0,
                        "model": {"spm_units": 9, "threshold": {"2026": computes}}},
        },
        "subsets_not_built": {},
    }
    out[("spm_refusal", "national", "engine-shipped")] = {
        "subsets": None, "whole_file": {"ran": True, "spm_units": 9, "threshold": {"2026": computes}},
    }
    out[("wic_pair", "national", "engine-shipped")] = {
        "parts": {
            "wic_loaded": {"returncode": 0, "outcome": "ran", "payload": {"wic_as_loaded": 4.0e9, "take_up_share_as_loaded": 0.05}},
            "wic_stored": {"returncode": 0, "outcome": "ran", "payload": {"wic_with_stored_draw": 5.0e9}},
        },
        "difference": -1.0e9,
    }
    for payload in out.values():
        payload.update({"run": RUN, "code_sha256": dict(code)})
    return out


def lay_out(folder: Path, parts: dict, prefix: str = "") -> None:
    """Write the parts, and the WIC files of a wic_pair part, as the jobs do."""
    for (part, file_key, env), payload in parts.items():
        job = folder / f"{prefix}{replay.job_name(file_key)}"
        path = job / "parts" / replay.part_file(part, file_key, env)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload))
        if part == "wic_pair":
            (job / replay.WIC_FOLDER).mkdir(exist_ok=True)
            for name, file in replay.WIC_PARTS:
                if payload["parts"][name]["payload"] is not None:
                    replay.measure.write(job / replay.WIC_FOLDER / file, payload["parts"][name]["payload"])


def answers(parts) -> dict[str, dict]:
    return {d["id"]: d for d in replay.summarize(parts)["defects"]}


def test_fake_parts_cover_every_expected_file():
    names = {f"{replay.job_name(f)}/parts/{replay.part_file(part, f, env)}" for (part, f, env) in fake_parts()}
    assert names == set(replay.expected_part_files())


@pytest.mark.parametrize("claim, part, file, env, fields, replacement", [
    pytest.param(0, "register", "national", "engine-shipped", ("verdict", "passed"), True, id="national-verdict-passes"),
    pytest.param(1, "register", "regional", "engine-shipped", ("verdict", "engine"), "policyengine-us 2.2.0", id="wrong-regional-engine"),
    pytest.param(2, "spm_composition", "national", "engine-shipped", ("units_without_adult",), 1, id="national-adult-count"),
    pytest.param(3, "spm_composition", "regional", "engine-shipped", ("units_without_adult",), 1, id="regional-adult-count"),
    pytest.param(4, "spm_composition", "regional", "engine-shipped", ("units_without_adult_oldest_under_15",), 1, id="regional-age-count"),
    pytest.param(5, "wic_mapping", "regional", "py-6.2.3", ("outcome", "exception_type"), "TypeError", id="wrong-wic-exception-type"),
    pytest.param(5, "wic_mapping", "regional", "py-6.2.3", ("outcome", "message"), "other", id="wrong-wic-exception-message"),
    pytest.param(5, "wic_mapping", "regional", "py-6.2.3", ("packages", "policyengine"), "0.0.0", id="wrong-regional-old-version"),
    pytest.param(6, "wic_mapping", "regional", "py-6.2.5", ("outcome", "set_input_calls"), [], id="regional-no-op-mapping"),
    pytest.param(6, "wic_mapping", "regional", "py-6.2.5", ("outcome", "temporary_acs_wic_values", 0, "cells_filled"), 0, id="regional-no-fills"),
    pytest.param(6, "wic_mapping", "regional", "py-6.2.5", ("packages", "policyengine"), "0.0.0", id="wrong-regional-new-version"),
    pytest.param(7, "wic_mapping", "national", "py-6.2.3", ("outcome", "set_input_calls"), [], id="national-no-op-mapping-old"),
    pytest.param(7, "wic_mapping", "national", "py-6.2.5", ("outcome", "applied"), {}, id="national-no-op-mapping-new"),
    pytest.param(7, "wic_mapping", "national", "py-6.2.5", ("packages", "policyengine"), "0.0.0", id="wrong-national-version"),
    pytest.param(8, "spm_refusal", "regional", "engine-shipped", ("subsets", "failing", "model", "threshold", "2026", "raised"), False, id="spm-did-not-raise"),
    pytest.param(9, "spm_refusal", "regional", "engine-shipped", ("subsets", "control", "model", "threshold", "2026", "finite"), 0, id="zero-finite-control-thresholds"),
    pytest.param(9, "spm_refusal", "regional", "engine-shipped", ("subsets", "control", "units"), 201, id="wrong-control-unit-count"),
])
def test_claim_rejects_weaker_evidence(claim, part, file, env, fields, replacement):
    parts = recorded_parts()
    assert replay.summarize(parts)["claims"][claim]["holds"]
    value = parts[part, file, env]
    for field in fields[:-1]:
        value = value[field]
    if fields[-1] == "raised" and part == "spm_refusal":
        value["units"] = 202  # Keep the computed threshold record renderable.
    value[fields[-1]] = replacement
    assert replay.summarize(parts)["claims"][claim]["holds"] is False


@pytest.mark.parametrize("true, false", [(0, 3_589_209), (3_430_359, 158_850), (3_430_358, 0)])
def test_regional_mapping_claim_checks_true_and_false_counts(true, false):
    parts = recorded_parts()
    attempt = parts[("wic_mapping", "regional", "py-6.2.5")]
    attempt["diagnostics"] = replay.stream_counts()
    attempt["stored_values"] = {"true": 7_470, "false": 158_851}
    calls = attempt["outcome"]["set_input_calls"]
    for call in calls:
        call["false"] = call["values"] - call["true"]
    assert replay.summarize(parts)["claims"][6]["holds"]

    for call in calls:
        call.update({"true": true, "false": false})
    assert not replay.summarize(parts)["claims"][6]["holds"]


@pytest.mark.parametrize("case", ["regional-mapping", "finite-control-thresholds"])
def test_defect_rows_follow_failed_claims(case):
    parts = recorded_parts()
    if case == "regional-mapping":
        attempt = parts[("wic_mapping", "regional", "py-6.2.5")]
        attempt["outcome"]["set_input_calls"] = []
        claim, defect = 6, 1
        positive = "py-6.2.5: passes, filling 3,422,888 missing cells"
        negative = "py-6.2.5: did not reproduce the expected outcome"
    else:
        control = parts[("spm_refusal", "regional", "engine-shipped")]["subsets"]["control"]
        control["model"]["threshold"]["2026"]["finite"] = 0
        claim, defect = 9, 2
        positive = "Control subset (200 households): computes 200 units"
        negative = "did not establish one finite threshold per unit (0 finite of 200 units)"
    summary = replay.summarize(parts)
    assert not summary["claims"][claim]["holds"]
    assert positive not in summary["defects"][defect]["real_code"]
    assert negative in replay.render_markdown(summary)


@pytest.mark.parametrize("env", ["py-6.2.3", "py-6.2.5"])
def test_national_control_fails_when_its_calls_lose_the_stored_draws(env):
    # The reviewer's case: every monthly call 0 true and all false, while the
    # stored counts stay 10 true and 90 false.
    parts = fake_parts()
    assert replay.summarize(parts)["claims"][7]["holds"]
    for call in parts[("wic_mapping", "national", env)]["outcome"]["set_input_calls"]:
        call.update({"true": 0, "false": 100})
    summary = replay.summarize(parts)
    claim = summary["claims"][7]
    assert claim["claim"] == "The national file maps under 6.2.3 and 6.2.5"
    assert not claim["holds"] and claim["measured"][env] is False
    real_code = answers(parts)["regional-wic-nulls"]["real_code"]
    assert "National control: " in real_code
    assert f"{env}: did not reproduce the expected outcome" in real_code.split("National control: ")[1]


def test_national_control_fails_when_it_fills_cells_it_did_not_count():
    parts = fake_parts()
    parts[("wic_mapping", "national", "py-6.2.5")]["outcome"]["temporary_acs_wic_values"] = [
        {"cells_filled": 3, "cells_filled_true": 3, "missing_before": 3, "missing_after": 0},
    ]
    assert not replay.summarize(parts)["claims"][7]["holds"]


@pytest.mark.parametrize("fill", [
    # Three false cells on a file with no missing value: the calls still match the stored counts.
    pytest.param({"cells_filled": 3, "cells_filled_true": 0, "missing_before": 3, "missing_after": 0}, id="fills-cells-the-file-lacks"),
    # A fill that leaves cells missing, while filling none.
    pytest.param({"cells_filled": 0, "cells_filled_true": 0, "missing_before": 5, "missing_after": 5}, id="leaves-cells-missing"),
])
def test_national_control_fails_on_fill_records_that_contradict_the_file(fill):
    parts = fake_parts()
    parts[("wic_mapping", "national", "py-6.2.5")]["outcome"]["temporary_acs_wic_values"] = [fill]
    assert not replay.summarize(parts)["claims"][7]["holds"]


@pytest.mark.parametrize("case", ["no stored counts", "the environments disagree"])
def test_national_control_needs_stored_counts_both_environments_agree_on(case):
    # Every call 0 true and 100 false. Without its stored counts, or with
    # counts the other environment's read of the same file contradicts, the
    # part cannot show the mapping kept the stored draws.
    parts = fake_parts()
    attempt = parts[("wic_mapping", "national", "py-6.2.5")]
    for call in attempt["outcome"]["set_input_calls"]:
        call.update({"true": 0, "false": 100})
    if case == "no stored counts":
        del attempt["stored_values"]
        # The check itself fails such a part, apart from the cross-environment
        # check: no count inferred from the calls stands in for the stored ones.
        assert not replay.mapping_values_agree(attempt, [], 0)
    else:
        attempt["stored_values"] = {"true": 0, "false": 100}
    claim = replay.summarize(parts)["claims"][7]
    assert not claim["holds"] and claim["measured"]["py-6.2.5"] is False


def test_national_control_fails_when_one_month_loses_its_draws():
    parts = fake_parts()
    calls = parts[("wic_mapping", "national", "py-6.2.5")]["outcome"]["set_input_calls"]
    (july,) = (call for call in calls if call["period"] == "2024-07")
    july.update({"true": 0, "false": 100})
    claim = replay.summarize(parts)["claims"][7]
    assert not claim["holds"] and claim["measured"] == {"py-6.2.3": True, "py-6.2.5": False}


@pytest.mark.parametrize("env", ["py-6.2.3", "py-6.2.5"])
def test_national_control_fails_when_draws_reach_other_people(env):
    # The reviewer's case: every monthly total as stored, while the worker
    # found four people whose input is not their stored draw.
    parts = fake_parts()
    assert replay.summarize(parts)["claims"][7]["holds"]
    for call in parts[("wic_mapping", "national", env)]["outcome"]["set_input_calls"]:
        call["differing_from_stored"] = 4
    claim = replay.summarize(parts)["claims"][7]
    assert not claim["holds"] and claim["measured"][env] is False
    real_code = answers(parts)["regional-wic-nulls"]["real_code"]
    assert f"{env}: did not reproduce the expected outcome" in real_code.split("National control: ")[1]


@pytest.mark.parametrize("change", [
    pytest.param({"differing_from_stored": None}, id="no-differing-count"),
    pytest.param({"compared_with_stored": None}, id="no-compared-count"),
    pytest.param({"compared_with_stored": 99}, id="a-person-left-uncompared"),
    pytest.param({"differing_from_stored": False}, id="a-flag-for-a-count"),
    pytest.param({"compared_with_stored": 100.0}, id="a-float-count"),
])
def test_mapping_agreement_needs_both_person_counts(change):
    parts = fake_parts()
    attempt = parts[("wic_mapping", "national", "py-6.2.5")]
    assert replay.mapping_values_agree(attempt, [], 0)
    (key, value), = change.items()
    for call in attempt["outcome"]["set_input_calls"]:
        if value is None:
            del call[key]
        else:
            call[key] = value
    assert not replay.mapping_values_agree(attempt, [], 0)


@pytest.mark.parametrize("stored", [
    pytest.param({"true": 10, "false": 80}, id="counts-that-miss-rows"),
    pytest.param({"true": -5, "false": 105}, id="a-negative-count"),
])
def test_national_control_fails_on_stored_counts_that_cannot_be_the_files(stored):
    # Both environments agree and every call matches the counts, but no file of 100 rows holds them.
    parts = fake_parts()
    for env in ("py-6.2.3", "py-6.2.5"):
        attempt = parts[("wic_mapping", "national", env)]
        attempt["stored_values"] = dict(stored)
        for call in attempt["outcome"]["set_input_calls"]:
            call.update(stored, compared_with_stored=stored["true"] + stored["false"])
    claim = replay.summarize(parts)["claims"][7]
    assert not claim["holds"] and claim["measured"] == {"py-6.2.3": False, "py-6.2.5": False}


def test_regional_mapping_fails_on_a_fill_that_counts_more_true_cells_than_it_filled():
    # 13 true cells out of 12 filled, with calls that match those counts.
    parts = fake_parts()
    attempt = parts[("wic_mapping", "regional", "py-6.2.5")]
    attempt["outcome"]["temporary_acs_wic_values"][0]["cells_filled_true"] = 13
    for call in attempt["outcome"]["set_input_calls"]:
        call.update({"true": 23, "false": 77})
    assert not replay.summarize(parts)["claims"][6]["holds"]


@pytest.mark.parametrize("finite, text", [
    (9, "computes 9 units"), (8, "computes 9 units, 8 of them finite"), (0, "computes 9 units, 0 of them finite"),
    (11, "computes 9 units, 11 of them finite"),
])
def test_national_threshold_row_follows_the_finite_count(finite, text):
    parts = fake_parts()
    parts[("spm_refusal", "national", "engine-shipped")]["whole_file"]["threshold"]["2026"]["finite"] = finite
    national = answers(parts)["regional-spm-composition"]["real_code"].split("National whole file: ")[1]
    assert national == text


@pytest.mark.parametrize("spm_units, text", [(10, "computes 9 units of the file's 10"), (None, "computes 9 units of the file's n/a")])
def test_national_threshold_row_follows_the_files_unit_count(spm_units, text):
    # A threshold vector shorter than the file's SPM units says so.
    parts = fake_parts()
    whole = parts[("spm_refusal", "national", "engine-shipped")]["whole_file"]
    whole["spm_units"] = spm_units
    national = answers(parts)["regional-spm-composition"]["real_code"].split("National whole file: ")[1]
    assert national == text


def test_a_threshold_row_names_one_unit_in_the_singular():
    parts = fake_parts()
    whole = parts[("spm_refusal", "national", "engine-shipped")]["whole_file"]
    whole["spm_units"] = 1
    whole["threshold"]["2026"].update({"units": 1, "finite": 1})
    assert answers(parts)["regional-spm-composition"]["real_code"].endswith("National whole file: computes 1 unit")


def test_combine_refuses_parts_from_different_runs(tmp_path):
    parts = fake_parts()
    parts[("wic_nulls", "national", "engine-shipped")]["run"] = {**RUN, "github_run_id": "2"}
    lay_out(tmp_path / "downloads", parts, prefix="replay-")
    with pytest.raises(SystemExit, match="different runs"):
        replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ={})


def test_combine_accepts_a_rerun_of_failed_jobs(tmp_path):
    parts = fake_parts()
    for key in parts:
        if key[1] == "regional":
            parts[key]["run"] = {**RUN, "github_run_attempt": "2"}
    lay_out(tmp_path / "downloads", parts, prefix="replay-")
    replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ={})
    assert (tmp_path / "out" / "replay.json").exists()
    # In Actions, a third attempt of the run stamps its own identity, attempt included.
    environ = {"GITHUB_REPOSITORY": provenance.REPOSITORY, "GITHUB_RUN_ID": "1", "GITHUB_RUN_ATTEMPT": "3", "GITHUB_SHA": "f" * 40}
    replay.part_combine(tmp_path / "downloads", tmp_path / "again", environ=environ)
    stamp = json.loads((tmp_path / "again" / "replay.json").read_text())["run"]
    assert stamp == replay.replay_run_identity(environ) and stamp["github_run_attempt"] == "3"


@pytest.mark.parametrize("repository, run_id", [(provenance.REPOSITORY, "3"), ("someone/fork", "1")])
def test_combine_refuses_parts_from_another_run_than_its_own(tmp_path, repository, run_id):
    lay_out(tmp_path / "downloads", fake_parts(code=provenance.code_hashes("replay")), prefix="replay-")
    environ = {"GITHUB_REPOSITORY": repository, "GITHUB_RUN_ID": run_id, "GITHUB_SHA": "f" * 40}
    with pytest.raises(SystemExit, match="another run than this combine"):
        replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ=environ)
    environ = {**environ, "GITHUB_REPOSITORY": provenance.REPOSITORY, "GITHUB_RUN_ID": "1"}
    replay.part_combine(tmp_path / "downloads", tmp_path / "again", environ=environ)
    assert json.loads((tmp_path / "again" / "replay.json").read_text())["run"]["github_run_id"] == "1"


def test_combine_in_actions_refuses_parts_made_by_other_code_than_its_own(tmp_path):
    # Every job of one run checks out one commit, so the parts carry the combine's code hashes.
    lay_out(tmp_path / "downloads", fake_parts(code=CODE), prefix="replay-")
    environ = {"GITHUB_REPOSITORY": provenance.REPOSITORY, "GITHUB_RUN_ID": "1", "GITHUB_SHA": "f" * 40}
    with pytest.raises(SystemExit, match="other code than this combine's"):
        replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ=environ)
    assert not (tmp_path / "out" / "replay.json").exists()


def test_combine_from_the_command_line_checks_the_run_it_runs_in(tmp_path, monkeypatch, capsys):
    # The workflow's call: the combine reads its own run from the environment.
    lay_out(tmp_path / "downloads", fake_parts(code=provenance.code_hashes("replay")), prefix="replay-")
    monkeypatch.setenv("GITHUB_REPOSITORY", provenance.REPOSITORY)
    monkeypatch.setenv("GITHUB_RUN_ID", "3")
    command = ["--part", "combine", "--in", str(tmp_path / "downloads"), "--out"]
    with pytest.raises(SystemExit, match="another run than this combine"):
        replay.main([*command, str(tmp_path / "out")])
    monkeypatch.setenv("GITHUB_RUN_ID", "1")
    assert replay.main([*command, str(tmp_path / "again")]) == 0
    assert json.loads((tmp_path / "again" / "replay.json").read_text())["run"]["github_run_id"] == "1"
    assert capsys.readouterr().out == (tmp_path / "again" / "replay.md").read_text()


@pytest.mark.parametrize("stamp", ["run", "code_sha256"])
def test_combine_refuses_a_part_without_its_stamp(tmp_path, stamp):
    parts = fake_parts()
    del parts[("wic_nulls", "regional", "engine-shipped")][stamp]
    lay_out(tmp_path / "downloads", parts, prefix="replay-")
    with pytest.raises(SystemExit, match="a part carries no run or code stamp"):
        replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ={})


def test_combine_outside_actions_refuses_parts_made_by_other_code(tmp_path):
    # replay.json names the code that made its parts, so a local combine refuses other code's parts too.
    lay_out(tmp_path / "downloads", fake_parts(code=CODE), prefix="replay-")
    with pytest.raises(SystemExit, match="other code than this combine's"):
        replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ={})
    assert not (tmp_path / "out" / "replay.json").exists()


@pytest.mark.parametrize("extra", [
    "national/parts/wic-nulls.national.engine-shipped.old.json",
    "regional/wic-pair/wic-loaded.json",
    "national/notes.txt",
    "national/logs/time.json",
    "national/logs/anything-at-all.txt",
    "regional/logs/swap-before.txt",
    "regional/logs/time-wic_pair.engine-shipped.txt",
    "national/logs/runner-before.txt (a link)",
])
def test_combine_takes_only_the_files_each_job_writes(tmp_path, extra):
    # An artifact file the job does not write, such as another run's part, is refused unread.
    parts = fake_parts()
    lay_out(tmp_path / "downloads", parts, prefix="replay-")
    other_run = {**parts[("wic_nulls", "national", "engine-shipped")], "run": {**RUN, "github_run_id": "999"}}
    name = extra.removesuffix(" (a link)")
    stray = tmp_path / "downloads" / f"replay-{name}"
    stray.parent.mkdir(parents=True, exist_ok=True)
    if name == extra:
        stray.write_text(json.dumps(other_run))
    else:
        (tmp_path / "elsewhere.txt").write_text("county 99991")
        stray.symlink_to(tmp_path / "elsewhere.txt")
    with pytest.raises(SystemExit, match=r"holds files its job does not write \(1\)"):
        replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ={})
    assert not (tmp_path / "out").exists()


def test_the_runner_table_reads_only_each_jobs_own_timing_logs(tmp_path):
    # A part's timing log in another job's folder adds no runner row.
    for file_key in replay.JOBS:
        logs = tmp_path / replay.job_name(file_key) / "logs"
        logs.mkdir(parents=True)
        for env, part in replay.JOBS[file_key]:
            (logs / replay.time_log_name(part, env)).write_text("Exit status: 0\n")
    national_only = {(env, part) for env, part in replay.JOBS["national"]} - set(replay.JOBS["regional"])
    assert national_only, "the test needs a part only the national job runs"
    for env, part in national_only:
        (tmp_path / "regional" / "logs" / replay.time_log_name(part, env)).write_text("Exit status: 0\n")
    rows = replay.time_logs(tmp_path)
    assert sorted((row["job"], row["env"], row["part"]) for row in rows) == sorted(
        (replay.job_name(file_key), env, part) for file_key in replay.JOBS for env, part in replay.JOBS[file_key]
    )


def test_each_job_may_hold_only_its_own_logs():
    for file_key in replay.JOBS:
        names = replay.log_files(file_key)
        assert {f"logs/{replay.time_log_name(part, env)}" for env, part in replay.JOBS[file_key]} <= names
        others = {f"logs/{replay.time_log_name(part, env)}" for key in replay.JOBS if key != file_key for env, part in replay.JOBS[key]}
        assert not (others - {f"logs/{replay.time_log_name(part, env)}" for env, part in replay.JOBS[file_key]}) & names


def test_the_recorded_artifacts_hold_only_the_files_their_jobs_write():
    recorded_parts()
    for file_key in replay.JOBS:
        assert replay.unexpected_files(RESULTS / replay.job_name(file_key), file_key) == 0, file_key


@pytest.mark.parametrize("change", ["edited", "missing", "added"])
def test_combine_takes_only_the_wic_files_their_part_carries(tmp_path, change):
    parts = fake_parts()
    if change == "added":
        stored = parts[("wic_pair", "national", "engine-shipped")]["parts"]["wic_stored"]
        stored.update({"returncode": 1, "outcome": "refused", "payload": None, "stderr_status": "withheld"})
    lay_out(tmp_path / "downloads", parts, prefix="replay-")
    wic = tmp_path / "downloads" / "replay-national" / replay.WIC_FOLDER
    if change == "edited":
        (wic / "wic-loaded.json").write_text(json.dumps({"wic_as_loaded": 1.0}))
    elif change == "missing":
        (wic / "wic-stored.json").unlink()
    else:
        (wic / "wic-stored.json").write_text(json.dumps({"wic_with_stored_draw": 1.0}))
    with pytest.raises(SystemExit, match="the WIC files differ from the payloads their wic_pair part carries"):
        replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ={})
    assert not (tmp_path / "out" / "replay.json").exists()


@pytest.mark.parametrize("fmt", ["fixed", "table"])
def test_reader_check_finds_a_small_float_difference(tmp_path, fmt):
    # The reviewer's case: 1000 and 1200 shifted by 0.005, inside pandas'
    # default relative tolerance.
    path = tmp_path / "f.h5"
    frames = {"person": pd.DataFrame({"x": [1000.0, 1200.0, 3.0], "y": [1.0, 2.0, 3.0]})}
    write_h5(path, frames, fmt)
    layout = replay.h5_layout(path)["person"]
    mine = replay.read_columns(path, "person", ["x"], layout=layout)
    assert replay.reader_check(path, "person", layout, ["x"], mine)["equal"]
    shifted = mine.copy()
    shifted.loc[:1, "x"] += 0.005
    assert not replay.reader_check(path, "person", layout, ["x"], shifted)["equal"]


@pytest.mark.parametrize("mine, theirs, dtype, differs", [
    ([0.0, 1.0], [-0.0, 1.0], float, "bytes"),
    ([True, None], [True, float("nan")], object, "value types"),
    ([True, False], [1, 0], object, "value types"),
    # Floats in an object column are compared byte for byte too, NumPy's included.
    ([0.0, True, None], [-0.0, True, None], object, "bytes"),
    ([np.float64(0.0), True], [np.float64(-0.0), True], object, "bytes"),
])
def test_compare_is_exact_where_values_must_match(mine, theirs, dtype, differs):
    result = replay._compare_series(pd.Series(mine, dtype=dtype), pd.Series(theirs, dtype=dtype))
    assert result == {"equal": False, "differs": differs}
    assert replay._compare_series(pd.Series(mine, dtype=dtype), pd.Series(mine, dtype=dtype)) == {"equal": True}


def test_compare_checks_the_dtype():
    # The same strings as object and as pandas' str dtype pass every check but the dtype's.
    mine, theirs = pd.Series(["a", "b"], dtype=object), pd.Series(["a", "b"], dtype="str")
    assert replay._compare_series(mine, theirs) == {"equal": False, "exception_type": "AssertionError"}


@pytest.mark.parametrize("dtype", ["Float64", object])
def test_compare_has_no_tolerance_where_no_byte_check_applies(dtype):
    # Neither a nullable float column nor floats in an object column get a byte check,
    # so pandas itself must compare them exactly.
    mine = pd.Series([1000.0, 1200.0, None], dtype=dtype)
    theirs = pd.Series([1000.005, 1200.005, None], dtype=dtype)
    assert replay._compare_series(mine, mine.copy()) == {"equal": True}
    assert replay._compare_series(mine, theirs) == {"equal": False, "exception_type": "AssertionError"}


def test_fixed_pandas_comparison_keeps_no_full_width_slab(tmp_path, monkeypatch):
    # The reviewer's case: one column of a ten-column block, read in ten slabs.
    import gc
    import weakref

    path = tmp_path / "f.h5"
    frame = pd.DataFrame(np.arange(10_000, dtype=float).reshape(1000, 10), columns=[f"c{i}" for i in range(10)])
    write_h5(path, {"person": frame}, "fixed")
    layout = replay.h5_layout(path)["person"]
    mine = replay.read_columns(path, "person", ["c3"], layout=layout)
    slabs, live = [], []
    real_frame, real_concat = replay._pandas_block_frame, pd.concat

    def tracked(storer, block, start, stop):
        built = real_frame(storer, block, start, stop)
        for backing in built._mgr.blocks:
            base = backing.values
            while getattr(base, "base", None) is not None:
                base = base.base
            slabs.append(weakref.ref(base))
        return built

    def concat(objs, *args, **kwargs):
        objs = list(objs)
        gc.collect()
        live.append(sum(ref() is not None for ref in slabs))
        return real_concat(objs, *args, **kwargs)

    monkeypatch.setattr(replay, "_pandas_block_frame", tracked)
    monkeypatch.setattr(pd, "concat", concat)
    check = replay.reader_check(path, "person", layout, ["c3"], mine, slab_bytes=100 * 10 * 8)
    assert check["equal"] and check["columns"]["c3"]["pandas_read"].endswith("10 row slabs)")
    assert len(slabs) == 10 and live == [0]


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
    "returncode, stderr_status, outcome, text",
    [
        (-9, "empty", "crashed", "measure.py crashed in wic_loaded (exit -9): no stderr"),
        (1, "withheld", "crashed", "measure.py crashed in wic_loaded (exit 1): stderr withheld"),
        (1, "withheld", "refused", "measure.py refused 2.2.1 in wic_loaded"),
    ],
)
def test_combine_reports_how_measure_ended(returncode, stderr_status, outcome, text):
    parts = fake_parts()
    pair = parts[("wic_pair", "national", "engine-shipped")]
    pair["parts"]["wic_loaded"] = {
        "returncode": returncode,
        "outcome": outcome,
        "payload": None,
        "stderr_status": stderr_status,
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
    national["whole_file"] = {"ran": False, "returncode": -9, "killed_by_signal": 9, "stderr_status": "empty"}
    assert answers(parts)["regional-spm-composition"]["real_code"].endswith("National whole file: did not finish (killed by signal 9): no stderr")


def test_combine_gathers_the_artifacts_and_stamps_the_summary(tmp_path):
    lay_out(tmp_path / "downloads", fake_parts(), prefix="replay-")
    replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ={})
    written = json.loads((tmp_path / "out" / "replay.json").read_text())
    assert written["code_sha256"] == provenance.code_hashes("replay")
    assert written["summary"] == json.loads(json.dumps(replay.render(tmp_path / "out")[0]))
    assert (tmp_path / "out" / "replay.md").read_text() == replay.render(tmp_path / "out")[1]


def test_combine_refuses_parts_made_by_different_code(tmp_path):
    parts = fake_parts()
    parts[("wic_nulls", "national", "engine-shipped")]["code_sha256"] = {"scripts/replay.py": "1" * 64}
    lay_out(tmp_path / "downloads", parts, prefix="replay-")
    with pytest.raises(SystemExit, match="different code"):
        replay.part_combine(tmp_path / "downloads", tmp_path / "out", environ={})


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
    assert "REPLAY_HEAD_SHA: ${{ github.event.pull_request.head.sha || github.sha }}" in WORKFLOW


def workflow_step(name: str) -> str:
    return WORKFLOW.split(f"- name: {name}\n", 1)[1].split("\n      - ", 1)[0]


def test_workflow_stages_worker_files_in_the_data_folder():
    # Both uploads take $OUT, the failure upload included, so the workers'
    # stages go under $DATA, which an always() step deletes before them.
    run_parts = workflow_step("Run the parts")
    assert 'export TMPDIR="$DATA/tmp"' in run_parts
    # spm_refusal's subset files go under --work, in the data folder too.
    assert '--out "$OUT/parts" --work "$DATA/work"' in run_parts
    assert run_parts.index('export TMPDIR="$DATA/tmp"') < run_parts.index("scripts/replay.py --part")
    assert "OUT: out/${{ matrix.file }}" in WORKFLOW and 'data="$RUNNER_TEMP/replay"' in WORKFLOW
    delete = workflow_step("Delete the data folder")
    assert "if: always()" in delete and 'rm -rf "$DATA"' in delete
    assert WORKFLOW.index("- name: Delete the data folder") < WORKFLOW.index("name: incomplete-${{ matrix.file }}")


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


def assert_recorded_replay_identity(root):
    record = provenance.recorded("replay", root)
    runs = [stamp["run"] for stamp in provenance.stamps("replay", root)]
    checkouts = {run["github_sha"] for run in runs}
    assert len(checkouts) == 1 and record["checked_out"] == sorted(checkouts), "checked_out disagrees with run stamps"
    assert {run["github_event_name"] for run in runs} == {record["event"]}, "event disagrees with run stamps"
    checkout, = checkouts
    if record["event"] == "pull_request":
        assert all(re.fullmatch(r"refs/pull/[0-9]+/merge", run["github_ref"]) for run in runs)
        heads = {run.get("github_head_sha") for run in runs}
        assert None not in heads, "a pull-request stamp does not name the branch head"
        assert checkout not in heads
    else:
        heads = {checkout}
        assert all(run.get("github_head_sha", checkout) == checkout for run in runs)
    assert re.fullmatch(r"[0-9a-f]{40}", record["head_sha"]) and heads == {record["head_sha"]}, "head_sha disagrees with the run's head"


def test_recorded_replay_identity_agrees_with_the_run_stamps():
    assert_recorded_replay_identity(ROOT)


@pytest.mark.parametrize("field, replacement", [
    ("checked_out", ["a" * 40]), ("head_sha", "b" * 40), ("event", "workflow_dispatch"),
])
def test_recorded_replay_identity_rejects_each_inconsistent_field(tmp_path, field, replacement):
    dst = tmp_path / "results" / "replay"
    shutil.copytree(RESULTS, dst)
    record_path = dst / "provenance.json"
    record = json.loads(record_path.read_text())
    record[field] = replacement
    record_path.write_text(json.dumps(record))
    with pytest.raises(AssertionError, match=field):
        assert_recorded_replay_identity(tmp_path)


@pytest.mark.parametrize("event, expected_head", [("pull_request", "b" * 40), ("workflow_dispatch", "a" * 40)])
def test_replay_stamps_the_pr_head_separately_from_the_checkout(event, expected_head):
    stamp = replay.replay_run_identity({"GITHUB_EVENT_NAME": event, "GITHUB_SHA": "a" * 40, "REPLAY_HEAD_SHA": "b" * 40})
    assert stamp["github_sha"] == "a" * 40
    assert stamp["github_head_sha"] == expected_head


def test_render_documents_the_inputs_to_rebuild_the_table():
    assert "the part files and the timing logs in ``logs/``" in replay.render.__doc__


def test_recorded_summary_regenerates():
    recorded_parts()
    summary, markdown = replay.render(RESULTS)
    assert len(summary["claims"]) == 10 and all(claim["holds"] for claim in summary["claims"])
    assert (
        "Its measured results come from the part files beside this one, its expected values from "
        "`scripts/replay.py`, and its runner table from the timing logs in `logs/`."
    ) in markdown
    assert "| Peak RSS (MiB) |" in markdown
    # Compare regenerated bytes once the workflow has recorded this renderer.
    if not provenance.is_stale("replay"):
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
    current_code = not provenance.is_stale("replay")
    for file_key in replay.FILES:
        register = parts[("register", file_key, "engine-shipped")]["register"]
        assert register["microcosm_sha"] == replay.MICROCOSM_SHA
        assert register["file_sha256"] == replay.REGISTER_FILE_SHA256
        if current_code:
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
