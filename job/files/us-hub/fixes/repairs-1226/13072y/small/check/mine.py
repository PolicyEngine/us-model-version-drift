"""Homes that the description's count leaves out, on a GitHub runner: my own rule, my own lawful amount, the model at three commits, the new test file at the commit before, and small mutants."""
import collections, importlib, itertools, json, os, pathlib, random, re, subprocess, sys, time
sys.dont_write_bytecode = True
W = pathlib.Path('/w/us-hub/fixes/repairs-1226/13072y/small/check')
HH = 'AR GA IL KY MO'.split(); CH = 'CA IA KS MT NC ND NV OK SD TX UT VT WA WI WY'.split()
G, SD, GR, NT, MN = [0, 306, 562, 808, 1023, 1217, 1463, 1616, 1841], [0, 217, 217, 217, 229, 268, 308, 308, 308], [0, 1729, 2345, 2960, 3575, 4191, 4806, 5421, 6037], [0, 1330, 1804, 2277, 2750, 3224, 3697, 4170, 4644], 25
def snap(size, e, u):   # January 2027, federal limits; e and u are multiples of 5
    if not size or e + u > GR[size]: return 0
    net = max(0, e * 4 // 5 + u - SD[size])
    if net > NT[size]: return 0
    b = max(0, G[size] + (-net * 3 // 10)); return max(b, MN) if size <= 2 else b
# a home: st, A = adults (s FT/PT/-, h, e wages a month, u alimony a month, tu, mu, own ids), C = children (age, par true parents, ids, tu)
need = lambda a: a['s'] != '-' and a['h'] < 20
line = lambda h: [i for i, a in enumerate(h['A']) if need(a)]
def pay(h, ex):
    n = [i for i, a in enumerate(h['A']) if not need(a) or i in ex]; return snap(len(n) + len(h['C']), sum(h['A'][i]['e'] for i in n), sum(h['A'][i]['u'] for i in n))
alone = lambda h, i: not any(j != i and (b['tu'] == h['A'][i]['tu'] or b['mu'] == h['A'][i]['mu']) for j, b in enumerate(h['A']))
inc = lambda h, i: h['A'][i]['e'] + h['A'][i]['u']
home_ids = lambda h, q: [k - 1 for k in q['ids'] if 1 <= k <= len(h['A'])]
def before(h): L = line(h); return set() if not any(q['age'] < 6 for q in h['C']) else set(L[:1]) if h['st'] in ('GA', 'MO') else set(L)
def main(h): y = sum(q['age'] < 6 for q in h['C']); return set(line(h)[:min(1, y) if h['st'] in HH else y])
def match(own, kids_of):   # can every student in own have a child of their own? augmenting paths
    got = {}
    def put(i, seen):
        for k in kids_of[i]:
            if k in seen: continue
            seen.add(k)
            if k not in got or put(got[k], seen): got[k] = i; return True
        return False
    return all(put(i, set()) for i in own)
def new(h, adults_count=True):
    A, C, L = h['A'], h['C'], line(h); S, P = set(), set()
    for q in C:
        p = home_ids(h, q)
        if len(p) == 1 and 0 not in q['ids'] and p[0] in L and alone(h, p[0]):
            if q['age'] < 12 and A[p[0]]['s'] == 'FT': S.add(p[0])
            if q['age'] < 6: P.add(p[0])
    U = {p[0] for q in C for p in [home_ids(h, q)] if q['age'] < 12 and len(p) == 1 and 0 in q['ids'] and p[0] in L and A[p[0]]['s'] == 'FT' and alone(h, p[0])} - S if S | P else set()
    y = [k for k, q in enumerate(C) if q['age'] < 6]
    if not y: return S
    left = len(y)
    for i in S | U:
        mine = [q['age'] for q in C if q['age'] < 12 and home_ids(h, q) == [i]]
        left -= not any(a >= 6 for a in mine)
    T = [i for i in L if i not in S | U]
    spouse = lambda i: [j for j, b in enumerate(A) if j != i and b['mu'] == A[i]['mu']]
    kids_of = {i: [k for k in y if i in home_ids(h, C[k]) or (len(home_ids(h, C[k])) == 1 and i in spouse(home_ids(h, C[k])[0]))] for i in T}
    ids = any(any(q['ids']) for q in C) or (adults_count and any(any(a['ids']) for a in A)); couple = any(j in T for i in T for j in spouse(i))
    order = sorted(T, key=lambda i: (inc(h, i) if ids or couple else 0, i)); own = []
    for i in order:
        if kids_of[i] and match(own + [i], kids_of): own.append(i)
    cap = min(1, left) if h['st'] in HH else left
    return S | U | set((own + [i for i in order if i not in own])[:cap])
def law(h, georgia=False):
    """The description's lawful amount, my own search. georgia: a student who isn't the child's parent has no claim while a parent of the child lives there (Georgia, section 3245)."""
    A, C, L = h['A'], h['C'], line(h); best = None; opts = []; par = lambda q: q['par'] + [j for j, b in enumerate(A) if len(q['par']) == 1 and j != q['par'][0] and b['mu'] == A[q['par'][0]]['mu']]   # a stepparent is a parent
    for q in C:
        o = [None]
        if q['age'] < 12 and len(q['par']) == 1 and q['par'][0] in L and A[q['par'][0]]['s'] == 'FT' and alone(h, q['par'][0]): o.append((0, q['par'][0]))
        if q['age'] < 6: o += [(1, i) for i in L if not georgia or i in par(q)]
        opts.append(o)
    for pick in itertools.product(*opts):
        z = [x for x in pick if x]; got = {i for _, i in z}
        if len(got) < len(z) or (h['st'] in HH and sum(c for c, _ in z) > 1): continue
        key = (len(got), sum(1 for x, q in zip(pick, C) if x and x[1] in par(q)), pay(h, got))
        if best is None or key > best[0]: best = (key, got)
    return best[1]
def adult(r, i, s=None, u=.25):
    s = s or r.choices(['FT', 'PT', '-'], [55, 33, 12])[0]; hr = r.randint(25, 38) if s == '-' else r.choices([0, r.randint(5, 19), r.randint(20, 27)], [35, 57, 8])[0]
    return dict(s=s, h=hr, e=5 * round(hr * r.uniform(8, 21) * 52 / 60), u=5 * r.randint(20, 300) if r.random() < u else 0, tu=i, mu=i, ids=[0, 0])
kid = lambda r, lo, hi, par, ids, tu: dict(age=r.randint(lo, hi), par=sorted(par), ids=ids, tu=tu)
def draw(part, st, r):
    A, C = [], []
    if part == 'graph':   # two to four adults, one to four children, any parents, all ids
        A = [adult(r, i) for i in range(r.randint(2, 4))]
        if r.random() < .3: A[1]['mu'] = 0; A[1]['tu'] = r.choice([0, 1])
        for k in range(r.randint(1, 4)):
            par = r.sample(range(len(A)), r.choice([1, 1, 2])); par = par if len(par) == 1 or 1 not in par or A[1]['mu'] or 0 in par else par[:1]
            lo, hi = r.choice([(0, 5), (0, 5), (0, 5), (6, 11), (12, 14)]); C.append(kid(r, lo, hi, par, [par[0] + 1, par[1] + 1 if len(par) == 2 else 80 + k], par[0]))
    elif part in ('adult ids', 'mixed ids'):   # two unmarried students and a young child without ids; somebody else has ids
        A = [adult(r, 0, r.choice(['FT', 'PT'])), adult(r, 1, r.choice(['FT', 'PT']))]; w = r.choice(['couple', 'couple', 'one', 'one', 'both'])
        if w == 'both': C = [kid(r, 0, 5, [0], [0, 0], 0), kid(r, 0, 8, [1], [0, 0], r.choice([0, 1]))]
        else: p = [0, 1] if w == 'couple' else [r.choice([0, 1])]; C = [kid(r, 0, 5, p, [0, 0], r.choice(p))]
        if part == 'adult ids': A[r.choice([0, 1])]['ids'] = [95, 96]
        else: A.append(adult(r, 2, '-')); C.append(kid(r, 0, 14, [2], [3, 97], 2))
    elif part == 'Georgia':   # a full-time only parent of two or more children and a student relative
        st = 'GA'; A = [adult(r, 0, 'FT', .1), adult(r, 1, r.choice(['FT', 'PT']), .1)]; A[0]['h'] = min(A[0]['h'], 19); A[1]['h'] = min(A[1]['h'], 19)
        for a in A: a['e'] = 5 * round(a['h'] * r.uniform(8, 21) * 52 / 60)
        C = [kid(r, 0, 5, [0], [1, 81], 0)] + [kid(r, 0, 11, [0], [1, 81], 0) for _ in range(r.choice([1, 1, 2]))]
        if r.random() < .5: A.reverse(); [a.update(tu=i, mu=i) for i, a in enumerate(A)]; [q.update(par=[1], ids=[2, 81], tu=1) for q in C]
    else:   # a married couple and another student, no ids
        A = [adult(r, i, None if i else 'FT', 0) for i in range(3)]; a, b, c = r.sample(range(3), 3); A[b]['mu'] = A[b]['tu'] = a; w = r.choice(['relative', 'single'])
        C = [kid(r, 0, 5, [a, b], [0, 0], a)] + ([kid(r, 0, 9, [c], [0, 0], c)] if w == 'single' else [])
    return dict(part=part, st=st, A=A, C=C)
r = random.Random(1227); H = []
for part, n in (('graph', 1200), ('adult ids', 300), ('mixed ids', 400), ('Georgia', 200), ('couple and another adult, no ids', 400)):
    while n:
        h = draw(part, (HH + CH)[n % 20], r)
        if line(h): H.append(h); n -= 1
RULE = dict(before=before, main=main, now=new); SETS = {k: [f(h) for h in H] for k, f in RULE.items()}; SETS['law'] = [law(h) for h in H]; SETS['strict'] = [law(h, h['st'] == 'GA') for h in H]; SETS['children only'] = [new(h, False) for h in H]
AM = {k: [pay(h, x) for h, x in zip(H, v)] for k, v in SETS.items()}
def count(ix, a, b, l):
    z = collections.Counter(); z['homes'] = len(ix)
    for i in ix:
        x, y, w = AM[a][i], AM[b][i], AM[l][i]; p, q = abs(x - w), abs(y - w); z['moved'] += x != y; z['right in both'] += p == q == 0; z['come right'] += p == 0 < q; z['right only there'] += q == 0 < p; z['neither'] += p > 0 < q; z['further'] += p > q; z['step a year'] = max(z['step a year'], 12 * (p - q))
    return ' | '.join(f'{k} {z[k]}' for k in ('homes', 'moved', 'right in both', 'come right', 'right only there', 'neither', 'further', 'step a year'))
P = list(dict.fromkeys(h['part'] for h in H)); parts = {p: [i for i, h in enumerate(H) if h['part'] == p] for p in P}
parts['graph, wages only'] = [i for i in parts['graph'] if not any(a['u'] for a in H[i]['A'])]
for p, ix in parts.items():
    for l in ('law', 'strict') if p in ('Georgia', 'graph') else ('law',):
        for b in ('before', 'main'): print(f'{p} | {l} | now against {b} |', count(ix, 'now', b, l), flush=True)
        if 'ids' in p: print(f'{p} | list order kept where only adults have ids | against before |', count(ix, 'children only', 'before', l), '|| main |', count(ix, 'children only', 'main', l))
show = lambda h: (h['st'], [(a['s'], a['h'], a['e'], a['u'], a['tu'], a['mu']) for a in h['A']], [(q['age'], q['par'], q['ids'], q['tu']) for q in h['C']])
for p in ('graph', 'Georgia', 'adult ids', 'mixed ids'):
    l = 'strict' if p == 'Georgia' else 'law'
    bad = sorted((i for i in parts[p] if abs(AM['now'][i] - AM[l][i]) > min(abs(AM[b][i] - AM[l][i]) for b in ('main', 'before'))), key=lambda i: -abs(AM['now'][i] - AM[l][i])); print(f'\nfurther than main or before, {p}: {len(bad)}')
    for i in bad[:14 if p == 'graph' else 6]: print('  ', show(H[i]), {k: (AM[k][i], sorted(SETS[k][i])) for k in ('before', 'main', 'now', l)})
# ---------- households by hand
F, N = 'FT', 0
def ad(s='FT', h=0, y=0, alim=0, tu=None, mu=None, ids=(0, 0), age=30): return dict(s=s, h=h, y=y, al=alim, tu=tu, mu=mu, ids=list(ids), age=age)
E = lambda s='FT', **k: ad(s, 15, 23400, **k)
ROWS = [  # name, state, month, adults, children (age, id 1, id 2, return), by hand
 ('Iowa October 2026, unmarried parents, first 23,400, child 3', 'IA', '2026-10', [E(), ad()], [(3, 1, 2, 0)], 405), ('Iowa November 2026, the same', 'IA', '2026-11', [E(), ad()], [(3, 1, 2, 0)], 562),
 ('Indiana August 2026, married, joint return, no ids, first 23,400, child 3', 'IN', '2026-08', [E(tu=0, mu=0), ad(tu=0, mu=0)], [(3, 0, 0, 0)], 546), ('Indiana September 2026, the same', 'IN', '2026-09', [E(tu=0, mu=0), ad(tu=0, mu=0)], [(3, 0, 0, 0)], 379),
 ('Kansas, first a cent more a month (650.01, 650)', 'KS', '2025-06', [ad(h=10, y=7800.12), ad(h=10, y=7800)], [(3, 1, 2, 0)], 441), ('Kansas, the same wages', 'KS', '2025-06', [ad(h=10, y=7800), ad(h=10, y=7800)], [(3, 1, 2, 0)], 441), ('Kansas, first a cent less', 'KS', '2025-06', [ad(h=10, y=7799.88), ad(h=10, y=7800)], [(3, 1, 2, 0)], 441),
 ('Kansas, unmarried parents, child 5', 'KS', '2025-06', [E(), ad()], [(5, 1, 2, 0)], 536), ('Kansas, unmarried parents, child 6', 'KS', '2025-06', [E(), ad()], [(6, 1, 2, 0)], 292),
 ('Kansas, relative, part-time mother 23,400 of 2, single parent of 4', 'KS', '2025-06', [ad(), E('PT'), ad()], [(2, 2, 81, 1), (4, 3, 82, 2)], 572),
 ('Pennsylvania, unmarried parents, first 23,400, child 3 (no limit)', 'PA', '2025-06', [E(), ad()], [(3, 1, 2, 0)], 361), ('Washington, two unmarried students without ids, first 23,400, child 3', 'WA', '2025-06', [E(), ad()], [(3, 0, 0, 1)], 129),
 ('Georgia, relative listed second, single parent of 4 and 2', 'GA', '2025-06', [ad(), ad()], [(4, 1, 81, 0), (2, 1, 81, 0)], 768), ('Georgia, relative listed first, single parent of 8 and 3', 'GA', '2025-06', [ad(), ad()], [(8, 2, 81, 1), (3, 2, 81, 1)], 768), ('Georgia, relative with 23,400 listed second, single parent of 4 and 2', 'GA', '2025-06', [ad(), E()], [(4, 1, 81, 0), (2, 1, 81, 0)], 768),
 ('Missouri, relative listed second, single parent of 4 and 2', 'MO', '2025-06', [ad(), ad()], [(4, 1, 81, 0), (2, 1, 81, 0)], 975),
 ('Kansas, first wages 34,320 at 19 h, second alimony 34,200, children 3 8 9', 'KS', '2025-06', [ad(h=19, y=34320), ad(alim=34200)], [(3, 1, 2, 0), (8, 1, 2, 0), (9, 1, 2, 0)], 353), ('Kansas, the same listed the other way round', 'KS', '2025-06', [ad(alim=34200), ad(h=19, y=34320)], [(3, 1, 2, 0), (8, 1, 2, 0), (9, 1, 2, 0)], 353),
 ('Washington, first wages 34,320, second alimony 34,200, children 3 8 9', 'WA', '2025-06', [ad(h=19, y=34320), ad(alim=34200)], [(3, 1, 2, 0), (8, 1, 2, 0), (9, 1, 2, 0)], 353),
 ('Washington, first 23,400 with ids of own parents, second no job, child 3 without ids', 'WA', '2025-06', [E(ids=(95, 96)), ad()], [(3, 0, 0, 1)], 129), ('Kansas, married, joint, 7,800 and 7,200, no ids, child 3 on their return, relative no job', 'KS', '2025-06', [ad(h=10, y=7800, tu=0, mu=0), ad(h=10, y=7200, tu=0, mu=0), ad()], [(3, 0, 0, 0)], 453),
]
def sit(hs, plain):
    P_, M, FA, X, S, HO = {}, {}, {}, {}, {}, {}
    for k, h in enumerate(hs):
        n = len(h['A']); A = [f'h{k}a{i}' for i in range(n)]; C = [f'h{k}c{j}' for j in range(len(h['C']))]
        for i, a in enumerate(h['A']):
            p = P_[A[i]] = dict(person_id=i + 1, age=a.get('age', 30), parent_1_id=a['ids'][0], parent_2_id=a['ids'][1])
            if a['s'] != '-': p['is_full_time_college_student' if a['s'] == 'FT' else 'is_part_time_college_student'] = True
            y, al = a.get('y', 12 * a.get('e', 0)), a.get('al', 12 * a.get('u', 0))
            if a['h']: p.update(weekly_hours_worked_before_lsr=a['h'], employment_income_before_lsr=y)
            if al: p['alimony_income'] = al
        for j, q in enumerate(h['C']): P_[C[j]] = dict(person_id=n + j + 1, age=q['age'], parent_1_id=q['ids'][0], parent_2_id=q['ids'][1])
        tu = [i if a['tu'] is None else a['tu'] for i, a in enumerate(h['A'])]; mu = [i if a['mu'] is None else a['mu'] for i, a in enumerate(h['A'])]
        for u in sorted(set(mu)): M[f'm{k}_{u}'] = dict(members=[A[i] for i in range(n) if mu[i] == u])
        for c in C: M['m' + c] = dict(members=[c])
        for u in sorted(set(tu)): X[f't{k}_{u}'] = dict(members=[A[i] for i in range(n) if tu[i] == u] + [C[j] for j, q in enumerate(h['C']) if q['tu'] == u])
        assert sum(len(X[f't{k}_{u}']['members']) for u in set(tu)) == n + len(C), h
        FA[f'f{k}'] = dict(members=A + C); HO[f'h{k}'] = dict(members=A + C, state_code=h['st']); S[f's{k}'] = dict(members=A + C, tanf=0)
        if not plain: S[f's{k}'].update(meets_snap_categorical_eligibility={h['mo']: False}, snap_utility_allowance={h['mo']: 0})
    return dict(people=P_, marital_units=M, families=FA, tax_units=X, spm_units=S, households=HO)
for h in H:
    h['mo'] = '2027-01'; ret = {a['tu'] for a in h['A']}
    for q in h['C']: q['tu'] = q['tu'] if q['tu'] in ret else h['A'][q['tu']]['tu']
RW = [dict(name=n, st=s, mo=m, A=a, C=[dict(age=c[0], ids=[c[1], c[2]], tu=c[3]) for c in ch], hand=x) for n, s, m, a, ch, x in ROWS]
groups = [('2027-01', list(range(k, min(k + 700, len(H))))) for k in range(0, len(H), 700)]; months = sorted({h['mo'] for h in RW})
pathlib.Path('/w/in.json').write_text(json.dumps([dict(mo=m, sit=sit([H[i] for i in ix], False)) for m, ix in groups] + [dict(mo=m, sit=sit([h for h in RW if h['mo'] == m], True)) for m in months]))
CORE = next(p for p in sys.path if '/runtime/core-' in p); word = lambda n: (W / 'count' / n).read_text().split()[0]; T = pathlib.Path('/w/trees')
MODEL = """
import json, os, sys
sys.path[:0] = [%r, %r]; os.chdir(%r)
from policyengine_core.simulations import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem
tbs = CountryTaxBenefitSystem(); out = []
for g in json.load(open('/w/in.json')):
    b = SimulationBuilder(); b.set_default_period(g['mo'][:4]); s = b.build_from_dict(tbs, g['sit']); s.default_calculation_period = b.default_period
    out.append(dict(snap=[float(x) for x in s.calculate('snap', g['mo'])], bad=[bool(x) for x in s.calculate('is_snap_ineligible_student', g['mo'])], who=list(g['sit']['people'])))
json.dump(out, open(%r, 'w'))
"""
ROW = {}
def tree(name, sha, patch):
    t = T / name; subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    for _ in range(3):
        if not subprocess.run(['git', '-C', str(t), 'fetch', '-q', '--depth', '1', 'https://github.com/PolicyEngine/policyengine-us', sha]).returncode: break
        time.sleep(20)
    g('checkout', '-q', 'FETCH_HEAD')
    if patch: g('apply', '--index', str(W / 'count' / f'{patch}.patch')); print(f"\n{name}: tree is the commit's tree:", g('write-tree') == word(f'{patch}.tree.txt'), word(patch), flush=True)
    return t
for name, sha, patch in (('now', word('base'), 'head'), ('main', word('base'), None), ('before', '62ff75695e54a926bac00d128b5e7dba8bc3a084', None)):
    t = tree(name, sha, patch); o = f'/w/out-{name}.json'; z = subprocess.run([sys.executable, '-I', '-B', '-c', MODEL % (CORE, str(t), str(t), o)], capture_output=True, text=True)
    if z.returncode: print(name, 'FAILED', z.stderr[-3000:], flush=True); continue
    R = json.load(open(o)); amounts = who = shown = 0
    def exempt(z, A):
        ex = collections.defaultdict(set)
        for w, b in zip(z['who'], z['bad']):
            q = re.fullmatch(r'h(\d+)a(\d+)', w)
            if q and not b and need(A[int(q[1])]['A'][int(q[2])]): ex[int(q[1])].add(int(q[2]))
        return ex
    for (m, ix), z in zip(groups, R):
        ex = exempt(z, [H[i] for i in ix])
        for k, i in enumerate(ix):
            a, b = abs(z['snap'][k] - AM[name][i]) > .005, ex[k] != SETS[name][i]; amounts += a; who += b
            if (a or b) and shown < 12: shown += 1; print('   differs:', H[i]['part'], show(H[i]), 'model', z['snap'][k], sorted(ex[k]), 'by hand', AM[name][i], sorted(SETS[name][i]))
    print(f'##### model at {name}: {len(H)} homes, amounts differ in {amounts}, exempt students differ in {who}', flush=True)
    for m, z in zip(months, R[len(groups):]):
        hs = [h for h in RW if h['mo'] == m]; ex = exempt(z, hs)
        for k, h in enumerate(hs): ROW.setdefault(h['name'], {})[name] = (z['snap'][k], sorted(ex[k]))
print('\n##### households: by hand | before | main | now, with the exempt students')
for h in RW: print('  ', h['name'], '| by hand', h['hand'], '|', ' | '.join(f'{n} {v[0]:g} {v[1]}' for n, v in ROW[h['name']].items()))
FILE = 'policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/student/meets_snap_parent_exception.yaml'; VAR = 'policyengine_us/variables/gov/usda/snap/eligibility/student/meets_snap_parent_exception.py'
text = (T / 'now' / FILE).read_text(); good = (T / 'now' / VAR).read_text()
def cases(t, label):
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(t / FILE)!r}], {{'verbose': False}}))"
    (t / FILE).write_text(text); z = subprocess.run([sys.executable, '-I', '-B', '-c', code], capture_output=True, text=True); x = z.stdout + z.stderr
    print('##### the new test file,', label, 'rc', z.returncode, ' '.join(re.findall(r'\d+ (?:passed|failed)', x)), 'fail:', sorted({int(c) for c in re.findall(r"Test 'Case (\d+)", x)}), '' if re.search(r'\d+ (?:passed|failed)', x) else x[-700:], flush=True)
cases(tree('older', word('base'), 'older'), 'at the commit before'); t = T / 'now'
MUT = {'list order for couples without ids': ('has_ids | has_couple', 'has_ids'), 'income order without any ids': ('where(has_ids | has_couple,', 'where(True | has_ids,'), 'only children count as having ids': ('has_ids = spm_unit.any((parent_1_id != 0) | (parent_2_id != 0))', 'has_ids = spm_unit.any(is_child & ((parent_1_id != 0) | (parent_2_id != 0)))'),
 'no stepparent': ('parent = where(parent >= 0, parent, spouse_of_other)', 'parent = parent'), 'a short group drops nobody': ('return has_child & ~(is_short & (income_rank == last_rank[group]))', 'return has_child'), 'young child used first': (' & ~is_parent_of(gives_exemption & ~is_young_child, only_parent)', ''),
 'no self-employment income': ('* person("snap_gross_self_employment_income_person", period)', '* 0'), 'no unearned income': ('+ person("snap_unearned_income_person", period)', ''), 'no cents': ('np.round(own_income * 100)', 'np.round(own_income)'), 'own claims not first': ('select([claims_own, can_claim], [0, 1], default=2)', 'select([can_claim], [1], default=2)'), 'one-id clause only beside a full-time parent': ('& spm_unit.any(is_only_parent)', '& spm_unit.any(is_exempt_parent)')}
for label, (a, b) in MUT.items():
    if good.count(a) != 1: print('mutant text not found once:', label, good.count(a)); continue
    (t / VAR).write_text(good.replace(a, b)); cases(t, 'mutant: ' + label)
(t / VAR).write_text(good)
