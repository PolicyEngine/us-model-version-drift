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
- The series kind of provenance covers its code, and its results are the
  recorded run's artifacts. Until a series run is recorded, the result tests
  at the end of this file fail, as the repository's other result tests do.
"""

import io
import json
import math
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
import series  # noqa: E402
import series_wheels  # noqa: E402
from rules import stamped_by_one_run  # noqa: E402

RESULTS = ROOT / "results" / "series"
POINTS = series.points()
VERSIONS = [point["version"] for point in POINTS]
UPLOADS = series.load_json(series.UPLOADS)["releases"]
PINNED = (ROOT / series.PINNED_LOCK).read_text()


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
        assert series.utc(entry["upload_time"]) >= datetime(2026, 9, 1, tzinfo=timezone.utc)
        series.version_key(entry["version"])
    versions = [entry["version"] for entry in UPLOADS]
    assert len(set(versions)) == len(versions)
    assert {"2.2.1", "2.2.2", series.LAST_POINT} <= set(versions)


def test_the_monday_points_recompute_from_the_snapshot():
    days = series.mondays()
    assert days[0] == "2026-09-21" and days[-1] == "2026-11-23" and len(days) == 10
    assert all(date.fromisoformat(day).weekday() == 0 for day in days)
    chosen = series.monday_points(UPLOADS, days)
    recorded = [point for point in POINTS if point["rule"] == "monday"]
    assert [(p["monday"], p["version"], p["upload_time"]) for p in recorded] == [
        (c["monday"], c["version"], c["upload_time"]) for c in chosen
    ]
    assert POINTS[1:-1] == recorded


def test_the_first_and_last_points_are_named_in_the_code():
    assert len(POINTS) == 12
    assert [point["index"] for point in POINTS] == list(range(1, 13))
    first, last = POINTS[0], POINTS[-1]
    assert (first["version"], first["rule"], first["monday"]) == (series.FIRST_POINT, "first", None)
    assert (last["version"], last["rule"], last["monday"]) == (series.LAST_POINT, "head", None)
    head = pins(ROOT / "envs" / "head.txt")
    assert head["policyengine-us"] == series.LAST_POINT
    assert head["policyengine-core"] == last["engine"]["policyengine-core"]
    uploaded = {entry["version"]: entry["upload_time"] for entry in UPLOADS}
    for before, after in zip(POINTS, POINTS[1:]):
        assert key(before["version"]) < key(after["version"])
        assert series.utc(before["upload_time"]) < series.utc(after["upload_time"])
    for point in POINTS:
        assert point["upload_time"] == uploaded[point["version"]]
        cutoff = series.utc(point["upload_time"]).replace(microsecond=0) + timedelta(minutes=10)
        assert series.utc(point["engine_cutoff"]) == cutoff, point["version"]


def test_the_backport_is_not_a_point():
    """2.2.2, on release/2.2.x, was uploaded after higher releases had been."""
    uploaded = {entry["version"]: series.utc(entry["upload_time"]) for entry in UPLOADS}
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
        before = [u for u in uploads if series.utc(u["upload_time"]) < midnight]
        expected.append(max(before, key=lambda u: key(u["version"])) if before else None)
    if any(entry is None or entry["yanked"] for entry in expected):
        with pytest.raises(ValueError):
            series.monday_points(uploads, days)
        return
    chosen = series.monday_points(uploads, days)
    assert [c["version"] for c in chosen] == [entry["version"] for entry in expected]
    yanked = {u["version"] for u in uploads if u["yanked"]}
    for day, point in zip(days, chosen):
        assert point["version"] not in backports and point["version"] not in yanked
        assert series.utc(point["upload_time"]) < datetime.combine(date.fromisoformat(day), datetime.min.time(), timezone.utc)


def test_a_version_that_appears_twice_is_refused():
    entry = {"version": "2.0.0", "upload_time": "2026-09-01T00:00:00Z", "yanked": False}
    with pytest.raises(ValueError):
        series.monday_points([entry, dict(entry)], ["2026-09-07"])
    yanked = {"version": "2.1.0", "upload_time": "2026-09-02T00:00:00Z", "yanked": True}
    with pytest.raises(ValueError, match="yanked"):
        series.monday_points([entry, yanked], ["2026-09-07"])
    assert series.monday_points([entry, yanked], ["2026-09-02"])[0]["version"] == "2.0.0"
    with pytest.raises(ValueError):
        series.version_key("2.0.0rc1")


# The environments.


@pytest.mark.parametrize("version", VERSIONS)
def test_each_lock_is_the_pinned_lock_with_the_engine_substituted(version):
    point = series.point_named(version)
    lock = (ROOT / series.SERIES / f"{version}.lock.txt").read_text()
    assert lock == series.build_lock(PINNED, series.point_pins(point))
    pinned_lines, lines = series.lock_pins(PINNED), series.lock_pins(lock)
    assert [name for name, _ in lines] == [name for name, _ in pinned_lines], "the same packages in the same order"
    before, after = dict(pinned_lines), dict(lines)
    moved = {name for name in after if after[name] != before[name]}
    assert moved <= set(series.ENGINE) | set(point["forced"])
    assert set(point["forced"]) <= moved, "a forced package leaves its pinned version"
    for name in series.ENGINE:
        assert after[name] == point["engine"][name]
    requirements = (ROOT / series.SERIES / f"{version}.txt").read_text()
    assert requirements == series.requirements(point, len(POINTS))
    wanted = pins(ROOT / series.SERIES / f"{version}.txt")
    assert wanted == {**point["engine"], **{name: after[name] for name in wanted if name not in series.ENGINE}}


def test_the_head_point_lock_is_the_head_lock():
    lock = ROOT / series.SERIES / f"{series.LAST_POINT}.lock.txt"
    assert lock.read_bytes() == (ROOT / "envs" / "head.lock.txt").read_bytes()


def test_only_forced_packages_leave_their_pinned_versions():
    pinned = dict(series.lock_pins(PINNED))
    for point in POINTS:
        assert set(point["engine"]) == set(series.ENGINE)
        assert set(point["forced"]).isdisjoint(series.ENGINE)
        assert set(point["forced_because"]) == set(point["forced"])
        for name, version in point["forced"].items():
            assert name in pinned and version != pinned[name], (point["version"], name)


SERIES_FILES = sorted(
    [series.UPLOADS, series.POINTS] + [f"{series.SERIES}/{v}{suffix}" for v in VERSIONS for suffix in (".txt", ".lock.txt")]
)


def test_envs_series_holds_the_points_files_only():
    """The series code list takes envs/series's files from points.json, so
    this test is what keeps any other file out of the folder. It passes over
    Finder's .DS_Store, which .gitignore keeps out of the repository."""
    listed = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / series.SERIES).iterdir() if p.name != ".DS_Store")
    assert listed == SERIES_FILES
    assert ".DS_Store" in (ROOT / ".gitignore").read_text().splitlines()


def test_a_stray_file_in_envs_series_leaves_the_series_code_alone(tmp_path):
    folder = tmp_path / series.SERIES
    folder.mkdir(parents=True)
    (tmp_path / series.POINTS).write_bytes((ROOT / series.POINTS).read_bytes())
    (folder / ".DS_Store").write_bytes(b"\0")
    (folder / "notes.txt").write_text("")
    assert series.series_code(tmp_path) == series.SERIES_CODE


def test_the_lock_builder_refuses_what_the_pinned_lock_lacks():
    pinned = "a==1\nb==2\n"
    assert series.build_lock(pinned, {"b": "3"}) == "a==1\nb==3\n"
    with pytest.raises(ValueError, match="holds no c"):
        series.build_lock(pinned, {"c": "3"})
    for bad in ("a==1\na==2\n", "a>=1\n", "a==1\n\n", " a==1\n", "a===1\n"):
        with pytest.raises(ValueError):
            series.build_lock(bad, {})


names = st.text(string.ascii_lowercase + "-", min_size=1, max_size=8).filter(lambda s: s[0] != "-")
versions = st.text(string.digits + ".", min_size=1, max_size=6)


@given(st.dictionaries(names, versions, min_size=1, max_size=8), st.data())
def test_the_lock_builder_substitutes_line_for_line(locked, data):
    order = data.draw(st.permutations(sorted(locked)))
    pinned = "".join(f"{name}=={locked[name]}\n" for name in order)
    chosen = data.draw(st.dictionaries(st.sampled_from(order), versions))
    lines = series.lock_pins(series.build_lock(pinned, chosen))
    assert [name for name, _ in lines] == list(order)
    for name, version in lines:
        assert version == chosen.get(name, locked[name])


def test_points_json_records_that_every_point_certifies_the_measured_dataset():
    """These fields are what series_wheels.py read from PyPI; run it to check
    them again. Each point's job checks the same fact at run time."""
    document = series.load_json(series.POINTS)
    assert "system.py" in document["dataset_source"] and "range request" in document["dataset_source"]
    assert "scripts/series_wheels.py" in document["dataset_source"]
    for point in POINTS:
        assert point["default_dataset_sha256"] == measure.DATASET_SHA256, point["version"]
        assert point["default_dataset"].endswith("/populace_us_2024.h5@populace-us-2024-spm-20260909")


def test_points_json_records_a_class_for_every_panel_variable():
    """As read by series_wheels.py: a file in each wheel defines a class for
    every panel variable. measure.py checks at run time that the release's
    system registers each one."""
    document = series.load_json(series.POINTS)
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
    result = series.combine(points, measured, PINNED_FAKE)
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
    text = series.markdown(result)
    assert "| x_total | dollars | $0.00bn | $0.00bn | $0.00bn |" in text
    assert "| x_units | people | n/a | 0 |" in text, "a change from zero, then an exact zero"
    assert "| x_total | dollars | 0 | +50.00% |" in text


def test_the_combiner_labels_every_package_change():
    points = fake_points(4, forced={0: {"pytest": "8.0.0"}})
    measured = {point["version"]: fake_files(point, [(2024, "x_total", "usd", 1.0)]) for point in points}
    result = series.combine(points, measured, PINNED_FAKE)
    changes = [{c["package"]: (c["from"], c["to"]) for c in step["changes"]} for step in result["steps"]]
    assert changes == [
        {"policyengine-us": ("2.0.0", "2.1.0"), "policyengine-core": ("3.0.0", "3.1.0"), "pytest": ("8.0.0", "9.0.0")},
        {"policyengine-us": ("2.1.0", "2.2.0"), "spm-calculator": ("1.0.0", "1.1.0")},
        {"policyengine-us": ("2.2.0", "2.3.0"), "policyengine-core": ("3.1.0", "3.2.0")},
    ]
    assert result["steps"][1]["unchanged_engine"] == [{"package": "policyengine-core", "version": "3.1.0"}]
    text = series.markdown(result)
    assert "| 1 → 2 | 2.0.0 → 2.1.0 | 3.0.0 → 3.1.0 | 1.0.0, unchanged | pytest 8.0.0 → 9.0.0 |" in text
    assert "| 2 → 3 | 2.1.0 → 2.2.0 | 3.1.0, unchanged | 1.0.0 → 1.1.0 | none |" in text
    assert "at one step (2.1.0 → 2.2.0), spm-calculator" in text
    assert "2 of the 3 steps also change policyengine-core" in text
    assert "whose pinned side runs 2.9.9, with policyengine-core 3.9.9 and spm-calculator 1.9.9" in text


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
    result = series.combine(points, measured, PINNED_FAKE)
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
    series.combine(points, json.loads(json.dumps(measured)), PINNED_FAKE)
    spoil(case, points, measured)
    with pytest.raises(ValueError):
        series.combine(points, measured, PINNED_FAKE)


def lay_out_points(folder: Path, value=lambda index, period, metric: 1e9 * (index + period - 2000) + metric) -> None:
    """Files for every real point, as its job would write them, with made-up values."""
    for point in POINTS:
        out = folder / point["version"]
        out.mkdir(parents=True)
        lock = (ROOT / series.SERIES / f"{point['version']}.lock.txt").read_text()
        (out / "freeze.txt").write_text(lock)
        environment = {
            "label": point["version"],
            "series_point": point["index"],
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


def test_the_combiner_command_on_the_real_points(tmp_path):
    lay_out_points(tmp_path / "points")
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "series.py"), "combine", str(tmp_path / "points"), "--out", str(tmp_path / "out")],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["series.csv", "series.json", "series.md"]
    text = (tmp_path / "out" / "series.md").read_text()
    pinned = pins(ROOT / "envs" / "pinned.txt")
    first = POINTS[0]
    assert "Each step mixes changes in policyengine-us, policyengine-core, and, at one step (2.90.2 → 2.107.4), spm-calculator." in text
    assert (
        f"The change from point 1 starts at {first['version']}, with policyengine-core {first['engine']['policyengine-core']} "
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
    assert "| 3 → 4 | 2.15.11 → 2.24.4 | 3.32.8 → 3.32.16 | 1.0.0.post1, unchanged | pytest 8.4.2 → 9.2.0 |" in text
    result = json.loads((tmp_path / "out" / "series.json").read_text())
    for step, (before, after) in zip(result["steps"], zip(POINTS, POINTS[1:])):
        core = [c for c in step["changes"] if c["package"] == "policyengine-core"]
        assert core == [{"package": "policyengine-core", "from": before["engine"]["policyengine-core"], "to": after["engine"]["policyengine-core"]}]
    lines = (tmp_path / "out" / "series.csv").read_text().splitlines()
    assert len(lines) == 1 + len(POINTS) * len(measure.PANEL) * len(measure.PERIODS)
    for word in ("pass", "fail", "tolerance", "stable", "significant", "drift"):
        assert word not in text.lower(), word


def test_the_combiner_command_refuses_a_folder_for_no_point(tmp_path):
    lay_out_points(tmp_path / "points")
    (tmp_path / "points" / "9.9.9").mkdir()
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "series.py"), "combine", str(tmp_path / "points"), "--out", str(tmp_path / "out")],
        capture_output=True,
        text=True,
    )
    assert done.returncode != 0 and "9.9.9" in done.stderr


# Provenance and the workflow.


def test_the_series_kind_names_its_code_record_and_artifacts():
    kind = provenance.KINDS["series"]
    assert kind["code"] is series.SERIES_CODE
    assert kind["code"] == (
        "scripts/series.py",
        "scripts/measure.py",
        "scripts/rules.py",
        "envs/pinned.lock.txt",
        ".github/workflows/series.yml",
        *SERIES_FILES,
    )
    assert all((ROOT / path).is_file() for path in kind["code"])
    assert "scripts/series_wheels.py" not in kind["code"], "no point's run reads the wheel checker"
    assert kind["record"] == "results/series/provenance.json"
    assert kind["artifacts"] == {
        **{f"series-{v}": (f"results/series/{v}", "**/*") for v in VERSIONS},
        "results-series": ("results/series", "**/*"),
    }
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


def lay_out_artifacts(base: Path, root: Path) -> dict[str, Path]:
    """Each series artifact under base/<artifact>, and its committed copy under root."""
    downloaded = {}
    for artifact, (folder, _) in provenance.KINDS["series"]["artifacts"].items():
        downloaded[artifact] = base / artifact
        names = ("series.json", "series.md") if artifact == "results-series" else ("environment.json", "panel-2024.json")
        for name in names:
            for target in (downloaded[artifact] / name, root / folder / name):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(f"{artifact}/{name}")
    return downloaded


@pytest.mark.parametrize(
    "change",
    ("none", "stray top-level file", "stray nested file", "folder for no point", "edit", "remove", "linked point folder"),
)
def test_recording_the_series_takes_exactly_its_artifacts_files(change):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        root = tmp / "repo"
        downloaded = lay_out_artifacts(tmp / "artifacts", root)
        recorded = provenance.match_artifacts("series", downloaded, root)
        assert len(recorded) == 2 * len(VERSIONS) + 2
        assert recorded["results/series/series.json"] and f"results/series/{VERSIONS[0]}/environment.json" in recorded
        assert provenance.committed("series", root)["results/series/series.md"] == "results-series"
        assert provenance.committed("series", root)[f"results/series/{VERSIONS[0]}/panel-2024.json"] == f"series-{VERSIONS[0]}"
        series_folder = root / "results" / "series"
        if change == "none":
            return
        if change == "stray top-level file":
            (series_folder / "notes.txt").write_text("")
        elif change == "stray nested file":
            (series_folder / VERSIONS[3] / "sub").mkdir()
            (series_folder / VERSIONS[3] / "sub" / "x.json").write_text("{}")
        elif change == "folder for no point":
            (series_folder / "9.9.9").mkdir()
            (series_folder / "9.9.9" / "panel-2024.json").write_text("{}")
        elif change == "edit":
            (series_folder / "series.md").write_text("changed")
        elif change == "remove":
            (series_folder / VERSIONS[-1] / "environment.json").unlink()
        else:
            real = tmp / "elsewhere"
            (series_folder / VERSIONS[0]).rename(real)
            (series_folder / VERSIONS[0]).symlink_to(real)
        with pytest.raises(ValueError):
            provenance.match_artifacts("series", downloaded, root)


RECORD_RECIPE = [
    "rm -rf out/series-run",
    "gh run download <run id> -R PolicyEngine/us-model-version-drift -D out/series-run",
    "rm -rf results/series && mkdir -p results/series",
    'for dir in out/series-run/series-*; do cp -R "$dir" "results/series/${dir#out/series-run/series-}"; done',
    "cp out/series-run/results-series/* results/series/",
    "python scripts/provenance.py record series --run <run id>",
]


def readme_block(after: str) -> list[str]:
    """The lines of the first bash block after ``after`` in the README."""
    text = (ROOT / "README.md").read_text()
    start = text.index("```bash\n", text.index(after)) + len("```bash\n")
    return text[start : text.index("```", start)].splitlines()


def download_made_up_run(folder: Path, run: str) -> dict[str, Path]:
    """Every series artifact as ``gh run download`` lays them out, one folder
    each, with made-up contents that name the run."""
    downloaded = {}
    for artifact in provenance.KINDS["series"]["artifacts"]:
        downloaded[artifact] = folder / artifact
        downloaded[artifact].mkdir(parents=True)
        names = ("series.json", "series.csv", "series.md") if artifact == "results-series" else ("environment.json", "freeze.txt", "panel-2024.json", "panel-2026.json")
        for name in names:
            (downloaded[artifact] / name).write_text(f"{run}: {artifact}/{name}\n")
    return downloaded


def test_the_readme_record_recipe_replaces_the_series_each_time(tmp_path):
    """The README's recording commands, run in a scratch folder twice: once
    with no results/series and once over a recorded one. The download and
    the record steps are stood in for; the shell runs the rest as written.
    Each time, results/series must hold exactly the run's artifacts, with no
    artifact folder nested inside a point's folder."""
    assert readme_block("To record a run") == RECORD_RECIPE
    assert "out/" in (ROOT / ".gitignore").read_text().splitlines(), "the downloads stay out of git"
    root = tmp_path / "repo"
    root.mkdir()
    for run in ("first run", "second run"):
        downloaded = recorded = None
        for line in RECORD_RECIPE:
            if line.startswith("gh run download "):
                downloaded = download_made_up_run(root / "out" / "series-run", run)
            elif line.startswith("python scripts/provenance.py record series "):
                recorded = provenance.match_artifacts("series", downloaded, root)
            else:
                subprocess.run(["bash", "-c", line], cwd=root, check=True)
        assert len(recorded) == 4 * len(VERSIONS) + 3, run
        assert all((root / name).read_text().startswith(f"{run}: ") for name in recorded), run
        folders = {p.relative_to(root).as_posix() for p in (root / "results" / "series").rglob("*") if p.is_dir()}
        assert folders == {f"results/series/{v}" for v in VERSIONS}, run
        # A file left in a point's folder by hand goes with the next replacement.
        (root / "results" / "series" / VERSIONS[0] / "notes.txt").write_text("")


def test_the_measure_and_score_records_are_unchanged_by_nesting():
    """No measure or score artifact folder sits inside another, so the nested
    rule leaves those kinds' files as they were."""
    for kind in ("measure", "score"):
        folders = [folder for folder, _ in provenance.KINDS[kind]["artifacts"].values()]
        assert not any(a != b and Path(a).is_relative_to(b) for a in folders for b in folders)


WORKFLOW = (ROOT / ".github" / "workflows" / "series.yml").read_text()
MEASURE_WORKFLOW = (ROOT / ".github" / "workflows" / "measure.yml").read_text()


def test_the_workflow_measures_each_point_as_measure_does():
    for line in (
        "  workflow_dispatch:",
        "  pull_request:",
        "  group: series-${{ github.ref }}",
        "  cancel-in-progress: true",
        "        shell: bash\n        run: python3 scripts/provenance.py check series | tee -a \"$GITHUB_OUTPUT\"",
        "        run: python3 scripts/series.py matrix | tee -a \"$GITHUB_OUTPUT\"",
        "      fail-fast: false",
        "        version: ${{ fromJSON(needs.stale.outputs.versions) }}",
        "    if: github.event_name == 'workflow_dispatch' || needs.stale.outputs.stale == 'true'",
        "        run: diff \"$POINT.lock.txt\" \"$OUT/freeze.txt\"",
        "        run: .venv/bin/python scripts/series.py stamp --version ${{ matrix.version }} --out \"$OUT\"",
        "        run: .venv/bin/python scripts/measure.py --label ${{ matrix.version }} --out \"$OUT\" --part panel --period 2024",
        "        run: .venv/bin/python scripts/measure.py --label ${{ matrix.version }} --out \"$OUT\" --part panel --period 2026",
        "          name: series-${{ matrix.version }}",
        "          pattern: series-*",
        "        run: python3 scripts/series.py combine points --out out/series >> \"$GITHUB_STEP_SUMMARY\"",
        "          name: results-series",
    ):
        assert line in WORKFLOW, line
    assert [p for p in measure.PERIODS] == [2024, 2026]
    # The point job's timeout is the Measure job's.
    assert "    timeout-minutes: 150\n" in MEASURE_WORKFLOW and "    timeout-minutes: 150\n" in WORKFLOW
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
    written = series.stamp(point["version"], tmp_path / "out")
    assert json.loads((tmp_path / "out" / "environment.json").read_text()) == written
    assert written["label"] == point["version"] and written["series_point"] == point["index"]
    assert written["code_sha256"] == provenance.code_hashes("series")
    assert stamped_by_one_run([written], provenance.REPOSITORY, 12345) == provenance.code_hashes("series")
    assert written["dataset"]["sha256"] == written["release_default_dataset_sha256"] == measure.DATASET_SHA256
    with pytest.raises(FileExistsError):
        series.stamp(point["version"], tmp_path / "out")
    monkeypatch.setattr(measure, "package_versions", lambda: dict(POINTS[5]["engine"]))
    with pytest.raises(SystemExit):
        series.stamp(point["version"], tmp_path / "other")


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
    forced = [point for point in POINTS if point["forced"]]
    assert forced == POINTS[: len(forced)] and {json.dumps(p["forced"]) for p in forced} == {'{"pytest": "8.4.2"}'}
    last_forced, first_free = POINTS[len(forced) - 1], POINTS[len(forced)]
    pinned = pins(ROOT / "envs" / "pinned.txt")
    pinned_pytest = dict(series.lock_pins(PINNED))["pytest"]
    for figure in (
        f"under {len(POINTS)} policyengine-us releases, from {first['version']} (uploaded {first['upload_time'][:10]}) "
        f"to {last['version']} (uploaded {last['upload_time'][:10]})",
        f"The rule picks the other {WORDS[len(POINTS) - 2]}: the highest release uploaded before 00:00 UTC on each "
        f"Monday from {series.FIRST_MONDAY} to {series.LAST_MONDAY}.",
        "The rule never picks the backport 2.2.2, the pinned side above.",
        f"Only pytest moves: to 8.4.2 at the first {WORDS[len(forced)]} points",
        f"at the step from {before['version']} to {after['version']}, in spm-calculator "
        f"({before['engine']['spm-calculator']} to {after['engine']['spm-calculator']})",
        f"At the step from {last_forced['version']} to {first_free['version']}, pytest also moves, from "
        f"{last_forced['forced']['pytest']} back to its pinned {pinned_pytest}.",
        "`scripts/series_wheels.py` reads each release's wheel by HTTP range requests",
        f"Every point's job runs again after any change to the series code: "
        + ", ".join(f"`{path}`" for path in series.SERIES_CODE[:4])
        + f", `{series.SERIES_CODE[4]}` or a file in `envs/series`.",
        f"A run takes {len(POINTS)} jobs, each of which downloads the 830 MB dataset",
        f"The change from {first['version']} starts at policyengine-core {first['engine']['policyengine-core']} and "
        f"spm-calculator {first['engine']['spm-calculator']}.",
        f"whose pinned side runs {pinned['policyengine-us']} with policyengine-core {pinned['policyengine-core']} "
        f"and spm-calculator {pinned['spm-calculator']}.",
    ):
        assert figure in readme, figure


def test_the_matrix_lists_the_points():
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "series.py"), "matrix"], capture_output=True, text=True, check=True)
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
    assert on_disk == set(record["files"]) | {provenance.KINDS["series"]["record"]}
    for version in VERSIONS:
        assert f"results/series/{version}/environment.json" in record["files"]


def test_each_point_installed_its_lock():
    require_recorded()
    for point in POINTS:
        version = point["version"]
        lock = ROOT / series.SERIES / f"{version}.lock.txt"
        assert (RESULTS / version / "freeze.txt").read_bytes() == lock.read_bytes(), version
        locked = pins(lock)
        for name, installed in load(version, "environment.json")["packages"].items():
            assert locked[name] == installed, (version, name)
        for name in series.ENGINE:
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


def test_the_series_regenerates_byte_for_byte(tmp_path):
    require_recorded()
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "series.py"), "combine", str(RESULTS), "--out", str(tmp_path)],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr
    for name in ("series.json", "series.csv", "series.md"):
        assert (tmp_path / name).read_bytes() == (RESULTS / name).read_bytes(), name


def test_the_head_point_equals_the_head_measurement():
    """The series' 2.154.0 point and the Measure run's head environment ran
    the same release, engine and dataset in separate runs. Every panel row
    must agree exactly, as the earlier Measure runs agree with each other."""
    require_recorded()
    head = json.loads((ROOT / "results" / "head" / "environment.json").read_text())
    point = load(series.LAST_POINT, "environment.json")
    for name in series.ENGINE:
        assert head["packages"][name] == point["packages"][name], f"results/head holds {name} {head['packages'][name]}"
    assert head["dataset"]["sha256"] == point["dataset"]["sha256"]
    fields = ("period", "id", "variable", "kind", "unit", "value")
    ours = sorted(tuple(row[f] for f in fields) for row in point_rows(RESULTS / series.LAST_POINT))
    theirs = sorted(tuple(row[f] for f in fields) for row in point_rows(ROOT / "results" / "head"))
    assert ours == theirs
