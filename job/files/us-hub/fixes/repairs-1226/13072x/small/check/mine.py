"""On a GitHub runner: my own homes and single households on the model at four commits, beside the amounts by hand, and the new test file at the older commits."""
import collections, importlib.util, json, os, pathlib, re, subprocess, sys, time
sys.dont_write_bytecode = True
W = pathlib.Path('/w/us-hub/fixes/repairs-1226/13072x/small/check')
NEEDED = ['/w/us-hub/fixes/repairs-1226/13072x/small/check/homes.py', '/w/us-hub/fixes/repairs-1226/13072x/small/check/named.py']
def load(p):
    s = importlib.util.spec_from_file_location(pathlib.Path(p).stem, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
R, N = map(load, NEEDED)
H, L = R.homes(130), N.homes()
CORE = next(p for p in sys.path if '/runtime/core-' in p); T = pathlib.Path('/w/trees'); word = lambda n: (W / 'count' / n).read_text().split()[0]
groups = [H[i:i + 520] for i in range(0, len(H), 520)] + [[h for h in L if h['mo'] == m] for m in sorted({h['mo'] for h in L})]
noids = [dict(h, noids=True) for h in H[::4]]
groups += [noids[i:i + 520] for i in range(0, len(noids), 520)]
pathlib.Path('/w/in.json').write_text(json.dumps([dict(mo=g[0]['mo'], sit=R.situation(g)) for g in groups]))
MODEL = """
import json, os, sys
sys.path[:0] = [%r, %r]; os.chdir(%r)
from policyengine_core.simulations import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem
tbs = CountryTaxBenefitSystem(); out = []
for g in json.load(open('/w/in.json')):
    b = SimulationBuilder(); b.set_default_period(g['mo'][:4]); s = b.build_from_dict(tbs, g['sit']); s.default_calculation_period = b.default_period
    out.append(dict(snap=[float(x) for x in s.calculate('snap', g['mo'])], bad=[bool(x) for x in s.calculate('is_snap_ineligible_student', g['mo'])], who=list(g['sit']['people'])))
json.dump(out, open(%r, 'w'))
"""
RES = {}
for name, sha, patch in (('main', word('base'), None), ('now', word('base'), 'head'), ('last', word('base'), 'last'), ('before', '62ff75695e54a926bac00d128b5e7dba8bc3a084', None)):
    t = T / name; subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    for _ in range(3):
        if not subprocess.run(['git', '-C', str(t), 'fetch', '-q', '--depth', '1', 'https://github.com/PolicyEngine/policyengine-us', sha]).returncode: break
        time.sleep(20)
    g('checkout', '-q', 'FETCH_HEAD')
    if patch: g('apply', '--index', str(W / 'count' / f'{patch}.patch')); print(name, "tree is the commit's tree:", g('write-tree') == word(f'{patch}.tree.txt'), flush=True)
    o = f'/w/out-{name}.json'; r = subprocess.run([sys.executable, '-I', '-B', '-c', MODEL % (CORE, str(t), str(t), o)], capture_output=True, text=True)
    if r.returncode: print(name, 'FAILED', r.stderr[-3000:]); sys.exit(1)
    RES[name] = json.load(open(o)); print('model ran at', name, flush=True)
def of(name, k):
    r = RES[name][k]; ex = [set() for _ in groups[k]]
    for w, b in zip(r['who'], r['bad']):
        m = re.fullmatch(r'h(\d+)a(\d+)', w); h = m and groups[k][int(m[1])]
        if m and R.needs(h['A'][int(m[2])]) and not b: ex[int(m[1])].add(int(m[2]))
    return list(zip(r['snap'], ex))
nh = -(-len(H) // 520); nl = len({h['mo'] for h in L})
got = {n: sum((of(n, k) for k in range(nh)), []) for n in RES}
print('\n##### my arithmetic against the model, homes:', {n: sum(abs(R.amount(h, e) - s) > .005 for h, (s, e) in zip(H, v)) for n, v in got.items()}, 'of', len(H), 'differ')
print('my wording of the rule against the commit:', sum(R.order(h) != e for h, (_, e) in zip(H, got['now'])), 'of', len(H), 'differ; main:', sum(set(R.claims(h)) != e for h, (_, e) in zip(H, got['main'])))
x = [[a == b for a, b in zip(of('main', k), of('now', k))] for k in range(nh + nl, len(groups))]; print('without ids, homes that differ between main and the commit:', sum(not a for v in x for a in v), 'of', sum(map(len, x)))
print('homes with no full-time single parent by ids that differ between main and the commit:', sum(m != n and not R.singles(h, True) for h, m, n in zip(H, got['main'], got['now'])))
print('\n##### single households: name | by hand: law, main, commit | model: before, main, last, now | with an own child first')
i = 0
for k in range(nh, nh + nl):
    v = {n: of(n, k) for n in RES}
    for j, h in enumerate(groups[k]):
        print(h['name'], '|', h['law'], '|', h['main'], h['now'], '|', *(f'{n} {v[n][j][0]:g} {sorted(v[n][j][1])}' for n in ('before', 'main', 'last', 'now')), '|', R.amount(h, R.order(h, True, True)), sorted(R.order(h, True, True)))
def table(ref, new, wide, hs, key):
    z = collections.defaultdict(collections.Counter)
    for i in hs:
        h = H[i]; n, b = new(i), ref(i)
        for c in (z['ALL'], z[key(h)]):
            c['homes'] += 1; c['moved'] += n != b
            for w, x in R.law(h, wide):
                l = R.amount(h, x); dn, db = abs(n - l), abs(b - l)
                c['both'] += w * (dn == 0 == db); c['only now'] += w * (dn == 0 < db); c['only ref'] += w * (db == 0 < dn); c['neither'] += w * (dn > 0 < db); c['nearer'] += w * (dn < db); c['further'] += w * (dn > db); c['most a year'] = max(c['most a year'], 12 * (dn - db))
    for k in sorted(z, key=lambda k: (k != 'ALL', k)):
        if z[k]['moved']: print('   ', k, '|', ' | '.join(f'{a} {z[k][a]:.1f}'.removesuffix('.0') for a in ('homes', 'moved', 'both', 'only now', 'only ref', 'neither', 'nearer', 'further', 'most a year')))
am = lambda n: (lambda i: round(got[n][i][0], 2)); fix = lambda i: R.amount(H[i], R.order(H[i], True, True)); every = range(len(H)); kind = lambda h: h['kind']
for wide in (False, True):
    for a, b, n1, n2 in ((am('main'), am('now'), 'main', 'commit'), (am('before'), am('now'), 'before', 'commit'), (am('main'), fix, 'main', 'own child first'), (am('before'), fix, 'before', 'own child first'), (am('now'), fix, 'commit', 'own child first')):
        print(f"\n### {'any adult' if wide else 'a parent'} gives the care | {n2} against {n1}"); table(a, b, wide, every, kind)
own = lambda h: {i for q in h['C'] if q['age'] < 6 for i in q['par'] if R.needs(h['A'][i])}
lost = [i for i in every if (got['main'][i][1] - got['now'][i][1]) & own(H[i]) and any(j not in own(H[i]) and j not in R.singles(H[i]) for j in got['now'][i][1])]
print('\n##### a student who is a parent of a child under six has a claim on main and none now, while a student without such a child has one:', len(lost))
for wide in (False, True): print('   any adult' if wide else '   a parent'); table(am('main'), am('now'), wide, lost, kind); table(am('before'), am('now'), wide, lost, kind); table(am('main'), fix, wide, lost, kind)
for i in lost[:25]:
    h = H[i]; print(h['st'], h['kind'], [(a['s'], a['h'], a['pay'], a['tu'], a['mu']) for a in h['A']], [(q['age'], q['par'], 'one id' if q['one'] else '') for q in h['C']], *(f'{n} {got[n][i][0]:g} {sorted(got[n][i][1])}' for n in ('before', 'main', 'now')), 'law', sorted({R.amount(h, x) for _, x in R.law(h)}))
both = [i for i in every if not any(q['one'] for q in H[i]['C'])]
for n in ('main', 'last', 'now'):
    print('homes with both ids further than before whoever gives the care, a full-time single parent exempt:', n, sum(all(abs(am(n)(i) - l) > abs(am('before')(i) - l) for l in {R.amount(H[i], x) for w in (False, True) for _, x in R.law(H[i], w)}) for i in both), 'and than main:', sum(all(abs(am(n)(i) - l) > abs(am('main')(i) - l) for l in {R.amount(H[i], x) for w in (False, True) for _, x in R.law(H[i], w)}) for i in both))
F = 'policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/student/meets_snap_parent_exception.yaml'
for n in ('main', 'last', 'now'):
    t = T / n; code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(T / 'now' / F)!r}], {{'verbose': False}}))"
    z = subprocess.run([sys.executable, '-I', '-B', '-c', code], capture_output=True, text=True); o = z.stdout + z.stderr
    print('\n##### the new test file at', n, 'rc', z.returncode, ' '.join(re.findall(r'\d+ (?:passed|failed)', o)), 'fail:', sorted({int(c) for c in re.findall(r"Test 'Case (\d+)", o)}))
