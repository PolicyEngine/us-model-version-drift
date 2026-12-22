#!/bin/zsh -f
# wait.zsh <pattern>: up to 9.5 minutes for a pattern in the chain log or for a new run log.
W=/w/us-hub/fixes/deeming-speed-1221; cd $W/ws
setopt null_glob
newest() { ls -t out/us-py*.log deeming-speed-1221-base/ws/out/us-py*.log | head -1 }
a=$(newest)
for i in {1..37}; do /usr/bin/grep -q "$1" out/chain.txt && break; [[ $(newest) != $a ]] && break; sleep 15; done
date -u +%T; newest; tail -2 out/chain.txt | cut -c1-160; uptime | sed 's/.*averages/load/'
