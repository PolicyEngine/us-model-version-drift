import sys, json, importlib.metadata as m
from policyengine_us import Simulation
V = ["household_net_income","household_market_income","household_benefits","household_refundable_tax_credits","household_tax_before_refundable_credits","income_tax","ca_income_tax","employee_payroll_tax","eitc","ctc","refundable_ctc","ca_eitc","ca_yctc","snap","tanf","wic","free_school_meals","reduced_price_school_meals","school_meal_net_subsidy","ca_care","ca_fera","lifeline","aca_ptc","premium_tax_credit","premium_tax_credit_in_force","slcsp","aca_magi","aca_magi_fraction","aca_required_contribution_percentage","is_aca_ptc_eligible","medicaid_enrolled","ca_state_supplement","acp","tax_unit_fpg","ca_sdi","housing_assistance","head_start","broadband_subsidy","liheap","ca_liheap"]
def hh(people, tu, h):
    ids=list(people)
    s={"people":people,"households":{"h":dict(members=ids,**h)},"tax_units":{"t":dict(members=ids,**tu)},"spm_units":{"s":{"members":ids}},"families":{"f":{"members":ids}},"marital_units":{f"m{i}":{"members":[p]} for i,p in enumerate(ids)}}
    return Simulation(situation=s)
out={"us":m.version("policyengine-us"),"core":m.version("policyengine-core")}
for name,args in {"ca":({"a":{"age":{"2026":40},"employment_income":{"2026":50000}},"c":{"age":{"2026":8}}},{"filing_status":{"2026":"HEAD_OF_HOUSEHOLD"}},{"state_code":{"2026":"CA"},"county_fips":{"2026":"06037"}}),"tx":({"a":{"age":{"2026":45},"employment_income":{"2026":35000}}},{"filing_status":{"2026":"SINGLE"}},{"state_code":{"2026":"TX"},"county_fips":{"2026":"48201"}})}.items():
    sim=hh(*args); r={}
    vs=sim.tax_benefit_system.variables
    for v in V:
        if v not in vs: continue
        try: r[v]=round(float(sim.calculate(v,2026,map_to="household")[0]),4)
        except Exception as e: r[v]=repr(e)[:80]
    for total in ("household_benefits","household_refundable_tax_credits","household_tax_before_refundable_credits","household_state_benefits","household_refundable_state_tax_credits"):
        if total not in vs: continue
        node=vs[total]; adds=getattr(node,"adds",None)
        if isinstance(adds,str): adds=list(sim.tax_benefit_system.parameters.get_child(adds)("2026-01-01")) if True else []
        for a in adds or []:
            if a in vs and a not in r:
                try:
                    x=round(float(sim.calculate(a,2026,map_to="household")[0]),4)
                    if x: r[f"{total}:{a}"]=x
                except Exception as e: pass
    out[name]=r
print("RESULT "+json.dumps(out))
