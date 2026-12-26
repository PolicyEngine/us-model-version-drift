"""1,344 more made-up New Mexico households with a filer under 18, each with premiums, Social Security or blindness of a young filer.
The lawful amounts are worked out here (tables of the earlier check's gen2.py; 26 USC 86 and 213; 2024 PIT packet pages 33, 34 and 55), apart from the model."""
import json, random
src = open('gen2.py').read()
exec(src[:src.index('def law(')])          # tables, tax(), step(), gains_deduction()
R = random.Random(1226199); A = R.randint; N = 14
def taxable_ss(b, other, st):              # 26 USC 86; spouses who file separately live together here
    base, adj = {'JOINT': (32000, 44000), 'SEPARATE': (0, 0)}.get(st, (25000, 34000)); c = other + b / 2
    if c <= base: return 0
    first = min(b / 2, (c - base) / 2)
    return first if c <= adj else min(.85 * b, .85 * (c - adj) + min(first, (adj - base) / 2))
def law(returns, y):
    out = []; every = [p for _, f, _ in returns for p in f]
    def income(f, cap, st):
        other = sum(p['w'] for p in f) + max(-cap, sum(p['lt'] + p['st'] for p in f)); ss = taxable_ss(sum(p['ss'] for p in f), other, st); return other + ss, ss
    for st, f, d in returns:
        sep = st == 'SEPARATE'; k = {'SINGLE': 's', 'SEPARATE': 'm'}.get(st, 'j'); agi, ss = income(f, 1500 if sep else 3000, st)
        std = STD[y][{'SINGLE': 0, 'SEPARATE': 0, 'JOINT': 1, 'HEAD_OF_HOUSEHOLD': 2}[st]] + sum(p['blind'] for p in f) * BLIND[y][st in ('SINGLE', 'HEAD_OF_HOUSEHOLD')]
        D = gains_deduction(every, 0, y) / 2 if sep else gains_deduction(f, 0, y)
        C = 4000 * max(0, len(d) - 1) if st in ('JOINT', 'HEAD_OF_HOUSEHOLD') else 0
        E = sum(p['prem'] for p in f); fed = max(0, E - .075 * max(0, agi)); fed = fed if fed > std else 0   # itemizes if that is more
        lim = {'SINGLE': (15000, 35000), 'SEPARATE': (15000, 35000), 'JOINT': (30000, 70000), 'HEAD_OF_HOUSEHOLD': (20000, 50000)}[st]
        M = step(agi, lim + (1e12,), (.25, .15, .1)) * (E - fed) if y < 2025 else 0
        top, start, rate = {'SINGLE': (36667, 20000, .15), 'SEPARATE': (27500, 15000, .2)}.get(st, (55000, 30000, .1))
        X = (len(f) + len(d)) * (2500 - rate * max(0, agi - start)) if agi <= top else 0
        t0, w0 = {'SINGLE': (18000, 1500), 'SEPARATE': (15000, 1500)}.get(st, (30000, 3000))
        B = sum(p['blind'] for p in f) * (8000 if agi <= t0 else max(0, 8000 - 1000 * -int(-(agi - t0) // w0)))
        SS = ss if agi <= {'SINGLE': 100000, 'SEPARATE': 75000}.get(st, 150000) else 0
        pre = tax(max(0, agi - max(std, fed) - D - C - M - X - B - SS), (OLD if y < 2025 else NEW)[k])
        amount = lambda a: step(a, (25000, 50000, 75000, 100000, 200000, 350000, 1e12), CTC[y])
        credit = 0 if sep else amount(agi) * len(d)
        if not sep:
            tab, inv = EIC[y]; e, most, s1, s2, q = tab[min(len(d), 2)]; w = sum(p['w'] for p in f); invest = max(0, sum(p['lt'] + p['st'] for p in f))
            if invest <= inv and (d or any(18 <= p['age'] <= 64 for p in f)):
                credit += .25 * max(0, min(most, w * most / e) - q * max(0, max(agi, w) - (s2 if st == 'JOINT' else s1)))
        out.append((D, pre, pre - credit, agi))
    return out
def person(age, filer=True, young=False):
    p = dict(age=age, lt=R.choice([0, 0, 1, 1, 1, -1]) * R.choice([500, 1000, 2000, 5000, 12000, 21000, 60000]), st=R.choice([0, 0, 0, 0, 1, -1]) * R.choice([400, 2000, 7000]), w=0, blind=0, dis=0, prem=0, ss=0, nd=0)
    if filer: p['w'] = R.choice([0, 0, 12000, 24000, 33000, 41000, 48000, 53000, 58000, 64000, 72000, 85000, 125000])
    if R.random() < (.25 if young else .08): p['dis'] = 1
    if young:
        what = R.choice(['prem', 'prem', 'prem', 'ss', 'ss', 'blind', 'prem ss', 'prem blind', 'ss blind'])
        if 'prem' in what: p['prem'] = R.choice([800, 2400, 4500, 7000, 10000, 13000, 16000, 20000, 26000, 34000])
        if 'ss' in what: p['ss'] = R.choice([4800, 9600, 12000, 18000, 24000])
        if 'blind' in what: p['blind'] = 1
    elif filer:
        if R.random() < .3: p['prem'] = R.choice([1200, 3000, 6000, 9000])
        if R.random() < .12: p['ss'] = R.choice([7200, 14400])
        if R.random() < .06: p['blind'] = 1
    return p
yp = lambda age: person(age, True, True); kid = lambda: person(A(0, 1), False)
KINDS = {
 'Under 18, files alone': lambda: [('SINGLE', [yp(A(14, 17))], [])],
 'Parent under 18, one or two children': lambda: [('HEAD_OF_HOUSEHOLD', [yp(A(16, 17))], [kid() for _ in range(A(1, 2))])],
 'Both spouses under 18, joint': lambda: [('JOINT', [yp(17), R.choice([yp, person])(16)], [])],
 'Both spouses under 18 and child, joint': lambda: [('JOINT', [yp(17), R.choice([yp, person])(16)], [kid()])],
 'Adult and spouse under 18, joint': lambda: [('JOINT', [person(A(18, 24)), yp(17)], [])],
 'Adult, spouse under 18, one or two children, joint': lambda: [('JOINT', [person(A(18, 24)), yp(17)], [kid() for _ in range(A(1, 2))])],
 'Adult and spouse under 18, separate returns': lambda: [('SEPARATE', [person(A(18, 24))], []), ('SEPARATE', [yp(17)], [])],
 'Adult of 18 to 24 alone': lambda: [('SINGLE', [person(A(18, 24))], [])],
}
M4 = (('D', 'nm_net_capital_gains_deduction'), ('T', 'nm_income_tax_before_non_refundable_credits'), ('F', 'nm_income_tax'), ('L', 'nm_low_income_comprehensive_tax_rebate'), ('M', 'nm_medical_care_expense_deduction'))
lines, key, n = [], {}, 0
for y in (2023, 2024, 2025):
    for agi, mu in ((1, 1), (1, 1), (0, 1), (1, 0)):
        n += 1; P, T, U, H, want, idx = [], [], [], [], {q: [] for q, _ in M4}, []; h = 0
        for kind, make in KINDS.items():
            for _ in range(N):
                rs = make(); h += 1; names, mar, mem = [], [], []
                for t, (st, fs, ds) in enumerate(rs):
                    mine = []
                    for i, p in enumerate(fs + ds):
                        nm = f'p{h}{"ab"[t]}{i}'; mine.append(nm); names.append(nm)
                        e = [f"age: {p['age']}"] + [f'{v}: {p[q]}' for v, q in (('employment_income', 'w'), ('long_term_capital_gains', 'lt'), ('short_term_capital_gains', 'st'), ('medical_expense_health_insurance_premiums', 'prem'), ('social_security_disability', 'ss')) if p[q]]
                        e += ['is_blind: true'] * p['blind'] + ['is_permanently_and_totally_disabled: true'] * p['dis']
                        P.append(f"      {nm}: {{{', '.join(e)}}}")
                        if i < len(fs): mar.append(nm)
                        else: U.append(f'      u{nm}: {{members: [{nm}]}}')
                    mem.append(mine)
                U.append(f"      u{h}: {{members: [{', '.join(mar)}]}}"); L = law(rs, y)
                for t, ((st, _, _), x) in enumerate(zip(rs, L)):
                    T.append(f"      t{h}{'ab'[t]}: {{members: [{', '.join(mem[t])}], filing_status: {st}" + (f', adjusted_gross_income: {round(x[3], 2)}' if agi else '') + '}')
                    for q, v in zip('DTFLM', (x[0], x[1], x[2], -1, -1)): want[q].append(round(v, 4))
                H.append(f"      h{h}: {{members: [{', '.join(names)}], state_code: NM}}")
                young = [p for _, fs, _ in rs for p in fs if p['age'] < 18]
                idx.append((kind, len(rs), dict(prem=any(p['prem'] for p in young), ss=any(p['ss'] for p in young), ss_adult=any(p['ss'] for _, fs, _ in rs for p in fs if p['age'] > 17), blind=any(p['blind'] for p in young), dis=any(p['dis'] for p in young))))
        for q, v in M4:
            nm = f'MORE{n:02d}{q}'
            lines += [f'- name: {nm}', f'  period: {y}', '  absolute_error_margin: 0.06', '  input:', '    people:'] + P + ['    tax_units:'] + T + (['    marital_units:'] + U if mu else []) + ['    households:'] + H + ['  output:', f"    {v}: [{', '.join(map(str, want[q]))}]", '']
            key[nm] = dict(year=y, agi=agi, mu=mu, want=want[q], idx=idx)
open('more.yaml', 'w').write('\n'.join(lines)); json.dump(key, open('more_key.json', 'w'))
print(len(key), 'cases', sum(len(k['idx']) for a, k in key.items() if a.endswith('D')), 'households')
