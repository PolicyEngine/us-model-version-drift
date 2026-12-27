"""The made-up homes, five results for each, and the lawful amount. Written apart from the model's formula.
Loads the generator of the round before (count.py): the same 2,420 homes in 22 states with a limit, 110 each."""
import collections, importlib.util, itertools, random, sys
sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location('c', '/w/us-hub/fixes/repairs-1226/13072w/small/work/count.py')
c = importlib.util.module_from_spec(s); s.loader.exec_module(c)
need, young, amount = c.needs, c.young, c.amount
FREE = ['PA', 'OH', 'MI', 'TN']  # four states without a limit
def free_homes():
    r = random.Random(27); return [c.home(r, st) for st in FREE for _ in range(110)]
def ids(h, q, on=True): return c.ids(h, q) if on else [0, 0]
def alone(h, i):
    A = h['A']; return sum(x['mu'] == A[i]['mu'] for x in A) == 1 and sum(x['tu'] == A[i]['tu'] for x in A) == 1
def named(h, q, on=True): return [x - 1 for x in ids(h, q, on) if 0 < x < 91]
def only_by_ids(h, q, on=True):
    a, b = ids(h, q, on); return a - 1 if a and b >= 91 and alone(h, a - 1) else None
def students(h): return [i for i, a in enumerate(h['A']) if need(a)]
def exempt_singles(h, on=True):
    return {i for q in h['C'] if q['age'] < 12 for i in [only_by_ids(h, q, on)] if i is not None and need(h['A'][i]) and h['A'][i]['study'] == 'FT'}
def r_before(h, on=True):  # 62ff7569
    if not any(map(young, h['C'])): return set()
    got = students(h); return set(got[:1] if h['st'] in ('MO', 'GA') else got)
def r_main(h, on=True):
    y = sum(map(young, h['C']))
    if h['st'] in FREE: return set(students(h)) if y else set()
    return set(students(h)[:min(y, 1) if h['st'] in c.HH else y])
def r_old(h, on=True): return c.by_new(h, on)  # 084e1d39
def r_new(h, on=True, unknown=True, shared=True):
    if h['st'] in FREE: return r_main(h) | exempt_singles(h, on)
    S, M = exempt_singles(h, on), r_main(h)
    left = [q for q in h['C'] if young(q) and only_by_ids(h, q, on) not in S]
    own = {i for q in left for i in named(h, q, on) if shared or h['st'] in c.CH or not S & set(named(h, q, on))}
    line = [i for i in students(h) if i not in S and (i in M or i in own)]
    got = set(line[:min(len(left), 1) if h['st'] in c.HH else len(left)])
    if S and unknown and any(map(young, h['C'])):
        for q in h['C']:
            a, b = ids(h, q, on)
            if q['age'] < 12 and a and not b and need(h['A'][a - 1]) and h['A'][a - 1]['study'] == 'FT' and alone(h, a - 1): got.add(a - 1)
    return S | got
def ways(h, wide=False, strict=False):
    """(weight, lawful set) for every way to share the care of the children under six. wide: any adult can give it.
    strict: a full-time single parent whose only children under 12 are cared for by somebody else isn't responsible for one."""
    A, C = h['A'], h['C']; Y = [k for k, q in enumerate(C) if young(q)]; out = []
    for care in itertools.product(*[(range(len(A)) if wide else C[k]['parents']) for k in Y]):
        who = dict(zip(Y, care))
        S = {q['parents'][0] for k, q in enumerate(C) if q['age'] < 12 and len(q['parents']) == 1 and need(A[q['parents'][0]]) and A[q['parents'][0]]['study'] == 'FT'
             and (not strict or who.get(k, q['parents'][0]) == q['parents'][0])}
        cl = {i for i in care if need(A[i])} - S
        if h['st'] not in c.HH or not cl: out.append((1, S | cl))
        else: out += [(1 / len(cl), S | {i}) for i in sorted(cl)]
    t = sum(w for w, _ in out); return [(w / t, x) for w, x in out]
def kind(h):
    A, C = h['A'], h['C']; S = exempt_singles(h); cl = set(students(h))
    P = {i for q in C if young(q) for i in [only_by_ids(h, q)] if i in cl and A[i]['study'] == 'PT'}
    if not S and len(cl) < 2: return 'no choice: one student needs an exemption, or none'
    if S and not cl - S: lab = 'full-time single parents only'
    elif not cl - S - P: lab = ('full-time and part-time single parents only' if S else 'part-time single parents only')
    else:
        k = set()
        for i in cl - S - P:
            q = [x for x in C if i in x['parents']]
            k.add('a parent of a couple' if any(len(x['parents']) > 1 and x['age'] < 12 for x in q) else 'a parent with an unknown second id' if any(x['one_id'] for x in q)
                  else 'a parent whose child is too old' if q else 'a student without a child')
        lab = ('full-time single parent, with ' if S else 'part-time single parent, with ' if P else 'no single parent: ') + ' and '.join(sorted(k))
        if S and any(len(x['parents']) > 1 and set(x['parents']) & S for x in C if x['age'] < 12): lab += ' of a child they share'
    return lab + ('' if any(map(young, C)) else ' (no child under six)')
