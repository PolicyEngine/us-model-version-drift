#!/bin/zsh -f
# The part of run 3 whose script stopped on its own invalid file. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; O=$W/out/check/uprated.txt; : > $O
cd $W/repo || exit 1
unset UV_FROZEN
uv sync -q --frozen --all-extras >> $O 2>&1; git rev-parse HEAD >> $O
uv run --frozen --all-extras python $W/out/check/ck_updates.py >> $O 2>&1; print "rc $?" >> $O
print done >> $O
