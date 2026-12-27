"""On a GitHub runner: draw the homes, run them on the model at the published result (62ff7569), on main and at the new commit, and count against the lawful amount."""
import collections, importlib.util, json, os, pathlib, re, subprocess, sys, time
sys.dont_write_bytecode = True
W = pathlib.Path('/w/us-hub/fixes/repairs-1226/13072y/small')
NEEDED = ['/w/us-hub/fixes/repairs-1226/13072y/small/work/lib.py', '/w/us-hub/fixes/repairs-1226/13072w/small/work/count.py', '/w/us-hub/fixes/repairs-1226/13072x/small/check/homes.py']
s = importlib.util.spec_from_file_location('lib', NEEDED[0]); L = importlib.util.module_from_spec(s); s.loader.exec_module(L)
H = L.older() + L.check() + L.noids(); print('homes', collections.Counter(h['src'] for h in H), flush=True)
RULE = {'before': L.before, 'main': L.main, 'new': L.new, 'literal': lambda h: L.new(h, True)}
SETS = {n: [f(h) for h in H] for n, f in RULE.items()}; SETS['law'] = [L.law(h) for h in H]; SETS['law12'] = [L.law(h, 12) for h in H]
AM = {n: [L.amount(h, x) for h, x in zip(H, v)] for n, v in SETS.items()}; KIND = [L.kind(h) for h in H]; print('worked out', flush=True)
def cell(idx, new, ref, law):
    z = collections.Counter()
    for i in idx:
        n, b, l = AM[new][i], AM[ref][i], AM[law][i]; dn, db = abs(n - l), abs(b - l)
        z['homes'] += 1; z['moved'] += n != b; z['up'] += n > b; z['both'] += dn == 0 == db; z['now'] += dn == 0 < db; z['ref'] += db == 0 < dn; z['neither'] += dn > 0 < db
        z['nearer'] += dn < db; z['further'] += dn > db; z['step'] = max(z['step'], 12 * (dn - db)); z['gap'] = max(z['gap'], 12 * dn); z['low'] = min(z['low'], n - b); z['high'] = max(z['high'], n - b)
    return z
KEYS = ('homes', 'moved', 'up', 'both', 'now', 'ref', 'neither', 'nearer', 'further', 'step', 'gap', 'low', 'high')
f = lambda z: ' | '.join(f'{k} {z[k]:g}' for k in KEYS) + f" | come right : further {z['now']}:{z['further']}" + (f" = {z['now'] / z['further']:.1f}" if z['further'] else '')
SRC = {'with ids, first draw': [i for i, h in enumerate(H) if h['src'] == 'first'], 'with ids, check draw': [i for i, h in enumerate(H) if h['src'] == 'check'], 'with ids': [i for i, h in enumerate(H) if h['src'] != 'no ids'], 'no ids': [i for i, h in enumerate(H) if h['src'] == 'no ids']}
for law in ('law', 'law12'):
    for new, ref in (('new', 'before'), ('new', 'main'), ('main', 'before'), ('literal', 'before'), ('literal', 'main'), ('new', 'literal')):
        print(f'\n### {law}: {new} against {ref} (now = right only in the first, ref = right only in the second)')
        for n, idx in SRC.items(): print('  ALL', n, '|', f(cell(idx, new, ref, law)))
        if law == 'law12' and new != 'new': continue
        for k in sorted(set(KIND), key=lambda k: (k.startswith('no ids'), k)):
            z = cell([i for i, x in enumerate(KIND) if x == k], new, ref, law)
            if z['moved']: print('    ', k, '|', f(z))
def group(k):
    k = k.split(' [')[0].replace(' (no child under six)', '')
    if k.startswith('no ids'): return '5 ' + k
    if k.startswith(('one student', 'nobody')): return '4 at most one student needs an exemption'
    parts = k.split(',')[0].split(' + '); lead = '1 full-time only parent' if 'full-time only parent' in parts else '2 part-time only parent' if 'part-time only parent' in parts else '3 no only parent'
    rest = [x for x in parts if not x.endswith('only parent')]
    if not rest: return lead + ' | only with other only parents'
    if 'a child is shared' in k: return lead + ' | who shares a young child with another student'
    for x in ('student whose child has one id', 'parent of a couple', 'student whose child is too old', 'student without a child'):
        if x in rest: return lead + ' | ' + x + (' and others' if lead[0] == '3' and len(rest) > 1 else '')
    return lead + ' | other'
GR = [group(k) for k in KIND]; t = lambda z: f"homes {z['homes']} | moved {z['moved']} | right in both {z['both']} | come right {z['now']} | right only before {z['ref']} | neither {z['neither']} | nearer {z['nearer']} | further {z['further']} | largest step a year {z['step']} | ratio " + (f"{z['now'] / z['further']:.1f}" if z['further'] else '-')
for ref in ('before', 'main'):
    print(f'\n### TABLE: new against {ref}')
    for g in sorted(set(GR)):
        z = cell([i for i, x in enumerate(GR) if x == g], 'new', ref, 'law'); print('  ', g, '|', t(z))
    for n, idx in SRC.items(): z = cell(idx, 'new', ref, 'law'); print('   ALL', n, '|', t(z), '| rise', z['up'], 'fall', z['moved'] - z['up'], 'by', z['low'], 'to', z['high'], 'a month | largest gap a year', z['gap'])
    for g in sorted(x for x in set(GR) if 'no ids' in x and 'file apart' in x): z = cell([i for i, x in enumerate(GR) if x == g], 'main', 'before', 'law'); print('   MAIN AGAINST BEFORE', g, '|', t(z))
fr = [i for i, h in enumerate(H) if h['st'] in L.FREE]; z = cell(fr, 'new', 'main', 'law'); print('   states without a limit', '|', t(z), '| with a child under six moved', sum(AM['new'][i] != AM['main'][i] and any(map(L.young, H[i]['C'])) for i in fr))
lost = [i for i in range(len(H)) if SETS['main'][i] - SETS['new'][i]]; print('   homes where a student loses the exemption that main gives', len(lost), 'with ids', sum(H[i]['src'] != 'no ids' for i in lost), '| amount moves', sum(AM['main'][i] != AM['new'][i] for i in lost), '| exempt students are the lawful ones in', sum(SETS['new'][i] == SETS['law'][i] for i in lost))
print('\n### homes without ids by who the parents are: new against before | main against before | new against main')
T = [h.get('true') for h in H]
for k in sorted({x for x in KIND if x.startswith('no ids')}):
    for t in sorted({t for t, x in zip(T, KIND) if x == k}):
        idx = [i for i, x in enumerate(KIND) if x == k and T[i] == t]; print('  ', k, '|', t, '|', ' || '.join(f(cell(idx, a, b, 'law')) for a, b in (('new', 'before'), ('main', 'before'), ('new', 'main'))))
print('\n### Georgia and Missouri: a full-time only parent shares a young child with the other student')
g = [i for i, (h, k) in enumerate(zip(H, KIND)) if h['st'] in ('GA', 'MO') and 'a child is shared' in k]; print('  ', f(cell(g, 'new', 'before', 'law')), '\n  ', f(cell(g, 'new', 'main', 'law')))
for ref, most in (('before', 110), ('main', 60)):
    bad = sorted((i for i in range(len(H)) if abs(AM['new'][i] - AM['law'][i]) > abs(AM[ref][i] - AM['law'][i])), key=lambda i: (KIND[i], -abs(AM['new'][i] - AM['law'][i])))
    print(f'\n### homes further than {ref}: {len(bad)}, at most {most} shown'); seen = collections.Counter()
    for i in bad:
        seen[KIND[i]] += 1
        if seen[KIND[i]] <= 14 and most > 0: most -= 1; print('  ', KIND[i], T[i] or '', L.show(H[i]), {n: (AM[n][i], sorted(SETS[n][i])) for n in ('before', 'main', 'new', 'law')})
if os.environ.get('MODEL', '1') == '1':
    CORE = next(p for p in sys.path if '/runtime/core-' in p); word = lambda n: (W / 'count' / n).read_text().split()[0]
    groups = []
    for ho in ('2026-08', '2027-01'):
        idx = [i for i, h in enumerate(H) if L.month(h['st'])[0] == ho]; groups += [(ho, idx[k:k + 700]) for k in range(0, len(idx), 700)]
    q = importlib.util.spec_from_file_location('rows', '/w/us-hub/fixes/repairs-1226/13072y/small/work/rows.py'); Q = importlib.util.module_from_spec(q); q.loader.exec_module(Q)
    RW = Q.homes(); rg = [(m, [h for h in RW if h['mo'] == m]) for m in sorted({h['mo'] for h in RW})]; ROWS = {}
    pathlib.Path('/w/in.json').write_text(json.dumps([dict(mo=m, sit=L.situation([H[i] for i in idx])) for m, idx in groups] + [dict(mo=m, sit=L.situation(hs)) for m, hs in rg]))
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
    for name, rule, sha, patch in (('now', 'new', word('base'), 'head'), ('main', 'main', word('base'), None), ('before', 'before', '62ff75695e54a926bac00d128b5e7dba8bc3a084', None)):
        t = pathlib.Path('/w/trees') / name; subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
        for _ in range(3):
            if not subprocess.run(['git', '-C', str(t), 'fetch', '-q', '--depth', '1', 'https://github.com/PolicyEngine/policyengine-us', sha]).returncode: break
            time.sleep(20)
        g('checkout', '-q', 'FETCH_HEAD')
        if patch: g('apply', '--index', str(W / 'count' / f'{patch}.patch')); print("\ntree is the commit's tree:", g('write-tree') == word(f'{patch}.tree.txt'), word('head'), flush=True)
        o = f'/w/out-{name}.json'; r = subprocess.run([sys.executable, '-I', '-B', '-c', MODEL % (CORE, str(t), str(t), o)], capture_output=True, text=True)
        if r.returncode: print(name, 'FAILED', r.stderr[-3500:], flush=True); continue
        R = json.load(open(o)); wrong = who = 0; shown = 0
        for (m, idx), z in zip(groups, R):
            ex = collections.defaultdict(set)
            for w, b in zip(z['who'], z['bad']):
                q = re.fullmatch(r'h(\d+)a(\d+)', w)
                if q and L.needs(H[idx[int(q[1])]]['A'][int(q[2])]) and not b: ex[int(q[1])].add(int(q[2]))
            for k, i in enumerate(idx):
                a, b = abs(z['snap'][k] - AM[rule][i]) > .005, ex[k] != SETS[rule][i]; wrong += a; who += b
                if (a or b) and shown < 12: shown += 1; print('   differs:', KIND[i], L.show(H[i]), 'model', z['snap'][k], sorted(ex[k]), 'by hand', AM[rule][i], sorted(SETS[rule][i]))
        for (m, hs), z in zip(rg, R[len(groups):]):
            for k, h in enumerate(hs): ROWS.setdefault(h['name'], {})[name] = (z['snap'][k], [w[-2:] for w, b in zip(z['who'], z['bad']) if b and w.startswith(f'h{k}a')])
        print(f'##### model at {name}: {sum(len(i) for _, i in groups)} homes, amount differs from the hand amount in {wrong}, exempt students differ in {who}', flush=True)

    print('\n##### table rows: before | main | now (amount, ineligible students), and whether each is the amount in the description')
    for h in RW: print('  ', 'ok ' if all(abs(ROWS[h['name']][n][0] - h['want'][n]) < .005 for n in ('before', 'main', 'now') if n in ROWS[h['name']]) else 'DIFFERS', h['name'], '|', ' | '.join(f"{n} {ROWS[h['name']][n][0]:g} {ROWS[h['name']][n][1]} (said {h['want'][n]})" for n in ('before', 'main', 'now') if n in ROWS[h['name']]))
    F_ = 'policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/student/meets_snap_parent_exception.yaml'; T_ = pathlib.Path('/w/trees'); new_file = (T_ / 'now' / F_).read_text()
    def cases(t, label):
        code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(t / F_)!r}], {{'verbose': False}}))"
        (t / F_).write_text(new_file); z = subprocess.run([sys.executable, '-I', '-B', '-c', code], capture_output=True, text=True); x = z.stdout + z.stderr
        print('##### the new test file at', label, 'rc', z.returncode, ' '.join(re.findall(r'\d+ (?:passed|failed)', x)), 'fail:', sorted({int(c) for c in re.findall(r"Test 'Case (\d+)", x)}), flush=True)
        if label == 'now' and z.returncode: print('\n'.join(l[:260] for l in x.splitlines() if re.search(r'^E |Case \d+|differs|Error', l))[:7000])
    cases(T_ / 'now', 'now'); cases(T_ / 'main', 'main')
    # newer main with this change: the test file, the formula check and the rules check
    NEW = word('newer'); t = T_ / 'newer'; subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], capture_output=True, text=True)
    for sha in (word('base'), NEW):
        for _ in range(3):
            if not g('fetch', '-q', '--depth', '1', 'https://github.com/PolicyEngine/policyengine-us', sha).returncode: break
            time.sleep(20)
    print('\nnewer main', NEW, 'checkout rc', g('checkout', '-q', NEW).returncode, flush=True)
    a = g('apply', '--3way', '--index', str(W / 'count' / 'head.patch')); print('change applied rc', a.returncode, a.stderr[-300:].replace('\n', ' ')); g('-c', 'user.name=run', '-c', 'user.email=run@example.com', 'commit', '-q', '-m', 'state')
    for cmd in (['uvx', '--from', 'policyengine-core==3.54.0', 'policyengine-core', 'check-formulas', '--base-ref', NEW], ['uvx', '--from', 'policyengine-core==3.54.0', 'policyengine-core', 'rules', 'guard', '--base-ref', NEW]):
        z = subprocess.run(cmd, cwd=t, capture_output=True, text=True); print('#####', ' '.join(cmd[3:]), 'rc', z.returncode); print('\n'.join((z.stdout + z.stderr).splitlines()[-25:]), flush=True)
    cases(t, 'newer main with the change')
