"""Nevada cash aid (TANF) by hand, from the state's manual: C-140.1 (amounts), A-322 (pregnancy), A-630.1.2 and A-1010.2.1 (who is in the size and whose income counts), A-650.4 (work expense), A-660.12 (whole dollars, at least $10). Nothing here reads the model.

The first year's higher earnings disregards aren't in it: every wage earner is taken to have used them up, as the model does.
"""

FIRST, NEXT = 254, 66  # since April 2018: $254 for one, $66 for each further person
GRANDMOTHER = 418  # C-140.1: a relative who asks for one child only


def month(m, parents, kids, bank=0, pregnant=None, alone_with_relative=False):
    """parents: [{ok: yes/no or 12 of them, wage, other}]; kids: [ok]; pregnant: the twelve months of the pregnancy, 0 = not pregnant."""
    ok = lambda x: x[m - 1] if isinstance(x, (list, tuple)) else x  # noqa: E731
    if bank > 10_000:
        return 0
    kids = [ok(k) for k in kids]
    if alone_with_relative:
        return GRANDMOTHER if any(kids) else 0
    if any(kids):
        size = sum(kids) + sum(ok(p["ok"]) for p in parents)
    elif pregnant and 6 <= pregnant[m - 1] <= 9 and ok(parents[0]["ok"]):
        size = 1  # only the woman's own needs
    else:
        return 0
    income = 0
    for p in parents:
        wage = p.get("wage", 0)
        off = max(90, wage / 5) if ok(p["ok"]) and wage else 0
        income += max(wage - off, 0) + p.get("other", 0)
    grant = int(FIRST + NEXT * (size - 1) - income + 1e-6) if FIRST + NEXT * (size - 1) > income else 0
    return grant if grant >= 10 else 0


def year(**facts):
    return sum(month(m, **facts) for m in range(1, 13))


if __name__ == "__main__":
    citizen, undocumented = {"ok": True}, {"ok": False}
    assert year(parents=[citizen], kids=[True]) == 3840
    assert year(parents=[undocumented], kids=[True]) == 3048
    assert year(parents=[undocumented, undocumented], kids=[True, True]) == 3840
    assert year(parents=[{"ok": False, "wage": 200}], kids=[True, True]) == 1440
    assert year(parents=[{"ok": False, "wage": 300}], kids=[True]) == 0
    assert year(parents=[{"ok": True, "wage": 300}], kids=[True]) == 1320
    assert year(parents=[{"ok": [False] * 2 + [True] * 10}], kids=[True]) == 3708
    assert year(parents=[citizen], kids=[], pregnant=[*range(1, 10), 0, 0, 0]) == 1016
    assert year(parents=[citizen], kids=[True] * 9) == 12 * 848
    print("ok")
