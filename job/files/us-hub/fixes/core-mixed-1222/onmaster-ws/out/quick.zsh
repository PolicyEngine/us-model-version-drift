#!/bin/zsh -f
# The mixed-period tests with the change, then on Core without it. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-mixed-1222/onmaster-ws; O=$W/out/quick.txt; : > $O
cd $W/repo || exit 1
unset UV_FROZEN
uv sync -q --frozen --all-extras >> $O 2>&1; print "sync rc $?" >> $O
T=tests/core/test_simulation_builder_mixed_periods.py
uv run --frozen --all-extras ruff check --config pyproject.toml policyengine_core $T 2>&1 | tail -30 >> $O
uv run --frozen --all-extras ruff format --check --config pyproject.toml policyengine_core $T 2>&1 | tail -8 >> $O
uv run --frozen --all-extras python -m pytest $T tests/core/test_axes.py tests/core/test_simulation_builder.py -q --tb=short -p no:cacheprovider 2>&1 | tail -60 >> $O; print "with the change rc ${pipestatus[1]}" >> $O
uv run --frozen --all-extras python $W/out/breaks.py >> $O 2>&1
git checkout -q -- policyengine_core; uv run --frozen --all-extras python -m pytest $T -k axis_index -q --tb=line -p no:cacheprovider 2>&1 | tail -6 >> $O; print "axis index tests without the change rc ${pipestatus[1]}" >> $O
print done >> $O
