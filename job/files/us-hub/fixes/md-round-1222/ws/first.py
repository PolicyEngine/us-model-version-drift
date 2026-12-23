# Wages first, then the smaller amounts, as the model adds them. Also the $1,350 dependents' test, from random splits.
import numpy as np
f=np.float32; N=200000; r=np.random.default_rng(5)
def add(c):
    t=np.zeros(len(c),f)
    for j in range(c.shape[1]): t=(t+(c[:,j]/100).astype(f)).astype(f)
    return t
def show(name,lev,make):
    L=f(lev/100); out=[]
    for o,n in ((-1,"cent under"),(0,"at"),(1,"cent over")):
        t=add(make(lev+o)); out.append("%s main %.2f now %.2f"%(n,100*np.mean((t>L)!=(o>0)),100*np.mean((np.round(t-L,2)>0)!=(o>0))))
    print(lev/100,name,"|"," | ".join(out),flush=True)
def wage(k,cap):
    def make(level):
        small=r.integers(1,cap*100+1,(N,k-1)); return np.concatenate([(level-small.sum(1))[:,None],small],1)
    return make
def split(k):
    def make(level):
        cut=np.sort(r.integers(1,level,(N,k-1)),axis=1); return np.diff(np.concatenate([np.zeros((N,1),int),cut,np.full((N,1),level)],1),axis=1)
    return make
for lev in (1575000,2362500,3150000,3310000,3790000):
    for k in (2,3,4,5,8): show(f"wage and {k-1} amounts to $100",lev,wage(k,100))
    for k in (3,5): show(f"wage and {k-1} amounts to $1,000",lev,wage(k,1000))
for k in (2,3,5): show(f"{k} random parts",135000,split(k))
print("RESULT good")
