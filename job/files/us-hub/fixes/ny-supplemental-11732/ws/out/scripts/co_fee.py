from policyengine_us import Simulation
Y=2026
def fam(e):
    m=["parent","child"]
    return {"people":{"parent":{"age":{Y:30},"employment_income":{Y:e},"weekly_hours_worked":{Y:40},"weeks_worked":{Y:52},"is_tax_unit_head":{Y:True},"is_household_head":{Y:True}},"child":{"age":{Y:3},"childcare_hours_per_day":{Y:8},"childcare_days_per_week":{Y:5},"childcare_attending_days_per_month":{Y:21},"is_tax_unit_dependent":{Y:True}}},"tax_units":{"t":{"members":m}},"families":{"f":{"members":m}},"spm_units":{"s":{"members":m,"spm_unit_pre_subsidy_childcare_expenses":{Y:e},"meets_ccdf_activity_test":{Y:True}}},"households":{"h":{"members":m,"state_code":{Y:"CO"}}}}
for e in (14000,15080):
    s=Simulation(situation=fam(e))
    print(e,"county",float(s.calculate("co_ccap_subsidy",Y).sum()),"fee by month",[float(s.calculate("co_ccap_parent_fee",f"{Y}-{k:02d}")[0]) for k in range(1,13)],"provider",float(s.calculate("child_care_charges_providers_absorb",Y).sum()),"work",float(s.calculate("spm_unit_work_expenses",Y).sum()),"cap",float(s.calculate("spm_unit_head_spouse_earned_cap",Y).sum()))
