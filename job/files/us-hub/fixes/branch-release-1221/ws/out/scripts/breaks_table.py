"""One-line breaks of the release code: label -> (old text, new text, tests to run)."""

import policyengine_us.tools.period_branch as module

RULES = "not dropped_branches"
# The breaks that leave arrays in a dropped branch also run the property test
# on two formulas, one for each way of opening a branch.
FORMULAS_TOO = "not dropped_branches or (plain and (Medicaid or marginal))"

PAIRS = {
    "nothing broken": ("", ""),
    "holders are not cleared": ("            population._holders.clear()\n", "            pass\n"),
    "population attributes are kept": (
        "if name in _HELD_OUTSIDE_POPULATIONS or isinstance(value, Population):",
        "if name in _HELD_OUTSIDE_POPULATIONS:",
    ),
    "populations are kept": ("        member.populations = {}\n", ""),
    "open calculations are ignored": (
        "    if any(member._open_frames for member in family):\n        return\n", ""),
    "only the branch itself is checked for an open calculation": (
        "if any(member._open_frames for member in family):", "if branch._open_frames:"),
    "child branches are not emptied": (
        "        family += [child for child in children if child.parent_branch is member]\n",
        "        pass\n"),
    "replaced branches are not emptied": (", *_REPLACED.get(member, ())]", "]"),
    "only replaced branches are emptied": ("[*member.branches.values(), *_REPLACED", "[*_REPLACED"),
    "a branch that can't be set up is not emptied": (
        "            simulation.branches.pop(name, None)\n            release_branch(branch)\n",
        "            simulation.branches.pop(name, None)\n"),
    "a branch that can't be set up stays registered": (
        "            simulation.branches.pop(name, None)\n", ""),
    "a set-up that fails empties the simulation itself": (
        "        if branch is not known and branch is not simulation:\n", "        if branch is not known:\n"),
    "a set-up that fails empties a branch that was there before": (
        "        if branch is not known and branch is not simulation:\n", "        if branch is not simulation:\n"),
    "only direct children are emptied": ("    for member in family:\n        children =", "    for member in [branch]:\n        children ="),
    "a branch only referred to is emptied": (" if child.parent_branch is member]", "]"),
    "child branches are forgotten": ("        member.populations = {}\n", "        member.populations = {}\n        member.branches = {}\n"),
    "temporary branch is removed but not emptied": (
        "                del simulation.branches[name]\n            release_branch(branch)\n",
        "                del simulation.branches[name]\n"),
    "temporary branch is emptied but not removed": (
        "            if registered is branch:\n                del simulation.branches[name]\n", ""),
    "the simulation itself is not spared": (
        "if branch is not None and branch is not simulation:", "if branch is not None:"),
    "whatever has the name is removed": ("            if registered is branch:\n", "            if registered is not None:\n"),
    "a held branch is not set aside": (
        "held = simulation.branches.pop(name, None)", "held = simulation.branches.get(name)"),
    "a held branch is not put back": ("        if held is not None:\n            simulation.branches[name] = held\n", ""),
    "a branch whose opening failed is ignored": ("        branch = registered if branch is None else branch\n", ""),
    "no clean-up when the block raises": (
        "        yield branch\n    finally:\n        # If opening",
        "        yield branch\n    except ():\n        raise\n    else:\n        # If opening"),
    "core's temporary branch is not emptied": (
        "        if branch is not None:\n            release_branch(branch)\n", "        pass\n"),
}
CHILDREN = (
    "        family += [child for child in children if child.parent_branch is member]\n"
)
PAIRS["the shared current-law copy is emptied too"] = (
    CHILDREN,
    CHILDREN
    + "        law = vars(member)['_current_law'].simulation\n"
    + "        family += [law] if law is not None and law not in family else []\n",
)
PAIRS["the branch is looked up in branches, not taken from the opener"] = (
    "        branch = registered if branch is None else branch\n",
    "        branch = registered\n",
)
PAIRS["core's temporary branch is not emptied when the block raises"] = (
    "            yield branch\n    finally:\n        if branch is not None:\n",
    "            yield branch\n    except ():\n        raise\n    else:\n        if branch is not None:\n",
)
for held in module._HELD_OUTSIDE_POPULATIONS:
    PAIRS[f"{held} is kept"] = (f'    "{held}",\n', "")
WIDE = {
    "nothing broken",
    "holders are not cleared",
    "temporary branch is removed but not emptied",
    "core's temporary branch is not emptied",
    "_fast_cache is kept",
}
assert WIDE <= set(PAIRS)
BREAKS = {
    label: (*pair, FORMULAS_TOO if label in WIDE else RULES)
    for label, pair in PAIRS.items()
}
