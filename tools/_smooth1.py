import shutil
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
shutil.copy2(P, P + ".bak-smooth1-20261114")
lines = open(P, encoding="utf-8").read().splitlines()
changed = []
for i, line in enumerate(lines):
    if "movement_time_allowance: 6.0" in line:
        lines[i] = line.replace("6.0", "3.0")
        changed.append("progress 6->3")
open(P, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("CHANGED:", changed)

B = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/config/bt/navigate_to_pose_fast_recovery.xml"
shutil.copy2(B, B + ".bak-smooth1-20261114")
bt = open(B, encoding="utf-8").read()
bt = bt.replace('number_of_retries="3" name="NavigateRecovery"', 'number_of_retries="6" name="NavigateRecovery"')
bt = bt.replace('<Spin spin_dist="1.57"', '<Spin spin_dist="3.14"')
bt = bt.replace('<Wait wait_duration="1.0"/>', '<Wait wait_duration="0.5"/>')
open(B, "w", encoding="utf-8", newline="\n").write(bt)
print("BT: retries 6, spin 3.14, wait 0.5")
