"""Exercise the scoped simulations and the real branch spies on synthetic households."""

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import measure_bundle as mb  # noqa: E402

SALT = "policyengine-compatibility-sample-v1"
SAMPLE_HASH = "ff895be9fa684954f4e4434dbc98b45768d23e772ada0a113eef72da48cc012d"
CHANGE = {"gov.irs.credits.ctc.amount.base[0].amount": {"2026-01-01.2026-12-31": 3200}}


@pytest.fixture
def cohort(monkeypatch, tmp_path):
    path = tmp_path / "sample.h5"
    ids = np.arange(10, 2010)
    state = SimpleNamespace(
        selection=ids.copy(), source_hash=mb.BUNDLES["bundle-api"]["sha256"], events=[]
    )

    def materialize_dataset(country):
        assert country == "us"
        return SimpleNamespace(path=path)

    def sha256_of(file):
        assert file == path
        state.events.append("hash")
        return state.source_hash

    def read_hdf(file, key):
        assert file == path and key == "household"
        state.events.append("read")
        return {"household_id": ids}

    def sample_household_ids(column, size):
        assert column is ids and size == 2000
        state.events.append("sample")
        return state.selection

    def household_ids_sha256(selected):
        np.testing.assert_array_equal(selected, ids)
        return SAMPLE_HASH

    default = SimpleNamespace(can_derive_reform_systems=lambda: True, derive_reform_system=lambda: None)
    microsim = SimpleNamespace(default_tax_benefit_system_instance=default)

    def simulation(name, shift):
        # Each constructor returns rows in a different order. Values below are in ID order.
        order = np.roll(np.arange(2000), shift)
        sim = SimpleNamespace(
            amount=2200 if name == "baseline" else 3200,
            values={"ctc": ids.astype(float)},
            populations={"household": SimpleNamespace(ids=ids[order])},
            policyengine_bundle={"label": "bundle-api"},
            constructions=2, ignore_veto=False, change_scope=False,
        )

        def get_child(parameter):
            assert parameter == mb.CTC

            def at(date):
                assert date == "2026-01-01"
                return sim.amount

            return at

        def calculate(variable, period, *, map_to, use_weights):
            assert period == 2026 and map_to == "household" and use_weights is False
            state.events.append((name, variable))
            return sim.values[variable][order]

        sim.tax_benefit_system = SimpleNamespace(parameters=SimpleNamespace(get_child=get_child))
        sim.calculate = calculate
        return sim

    state.baseline = simulation("baseline", 3)
    state.baseline.values["household_weight"] = np.arange(2, 2002, dtype=float)
    state.derived = simulation("derived", 1)
    state.rebuilt = simulation("rebuilt", -1)
    for sim in (state.derived, state.rebuilt):
        sim.values["income_tax"] = ids.astype(float)
        sim.values["household_net_income"] = ids.astype(float)
    state.derived.values["ctc"][:2] += [10, 20]
    state.rebuilt.values["ctc"][0] += 10
    state.rebuilt.values["income_tax"][1:3] -= 20
    state.rebuilt.values["household_net_income"][3] += 1e-10
    arms = iter((state.derived, state.rebuilt))

    def managed_microsimulation(*, scoping_strategy, reform=None):
        assert scoping_strategy.variable_name == "household_id"
        np.testing.assert_array_equal(scoping_strategy.variable_value, ids)
        if reform is None:
            sim = state.baseline
        else:
            assert ("baseline", "ctc") in state.events and reform == CHANGE
            sim = next(arms)
            for _ in range(sim.constructions):
                if default.can_derive_reform_systems() or sim.ignore_veto:
                    default.derive_reform_system()
        if sim.change_scope:
            # A constructor that changes both the filter and its own reported IDs.
            scoping_strategy.variable_value[0] = 9
            sim.populations["household"].ids[sim.populations["household"].ids == 10] = 9
        return sim

    monkeypatch.setattr(mb.measure, "sha256_of", sha256_of)
    monkeypatch.setattr(mb, "environment", lambda label, bundle: bundle)
    modules = {
        "pandas": SimpleNamespace(read_hdf=read_hdf),
        "policyengine": SimpleNamespace(us=SimpleNamespace(managed_microsimulation=managed_microsimulation)),
        "policyengine_us": SimpleNamespace(Microsimulation=microsim),
        "policyengine.core.scoping_strategy": SimpleNamespace(RowFilterStrategy=SimpleNamespace),
        "policyengine.provenance.dataset_materialization": SimpleNamespace(materialize_dataset=materialize_dataset),
        "policyengine.provenance.compatibility_probe": SimpleNamespace(
            SAMPLE_SALT=SALT, sample_household_ids=sample_household_ids, household_ids_sha256=household_ids_sha256
        ),
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    return state


def test_reform_aligns_ids_and_counts_overlapping_differences(cohort):
    result = mb.check_reform()
    assert cohort.events[:3] == ["hash", "read", "sample"]
    assert result["period"] == 2026
    reform = result["reform"]
    assert reform["baseline_ctc_amount"] == 2200 and reform["change"] == CHANGE
    assert reform["sample_source_sha256"] == cohort.source_hash
    assert reform["sample_salt"] == SALT and reform["sample_sha256"] == SAMPLE_HASH
    assert reform["households"] == 2000
    assert reform["build_paths"] == {
        "derived": {"derive_calls": 2, "forced_veto_calls": 0},
        "rebuilt": {"derive_calls": 0, "forced_veto_calls": 2},
    }
    assert reform["ctc_effects"] == {
        "derived": {"households_increased": 2, "weighted_change": 80, "unweighted_change": 30},
        "rebuilt": {"households_increased": 1, "weighted_change": 20, "unweighted_change": 10},
    }
    assert reform["differences_by_variable"] == {"ctc": 1, "income_tax": 2, "household_net_income": 1}
    assert reform["differing_households"] == 3


def test_source_must_match_before_reading(cohort):
    cohort.source_hash = "a" * 64
    with pytest.raises(mb.Refusal, match="sampling file"):
        mb.check_reform()
    assert cohort.events == ["hash"]


@pytest.mark.parametrize("fault", ["too few", "duplicate"])
def test_refuse_incomplete_selection(cohort, fault):
    if fault == "too few":
        cohort.selection = cohort.selection[:-1]
    else:
        cohort.selection[0] = cohort.selection[1]
    with pytest.raises(mb.Refusal, match="2,000 distinct"):
        mb.check_reform()


@pytest.mark.parametrize("field", ["SAMPLE_SALT", "household_ids_sha256"])
def test_refuse_different_compatibility_sample(cohort, monkeypatch, field):
    probe = sys.modules["policyengine.provenance.compatibility_probe"]
    monkeypatch.setattr(probe, field, "other" if field == "SAMPLE_SALT" else lambda ids: "a" * 64)
    with pytest.raises(mb.Refusal, match="sample salt or digest"):
        mb.check_reform()


@pytest.mark.parametrize("arm, field, value, reason", [
    ("derived", "constructions", 1, "could not verify default derivation"),
    ("rebuilt", "constructions", 1, "could not verify the full rebuild"),
    ("rebuilt", "ignore_veto", True, "could not verify the full rebuild"),
    ("baseline", "amount", 2100, "CTC parameter"),
    ("derived", "amount", 2200, "CTC parameter"),
    ("rebuilt", "amount", 2200, "CTC parameter"),
    ("baseline", "change_scope", True, "sampled households"),
    ("derived", "change_scope", True, "sampled households"),
    ("rebuilt", "change_scope", True, "sampled households"),
    ("baseline", "policyengine_bundle", {"python": "other"}, "different environments"),
    ("rebuilt", "policyengine_bundle", {"python": "other"}, "different environments"),
])
def test_refuse_inconsistent_construction(cohort, arm, field, value, reason):
    setattr(getattr(cohort, arm), field, value)
    with pytest.raises(mb.Refusal, match=reason):
        mb.check_reform()


@pytest.mark.parametrize("arm, variable", [
    ("baseline", "ctc"), ("baseline", "household_weight"),
    ("derived", "income_tax"), ("rebuilt", "household_net_income"),
])
@pytest.mark.parametrize("fault", ["shape", "nonfinite"])
def test_refuse_incomplete_values(cohort, arm, variable, fault):
    values = getattr(cohort, arm).values
    if fault == "shape":
        values[variable] = values[variable][:, None]
    else:
        values[variable][0] = np.nan
    with pytest.raises(mb.Refusal, match=f"incomplete household values for {variable}"):
        mb.check_reform()


@pytest.mark.parametrize("arm", ["derived", "rebuilt"])
@pytest.mark.parametrize("change", [0, -1])
def test_each_arm_must_raise_calculated_ctc(cohort, arm, change):
    getattr(cohort, arm).values["ctc"] = cohort.baseline.values["ctc"] + change
    with pytest.raises(mb.Refusal, match="no household CTC increase"):
        mb.check_reform()
