"""The weekly series: its points, its environments, its combiner and its results.

- The ten Monday points recompute from the committed PyPI snapshot, and for
  any upload history the rule picks the highest release uploaded before each
  Monday and never a backport. Point 1 and point 12 are named in the code.
- Each point's lock is the pinned lock with the engine and the point's forced
  packages substituted, line for line. The 2.154.0 lock is the head lock.
- points.json records, for every point, that its wheel certifies the
  measured dataset and holds a file defining a class for every panel
  variable. ``scripts/series_wheels.py`` reads those facts from PyPI by range
  request; its reading is tested here offline, on made-up wheels.
- The combiner's changes recompute independently, an unchanged value gives an
  exact zero, and it refuses points that are incomplete or unlike.
- The series kind of provenance covers the code the point jobs run and read,
  and its record holds the recorded run's point artifacts. The combiner is
  not on that code list: the combined files sit beside the points' folders,
  outside the record, and rebuild byte for byte from the recorded points'
  files with the combiner in the tree. Until a series run is recorded, the
  result tests at the end of this file fail, as the repository's other
  result tests do.
"""

import ast
import io
import json
import math
import re
import shutil
import string
import subprocess
import sys
import tempfile
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import measure  # noqa: E402
import provenance  # noqa: E402
import series_combine  # noqa: E402
import series_points  # noqa: E402
import series_wheels  # noqa: E402
from rules import stamped_by_one_run  # noqa: E402

RESULTS = ROOT / "results" / "series"
POINTS = series_points.points()
VERSIONS = [point["version"] for point in POINTS]
UPLOADS = series_points.load_json(series_points.UPLOADS)["releases"]
PINNED = (ROOT / series_points.PINNED_LOCK).read_text()


def pins(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        if "==" in line and not line.startswith("#"):
            name, version = line.strip().split("==")
            out[name] = version
    return out


def key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


# The points.


def test_the_uploads_snapshot_is_trimmed():
    assert UPLOADS, "an empty snapshot"
    for entry in UPLOADS:
        assert set(entry) == {"version", "upload_time", "yanked"}, entry
        assert entry["version"].startswith("2.") and isinstance(entry["yanked"], bool)
        assert series_points.utc(entry["upload_time"]) >= datetime(2026, 9, 1, tzinfo=timezone.utc)
        series_points.version_key(entry["version"])
    versions = [entry["version"] for entry in UPLOADS]
    assert len(set(versions)) == len(versions)
    assert {"2.2.1", "2.2.2", series_points.LAST_POINT} <= set(versions)


def test_the_monday_points_recompute_from_the_snapshot():
    days = series_points.mondays()
    assert days[0] == "2026-09-21" and days[-1] == "2026-11-23" and len(days) == 10
    assert all(date.fromisoformat(day).weekday() == 0 for day in days)
    chosen = series_points.monday_points(UPLOADS, days)
    recorded = [point for point in POINTS if point["rule"] == "monday"]
    assert [(p["monday"], p["version"], p["upload_time"]) for p in recorded] == [
        (c["monday"], c["version"], c["upload_time"]) for c in chosen
    ]
    assert POINTS[1:-1] == recorded


def test_the_first_and_last_points_are_named_in_the_code():
    assert len(POINTS) == 12
    assert [point["index"] for point in POINTS] == list(range(1, 13))
    first, last = POINTS[0], POINTS[-1]
    assert (first["version"], first["rule"], first["monday"]) == (series_points.FIRST_POINT, "first", None)
    assert (last["version"], last["rule"], last["monday"]) == (series_points.LAST_POINT, "head", None)
    head = pins(ROOT / "envs" / "head.txt")
    assert head["policyengine-us"] == series_points.LAST_POINT
    assert head["policyengine-core"] == last["engine"]["policyengine-core"]
    uploaded = {entry["version"]: entry["upload_time"] for entry in UPLOADS}
    for before, after in zip(POINTS, POINTS[1:]):
        assert key(before["version"]) < key(after["version"])
        assert series_points.utc(before["upload_time"]) < series_points.utc(after["upload_time"])
    for point in POINTS:
        assert point["upload_time"] == uploaded[point["version"]]
        cutoff = series_points.utc(point["upload_time"]).replace(microsecond=0) + timedelta(minutes=10)
        assert series_points.utc(point["engine_cutoff"]) == cutoff, point["version"]


def test_the_backport_is_not_a_point():
    """2.2.2, on release/2.2.x, was uploaded after higher releases had been."""
    uploaded = {entry["version"]: series_points.utc(entry["upload_time"]) for entry in UPLOADS}
    assert any(key(v) > key("2.2.2") and t < uploaded["2.2.2"] for v, t in uploaded.items())
    assert "2.2.2" not in VERSIONS


def iso(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


@st.composite
def histories(draw):
    """A main line of releases, some uploaded out of order by a race, plus
    backports: patches to an older minor version, each uploaded after a
    higher minor version's first release."""
    moment = datetime(2026, 9, 1, tzinfo=timezone.utc)
    main = []
    minors = draw(st.integers(1, 5))
    for minor in range(minors):
        for patch in range(draw(st.integers(1, 4))):
            moment += timedelta(minutes=draw(st.integers(1, 3 * 24 * 60)))
            main.append([f"2.{minor}.{patch}", moment])
    for i in draw(st.lists(st.integers(0, len(main) - 1), max_size=3)):
        if i + 1 < len(main):
            main[i][1], main[i + 1][1] = main[i + 1][1], main[i][1]
    backports = []
    for _ in range(draw(st.integers(0, 3)) if minors > 1 else 0):
        minor = draw(st.integers(0, minors - 2))
        higher = min(t for v, t in main if key(v)[1] > minor)
        patch = 1 + max(key(v)[2] for v, _ in main + backports if key(v)[1] == minor)
        backports.append([f"2.{minor}.{patch}", higher + timedelta(minutes=draw(st.integers(1, 30 * 24 * 60)))])
    yanked = draw(st.sets(st.sampled_from([v for v, _ in main])))
    uploads = [{"version": v, "upload_time": iso(t), "yanked": v in yanked} for v, t in main + backports]
    days = draw(st.lists(st.integers(0, 90), min_size=1, max_size=5))
    return (
        draw(st.permutations(uploads)),
        {v for v, _ in backports},
        [(date(2026, 9, 1) + timedelta(days=d)).isoformat() for d in days],
    )


@settings(deadline=None, max_examples=200)
@given(histories())
def test_each_monday_point_is_the_highest_release_uploaded_before_it(history):
    """The rule takes the highest version uploaded before the Monday. It never
    picks a backport. When the highest is yanked it refuses, rather than pick
    another release, which could be a backport, in its place."""
    uploads, backports, days = history
    expected = []
    for day in days:
        midnight = datetime.combine(date.fromisoformat(day), datetime.min.time(), timezone.utc)
        before = [u for u in uploads if series_points.utc(u["upload_time"]) < midnight]
        expected.append(max(before, key=lambda u: key(u["version"])) if before else None)
    if any(entry is None or entry["yanked"] for entry in expected):
        with pytest.raises(ValueError):
            series_points.monday_points(uploads, days)
        return
    chosen = series_points.monday_points(uploads, days)
    assert [c["version"] for c in chosen] == [entry["version"] for entry in expected]
    yanked = {u["version"] for u in uploads if u["yanked"]}
    for day, point in zip(days, chosen):
        assert point["version"] not in backports and point["version"] not in yanked
        assert series_points.utc(point["upload_time"]) < datetime.combine(date.fromisoformat(day), datetime.min.time(), timezone.utc)


def test_a_version_that_appears_twice_is_refused():
    entry = {"version": "2.0.0", "upload_time": "2026-09-01T00:00:00Z", "yanked": False}
    with pytest.raises(ValueError):
        series_points.monday_points([entry, dict(entry)], ["2026-09-07"])
    yanked = {"version": "2.1.0", "upload_time": "2026-09-02T00:00:00Z", "yanked": True}
    with pytest.raises(ValueError, match="yanked"):
        series_points.monday_points([entry, yanked], ["2026-09-07"])
    assert series_points.monday_points([entry, yanked], ["2026-09-02"])[0]["version"] == "2.0.0"
    with pytest.raises(ValueError):
        series_points.version_key("2.0.0rc1")


# The environments.


@pytest.mark.parametrize("version", VERSIONS)
def test_each_lock_is_the_pinned_lock_with_the_engine_substituted(version):
    point = series_points.point_named(version)
    lock = (ROOT / series_points.SERIES / f"{version}.lock.txt").read_text()
    assert lock == series_points.build_lock(PINNED, series_points.point_pins(point))
    pinned_lines, lines = series_points.lock_pins(PINNED), series_points.lock_pins(lock)
    assert [name for name, _ in lines] == [name for name, _ in pinned_lines], "the same packages in the same order"
    before, after = dict(pinned_lines), dict(lines)
    moved = {name for name in after if after[name] != before[name]}
    assert moved <= set(series_points.ENGINE) | set(point["forced"])
    assert set(point["forced"]) <= moved, "a forced package leaves its pinned version"
    for name in series_points.ENGINE:
        assert after[name] == point["engine"][name]
    requirements = (ROOT / series_points.SERIES / f"{version}.txt").read_text()
    assert requirements == series_points.requirements(point, len(POINTS))
    wanted = pins(ROOT / series_points.SERIES / f"{version}.txt")
    assert wanted == {**point["engine"], **{name: after[name] for name in wanted if name not in series_points.ENGINE}}


def test_the_head_point_lock_is_the_head_lock():
    lock = ROOT / series_points.SERIES / f"{series_points.LAST_POINT}.lock.txt"
    assert lock.read_bytes() == (ROOT / "envs" / "head.lock.txt").read_bytes()


def test_only_forced_packages_leave_their_pinned_versions():
    pinned = dict(series_points.lock_pins(PINNED))
    for point in POINTS:
        assert set(point["engine"]) == set(series_points.ENGINE)
        assert set(point["forced"]).isdisjoint(series_points.ENGINE)
        assert set(point["forced_because"]) == set(point["forced"])
        for name, version in point["forced"].items():
            assert name in pinned and version != pinned[name], (point["version"], name)


def test_each_engine_rule_deviation_records_its_evidence():
    """A point that runs another core than the engine rule's says which core
    the rule picks, and carries what the Series run that killed it showed:
    the cgroup cap and the swap filled, the row it was in, the row before it
    and the rows the rule's core finished, in panel order."""
    workflow = (ROOT / ".github" / "workflows" / "series.yml").read_text()
    assert workflow.count('echo 14G | sudo tee "$cg/memory.max"') == len(measure.PERIODS)
    assert "size=$(( avail - 8 < 48 ? avail - 8 : 48 ))" in workflow
    ids = [metric for metric, *_ in measure.PANEL]
    deviating = [point for point in POINTS if "engine_rule_deviation" in point]
    assert deviating
    assert len({point["engine_rule_deviation"]["job"] for point in deviating}) == len(deviating)
    for point in deviating:
        deviation = point["engine_rule_deviation"]
        assert set(deviation) == {
            "package", "rule", "runs_upload_time", "because", "run", "job", "last_row", "killed_in",
            "memory_peak_mib", "swap_peak_mib", "value_changes_between", "rows_under_rule",
        }
        assert deviation["package"] == "policyengine-core"
        runs = point["engine"]["policyengine-core"]
        key = series_points.version_key
        assert key(deviation["rule"]) < key(runs)
        assert series_points.utc(deviation["runs_upload_time"]) > series_points.utc(point["engine_cutoff"])
        assert all(key(deviation["rule"]) < key(version) <= key(runs) for version in deviation["value_changes_between"])
        # The kill: RAM at the cap, and swap at the swap file's size less mkswap's header page.
        assert deviation["memory_peak_mib"] == 14 * 1024 and deviation["swap_peak_mib"] == 48 * 1024 - 1
        assert ids.index(deviation["killed_in"]) == ids.index(deviation["last_row"]) + 1
        finished = deviation["rows_under_rule"]
        assert [row["id"] for row in finished] == ids[: ids.index(deviation["last_row"]) + 1]
        assert all(isinstance(row["value"], float) and math.isfinite(row["value"]) for row in finished)
        for text in (f"Series run {deviation['run']}", deviation["killed_in"], deviation["last_row"], "14 GiB memory cap", "48 GiB of swap"):
            assert text in deviation["because"], (point["version"], text)
    for point in POINTS:
        if point not in deviating:
            assert "engine_rule_deviation" not in point


SERIES_FILES = sorted(
    [series_points.UPLOADS, series_points.POINTS] + [f"{series_points.SERIES}/{v}{suffix}" for v in VERSIONS for suffix in (".txt", ".lock.txt")]
)


def test_envs_series_holds_the_points_files_only():
    """The series code list takes envs/series's files from points.json, so
    this test is what keeps any other file out of the folder. It passes over
    Finder's .DS_Store, which .gitignore keeps out of the repository."""
    listed = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / series_points.SERIES).iterdir() if p.name != ".DS_Store")
    assert listed == SERIES_FILES
    assert ".DS_Store" in (ROOT / ".gitignore").read_text().splitlines()


def test_a_stray_file_in_envs_series_leaves_the_series_code_alone(tmp_path):
    folder = tmp_path / series_points.SERIES
    folder.mkdir(parents=True)
    (tmp_path / series_points.POINTS).write_bytes((ROOT / series_points.POINTS).read_bytes())
    (folder / ".DS_Store").write_bytes(b"\0")
    (folder / "notes.txt").write_text("")
    assert series_points.series_code(tmp_path) == series_points.SERIES_CODE


def test_the_lock_builder_refuses_what_the_pinned_lock_lacks():
    pinned = "a==1\nb==2\n"
    assert series_points.build_lock(pinned, {"b": "3"}) == "a==1\nb==3\n"
    with pytest.raises(ValueError, match="holds no c"):
        series_points.build_lock(pinned, {"c": "3"})
    for bad in ("a==1\na==2\n", "a>=1\n", "a==1\n\n", " a==1\n", "a===1\n"):
        with pytest.raises(ValueError):
            series_points.build_lock(bad, {})


names = st.text(string.ascii_lowercase + "-", min_size=1, max_size=8).filter(lambda s: s[0] != "-")
versions = st.text(string.digits + ".", min_size=1, max_size=6)


@given(st.dictionaries(names, versions, min_size=1, max_size=8), st.data())
def test_the_lock_builder_substitutes_line_for_line(locked, data):
    order = data.draw(st.permutations(sorted(locked)))
    pinned = "".join(f"{name}=={locked[name]}\n" for name in order)
    chosen = data.draw(st.dictionaries(st.sampled_from(order), versions))
    lines = series_points.lock_pins(series_points.build_lock(pinned, chosen))
    assert [name for name, _ in lines] == list(order)
    for name, version in lines:
        assert version == chosen.get(name, locked[name])


def test_points_json_records_that_every_point_certifies_the_measured_dataset():
    """These fields are what series_wheels.py read from PyPI; run it to check
    them again. Each point's job checks the same fact at run time."""
    document = series_points.load_json(series_points.POINTS)
    assert "system.py" in document["dataset_source"] and "range request" in document["dataset_source"]
    assert "scripts/series_wheels.py" in document["dataset_source"]
    for point in POINTS:
        assert point["default_dataset_sha256"] == measure.DATASET_SHA256, point["version"]
        assert point["default_dataset"].endswith("/populace_us_2024.h5@populace-us-2024-spm-20260909")


def test_points_json_records_a_class_for_every_panel_variable():
    """As read by series_wheels.py: a file in each wheel defines a class for
    every panel variable. measure.py checks at run time that the release's
    system registers each one."""
    document = series_points.load_json(series_points.POINTS)
    assert document["panel_variables_checked"] == series_wheels.panel_variables()
    assert "central directory" in document["panel_variables_source"]
    assert "scripts/series_wheels.py" in document["panel_variables_source"]
    for point in POINTS:
        assert set(series_wheels.FIELDS) <= set(point), point["version"]
        assert point["panel_variables_missing"] == [], point["version"]


SYSTEM_PY = '''"""A made-up system.py."""
DEFAULT_DATASET = "hf://datasets/policyengine/populace-us/populace_us_2024.h5@rev"
DEFAULT_DATASET_SHA256 = (
    "{sha}"
)


def check(actual):
    if actual != DEFAULT_DATASET_SHA256:
        raise ValueError(DEFAULT_DATASET)
'''


def made_up_wheel(system: str, members: dict[str, str], padding: int = 0) -> bytes:
    handle = io.BytesIO()
    with zipfile.ZipFile(handle, "w", zipfile.ZIP_DEFLATED) as archive:
        if padding:
            archive.writestr("policyengine_us/data/padding.bin", b"\0" * padding, compress_type=zipfile.ZIP_STORED)
        archive.writestr(series_wheels.SYSTEM, system)
        for name, text in members.items():
            archive.writestr(name, text)
    return handle.getvalue()


MEMBERS = {
    "policyengine_us/variables/gov/usda/snap/snap.py": "from x import Variable\n\n\nclass snap(Variable):\n    pass\n",
    "policyengine_us/variables/gov/usda/snap/my_snap.py": "class wic(Variable):\n    pass\n",
    "policyengine_us/variables/gov/usda/wic/wic.py": "class wic_eligible(Variable):\n    pass\n",
    "policyengine_us/parameters/ctc.py": "class ctc(Variable):\n    pass\n",
    "policyengine_us/variables/gov/irs/credits/eitc.py": "class eitc(Variable):\n    pass\n",
}


def test_the_wheel_reader_takes_the_default_dataset_and_the_defined_variables():
    sha = "ab" * 32
    data = made_up_wheel(SYSTEM_PY.format(sha=sha), MEMBERS)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        facts = series_wheels.wheel_facts(archive, ["ctc", "eitc", "snap", "wic"])
    assert facts == {
        "default_dataset": "hf://datasets/policyengine/populace-us/populace_us_2024.h5@rev",
        "default_dataset_sha256": sha,
        # ctc's file sits outside variables/, wic's defines another class, and
        # my_snap.py is not named for the variable it defines.
        "panel_variables_missing": ["ctc", "wic"],
    }
    point = {"version": "2.0.0", **facts}
    assert series_wheels.differences(point, facts) == []
    for field in series_wheels.FIELDS:
        assert len(series_wheels.differences({**point, field: "other"}, facts)) == 1, field


@pytest.mark.parametrize(
    "system",
    (
        SYSTEM_PY.format(sha="ab" * 32) + 'DEFAULT_DATASET = "hf://another"\n',
        SYSTEM_PY.format(sha="ab" * 32).replace('DEFAULT_DATASET = "', 'DEFAULT_DATASET = f"'),
        SYSTEM_PY.format(sha="ab" * 32).replace("DEFAULT_DATASET_SHA256 =", "OTHER ="),
        'DEFAULT_DATASET = "hf://x"\nDEFAULT_DATASET_SHA256 = 1\n',
    ),
)
def test_the_wheel_reader_refuses_a_default_it_cannot_read_once(system):
    with zipfile.ZipFile(io.BytesIO(made_up_wheel(system, MEMBERS))) as archive:
        with pytest.raises(ValueError):
            series_wheels.wheel_facts(archive, ["snap"])


def test_the_wheel_reader_reads_by_range_not_the_whole_wheel():
    data = made_up_wheel(SYSTEM_PY.format(sha="cd" * 32), MEMBERS, padding=4 << 20)
    asked = []

    def fetch(start: int, end: int) -> bytes:
        asked.append((start, end))
        return data[start : end + 1]

    archive, reader = series_wheels.open_wheel(fetch, len(data))
    with archive:
        facts = series_wheels.wheel_facts(archive, ["snap"])
    assert facts["default_dataset_sha256"] == "cd" * 32 and facts["panel_variables_missing"] == []
    assert asked and reader.requests == len(asked)
    assert reader.fetched == sum(end - start + 1 for start, end in asked) < len(data) // 8


# The combiner.

ENGINES = [
    {"policyengine-us": "2.0.0", "policyengine-core": "3.0.0", "spm-calculator": "1.0.0"},
    {"policyengine-us": "2.1.0", "policyengine-core": "3.1.0", "spm-calculator": "1.0.0"},
    {"policyengine-us": "2.2.0", "policyengine-core": "3.1.0", "spm-calculator": "1.1.0"},
    {"policyengine-us": "2.3.0", "policyengine-core": "3.2.0", "spm-calculator": "1.1.0"},
    {"policyengine-us": "2.4.0", "policyengine-core": "3.3.0", "spm-calculator": "1.1.0"},
]


def fake_points(count: int, forced=None) -> list[dict]:
    forced = forced or {}
    return [
        {
            "index": i + 1,
            "version": ENGINES[i]["policyengine-us"],
            "rule": "monday",
            "why": f"point {i + 1}",
            "monday": None,
            "upload_time": f"2026-09-{i + 10:02d}T00:00:00Z",
            "engine": dict(ENGINES[i]),
            "forced": forced.get(i, {}),
        }
        for i in range(count)
    ]


def fake_files(point: dict, rows: list[tuple], extra_freeze=None) -> dict:
    """rows: (period, id, unit, value)."""
    frozen = {**point["engine"], "pytest": "9.0.0", **(extra_freeze or {}), **point["forced"]}
    panels = {}
    for period, metric, unit, value in rows:
        panels.setdefault(period, []).append(
            {"period": period, "id": metric, "variable": metric, "kind": "sum", "unit": unit, "value": value, "error": None}
        )
    return {
        "environment": {
            "label": point["version"],
            "packages": dict(point["engine"]),
            "dataset": {"sha256": measure.DATASET_SHA256, "file": "populace_us_2024.h5", "revision": "r"},
            "release_default_dataset": "hf://default",
            "release_default_dataset_sha256": measure.DATASET_SHA256,
        },
        "freeze": "".join(f"{name}=={version}\n" for name, version in sorted(frozen.items())),
        "panels": [{"period": period, "rows": panels[period]} for period in sorted(panels)],
    }


# The pinned lock the made-up points derive from: its engine, and pytest.
PINNED_FAKE = {"policyengine-us": "2.9.9", "policyengine-core": "3.9.9", "spm-calculator": "1.9.9", "pytest": "9.0.0"}


def test_the_combiner_reports_each_value_and_change():
    points = fake_points(3, forced={0: {"pytest": "8.0.0"}})
    values = {"x_total": [100.0, 100.0, 150.0], "x_units": [0.0, 5.0, 5.0]}
    measured = {
        point["version"]: fake_files(
            point, [(2024, "x_total", "usd", values["x_total"][i]), (2024, "x_units", "people", values["x_units"][i])]
        )
        for i, point in enumerate(points)
    }
    result = series_combine.combine(points, measured, PINNED_FAKE)
    rows = {row["id"]: row for row in result["rows"]}
    assert [r["id"] for r in result["rows"]] == ["x_total", "x_units"]
    total = rows["x_total"]
    assert [v["value"] for v in total["values"]] == [100.0, 100.0, 150.0]
    assert total["steps"][0]["difference"] == 0.0 and total["steps"][0]["relative_difference"] == 0.0
    assert total["steps"][1] == {"from": "2.1.0", "to": "2.2.0", "difference": 50.0, "relative_difference": 0.5}
    assert total["cumulative"][1] == {"from": "2.0.0", "to": "2.2.0", "difference": 50.0, "relative_difference": 0.5}
    units = rows["x_units"]
    assert units["steps"][0]["difference"] == 5.0 and units["steps"][0]["relative_difference"] is None
    assert units["steps"][1]["difference"] == 0.0 and units["steps"][1]["relative_difference"] == 0.0
    text = series_combine.markdown(result)
    assert "| x_total | dollars | $0.00bn | $0.00bn | $0.00bn |" in text
    assert "| x_units | people | n/a | 0 |" in text, "a change from zero, then an exact zero"
    assert "| x_total | dollars | 0 | +50.00% |" in text


def test_the_combiner_labels_every_package_change():
    points = fake_points(4, forced={0: {"pytest": "8.0.0"}})
    measured = {point["version"]: fake_files(point, [(2024, "x_total", "usd", 1.0)]) for point in points}
    result = series_combine.combine(points, measured, PINNED_FAKE)
    changes = [{c["package"]: (c["from"], c["to"]) for c in step["changes"]} for step in result["steps"]]
    assert changes == [
        {"policyengine-us": ("2.0.0", "2.1.0"), "policyengine-core": ("3.0.0", "3.1.0"), "pytest": ("8.0.0", "9.0.0")},
        {"policyengine-us": ("2.1.0", "2.2.0"), "spm-calculator": ("1.0.0", "1.1.0")},
        {"policyengine-us": ("2.2.0", "2.3.0"), "policyengine-core": ("3.1.0", "3.2.0")},
    ]
    assert result["steps"][1]["unchanged_engine"] == [{"package": "policyengine-core", "version": "3.1.0"}]
    text = series_combine.markdown(result)
    assert "| 1 → 2 | 2.0.0 → 2.1.0 | 3.0.0 → 3.1.0 | 1.0.0, unchanged | pytest 8.0.0 → 9.0.0 |" in text
    assert "| 2 → 3 | 2.1.0 → 2.2.0 | 3.1.0, unchanged | 1.0.0 → 1.1.0 | none |" in text
    assert "at one step (2.1.0 → 2.2.0), spm-calculator" in text
    assert "2 of the 3 steps also change policyengine-core" in text
    assert "whose pinned side runs 2.9.9, with policyengine-core 3.9.9 and spm-calculator 1.9.9" in text


def test_the_combiner_reports_an_engine_rule_deviation_and_forced_packages():
    points = fake_points(3)
    points[0]["engine_rule_deviation"] = {"package": "policyengine-core", "rule": "2.9.0", "runs_upload_time": "2026-09-20T00:00:00Z"}
    points[1]["engine_rule_deviation"] = {"package": "policyengine-core", "rule": "3.0.5", "runs_upload_time": "2026-09-21T00:00:00Z"}
    measured = {point["version"]: fake_files(point, [(2024, "x_total", "usd", 1.0)]) for point in points}
    result = series_combine.combine(points, measured, PINNED_FAKE)
    assert [point["engine_rule_deviation"] for point in result["points"]] == [
        points[0]["engine_rule_deviation"], points[1]["engine_rule_deviation"], None
    ]
    text = series_combine.markdown(result)
    assert "| 1 | 2.0.0 | 2026-09-10 00:00 | point 1 | 3.0.0 (rule: 2.9.0) | 1.0.0 | none |" in text
    assert "| 3 | 2.2.0 | 2026-09-12 00:00 | point 3 | 3.1.0 | 1.1.0 | none |" in text
    assert (
        "- Points 1 and 2 run policyengine-core 3.0.0 (on PyPI from 2026-09-20) or 3.1.0 (on PyPI from 2026-09-21) "
        "instead of the core the engine rule picks" in text
    )
    assert "starts at 2.0.0, with policyengine-core 3.0.0 (rule: 2.9.0) and spm-calculator 1.0.0." in text
    assert "- Every package outside the engine stays at its version in `envs/pinned.lock.txt`.\n" in text
    points = fake_points(3, forced={1: {"pytest": "8.0.0"}})
    points[2]["engine_rule_deviation"] = {"package": "policyengine-core", "rule": "3.0.9", "runs_upload_time": "2026-09-22T00:00:00Z"}
    measured = {point["version"]: fake_files(point, [(2024, "x_total", "usd", 1.0)]) for point in points}
    text = series_combine.markdown(series_combine.combine(points, measured, PINNED_FAKE))
    assert "- Point 3 runs policyengine-core 3.1.0 (on PyPI from 2026-09-22) instead of" in text
    assert "except the forced packages the points table lists, which a point's engine requires." in text
    assert "| 2 | 2.1.0 | 2026-09-11 00:00 | point 2 | 3.1.0 | 1.0.0 | pytest 8.0.0 |" in text
    no_deviation = series_combine.markdown(series_combine.combine(fake_points(2), {p["version"]: fake_files(p, [(2024, "x_total", "usd", 1.0)]) for p in fake_points(2)}, PINNED_FAKE))
    assert "instead of the core the engine rule picks" not in no_deviation and "(rule:" not in no_deviation
    points[2]["engine_rule_deviation"]["package"] = "spm-calculator"
    with pytest.raises(ValueError, match="outside policyengine-core"):
        series_combine.markdown(series_combine.combine(points, measured, PINNED_FAKE))


finite = st.one_of(
    st.sampled_from([0.0, -0.0, 1.0, -3.0, 2.5e9]),
    st.floats(min_value=-1e12, max_value=1e12, allow_nan=False, allow_infinity=False),
)


@settings(deadline=None, max_examples=150)
@given(st.integers(2, 5), st.integers(1, 3), st.data())
def test_the_combiner_changes_recompute_independently(count, metrics, data):
    points = fake_points(count)
    grid = [[data.draw(finite) for _ in range(count)] for _ in range(metrics)]
    for row in grid:
        if data.draw(st.booleans()):
            row[-1] = row[0]  # an unchanged value, now and then
    measured = {
        point["version"]: fake_files(point, [(2026, f"m{m}", "usd", grid[m][i]) for m in range(metrics)])
        for i, point in enumerate(points)
    }
    result = series_combine.combine(points, measured, PINNED_FAKE)
    assert [row["id"] for row in result["rows"]] == [f"m{m}" for m in range(metrics)]
    for m, row in enumerate(result["rows"]):
        values = grid[m]
        assert [v["value"] for v in row["values"]] == values
        for i in range(1, count):
            for got, base in ((row["steps"][i - 1], values[i - 1]), (row["cumulative"][i - 1], values[0])):
                difference = values[i] - base
                assert got["difference"] == difference
                if base == 0:
                    assert got["relative_difference"] is None
                else:
                    assert got["relative_difference"] == difference / abs(base)
                if values[i] == base:
                    assert got["difference"] == 0, "an unchanged value gives an exact zero"


def spoil(case: str, points: list[dict], measured: dict) -> None:
    second = measured[points[1]["version"]]
    row = second["panels"][0]["rows"][0]
    if case == "missing row":
        second["panels"][0]["rows"].pop()
    elif case == "error":
        row.update(value=None, error="boom")
    elif case == "not a float":
        row["value"] = 1
    elif case == "another variable":
        row["variable"] = "other"
    elif case == "another unit":
        row["unit"] = "people"
    elif case == "engine differs":
        second["environment"]["packages"]["policyengine-core"] = "0.0.1"
    elif case == "freeze differs":
        second["freeze"] = second["freeze"].replace("spm-calculator==1.0.0", "spm-calculator==0.9")
    elif case == "dataset differs":
        second["environment"]["dataset"]["sha256"] = "0" * 64
    elif case == "default differs":
        second["environment"]["release_default_dataset_sha256"] = "0" * 64
    elif case == "label differs":
        second["environment"]["label"] = "head"
    elif case == "a row twice":
        second["panels"][0]["rows"].append(dict(row))
    elif case == "point missing":
        del measured[points[1]["version"]]
    elif case == "extra point":
        measured["9.9.9"] = second
    elif case == "package added":
        second["freeze"] += "zzz==1.0\n"
    elif case == "pinned package moved":
        second["freeze"] = second["freeze"].replace("pytest==9.0.0", "pytest==8.0.0")
    elif case == "another default dataset":
        second["environment"]["release_default_dataset"] = "hf://another"


@pytest.mark.parametrize(
    "case",
    (
        "missing row",
        "error",
        "not a float",
        "another variable",
        "another unit",
        "engine differs",
        "freeze differs",
        "dataset differs",
        "default differs",
        "label differs",
        "a row twice",
        "point missing",
        "extra point",
        "package added",
        "pinned package moved",
        "another default dataset",
    ),
)
def test_the_combiner_refuses_points_that_are_incomplete_or_unlike(case):
    points = fake_points(3)
    measured = {
        point["version"]: fake_files(point, [(2024, "a_total", "usd", 1.0), (2024, "b_total", "usd", 2.0)])
        for point in points
    }
    series_combine.combine(points, json.loads(json.dumps(measured)), PINNED_FAKE)
    spoil(case, points, measured)
    with pytest.raises(ValueError):
        series_combine.combine(points, measured, PINNED_FAKE)


def made_up_value(index: int, period: int, metric: int) -> float:
    return 1e9 * (index + period - 2000) + metric


def lay_out_points(folder: Path, value=made_up_value) -> None:
    """Files for every real point, as its job would write them, with made-up values."""
    for point in POINTS:
        write_point(folder / point["version"], point, value)


def write_point(out: Path, point: dict, value=made_up_value, *, run=1) -> None:
    """One real point's files, as its job would write them, with made-up values."""
    out.mkdir(parents=True)
    lock = (ROOT / series_points.SERIES / f"{point['version']}.lock.txt").read_text()
    (out / "freeze.txt").write_text(lock)
    environment = {
        "label": point["version"],
        "series_point": point["index"],
        "run": {"github_repository": provenance.REPOSITORY, "github_run_id": str(run)},
        "code_sha256": {"scripts/measure.py": "made-up hash"},
        "packages": dict(point["engine"]),
        "dataset": {"repo": measure.DATASET_REPO, "file": measure.DATASET_FILE, "revision": measure.DATASET_REVISION, "sha256": measure.DATASET_SHA256},
        "release_default_dataset": point["default_dataset"],
        "release_default_dataset_sha256": point["default_dataset_sha256"],
    }
    (out / "environment.json").write_text(json.dumps(environment))
    for period in measure.PERIODS:
        rows = [
            {"period": period, "id": m, "variable": v, "kind": k, "unit": u, "value": float(value(point["index"], period, i)), "error": None}
            for i, (m, v, k, u) in enumerate(measure.PANEL)
        ]
        (out / f"panel-{period}.json").write_text(json.dumps({"period": period, "rows": rows}))


COMBINER = ROOT / "scripts" / "series_combine.py"


def run_combiner(folder: Path, out: Path) -> subprocess.CompletedProcess:
    """The combiner in this tree, as the workflow and the README run it."""
    return subprocess.run([sys.executable, str(COMBINER), str(folder), "--out", str(out)], capture_output=True, text=True)


def test_the_combiner_command_on_the_real_points(tmp_path):
    lay_out_points(tmp_path / "points")
    done = run_combiner(tmp_path / "points", tmp_path / "out")
    assert done.returncode == 0, done.stderr
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["series.csv", "series.json", "series.md"]
    assert sorted(series_combine.FILES) == ["series.csv", "series.json", "series.md"]
    text = (tmp_path / "out" / "series.md").read_text()
    pinned = pins(ROOT / "envs" / "pinned.txt")
    first = POINTS[0]
    core_steps = sum(a["engine"]["policyengine-core"] != b["engine"]["policyengine-core"] for a, b in zip(POINTS, POINTS[1:]))
    assert (
        f"Each step changes policyengine-us; {core_steps} of the {len(POINTS) - 1} steps also change policyengine-core, "
        "and, at one step (2.90.2 → 2.107.4), spm-calculator." in text
    )
    deviating = [point for point in POINTS if "engine_rule_deviation" in point]
    assert (
        "- Points " + ", ".join(str(p["index"]) for p in deviating[:-1]) + f" and {deviating[-1]['index']} run "
        f"policyengine-core {first['engine']['policyengine-core']} (on PyPI from "
        f"{first['engine_rule_deviation']['runs_upload_time'][:10]}) instead of the core the engine rule picks" in text
    )
    for point in POINTS:
        core = point["engine"]["policyengine-core"]
        if point in deviating:
            core += f" (rule: {point['engine_rule_deviation']['rule']})"
        assert f"| {point['index']} | {point['version']} | " in text and f" | {core} | {point['engine']['spm-calculator']} | none |" in text
    assert "- Every package outside the engine stays at its version in `envs/pinned.lock.txt`.\n" in text
    assert (
        f"The change from point 1 starts at {first['version']}, with policyengine-core {first['engine']['policyengine-core']} "
        f"(rule: {first['engine_rule_deviation']['rule']}) "
        f"and spm-calculator {first['engine']['spm-calculator']}. It does not reconcile with the comparison in "
        f"`results/comparison.md`, whose pinned side runs {pinned['policyengine-us']}, with policyengine-core "
        f"{pinned['policyengine-core']} and spm-calculator {pinned['spm-calculator']}." in text
    )
    assert text.startswith(f"# Weekly series\n\nThis file gives the aggregate panel on one dataset under {len(POINTS)} ")
    # The change tables hold dollars, people and SPM units alike.
    assert "### Change from the previous point, in the row's unit, 2024" in text
    assert "### Change from point 1, in the row's unit, 2026" in text
    assert "dollars or people" not in text and "| snap_units | SPM units |" in text
    assert "| 8 → 9 | 2.90.2 → 2.107.4 | 3.34.2 → 3.34.10 | 1.0.0.post1 → 1.1.0 | none |" in text
    assert "| 1 → 2 | 2.2.1 → 2.6.17 | 3.32.12, unchanged | 1.0.0.post1, unchanged | none |" in text
    assert "| 3 → 4 | 2.15.11 → 2.24.4 | 3.32.12 → 3.32.16 | 1.0.0.post1, unchanged | none |" in text
    result = json.loads((tmp_path / "out" / "series.json").read_text())
    for step, (before, after) in zip(result["steps"], zip(POINTS, POINTS[1:])):
        core = [c for c in step["changes"] if c["package"] == "policyengine-core"]
        if before["engine"]["policyengine-core"] == after["engine"]["policyengine-core"]:
            assert core == [] and {"package": "policyengine-core", "version": after["engine"]["policyengine-core"]} in step["unchanged_engine"]
        else:
            assert core == [{"package": "policyengine-core", "from": before["engine"]["policyengine-core"], "to": after["engine"]["policyengine-core"]}]
    assert [point.get("engine_rule_deviation") for point in result["points"]] == [point.get("engine_rule_deviation") for point in POINTS]
    lines = (tmp_path / "out" / "series.csv").read_text().splitlines()
    assert len(lines) == 1 + len(POINTS) * len(measure.PANEL) * len(measure.PERIODS)
    for word in ("pass", "fail", "tolerance", "stable", "significant", "drift"):
        assert word not in text.lower(), word


@pytest.mark.parametrize(
    ("change", "message"),
    (
        ("missing year", "expected panel files"),
        ("wrong period", "expected panel period"),
        ("missing metric", "rows do not match the measurement panel"),
        ("wrong variable", "rows do not match the measurement panel"),
        ("mixed runs", "different workflow runs"),
        ("mixed code", "different or missing code hashes"),
    ),
)
def test_the_combiner_command_refuses_incomplete_or_mixed_point_files(tmp_path, change, message):
    folder, out = tmp_path / "points", tmp_path / "out"
    lay_out_points(folder)
    if change in ("mixed runs", "mixed code"):
        path = folder / VERSIONS[-1] / "environment.json"
        stamp = json.loads(path.read_text())
        if change == "mixed runs":
            stamp["run"]["github_run_id"] = "2"
        else:
            stamp["code_sha256"]["scripts/measure.py"] = "another made-up hash"
        path.write_text(json.dumps(stamp))
    else:
        for version in VERSIONS:
            path = folder / version / "panel-2026.json"
            if change == "missing year":
                path.unlink()
                continue
            panel = json.loads(path.read_text())
            if change == "wrong period":
                panel["period"] = 2024
            elif change == "missing metric":
                panel["rows"].pop()
            else:
                panel["rows"][0]["variable"] = "another_variable"
            path.write_text(json.dumps(panel))
    done = run_combiner(folder, out)
    assert done.returncode != 0
    assert message in done.stderr
    assert not out.exists()


def test_the_combiner_command_refuses_a_folder_for_no_point(tmp_path):
    lay_out_points(tmp_path / "points")
    (tmp_path / "points" / "9.9.9").mkdir()
    done = run_combiner(tmp_path / "points", tmp_path / "out")
    assert done.returncode != 0 and "9.9.9" in done.stderr


# Provenance and the workflow.

WORKFLOW = (ROOT / ".github" / "workflows" / "series.yml").read_text()
MEASURE_WORKFLOW = (ROOT / ".github" / "workflows" / "measure.yml").read_text()


def test_the_series_kind_names_its_code_record_and_artifacts():
    kind = provenance.KINDS["series"]
    assert kind["code"] is series_points.SERIES_CODE
    assert kind["code"] == (
        "scripts/series_points.py",
        "scripts/measure.py",
        "scripts/rules.py",
        "envs/pinned.lock.txt",
        ".github/workflows/series.yml",
        *[path for path in SERIES_FILES if path != series_points.UPLOADS],
    )
    assert all((ROOT / path).is_file() for path in kind["code"])
    assert "scripts/series_combine.py" not in kind["code"], "a combiner edit must leave the recorded points current"
    assert "scripts/series_wheels.py" not in kind["code"], "no point's run reads the wheel checker"
    assert series_points.UPLOADS not in kind["code"], "no point's run reads the uploads snapshot"
    assert kind["record"] == "results/series/provenance.json"
    assert kind["folder"] == "results/series"
    assert kind["artifacts"] == {f"series-{v}": (f"results/series/{v}", "**/*") for v in VERSIONS}
    assert "results-series" not in kind["artifacts"], "recording leaves the run's combined artifact alone"
    assert kind["outside"] == ("results/series/series.json", "results/series/series.csv", "results/series/series.md")
    assert kind["stamped"] == tuple(f"results/series/{v}/environment.json" for v in VERSIONS)
    assert provenance.KINDS["measure"]["code"] is measure.MEASUREMENT_CODE


def test_the_series_is_stale_exactly_when_its_code_differs(tmp_path):
    kind = provenance.KINDS["series"]
    for path in kind["code"]:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(f"content of {path}\n")
    assert provenance.is_stale("series", tmp_path), "no record yet"
    record = tmp_path / kind["record"]
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps({"code_sha256": provenance.code_hashes("series", tmp_path)}))
    assert not provenance.is_stale("series", tmp_path)
    for path in kind["code"]:
        original = (tmp_path / path).read_text()
        (tmp_path / path).write_text(original + "changed\n")
        assert provenance.is_stale("series", tmp_path), path
        (tmp_path / path).write_text(original)
    assert not provenance.is_stale("series", tmp_path)
    # The combiner, the uploads snapshot and the combined files decide no
    # point's files, so an edit to any of them leaves the record current.
    for path in ("scripts/series_combine.py", series_points.UPLOADS, *kind["outside"]):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text("before\n")
        (tmp_path / path).write_text("after an edit\n")
        assert not provenance.is_stale("series", tmp_path), path


def job(name: str) -> str:
    """One job's text in the series workflow."""
    jobs = re.split(r"(?m)^  (?=\w[\w-]*:\n)", WORKFLOW[WORKFLOW.index("\njobs:\n") :])
    found = [text for text in jobs if text.startswith(f"{name}:\n")]
    assert len(found) == 1, name
    return found[0]


def local_imports(path: Path) -> set[str]:
    """The modules in scripts/ that a script imports, at any depth."""
    found, todo = set(), [path]
    while todo:
        for node in ast.walk(ast.parse(todo.pop().read_text())):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module]
            else:
                continue
            for name in names:
                module = ROOT / "scripts" / f"{name.split('.')[0]}.py"
                if module.is_file() and module.relative_to(ROOT).as_posix() not in found:
                    found.add(module.relative_to(ROOT).as_posix())
                    todo.append(module)
    return found


def test_the_code_list_holds_every_script_a_point_job_runs():
    """Each script the point jobs run, the matrix that picks them, and every
    module in scripts/ those import, at any depth, is on the series code list.
    The combiner is not among them: only the combine job runs it."""
    point = set(re.findall(r"scripts/\w+\.py", job("point")))
    stale = set(re.findall(r"scripts/\w+\.py", job("stale")))
    assert point == {"scripts/series_points.py", "scripts/measure.py"}
    assert stale == {"scripts/provenance.py", "scripts/series_points.py"}
    ran = point | stale - {"scripts/provenance.py"}
    imported = set().union(*(local_imports(ROOT / path) for path in ran))
    assert imported == {"scripts/measure.py", "scripts/rules.py"}
    assert ran | imported <= set(provenance.KINDS["series"]["code"])
    assert "scripts/series_combine.py" not in ran | imported
    assert set(re.findall(r"scripts/\w+\.py", job("combine"))) == {"scripts/series_combine.py"}
    assert "scripts/series_points.py" in local_imports(ROOT / "scripts" / "series_combine.py")


def lay_out_artifacts(base: Path, root: Path) -> dict[str, Path]:
    """Each point's artifact under base/<artifact> and its committed copy
    under root, with the combined files beside the points' folders."""
    downloaded = {}
    for artifact, (folder, _) in provenance.KINDS["series"]["artifacts"].items():
        downloaded[artifact] = base / artifact
        for name in ("environment.json", "panel-2024.json"):
            for target in (downloaded[artifact] / name, root / folder / name):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(f"{artifact}/{name}")
    for name in provenance.KINDS["series"]["outside"]:
        (root / name).write_text(f"combined: {name}")
    return downloaded


LEFT_ALONE = ("none", "edit a combined file", "remove a combined file")
REFUSED = (
    "stray top-level file",
    "stray nested file",
    "folder for no point",
    "folder for the combined artifact",
    "edit",
    "remove",
    "linked point folder",
)


@pytest.mark.parametrize("change", LEFT_ALONE + REFUSED)
def test_recording_the_series_takes_exactly_its_points_files(change):
    """Recording takes exactly the points' artifacts' files, and the record
    check later compares exactly those. Both refuse any other file under
    results/series, at any depth, except the three combined files, which
    they leave alone: the rebuild test covers those."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        root = tmp / "repo"
        downloaded = lay_out_artifacts(tmp / "artifacts", root)
        recorded = provenance.match_artifacts("series", downloaded, root)
        assert len(recorded) == 2 * len(VERSIONS)
        assert f"results/series/{VERSIONS[0]}/environment.json" in recorded
        assert not set(provenance.KINDS["series"]["outside"]) & set(recorded)
        have = provenance.committed("series", root)
        assert set(have) == set(recorded)
        assert have[f"results/series/{VERSIONS[0]}/panel-2024.json"] == f"series-{VERSIONS[0]}"
        (root / provenance.KINDS["series"]["record"]).write_text(json.dumps({"files": recorded}))
        assert provenance.files_differ_from_record("series", root) == []
        series_folder = root / "results" / "series"
        if change == "edit a combined file":
            (series_folder / "series.md").write_text("changed")
        elif change == "remove a combined file":
            (series_folder / "series.csv").unlink()
        elif change == "stray top-level file":
            (series_folder / "notes.txt").write_text("")
            assert provenance.committed("series", root)["results/series/notes.txt"] is None
        elif change == "stray nested file":
            (series_folder / VERSIONS[3] / "sub").mkdir()
            (series_folder / VERSIONS[3] / "sub" / "x.json").write_text("{}")
        elif change == "folder for no point":
            (series_folder / "9.9.9").mkdir()
            (series_folder / "9.9.9" / "panel-2024.json").write_text("{}")
        elif change == "folder for the combined artifact":
            (series_folder / "results-series").mkdir()
            (series_folder / "results-series" / "series.md").write_text("combined")
        elif change == "edit":
            (series_folder / VERSIONS[2] / "panel-2024.json").write_text("changed")
        elif change == "remove":
            (series_folder / VERSIONS[-1] / "environment.json").unlink()
        elif change == "linked point folder":
            real = tmp / "elsewhere"
            (series_folder / VERSIONS[0]).rename(real)
            (series_folder / VERSIONS[0]).symlink_to(real)
        if change in REFUSED:
            with pytest.raises(ValueError):
                provenance.match_artifacts("series", downloaded, root)
            assert provenance.files_differ_from_record("series", root), change
        else:
            assert provenance.match_artifacts("series", downloaded, root) == recorded
            assert provenance.files_differ_from_record("series", root) == []


RECORD_RECIPE = [
    "rm -rf out/series-run",
    "gh run download <run id> -R PolicyEngine/us-model-version-drift -D out/series-run",
    "rm -rf results/series && mkdir -p results/series",
    'for dir in out/series-run/series-*; do cp -R "$dir" "results/series/${dir#out/series-run/series-}"; done',
    "python scripts/provenance.py record series --run <run id>",
    "python scripts/series_combine.py results/series --out results/series",
]


def readme_block(after: str) -> list[str]:
    """The lines of the first bash block after ``after`` in the README."""
    text = (ROOT / "README.md").read_text()
    start = text.index("```bash\n", text.index(after)) + len("```bash\n")
    return text[start : text.index("```", start)].splitlines()


def download_made_up_run(folder: Path, run: int) -> dict[str, Path]:
    """Every artifact a series run uploads, as ``gh run download`` lays them
    out, one folder each: each point's files, with made-up values that differ
    from run to run, and the combined artifact, with made-up contents. Returns
    the points' artifacts, the ones recording downloads."""
    downloaded = {}
    for point in POINTS:
        artifact = f"series-{point['version']}"
        downloaded[artifact] = folder / artifact
        write_point(downloaded[artifact], point, lambda index, period, metric: made_up_value(index, period, metric) + run, run=run)
    (folder / "results-series").mkdir()
    for name in series_combine.FILES:
        (folder / "results-series" / name).write_text(f"run {run}: results-series/{name}\n")
    return downloaded


def test_the_readme_record_recipe_replaces_the_series_each_time(tmp_path):
    """The README's recording commands, run in a scratch folder twice: once
    with no results/series and once over a recorded one. The download and
    the record steps are stood in for, the combiner in this tree runs as the
    last line says, and the shell runs the rest as written. Each time,
    results/series must hold exactly the run's points' files, with no
    artifact folder nested inside a point's folder, and beside them the
    combined files the combiner writes from those files, not the copies in
    the run's results-series artifact."""
    assert readme_block("To record a run") == RECORD_RECIPE
    assert "out/" in (ROOT / ".gitignore").read_text().splitlines(), "the downloads stay out of git"
    root = tmp_path / "repo"
    root.mkdir()
    series_folder = root / "results" / "series"
    for run in (1, 2):
        downloaded = recorded = None
        for line in RECORD_RECIPE:
            if line.startswith("gh run download "):
                downloaded = download_made_up_run(root / "out" / "series-run", run)
            elif line.startswith("python scripts/provenance.py record series "):
                recorded = provenance.match_artifacts("series", downloaded, root)
            elif line == "python scripts/series_combine.py results/series --out results/series":
                done = run_combiner(series_folder, series_folder)
                assert done.returncode == 0, done.stderr
            else:
                subprocess.run(["bash", "-c", line], cwd=root, check=True)
        assert len(recorded) == 4 * len(VERSIONS), run
        assert provenance.match_artifacts("series", downloaded, root) == recorded, "the combined files sit outside the record"
        folders = {p.relative_to(root).as_posix() for p in series_folder.rglob("*") if p.is_dir()}
        assert folders == {f"results/series/{v}" for v in VERSIONS}, run
        on_disk = {p.relative_to(root).as_posix() for p in series_folder.rglob("*") if p.is_file()}
        assert on_disk == set(recorded) | set(provenance.KINDS["series"]["outside"]), run
        assert combined_files_differ(root, recorded, tmp_path / f"rebuilt-{run}") == [], run
        for name in series_combine.FILES:
            assert not (series_folder / name).read_text().startswith("run "), "not the run's results-series copy"
        first = json.loads((series_folder / "series.json").read_text())["rows"][0]["values"][0]["value"]
        assert first == made_up_value(1, measure.PERIODS[0], 0) + run, "this run's values"
        # A file left in a point's folder by hand goes with the next replacement.
        (series_folder / VERSIONS[0] / "notes.txt").write_text("")


def test_no_artifact_folder_sits_inside_another():
    """In every kind the artifacts' folders sit apart, so a committed file
    belongs to one artifact at most. Only the series names a folder that
    holds its artifacts' folders, so the measure and score files are listed
    as they always were."""
    for kind, spec in provenance.KINDS.items():
        folders = [folder for folder, _ in spec["artifacts"].values()]
        assert not any(a != b and Path(a).is_relative_to(b) for a in folders for b in folders), kind
    assert [kind for kind, spec in provenance.KINDS.items() if "folder" in spec] == ["series"]
    kind = provenance.KINDS["series"]
    for folder, _ in kind["artifacts"].values():
        assert Path(folder).parent.as_posix() == kind["folder"]
    for name in kind["outside"]:
        assert Path(name).parent.as_posix() == kind["folder"]


def combined_files_differ(root: Path, files, scratch: Path) -> list[str]:
    """How the combined files under ``root`` differ from what the combiner in
    this tree writes from the named point files alone, copied to ``scratch``."""
    points = scratch / "points"
    for name in files:
        target = points / Path(name).relative_to("results/series")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, target)
    done = run_combiner(points, scratch / "out")
    if done.returncode != 0:
        return [f"the combiner refuses the recorded points: {done.stderr.strip()}"]
    found = []
    for name in provenance.KINDS["series"]["outside"]:
        path = root / name
        if path.is_symlink():
            found.append(f"a symbolic link, not a file: {name}")
        elif not path.is_file():
            found.append(f"missing: {name}")
        elif path.read_bytes() != (scratch / "out" / path.name).read_bytes():
            found.append(f"differs from the rebuilt file: {name}")
    return found


@pytest.mark.parametrize("change", ("none", "edited", "missing", "linked", "a point's value moved", "another combiner wording"))
def test_the_rebuild_check_catches_combined_files_that_do_not_match(tmp_path, change):
    """The check the recorded series must pass, on made-up points: the
    combined files must be regular files, equal byte for byte to what the
    combiner in this tree writes from the recorded points' files."""
    root = tmp_path / "repo"
    series_folder = root / "results" / "series"
    lay_out_points(series_folder)
    files = sorted(provenance.committed("series", root))
    assert len(files) == 4 * len(VERSIONS)
    assert run_combiner(series_folder, series_folder).returncode == 0
    assert sorted(provenance.committed("series", root)) == files, "the combined files sit outside the record"
    if change == "edited":
        (series_folder / "series.csv").write_text((series_folder / "series.csv").read_text() + "\n")
    elif change == "missing":
        (series_folder / "series.json").unlink()
    elif change == "linked":
        real = tmp_path / "series.md"
        real.write_bytes((series_folder / "series.md").read_bytes())
        (series_folder / "series.md").unlink()
        (series_folder / "series.md").symlink_to(real)
    elif change == "a point's value moved":
        path = series_folder / VERSIONS[-1] / "panel-2026.json"
        payload = json.loads(path.read_text())
        payload["rows"][0]["value"] += 1.0
        path.write_text(json.dumps(payload))
    elif change == "another combiner wording":
        # The committed series.md came from a combiner whose wording differs
        # from this tree's by one character.
        text = (series_folder / "series.md").read_text()
        (series_folder / "series.md").write_text(text.replace(" ", "  ", 1))
    found = combined_files_differ(root, files, tmp_path / "scratch")
    assert (found == []) == (change == "none"), found


def test_the_workflow_measures_each_point_as_measure_does():
    for line in (
        "  workflow_dispatch:",
        "  pull_request:",
        "  group: series-${{ github.ref }}",
        "  cancel-in-progress: true",
        "        shell: bash\n        run: python3 scripts/provenance.py check series | tee -a \"$GITHUB_OUTPUT\"",
        "        run: python3 scripts/series_points.py matrix | tee -a \"$GITHUB_OUTPUT\"",
        "      fail-fast: false",
        "        version: ${{ fromJSON(needs.stale.outputs.versions) }}",
        "    if: github.event_name == 'workflow_dispatch' || needs.stale.outputs.stale == 'true'",
        "        run: diff \"$POINT.lock.txt\" \"$OUT/freeze.txt\"",
        "        run: .venv/bin/python scripts/series_points.py stamp --version ${{ matrix.version }} --out \"$OUT\"",
        "          /usr/bin/time -v .venv/bin/python scripts/measure.py --label ${{ matrix.version }} --out \"$OUT\" --part panel --period 2024 || status=$?",
        "          /usr/bin/time -v .venv/bin/python scripts/measure.py --label ${{ matrix.version }} --out \"$OUT\" --part panel --period 2026 || status=$?",
        "          name: series-${{ matrix.version }}",
        "          pattern: series-*",
        "        run: python3 scripts/series_combine.py points --out out/series >> \"$GITHUB_STEP_SUMMARY\"",
        "          name: results-series",
    ):
        assert line in WORKFLOW, line
    assert [p for p in measure.PERIODS] == [2024, 2026]
    # The point job allows more time than the Measure job: a point whose
    # engine predates policyengine-core 3.32.12 runs partly in swap, which
    # the job adds before the panel.
    assert "    timeout-minutes: 150\n" in MEASURE_WORKFLOW and "    timeout-minutes: 330\n" in WORKFLOW
    assert WORKFLOW.index("sudo swapon /mnt/series.swap") < WORKFLOW.index("--part panel --period 2024")
    # Each panel process runs in its own cgroup, capped below the runner's
    # 16 GB so the runner keeps memory for itself, and each panel step stops
    # well inside the job's limit.
    assert WORKFLOW.index("grep -qw memory /sys/fs/cgroup/cgroup.subtree_control") < WORKFLOW.index("--period 2024")
    assert WORKFLOW.count("        timeout-minutes: 160\n") == 2 and 2 * 160 < 330
    for year in measure.PERIODS:
        step = WORKFLOW[WORKFLOW.index(f"      - name: Panel, {year}\n"):]
        step = step[: step.index("exit \"$status\"")]
        cgroup = f"/sys/fs/cgroup/series-panel-{year}"
        assert f"cg={cgroup}\n" in step
        assert step.index('echo 14G | sudo tee "$cg/memory.max"') < step.index('echo $$ | sudo tee "$cg/cgroup.procs"')
        assert step.index('echo $$ | sudo tee "$cg/cgroup.procs"') < step.index("sampler=$!") < step.index("scripts/measure.py")
        assert step.index("scripts/measure.py") < step.index('kill "$sampler"') < step.index('cat "$cg/memory.events"')
    assert 'version: "0.13.4"' in WORKFLOW and 'version: "0.13.4"' in MEASURE_WORKFLOW


def test_the_stamp_records_the_run_and_the_series_code(tmp_path, monkeypatch):
    """The stamp, with the release and the dataset download stood in for:
    it names the run, carries the series code's hashes and refuses to replace
    a file or to stamp an environment that holds another engine."""
    point = POINTS[4]
    dataset = tmp_path / "populace_us_2024.h5"
    dataset.write_bytes(b"made up")
    monkeypatch.setattr(measure, "package_versions", lambda: {**point["engine"], "numpy": "2.5.5"})
    monkeypatch.setattr(measure, "fetch_dataset", lambda: dataset)
    monkeypatch.setattr(measure, "require_measured_default", lambda: {"name": point["default_dataset"], "sha256": measure.DATASET_SHA256})
    monkeypatch.setenv("GITHUB_REPOSITORY", provenance.REPOSITORY)
    monkeypatch.setenv("GITHUB_RUN_ID", "12345")
    written = series_points.stamp(point["version"], tmp_path / "out")
    assert json.loads((tmp_path / "out" / "environment.json").read_text()) == written
    assert written["label"] == point["version"] and written["series_point"] == point["index"]
    assert written["code_sha256"] == provenance.code_hashes("series")
    assert stamped_by_one_run([written], provenance.REPOSITORY, 12345) == provenance.code_hashes("series")
    assert written["dataset"]["sha256"] == written["release_default_dataset_sha256"] == measure.DATASET_SHA256
    with pytest.raises(FileExistsError):
        series_points.stamp(point["version"], tmp_path / "out")
    monkeypatch.setattr(measure, "package_versions", lambda: dict(POINTS[5]["engine"]))
    with pytest.raises(SystemExit):
        series_points.stamp(point["version"], tmp_path / "other")


WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def test_the_readme_describes_these_points():
    readme = (ROOT / "README.md").read_text()
    first, last = POINTS[0], POINTS[-1]
    spm = [
        (a, b)
        for a, b in zip(POINTS, POINTS[1:])
        if a["engine"]["spm-calculator"] != b["engine"]["spm-calculator"]
    ]
    assert len(spm) == 1
    (before, after), = spm
    assert not any(point["forced"] for point in POINTS)
    deviating = [point for point in POINTS if "engine_rule_deviation" in point]
    assert deviating == POINTS[: len(deviating)] and len(deviating) == 3
    deviations = [point["engine_rule_deviation"] for point in deviating]
    (run,), (killed_in,), (last_row,), (core,), (published,) = (
        {d["run"] for d in deviations},
        {d["killed_in"] for d in deviations},
        {d["last_row"] for d in deviations},
        {point["engine"]["policyengine-core"] for point in deviating},
        {d["runs_upload_time"][:10] for d in deviations},
    )
    (rows,), = {len(d["rows_under_rule"]) for d in deviations},
    (memory,), (swap,) = {d["memory_peak_mib"] for d in deviations}, {d["swap_peak_mib"] for d in deviations}
    value_changes = {}
    for point in deviating:
        for version in point["engine_rule_deviation"]["value_changes_between"]:
            value_changes.setdefault(version, []).append(point["version"])
    (changed_at, changed_for), = value_changes.items()
    later = POINTS[len(deviating) :]
    assert all(a["engine"]["policyengine-core"] != b["engine"]["policyengine-core"] for a, b in zip(later, later[1:]))
    assert all(
        a["engine"]["policyengine-core"] == b["engine"]["policyengine-core"]
        and a["engine"]["spm-calculator"] == b["engine"]["spm-calculator"]
        for a, b in zip(deviating, deviating[1:])
    )
    pinned = pins(ROOT / "envs" / "pinned.txt")
    for figure in (
        f"under {len(POINTS)} policyengine-us releases, from {first['version']} (uploaded {first['upload_time'][:10]}) "
        f"to {last['version']} (uploaded {last['upload_time'][:10]})",
        f"The rule picks the other {WORDS[len(POINTS) - 2]}: the highest release uploaded before 00:00 UTC on each "
        f"Monday from {series_points.FIRST_MONDAY} to {series_points.LAST_MONDAY}.",
        "The rule never picks the backport 2.2.2, the pinned side above.",
        "Every other package keeps its pinned version unless the engine excludes it, and no point's engine excludes one.",
        f"- The first {WORDS[len(deviating)]} points depart from that rule. Under their rule cores, policyengine-core "
        + ", ".join(d["rule"] for d in deviations[:-1])
        + f" and {deviations[-1]['rule']}, the panel ran out of memory on GitHub-hosted runners.",
        f"In Series run [{run}](https://github.com/PolicyEngine/us-model-version-drift/actions/runs/{run}), each "
        f"point's 2024 panel process filled its {memory // 1024} GiB memory cap and all {(swap + 1) // 1024} GiB of "
        f"swap in `{killed_in}`, the row after `{last_row}`, and the kernel killed it.",
        f"So these points run policyengine-core {core}, which PyPI published on {published}, after all "
        f"{WORDS[len(deviating)]} releases.",
        f"Core {changed_at} uprates an input variable from the latest known earlier period, which "
        + " and ".join(changed_for)
        + " would not otherwise get.",
        f"with the {rows} rows of 2024 each rule core finished before the kill.",
        f"Core's changelog says that before {core}, `Simulation.get_branch` copied every cached array into each branch",
        f"changelog](https://github.com/PolicyEngine/policyengine-core/blob/master/CHANGELOG.md#{core.replace('.', '')}---{published})",
        f"a case where {core} can change results: an in-place write to a cached array after branching.",
        "The comparison with the rule cores covers those rows only.",
        "The `Series` workflow measures the " + " and ".join(str(period) for period in measure.PERIODS) + " panel on the same dataset bytes",
        f"and {last['version']}, " + last["why"].replace("(envs/head.txt)", "(`envs/head.txt`)") + ". The rule picks",
        f"- The steps among the first {WORDS[len(deviating)]} points change policyengine-us alone. Each later step "
        "mixes changes in policyengine-us, in policyengine-core and,",
        f"at the step from {before['version']} to {after['version']}, in spm-calculator "
        f"({before['engine']['spm-calculator']} to {after['engine']['spm-calculator']})",
        "`scripts/series_wheels.py` reads each release's wheel by HTTP range requests",
        f"the change from the previous release and the change from {first['version']}. It sets no tolerance",
        f"names the first and last points: {first['version']}, the release the default dataset shipped with, and "
        f"{last['version']}, ",
        f"The {last['version']} lock equals `envs/head.lock.txt`.",
        f"Another test requires the {last['version']} point's panel rows to equal the head environment's exactly.",
        "Every point's job runs again after any change to the code the points run or read: "
        + ", ".join(f"`{path}`" for path in (*series_points.SERIES_CODE[:5], series_points.POINTS))
        + " or a point's requirements or lock in `envs/series`.",
        "An edit to the combiner, `scripts/series_combine.py`, reruns no point: the record holds the points' files only.",
        f"A run takes {len(POINTS)} jobs, each of which downloads the 830 MB dataset",
        "In the recorded Measure run, the head environment's two panel years took "
        + " and ".join(
            f"{json.loads((ROOT / 'results' / 'head' / f'panel-{period}.json').read_text())['seconds']:.0f}"
            for period in measure.PERIODS
        )
        + " seconds (`results/head`).",
        f"The change from {first['version']} starts at policyengine-core {first['engine']['policyengine-core']} and "
        f"spm-calculator {first['engine']['spm-calculator']}.",
        f"whose pinned side runs {pinned['policyengine-us']} with policyengine-core {pinned['policyengine-core']} "
        f"and spm-calculator {pinned['spm-calculator']}.",
    ):
        assert figure in readme, figure


def test_each_deviating_point_repeats_the_rows_its_rule_core_finished():
    """Each point that runs core 3.32.12 instead of its rule's core gives, in
    every digit, the 2024 rows its rule core finished before the kill in the
    run points.json names. The README says so."""
    require_recorded()
    deviating = [point for point in POINTS if "engine_rule_deviation" in point]
    for point in deviating:
        rows = {row["id"]: row["value"] for row in point_rows(RESULTS / point["version"]) if row["period"] == 2024}
        finished = point["engine_rule_deviation"]["rows_under_rule"]
        assert finished and all(rows[row["id"]] == row["value"] for row in finished), point["version"]
    (count,) = {len(point["engine_rule_deviation"]["rows_under_rule"]) for point in deviating}
    (core,) = {point["engine"]["policyengine-core"] for point in deviating}
    readme = " ".join((ROOT / "README.md").read_text().split())
    assert (
        f"On core {core}, each of the {WORDS[len(deviating)]} points repeats those {count} rows in every digit." in readme
    )


def test_the_readme_quotes_the_recorded_series():
    """Every figure in the README's account of the recorded series comes from
    results/series/series.json."""
    record = require_recorded()
    series = json.loads((RESULTS / "series.json").read_text())
    readme = " ".join((ROOT / "README.md").read_text().split())
    rows = {(row["period"], row["id"]): row for row in series["rows"]}
    versions = [point["version"] for point in series["points"]]

    def pct(x: float) -> str:
        return f"{abs(x) * 100:.1f}%"

    def moves(row):
        return [(step["from"], step["to"], step["difference"], step["relative_difference"]) for step in row["steps"] if step["difference"] != 0]

    assert (
        f"Recorded on {record['started'][:10]}: [Series run {record['workflow_run']}]({record['url']}), all "
        f"{len(versions)} points, combined in [`results/series/series.md`](results/series/series.md)." in readme
    )
    # Medicare's net value: one large rise and one fall in each year, at the same two steps.
    medicare = {period: rows[(period, "medicare_cost_total")] for period in (2024, 2026)}
    big = {period: max(moves(row), key=lambda m: abs(m[3])) for period, row in medicare.items()}
    assert big[2024][:2] == big[2026][:2] and big[2024][3] > 0 and big[2026][3] > 0
    fall = {period: [m for m in moves(row) if m[2] < 0 and abs(m[3]) > 0.01] for period, row in medicare.items()}
    assert [m[:2] for m in fall[2024]] == [m[:2] for m in fall[2026]] and len(fall[2024]) == 1
    (fall24,), (fall26,) = fall[2024], fall[2026]
    assert all(abs(m[3]) < 0.001 for period in (2024, 2026) for m in moves(medicare[period]) if m[:2] not in (big[period][:2], fall24[:2]))
    irmaa = rows[(2024, "medicare_part_d_irmaa_total")]
    first_positive = next(v["version"] for v in irmaa["values"] if v["value"] > 0)
    assert irmaa["values"][0]["value"] == 0 and first_positive == big[2024][1]
    assert (
        f"Medicare's net value (`medicare_cost_total`) rises {pct(big[2024][3])} in 2024 and {pct(big[2026][3])} in 2026 "
        f"at the step from {big[2024][0]} to {big[2024][1]}, the step at which the 2024 Part D surcharge "
        f"(`medicare_part_d_irmaa_total`) goes from $0 to {series_combine.amount(irmaa['values'][versions.index(first_positive)]['value'], 'usd')}. "
        f"It falls {pct(fall24[3])} in 2024 and {pct(fall26[3])} in 2026 at the step from {fall24[0]} to {fall24[1]}." in readme
    )
    # Medicaid spending: one step in each year, the same one.
    medicaid = [moves(rows[(period, "medicaid_total")]) for period in (2024, 2026)]
    rise = [max(m, key=lambda move: abs(move[3])) for m in medicaid]
    assert rise[0][:2] == rise[1][:2] and pct(rise[0][3]) == pct(rise[1][3]) and rise[0][3] > 0
    rest = [move for m, r in zip(medicaid, rise) for move in m if move is not r]
    assert max(abs(move[3]) for move in rest) < 2e-8 and max(abs(move[2]) for move in rest) < 15_000
    assert (
        f"Medicaid spending (`medicaid_total`) rises {pct(rise[0][3])} in both years at the step from "
        f"{rise[0][0]} to {rise[0][1]}. Every other step moves it by less than 2 parts in 10⁸ (under $15,000)." in readme
    )
    # Every other row, from the first point to the last.
    named = {(2024, "medicare_cost_total"), (2026, "medicare_cost_total"), (2024, "medicare_part_d_irmaa_total"), (2024, "medicaid_total"), (2026, "medicaid_total")}
    others = [(abs(row["cumulative"][-1]["relative_difference"]), key) for key, row in rows.items() if key not in named]
    largest, (period, metric) = max(others)
    bound = math.ceil(largest * 1000) / 10
    assert (
        f"From {versions[0]} to {versions[-1]}, every other row moves by at most {bound:.1f}% (`{metric}` in {period})."
        in readme
    )
    unchanged = [key for key, row in rows.items() if len({v["value"] for v in row["values"]}) == 1]
    assert unchanged == [(2024, "social_security_total")]
    assert "Only 2024 Social Security spending (`social_security_total`) holds the same value at every point." in readme


# Names the README's series section quotes that live outside this
# repository, with where they live.
OUTSIDE_NAMES = {
    "Simulation.get_branch": "policyengine-core's Simulation class",
    "system.py": "each policyengine-us wheel's system module",
}


def test_every_name_the_series_section_quotes_exists():
    """Each backticked name in the README's "Weekly series" section, outside
    its code blocks, names something real: a file or folder in the tree, a
    folder git ignores, a recorded combined file, a panel row, the workflow
    or one of its artifacts."""
    text = (ROOT / "README.md").read_text()
    section = text[text.index("## Weekly series") : text.index("## Run one environment yourself")]
    code = "\n".join(re.findall(r"```.*?```", section, flags=re.S))
    section = re.sub(r"```.*?```", "", section, flags=re.S)
    workflow = (ROOT / ".github" / "workflows" / "series.yml").read_text()
    ignored = (ROOT / ".gitignore").read_text().splitlines()
    rows = {metric for metric, *_ in measure.PANEL}
    names = sorted(set(re.findall(r"`([^`\n]+)`", section)))
    assert names
    for name in names:
        if name in OUTSIDE_NAMES:
            continue
        if name == "Series":
            assert workflow.startswith("name: Series\n")
        elif name == "results-series":
            assert "name: results-series" in workflow
        elif name == "series-<version>":
            assert "name: series-${{ matrix.version }}" in workflow
        elif name == "out/":
            assert "out/" in ignored
        elif name.startswith("out/"):
            assert "out/" in ignored and name in code, name
        elif "<version>" in name:
            for version in VERSIONS:
                assert (ROOT / name.replace("<version>", version)).is_dir(), name
        elif name in rows:
            continue
        elif "/" in name:
            assert (ROOT / name).exists(), name
        elif name in series_combine.FILES:
            assert (RESULTS / name).is_file(), name
        else:
            assert (ROOT / "scripts" / name).is_file(), name


def test_the_matrix_lists_the_points():
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "series_points.py"), "matrix"], capture_output=True, text=True, check=True)
    assert done.stdout == "versions=" + json.dumps(VERSIONS, separators=(",", ":")) + "\n"


# The recorded series. These fail until a Series run is recorded.


def load(*parts: str) -> dict:
    return json.loads(RESULTS.joinpath(*parts).read_text())


def require_recorded() -> dict:
    assert (RESULTS / "provenance.json").is_file(), "no recorded series: run Series and record it"
    return load("provenance.json")


def point_rows(folder: Path) -> list[dict]:
    return [row for path in sorted(folder.glob("panel-*.json")) for row in json.loads(path.read_text())["rows"]]


def test_the_series_comes_from_this_code():
    record = require_recorded()
    assert not provenance.is_stale("series"), "series code changed since the recorded series: run Series again"
    assert record["workflow"] == "Series"
    assert record["artifacts"] == list(provenance.KINDS["series"]["artifacts"])
    assert record["started"] < record["completed"]


def test_every_point_names_the_recorded_run_and_code():
    record = require_recorded()
    stamps = provenance.stamps("series")
    assert len(stamps) == len(VERSIONS)
    assert stamped_by_one_run(stamps, provenance.REPOSITORY, record["workflow_run"]) == record["code_sha256"]
    assert record["code_sha256"] == provenance.code_hashes("series")
    assert record["checked_out"] == sorted({stamp["run"]["github_sha"] for stamp in stamps})
    for stamp, version in zip(stamps, VERSIONS):
        assert stamp["run"]["github_event_name"] == record["event"]
        assert stamp["label"] == version


def test_every_series_file_is_the_recorded_runs_artifact():
    record = require_recorded()
    assert provenance.files_differ_from_record("series") == []
    assert set(record["files"]) == set(provenance.committed("series"))
    on_disk = {p.relative_to(ROOT).as_posix() for p in RESULTS.rglob("*") if not p.is_dir()}
    kind = provenance.KINDS["series"]
    assert on_disk == set(record["files"]) | {kind["record"]} | set(kind["outside"])
    for version in VERSIONS:
        assert f"results/series/{version}/environment.json" in record["files"]


def test_each_point_installed_its_lock():
    require_recorded()
    for point in POINTS:
        version = point["version"]
        lock = ROOT / series_points.SERIES / f"{version}.lock.txt"
        assert (RESULTS / version / "freeze.txt").read_bytes() == lock.read_bytes(), version
        locked = pins(lock)
        for name, installed in load(version, "environment.json")["packages"].items():
            assert locked[name] == installed, (version, name)
        for name in series_points.ENGINE:
            assert locked[name] == point["engine"][name]


def test_each_point_read_the_measured_dataset():
    require_recorded()
    for version in VERSIONS:
        environment = load(version, "environment.json")
        assert environment["dataset"]["sha256"] == measure.DATASET_SHA256, version
        assert environment["release_default_dataset_sha256"] == measure.DATASET_SHA256, version


def test_each_point_measured_exactly_the_panel():
    require_recorded()
    expected = {
        (period, metric_id): (variable, kind, unit)
        for period in measure.PERIODS
        for metric_id, variable, kind, unit in measure.PANEL
    }
    for version in VERSIONS:
        rows = point_rows(RESULTS / version)
        measured = {(row["period"], row["id"]): (row["variable"], row["kind"], row["unit"]) for row in rows}
        assert len(rows) == len(measured), f"{version}: a row appears twice"
        assert measured == expected, version
        for row in rows:
            assert row["error"] is None and isinstance(row["value"], float) and math.isfinite(row["value"]), (version, row)


def test_the_combined_files_regenerate_byte_for_byte_from_the_recorded_points(tmp_path):
    """The combined files sit outside the record. In its place, the combiner
    in this tree must write them, byte for byte, from the recorded points'
    files alone. After an edit to the combiner, this fails until someone
    rebuilds and commits them; no point needs measuring again."""
    record = require_recorded()
    assert combined_files_differ(ROOT, record["files"], tmp_path) == []


def test_the_head_point_equals_the_head_measurement():
    """The series' 2.154.0 point and the Measure run's head environment ran
    the same release, engine and dataset in separate runs. Every panel row
    must agree exactly, as the earlier Measure runs agree with each other."""
    require_recorded()
    head = json.loads((ROOT / "results" / "head" / "environment.json").read_text())
    point = load(series_points.LAST_POINT, "environment.json")
    for name in series_points.ENGINE:
        assert head["packages"][name] == point["packages"][name], f"results/head holds {name} {head['packages'][name]}"
    assert head["dataset"]["sha256"] == point["dataset"]["sha256"]
    fields = ("period", "id", "variable", "kind", "unit", "value")
    ours = sorted(tuple(row[f] for f in fields) for row in point_rows(RESULTS / series_points.LAST_POINT))
    theirs = sorted(tuple(row[f] for f in fields) for row in point_rows(ROOT / "results" / "head"))
    assert ours == theirs
