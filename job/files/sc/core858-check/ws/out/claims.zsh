#!/bin/zsh -f
W=/w/sc/core858-check/ws; R=$W/repo; O=$W/out; PY=/w/core-venv/bin/python
T=$W/tmp/run2; mkdir -p $T/base $T/old
export PYTHONDONTWRITEBYTECODE=1
parts=(policyengine_core tests pytest.ini pyproject.toml)
cd $R; git archive HEAD~1 $parts | tar -x -C $T/base; git archive 4f652846f7fe7205f24bf94a184f8135ea5efdaa $parts | tar -x -C $T/old
for d in $T/base $T/old $R; do
  cd $d; export PYTHONPATH=$d
  /usr/bin/python3 -I /w/uk-hub/tools/run_capped.py --rss-gb 4 --timeout 120 -- $PY $O/claims.py 2>&1; print "== rc $?"
done
cd $R; unset PYTHONPATH
env -u GITHUB_ACTIONS -u GITHUB_BASE_REF GITHUB_REPOSITORY=PolicyEngine/policyengine-core GH_TOKEN= GITHUB_TOKEN= uv run --frozen --all-extras python -S scripts/run_quality_guards.py 2>&1 | tail -14
print "== end"
