"""Compare before, main and the lawful amount for each home. Prints counts and at most 200 rows."""
import collections, json, os, pathlib, sys

F, PROGS = pathlib.Path(sys.argv[1]), sys.argv[2].split(",")
sys.path.insert(0, str(F))
import gen


def load(label):
    f = pathlib.Path(f"/w/gap-{label}.json")
    return json.loads(f.read_text()) if f.exists() else {}


MAIN, REPAIR, REPAIRB = load("main"), load("repair"), load("repairB")
WHOLE = ("husband", "father", "stepfather", "partnerbaby", "roommate")  # CA: the lawful unit is the whole SPM unit, so the clean home's SNAP is lawful too
JUDGED = {"LA": ["la_ccap"], "CA": ["ca_tanf", "snap"], "FCC": ["fcc_fpg_ratio", "is_lifeline_income_eligible"], "IN": ["in_eap_home"], "WIC": ["wic_category_a", "wic_category_b"],
          "NM": ["nm_income_tax_home", "nm_ctc_home", "nm_deduction_for_certain_dependents_home", "nm_net_capital_gains_deduction_home", "nm_medical_care_expense_deduction_home"]}
SMALL = {"fcc_fpg_ratio": 1e-4, "is_lifeline_income_eligible": .5}
rows_left = 200
near = lambda n, a, b: a == b if isinstance(a, str) or isinstance(b, str) else abs(a - b) <= SMALL.get(n, 1.0)
short = lambda f: " ".join(f"{k}={x}" for k, x in f.items())
for prog in PROGS:
    BEFORE, AFTER = load(f"before-{prog}"), load(f"after-{prog}")
    homes = gen.homes({prog})
    refs = {h["ref"]: h for h in homes if h["isref"] == 1}
    print(f"\n######## {prog}: clean homes, amounts before | main (these are the lawful amounts, checked by hand)")
    odd, as19 = 0, {h["ref"].removesuffix("|as19"): h["id"] for h in homes if h["isref"] == 2}
    for h in homes:
        if h["isref"] and h["id"] in MAIN and h["id"] in BEFORE:
            b, m = BEFORE[h["id"]], MAIN[h["id"]]
            js = [n for n in JUDGED[prog]]
            if prog == "NM" or (prog, h["year"]) in (("LA", 2026), ("CA", 2027), ("CA", 2026)):
                other = MAIN.get(as19.get(h["ref"]), m)
                if prog != "NM" and h["fam"] in ("husband", "grandma", "gmsecond", "partnerbaby") or prog == "NM" and h["isref"] == 1 and odd < 24 and any(not near(n, x[n], m[n]) for x in (b, other) for n in js if n in m and n in x):
                    odd += 1
                    if prog == "NM":
                        print("   AGED 19 ON MAIN", " ".join(f"{n.replace('_home', '')}={other.get(n)}" for n in js))
                    print("REF", h["ref"], " ".join(f"{n.replace('_home', '')}={b.get(n)}|{m.get(n)}" for n in js))
                    rows_left -= 1

    def law(h):
        if prog == "NM" and h["fam"] != "teen mother on her mother's return":
            # No New Mexico deduction or credit here has an age test for the filer, so the same home aged 19 gives the lawful amounts.
            r = MAIN.get(as19[h["ref"]])
            if r is None:
                return None
            d = {n: r[n] for n in JUDGED[prog] if n in r}
            if h["fam"] not in ("teen mother", "couple 17 and 17", "couple 17 and 19", "couple 25 and 30") and h["inc"] != "high":
                d.pop("nm_income_tax_home", None)  # the credit for workers without children does have one
            return d
        if h["law"] is not None:
            d = dict(h["law"])
            return {("in_eap_home" if n == "in_eap" else n): x for n, x in d.items()}
        r = MAIN.get(refs[h["ref"]]["id"])
        if r is None:
            return None
        d = {n: r[n] for n in JUDGED[prog] if n in r}
        if prog == "CA" and h["fam"] not in WHOLE and not (h["inc"].endswith("student") and h["fam"] in ("sister", "partner")):
            d.pop("snap", None)
        return d
    twins = collections.defaultdict(set)
    laws = {}
    for h in homes:
        if not h["isref"]:
            laws[h["id"]] = law(h)
            if laws[h["id"]] is not None:
                twins[(h["year"], json.dumps(h["home"], sort_keys=True))].add(json.dumps(laws[h["id"]], sort_keys=True))
    broken, brokenb = [], []
    count, byfam, found, moved = collections.Counter(), collections.defaultdict(collections.Counter), [], collections.Counter()
    for h in homes:
        if h["isref"] or h["id"] not in MAIN or h["id"] not in BEFORE or laws[h["id"]] is None:
            continue
        b, m = BEFORE[h["id"]], MAIN[h["id"]]
        twin = len(twins[(h["year"], json.dumps(h["home"], sort_keys=True))]) > 1
        want = laws[h["id"]]
        rb, rm = (all(near(n, r[n], x) for n, x in want.items() if n in r and n in b) for r in (b, m))
        kind = {(1, 1): "right in both", (1, 0): "RIGHT BEFORE, WRONG NOW", (0, 1): "right only now", (0, 0): "wrong in both"}[(int(rb), int(rm))]
        if kind.startswith("RIGHT") and twin:
            kind = "right before, wrong now, entries fit another family"
        count[kind] += 1
        byfam[h["fam"]][kind] += 1
        for n in gen.OUTPUTS[prog]:
            k = n + "_home" if n + "_home" in b else n
            if k in b and k in m and not near(n, b[k], m[k]):
                moved[n] += 1
                if prog == "CA" and n == "snap" and "snap" not in want:
                    byfam[h["fam"]]["snap moved, no lawful amount"] += 1
        # Each single output, in case one hides another.
        for n, x in want.items():
            if n in b and near(n, b[n], x) and not near(n, m[n], x):
                count[f"  - {n}: right before, wrong now" + (" (twin)" if twin else "")] += 1
                gap = 1 if isinstance(x, str) else abs(m[n] - x)
                fixed = REPAIR.get(h["id"], {}).get(n)
                found.append((twin, -gap, h["fam"], h["inc"], h["age"], h["year"], n, b[n], m[n], x, AFTER.get(h["id"], {}).get(n), fixed, short(h["form"])))
        if h["id"] in REPAIRB:
            okb = all(near(n, REPAIRB[h["id"]][n], x) for n, x in want.items() if n in REPAIRB[h["id"]])
            count[f"repair B: {'right' if okb else 'wrong'} where main is {'right' if rm else 'wrong'}" + (" (twin)" if twin else "")] += 1
            if rm and not okb and len(brokenb) < 12:
                brokenb.append((twin, h["fam"], h["inc"], h["age"], h["year"], [b.get(n) for n in want], [m.get(n) for n in want], [REPAIRB[h["id"]].get(n) for n in want], short(h["form"])))
        if prog == "NM" and h["inc"] in ("high", "gains", "premiums", "only b") and h["fam"].startswith(("couple 17 and 19, sep", "teen parents")) and h["form"]["agi"] == h["form"]["counts"] == h["form"]["site"] == 0 and h["form"]["roles"] == h["form"]["status"] and h["form"]["mu"] != "omit":
            print("NMROW", h["year"], h["fam"], h["inc"], short(h["form"]), "twin" if twin else "", "| home before main law:", " ".join(f"{n.replace('_home', '')}={b[n]}|{m[n]}|{x}" for n, x in want.items() if n in b), "| return of the one of 17:", " ".join(f"{n}={b[n]}|{m[n]}" for n in gen.OUTPUTS["NM"]))
        if REPAIR and h["id"] in REPAIR:
            ok = all(near(n, REPAIR[h["id"]][n], x) for n, x in want.items() if n in REPAIR[h["id"]])
            count[f"repair: {'right' if ok else 'wrong'} where main is {'right' if rm else 'wrong'}" + (" (twin)" if twin else "")] += 1
            if rm and not ok:
                broken.append((twin, h["fam"], h["inc"], h["age"], h["year"], [b.get(n) for n in want], [m.get(n) for n in want], [REPAIR[h["id"]].get(n) for n in want], short(h["form"])))
    print(f"COUNTS {prog}: tried {sum(x for k, x in count.items() if not k.startswith(('  -', 'repair')))}")
    for k, x in sorted(count.items()):
        print("   ", x, k)
    print("moved outputs:", dict(moved))
    for fam, c in byfam.items():
        print("   FAM", fam, dict(c))
    for x in broken[:15]:
        print("REPAIR BREAKS", *x, sep=" | ")
    for x in brokenb:
        print("REPAIR B BREAKS", *x, sep=" | ")
    combos = collections.defaultdict(list)
    for x in found:
        combos[(x[0], x[2], x[6], x[-1].rsplit(" spm=", 1)[0])].append(x)
    for (twin, fam, n, form), xs in sorted(combos.items(), key=lambda k: str(k[0]))[:60]:
        print("COMBO" + (" twin" if twin else ""), fam, n, form, "| homes", len(xs), "| incomes", sorted({x[3] for x in xs}), "| most", round(max(-x[1] for x in xs), 2), "| repaired", sum(x[11] is not None and near(n, x[11], x[9]) for x in xs), "| example", *xs[0][7:10])
    for twin in (False, True):
        some = [x for x in found if x[0] == twin]
        some.sort(key=lambda x: (x[1:], x[-1]))
        seen, limit = collections.Counter(), (45 if not twin else 12)
        shown = 0
        for x in some:
            key = (x[2], x[3], x[6])
            if seen[key] >= (2 if not twin else 1) or shown >= limit or rows_left <= 0:
                continue
            seen[key] += 1
            shown, rows_left = shown + 1, rows_left - 1
            print("GAP" if not twin else "TWIN", x[2], "| money", x[3], "| b", x[4], "|", x[5], x[6], "| before", x[7], "main", x[8], "law", x[9], "after", x[10], "repair", x[11], "|", x[12])
        # Which entries do all gaps share?
        for fam in sorted({x[2] for x in some}):
            part = [dict(e.split("=") for e in x[-1].split()) for x in some if x[2] == fam]
            print("   SHARED" if not twin else "   TWIN SHARED", fam, len(part), {k: dict(collections.Counter(p[k] for p in part)) for k in part[0]})
