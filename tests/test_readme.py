"""The figures the README quotes recompute from the committed files.

Each test computes figures from ``results/``, or from the committed inputs
that chose a run's releases and dataset (``envs/`` and the Measure workflow),
and requires the README to quote them as written. When a new measurement
changes a figure, a test here fails until the README changes with it. Figures
the README takes from the releases' source, such as Medicare spending per
enrollee or a regulation's age limit, are not results, and no committed file
holds them. ``SOURCE_FIGURES`` lists each with the release and file it comes
from, and test_source_figures quotes them and checks the arithmetic between
them and the results.
"""

import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
RESULTS = ROOT / "results"
README = (ROOT / "README.md").read_text()
RUNS = ("pinned", "head")


def load(*parts: str) -> dict:
    return json.loads(RESULTS.joinpath(*parts).read_text())


def quoted(*figures: str) -> None:
    for figure in figures:
        assert figure in README, figure


def panel(period: int) -> dict[str, dict]:
    return {row["id"]: row for row in load("comparison.json")["panel"] if row["period"] == period}


def release(run: str) -> str:
    return load(run, "environment.json")["packages"]["policyengine-us"]


PINNED, HEAD = release("pinned"), release("head")

# The last Measure run with another head release, kept in results/earlier/.
# Its note names the head release it measured, the core release with it and
# the commit that held its results; every earlier run before it held that head
# release (EARLIER_RELEASES in tests/test_results.py).
EARLIER_RUN = "run-44907751024-panel-rows.json"
# The earlier runs of this head release, each under earlier measurement code,
# kept in results/earlier/ as well. Each note names the head release it
# measured.
REPEAT_RUNS = ("run-45800841504-panel-rows.json", "run-46204427789-panel-rows.json")
EARLIER_NOTE = re.search(
    r"\(results/provenance\.json at commit (\w+)\), with policyengine-us (\S+) and policyengine-core (\S+) as head",
    json.loads((RESULTS / "earlier" / EARLIER_RUN).read_text())["note"],
)
EARLIER_COMMIT, EARLIER_HEAD, EARLIER_CORE = EARLIER_NOTE.groups()
REPOSITORY = "https://github.com/PolicyEngine/us-model-version-drift"

# The last Score run that tested another release, kept in
# results/critical-targets/earlier/. Its note names the releases it scored.
EARLIER_SCORES = "run-45207756243-rows.json"
# The earlier Score runs that tested this head release, each under earlier
# scoring code. Each note names the releases it scored.
REPEAT_SCORES = ("run-45806827463-rows.json", "run-46204427795-rows.json")
EARLIER_SCORE_RELEASES = re.search(
    r"which scored policyengine-us (\d+\.\d+\.\d+) against (\d+\.\d+\.\d+)",
    json.loads((RESULTS / "critical-targets" / "earlier" / EARLIER_SCORES).read_text())["note"],
).groups()


def pct(value: float, places: int = 1) -> str:
    return f"{value * 100:+.{places}f}%".replace("-", "−")


def bn(value: float, places: int = 2) -> str:
    return f"${abs(value) / 1e9:,.{places}f}bn"


ONES = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen",
)
TENS = {2: "twenty", 3: "thirty", 4: "forty"}
ORDINAL = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh")
SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def spelled(count: int) -> str:
    """A count as the README spells it, from zero to 49."""
    if count < 20:
        return ONES[count]
    tens, ones = divmod(count, 10)
    return TENS[tens] if ones == 0 else f"{TENS[tens]}-{ONES[ones]}"


def comment(path: Path) -> str:
    """The comment lines of a requirements file, joined into one line."""
    return " ".join(line[1:].strip() for line in path.read_text().splitlines() if line.startswith("#"))


# The policyengine bundle whose United States model line pinned.txt holds.
BUNDLE = re.search(r"the policyengine (\S+) bundle", comment(ROOT / "envs" / "pinned.txt")).group(1)


def test_environments():
    for run in RUNS:
        packages = load(run, "environment.json")["packages"]
        quoted(f"| `{run}` | {packages['policyengine-us']} | {packages['policyengine-core']} | {packages['spm-calculator']} |")
    # The time, day and version come from the requirements file that chose
    # them, which also names the core release.
    note = comment(ROOT / "envs" / "head.txt")
    time, day, version = re.search(
        r"The newest policyengine-us on PyPI at (\d\d:\d\d UTC) on (\d{4}-\d\d-\d\d), when this file chose it "
        r"\((\S+), uploaded",
        note,
    ).groups()
    assert version == HEAD
    core = load("head", "environment.json")["packages"]["policyengine-core"]
    assert f"with policyengine-core {core}: its floor, and the newest core release then" in note
    quoted(
        f"`head` holds {HEAD}, the newest policyengine-us on PyPI at {time} on {day}, when this repository chose it, "
        f"and policyengine-core {core}, the newest core release then and the lowest that {HEAD} accepts"
    )
    quoted(f"`pinned` holds the releases the `policyengine` {BUNDLE} package names for the United States.")


def test_release_labels():
    """Every policyengine-us release the README names is one the results
    name, a point of the weekly series or the one the defect replay
    installs, so a label cannot go stale after the next measurement."""
    points = json.loads((ROOT / "envs" / "series" / "points.json").read_text())["points"]
    series = {point["version"] for point in points}
    replayed = {
        line.split("==")[1].strip()
        for line in (ROOT / "envs" / "replay" / "engine-shipped.txt").read_text().splitlines()
        if line.startswith("policyengine-us==")
    }
    assert len(replayed) == 1
    named = set(re.findall(r"\b2\.\d+\.\d+\b", README))
    assert {PINNED, HEAD, EARLIER_HEAD} <= named
    assert named <= {PINNED, HEAD, EARLIER_HEAD} | series | replayed


# The README's level-two sections that this measurement writes. A section that
# another change adds, such as a series of releases or a replay of a shipped
# defect, names the versions it installs, and that change's tests check them.
MEASUREMENT_SECTIONS = (
    "Results",
    "What this does not show",
    "Method",
    "Measure again",
    "Score again",
    "Run one environment yourself",
)


def sections(text: str) -> dict[str, str]:
    """The README's level-two sections by heading, with the text before the
    first heading under ``""``."""
    parts = re.split(r"^## (.+)$", text, flags=re.MULTILINE)
    return {"": parts[0], **dict(zip(parts[1::2], parts[2::2]))}


def test_replay_quotes_its_runtime_and_mapping_environments():
    """The README names the installed pins, their executor lock and the PyPI control."""
    from replay import read_pins

    readme = sections(README)["Defect replay"]
    env = ROOT / "envs" / "replay"
    engine = read_pins(env / "engine-shipped.txt")
    executor_path = env / "simapi-executor.pins.txt"
    executor = read_pins(executor_path)
    commit = re.search(r"\bat ([0-9a-f]{40}),", comment(executor_path))
    assert commit, "the executor pins must name their source commit"
    shipped = read_pins(env / "py-6.2.3.txt")["policyengine[us]"]
    control = read_pins(env / "py-6.2.5.txt")["policyengine[us]"]
    assert executor["policyengine"] == shipped
    releases = json.loads((ROOT / "envs" / "policyengine-pins.json").read_text())["releases"]
    requirements = releases[shipped]["requires_dist"]
    assert requirements and requirements == releases[control]["requires_dist"]

    assert (
        f"under policyengine-us {engine['policyengine-us']}, policyengine-core {engine['policyengine-core']} "
        f"and spm-calculator {engine['spm-calculator']}, the runtime policyengine"
    ) in readme
    assert (
        f"Every version in `{env.relative_to(ROOT)}` comes from the sim-api executor lock at `{commit[1][:8]}`, "
        f"which shipped policyengine {shipped}, except the control's policyengine {control}, "
        f"whose requirements on PyPI equal {shipped}'s."
    ) in readme
    assert f"runs policyengine's own WIC mapping on them under {shipped} and {control}." in readme


def test_replay_quotes_the_regional_dataset_route():
    """Both region kinds use the recorded replay file across the full release range."""
    readme = sections(README)["Defect replay"]
    evidence = json.loads((ROOT / "envs" / "policyengine-pins.json").read_text())
    routing = evidence["us_region_datasets"]["releases"]
    releases = sorted(routing, key=lambda version: tuple(map(int, version.split("."))))
    regional = load("replay", "regional", "parts", "wic-nulls.regional.engine-shipped.json")
    dataset = regional["dataset"]["file"]
    matches = [
        version for version in releases
        if all(routing[version][region]["dataset"] == dataset for region in ("state", "congressional_district"))
    ]
    assert matches and matches == releases[1:-1]
    assert set(matches) == evidence["releases"].keys()
    for version in (releases[0], releases[-1]):
        assert all(routing[version][region]["dataset"] != dataset for region in ("state", "congressional_district"))
    assert f"policyengine {matches[0]} to {matches[-1]} sent state and district regions to `{dataset}`." in readme


def test_replay_quotes_the_recorded_wic_parts_and_source_input_check():
    """The introduction uses the engines and WIC column from the recorded parts."""
    readme = sections(README)["Defect replay"]
    pair = load("replay", "national", "parts", "wic-pair.national.engine-shipped.json")
    nulls = load("replay", "regional", "parts", "wic-nulls.regional.engine-shipped.json")
    register = load("replay", "regional", "parts", "register.regional.engine-shipped.json")
    parts = pair["parts"]
    measure_script = "scripts/measure.py"
    assert measure_script in pair["code_sha256"]
    column = "would_claim_wic"
    assert parts["wic_loaded"]["payload"][f"{column}_is_a_variable"] is False
    assert column in nulls["where"]
    assert register["reverse_source_input_check"]["declared"]
    engine = pair["packages"]["policyengine-us"]
    source_engine = register["packages"]["policyengine-us"]
    assert f"The national default stores the WIC take-up draw as `{column}`, a name {engine} does not define." in readme
    assert f"runs `{measure_script}`'s {spelled(len(parts))} WIC parts under {engine}." in readme
    assert f"The replay counts the file's missing `{column}` values" in readme
    declared_by = register["reverse_source_input_check"]["declared_by"]
    assert f"checks that the file's person table stores every SPM source input {source_engine} declares (`{declared_by}`)" in readme


def test_replay_explains_its_output():
    """Name the recorded workflow and artifact and keep the agreed output description."""
    readme = sections(README)["Defect replay"]
    record = load("replay", "provenance.json")
    (report,) = (name for name in record["files"] if Path(name).name == "replay.md")
    (artifact,) = record["artifacts"]
    replay_script = "scripts/replay.py"
    assert replay_script in record["code_sha256"]
    assert f"The `{record['workflow']}` workflow asks whether" in readme
    assert (
        f"[`{report}`]({report}) lists every check. Its measured results come from the part files beside it, "
        f"its expected values from `{replay_script}`, and its runner table from the timing logs."
    ) in readme
    assert (
        "Every part writes counts, names, verdicts and exception types, never rows. "
        "It quotes an exception's message or code only when it equals, character for character, one the replay "
        "expects, and counts a stored category it does not expect as other."
    ) in readme
    assert (
        "It names an exception's type, an exit status, or a name the model returns, such as the input it set, "
        "only when the replay expects it too, and records a fixed label otherwise. "
        "Each part runs in a worker process: the replay counts the lines and bytes the worker prints, never prints "
        "them, and writes the worker's files into the job folder only after they pass its guard. "
        "The worker gets none of the files Actions reads back, such as the step summary. "
        "The combine takes only the files each job writes, from one run of one version of the replay code, "
        "and checks that the WIC files equal the payloads their part carries."
    ) in readme
    assert (
        f"Then put the run's `{artifact}` artifact in `{Path(report).parent}`, record the run, "
        "and check that the table rebuilds from the part files and the timing logs in `logs/`:"
    ) in readme


def test_versions():
    """The versions of any package that the title and the measurement's
    sections name equal exactly the set the committed files record: the two
    environments, the previous head, the policyengine bundle pinned.txt
    names, and the parent build's engine. A version the committed files do
    not record fails, and so does a recorded one these sections leave out."""
    found = sections(README)
    assert set(MEASUREMENT_SECTIONS) <= set(found), "a measurement section was renamed or removed"
    text = "".join(found[name] for name in ("", *MEASUREMENT_SECTIONS))
    environments = [load(run, "environment.json")["packages"] for run in RUNS]
    parent = scored("critical_targets.json")["inputs"]["estimates_from"]
    recorded = {packages[name] for packages in environments for name in ("policyengine-us", "policyengine-core", "spm-calculator")}
    recorded |= {EARLIER_HEAD, EARLIER_CORE, BUNDLE, parent["policyengine-us"], parent["policyengine-core"]}
    assert set(re.findall(r"(?<![\d.])\d+\.\d+\.\d+(?!\.?\d)", text)) == recorded


def test_previous_measurement_links():
    """The README links the previous measurement's README and results at the
    commit that held them, and names the head release they measured."""
    assert EARLIER_HEAD != HEAD
    quoted(
        f"Commit `{EARLIER_COMMIT}` keeps the [README]({REPOSITORY}/blob/{EARLIER_COMMIT}/README.md) and "
        f"[results]({REPOSITORY}/tree/{EARLIER_COMMIT}/results) of the previous measurement, which had "
        f"policyengine-us {EARLIER_HEAD} as head.",
        f"### What moved between {EARLIER_HEAD} and {HEAD}",
        f"The previous measurement held policyengine-us {EARLIER_HEAD} and policyengine-core {EARLIER_CORE} as head "
        f"([README]({REPOSITORY}/blob/{EARLIER_COMMIT}/README.md) and "
        f"[results]({REPOSITORY}/tree/{EARLIER_COMMIT}/results) at commit `{EARLIER_COMMIT}`)",
    )
    scores = json.loads((RESULTS / "critical-targets" / "earlier" / EARLIER_SCORES).read_text())
    assert EARLIER_SCORE_RELEASES == (PINNED, EARLIER_HEAD)
    quoted(
        f"`results/earlier/{EARLIER_RUN}` keeps that run's panel rows, and "
        f"`results/critical-targets/earlier/{EARLIER_SCORES}` keeps the scores from Score run "
        f"{scores['workflow_run']}, which scored {EARLIER_HEAD}. Against that Measure run,"
    )
    # Head changed both packages between the two measurements.
    assert EARLIER_CORE != load("head", "environment.json")["packages"]["policyengine-core"]
    quoted("Head changed both packages, so a move can come from either.")


def checked_columns(join: dict) -> dict[str, int]:
    """The stored person inputs a recorded join compared with the
    simulation's, each with the number of people whose values differed. A run
    recorded before the join also checked ``person_household_id`` named its
    one column under ``check_column``."""
    differ = join["check_column_rows_that_differ"]
    return dict(differ) if isinstance(differ, dict) else {join["check_column"]: differ}


def test_wic_table_and_shares():
    wic = {run: {**load(run, "wic-loaded.json"), **load(run, "wic-stored.json")} for run in RUNS}
    loaded = " | ".join(bn(wic[run]["wic_as_loaded"]) for run in RUNS)
    stored = " | ".join(bn(wic[run]["wic_with_stored_draw"]) for run in RUNS)
    gaps = []
    for run in RUNS:
        gap = wic[run]["wic_as_loaded"] - wic[run]["wic_with_stored_draw"]
        gaps.append(f"{bn(gap)} ({gap / wic[run]['wic_with_stored_draw'] * 100:+.0f}%)")
    quoted(
        f"| As the release loads the dataset | {loaded} |",
        f"| With the stored draw applied | {stored} |",
        f"| Difference, relative to the total with the stored draw | {' | '.join(gaps)} |",
    )
    shares = {(f"{wic[run]['take_up_share_with_stored_draw'] * 100:.2f}%", f"{wic[run]['stored_draw_share_true_unweighted'] * 100:.2f}%") for run in RUNS}
    assert len(shares) == 1, "the README quotes one share for both releases"
    weighted, unweighted = shares.pop()
    assert all(wic[run]["take_up_share_as_loaded"] == 1 for run in RUNS)
    quoted(
        "As loaded, the take-up input defaults to true for every person.",
        f"Applying the stored draw sets the January 2024 take-up input to true for {weighted} of people, counting "
        "each at their person weight.",
        f"Unweighted, {unweighted} of stored person rows carry a true draw.",
    )
    people = {wic[run]["person_ids_in_simulation"] for run in RUNS}
    assert len(people) == 1
    quoted(f"the table and the simulation hold the same {people.pop():,} ids")
    periods = {wic[run]["period"] for run in RUNS}
    assert len(periods) == 1
    period = periods.pop()
    quoted(
        f"| WIC, {period} | {PINNED} | {HEAD} |",
        f"This repository applied the stored draw for one year and one total: WIC in {period}.",
    )


def wic_period() -> int:
    """The one year both runs applied the stored draw for."""
    periods = {load(run, "wic-loaded.json")["period"] for run in RUNS}
    assert len(periods) == 1
    return periods.pop()


def test_wic_join():
    """The checks each recorded join made, from ``results/*/wic-stored.json``,
    and what the measurement code refuses, as the README describes them. The
    ids the join keyed on are test_wic_join_ids's."""
    joins = {run: load(run, "wic-stored.json") for run in RUNS}
    columns = set()
    for run in RUNS:
        join = joins[run]["join"]
        assert join["stored_ids_unique"] and join["simulation_ids_unique"] and join["same_id_sets"], run
        assert join["same_row_order"], run
        differ = checked_columns(join)
        assert differ and not any(differ.values()), run
        columns.add(tuple(differ))
        assert joins[run]["stored_draw_missing"] == 0, run
    # A run recorded by older measurement code checked fewer columns than the
    # code now does.
    assert len(columns) == 1, "the README names one set of checked columns for both releases"
    people = {joins[run]["person_ids_in_simulation"] for run in RUNS}
    assert len(people) == 1
    names = [f"`{column}`" for column in columns.pop()]
    agree = f"{names[0]} equals" if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]} equal"
    # The width of the signed integers the measurement code compares ids as.
    import measure

    bits = measure.INT64_MAX.bit_length() + 1
    assert (measure.INT64_MIN, measure.INT64_MAX) == (-(2 ** (bits - 1)), 2 ** (bits - 1) - 1)
    quoted(
        f"copied `would_claim_wic` into `takes_up_wic_if_eligible` for each month of {wic_period()}, matching each "
        "stored `person_id` to ",
        "no id repeats in the stored table or in the simulation, the table and the simulation hold the same "
        f"{people.pop():,} ids, and the stored table lists them in the simulation's order. Each matched person's "
        f"stored {agree} the simulation's, and every matched person has a stored draw.",
        # What the measurement code refuses (integer_ids and checked_join in
        # scripts/measure.py), and the reordering the order check catches.
        f"The measurement code stops if an id is not a whole number a {bits}-bit integer holds, or repeats,",
        "the two sets of ids differ, the stored table lists them in another order, a person lacks a draw, a draw "
        f"holds a value other than true or false, or the stored {' or '.join(names)} differs for any person. A "
        "reordering that keeps each person's id with their row fails the order check.",
        # The same refusals, in the Method section.
        f"or whose ids are not whole numbers a {bits}-bit integer holds, or whose ids or their order differ from the "
        "ids",
        "or whose ages or household ids, matched on those ids, differ from the simulation's.",
    )


# The README's words for the ids a recorded join matched the stored draw to.
# A run recorded before the join keyed on the ids policyengine-core carries
# with each loaded row names no ``simulation_ids``: it keyed on the modeled
# ``person_id``.
JOINED_ON = {
    "population": 'the id policyengine-core carries with each loaded row (`simulation.populations["person"].ids`)',
    "modeled_person_id": "the modeled `person_id`",
}


def test_wic_join_ids():
    """The ids each recorded join matched the stored draw to, from
    ``results/*/wic-stored.json``. A join on the carried ids also compared
    the modeled ``person_id`` with them, and the README then says so and
    names the reordering its checks cannot see. A run recorded before that
    join names no ``simulation_ids``, and the README must then name the
    modeled ``person_id``. So this fails while the README describes a newer
    join than the recorded run made."""
    joins = {run: load(run, "wic-stored.json")["join"] for run in RUNS}
    keys = {join.get("simulation_ids", "modeled_person_id") for join in joins.values()}
    assert len(keys) == 1, "the README names one set of ids for both releases"
    (key,) = keys
    quoted(f"for each month of {wic_period()}, matching each stored `person_id` to {JOINED_ON[key]}.")
    if key == "population":
        for run, join in joins.items():
            differ = join["modeled_person_id_rows_that_differ"]
            assert type(differ) is int and differ == 0, run
        quoted(
            "Under both releases, the modeled `person_id` equals those ids row for row, no id repeats",
            "or repeats, the modeled `person_id` differs from the carried ids in any row, the two sets of ids differ",
            "A loader that reordered people who share their age and household, and assigned both the carried ids and "
            "the modeled `person_id` by row position, would still pass.",
            "differ from the ids policyengine-core carries with the simulation's rows",
            "So do a simulation whose modeled `person_id` differs from those ids,",
        )


def test_column_contract():
    contracts = {run: load(run, "contract.json") for run in RUNS}
    assert contracts["pinned"]["stored_columns"] == contracts["head"]["stored_columns"]
    quoted(f"The dataset stores {contracts['pinned']['stored_columns']} distinct columns")
    quoted(f"| Class of stored column | {PINNED} | {HEAD} |")
    labels = {
        "input_variable": "Defined as an input",
        "computed_variable": "Defined as computed",
        "not_a_variable": "Not defined, with a model-style name",
        "raw_field": "Not defined, a raw field named outside the model's convention",
    }
    for name, label in labels.items():
        quoted(f"| {label} | {contracts['pinned']['counts'][name]} | {contracts['head']['counts'][name]} |")
    unmatched = ", ".join(
        f"{contracts[run]['counts']['not_a_variable'] + contracts[run]['counts']['raw_field']} under {release(run)}" for run in RUNS
    )
    quoted(f"({unmatched})")
    tables = {tuple(sorted(contracts[run]["tables"])) for run in RUNS}
    assert len(tables) == 1
    quoted(f"The dataset stores {contracts['pinned']['stored_columns']} distinct columns across {spelled(len(tables.pop()))} tables.")
    neither = set(contracts["pinned"]["not_a_variable"]) & set(contracts["head"]["not_a_variable"])
    named = {"would_claim_wic", "medicare_part_b_premiums", "filing_status_input"}
    assert named <= neither
    lineage = neither - named
    assert all(re.search(r"^source_|_source_id$|_support_channel$|_support_clone_index$", name) for name in lineage)
    quoted(
        f"Neither release defines {len(neither)} of the model-style names. {spelled(len(lineage)).capitalize()} hold "
        "source and lineage identifiers; `would_claim_wic`, `medicare_part_b_premiums` and `filing_status_input` make "
        f"up the other {spelled(len(named))}."
    )


def test_loader_warning():
    """policyengine-core's one warning for each load counts the unmatched
    columns and names the first ten, each a raw field."""
    contracts = {run: load(run, "contract.json") for run in RUNS}
    warnings, listed = set(), set()
    for run in RUNS:
        contract = contracts[run]
        warnings.add(contract["loader_messages_total"])
        (message,) = contract["loader_messages_sample"]
        count, names, more = re.search(r"contains (\d+) column\(s\) .* were ignored: (.*), … \((\d+) more\)$", message).groups()
        names = names.split(", ")
        unmatched = contract["counts"]["not_a_variable"] + contract["counts"]["raw_field"]
        assert int(count) == unmatched == len(names) + int(more), run
        assert names == sorted(names) and set(names) <= set(contract["classes"]["raw_field"]), run
        listed.add(len(names))
    assert len(warnings) == len(listed) == 1
    first = spelled(listed.pop())
    quoted(
        f"policyengine-core logs {spelled(warnings.pop())} warning for each load.",
        f"names the first {first} in sorted order. All {first} name raw Census fields.",
    )


def test_definitions_that_changed():
    """The stored columns whose definition the README says changed between
    the releases, from each contract's recorded definitions."""
    defined = {run: load(run, "contract.json")["definitions"] for run in RUNS}
    mortgage = ("first_home_mortgage_interest", "second_home_mortgage_interest")
    assert all(defined["head"][column] is None and defined["pinned"][column] == "input" for column in mortgage)
    quoted(
        f"{HEAD} defines neither `first_home_mortgage_interest` nor `second_home_mortgage_interest`. {PINNED} "
        "defines both as inputs."
    )
    assert defined["head"]["tax_unit_role_input"] == "input" and defined["pinned"]["tax_unit_role_input"] is None
    quoted(f"{HEAD} defines `tax_unit_role_input` as an input. {PINNED} does not define it.")
    social = [
        column
        for column in defined["pinned"]
        if column.startswith("social_security_") and defined["pinned"][column] == "input" and defined["head"][column] == "computed"
    ]
    order = ["social_security_retirement", "social_security_disability", "social_security_survivors", "social_security_dependents"]
    assert sorted(social) == sorted(order)
    quoted(
        f"{PINNED} defines {spelled(len(social))} stored Social Security columns as inputs "
        f"({', '.join(f'`{column}`' for column in order)}). {HEAD} gives all {spelled(len(social))} a formula"
    )
    assert defined["pinned"]["weeks_worked"] == "computed" and defined["head"]["weeks_worked"] == "input"
    quoted(f"{PINNED} gives `weeks_worked` a formula", f"so for 2024 it reads the stored value. {HEAD} defines it as an input.")


def test_spm_inputs():
    """The columns each release's SPM module requires a dataset to supply and
    forbids it to store, and which of them the dataset stores."""
    contracts = {run: load(run, "contract.json") for run in RUNS}
    assert contracts["pinned"]["declared"] == contracts["head"]["declared"]
    declared = contracts["pinned"]["declared"]
    required, rejected = declared["DATASET_SOURCE_INPUTS"], declared["REJECTED_DATASET_INPUTS"]
    for run in RUNS:
        stored = set(contracts[run]["definitions"])
        assert set(required) <= stored and not set(rejected) & stored, run
        assert not contracts[run]["required_source_inputs_missing"] and not contracts[run]["rejected_inputs_stored"], run
    (column,) = required
    quoted(
        f"`policyengine_us.spm` in each release lists {spelled(len(required))} column a dataset must supply, `{column}` "
        f"(`DATASET_SOURCE_INPUTS`), and {len(rejected)} a dataset must not store (`REJECTED_DATASET_INPUTS`). The "
        f"dataset stores the first and none of the {len(rejected)}."
    )


ROWS = {
    "Federal income tax": "income_tax_net",
    "Child Tax Credit": "ctc_total",
    "Earned Income Tax Credit": "eitc_total",
    "SNAP": "snap_total",
    "SSI": "ssi_total",
    "TANF": "tanf_total",
    "State income tax": "state_income_tax_total",
    "Net value of Medicare coverage (`medicare_cost`)": "medicare_cost_total",
    "Household net income": "household_net_income_total",
    "People in poverty under the model's Supplemental Poverty Measure (`person_in_poverty`)": "people_in_spm_poverty",
}


def test_panel_table():
    rows = {period: panel(period) for period in (2024, 2026)}
    assert len(rows[2024]) == 20
    quoted(f"The table gives the change from `pinned` to `head` for {spelled(len(ROWS))} of the {len(rows[2024])} rows")
    # Every row but the counts reports dollars.
    counts = {period: sorted(metric_id for metric_id, row in rows[period].items() if row["unit"] != "usd") for period in rows}
    assert counts[2024] == counts[2026] == ["medicaid_enrollment", "people_in_spm_poverty", "snap_units"]
    quoted(
        f"Each row reports a weighted total in dollars, except {spelled(len(counts[2024]))} counts: SPM units that "
        "receive SNAP, people enrolled in Medicaid, and people in poverty."
    )
    quoted(f"| Row | {' | '.join(str(period) for period in sorted(rows))} |")
    for label, metric_id in ROWS.items():
        changes = " | ".join(pct(rows[period][metric_id]["relative_difference"]) for period in (2024, 2026))
        quoted(f"| {label} | {changes} |")


# The one row that cannot move between these releases: Social Security in
# 2024 equals the stored values under both. Medicaid spending moves, because
# the head release adds a year of state spending totals.
FIXED = {2024: {"social_security_total"}, 2026: set()}


def test_stability_counts():
    # FIXED holds exactly the rows that did not move.
    unmoved = {
        period: {metric_id for metric_id, row in panel(period).items() if row["relative_difference"] is not None and abs(row["relative_difference"]) < 1e-6}
        for period in FIXED
    }
    assert unmoved == FIXED
    assert panel(2024)["social_security_total"]["difference"] == 0
    count = sum(map(len, FIXED.values()))
    (year,) = [period for period, fixed in FIXED.items() if fixed]
    assert FIXED[year] == {"social_security_total"}
    quoted(
        f"{('One', 'Two', 'Three')[count - 1]} row{'s' if count > 1 else ''} cannot move between these releases: "
        f"Social Security in {year}, which equals the stored values under both.",
        f"Both releases give the same total Social Security in {year}.",
    )
    counts = {}
    for period, fixed in FIXED.items():
        ratios = [row["relative_difference"] for metric_id, row in panel(period).items() if metric_id not in fixed and row["relative_difference"] is not None]
        counts[period] = (sum(abs(ratio) < 0.025 for ratio in ratios), len(ratios))
    quoted(
        f"Leaving that row out, {counts[2024][0]} of the {counts[2024][1]} rows with a ratio "
        f"moved less than 2.5% in 2024, and {counts[2026][0]} of {counts[2026][1]} did in 2026"
    )
    # Every row the table shows as 2.5% that moved 2.5% or more, which the
    # README names so the counts do not read as wrong.
    shown_at_the_limit = sorted(
        (period, metric_id)
        for period, fixed in FIXED.items()
        for metric_id, row in panel(period).items()
        if metric_id not in fixed
        and row["relative_difference"] is not None
        and abs(row["relative_difference"]) >= 0.025
        and pct(row["relative_difference"])[1:] == "2.5%"
    )
    assert shown_at_the_limit == [(2024, "snap_total"), (2026, "eitc_total")]
    eitc, snap = panel(2026)["eitc_total"]["relative_difference"], panel(2024)["snap_total"]["relative_difference"]
    assert f"{abs(eitc) * 100:.2f}" == f"{abs(snap) * 100:.2f}"
    quoted(
        f"The Earned Income Tax Credit in 2026 (shown as {pct(eitc)}) and SNAP in 2024 (shown as {pct(snap)}) "
        f"each moved {abs(eitc) * 100:.2f}%"
    )


def test_medicaid_spending_and_enrollment():
    medicaid = {period: panel(period)["medicaid_total"] for period in (2024, 2026)}
    baseline = {bn(row["baseline"]) for row in medicaid.values()}
    tested = {bn(row["tested"]) for row in medicaid.values()}
    change = {pct(row["relative_difference"]) for row in medicaid.values()}
    assert len(baseline) == len(tested) == len(change) == 1, "the README quotes one figure for both years"
    enrollment = {period: panel(period)["medicaid_enrollment"]["relative_difference"] for period in (2024, 2026)}
    assert enrollment[2024] < 0 < enrollment[2026]
    quoted(
        f"Medicaid spending rises from {baseline.pop()} to {tested.pop()} ({change.pop()}) in both years, while "
        f"enrollment falls {-enrollment[2024] * 100:.1f}% in 2024 and rises {enrollment[2026] * 100:.1f}% in 2026."
    )


def test_part_d_surcharge():
    rows = {period: panel(period)["medicare_part_d_irmaa_total"] for period in (2024, 2026)}
    assert rows[2024]["baseline"] == 0 and rows[2024]["relative_difference"] is None
    without = [row["relative_difference"] for row in panel(2024).values()].count(None)
    assert without == 1
    quoted(
        f"{spelled(without).capitalize()} 2024 row has no ratio.",
        f"{PINNED} puts Medicare's income-related surcharge on Part D premiums "
        f"(`income_adjusted_part_d_premium_surcharge`) at $0 and {HEAD} at {bn(rows[2024]['tested'])}.",
        f"so {PINNED} sets every surcharge to zero",
        f"In 2026, when the surcharge reads 2024 income, {PINNED} gives {bn(rows[2026]['baseline'])} and {HEAD} "
        f"{bn(rows[2026]['tested'])}.",
    )


def test_dollar_and_people_changes():
    rows = panel(2024)
    poverty = rows["people_in_spm_poverty"]
    quoted(
        f"In dollars and people for 2024: federal income tax rose ${rows['income_tax_net']['difference'] / 1e9:.0f}bn",
        f"state income tax fell ${-rows['state_income_tax_total']['difference'] / 1e9:.0f}bn",
        f"fell from {poverty['baseline'] / 1e6:.1f} million to {poverty['tested'] / 1e6:.1f} million",
    )
    medicare = rows["medicare_cost_total"]
    quoted(f"it rose ${medicare['difference'] / 1e9:.0f}bn ({pct(medicare['relative_difference'])}) in 2024")


def test_run_times():
    seconds = {run: [load(run, f"panel-{period}.json")["seconds"] for period in (2024, 2026)] for run in RUNS}
    quoted(
        f"took {seconds['pinned'][0]:.0f} and {seconds['pinned'][1]:.0f} seconds on {PINNED}, "
        f"and {seconds['head'][0]:.0f} and {seconds['head'][1]:.0f} seconds on {HEAD}"
    )
    runs = [seconds]
    for path in sorted((RESULTS / "earlier").glob("*.json")):
        earlier = json.loads(path.read_text())
        if "panel_seconds" in earlier:
            runs.append({run: [earlier["panel_seconds"][run][str(period)] for period in (2024, 2026)] for run in RUNS})
    repeats = [load("earlier", name)["panel_seconds"] for name in REPEAT_RUNS]
    # The repeats sort last among the earlier runs, in the order REPEAT_RUNS lists them.
    assert [{run: dict(zip(("2024", "2026"), r)) for run, r in each.items()} for each in runs[-len(repeats):]] == repeats
    previous = len(runs) - 1 - len(repeats)
    quoted(f"Across this run and the {spelled(len(runs) - 1)} earlier runs in `results/earlier/` that finished both years")
    span = {run: (min(s for r in runs for s in r[run]), max(s for r in runs for s in r[run])) for run in RUNS}
    # The head span mixes two releases, and the README says which.
    quoted(
        f"a panel year took {span['pinned'][0]:.0f} to {span['pinned'][1]:.0f} seconds on {PINNED} "
        f"and {span['head'][0]:.0f} to {span['head'][1]:.0f} seconds on the head release "
        f"({EARLIER_HEAD} in {spelled(previous)} of the earlier runs, {HEAD} in the other {spelled(len(repeats))} and in this one)"
    )
    ratios = [r["head"][i] / r["pinned"][i] for r in runs for i in range(2)]
    quoted(f"the head release took between {min(ratios):.1f} and {max(ratios):.1f} times as long as {PINNED}.")


def test_measurement_duration():
    record = load("provenance.json")
    started, completed = (datetime.fromisoformat(record[key].replace("Z", "+00:00")) for key in ("started", "completed"))
    quoted(f"The recorded run took {(completed - started).total_seconds() / 60:.0f} minutes")
    quoted(f"workflow run {record['workflow_run']}]")
    quoted(f"Measured on {record['started'][:10]}: [workflow run {record['workflow_run']}]({record['url']})")


def test_scoring_duration():
    record = scored("provenance.json")
    started, completed = (datetime.fromisoformat(record[key].replace("Z", "+00:00")) for key in ("started", "completed"))
    quoted(
        f"The recorded run took {(completed - started).total_seconds() / 60:.0f} minutes, from its start to the end "
        "of its last job (`results/critical-targets/provenance.json`)"
    )


def test_earlier_row_count():
    """The earlier runs measured 2.2.2 as pinned, as this run did, and another
    head release. The README counts their rows by release and claims equal
    digits only for the release both measured."""
    earlier = [
        json.loads(path.read_text()) for path in sorted((RESULTS / "earlier").glob("*.json")) if path.name not in REPEAT_RUNS
    ]
    rows = {run: sum(len(each["rows"][run]) for each in earlier) for run in RUNS}
    assert EARLIER_HEAD != HEAD
    now = {(row["period"], row["id"]): row["baseline"] for row in load("comparison.json")["panel"]}
    for each in earlier:
        for row in each["rows"]["pinned"]:
            assert now[(row["period"], row["id"])] == row["value"], row
    # Only run 44907751024's note names the head release. Every other earlier
    # run's head rows equal its rows exactly, so they measured that release too.
    named = {(row["period"], row["id"]): row["value"] for row in load("earlier", EARLIER_RUN)["rows"]["head"]}
    for each in earlier:
        for row in each["rows"]["head"]:
            assert named[(row["period"], row["id"])] == row["value"], (each["workflow_run"], row)
    # The first run stopped partway into 2026; the others hold every row.
    assert max(each["workflow_run"] for each in earlier) == load("earlier", EARLIER_RUN)["workflow_run"]
    first, *rest = sorted(earlier, key=lambda each: each["workflow_run"])
    assert all(len(each["rows"][run]) == len(now) for each in rest for run in RUNS)
    assert {row["period"] for row in first["rows"]["head"]} == {2024, 2026} and len(first["rows"]["head"]) < len(now)
    # The first run held two panel years in one process and stopped partway
    # into the second: both releases have fewer of that year's rows than a
    # complete run, and its note says both runners shut down then.
    years = sorted({row["period"] for run in RUNS for row in first["rows"][run]})
    complete = {year: sum(period == year for period, _ in now) for year in years}

    def short(run: str, year: int) -> bool:
        return sum(row["period"] == year for row in first["rows"][run]) < complete[year]

    (stopped,) = [year for year in years if any(short(run, year) for run in RUNS)]
    assert all(short(run, stopped) for run in RUNS)
    assert "in one process" in first["note"] and f"both runners shut down partway into {stopped}" in first["note"]
    # The day each other run's note gives. The first run's note gives none, so
    # the README dates only the others.
    dated = {each["workflow_run"]: re.search(r"\bon (\d{4}-\d\d-\d\d)\b", each["note"]) for each in earlier}
    days = sorted(match.group(1) for match in dated.values() if match)
    assert [run for run, match in dated.items() if not match] == [first["workflow_run"]]
    assert len(days) == len(rest)
    quoted(
        f"{('One', 'Two', 'Three', 'Four', 'Five')[len(earlier) - 1]} earlier runs, under earlier versions of this "
        f"code, measured the same panel with {EARLIER_HEAD} as head. The first, {first['workflow_run']}, stopped "
        f"partway into {stopped} (see the last section); the other {spelled(len(rest))} ran from {days[0]} to "
        f"{days[-1]}.",
        f"Of the rows they measured, {sum(rows.values())} in all, the {rows['pinned']} under {PINNED} equal this "
        "run's in every digit",
        f"The other {rows['head']} rows came from {EARLIER_HEAD}, and each equals the matching row of the last of those "
        f"runs in every digit; the subsection on {EARLIER_HEAD} and {HEAD} compares that run with this one.",
        f"The first run, [{first['workflow_run']}]({first['url']}), held {spelled(len(years))} panel years in one "
        f"process, and both runners shut down partway into the {ORDINAL[years.index(stopped)]} year.",
    )


def test_repeats_of_this_head():
    """Each earlier run of this head release, each under the measurement code
    before a later commit changed it, gave this run's rows in every digit."""
    now = {
        run: {(row["period"], row["id"]): row[side] for row in load("comparison.json")["panel"]}
        for run, side in (("pinned", "baseline"), ("head", "tested"))
    }
    repeats = [load("earlier", name) for name in REPEAT_RUNS]
    links, commits, counts = [], [], set()
    for repeat in repeats:
        assert f"with policyengine-us {HEAD} and" in repeat["note"]
        assert repeat["workflow_run"] != load("provenance.json")["workflow_run"]
        before = {run: {(row["period"], row["id"]): row["value"] for row in repeat["rows"][run]} for run in RUNS}
        assert before == now, repeat["workflow_run"]
        counts.add(sum(len(rows) for rows in before.values()))
        # The note names the day the run was recorded and the last commit that
        # held its results, the commit that changed the measurement code.
        day, commit = re.search(
            r"recorded on (\d{4}-\d\d-\d\d) \(results/provenance\.json at commit (\w+)\)", repeat["note"]
        ).groups()
        links.append(f"[{repeat['workflow_run']}]({repeat['url']}) on {day}")
        commits.append(commit)
    # REPEAT_RUNS lists every kept run of this head release.
    runs = sorted((RESULTS / "earlier").glob("*.json"))
    named = [path.name for path in runs if f"with policyengine-us {HEAD} and" in json.loads(path.read_text())["note"]]
    assert sorted(named) == sorted(REPEAT_RUNS)
    (every,) = counts
    # Every earlier run measured the pinned release, and gave this run's rows
    # for it (test_earlier_row_count and the check above).
    quoted(
        f"{spelled(len(repeats)).capitalize()} more, {' and '.join(links)}, measured {HEAD} as head under earlier "
        f"measurement code (before commits {' and '.join(commits)}).",
        f"Each of their {every} rows equals this run's in every digit.",
        f"The earlier runs in `results/earlier/` gave exactly this run's panel rows for each release both measured: "
        f"{PINNED} in all {spelled(len(runs))}, and {HEAD} in runs "
        f"{' and '.join(str(repeat['workflow_run']) for repeat in repeats)}.",
    )


def test_moves_since_the_previous_head():
    """The head rows of the run recorded before this one, against this run's."""
    earlier = load("earlier", EARLIER_RUN)
    assert EARLIER_HEAD != HEAD
    now = {
        run: {(row["period"], row["id"]): row[side] for row in load("comparison.json")["panel"]}
        for run, side in (("pinned", "baseline"), ("head", "tested"))
    }
    before = {run: {(row["period"], row["id"]): row["value"] for row in earlier["rows"][run]} for run in RUNS}
    assert {run: set(before[run]) for run in RUNS} == {run: set(now[run]) for run in RUNS}
    assert all(before["pinned"][key] == now["pinned"][key] for key in before["pinned"])
    same = [key for key in before["head"] if before["head"][key] == now["head"][key]]
    quoted(
        f"none of the {len(before['pinned'])} pinned rows moved, and {len(same)} of the {len(before['head'])} "
        "head rows stayed the same to every digit"
    )
    change = {key: now["head"][key] / before["head"][key] - 1 for key in before["head"]}
    spending = {period: (before["head"][(period, "medicaid_total")], now["head"][(period, "medicaid_total")]) for period in (2024, 2026)}
    shown = {(f"{change[(period, 'medicaid_total')] * 100:.1f}%", bn(old), bn(new)) for period, (old, new) in spending.items()}
    assert len(shown) == 1, "the README quotes one figure for both years"
    rise, old, new = shown.pop()
    # The previous head's total matches the pinned release's at the displayed
    # precision, and the README states how far apart the two are in dollars.
    assert {bn(now["pinned"][(period, "medicaid_total")]) for period in (2024, 2026)} == {old}
    gaps = {period: before["head"][(period, "medicaid_total")] - now["pinned"][(period, "medicaid_total")] for period in (2024, 2026)}
    widest = max(abs(gap) for gap in gaps.values())
    limit = math.ceil(widest / 1000) * 1000
    assert 0 < widest < limit
    signed = ", ".join(f"{'−' if gap < 0 else '+'}${abs(gap):,.0f} in {period}" for period, gap in gaps.items())
    quoted(
        f"Medicaid spending rose {rise} in both years, from {old} to {new}. {EARLIER_HEAD}'s total differed from "
        f"{PINNED}'s by less than ${limit:,} in either year ({signed}), so the step from {EARLIER_HEAD} to {HEAD} "
        f"accounts for the rise since {PINNED} to within that amount, for the reason the aggregate panel gives."
    )
    enrolled = {period: change[(period, "medicaid_enrollment")] for period in (2024, 2026)}
    assert all(value < 0 for value in enrolled.values())
    assert len({f"{-value * 100:.1f}" for value in enrolled.values()}) == 1
    quoted(
        f"{HEAD} enrolls {-enrolled[2024] * 100:.1f}% fewer people in Medicaid than {EARLIER_HEAD} did, in both years "
        f"({now['head'][(2024, 'medicaid_enrollment')]:,.0f} against {before['head'][(2024, 'medicaid_enrollment')]:,.0f} in 2024)",
        "The panel cannot split the fall among these changes, or between them and policyengine-core.",
    )
    others = {key: value for key, value in change.items() if key[1] not in ("medicaid_total", "medicaid_enrollment")}
    largest = max(others, key=lambda key: abs(others[key]))
    assert abs(others[largest]) < 0.003 and largest == (2026, "snap_total") and others[largest] < 0
    quoted("Every other head row moved less than 0.3%.", f"SNAP in 2026 fell most, by {-others[largest] * 100:.2f}%.")
    medicare = [key for key in before["head"] if key[1] in ("medicare_cost_total", "medicare_part_d_irmaa_total")]
    assert len(medicare) == 4 and all(key in same for key in medicare)
    quoted(
        "The four Medicare rows stayed the same to every digit: `medicare_cost` and the Part D surcharge, in 2024 and 2026."
    )


@pytest.mark.parametrize(
    "figure",
    (
        "16 of the 19",
        "15 of 20",
        "33 to 47 minutes",
        "Nothing here attributes a row's movement to a particular change.",
        "Nothing here attributes any other movement",
        "One movement is attributed to a cause",
        # Figures of the measurement with 2.144.4 as head.
        "204 in all",
        "it stays at $880.02bn",
        "Two rows cannot move",
        "Four earlier scoring runs",
        "in three places",
        "about 15 minutes",
        "seconds on 2.144.4",
        "under 2.144.4, for none",
        # Wording a review replaced.
        "for promotion",
        "Times vary a lot",
        "comes to",
        # The WIC join now requires the row order and checks two columns.
        "It records the row order but does not require it.",
        "or the stored age differs for any person",
        # The Medicaid adult group's coverage condition, stated more widely
        # than 2.154.0 applies it, and a direction the source does not show.
        "to a parent or caretaker relative whose child under the state's age limit",
        "can move it either way",
        # Wording a verification replaced: Medicare enrollment is modeled, not
        # reported, and the join's checks miss any reordering within a group
        # of people who share age and household, not only a swap of two.
        "such as employer coverage or Medicare",
        "Two people of the same age in the same household, swapped",
        # Wording the second review replaced. The join keys on the ids the
        # loader carries with each row, and a reordering that keeps those ids
        # with their rows fails; filing a return does not take a child out of
        # the modeled tax unit; 2.144.4's Medicaid total equals 2.2.2's only
        # to the displayed precision; 2.154.0 was the newest release at the
        # time it was chosen, not all day; no committed file holds the
        # publication gate's count or the runners' memory.
        "matching people on `person_id`",
        "Any reordering of people who share both their age and their household would still pass",
        "who files their own return",
        "gave the same total as",
        "the whole rise since",
        "the newest policyengine-us on PyPI on 2026-11-26",
        "the newest core release that day",
        "13 of the 18 exact requirements",
        "16 GB",
        # The Score workflow's rules before the second review: a revision that
        # ended the release folder's path passed, and a column both releases
        # read stopped the count even when the head release read nothing new.
        "a revision that names the pinned release folder",
        "If both releases read a column, the count stops the job",
        # Wording the second review's verification replaced. The checks miss
        # any reordering of people who share age and household, not only a
        # swap of two, and only when the loader assigns both the carried ids
        # and the modeled person_id by row position; and no committed file
        # dates the first earlier run.
        "A loader that swapped two people who share their age and household",
        "from 2026-11-17 to 2026-11-21 and under earlier versions of this code",
        "if an id is not a whole number or repeats",
    ),
)
def test_superseded_figures_are_gone(figure):
    assert figure not in README


def test_dataset_and_runtime():
    """The dataset, its revision, tag and size, the bundle the pinned release
    comes from, and the runtime, from each run's environment, pinned.txt and
    the Measure workflow."""
    environments = {run: load(run, "environment.json") for run in RUNS}
    assert environments["pinned"]["dataset"] == environments["head"]["dataset"]
    dataset = environments["head"]["dataset"]
    sha = dataset["sha256"]
    assert all(environments[run]["release_default_dataset_sha256"] == sha for run in RUNS)
    defaults = {environments[run]["release_default_dataset"] for run in RUNS}
    assert len(defaults) == 1
    tag = defaults.pop().rsplit("@", 1)[1]
    quoted(
        f"the Microcosm US default dataset, `{dataset['file']}` (sha256 `{sha[:8]}…{sha[-5:]}`). Each release checks the "
        "file it loads against that hash.",
        f"read at version {BUNDLE}).",
        f"Each run downloads the dataset from the Hugging Face dataset `{dataset['repo']}` at revision "
        f"`{dataset['revision']}` and checks its hash.",
        f"Each release loads its default from the tag `{tag}` and verifies the file against that hash",
        f"A run downloads about {round(dataset['bytes'] / 1e6, -1):.0f} MB.",
    )
    pythons = {".".join(environments[run]["python"].split(".")[:2]) for run in RUNS}
    assert len(pythons) == 1
    python = pythons.pop()
    workflow = (ROOT / ".github" / "workflows" / "measure.yml").read_text()
    assert f"uv venv --python {python} .venv" in workflow
    assert set(re.findall(r"runs-on: (\S+)", workflow)) == {"ubuntu-latest"}
    quoted(
        f"The environments run Python {python}; `results/*/environment.json` records its patch version",
        f"uv venv --python {python} .venv",
        "On a GitHub-hosted `ubuntu-latest` runner",
    )


def test_panel_years():
    periods = sorted({row["period"] for row in load("comparison.json")["panel"]})
    assert len(periods) == 2
    quoted(
        f"Each release extends the {periods[0]} file to {periods[1]} with its own uprating factors. The {periods[1]} rows "
        "therefore mix differences in rules with differences in uprating.",
        f"--part panel --period {periods[0]}",
    )


def test_medicare_spending_ratio():
    """The README takes each release's Medicare spending per enrollee from
    its source; the ratio it states follows from the two figures it quotes."""
    old = re.search(r"values spending per enrollee at \$([\d,]+) in \d{4}", README).group(1)
    new, more = re.search(r"spending per enrollee, \$([\d,]+) in \d{4}, (\d+)% more", README).groups()
    assert round((int(new.replace(",", "")) / int(old.replace(",", "")) - 1) * 100) == int(more)


# The figures the README takes from a release's source, each with the release
# and the file in its policyengine_us package that holds the figure. No
# committed file holds a release's source, so no test can recompute these.
# The list names the file to check each against, and the README cannot change
# a figure unless this list changes with it. Each release must be one the
# results record, so a new measurement fails test_source_figures until each
# figure is checked against the release it measured.
SOURCE_FIGURES = (
    # The 2021 value, which applies until the next entry, in 2025.
    ("2.2.2", "parameters/calibration/gov/hhs/medicare/per_capita_cost.yaml",
     "values spending per enrollee at $11,080 in 2024, a 2021 figure for Parts A and B"),
    ("2.154.0", "parameters/calibration/gov/hhs/medicare/per_capita_cost.yaml",
     "all Medicare spending per enrollee, $16,779 in 2024"),
    # Each YYYY-01-01 entry holds federal fiscal year YYYY; later years reuse
    # the latest.
    ("2.154.0", "parameters/calibration/gov/hhs/medicaid/totals/spending.yaml",
     "labels them fiscal 2023, and adds each state's spending for fiscal 2024"),
    ("2.154.0", "parameters/calibration/gov/hhs/medicaid/totals/spending.yaml", "which it reads for 2024 and later years"),
    # The formula reads the year two before the benefit year; its
    # documentation says the value may be zero.
    ("2.2.2", "variables/gov/hhs/medicare/eligibility/medicare_irmaa_magi_two_years_prior.py",
     "The surcharge depends on income from two years earlier."),
    ("2.2.2", "variables/input/weeks_worked.py", "gives `weeks_worked` a formula that starts in 2025"),
    ("2.154.0", "variables/gov/hhs/medicaid/eligibility/categories/adult/meets_medicaid_adult_group_child_coverage_requirement.py",
     "condition on children's coverage (42 CFR 435.119(c))"),
    ("2.154.0", "variables/gov/hhs/medicaid/eligibility/categories/adult/is_adult_for_medicaid_nfc.py",
     "the adult group (42 CFR 435.119)"),
    # 19 in every state but New Jersey.
    ("2.154.0", "parameters/gov/hhs/medicaid/eligibility/categories/adult/child_coverage/age_limit.yaml",
     "younger than the state's age limit (19, or 21 in New Jersey)"),
    ("2.154.0", "parameters/gov/hhs/medicaid/eligibility/undocumented/aged.yaml", "in New York, at 65 or older from 2024"),
    ("2.154.0", "parameters/gov/hhs/medicaid/eligibility/regardless_of_immigration_status/child_age_limit.yaml",
     "New Jersey's coverage, from 2023, of children under 19"),
)


def test_source_figures():
    """The figures the README takes from the releases' source, as
    SOURCE_FIGURES lists them, and the arithmetic between them and the
    results."""
    for version, path, figure in SOURCE_FIGURES:
        assert version in (PINNED, HEAD), path
        quoted(figure)
    # The Part D surcharge reads income from two years before the year it
    # charges, so on the panel's first year it reads a year before the file.
    lookback = 2
    (sentence,) = [figure for _, path, figure in SOURCE_FIGURES if path.endswith("medicare_irmaa_magi_two_years_prior.py")]
    assert f"income from {spelled(lookback)} years earlier" in sentence
    first, last = sorted({row["period"] for row in load("comparison.json")["panel"]})
    quoted(
        f"{PINNED} reads it from {first - lookback}, a year this {first} file has no inputs for",
        f"In {last}, when the surcharge reads {last - lookback} income",
    )
    # The example falls under New Jersey's age limit and at or above every
    # other state's, so it turns on tax-unit membership alone.
    other, new_jersey = map(int, re.search(r"age limit \((\d+), or (\d+) in New Jersey\)", README).groups())
    (example,) = map(int, re.findall(r"a (\d+)-year-old in New Jersey who lives with a parent but belongs to a "
                                     r"separate modeled tax unit does not", README))
    assert other <= example < new_jersey
    # The issue's link text and address name the same issue.
    text, address = re.search(r"\[PolicyEngine/microcosm#(\d+)\]\(https://github\.com/PolicyEngine/microcosm/issues/"
                              r"(\d+)\) tracks the stored column", README).groups()
    assert text == address


SCORED = RESULTS / "critical-targets"


def scored(name: str) -> dict:
    return json.loads((SCORED / name).read_text())


def test_scoring_run_and_counts():
    record = scored("provenance.json")
    quoted(f"Scored on {record['started'][:10]}: [workflow run {record['workflow_run']}]({record['url']})")
    result = scored("critical_targets.json")
    exact, table = result["exact"]["tally"], result["table_1_4"]["tally"]
    assert exact["rows"] == exact["baseline_within"] == exact["tested_within"]
    assert table["rows"] == table["baseline_within"] == table["tested_within"]
    tolerances = {row["tolerance"] for row in result["table_1_4"]["rows"]}
    assert len(tolerances) == 1
    quoted(
        f"Both releases keep all {exact['rows']} scored target rows of Microcosm's "
        f"{len(result['exact_requirement_ids'])} exact critical requirements within tolerance",
        f"Both also keep within ±{tolerances.pop() * 100:.0f}% all {table['rows']} national dollar rows of SOI Table 1.4",
    )


def test_scoring_inputs():
    """The Microcosm commit, the parent build and its engine, the SPM
    geography and the scored year, as ``critical_targets.json`` records them."""
    result = scored("critical_targets.json")
    parent = result["inputs"]["estimates_from"]
    letter = re.match(r"populace-us-\d{4}-build([a-z])-", parent["build_id"]).group(1).upper()
    manifest = parent["manifest"]["url"].rsplit("/", 1)[1]
    built = datetime.fromisoformat(parent["built_at"])
    quoted(
        f"at microcosm commit `{result['microcosm_commit'][:7]}`",
        f"Microcosm's build {letter} of {built:%B %Y} (`{parent['build_id']}`), which `{manifest}` in the release names.",
        f"So the build's own estimates in the tables come from build {letter}, which used policyengine-us "
        f"{parent['policyengine-us']} and policyengine-core {parent['policyengine-core']}.",
    )
    spm = result["spm"]
    assert result["inputs"]["derived_diagnostics"]["added"] == {"build.post_export_scoring": {"spm": spm}}
    quoted(f"`scripts/prepare_scoring.py` adds `{json.dumps(spm)}`")
    quoted(f"only for the rows Microcosm names, in {result['period']}.")


def test_unscored_row():
    result = scored("critical_targets.json")
    rows = result["unscored_critical_rows"]
    (row,) = rows
    assert row["requirement_id"] == "itemized_deduction_amount"
    table, scope = row["target_name"].split(".")[2:4]
    others = [each for each in result["exact"]["rows"] if each["requirement_id"] == row["requirement_id"]]
    quoted(
        f"{spelled(len(rows)).capitalize()} row has no score. The itemized-deduction requirement also covers the total "
        f"from SOI Table {table.removeprefix('table_').replace('_', '.')} ({scope.replace('_', ' ')}), and Microcosm's "
        f"scorer cannot reproduce that row. The requirement's {spelled(len(others))} other rows have scores."
    )


def test_singleton_filing_status_cell():
    """The README counts the filing-status cells that hold one tax unit, and
    so expose that unit's weight. Only the count reaches a message."""
    table = scored("drift.json")["filing_status"]
    single = sum(cell["tax_units"] == 1 for side in table.values() for row in side.values() for cell in row.values())
    quoted(
        f"{spelled(single).capitalize()} cell of the filing-status table in `results/critical-targets/drift.json` counts "
        "a single tax unit, so its weighted total equals that unit's weight"
    )


def closest(rows: list[dict], side: str) -> dict:
    return min(rows, key=lambda row: row["tolerance"] - abs(row[f"{side}_error"]))


def test_rows_closest_to_their_tolerance():
    result = scored("critical_targets.json")
    rows = result["exact"]["rows"]
    tested, baseline = closest(rows, "tested"), closest(rows, "baseline")
    assert f"target:{tested['label']}" == result["exact"]["tally"]["smallest_tested_margin"]["metric_id"]
    assert tested["label"].endswith("historic_table_2.us.all.income_tax_liability_amount@2024")
    assert baseline["requirement_id"] == "social_security_benefits"
    margin = tested["tolerance"] - abs(tested["tested_error"])
    assert math.isclose(margin, result["exact"]["tally"]["smallest_tested_margin"]["margin"], rel_tol=1e-12)
    quoted(
        f"Under {HEAD}, federal income tax liability against SOI Historic Table 2 comes closest to its tolerance: "
        f"{pct(tested['tested_error'])} against ±{tested['tolerance'] * 100:.0f}%, {margin * 100:.1f} points inside it. "
        f"{PINNED} puts that row's error at {pct(tested['baseline_error'])} and comes closest to tolerance on Social "
        f"Security benefits, at {pct(baseline['baseline_error'])} against ±{baseline['tolerance'] * 100:.0f}%."
    )


def test_table_1_4_movement():
    table = scored("critical_targets.json")["table_1_4"]
    moved = [row for row in table["rows"] if not math.isclose(row["baseline"], row["tested"], rel_tol=1e-9)]
    assert len(moved) == table["tally"]["rows"] - table["tally"]["same_under_both"] == 1
    (row,) = moved
    assert row["label"].endswith("taxable_social_security_amount@2024")
    quoted(
        f"{table['tally']['same_under_both']} of the {table['tally']['rows']} SOI Table 1.4 rows have the same estimate "
        "under both releases, to nine significant figures",
        f"Only taxable Social Security moves, from {pct(row['baseline_error'])} to {pct(row['tested_error'])}.",
    )


def test_programme_totals():
    headline = {row["metric_id"]: row for row in scored("critical_targets.json")["headline"]}
    panel_ids = set(panel(2024))
    shared = sorted(set(headline) & panel_ids)
    (alone,) = set(headline) - panel_ids
    part_b = headline[alone]
    assert alone == "medicare_part_b_irmaa_total" and part_b["baseline"] == 0 < part_b["tested"]
    # The widest gap between a scorer total and the panel's, as a power of ten
    # it stays below.
    worst = max(relative(headline[metric_id][side], panel(2024)[metric_id][side]) for metric_id in shared for side in ("baseline", "tested"))
    assert 0 < worst
    places = math.floor(-math.log10(worst))
    quoted(
        f"{len(shared)} of the scorer's {len(headline)} programme and income totals also appear as rows of this "
        f"repository's {scored('critical_targets.json')['period']} panel. Each equals the panel's to within one part in "
        f"10{str(places).translate(SUPERSCRIPT)} under both releases",
        f"and a test checks all {len(shared)}",
        f"The scorer puts it at $0 under {PINNED} and {bn(part_b['tested'])} under {HEAD}",
    )
    part_d = panel(2024)["medicare_part_d_irmaa_total"]
    assert part_d["baseline"] == 0 < part_d["tested"]
    quoted(
        f"so {PINNED} puts both at zero in 2024, for the reason above. The panel has no Part B row; Microcosm's "
        "scorer measures the Part B surcharge (below)."
    )


def test_newly_read_column_and_roles():
    result = scored("critical_targets.json")
    assert result["newly_read_columns"] == ["tax_unit_role_input"]
    roles = result["tax_unit_roles"]
    assert roles["tested"]["persons_differing"] == 0 == roles["tested"]["weighted_persons_differing"]
    agi = {row["metric_id"]: row for row in result["headline"]}["adjusted_gross_income_total"]
    assert agi["newly_read_inputs_effect"] < 0 < agi["difference"]
    quoted(
        f"{HEAD} reads one stored column that {PINNED} does not define, `tax_unit_role_input`",
        f"Under {PINNED}, the tax-unit roles the engine assigns differ from the stored ones for "
        f"{roles['baseline']['persons_differing']:,} people "
        f"({roles['baseline']['weighted_persons_differing'] / 1e6:.1f} million weighted); under {HEAD}, for none",
        f"lowers adjusted gross income under {HEAD} by {bn(agi['newly_read_inputs_effect'], 1)}: "
        f"adjusted gross income rises {bn(agi['difference'], 1)} between the releases with it and "
        f"{bn(agi['difference'] - agi['newly_read_inputs_effect'], 1)} without it",
    )
    ctc = {row["metric_id"]: row for row in result["headline"]}["ctc_total"]
    assert 0 < ctc["newly_read_inputs_effect"] < ctc["difference"]
    quoted(
        f"Reading it also accounts for {bn(ctc['newly_read_inputs_effect'])} of the {bn(ctc['difference'])} "
        "rise in the Child Tax Credit"
    )
    rows = [row for part in ("exact", "table_1_4") for row in result[part]["rows"]]
    without = {row["metric_id"]: row["without_newly_read_inputs"] for row in scored("drift.json")["rows"]}
    within = [abs(without[row["metric_id"]] / row["target"] - 1) <= row["tolerance"] for row in rows]
    assert all(within)
    quoted(f"With it withheld, {HEAD} still keeps all {len(within)} scored rows within tolerance.")
    quoted(
        "- The panel measures how far each total moved between the releases, not why. The README names causes of "
        f"movements in five places, all above. Scoring {HEAD} without the stored column it newly reads, "
        "`tax_unit_role_input`, measures that column's effect on every scored total. The releases' source shows why "
        f"{PINNED} puts both Medicare surcharges at zero in 2024, and why Medicaid spending rose. It shows which "
        "Medicare definitions and rules changed, though the panel "
        "cannot split the Medicare rise among them. And it shows which Medicaid eligibility rules changed between "
        f"{EARLIER_HEAD} and {HEAD}, though the panel cannot split the fall in enrollment among them. The README "
        "attributes no other movement to a cause."
    )


def test_refused_columns():
    verdict = scored("critical_targets.json")["stored_input_verdict"]
    assert not verdict["baseline"]["passed"] and not verdict["tested"]["passed"]
    both = sorted(set(verdict["baseline"]["refused"]) & set(verdict["tested"]["refused"]))
    only_tested = sorted(set(verdict["tested"]["refused"]) - set(verdict["baseline"]["refused"]))
    assert set(verdict["baseline"]["refused"]) <= set(verdict["tested"]["refused"])
    assert both == ["medicare_part_b_premiums", "would_claim_wic"]
    assert only_tested == ["first_home_mortgage_interest", "second_home_mortgage_interest"]
    quoted(f"`would_claim_wic` and `medicare_part_b_premiums` under both, and under {HEAD} also the two mortgage-interest columns")


def test_scope_of_the_critical_rows():
    result = scored("critical_targets.json")
    names = [row["label"] for part in ("exact", "table_1_4") for row in result[part]["rows"]]
    names += [row["target_name"] for row in result["unscored_critical_rows"]]
    assert all(name.endswith("@2024") and name.split(".")[0] in ("irs_soi", "ssa_supplement") for name in names)
    years = {name: name.split(".")[1] for name in names}
    current = sorted(name for name, year in years.items() if year in ("ty2024", "cy2024"))
    assert len(current) == 3
    assert sum(name.startswith("irs_soi.ty2024.filing_season_") and "earned_income_credit" in name for name in current) == 2
    assert sum(name.startswith("ssa_supplement.cy2024.") and "social_security_benefits" in name for name in current) == 1
    assert {year for name, year in years.items() if name not in current} == {"ty2022", "ty2023"}
    quoted(
        "Every critical row targets a 2024 national total, and IRS Statistics of Income (SOI) or the Social Security "
        "Administration supplies each target. Only three targets come from 2024 data: Social Security benefits, from "
        "the Social Security Administration's figures for calendar year 2024, and the two EITC targets, from SOI's "
        "filing-season statistics for tax year 2024. The other SOI targets come from tax-year 2022 and 2023 publications."
    )
    moves = sorted(
        (row for row in panel(2024).values() if row["relative_difference"] is not None),
        key=lambda row: -abs(row["relative_difference"]),
    )
    top = [row["id"] for row in moves[:6]]
    assert top == ["medicare_cost_total", "people_in_spm_poverty", "medicaid_total", "state_income_tax_total", "snap_total", "ssi_total"]
    part_d = panel(2024)["medicare_part_d_irmaa_total"]
    assert part_d["baseline"] == 0 and part_d["relative_difference"] is None
    quoted(
        "None covers Medicare, poverty, Medicaid spending, state income tax or SNAP (the five panel rows with a ratio "
        f"that moved most in 2024), SSI, Medicare's Part D surcharge (which went from $0 to {bn(part_d['tested'])} and "
        "so has no ratio), or WIC. Passing these rows therefore leaves those movements untested against outside figures."
    )


# The releases every earlier scoring run scored (EARLIER_RELEASES in
# tests/test_scoring.py), from the note of the last of them: the pinned
# release as baseline, and the head release the previous measurement held as
# tested.
SCORED_EARLIER = dict(zip(("baseline", "tested"), EARLIER_SCORE_RELEASES))
COUNT = ("one", "two", "three", "four", "five", "six")


def relative(a: float, b: float) -> float:
    return 0.0 if a == b else abs(a - b) / max(abs(a), abs(b))


def within(estimate: float, target: float, tolerance: float) -> bool:
    """Microcosm's verdict: an estimate is within tolerance when its error
    relative to the target, ``(estimate - target) / abs(target)``, does not
    exceed the tolerance in size (``combine_drift`` in microcosm's
    ``compatibility_recertification.py`` at 85d513bb, lines 2207-2210, with
    ``_relative`` at 2064-2067). ``tests/test_scoring.py`` checks the
    committed verdicts by the same rule."""
    return abs((estimate - target) / abs(target)) <= tolerance


def test_earlier_scoring_runs():
    """The README compares the earlier runs with this one only for the side
    that scored the same release, and the earlier runs with one another on
    the release they all scored as tested."""
    assert SCORED_EARLIER["tested"] == EARLIER_HEAD
    result = scored("critical_targets.json")
    same = [side for side in SCORED_EARLIER if result[side]["versions"]["policyengine-us"] == SCORED_EARLIER[side]]
    assert same == ["baseline"], "the README compares the earlier runs with this one on the baseline only"
    now = {row["metric_id"]: row for row in scored("drift.json")["rows"]}
    runs = sorted(
        (
            json.loads(path.read_text())
            for path in (SCORED / "earlier").glob("run-*-rows.json")
            if path.name not in REPEAT_SCORES
        ),
        key=lambda run: run["workflow_run"],
    )
    last = {row["metric_id"]: row for row in json.loads((SCORED / "earlier" / EARLIER_SCORES).read_text())["rows"]}
    assert runs[-1]["workflow_run"] == json.loads((SCORED / "earlier" / EARLIER_SCORES).read_text())["workflow_run"]
    worst = {"baseline": 0.0, "tested": 0.0}
    # Each run's verdicts for the tested release, with and without the column,
    # recomputed from its estimates, targets and tolerances.
    verdicts = {"tested": [], "without_newly_read_inputs": []}
    for run in runs:
        assert {row["metric_id"] for row in run["rows"]} == set(last) == set(now)
        recomputed = {key: {} for key in verdicts}
        for row in run["rows"]:
            worst["baseline"] = max(worst["baseline"], relative(now[row["metric_id"]]["baseline"], row["baseline"]))
            for key in ("tested", "without_newly_read_inputs"):
                worst["tested"] = max(worst["tested"], relative(last[row["metric_id"]][key], row[key]))
            if row["within_tolerance"] is not None:
                assert now[row["metric_id"]]["within_tolerance"]["baseline"] == row["within_tolerance"]["baseline"]
                assert last[row["metric_id"]]["within_tolerance"] == row["within_tolerance"]
                for key in verdicts:
                    recomputed[key][row["metric_id"]] = within(row[key], row["target"], row["tolerance"])
                # The stored verdicts are the scorer's, by the same rule.
                assert row["within_tolerance"]["tested"] is recomputed["tested"][row["metric_id"]], row["metric_id"]
                assert row["within_tolerance"]["baseline"] is within(row["baseline"], row["target"], row["tolerance"])
        for key in verdicts:
            verdicts[key].append(recomputed[key])
    assert 0 < worst["baseline"] < 1e-15 and 0 < worst["tested"] < 1e-15
    # The runs gave one another the same verdicts, with and without the
    # column, as the README says; each judged every row with a tolerance.
    judged = sum(1 for row in last.values() if row["within_tolerance"] is not None)
    for key, each in verdicts.items():
        assert all(len(run) == judged for run in each), key
        assert all(run == each[0] for run in each), key
    dates = sorted(run["date"][:10] for run in runs)
    # The runs whose installs were not constrained came first, and the
    # repository keeps their freezes.
    free = [run for run in runs if "installs were not constrained" in run["note"]]
    assert free == runs[: len(free)] and len(free) == 2
    freezes = [
        {
            side: dict(line.split("==") for line in (SCORED / "earlier" / f"run-{run['workflow_run']}-freeze-{side}.txt").read_text().splitlines() if "==" in line)
            for side in ("pinned", "head", "head-without-newly-read")
        }
        for run in free
    ]
    changed = {side: {name for name in freezes[0][side] if freezes[0][side][name] != freezes[1][side].get(name)} for side in freezes[0]}
    assert len({frozenset(names) for names in changed.values()}) == 1
    assert all(set(freezes[0][side]) == set(freezes[1][side]) for side in freezes[0])
    quoted(
        f"{COUNT[len(runs) - 1].capitalize()} earlier scoring runs, from {dates[0]} to {dates[-1]}, scored "
        f"{SCORED_EARLIER['baseline']} against {SCORED_EARLIER['tested']}, each with an earlier version of this "
        "repository's scoring code.",
        f"The first {COUNT[len(free) - 1]} installed packages without `envs/score.constraints.txt`, and "
        f"{COUNT[len(changed['pinned']) - 1]} package versions differ between those two installs; "
        f"`results/critical-targets/earlier/` keeps their freezes. The other {COUNT[len(runs) - len(free) - 1]} "
        "installed under that file.",
        f"For {PINNED} they gave the same verdict for every row as this run, and every estimate agrees with this "
        f"run's to within {math.ceil(worst['baseline'] * 1e16)} parts in 10¹⁶; a test checks them to 1 part in 10¹⁵.",
        f"For {EARLIER_HEAD}, with and without `tax_unit_role_input`, the {COUNT[len(runs) - 1]} runs gave one another "
        f"the same verdicts and agree to within {math.ceil(worst['tested'] * 1e16)} parts in 10¹⁶.",
        f"The next subsection compares the last {EARLIER_HEAD} run's scores with this run's {HEAD} scores.",
    )


def test_repeat_scorings_of_this_head():
    """The earlier Score runs that tested this head release, each under the
    scoring code before a later commit changed it, against this run: every
    estimate, with and without the newly read column, and every verdict."""
    now = {row["metric_id"]: row for row in scored("drift.json")["rows"]}
    repeats = [json.loads((SCORED / "earlier" / name).read_text()) for name in REPEAT_SCORES]
    worst = 0.0
    links, commits = [], []
    for repeat in repeats:
        assert f"which scored policyengine-us {PINNED} against {HEAD}." in repeat["note"]
        assert repeat["workflow_run"] != scored("provenance.json")["workflow_run"]
        assert {row["metric_id"] for row in repeat["rows"]} == set(now)
        judged = 0
        for row in repeat["rows"]:
            current = now[row["metric_id"]]
            for key in ("baseline", "tested", "without_newly_read_inputs"):
                worst = max(worst, relative(current[key], row[key]))
            for key in ("requirement_id", "target", "tolerance"):
                assert current.get(key) == row[key], (row["metric_id"], key)
            if row["within_tolerance"] is None:
                assert current.get("within_tolerance") is None, row["metric_id"]
                continue
            judged += 1
            assert current["within_tolerance"] == row["within_tolerance"], row["metric_id"]
            # The counterfactual has no stored verdict; recompute it from both runs.
            assert within(current["without_newly_read_inputs"], row["target"], row["tolerance"]) is within(
                row["without_newly_read_inputs"], row["target"], row["tolerance"]
            ), row["metric_id"]
        assert judged > 0
        # The last commit that held the run's scores, the commit that changed
        # the scoring code.
        (commit,) = re.search(r"provenance\.json at commit (\w+)\)", repeat["note"]).groups()
        links.append(f"[{repeat['workflow_run']}]({repeat['url']}) on {repeat['date'][:10]}")
        commits.append(commit)
    assert worst < 1e-15
    agreement = (
        "every estimate equals this run's"
        if worst == 0
        else f"every estimate agrees with this run's to within {math.ceil(worst * 1e16)} parts in 10¹⁶"
    )
    # REPEAT_SCORES lists every kept scoring run of this head release.
    runs = sorted((SCORED / "earlier").glob("run-*-rows.json"))
    named = [path.name for path in runs if f"against {HEAD}." in json.loads(path.read_text())["note"]]
    assert sorted(named) == sorted(REPEAT_SCORES)
    # Every earlier scoring run scored the pinned release, and agreed with this
    # run on it (test_earlier_scoring_runs and the check above).
    quoted(
        f"{spelled(len(repeats)).capitalize()} more, {' and '.join(links)}, scored {PINNED} against {HEAD} under "
        f"earlier scoring code (before commits {' and '.join(commits)}).",
        f"For both releases, and for {HEAD} without `tax_unit_role_input`, each gave the same verdict for every row "
        f"as this run, and {agreement}.",
        f"the earlier scoring runs in `results/critical-targets/earlier/` agree with this one for each release both "
        f"scored: {PINNED} in all {spelled(len(runs))}, and {HEAD} in runs "
        f"{' and '.join(str(repeat['workflow_run']) for repeat in repeats)}.",
    )


def test_scores_since_the_previous_head():
    """The previous run's scores of its head release, against this run's."""
    assert EARLIER_HEAD != HEAD
    result = scored("critical_targets.json")
    before = {row["metric_id"]: row for row in json.loads((SCORED / "earlier" / EARLIER_SCORES).read_text())["rows"]}
    rows = [row for part in ("exact", "table_1_4") for row in result[part]["rows"]]
    assert all(row["tested_within"] for row in rows)
    assert all(before[row["metric_id"]]["within_tolerance"]["tested"] for row in rows)
    worst = max(abs(row["tested"] / before[row["metric_id"]]["tested"] - 1) for row in rows)
    quoted(
        f"In the scores, {HEAD} keeps every scored row within tolerance, as {EARLIER_HEAD} did. Its estimates for the "
        f"{len(rows)} scored rows differ from {EARLIER_HEAD}'s by at most {math.ceil(worst * 1e4) / 100:.2f}%."
    )
