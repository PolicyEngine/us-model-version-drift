import csv,io,sys,zipfile
d=sys.argv[1]
def rows(z):
    zf=zipfile.ZipFile(z); n=[x for x in zf.namelist() if x.lower().endswith('.csv')][0]
    with zf.open(n) as f: yield from csv.DictReader(io.TextIOWrapper(f,encoding='latin-1'))
bad=set(); ssi=set()
for r in rows(d+'/csv_pva.zip'):
    s=r['SERIALNO']; a=int(r['AGEP'])
    if a<6 or a>=60: bad.add(s)
    if 18<=a<60 and int(r['SSIP'] or 0)>0: ssi.add(s)
B=[(int(r['WGTP']),float(r['ELEP'])) for r in rows(d+'/csv_hva.zip') if r['SERIALNO'] in ssi and r['SERIALNO'] not in bad and r['TYPEHUGQ']=='1' and r['ELEFP']=='3' and int(r['WGTP'] or 0)>0]
W=sum(b[0] for b in B); print(len(B),W)
AVG=148.77; F={5:145.87/AVG,6:185.25/AVG,7:228.05/AVG,8:219.74/AVG}
YR=sum((239.5,209.24,154.24,129.95,145.87,185.25,228.05,219.74,181.52,140.21,141.66,205.78))/AVG
C=365/12
def run(start,days_open,arrears=0):
    # day 0 = June 1. start = first day with SSI in window; end = Aug 15 = day 75
    end=76; N=61; closer=exact=0
    for i in range(N):
        ph=C*(i+.5)/N
        issues=[ph+C*k for k in range(-2,3)]
        for w,m in B:
            L=arrears*m
            for t in issues:
                if t<end and t>=0-C and (t>=start or (t+days_open>start)):
                    mo=5 if t<0 else 6 if t<30 else 7 if t<61 else 8
                    L+=m*F[mo]
            now=min(365,m*YR); L=min(365,L)
            if abs(now-L)<abs(L): closer+=w
            if L>=now-.005: exact+=w
    return closer/N/W, exact/N/W
for lab,st in (('SSI from June (as main)',14),('SSI from July',30),('SSI from August',61)):
    for o in (0,21): 
        for ar in (0,2):
            c,e=run(st,o,ar); print(lab,'bill open',o,'days, arrears months',ar,'nearer to law now %.3f (%.1f:1) exact %.3f'%(c,c/(1-c) if c<1 else 999,e))
