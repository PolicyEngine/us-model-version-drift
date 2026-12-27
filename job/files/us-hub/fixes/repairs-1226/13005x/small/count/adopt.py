"""300 families with a child adopted from foster care: lawful amounts by hand, stand-ins for main and the new commit, YAML cases.
Law: OAC 340:40-7-12(6)(D), 340:40-9-2(f)(3)(D), 340:40-3-1(a)(1)(D). Months 0 (January 2026) to 35."""
import collections, json, random, sys
sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent)); import hand
from hand import OUT
from hand import chart,entry,renewal,copay,r
RATE={2:33.6,3:31.5,4:31.5,5:22.8,6:22.8,7:18.8}   # Appendix C-4-B page 4 of 5, three-star center, full time
R=random.Random(20261227)
def income(s):
    e,n,c=entry(s,13),renewal(s,13),chart(s,13); near=R.choice([-50,-1,0,1,50])
    k=R.choice(['low','edge','mid','mid','mid','mid','top','high','high','over'])
    x={'low':R.randint(r(e*.6),e),'edge':e+near,'mid':R.randint(e+1,n),'top':n+near,'high':R.randint(n+1,chart(s,0)),'over':R.randint(c+1,r(c*1.15))}[k]
    return x if not chart(s,0)<x<=c else c+1
def make():
    f=dict(size=R.randint(2,7),age=R.choices([5,4,3],[6,3,1])[0],sib=None,days=R.choice([16,20]),style=R.choices(['renewal month','after the case closes','sixth year'],[6,3,1])[0],enrolled={})
    if f['size']>2 and R.random()<.5: f['sib']=R.choice([2,3])
    x=income(f['size']); f['income']=[x]*36; t=R.randint(0,23)
    # what happens: the family stays (most), or leaves at the end of a 12-month period and applies again k months later (k=0: in that very month)
    f['t']=t; f['gap']=R.choices([None,0,R.randint(1,9)],[80,6,14])[0]
    if R.random()<.35:
        m=R.randint(t+1,35); x2=income(f['size']); f['income']=[x]*m+[x2]*(36-m)
    f['speaks']=R.random()<.1    # this family enters ok_ccs_enrolled in every recorded month
    return f
def adopted_age(f,m): return f['age']+m//12
def kids(f,m): return [adopted_age(f,m)]+([f['sib']+m//12] if f['sib'] else [])
def care(f,ages): return sum(RATE[a] for a in ages)*f['days']
def law(f):
    """Walks the true history, and writes the entries that this family makes: recorded months, exemption by month, ok_ccs_enrolled."""
    s=f['size']; inc=f['income']; rec=[]; en={}; ex=[adopted_age(f,m)<=5 for m in range(36)]; out=[]
    exempt=False    # the adopted child's care is open with no income test
    ends=None       # last month of that care after the renewal at which the exemption ended
    on=False        # care is open on the family's income: the other child, or all children once the exemption has ended
    fixed=None; determination={f['t']:'apply'}; left=False; log={}
    for m in range(36):
        x=inc[m]; young=adopted_age(f,m)<=5; what=determination.get(m); a_kid,rest=kids(f,m)[0],kids(f,m)[1:]
        if what=='due':         # the end of a 12-month period
            if f['gap'] is not None and not left:
                left=True; exempt=on=False; what=None; back=m+f['gap']
                if back==m: what='apply'
                elif back<36: determination[back]='apply'
            else: what='renew'
        if what=='apply':
            exempt=young; tested=rest if young else kids(f,m); on=bool(tested) and x<=entry(s,m); fixed=copay(s,x) if on else None
            log[m]='apply'; rec.append(m); en[m]=False
            if exempt or on: determination[m+12]='due'
        elif what=='renew':
            if exempt and not young:       # the exemption ends at this renewal
                if on:                      # the other child's case is open on income: the adopted child is added to it
                    on=x<=renewal(s,m); fixed=copay(s,x) if on else None; exempt=False
                    if not on: exempt=True; ends=m+1; f['lapse']=m
                    log[m]='renews, exemption ended'; rec.append(m); en[m]=True; determination[m+12]='due'
                    if not on:
                        determination.pop(m+12)
                        if f['style']=='after the case closes': rec.pop(); en.pop(m)   # as the documentation says: the renewal month is not recorded
                else:                       # a new application is required; the old case closes at the end of the next month
                    ends=m+1; log[m]='applies again, exemption ended'
                    k=m+2 if f['style']=='after the case closes' else m
                    f['lapse']=m
                    if k==m: on=x<=entry(s,m); fixed=copay(s,x) if on else None; rec.append(m); en[m]=False; determination[m+12]='due' if on else None
                    else: determination[k]='apply'
                if f['style']=='renewal month' or on:
                    for q in range(12*(m//12),36): ex[q]=ex[q] or q<m
                elif f['style']=='after the case closes':
                    for q in range(12*(m//12),36): ex[q]=ex[q] or q<=m+1
            else:
                on=(x<=(renewal(s,m) if on else entry(s,m))) and (bool(rest) or not exempt); fixed=copay(s,x) if on else None
                log[m]='renews'; rec.append(m); en[m]=True
                if exempt or on: determination[m+12]='due'
        elif on and x>chart(s,m): on=False
        # amounts
        free=exempt or (young and not on)          # a family that is not enrolled asks as a new family each month, as in the model
        if free:
            if rest and (on or x<=entry(s,m)):
                c=min(fixed,copay(s,x)) if on else copay(s,x); pay=max(care(f,[a_kid]+rest)-c,0)
            else: pay=care(f,[a_kid])
            if exempt and ends is not None and not rest and what!='apply': pay=care(f,[a_kid])
        elif on or x<=entry(s,m):
            c=min(fixed,copay(s,x)) if on else copay(s,x); pay=max(care(f,kids(f,m))-c,0)
        else: pay=0.0
        out.append(round(pay,2))
        if exempt and ends==m: exempt=False; ends=None
    # a child exempt in the first months of the year it turned six stays exempt until the renewal, and the family enters it unless its style is the sixth year
    if f['style']!='sixth year' and 'lapse' not in f:
        for m in range(36):
            d=[k for k,v in log.items() if k<=m]
            if adopted_age(f,m)>5 and d and m<d[-1]+12 and adopted_age(f,d[-1])<=5: ex[m]=True
    elif f['style']!='sixth year':
        for q in range(f['lapse']): ex[q]=ex[q] or any(k<=q<k+12 and adopted_age(f,k)<=5 for k in log)
    f['recorded']=sorted(set(rec)); f['exempt']=ex; f['log']=log
    if f['speaks']: f['enrolled']={m:v for m,v in en.items()}
    return out
def sched(f,m): return 0 if f['exempt'][m] and not f['sib'] else copay(f['size'],f['income'][m])
def amount(f,m,ok):
    last=[x for x in f['recorded'] if m-12<x<=m]; c=sched(f,m)
    if last: c=min(c,sched(f,last[-1]))
    return round(max(care(f,kids(f,m))-c,0),2) if ok else 0.0
def stand(f,new,lapse=True):
    s,inc,rec,ex,E=f['size'],f['income'],f['recorded'],f['exempt'],f['enrolled']; out=[]
    def enr(m):
        p=[k for k in sorted(E) if k<=m]; return bool(p) and E[p[-1]]
    det=lambda m,ren: renewal(s,m) if ren else entry(s,m)
    for m in range(36):
        approved=refused=closed=within=False; last=-99; ok=None
        if m<hand.FEB27: ok=inc[m]<=chart(s,m)
        else:
            for x in range(0 if new else m-11,m+1):
                if x<0: continue
                if new:
                    if approved and x in E and not E[x]: closed=True
                    due=approved and not closed and x-last==12 and x not in E and x in rec
                    if lapse and due and ex[last] and not ex[x] and not(f['sib'] and within): due=False
                else: due=False
                inside=x not in rec and x-last<12
                approved=approved and inside; refused=refused and inside
                ren=due or (enr(x) and not refused)
                if x==m: ok=inc[m]<=(chart(s,m) if approved else det(m,ren)); break
                if x in rec:
                    approved=ex[x] or inc[x]<=det(x,ren); refused=not approved; closed=False; last=x
                    within=inc[x]<=det(x,ren and (within or enr(x)))
                if approved and inc[x]>chart(s,x):
                    within=False
                    if not ex[x]: closed=True
        out.append(amount(f,m,ok or ex[m]))
    return out
month=lambda m: f'{2026+m//12}-{m%12+1:02d}'
num=lambda x: str(int(x)) if x==int(x) else f'{x:.2f}'.rstrip('0')
def case(name,g,key):
    yr=lambda v:'{2026: %s, 2027: %s, 2028: %s}'%(v if isinstance(v,tuple) else (v,)*3)
    P,U,units=[],[],[]
    for i,f in enumerate(g):
        ids=[f'f{i}_a',f'f{i}_c']; ch=lambda a:'age: %s, ok_ccs_star_level: {2026-01: STAR_3}, childcare_hours_per_day: %s, childcare_attending_days_per_month: %s'%(yr((a,a+1,a+2)),yr(8),yr(f['days']))
        P.append('      f%d_a: {age: %s, weekly_hours_worked_before_lsr: %s, employment_income: %s}'%(i,yr((35,36,37)),yr(40),yr(42000)))
        P.append(f"      f{i}_c: {{{ch(f['age'])}, ok_ccs_financial_exemption: {{"+', '.join(f"{month(m)}: {'ADOPTED_FROM_FOSTER_CARE' if e else 'NONE'}" for m,e in enumerate(f['exempt']))+'}}')
        if f['sib']: ids.append(f'f{i}_s'); P.append(f"      f{i}_s: {{{ch(f['sib'])}}}")
        n=f['size']-len(ids)
        if n>0: ids.append(f'f{i}_b'); P.append('      f%d_b: {age: %s, weekly_hours_worked_before_lsr: %s, employment_income: %s}'%(i,yr((35,36,37)),yr(40),yr(42000)))
        for j in range(n-1): ids.append(f'f{i}_o{j}'); P.append(f"      f{i}_o{j}: {{age: {yr((14,15,16))}}}")
        assert len(ids)==f['size']; units.append(ids)
        U.append(f"      s{i}:\n        members: [{', '.join(ids)}]\n        spm_unit_pre_subsidy_childcare_expenses: {yr(36000)}")
        U.append('        ok_ccs_countable_income: {'+', '.join(f'{month(m)}: {x}' for m,x in enumerate(f['income']))+'}')
        if f['recorded']: U.append('        ok_ccs_certified_assets: {'+', '.join(f'{month(m)}: 0' for m in f['recorded'])+'}')
        if f['enrolled']: U.append('        ok_ccs_enrolled: {'+', '.join(f'{month(m)}: {str(v).lower()}' for m,v in sorted(f['enrolled'].items()))+'}')
    L=[f'- name: {name}','  period: 2027-02','  absolute_error_margin: 0.01','  input:','    people:',*P,'    spm_units:',*U,'    tax_units:']
    L+=[f"      t{i}: {{members: [{', '.join(ids)}]}}" for i,ids in enumerate(units)]+['    households:']
    L+=[f"      h{i}: {{members: [{', '.join(ids)}], state_code: {yr('OK')}}}" for i,ids in enumerate(units)]
    L+=['  output:','    ok_ccs:']+[f"      {month(m)}: [{', '.join(num(f[key][m]) for f in g)}]" for m in range(36)]
    return '\n'.join(L)+'\n'
same=lambda a,b: all(abs(x-y)<.006 for x,y in zip(a,b))
if __name__=='__main__':
    F=[make() for _ in range(300)]
    for f in F: f['law']=law(f); f['main']=stand(f,False); f['new']=stand(f,True)
    groups=[[f] for f in F if f['speaks']]; rest=[f for f in F if not f['speaks']]; groups+=[rest[i:i+70] for i in range(0,len(rest),70)]
    for w in('main','new'): open(OUT+f'adopt_{w}.yaml','w').write('\n'.join(case(f'Adopted {i}, {len(g)} families',g,w) for i,g in enumerate(groups)))
    json.dump(F,open(OUT+'adopted.json','w'))
    def show(name,G):
        t=collections.Counter()
        for f in G: a,b=same(f['law'],f['main']),same(f['law'],f['new']); t['both' if a and b else 'now' if b else 'main' if a else 'neither']+=1
        worse=[f for f in G if any(abs(n-l)>abs(o-l)+.006 for n,o,l in zip(f['new'],f['main'],f['law']))]; better=[f for f in G if any(abs(n-l)<abs(o-l)-.006 for n,o,l in zip(f['new'],f['main'],f['law']))]
        print(f'{name:45}',len(G),*(t[k] for k in('both','now','main','neither')),'| moved',sum(not same(f['new'],f['main']) for f in G),'closer somewhere',len(better),'further somewhere',len(worse)); return worse,better
    w,b=show('all',F); print('the commit before moved further from the law:',sum(any(abs(n-l)>abs(o-l)+.006 for n,o,l in zip(stand(f,True,False),f['main'],f['law'])) for f in F))
    show('no other child in care',[f for f in F if not f['sib']]); show('another child in care',[f for f in F if f['sib']])
    show('exemption ends',[f for f in F if any('ended' in v for v in f['log'].values())])
    for f in w: print('FURTHER',{k:f[k] for k in('size','age','sib','style','gap','log','recorded','enrolled')},sorted(set(f['income'])),[round(sum(f['new'][12*y:12*y+12])-sum(f['law'][12*y:12*y+12]),2) for y in range(3)])
    for f in b[:12]: print('CLOSER',{k:f[k] for k in('size','age','sib','style','gap','log','recorded','enrolled')},sorted(set(f['income'])),same(f['law'],f['new']))
