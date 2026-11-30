import os, shutil, sys
BT_DIR = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/config/bt"
SRC = "/opt/ros/jazzy/share/nav2_bt_navigator/behavior_trees/navigate_to_pose_w_replanning_and_recovery.xml"
DST = os.path.join(BT_DIR, "navigate_to_pose_fast_recovery.xml")
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"

os.makedirs(BT_DIR, exist_ok=True)
shutil.copy2(SRC, DST)
s = open(DST, encoding="utf-8").read()
if s.count('wait_duration="5.0"') != 1 or s.count('backup_dist="0.30"') != 1:
    print("ABORT BT 模板不符合预期")
    sys.exit(1)
s = s.replace('wait_duration="5.0"', 'wait_duration="1.0"')
s = s.replace('backup_dist="0.30"', 'backup_dist="0.15"')
open(DST, "w", encoding="utf-8", newline="\n").write(s)

shutil.copy2(P, P + ".bak-r7r8-20261113")
t = open(P, encoding="utf-8").read()
reps = [
  ("    bt_loop_duration: 10", "    bt_loop_duration: 10\n    default_nav_to_pose_bt_xml: " + DST),
  ("    simulate_ahead_time: 1.5   # 2026-11-13 调参：2.0 -> 1.5",
   "    simulate_ahead_time: 1.0   # 2026-11-13 R8：1.5 -> 1.0（更早判定被挡）"),
  ("    max_rotational_vel: 0.9    # 2026-11-13 调参：0.3 -> 0.9（恢复旋转别拖）",
   "    max_rotational_vel: 1.2    # 2026-11-13 R8：0.9 -> 1.2"),
  ("    rotational_acc_lim: 1.5    # 2026-11-13 调参：0.3 -> 1.5",
   "    rotational_acc_lim: 2.5    # 2026-11-13 R8：1.5 -> 2.5"),
]
for old, new in reps:
    if t.count(old) != 1:
        print("ABORT 参数锚点 %d 次: %s" % (t.count(old), old[:40]))
        sys.exit(1)
    t = t.replace(old, new)
open(P, "w", encoding="utf-8", newline="\n").write(t)
print("OK BT:", DST)
