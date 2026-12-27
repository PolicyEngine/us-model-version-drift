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
# ---------- hand rules only: the kinds apart, and small repairs
def new2(h, georgia=False, every=False, net=False):
    """new() with repairs. georgia: there, a student who isn't a named parent has no claim for a child whose parent lives in the home. every: income order between unmarried students only if every child under six has an id. net: 80% of wages plus other income."""
    A, C, L = h['A'], h['C'], line(h); S = {p[0] for q in C for p in [home_ids(h, q)] if q['age'] < 12 and len(p) == 1 and 0 not in q['ids'] and p[0] in L and A[p[0]]['s'] == 'FT' and alone(h, p[0])}
    P = {p[0] for q in C for p in [home_ids(h, q)] if q['age'] < 6 and len(p) == 1 and 0 not in q['ids'] and p[0] in L and alone(h, p[0])}
    U = {p[0] for q in C for p in [home_ids(h, q)] if q['age'] < 12 and len(p) == 1 and 0 in q['ids'] and p[0] in L and A[p[0]]['s'] == 'FT' and alone(h, p[0])} - S if S | P else set()
    y = [k for k, q in enumerate(C) if q['age'] < 6]
    if not y: return S
    left = len(y) - sum(not any(q['age'] >= 6 for q in C if q['age'] < 12 and home_ids(h, q) == [i]) for i in S | U); T = [i for i in L if i not in S | U]
    spouse = lambda i: [j for j, b in enumerate(A) if j != i and b['mu'] == A[i]['mu']]
    kids_of = {i: [k for k in y if i in home_ids(h, C[k]) or (len(home_ids(h, C[k])) == 1 and i in spouse(home_ids(h, C[k])[0]))] for i in T}
    ids = all(any(C[k]['ids']) for k in y) if every else any(any(q['ids']) for q in C) or any(any(a['ids']) for a in A); couple = any(j in T for i in T for j in spouse(i))
    val = lambda i: 4 * A[i]['e'] // 5 + A[i]['u'] if net else inc(h, i)
    order = sorted(T, key=lambda i: (val(i) if ids or couple else 0, i)); own = []
    for i in order:
        if kids_of[i] and match(own + [i], kids_of): own.append(i)
    rest = [i for i in order if i not in own and not (georgia and h['st'] == 'GA' and all(home_ids(h, C[k]) for k in y))]
    return S | U | set((own + rest)[:min(1, left) if h['st'] in HH else left])
def count(ix, a, b, l):
    z = collections.Counter()
    for i in ix:
        x, y, w = AM[a][i], AM[b][i], AM[l][i]; p, q = abs(x - w), abs(y - w); z['moved'] += x != y; z['right'] += p == 0 < q; z['further'] += p > q; z['step'] = max(z['step'], 12 * (p - q)); z['gap'] = max(z['gap'], 12 * p)
    return f"homes {len(ix)} | moved {z['moved']} | come right : further {z['right']}:{z['further']}" + (f" = {z['right'] / z['further']:.1f}" if z['further'] else '') + f" | step a year {z['step']} | largest gap {z['gap']}"
r = random.Random(27); H = []
for part, n in (('graph', 6000), ('adult ids', 1500), ('mixed ids', 2000), ('Georgia', 500), ('couple and another adult, no ids', 3000)):
    while n:
        h = draw(part, (HH + CH)[n % 20], r)
        if line(h): H.append(h); n -= 1
SETS = dict(before=[before(h) for h in H], main=[main(h) for h in H], now=[new(h) for h in H], georgia=[new2(h, georgia=True) for h in H], every=[new2(h, every=True) for h in H], net=[new2(h, net=True) for h in H], law=[law(h) for h in H], strict=[law(h, h['st'] == 'GA') for h in H])
print('my rule written twice, homes that differ', sum(new2(h) != x for h, x in zip(H, SETS['now']))); AM = {k: [pay(h, x) for h, x in zip(H, v)] for k, v in SETS.items()}
def kind(h):
    T = line(h); wed = any(i != j and h['A'][i]['mu'] == h['A'][j]['mu'] for i in T for j in T)
    if h['part'].startswith('couple'): return 'no ids, both of a couple and another student need a claim' if wed and len(T) == 3 else 'no ids, other homes of a couple and another adult'
    if h['part'] == 'graph' and h['st'] == 'GA': return 'graph, Georgia'
    return h['part'] + (', two students need a claim' if 'ids' in h['part'] and len(T) > 1 else ', one' if 'ids' in h['part'] else '')
K = [kind(h) for h in H]
for k in sorted(set(K)):
    ix = [i for i, x in enumerate(K) if x == k]
    for l in ('law', 'strict') if 'Georgia' in k else ('law',):
        for n in ('now', 'main', 'georgia', 'every', 'net'):
            if n not in ('now', 'main') and SETS[n] == SETS['now']: continue
            if n in ('georgia', 'every', 'net') and all(SETS[n][i] == SETS['now'][i] for i in ix): continue
            print(k, '|', l, '|', n, '| against before |', count(ix, n, 'before', l), '|| against main |', count(ix, n, 'main', l), flush=True)
wide = [i for i, h in enumerate(H) if h['part'] == 'graph' and any(h['A'][j]['u'] and not h['A'][j]['e'] for j in line(h)) and any(h['A'][j]['e'] for j in line(h))]
print('\nwages beside other income:', count(wide, 'now', 'main', 'law'), '| 80% of wages:', count(wide, 'net', 'main', 'law'))
bad = sorted((i for i in range(len(H)) if H[i]['part'] == 'graph' and AM['now'][i] != AM['law'][i] and H[i]['st'] != 'GA'), key=lambda i: -abs(AM['now'][i] - AM['law'][i])); print('graph homes off the lawful amount outside Georgia', len(bad))
for i in bad[:12]: print('  ', H[i]['st'], [(a['s'], a['h'], a['e'], a['u'], a['mu']) for a in H[i]['A']], [(q['age'], q['ids']) for q in H[i]['C']], {k: (AM[k][i], sorted(SETS[k][i])) for k in ('before', 'main', 'now', 'net', 'law')})
# two unmarried parents of the same children, one with wages and one with other income within a quarter of them, every fifth dollar
worst = {}
for size in (2, 3, 4, 5):
    for e in range(1000, 5000, 5):
        for u in range(e * 4 // 5 // 5 * 5, e, 5):
            d = snap(size, e, 0) - snap(size, 0, u)
            if d > worst.get(size, (0,))[0]: worst[size] = (d, e, u, snap(size, e, 0), snap(size, 0, u), round(100 * d / e, 1))
print('largest loss a month from comparing gross incomes, January 2027, federal limits: size: (loss, wages, other income, SNAP with the wages, SNAP with the other income, percent of the wages)', worst)
