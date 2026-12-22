"""The two bundle scripts on a made-up model of 100 households. No real data."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml
from hypothesis import given
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import compare_bundle as cb  # noqa: E402
import measure_bundle as mb  # noqa: E402

# The first 50 records stand for half a million units each, the rest for three
# times as many. Together they stand for 100 million.
WEIGHTS = np.repeat([0.5e6, 1.5e6], 50)


class Weighted:
    """The part of MicroSeries the script uses."""

    def __init__(self, values):
        self.values = np.asarray(values, dtype=float)
        self.weights = WEIGHTS

    def __array__(self, dtype=None, copy=None):
        return self.values

    def __gt__(self, other):
        return Weighted(self.values > other)

    def __ne__(self, other):
        return Weighted(self.values != other)

    def sum(self, *, skipna):
        assert skipna is False
        return (self.values * self.weights).sum()

    def mean(self, *, skipna):
        return self.sum(skipna=skipna) / self.weights.sum()


def variable(adds=None, subtracts=None, value_type=float, default_value=0):
    return SimpleNamespace(
        adds=adds, subtracts=subtracts, value_type=value_type, default_value=default_value,
        is_input_variable=lambda: adds is None and subtracts is None,
    )


def release(amounts, *, taxes=("employee_payroll_tax",), defaults=()):
    """A simulation whose net income adds wages and two benefits, less ``taxes``.

    ``amounts`` maps a variable to what each household has in 2026, to one
    array, or to an error to raise. The model has no amounts for another year,
    only poverty: records 0 to 39 in 2026 and 0 to 49 in 2024.
    """
    amounts = {"wages": 50_000, "snap": 1_000, "wic": 500, "employee_payroll_tax": 4_000, **amounts}
    sources = ["wages", "no_such_variable"]
    variables = {
        **{name: variable() for name in [*amounts, "person_in_poverty"]},
        "household_net_income": variable(
            ["household_market_income", "household_benefits"], ["household_tax_before_refundable_credits"]
        ),
        "household_market_income": variable("gov.household.market_income_sources"),
        "household_benefits": variable(),
        "household_tax_before_refundable_credits": variable(list(taxes)),
        **{name: variable(value_type=bool, default_value=True) for name in defaults},
    }
    household = SimpleNamespace(market_income_sources=sources, household_benefits=["snap", "wic"])

    def calculate(name, period):
        if name == "person_in_poverty" and (period == 2024 or name not in amounts):
            return Weighted(np.arange(100) < {2024: 50, 2026: 40}[period])
        assert period == 2026
        if name == "household_net_income" and name not in amounts:
            return Weighted(sum(
                sign * calculate(part, period).values
                for part, sign in [("wages", 1), ("snap", 1), ("wic", 1), *((tax, -1) for tax in taxes)]
            ))
        if isinstance(amounts[name], Exception):
            raise amounts[name]
        return Weighted(np.broadcast_to(amounts[name], 100))

    def parameters(at):
        assert at == "2026-01-01"
        return SimpleNamespace(gov=SimpleNamespace(household=household))

    system = SimpleNamespace(variables=variables, parameters=parameters)
    return SimpleNamespace(tax_benefit_system=system, calculate=calculate)


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Measure two made-up releases as the workflow does, and compare them."""
    for key in mb.run_identity({}):
        monkeypatch.setenv(key.upper(), "7")
    monkeypatch.setenv("GITHUB_REPOSITORY", "PolicyEngine/us-model-version-drift")
    data = tmp_path / "data.h5"
    data.write_bytes(b"synthetic")
    monkeypatch.setattr(mb.measure, "stored_columns", lambda path: {"person": ["stored_draw"]})
    monkeypatch.setattr(
        mb.measure, "package_versions", lambda: {"policyengine-us": "2.0.0", "policyengine-core": "3.0.0"}
    )

    def bundle(**changes):
        sha256 = hashlib.sha256(b"synthetic").hexdigest()
        return {
            "runtime_dataset_source": str(data), "runtime_dataset_uri": "hf://data", "runtime_dataset_revision": "r1",
            "certified_data_build_id": "build-1", "certified_data_artifact_sha256": sha256,
            "runtime_dataset_sha256": sha256, "legacy_input_renames": {"old_draw": "renamed_draw"}, **changes,
        }

    def go(before, after, **changes):
        root = tmp_path / "out"
        for side, version, sim in (("before", "1.0.0", before), ("after", "1.0.1", after)):
            monkeypatch.setattr(mb.metadata, "version", lambda name, version=version: version)
            sim.policyengine_bundle = bundle(**changes)
            (root / side).mkdir(parents=True)
            (root / side / "freeze.txt").write_text(f"policyengine=={version}\n")
            for period in mb.ROWS:
                mb.measure.write(root / side / f"{period}.json", mb.measure_period(sim, version, period))
        return cb.compare(root)

    go.root = tmp_path / "out"
    return go


def rows(result):
    return {(row["label"], row["period"]): row for row in result["rows"]}


@pytest.mark.parametrize("text", ["6.28.9", "10.0.0"])
def test_exact_version(text):
    assert mb.exact_version(text) == text


@pytest.mark.parametrize("text", [
    "", "6.28", "6.28.9.1", "6.28.9rc1", "06.28.9", ">=6.28.9", "6.28.*", "latest", " 6.28.9", "6.28.9\n",
    "6.28.9; echo", "$(id)", "--help", "6.28.٩", "git+https://example.org/x",
])
def test_anything_but_an_exact_version_is_refused(text):
    with pytest.raises(argparse.ArgumentTypeError):
        mb.exact_version(text)


def test_workflow_passes_versions_through_the_environment():
    workflow = yaml.safe_load((ROOT / ".github/workflows/measure-bundle.yml").read_text())
    jobs = workflow["jobs"]
    scripts = [step for job in jobs.values() for step in job["steps"] if "run" in step]
    assert scripts and not any("${{" in step["run"] for step in scripts)
    assert jobs["measure"]["env"]["VERSION"] == "${{ inputs[matrix.side] }}"
    assert jobs["measure"]["strategy"]["matrix"]["side"] == ["before", "after"]
    install = next(step["run"] for step in scripts if "uv pip install" in step["run"])
    assert install.index('measure_bundle.py "$VERSION")') < install.index('uv pip install --python .venv/bin/python "$req')
    # A failed side stops the run before the comparison.
    assert jobs["compare"]["needs"] == "measure" and "if" not in jobs["compare"]
    assert not any("continue-on-error" in part for part in (*jobs.values(), *scripts))
    # GitHub's default shell lets a failed command pass through a pipe.
    assert all(step.get("shell") == "bash" for step in scripts if "| tee" in step["run"])


def test_a_row_one_release_lacks_does_not_fail_the_run(run):
    result = run(release({}), release({"part_d_lis": 10}))
    row = rows(result)["Part D Extra Help", 2026]
    assert (row["before"], row["before_note"], row["after"], row["change"]) == (None, mb.ABSENT, 1e9, None)
    assert "| Part D Extra Help, 2026 | not in this release | $1.00bn |  |  | – to 100 |" in cb.markdown(result)


def test_an_error_fails_the_run_only_where_both_releases_define_the_row(run):
    broken = ValueError("a stored value")
    result = run(release({}), release({"part_d_lis": broken}))
    note = rows(result)["Part D Extra Help", 2026]["after_note"]
    assert note.startswith("error: ValueError at test_bundle.py:") and "stored" not in note


@pytest.mark.parametrize("broken", [KeyError("a stored value"), float("nan")])
def test_an_error_both_releases_could_hit_fails_the_run(run, broken):
    with pytest.raises(ValueError, match="SNAP: measured before, error: ") as error:
        run(release({}), release({"snap": broken, "household_net_income": 0}))
    assert "stored" not in str(error.value)


def test_net_income_parts_reconcile(run):
    after = release(
        {"snap": 900, "dependent_income_tax": 700}, taxes=("employee_payroll_tax", "dependent_income_tax")
    )
    result = run(release({}), after)
    terms = {term["variable"]: term for term in result["net_income"]["terms"]}
    assert list(terms)[:2] == ["dependent_income_tax", "snap"]
    assert set(terms) == {"wages", "snap", "wic", "employee_payroll_tax", "dependent_income_tax"}
    tax = terms["dependent_income_tax"]
    assert (tax["before"], tax["before_note"], tax["after"]) == (0, cb.NOT_A_TERM, -70e9)
    total = rows(result)["Household net income", 2026]
    assert total["change"] == -80e9 == sum(term["change"] for term in terms.values())
    assert result["net_income"]["period"] == 2026
    assert result["net_income"]["remainder"]["change"] == 0


values = st.floats(-1e13, 1e13)
parts = st.dictionaries(
    st.sampled_from("abcdef"),
    st.one_of(values.map(lambda v: {"value": v, "note": None}), st.just({"value": None, "note": f"{mb.ERROR}KeyError"})).flatmap(
        lambda cell: st.sampled_from([-1, 1]).map(lambda times: {"times": times, **cell})
    ),
)


@given(parts, parts, values, values)
def test_terms_and_remainder_always_add_up(before, after, old, new):
    split = cb.break_down(before, after, {"before": old, "after": new})
    for side, total in (("before", old), ("after", new)):
        shown = [term[side] for term in split["terms"] if term["change"] is not None]
        assert sum(shown) + split["remainder"][side] == pytest.approx(total, abs=1)


def test_each_record_counts_by_its_weight():
    sim = release({"snap": np.where(np.arange(100) < 30, 1_000, 0), "person_in_poverty": np.arange(100) < 30})
    assert mb.measured(sim, "snap", "usd", 2026)["value"] == 15e9
    assert mb.measured(sim, "snap", "count", 2026)["value"] == 15e6
    assert mb.measured(sim, "person_in_poverty", "rate", 2026)["value"] == 0.15


def test_a_count_and_its_records_leave_out_negative_amounts():
    sim = release({"snap": np.repeat([-5, 0, 5], [40, 20, 40])})
    count, total = (mb.measured(sim, "snap", kind, 2026) for kind in ("count", "usd"))
    assert (count["value"], count["records"]) == (60e6, 40)
    assert (total["value"], total["records"]) == (200e6, 80)


@pytest.mark.parametrize("kind", ["usd", "count", "rate"])
@pytest.mark.parametrize("hole", [float("nan"), float("inf")])
def test_one_missing_or_infinite_value_is_an_error(kind, hole):
    sim = release({"snap": np.where(np.arange(100) == 7, hole, 0.5)})
    assert mb.measured(sim, "snap", kind, 2026) == {"value": None, "note": "error: not a finite number"}


@pytest.mark.parametrize("kind", ["usd", "count"])
def test_one_missing_weight_is_an_error(kind, monkeypatch):
    monkeypatch.setitem(globals(), "WEIGHTS", np.where(np.arange(100) == 7, float("nan"), 1e6))
    assert mb.measured(release({"snap": 0.5}), "snap", kind, 2026) == {"value": None, "note": "error: not a finite number"}


def test_a_result_without_weights_is_an_error():
    sim = SimpleNamespace(
        tax_benefit_system=SimpleNamespace(variables={"snap": None}), calculate=lambda name, period: np.ones(100)
    )
    for kind in ("usd", "count", "rate"):
        assert mb.measured(sim, "snap", kind, 2026)["note"].startswith("error: AttributeError")


@pytest.mark.parametrize("value", [-0.5, 1.5])
def test_a_rate_outside_0_to_1_is_an_error(value):
    assert mb.measured(release({"snap": value}), "snap", "rate", 2026)["note"] == "error: a rate outside 0 to 1"


def test_a_figure_needs_30_records():
    few, enough = (mb.measured(release({"wic": (np.arange(100) < n) * 1}), "wic", "usd", 2026) for n in (29, 30))
    assert (few["value"], few["note"]) == (None, mb.SMALL)
    assert (enough["value"], enough["records"]) == (15e6, 30)


@pytest.mark.parametrize("small_side", ["before", "after"])
def test_a_small_term_withholds_the_whole_breakdown(run, small_side):
    small = release({"wic": (np.arange(100) < 29) * 500})
    result = run(*((small, release({})) if small_side == "before" else (release({}), small)))
    assert rows(result)["WIC", 2026][f"{small_side}_note"] == mb.SMALL
    assert rows(result)["WIC, people", 2026][f"{small_side}_note"] == mb.SMALL
    assert result["net_income"]["remainder"] is None
    assert len(result["net_income"]["terms"]) == 4
    for term in result["net_income"]["terms"]:
        assert {term[key] for key in ("before", "after", "change", "before_records", "after_records")} == {None}
    # The file the small side publishes gives nothing away either.
    parts = json.loads((run.root / small_side / "2026.json").read_text())["net_income_parts"]
    assert {part["value"] for part in parts.values()} == {None}
    report = cb.markdown(result)
    assert "| Not shown: `wic` rests on under 30 records, and the other terms would reveal it | | | | | |" in report
    assert "Remainder" not in report


@pytest.mark.parametrize("wrong", ["certified_data_artifact_sha256", "runtime_dataset_sha256"])
def test_a_file_either_hash_does_not_name_is_refused(run, wrong):
    with pytest.raises(mb.Refusal, match="which its certificate does not name"):
        run(release({}), release({}), **{wrong: "0" * 64})


def test_a_term_that_fails_in_both_releases_fails_the_run(run):
    broken = {"employee_payroll_tax": 4_000, "local_tax": KeyError("a stored value"), "household_net_income": 0}
    taxes = ("employee_payroll_tax", "local_tax")
    with pytest.raises(ValueError, match="local_tax: error: KeyError.* before, error: KeyError"):
        run(release(broken, taxes=taxes), release(broken, taxes=taxes))


def test_a_term_that_fails_in_the_only_release_with_it_is_named(run):
    after = release(
        {"local_tax": KeyError("a stored value"), "household_net_income": 0}, taxes=("employee_payroll_tax", "local_tax")
    )
    assert "| Remainder, with terms that raised an error: `local_tax` |" in cb.markdown(run(release({}), after))


def test_a_term_listed_twice_counts_twice(run):
    result = run(release({}), release({}, taxes=("employee_payroll_tax",) * 2))
    tax = next(term for term in result["net_income"]["terms"] if term["variable"] == "employee_payroll_tax")
    assert (tax["before"], tax["after"], result["net_income"]["remainder"]["change"]) == (-400e9, -800e9, 0)


def test_the_child_tax_credit_row_shows_what_families_get(run):
    credit = {"ctc": 900, "ctc_value": 700}
    row = rows(run(release(credit), release(credit)))["Child Tax Credit", 2026]
    assert row["after"] == 70e9


def test_a_term_that_moves_exactly_50m_gets_its_own_line():
    before = {name: {"times": 1, "value": 0.0, "note": None} for name in ("wic", "snap")}
    after = {"wic": {**before["wic"], "value": 50e6}, "snap": {**before["snap"], "value": 49_999_999.0}}
    lines = cb.net_income_rows(cb.break_down(before, after, {"before": 0.0, "after": 99_999_999.0}))
    assert [line.split(" | ")[0] for line in lines] == [
        "| `wic`", "| 1 other terms, each moving less than $50m", "| Remainder",
    ]


@pytest.mark.parametrize("old,new,kind,cells", [
    (0.1226, 0.122555, "rate", "12.26% | 12.26% | −0.0045 pp | −0.04% | 0 to 0"),
    (0.1, 0.1 + 1e-16, "rate", "10.00% | 10.00% | none |  | 0 to 0"),
    (0.0, 0.5, "usd", "$0 | $0 | none |  | 0 to 0"),
    (0.0, 999_999_600.0, "usd", "$0 | $1.00bn | +$1.00bn |  | 0 to 0"),
    (0.0, 999_999.6, "count", "0 | 1.00m | +1.00m |  | 0 to 0"),
    (0.3, 1e9, "usd", "$0 | $1.00bn | +$1.00bn |  | 0 to 0"),
    (0.0, 5e-7, "rate", "0.00% | 0.00% | none |  | 0 to 0"),
])
def test_how_a_figure_is_shown(old, new, kind, cells):
    sides = [{"value": value, "note": None, "records": 0} for value in (old, new)]
    assert cb.table_row("x", cb.line(*sides), kind) == f"| x | {cells} |"


def test_another_installed_version_is_refused(run, monkeypatch):
    monkeypatch.setattr(mb.metadata, "version", lambda name: "1.0.1")
    sim = release({})
    sim.policyengine_bundle = {}
    with pytest.raises(mb.Refusal, match="1.0.1 is installed, not 1.0.0"):
        mb.measure_period(sim, "1.0.0", 2024)


def test_results_from_two_runs_are_refused(run):
    run(release({}), release({}))
    path = run.root / "after" / "2026.json"
    path.write_text(path.read_text().replace('"github_run_id": "7"', '"github_run_id": "8"'))
    with pytest.raises(ValueError, match="different environments"):
        cb.compare(run.root)
    path = run.root / "after" / "2024.json"
    path.write_text(path.read_text().replace('"github_run_id": "7"', '"github_run_id": "8"'))
    with pytest.raises(ValueError, match="comes from run 8, not 7"):
        cb.compare(run.root)


def test_only_yes_no_inputs_that_default_to_true_are_listed():
    names = {
        "on": variable(value_type=bool, default_value=True),
        "stored": variable(value_type=bool, default_value=True),
        "off": variable(value_type=bool, default_value=False),
        "number": variable(default_value=1),
        "computed": variable(adds=["on"], value_type=bool, default_value=True),
    }
    assert mb.inputs_left_on(names, {"stored"}) == ["on"]


def test_other_packages_that_differ_are_named():
    versions = {"policyengine": "", "policyengine-us": "", "policyengine-core": ""}
    before = {"packages": versions, "freeze": ["policyengine==1", "numpy==2.0", "same==1", "gone==1"]}
    after = {"packages": versions, "freeze": ["policyengine==2", "numpy==2.1", "same==1", "new==1"]}
    assert cb.other_packages(before, after) == ["`gone` (1 to absent)", "`new` (absent to 1)", "`numpy` (2.0 to 2.1)"]


def test_inputs_left_on(run):
    result = run(
        release({}, defaults=("takes_up_a", "stored_draw")),
        release({}, defaults=("takes_up_a", "takes_up_b", "stored_draw", "renamed_draw")),
    )
    assert result["inputs_left_on"] == [
        {"variable": "takes_up_a", "new": False}, {"variable": "takes_up_b", "new": True},
    ]
    report = cb.markdown(result)
    assert "\n2 yes/no inputs in 1.0.1 default to true and are missing from its data file." in report
    assert report.endswith("\n- New since 1.0.0: `takes_up_b`.\n- Already so in 1.0.0: `takes_up_a`.\n")


def test_the_report(run, monkeypatch, capsys):
    after = release(
        {"snap": 900, "wic": 500.0002, "dependent_income_tax": 700, "person_in_poverty": np.arange(100) < 41},
        taxes=("employee_payroll_tax", "dependent_income_tax"),
    )
    run(release({}), after)
    monkeypatch.setattr(sys, "argv", ["compare_bundle.py", str(run.root)])
    capsys.readouterr()
    cb.main()
    report = (run.root / "comparison.md").read_text()
    assert report == capsys.readouterr().out
    sha = hashlib.sha256(b"synthetic").hexdigest()
    link = "[workflow run 7](https://github.com/PolicyEngine/us-model-version-drift/actions/runs/7)"
    assert re.search(rf"^Computed 20\S+Z by {re.escape(link)}\.$", report, re.M)
    assert (
        "- policyengine 1.0.1: policyengine-us 2.0.0, policyengine-core 3.0.0, data build `build-1` at revision "
        f"`r1` (sha256 `{sha}`).\n\nBoth read the same data file, so the packages made every move. A new rule can still act on a fault in "
        "the data.\n\nOther packages that differ: none.\n"
    ) in report
    table = [row for row in report.splitlines() if row.startswith("|") and mb.ABSENT not in row]
    assert table == [
        "| | 1.0.0 | 1.0.1 | Change | Change, % | Records |",
        "|---|---:|---:|---:|---:|---:|",
        "| **Net income** | | | | | |",
        "| Household net income, 2026 | $4,750.00bn | $4,670.00bn | −$80.00bn | −1.68% | 100 to 100 |",
        "| **Terms of household net income, 2026**, each as its effect on the total | | | | | |",
        "| less `dependent_income_tax` | not a term in this release | −$70.00bn | −$70.00bn |  | – to 100 |",
        "| `snap` | $100.00bn | $90.00bn | −$10.00bn |  | 100 to 100 |",
        "| 3 other terms, each moving less than $50m | $4,650.00bn | $4,650.00bn | +$20,000 |  |  |",
        "| Remainder | $0 | $0 | none |  |  |",
        "| **Taxes** | | | | | |",
        "| Employee payroll tax, 2026 | $400.00bn | $400.00bn | none |  | 100 to 100 |",
        "| **Tax credits** | | | | | |",
        "| **Programs** | | | | | |",
        "| SNAP, 2026 | $100.00bn | $90.00bn | −$10.00bn | −10.00% | 100 to 100 |",
        "| SNAP, SPM units, 2026 | 100.00m | 100.00m | none |  | 100 to 100 |",
        "| WIC, 2026 | $50.00bn | $50.00bn | +$20,000 | +0.00% | 100 to 100 |",
        "| WIC, people, 2026 | 100.00m | 100.00m | none |  | 100 to 100 |",
        "| **SPM poverty** | | | | | |",
        "| People in SPM poverty, 2026 | 20.00m | 20.50m | +500,000 | +2.50% | 40 to 41 |",
        "| SPM poverty rate, 2026 | 20.00% | 20.50% | +0.5000 pp | +2.50% | 40 to 41 |",
        "| People in SPM poverty, 2024 | 25.00m | 25.00m | none |  | 50 to 50 |",
        "| SPM poverty rate, 2024 | 25.00% | 25.00% | none |  | 50 to 50 |",
    ]
    saved = json.loads((run.root / "comparison.json").read_text())
    assert saved["after"]["freeze"] == ["policyengine==1.0.1"]
    assert "\n- 1.0.0: none.\n- 1.0.1: `dependent_income_tax`.\n" in report
    saved["after"]["dataset"]["sha256"] = "0" * 64
    assert "\nThey read different data files, so a move can come from the data or the packages.\n" in cb.markdown(saved)
