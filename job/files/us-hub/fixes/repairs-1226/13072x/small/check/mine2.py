"""On a GitHub runner, second part: more single households, the older draw's homes that lose a claim, homes that share a child, and the new test file at three commits."""
import collections, importlib.util, json, pathlib, re, subprocess, sys, time
sys.dont_write_bytecode = True
W = pathlib.Path('/w/us-hub/fixes/repairs-1226/13072x/small/check')
def load(p):
    s = importlib.util.spec_from_file_location(pathlib.Path(p).stem + '_', p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
R = load('/w/us-hub/fixes/repairs-1226/13072x/small/check/homes.py')
O = load('/w/us-hub/fixes/repairs-1226/13072x/small/work/rule.py')
CORE = next(p for p in sys.path if '/runtime/core-' in p); T = pathlib.Path('/w/trees'); word = lambda n: (W / 'count' / n).read_text().split()[0]
F, P, E, N0 = ('FT', 0, 0), ('PT', 0, 0), ('PT', 15, 23400), ('-', 0, 0)
def h(name, st, mo, fy, ad, ch, **k):
    return dict(name=name, st=st, mo=mo, fy=fy, A=[dict(s=a[0], h=a[1], year=a[2], pay=round(a[2] / 12), age=a[3] if len(a) > 3 else 30, tu=a[4] if len(a) > 4 else i, mu=i) for i, a in enumerate(ad)],
                C=[dict(age=c[0], par=c[1], tu=c[2] if len(c) > 2 and c[2] is not None else c[1][0], one=len(c) > 3) for c in ch], **k)
L = [h('one-id clause, no child under six: Kansas, single parent of a child of 8, student whose child of 9 has one id', 'KS', '2025-06', 2025, [F, F], [(8, [0]), (9, [1], None, 1)], law='975 if both are single parents'),
     h('the same in Pennsylvania, no limit', 'PA', '2025-06', 2025, [F, F], [(8, [0]), (9, [1], None, 1)], law='975 if both are single parents'),
     h('Kansas: student mother of 20 with a child of 2 lives with her mother of 45, whose return lists both', 'KS', '2025-06', 2025, [('-', 0, 0, 45, 0), ('FT', 0, 0, 20, 0)], [(2, [1], 0)], law='768'),
     h('Kansas: the same, the student files her own return', 'KS', '2025-06', 2025, [('-', 0, 0, 45), ('FT', 0, 0, 20)], [(2, [1])], law='768'),
     h('Georgia: single parent of a child of 8 listed first shares a child of 3 with the other student', 'GA', '2025-06', 2025, [F, F], [(3, [0, 1]), (8, [0])], law='975 or 768'),
     h('Missouri: the same', 'MO', '2025-06', 2025, [F, F], [(3, [0, 1]), (8, [0])], law='975 or 768'),
     h('Texas January 2027: relative, mother with $23,400 and a child of 2, single parent with a child of 4', 'TX', '2027-01', 2027, [F, E, F], [(2, [1]), (4, [2])], law='623'),
     h('Texas December 2025, before the limit: the same', 'TX', '2025-12', 2026, [F, E, F], [(2, [1]), (4, [2])], law='793, all three'),
     h('Kansas: relative, mother without a job and a child of 2, single parent with $23,400 at 15 hours and a child of 4', 'KS', '2025-06', 2025, [F, P, ('FT', 15, 23400)], [(2, [1]), (4, [2])], law='572')]
G = [[x for x in L if x['mo'] == m] for m in sorted({x['mo'] for x in L})]
pathlib.Path('/w/in.json').write_text(json.dumps([dict(mo=g[0]['mo'], sit=R.situation(g)) for g in G]))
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
F_ = 'policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/student/meets_snap_parent_exception.yaml'
B, NEW, RES, new_file = word('base'), '0dedb8d141b6d72184471a4dd3c4dd6893a07963', {}, None
for name, sha, patch in (('now', B, 'head'), ('main', B, None), ('last', B, 'last'), ('before', '62ff75695e54a926bac00d128b5e7dba8bc3a084', None), ('newer main with the commit', NEW, 'head')):
    t = T / name.replace(' ', '-'); subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], capture_output=True, text=True)
    for _ in range(3):
        if not g('fetch', '-q', '--depth', '1', 'https://github.com/PolicyEngine/policyengine-us', sha).returncode: break
        time.sleep(20)
    if g('checkout', '-q', 'FETCH_HEAD').returncode: print(name, 'not on GitHub'); continue
    if patch:
        a = g('apply', '--index', str(W / 'count' / f'{patch}.patch'))
        if a.returncode: g('fetch', '-q', '--depth', '1', 'https://github.com/PolicyEngine/policyengine-us', B); a = g('apply', '--3way', '--index', str(W / 'count' / f'{patch}.patch'))
        print(name, 'patch rc', a.returncode, a.stderr[-300:].replace('\n', ' '), 'tree', g('write-tree').stdout.strip() == word(f'{patch}.tree.txt'), flush=True)
    if name == 'now': new_file = (t / F_).read_text()
    o = f'/w/out-{len(RES)}.json'; r = subprocess.run([sys.executable, '-I', '-B', '-c', MODEL % (CORE, str(t), str(t), o)], capture_output=True, text=True)
    if r.returncode: print(name, 'FAILED', r.stderr[-1500:]); continue
    RES[name] = json.load(open(o))
    if name == 'before': continue
    (t / F_).write_text(new_file); code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(t / F_)!r}], {{'verbose': False}}))"
    z = subprocess.run([sys.executable, '-I', '-B', '-c', code], capture_output=True, text=True); x = z.stdout + z.stderr
    print('##### the new test file at', name, 'rc', z.returncode, ' '.join(re.findall(r'\d+ (?:passed|failed)', x)), 'fail:', sorted({int(c) for c in re.findall(r"Test 'Case (\d+)", x)}), flush=True)
print('\n##### single households')
for k, g in enumerate(G):
    for j, x in enumerate(g): print(x['name'], '| law', x['law'], '|', ' | '.join(f"{n} {v[k]['snap'][j]:g}, ineligible students: {[w[-2:] for w, b in zip(v[k]['who'], v[k]['bad']) if b and w.startswith(f'h{j}a')]}" for n, v in RES.items()))
print('\n##### the older draw (2,420 homes): a student loses the exemption that main gives')
H = O.c.homes(); lost = [(q, O.r_main(q) - O.r_new(q)) for q in H if O.r_main(q) - O.r_new(q)]
S = lambda q: O.exempt_singles(q)
mine = lambda q, i: any(O.young(c) and i in c['parents'] and O.only_by_ids(q, c) not in S(q) for c in q['C'])
print('homes', len(lost), 'where the student is a parent of a child under six for whom no full-time single parent is exempt:', sum(any(mine(q, i) for i in l) for q, l in lost))
print('kinds', collections.Counter(q['kind'] for q in H))
print('homes with a full-time only parent by ids, another parent of a child under six who needs a claim, and a student without a child under 12:', sum(bool(S(q)) and any(mine(q, i) and i not in S(q) for i in O.students(q)) and any(not any(i in c['parents'] and c['age'] < 12 for c in q['C']) for i in O.students(q)) for q in H))
ot = [q for q in H if S(q) and any(c['one_id'] and c['age'] < 12 and i in c['parents'] for i in O.students(q) if i not in S(q) and q['A'][i]['study'] == 'FT' for c in q['C'])]
print('homes with an only parent by ids and a full-time student whose child has one id:', len(ot), 'no child under six:', sum(not any(map(O.young, q['C'])) for q in ot), 'of these not exempt now:', sum(not any(map(O.young, q['C'])) and bool(set(O.students(q)) - O.r_new(q)) for q in ot))
print('\n##### my draw, a full-time only parent by ids who shares a child under six with another student (no third adult): a parent gives the care')
D = [q for q in R.homes(400, 99) if q['kind'] == 'U' and len(q['A']) == 2 and R.singles(q, True) and all(map(R.needs, q['A']))]
def show(label, hs, ref):
    z = collections.Counter()
    for q in hs:
        n = R.amount(q, R.order(q)); line = R.claims(q); b = R.amount(q, set(line) if ref == 'main' else set([i for i, a in enumerate(q['A']) if R.needs(a)][:1 if q['st'] in ('MO', 'GA') else None]) if any(c['age'] < 6 for c in q['C']) else set())
        z['homes'] += 1; z['moved'] += n != b
        for w, x in R.law(q):
            l = R.amount(q, x); z['come right'] += w * (n == l != b); z['go wrong'] += w * (b == l != n); z['nearer'] += w * (abs(n - l) < abs(b - l)); z['further'] += w * (abs(n - l) > abs(b - l)); z['most a year'] = max(z['most a year'], 12 * (abs(n - l) - abs(b - l)))
    print('  ', label, 'against', ref, dict(z))
for ref in ('main', 'before'):
    for lab, f in (('all', lambda q: 1), ('only parent listed first', lambda q: 0 in R.singles(q, True)), ('only parent listed second', lambda q: 0 not in R.singles(q, True)), ('Georgia and Missouri, only parent listed first', lambda q: 0 in R.singles(q, True) and q['st'] in ('GA', 'MO')), ('Georgia and Missouri, second', lambda q: 0 not in R.singles(q, True) and q['st'] in ('GA', 'MO'))):
        show(lab, [q for q in D if f(q)], ref)
