import csv,io,sys,zipfile
d=sys.argv[1]
def rows(z):
    zf=zipfile.ZipFile(z); n=[x for x in zf.namelist() if x.lower().endswith('.csv')][0]
    with zf.open(n) as f: yield from csv.DictReader(io.TextIOWrapper(f,encoding='latin-1'))
kid=set(); old=set(); ssi={}; 
for r in rows(d+'/csv_pva.zip'):
    s=r['SERIALNO']; a=int(r['AGEP'])
    if a<6: kid.add(s)
    if a>=60: old.add(s)
    if a>=18 and a<60 and int(r['SSIP'] or 0)>0: ssi[s]=1
H=[]
cols=None
for r in rows(d+'/csv_hva.zip'):
    if cols is None:
        cols=[c for c in r if c.startswith('ELE')]; print(cols)
    s=r['SERIALNO']
    if s in ssi and r['TYPEHUGQ']=='1' and int(r['WGTP'] or 0)>0:
        H.append((int(r['WGTP']),r.get('ELEP',''),r.get('ELEFP',''),s in kid or s in old,int(r['NP']),int(r['ADJHSG'])/1e6))
print('households with an SSI recipient 18-59:',len(H),sum(h[0] for h in H))
for lab,S in (('all',H),('no one 60+ or under 6',[h for h in H if not h[3]])):
    W=sum(h[0] for h in S); print(lab,len(S),W)
    from collections import Counter
    c=Counter()
    for h in S: c[h[2]]+=h[0]
    print(' ELEFP',dict(c))
    B=[(h[0],float(h[1])) for h in S if h[1] not in('','bb','bbbb') and h[2]=='3']
    if not B: B=[(h[0],float(h[1])) for h in S if h[1] and float(h[1])>2]
    w=sum(b[0] for b in B); print(' with own bill',len(B),w)
    for t in (50,60.83,91.25,121.67,150,182.5,365): print('  monthly bill >=',t, round(sum(b[0] for b in B if b[1]>=t)/w,4))
    print('  mean',round(sum(a*b for a,b in B)/w,2))
