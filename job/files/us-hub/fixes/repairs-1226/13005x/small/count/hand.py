"""Lawful amounts by hand rules, from the state's chart (src/c-4.txt), notice and rules; no model code or parameter is read.
Months run from 0 (January 2026) to 35 (December 2028)."""
import math, re
import pathlib
HERE=str(pathlib.Path(__file__).resolve().parent)+'/'
OUT='/w/count-out/'
SHARE={2:.68,3:.84,4:1.0,5:1.16,6:1.32,7:1.35,8:1.38,9:1.41,10:1.44}   # 45 CFR 96.85(b)
MEDIAN={2025:93937, 2026:96528, 2028:98881.51}   # federal fiscal years 2026 and 2027; 2028 is the model's projection
FEB27=13
def r(x): return math.floor(x+.5)
def printed():   # limits and copayments printed on page 2 of Appendix C-4, October 1, 2026
    t=open(HERE+'chart.txt').read().split('Schedule of Family Share Copayments')[1]
    out={}
    for half,sizes in zip(re.split(r'Family size - 6 ',t),((1,2,3,4,5),(6,7,8,9,10))):
        cols={s:[] for s in sizes}
        for line in half.splitlines():
            cells=re.findall(r'\$([\d,]+)\s*[-,]\s*\$([\d,]+)\s+\$(\d+)',line)
            if len(cells)==5:
                for s,(a,b,c) in zip(sizes,cells): cols[s].append((int(a.replace(',','')),int(b.replace(',','')),int(c)))
        out.update(cols)
    return out
CHART=printed(); assert all(len(v)>=11 for v in CHART.values()),{k:len(v) for k,v in CHART.items()}
LIMIT27={s:CHART[s][-1][1] for s in CHART}
for s in SHARE: assert LIMIT27[s]==r(MEDIAN[2026]*SHARE[s]*.85/12),s   # the printed limits are 85% of the median
def chart(s,m): return r(MEDIAN[2025]*SHARE[s]*.85/12) if m<9 else LIMIT27[s]
def median(m): return MEDIAN[2025] if m<9 else MEDIAN[2026] if m<24 else MEDIAN[2028]
def entry(s,m): return chart(s,m) if m<FEB27 else r(median(m)*SHARE[s]*.55/12)
def renewal(s,m): return chart(s,m) if m<FEB27 else r(median(m)*SHARE[s]*.70/12)
def copay(s,income):
    for a,b,c in CHART[s]:
        if a<=income<=b: return c
    return CHART[s][-1][2]
def rate(age): return {2:33.6,3:31.5,4:31.5,5:22.8}[age]   # Appendix C-4-B, three-star center, full time
def care(fam,m): return sum(rate(a+m//12) for a in fam['kids'])*fam['days']
def lawful(fam):
    """Walk the family's true history. events[m] is one of: apply (a new application), renew, reopen (no new application), leave (the case
    closes). A family that is not enrolled is taken to ask as a new family each month, as the model does."""
    s,inc=fam['size'],fam['income']; enrolled=False; fixed=None; out=[]
    for m in range(36):
        ev=fam['events'].get(m)
        if ev=='leave': enrolled=False; 
        if ev=='reopen': enrolled=fixed is not None
        if ev in('apply','renew'):
            ok=inc[m]<=(renewal(s,m) if ev=='renew' and enrolled else entry(s,m))
            enrolled=ok; fixed=copay(s,inc[m]) if ok else None
            pays=ok; c=fixed
        elif enrolled: pays=inc[m]<=chart(s,m); c=min(fixed,copay(s,inc[m]))
        else: pays=inc[m]<=entry(s,m); c=copay(s,inc[m])
        out.append(round(max(care(fam,m)-c,0),2) if pays else 0.0)
    return out
