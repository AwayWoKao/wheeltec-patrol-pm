P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
s = open(P, encoding="utf-8").read()
lines = s.splitlines()
for i, line in enumerate(lines):
    if line.strip().startswith("default_nav_to_pose_bt_xml:"):
        lines[i] = line.split("#", 1)[0].rstrip()
    if line.strip().startswith("bt_loop_duration:") and "#" not in line:
        lines[i] = line.rstrip() + "        #BT 执行每次迭代的持续时间（以毫秒为单位）"
open(P, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("OK")
