# Compare made-up households on main and on the changed code: which results move, by how much, and in which states.
import json, os, pathlib, shutil, subprocess, sys

WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
OUT = WS / "out/repair"
MAIN = "2a192a8815411c5eb3128bda29069cfb8ae738d7"
STATES = "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split()
AFA = {"gov.contrib.congress.afa.in_effect": {"2025-01-01.2100-12-31": True}}
DELAURO = {
    "gov.contrib.congress.delauro.american_family_act.baby_bonus": {"2021-01-01.2100-12-31": 1700},
    "gov.irs.credits.ctc.amount.arpa[0].amount": {"2021-01-01.2100-12-31": 3600},
    "gov.irs.credits.ctc.amount.arpa[1].amount": {"2021-01-01.2100-12-31": 3000},
    "gov.irs.credits.ctc.amount.base[1].threshold": {"2021-01-01.2100-12-31": 18},
    "gov.irs.credits.ctc.phase_out.arpa.in_effect": {"2021-01-01.2100-12-31": True},
    "gov.irs.credits.ctc.refundable.fully_refundable": {"2021-01-01.2100-12-31": True},
}
MONTANA = {"gov.contrib.states.mt.ctc.in_effect": {"2023-01-01.2100-12-31": True}}
UTAH = {"gov.contrib.states.ut.ctc.in_effect": {"2026-01-01.2100-12-31": True}}
FED = ["ctc_qualifying_children", "ctc", "refundable_ctc", "non_refundable_ctc", "income_tax", "state_income_tax", "household_net_income"]
KINDS = ["own", "unrelated", "own_itin", "unrelated_itin", "own_no_tin", "parent", "own_ead"]


# Every person states every input: a value left out for one person of many becomes the default, not the formula's.
STATED = {"is_tax_unit_head": False, "is_tax_unit_spouse": False, "is_tax_unit_dependent": False, "is_related_to_head_or_spouse": True,
          "is_parent_of_filer_or_spouse": False, "ssn_card_type": "CITIZEN", "has_tin": True, "employment_income": 0}


def person(year, age, **more):
    return {"age": {year: age}, **{k: {year: v} for k, v in {**STATED, **more}.items()}}


def child(year, age, kind):
    more = {"is_tax_unit_dependent": True}
    if kind.startswith("unrelated"):
        more["is_related_to_head_or_spouse"] = False
    if kind.endswith("_itin"):
        more["ssn_card_type"] = "OTHER_NON_CITIZEN"
    if kind.endswith("_no_tin"):
        more.update(ssn_card_type="NONE", has_tin=False)
    if kind.endswith("_ead"):
        more["ssn_card_type"] = "NON_CITIZEN_VALID_EAD"
    if kind == "parent":
        age, more["is_parent_of_filer_or_spouse"] = 70, True
    return person(year, age, **more)


def situation(year, homes):
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    for n, h in enumerate(homes):
        people = {"f": person(year, h["age"], is_tax_unit_head=True, employment_income=h["wages"], **h.get("filer", {}))}
        if h.get("spouse"):
            people["s"] = person(year, h["age"], is_tax_unit_spouse=True)
        for m, (age, kind) in enumerate(h["children"]):
            people[f"c{m}"] = child(year, age, kind)
        names = {k: f"h{n}_{k}" for k in people}
        s["people"].update({names[k]: v for k, v in people.items()})
        members = list(names.values())
        s["tax_units"][f"h{n}"] = {"members": members}
        for entity in ("spm_units", "families"):
            s[entity][f"h{n}"] = {"members": members}
        s["households"][f"h{n}"] = {"members": members, "state_code": {year: h["state"]}}
        couple = [names[k] for k in ("f", "s") if k in names]
        for group in [couple] + [[names[k]] for k in names if k[0] == "c"]:
            s["marital_units"][group[0]] = {"members": group}
    return s


def runs():
    import random
    rng = random.Random(12766)

    def draw(states, kinds, n, ages=range(0, 20)):
        homes = []
        for _ in range(n):
            spouse = rng.random() < 0.35
            itin = rng.random() < 0.15
            homes.append({
                "state": rng.choice(states), "age": rng.randint(21, 62), "spouse": spouse,
                "wages": rng.choice([0, 5_000, 12_000, 20_000, 30_000, 45_000, 60_000, 90_000, 150_000, 200_000, 310_000, 450_000]),
                "filer": {"ssn_card_type": "OTHER_NON_CITIZEN"} if itin and not spouse else {},
                "children": [(rng.choice(list(ages)), rng.choice(kinds)) for _ in range(rng.randint(1, 4))],
            })
        return homes

    jobs = []
    # A. One child of each kind in every state, at two incomes.
    for year in range(2018, 2027):
        jobs.append(("states", year, {}, [{"state": st, "age": 35, "wages": w, "children": [(a, k)]} for st in STATES for w in (20_000, 40_000) for a in (3, 10) for k in ("own", "unrelated")]))
    # B. Households where everyone is related and has a Social Security number.
    for year in (2021, 2024, 2026):
        jobs.append(("all related", year, {}, draw(STATES, ["own", "parent", "own_ead"], 300)))
    # C. Utah, every kind of child.
    for year in (2024, 2025, 2026):
        jobs.append(("utah kinds", year, {}, [{"state": "UT", "age": 35, "wages": w, "filer": f, "children": [(a, k)]} for k in KINDS for w in (30_000, 40_000) for a in (0, 2, 5, 7) for f in ({}, {"ssn_card_type": "OTHER_NON_CITIZEN"}, {"ssn_card_type": "NONE", "has_tin": False})]))
    # D. The reforms, on random households in every state.
    for year in (2024, 2025, 2026, 2027, 2040):
        jobs.append(("afa", year, AFA, draw(STATES, KINDS, 250)))
    for year in (2021, 2024, 2026):
        jobs.append(("delauro", year, DELAURO, draw(STATES, KINDS, 250)))
    for year in (2023, 2025, 2026):
        jobs.append(("montana", year, MONTANA, draw(["MT"], KINDS, 250)))
    for year in (2026, 2027):
        jobs.append(("utah reform", year, UTAH, draw(["UT"], KINDS, 250, range(0, 8))))
    # E. A few worked examples.
    return jobs


EXTRA = {"utah kinds": ["ut_ctc_potential", "ut_total_dependents"], "utah reform": ["ut_ctc_potential", "ut_refundable_ctc"], "montana": ["mt_ctc_qualifying_children"],
         "states": ["rrc_cares", "rrc_caa", "rrc_arpa"]}


def work(tree, out):
    import numpy as np
    from policyengine_core.reforms import Reform
    import policyengine_us
    assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
    from policyengine_us import CountryTaxBenefitSystem, Simulation
    plain = CountryTaxBenefitSystem()
    results = []
    for label, year, change, homes in runs():
        s = situation(year, homes)
        sim = Simulation(situation=s, reform=Reform.from_dict(change, country_id="us")) if change else Simulation(situation=s, tax_benefit_system=plain)
        row = {}
        for name in FED + EXTRA.get(label, []):
            values = sim.calculate(name, year)
            entity = sim.tax_benefit_system.get_variable(name).entity.key
            row[name] = [round(float(v), 2) for v in (values if entity in ("tax_unit", "household") else sim.map_result(np.array(values), entity, "tax_unit"))]
        results.append(row)
        print(label, year, "done", flush=True)
    pathlib.Path(out).write_text(json.dumps(results))


if len(sys.argv) > 1 and sys.argv[1] == "work":
    work(sys.argv[2], sys.argv[3])
    sys.exit()

CORE = next(p for p in sys.path if "runtime/core" in p)
before = WS / "tmp/main"
before.mkdir(parents=True)
subprocess.run(["bash", "-c", f"git -C {REPO} archive {MAIN} policyengine_us pyproject.toml | tar -x -C {before}"], check=True)
code = "import sys,runpy; core,tree,script,out=sys.argv[1:]; sys.path[:0]=[core,tree]; sys.argv=[script,'work',tree,out]; runpy.run_path(script, run_name='__main__')"
OUT.mkdir(parents=True, exist_ok=True)
jobs = {name: subprocess.Popen([sys.executable, "-I", "-B", "-c", code, CORE, str(tree), __file__, str(OUT / f"compare_{name}.json")]) for name, tree in (("main", before), ("after", REPO))}
assert not any(p.wait() for p in jobs.values())
old, new = (json.loads((OUT / f"compare_{name}.json").read_text()) for name in ("main", "after"))
moved = []
for (label, year, _, homes), a, b in zip(runs(), old, new):
    hits = [(i, {k: (a[k][i], b[k][i]) for k in a if abs(a[k][i] - b[k][i]) > 0.02}) for i in range(len(homes))]
    hits = [(i, d) for i, d in hits if d]
    print(f"\n## {label} {year}: {len(homes)} households, {len(hits)} differ")
    if label == "states":
        for i, d in hits:
            h = homes[i]
            moved.append((h["state"], year, h["wages"], h["children"][0], d))
        related = [h for i, d in hits for h in [homes[i]] if h["children"][0][1] == "own"]
        print("   with an own child:", len(related))
        base = {}
        for i, d in hits:
            h = homes[i]
            fed = tuple(d.get("income_tax", (0, 0)))
            st = d.get("state_income_tax")
            if st:
                base.setdefault(h["state"], []).append(f"{h['wages'] // 1000}k age {h['children'][0][0]}: {st[0]} -> {st[1]}")
        for st, rows in sorted(base.items()):
            print("  ", st, "; ".join(rows))
        tx = [(h["wages"], h["children"][0], d) for i, d in hits for h in [homes[i]] if h["state"] == "TX"]
        print("   TX", tx)
    else:
        for i, d in hits[:14]:
            h = homes[i]
            print("  ", {k: v for k, v in h.items() if v}, {k: v for k, v in d.items() if k != "household_net_income"} or d)
(OUT / "compare_states.json").write_text(json.dumps(moved))
