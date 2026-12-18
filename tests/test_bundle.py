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


def test_weighted_panel(monkeypatch):
    class Series:
        def sum(self, *, skipna):
            assert not skipna
            return 2

        def mean(self, *, skipna):
            assert not skipna
            return 0.25

    monkeypatch.setitem(sys.modules, "microdf", SimpleNamespace(MicroSeries=Series))
    sim = SimpleNamespace(calculate=lambda variable, period: Series())
    assert mb.panel(sim, 2024) == [
        {"variable": "person_in_poverty", "kind": "sum", "value": 2},
        {"variable": "person_in_poverty", "kind": "mean", "value": 0.25},
    ]
    assert len(mb.panel(sim, 2026)) == 11
    sim.calculate = lambda variable, period: [1]
    with pytest.raises(mb.Refusal, match="MicroSeries"):
        mb.panel(sim, 2024)
    sim.calculate = lambda variable, period: Series()
    Series.sum = lambda self, skipna: float("nan")
    with pytest.raises(mb.Refusal, match="invalid sum"):
        mb.panel(sim, 2026)


@pytest.fixture
def results(tmp_path, monkeypatch):
    for label, pins in mb.BUNDLES.items():
        folder = tmp_path / label
        folder.mkdir()
        (folder / "freeze.txt").write_bytes((ROOT / f"envs/{label}.lock.txt").read_bytes())
        packages = {
            "policyengine-us": pins["policyengine-us"],
            "policyengine-core": "3.43.0",
            "spm-calculator": "1.1.0",
        }
        monkeypatch.setattr(mb.measure, "package_versions", lambda: packages)
        monkeypatch.setattr(mb.metadata, "version", lambda name: pins[name])
        monkeypatch.setattr(mb.measure, "sha256_of", lambda path: pins["sha256"])
        path = tmp_path / pins["file"]
        path.touch()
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
        env["run"] = {"github_repository": "PolicyEngine/us-model-version-drift", "github_run_id": "1"}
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
                "households": 2000, "differing_households": 0,
                "differences_by_variable": dict.fromkeys(mb.HOUSEHOLD_OUTPUTS, 0),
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
    assert result["computed_utc"] == {"first": "2026-12-14T12:00:00Z", "last": "2026-12-18T09:30:00Z"}
    assert report.startswith("Computed 2026-12-18 (UTC) by workflow run 1.\n")
    for label, pins in mb.BUNDLES.items():
        assert f"- {label}: policyengine {pins['policyengine']}, policyengine-us {pins['policyengine-us']}" in report
        assert f"data build `{pins['build']}` (`{pins['file']}`, sha256 `{pins['sha256']}`)" in report
    with pytest.raises(FileExistsError):
        compare.write(results, result)
    with pytest.raises(FileExistsError):
        mb.measure.write(results / "bundle-api/reform.json", {})


@pytest.mark.parametrize("key", ["sha256", "file", "revision", "uri", "build", "runtime_sha256", "certified_sha256"])
def test_refuse_wrong_default(results, key):
    env = json.loads((results / "bundle-api/panel-2024.json").read_text())
    env["dataset"][key] = "wrong"
    with pytest.raises(mb.Refusal):
        mb.validate_environment(env, "bundle-api")


@pytest.mark.parametrize(
    "fault", ["missing", "duplicate", "nan", "run", "code", "version", "freeze", "undated", "bad date"]
)
def test_refuse_bad_comparison(results, fault):
    path = results / "bundle-next/panel-2026.json"
    panel = json.loads(path.read_text())
    if fault == "missing":
        panel["rows"].pop()
    elif fault == "duplicate":
        panel["rows"][0] = panel["rows"][1]
    elif fault == "nan":
        panel["rows"][0]["value"] = float("nan")
    elif fault == "run":
        panel["run"]["github_run_attempt"] = "2"
    elif fault == "code":
        panel["code_sha256"] = {}
    elif fault == "version":
        panel["packages"]["policyengine-us"] = "2.2.3"
    elif fault == "undated":
        del panel["computed_utc"]
    elif fault == "bad date":
        panel["computed_utc"] = "18 December 2026"
    else:
        (path.parent / "freeze.txt").write_text("")
    path.write_text(json.dumps(panel))
    with pytest.raises(ValueError):
        compare.compare(results)
