"""On a GitHub runner: chosen homes for the kinds that the entries leave open, and a larger random draw of only these kinds, on main and on the commit, against the rule in rule.py."""
import collections, hashlib, importlib.util, itertools, json, os, pathlib, random, re, subprocess, sys, time
sys.dont_write_bytecode = True
W = pathlib.Path('/w/us-hub/fixes/followups-1227/13072z-open')
NEEDED = ['/w/us-hub/fixes/followups-1227/13072z-open/count/rule.py']
s_ = importlib.util.spec_from_file_location('rule', NEEDED[0]); L = importlib.util.module_from_spec(s_); s_.loader.exec_module(L)
clock = time.time(); say = lambda *a: print(f'[{time.time() - clock:.0f} s]', *a, flush=True)
CORE = next(p for p in sys.path if '/runtime/core-' in p); TR = pathlib.Path('/w/trees'); word = lambda n: (W / 'probe' / n).read_text().split()[0]
BASE, HEAD, SEED, COUNT = word('base'), word('head'), 20261228, 2400
print('rule', hashlib.sha256(pathlib.Path(NEEDED[0]).read_bytes()).hexdigest(), 'seed', SEED, 'homes', COUNT, 'months', L.MONTHS, 'core', CORE)
def fetch(t, sha):
    for _ in range(3):
        if not subprocess.run(['git', '-C', str(t), 'fetch', '-q', '--depth', '1', 'https://github.com/PolicyEngine/policyengine-us', sha]).returncode: return
        time.sleep(20)
for name in ('main', 'now'):
    t = TR / name; subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    fetch(t, BASE); g('checkout', '-q', 'FETCH_HEAD')
    if name == 'now': g('apply', '--index', str(W / 'probe/change.patch')); print("tree is the commit's tree:", g('write-tree') == word('tree.txt'), HEAD, flush=True)
    print(name, 'version', re.search(r'(?m)^version = "(.+)"', (t / 'pyproject.toml').read_text())[1])
MODEL = """
import json, os, sys
import numpy as np
sys.path[:0] = [%r, %r]; os.chdir(%r)
from policyengine_core.simulations import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem
tbs = CountryTaxBenefitSystem(); out = []; plain = [v for v in tbs.variables.values() if v.is_input_variable()]
for g in json.load(open(%r)):
    b = SimulationBuilder(); b.set_default_period(g['mo'][:4]); s = b.build_from_dict(tbs, g['sit']); s.default_calculation_period = b.default_period; stored = skipped = 0
    if g.get('defaults'):
        entered = {k for e in g['sit'].values() for x in e.values() for k in x}
        for v in plain:
            if v.name in entered: continue
            n = s.populations[v.entity.key].count; d = v.default_value
            a = np.array([d.name] * n) if hasattr(d, 'name') else np.array([d] * n)
            try: s.set_input(v.name, 'ETERNITY' if v.definition_period == 'eternity' else g['mo'][:4], a); stored += 1
            except Exception as e: skipped += 1; print('not stored', v.name, repr(e)[:120], file=sys.stderr)
    out.append(dict(snap=[float(x) for x in s.calculate('snap', g['mo'])], bad=[bool(x) for x in s.calculate('is_snap_ineligible_student', g['mo'])], who=list(g['sit']['people']), units=list(g['sit']['spm_units']), stored=stored, skipped=skipped))
json.dump(out, open(%r, 'w'))
"""
def model(tree, jobs, tag):
    i, o, t = f'/w/in-{tag}.json', f'/w/out-{tree}-{tag}.json', str(TR / tree); pathlib.Path(i).write_text(json.dumps(jobs)); r = subprocess.run([sys.executable, '-I', '-B', '-c', MODEL % (CORE, t, t, i, o)], capture_output=True, text=True)
    if r.returncode: print(tree, tag, 'FAILED', r.stderr[-3500:], flush=True); raise SystemExit(1)
    if 'not stored' in r.stderr: print(tree, tag, r.stderr[:1500])
    return json.load(open(o))
def run(tree, H, mo, tag, plain=False, ids='ids', claims=None, order=None, size=700, defaults=False):
    """Amount and exempt students of each home. Homes with and without parent ids stand in runs of their own, because person_id has a formula."""
    order = list(range(len(H))) if order is None else order; groups = []
    for known in (True, False):
        ix = [i for i in order if any(any(c[ids]) for c in H[i]['C']) == known]; groups += [ix[k:k + size] for k in range(0, len(ix), size)]
    R = model(tree, [dict(mo=mo, defaults=defaults, sit=L.situation([H[i] for i in ix], mo, plain, ids, claims and [claims[i] for i in ix])) for ix in groups], tag); am, ex = {}, {}
    for ix, z in zip(groups, R):
        for k, i in enumerate(ix): am[i] = round(z['snap'][k], 2); ex[i] = set()
        for w, b in zip(z['who'], z['bad']):
            q = re.fullmatch(r'h(\d+)a(\d+)', w)
            if q and L.needs(H[ix[int(q[1])]]['A'][int(q[2])]) and not b: ex[ix[int(q[1])]].add(int(q[2]))
    if defaults: print('   defaults stored for', R[0]['stored'], 'inputs a run, not stored', R[0]['skipped'])
    return am, ex
# ---------- single homes: members in the order of the list
A = lambda s, tu, mu, e=0, h=0, u=0, age=30: ('a', dict(s=s, h=h, e=e, z=0, u=u, age=age, tu=tu, mu=mu)); C = lambda age, tu, *ids: ('c', dict(age=age, tu=tu, ids=list(ids) or [0, 0], par=[]))
def one(st, *m): return dict(st=st, kind='', how='', rent=0, A=[x for k, x in m if k == 'a'], C=[x for k, x in m if k == 'c'], M=[(k, sum(1 for q in m[:i] if q[0] == k)) for i, (k, _) in enumerate(m)])
F = 'FT'; P = 'PT'
base_ = L.situation
def shared(hs, mo, plain, ids='ids', claims=None):   # rent by the adult who pays it
    z = base_(hs, mo, plain, ids, claims)
    for k, h in enumerate(hs):
        for i, a in enumerate(h['A']):
            if a.get('r'): z['people'][f'h{k}a{i}']['pre_subsidy_rent'] = a['r'] * 12
    return z
L.situation = shared
def pays(x, r): x[1]['r'] = r; return x
ks = lambda p, q: one('KS', pays(A(F, 0, 0, 465, 12, 640), p), pays(A(P, 0, 0, 690, 9), q), C(2, 0, 1, 2))
print('\n### rent and who pays it, Kansas, June 2025, state rules: main | now | if the first claims | if the second claims')
for name, h in (('all by the first', ks(1375, 0)), ('half each', ks(687.5, 687.5)), ('all by the second', ks(0, 1375)), ('no rent', ks(0, 0))):
    print('  ', name, '|', *(run('main', [h], '2025-06', 'rent')[0][0],), '|', run('now', [h], '2025-06', 'rent')[0][0], '|', *(run('main', [h], '2025-06', 'rent', claims=[c])[0][0] for c in ({0}, {1})), flush=True)
one_id = lambda *i: one('KS', A(P, 0, 0), A(P, 1, 1, 1950, 15), C(3, 1, *i)); trio = lambda *i: one('KS', A(F, 0, 0, 600, 10), A(F, 0, 0), A(F, 1, 1, 600, 10), C(3, 1, *i)); two = lambda *i: one('IN', A(P, 0, 0), C(2, 0, *i), A(P, 1, 1, 1950, 15), C(3, 1, 2, 91)); wa = lambda *i: one('WA', A(F, 0, 0, 1950, 15), A(F, 1, 1), C(3, 0, *i)); kin = lambda *i: one('KS', A(F, 0, 0, 1950, 15), A(F, 1, 1), C(8, 1, *i))
print('\n### June 2025, federal limits, no shelter costs: main | now')
for name, h in (('Kansas, two unmarried part-time students, the second with $1,950, child of 3: only the id of the second', one_id(2, 0)), ('both ids', one_id(1, 2)), ('ids of the second and somebody elsewhere', one_id(2, 91)), ('no ids', one_id()),
                ('Kansas, a couple with $600 and $0, a relative with $600 whose return lists a child of 3: no ids', trio()), ('ids of the relative and somebody elsewhere', trio(3, 91)), ('ids of the couple', trio(1, 2)),
                ('Indiana, child of 2 without ids', two()), ('Indiana, child of 2 with ids', two(1, 92)), ('Washington, unmarried, the first with $1,950: no ids', wa()), ('both ids', wa(1, 2)), ('only the first is the parent', wa(1, 91)),
                ('Kansas, a relative with $1,950 and a full-time single parent of a child of 8: no ids', kin()), ('ids', kin(2, 91))):
    a, x = run('main', [h], '2025-06', 'more', True); b, y = run('now', [h], '2025-06', 'more', True); print('  ', name, '|', a[0], sorted(x[0]), '|', b[0], sorted(y[0]), flush=True)
OPEN = {'one id': lambda k: k[0] == '5', 'couple beside a third student, child under six without ids': lambda k: k[0] == '6' and 'third' in k, 'unmarried students, a child under six without ids, another child with ids': lambda k: k[0] == '7' and 'another' in k, 'unmarried students, no child has ids': lambda k: k[0] == '7' and 'another' not in k, 'all ids, two parents who both need a claim': lambda k: k[0] == '3'}
mo = '2026-08'; r = random.Random(1228); H, G_ = [], {k: [] for k in OPEN}; drawn = 0
while any(len(v) < 500 for v in G_.values()):
    h = L.draw(r); drawn += 1
    if not L.limit(h['st'], mo) or len(L.line(h)) < 2: continue
    e = L.entries(h)
    for k, f in OPEN.items():
        if f(e) and len(G_[k]) < 500: G_[k].append(len(H)); H.append(h)
N = range(len(H)); COUNT = len(H); say('drawn', drawn, 'kept', COUNT, 'in states with a limit, August 2026, state rules, 70% with rent')
annual = lambda x: 12 * x
def line(ix, now, ref, law):
    z = collections.Counter(homes=len(ix)); ups = downs = 0
    for i in ix:
        n, b, l = now[i], ref[i], law[i]; dn, db = abs(n - l), abs(b - l); z['moved'] += abs(n - b) > .01; z['right now'] += dn < .01; z['right on main'] += db < .01
        if dn < db - .01: z['nearer'] += 1; ups += annual(db - dn); z['most nearer'] = max(z['most nearer'], annual(db - dn)); z['nearer and right'] += dn < .01
        if dn > db + .01: z['further'] += 1; downs += annual(dn - db); z['most further'] = max(z['most further'], annual(dn - db)); z['main was right'] += db < .01
    return f"homes {z['homes']} | moved {z['moved']} | right on main {z['right on main']}, now {z['right now']} | nearer {z['nearer']} (right {z['nearer and right']}), ${ups:,.0f} a year, at most ${z['most nearer']:,.0f} | further {z['further']} (main right {z['main was right']}), ${downs:,.0f}, at most ${z['most further']:,.0f}"
subs = [(i, frozenset(c)) for i in N for k in range(len(L.line(H[i])) + 1) for c in itertools.combinations(L.line(H[i]), k)]; back = {x: k for k, x in enumerate(subs)}
got, _ = run('main', [H[i] for i, _ in subs], mo, 'sub', claims=[set(c) for _, c in subs]); m, mx = run('main', H, mo, 'm'); n, nx = run('now', H, mo, 'n'); f, _ = run('now', H, mo, 'f', ids='true'); amount = lambda i, c: got[back[(i, frozenset(c))]]
law = {i: max(amount(i, x) for x in L.lawful(H[i], [q['par'] for q in H[i]['C']], mo)) for i in N}; print('amounts that differ from the entered amount:', sum(abs(amount(i, mx[i]) - m[i]) > .01 for i in N) + sum(abs(amount(i, nx[i]) - n[i]) > .01 for i in N))
care = {i for i in N if H[i]['st'] in ('WA', 'IL', 'AR')}
for g, ix in G_.items():
    print(f'{g} | {line(ix, n, m, law)}\n     without WA, IL, AR | {line([i for i in ix if i not in care], n, m, law)}\n     all ids entered, against main as entered | {line(ix, f, m, law)}\n     all ids entered, without WA, IL, AR | {line([i for i in ix if i not in care], f, m, law)}')
    bad = sorted((i for i in ix if abs(n[i] - law[i]) > abs(m[i] - law[i]) + .01), key=lambda i: abs(m[i] - law[i]) - abs(n[i] - law[i])); print('     further:', len(bad), '| right with all ids', sum(abs(f[i] - law[i]) < .01 for i in bad), '| nearer or equal with all ids', sum(abs(f[i] - law[i]) < abs(m[i] - law[i]) + .01 for i in bad), '| without rent', sum(not H[i]['rent'] for i in bad), flush=True)
    for i in bad[:5]: print('        ', L.show(H[i]), '| main', m[i], 'now', n[i], 'by law', law[i], 'with all ids', f[i])
say('done')
