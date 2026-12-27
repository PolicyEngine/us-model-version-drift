"""On a GitHub runner, one calculation after the other: draw the homes, count them by hand rules against the lawful amount, run the model at the new commit, on main and at 62ff7569 on the same homes, the table rows, the test file with small mutants, and the change on newer main."""
import collections, importlib.util, json, os, pathlib, random, re, subprocess, sys, time
sys.dont_write_bytecode = True
W = pathlib.Path('/w/us-hub/fixes/repairs-1226/13072z/small')
NEEDED = ['/w/us-hub/fixes/repairs-1226/13072z/small/work/lib2.py', '/w/us-hub/fixes/repairs-1226/13072z/small/work/rows2.py', '/w/us-hub/fixes/repairs-1226/13072y/small/work/lib.py', '/w/us-hub/fixes/repairs-1226/13072y/small/work/rows.py', '/w/us-hub/fixes/repairs-1226/13072w/small/work/count.py', '/w/us-hub/fixes/repairs-1226/13072x/small/check/homes.py']
def load(name, path): s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
L = load('lib2', NEEDED[0]); clock = time.time(); say = lambda *a: print(f'[{time.time() - clock:.0f} s]', *a, flush=True)
H = L.homes(); N = range(len(H)); say('homes', len(H), dict(collections.Counter(h['src'] for h in H)))
lot = random.Random(77); COIN = [[lot.random() < .5 for _ in h['C']] for h in H]
SETS = dict(before=[L.before(h) for h in H], main=[L.main(h) for h in H], now=[L.new(h) for h in H], last=[L.new(h, True) for h in H], law=[L.law(h) for h in H], coin=[L.law(h, 'coin', c) for h, c in zip(H, COIN)], choice=[L.law(h, 'choice') for h in H])
AM = {k: [L.amount(h, x) for h, x in zip(H, v)] for k, v in SETS.items()}; KIND = [L.kind(h) for h in H]; say('worked out')
def cell(ix, new, ref, law='law'):
    z = collections.Counter()
    for i in ix:
        n, b, l = AM[new][i], AM[ref][i], AM[law][i]; dn, db = abs(n - l), abs(b - l)
        z['homes'] += 1; z['moved'] += n != b; z['up'] += n > b; z['both'] += dn == 0 == db; z['now'] += dn == 0 < db; z['ref'] += db == 0 < dn; z['neither'] += dn > 0 < db
        z['further'] += dn > db; z['step'] = max(z['step'], 12 * (dn - db)); z['gap'] = max(z['gap'], 12 * dn); z['low'] = min(z['low'], n - b); z['high'] = max(z['high'], n - b)
    return z
f = lambda z: f"moved {z['moved']} (up {z['up']}) | right in both {z['both']}, only now {z['now']}, only there {z['ref']}, neither {z['neither']} | come right : further {z['now']}:{z['further']}" + (f" = {z['now'] / z['further']:.1f}" if z['further'] else '') + f" | step a year {z['step']} | largest gap {z['gap']} | {z['low']} to {z['high']} a month"
GROUPS = {'ALL': list(N), 'ALL with ids on every child under six': [i for i in N if KIND[i][0] not in '67'], 'ALL others': [i for i in N if KIND[i][0] in '67']}
for s in dict.fromkeys(h['src'] for h in H): GROUPS['draw: ' + s] = [i for i in N if H[i]['src'] == s]
GROUPS['draw: checker: graph, outside Georgia'] = [i for i in N if H[i]['src'] == 'checker: graph' and H[i]['st'] != 'GA']; GROUPS['the 5,280 homes with ids'] = [i for i in N if H[i]['src'] in ('first', 'check')]
for k in sorted(set(KIND)): GROUPS['kind ' + k] = [i for i in N if KIND[i] == k]
rest = [i for i in N if H[i]['st'] not in L.CARE]; GROUPS['ALL homes: a student is exempt on main and not now'] = [i for i in N if SETS['main'][i] - SETS['now'][i]]
GROUPS['ALL with ids on every child under six, outside WA, IL and AR'] = [i for i in rest if KIND[i][0] not in '67']
GROUPS['the same, without the kinds with one id'] = [i for i in rest if KIND[i][0] not in '67' and 'one id' not in KIND[i]]
GROUPS['the same, exempt students are the lawful ones'] = [i for i in rest if KIND[i][0] not in '67' and 'one id' not in KIND[i] and SETS['now'][i] == SETS['law'][i]]
for a in ('wages beside other income, with ids',): GROUPS[a] = [i for i in N if KIND[i][0] not in '679' and any(x['u'] and not x['e'] and not x['z'] and L.needs(x) for x in H[i]['A']) and any(x['e'] and L.needs(x) for x in H[i]['A'])]
print('\n### now against the version before #13072 || against main (law by each state\'s text, care by hours in WA, IL, AR)')
for g, ix in GROUPS.items(): print(f'{g} | homes {len(ix)}\n      before: {f(cell(ix, "now", "before"))}\n      main:   {f(cell(ix, "now", "main"))}', flush=True)
print('\n### main against before, for the kinds that keep main\'s order')
for g, ix in GROUPS.items():
    if g.startswith(('kind 6', 'kind 7')): print(f'{g} | homes {len(ix)} | {f(cell(ix, "main", "before"))}')
print('\n### the commit before (fccf1af2): homes that this commit changes, by kind'); 
for g, ix in GROUPS.items():
    z = cell(ix, 'now', 'last')
    if z['moved'] and g.startswith(('ALL', 'kind')): print(f'{g} | homes {len(ix)} | {f(z)}')
print('\n### Washington, Illinois and Arkansas alone, by who gives the care: hours, coin, choice')
three = [i for i in N if H[i]['st'] in L.CARE]; rest = [i for i in N if H[i]['st'] not in L.CARE]
for g in ['ALL three states'] + ['kind ' + k for k in sorted(set(KIND))]:
    ix = three if g.startswith('ALL') else [i for i in GROUPS[g] if H[i]['st'] in L.CARE]
    if not cell(ix, 'now', 'before')['moved'] + cell(ix, 'now', 'main')['moved']: continue
    print(f'{g} | homes {len(ix)}')
    for l in ('law', 'coin', 'choice'): print(f'      {l:6} before: {f(cell(ix, "now", "before", l))}\n      {l:6} main:   {f(cell(ix, "now", "main", l))}')
    ot = [i for i in GROUPS.get(g, rest) if H[i]['st'] not in L.CARE]; print(f'      other states ({len(ot)}): before {f(cell(ot, "now", "before"))} || main {f(cell(ot, "now", "main"))}', flush=True)
print('\n### homes where a young child has one id, by who lives there')
for g in GROUPS:
    if 'one id' in g and g.startswith('kind'):
        for t, ix in (('another parent lives there', [i for i in GROUPS[g] if any(len(q['par']) == 2 and 0 in q['ids'] for q in H[i]['C'])]), ('no other parent lives there', [i for i in GROUPS[g] if not any(len(q['par']) == 2 and 0 in q['ids'] for q in H[i]['C'])])): print(f'{g} | {t} | homes {len(ix)} | before {f(cell(ix, "now", "before"))} || main {f(cell(ix, "now", "main"))}')
print('\n### all states, two parents of a young child and couples, care by lot')
for g in GROUPS:
    if g.startswith(('ALL', 'kind 2', 'kind 6')): print(f'{g} | before {f(cell(GROUPS[g], "now", "before", "coin"))} || main {f(cell(GROUPS[g], "now", "main", "coin"))}')
print('\n### by state and kind: under five to one'); 
for st in L.HH + L.CH + L.FREE:
    for k in sorted(set(KIND)):
        ix = [i for i in GROUPS['kind ' + k] if H[i]['st'] == st]
        for ref in ('before', 'main'):
            z = cell(ix, 'now', ref)
            if z['further'] and z['now'] < 5 * z['further'] and KIND[ix[0]][0] not in '67': print(f'   {st} | {k} | against {ref} | {f(z)}')
most = 190
for ref in ('before', 'main'):
    bad = sorted((i for i in N if abs(AM['now'][i] - AM['law'][i]) > abs(AM[ref][i] - AM['law'][i])), key=lambda i: (KIND[i], abs(AM[ref][i] - AM['law'][i]) - abs(AM['now'][i] - AM['law'][i]))); seen = collections.Counter()
    print(f'\n### homes further than {ref}: {len(bad)}')
    for i in bad:
        seen[KIND[i]] += 1
        if seen[KIND[i]] <= (4 if KIND[i][0] in '67' else 12) and most > 0: most -= 1; print('  ', KIND[i], '|', H[i]['src'], H[i]['true'] or '', L.show(H[i]), {n: (AM[n][i], sorted(SETS[n][i])) for n in ('before', 'main', 'now', 'law')})
# ---------- the model
CORE = next(p for p in sys.path if '/runtime/core-' in p); word = lambda n: (W / 'count' / n).read_text().split()[0]; T_ = pathlib.Path('/w/trees')
groups = []
for ho in ('2026-08', '2027-01'):
    idx = [i for i in N if L.month(H[i]['st'])[0] == ho]; groups += [(ho, idx[k:k + 700]) for k in range(0, len(idx), 700)]
RW = load('rows2', NEEDED[1]).homes(); rg = [(m, [h for h in RW if h['mo'] == m]) for m in sorted({h['mo'] for h in RW})]; ROWS = {}
pathlib.Path('/w/in.json').write_text(json.dumps([dict(mo=m, sit=L.situation([H[i] for i in idx])) for m, idx in groups] + [dict(mo=m, sit=L.situation(hs)) for m, hs in rg])); say('model input written, core', CORE)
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
def fetch(t, sha):
    for _ in range(3):
        if not subprocess.run(['git', '-C', str(t), 'fetch', '-q', '--depth', '1', 'https://github.com/PolicyEngine/policyengine-us', sha]).returncode: return
        time.sleep(20)
for name, sha, patch in (('now', word('base'), 'head'), ('main', word('base'), None), ('before', '62ff75695e54a926bac00d128b5e7dba8bc3a084', None)):
    t = T_ / name; subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    fetch(t, sha); g('checkout', '-q', 'FETCH_HEAD')
    if patch: g('apply', '--index', str(W / 'count' / f'{patch}.patch')); print("\ntree is the commit's tree:", g('write-tree') == word(f'{patch}.tree.txt'), word('head'), flush=True)
    o = f'/w/out-{name}.json'; r = subprocess.run([sys.executable, '-I', '-B', '-c', MODEL % (CORE, str(t), str(t), o)], capture_output=True, text=True)
    if r.returncode: print(name, 'FAILED', r.stderr[-3500:], flush=True); continue
    R = json.load(open(o)); wrong = who = shown = 0
    for (m, idx), z in zip(groups, R):
        ex = collections.defaultdict(set)
        for w, b in zip(z['who'], z['bad']):
            q = re.fullmatch(r'h(\d+)a(\d+)', w)
            if q and L.needs(H[idx[int(q[1])]]['A'][int(q[2])]) and not b: ex[int(q[1])].add(int(q[2]))
        for k, i in enumerate(idx):
            a, b = abs(z['snap'][k] - AM[name][i]) > .005, ex[k] != SETS[name][i]; wrong += a; who += b
            if (a or b) and shown < 12: shown += 1; print('   differs:', KIND[i], L.show(H[i]), 'model', z['snap'][k], sorted(ex[k]), 'by hand', AM[name][i], sorted(SETS[name][i]))
    for (m, hs), z in zip(rg, R[len(groups):]):
        for k, h in enumerate(hs): ROWS.setdefault(h['name'], {})[name] = (z['snap'][k], [w[-2:] for w, b in zip(z['who'], z['bad']) if b and w.startswith(f'h{k}a')])
    say(f'##### model at {name}: {sum(len(i) for _, i in groups)} homes, amount differs from the hand amount in {wrong}, exempt students differ in {who}')
print('\n##### table rows: before | main | now (amount, ineligible students), and whether each is the amount in the description')
for h in RW: v = ROWS.get(h['name'], {}); print('  ', 'ok ' if len(v) == 3 and all(abs(v[n][0] - h['want'][n]) < .005 for n in v) else 'DIFFERS', h['name'], '|', ' | '.join(f"{n} {v[n][0]:g} {v[n][1]} (said {h['want'][n]})" for n in v))
F_ = 'policyengine_us/tests/policy/baseline/gov/usda/snap/eligibility/student/meets_snap_parent_exception.yaml'; V_ = 'policyengine_us/variables/gov/usda/snap/eligibility/student/meets_snap_parent_exception.py'; new_file = (T_ / 'now' / F_).read_text()
def cases(t, label, core=CORE, python=sys.executable):
    code = f"import os, sys\nsys.path[:0] = [{core!r}, {str(t)!r}]\nos.chdir({str(t)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(t / F_)!r}], {{'verbose': False}}))"
    (t / F_).write_text(new_file); z = subprocess.run([python, '-I', '-B', '-c', code], capture_output=True, text=True); x = z.stdout + z.stderr
    say('##### the new test file at', label, 'rc', z.returncode, ' '.join(re.findall(r'\d+ (?:passed|failed)', x)), 'fail:', sorted({int(c) for c in re.findall(r"Test 'Case (\d+)", x)}))
    if label in ('now', 'newer main with the change') and z.returncode: print('\n'.join(l[:260] for l in x.splitlines() if re.search(r'^E |Case \d+|differs|Error', l))[:7000])
cases(T_ / 'now', 'now'); cases(T_ / 'main', 'main')
good = (T_ / 'now' / V_).read_text()
for label, old, neu in (
    ('1 Georgia: anybody can claim', '(is_open_to_others | ~is_other_student | can_be_single_parent)', '(is_open_to_others | True)'),
    ('1 Georgia: a student who can be a single parent is shut out too', '(is_open_to_others | ~is_other_student | can_be_single_parent)', '(is_open_to_others | ~is_other_student)'),
    ('1 Georgia: one id shuts the others out too', '(parent_1_id != 0)\n            & (parent_2_id != 0)\n            & (is_in_unit(parent_1)', '(is_in_unit(parent_1)'),
    ('1 Georgia: income order between the others', 'where(is_other_student, place, claim_order)', 'claim_order'),
    ('2 gross incomes', 'earned_income * (1 - earned_rate)', 'earned_income'),
    ('2 self-employment before costs', '            * share_after_costs\n', ''),
    ('3 any id in the unit switches the list order off', 'lacks_ids = spm_unit.any(\n            is_young_child & (parent_1_id == 0) & (parent_2_id == 0)\n        )', 'lacks_ids = ~spm_unit.any((parent_1_id != 0) | (parent_2_id != 0))'),
    ('3 always the income order', 'where(lacks_ids, place, own_income), can_claim', 'own_income, can_claim'),
    ('4 spouses never change places', 'where(lacks_ids, place, own_income), can_claim', 'where(lacks_ids, row, own_income), can_claim'),
    ('4 a couple switches the income order on for everybody', 'where(lacks_ids, place, own_income), can_claim', 'where(lacks_ids & ~spm_unit.any(has_claiming_spouse), place, own_income), can_claim'),
    ('5 a short group leaves nobody out', 'return has_child & ~(is_short & (claim_order == last_rank[group]))', 'return has_child'),
    ('5 a young child is used first', ') & ~is_parent_of(gives_exemption & ~is_young_child, only_parent)', ')'),
    ('5 incomes in whole dollars', 'own_income = np.round(\n            100\n', 'own_income = np.round(\n            1\n')):
    if good.count(old) != 1: print('mutant not made:', label, good.count(old)); continue
    (T_ / 'now' / V_).write_text(good.replace(old, neu)); cases(T_ / 'now', 'mutant ' + label)
(T_ / 'now' / V_).write_text(good)
# ---------- newer main with this change
NEW = word('newer'); t = T_ / 'newer'; subprocess.run(['git', 'init', '-q', str(t)], check=True); g = lambda *a: subprocess.run(['git', '-C', str(t), *a], capture_output=True, text=True)
fetch(t, word('base')); fetch(t, NEW); print('\nnewer main', NEW, 'checkout rc', g('checkout', '-q', NEW).returncode, flush=True)
a = g('apply', '--3way', '--index', str(W / 'count' / 'head.patch')); print('change applied rc', a.returncode, a.stderr[-300:].replace('\n', ' ')); g('-c', 'user.name=run', '-c', 'user.email=run@example.com', 'commit', '-q', '-m', 'state')
for cmd in (['uvx', '--from', 'policyengine-core==3.54.0', 'policyengine-core', 'check-formulas', '--base-ref', NEW], ['uvx', '--from', 'policyengine-core==3.54.0', 'policyengine-core', 'rules', 'guard', '--base-ref', NEW]):
    z = subprocess.run(cmd, cwd=t, capture_output=True, text=True); say('#####', ' '.join(cmd[3:]), 'rc', z.returncode); print('\n'.join((z.stdout + z.stderr).splitlines()[-25:]), flush=True)
cases(t, 'newer main with the change')
PY = ['policyengine_us/tests/test_state_benefit_railroad_income.py', 'policyengine_us/tests/code_health/test_snap_child_care_claim_caps.py', 'policyengine_us/tests/core/test_snap_student_tanf_dependency.py']
for v in ('3.49.41', '3.50.1'):
    e = f'/w/env-{v}'; z = subprocess.run(['uv', 'venv', '-q', e], capture_output=True, text=True); z = subprocess.run(['uv', 'pip', 'install', '-q', '--python', f'{e}/bin/python', '-e', str(t), f'policyengine-core=={v}', 'pytest', 'pyyaml', 'hypothesis'], capture_output=True, text=True)
    if z.returncode: say('environment', v, 'FAILED', z.stderr[-1500:]); continue
    got = subprocess.run([f'{e}/bin/python', '-c', 'import importlib.metadata as m; print(m.version("policyengine-core"))'], capture_output=True, text=True).stdout.strip()
    z = subprocess.run([f'{e}/bin/python', '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--tb=short', *PY], cwd=t, capture_output=True, text=True); say(f'##### forgotten test files on newer main with the change, core {got}: rc', z.returncode); print('\n'.join((z.stdout + z.stderr).splitlines()[-(8 if not z.returncode else 60):]), flush=True)
