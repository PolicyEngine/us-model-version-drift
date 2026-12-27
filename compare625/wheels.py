"""Which installed files differ between the two versions of each package? Reads only the file lists and the files of the wheels.
    python wheels.py OUT.json"""
import hashlib, json, sys, zipfile, glob
r = {}
for name, a, b in (("policyengine", "6.25.2", "6.25.3"), ("policyengine_us", "2.2.3", "2.2.5")):
    z = [zipfile.ZipFile(glob.glob(f"wheels/{name}-{v}-*.whl")[0]) for v in (a, b)]
    f = [{n.replace(f"-{v}.", "-V."): hashlib.sha256(x.read(n)).hexdigest() for n in x.namelist()} for x, v in zip(z, (a, b))]
    d = {n: ("only " + a if n not in f[1] else "only " + b if n not in f[0] else "changed") for n in sorted(set(f[0]) | set(f[1])) if f[0].get(n) != f[1].get(n)}
    r[name] = {"files": [len(x) for x in f], "different": d}
    for n in d:
        if d[n] == "changed" and n.endswith((".py", ".yaml")) and "/tests/" not in n: r[name].setdefault("text", {})[n] = [x.read(n.replace("-V.", f"-{v}.")).decode() for x, v in zip(z, (a, b))]
    print(name, r[name]["files"], *[f"{k}: {v}" for k, v in d.items()], sep="\n  ")
json.dump(r, open(sys.argv[1], "w"), indent=1)
