"""Made-up homes, the rules in my own words and the lawful amount by each state's own text. Written apart from the model's formula.
Draws: the 5,280 homes with ids and 1,500 without of the last count, the checker's 13,000 (seed 27) and 2 x 40,000 (couples without ids beside another adult), 2,000 with self-employment, 800 in Georgia, 2,200 where the ids name one parent and the other is unknown."""
import importlib.util, itertools, random, sys
sys.dont_write_bytecode = True
R_ = '/w/us-hub/fixes/repairs-1226/'
s = importlib.util.spec_from_file_location('lib', R_ + '13072y/small/work/lib.py'); L = importlib.util.module_from_spec(s); s.loader.exec_module(L)
HH, CH, FREE, T_ = L.HH, L.CH, L.FREE, L.K.T
COST = dict(CA=40, GA=40, IA=40, IN=40, KS=25, OK=50, SD=55, UT=40, WA=50, WY=25)   # percent of self-employment income that the model takes off as costs
month = L.month
# ---------- homes: st, A = adults (s study, h hours, e wages, u other income, z self-employment income a month before costs, age, tu return, mu marriage, ids of their own parents), C = children (age, par true parents at home, ids as entered, tu)
def lift(h, src):
    A = [dict(s=a['s'], h=a['h'], e=a.get('e', a.get('pay', 0)), u=a.get('u', 0), z=a.get('z', 0), age=a.get('age', 30), tu=a['tu'], mu=a['mu'], ids=list(a.get('ids', [0, 0]))) for a in h['A']]
    return dict(st=h['st'], A=A, C=[dict(age=q['age'], par=list(q['par']), ids=list(q['ids']), tu=q['tu']) for q in h['C']], src=src, true=h.get('true'))
def adult(r, i, s=None, u=.25):   # the checker's, word for word
    s = s or r.choices(['FT', 'PT', '-'], [55, 33, 12])[0]; hr = r.randint(25, 38) if s == '-' else r.choices([0, r.randint(5, 19), r.randint(20, 27)], [35, 57, 8])[0]
    return dict(s=s, h=hr, e=5 * round(hr * r.uniform(8, 21) * 52 / 60), u=5 * r.randint(20, 300) if r.random() < u else 0, tu=i, mu=i, ids=[0, 0])
kid = lambda r, lo, hi, par, ids, tu: dict(age=r.randint(lo, hi), par=sorted(par), ids=ids, tu=tu)
def draw(part, st, r):   # the checker's, word for word
    A, C = [], []
    if part == 'graph':
        A = [adult(r, i) for i in range(r.randint(2, 4))]
        if r.random() < .3: A[1]['mu'] = 0; A[1]['tu'] = r.choice([0, 1])
        for k in range(r.randint(1, 4)):
            par = r.sample(range(len(A)), r.choice([1, 1, 2])); par = par if len(par) == 1 or 1 not in par or A[1]['mu'] or 0 in par else par[:1]
            lo, hi = r.choice([(0, 5), (0, 5), (0, 5), (6, 11), (12, 14)]); C.append(kid(r, lo, hi, par, [par[0] + 1, par[1] + 1 if len(par) == 2 else 80 + k], par[0]))
    elif part in ('adult ids', 'mixed ids'):
        A = [adult(r, 0, r.choice(['FT', 'PT'])), adult(r, 1, r.choice(['FT', 'PT']))]; w = r.choice(['couple', 'couple', 'one', 'one', 'both'])
        if w == 'both': C = [kid(r, 0, 5, [0], [0, 0], 0), kid(r, 0, 8, [1], [0, 0], r.choice([0, 1]))]
        else: p = [0, 1] if w == 'couple' else [r.choice([0, 1])]; C = [kid(r, 0, 5, p, [0, 0], r.choice(p))]
        if part == 'adult ids': A[r.choice([0, 1])]['ids'] = [95, 96]
        else: A.append(adult(r, 2, '-')); C.append(kid(r, 0, 14, [2], [3, 97], 2))
    elif part == 'Georgia':
        st = 'GA'; A = [adult(r, 0, 'FT', .1), adult(r, 1, r.choice(['FT', 'PT']), .1)]; A[0]['h'] = min(A[0]['h'], 19); A[1]['h'] = min(A[1]['h'], 19)
        for a in A: a['e'] = 5 * round(a['h'] * r.uniform(8, 21) * 52 / 60)
        C = [kid(r, 0, 5, [0], [1, 81], 0)] + [kid(r, 0, 11, [0], [1, 81], 0) for _ in range(r.choice([1, 1, 2]))]
        if r.random() < .5: A.reverse(); [a.update(tu=i, mu=i) for i, a in enumerate(A)]; [q.update(par=[1], ids=[2, 81], tu=1) for q in C]
    else:
        A = [adult(r, i, None if i else 'FT', 0) for i in range(3)]; a, b, c = r.sample(range(3), 3); A[b]['mu'] = A[b]['tu'] = a; w = r.choice(['relative', 'single'])
        C = [kid(r, 0, 5, [a, b], [0, 0], a)] + ([kid(r, 0, 9, [c], [0, 0], c)] if w == 'single' else [])
    return dict(part=part, st=st, A=A, C=C)
def checker():
    r, H, st20 = random.Random(27), [], 'AR GA IL KY MO'.split() + 'CA IA KS MT NC ND NV OK SD TX UT VT WA WI WY'.split()
    for part, n in (('graph', 6000), ('adult ids', 1500), ('mixed ids', 2000), ('Georgia', 500), ('couple and another adult, no ids', 3000)):
        while n:
            h = draw(part, st20[n % 20], r)
            if any(a['s'] != '-' and a['h'] < 20 for a in h['A']): H.append(lift(h, 'checker: ' + part)); n -= 1
    return H
def selfemployed(n=2000, seed=1301):
    """Two parents of a young child, half of the homes with a third student; wages, self-employment and other income in every mix; all ids."""
    r, H = random.Random(seed), []
    while len(H) < n:
        A = [adult(r, i, r.choice(['FT', 'FT', 'PT']), .25) for i in range(2 + (r.random() < .5))]
        for a in A:
            if r.random() < .5: a.update(h=r.randint(5, 19), e=0, z=100 * r.randint(2, 36))
        if r.random() < .5: A[1].update(mu=0, tu=r.choice([0, 1]))
        C = [kid(r, 0, 5, [0, 1], [1, 2], 0)] + [kid(r, 0, 11, [0, 1], [1, 2], 0) for _ in range(r.choice([0, 0, 1, 2]))]
        h = dict(st=(HH + CH)[len(H) % 22], A=A, C=C)
        if any(a['z'] for a in A if a.get('z')) and sum(a['h'] < 20 for a in A) > 1: H.append(lift(h, 'self-employment'))
    return H
def georgia(n=800, seed=3245, only=False, states=('GA',)):
    """A named parent of one to three children, of any study and hours, beside one or two students. The second id is unknown in half of the homes (only: in all); there, a student is the child's other parent in half of them."""
    r, H = random.Random(seed), []
    while len(H) < n:
        A = [adult(r, 0, None, .15)] + [adult(r, i, r.choice(['FT', 'PT']), .15) for i in range(1, r.choice([2, 2, 3]))]; one = only or r.random() < .5; two = one and r.random() < .5
        C = [kid(r, *(r.choice([(0, 5), (0, 5), (6, 11)]) if k else (0, 5)), [0, 1] if two else [0], [1, 0 if one else 81], r.choice([0, 1]) if two else 0) for k in range(r.choice([1, 1, 2, 3]))]
        o = list(range(len(A))); r.shuffle(o); pos = {a: k for k, a in enumerate(o)}
        for a in A: a['tu'], a['mu'] = pos[a['tu']], pos[a['mu']]
        for q in C: q['par'] = sorted(pos[i] for i in q['par']); q['tu'] = pos[q['tu']]; q['ids'] = [pos[0] + 1, q['ids'][1]]
        h = dict(st=states[len(H) % len(states)], A=[A[i] for i in o], C=C)
        if any(needs(a) for a in h['A']): H.append(lift(h, 'one id' if only else 'Georgia'))
    return H
def homes():
    H = [lift(h, h['src']) for h in L.older() + L.check() + L.noids()] + checker()
    for seed in (5, 6): H += [lift(h, f'couple draw {seed}') for h in L.noids(40000, seed) if L.kind(h).startswith('no ids: a married couple and another adult')]
    return H + selfemployed() + georgia() + georgia(2200, 1302, True, HH + CH)
# ---------- amounts: federal limits, no shelter costs, no utility allowance
def earned(h, a): return a['e'] + a['z'] * (100 - COST.get(h['st'], 0)) // 100
def counted(h, a): return 80 * earned(h, a) + 100 * a['u']   # in cents
def snap(st, size, e, u):
    t = T_[month(st)[1]]
    if size == 0 or e + u > t['g'][size]: return 0
    net = max(0, e * 4 // 5 + u - t['d'][size])
    if net > t['n'][size]: return 0
    b = max(0, t['m'][size] - -(-net * 3 // 10)); b = max(b, t['x']) if size <= 2 else b
    return max(b, 95) if st == 'NJ' and b >= 1 else b
needs = lambda a: a['s'] != '-' and a['h'] < 20
line = lambda h: [i for i, a in enumerate(h['A']) if needs(a)]
def amount(h, ex):
    inn = [a for i, a in enumerate(h['A']) if not needs(a) or i in ex]
    return snap(h['st'], len(inn) + len(h['C']), sum(earned(h, a) for a in inn), sum(a['u'] for a in inn))
def alone(h, i): return all(j == i or (b['tu'] != h['A'][i]['tu'] and b['mu'] != h['A'][i]['mu']) for j, b in enumerate(h['A']))
young = lambda q: q['age'] < 6
# ---------- the rules
def before(h): return (set(line(h)[:1]) if h['st'] in ('MO', 'GA') else set(line(h))) if any(map(young, h['C'])) else set()
def main(h):
    y = sum(map(young, h['C'])); T = line(h)
    return (set(T) if y else set()) if h['st'] in FREE else set(T[:min(y, 1) if h['st'] in HH else y])
def named(h, q): return [i - 1 for i in q['ids'] if 0 < i <= len(h['A'])]
def mates(h, i): return [j for j, b in enumerate(h['A']) if j != i and b['mu'] == h['A'][i]['mu']]
def kin(h, q): p = named(h, q); return p + (mates(h, p[0]) if len(p) == 1 else [])
def by_ids(h):
    S, U, P = set(), set(), set()
    for q in h['C']:
        p = named(h, q)
        if len(p) != 1 or not alone(h, p[0]) or not needs(h['A'][p[0]]): continue
        if young(q) and 0 not in q['ids']: P.add(p[0])
        if q['age'] < 12 and h['A'][p[0]]['s'] == 'FT': (U if 0 in q['ids'] else S).add(p[0])
    return S, (U - S if S | P and any(map(young, h['C'])) else set())
def order(h, need, old=False, listed=False):
    """Who stands first. If every child under six has an id: the lower income as SNAP counts it, then the list. Otherwise the list, and two spouses swap their places if the later one has less.
    old: the rule of the commit before."""
    val = (lambda i: h['A'][i]['e'] + h['A'][i]['z'] + h['A'][i]['u']) if old else (lambda i: counted(h, h['A'][i]))
    full = all(any(q['ids']) for q in h['C'] if young(q))
    if old: full = any(any(q['ids']) for q in h['C']) or any(any(a['ids']) for a in h['A']) or any(j in need for i in need for j in mates(h, i))
    if full and not listed: return sorted(need, key=lambda i: (val(i), i))
    o = list(need)
    if old: return o
    for i, j in itertools.combinations(need, 2):
        if j in mates(h, i) and val(j) < val(i): a, b = o.index(i), o.index(j); o[a], o[b] = o[b], o[a]
    return o
def new(h, old=False, one=False):
    """Every assignment of the open children is tried: most students exempt, then most of them for a child of their own, then the first in the order. Georgia: a child whose two ids are entered and name a parent at home only goes to that parent, the parent's spouse or a full-time student who can be a single parent of a child with one id.
    one: a child with one id too."""
    S, U = by_ids(h)
    if h['st'] in FREE: return S | main(h)
    gone = set()
    for i in S | U: own = [k for k, q in enumerate(h['C']) if q['age'] < 12 and named(h, q) == [i]]; gone.add(max(own, key=lambda k: h['C'][k]['age']))
    need = [i for i in line(h) if i not in S | U]; kids = [k for k, q in enumerate(h['C']) if young(q) and k not in gone]; place = {i: n for n, i in enumerate(order(h, need, old))}
    if h['st'] == 'GA' and not old and not one:   # students who claim for no child of their own keep the list order there
        listed = {i: n for n, i in enumerate(order(h, need, listed=True))}; place = {i: place[i] if any(i in kin(h, h['C'][k]) for k in kids) else listed[i] for i in need}
    single = [i for i in need if h['A'][i]['s'] == 'FT' and alone(h, i) and any(q['age'] < 12 and 0 in q['ids'] and named(h, q) == [i] for q in h['C'])]   # can be a single parent: one id of an own child is unknown
    opts = [[None] + (list(dict.fromkeys([i for i in kin(h, h['C'][k]) if i in need] + (single if not one else []))) if h['st'] == 'GA' and not old and named(h, h['C'][k]) and (one or 0 not in h['C'][k]['ids']) else need) for k in kids]
    best = None; cap = 1 if h['st'] in HH else 99
    for pick in itertools.product(*opts):
        got = [i for i in pick if i is not None]
        if len(set(got)) < len(got) or len(got) > cap: continue
        key = (-len(got), -sum(i is not None and i in kin(h, h['C'][k]) for k, i in zip(kids, pick)), sorted(place[i] for i in got))
        if best is None or key < best[0]: best = (key, set(got))
    return S | U | (best[1] if best else set())
CARE = ('WA', 'IL', 'AR')
def law(h, care='hours', coin=None):
    """True parents, whatever the ids say. Every child under six exempts one student and every child under 12 a full-time only parent, up to the state's number. Of the ways with the most exempt students, the one with the most of a child's own parents, then the one with the most SNAP.
    Georgia: only the child's parent (a parent lives in every home here). Washington, Illinois and Arkansas: who gives most of the care.
      hours: the parent with the fewest hours of work (Washington's manual asks why a parent without a job would not). Same hours: Arkansas takes the one with the most income, then the household chooses. Someone else only if the parents need no claim and work more hours.
      coin: if two parents of the child need the claim, one of them by lot. choice: the household chooses there too."""
    A, C, T, st = h['A'], h['C'], line(h), h['st']; par = [q['par'] + (mates(h, q['par'][0]) if len(q['par']) == 1 else []) for q in C]
    single = [q['par'][0] if q['age'] < 12 and len(q['par']) == 1 and q['par'][0] in T and A[q['par'][0]]['s'] == 'FT' and alone(h, q['par'][0]) else None for q in C]
    if st in FREE: return {i for i in single if i is not None} | main(h)
    done = {i for i in single if i is not None}
    def allowed(k):
        p = par[k]
        if st == 'GA': return [i for i in T if i in p]
        if st not in CARE or care == 'choice' or (st == 'AR' and sum(A[i]['s'] != '-' for i in p) < 2 and any(i in T and i not in done for i in p)): return T
        least = min(A[i]['h'] for i in p); c = [i for i in p if A[i]['h'] == least]
        both = [i for i in p if i in T and i not in done]
        if care == 'coin' and len(both) == 2: c = [both[coin[k] % 2]]
        elif st == 'AR' and len(c) > 1: most = max(A[i]['e'] + A[i]['z'] + A[i]['u'] for i in c); c = [i for i in c if A[i]['e'] + A[i]['z'] + A[i]['u'] == most]
        if any(i in T and i not in done for i in p): return [i for i in c if i in T]
        return [i for i in T if i in c or (i not in p and A[i]['h'] < least)]
    opts = [[None] + ([('S', s)] if s is not None else []) + ([('C', i) for i in allowed(k)] if young(q) else []) for k, (q, s) in enumerate(zip(C, single))]; best = None
    for pick in itertools.product(*opts):
        got = {x[1] for x in pick if x}
        if len(got) < sum(1 for x in pick if x) or (st in HH and sum(1 for x in pick if x and x[0] == 'C') > 1): continue
        key = (len(got), sum(1 for x, p in zip(pick, par) if x and x[1] in p), amount(h, got))
        if best is None or key > best[0]: best = (key, got)
    return best[1]
# ---------- kinds, from the entries alone
def outsider(h):
    """Georgia: both ids of every child under six are entered and name a parent at home, and a student who needs a claim is no parent of these children."""
    y = [q for q in h['C'] if young(q)]; S, _ = by_ids(h)
    return h['st'] == 'GA' and y and all(named(h, q) and 0 not in q['ids'] for q in y) and any(i not in S and all(i not in kin(h, q) for q in y) for i in line(h))
def kind(h):
    T = line(h); S, U = by_ids(h); y = [q for q in h['C'] if young(q)]; everyone = [q['ids'] for q in h['C']] + [a['ids'] for a in h['A']]; pair = any(j in T for i in T for j in mates(h, i))
    if outsider(h): return '0 Georgia, a student who is no parent beside a parent, both ids'
    if len(T) < 2: return '9 at most one student needs an exemption' + (' | a young child with one id' if any(0 in q['ids'] and named(h, q) for q in y) else '')
    if y and not all(any(q['ids']) for q in y):
        lead = '6 without any ids' if not any(any(i) for i in everyone) else '7 a young child without ids, and somebody else has ids'
        return lead + ' | ' + ('two spouses who both need a claim' + (' beside another student' if len(T) > 2 else '') if pair else 'students who are not married to each other')
    if not any(any(i) for i in everyone): return '6 without any ids | no child under six'
    if not y: return '5 with ids, no child under six'
    one = [q for q in y if 0 in q['ids'] and named(h, q)]
    if S:
        w = [i for i in T if i not in S]; lead = '1 full-time only parent | '
        if not w: return lead + 'only with other full-time only parents'
        if one or any(i in U for i in w): return lead + 'with a student whose child has one id'
        if any(len(named(h, q)) == 2 and set(named(h, q)) & S for q in y): return lead + 'shares a young child with another student'
        if any(len([j for j in kin(h, q) if j in T]) == 2 for q in y): return lead + 'with a couple'
        if any(any(i in kin(h, q) for q in y) for i in w): return lead + 'with another parent of a young child'
        return lead + 'with a student without a young child'
    if one: return '4 a young child with one id | ' + ('the named parent needs a claim' if any(named(h, q)[0] in T for q in one) else 'the named parent needs none')
    if any(0 in q['ids'] and named(h, q) and named(h, q)[0] in T for q in h['C'] if q['age'] < 12): return '4 an older child with one id'
    if any(len([j for j in kin(h, q) if j in T]) == 2 for q in y): return '2 two parents of a young child' + (' | with a third student' if len(T) > 2 else ' | alone')
    return '3 other homes with ids'
def show(h): return (h['st'], [(a['s'], a['h'], a['e'], a['u'], a['z'], a['tu'], a['mu']) + ((tuple(a['ids']),) if any(a['ids']) else ()) for a in h['A']], [(q['age'], q['par'], q['ids'], q['tu']) for q in h['C']])
def situation(hs):
    P, M, F, X, S, H = {}, {}, {}, {}, {}, {}
    for k, h in enumerate(hs):
        mo = h.get('mo') or month(h['st'])[0]; n = len(h['A']); A = [f'h{k}a{i}' for i in range(n)]; C = [f'h{k}c{j}' for j in range(len(h['C']))]
        ids = lambda x: {f'parent_{i + 1}_id': v for i, v in enumerate(x) if v}
        for i, a in enumerate(h['A']):
            p = P[A[i]] = dict(person_id=i + 1, age=a['age'], **ids(a['ids']))
            if a['s'] != '-': p['is_full_time_college_student' if a['s'] == 'FT' else 'is_part_time_college_student'] = True
            if a['h']: p['weekly_hours_worked_before_lsr'] = a['h']
            for name, key in (('employment_income_before_lsr', 'e'), ('alimony_income', 'u'), ('self_employment_income_before_lsr', 'z')):
                if a.get('year' + key, a[key]): p[name] = a.get('year' + key, a[key] * 12)
        for j, q in enumerate(h['C']): P[C[j]] = dict(person_id=n + j + 1, age=q['age'], **ids(q['ids']))
        for u in sorted({a['mu'] for a in h['A']}): M[f'm{k}_{u}'] = dict(members=[A[i] for i, a in enumerate(h['A']) if a['mu'] == u])
        for c in C: M['m' + c] = dict(members=[c])
        for u in sorted({a['tu'] for a in h['A']}): X[f't{k}_{u}'] = dict(members=[A[i] for i, a in enumerate(h['A']) if a['tu'] == u] + [C[j] for j, q in enumerate(h['C']) if q['tu'] == u])
        F[f'f{k}'] = dict(members=A + C); H[f'h{k}'] = dict(members=A + C, state_code=h['st'])
        S[f's{k}'] = dict(members=A + C, tanf=0, meets_snap_categorical_eligibility={mo: False}, snap_utility_allowance={mo: 0})
    return dict(people=P, marital_units=M, families=F, tax_units=X, spm_units=S, households=H)
