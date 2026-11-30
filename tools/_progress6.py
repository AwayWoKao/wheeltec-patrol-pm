import shutil
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
shutil.copy2(P, P + ".bak-progress6-20261114")
lines = open(P, encoding="utf-8").read().splitlines()
for i, line in enumerate(lines):
    if "movement_time_allowance: 3.0" in line:
        lines[i] = line.replace("3.0", "6.0")
open(P, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")

B = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/config/bt/navigate_to_pose_fast_recovery.xml"
shutil.copy2(B, B + ".bak-progress6-20261114")
bt = open(B, encoding="utf-8").read()
bt = bt.replace('number_of_retries="6" name="NavigateRecovery"', 'number_of_retries="4" name="NavigateRecovery"')
open(B, "w", encoding="utf-8", newline="\n").write(bt)
print("progress 3->6, retries 6->4")
