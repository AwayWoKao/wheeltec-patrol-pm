#!/bin/bash
source /opt/ros/jazzy/setup.bash
source /home/gdut/ros2_ws/install/setup.bash
for p in $(pgrep -f 'python3 /tmp/vel_capture2.py'); do kill $p 2>/dev/null; done
sleep 1
cd /tmp
setsid python3 /tmp/vel_capture2.py >/tmp/velcap2.log 2>&1 < /dev/null &
sleep 3
pgrep -f 'python3 /tmp/vel_capture2.py' | head -1
ls -la /tmp/velcap2.csv
tail -2 /tmp/velcap2.log