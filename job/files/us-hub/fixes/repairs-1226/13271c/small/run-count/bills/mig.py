import csv,io,sys,zipfile
from collections import Counter,defaultdict
zf=zipfile.ZipFile(sys.argv[1]+'/csv_pva.zip'); n=[x for x in zf.namelist() if x.lower().endswith('.csv')][0]
home=defaultdict(list)
with zf.open(n) as f:
    for r in csv.DictReader(io.TextIOWrapper(f,encoding='latin-1')): home[r['SERIALNO']].append((int(r['AGEP']),int(r['SSIP'] or 0),int(r['PWGTP']),r['MIG'],r.get('MIGSP','')))
c=Counter(); rows=Counter()
for people in home.values():
    if any(a<19 for a,*_ in people): continue
    for a,s,w,m,sp in people:
        if 19<=a<65 and s>0:
            kind='same home' if m=='1' else 'abroad' if m=='2' else 'another home in Virginia' if sp.lstrip('0')=='51' else 'another state'
            c[kind]+=w; rows[kind]+=1
t=sum(c.values()); print('SSI recipients aged 19 to 64 in Virginia homes with nobody under 19, home a year ago:',sum(rows.values()),t)
for k in c: print('  ',k,rows[k],c[k],round(100*c[k]/t,2),'%')
away=c['another state']+c['abroad']; print('   lived in Virginia for each one who did not:',round((t-away)/away,1))
