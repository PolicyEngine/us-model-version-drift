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
CASES=json.loads('''{"baseline/partners/amplifi/2025.yaml": ["amplifi_2025 (2025)"], "baseline/partners/amplifi/2026.yaml": ["amplifi_2026 (2026)"], "baseline/partners/analytics_coverage/edge_cases/federal/nutrition/snap/ca.yaml": ["snap_ca_net_income_above_net_limit_all_year_38000 (ca)", "snap_ca_head_immigration_refugee_cfap_transition (ca)"], "baseline/partners/analytics_coverage/edge_cases/federal/nutrition/snap/co.yaml": ["snap_income_46000_eligible_under_200_pct_bbce_limit (co)"], "baseline/partners/analytics_coverage/edge_cases/federal/nutrition/snap/federal.yaml": ["snap_income_at_fy2026_bbce_gross_limit_43972 (federal)", "snap_childless_couple_20k (federal)", "snap_size_4_couple_2_children_20k (federal)", "snap_head_immigration_lpr (federal)", "snap_tanf_receipt_categorical_eligibility_overrides_asset_test (federal)", "snap_limited_utility_allowance_two_utilities (federal)"], "baseline/partners/analytics_coverage/edge_cases/federal/nutrition/snap/ks.yaml": ["snap_couple_head_age_60_assets_4000_passes_elderly_asset_test (ks)"], "baseline/partners/analytics_coverage/edge_cases/federal/nutrition/snap/ma.yaml": ["snap_income_46000_eligible_under_200_pct_bbce_limit (ma)", "snap_ma_head_immigration_undocumented_count_all_state (ma)"], "baseline/partners/analytics_coverage/edge_cases/federal/nutrition/snap/nc.yaml": ["snap_income_46000_eligible_under_200_pct_bbce_limit (nc)"], "baseline/partners/analytics_coverage/edge_cases/federal/nutrition/snap/wa.yaml": ["snap_income_46000_eligible_under_200_pct_bbce_limit (wa)"], "baseline/partners/analytics_coverage/signatures/ca.yaml": ["signature_15 (14 reqs, +1 dupes)", "signature_21 (10 reqs)", "signature_31 (8 reqs, +2 dupes)", "signature_41 (6 reqs, +1 dupes)", "signature_62 (4 reqs)", "signature_67 (4 reqs, +3 dupes)", "signature_68 (4 reqs)", "signature_128 (2 reqs)"], "baseline/partners/analytics_coverage/signatures/federal.yaml": ["signature_126 (2 reqs)", "signature_138 (1 reqs)", "signature_139 (1 reqs)", "signature_143 (1 reqs)", "signature_144 (1 reqs)", "signature_159 (1 reqs)", "signature_177 (1 reqs)", "signature_179 (1 reqs)"]}''')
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
json.dump(res,open("out/trace-partners.json","w"),indent=1,default=str); print("WROTE",len(res))
