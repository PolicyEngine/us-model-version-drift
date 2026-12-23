setopt NO_NOMATCH
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$PWD/repo OMP_NUM_THREADS=1
P=/w/core-venv/bin/python
T=repo/tests/core/test_reform_parameter_isolation.py; N=repo/policyengine_core/parameters/parameter_node.py; R=repo/policyengine_core/reforms/reform.py
one() { echo "== $1"; $P -m pytest -q -p no:cacheprovider $T repo/tests/core/parameters/test_parameter_node_at_instant_lazy.py 2>&1 | grep -E "^FAILED|passed|failed|rror" | cut -c1-160; }
one "as written"
cp $N node.keep; cp $R reform.keep
$P - <<'P1'
p="repo/policyengine_core/reforms/reform.py"; s=open(p).read(); a="lambda: deepcopy_without_reads(baseline_parameters)"; assert a in s
open(p,"w").write(s.replace(a,"lambda: __import__('copy').deepcopy(baseline_parameters)"))
P1
one "break: the old copy"; cp reform.keep $R
$P - <<'P2'
p="repo/policyengine_core/parameters/parameter_node.py"; s=open(p).read(); a="if type(cache) in (dict, _AtInstantCache):"; assert a in s
open(p,"w").write(s.replace(a,"if type(cache) is _AtInstantCache:"))
P2
one "break: a plain dictionary is copied"; cp node.keep $N
$P - <<'P3'
p="repo/policyengine_core/parameters/parameter_node.py"; s=open(p).read(); a="            pending.append(node.parent)\n"; assert a in s
open(p,"w").write(s.replace(a,""))
P3
one "break: parents not followed"; cp node.keep $N
cd repo; unset UV_FROZEN; git diff --stat | cat
echo "== types"; uv run --frozen --all-extras python -m scripts.rules pyright --sync 2>&1 | tail -30
echo "== guards"; GH_TOKEN= GITHUB_TOKEN= uv run --frozen --all-extras python -S scripts/run_quality_guards.py 2>&1 | tail -30
