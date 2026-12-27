"""Counts only, arithmetic only: 2,420 made-up homes with parent ids, five rules against the lawful amount, by kind of home."""
import collections, importlib.util, itertools, sys
sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location('c', '/w/us-hub/fixes/repairs-1226/13072w/small/work/count.py')
c = importlib.util.module_from_spec(s); s.loader.exec_module(c)
H = c.homes()
need, young = c.needs, c.young
def by_ids(h):
    """students who are a child's only parent at home by both ids: full-time (child under 12), part-time (child under 6); and S's young children"""
    A, C = h['A'], h['C']; S, P, mine = set(), set(), []
    for q in C:
        a, b = c.ids(h, q); i = a - 1
        alone = sum(x['mu'] == A[i]['mu'] for x in A) == 1 and sum(x['tu'] == A[i]['tu'] for x in A) == 1
        if b >= 91 and alone and need(A[i]):
            if A[i]['study'] == 'FT' and q['age'] < 12: S.add(i)
            if A[i]['study'] == 'PT' and young(q): P.add(i)
    for q in C:
        a, b = c.ids(h, q)
        if young(q) and b >= 91 and a - 1 in S: mine.append(q)
    return S, P, mine
def r62(h):
    if not any(map(young, h['C'])): return set()
    got = [i for i, a in enumerate(h['A']) if need(a)]
    return set(got[:1] if h['st'] in ('MO', 'GA') else got)
def v1(h):
    """S exempt; the others share the claims on the young children who are not S's, in list order"""
    S, P, mine = by_ids(h); y = sum(map(young, h['C'])) - len(mine)
    lim = min(y, 1) if h['st'] in c.HH else y
    return S | set([i for i, a in enumerate(h['A']) if need(a) and i not in S][:lim])
def v2(h): return by_ids(h)[0] | c.by_main(h) | c.by_new(h, True)
def v3(h): return by_ids(h)[0] | r62(h)
RULES = dict(old=lambda h: c.by_new(h, True), v1=v1, v2=v2, v3=v3)
def ways(h, wide, strict=False):
    A, C = h['A'], h['C']; Y = [q for q in C if young(q)]
    single = lambda care: {q['parents'][0] for q in C if q['age'] < 12 and len(q['parents']) == 1 and need(A[q['parents'][0]]) and A[q['parents'][0]]['study'] == 'FT'
                           and (not strict or not young(q) or care[[k for k, z in enumerate(Y) if z is q][0]] == q['parents'][0])}
    out = []
    for care in itertools.product(*[(range(len(A)) if wide else q['parents']) for q in Y]):
        S = single(care); cl = {i for i in care if need(A[i])} - S
        if h['st'] in c.CH or not cl: out.append((1, S | cl))
        else: out += [(1 / len(cl), S | {i}) for i in sorted(cl)]
    t = sum(w for w, _ in out)
    return [(w / t, x) for w, x in out]
def kind(h):
    A, C = h['A'], h['C']; S, P, mine = by_ids(h); cl = {i for i, a in enumerate(A) if need(a)}; O = cl - S - P; k = set()
    for i in O:
        q = [x for x in C if i in x['parents']]
        k.add('co-parent' if any(len(x['parents']) > 1 and x['age'] < 12 for x in q) else 'one id' if any(x['one_id'] for x in q) else 'own child too old' if q else 'no child')
    if len(cl) < 2 and not S: return 'one or no claimant'
    lab = '+'.join((['FT single'] if S else []) + (['PT single' + ('s' if len(P) > 1 else '')] if P else []) + sorted(k))
    if S and any(len(x['parents']) > 1 and young(x) and i in x['parents'] for i in S for x in C): lab += ' (single also shares a child)'
    if not any(map(young, C)): lab = 'no child under six: ' + lab
    return lab
if __name__ == '__main__':
    R = {r: [f(h) for h in H] for r, f in RULES.items()}
    base = {'62': [r62(h) for h in H], 'main': [c.by_main(h) for h in H]}
    K = [kind(h) for h in H]; am = lambda h, x: c.amount(h, x)
    for rd, args in (('A parent', (False,)), ('B any adult', (True,)), ('C any adult, one responsible person per child', (True, True))):
        W = [ways(h, *args) for h in H]
        for ref in ('62', 'main'):
            print(f'\n=== {rd} | against {ref}: right / comes right / right before, not now / nearer / further / largest step away a year')
            for lab in sorted(set(K)) + ['ALL', 'ALL FT single']:
                idx = [k for k in range(len(H)) if lab == 'ALL' or K[k] == lab or lab == 'ALL FT single' and 'FT single' in K[k]]
                print(f'{len(idx):5d} {lab}')
                for r in (*RULES, 'main' if ref == '62' else '62'):
                    z = [0.0] * 6; mv = 0
                    for k in idx:
                        h = H[k]; n = am(h, (R[r] if r in R else base[r])[k]); b = am(h, base[ref][k]); mv += n != b
                        for w, x in W[k]:
                            l = am(h, x); dn, db = abs(n - l), abs(b - l)
                            z[0] += w * (dn == 0); z[1] += w * (dn == 0 < db); z[2] += w * (db == 0 < dn); z[3] += w * (dn < db); z[4] += w * (dn > db); z[5] = max(z[5], 12 * (dn - db))
                    print(f"        {r:5s} moved {mv:4d} | " + ' '.join(f'{v:7.1f}' for v in z))
    print('\n=== homes with all ids where the old rule is further than 62 in every way')
    L = []
    for k, h in enumerate(H):
        n, b = am(h, R['old'][k]), am(h, base['62'][k]); l = {am(h, x) for rd in ((False,), (True,)) for _, x in ways(h, *rd)}
        if all(abs(n - x) > abs(b - x) for x in l):
            L.append((12 * max(abs(n - x) - abs(b - x) for x in l), any(q['one_id'] for q in h['C']), K[k], h['st'], [(a['study'], a['hours'], a['pay'], a['age'], a['tu']) for a in h['A']], [(q['age'], q['parents'], q['tu']) for q in h['C']],
                      '62', b, 'main', am(h, base['main'][k]), 'old', n, 'v1', am(h, R['v1'][k]), 'v2', am(h, R['v2'][k]), 'law A', sorted({am(h, x) for _, x in ways(h, False)}), 'law B', sorted(l)))
    L.sort(key=lambda x: (x[1], -x[0])); print(len(L), sum(not x[1] for x in L)); [print(x) for x in L[:12]]
