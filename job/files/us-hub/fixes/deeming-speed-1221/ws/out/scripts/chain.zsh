#!/bin/zsh -f
# The remaining runs, one at a time through the hub's scripts. Each resumes, so a run cut short is repeated.
W=/w/us-hub/fixes/deeming-speed-1221/ws; R=/w/us-hub/scripts/ws_py.zsh
S=$W/out/scripts; B=$W/deeming-speed-1221-base/ws; export TAILN=6
run() { local done=$1 tree=$2 script=$3; for i in 1 2 3 4; do zsh -f $R $tree script $S/$script; tail -40 $(ls -t $tree/out/us-py-*.log | head -1) | /usr/bin/grep -q "$done" && return 0; done; print "GAVE UP $script"; return 1; }
for step in $*; do
  print "== $step $(date -u +%T)"
  case $step in
    breaks) run "BREAKS DONE" $W run_new.py ;;
    base) LABEL=base PARTS=record run "PART DONE record" $B session.py ;;
    new) LABEL=new PARTS=record run "PART DONE record" $W session.py ;;
    base-measure) LABEL=base PARTS=measure,depth run "PART DONE depth" $B session.py ;;
    new-measure) LABEL=new PARTS=measure,depth run "PART DONE depth" $W session.py ;;
    regress) run "ALL UNITS DONE" $W regress.py ;;
  esac
done
print "== end $(date -u +%T)"
