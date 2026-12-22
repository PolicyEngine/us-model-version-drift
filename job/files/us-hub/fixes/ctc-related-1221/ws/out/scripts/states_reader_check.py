# Compare a related and an unrelated dependent child, before and after the relationship test.
import gc
import numpy as np
from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.model_api import *

N = "ctc_qualifying_child_ignoring_filer_identification"
CASES = [
    # state, income, child age, years, variables
    ("UT", 40_000, 2, [2024, 2025, 2026], ["ut_ctc", "ut_total_dependents", "ut_taxpayer_credit"]),
    ("ID", 40_000, 2, [2020, 2024, 2025], ["id_ctc_qualifying_children", "id_ctc"]),
    ("NY", 40_000, 10, [2018, 2021, 2023, 2024, 2025, 2026], ["ny_ctc"]),
    ("NC", 35_000, 10, [2017, 2021, 2024, 2025, 2026], ["nc_child_deduction", "nc_ctc"]),
    ("CO", 24_000, 2, [2022, 2023, 2024, 2025], ["co_ctc"]),
    ("NJ", 40_000, 2, [2022, 2023, 2025], ["nj_ctc"]),
    ("NM", 40_000, 2, [2023, 2025], ["nm_ctc"]),
    ("MD", 5_000, 2, [2021, 2022, 2023, 2025], ["md_ctc"]),
    ("ME", 30_000, 10, [2021, 2024, 2025], ["me_fairness_credit_qualifying_children", "me_dependent_exemption_credit"]),
    ("OK", 40_000, 10, [2024, 2025], ["ok_federal_ctc", "ok_child_care_child_tax_credit"]),
    ("AL", 40_000, 10, [2021, 2024], ["al_federal_income_tax_deduction"]),
    ("PR", 20_000, 10, [2023, 2025], ["pr_refundable_ctc", "refundable_ctc"]),
    ("TX", 40_000, 10, [2020, 2021, 2024, 2025], ["rrc_cares", "rrc_caa", "rrc_arpa", "ctc", "refundable_ctc", "ctc_qualifying_children"]),
]


class before(Reform):
    def apply(self):
        class ctc_qualifying_child_ignoring_filer_identification(Variable):
            value_type = bool
            entity = Person
            definition_period = YEAR
            label = "without the relationship test"
            defined_for = "is_tax_unit_dependent"

            def formula(person, period, parameters):
                age = person("age", period)
                p = parameters(period).gov.irs.credits.ctc
                fd = person.tax_unit("head_or_spouse_is_dependent_elsewhere_without_filing_exception", period)
                return (age < p.amount.base.thresholds[-1]) & person("meets_ctc_child_identification_requirements", period) & ~fd

        self.update_variable(ctc_qualifying_child_ignoring_filer_identification)


class utah_fix(Reform):
    def apply(self):
        class ut_ctc_potential(Variable):
            value_type = float
            entity = TaxUnit
            definition_period = YEAR
            unit = USD
            label = "Utah CTC, any section 24 credit"
            defined_for = StateCode.UT

            def formula(tax_unit, period, parameters):
                p = parameters(period).gov.states.ut.tax.income.credits.ctc
                person = tax_unit.members
                ok = person("ut_qualifying_dependent", period) & p.child_age_threshold.calc(person("age", period))
                inc = tax_unit_non_dep_add(tax_unit, period, ["ut_total_income", "tax_exempt_interest_income"])
                ex = max_(inc - p.reduction.start[tax_unit("filing_status", period)], 0)
                return max_(p.amount * tax_unit.sum(ok) - ex * p.reduction.rate, 0)

        self.update_variable(ut_ctc_potential)


def situation(year):
    people, units, hh, groups = {}, {}, {}, []
    for state, inc, age, years, _ in CASES:
        if year not in years:
            continue
        for rel in (True, False):
            k = f"{state}_{'rel' if rel else 'unrel'}"
            people[k + "_f"] = {"age": {year: 35}, "is_tax_unit_head": {year: True}, "employment_income": {year: inc}}
            people[k + "_c"] = {"age": {year: age}, "is_tax_unit_dependent": {year: True}, "is_related_to_head_or_spouse": {year: rel}}
            m = [k + "_f", k + "_c"]
            units[k] = {"members": m}
            hh[k] = {"members": m, "state_code": {year: state}}
            groups.append(k)
    s = {"people": people, "tax_units": units, "households": hh}
    for e in ("spm_units", "families"):
        s[e] = {k: {"members": hh[k]["members"]} for k in groups}
    s["marital_units"] = {}
    for k in groups:
        for x in hh[k]["members"]:
            s["marital_units"][x] = {"members": [x]}
    return s, groups


years = sorted({y for c in CASES for y in c[3]})
rows = {}
for label, ref in (("before", before), ("after", None), ("utah_fix", utah_fix)):
    tbs = CountryTaxBenefitSystem() if ref is None else CountryTaxBenefitSystem(reform=ref)
    for y in years:
        if label == "utah_fix" and y not in (2024, 2025, 2026):
            continue
        s, groups = situation(y)
        if not groups:
            continue
        sim = Simulation(tax_benefit_system=tbs, situation=s)
        for state, inc, age, ys, vs in CASES:
            if y not in ys or (label == "utah_fix" and state != "UT"):
                continue
            for v in vs:
                try:
                    a = sim.calculate(v, y)
                    if tbs.get_variable(v).entity.key != "tax_unit":
                        a = sim.map_result(a, tbs.get_variable(v).entity.key, "tax_unit")
                    r = tuple(round(float(a[groups.index(f"{state}_{t}")]), 2) for t in ("rel", "unrel"))
                except Exception as e:
                    r = repr(e)[:160]
                rows.setdefault((state, y, v), {})[label] = r
    del tbs
    gc.collect()
print("state year variable | before (related, unrelated) | after | utah_fix")
for (st, y, v), d in sorted(rows.items(), key=lambda t: ([c[0] for c in CASES].index(t[0][0]), t[0][2], t[0][1])):
    print(st, y, v, "|", d.get("before"), "|", d.get("after"), "|", d.get("utah_fix", ""))
