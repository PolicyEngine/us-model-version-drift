"""On a GitHub runner: draw the homes, count five results against the lawful amount, and check the amounts on the model at three commits."""
import collections, importlib.util, os, pathlib, re, subprocess, sys, time
sys.dont_write_bytecode = True
W = pathlib.Path('/w/us-hub/fixes/repairs-1226/13072x/small/work')
def load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
R = load('rule', '/w/us-hub/fixes/repairs-1226/13072x/small/work/rule.py'); amount = R.amount
H, F = R.c.homes(), R.free_homes()
READ = {'parent': dict(), 'any': dict(wide=True), 'any, one per child': dict(wide=True, strict=True)}
NOW = lambda h: R.r_new(h)
RULES = {'before': R.r_before, 'main': R.r_main, 'last': R.r_old, 'now': NOW, 'now without the unknown-id clause': lambda h: R.r_new(h, unknown=False),
         'now, shared child keeps main': lambda h: R.r_new(h, shared=False)}
def cells(hs, rule, ref, read):
    z = collections.Counter()
    for h in hs:
        n, b = amount(h, RULES[rule](h)), amount(h, RULES[ref](h)); z['homes'] += 1; z['moved'] += n != b; z['up'] += n > b
        for w, x in R.ways(h, **READ[read]):
            l = amount(h, x); dn, db = abs(n - l), abs(b - l)
            z['both'] += w * (dn == 0 == db); z['now'] += w * (dn == 0 < db); z['ref'] += w * (db == 0 < dn); z['neither'] += w * (dn > 0 < db)
            z['nearer'] += w * (dn < db); z['further'] += w * (dn > db); z['step'] = max(z['step'], 12 * (dn - db)); z['gap'] = max(z['gap'], 12 * dn)
    return z
f = lambda z: ' | '.join(f"{k} {z[k]:.1f}" if z[k] % 1 else f"{k} {int(z[k])}" for k in ('homes', 'moved', 'up', 'both', 'now', 'ref', 'neither', 'nearer', 'further', 'step', 'gap'))
K = [R.kind(h) for h in H]
if os.environ.get('COUNT', '1') == '1':
    for read in READ:
        for rule, ref in (('now', 'before'), ('now', 'main'), ('last', 'before'), ('main', 'before'), ('now', 'last'), ('now without the unknown-id clause', 'before'), ('now, shared child keeps main', 'before'), ('now, shared child keeps main', 'main')):
            print(f'\n### {read} | {rule} against {ref} (now = right only in the first, ref = right only in the second)'); print('ALL', f(cells(H, rule, ref, read)))
            if rule.startswith('now') and ref in ('before', 'main'):
                for k in sorted(set(K)):
                    z = cells([h for h, x in zip(H, K) if x == k], rule, ref, read)
                    if z['moved']: print('   ', k, '|', f(z))
    G = {'two_single': 'single parents', 'three_single': 'single parents', 'relative': 'single + childless', 'unmarried': 'unmarried', 'half': 'unmarried', 'joint': 'married', 'separate': 'married', 'step': 'married', 'couple_single': 'couple + single'}
    for read in READ:
        for ref in ('main', 'before'):
            print(f'\n### table | {read} | now against {ref}')
            for g in dict.fromkeys(G.values()): print('   ', g, '|', f(cells([h for h in H if G[h['kind']] == g], 'now', ref, read)))
    def group(k):
        k = k.replace(' (no child under six)', '')
        if k.endswith('single parents only'): return k if k.startswith('part') else '1 full-time single parents, also with part-time ones'
        if k.startswith('no single'): return '4 ' + k
        n = '2 ' if k.startswith('full') else '3 '; w = k.split(', with ')[0]
        return n + w + (' + a partner who shares a child' if 'they share' in k else ' + a student with an unknown second id' if 'unknown' in k else ' + a couple' if 'couple' in k else ' + a student whose child is too old' if 'too old' in k else ' + a student without a child')
    for read in READ:
        for ref in ('before', 'main'):
            print(f'\n### kinds | {read} | now against {ref}')
            for g in sorted({group(k) for k in K}):
                z = cells([h for h, k in zip(H, K) if group(k) == g], 'now', ref, read)
                if z['moved']: print('   ', g, '|', f(z), '| come right for one further:', round(z['now'] / z['further'], 1) if z['further'] > .01 else 'none further')
    d = [amount(h, NOW(h)) - amount(h, R.r_main(h)) for h in H]; print('\nmoves against main', min(d), max(d), sum(x > 0 for x in d), sum(x < 0 for x in d)); d = [amount(h, NOW(h)) - amount(h, R.r_before(h)) for h in H]; print('moves against before', min(d), max(d), sum(x > 0 for x in d), sum(x < 0 for x in d))
    print('without ids: homes where now differs from main', sum(R.r_new(h, False) != R.r_main(h) for h in H), 'of', len(H))
    lost = [h for h in H if R.r_main(h) - NOW(h)]; print('homes where a student loses the exemption that main gives', len(lost), 'amount moves', sum(amount(h, NOW(h)) != amount(h, R.r_main(h)) for h in lost))
    print('homes further than before whoever gives the care (all readings):', {r: sum(all(abs(amount(h, RULES[r](h)) - l) > abs(amount(h, R.r_before(h)) - l) for l in {amount(h, x) for o in READ.values() for _, x in R.ways(h, **o)}) for h in H) for r in ('main', 'last', 'now')})
    two = lambda h: {amount(h, x) for o in (dict(), dict(wide=True)) for _, x in R.ways(h, **o)}
    print('the same with the two readings of the round before, and of these the homes with both ids of each child:', {r: (lambda L: (len(L), sum(not any(q['one_id'] for q in h['C']) for h in L)))([h for h in H if all(abs(amount(h, RULES[r](h)) - l) > abs(amount(h, R.r_before(h)) - l) for l in two(h))]) for r in ('main', 'last', 'now')})
    print('homes that move against the last commit', sum(amount(h, NOW(h)) != amount(h, R.r_old(h)) for h in H), 'of them without a child under six', sum(amount(h, NOW(h)) != amount(h, R.r_old(h)) and not any(map(R.young, h['C'])) for h in H))
    g47 = [h for h, k in zip(H, K) if k == 'full-time and part-time single parents only' and amount(h, NOW(h)) != amount(h, R.r_main(h))]
    print('full-time and part-time single parents, moved against main:', len(g47), {r: f(cells(g47, 'now', 'main', r)) for r in READ})
    x = [(sum(l == amount(h, R.r_main(h)) for l in L) > 0, max([abs(amount(h, NOW(h)) - l) - abs(amount(h, R.r_main(h)) - l) for l in L] or [0])) for h in g47
         for L in [[amount(h, s) for care in [None] for s in [set(i for i in R.students(h) if h['A'][i]['study'] == 'FT')]]]]
    print('   if only the full-time parents care: main right', sum(a for a, _ in x), 'further', sum(b > 0 for _, b in x), 'most a year', 12 * max(b for _, b in x))
    print('\n### states without a limit', len(F)); 
    for read in READ: print('   ', read, f(cells(F, 'now', 'main', read)), '| moved with a child under six', sum(amount(h, NOW(h)) != amount(h, R.r_main(h)) and any(map(R.young, h['C'])) for h in F))
    print('\n### homes further than before, a parent cares (largest first, at most 60)')
    L = []
    for h, k in zip(H, K):
        n, b, m = (amount(h, RULES[r](h)) for r in ('now', 'before', 'main')); w = [(a, amount(h, x)) for a, x in R.ways(h)]; s = max(abs(n - l) - abs(b - l) for _, l in w)
        if s > 0: L.append((12 * s, k, h['st'], [(a['study'], a['hours'], a['pay'], a['tu'], a['mu']) for a in h['A']], [(q['age'], q['parents'], 'one id' if q['one_id'] else '') for q in h['C']], 'before', b, 'main', m, 'now', n, 'law', sorted({l for _, l in w})))
    L.sort(key=lambda x: (x[1].startswith('no single'), -x[0])); print(len(L)); [print(x) for x in L[:60]]
    print('\n### homes further than main, a parent cares (at most 60)')
    L = []
    for h, k in zip(H, K):
        n, b, m = (amount(h, RULES[r](h)) for r in ('now', 'before', 'main')); w = [(a, amount(h, x)) for a, x in R.ways(h)]; s = max(abs(n - l) - abs(m - l) for _, l in w)
        if s > 0: L.append((12 * s, k, h['st'], [(a['study'], a['hours'], a['pay'], a['tu'], a['mu']) for a in h['A']], [(q['age'], q['parents'], 'one id' if q['one_id'] else '') for q in h['C']], 'before', b, 'main', m, 'now', n, 'law', sorted({l for _, l in w})))
    L.sort(key=lambda x: -x[0]); print(len(L)); [print(x) for x in L[:60]]
if os.environ.get('MODEL', '1') == '1':
    CORE = next(p for p in sys.path if '/runtime/core-' in p); D = W.parent / 'count'; word = lambda n: (D / n).read_text().split()[0]; T = pathlib.Path('/w/trees')
    P = load('probe', '/w/us-hub/fixes/repairs-1226/13072w/small/work/mk_probe.py')
    def homes(hs, rule, which, free=False):
        P.c.by_new = lambda h, w: rule(h, w)
        if free: keep = P.c.HH, P.c.CH; P.c.HH, P.c.CH = [], R.FREE
        t = P.cases(hs, 'new')
        if free: P.c.HH, P.c.CH = keep; t = t.replace('- name: Homes', '- name: Free homes')
        a = t.split('\n\n'); return '\n\n'.join(x for x in a if (' with ids' in x.split('\n')[0]) or which == 'both').rstrip('\n') + '\n'
    for name, sha, rule, rows in (('head', word('base'), R.r_new, None), ('main', word('base'), lambda h, w: R.r_main(h), 'rows_main.yaml'), ('before', '62ff75695e54a926bac00d128b5e7dba8bc3a084', lambda h, w: R.r_before(h), 'rows_before.yaml')):
        t = T / name; subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
        for _ in range(3):
            if not subprocess.run(['git', '-C', str(t), 'fetch', '-q', '--depth', '1', 'https://github.com/PolicyEngine/policyengine-us', sha]).returncode: break
            time.sleep(20)
        g('checkout', '-q', 'FETCH_HEAD')
        if name == 'head':
            g('apply', '--index', str(D / 'change.patch')); print('\ntree is the commit\'s tree:', g('write-tree') == word('tree.txt'), word('head'), flush=True)
            g('-c', 'user.name=run', '-c', 'user.email=run@example.com', 'commit', '-q', '-m', 'state')
        y = t / 'policyengine_us/tests/policy/homes.yaml'; y.write_text(homes(H, rule, 'both' if name == 'head' else 'ids') + '\n' + homes(F, rule, 'ids', True))
        files = [str(y)] + ([str(t / 'policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/student/meets_snap_parent_exception.yaml')] if name == 'head' else [str(W / rows)])
        code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), {files!r}, {{'verbose': False}}))"
        r = subprocess.run([sys.executable, '-I', '-B', '-c', code], capture_output=True, text=True); o = (r.stdout + r.stderr).splitlines()
        print(f'##### model at {name} ({sha if name != "head" else word("head")}): rc {r.returncode},', y.read_text().count('- name:'), 'home cases;', ' '.join(x for x in o if re.search(r'\d+ (passed|failed)', x)), flush=True)
        if r.returncode: print('\n'.join(x[:400] for x in o[-70:]))
        if name == 'main' and rows:
            z = subprocess.run([sys.executable, '-I', '-B', '-c', code.replace(repr(files), repr([str(W / 'cases_new.yaml')]))], capture_output=True, text=True); print('new test file on main: rc', z.returncode); print('\n'.join(x[:300] for x in (z.stdout + z.stderr).splitlines() if re.search(r'^FAILED|\d+ (passed|failed)|- name|Case \d+', x))[:9000])
    b = word('base'); h = T / 'head'
    for cmd in (['/w/venv/bin/policyengine-core', 'check-formulas', '--base-ref', b], ['uvx', '--from', 'policyengine-core==3.54.0', 'policyengine-core', 'check-formulas', '--base-ref', b]):
        try: z = subprocess.run(cmd, cwd=h, capture_output=True, text=True)
        except OSError as e: print('#####', cmd[0], e); continue
        print('#####', ' '.join(cmd[-4:]), 'via', cmd[0], 'rc', z.returncode); print('\n'.join((z.stdout + z.stderr).splitlines()[-25:]))
        if not z.returncode: break
