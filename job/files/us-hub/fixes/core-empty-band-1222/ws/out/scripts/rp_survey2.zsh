#!/bin/zsh -f
# What the US and UK parameter files hold.
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/scripts; O=$W/out/repair/survey2.txt; : > $O
PY=/w/core-venv/bin/python
cd $W/repo
git stash -q
export PYTHONPATH=$W/repo:$D
$PY $D/rp_survey.py >> $O 2>&1
print done >> $O
