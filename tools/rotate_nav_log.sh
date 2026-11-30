#!/bin/bash
f=/home/gdut/ros2_ws/log/nav_stack.log
if [ -f "$f" ] && [ "$(stat -c %s "$f")" -gt 20971520 ]; then
  mv -f "$f" "$f.1"
fi