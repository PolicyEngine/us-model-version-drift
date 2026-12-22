"""Measure one installed policyengine-us release on the default US dataset.

Run it inside an environment that holds exactly one policyengine-us release.
Each call measures one part, so memory stays bounded (a first run that held
two periods in one process exhausted a 16 GB runner). The parts write into
``--out``, and a part refuses to replace a file that is already there, so a
folder never mixes two runs:

- ``contract``: ``environment.json`` (package versions, interpreter, the
  dataset's identity, the workflow run and the hashes of the measurement
  code) and ``contract.json`` (every column the dataset stores,
  classified by how this release defines its name).
- ``panel``: ``panel-<period>.json``, weighted totals and counts for a fixed
  panel of programmes in one year.
- ``wic_loaded``: ``wic-loaded.json``, WIC as the release loads the dataset.
- ``wic_stored``: ``wic-stored.json``, WIC with the dataset's stored take-up
  draw applied to the release's take-up input.

Every figure comes from ``policyengine_us.Microsimulation()`` on the release's
own default dataset. Nothing is imputed or approximated here.

A part exits with an error when it cannot measure everything it should, and
its status tells a refusal from a failure:

- Status 1, with a message this module wrote from counts, type names, column
  names, file names and hashes, and no traceback: a refusal. A release
  whose default dataset is not the measured file, a release that
  neutralizes the WIC take-up input, a stored draw that does not line up
  with the simulation's people, or a panel row with no value because the
  release lacks its variable or the value is not finite.
- Status 2: any other error. In a part's own work (the simulation build, the
  HDF reads, the calculations and the writes) it prints its type name only,
  with no traceback, since its message may quote a stored value
  (:func:`log_safe`). A panel row whose calculation raised keeps its type
  name only too, and the part exits 2 once it has written every row.
  Fetching and certifying the dataset, and making the output folder, read no
  stored value, so an error there keeps its traceback.

Python's own exits stay as they are: an error while this module loads exits
1 with a traceback, and a process killed by a signal exits with that
signal's status.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.metadata as metadata
import json
import logging
import math
import os
import platform
import re
import sys
import time
import traceback
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rules import classify_columns, file_hashes, run_identity  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# The files that decide what a run measures. Each run writes their hashes into
# ``environment.json``, and a test fails while the committed results carry
# other hashes than the tree. ``compare.py`` is absent on purpose: the
# comparison is a pure function of the two runs' files, and a test
# regenerates it.
MEASUREMENT_CODE = (
    "scripts/measure.py",
    "scripts/rules.py",
    "envs/pinned.txt",
    "envs/pinned.lock.txt",
    "envs/head.txt",
    "envs/head.lock.txt",
    ".github/workflows/measure.yml",
)

DATASET_REPO = "policyengine/populace-us"
DATASET_FILE = "populace_us_2024.h5"
DATASET_REVISION = "populace-us-2024-spm-20260915"
DATASET_SHA256 = "6496cc4393d4d3c6574f76eca231de5898c803b9067645591fd5c4d3e65aee84"
ENTITY_TABLES = ("person", "household", "tax_unit", "spm_unit", "family", "marital_unit")
# Stored person inputs that the join of the WIC draw is checked against. Each
# is an input with no formula in 2.2.2 and 2.154.0, so the simulation holds
# the stored 2024 value: core's ``build_from_dataset`` passes each stored
# column to ``set_input`` in stored row order, and the releases uprate only
# years after the dataset's own (``_apply_uprating`` in
# ``policyengine_us/data/economic_assumptions.py``). ``person_household_id``
# takes one value for each household.
CHECK_COLUMNS = ("age", "person_household_id")
PERIODS = (2024, 2026)

# (id, variable, kind, unit). ``sum`` is a weighted total; ``count_positive``
# is the weighted number of units with a positive value. The unit says what a
# row counts: dollars, or one of three counts. ``medicaid_enrollment`` and
# ``people_in_spm_poverty`` sum a true/false variable over people, so they
# count people. The first block follows the headline rows of Microcosm's
# compatibility scorer
# (microcosm.data.compatibility_recertification.HEADLINE_METRICS); the second
# adds programmes it does not list.
USD, SPM_UNITS, PEOPLE = "usd", "spm_units", "people"
UNITS = (USD, SPM_UNITS, PEOPLE)
PANEL = (
    ("income_tax_net", "income_tax", "sum", USD),
    ("ctc_total", "ctc", "sum", USD),
    ("eitc_total", "eitc", "sum", USD),
    ("social_security_total", "social_security", "sum", USD),
    ("snap_total", "snap", "sum", USD),
    ("snap_units", "snap", "count_positive", SPM_UNITS),
    ("ssi_total", "ssi", "sum", USD),
    ("medicaid_enrollment", "medicaid_enrolled", "sum", PEOPLE),
    ("medicaid_total", "medicaid", "sum", USD),
    ("state_income_tax_total", "state_income_tax", "sum", USD),
    ("medicare_part_d_irmaa_total", "income_adjusted_part_d_premium_surcharge", "sum", USD),
    ("medicare_cost_total", "medicare_cost", "sum", USD),
    ("adjusted_gross_income_total", "adjusted_gross_income", "sum", USD),
    ("wic_total", "wic", "sum", USD),
    ("tanf_total", "tanf", "sum", USD),
    ("refundable_ctc_total", "refundable_ctc", "sum", USD),
    ("employee_payroll_tax_total", "employee_payroll_tax", "sum", USD),
    ("premium_tax_credit_total", "premium_tax_credit", "sum", USD),
    ("household_net_income_total", "household_net_income", "sum", USD),
    ("people_in_spm_poverty", "person_in_poverty", "sum", PEOPLE),
)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_versions() -> dict[str, str | None]:
    names = (
        "policyengine-us",
        "policyengine-core",
        "spm-calculator",
        "microdf-python",
        "numpy",
        "pandas",
        "tables",
        "h5py",
        "huggingface-hub",
    )
    out: dict[str, str | None] = {}
    for name in names:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = None
    return out


def fetch_dataset() -> Path:
    from huggingface_hub import hf_hub_download

    path = Path(
        hf_hub_download(
            repo_id=DATASET_REPO,
            filename=DATASET_FILE,
            repo_type="dataset",
            revision=DATASET_REVISION,
        )
    )
    actual = sha256_of(path)
    if actual != DATASET_SHA256:
        raise SystemExit(
            f"{DATASET_FILE}@{DATASET_REVISION} has sha256 {actual}, expected {DATASET_SHA256}"
        )
    return path


def release_default_dataset() -> dict[str, str | None]:
    """The default dataset this release names, and the hash it certifies.

    Both measured releases check the file ``Microsimulation()`` loads against
    ``DEFAULT_DATASET_SHA256`` and raise on a mismatch. When that hash equals
    the measured file's, the simulation read the bytes this script hashed.
    """
    import policyengine_us.system as system

    return {
        "name": getattr(system, "DEFAULT_DATASET", None),
        "sha256": getattr(system, "DEFAULT_DATASET_SHA256", None),
    }


def require_measured_default() -> dict[str, str | None]:
    default = release_default_dataset()
    if default["sha256"] != DATASET_SHA256:
        raise SystemExit(
            f"this release's default dataset {default['name']} is certified as sha256 "
            f"{default['sha256']}, not the measured file's {DATASET_SHA256}"
        )
    return default


def stored_columns(path: Path) -> dict[str, list[str]]:
    import pandas as pd

    out: dict[str, list[str]] = {}
    with pd.HDFStore(str(path), "r") as store:
        for table in ENTITY_TABLES:
            out[table] = [str(c) for c in store.select(table, stop=1).columns]
    return out


# policyengine-core 3.34.10 and 3.37.2 warn when an input reaches a
# neutralized variable, and the warning quotes the input array itself
# (``Holder.set_input`` in ``policyengine_core/holders/holder.py``, lines
# 638-642 in both). The array's printed form shows stored values.
NEUTRALIZED_INPUT = re.compile(r"(The value you provided \().*(\) will be ignored\.)", re.DOTALL)


def loader_message(text: str) -> str:
    """A loader message with any input array it quotes withheld.

    Of what the two cores and the two releases log or warn while they build a
    simulation, only core's warning about an input to a neutralized variable
    quotes data; the rest name columns, parameters, files and counts.
    """
    return NEUTRALIZED_INPUT.sub(r"\1withheld\2", text)


class Captured(logging.Handler):
    """Collect what the loader says while it builds the simulation."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.messages.append(loader_message(f"{record.name}: {record.getMessage()}"))
        except Exception:  # pragma: no cover - never fail a run on a log line
            pass


def build_simulation(captured: Captured | None = None):
    from policyengine_us import Microsimulation

    handler = captured
    if handler is not None:
        logging.getLogger().addHandler(handler)
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            sim = Microsimulation()
        if handler is not None:
            handler.messages.extend(loader_message(f"warning: {w.category.__name__}: {w.message}") for w in caught)
    finally:
        if handler is not None:
            logging.getLogger().removeHandler(handler)
    return sim


def variable_table(sim) -> dict[str, bool]:
    """Each variable the release defines, mapped to whether it is computed.

    policyengine-core decides: a variable is computed when its own
    ``is_input_variable()`` is false.
    """
    return {
        name: not variable.is_input_variable()
        for name, variable in sim.tax_benefit_system.variables.items()
    }


def declared_sets() -> dict[str, list[str] | None]:
    """The release's own declarations about dataset columns, where it has them."""
    out: dict[str, list[str] | None] = {
        "DATASET_SOURCE_INPUTS": None,
        "REJECTED_DATASET_INPUTS": None,
    }
    try:
        import policyengine_us.spm as spm
    except Exception:
        return out
    for name in out:
        value = getattr(spm, name, None)
        if value is not None:
            out[name] = sorted(str(v) for v in value)
    return out


def measure_contract(sim, columns: dict[str, list[str]], messages: list[str]) -> dict:
    variables = variable_table(sim)
    by_table = {table: classify_columns(cols, variables) for table, cols in columns.items()}
    every = sorted({c for cols in columns.values() for c in cols})
    overall = classify_columns(every, variables)
    declared = declared_sets()
    required = declared["DATASET_SOURCE_INPUTS"]
    rejected = declared["REJECTED_DATASET_INPUTS"]
    unknown = set(overall["not_a_variable"])
    return {
        "stored_columns": len(every),
        "variables_defined": len(variables),
        "counts": {name: len(cols) for name, cols in overall.items()},
        "not_a_variable": overall["not_a_variable"],
        "computed_variable": overall["computed_variable"],
        "classes": overall,
        # How the release defines each stored column's name: "input",
        # "computed", or null when it defines no such variable.
        "definitions": {
            column: (None if column not in variables else "computed" if variables[column] else "input")
            for column in every
        },
        "tables": {table: sorted(cols) for table, cols in columns.items()},
        "by_table": by_table,
        "declared": declared,
        "required_source_inputs_missing": (
            None if required is None else sorted(set(required) - set(every))
        ),
        "rejected_inputs_stored": (
            None if rejected is None else sorted(set(rejected) & set(every))
        ),
        "loader_messages_total": len(messages),
        "loader_messages_naming_unknown_columns": [
            m[:600] for m in messages if any(name in m for name in unknown)
        ][:40],
        "loader_messages_sample": [m[:300] for m in messages[:20]],
    }


def weighted(sim, variable: str, period, kind: str) -> float:
    series = sim.calculate(variable, period)
    if kind == "sum":
        return float(series.sum())
    if kind == "count_positive":
        return float((series > 0).sum())
    if kind == "mean":
        return float(series.mean())
    raise ValueError(kind)


def measure_panel(sim, period: int) -> dict:
    defined = set(sim.tax_benefit_system.variables)
    rows = []
    for metric_id, variable, kind, unit in PANEL:
        row = {"period": period, "id": metric_id, "variable": variable, "kind": kind, "unit": unit}
        started = time.time()
        if variable not in defined:
            row.update(value=None, error="variable not defined in this release")
        else:
            try:
                value = weighted(sim, variable, period, kind)
                if math.isfinite(value):
                    row.update(value=value, error=None)
                else:
                    row.update(value=None, error=f"not a finite number: {value}")
            except Exception as exc:  # record every row, then fail the part
                # The row reaches the result file and the workflow log, and
                # the error's message may quote a stored value.
                row.update(value=None, error=withheld(exc))
        row["seconds"] = round(time.time() - started, 1)
        print(json.dumps(row), flush=True)
        rows.append(row)
    return {"period": period, "rows": rows}


def panel_errors(payload: dict) -> list[str]:
    """The rows of one measured panel year that hold no value."""
    return [f"{row['id']}: {row['error']}" for row in payload["rows"] if row["error"] is not None]


def panel_rows_that_raised(payload: dict) -> list[str]:
    """The ids of the rows whose calculation raised an error.

    These are failures, not refusals: the part exits 2 for them, as
    :func:`log_safe` does for any other error. A row this module refused,
    for a variable the release lacks or a value that is not finite, holds a
    message this module wrote; only :func:`withheld` writes ``WITHHELD``.
    """
    return [
        row["id"] for row in payload["rows"] if row["error"] is not None and row["error"].endswith(WITHHELD)
    ]


def measure_wic_as_loaded(sim, dataset: Path) -> dict:
    """WIC exactly as this release loads the dataset."""
    import pandas as pd

    period = 2024
    defined = set(sim.tax_benefit_system.variables)
    out: dict = {
        "period": period,
        "would_claim_wic_is_a_variable": "would_claim_wic" in defined,
        "takes_up_wic_if_eligible_is_a_variable": "takes_up_wic_if_eligible" in defined,
    }
    out["wic_as_loaded"] = weighted(sim, "wic", period, "sum")
    if "takes_up_wic_if_eligible" in defined:
        # The input is monthly. This is its January value, averaged over
        # every person with person weights.
        out["take_up_share_as_loaded"] = weighted(sim, "takes_up_wic_if_eligible", f"{period}-01", "mean")
    with pd.HDFStore(str(dataset), "r") as store:
        person = store.select("person", columns=["person_id", "would_claim_wic"])
    out["stored_draw_rows"] = int(len(person))
    # Read through boolean_draw, so a missing or malformed cell stops this
    # part with a count, not with a pandas error that quotes the cell.
    with log_safe("cannot read the stored draw"):
        draw = boolean_draw(person["would_claim_wic"].to_numpy())
    out["stored_draw_share_true_unweighted"] = float(draw.mean())
    return out


class Refusal(ValueError):
    """A refusal whose message this module wrote from counts, type names and
    column names, never from a stored value."""


WITHHELD = "with its message withheld because it may quote a stored value"


def withheld(exc: BaseException) -> str:
    """An error by its type name alone, for a message that may quote a
    stored value."""
    return f"{type(exc).__name__}, {WITHHELD}"


@contextlib.contextmanager
def log_safe(context: str):
    """Stop the part with a message that quotes no stored value.

    A :class:`Refusal` keeps its message and exits with status 1, as this
    module's own ``SystemExit("...")`` messages do: those are not an
    ``Exception``, so they pass through unchanged. Any other error, such as
    one from numpy, pandas or policyengine-core, may quote the value it failed
    on (cores 3.34.10 and 3.37.2 print the input array in their length and
    dtype errors), so only its type name reaches stderr, with no traceback,
    and the part exits with status 2. ``from None`` drops the original error from the exit.

    The two statuses keep a refusal apart from a failure for a caller that
    runs a part as a subprocess: ``exit_outcome`` in ``scripts/replay.py``
    (branch ``replay-register``) reads exit 1 with a message and no traceback
    as a refusal, and any other exit as a crash.
    """
    try:
        yield
    except Refusal as exc:
        raise SystemExit(f"{context}: {exc}") from None
    except Exception as exc:
        print(f"{context}: {withheld(exc)}", file=sys.stderr, flush=True)
        raise SystemExit(2) from None


# The range an int64 holds, and the largest magnitude below which a float
# holds every integer. A cast with ``astype("int64")`` wraps a uint64 above the
# int64 maximum onto a negative id (the uint64 maximum becomes -1) and turns a
# float beyond the int64 range into an arbitrary id, so two different ids
# could compare equal after it.
INT64_MIN, INT64_MAX = -(2**63), 2**63 - 1
# A float64 holds every integer below 2**53, a float32 every one below 2**24;
# from there on a whole float may stand for a neighbouring integer.
FLOAT_EXACT_LIMIT = 2**53


def float_exact_limit(dtype) -> int:
    """The magnitude below which a float of ``dtype`` holds every integer."""
    import numpy as np

    return 2 ** (np.finfo(dtype).nmant + 1)


def integer_ids(ids, side: str):
    """``ids`` as int64, refusing any id the cast cannot hold exactly.

    A cast with ``astype("int64")`` would turn 2.5 into 2, wrap the uint64
    maximum onto -1, and numpy's error for a malformed string quotes the
    string, so each id is checked first. An array of a signed integer type
    passes; one of an unsigned type passes when no id exceeds the int64
    maximum. Otherwise each value must be a Python or numpy integer in the
    int64 range, or a finite float with no fractional part (an HDF table can
    store integer ids as floats) whose magnitude is below the point where its
    float type stops holding every integer: 2**53 for a float64, 2**24 for a
    float32 (:func:`float_exact_limit`). A fractional or non-finite
    float, a string, bytes, a boolean or a missing value is refused. A list
    is read as Python objects, since numpy would turn a list holding 2**63
    and -1 into floats. Each message counts the refused ids and names their
    types.
    """
    import math

    import numpy as np

    array = ids if isinstance(ids, np.ndarray) else np.asarray(ids, dtype=object)
    if np.issubdtype(array.dtype, np.integer):
        if array.dtype.kind == "u" and array.size:
            beyond = int((array > INT64_MAX).sum())
            if beyond:
                raise Refusal(f"{side} ids outside the int64 range: {beyond}, of type {array.dtype.name}")
        return array.astype("int64")
    values = array.tolist()

    not_integer, outside, inexact = (
        "that are not integers",
        "outside the int64 range",
        "at or beyond the point where their float type stops holding every integer",
    )
    array_limit = float_exact_limit(array.dtype) if array.dtype.kind == "f" else FLOAT_EXACT_LIMIT

    def refusal(value) -> str | None:
        if isinstance(value, (bool, np.bool_)):
            return not_integer
        if isinstance(value, (int, np.integer)):
            return None if INT64_MIN <= int(value) <= INT64_MAX else outside
        if not (isinstance(value, (float, np.floating)) and math.isfinite(value) and float(value).is_integer()):
            return not_integer
        limit = float_exact_limit(value.dtype) if isinstance(value, np.floating) else array_limit
        return None if abs(float(value)) < limit else inexact

    refused: dict[str, list] = {reason: [] for reason in (not_integer, outside, inexact)}
    for value in values:
        reason = refusal(value)
        if reason is not None:
            refused[reason].append(value)
    if any(refused.values()):
        raise Refusal(
            "; ".join(
                f"{side} ids {reason}: {len(found)}, of type {', '.join(sorted({type(v).__name__ for v in found}))}"
                for reason, found in refused.items()
                if found
            )
        )
    return np.array(values, dtype="int64")


def join_checks(simulation_ids, stored_ids) -> dict:
    """What can be said about matching stored rows to the simulation's people.

    Each value is computed from the two id arrays, never set by hand:

    - ``stored_ids_unique`` and ``simulation_ids_unique``: no id repeats.
    - ``same_id_sets``: both sides hold the same ids.
    - ``same_row_order``: the stored table lists people in the simulation's
      order, id for id, as policyengine's ``_check_order`` requires. When ids
      are 0 to N-1 on both sides, a match on id is only right if this holds or
      the simulation read the stored ids, so :func:`checked_join` requires it.

    Raises :class:`Refusal` if an id on either side is not an integer or
    falls outside what int64 holds exactly (:func:`integer_ids`).
    """
    import numpy as np

    simulation_ids = integer_ids(simulation_ids, "the simulation's")
    stored_ids = integer_ids(stored_ids, "stored")
    stored_unique = len(np.unique(stored_ids)) == len(stored_ids)
    simulation_unique = len(np.unique(simulation_ids)) == len(simulation_ids)
    same_sets = (
        stored_unique
        and simulation_unique
        and len(stored_ids) == len(simulation_ids)
        and np.array_equal(np.sort(stored_ids), np.sort(simulation_ids))
    )
    return {
        "stored_ids_unique": bool(stored_unique),
        "simulation_ids_unique": bool(simulation_unique),
        "same_id_sets": bool(same_sets),
        "same_row_order": bool(same_sets and np.array_equal(stored_ids, simulation_ids)),
    }


def align_by_id(simulation_ids, stored_ids, stored_values):
    """Stored values in the simulation's row order, matched on a unique id.

    Raises :class:`Refusal`, a ``ValueError``, unless every id is an integer
    that int64 holds exactly (:func:`integer_ids`), each side's ids are
    unique and the two sides hold the same ids: a repeated or missing id
    would make the match ambiguous. :func:`join_checks` reports the same
    conditions as values.
    """
    import numpy as np

    simulation_ids = integer_ids(simulation_ids, "the simulation's")
    stored_ids = integer_ids(stored_ids, "stored")
    stored_values = np.asarray(stored_values)
    if len(stored_ids) != len(stored_values):
        raise Refusal("stored ids and stored values differ in length")
    checks = join_checks(simulation_ids, stored_ids)
    if not checks["stored_ids_unique"]:
        raise Refusal("stored ids repeat")
    if not checks["simulation_ids_unique"]:
        raise Refusal("the simulation's ids repeat")
    if not checks["same_id_sets"]:
        raise Refusal("the stored ids and the simulation's ids are not the same set")
    order = np.argsort(stored_ids, kind="stable")
    position = np.searchsorted(stored_ids[order], simulation_ids)
    return stored_values[order][position]


def checked_join(simulation_ids, stored_ids, stored_checks: dict, simulated_checks: dict) -> dict:
    """:func:`join_checks`, once the stored rows are shown to be the
    simulation's people, with the number of people whose stored value of each
    check column differs from the simulation's.

    Raises :class:`Refusal`, a ``ValueError``, unless every id is an integer
    that int64 holds exactly, no id repeats on either side, both sides hold
    the same ids, the stored table lists them in the simulation's order, and
    every check column's stored value, matched on id, equals the simulation's
    for every person. The messages give counts, type names and column names,
    never a stored value.

    :func:`measure_wic_with_stored_draw` passes as ``simulation_ids`` the ids
    policyengine-core carries with each loaded row
    (``populations["person"].ids``), so a loader that moves a row moves its id
    with it, and the order check sees the move. What the checks still cannot
    see: a loader that reorders people who share every checked value, and
    assigns both the population's ids and the modeled ``person_id`` by row
    position, still passes. Both then keep the stored order, and the check
    columns cannot tell those people apart. A loader that regenerated only
    the population's ids, and still passed the moved stored ``person_id`` to
    ``set_input``, stops at :func:`modeled_ids_rows_that_differ`.
    """
    import numpy as np

    checks = join_checks(simulation_ids, stored_ids)
    if not checks["stored_ids_unique"]:
        raise Refusal("stored ids repeat")
    if not checks["simulation_ids_unique"]:
        raise Refusal("the simulation's ids repeat")
    if not checks["same_id_sets"]:
        raise Refusal("the stored ids and the simulation's ids are not the same set")
    if not checks["same_row_order"]:
        raise Refusal("the stored table lists the ids in another order than the simulation")
    if set(stored_checks) != set(simulated_checks) or not stored_checks:
        raise Refusal("the stored and simulated check columns differ")
    differ = {}
    for column in sorted(stored_checks):
        simulated = np.asarray(simulated_checks[column])
        if len(simulated) != len(simulation_ids):
            raise Refusal(f"the simulation's {column} has another length than its ids")
        stored = align_by_id(simulation_ids, stored_ids, stored_checks[column])
        differ[column] = int((stored != simulated).sum())
    checks["check_column_rows_that_differ"] = differ
    failing = [f"stored {column} differs from the simulation's for {count} people" for column, count in differ.items() if count]
    if failing:
        raise Refusal("; ".join(failing) + " after the join")
    return checks


def modeled_ids_rows_that_differ(population_ids, modeled_ids) -> int:
    """The number of people whose modeled ``person_id`` differs from the id
    policyengine-core carries with their row, which must be 0.

    Both releases compute ``person_id`` from row position
    (``np.arange``), and the simulation holds the stored column only because
    core passes it to ``set_input``, which casts it to the variable's int32.
    The modeled ids must equal the carried ids row for row, so the two cannot
    disagree about who sits on a row.

    Raises :class:`Refusal` unless both are integers that int64 holds exactly
    (:func:`integer_ids`), of one length, equal on every row; the message
    gives a count.
    """
    population = integer_ids(population_ids, "the simulation's")
    modeled = integer_ids(modeled_ids, "the simulation's modeled")
    if len(modeled) != len(population):
        raise Refusal("the modeled person_id has another length than the simulation's ids")
    differ = int((modeled != population).sum())
    if differ:
        raise Refusal(f"the modeled person_id differs from the simulation's ids for {differ} people")
    return differ


def boolean_draw(values) -> "np.ndarray":
    """A stored true/false draw as booleans, refusing any missing value.

    ``astype(bool)`` would turn a missing value into ``True``. ACS-based
    files do store missing WIC draws, so a measurement refuses them rather
    than read them as take-up. A value other than true or false (or 1 and 0,
    which equal them) is refused too. It raises :class:`Refusal`, whose
    messages give counts and type names, never a stored value; both WIC parts
    read the draw through it inside :func:`log_safe`, so no cell reaches the
    workflow log.
    """
    import pandas as pd

    series = pd.Series(values)
    missing = int(series.isna().sum())
    if missing:
        raise Refusal(f"the stored draw has {missing} missing values")
    valid = series.map(lambda value: value in (True, False)).astype(bool)
    if not valid.all():
        types = sorted({type(value).__name__ for value in series[~valid].tolist()})
        raise Refusal(
            f"stored draw values that are neither true nor false: {int((~valid).sum())}, of type {', '.join(types)}"
        )
    return series.to_numpy().astype(bool)


def measure_wic_with_stored_draw(dataset: Path) -> dict:
    """WIC with the dataset's stored take-up draw applied.

    The dataset stores each person's WIC take-up draw as ``would_claim_wic``.
    A release that does not define that variable cannot read it. This applies
    the stored draw to ``takes_up_wic_if_eligible`` for each month of 2024 on
    a fresh simulation, before any benefit is calculated.

    It matches people on the ids policyengine-core carries with each loaded
    row, ``populations["person"].ids``, as policyengine's ``_check_order``
    does. Core 3.34.10 and 3.37.2 set them in ``build_from_dataset`` from the
    stored ``person_id``, in stored row order, so a loader that moves a row
    moves its id with it. The ids must be integers that int64 holds exactly,
    unique on both sides, cover the same people and come in the same order.
    The modeled ``person_id``, which both releases compute from row position,
    must equal them row for row (:func:`modeled_ids_rows_that_differ`). Each
    matched person's stored ``age`` and ``person_household_id`` must equal the
    simulation's (:func:`checked_join`), and a missing draw is refused. The
    join payload records which ids it used (``simulation_ids``), the dtype
    names of the stored ``person_id`` and of the population's ids, and the
    count of rows whose modeled ``person_id`` differs. A release that
    neutralizes ``takes_up_wic_if_eligible`` is refused before the draw is
    applied.

    What the checks still cannot see: a loader that reorders people who share
    every checked value, and assigns both the population's ids and the
    modeled ``person_id`` by row position, still passes. A refusal stops the
    part through
    :func:`log_safe`, so its message quotes no stored value.
    """
    import numpy as np
    import pandas as pd

    period = 2024
    months = [f"{period}-{m:02d}" for m in range(1, 13)]
    fresh = build_simulation()
    take_up = fresh.tax_benefit_system.variables.get("takes_up_wic_if_eligible")
    if take_up is None:
        raise SystemExit("this release has no takes_up_wic_if_eligible input")
    # Core ignores an input to a neutralized variable, and its warning quotes
    # the input array (``Holder.set_input``: lines 250-254 in core 3.32.10,
    # 638-642 in 3.34.10 and 3.37.2, the only warning there). The draw's
    # set_input runs after the build, outside the capture that withholds such
    # arrays, so the warning would print the stored draw, and the measurement
    # would not hold it.
    if take_up.is_neutralized:
        raise SystemExit("this release neutralizes takes_up_wic_if_eligible, so the stored draw cannot be applied")
    with pd.HDFStore(str(dataset), "r") as store:
        person = store.select("person", columns=["person_id", "would_claim_wic", *CHECK_COLUMNS])
    ids = fresh.populations["person"].ids
    modeled_ids = fresh.calculate("person_id", period).values
    simulated = {column: fresh.calculate(column, period).values for column in CHECK_COLUMNS}
    stored_ids = person["person_id"].to_numpy()
    with log_safe("cannot apply the stored draw"):
        checks = checked_join(
            ids,
            stored_ids,
            {column: person[column].to_numpy() for column in CHECK_COLUMNS},
            simulated,
        )
        checks["simulation_ids"] = "population"
        # Type names only. Core copies the stored column into the
        # population's ids with np.array, which keeps its dtype, so the two
        # should match; the repository records neither otherwise.
        checks["stored_person_id_dtype"] = np.asarray(stored_ids).dtype.name
        checks["simulation_ids_dtype"] = np.asarray(ids).dtype.name
        checks["modeled_person_id_rows_that_differ"] = modeled_ids_rows_that_differ(ids, modeled_ids)
        values = boolean_draw(align_by_id(ids, stored_ids, person["would_claim_wic"].to_numpy()))
    out: dict = {
        "person_ids_in_simulation": int(len(ids)),
        "person_ids_stored": int(len(person)),
        "join": checks,
        "stored_draw_missing": 0,
        "stored_draw_true_rows_applied": int(values.sum()),
    }
    for month in months:
        fresh.set_input("takes_up_wic_if_eligible", month, values)
    # The same measure as ``take_up_share_as_loaded``: the January input,
    # averaged over every person with person weights.
    out["take_up_share_with_stored_draw"] = weighted(fresh, "takes_up_wic_if_eligible", months[0], "mean")
    out["wic_with_stored_draw"] = weighted(fresh, "wic", period, "sum")
    return out


def write(path: Path, payload: dict) -> None:
    """Write one result file. Fails if it exists: no run reuses another's file."""
    with path.open("x") as handle:
        handle.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")


PARTS = ("contract", "panel", "wic_loaded", "wic_stored")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True, help="name of this environment, for example pinned or head")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--part",
        required=True,
        choices=PARTS,
        help="what to measure in this process; one part per process keeps memory bounded",
    )
    parser.add_argument("--period", type=int, choices=PERIODS, help="the year, for --part panel")
    args = parser.parse_args()
    if args.part == "panel" and args.period is None:
        parser.error("--part panel needs --period")

    started = time.time()
    # These stay outside log_safe: their messages quote the output folder,
    # the dataset's file name, revision and hashes, and the release's dataset
    # name, never a stored value, since nothing here reads the file beyond
    # hashing its bytes. An error keeps its traceback and exits 2, as every
    # error that is not a refusal does. The refusals of fetch_dataset and
    # require_measured_default, SystemExit("..."), are not an Exception: they
    # exit 1 with their message.
    try:
        args.out.mkdir(parents=True, exist_ok=True)
        dataset = fetch_dataset()
        default = require_measured_default()
    except Exception:
        traceback.print_exc()
        return 2
    failures: list[str] = []
    raised: list[str] = []

    # Everything that builds a simulation, reads the file, calculates or
    # writes runs inside log_safe: an error from the loader or the model may
    # quote a stored value, and this process's stderr reaches the workflow
    # log, and a caller that runs a part as a subprocess may keep it in a
    # result file.
    with log_safe(f"cannot measure the {args.part} part"):
        if args.part == "contract":
            environment = {
                "label": args.label,
                "packages": package_versions(),
                "python": sys.version.split()[0],
                "platform": platform.platform(),
                "dataset": {
                    "repo": DATASET_REPO,
                    "file": DATASET_FILE,
                    "revision": DATASET_REVISION,
                    "sha256": DATASET_SHA256,
                    "bytes": dataset.stat().st_size,
                },
                "release_default_dataset": default["name"],
                "release_default_dataset_sha256": default["sha256"],
                # Which run made these files, and with what code: the files
                # themselves say so, so nobody has to remember where they came from.
                "run": run_identity(os.environ),
                "code_sha256": file_hashes(ROOT, MEASUREMENT_CODE),
            }
            write(args.out / "environment.json", environment)
            print(json.dumps(environment, indent=2), flush=True)
            captured = Captured()
            sim = build_simulation(captured)
            write(args.out / "contract.json", measure_contract(sim, stored_columns(dataset), captured.messages))
        elif args.part == "panel":
            payload = measure_panel(build_simulation(), args.period)
            payload["seconds"] = round(time.time() - started, 1)
            write(args.out / f"panel-{args.period}.json", payload)
            failures = panel_errors(payload)
            raised = panel_rows_that_raised(payload)
        elif args.part == "wic_loaded":
            payload = measure_wic_as_loaded(build_simulation(), dataset)
            write(args.out / "wic-loaded.json", payload)
            print(json.dumps(payload, indent=2), flush=True)
        else:
            payload = measure_wic_with_stored_draw(dataset)
            write(args.out / "wic-stored.json", payload)
            print(json.dumps(payload, indent=2), flush=True)
    print(f"{args.part} done in {round(time.time() - started, 1)} s", flush=True)
    if failures:
        print("rows without a value:\n  " + "\n  ".join(failures), file=sys.stderr, flush=True)
        # A row whose calculation raised is a failure, so the part exits 2,
        # as log_safe does: a caller that reads exit 1 with a message and no
        # traceback as a refusal must not read a crash as one.
        return 2 if raised else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
