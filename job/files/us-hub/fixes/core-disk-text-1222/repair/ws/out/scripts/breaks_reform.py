"""Put one deliberate break into the reform copy: breaks_reform.py <break>."""
import sys
NODE, REFORM = "policyengine_core/parameters/parameter_node.py", "policyengine_core/reforms/reform.py"
BREAKS = {
    "copy-as-before": (REFORM, "lambda: deepcopy_without_reads(baseline_parameters)", "lambda: __import__('copy').deepcopy(baseline_parameters)"),
    "no-parent-step": (NODE, "            pending.append(node.parent)\n    return copy", "    return copy"),
    "every-kind-replaced": (NODE, "if type(cache) in (dict, _AtInstantCache):", "if cache is not None:"),
    "top-node-only": (NODE, "            pending.extend(node.children.values())\n            # A shallow", "            # A shallow"),
    "no-brackets": (NODE, "pending.extend(node.brackets)", "pass"),
    "original-emptied": (NODE, "                caches.append(cache)\n", "                caches.append(cache)\n                cache.clear()\n"),
}
path, old, new = BREAKS[sys.argv[1]]
text = open(path).read()
assert text.count(old) == 1, (sys.argv[1], text.count(old))
open(path, "w").write(text.replace(old, new))
