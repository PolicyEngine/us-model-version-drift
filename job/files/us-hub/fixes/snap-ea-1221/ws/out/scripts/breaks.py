"""Break one line of the change at a time and run the three test files that cover it."""
import contextlib, gc, io, os, re
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.tools import test_runner
from policyengine_core.tools.test_runner import run_tests

root = os.path.dirname(policyengine_us.__file__)
V = f"{root}/variables/gov/usda/snap"
EA, BE, FED = "snap_emergency_allotment", "snap_allotment_before_eligibility", "snap_federal_allotment_before_eligibility"
SOURCE = {name: open(f"{V}/{name}.py").read() for name in (EA, BE, FED)}
T = f"{root}/tests/policy/baseline/gov/usda/snap"
FILES = [f"{T}/{name}.yaml" for name in ("snap_emergency_allotment", "snap_min_allotment", "snap_allotment_before_eligibility")]
BREAKS = [
    ("none (control)", EA, "", ""),
    ("participation test dropped", EA, "eligible & (normal_allotment >= 1)", "eligible"),
    ("threshold above $1", EA, "normal_allotment >= 1", "normal_allotment > 1"),
    ("threshold above $0", EA, "normal_allotment >= 1", "normal_allotment > 0"),
    ("eligibility dropped", EA, "eligible & (normal_allotment >= 1)", "normal_allotment >= 1"),
    ("supplement counted as federal", EA, "normal_allotment - state_supplement", "normal_allotment"),
    ("supplied regular benefit ignored", EA, "federal_allotment = normal_allotment - state_supplement", 'federal_allotment = spm_unit("snap_federal_allotment_before_eligibility", period)'),
    ("state's own dates not checked", EA, "participating * ea_in_effect *", "participating *"),
    ("end of the program not checked", EA, "if not p.allowed:", "if False:"),
    ("$95 minimum dropped", EA, "max_(ea_minimum, max_allotment - federal_allotment)", "max_allotment - federal_allotment"),
    ("DC supplement kept", BE, "bool(p_dc.in_effect) and not dc_ea_in_effect", "bool(p_dc.in_effect)"),
    ("New Jersey supplement kept", BE, "bool(p_nj.in_effect) and not nj_ea_in_effect", "bool(p_nj.in_effect)"),
    ("DC: only the federal switch checked", BE, "bool(p_ea.allowed) and bool(p_ea.in_effect.DC)", "bool(p_ea.allowed)"),
    ("New Jersey: only the federal switch checked", BE, "bool(p_ea.allowed) and bool(p_ea.in_effect.NJ)", "bool(p_ea.allowed)"),
    ("DC: only the District's switch checked", BE, "bool(p_ea.allowed) and bool(p_ea.in_effect.DC)", "bool(p_ea.in_effect.DC)"),
    ("New Jersey: only the state's switch checked", BE, "bool(p_ea.allowed) and bool(p_ea.in_effect.NJ)", "bool(p_ea.in_effect.NJ)"),
    ("federal minimum left out", FED, "max_(min_allotment, max_allotment - expected_contribution)", "max_(0, max_allotment - expected_contribution)"),
    ("$1 increase left out of the federal benefit", FED, "return allotment + uplift", "return allotment"),
    ("none (restored)", EA, "", ""),
]
system = CountryTaxBenefitSystem()


def load(name, text):
    ns = {}
    exec(compile(text, f"{name}.py", "exec"), ns)
    system.replace_variable(ns[name])


for label, name, old, new in BREAKS:
    text = SOURCE[name]
    if old:
        assert text.count(old) == 1, (label, text.count(old))
        load(name, text.replace(old, new))
    test_runner._tax_benefit_system_cache.clear()
    gc.collect()
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        run_tests(system, FILES, {"verbose": False})
    load(name, text)
    text = out.getvalue()
    print(f"## {label}")
    for t, d in re.findall(r"Test '(.+?)':\n\s+(.+)", text):
        print("   FAILS", t[:100], "|", d[:150])
    print("  ", text.strip().splitlines()[-1], flush=True)
print("DONE")
