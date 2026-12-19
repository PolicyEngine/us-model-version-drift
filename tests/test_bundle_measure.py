"""Exercise the bundle measurement guards without loading a model or dataset."""

import sys
import warnings
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import measure_bundle as mb  # noqa: E402


def api_stamp(**changes):
    # Rebuild both URIs and all hashes together so only the pin can reject
    # a consistent change to the build, filename, revision or digest.
    data = {key: mb.BUNDLES["bundle-api"][key] for key in ("build", "file", "revision", "sha256")}
    data.update(changes)
    uri = (
        "hf://policyengine/populace-us/releases/microcosm-us-2024-national/"
        f"{data['build']}/{data['file']}@{data['revision']}"
    )
    data.update(uri=uri, default_uri=uri, certified_sha256=data["sha256"], runtime_sha256=data["sha256"])
    return {
        "label": "bundle-api",
        "run": {
            "github_repository": "PolicyEngine/us-model-version-drift",
            "github_run_id": "1",
            "github_run_attempt": "1",
            "github_sha": "a" * 40,
            "github_event_name": "pull_request",
            "github_ref": "refs/pull/16/merge",
        },
        "packages": {
            "policyengine": "6.25.2",
            "policyengine-us": "2.2.3",
            "policyengine-core": "3.43.0",
            "spm-calculator": "1.1.0",
        },
        "dataset": data,
    }


def test_wrong_label():
    stamp = api_stamp()
    mb.validate_environment(stamp, "bundle-api")
    stamp["label"] = "bundle-next"
    with pytest.raises(mb.Refusal, match="^wrong bundle label$"):
        mb.validate_environment(stamp, "bundle-api")


@pytest.mark.parametrize("package", ["policyengine", "policyengine-us", "policyengine-core", "spm-calculator"])
def test_wrong_package_pin(package):
    stamp = api_stamp()
    version = stamp["packages"][package]
    stamp["packages"][package] = "9.99.99"
    with pytest.raises(mb.Refusal) as error:
        mb.validate_environment(stamp, "bundle-api")
    assert str(error.value) == f"bundle-api requires {package} {version}"


@pytest.mark.parametrize("key", ["build", "file", "revision", "sha256"])
def test_wrong_dataset_pin(key):
    stamp = api_stamp(**{key: mb.BUNDLES["bundle-next"][key]})
    with pytest.raises(mb.Refusal, match=f"^bundle-api resolved an unexpected dataset {key}$"):
        mb.validate_environment(stamp, "bundle-api")


@pytest.mark.parametrize("key", ["uri", "default_uri", "certified_sha256", "runtime_sha256"])
def test_inconsistent_dataset_stamp(key):
    stamp = api_stamp()
    stamp["dataset"][key] = "wrong"
    message = (
        "bundle-api did not load its certified default URI" if key.endswith("uri")
        else "certified and runtime hashes must match the file"
    )
    with pytest.raises(mb.Refusal, match=f"^{message}$"):
        mb.validate_environment(stamp, "bundle-api")


@pytest.fixture
def microseries(monkeypatch):
    class Series:
        total = 2
        rate = 0.25

        def sum(self, *, skipna):
            assert skipna is False
            return self.total

        def mean(self, *, skipna):
            assert skipna is False
            return self.rate

    monkeypatch.setitem(sys.modules, "microdf", SimpleNamespace(MicroSeries=Series))
    return Series()


@pytest.mark.parametrize("period", [2024, 2026])
def test_weighted_panel(microseries, period):
    calls = []

    def calculate(variable, year):
        calls.append((variable, year))
        return microseries

    expected = [
        ("income_tax", "sum", "Federal income tax", "usd"),
        ("state_income_tax", "sum", "State income tax", "usd"),
        ("snap", "sum", "SNAP", "usd"),
        ("medicaid", "sum", "Medicaid spending", "usd"),
        ("medicaid_enrolled", "sum", "Medicaid enrollment", "people"),
        ("eitc", "sum", "EITC", "usd"),
        ("tanf", "sum", "TANF", "usd"),
        ("ssi", "sum", "SSI", "usd"),
        ("household_net_income", "sum", "Household net income", "usd"),
    ] if period == 2026 else []
    expected.extend([
        ("person_in_poverty", "sum", "People in SPM poverty", "people"),
        ("person_in_poverty", "mean", "SPM poverty rate", "rate"),
    ])
    assert mb.metrics(period) == expected
    rows = mb.panel(SimpleNamespace(calculate=calculate), period)
    assert calls == [(var, period) for var, *_ in expected]
    assert rows == [
        {"variable": var, "kind": kind, "value": 2 if kind == "sum" else 0.25}
        for var, kind, *_ in expected
    ]


def test_unweighted_and_nonfinite_panel(microseries):
    sim = SimpleNamespace(calculate=lambda variable, period: [1])
    with pytest.raises(mb.Refusal, match="MicroSeries"):
        mb.panel(sim, 2024)
    sim.calculate = lambda variable, period: microseries
    microseries.total = float("nan")
    with pytest.raises(mb.Refusal, match="invalid sum for income_tax"):
        mb.panel(sim, 2026)


@pytest.mark.parametrize("rate", [-0.01, 0, 1, 1.01, float("nan")])
def test_poverty_rate(microseries, rate):
    sim = SimpleNamespace(calculate=lambda variable, period: microseries)
    microseries.rate = rate
    if rate in (0, 1):
        assert mb.panel(sim, 2024)[-1]["value"] == rate
    else:
        with pytest.raises(mb.Refusal, match="invalid mean for person_in_poverty"):
            mb.panel(sim, 2024)


def test_diagnostics_keep_refusals(capsys):
    with pytest.raises(SystemExit, match="^cannot measure reform: wrong bundle label$"):
        with mb.safe_diagnostics("reform"):
            raise mb.Refusal("wrong bundle label")
    assert capsys.readouterr().err == ""


def test_diagnostics_hide_stored_values(capsys):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with pytest.raises(SystemExit) as error:
            with mb.safe_diagnostics("2026"):
                warnings.warn("private warning")
                raise ValueError("private input")
    assert not caught
    assert error.value.code == 2
    out, err = capsys.readouterr()
    assert "private" not in out + err
    assert "cannot measure 2026: ValueError" in err
    assert "test_bundle_measure.py:" in err and "in test_diagnostics_hide_stored_values" in err


@pytest.mark.parametrize("flag, value", [
    ("--label", None), ("--part", None), ("--out", None),
    ("--label", "other"), ("--part", "2025"),
])
def test_bad_cli_arguments(tmp_path, monkeypatch, capsys, flag, value):
    args = {"--label": "bundle-api", "--part": "2024", "--out": str(tmp_path)}
    if value is None:
        del args[flag]
        message = f"required: {flag}"
    else:
        args[flag] = value
        message = f"argument {flag}: invalid choice"
    argv = [item for pair in args.items() for item in pair]
    monkeypatch.setattr(sys, "argv", ["measure_bundle.py", *argv])
    with pytest.raises(SystemExit) as error:
        mb.main()
    assert error.value.code == 2
    assert message in capsys.readouterr().err


def test_reform_requires_api(tmp_path, monkeypatch, capsys):
    args = ["--label", "bundle-next", "--part", "reform", "--out", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", ["measure_bundle.py", *args])
    with pytest.raises(SystemExit) as error:
        mb.main()
    assert error.value.code == 2
    assert "the #11129 check requires bundle-api" in capsys.readouterr().err


@pytest.mark.parametrize("part, filename", [("reform", "reform.json"), ("2024", "panel-2024.json")])
def test_existing_measurement_refused_before_model_import(tmp_path, monkeypatch, part, filename):
    path = tmp_path / filename
    path.write_text("existing")
    args = ["--label", "bundle-api", "--part", part, "--out", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", ["measure_bundle.py", *args])
    monkeypatch.setitem(sys.modules, "policyengine", None)
    with pytest.raises(SystemExit) as error:
        mb.main()
    assert error.value.code == f"refusing to overwrite {path}"
    assert path.read_text() == "existing"


def test_workflow_guards():
    workflow = (ROOT / ".github/workflows/measure-bundle.yml").read_text()
    measure, compare = workflow.split("\n  compare:\n")
    steps = [line.strip() for line in measure.splitlines()]
    assert steps.index("test ! -e out") < steps.index('mkdir -p "$OUT"')
    assert compare.index("\n      - run: test ! -e out\n") < compare.index("actions/download-artifact")
    freeze = 'uv pip freeze --python .venv/bin/python > "$OUT/freeze.txt"'
    lock = 'run: diff envs/${{ matrix.env }}.lock.txt "$OUT/freeze.txt"'
    swap = 'test "$size" -ge 16'
    assert steps.index(freeze) < steps.index(lock) < steps.index(swap)
    assert measure.index(swap) < measure.index("sudo mktemp") < measure.index("scripts/measure_bundle.py --")
    for job, name in [(measure, "results-${{ matrix.env }}"), (compare, "results-bundle-comparison")]:
        upload = job.split("actions/upload-artifact@", 1)[1].split("\n      - ", 1)[0]
        settings = [line.strip() for line in upload.splitlines()]
        assert f"name: {name}" in settings
        assert "if-no-files-found: error" in settings
