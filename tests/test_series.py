"""The weekly series: its points, its environments, its combiner and its results.

- The ten Monday points recompute from the committed PyPI snapshot, and for
  any upload history the rule picks the highest release uploaded before each
  Monday and never a backport. Point 1 and point 12 are named in the code;
  no release before point 1 certifies the measured dataset
  (``envs/series-first-point.json``).
- Each point's lock is the pinned lock with the engine and the point's forced
  packages substituted, line for line. The 2.154.0 lock is the head lock.
  Each engine recomputes from PyPI's record in ``envs/series-engine.json``.
- The three points that run another core than the engine rule's carry the
  evidence for it, and ``results/series-rule-cores`` holds the killed jobs'
  logs it comes from.
- points.json records, for every point, that its wheel certifies the
  measured dataset and holds a file defining a class for every panel
  variable. ``scripts/series_wheels.py`` reads those facts from PyPI by range
  request; its reading is tested here offline, on made-up wheels.
- The combiner's changes recompute independently, an unchanged value gives an
  exact zero, and it refuses points that are incomplete or unlike, or that
  all lack the same part of the panel.
- The series kind of provenance covers the code the point jobs run and read,
  and its record holds the recorded run's point artifacts. The combiner is
  not on that code list: the combined files sit beside the points' folders,
  outside the record, and rebuild byte for byte from the recorded points'
  files with the combiner in the tree. Until a series run is recorded, the
  result tests at the end of this file fail, as the repository's other
  result tests do.
"""

import ast
import copy
import hashlib
import inspect
import io
import json
import math
import os
import re
import shutil
import signal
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
import series_core_changes  # noqa: E402
import series_points  # noqa: E402
import series_wheels  # noqa: E402
from rules import run_identity, stamped_by_one_run  # noqa: E402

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
    the cgroup's RAM at the cap with swap in use while the first row ran,
    more swap before the last row printed, then the cap and the swap full,
    one OOM kill, and the rows the rule's core finished, in panel order. The
    row the process died in is the one after the last row printed, inferred
    from the panel order: a row prints only once it finishes. It also gives
    the environment the rule's core ran in: the packages that core forced,
    and the hash of the lock they make, which differs from the point's own
    lock in the core and the forced packages alone. engine_rule defines
    every field a deviation records."""
    workflow = (ROOT / ".github" / "workflows" / "series.yml").read_text()
    assert workflow.count('echo 14G | sudo tee "$cg/memory.max"') == len(measure.PERIODS)
    assert "size=$(( avail - 8 < 48 ? avail - 8 : 48 ))" in workflow
    ids = [metric for metric, *_ in measure.PANEL]
    pinned_text = (ROOT / "envs" / "pinned.lock.txt").read_text()
    pinned = dict(series_points.lock_pins(pinned_text))
    deviating = [point for point in POINTS if "engine_rule_deviation" in point]
    assert deviating
    assert len({point["engine_rule_deviation"]["job"] for point in deviating}) == len(deviating)
    engine_rule = series_points.load_json(series_points.POINTS)["engine_rule"]
    assert "value_changes_between lists the cores after the rule's, up to and including the one run," in engine_rule
    for point in deviating:
        deviation = point["engine_rule_deviation"]
        assert set(deviation) == {
            "package", "rule", "rule_forced", "rule_forced_because", "rule_lock_sha256",
            "runs_upload_time", "because", "run", "job", "first_row_printed", "first_row_seconds", "before_cap",
            "at_cap", "last_row", "last_row_printed", "before_last_row", "killed_at", "exit_code", "memory_events",
            "memory_peak_mib", "swap_peak_mib", "killed_in_inferred", "value_changes_between", "rows_under_rule",
        }
        undefined = [field for field in deviation if not re.search(rf"(?<![\w]){field}(?![\w])", engine_rule)]
        assert not undefined, f"engine_rule does not define {undefined}"
        assert deviation["package"] == "policyengine-core"
        runs = point["engine"]["policyengine-core"]
        key = series_points.version_key
        assert key(deviation["rule"]) < key(runs)
        assert series_points.utc(deviation["runs_upload_time"]) > series_points.utc(point["engine_cutoff"])
        assert all(key(deviation["rule"]) < key(version) <= key(runs) for version in deviation["value_changes_between"])
        # The pressure: the cap and swap in use while the first row ran, after
        # the simulation was built, and more swap before the last row printed.
        # Paging began while the first row ran: the sample before at_cap,
        # with no swap in use, came after that row's timer started.
        utc, cap = series_points.utc, 14 * 1024
        before_cap, at_cap, before_last = deviation["before_cap"], deviation["at_cap"], deviation["before_last_row"]
        first_started = utc(deviation["first_row_printed"]) - timedelta(seconds=deviation["first_row_seconds"])
        assert before_cap["swap_mib"] == 0 < at_cap["swap_mib"]
        assert first_started <= utc(before_cap["sampled"]) < utc(at_cap["sampled"]) < utc(deviation["first_row_printed"])
        assert utc(at_cap["sampled"]) < utc(before_last["sampled"]) < utc(deviation["last_row_printed"])
        assert utc(deviation["last_row_printed"]) < utc(deviation["killed_at"])
        assert all(cap - 32 <= sample["memory_mib"] <= cap for sample in (at_cap, before_last))
        assert 0 < at_cap["swap_mib"] < before_last["swap_mib"] < deviation["swap_peak_mib"]
        # The kill: RAM at the cap, swap at the swap file's size less mkswap's
        # header page, one OOM kill in the cgroup, and SIGKILL's exit code.
        assert deviation["memory_peak_mib"] == cap and deviation["swap_peak_mib"] == 48 * 1024 - 1
        assert deviation["memory_events"]["oom_kill"] == 1 and deviation["memory_events"]["max"] > 0
        assert deviation["exit_code"] == 128 + signal.SIGKILL
        assert ids.index(deviation["killed_in_inferred"]) == ids.index(deviation["last_row"]) + 1
        finished = deviation["rows_under_rule"]
        assert [row["id"] for row in finished] == ids[: ids.index(deviation["last_row"]) + 1]
        assert all(isinstance(row["value"], float) and math.isfinite(row["value"]) for row in finished)
        for text in (
            f"Series run {deviation['run']}",
            f"reached its {cap // 1024} GiB memory cap and began paging to swap while it computed {ids[0]}, the first row.",
            f"It held about {round(before_last['swap_mib'] / 1024)} GiB in swap when it printed {deviation['last_row']}, "
            f"then filled all {(deviation['swap_peak_mib'] + 1) // 1024} GiB of swap",
            f"before it printed another row; by the panel order, in {deviation['killed_in_inferred']}.",
        ):
            assert text in deviation["because"], (point["version"], text)
        # The rule's environment: the pinned lock with the rule's core and the
        # packages it forced, as the lock command builds a point's own lock.
        forced = deviation["rule_forced"]
        assert set(deviation["rule_forced_because"]) == set(forced)
        assert set(forced).isdisjoint(series_points.ENGINE)
        for name, version in forced.items():
            assert version != pinned[name], (point["version"], name)
            assert f"envs/pinned.lock.txt holds {name} {pinned[name]}" in deviation["rule_forced_because"][name]
            assert deviation["rule_forced_because"][name].startswith(f"{deviation['package']} {deviation['rule']} requires {name}")
        rule_lock = series_points.build_lock(
            pinned_text, {**point["engine"], deviation["package"]: deviation["rule"], **forced}
        )
        assert hashlib.sha256(rule_lock.encode()).hexdigest() == deviation["rule_lock_sha256"], point["version"]
        own = (ROOT / series_points.SERIES / f"{point['version']}.lock.txt").read_text()
        changed = {a.partition("==")[0] for a, b in zip(rule_lock.splitlines(), own.splitlines()) if a != b}
        assert changed == {deviation["package"], *forced}, point["version"]
    for point in POINTS:
        if point not in deviating:
            assert "engine_rule_deviation" not in point


RULE_CORES = ROOT / "results" / "series-rule-cores"
STEP_TIME = r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\.\d+Z "


def killed_step(text: str) -> dict:
    """What a copy of a killed point's Panel, 2024 step log says, in the
    terms of points.json's engine_rule_deviation."""
    day = re.search(r"^(\d{4}-\d\d-\d\d)T", text, re.M).group(1)
    samples = [
        {"sampled": f"{day}T{at}Z", "memory_mib": int(ram), "swap_mib": int(swap)}
        for at, ram, swap in re.findall(r"memory at (\d\d:\d\d:\d\d): (\d+) MiB in RAM, (\d+) MiB in swap$", text, re.M)
    ]
    rows = [(at + "Z", json.loads(row)) for at, row in re.findall(STEP_TIME + r"(\{\"period\".*\})$", text, re.M)]
    (killed,) = re.findall(STEP_TIME + r"Command terminated by signal 9$", text, re.M)
    (exit_code,) = re.findall(r"##\[error\]Process completed with exit code (\d+)\.$", text, re.M)
    ((ram, swap),) = re.findall(r"peak: (\d+) MiB in RAM, (\d+) MiB in swap$", text, re.M)
    assert all(row["period"] == 2024 and row["error"] is None for _, row in rows)
    last_printed = rows[-1][0]
    at_cap = next(index for index, sample in enumerate(samples) if sample["swap_mib"] > 0)
    # memory.events, as the step prints it after the peaks.
    after_peak = text[text.index(" peak: ") :]
    return {
        "first_row_printed": rows[0][0],
        "first_row_seconds": rows[0][1]["seconds"],
        "before_cap": samples[at_cap - 1],
        "at_cap": samples[at_cap],
        "last_row": rows[-1][1]["id"],
        "last_row_printed": last_printed,
        "before_last_row": [sample for sample in samples if sample["sampled"] < last_printed][-1],
        "killed_at": killed + "Z",
        "exit_code": int(exit_code),
        "memory_events": {name: int(count) for name, count in re.findall(r"^\S+Z ([a-z_]+) (\d+)$", after_peak, re.M)},
        "memory_peak_mib": int(ram),
        "swap_peak_mib": int(swap),
        "rows_under_rule": [{"id": row["id"], "value": row["value"]} for _, row in rows],
    }


BUILD_STEP = "##[group]Run test ! -e out"
PANEL_STEP = "##[group]Run cg=/sys/fs/cgroup/series-panel-2024"


def rule_environment(text: str) -> dict:
    """What a copy of a point's log says about the environment its rule's
    core ran in: the packages the build step installed and the freeze it
    printed, the stamp's environment.json and the swap the swap step
    added."""
    build = text[: text.index("##[group]Run diff ")]
    installed = sorted(line for _, line in re.findall(STEP_TIME + r" \+ ([A-Za-z0-9][\w.-]*==\S+)$", build, re.M))
    freeze = "".join(f"{line}\n" for _, line in re.findall(STEP_TIME + r"([A-Za-z0-9][\w.-]*==\S+)$", build, re.M))
    stamp = text[text.index("##[group]Run .venv/bin/python scripts/series_points.py stamp ") : text.index("##[group]Run avail=")]
    lines = [re.sub(STEP_TIME, "", line) for line in stamp.splitlines()]
    environment = json.loads("\n".join(lines[lines.index("{") : len(lines) - lines[::-1].index("}")]))
    (swap,) = re.findall(r"Z Swap: +(\d+) ", text)
    return {"installed": installed, "freeze": freeze, "stamp": environment, "swap_mib": int(swap)}


def workflow_comments() -> str:
    """The comments of the series workflow, joined into one line of text."""
    return " ".join(
        line.strip()[1:].strip() for line in WORKFLOW.splitlines() if line.strip().startswith("#")
    )


def earlier_logs() -> dict[str, str]:
    """The jobs whose logs the workflow's comments say results/series-rule-cores
    keeps, beside the deviating points' own: the one log that survived an
    earlier run."""
    return dict.fromkeys(re.findall(r"\(job (\d+), kept in results/series-rule-cores\)", workflow_comments()))


def test_each_engine_rule_deviation_is_what_its_jobs_log_says():
    """results/series-rule-cores holds each killed job's log from its build
    step to its Panel, 2024 step's end, copied with the colour codes
    removed, and points.json's figures for that job are what the copy says:
    the rule environment it installed and stamped, the swap it added, and
    every figure from the panel step. GitHub keeps the logs for 90 days; the
    copies keep the evidence after that. The folder also keeps the one log
    the workflow's comments cite from an earlier run."""
    deviating = {point["engine_rule_deviation"]["job"]: point for point in POINTS if "engine_rule_deviation" in point}
    listed = sorted(path.name for path in RULE_CORES.iterdir() if path.name != ".DS_Store")
    assert listed == sorted(f"job-{job}.txt" for job in [*deviating, *earlier_logs()])
    source = series_points.load_json(series_points.POINTS)["engine_rule_deviation_source"]
    assert f"{RULE_CORES.relative_to(ROOT).as_posix()}/job-<job>.txt keeps each of those logs" in source
    (run,) = {point["engine_rule_deviation"]["run"] for point in deviating.values()}
    (forced,) = {json.dumps(point["engine_rule_deviation"]["rule_forced"]) for point in deviating.values()}
    listing = " and ".join(f"{name} {version}" for name, version in json.loads(forced).items())
    assert (
        f"rule_forced and rule_lock_sha256 come from each killed job's log in Series run {run}: its install and its "
        f"freeze list {listing}, and its stamp gives the lock's hash." in source
    )
    for job, point in deviating.items():
        text = (RULE_CORES / f"job-{job}.txt").read_text()
        version, deviation = point["version"], point["engine_rule_deviation"]
        assert text.splitlines()[0].endswith(f"Z {BUILD_STEP}") and text.count(PANEL_STEP) == 1
        assert text.splitlines()[-1].endswith(f"Z ##[error]Process completed with exit code {deviation['exit_code']}.")
        panel = text[text.rindex("\n", 0, text.index(PANEL_STEP)) + 1 :]
        assert f'Command being timed: ".venv/bin/python scripts/measure.py --label {version} --out out/{version} --part panel --period 2024"' in panel
        facts = killed_step(panel)
        assert {name: deviation[name] for name in facts} == facts, version
        # The environment: the install and the freeze are the pinned lock with
        # the rule's core and rule_forced, and the stamp names this run and
        # that lock's hash.
        found = rule_environment(text)
        rule = {**point["engine"], deviation["package"]: deviation["rule"], **deviation["rule_forced"]}
        assert found["freeze"] == series_points.build_lock(PINNED, rule), version
        assert found["installed"] == sorted(found["freeze"].splitlines()), version
        assert all(f"{name}=={forced}" in found["installed"] for name, forced in deviation["rule_forced"].items())
        assert hashlib.sha256(found["freeze"].encode()).hexdigest() == deviation["rule_lock_sha256"], version
        stamp = found["stamp"]
        assert (stamp["label"], stamp["run"]["github_run_id"]) == (version, str(deviation["run"]))
        assert stamp["packages"][deviation["package"]] == deviation["rule"]
        assert stamp["code_sha256"][f"{series_points.SERIES}/{version}.lock.txt"] == deviation["rule_lock_sha256"]
        assert stamp["code_sha256"][series_points.PINNED_LOCK] == hashlib.sha256(PINNED.encode()).hexdigest()
        assert found["swap_mib"] == deviation["swap_peak_mib"], version


def test_the_workflow_comments_tell_what_the_rule_cores_logs_say():
    """The series workflow's comments give two runs under the rule's cores.
    The earlier one's account comes from the log it cites, which
    results/series-rule-cores keeps: that job installed the point's rule
    environment, printed the same rows as the later run, and got the
    runner's shutdown signal before it printed another. The later run's
    account comes from points.json, which the killed jobs' copies back."""
    comments = workflow_comments()
    ids = [metric for metric, *_ in measure.PANEL]
    deviating = [point for point in POINTS if "engine_rule_deviation" in point]
    deviations = [point["engine_rule_deviation"] for point in deviating]
    (job,) = earlier_logs()
    text = (RULE_CORES / f"job-{job}.txt").read_text()
    assert text.splitlines()[0].endswith(f"Z {BUILD_STEP}")
    found = rule_environment(text)
    stamp = found["stamp"]
    (point,) = [point for point in deviating if point["version"] == stamp["label"]]
    deviation = point["engine_rule_deviation"]
    rule = {**point["engine"], deviation["package"]: deviation["rule"], **deviation["rule_forced"]}
    assert found["freeze"] == series_points.build_lock(PINNED, rule) and found["installed"] == sorted(found["freeze"].splitlines())
    assert stamp["code_sha256"][f"{series_points.SERIES}/{point['version']}.lock.txt"] == deviation["rule_lock_sha256"]
    assert stamp["packages"][deviation["package"]] == deviation["rule"] and stamp["run"]["github_run_id"] != str(deviation["run"])
    rows = [(at, json.loads(row)) for at, row in re.findall(STEP_TIME + r"(\{\"period\".*\})$", text, re.M)]
    assert [{"id": row["id"], "value": row["value"]} for _, row in rows] == deviation["rows_under_rule"]
    (shutdown,) = re.findall(STEP_TIME + r"##\[error\]The runner has received a shutdown signal\.", text, re.M)
    assert text.index(rows[-1][1]["id"]) < text.index("The runner has received a shutdown signal")
    minutes = (series_points.utc(shutdown + "Z") - series_points.utc(rows[-1][0] + "Z")).total_seconds() / 60
    last = rows[-1][1]["id"]
    for figure in (
        f"On run {stamp['run']['github_run_id']}, with {(found['swap_mib'] + 1) // 1024} GiB of swap, the same "
        f"{WORDS[len(deviating)]} runners shut down again.",
        f"The one log that survived, {point['version']}'s (job {job}, kept in {RULE_CORES.relative_to(ROOT).as_posix()}), "
        f"got the runner's shutdown signal {minutes:.1f} minutes after it printed {last}: in "
        f"{ids[ids.index(last) + 1]}, by the panel order.",
    ):
        assert figure in comments, figure
    (run,), (last_row,), (killed_in,), (core,) = (
        {d["run"] for d in deviations},
        {d["last_row"] for d in deviations},
        {d["killed_in_inferred"] for d in deviations},
        {p["engine"]["policyengine-core"] for p in deviating},
    )
    (swap_then,) = {round(d["before_last_row"]["swap_mib"] / 1024) for d in deviations}
    assert (
        f"On run {run} the cap worked. Each of the {WORDS[len(deviating)]} panel processes reached the cap and began "
        f"paging while it computed {ids[0]}, the first row, and held about {swap_then} GiB in swap when it printed "
        f"{last_row}. It printed no later row, filled the swap and was killed in its cgroup; the panel order puts the "
        f"kill in {killed_in} ({RULE_CORES.relative_to(ROOT).as_posix()} holds the logs). So those "
        f"{WORDS[len(deviating)]} points now run policyengine-core {core} instead of the engine rule's core"
    ) in comments
    assert all(d["before_cap"]["swap_mib"] == 0 < d["at_cap"]["swap_mib"] for d in deviations)


CORE_CHANGES = ROOT / "envs" / "series-core-changes.json"
HUGGING_FACE = "policyengine_core/tools/hugging_face.py"


def other_change(record: dict) -> str:
    """Why a core release cannot change a value, as core_other_changes gives
    it, from what envs/series-core-changes.json records of its compare and
    its requirements."""
    library = [name for name in record["files"] if name.startswith("policyengine_core/")]
    text = "Changes no file in policyengine_core" if not library else f"Changes only {', '.join(library)}, the Hugging Face download code"
    changes = record["requires_dist_changes"]
    if changes["removed"] or changes["added"]:
        text += "; its requirement " + ", ".join(changes["removed"]) + " becomes " + ", ".join(changes["added"])
    return text + "."


def entry_condition(record: dict, says: str) -> str:
    """The condition a value-changing release's changelog entry gives for a
    change in value: what it now always does rather than before, or what
    results are unchanged unless."""
    pattern = {"changes values": r"now always (\w+ from .+? rather than .+?)\.", "unchanged except one case": r"results are unchanged unless (.+?), which"}[says]
    (condition,) = re.findall(pattern, record["entry"])
    return condition


def entry_value_change(record: dict, says: str) -> str:
    """The value_change of a release whose entry names when it changes a
    value: the entry's own words."""
    if says == "changes values":
        return f"Core now always {entry_condition(record, says)}."
    (sees,) = re.findall(r"results are unchanged unless .+?, which (.+?)\.$", record["entry"])
    return f"Results are unchanged unless {entry_condition(record, says)}, which {sees}."


def clone_account(version: str, record: dict) -> tuple[str, str]:
    """For a release whose entry names no change in value (3.32.6): what a
    clone dropped before it, and the release's value_change, from its entry
    and the lines of code its record quotes, each found by its release, its
    file and the def that holds it."""
    before = record["previous"]

    def quoted(ref: str, name: str, within: str, pattern: str = "") -> str:
        (text,) = [
            quote["text"]
            for quote in record["code"]
            if (quote["ref"], quote["path"].rsplit("/", 1)[-1], quote["within"]) == (ref, name, within)
            and re.search(pattern, quote["text"])
        ]
        return text

    built = quoted(before, "variable.py", "clone")
    system = quoted(before, "tax_benefit_system.py", "clone")
    neutralized = quoted(before, "helpers.py", "get_neutralized_variable")
    (attribute,) = re.fullmatch(r"result\.(\w+) = True", neutralized).groups()
    reset = quoted(before, "variable.py", "__init__")
    checked = quoted(before, "simulation.py", "_calculate", rf"\bvariable\.{attribute}\b")
    default = quoted(before, "simulation.py", "_calculate", r"default_array")
    copied = quoted(version, "variable.py", "clone")
    # The clone builds the variable afresh, and building it resets the attribute.
    assert built.endswith("= self.__class__()") and reset == f"self.{attribute} = False", (built, reset)
    (inherited,) = re.findall(r"now preserves (.+?) \(", record["entry"])
    dropped = (
        f"what a variable holds beyond its class: the {inherited}, and what code set on a variable after building it, "
        f"such as `{attribute}`, which building the clone resets"
    )
    change = (
        f"Before {version}, Variable.clone() ran `{built}`, which builds a variable from its class alone, and "
        f"TaxBenefitSystem.clone cloned each variable that way (`{system}`). For a variable a reform updated, that "
        f"raised an error when the class lacked a required attribute. Otherwise a clone dropped, with no error, "
        f"{dropped}. get_neutralized_variable clones a variable and sets `{neutralized}`, and Simulation._calculate "
        f"runs `{default}` while `{checked}` holds; a clone of that variable runs `{reset}` in its __init__, so it "
        f"computes again. From {version} a clone copies the variable's state: `{copied}`."
    )
    return dropped, change


def test_each_deviation_lists_every_core_release_that_can_change_a_value():
    """points.json sorts every core release after the lowest rule core, up
    to and including the core the deviating points run, into those that can
    change a value without raising an error and the rest. Each deviating
    point lists exactly the first kind that lie between its rule's core and
    the core it runs, and each says what its entry says and whether a run
    has checked the panel against it. The releases in that range are the
    ones PyPI lists (envs/series-engine.json). envs/series-core-changes.json
    gives each one's changelog entry, the files its compare changes and its
    changed requirements: a release of the second kind changes no file of
    core's library (policyengine_core/) but the Hugging Face download code and no requirement but pytest's, and
    its reason is that record's. A value change gives its entry's own
    condition, or, where the entry names no change in value, what the code
    the record quotes shows (:func:`clone_account`)."""
    from packaging.requirements import Requirement

    document = series_points.load_json(series_points.POINTS)
    changes, others = document["core_value_changes"], document["core_other_changes"]
    key = series_points.version_key
    deviating = [point for point in POINTS if "engine_rule_deviation" in point]
    (runs,) = {point["engine"]["policyengine-core"] for point in deviating}
    lowest = min((point["engine_rule_deviation"]["rule"] for point in deviating), key=key)
    on_pypi = [r["version"] for r in json.loads(ENGINE_EVIDENCE.read_text())["releases"]["policyengine-core"]]
    assert lowest in on_pypi and runs in on_pypi
    every = sorted((v for v in on_pypi if key(lowest) < key(v) <= key(runs)), key=key)
    assert set(changes).isdisjoint(others)
    assert sorted({*changes, *others}, key=key) == every
    assert list(changes) == sorted(changes, key=key) and list(others) == sorted(others, key=key)
    for point in deviating:
        deviation = point["engine_rule_deviation"]
        assert deviation["value_changes_between"] == [
            version for version in changes if key(deviation["rule"]) < key(version) <= key(runs)
        ], point["version"]
    record = json.loads(CORE_CHANGES.read_text())
    recorded = record["releases"]
    assert list(recorded) == every
    assert [recorded[v]["previous"] for v in every] == [lowest, *every[:-1]]
    assert "https://api.github.com/repos/PolicyEngine/policyengine-core/contents/CHANGELOG.md?ref=" + runs in record["source"]
    assert "https://pypi.org/pypi/policyengine-core/<version>/json" in record["source"]
    source = document["engine_rule_deviation_source"]
    assert f"{CORE_CHANGES.relative_to(ROOT).as_posix()} holds, for each policyengine-core release from {every[0]} to {runs}," in source
    assert f"PyPI lists every release from {lowest} to {runs} ({ENGINE_EVIDENCE.relative_to(ROOT).as_posix()})" in source
    assert (
        "core_other_changes holds the other releases in that range, each with what its compare changes: no file of "
        "policyengine_core but the Hugging Face download code, and no requirement but pytest's "
        f"({CORE_CHANGES.relative_to(ROOT).as_posix()})." in document["engine_rule"]
    )
    for version, reason in others.items():
        library = {name for name in recorded[version]["files"] if name.startswith("policyengine_core/")}
        assert library <= {HUGGING_FACE}, version
        moved = recorded[version]["requires_dist_changes"]
        assert {Requirement(line).name for line in moved["removed"] + moved["added"]} <= {"pytest"}, version
        assert reason == other_change(recorded[version]), version
    for version, change in changes.items():
        assert set(change) == {"value_change", "entry_says", "panel"}, version
        assert change["panel"] == "unverified", version
        library = {name for name in recorded[version]["files"] if name.startswith("policyengine_core/")}
        assert library - {HUGGING_FACE}, version
        entry = recorded[version]["entry"]
        if change["entry_says"] == "names no value change":
            # It names what a clone now keeps and the error it no longer
            # raises, and no value or result.
            assert "now preserves" in entry and "no longer raises" in entry, version
            assert not re.search(r"\b(values?|results?)\b", entry), version
            quotes = recorded[version]["code"]
            assert {quote["ref"] for quote in quotes} == {recorded[version]["previous"], version}
            assert all(set(quote) == {"ref", "path", "line", "within", "text"} for quote in quotes), version
            for quote in quotes:
                assert quote["path"] in recorded[version]["files"] or quote["ref"] != version, (version, quote)
                assert f"`{quote['text']}`" in change["value_change"], (version, quote["text"])
            assert change["value_change"] == clone_account(version, recorded[version])[1], version
        else:
            assert "code" not in recorded[version], version
            assert change["value_change"] == entry_value_change(recorded[version], change["entry_says"]), version
    text = (ROOT / series_points.POINTS).read_text()
    assert text == json.dumps(json.loads(text), indent=2) + "\n" and text.isascii()
    evidence_text = CORE_CHANGES.read_text()
    assert evidence_text == json.dumps(record, indent=2) + "\n" and evidence_text.isascii()


def core_sources(record: dict) -> dict[str, bytes]:
    """Made-up GitHub and PyPI answers that hold what a core changes record
    says: a changelog with each release's heading and bullet, newest first,
    each compare's files, each release's requirements, and each quoted file
    with each quoted line where the record puts it, inside a def of the name
    the record gives."""
    releases = record["releases"]
    versions = list(releases)
    changelog = "\n\n".join(
        f"## [{version}] - 2026-10-02\n\n### {releases[version]['section']}\n\n- {releases[version]['entry']}\n"
        for version in reversed(versions)
    )
    answers = {series_core_changes.changelog_url(versions[-1]): changelog.encode()}
    removed = {line for release in releases.values() for line in release["requires_dist_changes"]["removed"]}
    requires = {releases[versions[0]]["previous"]: sorted({"numpy>=1", *removed})}
    quoted: dict[tuple[str, str], list[dict]] = {}
    for version, release in releases.items():
        changes = release["requires_dist_changes"]
        requires[version] = sorted((set(requires[release["previous"]]) - set(changes["removed"])) | set(changes["added"]))
        answers[series_core_changes.compare_url(release["previous"], version)] = json.dumps(
            {"status": "ahead", "behind_by": 0, "files": [{"filename": name} for name in reversed(release["files"])]}
        ).encode()
        for quote in release.get("code", ()):
            quoted.setdefault((quote["ref"], quote["path"]), []).append(quote)
    for version, lines in requires.items():
        answers[series_core_changes.pypi_url(version)] = json.dumps({"info": {"requires_dist": lines}}).encode()
    for (ref, path), quotes in quoted.items():
        lines = ["pass"] * (max(quote["line"] for quote in quotes) + 2)
        within = None
        for quote in sorted(quotes, key=lambda quote: quote["line"]):
            if quote["within"] != within:
                lines[quote["line"] - 2] = f"    def {quote['within']}(self):"
                within = quote["within"]
            lines[quote["line"] - 1] = "        " + quote["text"]
        answers[series_core_changes.contents_url(path, ref)] = "\n".join(lines).encode()
    return answers


def test_the_core_changes_checker_finds_every_difference():
    """scripts/series_core_changes.py fetches what
    envs/series-core-changes.json took from GitHub and PyPI and names each
    difference: an entry, a heading, a file list, a requirement, and a quoted
    line that moved, reads otherwise or sits in another def. Here the sources
    are made up to hold what the record says; run the script to fetch the
    real ones. The record's source names the URLs the script reads."""
    record = json.loads(CORE_CHANGES.read_text())
    assert series_core_changes.RECORD == CORE_CHANGES.relative_to(ROOT).as_posix()
    answers = core_sources(record)
    get, asked = serve_from(answers)
    found, problems = series_core_changes.fetched(record, get)
    assert problems == [] and series_core_changes.differences(record, found) == []
    assert found == {v: {f: r[f] for f in series_core_changes.FIELDS} for v, r in record["releases"].items()}
    assert {url for url, _ in asked} == set(answers)
    for url in (
        series_core_changes.changelog_url(list(record["releases"])[-1]),
        series_core_changes.compare_url("<previous>", "<version>"),
        series_core_changes.contents_url("<path>", "<ref>"),
        series_core_changes.pypi_url("<version>"),
    ):
        assert url in record["source"], url
    assert "python scripts/series_core_changes.py fetches every field again from GitHub and PyPI and compares" in record["description"]
    for change, named in (
        (lambda r: r["releases"]["3.32.6"]["code"][0].update(line=600), "3.32.6: policyengine_core/variables/variable.py:600 at 3.32.5 reads 'pass'"),
        (lambda r: r["releases"]["3.32.6"]["code"][2].update(text="result.label = True"), "reads 'result.is_neutralized = True', the record 'result.label = True'"),
        (lambda r: r["releases"]["3.32.6"]["code"][3].update(within="clone"), "sits in '__init__', the record says 'clone'"),
        (lambda r: r["releases"]["3.32.12"].update(entry="Results change."), "3.32.12: the record has entry 'Results change.'"),
        (lambda r: r["releases"]["3.32.9"].update(section="Changed"), "3.32.9: the record has section 'Changed'"),
        (lambda r: r["releases"]["3.32.8"]["files"].remove("policyengine_core/simulations/simulation.py"), "3.32.8: the record has files"),
        (lambda r: r["releases"]["3.32.10"]["requires_dist_changes"].update(added=[]), "3.32.10: the record has requires_dist_changes"),
    ):
        changed = copy.deepcopy(record)
        change(changed)
        found, problems = series_core_changes.fetched(changed, get)
        assert any(named in line for line in problems + series_core_changes.differences(changed, found)), named
    # A compare whose tags are not in order.
    url = series_core_changes.compare_url("3.32.10", "3.32.11")
    diverged = {**answers, url: json.dumps({**json.loads(answers[url]), "status": "diverged", "behind_by": 2}).encode()}
    assert series_core_changes.fetched(record, serve_from(diverged)[0])[1] == ["3.32.11: the compare from 3.32.10 is diverged, 2 behind"]


def test_the_core_changes_checker_command(tmp_path, monkeypatch, capsys):
    """The command exits 0 when the sources hold what the record says and 1
    naming a difference. --write takes a changed entry, file list or
    requirement from the sources; a quoted line that no longer matches still
    exits 1, since the record names the line."""
    (tmp_path / "envs").mkdir()
    path = tmp_path / series_core_changes.RECORD
    shutil.copy(CORE_CHANGES, path)
    monkeypatch.setattr(series_points, "ROOT", tmp_path)
    record = json.loads(CORE_CHANGES.read_text())
    get = serve_from(core_sources(record))[0]
    assert series_core_changes.main([], get) == 0
    assert series_core_changes.main(["--write"], get) == 0 and path.read_bytes() == CORE_CHANGES.read_bytes()
    capsys.readouterr()
    changed = copy.deepcopy(record)
    changed["releases"]["3.32.12"]["entry"] = "Another entry."
    get = serve_from(core_sources(changed))[0]
    assert series_core_changes.main([], get) == 1 and "3.32.12: the record has entry" in capsys.readouterr().err
    assert series_core_changes.main(["--write"], get) == 0
    assert json.loads(path.read_text())["releases"]["3.32.12"]["entry"] == "Another entry."
    moved = copy.deepcopy(record)
    moved["releases"]["3.32.6"]["code"][4]["line"] = 749
    path.write_text(json.dumps(moved, indent=2) + "\n")
    assert series_core_changes.main(["--write"], serve_from(core_sources(record))[0]) == 1
    assert "3.32.6: policyengine_core/simulations/simulation.py:749 at 3.32.5 reads 'pass'" in capsys.readouterr().err


def test_each_rule_core_forced_what_its_requirements_exclude():
    """Each package a rule's core forced is one whose pinned version that
    core's requirement on PyPI excludes (envs/series-engine.json), at the
    newest version the requirement allows among the package's releases on
    PyPI when the job under the rule's core installed it. The core each
    point runs allows the pinned version, so its environment needs no forced
    package. points.json's resolved_with says so."""
    from packaging.requirements import Requirement
    from packaging.version import Version

    document = json.loads(ENGINE_EVIDENCE.read_text())
    evidence, published = document["core_requires"], document["forced_releases"]
    resolved_with = series_points.load_json(series_points.POINTS)["resolved_with"]
    pinned = dict(series_points.lock_pins(PINNED))
    deviating = [point for point in POINTS if "engine_rule_deviation" in point]
    cores = {point["engine_rule_deviation"]["rule"] for point in deviating} | {point["engine"]["policyengine-core"] for point in deviating}
    assert sorted(evidence, key=series_points.version_key) == sorted(cores, key=series_points.version_key)
    for point in deviating:
        deviation = point["engine_rule_deviation"]
        rule = {Requirement(line).name: Requirement(line) for line in evidence[deviation["rule"]]}
        runs = {Requirement(line).name: Requirement(line) for line in evidence[point["engine"]["policyengine-core"]]}
        assert set(deviation["rule_forced"]) == {name for name, req in rule.items() if not req.specifier.contains(pinned[name])}
        installed_at = series_points.utc(
            re.match(STEP_TIME, (RULE_CORES / f"job-{deviation['job']}.txt").read_text()).group(1) + "Z"
        )
        for name, version in deviation["rule_forced"].items():
            assert rule[name].specifier.contains(version), (point["version"], name)
            assert runs[name].specifier.contains(pinned[name]), (point["version"], name)
            requirement = deviation["rule_forced_because"][name].split(" requires ", 1)[1].split(";")[0]
            assert Requirement(requirement) == rule[name], (point["version"], name)
            # The record lists every final release from the lowest the
            # requirement allows, and the forced version is the newest of them
            # it allows that PyPI had when the job installed it.
            releases = published[name]
            assert [r["version"] for r in releases] == sorted((r["version"] for r in releases), key=Version)
            (floor,) = [spec.version for spec in rule[name].specifier if spec.operator == ">="]
            assert Version(releases[0]["version"]) == Version(floor), (point["version"], name)
            allowed = [
                r["version"] for r in releases
                if not r["yanked"] and rule[name].specifier.contains(r["version"]) and series_points.utc(r["upload_time"]) < installed_at
            ]
            assert max(allowed, key=Version) == version, (point["version"], name)
            assert (
                f"Under the rule's core each needed {name} {version}, the newest {name} that the core's "
                f"{requirement} allows (rule_forced)." in resolved_with
            )
        assert point["forced"] == {}


SERIES_FILES = sorted(
    [series_points.UPLOADS, series_points.POINTS] + [f"{series_points.SERIES}/{v}{suffix}" for v in VERSIONS for suffix in (".txt", ".lock.txt")]
)


ENGINE_EVIDENCE = ROOT / "envs" / "series-engine.json"


def test_each_point_engine_is_the_newest_its_release_allows():
    """Each point's policyengine-core and spm-calculator recompute from
    PyPI's record in envs/series-engine.json: the newest unyanked release that
    the point's release allows and that PyPI had at the point's
    engine_cutoff. A point with an engine_rule_deviation gets the rule's core
    there, and the core it runs arrived when the deviation says."""
    from packaging.requirements import Requirement
    from packaging.version import Version

    evidence = json.loads(ENGINE_EVIDENCE.read_text())
    engine = series_points.ENGINE[1:]
    assert list(evidence["requires"]) == VERSIONS and sorted(evidence["releases"]) == sorted(engine)
    releases = evidence["releases"]
    for name in engine:
        assert len({r["version"] for r in releases[name]}) == len(releases[name])
        assert [r["upload_time"] for r in releases[name]] == sorted(r["upload_time"] for r in releases[name])
    uploaded = {name: {r["version"]: r["upload_time"] for r in releases[name]} for name in engine}
    for point in POINTS:
        cutoff = series_points.utc(point["engine_cutoff"])
        requirements = [Requirement(line) for line in evidence["requires"][point["version"]]]
        assert sorted(r.name for r in requirements) == sorted(engine)
        deviation = point.get("engine_rule_deviation", {})
        for requirement in requirements:
            there = [
                r["version"]
                for r in releases[requirement.name]
                if not r["yanked"] and series_points.utc(r["upload_time"]) <= cutoff and requirement.specifier.contains(r["version"])
            ]
            chosen = max(there, key=Version)
            if requirement.name == deviation.get("package"):
                assert chosen == deviation["rule"], point["version"]
                runs = point["engine"][requirement.name]
                assert uploaded[requirement.name][runs] == deviation["runs_upload_time"], point["version"]
            else:
                assert chosen == point["engine"][requirement.name], (point["version"], requirement.name, chosen)
    # The record holds only releases its "covers" names: each meets the
    # lowest floor a point's requirement sets and arrived by the last cutoff.
    # That it holds all of them rests on the fetch its "source" names.
    last = max(series_points.utc(point["engine_cutoff"]) for point in POINTS)
    for name in engine:
        floors = [
            Version(spec.version)
            for lines in evidence["requires"].values()
            for line in lines
            if Requirement(line).name == name
            for spec in Requirement(line).specifier
            if spec.operator == ">="
        ]
        assert all(Version(r["version"]) >= min(floors) and series_points.utc(r["upload_time"]) <= last for r in releases[name])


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


@settings(deadline=None)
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


FIRST_POINT_EVIDENCE = ROOT / series_wheels.EARLIER_RECORD


def test_the_first_point_is_the_first_release_that_certifies_the_measured_file():
    """envs/series-first-point.json holds every 2.x release uploaded before
    point 1: the uploads snapshot's, which start where PyPI's first 2.x
    release does. Each names point 1's default dataset and certifies no
    hash, so a point's stamp would refuse it; point 1 certifies the measured
    file's sha256. No 2.x release below point 1 came after it. Each
    release's commit, the inferred source of its wheel, came before its
    upload and after the previous release's commit, and the record's commit
    for point 1 names and certifies what points.json read from its wheel.
    points.json and the README give that reason."""
    evidence = json.loads(FIRST_POINT_EVIDENCE.read_text())
    earlier, first = evidence["releases"], POINTS[0]
    utc = series_points.utc
    before = [e for e in UPLOADS if utc(e["upload_time"]) < utc(first["upload_time"])]
    before.sort(key=lambda e: key(e["version"]))
    assert earlier and [r["version"] for r in earlier] == [e["version"] for e in before]
    assert all(key(r["version"]) < key(first["version"]) for r in earlier)
    assert not [e for e in UPLOADS if key(e["version"]) < key(first["version"]) and e not in before]
    (start,) = re.findall(r"uploaded on or after (\d{4}-\d\d-\d\d)$", series_points.load_json(series_points.UPLOADS)["covers"])
    assert (
        f"uploads.json starts at {start}, and PyPI's release list (https://pypi.org/pypi/policyengine-us/json, fetched "
        in evidence["covers"]
    )
    assert evidence["covers"].endswith("shows no 2.x release uploaded before then, so these are every 2.x release uploaded before point 1.")
    commits = [*earlier, evidence["first_point"]]
    uploads = [r["upload_time"] for r in earlier] + [first["upload_time"]]
    assert all(utc(r["committed"]) < utc(uploaded) for r, uploaded in zip(commits, uploads))
    assert all(utc(a["committed"]) < utc(b["committed"]) for a, b in zip(commits, commits[1:]))
    assert "committed is that commit's committer date" in evidence["commit"]
    for release, entry in zip(earlier, before):
        assert set(release) == {"version", "upload_time", "commit", "committed", "wheel", *series_wheels.EARLIER_FIELDS}
        assert release["upload_time"] == entry["upload_time"] and not entry["yanked"], release["version"]
        assert release["default_dataset"] == first["default_dataset"], release["version"]
        assert release["default_dataset_sha256"] is None, release["version"]
        assert re.fullmatch(r"[0-9a-f]{40}", release["commit"]) and re.fullmatch(r"[0-9a-f]{64}", release["wheel"]["sha256"])
        assert release["wheel"]["filename"] == f"policyengine_us-{release['version']}-py3-none-any.whl"
    record = evidence["first_point"]
    assert record["version"] == first["version"] == series_points.FIRST_POINT
    assert {field: record[field] for field in series_wheels.EARLIER_FIELDS} == {field: first[field] for field in series_wheels.EARLIER_FIELDS}
    assert first["default_dataset_sha256"] == measure.DATASET_SHA256
    assert len({r["commit"] for r in earlier} | {record["commit"]}) == len(earlier) + 1
    assert "https://api.github.com/repos/PolicyEngine/policyengine-us/contents/" in evidence["source"]
    assert "https://pypi.org/pypi/policyengine-us/<version>/json, fetched " in evidence["source"]
    assert "inferred" in evidence["commit"]
    reason = "the first 2.x release that certifies the measured file's sha256"
    assert first["why"].startswith(f"{reason};") and first["version"].startswith("2.")
    assert evidence["description"].startswith(f"The 2.x policyengine-us releases uploaded before series point 1, {first['version']},")
    assert evidence["description"].endswith(f"{first['version']} is the first 2.x release that certifies it.")
    readme = " ".join(series_section().split())
    assert (
        f"The 2.x releases before {first['version']} name the same default dataset but certify no hash, so a point's "
        f"stamp would refuse them (`{FIRST_POINT_EVIDENCE.relative_to(ROOT).as_posix()}`)." in readme
    )
    assert all(r["version"].startswith("2.") for r in earlier)


def comment_above(source: str, name: str) -> str:
    """The comment lines just above a module's ``name = ...`` line, joined."""
    lines = source.splitlines()
    (index,) = [i for i, line in enumerate(lines) if line.startswith(f"{name} = ")]
    above = []
    for line in reversed(lines[:index]):
        if not line.startswith("#"):
            break
        above.insert(0, line[1:].strip())
    return " ".join(above)


def test_the_series_code_gives_each_named_point_its_reason():
    """series_points.py's docstring and its comments on FIRST_POINT and
    LAST_POINT give each named point the reason points.json gives it."""
    source = (ROOT / "scripts" / "series_points.py").read_text()
    docstring = " ".join(series_points.__doc__.split())
    first, last = POINTS[0], POINTS[-1]
    first_reason, branch = first["why"].split("; ")
    (last_reason,) = re.findall(r"^(.+) \(envs/head\.txt\)$", last["why"])
    assert f"under each release in ``envs/series/points.json``: {first_reason}, the highest release" in docstring
    assert f"and {last_reason}, when ``envs/head.txt`` chose it." in docstring
    assert f"Point 1, named rather than derived: {first_reason} (DEFAULT_DATASET_SHA256" in comment_above(source, "FIRST_POINT")
    assert f"It is also the {branch}," in comment_above(source, "FIRST_POINT")
    earlier = json.loads(FIRST_POINT_EVIDENCE.read_text())["releases"]
    assert earlier and all(r["default_dataset"] == first["default_dataset"] and r["default_dataset_sha256"] is None for r in earlier)
    assert (
        f"The {first['version'].split('.')[0]}.x releases before it name the same default dataset but no hash, so the "
        f"stamp refuses them ({series_wheels.EARLIER_RECORD})." in comment_above(source, "FIRST_POINT")
    )
    assert f"Point {len(POINTS)}, named rather than derived: the head release, {last_reason}, when envs/head.txt chose it." in comment_above(source, "LAST_POINT")
    assert (first["version"], last["version"]) == (series_points.FIRST_POINT, series_points.LAST_POINT)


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


def test_the_wheel_reader_records_a_release_that_certifies_no_hash():
    """For a release before point 1, the reader takes the default dataset and
    the certified hash, or None when system.py assigns none. A point's facts
    still require the hash."""
    sha = "ef" * 32
    with zipfile.ZipFile(io.BytesIO(made_up_wheel(SYSTEM_PY.format(sha=sha), MEMBERS))) as archive:
        assert series_wheels.default_facts(archive) == {
            "default_dataset": "hf://datasets/policyengine/populace-us/populace_us_2024.h5@rev",
            "default_dataset_sha256": sha,
        }
    no_hash = 'DEFAULT_DATASET = "hf://datasets/policyengine/populace-us/populace_us_2024.h5@rev"\n'
    with zipfile.ZipFile(io.BytesIO(made_up_wheel(no_hash, MEMBERS))) as archive:
        assert series_wheels.default_facts(archive)["default_dataset_sha256"] is None
        with pytest.raises(ValueError):
            series_wheels.wheel_facts(archive, ["snap"])
    twice = no_hash + 'DEFAULT_DATASET_SHA256 = "a"\nDEFAULT_DATASET_SHA256 = "b"\n'
    with zipfile.ZipFile(io.BytesIO(made_up_wheel(twice, MEMBERS))) as archive:
        with pytest.raises(ValueError):
            series_wheels.default_facts(archive)
    release = {"version": "2.0.0", "default_dataset": "hf://x", "default_dataset_sha256": None}
    assert series_wheels.differences(release, dict(release), series_wheels.EARLIER_FIELDS) == []
    assert len(series_wheels.differences(release, {**release, "default_dataset_sha256": sha}, series_wheels.EARLIER_FIELDS)) == 1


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


def test_the_wheel_reader_reads_only_the_recorded_wheel(monkeypatch):
    """series_wheels.py reads a release only from the wheel its record names:
    when PyPI publishes another file name or sha256, it refuses before it
    fetches a byte. Each record before point 1 and each point names one wheel
    for its release. Run the script to check them against PyPI."""
    data = made_up_wheel('DEFAULT_DATASET = "hf://x"\n', MEMBERS)
    fetched = []

    def serve(url):
        def fetch(start, end):
            fetched.append(url)
            return data[start : end + 1]

        return fetch

    monkeypatch.setattr(series_wheels, "http_range", serve)
    evidence = json.loads(FIRST_POINT_EVIDENCE.read_text())["releases"]
    for release in [*evidence, *POINTS]:
        wheel = release["wheel"]
        assert wheel["filename"] == f"policyengine_us-{release['version']}-py3-none-any.whl"
        for published in (
            {**wheel, "sha256": "0" * 64},
            {**wheel, "filename": wheel["filename"].replace("py3-none", "py2.py3-none")},
        ):
            monkeypatch.setattr(series_wheels, "pypi_wheel", lambda version, published=published: {**published, "url": "u", "size": len(data)})
            with pytest.raises(ValueError, match="not the recorded wheel"):
                series_wheels.read_point(release, None)
    assert not fetched
    release = evidence[0]
    monkeypatch.setattr(series_wheels, "pypi_wheel", lambda version: {**release["wheel"], "url": "u", "size": len(data)})
    facts, reader = series_wheels.read_point(release, None)
    assert facts == {"default_dataset": "hf://x", "default_dataset_sha256": None} and fetched and reader.fetched
    assert len({r["wheel"]["sha256"] for r in [*evidence, *POINTS]}) == len(evidence) + len(POINTS)


def serve_from(answers: dict[str, bytes]):
    """A get(url, raw=False) that answers from a dict, and the list of what it
    was asked."""
    asked = []

    def get(url: str, raw: bool = False) -> bytes:
        asked.append((url, raw))
        return answers[url]

    return get, asked


def github_commit(release: dict, message: str = series_wheels.RELEASE_COMMIT, version: str | None = None, behind: int = 0, system: str | None = None) -> dict[str, bytes]:
    """Made-up GitHub answers for one recorded commit, at the four URLs
    series_wheels.commit_facts reads, that hold what the record says unless
    told otherwise."""
    commit = release["commit"]
    if system is None:
        system = f'DEFAULT_DATASET = "{release["default_dataset"]}"\n'
        if release["default_dataset_sha256"]:
            system += f'DEFAULT_DATASET_SHA256 = (\n    "{release["default_dataset_sha256"]}"\n)\n'
    return {
        f"{series_wheels.GITHUB}/commits/{commit}": json.dumps(
            {"commit": {"message": f"{message}\n\nA body.", "committer": {"date": release["committed"]}}}
        ).encode(),
        f"{series_wheels.GITHUB}/contents/pyproject.toml?ref={commit}": (
            f'[project]\nname = "policyengine-us"\nversion = "{version or release["version"]}"\n'
        ).encode(),
        f"{series_wheels.GITHUB}/compare/{commit}...main": json.dumps({"status": "diverged" if behind else "ahead", "behind_by": behind}).encode(),
        f"{series_wheels.GITHUB}/contents/{series_wheels.SYSTEM}?ref={commit}": system.encode(),
    }


def test_the_commit_check_reads_what_github_holds_for_each_recorded_commit():
    """series_wheels.py reads each commit envs/series-first-point.json names
    from GitHub: the first line of its message, its committer date, the
    version in its pyproject.toml, whether main holds it, and the default
    dataset and hash its system.py gives. It names a commit that differs from
    its record in any of them. The record's commit note names the same URLs.
    Here GitHub is made up to hold what the records say; run the script to
    read it."""
    evidence = json.loads(FIRST_POINT_EVIDENCE.read_text())
    for release in [*evidence["releases"], evidence["first_point"]]:
        get, asked = serve_from(github_commit(release))
        facts = series_wheels.commit_facts(release["commit"], get)
        assert series_wheels.commit_differences(release, facts) == [], release["version"]
        assert [raw for _, raw in asked] == [False, True, False, True]
    release = evidence["releases"][3]
    for answers, field in (
        (github_commit(release, message="Merge pull request #1 from a branch"), "message"),
        (github_commit({**release, "committed": "2026-09-12T21:59:36Z"}), "committed"),
        (github_commit(release, version="2.0.4"), "version"),
        (github_commit(release, behind=3), "on_main"),
        (github_commit(release, system=f'DEFAULT_DATASET = "{release["default_dataset"]}"\nDEFAULT_DATASET_SHA256 = "{"ab" * 32}"\n'), "default_dataset_sha256"),
        (github_commit(release, system='DEFAULT_DATASET = "hf://another"\n'), "default_dataset"),
    ):
        facts = series_wheels.commit_facts(release["commit"], serve_from(answers)[0])
        (found,) = series_wheels.commit_differences(release, facts)
        assert found.startswith(f"{release['version']}: commit {release['commit']} has {field} "), found
    note = evidence["commit"]
    assert series_wheels.GITHUB == "https://api.github.com/repos/PolicyEngine/policyengine-us"
    for url in (f"{series_wheels.GITHUB}/commits/<commit>", "contents/<path>?ref=<commit>", "compare/<commit>...main"):
        assert url in note, url
    assert f'Each commit is the "{series_wheels.RELEASE_COMMIT}" commit on main whose pyproject.toml carries the release\'s version' in note


class MadeUpRead:
    """The counts series_wheels.read_point returns beside a wheel's facts."""

    fetched, size, requests = 1, 2, 1


def test_the_wheel_checker_compares_every_record_with_what_it_reads(tmp_path, monkeypatch, capsys):
    """series_wheels.py's command reads every point's wheel, each recorded
    commit against its record as it stands, and the wheel of each release
    before point 1, and exits 1 naming each difference. --write writes what
    the wheels hold into both records, and still exits 1 for a commit, since
    the record names the commit. Here the reads give back the records, then
    one change at a time."""
    for name in (series_points.POINTS, series_wheels.EARLIER_RECORD):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, tmp_path / name)
    monkeypatch.setattr(series_points, "ROOT", tmp_path)
    evidence = json.loads(FIRST_POINT_EVIDENCE.read_text())
    recorded = [*evidence["releases"], evidence["first_point"]]
    wheels = {p["version"]: {f: p[f] for f in series_wheels.FIELDS} for p in POINTS}
    wheels |= {r["version"]: {f: r[f] for f in series_wheels.EARLIER_FIELDS} for r in evidence["releases"]}
    commits = {
        r["commit"]: {
            "message": series_wheels.RELEASE_COMMIT,
            "committed": r["committed"],
            "version": r["version"],
            "on_main": True,
            **{f: r[f] for f in series_wheels.EARLIER_FIELDS},
        }
        for r in recorded
    }
    read, asked = [], []

    def read_point(point, variables):
        read.append((point["version"], variables is None))
        return dict(wheels[point["version"]]), MadeUpRead()

    def commit_facts(commit, get=None):
        asked.append(commit)
        return dict(commits[commit])

    monkeypatch.setattr(series_wheels, "read_point", read_point)
    monkeypatch.setattr(series_wheels, "commit_facts", commit_facts)
    files = (tmp_path / series_points.POINTS, tmp_path / series_wheels.EARLIER_RECORD)
    before = [path.read_bytes() for path in files]
    assert series_wheels.main([]) == 0
    assert read == [(v, False) for v in VERSIONS] + [(r["version"], True) for r in evidence["releases"]]
    assert asked == [r["commit"] for r in recorded]
    assert series_wheels.main(["--write"]) == 0 and [path.read_bytes() for path in files] == before
    capsys.readouterr()
    earlier, third = evidence["releases"][-2], evidence["releases"][3]
    for spoil, named in (
        (lambda: wheels[earlier["version"]].update(default_dataset_sha256="ab" * 32), f"{earlier['version']}: the record has default_dataset_sha256 None"),
        (lambda: wheels[VERSIONS[4]].update(panel_variables_missing=["snap"]), f"{VERSIONS[4]}: the record has panel_variables_missing []"),
        (lambda: commits[third["commit"]].update(committed="2026-09-12T21:59:36Z"), f"{third['version']}: commit {third['commit']} has committed"),
        (lambda: commits[evidence["first_point"]["commit"]].update(default_dataset_sha256=None), f"{series_points.FIRST_POINT}: commit "),
    ):
        saved = copy.deepcopy((wheels, commits))
        spoil()
        assert series_wheels.main([]) == 1
        assert named in capsys.readouterr().err, named
        wheels, commits = saved
    wheels[earlier["version"]]["default_dataset_sha256"] = "ab" * 32
    assert series_wheels.main(["--write"]) == 0
    written = json.loads(files[1].read_text())["releases"][-2]
    assert written["version"] == earlier["version"] and written["default_dataset_sha256"] == "ab" * 32
    commits[third["commit"]]["on_main"] = False
    assert series_wheels.main(["--write"]) == 1
    assert f"{third['version']}: commit {third['commit']} has on_main False" in capsys.readouterr().err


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


def test_the_combiner_checks_the_panel_it_is_given():
    """Points that all lack the same row are alike, so only the panel finds
    the gap. The made-up points above pass no panel; the command passes
    measure's (:func:`series_combine.panel_shapes`)."""
    points = fake_points(2)
    measured = {point["version"]: fake_files(point, [(2024, "a_total", "usd", 1.0)]) for point in points}
    series_combine.combine(points, measured, PINNED_FAKE)
    a_total = {(2024, "a_total"): ("a_total", "sum", "usd")}
    series_combine.combine(points, measured, PINNED_FAKE, a_total)
    for panel, refusal in (
        ({**a_total, (2024, "b_total"): ("b_total", "sum", "usd")}, "lacks 2024 b_total"),
        ({**a_total, (2026, "a_total"): ("a_total", "sum", "usd")}, "lacks 2026 a_total"),
        ({(2024, "b_total"): ("b_total", "sum", "usd")}, "2024 a_total is not a panel row"),
        ({(2024, "a_total"): ("a_total", "sum", "people")}, "2024 a_total has another variable, kind or unit"),
        ({(2024, "a_total"): ("b", "sum", "usd")}, "2024 a_total has another variable, kind or unit"),
        ({(2024, "a_total"): ("a_total", "count_positive", "usd")}, "2024 a_total has another variable, kind or unit"),
    ):
        with pytest.raises(ValueError, match=refusal):
            series_combine.combine(points, measured, PINNED_FAKE, panel)
    assert series_combine.panel_shapes() == {
        (period, metric_id): (variable, kind, unit)
        for period in measure.PERIODS
        for metric_id, variable, kind, unit in measure.PANEL
    }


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
        ("wrong period", "expected panel period"),
        ("mixed runs", "different workflow runs"),
        ("mixed code", "different or missing code hashes"),
    ),
)
def test_the_combiner_command_refuses_a_mislabelled_panel_or_mixed_point_files(tmp_path, change, message):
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
        path = folder / VERSIONS[-1] / "panel-2026.json"
        panel = json.loads(path.read_text())
        panel["period"] = 2024
        path.write_text(json.dumps(panel))
    done = run_combiner(folder, out)
    assert done.returncode != 0
    assert message in done.stderr
    assert not out.exists()


def restamp(folder: Path, versions, **stamp) -> None:
    """Replace keys of these points' environment.json."""
    for version in versions:
        path = folder / version / "environment.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **stamp}))


@pytest.mark.parametrize("versions", (VERSIONS, VERSIONS[-1:]), ids=("every point", "one point"))
@pytest.mark.parametrize(
    ("stamp", "message"),
    (
        pytest.param({"run": run_identity({})}, "points that name no workflow run: ", id="measured outside Actions"),
        pytest.param({"run": {"github_repository": provenance.REPOSITORY}}, "points that name no workflow run: ", id="no run id"),
        pytest.param({"run": {"github_run_id": "1"}}, "points that name no workflow run: ", id="no repository"),
        pytest.param({"run": None}, "points that name no workflow run: ", id="no run stamp"),
        pytest.param({"code_sha256": None}, "different or missing code hashes", id="no code hashes"),
    ),
)
def test_the_combiner_command_refuses_points_with_no_run_or_code_stamp(tmp_path, stamp, message, versions):
    """Points that all lack a stamp agree with each other, so comparing them
    is not enough: each must carry its own."""
    folder, out = tmp_path / "points", tmp_path / "out"
    lay_out_points(folder)
    restamp(folder, versions, **stamp)
    done = run_combiner(folder, out)
    assert done.returncode != 0
    assert message + (", ".join(versions) if message.endswith(": ") else "") in done.stderr
    assert not out.exists()


def test_the_combiner_command_compares_the_repository_and_run_but_not_the_attempt(tmp_path):
    """GitHub can rerun some of a run's jobs, which changes their attempt only."""
    folder, run = tmp_path / "points", {"github_repository": provenance.REPOSITORY, "github_run_id": "1"}
    lay_out_points(folder)
    restamp(folder, VERSIONS, run={**run, "github_run_attempt": "1"})
    restamp(folder, VERSIONS[-1:], run={**run, "github_run_attempt": "2"})
    done = run_combiner(folder, tmp_path / "out")
    assert done.returncode == 0, done.stderr
    restamp(folder, VERSIONS[-1:], run={**run, "github_repository": "another/repository"})
    done = run_combiner(folder, tmp_path / "refused")
    assert done.returncode != 0 and "different workflow runs" in done.stderr
    assert not (tmp_path / "refused").exists()


def test_the_combiner_command_refuses_a_folder_for_no_point(tmp_path):
    lay_out_points(tmp_path / "points")
    (tmp_path / "points" / "9.9.9").mkdir()
    done = run_combiner(tmp_path / "points", tmp_path / "out")
    assert done.returncode != 0 and "9.9.9" in done.stderr


@pytest.mark.parametrize(
    "case", ("no 2026 panel", "no social_security_total", "an extra row", "another variable", "another kind", "another unit")
)
def test_the_combiner_command_refuses_a_panel_incomplete_at_every_point(tmp_path, case):
    """The same gap at every point leaves the points alike. The command checks
    each point against measure.PANEL and measure.PERIODS and refuses before
    it writes a file, so the combine job uploads nothing."""
    lay_out_points(tmp_path / "points")
    for point in POINTS:
        folder = tmp_path / "points" / point["version"]
        if case == "no 2026 panel":
            (folder / "panel-2026.json").unlink()
            continue
        for path in folder.glob("panel-*.json"):
            payload = json.loads(path.read_text())
            if case == "no social_security_total":
                payload["rows"] = [row for row in payload["rows"] if row["id"] != "social_security_total"]
            elif case == "an extra row":
                payload["rows"].append({**payload["rows"][0], "id": "extra_total"})
            elif case == "another variable":
                payload["rows"][0]["variable"] = measure.PANEL[1][1]
            elif case == "another kind":
                (other,) = {kind for _, _, kind, _ in measure.PANEL} - {payload["rows"][0]["kind"]}
                payload["rows"][0]["kind"] = other
            else:
                payload["rows"][0]["unit"] = measure.PEOPLE
            path.write_text(json.dumps(payload))
    done = run_combiner(tmp_path / "points", tmp_path / "out")
    named = {
        "no 2026 panel": f"the panel lacks 2026 {measure.PANEL[0][0]}",
        "no social_security_total": "the panel lacks 2024 social_security_total",
        "an extra row": "2024 extra_total is not a panel row",
        "another variable": f"2024 {measure.PANEL[0][0]} has another variable, kind or unit",
        "another kind": f"2024 {measure.PANEL[0][0]} has another variable, kind or unit",
        "another unit": f"2024 {measure.PANEL[0][0]} has another variable, kind or unit",
    }
    assert done.returncode != 0 and named[case] in done.stderr, done.stderr
    assert not (tmp_path / "out").exists()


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
    assert "scripts/series_core_changes.py" not in kind["code"], "no point's run reads the core changes checker"
    assert series_points.UPLOADS not in kind["code"], "no point's run reads the uploads snapshot"
    assert kind["record"] == "results/series/provenance.json"
    assert kind["folder"] == "results/series"
    assert kind["artifacts"] == {f"series-{v}": (f"results/series/{v}", "**/*") for v in VERSIONS}
    assert "results-series" not in kind["artifacts"], "recording leaves the run's combined artifact alone"
    assert kind["outside_files"] == ("results/series/series.json", "results/series/series.csv", "results/series/series.md")
    assert "outside" not in kind, "no series folder is left out at any depth"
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
    for path in ("scripts/series_combine.py", series_points.UPLOADS, *kind["outside_files"]):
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
    for name in provenance.KINDS["series"]["outside_files"]:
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
    "a file under a combined file's name",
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
        assert not set(provenance.KINDS["series"]["outside_files"]) & set(recorded)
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
        elif change == "a file under a combined file's name":
            (series_folder / "series.json").unlink()
            (series_folder / "series.json").mkdir()
            (series_folder / "series.json" / "extra.csv").write_text("")
            assert provenance.committed("series", root)["results/series/series.json/extra.csv"] is None
        if change in REFUSED:
            with pytest.raises(ValueError):
                provenance.match_artifacts("series", downloaded, root)
            assert provenance.files_differ_from_record("series", root), change
        else:
            assert provenance.match_artifacts("series", downloaded, root) == recorded
            assert provenance.files_differ_from_record("series", root) == []


RECORD_RECIPE = ["python scripts/provenance.py record series --run <run id>"]

# The README's recipe before round 2 of #6. Run as pasted, it went on after a
# failed download and removed results/series before anything had checked the
# run. The tests below keep it as a control: their harness must catch it.
EARLIER_RECORD_RECIPE = [
    "rm -rf out/series-run",
    "gh run download <run id> -R PolicyEngine/us-model-version-drift -D out/series-run",
    "rm -rf results/series && mkdir -p results/series",
    'for dir in out/series-run/series-*; do cp -R "$dir" "results/series/${dir#out/series-run/series-}"; done',
    "python scripts/provenance.py record series --run <run id>",
    "python scripts/series_combine.py results/series --out results/series",
]

# A stand-in for gh: ``run download`` copies the artifacts prepared under
# $FAKE_GH_ARTIFACTS (one folder each, laid out as gh lays them out), with
# ``-n`` for one artifact or without it for all; ``api`` answers the two
# requests run_facts makes. $FAKE_GH_FAIL=download makes every download exit
# 23; $FAKE_GH_CONCLUSION sets the run's conclusion.
FAKE_GH = r"""
import json
import os
import shutil
import sys
from pathlib import Path

args = sys.argv[1:]
prepared = Path(os.environ["FAKE_GH_ARTIFACTS"])
if args[:2] == ["run", "download"]:
    if os.environ.get("FAKE_GH_FAIL") == "download":
        print("fake gh: the download failed", file=sys.stderr)
        sys.exit(23)
    options = dict(zip(args[3::2], args[4::2]))
    dest = Path(options["-D"])
    names = [options["-n"]] if "-n" in options else sorted(p.name for p in prepared.iterdir())
    for name in names:
        if not (prepared / name).is_dir():
            print(f"fake gh: no artifact {name}", file=sys.stderr)
            sys.exit(1)
        shutil.copytree(prepared / name, dest if "-n" in options else dest / name, dirs_exist_ok=True)
    sys.exit(0)
if args[:1] == ["api"]:
    if args[1].endswith("/jobs?per_page=100"):
        print(json.dumps({"jobs": [{"completed_at": "2026-11-30T00:10:00Z"}]}))
    else:
        print(json.dumps({
            "conclusion": os.environ.get("FAKE_GH_CONCLUSION", "success"),
            "name": "Series",
            "html_url": "https://github.com/PolicyEngine/us-model-version-drift/actions/runs/0",
            "event": "workflow_dispatch",
            "head_sha": "0" * 40,
            "run_started_at": "2026-11-30T00:00:00Z",
        }))
    sys.exit(0)
print(f"fake gh: unexpected arguments {args}", file=sys.stderr)
sys.exit(2)
"""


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


def scratch_repo(tmp_path: Path) -> Path:
    """A copy of this tree's scripts and envs. The scripts find the repository
    from their own path, so run from the copy they read and write the copy."""
    root = tmp_path / "repo"
    for name in ("scripts", "envs"):
        shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def fake_tools(tmp_path: Path) -> dict[str, str]:
    """An environment whose PATH finds the gh stand-in and this test's Python
    as ``python``."""
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "fake_gh.py").write_text(FAKE_GH)
    for name, target in (("gh", f'"{sys.executable}" "{tools / "fake_gh.py"}"'), ("python", f'"{sys.executable}"')):
        (tools / name).write_text(f"#!/bin/sh\nexec {target} \"$@\"\n")
        (tools / name).chmod(0o755)
    return {**os.environ, "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}"}


def made_up_artifacts(folder: Path, run: int, *, stamped_run: int | None = None) -> dict[str, Path]:
    """A made-up run's artifacts, each point stamped with the commit its job
    checked out, as a job's stamp is, and with ``stamped_run`` as its run id
    if given."""
    downloaded = download_made_up_run(folder, run)
    for path in downloaded.values():
        environment = json.loads((path / "environment.json").read_text())
        environment["run"]["github_sha"] = "0" * 40
        if stamped_run is not None:
            environment["run"]["github_run_id"] = str(stamped_run)
        (path / "environment.json").write_text(json.dumps(environment))
    return downloaded


def run_recipe(lines: list[str], root: Path, env: dict[str, str], run: int) -> subprocess.CompletedProcess:
    """The lines as one pasted block: one shell, without ``-e``, so a failed
    line does not stop the next."""
    script = "\n".join(lines).replace("<run id>", str(run))
    return subprocess.run(["bash", "-c", script], cwd=root, env=env, capture_output=True, text=True)


def snapshot(folder: Path) -> dict[str, bytes | str | None]:
    """Every entry under ``folder`` with its bytes, a link's target, or None
    for a folder."""
    found = {}
    for path in sorted(folder.rglob("*")):
        name = path.relative_to(folder).as_posix()
        if path.is_symlink():
            found[name] = f"link to {os.readlink(path)}"
        elif path.is_file():
            found[name] = path.read_bytes()
        else:
            found[name] = None
    return found


def test_the_readme_record_command_records_the_series_each_time(tmp_path):
    """The README's record command, run as pasted in a copy of this tree with
    a stand-in for gh, twice: once with no results/series and once over a
    recorded one. Each time results/series must hold exactly the run's
    points' files, the record and the combined files the combiner in the
    tree writes from those files, not the copies in the run's results-series
    artifact; and the scratch folder under out/ must be gone."""
    assert readme_block("To record a run") == RECORD_RECIPE
    assert readme_block("After an edit to the combiner") == ["python scripts/series_combine.py results/series --out results/series"]
    # What the README says the record leaves out: the record itself and the
    # combined files, each by its exact path, as the series kind names them.
    kind = provenance.KINDS["series"]
    record_name = Path(kind["record"]).relative_to(kind["folder"]).as_posix()
    left_out = [Path(path).relative_to(kind["folder"]).as_posix() for path in kind["outside_files"]]
    assert (
        f"The record covers every file under `{kind['folder']}`, at any depth, apart from the record "
        f"itself, `{record_name}`, and the combined files "
        + ", ".join(f"`{name}`" for name in left_out[:-1])
        + f" and `{left_out[-1]}`."
    ) in " ".join((ROOT / "README.md").read_text().split())
    assert "out/" in (ROOT / ".gitignore").read_text().splitlines(), "the downloads stay out of git"
    root = scratch_repo(tmp_path)
    env = fake_tools(tmp_path)
    series_folder = root / kind["folder"]
    for run in (1, 2):
        artifacts = tmp_path / f"artifacts-{run}"
        downloaded = made_up_artifacts(artifacts, run)
        done = run_recipe(RECORD_RECIPE, root, {**env, "FAKE_GH_ARTIFACTS": str(artifacts)}, run)
        assert done.returncode == 0, done.stderr
        record = json.loads((root / kind["record"]).read_text())
        assert record["workflow_run"] == run
        recorded = record["files"]
        assert len(recorded) == 4 * len(VERSIONS), run
        assert provenance.match_artifacts("series", downloaded, root) == recorded, "the combined files sit outside the record"
        assert provenance.files_differ_from_record("series", root) == [], run
        folders = {p.relative_to(root).as_posix() for p in series_folder.rglob("*") if p.is_dir()}
        assert folders == {f"results/series/{v}" for v in VERSIONS}, run
        on_disk = {p.relative_to(root).as_posix() for p in series_folder.rglob("*") if p.is_file()}
        assert on_disk == set(recorded) | set(kind["outside_files"]) | {kind["record"]}, run
        assert combined_files_differ(root, recorded, tmp_path / f"rebuilt-{run}") == [], run
        for name in series_combine.FILES:
            assert not (series_folder / name).read_text().startswith("run "), "not the run's results-series copy"
        first = json.loads((series_folder / "series.json").read_text())["rows"][0]["values"][0]["value"]
        assert first == made_up_value(1, measure.PERIODS[0], 0) + run, "this run's values"
        assert not list((root / "out").glob("series-record-*")), "the scratch folder goes"
        # A file left in a point's folder by hand goes with the next record.
        (series_folder / VERSIONS[0] / "notes.txt").write_text("")


FAILURES = (
    "the download fails",
    "a point's panel is missing",
    "a point has no environment file",
    "the stamps name another run",
    "GitHub reports the run failed",
)


def record_then_fail(tmp_path: Path, failure: str, recipe: list[str]) -> tuple[Path, dict, subprocess.CompletedProcess]:
    """Record made-up run 1 with the README's command, then run ``recipe``
    for run 2 with ``failure``. Returns the series folder, its entries after
    run 1, and run 2's result."""
    root = scratch_repo(tmp_path)
    env = fake_tools(tmp_path)
    first = tmp_path / "artifacts-1"
    made_up_artifacts(first, 1)
    done = run_recipe(RECORD_RECIPE, root, {**env, "FAKE_GH_ARTIFACTS": str(first)}, 1)
    assert done.returncode == 0, done.stderr
    series_folder = root / provenance.KINDS["series"]["folder"]
    before = snapshot(series_folder)
    second = tmp_path / "artifacts-2"
    downloaded = made_up_artifacts(second, 2, stamped_run=3 if failure == "the stamps name another run" else None)
    failing = {**env, "FAKE_GH_ARTIFACTS": str(second)}
    if failure == "the download fails":
        failing["FAKE_GH_FAIL"] = "download"
    elif failure == "a point's panel is missing":
        (downloaded[f"series-{VERSIONS[-1]}"] / f"panel-{measure.PERIODS[-1]}.json").unlink()
    elif failure == "a point has no environment file":
        (downloaded[f"series-{VERSIONS[0]}"] / "environment.json").unlink()
    elif failure == "GitHub reports the run failed":
        failing["FAKE_GH_CONCLUSION"] = "failure"
    return series_folder, before, run_recipe(recipe, root, failing, 2)


@pytest.mark.parametrize("failure", FAILURES)
def test_a_record_that_fails_leaves_the_series_as_it_was(tmp_path, failure):
    """Each way the README's command can refuse a run, over a recorded series:
    the command fails, and every entry under results/series, the record
    included, is as it was, byte for byte."""
    series_folder, before, done = record_then_fail(tmp_path, failure, RECORD_RECIPE)
    assert done.returncode != 0, failure
    assert snapshot(series_folder) == before, failure
    assert not list((series_folder.parents[1] / "out").glob("series-record-*")), "the scratch folder goes"


def test_the_earlier_recipe_lost_the_series_when_its_download_failed(tmp_path):
    """The control: the README's recipe before round 2 of #6, run the same way
    after the same failed download, removes the recorded series. The harness
    above would catch that recipe."""
    series_folder, before, _ = record_then_fail(tmp_path, "the download fails", EARLIER_RECORD_RECIPE)
    assert snapshot(series_folder) != before
    assert not (series_folder / "provenance.json").exists()


@pytest.mark.parametrize("stop", [OSError, KeyboardInterrupt])
def test_record_series_puts_the_series_back_when_the_swap_fails(tmp_path, monkeypatch, stop):
    """The swap is two renames: the committed series out of the way, into a
    holding folder under out/, then the new copy in. If the second fails or
    is interrupted, the series goes back from that folder, and nothing is
    left under out/."""
    root = tmp_path / "repo"
    artifacts = tmp_path / "artifacts"
    made_up_artifacts(artifacts, 2)
    old = root / provenance.KINDS["series"]["folder"]
    (old / VERSIONS[0]).mkdir(parents=True)
    (old / VERSIONS[0] / "environment.json").write_text("{}")
    (old / "provenance.json").write_text("{}")
    before = snapshot(old)

    def download(run, names, dest):
        for name in names:
            shutil.copytree(artifacts / name, dest / name)
        return {name: dest / name for name in names}

    monkeypatch.setattr(provenance, "download", download)
    monkeypatch.setattr(provenance, "run_facts", lambda run: {"workflow_run": run})
    renames = []
    rename = Path.rename

    def failing_rename(self, target):
        renames.append(self)
        if len(renames) == 2:
            raise stop("the second rename fails")
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", failing_rename)
    with pytest.raises(stop, match="the second rename fails"):
        provenance.record_series(2, root)
    assert len(renames) == 3, "the first rename, the one that fails, and the one that undoes the first"
    assert snapshot(old) == before
    assert list((root / "out").iterdir()) == [], "nothing is left under out/ once the series is back"


@pytest.mark.parametrize("stop", [OSError, KeyboardInterrupt])
def test_record_series_keeps_the_series_when_it_cannot_go_back(tmp_path, monkeypatch, stop):
    """If the undo fails too, a permission error or a second interrupt, the
    committed series stays under out/, outside the scratch folder's cleanup,
    and the error names where."""
    root = tmp_path / "repo"
    artifacts = tmp_path / "artifacts"
    made_up_artifacts(artifacts, 2)
    old = root / provenance.KINDS["series"]["folder"]
    (old / VERSIONS[0]).mkdir(parents=True)
    (old / VERSIONS[0] / "environment.json").write_text("{}")
    (old / "provenance.json").write_text("{}")
    before = snapshot(old)

    def download(run, names, dest):
        for name in names:
            shutil.copytree(artifacts / name, dest / name)
        return {name: dest / name for name in names}

    monkeypatch.setattr(provenance, "download", download)
    monkeypatch.setattr(provenance, "run_facts", lambda run: {"workflow_run": run})
    renames = []
    rename = Path.rename

    def failing_rename(self, target):
        renames.append(self)
        if len(renames) >= 2:
            raise stop(f"rename {len(renames)} fails")
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", failing_rename)
    # BaseException, so a regression that lets the interrupt out fails this
    # test instead of stopping the pytest session.
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.setattr(Path, "rename", rename)
    assert isinstance(caught.value, OSError), repr(caught.value)
    assert f"the swap stopped ({stop.__name__}: rename 2 fails)" in str(caught.value)
    assert len(renames) == 3
    assert isinstance(caught.value.__cause__, stop)
    kept = Path(str(caught.value).rsplit("it was kept at ", 1)[1])
    assert kept.parent.parent == root / "out" and kept.parent.name.startswith("series-previous-")
    assert not old.exists()
    assert snapshot(kept) == before


def test_record_series_cleans_up_when_an_interrupt_follows_the_undo(tmp_path, monkeypatch):
    """The second rename fails and the undo completes, then an interrupt
    arrives: the series is back and its empty holding folder is removed."""
    root = tmp_path / "repo"
    artifacts = tmp_path / "artifacts"
    made_up_artifacts(artifacts, 2)
    old = root / provenance.KINDS["series"]["folder"]
    (old / VERSIONS[0]).mkdir(parents=True)
    (old / VERSIONS[0] / "environment.json").write_text("{}")
    before = snapshot(old)

    def download(run, names, dest):
        for name in names:
            shutil.copytree(artifacts / name, dest / name)
        return {name: dest / name for name in names}

    monkeypatch.setattr(provenance, "download", download)
    monkeypatch.setattr(provenance, "run_facts", lambda run: {"workflow_run": run})
    renames = []
    rename = Path.rename

    def rename_then_stop(self, target):
        renames.append(self)
        if len(renames) == 2:
            raise OSError("the second rename fails")
        moved = rename(self, target)
        if len(renames) == 3:
            raise KeyboardInterrupt("after the undo")
        return moved

    monkeypatch.setattr(Path, "rename", rename_then_stop)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.setattr(Path, "rename", rename)
    assert isinstance(caught.value, KeyboardInterrupt), repr(caught.value)
    assert snapshot(old) == before
    assert list((root / "out").iterdir()) == []


def old_series_and_fake_run(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    """A repository root with a committed series of two files, and a stand-in
    for the download and GitHub's run facts that serves made-up run 2.
    Returns the root and the committed series folder."""
    root = tmp_path / "repo"
    artifacts = tmp_path / "artifacts"
    made_up_artifacts(artifacts, 2)
    old = root / provenance.KINDS["series"]["folder"]
    (old / VERSIONS[0]).mkdir(parents=True)
    (old / VERSIONS[0] / "environment.json").write_text("{}")
    (old / "provenance.json").write_text("{}")

    def download(run, names, dest):
        for name in names:
            shutil.copytree(artifacts / name, dest / name)
        return {name: dest / name for name in names}

    monkeypatch.setattr(provenance, "download", download)
    monkeypatch.setattr(provenance, "run_facts", lambda run: {"workflow_run": run})
    return root, old


def kept_series(root: Path) -> list[Path]:
    """Every replaced series held under out/."""
    return sorted((root / "out").glob("series-previous-*/series"))


def test_record_series_keeps_the_replaced_series_under_out(tmp_path, monkeypatch, capsys):
    """A record that succeeds moves the old series into a folder of its own
    under out/ and leaves it there, whole, and stderr names the folder. The
    scratch folder goes."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    provenance.record_series(2, root)
    [kept] = kept_series(root)
    assert snapshot(kept) == before
    assert json.loads((old / "provenance.json").read_text())["workflow_run"] == 2
    assert f"the series this record replaced is at {kept}; this command deletes nothing there" in capsys.readouterr().err
    assert [p.name for p in (root / "out").iterdir()] == [kept.parent.name]


def test_record_series_leaves_no_holding_folder_on_a_first_record(tmp_path, monkeypatch, capsys):
    """With no committed series there is nothing to hold aside: nothing is
    left under out/ and the record writes nothing to stderr."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    shutil.rmtree(old)
    provenance.record_series(2, root)
    assert (old / "provenance.json").exists()
    assert list((root / "out").iterdir()) == []
    assert capsys.readouterr().err == ""


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores folder permissions")
def test_record_series_keeps_an_old_series_whose_folder_is_read_only(tmp_path, monkeypatch, capsys):
    """Round 4 of #6: a read-only folder inside the old series. Before the
    rework the record exited 0 but left part of the old series under out/
    after a cleanup that ignored errors. Now nothing deletes the old series:
    the record succeeds and all of it stays, byte for byte, where stderr
    says."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    (old / VERSIONS[0] / "panel-2024.json").write_text("[]")
    before = snapshot(old)
    locked = old / VERSIONS[0]
    locked.chmod(0o555)
    try:
        provenance.record_series(2, root)
        [kept] = kept_series(root)
        assert snapshot(kept) == before
        assert f"the series this record replaced is at {kept}" in capsys.readouterr().err
    finally:
        for folder in kept_series(root):
            (folder / VERSIONS[0]).chmod(0o755)


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores folder permissions")
def test_record_series_never_splits_a_read_only_series(tmp_path, monkeypatch):
    """The committed series folder itself read-only. Whether the platform lets
    it move or refuses the first rename, the series stays whole in one place:
    in results/series if the record fails, with nothing held under out/; or in
    the one folder under out/ if it succeeds."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    old.chmod(0o555)
    try:
        try:
            provenance.record_series(2, root)
        except OSError:
            assert snapshot(old) == before
            assert kept_series(root) == []
            assert list((root / "out").iterdir()) == []
        else:
            [kept] = kept_series(root)
            assert snapshot(kept) == before
            assert json.loads((old / "provenance.json").read_text())["workflow_run"] == 2
    finally:
        for folder in [old, *kept_series(root)]:
            if folder.exists() and folder.stat().st_mode & 0o777 == 0o555:
                folder.chmod(0o755)


def test_record_series_names_the_held_series_when_a_probe_fails(tmp_path, monkeypatch):
    """Round 4 of #6: the second rename fails, and checking where things are
    then raises a permission error. The error names both places the committed
    series can be, and it is whole in the folder under out/."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    rename, present = Path.rename, provenance.present
    renames = []

    def failing_rename(self, target):
        renames.append(self)
        if len(renames) == 2:
            raise OSError("the second rename fails")
        return rename(self, target)

    def probe(path):
        if len(renames) >= 2:
            raise PermissionError("no search permission on out/")
        return present(path)

    monkeypatch.setattr(Path, "rename", failing_rename)
    monkeypatch.setattr(provenance, "present", probe)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.setattr(Path, "rename", rename)
    assert isinstance(caught.value, OSError), repr(caught.value)
    message = str(caught.value)
    assert "the swap stopped (OSError: the second rename fails)" in message
    assert "could not be checked (PermissionError: no search permission on out/)" in message
    [kept] = kept_series(root)
    assert message.endswith(f"it was at {old} or kept at {kept}")
    assert snapshot(kept) == before


def test_record_series_keeps_both_copies_when_an_interrupt_follows_the_install(tmp_path, monkeypatch, capsys):
    """An interrupt just after the new copy moves in: the new series stays,
    recorded, the old one stays whole under out/, stderr names where, and the
    interrupt goes on."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    rename = Path.rename
    renames = []

    def rename_then_stop(self, target):
        renames.append(self)
        moved = rename(self, target)
        if len(renames) == 2:
            raise KeyboardInterrupt("after the install")
        return moved

    monkeypatch.setattr(Path, "rename", rename_then_stop)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.setattr(Path, "rename", rename)
    assert isinstance(caught.value, KeyboardInterrupt), repr(caught.value)
    assert len(renames) == 2, "no undo once the new copy is in place"
    assert json.loads((old / "provenance.json").read_text())["workflow_run"] == 2
    [kept] = kept_series(root)
    assert snapshot(kept) == before
    assert f"after the new series was in place; the series it replaced is kept at {kept}" in capsys.readouterr().err


def test_record_series_deletes_nothing_it_holds_aside():
    """The swap and its helpers remove at most an empty folder: no recursive
    or file deletion, so the old series can only move. The one recursive
    removal, of the scratch folder, takes that folder alone, which the
    holding folder is never inside."""
    for function in (provenance.record_series, provenance.swap_in, provenance.remove_if_empty):
        source = inspect.getsource(function)
        for call in ("rmtree", "unlink", "os.remove", "removedirs"):
            assert call not in source, (function.__name__, call)
    source = inspect.getsource(provenance.record_series)
    assert 'tmp = Path(tempfile.mkdtemp(prefix="series-record-", dir=scratch))' in source
    assert 'Path(tempfile.mkdtemp(prefix="series-previous-", dir=scratch))' in source
    assert source.count("discard_scratch(") == 1 and "discard_scratch(tmp)" in source


def test_record_series_names_the_kept_folder_before_the_series_moves(tmp_path, monkeypatch, capsys):
    """The pre-read of #6's rework: stderr names the folder the committed
    series moves to before the first rename, so an interrupt after the swap
    returns, here in the scratch folder's cleanup, cannot leave it unnamed.
    The new series stays in place and the old one whole where named."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    rename = Path.rename
    announced = []

    def watched_rename(self, target):
        if self == old:
            announced.append((target, capsys.readouterr().err))
        return rename(self, target)

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt("in the cleanup")

    monkeypatch.setattr(Path, "rename", watched_rename)
    monkeypatch.setattr(provenance.shutil, "rmtree", interrupted)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert isinstance(caught.value, KeyboardInterrupt), repr(caught.value)
    [(previous, err)] = announced
    assert err == f"if the committed series moves, it goes to {previous}; this command deletes nothing there\n"
    assert json.loads((old / "provenance.json").read_text())["workflow_run"] == 2
    assert kept_series(root) == [previous]
    assert snapshot(previous) == before


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores folder permissions")
def test_a_scratch_folder_that_cannot_go_never_replaces_the_swap_error(tmp_path, monkeypatch, capsys):
    """A real denial in the scratch folder's cleanup, after a swap that fails
    and puts the series back: the swap's error is what the command raises,
    the series is as it was, and stderr names the scratch folder left."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    download = provenance.download
    locked = []

    def download_and_lock(run, names, dest):
        found = download(run, names, dest)
        folder = dest / "locked"
        folder.mkdir()
        (folder / "copy.json").write_text("{}")
        folder.chmod(0o555)
        locked.append(folder)
        return found

    rename = Path.rename
    renames = []

    def failing_rename(self, target):
        renames.append(self)
        if len(renames) == 2:
            raise OSError("the second rename fails")
        return rename(self, target)

    monkeypatch.setattr(provenance, "download", download_and_lock)
    monkeypatch.setattr(Path, "rename", failing_rename)
    try:
        with pytest.raises(BaseException) as caught:
            provenance.record_series(2, root)
    finally:
        monkeypatch.setattr(Path, "rename", rename)
        for folder in locked:
            folder.chmod(0o755)
    assert isinstance(caught.value, OSError) and str(caught.value) == "the second rename fails", repr(caught.value)
    assert snapshot(old) == before
    [left] = (root / "out").glob("series-record-*")
    assert f"the scratch folder {left} is left; it holds only temporary files from this record" in capsys.readouterr().err
    assert kept_series(root) == []


def test_record_series_names_both_places_when_a_completed_undo_cannot_be_checked(tmp_path, monkeypatch):
    """The pre-read of #6's rework: the second rename fails, the undo
    completes and is then interrupted, and checking where the series is
    raises a permission error. The error names both places, never only the
    holding folder, and the series is in fact back."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    rename, present = Path.rename, provenance.present
    renames = []

    def rename_then_stop(self, target):
        renames.append(self)
        if len(renames) == 2:
            raise OSError("the second rename fails")
        moved = rename(self, target)
        if len(renames) == 3:
            raise KeyboardInterrupt("after the undo")
        return moved

    def probe(path):
        if len(renames) >= 3:
            raise PermissionError("no search permission on out/")
        return present(path)

    monkeypatch.setattr(Path, "rename", rename_then_stop)
    monkeypatch.setattr(provenance, "present", probe)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert isinstance(caught.value, OSError), repr(caught.value)
    message = str(caught.value)
    assert "putting the committed series back raised KeyboardInterrupt: after the undo" in message
    [holding] = (root / "out").glob("series-previous-*")
    assert message.endswith(f"it was at {old} or kept at {holding / old.name}")
    assert snapshot(old) == before


def test_record_series_never_claims_a_series_another_record_put_in_place(tmp_path, monkeypatch):
    """The pre-read of #6's rework: a series appears at results/series
    between this record's two renames, as another record's install could
    before the lock kept other records out. This record's copy cannot go
    in, its held series cannot go back over the other, and the error names
    the folder holding it; the other series is untouched."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    rename = Path.rename
    renames = []

    def rename_then_race(self, target):
        renames.append(self)
        moved = rename(self, target)
        if len(renames) == 1:
            old.mkdir()
            (old / "other.json").write_text('"the other record"')
        return moved

    monkeypatch.setattr(Path, "rename", rename_then_race)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert isinstance(caught.value, OSError), repr(caught.value)
    assert len(renames) == 3, "the move aside, the install the other series blocks, and the undo it blocks"
    assert [p.name for p in old.iterdir()] == ["other.json"]
    assert (old / "other.json").read_text() == '"the other record"'
    [kept] = kept_series(root)
    assert str(caught.value).endswith(f"it was kept at {kept}")
    assert snapshot(kept) == before


def test_present_counts_only_a_missing_path_as_absent(tmp_path, monkeypatch):
    """present() reads a missing path, or one under a file, as absent, a
    dangling link as present, and raises on a permission error instead of
    reading it as absence: a real one when not run as root, and one under
    Python 3.14's exists() and is_symlink(), which read it as absence, on
    any interpreter."""
    assert not provenance.present(tmp_path / "missing")
    (tmp_path / "file").write_text("")
    assert not provenance.present(tmp_path / "file" / "below")
    (tmp_path / "dangling").symlink_to(tmp_path / "missing")
    assert provenance.present(tmp_path / "dangling")
    if os.geteuid() != 0:
        locked = tmp_path / "locked"
        (locked / "inside").mkdir(parents=True)
        locked.chmod(0)
        try:
            with pytest.raises(PermissionError):
                provenance.present(locked / "inside")
        finally:
            locked.chmod(0o755)

    denied = tmp_path / "denied" / "inside"
    lstat = Path.lstat

    def denying_lstat(self, *args, **kwargs):
        if self == denied:
            raise PermissionError(13, "Permission denied", str(self))
        return lstat(self, *args, **kwargs)

    monkeypatch.setattr(Path, "lstat", denying_lstat)
    monkeypatch.setattr(Path, "exists", lambda self, *args, **kwargs: False)
    monkeypatch.setattr(Path, "is_symlink", lambda self: False)
    with pytest.raises(PermissionError):
        provenance.present(denied)
    monkeypatch.undo()


def lock_is_held(folder: Path) -> bool:
    """Whether another open of ``folder`` is refused its exclusive flock, as
    a second record's would be."""
    import fcntl

    descriptor = os.open(folder, os.O_RDONLY)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        return False
    finally:
        os.close(descriptor)


def test_record_series_refuses_while_another_record_holds_the_lock(tmp_path, monkeypatch):
    """The second pre-read of #6's rework: with two records at once, one
    could move the committed series out from under the other, and each would
    then name the wrong places. A record holds an exclusive lock on out/
    while it runs. Another refuses before any download, creates nothing
    under out/ and leaves the series as it was; once the lock goes, a record
    runs."""
    import fcntl

    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    download = provenance.download
    downloads = []

    def counted(*args):
        downloads.append(args)
        return download(*args)

    monkeypatch.setattr(provenance, "download", counted)
    (root / "out").mkdir()
    holder = os.open(root / "out", os.O_RDONLY)
    try:
        fcntl.flock(holder, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match=f"the lock on {re.escape(str(root / 'out'))} was held when this record tried to take it"):
            provenance.record_series(2, root)
        assert downloads == []
        assert list((root / "out").iterdir()) == []
        assert snapshot(old) == before
    finally:
        os.close(holder)
    provenance.record_series(2, root)
    assert len(downloads) == 1
    assert json.loads((old / "provenance.json").read_text())["workflow_run"] == 2


def test_record_series_holds_the_lock_through_the_swap_and_the_cleanup(tmp_path, monkeypatch):
    """The lock is held when the committed series moves aside, when the new
    one goes in and while the scratch folder is removed, and it is gone once
    the record returns."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    rename, rmtree = Path.rename, shutil.rmtree
    held = []

    def watched_rename(self, target):
        held.append(("rename", lock_is_held(root / "out")))
        return rename(self, target)

    def watched_rmtree(path, *args, **kwargs):
        held.append(("cleanup", lock_is_held(root / "out")))
        return rmtree(path, *args, **kwargs)

    monkeypatch.setattr(Path, "rename", watched_rename)
    monkeypatch.setattr(provenance.shutil, "rmtree", watched_rmtree)
    provenance.record_series(2, root)
    monkeypatch.undo()
    assert held == [("rename", True), ("rename", True), ("cleanup", True)]
    assert not lock_is_held(root / "out")
    assert json.loads((old / "provenance.json").read_text())["workflow_run"] == 2


def test_record_series_raises_the_install_error_on_a_first_record(tmp_path, monkeypatch, capsys):
    """The second pre-read: with no committed series, the install fails and
    every check after it is denied. Nothing was moved aside, so the
    install's own error is raised, and nothing claims a committed series."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    shutil.rmtree(old)
    present = provenance.present
    renames = []

    def failing_rename(self, target):
        renames.append(self)
        raise OSError("the install fails")

    def probe(path):
        if renames:
            raise PermissionError("no search permission on out/")
        return present(path)

    monkeypatch.setattr(Path, "rename", failing_rename)
    monkeypatch.setattr(provenance, "present", probe)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert isinstance(caught.value, OSError) and str(caught.value) == "the install fails", repr(caught.value)
    assert len(renames) == 1
    assert not old.exists()
    assert "committed series" not in capsys.readouterr().err


def spy_on_downloads_and_renames(monkeypatch) -> list:
    """Record every download and rename the record starts, and stop it
    there: a refused record must start neither."""
    started = []
    download, rename = provenance.download, Path.rename

    def counted_download(*args):
        started.append(("download", args))
        raise AssertionError("a refused record started a download")

    def counted_rename(self, target):
        started.append(("rename", self, target))
        raise AssertionError("a refused record started a rename")

    monkeypatch.setattr(provenance, "download", counted_download)
    monkeypatch.setattr(Path, "rename", counted_rename)
    return started


def test_record_series_refuses_a_linked_out_folder(tmp_path, monkeypatch):
    """The second pre-read: out/ a link to results/series/../stash. Moving
    the committed series cut every path through the link, so the install
    failed and the old series sat whole in results/stash, a place no message
    named. A linked out/ is now refused before any download or rename."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    stash = root / "results" / "stash"
    stash.mkdir()
    (root / "out").symlink_to(Path("results") / "series" / ".." / "stash")
    started = spy_on_downloads_and_renames(monkeypatch)
    with pytest.raises(ValueError, match="is a symbolic link or not a folder"):
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert started == []
    assert snapshot(old) == before
    assert list(stash.iterdir()) == []


@pytest.mark.parametrize("layout", ["results links above the checkout", "results links to another checkout's"])
def test_record_series_refuses_a_linked_results_folder(tmp_path, monkeypatch, layout):
    """The third pre-read: results a link. Pointed above the checkout it can
    put out/ inside the series a record moves; pointed at another
    checkout's results, two records lock different out/ folders while they
    move one series. Either way the record refuses before any download or
    rename, and the other checkout's series is untouched."""
    if layout == "results links above the checkout":
        root = tmp_path / "series"
        root.mkdir()
        (root / "results").symlink_to("..")
        shared = None
    else:
        other, old = old_series_and_fake_run(tmp_path, monkeypatch)
        shared = snapshot(old)
        root = tmp_path / "second-checkout"
        root.mkdir()
        (root / "results").symlink_to(other / "results")
    started = spy_on_downloads_and_renames(monkeypatch)
    with pytest.raises(ValueError, match=f"{re.escape(str(root / 'results'))} is a symbolic link or not a folder"):
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert started == []
    if shared is not None:
        assert snapshot(old) == shared
        assert not (other / "out").exists()


@pytest.mark.parametrize("kind", ["a link", "a file"])
def test_record_series_refuses_a_series_that_is_not_a_real_folder(tmp_path, monkeypatch, kind):
    """The third pre-read: results/series a link to ../saved-series. The
    first rename moved the link, not the series, and the messages named the
    moved link. A link, or anything else that is not a real folder, at
    results/series is now refused before any download or rename, and it and
    what it points to are untouched."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    saved = root / "saved-series"
    old.rename(saved)
    before = snapshot(saved)
    if kind == "a link":
        old.symlink_to(Path("..") / "saved-series")
    else:
        old.write_text("not a folder")
    started = spy_on_downloads_and_renames(monkeypatch)
    with pytest.raises(ValueError, match=f"{re.escape(str(old))} is a symbolic link or not a folder"):
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert started == []
    assert snapshot(saved) == before
    if kind == "a link":
        assert os.readlink(old) == str(Path("..") / "saved-series")
    else:
        assert old.read_text() == "not a folder"
    assert kept_series(root) == []


def test_record_series_works_from_a_canonical_root(tmp_path, monkeypatch, capsys):
    """The third pre-read: a root given through a link that runs through
    results/series, so moving the series cuts it off. The record takes the
    root canonical, so the swap's paths and messages never run through that
    link: the old series is kept, whole, under the checkout's real out/,
    which stderr names."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    via = tmp_path / "via"
    via.symlink_to(Path("repo") / "results" / "series" / ".." / "..")
    assert via.resolve() == root
    provenance.record_series(2, via)
    [kept] = kept_series(root)
    assert snapshot(kept) == before
    err = capsys.readouterr().err
    assert f"if the committed series moves, it goes to {kept}" in err
    assert f"the series this record replaced is at {kept}" in err
    assert str(via) not in err
    assert json.loads((old / "provenance.json").read_text())["workflow_run"] == 2


def test_record_series_moves_nothing_without_a_stderr(tmp_path, monkeypatch):
    """The third pre-read: with sys.stderr None, print() fell back to
    stdout, or wrote nothing, before the series moved. The announcement now
    needs a real stderr: without one nothing is renamed, the series stays
    as it was, and nothing is left under out/."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    renames = []
    rename = Path.rename

    def counted(self, target):
        renames.append(self)
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", counted)
    monkeypatch.setattr(sys, "stderr", None)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert isinstance(caught.value, OSError) and "there is no stderr" in str(caught.value), repr(caught.value)
    assert renames == []
    assert snapshot(old) == before
    assert list((root / "out").iterdir()) == []


def test_record_series_puts_the_series_back_when_the_staged_copy_cannot_be_checked(tmp_path, monkeypatch):
    """The second pre-read: the install fails and checking the staged copy
    is denied. The committed series is known to be in its holding folder,
    so the undo is tried anyway, the series goes back, and the install's
    error is raised."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    rename, present = Path.rename, provenance.present
    renames = []

    def failing_rename(self, target):
        renames.append(self)
        if len(renames) == 2:
            raise OSError("the second rename fails")
        return rename(self, target)

    def probe(path):
        if renames and "series-record-" in str(path):
            raise PermissionError("no search permission on the staged copy")
        return present(path)

    monkeypatch.setattr(Path, "rename", failing_rename)
    monkeypatch.setattr(provenance, "present", probe)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert isinstance(caught.value, OSError) and str(caught.value) == "the second rename fails", repr(caught.value)
    assert len(renames) == 3, "the move aside, the install that fails, and the undo"
    assert snapshot(old) == before
    assert kept_series(root) == []


def test_record_series_never_undoes_over_a_series_that_went_in(tmp_path, monkeypatch):
    """The install happens and is then interrupted, and the staged copy
    cannot be checked, so the undo is tried. It cannot go over the new
    series, which is not empty: the new series stays in place, recorded,
    the old one whole in its holding folder, and the error names that
    folder."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    rename, present = Path.rename, provenance.present
    renames = []

    def rename_then_stop(self, target):
        renames.append(self)
        moved = rename(self, target)
        if len(renames) == 2:
            raise KeyboardInterrupt("after the install")
        return moved

    def probe(path):
        if len(renames) >= 2 and "series-record-" in str(path):
            raise PermissionError("no search permission on the staged copy")
        return present(path)

    monkeypatch.setattr(Path, "rename", rename_then_stop)
    monkeypatch.setattr(provenance, "present", probe)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert isinstance(caught.value, OSError), repr(caught.value)
    assert isinstance(caught.value.__cause__, KeyboardInterrupt)
    assert len(renames) == 3, "the move aside, the install, and the undo the new series refuses"
    [kept] = kept_series(root)
    assert "could not go back" in str(caught.value)
    assert str(caught.value).endswith(f"it was kept at {kept}")
    assert json.loads((old / "provenance.json").read_text())["workflow_run"] == 2
    assert snapshot(kept) == before



class StderrThatTakesPart(io.StringIO):
    """A stderr that takes only the first ten characters of each write and
    says so, as a short write does."""

    def write(self, text):
        return super().write(text[:10])


def test_record_series_moves_nothing_on_a_short_stderr_write(tmp_path, monkeypatch):
    """The fourth pre-read: a stderr that takes only part of the
    announcement. The full line naming the holding folder is the condition
    for the move, so nothing is renamed and the series stays as it was."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    renames = []
    rename = Path.rename

    def counted(self, target):
        renames.append(self)
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", counted)
    monkeypatch.setattr(sys, "stderr", StderrThatTakesPart())
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert isinstance(caught.value, OSError) and "did not report writing all of the line" in str(caught.value), repr(caught.value)
    assert renames == []
    assert snapshot(old) == before
    assert list((root / "out").iterdir()) == []


def test_notes_never_go_to_stdout_without_a_stderr(tmp_path, monkeypatch, capsys):
    """The fourth pre-read: with sys.stderr None, print() sent the left
    scratch folder's line to stdout, ahead of the record's JSON. note() and
    discard_scratch() now write to stderr or nowhere."""
    scratch = tmp_path / "out" / "series-record-x"
    scratch.mkdir(parents=True)
    monkeypatch.setattr(provenance.shutil, "rmtree", lambda *args, **kwargs: None)
    monkeypatch.setattr(sys, "stderr", None)
    provenance.note("a line for stderr")
    provenance.discard_scratch(scratch)
    monkeypatch.undo()
    assert scratch.is_dir()
    assert capsys.readouterr().out == ""

class StderrThatCloses(io.StringIO):
    """A stderr that takes lines until its first flush and then refuses every
    write, as a closed pipe would."""

    def __init__(self):
        super().__init__()
        self.flushed = False

    def flush(self):
        super().flush()
        self.flushed = True

    def write(self, text):
        if self.flushed:
            raise BrokenPipeError("stderr is closed")
        return super().write(text)


@pytest.mark.parametrize("interrupt", [False, True])
def test_a_stderr_that_fails_after_the_announcement_changes_no_outcome(tmp_path, monkeypatch, interrupt):
    """The second pre-read: once the holding folder is named, a stderr that
    fails can no longer replace what happened. A record that succeeds
    returns; an interrupt after the install is what is raised. Either way
    the new series is in place and the old one whole where the announcement
    said."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    err = StderrThatCloses()
    rename = Path.rename
    renames = []

    def rename_then_stop(self, target):
        renames.append(self)
        moved = rename(self, target)
        if interrupt and len(renames) == 2:
            raise KeyboardInterrupt("after the install")
        return moved

    monkeypatch.setattr(sys, "stderr", err)
    monkeypatch.setattr(Path, "rename", rename_then_stop)
    try:
        provenance.record_series(2, root)
    except BaseException as caught:
        outcome = caught
    else:
        outcome = None
    monkeypatch.undo()
    if interrupt:
        assert isinstance(outcome, KeyboardInterrupt), repr(outcome)
    else:
        assert outcome is None, repr(outcome)
    [kept] = kept_series(root)
    assert err.getvalue() == (
        f"if the committed series moves, it goes to {kept}; this command deletes nothing there\n"
    )
    assert snapshot(kept) == before
    assert json.loads((old / "provenance.json").read_text())["workflow_run"] == 2


def test_scratch_cleanup_errors_never_replace_the_swap_error(tmp_path, monkeypatch):
    """The first pre-read: an ordinary error from removing the scratch
    folder, or from checking whether it is left, never replaces the swap's
    error. The swap fails, the series goes back, and the swap's error is
    what the record raises."""
    root, old = old_series_and_fake_run(tmp_path, monkeypatch)
    before = snapshot(old)
    rename, present = Path.rename, provenance.present
    renames = []

    def failing_rename(self, target):
        renames.append(self)
        if len(renames) == 2:
            raise OSError("the second rename fails")
        return rename(self, target)

    def failing_rmtree(*args, **kwargs):
        raise OSError("the scratch folder cannot go")

    def probe(path):
        if path.name.startswith("series-record-"):
            raise RuntimeError("the scratch folder cannot be checked")
        return present(path)

    monkeypatch.setattr(Path, "rename", failing_rename)
    monkeypatch.setattr(provenance.shutil, "rmtree", failing_rmtree)
    monkeypatch.setattr(provenance, "present", probe)
    with pytest.raises(BaseException) as caught:
        provenance.record_series(2, root)
    monkeypatch.undo()
    assert isinstance(caught.value, OSError) and str(caught.value) == "the second rename fails", repr(caught.value)
    assert snapshot(old) == before
    assert kept_series(root) == []


def test_discard_scratch_removes_only_its_own_folder(tmp_path, monkeypatch):
    """The deletion guard reads the source; this runs it. Beside a holding
    folder that keeps an old series, discard_scratch removes the scratch
    folder, recursively, and nothing else."""
    out = tmp_path / "out"
    scratch = out / "series-record-x"
    (scratch / "stage").mkdir(parents=True)
    (scratch / "stage" / "copy.json").write_text("{}")
    held = out / "series-previous-y" / "series"
    held.mkdir(parents=True)
    (held / "provenance.json").write_text('"old"')
    removed = []
    rmtree = shutil.rmtree

    def watched(path, *args, **kwargs):
        removed.append(Path(path))
        return rmtree(path, *args, **kwargs)

    monkeypatch.setattr(provenance.shutil, "rmtree", watched)
    provenance.discard_scratch(scratch)
    monkeypatch.undo()
    assert removed == [scratch]
    assert not scratch.exists()
    assert (held / "provenance.json").read_text() == '"old"'
    assert [p.name for p in out.iterdir()] == ["series-previous-y"]


@pytest.mark.parametrize("kind", ["measure", "score"])
@pytest.mark.parametrize("stamped_run", ["0", "another"])
def test_record_checks_local_stamps_before_any_download(tmp_path, monkeypatch, kind, stamped_run):
    """Measure and Score stamps are committed files under ROOT: stamps naming
    another run stop the record before gh is called at all. The control,
    stamps naming the requested run, reaches the download, so the check reads
    ROOT as it is when main() runs."""
    for path in provenance.KINDS[kind]["stamped"]:
        stamp = json.loads((provenance.ROOT / path).read_text())
        stamp["run"]["github_run_id"] = stamped_run
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(json.dumps(stamp))
    calls = []

    def download(*args):
        calls.append(("download", args))
        raise OSError("the stand-in download stops here")

    monkeypatch.setattr(provenance, "ROOT", tmp_path)
    monkeypatch.setattr(provenance, "download", download)
    monkeypatch.setattr(provenance, "gh_api", lambda *args: calls.append(("gh_api", args)))
    monkeypatch.setattr(sys, "argv", ["provenance.py", "record", kind, "--run", "0"])
    if stamped_run == "0":
        with pytest.raises(SystemExit, match="cannot record run 0: the stand-in download stops here"):
            provenance.main()
        assert [call[0] for call in calls] == ["download"]
    else:
        with pytest.raises(SystemExit, match="cannot record run 0: a result file comes from run another, not 0"):
            provenance.main()
        assert calls == []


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
    for name in kind["outside_files"]:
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
    for name in provenance.KINDS["series"]["outside_files"]:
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


def step_run(workflow: str, name: str) -> list[str]:
    """The commands of the one step called name in a workflow: a one-line
    run, or the lines of a run block without their indent."""
    header = f"      - name: {name}\n"
    assert workflow.count(header) == 1, name
    step = []
    for line in workflow[workflow.index(header) + len(header) :].splitlines():
        if line.startswith("      - ") or (line.strip() and not line.startswith("        ")):
            break
        step.append(line)
    (start,) = [i for i, line in enumerate(step) if line.startswith("        run: ")]
    if step[start] != "        run: |":
        return [step[start][len("        run: ") :]]
    block = []
    for line in step[start + 1 :]:
        if line.strip() and not line.startswith("          "):
            break
        block.append(line[len("          ") :])
    return block


def test_each_point_builds_and_measures_as_a_measure_job_does():
    """The point job's install, lock check and panel commands are Measure's,
    with the point's requirements and lock in place of an environment's, and
    the same uv builds them. Each panel process runs under /usr/bin/time."""
    assert "      POINT: envs/series/${{ matrix.version }}\n" in job("point")

    def as_point(lines: list[str]) -> list[str]:
        return [
            line.replace("envs/${{ matrix.env }}.lock.txt", '"$POINT.lock.txt"')
            .replace("envs/${{ matrix.env }}.txt", '"$POINT.txt"')
            .replace("${{ matrix.env }}", "${{ matrix.version }}")
            for line in lines
        ]

    for name in ("Build the environment", "The environment is the locked one"):
        measured = step_run(MEASURE_WORKFLOW, name)
        assert as_point(measured) != measured, name
        assert step_run(WORKFLOW, name) == as_point(measured), name
    assert set(re.findall(r"--part (\w+)", job("point"))) == {"panel"}
    for period in measure.PERIODS:
        (measured,) = as_point(step_run(MEASURE_WORKFLOW, f"Panel, {period}"))
        run = [line for line in step_run(WORKFLOW, f"Panel, {period}") if "scripts/measure.py" in line]
        assert run == [f"/usr/bin/time -v {measured} || status=$?"], period
    setup = re.search(r"(?m)^      - uses: astral-sh/setup-uv@\S+\n        with:\n          version: \S+\n", MEASURE_WORKFLOW)
    assert setup and setup.group(0) in job("point")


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

# The facts series_wheels.py records for each point, as the README gives them,
# with the points.json fields that record each. Together they cover
# series_wheels.FIELDS, so a new field fails until the README names its fact.
WHEEL_FACTS = {
    "the release's `system.py` certifies the measured file as its default dataset": ("default_dataset", "default_dataset_sha256"),
    "for every panel variable a file in the wheel defines a class of that name": ("panel_variables_missing",),
}


def test_the_wheel_facts_cover_the_fields_series_wheels_records():
    fields = [field for covered in WHEEL_FACTS.values() for field in covered]
    assert sorted(fields) == sorted(series_wheels.FIELDS) and len(set(fields)) == len(fields)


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
        {d["killed_in_inferred"] for d in deviations},
        {d["last_row"] for d in deviations},
        {point["engine"]["policyengine-core"] for point in deviating},
        {d["runs_upload_time"][:10] for d in deviations},
    )
    (rows,), = {len(d["rows_under_rule"]) for d in deviations},
    (rule_period,) = {
        int(re.search(r"--part panel --period (\d+)", (RULE_CORES / f"job-{d['job']}.txt").read_text()).group(1))
        for d in deviations
    }
    (memory,), (swap,) = {d["memory_peak_mib"] for d in deviations}, {d["swap_peak_mib"] for d in deviations}
    utc = series_points.utc
    to_cap = min((utc(d["first_row_printed"]) - utc(d["at_cap"]["sampled"])).total_seconds() for d in deviations)
    (swap_then,) = {round(d["before_last_row"]["swap_mib"] / 1024) for d in deviations}
    to_kill = [(utc(d["killed_at"]) - utc(d["last_row_printed"])).total_seconds() / 60 for d in deviations]
    # "A row prints only once it finishes": measure_panel prints a row after it computes it.
    panel_source = inspect.getsource(measure.measure_panel)
    assert panel_source.index("weighted(sim, variable, period, kind)") < panel_source.index("print(json.dumps(row), flush=True)")
    value_changes = {}
    for point in deviating:
        for version in point["engine_rule_deviation"]["value_changes_between"]:
            value_changes.setdefault(version, []).append(point["version"])
    entry_says = {
        version: series_points.load_json(series_points.POINTS)["core_value_changes"][version]["entry_says"]
        for version in value_changes
    }
    (changed_at,) = [version for version, says in entry_says.items() if says == "changes values"]
    (unless,) = [version for version, says in entry_says.items() if says == "unchanged except one case"]
    (silent,) = [version for version, says in entry_says.items() if says == "names no value change"]
    changed_for = value_changes[changed_at]
    assert value_changes[unless] == [point["version"] for point in deviating]
    (silent_for,) = value_changes[silent]
    # The README's account of each value change, from its changelog entry or,
    # where the entry names no change in value, from the code
    # envs/series-core-changes.json quotes.
    recorded = json.loads(CORE_CHANGES.read_text())["releases"]
    verb, uprates = entry_condition(recorded[changed_at], "changes values").split(" ", 1)
    assert recorded[changed_at]["entry"].startswith("Uprating an input variable ") and verb == "uprates"
    assert recorded[silent]["entry"].startswith("`Variable.clone()` ")
    assert recorded[core]["entry"].startswith("`Simulation.get_branch` no longer copies every cached array into the new branch")
    dropped, _ = clone_account(silent, recorded[silent])
    (forced,) = {json.dumps(point["engine_rule_deviation"]["rule_forced"]) for point in deviating}
    (forced_name, forced_version), = json.loads(forced).items()
    (requirement,) = {
        point["engine_rule_deviation"]["rule_forced_because"][forced_name].split(" requires ", 1)[1].split(";")[0]
        for point in deviating
    }
    pinned_lock = dict(series_points.lock_pins((ROOT / "envs" / "pinned.lock.txt").read_text()))
    # Every step from the last deviating point on changes policyengine-core,
    # the first of them included (2.15.11 to 2.24.4 in the recorded points).
    later = list(zip(POINTS[len(deviating) - 1 :], POINTS[len(deviating) :]))
    assert later[0][0] == deviating[-1] and "engine_rule_deviation" not in later[0][1]
    assert all(a["engine"]["policyengine-core"] != b["engine"]["policyengine-core"] for a, b in later)
    assert all(
        a["engine"]["policyengine-core"] == b["engine"]["policyengine-core"]
        and a["engine"]["spm-calculator"] == b["engine"]["spm-calculator"]
        for a, b in zip(deviating, deviating[1:])
    )
    pinned = pins(ROOT / "envs" / "pinned.txt")
    # The head point: the time, day and version envs/head.txt chose, and the
    # release PyPI published after it that day.
    head_time, head_day, head_version, next_version, next_time = re.search(
        r"The newest policyengine-us on PyPI at (\d\d:\d\d) UTC on (\d{4}-\d\d-\d\d), when this file chose it "
        r"\((\S+), uploaded .*?; PyPI published (\S+) at (\d\d:\d\d) UTC that day\)",
        " ".join(line[1:].strip() for line in (ROOT / "envs" / "head.txt").read_text().splitlines() if line.startswith("#")),
    ).groups()
    head_time += " UTC"
    chosen_at = datetime.fromisoformat(f"{head_day}T{head_time[:5]}:00+00:00")
    assert head_version == last["version"] and key(next_version) > key(head_version) and next_time > head_time[:5]
    assert last["why"] == f"the newest release on PyPI at {head_time} on {head_day} (envs/head.txt)"
    assert series_points.utc(last["upload_time"]) < chosen_at
    fetched = re.search(r"fetched (\S+) ", series_points.load_json(series_points.UPLOADS)["source"]).group(1)
    assert series_points.utc(fetched) < chosen_at
    assert max((e for e in UPLOADS if series_points.utc(e["upload_time"]) < chosen_at), key=lambda e: key(e["version"]))["version"] == head_version
    # The workflow's jobs: the check, one measurement job per point, and the combining job.
    workflow = (ROOT / ".github" / "workflows" / "series.yml").read_text()
    # Every key two spaces in under jobs:, quoted or not, whatever follows
    # its colon on the line.
    jobs = [
        name.strip("'\"")
        for name in re.findall(r"^  ([^\s#][^:\n]*):(?=\s|$)", workflow.split("\njobs:\n", 1)[1], flags=re.M)
    ]
    assert jobs == ["stale", "point", "combine"]
    assert workflow.count("matrix:") == 1 and "matrix:\n        version: ${{ fromJSON(needs.stale.outputs.versions) }}\n" in workflow
    # The point job's strategy holds that one axis and nothing else: no
    # include, exclude or second axis, so it runs one job per point.
    point_job = job("point").splitlines()
    (start,) = [i for i, line in enumerate(point_job) if line == "    strategy:"]
    strategy = []
    for line in point_job[start + 1 :]:
        if line.strip() and not line.startswith("      "):
            break
        strategy.append(line)
    assert [line for line in strategy if line.strip() and not line.lstrip().startswith("#")] == [
        "      fail-fast: false",
        "      matrix:",
        "        version: ${{ fromJSON(needs.stale.outputs.versions) }}",
    ]
    assert workflow.count("strategy:") == 1
    assert all(workflow.count(f"- name: Panel, {period}\n") == 1 for period in measure.PERIODS)
    assert workflow.count("- name: Panel, ") == len(measure.PERIODS)
    # The dataset each point's stamp records.
    (dataset_bytes,) = {json.loads((RESULTS / v / "environment.json").read_text())["dataset"]["bytes"] for v in VERSIONS}
    # The engine rule's window, from each point's upload time and engine cutoff.
    (window,) = {
        series_points.utc(p["engine_cutoff"]) - series_points.utc(p["upload_time"]).replace(microsecond=0) for p in POINTS
    }
    window_minutes, rest = divmod(int(window.total_seconds()), 60)
    assert rest == 0
    for figure in (
        f"under {len(POINTS)} policyengine-us releases, from {first['version']} (uploaded {first['upload_time'][:10]}) "
        f"to {last['version']} (uploaded {last['upload_time'][:10]})",
        f"The rule picks the other {WORDS[len(POINTS) - 2]}: the highest release uploaded before 00:00 UTC on each "
        f"Monday from {series_points.FIRST_MONDAY} to {series_points.LAST_MONDAY}.",
        f"The rule never picks the backport {pinned['policyengine-us']}, the pinned side above.",
        "Every other package keeps its pinned version unless the engine excludes it, and no point's engine excludes one.",
        f"- The first {WORDS[len(deviating)]} points depart from that rule. Under their rule cores, policyengine-core "
        + ", ".join(d["rule"] for d in deviations[:-1])
        + f" and {deviations[-1]['rule']}, the panel ran out of memory on GitHub-hosted runners.",
        f"In Series run [{run}](https://github.com/PolicyEngine/us-model-version-drift/actions/runs/{run}), each "
        f"point's {rule_period} panel process reached its {memory // 1024} GiB memory cap and began paging to swap while it "
        f"computed the first row, `{measure.PANEL[0][0]}`, at least {int(to_cap // 60)} minutes before it printed "
        f"that row. It held about {swap_then} GiB in swap when it printed `{last_row}`, and printed no later row: "
        f"{min(to_kill):.1f} to {max(to_kill):.1f} minutes later, with all {(swap + 1) // 1024} GiB of swap full, "
        f"the kernel killed it. A row prints only once it finishes, so the kill came in the next row, "
        f"`{killed_in}`: inferred from the panel order, not logged.",
        f"So these points run policyengine-core {core}, which PyPI published on {published}, after all "
        f"{WORDS[len(deviating)]} releases.",
        f"the changelog names one change to how core computes a value: from {changed_at}, core "
        f"{verb} an input variable {uprates}, which "
        + " and ".join(changed_for)
        + " would not otherwise get.",
        f"{WORDS[len(value_changes) - 1].capitalize()} more releases can move a value without raising an error, "
        "each only under conditions its entry or its code names.",
        f"For {silent_for}, {silent} also stops core's `Variable.clone` from silently dropping {dropped}; its entry "
        "names what a clone now keeps and the error it no longer raises, but no change in value.",
        "No run has checked whether the panel meets any of these conditions.",
        f"`{CORE_CHANGES.relative_to(ROOT).as_posix()}` records each core release's changelog entry and the files it "
        "changes: the other releases in that range change none of policyengine-core's library code but its Hugging "
        "Face download code, and no requirement but pytest's.",
        f"with the {rows} rows of {rule_period} each rule core finished before the kill and each rule environment: the "
        f"point's lock with the rule's core and {forced_name} {forced_version}, since the rule cores require "
        f"{requirement}. The {core} environments keep the pinned {forced_name} {pinned_lock[forced_name]}. "
        f"`{RULE_CORES.relative_to(ROOT).as_posix()}` keeps each killed job's log, from its build step to the kill.",
        f"Core's changelog says that before {core}, `Simulation.get_branch` copied every cached array into each branch",
        f"Between the rule's cores and {core}, the changelog names one change",
        f"{unless}'s own entry says results are unchanged unless {entry_condition(recorded[unless], 'unchanged except one case')}.",
        "The `Series` workflow measures the " + " and ".join(str(period) for period in measure.PERIODS) + " panel on the same dataset bytes",
        f"and {last['version']}, the newest release on PyPI at {head_time} on {head_day} (`envs/head.txt`). The rule picks",
        f"- The steps among the first {WORDS[len(deviating)]} points change policyengine-us alone. Each later step "
        "mixes changes in policyengine-us, in policyengine-core and,",
        f"at the step from {before['version']} to {after['version']}, in spm-calculator "
        f"({before['engine']['spm-calculator']} to {after['engine']['spm-calculator']})",
        "`scripts/series_wheels.py` reads each release's wheel by HTTP range requests",
        f"Run it to check points.json and `{series_wheels.EARLIER_RECORD}` against PyPI; it also checks each commit "
        f"`{series_wheels.EARLIER_RECORD}` names against GitHub.",
        f"and no requirement but pytest's. `scripts/{Path(series_core_changes.__file__).name}` fetches that record "
        "again from GitHub and PyPI and compares.",
        f"the change from the previous release and the change from {first['version']}. It sets no tolerance",
        f"names the first and last points: {first['version']}, " + first["why"].split("; ")[0] + f", and "
        f"{last['version']}, ",
        f"The {last['version']} lock equals `envs/head.lock.txt`.",
        f"Another test requires the {last['version']} point's panel rows to equal the head environment's exactly.",
        "Every point's job runs again after any change to the code the points run or read: "
        + ", ".join(f"`{path}`" for path in (*series_points.SERIES_CODE[:5], series_points.POINTS))
        + " or a point's requirements or lock in `envs/series`.",
        "An edit to the combiner, `scripts/series_combine.py`, reruns no point: the record holds the points' files only.",
        f"A run that measures takes {len(jobs) - 1 + len(POINTS)} jobs: the check of the series code, {len(POINTS)} "
        f"measurement jobs, one per point, and the combining job. Each measurement job downloads the "
        f"{round(dataset_bytes / 1e6, -1):.0f} MB dataset and measures {'both' if len(measure.PERIODS) == 2 else WORDS[len(measure.PERIODS)]} panel years.",
        f"the newest policyengine-core and spm-calculator it allows among those on PyPI {WORDS[window_minutes]} minutes after its upload.",
        f"records {WORDS[len(WHEEL_FACTS)]} facts in `envs/series/points.json`: " + ", and ".join(WHEEL_FACTS) + ".",
        f"Each point's job checks {'both' if len(WHEEL_FACTS) == 2 else 'all ' + WORDS[len(WHEEL_FACTS)]} facts again at run time",
        f"In the recorded Measure run, the head environment's {WORDS[len(measure.PERIODS)]} panel years took "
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
    source = series_points.load_json(series_points.POINTS)["engine_rule_deviation_source"]
    assert f"On core {core} the {count} rows of 2024 each rule core finished repeat in every digit;" in source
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
        f"{len(versions)} points, combined in [`results/series/series.md`](results/series/series.md), which gives every step."
        in readme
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
        f"(`medicare_part_d_irmaa_total`) goes from $0 to {series_combine.amount(irmaa['values'][versions.index(first_positive)]['value'], 'usd')}."
        in readme
    )
    assert (
        f"Medicare's net value falls {pct(fall24[3])} in 2024 and {pct(fall26[3])} in 2026 at the step from {fall24[0]} to "
        f"{fall24[1]}." in readme
    )
    # People in SPM poverty: one large fall in each year, at the step that changes spm-calculator.
    poverty = {period: rows[(period, "people_in_spm_poverty")] for period in (2024, 2026)}
    drop = {period: max(moves(row), key=lambda m: abs(m[3])) for period, row in poverty.items()}
    assert drop[2024][:2] == drop[2026][:2] and drop[2024][3] < 0 and drop[2026][3] < 0
    spm = [s for s in series["steps"] if any(c["package"] == "spm-calculator" for c in s["changes"])]
    assert [(s["from"], s["to"]) for s in spm] == [drop[2024][:2]]
    assert (
        f"The count of people in SPM poverty (`people_in_spm_poverty`) falls {pct(drop[2024][3])} in 2024 and "
        f"{pct(drop[2026][3])} in 2026 at the step from {drop[2024][0]} to {drop[2024][1]}, the one step that also "
        "changes spm-calculator." in readme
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
    named = {
        (period, metric)
        for period in (2024, 2026)
        for metric in ("medicare_cost_total", "medicaid_total", "people_in_spm_poverty")
    } | {(2024, "medicare_part_d_irmaa_total")}
    others = [(abs(row["cumulative"][-1]["relative_difference"]), key) for key, row in rows.items() if key not in named]
    largest, (period, metric) = max(others)
    bound = math.ceil(largest * 1000) / 10
    assert (
        f"From {versions[0]} to {versions[-1]}, every other row ends within {bound:.1f}% of its value at {versions[0]}, "
        f"and `{metric}` in {period} ends furthest from it. Some rows move further at a point in between." in readme
    )
    assert any(
        abs(c["relative_difference"]) > largest
        for key, row in rows.items() if key not in named
        for c in row["cumulative"] if c["relative_difference"] is not None
    )
    unchanged = [key for key, row in rows.items() if len({v["value"] for v in row["values"]}) == 1]
    assert unchanged == [(2024, "social_security_total")]
    assert "Only 2024 Social Security spending (`social_security_total`) holds the same value at every point." in readme


def series_section() -> str:
    """The README's "Weekly series" section: from its heading to the next
    heading of the same level."""
    text = (ROOT / "README.md").read_text()
    start = text.index("\n## Weekly series\n") + 1
    end = text.find("\n## ", start)
    return text[start : end if end != -1 else len(text)]


# The threshold the README's account of the recorded series states: it
# names every step that changes a row by more than this, and every step that
# takes a row from zero.
STEP_THRESHOLD = 0.05


def test_the_readme_names_every_step_above_its_threshold():
    """Every step that changes a row by more than the stated threshold, and
    every step from zero, has a bullet in the README's account of the recorded
    series that names the row, the step and its change in each year. The
    sentence before the bullets gives both counts."""
    require_recorded()
    series = json.loads((RESULTS / "series.json").read_text())
    text = series_section()
    account = text[text.index("Recorded on ") : text.index("Smaller steps include these:")]
    bullets = [" ".join(part.split()) for part in account.split("\n- ")[1:]]
    large, from_zero = {}, []
    for row in series["rows"]:
        for step in row["steps"]:
            ratio = step["relative_difference"]
            if ratio is None and step["difference"] != 0:
                from_zero.append((row["id"], row["period"], step["from"], step["to"]))
            elif ratio is not None and abs(ratio) > STEP_THRESHOLD:
                large.setdefault((row["id"], step["from"], step["to"]), []).append((row["period"], ratio))
    count = sum(len(years) for years in large.values())
    assert (
        f"{WORDS[count].capitalize()} changes from one point to the next exceed {STEP_THRESHOLD:.0%}, and "
        f"{WORDS[len(from_zero)]} more takes a row from $0:" in " ".join(account.split())
    )
    assert len(bullets) == len(large)
    for (metric, start, end), years in large.items():
        (bullet,) = [b for b in bullets if f"(`{metric}`)" in b and f"at the step from {start} to {end}" in b]
        for period, ratio in years:
            assert f"{abs(ratio) * 100:.1f}% in {period}" in bullet, (metric, period)
            assert ("rises" if ratio > 0 else "falls") in bullet, (metric, period)
    for metric, period, start, end in from_zero:
        assert any(
            f"the {period} " in b and f"(`{metric}`) goes from $0" in b and f"at the step from {start} to {end}" in b
            for b in bullets
        ), (metric, period)


# Names the README's series section quotes that live outside this
# repository, with where they live.
OUTSIDE_NAMES = {
    "Simulation.get_branch": "policyengine-core's Simulation class",
    "Variable.clone": "policyengine-core's Variable class",
    "is_neutralized": "an attribute of policyengine-core's Variable class",
    "update_variable": "policyengine-core's Reform method",
    "system.py": "each policyengine-us wheel's system module",
}


def test_every_name_the_series_section_quotes_exists():
    """Each backticked name in the README's "Weekly series" section, outside
    its code blocks, names something real: a file or folder in the tree, a
    folder git ignores, a recorded combined file, a panel row, the workflow
    or one of its artifacts."""
    section = series_section()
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
        elif name == "out/series-previous-*/series":
            # Where a record holds the series it replaced (swap_in).
            assert "out/" in ignored
            assert 'prefix="series-previous-"' in inspect.getsource(provenance.record_series)
            assert "previous = holding / target.name" in inspect.getsource(provenance.swap_in)
            assert provenance.KINDS["series"]["folder"].endswith("/series")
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
        elif name == Path(provenance.KINDS["series"]["record"]).name:
            assert (ROOT / provenance.KINDS["series"]["record"]).is_file(), name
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
    assert on_disk == set(record["files"]) | {kind["record"]} | set(kind["outside_files"])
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
