"""The description's table rows: households, what the description says for each version, and the lawful amount by hand.
(key, state, month, adults (study, hours, pay a year, [return], [marriage], [age]), children (age, id 1, id 2, return), before, main, now)"""
F, P, FE, PE, N = ('FT', 0, 0), ('PT', 0, 0), ('FT', 15, 23400), ('PT', 15, 23400), ('-', 0, 0)
J, K, A7, D = '2025-06', '2026-07', '2027-01', None
def m(a, tu, mu, age=30): return (*a, tu, mu, age)
ROWS = [
 # single parents only
 ('KS two single parents 7 4', 'KS', J, [F, F], [(7, 1, 81, 0), (4, 2, 82, 1)], 975, 768, 975),
 ('IL two single parents 4 2', 'IL', J, [F, F], [(4, 1, 81, 0), (2, 2, 82, 1)], 975, 768, 975),
 ('KY two single parents 4 2', 'KY', K, [F, F], [(4, 1, 81, 0), (2, 2, 82, 1)], 994, 785, 994),
 ('KY the same, second part-time', 'KY', K, [F, P], [(4, 1, 81, 0), (2, 2, 82, 1)], 994, 785, 994),
 ('KY three single parents 4 2 3, two part-time', 'KY', K, [F, P, P], [(4, 1, 81, 0), (2, 2, 82, 1), (3, 3, 83, 2)], 1421, 994, 1183),
 ('UT two single parents 7 3, second part-time', 'UT', J, [F, P], [(7, 1, 81, 0), (3, 2, 82, 1)], 975, 768, 975),
 ('MO two single parents 4 2', 'MO', J, [F, F], [(4, 1, 81, 0), (2, 2, 82, 1)], 768, 768, 975),
 ('GA two single parents 4 2', 'GA', J, [F, F], [(4, 1, 81, 0), (2, 2, 82, 1)], 768, 768, 975),
 ('KS two single parents 7 4, 20,280 each', 'KS', J, [('FT', 19, 20280)] * 2, [(7, 1, 81, 0), (4, 2, 82, 1)], 228, 423, 228),
 # a full-time single parent beside another student
 ('KS couple 8, first 21,660, single parent 2', 'KS', A7, [m(('PT', 19, 21660), 0, 0), m(F, 1, 1), m(F, 0, 0)], [(8, 1, 3, 0), (2, 2, 82, 1)], 864, 439, 808),
 ('KY couple 2, first 15,360, single parent 3', 'KY', A7, [m(('FT', 18, 15360), 0, 0), m(F, 0, 0), m(F, 2, 2)], [(2, 1, 2, 0), (3, 3, 82, 2)], 990, 565, 1023),
 ('IL couple 2, single parent 4', 'IL', J, [m(F, 0, 0), m(F, 0, 0), m(F, 2, 2)], [(2, 1, 2, 0), (4, 3, 82, 2)], 1158, 768, 975),
 ('KY single parent 4, part-time single parent 2, relative', 'KY', K, [F, P, F], [(4, 1, 81, 0), (2, 2, 82, 1)], 1183, 785, 994),
 ('WA relative 23,400, single parent 3', 'WA', J, [FE, F], [(3, 2, 81, 1)], 361, 129, 536),
 ('UT aunt, single mother 23,400, 3', 'UT', J, [F, FE], [(3, 2, 81, 1)], 361, 536, 129),
 ('KS parent of 12 with 23,400, single parent 4', 'KS', J, [FE, F], [(12, 1, 81, 0), (4, 2, 82, 1)], 572, 361, 768),
 ('KS single parent of 8 shares 3', 'KS', J, [F, F], [(3, 1, 2, 0), (8, 1, 81, 0)], 975, 768, 975),
 ('GA single parent of 8 shares 3', 'GA', J, [F, F], [(3, 1, 2, 0), (8, 1, 81, 0)], 768, 768, 975),
 ('MO single parent of 8 shares 3', 'MO', J, [F, F], [(3, 1, 2, 0), (8, 1, 81, 0)], 768, 768, 975),
 ('KS single parent 4, student with 8, one id', 'KS', J, [F, F], [(4, 1, 81, 0), (8, 2, 0, 1)], 975, 768, 975),
 ('KS relative, part-time mother 23,400 2, single parent 4', 'KS', J, [F, PE, F], [(2, 2, 81, 1), (4, 3, 82, 2)], 766, 572, 572),
 ('TX the same', 'TX', A7, [F, PE, F], [(2, 2, 81, 1), (4, 3, 82, 2)], 829, 623, 623),
 ('KS student with 8, one id, the same mother and single parent', 'KS', J, [F, PE, F], [(8, 1, 0, 0), (2, 2, 81, 1), (4, 3, 82, 2)], 1009, 766, 1009),
 ('KS relative, single parent 8', 'KS', J, [F, F], [(8, 2, 81, 1)], 292, 292, 536),
 ('PA relative, single parent 8', 'PA', J, [F, F], [(8, 2, 81, 1)], 292, 292, 536),
 ('KS two students 8 and 9, the second with one id', 'KS', J, [F, F], [(8, 1, 81, 0), (9, 2, 0, 1)], 536, 536, 768),
 ('PA the same', 'PA', J, [F, F], [(8, 1, 81, 0), (9, 2, 0, 1)], 536, 536, 768),
 ('UT aunt, single mother of 4 and 2', 'UT', J, [F, F], [(4, 2, 81, 1), (2, 2, 81, 1)], 975, 975, 975),
 # the parents choose
 ('WA married, joint, 3, first 23,400, no ids', 'WA', J, [m(FE, 0, 0), m(F, 0, 0)], [(3, 0, 0, 0)], 361, 129, 536),
 ('WA married, separate returns, no ids', 'WA', J, [m(FE, 0, 0), m(F, 1, 0)], [(3, 0, 0, 0)], 361, 129, 536),
 ('WA unmarried with ids', 'WA', J, [FE, F], [(3, 1, 2, 0)], 361, 129, 536),
 ('WA unmarried with ids, other order', 'WA', J, [F, FE], [(3, 1, 2, 1)], 361, 536, 536),
 ('KS married 4, 5,655 and 3,770', 'KS', J, [m(('FT', 15, 5655), 0, 0), m(('FT', 10, 3770), 0, 0)], [(4, 0, 0, 0)], 640, 484, 521),
 ('GA married 4, 3,770 and none', 'GA', J, [m(('FT', 10, 3770), 0, 0), m(F, 0, 0)], [(4, 0, 0, 0)], 521, 521, 536),
 ('UT aunt, part-time mother 23,400, 3', 'UT', J, [F, PE], [(3, 2, 81, 1)], 361, 536, 129),
 ('KS married, separate returns, own children 3 and 8, first 23,400', 'KS', J, [m(PE, 0, 0), m(F, 1, 0)], [(3, 1, 81, 0), (8, 2, 82, 1)], 572, 361, 768),
 ('KS student with 8, one id, part-time mother 2', 'KS', J, [F, P], [(8, 1, 0, 0), (2, 2, 81, 1)], 975, 768, 975),
 # keeps main's result
 ('KY file apart 4 2, no ids', 'KY', K, [F, F], [(4, 0, 0, 0), (2, 0, 0, 1)], 994, 785, 785),
 ('WA unmarried, no ids, earner first', 'WA', J, [FE, F], [(3, 0, 0, 0)], 361, 129, 129),
 ('WA unmarried, no ids, earner second', 'WA', J, [F, FE], [(3, 0, 0, 1)], 361, 536, 536),
 ('KY married, separate returns, 4 2', 'KY', K, [m(F, 0, 0), m(F, 1, 0)], [(4, 0, 0, 0), (2, 0, 0, 1)], 994, 785, 785),
 ('KS married 7 4', 'KS', J, [m(F, 0, 0), m(F, 0, 0)], [(7, 0, 0, 0), (4, 0, 0, 0)], 975, 768, 768),
 ('KY two part-time single parents 4 2', 'KY', K, [P, P], [(4, 1, 81, 0), (2, 2, 82, 1)], 994, 785, 785),
 ('KS mother of 45, her daughter of 20 on her return with a child of 2', 'KS', J, [m(N, 0, 0, 45), m(F, 0, 1, 20)], [(2, 2, 81, 0)], 536, 536, 536),
]
def homes():
    out = []
    for key, st, mo, ad, ch, b, n, w in ROWS:
        A = [dict(s=a[0], h=a[1], year=a[2], pay=round(a[2] / 12), tu=a[3] if len(a) > 3 else i, mu=a[4] if len(a) > 4 else i, age=a[5] if len(a) > 5 else 30) for i, a in enumerate(ad)]
        out.append(dict(name=key, st=st, mo=mo, A=A, C=[dict(age=c[0], ids=[c[1], c[2]], par=[], tu=c[3]) for c in ch], src='row', want=dict(before=b, main=n, now=w)))
    return out
