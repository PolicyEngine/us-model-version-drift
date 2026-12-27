"""Random New York parents with employer care benefits above $5,000, children aged 0 to 16: state plus city income tax before and after a change, against the 2021 instructions."""
import json, os, pathlib, random, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]

def git(*a):
    return subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()

r = random.Random(1314521)
rows = [
    dict(k="named: ages 8, 14, 16", w=28000, b=10500, s=0, kids=[8, 14, 16], bill=12000, city=False),
    dict(k="named: ages 8, 15", w=25000, b=10500, s=0, kids=[8, 15], bill=12000, city=False),
    dict(k="named: ages 5, 8, 11", w=30500, b=10500, s=0, kids=[5, 8, 11], bill=12000, city=False),
]
while len(rows) < 603:
    joint = r.random() < 0.5
    kids = [r.randint(0, 16) for _ in range(r.choices([1, 2, 3], [45, 40, 15])[0])]
    w, s = r.randrange(15000, 90000), r.randrange(12000, 70000) if joint else 0
    b = r.choice([5500, 6000, 7500, 9000, 10500])
    if min(kids) > 12 or b > w - b or (joint and b > s):
        continue
    rows.append(dict(k="joint" if joint else "one parent", w=w, b=b, s=s, kids=kids, bill=r.randrange(10500, 18000), city=r.random() < 0.4))

CALC = '''
import json, sys
from policyengine_us import Simulation
rows = json.load(open(sys.argv[1])); out = []
for at in range(0, len(rows), 67):
    part = rows[at:at + 67]; P, T, H = {}, {}, {}
    for i, h in enumerate(part):
        m = [f"p{i}"]
        P[m[0]] = dict(age=35, employment_income=h["w"], dependent_care_employer_benefits=h["b"])
        if h["s"]:
            m.append(f"s{i}"); P[m[1]] = dict(age=35, employment_income=h["s"])
        for j, a in enumerate(h["kids"]):
            m.append(f"c{i}_{j}"); P[m[-1]] = dict(age=a, is_tax_unit_dependent=True)
        T[f"t{i}"] = dict(members=m, dependent_care_assistance_qualified_expenses=h["bill"], tax_unit_childcare_expenses=h["bill"])
        H[f"h{i}"] = dict(members=m, state_code="NY", in_nyc=h["city"])
    year = lambda d: {k: (v if k == "members" else {"2021": v}) for k, v in d.items()}
    E = lambda x: {k: year(v) for k, v in x.items()}
    S = Simulation(situation=dict(people=E(P), tax_units=E(T), households=E(H)))
    names = ["ny_income_tax", "nyc_income_tax", "ny_ctc", "ny_additional_ctc", "eitc_earned_income", "adjusted_gross_income", "ny_recomputed_federal_agi", "ny_cdcc"]
    got = {n: [float(x) for x in S.calculate(n, 2021)] for n in names}
    assert all(len(v) == len(part) for v in got.values())
    out += [{n: got[n][i] for n in names} for i in range(len(part))]
json.dump(out, open(sys.argv[2], "w"))
'''

def run(tag):
    a, b = f"/tmp/rows.json", f"/tmp/{tag}.json"
    json.dump(rows, open(a, "w"))
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['x', {a!r}, {b!r}]\n" + CALC
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
    return json.load(open(b))

subprocess.run(["git", "init", "-q", TREE], check=True)
git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base"))
git("checkout", "-q", "FETCH_HEAD")
base = run("base")
git("apply", "--index", str(F / "change.patch"))
print("tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
head = run("head")

res = []
for h, m, n in zip(rows, base, head):
    x = n["ny_recomputed_federal_agi"] - n["adjusted_gross_income"]; agi = n["ny_recomputed_federal_agi"]
    c, q = len(h["kids"]), sum(a >= 4 for a in h["kids"])
    over = max(0, agi - (110000 if h["s"] else 75000)); steps = -(-over // 1000)
    top = max(0, 1000 * c - 50 * steps)
    law = 0.0
    if q:  # IT-213: refundable part with earned income plus A-022 (Worksheet C line 4a), 33 percent, share of children aged 4 or more
        now_fed = n["ny_ctc"] / 0.33 / (q / c)
        law = max(0.33 * min(top, now_fed + 0.15 * x) * q / c, n["ny_ctc"])
    match = 1 if agi < 10000 else 0.75 if agi < 25000 else 0.5 if agi < 50000 else 0.25
    extra = law * match if law * match >= 25 else 0
    gap = law + extra - n["ny_ctc"] - n["ny_additional_ctc"]
    was, now = (d["ny_income_tax"] + d["nyc_income_tax"] for d in (m, n)); right = now - gap
    res.append(dict(h, was=was, now=now, right=right, gap=gap, gain=abs(was - right) - abs(now - right), moved=abs(now - was) > 0.01))

def count(name, part):
    mv = [z for z in part if z["moved"]]; near = [z["gain"] for z in mv if z["gain"] > 1]; far = [-z["gain"] for z in mv if z["gain"] < -1]
    print(f"{name}: {len(part)} households, {len(mv)} move, {len(near)} nearer (sum {sum(near):.0f}, most {max(near, default=0):.2f}), {len(far)} further (sum {sum(far):.0f}, most {max(far, default=0):.2f}), {len(mv) - len(near) - len(far)} within a dollar, {sum(z['gap'] > 1 for z in part)} with the older child credit gap")

for z in res[:3]:
    print(z["k"], {k: round(z[k], 2) for k in ("was", "now", "right", "gain")})
D = res[3:]
count("ALL RANDOM", D)
count("one parent", [z for z in D if not z["s"]]); count("joint", [z for z in D if z["s"]])
for c in (1, 2, 3): count(f"{c} children", [z for z in D if len(z["kids"]) == c])
count("wages under 35,000", [z for z in D if z["w"] + z["s"] < 35000]); count("wages 35,000 or more", [z for z in D if z["w"] + z["s"] >= 35000])
print("FURTHER ROWS")
for z in sorted((z for z in D if z["moved"] and z["gain"] < -1), key=lambda z: z["gain"])[:40]:
    print(z["k"], z["w"], z["s"], z["b"], z["kids"], "city" if z["city"] else "", *(round(z[k], 2) for k in ("was", "now", "right", "gain")))
z = max(D, key=lambda z: z["gain"]); print("MOST NEARER", z)
