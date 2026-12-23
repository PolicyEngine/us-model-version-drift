from policyengine_us import Simulation
def run(w):
    kids={"child1":4,"child2":8}
    s={"people":{"parent":{"age":{2026:30},"employment_income":{2026:w}},**{k:{"age":{2026:a},"is_tax_unit_dependent":{2026:True}} for k,a in kids.items()}},
       "tax_units":{"t":{"members":["parent","child1","child2"]}},"spm_units":{"s":{"members":["parent","child1","child2"]}},
       "households":{"h":{"members":["parent","child1","child2"],"state_code":{2026:"OH"}}}}
    sim=Simulation(situation=s)
    return {v: float(sim.calculate(v,2026,map_to="household")[0]) for v in ("snap","eitc","refundable_ctc","ctc","income_tax","state_income_tax","employee_payroll_tax","household_net_income","tanf","wic","free_school_meals","household_state_benefits")}
a,b=run(28_000),run(29_000)
for k in a: print(k, round(a[k],2), round(b[k],2), round(b[k]-a[k],2))
