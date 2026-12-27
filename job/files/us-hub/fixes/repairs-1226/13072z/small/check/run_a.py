"""On a GitHub runner: single households, homes in any member order, the same homes alone and with others, and the test file."""
import collections, importlib.util, json, os, pathlib, re, subprocess, sys, time
sys.dont_write_bytecode = True
W = pathlib.Path('/w/us-hub/fixes/repairs-1226/13072z/small/check')
NEEDED = ['/w/us-hub/fixes/repairs-1226/13072z/small/check/homes3.py', '/w/us-hub/fixes/repairs-1226/13072z/small/check/hand3.py']
def load(name, path): s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
L, K = load('homes3', NEEDED[0]), load('hand3', NEEDED[1]); clock = time.time(); say = lambda *a: print(f'[{time.time() - clock:.0f} s]', *a, flush=True)
CORE = next(p for p in sys.path if '/runtime/core-' in p); T_ = pathlib.Path('/w/trees'); word = lambda n: (W / 'patch' / n).read_text().split()[0]
BASE = '2da47235409721651cc6bdd3bf6c3c46d9f05461'; V_ = 'policyengine_us/variables/gov/usda/snap/eligibility/student/meets_snap_parent_exception.py'; F_ = 'policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/student/meets_snap_parent_exception.yaml'
print('core', CORE); src = (pathlib.Path(CORE) / 'policyengine_core').rglob('*.py')
for p in src:
    t = p.read_text()
    if 'def get_rank' in t: print(p.name, t[t.index('def get_rank'):][:2600])
def fetch(t, sha):
    for _ in range(3):
        if not subprocess.run(['git', '-C', str(t), 'fetch', '-q', '--depth', '1', 'https://github.com/PolicyEngine/policyengine-us', sha]).returncode: return
        time.sleep(20)
OLD, NEW = 'turn * person.count + where(is_other_student, place, claim_order)', 'turn * (person.count + 1) + where(is_other_student, place, claim_order)'
for name, sha, patch in (('main', BASE, None), ('before', '62ff75695e54a926bac00d128b5e7dba8bc3a084', None), ('last', BASE, 'last'), ('now', BASE, 'head'), ('fix', BASE, 'head')):
    t = T_ / name; subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    fetch(t, sha); g('checkout', '-q', 'FETCH_HEAD')
    if patch: g('apply', '--index', str(W / 'patch' / f'{patch}.patch')); print(name, "tree is the commit's tree:", g('write-tree') == word(f'{patch}.tree.txt'), flush=True)
    if name == 'fix': s = (t / V_).read_text(); assert s.count(OLD) == 1; (t / V_).write_text(s.replace(OLD, NEW))
MODEL = """
import json, os, sys
sys.path[:0] = [%r, %r]; os.chdir(%r)
from policyengine_core.simulations import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem
tbs = CountryTaxBenefitSystem(); out = []
for g in json.load(open(%r)):
    try:
        b = SimulationBuilder(); b.set_default_period(g['mo'][:4]); s = b.build_from_dict(tbs, g['sit']); s.default_calculation_period = b.default_period
        r = {v: [float(x) for x in s.calculate(v, g['mo'])] for v in g['vars']}; r['who'] = list(g['sit']['people']); out.append(r)
    except Exception as e: out.append(dict(error=repr(e)[:300]))
json.dump(out, open(%r, 'w'))
"""
def model(tree, jobs, tag):
    i, o = f'/w/in-{tag}.json', f'/w/out-{tree}-{tag}.json'; pathlib.Path(i).write_text(json.dumps(jobs)); t = str(T_ / tree)
    r = subprocess.run([sys.executable, '-I', '-B', '-c', MODEL % (CORE, t, t, i, o)], capture_output=True, text=True)
    if r.returncode: print(tree, tag, 'FAILED', r.stderr[-3000:], flush=True); return None
    return json.load(open(o))
def exempt(who, bad, hs):
    ex = [set() for _ in hs]; index = {f"h{k}{m['n']}": (k, m) for k, h in enumerate(hs) for m in h['M']}
    for w, b in zip(who, bad):
        if w in index and index[w][1]['k'] == 'a' and L.needs(index[w][1]) and not b: ex[index[w][0]].add(index[w][1]['n'])
    return ex
# ---------- 1 single households
three = ['snap', 'is_snap_ineligible_student', 'snap_unit_size']; other = dict(st='GA', M=[K.a('p', **K.W)])
jobs = [dict(mo=h['mo'], vars=three if h['mo'] > '2020' else three[1:], sit=L.situation([h] + ([other] if h['pair'] else []), h['mo'])) for h in K.L]; R = {t: model(t, jobs, 'hand') for t in ('before', 'main', 'last', 'now', 'fix')}
print('\n### single households: by hand | version: amount, ineligible students, unit size')
for k, h in enumerate(K.L):
    q = lambda z: z.get('error') or f"{z['snap'][0] if 'snap' in z else '-'} {[w[2:] for w, b in zip(z['who'], z['is_snap_ineligible_student']) if b]} {z['snap_unit_size'][0]:g}"
    print(f"{h['name']} | by hand {h['want']} | " + ' | '.join(f'{t}: {q(R[t][k])}' for t in R if R[t]), flush=True)
say('single households done')
# ---------- 2 many homes, any order, with one more person at the end of the list
H = L.homes(5400, 1227); N = range(len(H)); parts = [list(N)[i:i + 600] for i in range(0, len(H), 600)]; jobs = [dict(mo=L.MO, vars=three[:2], sit=L.situation([H[i] for i in p], tail=True)) for p in parts]
RULE = {'main': [L.first(h) for h in H], 'before': [L.first(h, True) for h in H], 'now': [L.rule(h) for h in H]}; RULE['fix'] = RULE['now']; AM = {}; EX = {}
for t in ('before', 'main', 'now', 'fix'):
    Z = model(t, jobs, 'many'); AM[t] = []; EX[t] = []; d = w = shown = 0
    for p, z in zip(parts, Z): AM[t] += z['snap'][:len(p)]; EX[t] += exempt(z['who'], z['is_snap_ineligible_student'], [H[i] for i in p])
    for i in N:
        x, y = abs(AM[t][i] - L.amount(H[i], RULE[t][i])) > .005, EX[t][i] != RULE[t][i]; d += x; w += y
        if (x or y) and shown < 15: shown += 1; print('   differs', t, L.show(H[i]), 'model', AM[t][i], sorted(EX[t][i]), 'rule', L.amount(H[i], RULE[t][i]), sorted(RULE[t][i]))
    say(f'##### {t}: {len(H)} homes in any order: amount differs from my rule in {d}, exempt students in {w}')
# ---------- 3 count against the lawful amount
def kind(h):
    A = {a['n']: a for a in L.adults(h)}; Y = [c for c in L.kids(h) if c['age'] < 6]; T = [n for n in A if L.needs(A[n])]
    if len(T) < 2: return 'one student needs it' + (' (Georgia)' if h['st'] == 'GA' else '')
    if not Y: return 'no child under six'
    if any(c['ids'] == [0, 0] for c in Y): return 'a young child without ids: ' + ('two spouses need it' if any(L.spouse(h, A[n]) and L.spouse(h, A[n])['n'] in T for n in T) else 'not married') + (', three or more students' if len(T) > 2 else '')
    if any(0 in c['ids'] for c in L.kids(h) if c['age'] < 12): return 'one id'
    return 'all ids: ' + ('Georgia' if h['st'] == 'GA' else 'WA, IL, AR' if h['st'] in ('WA', 'IL', 'AR') else 'other states')
KIND = [kind(h) for h in H]
for care in (False, True):
    LAW = [L.amount(h, L.law(h, care)) for h in H]; print(f"\n### {'care by hours in WA, IL and AR' if care else 'the household chooses'}: homes | against the version: right in both, only now, only there, neither, further, largest step a year")
    for k in ['ALL'] + sorted(set(KIND)):
        ix = [i for i in N if k in ('ALL', KIND[i])]; out = []
        for ref in ('before', 'main'):
            z = collections.Counter(); step = 0
            for i in ix:
                n, b, l = AM['now'][i], AM[ref][i], LAW[i]; dn, db = abs(n - l), abs(b - l); z['both' if dn == 0 == db else 'now' if dn == 0 else 'there' if db == 0 else 'neither'] += 1; z['further'] += dn > db; step = max(step, 12 * (dn - db))
            out.append(f"{ref}: {z['both']}, {z['now']}, {z['there']}, {z['neither']}, {z['further']}, ${step:g}")
        print(f'{k} | {len(ix)} | ' + ' | '.join(out), flush=True)
# ---------- 4 the same homes alone
G = L.homes(500, 88, ['GA']) + L.homes(350, 89, ['MO', 'KS', 'UT', 'WA', 'IL', 'OK', 'OH']); LG = [L.law(h) for h in G]
batch = [dict(mo=L.MO, vars=three[1:2], sit=L.situation(G, tail=True))]; single = [dict(mo=L.MO, vars=three[1:2], sit=L.situation([h])) for h in G]
for t in ('main', 'now', 'fix'):
    a = exempt(*[model(t, batch, 'batch')[0][v] for v in ('who', 'is_snap_ineligible_student')], G); s = [exempt(z['who'], z['is_snap_ineligible_student'], [h])[0] for z, h in zip(model(t, single, 'single'), G)]
    bad = [i for i in range(len(G)) if a[i] != s[i]]; say(f'##### {t}: {len(G)} homes (500 in Georgia) alone and with others: another result in {len(bad)}, of them Georgia {sum(G[i]["st"] == "GA" for i in bad)}')
    for i in bad[:12]: print('   ', L.show(G[i]), '| with others', sorted(a[i]), L.amount(G[i], a[i]), '| alone', sorted(s[i]), L.amount(G[i], s[i]), '| law', L.amount(G[i], LG[i]))
    if bad: print('    a year:', sorted({12 * (L.amount(G[i], s[i]) - L.amount(G[i], a[i])) for i in bad})[:8], '; right with others and wrong alone:', sum(L.amount(G[i], a[i]) == L.amount(G[i], LG[i]) != L.amount(G[i], s[i]) for i in bad))
# ---------- 5 the test file
new = (T_ / 'now' / F_).read_text()
for t in ('last', 'fix'):
    p = T_ / t; (p / F_).write_text(new); code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(p)!r}]\nos.chdir({str(p)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(p / F_)!r}], {{'verbose': False}}))"
    z = subprocess.run([sys.executable, '-I', '-B', '-c', code], capture_output=True, text=True); x = z.stdout + z.stderr; say('##### the new test file at', t, 'rc', z.returncode, ' '.join(re.findall(r'\d+ (?:passed|failed)', x)), 'fail:', sorted({int(c) for c in re.findall(r"Test 'Case (\d+)", x)}))
