import shutil
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
shutil.copy2(P, P + ".bak-reverse2-20261114")
lines = open(P, encoding="utf-8").read().splitlines()
changed = []
for i, line in enumerate(lines):
    if "movement_time_allowance: 15.0" in line:
        lines[i] = line.replace("15.0", "8.0")
        changed.append("progress 15->8")
open(P, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("CHANGED:", changed)
