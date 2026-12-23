from policyengine_us import Simulation
m="2026-09"
def show(title,sit,vs):
    s=Simulation(situation=sit); print(title)
    for v in vs:
        try: print("  ",v,s.calculate(v,m if s.tax_benefit_system.variables[v].definition_period=="month" else 2026).tolist())
        except Exception as e: print("  ",v,type(e).__name__,str(e)[:160])
V=["snap_unearned_income","snap_unearned_income_person","snap_income_counted_share","is_snap_prorated_income_member","is_snap_ineligible_student","is_snap_immigration_status_eligible","meets_snap_general_work_requirements","meets_snap_abawd_work_requirements","is_snap_abawd_exempt","social_security","pension_income","ssi","snap_prorated_income_fraction","age_in_month"]
show("70",{"people":{"p":{"age":{2026:70},"social_security_retirement":{2026:6006},"taxable_private_pension_income":{2026:2406}}}},V)
show("70 TX",{"people":{"p":{"age":{2026:70},"social_security_retirement":{2026:6006},"taxable_private_pension_income":{2026:2406}}},"households":{"h":{"members":["p"],"state_code":{2026:"TX"}}}},V)
