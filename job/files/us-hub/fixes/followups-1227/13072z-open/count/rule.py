"""Random homes with students, and the lawful amount by a rule of my own, written before the first result (28 December 2026). Knows each child's true parents; the model sees only the entries.

The rule. A student (full- or part-time, aged 18 to 49, under 20 hours of work) needs an exemption.
- Every child under six can exempt one student, up to the state's number (one a household or one a child). In a state without a limit every student in the home of such a child is exempt.
- Every child under 12 can exempt a full-time student who is the child's only parent or stepparent in the home (7 CFR 273.5(b)(10)). This isn't part of the state's number.
- One child exempts one student. As many students as possible are exempt. Of the ways to do that, the one with the most children assigned to their own parents, then the household picks the one with the most SNAP.
- Georgia: only a parent or stepparent of the child has the under-six claim (a parent lives in every home here).
- Washington, Illinois, Arkansas: the one who gives most of the care. Nobody enters that. Here: the parent with the fewest hours of work; same hours: Arkansas the parent with the most income, else the household picks. Somebody else only if the parents need none and all work more hours.
  Second reading: one of the two parents who need the claim, by lot.
- An exempt student and the student's income count; a student without an exemption is outside the unit and the income doesn't count (7 CFR 273.11(d))."""
import itertools, random
HHD = dict(AR='2020-03', GA='2010-09', IL='2018-04', IN='2020-03', KY='2026-07', MO='2025-01')
CHD = dict(CA='2020-03', IA='2026-11', KS='2020-01', MT='2022-08', NC='2021-08', ND='2025-06', NJ='2024-11', NV='2026-08', OK='2023-10', SD='2020-10', TX='2026-01', UT='2005-01', VT='2026-01', WA='2008-03', WI='2023-04', WY='2027-01')
STATES = 'AL AR AZ CA CO CT DC DE FL GA IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY'.split()
FLAT = 'CA GA IA IN KS OK SD UT WA WY'.split()   # take a flat part of self-employment income as costs: no such income drawn there
MONTHS = ('2025-06', '2026-08')
T = {'2025-06': dict(m=[0, 292, 536, 768, 975, 1158, 1390, 1536, 1756], d=[204, 204, 204, 204, 217, 254, 291, 291, 291], g=[0, 1632, 2215, 2798, 3380, 3963, 4546, 5129, 5712], n=[0, 1255, 1704, 2152, 2600, 3049, 3497, 3945, 4394], x=23),
     '2026-08': dict(m=[0, 298, 546, 785, 994, 1183, 1421, 1571, 1789], d=[209, 209, 209, 209, 223, 261, 299, 299, 299], g=[0, 1696, 2292, 2888, 3483, 4079, 4675, 5271, 5867], n=[0, 1305, 1763, 2221, 2680, 3138, 3596, 4055, 4513], x=24)}
limit = lambda st, mo: 'household' if mo >= HHD.get(st, '9') else 'child' if mo >= CHD.get(st, '9') else None
needs = lambda a: a['s'] is not None and a['h'] < 20
young = lambda c: c['age'] < 6
line = lambda h: [i for i, a in enumerate(h['A']) if needs(a)]
def spouse(h, i): return [j for j, b in enumerate(h['A']) if j != i and b['mu'] == h['A'][i]['mu']]
def hand(h, ex, mo):
    """Monthly SNAP: federal limits, no shelter costs, no utility allowance."""
    t = T[mo]; inn = [a for i, a in enumerate(h['A']) if not needs(a) or i in ex]; size = len(inn) + len(h['C']); e, u = sum(a['e'] + a['z'] for a in inn), sum(a['u'] for a in inn)
    if e + u > t['g'][size]: return 0
    net = max(0, (e * 4 + u * 5) / 5 - t['d'][size]); net = int(net + .5)
    if net > t['n'][size]: return 0
    b = max(0, t['m'][size] - -(-net * 3 // 10)); b = max(b, t['x']) if size <= 2 else b
    return max(b, 95) if h['st'] == 'NJ' and b >= 1 else b
def lawful(h, par, mo, care='hours', lot=()):
    """All sets of exempt students that the rule allows; the household picks the one with the most SNAP."""
    A, C, N, kind = h['A'], h['C'], line(h), limit(h['st'], mo); full = [set(p) | {s for i in p for s in spouse(h, i)} for p in par]
    only = [next(iter(f)) if c['age'] < 12 and len(f) == 1 and next(iter(f)) in N and A[next(iter(f))]['s'] == 'FT' else None for f, c in zip(full, C)]
    alone = {i for i in only if i is not None}
    if kind is None: return [frozenset(N) if any(map(young, C)) else frozenset(alone)]
    def claim(k):
        f = full[k]
        if h['st'] == 'GA': return [i for i in N if i in f]
        if h['st'] not in ('WA', 'IL', 'AR'): return N
        want = [i for i in f if i in N and i not in alone]; least = min(A[i]['h'] for i in f); most = [i for i in f if A[i]['h'] == least]
        if h['st'] == 'AR' and want and sum(A[i]['s'] is not None for i in f) < 2: return N
        if care == 'lot' and len(want) == 2: most = [want[lot[k] % 2]]
        elif h['st'] == 'AR' and len(most) > 1: top = max(A[i]['e'] + A[i]['z'] + A[i]['u'] for i in most); most = [i for i in most if A[i]['e'] + A[i]['z'] + A[i]['u'] == top]
        if want: return [i for i in most if i in N]
        return [i for i in N if i in most or (i not in f and A[i]['h'] < least)]
    ways = [[None] + ([(0, o)] if o is not None else []) + ([(1, i) for i in claim(k)] if young(c) else []) for k, (c, o) in enumerate(zip(C, only))]; best, out = None, set()
    for w in itertools.product(*ways):
        got = [x[1] for x in w if x]
        if len(set(got)) < len(got) or (kind == 'household' and sum(x[0] for x in w if x) > 1): continue
        key = (len(got), sum(1 for x, f in zip(w, full) if x and x[1] in f))
        if best is None or key > best: best, out = key, set()
        if key == best: out.add(frozenset(got))
    return sorted(out, key=sorted)
def truths(h, r, most=150):
    """Every answer to who the parents are that the entries leave open: the drawn home's twins."""
    n = range(len(h['A'])); sets = [set(p) for k in (1, 2) for p in itertools.combinations(n, k)]; per = []
    for c in h['C']:
        named = {i - 1 for i in c['ids'] if 0 < i <= len(h['A'])}
        per.append([named] if 0 not in c['ids'] else [s for s in sets if named <= s] if named else [s for s in sets if any(h['A'][i]['tu'] == c['tu'] for i in s)])
    total = 1
    for p in per: total *= len(p)
    return [list(w) for w in itertools.product(*per)] if total <= most else [[r.choice(p) for p in per] for _ in range(most)]
def adult(r, st, study=None):
    s = study or r.choices(['FT', 'PT', None], [50, 22, 28])[0]; h = r.randint(25, 38) if s is None else r.choices([0, r.randint(5, 19), r.randint(20, 30)], [38, 47, 15])[0]
    pay = 5 * round(h * r.uniform(7.5, 22) * 52 / 60); own = s and 0 < h < 20 and st not in FLAT and r.random() < .1
    return dict(s=s, h=h, e=0 if own else pay, z=pay if own else 0, u=5 * r.randint(10, 260) if r.random() < .12 else 0, age=r.randint(19, 48))
def draw(r):
    st = r.choice(STATES)
    kind = r.choices(['married couple', 'unmarried couple', 'single parent and a relative', 'two single parents', 'single parent alone', 'married couple and a relative', 'married couple and a single parent'], [32, 17, 17, 14, 8, 6, 6])[0]
    n = dict(zip(('married couple', 'unmarried couple', 'single parent and a relative', 'two single parents', 'single parent alone'), (2, 2, 2, 2, 1))).get(kind, 3); A = [adult(r, st) for _ in range(n)]
    for i, a in enumerate(A): a['tu'] = a['mu'] = i
    if kind.startswith('married'): A[1]['mu'] = 0; A[1]['tu'] = 0 if r.random() < .93 else 1
    C = []
    for k in range(r.choices([1, 2, 3, 4], [42, 35, 17, 6])[0]):
        if kind in ('married couple', 'married couple and a relative'): p = [0, 1] if r.random() < .85 else [r.choice([0, 1])]
        elif kind == 'unmarried couple': p = [0, 1] if k == 0 or r.random() < .75 else [r.choice([0, 1])]
        elif kind == 'two single parents': p = [k] if k < 2 else [r.choice([0, 1])]
        elif kind == 'married couple and a single parent': p = [0, 1] if k == 0 else [2] if k == 1 else r.choice([[0, 1], [2]])
        else: p = [0]
        C.append(dict(age=r.randint(0, 5) if r.random() < .55 else r.randint(6, 14), par=p, tu=A[r.choice(p)]['tu']))
    o = list(range(n)); r.shuffle(o); pos = {a: k for k, a in enumerate(o)}; A = [A[i] for i in o]
    for a in A: a['tu'], a['mu'] = pos[a['tu']], pos[a['mu']]
    how = r.choices(['both', 'none', 'one', 'mixed'], [45, 35, 8, 12])[0]
    for k, c in enumerate(C):
        c['par'] = sorted(pos[i] for i in c['par']); c['tu'] = pos[c['tu']]; w = r.choice(['both', 'none', 'one']) if how == 'mixed' else how; full = [i + 1 for i in c['par']] + [90 + min(c['par'])] * (2 - len(c['par']))
        c['true'] = full; c['ids'] = full if w == 'both' else [0, 0] if w == 'none' else [r.choice(c['par']) + 1, 0]
    M = [('a', i) for i in range(n)] + [('c', k) for k in range(len(C))]; r.shuffle(M)
    return dict(st=st, kind=kind, how=how, A=A, C=C, M=M, rent=12 * 25 * r.randint(16, 64) if r.random() < .7 else 0)
def homes(n, seed):
    r, H = random.Random(seed), []
    while len(H) < n:
        h = draw(r)
        if any(a['s'] for a in h['A']): H.append(h)
    return H
def entries(h):
    """What kind of home the entries show."""
    N = line(h); y = [c for c in h['C'] if young(c)]; pair = any(j in N for i in N for j in spouse(h, i)); more = len(N) > 2
    if len(N) < 2: return '0 at most one student needs an exemption'
    if not y: return '1 no child under six'
    bare = [c for c in y if c['ids'] == [0, 0]]
    if bare:
        if pair: return '6 child under six without ids: two spouses' + (' beside a third student' if more else '')
        return '7 child under six without ids: students not married to each other' + (', another child has ids' if any(any(c['ids']) for c in h['C']) else '')
    if any(0 in c['ids'] for c in h['C'] if c['age'] < 12): return '5 a child has one id'
    one = any(len([i for i in c['ids'] if i <= len(h['A'])]) == 1 and not spouse(h, min(c['ids']) - 1) and min(c['ids']) - 1 in N and h['A'][min(c['ids']) - 1]['s'] == 'FT' for c in h['C'] if c['age'] < 12)
    if one: return '2 all ids: a full-time single parent'
    return '3 all ids: two parents of a child under six' if any(all(i - 1 in N for i in c['ids'] if i <= len(h['A'])) and (len(set(c['ids'])) == 2 and max(c['ids']) <= len(h['A']) or len(spouse(h, min(c['ids']) - 1)) == 1 and spouse(h, min(c['ids']) - 1)[0] in N) for c in y) else '4 all ids: other homes'
def situation(hs, mo, plain, ids='ids', claims=None):
    P, MU, F, X, S, H = {}, {}, {}, {}, {}, {}
    for k, h in enumerate(hs):
        w = lambda m: f'h{k}{m[0]}{m[1]}'; who = [w(m) for m in h['M']]; n = len(h['A']); known = any(any(c[ids]) for c in h['C'])
        for m in h['M']:
            p = P[w(m)] = {}
            if known: p['person_id'] = m[1] + 1 + (n if m[0] == 'c' else 0)
            if m[0] == 'a':
                a = h['A'][m[1]]; p['age'] = a['age']
                if a['s']: p['is_full_time_college_student' if a['s'] == 'FT' else 'is_part_time_college_student'] = True
                for name, v in (('weekly_hours_worked_before_lsr', a['h']), ('employment_income_before_lsr', a['e'] * 12), ('self_employment_income_before_lsr', a['z'] * 12), ('alimony_income', a['u'] * 12)):
                    if v: p[name] = v
            else:
                c = h['C'][m[1]]; p['age'] = c['age']
                for i, v in enumerate(c[ids]):
                    if v: p[f'parent_{i + 1}_id'] = v
            if claims is not None: p['meets_snap_parent_exception'] = {mo: m[0] == 'a' and m[1] in claims[k]}
        if h.get('rent') and not plain: P[f"h{k}a0"]['pre_subsidy_rent'] = h['rent']
        for u in sorted({a['mu'] for a in h['A']}): MU[f'm{k}_{u}'] = dict(members=[w(m) for m in h['M'] if m[0] == 'a' and h['A'][m[1]]['mu'] == u])
        for j in range(len(h['C'])): MU[f'm{k}c{j}'] = dict(members=[f'h{k}c{j}'])
        for u in sorted({a['tu'] for a in h['A']}): X[f't{k}_{u}'] = dict(members=[w(m) for m in h['M'] if (h['A'] if m[0] == 'a' else h['C'])[m[1]]['tu'] == u])
        F[f'f{k}'] = dict(members=who); H[f'h{k}'] = dict(members=who, state_name=h['st'])
        S[f's{k}'] = dict(members=who, takes_up_tanf_if_eligible=False, **(dict(meets_snap_categorical_eligibility={mo: False}, snap_utility_allowance={mo: 0}) if plain else {}))
    return dict(people=P, marital_units=MU, families=F, tax_units=X, spm_units=S, households=H)
def show(h): return (h['st'], h['kind'], 'ids ' + h['how'], [(a['s'], a['h'], a['e'], a['z'], a['u'], a['tu'], a['mu']) for a in h['A']], [(c['age'], c['par'], c['ids'], c['tu']) for c in h['C']], ''.join(m[0] + str(m[1]) for m in h['M']), h['rent'] // 12)
