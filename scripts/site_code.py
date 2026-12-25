# The block on the live report's Python tab, 2026-12-25, word for word except for the %pip line (the job installs the same versions from the lock).
import policyengine as pe
from policyengine.outputs import ChangeAggregate, ChangeAggregateType

baseline_policy = {}
baseline_dynamic = {}

reform_policy = {
  "gov.irs.credits.ctc.amount.base[0].amount": {
    "2026-01-01.2100-12-31": 2500
  }
}
reform_dynamic = {}

def change(baseline, reformed, variable):
    """The weighted total of the reform's values minus the baseline's."""
    aggregate = ChangeAggregate(
        baseline_simulation=baseline,
        reform_simulation=reformed,
        variable=variable,
        aggregate_type=ChangeAggregateType.SUM,
    )
    aggregate.run()
    return aggregate.result

for year in [2026]:
    datasets = pe.us.ensure_datasets(years=[year], datasets=["populace_us_2024"])
    dataset = next(iter(datasets.values()))
    baseline = pe.Simulation(
        dataset=dataset,
        tax_benefit_model_version=pe.us.model,
        policy={**baseline_policy, **baseline_dynamic},
    )
    reformed = pe.Simulation(
        dataset=dataset,
        tax_benefit_model_version=pe.us.model,
        policy={**reform_policy, **reform_dynamic},
    )
    baseline.ensure()
    reformed.ensure()
    tax_revenue_change = change(baseline, reformed, "household_tax")
    benefit_spending_change = change(baseline, reformed, "household_benefits")
    print(year, "budgetary impact:", round(tax_revenue_change - benefit_spending_change))
