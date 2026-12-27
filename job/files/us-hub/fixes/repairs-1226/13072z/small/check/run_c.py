"""On a GitHub runner: the repairs with a narrower third one, homes before and after a start date, and counts of the repaired rule."""
import collections, importlib.util, json, os, pathlib, re, subprocess, sys, time
sys.dont_write_bytecode = True
W = pathlib.Path('/w/us-hub/fixes/repairs-1226/13072z/small/check')
NEEDED = ['/w/us-hub/fixes/repairs-1226/13072z/small/check/homes5.py', '/w/us-hub/fixes/repairs-1226/13072z/small/check/hand5.py']
def load(name, path): s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
L, K = load('homes5', NEEDED[0]), load('hand5', NEEDED[1]); clock = time.time(); say = lambda *a: print(f'[{time.time() - clock:.0f} s]', *a, flush=True)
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
EDITS = [
    ("turn = select([claims_own, can_claim], [0, 1], default=2)", "turn = select([claims_own & ~lacks_ids, can_claim], [0, 1], default=2)"),
    ("turn * person.count + where(is_other_student, place, claim_order)", "turn * (person.count + 1) + where(is_other_student & ~lacks_ids, place, claim_order)"),
    ("            & (is_open_to_others | ~is_other_student | can_be_single_parent)\n", "            & (is_open_to_others | ~is_other_student | can_be_single_parent | (has_child_without_ids & ~spm_unit.any(is_exempt)))\n"),
    ("        # Adults who don't need a claim come last, in member order.\n", "        has_child_without_ids = (\n            is_full_time_student\n            & is_unmarried\n            & person.tax_unit.any(is_child & (parent_1_id == 0) & (parent_2_id == 0))\n        )\n        # Adults who don't need a claim come last, in member order.\n"),
]
for name, sha, patch in (('main', BASE, None), ('before', '62ff75695e54a926bac00d128b5e7dba8bc3a084', None), ('last', BASE, 'last'), ('now', BASE, 'head'), ('fix', BASE, 'head')):
    t = T_ / name; subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    fetch(t, sha); g('checkout', '-q', 'FETCH_HEAD')
    if patch: g('apply', '--index', str(W / 'patch' / f'{patch}.patch')); print(name, "tree is the commit's tree:", g('write-tree') == word(f'{patch}.tree.txt'), flush=True)
    if name == 'fix':
        s = (t / V_).read_text()
        for old, new in EDITS: assert s.count(old) == 1, old; s = s.replace(old, new)
        (t / V_).write_text(s)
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
three = ['snap', 'is_snap_ineligible_student', 'snap_unit_size']; jobs = [dict(mo=h['mo'], vars=three, sit=L.situation([h], h['mo'])) for h in K.L]; R = {t: model(t, jobs, 'hand') for t in ('before', 'main', 'last', 'now', 'fix')}
print('\n### single households: by law | version: amount, ineligible students')
for k, h in enumerate(K.L):
    q = lambda z: z.get('error') or f"{z['snap'][0]:g} {[w[2:] for w, b in zip(z['who'], z['is_snap_ineligible_student']) if b]}"
    print(f"{h['name']} | by law {h['want']} | " + ' | '.join(f'{t}: {q(R[t][k])}' for t in R), flush=True)
print('\n### Georgia parameters on the dates around the start')
code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(T_ / 'now')!r}]\nos.chdir({str(T_ / 'now')!r})\nfrom policyengine_us import CountryTaxBenefitSystem\np = CountryTaxBenefitSystem().parameters.gov.usda.snap.student.child_care_claim_cap\nfor d in ('2010-08-01', '2010-09-01', '2025-06-01'): print(d, 'parents only', p.parents_only.GA(d), 'per household', p.per_household.GA(d), '| true in parents_only:', [s for s in p.parents_only.children if p.parents_only.children[s](d)])"
z = subprocess.run([sys.executable, '-I', '-B', '-c', code], capture_output=True, text=True); print(z.stdout, z.stderr[-800:] if z.returncode else '', flush=True)
# ---------- 2 counts by my rule, for each kind
def count(name, ix, H, new, ref, law):
    z = collections.Counter(); step = 0
    for i in ix:
        n, b, l = (L.amount(H[i], x[i]) for x in (new, ref, law)); dn, db = abs(n - l), abs(b - l); z['moved'] += n != b; z['both' if dn == 0 == db else 'now' if dn == 0 else 'there' if db == 0 else 'neither'] += 1; z['further'] += dn > db; step = max(step, 12 * (dn - db))
    print(f"{name} | homes {len(ix)} | moved {z['moved']} | right in both {z['both']}, only now {z['now']}, only there {z['there']}, neither {z['neither']} | come right : further {z['now']}:{z['further']} | step a year {step:g}", flush=True)
def sort(h):
    A = {a['n']: a for a in L.adults(h)}; T = [n for n in A if L.needs(A[n])]; S = L.rule(h) - set() ; Y = [c for c in L.kids(h) if c['age'] < 6]
    only = any(A[c['ids'][0]]['s'] == 'FT' and c['ids'][1] == 'x' and c['ids'][0] in T for c in L.kids(h) if c['ids'][0] and c['age'] < 12)
    return ('one claim a home' if h['st'] in L.ONE else 'one claim a child') + (', a full-time single parent by ids' if only else ', no full-time single parent by ids')
for name, H in (('one young child with ids and another without', L.mixed(9000, 41)), ('Georgia, a full-time student whose child of 6 to 11 has no ids, beside a parent with both ids', L.beside(3000, 42))):
    N = range(len(H)); X = dict(now=[L.rule(h) for h in H], fix=[L.rule(h, True, True) for h in H], main=[L.first(h) for h in H], before=[L.first(h, True) for h in H]); LAW = {k: [L.law(h, c) for h in H] for k, c in (('the household chooses', False), ('care by hours in WA, IL and AR', True))}
    print(f'\n### {name}'); groups = {'ALL': list(N)}
    if 'Georgia' in name: groups['the student is a single parent'] = [i for i in N if H[i]['M'] and next(c for c in L.kids(H[i]) if c['n'] == 'd')['par'] == ['q']]; groups['the other adult is that child\'s parent too'] = [i for i in N if i not in set(groups['the student is a single parent'])]
    else:
        for i in N: groups.setdefault(sort(H[i]), []).append(i)
    for l in LAW:
        if 'Georgia' in name and 'care' in l: continue
        for g, ix in groups.items():
            for v in ('now', 'fix'):
                for ref in ('main', 'before'): count(f'{l} | {g} | {v} against {ref}', ix, H, X[v], X[ref], LAW[l])
    bad = [i for i in N if abs(L.amount(H[i], X['now'][i]) - L.amount(H[i], LAW['the household chooses'][i])) > abs(L.amount(H[i], X['main'][i]) - L.amount(H[i], LAW['the household chooses'][i]))]; bad.sort(key=lambda i: len(H[i]['M'])); print('further than main now:', len(bad))
    for i in bad[:14]: print('  ', L.show(H[i]), {v: (L.amount(H[i], X[v][i]), sorted(X[v][i])) for v in ('main', 'now', 'fix')}, 'law', L.amount(H[i], LAW['the household chooses'][i]), sorted(LAW['the household chooses'][i]))
    M = H[:1500]; jobs = [dict(mo=L.MO, vars=three[:2], sit=L.situation(M[i:i + 500], tail=True)) for i in range(0, len(M), 500)]
    for v in ('main', 'now', 'fix'):
        Z = model(v, jobs, 'k'); d = w = 0
        for n_, z in enumerate(Z):
            part = M[500 * n_:500 * n_ + 500]; ex = exempt(z['who'], z['is_snap_ineligible_student'], part)
            for j, h in enumerate(part): d += abs(z['snap'][j] - L.amount(h, X[v][500 * n_ + j])) > .005; w += ex[j] != X[v][500 * n_ + j]
        say(f'##### model at {v}: {len(M)} of these homes: amount differs from my rule in {d}, exempt students in {w}')
H = L.homes(12000, 505); N = range(len(H)); X = dict(now=[L.rule(h) for h in H], fix=[L.rule(h, True, True) for h in H], main=[L.first(h) for h in H], before=[L.first(h, True) for h in H]); LAW = [L.law(h) for h in H]
print('\n### 12,000 homes of all kinds in any order, the household chooses')
full = [i for i in N if all(any(c['ids']) for c in L.kids(H[i]) if c['age'] < 6)]; rest = sorted(set(N) - set(full)); ga = [i for i in N if H[i]['st'] == 'GA']
for g, ix in (('ALL', list(N)), ('every child under six has an id', full), ('a child under six has none', rest), ('Georgia', ga)):
    for v, ref in (('now', 'main'), ('fix', 'main'), ('fix', 'before'), ('fix', 'now')): count(f'{g} | {v} against {ref}', ix, H, X[v], X[ref], LAW)
# ---------- 3 all kinds in any order, amounts to the dollar, and Georgia alone and with others
H = L.homes(4000, 77); jobs = [dict(mo=L.MO, vars=three[:2], sit=L.situation(H[i:i + 500], tail=True)) for i in range(0, len(H), 500)]
for v, X in (('now', [L.rule(h) for h in H]), ('fix', [L.rule(h, True, True) for h in H])):
    Z = model(v, jobs, 'all'); d = w = 0
    for n_, z in enumerate(Z):
        part = H[500 * n_:500 * n_ + 500]; ex = exempt(z['who'], z['is_snap_ineligible_student'], part)
        for j, h in enumerate(part): d += abs(z['snap'][j] - L.amount(h, X[500 * n_ + j])) > .005; w += ex[j] != X[500 * n_ + j]
    say(f'##### model at {v}: 4000 homes of all kinds in any order: amount differs from my rule in {d}, exempt students in {w}')
G = L.homes(300, 88, ['GA']); batch = [dict(mo=L.MO, vars=three[1:2], sit=L.situation(G, tail=True))]; single = [dict(mo=L.MO, vars=three[1:2], sit=L.situation([h])) for h in G]
a = exempt(*[model('fix', batch, 'batch')[0][v] for v in ('who', 'is_snap_ineligible_student')], G); s = [exempt(z['who'], z['is_snap_ineligible_student'], [h])[0] for z, h in zip(model('fix', single, 'single'), G)]; say('##### fix: 300 Georgia homes alone and with others: another result in', sum(x != y for x, y in zip(a, s)))
# ---------- 4 the test file with the repairs
p = T_ / 'fix'; code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(p)!r}]\nos.chdir({str(p)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(p / F_)!r}], {{'verbose': False}}))"
z = subprocess.run([sys.executable, '-I', '-B', '-c', code], capture_output=True, text=True); x = z.stdout + z.stderr; say('##### the test file with the repairs: rc', z.returncode, ' '.join(re.findall(r'\d+ (?:passed|failed)', x)), 'fail:', sorted({int(c) for c in re.findall(r"Test 'Case (\d+)", x)})); print('\n'.join(l[:240] for l in x.splitlines() if 'differs' in l)[:3000])
