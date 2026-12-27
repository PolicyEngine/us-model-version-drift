"""2,400 made-up families with at least one child adopted from foster care: what happens to them, the lawful amounts by hand, and what they enter.
No model code or parameter is read. Law: OAC 340:40-7-12(6), 340:40-3-1(a)(1)(D), 340:40-9-1(b), 340:40-9-2(d), (f), (g), Appendix C-4 and C-4-B.
Months run from 0 (January 2026) to 35 (December 2028)."""
import random
from hand import chart, entry, renewal, copay, r
RATE = {0: 38.0, 1: 38.0, 2: 33.6, 3: 31.5, 4: 31.5, 5: 22.8, 6: 22.8}   # three-star center, full time; 18.80 from 7 years
rate = lambda age: RATE.get(age, 18.8)
KINDS = ['Adopted child only', 'Another child in care all along', 'Another child without care', 'Another child whose care starts later',
         'Another child whose care ends', 'Two adopted children']
R = random.Random(20261228)

def income(s):   # around the three limits, never between the 85% limits of the two federal years
    e, n, c = entry(s, 13), renewal(s, 13), chart(s, 13); near = R.choice([-50, -1, 0, 1, 50])
    k = R.choice(['low', 'edge', 'mid', 'mid', 'mid', 'mid', 'top', 'high', 'high', 'over'])
    x = {'low': R.randint(r(e * .6), e), 'edge': e + near, 'mid': R.randint(e + 1, n), 'top': n + near, 'high': R.randint(n + 1, chart(s, 0)), 'over': R.randint(c + 1, r(c * 1.15))}[k]
    return x if not chart(s, 0) < x <= c else c + 1

def sibling(pattern):
    small = lambda: R.randint(1, 5)
    if pattern == 'all': return dict(kind='sibling', age=small(), care=(1, 1, 1))
    if pattern == 'none': return dict(kind='sibling', age=R.choice([R.randint(1, 6), R.randint(9, 14)]), care=(0, 0, 0))
    if pattern == 'later': return dict(kind='sibling', age=R.randint(0, 5), care=R.choice([(0, 1, 1), (0, 1, 1), (0, 0, 1)]), asks=R.choice(['in January', 'at the renewal']))
    if pattern == 'ends': return dict(kind='sibling', age=small(), care=R.choice([(1, 0, 0), (1, 1, 0)]))

def make(kind):
    kids = [dict(kind='adopted', age=R.choices([5, 4, 3], [6, 3, 1])[0], care=(1, 1, 1))]
    if kind == KINDS[1]: kids.append(sibling('all'))
    if kind == KINDS[2]: kids.append(sibling('none'))
    if kind == KINDS[3]:
        kids.append(sibling('later'))
        if R.random() < .3: kids.append(sibling('ends'))
    if kind == KINDS[4]: kids.append(sibling('ends'))
    if kind == KINDS[5]:
        kids.append(dict(kind='adopted', age=R.randint(2, 5), care=(1, 1, 1)))
        if R.random() < .3: kids.append(sibling(R.choice(['all', 'none', 'later', 'ends'])))
    s = R.randint(1 + len(kids), 8)
    f = dict(group=kind, size=s, kids=kids, days=R.choice([16, 20]), style=R.choices(['renewal month', 'after the case closes', 'sixth year'], [12, 7, 1])[0], speaks=False)
    x = income(s); f['income'] = [x] * 36
    f['t'] = t = 0 if R.random() < .2 else R.randint(0, 23)
    f['gap'] = R.choices([None, 0, R.randint(1, 9)], [82, 5, 13])[0]   # leaves at the end of a 12-month period and applies again so many months later
    if R.random() < .35:
        m = R.randint(t + 1, 35); f['income'] = [x] * m + [income(s)] * (36 - m)
    return f

def law(f):
    s, inc, K = f['size'], f['income'], f['kids']; n = len(K); N = range(n)
    adopted = [k['kind'] == 'adopted' for k in K]
    exempt, ends, lapse, late = [False] * n, [None] * n, [None] * n, [False] * n
    asked = [bool(k['care'][0]) for k in K]; since = [0] * n
    on, J, fixed, left = False, set(), None, False     # J: the children whose care is open on the family's income
    det = {f['t']: 'apply'}; rec, en, log, out, was = [], {}, {}, [], [[False] * 36 for _ in N]
    for m in range(36):
        y, x = m // 12, inc[m]; age = [k['age'] + y for k in K]; care = [bool(k['care'][y]) for k in K]
        for i in N:
            if not care[i]: J.discard(i); asked[i] = False
        if on and not J: on = False; fixed = None
        starts = [i for i in N if care[i] and not asked[i]]; what = det.pop(m, None)
        if what == 'due':
            if f['gap'] is not None and not left:
                left = True; exempt = [False] * n; on = False; J = set(); fixed = None; what = None
                if f['gap'] == 0: what = 'apply'
                elif m + f['gap'] < 36: det[m + f['gap']] = 'apply'
            else: what = 'renew' if on or any(exempt) else 'apply'
        ask = starts if what else [i for i in starts if m % 12 == 0 and (K[i].get('asks') == 'in January' or not any(m < d < m + 12 for d in det))]
        for i in ask: asked[i] = True; since[i] = m
        if ask and not what:                                            # a child is added in January, with no renewal due
            if on: J |= set(ask)
            elif any(exempt):
                if x <= entry(s, m): on = True; J = set(ask); fixed = copay(s, x)
            elif not det: what = 'apply'
        if what == 'apply':
            for i in N: exempt[i] = care[i] and adopted[i] and age[i] <= 5
            tested = {i for i in N if care[i] and not exempt[i]}
            on = bool(tested) and x <= entry(s, m); J = tested if on else set(); fixed = copay(s, x) if on else None
            log[m] = 'applies'; rec.append(m); en[m] = False
            if on or any(exempt): det[m + 12] = 'due'
        elif what == 'renew':
            ending = [i for i in N if exempt[i] and age[i] >= 6]; staying = [i for i in N if exempt[i] and age[i] <= 5]
            others = {i for i in N if care[i] and not exempt[i]}
            if on: on = x <= renewal(s, m); renewed = on                            # the case on the family's income renews
            else: on = bool(others) and x <= entry(s, m); renewed = False            # a child not in care on income so far has to enter
            J = others if on else set()
            for i in ending: lapse[i] = m
            wait = bool(ending) and not staying and not on and f['style'] == 'after the case closes'
            if ending and not wait:
                if on: J |= set(ending)                                             # added to the open case
                elif x <= entry(s, m): on = True; J = set(ending)                   # a new application, approved
                for i in ending:
                    if i in J: exempt[i] = False
                    else: ends[i] = m + 1                                           # refused: the old case closes at the end of the next month
            if wait:                                                                # applies when the old case has closed; the renewal month is not recorded
                for i in ending: ends[i] = m + 1; late[i] = True
                det[m + 2] = 'apply'; log[m] = 'exemption ends, applies later'
            else:
                rec.append(m); en[m] = bool(staying) or renewed
                log[m] = 'exemption ends' if ending else 'renews'
                if on or staying: det[m + 12] = 'due'
            fixed = copay(s, x) if on else None
        if on and x > chart(s, m): on = False; J = set(); fixed = None
        if on: J |= {i for i in N if care[i] and asked[i] and not exempt[i]}         # another child can be added to an open case (9-2(d))
        free = [i for i in N if care[i] and (exempt[i] or (adopted[i] and age[i] <= 5 and i not in J))]
        # a child whose care is not open is taken to ask as a new child each month, as the model does
        paid = {i for i in N if care[i] and asked[i] and i not in free and (i in J or x <= entry(s, m))}
        c = min(fixed, copay(s, x)) if on else copay(s, x); cost = lambda S: sum(rate(age[i]) for i in S) * f['days']
        out.append(round(cost(free) + max(cost(paid) - c, 0), 2))
        for i in N:
            was[i][m] = exempt[i]
            if ends[i] == m: exempt[i] = False; ends[i] = None
    f['exempt'] = [[adopted[i] and (K[i]['age'] + m // 12 <= 5 or (f['style'] != 'sixth year' and was[i][m] and (late[i] or lapse[i] is None or m < lapse[i]))) for m in range(36)] for i in N]
    f['recorded'] = sorted(set(rec)); f['enrolled'] = {str(m): v for m, v in en.items()} if f['speaks'] else {}; f['log'] = {str(k): v for k, v in log.items()}
    f['lapse'] = lapse; f['law'] = out; f['was'] = was; f['since'] = since       # since: the month in which a later child's care was approved or refused
    f['named'] = f['gap'] == 0 and left      # left and applied again in the very month of the renewal: the kind that the description names
    return f

def families():
    F = [law(make(k)) for k in KINDS for _ in range(400)]
    for f in R.sample(F, 48): f['speaks'] = True; law(f)
    for i, f in enumerate(F): f['id'] = i
    return F

month = lambda m: f'{2026 + m // 12}-{m % 12 + 1:02d}'
def situation(G):
    yr = lambda v: {'2026': v[0], '2027': v[1], '2028': v[2]}; same = lambda v: yr((v,) * 3)
    P, U, T, H = {}, {}, {}, {}
    adult = dict(age=yr((35, 36, 37)), weekly_hours_worked_before_lsr=same(40), employment_income=same(42000))
    for f in G:
        q = f"f{f['id']}"; ids = [q + '_a']; P[ids[0]] = adult
        for i, k in enumerate(f['kids']):
            days = [f['days'] if c else 0 for c in k['care']]
            p = dict(age=yr([k['age'] + y for y in range(3)]), ok_ccs_star_level={'2026-01': 'STAR_3'}, childcare_hours_per_day=yr([8 if d else 0 for d in days]), childcare_attending_days_per_month=yr(days))
            if k['kind'] == 'adopted': p['ok_ccs_financial_exemption'] = {month(m): 'ADOPTED_FROM_FOSTER_CARE' if e else 'NONE' for m, e in enumerate(f['exempt'][i])}
            ids.append(f'{q}_k{i}'); P[ids[-1]] = p
        if f['size'] > len(ids): ids.append(q + '_b'); P[ids[-1]] = adult
        while f['size'] > len(ids): ids.append(f'{q}_o{len(ids)}'); P[ids[-1]] = dict(age=yr((14, 15, 16)))
        u = dict(members=ids, spm_unit_pre_subsidy_childcare_expenses=same(48000), ok_ccs_countable_income={month(m): x for m, x in enumerate(f['income'])})
        if f['recorded']: u['ok_ccs_certified_assets'] = {month(m): 0 for m in f['recorded']}
        if f['enrolled']: u['ok_ccs_enrolled'] = {month(int(m)): v for m, v in f['enrolled'].items()}
        U[q] = u; T[q] = dict(members=ids); H[q] = dict(members=ids, state_code=same('OK'))
    return dict(people=P, spm_units=U, tax_units=T, households=H)
def groups(F):
    rest = [f for f in F if not f['speaks']]
    return [[f] for f in F if f['speaks']] + [rest[i:i + 60] for i in range(0, len(rest), 60)]

def one(size, kids, income, t=1, style='renewal month', gap=None, days=20):
    inc = income if isinstance(income, list) else [income] * 36
    return law(dict(group='', size=size, kids=[dict(kind='adopted' if k[0] == 'a' else 'sibling', age=k[1], care=k[2], **({'asks': k[3]} if len(k) > 3 else {})) for k in kids], days=days, style=style, speaks=False, income=inc, t=t, gap=gap))
A = (1, 1, 1)
CHECKS = [   # worked out by hand, one household at a time (month 15 is April 2027, 23 December 2027, 27 April 2028, 35 December 2028)
    ('sibling of 4 in care, 4,730', one(3, [('a', 5, A), ('s', 3, A)], 4730), {15: 810, 23: 810}),
    ('the same at 4,731', one(3, [('a', 5, A), ('s', 3, A)], 4731), {15: 0, 23: 0}),
    ('adopted child only, 3,008', one(2, [('a', 5, A)], 3008), {15: 246, 23: 246}),
    ('adopted child only, 3,009', one(2, [('a', 5, A)], 3009), {12: 456, 13: 456, 14: 456, 15: 0, 23: 0}),
    ('applies later', one(2, [('a', 5, A)], 3500, style='after the case closes'), {13: 456, 14: 456, 15: 0, 23: 0}),
    ('applies in January 2027', one(2, [('a', 5, A)], 3500, t=0), {12: 233, 23: 233, 24: 153, 35: 153}),
    ('household A', one(3, [('a', 5, A), ('s', 7, (0, 0, 0))], 4200), {12: 456, 14: 456, 15: 0, 23: 0, 35: 0}),
    ('household B', one(3, [('a', 5, A), ('a', 4, A)], 4200), {12: 912, 15: 456, 23: 456, 25: 456, 26: 456, 27: 0, 35: 0}),
    ('household B at 3,700 until 2027', one(3, [('a', 5, A), ('a', 4, A)], [3700] * 24 + [4200] * 12), {27: 556, 35: 556}),
    ('sister asks at the renewal', one(3, [('a', 5, A), ('s', 1, (0, 1, 1), 'at the renewal')], 4200), {12: 456, 15: 0, 23: 0}),
    ('sister asks in January', one(3, [('a', 5, A), ('s', 1, (0, 1, 1), 'in January')], 4200), {15: 852, 23: 852}),
    ('left and applies again in the same month', one(3, [('a', 5, A), ('s', 3, A)], 4200, gap=0), {15: 0, 23: 0}),
    ('4-year-old still exempt at the renewal', one(2, [('a', 3, A)], 3500), {13: 630, 23: 630}),
]
def check():
    wrong = [(name, m, a, f['law'][m]) for name, f, want in CHECKS for m, a in want.items() if abs(f['law'][m] - a) > .006]
    print('households by hand:', len(CHECKS), 'wrong:', wrong); return not wrong
