#!/bin/bash
# Stop this user's CarlaAir and start it again headless (windowed it ticks about once a second, so videos are slideshows).
# The sim writes ~/.carlaair/ports.env when it is up; it disappears when the sim stops.
for p in $(ps -u "$USER" -o pid,cmd | awk '/[c]arlaair --headless|[C]arlaUE4/ {print $1}'); do kill "$p"; done
sleep 12
ps -u "$USER" -o pid,cmd | awk '/[C]arlaUE4/ {print "still up", $1}'
cd ~ || exit 1
setsid nohup carlaair --headless > ~/carlaair_live.log 2>&1 < /dev/null &
for i in $(seq 1 24); do [ -f ~/.carlaair/ports.env ] && break; sleep 5; done
sleep 20      # the world needs a little longer than the ports file
ls ~/.carlaair/ports.env && tail -2 ~/carlaair_live.log
