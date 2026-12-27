# My own arithmetic from the guides (Tables A1-C6), the printed 1040 tables and the 1040 instructions. Exact fractions.
from fractions import Fraction as F
import re
BR={2022:{'S':[10275,41775,89075,170050],'J':[20550,83550,178150,340100],'H':[14650,55900,89050,170050]},
    2023:{'S':[11000,44725,95375,182100],'J':[22000,89450,190750,364200],'H':[15700,59850,95350,182100]},
    2024:{'S':[11600,47150,100525,191950],'J':[23200,94300,201050,383900],'H':[16550,63100,100500,191950]}}
RT=[F(10,100),F(12,100),F(22,100),F(24,100)]
SD={2022:{'S':12950,'J':25900,'H':19400},2023:{'S':13850,'J':27700,'H':20800},2024:{'S':14600,'J':29200,'H':21900}}
def rates(x,y,s):
    t=F(0);lo=0
    for r,hi in zip(RT,BR[y][s]):
        t+=r*max(F(0),min(F(x),hi)-lo);lo=hi
    return t
rnd=lambda v:int(F(v)+F(1,2)) if v>=0 else -int(-F(v)+F(1,2))
PR={}
import json,os
ROWS={y:{int(k):v for k,v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),f'table{y}.json'))).items()} for y in (2022,2023,2024)}
def printed(x,y,s):
    if x>=100000: return rnd(rates(x,y,s))
    if x<5: return 0
    w=25 if x<3000 else 50; lo=int(F(x)//w)*w
    return dict(zip('SJMH',ROWS[y][lo]))[s]
IPA={2024:dict(A={2:27600,3:34350,4:42430,5:50060,6:58560},B={0:17310,1:27750},M={3:54580,4:67400,5:79530,6:93010},U={2:51960,3:64700}),
     2025:dict(A={2:28530,3:35510,4:43870},B={0:17890,1:28690},M={3:56430,4:69670},U={2:53710,3:66880}),
     2026:dict(A={2:29190,3:36330,4:44880},B={0:18310,1:29350},M={3:57730,4:71280},U={2:54950,3:68430})}
EEA={2024:4730,2025:4890,2026:5000}
T={2024:[(20600,0,22),(25800,4532,25),(31000,5832,29),(36300,7340,34),(41500,9142,40),(None,11222,47)],
   2025:[(21300,0,22),(26700,4686,25),(32000,6036,29),(37500,7573,34),(42900,9443,40),(None,11603,47)],
   2026:[(21800,0,22),(27300,4796,25),(32800,6171,29),(38400,7766,34),(43900,9670,40),(None,11870,47)]}
def schedule(a,y):
    if a<0: return max(-1500,rnd(F(22,100)*a))
    lo=0
    for top,b,r in T[y]:
        if top is None or a<=top: return rnd(b+F(r,100)*(a-lo))
        lo=top
def award(wages,y,f,status,size,credit,mode,married=0):
    """mode 'c': a return in cents; 'd': in whole dollars"""
    ty=y-2; w=F(str(wages)); lines=rnd(w) if mode=='d' else w
    tx=max(F(0),lines-SD[ty][status]); line16=printed(tx,ty,status); tax=max(0,line16-credit); agi=rnd(lines)
    e=lines; pay=(rnd(F(145,10000)*e),rnd(F(62,1000)*e)); eea=min(rnd(F(35,100)*e),EEA[y])
    if f=='B' and not married: eea=0
    ipa=IPA[y][{'A':'A','B':'B','C':'M' if married else 'U'}[f]][married if f=='B' else size]
    av=agi-tax-sum(pay)-ipa-eea
    sai=rnd(F(av,2)) if f=='B' else schedule(av,y)
    a=5*rnd(F(7395-max(sai,0),5)); a=a if a>=740 and sai<7395 else 0
    return dict(taxable=float(tx),line16=line16,tax=tax,rates=float(rates(tx,ty,status)),pay=pay,ipa=ipa,eea=eea,available=av,sai=sai,award=a)
FPG={2022:(13590,4720),2023:(14580,5140),2024:(15060,5380)}
MT={2024:[(18900,22),(23800,25),(28600,29),(33500,34),(38400,40),(None,47)],2025:[(20600,22),(25800,25),(31000,29),(36300,34),(41500,40),(None,47)],2026:[(20600,22),(25800,25),(31000,29),(36300,34),(41500,40),(None,47)]}
def mainsched(a,y):
    if a<0: return max(F(-1500),F(22,100)*a)
    t=F(0);lo=0
    for top,r in MT[y]:
        hi=top if top else 10**9
        t+=F(r,100)*max(0,min(a,hi)-lo); lo=hi
    return t
LOW={('A',0):325,('A',1):275,('C',0):400,('C',1):350,('B',0):275,('B',1):275}
def three(w,i,y,f,st,size,credit,married):
    """wages w, interest i -> awards: main, return in cents, return in whole dollars"""
    ty=y-2; res=[]
    fpg=FPG[ty][0]+FPG[ty][1]*(size-1); floor=F(LOW[f,married],100)*fpg
    ipa=IPA[y][{'A':'A','B':'B','C':'M' if married else 'U'}[f]][married if f=='B' else size]
    def low(a,agi): return a if a>=740 else (740 if agi<=floor else 0)
    # main
    agi=w+i; tx=max(F(0),agi-SD[ty][st]); tax=max(F(0),rates(tx,ty,st)-credit); pay=w*F(765,10000); eea=min(F(35,100)*w,EEA[y]) if not(f=='B' and not married) else 0
    av=agi-tax-pay-ipa-eea; sai=av/2 if f=='B' else mainsched(av,y); res.append(low(5*rnd((7395-max(sai,0))/5) if sai<7395 else 0,agi))
    taxes=[]
    for mode in 'cd':
        W,I=(w,i) if mode=='c' else (F(rnd(w)),F(rnd(i))); agi=W+I; tx=max(F(0),agi-SD[ty][st]); l16=printed(tx,ty,st); taxes.append(l16); tax=max(0,l16-credit)
        pay=rnd(F(145,10000)*W)+rnd(F(62,1000)*W); eea=min(rnd(F(35,100)*W),EEA[y]) if not(f=='B' and not married) else 0
        av=rnd(agi)-tax-pay-ipa-eea; sai=rnd(F(av,2)) if f=='B' else schedule(av,y); res.append(low(5*rnd(F(7395-max(sai,0),5)) if sai<7395 else 0,agi))
    return res,taxes

import random,collections
r=random.Random(122713)
for t in ((F('51841.25'),F('703.32'),2024,'B','J',2,0,1),(F(51841),F(703),2024,'B','J',2,0,1),(F('103766.15'),F('232.73'),2024,'C','H',2,2000,0),(F(103766),F(233),2024,'C','H',2,2000,0),(F('32846.60'),F(0),2024,'B','S',1,0,0)):
    print('known:',float(t[0]),float(t[1]),'main, cents, whole dollars',three(*t))
for name,y,f,st,size,cr,m,lo,hi in (('couple, 2024-25',2024,'B','J',2,0,1,51300,53100),('couple, 2025-26',2025,'B','J',2,0,1,53300,54900),('parent of one child, 2024-25',2024,'C','H',2,2000,0,102000,104800),('dependent student with two parents, 2026-27',2026,'A','J',3,500,1,80500,82500)):
    c=collections.Counter(); big=collections.Counter(); further=collections.Counter(); most=0
    for k in range(60000):
        w=F(r.randrange(lo*100,hi*100),100); i=F(r.randrange(1000,90000),100)
        (main,cents,whole),t=three(w,i,y,f,st,size,cr,m); new=cents if t[0]==t[1] else main
        for tag,law in (('cents',cents),('whole',whole)):
            k2='both' if main==law==new else 'now' if new==law else 'main' if main==law else 'neither'
            c[tag,k2]+=1
            if abs(new-law)>5 or abs(main-law)>5: big[tag,k2]+=1
            if abs(new-law)>abs(main-law): further[tag]+=1; most=max(most,abs(new-law))
    print(name)
    for tag in ('cents','whole'):
        print('  returns in',tag,{k:c[tag,k] for k in ('both','now','main','neither')},'| where one is more than $5 off',{k:big[tag,k] for k in ('both','now','main','neither')},'| further from the law',further[tag])
    print('  most, where further:',most)
print('DONE')
