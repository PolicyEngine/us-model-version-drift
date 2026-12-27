"""hand.py : two amounts for each invented household, both worked out here from its facts and without the model: what the law gives, and what main's formulas give.
Imported by count.py with the household generator as g."""
import importlib.util, pathlib, sys
sys.dont_write_bytecode = True
D = pathlib.Path(__file__).resolve().parent
s = importlib.util.spec_from_file_location("g", D / "homes.py"); g = importlib.util.module_from_spec(s); s.loader.exec_module(g)
I, C = g.ONE, g.TWO
# ---- the law
S = {y: round(542 + (I[y] - 674) * 2 / 3, 2) for y in I}; SC = {y: round(738 + (C[y] - 1011) * 2 / 3, 2) for y in C}
S.update({2019: 606.66, 2024: 721, 2025: 737.33, 2026: 755.33, 2027: 778.67}); SC.update({2019: 835.34, 2024: 1007, 2025: 1030.67, 2026: 1058, 2027: 1093.33})
A, AC = {y: v + 61 for y, v in I.items()}, {y: v + 91 for y, v in C.items()}
PNA = {y: 89 for y in range(2011, 2024)} | {2024: 125, 2025: 128, 2026: 132, 2027: 137}
PAYEE = {y: 25 for y in range(2011, 2024)} | {2024: 54, 2025: 55, 2026: 57, 2027: 59}
P94, P94S = {2024: 1521, 2025: 1556, 2026: 1597, 2027: 1650}, {2024: 1270, 2025: 1293.67, 2026: 1321, 2027: 1356.33}
abd = lambda f: f["age"] >= 65 or f.get("is_ssi_disabled") or f.get("is_blind")
def law(kind, people, year, ssi):
    """Yearly aid under the statute and the manual, None or "gross" where this check has no rule of its own."""
    claim = [(role, f, x) for (role, f), x in zip(people, ssi) if abd(f)]
    pair = [f for role, f in people if role in ("claimant", "spouse")]
    both = len(pair) == 2 and all(abd(f) for f in pair) and not any(f.get("facility") for f in pair)
    home = lambda fs: sum(1 for f in fs if not f.get("facility"))
    units = [[c for c in claim if c[0] != "mate"]] + [[c] for c in claim if c[0] == "mate"] if both else [[c] for c in claim]
    aid = 0
    for unit in units:
        fs = [f for _, f, _ in unit]; on = any(x > 0 for _, _, x in unit); role = unit[0][0]
        family = pair if role in ("claimant", "spouse") else fs
        others = home([f for _, f in people]) - home(family)
        deemed = role == "claimant" and any(r == "spouse" and not abd(f) and (f.get("wages") or f.get("pension")) for r, f in people)
        unearned = sum(f.get("ss", 0) for f in fs); wages = sum(f.get("wages", 0) for f in fs)
        savings = sum(f.get("savings", 0) for f in family)
        if fs[0].get("facility"):
            if not on and savings > 10000: continue
            aid += 12 * max(PNA[year] - (30 if on else max(unearned - 20, 0)), 0); continue
        shared = others > 0 or fs[0].get("another")
        # The manual's exceptions: a waiver, a separate household since 2018, a homeless SSI recipient, a child with a parent included (manual of 03/2019 and later, POMS SI 00835.060 E.1).
        if fs[0].get("waiver") or ("own lease" in kind and year >= 2018) or (fs[0].get("homeless") and on and year >= 2019 and not fs[0].get("another")): shared = False
        # SSI at the rate for one's own household, because of a declared disaster.
        if kind.endswith(", disaster") and on and year >= 2019: shared = False
        standard = (SC if shared else AC)[year] if both and role != "mate" else (S if shared else A)[year]
        if "before 1994" in kind: standard = (P94S if shared else P94).get(year, standard + (263 if shared else 15) * kind.startswith("twin"))
        two = both and role != "mate"
        full = C[year] if two else I[year]; rate = full * 2 / 3 if fs[0].get("another") else full
        gross = unearned + wages + (rate if on else 0)
        if deemed and not on: return None
        if deemed and gross + sum(f.get("wages", 0) + f.get("pension", 0) for r_, f in people if r_ == "spouse") + (C[year] - I[year]) > 3 * I[year]: return "gross"
        if gross > (6 if two else 3) * I[year]:
            if on: return "gross"
            continue
        if not on and savings > 10000: continue
        needs = PAYEE[year] * sum(bool(f.get("payee")) for f in fs) + sum(min(100, .05 * gross) for f in fs if f.get("guardian"))
        if on: countable = rate - 20
        else: countable = max(unearned - 20, 0) + max(wages - max(20 - unearned, 0) - 65, 0) / 2
        aid += 12 * max(standard + needs - countable, 0)
    return aid
# ---- main's formulas
by_year = lambda early, *late: {y: early for y in range(2011, 2024)} | dict(zip(range(2024, 2028), late))
OLD = {"INDIVIDUAL_LIVING_ALONE": by_year(735, 1004, 1028, 1055, 1055), "INDIVIDUAL_LIVING_WITH_OTHERS": by_year(542, 721, 737.33, 755.33, 755.33),
       "COUPLE_LIVING_ALONE": by_year(1102, 1506, 1541, 1582, 1582), "COUPLE_LIVING_WITH_OTHERS": by_year(738, 1007, 1030.67, 1058, 1058),
       "COUPLE_LIVING_ALONE_PRE_1994": by_year(1102, 1521, 1556, 1597, 1597), "COUPLE_LIVING_WITH_OTHERS_PRE_1994": by_year(738, 1270, 1030.67, 1321, 1321)}
OLD_PNA, OLD_PAYEE = by_year(89, 125, 128, 132, 132), by_year(25, 54, 55, 57, 57)
def main_amount(kind, people, year, ssi, entered):
    """Yearly aid by main's formulas: everybody without an entry counts alone, and an SSI recipient's other income is added to the SSI rate."""
    pair = [(f, x) for (role, f), x in zip(people, ssi) if role in ("claimant", "spouse")]
    both = len(pair) == 2 and all(abd(f) for f, _ in pair); entry = {**g.ENTRY, **g.MORE_ENTRY, **g.SHARED_ENTRY}
    aid = 0
    def own(f, x, deem=0, deem_wages=0):
        """gross income, SSI rate, unearned and earned income of one person"""
        on = x > 0; couple_rate = both and not any(p.get("facility") for p, _ in pair) and any(p is f for p, _ in pair)
        rate = C[year] / 2 if couple_rate else I[year]
        if f.get("facility"): rate = 30
        if f.get("another"): rate = rate * 2 / 3
        return on, rate, f.get("ss", 0), f.get("wages", 0)
    for (role, f), x in zip(people, ssi):
        if not abd(f): continue
        if f["age"] < 18 and not f.get("is_blind"): continue
        on, rate, unearned, wages = own(f, x); mine = any(p is f for p, _ in pair); extra = 0
        if mine and len(pair) == 2 and not both:
            other = next(p for p, _ in pair if p is not f); income = other.get("wages", 0) + other.get("pension", 0)
            if income:
                if not on: return None
                extra, wages_deemed = other.get("pension", 0), other.get("wages", 0)
                if income > C[year] - I[year]: rate = C[year] * (2 / 3 if f.get("another") else 1)
            else: wages_deemed = 0
        else: wages_deemed = 0
        gross = unearned + wages + extra + wages_deemed + (rate if on else 0)
        savings = sum(p.get("savings", 0) for p, _ in pair) if mine else f.get("savings", 0)
        if both and mine:
            unit = [own(p, q) for p, q in pair]; total = sum(u + w + (r if o else 0) for o, r, u, w in unit); fail = total > 6 * I[year]
        else: total = gross; fail = gross > 3 * I[year]
        if fail or (not on and savings > 10000): continue
        need = OLD_PAYEE[year] * bool(f.get("payee")) + (min(100, .05 * total) if f.get("guardian") else 0)
        place = entry[kind] if entered else "INDIVIDUAL_LIVING_ALONE"
        if entered and role not in ("claimant", "spouse"): place = "INDIVIDUAL_LIVING_WITH_OTHERS"
        count = lambda u, w: max(u - 20, 0) + max(w - max(20 - u, 0) - 65, 0) / 2
        if f.get("facility"):
            aid += 12 * max(OLD_PNA[year] + OLD_PAYEE[year] * bool(f.get("payee")) - (max(30 + unearned, 0) if on else count(unearned, wages)), 0); continue
        if "COUPLE" in place:
            needs = sum(OLD_PAYEE[year] * bool(p.get("payee")) for p, _ in pair)
            if on: countable = sum(r for _, r, _, _ in unit) + (0 if "1994" in place else sum(u for _, _, u, _ in unit)) - 20
            else: countable = count(sum(u for _, _, u, _ in unit), sum(w for _, _, _, w in unit))
            aid += 12 * max(OLD[place][year] + needs - countable, 0) / 2; continue
        if f.get("waiver"): place = "INDIVIDUAL_LIVING_ALONE"
        countable = rate + unearned + extra - 20 if on else count(unearned, wages)
        aid += 12 * max(OLD[place][year] + need - countable, 0)
    return aid
def homes_of(y, e): return g.late_households(y, e) if e > 5 else g.households(y, e) if e < 2 else g.more_households(y, e == 3) if e < 4 else g.shared_households(y, e == 5)
