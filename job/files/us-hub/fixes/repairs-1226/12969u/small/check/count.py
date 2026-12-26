# my own calculation of the law (nothing from the builder's rules.py), compared with the amounts that the runs recorded
import json, re, datetime as dt, math, collections
from fractions import Fraction as F
C='../claims/'
LIM=[(dt.date(2021,7,1),135,540),(dt.date(2022,7,1),140,560),(dt.date(2023,7,1),147,589),(dt.date(2024,7,1),153,612),(dt.date(2025,7,1),159,637),(dt.date(2026,7,1),165,663)]
def lim(d):
    r=None
    for a,b,c in LIM:
        if a<=d: r=(b,c)
    return r
def wba(hc,d):
    lo,hi=lim(d); x=F(hc*425,1000000)   # cents x 4.25% in dollars
    return int(math.floor(max(lo,min(hi,x))))
def claim(x,d):
    """weekly amount, maximum (0 if refused)"""
    w=wba(x['h'],d); keep=not(x['prior'] or x['received']) or x['insured']>=8*w*100
    h,t,q=(x['h'],x['t'],x['q']) if keep else (x['lh'],x['lt'],x['lq'])
    w=wba(h,d)
    if h<=0 or q<2 or t<30*w*100 or (x['received'] and x['insured']<=0): return w,0
    return w,min(16*w,(t//100)//3 if t%100==0 else int(math.floor(F(t,300))))
def week(w,e):
    e=F(e,100)
    if e>=w: return 0
    return int(math.floor(w-max(0,e-F(w,4))))
def law(c):
    s=dt.date.fromisoformat(c['start']) if isinstance(c['start'],str) else c['start']
    w,mx=claim(c,s); wait=True; left=mx; n=0; out={}
    for y in sorted(c['out'],key=int):
        k,e=c['out'][y]; p=week(w,e) if mx else 0; tot=0
        for _ in range(k):
            if p==0: break
            if wait: wait=False; continue
            if n==16 or left<=0: break
            a=min(p,left); tot+=a; left-=a; n+=1
        out[int(y)]=tot
    return out
def mainamt(x,y):
    w,mx=claim(x,dt.date(y,1,1))
    return min(min(max((x['weeks'] or 0)-1,0),16)*week(w,x['earned']),mx) if mx else 0
def recorded(path,title):
    txt=open(path).read().split('- name: ')[1:]; res=collections.defaultdict(list)
    for b in txt:
        if not b.startswith(title): continue
        y=int(re.search(r'period: (\d+)',b).group(1)); o=b.split('  output:')[1]
        m=re.search(rf'      {y}: \[(.*?)\]',o); res[y]+= [float(v) for v in m.group(1).split(',')]
    return res
def table(rows):
    c=collections.Counter()
    for l,n,m in rows:
        c['both' if n==l==m else 'only now' if n==l else 'only main' if m==l else 'neither']+=1
        c['further']+=abs(n-l)>abs(m-l)
    return dict(c)
if __name__=='__main__':
    for f,title,mt in (('claims','Made-up claims',None),('blank-claims',"Last year's start day blank","Claims with last year's start day blank")):
        J=json.load(open(C+f+'.json')); now=recorded(C+'probe.final.yaml',title); mn=recorded(C+'probe.main.yaml',mt) if mt else None
        by=collections.defaultdict(list)
        for d in J: by[d['y']].append(d)
        rows=[]; bad=dict(law=0,main=0); D=[]
        for y,ds in by.items():
            assert len(now[y])==len(ds),(y,len(now[y]),len(ds))
            for i,d in enumerate(ds):
                l=law(d['c'])[y]; m=mainamt(d['e'][str(y)],y)
                bad['law']+= l!=d['law']
                if mn and mn[y][i]!=m: bad['main']+=1
                rows.append((l,now[y][i],m)); D.append((d,l,now[y][i],m))
        print(f,len(rows),table(rows),'my law differs from the recorded law:',bad['law'],'my main from the main run:',bad['main'])
        if mt:
            k=collections.Counter(); worst=0
            for d,l,n,m in D:
                y=d['y']; e=d['e']; a,b=e[str(y-1)],e[str(y)]
                same=all(a[q]==b[q] for q in ('h','t','q','prior','received','insured')); days=-b['day']; fit=(a['weeks'] or 0)<=math.ceil(days/7)
                g=('same claim' if not d['older'] else 'older, same entries' if same else 'older, other entries')+(', weeks fit' if fit else ', weeks cannot fit')
                k[g,'claims']+=1; k[g,'only main']+= m==l!=n; k[g,'only now']+= n==l!=m; f_=abs(n-l)-abs(m-l); k[g,'further']+=f_>0; k[g,'nearer']+=f_<0
                k[g,'most further']=max(k[g,'most further'],f_)
            for g in sorted({x[0] for x in k}): print('  ',g,{q:k[g,q] for q in ('claims','only now','only main','nearer','further','most further')})
