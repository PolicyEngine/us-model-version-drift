"""Made-up homes, the rules in my own words and the lawful amount. Written apart from the model's formula.
Homes: the 2,420 of the first count, the 2,860 of the check (both with parent ids) and 1,500 new ones without ids."""
import importlib.util, itertools, random, sys
sys.dont_write_bytecode = True
def load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
O = load('older', '/w/us-hub/fixes/repairs-1226/13072w/small/work/count.py')
K = load('check', '/w/us-hub/fixes/repairs-1226/13072x/small/check/homes.py')
HH = ['AR', 'GA', 'IL', 'IN', 'KY', 'MO']                                    # one claim for each household
CH = 'CA IA KS MT NC ND NJ NV OK SD TX UT VT WA WI WY'.split()               # one claim for each child under six
FREE = ['PA', 'OH']                                                         # no limit
# ---------- homes: A = adults (s study, h hours, pay a month, age, tu return, mu marriage), C = children (age, par = true parents at home, ids as entered, tu)
def month(st): return ('2026-08', 2026) if st == 'IN' else ('2027-01', 2027)
def older():
    out = []
    for h in O.homes():
        n = len(h['A'])
        A = [dict(s=a['study'] or '-', h=a['hours'], pay=a['pay'], age=a['age'], tu=a['tu'], mu=a['mu']) for a in h['A']]
        C = [dict(age=q['age'], par=q['parents'], ids=O.ids(h, q), tu=q['tu']) for q in h['C']]
        out.append(dict(st=h['st'], A=A, C=C, src='first'))
    return out
def check():
    return [dict(st=h['st'], A=h['A'], C=[dict(age=q['age'], par=q['par'], ids=K.ids(h, k), tu=q['tu']) for k, q in enumerate(h['C'])], src='check') for h in K.homes(130)]
def noids(n=1500, seed=20261227):
    """Homes without ids. The parents are known here and not in the entries."""
    r, out = random.Random(seed), []
    kinds = {'couple, joint': 22, 'couple, separate returns': 6, 'unmarried, children on one return': 15, 'unmarried, children on both returns': 9, 'two single parents': 14,
             'single parent and relative': 14, 'couple and relative': 6, 'couple and single parent': 6, 'two single parents and relative': 4, 'unmarried, one with another child': 4}
    while len(out) < n:
        st = (HH + CH)[len(out) % 22]; kind = r.choices(list(kinds), list(kinds.values()))[0]; A, C = [], []
        def adult(tu=None, mu=None):
            s = r.choices(['FT', 'PT', '-'], [60, 25, 15])[0]; h = r.randint(25, 40) if s == '-' else r.choices([0, r.randint(5, 19), r.randint(20, 28)], [45, 45, 10])[0]
            i = len(A); A.append(dict(s=s, h=h, pay=5 * round(h * r.uniform(8, 21) * 52 / 60), age=r.randint(20, 45), tu=i if tu is None else tu, mu=i if mu is None else mu)); return i
        def kid(par, tu): C.append(dict(age=r.choices([r.randint(0, 5), r.randint(6, 11), r.randint(12, 14)], [64, 28, 8])[0], par=list(par), tu=tu, ids=[0, 0]))
        many = lambda: r.choice([1, 1, 2])
        if kind.startswith('couple'):
            a = adult(); b = adult(a if 'separate' not in kind else None, a); [kid([a, b], r.choice([a, b]) if 'separate' in kind else a) for _ in range(many())]
        if kind.startswith('unmarried'):
            a, b = adult(), adult()
            if 'one return' in kind: [kid([a, b], a) for _ in range(many())]
            elif 'both' in kind: kid([a, b], a); kid([a, b], b)
            else: kid([a, b], r.choice([a, b])); kid([a], a)
        for _ in range({'two single parents': 2, 'single parent and relative': 1, 'couple and single parent': 1, 'two single parents and relative': 2}.get(kind, 0)):
            a = adult(); [kid([a], a) for _ in range(r.choice([1, 1, 1, 2]))]
        if kind.endswith('relative'): adult()
        if not any(a['s'] != '-' for a in A) or not any(q['age'] < 12 for q in C): continue
        o = list(range(len(A))); r.shuffle(o); pos = {a: k for k, a in enumerate(o)}
        for a in A: a['tu'], a['mu'] = pos[a['tu']], pos[a['mu']]
        for q in C: q['par'] = sorted(pos[i] for i in q['par']); q['tu'] = pos[q['tu']]
        out.append(dict(st=st, A=[A[i] for i in o], C=C, src='no ids', true=kind))
    return out
# ---------- amounts: wages only, no shelter costs, federal limits
def snap(st, size, pay):
    t = K.T[month(st)[1]]
    if size == 0 or pay > t['g'][size]: return 0
    net = max(0, pay * 4 // 5 - t['d'][size])
    if net > t['n'][size]: return 0
    b = max(0, t['m'][size] - -(-net * 3 // 10)); b = max(b, t['x']) if size <= 2 else b
    return max(b, 95) if st == 'NJ' and b >= 1 else b
needs = lambda a: a['s'] != '-' and a['h'] < 20
def line(h): return [i for i, a in enumerate(h['A']) if needs(a)]
def amount(h, ex):
    inn = [i for i, a in enumerate(h['A']) if not needs(a) or i in ex]
    return snap(h['st'], len(inn) + len(h['C']), sum(h['A'][i]['pay'] for i in inn))
def alone(h, i): return all(j == i or (b['tu'] != h['A'][i]['tu'] and b['mu'] != h['A'][i]['mu']) for j, b in enumerate(h['A']))
young = lambda q: q['age'] < 6
# ---------- the rules
def before(h):
    if not any(map(young, h['C'])): return set()
    return set(line(h)[:1] if h['st'] in ('MO', 'GA') else line(h))
def main(h):
    y = sum(map(young, h['C']))
    if h['st'] in FREE: return set(line(h)) if y else set()
    return set(line(h)[:min(y, 1) if h['st'] in HH else y])
def named(h, q): return [i - 1 for i in q['ids'] if 0 < i <= len(h['A'])]
def kin(h, q):
    """The parents whom the ids name at home. If only one is named, that parent's spouse too: a stepparent is a parent."""
    p = named(h, q); return p + [j for j, b in enumerate(h['A']) if len(p) == 1 and j != p[0] and b['mu'] == h['A'][p[0]]['mu']]
def by_ids(h):
    """Full-time only parents: S whom both ids show, U whose child has one id, beside S or beside a part-time only parent of a young child whom both ids show."""
    S, U, P = set(), set(), set()
    for q in h['C']:
        p = named(h, q)
        if young(q) and len(p) == 1 and 0 not in q['ids'] and alone(h, p[0]) and needs(h['A'][p[0]]): P.add(p[0])
        if q['age'] < 12 and len(p) == 1 and alone(h, p[0]) and needs(h['A'][p[0]]) and h['A'][p[0]]['s'] == 'FT': (U if 0 in q['ids'] else S).add(p[0])
    return S, (U - S if S | P and any(map(young, h['C'])) else set())
def new(h, literal=False):
    """The decision's order by trying every assignment: exempt parents first, then each open child gives one student a claim.
    literal: a child whose ids name a parent at home is closed to everybody else, also if that parent needs no claim."""
    S, U = by_ids(h)
    if h['st'] in FREE: return S | main(h)
    T = line(h)
    if not literal and not any(i for q in h['C'] for i in q['ids']) and len({h['A'][i]['mu'] for i in T}) == len(T): return main(h)   # no ids, nobody married to another student who needs a claim: the list order
    gone = set()
    for i in S | U:   # one child of their own, an older one if there is one
        own = [k for k, q in enumerate(h['C']) if q['age'] < 12 and named(h, q) == [i]]
        gone.add(max(own, key=lambda k: h['C'][k]['age']))
    need = [i for i in T if i not in S | U]; kids = [k for k, q in enumerate(h['C']) if young(q) and k not in gone]
    opts = []
    for k in kids:
        p = [i for i in kin(h, h['C'][k]) if i in need]
        opts.append([None] + (p if literal and kin(h, h['C'][k]) else need))
    best = None; cap = 1 if h['st'] in HH else 99
    for pick in itertools.product(*opts):
        got = [i for i in pick if i is not None]
        if len(set(got)) < len(got) or len(got) > cap: continue
        own = sum(i is not None and i in kin(h, h['C'][k]) for k, i in zip(kids, pick))
        key = (-len(got), -own, sorted((h['A'][i]['pay'], i) for i in got))
        if best is None or key < best[0]: best = (key, set(got))
    return S | U | (best[1] if best else set())
def law(h, limit=6):
    """Every child under six (limit) exempts one student and every child under 12 a full-time only parent, the child's parents first, up to the state's number.
    Of the assignments with the most exempt students the household takes the one with the most SNAP. True parents, whatever the ids say."""
    A, C, T = h['A'], h['C'], line(h); opts = []
    single = [q['par'][0] if q['age'] < 12 and len(q['par']) == 1 and q['par'][0] in T and A[q['par'][0]]['s'] == 'FT' and alone(h, q['par'][0]) else None for q in C]
    if h['st'] in FREE: return {i for i in single if i is not None} | main(h)
    for q, s in zip(C, single): opts.append([None] + ([('S', s)] if s is not None else []) + ([('C', i) for i in T] if q['age'] < limit else []))
    best = None
    for pick in itertools.product(*opts):
        got = {x[1] for x in pick if x}; claims = sum(1 for x in pick if x and x[0] == 'C')
        if len(got) < sum(1 for x in pick if x) or (h['st'] in HH and claims > 1): continue
        own = sum(1 for x, q in zip(pick, C) if x and x[1] in q['par']); key = (len(got), own, amount(h, got))
        if best is None or key > best[0]: best = (key, got)
    return best[1]
# ---------- kinds, from the entries alone
def kind(h):
    T = line(h); S, U = by_ids(h); y = [q for q in h['C'] if young(q)]
    if not T: return 'nobody needs an exemption'
    if h['src'] == 'no ids':
        returns = {h['A'][i]['tu'] for i in T}; kids = {q['tu'] for q in y}; married = len({h['A'][i]['mu'] for i in T}) < len(T)
        if len(T) == 1: lab = 'one student needs an exemption'
        elif len({a['mu'] for a in h['A']}) == 1: lab = 'a married couple alone'
        elif married: lab = 'a married couple and another adult'
        elif len(kids) == 0: lab = 'students who file apart'
        elif len(kids & returns) >= 2: lab = 'students who file apart, young children on more than one return'
        else: lab = 'students who file apart, young children on one return'
        return 'no ids: ' + lab + ('' if y else ' (no child under six)')
    if len(T) == 1: lab = 'one student needs an exemption'
    else:
        w = []
        for i in T:
            own = [q for q in h['C'] if i in kin(h, q)]; yo = [q for q in own if young(q)]
            if i in S: w.append('1 full-time only parent')
            elif i in U: w.append('6 student whose child has one id')
            elif any(len(kin(h, q)) == 2 for q in yo): w.append('2 parent of a couple')
            elif any(0 in q['ids'] for q in own if q['age'] < 12): w.append('6 student whose child has one id')
            elif yo: w.append('3 part-time only parent')
            elif own: w.append('4 student whose child is too old')
            else: w.append('5 student without a child')
        lab = ' + '.join(x[2:] for x in sorted(set(w)))
        if S and any(set(named(h, q)) & S and len(named(h, q)) == 2 for q in y): lab += ', a child is shared'
        if new(h) != new(h, True): lab += ' [a young child whom no named parent needs]'
    return lab + ('' if y else ' (no child under six)')
def show(h): return (h['st'], [(a['s'], a['h'], a['pay'], a['tu'], a['mu']) for a in h['A']], [(q['age'], q['par'], q['ids']) for q in h['C']])
def situation(hs):
    """One dict for core's SimulationBuilder. Categorical eligibility off, no utility allowance: the federal rules alone."""
    P, M, F, X, S, H = {}, {}, {}, {}, {}, {}
    for k, h in enumerate(hs):
        mo = h.get('mo') or month(h['st'])[0]; n = len(h['A']); A = [f'h{k}a{i}' for i in range(n)]; C = [f'h{k}c{j}' for j in range(len(h['C']))]
        for i, a in enumerate(h['A']):
            p = P[A[i]] = dict(person_id=i + 1, age=a['age'])
            if a['s'] != '-': p['is_full_time_college_student' if a['s'] == 'FT' else 'is_part_time_college_student'] = True
            if a['h']: p.update(weekly_hours_worked_before_lsr=a['h'], employment_income_before_lsr=a.get('year', a['pay'] * 12))
        for j, q in enumerate(h['C']):
            P[C[j]] = dict(person_id=n + j + 1, age=q['age'], **({} if h['src'] == 'no ids' else dict(parent_1_id=q['ids'][0], parent_2_id=q['ids'][1])))
        for u in sorted({a['mu'] for a in h['A']}): M[f'm{k}_{u}'] = dict(members=[A[i] for i, a in enumerate(h['A']) if a['mu'] == u])
        for c in C: M['m' + c] = dict(members=[c])
        for u in sorted({a['tu'] for a in h['A']}): X[f't{k}_{u}'] = dict(members=[A[i] for i, a in enumerate(h['A']) if a['tu'] == u] + [C[j] for j, q in enumerate(h['C']) if q['tu'] == u])
        F[f'f{k}'] = dict(members=A + C); H[f'h{k}'] = dict(members=A + C, state_code=h['st'])
        S[f's{k}'] = dict(members=A + C, tanf=0, meets_snap_categorical_eligibility={mo: False}, snap_utility_allowance={mo: 0})
    return dict(people=P, marital_units=M, families=F, tax_units=X, spm_units=S, households=H)
