"""Synthetic checks only. The managed data stay on the measurement runners."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import compare_bundle as compare  # noqa: E402
import measure_bundle as mb  # noqa: E402


RUN = {
    "github_repository": "PolicyEngine/us-model-version-drift",
    "github_run_id": "1",
    "github_run_attempt": "1",
    "github_sha": "a" * 40,
    "github_ref": "refs/pull/16/merge",
    "github_event_name": "pull_request",
}
REVISION = "cca42770bd724606da0620826112be1a769b1152"


def git_install(monkeypatch, info):
    def distribution(name):
        assert name == "policyengine"

        def read_text(filename):
            assert filename == "direct_url.json"
            return json.dumps({"vcs_info": info}) if info is not None else None

        return SimpleNamespace(read_text=read_text)

    monkeypatch.setattr(mb.metadata, "distribution", distribution)


@pytest.fixture
def results(tmp_path, monkeypatch):
    for key, value in RUN.items():
        monkeypatch.setenv(key.upper(), value)
    git_install(monkeypatch, {"vcs": "git", "commit_id": REVISION})
    for label, pins in mb.BUNDLES.items():
        folder = tmp_path / label
        folder.mkdir()
        (folder / "freeze.txt").write_bytes((ROOT / f"envs/{label}.lock.txt").read_bytes())
        versions = dict(
            line.split("==") for line in (folder / "freeze.txt").read_text().splitlines() if "==" in line
        )
        versions["policyengine"] = pins["policyengine"]
        monkeypatch.setattr(mb.metadata, "version", versions.__getitem__)
        path = tmp_path / pins["file"]
        path.touch()

        def sha256_of(source):
            assert source == path
            return pins["sha256"]

        monkeypatch.setattr(mb.measure, "sha256_of", sha256_of)
        uri = (
            "hf://policyengine/populace-us/releases/microcosm-us-2024-national/"
            f"{pins['build']}/{pins['file']}@{pins['revision']}"
        )
        bundle = {
            "runtime_dataset_source": str(path), "certified_data_build_id": pins["build"],
            "runtime_dataset_revision": pins["revision"], "runtime_dataset_uri": uri,
            "default_dataset_uri": uri, "certified_data_artifact_sha256": pins["sha256"],
            "runtime_dataset_sha256": pins["sha256"], "spm": {}, "legacy_input_renames": {},
        }
        env = mb.environment(label, bundle)
        assert env["run"] == RUN
        if label == "bundle-next":
            assert env["policyengine_git_revision"] == REVISION
        for period in mb.PERIODS:
            rows = [
                {"variable": var, "kind": kind, "value": 0.1 if label == "bundle-api" else 0.15}
                for var, kind, _, _ in mb.metrics(period)
            ]
            mb.measure.write(
                folder / f"panel-{period}.json",
                {**env, "period": period, "rows": rows, "computed_utc": f"2026-12-1{period % 10}T12:00:00Z"},
            )
        if label == "bundle-api":
            reform = {
                "change": {"gov.irs.credits.ctc.amount.base[0].amount": {"2026-01-01.2026-12-31": 3200}},
                "baseline_ctc_amount": 2200,
                "sample_source_sha256": pins["sha256"],
                "sample_salt": "policyengine-compatibility-sample-v1",
                "sample_sha256": "ff895be9fa684954f4e4434dbc98b45768d23e772ada0a113eef72da48cc012d",
                "households": 2000,
                "build_paths": {
                    "derived": {"derive_calls": 2, "forced_veto_calls": 0},
                    "rebuilt": {"derive_calls": 0, "forced_veto_calls": 2},
                },
                "ctc_effects": {
                    "derived": {"households_increased": 4, "weighted_change": 80, "unweighted_change": 40},
                    "rebuilt": {"households_increased": 3, "weighted_change": 60, "unweighted_change": 30},
                },
                "differing_households": 2,
                "differences_by_variable": {"ctc": 1, "income_tax": 1, "household_net_income": 0},
            }
            mb.measure.write(
                folder / "reform.json",
                {**env, "period": 2026, "reform": reform, "computed_utc": "2026-12-18T09:30:00Z"},
            )
    return tmp_path


def test_report(results):
    result = compare.compare(results)
    assert len(result["rows"]) == 13
    report = compare.write(results, result)
    assert "10.0000% | 15.0000% | +5.0000 pp | +50.000%" in report
    assert "`gov.irs.credits.ctc.amount.base[0].amount` changed from $2,200 to $3,200" in report
    assert "4 under default derivation and 3 under forced rebuild" in report
    assert "| CTC | 1 |" in report
    assert "| Federal income tax | 1 |" in report
    assert "| Household net income | 0 |" in report
    assert "| Any output | 2 |" in report
    assert result["computed_utc"] == {"first": "2026-12-14T12:00:00Z", "last": "2026-12-18T09:30:00Z"}
    assert report.startswith("Computed 2026-12-18 (UTC) by workflow run 1, attempt 1.\n")
    for label, pins in mb.BUNDLES.items():
        assert f"- {label}: policyengine {pins['policyengine']}, policyengine-us {pins['policyengine-us']}" in report
        assert f"data build `{pins['build']}` (`{pins['file']}`, sha256 `{pins['sha256']}`)" in report
    with pytest.raises(FileExistsError, match="refusing to replace"):
        compare.write(results, result)
    with pytest.raises(FileExistsError):
        mb.measure.write(results / "bundle-api/reform.json", {})


@pytest.mark.parametrize("key, value, message", [
    ("period", 2024, "2026 CTC reform"),
    ("change", {"other": {mb.CTC_PERIOD: 3200}}, "2026 CTC reform"),
    ("change", {mb.CTC: {"2026": 3200}}, "2026 CTC reform"),
    ("change", {mb.CTC: {mb.CTC_PERIOD: 3000}}, "2026 CTC reform"),
    ("change", None, "2026 CTC reform"),
    ("baseline_ctc_amount", None, "2026 CTC reform"),
    ("baseline_ctc_amount", 2100, "2026 CTC reform"),
    ("households", 1999, "reform sample"),
    ("households", 2000.0, "reform sample"),
    ("households", True, "reform sample"),
    ("sample_salt", None, "reform sample"),
    ("sample_salt", "another", "reform sample"),
    ("sample_sha256", None, "reform sample"),
    ("sample_sha256", "a" * 64, "reform sample"),
    ("sample_source_sha256", None, "reform sample"),
    ("sample_source_sha256", "b" * 64, "reform sample"),
    ("build_paths", None, "build paths"),
    ("ctc_effects", None, "CTC effects"),
])
def test_refuse_wrong_reform(results, key, value, message):
    path = results / "bundle-api/reform.json"
    sample = json.loads(path.read_text())
    record = sample if key == "period" else sample["reform"]
    if value is None:
        del record[key]
    else:
        record[key] = value
    path.write_text(json.dumps(sample))
    with pytest.raises(ValueError, match=message):
        compare.compare(results)


@pytest.mark.parametrize("arm", ["derived", "rebuilt"])
@pytest.mark.parametrize("field, value, message", [
    ("households_increased", 0, "invalid count"),
    ("households_increased", 2001, "invalid count"),
    ("households_increased", True, "invalid count"),
    ("households_increased", 1.0, "invalid count"),
    ("weighted_change", float("inf"), "weighted_change"),
    ("unweighted_change", None, "unweighted_change"),
    ("derive_calls", 1, "build paths"),
    ("forced_veto_calls", 1, "build paths"),
])
def test_refuse_bad_arm_evidence(results, arm, field, value, message):
    path = results / "bundle-api/reform.json"
    sample = json.loads(path.read_text())
    key = "build_paths" if field.endswith("_calls") else "ctc_effects"
    sample["reform"][key][arm][field] = value
    path.write_text(json.dumps(sample))
    with pytest.raises(ValueError, match=message):
        compare.compare(results)


@pytest.mark.parametrize("total, counts, reason", [
    (1, {"ctc": 1, "income_tax": 1}, "unexpected reform outputs"),
    (1, {"ctc": 1, "income_tax": 1, "household_net_income": 0, "other": 0}, "unexpected reform outputs"),
    (1.5, [1, 1, 0], "must be integers"),
    (1.0, [1, 1, 0], "must be integers"),
    (True, [1, 1, 0], "must be integers"),
    (1, [1.0, 1, 0], "must be integers"),
    (1, [1, True, 0], "must be integers"),
    (1, [1, 1, False], "must be integers"),
    (1, [1, 1, -1], "inconsistent reform difference counts"),
    (1, [2, 1, 0], "inconsistent reform difference counts"),
    (2001, [1, 2000, 0], "inconsistent reform difference counts"),
    (3, [1, 1, 0], "inconsistent reform difference counts"),
])
def test_refuse_invalid_differences(results, total, counts, reason):
    path = results / "bundle-api/reform.json"
    sample = json.loads(path.read_text())
    reform = sample["reform"]
    reform["differing_households"] = total
    if isinstance(counts, list):
        counts = dict(zip(mb.HOUSEHOLD_OUTPUTS, counts, strict=True))
    reform["differences_by_variable"] = counts
    path.write_text(json.dumps(sample))
    with pytest.raises(ValueError, match=reason):
        compare.compare(results)


@pytest.mark.parametrize("fault", ["period", "missing", "duplicate", "reordered", "variable", "kind"])
def test_refuse_wrong_panel_layout(results, fault):
    path = results / "bundle-next/panel-2026.json"
    panel = json.loads(path.read_text())
    rows = panel["rows"]
    if fault == "period":
        panel["period"] = 2024
    elif fault == "missing":
        rows.pop()
    elif fault == "duplicate":
        rows[0] = rows[1]
    elif fault == "reordered":
        rows[0], rows[1] = rows[1], rows[0]
    else:
        rows[0][fault] = "other"
    path.write_text(json.dumps(panel))
    with pytest.raises(ValueError, match="2026: missing, repeated or unexpected panel rows"):
        compare.compare(results)


@pytest.mark.parametrize("value", [None, "0.5", True, float("nan"), float("inf"), "missing", "error"])
def test_refuse_bad_panel_value(results, value):
    path = results / "bundle-next/panel-2026.json"
    panel = json.loads(path.read_text())
    row = panel["rows"][0]
    if value == "error":
        row["error"] = "calculation failed"
    elif value == "missing":
        del row["value"]
    else:
        row["value"] = value
    path.write_text(json.dumps(panel))
    with pytest.raises(ValueError, match="2026: invalid sum for income_tax"):
        compare.compare(results)


@pytest.mark.parametrize("period", [2024, 2026])
@pytest.mark.parametrize("rate", [-0.01, 0, 1, 1.01])
def test_comparison_rate_bounds(results, period, rate):
    path = results / f"bundle-api/panel-{period}.json"
    panel = json.loads(path.read_text())
    panel["rows"][-1]["value"] = rate
    path.write_text(json.dumps(panel))
    if rate in (0, 1):
        result = compare.compare(results)
        assert next(r["baseline"] for r in result["rows"] if r["period"] == period and r["unit"] == "rate") == rate
    else:
        with pytest.raises(ValueError, match=f"{period}: invalid mean for person_in_poverty"):
            compare.compare(results)


def test_zero_ctc_differences_require_equal_effects(results):
    path = results / "bundle-api/reform.json"
    sample = json.loads(path.read_text())
    reform = sample["reform"]
    reform["differences_by_variable"] = dict.fromkeys(mb.HOUSEHOLD_OUTPUTS, 0)
    reform["differing_households"] = 0
    effects = reform["ctc_effects"]
    effects["rebuilt"]["households_increased"] = effects["derived"]["households_increased"]
    path.write_text(json.dumps(sample))
    with pytest.raises(ValueError, match="CTC effects contradict household differences"):
        compare.compare(results)
    effects["rebuilt"] = effects["derived"]
    path.write_text(json.dumps(sample))
    assert compare.compare(results)["reform"] == reform


def test_increase_counts_cannot_differ_by_more_than_ctc_differences(results):
    path = results / "bundle-api/reform.json"
    sample = json.loads(path.read_text())
    sample["reform"]["ctc_effects"]["derived"]["households_increased"] = 5
    path.write_text(json.dumps(sample))
    with pytest.raises(ValueError, match="CTC effects contradict household differences"):
        compare.compare(results)


def mutate_parts(results, change, pattern="bundle-*/*.json"):
    paths = list(results.glob(pattern))
    assert paths
    for path in paths:
        part = json.loads(path.read_text())
        change(part)
        path.write_text(json.dumps(part))


@pytest.mark.parametrize("key", RUN)
def test_missing_run_field_even_when_all_parts_agree(results, key):
    mutate_parts(results, lambda part: part["run"].pop(key))
    with pytest.raises(ValueError, match="workflow run identity"):
        compare.compare(results)


@pytest.mark.parametrize("field, value", [
    ("github_run_attempt", "0"), ("github_run_attempt", True), ("github_sha", "abc"),
    ("github_sha", "z" * 40), ("github_run_id", ""),
])
def test_invalid_run_identity(results, field, value):
    mutate_parts(results, lambda part: part["run"].update({field: value}))
    with pytest.raises(ValueError, match="workflow run identity"):
        compare.compare(results)


def test_missing_checkout_in_reform(results):
    mutate_parts(results, lambda part: part["run"].pop("github_sha"), "bundle-api/reform.json")
    with pytest.raises(ValueError, match="workflow run identity"):
        compare.compare(results)


def test_refuse_other_workflow(results):
    with pytest.raises(ValueError, match="another workflow run or attempt"):
        compare.compare(results, {**RUN, "github_sha": "b" * 40})


def test_refuse_mixed_attempts(results):
    mutate_parts(results, lambda part: part["run"].update(github_run_attempt="2"), "bundle-next/*.json")
    with pytest.raises(ValueError, match="bundle-next: results mix environments or run attempts"):
        compare.compare(results)


def test_refuse_mixed_environments(results):
    mutate_parts(results, lambda part: part.update(python="3.13.99"), "bundle-api/panel-2026.json")
    with pytest.raises(ValueError, match="bundle-api: results mix environments or run attempts"):
        compare.compare(results)


def test_refuse_stale_code(results):
    mutate_parts(results, lambda part: part["code_sha256"].update({"scripts/measure_bundle.py": "0" * 64}))
    with pytest.raises(ValueError, match="different code than this checkout"):
        compare.compare(results)


def test_refuse_missing_code(results):
    mutate_parts(results, lambda part: part.update(code_sha256={}), "bundle-next/panel-2026.json")
    with pytest.raises(ValueError, match="records no code hashes"):
        compare.compare(results)


def test_refuse_freeze_different_from_lock(results):
    path = results / "bundle-next/freeze.txt"
    path.write_text(path.read_text() + "extra==1\n")
    with pytest.raises(ValueError, match="installed packages differ from the lock"):
        compare.compare(results)


@pytest.mark.parametrize("label", ["bundle-api", "bundle-next"])
@pytest.mark.parametrize("package", ["microdf-python", "h5py", "numpy", "pandas", "tables", "huggingface-hub", "extra"])
def test_refuse_consistently_wrong_package(results, label, package):
    mutate_parts(results, lambda part: part["packages"].update({package: "9.99.99"}), f"{label}/*.json")
    with pytest.raises(ValueError, match=f"recorded {package} differs from the freeze"):
        compare.compare(results)


@pytest.mark.parametrize("info", [
    None, {}, {"vcs": "git", "commit_id": "short"}, {"vcs": "hg", "commit_id": REVISION},
])
def test_installed_git_revision_required(monkeypatch, info):
    git_install(monkeypatch, info)
    with pytest.raises(mb.Refusal, match="installed policyengine Git revision"):
        mb.installed_revision()


@pytest.mark.parametrize("revision", [None, "d" * 40])
def test_wrong_git_revision_in_both_next_parts(results, revision):
    def change(part):
        if revision is None:
            del part["policyengine_git_revision"]
        else:
            part["policyengine_git_revision"] = revision

    mutate_parts(results, change, "bundle-next/*.json")
    with pytest.raises(ValueError, match="recorded policyengine differs from the freeze"):
        compare.compare(results)


@pytest.mark.parametrize("when", [
    None, "18 December 2026", "2026-9-1T1:2:3Z", "2026-02-30T12:00:00Z", "2026-12-18T00:00:00+00:00",
])
def test_only_canonical_utc_dates(results, when):
    def change(part):
        if when is None:
            del part["computed_utc"]
        else:
            part["computed_utc"] = when

    mutate_parts(results, change, "bundle-next/panel-2026.json")
    with pytest.raises(ValueError, match="canonical UTC date"):
        compare.compare(results)


def test_refuse_nonfinite_serialization(results):
    result = compare.compare(results)
    result["rows"][0]["relative_difference"] = float("inf")
    with pytest.raises(ValueError, match="Out of range float"):
        compare.write(results, result)
    assert not list(results.glob("comparison.*"))


@pytest.mark.parametrize("filename", ["comparison.json", "comparison.md"])
@pytest.mark.parametrize("dangling", [False, True])
def test_output_preflight(results, filename, dangling):
    result = compare.compare(results)
    existing = results / filename
    target = results / "missing"
    if dangling:
        existing.symlink_to(target)
    else:
        existing.write_text("keep")
    with pytest.raises(FileExistsError, match="refusing to replace an existing comparison"):
        compare.write(results, result)
    assert list(results.glob("comparison.*")) == [existing]
    assert not target.exists()
    if dangling:
        assert existing.is_symlink() and existing.readlink() == target
    else:
        assert existing.read_text() == "keep"
