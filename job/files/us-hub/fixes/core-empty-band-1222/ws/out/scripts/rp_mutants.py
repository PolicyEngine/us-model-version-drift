"""Take out one part of the change at a time, in a copy, and list the tests that then fail.

Ends with every new test and the parts whose absence it catches."""
import collections, pathlib, re, shutil, subprocess, sys
SRC, COPY, MAIN = map(pathlib.Path, sys.argv[1:4])
SCALE, BRACKET = "policyengine_core/parameters/parameter_scale.py", "policyengine_core/parameters/parameter_scale_bracket.py"
T = "policyengine_core/taxscales/"; RATE, AMOUNT = T + "rate_tax_scale_like.py", T + "amount_tax_scale_like.py"
MARGINAL, PAY, LINEAR = T + "marginal_rate_tax_scale.py", T + "marginal_amount_tax_scale.py", T + "linear_average_rate_tax_scale.py"
TESTS = ["tests/core/parameters/test_parameter_scale_empty_bands.py", "tests/core/tax_scales/test_shared_thresholds.py", "tests/core/parameters/test_parameter_scale_thresholds.py"]
LAST = "i = self.thresholds.index(threshold) + self.thresholds.count(threshold) - 1"
PARTS = [
 ("add brackets up at every threshold", SCALE, "    if threshold == inf:\n        scale.add_bracket", "    if True:\n        scale.add_bracket"),
 ("keep retired brackets apart", SCALE, "    if threshold == inf:\n        scale.add_bracket", "    if False:\n        scale.add_bracket"),
 ("order by position only", SCALE, "return sorted(order, key=loaded_threshold)", "return order"),
 ("order by the reverse", SCALE, "return sorted(order, key=loaded_threshold)", "return sorted(order, key=loaded_threshold, reverse=True)"),
 ("order by the last loaded value, not the date's", SCALE, "for date in history if date <= str(instant)]", "for date in history]"),
 ("no loaded value before the first date", SCALE, "history[max(started) if started else min(history)]", "history[max(started)] if started else None"),
 ("a new bracket sorts last", SCALE, 'return rows[i].get("threshold", inf) if loaded is None', "return inf if loaded is None"),
 ("a new bracket sorts first", SCALE, 'return rows[i].get("threshold", inf) if loaded is None', "return -inf if loaded is None"),
 ("copies of a scale lose the loaded values", SCALE, "            bracket.loaded_values = original.loaded_values\n", ""),
 ("a copied bracket keeps the loaded values", BRACKET, "        clone.loaded_values = None\n", ""),
 ("no default for older pickles", BRACKET, "    loaded_values: dict[str, dict[str, float | None]] | None = None\n", ""),
 ("files may repeat a threshold", SCALE, "            bool(self.file_path)\n", "            False\n"),
 ("scales built in code may not repeat a threshold", SCALE, "            bool(self.file_path)\n", "            True\n"),
 ("a file repeat counts without values", SCALE, "            and all(_loaded_value(b, value, instant) is not None for b in pair)\n", ""),
 ("a file repeat counts at infinity", SCALE, "thresholds.isdisjoint({None, inf})", "thresholds.isdisjoint({None})"),
 ("a file repeat counts without thresholds", SCALE, "thresholds.isdisjoint({None, inf})", "thresholds.isdisjoint({inf})"),
 ("compare neighbours only", SCALE, "in combinations(indices, 2):", "in zip(indices, indices[1:]):"),
 ("average rates may share a threshold", SCALE, 'if value == "average_rate" or self._file_repeats(', "if self._file_repeats("),
 ("leave minus infinity out", SCALE, "isinstance(threshold, int | float) and threshold < inf:", "isinstance(threshold, int | float) and -inf < threshold < inf:"),
 ("insert a rate before the others", RATE, "i = bisect.bisect_right(self.thresholds, threshold)", "i = bisect.bisect_left(self.thresholds, threshold)"),
 ("insert an amount before the others", AMOUNT, "i = bisect.bisect_right(self.thresholds, threshold)", "i = bisect.bisect_left(self.thresholds, threshold)"),
 ("add a rate to the first bracket", RATE, LAST, "i = self.thresholds.index(threshold)"),
 ("add an amount to the first bracket", AMOUNT, LAST, "i = self.thresholds.index(threshold)"),
 ("rate dictionary by text", RATE, "            threshold: self.rates[index]\n", "            str(threshold): self.rates[index]\n"),
 ("amount dictionary of the first bracket", AMOUNT, "in enumerate(self.thresholds)\n        }", "in list(enumerate(self.thresholds))[::-1]\n        }"),
 ("marginal amount dictionary of the last bracket", PAY, "amounts.get(threshold, 0) + ", ""),
 ("marginal amounts need a band with width", PAY, "(base1 > thresholds1).T", "((base1 > thresholds1) & (numpy.tile([*self.thresholds[1:], numpy.inf], (len(tax_base), 1)) > thresholds1)).T"),
 ("keep brackets that cover no base when computing", MARGINAL, "if len(set(thresholds)) == len(thresholds):", "if True:"),
 ("apply the first bracket", MARGINAL, "if threshold not in thresholds[i + 1 : i + 2]", "if threshold not in thresholds[max(i - 1, 0) : i]"),
 ("read a limit of 0 as no limit", MARGINAL, "has_limit = threshold_high is not False", "has_limit = bool(threshold_high)"),
 ("combine through add_bracket", MARGINAL, "            self.rates[k] += rate\n", "            self.add_bracket(self.thresholds[k], rate)\n"),
 ("average tax with a shared threshold", LINEAR, "            return tax_base * self.rates[0]\n\n        self._check_thresholds_differ()\n", "            return tax_base * self.rates[0]\n\n"),
 ("average to marginal with a shared threshold", LINEAR, "        self._check_thresholds_differ()\n        previous_i = 0\n", "        previous_i = 0\n"),
]
def tests():
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=no", "-rfE", "--no-header", *TESTS], cwd=COPY, capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(COPY), "PYTHONDONTWRITEBYTECODE": "1", "TMPDIR": str(COPY.parent), "HOME": str(COPY.parent)})
    return set(re.findall(r"^(?:FAILED|ERROR) (\S+(?:\[[^\n]*?\])?)(?= - |$)", r.stdout, re.M)), r.stdout.strip().splitlines()[-1]
shutil.copytree(SRC, COPY, ignore=shutil.ignore_patterns(".git", ".venv"), dirs_exist_ok=True)
failed, last = tests(); print("WITH THE CHANGE:", last, sorted(failed), flush=True)
caught = collections.defaultdict(list)
for name, path, old, new in PARTS:
    file = COPY / path; text = file.read_text(); assert text.count(old) == 1, (name, text.count(old))
    file.write_text(text.replace(old, new)); failed, last = tests(); file.write_text(text)
    for t in failed: caught[re.sub(r"\[.*", "", t).split("::")[1]].append(name)
    print("TAKE OUT:", name, "->", "caught by" if failed else "NOT CAUGHT", sorted({re.sub(r"\[.*", "", t).split("::")[1] for t in failed}), last, flush=True)
saved = {p: (COPY / p).read_text() for p in (SCALE, BRACKET, RATE, AMOUNT, MARGINAL, PAY, LINEAR)}
for p in saved: shutil.copy(MAIN / p, COPY / p)
failed, last = tests(); print("CORE'S MAIN BRANCH:", last)
for t in failed: caught[re.sub(r"\[.*", "", t).split("::")[-1]].append("all of it (main)")
for p, text in saved.items(): (COPY / p).write_text(text)
for path in TESTS[:2]:
    for name in re.findall(r"^def (test_\w+)", (COPY / path).read_text(), re.M):
        print("TEST", name, "fails without:", list(dict.fromkeys(caught.get(name, []))) or "NOTHING")
