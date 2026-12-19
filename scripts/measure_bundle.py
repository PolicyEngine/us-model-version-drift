"""Measure one year or the #11129 reform check through the installed US bundle."""

from __future__ import annotations

import argparse
import contextlib
import gc
import importlib.metadata as metadata
import json
import math
import os
import platform
import re
import sys
import time
import traceback
from datetime import datetime, timezone
import warnings
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure  # noqa: E402
from measure import Refusal  # noqa: E402
from rules import file_hashes, run_identity  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PERIODS = (2024, 2026)
BUNDLES = {
    "bundle-api": {
        "policyengine": "6.25.2",
        "policyengine-us": "2.2.3",
        "build": "populace-us-2024-spm-20260915",
        "file": "populace_us_2024.h5",
        "revision": "0ff35303e4e5c10bf1cfb2da8f65c83d7dfa9ab3",
        "sha256": "6496cc4393d4d3c6574f76eca231de5898c803b9067645591fd5c4d3e65aee84",
    },
    "bundle-next": {
        "policyengine": "6.28.4",
        "policyengine-us": "2.145.3",
        "build": "populace-us-2024-3b3de63-5f8ee819d241-20261216T170247Z",
        "file": "microcosm_us_2024.h5",
        "revision": "2155df16b8cae2c30b30000355835a3a2d2c2a19",
        "sha256": "23f749c812fca2c4674a51ec82d9e03c223816d26f72f3617f3856d602647f08",
    },
}
MEASUREMENT_CODE = (
    "scripts/measure_bundle.py",
    "scripts/measure.py",
    "scripts/rules.py",
    "scripts/compare_bundle.py",
    ".github/workflows/measure-bundle.yml",
    *(f"envs/{label}{suffix}" for label in BUNDLES for suffix in (".txt", ".lock.txt")),
)


def metrics(period: int) -> list[tuple[str, str, str, str]]:
    rows = [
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
    return rows + [
        ("person_in_poverty", "sum", "People in SPM poverty", "people"),
        ("person_in_poverty", "mean", "SPM poverty rate", "rate"),
    ]


def validate_run(run: dict) -> None:
    if (
        not isinstance(run, dict)
        or not all(isinstance(run.get(key), str) and run[key].strip() for key in run_identity({}))
        or not re.fullmatch("[1-9][0-9]*", run["github_run_id"])
        or not re.fullmatch("[1-9][0-9]*", run["github_run_attempt"])
        or not re.fullmatch("[0-9a-f]{40}", run["github_sha"])
    ):
        raise Refusal("incomplete or invalid workflow run identity")


def validate_environment(payload: dict, label: str) -> None:
    expected = BUNDLES[label]
    if payload["label"] != label:
        raise Refusal("wrong bundle label")
    for name, version in (
        ("policyengine", expected["policyengine"]),
        ("policyengine-us", expected["policyengine-us"]),
        ("policyengine-core", "3.43.0"),
        ("spm-calculator", "1.1.0"),
    ):
        if payload.get("packages", {}).get(name) != version:
            raise Refusal(f"{label} requires {name} {version}")
    data = payload["dataset"]
    for key in ("build", "file", "revision", "sha256"):
        if data[key] != expected[key]:
            raise Refusal(f"{label} resolved an unexpected dataset {key}")
    uri = (
        "hf://policyengine/populace-us/releases/microcosm-us-2024-national/"
        f"{data['build']}/{data['file']}@{data['revision']}"
    )
    if data["uri"] != uri or data["default_uri"] != uri:
        raise Refusal(f"{label} did not load its certified default URI")
    if data["certified_sha256"] != data["sha256"] or data["runtime_sha256"] != data["sha256"]:
        raise Refusal("certified and runtime hashes must match the file")
    validate_run(payload.get("run"))


def installed_revision() -> str:
    """Read the commit actually installed by uv from the distribution's PEP 610 record."""
    raw = metadata.distribution("policyengine").read_text("direct_url.json")
    vcs = json.loads(raw or "{}").get("vcs_info", {})
    revision = vcs.get("commit_id")
    if vcs.get("vcs") != "git" or not isinstance(revision, str) or not re.fullmatch("[0-9a-f]{40}", revision):
        raise Refusal("bundle-next requires the installed policyengine Git revision")
    return revision


def environment(label: str, bundle: dict) -> dict:
    """Hash the actual source the managed constructor says it loaded."""
    path = Path(bundle["runtime_dataset_source"])
    stamp = {
        "label": label,
        "packages": {**measure.package_versions(), "policyengine": metadata.version("policyengine")},
        "python": platform.python_version(),
        "platform": platform.platform(),
        "dataset": {
            "build": bundle["certified_data_build_id"],
            "file": path.name,
            "revision": bundle["runtime_dataset_revision"],
            "uri": bundle["runtime_dataset_uri"],
            "default_uri": bundle["default_dataset_uri"],
            "certified_sha256": bundle["certified_data_artifact_sha256"],
            "runtime_sha256": bundle["runtime_dataset_sha256"],
            "sha256": measure.sha256_of(path),
            "bytes": path.stat().st_size,
        },
        "spm": bundle["spm"],
        "legacy_input_renames": bundle["legacy_input_renames"],
        "run": run_identity(os.environ),
        "code_sha256": file_hashes(ROOT, MEASUREMENT_CODE),
    }
    if label == "bundle-next":
        stamp["policyengine_git_revision"] = installed_revision()
    validate_environment(stamp, label)
    return stamp


def valid_metric(value, unit: str) -> bool:
    return (
        type(value) in (int, float) and math.isfinite(value)
        and (unit != "rate" or 0 <= value <= 1)
    )


def panel(sim, period: int) -> list[dict]:
    from microdf import MicroSeries

    rows = []
    for variable, kind, _, unit in metrics(period):
        print(f"Calculating {variable} {kind} for {period}", flush=True)
        series = sim.calculate(variable, period)
        if not isinstance(series, MicroSeries):
            raise Refusal(f"{variable} has no MicroSeries weights")
        # Preserve missing values through the package's weighted reductions.
        value = float(series.mean(skipna=False) if kind == "mean" else series.sum(skipna=False))
        if not valid_metric(value, unit):
            raise Refusal(f"invalid {kind} for {variable}")
        row = {"variable": variable, "kind": kind, "value": value}
        print(json.dumps(row), flush=True)
        rows.append(row)
    return rows


CTC = "gov.irs.credits.ctc.amount.base[0].amount"
BASE_CTC = 2_200
REFORM_CTC = 3_200
CTC_PERIOD = "2026-01-01.2026-12-31"
SAMPLE_SIZE = 2_000
# The deterministic compatibility cohort in run 50363671163, attempt 1.
SAMPLE_SALT = "policyengine-compatibility-sample-v1"
SAMPLE_SHA256 = "ff895be9fa684954f4e4434dbc98b45768d23e772ada0a113eef72da48cc012d"
HOUSEHOLD_OUTPUTS = ("ctc", "income_tax", "household_net_income")


def household_values(sim, selected, amount, variables):
    """Align each simulation to the original selection, independent of its scope."""
    import numpy as np

    stamp = environment("bundle-api", sim.policyengine_bundle)
    if sim.tax_benefit_system.parameters.get_child(CTC)("2026-01-01") != amount:
        raise Refusal("unexpected 2026 CTC parameter")
    ids = measure.integer_ids(sim.populations["household"].ids, "sample")
    order = np.argsort(ids)
    if not np.array_equal(ids[order], selected):
        raise Refusal("the simulation does not hold exactly the sampled households")
    values = {}
    for variable in variables:
        result = np.asarray(sim.calculate(variable, 2026, map_to="household", use_weights=False))
        if result.shape != ids.shape or not np.isfinite(result).all():
            raise Refusal(f"incomplete household values for {variable}")
        values[variable] = result[order]
    return stamp, values


def reform_arm(scope, selected, reform, *, rebuild: bool):
    """Exercise the two branches of 2.2.3's SPMSimulationMixin._reform_system."""
    import policyengine as pe
    from policyengine_us import Microsimulation

    default = Microsimulation.default_tax_benefit_system_instance
    # Managed scoping constructs the input-only simulation and then the
    # selected cohort. Verify the branch for both constructions.
    with patch.object(default, "derive_reform_system", wraps=default.derive_reform_system) as derive:
        if rebuild:
            with patch.object(default, "can_derive_reform_systems", return_value=False) as veto:
                sim = pe.us.managed_microsimulation(scoping_strategy=scope, reform=reform)
            if veto.call_count != 2 or derive.called:
                raise Refusal("could not verify the full rebuild")
        else:
            sim = pe.us.managed_microsimulation(scoping_strategy=scope, reform=reform)
            if derive.call_count != 2:
                raise Refusal("could not verify default derivation")

    path = {"derive_calls": derive.call_count, "forced_veto_calls": veto.call_count if rebuild else 0}
    stamp, values = household_values(sim, selected, REFORM_CTC, HOUSEHOLD_OUTPUTS)
    return stamp, values, path


def ctc_effect(baseline, reformed, arm):
    """Use the same unreformed 2026 household weights in both arms."""
    delta = reformed["ctc"].astype(float) - baseline["ctc"]
    increased = int((delta > 0).sum())
    if not increased:
        raise Refusal(f"{arm}: no household CTC increase over baseline")
    return {
        "households_increased": increased,
        "weighted_change": float(delta @ baseline["household_weight"]),
        "unweighted_change": float(delta.sum()),
    }


def check_reform() -> dict:
    import numpy as np
    import pandas as pd
    import policyengine as pe
    from policyengine.core.scoping_strategy import RowFilterStrategy
    from policyengine.provenance.compatibility_probe import (
        SAMPLE_SALT as salt,
        household_ids_sha256,
        sample_household_ids,
    )
    from policyengine.provenance.dataset_materialization import materialize_dataset

    source = materialize_dataset("us")
    source_hash = measure.sha256_of(Path(source.path))
    if source_hash != BUNDLES["bundle-api"]["sha256"]:
        raise Refusal("sampling file does not match the certified bundle-api dataset")
    ids = sample_household_ids(pd.read_hdf(source.path, key="household")["household_id"], SAMPLE_SIZE)
    selected = np.sort(measure.integer_ids(ids, "selection"))
    if selected.shape != (SAMPLE_SIZE,) or np.unique(selected).size != SAMPLE_SIZE:
        raise Refusal("the reform check requires 2,000 distinct household IDs")
    selected.setflags(write=False)
    digest = household_ids_sha256(ids)
    if salt != SAMPLE_SALT or digest != SAMPLE_SHA256:
        raise Refusal("unexpected compatibility sample salt or digest")
    scope = RowFilterStrategy(variable_name="household_id", variable_value=ids)
    print("Checking #11129, unreformed system", flush=True)
    stamp, baseline = household_values(
        pe.us.managed_microsimulation(scoping_strategy=scope),
        selected, BASE_CTC, ("ctc", "household_weight"),
    )
    gc.collect()
    reform = {CTC: {CTC_PERIOD: REFORM_CTC}}
    outputs, paths, effects = {}, {}, {}
    for arm in ("derived", "rebuilt"):
        print(f"Checking #11129, {arm} system", flush=True)
        other, outputs[arm], paths[arm] = reform_arm(scope, selected, reform, rebuild=arm == "rebuilt")
        if stamp != other:
            raise Refusal("the baseline and reform arms ran in different environments")
        effects[arm] = ctc_effect(baseline, outputs[arm], arm)
        gc.collect()
    differs = {name: outputs["derived"][name] != outputs["rebuilt"][name] for name in HOUSEHOLD_OUTPUTS}
    return {
        **stamp,
        "period": 2026,
        "reform": {
            "change": reform,
            "baseline_ctc_amount": BASE_CTC,
            "sample_source_sha256": source_hash,
            "sample_salt": salt,
            "sample_sha256": digest,
            "households": len(selected),
            "build_paths": paths,
            "ctc_effects": effects,
            "differing_households": int(np.logical_or.reduce(list(differs.values())).sum()),
            "differences_by_variable": {name: int(mask.sum()) for name, mask in differs.items()},
        },
    }


@contextlib.contextmanager
def safe_diagnostics(part: str):
    """Keep call sites for debugging without exposing inputs in errors or warnings."""
    with measure.log_safe(f"cannot measure {part}"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            yield
        except Refusal:
            raise
        except Exception as exc:
            for frame in traceback.extract_tb(exc.__traceback__):
                print(f"{Path(frame.filename).name}:{frame.lineno} in {frame.name}", file=sys.stderr)
            raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", choices=BUNDLES, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--part", choices=[*map(str, PERIODS), "reform"], required=True)
    args = parser.parse_args()
    if args.part == "reform" and args.label != "bundle-api":
        parser.error("the #11129 check requires bundle-api")
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / ("reform.json" if args.part == "reform" else f"panel-{args.part}.json")
    if path.exists():
        raise SystemExit(f"refusing to overwrite {path}")

    import policyengine as pe

    started = time.monotonic()
    with safe_diagnostics(args.part):
        if args.part == "reform":
            payload = check_reform()
        else:
            sim = pe.us.managed_microsimulation()
            stamp = environment(args.label, sim.policyengine_bundle)
            print(json.dumps(stamp, indent=2), flush=True)
            period = int(args.part)
            payload = {**stamp, "period": period, "rows": panel(sim, period)}
        payload["seconds"] = round(time.monotonic() - started, 1)
        # When this part finished, so every results file carries its date.
        payload["computed_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        measure.write(path, payload)
        print(json.dumps(payload, indent=2), flush=True)


if __name__ == "__main__":
    main()
