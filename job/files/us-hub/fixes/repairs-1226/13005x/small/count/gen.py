"""Makes the families, works out the lawful amounts by hand and what main and the new commit pay, writes the YAML cases and the count."""
import collections, json, random, sys
sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from stand import *
R=random.Random(20261226)
# HHS (ASPE): share of spells still open after 1, 2, ... 23 months, 32 states, FY 2012 (figure 1), and Oklahoma's new spells by months since the last one (table 2)
OPEN=[93,83,74,66,60,54,49,45,41,37,34,30,27,25,23,22,21,19,18,17,16,15,14]
GAPS=[(1,1,16),(2,5,20),(6,11,11),(12,23,8),(24,35,4),(99,99,41)]
def spell():
    x=R.random()*100
    for k,o in enumerate(OPEN,1):
        if x>o: return k
    return 24+R.randrange(24)
def gap():
    a,b,_=R.choices(GAPS,[g[2] for g in GAPS])[0]; return R.randint(a,b)
def income(s):
    e,n,c,e8,n8=entry(s,13),renewal(s,13),chart(s,13),entry(s,24),renewal(s,24)
    kind=R.choice(['low','edge','edge8','mid','mid','mid','top','high','high','cap','over'])
    near=R.choice([-50,-2,-1,0,1,2,50])
    return {'low':R.randint(r(e*.6),e),'edge':e+near,'edge8':R.choice([e8,n8])+near,'mid':R.randint(e+1,n),'top':n+near,'high':R.randint(n+1,c),'cap':R.choice([c,chart(s,0)])+near,'over':R.randint(c+1,r(c*1.2))}[kind]
def family(kind):
    s=R.randint(2,10); a=R.choice([2,3])
    kids=[a] if s<5 else [a,R.choice([2,3])]
    return dict(kind=kind,size=s,kids=kids,days=R.choice([16,20]),style=R.choice('AAABC'),income=[income(s)]*36,events={},recorded=[],enrolled={},steady=False)
def change(f,m,to=None):   # from month m on, another income
    x=to if to is not None else income(f['size']); f['income']=f['income'][:m]+[x]*(36-m)
def record(f,m,true=None):
    if m<36:
        f['recorded'].append(m)
        if true is not None: f['enrolled'][m]=true
def history(f,t0,habit):
    apply_at=t0
    while apply_at<36:
        f['events'][apply_at]='apply'; record(f,apply_at,False if habit else None); left=apply_at+spell(); last=apply_at
        while last+12<left and last+12<36:
            last+=12; f['events'][last]='renew'
            if R.random()<.85: record(f,last,True if habit else None)
            else: f['steady']=True
        if left>=36: return
        # The state closes a case within the 12 months for reasons that the entries show (income over the chart limit is the
        # group below), or because the family asks. After its own closure the family can come back until the 12 months end
        # without a new application (OAC 340:40-9-2(f)(7) and (g)), so it keeps its limit until then.
        end=last+12; back=left+gap()
        if back<end:
            if R.random()<.3 and not f['steady']: record(f,back); f['kept']='came back, recorded'
            if end<36: f['events'][end]='leave'
            return
        if back==left+1 and back==end:              # closed for up to 30 days and back in the renewal month: still a renewal
            f['events'][end]='renew'; record(f,end,True if habit else None); return
        if back!=end and end<36: f['events'][end]='leave'
        apply_at=back
fams=[]
for _ in range(500): f=family('new, nothing entered'); fams.append(f); R.random()<.3 and change(f,R.randint(1,30))
for _ in range(100):
    f=family('enrolled, nothing entered'); t=R.randint(0,11); f['events']={t:'apply',t+12:'renew',t+24:'renew'}; fams.append(f)
for _ in range(2500):
    # how a simulation uses ok_ccs_enrolled. A: nobody enters it. B: some families enter it in every recorded month, the others never do.
    # C: families enter true once, in 2026, as the documentation on main allows ("keeps its value").
    f=family('approved and recorded'); history(f,R.randint(0,23),f['style']=='B' and R.random()<.4)
    if f['style']=='C' and min(f['recorded'])<12: f['enrolled'][min(f['recorded'])]=True
    if not f['steady'] and R.random()<.35: change(f,R.randint(min(f['recorded'])+1,35))
    fams.append(f)
for _ in range(300):
    f=family('over the 85% limit for a time'); t=R.randint(0,14); o=t+R.randint(1,11); n=R.randint(1,3); s=f['size']
    f['events'][t]='apply'; record(f,t); back=n==1 and R.random()<.5
    f['income']=[x if not o<=m<o+n else chart(s,m)+R.randint(1,900) for m,x in enumerate(f['income'])]
    if o+n>t+12 and not back: t2=o+n+R.randint(0,3)
    else: t2=t+12 if back or R.random()<.7 else t+R.randint(n+(o-t),n+(o-t)+12)
    if not back: f['events'][o]='leave'
    if t2<36: f['events'][t2]='renew' if back else 'apply'; record(f,t2)
    fams.append(f)
for _ in range(60):
    f=family('renews a month late'); t=R.randint(0,20); f['events']={t:'apply',t+13:'renew'}; record(f,t); record(f,t+13); fams.append(f)
for _ in range(60):
    f=family('assets entered for a whole year'); y=R.choice([0,12]); f['recorded']=list(range(y,y+12))
    if R.random()<.5: f['events']={y:'apply',**({y+12:'renew'} if y+12<36 else {}),**({24:'renew'} if y==0 else {})}
    fams.append(f)
for f in fams: f['events']={m:e for m,e in f['events'].items() if e and m<36}; f['recorded']=sorted(set(f['recorded']))
R.shuffle(fams)
groups=[[f] for f in fams if f['style']=='B' and f['enrolled']][:40]; alone=[id(f) for g in groups for f in g]
for style in 'ABC':
    rest=[f for f in fams if f['style']==style and id(f) not in alone]; groups+= [rest[i:i+100] for i in range(0,len(rest),100)]
month=lambda m: f'{2026+m//12}-{m%12+1:02d}'
def num(x): return str(int(x)) if x==int(x) else f'{x:.2f}'.rstrip('0')
SEEN={'main':{},'new':{}}
def case(name,g,values,which):
    L=[f'- name: {name}','  period: 2027-02','  absolute_error_margin: 0.01','  input:','    people:']
    yr=lambda v:'{2026: %s, 2027: %s, 2028: %s}'%(v if isinstance(v,tuple) else (v,)*3)
    first=SEEN[which]
    def person(pid,key,body): L.append(f'      {pid}: '+(f'*{key}' if key in first else f'&{key} '+body)); first[key]=1
    units=[]
    for i,f in enumerate(g):
        ids=[f'f{i}_a']; person(ids[0],'adult','{age: %s, weekly_hours_worked_before_lsr: %s, employment_income: %s}'%(yr((35,36,37)),yr(40),yr(42000)))
        for j,a in enumerate(f['kids']):
            ids.append(f'f{i}_c{j}'); person(ids[-1],f"kid_{a}_{f['days']}",'{age: %s, ok_ccs_star_level: {2026-01: STAR_3}, childcare_hours_per_day: %s, childcare_attending_days_per_month: %s}'%(yr((a,a+1,a+2)),yr(8),yr(f['days'])))
        n=f['size']-len(ids)
        if n>0: ids.append(f'f{i}_b'); person(ids[-1],'adult','')
        for j in range(n-1): ids.append(f'f{i}_o{j}'); person(ids[-1],'other','{age: %s}'%yr((8,9,10)))
        assert len(ids)==f['size']; units.append(ids)
    L.append('    spm_units:')
    for i,(f,ids) in enumerate(zip(g,units)):
        L.append(f"      s{i}:\n        members: [{', '.join(ids)}]\n        spm_unit_pre_subsidy_childcare_expenses: {yr(36000)}")
        L.append('        ok_ccs_countable_income: {'+', '.join(f'{month(m)}: {x}' for m,x in enumerate(f['income']))+'}')
        if f['recorded']: L.append('        ok_ccs_certified_assets: {'+', '.join(f'{month(m)}: 0' for m in f['recorded'])+'}')
        if f['enrolled']: L.append('        ok_ccs_enrolled: {'+', '.join(f'{month(m)}: {str(v).lower()}' for m,v in sorted(f['enrolled'].items()))+'}')
    L.append('    tax_units:'); L+=[f"      t{i}: {{members: [{', '.join(ids)}]}}" for i,ids in enumerate(units)]
    L.append('    households:'); L+=[f"      h{i}: {{members: [{', '.join(ids)}], state_code: {yr('OK')}}}" for i,ids in enumerate(units)]
    L+=['  output:','    ok_ccs:']; L+=[f"      {month(m)}: [{', '.join(num(v[m]) for v in values)}]" for m in range(36)]
    return '\n'.join(L)+'\n'
main_y=[];new_y=[]; k=0
for gi,g in enumerate(groups):
    en=enrolled_input(g); E=entries(g)
    for i,f in enumerate(g): f['law']=lawful(f); f['main']=on_main(f,en[i]); f['new']=at_new(f,en[i],E); f['id']=(gi,i); f['alone']=len(g)==1
    main_y.append(case(f'Count {gi}, {len(g)} families',g,[f['main'] for f in g],'main')); new_y.append(case(f'Count {gi}, {len(g)} families',g,[f['new'] for f in g],'new'))
json.dump([{k:v for k,v in f.items()} for f in fams],open(OUT+'families.json','w'))
open(OUT+'count_main.yaml','w').write('\n'.join(main_y)); open(OUT+'count_new.yaml','w').write('\n'.join(new_y))
print(len(fams),'families',len(groups),'cases')
