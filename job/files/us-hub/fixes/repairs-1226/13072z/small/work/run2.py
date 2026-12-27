"""Hand rules only, no model: Georgia homes whose young children have one parent id. Which result for the other student?"""
import collections, importlib.util, sys
sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location('lib2', '/w/us-hub/fixes/repairs-1226/13072z/small/work/lib2.py'); L = importlib.util.module_from_spec(s); s.loader.exec_module(L)
H = L.georgia(6000, 99, True); N = range(len(H))
S = dict(before=[L.before(h) for h in H], main=[L.main(h) for h in H], last=[L.new(h, True) for h in H], closed=[L.new(h, one=True) for h in H], open=[L.new(h) for h in H], law=[L.law(h) for h in H]); AM = {k: [L.amount(h, x) for h, x in zip(H, v)] for k, v in S.items()}
def f(ix, a, b):
    z = collections.Counter()
    for i in ix: x, y, w = AM[a][i], AM[b][i], AM['law'][i]; p, q = abs(x - w), abs(y - w); z['m'] += x != y; z['r'] += p == 0 < q; z['f'] += p > q; z['s'] = max(z['s'], 12 * (p - q))
    return f"moved {z['m']}, {z['r']}:{z['f']}" + (f" = {z['r'] / z['f']:.1f}" if z['f'] else '') + f", step a year {z['s']}"
def lab(h):
    p = L.named(h, h['C'][0])[0]; T = L.line(h); a = h['A'][p]
    return ('the named parent needs a claim' if p in T else 'the named parent needs none (no student, or 20 hours)') + (', full-time' if p in T and a['s'] == 'FT' else ', part-time' if p in T else '') + (' | nobody else needs one' if not [i for i in T if i != p] else '')
truth = ["the child's other parent lives there" if any(len(q['par']) == 2 for q in h['C']) else "relatives only" for h in H]; K = [lab(h) for h in H]
for k in ['ALL'] + sorted(set(K)):
    ix = [i for i in N if k in ('ALL', K[i])]; print(f'{k} | homes {len(ix)}')
    for n in ('last', 'closed', 'open'):
        print(f'   {n}: against before/main {f(ix, n, "main")}', '||', ' || '.join(f'{t}: {f([i for i in ix if truth[i] == t], n, "main")}' for t in sorted(set(truth))), flush=True)
print('before is main in every home:', AM['before'] == AM['main'])
