"""Record which workflow run and which code produced a set of results.

Each run stamps its environment files with its run id and with the hashes of
the code it ran. After copying a run's artifacts into the results folder,
record the run::

    python scripts/provenance.py record measure --run 44904663719
    python scripts/provenance.py record score --run 44345993218

The weekly series is recorded in one step, with no copying beforehand::

    python scripts/provenance.py record series --run <run id>

It builds the new ``results/series`` in a scratch folder under ``out/``,
records and combines it there, and replaces ``results/series`` only when
every step has passed (:func:`record_series`). The series it replaces moves,
whole, into a folder under ``out/`` whose path the command writes to stderr
before the move; nothing here deletes it. It refuses to run unless ``out``,
``results`` and ``results/series`` are each a real folder or absent, and one
record of the series runs at a time in a checkout.

``record`` downloads the run's artifacts from GitHub (through ``gh``). For a
measurement or a score it refuses the committed results unless they are
exactly those artifacts' files, byte for byte, with none missing and none
extra, at any depth of each result folder; for the series it makes that
comparison on the copy it built from the artifacts, not on the series it
replaces. The record itself, and a folder or file a kind names as kept
outside the record, such as the earlier scoring runs or the combined series,
are not compared. It also
refuses stamps that name another repository or run, or that disagree on the
code; ``check`` and the tests compare that code with the tree. It writes each
file's hash, the code hashes from the stamps, and the run's commit, event and
times from GitHub, so nobody types them. Afterwards a test checks the
committed files against the recorded hashes; it does not download the
artifacts again.

Ask whether the committed results still match the code::

    python scripts/provenance.py check measure

It prints ``stale=true`` or ``stale=false``. The workflow reads that line to
decide whether to measure, and a test fails while results are stale. Scores
are also stale when the releases or dataset they scored differ from the ones
the committed measurement ran, or when that measurement read another dataset
than the Score workflow downloads, by hash, file, repository or revision.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fetch_wheels  # noqa: E402
import measure  # noqa: E402
import prepare_scoring  # noqa: E402
import series_combine  # noqa: E402
import series_points  # noqa: E402
from rules import file_hashes, stamped_by_one_run  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "PolicyEngine/us-model-version-drift"

# For each kind of result: the files that decide what a run produces, where
# its record lives, the artifacts it comes from, and the result files that
# carry the run's stamp. Each artifact maps to the folder that holds its
# committed copy and the pattern its files match there, at any depth. A kind's
# "outside" folders, left out at any depth, and its "outside_files", each left
# out by its exact path, sit beside the results but outside the record, with
# tests of their own. A kind whose artifacts' folders sit side by side in
# one result folder names it as its "folder": every other file there, at any
# depth, belongs to no artifact, so the checks refuse it. The comparison sits
# outside the measure record without being named: it is a pure function of
# the two environments' files, and a test rebuilds it byte for byte with the
# compare.py in the tree.
KINDS = {
    "measure": {
        "code": measure.MEASUREMENT_CODE,
        "record": "results/provenance.json",
        "artifacts": {
            "results-pinned": ("results/pinned", "**/*"),
            "results-head": ("results/head", "**/*"),
        },
        "stamped": ("results/pinned/environment.json", "results/head/environment.json"),
    },
    "score": {
        "code": prepare_scoring.SCORING_CODE,
        "record": "results/critical-targets/provenance.json",
        "artifacts": {"results-critical-targets": ("results/critical-targets", "**/*")},
        "outside": ("results/critical-targets/earlier",),
        "stamped": (
            *(f"results/critical-targets/scoring_inputs-{name}.json" for name in prepare_scoring.SCORING_JOBS),
            "results/critical-targets/combine.json",
        ),
    },
    # The weekly series: one artifact per point, each committed in its own
    # folder inside results/series. The combined series sits in results/series
    # beside those folders, outside the record, as the comparison sits outside
    # the measure record: a test rebuilds it byte for byte from the recorded
    # points' files with the series_combine.py in the tree. The workflow still
    # uploads it as the results-series artifact, which recording leaves alone.
    "series": {
        "code": series_points.SERIES_CODE,
        "record": "results/series/provenance.json",
        "folder": "results/series",
        "artifacts": {
            f"series-{version}": (f"results/series/{version}", "**/*") for version in series_points.point_versions()
        },
        "outside_files": tuple(f"results/series/{name}" for name in series_combine.FILES),
        "stamped": tuple(f"results/series/{version}/environment.json" for version in series_points.point_versions()),
    },
}


def code_hashes(kind: str = "measure", root: Path = ROOT) -> dict[str, str]:
    return file_hashes(root, KINDS[kind]["code"])


def recorded(kind: str = "measure", root: Path = ROOT) -> dict | None:
    path = root / KINDS[kind]["record"]
    return json.loads(path.read_text()) if path.exists() else None


def scores_differ_from_measured(root: Path = ROOT) -> list[str]:
    """How the scored releases and dataset differ from the measured ones.

    Besides the releases and the dataset's hash, this reports every way the
    committed measurement's dataset differs from the one the Score workflow
    downloads (``prepare_scoring.measured_dataset_failures``: its hash, file,
    repository or revision, which must equal the release folder's last path
    component exactly). A measurement on another revision, even of the same
    bytes, then makes the scores stale, so the Score workflow runs and its
    preflight refuses it, rather than skipping on a pull request. A path
    suffix of the folder, any other revision with a slash, and an empty
    revision count as another revision.
    """
    path = root / "results" / "critical-targets" / "critical_targets.json"
    if not path.exists():
        return ["no committed scores"]
    result = json.loads(path.read_text())
    found = []
    environments = {}
    for side, run in (("baseline", "pinned"), ("tested", "head")):
        environment = json.loads((root / "results" / run / "environment.json").read_text())
        environments[run] = environment
        if result[side]["versions"] != fetch_wheels.pins(environment):
            found.append(f"the {side} scores ran other releases than the {run} measurement")
        if result["dataset_sha256"] != environment["dataset"]["sha256"]:
            found.append(f"the scores read another dataset than the {run} measurement")
    found += prepare_scoring.measured_dataset_failures(environments)
    return found


def is_stale(kind: str = "measure", root: Path = ROOT) -> bool:
    """Whether the committed results predate the code in this tree, or, for
    scores, the committed measurement."""
    record = recorded(kind, root)
    if record is None or record.get("code_sha256") != code_hashes(kind, root):
        return True
    return kind == "score" and bool(scores_differ_from_measured(root))


def stamps(kind: str = "measure", root: Path = ROOT) -> list[dict]:
    return [json.loads((root / path).read_text()) for path in KINDS[kind]["stamped"]]


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def committed(kind: str = "measure", root: Path = ROOT) -> dict[str, str | None]:
    """The committed result files, each with the artifact it copies: every
    file under the artifact's folder, at any depth, except the record, the
    files in the kind's "outside" folders at any depth, and its
    "outside_files" by exact path, so a file under one of those names still
    counts. For a kind with a "folder", every other file there, at any depth,
    is listed too, with no artifact (None), so the checks refuse it as extra.
    A symbolic link counts as an entry, even a dangling one, so the checks
    can refuse it."""
    spec = KINDS[kind]
    outside = [root / path for path in spec.get("outside", ())]
    outside_files = set(spec.get("outside_files", ()))
    searched = [(artifact, folder, pattern) for artifact, (folder, pattern) in spec["artifacts"].items()]
    if "folder" in spec:
        searched.append((None, spec["folder"], "**/*"))
    out = {}
    for artifact, folder, pattern in searched:
        for path in sorted((root / folder).glob(pattern)):
            name = path.relative_to(root).as_posix()
            if name in out or name == spec["record"] or (path.is_dir() and not path.is_symlink()):
                continue
            if name in outside_files or any(path.is_relative_to(other) for other in outside):
                continue
            out[name] = artifact
    return out


def links_among(names, root: Path = ROOT) -> list[str]:
    """The names that are symbolic links. A result is a regular file; a link,
    even to identical bytes, is refused."""
    return sorted(name for name in names if (root / name).is_symlink())


def linked_folders(kind: str, root: Path = ROOT) -> list[str]:
    """The kind's result folders, or the folders above them inside the
    repository, that are symbolic links. Listing a linked folder follows the
    link, so its files would look like the folder's own."""
    found = set()
    for folder in [f for f, _ in KINDS[kind]["artifacts"].values()] + [str(Path(KINDS[kind]["record"]).parent)]:
        parts = Path(folder).parts
        for depth in range(1, len(parts) + 1):
            if (root.joinpath(*parts[:depth])).is_symlink():
                found.add(Path(*parts[:depth]).as_posix())
    return sorted(found)


def match_artifacts(kind: str, downloaded: dict[str, Path], root: Path = ROOT) -> dict[str, str]:
    """Each result file's hash, taken from the artifacts' bytes.

    Raises ``ValueError`` unless the committed files (``committed``: at any
    depth, apart from the kind's "outside" folders and "outside_files") are
    exactly the artifacts' files: none missing, none extra, every byte the
    same.
    """
    expected = {}
    for artifact, (folder, _) in KINDS[kind]["artifacts"].items():
        base = downloaded[artifact]
        for path in sorted(p for p in base.rglob("*") if p.is_file()):
            expected[f"{folder}/{path.relative_to(base).as_posix()}"] = sha256_of(path)
    have = committed(kind, root)
    links = links_among(have, root)
    found = [f"a symbolic link, not a folder: {name}" for name in linked_folders(kind, root)]
    found += [f"a symbolic link, not a file: {name}" for name in links]
    found += [f"missing from results: {name}" for name in sorted(set(expected) - set(have))]
    found += [f"not in the run's artifacts: {name}" for name in sorted(set(have) - set(expected) - set(links))]
    found += [
        f"differs from the run's artifact: {name}"
        for name in sorted(set(expected) & set(have) - set(links))
        if sha256_of(root / name) != expected[name]
    ]
    if found:
        raise ValueError("; ".join(found))
    return dict(sorted(expected.items()))


def files_differ_from_record(kind: str = "measure", root: Path = ROOT) -> list[str]:
    """How the committed result files differ from the recorded ones."""
    files = (recorded(kind, root) or {}).get("files", {})
    have = committed(kind, root)
    links = links_among(have, root)
    found = [f"a symbolic link, not a folder: {name}" for name in linked_folders(kind, root)]
    found += [f"a symbolic link, not a file: {name}" for name in links]
    found += [f"recorded but not committed: {name}" for name in sorted(set(files) - set(have))]
    found += [f"committed but not recorded: {name}" for name in sorted(set(have) - set(files) - set(links))]
    found += [
        f"changed since recording: {name}"
        for name in sorted(set(files) & set(have) - set(links))
        if sha256_of(root / name) != files[name]
    ]
    return found


def download(run: int, artifacts, dest: Path) -> dict[str, Path]:
    """Download each named artifact of the run into its own folder."""
    out = {}
    for name in artifacts:
        out[name] = dest / name
        subprocess.run(
            ["gh", "run", "download", str(run), "-R", REPOSITORY, "-n", name, "-D", str(out[name])],
            check=True,
        )
    return out


def gh_api(path: str) -> dict:
    done = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def run_facts(run: int) -> dict:
    """What GitHub records about one workflow run. The run finished when its
    last job did; the run's own ``updated_at`` can change later."""
    payload = gh_api(f"repos/{REPOSITORY}/actions/runs/{run}")
    if payload["conclusion"] != "success":
        raise SystemExit(f"run {run} concluded {payload['conclusion']}, not success")
    jobs = gh_api(f"repos/{REPOSITORY}/actions/runs/{run}/jobs?per_page=100")["jobs"]
    return {
        "workflow_run": run,
        "workflow": payload["name"],
        "url": payload["html_url"],
        "event": payload["event"],
        "head_sha": payload["head_sha"],
        "started": payload["run_started_at"],
        "completed": max(job["completed_at"] for job in jobs),
    }


def record_of(kind: str, run: int, root: Path, downloaded: dict[str, Path]) -> str:
    """The record of ``run`` for the results under ``root``, as JSON text.

    Raises ``ValueError`` unless the stamps name this repository and this run
    and agree on the code, and the results are exactly the downloaded
    artifacts' files (:func:`match_artifacts`). Exits unless GitHub reports
    the run a success (:func:`run_facts`).
    """
    found = stamps(kind, root)
    hashes = stamped_by_one_run(found, REPOSITORY, run)
    files = match_artifacts(kind, downloaded, root)
    record = {
        **run_facts(run),
        # On a pull request the job checks out a merge commit, not head_sha.
        "checked_out": sorted({item["run"]["github_sha"] for item in found}),
        "artifacts": list(KINDS[kind]["artifacts"]),
        "files": files,
        "code_sha256": hashes,
    }
    return json.dumps(record, indent=2, sort_keys=True) + "\n"


def present(path: Path) -> bool:
    """Whether anything, a dangling link included, sits at ``path``. Only a
    missing path counts as absent: a permission error is raised, never read
    as absence, whatever the Python version."""
    try:
        path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def record_series(run: int, root: Path = ROOT) -> str:
    """Put a Series run's points in ``results/series`` and record them.

    The run's point artifacts download into a scratch folder under ``out/``,
    which git ignores. There each ``series-<version>`` artifact becomes the
    folder ``<version>`` of a new copy of ``results/series``, which is
    recorded (:func:`record_of`) and then combined by the
    ``series_combine.py`` beside this file. Only when all of that has passed
    does :func:`swap_in` put the copy in place of ``results/series``. A
    failed or incomplete download, a refused record, a run GitHub does not
    report a success, or a failed combine therefore leaves the committed
    series, record included, where it was.

    The series a record replaces moves, whole, into a folder of its own
    under ``out/`` (``series-previous-*/series``), and nothing here deletes
    it or anything in it; :func:`swap_in` writes that folder's path to
    stderr before the move. The scratch folder, which holds only temporary
    files from this record, is removed as far as possible, and an error
    removing it is swallowed (:func:`discard_scratch`). Returns the record's
    text.

    Before anything downloads, :func:`series_lock` checks the layout and
    takes the lock: ``root`` is taken canonical, and ``out``, ``results``
    and ``results/series`` must each be a real folder or absent, never a
    symbolic link. The lock is held from before the checks of ``results``
    and ``results/series`` until the swap, the scratch cleanup and
    the last note are done, and another record refuses to start while it is
    held. These promises assume nothing else changes ``results/series`` or
    anything under ``out/`` while the record runs.
    """
    spec = KINDS["series"]
    root = root.resolve()
    scratch = root / "out"
    target = root / spec["folder"]
    with series_lock(scratch, target):
        tmp = Path(tempfile.mkdtemp(prefix="series-record-", dir=scratch))
        try:
            downloaded = download(run, list(spec["artifacts"]), tmp / "run")
            stage = tmp / "stage"
            for artifact, (folder, _) in spec["artifacts"].items():
                shutil.copytree(downloaded[artifact], stage / folder, symlinks=True)
            text = record_of("series", run, stage, downloaded)
            (stage / spec["record"]).write_text(text)
            new = stage / spec["folder"]
            combiner = Path(__file__).resolve().parent / "series_combine.py"
            done = subprocess.run(
                [sys.executable, str(combiner), str(new), "--out", str(new)], capture_output=True, text=True
            )
            if done.returncode != 0:
                raise ValueError(f"the combiner failed (exit {done.returncode}): {done.stderr.strip()}")
            target.parent.mkdir(parents=True, exist_ok=True)
            previous = swap_in(new, target, Path(tempfile.mkdtemp(prefix="series-previous-", dir=scratch)))
        finally:
            discard_scratch(tmp)
        if previous is not None:
            note(f"the series this record replaced is at {previous}; this command deletes nothing there")
    return text


@contextmanager
def series_lock(scratch: Path, target: Path):
    """Check the layout a record of the series needs, and hold this
    checkout's lock on recording it.

    ``scratch`` (``out/``) and ``target`` (``results/series``) sit under a
    canonical root. ``out``, ``results`` and ``results/series`` must each be
    a real folder or absent, never a symbolic link or anything else
    (:func:`folder_or_absent`); ``out`` is checked before the lock, which
    opens it, and the other two under it. Then moving ``results/series``
    cuts off no path to ``out/``, and two checkouts reach the same real
    ``results/series`` only through a bind mount or a hard-linked folder,
    which a record does not support, nor a checkout path with a line break
    in it; so the lock on this checkout's
    ``out/`` keeps out every other record of the same series.

    The lock is an exclusive ``flock`` on ``out/`` itself, so no lock file
    is left behind. It is released when the ``with`` block ends, however it
    ends; in :func:`record_series` that is after the swap, the scratch
    cleanup and the last note. While it is held elsewhere, this
    raises ``ValueError``. Either refusal can leave ``out/`` created, but
    starts no download or swap."""
    import fcntl

    folder_or_absent(scratch)
    scratch.mkdir(exist_ok=True)
    folder = os.open(scratch, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        try:
            fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError(
                f"the lock on {scratch} was held when this record tried to take it, so another record "
                "of the series may be running; no download or swap started"
            ) from None
        folder_or_absent(target.parent)
        folder_or_absent(target)
        yield
    finally:
        os.close(folder)


def folder_or_absent(path: Path) -> None:
    """Raise ``ValueError`` unless ``path`` is a real folder or absent: a
    symbolic link, even to a folder, or anything else is refused. A
    permission error is raised."""
    try:
        mode = path.lstat().st_mode
    except (FileNotFoundError, NotADirectoryError):
        return
    if not stat.S_ISDIR(mode):
        raise ValueError(
            f"{path} is a symbolic link or not a folder; a record of the series needs a real folder "
            "there, or nothing; no download or swap started"
        )


def note(message: str) -> None:
    """Write a line to stderr as far as it can, and nothing anywhere else:
    with no stderr, nothing is written. Ordinary errors writing it are
    swallowed, so a failed write never replaces what happened."""
    try:
        stream = sys.stderr
        if stream is not None:
            stream.write(f"{message}\n")
    except Exception:
        pass


def discard_scratch(folder: Path) -> None:
    """Remove one record's scratch folder, which holds only temporary files
    from that record, as far as possible; stderr says, as far as it can, if
    the folder is left. Errors removing or checking it are swallowed, so they
    change neither the series nor what the record raised; an interrupt is
    not, and ends the command."""
    try:
        shutil.rmtree(folder, ignore_errors=True)
    except Exception:
        pass
    try:
        if present(folder):
            note(f"the scratch folder {folder} is left; it holds only temporary files from this record")
    except Exception:
        pass


def swap_in(new: Path, target: Path, holding: Path) -> Path | None:
    """Put ``new`` in place of ``target``: an existing ``target`` is first
    renamed into ``holding``, then ``new`` is renamed into place. Returns
    where the replaced copy is kept, or None if there was none.

    The caller passes a fresh, empty ``holding`` folder that is neither
    ``target`` nor inside it, a ``target`` that is a real folder or absent,
    and paths that moving ``target`` does not cut off; :func:`record_series`
    and :func:`series_lock` see to this.

    Nothing here deletes the replaced copy or anything in it. Before it
    moves, a line naming where it goes is written to stderr and flushed;
    with no stderr, or if stderr does not report writing the whole line,
    nothing moves. With no replaced copy, no line is written.

    If an exception stops the swap, an interrupt included (a signal that
    kills the process outright skips all of this):

    - before the replaced copy starts to move, the stop is raised again;
    - after that, where the replaced copy is gets checked. If the check
      fails, nothing more moves and an error names the two places it could
      have been when the swap stopped. If it is not in ``holding``, the
      stop is raised again;
    - if it is in ``holding`` and the new copy is seen in place, it stays
      there, a line on stderr says so if it can, and the stop is raised
      again;
    - if it is in ``holding`` and the new copy is not known to be in place,
      a rename back to ``target`` is tried. If that rename raises and the
      replaced copy is still in ``holding``, or where it is cannot be
      checked, an error says where it was, or the two places it could have
      been; otherwise the stop is raised again.

    A further interrupt during any of this can be raised in place of the
    stop.

    Whether the new copy is in place is read from ``new``: once nothing is
    left there, the rename that moved it has happened. If ``new`` cannot be
    checked, the undo is tried anyway: a folder renames only onto a missing
    or empty one, and the new copy is never empty, so the undo cannot go
    over it. Removing ``holding`` is tried if it is left empty on the
    branches that know the replaced copy is not in it.
    """
    previous = holding / target.name
    aside = False
    try:
        if present(target):
            stream = sys.stderr
            if stream is None:
                raise OSError(f"there is no stderr to name where the committed series would go, so it did not move from {target}")
            line = f"if the committed series moves, it goes to {previous}; this command deletes nothing there\n"
            if stream.write(line) != len(line):
                raise OSError(f"stderr did not report writing all of the line naming where the committed series would go, so it did not move from {target}")
            stream.flush()
            # Set before the rename: a stop inside it may come after the move.
            aside = True
            target.rename(previous)
        new.rename(target)
    except BaseException as stopped:
        if not aside:
            remove_if_empty(holding)
            raise
        stop = f"the swap stopped ({type(stopped).__name__}: {stopped})"
        try:
            left = present(previous)
        except BaseException as probe:
            raise OSError(
                f"{stop} and where the committed series was could not be checked "
                f"({type(probe).__name__}: {probe}); when the swap stopped, it was at {target} or kept at {previous}"
            ) from stopped
        if not left:
            remove_if_empty(holding)
            raise
        try:
            arrived = not present(new)
        except BaseException:
            arrived = False
        if arrived:
            note(f"{stop} after the new series was in place; the series it replaced is kept at {previous}")
            raise
        try:
            previous.rename(target)
        except BaseException as undo:
            undid = f"{type(undo).__name__}: {undo}"
            try:
                back = not present(previous)
            except BaseException:
                raise OSError(
                    f"{stop}; putting the committed series back raised {undid}, and where it was could not "
                    f"be checked; when the swap stopped, it was at {target} or kept at {previous}"
                ) from stopped
            if not back:
                raise OSError(
                    f"{stop} and the committed series could not go back ({undid}); when the swap stopped, "
                    f"it was kept at {previous}"
                ) from stopped
            remove_if_empty(holding)
            raise
        remove_if_empty(holding)
        raise
    if aside:
        return previous
    remove_if_empty(holding)
    return None


def remove_if_empty(folder: Path) -> None:
    """Remove ``folder`` if it is empty; never anything in it."""
    try:
        folder.rmdir()
    except OSError:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("record", "check"))
    parser.add_argument("kind", choices=sorted(KINDS))
    parser.add_argument("--run", type=int, help="the workflow run id, for record")
    args = parser.parse_args()
    if args.action == "check":
        print(f"stale={'true' if is_stale(args.kind) else 'false'}")
        return 0
    if args.run is None:
        parser.error("record needs --run")
    try:
        if args.kind == "series":
            text = record_series(args.run)
        else:
            # The stamps are committed files: check them before anything downloads.
            stamped_by_one_run(stamps(args.kind, ROOT), REPOSITORY, args.run)
            with tempfile.TemporaryDirectory() as tmp:
                downloaded = download(args.run, list(KINDS[args.kind]["artifacts"]), Path(tmp))
                text = record_of(args.kind, args.run, ROOT, downloaded)
            (ROOT / KINDS[args.kind]["record"]).write_text(text)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"cannot record run {args.run}: {exc}")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
