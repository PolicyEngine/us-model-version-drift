import sys, gc
sys.path.insert(0, "/w/us-hub/fixes/branch-release-1221/ws/out/scripts")
import numpy as np, time
from situations import three_generations, ny_tuition, CASES
from policyengine_core.simulations import Simulation as Core
from policyengine_us import Simulation
import policyengine_core
print("core", policyengine_core.__file__)
t=time.time()
sim = Simulation(situation=three_generations("VA"))
print("built", time.time()-t)
made=[]
orig=Core.get_branch
def rec(self, name="branch", clone_system=False):
    known = name == self.branch_name or name in self.branches
    b=orig(self,name,clone_system)
    if not known: made.append((self,name,b))
    return b
Core.get_branch=rec
t=time.time()
print(sim.calculate("household_net_income",2026), time.time()-t)
for parent,name,b in made:
    print(parent.branch_name, "->", name, "still registered" if parent.branches.get(name) is b else "REMOVED")
removed=[b for p,n,b in made if p.branches.get(n) is not b]
def kinds(v,depth=0):
    if isinstance(v,np.ndarray): return 1
    if depth>4: return 0
    if isinstance(v,dict): return sum(kinds(x,depth+1) for x in v.values())+sum(kinds(x,depth+1) for x in v.keys())
    if isinstance(v,(list,tuple,set,frozenset)): return sum(kinds(x,depth+1) for x in v)
    return 0
for b in removed[:2]+removed[-1:]:
    print("=====", b.branch_name)
    for k,v in sorted(b.__dict__.items()):
        shared = b.parent_branch.__dict__.get(k) is v
        print("  ", k, type(v).__name__, "arrays:",kinds(v), "same object as parent's" if shared else "", len(v) if hasattr(v,"__len__") and not hasattr(v,"entity") else "")
b=removed[0]
for key,pop in b.populations.items():
    pp=b.parent_branch.populations[key]
    print(key, {k:(type(v).__name__, pp.__dict__.get(k) is v) for k,v in pop.__dict__.items()})
