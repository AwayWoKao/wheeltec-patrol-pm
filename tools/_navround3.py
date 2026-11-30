import shutil
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
shutil.copy2(P, P + ".bak-navr3-20261114")
text = open(P, encoding="utf-8").read().splitlines()
changed = []
i = 0
while i < len(text):
    line = text[i]
    if "rotate_to_heading_angular_vel: 0.9" in line:
        text[i] = line.replace("0.9", "1.2"); changed.append("rotate 0.9->1.2")
    elif "max_angular_accel: 1.5" in line:
        text[i] = line.replace("1.5", "2.5"); changed.append("ang accel 1.5->2.5")
        text.insert(i + 1, "      rotate_to_heading_min_angle: 0.5   # 2026-11-14：>28.6° 交给转向 shim，别让 MPPI 磨")
        changed.append("min_angle 0.5"); i += 1
    elif "max_accel: [1.2, 0.0, 1.5]" in line:
        text[i] = line.replace("[1.2, 0.0, 1.5]", "[1.2, 0.0, 2.5]"); changed.append("smoother accel z 1.5->2.5")
    elif "max_decel: [-1.5, 0.0, -1.5]" in line:
        text[i] = line.replace("[-1.5, 0.0, -1.5]", "[-1.5, 0.0, -2.5]"); changed.append("smoother decel z -1.5->-2.5")
    elif "movement_time_allowance: 10.0" in line:
        text[i] = line.replace("10.0", "15.0"); changed.append("progress 10->15")
    i += 1
open(P, "w", encoding="utf-8", newline="\n").write("\n".join(text) + "\n")
print("CHANGED:", changed)
