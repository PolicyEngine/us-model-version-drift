#!/bin/zsh -f
# Runs after chain.zsh: the last break with the new bound, the Colorado and Virginia prototype, and traced memory on both checkouts.
W=/w/us-hub/fixes/deeming-speed-1221/ws; R=/w/us-hub/scripts/ws_py.zsh
S=$W/out/scripts; B=$W/deeming-speed-1221-base/ws; export TAILN=8
print "== breaks-again $(date -u +%T)"; zsh -f $R $W script $S/run_new.py 4
print "== pins $(date -u +%T)"; zsh -f $R $W script $S/survey_pins.py
print "== memory-new $(date -u +%T)"; LABEL=new PARTS=memory zsh -f $R $W script $S/session.py
print "== memory-base $(date -u +%T)"; LABEL=base PARTS=memory zsh -f $R $B script $S/session.py
print "== end2 $(date -u +%T)"
