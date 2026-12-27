"""The recorded claims at the new commit, with two separate hand calculations: own.py (the check's, + new_f) and rules.py (the builder's, version final). python3 -I -B count.py"""
import sys, pathlib, json, collections
H=pathlib.Path(__file__).parent; sys.path.insert(0,str(H)); import own, rules
def tally(R,title,keep=None):
    C=collections.Counter(); W=0; X=None; low=0
    for y,e,l in R:
        m=float(own.main_(e,y)); a=float(own.new_f(e,y)); b=float(rules.model(e,y,"final")); o=None
        if all((q.get("weeks") is not None) for q in e.values()): o=float(own.new_(e,y))
        C["hand calculations differ"]+=abs(a-b)>.005; C["mains differ"]+=abs(m-float(rules.model(e,y,"main")))>.005
        ok=lambda v:abs(v-l)<.005; C["claims"]+=1
        C["both" if ok(m) and ok(a) else "only now" if ok(a) else "only main" if ok(m) else "neither"]+=1
        d=abs(a-l)-abs(m-l); C["further"]+=d>.005; C["nearer"]+=d<-.005; low=max(low,l-a)
        if o is not None: C["moved since 6164a23b"]+=abs(o-a)>.005; C["lost since"]+=ok(o) and not ok(a); C["won since"]+=ok(a) and not ok(o)
        if d>W: W=d; X=(y,e,"main",m,"now",a,"law",l)
        if keep is not None: keep.append((y,e,a,m,l))
    print(title,dict(C),"most further",round(W,2),"most too little",round(low,2)); 
    if X: print("   ",X)
    return C
def load(f): return [(r[0],{int(q):dict(x) for q,x in r[1].items()},r[2],r[4] if len(r)>4 else "") for r in json.load(open(H/f))]
A=load("r6451.json"); B=load("r13452.json")
if __name__=="__main__":
    tally([r[:3] for r in A],"6,451"); tally([r[:3] for r in B],"13,452"); tally([r[:3] for r in A+B],"19,903")
    for k in sorted({r[3] for r in B}): tally([r[:3] for r in B if r[3]==k],"   13,452: "+k)
