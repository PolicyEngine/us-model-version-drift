#!/bin/zsh -f
# Core's quality check and whole test suite on this change. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-mixed-1222/onmaster-ws; O=$W/out/quality.txt; : > $O
cd $W/repo || exit 1
unset UV_FROZEN
uv sync -q --frozen --all-extras >> $O 2>&1; print "sync rc $?" >> $O
git add -A -- changelog.d policyengine_core tests
GH_TOKEN= GITHUB_TOKEN= make quality-check >> $O 2>&1; print "quality rc $?" >> $O
uv run --frozen --all-extras python -m pytest tests -q --disable-pytest-warnings --reruns 1 -p no:cacheprovider 2>&1 | tail -40 >> $O; print "tests rc ${pipestatus[1]}" >> $O
print done >> $O
