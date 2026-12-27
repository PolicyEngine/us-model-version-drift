"""504 households for 2023 to 2025 in which a younger filer supports an older person. Tables, tax(), ctc(), gains() and the writer come from gen.py; law() is written here, apart from the model."""
import json
src = open('gen.py').read(); head, tail = src.split("if __name__ == '__main__':\n"); exec(head.replace('Random(41226)', 'Random(121226)'))
plain = person_line
def person_line(p): return plain(p)[:-1] + (f", tax_unit_role_input: {p['role']}" if p.get('role') else '') + '}'
# The older one: 'qc' 1 if a qualifying child (a disabled sibling, or a younger child), 0 if a qualifying relative only.
def law(returns, y):
    out = []; every = [p for _, f, _ in returns for p in f]; kids = sum(p['qc'] for _, _, d in returns for p in d)
    for st, f, d in returns:
        sep = st == 'SEPARATE'; k = {'SINGLE': 's', 'SEPARATE': 'm'}.get(st, 'j'); a = agi_of(f, 1500 if sep else 3000); n = sum(p['qc'] for p in d)
        std = STD[y][{'SINGLE': 0, 'SEPARATE': 0, 'JOINT': 1, 'HEAD_OF_HOUSEHOLD': 2}[st]]
        D = gains(every, y) / 2 if sep else gains(f, y)
        C = 4000 * max(0, len(d) - 1) if st in ('JOINT', 'HEAD_OF_HOUSEHOLD') else 0
        lo, hi = {'SINGLE': (15000, 35000), 'SEPARATE': (15000, 35000), 'HEAD_OF_HOUSEHOLD': (20000, 50000)}[st]
        M = (.25 if a <= lo else .15 if a <= hi else .1) * sum(p['prem'] for p in f) if y < 2025 else 0   # what the filer pays, not the older one
        top, s0, q0 = {'SINGLE': (36667, 20000, .15), 'SEPARATE': (27500, 15000, .2)}.get(st, (55000, 30000, .1))
        X = (len(f) + len(d)) * (2500 - q0 * max(0, a - s0)) if a <= top else 0
        pre = tax(max(0, a - std - D - C - M - X), k, y)
        if sep: child, work = ctc(agi_of(every, 3000), y) * kids / 2, 0
        else:
            child = ctc(a, y) * n; work = 0; e, m, s1, s2 = (E0, E1, E2)[min(2, n)][y]; r1 = (.0765, .1598, .2106)[min(2, n)]; w = sum(p['w'] for p in f)
            if max(0, sum(p['lt'] for p in f)) <= INV[y] and (n or any(p['age'] >= 18 for p in f)): work = .25 * max(0, min(m, w * m / e) - r1 * max(0, max(a, w) - s1))
        out.append(dict(D=D, F=pre - child - work, C=child, M=M, a=a, cl=0))
    return out
BIG = (500, 2000, 6000, 12000, 30000, 80000); LITTLE = (0, 400, 1500, 3000, 4600)   # below the exemption amounts of 4,700, 5,050 and 5,200
young = lambda **k: P(A(0, 16), W, (0, 0, 1000, 6000, 21000), PR, **k)
def older(**k):
    p = P(17, (0,), BIG if k.get('dis') else (0,), PR, **k)
    if not k.get('dis'): p[R.choice(['w', 'lt'])] = R.choice(LITTLE)
    return p
role = lambda p, r: {**p, 'role': r}
def under(p): return P(A(0, max(0, p['age'] - 1)), qc=1)
def with_child():
    f = young(); f['age'] = max(1, f['age']); return [('HEAD_OF_HOUSEHOLD', [f], [older(dis=1, qc=1), under(f)])]
KINDS = {
 'Filer of 0 to 16, disabled sibling of 17 with gains': lambda: [('HEAD_OF_HOUSEHOLD', [young()], [older(dis=1, qc=1)])],
 'Filer of 0 to 16, unrelated dependent of 17 with little income': lambda: [('SINGLE', [young()], [older(rel=0, qc=0)])],
 'Filer of 0 to 16, sibling of 17 with little income': lambda: [('HEAD_OF_HOUSEHOLD', [young()], [older(qc=0)])],
 'Filer of 1 to 16, disabled sibling of 17 and a younger sibling': with_child,
 'Filer of 16 on a separate return, disabled sibling of 17': lambda: [('SEPARATE', [P(16, W, (0, 1000, 6000, 21000), PR)], [older(dis=1, qc=1)]), ('SEPARATE', [P(A(18, 24), W, G)], [])],
 'Filer of 0 to 16 and an older dependent of 17, roles entered': lambda: [(('HEAD_OF_HOUSEHOLD', [role(young(), 'HEAD')], [role(older(dis=1, qc=1), 'DEPENDENT')]) if R.random() < .5 else ('SINGLE', [role(young(), 'HEAD')], [role(older(rel=0, qc=0), 'DEPENDENT')]))],
}
import textwrap; exec(textwrap.dedent(tail).replace("f'MINE", "f'OLDR").replace('mine.yaml', 'old.yaml').replace('mine_key', 'old_key'))
