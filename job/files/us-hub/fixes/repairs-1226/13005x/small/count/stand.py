"""Stand-ins for the model on main and at the new commit; the runs on GitHub prove them amount by amount."""
from hand import *
def enrolled_input(fams):   # an entry of one family sets the month for all; the latest month with an entry is carried forward
    months=sorted({m for f in fams for m in f['enrolled']}); table={}
    for i,f in enumerate(fams):
        row=[]
        for m in range(36):
            p=[x for x in months if x<=m]; row.append(bool(p) and f['enrolled'].get(p[-1],False))
        table[i]=row
    return table
def entries(fams):   # months with an entry of any family, and whether any family has true there
    return {m:any(f['enrolled'].get(m,False) for f in fams) for f0 in fams for m in f0['enrolled']}
def det(s,m,renews): return renewal(s,m) if renews else entry(s,m)
def amount(fam,m,ok,approvals):
    c=copay(fam['size'],fam['income'][m]); last=[x for x in approvals if m-12<x<=m]
    if last: c=min(c,copay(fam['size'],fam['income'][last[-1]]))
    return round(max(care(fam,m)-c,0),2) if ok else 0.0
def on_main(fam,en):
    s,inc,rec=fam['size'],fam['income'],sorted(fam['recorded']); out=[]
    for m in range(36):
        if m<FEB27: ok=inc[m]<=chart(s,m)
        else:
            within=refused=False
            for x in range(m-11,m+1):
                if x not in rec: continue
                if x==m: within=refused=False
                else: a=inc[x]<=det(s,x,en[x]); within,refused=a,not a
            ok=inc[m]<=(chart(s,m) if within else det(s,m,en[m] and not refused))
        out.append(amount(fam,m,ok,rec))
    return out
def at_new(fam,en,E):
    s,inc,rec=fam['size'],fam['income'],sorted(fam['recorded']); out=[]
    for m in range(36):
        if m<FEB27: ok=inc[m]<=chart(s,m)
        else:
            approved=refused=closed=False; last=-99
            for x in range(1,m+1):
                if approved and x in E and not E[x]: closed=True
                r12=approved and not closed and x-last==12 and x not in E
                inside=x not in rec and x-last<12
                approved=approved and inside; refused=refused and inside
                renews=(x in rec and r12) or (en[x] and not refused)
                if x==m: ok=inc[m]<=(chart(s,m) if approved else det(s,m,renews)); break
                if x in rec: approved=inc[x]<=det(s,x,renews); refused=not approved; closed=False; last=x
                if approved and inc[x]>chart(s,x): closed=True
        out.append(amount(fam,m,ok,rec))
    return out
