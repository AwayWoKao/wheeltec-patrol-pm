import shutil
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
shutil.copy2(P, P + ".bak-navr4-20261114")
lines = open(P, encoding="utf-8").read().splitlines()
pairs = [
    ("rotate_to_heading_angular_vel: 1.2", "rotate_to_heading_angular_vel: 1.5"),
    ("max_angular_accel: 2.5", "max_angular_accel: 3.0"),
    ("angular_dist_threshold: 0.8", "angular_dist_threshold: 1.6"),
    ("wz_max: 1.5", "wz_max: 1.8"),
    ("az_max: 1.5", "az_max: 2.0"),
    ("wz_std: 0.4", "wz_std: 0.5"),
    ("max_velocity: [0.4, 0.0, 1.5]", "max_velocity: [0.4, 0.0, 1.8]"),
    ("max_accel: [1.2, 0.0, 2.5]", "max_accel: [1.2, 0.0, 3.0]"),
    ("max_decel: [-1.5, 0.0, -2.5]", "max_decel: [-1.5, 0.0, -3.0]"),
]
changed = []
for i, line in enumerate(lines):
    for old, new in pairs:
        if old in line:
            lines[i] = line.replace(old, new)
            changed.append(old.split(":")[0] + " -> " + new.split(": ")[-1])
            break
open(P, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("CHANGED:", changed)
