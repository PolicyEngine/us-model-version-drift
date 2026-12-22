#!/bin/zsh
# usage: mkpatch.sh <out.patch> [base]
set -e
W=/w/us-hub/fixes/misc-input-1221/ws
D=$(git -C $W/repo rev-parse --absolute-git-dir)
cp $D/index $W/tmp/index.patch
export GIT_INDEX_FILE=$W/tmp/index.patch GIT_OPTIONAL_LOCKS=0
git -C $W/repo add -N -- changelog.d policyengine_us 2>/dev/null
git -C $W/repo diff > $1
rm -f $W/tmp/index.patch
