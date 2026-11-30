import shutil
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
BT = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/config/bt/navigate_to_pose_fast_recovery.xml"
shutil.copy2(P, P + ".bak-navr2-20261113")
shutil.copy2(BT, BT + ".bak-navr2-20261113")

lines = open(P, encoding="utf-8").read().splitlines()
changed = []
block = None
for i, line in enumerate(lines):
    stripped = line.strip()
    if stripped.startswith("GoalCritic:"):
        block = "GoalCritic"
        continue
    if stripped.startswith("CostCritic:"):
        block = "CostCritic"
        continue
    if stripped.startswith("PathAngleCritic:"):
        block = "PathAngleCritic"
        continue
    if stripped.startswith("ConstraintCritic:") or stripped.startswith("PathAlignCritic:") or stripped.startswith("PreferForwardCritic:"):
        block = None
        continue
    if "rotate_to_heading_angular_vel: 1.2" in line:
        lines[i] = line.replace("1.2", "0.9")
        changed.append("rotate 1.2->0.9")
        continue
    if "max_angular_accel: 2.0" in line:
        lines[i] = line.replace("2.0", "1.5")
        changed.append("angular accel 2.0->1.5")
        continue
    if block and stripped.startswith("cost_weight:"):
        if block == "GoalCritic" and "15.0" in line:
            lines[i] = line.replace("15.0", "12.0")
            changed.append("GoalCritic 15->12")
        elif block == "CostCritic" and "4.0" in line:
            lines[i] = line.replace("4.0", "3.0")
            changed.append("CostCritic 4->3")
        elif block == "PathAngleCritic" and "4.0" in line:
            lines[i] = line.replace("4.0", "3.0")
            changed.append("PathAngle 4->3")
        block = None
open(P, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")

bt = open(BT, encoding="utf-8").read()
if 'number_of_retries="6"' in bt:
    bt = bt.replace('number_of_retries="6"', 'number_of_retries="3"')
    open(BT, "w", encoding="utf-8", newline="\n").write(bt)
    changed.append("BT retries 6->3")
print("CHANGED:", changed)
