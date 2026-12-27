#!/bin/zsh -f
# run.zsh <log> [core] : the count and the new cases on older code, on GitHub (same runner as local_probe.zsh)
U=/w/us-hub; cd $U; ulimit -f 200000; D=$U/fixes/repairs-1226/13005x/small; G=$U/fixes/cloud-1129/runs/lane-rev/pe-us.git
[[ -e $D/STAYS-HERE ]] && { print STOPPED; exit 3 }
git --git-dir=$G diff --binary $(<$D/base) $(<$D/head) > $D/change.patch || exit 2
git --git-dir=$G rev-parse "$(<$D/head)^{tree}" > $D/tree.txt || exit 2
export PROBEDIR=$D COREV=${2:-3.50.1} TAILN=600 STEPS=${STEPS:-count,cases,today}
export NEEDS="$D/base $D/head $D/change.patch $D/tree.txt $D/today $D/probe.yaml $D/count"
timeout 5400 python3 -I -u scripts/gh_run/gh_run.py py $U/fixes/evening-1225/11496/ws script $D/count/run_count.py 14 > $1 2>&1; r=$?; print "rc $r" >> $1; exit $r
