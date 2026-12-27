"""The awards by the manuals (tables typed from the PDFs), apart from the model."""
import itertools, re, math
from decimal import Decimal as D
def tab(s): return [int(x.replace(',','')) for x in s.split()]
T={2027:dict(low=tab("4,329 5,661 6,993 8,325 9,657 10,990 11,239 11,489 11,739 11,989"),mid=tab("6,494 8,492 10,490 12,488 14,486 16,485 16,859 17,234 17,609 17,983"),lim=tab("34,635 45,292 55,950 66,607 77,263 87,921 89,919 91,917 93,915 95,914"),pts=(9,5,2),el=(125,100,50),gas=1,ele=1),
   2026:dict(low=tab("4,194 5,485 6,775 8,066 9,357 10,647 10,889 11,131 11,373 11,615"),mid=tab("6,291 8,227 10,163 12,099 14,035 15,971 16,334 16,697 17,060 17,423"),lim=tab("33,556 43,882 54,207 64,533 74,857 85,183 87,119 89,055 90,991 92,927"),pts=(9,5,2),el=(125,100,50),gas=1,ele=1)}
BULK=('PROPANE','FUEL_OIL','WOOD','COAL','OTHER')
DW={'SINGLE_FAMILY':3,'MOBILE_HOME':2,'MULTI_UNIT':1}
AWAY=['is_incarcerated','is_in_medicaid_facility','is_in_residential_care_facility','ssi_lives_in_medical_treatment_facility']
NQ=('UNDOCUMENTED','DACA','TPS')
def months(v,y):
    """value(s) of a monthly entry -> 12 booleans; a month without an entry repeats the last one given"""
    if isinstance(v,dict):
        r=[];last=None
        ks={str(k)[:7]:x for k,x in v.items()}
        for m in range(1,13):
            k=f'{y}-{m:02d}'
            if k in ks: last=ks[k]
            r.append(last)
        first=next(x for x in r if x is not None)
        return [bool(first if x is None else x) for x in r]
    return [bool(v)]*12
def qual(p): return p.get('immigration_status','CITIZEN') not in NQ
def d(x): return D(str(x or 0))

T[2025]=dict(low=tab("4,029 5,269 6,509 7,749 8,989 10,229 10,461 10,694 10,926 11,158"),mid=tab("6,044 7,904 9,764 11,623 13,483 15,343 15,692 16,041 16,389 16,738"),lim=tab("32,236 42,156 52,075 61,994 71,913 81,832 83,692 85,552 87,411 89,271"),pts=(6,4,2),el=(100,75,50),gas=0,ele=0)
BILL=dict(NATURAL_GAS='gas_expense',ELECTRICITY='pre_subsidy_electricity_expense',PROPANE='bottled_gas_expense',WOOD='wood_expense',FUEL_OIL='fuel_oil_expense',KEROSENE='fuel_oil_expense',COAL='coal_expense',OTHER='other_heating_fuel_expense')
EARN=['employment_income','self_employment_income','survivor_benefits','unemployment_compensation','pension_income','veterans_benefits']
def ssi_year(p):
    s=p.get('ssi',0); return sum(d(x) for x in s.values()) if isinstance(s,dict) else d(s)
def money(p,stipend_out):
    o=D(0)
    student=p.get('is_in_secondary_school') or (p.get('is_full_time_college_student') and p['age']<=23)
    if p['age']>=18 and not (p.get('is_tax_unit_dependent') and student):
        o=sum((max(d(p.get(s)),D(0)) for s in EARN),D(0))
        if stipend_out: o-=min(d(p.get('qualified_medicaid_waiver_payments')),d(p.get('employment_income')))
    ss=sum((d(p.get(k)) for k in ('social_security','social_security_retirement','social_security_disability','social_security_survivors')),D(0))
    o+=max(ss-d(p.get('medicare_part_b_premium')),D(0))+ssi_year(p)-max(d(p.get('child_support_expense')),D(0))
    return o
def vulnerable(p,y):
    return (p['age']>=60 or p['age']<=5 or bool(p.get('is_veteran')) or bool(p.get('is_military')) or d(p.get('social_security_disability'))>0
        or bool(p.get('receives_ssi')) or ssi_year(p)>0 or bool(p.get('is_disabled') and p.get('receives_medicaid')) or (y<=2026 and preg(p)>0))
def preg(p): return int(p.get('current_pregnancies') or bool(p.get('is_pregnant')))
def award(y,members,units,stipend_out=False):
    """one household: `members` count, `units` are the SPM units that can bring a bill"""
    t=T[y]
    if not any(qual(p) for p in members): return 0
    size=sum(qual(p) for p in members)+(sum(preg(p) for p in members) if y<=2026 else 0)
    if size>10: return None
    inc=max(sum((money(p,stipend_out) for p in members),D(0)),D(0)); i=size-1
    if inc>t['lim'][i]: return 0
    b=0 if inc/4<=t['low'][i] else 1 if inc/4<=t['mid'][i] else 2
    v=2*any(vulnerable(p,y) for p in members); dw=min(DW[u['dw']] for u in units)
    H=[]
    for k,u in enumerate(units):
        if u['hir']:
            if u['rent']>=12: H.append((0,D(0),-k,u))
        elif u['heat']>0 and u['fuel'] in BULK+('NATURAL_GAS','ELECTRICITY'): H.append((1,u['heat'],-k,u))
    heat=0
    if H:
        u=max(H,key=lambda c:c[:3])[3]
        heat=25*(2+v) if u['hir'] else 25*(t['pts'][b]+dw+(6 if u['fuel'] in BULK else t['gas'])+v)
    el=max([0]+[50 if u['rent']>=12 else 0 for u in units if u['eir']]+[t['el'][b] for u in units if not u['eir'] and u['elec']>0])
    return heat+el
def parse(c):
    y=int(str(c['period'])[:4]); I=c['input']; pe=I['people']; su=I['spm_units']; hh=I['households']
    of={p:k for k in su for p in su[k]['members']}; names=list(su); homes=[]
    for h in hh.values():
        us=[]; pay=h.get('tenant_pays_utilities',True)
        for k in dict.fromkeys(of[p] for p in h['members']):
            u=su[k]; f=u.get('heating_type','NONE'); P=[pe[p] for p in u['members']]
            us.append(dict(ix=names.index(k),people=P,fuel=f,heat=d(u.get(BILL.get(f,'-'),0)),elec=d(u.get('pre_subsidy_electricity_expense',0)),dw=u.get('in_eap_dwelling_type','SINGLE_FAMILY'),
                hir=bool(u.get('heat_expense_included_in_rent')) or not pay,eir=not pay,rent=sum((d(p.get('rent')) for p in P),D(0))))
        homes.append(dict(state=h.get('state_code'),units=us))
    return y,homes
def main_award(y,h): return [award(y,u['people'],[u]) if any(p['age']>=18 for p in u['people']) else 0 for u in h['units']]
AW5=AWAY+['in_out_of_home_care_facility']
NEW=True
def secondary_unit(u): return all(p.get('is_in_secondary_school') and not qual(p) for p in u['people'])
def student_unit(u):
    """everyone in the unit can be an exchange student: not qualified, and in secondary school or full-time at a college and nobody's dependent"""
    if not NEW: return secondary_unit(u) or college_unit(u)
    return all(not qual(p) and (p.get('is_in_secondary_school') or (p.get('is_full_time_college_student') and not p.get('is_tax_unit_dependent'))) for p in u['people'])
def college_unit(u):
    """a full-time college student alone in the unit, not qualified, nobody's dependent, no bill for heat or electricity"""
    p=u['people'][0]
    return len(u['people'])==1 and bool(p.get('is_full_time_college_student')) and not qual(p) and not p.get('is_tax_unit_dependent') and u['heat']==0 and u['elec']==0
def readings(y,h):
    """Every reading that the entries allow, as {name: lawful award of the home}. One name: the entries settle the home."""
    U=h['units']; every=[(p,i) for i,u in enumerate(U) for p in u['people']]
    ful=lambda p,f: all(months(p.get(f,False),y)); som=lambda p,f: any(months(p.get(f,False),y))
    ex=[student_unit(u) for u in U]
    st={}
    for p,i in every:
        if p['age']>=18:
            a=[f for f in AW5 if p.get(f)]
            if any(ful(p,f) for f in a): st[id(p)]={'out'}
            elif any(som(p,f) for f in a): st[id(p)]={'in','out'}
            elif som(p,'is_in_foster_care'): st[id(p)]={'in','out'}
            else: st[id(p)]={'in'}
        else: st[id(p)]={'out'} if ful(p,'is_in_foster_care') else {'in','out'} if som(p,'is_in_foster_care') else {'in'}
        if ex[i] and st[id(p)]=={'in'}: st[id(p)]={'in','out'}
    care=lambda p: p['age']>=60 or p.get('is_disabled') or d(p.get('social_security_disability'))>0 or ssi_year(p)>0 or p.get('receives_ssi')
    amb=[id(p) for p,i in every if len(st[id(p)])>1]; res={}
    # a possible stipend: an adult earner without the waiver entry who lives with someone who needs care (same unit too: the older error)
    stip=[id(p) for p,i in every if p['age']>=18 and 'in' in st[id(p)] and (d(p.get('employment_income'))>0 or d(p.get('self_employment_income'))>0) and not d(p.get('qualified_medicaid_waiver_payments'))>0 and any(care(q) and j!=i and 'in' in st[id(q)] for q,j in every)]
    if len(amb)+len(stip)>8: return None
    for c in itertools.product(('in','out'),repeat=len(amb)):
        w=dict(zip(amb,c)); mem=[p for p,i in every if (w.get(id(p)) or next(iter(st[id(p)])))=='in']
        if not any(p['age']>=18 for p in mem): res[c]=('nobody',None); continue
        for s in itertools.product((0,1),repeat=len(stip)):
            z=dict(zip(stip,s)); mm=[dict(p,employment_income=0,self_employment_income=0) if z.get(id(p)) else p for p in mem]
            un=[u for i,u in enumerate(U) if not (ex[i] and all(w.get(id(p))=='out' for p in u['people']))]
            res[c+s]=('',award(y,mm,un,True))
    return res
