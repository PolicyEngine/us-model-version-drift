"""The grants of the made-up homes with one version of the model. argv: the version's folder, the output, whether it has the new flag."""
import json, os, re, sys
repo, out, flag = sys.argv[1:4]
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from made_homes import MONTHS, everything, situation
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
homes, result = everything(), {}
def groups(sim):
    """What the entries show, for each unit: the kinds of the last list, and the kinds that get the new result."""
    from policyengine_core.periods import period
    from policyengine_us.variables.gov.states.ms.dhs.tanf import ms_tanf_case_is_unsettled as V
    from policyengine_us.variables.household.demographic.person._parent_links import co_resident_parent_indices, linked_child_count
    from policyengine_us.variables.gov.states.ms.dhs.tanf.eligibility.ms_tanf_is_deprived_of_parental_support import can_work
    p, m = sim.populations["person"], period("2026-01"); y = m.this_year; any_ = lambda x: np.asarray(p.spm_unit.any(x), bool); g = lambda v, t=m: np.asarray(p(v, t))
    related, family, ssi, status, under = g("is_related_to_head_or_spouse", y), g("ms_tanf_is_family_member"), g("ms_tanf_receives_ssi"), g("is_citizen_or_legal_immigrant", y), g("ms_tanf_meets_child_age_limit")
    income = (g("tanf_gross_earned_income") > 0) | (g("tanf_gross_unearned_income") > 0); child = related & under; first, second = co_resident_parent_indices(p, y); spouse = g("ssi_co_resident_spouse_index", y); pregnant = g("is_pregnant", y)
    ids = (g("parent_1_id", y) != 0) | (g("parent_2_id", y) != 0); belongs = family & ~ssi; gone = related & ~belongs; grown = ~under; able = np.asarray(can_work(p, m, sim.tax_benefit_system.parameters))
    has = linked_child_count(p, y, child) > 0; common = linked_child_count(p, y, child & (first >= 0) & (second >= 0)) > 0; here = has & (spouse >= 0) & ~common
    counts = belongs & (status | income); side = counts | (linked_child_count(p, y, child & counts) > 0); two = here & has[spouse]; left = any_(gone); left_income = any_(gone & income); no_adult = ~any_((related | family) & grown); joins = any_(family & ~related)
    F = {}; F["split, both have children, both sets count"] = any_(two & side & side[spouse]); F["split, both have children, one set is left out"] = any_(two) & ~F["split, both have children, both sets count"]
    step = here & ~has[spouse]; F["split, a stepparent who counts, with income there"] = any_(step & counts[spouse] & (income[spouse] | left_income)); F["split, a stepparent who counts, no income there"] = any_(step & counts[spouse]) & ~F["split, a stepparent who counts, with income there"]; F["split, a stepparent who doesn't count"] = any_(step & ~counts[spouse])
    above = np.asarray(V.income_above_need(p, m, sim.tax_benefit_system.parameters)); raises = np.asarray(p.spm_unit.sum(np.where(gone, above, 0))) > 0
    F["split, a stepparent who counts, all"] = any_(step & counts[spouse])
    for k in list(F): F[k + " || leaving out raises the grant"] = F[k] & raises; F[k + " || leaving out doesn't raise the grant"] = F[k] & left & ~raises
    for a, x in (("stepparent above own need", above[spouse] > 0), ("stepparent not above own need", above[spouse] <= 0)):
        for b, z in (("leaving out raises", raises), ("leaving out doesn't raise", left & ~raises)): F[f"step cell: {a}, {b}"] = any_(step & counts[spouse] & x) & z
    for k in [k for k in F if "||" not in k and k.startswith("split")]: F[k + (" | SSI")] = F[k] & any_(related & ssi); F[k + " | no SSI, somebody left"] = F[k] & ~any_(related & ssi) & left; F[k + " | left with income"] = F[k] & left_income; F[k + " | left without income"] = F[k] & left & ~left_income
    orphan = np.asarray(V.lacks_an_adult(p, m, sim.tax_benefit_system.parameters), bool); child_ssi = any_(related & under & ssi); ssi_income = any_(related & under & ssi & income); young_parent = any_(under & (g("is_parent", y)))
    names_no = child & ~ssi & (first < 0) & (second < 0) & ~g("is_parent", y); F["no adult, the new rule"] = any_(orphan); F["no adult, another child names nobody, leaving out the child on SSI raises"] = no_adult & any_(names_no) & (np.asarray(p.spm_unit.sum(np.where(related & under & ssi, above, 0))) > 0); F["no adult, another child names nobody, leaving out the child on SSI doesn't raise"] = no_adult & any_(names_no) & child_ssi & (np.asarray(p.spm_unit.sum(np.where(related & under & ssi, above, 0))) <= 0); F["pregnancy alone, the new rule"] = any_(np.asarray(V.is_pregnancy_alone(p, m, sim.tax_benefit_system.parameters), bool)); F["split, the new rule"] = any_(np.asarray(V.is_split_couple(p, m, sim.tax_benefit_system.parameters), bool))
    for a, x in (("no parent under 18", ~young_parent), ("a parent under 18", young_parent)):
        for b, z in (("child on SSI with income", ssi_income), ("child on SSI without income", child_ssi & ~ssi_income)): F[f"no adult, {a}, {b}, another child names nobody"] = no_adult & x & z & any_(names_no); F[f"no adult, {a}, {b}, no such child"] = no_adult & x & z & ~any_(names_no)
        F[f"no adult, {a}, no child on SSI"] = no_adult & x & ~child_ssi
    F["no adult, the new rule, a parent under 18 here"] = F["no adult, the new rule"] & young_parent
    none = ~any_(family & under & status); alone = any_(family & pregnant) & none & joins; b_income = any_(family & ~related & income); mother = any_(family & ~related & pregnant)
    F["pregnancy alone, the father joins without income"] = alone & ~mother & ~b_income; F["pregnancy alone, the father joins with income"] = alone & ~mother & b_income; F["pregnancy alone, the mother joins"] = alone & mother; F["pregnancy alone, the father above the need"] = alone & ~mother & ~any_(family & ~related & (above <= 0)); F["pregnancy alone, the father not above the need"] = alone & ~mother & any_(family & ~related & (above <= 0))
    net = lambda x: any_(x); hours = g("weekly_hours_worked", y) > 0; baby = any_(child & (((first >= 0) & child[first]) | ((second >= 0) & child[second]))); F["daughter of 17 with a baby, a parent joins, no hours"] = baby & joins & ~any_(hours) & any_(child & (first >= 0) & (second >= 0)); F["daughter of 17 with a baby, a parent joins, hours"] = baby & joins & any_(hours) & any_(child & (first >= 0) & (second >= 0))
    wed = any_(grown & (spouse >= 0)); no_ids = any_(child & ~ids); n_grown = np.asarray(p.spm_unit.sum(grown & (related | family)))
    F["K both parents named, one can't work"] = any_(child & (first >= 0) & (second >= 0) & (~able[first] | ~able[second])); F["K one parent named, married to somebody else"] = any_(child & ((first >= 0) != (second >= 0)) & (np.where(first >= 0, spouse[first], spouse[second]) >= 0))
    F["K a couple without ids"] = no_ids & wed; F["K two relatives without ids"] = no_ids & (n_grown == 2) & ~wed; F["K one adult, no parent named here"] = (n_grown == 1) & any_(child & (first < 0) & (second < 0)); F["K a minor alone"] = n_grown == 0; F["K an unmarried parent joins"] = joins; F["K a pregnant adult"] = any_(pregnant & grown)
    F["K everything else"] = ~np.any([F[k] for k in F if k.startswith("K ")], 0)
    rows = np.asarray(sim.populations["spm_unit"].members_entity_id); seen = [set() for _ in range(sim.populations["spm_unit"].count)]
    for k, x in F.items():
        for i in np.unique(rows[np.broadcast_to(x, rows.shape)]): seen[i].add(k)
    return [sorted(x) for x in seen]
for way in ("entered", "worked out"):
    mine = [i for i, h in enumerate(homes) if h["entered"]["ssi"] == way]
    for start in range(0, len(mine), 1000):
        group = mine[start:start + 1000]; sim = Simulation(situation=situation([homes[i] for i in group]))
        units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]
        months = np.stack([np.asarray(sim.calculate("ms_tanf", m), float) for m in MONTHS], 1)
        is_open = np.stack([np.asarray(sim.calculate("ms_tanf_case_is_unsettled", m), bool) for m in MONTHS], 1) if flag != "no" else np.zeros_like(months)
        kinds = groups(sim) if flag == 'new' else [[]] * len(units)
        rows = {units[k]: dict(g=[round(x, 2) for x in months[k].tolist()], open=[int(x) for x in is_open[k]], ssi=None, kinds=kinds[k]) for k in range(len(units))}
        if way == "worked out":
            people = [tuple(map(int, re.match(r"h(\d+)p(\d+)", str(x)).groups())) for x in sim.populations["person"].ids]; ssi = np.stack([np.asarray(sim.calculate("ssi", m), float) for m in MONTHS], 1)
            for k in sorted(range(len(people)), key=lambda k: people[k]): rows[people[k][0]]["ssi"] = (rows[people[k][0]]["ssi"] or []) + [[round(x, 2) for x in ssi[k].tolist()]]
        for k, i in enumerate(group): result[i] = rows[k]
    print(way, len(mine), flush=True)
json.dump([result[i] for i in range(len(homes))], open(out, "w"))
