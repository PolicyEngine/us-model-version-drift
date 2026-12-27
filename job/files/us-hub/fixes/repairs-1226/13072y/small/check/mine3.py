"""The builder's own generator for homes without ids, drawn 40,000 times instead of 1,500: only the kind of a married couple and another adult who all need a claim. Hand rules only."""
import collections, importlib.util, sys
sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location('lib', '/w/us-hub/fixes/repairs-1226/13072y/small/work/lib.py'); L = importlib.util.module_from_spec(s); s.loader.exec_module(L)
def pair(h):
    """List order between people who aren't married to each other. Of two spouses, the one with the lower income stands first."""
    T = L.line(h); A = h['A']; y = sum(map(L.young, h['C'])); o = list(T)
    for i in T:
        for j in T:
            if i < j and A[i]['mu'] == A[j]['mu'] and A[j]['pay'] < A[i]['pay']: a, b = o.index(i), o.index(j); o[a], o[b] = o[b], o[a]
    return set(o[:min(y, 1) if h['st'] in L.HH else y])
for seed, n in ((20261227, 1500), (5, 40000), (6, 40000)):
    H = [h for h in L.noids(n, seed) if L.kind(h).startswith('no ids: a married couple and another adult')]
    S = {k: [f(h) for h in H] for k, f in dict(before=L.before, main=L.main, now=L.new, pair=pair, law=L.law).items()}; AM = {k: [L.amount(h, x) for h, x in zip(H, v)] for k, v in S.items()}
    def f(ix, a, b):
        z = collections.Counter()
        for i in ix:
            x, y, w = AM[a][i], AM[b][i], AM['law'][i]; p, q = abs(x - w), abs(y - w); z['m'] += x != y; z['r'] += p == 0 < q; z['f'] += p > q; z['s'] = max(z['s'], 12 * (p - q))
        return f"moved {z['m']}, {z['r']}:{z['f']}" + (f" = {z['r'] / z['f']:.1f}" if z['f'] else '') + f", step a year {z['s']}"
    third = [next(i for i in range(len(h['A'])) if sum(b['mu'] == h['A'][i]['mu'] for b in h['A']) == 1) for h in H]
    lists = ['the third student lists a young child' if any(L.young(q) and q['tu'] == h['A'][t]['tu'] for q in h['C']) else 'the third student lists no young child' for h, t in zip(H, third)]
    for name, ix in [('ALL', range(len(H)))] + [(x, [i for i, y in enumerate(lists) if y == x]) for x in sorted(set(lists))] + [('true: ' + x, [i for i, h in enumerate(H) if h['true'] == x]) for x in sorted({h['true'] for h in H})]:
        print(f'{n} drawn | {name} | homes {len(ix)}')
        for a in ('now', 'main', 'pair'): print(f'    {a}: against before {f(ix, a, "before")} | against main {f(ix, a, "main")}', flush=True)
