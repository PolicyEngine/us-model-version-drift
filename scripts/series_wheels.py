"""Read each series point's policyengine-us wheel by HTTP range requests.

For every point in ``envs/series/points.json``, this reads three things from
the release's PyPI wheel without downloading the whole file: the zip central
directory, ``policyengine_us/system.py``, and each member
``policyengine_us/variables/**/<variable>.py`` for the panel's variables. From
them it takes the release's ``DEFAULT_DATASET`` and ``DEFAULT_DATASET_SHA256``
and the panel variables that no such member defines with
``class <variable>(``.

``python scripts/series_wheels.py`` compares what it reads with points.json
and exits 1 on any difference. ``--write`` writes what it reads into
points.json instead.

A member that defines the class does not show that the release registers the
variable. Each point's job checks both facts again at run time:
``series_points.py stamp`` calls ``measure.require_measured_default``, and
``measure.py --part panel`` fails the part when the release's system lacks a
panel variable.

This file sits outside the series code list (``series_points.SERIES_CODE``): it
writes points.json, which is on that list, but no point's run reads it.
Standard library only.
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Callable, Iterable, Mapping
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure  # noqa: E402
import series_points  # noqa: E402

SYSTEM = "policyengine_us/system.py"
VARIABLES = "policyengine_us/variables/"
# The points.json fields this script reads from each wheel.
FIELDS = ("default_dataset", "default_dataset_sha256", "panel_variables_missing")


def panel_variables() -> list[str]:
    return sorted({variable for _, variable, _, _ in measure.PANEL})


class RangeReader(io.RawIOBase):
    """A seekable file over ``fetch(start, end)``, which returns the bytes
    from ``start`` to ``end`` inclusive. It keeps count of what it fetched."""

    def __init__(self, fetch: Callable[[int, int], bytes], size: int) -> None:
        self.fetch, self.size, self.pos = fetch, size, 0
        self.requests = self.fetched = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = 0) -> int:
        self.pos = {0: offset, 1: self.pos + offset, 2: self.size + offset}[whence]
        return self.pos

    def readinto(self, buffer) -> int:
        if self.pos >= self.size or not len(buffer):
            return 0
        end = min(self.pos + len(buffer), self.size) - 1
        data = self.fetch(self.pos, end)
        if len(data) != end - self.pos + 1:
            raise OSError(f"asked for bytes {self.pos}-{end}, got {len(data)} bytes")
        buffer[: len(data)] = data
        self.pos += len(data)
        self.requests += 1
        self.fetched += len(data)
        return len(data)


def http_range(url: str) -> Callable[[int, int], bytes]:
    def fetch(start: int, end: int) -> bytes:
        with urlopen(Request(url, headers={"Range": f"bytes={start}-{end}"}), timeout=120) as response:
            if response.status != 206:
                raise OSError(f"{url}: a range request answered {response.status}, not 206")
            return response.read()

    return fetch


def open_wheel(fetch: Callable[[int, int], bytes], size: int) -> tuple[zipfile.ZipFile, RangeReader]:
    reader = RangeReader(fetch, size)
    return zipfile.ZipFile(io.BufferedReader(reader, buffer_size=1 << 16)), reader


def assigned_string(source: str, name: str) -> str:
    """The string a module assigns to ``name`` at top level, exactly once."""
    found = [
        node.value
        for node in ast.parse(source).body
        if isinstance(node, ast.Assign) and [getattr(t, "id", None) for t in node.targets] == [name]
    ]
    if len(found) != 1:
        raise ValueError(f"{SYSTEM} assigns {name} {len(found)} times at top level, not once")
    value = ast.literal_eval(found[0])
    if not isinstance(value, str):
        raise ValueError(f"{SYSTEM} assigns {name} a {type(value).__name__}, not a string")
    return value


def wheel_facts(archive: zipfile.ZipFile, variables: Iterable[str]) -> dict:
    """What points.json records about one wheel: the release's default
    dataset and its certified hash, and which variables no member file
    ``policyengine_us/variables/**/<variable>.py`` defines as a class."""
    names = archive.namelist()
    source = archive.read(SYSTEM).decode()
    missing = []
    for variable in variables:
        files = [n for n in names if n.startswith(VARIABLES) and n.endswith(f"/{variable}.py")]
        pattern = re.compile(rf"^class {re.escape(variable)}\(", re.M)
        if not any(pattern.search(archive.read(n).decode()) for n in files):
            missing.append(variable)
    return {
        "default_dataset": assigned_string(source, "DEFAULT_DATASET"),
        "default_dataset_sha256": assigned_string(source, "DEFAULT_DATASET_SHA256"),
        "panel_variables_missing": sorted(missing),
    }


def differences(point: Mapping, facts: Mapping) -> list[str]:
    return [
        f"{point['version']}: points.json has {field} {point.get(field)!r}, the wheel {facts[field]!r}"
        for field in FIELDS
        if point.get(field) != facts[field]
    ]


def pypi_wheel(version: str) -> dict:
    """PyPI's record of the one wheel a policyengine-us release publishes."""
    with urlopen(f"https://pypi.org/pypi/policyengine-us/{version}/json", timeout=60) as response:
        files = [item for item in json.load(response)["urls"] if item["packagetype"] == "bdist_wheel"]
    if len(files) != 1:
        raise ValueError(f"policyengine-us {version} publishes {len(files)} wheels; expected one")
    item = files[0]
    return {"filename": item["filename"], "sha256": item["digests"]["sha256"], "url": item["url"], "size": item["size"]}


def read_point(point: Mapping, variables: list[str]) -> tuple[dict, RangeReader]:
    wheel = pypi_wheel(point["version"])
    recorded = point["wheel"]
    if (wheel["filename"], wheel["sha256"]) != (recorded["filename"], recorded["sha256"]):
        raise ValueError(f"{point['version']}: PyPI publishes {wheel['filename']} {wheel['sha256']}, not points.json's wheel")
    archive, reader = open_wheel(http_range(wheel["url"]), wheel["size"])
    with archive:
        return wheel_facts(archive, variables), reader


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="write what the wheels hold into points.json")
    args = parser.parse_args()
    path = series_points.ROOT / series_points.POINTS
    document = json.loads(path.read_text())
    variables = panel_variables()
    found = []
    if document.get("panel_variables_checked") != variables:
        found.append("points.json's panel_variables_checked is not measure.PANEL's variables")
        document["panel_variables_checked"] = variables
    for point in document["points"]:
        facts, reader = read_point(point, variables)
        print(
            f"{point['version']}: {facts['default_dataset']} {facts['default_dataset_sha256'][:12]}…, "
            f"missing {facts['panel_variables_missing'] or 'none'}; read {reader.fetched:,} of {reader.size:,} bytes "
            f"in {reader.requests} range requests",
            flush=True,
        )
        found += differences(point, facts)
        point.update(facts)
    if args.write:
        path.write_text(json.dumps(document, indent=2) + "\n")
        return 0
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
