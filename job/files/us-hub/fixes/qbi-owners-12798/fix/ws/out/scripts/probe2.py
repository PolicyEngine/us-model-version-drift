import os,yaml,numpy as np,policyengine_us
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.simulations import SimulationBuilder
S=CountryTaxBenefitSystem(); f=os.path.dirname(policyengine_us.__file__)+"/tests/policy/baseline/gov/usda/snap/income/snap_whole_dollars.yaml"
V=["snap_income_counted_share","is_snap_prorated_income_member","is_snap_ineligible_student","is_snap_immigration_status_eligible","meets_snap_general_work_requirements","meets_snap_abawd_work_requirements","meets_snap_work_requirements_person","snap_work_requirement_weekly_hours","weekly_hours_worked_before_lsr","weeks_worked","is_snap_abawd_exempt","age","age_in_month","snap_prorated_income_fraction","snap_earned_income_person","snap_unearned_income_person","snap_earned_income","snap_unearned_income","is_usda_elderly","is_usda_disabled","snap_allowable_medical_expenses","snap_expense_counted_share","snap_gross_income","housing_cost","rent"]
for c in yaml.safe_load(open(f)):
    if "people" not in c["input"]: continue
    b=SimulationBuilder(); p=str(c["period"]); b.set_default_period(p); s=b.build_from_dict(S,c["input"]); print("##",c["name"])
    for v in V:
        d=S.variables[v].definition_period; print("   ",v,np.asarray(s.calculate(v,p if d=="month" else p[:4]),dtype=float).round(3).tolist() if S.variables[v].value_type!=str else "")
