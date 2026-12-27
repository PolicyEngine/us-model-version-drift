"""Neighbours of the two new edits: claimed spouses on separate returns, and families in which some or all have no Social Security number. Same law() as gen.py."""
import json
src = open('gen.py').read(); head, tail = src.split("if __name__ == '__main__':\n"); exec(head.replace('Random(41226)', 'Random(71226)'))
NOT0 = G[:-1]
KINDS = {
 'Separate returns, the claimed spouse of 17 has the child': lambda: [('SEPARATE', [P(A(18, 24), W, G)], []), ('SEPARATE', [P(17, LOW, NOT0, cl=1)], [kid()])],
 'Separate returns of 17 and 16, the younger claimed by another return, child': lambda: [('SEPARATE', [P(17, W, NOT0)], [kid()]), ('SEPARATE', [P(16, LOW, NOT0, cl=1)], [])],
 'Adult and spouse of 17, joint, one of two children has no number': lambda: [('JOINT', [P(A(18, 24), W, G), P(17, LOW, NOT0)], [kid(no=1), kid()])],
 'Adult and spouse of 17 without numbers, joint, child with one': lambda: [('JOINT', [P(A(18, 24), W, G, no=1), P(17, LOW, NOT0, no=1)], [kid()])],
 'Parent under 18, one of two children has no number': lambda: [('HEAD_OF_HOUSEHOLD', [P(A(16, 17), W, NOT0)], [kid(no=1), kid()])],
 'Adult and spouse of 17, joint, premiums, child without a number': lambda: [('JOINT', [P(A(18, 24), W, G, PR), P(17, LOW, NOT0, PR)], [kid(no=1)])],
 'Claimed minor without a number, low wages': lambda: [('SINGLE', [P(17, (0, 1000, 4000, 8000, 11000, 14000), (0, 500, 2000, 6000, 12000, 21000), cl=1, no=1)], [])],
 'Minor without a number, nobody claims them': lambda: [('SINGLE', [P(A(15, 17), W, NOT0, no=1)], [])],
 'Two parents of 40 to 50 and children of 17 and 15, joint, no numbers': lambda: [('JOINT', [P(A(40, 50), W, G, no=1), P(A(40, 50), W, G, no=1)], [P(17, g=NOT0, no=1), P(15, no=1)])],
}
import textwrap; exec(textwrap.dedent(tail).replace("f'MINE", "f'XTRA").replace('mine.yaml', 'extra.yaml').replace('mine_key', 'extra_key'))
