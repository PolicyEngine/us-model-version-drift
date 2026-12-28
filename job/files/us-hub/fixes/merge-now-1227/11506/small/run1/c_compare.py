"""Main, the earlier commit and the new one against the hand rule."""
import collections
import c_homes as K
import c_law as L

NAMES = {"childcare_hours_per_week": "h/wk", "childcare_hours_per_day": "h/day", "childcare_days_per_week": "days/wk", "childcare_attending_days_per_month": "days/mo"}


def line(h):
    kids = "; ".join(f"{k['age']}y {k['hours']:g}h ${k['price']:g}/wk {'own bill ' if k['own'] else ''}" + " ".join(f"{NAMES[v]} {x:g}" for v, x in k["e"].items()) for k in h["kids"])
    return f"{h['year']} {h['geo'].lower()} {h['kind']} | {h['way']} | bill {h['bill']} | parents {[w for w, _ in h['parents']]} | {kids}"


def show(R):
    homes = K.all_homes(); law = {h["id"]: L.year(h) for h in homes}
    val = lambda t, h, m="plain": R[f"{t} {m}"][str(h["id"])]
    known = lambda h: h["way"] not in ("days only", "nothing") and h["kind"] != "one child without hours"
    bad = 0
    print("homes", len(homes), dict(collections.Counter(h["group"] for h in homes)), "ways", dict(collections.Counter(h["way"] for h in homes if h["group"] != "grid")), "bills", dict(collections.Counter(h["bill"] for h in homes if h["group"] != "grid")))
    for g in ("ordinary", "special", "grid"):
        for only in ((True, False) if g != "grid" else (True,)):
            some = [h for h in homes if h["group"] == g and known(h) == only]
            print(f"##### {g}, {'hours known from the entries' if only else 'hours not known for every child'}: {len(some)} homes")
            for t in ("main", "old", "new"):
                off = [abs(val(t, h) - law[h["id"]]) for h in some]
                print(f"   {t}: exact {sum(x < 1 for x in off)}, sum off {sum(off):,.0f}, largest {max(off):,.0f}")
            for a, b in (("main", "old"), ("main", "new"), ("old", "new")):
                near, far, rows = [], [], []
                for h in some:
                    d = abs(val(a, h) - law[h["id"]]) - abs(val(b, h) - law[h["id"]])
                    if abs(d) >= 1:
                        (near if d > 0 else far).append(abs(d)); rows.append((d, h))
                moved = sum(abs(val(a, h) - val(b, h)) >= 1 for h in some)
                print(f"   {a} to {b}: moved {moved}; nearer {len(near)}, together {sum(near):,.0f}, largest {max(near, default=0):,.0f}; further {len(far)}, together {sum(far):,.0f}, largest {max(far, default=0):,.0f}")
                table = collections.Counter((h["kind"], h["way"], "bill " + h["bill"], "nearer" if d > 0 else "further") for d, h in rows)
                if g != "grid" or b == "new":
                    for k, n in sorted(table.items()):
                        if k[-1] == "further" or g == "grid":
                            print("      ", *k, n)
                if b == "new" and g != "grid":
                    for d, h in sorted(rows, key=lambda x: x[0])[:14]:
                        if d < 0:
                            print("      further by", round(-d), "|", line(h), "|", *(f"{t} {val(t, h):,.0f}" for t in ("main", "old", "new")), f"law {law[h['id']]:,.0f}")
    print("##### homes that must not move against the earlier commit: every child has 15 hours or more, by weekly hours or days a week")
    still = [h for h in homes if h["way"] in ("weekly hours", "days a week") and all(k["hours"] >= 15 for k in h["kids"]) and h["kind"] != "one child without hours"]
    moved = [h for h in still if abs(val("old", h) - val("new", h)) >= 0.02]; bad += len(moved)
    print("  ", len(still), "homes,", len(moved), "moved")
    print("##### days a month: the new reading, the exact average and the earlier rounding by hand, against the true week")
    for way in sorted({h["way"] for h in homes if "month" in h["way"]}):
        some = [h for h in homes if h["way"] == way and h["bill"] != "family" or h["way"] == way and len(h["kids"]) == 1]
        some = [h for h in some if h["kind"] not in ("one child without hours", "one child's bill only")]
        for name, f in (("new", lambda d, m: max(d * m * 12 / 52, d * (m // 4))), ("average", lambda d, m: d * m * 12 / 52), ("rounded", lambda d, m: d * int(m * 12 / 52 + 0.5))):
            got = [L.year(h, [f(k["e"]["childcare_hours_per_day"], k["e"]["childcare_attending_days_per_month"]) for k in h["kids"]]) for h in some]
            off = [abs(x - law[h["id"]]) for x, h in zip(got, some)]
            agrees = sum(abs(x - val("new", h)) < 1 for x, h in zip(got, some)) if name == "new" else ""
            print(f"   {way}: {len(some)} homes, {name}: exact {sum(x < 1 for x in off)}, sum off {sum(off):,.0f}, lawful aid lost {sum(x < 1 and law[h['id']] > 1 for x, h in zip(got, some))}", f"| the model agrees with this hand reading in {agrees}" if name == "new" else "")
    for t, m in (("main", "pairs"), ("old", "pairs"), ("new", "pairs"), ("new", "blanks")):
        diff = [h for h in homes if abs(val(t, h, m) - val(t, h)) >= 0.02]
        print(f"##### {t}, {m} against plain: {len(homes)} homes, {len(diff)} differ")
        for h in diff[:4]:
            print("   ", line(h), "|", val(t, h), "then", val(t, h, m))
        bad += t == "new" and len(diff)
    print("##### limits and single homes")
    some = K.limits(); names = [h["kind"] for h in some] + ["10 hours in September and October 2022"]
    for i, n in enumerate(names):
        print("   ", n, "|", *(f"{t} {R[t + ' limits'][str(i)]}" for t in ("main", "old", "new")))
    return bad
