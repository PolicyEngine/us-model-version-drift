"""Single households with the amounts that I worked out by hand: (name, state, month, fiscal year, adults, children, lawful amounts, main, commit).
Adults: study, hours, yearly pay, tax unit, marital unit. Children: age, parents at home, tax unit, one = only one id entered."""
E = ("PT", 15, 23400); E2 = ("FT", 15, 23400); F, P = ("FT", 0, 0), ("PT", 0, 0)
L = [
 # A full-time single parent beside a childless student who earns; Iowa's limit counts from November 2026 (9 October 2026 mid-month)
 ("Iowa Oct 2026, before the limit", "IA", "2026-10", 2027, [E2, F], [(3, [1])], "405 both exempt", 405, 405),
 ("Iowa Nov 2026, with the limit", "IA", "2026-11", 2027, [E2, F], [(3, [1])], "562", 159, 562),
 ("Kentucky Jun 2026, before the limit", "KY", "2026-06", 2026, [F, F], [(4, [0]), (2, [1])], "994", 994, 994),
 ("Kentucky Jul 2026, with the limit", "KY", "2026-07", 2026, [F, F], [(4, [0]), (2, [1])], "994", 785, 994),
 ("Indiana Aug 2026, last month of the limit", "IN", "2026-08", 2026, [F, F], [(4, [0]), (2, [1])], "994", 785, 994),
 ("Indiana Sep 2026, after the limit", "IN", "2026-09", 2026, [F, F], [(4, [0]), (2, [1])], "994", 994, 994),
 ("Kansas, child of 11", "KS", "2025-06", 2025, [F, F], [(11, [1])], "536", 292, 536),
 ("Kansas, child of 12", "KS", "2025-06", 2025, [F, F], [(12, [1])], "292", 292, 292),
 ("Kansas gross limit, one cent under", "KS", "2025-06", 2025, [("FT", 19, 20280), ("FT", 19, 20279.88)], [(7, [0]), (4, [1])], "228", 423, 228),
 ("Kansas gross limit, exactly at it", "KS", "2025-06", 2025, [("FT", 19, 20280), ("FT", 19, 20280)], [(7, [0]), (4, [1])], "228", 423, 228),
 ("Kansas gross limit, one cent over", "KS", "2025-06", 2025, [("FT", 19, 20280), ("FT", 19, 20280.12)], [(7, [0]), (4, [1])], "0", 423, 0),
 ("Utah part-time mother beside an aunt listed first (must not move)", "UT", "2025-06", 2025, [F, E], [(3, [1])], "536 or 129", 536, 536),
 ("Washington unmarried parents (must not move)", "WA", "2025-06", 2025, [E2, F], [(3, [0, 1])], "129 or 536", 129, 129),
 # The order of the claims beside a full-time single parent listed last
 ("Kansas: relative, part-time mother with $23,400 and a child of 2, full-time single parent with a child of 4", "KS", "2025-06", 2025, [F, E, F], [(2, [1]), (4, [2])], "572", 572, 975),
 ("Kansas: the same, the relative earns and the mother doesn't", "KS", "2025-06", 2025, [E2, P, F], [(2, [1]), (4, [2])], "975", 572, 572),
 ("Kansas: the same, the mother listed first", "KS", "2025-06", 2025, [E, F, F], [(2, [0]), (4, [2])], "572", 572, 572),
 ("Washington: relative, unmarried parents with a child of 2, the first with $23,400, single parent with a child of 4", "WA", "2025-06", 2025, [F, E2, F, F], [(2, [1, 2]), (4, [3])], "572 or 975", 572, 975),
 ("Kansas: student with a child of 8 with one id, part-time mother with $23,400 and a child of 2, single parent with a child of 4", "KS", "2025-06", 2025, [F, E, F], [(8, [0], 1), (2, [1]), (4, [2])], "1009, or 766 if the first is no single parent", 766, 1158),
 ("Kentucky: the same", "KY", "2026-07", 2026, [F, E, F], [(8, [0], 1), (2, [1]), (4, [2])], "all three exempt", None, None),
]
def homes():
    out = []
    for name, st, mo, fy, ad, ch, law, main, now in L:
        A = [dict(s=s, h=h, year=y, pay=round(y / 12), age=30 + i, tu=i, mu=i) for i, (s, h, y) in enumerate(ad)]
        out.append(dict(name=name, st=st, mo=mo, fy=fy, A=A, C=[dict(age=c[0], par=c[1], tu=c[1][0], one=len(c) > 2) for c in ch], law=law, main=main, now=now))
    return out
