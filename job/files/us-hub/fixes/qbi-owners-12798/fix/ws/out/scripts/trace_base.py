"""For each listed YAML case: every output the case states, old expected and new value, and a month-by-month SNAP chain worked out
in decimals from the raw monthly amounts, apart from the model's own rounding code."""
import json,sys,os,yaml
from decimal import Decimal as D, ROUND_HALF_UP, ROUND_CEILING
import numpy as np
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.simulations import SimulationBuilder
from policyengine_core.reforms import Reform
ROOT=os.path.dirname(policyengine_us.__file__)+"/tests/policy/"
CASES=json.loads('''{"baseline/gov/usda/snap/eligibility/immigration/integration.yaml": ["Case 1, LPR earner inside the waiting period is excluded and prorated in Texas.", "Case 3, LPR earner inside the waiting period is prorated even in a count-all state.", "Case 4, LPR earner inside the waiting period is prorated under both tests in a hybrid gross-test state.", "Case 5, California LPR earner inside the waiting period is excluded despite the delayed implementation.", "Case 6, parolee earner inside the waiting period is excluded and prorated before OBBBA.", "Case 15, both LPR adults inside the waiting period are barred and the citizen child forms a one-person unit."], "baseline/gov/usda/snap/eligibility/is_snap_eligible.yaml": ["Case 13, California MCE elderly person above the net standard is eligible for the minimum allotment.", "Case 17, California MCE SNAP receipt alone confers CARE above its income limit and excludes FERA.", "Case 23, California MCE household of 2 with net income 1_924 has a 24 dollar allotment."], "baseline/gov/usda/snap/eligibility/meets_snap_categorical_eligibility.yaml": ["Family over the federal gross limit but under the net limit loses SNAP when the list drops non-cash TANF."], "baseline/gov/usda/snap/eligibility/student/meets_snap_parent_exception.yaml": ["Case 53, An immigration-ineligible Georgia student parent keeps the under-six exception and a prorated share of the wages counts."], "baseline/gov/usda/snap/fy2027_cola.yaml": ["FY2027 homeless shelter deduction across all jurisdictions"], "baseline/gov/usda/snap/income/deductions/heat_and_eat/snap.yaml": ["Case 2, PolicyBench scenario_100 MT household receives SNAP without the heat-and-eat SUA."], "baseline/gov/usda/snap/income/deductions/self_employment_income/integration.yaml": ["Alaska allows for both percentage and actual expense deductions, income over expenses", "Integration test, Louisiana only allows for a deduction of actual expenses"], "baseline/gov/usda/snap/income/deductions/snap_child_support_deduction.yaml": ["Otherwise, full deduction"], "baseline/gov/usda/snap/income/deductions/snap_earned_income_deduction.yaml": ["Otherwise 20% of earned income."], "baseline/gov/usda/snap/income/deductions/snap_excess_shelter_expense_deduction.yaml": ["If net income pre-shelter is double housing cost, they only get the utility allowance, since 50% of the income is deducted.", "Homeless households get a flat benefit.", "Post-farm-bill homeless deduction is available nationwide.", "FY2027 homeless shelter deduction uses the published COLA value."], "baseline/gov/usda/snap/income/gross/snap_child_support_gross_income_deduction.yaml": ["California excludes child support payments from gross income.", "New York excludes child support payments from gross income in 2026.", "Louisiana excludes child support payments from gross income in 2026.", "North Carolina excludes child support payments from gross income in 2026."], "baseline/gov/usda/snap/income/gross/snap_gross_income.yaml": ["Farm rent counts toward SNAP gross income alongside wages and other unearned income."], "baseline/gov/usda/snap/income/gross/snap_gross_test_income.yaml": ["Case 1, hybrid state counts the undocumented member's full income under the gross test only.", "Case 2, prorating state uses the prorated income for both tests.", "Case 3, hybrid state that excludes child support from gross income counts the full-count alien's payment in full under the gross test.", "Case 3b, hybrid state that deducts child support from net income leaves it out of both gross income measures.", "Case 4, hybrid state counts the full-count alien's self-employment income in full under the gross test only.", "Case 5, another member's self-employment loss neither offsets nor inflates the full-count alien's income.", "Farm rent of an undocumented member is prorated under the net test and counted in full under the gross test in a hybrid state."], "baseline/gov/usda/snap/income/ineligible_members/integration.yaml": ["Case 2, refugee earner is prorated after OBBBA.", "Case 3, undocumented earner in a prorating state.", "Case 5, undocumented earner in a hybrid gross-test state.", "Case 6, prorated member's shares of shelter and dependent care expenses are not deductible.", "Case 11, prorated member's self-employment income is prorated like employment income.", "Case 15, the standard utility allowance is not prorated.", "Case 16, prorated member's unearned income is prorated like earned income.", "Case 19, California refugee is prorated once the OBBBA delay lapses."], "baseline/gov/usda/snap/income/snap_california_county_cash_assistance.yaml": ["CalFresh counts Riverside County General Relief."], "baseline/gov/usda/snap/income/snap_state_cash_assistance.yaml": ["Illinois counts both federal SSI and AABD cash for a renter.", "California counts a paid CAPI grant along with pension income.", "CalFresh prorates CAPI for an ineligible recipient living with a SNAP member."], "baseline/gov/usda/snap/income/snap_unearned_income.yaml": ["SNAP unearned income still counts retirement distributions."], "baseline/gov/usda/snap/income/snap_unearned_income_state_ssi_supplements.yaml": ["California state supplement counts as SNAP unearned income.", "Massachusetts state supplement counts as SNAP unearned income.", "California state supplement is counted once in a two-person SPM unit.", "Indiana residential care supplement counts as SNAP unearned income."], "baseline/gov/usda/snap/integration.yaml": ["Single person in CA at 200% of FPL is eligible and gets the maximum with the emergency allotment."], "baseline/gov/usda/snap/snap.yaml": ["Self-employment income deduction integration test", "Counterfactual test, self-employment income deduction allowed"], "baseline/gov/usda/snap/snap_child_support_integration.yaml": ["Michigan deducts child support from net income, so the household fails the 200% of poverty BBCE gross income limit.", "California excludes child support from gross income, so the same household meets the 200% of poverty BBCE gross income limit.", "New York excludes child support from gross income and does not deduct it again from net income."], "baseline/gov/usda/snap/snap_net_income.yaml": ["SNAP child support deduction integration test", "SNAP child support exclusion integration test"]}''')
SYS=CountryTaxBenefitSystem()
def cents(x): return D(str(round(float(x),4))).quantize(D("0.01"),ROUND_HALF_UP)
def dollar(x):
    x=D(x); s=1 if x>=0 else -1
    return s*(abs(x).quantize(D("0.01"),ROUND_HALF_UP)).quantize(D("1"),ROUND_HALF_UP)
def reform_of(name):
    import importlib
    mod,_,attr=name.rpartition("."); return getattr(importlib.import_module(mod),attr)
def build(case):
    s=SYS
    for r in ([case["reforms"]] if isinstance(case.get("reforms"),str) else case.get("reforms") or []): s=reform_of(r)(s)
    inp=dict(case.get("input") or {}); par={k:v for k,v in inp.items() if "." in k}
    for k in par: inp.pop(k)
    if par:
        def fn(p):
            for k,v in par.items():
                node=p
                for part in k.split("."): node=getattr(node,part)
                node.update(period="year:2000:100",value=v)
            return p
        class R(Reform):
            def apply(self): self.modify_parameters(fn)
        s=R(s)
    b=SimulationBuilder(); b.set_default_period(str(case["period"])); return b.build_from_dict(s,inp)
def val(s,v,p):
    try: return np.asarray(s.calculate(v,p),dtype=float)
    except Exception as e: return None
def chain(s,m):
    sy=s.tax_benefit_system; inc=sy.parameters(m).gov.usda.snap.income; y=m[:4]
    def monthly(v):
        var=sy.variables[v]; a=np.asarray(s.calculate(v,m),dtype=float); return a
    P=s.populations["person"].count; U=s.populations["spm_unit"]; unit=np.asarray(U.members_entity_id)
    share=[D(str(round(float(x),6))) for x in monthly("snap_income_counted_share")]
    earner=monthly("snap_countable_earner"); out=[]
    un=[v for v in inc.sources.unearned]; ea=[v for v in inc.sources.earned]; su=[v for v in inc.sources.unearned_spm_unit]
    raw={}
    for v in un+ea+su:
        a=monthly(v)
        if np.any(a): raw[v]=a
    for k in range(U.count):
        me=[i for i in range(P) if unit[i]==k]; g=lambda v: monthly(v)[k]
        E=sum((dollar(sum(dollar(cents(raw[v][i])) for v in ea if v in raw)*share[i]) for i in me if earner[i]),D(0))
        gse=monthly("snap_gross_self_employment_income_person"); net=cents(g("snap_self_employment_income_after_expense_deduction")); tot=sum(gse[i] for i in me)
        w=sum(D(str(round(float(gse[i]),4)))*share[i] for i in me if earner[i])
        SE=dollar(net*w/D(str(round(float(tot),4)))) if tot>0 else D(0); E=max(E+SE,D(0))
        N=sum((dollar(sum(dollar(cents(raw[v][i])) for v in un if v in raw)*share[i]) for i in me),D(0))+sum((dollar(cents(raw[v][k])) for v in su if v in raw),D(0))
        cs=monthly("child_support_expense"); CS=sum((dollar(cents(cs[i])*share[i]) for i in me),D(0)); st=np.asarray(s.calculate("state_code_str",y))[0]
        ex=bool(inc.deductions.child_support[st]); G=E+N-(CS if ex else 0)
        eid=dollar(E*D("0.2")); std=cents(g("snap_standard_deduction")); csd=D(0) if ex else CS
        dc=cents(g("snap_dependent_care_deduction")); med=cents(g("snap_excess_medical_expense_deduction"))
        pre=max(G-eid-std-dc-csd-med,D(0)); hs=D(str(round(float(g("snap_expense_counted_share")),6)))
        hu=int(np.asarray(U.members_position if False else 0)) if False else None
        hc=cents(g("housing_cost")) if len(monthly("housing_cost"))==U.count else None; ua=cents(g("snap_utility_allowance"))
        reg=str(np.asarray(s.calculate("snap_region_str",m))[0]); cap=cents(inc.deductions.excess_shelter_expense.cap[reg]); eld=bool(g("has_snap_elderly_disabled_member"))
        sh=None
        if hc is not None:
            sh=max(hc*hs+ua-pre/2,D(0)); sh=dollar(sh if eld else min(sh,cap))
            if bool(np.asarray(s.calculate("is_homeless",y))[0]) and hc*hs+ua>0: sh=max(sh,dollar(cents(float(inc.deductions.excess_shelter_expense.homeless.deduction)*float(inc.deductions.excess_shelter_expense.homeless.available[st]))))
        n=max(pre-(sh or 0),D(0)); red=(n*D("0.3")).quantize(D("1"),ROUND_CEILING); mx=cents(g("snap_max_allotment")); mn=cents(g("snap_min_allotment"))
        mine=dict(earned=E,unearned=N,gross=G,eid=eid,std=std,care=dc,support=CS,medical=med,pre=pre,rent=hc,rent_share=hs,utility=ua,cap=cap,elderly=eld,shelter=sh,net=n,contribution=red,max=mx,min=mn,benefit=max(mx-red,mn))
        model=dict(earned=g("snap_earned_income"),unearned=g("snap_unearned_income"),gross=g("snap_gross_income"),eid=g("snap_earned_income_deduction"),pre=g("snap_net_income_pre_shelter"),shelter=g("snap_excess_shelter_expense_deduction"),net=g("snap_net_income"),contribution=g("snap_expected_contribution"),benefit=g("snap_allotment_before_eligibility"),eligible=g("is_snap_eligible"),normal=g("snap_normal_allotment"),gross_test=g("snap_gross_test_income"))
        out.append(dict(month=m,unit=k,raw={v:[round(float(x),4) for x in a] for v,a in raw.items()},share=[str(x) for x in share],mine={a:(str(b) if isinstance(b,D) else b) for a,b in mine.items()},model={a:round(float(b),4) for a,b in model.items()},agree=all(mine.get(a) is None or abs(float(mine[a])-float(model[a]))<0.011 for a in ("earned","unearned","gross","eid","pre","shelter","net","contribution"))))
    return out
def flat(o,prefix=""):
    for k,v in (o or {}).items():
        if isinstance(v,dict) and k in("people","spm_units","tax_units","households","families","marital_units"):
            for e,vs in v.items():
                for a,b in vs.items(): yield f"{e}.{a}",a,b,(k,e)
        else: yield k,k,v,None
res=[]
for f,names in CASES.items():
    for case in yaml.safe_load(open(ROOT+f)):
        if case["name"] not in names: continue
        r=dict(file=f,name=case["name"],period=str(case["period"]),margin=case.get("absolute_error_margin"),outputs=[],chain=[])
        try:
            s=build(case); per=str(case["period"])
            for label,v,exp,ent in flat(case.get("output")):
                items=exp.items() if isinstance(exp,dict) else [(per,exp)]
                for p,x in items:
                    var=s.tax_benefit_system.variables[v]; pp=str(p); pp=pp[:4] if var.definition_period=="year" else pp
                    a=np.asarray(s.calculate(v,pp)); new=[(float(z) if a.dtype.kind in "fiub" else str(z)) for z in a.tolist()] if a.dtype!=object else [str(z) for z in a]
                    r["outputs"].append(dict(var=label,period=str(p),old=x,new=new))
            ms=[per] if "-" in per else [f"{per}-{i:02d}" for i in (1,9,10,12)]
            for m in ms: r["chain"]+=chain(s,m[:7])
        except Exception as e:
            import traceback; r["error"]=traceback.format_exc()[-900:]
        res.append(r); print(len(res),f.split("/")[-1],case["name"][:70],r.get("error","ok")[-160:].replace("\n"," "),[c["agree"] for c in r["chain"]],flush=True)
json.dump(res,open("out/trace-base.json","w"),indent=1,default=str); print("WROTE",len(res))
