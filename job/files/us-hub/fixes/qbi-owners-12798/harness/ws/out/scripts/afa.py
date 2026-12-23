from policyengine_us import Simulation
from policyengine_us.reforms.congress.afa.afa_other_dependent_credit import afa_other_dependent_credit as R
from policyengine_us.reforms.congress.romney.family_security_act_2024.ctc.family_security_act_2024_ctc import family_security_act_2024_ctc as F
def run(label, people, reform=R, year=2025, params=None):
    ids=list(people); s={"people":{k:{a:{year:b} for a,b in v.items()} for k,v in people.items()},"tax_units":{"t":{"members":ids}},"households":{"h":{"members":ids,"state_code":{year:"TX"}}}}
    sim=Simulation(situation=s, reform=reform)
    g=lambda n:[float(x) for x in sim.calculate(n,year)]
    print(label, "| ctc", g("ctc"), "refundable", g("refundable_ctc"), "| max", g("ctc_child_individual_maximum_arpa"), "| children", g("ctc_qualifying_child_ignoring_filer_identification"))
head={"is_tax_unit_head":True}; dep={"is_tax_unit_dependent":True}
run("17-year-old filer with a baby", {"head":{"age":17,**head},"own":{"age":0,**dep}})
run("17-year-old filer alone", {"head":{"age":17,**head,"employment_income":8000}})
run("parent, child 10 with SSN, 200k", {"head":{"age":30,**head,"employment_income":200000},"own":{"age":10,**dep}})
run("parent, child 10 with ITIN, 200k", {"head":{"age":30,**head,"employment_income":200000},"own":{"age":10,**dep,"ssn_card_type":"NONE","has_tin":True}})
run("parent, child 10 with ITIN, 50k", {"head":{"age":30,**head,"employment_income":50000},"own":{"age":10,**dep,"ssn_card_type":"NONE","has_tin":True}})
run("parent, child 10 with no number, 50k", {"head":{"age":30,**head,"employment_income":50000},"own":{"age":10,**dep,"ssn_card_type":"NONE","has_tin":False}})
run("parent with no number, child 10, 50k", {"head":{"age":30,**head,"employment_income":50000,"ssn_card_type":"NONE","has_tin":False},"own":{"age":10,**dep}})
