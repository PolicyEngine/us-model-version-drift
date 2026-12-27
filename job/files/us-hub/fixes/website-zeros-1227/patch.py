"""The shared repair tried in this job: has_input_for_period counts an input as blank when all its values in the run equal the default."""
import pathlib


def apply(tree, how):
    if not how:
        return
    general = pathlib.Path(tree) / "policyengine_us/tools/general.py"
    text = general.read_text()
    old = "            return (variable, branch_name, period) in input_keys\n"
    assert text.count(old) == 1, text.count(old)
    only = "holder.variable.is_input_variable() and " if how == "plain" else ""
    new = f"""            if (variable, branch_name, period) not in input_keys:
                return False
            stored = np.asarray(holder.get_array(period, branch_name))
            blank = np.asarray(holder.variable.default_array(1))[0]
            return not ({only}bool(np.all(stored == blank)))
"""
    text = text.replace(old, new)
    general.write_text(text if "import numpy as np" in text else "import numpy as np\n" + text)
