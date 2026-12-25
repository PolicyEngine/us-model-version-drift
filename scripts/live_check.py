"""One reform on the bundle the live API names: the child tax credit's base amount, $2,200 to $2,500, 2026. Totals only.

live_check.py managed OUT.json    managed_microsimulation twice, totals from microdf
live_check.py analysis OUT.json   policyengine's own society-wide analysis, called as the simulation service calls it, plus household examples
"""
import gc, json, sys, time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure_bundle as mb  # noqa: E402

YEAR, NEW = 2026, 2_500
SUMS = ("ctc", "refundable_ctc", "income_tax", "state_income_tax", "household_state_income_tax", "household_tax",
        "household_benefits", "household_net_income", "eitc", "snap", "employee_payroll_tax")


def one(reform, amount):
    import numpy as np
    import policyengine as pe
    sim = pe.us.managed_microsimulation(**({"reform": reform} if reform else {}))
    stamp = mb.environment("bundle-api", sim.policyengine_bundle)
    found = sim.tax_benefit_system.parameters.get_child(mb.CTC)("2026-01-01")
    if found != amount:
        raise mb.Refusal("unexpected 2026 CTC parameter")
    out = {name: float(sim.calculate(name, YEAR).sum(skipna=False)) for name in SUMS}
    poor = sim.calculate("person_in_poverty", YEAR)
    out["person_in_poverty_rate"] = float(poor.mean(skipna=False))
    out["people_in_poverty"] = float(poor.sum(skipna=False))
    table = {name: np.asarray(sim.calculate(name, YEAR, use_weights=False), dtype=float)
             for name in ("household_id", "household_weight", "household_count_people", "household_net_income")}
    out["households"] = float(table["household_weight"].sum())
    print(json.dumps(out), flush=True)
    del sim
    gc.collect()
    return stamp, out, table


def managed():
    import numpy as np
    stamp, base, b = one(None, mb.BASE_CTC)
    other, new, r = one({mb.CTC: {"2026-01-01.2100-12-31": NEW}}, NEW)
    if stamp != other or not np.array_equal(b["household_id"], r["household_id"]):
        raise mb.Refusal("the two arms differ in environment or households")
    people = b["household_weight"] * b["household_count_people"]
    gain = (r["household_net_income"] - b["household_net_income"]) / np.maximum(b["household_net_income"], 1.0)
    change = {k: new[k] - base[k] for k in base}
    return {**stamp, "baseline": base, "reform": new, "change": change,
            "budget_change": change["household_tax"] - change["household_benefits"],
            "people_gaining_over_0.1pct": float(people[gain > 1e-3].sum() / people.sum()),
            "people_losing_over_0.1pct": float(people[gain <= -1e-3].sum() / people.sum())}


def records(collection):
    keep = ("decile", "absolute_change", "relative_change", "gain_less_than_5pct", "gain_more_than_5pct", "no_change",
            "lose_less_than_5pct", "lose_more_than_5pct", "poverty_type", "rate", "program_name", "baseline_total", "reform_total", "change")
    frame = collection.dataframe
    return json.loads(frame[[c for c in keep if c in frame]].to_json(orient="records", double_precision=15))


def examples():
    import policyengine as pe
    out = []
    for county in ("48201", "48453"):
        for age in (30, 35, 40):
            for reform in (None, {mb.CTC: NEW}):
                got = pe.us.calculate_household(
                    people=[{"age": age, "employment_income": 30_000, "is_tax_unit_head": True}, {"age": 5, "is_tax_unit_dependent": True}],
                    marital_unit=[{"members": [0]}, {"members": [1]}], household={"state_code": "TX", "county_fips": county}, year=YEAR, reform=reform,
                    extra_variables=["refundable_ctc", "household_tax", "household_benefits", "filing_status", "free_school_meals", "wic", "medicaid", "aca_ptc", "chip"])
                flat = {}
                for part in (got.tax_unit, got.spm_unit, got.household):
                    for name in ("ctc", "refundable_ctc", "eitc", "income_tax", "filing_status", "snap", "tanf", "free_school_meals", "aca_ptc",
                                 "household_net_income", "household_tax", "household_benefits"):
                        try:
                            value = getattr(part, name)
                        except Exception:
                            continue
                        flat[name] = value if isinstance(value, str) else float(value)
                out.append(dict(county=county, parent_age=age, ctc_amount=NEW if reform else mb.BASE_CTC, **flat))
                print(json.dumps(out[-1]), flush=True)
    return out


def analysis():
    import importlib.metadata as md
    import policyengine as pe
    from policyengine.core import Simulation
    from policyengine.outputs.change_aggregate import sum_change
    from policyengine.outputs.intra_decile_impact import compute_intra_decile_impacts
    from policyengine.tax_benefit_models.us import economic_impact_analysis
    named = pe.us.ensure_datasets(years=[YEAR], data_folder="./data")
    dataset = next(iter(named.values()))
    base = Simulation(dataset=dataset, tax_benefit_model_version=pe.us.model)
    new = Simulation(dataset=dataset, tax_benefit_model_version=pe.us.model, policy={mb.CTC: {"2026-01-01": NEW}})
    a = economic_impact_analysis(base, new)
    from policyengine.outputs import poverty as pov
    split = {}
    for kind in ("age", "race"):
        for arm, sim in (("baseline", base), ("reform", new)):
            for row in getattr(pov, f"calculate_us_poverty_by_{kind}")(sim).outputs:
                if row.poverty_type == "spm":
                    split.setdefault(row.filter_group, {})[arm] = row.rate
    c = {name: sum_change(base, new, name) for name in ("household_tax", "household_benefits", "household_state_income_tax", "household_net_income")}
    intra = records(compute_intra_decile_impacts(base, new, income_variable="household_net_income", entity="household"))
    tenths = [row for row in intra if row["decile"] > 0]
    payload = {
        "label": "bundle-api, policyengine's own analysis", "datasets": list(named), "dataset_source": str(getattr(dataset, "source", "") or ""),
        "packages": {n: md.version(n) for n in ("policyengine", "policyengine-us", "policyengine-core", "spm-calculator", "microdf-python", "numpy", "pandas")},
        "run": mb.run_identity(mb.os.environ),
        "change": c, "budget_change": c["household_tax"] - c["household_benefits"], "state_part": c["household_state_income_tax"],
        "federal_part": c["household_tax"] - c["household_state_income_tax"],
        "budgetary_impact": a.budgetary_impact.model_dump(), "programs": records(a.program_statistics), "deciles": records(a.decile_impacts),
        "intra_decile": intra, "winners": sum(r["gain_less_than_5pct"] + r["gain_more_than_5pct"] for r in tenths) / len(tenths),
        "poverty": {"baseline": records(a.baseline_poverty), "reform": records(a.reform_poverty), "groups": split},
        "gini": [a.baseline_inequality.gini, a.reform_inequality.gini],
    }
    del base, new, a
    gc.collect()
    try:
        payload["households"] = examples()
    except Exception as exc:  # the national figures stand without the examples
        payload["households_error"] = f"{type(exc).__name__}: {exc}"[:600]
    return payload


if __name__ == "__main__":
    started, path = time.time(), Path(sys.argv[2])
    payload = {"managed": managed, "analysis": analysis}[sys.argv[1]]()
    payload.update(year=YEAR, reform={mb.CTC: {"2026-01-01": NEW}}, seconds=round(time.time() - started, 1),
                   computed_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    path.write_text(json.dumps(payload, indent=1, default=str) + "\n")
    print(json.dumps(payload, indent=1, default=str), flush=True)
