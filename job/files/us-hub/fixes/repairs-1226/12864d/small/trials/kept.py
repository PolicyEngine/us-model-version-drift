"""The recorded homes that no entry settles, from the entries alone: how often every reading gives one other award than main's, and the largest difference. (All of them have main's amount at the new commit: run 52080427086.)"""
import collections, os, re, sys
import yaml, calc as k
src = open(os.environ["TALLY"]).read(); C = collections.Counter; exec(src[src.index("def facts"):src.index("def lawful")])
L = getattr(yaml, "CSafeLoader", yaml.SafeLoader); K = C(); Z = collections.defaultdict(list)
for s in re.split(r"(?m)^(?=- name: )", open(os.environ["RECORDED"]).read()):
    m = re.match(r"- name: (count|mine|more|kinds|open|carer|last) 202[67]", s)
    if not m: continue
    y, H = k.parse(yaml.load(s, L)[0])
    for h in H:
        kd = kind(y, h, "new")
        if not kd: continue
        K[kd] += 1; w = k.main_award(y, h); R = k.readings(y, h); v = {x[1] for x in R.values()} if R else {None}
        if None in w: K["not worked out"] += 1; continue
        if len(v) == 1 and None not in v and sum(w) not in v: Z[kd].append((abs(sum(w) - min(v)), sum(w), min(v), y, line(h)))
print("kept", dict(K)); every = [a for z in Z.values() for a in z]; print("every reading gives one other award", len(every), "too much", sum(a[1] > a[2] for a in every), "too little", sum(a[1] < a[2] for a in every), "largest", max(a[0] for a in every))
for kd, z in Z.items(): z.sort(reverse=True); print(kd, len(z), "too much", sum(a[1] > a[2] for a in z), "too little", sum(a[1] < a[2] for a in z)); [print("   ", *a) for a in z[:2]]
