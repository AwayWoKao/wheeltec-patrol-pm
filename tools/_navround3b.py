import shutil
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
text = open(P, encoding="utf-8").read().splitlines()
out = []
changed = []
for line in text:
    if "rotate_to_heading_min_angle" in line:
        changed.append("drop min_angle")
        continue
    if "angular_dist_threshold: 1.0" in line:
        out.append(line.replace("angular_dist_threshold: 1.0", "angular_dist_threshold: 0.8"))
        out.append("      angular_disengage_threshold: 0.35   # 2026-11-14：转就转到位，别在 20~45° 之间来回切")
        changed.append("dist 1.0->0.8 + disengage 0.35")
        continue
    out.append(line)
open(P, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print("CHANGED:", changed)
