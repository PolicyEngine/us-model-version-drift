"""On a GitHub runner, one calculation after the other: random homes on main and on the commit against the rule in rule.py, in two settings (federal limits by hand; each state's own rules with rent), twins, other batches, homes alone, the website's stored defaults, single homes for the table, the new test file on main, and the formula check."""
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
F = 'FT'; P = 'PT'; ROWS = [
 ('Kansas: two full-time single parents, children of 7 and 4, ids', 975, one('KS', A(F, 0, 0), A(F, 1, 1), C(7, 0, 1, 91), C(4, 1, 2, 92))),
 ('Missouri: two full-time single parents, children of 4 and 2, ids', 975, one('MO', A(F, 0, 0), A(F, 1, 1), C(4, 0, 1, 91), C(2, 1, 2, 92))),
 ('Georgia: the same', 975, one('GA', A(F, 0, 0), A(F, 1, 1), C(4, 0, 1, 91), C(2, 1, 2, 92))),
 ('Washington: a relative with $1,950 a month at 15 hours listed first, a full-time single parent, child of 3, ids', 536, one('WA', A(F, 0, 0, 1950, 15), A(F, 1, 1), C(3, 1, 2, 91))),
 ('Washington: a married couple, child of 3, the first with $1,950 at 15 hours, no ids', 536, one('WA', A(F, 0, 0, 1950, 15), A(F, 0, 0), C(3, 0))),
 ('Washington: the same, listed the other way round', 536, one('WA', A(F, 0, 0), A(F, 0, 0, 1950, 15), C(3, 0))),
 ('Georgia: a full-time single parent of children of 4 and 2, a relative with $1,950 at 15 hours listed first, ids', 768, one('GA', A(F, 0, 0, 1950, 15), A(F, 1, 1), C(4, 1, 2, 91), C(2, 1, 2, 91))),
 ('Kansas: unmarried parents, children of 3, 8 and 9, the first with $2,850 of alimony, the second with $2,860 of wages at 19 hours, ids', 353, one('KS', A(F, 0, 0, 0, 0, 2850), A(F, 1, 1, 2860, 19), C(3, 1, 1, 2), C(8, 1, 1, 2), C(9, 1, 1, 2))),
 ('Kansas: the same, the parent with wages listed first', 353, one('KS', A(F, 0, 0, 2860, 19), A(F, 1, 1, 0, 0, 2850), C(3, 0, 1, 2), C(8, 0, 1, 2), C(9, 0, 1, 2))),
 ('Kansas: two full-time single parents with $1,690 each at 19 hours, children of 7 and 4, ids', 228, one('KS', A(F, 0, 0, 1690, 19), A(F, 1, 1, 1690, 19), C(7, 0, 1, 91), C(4, 1, 2, 92))),
 ('Utah: an aunt without a job listed first, a full-time single mother with $1,950 at 15 hours, child of 3, ids', 129, one('UT', A(F, 0, 0), A(F, 1, 1, 1950, 15), C(3, 1, 2, 91))),
 ('Utah: the same, the mother part-time (536 if the aunt gives the care)', 129, one('UT', A(F, 0, 0), A(P, 1, 1, 1950, 15), C(3, 1, 2, 91))),
 ('Kansas: a couple with $650 and $600 at 10 hours, child of 3 without ids, and a relative without a job', 453, one('KS', A(F, 0, 0, 650, 10), A(F, 0, 0, 600, 10), A(F, 1, 1), C(3, 0))),
 ('Indiana: a part-time student without a job and a child of 2 without ids, listed first; a part-time single parent with $1,950 at 15 hours, child of 3 with ids', 768, one('IN', A(P, 0, 0), C(2, 0), A(P, 1, 1, 1950, 15), C(3, 1, 2, 91))),
 ('Indiana: the same, the child of 2 with ids too', 768, one('IN', A(P, 0, 0), C(2, 0, 1, 92), A(P, 1, 1, 1950, 15), C(3, 1, 2, 91))),
 ('Indiana: a part-time student with $1,950 at 15 hours and a child of 2 without ids, listed first; a part-time single parent without a job, child of 3 with ids', 768, one('IN', A(P, 0, 0, 1950, 15), C(2, 0), A(P, 1, 1), C(3, 1, 2, 91))),
 ('Washington: two unmarried students, child of 3 without ids, the first with $1,950 at 15 hours (129 if only the first is the parent)', 536, one('WA', A(F, 0, 0, 1950, 15), A(F, 1, 1), C(3, 0))),
 ('Kentucky, no limit yet: two students with separate returns, children of 4 and 2 without ids', 975, one('KY', A(F, 0, 0), A(F, 1, 1), C(4, 0), C(2, 1))),
 ('Georgia: a wife with $1,950 who is no student, child of 3 without ids, the husband a full-time student listed last', 361, one('GA', A(None, 0, 0, 1950, 30), C(3, 0), A(F, 0, 0))),
 ('Georgia: a mother with $1,950 who is no student, child of 3 with ids; a full-time student, child of 8 without ids (361 if the mother is its parent too)', 572, one('GA', A(None, 0, 0, 1950, 30), C(3, 0, 1, 91), A(F, 1, 1), C(8, 1))),
 ('Kansas: a couple, child of 4, the first with $3,770 a year at 10 hours', 536, one('KS', A(F, 0, 0, 3770 / 12, 10), A(F, 0, 0), C(4, 0))),
 ('Pennsylvania, no limit: a married couple, child of 3, the first with $1,950 at 15 hours', 361, one('PA', A(F, 0, 0, 1950, 15), A(F, 0, 0), C(3, 0)))]
print('\n### single homes, June 2025, each in a calculation of its own: by law | main | now')
hs = [h for _, _, h in ROWS]; rm, em = run('main', hs, '2025-06', 'rows', True, size=1); rn, en = run('now', hs, '2025-06', 'rows', True, size=1)
for k, (name, want, h) in enumerate(ROWS): print('  ', 'right' if abs(rn[k] - want) < .01 else 'NOT', '|', name, '|', want, '|', rm[k], sorted(em[k]), '|', rn[k], sorted(en[k]), flush=True)
# ---------- random homes
H = L.homes(COUNT, SEED); N = range(COUNT); r = random.Random(SEED + 1); LOT = [[r.random() < .5 for _ in h['C']] for h in H]; ALONE = r.sample(list(N), 120)
print('\nhomes', COUNT, dict(collections.Counter(h['kind'] for h in H)), 'ids', dict(collections.Counter(h['how'] for h in H)), 'rent', sum(h['rent'] > 0 for h in H))
annual = lambda x: 12 * x
def line(ix, now, ref, law):
    z = collections.Counter(homes=len(ix)); ups = downs = 0
    for i in ix:
        n, b, l = now[i], ref[i], law[i]; dn, db = abs(n - l), abs(b - l); z['moved'] += abs(n - b) > .01; z['right now'] += dn < .01; z['right on main'] += db < .01
        if dn < db - .01: z['nearer'] += 1; ups += annual(db - dn); z['most nearer'] = max(z['most nearer'], annual(db - dn)); z['nearer and right'] += dn < .01
        if dn > db + .01: z['further'] += 1; downs += annual(dn - db); z['most further'] = max(z['most further'], annual(dn - db)); z['main was right'] += db < .01
    return f"homes {z['homes']} | moved {z['moved']} | right on main {z['right on main']}, now {z['right now']} | nearer {z['nearer']} (right {z['nearer and right']}), ${ups:,.0f} a year, at most ${z['most nearer']:,.0f} | further {z['further']} (main right {z['main was right']}), ${downs:,.0f}, at most ${z['most further']:,.0f}"
total = {}
for mo in L.MONTHS:
    par = [c for c in ([q['par'] for q in h['C']] for h in H)]; ties = {c: [L.lawful(h, p, mo, c, l) for h, p, l in zip(H, par, LOT)] for c in ('hours', 'lot')}; KIND = [L.entries(h) for h in H]; capped = [i for i in N if L.limit(H[i]['st'], mo)]
    # every subset of the students who need an exemption, entered by hand on main: the lawful amounts of the second setting
    subs = [(i, frozenset(c)) for i in N for k in range(len(L.line(H[i])) + 1) for c in itertools.combinations(L.line(H[i]), k)]; back = {x: k for k, x in enumerate(subs)}
    got, gex = run('main', [H[i] for i, _ in subs], mo, f'sub-{mo}', claims=[set(c) for _, c in subs]); print(f'\n######## {mo}: {len(subs)} homes with the exemptions entered by hand'); bad = [k for k, (i, c) in enumerate(subs) if gex[k] != set(c)]; print('entered exemptions not taken over:', len(bad), [(L.show(H[subs[k][0]]), sorted(subs[k][1]), sorted(gex[k])) for k in bad[:3]])
    for plain in (True, False):
        tag = f"{mo}-{'plain' if plain else 'state'}"; label = 'federal limits, no shelter costs, by hand' if plain else "each state's own rules, 70% with rent"
        m, mx = run('main', H, mo, 'm' + tag, plain); n, nx = run('now', H, mo, 'n' + tag, plain); f, _ = run('now', H, mo, 'f' + tag, plain, ids='true')
        amount = (lambda i, c: L.hand(H[i], c, mo)) if plain else (lambda i, c: got[back[(i, frozenset(c))]])
        off = [i for i in N if abs(amount(i, mx[i]) - m[i]) > .01] + [i for i in N if abs(amount(i, nx[i]) - n[i]) > .01]; say(f'##### {mo}, {label}: amounts that differ from the {"hand" if plain else "entered"} amount for the same exempt students: {len(off)} of {2 * COUNT}')
        for i in off[:6]: print('   ', L.show(H[i]), 'main', m[i], sorted(mx[i]), amount(i, mx[i]), 'now', n[i], sorted(nx[i]), amount(i, nx[i]))
        law = {c: {i: max(amount(i, x) for x in ties[c][i]) for i in N} for c in ties}; w = law['hours']
        for g, ix in [('ALL', list(N)), ('states with a limit', capped), ('states without a limit', [i for i in N if i not in set(capped)]), ('every id of every child entered', [i for i in N if H[i]['how'] == 'both']), ('no ids', [i for i in N if H[i]['how'] == 'none']), ('one id or mixed', [i for i in N if H[i]['how'] in ('one', 'mixed')])] + [(k, [i for i in N if KIND[i] == k]) for k in sorted(set(KIND))] + [(k, [i for i in N if H[i]['kind'] == k]) for k in sorted({h['kind'] for h in H})]: print(f'{g} | {line(ix, n, m, w)}', flush=True)
        three = [i for i in N if H[i]['st'] in ('WA', 'IL', 'AR')]; print('Washington, Illinois, Arkansas, care by hours |', line(three, n, m, w)); print('Washington, Illinois, Arkansas, care by lot |', line(three, n, m, law['lot'])); print('ALL, care by lot there |', line(list(N), n, m, law['lot'])); print('ALL, all ids of the same homes entered, against main as entered |', line(list(N), f, m, w)); print('ALL, all ids entered, outside those three |', line([i for i in N if i not in set(three)], f, m, w))
        worse = [i for i in N if abs(n[i] - w[i]) > abs(m[i] - w[i]) + .01]; rr = random.Random(5); twin = lambda i: [max(amount(i, x) for c in ('hours', 'lot') for x in L.lawful(H[i], [set(p) for p in q], mo, c, LOT[i])) for q in L.truths(H[i], rr)]
        moved = [i for i in N if abs(n[i] - m[i]) > .01]; z = collections.Counter(); tw = {}
        for i in moved:
            if all(0 not in c['ids'] for c in H[i]['C']): z['entries leave nothing open about the parents'] += 1; continue
            t = tw[i] = twin(i); near, far = sum(abs(n[i] - x) < abs(m[i] - x) - .01 for x in t), sum(abs(n[i] - x) > abs(m[i] - x) + .01 for x in t); z['open: nearer for every possible answer' if not far else 'open: further for every possible answer' if not near else 'open: some answers nearer, some further'] += 1
        print('twins of the moved homes |', dict(z)); print('further homes', len(worse), '| the same entries, another answer comes nearer:', sum(i in tw and any(abs(n[i] - x) < abs(m[i] - x) - .01 for x in tw[i]) for i in worse), '| right once all ids are entered:', sum(abs(f[i] - w[i]) < .01 for i in worse), '| kinds', dict(collections.Counter(KIND[i] for i in worse)))
        for i in sorted(worse, key=lambda i: abs(m[i] - w[i]) - abs(n[i] - w[i]))[:22]: print('   further:', KIND[i], '|', L.show(H[i]), '| main', m[i], 'now', n[i], 'by law', w[i], 'with all ids', f[i], 'care by lot', law['lot'][i])
        total[tag] = (m, n, w)
        if plain: continue
        o = list(N); random.Random(9).shuffle(o); n2, x2 = run('now', H, mo, 'o' + tag, order=o, size=90); m2, _ = run('main', H, mo, 'p' + tag, order=o, size=90); print('other order, runs of 90 homes | now differs in', sum(abs(n2[i] - n[i]) > .01 or x2[i] != nx[i] for i in N), 'main in', sum(abs(m2[i] - m[i]) > .01 for i in N))
        a2, y2 = run('now', H, mo, 'a' + tag, order=ALONE, size=1); print('alone |', len(ALONE), 'homes, now differs in', sum(abs(a2[i] - n[i]) > .01 or y2[i] != nx[i] for i in ALONE))
        d2, dx = run('now', H, mo, 'd' + tag, defaults=True); dm, _ = run('main', H, mo, 'e' + tag, defaults=True); bad = [i for i in N if abs(d2[i] - n[i]) > .01 or dx[i] != nx[i]]; print('website defaults stored | now differs in', len(bad), 'main in', sum(abs(dm[i] - m[i]) > .01 for i in N), '| of these, exempt students differ now in', sum(dx[i] != nx[i] for i in N)); print('with stored defaults, now against main |', line(list(N), d2, dm, w))
        for i in bad[:4]: print('   ', L.show(H[i]), 'now', n[i], 'with defaults', d2[i], sorted(nx[i]), sorted(dx[i]))
say('counted')
# ---------- the new test file on main, small changes to the formula, and the formula check
F_ = 'policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/student/meets_snap_parent_exception.yaml'; V_ = 'policyengine_us/variables/gov/usda/snap/eligibility/student/meets_snap_parent_exception.py'; new_file, good = (TR / 'now' / F_).read_text(), (TR / 'now' / V_).read_text(); print('cases', new_file.count('\n- name:') + new_file.startswith('- name:'), 'on main', (TR / 'main' / F_).read_text().count('\n- name:'))
def cases(tree, label):
    t = TR / tree; (t / F_).write_text(new_file); code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(t / F_)!r}], {{'verbose': False}}))"
    z = subprocess.run([sys.executable, '-I', '-B', '-c', code], capture_output=True, text=True); x = z.stdout + z.stderr; say('##### the new test file,', label, 'rc', z.returncode, ' '.join(re.findall(r'\d+ (?:passed|failed)', x)), 'fail:', sorted({int(c) for c in re.findall(r"Case (\d+)[, ]", ' '.join(l for l in x.splitlines() if 'FAILED' in l or "Test '" in l))}))
cases('main', 'on main'); cases('now', 'on the commit')
for label, old, neu in (('turn without the + 1', 'turn * (person.count + 1)', 'turn * person.count'), ('Georgia: a child without ids gives no claim', '(is_open_to_others | ~is_other_student | may_be_parent)', '(is_open_to_others | ~is_other_student | can_be_single_parent)'), ('a named parent comes first only if every child has ids', 'select([claims_own, can_claim]', 'select([claims_own & ~lacks_ids, can_claim]'), ('spouses keep the list order', 'where(lacks_ids, place, own_income), can_claim', 'where(lacks_ids, row, own_income), can_claim')):
    if good.count(old) != 1: print('change not made:', label, good.count(old)); continue
    (TR / 'now' / V_).write_text(good.replace(old, neu)); cases('now', 'with: ' + label)
(TR / 'now' / V_).write_text(good); t = TR / 'now'; subprocess.run(['git', '-C', str(t), 'add', '-A'], check=True); subprocess.run(['git', '-C', str(t), '-c', 'user.name=run', '-c', 'user.email=run@example.com', 'commit', '-q', '-m', 'state'], check=True)
for cmd in (['policyengine-core', 'check-formulas', '--base-ref', BASE], ['policyengine-core', 'rules', 'guard', '--base-ref', BASE]):
    z = subprocess.run(['uvx', '--from', 'policyengine-core==3.59.0', *cmd], cwd=t, capture_output=True, text=True); say('#####', ' '.join(cmd), 'rc', z.returncode); print('\n'.join((z.stdout + z.stderr).splitlines()[-14:]), flush=True)
say('done')
