"""speed_check.py on a GitHub runner: BASE and HEAD with the same households. Do all amounts agree, and how long does each side take? US + core hub, 30 December 2026."""
import json,os,pathlib,random,re,subprocess,sys,time
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(1,str(HERE))
import versions
CORE=next(p for p in sys.path if "/runtime/core-" in p); BASE,HEAD=os.environ["BASE"],os.environ["HEAD"]; SEED=int(os.environ.get("SEED","1"))
s=(HERE/"batch_parts.py").read_text(); exec(s)   # fetch, Child, MAIN, SUPPLEMENTS from slow_batch.py
start=time.time(); say=lambda *a: print(f"[{time.time()-start:5.0f} s]",*a,flush=True)
STATES="AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
def homes(n,seed,bills,mo=False):
    r=random.Random(seed); out=[]
    for i in range(n):
        st="MO" if mo else STATES[i%51]; kids=r.choice([1,1,2,3]) if bills or mo else r.choice([0,0,1,2]); pair=r.random()<0.4
        P=[{"age":r.randint(22,64),"employment_income_before_lsr":float(r.choice([0,3000,8000,15000,24000,36000,60000,120000]))} for _ in range(2 if pair else 1)]
        P+=[{"age":r.randint(0,14)} for _ in range(kids)]
        if mo:
            P[0]["age"]=r.randint(45,75)
            for a in P[:2 if pair else 1]: a["mo_tanf_is_non_parent_caretaker"]=r.random()<0.85
        g={"household":{"state_code":st}}
        if bills and kids and r.random()<0.8: g["spm_unit"]={"spm_unit_pre_subsidy_childcare_expenses":float(r.choice([1200,4800,9600,15600]))}
        if r.random()<0.3: g.setdefault("tax_unit",{})
        g={k:v for k,v in g.items() if v}; k=len(P)
        out.append({"people":P,"tax_unit":[list(range(k))],"marital_unit":[[0,1]]+[[j] for j in range(2,k)] if pair else [[j] for j in range(k)],"given":g})
    return out
trees={"old":"/w/base-tree","new":"/w/head-tree"}; fetch(trees["old"],BASE); fetch(trees["new"],HEAD); C={k:Child(t) for k,t in trees.items()}
for c in C.values(): c.ask(do="meta")
M={k:c.get()["ok"]["variables"] for k,c in C.items()}; say("loaded",{k:len(v) for k,v in M.items()})
OUTS=[n for n in MAIN if n in M["old"] and n in M["new"]]+["childcare_expenses","child_care_subsidies_above_provider_bills","mo_tanf","mo_tanf_non_parent_caretaker_included","mo_tanf_if_non_parent_caretaker_included","mo_tanf_if_non_parent_caretaker_excluded"]
slow=[b for b in json.loads((HERE/"slowhomes.json").read_text()) if b[0]=="changed_inputs"][0]
work=[("warm",2026,homes(3,99,True))]+[("the 31 homes of the slow group",slow[1],[h for _,h in slow[3]])]
work+=[(f"all states with bills {i}",y,homes(51,SEED*100+i,True)) for i,y in enumerate((2023,2025,2026,2027))]+[(f"all states without a bill {i}",y,homes(51,SEED*100+50+i,False)) for i,y in enumerate((2024,2026,2027))]
work+=[(f"Missouri caretakers {i}",y,homes(30,SEED*100+70+i,True,True)) for i,y in enumerate((2023,2026,2027))]+[(f"one home alone, no bill {i}",2026,homes(51,SEED*100+90,False)[i:i+1]) for i in (4,9,25,32,38,43)]
if os.environ.get("PART"): x,y=map(int,os.environ["PART"].split("/")); work=[w for i,w in enumerate(work) if i==0 or i%y==x]
bad=0; rows=[]
for k,(name,year,H) in enumerate(work):
    t,got={},{}
    for side in (("old","new") if k%2 else ("new","old")):
        a=time.time(); C[side].ask(do="run",homes=H,year=year,outputs=OUTS); r=C[side].get(); t[side]=time.time()-a; got[side]=r.get("ok") or {"ERR":r["error"][-1400:]}
    for side in ("old","new"):
        if "ERR" in got[side]: say("SIDE STOPS",side,name,year,got[side]["ERR"][-1400:])
    if any("ERR" in got[x] for x in ("old","new")):
        # which home stops, and does it stop on both sides
        for i,h in enumerate(H):
            z={}
            for side in ("old","new"):
                C[side].ask(do="run",homes=[h],year=year,outputs=OUTS); r=C[side].get(); z[side]=r.get("ok") or {"ERR":r["error"][-300:]}
            if z["old"]!=z["new"] or "ERR" in z["old"]: say("HOME",i,json.dumps(h)[:500],"old",z["old"].get("ERR"),"new",z["new"].get("ERR"),[n for n in z["old"] if z["old"][n]!=z["new"].get(n)][:5]); bad+=z["old"]!=z["new"]
        continue
    d=[n for n in got["old"] if got["old"][n]!=got["new"].get(n)]; e=[n for n,v in got["old"].items() if isinstance(v,str) and v.startswith("ERR")]
    inc=sum(sum(map(bool,row)) for n,v in got["new"].items() if n.startswith("mo_tanf_non_parent_caretaker_included") and not isinstance(v,str) for row in v)
    bad+=len(d); rows.append((name,year,len(H),round(t["old"],1),round(t["new"],1),len(d),len(e),inc)); say("ROW",*rows[-1])
    for n in d[:6]: say("DIFFERS",n,str([(i,p,q) for i,(p,q) in enumerate(zip(got["old"][n],got["new"][n])) if p!=q][:3] if not isinstance(got["old"][n],str) and not isinstance(got["new"].get(n),str) else (str(got["old"][n])[:200],str(got["new"].get(n))[:200])))
    for n in e[:3]: say("STOPS ON MAIN",n,str(got["old"][n])[:250])
say("RESULTS THAT DIFFER:",bad); out=pathlib.Path("out",os.environ.get("TAG","speed")); out.mkdir(parents=True,exist_ok=True); (out/"rows.json").write_text(json.dumps(rows))
