"""Arithmetic only: 300 made-up Connecticut families, grant by the formula before, the formula after, and the published schedule with the six-month limit of C.G.S. 17b-112(d)(2)."""
import random, math, collections
from fractions import Fraction as F
rng=random.Random(11375); H=[]
for i in range(300):
    n=rng.randint(2,8); en=rng.choice([False,True]); up=3200+1000*n if en else 700+250*n
    H.append((n,en,rng.randint(0,up),rng.choice([False,True])))
G={2024:(15060,5380),2025:(15650,5500),2026:(15960,5680)}
ann=lambda y,n:G[y][0]+G[y][1]*(n-1)
def old(n,en,w,ho,y,m,strict=False):
    f=F(ann(y if m>=10 else y-1,n),12); need=F(55,100)*f; p=F(73,100)*need
    if en:
        if w>F(230,100)*f: return 0
    elif (max(w-90,0)>=need if strict else max(w-90,0)>need): return 0
    p=p*F(92,100) if ho else p
    return p*F(8,10) if w>=F(171,100)*f else p
def new(n,en,w,ho,y,m):
    if (y,m)<(2025,3): return old(n,en,w,ho,y,m,True)
    f=math.ceil(F(ann(y if m>=3 else y-1,n),12)); need=math.ceil(F(55*f,100)); p=math.ceil(F(73*need,100))
    if en:
        if w>math.ceil(F(230*f,100)): return 0
    elif max(w-90,0)>=need: return 0
    p=p*92//100 if ho else p
    return F(8*p,10) if w>=math.ceil(F(171*f,100)) else F(p)
def line(n,y,m):
    return F(ann(y if m>=10 else y-1,n),12) if (y,m)<(2025,3) else math.ceil(F(ann(y if m>=3 else y-1,n),12))
def law(n,en,w,ho,y,first):
    """first = the month of this year in which pay first exceeds the poverty line (1), or 0 = more than six months ago"""
    t=0
    for m in range(1,13):
        g=new(n,en,w,ho,y,m)
        if en and w>line(n,y,m) and not (first and m<first+6): g=0
        t+=g
    return t
kinds=lambda n,en,w,y:"applicant" if not en else "enrolled, at most 100%" if w<=line(n,y,3) else "enrolled, over 100% to 230%" if w<=math.ceil(F(230,100)*line(n,y,3)) else "enrolled, over 230%"
for y in (2025,2026):
    for label,first in (("no limit, as the run counted",None),("limit from January",1),("limit already used up",0)):
        c=collections.Counter(); big=collections.defaultdict(lambda:(0,None)); tot=collections.Counter()
        for h in H:
            n,en,w,ho=h
            M=sum(old(*h,y,m) for m in range(1,13)); N=sum(new(*h,y,m) for m in range(1,13)); L=N if first is None else law(*h,y,first)
            k=kinds(n,en,w,y); a,b=abs(M-L),abs(N-L)
            r="same grant" if abs(M-N)<F(1,100) else "nearer" if b<a else "further" if b>a else "tie"
            c[k,r]+=1; tot[r]+=1; tot[r+" dollars"]+=float(abs(a-b)); d=float(abs(a-b))
            if d>big[k,r][0]: big[k,r]=(round(d,2),h+(round(float(M),2),round(float(N),2),round(float(L),2)))
        print(y,label,{k:round(v,0) for k,v in tot.items()})
        for k in sorted(c): print("   ",k,c[k],big[k])
for h,y in (((3,True,2500,False),2026),((3,True,4500,False),2026),((2,True,2000,False),2026),((3,True,3850,False),2026),((8,True,7941.99,False),2026),((8,True,7942,False),2026),((8,True,10681.99,False),2026)):
    h=(h[0],h[1],F(str(h[2])),h[3])
    print(h[0],float(h[2]),y,"before",round(float(sum(old(*h,y,m) for m in range(1,13))),2),"after",round(float(sum(new(*h,y,m) for m in range(1,13))),2),"law from January",float(law(*h,y,1)),"from March",float(law(*h,y,3)),"used up",float(law(*h,y,0)))
