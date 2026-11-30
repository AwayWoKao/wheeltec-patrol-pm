#!/usr/bin/env python3
import shutil, sys
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
BAK = P + ".bak-20261113-navtune"
T = "/tmp/"

src = open(P, encoding="utf-8").read()
shutil.copy2(P, BAK)

reps = [
  ("      batch_size: 1000  #在给定迭代中从当前最佳控制序列中随机采样的候选轨迹的数量",
   "      batch_size: 600   #2026-11-13 调参：1000 -> 600，保 20 Hz",
   "batch_size"),
  ("      time_steps: 45    #候选轨迹中的时间步长（点）数",
   "      time_steps: 36    #2026-11-13 调参：45 -> 36（前瞻 1.8 s）",
   "time_steps"),
  ("      required_movement_radius: 0.25 #所需运动半径",
   "      required_movement_radius: 0.15 #2026-11-13 调参：0.25 -> 0.15",
   "required_movement_radius"),
  ("      movement_time_allowance: 20.0 #移动时间容差",
   "      movement_time_allowance: 10.0 #2026-11-13 调参：20 -> 10（更果断）",
   "movement_time_allowance"),
]
for old, new, label in reps:
    if src.count(old) != 1:
        print("ABORT %s 出现 %d 次" % (label, src.count(old)))
        shutil.copy2(BAK, P); sys.exit(1)
    src = src.replace(old, new)

OLD_B = open(T + "_old_behavior.txt", encoding="utf-8").read().rstrip("\n")
NEW_B = open(T + "_new_behavior.txt", encoding="utf-8").read().rstrip("\n")
if src.count(OLD_B) != 1:
    print("ABORT behavior 段匹配失败 (%d)" % src.count(OLD_B))
    shutil.copy2(BAK, P); sys.exit(1)
src = src.replace(OLD_B, NEW_B)

anchor = "collision_monitor:\n  ros__parameters:"
if src.count(anchor) != 1:
    print("ABORT collision_monitor 锚点不唯一")
    shutil.copy2(BAK, P); sys.exit(1)
VS = open(T + "_velocity_smoother.txt", encoding="utf-8").read().rstrip("\n")
src = src.replace(anchor, VS + "\n  ros__parameters:")

open(P, "w", encoding="utf-8", newline="\n").write(src)
print("OK 已写入，备份 " + BAK)
