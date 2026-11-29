"""Replay Microcosm's stored-input register on two shipped defects.

The register (``packages/microcosm-data/src/microcosm/data/stored_inputs.py``
in PolicyEngine/microcosm) refuses a US H5 that stores a model-named column
the certified engine does not define. This script asks whether that name rule
catches two defects that shipped, and where it does not, what does:

1. **The WIC pair.** policyengine-us 2.2.1 on the national default
   ``populace_us_2024.h5`` (populace-us-2024-spm-20260915). The file stores
   the WIC take-up draw as ``would_claim_wic``, a name 2.2.1 does not define.
2. **The regional file.** ``populace_us_2024_acs_local.h5``, which
   policyengine 6.2.2 to 6.3.3 routed state and district regions to. The
   replay runs it under policyengine-us 2.2.1, policyengine-core 3.32.10 and
   spm-calculator 1.0.0, the runtime 6.2.2 to 6.2.5 pin; 6.2.6 to 6.3.3 kept
   policyengine-us 2.2.1 and spm-calculator 1.0.0 but pinned core 3.33.0.
   Its ``would_claim_wic`` has missing values (a), and it does not store
   ``is_spm_independent_minor_role`` (b).

Each part runs in its own process inside one locked environment
(``envs/replay``) and writes one JSON file into ``--out``. One workflow job
per file builds every environment and runs the parts ``JOBS`` lists:

- ``register``: Microcosm's ``h5_verdict`` under the installed engine, the
  reverse check that the file stores every name in the engine's
  ``DATASET_SOURCE_INPUTS``, and the HDF layout read from metadata. No row is
  read.
- ``wic_nulls``: rows and missing values of ``would_claim_wic``, by
  ``person_support_channel``, read column by column and checked against
  pandas' own reader on the same two columns.
- ``wic_mapping``: policyengine's real ``apply_legacy_input_renames`` on the
  stored column, under 6.2.3 (the shipped mapping) or 6.2.5 (the control).
- ``spm_composition``: spm-calculator 1.0.0's adult classification applied to
  the stored person columns, counted per SPM unit.
- ``spm_refusal``: the real 2.2.1 model on small whole-household subsets of
  the regional file built on the runner (and deleted there), or on the whole
  national file in a child process when the runner's memory allows.
- ``wic_pair``: ``scripts/measure.py --part wic_loaded`` and ``wic_stored``
  under 2.2.1 on the national file.

``--part combine`` joins every part into ``replay.json`` and ``replay.md``;
``--render`` rebuilds both from the part files and the timing logs in ``logs/``. Nothing here writes a row,
an id or a per-unit value: parts record names, counts, verdicts, sizes, and
exception types with a short allowlist of exact messages.

Only the standard library is imported at module level, so
``provenance.py check replay`` runs under a bare ``python3``.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import importlib
import importlib.metadata as metadata
import importlib.util
import inspect
import json
import logging
import os
import pickle
import platform
import re
import resource
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import warnings
from collections import Counter
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure  # noqa: E402
from rules import file_hashes, run_identity  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# The files that decide what a replay run produces. Each part stamps their
# hashes into its output, and a test fails while the committed replay carries
# other hashes than the tree. The Microcosm commit and the register file's
# hash are constants below, so changing either changes this file's hash.
REPLAY_CODE = (
    "scripts/replay.py",
    "scripts/rules.py",
    "scripts/measure.py",
    "envs/replay/engine-shipped.txt",
    "envs/replay/engine-shipped.lock.txt",
    "envs/replay/py-6.2.3.txt",
    "envs/replay/py-6.2.3.lock.txt",
    "envs/replay/py-6.2.5.txt",
    "envs/replay/py-6.2.5.lock.txt",
    "envs/replay/simapi-executor.pins.txt",
    ".github/workflows/replay.yml",
)

# PolicyEngine/microcosm main on 2026-11-17, the commit the Score workflow
# checks out. The register file is unchanged from there to 779452c3f (blob
# d20b6a4d at both); its sha256 comes from a read-only contents GET at this
# commit, and the replay refuses any other bytes.
MICROCOSM_SHA = "85d513bb550f49e3d934ade81350841b1b64cab1"
REGISTER_PATH = "packages/microcosm-data/src/microcosm/data/stored_inputs.py"
REGISTER_FILE_SHA256 = "76590c408c895ed8ee384264a7be79e4c8384850467edbd4990d507a13f0613a"
# Microcosm's name inventory of both files, "read from HDF metadata only".
INVENTORY_PATH = "packages/microcosm-data/tests/fixtures/stored_input_inventories.json"
INVENTORY_SHA256 = "1e31ed860abff3e3ffe0d8959ceb812a04238a8cefffa9be4cef52fd0668107e"
# How the replay loads the register, and why (recorded in every register part).
REGISTER_LOADING = (
    "compiled from the exact source bytes checked against the pinned SHA-256 "
    "and executed in a fresh module registered in sys.modules (@dataclass "
    "resolves its module there). Installing "
    "microcosm-data instead would add pydantic and microcosm-diagnostics, which "
    "its package __init__ imports, and its us extra pins policyengine-core "
    "3.32.5, so the environment would no longer be the shipped lock."
)

# The sim-api executor lock the shipped environments come from: the first
# merge whose beta deploy failed (sim-api#747, merge #733). The repository was
# PolicyEngine/policyengine-api-v2 then.
SIMAPI_LOCK = {
    "repository": "PolicyEngine/policyengine-sim-api",
    "path": "projects/policyengine-simulation-executor/uv.lock",
    "commit": "750cd3a401f64f867b7cde3eed27d755a1f3f8a3",
    "git_blob": "c757c33c23db4117b2cbf8c1555536fff8f85f74",
    "sha256": "530473a3ecadf931aa881e3e60d6acf9658e17bd0aa3994e4486a256540f8ea4",
}
SIMAPI_PINS = "envs/replay/simapi-executor.pins.txt"

FILES = {
    "national": {
        "repo": measure.DATASET_REPO,
        "file": measure.DATASET_FILE,
        "revision": measure.DATASET_REVISION,
        "sha256": measure.DATASET_SHA256,
        "bytes": 826_917_837,
        "inventory_key": "populace-us-2024-spm-20260915",
    },
    "regional": {
        "repo": "policyengine/populace-us",
        "file": "populace_us_2024_acs_local.h5",
        "revision": "populace-us-2024-buildo-acs-local-767312d60-20260923T074941Z",
        "sha256": "769756c31f3ca646d12c272511744dec04c0e68870c6946dd945fbba65b6a7ec",
        "bytes": 9_821_668_812,
        "inventory_key": "populace-us-2024-buildo-acs-local-767312d60-20260923T074941Z",
    },
}

ENVS = ("engine-shipped", "py-6.2.3", "py-6.2.5")
# Each job of the Replay workflow reads one file, builds every environment
# beside it, and runs these (environment, part) pairs in order, one process
# each. The workflow reads this through ``--parts-for`` and ``--envs-for``.
# One job per file downloads the 9.82 GB regional file once per run. The
# national model on the whole file runs last, so running out of memory there
# cannot stop another part.
JOBS = {
    "national": (
        ("engine-shipped", "register"),
        ("engine-shipped", "wic_nulls"),
        ("engine-shipped", "spm_composition"),
        ("py-6.2.3", "wic_mapping"),
        ("py-6.2.5", "wic_mapping"),
        ("engine-shipped", "wic_pair"),
        ("engine-shipped", "spm_refusal"),
    ),
    "regional": (
        ("engine-shipped", "register"),
        ("engine-shipped", "wic_nulls"),
        ("engine-shipped", "spm_composition"),
        ("py-6.2.3", "wic_mapping"),
        ("py-6.2.5", "wic_mapping"),
        ("engine-shipped", "spm_refusal"),
    ),
}
PARTS = ("register", "wic_nulls", "wic_mapping", "spm_composition", "spm_refusal", "wic_pair")

# spm-calculator 1.0.0's policyengine_adapter.py, whose adult rule
# spm_composition applies: its sha256 and the lines the brief cites. The part
# fails on other bytes or if the rule is not found there.
SPM_ADAPTER_SHA256 = "aa5c20cd94abd3287bec097e6f3544f1c822d708cf63cf34c9ce294c3a1e85f7"
SPM_RULE_LINES = {"spm_measurement_adults": 353, "adults_formula": 362}

# ``measurements.spm`` of the policyengine 6.2.3 bundle manifest
# (policyengine/data/bundle/manifest.json), as its resolve_spm_selection()
# returns it. The wic_mapping parts record that call's result under 6.2.3, and
# a test holds this constant to it.
SPM_CONFIG = {
    "forecast_content_sha256": "3d86d5c4c0423480e6b69b75d222ffa4a7a2639e4094df5ba2504af01be17173",
    "scenario": "ce_trend",
    "geography_kind": "county",
    "geography_id": None,
    "county_vintage": "2020",
    "as_of": None,
}
# sim-api's failing simulations asked for 2026.
SPM_PERIOD = 2026
# Households in each spm_refusal subset of the regional file.
SUBSET_HOUSEHOLDS = 200
# The national model runs on the whole file only when the runner reports at
# least this much available memory (MemAvailable, half of a 16 GB runner),
# and then in a child process, so the part records a kill for memory instead of dying.
NATIONAL_MODEL_MIN_AVAILABLE_KB = 8 << 20

# What the preflight expects. The combine shows each beside the measured value;
# no verdict depends on these.
CLAIMS = {
    "refused": ["medicare_part_b_premiums", "would_claim_wic"],
    "units_without_adult": {"national": 0, "regional": 5274},
    "regional_units_oldest_under_15": 1946,
    "wic_message_6_2_3": (
        "Cannot map stored 'would_claim_wic' onto 'takes_up_wic_if_eligible' "
        "for 2024: the stored column has missing values."
    ),
    "spm_code": "SPM_COMPOSITION_REQUIRED",
}
SPM_COMPOSITION_MESSAGE = (
    "SPM unit has no classified adult: supply source-backed independence or household head/spouse structure"
)
EXPECTED_EXCEPTION_MESSAGES = frozenset({CLAIMS["wic_message_6_2_3"], SPM_COMPOSITION_MESSAGE})
EXPECTED_EXCEPTION_CODES = frozenset({CLAIMS["spm_code"]})
STDERR_STATUSES = frozenset({"empty", "traceback", "withheld"})

ENTITY_TABLES = measure.ENTITY_TABLES
GROUPS = ("household", "tax_unit", "spm_unit", "family", "marital_unit")
ACS_CHANNEL = "acs_2024_1yr"
# Pinned Microcosm us_runtime/support_provenance.py defines asec and puf_tax_detail.
# us_runtime/base_pool.py assigns the ACS spine label defined in acs_pums.py.
SUPPORT_CHANNELS = frozenset({"asec", "puf_tax_detail", ACS_CHANNEL})
MISSING_LABEL = "<missing>"
OTHER_CHANNEL = "other"

# An object block is one pickled array, read whole. Refuse one larger than
# this before reading it.
MAX_OBJECT_BYTES = 2 << 30
SLAB_BYTES = 64 << 20


# ---------------------------------------------------------------------------
# Small helpers


def sha256_of(path: Path) -> str:
    return measure.sha256_of(Path(path))


def simapi_lock_url() -> str:
    return (
        f"https://raw.githubusercontent.com/{SIMAPI_LOCK['repository']}/"
        f"{SIMAPI_LOCK['commit']}/{SIMAPI_LOCK['path']}"
    )


def simapi_pins_text(raw: bytes) -> str:
    """``envs/replay/simapi-executor.pins.txt`` as the sim-api lock gives it.

    Every registry package of the uv lock, ``name==version``, in name order,
    under a header naming the lock. Raises ``ValueError`` unless the bytes are
    the pinned lock's.
    """
    import tomllib

    digest = hashlib.sha256(raw).hexdigest()
    if digest != SIMAPI_LOCK["sha256"]:
        raise ValueError(f"the sim-api lock has sha256 {digest}, expected {SIMAPI_LOCK['sha256']}")
    lock = tomllib.loads(raw.decode("utf-8"))
    pins = sorted((p["name"], p["version"]) for p in lock["package"] if "registry" in p.get("source", {}))
    header = [
        "# Every registry package of the sim-api executor lock, name==version, in name order.",
        f"# Source: {SIMAPI_LOCK['repository']} (then policyengine-api-v2) at {SIMAPI_LOCK['commit']},",
        f"# {SIMAPI_LOCK['path']}, git blob {SIMAPI_LOCK['git_blob']},",
        f"# sha256 {SIMAPI_LOCK['sha256']}.",
        "# Written by scripts/replay.py --pins; the Replay workflow regenerates it from the lock and fails on a difference.",
    ]
    return "\n".join(header + [f"{name}=={version}" for name, version in pins]) + "\n"


def read_pins(path: Path) -> dict[str, str]:
    """``name==version`` lines of a lock or pins file, comments skipped."""
    out = {}
    for line in Path(path).read_text().splitlines():
        if line and not line.startswith("#"):
            name, version = line.split("==")
            out[name] = version
    return out


def source_url(file_key: str) -> str:
    spec = FILES[file_key]
    return f"https://huggingface.co/datasets/{spec['repo']}/resolve/{spec['revision']}/{spec['file']}"


def part_file(part: str, file_key: str, env: str) -> str:
    """The name of one part's JSON file."""
    return f"{part.replace('_', '-')}.{file_key}.{env}.json"


def job_name(file_key: str) -> str:
    """One job per file; its folder and artifact take the file's key."""
    return file_key


def job_envs(file_key: str) -> list[str]:
    """The environments one job builds, in ENVS order."""
    used = {env for env, _ in JOBS[file_key]}
    return [env for env in ENVS if env in used]


def expected_part_files() -> list[str]:
    """Every part file a complete run writes, as ``<job>/parts/<file>``."""
    return [
        f"{job_name(file_key)}/parts/{part_file(part, file_key, env)}"
        for file_key, pairs in JOBS.items()
        for env, part in pairs
    ]


def package_versions() -> dict[str, str | None]:
    names = (
        "policyengine",
        "policyengine-us",
        "policyengine-core",
        "spm-calculator",
        "pandas",
        "numpy",
        "h5py",
        "tables",
        "microdf-python",
        "huggingface-hub",
    )
    out: dict[str, str | None] = {}
    for name in names:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = None
    return out


def replay_run_identity(environ) -> dict:
    """Stamp the checkout SHA and, separately, the workflow run's head SHA."""
    identity = run_identity(environ)
    head = environ.get("REPLAY_HEAD_SHA")
    if identity["github_event_name"] != "pull_request":
        head = identity["github_sha"]
    return {**identity, "github_head_sha": head}


def peak_rss_kb() -> dict[str, int]:
    """Peak resident set size of this process and of its reaped children.

    ``ru_maxrss`` is in kilobytes on Linux (bytes on macOS).
    """
    return {
        "self": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
        "children": int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss),
    }


# Keys that would place a value at a row of the data. No part writes them.
ROW_POSITION_KEYS = frozenset({"start", "stop", "row_position", "first_missing_row"})
# More numbers than this in one list could be ids or per-unit values.
MAX_NUMBERS_IN_A_LIST = 16


class ReplayRefusal(SystemExit):
    """A replay-authored refusal with an aggregate-only diagnostic."""


def expected_exception_code(code) -> bool:
    return isinstance(code, str) and code in EXPECTED_EXCEPTION_CODES


def exception_record(exc: BaseException) -> dict:
    """Keep the type and allowlisted codes and messages verbatim."""
    record = {"exception_type": type(exc).__name__}
    code = getattr(exc, "code", None)
    if expected_exception_code(code):
        record["code"] = code
    elif code is not None:
        record["code_withheld"] = True
    message = str(exc)
    if message in EXPECTED_EXCEPTION_MESSAGES:
        record["message"] = message
    return record


def record_level_paths(payload, path: str = "$") -> list[str]:
    """Places in a payload that could carry record-level values.

    Refuse row positions and long lists of numbers, which can carry rows or
    ids. Apply the exception allowlist and accept only categorical stderr
    diagnostics, even when a part bypasses the exception helper.
    """
    found = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            here = f"{path}.{key}"
            if key == "diagnostics":
                if not valid_diagnostics(value):
                    found.append(here)
                continue
            if (
                key in ROW_POSITION_KEYS
                or (key in {"message", "exception_message"} and (
                    not isinstance(value, str) or value not in EXPECTED_EXCEPTION_MESSAGES
                ))
                or (key == "code" and not expected_exception_code(value))
                or (key == "code_withheld" and value is not True)
                or (key == "stderr_status" and (not isinstance(value, str) or value not in STDERR_STATUSES))
                or (key != "stderr_status" and key.startswith("stderr") and value is not None)
                or (key == "reason" and value is not None)
                or (key == "difference" and isinstance(value, str))
            ):
                found.append(here)
            found += record_level_paths(value, here)
    elif isinstance(payload, (list, tuple)):
        numbers = sum(1 for value in payload if isinstance(value, (int, float)) and not isinstance(value, bool))
        if numbers > MAX_NUMBERS_IN_A_LIST:
            found.append(f"{path} ({numbers} numbers)")
        for i, value in enumerate(payload):
            found += record_level_paths(value, f"{path}[{i}]")
    return found


def write(path: Path, payload: dict) -> None:
    """Write one result file; fails if it exists or could carry record-level values."""
    found = record_level_paths(payload)
    if found:
        raise ReplayRefusal(f"{path.name} would carry record-level values; nothing was written")
    measure.write(path, payload)


def diagnostic_counts() -> dict:
    return {"stdout lines": 0, "stderr lines": 0, "warnings": {}, "logging": {}}


def valid_diagnostics(value) -> bool:
    def is_count(count):
        return type(count) is int and count >= 0

    def counts_by_name(entries):
        return isinstance(entries, dict) and all(
            isinstance(name, str) and is_count(count) for name, count in entries.items()
        )

    return (
        isinstance(value, dict)
        and value.keys() == diagnostic_counts().keys()
        and is_count(value["stdout lines"])
        and is_count(value["stderr lines"])
        and counts_by_name(value["warnings"])
        and isinstance(value["logging"], dict)
        and all(isinstance(name, str) and counts_by_name(levels) for name, levels in value["logging"].items())
    )


def count_category(counts: dict, category: str, name: str, level: str | None) -> None:
    names = counts[category] if level is None else counts[category].setdefault(name, {})
    key = name if level is None else level
    names[key] = names.get(key, 0) + 1


@contextmanager
def count_python_diagnostics(record):
    """Count warnings and log records before their text reaches a handler."""
    original_handle = logging.Logger.handle
    original_showwarnmsg = warnings._showwarnmsg

    def handle(logger, entry):
        if not logger.disabled and logger.filter(entry):
            record("logging", entry.name, entry.levelname)

    with warnings.catch_warnings():
        warnings.showwarning = lambda message, category, *args, **kwargs: record("warnings", category.__name__, None)
        # A dependency can use catch_warnings(record=True), which replaces showwarning.
        warnings._showwarnmsg = lambda entry: record("warnings", entry.category.__name__, None)
        logging.Logger.handle = handle
        try:
            yield
        finally:
            logging.Logger.handle = original_handle
            warnings._showwarnmsg = original_showwarnmsg


@contextmanager
def drain_pipe(consume):
    """Drain a pipe as a dependency writes, without keeping its output."""
    reader, writer = os.pipe()
    with os.fdopen(reader, "rb") as stream:
        thread = threading.Thread(target=consume, args=(stream,))
        thread.start()
        try:
            yield writer
        finally:
            os.close(writer)
            thread.join()


def line_pipe(counts: dict, key: str):
    def consume(stream):
        trailing = False
        while chunk := stream.read1(65536):
            counts[key] += chunk.count(b"\n")
            trailing = not chunk.endswith(b"\n")
        counts[key] += int(trailing)

    return drain_pipe(consume)


@contextmanager
def capture_diagnostics(counts: dict):
    """Count Python and native output while a part calls its dependencies."""
    flush_c_streams = ctypes.CDLL(None).fflush
    lock = threading.Lock()

    def record(*event):
        with lock:
            count_category(counts, *event)

    with ExitStack() as stack:
        for fd, name, redirect in ((1, "stdout", redirect_stdout), (2, "stderr", redirect_stderr)):
            writer = stack.enter_context(line_pipe(counts, f"{name} lines"))
            getattr(sys, name).flush()
            flush_c_streams(None)
            saved = os.dup(fd)
            stack.callback(os.close, saved)
            stack.callback(os.dup2, saved, fd)
            os.dup2(writer, fd)
            stream = stack.enter_context(os.fdopen(os.dup(writer), "w", buffering=1, errors="backslashreplace"))
            stack.enter_context(redirect(stream))
        stack.enter_context(count_python_diagnostics(record))
        try:
            yield
        finally:
            flush_c_streams(None)


def run_diagnostic_child(arguments: list[str]) -> tuple[int, dict]:
    """Count child streams and receive only warning classes and logger metadata."""
    counts = diagnostic_counts()

    def consume_categories(stream):
        for line in stream:
            count_category(counts, *json.loads(line))

    with ExitStack() as stack:
        stdout = stack.enter_context(line_pipe(counts, "stdout lines"))
        stderr = stack.enter_context(line_pipe(counts, "stderr lines"))
        categories = stack.enter_context(drain_pipe(consume_categories))
        done = subprocess.run(
            [sys.executable, "-u", str(Path(__file__).resolve()), "--diagnostic-fd", str(categories), *arguments],
            stdout=stdout, stderr=stderr, pass_fds=(categories,),
        )
    return done.returncode, counts


def diagnostic_child(fd: int, arguments: list[str]) -> int:
    """Forward diagnostic categories over a separate pipe from the child's streams."""
    lock = threading.Lock()
    with os.fdopen(fd, "w", buffering=1) as stream:
        os.set_inheritable(fd, False)

        def send(*event):
            with lock:
                stream.write(json.dumps(event) + "\n")

        with count_python_diagnostics(send):
            command, path, result, *args = arguments
            if command == "--run-measure":
                return run_measure(Path(path), Path(result), args)
            years, = args
            write(Path(result), run_model(Path(path), tuple(json.loads(years))))
    return 0


# ---------------------------------------------------------------------------
# HDF layout and the column reader


class StoredLayoutError(ValueError):
    """A stored table this reader cannot read faithfully."""


def _text(value) -> str | None:
    if isinstance(value, bytes):
        return value.decode("utf-8")
    if isinstance(value, str):
        return value
    if hasattr(value, "tobytes") and getattr(value, "dtype", None) is not None and value.dtype.kind == "S":
        return value.tobytes().decode("utf-8")
    return None


def _attr(obj, name):
    value = obj.attrs.get(name)
    text = _text(value)
    if text is not None:
        return text
    if value is None:
        return None
    try:
        return value.item()
    except AttributeError:
        return value


def _object_block_bytes(path: Path, dataset) -> int:
    """Size in bytes of the pickle a PyTables object block holds.

    A pandas object block is a PyTables ``VLArray`` of ``ObjectAtom`` with one
    row: the pickled block. Its first chunk starts with that row's HDF5
    variable-length reference: a 4-byte sequence length (here, bytes), then
    the global heap collection's address and the object's index. Reading those
    16 bytes measures the pickle without reading it.
    """
    import h5py

    if dataset.shape != (1,):
        raise StoredLayoutError(f"object block {dataset.name} has shape {dataset.shape}, not (1,)")
    if dataset.id.get_create_plist().get_nfilters():
        raise StoredLayoutError(f"object block {dataset.name} is filtered; its size cannot be read from metadata")
    if dataset.id.get_type().get_class() != h5py.h5t.VLEN:
        raise StoredLayoutError(f"object block {dataset.name} is not variable-length")
    info = dataset.id.get_chunk_info(0)
    with open(path, "rb") as handle:
        handle.seek(info.byte_offset)
        length, _address, _index = struct.unpack("<IQI", handle.read(16))
    return int(length)


def h5_layout(path: Path | str) -> dict[str, dict]:
    """Every top-level object of a pandas H5, from HDF metadata alone.

    A pandas ``format="fixed"`` frame stores ``axis0`` (column labels),
    ``axis1`` (the index) and, per block, ``blockN_items`` and
    ``blockN_values``. A numeric value block is an array of shape
    ``(rows, items)`` (``transposed``), a Boolean one an HDF5 bitfield, and an
    object block a one-row ``VLArray`` holding a pickle; ``value_type`` marks
    a pandas extension dtype such as ``str``. A ``format="table"`` frame
    stores one compound ``table`` dataset with a field per data column and
    per-column ``<name>_dtype`` and ``<name>_meta`` attributes. No row is read;
    an object block's size comes from its heap reference.
    """
    import h5py

    path = Path(path)
    out: dict[str, dict] = {}
    with h5py.File(path, "r") as h5:
        for key in h5:
            group = h5[key]
            if not isinstance(group, h5py.Group):
                out[key] = {"format": "dataset"}
                continue
            pandas_type = _attr(group, "pandas_type")
            if pandas_type == "frame":
                columns = [_text(label) for label in group["axis0"][()]]
                rows = int(group["axis1"].shape[0])
                blocks = []
                for b in range(int(_attr(group, "nblocks"))):
                    items = [_text(label) for label in group[f"block{b}_items"][()]]
                    dataset = group[f"block{b}_values"]
                    hdf_class = _attr(dataset, "CLASS")
                    block = {
                        "block": b,
                        "items": items,
                        "transposed": bool(_attr(dataset, "transposed")),
                        "value_type": _attr(dataset, "value_type"),
                        "shape": list(dataset.shape),
                    }
                    if hdf_class == "VLARRAY":
                        if _attr(dataset, "PSEUDOATOM") != "object":
                            raise StoredLayoutError(f"{key}: block {b} is a VLArray but not an object block")
                        block["kind"] = "object"
                        block["pickle_bytes"] = _object_block_bytes(path, dataset)
                    else:
                        type_class = dataset.id.get_type().get_class()
                        if block["value_type"] is not None:
                            block["kind"] = "unsupported"
                        elif type_class == h5py.h5t.BITFIELD:
                            block["kind"] = "bool"
                        elif type_class in (h5py.h5t.INTEGER, h5py.h5t.FLOAT):
                            block["kind"] = "numeric"
                        else:
                            block["kind"] = "unsupported"
                        block["dtype"] = "bool" if block["kind"] == "bool" else str(dataset.dtype)
                        block["chunked"] = dataset.chunks is not None
                    blocks.append(block)
                out[key] = {"format": "fixed", "rows": rows, "columns": columns, "blocks": blocks}
            elif pandas_type == "frame_table":
                table = group["table"]
                names = list(table.dtype.names)
                fields = {}
                for name in names[1:]:
                    fields[name] = {
                        "hdf_dtype": str(table.dtype.fields[name][0]),
                        "dtype": _attr(table, f"{name}_dtype"),
                        "meta": _attr(table, f"{name}_meta"),
                    }
                out[key] = {
                    "format": "table",
                    "rows": int(table.shape[0]),
                    "columns": names[1:],
                    "index_field": names[0],
                    "fields": fields,
                    "row_bytes": int(table.dtype.itemsize),
                    "encoding": _attr(group, "encoding"),
                    "errors": _attr(group, "errors"),
                    "nan_rep": _attr(group, "nan_rep"),
                }
            elif pandas_type in ("series", "series_table"):
                out[key] = {"format": "series" if pandas_type == "series" else "series_table"}
            else:
                out[key] = {"format": "unknown", "pandas_type": pandas_type}
    return out


def column_locations(layout: dict, columns) -> dict[str, dict]:
    """Where each column lives in one table's layout."""
    out = {}
    if layout["format"] == "fixed":
        for block in layout["blocks"]:
            for position, item in enumerate(block["items"]):
                out[item] = {
                    "block": block["block"],
                    "position": position,
                    "kind": block["kind"],
                    "items_in_block": len(block["items"]),
                    "value_type": block["value_type"],
                    **({"dtype": block["dtype"]} if "dtype" in block else {}),
                    **({"pickle_bytes": block["pickle_bytes"]} if "pickle_bytes" in block else {}),
                }
    elif layout["format"] == "table":
        out = {name: dict(spec) for name, spec in layout["fields"].items()}
    else:
        raise StoredLayoutError(f"not a pandas frame: {layout['format']}")
    missing = [column for column in columns if column not in out]
    if missing:
        raise StoredLayoutError(f"columns not stored: {missing}")
    return {column: out[column] for column in columns}


def _slab_rows(width_bytes: int, slab_bytes: int) -> int:
    return max(1, slab_bytes // max(1, width_bytes))


def _hdf_row_positions(rows, n_rows):
    """Give h5py increasing positions and keep the caller's output order."""
    import numpy as np

    positions = np.asarray(rows, dtype=np.int64)
    positions = np.where(positions < 0, positions + n_rows, positions)
    if np.any((positions < 0) | (positions >= n_rows)):
        raise IndexError("row position outside the stored frame")
    if np.all(positions[1:] > positions[:-1]):
        return positions, slice(None)
    return np.unique(positions, return_inverse=True)


def _read_numeric(dataset, positions, rows, slab_bytes: int, as_bool: bool):
    """Columns ``positions`` of a ``(rows, items)`` value block, slab by slab."""
    import numpy as np

    n_rows = dataset.shape[0]
    step = _slab_rows(len(positions) * dataset.dtype.itemsize, slab_bytes)
    dtype = np.bool_ if as_bool else dataset.dtype
    positions_in_output = {position: i for i, position in enumerate(positions)}
    column_spans = []
    for position in sorted(positions_in_output):
        if column_spans and column_spans[-1].stop == position:
            column_spans[-1] = slice(column_spans[-1].start, position + 1)
        else:
            column_spans.append(slice(position, position + 1))

    if rows is None:
        row_spans = [slice(start, min(n_rows, start + step)) for start in range(0, n_rows, step)]
        row_selections = ((span, span) for span in row_spans)
        count, output_order = n_rows, slice(None)
    else:
        rows, output_order = _hdf_row_positions(rows, n_rows)
        count = len(rows)
        row_selections = ((rows[start:start + step], slice(start, start + step)) for start in range(0, count, step))

    out = np.empty((len(positions), count), dtype=dtype)
    for source_rows, output_rows in row_selections:
        for span in column_spans:
            output_columns = [positions_in_output[p] for p in range(span.start, span.stop)]
            slab = dataset[source_rows, span]
            out[output_columns, output_rows] = slab.T != 0 if as_bool else slab.T
    return out[:, output_order]


def _object_block_frame(dataset, block: dict, max_object_bytes: int):
    """One object block as the frame pandas builds from it.

    This repeats pandas 3's ``BlockManagerFixed.read`` for one block: unpickle
    the stored array (``ObjectAtom``), apply ``value_type`` if set, then
    ``DataFrame(values.T)`` and the block-wide string check. PyTables
    unpickles the same bytes when pandas reads the file.
    """
    import numpy as np
    import pandas as pd

    if block["pickle_bytes"] > max_object_bytes:
        raise StoredLayoutError(
            f"object block {block['block']} holds {block['pickle_bytes']} bytes, over the "
            f"{max_object_bytes}-byte limit; it was not read"
        )
    raw = dataset[0]
    if len(raw) != block["pickle_bytes"]:
        raise StoredLayoutError(f"object block {block['block']}: read {len(raw)} bytes, metadata said {block['pickle_bytes']}")
    stored = pickle.loads(raw.tobytes())
    if not block["transposed"]:
        raise StoredLayoutError(f"object block {block['block']} is not transposed")
    if block["value_type"] is not None:
        values = pd.array(stored, dtype=block["value_type"])
        frame = pd.DataFrame(values.T, columns=block["items"], copy=False)
        return frame
    values = np.asarray(stored).T
    frame = pd.DataFrame(values.T, columns=block["items"], copy=False)
    from pandas._config import using_string_dtype
    from pandas._libs.lib import is_string_array

    if using_string_dtype() and isinstance(values, np.ndarray) and is_string_array(values, skipna=True):
        frame = frame.astype(pd.StringDtype(na_value=np.nan))
    return frame


def _read_fixed(path, key, layout, columns, rows, max_object_bytes, slab_bytes):
    import h5py
    import numpy as np
    import pandas as pd

    where = column_locations(layout, columns)
    series = {}
    with h5py.File(path, "r") as h5:
        group = h5[key]
        by_block: dict[int, list[str]] = {}
        for column in columns:
            by_block.setdefault(where[column]["block"], []).append(column)
        for b, wanted in by_block.items():
            block = layout["blocks"][b]
            dataset = group[f"block{b}_values"]
            if block["kind"] in ("numeric", "bool"):
                if not block["transposed"] or len(dataset.shape) != 2:
                    raise StoredLayoutError(f"{key}: block {b} is not a transposed 2-D array")
                positions = [where[column]["position"] for column in wanted]
                values = _read_numeric(dataset, positions, rows, slab_bytes, as_bool=block["kind"] == "bool")
                for column, row in zip(wanted, values):
                    series[column] = pd.Series(row, name=column)
            elif block["kind"] == "object":
                frame = _object_block_frame(dataset, block, max_object_bytes)
                for column in wanted:
                    values = frame[column]
                    if rows is not None:
                        values = values.iloc[np.asarray(rows, dtype=np.int64)]
                    series[column] = values.reset_index(drop=True).rename(column)
                del frame
            else:
                raise StoredLayoutError(f"{key}: block {b} holds a kind this reader does not read")
    return pd.DataFrame({column: series[column] for column in columns})


def _convert_table_field(values, spec: dict, layout: dict):
    """A ``format="table"`` field as pandas reads it."""
    import numpy as np
    import pandas as pd

    dtype = spec["dtype"] or ""
    meta = spec["meta"]
    values = np.asarray(values)
    if values.ndim != 1 or meta not in (None, "N.", "str", "string"):
        raise StoredLayoutError(f"table field of dtype {dtype!r} with metadata {meta!r} is not read by this reader")
    if dtype == "bool" and meta in (None, "N."):
        return pd.Series(values != 0)
    if values.dtype.kind == "S" and (dtype in ("str", "string") or dtype.startswith("bytes")):
        encoding = layout["encoding"] or "UTF-8"
        errors = layout["errors"] or "strict"
        nan_rep = layout["nan_rep"] if layout["nan_rep"] is not None else "nan"
        decoded = np.array([v.decode(encoding, errors) for v in values], dtype=object)
        decoded[decoded == nan_rep] = np.nan
        frame = pd.DataFrame(decoded.reshape(-1, 1), copy=False)
        series = frame[0]
        if spec["meta"] in ("str", "string"):
            series = series.astype(spec["meta"])
        return series
    if values.dtype.kind in "iuf" and dtype == values.dtype.name and meta in (None, "N."):
        return pd.Series(values)
    raise StoredLayoutError(f"table field of dtype {dtype!r} is not read by this reader")


def _read_table(path, key, layout, columns, rows, slab_bytes):
    import h5py
    import numpy as np
    import pandas as pd

    column_locations(layout, columns)
    out = {}
    with h5py.File(path, "r") as h5:
        dataset = h5[key]["table"]
        n_rows = dataset.shape[0]
        step = _slab_rows(layout["row_bytes"], slab_bytes)
        if rows is not None:
            rows, output_order = _hdf_row_positions(rows, n_rows)
        for column in columns:
            if rows is None:
                parts = [dataset.fields(column)[start : min(n_rows, start + step)] for start in range(0, n_rows, step)]
                values = np.concatenate(parts) if parts else dataset.fields(column)[0:0]
            else:
                values = dataset.fields(column)[rows][output_order]
            out[column] = _convert_table_field(values, layout["fields"][column], layout).rename(column)
    return pd.DataFrame(out)


def read_columns(
    path: Path | str,
    key: str,
    columns,
    *,
    rows=None,
    layout: dict | None = None,
    max_object_bytes: int = MAX_OBJECT_BYTES,
    slab_bytes: int = SLAB_BYTES,
):
    """Some columns of one stored pandas frame, as pandas would read them.

    Selects numeric and Boolean fixed-format rows and columns in HDF slabs.
    HDF5 may load whole physical chunks. Object columns require unpickling
    their whole block after measuring it, and the table format projects fields
    from compound rows. ``rows`` selects row positions in the caller's order. Use
    pandas dtypes for supported fields and refuse unsupported ones. Return a
    fresh ``RangeIndex``.
    """
    path = Path(path)
    columns = list(columns)
    if layout is None:
        layout = h5_layout(path)[key]
    if layout["format"] == "fixed":
        return _read_fixed(path, key, layout, columns, rows, max_object_bytes, slab_bytes)
    if layout["format"] == "table":
        return _read_table(path, key, layout, columns, rows, slab_bytes)
    raise StoredLayoutError(f"{key} is not a pandas frame ({layout['format']})")


def read_index(path: Path | str, key: str, rows=None, layout: dict | None = None):
    """Read the numeric index labels of one frame, at ``rows`` if given."""
    import h5py

    layout = layout or h5_layout(path)[key]
    with h5py.File(path, "r") as h5:
        if layout["format"] == "fixed":
            dataset = labels = h5[key]["axis1"]
            kind = _attr(dataset, "kind")
        else:
            dataset = h5[key]["table"]
            index = layout["index_field"]
            kind = _attr(dataset, f"{index}_kind")
            labels = dataset.fields(index)
        if kind not in ("integer", "float"):
            raise StoredLayoutError(f"{key}: index of kind {kind!r} is not read by this reader")
        if rows is None:
            return labels[()]
        rows, output_order = _hdf_row_positions(rows, dataset.shape[0])
        return labels[rows][output_order]


def column_kinds(layout: dict) -> dict[str, str]:
    """Each column's storage kind: block kind and dtype, or table dtype."""
    if layout["format"] == "fixed":
        out = {}
        for block in layout["blocks"]:
            kind = block["kind"] if block["kind"] != "numeric" else block["dtype"]
            if block["kind"] == "object":
                kind = f"object:{block['value_type'] or 'object'}"
            for item in block["items"]:
                out[item] = kind
        return {column: out[column] for column in layout["columns"]}
    return {name: spec["dtype"] for name, spec in layout["fields"].items()}


def time_period(path: Path | str) -> int:
    import pandas as pd

    with pd.HDFStore(str(path), "r") as store:
        return int(store["_time_period"].iloc[0])


def layout_summary(layout: dict) -> dict:
    """The layout facts a report needs: no column lists for wide blocks."""
    out = {}
    for key, spec in layout.items():
        entry = {"format": spec["format"]}
        if spec["format"] == "fixed":
            entry["rows"] = spec["rows"]
            entry["columns"] = len(spec["columns"])
            entry["blocks"] = [
                {
                    "block": block["block"],
                    "kind": block["kind"],
                    "dtype": block.get("dtype"),
                    "value_type": block["value_type"],
                    "items": len(block["items"]),
                    **({"pickle_bytes": block["pickle_bytes"]} if "pickle_bytes" in block else {}),
                    **({"only_item": block["items"][0]} if len(block["items"]) == 1 else {}),
                }
                for block in spec["blocks"]
            ]
        elif spec["format"] == "table":
            entry["rows"] = spec["rows"]
            entry["columns"] = len(spec["columns"])
            entry["row_bytes"] = spec["row_bytes"]
            entry["field_dtypes"] = dict(sorted(Counter(f["dtype"] for f in spec["fields"].values()).items()))
        out[key] = entry
    return out


# ---------------------------------------------------------------------------
# Pure rules


def classified_adults(age, role):
    """spm-calculator 1.0.0's adult test for each person.

    ``(age >= 18) | ((age >= 15) & role)``
    (``spm_calculator/policyengine_adapter.py``, ``spm_measurement_adults``).
    """
    import numpy as np

    age = np.asarray(age, dtype=float)
    role = np.asarray(role, dtype=bool)
    return (age >= 18) | ((age >= 15) & role)


def fallback_role(head, spouse=None):
    """The role's formula when no role is stored: head or spouse.

    ``is_household_spouse`` is a plain input that defaults to false.
    """
    import numpy as np

    head = np.asarray(head, dtype=bool)
    return head if spouse is None else head | np.asarray(spouse, dtype=bool)


def unit_composition(unit_ids, age, role) -> dict:
    """Per SPM unit: classified adults and the oldest member's age.

    Returns the sorted unit ids, the number of classified adults in each and
    each unit's oldest age (NaN ages count as not adult and are ignored for
    the oldest age, which is NaN when every age is).
    """
    import numpy as np

    unit_ids = np.asarray(unit_ids)
    age = np.asarray(age, dtype=float)
    units, inverse = np.unique(unit_ids, return_inverse=True)
    adults = np.bincount(inverse, weights=classified_adults(age, role), minlength=len(units)).astype(np.int64)
    members = np.bincount(inverse, minlength=len(units)).astype(np.int64)
    oldest = np.full(len(units), -np.inf)
    np.fmax.at(oldest, inverse, age)
    oldest[np.isneginf(oldest)] = np.nan
    return {"units": units, "adults": adults, "members": members, "oldest": oldest}


def composition_counts(unit_ids, age, role) -> dict:
    """Counts of SPM units with no classified adult."""
    import numpy as np

    comp = unit_composition(unit_ids, age, role)
    failing = comp["adults"] < 1
    under_15 = failing & (comp["oldest"] < 15)
    return {
        "units": int(len(comp["units"])),
        "units_without_adult": int(failing.sum()),
        "units_without_adult_oldest_under_15": int(under_15.sum()),
        "units_without_adult_with_a_member_aged_15_to_17": int((failing & (comp["oldest"] >= 15)).sum()),
        "units_without_adult_all_ages_missing": int((failing & np.isnan(comp["oldest"])).sum()),
        "units_oldest_under_15": int((comp["oldest"] < 15).sum()),
        "units_without_adult_by_size": {
            str(size): int(count)
            for size, count in sorted(Counter(comp["members"][failing].tolist()).items())
        },
    }


def failing_unit_ids(unit_ids, age, role):
    """The ids of SPM units with no classified adult, sorted."""
    comp = unit_composition(unit_ids, age, role)
    return comp["units"][comp["adults"] < 1]


def spread(values, k: int):
    """``k`` values spread evenly across a sorted array (all of them if fewer)."""
    import numpy as np

    values = np.asarray(values)
    if k >= len(values):
        return values
    positions = np.unique(np.linspace(0, len(values) - 1, k).round().astype(np.int64))
    return values[positions]


def household_closure(person_household, person_groups: dict, households):
    """The smallest superset of ``households`` that splits no group.

    ``person_groups`` maps each group to every person's group id. A group
    whose members live in a selected household pulls in every household its
    members live in, until nothing changes. Returns the sorted households and
    the number of rounds.
    """
    import numpy as np

    person_household = np.asarray(person_household)
    selected = np.unique(np.asarray(households))
    rounds = 0
    while True:
        rounds += 1
        members = np.isin(person_household, selected)
        grown = selected
        for ids in person_groups.values():
            ids = np.asarray(ids)
            touched = np.isin(ids, np.unique(ids[members]))
            grown = np.union1d(grown, person_household[touched])
        if len(grown) == len(selected):
            return selected, rounds
        selected = grown


def support_channel_labels(values) -> tuple:
    """Map stored channels to publishable labels and count distinct unknown values."""
    missing = values.isna()
    other = ~missing & ~values.isin(SUPPORT_CHANNELS)
    labels = values.astype(object).mask(missing, MISSING_LABEL).mask(other, OTHER_CHANNEL)
    return labels, int(values[other].nunique())


def nulls_by_label(isna, labels) -> dict[str, dict[str, int]]:
    """Count rows and missing values per publishable label."""
    import numpy as np
    import pandas as pd

    isna = np.asarray(isna, dtype=bool)
    out: dict[str, dict[str, int]] = {}
    for label, group in pd.Series(isna).groupby(labels.to_numpy(), sort=True):
        out[str(label)] = {"rows": int(len(group)), "nulls": int(group.sum())}
    return dict(sorted(out.items()))


def value_types(series) -> dict[str, dict[str, int]]:
    """How many stored values of each Python type, split by missing or not."""
    import pandas as pd

    if series.dtype != object:
        return {"dtype": {str(series.dtype): int(len(series))}}
    isna = series.isna().to_numpy()
    kinds = series.map(lambda value: type(value).__name__).to_numpy()
    return {
        "present": dict(sorted(Counter(kinds[~isna].tolist()).items())),
        "missing": dict(sorted(Counter(kinds[isna].tolist()).items())),
    }


# ---------------------------------------------------------------------------
# The dataset each part reads


def dataset(file_key: str, h5: str | None) -> tuple[Path, dict]:
    """The file's local path, checked against its size and sha256."""
    spec = FILES[file_key]
    if h5 is None:
        if file_key != "national":
            raise ReplayRefusal("--h5 is required for the regional file")
        path = measure.fetch_dataset()
    else:
        path = Path(h5)
    size = path.stat().st_size
    if size != spec["bytes"]:
        raise ReplayRefusal(f"{path} has {size} bytes, expected {spec['bytes']}")
    digest = sha256_of(path)
    if digest != spec["sha256"]:
        raise ReplayRefusal(f"{path} has sha256 {digest}, expected {spec['sha256']}")
    identity = {key: spec[key] for key in ("repo", "file", "revision", "sha256", "bytes")}
    identity["sha256_checked_in_this_part"] = True
    return path, identity


def load_register(microcosm: Path):
    """Compile and execute the verified source bytes of Microcosm's register."""
    path = Path(microcosm) / REGISTER_PATH
    source_bytes = path.read_bytes()
    digest = hashlib.sha256(source_bytes).hexdigest()
    if digest != REGISTER_FILE_SHA256:
        raise ReplayRefusal(f"{path} has sha256 {digest}, expected {REGISTER_FILE_SHA256}")
    name = f"microcosm_stored_inputs_{MICROCOSM_SHA[:9]}"
    code = compile(source_bytes, str(path), "exec")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(code, module.__dict__)
    return module


def load_inventory(microcosm: Path) -> dict:
    """Microcosm's name inventory of both files, after checking its bytes."""
    path = Path(microcosm) / INVENTORY_PATH
    digest = sha256_of(path)
    if digest != INVENTORY_SHA256:
        raise ReplayRefusal(f"{path} has sha256 {digest}, expected {INVENTORY_SHA256}")
    return json.loads(path.read_text())


def source_lines(func, *needles: str) -> dict:
    """A function's file and line range, and the first line holding each needle."""
    lines, start = inspect.getsourcelines(func)
    path = Path(inspect.getsourcefile(func))
    parts = path.parts
    top = func.__module__.split(".")[0]
    relative = "/".join(parts[parts.index(top) :]) if top in parts else path.name
    out = {"file": relative, "line": start, "end": start + len(lines) - 1, "file_sha256": sha256_of(path)}
    for needle in needles:
        found = [start + i for i, line in enumerate(lines) if needle in line]
        out[needle] = found[0] if found else None
    return out


# ---------------------------------------------------------------------------
# Parts


def part_register(path: Path, file_key: str, microcosm: Path) -> dict:
    module = load_register(microcosm)
    engine = module.installed_us_engine()
    verdict = module.h5_verdict(path, engine=engine)
    verdict["path"] = FILES[file_key]["file"]
    tables = module.h5_stored_tables(path)
    every = {column for names in tables.values() for column in names}
    person = set(tables.get("person", ()))
    import policyengine_us.spm as spm

    declared = sorted(str(name) for name in spm.DATASET_SOURCE_INPUTS)
    missing = sorted(set(declared) - person)
    renamed = (every - {"would_claim_wic"}) | ({"takes_up_wic_if_eligible"} if "would_claim_wic" in every else set())
    inventory = load_inventory(microcosm)["files"].get(FILES[file_key]["inventory_key"])
    differences = {}
    if inventory is not None:
        for table in sorted(set(inventory["tables"]) | set(tables)):
            stored = list(tables.get(table, ()))
            listed = list(inventory["tables"].get(table, ()))
            if stored != listed:
                differences[table] = {
                    "only_stored": sorted(set(stored) - set(listed)),
                    "only_listed": sorted(set(listed) - set(stored)),
                    "same_set_other_order": set(stored) == set(listed),
                }
    names = ("would_claim_wic", "takes_up_wic_if_eligible", "is_spm_independent_minor_role", "is_household_head", "is_household_spouse", "medicare_part_b_premiums")
    layout = h5_layout(path)
    return {
        "register": {
            "microcosm_sha": MICROCOSM_SHA,
            "path": REGISTER_PATH,
            "file_sha256": REGISTER_FILE_SHA256,
            "register_sha256": module.register_sha256(),
            "entries": len(module.US_STORED_NON_VARIABLE_COLUMNS),
            "loading": REGISTER_LOADING,
        },
        "engine": engine.label,
        "engine_variables": len(engine.variables),
        "verdict": verdict,
        "undefined_stored_inputs": list(module.undefined_stored_inputs(every, engine_variables=engine.variables)),
        "reverse_source_input_check": {
            "declared_by": "policyengine_us.spm.DATASET_SOURCE_INPUTS",
            "declared": declared,
            "missing_from_person_table": missing,
            "passed": not missing,
        },
        "rejected_dataset_inputs_stored": sorted(set(map(str, spm.REJECTED_DATASET_INPUTS)) & every),
        "wic_under_its_live_name": {
            "what": "the name rule on the same stored columns with would_claim_wic renamed takes_up_wic_if_eligible",
            "refused": list(module.undefined_stored_inputs(renamed, engine_variables=engine.variables)),
        },
        "stored": {name: name in every for name in names},
        "engine_defines": {name: name in engine.variables for name in names},
        "inventory": {
            "path": INVENTORY_PATH,
            "sha256": sha256_of(Path(microcosm) / INVENTORY_PATH),
            "key": FILES[file_key]["inventory_key"],
            "listed": inventory is not None,
            "matches_stored_tables": inventory is not None and not differences,
            "differences": differences,
        },
        "layout": layout_summary(layout),
    }


def _compare_series(mine, theirs) -> dict:
    import pandas as pd

    try:
        pd.testing.assert_series_equal(mine.reset_index(drop=True), theirs.reset_index(drop=True), check_names=False)
        return {"equal": True}
    except AssertionError as exc:
        return {"equal": False, **exception_record(exc)}


def _pandas_block_frame(storer, block: int, start, stop):
    """One fixed-format block, read and built by pandas' own code.

    The storer's ``read_array`` and ``read_index`` read the block (PyTables
    unpickles an object block whole and slices it); the frame and the
    block-wide string cast are pandas 3's ``BlockManagerFixed.read``, for this
    one block.
    """
    import numpy as np
    import pandas as pd
    from pandas._config import using_string_dtype
    from pandas._libs.lib import is_string_array

    items = pd.Index(storer.read_index(f"block{block}_items"))
    values = storer.read_array(f"block{block}_values", start=start, stop=stop)
    frame = pd.DataFrame(values.T, columns=items, copy=False)
    if using_string_dtype() and isinstance(values, np.ndarray) and is_string_array(values, skipna=True):
        frame = frame.astype(pd.StringDtype(na_value=np.nan))
    return frame


def reader_check(path: Path, key: str, layout: dict, columns, frame, slab_bytes: int = SLAB_BYTES) -> dict:
    """The column reader against pandas' own HDF reader, whole column by column.

    pandas never holds the whole table. A table-format column comes through
    ``HDFStore.select_column`` in row slabs of ``slab_bytes``: PyTables reads
    each slab's whole rows and pandas keeps the one field. A fixed-format
    column comes through the storer's ``read_array`` on its own block only:
    an object block whole, a numeric or Boolean block in row slabs. The
    check records no row position.
    """
    import numpy as np
    import pandas as pd

    out: dict = {"columns": {}}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pd.HDFStore(str(path), "r") as store:
            if layout["format"] == "table":
                n_rows = layout["rows"]
                step = _slab_rows(layout["row_bytes"], slab_bytes)
                spans = [(start, min(n_rows, start + step)) for start in range(0, n_rows, step)] or [(0, 0)]
                for column in columns:
                    pieces = [store.select_column(key, column, start=start, stop=stop) for start, stop in spans]
                    theirs = pieces[0] if len(pieces) == 1 else pd.concat(pieces, ignore_index=True)
                    out["columns"][column] = {
                        "pandas_read": f"HDFStore.select_column in {len(spans)} row slabs",
                        "rows_compared": int(len(theirs)),
                        **_compare_series(frame[column], theirs),
                    }
                    del theirs, pieces
            else:
                storer = store.get_storer(key)
                where = column_locations(layout, columns)
                by_block: dict[int, list[str]] = {}
                for column in columns:
                    by_block.setdefault(where[column]["block"], []).append(column)
                for b, wanted in by_block.items():
                    block = layout["blocks"][b]
                    n_rows = layout["rows"]
                    if block["kind"] == "object" or n_rows == 0:
                        spans = [(None, None)]
                    else:
                        step = _slab_rows(len(block["items"]) * np.dtype(block["dtype"]).itemsize, slab_bytes)
                        spans = [(start, min(n_rows, start + step)) for start in range(0, n_rows, step)]
                    pieces: dict[str, list] = {column: [] for column in wanted}
                    for start, stop in spans:
                        theirs = _pandas_block_frame(storer, b, start, stop)
                        for column in wanted:
                            pieces[column].append(theirs[column])
                        del theirs
                    for column in wanted:
                        series = pieces[column][0] if len(pieces[column]) == 1 else pd.concat(pieces[column], ignore_index=True)
                        out["columns"][column] = {
                            "pandas_read": f"read_array of block {b} ({block['kind']}, {'whole' if spans == [(None, None)] else f'{len(spans)} row slabs'})",
                            "rows_compared": int(len(series)),
                            **_compare_series(frame[column], series),
                        }
                    del pieces
    out["equal"] = set(out["columns"]) == set(columns) and all(v["equal"] for v in out["columns"].values())
    return out


def part_wic_nulls(path: Path, file_key: str) -> dict:
    layout = h5_layout(path)
    person = layout["person"]
    columns = ["would_claim_wic", "person_support_channel"]
    where = column_locations(person, columns)
    frame = read_columns(path, "person", columns, layout=person)
    stored = frame["would_claim_wic"]
    isna = stored.isna().to_numpy()
    labels, distinct_other = support_channel_labels(frame["person_support_channel"])
    by_channel = nulls_by_label(isna, labels)
    check = reader_check(path, "person", person, columns, frame)
    return {
        "table_format": person["format"],
        "rows": int(len(stored)),
        "nulls": int(isna.sum()),
        "nulls_on_acs_2024_1yr": by_channel.get(ACS_CHANNEL, {}).get("nulls", 0),
        "nulls_elsewhere": int(isna.sum()) - by_channel.get(ACS_CHANNEL, {}).get("nulls", 0),
        "by_channel": by_channel,
        "distinct_other_channels": distinct_other,
        "dtype": str(stored.dtype),
        "value_types": value_types(stored),
        "where": where,
        "reader_check": check,
    }


class StoredOrderSimulation:
    """The parts of a simulation ``apply_legacy_input_renames`` touches.

    It holds the installed policyengine-us 2.2.1 tax-benefit system (the real
    variable definitions), the stored person ids as the person population
    (what a Microsimulation built from the file would hold, in the same
    order) and records each ``set_input`` call. No Microsimulation is built.
    """

    def __init__(self, tax_benefit_system, person_ids):
        from types import SimpleNamespace

        self.tax_benefit_system = tax_benefit_system
        self.populations = {"person": SimpleNamespace(ids=person_ids)}
        self.input_variables: list[str] = []
        self.branches: dict = {}
        self.calls: list[dict] = []

    def set_input(self, variable, period, values):
        import numpy as np

        values = np.asarray(values)
        self.calls.append(
            {
                "variable": variable, "period": str(period), "values": int(len(values)),
                "true": int((values == 1).sum()), "false": int((values == 0).sum()),
                "dtype": str(values.dtype),
            }
        )


def part_wic_mapping(path: Path, file_key: str) -> dict:
    from policyengine.tax_benefit_models.us import legacy_inputs
    from policyengine.tax_benefit_models.us.spm import resolve_spm_selection

    # The package exports a model object under the submodule's name.
    us_model = importlib.import_module("policyengine.tax_benefit_models.us.model")
    from policyengine_us.system import system

    columns = ["person_id", "would_claim_wic", "person_support_channel"]
    frame = read_columns(path, "person", columns)
    stored = frame["would_claim_wic"]
    stored_values = {"true": int(stored.eq(True).sum()), "false": int(stored.eq(False).sum())}
    year = time_period(path)
    simulation = StoredOrderSimulation(system, frame["person_id"].to_numpy())
    fills: list[dict] = []
    original = getattr(legacy_inputs, "_temporary_acs_wic_values", None)
    if original is not None:

        def observed(table, context):
            result = original(table, context)
            before = table["would_claim_wic"].isna().to_numpy()
            after = result.isna().to_numpy()
            fills.append(
                {
                    "missing_before": int(before.sum()),
                    "missing_after": int(after.sum()),
                    "cells_filled": int((before & ~after).sum()),
                    "cells_filled_true": int(result[before].map(lambda value: value is True or value == 1).sum()),
                }
            )
            return result

        legacy_inputs._temporary_acs_wic_values = observed
    try:
        applied = legacy_inputs.apply_legacy_input_renames(simulation, {year: {"person": frame}})
        outcome = {"raised": False, "applied": applied}
    except Exception as exc:  # the exception is the measurement
        outcome = {"raised": True, **exception_record(exc)}
    finally:
        if original is not None:
            legacy_inputs._temporary_acs_wic_values = original
    outcome["set_input_calls"] = simulation.calls
    outcome["temporary_acs_wic_values"] = fills if original is not None else None
    selection = resolve_spm_selection()
    cites = {
        "apply_legacy_input_renames": source_lines(
            legacy_inputs.apply_legacy_input_renames,
            "values = _live_values(",
            "_temporary_acs_wic_values(",
            "context = f\"Cannot map stored",
            "_check_order(",
        ),
        "_live_values": source_lines(legacy_inputs._live_values, "the stored column has missing values"),
        "apply_legacy_input_renames_to_microsimulation": source_lines(
            legacy_inputs.apply_legacy_input_renames_to_microsimulation, "apply_legacy_input_renames(simulation"
        ),
        "managed_microsimulation": source_lines(
            us_model.managed_microsimulation, "apply_legacy_input_renames_to_microsimulation(microsim)", "Microsimulation(dataset="
        ),
    }
    if original is not None:
        cites["_temporary_acs_wic_values"] = source_lines(original, "acs_2024_1yr", "mask(missing, True)")
    return {
        "call": "policyengine.tax_benefit_models.us.legacy_inputs.apply_legacy_input_renames(simulation, {year: {'person': frame}})",
        "frame_columns": columns,
        "year": year,
        "rows": int(len(frame)),
        "stored_nulls": int(stored.isna().sum()),
        "stored_values": stored_values,
        "stored_dtype": str(stored.dtype),
        "outcome": outcome,
        "source": cites,
        "spm_selection": selection,
        "spm_selection_equals_replay_config": selection == SPM_CONFIG,
    }


def spm_source_check() -> dict:
    """The rule this script applies, found in the installed spm-calculator."""
    from spm_calculator import policyengine_adapter

    source = inspect.getsource(policyengine_adapter)
    compact = re.sub(r"\s+", "", source)
    expected = {
        "adults": "returnunit.sum((age>=18)|((age>=15)&role))",
        "role_fallback": 'returnperson("is_household_head",period)|person("is_household_spouse",period)',
        "refusal": 'ifnp.any(adults<1):raiseSPMInputError("SPM_COMPOSITION_REQUIRED",',
    }
    lines = source.splitlines()

    def line_of(needle):
        found = [i + 1 for i, line in enumerate(lines) if needle in line]
        return found[0] if found else None

    digest = sha256_of(Path(inspect.getsourcefile(policyengine_adapter)))
    return {
        "file": "spm_calculator/policyengine_adapter.py",
        "file_sha256": digest,
        "file_is_pinned": digest == SPM_ADAPTER_SHA256,
        "found": {name: snippet in compact for name, snippet in expected.items()},
        "lines": {
            "is_household_spouse": line_of("class is_household_spouse(Variable)"),
            "is_spm_independent_minor_role": line_of("class is_spm_independent_minor_role(Variable)"),
            "spm_measurement_adults": line_of("class spm_measurement_adults(Variable)"),
            "adults_formula": line_of("return unit.sum((age >= 18) | ((age >= 15) & role))"),
            "policyengine_amount": line_of("def policyengine_amount("),
            "refusal": line_of("if np.any(adults < 1):"),
        },
    }


def source_check_failures(check: dict) -> list[str]:
    """Why the installed spm-calculator is not the source the rule was read from."""
    failures = []
    if not check["file_is_pinned"]:
        failures.append(f"{check['file']} has sha256 {check['file_sha256']}, expected {SPM_ADAPTER_SHA256}")
    missing = sorted(name for name, found in check["found"].items() if not found)
    if missing:
        failures.append(f"{check['file']} does not hold the rule's {', '.join(missing)}")
    moved = {name: check["lines"][name] for name, line in SPM_RULE_LINES.items() if check["lines"][name] != line}
    if moved:
        failures.append(f"{check['file']} holds the rule at other lines: {moved}")
    return failures


PERSON_LINKS = {group: f"person_{group}_id" for group in GROUPS}


def _person_role(frame, columns) -> tuple:
    if "is_spm_independent_minor_role" in columns:
        return frame["is_spm_independent_minor_role"].to_numpy(dtype=bool), "stored is_spm_independent_minor_role"
    spouse = frame["is_household_spouse"].to_numpy(dtype=bool) if "is_household_spouse" in columns else None
    source = "is_household_head | is_household_spouse" if spouse is not None else "is_household_head (is_household_spouse not stored; it defaults to false)"
    return fallback_role(frame["is_household_head"].to_numpy(dtype=bool), spouse), source


def part_spm_composition(path: Path, file_key: str) -> dict:
    import numpy as np

    layout = h5_layout(path)
    person = layout["person"]
    optional = [c for c in ("is_household_spouse", "is_spm_independent_minor_role") if c in person["columns"]]
    columns = ["person_spm_unit_id", "age", "is_household_head", "person_support_channel", *optional]
    frame = read_columns(path, "person", columns, layout=person)
    role, role_source = _person_role(frame, optional)
    units = frame["person_spm_unit_id"].to_numpy()
    age = frame["age"].to_numpy(dtype=float)
    counts = composition_counts(units, age, role)
    fallback = composition_counts(units, age, fallback_role(frame["is_household_head"].to_numpy(dtype=bool)))
    failing = failing_unit_ids(units, age, role)
    in_failing = np.isin(units, failing)
    channels, distinct_other = support_channel_labels(frame.loc[in_failing, "person_support_channel"])
    per_unit = {}
    for unit, channel in zip(units[in_failing].tolist(), channels):
        per_unit.setdefault(unit, set()).add(channel)
    by_channels = Counter(OTHER_CHANNEL if OTHER_CHANNEL in found else " + ".join(sorted(found)) for found in per_unit.values())
    table_units = read_columns(path, "spm_unit", ["spm_unit_id"], layout=layout["spm_unit"])["spm_unit_id"].to_numpy()
    linked = np.unique(units)
    return {
        "role": role_source,
        "rule": "adults = (age >= 18) | ((age >= 15) & role), summed over each SPM unit's members",
        "columns_read": columns,
        "persons": int(len(frame)),
        "age_missing": int(np.isnan(age).sum()),
        **counts,
        "units_without_adult_by_member_channels": dict(sorted(by_channels.items())),
        "distinct_other_channels": distinct_other,
        "if_the_role_were_head_only": {
            "units_without_adult": fallback["units_without_adult"],
            "units_without_adult_oldest_under_15": fallback["units_without_adult_oldest_under_15"],
        },
        "spm_unit_table": {
            "rows": int(len(table_units)),
            "unique_ids": int(len(np.unique(table_units))),
            "units_without_members": int(len(np.setdiff1d(table_units, linked))),
            "units_linked_from_persons_but_not_in_table": int(len(np.setdiff1d(linked, table_units))),
        },
        "source_check": spm_source_check(),
    }


def _group_rows(path, layout, rows_needed):
    """Row positions of each group table holding the given group ids."""
    import numpy as np

    out = {}
    for group, ids in rows_needed.items():
        stored = read_columns(path, group, [f"{group}_id"], layout=layout[group])[f"{group}_id"].to_numpy()
        rows = np.flatnonzero(np.isin(stored, ids))
        if len(rows) != len(np.unique(ids)):
            raise ReplayRefusal(f"{group}: {len(np.unique(ids))} ids wanted, {len(rows)} rows found")
        out[group] = rows
    return out


def write_subset(src: Path, dest: Path, layout: dict, rows: dict, year: int) -> dict:
    """Write the given rows of every entity table to ``dest`` in fixed format."""
    import pandas as pd

    dest.open("xb").close()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pd.HDFStore(str(dest), "w") as store:
            for table in ENTITY_TABLES:
                frame = read_columns(src, table, layout[table]["columns"], rows=rows[table], layout=layout[table])
                frame.index = read_index(src, table, rows[table], layout=layout[table])
                store.put(table, frame, format="fixed")
            store.put("_time_period", pd.Series([year]), format="table")
    written = h5_layout(dest)
    mismatched = {
        table: sorted(
            column
            for column in layout[table]["columns"]
            if column_kinds(written[table]).get(column) != column_kinds(layout[table])[column]
        )
        for table in ENTITY_TABLES
    }
    return {
        "rows": {table: int(len(rows[table])) for table in ENTITY_TABLES},
        "same_columns_in_same_order": all(written[t]["columns"] == layout[t]["columns"] for t in ENTITY_TABLES),
        "columns_stored_differently": {t: c for t, c in mismatched.items() if c},
        "format": sorted({written[t]["format"] for t in ENTITY_TABLES}),
        "bytes": dest.stat().st_size,
    }


def run_model(path: Path, years=(SPM_PERIOD, 2024)) -> dict:
    """The real policyengine-us model on one file: adults and thresholds."""
    import numpy as np
    from policyengine_us import Microsimulation

    started = time.time()
    simulation = Microsimulation(dataset=str(path), spm=dict(SPM_CONFIG))
    out = {
        "spm_config": dict(simulation.spm_config),
        "persons": int(len(simulation.calculate("person_id", SPM_PERIOD))),
        "spm_units": int(len(simulation.calculate("spm_unit_id", SPM_PERIOD))),
        "model_units_without_adult": {},
        "threshold": {},
    }
    for year in years:
        adults = np.asarray(simulation.calculate("spm_measurement_adults", year).values)
        out["model_units_without_adult"][str(year)] = int((adults < 1).sum())
    for year in years:
        try:
            values = np.asarray(simulation.calculate("spm_unit_spm_threshold", year).values)
            out["threshold"][str(year)] = {"raised": False, "units": int(len(values)), "finite": int(np.isfinite(values).sum())}
        except Exception as exc:  # the exception is the measurement
            out["threshold"][str(year)] = {"raised": True, **exception_record(exc)}
    out["seconds"] = round(time.time() - started, 1)
    return out


def available_memory_kb(meminfo: Path = Path("/proc/meminfo")) -> int | None:
    """``MemAvailable`` in kilobytes, or None where the system does not say."""
    try:
        text = meminfo.read_text()
    except OSError:
        return None
    found = re.search(r"^MemAvailable:\s+(\d+) kB", text, re.MULTILINE)
    return int(found.group(1)) if found else None


def run_model_in_child(path: Path, work: Path, years=(SPM_PERIOD,)) -> dict:
    """``run_model`` in a child process, so the part records a crash or a kill for memory.

    The child writes its result to a file in ``work``, deleted after.
    """
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="model-", dir=work) as folder:
        result = Path(folder) / "model.json"
        returncode, diagnostics = run_diagnostic_child(
            ["--run-model", str(path), str(result), json.dumps(list(years))],
        )
        if returncode == 0 and result.exists():
            return {"ran": True, **json.loads(result.read_text()), "diagnostics": diagnostics}
        return {
            "ran": False,
            "returncode": returncode,
            "killed_by_signal": -returncode if returncode < 0 else None,
            "stderr_status": "withheld" if diagnostics["stderr lines"] else "empty",
            "diagnostics": diagnostics,
            "seconds": round(time.time() - started, 1),
        }


def national_model(path: Path, work: Path) -> dict:
    """The real model on the whole national file, if the runner's memory allows."""
    available = available_memory_kb()
    memory = {"available_kb": available, "required_kb": NATIONAL_MODEL_MIN_AVAILABLE_KB}
    if available is not None and available < NATIONAL_MODEL_MIN_AVAILABLE_KB:
        return {
            "ran": False,
            "skipped": f"MemAvailable is {available:,} kB, under the {NATIONAL_MODEL_MIN_AVAILABLE_KB:,} kB this part requires",
            "memory": memory,
        }
    return {**run_model_in_child(path, work), "memory": memory}


def subset_pools(failing_households, clean_households) -> dict:
    """How many households each regional subset draws, or why it has none.

    The control matches the failing subset's size. With no failing household
    it takes ``SUBSET_HOUSEHOLDS``, so the model still runs on the file.
    """
    k_failing = min(SUBSET_HOUSEHOLDS, len(failing_households))
    k_control = min(k_failing or SUBSET_HOUSEHOLDS, len(clean_households))
    return {
        "failing": (failing_households, k_failing, "no SPM unit lacks a classified adult"),
        "control": (clean_households, k_control, "every household holds an SPM unit with no classified adult"),
    }


def part_spm_refusal(path: Path, file_key: str, work: Path | None = None) -> dict:
    """Run the part in a scratch directory owned by this invocation."""
    if work is None:
        work = Path(tempfile.mkdtemp(prefix="replay-work-"))
    else:
        try:
            work.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            raise ReplayRefusal("--work already exists; use a fresh scratch path") from None
    try:
        if file_key == "national":
            result = {"subsets": None, "whole_file": national_model(path, work)}
        else:
            result = regional_subsets(path, work)
    finally:
        shutil.rmtree(work)
    cleanup_key = "work_folder_deleted" if file_key == "national" else "subset_files_deleted"
    return {**result, cleanup_key: True}


def regional_subsets(path: Path, work: Path) -> dict:
    import numpy as np

    layout = h5_layout(path)
    person = layout["person"]
    optional = [c for c in ("is_household_spouse", "is_spm_independent_minor_role") if c in person["columns"]]
    columns = ["person_id", "age", "is_household_head", *PERSON_LINKS.values(), *optional]
    frame = read_columns(path, "person", columns, layout=person)
    role, role_source = _person_role(frame, optional)
    units = frame["person_spm_unit_id"].to_numpy()
    age = frame["age"].to_numpy(dtype=float)
    households = frame["person_household_id"].to_numpy()
    groups = {group: frame[link].to_numpy() for group, link in PERSON_LINKS.items() if group != "household"}
    failing = failing_unit_ids(units, age, role)
    failing_households = np.unique(households[np.isin(units, failing)])
    clean_households = np.setdiff1d(np.unique(households), failing_households)
    pools = subset_pools(failing_households, clean_households)
    year = time_period(path)
    subsets: dict = {}
    not_built: dict = {}
    for name, (pool, k, reason) in pools.items():
        if k == 0:
            # Nothing to draw: record why, and run no model on an empty file.
            subsets[name] = None
            not_built[name] = reason
            continue
        drawn = spread(pool, k)
        chosen, rounds = household_closure(households, groups, drawn)
        persons = np.flatnonzero(np.isin(households, chosen))
        subset_counts = composition_counts(units[persons], age[persons], role[persons])
        if name == "control" and subset_counts["units_without_adult"]:
            raise ReplayRefusal("the closed control contains an SPM unit with no classified adult")
        ids = {"household": chosen, **{group: np.unique(values[persons]) for group, values in groups.items()}}
        rows = {"person": persons, **_group_rows(path, layout, ids)}
        dest = work / f"subset-{name}.h5"
        written = write_subset(path, dest, layout, rows, year)
        model = run_model(dest)
        subsets[name] = {
            "households_drawn": int(len(drawn)),
            "households": int(len(chosen)),
            "closure_rounds": rounds,
            "persons": int(len(persons)),
            "units_without_adult_by_rule": subset_counts["units_without_adult"],
            "units": subset_counts["units"],
            "written": written,
            "model": model,
        }
        dest.unlink()
    return {
        "role": role_source,
        "units_without_adult_in_file": int(len(failing)),
        "households_with_such_a_unit": int(len(failing_households)),
        "households_without": int(len(clean_households)),
        "subset_households": {name: k for name, (_, k, _) in pools.items()},
        "selection": "households spread evenly over the sorted ids, then closed so no tax, SPM, family or marital unit is split",
        "subsets": subsets,
        "subsets_not_built": not_built,
    }


def run_measure(path: Path, result: Path, arguments: list[str]) -> int:
    """Run a WIC part and classify SystemExit by its innermost frame."""
    import runpy

    sys.argv = [str(path), *arguments]
    sys.path.insert(0, str(path.parent))
    outcome = "ran"
    returncode = 0
    try:
        runpy.run_path(str(path), run_name="__main__")
    except SystemExit as exc:
        returncode = exc.code if isinstance(exc.code, int) else int(exc.code is not None)
        origin = exc.__traceback__
        while origin.tb_next is not None:
            origin = origin.tb_next
        if Path(origin.tb_frame.f_code.co_filename).resolve() != path.resolve():
            outcome = "crashed"
        elif isinstance(exc.code, str):
            outcome = "refused"
        elif returncode:
            outcome = "crashed"
    result.write_text(json.dumps(outcome))
    return returncode


def part_wic_pair(path: Path, file_key: str, out: Path) -> dict:
    """Run measure.py's two WIC parts under this environment."""
    folder = out.parent / "wic-pair"
    folder.mkdir(parents=True, exist_ok=True)
    result = {"label": "shipped-2.2.1", "folder": "wic-pair", "parts": {}}
    for part, name in (("wic_loaded", "wic-loaded.json"), ("wic_stored", "wic-stored.json")):
        started = time.time()
        with tempfile.TemporaryDirectory(prefix="replay-measure-") as scratch:
            status = Path(scratch) / "outcome.json"
            returncode, diagnostics = run_diagnostic_child([
                "--run-measure", str(ROOT / "scripts" / "measure.py"), str(status),
                "--label", "shipped-2.2.1", "--out", str(folder), "--part", part,
            ])
            outcome = json.loads(status.read_text()) if status.exists() else "crashed"
        target = folder / name
        if (outcome == "ran" and (returncode != 0 or not target.exists())
                or outcome == "refused" and returncode != 1):
            outcome = "crashed"
        result["parts"][part] = {
            "returncode": returncode,
            "outcome": outcome,
            "seconds": round(time.time() - started, 1),
            "payload": json.loads(target.read_text()) if outcome == "ran" else None,
            "diagnostics": diagnostics,
            **({"stderr_status": "withheld" if diagnostics["stderr lines"] or outcome == "refused" else "empty"}
               if outcome != "ran" else {}),
        }
    loaded = (result["parts"]["wic_loaded"]["payload"] or {}).get("wic_as_loaded")
    stored = (result["parts"]["wic_stored"]["payload"] or {}).get("wic_with_stored_draw")
    if loaded is not None and stored is not None:
        result["difference"] = loaded - stored
        result["relative_to_stored"] = (loaded - stored) / stored if stored else None
    return result


# ---------------------------------------------------------------------------
# Combine


def load_parts(folder: Path) -> dict[tuple[str, str, str], dict]:
    """Every expected part file under ``folder`` (``<job>/parts/<file>``)."""
    found = {}
    missing = []
    for file_key, pairs in JOBS.items():
        for env, part in pairs:
            path = folder / job_name(file_key) / "parts" / part_file(part, file_key, env)
            if path.exists():
                found[(part, file_key, env)] = json.loads(path.read_text())
            else:
                missing.append(path.relative_to(folder).as_posix())
    if missing:
        raise ValueError("missing part files: " + ", ".join(missing))
    return found


def _money(value) -> str:
    return "n/a" if value is None else f"${value / 1e9:,.2f}bn"


def _count(value) -> str:
    return "n/a" if value is None else f"{value:,}"


def _names(names) -> str:
    return ", ".join(f"`{name}`" for name in names) if names else "none"


def time_log_name(part: str, env: str) -> str:
    """The ``/usr/bin/time -v`` log of one part, in its job's ``logs`` folder."""
    return f"time-{part}.{env}.txt"


def time_logs(folder: Path) -> list[dict]:
    """Peak RSS and wall time of each part, from ``/usr/bin/time -v`` logs."""
    rows = []
    names = {time_log_name(part, env): (env, part) for pairs in JOBS.values() for env, part in pairs}
    for log in sorted(folder.glob("*/logs/time-*.txt")):
        if log.name not in names:
            continue
        env, part = names[log.name]
        text = log.read_text(errors="replace")
        rss = re.search(r"Maximum resident set size \(kbytes\): (\d+)", text)
        wall = re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): ([\d:.]+)", text)
        status = re.search(r"Exit status: (\d+)", text)
        rows.append(
            {
                "job": log.parts[-3],
                "env": env,
                "part": part,
                "peak_rss_kb": int(rss.group(1)) if rss else None,
                "wall": wall.group(1) if wall else None,
                "exit_status": int(status.group(1)) if status else None,
            }
        )
    return rows


def mapping_values_agree(attempt: dict, fills: list[dict], nulls: int) -> bool:
    """Match every monthly input to the stored decisions and the recorded fills."""
    rows = attempt["rows"]
    calls = attempt["outcome"]["set_input_calls"]
    if not all(0 <= fill.get("cells_filled_true", -1) <= fill["cells_filled"] for fill in fills):
        return False
    filled_true = sum(fill["cells_filled_true"] for fill in fills)
    filled_false = nulls - filled_true
    stored = attempt.get("stored_values")
    legacy = "diagnostics" not in attempt and stored is None
    if legacy:
        # Older parts constrain the implied stored counts with the fill evidence.
        stored_true = calls[0].get("true", -1) - filled_true
        stored = {"true": stored_true, "false": rows - nulls - stored_true}
    if stored is None or not all(type(stored.get(key)) is int and stored[key] >= 0 for key in ("true", "false")):
        return False
    return (
        stored["true"] + stored["false"] + nulls == rows
        and all(
            call.get("true") == stored["true"] + filled_true
            and call.get("false", rows - call["true"] if legacy else None) == stored["false"] + filled_false
            for call in calls
        )
    )


def summarize(parts: dict, runner: list[dict] | None = None) -> dict:
    """Compare the part measurements with the replay's expectations."""

    def get(part, file_key, env="engine-shipped"):
        return parts[(part, file_key, env)]

    reg = {f: get("register", f) for f in FILES}
    nulls = {f: get("wic_nulls", f) for f in FILES}
    comp = {f: get("spm_composition", f) for f in FILES}
    refusal = {f: get("spm_refusal", f) for f in FILES}
    mapping = {(f, env): get("wic_mapping", f, env) for f in FILES for env in ("py-6.2.3", "py-6.2.5")}
    pair = get("wic_pair", "national")

    def refused(f):
        return reg[f]["verdict"]["refused"]

    def outcome(f, env):
        return mapping[(f, env)]["outcome"]

    def filled(f, env):
        fills = outcome(f, env).get("temporary_acs_wic_values") or []
        return sum(item["cells_filled"] for item in fills)

    def mapped(f, env):
        attempt = mapping[(f, env)]
        result = outcome(f, env)
        calls = result.get("set_input_calls", [])
        year = attempt.get("year")
        target = "takes_up_wic_if_eligible"
        return (
            result["raised"] is False
            and attempt.get("packages", {}).get("policyengine") == env.removeprefix("py-")
            and result.get("applied") == {"would_claim_wic": target}
            and attempt.get("rows") == nulls[f]["rows"] > 0
            and attempt.get("stored_nulls") == nulls[f]["nulls"]
            and year == 2024
            and len(calls) == 12
            and {call["period"] for call in calls} == {f"{year}-{month:02d}" for month in range(1, 13)}
            and all(call["variable"] == target and call["values"] == attempt["rows"] for call in calls)
        )

    loaded = pair["parts"]["wic_loaded"]["payload"] or {}
    stored = pair["parts"]["wic_stored"]["payload"] or {}
    pair_ran = all(record["outcome"] == "ran" for record in pair["parts"].values())
    regional_subsets = refusal["regional"]["subsets"]
    not_built = refusal["regional"]["subsets_not_built"]
    national_whole = refusal["national"]["whole_file"]

    def threshold(subset):
        """A subset's threshold record for SPM_PERIOD, or None if none was built."""
        return None if subset is None else subset["model"]["threshold"][str(SPM_PERIOD)]

    failing = regional_subsets["failing"]
    control = regional_subsets["control"]
    failing_subset = threshold(failing)
    control_subset = threshold(control)
    failing_holds = (
        failing_subset is not None
        and refusal["regional"].get("packages", {}).get("policyengine-us") == "2.2.1"
        and failing["units_without_adult_by_rule"] > 0
        and failing_subset["raised"] is True
        and failing_subset.get("code") == CLAIMS["spm_code"]
    )
    control_holds = (
        control_subset is not None
        and control["units_without_adult_by_rule"] == 0
        and control_subset["raised"] is False
        and control_subset.get("finite") == control_subset.get("units")
        == control["model"].get("spm_units") == control["units"] > 0
    )

    old_mapping = outcome("regional", "py-6.2.3")
    old_message = old_mapping.get("message")
    regional_mapped = mapped("regional", "py-6.2.5")
    regional_fills = outcome("regional", "py-6.2.5").get("temporary_acs_wic_values") or []
    regional_nulls = nulls["regional"]["nulls"]
    regional_filled = filled("regional", "py-6.2.5")
    national_mapped = {env: mapped("national", env) for env in ("py-6.2.3", "py-6.2.5")}
    old_mapping_holds = (
        old_mapping["raised"] is True
        and mapping[("regional", "py-6.2.3")].get("packages", {}).get("policyengine") == "6.2.3"
        and old_mapping.get("exception_type") == "ValueError"
        and old_message == CLAIMS["wic_message_6_2_3"]
    )
    regional_mapping_holds = (
        regional_mapped
        and regional_filled == regional_nulls > 0
        and all(item["missing_after"] == 0 and item["missing_before"] == item["cells_filled"] for item in regional_fills)
        and mapping_values_agree(mapping[("regional", "py-6.2.5")], regional_fills, regional_nulls)
    )
    mapping_holds = {
        ("regional", "py-6.2.3"): old_mapping_holds,
        ("regional", "py-6.2.5"): regional_mapping_holds,
        **{("national", env): holds for env, holds in national_mapped.items()},
    }
    name_holds = {
        f: (
            reg[f]["verdict"]["passed"] is False
            and reg[f]["verdict"].get("engine") == "policyengine-us 2.2.1"
            and refused(f) == CLAIMS["refused"]
        )
        for f in FILES
    }
    adult_count_holds = {f: comp[f]["units_without_adult"] == CLAIMS["units_without_adult"][f] for f in FILES}
    n_under = comp["regional"]["units_without_adult_oldest_under_15"]
    oldest_holds = n_under == CLAIMS["regional_units_oldest_under_15"]

    def name_verdict(f):
        verdict = f"Passes the {f} file" if reg[f]["verdict"]["passed"] else f"Refuses the {f} file for {_names(refused(f))}"
        return verdict if name_holds[f] else verdict + " (differs from the name-rule claim)"

    def raised(record):
        text = f"raises `{record['exception_type']}`"
        code = record.get("code")
        if expected_exception_code(code):
            text += f" `{code}`"
        elif code is not None or record.get("code_withheld"):
            text += " (code withheld)"
        message = record.get("message")
        if isinstance(message, str) and message in EXPECTED_EXCEPTION_MESSAGES:
            text += f": \"{message}\""
        return text

    def diagnostic(record):
        return {"empty": "no stderr", "traceback": "traceback withheld"}.get(record.get("stderr_status"), "stderr withheld")

    def threshold_text(record):
        return raised(record) if record["raised"] else f"computes {record['units']:,} units"

    def subset_text(name):
        subset = regional_subsets[name]
        label = f"{name.capitalize()} subset"
        if subset is None:
            return f"{label}: none, since {not_built[name]}"
        record = threshold(subset)
        if name == "failing" and not failing_holds:
            text = "did not reproduce the expected refusal"
            if record["raised"]:
                text += f" ({raised(record)})"
        elif name == "control" and not control_holds:
            text = "did not establish one finite threshold per unit"
            text += f" ({raised(record)})" if record["raised"] else (
                f" ({record.get('finite', 0):,} finite of {subset['units']:,} units)"
            )
        else:
            text = threshold_text(record)
        return f"{label} ({subset['households']:,} households): {text}"

    def national_text():
        if not national_whole["ran"]:
            if national_whole.get("skipped"):
                return f"skipped: {national_whole['skipped']}"
            signal = national_whole["killed_by_signal"]
            how = f"killed by signal {signal}" if signal else f"exit {national_whole['returncode']}"
            return f"did not finish ({how}): {diagnostic(national_whole)}"
        return threshold_text(national_whole["threshold"][str(SPM_PERIOD)])

    def mapping_text(f, env):
        result = outcome(f, env)
        if not mapping_holds[(f, env)]:
            details = f" ({raised(result)})" if result["raised"] else ""
            return f"{env}: did not reproduce the expected outcome{details}"
        if result["raised"]:
            return f"{env}: {raised(result)}"
        count = filled(f, env)
        extra = f", filling {count:,} missing cells" if count else ""
        return f"{env}: passes{extra}"

    def pair_text():
        texts = []
        for name, record in pair["parts"].items():
            if record["outcome"] == "refused":
                texts.append(f"measure.py refused 2.2.1 in {name}")
            elif record["outcome"] == "crashed":
                texts.append(f"measure.py crashed in {name} (exit {record['returncode']}): {diagnostic(record)}")
        return "; ".join(texts)

    # Defect 1: the WIC pair.
    national_defines_wic = reg["national"]["engine_defines"]["would_claim_wic"]
    difference = pair.get("difference") if pair_ran else None
    if name_holds["national"]:
        d1_answer = "The name rule catches it: it refuses `would_claim_wic` under 2.2.1."
    elif "would_claim_wic" in refused("national"):
        d1_answer = "The recorded refusal for `would_claim_wic` differs from the name-rule claim."
    elif national_defines_wic:
        d1_answer = "Not reproduced: 2.2.1 defines `would_claim_wic`, so it reads the stored draw."
    elif difference is None:
        d1_answer = "The name rule misses it, and the WIC pair did not finish, so nothing here catches it."
    elif difference:
        d1_answer = (
            "The name rule misses it. Comparing WIC as loaded with WIC under the stored draw catches it: "
            f"they differ by {_money(abs(difference))}."
        )
    else:
        d1_answer = "The name rule misses it, and applying the stored draw leaves WIC unchanged, so the WIC pair does not show it either."
    d1 = {
        "id": "wic-pair",
        "title": "WIC pair (national default, policyengine-us 2.2.1)",
        "name_rule": name_verdict("national"),
        "reverse_check": (
            "Passes: " + _names(reg["national"]["reverse_source_input_check"]["declared"]) + " stored"
            if reg["national"]["reverse_source_input_check"]["passed"]
            else "Fails: missing " + _names(reg["national"]["reverse_source_input_check"]["missing_from_person_table"])
        ),
        "values": (
            f"{_count(nulls['national']['nulls'])} missing of {_count(nulls['national']['rows'])} stored draws; "
            f"WIC as loaded {_money(loaded.get('wic_as_loaded'))}, with the stored draw {_money(stored.get('wic_with_stored_draw'))}"
        ),
        "real_code": (
            "No: 2.2.1 loads the file"
            + (" and defines no `would_claim_wic`, so the stored draw goes unread" if not national_defines_wic else "")
            + (f" (take-up input as loaded {loaded['take_up_share_as_loaded']:.2%} of people, weighted)" if loaded.get("take_up_share_as_loaded") is not None else "")
            if pair_ran
            else pair_text()
        ),
        "answer": d1_answer,
    }
    # Defect 2a: regional WIC nulls.
    n_nulls = nulls["regional"]["nulls"]
    regional_wic_refused = "would_claim_wic" in refused("regional")
    live_name_refused = "takes_up_wic_if_eligible" in reg["regional"]["wic_under_its_live_name"]["refused"]
    if regional_wic_refused and not live_name_refused:
        d2a_name = "The name rule flags the column only by its retired name: stored as `takes_up_wic_if_eligible`, the same column passes it. "
    elif regional_wic_refused:
        d2a_name = "The name rule refuses the column under both names, so its refusal concerns the name, not the missing values. "
    else:
        d2a_name = "The name rule passes the column. "
    d2a = {
        "id": "regional-wic-nulls",
        "title": "Regional file (a): missing WIC decisions",
        "name_rule": (
            name_verdict("regional") + f". Under the live name it {'refuses' if live_name_refused else 'passes'} the same column"
        ),
        "reverse_check": (
            "Passes" if reg["regional"]["reverse_source_input_check"]["passed"] else "Fails: missing " + _names(reg["regional"]["reverse_source_input_check"]["missing_from_person_table"])
        ) + " (it checks source inputs, not WIC)",
        "values": (
            f"{_count(n_nulls)} missing of {_count(nulls['regional']['rows'])} stored values, "
            f"{_count(nulls['regional']['nulls_on_acs_2024_1yr'])} on `{ACS_CHANNEL}` people and {_count(nulls['regional']['nulls_elsewhere'])} elsewhere; "
            f"national: {_count(nulls['national']['nulls'])} missing"
        ),
        "real_code": "; ".join(mapping_text("regional", env) for env in ("py-6.2.3", "py-6.2.5"))
        + ". National control: " + "; ".join(mapping_text("national", env) for env in ("py-6.2.3", "py-6.2.5")),
        "answer": d2a_name
        + (f"A null count catches it: {_count(n_nulls)} stored values are missing." if n_nulls else "Not reproduced: the stored column has no missing values."),
    }
    # Defect 2b: regional SPM composition. Units with no classified adult split
    # by their oldest member: none aged 15 or over, one aged 15 to 17, or no
    # recorded age. Only the 15-to-17 units could gain an adult from the role.
    regional = comp["regional"]
    n_fail = regional["units_without_adult"]
    n_teen = regional["units_without_adult_with_a_member_aged_15_to_17"]
    n_no_age = regional["units_without_adult_all_ages_missing"]
    missing_role = reg["regional"]["reverse_source_input_check"]["missing_from_person_table"]
    role_named = "is_spm_independent_minor_role" in refused("regional")
    beyond_role = [
        text
        for count, text in (
            (n_under, f"{_count(n_under)} have no member aged 15 or over"),
            (n_no_age, f"{_count(n_no_age)} have no recorded age"),
        )
        if count
    ]
    if not n_fail:
        d2b_count = "Not reproduced: every SPM unit has a classified adult."
    elif beyond_role:
        d2b_count = (
            f"The composition count shows what the role cannot fix: of {_count(n_fail)} units with no classified adult, "
            + " and ".join(beyond_role)
            + ", so supplying the role alone cannot clear those."
        )
    else:
        d2b_count = (
            f"The composition count finds {_count(n_fail)} units with no classified adult, each with a member aged 15 to 17, "
            "so supplying the role could clear every one of them"
            + (", and the reverse check names that column." if missing_role else ".")
        )
    d2b = {
        "id": "regional-spm-composition",
        "title": "Regional file (b): SPM units with no classified adult",
        "name_rule": (
            f"Says nothing about the role: it refuses {_names(refused('regional'))}"
            if name_holds["regional"] else name_verdict("regional")
        ),
        "reverse_check": "Fails: missing " + _names(missing_role) if missing_role else "Passes",
        "values": (
            f"{_count(n_fail)} SPM units have no classified adult: {_count(n_under)} with no member aged 15 or over, "
            f"{_count(n_teen)} with a member aged 15 to 17, {_count(n_no_age)} with no recorded age "
            f"(national: {_count(comp['national']['units_without_adult'])})"
            + ("" if oldest_holds and all(adult_count_holds.values()) else " (differs from the composition claims)")
        ),
        "real_code": subset_text("failing") + ". " + subset_text("control") + ". National whole file: " + national_text(),
        "answer": (
            ("The name rule misses it. " if not role_named else "The name rule refuses `is_spm_independent_minor_role`. ")
            + (f"The reverse source-input check catches the missing column ({_names(missing_role)}). " if missing_role else "The reverse source-input check passes. ")
            + d2b_count
        ),
    }
    claims = [
        {
            "claim": f"The name rule refuses the {f} file for exactly {_names(CLAIMS['refused'])} under 2.2.1",
            "expected": CLAIMS["refused"],
            "measured": refused(f),
            "holds": name_holds[f],
        }
        for f in FILES
    ] + [
        {
            "claim": f"{f.capitalize()} file: SPM units with no classified adult",
            "expected": CLAIMS["units_without_adult"][f],
            "measured": comp[f]["units_without_adult"],
            "holds": adult_count_holds[f],
        }
        for f in FILES
    ] + [
        {
            "claim": "Regional units with no classified adult whose oldest member is under 15",
            "expected": CLAIMS["regional_units_oldest_under_15"],
            "measured": n_under,
            "holds": oldest_holds,
        },
        {
            "claim": "policyengine 6.2.3 raises the quoted ValueError on the regional file",
            "expected": {"type": "ValueError", "message": CLAIMS["wic_message_6_2_3"]},
            "measured": {
                "type": old_mapping.get("exception_type"),
                **({"message": old_message} if isinstance(old_message, str) and old_message in EXPECTED_EXCEPTION_MESSAGES else {}),
            },
            "holds": old_mapping_holds,
        },
        {
            "claim": "policyengine 6.2.5 maps the regional file's WIC column",
            "expected": "applies the mapping and fills every counted missing cell",
            "measured": {"mapped": regional_mapped, "filled": regional_filled, "missing": regional_nulls},
            "holds": regional_mapping_holds,
        },
        {
            "claim": "The national file maps under 6.2.3 and 6.2.5",
            "expected": "applies the mapping in both environments",
            "measured": national_mapped,
            "holds": all(national_mapped.values()),
        },
        {
            "claim": f"2.2.1 refuses spm_unit_spm_threshold for {SPM_PERIOD} with {CLAIMS['spm_code']} on the failing subset",
            "expected": CLAIMS["spm_code"],
            "measured": (failing_subset["code"] if failing_subset and expected_exception_code(failing_subset.get("code")) else None),
            "holds": failing_holds,
        },
        {
            "claim": "The control subset computes the threshold",
            "expected": "one finite threshold for every control unit",
            "measured": "not built" if control_subset is None else {
                "control_units": control["units"], "finite": control_subset.get("finite", 0),
            },
            "holds": control_holds,
        },
    ]
    return {
        "defects": [d1, d2a, d2b],
        "claims": claims,
        "layout": {f: {table: reg[f]["layout"][table]["format"] for table in ENTITY_TABLES} for f in FILES},
        "register": reg["national"]["register"],
        "runner": runner or [],
    }


ASPECTS = (
    ("name_rule", "What the name rule says"),
    ("reverse_check", "What the reverse source-input check says"),
    ("values", "What the value checks show"),
    ("real_code", "Whether the real code raises"),
    ("answer", "Caught by the name rule, or missed, and what catches it"),
)


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_markdown(summary: dict) -> str:
    lines = [
        "# Defect replay",
        "",
        "This replay runs Microcosm's stored-input register (`" + REGISTER_PATH + "` at "
        f"`{summary['register']['microcosm_sha'][:9]}`, file sha256 `{summary['register']['file_sha256'][:12]}…`, "
        f"register sha256 `{summary['register']['register_sha256'][:12]}…`) on the real bytes. "
        "Its measured results come from the part files beside this one, its expected values from "
        "`scripts/replay.py`, and its runner table from the timing logs in `logs/`.",
        "",
    ]
    for defect in summary["defects"]:
        lines += [f"## {defect['title']}", "", "| Check | Result |", "|---|---|"]
        for key, label in ASPECTS:
            lines.append(f"| {label} | {_cell(defect[key])} |")
        lines.append("")
    lines += ["## Claims checked", "", "| Claim | Expected | Measured | Holds |", "|---|---|---|---|"]
    for claim in summary["claims"]:
        lines.append(
            f"| {_cell(claim['claim'])} | {_cell(json.dumps(claim['expected']))} | {_cell(json.dumps(claim['measured']))} | {'yes' if claim['holds'] else 'no'} |"
        )
    lines += ["", "## Storage format", "", "| File | " + " | ".join(ENTITY_TABLES) + " |", "|---" * (len(ENTITY_TABLES) + 1) + "|"]
    for f, tables in summary["layout"].items():
        lines.append(f"| {f} | " + " | ".join(tables[t] for t in ENTITY_TABLES) + " |")
    if summary["runner"]:
        lines += ["", "## Runner", "", "| Job | Environment | Part | Peak RSS (MiB) | Wall time | Exit |", "|---|---|---|---|---|---|"]
        for row in summary["runner"]:
            rss = "n/a" if row["peak_rss_kb"] is None else f"{row['peak_rss_kb'] / 1024:,.0f}"
            lines.append(f"| {row['job']} | {row['env']} | {row['part']} | {rss} | {row['wall']} | {row['exit_status']} |")
    return "\n".join(lines) + "\n"


def render(folder: Path) -> tuple[dict, str]:
    """Rebuild the summary and table from the part files and the timing logs in ``logs/``."""
    summary = summarize(load_parts(folder), time_logs(folder))
    return summary, render_markdown(summary)


def part_combine(inputs: Path, out: Path) -> None:
    """Gather each job's artifact into ``out`` and write the summary."""
    out.mkdir(parents=True, exist_ok=True)
    for file_key in JOBS:
        source = inputs / f"replay-{job_name(file_key)}"
        if not source.is_dir():
            raise SystemExit(f"missing artifact replay-{job_name(file_key)}")
        shutil.copytree(source, out / job_name(file_key))
    parts = load_parts(out)
    stamps = [
        {"run": payload["run"], "code_sha256": payload["code_sha256"]} for payload in parts.values()
    ]
    if len({json.dumps(s["code_sha256"], sort_keys=True) for s in stamps}) != 1:
        raise SystemExit("the parts were made by different code")
    summary, markdown = render(out)
    write(
        out / "replay.json",
        {"run": replay_run_identity(os.environ), "code_sha256": file_hashes(ROOT, REPLAY_CODE), "summary": summary},
    )
    (out / "replay.md").write_text(markdown)
    print(markdown, end="")


# ---------------------------------------------------------------------------


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--diagnostic-fd":
        return diagnostic_child(int(argv[1]), argv[2:])
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--part", choices=(*PARTS, "combine"))
    parser.add_argument("--file", choices=sorted(FILES))
    parser.add_argument("--env", choices=ENVS, help="the locked environment this process runs in")
    parser.add_argument("--h5", help="local path of the file; the national file defaults to measure.fetch_dataset()")
    parser.add_argument("--microcosm", type=Path, help="the PolicyEngine/microcosm checkout at MICROCOSM_SHA")
    parser.add_argument("--out", type=Path, help="folder for the part's JSON, or the combined results")
    parser.add_argument("--in", dest="inputs", type=Path, help="for combine: the downloaded artifacts")
    parser.add_argument("--work", type=Path, help="for spm_refusal: a new scratch path, deleted after")
    parser.add_argument("--parts-for", choices=sorted(FILES), metavar="FILE", help="print the env:part pairs one job runs, in order")
    parser.add_argument("--envs-for", choices=sorted(FILES), metavar="FILE", help="print the environments one job builds")
    parser.add_argument("--source", choices=sorted(FILES), help="print the file's download URL and sha256")
    parser.add_argument("--render", type=Path, help="rebuild replay.md from a results folder and print it")
    parser.add_argument("--pins", type=Path, metavar="LOCK", help="write envs/replay/simapi-executor.pins.txt from the sim-api lock")
    parser.add_argument("--check-pins", type=Path, metavar="LOCK", help="fail unless the committed pins file is the sim-api lock's")
    parser.add_argument("--lock-url", action="store_true", help="print the sim-api lock's raw URL")
    args = parser.parse_args(argv)

    if args.lock_url:
        print(simapi_lock_url())
        return 0
    if args.pins or args.check_pins:
        text = simapi_pins_text(Path(args.pins or args.check_pins).read_bytes())
        if args.pins:
            (ROOT / SIMAPI_PINS).write_text(text)
            return 0
        if (ROOT / SIMAPI_PINS).read_text() != text:
            print(f"{SIMAPI_PINS} differs from the sim-api lock", file=sys.stderr)
            return 1
        print(f"{SIMAPI_PINS} is the sim-api lock's {len(text.splitlines()) - 5} registry pins")
        return 0

    if args.parts_for:
        print(" ".join(f"{env}:{part}" for env, part in JOBS[args.parts_for]))
        return 0
    if args.envs_for:
        print(" ".join(job_envs(args.envs_for)))
        return 0
    if args.source:
        print(source_url(args.source), FILES[args.source]["sha256"])
        return 0
    if args.render:
        print(render(args.render)[1], end="")
        return 0
    if args.part == "combine":
        part_combine(args.inputs, args.out)
        return 0
    if not (args.part and args.file and args.env and args.out):
        parser.error("a part needs --part, --file, --env and --out")
    if (args.env, args.part) not in JOBS[args.file]:
        parser.error(f"the {args.file} job does not run {args.part} under {args.env}")
    if args.part == "register" and args.microcosm is None:
        parser.error("register needs --microcosm")
    return run_part(args)


def measure_part(args: argparse.Namespace) -> tuple[Path, dict]:
    """Collect one part's measurements and stamp its record."""
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / part_file(args.part, args.file, args.env)
    if target.exists():
        raise ReplayRefusal(f"{target} exists; a part never replaces a file")

    started = time.time()
    path, identity = dataset(args.file, args.h5)
    if args.part == "register":
        payload = part_register(path, args.file, args.microcosm)
    elif args.part == "wic_nulls":
        payload = part_wic_nulls(path, args.file)
    elif args.part == "wic_mapping":
        payload = part_wic_mapping(path, args.file)
    elif args.part == "spm_composition":
        payload = part_spm_composition(path, args.file)
    elif args.part == "spm_refusal":
        payload = part_spm_refusal(path, args.file, args.work)
    else:
        payload = part_wic_pair(path, args.file, args.out)
    record = {
        "part": args.part,
        "file": args.file,
        "env": args.env,
        "dataset": identity,
        "packages": package_versions(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "run": replay_run_identity(os.environ),
        "code_sha256": file_hashes(ROOT, REPLAY_CODE),
        "seconds": round(time.time() - started, 1),
        "peak_rss_kb": peak_rss_kb(),
        **payload,
    }
    return target, record


def run_part(args: argparse.Namespace) -> int:
    """Measure one part, guard its record, and report aggregate diagnostics."""
    diagnostics = diagnostic_counts()
    error = None
    with capture_diagnostics(diagnostics):
        try:
            target, record = measure_part(args)
        except ReplayRefusal:
            raise
        except (Exception, SystemExit) as exc:
            error = exception_record(exc)
    if error is not None:
        print(json.dumps({**error, "diagnostics": diagnostics}, sort_keys=True), file=sys.stderr, flush=True)
        return 1
    record["diagnostics"] = diagnostics
    write(target, record)
    print(json.dumps(record, indent=2, sort_keys=True, default=str)[:20000], flush=True)
    failures = []
    # Treat a refusal from the measured code as a finding. Record measure.py's
    # outcome and diagnostic counts. Write the part before failing on a crash,
    # reader disagreement, or a composition rule that differs from the adapter.
    if args.part == "wic_nulls" and not record["reader_check"]["equal"]:
        failures.append("the column reader disagrees with pandas")
    if args.part == "spm_composition":
        failures += source_check_failures(record["source_check"])
    if args.part == "wic_pair":
        failures += [
            f"measure.py --part {name} crashed (exit {child['returncode']}; stderr {child['stderr_status']})"
            for name, child in record["parts"].items()
            if child["outcome"] == "crashed"
        ]
    if failures:
        print("; ".join(failures), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
