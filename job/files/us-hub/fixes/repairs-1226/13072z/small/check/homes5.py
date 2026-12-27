"""Made-up homes with the members in any order, and the rule of the description and the lawful amount in my own words. June 2025, 48 states, no shelter costs, no utility allowance, federal income limits."""
import itertools, random
ONE = ['GA', 'MO', 'AR', 'IL', 'IN']; EACH = ['CA', 'KS', 'MT', 'NC', 'ND', 'OK', 'SD', 'UT', 'WA', 'WI']; NONE = ['OH', 'PA']
COST = dict(CA=40, GA=40, IN=40, KS=25, OH=50, OK=50, SD=55, UT=40, WA=50)
MAX = [0, 292, 536, 768, 975, 1158, 1390, 1536, 1756, 1976]; DED = [0, 204, 204, 204, 217, 254, 291, 291, 291, 291]
NET = [0, 1255, 1704, 2152, 2600, 3049, 3497, 3945, 4394, 4843]; GROSS = [0, 1632, 2215, 2798, 3380, 3963, 4546, 5129, 5712, 6295]
MO = '2025-06'
# a home: st; M = members in list order: dict(k='a', s FT/PT/-, h hours, e wages, u alimony, z self-employment a month, tu, mu) or dict(k='c', age, ids=[x, y] (index of the adult's name, 0 unknown, 'x' elsewhere), par = true parents at home (names), tu = name of the filer)
def adults(h): return [m for m in h['M'] if m['k'] == 'a']
def kids(h): return [m for m in h['M'] if m['k'] == 'c']
def needs(a): return a['s'] != '-' and a['h'] < 20
def earned(h, a): return a['e'] + a['z'] * (100 - COST.get(h['st'], 0)) / 100
def score(h, a): return round(80 * earned(h, a) + 100 * a['u'])
def amount(h, ex):
    inn = [a for a in adults(h) if not needs(a) or a['n'] in ex]; n = len(inn) + len(kids(h)); e = sum(earned(h, a) for a in inn); u = sum(a['u'] for a in inn)
    if e + u > GROSS[n]: return 0
    net = max(0, .8 * e + u - DED[n])
    if net > NET[n]: return 0
    cut = -(-round(net * 30, 6) // 100); b = max(0, MAX[n] - int(cut))
    return max(b, 23) if n <= 2 else b
def spouse(h, a): return next((b for b in adults(h) if b is not a and b['mu'] == a['mu']), None)
def alone(h, a): return all(b is a or (b['mu'] != a['mu'] and b['tu'] != a['tu']) for b in adults(h))
def rule(h, listed_if_open=False, older=False):
    """The description, read as a list of steps."""
    A = adults(h); C = kids(h); by = {a['n']: a for a in A}; T = [a['n'] for a in A if needs(a)]; Y = [c for c in C if c['age'] < 6]
    home = lambda c: [i for i in c['ids'] if i in by]
    known = lambda c: 0 not in c['ids']
    only = lambda c: home(c)[0] if known(c) and len(home(c)) == 1 and alone(h, by[home(c)[0]]) else None
    S = {n for n in T if by[n]['s'] == 'FT' and any(c['age'] < 12 and only(c) == n for c in C)}
    if h['st'] in NONE: return S | (set(T) if Y else set())
    halves = {n for n in T if by[n]['s'] == 'FT' and alone(h, by[n]) and any(c['age'] < 12 and not known(c) and home(c) == [n] for c in C)}
    shown = S or any(only(c) in T for c in Y if only(c))
    U = halves - S if shown and Y else set()
    used = []
    for n in S | U:
        own = [c for c in C if c['age'] < 12 and home(c) == [n]]; used.append(max(own, key=lambda c: c['age']))
    left = [c for c in Y if not any(c is d for d in used)]; need = [n for n in T if n not in S | U]
    if not left or not need: return S | U
    listed = list(need)
    for i, a in enumerate(need):
        s = spouse(h, by[a])
        if s and s['n'] in need[i + 1:]:
            j = need.index(s['n'])
            if score(h, s) < score(h, by[a]): listed[i], listed[j] = listed[j], listed[i]
    byincome = sorted(need, key=lambda n: (score(h, by[n]), T.index(n)))
    full = all(any(c['ids']) for c in Y); order = byincome if full else listed
    free = halves if not older or S | U else halves | {n for n in T if by[n]['s'] == 'FT' and alone(h, by[n]) and any(c['age'] < 12 and c['ids'] == [0, 0] and c['tu'] == by[n]['tu'] for c in C)}
    def parents(c):
        p = home(c)
        if len(p) == 1 and spouse(h, by[p[0]]): p = p + [spouse(h, by[p[0]])['n']]
        return p
    best = None
    for pick in itertools.product(*[[None] + need for _ in left]):
        got = [n for n in pick if n]
        if len(set(got)) < len(got) or (h['st'] in ONE and len(got) > 1): continue
        own = [bool(n) and n in parents(c) for c, n in zip(left, pick)]
        if h['st'] == 'GA' and all(known(c) and home(c) for c in Y) and any(n and not o and n not in free for n, o in zip(pick, own)): continue
        seat = listed if h['st'] == 'GA' and not any(own) else order
        key = (len(got), 0 if listed_if_open and not full else sum(own), [-seat.index(n) for n in sorted(got, key=seat.index)])
        if best is None or key > best[0]: best = (key, set(got))
    return S | U | best[1]
def law(h, care=False):
    """True parents. As many students as possible, a child's parents first, then the household's choice (the most SNAP). Georgia: only a parent. care: in Washington, Illinois and Arkansas the parent with fewer hours of work gives the care."""
    A = adults(h); C = kids(h); by = {a['n']: a for a in A}; T = [a['n'] for a in A if needs(a)]; Y = any(c['age'] < 6 for c in C)
    def par(c): p = list(c['par']); s = spouse(h, by[p[0]]) if len(p) == 1 else None; return p + ([s['n']] if s else [])
    sing = {n for n in T if by[n]['s'] == 'FT' and alone(h, by[n]) and any(c['age'] < 12 and c['par'] == [n] for c in C)}
    if h['st'] in NONE: return sing | (set(T) if Y else set())
    opts = []
    for c in C:
        o = [None] + [('S', n) for n in sing if c['age'] < 12 and c['par'] == [n]]
        if c['age'] < 6:
            w = [n for n in T if h['st'] != 'GA' or n in par(c)]
            if care and h['st'] in ('WA', 'IL', 'AR'):
                p = [n for n in par(c) if n in T]
                if len(p) == 2 and by[p[0]]['h'] != by[p[1]]['h']: w = [min(p, key=lambda n: by[n]['h'])]
            o += [('C', n) for n in w]
        opts.append(o)
    best = None
    for pick in itertools.product(*opts):
        got = [x[1] for x in pick if x]
        if len(set(got)) < len(got) or (h['st'] in ONE and sum(1 for x in pick if x and x[0] == 'C') > 1): continue
        key = (len(got), sum(1 for x, c in zip(pick, C) if x and x[1] in par(c)), amount(h, set(got)))
        if best is None or key > best[0]: best = (key, set(got))
    return best[1]
def first(h, was=False):   # main; was: before #13072, where only Missouri and Georgia had one claim
    T = [a['n'] for a in adults(h) if needs(a)]; y = sum(c['age'] < 6 for c in kids(h))
    if not y: return set()
    if was: return set(T[:1]) if h['st'] in ('MO', 'GA') else set(T)
    return set(T) if h['st'] in NONE else set(T[:1] if h['st'] in ONE else T[:y])
def draw(r, st):
    """Two to four adults, one to four children. Ids: all, or some children with one or none. Members in any order."""
    names = ['p', 'q', 'r', 's'][:r.choice([2, 2, 2, 3, 3, 4])]; A = {}
    for n in names:
        s = r.choice(['FT', 'FT', 'FT', 'PT', 'PT', '-']); hr = r.randint(25, 38) if s == '-' else r.choice([0, 0, r.randint(5, 19), r.randint(5, 19), r.randint(20, 27)])
        way = r.random(); e = 5 * r.randint(2 * hr, 5 * hr) if hr else 0
        A[n] = dict(k='a', n=n, s=s, h=hr, e=0 if way < .15 else e, z=100 * r.randint(1, 36) if way < .15 and hr else 0, u=20 * r.randint(5, 120) if r.random() < .2 else 0, tu=n, mu=n)
    if r.random() < .4: A['q']['mu'] = 'p'; A['q']['tu'] = r.choice(['p', 'p', 'q'])
    C = []; how = r.choice(['all', 'all', 'one', 'none', 'mixed'])
    for k in range(r.choice([1, 1, 2, 2, 3, 4])):
        par = r.sample(names, r.choice([1, 1, 2]))
        if len(par) == 2 and A['q']['mu'] == 'p' and len({'p', 'q'} & set(par)) == 1: par = par[:1]
        par = sorted(par, key=names.index); w = how if how != 'mixed' else r.choice(['all', 'one', 'none'])
        ids = [par[0], par[1] if len(par) == 2 else 'x'] if w == 'all' else [r.choice(par), 0] if w == 'one' else [0, 0]
        C.append(dict(k='c', n=f'c{k}', age=r.choice([0, 1, 2, 3, 4, 5, 5, 6, 8, 11, 12]), par=par, ids=ids, tu=A[par[0]]['tu']))
    M = list(A.values()) + C; r.shuffle(M)
    return dict(st=st, M=M)
def homes(n, seed, states=None):
    r = random.Random(seed); H = []; S = states or ONE * 2 + EACH + NONE
    while len(H) < n:
        h = draw(r, S[len(H) % len(S)])
        if any(needs(a) for a in adults(h)): H.append(h)
    return H
def situation(hs, mo=MO, tail=False):
    """tail: one more person in a household of their own at the end of the list."""
    P, U, F, X, S, D = {}, {}, {}, {}, {}, {}
    for k, h in enumerate(hs):
        N = {m['n']: f"h{k}{m['n']}" for m in h['M']}; num = {m['n']: i + 1 for i, m in enumerate(h['M'])}
        for m in h['M']:
            p = P[N[m['n']]] = dict(person_id=num[m['n']], age=m['age'] if m['k'] == 'c' else 30)
            if m['k'] == 'a':
                if m['s'] != '-': p['is_full_time_college_student' if m['s'] == 'FT' else 'is_part_time_college_student'] = True
                if m['h']: p['weekly_hours_worked_before_lsr'] = m['h']
                for name, key in (('employment_income_before_lsr', 'e'), ('alimony_income', 'u'), ('self_employment_income_before_lsr', 'z')):
                    if m[key]: p[name] = round(m[key] * 12, 2)
                U.setdefault(f"m{k}{m['mu']}", dict(members=[]))['members'].append(N[m['n']])
            else:
                for i, v in enumerate(m['ids']):
                    if v: p[f'parent_{i + 1}_id'] = 90 + i if v == 'x' else num[v]
                U[f"m{k}{m['n']}"] = dict(members=[N[m['n']]])
        for m in h['M']: X.setdefault(f"t{k}{m['tu']}", dict(members=[]))['members'].append(N[m['n']])
        al = list(N.values()); F[f'f{k}'] = dict(members=al); D[f'd{k}'] = dict(members=al, state_code=h['st'])
        S[f's{k}'] = dict(members=al, tanf=0, meets_snap_categorical_eligibility={mo: False}, snap_utility_allowance={mo: 0})
    if tail:
        P['zz'] = dict(person_id=1, age=70)
        for d in (U, F, X, S, D): d['zz'] = dict(members=['zz'])
        D['zz']['state_code'] = 'OH'
    return dict(people=P, marital_units=U, families=F, tax_units=X, spm_units=S, households=D)
def show(h): return h['st'] + ' ' + ' '.join(f"{m['n']}[{m['s']} {m['h']}h e{m['e']} u{m['u']} z{m['z']} t{m['tu']} m{m['mu']}]" if m['k'] == 'a' else f"{m['n']}[{m['age']} ids {m['ids']} par {''.join(m['par'])} t{m['tu']}]" for m in h['M'])

def mixed(n, seed):
    """One child under six has ids that name somebody at home, another has none. Two or more students who need a claim, none of them married to each other."""
    r = random.Random(seed); H = []; S = ONE * 2 + EACH
    while len(H) < n:
        h = draw(r, S[len(H) % len(S)])
        for c in kids(h):
            if r.random() < .5: c['ids'] = [c['par'][0], c['par'][1] if len(c['par']) == 2 else 'x']
            else: c['ids'] = [0, 0]
        Y = [c for c in kids(h) if c['age'] < 6]; T = [a for a in adults(h) if needs(a)]
        if any(any(c['ids']) for c in Y) and any(not any(c['ids']) for c in Y) and len(T) > 1 and not any(spouse(h, a) in T for a in T): H.append(h)
    return H
def beside(n, seed):
    """Georgia: p is the only parent at home of one or two children under six, with both ids. q studies full-time and has a child of 6 to 11 on the own return, without ids. In half of the homes p is that child's other parent."""
    r = random.Random(seed); H = []
    while len(H) < n:
        def adult(n_, s): hr = r.randint(25, 38) if s == '-' else r.choice([0, r.randint(5, 19)]); return dict(k='a', n=n_, s=s, h=hr, e=5 * r.randint(2 * hr, 5 * hr) if hr else 0, z=0, u=0, tu=n_, mu=n_)
        p, q = adult('p', r.choice(['-', '-', 'PT', 'FT'])), adult('q', 'FT')
        C = [dict(k='c', n=f'c{k}', age=r.randint(0, 5), par=['p'], ids=['p', 'x'], tu='p') for k in range(r.choice([1, 1, 2]))]
        C.append(dict(k='c', n='d', age=r.randint(6, 11), par=['p', 'q'] if len(H) % 2 else ['q'], ids=[0, 0], tu='q')); M = [p, q] + C; r.shuffle(M); H.append(dict(st='GA', M=M))
    return H
